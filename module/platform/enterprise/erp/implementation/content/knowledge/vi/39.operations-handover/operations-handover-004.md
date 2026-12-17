# Chủ sở hữu ứng dụng, dữ liệu, hạ tầng và tài khoản quản trị

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Khi dự án chuyển sang vận hành, cần xác định rõ ai chịu trách nhiệm đối với từng ứng dụng, miền dữ liệu, thành phần hạ tầng và tài khoản có quyền cao.

Bàn giao vận hành không hoàn tất chỉ bằng việc chuyển tài liệu hoặc cấp quyền truy cập. Đội tiếp nhận phải biết ai quyết định thay đổi, ai chịu trách nhiệm chất lượng dữ liệu, ai quản lý nền tảng, ai được sử dụng quyền quản trị, ai giữ thông tin xác thực và ai phê duyệt việc sử dụng quyền đó.

Bài học hướng dẫn:
- Xác định chủ sở hữu ứng dụng, dịch vụ, quy trình, dữ liệu và hạ tầng.
- Phân biệt owner, operator, custodian, approver và người sử dụng.
- Thiết lập quyền sở hữu và kiểm soát tài khoản quản trị.
- Xây dựng RACI, danh mục tài sản và sổ đăng ký owner.
- Bàn giao trách nhiệm từ dự án/đối tác sang đội vận hành.
- Quản lý vòng đời quyền đặc quyền, tài khoản kỹ thuật và tài khoản khẩn cấp.
- Xác định cơ chế giám sát, rà soát, thay đổi và thu hồi quyền.
- Lập bằng chứng và sign-off để chứng minh trách nhiệm đã được tiếp nhận.

## 2. Vì sao phải xác định owner trước khi bàn giao?

ERP là hệ thống liên kết nhiều phòng ban và công nghệ. Một giao dịch bán hàng có thể đi qua Sales, kho, vận tải, AR, ngân hàng và GL. Một lỗi sai số dư có thể bắt nguồn từ dữ liệu chủ, mapping, interface, cấu hình hoặc quyền truy cập. Nếu không xác định owner, ticket dễ bị chuyển vòng quanh, thay đổi không được phê duyệt đúng thẩm quyền và sự cố kéo dài.

Việc xác định owner giúp:
- Có người chịu trách nhiệm cuối cùng cho từng dịch vụ hoặc miền dữ liệu.
- Phân biệt quyết định nghiệp vụ với thao tác kỹ thuật.
- Đảm bảo thay đổi có người đánh giá tác động và phê duyệt.
- Quản lý quyền đặc quyền theo nhu cầu và thời hạn.
- Xác định người chịu trách nhiệm về backup, restore, monitoring và recovery.
- Duy trì trách nhiệm khi nhân sự, đối tác hoặc cơ cấu tổ chức thay đổi.
- Hỗ trợ kiểm toán, điều tra sự cố và đánh giá rủi ro.

Một danh sách liên hệ không thay thế mô hình ownership. Danh sách liên hệ cho biết gọi ai; ownership xác định ai phải quyết định, chịu trách nhiệm và bảo đảm công việc được hoàn thành.

## 3. Phân biệt các vai trò sở hữu và thực thi

Các vai trò sau có thể do những người hoặc nhóm khác nhau đảm nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| Service Owner | Chịu trách nhiệm tổng thể về chất lượng, mức dịch vụ, rủi ro và ngân sách vận hành. |
| Application Owner | Chịu trách nhiệm vòng đời, chức năng, cấu hình, release và hỗ trợ của ứng dụng. |
| Business Process Owner | Chịu trách nhiệm quy trình, policy, kiểm soát và kết quả nghiệp vụ. |
| Data Owner | Chịu trách nhiệm định nghĩa, chất lượng, quyền sử dụng và chấp nhận rủi ro dữ liệu trong miền. |
| Data Steward | Quản lý metadata, quy tắc chất lượng, thuật ngữ và issue dữ liệu hằng ngày. |
| Data Custodian | Vận hành lưu trữ, database, backup, bảo vệ và xử lý kỹ thuật theo chỉ đạo. |
| Infrastructure/Platform Owner | Chịu trách nhiệm compute, storage, network, database platform, cloud và khả năng phục hồi. |
| Security/IAM Owner | Chịu trách nhiệm chính sách truy cập, định danh, đặc quyền, SoD và giám sát bảo mật. |
| Privileged Account Owner | Chịu trách nhiệm mục đích, phạm vi và danh sách người được phép dùng tài khoản đặc quyền. |
| Account Custodian | Quản lý vault/PAM, credential, rotation, checkout và log sử dụng. |
| Operator/Administrator | Thực hiện thao tác vận hành hoặc quản trị đã được cấp quyền và phê duyệt. |
| Approver | Phê duyệt truy cập, thay đổi hoặc ngoại lệ trong phạm vi thẩm quyền. |
| Vendor/Managed Service Provider | Thực hiện dịch vụ theo hợp đồng, SLA, quyền và phạm vi được phê duyệt. |

Không mặc định Application Owner cũng là Business Process Owner. IT có thể chịu trách nhiệm kỹ thuật của ứng dụng, còn Finance chịu trách nhiệm policy và kết quả kế toán. Tương tự, DBA có thể vận hành database nhưng không sở hữu ý nghĩa nghiệp vụ của dữ liệu lưu trong đó.

## 4. Nguyên tắc ownership

Mỗi dịch vụ, ứng dụng, miền dữ liệu, nền tảng và tài khoản đặc quyền cần có một owner chính được chỉ định. Có thể có nhiều người thực hiện hoặc tham vấn, nhưng trách nhiệm cuối cùng phải rõ.

Áp dụng các nguyên tắc:
1. **Một đối tượng, một accountable owner:** không để trách nhiệm cuối cùng bị chia đều.
2. **Có người thay thế:** owner chính và deputy phải được ghi trong sổ đăng ký.
3. **Owner theo vai trò:** chức danh/nhóm chịu trách nhiệm phải ổn định khi cá nhân thay đổi.
4. **Quyền theo nhiệm vụ:** quyền quản trị không tự phát sinh từ chức danh owner.
5. **Tách người làm và người duyệt:** áp dụng cho thay đổi rủi ro cao, dữ liệu tài chính và quyền đặc quyền.
6. **Có thời hạn:** quyền tạm thời, vendor access và emergency access phải hết hạn.
7. **Có bằng chứng:** quyết định và thao tác quan trọng phải truy vết được.
8. **Rà soát khi thay đổi:** tổ chức, hệ thống, hợp đồng hoặc phạm vi dữ liệu thay đổi thì owner phải được cập nhật.

Nếu một dịch vụ dùng chung nhiều pháp nhân, cần có Service Owner cấp tập đoàn và owner địa phương cho policy, dữ liệu hoặc nghĩa vụ riêng. Ranh giới quyết định phải được ghi trong governance.

## 5. Service Owner và Application Owner

**Service Owner** nhìn toàn bộ dịch vụ người dùng nhận được, bao gồm ứng dụng, hạ tầng, hỗ trợ, bảo mật, năng lực và nhà cung cấp. Người này chịu trách nhiệm đảm bảo có mô hình hỗ trợ và mức dịch vụ phù hợp.

**Application Owner** tập trung vào vòng đời ứng dụng:
- Xác định phạm vi chức năng và nhóm người dùng.
- Duy trì application inventory, version, license và dependency.
- Quản lý roadmap, release, patch và change.
- Phối hợp Process Owner khi thay đổi quy trình.
- Xác nhận yêu cầu hỗ trợ, test và acceptance.
- Quản lý defect, technical debt và vendor case.
- Bảo đảm tài liệu cấu hình, integration và runbook được cập nhật.
- Đánh giá tác động khi nâng cấp hoặc ngừng ứng dụng.

Với ERP, có thể có một Application Owner cho toàn bộ ERP suite và các Functional/Application Lead theo FI/CO, MM, SD, EWM hoặc các module trong scope. Mỗi ứng dụng tích hợp như WMS, TMS, e-invoice hoặc bank gateway cũng cần owner riêng.

## 6. Business Process Owner và quyền quyết định nghiệp vụ

Business Process Owner chịu trách nhiệm quy trình đầu-cuối, kể cả khi quy trình đi qua nhiều module và đơn vị.

Ví dụ:
- O2C Owner: đơn bán, credit, giao hàng, billing, AR và thu tiền.
- P2P Owner: mua hàng, nhận hàng, invoice matching, AP và payment.
- R2R Owner: journal, reconciliation, close và báo cáo.
- Inventory Owner: tồn kho, vị trí, lot/serial, điều chuyển và kiểm kê.
- Treasury Owner: ngân hàng, payment, cash position và bank reconciliation.

Process Owner quyết định policy, ngoại lệ nghiệp vụ và tiêu chí chấp nhận trong phạm vi được giao. Application Owner đánh giá khả năng hệ thống và cách triển khai. Security/Control Owner xác nhận kiểm soát. Không để IT tự quyết định thay đổi cách ghi nhận doanh thu, thuế, hạn mức tín dụng hoặc phê duyệt thanh toán chỉ vì có thể cấu hình được.

## 7. Data Owner, Data Steward và Data Custodian

Ba vai trò dữ liệu cần được phân biệt:

- **Data Owner:** chủ sở hữu nghiệp vụ của miền dữ liệu; quyết định định nghĩa, mục đích sử dụng, chất lượng, quyền chia sẻ và mức rủi ro chấp nhận.
- **Data Steward:** duy trì data dictionary, metadata, quality rule, issue log, reference data và phối hợp sửa lỗi.
- **Data Custodian:** thực hiện lưu trữ, backup, restore, database operation, encryption và biện pháp kỹ thuật.

Ví dụ với Business Partner:
- Procurement/Finance có thể là Data Owner của vendor master.
- Master Data Steward quản lý yêu cầu tạo/sửa, chuẩn hóa và kiểm tra trùng.
- SAP/Database Operations chịu trách nhiệm lưu trữ và sao lưu.
- Security/IAM kiểm soát quyền tạo, sửa, duyệt và export.

Data Owner không nhất thiết được cấp quyền sửa trực tiếp production. Người có quyền thao tác phải tuân thủ workflow, SoD và audit.

## 8. Xác định owner theo miền dữ liệu ERP

| Miền dữ liệu | Owner tham chiếu | Nội dung phải chịu trách nhiệm |
|---|---|---|
| Customer/Business Partner | Sales/Customer Master Owner | Định danh khách, địa chỉ, điều khoản, trạng thái và phân loại. |
| Vendor/Supplier | Procurement/Vendor Master Owner | Định danh NCC, tài khoản nhận tiền, điều khoản và trạng thái xác minh. |
| Material/Product | Product/Material Owner | Mã hàng, UOM, nhóm, trạng thái, thuộc tính và phân loại. |
| Pricing/Condition | Sales/Pricing Owner | Giá, chiết khấu, hiệu lực và quy tắc áp dụng. |
| Inventory | Inventory/Warehouse Owner | Tồn, lot/serial, location, status, ownership và valuation. |
| AR | Finance/AR Owner | Open item, customer, due date, amount và clearing. |
| AP | Finance/AP Owner | Vendor invoice, due date, payment status và clearing. |
| GL/Chart of Accounts | Finance Controller/GL Owner | Account, mapping, posting rule, period và reconciliation. |
| Fixed Assets | Fixed Asset Accounting Owner | Asset class, gross cost, depreciation và NBV. |
| Employee/Organization | HR Data Owner | Employee, position, organization và dữ liệu nhân sự. |
| Bank/Cash | Treasury Owner | Bank account, statement, receipt, payment và cash balance. |
| Reporting/KPI | KPI/Data Product Owner | Định nghĩa metric, grain, lineage, filter và quyền xem. |

Đây là mô hình tham chiếu; doanh nghiệp cần chỉ định owner theo tổ chức thực tế. Một miền dữ liệu có thể có steward theo từng pháp nhân hoặc site, nhưng định nghĩa chung và quy tắc chuẩn hóa phải có người chịu trách nhiệm.

## 9. Infrastructure và Platform Owner

Infrastructure/Platform Owner chịu trách nhiệm năng lực và độ tin cậy của nền tảng chạy ERP cùng các hệ thống tích hợp.

Phạm vi thường gồm:
- Compute, virtual machine, container và operating system.
- Database platform, storage, backup và replication.
- Network, DNS, firewall, load balancer và connectivity.
- Cloud subscription, landing zone, tenant và resource policy.
- Certificate, key infrastructure và secret integration.
- Monitoring, logging, alerting và capacity.
- Patch, vulnerability remediation và baseline hardening.
- Backup retention, restore, disaster recovery và continuity.
- Technical dependency và lifecycle của nền tảng.

Application Owner xác nhận yêu cầu ứng dụng và service level; Platform Owner quyết định cách vận hành hạ tầng theo kiến trúc và tiêu chuẩn. Database platform owner không tự quyết định thời điểm đóng kỳ kế toán hoặc thay đổi dữ liệu nghiệp vụ.

## 10. Phân chia ownership theo lớp kiến trúc

| Lớp | Owner chính | Phối hợp |
|---|---|---|
| Business process | Process Owner | Key User, Finance, Operations |
| ERP application/module | Application Owner | Functional Lead, Vendor |
| Integration/API/middleware | Integration Service Owner | Application Owner, Partner Owner |
| Data domain | Data Owner | Steward, Custodian, Security |
| Database platform | Database/Platform Owner | Application Owner, DBA |
| Compute/OS/Cloud | Infrastructure Owner | Security, Network, Vendor |
| Network/connectivity | Network Owner | Integration, Cloud, Partner |
| Identity/access | IAM/Security Owner | Application Owner, HR, Process Owner |
| Privileged access/PAM | PAM Owner | Security, Platform, Account Owner |
| Service desk/ITSM | Service Management Owner | L1/L2/L3, Process Owner |
| Reporting/data platform | Data Product Owner | Business KPI Owner, Data Engineering |

Một luồng giao dịch có thể phụ thuộc nhiều lớp. Mỗi lớp cần owner, nhưng một incident vẫn phải có Incident Manager hoặc Service Desk điều phối để người dùng không phải tự xác định đội nào chịu trách nhiệm.

## 11. Tài khoản quản trị là tài sản cần owner riêng

Tài khoản quản trị (privileged account) có thể thay đổi cấu hình, dữ liệu, quyền, dịch vụ hoặc hạ tầng với tác động lớn. Cần quản trị nó như một tài sản có chủ sở hữu, mục đích và vòng đời.

Các loại thường gặp:
- Tài khoản admin cá nhân của Basis, DBA, OS, Network hoặc Cloud.
- Tài khoản quản trị ứng dụng/ERP.
- Tài khoản quản trị tenant, subscription hoặc platform.
- Tài khoản service/integration có quyền cao.
- Tài khoản vendor/remote support.
- Tài khoản local built-in hoặc emergency/break-glass.
- Tài khoản kỹ thuật cho batch, scheduler, agent hoặc monitoring.

Không dùng chung một tài khoản admin cho nhiều người nếu nền tảng hỗ trợ định danh cá nhân. Nếu tài khoản built-in không thể thay thế, phải quản lý qua PAM/vault, checkout có phê duyệt, ghi session và xác định người sử dụng ở từng lần.

## 12. Phân biệt Privileged Account Owner, Custodian và User

| Vai trò | Câu hỏi phải trả lời |
|---|---|
| Privileged Account Owner | Tài khoản tồn tại để làm gì, phạm vi quyền nào cần thiết, ai đủ điều kiện sử dụng và khi nào phải thu hồi? |
| Account Custodian | Credential được lưu ở đâu, ai kiểm soát vault, rotation, checkout, session recording và alert? |
| Authorized User | Ai thực sự đăng nhập và thực hiện thao tác trong một phiên được phê duyệt? |
| Approver | Ai xác nhận nhu cầu, phạm vi, thời hạn và rủi ro của lần sử dụng? |
| Security/PAM Owner | Chính sách kỹ thuật và kiểm soát đặc quyền có được tuân thủ không? |

Owner không cần biết hoặc giữ mật khẩu. Custodian không được tự ý dùng tài khoản chỉ vì quản lý vault. Người sử dụng phải được định danh riêng và chịu trách nhiệm về thao tác của mình. Với quyền đặc biệt, cần có approver độc lập theo policy.

## 13. Sổ đăng ký tài khoản quản trị

Mỗi tài khoản đặc quyền cần một bản ghi inventory tối thiểu:

| Trường | Nội dung |
|---|---|
| Account ID | Tên định danh hoặc mã tham chiếu; không lưu secret. |
| Target system | ERP client, database, OS, cloud tenant, middleware hoặc network. |
| Account type | Named admin, built-in, service, vendor, emergency. |
| Privilege scope | Role, group, permission và phạm vi dữ liệu/hạ tầng. |
| Business/technical purpose | Lý do cần tài khoản. |
| Account Owner | Owner chính và deputy. |
| Custodian | Nhóm quản lý PAM/vault. |
| Authorized users | Người hoặc nhóm đủ điều kiện sử dụng. |
| Approver | Người duyệt cấp và sử dụng. |
| Authentication | MFA, certificate, key hoặc cơ chế tương ứng. |
| PAM/Vault reference | Vị trí quản lý credential, không phải mật khẩu. |
| Validity | Ngày cấp, hết hạn và review date. |
| Logging | Session recording, command log và audit source. |
| Last used | Thời điểm sử dụng gần nhất. |
| Status | Active, Disabled, Expired, Emergency-only. |
| Related CI/Service | Liên kết CMDB, change và service. |

Không ghi mật khẩu, private key, recovery code hoặc token vào spreadsheet inventory. Sổ đăng ký phải được bảo vệ theo classification và chỉ người có nhiệm vụ mới được truy cập.

## 14. Quy trình cấp tài khoản quản trị

Quy trình cấp quyền tham chiếu:

1. Người quản lý hoặc owner nêu nhu cầu, mục tiêu và thời hạn.
2. Account Owner xác nhận tài khoản và quyền thực sự cần thiết.
3. Manager/Process Owner phê duyệt nhiệm vụ.
4. Security/IAM kiểm tra SoD, xung đột và điều kiện bảo mật.
5. IAM/PAM cấp quyền theo least privilege, ưu tiên JIT nếu phù hợp.
6. Bật MFA, logging và session recording theo policy.
7. Ghi người dùng, thời gian, ticket/change ID và thời hạn.
8. Kiểm tra quyền sau cấp và xác nhận với owner.
9. Định kỳ rà soát; thu hồi khi hết nhu cầu.

Không cấp admin vĩnh viễn chỉ để thuận tiện xử lý ticket. Quyền nâng cao cần gắn với nhiệm vụ, hệ thống, phạm vi và thời hạn.

## 15. Sử dụng quyền đặc quyền và kiểm soát phiên

Trong mỗi lần sử dụng:
- Có ticket/incident/change hoặc lý do được phê duyệt.
- Xác thực bằng định danh cá nhân và MFA.
- Checkout credential qua PAM nếu cần.
- Chỉ thực hiện lệnh và thao tác trong phạm vi được duyệt.
- Ghi session, command, timestamp và target system.
- Không chia sẻ credential qua chat, email hoặc file.
- Không dùng admin account cho email, web browsing hoặc công việc văn phòng.
- Không tự phê duyệt thay đổi của chính mình.
- Hoàn tất thì logout, trả credential và đóng phiên.
- Reviewer kiểm tra log với thay đổi có rủi ro cao.

Nếu thao tác phát sinh ngoài phạm vi, dừng và xin phê duyệt bổ sung. Session log cần được bảo vệ khỏi sửa/xóa bởi chính người thực hiện.

## 16. Break-glass và truy cập khẩn cấp

Break-glass là cơ chế truy cập đặc quyền khi quy trình thông thường không thể đáp ứng sự cố nghiêm trọng. Nó không phải tài khoản dùng hằng ngày.

Kiểm soát tối thiểu:
- Có lý do và trigger rõ: mất dịch vụ xác thực, sự cố diện rộng hoặc nguy cơ an toàn.
- Credential được lưu trong vault có kiểm soát.
- MFA hoặc biện pháp thay thế được phê duyệt.
- Người sử dụng được định danh; nếu khẩn cấp không thể pre-approve thì phải có hậu kiểm độc lập trong thời hạn quy định.
- Session và thao tác được ghi lại.
- Thông báo tới Security/Operations Owner.
- Credential được rotate ngay sau sử dụng.
- Rà soát kết quả, lệnh đã chạy và tác động.
- Đóng quyền hoặc trả tài khoản về trạng thái emergency-only.

Không để break-glass password trong phong bì hoặc file không kiểm soát mà không có quy trình mở, giám sát và đổi secret. Mọi lần dùng phải có incident ID và hậu kiểm.

## 17. Service account, integration account và secret

Tài khoản dịch vụ thường được dùng bởi interface, scheduler, batch, monitoring hoặc ứng dụng kết nối. Chúng không phải tài khoản cá nhân và không nên dùng để đăng nhập tương tác.

Mỗi service account cần:
- Business/technical owner.
- Ứng dụng hoặc workload sử dụng.
- Danh sách permission tối thiểu.
- Hệ thống đích, endpoint và environment.
- Secret/certificate/key được lưu trong vault.
- Rotation/expiry và cảnh báo hết hạn.
- Log hoạt động và cách nhận diện workload.
- Dependency và kế hoạch thay đổi.
- Owner chịu trách nhiệm khi service ngừng hoặc account bị lộ.
- Ngày review và ngày retire.

Không dùng cùng credential giữa DEV, SIT, UAT và Production nếu có thể tách. Không nhúng secret trong source code, script, tài liệu hoặc pipeline log. Nếu cần quyền cao, phải có đánh giá riêng và không mặc định service account được miễn SoD.

## 18. Tài khoản vendor và truy cập từ xa

Đối tác triển khai hoặc nhà cung cấp hỗ trợ có thể cần truy cập ứng dụng, middleware hoặc hạ tầng. Quyền này phải được quản lý như quyền của nhân sự bên ngoài:

- Có sponsor nội bộ và owner chịu trách nhiệm.
- Tài khoản định danh cá nhân, không dùng chung account vendor.
- Phạm vi hệ thống, dữ liệu và thời hạn cụ thể.
- MFA, VPN/secure access và PAM theo policy.
- Chỉ mở trong support window hoặc change window được duyệt.
- Ghi session và lệnh thực hiện.
- Cấm truy cập dữ liệu ngoài phạm vi hợp đồng.
- Review khi đổi nhân sự hoặc thay hợp đồng.
- Thu hồi ngay khi hết nhiệm vụ, hết hợp đồng hoặc có sự cố.

Không để tài khoản vendor hoạt động vô thời hạn sau go-live. Owner nội bộ phải có khả năng mở case, giám sát và thu hồi quyền mà không phụ thuộc vào vendor.

## 19. Separation of Duties cho ownership và admin

Các xung đột cần đánh giá:
- Người yêu cầu quyền không tự phê duyệt quyền đó.
- Người tạo vendor không tự xác minh và duyệt tài khoản ngân hàng.
- Payment maker không tự approve payment.
- Developer không tự approve production deployment của chính mình.
- Người chạy migration không tự ký độc lập kết quả đối soát.
- PAM custodian không tự dùng credential chỉ vì có quyền vault.
- Người quản trị security không tự miễn kiểm soát cho chính mình.
- Account Owner không tự phê duyệt ngoại lệ nếu policy yêu cầu owner cấp cao hơn.

Nếu tổ chức nhỏ không thể tách hoàn toàn, phải có kiểm soát bù đắp như reviewer độc lập, dual approval, session recording, alert và hậu kiểm. Ghi nhận rủi ro còn lại cùng người chấp nhận.

## 20. RACI tham chiếu cho ownership và tài khoản đặc quyền

| Hoạt động | Service/App Owner | Process/Data Owner | Platform Owner | Security/IAM/PAM | Account Owner | Authorized Admin |
|---|---|---|---|---|---|---|
| Định nghĩa service scope | A/R | C | C | C | I | I |
| Phê duyệt policy nghiệp vụ | C | A/R | I | C | I | I |
| Xác nhận data definition/quality | I | A/R | C | C | I | I |
| Vận hành hạ tầng | C | I | A/R | C | I | R |
| Yêu cầu admin access | C | C | C | C | A/R | I |
| Cấp quyền/PAM | I | C | C | A/R | C | I |
| Sử dụng quyền admin | I | I | C | C | A | R |
| Review privileged account | C | C | C | R | A | I |
| Thu hồi quyền hết hạn | I | I | C | A/R | C | I |
| Chấp nhận bàn giao service/application | A/R | C | C | C | I | I |
| Chấp nhận bàn giao process/data | C | A/R | C | C | I | I |
| Chấp nhận bàn giao platform/infrastructure | C | I | A/R | C | I | I |
| Chấp nhận bàn giao security/privileged access | C | C | C | A/R | C | I |

RACI này là khung tham chiếu. Mỗi hoạt động có một Accountable cuối cùng; các dòng bàn giao được tách theo domain để người ký chỉ chịu trách nhiệm cho phạm vi mình quản lý.

## 21. Ownership Register và CMDB

Tổ chức cần một nơi được chỉ định để tra cứu owner và tài sản. Có thể dùng CMDB, service catalog hoặc ownership register liên kết với CMDB.

Trường dữ liệu tham chiếu:
- Service ID và Application/CI ID.
- Tên dịch vụ, mô tả, criticality và business impact.
- Service Owner, Application Owner và deputy.
- Process Owner và Data Owner liên quan.
- Platform/Infrastructure Owner.
- Security/IAM/PAM Owner.
- Support group L1/L2/L3 và vendor.
- Dependency map, interface và database.
- Environment, location và legal entity.
- SLA/SLO, support hours và escalation.
- Backup/DR classification.
- Admin account inventory reference.
- Runbook, architecture, contract và change links.
- Ngày review và trạng thái ownership.

CMDB không nên chứa password hoặc secret. Nó lưu tham chiếu và quan hệ tài sản; thông tin xác thực nằm trong vault được kiểm soát.

## 22. Ví dụ ownership cho một landscape ERP

| Thành phần | Owner | Nhóm thực hiện | Phối hợp |
|---|---|---|---|
| ERP Core | ERP Application Owner | ERP L2/Basis/Functional Support | Process Owners, Vendor |
| FI/CO | Finance Application Lead | Finance L2 | Finance Controller |
| MM/Procurement | Procurement Application Lead | Procurement L2 | Procurement Owner |
| SD/O2C | Sales Application Lead | Sales L2 | Sales/Credit Owner |
| WMS | Warehouse Application Owner | WMS Support | Inventory/Warehouse Owner |
| Integration Platform | Integration Service Owner | Integration L2/L3 | App Owners, Partner |
| Database | Database Platform Owner | DBA | ERP App Owner |
| Cloud/Compute/Network | Infrastructure Owner | Platform Operations | Security, Vendor |
| Customer/Vendor Master | Data Owner theo domain | Data Steward/Master Data Team | Sales/Procurement/Finance |
| AR/AP/GL | Finance Data Owner | Finance Operations | Controller |
| Privileged Access | Security/PAM Owner | IAM/PAM Operations | Account Owners, Platform |

Nếu ERP chạy trên nền tảng cloud do nhà cung cấp quản lý, phải phân biệt trách nhiệm nhà cung cấp và trách nhiệm khách hàng. Nhà cung cấp có thể quản lý hạ tầng vật lý, nhưng doanh nghiệp vẫn phải xác định owner cho cấu hình tenant, identity, dữ liệu, role và nghiệp vụ của mình.

## 23. Handover từ dự án sang vận hành

Bàn giao ownership nên diễn ra theo từng mốc:
1. **Discover:** lập danh mục service, application, data domain, infrastructure và privileged account.
2. **Assign:** chỉ định owner chính, deputy, operator, custodian và approver.
3. **Validate:** xác nhận owner hiểu phạm vi, quyền và nghĩa vụ.
4. **Transfer:** chuyển tài liệu, CMDB, runbook, ticket, contract và access process.
5. **Exercise:** đội nhận tự xử lý incident/change/access request trong môi trường phù hợp.
6. **Accept:** owner ký tiếp nhận; ghi ngoại lệ và action còn mở.
7. **Operate:** theo dõi chất lượng ownership và rà soát định kỳ.

Không đợi đến ngày cuối dự án mới tìm người nhận. Owner cần tham gia từ design, testing, cutover rehearsal và hypercare để hiểu các quyết định và rủi ro.

## 24. Gói bàn giao cho Application Owner

Gói bàn giao ứng dụng nên gồm:
- Service/application description, scope và user population.
- Kiến trúc, module, environment và dependency.
- Business Process Owner và Data Owner.
- Configuration baseline, release version và change calendar.
- Interface catalog, API/file/event contract và mapping.
- License, vendor contract, warranty và support entitlement.
- Incident/problem/known error và defect backlog.
- Monitoring dashboard, alert và support runbook.
- Test strategy, UAT sign-off và release evidence.
- Batch/job schedule và operational calendar.
- Access matrix, role catalog và privileged account references.
- SLA/SLO, capacity, backup/DR và service continuity.
- Tài liệu đào tạo và knowledge transfer evidence.

Application Owner xác nhận đã nhận đủ nội dung và biết ai chịu trách nhiệm cho dependency. Tài liệu chưa được phê duyệt phải được gắn trạng thái draft hoặc open action.

## 25. Gói bàn giao cho Data Owner

Data handover cần:
- Data domain inventory và source of truth.
- Business glossary, data dictionary và metadata.
- Data quality rules và threshold.
- Master data ownership và workflow tạo/sửa.
- Mapping source-target và lineage.
- Migration reconciliation và opening balance sign-off.
- Open data issue, exception và remediation owner.
- Retention, privacy, classification và sharing rules.
- Report/KPI definition và metric owner.
- Data access matrix và audit.
- Quy trình correction, deduplication và archival.
- Danh sách batch/interface cập nhật dữ liệu.

Data Owner phải hiểu dữ liệu được tạo ở đâu, thay đổi ở đâu, hệ thống nào là nguồn chủ và ai có quyền sửa. Không chuyển quyền sở hữu dữ liệu sang DBA chỉ vì dữ liệu nằm trong database do DBA quản lý.

## 26. Gói bàn giao cho Infrastructure/Platform Owner

Gói hạ tầng gồm:
- Architecture và dependency map.
- Inventory compute, OS, database, storage, network và cloud resources.
- Environment/tenant, region, network zone và endpoint.
- Capacity baseline, scaling rule và performance trend.
- Patch/vulnerability status và hardening baseline.
- Backup schedule, retention và restore evidence.
- DR plan, RTO/RPO và test result.
- Monitoring, alert, log source và on-call.
- Certificate, DNS, firewall và connectivity owner.
- Service account/secret references và rotation schedule.
- Vendor support, warranty và escalation.
- Known limitation, technical debt và lifecycle/EOL.
- Runbook và recovery sequence.

Không bàn giao chỉ bằng sơ đồ kiến trúc. Đội vận hành phải có quyền, công cụ và thực hành cần thiết để kiểm tra sức khỏe và khôi phục dịch vụ.

## 27. Gói bàn giao cho Security/IAM/PAM Owner

Bộ hồ sơ truy cập đặc quyền cần:
- Identity source và quy trình joiner/mover/leaver.
- Role catalog và access matrix.
- SoD rule, risk matrix và exception register.
- Danh sách privileged account và owner.
- PAM/vault configuration reference.
- MFA, JIT, checkout, session recording và alert policy.
- Service account, integration identity và secret rotation.
- Vendor access list và expiry.
- Break-glass procedure và hậu kiểm.
- Access review schedule và kết quả gần nhất.
- Audit retention, log access và incident contact.
- Quy trình thu hồi và xác nhận account disable.

Security Owner cần xác nhận tài khoản không rõ owner, quyền không còn dùng và credential tồn đọng đã được xử lý hoặc có action plan được chấp nhận.

## 28. Quy trình rà soát owner và quyền định kỳ

Rà soát cần theo rủi ro:
- Tài khoản admin và emergency: thường xuyên hơn tài khoản người dùng thông thường.
- Vendor/temporary access: theo thời hạn hợp đồng và từng engagement.
- Service account: theo chu kỳ và khi ứng dụng/dependency thay đổi.
- Data Owner và Application Owner: khi tổ chức, scope hoặc release thay đổi.
- Privileged role: sau thay đổi SoD, security incident hoặc audit finding.

Mỗi review cần:
1. Xuất danh sách từ nguồn inventory/PAM/IAM.
2. Gửi cho owner xác nhận người dùng, quyền, mục đích và thời hạn.
3. Đối chiếu với HR status, vendor roster và ticket/change.
4. Đánh dấu quyền không còn cần hoặc sai phạm vi.
5. Thu hồi/điều chỉnh theo workflow.
6. Xác nhận thay đổi đã có hiệu lực.
7. Lưu reviewer, ngày, kết quả và exception.

Không chỉ hỏi manager “có còn cần quyền không?” mà không cung cấp chi tiết account, system, role và last-used evidence.

## 29. Thay đổi owner khi nhân sự hoặc tổ chức thay đổi

Khi owner nghỉ việc, chuyển bộ phận hoặc thay đổi trách nhiệm:
- Manager chỉ định người kế nhiệm và deputy.
- Cập nhật service catalog/CMDB/ownership register.
- Chuyển open incident, problem, change và risk.
- Chuyển quyền phê duyệt và contact list.
- Rà soát admin account và quyền cá nhân.
- Thu hồi quyền của người cũ theo quy trình.
- Cập nhật vendor contact và escalation.
- Xác nhận người mới đã nhận tài liệu và hiểu nhiệm vụ.

Không để ownership trống trong thời gian tuyển người thay thế. Có thể chỉ định owner tạm thời với thời hạn và phạm vi rõ ràng.

## 30. Quản lý incident, change và release theo ownership

Ownership phải thể hiện trong ITSM:
- Incident có Service Owner, support group và Process/Data Owner khi cần quyết định nghiệp vụ.
- Problem có owner chịu trách nhiệm root cause và prevention.
- Change có requester, technical owner, business approver và implementation owner.
- Release có Application Owner, test evidence và rollback owner.
- Data correction có Data Owner phê duyệt và audit trail.
- Privileged access request có Account Owner, approver và PAM/IAM execution.
- Emergency change có hậu kiểm và xác nhận đúng thời hạn.

Không để operator tự quyết định thay đổi nghiệp vụ hoặc chấp nhận rủi ro ngoài thẩm quyền. ITSM cần định tuyến theo service/CI và domain thay vì phụ thuộc vào trí nhớ cá nhân.

## 31. KPI đo hiệu quả ownership và kiểm soát

Có thể theo dõi:
- Tỷ lệ service/application/CI có owner chính và deputy.
- Tỷ lệ data domain có owner, steward và quality rule.
- Tỷ lệ privileged account có owner và custodian.
- Số tài khoản đặc quyền không có owner hoặc không dùng quá hạn.
- Tỷ lệ access review hoàn tất đúng hạn.
- Thời gian thu hồi quyền khi nhân sự/vendor rời nhiệm vụ.
- Tỷ lệ change có owner và approver đúng.
- Tỷ lệ incident được route đúng nhóm ngay lần đầu.
- Tỷ lệ runbook/CMDB được cập nhật sau release.
- Số finding liên quan SoD hoặc shared account.
- Tỷ lệ service handover được ký đầy đủ.
- Tỷ lệ action handover quá hạn.

Ngưỡng mục tiêu phải được Service Owner và Security/Control Owner phê duyệt. Không tự coi 100% là mục tiêu thực tế cho mọi chỉ số nếu policy có ngoại lệ được kiểm soát; nhưng mọi ngoại lệ phải có owner và thời hạn.

## 32. Rủi ro thường gặp và biện pháp kiểm soát

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| Không có owner rõ | Ticket chuyển vòng, quyết định chậm. | Ownership register và deputy. |
| Owner bị nhầm với operator | Người thao tác tự quyết định ngoài thẩm quyền. | Tách accountable, execution và approval. |
| Data Owner bị gán cho DBA | Không ai chịu trách nhiệm định nghĩa/chất lượng nghiệp vụ. | Owner theo domain nghiệp vụ. |
| Tài khoản admin dùng chung | Không truy được người thực hiện. | Named admin, PAM và session recording. |
| Quyền admin vĩnh viễn | Tăng rủi ro lạm dụng và sai sót. | Least privilege, JIT, expiry và review. |
| Vendor account không hết hạn | Truy cập ngoài hợp đồng. | Sponsor, expiry và access review. |
| Service account không có owner | Secret hết hạn hoặc quyền dư thừa không ai xử lý. | Owner, custodian, rotation và dependency map. |
| Break-glass không hậu kiểm | Không kiểm soát được thao tác khẩn cấp. | Alert, session log, rotation và post-use review. |
| CMDB lỗi thời | Không biết dependency và người chịu trách nhiệm. | Review sau change/release. |
| Bàn giao chỉ có tài liệu | Đội nhận không thể tự vận hành. | Reverse shadowing và readiness assessment. |

## 33. Trình tự xác nhận ownership trước khi nhận vận hành

1. Lập danh mục service, application, data domain, CI, interface và privileged account.
2. Chỉ định owner chính, deputy, operator, custodian và approver.
3. Kiểm tra owner có thẩm quyền và thời gian thực hiện nhiệm vụ.
4. Xác nhận ranh giới giữa business, application, data, platform và security.
5. Đối chiếu tài khoản đặc quyền với PAM/IAM và danh sách nhân sự/vendor.
6. Thu hồi hoặc lập action cho account không rõ owner, quyền thừa và credential chưa quản lý.
7. Chạy thử incident, change, access request và recovery.
8. Xác nhận tài liệu, runbook, CMDB và contract.
9. Ghi ngoại lệ, owner và deadline.
10. Ký biên bản tiếp nhận theo từng domain và Service Owner.

Nếu một thành phần critical chưa có owner hoặc không có đội chịu trách nhiệm xử lý, cần ghi nhận là blocker của handover hoặc có quyết định rủi ro đúng thẩm quyền.

## 34. Mẫu Ownership Register và Admin Account Register

Mẫu ownership register:

~~~text
Service / CI ID:
Service name / description:
Business criticality:
Legal entity / site:
Application Owner:
Service Owner:
Business Process Owner:
Data Owner / Steward:
Infrastructure / Platform Owner:
Security / IAM / PAM Owner:
L1 / L2 / L3 support groups:
Vendor / contract:
Dependencies:
SLA / support hours:
Runbook / CMDB reference:
Primary owner / deputy:
Review date:
Handover status:
Open risk / action:
Acceptance sign-off:
~~~

Mẫu admin account register:

~~~text
Account ID / reference:
Target system / environment:
Account type:
Business / technical purpose:
Privilege scope:
Privileged Account Owner:
Account Custodian:
Authorized users:
Approver:
MFA / PAM / Vault reference:
JIT / expiry:
Session logging:
Last-used date:
Review date:
Status:
Related ticket / change:
Exception / risk owner:
~~~

Không ghi secret vào các mẫu này. Chỉ lưu reference tới PAM/vault và hồ sơ kiểm soát.

## 35. Checklist nghiệm thu ownership và bàn giao

- [ ] Mỗi service/application có owner chính và deputy.
- [ ] Mỗi process trọng yếu có Business Process Owner.
- [ ] Mỗi data domain có Data Owner và Steward.
- [ ] Infrastructure, database, network và cloud có owner.
- [ ] Integration/interface có owner và support contact.
- [ ] Security/IAM/PAM có owner và quy trình vận hành.
- [ ] Operator, custodian, approver và owner được phân biệt.
- [ ] Ownership register/CMDB có dependency và review date.
- [ ] Privileged account inventory có mục đích, owner, custodian và authorized users.
- [ ] Admin access có MFA, PAM/JIT, logging và expiry theo policy.
- [ ] Break-glass có trigger, alert, rotation và hậu kiểm.
- [ ] Service account có owner, secret vault, rotation và dependency.
- [ ] Vendor access có sponsor, thời hạn và quy trình thu hồi.
- [ ] SoD và maker-checker được rà soát.
- [ ] Quyền cũ của dự án/đối tác được thu hồi hoặc chuyển theo phê duyệt.
- [ ] Runbook, architecture, data mapping, contract và support matrix đã bàn giao.
- [ ] Đội nhận đã thực hành incident, change, access request và recovery.
- [ ] Backlog, warranty và exception có owner/deadline.
- [ ] Process, Data, Finance, Platform, Security và Service Owner ký phần trách nhiệm.
- [ ] Có lịch review ownership và privileged access sau bàn giao.

**Kết luận:** bàn giao vận hành chỉ bền vững khi từng dịch vụ, ứng dụng, miền dữ liệu, nền tảng và tài khoản đặc quyền có owner được chỉ định, phạm vi trách nhiệm rõ và người thực hiện có quyền phù hợp. Application Owner chịu trách nhiệm vòng đời ứng dụng; Process/Data Owner chịu trách nhiệm nghiệp vụ và dữ liệu; Infrastructure Owner chịu trách nhiệm nền tảng; Security/PAM và Privileged Account Owner kiểm soát quyền đặc quyền, credential và người sử dụng. Ownership register, RACI, admin account inventory, quy trình cấp/sử dụng/thu hồi quyền và bằng chứng reverse shadowing giúp đội nhận vận hành xử lý sự cố, thay đổi và truy cập theo đúng thẩm quyền sau khi dự án kết thúc.
