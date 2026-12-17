# Đối chiếu khoản điều chuyển giữa hai tài khoản có ngày ghi nợ và ghi có khác nhau

## 1. Mục tiêu và phạm vi

Một khoản điều chuyển nội bộ có thể đã bị trừ ở tài khoản ngân hàng nguồn nhưng chưa được ghi có ở tài khoản đích. Trong khoảng giữa hai thời điểm, tổng số dư trên hai sao kê thấp hơn trước điều chuyển. Khoản chênh đó cần được giải thích và theo dõi, không tự coi là chi phí, thất thoát hoặc một khoản thu mới.

Sau bài học, người học cần:

- Nhận diện hai chân của cùng một khoản điều chuyển bằng nguồn gốc và tham chiếu.
- Phân biệt ngày lệnh, ngày ngân hàng ghi nhận, ngày hạch toán SAP và ngày giá trị.
- Đối chiếu từng tài khoản ngân hàng tại cùng thời điểm.
- Giải thích tài khoản trung gian và tiền đang chuyển khi mới có một chân.
- Kiểm tra việc clearing, cập nhật Cash Management và không tính lặp tiền.
- Xử lý ngoại lệ như thiếu sao kê, sai ngày, phí, ghi trùng hoặc khoản điều chuyển bị trả lại.

Bài thuộc phạm vi SAP Functional, kết nối Bank Accounting, G/L, thanh toán và Cash Management. Tất cả mã, tài khoản và tình huống đều giả định cho học tập. Chưa có thao tác hoặc kết quả SAP thực tế trong bài.

Ca chính là điều chuyển giữa hai tài khoản của cùng một company code, cùng đồng tiền VND, không có phí hoặc tỷ giá. Ngoại tệ và liên công ty được tách ở phần mở rộng vì cần thêm dữ kiện và thiết kế kế toán.

## 2. Hai chân điều chuyển và cách đọc Nợ/Có

Khoản điều chuyển có:

- **Chân đi:** tiền giảm ở tài khoản nguồn A.
- **Chân đến:** tiền tăng ở tài khoản đích B.

Cần phân biệt cách ngân hàng mô tả với cách doanh nghiệp ghi sổ tài khoản tài sản:

| Sự kiện | Diễn đạt thường gặp trên sao kê của khách hàng | Bút toán trên G/L ngân hàng của doanh nghiệp |
| --- | --- | --- |
| Tiền bị trừ ở A | Ngân hàng ghi nợ tài khoản A | Có BANK-A |
| Tiền vào B | Ngân hàng ghi có tài khoản B | Nợ BANK-B |

Khi nhập hoặc đọc dữ liệu, kiểm tra quy ước của định dạng thực tế. Không dùng một chữ “Debit” để tự suy chiều trên mọi giao diện.

Ví dụ:

```text
A bị trừ 50 triệu ngày 18
B nhận 50 triệu ngày 21

Chân A: biến động -50 triệu
Chân B: biến động +50 triệu
Tổng hai chân trong toàn khoảng hoàn tất: 0
```

Tổng bằng 0 chỉ đúng cho phạm vi cùng công ty/cùng đồng tiền và giả định không có phí hoặc chênh lệch khác. Nó không có nghĩa biến động mỗi ngày đều bằng 0.

## 3. Xác định đường thanh toán và cấu hình đang dùng

### 3.1. Không bắt đầu từ một bút toán mẫu

Trước khi đối chiếu, ghi rõ:

| Nội dung | Dữ liệu cần xác nhận |
| --- | --- |
| Sản phẩm / edition / release | Hệ thống SAP thực tế |
| Chủ sở hữu hai tài khoản | Cùng company code hay khác pháp nhân |
| Tài khoản nguồn và đích | Bank account, house bank, account ID, G/L liên quan |
| Đồng tiền | Tiền lệnh, tiền mỗi tài khoản và đồng tiền sổ |
| Cách khởi tạo | Make Bank Transfers, payment request, payment run, cash concentration hoặc kênh khác |
| Bước phê duyệt và gửi | Trạng thái, batch/payment file, kênh ngân hàng |
| Chứng từ kế toán trước sao kê | Đã có chưa; ghi vào tài khoản nào |
| Tài khoản trung gian | Một hay nhiều tài khoản; cách quản lý open item |
| Đường sao kê | Định dạng, mã giao dịch, posting/processing rule |
| Cash Management | Nguồn, góc nhìn và cơ chế cập nhật được triển khai |
| Bộ ngày kiểm tra | Booking, posting, value date và thời điểm nhập |

Các tài khoản trong bài là ký hiệu. Không tạo tài khoản mới chỉ để khớp tên minh họa.

SAP mô tả việc tạo bank transfer thông qua payment request trong Make Bank Transfers ở kịch bản Advanced Cash Operations. Dữ liệu gồm payer, payee, amount, currency và transfer date; đây là dữ liệu khởi tạo cần lần theo khi đối chiếu. [SAP Help — Create Bank Transfer](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-qa/create-bank-transfer)

Đây không phải khẳng định mọi hệ thống đều dùng F0691 hoặc tạo đúng các dòng G/L của ví dụ trong bài. Phải đọc chứng từ thực tế của ca thử.

### 3.2. Payment request Cleared chưa đủ chứng minh cả hai ngân hàng đã xong

Trong quy trình SAP mô tả, thao tác Pay có thể clear payment request và hiển thị clearing document của bước thanh toán. Trạng thái này phải được đọc trong vòng đời payment request, không thay bằng chứng sao kê của cả hai tài khoản. [SAP Help — Pay Payment Request](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-cn/pay-payment-request?locale=en-US&state=PRODUCTION&version=2608)

Tương tự:

- Lệnh đã tạo chưa chắc đã được duyệt.
- Đã duyệt chưa chắc đã gửi thành công.
- Đã gửi chưa chắc ngân hàng đã thực hiện.
- Ngân hàng nguồn đã trừ chưa chắc ngân hàng đích đã ghi có.
- Sao kê đã nhập chưa chắc bút toán và clearing đã hoàn tất.

Một kết luận đúng cần nêu giai đoạn và bằng chứng, chẳng hạn “đã thực hiện payment trong SAP, nguồn đã ghi nợ, đang chờ xác nhận ghi có ở đích”.

### 3.3. Nếu dùng template

Template giúp tạo điều chuyển lặp lại nhưng vẫn phải kiểm tra payer/payee và dữ liệu tài khoản tại thời điểm dùng. SAP tách ứng dụng tạo bằng template với các bước release/clear payment request. Không coi lưu template hoặc tạo request là hoàn tất chuyển tiền. [SAP Help — Make Bank Transfers – Create with Templates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/9bfca78bf8904926873bdd063804e3c5.html)

Nếu template cũ trỏ sai account, hai số tiền bằng nhau trên hai sao kê khác không đủ để chấp nhận đó là điều chuyển đúng. Cần xác định account đích của lệnh và account thực nhận.

## 4. Ma trận ngày: khác ngày không tự là lỗi

| Ngày/thời điểm | Ý nghĩa cần xác định | Bằng chứng |
| --- | --- | --- |
| Ngày lệnh / transfer date | Ngày dự kiến hoặc yêu cầu thực hiện | Lệnh/payment request |
| Ngày gửi và tiếp nhận | Thời điểm qua kênh thanh toán | Batch, file, trạng thái truyền |
| Booking date ngân hàng | Ngày ngân hàng ghi giao dịch vào sổ của mình theo sao kê | Dòng sao kê gốc |
| Statement date | Ngày của sao kê | Header sao kê |
| Posting date SAP | Ngày ghi vào sổ kế toán doanh nghiệp | Journal entry |
| Value date | Ngày giá trị của giao dịch | Sao kê và trường ngày đã mapping |
| Ngày nhập/xử lý | Lúc dữ liệu được nhận và ghi trong SAP | Import log/job/log ứng dụng |
| Key date đối chiếu | Mốc chốt dữ liệu đang so | Tham số báo cáo |

Không gộp tất cả thành “ngày thanh toán”. Với một tài khoản, booking date và value date đã có thể khác; giữa hai ngân hàng lại có thêm khác biệt riêng.

### 4.1. Ba tình huống khác nhau

**Khác ngày thực tế giữa hai ngân hàng.** A bị trừ ngày 18, B thực sự ghi có ngày 21. Khoảng chờ nhận tiền là một phần của điều tra thanh khoản và trung gian.

**Cùng ngày thực tế, khác thời gian nhận tệp.** A và B đều ghi nhận ngày 18 nhưng sao kê B chỉ được nhập ngày 21. Tại thời điểm người dùng xem ngày 19, SAP có thể thiếu dữ liệu B dù ngân hàng đã ghi có từ ngày 18.

**Cùng booking date nhưng khác value date.** Hai chân đều có trên sao kê ngày 18, nhưng value date của B là ngày 21. Số dư theo booking/ledger và kết quả theo value date có thể khác nhau. Không sửa một trường để làm chúng bằng nhau khi nguồn đã đúng.

Mỗi tình huống dẫn đến hành động khác. Chờ ngân hàng đích, nhập/xử lý tệp còn thiếu và sửa mapping ngày là ba việc không thể thay thế nhau.

### 4.2. Chốt cùng thời điểm và cùng cơ sở ngày

Không so số dư A cuối ngày 18 với số dư B cuối ngày 21 rồi gọi là tổng cuối ngày 18. Nếu nguồn B mới nhất là ngày 17, phải ghi độ mới của dữ liệu và hạn chế của tổng.

Mẫu đối chiếu:

```text
Key date:
Cơ sở ngày: posting / booking / value
Tài khoản A: sao kê tới ngày..., nhập lúc...
Tài khoản B: sao kê tới ngày..., nhập lúc...
Dữ liệu SAP: cập nhật tới lúc...
Phần chưa có bằng chứng:
```

Nếu không đủ dữ liệu tới key date, ghi “chưa đủ để xác nhận”, không tự xem số dư cũ như số dư mới.

## 5. Ghép hai chân bằng bằng chứng

### 5.1. Khóa và dữ liệu cần có

| Nhóm | Thông tin |
| --- | --- |
| Lệnh gốc | Transfer/payment request ID, công ty, account nguồn/đích, amount/currency |
| Thanh toán | Payment document, run/batch/file reference, trạng thái gửi |
| Chân A | Statement/item ID, account, chiều, số tiền, ngày và bank reference |
| Chân B | Statement/item ID, account, chiều, số tiền, ngày và bank reference |
| Kế toán | Company code, năm, số chứng từ, khoản mục, tài khoản trung gian |
| Clearing | Chứng từ clearing, khoản mục được clear và ngày |
| Ngoại lệ | Phí, tách/gộp dòng, hoàn trả, sai account hoặc thiếu tham chiếu |

Không yêu cầu bank reference của hai ngân hàng phải giống từng ký tự nếu thực tế mỗi bên dùng một tham chiếu riêng. Cần có cầu nối từ lệnh/payment reference tới từng chân.

Ngược lại, một chuỗi giống nhau không đủ nếu account hoặc amount khác ngoài điều kiện được giải thích.

### 5.2. Không ghép chỉ bằng số tiền và ngày

Hai lệnh cùng 50 triệu có thể được gửi trong cùng ngày. Nếu chỉ ghép tiền vào B với tiền ra A theo amount, có thể clear nhầm khoản.

Các điều kiện cần xem cùng nhau:

1. Đúng chủ sở hữu/phạm vi công ty.
2. Đúng cặp tài khoản hoặc quan hệ đích được xác nhận.
3. Đúng hướng A đi/B đến.
4. Đúng tiền, đồng tiền và điều kiện phí/tỷ giá.
5. Tham chiếu hoặc chứng từ nối được hai chân.
6. Độ lệch ngày được giải thích.
7. Chưa có lần đối chiếu/clearing khác cho cùng khoản.

Độ lệch ngày nằm trong dự kiến không tự chứng minh đúng giao dịch. Nó chỉ là một điều kiện hỗ trợ.

### 5.3. Matching trong SAP theo giải pháp

SAP có interpretation algorithms dùng dữ liệu sao kê để tìm open item; một số phục vụ tham chiếu payment run hoặc payment file. Chọn đúng thuật toán/instruction dựa trên trường thực tế ngân hàng trả về và cấu hình, không mặc định một mã dùng được cho mọi điều chuyển. [SAP Help — Interpretation Algorithms](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4dc5efb40c381c36e10000000a42189b.html)

Khi matching tự động không thành công, kiểm tra:

- Tham chiếu có bị mất chữ, số 0 đầu hoặc dấu đặc biệt khi mapping không?
- Hệ thống tìm trên đúng tài khoản trung gian chưa?
- Khoản mục đã được clear hoặc đảo ở một bước khác chưa?
- Một lệnh bị gộp thành batch hay tách thành nhiều dòng sao kê?
- Có đang tìm invoice AP/AR trong khi đích cần tìm là open item G/L của điều chuyển không?

Không dùng expense hoặc customer on-account để ép một khoản điều chuyển nội bộ thành “Completed”.

## 6. Mô hình kế toán minh họa với hai tài khoản trung gian

Ca chính chọn một mô hình học tập:

```text
Lệnh/payment đã được ghi:
Nợ CL-IN-B
    Có CL-OUT-A

Sao kê A xác nhận tiền ra:
Nợ CL-OUT-A
    Có BANK-A

Sao kê B xác nhận tiền vào:
Nợ BANK-B
    Có CL-IN-B
```

Các tên mang ý nghĩa:

| Ký hiệu | Vai trò |
| --- | --- |
| BANK-A | G/L ngân hàng chính của tài khoản nguồn |
| BANK-B | G/L ngân hàng chính của tài khoản đích |
| CL-OUT-A | Trung gian chân tiền ra |
| CL-IN-B | Trung gian chân tiền vào dự kiến |

Đây là giả định kế toán của ca, không phải khẳng định mọi lệnh F0691 đều sinh chính xác cùng cấu trúc. Nếu sandbox dùng mô hình khác, ghi chứng từ thực tế và lập cầu nối tương đương về kinh tế.

### 6.1. Vì sao chưa có sao kê mà trung gian có Nợ/Có?

Bút toán payment trong mô hình này biểu diễn hai chân chờ ngân hàng. Nó không tự giảm BANK-A hoặc tăng BANK-B.

Trước khi có sao kê:

```text
CL-IN-B: Nợ 50
CL-OUT-A: Có 50
Tổng đại số trung gian: 0
Nhưng cả hai chân còn chờ ngân hàng.
```

Vì vậy, trung gian tổng ròng bằng 0 không có nghĩa điều chuyển đã hoàn tất.

Sau khi A ghi nợ và đã hạch toán:

```text
CL-OUT-A: số dư ròng của ca = 0
CL-IN-B: còn Nợ 50
BANK-A: giảm 50
BANK-B: chưa tăng
```

Phần Nợ CL-IN-B là khoản chờ nhận trong mô hình của ca. Nó phải có tham chiếu, ngày dự kiến nhận và người theo dõi.

### 6.2. Không ghi trực tiếp lại hai ngân hàng nếu payment đã có

Nếu đã có các bút toán trung gian, không thêm bút toán Nợ BANK-B/Có BANK-A toàn bộ chỉ để tạo một dòng điều chuyển đẹp. Khi sao kê chạy, có thể gây ghi lặp ngân hàng hoặc để trung gian không giải quyết được.

Nếu hệ thống không có bước preposting và dùng một tài khoản chuyển tiền duy nhất, đường hạch toán có thể khác. Không cộng bút toán của mô hình đó với mô hình hai trung gian trong cùng ca.

### 6.3. Số dư 0 khác clearing hoàn tất

Nếu tài khoản có quản lý open item, sau khi một chân có cặp Nợ/Có bằng nhau, cần xác nhận chúng đã được clear đúng khoản. Hai số dư bằng nhau trên cùng G/L nhưng không có liên kết vẫn có thể là tồn đọng.

Các kiểm tra riêng:

- Số dư ròng của ca.
- Danh sách open item và assignment/reference.
- Chứng từ clearing.
- Quan hệ giữa payment và statement item.
- Không lấy một khoản của điều chuyển khác để bù.

## 7. Tình huống chính TR08: A trừ ngày 18, B nhận ngày 21

### 7.1. Dữ kiện

Tất cả số tiền bằng VND, không có phí hoặc ngoại tệ.

| Dữ kiện | Giá trị |
| --- | --- |
| Company code | TR08 |
| Tài khoản nguồn | A, G/L ký hiệu BANK-A |
| Tài khoản đích | B, G/L ký hiệu BANK-B |
| Số dư đầu, cuối ngày 17/12/2026 | A 120.000.000; B 20.000.000 |
| Số tiền điều chuyển | 50.000.000 |
| Nhãn lệnh/payment | TR-08 |
| Ngày ghi payment | 17/12/2026 |
| Ngày A ghi nợ, posting và value date trong ca | 18/12/2026 |
| Ngày B ghi có, posting và value date trong ca | 21/12/2026 |
| Tham chiếu liên kết học tập | TR-08 và cầu nối payment/bank reference đã xác minh |
| Khoản khác trong ca chính | Không có |

Giả định:

- Hai tài khoản thuộc cùng công ty TR08 và tiền đều là VND.
- Dùng mô hình hai trung gian ở mục 6.
- Payment ngày 17 ghi Nợ CL-IN-B/Có CL-OUT-A 50 triệu.
- Cả hai sao kê hợp lệ và được nhập/xử lý đầy đủ ở mốc tương ứng.
- Sau A ngày 18, chưa có bằng chứng B đã ghi có.
- Dữ liệu ngày 21 xác nhận đúng khoản từ A đến B.
- Không có overdraft hoặc cam kết khả dụng được dùng để suy ra ngoài số dư.
- Không tự dịch ngày theo lịch làm việc; các ngày là dữ kiện ca học.
- Mọi kết quả dưới đây là dự kiến, chưa thực thi SAP.

### 7.2. Yêu cầu tự làm

1. Viết bút toán payment, chân A và chân B.
2. Tính BANK-A, BANK-B và từng tài khoản trung gian tại cuối ngày 17, 18, 20, 21.
3. Tính tổng hai tài khoản ngân hàng tại từng mốc.
4. Giải thích 50 triệu chênh trong ngày 18–20.
5. Nêu bằng chứng cần có để ghép chân A với chân B.
6. Nêu tiêu chí clearing của từng trung gian.
7. Giải thích vì sao không ghi phí hoặc chi phí 50 triệu trong thời gian chờ.
8. Nêu tác động đối với việc dùng tiền ở B trước ngày 21.
9. Lập cột quan sát thật trên sandbox, tách khỏi đáp án dự kiến.

## 8. Tự đối chiếu TR08

### 8.1. Ngày 17: payment đã ghi, ngân hàng chưa xác nhận

```text
Nợ CL-IN-B       50.000.000
    Có CL-OUT-A              50.000.000
```

Kết quả dự kiến:

- BANK-A vẫn 120 triệu.
- BANK-B vẫn 20 triệu.
- CL-IN-B Nợ 50 triệu.
- CL-OUT-A Có 50 triệu.
- Tổng hai BANK là 140 triệu.
- Hai chân ngân hàng chưa được xác nhận chỉ từ bút toán này.

Tổng trung gian bằng 0 nhưng các khoản mục chờ vẫn có thật. Nếu chỉ xem tổng G/L trung gian gộp, có thể không thấy rủi ro vận hành.

### 8.2. Ngày 18: A đã bị trừ

Sao kê A cho biết tiền ra 50 triệu. Theo mô hình ca:

```text
Nợ CL-OUT-A      50.000.000
    Có BANK-A                50.000.000
```

Kết quả:

- BANK-A: 120 − 50 = 70 triệu.
- BANK-B: vẫn 20 triệu.
- CL-OUT-A: số dư ròng của ca bằng 0.
- CL-IN-B: còn Nợ 50 triệu.
- Tổng hai ngân hàng: 90 triệu.

Cần clear khoản Nợ CL-OUT-A của sao kê với khoản Có của payment theo thiết kế. Không dùng một payment khác cùng số tiền.

Khoản 50 triệu chưa có ở B được giải thích bằng tài khoản chờ nhận trong mô hình. Không ghi Nợ chi phí/Có trung gian để làm hết ngoại lệ.

### 8.3. Ngày 19–20: không có sự kiện mới

Nếu không có giao dịch mới và chưa có xác nhận B:

- A 70 triệu.
- B 20 triệu.
- CL-IN-B Nợ 50 triệu.
- Tổng hai ngân hàng vẫn 90 triệu.
- Trạng thái điều chuyển là đang chờ chân đến, có bằng chứng chân đi.

Không tự tạo một bút toán nhận tiền ngày 18 vì dự kiến lệnh “phải cùng ngày”. Nếu ngân hàng B thực sự chưa ghi có, việc ghi sớm có thể làm số dư B trong sổ vượt dữ liệu thực tế.

### 8.4. Ngày 21: B ghi có

Sao kê B xác nhận đúng tiền đến:

```text
Nợ BANK-B        50.000.000
    Có CL-IN-B               50.000.000
```

Kết quả:

- A vẫn 70 triệu.
- B: 20 + 50 = 70 triệu.
- CL-IN-B số dư ròng của ca bằng 0.
- Tổng ngân hàng trở lại 140 triệu.
- Không có doanh thu hoặc chi phí từ khoản gốc điều chuyển.

Kiểm tra clearing của CL-IN-B với khoản Nợ đã tạo ngày 17. Tiếp tục xác nhận cả hai trung gian không còn open item thuộc ca nếu tài khoản yêu cầu clearing.

### 8.5. Bảng số dư và cầu nối

Đơn vị: triệu VND. Số trung gian được ghi theo bên Nợ/Có.

| Mốc | BANK-A | BANK-B | Tổng BANK | CL-IN-B | CL-OUT-A |
| --- | ---: | ---: | ---: | --- | --- |
| Trước payment | 120 | 20 | 140 | 0 | 0 |
| Sau payment 17/12 | 120 | 20 | 140 | Nợ 50 | Có 50 |
| Sau A ngày 18 | 70 | 20 | 90 | Nợ 50 | 0 ròng |
| Cuối 20/12 | 70 | 20 | 90 | Nợ 50 | 0 ròng |
| Sau B ngày 21 | 70 | 70 | 140 | 0 ròng | 0 ròng |

Cầu nối về mặt đối chiếu trong ca:

```text
Sau payment, trước A:
Tổng BANK 140 + trung gian Nợ 50 - trung gian Có 50 = 140

Sau A, trước B:
Tổng BANK 90 + khoản chờ nhận 50 = 140

Sau B:
Tổng BANK 140 + trung gian ròng 0 = 140
```

Đây là cầu nối kiểm soát theo mô hình, không phải kết luận rằng toàn bộ “BANK + trung gian” đều là tiền sẵn sàng chi hoặc phải được trình bày cùng một chỉ tiêu báo cáo tài chính. Cách phân loại và sử dụng tiền phải theo thiết kế và bằng chứng tương ứng.

### 8.6. Biến động theo ngày và toàn khoảng

| Ngày | Chân A | Chân B | Tổng biến động ngân hàng |
| --- | ---: | ---: | ---: |
| 18/12 | -50 | 0 | -50 |
| 21/12 | 0 | +50 | +50 |
| Tổng 18–21/12 | -50 | +50 | 0 |

Nếu chỉ xem ngày 18, tổng giảm 50 triệu là đúng dữ kiện. Không xóa hoặc bù chân A khỏi báo cáo chỉ vì điều chuyển nội bộ sẽ có chân B sau đó.

Nếu xem toàn khoảng, không gọi +50 ở B là tiền thu từ khách hoặc doanh thu mới. Đây là chân nhận của cùng khoản nội bộ.

## 9. Ảnh hưởng đến khả năng chi ở tài khoản đích

Tổng tiền toàn công ty chưa trả lời được tài khoản B có đủ tiền cho nghĩa vụ riêng hay không.

Bài tập độc lập trên cùng trạng thái trước nhận, không ghi thêm vào số dư ca chính:

- B có 20 triệu.
- B dự kiến phải trả 35 triệu ngày 20/12.
- Khoản điều chuyển chỉ vào B ngày 21/12.
- Không có overdraft hoặc nguồn bổ sung được giả định.

```text
Nhu cầu ngày 20: 35 triệu
Số dư B trước nhận: 20 triệu
Phần chưa được tài trợ theo giả định: 15 triệu
```

Không được tính 50 triệu đang chuyển như đã có ở B để báo “đủ tiền”. Cũng không tự tạo khoản chi gây số âm thực tế nếu ngân hàng không cho phép. Đây là dấu hiệu cần điều chỉnh kế hoạch thanh khoản trước hạn.

Các lựa chọn nghiệp vụ cần được bộ phận có trách nhiệm đánh giá có thể gồm điều chỉnh thời điểm chuyển, nguồn thanh khoản khác hoặc lịch thanh toán. Bài không thực hiện chuyển tiền hay lựa chọn phương án tài trợ.

### 9.1. Số dư G/L, ledger, value date và available khác nhau

SAP phân biệt các loại số dư ngân hàng như ledger balance, value date balance và available balance. Khi đánh giá tiền sử dụng được, phải ghi rõ loại số dư và nguồn dữ liệu, không lấy số dư G/L làm bằng chứng duy nhất. [SAP Help — Manage Bank Account Balances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html)

Trong thực tế, 20 triệu trên sổ B chưa tự chứng minh available balance cũng là 20 triệu tại thời điểm hiện tại. Có thể có ràng buộc, pending hoặc dữ liệu khác cần xem.

Với ca học, phép thiếu 15 triệu chỉ dùng giả định đã cho. Không diễn giải như xác nhận ngân hàng về hạn mức hoặc khả năng chi thật.

### 9.2. Thời điểm dữ liệu khả dụng

Nếu sử dụng current available balance từ intraday hoặc instant balance trên release hỗ trợ, kiểm tra timestamp. SAP mô tả nguồn dữ liệu và thời điểm available trong chức năng liên quan. Không dùng một số dư từ hôm trước làm dữ liệu hiện thời mà không ghi độ mới. [SAP Help — New Balance Type Current Available Balance](https://help.sap.com/docs/PRODUCTS/ee9ee0ca4c3942068ea584d2f929b5b1/fe35a4b44c934677bb6ef041d7859668.html)

Không bật thêm chức năng chỉ để hoàn thành ca truy vết nếu phạm vi hệ thống chưa triển khai. Khi thiếu available balance, ghi rõ giới hạn của kết luận.

## 10. Quy trình đối chiếu trên sandbox

### 10.1. Chốt dữ liệu đầu

Trước thao tác:

1. Xác nhận cùng công ty và đúng hai account.
2. Ghi số dư đầu của từng sao kê/G/L tại cùng cơ sở ngày.
3. Ghi lệnh/payment và các bút toán trung gian đã có.
4. Xác nhận không có phí, ngoại tệ hoặc giao dịch khác trong ca.
5. Ghi trạng thái truyền/phê duyệt nếu có.
6. Ghi quy tắc sao kê và tham chiếu dự kiến dùng matching.
7. Chuẩn bị bảng kỳ vọng trước/sau.

Nếu đã có chứng từ bank main cho một chân, không tạo lại. Bắt đầu từ trạng thái thật rồi đối chiếu phần còn thiếu.

### 10.2. Kiểm tra từng sao kê

Với A và B, ghi riêng:

```text
Bank account:
Số/ngày sao kê:
Item:
Số tiền và chiều:
Booking date:
Value date:
Bank reference / payment reference:
Kênh và thời điểm nhập:
Trạng thái lưu / ghi sổ / clearing:
Journal entry:
```

SAP tách các công việc nhập tệp, quản lý sao kê và reprocess khoản chưa được tự động clearing. Vì vậy, thông báo import thành công không thay được bằng chứng journal entry và open item. [SAP Help — Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e042e6cb0bae4718ba0e025825f73e88.html)

Sau nhập, kiểm tra dữ liệu gốc và dữ liệu nội bộ: account, amount, dấu, ngày và tham chiếu. Nếu value date gốc đúng nhưng trường SAP sai, điều tra mapping thay vì yêu cầu ngân hàng sửa giao dịch.

### 10.3. Kiểm tra bút toán

Mở từng journal entry và so:

- Đúng BANK-A hoặc BANK-B.
- Đúng bên Nợ/Có.
- Đúng CL-OUT-A hoặc CL-IN-B.
- Đúng amount/currency.
- Đúng posting date và value date theo dữ kiện.
- Đúng tham chiếu/assignment để đối chiếu.
- Không có dòng expense/revenue bất ngờ.
- Không có chứng từ trùng hoặc đã đảo.

Một bút toán cân bằng tổng Nợ/Có chưa đủ chứng minh nghiệp vụ điều chuyển đúng. Nó vẫn có thể ghi sai tài khoản ngân hàng hoặc ghép sai transfer.

### 10.4. Kiểm tra khoản mục trung gian

Lọc theo ca và khóa đầy đủ, không chỉ G/L:

| Trung gian | Khoản đã tạo | Khoản đối ứng khi sao kê đến | Kết quả cần xem |
| --- | --- | --- | --- |
| CL-OUT-A | Có từ payment | Nợ từ sao kê A | Đúng cặp, số dư và clearing |
| CL-IN-B | Nợ từ payment | Có từ sao kê B | Đúng cặp, số dư và clearing |

Nếu có hai khoản 50 triệu của hai điều chuyển khác nhau, dùng reference và chứng từ nguồn để phân biệt. Không chọn khoản lâu nhất chỉ vì amount bằng nhau, trừ khi đó là chính sách đã phù hợp và có căn cứ cho phạm vi đang xét.

Nếu G/L có số dư ròng 0 nhưng các open item của ca còn mở, báo “đã khớp tiền nhưng chưa hoàn tất clearing”, không báo hoàn tất toàn bộ.

### 10.5. Lập cầu nối từng ngày

Mỗi mốc cần có:

```text
BANK-A theo sổ:
Sao kê A cùng mốc:
Chênh A và lý do:

BANK-B theo sổ:
Sao kê B cùng mốc:
Chênh B và lý do:

Trung gian chân đi:
Trung gian chân đến:
Khoản đang chờ ngân hàng:
Các chứng từ chưa ghi/đang lỗi:
```

Không bù chênh A bằng một khoản sai ở B để tổng công ty bằng 0. Hai tài khoản phải được kiểm chứng riêng.

## 11. Kiểm tra Cash Management và One Exposure khi hỗ trợ

### 11.1. Forecast và actual của hai chân

Trong đường accounting được SAP mô tả, bank clearing có thể là cash in transit; bank account là cash, với forecast/actual và certainty level tương ứng. Phải kiểm tra phân loại tài khoản theo giải pháp trước khi kỳ vọng dữ liệu tiền. [SAP Help — Integration of Accounting Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/87d0fa56cf3a495ce10000000a4450e5.html)

Với TR08, các câu hỏi kiểm chứng:

- Trước sao kê, hệ thống biểu diễn chân đi/chân đến dự kiến thế nào?
- Sau A, chân đi đã chuyển thành actual theo đường được triển khai chưa?
- Chân đến còn là forecast hay khoản chờ nào?
- Khi B xác nhận, forecast tương ứng có ngừng cộng thêm không?
- Cùng một dòng sao kê có được tiêu thụ đồng thời từ hai nguồn gây trùng không?

Không áp kỳ vọng “một transfer luôn đúng hai record” vì số dòng/góc nhìn và nguồn có thể khác. Kiểm tra tập dòng, tổng và liên kết.

### 11.2. Bộ lọc báo cáo

Ghi ít nhất:

- App/variant.
- Company code, cả A và B hoặc phạm vi tài khoản đang xem.
- Ngày bắt đầu/kết thúc và cơ sở ngày.
- Cash position, forecast hay actual; Cash Flow View for Accounting nếu có.
- Transaction/display currency.
- Certainty level, planning level/group, liquidity item.
- Snapshot hoặc thời điểm hiện hành.
- Tùy chọn xét reconciliation.
- Phạm vi account chưa gán nếu có.

Nếu báo cáo chỉ chọn B, chân A không xuất hiện là đúng phạm vi. Nếu chọn ngày 18–20, chưa có actual +50 của B ngày 21 cũng là đúng dữ kiện.

Cash Flow Analyzer cho phép xem tổng hợp cash position, forecast và actual cũng như chuyển tới chi tiết. Chọn đúng góc nhìn trước khi so số liệu ngày với số dư ngân hàng. [SAP Help — Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html)

### 11.3. Đối chiếu ba nguồn

Ở release hỗ trợ, Bank Account Balance Reconciliation with Drill Down giúp so bank statement, G/L và One Exposure, với các lựa chọn ngày/góc nhìn. Phải ghi tham số so sánh; một số chênh lệch có thể đến từ date dimension hoặc phạm vi hiển thị. [SAP Help — Bank Account Balance Reconciliation with Drill Down](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/078de85e58864cec9f2ba55fc7cbe10d.html)

Ví dụ cách đọc:

| Kiểm tra | Kết quả dự kiến cho ca |
| --- | --- |
| A cuối 18, cùng posting/booking basis | G/L A và sao kê A cùng 70 triệu sau xử lý |
| B cuối 18 | G/L B và bằng chứng ngân hàng B cùng 20 triệu trong giả định |
| B cuối 21 | G/L B và sao kê B cùng 70 triệu sau xử lý |
| Tổng actual 18–21 | -50 +50 =0, không tính lại forecast đã hoàn tất |
| Chờ nhận cuối 20 | Có giải thích 50 triệu qua trung gian/flow theo thiết kế |

Cột kỳ vọng không thay quan sát. Nếu One Exposure khác G/L, trước hết kiểm tra nguồn, chế độ cập nhật, thời điểm và bộ lọc; không tự sửa sao kê gốc đúng.

### 11.4. Reconciliation tiền khác clearing G/L

Cash flow reconciliation có thể dùng để nối forecast với bank statement flow trong phạm vi triển khai. SAP mô tả tùy chọn xét kết quả reconciliation có thể ẩn forecast đã được đối chiếu. Điều đó không tự chứng minh open item G/L đã được clear. [SAP Help — Cash Flows Reconciliation](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-gb/cash-flows-reconciliation)

Vì vậy, kiểm tra hai kết quả riêng:

1. Kế toán: khoản mục trung gian đã clear đúng chưa?
2. Phân tích tiền: forecast/actual có được phản ánh mà không tính lặp chưa?

Không dùng một màn hình để thay cả hai bằng chứng.

### 11.5. Nội bộ bằng 0 trên toàn khoảng không có nghĩa xóa dấu vết

Đối với phân tích loại dòng tiền, cần nhận diện đây là điều chuyển nội bộ của phạm vi đang xét. Có thể cần tách khỏi luồng thu/chi kinh doanh trong cách phân tích được phê duyệt.

Nhưng ở quản lý thanh khoản theo từng account và ngày, vẫn cần thấy A ra ngày 18 và B vào ngày 21. Nếu net toàn bộ về 0 ngay ngày 18, báo cáo có thể che thiếu tiền ở B hoặc rủi ro tiền đang chuyển.

Quyết định net, loại trừ hay trình bày riêng phải gắn mục đích báo cáo. Không tự gán một liquidity item duy nhất rồi mặc định nó xử lý đúng mọi góc nhìn.

## 12. Chẩn đoán các sai lệch thường gặp

| Triệu chứng | Kiểm tra trước | Hành động sau khi có căn cứ |
| --- | --- | --- |
| A đã trừ, B chưa thấy | B thực sự chưa nhận hay tệp chưa nhập? | Theo dõi ngân hàng hoặc xử lý dữ liệu còn thiếu |
| B có sao kê nhưng chưa ghi G/L | Item đã lưu, lỗi hạch toán hay chưa chạy? | Reprocess phần chưa hoàn thành |
| Trung gian còn 50 sau B | Sai G/L, sai reference, chỉ ghi BANK hay chưa clearing? | Hoàn tất đúng khoản, không ghi BANK lần nữa |
| G/L B cao hơn sao kê 50 | Có ghi nhận B sớm hoặc trùng? | Điều tra chứng từ và nguồn phát sinh |
| Hai chân khác currency/amount | Có FX, phí, tách/gộp hay ghép nhầm? | Tách nguyên nhân, không force clearing |
| Tổng công ty đúng nhưng A/B sai | Có bù sai tài khoản không? | Đối chiếu riêng từng account |
| Actual và forecast cùng cộng | Cập nhật/reconciliation/view có phù hợp? | Xác nhận vòng đời và cách tiêu thụ |
| Ngày SAP khác ngày gốc | Mapping, quy tắc ngày hay nhập tay? | Sửa đúng lớp có log |
| Đã Completed nhưng không có JE mong đợi | Trạng thái đang nói bước nào? | Xem category, log và chứng từ |
| Lệnh pending quá dự kiến | Gửi/reject/return hay thiếu chân? | Giao người phụ trách và thời hạn điều tra |

### 12.1. B chưa có dữ liệu không đồng nghĩa B chưa nhận

Nếu chỉ biết “không thấy trong SAP”, chưa thể kết luận ngân hàng đích chưa ghi có. Cần xem:

- Sao kê hoặc dữ liệu ngân hàng B đúng kỳ đã có chưa.
- Import log và số dòng.
- Thời gian nhận tệp.
- Trạng thái saved/posted/reprocess.
- Bộ lọc account/date và quyền dữ liệu.

Nếu ngân hàng đã ghi có ngày 18 nhưng tệp nhập ngày 21, vấn đề là độ trễ dữ liệu hoặc xử lý, khác ca ngân hàng thật sự ghi có ngày 21.

### 12.2. Không sửa value date hợp lệ để triệt chênh

SAP có Value Date Correction để kiểm tra/sửa ngày không đúng trong phạm vi hỗ trợ và có log. Chức năng đó không biến mọi chênh giữa value date và posting date thành lỗi. [SAP Help — Value Date Correction](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/40d3e9567538417aa00f52e1f9e6a9cf.html)

Trước sửa, cần chỉ ra:

- Ngày gốc nào là đúng.
- Trường nào sai và sai từ đâu.
- Quy tắc ngày nào đã tác động.
- Phạm vi chứng từ cần sửa.
- Kết quả phải đối chiếu lại sau sửa.

Nếu B đúng value date 21 theo dữ liệu ngân hàng, không đổi thành 18 chỉ để báo cáo cùng ngày với A.

### 12.3. Tránh ghi trùng khi reprocess

Nếu BANK-B đã được ghi nhưng clearing còn lỗi, thao tác tiếp theo nhằm hoàn tất phần thiếu phải được kiểm tra theo trạng thái thực. Không nhập lại nguyên sao kê hoặc tạo journal entry nhận tiền mới trước khi xem chứng từ cũ.

Nếu một tệp được gửi lại, kiểm tra cơ chế duplicate theo kênh và dữ liệu nguồn. Không đổi header/date để vượt thông báo trùng.

### 12.4. Khi chờ quá thời hạn dự kiến

Lập hồ sơ ngoại lệ gồm:

```text
Transfer:
Ngày A đã trừ:
Ngày B dự kiến nhận:
Ngày đánh giá:
Số ngày chờ theo quy ước nội bộ:
Amount/currency:
Bằng chứng A:
Bằng chứng B mới nhất:
Trạng thái gửi/ngân hàng:
Người phụ trách:
Lần kiểm tra tiếp:
```

Độ lệch 3 ngày lịch không mặc định bằng 3 ngày làm việc. Dùng lịch và cam kết dịch vụ đã được xác nhận trong quy trình. Không tự đặt một số ngày phổ quát rồi kết luận mọi khoản vượt số đó là thất thoát.

## 13. Các biến thể cần tách dữ kiện

### 13.1. Phí trừ riêng

Ca độc lập: A chuyển gốc 50 triệu sang B, B nhận đủ 50 triệu; A còn bị trừ phí 100 nghìn thành dòng riêng.

Khi đó:

```text
Tổng giảm A = 50.100.000
Tổng tăng B = 50.000.000
Chênh toàn khoảng = 100.000 phí có căn cứ
```

Phí cần tài khoản và dữ liệu chi phí theo thiết kế. Không để nó lẫn thành khoản điều chuyển chưa nhận 100 nghìn.

Không cộng phí này vào ca TR08, vốn giả định không phí.

### 13.2. Phí trừ vào tiền nhận

Ca độc lập: gốc theo lệnh 50 triệu, A bị trừ 50 triệu, B chỉ nhận 49,9 triệu. Có chứng từ xác nhận 100 nghìn là phí doanh nghiệp chịu.

Về kinh tế, cần giải thích đủ:

```text
Tiền B nhận 49,9 triệu
+ phí có căn cứ 0,1 triệu
= gốc điều chuyển 50 triệu
```

Bút toán và vị trí ghi phí phụ thuộc thiết kế. Nếu chưa có bằng chứng phí, không tự ghi chi phí 100 nghìn để force clearing. Nó có thể là ghép nhầm, nhận thiếu hoặc giao dịch khác.

### 13.3. Ngoại tệ

Nếu A chuyển EUR và B nhận VND, không so hai con số danh nghĩa rồi kỳ vọng tổng bằng 0.

Cần thêm:

- Đồng tiền gốc, số gốc và số thực nhận.
- Tỷ giá giao dịch, ngày và nguồn tỷ giá.
- Amount ở đồng tiền công ty.
- Phí, chênh tỷ giá và dữ liệu settlement.
- Tài khoản trung gian và cách clearing/đánh giá liên quan.

Không tự ghi toàn bộ chênh lệch VND là phí ngân hàng. Ca ngoại tệ phải có đặc tả riêng và kiểm chứng theo thiết kế SAP đang dùng.

### 13.4. Liên công ty

Nếu A thuộc công ty X, B thuộc công ty Y, giao dịch không còn chỉ là di chuyển giữa hai bank account của cùng sổ. Cần xác định quan hệ intercompany, chứng từ hai bên, khoản phải thu/phải trả nội bộ và phạm vi hợp nhất.

Có thể tổng tiền trong phạm vi tập đoàn trở lại như cũ sau hoàn tất, nhưng mỗi công ty có biến động và nghĩa vụ riêng. Không lấy bút toán cùng company code của TR08 áp nguyên cho hai pháp nhân.

### 13.5. Ghi nợ cuối kỳ, ghi có đầu kỳ sau

Ca độc lập: A giảm ngày 31/12, B tăng ngày 02/01. Tại 31/12, cần giữ bằng chứng tiền đang chuyển và đối chiếu nguồn/đích theo cùng key date.

Không dời chân B về 31/12 chỉ để tổng ngân hàng bằng trước điều chuyển nếu ngân hàng thực tế chưa ghi có và không có căn cứ ghi nhận theo thiết kế. Cũng không ghi chi phí toàn bộ khoản gốc ngày 31/12 rồi doanh thu ngày 02/01.

Việc trình bày cuối kỳ phải dựa trên chính sách và thiết kế của doanh nghiệp. Bài chỉ yêu cầu lập cầu nối, giữ nguyên dữ liệu gốc và nêu khoản chưa hoàn tất.

### 13.6. Tiền bị trả lại

Nếu A đã bị trừ rồi nhận lại, nhưng B chưa từng ghi có:

- Liên kết return với lệnh gốc.
- Kiểm tra khoản refund/return thực tế ở A.
- Xử lý payment/trung gian bằng quy trình phù hợp.
- Tách phí nếu có.
- Không tạo một dòng nhận tại B để làm khép cặp điều chuyển.

Ngược lại, nếu B đã nhận rồi trả lại, có thêm sự kiện và chứng từ khác. Không dùng cùng giả định với ca chưa từng đến B.

## 14. Bài tập mở rộng độc lập

Không cộng các ca này vào số dư TR08.

### 14.1. Đề bài

**Ca A — tệp đến muộn.** A và B đều được ngân hàng ghi nhận ngày 18. Sao kê A nhập ngày 18, sao kê B chỉ nhập ngày 21. Người dùng nói tiền đang chuyển 3 ngày. Cần kiểm tra và sửa cách kết luận thế nào?

**Ca B — hai điều chuyển cùng tiền.** TR-X và TR-Y đều 50 triệu từ A sang B trong ngày 18. B có hai khoản nhận ngày 21, một reference khớp TR-X, một reference khác chưa rõ. Có được clear cả hai theo FIFO chỉ vì đủ tổng 100 triệu không?

**Ca C — net 0 nhưng còn chờ.** Payment đã ghi Nợ CL-IN-B 50/Có CL-OUT-A 50; chưa có sao kê. Tổng trung gian bằng 0. Có được đánh dấu hoàn tất không?

**Ca D — B nhận thiếu.** A bị trừ 50 triệu, B nhận 49,8 triệu, chưa có chứng từ phí. Người dùng muốn ghi phí 200 nghìn. Cần làm gì trước?

**Ca E — khác value date.** Hai sao kê booking date ngày 18 đều có đủ hai chân 50 triệu, nhưng value date A là 18, B là 21. Có được coi mọi loại số dư đều phải bằng nhau ở ngày 18 không?

**Ca F — reprocess.** B đã có JE Nợ BANK-B/Có CL-IN-B 50 triệu, nhưng khoản trung gian chưa clear. Người dùng định post lại JE. Chỉ ra rủi ro và bước kiểm tra.

**Ca G — cuối năm.** A ghi nợ 31/12, B ghi có 02/01; amount 80 triệu, không phí. Hãy nêu cầu nối tại 31/12 và chứng từ cần kiểm tra sau 02/01.

### 14.2. Gợi ý tự đối chiếu

**Ca A.** Phân biệt thời gian tiền di chuyển với thời gian dữ liệu đến SAP. Kiểm tra booking/value date gốc của B, thời gian nhập và posting date. Nếu ngân hàng B đã ghi có ngày 18, chưa có căn cứ nói ngân hàng giữ tiền đến 21. Báo cáo lịch sử theo SAP có thể cần giải thích độ trễ dữ liệu và cơ sở ngày.

**Ca B.** Chưa đủ căn cứ cho khoản chưa rõ. Cần nối payment/file/bank references và xác nhận từng nghĩa vụ. Tổng 100 triệu đúng không chứng minh từng khoản clear đúng. Chỉ áp cơ chế phân bổ khi nó phù hợp chính sách và không có bằng chứng mâu thuẫn; không dùng FIFO để lấp thiếu danh tính.

**Ca C.** Không. Đó là hai chân chờ, một Nợ một Có bằng nhau. Cần bằng chứng A và B từ ngân hàng, bút toán tương ứng và clearing nếu yêu cầu. Tổng đại số bằng 0 không thay hoàn tất vòng đời.

**Ca D.** Xác minh phí, amount gốc, account, currency và khả năng ghép nhầm/tách dòng. Khi chưa có chứng từ, giữ phần chênh có người xử lý; không tự ghi expense để làm hết open item.

**Ca E.** Không. Ledger theo booking và phân tích theo value date có thể khác. Ghi rõ loại số dư, nguồn và cách tính của báo cáo. Available balance cần dữ liệu riêng; không tự suy từ booking hoặc value date một mình.

**Ca F.** Post lại có thể tăng BANK-B lần hai. Mở JE đã có, đối chiếu statement item, trạng thái đảo, khoản Nợ/Có CL-IN-B và clearing. Dùng đường hoàn tất phần thiếu được hỗ trợ. Không tạo lại biến động ngân hàng.

**Ca G.** Tại 31/12, ngân hàng nguồn đã giảm 80 triệu; chân nhận chưa có bằng chứng, cần khoản/cầu nối tiền đang chuyển theo mô hình được triển khai. Sau 02/01, kiểm tra B nhận đúng 80 triệu, reference liên kết, JE ngày phù hợp và trung gian được giải quyết. Không biến gốc điều chuyển thành chi phí/doanh thu chỉ do qua năm.

## 15. Hồ sơ và tiêu chí hoàn thành

### 15.1. Mẫu hồ sơ

```text
Mã ca:
Sản phẩm / edition / release:
Company code(s):
Currency:
Key date và cơ sở ngày:
Thời điểm kiểm tra / múi giờ:

Lệnh gốc:
Transfer/payment request ID:
Account nguồn / đích:
Amount:
Ngày yêu cầu:
Trạng thái gửi / phê duyệt:
Payment document và năm/khoản mục:

Chân đi:
Statement/item:
Booking / posting / value date:
Amount/currency:
Reference:
Journal entry:
Trung gian và clearing:

Chân đến:
Statement/item:
Booking / posting / value date:
Amount/currency:
Reference:
Journal entry:
Trung gian và clearing:

Cầu nối:
Số dư đầu A / B:
Số dư cuối A / B:
Khoản đang chuyển:
Phí / FX / ngoại lệ:
Tập open item còn lại:

Cash Management nếu áp dụng:
Nguồn / view / date basis:
Forecast / actual:
Bộ lọc / snapshot / reconciliation:
Tổng và bằng chứng không tính lặp:

Kết quả:
Kỳ vọng:
Quan sát:
Sai lệch đã giải thích:
Phần chưa có bằng chứng:
Người phụ trách / bước tiếp:
```

### 15.2. Bảng nghiệm thu TR08

| Hạng mục | Kỳ vọng | Quan sát trên SAP |
| --- | --- | --- |
| Payment ngày 17 | Hai trung gian 50 triệu, BANK chưa đổi | Người học điền |
| A sau 18 | BANK-A 70 triệu | Người học điền |
| B trước 21 | BANK-B 20 triệu theo dữ kiện ca | Người học điền |
| Chờ nhận trước 21 | CL-IN-B Nợ 50 triệu có liên kết | Người học điền |
| B sau 21 | BANK-B 70 triệu | Người học điền |
| Tổng BANK sau hoàn tất | 140 triệu | Người học điền |
| Trung gian sau hoàn tất | Hết số dư của ca và clearing đúng nếu áp dụng | Người học điền |
| Gốc điều chuyển qua P&L | Không có | Người học điền |
| Vòng đời Cash Management | Không tính thêm forecast đã hoàn tất | Người học điền |
| Hai chân | Đúng reference và account, không chỉ đúng amount | Người học điền |

Nếu chưa chạy, ghi “chưa xác minh trên SAP”. Nếu không có chức năng Cash Management, ghi giới hạn thay vì tự điền đạt.

Một kết luận đạt yêu cầu phải nói rõ: chân đi đã được xác nhận ngày nào, chân đến ngày nào, khoản chờ được phản ánh ở đâu, mỗi ngân hàng khớp bao nhiêu và clearing hoàn tất bằng chứng nào. Với TR08, hai ngân hàng có tổng 90 triệu trong khoảng 18–20, cùng khoản chờ nhận 50 triệu được giải thích; sau ngày 21 tổng ngân hàng là 140 triệu. Chênh ngày được giữ và theo dõi đúng bản chất thay vì che bằng bút toán thu/chi mới.
