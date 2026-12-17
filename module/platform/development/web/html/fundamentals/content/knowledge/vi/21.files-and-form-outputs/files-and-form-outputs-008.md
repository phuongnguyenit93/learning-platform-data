# `meter` cho giá trị nằm trong một khoảng được biết

Một trang quản lý tệp thông báo người dùng đã sử dụng **7,2 GB trên tổng dung lượng 10 GB**. Một bảng theo dõi chất lượng hiển thị **điểm đánh giá 4,3 trên thang 5**. Một thiết bị đo báo **nhiệt độ 24 °C trên thang kiểm tra từ 0 đến 50 °C**. Những giá trị này có một điểm chung: **đều là đại lượng số có khoảng đo đã biết**, và người đọc thường muốn hiểu chúng đang ở đâu trong khoảng đó.

HTML cung cấp phần tử **`<meter>`** cho kiểu thông tin này. Khác với một ô nhập số, `meter` không để người dùng chỉnh dữ liệu; khác với thanh tiến độ, nó **không nhất thiết nói về một tác vụ đang hoàn tất đến đâu**. Nó diễn đạt một phép đo, tỷ lệ hoặc mức đánh giá trên **thang giá trị có giới hạn**.

Bài thuộc chương **Tệp và kết quả biểu mẫu** của học phần **WEB_HTML**. Bạn sẽ học cách khai báo `min`, `max`, `value`, `low`, `high` và `optimum`; phân biệt `meter` với `progress`, `output` và `input type="range"`; cung cấp tên, đơn vị đo và ý nghĩa ngưỡng cho người dùng công nghệ hỗ trợ; đồng thời bảo đảm trang vẫn có nội dung khi CSS, JavaScript hoặc dữ liệu từ máy chủ tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khi nào một giá trị nên được biểu diễn bằng `<meter>`.
2. Viết `meter` với `min`, `max`, `value` hợp lệ và văn bản mô tả có nghĩa.
3. Phân biệt **giới hạn của thang đo** với **các ngưỡng đánh giá** `low`, `high` và **mức mong muốn** `optimum`.
4. Thiết kế ba kiểu ngưỡng: **thấp hơn là tốt**, **cao hơn là tốt** và **vùng giữa là tốt**.
5. Lựa chọn giữa `meter`, `progress`, `output`, `input type="range"` và văn bản thông thường.
6. Gắn tên truy cập bằng `label` và mô tả thang đo, đơn vị, mức cảnh báo bằng chữ.
7. Cập nhật một `meter` từ JavaScript mà không làm mất ý nghĩa khi script không chạy.
8. Kiểm tra DOM, giá trị, khả năng tiếp cận, hiển thị responsive và dữ liệu bất thường.

## 2. Tư duy đúng: `meter` là một phép đo, không phải điều khiển nhập

Xét dữ liệu:

```text
Tổng dung lượng cho phép: 10 GB
Dung lượng đã sử dụng:      7,2 GB

Thang đo: 0 ────────────────────── 10 GB
                   ▲
                  7,2
```

Người dùng cần biết **7,2 GB nằm ở đâu trong khoảng từ 0 đến 10 GB**. Phần tử `meter` phù hợp:

```html
<label for="disk-use">Dung lượng đã sử dụng</label>
<meter id="disk-use" min="0" max="10" value="7.2">
  7,2 GB trên 10 GB
</meter>
<p>Đã dùng 7,2 GB trong tổng dung lượng 10 GB.</p>
```

Ở đây, HTML biểu diễn **một trạng thái đo được**, không phải cho người dùng kéo thanh hoặc nhập giá trị mới.

### 2.1. Những trường hợp thường phù hợp

- Dung lượng lưu trữ đang sử dụng so với hạn mức.
- Mức pin hiện tại trên thang 0–100%, khi muốn biểu diễn **trạng thái pin** chứ không phải tiến trình của một tác vụ sạc.
- Điểm chất lượng trên thang đánh giá có giới hạn, ví dụ 0–5.
- Mức độ sử dụng tài nguyên máy chủ so với giới hạn đã được xác định.
- Nhiệt độ hay chỉ số kiểm soát có **khoảng đo xác định** và ngưỡng vận hành rõ ràng.

### 2.2. Những trường hợp không nên dùng `meter`

- “Đang tải tệp: 60%” khi nói về **tiến độ hoàn thành công việc** → cân nhắc `progress`.
- “Từ 0 đến 100 nhưng chưa có số đo” → hiển thị **Chưa có dữ liệu**, không tạo một `meter` giả có giá trị 0.
- “Chọn âm lượng mong muốn bằng cách kéo” → dùng `input type="range"` vì người dùng **đang thay đổi dữ liệu**.
- “Tổng cộng: 150.000 đồng” khi chỉ cần hiển thị kết quả, không có khoảng giới hạn → dùng văn bản, có thể là `output` nếu đó là kết quả tính toán của form.
- “Bước 2 trên 4” khi biểu diễn các bước quy trình → dùng mô tả bước và có thể dùng `progress` nếu cần hiển thị tiến trình.

**Câu hỏi quyết định:** *Giá trị này là trạng thái của một đại lượng trên thang đã biết, hay mức hoàn thành một công việc, hay một giá trị để người dùng thay đổi?*

## 3. Cú pháp tối thiểu và ý nghĩa của ba thuộc tính cốt lõi

Cấu trúc cơ bản:

```html
<meter min="0" max="100" value="65">65 trên 100</meter>
```

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `min` | Giới hạn dưới của thang đo | `min="0"` |
| `max` | Giới hạn trên của thang đo | `max="100"` |
| `value` | Giá trị hiện tại cần biểu diễn | `value="65"` |

Một cách hiểu:

```text
min                 value                      max
 0 ──────────────────65────────────────────────100
```

Giá trị phải được hiểu trong **cùng đơn vị và cùng hệ thang đo** với `min` và `max`. Nếu `value` tính theo GB, đừng để `max` tính theo MB mà không quy đổi.

### 3.1. Những điều kiện nên bảo đảm

Trong HTML do bạn tạo:

- Khai báo số có cú pháp phù hợp; dùng **dấu chấm** cho phần thập phân, ví dụ `value="7.2"`.
- Đặt **`max` lớn hơn `min`**.
- Cung cấp `value` nằm trong khoảng từ `min` đến `max`.
- Không dùng một chuỗi như `"70%"` hoặc `"7,2"` thay cho số trong `value`.
- Nếu số đo **chưa có**, đừng phát minh `value="0"` chỉ để vẽ một thanh.

Ví dụ đúng:

```html
<meter min="0" max="1" value="0.7">70%</meter>

<meter min="-10" max="50" value="24">24 °C</meter>
```

Ví dụ cần sửa:

```html
<!-- Không đúng cách viết giá trị số của thuộc tính. -->
<meter min="0" max="100" value="70%">70%</meter>

<!-- Dấu phẩy không phải ký hiệu thập phân trong thuộc tính số. -->
<meter min="0" max="10" value="7,2">7,2 GB</meter>

<!-- Khoảng đo không hợp lý vì max nhỏ hơn min. -->
<meter min="100" max="0" value="50">50</meter>
```

Trình duyệt có quy tắc xử lý khi thuộc tính bị thiếu hoặc sai, nhưng **không nên phụ thuộc cơ chế sửa lỗi tự động** để tạo dữ liệu chính xác. Việc khai báo đầy đủ `min`, `max`, `value` giúp mã dễ đọc và dễ kiểm tra.

### 3.2. Có bắt buộc dùng thang từ 0 đến 100 không?

Không. `meter` mô tả **một khoảng bất kỳ đã biết**, ví dụ:

```html
<meter min="0" max="5" value="4.3">4,3 trên 5</meter>

<meter min="15" max="35" value="24">24 °C</meter>

<meter min="-20" max="50" value="12">12 °C</meter>
```

Không cần biến tất cả dữ liệu thành phần trăm. Khi muốn hiển thị phần trăm cho một thang bất kỳ, phép tính tổng quát là:

```text
tỷ lệ vị trí trong thang
  = (value - min) / (max - min) × 100%
```

Ví dụ `min=15`, `max=35`, `value=25` thì vị trí tương đối là **50% khoảng đo**, chứ không có nghĩa nhiệt độ “đạt 50%” về mặt vật lý.

### 3.3. Nội dung giữa `<meter>` và `</meter>`

`meter` **không phải phần tử rỗng**. Bạn nên viết thẻ đóng và có thể có nội dung văn bản:

```html
<meter min="0" max="5" value="4.3">
  Điểm 4,3 trên thang 5
</meter>
```

Đoạn chữ bên trong có thể giúp môi trường không hỗ trợ phần tử chuyên biệt vẫn có nội dung để hiển thị. Tuy vậy, cách trình duyệt và trình đọc màn hình xử lý nội dung bên trong `meter` có thể khác nhau. Với phép đo quan trọng, nên có **nhãn và giá trị văn bản rõ ràng bên cạnh**, không chỉ trông chờ vào thanh màu hoặc nội dung fallback.

## 4. `low`, `high` và `optimum`: ba thuộc tính khác nhau

Ba thuộc tính này **không thay đổi giới hạn chính của thang đo**. Chúng giúp trình duyệt phân biệt mức giá trị theo ý nghĩa đánh giá.

| Thuộc tính | Vai trò | Không nên hiểu nhầm là |
| --- | --- | --- |
| `low` | Mốc chia giữa vùng thấp và vùng trung gian | Giá trị nhỏ nhất; mức luôn luôn xấu |
| `high` | Mốc chia giữa vùng trung gian và vùng cao | Giá trị lớn nhất; mức luôn luôn tốt |
| `optimum` | Giá trị đại diện cho **vùng được coi là tối ưu/mong muốn** | Mặc định phải bằng `max` hoặc luôn là mục tiêu tiến độ |

Một khai báo mẫu:

```html
<meter
  min="0"
  max="100"
  low="40"
  high="80"
  optimum="90"
  value="65">
  65 trên 100
</meter>
```

Hình dung thang:

```text
    vùng thấp           vùng giữa            vùng cao
0 ────────────── 40 ───────────────── 80 ───────────100
                        ▲                         ▲
                     value 65                  optimum 90
```

Ở đây, `optimum="90"` cho biết **giá trị cao** là phía mong muốn của thang. Giá trị `65` thuộc vùng giữa nên có thể được trình duyệt thể hiện khác mức tối ưu.

### 4.1. Quy tắc khai báo ngưỡng

Trong một `meter` đã thiết kế đúng, hãy giữ:

```text
min ≤ low ≤ high ≤ max
min ≤ optimum ≤ max
min ≤ value ≤ max
```

Trong đó `max` phải lớn hơn `min` để khoảng đo có nghĩa.

Ví dụ:

```html
<meter
  min="0" max="100"
  low="50" high="85" optimum="20"
  value="72">
  Đã sử dụng 72%
</meter>
```

Điều này hợp lý cho **dung lượng đã dùng** nếu dùng ít là mục tiêu. Không có gì mâu thuẫn khi `optimum` nhỏ hơn `low`: chính thuộc tính đó cho biết **vùng thấp mới là vùng mong muốn**.

### 4.2. Phân biệt “vùng cao” và “vùng tốt”

Vùng thấp, vùng giữa và vùng cao là **vị trí số học**. Tốt/xấu phụ thuộc **ý nghĩa phép đo**:

- Điểm chất lượng: thường **cao hơn là tốt**.
- Dung lượng đã sử dụng: thường **thấp hơn là tốt**.
- Nhiệt độ bảo quản: có thể **vùng giữa là tốt**, quá lạnh hay quá nóng đều không mong muốn.

Vì vậy, **không được mặc định** `high` luôn là “mức tốt”, `low` luôn là “mức xấu”. `optimum` giúp xác định hướng mong muốn, còn văn bản giải thích giúp người dùng hiểu chính sách đánh giá.

### 4.3. Nếu không có ngưỡng nghiệp vụ thì sao?

Bạn **không bắt buộc** phải khai báo `low`, `high`, `optimum` cho mọi `meter`. Chúng hữu ích khi thang đo thực sự có vùng mong muốn hoặc ngưỡng cảnh báo.

Nếu chỉ cần hiển thị “4,3 trên 5” mà không có chính sách về điểm nào tốt, có thể dùng `min`, `max`, `value` và văn bản tương ứng. **Không bịa các ngưỡng 40%, 70%, 90% chỉ để làm thanh trông nhiều màu.**

## 5. Trường hợp 1: càng cao càng tốt

Giả sử một bảng đánh giá kỹ năng có thang điểm từ 0 đến 100. Điểm cao được coi là tốt.

```html
<label for="skill-score">Điểm kỹ năng HTML</label>
<meter
  id="skill-score"
  min="0"
  max="100"
  low="50"
  high="80"
  optimum="100"
  value="92">
  92 trên 100
</meter>
<p>92/100 điểm. Mức điểm cao là kết quả mong muốn.</p>
```

Ở đây:

- `min="0"` và `max="100"` định nghĩa thang.
- `low="50"` và `high="80"` chia các vùng điểm.
- `optimum="100"` xác định phía **cao** là vùng mong muốn.
- `value="92"` là kết quả đang biểu diễn.

Đây là các ngưỡng **minh họa theo một quy tắc đánh giá giả định**, không phải thang chuẩn bắt buộc cho mọi khóa học.

### 5.1. Cùng thang, khác giá trị

| Điểm | Vị trí so với mốc `low=50`, `high=80` | Diễn giải nghiệp vụ minh họa |
| ---: | --- | --- |
| 30 | Vùng thấp | Cần củng cố kiến thức |
| 65 | Vùng giữa | Có tiến bộ, chưa đến mức cao |
| 92 | Vùng cao | Thuộc phía mong muốn của thang |

Trình duyệt **có thể** dùng cách tô màu khác nhau theo ngưỡng và `optimum`, nhưng tên màu, đường viền và mức độ hiển thị không được bảo đảm đồng nhất giữa các trình duyệt. Nếu người dùng cần biết “Cần củng cố”, hãy viết **bằng văn bản**, không buộc họ đoán từ màu của meter.

### 5.2. Không nhầm với tiến trình học

“Điểm kiểm tra hiện tại: 92/100” có thể là `meter` vì đang biểu diễn **mức đánh giá**.

“Đã hoàn thành 92% tiến trình làm bài” thường nên dùng `progress` vì đang biểu diễn **mức hoàn thành một tác vụ**.

Hai con số cùng là 92% nhưng **ngữ nghĩa khác nhau**.

## 6. Trường hợp 2: càng thấp càng tốt

Dung lượng đã sử dụng là ví dụ điển hình: càng gần giới hạn, người dùng càng cần lưu ý.

Giả sử hạn mức là 10 GB, cảnh báo từ 8 GB và mức sử dụng mong muốn gần 2 GB.

```html
<label for="storage-used">Dung lượng lưu trữ đã sử dụng</label>
<meter
  id="storage-used"
  min="0"
  max="10"
  low="6"
  high="8"
  optimum="2"
  value="7.2">
  7,2 GB trên 10 GB
</meter>
<p>
  Đã dùng 7,2 GB trên 10 GB.
  Còn 2,8 GB dung lượng theo hạn mức hiện tại.
</p>
```

Trong ví dụ này:

- `optimum="2"` nằm trong **vùng thấp** → dùng ít là trạng thái mong muốn.
- `low="6"`, `high="8"` phân chia các vùng theo ngưỡng giả định.
- `value="7.2"` nằm ở vùng giữa, không phải ở trạng thái tối ưu.
- `max="10"` không có nghĩa 10 GB là mục tiêu cần đạt; nó là **giới hạn của thang**.

### 6.1. Tính phần còn lại cho đúng

Với cùng đơn vị:

```text
Hạn mức:       10,0 GB
Đã dùng:        7,2 GB
Còn lại:       10,0 - 7,2 = 2,8 GB
Tỷ lệ đã dùng: 7,2 / 10,0 × 100 = 72%
```

Thông tin “Còn 2,8 GB” cần được xác nhận từ cùng dữ liệu hoặc quy tắc của hệ thống. Nếu có dung lượng dự phòng, bộ nhớ bị giữ chỗ hoặc giới hạn theo gói, con số còn lại theo thực tế có thể khác phép trừ đơn giản. Đừng hiển thị một kết quả tự tính nếu nghiệp vụ đo dung lượng không theo cách đó.

### 6.2. Khi dung lượng vượt hạn mức

Nếu máy chủ báo **11 GB đã sử dụng trên hạn mức 10 GB**, đừng đơn giản viết `value="11" max="10"` rồi giả định meter sẽ truyền đạt đúng tình trạng vượt mức.

Một `meter` dùng cho khoảng 0–10 không thể hiện đầy đủ ý nghĩa **“đã vượt giới hạn”** bằng một giá trị ngoài khoảng như thế. Cần:

1. Hiển thị văn bản: “Đã dùng 11 GB, vượt hạn mức 1 GB”.
2. Tính lại khoảng đo nếu sản phẩm có một thang riêng cho mức vượt.
3. Tránh làm người dùng hiểu nhầm rằng số đo chỉ là 10 GB do thanh đã đầy.
4. Cung cấp hành động thực tế nếu có, ví dụ “Quản lý tệp”.

Văn bản dữ liệu phải **trung thực**, kể cả khi thanh đồ họa đã tới giới hạn.

## 7. Trường hợp 3: vùng giữa là tốt

Nhiệt độ bảo quản trong một hệ thống minh họa được đo trên thang 0–50 °C. Nhóm vận hành giả định **18–28 °C** là vùng mong muốn; thấp hơn hoặc cao hơn đều cần xem xét.

```html
<label for="room-temp">Nhiệt độ khu bảo quản</label>
<meter
  id="room-temp"
  min="0"
  max="50"
  low="18"
  high="28"
  optimum="23"
  value="24">
  24 °C
</meter>
<p>
  Nhiệt độ hiện tại 24 °C.
  Khoảng mục tiêu trong ví dụ: 18–28 °C.
</p>
```

Với `optimum="23"` nằm giữa `low=18` và `high=28`, **vùng giữa là vùng tối ưu**. Một giá trị rất thấp hoặc rất cao có thể đều ở vùng kém phù hợp.

**Các ngưỡng nhiệt độ ở đây chỉ là dữ kiện minh họa để học HTML**, không phải hướng dẫn bảo quản thuốc, thực phẩm hoặc vật liệu có yêu cầu an toàn chuyên biệt.

### 7.1. Vì sao cần văn bản đi kèm?

Một người dùng trình đọc màn hình có thể nghe được tên và giá trị hiện tại của meter, nhưng không chắc hệ thống hỗ trợ sẽ công bố mọi ngưỡng `low`/`high`/`optimum` như người viết mong muốn.

Văn bản “Khoảng mục tiêu 18–28 °C; hiện tại 24 °C” cung cấp thông tin có thể hiểu mà không cần dựa vào màu sắc hay giao diện đồ họa.

### 7.2. Khi dữ liệu đo sai hoặc mất kết nối

Nếu cảm biến ngừng gửi dữ liệu, **không tự đưa giá trị về 0 °C**. Số 0 là một phép đo cụ thể, có thể làm người dùng hiểu rằng nhiệt độ đang cực thấp.

Hãy hiển thị “Chưa nhận được số đo mới” và thời điểm cập nhật nếu có. Có thể giữ **số đo cuối cùng** kèm nhãn rõ “Cập nhật lần cuối”, nhưng không trình bày nó như dữ liệu đang trực tiếp theo thời gian thực.

## 8. `meter` so với `progress`, `output` và `input type="range"`

Đây là nhóm phần tử dễ nhầm vì chúng đều có thể liên quan đến con số.

| Phần tử | Vai trò ngữ nghĩa | Người dùng có chỉnh trực tiếp không? | Ví dụ |
| --- | --- | --- | --- |
| `meter` | Phép đo/trạng thái trên thang **đã biết giới hạn** | Không | Đã dùng 72% dung lượng |
| `progress` | **Tiến độ hoàn thành** một công việc | Không | Tải tệp xong 72% |
| `output` | **Kết quả** của phép tính hoặc hành động | Không, là nơi hiển thị | Tổng tiền 150.000 đồng |
| `input type="range"` | Điều khiển nhập/chọn một giá trị trong khoảng | **Có** | Chọn độ sáng mong muốn |
| `input type="number"` | Điều khiển nhập số | **Có** | Nhập số lượng cần mua |
| Văn bản thường | Trình bày thông tin không cần cấu trúc thang | Không | Mã đơn hàng 1042 |

### 8.1. So sánh cùng một con số 72

```html
<p>
  <label for="usage">Dung lượng đã sử dụng</label>
  <meter id="usage" min="0" max="100" value="72">
    72%
  </meter>
  72%
</p>

<p>
  <label for="upload-progress">Tiến độ tải lên</label>
  <progress id="upload-progress" max="100" value="72">
    72%
  </progress>
  72%
</p>
```

**Phần đầu:** 72% là trạng thái sử dụng lưu trữ. Nếu người dùng không làm gì, con số vẫn mô tả mức tài nguyên đã dùng.

**Phần sau:** 72% là một tác vụ tải lên đang diễn ra. Khi công việc hoàn tất, tiến trình có thể đạt 100%.

Dùng `meter` để vẽ tiến độ upload chỉ vì thanh trông đẹp sẽ làm mất ngữ nghĩa phù hợp.

### 8.2. Một kết quả biểu mẫu có thể kết hợp `output` và `meter`

Giả sử người dùng nhập số bài đã hoàn thành và hệ thống tính **tỷ lệ kết quả trên thang 0–100%**. `output` có thể hiển thị kết quả tính, còn `meter` thể hiện vị trí của kết quả trên thang.

```html
<p>
  Tỷ lệ hoàn thành theo phép tính:
  <output id="percent-result">70%</output>
</p>

<label for="percent-meter">Mức tỷ lệ trên thang 100%</label>
<meter id="percent-meter" min="0" max="100" value="70">
  70%
</meter>
```

Tuy nhiên, nếu con số “70%” là **tiến độ của một nhiệm vụ**, `progress` sẽ thường có ngữ nghĩa đúng hơn. Việc một con số do biểu mẫu tính ra **không tự biến nó thành `meter`**; vẫn phải xét ý nghĩa đo lường.

### 8.3. `meter` không phải một trường dữ liệu để máy chủ nhận

`meter` có thể được liên kết với một `label`, nhưng nó **không phải điều khiển nhập liệu**. Nó không tự cung cấp cặp tên–giá trị của biểu mẫu như `input name`.

Ví dụ:

```html
<form action="/cau-hinh" method="post">
  <label for="target-usage">Ngưỡng sử dụng mong muốn</label>
  <input
    id="target-usage"
    name="target_usage"
    type="number"
    min="0"
    max="100"
    value="50">

  <p>
    <label for="actual-usage">Sử dụng hiện tại</label>
    <meter
      id="actual-usage"
      min="0"
      max="100"
      value="72">
      72%
    </meter>
  </p>

  <button type="submit">Lưu ngưỡng</button>
</form>
```

Khi gửi, dữ liệu nhập chính là **`target_usage`**, không phải giá trị `72` trong `meter`. Máy chủ phải tự xác định mức sử dụng thực từ dữ liệu đáng tin cậy thay vì lấy một thanh hiển thị làm dữ liệu xác thực.

## 9. Tên có thể truy cập: `label`, số đo và đơn vị

Một `meter` chỉ có thanh màu nhưng không có tên rõ ràng khiến người dùng khó biết nó đo **đại lượng gì**.

Cách nên dùng:

```html
<label for="quota-meter">Dung lượng đã sử dụng</label>
<meter id="quota-meter" min="0" max="20" value="13">
  13 GB trên 20 GB
</meter>
<span>13 GB trên 20 GB, tương đương 65% hạn mức.</span>
```

Trong HTML, `meter` là phần tử có thể được gắn nhãn bằng `label`. Khi `for` trỏ đúng `id` của meter, trình duyệt và công nghệ hỗ trợ có cơ sở để xác định **tên của phép đo**.

### 9.1. Tên và giá trị là hai thông tin khác nhau

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Tên | “Dung lượng đã sử dụng” | Giải thích **đang đo gì** |
| Giá trị | “13 GB” | Diễn đạt **số đo hiện tại** |
| Thang | “trên 20 GB” | Giải thích **mức tối đa** |
| Tỷ lệ | “65%” | Hỗ trợ hình dung vị trí tương đối |
| Ngưỡng | “Cảnh báo từ 16 GB” | Diễn đạt **ý nghĩa nghiệp vụ** |

Phần tử `meter` có thể giúp công nghệ hỗ trợ nhận biết giá trị và giới hạn, nhưng mức công bố cụ thể phụ thuộc trình duyệt, hệ điều hành và trình đọc màn hình. **Đừng phụ thuộc vào giả định người dùng sẽ nghe đầy đủ đơn vị hoặc ngưỡng mà bạn chỉ viết trong thuộc tính số**.

### 9.2. Khi có nhiều meter trên cùng trang

Ví dụ trang chứa ba giới hạn khác nhau:

```html
<ul>
  <li>
    <label for="storage">Dung lượng lưu trữ</label>
    <meter id="storage" min="0" max="10" value="7">7/10 GB</meter>
    <span>7 GB đã dùng trên 10 GB.</span>
  </li>
  <li>
    <label for="bandwidth">Lưu lượng tháng này</label>
    <meter id="bandwidth" min="0" max="100" value="45">
      45/100 GB
    </meter>
    <span>45 GB trên hạn mức 100 GB.</span>
  </li>
  <li>
    <label for="api-quota">Yêu cầu API đã sử dụng</label>
    <meter id="api-quota" min="0" max="1000" value="810">
      810 trên 1.000
    </meter>
    <span>810 yêu cầu trên giới hạn 1.000 yêu cầu.</span>
  </li>
</ul>
```

Không đặt cả ba nhãn chỉ là “Mức sử dụng”. Nếu người dùng duyệt theo danh sách phần tử có thể truy cập, họ cần biết **đại lượng nào** ở từng vị trí. ID phải duy nhất trong tài liệu.

### 9.3. Có thể dùng `aria-label` khi không có nhãn hiển thị không?

Khi giao diện thật sự không có chỗ cho một `label` nhìn thấy, `aria-label` hoặc `aria-labelledby` có thể cung cấp tên theo cơ chế ARIA trong các trường hợp phù hợp. Tuy nhiên, **nhãn hiển thị bằng chữ thường tốt hơn**, đặc biệt với phép đo và đơn vị mà mọi người đều cần hiểu.

```html
<p id="quality-title">Điểm chất lượng kết nối</p>
<meter
  aria-labelledby="quality-title"
  min="0"
  max="5"
  value="4.2">
  4,2 trên 5
</meter>
```

Không gắn nhiều tên trái ngược nhau như nhãn hiển thị “Dung lượng đã dùng” nhưng `aria-label="Tốc độ mạng"`. Tên có thể truy cập và nội dung nhìn thấy phải thống nhất về ý nghĩa.

## 10. Nội dung bên trong `meter` và phương án văn bản dự phòng

Ví dụ:

```html
<meter min="0" max="100" value="72">
  Đã sử dụng 72%
</meter>
```

Phần chữ bên trong có thể được hiển thị như văn bản thay thế ở môi trường không hỗ trợ `meter`. Trong trình duyệt hỗ trợ, phần tử có thể được render thành một thanh đo riêng; **không bảo đảm chuỗi bên trong luôn xuất hiện như một nhãn ở cạnh thanh**.

Với thông tin quan trọng, nên dùng:

```html
<p>
  <label for="usage-meter">Mức sử dụng bộ nhớ</label>
  <meter id="usage-meter" min="0" max="100" value="72">
    72%
  </meter>
</p>
<p>Đã dùng 72% dung lượng. Cảnh báo khi vượt 85%.</p>
```

Cách này đáp ứng hai mục tiêu:

1. `meter` cung cấp **ngữ nghĩa phép đo** trong HTML.
2. Đoạn văn bên ngoài truyền đạt **giá trị và chính sách cảnh báo** không phụ thuộc màu sắc hoặc thanh đồ họa.

### 10.1. Khi nội dung là một mức phân loại

Nếu hệ thống tính “Tốt”, “Cần chú ý”, “Vượt mức” dựa trên số đo, hãy viết mức phân loại cạnh meter:

```html
<label for="quota-state">Dung lượng sử dụng</label>
<meter
  id="quota-state"
  min="0"
  max="100"
  low="60"
  high="85"
  optimum="20"
  value="91">
  91%
</meter>
<p>
  Đã sử dụng 91% hạn mức.
  <strong>Vượt ngưỡng cảnh báo 85%.</strong>
</p>
```

Đừng dựa vào việc thanh đổi thành đỏ hoặc vàng. Màu sắc là **thông tin bổ sung**, không phải cách duy nhất để báo tình trạng.

### 10.2. Khi chưa biết số đo

Không nên:

```html
<!-- Sai ý nghĩa nếu 0 chỉ là dữ liệu giả khi chưa đo được. -->
<meter min="0" max="100" value="0">0%</meter>
```

Nếu chưa biết giá trị:

```html
<p>
  Dung lượng hiện tại: <strong>Chưa có dữ liệu.</strong>
</p>
<p>
  Hãy thử tải lại trạng thái hoặc liên hệ bộ phận hỗ trợ
  nếu số đo tiếp tục không khả dụng.
</p>
```

Một phép đo chưa xác định **không phải** giá trị 0. Nếu đó là một tiến trình đang chạy nhưng chưa thể ước lượng hoàn thành, cân nhắc `progress` ở trạng thái không xác định; đừng dùng meter giả.

## 11. Ví dụ hoàn chỉnh: trang tổng quan dung lượng tệp

Tình huống: một ứng dụng quản lý tệp cho biết hai chỉ số có thang đo rõ ràng:

- Lưu trữ: đã dùng **7,2 GB trên 10 GB**; cao hơn 8 GB cần cảnh báo.
- Số lượng tệp: đang có **420 tệp trên giới hạn 500 tệp**; muốn sử dụng ít để còn chỗ.

Trang dưới đây sử dụng HTML ngữ nghĩa để người dùng vẫn thấy thông tin mà không cần JavaScript tùy chỉnh.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tình trạng dung lượng | WEB_HTML</title>
  <meta
    name="description"
    content="Bảng tổng quan mức sử dụng dung lượng và số tệp.">

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 52rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .metrics {
      display: grid;
      grid-template-columns: repeat(
        auto-fit,
        minmax(min(100%, 18rem), 1fr)
      );
      gap: 1.5rem;
      margin-block: 1.5rem;
    }

    .metric {
      border: 1px solid #888;
      border-radius: 0.5rem;
      padding: 1rem;
    }

    .metric label {
      display: block;
      font-weight: 700;
      margin-block-end: 0.5rem;
    }

    .metric meter {
      display: block;
      width: 100%;
      max-width: 100%;
      min-height: 1rem;
    }

    .metric p {
      margin-block-end: 0;
    }

    a:focus-visible {
      outline: 3px solid #0753bf;
      outline-offset: 3px;
    }
  </style>
</head>

<body>
  <main>
    <h1>Tình trạng sử dụng tệp</h1>
    <p>
      Các số đo được hệ thống cung cấp tại thời điểm
      hiển thị trang; chúng có thể thay đổi sau đó.
    </p>

    <div class="metrics">
      <section class="metric" aria-labelledby="space-heading">
        <h2 id="space-heading">Dung lượng lưu trữ</h2>

        <label for="space-meter">Dung lượng đã dùng</label>
        <meter
          id="space-meter"
          min="0"
          max="10"
          low="6"
          high="8"
          optimum="2"
          value="7.2">
          7,2 GB trên 10 GB
        </meter>

        <p>
          Đã dùng 7,2 GB trên 10 GB (72%).
          Ngưỡng cảnh báo: từ 8 GB.
        </p>

        <p><a href="/tep/quan-ly">Quản lý tệp</a></p>
      </section>

      <section class="metric" aria-labelledby="files-heading">
        <h2 id="files-heading">Số lượng tệp</h2>

        <label for="files-meter">Tệp đang lưu</label>
        <meter
          id="files-meter"
          min="0"
          max="500"
          low="300"
          high="450"
          optimum="100"
          value="420">
          420 trên 500 tệp
        </meter>

        <p>
          Đang lưu 420 trên giới hạn 500 tệp (84%).
          Còn 80 vị trí theo giới hạn này.
        </p>

        <p><a href="/tep/danh-sach">Xem danh sách tệp</a></p>
      </section>
    </div>

    <p>
      Nếu dữ liệu chưa cập nhật, hãy kiểm tra lại
      trạng thái trước khi tải tệp dung lượng lớn.
    </p>
  </main>
</body>
</html>
```

### 11.1. Phân tích cấu trúc

1. `main` chứa nội dung chính của trang, `h1` và `h2` tạo hệ thống tiêu đề.
2. Mỗi `meter` có **tên rõ ràng** qua `label for`.
3. Thang đo dùng **đúng đơn vị**: GB cho dung lượng và số tệp cho giới hạn số lượng.
4. `optimum` nhỏ hơn các ngưỡng vì đây là **số lượng đã sử dụng**, dùng ít là mong muốn.
5. Văn bản bên ngoài meter cho biết **giá trị, tỷ lệ và ngưỡng cảnh báo**.
6. `a href` cung cấp hành động thật để quản lý tệp, không chỉ là một thanh đồ họa.
7. CSS Grid chỉ điều khiển bố cục. Khi CSS không tải, các phần tử vẫn có nghĩa và theo thứ tự đọc tự nhiên.
8. Không có JavaScript vẫn đọc được dữ liệu được render trong HTML. Hệ thống thực tế cần cung cấp số đo hợp lệ ở thời điểm tạo trang.

### 11.2. Điều ví dụ chưa làm

Các đường dẫn `/tep/quan-ly` và `/tep/danh-sach` chỉ là ví dụ; ứng dụng thật phải có trang đích tương ứng. Bài học không tạo cơ sở dữ liệu, dịch vụ đo lưu trữ hoặc cơ chế cập nhật thời gian thực.

Các ngưỡng 6/8 GB, 300/450 tệp là **chính sách minh họa**. Trong sản phẩm thật, chúng phải do yêu cầu nghiệp vụ quyết định và được mô tả đúng với người dùng.

### 11.3. Nếu dữ liệu đến từ máy chủ

Khi render HTML động, máy chủ cần:

- Xác định người dùng và hạn mức mà họ được phép xem.
- Đọc dữ liệu đã được xác minh từ hệ thống đo.
- Chuẩn hóa số theo **cùng đơn vị**, giữ giá trị trong phạm vi hiển thị.
- Escape dữ liệu văn bản khi đưa vào HTML.
- Hiển thị thời điểm cập nhật hoặc thông báo dữ liệu có thể đã cũ khi thích hợp.
- Không giả định `meter` tự gọi API, kiểm tra hạn mức hoặc thực hiện hành động quản lý tệp.

## 12. Phân biệt dung lượng đã dùng với tiến độ tải tệp

Cùng một trang quản lý tệp có thể cần **cả meter và progress**.

### 12.1. Meter: trạng thái tài nguyên

```html
<p>
  <label for="storage-meter">Bộ nhớ đã sử dụng</label>
  <meter
    id="storage-meter"
    min="0"
    max="100"
    value="72">
    72%
  </meter>
  72% hạn mức.
</p>
```

Đây là lượng tài nguyên hiện đang chiếm, không có lời hứa rằng nó sẽ tăng đều đến 100%.

### 12.2. Progress: tiến độ của tác vụ tải lên

```html
<p>
  <label for="file-upload-progress">Đang tải tài liệu lên</label>
  <progress id="file-upload-progress" max="100" value="72">
    72%
  </progress>
  Đã tải 72% dữ liệu của tệp.
</p>
```

Đây là **tiến độ hoàn thành việc tải**. Sau khi thành công, tiến trình có thể đạt 100% rồi biến mất hoặc chuyển sang trạng thái “Đã tải lên”.

### 12.3. Sau khi upload xong, số đo sử dụng có thể đổi

```text
Trước upload:
  Meter dung lượng đã dùng = 7,2 / 10 GB

Trong upload:
  Progress tải tệp = 0% → 100%

Sau upload thành công và hệ thống cập nhật:
  Meter dung lượng đã dùng = 8,1 / 10 GB
```

Đây là ví dụ minh họa; không suy luận rằng mọi tệp được tải đều làm dung lượng tăng đúng bằng kích thước tệp, vì có thể có nén, nhân bản hoặc quy tắc tính khác.

**Không đưa tiến độ upload vào `meter` chỉ vì cả hai cần một thanh**, và cũng không dùng `progress` để mô tả dung lượng đang chiếm khi không có tác vụ tiến hành.

## 13. Cập nhật `meter` bằng JavaScript một cách an toàn

HTML cho phép JavaScript đọc và thay đổi các thuộc tính tương ứng qua DOM API.

Ví dụ trang có dữ liệu ban đầu:

```html
<label for="bandwidth-meter">Băng thông đã sử dụng</label>
<meter
  id="bandwidth-meter"
  min="0"
  max="100"
  low="60"
  high="85"
  optimum="20"
  value="45">
  45 GB trên 100 GB
</meter>
<p id="bandwidth-description">
  Đã dùng 45 GB trên 100 GB.
</p>
```

JavaScript minh họa cập nhật từ một giá trị đã được kiểm tra:

```js
const meter = document.querySelector("#bandwidth-meter");
const description = document.querySelector("#bandwidth-description");

function updateBandwidth(usedGb, quotaGb) {
  if (!meter || !description) return;

  if (
    !Number.isFinite(usedGb) ||
    !Number.isFinite(quotaGb) ||
    quotaGb <= 0 ||
    usedGb < 0 ||
    usedGb > quotaGb
  ) {
    description.textContent =
      "Chưa có số đo hợp lệ để cập nhật mức sử dụng.";
    return;
  }

  meter.min = 0;
  meter.max = quotaGb;

  // Ngưỡng được định nghĩa theo tỉ lệ của hạn mức mới.
  meter.low = quotaGb * 0.6;
  meter.high = quotaGb * 0.85;
  meter.optimum = quotaGb * 0.2;

  meter.value = usedGb;

  const usedText = usedGb.toLocaleString("vi-VN");
  const quotaText = quotaGb.toLocaleString("vi-VN");
  description.textContent =
    "Đã dùng " + usedText + " GB trên " + quotaText + " GB.";
}

updateBandwidth(72, 100);
```

Điểm quan trọng:

- Kiểm tra `Number.isFinite` và điều kiện phạm vi trước khi áp dụng.
- Đặt `min`/`max` trước rồi cập nhật các ngưỡng và `value`.
- Dùng `textContent` để cập nhật **văn bản**, tránh tạo HTML từ giá trị không tin cậy.
- Định dạng con số bằng `toLocaleString("vi-VN")` **cho văn bản hiển thị**, nhưng `meter.value` vẫn nhận số theo quy tắc của JavaScript.
- Nếu dữ liệu không hợp lệ, không thay thanh thành một số giả. Cần bổ sung nhãn **số đo cũ hay mới** nếu ứng dụng tiếp tục hiển thị meter sau lỗi.
- Chức năng này chỉ là **tăng cường**: nội dung ban đầu vẫn có `meter` và văn bản.

### 13.1. Cẩn thận với dữ liệu lỗi thời

Nếu gọi API lấy số liệu mới mà yêu cầu thất bại, một cách làm sai là:

```js
// Không nên dùng 0 để thay cho lỗi không có dữ liệu.
meter.value = 0;
```

Điều đó biến “không tải được số liệu” thành “không sử dụng gì”. Hai trạng thái khác nhau.

Tốt hơn, ứng dụng có thể hiển thị:

```html
<p role="status">
  Không lấy được số liệu mới. Giá trị hiển thị là
  dữ liệu cập nhật lần cuối, không phải số đo trực tiếp.
</p>
```

Nếu không có số đo đáng tin nào, hãy **ẩn/không tạo meter của phép đo hiện thời** và trình bày thông báo chưa có dữ liệu.

### 13.2. Meter tự cập nhật có cần vùng thông báo động không?

Nếu số đo cập nhật liên tục vài lần mỗi giây, không nên biến mọi thay đổi thành một `role="alert"` hoặc vùng live region đọc liên tục. Điều đó có thể làm trình đọc màn hình bị quá tải.

Cần phân biệt:

- **Giá trị đang đo**: có thể cập nhật trên meter và văn bản.
- **Sự kiện có ý nghĩa**: vượt ngưỡng cảnh báo, hết dung lượng, mất kết nối.
- **Thông báo cho công nghệ hỗ trợ**: nên được thiết kế theo tần suất, mức độ quan trọng và điều kiện thực tế.

Nếu ngưỡng bị vượt, một thông báo chữ rõ ràng có thể hữu ích hơn việc lặp lại mọi lần giá trị tăng 0,1.

## 14. Ví dụ tương tác có thể chạy: điều chỉnh phép đo để quan sát

Đôi khi người học muốn thay đổi giá trị mô phỏng để quan sát meter. Việc **chỉnh giá trị** phải dùng một điều khiển nhập, còn `meter` dùng để **hiển thị kết quả**.

HTML:

```html
<section aria-labelledby="demo-title">
  <h2 id="demo-title">Minh họa ngưỡng dung lượng</h2>

  <p>
    <label for="demo-meter">Dung lượng đã sử dụng</label>
    <meter
      id="demo-meter"
      min="0"
      max="100"
      low="60"
      high="85"
      optimum="20"
      value="45">
      45%
    </meter>
  </p>

  <p id="demo-state">Đang sử dụng 45% hạn mức.</p>

  <!-- Chỉ hiện khi JavaScript đã khởi tạo được. -->
  <div id="interactive-demo" hidden>
    <label for="usage-input">Thử chọn mức sử dụng</label>
    <input
      id="usage-input"
      type="range"
      min="0"
      max="100"
      value="45"
      step="5">
    <output id="usage-output" for="usage-input">45%</output>
  </div>
</section>
```

JavaScript:

```js
const interactive = document.querySelector("#interactive-demo");
const range = document.querySelector("#usage-input");
const meter = document.querySelector("#demo-meter");
const output = document.querySelector("#usage-output");
const state = document.querySelector("#demo-state");

if (interactive && range && meter && output && state) {
  interactive.hidden = false;

  range.addEventListener("input", () => {
    const value = Number(range.value);
    meter.value = value;
    output.value = value + "%";

    let meaning = "Trong vùng sử dụng thấp.";
    if (value > 85) {
      meaning = "Đã vượt ngưỡng cảnh báo 85%.";
    } else if (value > 60) {
      meaning = "Mức sử dụng đang tăng.";
    }

    state.textContent =
      "Đang sử dụng " + value + "% hạn mức. " + meaning;
  });
}
```

Đây là **mô phỏng ngưỡng**, không phải phép đo thật từ hệ thống. `range` là thành phần cho người dùng **điều chỉnh**; `meter` là thành phần **phản ánh kết quả**. `output` hiển thị giá trị đầu ra dạng chữ.

**Nếu JavaScript bị tắt hoặc không tải**, `interactive-demo` vẫn ẩn nhưng `meter` và câu “45% hạn mức” từ HTML ban đầu còn nguyên. Trang không để lộ một slider không hoạt động. Nếu trình duyệt hiện thông tin ngưỡng khác cách đọc từ JS, hãy kiểm tra và thống nhất chính sách ứng dụng.

## 15. Định dạng số, phần trăm và đơn vị đo

### 15.1. Con số trong thuộc tính khác con số cho người đọc

Trong nguồn HTML:

```html
<meter min="0" max="10" value="7.2">7,2 GB</meter>
```

- `value="7.2"`: dạng số máy hiểu, phần thập phân dùng **dấu chấm**.
- `7,2 GB`: văn bản tiếng Việt, phần thập phân được viết bằng **dấu phẩy** theo quy ước trình bày.

Đừng lấy chuỗi đã định dạng `"7,2 GB"` rồi gán trực tiếp vào thuộc tính `value`.

### 15.2. Thang đo không phải lúc nào cũng là phần trăm

Ví dụ điểm từ 0–5:

```html
<label for="review-score">Điểm đánh giá trung bình</label>
<meter id="review-score" min="0" max="5" value="4.3">
  4,3 trên 5
</meter>
<p>Điểm đánh giá: 4,3/5.</p>
```

Có thể đổi 4,3/5 thành 86% theo phép tính, nhưng người dùng cần biết **thang điểm gốc**. Nếu sản phẩm đang so sánh điểm trên thang 5, giữ cách viết “4,3/5” thường rõ hơn chỉ ghi “86%”.

### 15.3. Dung lượng và đơn vị nhất quán

Ví dụ:

```text
Hạn mức: 10 GB
Đã dùng: 7,2 GB
Tỷ lệ:   72%
```

Nếu dữ liệu máy chủ tính bằng byte và hạn mức theo GiB, hãy quy đổi **cùng chuẩn đơn vị** trước khi tính tỷ lệ. Các nhãn `GB` và `GiB` không nhất thiết đồng nghĩa. Không trộn chúng trong một phép tính mà không giải thích quy đổi.

### 15.4. Không dùng `value` làm chuỗi mô tả

Không đúng:

```html
<meter min="0" max="100" value="Cảnh báo: 92%">
  Cảnh báo: 92%
</meter>
```

Nên dùng:

```html
<label for="warning-meter">Mức sử dụng dung lượng</label>
<meter id="warning-meter" min="0" max="100"
       low="60" high="85" optimum="20" value="92">
  92%
</meter>
<p><strong>Cảnh báo:</strong> đã dùng 92% hạn mức.</p>
```

Giữ **dữ liệu số** trong thuộc tính và **thông điệp cho con người** trong HTML văn bản.

## 16. Màu sắc, CSS và thiết kế responsive

Trình duyệt thường có kiểu hiển thị mặc định cho `meter`, có thể thay đổi theo hệ điều hành, ngưỡng và lựa chọn giao diện của người dùng.

### 16.1. CSS cơ bản nên tập trung vào bố cục

```css
.measurement {
  max-width: 28rem;
}

.measurement label {
  display: block;
  margin-block-end: 0.375rem;
}

.measurement meter {
  display: block;
  width: 100%;
  max-width: 100%;
  min-height: 1rem;
}

.measurement p {
  margin-block: 0.5rem 0;
}
```

Các quy tắc này làm meter dễ nhìn và tránh tràn vùng chứa. Chúng **không làm thay đổi** giá trị ngữ nghĩa của `min`, `max`, `low`, `high`, `optimum`.

### 16.2. Các pseudo-element riêng của trình duyệt

Một số trình duyệt có những pseudo-element để tùy biến phần thanh meter, ví dụ họ tiền tố `::-webkit-meter-*`. Tuy nhiên, cơ chế này **không phải một giao diện CSS thống nhất giữa mọi trình duyệt**. Nếu cần thiết kế riêng:

1. Kiểm tra các trình duyệt mục tiêu.
2. Giữ ý nghĩa khi stylesheet không tải.
3. Không chỉ dựa vào màu nền và hiệu ứng chuyển động.
4. Thử chế độ tương phản cao, zoom và thiết bị hỗ trợ.
5. Đảm bảo phần văn bản vẫn hiển thị đúng khi meter có giao diện mặc định.

Đừng thay `meter` bằng một `div` tô nền chỉ để làm theo hình mẫu CSS, rồi bỏ đi toàn bộ ngữ nghĩa phép đo mà trình duyệt cung cấp.

### 16.3. Không dựa chỉ vào màu

Giả sử mức sử dụng 95% khiến thanh chuyển đỏ. Người dùng có thể:

- Không nhận biết sự khác nhau giữa các màu.
- Dùng chế độ đơn sắc hoặc tương phản cao.
- Sử dụng trình đọc màn hình.
- Xem khi trang đang tải CSS chưa xong.

Vì vậy hãy đặt thông điệp:

```html
<p>
  Đã sử dụng 95% dung lượng.
  <strong>Gần chạm giới hạn 100%.</strong>
</p>
```

Màu sắc hỗ trợ nhận biết, **không thay cho chữ và số**.

## 17. Dữ liệu đến chậm, lỗi mạng và số đo lỗi thời

Một trang có `meter` có thể được render từ dữ liệu máy chủ hoặc cập nhật bằng API. Trong cả hai trường hợp, cần phân biệt **dữ liệu chính xác**, **dữ liệu cũ** và **không có dữ liệu**.

| Trạng thái | Cách trình bày phù hợp |
| --- | --- |
| Có số đo mới hợp lệ | Hiển thị meter, giá trị, thang và thời điểm cập nhật nếu cần |
| Đang yêu cầu dữ liệu mới, còn số đo cũ | Có thể giữ số đo cũ nhưng ghi rõ “Dữ liệu cập nhật lần cuối” |
| Chưa bao giờ nhận số đo | Hiển thị “Chưa có dữ liệu”, không đặt meter với giá trị giả |
| Máy chủ gửi giá trị không hợp lệ | Không nhét chuỗi sai vào `value`; báo trạng thái dữ liệu cần kiểm tra |
| Giới hạn/quota thay đổi | Tính lại `max` và ngưỡng, xác định lại tỷ lệ |
| Giá trị thực vượt giới hạn | Báo rõ mức vượt bằng văn bản; không làm người dùng hiểu nhầm do thanh bị đầy |

### 17.1. Khi CSS lỗi

Văn bản, `label`, các heading và `meter` vẫn có cấu trúc HTML. Tùy trình duyệt, meter có thể hiển thị với kiểu mặc định; nội dung số và cảnh báo **không nên phụ thuộc vào CSS**.

### 17.2. Khi JavaScript lỗi

Nếu HTML ban đầu đã có giá trị thực từ máy chủ, người dùng vẫn đọc được phép đo tại thời điểm tải trang. Một giao diện chỉ tạo toàn bộ meter **sau khi script tải thành công** có thể không có gì để đọc khi script lỗi.

Đối với dữ liệu quan trọng, hãy ưu tiên cung cấp **nội dung nền tảng từ HTML**, sau đó dùng JavaScript để cập nhật khi có dữ liệu mới.

### 17.3. Khi người dùng tải lại trang

Nếu mức sử dụng thay đổi giữa hai lần tải, số liệu mới có thể khác. Điều đó không nhất thiết là lỗi. Tuy nhiên, khi người dùng ra quyết định theo số đo (ví dụ tải thêm tệp), máy chủ vẫn phải kiểm tra **hạn mức thực tế ở thời điểm thao tác**, không tin vào meter cũ đang hiển thị.

## 18. Kiểm tra bằng DevTools, DOM và công nghệ hỗ trợ

### 18.1. Kiểm tra cấu trúc nguồn HTML

Trong **View Page Source**:

- Có phần tử `meter` với `value`, `min`, `max` đúng ý nghĩa không?
- Có ngưỡng `low`, `high`, `optimum` nếu ứng dụng thực sự có chính sách vùng tốt/xấu không?
- Có nhãn và giá trị bằng chữ bên ngoài thanh không?
- Có nhầm `meter` với `progress` cho tiến độ một tác vụ không?
- Có giá trị giả bằng 0 khi số đo chưa có không?

### 18.2. Kiểm tra giá trị trong Console

Ví dụ mã:

```js
const meters = [...document.querySelectorAll("meter")];

console.table(
  meters.map((meter) => ({
    label: meter.labels?.[0]?.textContent?.trim() ?? "",
    value: meter.value,
    min: meter.min,
    max: meter.max,
    low: meter.low,
    high: meter.high,
    optimum: meter.optimum
  }))
);
```

Mã này giúp xem các giá trị DOM. Nó **không tự đánh giá** giá trị nào “tốt” hay “xấu”: điều đó cần biết quy tắc nghiệp vụ và ý nghĩa phép đo.

**Lưu ý:** thuộc tính `labels` của `meter` cho phép truy xuất các phần tử `label` được liên kết trong môi trường hỗ trợ. Nếu không có nhãn, cần xem lại cách đặt tên có thể truy cập.

### 18.3. Kiểm tra giá trị đặt từ mã nguồn và API

Thử:

```js
const meter = document.querySelector("meter");

if (meter) {
  console.log("Giá trị:", meter.value);
  console.log("Giới hạn:", meter.min, meter.max);
  console.log("Ngưỡng:", meter.low, meter.high, meter.optimum);
  console.log("Tên label:", [...meter.labels]
    .map((label) => label.textContent.trim()));
}
```

Nếu DOM cho thấy giá trị sai, kiểm tra dữ liệu nguồn và phép quy đổi. Đừng chỉ dựa vào độ dài thanh để kết luận nó đã phản ánh chính xác.

### 18.4. Accessibility tree và trình đọc màn hình

Hãy kiểm tra:

1. Meter có **vai trò đo lường** thích hợp thay vì chỉ là một `div` không tên?
2. **Tên** có nhận diện đúng đại lượng, ví dụ “Dung lượng đã sử dụng”?
3. **Giá trị hiện tại và giới hạn** có được công bố theo cách có thể hiểu?
4. **Đơn vị** như GB, °C hoặc điểm có được nói rõ trong văn bản?
5. **Ngưỡng** hay cảnh báo có thể hiểu mà không cần thấy màu không?
6. Khi giá trị được cập nhật, mức thông báo có phù hợp hay đọc quá thường xuyên?
7. Văn bản cảnh báo có đủ dễ đọc ở màn hình nhỏ và mức zoom lớn?

Trình đọc màn hình và trình duyệt có thể công bố meter với cách diễn đạt khác nhau; **kiểm tra kết quả thực tế trên môi trường mục tiêu**.

### 18.5. Bàn phím và focus

Một `meter` **thường không phải điều khiển có thể chỉnh**, nên nó không nhất thiết cần là một điểm Tab. Đừng thêm `tabindex="0"` vào mọi meter chỉ để buộc người dùng đi qua từng thanh.

Nếu gần meter có nút “Quản lý tệp” hoặc “Xem chi tiết”, các **điều khiển thật đó** phải có tên, thứ tự Tab và dấu focus rõ ràng. Nếu tạo một giao diện đo tương tác, phần điều khiển thay đổi giá trị nên là `input`, `button` hoặc cấu trúc có hành vi phù hợp.

## 19. Những ngộ nhận và lỗi thường gặp

**“`meter` là thanh tiến độ mặc định của HTML.”** Không. `meter` diễn đạt phép đo trên thang; `progress` diễn đạt tiến trình một công việc.

**“Muốn người dùng chỉnh meter, chỉ cần gắn sự kiện click.”** Không nên. `meter` không được thiết kế là điều khiển nhập. Dùng `input type="range"` hoặc điều khiển phù hợp.

**“`min=0` và `max=100` là bắt buộc.”** Không. Có thể dùng thang 0–5, 0–10 GB, -10–50 °C... miễn là khoảng đo có nghĩa.

**“`value="75%"` là cú pháp đúng cho 75 phần trăm.”** Không. Thuộc tính số nên là `value="75"` với thang 0–100, hoặc `value="0.75"` với thang 0–1.

**“`low` là cảnh báo đỏ và `high` là kết quả xanh.”** Không nhất thiết. Chúng chỉ chia thang, còn `optimum` cho biết vùng mong muốn. Giao diện màu tùy trình duyệt.

**“Càng gần `max` luôn càng tốt.”** Sai với dung lượng đã sử dụng, tài nguyên tiêu thụ và một số chỉ số cần giữ ở vùng giữa.

**“Chỉ cần `optimum` là người dùng sẽ hiểu chính sách cảnh báo.”** Không đủ. Cần văn bản giải thích ngưỡng và ý nghĩa số đo.

**“Có giá trị nhưng không có nhãn vẫn ổn.”** Không. Người dùng cần biết đang đo điều gì; đặt `label` và văn bản phù hợp.

**“`meter` có `name` thì tự gửi giá trị trong form.”** Không. Nó không phải trường nhập gửi dữ liệu; cần `input` hay dữ liệu máy chủ khi nghiệp vụ cần nhận giá trị.

**“Chưa có dữ liệu thì dùng meter 0%.”** Sai ý nghĩa vì 0 là một số đo có thể hợp lệ, không phải trạng thái chưa biết.

**“Có thể đưa chữ ‘Cảnh báo’ vào `value`.”** Không. `value` là số; thông báo thuộc về nội dung HTML văn bản.

**“Đã có thanh màu nên không cần số và đơn vị.”** Không. Người dùng cần biết kết quả, nhất là khi không nhìn thấy màu.

**“Giá trị trong meter đã là thông tin đủ tin cậy để chấp nhận upload.”** Không. Hạn mức cần được máy chủ kiểm tra lại ngay khi nhận yêu cầu.

**“Dữ liệu đo cũ vẫn là số đo hiện tại.”** Không chắc. Nếu API lỗi hoặc cảm biến ngừng gửi, phải phân biệt trạng thái cập nhật lần cuối.

**“Thay `meter` bằng `div` và CSS không ảnh hưởng gì.”** Có thể làm mất ngữ nghĩa đo lường và các thông tin có cấu trúc. Nếu buộc làm UI tùy chỉnh, cần xây lại cơ chế trợ năng và kiểm thử đầy đủ.

## 20. Bài tập thực hành

### Bài 1: Chọn phần tử đúng

Với mỗi tình huống, chọn `meter`, `progress`, `output`, `input type="range"` hoặc văn bản phù hợp:

1. Người dùng đang dùng 4,5 GB trên hạn mức 10 GB.
2. Một tệp đã tải lên máy chủ được 45%.
3. Người dùng kéo thanh để chọn độ sáng màn hình mong muốn.
4. Biểu mẫu tính tổng giá trị đơn hàng là 250.000 đồng.
5. Số điểm đánh giá sản phẩm là 4,2 trên thang 5.
6. Hệ thống chưa nhận được số đo dung lượng nào.

Giải thích ít nhất một điểm phân biệt giữa `meter` và `progress`.

### Bài 2: Viết `meter` cơ bản

Viết HTML hiển thị:

- Tên: “Dung lượng đã sử dụng”.
- Khoảng: 0–20 GB.
- Giá trị: 13,5 GB.
- Văn bản bên ngoài: “Đã dùng 13,5 GB trên 20 GB”.

Sử dụng `label for` và `id` đúng.

### Bài 3: Xác định các ngưỡng

Một thang chất lượng có `min=0`, `max=100`, `low=40`, `high=75`, `optimum=95`. Ba giá trị lần lượt là 25, 60 và 90.

1. Giá trị nào thuộc vùng thấp, giữa, cao?
2. Vì sao `optimum=95` biểu thị phía cao là mong muốn?
3. Viết ba câu trạng thái bằng chữ không chỉ dựa vào màu của thanh.

### Bài 4: Đánh giá mức sử dụng tài nguyên

Một hệ thống cho phép 10 GB, dùng ít là tốt. Chính sách minh họa có:

- Vùng thấp đến ngưỡng 6 GB.
- Vùng cao từ 8 GB trở lên.
- Mức mục tiêu khoảng 2 GB.
- Số đo hiện tại 8,7 GB.

Hãy viết một `meter` đầy đủ các thuộc tính `min`, `max`, `low`, `high`, `optimum`, `value` và một câu cảnh báo có số cụ thể.

### Bài 5: Vùng giữa là tối ưu

Nhiệt độ trên thang 0–50 °C. Chính sách minh họa: khoảng 18–28 °C được coi là mong muốn, tối ưu tại 23 °C, số đo hiện tại 24 °C.

Viết HTML có `meter` với ngưỡng và giải thích vì sao `optimum` không cần bằng `max`. Nếu nhiệt độ là 40 °C, bạn sẽ thay đổi điều gì trong HTML và văn bản?

### Bài 6: Sửa lỗi cú pháp và ý nghĩa

Chỉ ra các vấn đề trong mã:

```html
<meter
  min="100"
  max="0"
  low="90"
  high="20"
  optimum="100"
  value="75%">
  Tốt
</meter>
```

Sửa thành một phép đo có thang 0–100, giá trị 75, mốc thấp 40, mốc cao 80 và ưu tiên điểm cao. Thêm nhãn cùng văn bản hiện số.

### Bài 7: Số liệu thang không bắt đầu từ 0

Một phép đo có `min=10`, `max=30`, `value=15`.

1. Giá trị đang ở bao nhiêu phần trăm **vị trí trên thang đo**?
2. Vì sao không thể lấy `15/30 × 100` trong trường hợp này?
3. Viết `meter` và văn bản phân biệt “giá trị đo 15” với “vị trí 25% trong khoảng đo”.

### Bài 8: Trợ năng và bản sao văn bản

Trang có ba meter cho dung lượng lưu trữ, lưu lượng tháng và số yêu cầu API. Hiện tại chúng đều không có nhãn, chỉ đổi xanh/vàng/đỏ.

Hãy đề xuất ít nhất **bốn** cải tiến. Viết ít nhất một ví dụ `label` và mô tả số/đơn vị rõ ràng.

### Bài 9: Cập nhật từ API lỗi

Giao diện đã có số đo 7,2 GB nhưng lần gọi lấy dữ liệu mới thất bại. Một lập trình viên đề nghị đặt `meter.value = 0` và thông báo “Đã trống dung lượng”.

1. Vì sao đề nghị này sai?
2. Nên thể hiện số đo cũ và tình trạng lấy dữ liệu mới như thế nào?
3. Nếu đây là lần tải đầu tiên, không có số đo trước, nên hiển thị gì?

### Bài 10: Meter trong trang upload tệp

Một trang có dung lượng dùng 8/10 GB và một upload đang chạy 35%.

1. Phần nào nên dùng `meter`? Phần nào dùng `progress`?
2. Nếu upload hoàn tất, meter cần cập nhật bằng dữ liệu nào?
3. Tại sao không nên cho upload chỉ dựa trên giá trị meter trong DOM?

### Bài 11: Tạo ví dụ tương tác

Viết một `input type="range"` để chọn giá trị thử nghiệm từ 0 đến 100, một `meter` để hiển thị giá trị, và JavaScript cập nhật `meter.value` cùng một dòng văn bản. Đảm bảo khi script không chạy, trang **vẫn có số đo tĩnh ban đầu** dễ hiểu và không lộ một điều khiển giả không hoạt động.

## 21. Đáp án tham khảo

### Đáp án bài 1

1. `meter` — trạng thái dung lượng đã dùng trên khoảng đo.
2. `progress` — tiến độ một tác vụ upload.
3. `input type="range"` — điều khiển để người dùng chỉnh giá trị.
4. `output` hoặc văn bản — kết quả phép tính; không có thang giới hạn đo.
5. `meter` — điểm trên thang đánh giá đã biết.
6. Văn bản “Chưa có dữ liệu” — không dùng meter với 0 giả.

`meter` có ngữ nghĩa **mức đo**, còn `progress` có ngữ nghĩa **tiến độ hoàn thành**.

### Đáp án bài 2

```html
<label for="storage">Dung lượng đã sử dụng</label>
<meter id="storage" min="0" max="20" value="13.5">
  13,5 GB trên 20 GB
</meter>
<p>Đã dùng 13,5 GB trên 20 GB.</p>
```

Giá trị thuộc tính dùng dấu chấm, còn đoạn văn tiếng Việt có thể dùng dấu phẩy thập phân.

### Đáp án bài 3

- 25: vùng thấp, dưới ngưỡng 40.
- 60: vùng giữa, nằm giữa ngưỡng 40 và 75.
- 90: vùng cao, vượt ngưỡng 75.
- `optimum=95` thuộc vùng cao nên hướng “cao hơn là tốt” được biểu diễn.

Câu mô tả ví dụ:

- 25/100 điểm — mức thấp, cần cải thiện.
- 60/100 điểm — mức trung gian, chưa đạt vùng điểm cao.
- 90/100 điểm — mức cao, thuộc phía mong muốn của thang.

Các nhận xét mức điểm chỉ có ý nghĩa theo chính sách giả định trong bài.

### Đáp án bài 4

```html
<label for="storage-used">Dung lượng đã sử dụng</label>
<meter
  id="storage-used"
  min="0"
  max="10"
  low="6"
  high="8"
  optimum="2"
  value="8.7">
  8,7 GB trên 10 GB
</meter>
<p>
  Đã dùng 8,7 GB trên 10 GB (87%).
  Mức sử dụng đã vượt ngưỡng cảnh báo 8 GB.
</p>
```

`optimum=2` nằm trong vùng thấp nên dùng ít được coi là mong muốn.

### Đáp án bài 5

```html
<label for="temperature">Nhiệt độ khu bảo quản</label>
<meter
  id="temperature"
  min="0"
  max="50"
  low="18"
  high="28"
  optimum="23"
  value="24">
  24 °C
</meter>
<p>Hiện tại 24 °C; vùng mong muốn là 18–28 °C.</p>
```

Vùng giữa tốt nên `optimum=23`; nó không phải mốc tối đa 50 °C. Nếu đo được 40 °C, thay `value="40"` và sửa văn bản thành “40 °C, cao hơn vùng mục tiêu 18–28 °C”. Các mốc chỉ là giả định học thuật.

### Đáp án bài 6

Đoạn ban đầu có `min` lớn hơn `max`, `low` lớn hơn `high` và `value` là chuỗi có ký hiệu `%` thay vì số. Dùng:

```html
<label for="score">Điểm đánh giá</label>
<meter
  id="score"
  min="0"
  max="100"
  low="40"
  high="80"
  optimum="95"
  value="75">
  75 trên 100
</meter>
<p>Điểm hiện tại là 75/100.</p>
```

Ở đây `optimum=95` cho biết phía cao là mong muốn.

### Đáp án bài 7

```text
(value - min) / (max - min) × 100
= (15 - 10) / (30 - 10) × 100
= 5 / 20 × 100
= 25%
```

`15/30` bỏ qua điểm bắt đầu là 10, nên tính sai vị trí tương đối trong khoảng. Ví dụ:

```html
<label for="special-scale">Chỉ số trên thang 10 đến 30</label>
<meter id="special-scale" min="10" max="30" value="15">
  Giá trị 15 trên khoảng 10–30
</meter>
<p>
  Giá trị đo là 15; vị trí của nó tương đương 25%
  chiều dài thang từ 10 đến 30.
</p>
```

Không nên gọi 25% là “chỉ số đang đạt 25%” nếu người đọc có thể hiểu sai ý nghĩa thực.

### Đáp án bài 8

Cải tiến:

1. Đặt tên riêng cho từng phép đo, không chỉ “Mức sử dụng”.
2. Hiển thị giá trị hiện tại, giới hạn và đơn vị bằng chữ.
3. Giải thích ngưỡng cảnh báo hoặc ý nghĩa của trạng thái.
4. Không chỉ dùng màu để báo tốt/xấu.
5. Đặt `label`/`id` đúng và kiểm tra accessibility tree.
6. Bảo đảm bố cục đọc được khi zoom hoặc CSS không tải.

Ví dụ:

```html
<label for="monthly-traffic">Lưu lượng dữ liệu tháng này</label>
<meter
  id="monthly-traffic"
  min="0"
  max="100"
  value="45">
  45/100 GB
</meter>
<p>Đã dùng 45 GB trên hạn mức 100 GB.</p>
```

### Đáp án bài 9

Số 0 là một phép đo có nghĩa, không phải trạng thái lỗi mạng. Nếu số đo trước còn hữu ích, giữ nó với thông báo rõ: “Dữ liệu được cập nhật lần cuối; chưa lấy được số đo mới.” Nếu số đo cũ đã hết độ tin cậy, không hiển thị như hiện tại. Khi chưa từng có dữ liệu, viết “Chưa có dữ liệu” và không đưa giá trị giả vào meter.

### Đáp án bài 10

1. Dung lượng 8/10 GB → `meter`; upload đạt 35% → `progress`.
2. Sau khi upload thành công, cập nhật mức dùng từ **kết quả đo mới đã được máy chủ xác minh**, không mặc định cộng một con số đoán.
3. DOM phía client có thể cũ hoặc bị sửa; máy chủ phải kiểm tra hạn mức và quyền ngay khi xử lý upload.

### Đáp án bài 11

HTML:

```html
<label for="demo-meter">Mức sử dụng mô phỏng</label>
<meter id="demo-meter" min="0" max="100" value="40">
  40%
</meter>
<p id="demo-label">Mức sử dụng mô phỏng: 40%.</p>

<div id="demo-interaction" hidden>
  <label for="demo-range">Thử thay đổi mức sử dụng</label>
  <input id="demo-range" type="range" min="0" max="100"
         value="40">
</div>
```

JavaScript:

```js
const interaction = document.querySelector("#demo-interaction");
const range = document.querySelector("#demo-range");
const meter = document.querySelector("#demo-meter");
const label = document.querySelector("#demo-label");

if (interaction && range && meter && label) {
  interaction.hidden = false;

  range.addEventListener("input", () => {
    const value = Number(range.value);
    meter.value = value;
    label.textContent = "Mức sử dụng mô phỏng: " + value + "%.";
  });
}
```

Khi JavaScript không chạy, meter và lời giải thích 40% vẫn xuất hiện; vùng điều chỉnh ẩn. Đây là kỹ thuật **tăng cường từ nền tảng HTML có ý nghĩa**.

## 22. Checklist trước khi xuất bản

1. **Mục đích:** đây là số đo có thang đã biết, không phải tiến độ tác vụ hay điều khiển nhập?
2. **Khoảng:** `min` và `max` cùng đơn vị, `max` lớn hơn `min`?
3. **Giá trị:** `value` là số hợp lệ, nằm trong khoảng đã khai báo?
4. **Không giả dữ liệu:** khi chưa đo được có hiển thị “Chưa có dữ liệu” thay vì dùng 0 giả?
5. **Ngưỡng:** `low`, `high` phản ánh chính sách thực tế nếu có?
6. **Mục tiêu:** `optimum` đúng ý nghĩa: thấp, cao hay giữa là tốt?
7. **Tên:** `label` hoặc tên có thể truy cập giải thích rõ đại lượng nào đang được đo?
8. **Đơn vị:** GB, GiB, °C, điểm hay phần trăm được ghi rõ trong văn bản?
9. **Ngữ cảnh:** người dùng có biết số đo hiện tại, tổng giới hạn và mốc cảnh báo?
10. **Không chỉ màu:** mức cảnh báo/kém phù hợp có thông báo chữ?
11. **HTML nền:** khi CSS hoặc JS lỗi, số đo và lời giải thích vẫn có trong HTML?
12. **Cập nhật:** JavaScript chỉ ghi số sau khi kiểm tra; cập nhật cả văn bản đi kèm?
13. **Dữ liệu cũ:** mất API có được phân biệt với giá trị 0 hoặc dữ liệu đang trực tiếp?
14. **Tương tác:** nếu người dùng cần chọn số, có dùng `input` thay vì biến meter thành slider giả?
15. **Form:** không trông chờ `meter` tự gửi giá trị cho máy chủ?
16. **Tác vụ upload:** thanh tiến độ là `progress`, thanh trạng thái lưu trữ là `meter`?
17. **Kiểm thử:** đã xem DOM, accessibility tree, bàn phím, zoom và trình duyệt mục tiêu?
18. **Máy chủ:** quyết định hạn mức/cảnh báo có dựa trên dữ liệu đáng tin và được xác minh lại không?

## 23. Tài liệu tham khảo

- **WHATWG HTML Living Standard — The meter element:** https://html.spec.whatwg.org/multipage/form-elements.html#the-meter-element
- **MDN Web Docs — `<meter>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meter
- **MDN Web Docs — `<progress>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/progress
- **W3C WAI — Use of Color (WCAG 1.4.1):** https://www.w3.org/WAI/WCAG22/Understanding/use-of-color

Các nguồn trên giúp tra cứu thêm cú pháp HTML, phân biệt phần tử đo lường với tiến độ và thiết kế không phụ thuộc màu. Khi triển khai thật, cần kiểm tra hành vi của các trình duyệt và công nghệ hỗ trợ trong môi trường sản phẩm.

**Ghi nhớ:** `<meter>` dùng để thể hiện **giá trị số nằm trong một khoảng đo đã biết**. `min` và `max` xác định thang, `value` là số đo hiện tại, còn `low`, `high`, `optimum` giúp mô tả vùng giá trị và hướng mong muốn. Một `meter` tốt luôn có **tên, đơn vị và văn bản giải thích rõ ràng**; nó không thay `progress` cho tác vụ đang chạy và không thay `input` cho điều khiển người dùng chỉnh. Nhờ kết hợp ngữ nghĩa HTML với nội dung bằng chữ, số đo vẫn hữu ích khi cách vẽ thanh, CSS, JavaScript hoặc nguồn dữ liệu có sự cố.
