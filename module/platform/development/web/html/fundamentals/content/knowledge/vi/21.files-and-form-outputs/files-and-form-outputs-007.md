# `progress` cho tiến độ và phân biệt trạng thái chưa biết tổng

> **Chương:** Tệp và kết quả biểu mẫu  
> **Trọng tâm:** Dùng phần tử `<progress>` để biểu diễn tiến độ **của một công việc đang diễn ra**, phân biệt rõ khi **biết tổng khối lượng** và khi **chưa thể xác định tổng**. Truyền đạt trạng thái dễ hiểu, nhất quán giữa HTML, dữ liệu thực tế, trình duyệt và máy chủ; không dùng một con số phần trăm thiếu cơ sở để tạo cảm giác “đang chạy”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ngữ nghĩa của `<progress>`, thuộc tính `value`, `max` và lý do **không có `min`**.
2. Phân biệt tiến độ **xác định được** (*determinate*) với tiến độ **chưa biết tổng** (*indeterminate*) bằng ví dụ HTML.
3. Giải thích vì sao `value="0"` không tương đương việc **bỏ thuộc tính `value`**, và vì sao không nên dùng `value=""` làm tín hiệu “không biết tổng”.
4. Tính phần trăm từ dữ liệu có ý nghĩa, sử dụng `progress.value`, `progress.max` và `progress.position` chính xác.
5. Chọn đúng `<progress>` hay `<meter>` tùy công việc đang tiến triển hay giá trị đo trong một khoảng.
6. Gắn nhãn, mô tả trạng thái, thông báo lỗi/thành công và cập nhật có kiểm soát cho người dùng bàn phím, trình đọc màn hình và người dùng không thấy màu sắc/hoạt ảnh.
7. Nhận biết sự khác nhau giữa **tiến độ truyền tệp lên máy chủ** và **tiến độ máy chủ kiểm tra/xử lý tệp**; không tự coi 100% upload là thành công nghiệp vụ.
8. Xây dựng và kiểm thử một biểu mẫu tải tệp lên có thể hoạt động **không cần JavaScript**, rồi tăng cường hiển thị tiến độ khi có dữ liệu đáng tin cậy.

## 1. Vì sao cần phân biệt “biết được bao nhiêu” và “đang làm nhưng không biết còn bao lâu”?

Giả sử một nền tảng học HTML cho phép học viên nộp tệp bài tập. Sau khi chọn tệp và nhấn **Nộp bài**, trang có thể trải qua nhiều giai đoạn:

1. Trình duyệt chuyển dữ liệu tệp lên máy chủ.
2. Máy chủ nhận đủ dữ liệu.
3. Máy chủ kiểm tra định dạng, kích thước, quyền truy cập và nội dung tệp.
4. Máy chủ lưu bản nộp và tạo kết quả phản hồi.
5. Trình duyệt nhận xác nhận để hiển thị trạng thái cuối cùng.

Nếu trình duyệt biết đã truyền **4 MB trên tổng 10 MB** của yêu cầu, ta có thể hiển thị tiến độ truyền khoảng **40%**. Nhưng nếu máy chủ đang kiểm tra tệp và **không có thông tin về tổng số bước/khối lượng**, không có cơ sở để hiển thị “83%”. Trạng thái đúng hơn là **“Đang kiểm tra bài nộp, chưa xác định thời gian hoàn tất”** với thanh tiến độ **không xác định**.

Phân biệt hai trường hợp giúp người dùng không bị hiểu nhầm:

| Tình huống | Có tổng công việc đáng tin cậy không? | Cách biểu diễn phù hợp |
| --- | --- | --- |
| Đã chuyển 4 MB của một yêu cầu có tổng 10 MB | Có | `<progress value="4" max="10">` và thông tin “4/10 MB”. |
| Đã xử lý 7 bản ghi trong 20 bản ghi | Có | `<progress value="7" max="20">` và “7/20 bản ghi”. |
| Đang kết nối đến dịch vụ, chưa biết số bước còn lại | Chưa biết | `<progress>` **không có `value`**, kèm trạng thái bằng chữ. |
| Máy chủ đang kiểm tra một tệp; chưa có API tiến độ | Chưa biết | Thanh không xác định, không tạo phần trăm giả. |
| Gửi tệp hoàn tất nhưng chờ phản hồi máy chủ | Tổng byte truyền đã biết, **tổng xử lý chưa biết** | Chuyển sang trạng thái “Đang xử lý”, không tuyên bố nộp thành công. |
| Tác vụ đã thành công và được xác nhận | Đã có kết quả cuối cùng | Thông báo **Hoàn tất**; có thể ẩn thanh tiến độ hoặc hiển thị 100% cùng trạng thái rõ. |
| Tác vụ gặp lỗi và dừng | Công việc đã thất bại | Hiển thị lỗi và cách thử lại; không để thanh chạy vô hạn. |

**Ý chính:** phần tử `<progress>` mô tả **mức hoàn thành của công việc**. Nó không tự thực hiện tải tệp, không tự biết còn bao lâu và không thể thay thế phản hồi từ máy chủ.

## 2. `<progress>` là phần tử HTML ngữ nghĩa

Ví dụ đơn giản:

~~~html
<label for="tien-do-bai">Tiến độ hoàn thành bài thực hành</label>
<progress id="tien-do-bai" value="3" max="5">3 trên 5 bước</progress>
<p>Đã hoàn thành 3/5 bước.</p>
~~~

Trong ví dụ:

- `<progress>` là phần tử HTML biểu diễn tiến độ **một hoạt động đang thực hiện**.
- `value="3"` là lượng công việc đã hoàn thành theo một đơn vị do ứng dụng định nghĩa.
- `max="5"` là tổng khối lượng công việc trong cùng đơn vị.
- Tỷ lệ hoàn thành là `3 / 5 = 0,6`, tương đương **60%**.
- `<label for="tien-do-bai">` đặt tên cho thanh tiến độ.
- Nội dung giữa `<progress>` và `</progress>` phục vụ ngữ cảnh/fallback ở môi trường cũ; nên có **văn bản trạng thái hiển thị riêng** cho người dùng hiện đại.

`<progress>` có **thẻ đóng** `</progress>`. Nó không phải phần tử void như `<input>` hoặc `<img>`.

### 2.1. Không cần tự xây thanh bằng những `<div>` vô nghĩa

Ví dụ chỉ trang trí:

~~~html
<!-- Chỉ có hình thức, không truyền đạt ngữ nghĩa tiến độ. -->
<div class="thanh">
  <div class="phan-da-hoan-thanh" style="width: 60%"></div>
</div>
~~~

Thanh này có thể trông đẹp nhưng không tự mang đầy đủ ngữ nghĩa của một tiến trình cho công nghệ hỗ trợ. Nếu chỉ cần một thanh tiến độ chuẩn, ưu tiên:

~~~html
<progress value="60" max="100">60%</progress>
~~~

Nếu buộc phải thiết kế hoàn toàn bằng thành phần tùy biến, cần triển khai các đặc tính trợ năng như vai trò `progressbar`, tên truy cập và giá trị ARIA phù hợp; đó là công việc bổ sung chứ không phải lý do bỏ phần tử HTML sẵn có.

### 2.2. Ý nghĩa của đơn vị là do ứng dụng quyết định

Tổng có thể là số bước, số tệp, số bản ghi, số byte hoặc đơn vị công việc khác. Ví dụ:

~~~html
<!-- 8 tệp trên tổng 10 tệp -->
<progress value="8" max="10">8/10 tệp</progress>

<!-- 360 đơn vị trong tổng 1200 đơn vị công việc -->
<progress value="360" max="1200">360/1200</progress>

<!-- 0,5 của tổng 1,0 -->
<progress value="0.5">50%</progress>
~~~

Trong trường hợp cuối, không khai báo `max` nên trình duyệt dùng giá trị mặc định **1**. Các thang đo chỉ có ý nghĩa khi `value` và `max` dùng **cùng một đơn vị**.

## 3. `value` và `max`: cú pháp, giới hạn, giá trị mặc định

| Thuộc tính | Ý nghĩa | Quy tắc quan trọng |
| --- | --- | --- |
| `value` | Lượng công việc đã hoàn tất | Khi **có mặt**, biểu diễn trạng thái xác định được; dùng số hữu hạn hợp lệ trong khoảng `0..max`. |
| `max` | Tổng lượng công việc | Nếu có mặt, phải là số hữu hạn **lớn hơn 0**; nếu vắng mặt, mặc định là **1**. |
| `min` | **Không hỗ trợ trên `<progress>`** | Mốc bắt đầu luôn là **0**; không đặt `min` như với một số điều khiển khác. |

### 3.1. Tiến độ xác định được (*determinate*)

~~~html
<label for="tien-do-xac-dinh">Đã chuyển tệp</label>
<progress
  id="tien-do-xac-dinh"
  value="40"
  max="100">40%</progress>
<p>Đã chuyển 40% dữ liệu của yêu cầu tải lên.</p>
~~~

Vì biết **tổng = 100 đơn vị**, trình duyệt có thể hiển thị mức hoàn thành 40%. Với dữ liệu khác, có thể dùng đơn vị gốc:

~~~html
<progress value="4" max="10">4/10 MB</progress>
~~~

Hai đoạn biểu diễn tỷ lệ **40%**, nhưng đơn vị `4/10 MB` cho người dùng biết một khối lượng cụ thể.

### 3.2. Tiến độ không xác định được (*indeterminate*)

~~~html
<label for="tien-do-chua-biet">Kiểm tra tệp bài tập</label>
<progress id="tien-do-chua-biet">Đang kiểm tra tệp</progress>
<p>Máy chủ đang kiểm tra nội dung. Chưa có thông tin về thời gian hoàn tất.</p>
~~~

Điểm quyết định là **không có thuộc tính `value`**. Trình duyệt có thể hiển thị thanh không xác định bằng một hoạt ảnh hoặc biểu diễn khác, tùy nền tảng.

Không nên tạo phần trăm ngẫu nhiên để lấp khoảng trống dữ liệu. Khi chưa biết tổng, phải **nói thật rằng chưa biết tổng**.

### 3.3. `value="0"` khác hẳn không có `value`

So sánh:

~~~html
<!-- Đã biết tổng là 100, hiện đã hoàn thành 0. -->
<progress value="0" max="100">0%</progress>

<!-- Công việc đang diễn ra nhưng chưa biết tổng. -->
<progress max="100">Đang xử lý, chưa xác định tiến độ</progress>
~~~

Ở dòng thứ nhất, hệ thống **biết tổng công việc** và hiện **chưa hoàn thành phần nào**. Dòng thứ hai không cung cấp giá trị hoàn thành, nên thanh ở trạng thái **indeterminate**.

**Đừng dùng `value=""` để biểu diễn trạng thái chưa biết.** Thuộc tính vẫn **có mặt**, khác với việc bỏ hẳn thuộc tính; trình duyệt có thể diễn giải một giá trị không hợp lệ theo quy tắc của trạng thái xác định. Khi chưa biết tổng, **xóa thuộc tính `value`**.

### 3.4. Phần trăm không nằm trong thuộc tính `value`

~~~html
<!-- Không đúng: value phải là số, không kèm dấu %. -->
<progress value="40%" max="100">40%</progress>

<!-- Đúng: dùng số thuần. -->
<progress value="40" max="100">40%</progress>
~~~

Với `max="100"`, giá trị `40` tương đương 40%. Với `max="10"`, `value="4"` cũng tương đương 40%. Không nên hiểu `value` luôn là “số phần trăm”.

### 3.5. Tránh giá trị sai phạm vi

Các giá trị minh họa:

| Mã HTML | Cách hiểu dự kiến | Nhận xét |
| --- | --- | --- |
| `<progress value="0" max="100">` | 0% | Hợp lệ về phạm vi. |
| `<progress value="45" max="100">` | 45% | Hợp lệ. |
| `<progress value="100" max="100">` | 100% | Hợp lệ; **chưa tự chứng minh nghiệp vụ thành công**. |
| `<progress value="1" max="1">` | 100% | Hợp lệ. |
| `<progress value="120" max="100">` | Lớn hơn tổng | Sai ý định của tác giả; trình duyệt có quy tắc giới hạn giá trị hiển thị, nhưng dữ liệu ứng dụng cần được sửa. |
| `<progress value="-5" max="100">` | Âm | Sai phạm vi; không có khối lượng hoàn thành âm. |
| `<progress value="20" max="0">` | Tổng bằng 0 | `max` không hợp lệ; phải > 0. |
| `<progress value="abc" max="100">` | Không phải số | Không dùng dữ liệu như vậy để hiển thị tiến độ. |

Trình duyệt có thuật toán xử lý khi giá trị ngoài phạm vi hoặc sai cú pháp, nhưng **đừng dựa vào việc tự sửa của trình duyệt làm tính năng chính**. Ứng dụng phải kiểm tra khối lượng đã xử lý và tổng trước khi gán thuộc tính.

## 4. Tính phần trăm chính xác khi biết tổng

Khi có `completed` và `total` hợp lệ, ta có:

\[
\text{Tỷ lệ hoàn thành} = \frac{\text{completed}}{\text{total}}
\]

\[
\text{Phần trăm hoàn thành} = \frac{\text{completed}}{\text{total}}\times 100\%
\]

Ví dụ: xử lý được 15 trên 25 bản ghi:

\[
\frac{15}{25}\times100\% = 60\%
\]

HTML:

~~~html
<label for="tien-do-ban-ghi">Xử lý bản ghi</label>
<progress id="tien-do-ban-ghi" value="15" max="25">15/25</progress>
<p>Đã xử lý 15 trên 25 bản ghi (60%).</p>
~~~

### 4.1. Dùng số gốc hay thang 0–100?

Cả hai đều hợp lý khi biểu diễn trung thực:

~~~html
<!-- Cùng tỷ lệ 60%. -->
<progress value="15" max="25">15/25</progress>
<progress value="60" max="100">60%</progress>
~~~

Dùng **giá trị gốc** giúp ứng dụng giữ thông tin số bước/số bản ghi. Dùng **thang 100** tiện cho hiển thị phần trăm. Khi cập nhật giao diện bằng JavaScript, nên giữ một nguồn dữ liệu chuẩn rồi suy ra cả thanh và văn bản, tránh chỗ ghi “15/25” nhưng thanh lại là “72%”.

### 4.2. Công việc có trọng số không đều

Giả sử bài nộp gồm:

1. Truyền tệp lên máy chủ.
2. Kiểm tra cấu trúc HTML.
3. Chạy kiểm tra tự động.
4. Lưu kết quả và phản hồi.

Đánh dấu “đã xong bước 1/4 = 25%” chỉ đúng nếu **bốn bước được coi là bốn đơn vị công việc bằng nhau theo quy ước nghiệp vụ**. Nếu truyền tệp chiếm vài giây nhưng chạy kiểm tra tự động mất nhiều phút, phần trăm theo **số bước** không đo thời gian còn lại.

Vì vậy cần nói rõ:

- “Đã hoàn thành **1/4 giai đoạn**” là dữ liệu theo số giai đoạn.
- “Đã hoàn thành **25% thời gian**” là tuyên bố khác, cần mô hình đo thời gian.
- Khi giai đoạn cuối không biết tổng, có thể chuyển trạng thái sang **indeterminate** cho riêng giai đoạn đó.

Đừng pha trộn các đơn vị hoặc đưa ra phần trăm tổng hợp thiếu cơ sở.

## 5. Chuyển đổi trạng thái bằng JavaScript

Đây là phần kỹ thuật quan trọng nhất của bài.

### 5.1. Từ chưa biết tổng sang có số liệu

HTML ban đầu:

~~~html
<label for="tien-do-dong">Tiến độ thực hiện</label>
<progress id="tien-do-dong" max="100">Đang xử lý</progress>
<p id="trang-thai-dong" role="status">
  Đang chuẩn bị, chưa xác định được tiến độ.
</p>
~~~

Khi có thông tin tổng và lượng đã xử lý:

~~~js
const progress = document.getElementById("tien-do-dong");
const status = document.getElementById("trang-thai-dong");

progress.max = 100;
progress.value = 35;
status.textContent = "Đã xử lý 35% công việc đã đo được.";
~~~

Vì đã gán `progress.value`, thanh chuyển sang **determinate**.

### 5.2. Từ có số liệu sang chưa biết tổng

Khi giai đoạn tiếp theo không có tổng:

~~~js
progress.removeAttribute("value");
status.textContent = "Đã chuyển dữ liệu; đang chờ máy chủ kiểm tra.";
~~~

**Không làm như sau:**

~~~js
// Sai ý định: vẫn là trạng thái có value, không phải indeterminate.
progress.value = 0;

// Không dùng giá trị thuộc tính rỗng làm ký hiệu chưa biết.
progress.setAttribute("value", "");
~~~

Việc chuyển về indeterminate cần **bỏ thuộc tính**, vì trạng thái của `<progress>` phụ thuộc **sự hiện diện của `value`**, không chỉ giá trị số đang đọc.

### 5.3. API `position`: cách kiểm tra trạng thái một cách đáng tin

Phần tử có thuộc tính DOM `position` biểu diễn tỷ lệ hoàn thành trong khoảng `0..1`:

~~~js
const p = document.querySelector("progress");

console.log(p.max);       // Mặc định là 1 nếu không có max hợp lệ.
console.log(p.value);     // Giá trị hiện tại; với indeterminate getter trả 0.
console.log(p.position);  // -1 nếu indeterminate; 0..1 nếu determinate.
~~~

| Trạng thái | `p.value` khi đọc | `p.position` | Cách hiểu |
| --- | --- | --- | --- |
| Không có thuộc tính `value` | 0 | **-1** | Chưa biết mức hoàn thành. |
| Có `value="0" max="100"` | 0 | **0** | Biết tổng, đang ở 0%. |
| Có `value="25" max="100"` | 25 | **0.25** | Đã hoàn thành 25%. |
| Có `value="100" max="100"` | 100 | **1** | Đã đạt tổng theo chỉ số được đo. |

**Không kiểm tra `p.value === 0` để kết luận indeterminate**, vì cả trạng thái không biết tổng lẫn trạng thái có tổng và chưa làm gì đều có thể trả `0`. Dùng `p.position === -1` hoặc kiểm tra `!p.hasAttribute("value")`.

### 5.4. Hàm cập nhật với số liệu có kiểm tra

~~~js
function capNhatTienDo(thanh, daXong, tong) {
  if (
    !Number.isFinite(daXong) ||
    !Number.isFinite(tong) ||
    tong <= 0 ||
    daXong < 0 ||
    daXong > tong
  ) {
    // Không đưa các con số thiếu nhất quán lên giao diện.
    thanh.removeAttribute("value");
    return null;
  }

  thanh.max = tong;
  thanh.value = daXong;

  return Math.round((daXong / tong) * 100);
}
~~~

Hàm trên chọn chuyển sang **chưa xác định** khi dữ liệu không đủ tin cậy. Trong sản phẩm thực tế, dữ liệu sai có thể là lỗi hệ thống cần ghi log và hiển thị phản hồi, không chỉ âm thầm chuyển trạng thái.

Nếu `daXong = 0` và `tong = 10`, hàm vẫn đặt `value = 0` để thể hiện **0/10**, khác trường hợp không có tổng.

## 6. Tiến độ đang chạy, đã xong, thất bại và bị hủy là **bốn ý nghĩa khác nhau**

Một thanh tiến độ chỉ cung cấp **mức hoàn thành**, không đủ để đại diện mọi trạng thái nghiệp vụ.

### 6.1. Trạng thái gợi ý cho một lần nộp tệp

| Trạng thái | Nội dung văn bản nên hiển thị | Thanh tiến độ |
| --- | --- | --- |
| Chưa gửi (*idle*) | “Chưa nộp bài. Chọn tệp rồi nhấn Nộp bài.” | Có thể **ẩn** vì chưa có công việc đang chạy. |
| Đang kết nối, chưa biết tổng | “Đang bắt đầu tải lên…” | Indeterminate. |
| Đang tải có số liệu | “Đã truyền 4/10 MB (40%).” | Determinate, dữ liệu theo byte truyền. |
| Truyền xong, máy chủ còn xử lý | “Tải lên xong. Đang kiểm tra và lưu tệp…” | Indeterminate cho giai đoạn xử lý. |
| Thành công được xác nhận | “Nộp bài thành công. Mã xác nhận: …” | Có thể ẩn hoặc hiển thị hoàn tất cùng văn bản. |
| Lỗi | “Không thể tải lên: kết nối bị gián đoạn. Vui lòng thử lại.” | Dừng/ẩn, không tiếp tục chuyển động. |
| Người dùng hủy | “Đã hủy tải lên trên trình duyệt.” | Dừng/ẩn, cung cấp cách thử lại. |

### 6.2. Vì sao 100% upload chưa chắc là thành công?

Sự kiện **đã truyền đủ byte lên mạng** chỉ đánh dấu hoàn thành phần tải lên từ phía trình duyệt. Máy chủ có thể còn:

- Kiểm tra loại tệp và kích thước.
- Quét nội dung nguy hiểm.
- Phân tích cú pháp HTML.
- Chạy bài kiểm tra, so sánh kết quả.
- Lưu trữ tệp hoặc cập nhật cơ sở dữ liệu.
- Trả lỗi 400/413/415/500 hoặc một thông báo nghiệp vụ khác.

Do đó:

~~~text
100% dữ liệu upload
        ≠
100% công việc nộp bài
        ≠
Máy chủ đã xác nhận thành công
~~~

Đừng giữ một thanh 100% suốt nhiều phút mà không nói thêm điều gì. Hãy chuyển trạng thái bằng lời: **“Tệp đã chuyển xong; máy chủ đang xử lý”**, và dùng indeterminate nếu không có tổng xử lý.

### 6.3. Khi máy chủ phản hồi `202 Accepted`

HTTP `202 Accepted` thường biểu thị yêu cầu đã **được chấp nhận để xử lý** nhưng **chưa nhất thiết hoàn tất**. Nếu sản phẩm dùng xử lý nền, cần một cơ chế theo dõi trạng thái từ máy chủ hoặc đường xem kết quả sau đó.

Không tự diễn giải mọi mã 2xx thành “đã xử lý xong”. Giao diện cần dựa trên **hợp đồng API cụ thể**: lúc nào máy chủ mới xác nhận thao tác hoàn tất, lúc nào chỉ xác nhận tiếp nhận.

### 6.4. Thanh tiến độ có được lùi không?

Nếu hệ thống đo lại tổng khối lượng công việc hoặc thay đổi giai đoạn, giá trị phần trăm có thể **giảm** theo cách tính mới. Việc thay đổi bất ngờ làm người dùng khó tin tưởng.

Thiết kế tốt nên:

1. Xác định rõ **đơn vị và giai đoạn** của thanh.
2. Hạn chế thay tổng khi đang đo cùng một công việc nếu không có lý do.
3. Khi chuyển sang giai đoạn mới, cập nhật nhãn để người dùng biết đang đo việc khác.
4. Nếu không thể cung cấp phần trăm chính xác, dùng trạng thái không xác định thay vì tạo các số liệu giả.

## 7. `<progress>` khác `<meter>`, spinner và thanh trượt `<input type="range">`

Đây là một sai lầm về ngữ nghĩa rất thường gặp.

| Thành phần | Biểu diễn | Ví dụ đúng | Ví dụ không phù hợp |
| --- | --- | --- | --- |
| `<progress>` | **Tiến độ hoàn thành một hoạt động** | “Đã tải 40% tệp.” | “Dung lượng ổ đĩa đang sử dụng 40%.” |
| `<meter>` | **Giá trị đo hiện tại trong một khoảng đã biết** | “Ổ đĩa đã dùng 40%.” | “Còn 40% tiến độ tải tệp.” |
| Spinner/thông báo đang tải | Biểu đạt một tác vụ đang diễn ra, thường chưa có phần trăm | “Đang chờ kết quả…” | Hiển thị 65% khi không có nguồn số liệu. |
| `<input type="range">` | **Điều khiển để người dùng chỉnh giá trị** | Chọn âm lượng. | Thanh tiến độ tải tệp chỉ để xem. |

Ví dụ:

~~~html
<label for="tien-do-chay-bai">Chạy bộ kiểm tra HTML</label>
<progress id="tien-do-chay-bai" value="6" max="10">
  Đã chạy 6/10 bài kiểm tra
</progress>

<label for="dung-luong-dia">Dung lượng lưu trữ đã dùng</label>
<meter id="dung-luong-dia" value="0.6" min="0" max="1">
  Đã dùng 60%
</meter>
~~~

Trong `<meter>`, việc đã dùng 60% dung lượng không ngụ ý một **công việc đang thực hiện**. Trong `<progress>`, việc chạy 6/10 bài kiểm tra là một hoạt động tiến tới hoàn thành.

**Không dùng `<progress>` làm slider để người dùng kéo chọn phần trăm.** Nó không phải điều khiển tương tác để nhập giá trị.

## 8. Khả năng tiếp cận: tên, giá trị và thông báo trạng thái

Trình duyệt cung cấp ngữ nghĩa tiến độ từ phần tử `<progress>`. Tuy nhiên, người dùng vẫn cần biết **công việc nào** đang thực hiện và **điều gì vừa xảy ra**.

### 8.1. Gắn nhãn có ý nghĩa

~~~html
<label for="tien-do-upload">Tiến độ tải bài tập lên máy chủ</label>
<progress
  id="tien-do-upload"
  value="65"
  max="100">65%</progress>
<p>Đã truyền 65% dữ liệu bài tập.</p>
~~~

Nhãn “Tiến độ tải bài tập lên máy chủ” cụ thể hơn “Tiến độ” hoặc “Thanh số 1”. Nếu có nhiều tiến trình trên trang, mỗi thanh cần có tên đủ để phân biệt.

Với trường hợp không dùng `<label>` do cấu trúc bố cục, có thể dùng `aria-labelledby` trỏ tới tiêu đề đã có:

~~~html
<h2 id="tieu-de-kiem-tra">Kiểm tra tệp HTML</h2>
<progress aria-labelledby="tieu-de-kiem-tra">
  Đang kiểm tra
</progress>
<p>Máy chủ đang kiểm tra định dạng tệp.</p>
~~~

**Ưu tiên một tên truy cập rõ ràng**, tránh gắn nhiều nhãn lặp hoặc các thuộc tính ARIA dư thừa không có mục tiêu.

### 8.2. Đừng đặt toàn bộ thông báo chỉ **bên trong** `<progress>`

~~~html
<!-- Không đủ để truyền thông báo ở giao diện hiện đại. -->
<progress value="30" max="100">
  Đã xử lý 30%, dự kiến còn khoảng 2 phút.
</progress>
~~~

Trình duyệt hiện đại thường hiển thị phần tử này như một thanh, không phải khối văn bản bên trong. Thay bằng:

~~~html
<label for="thanh-tien-do">Xử lý dữ liệu</label>
<progress id="thanh-tien-do" value="30" max="100">30%</progress>
<p>Đã xử lý 30% dữ liệu.</p>
~~~

Văn bản ngoài thanh giúp người dùng biết trạng thái **khi không nhìn thấy hình dạng/màu sắc hoặc khi CSS không tải**.

### 8.3. Thông báo bằng chữ, không chỉ đổi màu

Không nên chỉ đổi thanh thành màu xanh khi xong hoặc đỏ khi lỗi. Hãy hiển thị:

- “Đã hoàn thành; tệp đã được lưu thành công.”
- “Tải lên bị gián đoạn; dữ liệu chưa được xác nhận.”
- “Đang chờ máy chủ xử lý; chưa có thời gian hoàn tất dự kiến.”

Trong ứng dụng thật, dùng thông báo dễ đọc, ngắn gọn và gắn với nội dung người dùng đang thao tác.

### 8.4. Cập nhật cho công nghệ hỗ trợ mà không làm phiền

Bạn có thể dùng một vùng thông báo trạng thái:

~~~html
<label for="tien-do-bao">Tải bài tập</label>
<progress id="tien-do-bao" value="25" max="100">25%</progress>
<p id="trang-thai-bao" role="status">
  Đã chuyển 25% dữ liệu.
</p>
~~~

`role="status"` thường tương đương thông báo live ở mức lịch sự (*polite*). **Không cập nhật vùng này sau từng byte hoặc mọi sự kiện mạng**, vì điều đó có thể gây quá nhiều thông báo trên trình đọc màn hình.

Một chiến lược là:

- Cập nhật thuộc tính `value` theo số liệu tiến độ thực.
- Hiển thị con số phần trăm bên ngoài thanh khi cần; có thể cập nhật thường hơn.
- Chỉ cập nhật vùng `role="status"` ở các mốc ý nghĩa (ví dụ 25%, 50%, 75%, kết thúc giai đoạn) và khi đổi trạng thái lớn như chờ xử lý, thành công hoặc lỗi.

Tần suất thông báo phù hợp phụ thuộc tác vụ và người dùng; quan trọng là **không phát hàng trăm thông báo mỗi giây**.

### 8.5. `aria-busy` không thay thế `<progress>`

Trong một vùng giao diện đang được cập nhật, `aria-busy="true"` có thể thông báo rằng nội dung vùng đang bận thay đổi. Khi hoàn tất phải đưa về `false` hoặc bỏ thuộc tính theo thiết kế.

Tuy nhiên, `aria-busy` **không biểu diễn 40% hay 80%** và không tự là thanh tiến độ. Không dùng nó như thay thế cho `<progress>` khi có nhu cầu truyền đạt tiến độ đo được.

### 8.6. Tôn trọng người dùng giảm chuyển động

Một thanh indeterminate có thể có hoạt ảnh do trình duyệt cung cấp. Không thêm CSS nhấp nháy mạnh hoặc hoạt ảnh liên tục gây khó sử dụng; nếu thiết kế hiệu ứng tùy biến, cần cân nhắc sở thích `prefers-reduced-motion`.

Trạng thái bằng chữ phải đọc được **ngay cả khi hoạt ảnh bị giảm hoặc bị tắt**.

## 9. Thiết kế giao diện theo giai đoạn của một lần nộp tệp

Một giao diện tiến độ tốt thường là **máy trạng thái đơn giản**, không chỉ một biến phần trăm.

~~~text
CHƯA GỬI
   |
   | Chọn tệp, gửi form hợp lệ
   v
CHUẨN BỊ / KHÔNG BIẾT TỔNG
   |
   | Có loaded/total đo được
   v
ĐANG TẢI / BIẾT TỔNG
   |
   | Đã chuyển hết byte
   v
ĐANG XỬ LÝ Ở MÁY CHỦ / CHƯA BIẾT TỔNG
   |
   +---------+----------+
   |         |          |
 Thành công  Lỗi      Bị hủy/ngắt
   |         |          |
   v         v          v
HOÀN TẤT  THỬ LẠI   KIỂM TRA TRẠNG THÁI
~~~

### 9.1. Không có dữ liệu tiến độ từ máy chủ thì xử lý thế nào?

Với một API chỉ trả phản hồi khi xử lý xong:

1. Khi gửi yêu cầu, hiển thị “Đang xử lý” và thanh indeterminate.
2. Khi có dữ liệu upload `loaded/total`, chuyển sang determinate **cho riêng quá trình truyền**.
3. Khi truyền xong, lại hiển thị “Máy chủ đang xử lý” và indeterminate.
4. Chỉ thông báo thành công khi có phản hồi đáp ứng hợp đồng nghiệp vụ.

Nếu máy chủ có một API cung cấp tổng số bản ghi/số bước hoàn thành, bạn có thể cập nhật thanh theo dữ liệu đó. Nếu máy chủ chỉ gửi “đang xử lý”, không thể suy ra phần trăm chính xác.

### 9.2. Cần biết tổng thì phải có **nguồn tổng thật**

Nguồn có thể là:

- Tổng số tệp mà người dùng đã chọn.
- Tổng số bài kiểm tra mà máy chủ lên kế hoạch chạy.
- Tổng số byte của yêu cầu upload khi API tiến độ cung cấp.
- Tổng số bản ghi trong tác vụ xử lý đã được xác định.

**Không lấy số giây trôi qua làm phần trăm** nếu hệ thống không có mô hình dự đoán được hiệu chuẩn và không nói rõ đó chỉ là ước lượng.

## 10. Sự kiện tiến độ mạng và giới hạn của dữ liệu quan sát

Phần tử `<progress>` **không tự nghe sự kiện mạng**. JavaScript phải nhận số liệu từ API phù hợp rồi cập nhật.

Với `XMLHttpRequest`, các sự kiện tiến độ có thể cung cấp:

| Thuộc tính của `ProgressEvent` | Ý nghĩa |
| --- | --- |
| `loaded` | Lượng dữ liệu đã chuyển/được xử lý trong phép đo của sự kiện. |
| `total` | Tổng lượng dữ liệu theo phép đo, khi biết được. |
| `lengthComputable` | Cho biết có thể tính tỷ lệ `loaded/total` hay không. |

### 10.1. Tính tỷ lệ khi có tổng

~~~js
function xuLySuKienTienDo(event, thanh) {
  if (event.lengthComputable && event.total > 0) {
    thanh.max = event.total;
    thanh.value = Math.min(event.loaded, event.total);
  } else {
    thanh.removeAttribute("value");
  }
}
~~~

Khi `lengthComputable` là `false`, **không được lấy `loaded / total`** để tạo phần trăm. Nếu `total` bằng 0, việc chia cũng không tạo ra một tỷ lệ có ý nghĩa. Chuyển thanh sang trạng thái **không xác định** thay vì tạo `NaN` hoặc `Infinity`.

### 10.2. Download và upload là hai luồng khác nhau

~~~js
const xhr = new XMLHttpRequest();

// Tiến độ nhận dữ liệu từ máy chủ:
xhr.addEventListener("progress", (event) => {
  console.log("Download progress:", event.loaded, event.total);
});

// Tiến độ gửi dữ liệu từ trình duyệt lên máy chủ:
xhr.upload.addEventListener("progress", (event) => {
  console.log("Upload progress:", event.loaded, event.total);
});
~~~

Sự kiện `progress` trên chính đối tượng `xhr` thường liên quan đến **phần tải xuống/nhận phản hồi**. Với tiến độ **tải lên**, cần nghe ở `xhr.upload`.

### 10.3. `file.size` không luôn là `ProgressEvent.total`

Một form gửi tệp bằng `multipart/form-data` còn có:

- Thông tin tên trường.
- Ranh giới giữa các phần multipart.
- Các trường khác như mã học viên hoặc ghi chú.
- Header phần trong body.

Vì vậy, nếu theo dõi **tổng byte của request**, không nên đơn giản coi `file.size` bằng toàn bộ `event.total`. Hãy dùng cặp `loaded/total` **cùng một nguồn đo** khi tính tỷ lệ.

### 10.4. Các sự kiện mạng không chứng minh thành công nghiệp vụ

`xhr.upload` báo việc gửi dữ liệu lên mạng; nó không xác nhận máy chủ đã lưu tệp và tạo kết quả. Ngay cả sự kiện `load` trên request chính cần được kết hợp với **HTTP status** và **hợp đồng phản hồi của API** để biết kết quả.

Lỗi mạng, timeout, hủy, phản hồi 4xx/5xx và phản hồi “đã tiếp nhận, còn xử lý” phải được phân biệt với “đã hoàn tất”.

## 11. Mẫu HTML tải tệp: hoạt động khi không có JavaScript

Trước khi thêm thanh tiến độ động, hãy bảo đảm người dùng có thể **nộp tệp bằng HTML thông thường**.

~~~html
<main>
  <h1>Nộp bài thực hành HTML</h1>
  <p>Chọn tệp HTML đã hoàn thành để gửi lên hệ thống.</p>

  <form
    action="/nop-bai"
    method="post"
    enctype="multipart/form-data">

    <label for="tep-bai-tap">Tệp bài tập HTML</label>
    <input
      id="tep-bai-tap"
      name="baiNop"
      type="file"
      accept=".html,text/html"
      required>

    <button type="submit">Nộp bài</button>
  </form>
</main>
~~~

Phân tích:

- `type="file"` cho người dùng chọn tệp, nhưng **không tự tải tệp** khi chỉ chọn xong.
- `name="baiNop"` là tên trường trong yêu cầu gửi.
- `method="post"` và `enctype="multipart/form-data"` phù hợp cho việc tải tệp thông thường.
- `action="/nop-bai"` phải trỏ tới **endpoint thật** của hệ thống. Đây chỉ là đường dẫn minh họa.
- `accept` giúp gợi ý loại tệp, **không phải biện pháp bảo mật**; máy chủ phải kiểm tra nội dung, kích thước và quyền truy cập.
- `required` giúp kiểm tra người dùng đã chọn tệp trong luồng gửi trình duyệt thông thường, nhưng máy chủ vẫn cần xác minh.

Nếu CSS hoặc JavaScript không tải, HTML trên **vẫn có thể gửi POST** qua trình duyệt, miễn là máy chủ đã triển khai endpoint và cấu hình mạng/bảo mật phù hợp. Khi không dùng JavaScript, trình duyệt **không tự cung cấp dữ liệu tiến độ upload cho một `<progress>` do bạn thêm vào**.

### 11.1. Không hiển thị thanh “Đang tải” ngay khi trang vừa mở

Khi chưa có hoạt động đang chạy, không nên khiến người dùng nghĩ hệ thống đang xử lý:

~~~html
<div id="khu-vuc-tien-do" hidden>
  <label for="thanh-tai">Tiến độ tải bài tập</label>
  <progress id="thanh-tai">Đang chuẩn bị</progress>
</div>
~~~

Khi JavaScript bắt đầu xử lý thao tác gửi, ứng dụng mới bỏ `hidden` để hiện vùng đó. Nếu JavaScript không chạy, biểu mẫu HTML vẫn dùng được và vùng tiến độ phụ vẫn bị ẩn.

### 11.2. Không hứa điều gì khi chưa có kết quả

Thông báo “Đã gửi thành công” phải xuất phát từ phản hồi đáng tin cậy của hệ thống, không phải từ việc người dùng vừa chọn tệp hoặc thanh đã chạy tới 100%.

## 12. Ví dụ hoàn chỉnh: tăng cường tải tệp bằng `XMLHttpRequest`

Đây là ví dụ **minh họa tích hợp trên một máy chủ cùng origin**, có thể dùng làm nền tảng thực hành:

- Khi JavaScript **không chạy**, biểu mẫu gửi POST bằng HTML.
- Khi JavaScript **chạy** và form hợp lệ, mã dùng `XMLHttpRequest` theo dõi tiến độ **upload**.
- Khi có `lengthComputable` và `total > 0`, thanh hiển thị tỷ lệ theo byte truyền.
- Khi chưa biết tổng hoặc sau khi truyền xong mà còn chờ máy chủ, thanh chuyển thành **indeterminate**.
- Khi có lỗi, hủy hoặc timeout, giao diện dừng trạng thái đang chạy và cho phép thử lại.
- **Hợp đồng máy chủ minh họa:** endpoint `/nop-bai` chỉ trả **HTTP 200** sau khi đã kiểm tra và lưu thành công; các mã khác được xử lý theo thông báo riêng. Không suy ra cùng ý nghĩa đó cho API của mọi dự án.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Nộp bài HTML với tiến độ tải tệp</title>
    <style>
      body {
        max-width: 46rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      label {
        display: block;
        margin-block: 0.75rem 0.25rem;
      }

      progress {
        display: block;
        width: min(100%, 30rem);
        height: 1.4rem;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Nộp bài tập HTML</h1>
      <p>
        Chọn một tệp HTML. Hệ thống chỉ thông báo hoàn tất
        sau khi máy chủ xác nhận đã lưu bài nộp.
      </p>

      <form
        id="form-nop-bai"
        action="/nop-bai"
        method="post"
        enctype="multipart/form-data">

        <label for="tep-nop">Tệp bài tập</label>
        <input
          id="tep-nop"
          name="baiNop"
          type="file"
          accept=".html,text/html"
          required>

        <p>
          <button id="nut-nop" type="submit">Nộp bài</button>
          <button id="nut-huy" type="button" hidden>
            Hủy tải lên
          </button>
        </p>
      </form>

      <div id="khu-tien-do" hidden>
        <label for="tien-do">Tiến độ gửi tệp lên máy chủ</label>
        <progress id="tien-do" max="100">Đang chuẩn bị</progress>
        <p id="phan-tram">Chưa có tổng dữ liệu.</p>
      </div>

      <p id="trang-thai" role="status">
        Chưa gửi bài. Hãy chọn tệp rồi nhấn Nộp bài.
      </p>
    </main>

    <script>
      const form = document.getElementById("form-nop-bai");
      const inputTep = document.getElementById("tep-nop");
      const nutNop = document.getElementById("nut-nop");
      const nutHuy = document.getElementById("nut-huy");
      const khuTienDo = document.getElementById("khu-tien-do");
      const thanh = document.getElementById("tien-do");
      const phanTram = document.getElementById("phan-tram");
      const trangThai = document.getElementById("trang-thai");

      let yeuCauDangChay = null;
      let mocDaThongBao = -1;

      function hienTrangThai(text) {
        // Dùng cho các giai đoạn quan trọng, không cập nhật mỗi byte.
        trangThai.textContent = text;
      }

      function chuaBietTong(text) {
        thanh.removeAttribute("value");
        phanTram.textContent = text;
      }

      function ketThuc(text) {
        yeuCauDangChay = null;
        nutNop.disabled = false;
        nutHuy.hidden = true;
        khuTienDo.hidden = true;
        hienTrangThai(text);
      }

      form.addEventListener("submit", (event) => {
        // Trình duyệt đã áp dụng constraint validation
        // trước khi sự kiện submit bình thường được phát.
        if (!inputTep.files || inputTep.files.length === 0) {
          return;
        }

        event.preventDefault();

        if (yeuCauDangChay) {
          return;
        }

        const xhr = new XMLHttpRequest();
        yeuCauDangChay = xhr;
        mocDaThongBao = -1;

        khuTienDo.hidden = false;
        nutNop.disabled = true;
        nutHuy.hidden = false;
        chuaBietTong("Đang khởi tạo lần tải lên.");
        hienTrangThai("Bắt đầu gửi tệp lên máy chủ.");

        // Đăng ký listener upload trước open/send để
        // phù hợp hơn với các khác biệt triển khai trình duyệt.
        xhr.upload.addEventListener("progress", (event) => {
          if (event.lengthComputable && event.total > 0) {
            const soByte = Math.min(event.loaded, event.total);
            const phanTramTinh = Math.floor(
              (soByte / event.total) * 100
            );

            thanh.max = event.total;
            thanh.value = soByte;
            phanTram.textContent =
              "Đã chuyển khoảng " + phanTramTinh +
              "% dữ liệu của yêu cầu.";

            // Chỉ gửi thông báo live ở mốc lớn;
            // số liệu trong thanh vẫn được cập nhật từng event.
            const moc = Math.floor(phanTramTinh / 25);
            if (moc > mocDaThongBao && phanTramTinh < 100) {
              mocDaThongBao = moc;
              hienTrangThai(
                "Đang tải lên: khoảng " + phanTramTinh + "%."
              );
            }
          } else {
            chuaBietTong(
              "Đang gửi dữ liệu; chưa xác định tổng byte cần truyền."
            );
          }
        });

        xhr.upload.addEventListener("load", () => {
          // 100% byte upload KHÔNG phải 100% xử lý máy chủ.
          chuaBietTong("Đã chuyển tệp; đang chờ máy chủ xử lý.");
          hienTrangThai(
            "Tệp đã gửi xong qua mạng. Máy chủ đang kiểm tra và lưu."
          );
        });

        xhr.addEventListener("load", () => {
          if (xhr.status === 200) {
            // Giả định endpoint trả 200 CHỈ sau khi đã lưu thành công.
            ketThuc("Máy chủ xác nhận đã lưu bài nộp thành công.");
          } else if (xhr.status === 202) {
            ketThuc(
              "Máy chủ đã tiếp nhận yêu cầu nhưng còn xử lý. " +
              "Cần tra cứu trạng thái từ hệ thống trước khi coi là hoàn tất."
            );
          } else {
            ketThuc(
              "Máy chủ chưa chấp nhận bài nộp (HTTP " +
              xhr.status + "). Kiểm tra yêu cầu rồi thử lại."
            );
          }
        });

        xhr.addEventListener("error", () => {
          ketThuc("Không thể kết nối để nộp bài. Vui lòng thử lại.");
        });

        xhr.addEventListener("timeout", () => {
          ketThuc(
            "Quá thời gian chờ. Kiểm tra trạng thái bài nộp " +
            "trước khi gửi lại để tránh tạo bản trùng."
          );
        });

        xhr.addEventListener("abort", () => {
          ketThuc(
            "Đã hủy yêu cầu trong trình duyệt. " +
            "Nếu máy chủ đã nhận một phần dữ liệu, " +
            "cần kiểm tra trạng thái ở hệ thống."
          );
        });

        xhr.timeout = 120000; // 2 phút, chỉ là cấu hình ví dụ.
        xhr.open("POST", form.action, true);
        // FormData chứa tệp và các trường khác khi có.
        // Không tự đặt Content-Type multipart: trình duyệt
        // cần tạo boundary tương ứng với nội dung.
        xhr.send(new FormData(form));
      });

      nutHuy.addEventListener("click", () => {
        if (yeuCauDangChay) {
          yeuCauDangChay.abort();
        }
      });
    </script>
  </body>
</html>
~~~

### 12.1. Tại sao ví dụ vẫn hoạt động khi JavaScript bị tắt?

HTML đã chứa:

- `<form action="/nop-bai" method="post" enctype="multipart/form-data">`.
- Ô `<input type="file" name="baiNop" required>`.
- Nút `<button type="submit">`.
- Nhãn và lời giải thích nhiệm vụ.

Không cần JavaScript để **tạo biểu mẫu**. Nếu script bị chặn hoặc chưa tải, trình duyệt vẫn có thể gửi POST theo HTML tới máy chủ có endpoint phù hợp. Khu tiến độ ẩn là **tính năng tăng cường**, không phải thành phần bắt buộc để nộp bài.

Nếu người dùng nhấn nút trước khi script kịp tải, có thể xảy ra hành vi gửi HTML mặc định. Đây là ưu điểm của việc bắt đầu từ form thật.

### 12.2. Vì sao không bắt đầu bằng `event.preventDefault()` cho mọi tình huống?

Trong ví dụ, code kiểm tra có tệp được chọn trước khi chặn gửi mặc định. Khi script đã đảm nhiệm luồng gửi qua XHR, việc gọi `preventDefault()` đồng nghĩa ứng dụng **chịu trách nhiệm** hoàn tất request hoặc thông báo thất bại.

Nếu code lỗi sau khi chặn hành vi mặc định, người dùng có thể không được nộp bài. Với ứng dụng thật, cần kiểm thử lỗi JavaScript, lỗi mạng và cơ chế phục hồi. Trong môi trường không hỗ trợ XHR cần xử lý điều kiện tương thích trước khi chiếm quyền gửi.

### 12.3. Vì sao nghe `xhr.upload.progress` chứ không nghe `xhr.progress`?

`xhr.upload` theo dõi **byte upload** từ phía trình duyệt. `xhr.progress` theo dõi **byte download** của phản hồi. Khi cần thanh “Đang tải tệp lên”, sử dụng sự kiện upload.

### 12.4. Vì sao đăng ký listener trước `open()`?

Có những khác biệt triển khai giữa trình duyệt đối với sự kiện upload. Ví dụ đăng ký listener **trước `open()` và trước `send()`**, phù hợp với những hướng dẫn tương thích trong thực tế. Khi gửi dữ liệu **khác origin**, việc thêm listener upload có thể ảnh hưởng tới cơ chế CORS, bao gồm yêu cầu preflight; cần cấu hình máy chủ phù hợp.

### 12.5. Khi `lengthComputable = false` thì sao?

Ví dụ gọi:

~~~js
thanh.removeAttribute("value");
~~~

Đồng thời cập nhật văn bản “Đang gửi dữ liệu; chưa xác định tổng byte cần truyền”. Không dùng một phép chia với `event.total = 0`. Không suy diễn tổng từ kích thước tệp nếu dữ liệu upload có thêm phần multipart hoặc thông tin khác.

### 12.6. Đã tải xong nhưng máy chủ đang xử lý

Listener `xhr.upload.load` chuyển thanh về indeterminate, đồng thời nói rõ “Tệp đã gửi xong qua mạng. Máy chủ đang kiểm tra và lưu.” Nó không gọi hàm thành công ngay tại mốc 100%.

Chỉ khi request chính nhận `HTTP 200` theo **hợp đồng API minh họa** (máy chủ chỉ trả 200 sau khi lưu thành công) ví dụ mới thông báo đã hoàn tất. Một API thực tế có thể dùng định dạng phản hồi khác; cần điều chỉnh logic theo nghiệp vụ.

### 12.7. Nếu nhận lỗi/hủy/timeout

Ví dụ:

- Ngừng hiển thị thanh đang chạy.
- Cho phép nút Nộp bài hoạt động lại.
- Hiển thị trạng thái cuối bằng chữ.
- Với timeout/hủy, **không khẳng định chắc chắn máy chủ chưa nhận được tệp**.

Ở sản phẩm thật, có thể cần mã yêu cầu để kiểm tra trạng thái và tránh bản nộp trùng; đó là nhiệm vụ giữa frontend và backend, không thể xử lý bằng `<progress>` riêng lẻ.

### 12.8. Những giới hạn cố ý của ví dụ

Ví dụ không thay thế hệ thống upload hoàn chỉnh. Một ứng dụng thực tế còn phải cân nhắc:

- Xác thực/ủy quyền người dùng và chống CSRF theo kiến trúc.
- Giới hạn dung lượng tệp, loại tệp được phép và xử lý nội dung không tin cậy.
- Kiểm tra virus hoặc mã độc nếu phù hợp.
- Xử lý thông báo lỗi chi tiết từ phản hồi máy chủ.
- Mã yêu cầu, khôi phục sau lỗi, tránh nộp trùng và trạng thái bản nộp.
- Tương thích môi trường thiếu JavaScript hoặc API upload progress.
- Quyền riêng tư của dữ liệu học viên và chính sách lưu trữ.

Đối với bản triển khai cần chịu lỗi nghiêm túc, hãy thiết kế **hợp đồng API trạng thái** chứ không chỉ một thanh tiến độ.

## 13. Ví dụ không dùng máy chủ: mô phỏng để học đúng hai trạng thái

Nếu bạn đang học HTML bằng một tệp cục bộ và chưa có máy chủ nhận upload, có thể tự thử chuyển đổi giữa **determinate** và **indeterminate**. Đây là một **mô phỏng rõ ràng**, không phải dữ liệu tải tệp thật.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Minh họa trạng thái progress</title>
  </head>
  <body>
    <main>
      <h1>Thử hai kiểu tiến độ</h1>
      <p>
        Đây chỉ là bản mô phỏng học tập; không có tệp nào
        được truyền lên mạng.
      </p>

      <label for="demo-progress">Tiến độ công việc giả định</label>
      <progress id="demo-progress" max="10">
        Đang chờ thông tin tổng
      </progress>

      <p id="demo-status" role="status">
        Chưa xác định tổng khối lượng công việc.
      </p>

      <button type="button" id="btn-unknown">
        Chưa biết tổng
      </button>
      <button type="button" id="btn-zero">
        Đã biết tổng: 0/10
      </button>
      <button type="button" id="btn-half">
        Đã xử lý 5/10
      </button>
      <button type="button" id="btn-done">
        Hoàn thành 10/10
      </button>
    </main>

    <script>
      const p = document.getElementById("demo-progress");
      const status = document.getElementById("demo-status");

      document.getElementById("btn-unknown").addEventListener("click", () => {
        p.removeAttribute("value");
        status.textContent = "Không biết tổng công việc (indeterminate).";
      });

      document.getElementById("btn-zero").addEventListener("click", () => {
        p.max = 10;
        p.value = 0;
        status.textContent = "Đã biết tổng 10, hiện hoàn thành 0/10.";
      });

      document.getElementById("btn-half").addEventListener("click", () => {
        p.max = 10;
        p.value = 5;
        status.textContent = "Đã hoàn thành 5/10 (50%).";
      });

      document.getElementById("btn-done").addEventListener("click", () => {
        p.max = 10;
        p.value = 10;
        status.textContent = "Hoàn thành 10/10 bước trong mô phỏng.";
      });
    </script>
  </body>
</html>
~~~

**Điều cần quan sát:**

1. Khi nhấn “Chưa biết tổng”, `p.position` là `-1`.
2. Khi nhấn “Đã biết tổng: 0/10”, `p.position` là `0`.
3. Khi nhấn “5/10”, `p.position` là `0.5`.
4. Khi nhấn “10/10”, `p.position` là `1`.
5. Không có request mạng nào được thực hiện từ các nút mô phỏng.

Trong giao diện nghiệp vụ thật, **không được dùng các nút giả lập** để thay thế dữ liệu đo được từ hệ thống. Mô phỏng chỉ giúp hiểu cú pháp và trạng thái của phần tử.

## 14. CSS của `<progress>` và tính bền vững khi tài nguyên lỗi

Để đặt chiều rộng và bố cục, CSS có thể đơn giản:

~~~css
progress {
  display: block;
  width: min(100%, 32rem);
  height: 1.25rem;
}

progress:indeterminate {
  /* Có thể tùy biến nhẹ trong những trình duyệt hỗ trợ. */
}
~~~

`:indeterminate` là pseudo-class nhận diện trạng thái chưa biết tổng. Không cần thêm một class “unknown” bằng JavaScript chỉ để phát hiện giá trị `value` vắng mặt, trừ khi ứng dụng có lý do thiết kế riêng.

### 14.1. Đừng phụ thuộc màu hoặc animation

Các trình duyệt có thể tạo hình dạng thanh tiến độ khác nhau. Một số cách tùy biến màu/đổ nền đi qua pseudo-element riêng của engine và không hoàn toàn giống nhau.

Vì vậy:

- Dùng CSS cho khoảng cách và kích thước trước tiên.
- Thử trên trình duyệt mục tiêu nếu cần tùy biến sâu.
- Giữ tên và mô tả trạng thái **bằng HTML**.
- Đừng biến phần trăm thành text CSS `content` duy nhất.
- Tôn trọng tùy chọn giảm chuyển động.

### 14.2. Khi CSS không tải

Một trang có:

~~~html
<label for="tien-do-khong-css">Kiểm tra bài tập</label>
<progress id="tien-do-khong-css">Đang xử lý</progress>
<p>Máy chủ đang xử lý. Chưa biết thời điểm hoàn tất.</p>
~~~

vẫn chứa **ngữ nghĩa** và văn bản trạng thái. CSS không tạo ra ý nghĩa tiến độ; trình duyệt vẫn có thể trình bày một thanh mặc định và người dùng đọc được trạng thái.

### 14.3. Khi JavaScript không tải

Nếu dữ liệu tiến độ được cung cấp bởi máy chủ **ngay trong HTML**, ví dụ bài đã hoàn thành 4/5 bước, thanh vẫn có thể hiển thị đúng:

~~~html
<label for="da-hoan-thanh">Tiến độ bài học</label>
<progress id="da-hoan-thanh" value="4" max="5">4/5</progress>
<p>Đã hoàn thành 4/5 bước học.</p>
~~~

Nhưng nếu cần **tiến độ thời gian thực** từ một request đang diễn ra, trang tĩnh không có JavaScript hoặc không có cơ chế cập nhật từ máy chủ sẽ **không tự tăng** `value`. Lúc này, giữ form HTML thật và cung cấp phản hồi khi điều hướng là phương án bền vững.

## 15. Những lỗi thường gặp và cách sửa

### Lỗi 1 — Đặt `value="0"` khi chưa biết tổng

~~~html
<!-- Sai ý định: biểu diễn 0%, không phải chưa biết tiến độ. -->
<progress value="0" max="100">Đang tải</progress>
~~~

Sửa:

~~~html
<progress>Đang tải, chưa biết tổng</progress>
<p>Đang chuẩn bị tải; chưa thể xác định tiến độ.</p>
~~~

### Lỗi 2 — Để `value=""` khi muốn chuyển về indeterminate

~~~js
// Sai ý định.
thanh.setAttribute("value", "");
~~~

Sửa:

~~~js
thanh.removeAttribute("value");
~~~

### Lỗi 3 — Đặt `max="0"` khi chưa biết tổng

~~~html
<!-- Sai: max phải lớn hơn 0 khi có mặt. -->
<progress max="0">Đang xử lý</progress>
~~~

Sửa: bỏ `value`, và chỉ đặt `max` khi có tổng hợp lệ. Không dùng tổng bằng 0 làm ký hiệu thiếu dữ liệu.

### Lỗi 4 — Ghi `value="70%"`

~~~html
<!-- Sai cú pháp cho value: không phải số thuần. -->
<progress value="70%" max="100">70%</progress>
~~~

Sửa:

~~~html
<progress value="70" max="100">70%</progress>
~~~

### Lỗi 5 — Dùng `<meter>` để chỉ tiến độ upload

~~~html
<!-- Sai ngữ nghĩa: meter biểu diễn giá trị đo trong khoảng. -->
<meter value="0.7" min="0" max="1">70%</meter>
~~~

Nếu đây là **tiến độ của một lần tải lên**, hãy dùng:

~~~html
<progress value="70" max="100">70%</progress>
~~~

### Lỗi 6 — Cứ mỗi giây tăng thêm 5% dù không có dữ liệu

~~~js
// Không dùng cho tiến độ thật khi không có nguồn đo.
const valueMoi = Math.min(thanh.value + 5, 95);
thanh.value = valueMoi;
~~~

Đây chỉ là **hoạt ảnh giả lập phần trăm**, không cho biết công việc đã xong bao nhiêu. Nếu chỉ muốn biểu thị đang xử lý và chưa biết tổng, chuyển sang indeterminate và cập nhật thông báo.

### Lỗi 7 — Gọi “Nộp bài thành công” khi upload lên 100%

~~~js
xhr.upload.addEventListener("progress", (event) => {
  if (event.lengthComputable && event.loaded === event.total) {
    // Sai: mới biết byte truyền lên đã đủ.
    console.log("Nộp bài thành công!");
  }
});
~~~

Sửa: phân biệt “Tệp đã chuyển xong; đang chờ máy chủ” với “Máy chủ xác nhận nộp bài thành công”. Chỉ hiển thị kết quả cuối sau phản hồi đáp ứng hợp đồng API.

### Lỗi 8 — Chia cho `total = 0`

~~~js
// Sai nếu total không biết hoặc bằng 0.
thanh.value = (event.loaded / event.total) * 100;
~~~

Sửa:

~~~js
if (event.lengthComputable && event.total > 0) {
  thanh.max = event.total;
  thanh.value = Math.min(event.loaded, event.total);
} else {
  thanh.removeAttribute("value");
}
~~~

### Lỗi 9 — Chỉ dùng màu thanh, không có lời giải thích

~~~html
<!-- Thiếu tên và trạng thái có thể đọc được. -->
<progress value="60" max="100"></progress>
~~~

Sửa bằng nhãn và đoạn thông báo:

~~~html
<label for="tien-do-sua">Tiến độ tải lên</label>
<progress id="tien-do-sua" value="60" max="100">60%</progress>
<p>Đã chuyển 60% dữ liệu lên máy chủ.</p>
~~~

### Lỗi 10 — Để thanh indeterminate chạy vô hạn sau khi có lỗi

Khi request bị timeout hoặc máy chủ trả lỗi, không nên để giao diện tiếp tục báo “Đang xử lý”. Thay bằng trạng thái thất bại có cách khôi phục: thử lại, mở trang trạng thái, hoặc liên hệ hỗ trợ tùy nghiệp vụ.

### Lỗi 11 — Tạo form chỉ sau khi script tải xong

~~~html
<!-- Nếu script lỗi, người dùng không có form để nộp bài. -->
<div id="form-root"></div>
<script src="/assets/upload-app.js"></script>
~~~

Với chức năng quan trọng, ưu tiên đặt `<form action method enctype>` cùng nhãn, input và nút submit **ngay trong HTML**, rồi tăng cường tiến độ bằng JavaScript.

### Lỗi 12 — Dùng `<input type="range">` làm thanh tải

Thanh range là **điều khiển để nhập giá trị** và có thể thay đổi bằng bàn phím/con trỏ. Thanh tải là **thông tin tiến độ**, không cho người dùng kéo để “làm xong nhanh hơn”. Dùng `<progress>`.

## 16. Bài tập thực hành

### Bài A — Chọn trạng thái đúng

Với từng trường hợp dưới đây, chọn **determinate**, **indeterminate** hay **không nên hiện thanh tiến độ**:

1. Chưa chọn tệp và chưa bấm Nộp bài.
2. Đã truyền 2 MB trong tổng 8 MB theo sự kiện mạng.
3. Máy chủ đang chuẩn bị kiểm tra, chưa thông báo tổng bước.
4. Đã xử lý 18/20 bản ghi.
5. Tệp truyền đủ byte nhưng máy chủ còn phân tích HTML.
6. Máy chủ trả lỗi kiểm tra tệp.
7. Hệ thống xác nhận đã lưu thành công.

Giải thích vì sao không dùng cùng một giá trị phần trăm cho cả quá trình upload và quá trình xử lý máy chủ.

### Bài B — Viết HTML xác định được và không xác định được

Hãy viết hai phần:

- “Đã xử lý 7/10 tệp” với `<progress>`, nhãn và văn bản.
- “Đang kiểm tra bản nộp, chưa biết tổng công việc” với `<progress>`, nhãn và văn bản.

Trong phần thứ hai, **không** dùng `value="0"` hay `value=""`.

### Bài C — Tính tỷ lệ và vị trí

Cho:

~~~html
<progress id="p-a" value="6" max="15">6/15</progress>
<progress id="p-b" value="0" max="100">0%</progress>
<progress id="p-c" max="100">Đang chờ</progress>
~~~

Hãy tính hoặc xác định:

1. `p-a.position` và phần trăm.
2. `p-b.position`.
3. `p-c.position`.
4. Vì sao `p-b.value` và `p-c.value` có thể cùng trả `0` nhưng không cùng trạng thái?

### Bài D — Chuyển giữa ba trạng thái bằng DOM

Giả sử:

~~~html
<progress id="p-d" max="100">Đang chờ</progress>
~~~

Hãy viết JavaScript để:

1. Chuyển sang 25%.
2. Chuyển sang 100%.
3. Chuyển về trạng thái chưa biết tổng.
4. Kiểm tra chính xác trạng thái indeterminate bằng API.

Không được dùng `p.value = 0` thay cho việc loại bỏ `value`.

### Bài E — Phân tích `ProgressEvent`

Giả sử trình duyệt phát ba sự kiện upload, mỗi sự kiện độc lập:

| Sự kiện | `lengthComputable` | `loaded` | `total` |
| --- | --- | ---: | ---: |
| A | `true` | 500 | 2000 |
| B | `true` | 1800 | 2000 |
| C | `false` | 500 | 0 |

1. Với A, biểu diễn `value`/`max` thế nào và tỷ lệ bao nhiêu?
2. Với B, tỷ lệ bao nhiêu?
3. Với C, vì sao phải dùng indeterminate?
4. Ba sự kiện có chứng minh máy chủ đã lưu tệp thành công chưa?

### Bài F — Tìm lỗi ngữ nghĩa

Một trang hiển thị:

~~~html
<meter value="0.8" min="0" max="1">80%</meter>
<span style="color: green">Tải thành công!</span>
~~~

Trong khi thực tế chỉ biết đã chuyển 80% dữ liệu upload. Hãy sửa HTML và nội dung thông báo để:

- Dùng phần tử ngữ nghĩa đúng.
- Có tên truy cập.
- Không tuyên bố thành công quá sớm.
- Không dựa vào màu để truyền trạng thái.

### Bài G — Thiết kế trường hợp tải xong nhưng xử lý chưa xong

Hệ thống nhận sự kiện `upload progress` có `loaded = total`, sau đó máy chủ tiếp tục chạy kiểm thử bài HTML trong thời gian chưa xác định.

Hãy viết **các trạng thái giao diện theo thứ tự**:

1. Khi đang truyền 40%.
2. Khi truyền đủ byte.
3. Khi đang chờ kết quả kiểm thử.
4. Khi máy chủ phản hồi đã lưu thành công.
5. Khi máy chủ phản hồi từ chối tệp.

Chỉ rõ khi nào có `value` và khi nào phải bỏ `value`.

### Bài H — Progressive enhancement

Một trang chỉ hiện nút “Nộp bài” sau khi JavaScript tải:

~~~html
<div id="upload-root"></div>
<script src="/assets/upload.js"></script>
~~~

Hãy đề xuất HTML mới để:

- Có `<form>`, `type="file"`, `name`, `required`, `method="post"` và `enctype="multipart/form-data"` từ đầu.
- Có nút gửi thật ngay cả khi script không tải.
- Thanh tiến độ tăng cường được ẩn khi chưa hoạt động.
- Khi mạng lỗi, người dùng nhận thông báo và cách thử lại.
- Máy chủ vẫn xác minh loại tệp, kích thước và quyền truy cập.

### Bài I — Kiểm thử bằng DevTools

Viết **ít nhất sáu test case** để phân biệt:

- Upload có tổng biết được và có `progress` events.
- Upload có `lengthComputable=false`.
- Upload đạt 100% nhưng phản hồi máy chủ chưa về.
- Máy chủ trả 200 theo hợp đồng API đã lưu thành công.
- Máy chủ trả 202 còn xử lý.
- Máy chủ trả 413 tệp quá lớn.
- Mạng timeout hoặc người dùng hủy.
- JavaScript bị tắt.

Mỗi test case cần có **thông tin quan sát được** và **thông báo UI dự kiến**, không kết luận dựa duy nhất vào màu thanh.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự thực hành</summary>

**Bài A:** (1) Chưa chạy nên thường **ẩn thanh**. (2) Determinate với `2/8 = 25%`. (3) Indeterminate. (4) Determinate `18/20 = 90%`. (5) Indeterminate cho giai đoạn xử lý máy chủ. (6) Hiển thị **lỗi**, dừng/ẩn thanh đang chạy. (7) Thông báo thành công được xác nhận; có thể ẩn thanh. Tổng byte upload không đại diện tổng thời gian hay toàn bộ công việc phía máy chủ.

**Bài B — Ví dụ:**

~~~html
<label for="bai-b-xac-dinh">Xử lý tệp</label>
<progress id="bai-b-xac-dinh" value="7" max="10">7/10</progress>
<p>Đã xử lý 7/10 tệp.</p>

<label for="bai-b-chua-biet">Kiểm tra bản nộp</label>
<progress id="bai-b-chua-biet">Đang kiểm tra</progress>
<p>Đang kiểm tra bản nộp; chưa biết tổng thời gian xử lý.</p>
~~~

**Bài C:** `p-a.position = 6/15 = 0.4` (40%). `p-b.position = 0`. `p-c.position = -1`. Getter `value` của trạng thái indeterminate trả 0, nên đọc `value === 0` không phân biệt được “0%” với “không biết tổng”.

**Bài D — Một cách làm:**

~~~js
const p = document.getElementById("p-d");

p.max = 100;
p.value = 25;  // Determinate 25%.
p.value = 100; // Determinate 100%.
p.removeAttribute("value"); // Indeterminate.

console.log(p.position === -1); // true.
console.log(!p.hasAttribute("value")); // true.
~~~

**Bài E:** A: `value = 500`, `max = 2000`, **25%**. B: `1800/2000 = 90%`. C: `lengthComputable=false`, tổng không dùng để chia; bỏ `value`. Không sự kiện nào tự chứng minh máy chủ đã lưu hoặc chấp nhận tệp.

**Bài F — Một cách sửa:**

~~~html
<label for="bai-f-progress">Tiến độ tải lên</label>
<progress id="bai-f-progress" value="80" max="100">80%</progress>
<p>Đã chuyển 80% dữ liệu. Máy chủ chưa xác nhận kết quả.</p>
~~~

**Bài G:** 40% upload → determinate (dữ liệu từ event). Đủ byte → thông báo “Truyền dữ liệu xong, đang chờ máy chủ”, chuyển indeterminate khi không có thông tin tổng xử lý. Chờ kiểm thử → tiếp tục indeterminate kèm trạng thái bằng chữ. Máy chủ xác nhận lưu thành công → dừng thanh/hiển thị “Hoàn tất”. Máy chủ từ chối → dừng thanh và hiển thị lỗi có cách sửa.

**Bài H — Phần HTML nền tảng:**

~~~html
<form action="/nop-bai" method="post" enctype="multipart/form-data">
  <label for="tep-bai-h">Tệp bài tập</label>
  <input
    id="tep-bai-h"
    name="baiNop"
    type="file"
    accept=".html,text/html"
    required>
  <button type="submit">Nộp bài</button>
</form>

<div id="khu-h" hidden>
  <label for="tien-do-h">Tải bài lên máy chủ</label>
  <progress id="tien-do-h">Đang xử lý</progress>
</div>

<p id="trang-thai-h" role="status"></p>
~~~

JavaScript là lớp tăng cường theo dõi tiến độ, không phải nguồn duy nhất cung cấp form. Server phải kiểm tra tệp độc lập.

**Bài I — Gợi ý:** Dùng các ca PRG-01 đến PRG-12 trong ma trận kiểm thử ở mục 17, lựa chọn ít nhất sáu ca tương ứng. Kiểm tra cả trạng thái thanh, `value` có/vắng, văn bản kết quả, Network response và khả năng tiếp tục khi lỗi.

</details>

## 17. Ma trận kiểm thử thực tế

| Mã | Điều kiện/thao tác | `<progress>` mong đợi | Phản hồi người dùng cần thấy |
| --- | --- | --- | --- |
| PRG-01 | Trang vừa mở, chưa chọn tệp | Thường ẩn | “Chưa nộp bài.” |
| PRG-02 | Bắt đầu upload, chưa biết tổng | Indeterminate | “Đang chuẩn bị tải lên.” |
| PRG-03 | `loaded=4`, `total=10`, `lengthComputable=true` | `value=4 max=10` | “Đã truyền khoảng 40% dữ liệu.” |
| PRG-04 | `lengthComputable=false` | Không có `value` | “Đang truyền dữ liệu; chưa xác định tổng.” |
| PRG-05 | `total=0` | Không chia cho 0; indeterminate | “Chưa có số liệu tổng hợp lệ.” |
| PRG-06 | Upload đạt 100%, máy chủ chưa phản hồi | Indeterminate cho xử lý tiếp | “Tệp đã chuyển; đang chờ máy chủ.” |
| PRG-07 | Backend trả 200 **theo hợp đồng đã lưu thành công** | Dừng/ẩn thanh | “Máy chủ xác nhận lưu thành công.” |
| PRG-08 | Backend trả 202, công việc còn tiếp tục | Không tuyên bố 100% tổng nghiệp vụ | “Đã tiếp nhận, còn xử lý; cần theo dõi trạng thái.” |
| PRG-09 | Backend trả 413 (quá lớn) | Dừng/ẩn thanh | “Tệp quá lớn; chọn tệp phù hợp rồi thử lại.” |
| PRG-10 | Mất kết nối hoặc timeout | Dừng/ẩn thanh | “Chưa xác định kết quả; kiểm tra trạng thái rồi thử lại.” |
| PRG-11 | Người dùng hủy | Dừng/ẩn thanh | “Đã hủy trên trình duyệt; kiểm tra xem máy chủ có tiếp nhận phần nào không.” |
| PRG-12 | Tắt JavaScript | Không có thanh theo dõi thời gian thực nếu không có cập nhật khác | Form HTML vẫn gửi POST khi endpoint hoạt động. |
| PRG-13 | Tắt CSS | Vẫn có phần tử và ngữ nghĩa HTML | Nhãn/trạng thái dạng chữ còn đọc được. |
| PRG-14 | Đọc bằng trình đọc màn hình | Thanh có tên truy cập | Không phát thông báo live dồn dập; thông báo lỗi/thành công rõ. |
| PRG-15 | `value=0 max=100` | Determinate, `position=0` | “Đã biết tổng nhưng chưa hoàn thành phần nào.” |
| PRG-16 | Không có `value` | Indeterminate, `position=-1` | “Chưa xác định tổng/tiến độ.” |

### 17.1. Cách dùng DevTools khi kiểm tra

1. Mở Network và thử upload lên endpoint **phát triển**, không dùng dữ liệu nhạy cảm thật.
2. Quan sát request POST và payload multipart (khi công cụ hỗ trợ).
3. Kiểm tra sự kiện từ `xhr.upload` qua Console hoặc log phát triển.
4. So sánh `event.lengthComputable`, `loaded` và `total` với `progress.value/max`.
5. Sau khi upload đạt 100%, xem request đã có **phản hồi máy chủ** hay chưa.
6. Thử phản hồi 200, 202, 413, lỗi 5xx và lỗi mạng với môi trường kiểm thử.
7. Đối chiếu thông báo trạng thái trong DOM, không chỉ màu/thanh.
8. Tắt JavaScript, tải lại và thử submit form thuần HTML.
9. Tắt CSS rồi kiểm tra nhãn, văn bản và thứ tự bàn phím.
10. Với trình đọc màn hình, quan sát tên truy cập và tần suất thông báo trạng thái.

**Giới hạn:** tốc độ upload trên DevTools, thiết bị thật và mạng thật có thể khác nhau; một tệp rất nhỏ có thể gửi xong quá nhanh khiến bạn không thấy nhiều sự kiện `progress`. Không tạo “tiến độ giả” chỉ để làm test có nhiều bước; có thể dùng tệp thử lớn ở môi trường an toàn hoặc mô phỏng rõ là giả lập.

## 18. Câu hỏi tự kiểm tra

1. `<progress>` được dùng cho hoạt động nào, và khác `<meter>` ở điểm gì?
2. Thuộc tính nào mô tả tổng công việc, giá trị mặc định của nó là bao nhiêu?
3. Vì sao `<progress>` không có thuộc tính `min`?
4. `value="0"` khác việc **không có `value`** ra sao?
5. Làm cách nào chuyển thanh từ determinate sang indeterminate bằng JavaScript?
6. `progress.value` có đủ để xác định trạng thái chưa biết tổng không?
7. `progress.position` trả giá trị nào khi indeterminate?
8. `value="40" max="100"` tương đương bao nhiêu phần trăm?
9. Vì sao không nên gắn ký hiệu `%` vào giá trị `value`?
10. `lengthComputable` của `ProgressEvent` có ý nghĩa gì?
11. Khi `total = 0` hoặc chưa biết tổng, tại sao không tính phần trăm?
12. Vì sao `file.size` không nhất thiết bằng tổng byte một yêu cầu multipart?
13. Sự kiện `progress` trên `xhr` khác sự kiện trên `xhr.upload` thế nào?
14. Vì sao upload đạt 100% không chứng minh máy chủ đã xử lý xong?
15. Khi máy chủ đang kiểm tra tệp và không cung cấp số liệu tiến độ, nên hiển thị gì?
16. Thanh tiến độ có cần nhãn và văn bản trạng thái riêng không?
17. Vì sao không cập nhật vùng `role="status"` theo từng byte?
18. Nếu JavaScript bị tắt, cần những thành phần HTML nào để biểu mẫu tải tệp vẫn hoạt động?
19. Một phản hồi HTTP 202 có nhất thiết mang nghĩa “công việc đã xong” không?
20. Khi lỗi mạng xảy ra, giao diện có thể chắc chắn máy chủ chưa nhận tệp không?

## 19. Ghi nhớ và checklist

**Quy tắc ngắn nhất:** Có `value` và `max` hợp lệ thì bạn có thể biểu diễn tiến độ **đo được**. Khi **không biết tổng**, **bỏ thuộc tính `value`** để biểu diễn indeterminate; không dùng `0`, chuỗi rỗng hoặc phần trăm tự tăng để giả lập dữ liệu thật.

Checklist trước khi triển khai:

- Thanh `<progress>` có đang mô tả **một công việc diễn ra**, không phải chỉ số đo trạng thái tĩnh không?
- Khi biết tổng, `value` và `max` có cùng đơn vị và phạm vi hợp lệ không?
- Có nhớ `max` phải > 0, mặc định là 1 và không có `min` cho `<progress>` không?
- Khi chưa biết tổng, đã **bỏ hẳn `value`** chưa?
- Đã phân biệt rõ 0%, 100%, chờ xử lý, thành công, lỗi và hủy chưa?
- Phần trăm có dựa trên nguồn dữ liệu thật và không nhầm tiến độ upload với tiến độ máy chủ không?
- Khi `lengthComputable=false` hoặc `total=0`, có tránh chia sai để tạo phần trăm không?
- Nhãn và thông báo trạng thái có hiện bằng **văn bản HTML**, không chỉ màu/hoạt ảnh không?
- Có giới hạn tần suất thông báo live để không gây nhiễu cho công nghệ hỗ trợ không?
- Khi CSS hoặc JavaScript lỗi, form tải tệp cơ bản vẫn có nhãn, input, nút gửi, `action`, `method` và `enctype` phù hợp không?
- Khi request lỗi, thanh có dừng và người dùng có cách kiểm tra trạng thái/thử lại không?
- Máy chủ có xác minh tệp, giới hạn dung lượng, quyền truy cập và trả phản hồi đúng nghiệp vụ không?
- Đã thử tình huống upload 100% nhưng server phản hồi lỗi hoặc chưa xử lý xong chưa?
- Có tránh dùng `<meter>`/`<input type="range">` cho tiến độ công việc không?
- Đã kiểm tra bằng DevTools, bàn phím và công nghệ hỗ trợ thay vì chỉ nhìn vào giao diện có màu không?

**Kết luận:** `<progress>` truyền đạt trạng thái tiến tới hoàn thành, còn **dữ liệu đo được mới quyết định có thể đưa ra phần trăm hay không**. Một trang HTML đáng tin cậy cần nói rõ “đang làm nhưng chưa biết tổng”, “đã chuyển dữ liệu” và “máy chủ đã xác nhận hoàn tất” là những trạng thái **khác nhau**.

### Tài liệu tham khảo

- [HTML Living Standard — The progress element](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element)
- [MDN — `<progress>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/progress)
- [MDN — `<meter>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meter)
- [MDN — CSS `:indeterminate`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:indeterminate)
- [MDN — ProgressEvent](https://developer.mozilla.org/en-US/docs/Web/API/ProgressEvent)
- [MDN — XMLHttpRequest.upload](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload)
- [MDN — Using XMLHttpRequest](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_XMLHttpRequest)
- [MDN — HTML `<input type="file">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [WAI-ARIA APG — Meter Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/meter/)
