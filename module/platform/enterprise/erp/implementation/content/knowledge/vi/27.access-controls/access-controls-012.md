# Kiểm chứng việc thu hồi quyền tạm thời của đội triển khai sau khi bàn giao từng đơn vị

## 1. Vì sao phải kiểm chứng thu hồi quyền sau bàn giao?

Trong dự án ERP, đội triển khai thường được cấp quyền rộng hơn người dùng vận hành để cấu hình hệ thống, chuyển dữ liệu, sửa lỗi, kiểm thử, hỗ trợ cutover và xử lý sự cố. Các quyền này có thể bao gồm truy cập nhiều pháp nhân, plant, kho, sổ kế toán, môi trường, dữ liệu nhạy cảm, cấu hình tích hợp hoặc chức năng quản trị. Chúng cần thiết trong một khoảng thời gian nhất định, nhưng phải được thu hồi hoặc giới hạn lại khi đơn vị nghiệp vụ đã nhận bàn giao.

**Thu hồi quyền (access revocation)** là việc chấm dứt quyền truy cập hoặc quyền thực hiện thao tác đã cấp cho một danh tính. **Kiểm chứng thu hồi quyền** là hoạt động xác nhận bằng bằng chứng rằng quyền đã thực sự mất hiệu lực ở tất cả lớp liên quan, bao gồm hệ thống định danh, ERP, ứng dụng vệ tinh, nền tảng tích hợp, cơ sở dữ liệu, hạ tầng, phiên đăng nhập và thông tin xác thực.

Không thể kết luận đã thu hồi chỉ vì tài khoản bị xóa khỏi một nhóm hoặc ticket được chuyển sang trạng thái Done. Quyền có thể còn tồn tại qua nhóm lồng nhau, role được gán trực tiếp, tài khoản cục bộ, token chưa hết hạn, phiên đang hoạt động, tài khoản dùng chung, service account hoặc quyền truy cập từ xa. Ngược lại, xóa ngay một service account đang chạy interface có thể làm ngừng luồng nghiệp vụ sau bàn giao.

Do đó, việc thu hồi phải gắn với **bàn giao từng đơn vị**, kiểm kê quyền theo danh tính và phạm vi, xác định chủ sở hữu vận hành mới, thực hiện thu hồi có kiểm soát, kiểm thử quyền âm tính và lưu bằng chứng độc lập.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — kiểm chứng thu hồi là một điều kiện quan trọng của handover, go-live readiness, hypercare exit và chuyển giao trách nhiệm vận hành.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt thu hồi quyền, vô hiệu hóa tài khoản, chấm dứt phiên và xoay vòng thông tin xác thực.
2. Lập danh mục đầy đủ danh tính và quyền tạm thời của đội triển khai theo từng đơn vị.
3. Xác định thời điểm, phạm vi và người phê duyệt việc thu hồi sau bàn giao.
4. Kiểm tra quyền trực tiếp, quyền kế thừa, tài khoản cục bộ, token và truy cập từ xa.
5. Phân biệt tài khoản cá nhân với tài khoản dịch vụ để tránh gián đoạn tích hợp.
6. Thiết kế kiểm thử âm tính, bằng chứng audit và quy trình xử lý ngoại lệ.
7. Đưa ra kết luận bàn giao dựa trên kết quả xác minh thay vì chỉ dựa vào trạng thái ticket.

## 2. Phạm vi quyền tạm thời trong dự án ERP

Quyền tạm thời là quyền được cấp cho một cá nhân hoặc hệ thống để thực hiện nhiệm vụ dự án trong một khoảng thời gian, phạm vi và mục đích xác định. Quyền có thể được cấp cho nhân viên nội bộ, tư vấn viên, nhà thầu, đối tác triển khai hoặc tài khoản kỹ thuật.

### 2.1. Nhóm quyền thường gặp

| Nhóm | Ví dụ | Rủi ro nếu không thu hồi |
|---|---|---|
| ERP application | Cấu hình, tạo/sửa master, post chứng từ, mở kỳ | Thay đổi dữ liệu hoặc hạch toán sau bàn giao |
| Role administration | Tạo role, gán quyền, quản lý user | Tự cấp lại quyền hoặc mở rộng quyền khác |
| Data migration | Upload, sửa mapping, chạy lại batch | Sửa dữ liệu hoặc nạp lại dữ liệu ngoài kiểm soát |
| Database | Truy vấn trực tiếp, sửa bảng, quản trị schema | Truy cập dữ liệu nhạy cảm hoặc thay đổi ngoài ứng dụng |
| Integration platform | Sửa mapping, endpoint, queue, replay message | Gửi lại giao dịch, thay đổi luồng hoặc đọc payload |
| Infrastructure | Server, cloud console, OS, network, firewall | Thay đổi nền tảng hoặc truy cập dữ liệu hệ thống |
| Remote access | VPN, bastion, VDI, remote desktop | Duy trì đường vào môi trường doanh nghiệp |
| DevOps/development | Repository, CI/CD, deployment, artifact registry | Đưa mã hoặc cấu hình lên production |
| Reporting/data | BI workspace, data lake, export, shared folder | Tiếp tục xem hoặc tải dữ liệu nghiệp vụ |
| Security tools | PAM, secret vault, IAM, certificate management | Truy cập credential hoặc tự thay đổi quyền |
| Support tools | Ticketing, monitoring, log search, knowledge base | Xem dữ liệu sự cố hoặc thông tin nội bộ |
| Physical access | Phòng máy, khu vực kho, văn phòng hạn chế | Duy trì quyền vào địa điểm sau khi kết thúc nhiệm vụ |

### 2.2. Phân biệt các loại danh tính

- **Danh tính cá nhân (human identity):** gắn với một người cụ thể, có định danh duy nhất và quy trình offboarding.
- **Tài khoản quản trị (privileged account):** tài khoản hoặc role có quyền cao, thường phải qua PAM/JIT và audit.
- **Tài khoản nhà cung cấp (vendor identity):** danh tính của chuyên gia hoặc nhân sự bên ngoài, có sponsor nội bộ và ngày hết hạn.
- **Tài khoản dịch vụ (service account):** danh tính không tương tác trực tiếp, dùng cho ứng dụng hoặc tác vụ tự động.
- **Service principal/workload identity:** danh tính ứng dụng hoặc workload dùng để xác thực giữa hệ thống.
- **Tài khoản dùng chung (shared account):** thông tin đăng nhập được nhiều người biết hoặc sử dụng; cần xử lý riêng vì không truy được một cá nhân duy nhất.
- **Tài khoản khẩn cấp (break-glass):** tài khoản được giữ cho tình huống đặc biệt, có kiểm soát và giám sát tăng cường.

Không áp dụng cùng một thao tác cho mọi loại danh tính. Tài khoản cá nhân của tư vấn viên đã kết thúc nhiệm vụ thường cần disable/revoke; service account của interface cần chuyển owner, kiểm tra dependency và xoay credential trước khi vô hiệu hóa nếu còn được sử dụng hợp lệ.

## 3. Xác định ranh giới bàn giao theo từng đơn vị

Bàn giao ERP thường diễn ra theo wave hoặc theo đơn vị: pháp nhân, phòng ban, nhà máy, kho, trung tâm dịch vụ hoặc nhóm quy trình. Không nên đợi đến khi toàn dự án kết thúc mới rà soát mọi quyền một lần.

### 3.1. Định nghĩa một đơn vị bàn giao

Mỗi đơn vị cần được xác định rõ bằng:
- Mã pháp nhân hoặc tổ chức.
- Phòng ban, plant, kho hoặc phạm vi quy trình.
- Các module ERP và ứng dụng liên quan.
- Môi trường được sử dụng: production, test, support hoặc training.
- Chủ quy trình và người nhận bàn giao.
- Phạm vi dữ liệu và báo cáo.
- Ngày/giờ bàn giao có hiệu lực.
- Danh sách công việc còn mở và hỗ trợ sau bàn giao.

Ví dụ, đơn vị kho có thể nhận bàn giao quản lý receipt, putaway, picking và stock count trước đơn vị tài chính. Quyền của tư vấn kho phải được đánh giá theo wave kho, không mặc định giữ quyền trên mọi pháp nhân và mọi phân hệ tới ngày kết thúc dự án.

### 3.2. Sự kiện kích hoạt rà soát

Các sự kiện có thể kích hoạt:
- Chủ đơn vị ký biên bản nghiệm thu nghiệp vụ.
- Key user hoàn tất đào tạo và được xác nhận đủ năng lực vận hành.
- Runbook, cấu hình và dữ liệu được bàn giao.
- Support owner mới tiếp nhận ticket và escalation.
- Hypercare của đơn vị kết thúc.
- Nhà thầu hoặc cá nhân kết thúc hợp đồng/nhiệm vụ.
- Thay đổi phạm vi dự án làm quyền không còn cần thiết.

Bàn giao tài liệu không tự động có nghĩa là mọi quyền phải bị cắt ngay. Cần phân biệt quyền dự án đã hết nhu cầu, quyền hỗ trợ còn được phê duyệt và quyền vận hành được chuyển sang đội chịu trách nhiệm lâu dài.

### 3.3. Định nghĩa thời điểm hiệu lực

Mỗi đơn vị cần có:
- Handover effective date/time.
- Deadline thu hồi quyền dự án.
- Thời gian cho phép kiểm tra và xác nhận.
- Người có thẩm quyền chấp nhận ngoại lệ.
- Điều kiện kết thúc hỗ trợ tạm thời.

Không dùng ngày kết thúc dự án tổng thể để thay thế ngày bàn giao của từng đơn vị. Một chuyên gia có thể đã bàn giao kho nhưng vẫn đang hỗ trợ tài chính; quyền kho cần được thu hồi trong khi quyền hỗ trợ tài chính được giữ trong phạm vi riêng đã duyệt.

## 4. Nguyên tắc kiểm soát quyền sau bàn giao

### 4.1. Least privilege

Sau bàn giao, mỗi danh tính chỉ giữ quyền tối thiểu cần thiết cho nhiệm vụ còn lại. Nếu tư vấn viên chỉ cần đọc log tích hợp trong hai tuần hypercare, không nên giữ quyền sửa cấu hình, replay payment hoặc quản trị ERP.

### 4.2. Time-bound access

Quyền tạm thời phải có ngày bắt đầu, ngày hết hạn và owner. Ưu tiên cấp quyền theo yêu cầu từng phiên hoặc Just-in-Time (JIT) thay vì gán quyền admin kéo dài. Tự động hết hạn là một lớp kiểm soát; vẫn cần xác minh rằng quyền đã mất hiệu lực thực tế.

### 4.3. Separation of Duties (SoD)

Người có quyền thay đổi dữ liệu nhà cung cấp không nên đồng thời tự phê duyệt thay đổi tài khoản thanh toán. Người có quyền tạo payment batch không mặc nhiên được phê duyệt và phát hành. Sau bàn giao, cần rà lại xung đột quyền và các role còn sót của đội triển khai.

### 4.4. Revoke by scope

Thu hồi theo đơn vị, hệ thống, môi trường, pháp nhân và nhiệm vụ. Tránh một thao tác xóa toàn bộ quyền của một người nếu người đó còn trách nhiệm hỗ trợ được phê duyệt ở một đơn vị khác. Ngược lại, không giữ một role toàn cục chỉ vì còn một nhiệm vụ nhỏ ở một phân hệ.

### 4.5. Fail closed, preserve business continuity

Khi quyền dự án hết hạn, hệ thống phải từ chối truy cập ngoài phạm vi. Tuy nhiên, trước khi tắt service account hoặc certificate, phải xác định có interface, job hoặc integration nào phụ thuộc. Chuyển ownership và credential theo kế hoạch để tránh dừng giao dịch hợp lệ.

### 4.6. Evidence over assertion

Kết luận thu hồi cần dựa trên kết quả truy vấn quyền, trạng thái identity provider, session/token, kiểm thử đăng nhập và xác nhận của owner hệ thống. Email “đã xóa user” hoặc trạng thái ticket Done không đủ nếu chưa chứng minh quyền hiệu lực đã mất.

## 5. Lập danh mục quyền tạm thời trước bàn giao

Không thể thu hồi đầy đủ nếu không biết quyền đã được cấp ở đâu. Danh mục phải hợp nhất thông tin từ yêu cầu cấp quyền, IAM, ERP, hệ thống vệ tinh, PAM và hạ tầng.

### 5.1. Trường dữ liệu tối thiểu

| Trường | Nội dung |
|---|---|
| Access inventory ID | Mã dòng kiểm kê |
| Person/vendor | Cá nhân, công ty hoặc workload owner |
| Identity ID | UPN, username, employee/vendor ID hoặc service principal |
| Identity type | Human, privileged, service, shared, break-glass |
| Sponsor/manager | Người bảo trợ nội bộ |
| System/application | ERP, WMS, MES, CRM, bank gateway, cloud… |
| Environment | Production, test, development, training |
| Organization scope | Entity, company code, plant, warehouse, cost center |
| Role/group/permission | Quyền trực tiếp và quyền kế thừa |
| Privilege level | Read, write, approve, post, admin, deploy… |
| Grant source | IAM, local user, group, PAM, API key, certificate |
| Business purpose | Nhiệm vụ được phép thực hiện |
| Approved by | Người phê duyệt |
| Start/end time | Thời gian hiệu lực |
| Last used | Lần sử dụng gần nhất nếu hệ thống ghi nhận |
| Dependency | Job, interface, pipeline hoặc service phụ thuộc |
| Handover unit | Đơn vị mà quyền liên quan |
| Revocation action | Disable, remove role, revoke token, rotate secret… |
| Verification evidence | Kết quả kiểm tra sau thu hồi |
| Exception/expiry | Ngoại lệ, người duyệt và ngày hết hạn |

### 5.2. Nguồn kiểm kê

Đối chiếu ít nhất:
- Danh sách yêu cầu cấp quyền và ticket phê duyệt.
- Identity provider/SSO và nhóm directory.
- ERP user master, role assignment và authorization object.
- Tài khoản local của ứng dụng vệ tinh.
- PAM, vault, bastion, VPN và remote access.
- Database users, schema roles và credential.
- Integration platform, API gateway, queue và service principal.
- Cloud IAM, subscription/project roles và workload identity.
- Repository, CI/CD, deployment token và artifact registry.
- BI, data platform, file share, export workspace.
- Certificate, SSH key, personal access token và secret.
- Tài khoản physical access nếu thuộc phạm vi dự án.

Một danh sách user từ ERP không bao phủ quyền trên middleware, database, VPN hoặc cổng ngân hàng. Phải kiểm kê theo hệ thống và loại credential.

### 5.3. Tìm quyền không có ticket

So sánh quyền thực tế với danh sách cấp quyền đã duyệt để phát hiện:
- User hoặc role không có yêu cầu tương ứng.
- Quyền cấp trực tiếp ngoài workflow.
- Nhóm lồng nhau làm phát sinh quyền kế thừa.
- Tài khoản cục bộ không được đồng bộ với IAM.
- Tài khoản vendor dùng email khác với danh sách dự án.
- Quyền được giữ sau khi hợp đồng hoặc nhiệm vụ kết thúc.
- Token hoặc key không có owner rõ ràng.

Quyền không có hồ sơ phê duyệt phải được phân loại là ngoại lệ cần điều tra, không mặc định coi là quyền hợp lệ.

## 6. Phân loại quyết định sau bàn giao

Mỗi quyền cần được đưa vào một trong các quyết định có kiểm soát.

| Quyết định | Khi áp dụng | Kiểm soát |
|---|---|---|
| Revoke | Nhiệm vụ đã kết thúc, không còn lý do truy cập | Thu hồi ở mọi lớp và xác minh |
| Reduce | Còn nhiệm vụ nhưng quyền đang rộng hơn cần thiết | Thay bằng role nhỏ hơn, kiểm thử lại |
| Transfer | Chức năng/tài khoản cần tiếp tục nhưng owner đổi | Chuyển owner, secret, alert và runbook |
| Retain temporarily | Còn hỗ trợ hypercare có thời hạn | Scope, approver, expiry, monitoring |
| Convert to operational access | Cá nhân được chính thức nhận vai trò vận hành | Role mới theo job function và SoD |
| Investigate | Không rõ owner, mục đích hoặc dependency | Tạm hạn chế, xác minh và quyết định |
| Disable pending review | Có rủi ro cao hoặc quyền không hợp lệ | Disable theo incident procedure, đánh giá tác động |

Không giữ quyền chỉ vì “có thể cần sau này”. Nếu cần hỗ trợ phát sinh, có thể yêu cầu JIT access theo ticket với thời hạn và phạm vi rõ.

## 7. Workflow bàn giao và thu hồi theo từng đơn vị

### Bước 1 — Xác nhận phạm vi bàn giao

Chủ đơn vị xác nhận module, quy trình, dữ liệu, môi trường, người nhận và ngày hiệu lực. Ghi các phần chưa bàn giao và điều kiện hỗ trợ.

### Bước 2 — Chụp access baseline

Trích xuất danh tính và quyền đang hiệu lực trước khi thay đổi. Lưu thời điểm, nguồn truy vấn và phiên bản role/group. Baseline cho phép so sánh trước/sau.

### Bước 3 — Phân loại từng quyền

Gắn quyết định revoke, reduce, transfer, retain hoặc investigate. Mọi quyền giữ lại phải có mục đích, sponsor, approver và expiry.

### Bước 4 — Kiểm tra dependency

Xác định job, interface, integration, pipeline, báo cáo, certificate và vận hành đang dùng identity hoặc credential đó. Chuyển owner và kiểm thử trước khi vô hiệu hóa workload identity hợp lệ.

### Bước 5 — Thực hiện thu hồi

Gỡ group/role, disable identity, revoke session/token, thu hồi key/certificate, đóng remote access và xóa quyền local theo runbook. Thực hiện theo thứ tự được thiết kế để không để lại cửa truy cập phụ.

### Bước 6 — Kiểm chứng độc lập

Người thực hiện không tự là người duy nhất xác nhận. Security/IAM hoặc owner hệ thống kiểm tra trạng thái thực tế và chạy test âm tính.

### Bước 7 — Xử lý ngoại lệ

Quyền chưa thể thu hồi phải có biện pháp hạn chế bù, thời hạn và người chấp nhận rủi ro. Ngoại lệ quá hạn phải tự động cảnh báo/escalate.

### Bước 8 — Ký biên bản đơn vị

Chủ đơn vị, system owner và security/control owner xác nhận kết quả theo phạm vi. Ghi rõ ngoại lệ chưa đóng.

### Bước 9 — Theo dõi sau thu hồi

Theo dõi đăng nhập bị từ chối, token còn hoạt động, service dependency, queue lỗi và truy cập bất thường trong khoảng giám sát được phê duyệt.

## 8. RACI và trách nhiệm

| Hoạt động | Business unit owner | Project manager | IAM/Security | System owner | Vendor lead |
|---|---|---|---|---|---|
| Xác nhận đơn vị đã bàn giao | A/R | C | I | C | I |
| Cung cấp danh sách đội dự án | I | A/R | C | I | R |
| Kiểm kê quyền thực tế | C | C | A/R | R | C |
| Phân loại quyền còn cần | A | R | C | R | C |
| Phê duyệt ngoại lệ | A theo phạm vi | C | C | C | I |
| Thu hồi identity/role | I | C | A/R | R | I |
| Chuyển service account | C | C | C | A/R | R |
| Kiểm thử âm tính | C | I | A/R | R | I |
| Ký xác nhận kiểm soát | A | C | R | R | I |
| Theo dõi sau bàn giao | A | C | R | R | I |

Ký hiệu: A = chịu trách nhiệm cuối cùng; R = thực hiện; C = tham vấn; I = được thông báo. RACI phải được điều chỉnh theo mô hình quản trị doanh nghiệp, nhưng không được để người thuộc đội triển khai tự xác nhận toàn bộ việc thu hồi quyền của chính mình.

## 9. Thu hồi quyền trong ERP

ERP có thể có nhiều lớp phân quyền: user, role, profile, authorization object, company/plant scope, workflow approval và quyền quản trị. Xóa một role chính không bảo đảm người dùng đã mất mọi quyền.

### 9.1. Các lớp cần kiểm tra

- User status: active, locked, disabled, expired.
- Role trực tiếp và role được gán qua group.
- Composite/derived role hoặc role kế thừa.
- Quyền theo pháp nhân, company code, plant, storage location và ledger.
- Quyền tạo/sửa/post/approve/reverse.
- Quyền cấu hình, transport, workflow và user administration.
- Delegation, substitute và quyền phê duyệt thay.
- Session, refresh token và SSO grant.
- Tài khoản local hoặc tài khoản khẩn cấp.
- API user, communication user và integration user.

### 9.2. Kiểm tra effective access

Không chỉ so danh sách role. Cần tính quyền hiệu lực (effective access) sau khi áp dụng:
- Nhóm trực tiếp và nhóm lồng nhau.
- Role được gán gián tiếp.
- Authorization object và field value.
- Kế thừa từ tổ chức hoặc phạm vi mặc định.
- Delegated access và substitute.
- Quyền admin có thể tự cấp lại role.
- Session/token đã phát hành trước khi gỡ role.

Ví dụ, user bị gỡ role AP Approver trực tiếp nhưng vẫn nằm trong nhóm Finance-SuperUsers kế thừa quyền phê duyệt. Nếu chỉ xem role assignment trực tiếp, kiểm tra sẽ báo nhầm là đã thu hồi.

### 9.3. Kiểm tra theo đơn vị

Khi bàn giao VN01, cần kiểm tra user dự án không còn quyền của VN01. Nếu người đó vẫn hỗ trợ VN02, quyền VN02 phải là ngoại lệ riêng với scope và expiry cụ thể. Không giữ quyền toàn cục để phục vụ một đơn vị còn lại.

## 10. Thu hồi quyền trên ứng dụng vệ tinh và nền tảng tích hợp

ERP hiếm khi hoạt động độc lập. Tư vấn viên có thể còn quyền trong CRM, WMS, MES, ngân hàng, e-invoice, middleware hoặc công cụ quản trị.

### 10.1. Danh mục kiểm tra

| Hệ thống | Quyền cần rà |
|---|---|
| CRM | Admin, customer export, API access, role quản lý |
| E-commerce | Catalog/order admin, payment configuration, webhook secret |
| WMS | Warehouse admin, inventory adjustment, task override |
| MES | Production order override, recipe/BOM access, machine gateway |
| Bank gateway | Payment file upload, inquiry, certificate, release function |
| E-invoice/tax | Phát hành, hủy/điều chỉnh, ký số, API credential |
| Middleware/iPaaS | Mapping, endpoint, queue, replay, secret vault |
| API management | Client registration, scope, subscription, policy |
| BI/data platform | Workspace admin, query, export, data lake access |
| Ticketing/monitoring | Admin, log search, incident data, alert routing |

### 10.2. Replay và quyền xử lý giao dịch

Quyền replay message có thể tạo lại chứng từ, payment, receipt hoặc shipment. Sau bàn giao, chỉ đội vận hành được chỉ định mới nên có quyền này. Tư vấn viên còn hỗ trợ cần access tạm thời, giới hạn theo interface, môi trường và ticket; mọi replay phải có audit và kiểm tra idempotency.

### 10.3. Cổng ngân hàng và chứng thư

Thu hồi quyền người dùng trên ERP không tự thu hồi certificate, token hoặc quyền trên cổng ngân hàng. Cần xác minh certificate, key pair, payment channel user và quyền phát hành. Nếu credential được dùng bởi service account hợp lệ, chuyển owner và rotate theo kế hoạch; nếu thuộc cá nhân/nhà thầu, revoke khi không còn nhu cầu.

## 11. Thu hồi quyền hạ tầng, dữ liệu và công cụ phát triển

### 11.1. Hạ tầng và truy cập từ xa

Kiểm tra:
- VPN, zero-trust access, VDI và remote desktop.
- Bastion/jump host và SSH key.
- OS local administrator/root.
- Cloud IAM role, subscription/project, Kubernetes RBAC nếu có.
- Firewall rule, network allowlist và temporary tunnel.
- Database account, connection string và credential.
- Backup/restore console và disaster recovery access.

Một user đã bị disable trong SSO vẫn có thể còn SSH key, local account hoặc credential database. Cần kiểm tra từng cơ chế xác thực.

### 11.2. Repository và CI/CD

Kiểm tra:
- Organization/team membership.
- Repository collaborator và deploy key.
- Personal access token.
- CI/CD variable, runner, deployment permission.
- Artifact registry và package publishing.
- Cloud deployment role.
- Signing key và certificate dùng phát hành.
- Webhook và integration token.

Không chỉ remove người khỏi project group nếu họ còn deploy key hoặc token cá nhân có quyền ghi.

### 11.3. Dữ liệu và bản sao

Rà quyền đọc/xuất dữ liệu ở BI, data lake, file share, shared drive, migration staging và thư mục chuyển giao. Việc thu hồi truy cập hệ thống không tự xóa file đã tải xuống. Cần tuân thủ chính sách lưu trữ, bảo mật và nghĩa vụ hợp đồng; xác nhận việc bàn giao hoặc xử lý bản sao theo quy trình được phê duyệt, không tự ý xóa bằng chứng cần lưu.

## 12. Session, token, secret và credential

Gỡ role có thể không làm mất hiệu lực ngay phiên đăng nhập hoặc token đã cấp. Đây là một trong những nguyên nhân khiến người dùng vẫn truy cập được sau khi ticket thu hồi đã hoàn tất.

### 12.1. Những thứ cần kiểm tra

- SSO session và refresh token.
- OAuth access/refresh token.
- API key và client secret.
- Personal access token.
- SSH key và certificate.
- Database password và connection credential.
- VPN certificate/profile.
- Webhook secret và signing key.
- Mobile session hoặc trusted device.
- Credential lưu trong vault, pipeline hoặc script.

### 12.2. Quy trình thu hồi credential

1. Xác định credential thuộc cá nhân, ứng dụng hay workload.
2. Xác định dependency và owner mới.
3. Thu hồi token/session của cá nhân theo chính sách.
4. Revoke key/certificate không còn hợp lệ.
5. Rotate secret dùng chung hoặc đã được đội dự án biết.
6. Cập nhật secret mới cho workload hợp lệ.
7. Kiểm thử luồng nghiệp vụ và giám sát lỗi xác thực.
8. Xác nhận credential cũ không còn dùng được.

Không rotate secret của service account khi chưa biết ứng dụng phụ thuộc; cũng không để secret cũ tiếp tục có hiệu lực chỉ vì chưa sắp xếp được lịch chuyển đổi. Cần một kế hoạch có owner, thời hạn và biện pháp hạn chế trong thời gian chuyển tiếp.

## 13. Service account và workload identity

Tài khoản dịch vụ không gắn với một người dùng thông thường. Nó có thể vận hành interface ERP–WMS, batch thanh toán, đồng bộ CRM, báo cáo hoặc job nền.

### 13.1. Không xóa mù quáng

Trước khi disable:
- Xác định owner nghiệp vụ và owner kỹ thuật.
- Tìm job, integration, API client, queue consumer và schedule phụ thuộc.
- Kiểm tra lần sử dụng gần nhất và log xác thực.
- Xác định quyền cần giữ cho workload sau bàn giao.
- Chuyển ownership, vault access, alert và runbook.
- Tạo credential mới hoặc rotate theo quy trình.
- Kiểm thử trong môi trường phù hợp và có kế hoạch rollback.

### 13.2. Chuyển giao service account

Một service account cần có:
- Tên thể hiện mục đích và owner.
- Application/workload owner.
- Business owner.
- Danh sách permission và resource scope.
- Credential location, rotation policy và expiry nếu có.
- Dependency map.
- Monitoring/alert và support group.
- Runbook khi credential hết hạn hoặc service lỗi.
- Người chịu trách nhiệm phê duyệt quyền.

### 13.3. Kiểm chứng sau chuyển giao

Xác nhận workload vẫn hoạt động bằng credential mới, không còn phụ thuộc credential cá nhân hoặc secret của vendor. Sau khi chuyển, revoke credential cũ và kiểm tra log xác thực để xác nhận không còn sử dụng.

Nếu service account không còn cần thiết, disable theo change window, theo dõi job và queue, sau đó xóa theo retention/decommission policy.

## 14. Tài khoản dùng chung và tài khoản khẩn cấp

### 14.1. Shared account

Tài khoản dùng chung làm giảm khả năng quy trách nhiệm. Khi đội triển khai bàn giao:
- Xác định tất cả người đã biết hoặc sử dụng credential.
- Chuyển sang named account nếu hệ thống hỗ trợ.
- Rotate password/secret.
- Thu hồi session và trusted device.
- Kiểm tra log sau thời điểm rotate.
- Lưu người chịu trách nhiệm mới và quy trình checkout credential.

Không chỉ đổi password mà bỏ qua API key hoặc session đang hoạt động.

### 14.2. Break-glass account

Tài khoản khẩn cấp có thể được giữ sau dự án, nhưng phải:
- Có owner vận hành rõ.
- Bảo quản credential trong vault.
- Giới hạn người có thể checkout.
- Yêu cầu approval hoặc notification theo chính sách.
- Ghi log mọi lần sử dụng.
- Kiểm tra sau mỗi lần kích hoạt.
- Rà soát định kỳ và kiểm thử khả năng truy cập theo kế hoạch.

Không để tư vấn viên giữ riêng credential break-glass hoặc quyền phục hồi không được doanh nghiệp kiểm soát.

## 15. Kiểm chứng thu hồi quyền bằng bằng chứng

Kiểm chứng nên kết hợp ba loại bằng chứng: cấu hình quyền, trạng thái xác thực và kiểm thử hành vi.

### 15.1. Bằng chứng cấu hình

- Danh sách user/group/role trước và sau.
- Trạng thái account disabled/expired.
- Effective permission report.
- Danh sách token/session/certificate đã revoke.
- Kết quả rà quyền local, database, cloud và remote access.
- Danh sách ngoại lệ được phê duyệt.

### 15.2. Bằng chứng hành vi

- Thử đăng nhập bằng danh tính dự án đã thu hồi.
- Thử truy cập endpoint hoặc ứng dụng trong phạm vi đã bàn giao.
- Thử thực hiện thao tác nhạy cảm bằng quyền cũ trong test plan được phê duyệt.
- Xác nhận token cũ bị từ chối.
- Xác nhận session cũ không thể tiếp tục truy cập sau khi revoke theo chính sách.
- Xác nhận không còn quyền qua nhóm kế thừa hoặc tài khoản phụ.

Thử nghiệm phải an toàn, có phê duyệt và không tạo giao dịch tài chính hoặc thay đổi dữ liệu production. Có thể dùng thao tác đọc hoặc endpoint kiểm tra quyền; nếu cần thử quyền post/approve, dùng môi trường test hoặc cơ chế dry-run.

### 15.3. Bằng chứng độc lập

Người kiểm tra cần độc lập hợp lý với người thực hiện thay đổi. Ví dụ, IAM thực hiện revoke, system owner xác nhận effective access, security/control owner review bằng chứng và business owner xác nhận không còn nhu cầu dự án.

### 15.4. Mẫu biên bản kiểm chứng

| Trường | Nội dung |
|---|---|
| Handover ID | Mã bàn giao đơn vị |
| Unit/scope | Pháp nhân, phòng ban, plant/kho |
| Effective time | Ngày giờ bàn giao |
| Identity | Danh tính được rà soát |
| System/environment | Hệ thống và môi trường |
| Old entitlement | Quyền trước thu hồi |
| Action | Revoke, reduce, transfer, retain |
| Performed by/time | Người thực hiện và thời gian |
| Verification method | Query, effective access, negative test |
| Result | Pass, fail, pending, exception |
| Evidence reference | Ticket, report, log, test ID |
| Reviewer | Người kiểm tra |
| Exception/expiry | Ngoại lệ và ngày hết hạn |
| Sign-off | Owner và approver |

Không đưa password, token hoặc secret vào biên bản. Chỉ lưu reference an toàn tới nơi quản lý credential.

## 16. Kiểm thử âm tính sau thu hồi

Kiểm thử âm tính chứng minh danh tính cũ không còn thực hiện được thao tác đã bị thu hồi. Một số trường hợp cần kiểm tra riêng vì có thể bị bỏ sót khi rà role.

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| ACC-REV-01 | Tư vấn viên đăng nhập ERP bằng tài khoản cũ | Bị từ chối hoặc account disabled |
| ACC-REV-02 | User bị gỡ role trực tiếp nhưng còn group kế thừa | Effective access không còn quyền dự án |
| ACC-REV-03 | Dùng session đã đăng nhập trước khi revoke | Session bị vô hiệu theo chính sách |
| ACC-REV-04 | Dùng refresh token cũ | Token bị từ chối |
| ACC-REV-05 | Gọi API bằng client secret cũ | Authentication bị từ chối |
| ACC-REV-06 | Dùng SSH key của vendor | Không xác thực được |
| ACC-REV-07 | Truy cập VPN/bastion | Không còn quyền vào môi trường |
| ACC-REV-08 | Truy cập database bằng credential cũ | Login bị từ chối |
| ACC-REV-09 | Gọi chức năng admin bằng role còn sót | Authorization bị từ chối |
| ACC-REV-10 | Truy cập WMS/MES của đơn vị đã bàn giao | Không còn quyền thuộc scope đó |
| ACC-REV-11 | Truy cập đơn vị khác còn được hỗ trợ | Chỉ quyền ngoại lệ đã duyệt còn hiệu lực |
| ACC-REV-12 | Service account đã chuyển owner | Workload chạy bằng credential mới; credential cũ không còn dùng |
| ACC-REV-13 | Replay queue bằng danh tính vendor cũ | Bị từ chối |
| ACC-REV-14 | Truy cập BI/export workspace | Không thể xem/tải dữ liệu thuộc scope đã thu hồi |
| ACC-REV-15 | Token hoặc key cũ xuất hiện trong pipeline | Không còn được chấp nhận |
| ACC-REV-16 | Tài khoản shared sau rotate | Credential cũ không xác thực được |

Test phải lưu identity, thời điểm, endpoint/resource, expected result, actual result, correlation ID và người xác nhận. Không thử trên production bằng thao tác có thể post, thanh toán, xuất kho hoặc thay đổi cấu hình.

## 17. Xử lý ngoại lệ và quyền hỗ trợ còn lại

Không phải mọi quyền của đội triển khai đều có thể thu hồi ngay cùng một thời điểm. Có thể còn hypercare, lỗi cần nhà cung cấp phân tích hoặc hoạt động hỗ trợ có thời hạn. Ngoại lệ phải được quản lý rõ ràng.

### 17.1. Điều kiện của một ngoại lệ hợp lệ

Mỗi ngoại lệ phải có:
- Identity cụ thể.
- Hệ thống, môi trường và đơn vị được phép truy cập.
- Role/permission chính xác.
- Nhiệm vụ và lý do kinh doanh.
- Người bảo trợ nội bộ và approver.
- Ngày bắt đầu và ngày hết hạn.
- Khung giờ hoặc điều kiện JIT nếu áp dụng.
- Monitoring/audit tăng cường.
- Điều kiện thu hồi sớm.
- Người chịu trách nhiệm xác nhận đóng.

### 17.2. Biện pháp hạn chế bù

Nếu cần giữ quyền hỗ trợ:
- Chỉ cấp read-only khi có thể.
- Hạn chế theo pháp nhân/plant/module.
- Không cấp user administration hoặc role assignment nếu không cần.
- Yêu cầu ticket và approval cho từng phiên.
- Dùng PAM/JIT, session recording và MFA theo chính sách.
- Cảnh báo khi truy cập ngoài giờ hoặc ngoài phạm vi.
- Rà soát định kỳ và tự động nhắc trước expiry.

### 17.3. Ngoại lệ quá hạn

Nếu tới expiry mà chưa gia hạn:
- Tự động disable hoặc chuyển sang trạng thái cần phê duyệt lại theo thiết kế.
- Cảnh báo sponsor và owner.
- Không gia hạn chỉ bằng email không có approval record.
- Ghi nhận mọi lần gia hạn và lý do.
- Escalate nếu quyền còn hoạt động sau thời hạn.

Không biến quyền tạm thành quyền vĩnh viễn qua các lần gia hạn không có review.

## 18. Xử lý lỗi khi thu hồi

| Vấn đề | Nguyên nhân có thể | Hành động |
|---|---|---|
| Account disabled nhưng vẫn truy cập | Session/token còn hiệu lực hoặc local account | Revoke session/token và kiểm tra local identity |
| Role đã gỡ nhưng quyền còn | Nested group, inherited role hoặc direct grant | Tính lại effective access và rà mọi nguồn gán |
| Tư vấn viên dùng tài khoản khác | Duplicate identity, vendor alias hoặc shared account | Tìm theo person/vendor ID và sponsor |
| API vẫn hoạt động | Client secret, certificate hoặc service principal chưa revoke | Kiểm tra credential và rotate/revoke |
| SSH vẫn vào được | Key còn trong authorized_keys hoặc bastion | Thu hồi key và local account |
| Integration ngừng chạy | Disable nhầm service account | Khôi phục theo change/incident, chuyển ownership và credential đúng |
| Không có bằng chứng | Log retention hoặc inventory thiếu | Mở exception, bổ sung audit và không ký pass |
| Role được cấp lại sau thu hồi | Admin còn quyền tự gán hoặc workflow sai | Rà quyền admin, approval và alert thay đổi |
| Tài khoản không xác định owner | Shadow IT hoặc tài khoản cũ | Cô lập theo quy trình, điều tra owner/dependency |
| Quyền ở đơn vị khác bị mất | Thu hồi theo user toàn cục thay vì scope | Khôi phục đúng ngoại lệ và sửa quy trình wave |

Nếu thao tác thu hồi làm gián đoạn một luồng sản xuất hoặc tài chính, xử lý theo incident management. Không cấp lại quyền admin rộng chỉ để khắc phục nhanh; cấp quyền tối thiểu, thời hạn ngắn và có giám sát.

## 19. Giám sát sau thu hồi

Ngay sau khi revoke, cần theo dõi trong khoảng thời gian phù hợp với mức độ rủi ro và chính sách tổ chức:
- Login attempt bị từ chối của danh tính đã thu hồi.
- Token hoặc certificate cũ tiếp tục được sử dụng.
- Thay đổi role/group sau bàn giao.
- Credential được tạo mới hoặc gán lại ngoài workflow.
- Service account lỗi xác thực sau chuyển giao.
- Queue backlog, job failure hoặc integration outage.
- Truy cập dữ liệu/export bất thường.
- Kết nối từ VPN, bastion hoặc địa chỉ vendor không còn được phê duyệt.

Một login attempt bị từ chối có thể là dấu hiệu người dùng chưa cập nhật credential, nhưng cũng có thể là nỗ lực truy cập trái phép. Cần đối chiếu ticket, thời điểm và người dùng; không tự động kết luận gian lận chỉ từ một log đơn lẻ.

## 20. Chỉ số quản trị thu hồi quyền

| Chỉ số | Công thức/cách đo | Ý nghĩa |
|---|---|---|
| Revocation coverage | Số entitlement đã xử lý / tổng entitlement cần quyết định | Mức bao phủ |
| Verified revocation rate | Số entitlement revoke đã kiểm chứng / tổng entitlement revoke | Chất lượng xác minh |
| Overdue temporary access | Số quyền tạm đã quá hạn nhưng còn active | Rủi ro tồn dư |
| Orphan identity count | Số danh tính không có owner/sponsor | Quyền không được quản trị |
| Privileged access residue | Số quyền admin dự án còn tồn tại sau bàn giao | Rủi ro cao |
| Exception aging | Số ngày ngoại lệ còn mở | Mức độ tồn đọng |
| Service account ownership coverage | Tỷ lệ service account có owner và runbook | Khả năng vận hành |
| Credential rotation completion | Tỷ lệ credential cần rotate đã hoàn tất | Giảm rủi ro credential cũ |
| Negative test pass rate | Số test âm tính đạt / tổng test âm tính | Hiệu quả kiểm chứng |
| Regrant incident count | Số lần quyền bị cấp lại ngoài phê duyệt | Hiệu quả governance |

Mỗi KPI phải có scope, mẫu số, thời điểm chụp, nguồn dữ liệu và owner. Không báo cáo 100% thu hồi nếu chỉ đếm ticket Done mà chưa có bằng chứng effective access và negative test.

## 21. Tình huống thực hành: bàn giao theo wave cho ba đơn vị

**Bối cảnh giả định:** Doanh nghiệp triển khai ERP theo ba wave: tài chính VN01, kho PL1 và mua hàng VN02. Đội triển khai gồm hai tư vấn viên ERP, một kỹ sư tích hợp và một quản trị viên hạ tầng. Các tài khoản đều là danh tính giả lập trong môi trường đào tạo.

- Tư vấn viên A có quyền cấu hình GL/AP tại VN01 và VN02.
- Tư vấn viên B có quyền WMS admin tại PL1 và quyền đọc dữ liệu kho VN02.
- Kỹ sư tích hợp dùng service principal INT-DEPLOY để sửa mapping và replay message; một workload identity INT-RUNTIME chạy interface ERP–WMS.
- Quản trị viên hạ tầng có quyền VPN, bastion và cloud admin tạm thời.
- Tài chính VN01 đã ký bàn giao; kho PL1 đã ký bàn giao; mua hàng VN02 còn trong hypercare thêm hai tuần.
- Đội vận hành nội bộ đã nhận runbook và chịu trách nhiệm các interface production.

### 21.1. Yêu cầu xử lý

1. Xác định quyền nào phải thu hồi ngay sau bàn giao VN01 và PL1.
2. Quyền nào có thể giữ cho VN02 trong hai tuần và cần điều kiện gì?
3. Phân biệt INT-DEPLOY và INT-RUNTIME; quyền nào cần thu hồi, quyền nào phải chuyển owner?
4. Nêu cách kiểm tra quyền kế thừa, token, session, VPN và bastion.
5. Thiết kế test âm tính cho A, B và quản trị viên hạ tầng.
6. Xác định bằng chứng cần có trước khi chủ đơn vị ký hoàn tất.
7. Nếu INT-RUNTIME ngừng chạy sau khi chuyển credential, đội vận hành cần xử lý thế nào?

### 21.2. Gợi ý đáp án tự đối chiếu

- Tư vấn viên A phải mất quyền cấu hình GL/AP và quyền trên VN01 sau bàn giao. Nếu A còn hỗ trợ VN02, chỉ giữ scope VN02 theo ticket, role tối thiểu và expiry hai tuần; không giữ role toàn cục.
- Tư vấn viên B phải mất WMS admin và quyền dữ liệu kho PL1. Quyền đọc VN02 chỉ được giữ nếu thuộc nhiệm vụ hypercare đã duyệt, giới hạn read-only và có ngày hết hạn.
- INT-DEPLOY là danh tính phục vụ công việc triển khai; thu hồi quyền sửa mapping/replay sau khi hoàn tất hoặc chỉ giữ JIT theo ticket. INT-RUNTIME là workload identity đang vận hành interface; chuyển owner cho đội vận hành, kiểm tra dependency, rotate credential và kiểm thử trước khi thu hồi credential cũ.
- Kiểm tra nested groups, direct grants, local application roles, active sessions, refresh tokens, API secrets, SSH keys, VPN certificate và quyền bastion/cloud.
- Test âm tính: A không thể post hoặc sửa cấu hình VN01; B không thể điều chỉnh tồn kho PL1; admin cũ không thể vào VPN/bastion hoặc cloud console. Quyền VN02 còn lại phải đúng scope và expiry.
- Bằng chứng gồm baseline, danh sách entitlement trước/sau, trạng thái identity, role effective access, token/session revoke, test result, exception register và sign-off của owner/security.
- Nếu INT-RUNTIME lỗi, mở incident, kiểm tra log và credential mới, xác minh owner/secret mapping, khôi phục bằng quy trình được duyệt; không cấp lại quyền INT-DEPLOY rộng. Sau khi workload chạy ổn định, xác nhận credential cũ đã bị revoke.

## 22. Checklist nghiệm thu thu hồi quyền sau bàn giao

1. **Đơn vị bàn giao rõ:** pháp nhân, phòng ban, plant/kho, module và ngày hiệu lực.
2. **Owner mới được xác nhận:** người vận hành, sponsor và support contact.
3. **Baseline được chụp:** danh tính, role, group, scope, environment và credential.
4. **Danh mục đầy đủ:** ERP, vệ tinh, IAM, database, cloud, VPN, PAM, repository, BI và công cụ vận hành.
5. **Mọi quyền có quyết định:** revoke, reduce, transfer, retain hoặc investigate.
6. **Quyền kế thừa được tính:** nested group, direct grant, delegated role và effective access.
7. **Tài khoản cá nhân được xử lý:** disable, remove role và revoke session/token.
8. **Credential cũ được xử lý:** API key, certificate, SSH key, PAT và secret.
9. **Service account được chuyển owner:** dependency, vault, monitoring và runbook đã xác nhận.
10. **Shared/break-glass được kiểm soát:** rotate, owner, checkout và audit.
11. **Remote access được thu hồi:** VPN, bastion, VDI, local account và network rule.
12. **Quyền dữ liệu được rà:** BI, export, file share và staging.
13. **Negative test đạt:** đăng nhập, API, role nhạy cảm và truy cập ngoài scope bị từ chối.
14. **Ngoại lệ có thời hạn:** approver, lý do, scope, expiry và monitoring.
15. **Không gây gián đoạn:** job, interface, queue và batch hợp lệ hoạt động bằng owner/credential mới.
16. **Bằng chứng độc lập:** log, report, test ID, timestamp và reviewer.
17. **Theo dõi sau revoke:** login attempt, regrant, token cũ và service failure.
18. **Sign-off đúng vai trò:** business owner, system owner, IAM/Security và project manager.
19. **Ngoại lệ tồn dư được công khai:** không đánh dấu hoàn tất tuyệt đối khi còn quyền chưa được xác minh.
20. **Đóng hồ sơ:** lưu audit evidence, cập nhật inventory và chuyển runbook cho vận hành.

Kiểm chứng thu hồi quyền sau bàn giao là một phần của kiểm soát vòng đời danh tính và chuyển giao trách nhiệm. Khi từng đơn vị có baseline, owner, quyết định theo scope, thao tác thu hồi, kiểm thử âm tính và bằng chứng độc lập, doanh nghiệp có thể chứng minh đội triển khai đã mất quyền không còn cần thiết mà các dịch vụ ERP hợp lệ vẫn tiếp tục hoạt động ổn định.
