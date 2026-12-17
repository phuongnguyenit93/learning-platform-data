# Thiết kế xác thực dễ tiếp cận theo WCAG 2.2 với phương án thay thế cho yêu cầu ghi nhớ hoặc giải đố

Trong mô-đun **WEB_HTML**, mục tiêu không chỉ là viết cú pháp đúng mà còn là tạo tài liệu có ngữ nghĩa, dễ tiếp cận, có cấu trúc, liên kết và biểu mẫu sử dụng được ngay cả khi CSS hoặc JavaScript tải chậm, không hoạt động. Trình duyệt phân tích HTML thành DOM, cung cấp điều khiển biểu mẫu gốc và có thể hỗ trợ trình quản lý mật khẩu, tự điền hoặc thao tác bằng bàn phím. Những khả năng ấy đặc biệt quan trọng khi người dùng phải **đăng nhập, xác minh danh tính, xác thực lại hoặc khôi phục tài khoản**.

Một trang yêu cầu “Nhớ mật khẩu 16 ký tự”, “Không cho dán mã”, “Giải phép tính trước khi đăng nhập” hoặc “Chọn tất cả hình có xe buýt” có thể tạo rào cản đối với người gặp khó khăn về trí nhớ, khả năng tập trung, xử lý ngôn ngữ hoặc hình ảnh. Ngay cả khi quy trình “an toàn” với một số người, nó vẫn có thể khiến người khác **không thể hoàn thành tác vụ thiết yếu**.

Ở chương **Xác thực và gửi biểu mẫu**, chúng ta tập trung vào tiêu chí *Accessible Authentication* của **WCAG 2.2**: thiết kế cách xác thực **không buộc người dùng phải tự ghi nhớ, thao tác trí óc hoặc giải đố** khi không có phương án thay thế hoặc cơ chế hỗ trợ phù hợp. Bài học đồng thời giữ ranh giới quan trọng: **trợ năng không có nghĩa bỏ xác thực**, và **constraint validation của HTML không thay thế bảo mật phía máy chủ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mục tiêu của **WCAG 2.2 — 3.3.8 Accessible Authentication (Minimum), mức AA** và phân biệt với **3.3.9 Accessible Authentication (Enhanced), mức AAA**.
2. Nhận ra bài kiểm tra chức năng nhận thức: ghi nhớ mật khẩu/mã, chép lại ký tự, giải phép tính, nhận dạng hình ảnh hoặc trả lời câu hỏi cá nhân.
3. Xác định những trường hợp một quy trình có **phương pháp thay thế**, **cơ chế hỗ trợ**, hoặc ngoại lệ được nêu rõ tại mức AA.
4. Thiết kế biểu mẫu hỗ trợ trình quản lý mật khẩu, tự điền, dán nội dung, dùng passkey hoặc liên kết xác thực khi phù hợp.
5. Tránh những hành vi gây cản trở như chặn dán, chặn tự điền, yêu cầu ghi nhớ câu trả lời bí mật hay dùng CAPTCHA như cách duy nhất.
6. Viết HTML có `label`, `autocomplete`, `button`/`a` đúng ngữ nghĩa, hướng dẫn rõ, thông báo lỗi và phương án truy cập độc lập.
7. Đánh giá toàn bộ hành trình **đăng nhập → xác thực bổ sung → khôi phục**, không chỉ đánh giá màn hình đầu tiên.
8. Kiểm thử bằng bàn phím, trình đọc màn hình, trình quản lý mật khẩu, điều kiện mạng yếu và những tình huống xác thực thất bại.

## 2. Xác thực có thể trở thành một bài kiểm tra nhận thức

*Cognitive function test* là bài kiểm tra đòi hỏi người dùng dùng những chức năng nhận thức như **ghi nhớ, thao tác với thông tin hoặc chép lại thông tin**. Một số hệ thống áp dụng các bài kiểm tra này vô tình, dù tác giả chỉ muốn “tăng bảo mật” hoặc “chống bot”.

| Yêu cầu trong luồng xác thực | Gánh nặng nhận thức có thể phát sinh | Câu hỏi thiết kế |
| --- | --- | --- |
| Nhớ tên đăng nhập ít dùng | Phải nhớ một định danh không xuất hiện trong ngữ cảnh hiện tại. | Có thể hỗ trợ tự điền tên tài khoản hoặc phương án đăng nhập khác không? |
| Nhớ mật khẩu dài | Phải tự nhớ chuỗi ký tự khó đoán. | Có cho phép trình quản lý mật khẩu và dán mật khẩu không? |
| Nhớ mã xác thực vừa nhìn trên thiết bị khác | Phải giữ hoặc chép chuỗi ký tự trong thời gian ngắn. | Có hỗ trợ dán, tự điền mã hoặc đường xác thực không cần nhập mã không? |
| Giải `7 + 9 = ?` | Phải thực hiện phép tính như điều kiện đăng nhập. | Có cơ chế xác thực khác không yêu cầu giải phép tính không? |
| Chọn tất cả ô chứa “đèn giao thông” | Phải nhận dạng đối tượng trong ảnh. | Có lựa chọn khác không dùng thử thách nhận thức không? |
| Nhận ra ảnh mình đã tải lên trước đây | Phải nhận diện nội dung phi văn bản cá nhân. | Tiêu chí WCAG nào áp dụng và còn những rào cản thị giác nào? |
| Trả lời “Tên thú cưng hồi nhỏ?” | Phải nhớ một thông tin cá nhân đã khai báo. | Có khôi phục bằng phương thức ít đòi hỏi trí nhớ hơn không? |

Một thao tác xác thực có thể dùng bàn phím và vẫn **không đáp ứng nhu cầu nhận thức**. Ngược lại, một cách đăng nhập không cần nhập chữ có thể vẫn khó dùng nếu nút không có nhãn hoặc buộc phải tương tác với hình ảnh không có mô tả. Cần xem **toàn bộ trải nghiệm**, không chỉ một yếu tố.

### 2.1. Trợ năng không đồng nghĩa mọi người phải dùng cùng một phương thức

Người dùng có hoàn cảnh và công cụ hỗ trợ khác nhau:

- Có người dùng **trình quản lý mật khẩu** và không cần ghi nhớ chuỗi mật khẩu.
- Có người chọn **passkey** dựa trên thiết bị, xác nhận bằng phương thức hệ điều hành hỗ trợ.
- Có người chọn **liên kết đăng nhập qua email** vì không muốn nhập mật khẩu.
- Có người cần **mã xác minh** nhưng phải được phép dán hoặc tự điền mã đó.
- Có người không có điện thoại thông minh, bị mất thiết bị, không dùng được camera/sinh trắc học hoặc không truy cập email trong phiên hiện tại.

Vì vậy, một giải pháp tốt thường cung cấp **các phương thức thực sự hoạt động và tiếp cận được**, thay vì ép tất cả người dùng vào một thử thách duy nhất.

## 3. WCAG 2.2: 3.3.8 mức AA và 3.3.9 mức AAA

WCAG 2.2 có hai tiêu chí liên quan trực tiếp:

| Tiêu chí | Mức | Tinh thần yêu cầu |
| --- | --- | --- |
| **3.3.8 — Accessible Authentication (Minimum)** | **AA** | Không yêu cầu bài kiểm tra chức năng nhận thức trong **bất kỳ bước nào của quy trình xác thực**, trừ khi đáp ứng **ít nhất một** ngoại lệ được nêu. |
| **3.3.9 — Accessible Authentication (Enhanced)** | **AAA** | Cũng tránh bắt buộc bài kiểm tra nhận thức ở bất kỳ bước nào, nhưng có **ít ngoại lệ hơn** mức AA. |

Tại mức **AA (3.3.8)**, một bước yêu cầu bài kiểm tra nhận thức có thể đáp ứng tiêu chí nếu có **ít nhất một** trong các cơ chế/ngoại lệ:

1. **Alternative — Phương pháp thay thế:** có một phương pháp xác thực khác **không phụ thuộc bài kiểm tra chức năng nhận thức**.
2. **Mechanism — Cơ chế hỗ trợ:** có cơ chế giúp người dùng hoàn thành bài kiểm tra nhận thức, chẳng hạn công cụ quản lý mật khẩu hoặc khả năng dán/tự điền khi áp dụng đúng.
3. **Object Recognition — Nhận dạng đối tượng:** bài kiểm tra là nhận dạng đối tượng.
4. **Personal Content — Nội dung cá nhân:** bài kiểm tra là xác định nội dung **phi văn bản** mà người dùng đã cung cấp cho website.

Tại mức **AAA (3.3.9)**, hai ngoại lệ còn lại là **Alternative** và **Mechanism**; **không** dựa vào hai ngoại lệ nhận dạng đối tượng/nội dung cá nhân như ở AA.

**Đọc chính xác:** WCAG 2.2 không nói “mọi trang đều bị cấm dùng mật khẩu”, cũng không nói “mọi CAPTCHA hình ảnh đều tự động đạt WCAG”. Tiêu chí đánh giá **có bắt buộc người dùng thực hiện bài kiểm tra nhận thức mà không có đường hợp lệ khác hoặc cơ chế hỗ trợ hay không**. Một trang vẫn phải đáp ứng các tiêu chí WCAG khác như nhãn, bàn phím, tương phản, mô tả nội dung phi văn bản và thông báo lỗi.

### 3.1. “Bất kỳ bước nào” bao gồm những bước nào?

Không chỉ màn hình nhập mật khẩu. Hãy xét:

```text
Mở trang đăng nhập
  ↓
Nhập định danh / mật khẩu hoặc chọn passkey
  ↓
Xác minh thêm yếu tố (nếu có)
  ↓
Xác minh thiết bị hoặc hoạt động bất thường (nếu có)
  ↓
Vào tài khoản
  ↓
Xác thực lại khi thay đổi thông tin nhạy cảm
  ↓
Khôi phục tài khoản khi mất một phương thức
```

Nếu bước đầu dễ dùng nhưng **bước thứ hai chỉ có CAPTCHA toán học**, hoặc khôi phục tài khoản chỉ yêu cầu **nhớ câu hỏi bí mật**, hành trình vẫn có thể bị chặn đối với người gặp khó khăn nhận thức.

### 3.2. “Có lựa chọn thay thế” phải là lựa chọn dùng được

Một dòng chữ “Nếu không giải được, hãy dùng cách khác” nhưng không có liên kết/điều khiển hoạt động **không phải phương án thay thế thực tế**. Tương tự, nút “Đăng nhập bằng passkey” không hữu ích nếu người dùng không có passkey và không có cách đăng ký/khôi phục phù hợp.

Kiểm tra phương án thay thế theo ba câu hỏi:

1. Người dùng có **tìm thấy** lựa chọn trước khi mắc kẹt không?
2. Họ có thể **thực hiện nó** bằng công cụ/bối cảnh của mình không?
3. Lựa chọn đó có thực sự **đưa đến kết quả xác thực** mà không lại buộc làm bài kiểm tra nhận thức ở bước tiếp theo không?

## 4. Một số tình huống “đạt AA” không đồng nghĩa “đạt AAA” hoặc “dễ tiếp cận toàn diện”

Vì mức AA có thêm ngoại lệ **Object Recognition** và **Personal Content**, cần thận trọng khi đánh giá CAPTCHA hình ảnh.

### 4.1. CAPTCHA nhận dạng đối tượng

Ví dụ: “Chọn tất cả ảnh có xe buýt”. Nếu bài kiểm tra được xác định là **nhận dạng đối tượng**, nó có thể thuộc ngoại lệ của **3.3.8 ở mức AA**, nhưng không tự thuộc ngoại lệ của **3.3.9 ở mức AAA**.

Ngay cả với mức AA, trang vẫn cần xem:

- Người dùng **không nhìn thấy ảnh** có cách hoàn thành không?
- Thử thách có thể thao tác bằng bàn phím hay không?
- Có nhãn và hướng dẫn để công nghệ hỗ trợ hiểu không?
- Thời hạn hoàn thành có tạo rào cản không?
- Hình ảnh và nội dung có đặt người dùng vào bài kiểm tra khác ngoài ngoại lệ không?

**Kết luận thực hành:** Đừng chọn CAPTCHA nhận dạng đối tượng chỉ vì thấy có một ngoại lệ trong văn bản WCAG. Nếu có thể, ưu tiên giải pháp chống lạm dụng không ép người dùng giải đố; nếu cần thử thách, phải có phương án thực sự dễ tiếp cận và được kiểm thử.

### 4.2. Nhận dạng nội dung phi văn bản do người dùng cung cấp

Ví dụ: website yêu cầu người dùng nhận ra **một trong những ảnh họ đã tải lên trước đó**. Ở mức AA, tình huống có thể thuộc ngoại lệ **Personal Content** nếu đúng điều kiện của tiêu chí.

Nhưng việc người dùng tự tải ảnh **không đảm bảo** họ nhìn được ảnh, nhớ được nội dung, hay nhận biết được ảnh sau khi bị cắt/cải biến. Ngoại lệ của một tiêu chí không xóa bỏ các yêu cầu WCAG khác. Với mục tiêu mức AAA, không nên dựa vào ngoại lệ này như đường đáp ứng.

### 4.3. Phép tính và câu hỏi bí mật

```text
Giải: 8 + 5 = ?
Tên người bạn thân nhất lúc học lớp 1 là gì?
Gõ ký tự thứ 2, 4, 6 trong mật khẩu:
```

Các yêu cầu này liên quan đến **tính toán, ghi nhớ hoặc thao tác với chuỗi**. Không tự thuộc ngoại lệ Object Recognition hay Personal Content nêu trên. Nếu trở thành điều kiện bắt buộc, cần **phương thức thay thế** hoặc **cơ chế hỗ trợ** đáp ứng đúng tiêu chí; trong nhiều trường hợp, giải pháp tốt hơn là loại bỏ kiểu câu hỏi đó khỏi luồng.

## 5. Ra quyết định theo “đường xác thực khả dụng”

Một cách thiết kế dễ áp dụng là xem từng bước bằng cây quyết định:

```mermaid
flowchart TD
  A["Bước xác thực đang thiết kế"] --> B{"Có bắt người dùng ghi nhớ, chép lại, thao tác thông tin hoặc giải đố?"}
  B -->|Không| C["Vẫn kiểm thử nhãn, bàn phím, lỗi và an ninh"]
  B -->|Có| D{"Có phương pháp xác thực khác không cần bài kiểm tra nhận thức?"}
  D -->|Có| E["Kiểm thử toàn bộ đường thay thế"]
  D -->|Không| F{"Có cơ chế hỗ trợ hoàn thành bài kiểm tra?"}
  F -->|Có| G["Kiểm thử công cụ hỗ trợ, dán, tự điền thực tế"]
  F -->|Không| H["Xem lại thiết kế; nếu đánh giá AA, kiểm tra ngoại lệ hẹp"]
  H --> I["Đừng quên yêu cầu WCAG khác và mức AAA nếu áp dụng"]
  E --> C
  G --> C
```

**Không đánh giá chỉ bằng nhãn công nghệ.** “Dùng OTP”, “Dùng AI CAPTCHA” hoặc “Dùng passkey” chưa đủ để kết luận dễ tiếp cận; câu hỏi cần trả lời là **người dùng thực sự phải làm gì** và **điều gì xảy ra nếu họ không thể làm cách đó**.

### 5.1. Ma trận lựa chọn theo mức độ phụ thuộc vào nhận thức

| Phương thức | Rào cản có thể gặp | Cách làm giảm rào cản |
| --- | --- | --- |
| Mật khẩu | Phải nhớ chuỗi hoặc nhập lại nhiều lần. | Cho trình quản lý mật khẩu, tự điền và dán; có phương thức khác. |
| Passkey/WebAuthn | Thiết bị, tài khoản nền tảng hoặc bước xác minh cục bộ không khả dụng. | Hỗ trợ nhiều thiết bị/phương án khôi phục; hướng dẫn không dựa vào một thiết bị duy nhất. |
| Liên kết xác thực qua email | Không truy cập được hộp thư, liên kết hết hạn, thiết bị khác. | Hiển thị thời hạn, gửi lại và lựa chọn khác; kiểm thử đầy đủ cả đường email. |
| OTP qua SMS/email/ứng dụng | Phải đọc và chép mã, có thể hạn thời gian. | Cho dán, tự điền `one-time-code`, mã có độ dài vừa phải, hỗ trợ gửi lại và phương án khác. |
| CAPTCHA giải toán | Buộc tính toán. | Loại bỏ nếu có thể; dùng phương pháp chống lạm dụng và xác thực khác. |
| CAPTCHA hình ảnh | Khó nhìn, nhận dạng ảnh, thao tác focus. | Dù có ngoại lệ hẹp ở AA, vẫn cần kiểm tra các WCAG khác và có giải pháp truy cập được. |
| Câu hỏi bí mật | Phải nhớ chi tiết quá khứ, câu trả lời có thể không ổn định. | Không dùng làm phương thức khôi phục duy nhất; thiết kế xác minh thay thế. |

## 6. Mật khẩu: đừng bắt người dùng tự ghi nhớ

Một biểu mẫu đăng nhập cơ bản có thể được viết bằng HTML ngữ nghĩa:

```html
<form action="/dang-nhap" method="post">
  <div>
    <label for="login-id">Email hoặc tên tài khoản</label>
    <input
      id="login-id"
      name="username"
      type="text"
      autocomplete="username"
      required>
  </div>

  <div>
    <label for="login-password">Mật khẩu</label>
    <input
      id="login-password"
      name="password"
      type="password"
      autocomplete="current-password"
      required>
  </div>

  <button type="submit">Đăng nhập</button>
</form>
```

Những quyết định có ích:

- `label` rõ và `for` khớp `id`, giúp người dùng biết trường cần nhập.
- `name` ổn định, phù hợp backend, để trình duyệt gửi đúng entry.
- `autocomplete="username"` và `autocomplete="current-password"` cung cấp **ý nghĩa trường** cho tính năng tự điền và trình quản lý mật khẩu.
- Không có đoạn JavaScript ngăn thao tác **dán**.
- `button type="submit"` cho phép gửi bằng bàn phím và cơ chế HTML khi JavaScript không chạy.
- Form dùng POST và cần được phục vụ qua **HTTPS**, nhưng POST/HTTPS không thay xác thực, chống CSRF hoặc xử lý an toàn phía server.

**Lưu ý:** Các token `autocomplete` là gợi ý ngữ nghĩa, **không phải mệnh lệnh buộc mọi trình quản lý mật khẩu tự điền**. Hiệu quả phụ thuộc trình duyệt, thiết bị, quyền người dùng và cấu trúc thực tế. Cần thử với những công cụ phổ biến trong môi trường mục tiêu.

### 6.1. Không chặn dán mật khẩu

Đoạn JavaScript sau là một **phản ví dụ**:

```js
// KHÔNG NÊN: ngăn người dùng dán mật khẩu.
const passwordInput = document.querySelector("#login-password");
passwordInput.addEventListener("paste", (event) => {
  event.preventDefault();
});
```

Việc chặn dán buộc người dùng **gõ lại** hoặc **nhớ** mật khẩu, làm mất cơ chế hỗ trợ của trình quản lý mật khẩu và còn có thể khuyến khích mật khẩu yếu, dễ nhập. Cũng tránh những biện pháp tự chế như vô hiệu menu ngữ cảnh, xóa giá trị khi mất focus, chặn phím tắt dán hoặc đổi tên/id trường ngẫu nhiên để “chống autofill”.

**Cách đúng:** Không đặt handler chặn dán. Nếu ứng dụng có lý do kiểm tra rủi ro sau khi đăng nhập, hãy thực hiện bằng kiểm tra ở server hoặc một phương thức xác minh bổ sung có thể tiếp cận, không gây cản trở không cần thiết cho thao tác nhập.

### 6.2. Đừng ép nhập mật khẩu nhiều lần để “xác nhận”

Khi tạo tài khoản, có thể có yêu cầu xác nhận mật khẩu. Nhưng nếu cần hai trường, **cả hai phải cho dán và tự điền**, với token `autocomplete="new-password"` phù hợp. Đừng cố chặn copy/paste giữa hai trường:

```html
<label for="new-password">Mật khẩu mới</label>
<input id="new-password" name="new_password"
       type="password" autocomplete="new-password" required>

<label for="confirm-password">Nhập lại mật khẩu mới</label>
<input id="confirm-password" name="confirm_password"
       type="password" autocomplete="new-password" required>
```

Với thiết kế hiện đại, còn nên đánh giá xem việc yêu cầu nhập hai lần có thực sự cần không; có thể dùng nút **Hiện mật khẩu** và thông báo rõ về độ mạnh theo cách không gây cản trở. Dù chọn mô hình nào, không để người dùng mắc kẹt vì không được dán.

### 6.3. Hiện mật khẩu là lựa chọn tăng cường

Một nút cho phép chuyển giữa hiển thị và che ký tự có thể giúp người dùng **kiểm tra lỗi gõ** mà không phải nhớ chuỗi nhiều lần. Nút ấy cần:

- Có `type="button"` để không gửi form ngoài ý muốn.
- Có tên truy cập rõ: “Hiện mật khẩu” hoặc “Ẩn mật khẩu”.
- Kích hoạt được bằng Enter/Space.
- Không tự bật hiển thị trong môi trường đông người.
- Không thay đổi nội dung mật khẩu hoặc xóa giá trị khi chuyển trạng thái.

Một mẫu JavaScript được trình bày ở phần ví dụ hoàn chỉnh. Đừng coi nút hiện mật khẩu là **phương án thay thế duy nhất** cho phép người dùng dán hoặc dùng trình quản lý mật khẩu.

## 7. Passkey/WebAuthn: một phương án xác thực không cần ghi nhớ mật khẩu

**Passkey** thường dựa trên Web Authentication (WebAuthn) và cơ chế xác minh người dùng do thiết bị/nền tảng cung cấp, có thể sử dụng vân tay, khuôn mặt, PIN thiết bị hoặc phương thức khác theo môi trường. Đối với nhiều người, passkey giảm nhu cầu **ghi nhớ một chuỗi mật khẩu riêng của website**.

Điểm quan trọng:

1. Website phải triển khai **WebAuthn ở cả phía client và server**, bao gồm challenge, xác thực origin/RP ID, kiểm tra chữ ký và các yêu cầu bảo mật liên quan.
2. Passkey không tự hoạt động chỉ vì có một nút ghi “Đăng nhập bằng passkey”.
3. Nếu người dùng không có passkey trên thiết bị, mất thiết bị hoặc không thể dùng phương thức xác minh cục bộ, ứng dụng cần có **đường đăng nhập/khôi phục khác** phù hợp.
4. Một phương thức có passkey vẫn có thể tạo rào cản nếu quy trình đăng ký passkey ban đầu buộc giải CAPTCHA toán học hoặc hỏi câu hỏi bí mật mà không có cách khác.
5. Trình duyệt, nền tảng và phương thức xác minh thiết bị khác nhau; phải kiểm thử trên các môi trường mục tiêu.

### 7.1. Chỉ dẫn ngữ nghĩa trong trang

```html
<section aria-labelledby="login-options-title">
  <h2 id="login-options-title">Chọn cách đăng nhập</h2>

  <p>
    <a href="/dang-nhap/passkey">
      Tiếp tục bằng passkey trên thiết bị được hỗ trợ
    </a>
  </p>
  <p>
    <a href="/dang-nhap/mat-khau">
      Đăng nhập bằng mật khẩu với trình quản lý mật khẩu
    </a>
  </p>
  <p>
    <a href="/tai-khoan/khoi-phuc">
      Không truy cập được các phương thức trên?
    </a>
  </p>
</section>
```

Các đường dẫn trên là **route minh họa**, không tự triển khai WebAuthn. Nếu route `/dang-nhap/passkey` dẫn đến một trang có JavaScript thực hiện WebAuthn, trang ấy cần có hướng dẫn rõ, xử lý hủy/không hỗ trợ và liên kết quay lại. Khi JavaScript bị lỗi, phương án đăng nhập bằng mật khẩu hoặc quy trình khôi phục **không được biến mất**.

### 7.2. Đừng nhầm passkey với bắt buộc dùng sinh trắc học

Một thiết bị có thể dùng PIN hoặc phương thức xác minh khác. Website không nên khẳng định “passkey luôn dùng vân tay” hay yêu cầu mọi người cung cấp dữ liệu sinh trắc học cho chính website. Việc xác minh của passkey thường diễn ra qua nền tảng/xác thực thiết bị, không có nghĩa website nhận ảnh dấu vân tay hoặc khuôn mặt.

Khi tổ chức muốn đạt mức AA/AAA, cần xem **thao tác thực tế** của thiết bị và đường thay thế, không chỉ suy từ tên phương thức.

## 8. Liên kết đăng nhập qua email: tránh bắt nhập lại mã nếu không cần

Một dịch vụ có thể gửi **liên kết xác thực một lần** đến email đã đăng ký. Người dùng mở thư và kích hoạt liên kết, thay vì phải nhớ mật khẩu hoặc chép mã vào form.

```html
<section aria-labelledby="email-login-title">
  <h2 id="email-login-title">Nhận liên kết đăng nhập</h2>

  <form action="/dang-nhap/gui-lien-ket" method="post">
    <label for="magic-email">Địa chỉ email của tài khoản</label>
    <input
      id="magic-email"
      name="email"
      type="email"
      autocomplete="username"
      required>

    <button type="submit">Gửi liên kết đăng nhập</button>
  </form>

  <p>
    Khi nhận được thư, mở liên kết trên thiết bị phù hợp.
    Nếu không thể dùng cách này,
    <a href="/dang-nhap/mat-khau">chọn đăng nhập bằng mật khẩu</a>.
  </p>
</section>
```

Điểm cần thiết kế phía server:

- Token/link phải **khó đoán, có hạn dùng và cơ chế ngăn dùng lại** theo chính sách an toàn.
- Không xác nhận công khai một địa chỉ có tồn tại trong hệ thống nếu việc đó gây rủi ro lộ tài khoản; cân nhắc thông báo phản hồi trung tính.
- Giới hạn tốc độ gửi, tránh lạm dụng và tránh phát tán thông tin nhạy cảm trong URL/log.
- Có khả năng xử lý liên kết hết hạn và gửi lại, thay vì một thông báo “Lỗi” không có hướng dẫn.
- Xử lý chuyển thiết bị và trình duyệt một cách có chủ đích; không giả định ai cũng đọc email trên cùng thiết bị.

**Rào cản còn lại:** Nếu người dùng không vào được hộp thư, việc “gửi liên kết” không phải phương án giúp họ hoàn thành đăng nhập. Thậm chí truy cập email có thể yêu cầu thêm một bước nhận thức. Vì vậy, cần kiểm tra **đường đầy đủ** và phương án khôi phục.

## 9. OTP: hỗ trợ dán và tự điền mã

Một số dịch vụ vẫn cần **mã xác thực dùng một lần (OTP)**. Nếu người dùng phải nhớ và chép lại sáu ký tự trong thời gian ngắn, quy trình có thể tạo bài kiểm tra nhận thức. Một cơ chế hỗ trợ phổ biến là **dán hoặc tự điền mã**, cùng lựa chọn khác khi cần.

```html
<form action="/xac-minh/ma" method="post">
  <label for="one-time-code">Mã xác minh 6 chữ số</label>
  <input
    id="one-time-code"
    name="code"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    minlength="6"
    maxlength="6"
    aria-describedby="code-help"
    required>

  <p id="code-help">
    Bạn có thể dán toàn bộ mã hoặc sử dụng chức năng tự điền
    nếu thiết bị hỗ trợ. Mã chỉ có hiệu lực trong thời gian
    ghi trên thông báo xác minh.
  </p>

  <button type="submit">Xác minh mã</button>
</form>

<p>
  Không thể nhập mã?
  <a href="/xac-minh/cach-khac">Chọn cách xác minh khác</a>.
</p>
```

Tại sao dùng `type="text"` thay vì `number`?

- OTP là **một chuỗi định danh**, không phải số dùng để tính toán.
- Chuỗi có thể bắt đầu bằng `0`; nhập kiểu số dễ gây nhầm về ý nghĩa và về bước/giới hạn số.
- `inputmode="numeric"` gợi ý bàn phím số trên thiết bị hỗ trợ mà **không đổi loại dữ liệu thành số**.
- `autocomplete="one-time-code"` cho trình duyệt/nền tảng biết mục đích của trường, hỗ trợ tự điền ở môi trường có tính năng đó.
- `pattern="[0-9]{6}"` kiểm tra cú pháp sáu chữ số, nhưng **không chứng minh mã đúng hoặc còn hạn**; server phải xác minh.

### 9.1. Một ô dễ hỗ trợ dán hơn sáu ô rời

Tránh tự tạo sáu input riêng mà mỗi ô chỉ nhận một số, tự di chuyển focus và chặn dán. Thiết kế đó có thể khiến người dùng khó chỉnh sửa, khó dán cả mã, công nghệ hỗ trợ khó đọc và việc nhập tự động không hoạt động.

Nếu sản phẩm yêu cầu giao diện sáu “ô” trực quan, vẫn có thể dùng **một input thật** với CSS bố cục trang trí, nhưng đừng tạo sáu điểm focus không cần thiết hoặc chia tách chuỗi OTP thành nhiều trường vô cớ. Kiểm thử khi paste, dùng trình quản lý mật khẩu, trình đọc màn hình và sửa sai.

### 9.2. Không chặn dán “để chống gian lận”

```js
// Phản ví dụ: không dùng trong sản phẩm.
document.querySelector("#one-time-code")
  .addEventListener("paste", (event) => event.preventDefault());
```

Chặn dán không ngăn một người có quyền kiểm soát client gửi một request khác, nhưng lại làm người dùng khó sử dụng cơ chế hỗ trợ. Kiểm tra OTP ở **server** theo thời hạn, số lần thử, phiên và chính sách chống lạm dụng mới là lớp bảo vệ quan trọng.

### 9.3. Nếu mã đến thiết bị khác?

Tự điền OTP phụ thuộc thiết bị, hệ điều hành và kênh chuyển mã; không phải luôn hoạt động khi mã đến điện thoại khác với máy tính đang đăng nhập. Có thể cho người dùng:

- Dán mã từ nguồn đọc được nếu họ có cách chuyển nội dung phù hợp.
- Dùng ứng dụng xác thực có hỗ trợ sao chép mã.
- Chọn phương thức thay thế như passkey, liên kết xác thực hoặc quy trình khác.
- Yêu cầu gửi lại mã với thời gian chờ hợp lý và thông báo dễ hiểu.

Đừng hứa rằng chỉ thêm `autocomplete="one-time-code"` là **mọi người** không còn phải ghi nhớ hoặc chép mã. Tiêu chí phải được đánh giá theo **khả năng thực tế của đường xác thực**.

## 10. CAPTCHA: chống lạm dụng mà không khóa người dùng sau bài giải đố

CAPTCHA thường được thêm vào trang đăng nhập, đăng ký hoặc khôi phục mật khẩu để hạn chế bot. Tuy nhiên, nhiều CAPTCHA trực tiếp đặt **bài kiểm tra nhận thức** trước một tác vụ.

### 10.1. Những kiểu CAPTCHA nên nhận diện

| Mẫu CAPTCHA | Rào cản | Giải pháp cần cân nhắc |
| --- | --- | --- |
| Gõ chữ từ ảnh méo | Nhận diện và chép lại ký tự; khó với người thị lực/nhận thức khác nhau. | Đừng dùng làm con đường duy nhất; dùng kiểm soát chống lạm dụng ít tương tác hoặc cách khác. |
| Giải toán đơn giản | Phải thực hiện phép tính. | Không ép giải toán nếu không có cơ chế/đường khác. |
| Chọn đối tượng trong ảnh | Phải nhận dạng đối tượng và thao tác thị giác. | Ngoại lệ hẹp ở AA không giải quyết mọi yêu cầu trợ năng; xem phần 4. |
| Nghe âm thanh méo rồi gõ từ | Cần nghe, ghi nhớ, chép lại nhanh. | Không coi bản audio tự động là giải pháp cho mọi người. |
| Bài chọn hình có liên quan cá nhân | Nhận dạng nội dung phi văn bản từng cung cấp. | Cân nhắc ngoại lệ hẹp ở AA, nhưng vẫn phải kiểm tra cách thay thế và AAA. |
| Kiểm tra bot nền không yêu cầu giải đố | Có thể ít đòi hỏi nhận thức hơn. | Kiểm tra riêng rủi ro quyền riêng tư, sai lệch và trường hợp bị chặn nhầm. |

**Không đánh đồng “có CAPTCHA âm thanh” với “có phương án không dùng nhận thức”.** Một CAPTCHA âm thanh vẫn có thể yêu cầu nghe và chép nội dung bị nhiễu, khó với người khiếm thính hoặc gặp khó khăn chú ý/nhớ ngắn hạn.

### 10.2. Các biện pháp chống lạm dụng thay thế

Khi có thể, dùng các biện pháp phía server để giảm nhu cầu thử thách người dùng:

1. Giới hạn tốc độ yêu cầu (*rate limiting*) theo các tín hiệu phù hợp.
2. Kiểm tra hành vi gửi trùng, tần suất và nguy cơ lạm dụng.
3. Bảo vệ endpoint bằng xác thực phiên, CSRF khi áp dụng, kiểm soát quyền và giám sát.
4. Dùng tín hiệu rủi ro và xác thực nâng cao **một cách có tỷ lệ**, tránh biến mỗi lần đăng nhập thành thử thách mới.
5. Cung cấp đường xử lý khi một người dùng hợp lệ bị đánh dấu nhầm: lựa chọn xác thực khác hoặc liên hệ hỗ trợ phù hợp.

Những biện pháp này cần thiết kế và kiểm chứng bảo mật; không có “thủ thuật HTML” duy nhất loại hết bot. Mục tiêu là **không đẩy gánh nặng chống lạm dụng sang một bài kiểm tra không tiếp cận được**.

## 11. Thông báo lỗi: rõ ràng, có thể sửa và không làm lộ dữ liệu

Xác thực thất bại là tình huống bình thường: nhập sai mật khẩu, mã hết hạn, tài khoản chưa có passkey, giới hạn thử lại hoặc server tạm bận. Thông báo phải giúp người dùng **biết bước tiếp theo**, không bắt họ suy đoán.

### 11.1. Lỗi nhập liệu so với lỗi xác thực

| Trường hợp | Thuộc về đâu? | Thông điệp thích hợp |
| --- | --- | --- |
| Email trống và `required` | Constraint validation HTML. | “Nhập email trước khi tiếp tục.” |
| Email không đúng cú pháp | `typeMismatch` ở trình duyệt. | “Kiểm tra định dạng địa chỉ email.” |
| Mật khẩu không đúng | Xác thực ở server. | “Thông tin đăng nhập chưa chính xác. Hãy kiểm tra và thử lại hoặc chọn cách khác.” |
| OTP hết hạn | Kiểm tra bảo mật ở server. | “Mã đã hết hạn. Yêu cầu mã mới hoặc chọn cách xác minh khác.” |
| Không có passkey | Khả năng dùng phương thức. | “Không tìm thấy passkey phù hợp trên thiết bị này. Chọn cách đăng nhập khác.” |
| Tài khoản bị giới hạn tạm thời | Chính sách chống lạm dụng. | Giải thích hướng xử lý, cách liên hệ và khi nào có thể thử lại nếu công bố được. |

Thông báo đăng nhập thất bại không nên tùy tiện tiết lộ “email này đã tồn tại” hay “mật khẩu đúng nhưng tài khoản bị khóa” nếu điều đó tạo rủi ro dò tài khoản; cân bằng giữa **thông điệp hữu ích** và **không tiết lộ trạng thái nhạy cảm** theo mô hình bảo mật.

### 11.2. Ví dụ lỗi trả từ server bằng HTML

```html
<main>
  <h1>Đăng nhập</h1>

  <div role="alert" id="login-error">
    <p>
      Không thể đăng nhập bằng thông tin vừa cung cấp.
      Hãy kiểm tra lại hoặc chọn cách đăng nhập khác.
    </p>
  </div>

  <form action="/dang-nhap" method="post">
    <p>
      <label for="login-user">Email hoặc tên tài khoản</label>
      <input id="login-user"
             name="username"
             autocomplete="username"
             aria-describedby="login-error"
             required>
    </p>

    <p>
      <label for="login-pass">Mật khẩu</label>
      <input id="login-pass"
             name="password"
             type="password"
             autocomplete="current-password"
             aria-describedby="login-error"
             required>
    </p>

    <button type="submit">Thử đăng nhập lại</button>
  </form>

  <p><a href="/dang-nhap/passkey">Dùng passkey</a></p>
  <p><a href="/tai-khoan/khoi-phuc">Khôi phục quyền truy cập</a></p>
</main>
```

Trong ví dụ, lỗi được render **trong phản hồi HTML của server**. Nội dung có `role="alert"` có thể hữu ích khi lỗi được đưa vào DOM một cách động; khi toàn bộ trang vừa tải lại, việc công bố phụ thuộc công nghệ hỗ trợ. Để chắc chắn, đặt thông báo lỗi ngay sau heading hoặc có liên kết tóm tắt đến lỗi, và kiểm tra luồng focus/đọc bằng trình đọc màn hình. Tránh tự động đưa focus đến một vùng bất ngờ sau mỗi ký tự nhập.

**Đừng điền lại mật khẩu vào thuộc tính `value` khi form lỗi.** Một số thông tin không nhạy cảm như tên tài khoản có thể được giữ lại nếu phù hợp, nhưng dữ liệu nhạy cảm không nên bị phản chiếu vào HTML hoặc log chỉ để tiết kiệm thao tác.

## 12. Cách viết HTML giúp trình duyệt và công nghệ hỗ trợ xác định trường

Thuộc tính HTML không “bật” toàn bộ trợ năng chỉ với một dòng, nhưng sử dụng đúng phần tử gốc giảm nhiều rào cản.

### 12.1. Nhãn và thuộc tính tự điền

```html
<label for="account-email">Email đăng nhập</label>
<input
  id="account-email"
  name="email"
  type="email"
  autocomplete="username"
  inputmode="email"
  required>

<label for="account-password">Mật khẩu hiện tại</label>
<input
  id="account-password"
  name="password"
  type="password"
  autocomplete="current-password"
  required>
```

Nếu email chính là định danh đăng nhập, `autocomplete="username"` vẫn là cách biểu đạt mục đích phù hợp; `type="email"` và `inputmode="email"` mô tả định dạng/gợi ý bàn phím. Trên trang đổi mật khẩu, trường **mật khẩu mới** có thể dùng `autocomplete="new-password"`. Với mã một lần, dùng `autocomplete="one-time-code"`.

Không thay `label` bằng `placeholder`. Placeholder có thể biến mất khi nhập, độ tương phản kém và không phải một thay thế đáng tin cậy cho nhãn.

### 12.2. Nút và liên kết đúng mục đích

```html
<!-- Kích hoạt gửi biểu mẫu. -->
<button type="submit">Đăng nhập</button>

<!-- Điều hướng tới phương thức khác. -->
<a href="/dang-nhap/passkey">Đăng nhập bằng passkey</a>

<!-- Hành động tại chỗ, cần script nếu tùy biến. -->
<button type="button" id="show-password">Hiện mật khẩu</button>
```

Không dùng `<div onclick="...">` thay cho những phần tử trên. Một phần tử trông giống nút chưa chắc nhận focus, hỗ trợ Enter/Space hoặc có tên truy cập phù hợp.

### 12.3. Đừng thay đổi thứ tự DOM chỉ vì bố cục CSS

Thứ tự trình bày nên hợp lý:

1. Heading nêu tên tác vụ.
2. Hướng dẫn ngắn và nội dung lỗi nếu có.
3. Các trường có nhãn.
4. Nút gửi.
5. Những **phương thức xác thực khác** và đường khôi phục.

Nếu lựa chọn thay thế là cách quan trọng để vượt rào cản nhận thức, không giấu nó sâu trong menu chỉ xuất hiện sau khi người dùng giải CAPTCHA. Đặt nó **gần form** với nhãn rõ nghĩa.

### 12.4. Thông báo trạng thái không nên chỉ là màu

Nếu backend từ chối OTP, đừng chỉ đổi viền trường thành đỏ. Hãy nêu:

```html
<label for="verification-code">Mã xác minh</label>
<input
  id="verification-code"
  name="code"
  autocomplete="one-time-code"
  aria-invalid="true"
  aria-describedby="code-error">

<p id="code-error">
  Mã không hợp lệ hoặc đã hết hạn.
  Hãy kiểm tra, yêu cầu mã mới hoặc chọn cách xác minh khác.
</p>
```

`aria-invalid="true"` phù hợp khi ứng dụng **đã xác định** trường có lỗi. Khi người dùng sửa hoặc trang render lại trạng thái hợp lệ, cần cập nhật/xóa thông báo cũ. Không dùng ARIA để thay validation thật hoặc thay `label`.

## 13. Một ví dụ HTML hoàn chỉnh: đăng nhập với nhiều đường truy cập

Giả định website học tập có các route:

| Route | Mục đích | Điều kiện triển khai ngoài HTML |
| --- | --- | --- |
| `POST /dang-nhap` | Xác thực bằng định danh và mật khẩu. | Backend xác thực, quản lý phiên, giới hạn lạm dụng và bảo vệ request. |
| `GET /dang-nhap/passkey` | Trang bắt đầu luồng passkey. | WebAuthn client/server và xử lý thiết bị không hỗ trợ. |
| `GET /dang-nhap/lien-ket` | Trang yêu cầu gửi liên kết email. | Phát token an toàn, xác minh link và quản lý thời hạn. |
| `GET /tai-khoan/khoi-phuc` | Hướng dẫn khôi phục khi các cách khác không dùng được. | Quy trình xác minh thay thế an toàn và dễ tiếp cận. |

**Các route là giả định của ví dụ**, không được tự tạo bởi HTML. Bản dưới đây ưu tiên một form gốc hoạt động khi JavaScript tắt; những phương pháp khác là liên kết điều hướng rõ ràng.

### 13.1. Mã HTML của trang

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng nhập — Học Web</title>
    <style>
      body {
        max-width: 42rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }
      .field {
        margin-block: 1rem;
      }
      .field label {
        display: block;
        font-weight: 600;
      }
      .field input {
        display: block;
        width: min(100%, 26rem);
        box-sizing: border-box;
        padding: 0.6rem;
        font: inherit;
      }
      a:focus-visible,
      button:focus-visible,
      input:focus-visible {
        outline: 3px solid #174ea6;
        outline-offset: 3px;
      }
      .options {
        margin-block: 1.5rem;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Đăng nhập vào Học Web</h1>
      <p>
        Bạn có thể dùng trình quản lý mật khẩu,
        dán thông tin đăng nhập hoặc chọn cách đăng nhập khác.
      </p>

      <form action="/dang-nhap" method="post">
        <!-- Ứng dụng thực cần cơ chế chống CSRF phù hợp nếu cần. -->

        <div class="field">
          <label for="username">Email hoặc tên tài khoản</label>
          <input
            id="username"
            name="username"
            type="text"
            autocomplete="username"
            autocapitalize="none"
            required>
        </div>

        <div class="field">
          <label for="password">Mật khẩu</label>
          <input
            id="password"
            name="password"
            type="password"
            autocomplete="current-password"
            required>
          <button id="show-password"
                  type="button"
                  hidden>
            Hiện mật khẩu
          </button>
        </div>

        <button type="submit">Đăng nhập</button>
      </form>

      <section class="options" aria-labelledby="other-login">
        <h2 id="other-login">Những cách đăng nhập khác</h2>
        <ul>
          <li>
            <a href="/dang-nhap/passkey">
              Dùng passkey trên thiết bị được hỗ trợ
            </a>
          </li>
          <li>
            <a href="/dang-nhap/lien-ket">
              Nhận liên kết đăng nhập qua email
            </a>
          </li>
          <li>
            <a href="/tai-khoan/khoi-phuc">
              Không truy cập được tài khoản?
            </a>
          </li>
        </ul>
      </section>
    </main>

    <script>
      // Tăng cường tùy chọn. Khi script không chạy,
      // nút vẫn hidden và form đăng nhập dùng được.
      const password = document.querySelector("#password");
      const toggle = document.querySelector("#show-password");

      toggle.addEventListener("click", () => {
        const willShow = password.type === "password";
        password.type = willShow ? "text" : "password";
        toggle.textContent = willShow
          ? "Ẩn mật khẩu"
          : "Hiện mật khẩu";
      });
      toggle.hidden = false;
    </script>
  </body>
</html>
```

### 13.2. Phân tích các quyết định

1. Form có `action`/`method` và nút submit thật nên có đường gửi HTML cơ bản, **không đợi JavaScript**.
2. `autocomplete="username"` và `autocomplete="current-password"` giúp trình duyệt nhận diện trường để hỗ trợ tự điền.
3. Không có `onpaste="return false"`, `oncopy` chặn người dùng hoặc thủ thuật xóa mật khẩu đã nhập.
4. Nút Hiện mật khẩu **mặc định `hidden`** nên sẽ không xuất hiện khi script không chạy; script chỉ hiện nút sau khi đã gắn xử lý.
5. Nút chuyển kiểu input nhưng không thay đổi giá trị và không tự gửi form; tên nút thay đổi theo hành động tiếp theo.
6. Các cách đăng nhập khác là **`a[href]` ở ngoài form**, có thể kích hoạt bằng Tab/Enter và không bị khóa sau nút “Đăng nhập” thành công.
7. CSS cung cấp focus nhìn thấy; khi CSS không tải, nhãn, trường, nút và liên kết vẫn có cấu trúc theo HTML.
8. Không điền sẵn `password[value]` và không ghi giá trị mật khẩu vào Console, DOM khác hoặc URL.

### 13.3. Những gì ví dụ chưa triển khai

Mẫu chưa bao gồm backend thực, CSRF token, xác minh email, WebAuthn, giới hạn tốc độ, khóa đăng nhập an toàn, phục hồi phiên và phản hồi lỗi. **Không được đưa mẫu nguyên trạng vào sản phẩm và coi là một hệ thống đăng nhập hoàn chỉnh.**

Đặc biệt, một đường passkey giả định không chứng minh 3.3.8/3.3.9 được đáp ứng nếu trang passkey không có quy trình hợp lệ. Cần xây dựng và kiểm thử **tất cả các endpoint**, phương thức và hành trình thực tế.

## 14. Xác thực nhiều bước và khôi phục tài khoản

Một luồng có nhiều yếu tố thường tăng khả năng bảo vệ, nhưng cũng tăng số điểm có thể gây cản trở.

### 14.1. Đánh giá từng bước trong MFA

Ví dụ:

```text
Bước 1: Tên tài khoản + mật khẩu
  ├─ Cho dán và trình quản lý mật khẩu: có cơ chế hỗ trợ.
  └─ Chặn dán: có thể tạo rào cản nhận thức.

Bước 2: Nhận mã xác minh
  ├─ Cho dán/tự điền và có lựa chọn khác: giảm rào cản.
  └─ Chỉ bắt nhớ 6 chữ số rồi gõ lại: có nguy cơ không đáp ứng.

Bước 3: Đăng nhập thành công
  └─ Có đường quay lại/khôi phục nếu phương thức lỗi.
```

Nếu bước 1 đạt nhưng bước 2 chỉ chấp nhận chép tay trong vòng 15 giây, đừng đánh dấu “đạt WCAG 2.2” dựa trên màn hình mật khẩu. **Mọi bước bắt buộc trong hành trình xác thực phải được xem xét.**

### 14.2. Khôi phục khi mất thiết bị

Phương án khôi phục hợp lý có thể gồm:

- Sử dụng passkey khác đã đăng ký và còn truy cập được.
- Dùng liên kết xác thực qua email nếu email còn khả dụng.
- Dùng mã khôi phục được lưu an toàn, với **cơ chế dán hoặc trình quản lý** phù hợp.
- Liên hệ bộ phận hỗ trợ qua quy trình xác minh danh tính hợp lệ, không phụ thuộc những câu hỏi nhớ lại quá khứ.

Không có nghĩa “chỉ cần số điện thoại hỗ trợ” là đã có phương án thay thế hợp lệ. Kênh hỗ trợ cũng có thể yêu cầu nhớ mã khách hàng hoặc nói thông tin cá nhân mà người dùng không thể nhớ. **Xác nhận quy trình hỗ trợ thực tế** và cách nó đáp ứng tiêu chí nhận thức.

### 14.3. Xác thực lại trước thao tác nhạy cảm

Đổi email, xem thông tin nhạy cảm hoặc thanh toán có thể cần xác thực lại. Đừng ép người dùng **nhớ mật khẩu hiện tại** nếu sản phẩm có thể cung cấp phương thức xác minh mạnh khác như passkey. Nếu yêu cầu mật khẩu, giữ hỗ trợ tự điền và dán; nếu có OTP, giữ cơ chế hỗ trợ/đường thay thế.

Phương thức được dùng ở bước xác thực lại vẫn phải đáp ứng **chính sách bảo mật** của thao tác; không mặc nhiên hạ mức bảo vệ chỉ để bỏ một thử thách.

## 15. Thời hạn, số lần thử và thông báo tiến trình

Nhiều luồng xác thực có thời hạn do chính sách bảo mật. Việc giới hạn thời gian có thể gây khó khăn cho người cần đọc chậm, dùng công nghệ hỗ trợ hoặc chuyển thiết bị.

Một thiết kế tốt cần:

1. Nêu thời hạn theo cách **dễ hiểu**, không giấu trong chỉ báo chạy vòng không có chữ.
2. Có cách **gửi lại mã** nếu hết hạn, với giới hạn hợp lý để chống lạm dụng.
3. Tránh xóa mọi dữ liệu đã nhập không nhạy cảm khi người dùng yêu cầu gửi lại.
4. Không ép người dùng giải thêm bài toán hoặc CAPTCHA không thể tiếp cận chỉ vì thao tác chậm.
5. Có hướng dẫn nếu tài khoản bị giới hạn do thử sai nhiều lần.
6. Khi áp dụng thời hạn phiên, cân nhắc những yêu cầu WCAG liên quan đến **điều chỉnh giới hạn thời gian**, cùng ngoại lệ và đặc điểm bảo mật thực tế.

Ví dụ thông báo có đường đi tiếp:

```html
<section aria-labelledby="expired-title">
  <h2 id="expired-title">Mã xác minh đã hết hạn</h2>
  <p>
    Bạn có thể yêu cầu mã mới hoặc chọn một phương thức
    xác thực không cần nhập mã.
  </p>

  <p>
    <a href="/xac-minh/gui-lai">
      Hướng dẫn yêu cầu mã mới
    </a>
  </p>
  <p>
    <a href="/xac-minh/cach-khac">
      Chọn cách xác minh khác
    </a>
  </p>
</section>
```

Trong ứng dụng thật, nếu “Gửi lại mã” **làm thay đổi trạng thái hoặc kích hoạt gửi email/SMS**, nên triển khai bằng **form POST với nút submit** và bảo vệ server phù hợp; liên kết GET ở trên chỉ minh họa đường điều hướng tới trang hướng dẫn, **không nên dùng GET làm hành động gửi mã gây tác động**.

## 16. Những tiêu chí WCAG liên quan khác

**3.3.8/3.3.9 không đứng độc lập.** Một luồng có lựa chọn passkey nhưng nút không dùng được bằng bàn phím vẫn có thể không tiếp cận được.

| Tiêu chí hoặc nhóm yêu cầu | Liên hệ với luồng xác thực |
| --- | --- |
| **1.3.5 Identify Input Purpose (AA)** | Xác định ý nghĩa của trường nhập thông tin về người dùng; dùng `autocomplete` đúng ngữ cảnh hỗ trợ tự điền. |
| **2.1.1 Keyboard (A)** | Đăng nhập, chọn phương thức, gửi form và thao tác thông báo phải dùng được bằng bàn phím khi áp dụng. |
| **2.1.2 No Keyboard Trap (A)** | Người dùng phải rời được khung CAPTCHA, dialog hoặc widget xác thực bằng bàn phím. |
| **2.2.1 Timing Adjustable (A)** | Đánh giá giới hạn thời gian và các ngoại lệ theo tiêu chí. |
| **2.4.3 Focus Order (A)** | Thứ tự focus khi nhập, báo lỗi, chuyển phương thức không làm mất ngữ cảnh. |
| **2.4.7 Focus Visible (AA)** | Vùng đang focus phải nhận biết được. |
| **3.3.1 Error Identification (A)** | Lỗi nhập/xác thực được xác định và mô tả cho người dùng. |
| **3.3.3 Error Suggestion (AA)** | Khi có gợi ý sửa lỗi phù hợp và an toàn, cung cấp gợi ý. |
| **3.3.7 Redundant Entry (A)** | Tránh yêu cầu người dùng nhập lại thông tin đã cung cấp trong cùng quá trình khi điều kiện của tiêu chí áp dụng. |
| **3.3.8 Accessible Authentication (Minimum, AA)** | Không bắt buộc bài kiểm tra nhận thức ngoài các ngoại lệ nêu rõ. |
| **3.3.9 Accessible Authentication (Enhanced, AAA)** | Phiên bản nghiêm ngặt hơn, ít ngoại lệ hơn. |
| **4.1.3 Status Messages (AA)** | Trạng thái như “Đang gửi mã”, “Mã đã gửi” có thể cần công bố cho công nghệ hỗ trợ mà không buộc chuyển focus. |

Đừng dùng bảng này như một tuyên bố tuân thủ đầy đủ WCAG. Trang còn phải được xem xét những yêu cầu khác về tương phản, tên truy cập, kích thước đích, nội dung không phải văn bản, bố cục, phóng to và hỗ trợ ngôn ngữ.

### 16.1. Nhận diện trường bằng `autocomplete` không phải bỏ kiểm tra ở server

Các token `autocomplete` giúp trình duyệt hiểu mục đích nhập. Chúng không chứng minh giá trị được tự điền **đúng**, cũng không xác thực người nhập.

```html
<label for="login-email">Email tài khoản</label>
<input
  id="login-email"
  name="email"
  type="email"
  autocomplete="username"
  required>
```

Server vẫn phải xác minh email/tài khoản theo quy trình đăng nhập, giới hạn thử sai và xử lý đầu vào không đáng tin. Hãy tách **trợ năng nhập** khỏi **tin cậy dữ liệu**.

### 16.2. Sự kiện `submit` không thay cho cơ chế gửi gốc

Không cần dùng JavaScript để chặn sự kiện `submit` rồi tự viết lại tất cả logic. Nếu có `preventDefault()` nhưng script lỗi trước khi gửi request, người dùng sẽ không đăng nhập được. Ưu tiên form có `action` và `method` phù hợp; chỉ dùng JS để tăng cường khi đã đảm bảo luồng thay thế ổn định.

## 17. Ma trận kiểm thử xác thực dễ tiếp cận

Khi đánh giá, hãy lập **các đường hoàn thành tác vụ** và thử ít nhất các tình huống:

| Kiểm thử | Cách thực hiện | Dấu hiệu cần đạt |
| --- | --- | --- |
| Chỉ dùng bàn phím | Tab, Shift+Tab, Enter, Space theo loại điều khiển. | Đến được trường, nút, phương thức khác, link khôi phục; không mắc kẹt. |
| Focus dễ thấy | Duyệt qua form khi bật CSS. | Viền/chỉ báo focus rõ, không bị banner che. |
| Dán mật khẩu | Sao chép một mật khẩu thử nghiệm, dán vào ô. | Giá trị được nhập; script không chặn paste. |
| Trình quản lý mật khẩu | Dùng trình quản lý thông dụng trên thiết bị thử. | Trường được nhận diện và có thể tự điền; không bị xóa hoặc vô hiệu. |
| Tự điền tên tài khoản | Dùng `autocomplete="username"`. | Trình duyệt có thể nhận ra mục đích và cung cấp cách nhập phù hợp. |
| Dán OTP | Sao chép cả chuỗi mã thử và dán một lần. | Mã đi vào trường mà không phải gõ từng ký tự. |
| Tự điền OTP | Thử thiết bị có hỗ trợ `one-time-code`. | Tính năng tự điền được nhận diện khi khả dụng. |
| OTP thiết bị khác | Nhận mã trên thiết bị thứ hai. | Có cách chuyển mã phù hợp hoặc phương pháp xác thực khác. |
| Passkey khả dụng | Thử thiết bị/tài khoản có passkey được đăng ký. | Hoàn thành luồng WebAuthn, được xử lý hủy và lỗi rõ. |
| Không có passkey | Dùng thiết bị hoặc phiên không có passkey. | Được hướng đến phương thức khác/khôi phục; không bị khóa. |
| CAPTCHA bị chặn | Chặn request script/widget CAPTCHA trong test. | Không làm mất hoàn toàn đường xác thực khác; giao diện có thông điệp. |
| Không nghe/không nhìn | Dùng trình đọc màn hình và đánh giá phương thức không phụ thuộc ảnh/âm thanh. | Không bắt buộc nhận dạng hình hoặc chép âm thanh để hoàn thành. |
| Mã hết hạn | Dùng mã test hết hạn. | Lỗi nêu rõ, có gửi lại và phương thức khác phù hợp. |
| Sai mật khẩu | Nhập giá trị sai. | Thông báo hữu ích, không tiết lộ thông tin tài khoản không cần thiết. |
| Tắt JavaScript | Tải lại và thử form mật khẩu gốc. | Form gửi được đến backend; các link phương thức khác vẫn xuất hiện. |
| Tắt CSS | Chặn stylesheet. | Nhãn, hướng dẫn, link và nút không mất chức năng. |
| Thu hẹp và phóng to | Thử kích thước màn hình nhỏ/zoom. | Không bị cắt mất nút, thông báo hoặc link thay thế. |
| Khôi phục tài khoản | Giả định mất điện thoại/email/không nhớ mật khẩu. | Có đường hợp lệ, không tiếp tục buộc câu hỏi trí nhớ không có cách khác. |
| Xác thực lại | Thử đổi email hoặc hành động nhạy cảm. | Bước xác thực lại vẫn có cơ chế hỗ trợ hoặc phương thức thay thế. |

### 17.1. Kiểm thử thực tế thay vì chỉ kiểm tra HTML tĩnh

Một form có `autocomplete="current-password"` nhưng JavaScript liên tục xóa trường sau khi tự điền **vẫn khó sử dụng**. Một đường passkey có trong DOM nhưng trả `404` **không phải phương án thay thế hoạt động**. Một nút gửi mã hiện rõ nhưng gửi tới email người dùng không còn truy cập được cũng không giải quyết tình huống khôi phục.

Do đó, ngoài đọc HTML, cần:

1. **Thực hiện toàn bộ hành trình** như người dùng, kể cả bước xác minh thứ hai.
2. Dùng **trình duyệt và hệ điều hành mục tiêu**, không chỉ một máy phát triển.
3. Quan sát **Network/Console** để xác minh route và script hỗ trợ thực sự chạy.
4. Kiểm tra **cấu trúc DOM**, nhãn, thứ tự focus và trạng thái lỗi.
5. Kiểm tra dưới **tình huống bị giới hạn**, không chỉ phiên đăng nhập thành công.

### 17.2. Ma trận thiết bị/điều kiện

Không cần cam kết mọi công cụ có hành vi hoàn toàn giống nhau, nhưng nên thử ít nhất:

- Máy tính dùng bàn phím và trình quản lý mật khẩu.
- Điện thoại có tự điền và có hoặc không có passkey.
- Trình duyệt ở chế độ hạn chế cookie bên thứ ba hoặc chặn script ngoài.
- Trình đọc màn hình trên ít nhất một môi trường được sản phẩm hỗ trợ.
- Mạng chậm/ngắt quãng và URL xác minh hết hạn.
- Tài khoản mới, tài khoản có nhiều phương thức, tài khoản mất phương thức chính.

## 18. Các lỗi thường gặp

| Lỗi/ngộ nhận | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| “WCAG 2.2 cấm mật khẩu.” | Hiểu sai tiêu chí; thiết kế quá cực đoan. | Đánh giá cơ chế hỗ trợ/đường khác thay vì cấm phương thức. |
| “Có `autocomplete` là chắc chắn đạt AA/AAA.” | Có thể bị chặn dán hoặc tự điền không hoạt động. | Thử cơ chế hỗ trợ thực sự, xem cả toàn bộ luồng. |
| Chặn dán mật khẩu | Ép người dùng nhớ/gõ lại chuỗi. | Không chặn paste; cho phép trình quản lý mật khẩu. |
| Chặn dán OTP | Buộc đọc/chép mã thủ công. | Cho paste, hỗ trợ `one-time-code` và cách khác. |
| Chia OTP thành nhiều trường khó dùng | Làm hỏng dán/tự điền và focus. | Ưu tiên một input thật, có nhãn. |
| Bắt giải toán như CAPTCHA duy nhất | Tạo bài kiểm tra nhận thức bắt buộc. | Dùng chống lạm dụng phía server và phương án không giải đố. |
| CAPTCHA hình ảnh là “tự động đạt WCAG”. | Ngoại lệ hẹp ở 3.3.8 không loại tiêu chí khác; không đủ cho 3.3.9. | Đánh giá đúng mức và toàn bộ trợ năng. |
| CAPTCHA âm thanh được coi là thay thế không nhận thức | Vẫn có thể buộc nghe, nhớ, chép lại. | Thiết kế đường không phụ thuộc thao tác đó. |
| Câu hỏi bí mật là cách khôi phục duy nhất | Đòi nhớ thông tin xa trong quá khứ. | Dùng phương thức xác minh và khôi phục khác. |
| Passkey là nút không có chức năng | Người dùng không thể dùng phương thức thay thế. | Triển khai WebAuthn thật và kiểm tra route. |
| Chỉ đánh giá màn hình nhập mật khẩu | Bỏ qua MFA, xác thực lại và khôi phục. | Kiểm thử mọi bước bắt buộc. |
| Dùng link `href="#"` và `onclick` cho đăng nhập khác | Không có URL thực khi JS lỗi. | Dùng `a[href]` hoặc nút có xử lý và dự phòng rõ. |
| Chỉ màu đỏ để báo lỗi | Nhiều người không hiểu trạng thái. | Có thông điệp bằng chữ và liên hệ trường. |
| Đặt thời hạn OTP quá ngắn | Không đủ thời gian đọc/chuyển thiết bị. | Cân nhắc thời hạn an toàn nhưng khả dụng và cách gửi lại. |
| Chỉ dựa vào client validation | Request tự chế có thể bỏ qua. | Kiểm tra dữ liệu ở server. |
| Bỏ qua kiểm soát quyền để “tăng trợ năng” | Có thể tạo lỗ hổng truy cập. | Giữ xác thực mạnh bằng phương thức dễ tiếp cận. |

## 19. Bài thực hành: thiết kế lại luồng đăng nhập có rào cản nhận thức

### 19.1. Tình huống

Website học tập **Học Web** đang dùng một quy trình hai bước.

**Bước 1 — Mật khẩu:**

```html
<form action="/dang-nhap" method="post">
  <p>Email</p>
  <input type="email" id="email" name="email"
         autocomplete="off" required>

  <p>Mật khẩu</p>
  <input type="password" id="password" name="password"
         autocomplete="off" required
         onpaste="return false">

  <button type="submit">Tiếp tục</button>
</form>
```

**Bước 2 — Mã xác minh và phép tính:**

```html
<form action="/xac-minh" method="post">
  <p>Nhập sáu số trong SMS.</p>
  <input id="digit-1" maxlength="1">
  <input id="digit-2" maxlength="1">
  <input id="digit-3" maxlength="1">
  <input id="digit-4" maxlength="1">
  <input id="digit-5" maxlength="1">
  <input id="digit-6" maxlength="1">

  <p>Để chống robot, tính 8 + 5 = ?</p>
  <input name="captcha_answer" required>

  <button type="submit">Xác nhận</button>
</form>
```

Trang không có liên kết đăng nhập khác hoặc đường khôi phục. Nhà phát triển xác nhận sẽ hỗ trợ các route **giả định** sau trong môi trường bài tập:

| Route | Nhiệm vụ |
| --- | --- |
| `POST /dang-nhap` | Đăng nhập bằng mật khẩu qua backend. |
| `GET /dang-nhap/passkey` | Mở một trang có triển khai WebAuthn thật. |
| `GET /dang-nhap/lien-ket` | Mở trang yêu cầu liên kết xác thực qua email. |
| `POST /xac-minh` | Xác minh mã OTP khi người dùng chọn phương thức OTP. |
| `GET /xac-minh/cach-khac` | Chọn cách xác minh khác đang được hỗ trợ. |
| `GET /tai-khoan/khoi-phuc` | Quy trình khôi phục an toàn, không bắt buộc nhớ câu hỏi bí mật. |

Giả định **chính sách bảo mật vẫn yêu cầu xác minh danh tính**; chúng ta không được đơn giản xóa mọi bước bảo mật để “đạt trợ năng”. Người học có thể đề xuất thay thử thách phép tính bằng chống lạm dụng phía server và cung cấp những phương thức xác thực khác phù hợp.

### 19.2. Nhiệm vụ

1. Chỉ ra ít nhất **sáu điểm cần sửa** trong hai biểu mẫu ban đầu, xét WCAG 2.2 và ngữ nghĩa HTML.
2. Giải thích bước nào tạo bài kiểm tra nhận thức và vì sao chặn paste làm mất cơ chế hỗ trợ.
3. Viết lại **form mật khẩu** với `label`, `autocomplete="username"` hoặc token phù hợp, `autocomplete="current-password"` và nút submit thật.
4. Đặt ngay trong trang những **liên kết phương thức khác**: passkey, nhận liên kết email, khôi phục tài khoản.
5. Viết lại **form OTP** thành một input thật có `name`, `inputmode="numeric"`, `autocomplete="one-time-code"`, `pattern` sáu chữ số; không chặn dán.
6. Bỏ phép tính CAPTCHA bắt buộc; giải thích cần bổ sung biện pháp chống lạm dụng ở server thay vì dùng một bài toán.
7. Thêm thông báo lỗi “Mã hết hạn” bằng chữ và đường gửi lại/chọn phương thức khác, không dựa duy nhất vào màu.
8. Đánh giá lại **3.3.8 AA** và **3.3.9 AAA** của toàn bộ hành trình khi các phương án thay thế thật sự hoạt động; nêu giới hạn của kết luận nếu các route chưa được triển khai.
9. Lập danh sách kiểm thử với ít nhất: paste mật khẩu, auto-fill, paste OTP, bàn phím, tắt JavaScript, thiết bị không có passkey và khôi phục tài khoản.
10. Giải thích vì sao dữ liệu đăng nhập/OTP vẫn phải được server xác minh dù form vượt qua constraint validation.

### 19.3. Một lời giải để tự đối chiếu — phân tích lỗi

| Vị trí | Vấn đề | Cải thiện |
| --- | --- | --- |
| `<p>Email</p>` và `<p>Mật khẩu</p>` | Chữ mô tả không gắn nhãn cho input. | Dùng `label for` tương ứng `id`. |
| `autocomplete="off"` | Có thể cản trở công cụ hỗ trợ tự điền. | Dùng token mô tả đúng mục đích. |
| `onpaste="return false"` | Người dùng không thể dán mật khẩu. | Bỏ handler chặn paste. |
| OTP chia sáu input thiếu `name` | Khó dán/tự điền, thiếu cấu trúc dữ liệu để gửi. | Dùng một input `name="code"`. |
| OTP yêu cầu nhập tay | Tạo gánh nặng chép/nhớ mã. | Cho dán, tự điền và phương thức khác. |
| Phép tính `8 + 5` | Bài kiểm tra tính toán bắt buộc. | Loại bỏ hoặc có phương án/cơ chế hỗ trợ hợp lệ, ưu tiên chống lạm dụng ở server. |
| Không có phương thức khác | Người dùng mắc kẹt khi không thể hoàn thành. | Thêm đường passkey, liên kết email và khôi phục được triển khai thật. |
| Không có thông báo lỗi rõ | Khó sửa sai/hết hạn. | Thông điệp có chữ, liên kết thực và hướng dẫn tiếp theo. |
| Chỉ đánh giá phần nhập mật khẩu | Bỏ qua bước mã, CAPTCHA và recovery. | Kiểm thử toàn bộ hành trình. |

### 19.4. Một lời giải — form mật khẩu

```html
<main>
  <h1>Đăng nhập Học Web</h1>

  <form action="/dang-nhap" method="post">
    <p>
      <label for="login-email">Email đăng nhập</label>
      <input id="login-email" name="email"
             type="email" autocomplete="username"
             required>
    </p>

    <p>
      <label for="login-password">Mật khẩu</label>
      <input id="login-password" name="password"
             type="password" autocomplete="current-password"
             required>
    </p>

    <button type="submit">Đăng nhập</button>
  </form>

  <section aria-labelledby="other-title">
    <h2 id="other-title">Chọn cách đăng nhập khác</h2>
    <ul>
      <li>
        <a href="/dang-nhap/passkey">
          Đăng nhập bằng passkey
        </a>
      </li>
      <li>
        <a href="/dang-nhap/lien-ket">
          Nhận liên kết đăng nhập qua email
        </a>
      </li>
      <li>
        <a href="/tai-khoan/khoi-phuc">
          Khôi phục quyền truy cập tài khoản
        </a>
      </li>
    </ul>
  </section>
</main>
```

Không có `onpaste` nên người dùng có thể thử dán mật khẩu. Trình quản lý mật khẩu được cung cấp token tự điền đúng ngữ nghĩa, nhưng vẫn cần kiểm tra thực tế. Những liên kết khác là đường đi riêng, không phụ thuộc script của form mật khẩu.

### 19.5. Một lời giải — form xác minh OTP

```html
<section aria-labelledby="verify-title">
  <h2 id="verify-title">Xác minh bằng mã một lần</h2>

  <form action="/xac-minh" method="post">
    <label for="otp-code">Mã xác minh 6 chữ số</label>
    <input
      id="otp-code"
      name="code"
      type="text"
      inputmode="numeric"
      autocomplete="one-time-code"
      pattern="[0-9]{6}"
      minlength="6"
      maxlength="6"
      aria-describedby="otp-help"
      required>

    <p id="otp-help">
      Dán mã hoặc dùng tự điền nếu thiết bị hỗ trợ.
      Nếu mã hết hạn, bạn có thể yêu cầu mã khác.
    </p>

    <button type="submit">Xác minh</button>
  </form>

  <p>
    <a href="/xac-minh/cach-khac">
      Không thể dùng mã? Chọn cách xác minh khác
    </a>
  </p>
</section>
```

Đoạn HTML này chỉ biểu diễn một **phương thức OTP tự chọn** có hỗ trợ dán/tự điền. Để là phương án thực tế, backend cần tạo và xác minh mã đúng phiên, hạn dùng, số lần thử và trạng thái; trang `/xac-minh/cach-khac` cần có những phương thức khác hoạt động. Không được coi một link `href` chưa có route là bằng chứng đã đáp ứng WCAG.

### 19.6. Đánh giá theo WCAG

**Trước khi sửa:** Luồng mật khẩu chặn paste, OTP khó hỗ trợ copy/paste, phép tính bắt buộc và không có đường khác. Đây là những dấu hiệu rào cản rõ đối với 3.3.8/3.3.9 và các yêu cầu trợ năng khác.

**Sau khi sửa trên giấy:** Form mật khẩu tạo điều kiện cho cơ chế hỗ trợ; OTP có thể dán/tự điền; có phương thức khác và loại bỏ phép tính bắt buộc. Đây là **hướng thiết kế phù hợp hơn**.

**Chưa thể kết luận trang thật “đạt WCAG 2.2 AA/AAA”** khi các route WebAuthn, email, khôi phục, các trạng thái lỗi và hành trình nhiều bước chưa được triển khai/kiểm thử. Mức AAA có yêu cầu riêng và toàn bộ bộ tiêu chí vẫn phải được đánh giá. Một bài kiểm tra khả năng sử dụng bằng công cụ/thiết bị thực là bước không thể thay bằng sự hiện diện của thuộc tính HTML.

### 19.7. Tự đối chiếu bằng kế hoạch kiểm thử

```text
[ ] Có thể dán mật khẩu thử vào ô password.
[ ] Trình quản lý mật khẩu nhận diện được username/password.
[ ] Có thể dùng Tab/Shift+Tab và thấy focus rõ.
[ ] Nhấn Enter ở nút submit tạo request tới đúng endpoint.
[ ] Có thể dán toàn bộ 6 số OTP vào một trường.
[ ] Thiết bị hỗ trợ có thể thử tự điền one-time-code.
[ ] Người dùng không có passkey vẫn thấy phương thức khác.
[ ] Liên kết magic link hoạt động và xử lý hết hạn.
[ ] Khôi phục không buộc nhớ câu hỏi cá nhân duy nhất.
[ ] CAPTCHA phép tính không còn là chướng ngại bắt buộc.
[ ] Không có JS vẫn thấy form gốc và link khác.
[ ] Khi server trả lỗi, có thông điệp chữ và bước tiếp theo.
[ ] Backend kiểm tra OTP, quyền, phiên, giới hạn thử sai.
[ ] Toàn bộ bước MFA và xác thực lại được kiểm tra.
```

## 20. Câu hỏi tự kiểm tra nhanh

**Câu 1.** Một trang cho dán mật khẩu, hỗ trợ trình quản lý mật khẩu nhưng không có passkey. Liệu **riêng việc không có passkey** đủ để kết luận vi phạm 3.3.8 không?

**Gợi ý đáp án:** Không. Tiêu chí xem có **cơ chế hỗ trợ** hoặc đường thay thế và thực tế người dùng phải làm gì. Cần kiểm tra trình quản lý mật khẩu/dán thực sự hoạt động và toàn bộ hành trình.

**Câu 2.** CAPTCHA nhận dạng “ô có xe buýt” luôn đạt mức AA và AAA?

**Gợi ý đáp án:** Không. Nhận dạng đối tượng là một ngoại lệ được nêu ở **3.3.8 AA**, nhưng **không phải ngoại lệ của 3.3.9 AAA**, và còn các yêu cầu WCAG khác về hình ảnh, bàn phím, hướng dẫn và khả năng sử dụng.

**Câu 3.** Một OTP chỉ cho gõ từng ký tự nhưng có `autocomplete="one-time-code"`. Có thể coi là đã có cơ chế hỗ trợ?

**Gợi ý đáp án:** Không thể kết luận chỉ từ thuộc tính. Phải kiểm tra tự điền **có hoạt động không** trong môi trường mục tiêu, liệu người dùng có thể dán/copy và có phương thức khác khi cần.

**Câu 4.** Form đăng nhập vượt qua `required` và `type="email"`. Backend có thể tin dữ liệu không?

**Gợi ý đáp án:** Không. Client-side validation chỉ kiểm tra một phần hình thức; backend phải xác thực thông tin đăng nhập, trạng thái, quyền và an toàn request.

**Câu 5.** Một nút “Dùng cách khác” chỉ xuất hiện sau khi giải toán CAPTCHA. Đây có phải lựa chọn thay thế hữu ích?

**Gợi ý đáp án:** Không. Muốn dùng phương thức khác, người dùng vẫn phải **vượt bài kiểm tra đang gây rào cản**. Lựa chọn cần truy cập được trước khi mắc kẹt.

## 21. Tài liệu tra cứu

- [WCAG 2.2 — 3.3.8 Accessible Authentication (Minimum)](https://www.w3.org/TR/WCAG22/#accessible-authentication-minimum): văn bản chuẩn mức AA và các ngoại lệ.
- [WCAG 2.2 — 3.3.9 Accessible Authentication (Enhanced)](https://www.w3.org/TR/WCAG22/#accessible-authentication-enhanced): văn bản chuẩn mức AAA.
- [W3C WAI — Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): mục đích và ví dụ phương án/cơ chế hỗ trợ.
- [W3C WAI — Understanding Accessible Authentication (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-enhanced.html): phân biệt các ngoại lệ với mức AA.
- [W3C WAI — Understanding Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html): tránh yêu cầu nhập lại không cần thiết.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, nhóm trường, hướng dẫn và xử lý lỗi.
- [MDN — HTML autocomplete attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete): `username`, `current-password`, `new-password`, `one-time-code`.
- [MDN — Web Authentication API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API): nền tảng WebAuthn/passkey.
- [MDN — `<input type="password">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/password): cấu trúc và hành vi trường mật khẩu.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thiết kế xác thực phía server và giảm nguy cơ lạm dụng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): nhiều yếu tố, phương án dự phòng và khôi phục.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp HTML, **không** đủ để kết luận luồng xác thực tuân thủ WCAG hay an toàn.

## Ghi nhớ

**WCAG 2.2 yêu cầu tránh biến xác thực thành một bài kiểm tra trí nhớ hoặc giải đố không có cách vượt qua phù hợp.** Ở **3.3.8 mức AA**, một bài kiểm tra nhận thức chỉ có thể là bắt buộc khi có **phương pháp thay thế**, **cơ chế hỗ trợ**, hoặc thuộc những **ngoại lệ cụ thể** về nhận dạng đối tượng/nội dung phi văn bản cá nhân. **3.3.9 mức AAA** nghiêm ngặt hơn và không dùng hai ngoại lệ đó.

Trong HTML, hãy ưu tiên `label`, `autocomplete="username"`/`current-password`/`one-time-code`, nút và liên kết thật; **cho phép dán, tự điền, trình quản lý mật khẩu**, và cung cấp phương thức như passkey hoặc liên kết xác thực khi có thể triển khai an toàn. Không dùng CAPTCHA toán học, câu hỏi bí mật hoặc mã phải chép tay làm chướng ngại duy nhất. Kiểm tra **mọi bước**, kể cả MFA, xác thực lại, lỗi và khôi phục. **Bảo mật vẫn ở server**, còn khả năng tiếp cận phải được kiểm chứng bằng hành trình sử dụng thật — không chỉ bằng việc HTML có vài thuộc tính hay nút “Dùng cách khác”.
