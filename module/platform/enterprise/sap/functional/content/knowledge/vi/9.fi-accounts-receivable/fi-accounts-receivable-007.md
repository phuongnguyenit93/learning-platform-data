# Phân định quản lý tín dụng với ghi nhận và thu hồi công nợ

Quản lý tín dụng, ghi nhận phải thu và thu hồi công nợ cùng dùng dữ liệu khách hàng nhưng trả lời các câu hỏi khác nhau. Một đơn bán được giải phóng credit block chưa làm phát sinh doanh thu. Một invoice đã ghi sổ chưa chứng minh đã thu tiền. Một lời hứa thanh toán được ghi nhận chưa làm giảm dư nợ kế toán.

Trong module SAP_FUNCTIONAL, bài này tập trung vào ranh giới trách nhiệm và điểm đối chiếu giữa SAP Credit Management, FI-AR, Sales and Distribution và các chức năng thu hồi nợ. Người học cần giải thích được tác động của từng sự kiện lên chứng từ, bút toán và mức sử dụng tín dụng, thay vì gom mọi thứ thành một trạng thái “công nợ đã xử lý”.

Các mã, số tiền và ngày trong bài là **dữ liệu giả định phục vụ học tập**. Không có kết quả chạy SAP thực tế được công bố ở đây. Tên ứng dụng và khả năng sẵn có cần đối chiếu với edition, release và phạm vi đã triển khai.

Sau bài học, người học cần:

- Phân biệt quyết định cấp tín dụng với nghiệp vụ ghi sổ và thu tiền.
- Giải thích vì sao credit exposure có thể khác số dư FI-AR.
- Đối chiếu chuyển động từ đơn bán, giao hàng, hóa đơn đến khoản thu mà không tính trùng.
- Xác định đúng nhóm xử lý khi khách bị chặn, nợ quá hạn hoặc dữ liệu cập nhật không khớp.
- Kiểm tra lời hứa trả tiền, tranh chấp và quyết định giải phóng mà không làm sai số dư kế toán.

## 1. Ba phạm vi nghiệp vụ và một chuỗi dữ liệu chung

| Phạm vi | Câu hỏi chính | Đối tượng điển hình | Bằng chứng kết quả |
|---|---|---|---|
| Quản lý tín dụng | Có chấp nhận thêm rủi ro bán chịu cho khách không? | Credit account/segment, limit, exposure, check rule, quyết định tín dụng | Credit check log, trạng thái credit block, quyết định/phê duyệt |
| Ghi nhận và đối chiếu phải thu | Doanh nghiệp đang có quyền thu bao nhiêu, đã nhận bao nhiêu, khoản nào còn mở? | Invoice, credit memo, receipt, clearing, tài khoản khách hàng | Journal entry, customer line items, clearing và số dư |
| Thu hồi công nợ | Ưu tiên khoản nào, liên hệ ai, theo dõi cam kết và xử lý vướng mắc thế nào? | Worklist, hoạt động liên hệ, promise to pay, dispute, nhắc nợ | Hồ sơ liên hệ, lịch theo dõi, tình trạng cam kết và kết quả thu thực |

Ba phạm vi trao đổi dữ liệu. Số dư và hành vi thanh toán từ FI-AR có thể phục vụ đánh giá tín dụng; thông tin tín dụng có thể hỗ trợ ưu tiên thu hồi; kết quả thu tiền được ghi sổ lại ảnh hưởng tình trạng phải thu và exposure.

Tuy nhiên, trao đổi dữ liệu không làm các đối tượng trở thành cùng một loại chứng từ. Một quyết định cho phép giao hàng không phải receipt, và một hoạt động gọi khách không phải clearing.

SAP phân loại credit exposure theo nguồn như đơn bán, giao hàng, billing và invoice mở; dữ liệu có thể đến từ SD và FI-AR. Đây là lý do exposure không chỉ là số dư hóa đơn kế toán. [SAP Help – Credit Exposure Category](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html)

Trong chức năng Collections and Dispute Automation của Public Edition, worklist, hoạt động liên hệ, task, promise to pay và dispute là các đối tượng phục vụ tổ chức thu hồi. Chúng liên hệ với receivable item từ chứng từ kế toán. [SAP Help – Objects in Collections and Dispute Automation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/1e228d5e4808426eae85f93a71dab967.html)

## 2. Những việc không thể thay thế lẫn nhau

| Hành động | Tác động đúng cần kiểm chứng | Điều không được suy ra |
|---|---|---|
| Tạo/đổi credit limit | Thay điều kiện chấp nhận rủi ro trong phạm vi được duyệt | Dư nợ invoice đã giảm |
| Recheck credit | Đánh giá lại chứng từ theo dữ liệu/quy tắc hiện tại | Đã thu thêm tiền |
| Release credit block | Cho phép chứng từ tiếp tục theo quyết định tín dụng | Tự tăng hạn mức hoặc xóa nợ |
| Tạo sales order | Ghi nhận yêu cầu bán và cam kết liên quan trong quy trình | Đã có invoice FI và doanh thu tương ứng |
| Ghi nhận invoice khách hàng | Tạo phải thu và bút toán theo nguồn hợp lệ | Khách đã trả tiền |
| Ghi promise to pay | Lưu cam kết thanh toán để theo dõi | Tiền đã vào ngân hàng hoặc invoice đã clearing |
| Ghi nhận khoản thu thực | Tạo tác động tiền/công nợ theo cách hạch toán | Mọi khoản nợ của khách đều được clearing |
| Tạo dispute | Theo dõi phần bị tranh chấp và người xử lý | Đã chấp thuận giảm giá hoặc xóa khoản phải thu |
| Phát hành credit memo hợp lệ | Điều chỉnh phải thu theo nghiệp vụ được chấp thuận | Đã nhận tiền mặt bằng giá trị giảm |
| Đặt dunning block | Thay điều kiện nhắc nợ trong phạm vi áp dụng | Credit block được gỡ hoặc nghĩa vụ trả tiền biến mất |

Để kiểm chứng một hành động, chọn bằng chứng đúng loại. Nếu người dùng nói “đã mở tín dụng nên công nợ phải hết”, cần mở quyết định tín dụng và sổ chi tiết để chỉ ra mỗi phần đã thay đổi gì.

Nếu khách nói “đã hứa trả”, bộ phận thu hồi có thể có căn cứ điều chỉnh kế hoạch liên hệ theo chính sách. Kế toán vẫn cần bằng chứng khoản thu thực và xử lý chứng từ phù hợp trước khi thay đổi số dư.

## 3. Phạm vi tổ chức và dữ liệu chủ phải được đối chiếu

### 3.1. Company code không tự là credit segment

FI-AR theo dõi phải thu trong mã công ty và tài khoản khách hàng liên quan. Credit Management dùng phạm vi credit segment để quản lý dữ liệu tín dụng. Không giả định tên segment phải bằng company code hoặc một số dư công ty luôn đại diện toàn bộ rủi ro của segment.

Trong tích hợp SD với SAP Credit Management, SAP phân biệt Credit Control Area và Credit Segment, được nối bằng cấu hình ánh xạ. Việc xác định phạm vi phải được kiểm tra theo hệ thống, không suy ra từ tên hiển thị. [SAP Help – Credit Control Area and Credit Segment](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/7b24a64d9d0941bda1afa753263d9e39/f90419f1b5f449c2b6707242bb0afe22.html)

Bảng nhận diện tối thiểu:

| Nhóm dữ liệu | Cần lưu khi kiểm chứng |
|---|---|
| Kế toán | Customer/BP, company code, currency, năm và chứng từ |
| Bán hàng | Sales area, sold-to/payer liên quan, sales document |
| Tín dụng | Credit account/BP, credit segment, limit và currency của segment |
| Thu hồi | Collection account/segment hoặc phạm vi worklist theo giải pháp dùng |
| Tích hợp | Nguồn dữ liệu, quy tắc ánh xạ và thời điểm cập nhật |

Nếu một khách hàng xuất hiện ở hai mã công ty, không cộng số dư tùy ý rồi so với một limit chưa xác định phạm vi. Ngược lại, không chỉ nhìn một mã công ty nếu segment thực sự bao phủ phạm vi rộng hơn.

### 3.2. Dữ liệu phục vụ quyết định tín dụng

Các thông tin thường cần đọc gồm credit limit, exposure, risk class, check rule, scoring và người phụ trách. Manage Credit Accounts (F4596) cho phép xem/quản lý các dữ liệu tín dụng và thông tin theo segment trong phạm vi chức năng của ứng dụng. [SAP Help – Manage Credit Accounts](https://help.sap.com/docs/PRODUCT_ID/918bca53037f408f91a2295d04ac16bc/be5747120f22446dbaeabc02044722d3.html)

Không dùng limit như một số độc lập khỏi quy tắc. Một khách có exposure thấp hơn limit vẫn có thể không đạt một kiểm tra khác nếu cấu hình đang xét tuổi nợ, trạng thái hoặc điều kiện bổ sung. Ngược lại, một tài khoản được phê duyệt ngoại lệ có thể có quyết định xử lý riêng; phải đọc log và căn cứ.

Trong bài, ca số chỉ cô lập một quy tắc hạn mức đơn giản. Không dùng phép tính đó để dự đoán mọi kết quả credit check của hệ thống sản xuất.

## 4. Ca học tập giả định: từ đơn bị chặn đến thu tiền

### 4.1. Dữ liệu đầu vào

| Thuộc tính | Giá trị giả định |
|---|---|
| Mã công ty | CT01 |
| Khách hàng | CUS-C07 |
| Credit segment | SEG-C07, nhãn học tập |
| Tiền tệ công ty, giao dịch và segment | VND |
| Credit limit | 12.000.000 |
| Invoice cũ | INV-OLD07, dư Nợ 4.000.000 |
| Ngày đến hạn invoice cũ | 30/06/2026 |
| Sales order mới | SO-C07, 10.000.000 ngày 05/07/2026 |
| Khoản thu nợ cũ | REC-OLD07, 3.000.000 ngày 06/07/2026 |
| Giao hàng mới | Ngày 07/07/2026, giá trị tín dụng của phạm vi là 10.000.000 |
| Invoice mới | INV-NEW07, 10.000.000 ngày 08/07/2026 |
| Khoản thu cho invoice mới | REC-NEW07, 10.000.000 ngày 20/07/2026 |

Giả định không có thuế, chiết khấu, phí ngân hàng, ngoại tệ, bảo đảm tín dụng, đơn mở khác hoặc thay đổi giá trị. Các giá trị order/delivery/invoice của ca được thiết kế bằng nhau để tập trung vào phân loại. Đây không phải quy tắc xác định credit value cho mọi giao dịch SAP.

Ca dùng quy tắc kiểm tra đơn giản: không vượt limit 12.000.000; không có bước kiểm tra khác làm đổi kết quả minh họa. Việc áp dụng thực tế phải xem check rule và log của môi trường.

### 4.2. Dòng sự kiện

1. Trước SO-C07, có phải thu cũ 4.000.000 và chưa có cam kết đơn mới.
2. Ngày 05/07, thêm SO-C07 trị giá 10.000.000 làm mức sử dụng dự kiến thành 14.000.000, vượt 2.000.000.
3. Chặn xử lý tiếp theo tại điểm credit check được thiết kế; người bán không tự gỡ.
4. Nhân viên thu hồi liên hệ khách và ghi lời hứa trả 3.000.000 vào 06/07.
5. Lời hứa chưa tạo tiền; dư nợ cũ vẫn 4.000.000.
6. Ngày 06/07 nhận thật 3.000.000, ghi nhận/phân bổ đúng vào nợ cũ; còn 1.000.000.
7. Exposure minh họa sau cập nhật là 1.000.000 + 10.000.000 = 11.000.000.
8. Người có quyền kiểm tra lại, xử lý quyết định tín dụng và cho tiếp tục SO-C07 theo quy trình.
9. Sau giao hàng và lập invoice mới, rủi ro 10.000.000 được theo dõi ở giai đoạn/chứng từ kế tiếp, không cộng trùng cùng nghĩa vụ.
10. Ngày 20/07 thu đủ invoice mới 10.000.000; nợ cũ 1.000.000 vẫn cần thu hồi.

Không có nghiệp vụ nào trong ca tăng limit lên 14.000.000 hoặc xóa 1.000.000 nợ cũ. Nếu hệ thống thực hành xuất hiện những thay đổi đó, chúng là khác biệt cần giải thích.

## 5. Credit exposure khác dư nợ FI-AR như thế nào?

### 5.1. Trước và sau tạo order

Trước order: FI-AR là 4.000.000; exposure giả định cũng 4.000.000.

Sau order: FI-AR vẫn là 4.000.000 nếu chưa có invoice mới, trong khi phần rủi ro được xem xét có thêm order 10.000.000:

**4.000.000 + 10.000.000 = 14.000.000 VND**.

So limit 12.000.000, phần vượt là **2.000.000 VND**. Dư nợ thấp hơn limit không có nghĩa có thể nhận bất kỳ đơn mới nào mà không xét cam kết chưa lập hóa đơn.

Nếu màn hình exposure đã bao gồm SO-C07 10.000.000, không cộng thêm order này lần thứ hai khi giải thích kết quả check. Phân biệt “exposure trước thêm order”, “giá trị đang kiểm tra” và “tổng exposure đã gồm order”.

### 5.2. Phân loại nguồn để tìm nguyên nhân

Các category chuẩn thường gặp được SAP mô tả gồm 100 Open Orders, 200 Open Invoices, 400 Delivery Value và 500 Billing Document Value. Dùng drill-down theo nguồn để xác định khoản nào tạo ra mức sử dụng, không chỉ nhìn tổng. [SAP Help – Credit Exposure Category](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html)

Không tự gán lại category hoặc xóa exposure để làm khách đạt check. Nếu thấy số lạ, lần theo chứng từ nguồn, phạm vi tổ chức, tiền tệ, trạng thái cập nhật và cấu hình.

### 5.3. Mức sử dụng và phần còn khả dụng trong ca

| Thời điểm | Exposure minh họa | Limit | Phần khả dụng theo phép tính |
|---|---:|---:|---:|
| Trước order | 4.000.000 | 12.000.000 | 8.000.000 |
| Sau order, trước thu nợ cũ | 14.000.000 | 12.000.000 | Âm 2.000.000 |
| Sau thu nợ cũ 3.000.000 | 11.000.000 | 12.000.000 | 1.000.000 |
| Sau thu invoice mới, không còn cam kết khác | 1.000.000 | 12.000.000 | 11.000.000 |

Các giá trị này là phép tính của ca, không thay cho log credit check. Khi có credit horizon, quy tắc loại trừ hoặc phạm vi khác, phải thống nhất định nghĩa trước khi so số.

## 6. Kiểm tra tín dụng và quyết định giải phóng

### 6.1. Đọc kết quả theo từng bước kiểm tra

Check rule có thể chứa nhiều check step, chẳng hạn mức sử dụng hạn mức hoặc khoản mở lâu nhất. SAP cung cấp log để xem bước nào không đạt và các giá trị đã được dùng. Vì vậy “còn hạn mức” không tự chứng minh toàn bộ credit check phải đạt. [SAP Help – Credit Check](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/811174d486d74c709469ef3d36f9b7bb.html?locale=en-US&q=manage+bank+statements)

Đối với SO-C07, bằng chứng học tập cần có:

| Nội dung | Kỳ vọng trước khoản thu nợ cũ |
|---|---|
| Phạm vi | Đúng CUS-C07 và SEG-C07 |
| Limit | 12.000.000 VND |
| Giá trị đang xét | SO-C07 10.000.000 |
| Nợ cũ liên quan | 4.000.000 |
| Tổng theo giả định | 14.000.000 |
| Phần vượt | 2.000.000 |
| Trạng thái | Bị chặn theo quy tắc hạn mức của ca |
| Chứng từ kế toán mới do riêng credit block | Không có invoice mới trong ca tại thời điểm này |

Nếu log dùng giá trị khác, không sửa limit ngay. Trước hết xác định đang xét đúng customer/segment, đúng currency, có đơn khác hoặc dữ liệu nguồn nào chưa được giải thích không.

### 6.2. Recheck khác release

Recheck đánh giá lại theo dữ liệu và quy tắc hiện tại. Release là quyết định cho phép chứng từ đang bị chặn tiếp tục trong phạm vi chức năng/quyền áp dụng. Không dùng hai tên như cùng một thao tác “cập nhật số dư”.

SAP mô tả việc xử lý documented credit decision để kiểm tra, giải phóng hoặc từ chối sales document bị chặn. Cách xử lý phụ thuộc cấu hình và quy trình phê duyệt. [SAP Help – Checking and Releasing SD Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/5cd16abf3d5245a492f6dfcfe250b5cb.html?q=my+dunning+proposals)

Trong ca, sau thu thật 3.000.000:

- Số phải thu cũ còn 1.000.000.
- Exposure minh họa còn 11.000.000.
- Phép kiểm tra hạn mức đơn giản của ca không còn vượt 12.000.000.
- Người có quyền vẫn phải xác nhận dữ liệu và thực hiện bước xử lý chứng từ theo quy trình.

Không tuyên bố khoản thu tự gỡ mọi block ở mọi hệ thống. Cần đọc trạng thái sau recheck/release và phân biệt credit block với các delivery/billing block khác.

### 6.3. Dấu vết quyết định

Hồ sơ nên lưu người quyết định, ngày giờ, sales document, dữ liệu exposure/limit dùng để quyết định, kết quả log, lý do và phê duyệt. Nếu release theo ngoại lệ, ghi rõ phạm vi ngoại lệ thay vì làm người khác tưởng khách đã hết nợ.

Đối với Public Edition, SAP đã giới thiệu phiên bản mới Manage Documented Credit Decisions (F5587A), có khả năng kiểm tra, release/reject và đi tới chứng từ bị chặn hoặc log. Phải chọn ứng dụng phù hợp release đang dùng. [SAP Help – Successor for Manage Documented Credit Decisions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/4d96d58aa6634da68aefe7563190ab3b.html?locale=en-US&state=PRODUCTION&version=2602.00)

Trong ca không có thay đổi limit. Nếu chỉ release SO-C07 mà limit trên master vẫn 12.000.000 thì không được ghi báo cáo “đã tăng hạn mức”. Nếu muốn thay limit, đó là một yêu cầu và kiểm soát riêng.

## 7. FI-AR ghi nhận nghĩa vụ và khoản thu thực

### 7.1. Khoản thu nợ cũ làm giảm số phải thu

Ngày 06/07, khách thực trả 3.000.000 và khoản tiền được ghi nhận/phân bổ đúng cho nợ cũ. Ảnh hưởng giản lược:

| Dòng | Đối tượng | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | Ngân hàng/tài khoản trung gian thu tiền | 3.000.000 | 0 |
| 2 | CUS-C07 — xử lý nợ cũ | 0 | 3.000.000 |

Nợ cũ thuần: **4.000.000 − 3.000.000 = 1.000.000**.

Các dòng và chứng từ thực tế có thể khác theo cách thu/clearing. Bài không buộc dùng partial payment hay residual item; quy trình được chọn phải giữ được số còn phải thu 1.000.000 và liên kết đúng nguồn. Không tự xóa phần này khi thu thiếu.

### 7.2. Invoice mới tạo phải thu mới

Ngày 08/07, INV-NEW07 được ghi nhận 10.000.000 theo dữ liệu ca:

| Dòng | Đối tượng | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | CUS-C07 qua tài khoản đối chiếu phải thu | 10.000.000 | 0 |
| 2 | Doanh thu minh họa | 0 | 10.000.000 |

Tổng phải thu thuần lúc này: nợ cũ 1.000.000 + invoice mới 10.000.000 = **11.000.000 VND**.

Sales order và quyết định release trước đó không thay thế invoice này. Nghiệp vụ giao hàng có thể có các bút toán logistics/giá vốn theo thiết kế, nhưng không vì thế được coi toàn bộ phải thu mới đã ghi sổ trước khi có chứng từ nguồn tương ứng.

### 7.3. Khoản thu mới không xóa nợ cũ còn lại

Ngày 20/07, REC-NEW07 10.000.000 được phân bổ đúng vào INV-NEW07:

| Thành phần | Trước thu invoice mới | Thu/đối trừ | Còn lại |
|---|---:|---:|---:|
| Nợ cũ INV-OLD07 | 1.000.000 | 0 | 1.000.000 |
| Invoice mới INV-NEW07 | 10.000.000 | 10.000.000 | 0 |
| **Tổng** | **11.000.000** | **10.000.000** | **1.000.000** |

Không đánh dấu “khách đã hết công nợ” chỉ vì invoice mới được trả đủ. Bộ phận thu hồi vẫn có 1.000.000 của khoản cũ cần theo dõi.

Để kiểm chứng kế toán, dùng customer line items và journal entry. Manage Customer Line Items phục vụ góc nhìn vận hành công nợ; thông tin G/L chi tiết cần được đọc từ chứng từ/báo cáo phù hợp. [SAP Help – Manage Customer Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/37e57e54279c2457e10000000a44176d.html)

## 8. Chuyển giai đoạn không được làm cùng nghĩa vụ tăng hai lần

### 8.1. Bảng đối chiếu kinh tế của ca

Đơn vị: triệu VND. Bảng mô tả kết quả kiểm soát mong đợi ở các mốc đã hoàn tất cập nhật theo giả định ca; không phải bảng quy định mọi thời điểm trung gian của tích hợp.

| Mốc | Cam kết order mới | Giá trị giao hàng chưa chuyển sang phải thu của ca | Phải thu FI thuần | Tổng rủi ro minh họa |
|---|---:|---:|---:|---:|
| Trước SO-C07 | 0 | 0 | 4 | 4 |
| Sau SO-C07, trước thu nợ cũ | 10 | 0 | 4 | 14 |
| Sau thu nợ cũ 3 | 10 | 0 | 1 | 11 |
| Sau giao hàng, trước ghi nhận FI mới | 0 | 10 | 1 | 11 |
| Sau invoice mới đã cập nhật FI | 0 | 0 | 11 | 11 |
| Sau thu invoice mới 10 | 0 | 0 | 1 | 1 |

Nếu luồng có một giai đoạn billing riêng trước khi chuyển sang FI, phải thêm cột/giai đoạn tương ứng khi kiểm chứng. Không bỏ qua nó rồi kết luận mọi khác biệt trung gian là lỗi.

### 8.2. Hai sai lệch cần phân biệt

**Sai lệch thực về dữ liệu:** Order 10.000.000 vẫn giữ toàn bộ exposure mặc dù toàn bộ phần đó đã được chuyển sang chứng từ tiếp theo và các cập nhật đáng lẽ hoàn tất. Khi invoice mới 10.000.000 cũng được tính, cùng nghĩa vụ có thể bị phản ánh hai lần.

**Khác biệt về phạm vi hoặc thời điểm:** Người A xem FI ở thời điểm sau ghi sổ, người B xem exposure trước cập nhật hoặc trong phạm vi segment khác. Chưa thể kết luận tính trùng cho tới khi thống nhất phạm vi và thời điểm.

Một tổng 21.000.000 sau invoice mới trong ca cần được giải thích: có phải 10.000.000 order còn sót cộng 11.000.000 FI, hay có cam kết khác ngoài ca? Không tự trừ tay 10.000.000 trong báo cáo hoặc tăng limit để làm đơn mới đi qua.

### 8.3. Chứng từ nguồn quyết định cách giải thích

Lưu liên kết SO-C07 → delivery → billing/accounting document → receipt/clearing. Đối chiếu lượng/giá trị đã hoàn tất và phần còn mở nếu giao hoặc lập hóa đơn từng phần.

Việc credit exposure được cập nhật từ FI-AR/SD là một luồng tích hợp. Cấu hình nguồn, tài khoản loại trừ, ánh xạ tổ chức và thiết kế triển khai có thể ảnh hưởng dữ liệu chuyển sang Credit Management. [SAP Help – SAP Credit Management Configuration Guide: FI-AR Integration](https://help.sap.com/doc/792426924faa44698c76733bd0b88072/2022.000/en-US/loiobb4c195466432b18e10000000a174cb4_PDF_EN.pdf#page=61)

Không dùng bảng tính trong bài thay cho chương trình cập nhật của SAP. Bảng là tiêu chí để lần ra chỗ lệch, không phải công cụ sửa số liệu nguồn.

## 9. Thu hồi công nợ tổ chức hành động, không tự ghi nhận tiền

### 9.1. Từ khoản quá hạn tới kế hoạch liên hệ

Ngày 05/07, INV-OLD07 đến hạn 30/06 đã quá hạn 5 ngày theo dữ kiện. Nhân viên thu hồi cần xác định số đang mở, người liên hệ và vướng mắc, đồng thời kiểm tra đã có khoản thu chưa được phân bổ hay không.

Trong Collections and Dispute Automation, worklist ưu tiên khách hàng, collection account tập hợp thông tin và các task/activity hỗ trợ theo dõi liên hệ. Promise to pay dùng để ghi nhận và theo dõi thỏa thuận trả. [SAP Help – Collection of Receivables in Collections and Dispute Automation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/d6751b7ac11d4c44a419481b7d3fcb2e.html)

Nếu hệ thống dùng SAP Collections Management truyền thống, tên màn hình và mô hình tổ chức khác có thể xuất hiện. Không áp dụng quy trình của giải pháp mới như một hướng dẫn thao tác chung cho mọi release.

### 9.2. Ghi lời hứa 3.000.000 không làm dư nợ còn 1.000.000

Tại thời điểm khách hứa trả:

| Chỉ tiêu | Trước lời hứa | Sau ghi lời hứa, chưa có tiền |
|---|---:|---:|
| Phải thu cũ | 4.000.000 | 4.000.000 |
| Tiền nhận | 0 | 0 |
| Giá trị cam kết trả được ghi nhận | Chưa có | 3.000.000 |
| Exposure theo giả định có SO-C07 | 14.000.000 | 14.000.000 |

Không lấy cột “promised amount” làm “paid amount”. Người thu hồi có thể lập task kiểm tra ngày 06/07, nhưng kế toán không tạo receipt chỉ từ cuộc gọi.

Sau khi nhận thật 3.000.000 và xử lý đúng, kết quả thanh toán được đối chiếu với cam kết. Phần 1.000.000 cũ chưa được trả vẫn phải giữ riêng trong kế hoạch thu, không biến mất vì lời hứa 3.000.000 đã được thực hiện.

### 9.3. Tranh chấp cũng cần một luồng giải quyết riêng

Nếu khách tranh chấp 1.000.000, cần ghi nhận nội dung, người xử lý và chứng từ liên quan trong phạm vi chức năng hỗ trợ. Dispute không tự xác nhận khoản giảm giá hoặc quyết định xóa nợ.

Kết quả có thể là khách đồng ý trả, doanh nghiệp phát hành điều chỉnh hợp lệ, hoặc một quyết định khác được phê duyệt. Mỗi kết quả cần chứng từ/bút toán tương ứng khi thực sự làm thay đổi phải thu.

Không chọn một reason code làm giảm nợ chỉ để collection worklist không còn khoản khó. Mục tiêu là phản ánh đúng nghĩa vụ và tiến độ xử lý.

## 10. Dunning và Collections có liên hệ nhưng khác cách tổ chức

Dunning trong FI-AR dựa vào dữ liệu khoản mở, ngày, procedure và các điều kiện để xác định đối tượng nhắc nợ. Dunning proposal cần được kiểm tra trước bước xuất thông báo theo quy trình triển khai. [SAP Help – Creating Dunning Proposals](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/b1ebd353ca9f4408e10000000a174cb4.html)

Collections tổ chức ưu tiên, liên hệ, cam kết và xử lý vướng mắc. Nó có thể dùng tuổi nợ và thông tin tín dụng nhưng không đồng nhất với việc gửi thư tự động.

| Tình huống | Dunning cần xem | Collections cần xem | Tín dụng cần xem |
|---|---|---|---|
| INV-OLD07 quá hạn 5 ngày | Đủ điều kiện procedure/grace days/run chưa? | Có cần liên hệ, người phụ trách và mức ưu tiên nào? | Khoản quá hạn có làm một check step không đạt không? |
| Khách hứa trả ngày mai | Chính sách/block nhắc nợ nếu có | Theo dõi promise và hẹn kiểm tra | Không tự coi tiền đã nhận |
| Đã nhận 3.000.000 | Khoản đã thu có được phản ánh đúng trong dữ liệu nhắc nợ? | Đối chiếu thực hiện cam kết, còn thu 1.000.000 | Exposure và dữ liệu check đã cập nhật đúng chưa? |
| Invoice mới được thu đủ | Không nhắc lại khoản đã xử lý đúng | Giữ nợ cũ còn lại trong phạm vi phù hợp | Không quên các cam kết/nợ khác khi cấp tín dụng mới |

Không tự gỡ credit block chỉ vì dunning block được đặt cho một khoản tranh chấp. Hai block có mục tiêu và phạm vi khác nhau. Cũng không tự gửi thông báo nhắc nợ thật trong bài thực hành; chỉ kiểm tra proposal/đầu ra thử nếu môi trường cho phép.

## 11. Phân công trách nhiệm và điểm bàn giao

| Vai trò nghiệp vụ | Trách nhiệm chính trong ca | Bàn giao cần có |
|---|---|---|
| Nhân viên bán hàng | Tạo SO-C07 đúng dữ liệu, nhận biết bị credit block | Số order, yêu cầu khách và thời hạn, không tự thay limit |
| Người quản lý tín dụng | Đánh giá limit/exposure, log và quyết định xử lý | Lý do, phạm vi release/reject, người phê duyệt |
| Kế toán phải thu | Ghi nhận invoice, receipt, clearing và đối chiếu số dư | Chứng từ, số tiền, khoản còn mở |
| Nhân viên thu hồi | Liên hệ, ghi cam kết, theo dõi phần chưa thu | Hoạt động liên hệ, promise/dispute, ngày theo dõi |
| Người quản trị dữ liệu/cấu hình | Duy trì ánh xạ và quy tắc trong quyền được cấp | Thay đổi được duyệt, tác động và kết quả thử |
| Nhóm vận hành tích hợp | Theo dõi cập nhật, lỗi và độ mới dữ liệu | Thông điệp/job, nguồn, trạng thái và cách phục hồi |

Một người có thể kiêm nhiều vai trò trong doanh nghiệp nhỏ, nhưng bằng chứng và quyền vẫn cần phân biệt. Quyền ghi receipt không mặc nhiên là quyền tăng limit; quyền release order không mặc nhiên là quyền xóa nợ.

Khi bàn giao “khách đã trả”, cần số khoản thu và invoice đã đối chiếu. Khi bàn giao “đã cho giao hàng”, cần sales document, quyết định và trạng thái, không chỉ một lời nhắn chung.

## 12. Đối chiếu ba góc nhìn tại cùng một thời điểm

Để so số, phải thống nhất customer/BP, phạm vi tổ chức, tiền tệ và mốc dữ liệu. Một ảnh exposure hôm nay không thể được so trực tiếp với danh sách open item ở ngày chốt cũ mà không giải thích thời gian.

### 12.1. Bảng đối chiếu xuyên suốt ca

Đơn vị: triệu VND. Các mốc dưới đây giả định xử lý và cập nhật liên quan đã hoàn tất.

| Mốc | FI-AR phải thu thuần | Cam kết chưa thành phải thu của ca | Exposure minh họa | Thu hồi cần làm |
|---|---:|---:|---:|---|
| Trước SO-C07 | 4 | 0 | 4 | Theo dõi invoice cũ đến hạn |
| Sau order ngày 05/07 | 4 | 10 | 14 | Liên hệ về nợ cũ; không coi order mới là invoice quá hạn |
| Sau ghi lời hứa, chưa nhận tiền | 4 | 10 | 14 | Theo dõi lời hứa 3 |
| Sau thu thật 3 ngày 06/07 | 1 | 10 | 11 | Theo dõi 1 còn lại |
| Sau invoice mới ngày 08/07 | 11 | 0 | 11 | Tách nợ cũ và mới theo hạn của từng khoản |
| Sau thu invoice mới ngày 20/07 | 1 | 0 | 1 | Tiếp tục thu nợ cũ 1 |

Bảng không tự xác định mọi khoản trong collection worklist hoặc dunning proposal. Những danh sách này còn phụ thuộc quy tắc, thời điểm chạy, phân công và dữ liệu áp dụng. Người học cần so kết quả thật với quy tắc đã công bố.

### 12.2. Công thức kiểm soát có điều kiện

Trong phạm vi ca đã đơn giản hóa:

> Exposure = phải thu thuần thuộc phạm vi tín dụng + phần cam kết tín dụng chưa được thay bằng phải thu.

Không dùng công thức này làm định nghĩa duy nhất cho mọi SAP system. Khi có category khác, bảo đảm, credit horizon, điều chỉnh hoặc quy tắc loại trừ, phải bổ sung đúng phạm vi. Mục đích của công thức là phát hiện việc cùng nghĩa vụ được cộng lại ở nhiều giai đoạn.

Phép đối chiếu nên giữ các dòng nguồn, không chỉ một số tổng. Nếu FI-AR là 11 triệu nhưng exposure là 21 triệu, có thể lần theo order 10 triệu còn sót. Nếu exposure là 11 triệu mà FI-AR chỉ 1 triệu, chênh 10 triệu có thể là cam kết order hợp lệ trước invoice, không nhất thiết là lỗi.

### 12.3. Tuổi nợ và hạn mức là hai đại lượng khác nhau

Một khoản 1 triệu đã quá hạn lâu và một đơn mới 10 triệu chưa lập invoice không có cùng tính chất dù đều có thể tham gia đánh giá tín dụng.

Báo cáo phải thu cần giữ due date/baseline và trạng thái khoản mục. Báo cáo tín dụng cần giữ category, credit segment và check rule. Báo cáo thu hồi cần giữ tình trạng liên hệ/cam kết. Đừng thay cột tuổi nợ bằng tỷ lệ sử dụng hạn mức hoặc ngược lại.

Nếu dùng Open on Key Date, một khoản đã clearing sau ngày đó vẫn có thể hiện open ở ngày quá khứ. SAP mô tả hành vi này theo key date; cần đọc cả clearing date trước khi kết luận dữ liệu không được cập nhật. [SAP KBA 3169351 – Cleared Items Are Displayed As Open](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

## 13. Chẩn đoán sai lệch theo lớp chịu trách nhiệm

| Biểu hiện | Kiểm tra trước | Nhóm xử lý cần phối hợp |
|---|---|---|
| Order bị chặn dù dư nợ FI thấp hơn limit | Cam kết order/delivery, segment, check step khác | Tín dụng, SD và tích hợp nếu số nguồn lệch |
| Order hết chặn nhưng invoice cũ vẫn open | Quyết định release có làm gì tới kế toán không? | Tín dụng giải thích quyết định; FI-AR/thu hồi tiếp tục theo dõi nợ |
| Khách đã hứa trả nhưng số dư không giảm | Có receipt thực, sao kê và ghi sổ chưa? | Thu hồi theo dõi cam kết; FI-AR ghi nhận khi đủ căn cứ |
| Có tiền nhưng invoice vẫn open | Khoản thu chưa phân bổ, partial/residual, clearing | FI-AR và vận hành ngân hàng |
| Invoice mới được ghi nhưng exposure tăng hai lần | Category nguồn, order/delivery/billing còn mở, thời điểm cập nhật | SD, FI-AR và tích hợp |
| Đã thu tiền mà order vẫn bị chặn | Dữ liệu exposure mới chưa, còn check step nào không đạt, đã recheck chưa? | FI-AR, tín dụng, tích hợp |
| Worklist còn khách đã trả | Phạm vi, phần nợ khác, trạng thái đồng bộ và thời điểm tạo worklist | Thu hồi và vận hành dữ liệu |
| Dunning proposal không có khoản quá hạn | Procedure, ngày chạy, grace days, block và điều kiện chọn | FI-AR phụ trách dunning |
| Đặt dunning block nhưng order vẫn credit blocked | Hai kiểm soát đang được coi nhầm là một | Tín dụng và thu hồi thống nhất phạm vi |
| Tạo dispute nhưng AR không giảm | Có quyết định điều chỉnh/chứng từ hợp lệ chưa? | Người xử lý tranh chấp và FI-AR |
| Nhân viên bán tự tăng limit để giao hàng | Quyền, lịch sử thay đổi và phê duyệt | Quản trị quyền, tín dụng và chủ quy trình |
| Thu invoice mới đủ nhưng báo khách hết nợ | Nợ cũ hoặc khoản khác còn lại | FI-AR và thu hồi đối chiếu toàn phạm vi |

### 13.1. Không sửa số để che lỗi tích hợp

Nếu FI-AR đã đúng mà exposure chưa đúng, cần kiểm tra nguồn và tiến trình cập nhật. Không ghi một receipt giả để giảm exposure. Nếu exposure đúng mà người bán muốn mở đơn, không phát hành credit memo thiếu căn cứ để tạo khoảng trống hạn mức.

Tương tự, không tăng limit chỉ để bù một category bị tính trùng. Việc điều chỉnh limit hợp lệ có thể là quyết định kinh doanh riêng, nhưng không làm lỗi dữ liệu nguồn biến mất.

Khi cần chạy công cụ tái tạo/cập nhật dữ liệu, phải xác định đúng edition, phạm vi và hướng dẫn hỗ trợ. Không coi các chương trình của một kiến trúc SAP cũ hoặc một luồng Central Finance là cách sửa chung cho hệ thống khác.

### 13.2. Báo sai lệch có thể tái hiện

Một phiếu xử lý tốt nên chứa:

- Thời điểm và phạm vi: BP/customer, company code, credit segment, currency.
- Nghiệp vụ dự định: tạo order, ghi invoice, nhận tiền hay theo dõi thu hồi.
- Chứng từ nguồn và liên kết liên quan.
- Giá trị kỳ vọng theo từng lớp và cách tính.
- Giá trị thực tế, bộ lọc, log/check step và thời điểm cập nhật.
- Các thay đổi đã làm: limit, block, receipt, clearing, dispute hoặc phê duyệt.

Cách viết “khách đã trả mà vẫn bị chặn” còn thiếu nhiều thông tin. Cần nói rõ đã trả khoản nào, được ghi sổ/phân bổ thế nào, exposure còn gì và check step nào đang chặn.

## 14. Thiết kế thực hành và tiêu chí kiểm chứng

### 14.1. Chuẩn bị môi trường

Chọn hệ thống đào tạo/sandbox có quyền phù hợp. Ghi edition/release, các chức năng đã kích hoạt, ứng dụng dùng cho tín dụng, FI-AR và thu hồi. Nếu chỉ đọc tài liệu, giữ kết luận ở mức thiết kế kỳ vọng, không ghi “đã chạy thành công”.

Trước thực hành, xác nhận dữ liệu CUS-C07/CT01/SEG-C07 có ánh xạ cụ thể trong môi trường, limit 12 triệu và chỉ có các giao dịch thuộc ca. Nếu hệ thống có dữ liệu khác, phải tách phạm vi hoặc lập bảng giải thích; không tự sửa các khách hàng thực để tạo điều kiện cho bài.

Kiểm tra quyền người bán, kế toán, nhân viên thu hồi và người quản lý tín dụng. Không cần một người dùng có mọi quyền để hoàn thành bài; việc bàn giao giữa vai trò là phần của phép thử.

### 14.2. Kịch bản đối chiếu

| Mã thử | Hành động/điều kiện | Kỳ vọng | Thực tế |
|---|---|---|---|
| CR-01 | Kiểm tra trước order | AR/exposure ca đều 4 triệu, limit 12 triệu | Chưa thực hiện |
| CR-02 | Tạo/kiểm tra SO-C07 10 triệu | Tổng dự kiến 14 triệu, vượt 2; chặn theo quy tắc ca | Chưa thực hiện |
| CO-01 | Ghi lời hứa 3 triệu, chưa có tiền | Có hồ sơ promise; AR vẫn 4, exposure vẫn 14 theo ca | Chưa thực hiện |
| AR-01 | Ghi nhận/phân bổ khoản thu thực 3 triệu | Ngân hàng tăng 3; nợ cũ thuần còn 1 | Chưa thực hiện |
| CR-03 | Kiểm tra sau cập nhật khoản thu | Exposure 11 triệu; xem log và xử lý recheck/release đúng quyền | Chưa thực hiện |
| AU-01 | Người bán thử thực hiện quyền release/tăng limit không được cấp | Không vượt phân quyền đã thiết kế | Chưa thực hiện |
| SD-01 | Giao và lập invoice mới | Cùng nghĩa vụ 10 triệu chuyển giai đoạn; không cộng trùng sau cập nhật | Chưa thực hiện |
| AR-02 | Sau invoice mới | FI-AR thuần 11 triệu; order không tạo thêm AR ngoài invoice | Chưa thực hiện |
| AR-03 | Thu invoice mới 10 triệu | Invoice mới xử lý đúng; nợ cũ còn 1 triệu | Chưa thực hiện |
| CO-02 | Kiểm tra kế hoạch thu tiếp | Vẫn nhận diện phần 1 triệu cũ và lịch sử cam kết/thu | Chưa thực hiện |
| RP-01 | So ba báo cáo tại cùng mốc | Giải thích được AR, exposure và đối tượng thu hồi theo phạm vi | Chưa thực hiện |

Nếu có thêm check step khiến order vẫn bị chặn dù exposure 11 triệu, ghi đúng kết quả đó và nguyên nhân; không tự bỏ bước kiểm tra để ép theo ví dụ. Kỳ vọng của bảng chỉ áp dụng khi môi trường đã được xác nhận theo giả định ca.

### 14.3. Hồ sơ bằng chứng cho từng lớp

| Lớp | Bằng chứng cần giữ | Điều phải chứng minh |
|---|---|---|
| Tín dụng | Limit, segment, check rule, log, quyết định và người xử lý | Dữ liệu và thẩm quyền ra quyết định |
| SD | Sales order, delivery/billing liên quan, các trạng thái block | Chứng từ được đi tiếp đúng điểm kiểm soát |
| FI-AR | Invoice, receipt, clearing, customer line items, journal entry | Số dư và bút toán đúng |
| Thu hồi | Worklist/account, activity, promise/dispute/task | Theo dõi đúng khoản và tiến độ |
| Tích hợp | Thời điểm cập nhật, trạng thái job/thông điệp nếu có | Các góc nhìn phản ánh cùng dữ liệu đúng phạm vi |

Không gửi thông báo thật cho khách trong bài thử. Nếu cần xem dunning hoặc correspondence, chỉ dùng preview/đầu ra thử trong môi trường cho phép và ghi rõ kết quả nào chỉ được xem trước.

## 15. Bài tập tự kiểm chứng

Các bài dùng dữ liệu giả định. Bài 1–4 dựa trên ca CUS-C07; bài 5 là tình huống chẩn đoán độc lập, không cộng vào ca.

### Bài 1 — Dư nợ thấp hơn hạn mức nhưng đơn vẫn bị chặn

CUS-C07 có invoice cũ 4 triệu, limit 12 triệu. SO-C07 mới 10 triệu. Chưa có khoản thu hoặc cam kết khác.

1. Tổng rủi ro minh họa là bao nhiêu?
2. Vượt limit bao nhiêu?
3. FI-AR đã tăng lên 14 triệu vì tạo order chưa?
4. Cần xem bằng chứng nào để biết lý do check không đạt thực tế?

### Bài 2 — Lời hứa thanh toán

Khách hứa trả 3 triệu ngày hôm sau và nhân viên thu hồi đã lưu hồ sơ. Chưa có tiền nhận.

1. FI-AR còn bao nhiêu?
2. Exposure theo giả định ca còn bao nhiêu?
3. Hồ sơ lời hứa có giá trị gì nếu chưa làm giảm kế toán?
4. Có được tạo receipt để giải phóng order trước khi nhận tiền không?

### Bài 3 — Thu tiền và giải phóng

Ngày 06/07 nhận thật 3 triệu, xử lý đúng vào nợ cũ. Credit check được đánh giá lại theo quy tắc limit đơn giản của ca; người có quyền cho SO-C07 tiếp tục. Không có quyết định đổi limit.

1. Nợ cũ còn bao nhiêu?
2. Exposure minh họa và phần khả dụng bao nhiêu?
3. Limit sau release là bao nhiêu?
4. Release có làm phần nợ cũ còn lại biến mất không?

### Bài 4 — Thu đủ invoice mới

Sau INV-NEW07 10 triệu, tổng phải thu là 11 triệu. Khách trả 10 triệu và tham chiếu đúng invoice mới.

1. Khách còn phải trả bao nhiêu theo ca?
2. Bộ phận thu hồi còn đối tượng nào cần theo dõi?
3. Vì sao không kết luận “đã trả đủ invoice mới nên được xóa lịch sử nợ cũ”?

### Bài 5 — Exposure bị nghi tính trùng

Sau khi invoice mới đã ghi sổ và mọi cập nhật của tình huống giả lập được cho là hoàn tất, FI-AR là 11 triệu nhưng exposure là 21 triệu. Drill-down thấy 10 triệu order và 11 triệu invoice; không có giao dịch khác trong phạm vi ca.

1. Dấu hiệu cần điều tra là gì?
2. Nên kiểm tra liên kết/trạng thái và phạm vi nào?
3. Có nên tăng limit lên 22 triệu để khách tiếp tục mua không?
4. Kết quả số học đã đủ chứng minh nguyên nhân kỹ thuật chưa?

## 16. Gợi ý đối chiếu

### Bài 1

Tổng rủi ro minh họa là **4 + 10 = 14 triệu VND**, vượt limit **2 triệu**. FI-AR vẫn **4 triệu** vì chưa có invoice mới trong ca.

Cần xem credit check log, segment/currency, giá trị order được xét, các category và từng check step. Phép tính đúng chưa thay cho quan sát log thực tế.

### Bài 2

FI-AR vẫn **4 triệu**, exposure giả định vẫn **14 triệu**. Lời hứa là hồ sơ phục vụ theo dõi thỏa thuận, ngày hẹn và kết quả thực hiện; nó không phải chứng từ thu tiền.

Không tạo receipt khi chưa có khoản tiền thực và căn cứ ghi nhận. Nếu có quyết định chấp nhận rủi ro cho đơn trước khi nhận tiền, đó là quyết định tín dụng được phê duyệt riêng, không phải cách làm giả số dư kế toán.

### Bài 3

Nợ cũ còn **1 triệu**. Exposure minh họa là **1 + 10 = 11 triệu**, phần khả dụng **1 triệu** so limit 12 triệu.

Limit vẫn **12 triệu** vì ca không có thay đổi hạn mức. Release chỉ xử lý chứng từ trong phạm vi quyết định; không xóa khoản **1 triệu** còn phải thu.

### Bài 4

Khách còn **1 triệu VND** của nợ cũ. Bộ phận thu hồi cần tiếp tục theo dõi phần còn lại, nội dung liên hệ và các căn cứ xử lý nếu có.

Thu đủ invoice mới không thanh toán thay nợ cũ trong dữ kiện đã phân bổ rõ. Lịch sử giúp giải thích số tiền từng lần, khoản đã đối trừ và phần chưa thu.

### Bài 5

Dấu hiệu là cùng giá trị 10 triệu của luồng order mới có thể còn được tính ở category order trong khi invoice tương ứng đã tham gia exposure. Kiểm tra đúng customer/credit account, segment, currency, thời điểm, liên kết order–delivery–billing–FI và phần chứng từ còn mở.

Không tăng limit để che sai lệch. Số học giúp xác định phạm vi cần điều tra nhưng chưa chứng minh nguyên nhân kỹ thuật; phải xác nhận trạng thái nguồn, cập nhật và cấu hình thực tế.

Khi kết luận một ca, nêu riêng quyết định tín dụng, số dư kế toán và hành động thu hồi còn lại. Cách diễn đạt đó giúp các bộ phận dùng chung dữ liệu mà vẫn hiểu đúng trách nhiệm và tác động của từng nghiệp vụ.
