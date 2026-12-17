# Nguyên tắc quyền tối thiểu cùng hạn chế tài khoản dùng chung

## 1. Vì sao phân quyền ERP cần quyền tối thiểu?

ERP lưu trữ và xử lý dữ liệu tài chính, khách hàng, nhà cung cấp, nhân sự, hàng tồn kho, sản xuất và các giao dịch có ảnh hưởng trực tiếp đến hoạt động doanh nghiệp. Một tài khoản có quyền quá rộng có thể tạo, sửa, phê duyệt hoặc xóa dữ liệu vượt quá nhiệm vụ của người dùng. Nếu nhiều người cùng dùng một tài khoản, hệ thống khó xác định ai đã thực hiện giao dịch và khó chứng minh việc phê duyệt có độc lập hay không.

Nguyên tắc quyền tối thiểu (Least Privilege) yêu cầu mỗi danh tính chỉ được cấp đúng những quyền cần thiết để hoàn thành nhiệm vụ được giao, trong đúng phạm vi dữ liệu và khoảng thời gian cần dùng. Quyền phải được cấp có căn cứ, phê duyệt đúng thẩm quyền, kiểm tra định kỳ và thu hồi khi không còn nhu cầu.

Hạn chế tài khoản dùng chung giúp duy trì khả năng quy trách nhiệm. Mỗi người dùng nghiệp vụ cần một danh tính cá nhân để thao tác, phê duyệt và để lại dấu vết kiểm toán. Một tài khoản kỹ thuật dùng cho tích hợp hoặc tác vụ tự động có thể cần thiết, nhưng phải được quản lý như một danh tính máy có owner, mục đích, quyền giới hạn, bí mật được bảo vệ và log riêng; không dùng nó làm tài khoản đăng nhập chung cho nhân viên.

Trong dịch vụ **ERP_IMPLEMENTATION**, phân quyền phải được thiết kế từ quy trình, vai trò công việc, kiểm soát nội bộ, SoD, dữ liệu và vận hành. Không thể chỉ tạo một vài role rộng để go-live nhanh rồi để quyền tồn tại vô thời hạn. Bài này trình bày cách thiết kế, cấp, rà soát và thu hồi quyền; cách xử lý tài khoản dùng chung, tài khoản đặc quyền, service account và trường hợp khẩn cấp.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích nguyên tắc quyền tối thiểu và need-to-know trong ERP.
2. Phân biệt danh tính cá nhân, tài khoản dùng chung, service account và tài khoản đặc quyền.
3. Thiết kế quyền theo job role, chức năng, dữ liệu và phạm vi tổ chức.
4. Áp dụng Role-Based Access Control (RBAC) và khi cần kết hợp thuộc tính/ngữ cảnh.
5. Nhận diện xung đột Segregation of Duties (SoD) trong quy trình ERP.
6. Thiết lập quy trình yêu cầu, phê duyệt, cấp và thu hồi quyền.
7. Quản lý quyền tạm thời, khẩn cấp và quyền của nhà cung cấp.
8. Tổ chức access review, logging và kiểm soát tài khoản kỹ thuật.
9. Xử lý ngoại lệ tài khoản dùng chung bằng kiểm soát bù có thời hạn.

## 2. Các nguyên tắc nền tảng

### 2.1. Least Privilege

Chỉ cấp các quyền cần để thực hiện nhiệm vụ. Một nhân viên AP có thể cần xem hóa đơn, nhập chứng từ và tra cứu trạng thái thanh toán, nhưng không mặc nhiên cần quyền sửa thông tin tài khoản ngân hàng nhà cung cấp hoặc tự duyệt payment do mình tạo.

Quyền tối thiểu cần xét đồng thời:

- Chức năng: được xem, tạo, sửa, duyệt, post, reverse hay xóa?
- Đối tượng dữ liệu: khách hàng, nhà cung cấp, vật tư, chứng từ nào?
- Phạm vi tổ chức: company code, plant, warehouse, sales organization hoặc legal entity nào?
- Thời gian: quyền có hiệu lực trong bao lâu?
- Ngữ cảnh: môi trường, thiết bị, vị trí, mức xác thực hoặc trạng thái giao dịch nào?

### 2.2. Need-to-Know

Người dùng chỉ được xem dữ liệu cần thiết cho nhiệm vụ. Ví dụ nhân viên kho có thể xem thông tin lô hàng, số lượng và vị trí lưu trữ nhưng không cần xem dữ liệu lương hoặc toàn bộ thông tin ngân hàng của nhà cung cấp.

### 2.3. Default Deny

Mặc định không cấp quyền nếu chưa có quy tắc cho phép rõ ràng. Không dựa trên giả định “ai cũng cần quyền xem” hoặc “cấp trước rồi thu hồi sau”. Yêu cầu chưa rõ phải được làm rõ trước khi cấp.

### 2.4. Explicit Approval

Quyền phải có người yêu cầu, lý do nghiệp vụ, người quản lý hoặc owner phê duyệt và bằng chứng cấp quyền. Quyền nhạy cảm cần phê duyệt bổ sung từ process owner, data owner, security hoặc control owner theo ma trận.

### 2.5. Accountability

Mọi hành động quan trọng phải truy được về một danh tính hoặc một dịch vụ xác định. Log cần ghi actor, thời điểm, hành động, đối tượng và kết quả. Không chia sẻ mật khẩu để thuận tiện cho ca trực.

### 2.6. Periodic Review

Quyền không phải cấp một lần rồi giữ mãi. Phải rà soát khi đổi vai trò, chuyển đơn vị, nghỉ việc, kết thúc hợp đồng, hết thời hạn tạm cấp hoặc thay đổi quy trình.

## 3. Phân biệt các loại tài khoản

| Loại danh tính | Mục đích | Nguyên tắc quản lý |
| --- | --- | --- |
| Named human account | Nhân viên/consultant thao tác nghiệp vụ | Một người, một danh tính; xác thực cá nhân |
| Shared human account | Nhiều người cùng đăng nhập một username | Tránh sử dụng; chỉ ngoại lệ có kiểm soát và phê duyệt |
| Service account | Ứng dụng, interface hoặc job chạy tự động | Owner rõ, không interactive, quyền tối thiểu, secret được bảo vệ |
| Privileged/admin account | Quản trị hệ thống, database, security hoặc cấu hình | Tách khỏi tài khoản thường, dùng PAM và log tăng cường |
| Emergency/break-glass account | Khôi phục hoặc xử lý sự cố khẩn cấp | Niêm phong/kiểm soát, phê duyệt hoặc hậu kiểm, giới hạn thời gian |
| Test/automation identity | Kiểm thử tự động hoặc robot nghiệp vụ | Môi trường và dữ liệu giới hạn, không dùng để giả danh người thật |

### 3.1. Named account

Mỗi người dùng cần tài khoản riêng được liên kết với hồ sơ nhân sự hoặc danh tính nhà cung cấp đã xác minh. Tài khoản phải có owner, trạng thái, đơn vị, quản lý, ngày hiệu lực và cơ chế xác thực. Người dùng không được cho người khác mượn tài khoản kể cả trong cùng nhóm.

### 3.2. Shared human account

Shared human account là một tài khoản mà nhiều người cùng biết hoặc dùng chung thông tin đăng nhập. Đây là rủi ro vì:

- Không xác định được cá nhân thực hiện giao dịch.
- Không chứng minh được ai đã phê duyệt.
- Khó điều tra khi có sai sót hoặc gian lận.
- MFA và thu hồi quyền trở nên khó kiểm soát.
- Một người rời nhóm nhưng vẫn có thể biết mật khẩu.
- Khó áp dụng SoD và access review theo từng cá nhân.
- Log có thể ghi cùng một actor dù người thực hiện khác nhau.

Không tạo shared account để giải quyết thiếu tài khoản, ca trực, tốc độ thao tác hoặc yêu cầu “cả nhóm cùng dùng”. Cần cấp named account và phân quyền theo vai trò.

### 3.3. Service account

Service account là danh tính của một thành phần kỹ thuật như interface WMS–ERP, scheduler, middleware hoặc ứng dụng gửi dữ liệu. Nó không phải tài khoản chung cho nhân viên.

Service account cần:

- Tên định danh thể hiện hệ thống/chức năng và môi trường.
- Owner nghiệp vụ/kỹ thuật và người thay thế.
- Mục đích, nguồn kết nối và danh sách consumer.
- Quyền chỉ đủ để thực hiện API/job cần thiết.
- Không được đăng nhập tương tác nếu không có lý do được duyệt.
- Secret lưu trong vault hoặc cơ chế quản lý bí mật được phê duyệt.
- Rotation, expiry, revocation và alert có owner.
- Log sử dụng, nguồn truy cập và hành động.
- Quy trình xử lý khi credential bị lộ hoặc service ngừng hoạt động.

Không dùng một service account duy nhất cho mọi interface nếu điều đó làm mất khả năng cô lập quyền và truy vết. Tách danh tính theo ứng dụng, chức năng hoặc môi trường khi kiến trúc cho phép.

### 3.4. Privileged account

Tài khoản quản trị có thể thay đổi cấu hình, role, dữ liệu kỹ thuật hoặc trạng thái dịch vụ. Cần tách tài khoản admin khỏi tài khoản làm việc hằng ngày. Không dùng admin account để nhập hóa đơn, tạo PO hoặc thao tác nghiệp vụ thường lệ.

### 3.5. Emergency account

Break-glass chỉ dùng khi quy trình thông thường không đáp ứng tình huống khẩn cấp và có nguy cơ ảnh hưởng nghiêm trọng tới dịch vụ. Mọi lần sử dụng phải được ghi nhận, giới hạn phạm vi, giám sát và review ngay sau đó. Không biến tài khoản khẩn cấp thành đường truy cập tiện lợi hằng ngày.

## 4. Thiết kế role theo công việc, không theo tên người

Role nên phản ánh trách nhiệm ổn định của công việc, không được đặt tùy tiện theo cá nhân hoặc yêu cầu nhất thời.

### 4.1. Từ quy trình tới quyền

Quy trình thiết kế:

1. Xác định process và activity.
2. Xác định người thực hiện, người kiểm tra và người phê duyệt.
3. Liệt kê thao tác ERP cần thiết.
4. Xác định dữ liệu và phạm vi tổ chức.
5. Kiểm tra SoD và rủi ro.
6. Tạo business role và technical role phù hợp.
7. Kiểm thử positive/negative access.
8. Lấy owner phê duyệt và đưa vào role catalog.

### 4.2. Job role và system role

- Job role: mô tả công việc như AP Accountant, Buyer, Warehouse Receiver.
- Business role: nhóm quyền ứng dụng cần cho công việc đó.
- Technical role: quyền kỹ thuật cụ thể trong ERP hoặc nền tảng.
- Composite role: kết hợp các role nhỏ theo thiết kế và kiểm soát.

Một job role có thể ánh xạ tới một hoặc nhiều business role. Cần tránh gán quyền kỹ thuật trực tiếp cho từng cá nhân mà không có catalog và owner.

### 4.3. Ví dụ role catalog

| Job role | Quyền điển hình | Quyền không mặc nhiên có |
| --- | --- | --- |
| Buyer | Tạo/sửa requisition, PO trong phạm vi | Tự duyệt PO vượt thẩm quyền |
| AP Accountant | Nhập invoice, tra cứu công nợ, đề xuất payment | Sửa bank master và duyệt payment do mình lập |
| AP Approver | Duyệt invoice/payment theo hạn mức | Thay đổi chứng từ đã duyệt ngoài quy trình |
| Warehouse Receiver | Ghi nhận receipt, tra cứu tồn kho tại site | Sửa giá trị GL hoặc quyền kho khác |
| Inventory Controller | Điều chỉnh tồn theo phê duyệt | Tự tạo và tự duyệt adjustment |
| AR Accountant | Billing/receipt/cash application theo scope | Xóa công nợ hoặc write-off vượt hạn mức |
| GL Accountant | Journal preparation và tra cứu GL | Tự phê duyệt journal của mình nếu SoD yêu cầu |
| Finance Controller | Review, approve và báo cáo theo thẩm quyền | Quản trị kỹ thuật hoặc cấp quyền cho chính mình |
| IAM Administrator | Quản trị danh tính/role | Tự phê duyệt yêu cầu quyền nghiệp vụ |

Ví dụ chỉ mang tính tham khảo. Quyền thực tế phụ thuộc thiết kế ERP, policy, quy mô và quy chế phê duyệt.

## 5. Phân quyền theo phạm vi dữ liệu và tổ chức

Một người có thể có cùng chức năng ở nhiều pháp nhân nhưng không nhất thiết được truy cập mọi dữ liệu.

### 5.1. Organizational scope

Các chiều thường gặp:

- Company code/legal entity.
- Plant/site.
- Warehouse/storage location.
- Purchasing organization/group.
- Sales organization/distribution channel.
- Profit center/cost center.
- Ledger, chart of accounts hoặc posting period.

### 5.2. Data scope

Quyền cần giới hạn theo loại dữ liệu, nhóm khách hàng/nhà cung cấp, đơn vị, trạng thái chứng từ hoặc vùng thông tin. Ví dụ người dùng có thể xem thông tin giao hàng nhưng không xem trường bank detail.

### 5.3. RBAC và ABAC

RBAC (Role-Based Access Control) cấp quyền thông qua role gắn với chức năng công việc. Đây là cách phổ biến để quản lý số lượng người dùng lớn.

ABAC (Attribute-Based Access Control) quyết định truy cập dựa trên thuộc tính của người dùng, tài nguyên, hành động và ngữ cảnh. Ví dụ chỉ cho phép người dùng thuộc plant 01 duyệt giao dịch của plant 01, hoặc chỉ cho phép truy cập từ thiết bị đáp ứng policy.

Hai cách có thể kết hợp: RBAC xác định nhiệm vụ, thuộc tính giới hạn phạm vi và điều kiện.

### 5.4. Quyền ở mức record/field

Khi cần, giới hạn tới bản ghi hoặc trường dữ liệu. Ví dụ HR chỉ xem hồ sơ nhân viên thuộc đơn vị được phụ trách; người dùng AP không xem toàn bộ số tài khoản ngân hàng mà chỉ thấy thông tin cần thiết để xác minh thanh toán.

## 6. Segregation of Duties (SoD)

SoD là nguyên tắc tách các nhiệm vụ có thể tạo cơ hội sai sót hoặc gian lận nếu một người kiểm soát toàn bộ quy trình. Cần xác định các tổ hợp quyền xung đột và kiểm tra khi thiết kế role, cấp quyền và thay đổi công việc.

### 6.1. Ví dụ xung đột SoD

| Quy trình | Tổ hợp xung đột điển hình | Rủi ro |
| --- | --- | --- |
| Procure-to-Pay | Tạo supplier + sửa bank detail + phát hành payment | Tạo nhà cung cấp giả hoặc chuyển tiền sai |
| Procure-to-Pay | Tạo PO + tự duyệt PO | Mua hàng không có kiểm soát độc lập |
| AP | Nhập invoice + tự duyệt invoice/payment | Thanh toán sai hoặc trùng |
| Order-to-Cash | Tạo customer + sửa credit limit + duyệt write-off | Gian lận công nợ/tín dụng |
| Inventory | Tạo goods movement + tự duyệt inventory adjustment | Thất thoát tồn kho |
| General Ledger | Tạo journal + tự duyệt + mở kỳ | Bút toán không được kiểm soát |
| IAM | Cấp role + tự phê duyệt quyền cho chính mình | Tự nâng quyền |

Xung đột cụ thể phải được xây dựng theo quy trình và rủi ro thực tế, không dùng bảng ví dụ làm danh sách đầy đủ.

### 6.2. SoD matrix

Ma trận SoD liệt kê chức năng, tổ hợp xung đột, mức rủi ro, kiểm soát phát hiện/phòng ngừa và người chấp nhận ngoại lệ. Cần kiểm tra cả quyền trực tiếp, quyền qua composite role, quyền kế thừa và quyền đặc biệt.

### 6.3. Preventive control

Ngăn cấp đồng thời các role xung đột hoặc chặn giao dịch khi điều kiện SoD không đạt. Kiểm tra trước khi gán role và khi người dùng đổi vị trí.

### 6.4. Detective/compensating control

Nếu quy mô tổ chức buộc một người kiêm nhiệm, có thể dùng kiểm soát bù như review độc lập, báo cáo ngoại lệ, hạn mức, dual approval hoặc kiểm tra hậu giao dịch. Kiểm soát bù phải có người thực hiện, tần suất, evidence và người nhận kết quả.

Không coi việc “quản lý biết” là kiểm soát bù nếu không có review có bằng chứng.

## 7. Quyền nhạy cảm và quyền đặc quyền

### 7.1. Sensitive access

Các quyền thường cần đánh giá tăng cường:

- Sửa supplier/customer bank details.
- Thay đổi vendor/customer master.
- Tạo, duyệt hoặc phát hành payment.
- Post/reverse journal.
- Mở/đóng posting period.
- Điều chỉnh inventory và valuation.
- Thay đổi tax, pricing hoặc credit limit.
- Cấp role hoặc sửa quyền người khác.
- Truy cập dữ liệu lương, nhân sự và thông tin cá nhân.

### 7.2. Privileged Access Management

PAM giúp quản lý tài khoản đặc quyền, có thể gồm:

- Kho lưu credential và kiểm soát checkout.
- MFA và phê duyệt trước khi truy cập.
- Just-in-time privilege.
- Session recording/command logging.
- Password/secret rotation.
- Automatic expiry và revoke.
- Alert khi có hành vi bất thường.

PAM không thay thế thiết kế SoD hoặc review quyền nghiệp vụ.

### 7.3. Tách tài khoản

Người quản trị có thể có một tài khoản thông thường để làm việc và một tài khoản đặc quyền để quản trị. Tài khoản đặc quyền không dùng để duyệt chứng từ nghiệp vụ, gửi email hoặc truy cập web thông thường.

## 8. Quy trình yêu cầu và cấp quyền

### 8.1. Access request

Yêu cầu cấp quyền nên có:

- Người dùng/danh tính.
- Vị trí công việc và quản lý.
- Pháp nhân/site/phạm vi dữ liệu.
- Role hoặc chức năng yêu cầu.
- Mục đích nghiệp vụ.
- Ngày bắt đầu và ngày kết thúc nếu tạm thời.
- Ticket/đề nghị liên quan.
- Người phê duyệt theo role và SoD.

### 8.2. Approval

Tùy quyền, có thể cần:

- Line manager xác nhận nhu cầu công việc.
- Process owner xác nhận chức năng và phạm vi.
- Data owner xác nhận dữ liệu nhạy cảm.
- Security/IAM kiểm tra policy và SoD.
- Role owner xác nhận role catalog.
- Change authority nếu cần thay đổi role design.

Không để người dùng tự phê duyệt yêu cầu của chính mình. Người quản trị kỹ thuật chỉ thực hiện cấp quyền sau khi phê duyệt hợp lệ.

### 8.3. Provisioning

Sau approval:

1. Kiểm tra danh tính và trạng thái nhân sự.
2. Kiểm tra role đã được phê duyệt và SoD.
3. Gán role theo phạm vi và thời hạn.
4. Ghi nhận ticket, người thực hiện và timestamp.
5. Kiểm tra quyền thực tế bằng test account/role validation.
6. Thông báo kết quả và hướng dẫn người dùng.

### 8.4. Kiểm tra sau cấp

Không chỉ kiểm tra role name đã xuất hiện. Cần test cả:

- Người dùng truy cập được chức năng được phép.
- Người dùng bị chặn ở chức năng không được phép.
- Phạm vi company/site/data đúng.
- Workflow/approval vẫn giữ SoD.
- Log ghi đúng danh tính.

## 9. Joiner, Mover, Leaver

### 9.1. Joiner – người mới

- Tạo danh tính sau khi hồ sơ nhân sự/nhà cung cấp được xác minh.
- Gán role theo job profile đã duyệt.
- Không sao chép toàn bộ quyền của một người khác một cách máy móc.
- Xác nhận site, company, manager và ngày hiệu lực.
- Hướng dẫn MFA, mật khẩu và trách nhiệm bảo vệ tài khoản.

### 9.2. Mover – đổi vai trò

Khi chuyển phòng ban, pháp nhân hoặc chức năng:

- Xác định role cũ không còn cần thiết.
- Thu hồi role cũ trước hoặc đồng thời với cấp role mới theo policy.
- Kiểm tra xung đột SoD mới.
- Xác nhận phạm vi dữ liệu và quyền duyệt.
- Ghi ngày hiệu lực và người phê duyệt.

Không chỉ cộng role mới lên role cũ vì điều đó tạo privilege creep.

### 9.3. Leaver – nghỉ việc/kết thúc hợp đồng

- Vô hiệu hóa tài khoản theo thời điểm hiệu lực.
- Thu hồi session, token, VPN, API credential và quyền đặc quyền.
- Chuyển ownership của workflow, job và dữ liệu cần bàn giao.
- Thu hồi quyền vendor/consultant hết hợp đồng.
- Giữ log theo retention policy.
- Xác nhận hoàn tất với HR/manager và system owner.

Với trường hợp nghỉ việc khẩn cấp hoặc có rủi ro bảo mật, thực hiện theo quy trình offboarding khẩn cấp.

## 10. Quyền tạm thời và quyền theo thời gian

Quyền tạm thời phù hợp cho dự án, hỗ trợ vendor, xử lý incident hoặc nhiệm vụ ngắn hạn. Nó cần có ngày bắt đầu, ngày kết thúc và owner.

### 10.1. Nguyên tắc

- Cấp đúng phạm vi công việc.
- Có approval trước khi cấp, trừ quy trình khẩn cấp được quy định.
- Tự động hết hạn nếu nền tảng hỗ trợ.
- Có nhắc trước ngày hết hạn.
- Review nếu cần gia hạn.
- Thu hồi ngay khi công việc kết thúc.

### 10.2. Vendor/consultant access

- Danh tính cá nhân riêng cho từng người.
- Sponsor nội bộ và hợp đồng/ticket liên quan.
- Thời hạn và khung giờ truy cập.
- MFA, VPN/jump host và giới hạn nguồn truy cập.
- Chỉ truy cập môi trường và dữ liệu được phê duyệt.
- Session log/recording theo policy.
- Không chia sẻ tài khoản vendor trong nhóm.
- Thu hồi ngay khi kết thúc engagement.

## 11. Kiểm soát tài khoản dùng chung

### 11.1. Quy tắc mặc định

Không cấp tài khoản dùng chung cho nhân viên thực hiện giao dịch ERP. Nếu cần hỗ trợ nhiều người trong cùng ca, cấp named account cho từng người và role phù hợp.

### 11.2. Ngoại lệ có kiểm soát

Một số thiết bị hoặc quy trình kỹ thuật cũ có thể chưa hỗ trợ danh tính cá nhân. Nếu chưa thể loại bỏ ngay, ngoại lệ phải:

- Có business justification và owner.
- Được Security, Process Owner và control authority phê duyệt.
- Có thời hạn và kế hoạch thay thế.
- Giới hạn chức năng, dữ liệu, thiết bị và vị trí.
- Không được dùng để phê duyệt giao dịch nhạy cảm.
- Dùng cơ chế nhận diện cá nhân bổ sung trước thao tác nếu khả thi.
- Log session và thao tác đủ để điều tra.
- Review thường xuyên hơn tài khoản thông thường.

Nếu không thể quy trách nhiệm cá nhân hoặc không có kiểm soát bù đáng tin cậy, không cho phép ngoại lệ đối với giao dịch trọng yếu.

### 11.3. Kiosk hoặc terminal dùng chung

Thiết bị có thể được nhiều người sử dụng, nhưng phiên làm việc phải xác thực từng người bằng danh tính cá nhân, badge hoặc cơ chế tương đương đã được phê duyệt. Đăng xuất/lock tự động, không lưu mật khẩu và không để phiên trước mở cho người tiếp theo.

### 11.4. Tài khoản kỹ thuật dùng chung

Nếu nhiều thành phần kỹ thuật cùng dùng một credential, khả năng cô lập và truy vết bị giảm. Nên tách service identity theo workload. Nếu nền tảng buộc dùng một identity, phải ghi rõ consumer, quyền, owner, log, rotation và phương án phân biệt nguồn gọi.

## 12. Quản lý service account và secrets

### 12.1. Inventory

Service account register nên có:

| Trường | Nội dung |
| --- | --- |
| Account ID | Danh tính kỹ thuật |
| Application/workload | Hệ thống sử dụng |
| Environment | Dev/Test/Stage/Production |
| Owner | Owner kỹ thuật và business owner |
| Purpose | Mục đích cụ thể |
| Permissions | API, table, queue hoặc chức năng được phép |
| Credential type | Certificate, managed identity, secret hoặc key |
| Rotation/expiry | Lịch và thời hạn |
| Network/source | Endpoint hoặc workload được phép |
| Logging | Nguồn log và nơi giám sát |
| Review date | Ngày rà soát |

### 12.2. Secret management

- Lưu secret trong vault/secret manager được phê duyệt.
- Không nhúng secret trong source code, file cấu hình rõ hoặc ticket.
- Không gửi password qua email/chat không bảo vệ.
- Hạn chế quyền đọc secret và ghi nhận lần truy cập.
- Rotation có kế hoạch và kiểm tra dependency.
- Thu hồi ngay khi nghi ngờ lộ hoặc workload ngừng dùng.

### 12.3. Quyền tối thiểu cho integration

Ví dụ interface WMS gửi goods receipt sang ERP chỉ cần gọi API nhận receipt và tra cứu trạng thái liên quan. Nó không cần quyền sửa supplier bank detail, duyệt payment hoặc quản trị user. Tách quyền đọc/ghi theo endpoint và object nếu nền tảng hỗ trợ.

### 12.4. Không dùng human account cho automation

Không cấu hình robot, scheduler hoặc interface đăng nhập bằng tài khoản nhân viên. Khi nhân viên nghỉ việc hoặc đổi mật khẩu, automation có thể dừng; đồng thời log sẽ gán hành động máy cho con người. Dùng service identity có owner và quyền được quản lý riêng.

## 13. Access review và recertification

Access review xác nhận người dùng vẫn cần các quyền đang có. Review cần được thực hiện theo lịch và theo sự kiện.

### 13.1. Các nhóm rà soát

- User account và trạng thái hoạt động.
- Business role và technical role.
- Phạm vi company/site/warehouse.
- Sensitive access và privileged role.
- SoD conflict.
- Service account và owner.
- Vendor/consultant và quyền tạm thời.
- Emergency account và lần sử dụng.
- Tài khoản không hoạt động hoặc không có manager.

### 13.2. Quy trình review

1. Trích xuất danh sách quyền từ hệ thống nguồn.
2. Xác định manager, process owner và data owner chịu trách nhiệm.
3. Gửi danh sách có đủ user, role, scope, last use và lý do.
4. Người review chọn retain, modify hoặc revoke.
5. Ghi lý do và phê duyệt.
6. IAM thực hiện thay đổi.
7. Kiểm tra kết quả và lưu bằng chứng.
8. Escalate các mục không được review đúng hạn.

### 13.3. Review theo rủi ro

Quyền admin, payment, bank master, posting period, user administration và dữ liệu nhạy cảm cần được review thường xuyên hơn quyền tra cứu thông thường. Tần suất phải theo policy, mức rủi ro và nghĩa vụ kiểm soát; không tự đặt một chu kỳ chung cho mọi role.

### 13.4. Không chỉ dựa vào last login

Người dùng ít đăng nhập vẫn có thể cần quyền theo chu kỳ như đóng kỳ hoặc kiểm kê. Ngược lại, tài khoản đăng nhập thường xuyên không chứng minh mọi quyền của nó đều cần thiết. Review phải dựa trên job role, nhiệm vụ và phê duyệt của owner.

## 14. Logging, monitoring và phát hiện bất thường

### 14.1. Sự kiện cần log

- Login thành công/thất bại.
- Cấp, sửa, thu hồi role.
- Thay đổi master nhạy cảm.
- Tạo/duyệt/post/reverse giao dịch trọng yếu.
- Dùng quyền đặc quyền hoặc break-glass.
- Đọc/xuất dữ liệu nhạy cảm nếu hệ thống hỗ trợ.
- Thay đổi service account, secret và certificate.
- Thay đổi cấu hình bảo mật và audit.

### 14.2. Nội dung log

Ghi actor, action, object, timestamp/timezone, source, result và correlation/reference ID khi có. Bảo vệ log khỏi sửa/xóa trái phép và kiểm soát quyền truy cập.

### 14.3. Alert bất thường

Ví dụ:

- Đăng nhập admin ngoài khung giờ dự kiến.
- Một user đột ngột nhận nhiều role nhạy cảm.
- Thay đổi bank detail ngay trước payment run.
- Dùng emergency account.
- Service account truy cập endpoint ngoài phạm vi.
- Nhiều lần đăng nhập thất bại hoặc nguồn truy cập lạ.
- Một user vừa tạo vừa duyệt giao dịch xung đột.

Alert cần owner, mức độ, playbook và quy trình điều tra; không chỉ gửi email rồi để đó.

## 15. Kiểm soát quyền trong vòng đời triển khai ERP

Phân quyền phải được xử lý từ thiết kế tới vận hành, không chỉ ở bước tạo user.

### 15.1. Discover và design

- Thu thập job role và process activity.
- Xác định data owner và sensitive data.
- Lập SoD matrix.
- Thiết kế role catalog và organizational scope.
- Xác định service account/integration identity.
- Định nghĩa approval và access review.

### 15.2. Build và test

- Cấu hình role theo thiết kế.
- Test positive access: chức năng cần dùng hoạt động.
- Test negative access: chức năng không được phép bị chặn.
- Test company/site/data scope.
- Test SoD conflict và workflow approval.
- Kiểm tra audit log.
- Kiểm tra service account chỉ truy cập đúng endpoint.

### 15.3. Cutover/go-live

- Đối soát danh sách user và role được cấp.
- Không migrate quyền cũ một cách tự động nếu chưa mapping.
- Kiểm tra tài khoản privileged và vendor.
- Xác nhận MFA/SSO và phương án break-glass.
- Thu hồi tài khoản tạm của dự án khi không còn nhu cầu.
- Có owner trực xử lý access issue trong ca đầu.

### 15.4. Operate

- JML và access request theo workflow.
- Recertification theo policy.
- Monitor sensitive access.
- Rà soát SoD và exception.
- Quản lý service account, secret và certificate.
- Cập nhật role catalog khi quy trình thay đổi.

## 16. Quy trình xử lý ngoại lệ SoD

Không phải mọi tổ chức đều có đủ nhân sự để tách mọi nhiệm vụ. Khi không thể tránh xung đột, cần xử lý ngoại lệ có kiểm soát.

### 16.1. Các bước

1. Xác định tổ hợp quyền xung đột và giao dịch có thể bị ảnh hưởng.
2. Giải thích lý do không thể tách nhiệm vụ.
3. Đánh giá khả năng gian lận/sai sót và mức độ tác động.
4. Thiết kế kiểm soát bù độc lập.
5. Chỉ định người review, tần suất và evidence.
6. Lấy phê duyệt đúng cấp.
7. Gán thời hạn và ngày review lại.
8. Theo dõi việc thực hiện kiểm soát bù.

### 16.2. Ví dụ kiểm soát bù

Một kế toán ở chi nhánh nhỏ phải nhập invoice và chuẩn bị payment proposal. Có thể không cho người này quyền phê duyệt payment; Treasury/Finance Manager ở cấp khác kiểm tra beneficiary, invoice và tổng tiền rồi phê duyệt độc lập. Báo cáo payment do người tạo lập được review sau mỗi đợt.

Kiểm soát bù phải thực sự độc lập và đủ kịp thời. Review sau nhiều tháng không phù hợp nếu giao dịch có thể gây thiệt hại ngay.

### 16.3. Khi nào không chấp nhận ngoại lệ

Không chấp nhận nếu:

- Không có người review độc lập.
- Không thể tạo log đủ để truy vết.
- Giao dịch có rủi ro cao và không có giới hạn.
- Người yêu cầu cũng là người phê duyệt ngoại lệ.
- Không có thời hạn hoặc owner.
- Vi phạm yêu cầu pháp lý/hợp đồng hoặc policy bắt buộc.

## 17. Tình huống thực tế: tài khoản dùng chung tại kho

Một kho đề nghị dùng chung tài khoản WH_RECEIVE cho toàn bộ nhân viên ca ngày và ca đêm vì thiết bị đầu cuối ít và người dùng thường đổi vị trí. Tài khoản hiện có quyền ghi nhận goods receipt và điều chỉnh số lượng.

### 17.1. Rủi ro

- Không biết cá nhân nào xác nhận receipt.
- Không truy được ai điều chỉnh số lượng.
- Khó điều tra giao dịch sai hoặc mất hàng.
- Người đã chuyển việc vẫn có thể biết mật khẩu.
- Không thể áp dụng SoD giữa người ghi nhận và người duyệt adjustment.
- Log không thể dùng làm bằng chứng trách nhiệm cá nhân.

### 17.2. Phương án ưu tiên

- Cấp named account cho từng nhân viên kho.
- Dùng role WH_RECEIVER chỉ cho phép ghi nhận receipt trong warehouse được phân công.
- Tạo role riêng WH_ADJUSTMENT_REQUEST để đề nghị điều chỉnh.
- Người có thẩm quyền khác duyệt adjustment.
- Dùng kiosk/terminal chung nhưng yêu cầu từng người đăng nhập bằng danh tính cá nhân.
- Cấu hình tự khóa phiên và đăng xuất khi đổi người.
- Kiểm tra log actor và source document.

### 17.3. Nếu hệ thống chưa hỗ trợ danh tính cá nhân

Chỉ xem xét ngoại lệ tạm thời sau khi Security, Warehouse Process Owner và control authority đánh giá. Có thể cần mã nhận diện cá nhân tại từng giao dịch, giám sát trực tiếp, báo cáo giao dịch theo ca và review độc lập. Ngoại lệ phải giới hạn quyền, thiết bị, thời hạn và có kế hoạch thay thế. Không cho tài khoản này thực hiện phê duyệt hoặc điều chỉnh nhạy cảm nếu không thể quy trách nhiệm.

### 17.4. Câu hỏi thảo luận

1. Vì sao tài khoản dùng chung làm giảm giá trị audit trail?
2. Tại sao thiết bị dùng chung không đồng nghĩa phải dùng chung danh tính?
3. Những quyền nào nên tách giữa receiver và inventory approver?
4. Ai phải phê duyệt ngoại lệ và ai chịu trách nhiệm thu hồi?
5. Bằng chứng nào cho thấy kiểm soát bù đang hoạt động?

## 18. Ví dụ thiết kế SoD cho Procure-to-Pay

### 18.1. Các chức năng

| Mã | Chức năng |
| --- | --- |
| F1 | Tạo/sửa supplier master |
| F2 | Thay đổi supplier bank detail |
| F3 | Tạo purchase order |
| F4 | Duyệt purchase order |
| F5 | Nhập supplier invoice |
| F6 | Duyệt invoice |
| F7 | Tạo payment proposal |
| F8 | Phê duyệt/phát hành payment |
| F9 | Đối chiếu bank statement |

### 18.2. Xung đột cần đánh giá

| Tổ hợp | Rủi ro | Kiểm soát đề xuất |
| --- | --- | --- |
| F1 + F2 + F8 | Tạo nhà cung cấp và chuyển tiền | Tách master maintenance khỏi payment approval |
| F3 + F4 | Tự tạo và tự duyệt PO | Approval độc lập theo hạn mức |
| F5 + F6 | Tự nhập và tự duyệt invoice | Maker-checker |
| F7 + F8 | Tự tạo và phát hành payment | Tách proposal maker và payment approver |
| F8 + F9 | Người phát hành payment tự đối chiếu | Independent bank reconciliation |

Ma trận này là điểm khởi đầu. Cần xét cả quyền gộp, quyền gián tiếp, workflow bypass, emergency access và khả năng một người kiểm soát nhiều bước qua các hệ thống khác nhau.

### 18.3. Bài tập

Một nhân viên có F1, F2, F5 và F7; quản lý đề nghị cấp thêm F8 vì thiếu người trong kỳ nghỉ. Hãy:

1. Xác định các xung đột và rủi ro.
2. Xem có thể cấp quyền tạm thời hay phải bố trí người khác.
3. Đề xuất kiểm soát bù nếu policy cho phép.
4. Xác định người phê duyệt và thời hạn.
5. Định nghĩa log/báo cáo để review sau payment run.

### 18.4. Tự đối chiếu

Không nên cấp F8 một cách tự động. F1/F2 kết hợp với F8 tạo rủi ro thay đổi beneficiary rồi phát hành payment. Ưu tiên phân công người phê duyệt độc lập. Nếu không thể, cần risk assessment và kiểm soát bù được control authority chấp thuận, giới hạn giao dịch, giám sát kịp thời và tự hết hạn.

## 19. Quản lý quyền trong môi trường và dữ liệu

### 19.1. Tách môi trường

Quyền production cần chặt hơn dev/test. Không mặc định người phát triển có quyền sửa production data. Quyền deploy, cấu hình, đọc dữ liệu thật và quản trị database cần được tách và phê duyệt.

### 19.2. Dữ liệu test

Ưu tiên dữ liệu giả lập hoặc masking. Nếu cần dữ liệu production để kiểm thử, phải có approval, mục đích, phạm vi, bảo vệ, thời hạn và quy trình xóa/hoàn trả.

### 19.3. Vendor support

Không cấp quyền production thường trực cho vendor nếu chỉ cần truy cập khi có incident. Dùng quyền tạm thời, MFA, session control, giới hạn thời gian và ghi log. Người nội bộ sponsor phải giám sát theo policy.

## 20. Chỉ số đo hiệu quả kiểm soát truy cập

| Chỉ số | Cách đo | Mục đích |
| --- | --- | --- |
| Excessive access | Số quyền vượt job profile | Phát hiện quyền thừa |
| Orphan accounts | Tài khoản không có owner | Làm sạch danh tính |
| Dormant accounts | Tài khoản không hoạt động theo policy | Giảm bề mặt tấn công |
| SoD violations | Số xung đột chưa xử lý | Theo dõi kiểm soát |
| Temporary access overdue | Quyền tạm đã hết hạn nhưng còn tồn tại | Kiểm soát thời hạn |
| Shared human accounts | Số tài khoản người dùng chung còn tồn tại | Theo dõi loại bỏ ngoại lệ |
| Privileged access review | Quyền admin đã được recertify | Kiểm soát đặc quyền |
| Service account ownership | Service account có owner/secret policy đầy đủ | Trách nhiệm kỹ thuật |
| Access request lead time | Thời gian từ request đến cấp quyền | Hiệu quả provisioning |
| Revocation time | Thời gian từ hiệu lực leaver đến thu hồi | Giảm rủi ro offboarding |
| Negative test pass rate | Kiểm thử chặn quyền trái phép đạt | Hiệu lực thiết kế |

Không đặt mục tiêu chỉ để giảm thời gian cấp quyền bằng cách bỏ phê duyệt. Tốc độ cần được cân bằng với rủi ro và tính đầy đủ của bằng chứng.

## 21. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Cấp role rộng để tiện hỗ trợ | Privilege creep và truy cập quá mức | Role catalog và least privilege |
| Dùng chung tài khoản nhân viên | Mất accountability và audit trail | Named account |
| Dùng human account cho interface | Automation phụ thuộc nhân viên | Service identity riêng |
| Cấp quyền theo người mẫu | Sao chép quyền thừa/xung đột | Thiết kế theo job role |
| Chỉ test positive access | Không phát hiện quyền quá rộng | Negative access test |
| Không giới hạn company/site | Lộ dữ liệu ngoài phạm vi | Organizational/data scope |
| Người tạo tự duyệt giao dịch | Vi phạm SoD | Maker-checker |
| Không thu hồi khi chuyển việc | Privilege creep | Mover process |
| Quên quyền vendor sau dự án | Truy cập tồn tại ngoài nhu cầu | Expiry và leaver review |
| Dùng break-glass hằng ngày | Mất kiểm soát đặc quyền | PAM và hậu kiểm |
| Secret lưu trong file/script | Rò rỉ credential | Vault và rotation |
| Access review chỉ dựa last login | Thu hồi nhầm hoặc giữ quyền thừa | Manager/process owner recertification |
| Ngoại lệ không có hạn | Rủi ro kéo dài | Owner, expiry và review |

## 22. Checklist nghiệm thu phân quyền và tài khoản

- [ ] Role catalog gắn với job role và process activity.
- [ ] Quyền được giới hạn theo chức năng, dữ liệu, tổ chức và thời gian.
- [ ] Default deny và need-to-know được áp dụng.
- [ ] Named account được cấp cho từng người dùng.
- [ ] Shared human account đã được loại bỏ hoặc có exception được duyệt và có hạn.
- [ ] Service account có owner, purpose, scope, secret và logging.
- [ ] Human account không được dùng cho automation.
- [ ] Privileged account được tách và quản lý qua PAM/kiểm soát tương đương.
- [ ] Emergency account có quy trình kích hoạt và hậu kiểm.
- [ ] SoD matrix được kiểm tra cả quyền trực tiếp và quyền gộp.
- [ ] Maker-checker hoạt động ở giao dịch nhạy cảm.
- [ ] Access request có business justification và approval.
- [ ] Joiner/Mover/Leaver có quy trình và bằng chứng.
- [ ] Quyền tạm thời tự hết hạn hoặc có lịch thu hồi.
- [ ] Vendor access có sponsor, MFA, giới hạn và session log.
- [ ] Access review/recertification có owner và lịch.
- [ ] Log truy cập và thay đổi quyền được bảo vệ.
- [ ] Positive và negative access test đạt.
- [ ] Ngoại lệ SoD/shared account có risk acceptance và compensating control.
- [ ] Quyền production, test và development được tách.

**Nguyên tắc cần nhớ:** mỗi người dùng nghiệp vụ cần danh tính riêng; mỗi danh tính chỉ có quyền tối thiểu theo nhiệm vụ, dữ liệu và thời hạn; các nhiệm vụ xung đột phải được tách hoặc có kiểm soát bù được phê duyệt. Service account là danh tính kỹ thuật riêng có owner và secret được quản lý, không phải tài khoản đăng nhập chung. Quyền phải được kiểm tra và thu hồi xuyên suốt vòng đời nhân sự và hệ thống.
