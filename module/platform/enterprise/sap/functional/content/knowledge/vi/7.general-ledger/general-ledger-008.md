# Kiểm chứng bút toán thủ công, bút toán tự động và chứng từ đảo

## Mục tiêu bài học

Một journal entry cân Nợ/Có chưa đủ để kết luận nghiệp vụ đúng. Người làm SAP Functional cần chứng minh bút toán được tạo từ đúng nguồn, ở đúng công ty, ledger, kỳ, tài khoản và đối tượng nhận chi phí. Khi đảo, còn phải kiểm tra chứng từ gốc, chứng từ đảo và trạng thái của quy trình nguồn.

Sau bài học này, bạn có thể:

- Lập kỳ vọng kế toán trước khi tạo bút toán.
- Kiểm tra riêng bút toán GL thủ công và bút toán phát sinh từ phân hệ khác.
- Phân biệt mô phỏng, lưu tạm, hạch toán, clearing và reversal.
- Chọn điểm khởi tạo đảo theo nguồn chứng từ.
- Đối chiếu số tiền, lượng, kỳ và liên kết sau đảo.
- Phát hiện cách sửa làm số dư đúng nhưng để lại dữ liệu nguồn hoặc tổng phát sinh sai.

Các ca dưới đây là dữ liệu học tập độc lập, không cộng dồn. Tên tài khoản là vai trò kế toán, không phải số G/L chuẩn phải nhập. Mã công ty, vật tư và trung tâm chi phí là quy ước; dùng bộ dữ liệu được cấp khi thực hành. Bài không báo cáo đã chạy bút toán trên một hệ thống SAP thực tế.

## 1. Ba loại bút toán, một nguyên tắc kiểm chứng

| Nhóm | Cách phát sinh trong bài | Điểm cần chứng minh |
|---|---|---|
| Thủ công | Người dùng nhập journal entry GL | Dữ liệu nhập có căn cứ và được ghi đúng phạm vi |
| Tự động từ nghiệp vụ | Nhận hàng MM tạo chứng từ kế toán | Dữ liệu nguồn và quy tắc xác định tài khoản tạo đúng kết quả |
| Đảo | Chức năng reversal/cancellation phù hợp tạo chứng từ xử lý ngược | Đảo đúng đối tượng, đúng ngày, đúng liên kết và trạng thái nguồn |

“Tự động” không có nghĩa không có con người thao tác. Người kho có thể chủ động post nhận hàng, còn hệ thống tự xác định bút toán FI. Ngược lại, một file nhập journal entry không nhất thiết thuộc cùng cơ chế với bút toán tự động từ MM.

Cũng cần phân biệt bút toán đảo được lập lịch với bút toán tự động từ một giao dịch nghiệp vụ. Hai loại có nguồn, điều kiện và bằng chứng hoàn tất khác nhau.

### 1.1. Cân Nợ/Có là điều kiện cần

Một bút toán Nợ chi phí 1.200.000 VND, Có tài khoản đối ứng 1.200.000 VND có thể cân nhưng vẫn sai vì:

- Thuộc company code khác.
- Ghi sai kỳ.
- Dùng sai tài khoản chi phí.
- Gán sai cost center.
- Dùng sai currency type hoặc số tiền quy đổi.
- Được tạo trùng.
- Đã ghi thủ công một nghiệp vụ đáng lẽ phải xử lý qua chứng từ nguồn.

Kiểm chứng phải bắt đầu từ nghiệp vụ thực, không chỉ từ số tổng của journal entry.

### 1.2. Không gom các trạng thái thành “đã lưu”

| Trạng thái | Điều cần hiểu |
|---|---|
| Mô phỏng | Kết quả kiểm tra/hiển thị trước khi post; chưa phải bằng chứng sổ cái đã được cập nhật |
| Nháp, held hoặc parked | Trạng thái lưu theo ứng dụng; không được coi là đã hạch toán chỉ vì có định danh |
| Posted | Đã ghi sổ theo chức năng; cần đọc nội dung và phạm vi |
| Cleared | Các open item đã được đối trừ theo chứng từ clearing; không đồng nghĩa đã đảo |
| Reversed/canceled | Đã có xử lý đảo/hủy theo quy trình; cần đọc liên kết và chứng từ phát sinh |
| Scheduled | Công việc đã được lên lịch; cần kiểm tra thực thi và kết quả thực tế |

Không xóa một bản nháp rồi gọi đó là “đảo bút toán”, vì chưa có cùng loại tác động kế toán. Không sửa text của một chứng từ đã post rồi cho rằng số tiền hoặc tài khoản gốc đã được sửa.

## 2. Lập kỳ vọng trước thao tác

Một bảng kỳ vọng nên có:

| Nội dung | Dữ liệu cần xác định |
|---|---|
| Nguồn nghiệp vụ | Hồ sơ, chứng từ hoặc sự kiện làm phát sinh bút toán |
| Công ty và ledger | Phạm vi cần được cập nhật |
| Ngày và kỳ | Document date, posting date, fiscal year/period |
| Tiền tệ | Currency key, currency type và quy tắc quy đổi |
| Tài khoản | Vai trò Nợ/Có và G/L đã được xác nhận |
| Đối tượng bổ sung | Cost center, profit center, order hoặc đối tượng khác nếu cần |
| Lượng và giá | Đơn vị, đơn vị giá và phép tính |
| Tác động số dư | Tài khoản nào tăng/giảm và bao nhiêu |
| Trạng thái | Kết quả sau post và sau đảo cần có |
| Chứng từ liên quan | Số hoặc loại tham chiếu sẽ dùng để truy vết |

Kỳ vọng phải lấy từ căn cứ độc lập với kết quả SAP. Nếu sao chép journal entry vừa tạo vào cột “mong đợi”, bạn chưa có phép kiểm tra.

Với quy trình nhiều bước, tách kỳ vọng từng sự kiện. Đơn mua hàng, nhận hàng và hóa đơn có vai trò khác nhau; không đòi một chứng từ kế toán phải xuất hiện ở mọi bước.

## 3. Điều kiện môi trường cho các ca

Trước khi thực hành, xác nhận:

- Đúng môi trường, company code và ledger.
- Tài khoản dùng cho ca có cấu trúc, trạng thái và field status phù hợp.
- Người dùng có quyền tạo, xem và đảo trong phạm vi cần thiết.
- Các posting period, quyền điều chỉnh và điều kiện MM/CO liên quan đã được chuẩn bị.
- Đối tượng nhận chi phí và dữ liệu tổ chức còn hiệu lực.
- Có một dấu tham chiếu riêng cho từng ca để tìm chứng từ.
- Không có thao tác khác làm thay đổi cùng dữ liệu trong khoảng đối chiếu, hoặc có lịch sử đủ để tách tác động.
- Có người phụ trách xử lý chứng từ thử phát sinh ngoài kế hoạch.

Nếu thiếu một điều kiện, ghi rõ điều gì chưa xác minh. Không mở cả năm, bỏ kiểm tra hoặc cấp mọi quyền chỉ để làm ca chạy được.

Các tài khoản khóa hạch toán thủ công, tài khoản đối chiếu hoặc tài khoản chỉ tự động có quy tắc riêng. SAP nêu Post General Journal Entries không cung cấp các tài khoản thuộc các trường hợp bị chặn theo thiết lập của chúng. Không bỏ cờ kiểm soát để dùng một tài khoản tự động cho ca GL thủ công. [SAP Help – Post General Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/950f8054747b053de10000000a441470.html?q=extension+ledger).

## 4. Ca A — Kiểm chứng bút toán GL thủ công

### 4.1. Dữ kiện và giả định

Ca minh họa ghi nhận một khoản chi phí phải trả; chưa có hóa đơn nhà cung cấp và chưa có thanh toán.

| Thành phần | Giá trị |
|---|---|
| Company code | C100 |
| Ledger kiểm tra | 0L |
| Tiền chứng từ/company code | VND/VND |
| Posting date | 15/12/2026 |
| Năm tài chính | Trùng năm dương lịch trong ca |
| Kỳ | 12/2026 |
| Giá trị | 1.200.000 VND |
| Tài khoản Nợ | G/L chi phí dịch vụ được phép nhập tay |
| Đối tượng chi phí | Cost center CC-A còn hiệu lực |
| Tài khoản Có | G/L chi phí phải trả phù hợp, không phải tài khoản đối chiếu nhà cung cấp |
| Thuế | Không phát sinh trong nghiệp vụ giả định này |
| Tham chiếu | LAB-GL-A |
| Đảo sau đó | Có, thực hiện tại phần ca C với cùng chứng từ |

Không chọn một tài khoản thuế hoặc công nợ tự động rồi gắn nhãn “không thuế”. Tài khoản được cấp phải phù hợp với bản chất nghiệp vụ của ca.

Kỳ vọng:

| Dòng | Tài khoản/đối tượng | Nợ | Có |
|---|---|---:|---:|
| 1 | Chi phí dịch vụ, CC-A | 1.200.000 | 0 |
| 2 | Chi phí phải trả | 0 | 1.200.000 |
| Tổng | VND | 1.200.000 | 1.200.000 |

Đây là một bút toán GL. Không tạo thêm open item nhà cung cấp hoặc dòng ngân hàng trong ca.

### 4.2. Nhập và kiểm tra trước post

Dùng Post General Journal Entries hoặc ứng dụng phù hợp của edition/release. Nhập loại chứng từ được cấp cho ca, công ty, ngày, tiền và tham chiếu. Sau đó nhập các dòng tài khoản và cost center.

Kiểm tra:

1. Company code C100 và ngày 15/12/2026.
2. Kỳ 12/2026 theo FYV của ca.
3. Giá trị và đơn vị tiền, không nhầm đơn vị nghìn.
4. Tài khoản Nợ/Có đúng vai trò.
5. CC-A nằm trên dòng chi phí phù hợp.
6. Các trường bắt buộc khác, gồm profit center nếu thiết kế yêu cầu.
7. Tổng Nợ bằng Có.
8. Không có dòng thuế hoặc dòng tự động ngoài kỳ vọng mà chưa được giải thích.

Nếu dùng simulation, lưu kết quả đó như bằng chứng trước post. Không mặc định simulation cho thấy đầy đủ mọi dòng ledger trong mọi ứng dụng; đọc chức năng của phiên bản đang dùng.

### 4.3. Post và đọc lại bằng định danh đầy đủ

Sau post, ghi số journal entry thực tế, company code và fiscal year. Một số chứng từ đơn lẻ không đủ nhận diện trong toàn hệ thống; cùng số có thể xuất hiện trong phạm vi khác.

Mở lại chứng từ theo định danh đã ghi và đọc:

| Nhóm | Nội dung đối chiếu |
|---|---|
| Header | Công ty, ngày, kỳ, loại, tiền tệ, text và reference |
| Ledger | Ledger hoặc ledger group được cập nhật theo thiết lập |
| Line item | Tài khoản, Nợ/Có, amount và đối tượng bổ sung |
| Currency | Amount của từng currency type cần kiểm tra |
| Status | Posted và chưa đảo ở thời điểm này |
| Người/thời điểm | Phù hợp lần thực hiện được ghi nhận |
| Tham chiếu | LAB-GL-A giúp tách khỏi chứng từ khác |

Nếu hệ thống có nhiều ledger hoặc tiền tệ song song, kiểm tra chúng theo phạm vi thiết kế. Không suy chỉ thấy 0L nghĩa các ledger khác chắc chắn không được cập nhật; cần đọc phạm vi thực tế.

### 4.4. Đối chiếu với báo cáo số phát sinh

Lọc đúng company code, ledger, năm/kỳ, tài khoản và tiền tệ. Dùng tham chiếu hoặc số chứng từ để drill down.

Kỳ vọng phần phát sinh riêng của ca:

- Chi phí dịch vụ tăng Nợ 1.200.000 VND.
- Chi phí phải trả tăng Có 1.200.000 VND.
- CC-A nhận chi phí theo cấu trúc dữ liệu của ca.
- Không xuất hiện chứng từ trùng cùng mục đích.

Không đòi tổng số dư tài khoản bằng đúng 1.200.000 nếu tài khoản đã có nghiệp vụ khác. So phần phát sinh hoặc tách line item của ca.

## 5. Ca B — Kiểm chứng bút toán tự động từ nhận hàng

### 5.1. Dữ kiện và giả định

Ca độc lập với ca A:

| Thành phần | Giá trị/điều kiện |
|---|---|
| Company code | C200 |
| Nhà máy/vị trí | P200 / S001 |
| Vật tư | MAT-B, vật tư tồn kho có định giá |
| Đơn vị | EA |
| Tồn đầu | 30 EA |
| Giá định giá | Standard price 200.000 VND cho 1 EA |
| Đơn mua hàng | 10 EA, giá thuần 200.000 VND/EA |
| Nhận hàng | 10 EA, nhận vào tồn có định giá theo luồng được cấp |
| Tiền tệ | VND cho cả phép đối chiếu nguồn và company code |
| Ngày | 15/12/2026, các điều kiện kỳ phù hợp đều đáp ứng |
| Chi phí phụ/chênh lệch giá | Không có trong ca |
| Hóa đơn và chuyển động tiếp theo | Chưa phát sinh |
| Tham chiếu | LAB-MM-B |

Không dùng ca này để mô tả nhận hàng không định giá, vật tư tiêu hao hoặc vật tư dùng moving average price có thay đổi giá. Những trường hợp ấy cần kỳ vọng riêng.

Kỳ vọng lượng và giá trị:

- Giá trị nhận: 10 × 200.000 = **2.000.000 VND**.
- Tồn sau nhận: 30 + 10 = **40 EA**.
- Giá trị tồn đầu theo giả định: 30 × 200.000 = **6.000.000 VND**.
- Giá trị tồn sau theo giả định: 40 × 200.000 = **8.000.000 VND**.

Bút toán tổng quát của ca:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tồn kho | 2.000.000 | 0 |
| GR/IR | 0 | 2.000.000 |

SAP mô tả goods receipt tạo material document và chứng từ FI ghi Nợ tồn kho hoặc tiêu hao theo nghiệp vụ, Có GR/IR; invoice receipt là bước khác với bút toán riêng. Bài chọn nhánh nhận vào tồn kho có định giá và các giả định nêu trên. [SAP Learning – Managing Closing Activities in Materials Management](https://learning.sap.com/courses/configuring-the-financial-closing-in-sap-s-4hana/managing-closing-activities-in-materials-management).

### 5.2. Kiểm tra trước khi nhận

Đọc đơn mua hàng và dữ liệu chủ:

- Đúng vật tư, nhà máy và đơn vị.
- Lượng mở và giá/đơn vị giá đúng.
- Không có account assignment làm ca chuyển sang tiêu hao.
- Valuation class và dữ liệu định giá phù hợp.
- Các tài khoản tự động được xác nhận theo thiết kế.
- Tồn đầu 30 EA được đọc theo đúng vị trí và loại tồn.

G/L tự động cần được truy về tổ hợp quy tắc liên quan, không chỉ đọc một bảng ánh xạ có tên “inventory”. Không đổi valuation class chỉ để ra một tài khoản mong muốn nếu phân loại vật tư thực tế đang có căn cứ khác.

### 5.3. Post nhận hàng từ đúng chứng từ nguồn

Thực hiện nhận hàng có tham chiếu đúng dòng đơn mua hàng, theo ứng dụng được cấp. Ghi số material document và năm chứng từ; mở các chứng từ kế toán liên quan từ nguồn.

Đối chiếu:

1. Material document ghi 10 EA ở P200/S001.
2. Đơn mua hàng có lịch sử nhận đúng chứng từ đó.
3. Journal entry liên kết đúng nguồn, company code và ngày.
4. Tổng Nợ tồn kho/Có GR/IR là 2.000.000 VND theo ca.
5. Tồn tăng đúng 10 EA, giá trị tăng đúng theo giả định.
6. Không có thêm khoản chênh lệch hoặc dòng ngoài kỳ vọng chưa được giải thích.

Tự động xác định tài khoản không làm bút toán mặc nhiên đúng. Hệ thống có thể chạy đúng quy tắc nhưng dữ liệu chủ dẫn đến tổ hợp sai so với nghiệp vụ mong đợi.

### 5.4. Vì sao không sửa bằng GL thủ công?

Nếu nhận hàng vào sai vị trí hoặc sai lượng, một bút toán GL đối ứng không sửa được material document và lịch sử PO. Ngược lại, sửa chỉ lượng kho bằng một giao dịch không phù hợp cũng không bảo đảm tài chính trở về đúng trạng thái.

Với GR/IR trong Public Edition, SAP có kiểm soát hạch toán thủ công và quy trình đối chiếu chuyên biệt. Không bỏ cờ chỉ tự động để ghi bù một chênh lệch chưa được phân tích. [SAP KBA 3094021 – Manual postings to GR/IR accounts are not allowed](https://userapps.support.sap.com/sap/support/knowledge/en/3094021).

Ca cần được kiểm tra và điều chỉnh từ nghiệp vụ nguồn theo trạng thái thực tế, thay vì làm số dư GL đẹp hơn trong khi dữ liệu mua hàng vẫn sai.

## 6. Chọn đúng cách đảo theo nguồn

### 6.1. Đảo không phải xóa lịch sử

Một reversal/cancellation thường tạo chứng từ xử lý ngược và giữ được dấu vết liên quan. Chứng từ gốc vẫn cần truy vết được; không được kết luận “đã biến mất” chỉ vì báo cáo lọc bỏ chứng từ đã đảo.

Một bút toán đối ứng tự nhập có thể làm net bằng 0 nhưng chưa tạo cùng trạng thái reversal hoặc liên kết với chứng từ gốc. Vì vậy cần phân biệt:

| Cách xử lý | Điều cần kiểm tra |
|---|---|
| Đảo bằng chức năng của nguồn | Liên kết, trạng thái và tác động kế toán/nghiệp vụ |
| Nhập bút toán đối ứng thủ công | Mục đích, khả năng được phép và các trạng thái nguồn còn nguyên |
| Credit memo | Nghiệp vụ giảm/trả lại có thể có ý nghĩa khác hủy toàn bộ |
| Reset clearing | Mở lại các open item đã đối trừ; khác đảo bút toán gốc |
| Hủy bản nháp | Xử lý dữ liệu chưa post; không phải đảo journal entry đã ghi sổ |

### 6.2. Bảng định hướng theo nguồn

| Nguồn | Điểm bắt đầu cần xem xét |
|---|---|
| GL nhập trực tiếp | Ứng dụng quản lý/đảo journal entry phù hợp |
| Nhận hoặc xuất hàng MM | Chức năng reversal/cancellation của goods movement liên quan |
| Hóa đơn mua hàng logistics | Chức năng đảo của quy trình invoice tương ứng |
| Billing SD | Chức năng hủy billing theo trạng thái |
| Tài sản, sản xuất, CO | Chức năng nguồn hoặc quy trình chuyên biệt được hỗ trợ |
| Chứng từ đã clearing | Đánh giá clearing và nghiệp vụ thanh toán trước khi chọn cách xử lý |

SAP nêu các chứng từ có nguồn như goods issue hoặc customer invoice không được đảo trực tiếp như GL thông thường trong Manage Journal Entries; nút Reverse có thể không khả dụng do loại nguồn. Đây có thể là hành vi đúng, không phải lỗi cần mở quyền rộng hơn. [SAP KBA 2886994 – Reverse button greyed out in Manage Journal Entries](https://userapps.support.sap.com/sap/support/knowledge/en/2886994).

Không suy rằng mọi chứng từ “tự động” đều không được đảo ở FI. Một journal entry từ nguồn FI được hỗ trợ có thể có chức năng reversal riêng. Cần đọc reference document type, category và điều kiện ứng dụng thực tế.

## 7. Ca C — Đảo bút toán GL thủ công

Ca này tiếp tục đúng chứng từ của ca A; không áp dụng số tiền của ca B.

### 7.1. Kiểm tra điều kiện trước đảo

Giả sử phát hiện khoản 1.200.000 VND ở ca A ghi nhận không đúng căn cứ, cần đảo toàn bộ. Điều kiện học tập:

- Chứng từ chưa bị đảo.
- Không có clearing hoặc bước phụ thuộc ngăn reversal.
- Posting date đảo là 16/12/2026.
- Kỳ 12/2026 phù hợp và người dùng đủ quyền.
- Dữ liệu tài khoản, cost center cùng các trường liên quan còn hợp lệ.
- Dùng reversal reason của môi trường cho phép hành động và ngày đảo cần thiết.
- Thực hiện normal reversal; không bật negative posting cho ca này.

Không chọn mã reversal reason từ một ví dụ khác theo số thứ tự. Đọc ý nghĩa và cấu hình của reason thực tế; mã “01” ở một môi trường không phải cam kết hành vi cho mọi hệ thống.

### 7.2. Chọn chính xác chứng từ và đảo

Tìm journal entry bằng công ty, năm và số thực tế của ca A. Mở chi tiết để đọc lại nguồn, amount và trạng thái trước khi chọn Reverse.

Trong hộp thoại, kiểm tra reversal reason, posting date và các thông tin cần thiết. Chỉ đảo chứng từ đã chọn. Không dùng chức năng theo toàn bộ bộ lọc nếu nhiệm vụ chỉ có một chứng từ.

SAP Help phân biệt Reverse Selected và Reverse Filtered, đồng thời lưu ý nếu không chỉ định posting date thì ngày của chứng từ đảo có thể theo ngày nguồn. Khi kỳ cũ đã đóng cần chỉ định ngày hợp lệ ở kỳ mở theo quy trình. [SAP Help – Copy, Edit, and Reverse Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/412ef56e10974985b8e714f4e0783504.html?locale=en-US&q=reset+transaction+data&state=PRODUCTION&version=2608.500).

Sau khi thực hiện, ghi định danh chứng từ đảo thật và đọc lại cả hai chứng từ.

### 7.3. Kỳ vọng normal reversal

| Chứng từ | Nợ | Có |
|---|---|---|
| Gốc, 15/12 | Chi phí dịch vụ 1.200.000 | Chi phí phải trả 1.200.000 |
| Đảo, 16/12 | Chi phí phải trả 1.200.000 | Chi phí dịch vụ 1.200.000 |

Kết quả của riêng cặp chứng từ trong cùng kỳ:

- Tác động net lên chi phí: **0 VND**.
- Tác động net lên chi phí phải trả: **0 VND**.
- Tổng phát sinh Nợ và Có của mỗi tài khoản vẫn phản ánh cả hai bút toán.
- Hai chứng từ có liên kết/trạng thái reversal phù hợp.
- CC-A không còn chi phí net từ cặp này trong phạm vi đối chiếu.
- Không có một bút toán thứ ba được tạo do thử lại.

Nếu cần post lại nghiệp vụ đúng, đó là bước tiếp theo với căn cứ và dữ kiện mới. Đảo thành công chưa tự tạo bút toán thay thế.

### 7.4. Đảo khác kỳ

Ví dụ độc lập về tác động thời gian: chi phí 1.200.000 VND ghi vào 30/11/2026; kỳ 11 đóng. Đảo tại ngày 05/12/2026 theo quyết định nghiệp vụ và reason phù hợp.

| Phạm vi xem | Tác động chi phí của cặp |
|---|---:|
| Chỉ kỳ 11 | Nợ 1.200.000 VND |
| Chỉ kỳ 12 | Có 1.200.000 VND |
| Cộng hai kỳ phù hợp | Net 0 VND |

Đảo ở kỳ 12 không viết lại phát sinh kỳ 11 thành 0. Nếu báo cáo kỳ 11 phải được điều chỉnh, kế toán cần quyết định cách xử lý theo quy trình khóa sổ; không thay ngày tùy ý hoặc mở kỳ cũ chỉ để làm ca hiển thị đẹp.

## 8. Normal reversal và negative posting

### 8.1. Cùng net có thể khác tổng phát sinh

Normal reversal đưa tác động đối ứng vào phía ngược, làm tăng tổng phát sinh Nợ/Có. Negative posting điều chỉnh cách cập nhật transaction figures để giảm phần phát sinh liên quan thay vì tăng như normal reversal.

SAP mô tả negative posting là tùy chọn có điều kiện cấu hình, gồm company code và reversal reason; không phải cứ nhập số âm là đã thực hiện đúng cơ chế này. [SAP Learning – Configuring Document Reversal](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-document-reversal).

Minh họa tài khoản chi phí, giả sử trước ca không có phát sinh khác:

| Cách ghi và đảo khoản 1.200.000 | Phát sinh Nợ sau cả cặp | Phát sinh Có sau cả cặp | Net |
|---|---:|---:|---:|
| Normal reversal | 1.200.000 | 1.200.000 | 0 |
| Negative posting theo cơ chế phù hợp | 0 | 0 | 0 |

Bảng mô tả hiệu ứng trên transaction figures của cặp cùng phạm vi, không phải mẫu nhập dấu vào mọi màn hình. Cách biểu diễn dòng chứng từ còn phụ thuộc debit/credit indicator và negative posting indicator của ứng dụng.

Khi kiểm chứng negative posting, đọc indicator và kết quả cập nhật tổng phát sinh, không chỉ xem net bằng 0.

### 8.2. Không bật negative posting để che lỗi

Trong Public Edition, SAP liệt kê các thiết lập liên quan company code, journal entry type và reversal reasons. Quyền và điều kiện của từng quy trình cần được kiểm tra; không giả định mọi giao dịch nguồn đều dùng một công tắc chung. [SAP Help – Negative Postings](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/2602.500/en-US/8a5da6952ae44ea794d87d244c82fcb6.html).

Chọn cách đảo phải dựa trên thiết kế kế toán và quy định áp dụng của doanh nghiệp. Không bật tính năng chỉ vì báo cáo tổng phát sinh đang lớn sau nhiều lần thử. Trước hết kiểm tra số lần post, nguồn và lịch sử thao tác.

## 9. Ca D — Đảo nhận hàng và kiểm chứng MM–FI

Ca này tiếp tục ca B. Điều kiện vẫn giữ:

- Chưa có hóa đơn.
- Chưa có xuất/di chuyển/tiêu hao phần hàng liên quan.
- Không có xử lý kho hoặc chất lượng ngoài ca.
- Giá và tiền không thay đổi.
- Kỳ, dữ liệu và quyền cho việc đảo đáp ứng.
- Nhiệm vụ là hủy toàn bộ lần nhận 10 EA đã post sai.

### 9.1. Bắt đầu từ material document

Mở material document gốc của ca B, xác minh PO, dòng, vật tư, nhà máy, vị trí, lượng và ngày. Dùng chức năng cancellation/reversal của goods movement được môi trường hỗ trợ, có tham chiếu gốc.

Không chọn journal entry FI phát sinh từ nhận hàng rồi cố đảo riêng. Việc đó không hoàn thành mục tiêu cập nhật lượng, lịch sử PO và tài chính cùng nhau.

Trong luồng nhận hàng PO chuẩn của ca, hệ thống thường dùng movement type đảo tương ứng, ví dụ 102 cho 101. Không gõ một mã movement type bất kỳ từ trí nhớ; ưu tiên chức năng tham chiếu chứng từ gốc và đọc kết quả thực tế. SAP cũng ghi nhận khả năng đảo GR sau invoice phụ thuộc trạng thái và thiết lập, vì vậy giả định “chưa có hóa đơn” là điều kiện quan trọng của ca. [SAP KBA 3333038 – Unable to reverse material document after invoice posting](https://userapps.support.sap.com/sap/support/knowledge/en/3333038).

### 9.2. Đối chiếu sau đảo

Kỳ vọng dưới các giả định đã nêu:

| Nội dung | Trước nhận | Sau nhận | Sau đảo toàn bộ |
|---|---:|---:|---:|
| Lượng ở P200/S001 | 30 EA | 40 EA | 30 EA |
| Giá trị tồn | 6.000.000 | 8.000.000 | 6.000.000 |
| Tác động net tồn kho của ca | 0 | Nợ 2.000.000 | 0 |
| Tác động net GR/IR của ca | 0 | Có 2.000.000 | 0 |

Bút toán kinh tế đối ứng kỳ vọng là Nợ GR/IR và Có tồn kho 2.000.000 VND, theo cách cập nhật của quy trình.

Bằng chứng cần có:

1. Material document gốc và chứng từ đảo liên kết phù hợp.
2. Lịch sử PO phản ánh lần nhận và lần hủy.
3. Chứng từ kế toán nguồn/đảo cùng company code và amount đúng.
4. Lượng quay về 30 EA ở đúng vị trí, không chỉ tổng nhà máy.
5. Giá trị tồn quay về theo giả định.
6. Không còn một lần nhận thử khác chưa được nhận diện.

Tổng FI net bằng 0 nhưng tồn vẫn 40 EA là ca chưa đạt. Tồn trở về 30 EA nhưng kế toán còn phần phát sinh không giải thích được cũng chưa đạt.

Nếu môi trường có thay đổi giá, hóa đơn, tiêu hao hoặc quy trình khác phát sinh, phải lập lại kỳ vọng theo trạng thái ấy. Không ép kết quả ca đơn giản lên một chuỗi phức tạp hơn.

## 10. Clearing, billing và các nguồn khác cần xử lý riêng

### 10.1. Clearing khác reversal

Một open item đã clearing có liên kết tới chứng từ clearing. Trong luồng đảo FI phù hợp, cần đánh giá/reset clearing trước khi đảo khi điều kiện yêu cầu. Tuy nhiên, không suy thành quy tắc rằng mọi phân hệ nguồn luôn chặn đảo chỉ vì FI đã clearing.

SAP phân biệt reset clearing với reset và reverse: cách thứ nhất mở lại các item; cách thứ hai còn tạo bút toán đảo cho clearing entry. Các trường hợp chênh lệch tỷ giá có yêu cầu riêng. [SAP Help – Clearing Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a21af993466648b994144cdd15ab1a39.html).

Cần trả lời:

- Thanh toán thật có xảy ra không?
- Chỉ clearing nhầm hay chứng từ thanh toán cũng sai?
- Những item nào sẽ được mở lại?
- Có cash discount, thuế hoặc chênh lệch tỷ giá liên quan không?
- Sau xử lý, công nợ và ngân hàng phải ở trạng thái nào?

Không reset một clearing có nhiều item rồi chỉ kiểm tra hóa đơn đang quan tâm. Tất cả item bị tác động đều cần được đối chiếu.

SAP có KBA nêu đảo hóa đơn MM và FI clearing có thể tách rời; đảo hóa đơn đã clearing không tự reset clearing và có thể tạo open item bổ sung. Vì vậy phải theo dõi cả trạng thái nguồn lẫn công nợ sau đảo. [SAP KBA 3810049 – Invoice reversal of cleared documents](https://userapps.support.sap.com/sap/support/knowledge/en/3810049).

### 10.2. Hủy billing không hủy mọi bước bán hàng

Hủy billing cần kiểm tra billing gốc đã post sang FI hay chưa. SAP mô tả nếu đã post thì chứng từ hủy tạo bút toán đối ứng; nếu chưa post, có thể không phát sinh journal entry cần đảo. [SAP Help – Functional Details: Manage Billing Documents – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html).

Không suy hủy billing đồng nghĩa tồn kho đã tăng lại. Giao hàng, goods issue, billing và thanh toán là các bước riêng. Nếu nhiệm vụ là hủy toàn bộ giao dịch, lập kế hoạch theo các phụ thuộc và trạng thái thực tế.

### 10.3. CO, tài sản và sản xuất

Một xác nhận sản xuất có thể kèm chuyển động vật tư; một settlement có thể liên quan nhiều đối tượng. Cần xác định chức năng nguồn và tập chứng từ bị tác động.

Không dùng bút toán GL nhập tay để “làm hết số dư” của một lệnh khi nguyên nhân nằm ở quantity confirmation hoặc consumption. Hãy kiểm tra nguồn trước, rồi đối chiếu tài chính sau.

## 11. Bộ kiểm tra quyền và trường hợp bị chặn

Kiểm thử phải chứng minh cả thao tác hợp lệ lẫn kiểm soát ngăn sai.

| Ca | Điều kiện | Kết quả cần xác minh |
|---|---|---|
| V-01 | User có quyền, tài khoản/period hợp lệ | Post thủ công được và nội dung đúng |
| V-02 | User chỉ đọc | Xem được theo phạm vi, không tạo hoặc đảo được |
| V-03 | Dữ liệu hợp lệ nhưng posting date thuộc kỳ đóng | Bị chặn đúng nguyên nhân kỳ |
| V-04 | Chứng từ MM được chọn trong ứng dụng đảo GL | Nhận diện giới hạn theo nguồn, dùng quy trình MM |
| V-05 | Chứng từ gốc đã đảo | Không phát sinh thêm một lần đảo ngoài thiết kế |
| V-06 | User có quyền post nhưng thiếu quyền reverse | Kết quả phù hợp phân công và restriction |
| V-07 | Reversal date khác ngày gốc | Kiểm tra reason và kỳ áp dụng |
| V-08 | Tham chiếu có nguy cơ tạo trùng | Không post lại chỉ vì chưa thấy màn hình cập nhật |

Một lần tạo thất bại vì cost center hết hiệu lực không chứng minh quyền post đã bị chặn đúng. Tương tự, reversal không chạy vì kỳ đóng không đủ chứng minh user thiếu quyền reverse. Phải dùng đầu vào hợp lệ để tách nguyên nhân.

Khi dùng mass reversal, cần kiểm tra chính xác tập được chọn, số lượng đủ điều kiện và phạm vi tác động. Một bộ lọc rộng có thể bao gồm nhiều công ty hoặc nhiều ca ngoài mục tiêu.

## 12. Bằng chứng và điều kiện đóng ca

### 12.1. Mẫu đối chiếu

| Trường | Ghi nhận |
|---|---|
| Mã ca | A, B, C hoặc D |
| Người dùng/môi trường | Tài khoản, system/tenant và thời điểm |
| Đầu vào | Ngày, amount, tiền, tài khoản, quantity nếu có |
| Nguồn | Hồ sơ, PO/material/billing hoặc reference |
| Chứng từ gốc | ID, company code, fiscal year và trạng thái |
| Chứng từ liên quan | Material document, FI entry, clearing entry nếu có |
| Chứng từ đảo | ID, reason, ngày, kỳ và phương pháp |
| Kỳ vọng | Amount, quantity, trạng thái trước/sau |
| Quan sát | Giá trị đọc lại từ từng nguồn |
| Kết luận | Đạt/chưa đạt/chưa xác minh, cùng điểm còn thiếu |

Cần lưu cả chứng từ gốc và đảo. Một ảnh số dư bằng 0 chưa đủ chứng minh đã đảo đúng document.

### 12.2. Sáu câu hỏi trước khi kết luận

1. Đúng nghiệp vụ và đúng nguồn chưa?
2. Đúng công ty, ledger, năm/kỳ và loại tiền chưa?
3. Đúng tài khoản, Nợ/Có và đối tượng nhận chi phí chưa?
4. Các amount và quantity có khớp phép tính không?
5. Trạng thái nguồn, clearing và liên kết reversal đã phù hợp chưa?
6. Có chứng từ thử/trùng hoặc tác động ngoài phạm vi chưa xử lý không?

Khi cả sáu câu có bằng chứng thích hợp, mới đủ kết luận cho phạm vi ca. Không đánh dấu toàn bộ quy trình đã đạt nếu chỉ kiểm tra một dòng FI.

## 13. Bài tập tự thực hành

### Bài 1 — Bút toán thủ công

Một khoản chi phí phải trả 2.400.000 VND cần ghi Nợ chi phí tại CC-B, Có G/L phải trả phù hợp. Chưa có thanh toán và không có thuế trong giả định.

1. Viết hai dòng kỳ vọng.
2. Nếu Nợ/Có cân nhưng cost center là CC-C, ca có đạt không?
3. Cần đọc những thông tin nào ngoài số tiền?

### Bài 2 — Nhận hàng tự động

Vật tư tồn kho dùng standard price 150.000 VND/EA; giá PO cũng 150.000 VND/EA. Tồn đầu 20 EA, nhận 8 EA, không có chi phí phụ, thuế hoặc biến động khác trong phép đối chiếu.

1. Giá trị nhận và tồn sau là bao nhiêu?
2. Viết bút toán tổng quát cho ca.
3. Nếu cần hủy toàn bộ lần nhận, nên bắt đầu từ FI hay material document?
4. Theo giả định không có bước tiếp theo, lượng và giá trị sau đảo là bao nhiêu?

### Bài 3 — Đảo qua kỳ

Chi phí 900.000 VND ghi ngày 30/11/2026. Đảo bình thường ngày 05/12/2026 theo quyết định được xác nhận, năm tài chính trùng năm dương lịch.

1. Tác động riêng lên chi phí kỳ 11?
2. Tác động riêng lên kỳ 12?
3. Vì sao net hai kỳ bằng 0 chưa chứng minh kỳ 11 đã được sửa thành 0?

### Bài 4 — Tổng phát sinh

Khoản Nợ chi phí 600.000 VND được đảo trong cùng kỳ.

1. Theo normal reversal, tổng phát sinh Nợ/Có của tài khoản từ cặp này là bao nhiêu?
2. Negative posting phù hợp khác về transaction figures thế nào?
3. Có thể chỉ nhìn net bằng 0 để phân biệt hai phương pháp không?

### Bài 5 — Clearing

Một invoice đã được payment clearing. Người dùng muốn đảo invoice vì phát hiện sai nội dung.

1. Cần xác định những chứng từ và trạng thái nào?
2. Reset clearing có luôn đồng nghĩa reversal payment không?
3. Vì sao phải kiểm tra quy trình nguồn, thay vì khẳng định mọi invoice đều bị chặn đảo như nhau?

### Bài 6 — Nguồn và số dư

Sau xử lý, journal entry nguồn và một GL đối ứng nhập tay cộng net 0. Material document vẫn ghi nhận thêm 10 EA.

1. Có thể kết luận ca nhận hàng đã hủy không?
2. Dữ liệu nào chưa được xử lý?
3. Cần điều tra và chọn bước tiếp theo thế nào?

### Bài 7 — Trạng thái

Một journal entry đã mô phỏng cân, được lưu ở trạng thái held. Một billing document khác đã có số nhưng chưa post FI.

1. Có thể gọi cả hai là đã hạch toán không?
2. Cần thêm bằng chứng nào cho mỗi đối tượng?
3. Xóa held entry có phải là đảo journal entry đã posted không?

## 14. Gợi ý tự đối chiếu

### Bài 1

Nợ chi phí/CC-B 2.400.000 VND; Có G/L phải trả phù hợp 2.400.000 VND.

CC-C sai nên ca chưa đạt dù cân. Kiểm tra company code, ledger, ngày/kỳ, loại tiền, loại chứng từ, tài khoản, cost object, trạng thái và reference; tìm chứng từ trùng nếu có.

### Bài 2

Giá trị nhận: 8 × 150.000 = **1.200.000 VND**. Tồn sau: **28 EA**, giá trị theo giả định **4.200.000 VND**.

Bút toán tổng quát: Nợ tồn kho, Có GR/IR 1.200.000 VND. Khi hủy, bắt đầu từ material document bằng chức năng nguồn phù hợp.

Sau đảo toàn bộ theo điều kiện ca: **20 EA**, giá trị **3.000.000 VND**. Cần kiểm tra cả lượng, lịch sử PO, FI và liên kết đảo.

### Bài 3

Kỳ 11 có Nợ chi phí 900.000 VND; kỳ 12 có Có chi phí 900.000 VND. Cộng hai kỳ net 0.

Phát sinh kỳ 11 vẫn còn trong kỳ 11. Đảo ở kỳ 12 không viết lại lịch sử của kỳ 11. Báo cáo và cách khắc phục phải theo quyết định nghiệp vụ về kỳ.

### Bài 4

Normal reversal làm tài khoản có Nợ 600.000 và Có 600.000 VND từ cặp này, net 0.

Negative posting phù hợp điều chỉnh transaction figures để đưa phần phát sinh liên quan về mức trước ca. Cả hai có thể net 0 nên phải đọc indicator, reason và tổng phát sinh để phân biệt.

### Bài 5

Xác định invoice nguồn, FI entry, payment, clearing entry, các item cùng clearing và các yếu tố thuế/tỷ giá liên quan.

Reset clearing chỉ có thể mở lại item, trong khi reset and reverse còn đảo clearing entry theo chức năng. Cần đọc kết quả thực tế và điều kiện nguồn. Hành vi đảo invoice logistics có thể khác GL trực tiếp, nên không áp dụng một quy tắc từ chối chung cho mọi invoice.

### Bài 6

Ca chưa được hủy đầy đủ. GL đối ứng chưa sửa material document, lượng và lịch sử mua hàng.

Cần nhận diện bút toán nhập tay đã tạo, trạng thái nguồn và tác động hiện có; chọn cách khắc phục được hỗ trợ cho từng phần. Không post thêm nhiều bút toán để thử đến khi tổng kho và FI nhìn giống nhau.

### Bài 7

Chưa thể gọi là đã hạch toán. Held entry cần được post theo quy trình rồi đọc số và trạng thái kế toán. Billing cần kiểm tra posting status và journal entry liên quan.

Xóa held entry không phải đảo một bút toán posted. Các trạng thái và dấu vết phải được ghi đúng tên.

## 15. Những điểm cần giữ khi kiểm chứng

- Xây dựng kỳ vọng từ nghiệp vụ trước khi đọc kết quả hệ thống.
- Cân Nợ/Có chưa đủ; phải kiểm tra nguồn, phạm vi, tài khoản, đối tượng và tiền tệ.
- Tự động không đồng nghĩa đúng; dữ liệu chủ và quy tắc cần được truy vết.
- Đảo theo nguồn phù hợp và đọc cả chứng từ gốc, chứng từ đảo.
- Phân biệt số dư net với tổng phát sinh và ảnh hưởng theo từng kỳ.
- Clearing, cancellation, credit memo và reversal có ý nghĩa khác nhau.
- Kiểm tra cả lượng, giá trị và trạng thái khi có phân hệ nguồn.
- Không dùng GL nhập tay để che một lỗi nghiệp vụ chưa được xử lý.

Một bút toán được kiểm chứng tốt phải giải thích được vì sao nó tồn tại, dựa vào dữ liệu nào và tác động ra sao. Một chứng từ đảo được kiểm chứng tốt còn phải cho thấy hệ thống đã xử lý đúng mối liên hệ giữa kế toán và nghiệp vụ nguồn, thay vì chỉ làm một số tổng trở về 0.
