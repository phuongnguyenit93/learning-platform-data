# Chọn kiểu nhập `date`, `time`, `datetime-local`, `month` và `week` cùng định dạng dữ liệu gửi

> **Chương:** Điều khiển biểu mẫu  
> **Trọng tâm:** Chọn đúng loại `<input>` theo **đơn vị thời gian mà nghiệp vụ cần**, đọc chính xác chuỗi `value` được gửi đi và không nhầm cách hiển thị ngày giờ theo ngôn ngữ thiết bị với dữ liệu thực tế máy chủ nhận được.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt năm kiểu nhập `date`, `time`, `datetime-local`, `month`, `week` theo **ý nghĩa dữ liệu** và **định dạng giá trị gửi**.
2. Tạo các ô nhập ngày giờ với `<label>`, `name`, `required` và giá trị ban đầu hợp lệ.
3. Giải thích vì sao trình duyệt có thể hiển thị `15/03/2027` nhưng giá trị biểu mẫu vẫn là `2027-03-15`.
4. Dùng `min`, `max`, `step` đúng đơn vị cho từng kiểu, đồng thời biết rằng kiểm tra phía trình duyệt không thay thế kiểm tra tại máy chủ.
5. Đọc hiểu tuần ISO 8601 dạng `YYYY-Www`; nhận biết ranh giới tuần có thể nằm ở hai năm dương lịch.
6. Phân biệt giờ địa phương không kèm múi giờ với một **thời điểm tuyệt đối**, từ đó biết khi nào phải thu thập thêm vùng múi giờ.
7. Quan sát `input.value`, `FormData`, URL GET hoặc payload POST; kiểm tra trường hợp thiếu giá trị và trình duyệt không hỗ trợ bộ chọn.
8. Hoàn thiện một biểu mẫu dễ tiếp cận, không phụ thuộc JavaScript để gửi dữ liệu, và kiểm thử những tình huống mạng chậm hoặc tài nguyên lỗi.

## 1. Bài toán: muốn người dùng chọn thời gian, nhưng chọn **loại thời gian nào**?

Trên nền tảng học HTML, hệ thống có các tác vụ sau:

- Chọn **ngày** bắt đầu khóa học: cần ngày, không cần giờ.
- Chọn **giờ** học lặp lại hằng ngày: cần giờ và phút, không gắn một ngày cụ thể.
- Đặt **lịch hẹn** vào một ngày và giờ cụ thể theo đồng hồ địa phương.
- Chọn **tháng** lập báo cáo học tập: không cần ngày thứ mấy trong tháng.
- Chọn **tuần** học trong năm: cần nguyên tuần, không phải một ngày đơn lẻ.

Nếu dùng `type="text"` cho cả năm trường, bạn phải tự hướng dẫn và xác minh nhiều kiểu nhập. Nếu dùng `type="date"` cho một tháng báo cáo, bạn buộc người dùng chọn ngày không cần thiết. Nếu dùng `datetime-local` để lưu một thời điểm chính xác trên toàn thế giới mà không thu thập múi giờ, hệ thống lại thiếu thông tin quan trọng.

**Chọn kiểu nhập phải bắt đầu từ câu hỏi nghiệp vụ:** “Hệ thống cần một ngày, một giờ trong ngày, một ngày–giờ, một tháng hay một tuần?”

### 1.1. Bảng phân biệt nhanh

| Kiểu `type` | Thông tin được chọn | Giá trị `value`/gửi mẫu | **Không** tự cung cấp |
| --- | --- | --- | --- |
| `date` | Một ngày trong lịch | `2027-03-15` | Giờ hoặc múi giờ |
| `time` | Thời gian trong ngày | `09:30` | Ngày, múi giờ |
| `datetime-local` | Ngày **và** giờ địa phương | `2027-03-15T09:30` | Múi giờ, offset UTC |
| `month` | Một tháng của một năm | `2027-03` | Ngày cụ thể |
| `week` | Tuần theo lịch tuần ISO | `2027-W11` | Một ngày hoặc giờ đơn lẻ |

Các ví dụ là **dữ liệu minh họa**; không phải ngày hẹn hoặc lịch khóa học thực. Các ký hiệu in đậm ở cột cuối là những thông tin bạn **không được tự suy ra** chỉ từ giá trị đó.

Với năm kiểu được hỗ trợ, trình duyệt cung cấp hành vi nhập liệu và chuỗi giá trị được chuẩn hóa theo kiểu, nhưng **giao diện chọn ngày giờ có thể khác nhau** giữa trình duyệt, hệ điều hành, ngôn ngữ và thiết bị.

## 2. Cú pháp chung của các điều khiển ngày giờ

Một điều khiển ngày cơ bản:

~~~html
<form action="/loc-bai-hoc" method="get">
  <label for="ngay-bat-dau">Ngày bắt đầu</label>
  <input
    id="ngay-bat-dau"
    name="ngayBatDau"
    type="date"
    value="2027-03-15"
    required>

  <button type="submit">Lọc bài học</button>
</form>
~~~

Giải thích các thuộc tính:

- `type="date"`: chọn kiểu dữ liệu và hành vi nhập.
- `id="ngay-bat-dau"`: định danh phần tử, được `<label for="ngay-bat-dau">` trỏ tới.
- `name="ngayBatDau"`: **tên trường** có mặt trong dữ liệu gửi biểu mẫu.
- `value="2027-03-15"`: giá trị ban đầu theo **định dạng máy đọc được** của kiểu `date`.
- `required`: yêu cầu giá trị không rỗng trong luồng kiểm tra biểu mẫu thông thường.
- `method="get"`: đưa tập dữ liệu biểu mẫu vào query của URL trong luồng GET.
- `action="/loc-bai-hoc"`: URL nhận dữ liệu, **cần được máy chủ thực sự triển khai**.

`<input>` là phần tử **void** trong HTML, không có nội dung con và không cần `</input>`. Người dùng có thể tương tác với giao diện ngày giờ do trình duyệt cung cấp, nhưng **không nên mặc định luôn có một biểu tượng lịch hoặc một popup giống nhau**.

### 2.1. `id` không thay cho `name`

~~~html
<!-- Có nhãn nhưng thiếu name: không tạo cặp dữ liệu có tên từ ô này. -->
<label for="ngay-1">Ngày học</label>
<input id="ngay-1" type="date" value="2027-03-15">
~~~

Sửa:

~~~html
<label for="ngay-1">Ngày học</label>
<input id="ngay-1" name="ngayHoc" type="date" value="2027-03-15">
~~~

Trình duyệt có thể hiển thị cả hai, nhưng **chỉ ô có `name` thích hợp** mới tham gia tập dữ liệu gửi trong điều kiện thông thường. Việc điều khiển được gửi còn phụ thuộc trạng thái, chẳng hạn `disabled`.

## 3. `type="date"`: chọn một ngày, không chọn giờ

### 3.1. Khi nào dùng?

Dùng `date` khi người dùng cần chọn một **ngày trong lịch**, ví dụ ngày khai giảng, ngày sinh, ngày bắt đầu thực hành hoặc ngày hết hạn hiển thị theo lịch.

~~~html
<label for="ngay-khai-giang">Ngày khai giảng</label>
<input
  id="ngay-khai-giang"
  name="ngayKhaiGiang"
  type="date"
  value="2027-03-15">
~~~

Giá trị chuẩn thông dụng:

~~~text
2027-03-15
~~~

Định dạng là `YYYY-MM-DD`:

- `YYYY`: năm theo lịch.
- `MM`: tháng hợp lệ, từ 01 đến 12.
- `DD`: ngày thực sự có trong tháng đó.

Ngày `2027-02-30` **không hợp lệ**, dù có ba nhóm chữ số trông giống định dạng. Ngày `2028-02-29` hợp lệ vì năm 2028 là năm nhuận.

### 3.2. Cách hiển thị khác chuỗi gửi đi

Tùy trình duyệt và thiết lập ngôn ngữ, một ngày có thể được hiển thị với thứ tự **ngày/tháng/năm**, **tháng/ngày/năm**, hoặc một UI lịch riêng. Nhưng giá trị của ô `date` khi được chuẩn hóa vẫn theo cú pháp ngày của HTML.

Ví dụ:

~~~js
const inputNgay = document.querySelector('input[type="date"]');

if (inputNgay) {
  console.log(inputNgay.value);
  // Ví dụ sau khi chọn ngày 15/03/2027:
  // "2027-03-15"
}
~~~

**Không parse trực tiếp văn bản đang nhìn trên màn hình** để gửi máy chủ. Dựa vào `input.value` hoặc dữ liệu biểu mẫu đã được trình duyệt tạo khi loại điều khiển được hỗ trợ.

### 3.3. Giới hạn ngày có thể chọn

~~~html
<label for="ngay-tham-gia">Ngày tham gia trong tháng 03/2027</label>
<input
  id="ngay-tham-gia"
  name="ngayThamGia"
  type="date"
  min="2027-03-01"
  max="2027-03-31"
  required>
~~~

`min`/`max` đặt ngưỡng nhỏ nhất/lớn nhất. Nếu người dùng chọn ngày ngoài khoảng, giá trị có thể không vượt qua kiểm tra ràng buộc của trình duyệt. Các trình duyệt có thể khóa những lựa chọn không hợp lệ trong UI hoặc để nhập rồi báo lỗi khi gửi.

Giá trị của `min` và `max` phải cùng **kiểu cú pháp ngày** với `date`. Không viết `min="15/03/2027"` rồi cho rằng trình duyệt sẽ tự hiểu thứ tự ngày/tháng từ ngôn ngữ tiếng Việt.

## 4. `type="time"`: chọn giờ trong ngày

### 4.1. Khi nào dùng?

Khi hệ thống chỉ cần **giờ** mà không cần ngày: ví dụ một lớp bắt đầu lúc 09:30 hằng ngày hoặc thời điểm gửi thông báo.

~~~html
<label for="gio-hoc">Giờ bắt đầu học</label>
<input
  id="gio-hoc"
  name="gioHoc"
  type="time"
  value="09:30">
~~~

Giá trị máy đọc được thường là `HH:mm` theo **đồng hồ 24 giờ**, ví dụ `09:30` hoặc `17:45`. Khi có giây, cú pháp có thể là `HH:mm:ss`; dữ liệu thời gian còn có thể hỗ trợ phần thập phân của giây theo quy tắc định dạng HTML.

Ví dụ giá trị thời gian:

| Giá trị | Diễn giải |
| --- | --- |
| `00:00` | Nửa đêm đầu ngày theo đồng hồ 24 giờ |
| `09:30` | 9 giờ 30 phút |
| `17:45` | 17 giờ 45 phút |
| `09:30:45` | 9 giờ 30 phút 45 giây |
| `25:10` | **Không hợp lệ** vì giờ vượt giới hạn đồng hồ |

Thiết bị có thể hiển thị giờ với nhãn AM/PM, nhưng **`value` chuẩn không có AM/PM**. Ví dụ một UI có thể hiển thị “9:30 AM” trong khi `value` là `09:30`.

### 4.2. Giới hạn giờ và chọn mỗi 15 phút

~~~html
<label for="khung-gio">Chọn khung giờ tư vấn</label>
<input
  id="khung-gio"
  name="gioTuVan"
  type="time"
  min="08:00"
  max="17:00"
  step="900"
  required>
~~~

Với `time`, `step` được tính bằng **giây**:

\[
900\ \text{giây} = 15\ \text{phút}
\]

Khi `min="08:00"` đặt cơ sở bước, các giá trị phù hợp gồm `08:00`, `08:15`, `08:30`, `08:45`, v.v. trong phạm vi đến `17:00`. Đây là một ví dụ rõ ràng vì mốc cơ sở đã được quy định.

**Đừng viết `step="15"` nếu ý định là 15 phút**: với `time`, 15 nghĩa là **15 giây**.

### 4.3. `time` không mang ngày hoặc vùng múi giờ

Giá trị `09:30` chỉ nói tới **giờ trên đồng hồ**, không nói đó là 09:30 **ngày nào** hoặc 09:30 **ở vùng thời gian nào**.

Nếu lớp học trực tuyến dành cho nhiều quốc gia và giờ đã được cố định theo một địa điểm, hãy công bố rõ vùng múi giờ của lịch học hoặc lưu kèm thông tin vùng đó. Nếu nghiệp vụ chỉ là “mỗi ngày vào 09:30 theo giờ địa phương của người dùng”, cũng phải nói rõ quy tắc này và cách hệ thống xác định vùng giờ.

### 4.4. Khoảng qua nửa đêm

Đối với một số cấu hình `time`, quy tắc `min` lớn hơn `max` có thể biểu thị khoảng thời gian **đi qua nửa đêm**. Khả năng chọn bằng UI và hỗ trợ tình huống này cần được kiểm tra trên trình duyệt mục tiêu; không nên sao chép cấu hình đó rồi mặc định tất cả thiết bị sẽ phản hồi giống nhau.

Nếu có lịch hoạt động phức tạp (ví dụ 22:00 đến 02:00 hôm sau), nghiệp vụ còn phải xác định **ngày kết thúc** hoặc quy ước chuyển ngày tại máy chủ. Chỉ một giá trị `time` không giải quyết được việc chuyển ngày.

## 5. `type="datetime-local"`: ngày **và** giờ địa phương

### 5.1. Khi nào dùng?

Phù hợp khi muốn chọn **ngày và giờ trên đồng hồ tại một địa điểm/vùng giờ**, chẳng hạn lịch phỏng vấn hoặc lịch đến phòng học.

~~~html
<label for="lich-hen">Thời gian hẹn theo giờ địa phương</label>
<input
  id="lich-hen"
  name="lichHen"
  type="datetime-local"
  value="2027-03-15T09:30"
  required>
~~~

Chuỗi giá trị thường có dạng:

~~~text
YYYY-MM-DDTHH:mm
~~~

Ví dụ:

~~~text
2027-03-15T09:30
~~~

Chữ `T` ngăn cách phần **ngày** và **giờ** trong dạng chuẩn hóa thông thường. Nếu có giây, chuỗi có thể bao gồm `:ss` hoặc phần nhỏ của giây theo cú pháp hợp lệ.

### 5.2. Tại sao có chữ “local”?

**`datetime-local` không chứa thông tin về UTC offset hoặc tên vùng múi giờ.** Chuỗi `2027-03-15T09:30` không xác định duy nhất một thời điểm trên trục thời gian toàn cầu.

Ví dụ cùng một chuỗi:

~~~text
2027-03-15T09:30
~~~

có thể có ý nghĩa khác nhau nếu được hiểu theo các vùng giờ khác nhau. Không thể tự suy ra người dùng ở đâu chỉ từ giá trị đó, và cũng không được mặc định rằng chữ `T` đã biến nó thành thời gian UTC.

So sánh:

| Chuỗi | Ý nghĩa |
| --- | --- |
| `2027-03-15T09:30` | **Ngày–giờ địa phương**, chưa có múi giờ |
| `2027-03-15T09:30Z` | Chuỗi có dấu `Z` thường dùng để biểu thị UTC trong các định dạng thời gian khác; **không phải giá trị `datetime-local` hợp lệ** |
| `2027-03-15T09:30+07:00` | Có offset `+07:00`; **không phải giá trị `datetime-local` hợp lệ** |

Đừng đưa chuỗi ISO có `Z` hoặc offset trực tiếp vào `value` của điều khiển này.

### 5.3. Cần thu thập vùng múi giờ nếu muốn biết **thời điểm tuyệt đối**

Với lịch hẹn trực tuyến toàn cầu, có thể hỏi rõ vùng giờ áp dụng:

~~~html
<fieldset>
  <legend>Lịch hẹn tư vấn trực tuyến</legend>

  <label for="gio-hen">Ngày và giờ tại vùng giờ đã chọn</label>
  <input
    id="gio-hen"
    name="gioHenDiaPhuong"
    type="datetime-local"
    required>

  <label for="vung-gio">Vùng múi giờ áp dụng</label>
  <select id="vung-gio" name="vungGio" required>
    <option value="">Chọn vùng giờ</option>
    <option value="Asia/Ho_Chi_Minh">Asia/Ho_Chi_Minh</option>
    <option value="Europe/Paris">Europe/Paris</option>
    <option value="America/New_York">America/New_York</option>
  </select>
</fieldset>
~~~

Ba vùng giờ chỉ là **tập lựa chọn minh họa**, không phải danh sách đầy đủ và không suy đoán vùng của người dùng. Trong ứng dụng thật, cần chọn vùng giờ đúng cho sự kiện hoặc cho người dùng, và máy chủ phải có logic quy đổi sử dụng dữ liệu lịch múi giờ cập nhật.

**Vì sao vùng giờ có tên như `Europe/Paris` hữu ích hơn một offset cố định?** Quy tắc chuyển giờ mùa hè và thay đổi chính sách theo ngày có thể khiến offset của một vùng giờ khác nhau tại các thời điểm khác nhau. Một offset hiện tại không đủ để quy đổi lịch hẹn trong tương lai.

### 5.4. Giờ không tồn tại hoặc xuất hiện hai lần

Tại một số vùng giờ có chuyển đổi giờ mùa hè, một khoảng giờ theo đồng hồ có thể:

- **Không tồn tại** vào ngày đồng hồ nhảy tiến.
- **Xuất hiện hai lần** vào ngày đồng hồ lùi lại.

Điều khiển `datetime-local` chủ yếu biểu diễn **chuỗi ngày–giờ địa phương**, không tự cung cấp đủ dữ liệu để giải quyết những trường hợp này. Trình duyệt có thể cho phép người dùng chọn một tổ hợp ngày–giờ mà vùng giờ liên quan không có thời điểm tương ứng.

Nếu nghiệp vụ là đặt lịch thực tế, máy chủ cần xác minh **ngày–giờ + vùng giờ**, phát hiện giờ không tồn tại hoặc nhập nhằng và có chính sách yêu cầu người dùng chọn lại hay xác nhận.

### 5.5. Giới hạn thời điểm địa phương

~~~html
<label for="lich-hoc">Lịch học trong tháng 03/2027</label>
<input
  id="lich-hoc"
  name="lichHoc"
  type="datetime-local"
  min="2027-03-01T08:00"
  max="2027-03-31T17:00"
  step="900">
~~~

`min`/`max` có **ngày lẫn giờ**. `step="900"` có nghĩa bước 900 giây = 15 phút, với cơ sở bước bắt đầu từ `min` khi `min` hợp lệ. Đó là điều kiện kiểm tra theo chuỗi ngày–giờ địa phương, **không phải quy tắc đặt lịch đa múi giờ hoàn chỉnh**.

## 6. `type="month"`: chọn **tháng và năm**, không chọn ngày

### 6.1. Khi nào dùng?

Ví dụ: báo cáo hoàn thành bài tập của **tháng 03/2027**, kỳ thanh toán theo tháng hoặc tháng dự kiến khai giảng khi chưa quyết định ngày cụ thể.

~~~html
<label for="thang-bao-cao">Tháng báo cáo</label>
<input
  id="thang-bao-cao"
  name="thangBaoCao"
  type="month"
  value="2027-03">
~~~

Giá trị chuẩn thông dụng:

~~~text
YYYY-MM
2027-03
~~~

Chuỗi đó **không có ngày**. Máy chủ không nên tự giả định ngày 01/03/2027 là “ngày mà người dùng đã chọn”. Nếu cần truy vấn dữ liệu cho **cả tháng**, máy chủ phải xác định ranh giới tháng theo nghiệp vụ và vùng thời gian áp dụng.

### 6.2. Ví dụ chỉ cho chọn mỗi quý

~~~html
<label for="quy-bao-cao">Chọn tháng đầu quý trong năm 2027</label>
<input
  id="quy-bao-cao"
  name="thangDauQuy"
  type="month"
  min="2027-01"
  max="2027-12"
  step="3">
~~~

Vì `month` dùng **bước theo tháng**, với cơ sở là `2027-01`, các tháng phù hợp theo khoảng cách ba tháng là:

~~~text
2027-01
2027-04
2027-07
2027-10
~~~

Một bộ chọn trên thiết bị có thể thể hiện các lựa chọn này theo cách khác nhau, hoặc người dùng có thể nhập thủ công tùy mức hỗ trợ. Kiểm tra tính hợp lệ thực tế thay vì mặc định giao diện sẽ chặn mọi tháng không được chọn.

### 6.3. Giới hạn hỗ trợ của `month`

Không phải trình duyệt hoặc phiên bản trình duyệt nào cũng cung cấp UI chọn tháng chuyên biệt. Ở môi trường không hỗ trợ kiểu này, phần tử có thể hành xử tương tự `<input type="text">`.

Vì vậy:

- Viết nhãn và hướng dẫn định dạng **YYYY-MM** nếu điều này hữu ích cho người dùng.
- Kiểm tra trình duyệt mục tiêu, đặc biệt trên thiết bị di động và môi trường cũ.
- Không tin rằng trường tự được chuẩn hóa trong **mọi** môi trường fallback.
- Máy chủ phải xác minh cấu trúc và tính hợp lệ của tháng đã nhận.

Nếu nghiệp vụ cần tương thích rộng trong khi `month` không được hỗ trợ đầy đủ, cân nhắc **hai điều khiển chọn tháng và năm** có nhãn rõ, được kiểm thử và gửi dữ liệu có thể xác minh.

## 7. `type="week"`: chọn một tuần theo lịch ISO

### 7.1. Tuần không đơn thuần là “ngày thứ mấy”

Đối với hệ thống lập kế hoạch bài học theo tuần:

~~~html
<label for="tuan-hoc">Tuần học theo ISO 8601</label>
<input
  id="tuan-hoc"
  name="tuanHoc"
  type="week"
  value="2027-W11">
~~~

Giá trị thông dụng:

~~~text
YYYY-Www
2027-W11
~~~

`W` viết hoa đứng trước **số tuần có hai chữ số**. Theo lịch tuần ISO 8601:

- Tuần bắt đầu từ **thứ Hai** và kết thúc vào **Chủ nhật**.
- **Tuần số 1** của một năm tuần là tuần chứa **ngày thứ Năm đầu tiên của năm**, tương đương tuần chứa ngày 04/01.
- Năm tuần (*week-numbering year*) **có thể khác năm dương lịch** ở các ngày gần đầu hoặc cuối năm.
- Một số năm có **53 tuần**, nhưng không phải năm nào cũng có.

Ví dụ cụ thể:

| Chuỗi tuần | Khoảng ngày liên quan | Ghi chú |
| --- | --- | --- |
| `2027-W11` | Thứ Hai 15/03/2027 đến Chủ nhật 21/03/2027 | Cả tuần ở trong năm 2027 |
| `2020-W53` | Thứ Hai 28/12/2020 đến Chủ nhật 03/01/2021 | Tuần kéo dài sang năm 2021 nhưng thuộc **năm tuần 2020** |
| `2021-W53` | **Không phải tuần ISO hợp lệ của năm 2021** | Năm tuần 2021 có 52 tuần |

**Không** tự suy ra `2027-W11` là ngày 11/03/2027 hoặc “tuần 11 của tháng 03”. Đó là tuần thứ 11 **trong năm tuần**.

### 7.2. Không chọn `date` rồi gọi đó là một tuần

Nếu người dùng muốn chọn một **tuần**, dùng `week` phù hợp hơn `date`, vì nó biểu diễn đúng đơn vị nghiệp vụ. Nhưng nếu dữ liệu gốc là một **ngày học cụ thể**, dùng `date` rồi tính tuần ISO ở phía xử lý có thể hợp lý hơn.

Quyết định phụ thuộc câu hỏi:

- “Bạn tham gia **ngày nào**?” → `date`.
- “Bạn muốn xem báo cáo của **tuần nào**?” → `week`.

### 7.3. Chọn tuần cách tuần

~~~html
<label for="tuan-on-tap">Tuần ôn tập cách tuần</label>
<input
  id="tuan-on-tap"
  name="tuanOnTap"
  type="week"
  min="2027-W01"
  max="2027-W52"
  step="2">
~~~

Với `min="2027-W01"` làm mốc, `step="2"` dùng đơn vị **tuần**, có thể tương ứng tuần `W01`, `W03`, `W05`… trong khoảng cho phép. Máy chủ vẫn cần xác minh **các tuần thực sự tồn tại** của mỗi năm.

### 7.4. Hỗ trợ trình duyệt cần được kiểm tra

Tương tự `month`, hỗ trợ UI của `week` không đồng đều giữa mọi trình duyệt. Một số môi trường có thể sử dụng **ô văn bản dự phòng**, nên không phải lúc nào người dùng cũng được bộ chọn ISO kiểm tra định dạng trước khi gửi.

Hãy ghi nhãn đầy đủ như “Tuần theo ISO (ví dụ 2027-W11)” thay vì chỉ ghi “Tuần”. Nếu nghiệp vụ quan trọng và trình duyệt mục tiêu thiếu hỗ trợ, có thể cung cấp lựa chọn năm tuần và số tuần hợp lệ theo năm, hoặc một giải pháp nhập khác đã kiểm thử.

## 8. Định dạng gửi dữ liệu: **giá trị chuẩn** khác **cách trình bày**

Năm kiểu điều khiển có thể hiện ngày, giờ theo thiết lập của người dùng, nhưng giá trị gửi qua biểu mẫu **không phải bản chép của giao diện hiển thị** khi trình duyệt thực sự hỗ trợ kiểu.

### 8.1. Tổng hợp các định dạng

| Kiểu | `value` khi có giá trị hợp lệ | Ví dụ giá trị gửi | Có kèm múi giờ? |
| --- | --- | --- | --- |
| `date` | Ngày, dạng `YYYY-MM-DD` | `2027-03-15` | Không |
| `time` | Giờ, dạng `HH:mm` hoặc có giây | `09:30` | Không |
| `datetime-local` | Ngày–giờ địa phương, thường `YYYY-MM-DDTHH:mm` | `2027-03-15T09:30` | Không |
| `month` | Năm–tháng, dạng `YYYY-MM` | `2027-03` | Không |
| `week` | Năm tuần ISO và tuần, dạng `YYYY-Www` | `2027-W11` | Không |

Đây là các dạng **thông dụng với năm bốn chữ số**. Chuẩn HTML có những quy tắc chi tiết hơn về cú pháp năm; với các ứng dụng thông thường, hãy dùng định dạng được đặc tả và kiểm tra hợp lệ thay vì đơn thuần kiểm tra độ dài chuỗi.

**Các giá trị không hợp lệ điển hình:**

~~~text
15/03/2027             (không phải value date chuẩn)
09:30 AM               (không phải value time chuẩn)
2027-03-15T09:30Z      (không phải value datetime-local)
03-2027                (không phải value month chuẩn)
2027-11                (không phải value week; thiếu W)
2027-W00               (tuần 00 không hợp lệ)
~~~

Khi trình duyệt hỗ trợ kiểu nhập, một giá trị đặt qua DOM không phù hợp có thể bị làm rỗng hoặc bị từ chối/sửa theo thuật toán của kiểu đó. Không dựa vào hành vi ấy để thay cho kiểm tra đầu vào ở máy chủ.

### 8.2. Ví dụ biểu mẫu GET gửi đủ năm trường

~~~html
<form action="/kiem-tra-thoi-gian" method="get">
  <label for="ngay">Ngày</label>
  <input id="ngay" name="ngay" type="date" value="2027-03-15">

  <label for="gio">Giờ</label>
  <input id="gio" name="gio" type="time" value="09:30">

  <label for="ngay-gio">Ngày và giờ địa phương</label>
  <input
    id="ngay-gio"
    name="ngayGio"
    type="datetime-local"
    value="2027-03-15T09:30">

  <label for="thang">Tháng</label>
  <input id="thang" name="thang" type="month" value="2027-03">

  <label for="tuan">Tuần</label>
  <input id="tuan" name="tuan" type="week" value="2027-W11">

  <button type="submit">Xem dữ liệu gửi</button>
</form>
~~~

Giả định trình duyệt hỗ trợ cả năm kiểu, người dùng giữ các giá trị mẫu và tất cả điều khiển đều có hiệu lực. Khi gửi bằng GET, query có thể mang dạng:

~~~text
/kiem-tra-thoi-gian?ngay=2027-03-15&gio=09%3A30&ngayGio=2027-03-15T09%3A30&thang=2027-03&tuan=2027-W11
~~~

Trong mã URL này:

- Dấu `&` tách các cặp tên–giá trị.
- Dấu `:` trong `09:30` được percent-encode thành `%3A` trong cách mã hóa biểu mẫu.
- Giá trị `datetime-local` giữ phần ngày, dấu `T` và giờ; **không tự thêm `Z` hoặc offset**.
- Mỗi `name` trở thành tên trường tương ứng.

Đó là **URL ví dụ khi trình duyệt tạo yêu cầu**, không phải URL mà mọi ứng dụng bắt buộc trả về. Máy chủ cần có endpoint `/kiem-tra-thoi-gian` để phân tích dữ liệu và trả phản hồi. Với POST, các cặp dữ liệu tương tự thường được đặt trong phần thân yêu cầu, không phải query.

### 8.3. Quan sát bằng `FormData`

Trong môi trường kiểm thử có JavaScript, có thể đọc chuỗi mà trình duyệt dùng để tạo dữ liệu biểu mẫu:

~~~js
const form = document.querySelector('form[action="/kiem-tra-thoi-gian"]');

if (form) {
  const duLieu = new FormData(form);

  for (const [tenTruong, giaTri] of duLieu.entries()) {
    console.log(tenTruong, giaTri);
  }

  // Xem phần query mà ứng dụng có thể gửi bằng GET:
  console.log(new URLSearchParams(duLieu).toString());
}
~~~

Mã chẩn đoán này **không tự gửi dữ liệu**. Nó giúp đối chiếu tên trường và giá trị ngay trước khi gửi. Trong trang thực, dùng Network của DevTools để kiểm tra yêu cầu thật, vì giá trị tại thời điểm bấm nút có thể khác giá trị lúc bạn mở Console.

### 8.4. Giá trị rỗng và trường bị vô hiệu hóa

Đừng nhầm **chuỗi rỗng** với **trường không được gửi**:

~~~html
<form action="/loc" method="get">
  <input name="ngay" type="date">
  <input name="gio" type="time" disabled>
  <button type="submit">Lọc</button>
</form>
~~~

Trong một lần gửi thông thường, ô `ngay` để trống nhưng không bị vô hiệu hóa có thể tạo cặp `ngay=`. Ô `gio` bị `disabled` **không tham gia** tập dữ liệu gửi. Nếu cần một giá trị bắt buộc, dùng `required` nhưng vẫn kiểm tra ở máy chủ.

`readonly`, khi được hỗ trợ trên kiểu điều khiển liên quan, **không** tương đương `disabled`; giá trị của trường readonly thường vẫn có thể được gửi. Cũng không được coi dữ liệu không chỉnh sửa được trên UI là dữ liệu đáng tin về mặt bảo mật.

## 9. `min`, `max`, `step`: cùng tên nhưng khác **đơn vị**

Các thuộc tính này xuất hiện trên nhiều kiểu nhập ngày giờ, nhưng giá trị phải đúng kiểu và đơn vị của điều khiển.

| Kiểu | Dạng `min`/`max` | `step` mặc định | Đơn vị của `step` |
| --- | --- | ---: | --- |
| `date` | `YYYY-MM-DD` | 1 | **Ngày** |
| `time` | `HH:mm` (hoặc có giây) | 60 | **Giây** (60 giây = 1 phút) |
| `datetime-local` | `YYYY-MM-DDTHH:mm` (hoặc có giây) | 60 | **Giây** |
| `month` | `YYYY-MM` | 1 | **Tháng** |
| `week` | `YYYY-Www` | 1 | **Tuần** |

Mỗi giá trị `step` được đánh giá theo một **mốc cơ sở bước** (*step base*): thường ưu tiên `min` hợp lệ, nếu không có thì giá trị ban đầu `value` hợp lệ, nếu không có thì mốc mặc định của kiểu. Trường `week` có mốc mặc định đặc biệt gắn với đầu tuần `1970-W01`.

Điều này có nghĩa cùng một `step="7"` nhưng:

- `date`: bước **7 ngày**.
- `time`: bước **7 giây**.
- `datetime-local`: bước **7 giây**.
- `month`: bước **7 tháng**.
- `week`: bước **7 tuần**.

### 9.1. Ví dụ đúng: mỗi ngày thứ Hai của tháng

~~~html
<label for="ngay-hoc-tuan">Ngày đầu mỗi tuần trong tháng 03/2027</label>
<input
  id="ngay-hoc-tuan"
  name="ngayHocTuan"
  type="date"
  min="2027-03-01"
  max="2027-03-31"
  step="7">
~~~

Ngày 01/03/2027 là thứ Hai. Theo bước 7 ngày từ mốc đó, các giá trị phù hợp trong tháng là `2027-03-01`, `2027-03-08`, `2027-03-15`, `2027-03-22` và `2027-03-29`.

**Không** dùng `step="7"` để biểu diễn “chỉ thứ Hai” cho mọi trường hợp một cách mù quáng: kết quả phụ thuộc mốc `min` hoặc `value`. Nếu mốc là thứ Ba, các bước cách 7 ngày cũng rơi vào thứ Ba.

### 9.2. Ví dụ đúng: khung giờ cách 30 phút

~~~html
<label for="gio-tu-van-30">Giờ tư vấn</label>
<input
  id="gio-tu-van-30"
  name="gioTuVan"
  type="time"
  min="08:00"
  max="12:00"
  step="1800">
~~~

\[
1800\ \text{giây} = 30\ \text{phút}
\]

Các mốc tham khảo: `08:00`, `08:30`, `09:00`, v.v. đến `12:00`.

### 9.3. `step="any"`

Giá trị `any` về nguyên tắc bỏ ràng buộc theo nấc, nhưng **không loại bỏ `required`, `min` hay `max`**. Ngoài ra, một số giao diện chọn ngày giờ vẫn chỉ cho chọn theo các đơn vị nhất định dù `step="any"`.

Không dùng `step="any"` như cách sửa cho dữ liệu sai định dạng hoặc sai ngày lịch. Máy chủ vẫn phải xác minh đầu vào.

### 9.4. Trình duyệt có thể làm tròn giá trị

Nếu một giá trị không nằm trên bước hợp lệ, trình duyệt có thể cố làm tròn về giá trị hợp lệ gần nhất theo quy tắc của kiểu. Đây là hành vi có thể xảy ra, **không phải cam kết mọi trình duyệt đều làm giống nhau**.

Với đặt lịch có yêu cầu chính xác, hãy kiểm tra giá trị cuối cùng **trước và sau khi gửi**, và để máy chủ xác thực quy tắc thời gian độc lập.

## 10. Thời gian và JavaScript: đừng vô tình biến “ngày” thành “timestamp”

Những lỗi ở phía ứng dụng thường không nằm trong thẻ HTML mà xuất hiện **sau khi đọc giá trị**.

### 10.1. Ưu tiên giữ chuỗi gốc khi đó là đơn vị dữ liệu nghiệp vụ

Ví dụ:

~~~js
const ngay = document.querySelector('input[name="ngay"]')?.value;
const thang = document.querySelector('input[name="thang"]')?.value;
const tuan = document.querySelector('input[name="tuan"]')?.value;

console.log({ ngay, thang, tuan });
// Ví dụ: {
//   ngay: "2027-03-15",
//   thang: "2027-03",
//   tuan: "2027-W11"
// }
~~~

Nếu dữ liệu cần lưu là **một ngày lịch, một tháng hoặc một tuần**, có thể lưu và xử lý theo đúng loại dữ liệu đó. Không phải mọi trường ngày đều cần chuyển sang một số millisecond UTC.

### 10.2. Cẩn thận với đối tượng `Date`

Trong JavaScript, đối tượng `Date` đại diện một mốc thời gian tuyệt đối. Trong khi đó:

- `type="date"` chỉ đại diện ngày lịch.
- `type="time"` chỉ đại diện giờ trong ngày.
- `type="datetime-local"` đại diện ngày–giờ địa phương **không kèm vùng giờ**.
- `type="month"` và `type="week"` biểu diễn **khoảng thời gian theo lịch**, không phải một điểm duy nhất.

Ví dụ, `new Date("2027-03-15")` và việc dùng các phương thức đọc ngày **theo vùng giờ cục bộ** có thể cho kết quả ngày khác ở những vùng giờ nhất định, bởi cách diễn giải chuỗi ngày theo quy tắc JavaScript. Đừng parse bằng `Date` rồi kết luận giá trị ngày gốc đã thay đổi.

### 10.3. `valueAsDate` có giới hạn theo kiểu

API `valueAsDate` có thể hữu ích cho một số kiểu ngày/giờ, nhưng cách biểu diễn tương ứng đòi hỏi hiểu rõ UTC và quy tắc của từng loại. Đặc biệt, `datetime-local` **không hỗ trợ chuẩn hóa thành `valueAsDate` theo cách thông thường**, vì dữ liệu của nó không xác định một thời điểm tuyệt đối.

Trong ứng dụng học cơ bản, cách dễ kiểm tra hơn là đọc `.value`, xác nhận đúng định dạng/đơn vị và gửi tới máy chủ để áp dụng logic ngày giờ nghiệp vụ.

### 10.4. Cần thời điểm tuyệt đối thì làm gì?

Với lịch sự kiện trực tuyến:

1. Nhận `datetime-local` cho ngày–giờ theo đồng hồ.
2. Xác định **vùng giờ IANA** áp dụng cho sự kiện (có thể do sự kiện quy định, không nhất thiết là vùng của người truy cập).
3. Kiểm tra giờ không tồn tại/nhập nhằng theo quy tắc vùng giờ.
4. Chỉ khi có đủ dữ kiện mới quy đổi thành thời điểm tuyệt đối và lưu theo chiến lược hệ thống.
5. Khi hiển thị lại, định dạng theo vùng và ngữ cảnh đã xác định.

**Không tự thêm chữ `Z` vào cuối `input.value`** để “biến” `datetime-local` thành UTC. Hành động đó thay đổi ý nghĩa thời gian và có thể khiến lịch hẹn lệch nhiều giờ.

## 11. Tương thích trình duyệt và phương án dự phòng

Các loại input ngày giờ đều có cú pháp HTML tiêu chuẩn, nhưng UI và mức hỗ trợ không hoàn toàn giống nhau:

- `date`, `time` và `datetime-local` được hỗ trợ rộng ở nhiều trình duyệt hiện đại; hình thức picker vẫn khác nhau.
- `month` và đặc biệt `week` có mức hỗ trợ UI khác nhau; một số môi trường có thể rơi về **ô văn bản**.
- Hành vi `step`, hiển thị giây hoặc chọn thời gian qua nửa đêm có thể khác về UX.
- Hệ điều hành, ngôn ngữ, thiết bị cảm ứng và công nghệ hỗ trợ làm thay đổi trải nghiệm nhập.

### 11.1. Kiểm tra việc nhận diện kiểu bằng JavaScript

Trong môi trường phát triển, có thể thử khả năng nhận diện kiểu:

~~~js
function nhanDienKieuInput(type) {
  const input = document.createElement("input");
  input.setAttribute("type", type);
  return input.type === type;
}

for (const type of ["date", "time", "datetime-local", "month", "week"]) {
  console.log(type, nhanDienKieuInput(type));
}
~~~

Nếu một kiểu không được nhận diện, thuộc tính `type` hiệu lực có thể trở thành `text`. **Đây là phép thử sơ bộ**, không chứng minh rằng mọi tính năng của picker hoạt động tốt hoặc mức kiểm tra của trình duyệt đủ cho nghiệp vụ. Vẫn cần kiểm tra bằng tay và kiểm tra phía máy chủ.

### 11.2. Hướng dẫn nhập không phụ thuộc popup

~~~html
<label for="tuan-du-phong">Tuần học theo ISO</label>
<p id="goi-y-tuan">
  Ví dụ: 2027-W11. Tuần bắt đầu thứ Hai.
</p>
<input
  id="tuan-du-phong"
  name="tuanHoc"
  type="week"
  aria-describedby="goi-y-tuan"
  required>
~~~

Nếu trình duyệt hỗ trợ picker, người dùng có thể chọn tuần; nếu không, hướng dẫn giúp họ biết cú pháp cần nhập. Tuy nhiên, **không được suy ra rằng ô văn bản fallback sẽ tự xác minh quy tắc tuần ISO**; máy chủ phải xác thực dữ liệu nhận được và có hướng dẫn sửa lỗi.

### 11.3. Khi cần phương án nhập khác

Với một trang cần chọn tháng/năm nhưng `month` không có UI tốt trên các thiết bị mục tiêu, có thể dùng hai `<select>` có nhãn. Đây là phương án có thể sử dụng **không cần JavaScript**, miễn là máy chủ biết xử lý hai trường:

~~~html
<fieldset>
  <legend>Tháng báo cáo</legend>

  <label for="thang-so">Tháng</label>
  <select id="thang-so" name="thang" required>
    <option value="">Chọn tháng</option>
    <option value="01">Tháng 1</option>
    <option value="02">Tháng 2</option>
    <option value="03">Tháng 3</option>
    <option value="04">Tháng 4</option>
    <!-- Bổ sung đủ các tháng cần hỗ trợ. -->
  </select>

  <label for="nam-so">Năm</label>
  <select id="nam-so" name="nam" required>
    <option value="">Chọn năm</option>
    <option value="2027">2027</option>
    <option value="2028">2028</option>
  </select>
</fieldset>
~~~

Danh sách ở đây **cố ý rút gọn** cho ví dụ; trang thật phải có đủ các lựa chọn theo yêu cầu. Máy chủ sẽ nhận hai trường `thang` và `nam`, **không phải** một trường `YYYY-MM` như `type="month"`. Việc chuẩn hóa dữ liệu phía máy chủ phải được thiết kế rõ.

### 11.4. CSS và JavaScript chưa tải

Một biểu mẫu có `<label>`, `<input>`, `name` và `<button type="submit">` ở HTML ban đầu vẫn có thể gửi theo cơ chế mặc định nếu CSS hoặc JavaScript lỗi. Việc có picker đẹp hay không **không được là điều kiện duy nhất** để người dùng hoàn thành công việc.

Nếu script chỉ được dùng để tạo các ô ngày giờ **sau khi tải**, người dùng có thể không thấy biểu mẫu khi JavaScript bị chặn. Với nghiệp vụ quan trọng, hãy đặt điều khiển nền tảng ngay trong HTML và tăng cường khi script sẵn sàng.

## 12. Khả năng tiếp cận và giảm lỗi nhập

### 12.1. Nhãn rõ hơn biểu tượng lịch

~~~html
<label for="ngay-thi">Ngày kiểm tra HTML (bắt buộc)</label>
<input id="ngay-thi" name="ngayThi" type="date" required>
~~~

Nhãn này rõ nghĩa kể cả khi thiết bị không hiển thị biểu tượng lịch. Không chỉ dùng `placeholder="Chọn ngày"` thay nhãn: placeholder có thể biến mất khi nhập, và khả năng hiển thị của placeholder trên các loại input ngày giờ không nhất quán.

### 12.2. Nêu vùng giờ ở nơi người dùng cần

~~~html
<label for="lich-hen-vn">Giờ hẹn tại địa điểm tổ chức</label>
<p id="gio-hen-giai-thich">
  Chọn ngày và giờ theo vùng giờ Asia/Ho_Chi_Minh của sự kiện.
</p>
<input
  id="lich-hen-vn"
  name="lichHenDiaPhuong"
  type="datetime-local"
  aria-describedby="gio-hen-giai-thich"
  required>
~~~

Ở đây vùng giờ được nêu rõ theo **quy định sự kiện minh họa**, không dựa trên suy đoán nơi ở của người dùng. Máy chủ của sự kiện phải dùng cùng vùng giờ khi diễn giải giá trị.

### 12.3. Nhóm các trường có quan hệ

Nếu biểu mẫu gồm nhiều câu hỏi thời gian, có thể đặt chúng trong `<fieldset>` với `<legend>`:

~~~html
<fieldset>
  <legend>Thời gian tham gia lớp học</legend>

  <label for="ngay-buoi-hoc">Ngày học</label>
  <input id="ngay-buoi-hoc" name="ngayHoc" type="date" required>

  <label for="gio-buoi-hoc">Giờ bắt đầu</label>
  <input id="gio-buoi-hoc" name="gioBatDau" type="time" required>
</fieldset>
~~~

`<legend>` giải thích câu hỏi chung; mỗi `<label>` mô tả một điều khiển. Trình đọc màn hình và người dùng bàn phím có thể hiểu quan hệ giữa các trường rõ hơn.

### 12.4. Thông báo lỗi phải nói **lỗi gì**

Thông báo tốt:

- “Ngày bắt đầu phải từ 01/03/2027 đến 31/03/2027.”
- “Giờ tư vấn phải nằm trong khoảng 08:00–17:00, cách nhau 15 phút.”
- “Tuần bạn chọn không tồn tại theo lịch ISO.”
- “Giờ hẹn này không tồn tại trong vùng giờ đã chọn; vui lòng chọn lại.”

Thông báo kém: “Không hợp lệ”, chỉ đổi viền đỏ hoặc chỉ làm ẩn nút.

Khi máy chủ trả lỗi sau khi gửi, hãy giữ các trường không nhạy cảm mà người dùng đã nhập khi thích hợp; đưa hướng dẫn sửa gần trường và sử dụng `aria-describedby`/`aria-invalid` đúng ngữ cảnh. Không đánh dấu `aria-invalid="true"` cho mọi trường từ đầu.

## 13. Ví dụ hoàn chỉnh: bảng chọn lịch học và dữ liệu báo cáo

Ví dụ sau là trang HTML độc lập về **cấu trúc và hành vi gửi**. Mọi đường dẫn có tiền tố `/` đều là ví dụ, cần có endpoint tương ứng khi triển khai máy chủ.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Thực hành chọn ngày, giờ, ngày giờ địa phương, tháng và tuần.">
    <title>Thực hành điều khiển ngày giờ trong HTML</title>
    <style>
      body {
        max-width: 46rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }
      .truong {
        margin-block: 1rem;
      }
      .truong label {
        display: block;
        margin-block-end: 0.25rem;
        font-weight: 600;
      }
      input,
      select,
      button {
        max-width: 100%;
        font: inherit;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
    </header>

    <main>
      <h1>Thực hành chọn thời gian trong biểu mẫu</h1>
      <p>
        Năm trường dưới đây minh họa năm loại giá trị khác nhau.
        Bạn có thể gửi dữ liệu theo cơ chế GET của HTML.
      </p>

      <form action="/kiem-tra-thoi-gian" method="get">
        <fieldset>
          <legend>Thông tin thời gian minh họa</legend>

          <div class="truong">
            <label for="ngay-hoc">Ngày học</label>
            <input
              id="ngay-hoc"
              name="ngayHoc"
              type="date"
              value="2027-03-15"
              min="2027-03-01"
              max="2027-03-31"
              required>
          </div>

          <div class="truong">
            <label for="gio-bat-dau">Giờ bắt đầu</label>
            <input
              id="gio-bat-dau"
              name="gioBatDau"
              type="time"
              value="09:30"
              min="08:00"
              max="17:00"
              step="900"
              required>
          </div>

          <div class="truong">
            <label for="lich-hen">Ngày và giờ hẹn tại địa điểm học</label>
            <p id="ghi-chu-lich">
              Ví dụ này giả định lịch hẹn theo vùng giờ
              Asia/Ho_Chi_Minh của địa điểm học.
            </p>
            <input
              id="lich-hen"
              name="lichHen"
              type="datetime-local"
              value="2027-03-15T09:30"
              min="2027-03-01T08:00"
              max="2027-03-31T17:00"
              step="900"
              aria-describedby="ghi-chu-lich"
              required>
          </div>

          <div class="truong">
            <label for="thang-tong-ket">Tháng tổng kết</label>
            <p id="goi-y-thang">
              Nếu phải nhập thủ công, dùng YYYY-MM, ví dụ 2027-03.
            </p>
            <input
              id="thang-tong-ket"
              name="thangTongKet"
              type="month"
              value="2027-03"
              min="2027-01"
              max="2027-12"
              aria-describedby="goi-y-thang"
              required>
          </div>

          <div class="truong">
            <label for="tuan-on-tap">Tuần ôn tập theo ISO</label>
            <p id="goi-y-tuan">
              Nếu phải nhập thủ công, dùng YYYY-Www,
              ví dụ 2027-W11.
            </p>
            <input
              id="tuan-on-tap"
              name="tuanOnTap"
              type="week"
              value="2027-W11"
              min="2027-W01"
              max="2027-W52"
              aria-describedby="goi-y-tuan"
              required>
          </div>
        </fieldset>

        <button type="submit">Gửi dữ liệu thời gian</button>
      </form>

      <p>
        Khi máy chủ chưa có tuyến /kiem-tra-thoi-gian,
        trình duyệt vẫn có thể tạo yêu cầu GET nhưng
        không có bảo đảm sẽ nhận được một trang kết quả.
      </p>
    </main>
  </body>
</html>
~~~

### 13.1. Vì sao ví dụ này giữ được chức năng khi tài nguyên lỗi?

1. **HTML có trước:** năm điều khiển, nhãn và nút gửi nằm trong tài liệu, không phải do JavaScript thêm sau.
2. **Dữ liệu có tên:** mỗi ô có `name`, để máy chủ biết trường nào là ngày, giờ, ngày–giờ, tháng, tuần.
3. **Định dạng ban đầu hợp lệ:** các giá trị `value` dùng cú pháp phù hợp với loại input.
4. **Có ràng buộc cơ bản:** `required`, `min`, `max`, `step` giúp trình duyệt báo lỗi trong những môi trường hỗ trợ tương ứng.
5. **Có hướng dẫn nhập tay:** với `month` và `week`, nội dung `aria-describedby` giúp khi bộ chọn không sẵn.
6. **Có ngữ cảnh múi giờ:** tài liệu nêu rõ vùng giờ giả định cho lịch hẹn; không suy ra nó từ chuỗi `datetime-local`.
7. **Không cần script:** trình duyệt có thể gửi GET bình thường; nhưng máy chủ vẫn phải xác nhận dữ liệu và tạo trang kết quả.
8. **CSS chỉ phục vụ trình bày:** nếu stylesheet lỗi, thứ tự đọc, nhãn và trường vẫn có trong DOM.

### 13.2. Nếu nghiệp vụ là **đặt lịch thật**, cân nhắc POST

Một thao tác đặt chỗ có thể thay đổi trạng thái hệ thống, do đó thường phù hợp với POST:

~~~html
<form action="/dat-lich" method="post">
  <label for="lich-that">Ngày và giờ tại vùng giờ được chọn</label>
  <input
    id="lich-that"
    name="lichDiaPhuong"
    type="datetime-local"
    required>

  <label for="vung-gio-dat">Vùng giờ của lịch hẹn</label>
  <select id="vung-gio-dat" name="vungGio" required>
    <option value="">Chọn vùng giờ</option>
    <option value="Asia/Ho_Chi_Minh">Asia/Ho_Chi_Minh</option>
    <option value="Europe/Paris">Europe/Paris</option>
  </select>

  <button type="submit">Gửi yêu cầu đặt lịch</button>
</form>
~~~

Máy chủ cần xác minh cả hai trường, kiểm tra giờ hợp lệ trong vùng giờ, khả năng còn chỗ và quyền đặt lịch, rồi trả phản hồi rõ ràng. **Không** thông báo “đặt lịch thành công” chỉ vì người dùng đã nhấn nút. POST qua HTTPS và các biện pháp bảo mật máy chủ phù hợp là cần thiết khi xử lý thông tin người dùng.

## 14. Kiểm tra dữ liệu bằng trình duyệt và máy chủ

### 14.1. Quy trình kiểm thử bằng tay

1. Mở trang bằng trình duyệt mục tiêu, ghi lại thiết bị và ngôn ngữ hiển thị.
2. Chọn một giá trị cho từng loại input; quan sát UI có thể khác nhau ở đâu.
3. Mở DevTools → Elements, đối chiếu `name`, `type` và `value` thực tế.
4. Mở DevTools → Network, gửi GET hoặc POST tới endpoint thử nghiệm.
5. Kiểm tra tên và giá trị trong query hoặc payload: có `T` trong `datetime-local`, `W` trong `week`, không có `Z`/offset bị thêm ngoài ý muốn.
6. Thử các giá trị biên bằng `min`/`max` và các bước lệch theo `step`.
7. Kiểm tra giá trị rỗng với `required`, rồi so sánh khi bỏ `required`.
8. Dùng bàn phím và công nghệ hỗ trợ nếu có, kiểm tra nhãn, thứ tự Tab, thông báo lỗi.
9. Thử trình duyệt hoặc phiên bản không có picker `month`/`week` như dự kiến.
10. Tắt JavaScript và CSS riêng biệt rồi tải lại để xác nhận biểu mẫu nền tảng còn sử dụng được.
11. Kiểm tra phản hồi máy chủ cho giá trị không hợp lệ được gửi trực tiếp, không chỉ từ UI.

**Không sử dụng dữ liệu nhạy cảm thật** trong khi chẩn đoán trên môi trường phát triển. Network và Console có thể hiện rõ payload mà người kiểm thử gửi.

### 14.2. Ma trận kiểm thử

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TIME-01 | Chọn ngày 15/03/2027 | Giá trị `date` chuẩn là `2027-03-15` dù UI hiển thị khác. |
| TIME-02 | Chọn 09:30 | `time` gửi `09:30`, không thêm “AM” vào value. |
| TIME-03 | Chọn 15/03/2027 lúc 09:30 | `datetime-local` gửi `2027-03-15T09:30`, không chứa offset. |
| TIME-04 | Chọn tháng 03/2027 | `month` gửi `2027-03`, không tự thêm ngày. |
| TIME-05 | Chọn tuần ISO thứ 11 năm 2027 | `week` gửi `2027-W11`. |
| TIME-06 | Nhập 30/02/2027 | Giá trị ngày sai không được chấp nhận như ngày hợp lệ trên môi trường hỗ trợ; máy chủ cũng từ chối. |
| TIME-07 | Chọn giờ ngoài 08:00–17:00 | Ràng buộc `min`/`max` có thể báo lỗi; máy chủ kiểm tra lại. |
| TIME-08 | Chọn giờ 09:10 với `step="900"`, `min="08:00"` | Không khớp bước 15 phút; cần kiểm tra/từ chối hoặc xử lý làm tròn theo chính sách. |
| TIME-09 | Trường `required` bị bỏ trống | Trình duyệt chặn gửi bình thường khi ràng buộc áp dụng; máy chủ vẫn phải xác minh. |
| TIME-10 | Trình duyệt không hỗ trợ `week` | Có đường nhập và hướng dẫn rõ; máy chủ xác minh cú pháp tuần. |
| TIME-11 | Tắt CSS | Nhãn, hướng dẫn và input vẫn đọc được, thao tác được. |
| TIME-12 | Tắt JavaScript | Biểu mẫu HTML vẫn gửi yêu cầu với endpoint thật. |
| TIME-13 | Nhập `datetime-local` tại vùng có giờ DST không tồn tại | Máy chủ nhận diện và yêu cầu giải quyết theo quy tắc vùng giờ, không tự đoán timestamp. |
| TIME-14 | Mở lại dữ liệu trên thiết bị khác locale | Giá trị lưu theo chuẩn vẫn giữ ý nghĩa ban đầu; giao diện hiển thị có thể thay đổi. |

### 14.3. Kiểm tra phía máy chủ phải theo đúng **kiểu** dữ liệu

Đối với dữ liệu nhận được:

- **Ngày:** kiểm tra ngày thực sự tồn tại (tháng, năm nhuận), phạm vi cho phép và ý nghĩa nghiệp vụ.
- **Giờ:** kiểm tra giờ/phút/giây hợp lệ và khung giờ dịch vụ.
- **Ngày–giờ địa phương:** kiểm tra cú pháp, ngày thực sự tồn tại, vùng giờ liên quan, trường hợp đổi giờ và trạng thái lịch.
- **Tháng:** kiểm tra tháng 01–12 và giới hạn báo cáo; không tự giả định một ngày mà người dùng chưa chọn.
- **Tuần:** kiểm tra số tuần hợp lệ theo **năm tuần ISO**, kể cả năm chỉ có 52 tuần; tính khoảng ngày nếu cần.

HTML validation giúp trải nghiệm tốt hơn, nhưng yêu cầu HTTP có thể đến từ công cụ khác hoặc từ một trình duyệt fallback thành text. **Không tin tuyệt đối chuỗi gửi lên**; dùng thư viện ngày giờ đáng tin phù hợp với máy chủ nếu nghiệp vụ phức tạp.

## 15. Những lỗi thường gặp và cách sửa

### Lỗi A — Ghi ngày theo định dạng hiển thị vào `value`

~~~html
<!-- Sai: đây không phải chuỗi value của date theo chuẩn HTML. -->
<input type="date" name="ngay" value="15/03/2027">
~~~

Sửa:

~~~html
<input type="date" name="ngay" value="2027-03-15">
~~~

Giao diện có thể **hiển thị** theo ngày/tháng/năm, nhưng mã nguồn/giá trị gửi dùng chuẩn HTML.

### Lỗi B — Dùng `datetime-local` để truyền UTC

~~~html
<!-- Sai: có Z nên không phải giá trị datetime-local hợp lệ. -->
<input
  type="datetime-local"
  name="lichHen"
  value="2027-03-15T09:30Z">
~~~

Sửa bằng giá trị địa phương:

~~~html
<input
  type="datetime-local"
  name="lichHen"
  value="2027-03-15T09:30">
~~~

Và thu thập/khai báo thêm vùng giờ khi hệ thống cần tính thời điểm tuyệt đối.

### Lỗi C — Tưởng `step="15"` là 15 phút

~~~html
<!-- Sai ý định: với time, 15 nghĩa là 15 giây. -->
<input type="time" name="gio" min="08:00" step="15">
~~~

Sửa:

~~~html
<input type="time" name="gio" min="08:00" step="900">
~~~

### Lỗi D — Dùng ngày để thay cho một tháng hoặc một tuần

~~~html
<!-- Buộc chọn ngày, dù nghiệp vụ chỉ cần tháng. -->
<input type="date" name="thangBaoCao">
~~~

Sửa theo đúng đơn vị:

~~~html
<input type="month" name="thangBaoCao">
~~~

Nếu yêu cầu là tuần ISO:

~~~html
<input type="week" name="tuanBaoCao">
~~~

Cần xử lý trường hợp trình duyệt không có UI `month`/`week` phù hợp.

### Lỗi E — Dùng số tuần nhưng không có **năm tuần ISO**

~~~html
<!-- Thiếu thông tin năm: tuần 01 của năm nào? -->
<input type="number" name="soTuan" min="1" max="53">
~~~

Nếu nghiệp vụ yêu cầu **một tuần ISO trong một năm cụ thể**, dùng `type="week"` hoặc thu thập rõ năm tuần và số tuần, xác minh năm có tuần 53 hay không. Trường số 1–53 riêng lẻ không đủ biểu diễn một khoảng thời gian duy nhất.

### Lỗi F — Tin rằng `month`/`week` luôn có picker

~~~html
<label for="tuan-thieu-goi-y">Tuần</label>
<input id="tuan-thieu-goi-y" name="tuan" type="week">
~~~

Nếu trình duyệt fallback sang text, người dùng có thể không biết cú pháp. Sửa bằng nhãn và hướng dẫn:

~~~html
<label for="tuan-co-goi-y">Tuần ISO</label>
<p id="dinh-dang-tuan">Nhập theo YYYY-Www, ví dụ 2027-W11.</p>
<input
  id="tuan-co-goi-y"
  name="tuan"
  type="week"
  aria-describedby="dinh-dang-tuan">
~~~

Máy chủ phải tự kiểm tra dữ liệu, đặc biệt với môi trường fallback.

### Lỗi G — Ghép chữ `Z` để “quy đổi múi giờ”

~~~js
// Sai ý định nếu value là ngày–giờ địa phương.
const giaTriDiaPhuong = "2027-03-15T09:30";
const khongPhaiQuyDoi = giaTriDiaPhuong + "Z";
~~~

Chuỗi ghép chỉ **gắn nhãn UTC cho giờ địa phương**, không phải phép chuyển đổi. Muốn chuyển thời gian cần vùng giờ của sự kiện và logic lịch tương ứng.

### Lỗi H — Kiểm tra `required` rồi tin chắc dữ liệu gửi lên hợp lệ

~~~html
<input type="date" name="ngay" required>
~~~

Ràng buộc này chỉ yêu cầu giá trị ở trình duyệt trong luồng bình thường. Máy chủ vẫn phải kiểm tra ngày có tồn tại, trong phạm vi cho phép, người dùng có quyền chọn ngày đó và tài nguyên có sẵn.

## 16. Bài tập thực hành

### Bài A — Chọn kiểu đúng cho nghiệp vụ

Với các tình huống sau, hãy chọn **một** trong năm kiểu và giải thích:

1. Ngày sinh của học viên.
2. Giờ gửi thông báo lặp lại mỗi ngày.
3. Ngày và giờ có mặt tại trung tâm học tập.
4. Kỳ tổng kết theo tháng, không quan tâm ngày cụ thể.
5. Báo cáo tiến độ theo tuần ISO.
6. Một cuộc họp trực tuyến cần diễn ra tại thời điểm chính xác cho người ở nhiều vùng giờ: loại input nào và **cần thêm trường thông tin gì**?

### Bài B — Dự đoán dữ liệu gửi

Cho biểu mẫu:

~~~html
<form action="/loc" method="get">
  <input type="date" name="ngay" value="2027-03-15">
  <input type="time" name="gio" value="09:30">
  <input type="datetime-local" name="ngayGio"
         value="2027-03-15T09:30">
  <input type="month" name="thang" value="2027-03">
  <input type="week" name="tuan" value="2027-W11">
  <button type="submit">Lọc</button>
</form>
~~~

Hãy:

1. Viết năm cặp tên–giá trị dự kiến.
2. Giải thích tại sao dấu hai chấm trong giá trị giờ có thể thành `%3A` trên query URL.
3. Chỉ ra những trường không chứa thông tin vùng giờ.
4. Nếu bỏ `name="tuan"`, điều gì thay đổi trong dữ liệu gửi?

### Bài C — Hiểu bước theo từng kiểu

Điền đơn vị của `step`:

| Trường | Cấu hình | Đơn vị và ý nghĩa cần điền |
| --- | --- | --- |
| 1 | `type="date" step="7"` | ? |
| 2 | `type="time" step="900"` | ? |
| 3 | `type="datetime-local" step="1800"` | ? |
| 4 | `type="month" step="3"` | ? |
| 5 | `type="week" step="2"` | ? |

Vì sao giá trị hợp lệ còn phụ thuộc **mốc cơ sở bước**?

### Bài D — Sửa biểu mẫu nhập thời gian

Mã hiện tại:

~~~html
<form action="/dat-lich" method="post">
  <div>Ngày hẹn</div>
  <input id="ngayHen" type="date" value="15/03/2027">

  <div>Giờ hẹn</div>
  <input id="gioHen" name="gioHen" type="time" step="15">

  <div>Ngày và giờ họp trực tuyến</div>
  <input id="lichHop" name="lichHop" type="datetime-local"
         value="2027-03-15T09:30Z">

  <button type="submit">Đặt lịch</button>
</form>
~~~

Hãy sửa:

- Nhãn thực sự liên kết tới điều khiển.
- `name` bị thiếu.
- Chuỗi `value` của `date` và `datetime-local`.
- `step` nếu muốn giờ cách nhau **15 phút**.
- Cách biểu diễn vùng giờ cho cuộc họp trực tuyến.
- Các điều kiện máy chủ cần xác minh trước khi ghi nhận đặt lịch.

### Bài E — Tuần ISO và ranh giới năm

1. `2020-W53` có thể bao gồm những ngày đầu tháng 01/2021 không?
2. Có phải năm nào cũng có tuần `W53` không?
3. Vì sao không thể thay `2027-W11` bằng một ngày `2027-03-11`?
4. Khi lưu thông tin “tuần học”, bạn sẽ lưu dữ liệu nào để giữ được ý nghĩa?

### Bài F — Kiểm tra khả năng chịu lỗi

Bạn có một biểu mẫu chọn **tháng báo cáo** và **tuần ôn tập**. Trên một trình duyệt cũ, cả hai kiểu đều xuất hiện như ô văn bản. Người dùng nhập `2027-13` và `2027-W54` rồi nhấn gửi.

Hãy nêu:

1. Rủi ro nếu máy chủ chỉ tin trình duyệt đã kiểm tra.
2. Cách viết hướng dẫn nhập trong HTML để người dùng không phải đoán định dạng.
3. Cách máy chủ phản hồi khi gặp dữ liệu không hợp lệ.
4. Làm sao bảo đảm biểu mẫu vẫn có thể gửi yêu cầu khi JavaScript bị tắt, nhưng **không** chấp nhận dữ liệu sai.

### Đáp án tự đối chiếu

<details>
<summary>Mở phần gợi ý sau khi tự làm</summary>

**Bài A:** (1) `date`; (2) `time`; (3) `datetime-local`; (4) `month`; (5) `week`; (6) `datetime-local` **và** vùng múi giờ áp dụng, kèm kiểm tra giờ không tồn tại/nhập nhằng nếu có. Một giá trị `datetime-local` đơn lẻ không xác định thời điểm toàn cầu.

**Bài B:** Năm cặp dữ liệu:

~~~text
ngay=2027-03-15
gio=09:30
ngayGio=2027-03-15T09:30
thang=2027-03
tuan=2027-W11
~~~

Khi được mã hóa thành query, dấu hai chấm có thể biểu diễn thành `%3A`. Không trường nào mang múi giờ; `datetime-local` cũng không. Nếu bỏ `name="tuan"`, ô tuần thường **không góp cặp dữ liệu có tên** trong lần gửi bình thường.

**Bài C:** (1) 7 **ngày**; (2) 900 **giây** = 15 phút; (3) 1.800 **giây** = 30 phút; (4) 3 **tháng**; (5) 2 **tuần**. Bước được tính từ `min` hợp lệ, nếu không thì mốc khác theo quy tắc của input; cùng khoảng bước nhưng mốc khác nhau cho ra các giá trị hợp lệ khác nhau.

**Bài D — Một cách sửa:**

~~~html
<form action="/dat-lich" method="post">
  <label for="ngayHen">Ngày hẹn</label>
  <input
    id="ngayHen"
    name="ngayHen"
    type="date"
    value="2027-03-15"
    required>

  <label for="gioHen">Giờ hẹn</label>
  <input
    id="gioHen"
    name="gioHen"
    type="time"
    min="08:00"
    step="900"
    required>

  <label for="lichHop">Ngày và giờ họp trực tuyến</label>
  <input
    id="lichHop"
    name="lichHop"
    type="datetime-local"
    value="2027-03-15T09:30"
    required>

  <label for="vungGio">Vùng giờ của lịch họp</label>
  <select id="vungGio" name="vungGio" required>
    <option value="">Chọn vùng giờ</option>
    <option value="Asia/Ho_Chi_Minh">Asia/Ho_Chi_Minh</option>
    <option value="Europe/Paris">Europe/Paris</option>
  </select>

  <button type="submit">Gửi yêu cầu đặt lịch</button>
</form>
~~~

Máy chủ cần kiểm tra ngày/giờ, vùng múi giờ, quyền đặt lịch, khung giờ còn chỗ và xử lý tránh tạo trùng. Nếu “Ngày hẹn” và “Ngày–giờ họp” được thiết kế là **cùng một sự kiện**, máy chủ còn phải xác minh hai trường này nhất quán hoặc tinh giản form chỉ còn một nguồn dữ liệu.

**Bài E:** (1) Có: `2020-W53` kéo dài đến Chủ nhật 03/01/2021. (2) Không, chỉ một số năm ISO có 53 tuần. (3) `2027-W11` là **một tuần**, không phải ngày 11/03/2027. (4) Lưu cặp **năm tuần + số tuần** theo chuẩn, ví dụ chuỗi `2027-W11`, rồi tính khoảng ngày từ đó theo quy tắc ISO nếu cần.

**Bài F:** Nếu fallback thành text, người dùng có thể nhập chuỗi không hợp lệ và trình duyệt không tự xác minh đúng cú pháp tháng/tuần. Cần cung cấp nhãn và ví dụ như `YYYY-MM` hoặc `YYYY-Www`; máy chủ phải từ chối `2027-13` và `2027-W54` bằng thông báo dễ hiểu, giữ dữ liệu người dùng để sửa khi thích hợp. Việc biểu mẫu vẫn gửi theo HTML **không** đồng nghĩa máy chủ phải chấp nhận yêu cầu sai.

</details>

## 17. Câu hỏi tự kiểm tra

1. Khác biệt quan trọng nhất giữa `date` và `datetime-local` là gì?
2. Vì sao `type="time"` không đủ để biểu diễn một cuộc hẹn trực tuyến chính xác?
3. Một ô `date` hiển thị `15/03/2027` thì `input.value` chuẩn của nó là gì?
4. Giá trị `datetime-local` có tự chứa ký hiệu UTC `Z` hoặc offset như `+07:00` không?
5. Khi nào nghiệp vụ nên chọn `month` thay vì `date`?
6. ISO week `2020-W53` có thể bao gồm những ngày của năm dương lịch nào?
7. `step="900"` có ý nghĩa gì với `time`? Có cùng ý nghĩa với `date` không?
8. Vì sao phải có `name` trên điều khiển nếu muốn giá trị tham gia dữ liệu gửi?
9. Trên biểu mẫu GET, dấu `:` trong giờ có thể được mã hóa như thế nào?
10. Khi một ô không có giá trị và không có `required`, nó có nhất thiết biến mất khỏi tập dữ liệu gửi không?
11. Trình duyệt nào cũng có UI chọn tuần/tháng như nhau không?
12. Tại sao kiểm tra `required`, `min` và `max` ở trình duyệt không thay thế kiểm tra tại máy chủ?
13. Khi cần một timestamp, cần thông tin gì ngoài chuỗi `datetime-local`?
14. Việc thêm `Z` vào chuỗi `datetime-local` có tự chuyển đổi giờ địa phương sang UTC không?
15. Nếu không tải được CSS/JavaScript, điều gì giúp các điều khiển ngày giờ vẫn có thể gửi dữ liệu?

## 18. Ghi nhớ và checklist

**`date` = một ngày; `time` = một giờ trong ngày; `datetime-local` = ngày và giờ địa phương nhưng không có múi giờ; `month` = một tháng; `week` = một tuần ISO.** Những kiểu này nói lên **ý nghĩa dữ liệu** nhiều hơn là hình dạng của bộ chọn.

Trước khi triển khai biểu mẫu, hãy kiểm tra:

- Kiểu input có tương ứng với **đơn vị thời gian nghiệp vụ** không?
- Mọi điều khiển có `<label>` và `name` phù hợp không?
- Giá trị `value` và `min`/`max` có đúng cú pháp của chính kiểu đó không?
- `step` có được hiểu đúng đơn vị **ngày / giây / tháng / tuần** chưa?
- Máy chủ có phân biệt chuỗi `YYYY-MM`, `YYYY-Www` và `YYYY-MM-DD` không?
- Nếu có lịch hẹn toàn cầu, đã xác định vùng giờ và xử lý DST phù hợp chưa?
- Có tránh tự thêm `Z` hoặc parse ngày lịch thành timestamp sai ý nghĩa không?
- Các trường `month`/`week` có hướng dẫn đủ rõ khi trình duyệt fallback thành text không?
- Kiểm tra hợp lệ phía máy chủ có độc lập với UI của trình duyệt không?
- Người dùng có nhận được thông báo lỗi bằng văn bản và cơ hội sửa dữ liệu không?
- Với CSS hoặc JavaScript chưa tải, các điều khiển và nút submit vẫn có trong HTML không?
- Đã xem giá trị thực tế bằng DevTools Network hoặc `FormData` thay vì đoán từ giao diện chưa?

Chọn đúng kiểu nhập và hiểu chính xác **chuỗi giá trị gửi** giúp giảm lỗi định dạng, tránh nhầm múi giờ và xây dựng biểu mẫu HTML dễ tiếp cận, sử dụng được ngay cả khi giao diện hoặc tài nguyên bổ trợ tải chậm.

### Tài liệu tham khảo

- [HTML Living Standard — Input element and date/time states](https://html.spec.whatwg.org/multipage/input.html)
- [MDN — Using date and time formats in HTML](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Date_and_time_formats)
- [MDN — `<input type="date">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/date)
- [MDN — `<input type="time">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/time)
- [MDN — `<input type="datetime-local">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/datetime-local)
- [MDN — `<input type="month">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/month)
- [MDN — `<input type="week">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/week)
- [MDN — HTML `step` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/step)
- [MDN — HTMLInputElement.valueAsDate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/valueAsDate)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
