# Quyền tạo, sửa, phê duyệt, hạch toán và thanh toán

## 1. Mục tiêu: kiểm soát toàn bộ vòng đời giao dịch ERP

Trong ERP, một giao dịch có thể bắt đầu từ yêu cầu mua hàng, được tạo thành đơn đặt hàng, nhận hàng, ghi nhận hóa đơn, hạch toán và cuối cùng thanh toán. Nếu một người có thể tự tạo nhà cung cấp, thay đổi tài khoản ngân hàng, lập hóa đơn, phê duyệt, ghi sổ và phát hành thanh toán, một sai sót hoặc hành vi gian lận có thể đi qua toàn bộ quy trình mà không có kiểm tra độc lập.

Phân quyền ERP cần kiểm soát từng hành động trên từng loại đối tượng, trong đúng phạm vi pháp nhân, đơn vị, tài khoản và trạng thái. Quyền tạo không tự động bao gồm quyền phê duyệt; quyền xem không đồng nghĩa quyền sửa; quyền chuẩn bị payment file không đồng nghĩa quyền duyệt hoặc phát hành lệnh; quyền nhập chứng từ không mặc nhiên cho phép post vào sổ cái.

Bài học thuộc module **ERP_IMPLEMENTATION**, tập trung vào thiết kế và triển khai quyền tạo, sửa, phê duyệt, hạch toán và thanh toán trong các quy trình liên phòng ban.

Sau bài học, người học có thể:

1. Phân biệt xác thực danh tính và phân quyền hành động.
2. Thiết kế quyền theo vai trò, hành động, loại đối tượng, phạm vi dữ liệu và trạng thái giao dịch.
3. Phân tách người tạo, người sửa, người phê duyệt, người hạch toán và người thanh toán.
4. Nhận diện xung đột phân tách nhiệm vụ (Segregation of Duties – SoD) và thiết kế kiểm soát bù trừ.
5. Thiết lập quy trình phê duyệt theo hạn mức, pháp nhân, loại giao dịch và rủi ro.
6. Kiểm soát thay đổi master data, kỳ kế toán, quyền quản trị và quyền khẩn cấp.
7. Quản lý vòng đời cấp, thay đổi, rà soát và thu hồi quyền người dùng.
8. Kiểm thử quyền tích cực, quyền bị từ chối và khả năng truy vết audit.

**Đầu ra cần có** là ma trận role-permission, ma trận SoD, phạm vi truy cập, workflow phê duyệt, quy trình cấp/thu hồi quyền, kiểm soát privileged access, test cases và biên bản owner xác nhận.

> Tên vai trò, hạn mức, số tiền và quy trình trong bài là ví dụ học tập. Doanh nghiệp phải xác định theo cơ cấu tổ chức, ma trận ủy quyền (Delegation of Authority – DoA), chính sách tài chính, rủi ro và khả năng thực tế của ERP được triển khai.

## 2. Phân biệt xác thực và phân quyền

### 2.1. Xác thực danh tính (authentication)

Xác thực trả lời câu hỏi: **ai đang truy cập?** Ví dụ:

- Tài khoản người dùng cá nhân.
- Mật khẩu và xác thực đa yếu tố (MFA).
- Single Sign-On (SSO) qua nhà cung cấp danh tính.
- Chứng thư, khóa hoặc service identity cho hệ thống tích hợp.
- Session, thiết bị và trạng thái tài khoản.

Không dùng chung một tài khoản cho nhiều nhân viên vì sẽ không xác định được ai đã tạo, sửa hoặc phê duyệt giao dịch. Tài khoản dịch vụ cũng phải có owner, mục đích, quyền tối thiểu và cơ chế luân chuyển secret.

### 2.2. Phân quyền (authorization)

Phân quyền trả lời câu hỏi: **người đã xác thực được phép làm gì, với dữ liệu nào và trong điều kiện nào?** Ví dụ:

- Xem hóa đơn của pháp nhân VN01.
- Tạo yêu cầu mua hàng cho cost center được giao.
- Sửa hóa đơn khi còn ở trạng thái Draft.
- Phê duyệt PO trong hạn mức được ủy quyền.
- Post journal vào kỳ đang mở.
- Phát hành lệnh thanh toán đã được duyệt.

Một người đăng nhập thành công vẫn có thể bị từ chối một hành động vì thiếu role, sai phạm vi dữ liệu, vượt hạn mức hoặc giao dịch đang ở trạng thái không cho phép.

### 2.3. Quyền phải được kiểm tra ở mọi kênh

ERP có thể được truy cập qua giao diện web, mobile, API, import file, batch job, integration user hoặc công cụ quản trị. Cùng một quy tắc phân quyền phải áp dụng cho tất cả kênh có thể thay đổi dữ liệu. Ẩn nút trên giao diện không đủ nếu API vẫn cho phép gọi trực tiếp.

### 2.4. Tài khoản cá nhân và tài khoản dịch vụ

- Người dùng cá nhân phải gắn với một danh tính duy nhất.
- Tài khoản dịch vụ chỉ dùng cho một mục đích tích hợp hoặc tác vụ được phê duyệt.
- Không dùng service account để thay người phê duyệt.
- Không chia sẻ tài khoản quản trị hoặc tài khoản thanh toán.
- Log cần phân biệt actor thực, service identity, người khởi tạo và người phê duyệt.

## 3. Mô hình quyền: vai trò, hành động, đối tượng và phạm vi

### 3.1. Role-Based Access Control (RBAC)

RBAC cấp quyền thông qua vai trò công việc. Ví dụ:

- AP Clerk: nhập và sửa hóa đơn phải trả trong phạm vi được giao.
- AP Supervisor: rà soát và phê duyệt một số nghiệp vụ AP.
- GL Accountant: tạo journal và post theo kỳ/pháp nhân được giao.
- Treasury Operator: chuẩn bị lệnh thanh toán và import sao kê.
- Treasury Approver: phê duyệt lô thanh toán.
- Master Data Steward: đề xuất sửa hồ sơ nhà cung cấp.

Một người có thể có nhiều role nếu công việc yêu cầu, nhưng việc kết hợp role phải qua kiểm tra SoD. Không cấp role chỉ vì người dùng “cần truy cập hệ thống”; cần xác định nhiệm vụ và quyền cụ thể.

### 3.2. Attribute-Based Access Control (ABAC)

ABAC quyết định quyền dựa trên thuộc tính của người dùng, dữ liệu và ngữ cảnh:

- Thuộc tính người dùng: pháp nhân, phòng ban, chức danh, địa điểm, cấp phê duyệt.
- Thuộc tính đối tượng: legal entity, cost center, plant, account, owner, giá trị, trạng thái.
- Thuộc tính môi trường: thời gian, thiết bị, mạng, session, mức độ rủi ro.
- Thuộc tính giao dịch: loại chứng từ, số tiền, currency, vendor status, payment hold.

Ví dụ: AP Supervisor chỉ phê duyệt invoice của VN01, thuộc nhóm tài khoản được giao, có giá trị dưới hạn mức cá nhân và không phải invoice do chính người đó tạo.

### 3.3. Kết hợp RBAC và ABAC

RBAC xác định nhóm hành động người dùng có thể thực hiện; ABAC giới hạn hành động theo phạm vi và điều kiện. Đây là cách hữu ích khi cùng một chức danh làm việc ở nhiều pháp nhân hoặc đơn vị.

### 3.4. Mô hình quyền tổng quát

Một quyết định truy cập có thể được mô tả:

**Principal + Role + Action + Object + Scope + Context + State → Allow/Deny**

Ví dụ:

~~~text
AP_SUPERVISOR + APPROVE + AP_INVOICE + VN01 + amount <= limit + status=PENDING + maker!=approver -> ALLOW
~~~

Nếu một điều kiện bắt buộc không đạt, hệ thống từ chối và ghi lý do đủ để điều tra. Mặc định nên là **deny by default**: không có quyền rõ ràng thì không cho thực hiện.

## 4. Phân quyền theo hành động và trạng thái chứng từ

### 4.1. Các hành động cần phân biệt

| Hành động | Ý nghĩa | Ví dụ |
|---|---|---|
| View/Read | Xem dữ liệu | Xem invoice, PO, vendor |
| Create | Tạo bản ghi mới | Tạo PR hoặc invoice draft |
| Edit/Update | Sửa bản ghi | Sửa ngày, dòng hàng, thông tin chưa post |
| Submit | Gửi vào workflow | Gửi PR để duyệt |
| Approve | Chấp thuận nghiệp vụ | Duyệt PO hoặc invoice |
| Reject/Return | Từ chối hoặc trả sửa | Trả invoice thiếu chứng từ |
| Post | Ghi nhận vào sổ/tồn chính thức | Post invoice, journal, GR |
| Release | Gỡ hold hoặc cho phép bước tiếp theo | Release payment block |
| Pay/Execute | Phát hành lệnh hoặc thực hiện thanh toán | Gửi payment batch |
| Reverse/Cancel | Đảo hoặc hủy theo quy trình | Reverse journal đã post |
| Export | Tải dữ liệu ra ngoài | Xuất vendor bank details |
| Administer | Cấu hình hoặc quản trị quyền | Gán role, sửa workflow |

Không gộp tất cả vào quyền “edit”. Một số hành động tạo ra tác động tài chính hoặc pháp lý lớn hơn nhiều so với việc sửa bản nháp.

### 4.2. Quyền phụ thuộc trạng thái

Một chứng từ thường đi qua:

~~~text
Draft -> Submitted -> Pending Approval -> Approved -> Posted/Released -> Settled/Closed
~~~

Có thể có trạng thái Rejected, Returned, On Hold, Reversed hoặc Cancelled. Quyền phải phù hợp trạng thái:

- Draft: người tạo hoặc nhóm được giao có thể sửa.
- Submitted/Pending Approval: nội dung thường bị khóa; người duyệt có thể approve/reject/return.
- Approved: chỉ sửa theo cơ chế change/amendment; thay đổi trọng yếu có thể yêu cầu duyệt lại.
- Posted: không sửa trực tiếp số liệu đã ghi sổ; dùng reversal/adjustment theo policy.
- Paid/Settled: không xóa hoặc thay đổi lịch sử thanh toán; điều chỉnh qua giao dịch hoàn/đảo.

### 4.3. Phân biệt sửa trước và sau khi duyệt

Nếu số tiền, đối tác, tài khoản, ngày, pháp nhân hoặc điều khoản thay đổi sau khi duyệt, workflow phải đánh giá lại phê duyệt. Không giữ trạng thái Approved cho nội dung đã thay đổi so với bản được duyệt.

### 4.4. Không dùng quyền xóa để thay cho hủy nghiệp vụ

Sau khi chứng từ đã được submit, approve, post hoặc thanh toán, xóa vật lý có thể làm mất audit trail và quan hệ kế toán. Dùng trạng thái cancel/reverse/void có lý do, người duyệt và liên kết tới chứng từ gốc theo khả năng ERP.

## 5. Quyền tạo, sửa, phê duyệt, hạch toán và thanh toán

### 5.1. Quyền tạo

Người tạo có thể nhập dữ liệu ban đầu nhưng phải bị giới hạn theo:

- Loại chứng từ và domain được giao.
- Pháp nhân, BU, cost center, plant hoặc project.
- Trường dữ liệu có thể nhập và danh mục được phép chọn.
- Hạn mức tạo nếu quy trình có quy định.
- Trạng thái master data và chứng từ tham chiếu.

Tạo bản nháp không đồng nghĩa có quyền cam kết chi tiêu hoặc ghi nhận kế toán.

### 5.2. Quyền sửa

Quyền sửa phải phân biệt:

- Sửa bản nháp do chính người dùng tạo.
- Sửa bản nháp của người khác trong nhóm.
- Sửa dữ liệu master.
- Sửa sau khi đã submit hoặc approve.
- Sửa chứng từ đã post.

Với trường nhạy cảm như vendor bank account, beneficiary, tax ID, legal entity hoặc tài khoản GL, nên có workflow thay đổi riêng và kiểm tra độc lập.

### 5.3. Quyền phê duyệt

Phê duyệt là quyết định chịu trách nhiệm về nghiệp vụ. Người duyệt phải:

- Có ủy quyền đúng loại giao dịch và hạn mức.
- Có phạm vi pháp nhân/đơn vị phù hợp.
- Không phải người tạo hoặc người sửa trọng yếu của chính giao dịch nếu có xung đột SoD.
- Xem được bằng chứng và nội dung đã submit.
- Có thể từ chối/trả sửa kèm lý do.
- Không thể thay đổi dữ liệu rồi phê duyệt chính thay đổi đó nếu policy yêu cầu người khác kiểm tra.

### 5.4. Quyền hạch toán (post)

Post là hành động ghi nhận vào sổ cái, subledger, tồn kho hoặc sổ tài sản. Cần kiểm soát:

- Tài khoản, pháp nhân, kỳ kế toán và loại chứng từ.
- Trạng thái workflow và điều kiện dữ liệu.
- Quyền post riêng với quyền tạo/sửa.
- Khả năng kiểm tra trước khi post và log người post.
- Quy trình reverse/adjustment nếu sai.

Người tạo journal không mặc nhiên được post journal. Nếu ERP hỗ trợ auto-post, phải kiểm soát rule, nguồn, ngưỡng, ngoại lệ và log của service account.

### 5.5. Quyền thanh toán

Thanh toán cần tách:

- Tạo payment proposal.
- Chọn invoice và lập payment instruction.
- Duyệt lô thanh toán.
- Phát hành/gửi lệnh tới ngân hàng.
- Import và đối chiếu sao kê.
- Xử lý payment return/reversal.

Một người không nên tự thay đổi thông tin người thụ hưởng, lập lệnh, duyệt lệnh và xác nhận thanh toán. Phê duyệt nội bộ, gửi lệnh và đối chiếu sao kê là các kiểm soát khác nhau.

## 6. Segregation of Duties (SoD) – phân tách nhiệm vụ

### 6.1. Mục tiêu SoD

SoD ngăn một cá nhân kiểm soát toàn bộ các bước có thể tạo ra, che giấu hoặc hợp thức hóa sai phạm. Phân tách có hiệu quả khi các vai trò độc lập thực hiện các bước then chốt và có bằng chứng.

### 6.2. Các cặp quyền xung đột thường gặp

| Quyền A | Quyền B | Rủi ro |
|---|---|---|
| Tạo/sửa vendor | Duyệt vendor hoặc thay đổi bank details | Tạo nhà cung cấp giả hoặc đổi tài khoản để chuyển tiền |
| Tạo PO | Phê duyệt PO | Tự cam kết chi tiêu |
| Nhập invoice | Phê duyệt invoice | Tạo và tự xác nhận khoản phải trả |
| Tạo journal | Post journal | Tự ghi nhận bút toán không được kiểm tra |
| Lập payment batch | Duyệt/phát hành payment batch | Tự thanh toán cho đối tượng sai |
| Sửa beneficiary | Release payment hold | Vừa thay đổi vừa tự mở khóa thanh toán |
| Nhập bank statement | Post bank reconciliation adjustment | Tự tạo bằng chứng và tự xử lý chênh lệch |
| Tạo user/role | Tự cấp quyền quản trị cho mình | Tự nâng quyền và che dấu hoạt động |

### 6.3. SoD phải xét cả chuỗi, không chỉ từng role

Một nhân viên có thể không có quyền “Approve Vendor” nhưng lại sở hữu một role khác cho phép thay bank account và role thứ ba cho phép release payment. Vì vậy, kiểm tra SoD phải tính trên tổng quyền thực tế của một danh tính, bao gồm role kế thừa, quyền trực tiếp, quyền qua nhóm, API/service identity và quyền tạm thời.

### 6.4. Ma trận SoD theo quy trình mua–trả

| Bước | Vai trò đề xuất | Người khác cần kiểm tra |
|---|---|---|
| Đề nghị mua | Requester | Budget owner |
| Tạo/sửa vendor | Master Data Steward | Vendor approver/independent verifier |
| Tạo PO | Buyer | Purchasing approver |
| Nhận hàng | Warehouse Receiver | Inventory/Procurement reviewer |
| Nhập invoice | AP Clerk | AP Supervisor |
| Phê duyệt invoice | AP Approver | Người tạo không tự duyệt |
| Post invoice | AP Poster/auto-post có kiểm soát | Finance control |
| Lập payment batch | Treasury Operator | Treasury Approver |
| Gửi lệnh thanh toán | Authorized payment releaser | Phê duyệt độc lập và bank control |
| Đối chiếu sao kê | Bank Reconciliation Clerk | Finance reviewer |

Một người có thể đảm nhiệm nhiều vai trò nếu tổ chức nhỏ, nhưng phải đánh giá rủi ro và có kiểm soát bù trừ được phê duyệt, ví dụ review độc lập hằng ngày hoặc kiểm tra giao dịch theo ngưỡng.

## 7. Ma trận quyền tham chiếu theo đối tượng ERP

### 7.1. Ma trận quyền không chỉ có tên role

Một ma trận hữu ích cần ghi:

- Role và nhiệm vụ nghiệp vụ.
- Đối tượng ERP (vendor, PO, invoice, journal, payment batch…).
- Hành động (view, create, edit, submit, approve, post, release, pay, reverse).
- Phạm vi dữ liệu (pháp nhân, BU, site, cost center, account, project).
- Điều kiện trạng thái/hạn mức.
- Xung đột SoD và kiểm soát bù trừ.
- Owner và người phê duyệt cấp quyền.

### 7.2. Ví dụ ma trận quyền mua–trả

| Vai trò | Vendor master | PO | AP invoice | Journal | Payment |
|---|---|---|---|---|---|
| Requester | View hạn chế | Create PR | Không | Không | Không |
| Buyer | View | Create/Edit PO draft | View | Không | Không |
| Purchasing Approver | View | Approve theo DoA | Không | Không | Không |
| Master Data Steward | Create/Edit draft | Không | View hạn chế | Không | Không |
| Vendor Approver | Approve vendor change | Không | Không | Không | Không |
| AP Clerk | View vendor | View PO/GR | Create/Edit draft, Submit | Không | Không |
| AP Approver | View | View | Approve/Return | Không | Không |
| AP Poster | View | View | Post theo policy | Không | Không |
| GL Accountant | View | Không | View | Create/Edit draft | Không |
| GL Approver/Poster | View | Không | Không | Approve/Post theo thiết kế | Không |
| Treasury Operator | View beneficiary | Không | View AP due items | Không | Create payment proposal, Submit |
| Treasury Approver | View beneficiary | Không | View AP items | Không | Approve payment batch |
| Payment Releaser | View hạn chế | Không | View payment reference | Không | Release/Send approved batch |
| Bank Reconciliation Clerk | View bank details hạn chế | Không | View | Create reconciliation proposal | Import/Match statement |
| Finance Reviewer | View | View | View | Review | Review reconciliation |

Đây là ma trận tham chiếu, không phải cấu hình bắt buộc. Một số ERP có thể gộp post vào approve hoặc auto-post sau workflow; khi đó cần mô tả rõ hành động thực tế và kiểm soát thay thế.

### 7.3. Ma trận không cấp quyền mặc định

| Tình huống | Mặc định |
|---|---|
| Người tạo tự duyệt chứng từ do mình tạo | Deny |
| Người thay đổi bank details tự release payment hold | Deny |
| Người lập payment tự duyệt lô | Deny |
| Người nhập invoice tự post invoice nếu policy yêu cầu tách | Deny |
| Người dùng post vào kỳ đã khóa | Deny |
| Người dùng xem pháp nhân ngoài phạm vi | Deny |
| Người dùng xóa lịch sử đã post/settled | Deny |
| Service account tự approve nghiệp vụ | Deny |

Nếu doanh nghiệp cho phép ngoại lệ, phải có căn cứ, phạm vi, thời hạn, phê duyệt và kiểm soát bù trừ.

## 8. Phạm vi dữ liệu: quyền hành động phải giới hạn đúng nơi

### 8.1. Phạm vi tổ chức

ERP thường có nhiều chiều tổ chức:

- Legal entity/company code.
- Business unit/department.
- Plant/site/warehouse.
- Purchasing organization/sales organization.
- Cost center/profit center.
- Project/WBS.
- Ledger/book hoặc chart of accounts.
- Bank account/payment company.

Quyền “Approve Invoice” không nên mặc nhiên cho phép phê duyệt invoice của mọi pháp nhân. Role cần gắn scope cụ thể hoặc rule xác định scope từ thuộc tính giao dịch.

### 8.2. Row-level và field-level security

- **Row-level:** giới hạn bản ghi nào người dùng được xem hoặc thao tác.
- **Field-level:** giới hạn trường nào có thể xem/sửa, ví dụ tài khoản ngân hàng, số định danh cá nhân hoặc giá mua.
- **Action-level:** giới hạn thao tác, ví dụ chỉ view nhưng không edit/export.

Ẩn một trường trên giao diện không đủ nếu API, report hoặc export vẫn trả trường đó. Phải kiểm thử qua mọi kênh.

### 8.3. Phạm vi xem và phạm vi phê duyệt có thể khác nhau

Một Finance Controller có thể xem dữ liệu tổng hợp nhiều pháp nhân nhưng chỉ được phê duyệt giao dịch ở một số công ty. Người kiểm toán có thể xem read-only toàn phạm vi được giao nhưng không được post, edit hoặc release. Không suy ra quyền ghi từ quyền đọc.

### 8.4. Phạm vi theo số tiền và rủi ro

Workflow có thể dùng:

- Hạn mức theo cá nhân hoặc role.
- Ngưỡng theo loại chứng từ và currency.
- Quy tắc nhiều cấp khi vượt hạn mức.
- Ngưỡng theo pháp nhân hoặc ngân sách.
- Điều kiện bổ sung cho giao dịch với bên liên quan, vendor mới, tài khoản vừa thay đổi hoặc giao dịch khẩn cấp.

Khi tổng hợp nhiều dòng, cần xác định hạn mức tính theo dòng, chứng từ, batch hay tổng nghĩa vụ. Không để người dùng chia một khoản lớn thành nhiều giao dịch nhỏ để né cấp phê duyệt.

## 9. Thiết kế workflow phê duyệt

### 9.1. Xác định ai phê duyệt điều gì

Workflow cần bắt đầu từ DoA và quy trình nghiệp vụ, không phải từ danh sách user có sẵn. Với mỗi loại giao dịch, xác định:

- Người khởi tạo và người chịu trách nhiệm ngân sách.
- Cấp duyệt theo giá trị, loại chi và pháp nhân.
- Vai trò chuyên môn cần tham vấn (Finance, Legal, Procurement, IT).
- Điều kiện bắt buộc trước khi duyệt.
- Người thay thế khi vắng mặt.
- Cách xử lý từ chối, trả sửa, quá hạn và escalation.

### 9.2. Ví dụ approval matrix

| Loại giao dịch | Điều kiện | Luồng phê duyệt minh họa |
|---|---|---|
| PR/PO | Trong ngân sách, dưới ngưỡng A | Budget owner |
| PR/PO | Trên ngưỡng A hoặc ngoài ngân sách | Budget owner + Purchasing Manager |
| Vendor bank change | Mọi thay đổi tài khoản | Independent verifier + Vendor approver |
| AP invoice | Khớp PO/GR và trong tolerance | AP approver theo DoA |
| AP invoice | Có mismatch hoặc non-PO | Business owner + AP/Finance approver |
| Journal | Bút toán thủ công vượt ngưỡng | Preparer + independent reviewer/approver |
| Payment batch | Theo hạn mức lô | Treasury approver, sau đó authorized releaser |
| Write-off/refund | Theo loại và giá trị | Business owner + Finance approver |

Ngưỡng A chỉ là ký hiệu. Tổ chức phải điền hạn mức và ma trận người duyệt chính thức.

### 9.3. Approval không thay thế validation

Trước khi gửi phê duyệt, ERP nên kiểm tra:

- Đối tác và master data đang hợp lệ.
- Số tiền, currency và thuế hợp lệ.
- Tài khoản GL và kỳ kế toán hợp lệ.
- PO/GR/invoice/contract reference có tồn tại.
- Ngân sách và hạn mức tín dụng/chi tiêu.
- Không có duplicate invoice hoặc payment.
- Người tạo không trùng người duyệt khi bị cấm.
- Các trường bắt buộc và tài liệu đính kèm đầy đủ.

### 9.4. Nội dung được duyệt phải bất biến trong bước duyệt

Khi người duyệt mở chứng từ, họ phải thấy đúng phiên bản sẽ được submit/post. Nếu nội dung thay đổi sau khi phê duyệt:

1. Tăng version hoặc tạo amendment.
2. Hủy hiệu lực phê duyệt cũ khi thay đổi trọng yếu.
3. Chạy lại validation.
4. Gửi lại đúng cấp phê duyệt.
5. Lưu before/after, người sửa và lý do.

### 9.5. Delegation và người duyệt thay thế

Ủy quyền cần có người ủy quyền, người nhận, phạm vi, hạn mức, loại giao dịch, thời gian bắt đầu/kết thúc và audit trail. Không cho người nhận ủy quyền mở rộng thêm quyền hoặc ủy quyền tiếp nếu policy không cho phép. Không để delegation kéo dài vô thời hạn hoặc vượt quyền của người ủy quyền.

## 10. Kiểm soát riêng cho hạch toán và kỳ kế toán

### 10.1. Quyền tạo journal và quyền post

Tách rõ:

- Tạo journal draft.
- Sửa dòng/account/dimension.
- Submit journal để review.
- Approve journal.
- Post journal.
- Reverse journal.
- Mở/đóng kỳ kế toán.

Người có quyền mở kỳ hoặc thay đổi posting period không nên mặc nhiên có quyền tự post mọi journal trong kỳ đó.

### 10.2. Kỳ kế toán và ngày hạch toán

Kiểm tra quyền post phải xét:

- Legal entity và ledger.
- Posting date và fiscal period.
- Kỳ đang mở/đóng.
- Loại journal và tài khoản bị hạn chế.
- Quyền post backdate hoặc post vào kỳ điều chỉnh.

Không dùng quyền admin rộng để vượt khóa kỳ mà không có phê duyệt và audit. Mở kỳ tạm thời phải có lý do, người duyệt, thời gian và kế hoạch đóng lại.

### 10.3. Reversal và điều chỉnh

Chứng từ đã post cần được xử lý bằng reversal/adjustment theo chính sách, không sửa/xóa trực tiếp. Quyền reverse cần kiểm soát lý do, liên kết chứng từ gốc, ngày hiệu lực, người duyệt và tác động báo cáo.

### 10.4. Auto-post và batch posting

Nếu hệ thống tự post:

- Rule và nguồn dữ liệu phải được owner phê duyệt.
- Chỉ nhận dữ liệu từ service identity được cấp quyền tối thiểu.
- Có validation, threshold và exception handling.
- Có log record-level và batch-level.
- Có báo cáo số lượng, giá trị, lỗi và retry.
- Có khả năng dừng job và xử lý giao dịch lỗi một phần.

Không để batch job dùng tài khoản admin tổng quát hoặc ghi nhận mà không có trace đến nguồn.

## 11. Kiểm soát riêng cho thanh toán và thông tin người thụ hưởng

### 11.1. Chuỗi quyền thanh toán

| Bước | Quyền | Kiểm soát chính |
|---|---|---|
| Chọn hóa đơn | Payment proposal | Invoice hợp lệ, không bị hold, đến hạn theo policy |
| Lập payment instruction | Create payment | Đúng vendor, currency, amount, bank details |
| Duyệt payment batch | Approve | Tổng lô, beneficiary, invoice, ngân sách và hạn mức |
| Phát hành lệnh | Release/Send | Người phát hành được ủy quyền, batch đã duyệt |
| Import sao kê | Import statement | Nguồn file và tài khoản được xác thực |
| Match/clear | Reconcile | Reference, amount, currency và beneficiary khớp |
| Xử lý trả lại | Return/Reverse | Mở lại nghĩa vụ và lưu bank evidence |

### 11.2. Thay đổi tài khoản ngân hàng nhà cung cấp

Đây là thay đổi có rủi ro cao vì có thể chuyển hướng tiền:

1. Người yêu cầu gửi thay đổi cùng lý do và tài liệu.
2. Master Data Steward kiểm tra tính đầy đủ, không tự phê duyệt.
3. Người xác minh độc lập gọi đầu mối đã đăng ký trước đó hoặc dùng kênh xác minh tin cậy.
4. Vendor approver phê duyệt theo policy.
5. Hệ thống ghi before/after, người xác minh, người duyệt và thời điểm.
6. Áp dụng payment hold trong thời gian xác minh nếu policy yêu cầu.
7. Thông báo qua kênh đã biết và theo dõi lệnh thanh toán đầu tiên theo kiểm soát tăng cường nếu cần.

Không dùng số điện thoại/email mới chỉ được cung cấp trong yêu cầu thay đổi làm kênh duy nhất để xác minh chính yêu cầu đó.

### 11.3. Kiểm soát lô thanh toán

- Người lập không được tự duyệt lô.
- Thay đổi nội dung sau duyệt phải làm mất hiệu lực approval cũ hoặc tạo phiên bản mới.
- Lệnh gửi ngân hàng phải có ID ổn định và liên kết invoice.
- Retry phải phân biệt lệnh bị từ chối với lệnh mất phản hồi.
- Không gửi lại lệnh Unknown khi chưa tra cứu kết quả.
- Sao kê và thông báo lặp phải có idempotency để không ghi nợ/clearing hai lần.
- Tài khoản người thụ hưởng và tài khoản nguồn phải thuộc phạm vi được phép.

### 11.4. Quyền hoàn tiền và write-off

Refund, write-off, release retention hoặc xóa nợ có thể có tác động tương tự thanh toán. Cần phân quyền theo loại, hạn mức, đối tác và lý do; người yêu cầu không tự duyệt và người tạo chứng từ gốc không mặc nhiên được tự quyết định write-off.

## 12. Quyền đối với master data và dữ liệu nhạy cảm

### 12.1. Master data là điểm kiểm soát đầu nguồn

Thay đổi customer, vendor, item, bank details, tax code, chart of accounts hoặc tổ chức có thể ảnh hưởng nhiều giao dịch về sau. Cần tách:

- Đề xuất tạo/sửa.
- Kiểm tra trùng và tính hợp lệ.
- Xác minh tài liệu hoặc thông tin độc lập.
- Phê duyệt.
- Activate hoặc mở trạng thái sử dụng.
- Theo dõi giao dịch phát sinh sau thay đổi.

Không cho người dùng giao dịch tự tạo master data tùy ý để vượt qua validation hoặc payment hold.

### 12.2. Quyền theo trường

Một role có thể được xem tên và mã vendor nhưng không được xem đầy đủ bank account. Một steward có thể sửa địa chỉ nhưng không được sửa tax ID hoặc bank details nếu không có quyền và workflow riêng. Cần phân loại trường theo độ nhạy cảm và mục đích.

### 12.3. Quyền export

Export dữ liệu có thể tạo bản sao nằm ngoài kiểm soát ERP. Cần:

- Giới hạn role được export.
- Giới hạn phạm vi, số lượng và trường dữ liệu.
- Yêu cầu mục đích hoặc ticket với export nhạy cảm.
- Mask thông tin khi không cần định danh.
- Ghi log người xuất, thời gian, filter và file.
- Có quy tắc lưu trữ/xóa bản export.

### 12.4. Quyền xem cũng cần kiểm soát

Không phải mọi rủi ro đều đến từ sửa dữ liệu. Dữ liệu lương, tài khoản ngân hàng, thông tin khách hàng, giá mua, công thức sản xuất và hồ sơ nhân sự có thể bị lộ qua báo cáo, tìm kiếm, dashboard hoặc attachment. Kiểm thử read/export phải ngang mức quan trọng với create/edit.

## 13. Privileged access và quyền khẩn cấp

### 13.1. Tài khoản quản trị

Quyền admin có thể thay cấu hình, user, role, workflow, interface, posting period và dữ liệu nhạy cảm. Nên:

- Tách tài khoản thường và tài khoản quản trị.
- Cấp theo người, mục đích và thời hạn.
- Dùng MFA và quản lý secret.
- Hạn chế đăng nhập trực tiếp vào production.
- Ghi session/audit log phù hợp.
- Rà soát định kỳ và thu hồi quyền không còn cần.

### 13.2. Break-glass/emergency access

Quyền khẩn cấp chỉ dùng khi sự cố nghiêm trọng cần hành động ngay và quy trình thông thường không đáp ứng được. Quy trình tối thiểu:

1. Ghi sự cố, lý do và phạm vi hành động cần thiết.
2. Xin phê duyệt theo quy trình khẩn cấp; nếu tình huống cho phép, có người phê duyệt độc lập trước khi cấp.
3. Cấp quyền tạm thời đúng phạm vi, thời hạn ngắn và danh tính cá nhân.
4. Ghi toàn bộ thao tác và dữ liệu bị ảnh hưởng.
5. Thu hồi quyền ngay khi kết thúc.
6. Rà soát độc lập sau sự cố và phê duyệt mọi điều chỉnh phát sinh.

Nếu phải cấp trước khi có phê duyệt do gián đoạn nghiêm trọng, phải có kiểm soát hậu kiểm, thời hạn bắt buộc và người chịu trách nhiệm. Không biến emergency access thành tài khoản dùng hằng ngày.

### 13.3. Quyền kỹ thuật và production data

Developer/support không nên có quyền sửa trực tiếp dữ liệu production ngoài quy trình được phê duyệt. Khi cần hỗ trợ:

- Dùng ticket/incident có scope.
- Cấp quyền time-bound.
- Có người giám sát hoặc phê duyệt.
- Ghi lệnh/thao tác và kết quả.
- Không truy cập nội dung nhạy cảm nếu không cần.
- Thu hồi quyền và kiểm tra thay đổi sau khi xong.

### 13.4. Tài khoản tích hợp và batch job

Service account cần:

- Owner là một nhóm/cá nhân chịu trách nhiệm.
- Mục đích và hệ thống gọi rõ ràng.
- Quyền tối thiểu theo API/object/action.
- Secret lưu trong vault và có lịch luân chuyển.
- Giới hạn network/source và monitoring.
- Không tương tác như người phê duyệt.
- Có kiểm tra khi owner hoặc interface thay đổi.

## 14. Vòng đời cấp và thu hồi quyền người dùng

### 14.1. Joiner – nhân sự mới

Quy trình cấp quyền:

1. HR/manager xác nhận nhân sự, chức năng, đơn vị và ngày bắt đầu.
2. Manager yêu cầu role theo nhiệm vụ, không yêu cầu một danh sách transaction code tùy ý.
3. Data owner/system owner duyệt quyền và scope.
4. Kiểm tra SoD trên toàn bộ quyền đang có.
5. Cấp quyền theo role chuẩn và thời hạn nếu là tạm thời.
6. Người dùng xác nhận đã được hướng dẫn trách nhiệm và bảo mật.

### 14.2. Mover – đổi vị trí hoặc nhiệm vụ

Khi chuyển phòng ban, pháp nhân hoặc vai trò:

- Đánh giá quyền cũ còn cần không.
- Thu hồi quyền không còn phù hợp trước hoặc đồng thời cấp quyền mới.
- Chạy SoD sau khi kết hợp role mới.
- Kiểm tra quyền dữ liệu và approval limit.
- Chuyển ownership các workflow đang chờ.
- Ghi nhận người duyệt và ngày hiệu lực.

Không chỉ thêm role mới mà giữ nguyên mọi role cũ; điều này thường tạo tích lũy quyền và xung đột SoD.

### 14.3. Leaver – nghỉ việc hoặc kết thúc hợp đồng

Khi nhân sự nghỉ việc:

- Vô hiệu hóa tài khoản đúng thời điểm.
- Thu hồi session/token/API key và quyền remote.
- Chuyển workflow, hồ sơ và công việc còn mở cho owner khác.
- Thu hồi quyền service/đặc quyền nếu có liên quan.
- Kiểm tra hoạt động gần thời điểm nghỉ và quyền truy cập bất thường theo policy.

### 14.4. Quyền tạm thời

Quyền cho dự án, hỗ trợ hoặc thay thế nghỉ phép phải có:

- Lý do và ticket.
- Role/scope chính xác.
- Người phê duyệt.
- Thời gian bắt đầu và tự hết hạn.
- Kiểm tra SoD.
- Người chịu trách nhiệm thu hồi.

Không để quyền tạm thời trở thành quyền vĩnh viễn do quên thu hồi.

## 15. Rà soát định kỳ và chứng nhận quyền

### 15.1. Access recertification

Owner cần xác nhận định kỳ:

- Người dùng còn làm việc và còn nhiệm vụ cần role không?
- Scope pháp nhân/đơn vị còn đúng không?
- Có role trùng hoặc không dùng không?
- Có quyền nhạy cảm hoặc quyền admin không?
- Có xung đột SoD mới do thay đổi tổ chức không?
- Có quyền tạm thời đã hết hạn nhưng chưa thu hồi không?

### 15.2. Mức độ rà soát theo rủi ro

Có thể rà soát thường xuyên hơn với:

- Admin và privileged access.
- Vendor/bank master maintenance.
- Payment approval/release.
- Journal posting và period control.
- Payroll/HR/PII.
- Role có quyền export dữ liệu lớn.

Tần suất thực tế do chính sách doanh nghiệp quyết định; không áp một chu kỳ giống nhau cho mọi role.

### 15.3. Bằng chứng recertification

Lưu danh sách quyền tại thời điểm rà soát, owner, quyết định giữ/thu hồi/điều chỉnh, lý do, ngày hoàn thành và bằng chứng thực thi. Nếu owner không phản hồi, xử lý theo policy; không tự coi im lặng là phê duyệt.

## 16. Quản lý xung đột SoD và kiểm soát bù trừ

### 16.1. SoD matrix và risk rule

Tổ chức nên xây ma trận các quyền xung đột theo quy trình. Mỗi rule cần:

- Quyền hoặc tổ hợp quyền tạo xung đột.
- Rủi ro có thể xảy ra.
- Mức độ nghiêm trọng và phạm vi áp dụng.
- Role/person nào đang vi phạm.
- Cách xử lý: remove role, redesign workflow hoặc compensating control.
- Owner phê duyệt ngoại lệ và thời hạn.

### 16.2. Preventive control và detective control

- **Preventive:** chặn ngay khi cấp role hoặc thực hiện giao dịch. Ví dụ người lập payment không thể duyệt cùng batch.
- **Detective:** phát hiện sau hoặc trong quá trình thực hiện. Ví dụ báo cáo hằng ngày liệt kê các giao dịch mà cùng một người tạo và post.

Preventive control thường mạnh hơn vì ngăn hành động trước khi xảy ra. Detective control cần có owner, tần suất, ngưỡng, thời gian xử lý và bằng chứng đóng ngoại lệ.

### 16.3. Kiểm soát bù trừ

Khi không thể phân tách do quy mô nhỏ, có thể dùng:

- Review độc lập toàn bộ giao dịch thuộc phạm vi rủi ro.
- Dual approval cho thay đổi bank details và payment release.
- Báo cáo thay đổi master data và giao dịch phát sinh sau thay đổi.
- Hạn mức thấp hơn và giới hạn scope.
- Kiểm tra bank statement độc lập.
- Theo dõi exception và xác nhận đóng bởi Finance Controller.

Kiểm soát bù trừ phải thực hiện được và có bằng chứng. Một chính sách viết trên giấy nhưng không có log/review không đủ để giảm rủi ro.

### 16.4. Quản lý ngoại lệ SoD

Ngoại lệ cần:

1. Nêu xung đột cụ thể và lý do không thể loại bỏ.
2. Đánh giá tác động và mức rủi ro còn lại.
3. Chỉ định kiểm soát bù trừ, owner và tần suất.
4. Phê duyệt độc lập đúng thẩm quyền.
5. Có ngày hết hạn và kế hoạch loại bỏ.
6. Rà soát khi nhiệm vụ hoặc hệ thống thay đổi.

Không cấp ngoại lệ vô thời hạn hoặc cho cả nhóm người dùng khi chỉ một người có nhu cầu.

## 17. Audit trail, giám sát và cảnh báo

### 17.1. Sự kiện cần ghi log

Với các hành động quan trọng, log cần đủ thông tin để tái dựng:

- Actor/user ID và service identity nếu có.
- Role/quyền được dùng tại thời điểm hành động.
- Hành động và đối tượng (create, edit, approve, post, pay, reverse…).
- ID chứng từ, batch, pháp nhân và phạm vi dữ liệu.
- Giá trị trước/sau với trường quan trọng.
- Thời gian, session, source system/API và correlation ID.
- Kết quả allow/deny, lý do từ chối và lỗi.
- Người phê duyệt, approval reference và phiên bản workflow.

Không chỉ log giao dịch thành công; các lần truy cập bị từ chối và nỗ lực vượt quyền cũng có giá trị phát hiện.

### 17.2. Log phải bảo vệ được

- Hạn chế quyền xóa/sửa log.
- Đồng bộ thời gian giữa ERP, identity provider, interface và ngân hàng thử.
- Bảo vệ log khỏi người dùng có quyền giao dịch.
- Giới hạn PII/secret không cần thiết trong nội dung log.
- Có retention và cơ chế truy xuất phục vụ audit/incident.
- Theo dõi việc truy cập và export log.

### 17.3. Các cảnh báo quan trọng

- Người tạo tự phê duyệt hoặc tự post giao dịch.
- Thay đổi bank details trước một lệnh thanh toán lớn.
- Cấp role đặc quyền hoặc quyền SoD xung đột.
- Dùng break-glass ngoài cửa sổ đã duyệt.
- Mở kỳ kế toán hoặc post backdate bất thường.
- Payment batch thay đổi sau khi được duyệt.
- Nhiều lần đăng nhập thất bại hoặc truy cập ngoài giờ bất thường.
- Export dữ liệu nhạy cảm/khối lượng lớn.
- Service account có hành vi ngoài baseline.
- Quyền tạm thời hết hạn nhưng vẫn được sử dụng.

### 17.4. Điều tra và xử lý

Khi cảnh báo xảy ra:

1. Xác định giao dịch, actor, role và thời gian.
2. Giữ log, file và chứng từ liên quan.
3. Đánh giá có cần khóa tài khoản hoặc hold giao dịch không.
4. Xác định phạm vi dữ liệu và giao dịch bị ảnh hưởng.
5. Giao owner điều tra và người phê duyệt biện pháp.
6. Điều chỉnh quyền, đảo giao dịch hoặc xử lý theo policy.
7. Ghi root cause, action và bằng chứng đóng sự cố.

Không xóa hoặc sửa log gốc để làm báo cáo sạch hơn.

## 18. Thiết kế và triển khai phân quyền trong dự án ERP

### 18.1. Bắt đầu từ quy trình và rủi ro

Trước khi tạo role, lập danh sách quy trình:

- Record-to-report: journal, close, consolidation.
- Procure-to-pay: vendor, PO, receipt, invoice, payment.
- Order-to-cash: customer, sales order, delivery, invoice, receipt.
- Inventory/warehouse: movement, adjustment, count, transfer.
- Fixed assets: acquisition, depreciation, transfer, disposal.
- Project/service: budget, milestone, acceptance, billing.
- HR/payroll: employee, compensation, payroll release.
- Integration/technical operations: service identity, job, interface.

Với mỗi bước, xác định người thực hiện, người chịu trách nhiệm, đối tượng dữ liệu, tác động tài chính và rủi ro.

### 18.2. Thiết kế role catalog

Một role catalog nên có:

| Trường | Nội dung |
|---|---|
| Role ID/name | Mã và tên vai trò |
| Business purpose | Nhiệm vụ được hỗ trợ |
| Owner | Người chịu trách nhiệm role |
| Object/action | Đối tượng và hành động |
| Data scope | Pháp nhân/đơn vị/tài khoản |
| Restrictions | Hạn mức, trạng thái, điều kiện |
| SoD conflicts | Role xung đột |
| Approval | Người duyệt cấp role |
| Review frequency | Chu kỳ rà soát theo rủi ro |
| Expiry | Ngày hết hạn nếu role tạm thời |

### 18.3. Phân tích quyền hiện tại và quyền đích

Nếu chuyển từ hệ thống cũ:

- Inventory user, role, group và quyền trực tiếp.
- Xác định quyền nào đang được dùng, quyền nào dư thừa.
- Map nhiệm vụ cũ sang quy trình ERP mới.
- Không copy nguyên trạng quyền cũ nếu quy trình và rủi ro thay đổi.
- Xác định quyền chưa có trong role catalog và owner xử lý.
- Rà soát tài khoản dùng chung, user nghỉ việc và service account.

### 18.4. Cấu hình và kiểm thử

1. Tạo role chuẩn theo catalog.
2. Cấu hình action và data scope.
3. Thiết lập approval workflow và hạn mức.
4. Cấu hình SoD conflict rules.
5. Gán role vào nhóm test users đại diện.
6. Kiểm thử allow/deny ở UI, API, import, report và batch.
7. Kiểm tra SoD khi kết hợp role.
8. Chạy UAT với process owner và security owner.
9. Chốt role matrix và phê duyệt production.

### 18.5. Go-live và hypercare

Trước go-live:

- Chỉ cấp quyền theo danh sách được phê duyệt.
- Chạy recertification ban đầu và SoD scan.
- Thu hồi quyền dự án không cần sau cutover.
- Xác minh user, service account và workflow approver.
- Kiểm tra người duyệt thay thế và escalation.
- Có runbook cho lockout, quyền khẩn cấp và lỗi workflow.

Trong hypercare, theo dõi access denied, quyền được cấp bổ sung, giao dịch override, lỗi approval routing và quyền tạm thời. Mọi cấp quyền khẩn cấp phải được hậu kiểm.

## 19. Ma trận kiểm thử SIT/UAT

### 19.1. Test cases mẫu

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| ACL-01 | Requester tạo PR trong scope | Cho phép tạo PR đúng cost center/pháp nhân |
| ACL-02 | Requester cố approve PR do mình tạo | Bị từ chối theo SoD |
| ACL-03 | Buyer sửa PO Draft | Cho phép trong scope được giao |
| ACL-04 | Buyer sửa PO đã Approved mà không tạo amendment | Bị chặn hoặc yêu cầu workflow duyệt lại |
| ACL-05 | AP Clerk tạo và submit invoice | Cho phép; invoice vào đúng workflow |
| ACL-06 | AP Clerk tự approve invoice | Bị từ chối |
| ACL-07 | AP Poster post invoice đã duyệt | Cho phép nếu kỳ mở và điều kiện hợp lệ |
| ACL-08 | Người dùng post vào kỳ đã khóa | Bị từ chối |
| ACL-09 | GL Accountant tạo journal nhưng không có quyền post | Tạo draft được, post bị từ chối |
| ACL-10 | Treasury Operator lập payment batch | Cho phép tạo/submit trong scope |
| ACL-11 | Treasury Operator tự duyệt batch | Bị từ chối |
| ACL-12 | Payment Releaser gửi batch chưa duyệt | Bị từ chối |
| ACL-13 | Vendor Steward đổi bank details và tự release hold | Bị từ chối; cần xác minh/duyệt độc lập |
| ACL-14 | User VN01 xem dữ liệu SG01 | Bị từ chối nếu ngoài scope |
| ACL-15 | User không có quyền export bank details | Không thể export qua UI/API/report |
| ACL-16 | User có quyền view nhưng không edit | Đọc được, thao tác sửa bị từ chối |
| ACL-17 | Người dùng chuyển phòng ban | Quyền cũ bị rà soát/thu hồi trước khi cấp scope mới |
| ACL-18 | Leaver đăng nhập sau thời điểm vô hiệu hóa | Bị từ chối; token/session bị thu hồi theo policy |
| ACL-19 | Break-glass được cấp tạm | Có phê duyệt, log và tự hết hạn/thu hồi |
| ACL-20 | Service account gọi API ngoài scope | Bị từ chối và tạo log/cảnh báo |
| ACL-21 | Một người nhận hai role xung đột | SoD scan phát hiện và chặn/đưa phê duyệt ngoại lệ |
| ACL-22 | Nội dung chứng từ đổi sau approve | Approval cũ mất hiệu lực hoặc workflow yêu cầu duyệt lại |

### 19.2. Kiểm thử negative là bắt buộc

Không chỉ kiểm tra người đúng role có thể thao tác. Cần thử người sai role, sai pháp nhân, sai trạng thái, vượt hạn mức, hết hạn quyền, API trực tiếp, file import và service account. Một chức năng chỉ an toàn khi hệ thống từ chối đúng các trường hợp không được phép.

### 19.3. Bằng chứng test

Lưu test user/role, dữ liệu, scope, trạng thái chứng từ, hành động, kết quả mong đợi/thực tế, screenshot hoặc log, thời điểm, người chạy, defect ID và người ký UAT. Không dùng tài khoản production có quyền thật để làm test nếu không có phê duyệt và môi trường kiểm soát phù hợp.

## 20. Tình huống tổng hợp: kiểm soát mua hàng đến thanh toán

### 20.1. Bối cảnh giả định

Công ty An Phú dùng ERP mới cho hai pháp nhân VN01 và SG01. Nhóm mua hàng có Buyer, Procurement Approver; Finance có AP Clerk, AP Approver, AP Poster; Treasury có Operator, Approver và Payment Releaser. Master Data có Steward và Vendor Approver.

Một nhà cung cấp yêu cầu đổi tài khoản ngân hàng. Cùng lúc, AP nhận invoice 500 triệu VND gắn với PO và GR hợp lệ. Treasury dự kiến thanh toán trong ngày. Một nhân viên được cấp cả AP Clerk và Treasury Operator do hỗ trợ dự án, nhưng không có quyền phê duyệt.

### 20.2. Thiết kế quyền

- Master Data Steward tạo đề xuất thay bank details nhưng không tự xác minh hoặc approve.
- Người xác minh độc lập kiểm tra qua đầu mối đã đăng ký.
- Vendor Approver duyệt thay đổi theo workflow.
- Trong lúc chờ xác minh, payment hold vẫn có hiệu lực.
- AP Clerk nhập invoice và submit; AP Approver độc lập duyệt.
- AP Poster post invoice nếu kỳ mở và điều kiện hợp lệ.
- Treasury Operator lập payment proposal từ invoice đã đến hạn và không bị hold.
- Treasury Approver duyệt batch.
- Payment Releaser phát hành lệnh đã duyệt.
- Bank Reconciliation Clerk đối chiếu sao kê; không tự sửa beneficiary để làm cho match.

### 20.3. Xung đột và xử lý

Nhân viên có AP Clerk và Treasury Operator có thể nhập invoice và lập payment proposal, nhưng không thể tự duyệt invoice, duyệt batch hoặc release payment. Đây vẫn là quyền kết hợp cần đánh giá theo SoD matrix; nếu quy trình yêu cầu tách cả AP entry và payment preparation, phải thu hồi một role hoặc có kiểm soát bù trừ được phê duyệt.

Nếu cùng nhân viên được cấp Vendor Steward và Payment Releaser, rủi ro cao hơn vì có thể thay thông tin nhận tiền và phát hành payment. Hệ thống phải chặn kết hợp role này hoặc yêu cầu ngoại lệ SoD nghiêm ngặt với kiểm soát độc lập.

### 20.4. Kiểm tra trước thanh toán

- Invoice 500 triệu thuộc đúng pháp nhân VN01.
- PO/GR khớp nhà cung cấp, hàng và số lượng.
- Vendor bank details đã xác minh và được duyệt.
- Payment hold đã được người có thẩm quyền gỡ.
- Invoice đã được duyệt và post theo policy.
- Payment batch đúng người thụ hưởng, tài khoản, số tiền và currency.
- Người lập, người duyệt và người phát hành đáp ứng SoD.
- Có bank reference và quy trình đối chiếu sao kê sau thanh toán.

### 20.5. Kết quả cần chứng minh

Không một cá nhân nào tự tạo/sửa nhà cung cấp, thay tài khoản, nhập invoice, phê duyệt, post và phát hành thanh toán cho cùng nghĩa vụ. Mọi bước có actor, role, scope, approval, trạng thái và audit trail rõ ràng.

## 21. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long triển khai ERP cho VN01 và SG01. Các vai trò hiện tại:

- User A: Buyer và Purchasing Approver.
- User B: Master Data Steward và Payment Releaser.
- User C: AP Clerk và Treasury Operator.
- User D: AP Approver, Treasury Approver.
- User E: AP Poster và GL Accountant.
- User F: System Administrator.

Trong tháng đầu vận hành:

1. User A tạo PO 300 triệu và tự phê duyệt PO.
2. User B thay bank details của vendor rồi phát hành lệnh thanh toán cho vendor đó.
3. User C nhập invoice 180 triệu, lập payment proposal và gửi batch cho User D duyệt.
4. User D duyệt invoice do User C nhập và duyệt payment batch do User C lập.
5. User E post invoice sau khi đã được approve; User E cũng có quyền tạo journal nhưng không có quyền approve journal.
6. User F cấp thêm quyền admin cho chính mình để sửa workflow trong production, không có ticket.
7. Một nhân viên chuyển từ VN01 sang SG01 nhưng role VN01 vẫn còn.

**Yêu cầu:**

1. Xác định các xung đột SoD trực tiếp và xung đột phát sinh từ việc kết hợp role.
2. Đề xuất cách phân tách vai trò và người kiểm tra độc lập cho từng bước.
3. Xác định hành động nào phải bị chặn ngay trong ERP.
4. Đề xuất kiểm soát bù trừ nếu công ty nhỏ chưa thể tách hết vai trò.
5. Nêu quy trình xử lý thay đổi bank details và payment hold.
6. Xác định quyền User E cần có để post invoice/journal an toàn.
7. Nêu cách quản lý quyền admin của User F và quy trình break-glass.
8. Thiết kế quy trình mover cho nhân viên chuyển từ VN01 sang SG01.
9. Viết ít nhất tám test case negative và bằng chứng cần lưu.

### 21.1. Gợi ý tự đối chiếu

- User A có xung đột Buyer + Purchasing Approver trên PO do chính mình tạo. Tách người duyệt hoặc dùng người duyệt độc lập; không cho self-approval.
- User B có xung đột Master Data Steward + Payment Releaser. Người có thể sửa beneficiary không nên tự phát hành payment tới người thụ hưởng đó. Tách role, xác minh và duyệt độc lập.
- User C có AP Clerk + Treasury Operator. Đây là kết hợp cần đánh giá theo SoD matrix; tối thiểu không được tự duyệt invoice/payment hoặc release. Nếu policy yêu cầu tách nhập invoice và lập payment, phải tách hoặc áp dụng review bù trừ được phê duyệt.
- User D có thể duyệt invoice và payment batch nếu các giao dịch do người khác lập, đúng DoA và scope. Vẫn cần kiểm tra quyền approve có vượt hạn mức hoặc pháp nhân không.
- User E post invoice đã được approve có thể phù hợp nếu không tự tạo/sửa/phê duyệt invoice và quyền post đúng kỳ/pháp nhân. Quyền tạo journal không đồng nghĩa quyền approve/post journal.
- User F tự cấp quyền admin không ticket là vi phạm kiểm soát privileged access. Cần chặn self-elevation, dùng request/approval độc lập, time-bound access và audit.
- Nhân viên chuyển sang SG01 phải thu hồi scope VN01 không còn cần, cấp scope SG01 theo manager/data owner và chạy SoD scan lại.
- Kiểm soát bank change: request → steward completeness check → independent verification qua kênh đã đăng ký → vendor approver → audit → release hold bởi người khác.
- Negative test: self-approve PO; sửa PO đã approve không reapproval; sửa bank details không verifier; steward tự release payment; AP Clerk tự approve invoice; operator tự duyệt/release; post kỳ đóng; xem dữ liệu pháp nhân ngoài scope; admin tự cấp role; quyền hết hạn vẫn dùng.

## 22. Checklist nghiệm thu phân quyền ERP

### Thiết kế role và phạm vi

- [ ] Có role catalog với business purpose, owner, object/action và scope.
- [ ] Quyền xem, tạo, sửa, submit, approve, post, release, pay, reverse và export được phân biệt.
- [ ] Quyền được giới hạn theo legal entity, BU, plant, cost center, project và account khi cần.
- [ ] Có kiểm soát row-level và field-level cho dữ liệu nhạy cảm.
- [ ] API, import, report, mobile và batch áp dụng cùng quy tắc phân quyền.
- [ ] Mặc định deny nếu không có quyền rõ ràng.

### Workflow và SoD

- [ ] Người tạo không tự duyệt giao dịch của mình theo policy.
- [ ] Thay đổi trọng yếu sau approval làm mất hiệu lực hoặc yêu cầu duyệt lại.
- [ ] Quyền post tách khỏi quyền create/edit khi cần.
- [ ] Payment proposal, approve, release và bank reconciliation được kiểm soát riêng.
- [ ] Thay đổi vendor bank details có xác minh và phê duyệt độc lập.
- [ ] SoD scan xét tổng role, quyền trực tiếp, kế thừa, API và quyền tạm thời.
- [ ] Ngoại lệ SoD có lý do, risk assessment, compensating control, owner và expiry.

### Identity và privileged access

- [ ] Mỗi người có danh tính riêng; không dùng tài khoản chung.
- [ ] Service account có owner, mục đích, scope tối thiểu và secret management.
- [ ] Admin dùng tài khoản riêng, MFA, log và rà soát.
- [ ] Break-glass có phê duyệt, giới hạn thời gian, hậu kiểm và thu hồi.
- [ ] Joiner/mover/leaver được xử lý đúng thời điểm.
- [ ] Quyền tạm thời tự hết hạn hoặc có cơ chế thu hồi.
- [ ] Access recertification có owner xác nhận và bằng chứng.

### Giám sát và kiểm thử

- [ ] Log có actor, role, action, object, scope, before/after, time và outcome.
- [ ] Log được bảo vệ khỏi sửa/xóa trái phép.
- [ ] Có cảnh báo cho self-approval, bank change, privileged access và export bất thường.
- [ ] SIT/UAT có positive và negative test cho UI/API/import/batch.
- [ ] Test kỳ đóng, vượt hạn mức, sai pháp nhân, sai trạng thái và SoD conflict.
- [ ] Test break-glass, service account và quyền hết hạn.
- [ ] Defect và exception có owner, hạn xử lý và bằng chứng retest.
- [ ] Business owner, Finance, Security và system owner ký xác nhận theo trách nhiệm.

**Kết quả cần đạt** là mỗi người chỉ có quyền phù hợp nhiệm vụ, phạm vi và thời hạn; các hành động tạo, sửa, phê duyệt, hạch toán và thanh toán được kiểm soát độc lập theo rủi ro; quyền admin và ngoại lệ được giám sát; mọi giao dịch có thể truy vết ai đã làm gì, trên dữ liệu nào, theo quyền và phê duyệt nào.
