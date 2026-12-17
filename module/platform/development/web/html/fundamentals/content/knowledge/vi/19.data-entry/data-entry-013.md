# Phân tích ngoại lệ nhập lại dữ liệu khi việc nhập lại là thiết yếu, nhằm bảo mật hoặc dữ liệu cũ không còn hợp lệ

Trong một quy trình đặt lịch, người dùng đã nhập họ tên và email ở bước đầu. Đến bước xác nhận, website lại yêu cầu gõ cả hai thông tin từ đầu. Nếu không có lý do thực sự, điều này khiến người dùng tốn công, dễ nhập sai và phải nhớ dữ liệu vừa cung cấp. Đặc biệt, việc lặp lại có thể trở thành rào cản đối với người gặp khó khăn về trí nhớ, khả năng tập trung, thao tác bàn phím hoặc nhập liệu trên thiết bị di động.

Tuy vậy, **không phải mọi lần yêu cầu nhập lại đều sai**. Đôi khi mục tiêu của chính nhiệm vụ là kiểm tra khả năng tái tạo một thông tin; một hành động có mức rủi ro cao cần xác minh lại danh tính; hoặc dữ liệu đã nhập trước đó đã hết hạn, không thể tiếp tục sử dụng. Bài học này phân tích ba ngoại lệ đó và cách áp dụng **có giới hạn, có bằng chứng, có đường đi dễ tiếp cận**.

Bài thuộc chương **Thiết kế dữ liệu nhập** trong học phần **WEB_HTML**. Chúng ta tập trung vào HTML ngữ nghĩa, nhãn và hướng dẫn biểu mẫu, cách giữ hoặc cho chọn lại dữ liệu đã có, cùng những hành vi cần thiết ở phía máy chủ. Mục tiêu chung là tạo tài liệu và biểu mẫu vẫn dùng được khi mạng chậm, JavaScript lỗi hoặc phiên làm việc gặp sự cố.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích khái niệm **nhập lại dữ liệu dư thừa** (*redundant entry*) trong một quy trình nhiều bước.
2. Nêu nguyên tắc của **WCAG 2.2, tiêu chí 3.3.7 Redundant Entry (mức A)**: thông tin đã được người dùng nhập hoặc được cung cấp cho họ trước đó, khi cần dùng lại trong cùng quy trình, nên được **điền sẵn** hoặc **cho chọn**.
3. Phân biệt ba ngoại lệ: nhập lại là **thiết yếu**, nhập lại **cần thiết cho bảo mật**, hoặc **thông tin cũ không còn hợp lệ**.
4. Trình bày lý do tại sao mỗi ngoại lệ không phải là giấy phép yêu cầu người dùng nhập lại toàn bộ biểu mẫu.
5. Thiết kế ví dụ HTML có `label`, `input`, `select`, `button` và thông báo dễ hiểu; phân biệt trách nhiệm của HTML với máy chủ.
6. Kiểm tra trường hợp đi tiếp, quay lại, hết phiên, dữ liệu cũ hết hạn, thao tác bằng bàn phím và tải tài nguyên lỗi.
7. Phân tích một tình huống cụ thể để chọn **tái sử dụng dữ liệu, cho chọn dữ liệu hoặc yêu cầu nhập lại có giải thích**.

## 2. Nhập lại dư thừa là gì?

Giả sử quy trình đăng ký sự kiện có ba bước:

```text
Bước 1 — Thông tin liên hệ
  Họ tên: Nguyễn Minh An
  Email: an@example.org

Bước 2 — Chọn buổi học
  Ca sáng hoặc ca chiều

Bước 3 — Xác nhận
  Họ tên: [phải gõ lại từ đầu]
  Email:  [phải gõ lại từ đầu]
  Nút "Hoàn tất"
```

Nếu bước 3 chỉ cần **xem lại đúng hai giá trị của bước 1**, việc bắt nhập lại không cung cấp thêm chức năng. Người dùng có thể được xem bản tóm tắt và sửa khi muốn:

```text
Bước 3 — Kiểm tra đăng ký
  Họ tên: Nguyễn Minh An      [Sửa]
  Email:  an@example.org      [Sửa]
  Buổi học: Ca sáng           [Sửa]

  [Xác nhận đăng ký]
```

Khi đó dữ liệu được tái sử dụng; người dùng không cần nhớ và gõ lại hai chuỗi. Nếu một trường thay đổi thì chỉ cần chỉnh trường ấy.

### 2.1. Cùng quy trình có nghĩa là gì?

Trong ngữ cảnh này, **một quy trình** là chuỗi thao tác hướng tới **một mục tiêu của người dùng**, chẳng hạn:

- Đăng ký một khóa học qua ba bước.
- Đặt vé, cung cấp thông tin liên hệ và xác nhận thanh toán.
- Khai báo địa chỉ giao hàng, chọn hình thức nhận và kiểm tra đơn.
- Nộp một biểu mẫu nhiều trang cho cùng một giao dịch.

Không nên đồng nhất “cùng quy trình” với “mọi thông tin từng xuất hiện trong lịch sử sử dụng website”. Một người quay lại website nhiều tháng sau để tạo yêu cầu hoàn toàn mới là trường hợp khác. Tuy nhiên, nếu sản phẩm có dữ liệu được lưu hợp lệ và người dùng được phép chọn lại, việc tái sử dụng có thể vẫn có lợi ngay cả ngoài phạm vi tối thiểu của tiêu chí.

### 2.2. Người dùng đã cung cấp dữ liệu không chỉ bằng cách gõ

Thông tin có thể đã được cung cấp hoặc chọn trước đó bằng nhiều cách:

- Gõ họ tên vào `input type="text"`.
- Chọn địa chỉ từ một danh sách.
- Chọn khu vực, ngày hoặc loại dịch vụ trong `select`.
- Chọn một gói dịch vụ bằng radio.
- Đọc một mã hoặc số tham chiếu do hệ thống cung cấp ở bước trước.

Nếu hệ thống **đã có giá trị** cần dùng cho bước tiếp theo, hãy cân nhắc điền sẵn, cho chọn hoặc trình bày để xác nhận, thay vì buộc người dùng nhớ rồi nhập lại.

### 2.3. “Không nhập lại” không có nghĩa “không được sửa”

Người dùng vẫn cần khả năng phát hiện và sửa lỗi. Tối ưu là **giữ dữ liệu cũ và cung cấp cách sửa**, không phải khóa cứng giá trị sai.

Ví dụ, họ đã chọn địa chỉ A nhưng muốn giao tới địa chỉ B. Giao diện nên hiển thị địa chỉ A cùng tùy chọn “Chọn địa chỉ khác”, chứ không bắt gõ lại A rồi mới được đổi sang B.

## 3. Nguyên tắc WCAG 2.2 SC 3.3.7

Tiêu chí **3.3.7 Redundant Entry** của WCAG 2.2, mức **A**, hướng đến việc giảm yêu cầu nhập lại thông tin đã được người dùng nhập hoặc được cung cấp cho họ trong cùng quy trình.

Khi thông tin cần xuất hiện lại, hai cách đáp ứng thông thường là:

1. **Tự động điền sẵn** (*auto-populated*): giá trị trước đó xuất hiện ở vị trí mới hoặc được hệ thống sử dụng để tiếp tục.
2. **Cho người dùng chọn thông tin đã có** (*available for the user to select*): ví dụ danh sách địa chỉ đã cung cấp, lựa chọn “Sử dụng thông tin liên hệ ở bước 1”.

Ngoại lệ có thể xét khi:

- **Việc nhập lại là thiết yếu** đối với chức năng hoặc thông tin cần đạt.
- **Việc nhập lại cần thiết để bảo đảm bảo mật** của nội dung hoặc hành động.
- **Thông tin đã nhập trước đó không còn hợp lệ**.

Các ngoại lệ phải được hiểu **đúng phạm vi**. Không thể viện lý do “cho chắc”, “để người dùng nhớ”, “nhóm kỹ thuật chưa có cơ chế lưu trạng thái” hoặc “muốn kiểm tra lại mọi thứ” rồi tự động coi là thiết yếu hay bảo mật.

### 3.1. Ba ngoại lệ không đồng nghĩa ba lý do làm khó người dùng

| Ngoại lệ | Câu hỏi cần trả lời | Ví dụ có thể phù hợp | Ví dụ không đủ lý do |
| --- | --- | --- | --- |
| Thiết yếu | Không nhập lại thì chức năng cốt lõi có bị thay đổi hoặc không thể đạt mục tiêu không? | Bài thực hành đánh giá khả năng gõ lại một chuỗi | Trang thanh toán bắt gõ lại tên để “chắc chắn” |
| Bảo mật | Có mối đe dọa thực tế khiến tái sử dụng giá trị cũ không đáp ứng được yêu cầu bảo vệ không? | Xác thực lại trước thao tác nhạy cảm dựa trên chính sách rủi ro | Bắt gõ lại địa chỉ giao hàng và gọi đó là “bảo mật” |
| Dữ liệu không còn hợp lệ | Giá trị cũ đã hết hạn, bị thu hồi hoặc không còn thỏa điều kiện thực tế? | Mã xác minh đã hết hạn phải lấy mã mới | Bắt nhập lại mọi trường chỉ vì đổi bước |

Cả ba trường hợp đều cần giải thích ngắn gọn và **giữ lại những dữ liệu khác vẫn còn đúng**.

### 3.2. Đừng xem ngoại lệ là mục tiêu thiết kế

Thứ tự nên là:

1. **Có cách tái sử dụng dữ liệu không?**
2. Nếu không, **có cách cho chọn dữ liệu đã có không?**
3. Nếu vẫn phải nhập lại, **ngoại lệ nào thực sự áp dụng và tại sao?**
4. **Có thể giảm số trường, số lần hoặc độ khó của việc nhập lại không?**
5. **Làm sao người dùng hiểu lý do và phục hồi khi nhập sai?**

Một quy trình dùng được tốt thường không cần dựa đến ngoại lệ.

## 4. Ngoại lệ thứ nhất: nhập lại là thiết yếu

**Thiết yếu** không có nghĩa “đội sản phẩm muốn như vậy”, “quy trình cũ thiết kế như vậy” hoặc “trông có vẻ quan trọng”. Ý ở đây là nếu bỏ yêu cầu nhập lại, **bản chất của chức năng hoặc thông tin cần đạt sẽ thay đổi căn bản**, và không có một cách đáp ứng mục tiêu tương đương phù hợp hơn.

### 4.1. Ví dụ hợp lý: bài thực hành gõ lại

Một bài học kiểm tra khả năng gõ chính xác có thể yêu cầu:

1. Người học xem chuỗi mẫu.
2. Chuỗi mẫu được ẩn theo yêu cầu của bài kiểm tra.
3. Người học tự gõ lại để đánh giá khả năng ghi nhớ hoặc nhập chính xác.

```html
<section aria-labelledby="typing-test-title">
  <h2 id="typing-test-title">Thực hành gõ lại chuỗi</h2>

  <p>
    Trong bài thực hành này, mục tiêu là tự tái tạo
    chuỗi đã học, không phải xác nhận thông tin cá nhân.
  </p>

  <form action="/bai-tap/cham-diem" method="post">
    <label for="typed-answer">Chuỗi bạn ghi nhớ</label>
    <input
      id="typed-answer"
      name="typed_answer"
      type="text"
      required
      aria-describedby="typing-instruction">

    <p id="typing-instruction">
      Nhập lại chuỗi theo yêu cầu của bài kiểm tra.
      Nếu cần trợ giúp, hãy xem hướng dẫn bài học.
    </p>

    <button type="submit">Chấm bài</button>
  </form>
</section>
```

Trong trường hợp này, **việc tự nhập lại là chính nhiệm vụ học tập**. Nếu hệ thống tự động điền đáp án, mục tiêu đánh giá khả năng nhập lại sẽ mất đi. Tuy nhiên, bài học cần phân biệt rõ đây là **bài luyện tập**, không phải thủ tục bắt buộc nhập lại thông tin giao dịch.

### 4.2. Ví dụ gây tranh cãi: “gõ lại email để xác nhận”

Một form đăng ký yêu cầu:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email" required>

<label for="confirm-email">Nhập lại email</label>
<input id="confirm-email" name="confirm_email" type="email" required>
```

Nếu mục đích chỉ là giảm lỗi gõ email, không thể mặc định coi việc nhập lại là **thiết yếu**. Có nhiều phương án ít gây cản trở hơn:

- Cho người dùng nhìn và chỉnh địa chỉ đã nhập ở màn hình xác nhận.
- Hiển thị địa chỉ đầy đủ, không che bằng dấu chấm.
- Khi cần kiểm tra quyền kiểm soát hộp thư, gửi liên kết hoặc mã xác minh phù hợp.
- Cho sửa trường email trước khi hoàn tất.

Việc gõ hai địa chỉ giống nhau **không xác minh địa chỉ đó thuộc về người dùng**; họ cũng có thể gõ sai giống nhau hai lần.

### 4.3. Những dấu hiệu một yêu cầu chưa thật sự thiết yếu

Hãy nghi ngờ khi lý do được nêu là:

- “Chúng tôi luôn làm thế.”
- “Người dùng nên nhập lại cho nhớ.”
- “Trang kế tiếp không truy cập được dữ liệu của trang trước.”
- “Chỉ mất vài giây thôi.”
- “Muốn họ chắc chắn đã đọc.”

Đó có thể là vấn đề quy trình, cách truyền trạng thái hoặc UX, **không phải ngoại lệ về bản chất nhiệm vụ**.

## 5. Ngoại lệ thứ hai: nhập lại cần thiết nhằm bảo mật

Một số hành động cần **xác minh lại danh tính hoặc quyền thực hiện** ở thời điểm có rủi ro cao. Ví dụ, người dùng đã đăng nhập nhưng đang chuẩn bị thay đổi phương thức xác thực, đặt lại tùy chọn bảo vệ tài khoản hoặc xác nhận một giao dịch nhạy cảm.

Trong trường hợp đó, yêu cầu cung cấp lại **một thông tin xác thực phù hợp** có thể có lý do bảo mật. Nhưng “bảo mật” phải gắn với mối đe dọa cụ thể, không phải nhãn dán cho mọi sự bất tiện.

### 5.1. Tình huống: xác thực lại trước thay đổi nhạy cảm

Ví dụ form yêu cầu nhập mật khẩu hiện tại:

```html
<section aria-labelledby="reauth-title">
  <h2 id="reauth-title">Xác minh trước khi thay đổi bảo mật</h2>

  <p id="reauth-explanation">
    Để bảo vệ tài khoản khi thay đổi phương thức xác minh,
    vui lòng xác thực lại. Chúng tôi không yêu cầu nhập lại
    họ tên hoặc địa chỉ liên hệ đã cung cấp.
  </p>

  <form action="/tai-khoan/xac-nhan-bao-mat" method="post">
    <label for="current-password">Mật khẩu hiện tại</label>
    <input
      id="current-password"
      name="current_password"
      type="password"
      autocomplete="current-password"
      required
      aria-describedby="reauth-explanation">

    <button type="submit">Xác minh và tiếp tục</button>
  </form>
</section>
```

Đây là **ví dụ về giao diện**, không phải toàn bộ cơ chế bảo mật. Máy chủ vẫn phải xác thực mật khẩu, kiểm tra quyền, chống thử sai quá mức, quản lý phiên, bảo vệ yêu cầu và dùng HTTPS. Không nên hiển thị lại mật khẩu từ phiên cũ vào trường `value` hoặc đưa bí mật lên URL.

Ngoài ra, ứng dụng có thể cung cấp phương thức xác thực lại phù hợp khác, chẳng hạn khóa bảo mật hoặc phương thức đăng nhập không dùng mật khẩu. **Yêu cầu bảo mật không tự hợp thức hóa một bài kiểm tra trí nhớ khó tiếp cận**; khi thiết kế xác thực cần xét thêm các tiêu chí tiếp cận liên quan đến xác thực.

### 5.2. Khi nào lý do bảo mật không thuyết phục?

Không có lý do rõ ràng để bắt người dùng gõ lại:

- Họ tên trước khi xem tóm tắt đơn hàng.
- Email vừa nhập chỉ để chuyển sang bước chọn gói.
- Địa chỉ giao hàng trong mỗi màn hình của cùng giao dịch.
- Tên công ty trước khi gửi yêu cầu hỗ trợ.

**Dữ liệu cá nhân không đồng nghĩa dữ liệu phải được nhập lại để bảo mật.** Điều cần bảo vệ có thể là quyền truy cập và lưu trữ, không phải số lần người dùng gõ cùng một chuỗi.

### 5.3. Một câu hỏi bảo mật đúng phải chỉ rõ điều được bảo vệ

Trước khi cho phép ngoại lệ bảo mật, nhóm thiết kế nên mô tả:

1. **Tài sản nào cần bảo vệ?** Ví dụ quyền đổi email đăng nhập.
2. **Mối đe dọa nào được giảm?** Ví dụ người khác sử dụng phiên đã mở nhưng không có thông tin xác thực hiện tại.
3. **Thông tin nào cần nhập lại?** Chỉ thông tin có liên quan trực tiếp.
4. **Tại sao dữ liệu phiên hiện có không đủ?** Một yêu cầu tái xác thực phải có căn cứ.
5. **Có cách ít gánh nặng hơn mà vẫn an toàn không?** Ví dụ xác nhận qua thiết bị đã đăng ký.
6. **Khi thất bại, người dùng làm gì tiếp?** Thông báo, thử lại có giới hạn, phục hồi tài khoản phù hợp.

Đây không phải bài kiểm toán bảo mật đầy đủ, nhưng buộc lý do ngoại lệ trở nên **cụ thể và có thể đánh giá**.

## 6. Ngoại lệ thứ ba: dữ liệu cũ không còn hợp lệ

Thông tin trước đó có thể không còn sử dụng được vì **hết hạn, bị thu hồi, thay đổi trạng thái hoặc không còn đáp ứng điều kiện nghiệp vụ**.

Ví dụ:

- Mã xác minh một lần đã hết hiệu lực; hệ thống phát mã mới.
- Khung giờ đặt lịch mà người dùng chọn vừa hết chỗ.
- Mã khuyến mại hết hạn trong lúc người dùng hoàn tất thanh toán.
- Một địa chỉ hoặc tùy chọn vận chuyển không còn được hỗ trợ sau khi người dùng thay đổi quốc gia nhận hàng.
- Tài liệu chứng minh đã hết hiệu lực và cần cập nhật thông tin hợp lệ.

**Điểm mấu chốt:** ngoại lệ chỉ áp dụng với **giá trị không còn hợp lệ**, không tự lan sang họ tên, email và các trường khác vẫn đúng.

### 6.1. Mã xác minh hết hạn

Một mã cũ đã hết hạn không thể được hệ thống tự điền như mã còn hiệu lực. Khi phát mã mới, người dùng cần nhập **mã mới**, không phải gõ lại nguyên giá trị không dùng được.

```html
<form action="/xac-minh-ma" method="post">
  <h2>Nhập mã xác minh mới</h2>

  <p id="otp-info">
    Mã trước đã hết hạn. Chúng tôi đã gửi mã mới
    đến phương thức liên hệ đã được xác nhận.
    Không cần nhập lại họ tên hoặc email.
  </p>

  <label for="otp">Mã xác minh mới</label>
  <input
    id="otp"
    name="verification_code"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    required
    aria-describedby="otp-info">

  <button type="submit">Xác minh mã</button>
</form>
```

Mẫu `[0-9]{6}` chỉ đúng nếu hệ thống thực sự phát **mã gồm sáu chữ số ASCII**. Các sản phẩm khác có thể dùng dạng mã hoặc phương thức xác minh khác. Máy chủ phải kiểm tra thời hạn, số lần thử và trạng thái mã, không chỉ dựa vào `pattern`.

**Phân biệt:** việc nhận mã mới là thay **dữ liệu đã vô hiệu**, không phải lý do để làm lại mọi bước của quy trình.

### 6.2. Lịch hẹn không còn chỗ

Giả sử người dùng đã nhập:

```text
Họ tên: An
Email: an@example.org
Khung giờ: 09:00 ngày 20/12
```

Trong lúc họ đến bước xác nhận, khung giờ được chọn đã kín. Màn hình phù hợp sẽ:

1. Thông báo **khung giờ nào** không còn hợp lệ và lý do dễ hiểu.
2. Giữ nguyên họ tên/email đã cung cấp.
3. Đưa các khung giờ còn chỗ để người dùng **chọn lại**.
4. Xác nhận lựa chọn mới và cho tiếp tục.

Không nên làm người dùng quay về bước 1 với biểu mẫu trống chỉ vì một khung giờ thay đổi.

### 6.3. “Dữ liệu cũ không còn hợp lệ” khác “chúng tôi quên dữ liệu cũ”

Mất trạng thái do lỗi kỹ thuật hoặc do JavaScript không khôi phục được **không tự biến dữ liệu trước đó thành dữ liệu không hợp lệ**.

Nếu hệ thống bị lỗi phiên, nên giải thích trạng thái hiện tại, cung cấp khả năng phục hồi hợp lý và không ngụy biện rằng nhập lại toàn bộ là “ngoại lệ dữ liệu hết hạn” trừ khi thật sự có căn cứ.

## 7. Bảng quyết định: có được yêu cầu nhập lại không?

Dùng quy trình suy xét sau trước khi triển khai một trường lặp:

```text
BẮT ĐẦU: trường này cần ở bước hiện tại?
   │
   ├── Không → bỏ trường trùng lặp.
   │
   └── Có
        │
        ├── Hệ thống đã có giá trị trong cùng quy trình?
        │      │
        │      ├── Không → yêu cầu nhập lần đầu, có nhãn/hướng dẫn.
        │      │
        │      └── Có
        │           │
        │           ├── Giá trị vẫn hợp lệ và an toàn để tái sử dụng?
        │           │      ├── Có → điền sẵn / dùng lại / cho chọn.
        │           │      └── Không → phân tích lý do, cập nhật riêng giá trị đó.
        │           │
        │           └── Có yêu cầu bắt buộc phải nhập lại?
        │                  │
        │                  ├── Thiết yếu đối với nhiệm vụ?
        │                  ├── Cần thiết cho bảo mật?
        │                  └── Giá trị cũ hết hiệu lực?
        │
        └── Nếu viện ngoại lệ:
             giải thích lý do, chỉ yêu cầu phần cần thiết,
             giữ dữ liệu còn hợp lệ và cung cấp cách khôi phục.
```

Cây trên mang tính **hướng dẫn quyết định**, không thay thế kiểm thử hay phân tích rủi ro. Có trường hợp cần phối hợp nhiều biện pháp: ví dụ email vẫn được tái sử dụng nhưng một mã xác minh mới phải được yêu cầu.

### 7.1. Các câu hỏi cần ghi lại trong đặc tả

| Câu hỏi | Ghi nhận cụ thể |
| --- | --- |
| Giá trị nào đang bị yêu cầu lặp? | Email, địa chỉ, khung giờ hay mã xác minh |
| Nó đã có từ đâu? | Bước nhập đầu, danh sách chọn, dữ liệu tài khoản |
| Cùng quy trình hay giao dịch mới? | Mục tiêu thao tác và ranh giới phiên làm việc |
| Giá trị có còn đúng không? | Trạng thái ở máy chủ, thời hạn, lựa chọn hiện tại |
| Có thể điền sẵn không? | Có/không, nếu không phải nói rõ nguyên nhân |
| Có thể cho chọn không? | Danh sách giá trị có tên rõ ràng |
| Nếu yêu cầu nhập lại, ngoại lệ nào áp dụng? | Thiết yếu / bảo mật / hết hiệu lực |
| Chỉ cần nhập lại những gì? | Danh sách trường tối thiểu |
| Người dùng được giải thích và sửa thế nào? | Nhãn, thông báo, liên kết quay lại |
| Đã kiểm tra với keyboard và lỗi mạng chưa? | Kết quả thử nghiệm |

Nếu nhóm không trả lời được “tại sao phải nhập lại”, nên **thiết kế lại** thay vì mặc định giữ trường trùng lặp.

## 8. Mẫu 1: tự động dùng lại dữ liệu trong biểu mẫu nhiều bước

Một quy trình đăng ký gồm bước 1 nhập thông tin và bước 2 xác nhận. Ở bước 2, không nên yêu cầu gõ lại tên/email; thay vào đó, máy chủ có thể **giữ trạng thái của quy trình** và dựng một trang kiểm tra thông tin.

### 8.1. Bước 1: nhập một lần

```html
<form action="/dang-ky/buoc-1" method="post">
  <h1>Đăng ký — bước 1</h1>

  <label for="full-name">Họ tên</label>
  <input
    id="full-name"
    name="full_name"
    type="text"
    autocomplete="name"
    required>

  <label for="contact-email">Email</label>
  <input
    id="contact-email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Tiếp tục</button>
</form>
```

Dữ liệu từ bước 1 cần được máy chủ **kiểm tra, lưu theo ngữ cảnh quy trình phù hợp và bảo vệ**. Không nên gắn dữ liệu cá nhân nhạy cảm vào URL chỉ để chuyển giữa các bước.

### 8.2. Bước 2: hiển thị tóm tắt từ dữ liệu đã lưu

Mẫu HTML sau dùng giá trị **minh họa** cho một bản xem lại được máy chủ dựng sau khi kiểm tra dữ liệu:

```html
<main>
  <h1>Kiểm tra đăng ký — bước 2</h1>
  <p>Thông tin đã cung cấp:</p>

  <dl>
    <dt>Họ tên</dt>
    <dd>Nguyễn Minh An</dd>

    <dt>Email</dt>
    <dd>an@example.org</dd>
  </dl>

  <p>
    <a href="/dang-ky/chinh-sua">Chỉnh sửa thông tin</a>
  </p>

  <form action="/dang-ky/xac-nhan" method="post">
    <button type="submit">Xác nhận đăng ký</button>
  </form>
</main>
```

Lưu ý thực tế:

- Tên/email trong ví dụ là **dữ liệu giả lập**, không phải thông tin lấy từ người dùng thật.
- Hệ thống phải **mã hóa/escape đầu ra theo ngữ cảnh HTML** khi hiển thị dữ liệu người dùng để tránh chèn markup không tin cậy.
- Khi xác nhận, máy chủ nên lấy dữ liệu đã kiểm tra từ trạng thái giao dịch đáng tin cậy, không dựa vào một trường `hidden` do người dùng có thể sửa.
- Nút “Chỉnh sửa” cho phép quay lại mà không phải nhập lại các trường còn đúng.
- Nếu người dùng tải lại trang, hệ thống cần duy trì trạng thái hợp lý trong thời gian quy trình còn hợp lệ.

**Điền sẵn không bắt buộc phải tạo lại một ô `input`.** Nếu bước cuối chỉ để xem và đồng ý, **bản tóm tắt dữ liệu đã lưu** có thể là cách tái sử dụng tốt hơn yêu cầu nhập lại.

### 8.3. Khi vẫn cần sửa một trường ngay tại bước 2

Bạn có thể hiển thị ô đã có giá trị:

```html
<label for="edit-email">Email đăng ký</label>
<input
  id="edit-email"
  name="email"
  type="email"
  value="an@example.org"
  autocomplete="email">
```

Trong trang thật, `value` phải được xuất từ dữ liệu đã kiểm tra, **escape an toàn trong ngữ cảnh thuộc tính** và chỉ hiển thị khi có quyền. Cách này cho phép chỉnh thay vì gõ lại từ đầu.

Không dùng `disabled` nếu cần giá trị được gửi cùng biểu mẫu, vì điều khiển bị disabled không tham gia gửi dữ liệu theo cách thông thường. Nhưng dù giá trị hiển thị được gửi, máy chủ vẫn phải kiểm tra lại.

## 9. Mẫu 2: cho chọn dữ liệu đã cung cấp

Đôi khi hệ thống có nhiều giá trị hợp lệ, ví dụ hai địa chỉ giao hàng do người dùng đã lưu trong phạm vi được phép sử dụng.

Thay vì bắt gõ địa chỉ một lần nữa:

```html
<fieldset>
  <legend>Chọn địa chỉ nhận hàng</legend>

  <label>
    <input
      type="radio"
      name="address_id"
      value="address-1"
      checked>
    Sử dụng địa chỉ đã lưu: Địa chỉ A
  </label>

  <label>
    <input
      type="radio"
      name="address_id"
      value="address-2">
    Sử dụng địa chỉ đã lưu: Địa chỉ B
  </label>

  <label>
    <input
      type="radio"
      name="address_id"
      value="new">
    Nhập địa chỉ khác
  </label>
</fieldset>
```

Các ID và tên địa chỉ là dữ liệu minh họa. Khi triển khai:

- Trên trang thật, tên mỗi lựa chọn phải **phân biệt được**, ví dụ địa chỉ rút gọn đủ để nhận diện.
- Máy chủ phải kiểm tra `address_id` thuộc tài khoản và đang hợp lệ.
- Nếu chọn “Nhập địa chỉ khác”, biểu mẫu phải có cơ chế hiển thị các trường mới và **không buộc người dùng nhập lại các giá trị đã có không liên quan**.
- Không nên gửi toàn bộ dữ liệu địa chỉ dưới dạng trường ẩn không được bảo vệ chỉ để “tiện” xử lý.
- Nếu đang ở bước xác nhận, hiển thị địa chỉ được chọn và cho nút/liên kết “Đổi địa chỉ”.

### 9.1. Dùng `select` khi phù hợp

```html
<form action="/don-hang/chon-dia-chi" method="post">
  <label for="saved-address">Địa chỉ giao hàng</label>
  <select id="saved-address" name="address_id" required>
    <option value="">-- Chọn địa chỉ --</option>
    <option value="address-1">Địa chỉ A đã lưu</option>
    <option value="address-2">Địa chỉ B đã lưu</option>
  </select>

  <button type="submit">Tiếp tục</button>
</form>
```

`select` cho phép dùng bàn phím và không phụ thuộc JavaScript cho hành vi chọn cơ bản. Sự khác biệt giữa radio và select chủ yếu thuộc cách trình bày/số lượng lựa chọn; cả hai có thể đáp ứng nguyên tắc **cho chọn dữ liệu đã có**.

### 9.2. Không cho chọn dữ liệu không còn được phép sử dụng

Nếu địa chỉ cũ không còn trong vùng giao hàng hợp lệ, cần cập nhật hoặc loại khỏi các lựa chọn có thể hoàn tất, **giải thích lý do** và cho cung cấp địa chỉ mới. Không thể viện tiêu chí “cho chọn dữ liệu đã có” để buộc hệ thống chấp nhận một giá trị không còn hợp lệ.

## 10. Những gì `autocomplete` có thể và không thể làm

`autocomplete` giúp trình duyệt hiểu mục đích của một số trường, ví dụ:

```html
<label for="name">Họ tên</label>
<input
  id="name"
  name="name"
  type="text"
  autocomplete="name">

<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email">

<label for="phone">Điện thoại</label>
<input
  id="phone"
  name="phone"
  type="tel"
  autocomplete="tel">
```

Thuộc tính này có thể giúp trình duyệt đề xuất thông tin đã lưu, nhưng **không bảo đảm trình duyệt luôn có sẵn dữ liệu** hoặc luôn tự điền theo cách ứng dụng mong muốn.

Điều quan trọng là:

- `autocomplete="email"` **không thay thế** việc máy chủ lưu trạng thái email từ bước 1 sang bước 2.
- Người dùng có thể tắt hoặc không sử dụng chức năng tự điền của trình duyệt.
- Dữ liệu của một giao dịch đang diễn ra nên được quản lý trong chính quy trình nếu cần tái sử dụng, thay vì bắt người dùng dựa vào bộ nhớ tự điền trên thiết bị cá nhân.
- Với thông tin bí mật, không tự động ghi giá trị vào HTML phản hồi chỉ vì có thể làm với trường text.

Vì vậy, tự điền của trình duyệt là **một hỗ trợ**, không phải lý do để biện minh cho thiết kế nhập lại toàn bộ khi hệ thống vẫn có dữ liệu trong cùng giao dịch.

## 11. Hết phiên, làm mới trang và mạng chậm

Các quy trình nhiều bước có thể kéo dài. Người dùng có thể:

- Nhấn **Back** để xem lại lựa chọn.
- Tải lại trang khi nghi ngờ hệ thống bị treo.
- Bị mất kết nối giữa lúc nhập.
- Để tab mở lâu rồi quay lại.
- Gặp một lỗi kiểm tra dữ liệu từ máy chủ.
- Chuyển đổi chế độ hiển thị hoặc dùng thiết bị trợ năng.

Nếu quy trình luôn xóa mọi ô sau mỗi tình huống, người dùng phải trả giá cho lỗi kỹ thuật bằng nhiều lần nhập lại.

### 11.1. Thiết kế chịu lỗi hợp lý

Khi khả thi:

1. Sau khi nhận bước 1, máy chủ lưu trạng thái **cần thiết và được phép** cho giao dịch.
2. Bước 2 dựng lại thông tin từ trạng thái đó.
3. Nếu có lỗi một trường, chỉ báo lỗi trường ấy và **giữ các trường hợp lệ**.
4. Nếu phiên hết hạn, giải thích điều gì đã mất, điều gì vẫn được giữ và cách bắt đầu/tiếp tục an toàn.
5. Khi phải khởi động lại, **không gọi dữ liệu cũ “không hợp lệ” nếu thực ra nó chỉ bị mất do lỗi lưu trạng thái**.

Không phải mọi dữ liệu đều nên được giữ vô thời hạn: thông tin nhạy cảm cần chính sách thời hạn, quyền truy cập và xóa dữ liệu phù hợp. **Khả năng phục hồi tốt phải đi cùng bảo vệ dữ liệu**.

### 11.2. Trường bí mật khác trường thông tin thông thường

Mật khẩu hiện tại, mã xác minh một lần và dữ liệu thanh toán nhạy cảm không nên được giữ/hiển thị lại chỉ để giảm thao tác. Nhưng điều đó **không đồng nghĩa** cần xóa cả tên, email, lựa chọn dịch vụ và địa chỉ của cùng quy trình.

Hãy xác định chính xác các trường nào cần xử lý riêng và áp dụng mức bảo vệ phù hợp. Người dùng cũng cần được biết tại sao chỉ một phần thông tin phải cung cấp lại.

## 12. Thông báo khi thật sự phải nhập lại

Khi một ngoại lệ áp dụng, nhãn và thông báo cần làm rõ:

- **Trường nào** phải nhập lại?
- **Vì sao** giá trị cũ không thể dùng?
- **Cần nhập gì** để tiếp tục?
- **Thông tin khác có được giữ nguyên không?**
- **Nếu không thể thực hiện ngay, có cách khác không?**

### 12.1. Mẫu thông báo cho dữ liệu hết hạn

```html
<section aria-labelledby="expired-title">
  <h2 id="expired-title">Khung giờ đã hết chỗ</h2>

  <p id="slot-help">
    Khung giờ 09:00 bạn đã chọn không còn chỗ trống.
    Họ tên và email của bạn vẫn được giữ.
    Vui lòng chọn một khung giờ khác.
  </p>

  <form action="/dat-lich/doi-gio" method="post">
    <label for="new-slot">Khung giờ còn trống</label>
    <select
      id="new-slot"
      name="slot_id"
      required
      aria-describedby="slot-help">
      <option value="">-- Chọn khung giờ --</option>
      <option value="slot-1030">10:30</option>
      <option value="slot-1400">14:00</option>
    </select>

    <button type="submit">Cập nhật khung giờ</button>
  </form>
</section>
```

Máy chủ cần kiểm tra lại chỗ trống ngay khi nhận yêu cầu vì lựa chọn có thể tiếp tục thay đổi; các ID và giờ chỉ là ví dụ. Không thông báo chắc chắn đã đặt lịch chỉ vì người dùng chọn được một dòng trong `select`.

### 12.2. Mẫu thông báo cho xác minh bảo mật

```html
<h2>Xác minh bảo mật trước khi tiếp tục</h2>
<p>
  Bạn đang thay đổi phương thức xác thực tài khoản.
  Để bảo vệ quyền truy cập, hệ thống yêu cầu xác minh lại
  bằng một phương thức được hỗ trợ.
</p>
```

Thông báo nên tập trung vào mục đích; không cần công khai chi tiết kỹ thuật bảo vệ nhạy cảm. Tuy nhiên, chỉ dùng một câu “Vì lý do bảo mật” quá chung chung mà không đánh giá mục đích vẫn có thể dẫn đến lạm dụng ngoại lệ.

### 12.3. Lỗi phải được giải thích bằng văn bản

Không chỉ viền đỏ một trường rồi bắt người dùng tự đoán. Khi có lỗi:

```html
<label for="new-code">Mã xác minh mới</label>
<input
  id="new-code"
  name="code"
  type="text"
  inputmode="numeric"
  aria-invalid="true"
  aria-describedby="code-error">

<p id="code-error">
  Mã vừa nhập không hợp lệ hoặc đã hết hạn.
  Vui lòng kiểm tra mã mới nhất và thử lại.
</p>
```

Đây là ví dụ **trạng thái sau khi có lỗi thực sự**. Khi người dùng sửa đúng, hệ thống cần cập nhật hoặc xóa `aria-invalid="true"` và thông báo không còn áp dụng. Hãy bảo đảm người dùng bàn phím và trình đọc màn hình nhận biết vị trí lỗi.

## 13. Cách tạo trang HTML vẫn dùng được khi không có JavaScript

Không nên xây toàn bộ cơ chế giữ dữ liệu dựa vào `localStorage` hoặc một script chỉ chạy khi mạng ổn định rồi cho rằng bài toán redundant entry đã được giải quyết. Nếu tài nguyên tải lỗi, mọi trường lại trống.

Một luồng HTML–máy chủ có thể có dạng:

```text
GET /dang-ky
  → Trang bước 1 chứa form có nhãn rõ ràng

POST /dang-ky/buoc-1
  → Máy chủ kiểm tra dữ liệu
  → Lưu dữ liệu giao dịch được phép trong phiên/trạng thái an toàn
  → Trả trang bước 2 với tóm tắt đã điền

POST /dang-ky/xac-nhan
  → Máy chủ kiểm tra trạng thái và dữ liệu hiện thời
  → Hoàn tất hoặc giải thích giá trị nào không còn hợp lệ

GET /dang-ky/chinh-sua
  → Trang chỉnh sửa có dữ liệu phù hợp đã được điền sẵn
```

Đây là **sơ đồ luồng**, không phải mã triển khai hoàn chỉnh. Máy chủ cần chống yêu cầu giả mạo, kiểm tra quyền, mã hóa đầu ra và quản lý trạng thái theo kiến trúc phù hợp.

### 13.1. HTML cần cung cấp điều gì?

- `form` có `action` và `method` rõ ràng.
- `label` gắn với `input` bằng `for`/`id` hoặc bao chứa.
- `name` trên điều khiển để máy chủ biết khóa dữ liệu.
- `button type="submit"` để gửi qua hành vi chuẩn.
- Thông báo và nhãn có ý nghĩa ngay khi CSS chưa tải.
- Liên kết “Quay lại”, “Chỉnh sửa” hoặc nút điều hướng đúng hành vi.
- Một đường đi có thể hoàn thành nhiệm vụ khi JavaScript nâng cao không hoạt động, nếu kiến trúc sản phẩm cho phép.

### 13.2. Điều HTML không thể làm thay máy chủ

Một tệp HTML tĩnh không thể tự xác định:

- Mã xác minh nào đã hết hạn trên máy chủ.
- Khung giờ nào vừa hết chỗ.
- Có cần xác thực lại theo rủi ro hay không.
- Dữ liệu của phiên hiện tại có được phép tái sử dụng hay không.
- Địa chỉ giao hàng có còn trong vùng được hỗ trợ không.

Vì vậy, **quyết định về ngoại lệ phải được chứng minh bằng quy tắc và trạng thái có thật**, không chỉ bằng một thuộc tính HTML hay một thông báo viết sẵn.

## 14. Quy trình kiểm thử theo từng trạng thái

Một thiết kế có vẻ tốt ở đường đi “thành công ngay” vẫn có thể bắt người dùng nhập lại nhiều lần khi gặp lỗi.

### 14.1. Các luồng cần thử

| Luồng | Câu hỏi kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Bước 1 → bước 2 | Dữ liệu trước có được dùng lại? | Không phải gõ lại tên/email |
| Bước 2 → chỉnh sửa → quay lại | Giá trị cũ còn trong trường? | Chỉ sửa trường cần thiết |
| Gửi sai một trường | Các trường đúng có bị xóa? | Giữ thông tin hợp lệ |
| Nhấn Back rồi đi tiếp | Có bị yêu cầu làm lại toàn bộ? | Giữ hoặc phục hồi trạng thái an toàn |
| Mạng chậm | Form và hướng dẫn có hiện sớm? | Có hành vi cơ bản bằng HTML |
| Tắt JavaScript | Có đường hoàn thành quy trình? | Dùng server-rendered form nếu kiến trúc hỗ trợ |
| Mã xác minh hết hạn | Có giải thích mã cũ hết hiệu lực? | Nhập mã mới, không nhập lại dữ liệu khác |
| Khung giờ bị đặt mất | Có thông báo riêng đúng trường? | Chọn giờ mới, giữ tên/email |
| Xác thực lại bảo mật | Có lý do rõ ràng và đường phục hồi? | Chỉ yêu cầu xác minh cần thiết |
| Bàn phím/trình đọc màn hình | Nhãn, lỗi, thứ tự focus rõ không? | Có thể hiểu và hoàn tất tác vụ |

### 14.2. Kiểm tra DOM và dữ liệu gửi

Trong **DevTools → Elements**, xác nhận:

1. Các trường có `label` liên kết đúng.
2. Giá trị điền sẵn có xuất hiện ở điều khiển hoặc tóm tắt khi cần.
3. Những trường không cần nhập lại không bị xóa qua mỗi bước.
4. Các điều khiển chọn lại dùng `select`, radio hoặc nút HTML thực sự.
5. Khi có lỗi, thông báo được gắn với trường cần sửa.

Trong **Network**, có thể xem:

- Form gửi tới endpoint nào.
- Các giá trị của bước trước có được máy chủ giữ lại đúng phạm vi hay không.
- Sau một lỗi ràng buộc, máy chủ dựng lại form với dữ liệu phù hợp.
- Khi xác minh lại, không có mật khẩu/mã bí mật lộ trong query string GET.

**Không dùng DevTools ghi lại thông tin nhạy cảm của người dùng thật** để làm tài liệu minh họa. Dùng tài khoản và dữ liệu thử nghiệm, tránh chụp/log bí mật.

### 14.3. Kiểm tra thao tác và thông báo

Dùng Tab/Shift+Tab, phóng to màn hình và thử trình đọc màn hình khi có thể:

- Liên kết “Sửa email” đưa người dùng đến đúng phần cần sửa?
- Form quay lại có đặt focus ở vị trí hợp lý, không bắt đi qua cả trang một cách khó hiểu?
- Khi một lựa chọn hết hiệu lực, thông báo có xuất hiện bằng **chữ**, không chỉ màu đỏ?
- Người dùng có hiểu vì sao phải nhập lại trường đó?
- Có cách quay lại hoặc khôi phục mà không mất toàn bộ tiến trình?

Nếu thông báo được chèn động, cần thiết kế thông báo trạng thái và quản lý focus phù hợp; chỉ thêm văn bản bằng JavaScript không luôn bảo đảm trình đọc màn hình sẽ đọc ngay.

## 15. Những lập luận sai thường gặp

**“Cứ nhập lại lần thứ hai là sẽ chính xác hơn.”** Không hẳn. Người dùng có thể lặp lại cùng một lỗi. Màn hình xem lại và chỉnh sửa thường hữu ích hơn khi mục đích chỉ là xác nhận dữ liệu.

**“Dữ liệu có liên quan đến tài khoản thì bắt nhập lại là vì bảo mật.”** Không. Phải chỉ ra nguy cơ và phương thức xác minh cụ thể; họ tên hoặc địa chỉ thường không phải yếu tố xác thực thích hợp.

**“Hết phiên nên mọi dữ liệu cũ trở thành không hợp lệ.”** Không đồng nghĩa. Phiên không còn cho phép truy cập có thể đòi hỏi xác thực lại, nhưng dữ liệu liên hệ trước đó không nhất thiết sai. Việc giữ hay phục hồi cần được thiết kế theo chính sách an toàn.

**“Đã có `autocomplete` là đáp ứng mọi yêu cầu tránh nhập lại.”** Không. Trình duyệt có thể không có dữ liệu tự điền; bản thân quy trình vẫn nên tái sử dụng thông tin mà hệ thống đã nhận.

**“Dữ liệu không còn hợp lệ nghĩa là phải điền lại toàn bộ form.”** Không. Thường chỉ một lựa chọn, mã hoặc giá trị cần thay đổi; giữ nguyên các trường còn đúng.

**“Nhập mã mới cũng giống nhập lại mã cũ.”** Không. Nếu mã cũ hết hạn, hệ thống cần **giá trị mới**. Hãy giải thích sự thay đổi và tránh yêu cầu người dùng gõ lại các thông tin không liên quan.

**“Dùng `readonly` hoặc `hidden` nghĩa là dữ liệu không thể bị sửa.”** Không. Dữ liệu gửi từ trình duyệt có thể bị chỉnh; máy chủ phải xác minh nguồn và quyền, đặc biệt với lựa chọn đã lưu.

**“Một ngoại lệ bảo mật cho phép bỏ mọi tiêu chí trợ năng khác.”** Không. Biểu mẫu xác thực vẫn cần nhãn, hướng dẫn, thao tác bàn phím, phản hồi lỗi và các cơ chế xác thực dễ tiếp cận.

**“Tắt JavaScript thì lỗi là chuyện bình thường.”** Nếu nhiệm vụ cốt lõi có thể được cung cấp bằng HTML và xử lý máy chủ, nên ưu tiên nền tảng đó rồi tăng cường bằng script. Không nên dùng script làm lý do bắt người dùng nhập lại tất cả.

## 16. Bài tập thực hành

### Bài 1: Phân loại yêu cầu nhập lại

Với mỗi tình huống, hãy chọn một phương án:

- **A**: dùng lại hoặc điền sẵn;
- **B**: cho người dùng chọn dữ liệu đã có;
- **C**: ngoại lệ thiết yếu có thể áp dụng;
- **D**: ngoại lệ bảo mật có thể áp dụng;
- **E**: dữ liệu cũ không còn hợp lệ.

Tình huống:

1. Trang xác nhận đơn yêu cầu gõ lại email đã nhập ở bước 1.
2. Người học đang làm bài kiểm tra khả năng gõ lại chuỗi đã nhìn trong khoảng thời gian quy định.
3. Người dùng muốn chọn một trong hai địa chỉ giao hàng đã lưu và còn hợp lệ.
4. Người dùng sắp thay đổi thông tin khôi phục tài khoản, hệ thống có chính sách tái xác thực dựa trên rủi ro.
5. Mã dùng một lần đã hết hạn; hệ thống phát mã mới.
6. Khung giờ đã chọn không còn chỗ; tên và email vẫn đúng.

Giải thích **vì sao**, không chỉ chọn chữ cái.

### Bài 2: Sửa màn hình nhập lại email

Mã bước 2 đang có:

```html
<form action="/dang-ky/hoan-tat" method="post">
  <label for="email-again">Nhập lại email</label>
  <input id="email-again" name="email" type="email" required>
  <button type="submit">Hoàn tất</button>
</form>
```

Giả sử email từ bước 1 đã được máy chủ kiểm tra và lưu trong phiên. Hãy viết lại giao diện bước 2 để **hiển thị email, cho phép chỉnh sửa**, không bắt nhập lại. Nêu việc máy chủ cần làm khi nhận xác nhận.

### Bài 3: Xác định ngoại lệ có căn cứ

Một nhóm sản phẩm nói: “Chúng tôi bắt gõ lại số điện thoại ở cuối quy trình đặt vé vì lý do bảo mật”. Hãy nêu bốn câu hỏi để kiểm tra lời giải thích này. Đề xuất một phương án ít gánh nặng hơn nếu mục đích thật chỉ là tránh nhập sai số liên hệ.

### Bài 4: Dữ liệu hết hạn nhưng giữ thông tin khác

Người dùng đã chọn giờ 09:00, nhập tên và email. Khung giờ hết chỗ trong lúc chờ. Hãy mô tả màn hình cập nhật và viết một `select` cho hai khung giờ còn trống. Nêu những giá trị cần giữ nguyên.

### Bài 5: Đường đi khi mạng chậm

Một quy trình ba bước chỉ dùng JavaScript để lưu dữ liệu; nếu tải lại trang hoặc script lỗi, mọi trường trống. Hãy đề xuất cách tổ chức bằng `form`, `action` và xử lý máy chủ để tránh nhập lại thông tin, đồng thời nêu ít nhất hai vấn đề bảo mật cần quan tâm.

### Bài 6: Nhập lại theo mục tiêu của chính bài học

Một bài thực hành gõ phím yêu cầu người dùng tự tái tạo chuỗi mẫu. Đây có phải ngoại lệ thiết yếu không? Nếu có, hãy giải thích vì sao và nêu hai yêu cầu thiết kế giúp bài thực hành vẫn dễ hiểu và dùng được bằng bàn phím.

### Bài 7: Phân biệt dữ liệu cũ và dữ liệu mới

Mã OTP sáu chữ số được gửi trước đó đã hết hạn. Hệ thống tạo mã mới. Hãy thiết kế thông báo và trường nhập thích hợp. Vì sao không nên tự động điền mã cũ? Vì sao không nên bắt nhập lại địa chỉ email chỉ để gửi mã mới, nếu hệ thống đã biết địa chỉ được xác nhận?

### Bài 8: Đánh giá một thiết kế “bảo mật”

Một quy trình cho người dùng đổi phương thức xác minh có form nhập lại mật khẩu hiện tại, nhưng phần mô tả chỉ nói “Điền lại mọi thông tin đã dùng ở các bước trước”. Giao diện xóa tên, email, địa chỉ và cả các lựa chọn đã hoàn thành sau một lỗi mật khẩu.

Hãy chỉ ra ít nhất bốn điểm cần cải tiến và phân biệt trường có thể yêu cầu lại với trường nên được giữ.

### Bài 9: Kiểm tra khả năng tiếp cận

Hãy thiết kế một kịch bản kiểm thử bao gồm: đi từ bước 1 sang bước 2; quay lại sửa; lỗi một trường; dữ liệu hết hạn; bàn phím; và tắt JavaScript. Với mỗi tình huống, nêu điều bạn cần xác nhận để tránh nhập lại dư thừa.

## 17. Đáp án tham khảo

### Đáp án bài 1

1. **A**: email có thể được dùng lại và hiển thị để xác nhận.
2. **C**: nếu mục tiêu cốt lõi là đánh giá khả năng tự tái tạo chuỗi.
3. **B**: cho chọn địa chỉ đã lưu.
4. **D**: có thể phù hợp nếu chính sách bảo mật và mối đe dọa được xác định; chỉ xác minh phần cần thiết.
5. **E**: mã cũ hết hiệu lực; cần mã mới.
6. **E** cho khung giờ cũ, sau đó cho **B** chọn giờ khác; **A** đối với tên/email còn hợp lệ.

### Đáp án bài 2

```html
<main>
  <h1>Kiểm tra thông tin đăng ký</h1>

  <dl>
    <dt>Email</dt>
    <dd>an@example.org</dd>
  </dl>

  <p><a href="/dang-ky/sua-email">Sửa email</a></p>

  <form action="/dang-ky/hoan-tat" method="post">
    <button type="submit">Xác nhận và hoàn tất</button>
  </form>
</main>
```

Email là dữ liệu minh họa được lấy từ trạng thái đã kiểm tra; trang thật phải escape khi hiển thị. Máy chủ lấy lại trạng thái đăng ký hợp lệ, kiểm tra quyền và tính hợp lệ hiện tại, hoàn tất giao dịch hoặc trả lỗi cụ thể; **không tin một email do client tự ý sửa qua trường ẩn**.

### Đáp án bài 3

Bốn câu hỏi:

1. Số điện thoại có thực sự là yếu tố xác thực, hay chỉ để liên lạc?
2. Có nguy cơ nào mà việc gõ lại số giải quyết được nhưng việc xem lại không giải quyết được?
3. Tại sao hệ thống không giữ và hiển thị số đã nhập để người dùng xác nhận?
4. Có cần xác minh quyền kiểm soát số bằng phương thức riêng, thay vì bắt gõ lại cùng một chuỗi?

Nếu mục đích là giảm lỗi nhập, nên hiển thị số đã nhập, cho chỉnh sửa và khi cần thực sự xác minh số thì dùng cơ chế xác minh được thiết kế phù hợp.

### Đáp án bài 4

```html
<h2>Vui lòng chọn khung giờ khác</h2>
<p>
  Khung giờ 09:00 không còn chỗ.
  Tên và email của bạn vẫn được giữ nguyên.
</p>

<form action="/dat-lich/doi-gio" method="post">
  <label for="slot">Khung giờ còn trống</label>
  <select id="slot" name="slot_id" required>
    <option value="">-- Chọn giờ --</option>
    <option value="slot-1030">10:30</option>
    <option value="slot-1400">14:00</option>
  </select>
  <button type="submit">Cập nhật giờ</button>
</form>
```

Giữ thông tin liên hệ và các lựa chọn còn hợp lệ. Các mã giờ là ví dụ; máy chủ phải kiểm tra chỗ trống khi gửi.

### Đáp án bài 5

Dùng form HTML có `action`/`method` và nút submit thật, xử lý dữ liệu từng bước trên máy chủ, rồi dựng bước tiếp theo với giá trị còn hợp lệ. Khi có lỗi, dựng lại form kèm dữ liệu được phép giữ và thông báo riêng cho trường sai. Về bảo mật: cần bảo vệ phiên/trạng thái giao dịch, kiểm tra quyền và dữ liệu ở máy chủ; tránh đưa bí mật vào URL hoặc tự động hiển thị lại mật khẩu; chống gửi yêu cầu giả mạo theo kiến trúc ứng dụng.

### Đáp án bài 6

**Có thể**, nếu việc tự nhập lại chính là đối tượng đánh giá và bỏ nó sẽ làm thay đổi mục tiêu bài học. Cần có `label` rõ ràng, hướng dẫn cụ thể về chuỗi cần nhập, nút gửi có hành vi bàn phím chuẩn và thông báo kết quả bằng văn bản. Ngoại lệ này không áp dụng cho việc gõ lại thông tin liên hệ trong những form đăng ký thông thường.

### Đáp án bài 7

```html
<h2>Mã trước đã hết hạn</h2>
<p id="code-help">
  Hệ thống đã cấp mã xác minh mới.
  Vui lòng nhập mã mới nhất; email của bạn vẫn được giữ.
</p>

<form action="/xac-minh-ma" method="post">
  <label for="new-code">Mã xác minh mới</label>
  <input
    id="new-code"
    name="code"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    required
    aria-describedby="code-help">
  <button type="submit">Xác minh</button>
</form>
```

Không điền lại mã cũ vì đã hết hiệu lực. Email không cần nhập lại nếu hệ thống đã biết địa chỉ hợp lệ được phép sử dụng. Máy chủ vẫn phải xác minh mã mới và giới hạn thử sai.

### Đáp án bài 8

Cần cải tiến:

- Giải thích rõ việc xác thực lại nhằm bảo vệ **thay đổi phương thức bảo mật**, không yêu cầu mơ hồ toàn bộ thông tin.
- Chỉ yêu cầu lại thông tin xác thực cần thiết theo chính sách, không bắt gõ lại tên/email/địa chỉ.
- Giữ các lựa chọn đang hợp lệ sau khi mật khẩu sai.
- Đưa thông báo lỗi gần trường liên quan, hỗ trợ bàn phím và phương thức phục hồi.
- Không lưu/hiển thị lại mật khẩu cũ trong HTML; kiểm tra quyền, phiên và số lần thử ở máy chủ.
- Cân nhắc các phương thức xác thực khác dễ tiếp cận phù hợp với mô hình rủi ro.

### Đáp án bài 9

Kịch bản tham khảo:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Chuyển bước 1 → 2 | Giá trị trước được hiển thị/điền sẵn hoặc cho chọn |
| Quay lại sửa | Các trường cũ còn giá trị, không phải nhập tất cả |
| Lỗi một trường | Lỗi có nhãn và mô tả; các trường hợp lệ được giữ |
| Dữ liệu hết hạn | Chỉ dữ liệu hết hiệu lực phải cập nhật, có giải thích |
| Bàn phím | Thứ tự Tab, chọn dữ liệu, nút submit và focus hợp lý |
| Không JavaScript | HTML và máy chủ có đường hoàn thành nhiệm vụ, khi kiến trúc hỗ trợ |

Một bài kiểm tra tốt còn ghi nhận thiết bị, trình duyệt, tình trạng mạng và kết quả thực tế. Không coi việc thấy thuộc tính `value` trong DOM là bằng chứng đủ rằng toàn bộ quy trình có thể dùng được.

## 18. Checklist trước khi cho phép nhập lại

1. **Cùng quy trình:** người dùng đã nhập hoặc được cung cấp giá trị này trong cùng nhiệm vụ chưa?
2. **Tính cần thiết:** bước hiện tại có thật sự cần giá trị đó hay chỉ đang lặp cấu trúc cũ?
3. **Tái sử dụng:** có thể dùng dữ liệu đã lưu an toàn, điền sẵn hoặc hiển thị để xác nhận không?
4. **Cho chọn:** có thể cung cấp các giá trị đã có để người dùng lựa chọn không?
5. **Ngoại lệ thiết yếu:** nhập lại có phải là bản chất của nhiệm vụ, không có phương án khác tương đương?
6. **Ngoại lệ bảo mật:** có lý do rủi ro cụ thể, chỉ yêu cầu thông tin xác thực cần thiết?
7. **Ngoại lệ dữ liệu hết hạn:** giá trị nào thực sự không còn hợp lệ, các giá trị còn lại có được giữ không?
8. **Thông báo:** người dùng có biết vì sao phải nhập lại và cần làm gì tiếp?
9. **Nhãn và hướng dẫn:** `label`, `id`, `aria-describedby` và thông báo lỗi có rõ ràng không?
10. **Sửa lỗi:** nếu sai một trường, có giữ các trường đúng và cho sửa đúng vị trí không?
11. **Bàn phím:** có thể đi tiếp, quay lại, chọn lại và xác nhận mà không cần chuột không?
12. **Tải chậm:** nếu CSS/JavaScript lỗi, biểu mẫu và nội dung cơ bản còn dùng được không?
13. **Máy chủ:** dữ liệu có được kiểm tra quyền, tính hợp lệ, trạng thái phiên và an toàn khi tái sử dụng?
14. **Bí mật:** không tự động điền lại mật khẩu/mã nhạy cảm một cách thiếu an toàn hoặc đưa vào URL?
15. **Kiểm thử:** đã thử hành trình thành công, lỗi một trường, hết hạn, Back, reload và phiên hết hạn chưa?
16. **Giảm gánh nặng:** nếu có ngoại lệ, đã hạn chế việc nhập lại ở số trường và số lần tối thiểu chưa?

**Ghi nhớ:** Nguyên tắc giảm nhập lại không cấm mọi yêu cầu cung cấp dữ liệu lần thứ hai. Nó yêu cầu thiết kế **tái sử dụng thông tin đã có hoặc cho người dùng chọn**, trừ khi nhập lại thực sự **thiết yếu**, **cần thiết cho bảo mật** hoặc **dữ liệu cũ không còn hợp lệ**. Ngay cả khi có ngoại lệ, hãy giải thích lý do, giữ những phần thông tin còn đúng và tạo một đường đi dễ tiếp cận để người dùng hoàn thành nhiệm vụ mà không phải làm lại mọi thứ từ đầu.
