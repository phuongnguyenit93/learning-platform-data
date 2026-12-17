# Phân tách nhiệm vụ và kiểm tra xung đột SoD

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc phân tách nhiệm vụ (Segregation of Duties – SoD) và vì sao một người không nên kiểm soát toàn bộ chuỗi giao dịch có rủi ro.
2. Phân biệt xung đột quyền tiềm ẩn, xung đột thực tế, vi phạm SoD và rủi ro được giảm thiểu bằng kiểm soát bù trừ.
3. Phân tích quyền hiệu lực của người dùng từ role, nhóm quyền, quyền kế thừa, phạm vi tổ chức, quyền kỹ thuật và tài khoản dịch vụ.
4. Xây dựng ma trận xung đột theo quy trình ERP như Procure-to-Pay, Order-to-Cash, quản lý dữ liệu chủ, kho, kế toán và nhân sự – tiền lương.
5. Thiết kế quy tắc kiểm tra SoD theo chức năng, thao tác, đối tượng dữ liệu, pháp nhân và ngưỡng nghiệp vụ.
6. Phân biệt kiểm soát phòng ngừa với kiểm soát phát hiện; lựa chọn biện pháp giảm thiểu phù hợp khi tổ chức không thể tách hoàn toàn nhân sự.
7. Tổ chức phân tích SoD trước khi cấp quyền, rà soát định kỳ, xử lý thay đổi công việc và quản lý quyền khẩn cấp.
8. Thiết kế test case dương tính, âm tính và kiểm tra đường truy cập gián tiếp để chứng minh xung đột được ngăn chặn hoặc phát hiện.
9. Lập hồ sơ ngoại lệ có owner, approver, thời hạn, kiểm soát bù trừ và bằng chứng đóng.

Bài thuộc chương **Phân quyền và kiểm soát** của **ERP_IMPLEMENTATION**. Dự án ERP phải thiết kế vai trò, phạm vi dữ liệu và quyền thao tác phù hợp với quy trình liên phòng ban. SoD là một phần của thiết kế kiểm soát đó: tách các nhiệm vụ có thể kết hợp để tạo, phê duyệt, ghi nhận hoặc che giấu một giao dịch sai. Nếu một người vừa tạo nhà cung cấp, tự thay đổi tài khoản ngân hàng, duyệt hóa đơn và phát hành thanh toán, một sai sót hoặc hành vi gian lận có thể đi qua toàn bộ quy trình mà không có kiểm tra độc lập. Bài học hướng dẫn nhận diện tổ hợp quyền rủi ro, kiểm tra quyền hiệu lực và vận hành biện pháp kiểm soát có thể kiểm chứng.

## 1. SoD là gì và kiểm soát điều gì?

Segregation of Duties (SoD), hay phân tách nhiệm vụ, là nguyên tắc phân chia các bước quan trọng của một quy trình cho những cá nhân hoặc vai trò độc lập phù hợp, để một người không thể tự mình thực hiện toàn bộ chuỗi hành động có khả năng gây ra hoặc che giấu sai phạm.

Trong ERP, SoD thường tách các nhóm công việc:

- Khởi tạo yêu cầu hoặc giao dịch.
- Tạo/cập nhật dữ liệu chủ.
- Kiểm tra tính hợp lệ.
- Phê duyệt.
- Thực hiện hoặc ghi sổ.
- Thanh toán/giải ngân.
- Đối chiếu độc lập.
- Quản trị quyền và cấu hình kiểm soát.

SoD giúp giảm khả năng gian lận, sai sót không bị phát hiện, lạm dụng quyền và xung đột lợi ích. Nó cũng tạo ra dấu vết trách nhiệm: ai đề nghị, ai kiểm tra, ai phê duyệt và ai thực hiện.

### 1.1. SoD không chỉ là hai chức danh khác nhau

Hai người có chức danh khác nhau vẫn có thể cùng nắm các quyền xung đột. Ngược lại, một người có thể kiêm nhiều vai trò công việc nhưng không tạo xung đột nếu quyền và phạm vi được thiết kế đúng, hoặc nếu kiểm soát bù trừ độc lập được phê duyệt.

Phân tích phải dựa trên **quyền hiệu lực thực tế** và khả năng kết hợp các thao tác, không chỉ dựa vào tên chức danh, phòng ban hoặc tên role.

Ví dụ:
- Nhân viên AP và kế toán tổng hợp có thể thuộc hai nhóm công việc khác nhau, nhưng nếu một tài khoản có quyền tạo nhà cung cấp, sửa tài khoản ngân hàng và duyệt thanh toán, xung đột vẫn tồn tại.
- Người quản trị hệ thống có thể không có role nghiệp vụ nhưng có quyền cấp role, thay đổi cấu hình hoặc truy cập dữ liệu qua công cụ kỹ thuật. Những quyền này cũng cần được phân tích.
- Người chỉ có quyền xem có thể không tạo giao dịch, nhưng nếu có quyền export hàng loạt dữ liệu ngân hàng hoặc lương thì vẫn có rủi ro bảo mật và riêng tư, dù đó không phải xung đột tạo–duyệt truyền thống.

### 1.2. Mục tiêu của SoD

Một thiết kế SoD tốt cần:

1. Ngăn một người khởi tạo và tự phê duyệt giao dịch của chính mình khi quy trình yêu cầu độc lập.
2. Ngăn một người vừa thay đổi dữ liệu trọng yếu vừa tự xác nhận thay đổi.
3. Tách quyền ghi nhận giao dịch khỏi quyền giải ngân hoặc giao hàng khi rủi ro yêu cầu.
4. Bảo đảm đối chiếu được thực hiện bởi người không tự tạo ra sai lệch cần kiểm tra.
5. Giới hạn khả năng tự cấp quyền hoặc tự vô hiệu hóa kiểm soát.
6. Phát hiện tổ hợp quyền tích lũy qua nhiều role, nhiều pháp nhân hoặc nhiều hệ thống.
7. Cho phép tổ chức nhỏ vận hành với kiểm soát bù trừ có bằng chứng khi không thể tách nhân sự hoàn toàn.

## 2. Phân biệt xung đột tiềm ẩn, vi phạm và rủi ro được giảm thiểu

Các thuật ngữ cần được dùng nhất quán trong ma trận SoD và báo cáo.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Inherent conflict | Hai quyền có thể kết hợp thành hành vi rủi ro theo quy tắc | Tạo nhà cung cấp + duyệt nhà cung cấp |
| Potential conflict | Một người có cả hai quyền, nhưng chưa có bằng chứng đã thực hiện chuỗi hành động | User có quyền tạo và duyệt hóa đơn |
| Actual violation | Người dùng đã thực hiện hành động xung đột trong cùng quy trình/giao dịch theo định nghĩa kiểm soát | Cùng người tạo và duyệt một hóa đơn |
| Mitigated risk | Xung đột vẫn tồn tại về mặt quyền nhưng có kiểm soát bù trừ được thiết kế, thực hiện và kiểm chứng | Người dùng tạo giao dịch; quản lý độc lập rà soát 100% trước ghi sổ |
| False positive | Công cụ phát hiện tổ hợp quyền nhưng quy tắc/phạm vi thực tế không tạo xung đột | Hai quyền chỉ áp dụng cho hai pháp nhân tách biệt và hệ thống thực thi cách ly đúng |
| False negative | Công cụ không phát hiện tổ hợp quyền thực tế do thiếu role, quyền gián tiếp hoặc hệ thống ngoài phạm vi | User có quyền qua role kế thừa hoặc tài khoản dịch vụ dùng chung |

Không nên gọi mọi potential conflict là một hành vi gian lận. Nhưng cũng không được bỏ qua potential conflict chỉ vì chưa thấy người dùng thực hiện giao dịch. Phân tích quyền là hoạt động phòng ngừa; phân tích log giao dịch là hoạt động phát hiện.

### 2.1. Phân biệt xung đột quyền và xung đột giao dịch

- **Xung đột quyền:** một user có thể thực hiện hai chức năng không nên kết hợp.
- **Xung đột giao dịch:** cùng một user đã thực hiện hai bước xung đột trên cùng một đối tượng hoặc cùng một quy trình.

Ví dụ, một kế toán có quyền tạo và duyệt hóa đơn có potential conflict. Nếu người đó tạo hóa đơn INV-100 và cũng duyệt INV-100, đó là actual violation theo quy tắc áp dụng. Nếu họ chỉ tạo hóa đơn, log chưa chứng minh có vi phạm giao dịch, nhưng quyền vẫn cần được xử lý hoặc giảm thiểu.

### 2.2. SoD và nguyên tắc quyền tối thiểu

Least privilege yêu cầu mỗi người có đúng quyền cần cho công việc. SoD kiểm tra liệu các quyền được cấp có thể kết hợp thành một chuỗi hành động rủi ro hay không.

Hai nguyên tắc bổ trợ:
- Quyền tối thiểu giảm số thao tác không cần thiết.
- SoD ngăn các quyền còn lại kết hợp thành quyền kiểm soát quá mức.

Chỉ áp dụng một trong hai là chưa đủ. Một role có thể được thiết kế riêng lẻ hợp lệ nhưng khi một người nhận nhiều role, tổ hợp quyền có thể tạo xung đột.

## 3. Xác định chức năng và cặp quyền xung đột

Trước khi cấu hình SoD, cần mô tả các chức năng nghiệp vụ và hành động mà người dùng có thể thực hiện.

Một chức năng nên được định nghĩa bằng:
- Quy trình và bước nghiệp vụ.
- Đối tượng dữ liệu.
- Thao tác (create, change, approve, post, pay, release, reconcile…).
- Phạm vi pháp nhân/chi nhánh/kho.
- Ngưỡng giá trị hoặc điều kiện áp dụng.
- Vai trò được phép.
- Bằng chứng audit.

### 3.1. Các cặp quyền thường gặp

| Chức năng A | Chức năng B | Rủi ro chính |
|---|---|---|
| Tạo nhà cung cấp | Duyệt nhà cung cấp | Tự tạo đối tượng không hợp lệ và tự hợp thức hóa |
| Thay đổi tài khoản ngân hàng nhà cung cấp | Duyệt thay đổi tài khoản | Chuyển tiền đến tài khoản chưa được xác minh |
| Tạo hóa đơn phải trả | Duyệt hóa đơn | Tự ghi nhận nghĩa vụ và tự phê duyệt |
| Tạo/đề nghị thanh toán | Phê duyệt hoặc phát hành thanh toán | Tự khởi tạo và tự giải ngân |
| Tạo đơn mua | Phê duyệt đơn mua | Tự đặt hàng vượt nhu cầu hoặc thẩm quyền |
| Nhận hàng | Duyệt điều chỉnh nhận hàng | Che giấu nhận thiếu/thừa |
| Điều chỉnh tồn kho | Duyệt điều chỉnh tồn kho | Che giấu thất thoát hoặc thao túng tồn |
| Tạo khách hàng | Duyệt khách hàng/hạn mức | Tạo khách hàng giả hoặc cấp hạn mức sai |
| Tạo đơn bán/chiết khấu | Duyệt ngoại lệ giá | Tự cấp ưu đãi vượt thẩm quyền |
| Tạo bút toán nhật ký | Phê duyệt/ghi sổ bút toán | Tự tạo và tự ghi nhận bút toán sai |
| Duy trì bảng ánh xạ tài khoản | Phê duyệt thay đổi mapping | Tự đổi cách ghi nhận tài chính |
| Cấp role/quyền | Phê duyệt quyền của chính mình | Tự mở rộng quyền không kiểm soát |
| Thay đổi cấu hình audit | Quản trị hệ thống có quyền truy cập dữ liệu | Tắt/né kiểm soát và che giấu hành động |
| Tính lương | Duyệt bảng lương/phát hành thanh toán | Tự thay đổi thu nhập và giải ngân |

Danh sách này là ví dụ. Mỗi doanh nghiệp cần xác nhận quy trình, quyền thực tế, ngưỡng và trách nhiệm phê duyệt của mình.

### 3.2. Tách quyền theo hành động

Không gộp mọi quyền thành “có quyền module”. Một ma trận chi tiết nên phân biệt:

- READ: xem.
- CREATE: tạo.
- UPDATE: sửa.
- DELETE/CANCEL: xóa hoặc hủy.
- SUBMIT: gửi phê duyệt.
- APPROVE/REJECT: phê duyệt/từ chối.
- POST/RELEASE: ghi sổ/phát hành.
- PAY/EXECUTE: thanh toán/thực hiện.
- EXPORT/SHARE: xuất/chia sẻ.
- ADMINISTER: cấu hình/quản trị.

Quyền xem, sửa và phê duyệt có rủi ro khác nhau. Một người được xem tài khoản ngân hàng không đồng nghĩa được thay đổi; người được tạo lệnh thanh toán không đồng nghĩa được phát hành lệnh.

### 3.3. Tổ hợp quyền ba bước trở lên

Một số rủi ro không thể diễn tả bằng một cặp quyền đơn giản. Ví dụ:
- Tạo nhà cung cấp.
- Tạo hóa đơn.
- Phê duyệt thanh toán.
- Thay đổi tài khoản ngân hàng.

Tổ hợp này có thể cho phép người dùng kiểm soát gần như toàn bộ chuỗi P2P. Ma trận cần hỗ trợ cả xung đột hai chức năng và tổ hợp nhiều chức năng (toxic combination). Nếu chỉ kiểm tra từng cặp riêng lẻ, có thể bỏ sót rủi ro chỉ xuất hiện khi kết hợp ba hoặc nhiều quyền.

## 4. Ma trận SoD theo quy trình ERP

### 4.1. Procure-to-Pay (P2P)

| Nhóm chức năng | Quyền ví dụ | Không nên kết hợp với |
|---|---|---|
| Supplier master | Tạo/sửa nhà cung cấp | Duyệt nhà cung cấp hoặc thay đổi ngân hàng do chính mình tạo |
| Bank master | Thay đổi tài khoản ngân hàng | Tự duyệt thay đổi và phát hành thanh toán |
| Procurement | Tạo yêu cầu/đơn mua | Tự duyệt đơn mua vượt thẩm quyền |
| Receiving | Xác nhận nhận hàng | Tự duyệt điều chỉnh nhận hàng trọng yếu |
| Accounts Payable | Nhập hóa đơn | Tự duyệt hóa đơn hoặc tự phát hành thanh toán |
| Payment | Tạo lệnh thanh toán | Tự duyệt/phát hành cùng lệnh |
| Reconciliation | Đối chiếu nhà cung cấp/ngân hàng | Tự đối chiếu giao dịch do chính mình tạo mà không có review độc lập |

Một luồng kiểm soát điển hình:
- Bộ phận mua đề nghị.
- Người có thẩm quyền duyệt đơn.
- Kho xác nhận nhận hàng.
- AP nhập và đối chiếu hóa đơn.
- Người duyệt thanh toán độc lập phê duyệt.
- Treasury thực hiện thanh toán.
- Người khác hoặc quy trình độc lập đối chiếu sao kê.

Không nhất thiết mỗi bước phải là một nhân sự khác trong mọi tổ chức. Cần đánh giá mức rủi ro, giá trị, khối lượng và kiểm soát bù trừ.

### 4.2. Order-to-Cash (O2C)

| Nhóm chức năng | Quyền ví dụ | Không nên kết hợp với |
|---|---|---|
| Customer master | Tạo/sửa khách hàng | Tự duyệt khách hàng/hạn mức |
| Credit management | Thay đổi hạn mức/điều khoản tín dụng | Tự phê duyệt thay đổi do mình tạo |
| Sales order | Tạo đơn bán | Tự duyệt ngoại lệ giá/chiết khấu |
| Pricing | Thay đổi bảng giá/chiết khấu | Duyệt giá ngoại lệ do mình tạo |
| Delivery | Tạo/điều chỉnh giao hàng | Tự xác nhận điều chỉnh thiếu/thừa |
| Billing | Tạo hóa đơn | Sửa master giá/tín dụng và tự duyệt ngoại lệ |
| Cash application | Phân bổ tiền thu | Tự điều chỉnh công nợ và tự đối chiếu |

Cần tách quyền sửa hạn mức tín dụng khỏi quyền duyệt ngoại lệ bán hàng nếu tổ hợp có thể làm tăng rủi ro nợ xấu. Quyền xử lý tranh chấp hoặc write-off cũng cần phê duyệt theo hạn mức.

### 4.3. Record-to-Report (R2R)

| Chức năng A | Chức năng B | Rủi ro |
|---|---|---|
| Tạo journal entry | Phê duyệt/ghi sổ journal entry | Tự tạo và tự ghi nhận bút toán |
| Duy trì chart of accounts | Duyệt thay đổi chart of accounts | Tự thay đổi cấu trúc và hợp thức hóa |
| Duy trì posting rule | Duyệt posting rule | Điều hướng giao dịch sang tài khoản sai |
| Mở/đóng kỳ kế toán | Ghi sổ giao dịch trong kỳ | Thay đổi kỳ để né kiểm soát |
| Đối chiếu tài khoản | Tạo/điều chỉnh giao dịch được đối chiếu | Tự xác nhận số liệu do mình tạo |
| Duy trì mapping nguồn–GL | Duyệt mapping | Tự chuyển phân loại tài chính |
| Tạo báo cáo điều chỉnh | Phê duyệt điều chỉnh | Tự phê duyệt số liệu báo cáo |

Quyền ghi sổ và quyền quản trị cấu hình kế toán cần được phân tích riêng. Quản trị kỹ thuật có thể ảnh hưởng đến dữ liệu tài chính dù không trực tiếp tạo bút toán.

### 4.4. Inventory và Warehouse

Các cặp quyền cần xem xét:
- Tạo phiếu điều chỉnh tồn + duyệt điều chỉnh.
- Tạo phiếu xuất đặc biệt + xác nhận giao hàng.
- Thực hiện kiểm kê + phê duyệt chênh lệch kiểm kê.
- Thay đổi item/UOM/lot policy + xác nhận giao dịch kho.
- Tạo transfer order + xác nhận nhận ở kho đích khi không có kiểm soát độc lập.

Phải xét phạm vi kho, vị trí, loại hàng, giá trị và trạng thái. Một người chỉ có quyền ở WH-01 có thể không xung đột với người duyệt tại WH-02 nếu hệ thống thực thi cách ly thực sự; không được giả định chỉ từ tên role.

### 4.5. Nhân sự và tiền lương

Một số tổ hợp rủi ro:
- Tạo nhân viên + duyệt hồ sơ nhân viên.
- Thay đổi lương/phụ cấp + phê duyệt thay đổi.
- Tính bảng lương + duyệt bảng lương.
- Duy trì tài khoản nhận lương + phát hành thanh toán.
- Quản trị quyền payroll + xem/xuất dữ liệu lương mà không có mục đích được phê duyệt.

Dữ liệu lương và tài khoản ngân hàng còn có rủi ro riêng tư. Phân tách nhiệm vụ phải kết hợp kiểm soát trường dữ liệu, export và audit.

## 5. Xây dựng ma trận xung đột và quy tắc SoD

Một ma trận SoD nên có mã quy tắc duy nhất và đủ thông tin để công cụ hoặc người rà soát áp dụng nhất quán.

### 5.1. Thành phần rule

| Trường | Nội dung |
|---|---|
| Rule ID | Mã quy tắc duy nhất |
| Process | P2P, O2C, R2R, Inventory, HCM… |
| Function A | Chức năng/quyền thứ nhất |
| Function B | Chức năng/quyền thứ hai |
| Operation scope | Create, update, approve, post, pay… |
| Object scope | Supplier, invoice, PO, bank account… |
| Organization scope | Company code, plant, warehouse, sales org… |
| Risk description | Rủi ro khi kết hợp |
| Severity | Mức độ nghiêm trọng |
| Preventive control | Kiểm soát ngăn chặn |
| Detective control | Kiểm soát phát hiện |
| Mitigation | Biện pháp bù trừ nếu được phép |
| Owner/approver | Người sở hữu và phê duyệt |
| Effective date/version | Ngày hiệu lực và phiên bản |
| Test evidence | Test case, kết quả và bằng chứng |

### 5.2. Ví dụ rule

~~~yaml
rule_id: SOD-P2P-001
process: Procure-to-Pay
function_a: SUPPLIER_CREATE
function_b: SUPPLIER_BANK_CHANGE_APPROVE
scope:
  legal_entity: same_legal_entity
risk: User can create a supplier and approve a sensitive bank change
severity: HIGH
preventive_control: Block conflicting access combination
detective_control: Review supplier and bank-change audit events
owner: Supplier_Master_Data_Owner
approver: Finance_Control_Owner
~~~

Đây là ví dụ mô tả logic, không phải cấu hình sẵn cho một sản phẩm ERP. Rule thực tế phải chỉ rõ quyền kỹ thuật, phạm vi dữ liệu và cách công cụ xác định user.

### 5.3. Rule theo cùng đối tượng và cùng phạm vi

Có xung đột chỉ xảy ra khi hai quyền áp dụng lên cùng đối tượng hoặc cùng phạm vi; có xung đột khác áp dụng ngay khi user có hai quyền trong cùng pháp nhân, dù chưa thao tác trên cùng bản ghi.

Cần định nghĩa:
- Same user: cùng tài khoản cá nhân hay cùng người qua nhiều tài khoản?
- Same object: cùng nhà cung cấp, hóa đơn, đơn hàng hay mọi đối tượng?
- Same organization: cùng pháp nhân, chi nhánh, kho hoặc sales org?
- Same time: quyền đồng thời hay quyền từng có trong khoảng thời gian giao nhau?
- Same transaction: có yêu cầu cùng một chứng từ hay toàn quy trình?

Không thu hẹp phạm vi chỉ để giảm số conflict nếu rủi ro thực tế không được cách ly. Nếu hai pháp nhân dùng chung tài khoản ngân hàng hoặc một user có thể chuyển dữ liệu giữa pháp nhân, xung đột vẫn có thể tồn tại.

## 6. Phân tích quyền hiệu lực của người dùng

Kiểm tra SoD phải tính tổng quyền mà người dùng thực sự có, không chỉ kiểm tra một role tại một thời điểm.

### 6.1. Nguồn quyền

- Role trực tiếp được gán.
- Role kế thừa qua nhóm hoặc tổ chức.
- Composite/derived role.
- Quyền phát sinh từ nhóm AD/SSO hoặc identity provider.
- Quyền qua workflow, API, service account hoặc batch job.
- Quyền quản trị có thể cấp hoặc thay đổi role.
- Quyền truy cập qua báo cáo, export, database hoặc công cụ hỗ trợ.
- Quyền tạm thời và quyền khẩn cấp.

Cần lập inventory các nguồn quyền trong phạm vi dự án và hiểu cách ERP thực thi chúng. Nếu chỉ lấy danh sách role gán trực tiếp mà bỏ qua quyền kế thừa, báo cáo SoD có thể thiếu.

### 6.2. Phân tích theo user, không chỉ theo role

Một role đơn lẻ có thể không xung đột. Nhưng một user có Role A và Role B có thể tạo tổ hợp xung đột.

Ví dụ:
- Role AP_ENTRY có quyền tạo hóa đơn.
- Role AP_APPROVER có quyền duyệt hóa đơn.
- Mỗi role được gán cho nhóm người dùng khác nhau.
- Một user được gán cả hai nhóm do chuyển công việc nhưng quyền cũ chưa thu hồi.

Công cụ cần tính union quyền hiệu lực của user và so với ma trận rule. Không chỉ kiểm tra xem từng role có “đạt chuẩn” riêng lẻ hay không.

### 6.3. Phạm vi tổ chức và dữ liệu

Một quyền có thể bị giới hạn theo:
- Company code/legal entity.
- Plant/warehouse/location.
- Sales organization/distribution channel.
- Purchasing organization.
- Cost center/profit center.
- Business partner/customer/vendor group.
- Ledger, chart of accounts hoặc posting period.

Phạm vi tổ chức chỉ có thể làm giảm xung đột nếu hệ thống thực thi cách ly và không có quyền vượt phạm vi. Cần test truy cập chéo pháp nhân, kho hoặc đơn vị để xác minh.

### 6.4. Quyền quản trị và quyền kỹ thuật

Một người có quyền admin có thể:
- Cấp role cho chính mình hoặc người khác.
- Thay đổi workflow phê duyệt.
- Thay đổi cấu hình audit.
- Sửa dữ liệu qua công cụ kỹ thuật.
- Chạy batch hoặc API bằng service account.
- Truy cập môi trường và file chứa dữ liệu thật.

Các quyền này phải được đưa vào phân tích SoD hoặc kiểm soát đặc quyền riêng. Không mặc định admin luôn là ngoại lệ được miễn trừ.

## 7. Kiểm soát phòng ngừa và kiểm soát phát hiện

### 7.1. Preventive controls

Kiểm soát phòng ngừa chặn xung đột trước khi quyền hoặc giao dịch có hiệu lực.

Ví dụ:
- Không cho gán hai role xung đột cho cùng user.
- Chặn người tạo tự duyệt chứng từ.
- Bắt buộc người duyệt khác người tạo.
- Giới hạn quyền theo pháp nhân, kho và ngưỡng.
- Workflow maker-checker cho thay đổi ngân hàng.
- Hạn chế quyền admin và tách tài khoản quản trị.
- Dùng time-bound access và tự hết hạn.
- Chặn service account thực hiện thao tác ngoài scope.

Ưu điểm là ngăn lỗi trước khi phát sinh. Hạn chế là có thể làm chậm quy trình hoặc không phù hợp khi nhân sự ít; cần thiết kế ngoại lệ và kiểm soát bù trừ.

### 7.2. Detective controls

Kiểm soát phát hiện tìm xung đột hoặc hành vi bất thường sau khi quyền/giao dịch đã tồn tại.

Ví dụ:
- Báo cáo user có tổ hợp role xung đột.
- Báo cáo cùng user tạo và duyệt cùng chứng từ.
- Review thay đổi supplier bank.
- Review journal entries do user có quyền đặc biệt tạo.
- Cảnh báo sử dụng break-glass.
- Rà soát quyền tạm hết hạn.
- Phân tích log export dữ liệu nhạy cảm.
- Đối chiếu danh sách nhân sự với tài khoản ERP.

Detective control cần có:
- Nguồn dữ liệu đáng tin cậy.
- Tần suất và thời hạn review.
- Người thực hiện độc lập.
- Ngưỡng cảnh báo.
- Quy trình điều tra và escalation.
- Bằng chứng đã xem xét và xử lý.

Một báo cáo được tạo tự động nhưng không ai xem hoặc không có deadline xử lý không phải kiểm soát phát hiện hiệu quả.

### 7.3. So sánh

| Tiêu chí | Preventive | Detective |
|---|---|---|
| Thời điểm | Trước khi cấp quyền/thực hiện giao dịch | Sau khi quyền/giao dịch xuất hiện |
| Mục tiêu | Ngăn xung đột phát sinh | Phát hiện và xử lý xung đột |
| Ví dụ | Chặn người tạo tự duyệt | Báo cáo người tạo và duyệt cùng chứng từ |
| Hạn chế | Có thể cản trở quy trình hợp lệ | Có thể phát hiện sau khi tác động đã xảy ra |
| Bằng chứng | Rule block, kết quả negative test | Báo cáo review, log và action closure |

Một kiểm soát tốt thường kết hợp cả hai.

## 8. Kiểm soát bù trừ khi không thể tách hoàn toàn

Doanh nghiệp nhỏ hoặc đội vận hành ít người có thể không đủ nhân sự để phân chia mọi nhiệm vụ. Khi đó có thể cân nhắc compensating control, nhưng phải đánh giá rủi ro và chứng minh kiểm soát hoạt động.

### 8.1. Ví dụ kiểm soát bù trừ

- Người quản lý độc lập rà soát 100% thay đổi tài khoản ngân hàng trước khi thanh toán.
- Báo cáo hàng ngày tất cả giao dịch do user có xung đột quyền tạo; người khác kiểm tra chứng từ và nguồn xác minh.
- Giới hạn giá trị giao dịch và yêu cầu phê duyệt cấp cao hơn.
- Tách quyền truy cập tài khoản ngân hàng đầy đủ khỏi quyền tạo thanh toán.
- Yêu cầu xác nhận ngoài hệ thống qua kênh độc lập đã được xác minh.
- Review log và báo cáo exception theo tần suất phù hợp.
- Quyền tạm có thời hạn ngắn, người giám sát phiên và hậu kiểm độc lập.
- Đối chiếu ngân hàng bởi người không tạo hoặc phát hành lệnh.

### 8.2. Điều kiện để kiểm soát bù trừ có hiệu lực

Phải trả lời:
1. Rủi ro cụ thể nào được giảm?
2. Kiểm soát có phát hiện được sai phạm trước khi tác động không, hay chỉ sau?
3. Ai thực hiện và người đó có độc lập không?
4. Tần suất có phù hợp tốc độ phát sinh giao dịch không?
5. Có kiểm tra toàn bộ hay lấy mẫu; nếu lấy mẫu thì cơ sở nào?
6. Có tiêu chí rõ để phát hiện bất thường?
7. Có bằng chứng thực hiện và xử lý ngoại lệ?
8. Có người phê duyệt chấp nhận rủi ro còn lại?
9. Có ngày hết hạn và lịch review?
10. Nếu kiểm soát thất bại, ai dừng giao dịch và escalation?

Không chấp nhận câu trả lời chung như “quản lý sẽ theo dõi” nếu không có báo cáo, tần suất, owner và bằng chứng.

### 8.3. Khi không được dùng kiểm soát bù trừ

Nếu rủi ro không thể giảm về mức được chấp nhận, hoặc kiểm soát bù trừ không độc lập/không thể kiểm chứng, phải từ chối tổ hợp quyền hoặc thay đổi quy trình. Không dùng ký duyệt hình thức để hợp thức hóa quyền kiểm soát toàn bộ chuỗi giao dịch.

## 9. Phân tích xung đột trước khi cấp quyền

SoD cần được tích hợp vào quy trình Joiner–Mover–Leaver và quản lý thay đổi role.

### 9.1. Quy trình cấp quyền

1. Quản lý/chủ quy trình nêu nhiệm vụ và lý do cần quyền.
2. Xác định role chuẩn, pháp nhân, chi nhánh, kho và thời hạn.
3. Tính quyền hiệu lực sau khi cộng quyền mới với quyền hiện có.
4. Chạy kiểm tra SoD theo ma trận phiên bản đang có hiệu lực.
5. Nếu không xung đột, phê duyệt và cấp quyền.
6. Nếu có xung đột, từ chối, điều chỉnh role hoặc đề xuất kiểm soát bù trừ.
7. Kiểm tra quyền thực tế sau cấp bằng test user hoặc access review.
8. Lưu request, approver, kết quả SoD và bằng chứng.

Không phân tích riêng quyền mới rồi bỏ qua quyền cũ. Xung đột thường xuất hiện do tích lũy role sau nhiều lần đổi vị trí.

### 9.2. Thay đổi công việc (Mover)

Khi nhân viên chuyển phòng ban, pháp nhân hoặc nhiệm vụ:
- Xác định quyền cũ không còn cần.
- Thu hồi quyền cũ trước hoặc đồng thời với cấp quyền mới theo quy trình.
- Tính lại SoD trên toàn bộ quyền hiệu lực.
- Kiểm tra xung đột phát sinh do kết hợp role cũ và mới.
- Xác nhận phạm vi tổ chức và dữ liệu.
- Cập nhật owner và quyền phê duyệt.

Không chỉ thêm role mới. Quyền tích lũy có thể khiến người dùng trở thành maker và checker trong cùng quy trình.

### 9.3. Thu hồi và rà soát định kỳ

Rà soát cần bao gồm:
- Tài khoản nhân sự đã nghỉ/chuyển vị trí.
- User có nhiều role nghiệp vụ.
- Role admin và quyền đặc quyền.
- Tài khoản dịch vụ và tích hợp.
- Vendor/consultant.
- Quyền tạm và break-glass.
- Quyền tạo và duyệt cùng chứng từ.
- Các xung đột được chấp nhận có điều kiện sắp hết hạn.

Rà soát quyền cần có xác nhận của manager hoặc owner phù hợp, nhưng người xác nhận phải có đủ thông tin để hiểu quyền và rủi ro. Không gửi một danh sách dài role kỹ thuật mà không có mô tả chức năng và tổ hợp xung đột.

## 10. Quản lý ngoại lệ SoD và quyền khẩn cấp

### 10.1. Hồ sơ ngoại lệ

Một exception record cần:
- Exception ID.
- User/service account và quyền xung đột.
- Rule ID và phiên bản.
- Pháp nhân/phạm vi dữ liệu.
- Lý do nghiệp vụ và thời gian cần.
- Rủi ro và tác động.
- Preventive/detective/compensating control.
- Owner, assignee và approver.
- Ngày bắt đầu, ngày hết hạn.
- Tần suất review và bằng chứng.
- Kết quả kiểm tra lại.
- Quyết định đóng, gia hạn hoặc thu hồi.

Ngoại lệ phải có thời hạn. Không tạo một quyền “tạm thời” nhưng không có ngày hết hạn.

### 10.2. Quyền khẩn cấp (Emergency/Break-glass)

Quyền khẩn cấp được dùng khi cần xử lý sự cố hoặc khôi phục dịch vụ mà quy trình cấp quyền thông thường không đáp ứng.

Kiểm soát tối thiểu:
- Tài khoản/danh tính riêng được bảo vệ.
- Lý do, incident/change ID và người phê duyệt nếu tình huống cho phép.
- Thời hạn ngắn và tự thu hồi.
- Cảnh báo khi sử dụng.
- Ghi log phiên và thao tác.
- Người giám sát hoặc hậu kiểm độc lập.
- Xác nhận mọi hành động và trạng thái dữ liệu sau phiên.
- Đánh giá lại quyền thường trực để không lặp lại nhu cầu khẩn cấp.

Không dùng break-glass cho công việc thường ngày hoặc để né SoD. Nếu có tình huống cần hành động ngay để bảo vệ hệ thống, thực hiện theo quy trình khẩn cấp đã được phê duyệt và hậu kiểm sớm nhất có thể.

### 10.3. Service account và tích hợp

Tài khoản dịch vụ có thể thực hiện thao tác tự động không gắn trực tiếp với nhân viên. Cần:
- Owner là cá nhân/nhóm chịu trách nhiệm.
- Mục đích và hệ thống gọi rõ.
- Quyền tối thiểu theo API, entity và thao tác.
- Không dùng chung credential với tài khoản người dùng.
- Kiểm soát thay đổi scope và secret.
- Log correlation ID và transaction ID.
- Phân tích liệu service account có thể bỏ qua maker-checker hay gọi API ghi sổ/duyệt trực tiếp không.
- Rà soát khi thay đổi integration flow hoặc vendor.

Nếu API cho phép một service account vừa tạo vừa duyệt chứng từ mà không có kiểm soát nghiệp vụ khác, đó là một rủi ro SoD cần xử lý, dù không có user cá nhân nào đăng nhập.

## 11. Kiểm tra SoD trên ERP và hệ thống liên quan

Một quy trình có thể đi qua nhiều ứng dụng. Nếu chỉ kiểm tra trong ERP, có thể bỏ sót xung đột giữa ERP, ngân hàng, middleware, hệ thống nhân sự và công cụ hỗ trợ.

### 11.1. Phân tích xuyên hệ thống

Ví dụ:
- Người tạo nhà cung cấp ở ERP có thể cập nhật tài khoản ngân hàng qua cổng vendor.
- Người duyệt lệnh ở ERP đồng thời có quyền phát hành giao dịch tại ngân hàng.
- Middleware service account có thể gọi API tạo và post chứng từ.
- Người quản trị IAM có thể tự cấp role ERP.
- Người có quyền export dữ liệu có thể thay đổi file rồi import trở lại.

Cần lập sơ đồ luồng và ánh xạ chức năng giữa các hệ thống:
- Identity/user mapping.
- Role/function mapping.
- Business object mapping.
- Transaction ID/correlation.
- Approver và execution identity.
- Audit source và thời gian đồng bộ.

### 11.2. Quyền gián tiếp và đường truy cập thay thế

Kiểm tra các đường truy cập:
- UI.
- API/OData/REST/SOAP.
- Import/export.
- Batch job.
- Workflow action.
- Database/admin tool.
- Report/dashboard drill-down.
- Mobile app.
- Service account và integration flow.

Một nút UI bị ẩn không có nghĩa API bị chặn. Kiểm soát phải thực thi ở phía server hoặc tầng có thẩm quyền, không chỉ ở giao diện.

### 11.3. Phạm vi tổ chức và phân tách pháp nhân

Có thể áp dụng kiểm soát theo pháp nhân, kho hoặc đơn vị nếu hệ thống thực thi chính xác. Cần test:
- User có quyền tạo ở E1 và duyệt ở E2 có thể kết hợp để ảnh hưởng cùng giao dịch không?
- Shared service center có quyền trên nhiều pháp nhân không?
- Có thể chuyển chứng từ từ pháp nhân này sang pháp nhân khác không?
- Tài khoản dùng chung hoặc service account có quyền xuyên tổ chức không?
- Báo cáo hợp nhất có thể drill-down sang dữ liệu hạn chế không?

Không coi hai pháp nhân là hai vùng tách biệt chỉ vì có mã company khác nhau. Phải chứng minh bằng policy, cấu hình và test truy cập.

## 12. Thiết kế kiểm tra SoD trong dự án triển khai ERP

### 12.1. Các giai đoạn

**Giai đoạn 1 – Khảo sát quy trình và rủi ro**
- Thu thập quy trình hiện tại và quy trình mục tiêu.
- Xác định điểm tạo, sửa, duyệt, ghi sổ, thanh toán và đối chiếu.
- Xác định rủi ro gian lận/sai sót và kiểm soát hiện có.
- Xác nhận owner và thẩm quyền.

**Giai đoạn 2 – Thiết kế chức năng và role**
- Chuyển chức năng thành quyền kỹ thuật.
- Tách role theo công việc.
- Xác định phạm vi tổ chức và dữ liệu.
- Tạo ma trận SoD và rule ID.

**Giai đoạn 3 – Phân tích role/user**
- Tổng hợp role, quyền kế thừa và quyền đặc quyền.
- Tính quyền hiệu lực của user.
- Chạy conflict analysis.
- Phân loại false positive và actual risk.

**Giai đoạn 4 – Thiết kế xử lý**
- Loại bỏ quyền thừa.
- Tách role hoặc thay workflow.
- Bổ sung preventive/detective control.
- Đề xuất exception nếu cần và có thể chấp nhận.

**Giai đoạn 5 – Kiểm thử**
- Test cấp quyền không xung đột.
- Test chặn tổ hợp xung đột.
- Test người tạo tự duyệt.
- Test API, batch, role kế thừa và phạm vi tổ chức.
- Test log và kiểm soát bù trừ.

**Giai đoạn 6 – Cutover và vận hành**
- Rà soát user thật trước go-live.
- Xác nhận role và exception.
- Bật cảnh báo và lịch access review.
- Theo dõi giao dịch nhạy cảm sau mở hệ thống.
- Thu hồi quyền dự án/vendor.

### 12.2. Quy trình phân tích

~~~mermaid
flowchart TD
    A["Xác định quy trình và rủi ro"] --> B["Định nghĩa chức năng/quyền"]
    B --> C["Xây ma trận SoD và rule version"]
    C --> D["Thu thập quyền hiệu lực user/service"]
    D --> E["Chạy phân tích xung đột"]
    E --> F{"Có conflict?"}
    F -- "Không" --> G["Kiểm thử quyền và lưu bằng chứng"]
    F -- "Có" --> H["Đánh giá phạm vi, severity và false positive"]
    H --> I{"Có thể loại bỏ/tách quyền?"}
    I -- "Có" --> J["Điều chỉnh role/workflow"]
    I -- "Không" --> K["Thiết kế compensating control"]
    J --> L["Retest độc lập"]
    K --> M{"Risk còn lại được duyệt?"}
    M -- "Không" --> N["Từ chối quyền / NO-GO"]
    M -- "Có" --> O["Ghi exception có hạn và owner"]
    O --> L
    G --> P["Phê duyệt và vận hành review"]
    L --> P
~~~

### 12.3. Đầu ra thiết kế

- Process/function inventory.
- Role catalogue và permission mapping.
- SoD rule matrix.
- User-to-role assignment.
- Conflict report theo user và phạm vi.
- Danh sách false positive đã xác minh.
- Exception register và mitigation plan.
- Test case, kết quả và audit evidence.
- Access review calendar.
- Hướng dẫn vận hành và escalation.

## 13. Kiểm thử SoD: chứng minh cả cho phép và từ chối

Kiểm thử cần bao gồm quyền, giao dịch và log. Một test “user không thấy nút” là chưa đủ.

### 13.1. Positive test

Chứng minh người dùng hợp lệ có thể làm nhiệm vụ trong phạm vi:
- Nhân viên AP nhập hóa đơn.
- Người duyệt độc lập phê duyệt hóa đơn.
- Treasury phát hành lệnh đã duyệt.
- Người đối chiếu xem dữ liệu và ghi nhận kết quả review.
- Service account gọi đúng endpoint được cấp.

### 13.2. Negative test

Chứng minh hành động xung đột bị chặn:
- Người tạo hóa đơn thử tự duyệt cùng hóa đơn.
- Người tạo supplier thử tự duyệt thay đổi tài khoản ngân hàng.
- Người tạo lệnh thanh toán thử tự phát hành.
- Người sửa bảng giá thử tự duyệt thay đổi.
- User có role tạo ở E1 thử duyệt giao dịch cùng phạm vi khi policy cấm.
- Service account thử gọi endpoint approve không thuộc scope.
- User chỉ có READ thử sửa qua API trực tiếp.

Kết quả cần là từ chối đúng, không phát sinh side effect, có mã lỗi phù hợp và log theo chính sách.

### 13.3. Kiểm tra phạm vi và quyền gián tiếp

- Cấp hai role riêng biệt cho cùng user để xác nhận conflict được phát hiện.
- Cấp role qua group/derived role và xác nhận phân tích vẫn tìm ra.
- Thử user có quyền ở nhiều pháp nhân.
- Thử API, import và batch job.
- Thử quyền admin có thể cấp role.
- Thử sau khi quyền tạm hết hạn.
- Thử service account và vendor account.
- Kiểm tra log khi workflow bị thay đổi.

### 13.4. Kiểm tra kiểm soát bù trừ

Nếu một user có xung đột được chấp nhận có điều kiện:
- Tạo giao dịch thử trong phạm vi được phép.
- Xác nhận báo cáo phát hiện xuất hiện đúng thời gian.
- Người review độc lập kiểm tra chứng từ, nguồn và bằng chứng.
- Kiểm tra giao dịch bất thường được escalation.
- Xác nhận ngoại lệ hết hạn hoặc quyền được thu hồi.
- Kiểm tra nếu người review vắng mặt thì có người thay thế được phê duyệt.

## 14. Tiêu chí nghiệm thu và test case mẫu

### 14.1. Tiêu chí chấp nhận

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-SOD-01 | Mỗi quy trình trọng yếu có function inventory và owner | Process map, owner sign-off |
| AC-SOD-02 | Rule SoD có ID, chức năng, phạm vi và severity | SoD rule matrix |
| AC-SOD-03 | Phân tích dùng quyền hiệu lực, gồm role kế thừa và quyền gián tiếp trong phạm vi | User access extract và test |
| AC-SOD-04 | User không được gán tổ hợp quyền cấm nếu chưa có quyết định hợp lệ | Negative access assignment test |
| AC-SOD-05 | Người tạo không tự duyệt/gửi thanh toán cùng giao dịch khi policy cấm | Transaction negative test |
| AC-SOD-06 | Phạm vi pháp nhân/kho được thực thi phía server | Cross-organization API/UI test |
| AC-SOD-07 | Service account và quyền admin được đưa vào phân tích | Technical identity inventory |
| AC-SOD-08 | False positive có lý do và bằng chứng xác minh | Reviewed conflict report |
| AC-SOD-09 | Accepted exception có owner, approver, expiry và compensating control | Exception record |
| AC-SOD-10 | Detective control được chạy, review và đóng cảnh báo đúng hạn | Review log và closure evidence |
| AC-SOD-11 | Quyền tạm/break-glass được thu hồi và hậu kiểm | Emergency access log |
| AC-SOD-12 | Mọi thay đổi role/rule/workflow có version và audit | Change record |
| AC-SOD-13 | Quyền của vendor/consultant được giới hạn và thu hồi sau dự án | Access review |
| AC-SOD-14 | User Mover được tính lại SoD sau cấp/thu hồi quyền | Joiner-Mover-Leaver test |
| AC-SOD-15 | Người có quyền admin không thể tự bỏ qua kiểm soát mà không bị phát hiện | Privileged access test |

### 14.2. Bộ test mẫu

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TC-SOD-01 | User chỉ có quyền tạo hóa đơn | Tạo được hóa đơn, không có quyền duyệt |
| TC-SOD-02 | User chỉ có quyền duyệt hóa đơn | Duyệt được hóa đơn hợp lệ do người khác tạo |
| TC-SOD-03 | Gán đồng thời AP_ENTRY và AP_APPROVER cho một user | Công cụ phát hiện conflict hoặc chặn cấp |
| TC-SOD-04 | Người tạo hóa đơn thử duyệt cùng chứng từ qua UI | Bị từ chối, không đổi trạng thái |
| TC-SOD-05 | Người tạo hóa đơn thử duyệt qua API | Bị từ chối ở server, không side effect |
| TC-SOD-06 | User tạo supplier và duyệt thay đổi bank account | Conflict bị chặn hoặc yêu cầu mitigation đã duyệt |
| TC-SOD-07 | User tạo payment proposal và tự release | Bị từ chối theo SoD |
| TC-SOD-08 | User có quyền qua hai nhóm kế thừa | Effective access analysis phát hiện đủ hai chức năng |
| TC-SOD-09 | User có quyền tạo ở E1, duyệt ở E2 | Kết quả theo rule tổ chức đã duyệt; không giả định cách ly nếu chưa test |
| TC-SOD-10 | Service account gọi API approve ngoài scope | Bị từ chối và ghi log |
| TC-SOD-11 | Admin thay đổi role hoặc workflow | Có change approval, audit và review độc lập |
| TC-SOD-12 | Quyền tạm hết hạn | Không thể tiếp tục dùng quyền; session/token xử lý theo policy |
| TC-SOD-13 | Exception có compensating control | Báo cáo được tạo, reviewer độc lập ký và xử lý ngoại lệ |
| TC-SOD-14 | User chuyển từ AP sang Treasury | Quyền AP cũ được thu hồi và SoD được tính lại |
| TC-SOD-15 | User có quyền break-glass | Cảnh báo, log phiên và hậu kiểm được tạo |
| TC-SOD-16 | User chỉ READ thử export hoặc sửa dữ liệu ngoài phạm vi | Chỉ thao tác được policy cho phép; thao tác vượt quyền bị từ chối |

## 15. Ví dụ xuyên suốt: kiểm soát P2P

**Tình huống giả định:** Công ty An Phú dùng ERP để quản lý nhà cung cấp, đơn mua, nhận hàng, hóa đơn và thanh toán. Các vai trò gồm:

- Supplier Data Clerk.
- Procurement Buyer.
- Procurement Approver.
- Warehouse Receiver.
- AP Clerk.
- AP Approver.
- Treasury Operator.
- Treasury Approver.
- Bank Reconciliation Analyst.
- ERP Security Administrator.

### 15.1. Phân quyền mục tiêu

| Vai trò | Nhiệm vụ | Quyền không nên có mặc định |
|---|---|---|
| Supplier Data Clerk | Tạo/cập nhật hồ sơ supplier theo yêu cầu | Duyệt thay đổi do mình tạo; phát hành thanh toán |
| Procurement Buyer | Tạo yêu cầu/đơn mua | Tự duyệt đơn vượt thẩm quyền |
| Procurement Approver | Duyệt đơn mua theo hạn mức | Tự sửa nội dung và tự duyệt cùng đơn |
| Warehouse Receiver | Xác nhận nhận hàng | Tự duyệt điều chỉnh kiểm kê trọng yếu |
| AP Clerk | Nhập và đối chiếu hóa đơn | Tự duyệt hóa đơn hoặc phát hành payment |
| AP Approver | Duyệt hóa đơn/ngoại lệ | Sửa invoice do mình duyệt mà không có workflow |
| Treasury Operator | Chuẩn bị lệnh thanh toán | Tự duyệt và phát hành cùng lệnh |
| Treasury Approver | Duyệt lệnh thanh toán | Sửa beneficiary rồi tự duyệt |
| Bank Reconciliation Analyst | Đối chiếu sao kê | Tự tạo và tự xác nhận giao dịch không có review |
| ERP Security Administrator | Quản trị role/cấu hình kỹ thuật | Tự cấp quyền xung đột và tự phê duyệt ngoại lệ |

### 15.2. Luồng kiểm soát

~~~mermaid
flowchart LR
    A["Supplier Data Clerk<br/>Tạo/sửa supplier"] --> B["Independent Master Data Approver<br/>Duyệt thay đổi"]
    C["Procurement Buyer<br/>Tạo PO"] --> D["Procurement Approver<br/>Duyệt PO"]
    D --> E["Warehouse Receiver<br/>Xác nhận nhận hàng"]
    E --> F["AP Clerk<br/>Nhập và match invoice"]
    F --> G["AP Approver<br/>Duyệt invoice"]
    G --> H["Treasury Operator<br/>Lập lệnh thanh toán"]
    H --> I["Treasury Approver<br/>Duyệt/phát hành"]
    I --> J["Bank Reconciliation Analyst<br/>Đối chiếu độc lập"]
~~~

Sơ đồ thể hiện nguyên tắc tách nhiệm vụ. ERP thực tế có thể dùng workflow, hạn mức hoặc shared service center; cần kiểm tra quyền và trạng thái thật ở từng bước.

### 15.3. Các tình huống kiểm tra

- Supplier Data Clerk tạo supplier mới: được phép.
- Cùng người thử duyệt supplier hoặc thay đổi bank account do mình tạo: bị chặn hoặc yêu cầu reviewer độc lập.
- Procurement Buyer tạo PO: được phép trong phạm vi.
- Buyer thử duyệt PO do mình tạo: bị chặn theo policy.
- AP Clerk nhập invoice: được phép.
- AP Clerk thử duyệt invoice: bị chặn.
- Treasury Operator tạo payment proposal: được phép.
- Cùng người thử release payment: bị chặn.
- Bank Reconciliation Analyst đối chiếu sao kê: được phép.
- Người tạo payment thử tự xác nhận sao kê: bị chặn hoặc yêu cầu kiểm tra độc lập.
- Security Administrator thay role: cần change control và audit; không tự phê duyệt ngoại lệ của mình.

## 16. Quản lý false positive và cải tiến ma trận

Công cụ SoD có thể tạo nhiều cảnh báo. Nếu rule quá rộng, người dùng sẽ quen bỏ qua cảnh báo; nếu rule quá hẹp, rủi ro bị bỏ sót.

### 16.1. Các nguyên nhân false positive

- Rule không xét phạm vi pháp nhân/chi nhánh.
- Quyền có tên giống nhau nhưng thao tác thực tế khác.
- Một role không còn được dùng nhưng vẫn nằm trong catalogue.
- User có quyền ở hai môi trường tách biệt.
- Một quyền chỉ xem bị phân loại nhầm là quyền ghi.
- Chức năng bị chặn bởi workflow hoặc policy server-side khác.
- Dữ liệu role extract chưa cập nhật sau khi thu hồi.

### 16.2. Cách xác minh

1. Đọc định nghĩa quyền và cấu hình thực tế.
2. Xác định user, role, tổ chức và thời gian hiệu lực.
3. Kiểm tra có thể thực hiện cả hai chức năng trên cùng phạm vi không.
4. Thử bằng tài khoản test trong môi trường phù hợp.
5. Kiểm tra API và đường truy cập gián tiếp.
6. Xác nhận workflow hoặc kiểm soát độc lập có chặn thực sự không.
7. Ghi kết luận, người xác minh và bằng chứng.
8. Nếu sửa rule, tăng version và chạy regression.

Không xóa rule chỉ vì có nhiều cảnh báo. Cần phân biệt rule sai với dữ liệu quyền chưa được làm sạch.

### 16.3. Theo dõi hiệu quả SoD

Các chỉ số có thể theo dõi:
- Số user có potential conflict theo severity.
- Số actual violation trong kỳ.
- Số conflict đã loại bỏ.
- Số accepted exception còn hiệu lực và sắp hết hạn.
- Tỷ lệ exception được review đúng hạn.
- Thời gian trung bình xử lý conflict.
- Số false positive được xác minh.
- Số user/service account chưa có owner.
- Số quyền đặc quyền được sử dụng.
- Số lần người tạo thử tự duyệt bị chặn.

Chỉ số cần có mẫu số và phạm vi rõ. Ví dụ, “100% exception được review” cần xác định tổng exception đến hạn trong kỳ, không chỉ số đã được xử lý.

## 17. Bài tập thực hành: lập ma trận SoD cho P2P

### Đề bài

Công ty Minh Phú triển khai ERP với các chức năng:

- F1: tạo/sửa nhà cung cấp.
- F2: duyệt nhà cung cấp và thay đổi tài khoản ngân hàng.
- F3: tạo đơn mua.
- F4: duyệt đơn mua.
- F5: xác nhận nhận hàng và điều chỉnh số lượng nhận.
- F6: nhập hóa đơn phải trả.
- F7: duyệt hóa đơn phải trả.
- F8: tạo đề nghị/lệnh thanh toán.
- F9: duyệt và phát hành thanh toán.
- F10: đối chiếu sao kê ngân hàng.
- F11: cấp role và thay đổi cấu hình quyền.

Các user mẫu:
- U01: Supplier Data Clerk, có F1.
- U02: Supplier Approver, có F2.
- U03: Buyer, có F3 và F4 do role cũ chưa thu hồi.
- U04: Warehouse Receiver, có F5.
- U05: AP Clerk, có F6 và F7.
- U06: Treasury Operator, có F8.
- U07: Treasury Approver, có F9.
- U08: Bank Reconciliation Analyst, có F10.
- U09: ERP Security Admin, có F11 và quyền tạm cấp role nghiệp vụ.

Chính sách giả định:
1. Người tạo nhà cung cấp không được tự duyệt nhà cung cấp hoặc thay đổi tài khoản ngân hàng do mình tạo.
2. Người tạo PO không được tự duyệt PO đó.
3. Người xác nhận nhận hàng không được tự duyệt điều chỉnh nhận hàng trọng yếu do mình tạo.
4. Người nhập hóa đơn không được tự duyệt hóa đơn đó.
5. Người tạo lệnh thanh toán không được tự duyệt/phát hành cùng lệnh.
6. Người đối chiếu ngân hàng không được tự tạo và tự xác nhận giao dịch liên quan nếu policy yêu cầu độc lập.
7. Admin không được tự cấp cho mình quyền xung đột và tự phê duyệt ngoại lệ.
8. Mọi ngoại lệ phải có owner, approver, thời hạn và kiểm soát bù trừ.

**Yêu cầu:**

1. Xác định user nào có potential conflict.
2. Phân biệt conflict do quyền tích lũy với actual violation cần log giao dịch chứng minh.
3. Đề xuất cách xử lý U03, U05 và U09.
4. Xây ít nhất sáu rule SoD có ID, chức năng, rủi ro và severity.
5. Đề xuất preventive control và detective control cho từng nhóm rủi ro.
6. Viết ít nhất sáu negative test để chứng minh hệ thống chặn hành động xung đột.
7. Xác định khi nào có thể dùng compensating control và ai phê duyệt.

### Tự đối chiếu

- **U01:** F1; chưa có conflict theo dữ liệu đã cho.
- **U02:** F2; chưa có conflict với F1 vì là user khác, nhưng phải kiểm tra họ không có quyền F1 qua role kế thừa.
- **U03:** F3 + F4; potential conflict do quyền cũ chưa thu hồi. Thu hồi F4 hoặc phân công duyệt cho user khác; kiểm tra log xem đã tự duyệt PO nào chưa.
- **U04:** F5; cần tách quyền tạo/điều chỉnh khỏi phê duyệt điều chỉnh trọng yếu. Dữ liệu bài tập chưa nói U04 có quyền duyệt, nên không kết luận actual conflict; phải kiểm tra role hiệu lực.
- **U05:** F6 + F7; potential conflict rõ. Tách role; nếu không thể, kiểm soát bù trừ phải được đánh giá và phê duyệt trước khi dùng.
- **U06/U07:** F8 và F9 ở hai user khác nhau; không thấy conflict trong dữ liệu được cung cấp. Vẫn phải kiểm tra tài khoản dùng chung, quyền kế thừa và khả năng sửa beneficiary.
- **U08:** F10; chưa có conflict nếu không có quyền tạo/sửa giao dịch liên quan.
- **U09:** F11 và quyền tạm cấp role nghiệp vụ; rủi ro đặc quyền. Không cho tự cấp quyền xung đột hoặc tự phê duyệt ngoại lệ; yêu cầu phê duyệt độc lập, log và thời hạn tự thu hồi.

Rule mẫu:
- SOD-P2P-01: F1 + F2 — tạo supplier và duyệt supplier/bank change — Critical/High tùy phạm vi.
- SOD-P2P-02: F3 + F4 — tạo và duyệt PO — High.
- SOD-P2P-03: F5 + quyền duyệt điều chỉnh nhận hàng — High.
- SOD-P2P-04: F6 + F7 — nhập và duyệt AP invoice — High.
- SOD-P2P-05: F8 + F9 — tạo và phát hành payment — Critical/High.
- SOD-P2P-06: F10 + quyền tạo/điều chỉnh giao dịch ngân hàng được đối chiếu — High.
- SOD-IAM-07: F11 + tự cấp/tự duyệt quyền xung đột — Critical.

Test case gợi ý:
- U03 thử duyệt PO do chính mình tạo: bị chặn.
- U05 thử duyệt invoice do mình nhập: bị chặn.
- Supplier Data Clerk thử duyệt thay đổi bank do mình tạo: bị chặn.
- Treasury Operator thử release lệnh thanh toán do mình tạo: bị chặn.
- U09 thử tự cấp role AP_APPROVER và tự phê duyệt ngoại lệ: bị chặn.
- User có quyền kế thừa từ group thử thao tác xung đột: conflict phải được phát hiện.
- User chỉ READ gọi API approve: server từ chối.
- Quyền tạm hết hạn thử sử dụng: bị thu hồi.
- Reviewer độc lập không thực hiện review: cảnh báo quá hạn phải được tạo.

U03 và U05 phải được xử lý trước khi cấp quyền production theo policy. U09 cần kiểm soát đặc quyền nghiêm ngặt. Compensating control chỉ được cân nhắc nếu không thể tách nhiệm vụ, rủi ro còn lại được chấp nhận, reviewer độc lập có năng lực và bằng chứng review được lưu. Ban quản lý có thẩm quyền nghiệp vụ và kiểm soát phê duyệt theo ma trận nội bộ; admin không tự phê duyệt ngoại lệ của chính mình.

## 18. Hồ sơ nghiệm thu SoD

Bộ hồ sơ tối thiểu gồm:

- Process map và inventory chức năng.
- Danh mục role và quyền kỹ thuật.
- Ma trận SoD có rule ID, severity, scope và owner.
- Danh sách user/service account cùng quyền hiệu lực.
- Conflict report trước và sau xử lý.
- Danh sách false positive đã xác minh.
- Exception register, mitigation và ngày hết hạn.
- Bằng chứng cấp/thu hồi role và phê duyệt.
- Kết quả positive/negative test.
- Bằng chứng kiểm tra API, batch, role kế thừa và admin.
- Detective control report và review closure.
- Biên bản sign-off của process owner, data owner, Security/IT và quản lý có thẩm quyền.
- Lịch access review và hướng dẫn vận hành sau go-live.

Hồ sơ phải có phiên bản, thời điểm, môi trường và người thực hiện. Không lưu secret hoặc dữ liệu cá nhân không cần thiết trong báo cáo SoD. Khi chia sẻ báo cáo conflict, chỉ đưa thông tin đủ để người phê duyệt hiểu rủi ro và ra quyết định.

## 19. Checklist nghiệm thu phân tách nhiệm vụ

1. **Process map:** các bước tạo, sửa, duyệt, ghi sổ, thanh toán và đối chiếu đã được xác định?
2. **Function inventory:** mỗi chức năng có định nghĩa và owner?
3. **Permission mapping:** quyền kỹ thuật ánh xạ đúng chức năng nghiệp vụ?
4. **SoD matrix:** các cặp và tổ hợp nhiều quyền có rule ID, scope và severity?
5. **Effective access:** đã tính role trực tiếp, kế thừa, nhóm, API, service account và admin?
6. **Organization scope:** đã kiểm tra pháp nhân, chi nhánh, kho và đường truy cập chéo?
7. **Preventive control:** tổ hợp cấm và người tạo tự duyệt có bị chặn ở server?
8. **Detective control:** báo cáo/log có owner, tần suất, SLA và bằng chứng xử lý?
9. **Compensating control:** ngoại lệ có mitigation độc lập, được duyệt và có hạn?
10. **JML:** quyền cũ được thu hồi khi Mover/Leaver và SoD được tính lại?
11. **Emergency access:** break-glass có thời hạn, cảnh báo và hậu kiểm?
12. **Service accounts:** có owner, scope tối thiểu và kiểm tra bypass workflow?
13. **False positives:** có bằng chứng xác minh, không xóa rule tùy tiện?
14. **Negative tests:** UI/API/batch và quyền kế thừa đều được thử?
15. **Transaction tests:** log chứng minh người tạo không tự duyệt cùng chứng từ?
16. **Privileged access:** admin không tự cấp và tự duyệt quyền xung đột?
17. **Exceptions:** mọi ngoại lệ có owner, approver, expiry, review và closure?
18. **Sign-off:** process owner, data owner, Security/IT và người có thẩm quyền đã ký?
19. **Operations:** có lịch access review, cảnh báo, escalation và người vận hành sau go-live?

## Ghi nhớ

SoD kiểm soát cách các quyền kết hợp thành một chuỗi hành động rủi ro. Phải phân tích quyền hiệu lực của từng user, gồm role trực tiếp, kế thừa, phạm vi tổ chức, API, batch và tài khoản quản trị; chỉ nhìn tên chức danh hoặc role đơn lẻ là chưa đủ. Tách các bước tạo, sửa, duyệt, ghi sổ, thanh toán và đối chiếu theo rủi ro. Kết hợp kiểm soát phòng ngừa với kiểm soát phát hiện; khi không thể tách hoàn toàn, chỉ chấp nhận ngoại lệ có owner, approver, thời hạn, kiểm soát bù trừ độc lập và bằng chứng. Kiểm thử cả UI lẫn API, cả quyền cấp trực tiếp lẫn kế thừa, và xác nhận hành động bị chặn không tạo side effect. Chỉ nghiệm thu khi ma trận SoD, quyền thực tế, ngoại lệ, log và trách nhiệm vận hành đều được xác minh.
