# Tích hợp danh tính, SSO và vòng đời tài khoản

## 1. Mục tiêu và bối cảnh trong triển khai ERP

ERP là nơi nhiều quy trình nhạy cảm cùng hoạt động: mua hàng, bán hàng, kế toán, kho, sản xuất, nhân sự, quản lý tài sản và báo cáo. Người dùng thường phải truy cập ERP cùng các hệ thống liên quan như cổng nhà cung cấp, CRM, WMS, MES, hệ thống hóa đơn, ngân hàng và nền tảng phân tích. Nếu mỗi hệ thống tự quản lý tên đăng nhập, mật khẩu và vòng đời tài khoản, doanh nghiệp khó bảo đảm một nhân viên chỉ có một danh tính, quyền được cấp đúng lúc và bị thu hồi kịp thời khi chuyển vị trí hoặc nghỉ việc.

**Tích hợp danh tính (Identity Integration)** kết nối nguồn thông tin nhân sự/đối tác với nền tảng quản lý danh tính và các ứng dụng. **Đăng nhập một lần (Single Sign-On – SSO)** cho phép người dùng xác thực một lần tại nhà cung cấp danh tính được tin cậy rồi truy cập các ứng dụng đã cấu hình liên kết. **Vòng đời tài khoản (Account Lifecycle)** quản lý việc tạo, thay đổi, đình chỉ, khôi phục và đóng tài khoản trong suốt thời gian một danh tính có quan hệ với doanh nghiệp.

Ba hoạt động này liên quan chặt chẽ nhưng có mục đích riêng:
- Identity Integration bảo đảm các hệ thống hiểu cùng một danh tính và thuộc tính.
- SSO giảm việc xác thực lặp lại và tập trung chính sách đăng nhập.
- Account Lifecycle bảo đảm tài khoản và quyền thay đổi theo quan hệ lao động, vai trò, hợp đồng và nhu cầu thực tế.

SSO không tự quyết định người dùng được xem công ty nào, duyệt đơn nào hoặc ghi sổ tài khoản nào. IdP xác thực danh tính; ERP và các ứng dụng vẫn phải thực thi authorization theo role, phạm vi pháp nhân/site, SoD và quy trình phê duyệt. Một người đăng nhập thành công vẫn có thể không được phép mở một chức năng nghiệp vụ cụ thể.

Bài học thuộc chương **Phân quyền và kiểm soát** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Do đó, tích hợp danh tính phải được thiết kế cùng kiến trúc ERP, phân quyền, master data nhân sự/đối tác, SoD, môi trường triển khai, tích hợp hệ thống và mô hình hỗ trợ sau go-live.

Sau bài học, người học có thể:
- Phân biệt IdP, Service Provider/Relying Party, directory, identity source và ứng dụng ERP.
- Giải thích vai trò của SAML 2.0, OpenID Connect, OAuth 2.0, SCIM và LDAP/Active Directory.
- Thiết kế luồng SSO, MFA, session, logout và xử lý sự cố xác thực.
- Xác định nguồn chuẩn cho danh tính nhân viên, nhà thầu, đối tác và tài khoản kỹ thuật.
- Thiết kế Joiner–Mover–Leaver, cấp quyền theo vai trò và thu hồi quyền.
- Ánh xạ subject, employee ID, email, group, claim và ERP user/role an toàn.
- Kiểm soát tài khoản đặc quyền, tài khoản dịch vụ, tài khoản khẩn cấp và truy cập vendor.
- Lập kế hoạch chuyển đổi danh tính, kiểm thử, đối soát và nghiệm thu tích hợp.

**Phạm vi:** bài trình bày nguyên tắc và mô hình tham khảo. Giao thức, cấu hình claim, giới hạn session, phương thức MFA, khả năng SCIM/API và cơ chế logout phụ thuộc sản phẩm IdP/ERP cụ thể. Cần xác nhận tài liệu chính thức của nhà cung cấp, kiến trúc doanh nghiệp và yêu cầu an toàn thông tin trước khi cấu hình production.

## 2. Các khái niệm nền tảng

| Khái niệm | Vai trò | Ví dụ trong ERP |
|---|---|---|
| Identity | Danh tính của một người hoặc workload | Nhân viên, nhà thầu, service identity |
| Account | Định danh đăng nhập tại một hệ thống | User account trong ERP |
| Credential | Phương tiện chứng minh danh tính | Password, passkey, certificate, authenticator |
| Identity Provider (IdP) | Xác thực và phát hành assertion/token | IdP doanh nghiệp |
| Service Provider (SP) | Ứng dụng tiêu thụ SAML assertion | ERP được cấu hình SAML SSO |
| Relying Party (RP) | Ứng dụng tin cậy IdP trong OIDC | Cổng ERP dùng OIDC |
| Directory | Kho thông tin danh tính và nhóm | Active Directory/LDAP |
| Identity Source | Hệ thống nguồn có thẩm quyền về một thuộc tính | HRIS là nguồn trạng thái nhân viên |
| Provisioning | Tạo/cập nhật/disable account trong ứng dụng | SCIM/API tạo ERP user |
| Authentication | Xác minh người đăng nhập là ai | IdP kiểm tra passkey/MFA |
| Authorization | Quyết định người đó được làm gì | ERP role và company-code scope |
| Federation | Thiết lập tin cậy giữa các miền danh tính | IdP công ty liên kết ERP cloud |
| Session | Trạng thái đăng nhập trong một ứng dụng hoặc IdP | ERP session sau SSO |
| Claim/Attribute | Thuộc tính được gửi trong assertion/token | Subject, employee ID, email, group |
| Entitlement | Quyền cụ thể được gán cho danh tính | Role, license, group, privilege |

Một người có thể có một identity duy nhất nhưng nhiều account ở các hệ thống khác nhau. Mục tiêu tích hợp là liên kết các account đó về đúng identity, không nhất thiết buộc mọi hệ thống dùng chung một username.

Ví dụ nhân viên có employee ID **E10428**, email công ty và account trong ERP, WMS, CRM. ERP có thể dùng user ID nội bộ riêng; IdP cung cấp một subject ổn định để ERP liên kết account. Không nên dùng email làm khóa duy nhất nếu email có thể đổi, được tái sử dụng hoặc thay đổi theo tên miền.

## 3. Kiến trúc tham chiếu cho Identity Integration

### 3.1. Các thành phần

Một kiến trúc phổ biến gồm:

1. **HRIS/Workforce system:** nguồn chuẩn về quan hệ lao động, mã nhân viên, đơn vị, vị trí, quản lý và ngày hiệu lực.
2. **Vendor/Partner registry:** nguồn quản lý nhà thầu, đối tác và thời hạn hợp đồng.
3. **Identity Governance and Administration (IGA):** điều phối yêu cầu, approval, access review, role lifecycle và chứng cứ.
4. **Identity Provider (IdP):** xác thực, MFA, conditional access và phát hành assertion/token.
5. **Directory:** lưu user, group, trạng thái và thuộc tính đồng bộ.
6. **Provisioning service:** tạo/cập nhật/disable account qua SCIM, API, connector hoặc quy trình kiểm soát.
7. **ERP và ứng dụng vệ tinh:** thực thi authorization, session và audit.
8. **SIEM/Logging:** thu thập sự kiện đăng nhập, cấp quyền, thay đổi và truy cập đặc quyền.

### 3.2. Sơ đồ luồng

~~~text
HRIS / Vendor Registry
          |
          v
   Identity Governance
   - Joiner/Mover/Leaver
   - Request / Approval
   - Role & SoD checks
          |
          +--------------------+
          |                    |
          v                    v
   Directory / Groups       Provisioning
          |                 SCIM / API
          v                    |
       IdP / MFA                v
          |                 ERP Accounts
          |                    |
          | SAML / OIDC        v
          +----------------> ERP Application
                               |
                               v
                    ERP Authorization / SoD
                               |
                               v
                       Audit / SIEM
~~~

Có thể có nhiều hệ thống đảm nhiệm các vai trò trên. Một nền tảng có thể vừa là directory vừa là IdP; IGA có thể nằm trong cùng bộ sản phẩm hoặc là hệ thống riêng. Điều quan trọng là xác định rõ nguồn dữ liệu, người ra quyết định, điểm thực thi và bằng chứng.

### 3.3. Nguyên tắc kiến trúc

- Mỗi thuộc tính quan trọng có một nguồn chuẩn được chỉ định.
- Identity có định danh ổn định và không phụ thuộc email hiển thị.
- Xác thực tập trung qua IdP được quản trị.
- Provisioning và deprovisioning có thể kiểm tra, retry và đối soát.
- ERP tự thực thi authorization theo quyền nghiệp vụ.
- Quyền được cấp theo nguyên tắc least privilege và SoD.
- Tài khoản đặc quyền và tài khoản dịch vụ có kiểm soát riêng.
- Mọi thay đổi có actor, timestamp, reason, approval và audit.
- Có phương án khi IdP, directory hoặc provisioning service gián đoạn.
- Có owner vận hành và người thay thế cho từng thành phần.

## 4. Phân biệt SAML 2.0, OpenID Connect, OAuth 2.0, SCIM và LDAP

Các giao thức này giải quyết các lớp khác nhau; không nên dùng tên gọi thay thế nhau.

### 4.1. SAML 2.0

SAML 2.0 là chuẩn federation dựa trên XML assertion. Trong mô hình phổ biến:
- ERP đóng vai trò Service Provider (SP).
- IdP xác thực người dùng.
- SP chuyển hướng trình duyệt đến IdP.
- IdP trả SAML Response/Assertion đã ký.
- SP kiểm tra chữ ký, issuer, audience, recipient, thời hạn và các điều kiện khác.
- SP liên kết assertion với account và tạo session ứng dụng.

SAML thường gặp trong ứng dụng doanh nghiệp và ERP lâu năm. Cấu hình phải bảo vệ private key, kiểm tra certificate rollover, clock skew, assertion lifetime và replay.

### 4.2. OpenID Connect (OIDC)

OIDC là lớp xác thực danh tính xây trên OAuth 2.0. Ứng dụng đóng vai trò Relying Party (RP), chuyển người dùng đến OpenID Provider/Authorization Server và nhận ID Token cùng các token cần thiết theo flow.

ID Token chứa thông tin xác thực về người dùng và được xác minh theo quy tắc OIDC. Ứng dụng cần kiểm tra issuer, audience, signature, expiration, nonce và các claim liên quan. Không lấy access token làm bằng chứng đăng nhập nếu ứng dụng cần xác thực người dùng theo OIDC.

### 4.3. OAuth 2.0

OAuth 2.0 là framework ủy quyền để client truy cập resource được bảo vệ theo phạm vi được cấp. OAuth tự thân không phải giao thức xác thực người dùng. OIDC bổ sung lớp identity lên OAuth 2.0.

Ví dụ:
- ERP web app dùng OIDC để đăng nhập nhân viên.
- Một integration service dùng OAuth client credentials để gọi API ERP.
- Access token giới hạn scope và audience theo API.
- Service-to-service token không đại diện cho phiên đăng nhập tương tác của nhân viên.

Không dùng một token dùng chung cho cả người dùng và workload nếu không có mô hình subject, audience, scope và audit rõ ràng.

### 4.4. SCIM

SCIM (System for Cross-domain Identity Management) là chuẩn provisioning user và group qua API. SCIM thường hỗ trợ:
- Tạo user.
- Cập nhật thuộc tính.
- Disable/deactivate user.
- Quản lý group membership.
- Đồng bộ thay đổi từ IdP/IGA đến ứng dụng.

SCIM không thay thế SAML/OIDC. SAML/OIDC giải quyết federation/authentication; SCIM giải quyết provisioning account và group. Một ERP có thể hỗ trợ SSO nhưng không hỗ trợ SCIM, khi đó cần connector/API hoặc quy trình provisioning khác.

### 4.5. LDAP và Active Directory

LDAP là giao thức truy cập directory. Active Directory có thể cung cấp directory, domain services và các cơ chế tích hợp khác. LDAP có thể hỗ trợ tra cứu user/group hoặc bind authentication trong một số kiến trúc, nhưng không đồng nghĩa với SSO federation hiện đại.

Khi dùng directory on-premises cùng IdP cloud, cần thiết kế đồng bộ thuộc tính, group, password policy, account lockout, connector availability và quyền quản trị.

### 4.6. Bảng so sánh

| Công nghệ | Bài toán chính | Dữ liệu/kết quả điển hình |
|---|---|---|
| SAML 2.0 | Federation/SSO cho web application | Signed XML assertion |
| OIDC | Authentication/SSO cho web/mobile | ID Token, claims |
| OAuth 2.0 | Ủy quyền truy cập API/resource | Access token, scope |
| SCIM | Provisioning user/group | REST resources và lifecycle operations |
| LDAP | Tra cứu/truy cập directory | User, group, attribute entries |

## 5. Luồng SSO từ người dùng đến ERP

### 5.1. SP-initiated SAML flow

Một luồng điển hình:
1. Người dùng mở URL ERP.
2. ERP chưa có session và tạo AuthnRequest.
3. Trình duyệt chuyển đến IdP.
4. IdP xác thực user và áp dụng MFA/conditional access.
5. IdP phát hành SAML Response có chữ ký.
6. Trình duyệt gửi response đến ACS endpoint của ERP.
7. ERP xác minh signature, issuer, audience, recipient, destination, time condition và request correlation.
8. ERP ánh xạ subject sang account nội bộ.
9. ERP tạo session và áp dụng authorization từ role/scope đã được cấp.

### 5.2. OIDC Authorization Code flow

Luồng tham khảo:
1. Người dùng mở ERP.
2. ERP chuyển hướng đến authorization endpoint của IdP.
3. Request gồm client ID, redirect URI, state, nonce và PKCE parameters phù hợp loại client.
4. Người dùng xác thực và hoàn thành MFA.
5. IdP trả authorization code về redirect URI đã đăng ký.
6. Client đổi code lấy token qua token endpoint theo flow bảo mật.
7. ERP xác minh ID Token và các điều kiện.
8. ERP liên kết identity với account và tạo session.

Với ứng dụng web có backend, code exchange nên diễn ra ở server side và token được bảo vệ. Không đưa client secret vào browser/mobile public client. Redirect URI phải khớp chính xác allowlist; state/nonce và PKCE giúp bảo vệ request/response theo flow.

### 5.3. Home realm discovery và nhiều miền đăng nhập

Tập đoàn có thể có nhiều tenant, công ty con hoặc miền đăng nhập. Cần xác định:
- Người dùng được định tuyến đến IdP nào.
- Domain/email chỉ là gợi ý định tuyến hay thuộc tính xác minh.
- Có hỗ trợ federation giữa công ty mẹ và công ty con không.
- Guest/external identity được nhận diện thế nào.
- Xử lý khi user có nhiều quan hệ hoặc nhiều tenant ra sao.

Không tự động tin domain trong email để cấp quyền ERP. Domain có thể giúp chọn IdP nhưng authorization phải dựa trên identity và entitlement đã được phê duyệt.

## 6. Định danh ổn định và ánh xạ account

### 6.1. Không dùng email làm khóa identity duy nhất

Email có thể:
- Đổi khi nhân viên đổi tên.
- Đổi domain khi sáp nhập.
- Được cấp lại cho người khác sau khi nghỉ việc.
- Có alias hoặc địa chỉ dùng chung.
- Thay đổi theo chính sách tổ chức.

Nên dùng một subject/identifier ổn định do IdP hoặc identity source quản lý, đồng thời lưu employee/vendor ID làm business reference khi phù hợp.

### 6.2. Bảng mapping identity

| Nguồn | Thuộc tính | Mục đích |
|---|---|---|
| HRIS | Employee ID | Định danh nhân viên nghiệp vụ |
| IdP | Immutable subject/object ID | Khóa liên kết federation |
| Directory | UPN/login name | Tên đăng nhập hoặc định tuyến |
| IdP | Verified email | Liên hệ/hiển thị, không mặc định là khóa |
| HRIS | Employment status | Xác định còn quan hệ lao động |
| HRIS | Department/job/manager | Input cho access policy |
| ERP | ERP user ID | Account nội bộ ứng dụng |
| IGA/ERP | Role/entitlement | Quyền đã được phê duyệt |

Mapping phải xử lý:
- Case sensitivity và normalization.
- Unicode/diacritics nếu có.
- Employee ID tái sử dụng (nếu chính sách cho phép) và namespace.
- Rehire: cùng người quay lại hay identity mới theo policy.
- Nhiều account cho một người.
- Guest và external identity không có employee ID.

### 6.3. Quy tắc liên kết account

- Ưu tiên immutable subject/object ID đã xác minh.
- Nếu liên kết bằng employee ID, phải kèm source namespace và kiểm soát uniqueness.
- Không tự liên kết account chỉ vì email trùng.
- Không cho người dùng tự claim một ERP account đặc quyền.
- Mọi lần relink identity phải có approval, audit và xác minh account owner.
- Khi identity source thay đổi ID, phải có migration mapping và kiểm tra account hiện hữu.

## 7. Attribute mapping, group và claim

### 7.1. Chọn claim tối thiểu

Một ứng dụng ERP có thể cần:
- Subject ổn định.
- Display name.
- Email đã xác minh nếu dùng cho liên hệ.
- Employee/vendor ID theo phạm vi.
- Tenant/company context nếu thực sự cần.
- Nhóm hoặc role hint theo thiết kế.

Không đưa toàn bộ thuộc tính nhân sự nhạy cảm vào token nếu ứng dụng không cần. Token/assertion có thể được log hoặc lưu trong browser trace; tối thiểu hóa claim giúp giảm lộ dữ liệu.

### 7.2. Group không nhất thiết bằng ERP role

Group IdP có thể biểu thị:
- Thành viên phòng ban.
- Nhóm người dùng ứng dụng.
- Nhóm môi trường test/prod.
- Nhóm quản trị kỹ thuật.

ERP role biểu thị quyền nghiệp vụ chi tiết. Không ánh xạ một group chung như **Finance** thành quyền ghi sổ, thanh toán, duyệt và quản trị tất cả pháp nhân. Cần mapping có kiểm soát giữa group/claim và ERP role, scope, restriction.

### 7.3. Tránh token group overage và nested group mơ hồ

Khi user thuộc nhiều group hoặc group lồng nhau:
- Token có thể vượt giới hạn claim.
- Ứng dụng có thể nhận group ID thay vì tên.
- Nested group có thể không được mở rộng như mong đợi.
- Group thay đổi nhưng token/session cũ vẫn còn hiệu lực.

Cần kiểm tra cách IdP phát hành group claims, giới hạn token, group overage behavior và thời gian cập nhật. Với role nhạy cảm, nên dùng IGA/ERP provisioning có approval và không phụ thuộc hoàn toàn vào claim tự khai trong mỗi lần đăng nhập.

### 7.4. Phạm vi tổ chức

ERP thường có company code, legal entity, plant, warehouse, sales organization và purchasing organization. Một claim department=Finance không đủ để cấp quyền trên mọi đơn vị.

Role assignment cần mô tả:
- Role nghiệp vụ.
- Legal entity/company code.
- Site/plant/warehouse.
- Module và chức năng.
- Data scope.
- Ngày bắt đầu/kết thúc.
- Approver và lý do.

## 8. Authentication, MFA và chính sách đăng nhập

### 8.1. Xác thực tập trung

IdP nên thực thi chính sách:
- MFA theo mức rủi ro và độ nhạy ứng dụng.
- Conditional access theo thiết bị/vị trí/risk signal nếu được hỗ trợ.
- Password/passkey policy.
- Account lockout và risk-based challenge.
- Phát hiện đăng nhập bất thường.
- Session lifetime và reauthentication.
- Phương thức recovery được kiểm soát.

Ứng dụng ERP cần cấu hình trust đúng với IdP và không tự tạo đường bypass bằng local password cho mọi người dùng.

### 8.2. MFA theo rủi ro

Mức xác thực có thể khác nhau theo:
- Người dùng thông thường hay admin.
- Truy cập dữ liệu nhạy cảm.
- Thao tác phê duyệt thanh toán hoặc thay đổi beneficiary.
- Thiết bị được quản lý hay không.
- Đăng nhập từ môi trường bất thường.
- Truy cập từ xa hoặc vendor.

MFA không thay thế SoD. Một người xác thực mạnh vẫn không được phép tự tạo và tự duyệt giao dịch nếu policy cấm.

### 8.3. Phương thức xác thực và recovery

Có thể hỗ trợ passkey, security key, authenticator hoặc phương thức khác theo chính sách. Cần kiểm soát:
- Đăng ký phương thức xác thực.
- Reset/recovery khi mất thiết bị.
- Helpdesk identity proofing.
- Thay đổi số điện thoại/email recovery.
- Thu hồi thiết bị hoặc session bị mất.
- Audit mọi lần reset MFA.

Không để helpdesk bỏ MFA chỉ dựa trên yêu cầu qua email/chat chưa xác minh.

## 9. Session, token, timeout và logout

### 9.1. Các session khác nhau

Có thể tồn tại đồng thời:
- IdP session.
- ERP application session.
- API access token.
- Refresh token.
- Session của browser hoặc mobile app.
- Session ở hệ thống vệ tinh.

Đăng xuất khỏi ERP có thể chỉ xóa ERP session, trong khi IdP session vẫn còn. Vì vậy, khi mở lại ERP, người dùng có thể được SSO lại mà không cần nhập credential. Đây không nhất thiết là lỗi; cần xác định hành vi theo chính sách.

### 9.2. Session lifetime và reauthentication

Cần quy định:
- Idle timeout.
- Absolute session lifetime.
- Reauthentication cho thao tác nhạy cảm.
- Token lifetime và refresh policy.
- Concurrent session policy.
- Session revocation khi user bị disable.
- Xử lý browser/device bị mất.
- Thời gian đồng bộ giữa IdP và ERP.

Token lifetime quá dài làm chậm hiệu lực thu hồi; quá ngắn có thể gây gián đoạn nếu IdP/network không ổn định. Cần cân bằng theo risk và khả năng vận hành.

### 9.3. Logout và single logout

SAML có cơ chế Single Logout trong một số cấu hình; mức hỗ trợ và độ tin cậy phụ thuộc các participant. OIDC không mặc định làm cho mọi ứng dụng trong hệ sinh thái đăng xuất đồng thời chỉ bằng một lệnh logout. Có thể cần front-channel/back-channel logout hoặc session management theo khả năng IdP/RP.

Thiết kế cần mô tả rõ:
- Logout khỏi ERP.
- Logout khỏi IdP.
- Logout khỏi tất cả ứng dụng federated.
- Revoke refresh token.
- Xóa cookie/session.
- Xử lý session còn tồn tại ở hệ thống không hỗ trợ SLO.

Không hứa rằng một nút logout luôn kết thúc mọi phiên trên mọi hệ thống nếu chưa kiểm thử end-to-end.

## 10. Vòng đời Joiner–Mover–Leaver

### 10.1. Joiner – nhân sự/đối tác mới

Quy trình:
1. HRIS hoặc vendor registry tạo hồ sơ hợp lệ.
2. Xác định loại quan hệ, ngày bắt đầu, đơn vị, manager và sponsor.
3. Kiểm tra duplicate identity/account.
4. Tạo identity trong directory/IdP theo policy.
5. Gán nhóm cơ bản và yêu cầu entitlement theo job role.
6. Owner phê duyệt quyền ERP và phạm vi pháp nhân/site.
7. Provision account qua SCIM/API/connector hoặc workflow.
8. Cấp phương thức MFA và thiết bị phù hợp.
9. Kiểm tra SSO, role và data scope.
10. Lưu evidence, người phê duyệt và thời điểm hiệu lực.

Tài khoản có thể được tạo trước ngày nhận việc nhưng phải có activation date. Không cho đăng nhập trước khi quan hệ và quyền có hiệu lực nếu chưa có ngoại lệ được phê duyệt.

### 10.2. Mover – thay đổi vai trò

Khi nhân viên chuyển phòng ban, pháp nhân, vị trí hoặc manager:
- Nhận sự kiện thay đổi từ HRIS.
- Xác định role cũ cần thu hồi.
- Đánh giá role mới và SoD conflict.
- Xin approval cho quyền mới.
- Provision thay đổi theo ngày hiệu lực.
- Thu hồi quyền cũ và group không còn cần.
- Rà soát quyền tạm thời và delegated access.
- Kiểm tra báo cáo access sau thay đổi.

Không chỉ cộng role mới. Nếu không thu hồi role cũ, quyền tích lũy theo thời gian sẽ vượt nhu cầu công việc.

### 10.3. Leaver – nghỉ việc/kết thúc hợp đồng

Quy trình cần xác định:
- Ngày/giờ hiệu lực chấm dứt.
- Khóa IdP và directory.
- Thu hồi session/token/refresh token theo khả năng.
- Disable account ERP và ứng dụng vệ tinh.
- Thu hồi VPN, privileged access, API credential và vendor access.
- Chuyển ownership công việc, workflow và dữ liệu cần giữ.
- Thu hồi thiết bị/badge theo quy trình.
- Bảo toàn audit và hồ sơ.
- Đối soát các hệ thống đã nhận lệnh deprovision.

Với trường hợp nghỉ ngay hoặc rủi ro cao, có thể cần disable khẩn cấp trước khi hoàn tất thủ tục hành chính. Cần có nguồn thông báo, người phê duyệt và audit để tránh khóa nhầm.

### 10.4. Rehire và chuyển loại quan hệ

Người quay lại có thể cần liên kết với identity cũ hoặc tạo identity mới theo policy. Không tự động tái kích hoạt mọi quyền cũ. Phải:
- Xác minh danh tính.
- Kiểm tra account cũ và lịch sử.
- Xác định employee ID/namespace.
- Cấp lại quyền theo vị trí mới.
- Rà SoD và quyền còn tồn tại.
- Ghi lý do relink/reactivation.

## 11. Nguồn chuẩn cho nhân viên, nhà thầu và đối tác

### 11.1. Không dùng một nguồn cho mọi loại identity

| Nhóm | Nguồn chuẩn có thể dùng | Thuộc tính cần quản lý |
|---|---|---|
| Nhân viên | HRIS | Employee ID, status, department, job, manager, dates |
| Nhà thầu | Vendor/workforce management | Contract ID, sponsor, company, start/end date |
| Đối tác khách hàng | Partner/customer portal registry | Partner ID, organization, sponsor, allowed apps |
| Tư vấn triển khai | Project/vendor registry | Project, role, access window, approver |
| Tài khoản kỹ thuật | Service catalog/CMDB/IGA | Owner, purpose, system, credential, expiry |
| Tài khoản khẩn cấp | Security vault/IGA | Custodian, approval, reason, review |

Nguồn có thể khác nhau theo doanh nghiệp. Mỗi loại identity phải có owner và lifecycle trigger.

### 11.2. Sponsor cho external identity

Nhà thầu/vendor cần:
- Sponsor nội bộ.
- Hợp đồng hoặc công việc hợp lệ.
- Phạm vi hệ thống được truy cập.
- Ngày bắt đầu/kết thúc.
- Điều kiện MFA/device/network.
- Quy trình gia hạn.
- Ngày thu hồi mặc định.
- Access review định kỳ.

Không để tài khoản vendor tồn tại vô thời hạn chỉ vì dự án ERP đã kết thúc nhưng không ai nhận ownership.

### 11.3. Guest identity

Guest account có thể được IdP ngoài xác thực. Doanh nghiệp vẫn cần kiểm soát:
- Tổ chức nguồn.
- Người bảo trợ.
- Mục đích truy cập.
- Tenant/resource được phép.
- Role ERP cụ thể.
- Expiration và review.
- Cách thu hồi khi sponsor rời công ty.

Federation chỉ xác nhận danh tính theo trust đã thiết lập; nó không tự chứng minh guest có quyền xem dữ liệu ERP của mọi pháp nhân.

## 12. Provisioning và deprovisioning

### 12.1. Các phương thức provisioning

| Phương thức | Mô tả | Điểm cần kiểm soát |
|---|---|---|
| SCIM | API chuẩn để tạo/cập nhật/disable user/group | Mapping schema, PATCH semantics, retry và audit |
| Vendor API | API riêng của ERP | Auth, version, rate limit, error handling |
| Connector/agent | Đồng bộ qua connector | Availability, credential và monitoring |
| Directory sync | Đồng bộ directory/group | Attribute authority, group scope và latency |
| Manual workflow | Tạo/cập nhật theo ticket có maker-checker | SLA, evidence và periodic review |
| JIT provisioning | Tạo account khi đăng nhập lần đầu | Chỉ dùng khi policy/role mapping kiểm soát được |

Không nên chọn JIT provisioning cho mọi ERP user nếu quyền nghiệp vụ phải được phê duyệt trước. Việc tạo account lúc đăng nhập không đồng nghĩa được tự động cấp role nhạy cảm.

### 12.2. SCIM lifecycle

SCIM thường có resource User và Group. Một số thao tác phổ biến:
- POST tạo user.
- GET tra cứu user.
- PATCH cập nhật thuộc tính hoặc trạng thái.
- DELETE hoặc deactivate theo cách ứng dụng hỗ trợ.
- Quản lý group membership.

Cần kiểm tra sản phẩm xử lý active=false như thế nào; không giả định disable ở IdP luôn thu hồi session hiện hữu hoặc xóa mọi quyền trong ERP ngay lập tức.

### 12.3. Deprovisioning có xác nhận

Sau khi gửi lệnh disable:
- Kiểm tra response và target account status.
- Kiểm tra user không thể đăng nhập mới.
- Kiểm tra session/token cũ đã hết hiệu lực hoặc bị thu hồi theo SLA.
- Kiểm tra account ở các ứng dụng vệ tinh.
- Kiểm tra group/role đã được thu hồi.
- Kiểm tra service ownership và workflow reassignment.
- Đóng ticket khi có evidence từ target, không chỉ khi IdP đã gửi request.

Nếu target không hỗ trợ API disable hoặc session revocation, phải có control bù, owner, SLA và báo cáo exception.

## 13. Ánh xạ danh tính và quyền vào ERP

### 13.1. Authentication mapping

ERP cần biết assertion/token thuộc identity nào:
- Issuer/IdP.
- Subject identifier.
- Audience/client/SP.
- Tenant hoặc realm nếu có.
- Employee/vendor ID nếu được dùng.
- Account mapping nội bộ.
- Authentication context/MFA claim nếu ứng dụng tiêu thụ.

Không dùng claim do client tự gửi mà chưa được IdP ký hoặc bảo vệ theo giao thức. Không tin header chứa username từ reverse proxy nếu proxy và đường truyền không được xác thực/kiểm soát.

### 13.2. Authorization mapping

Sau khi identity được xác định:
- ERP kiểm tra account có active không.
- ERP lấy role/entitlement đã được provision hoặc policy mapping.
- Kiểm tra company code/legal entity.
- Kiểm tra plant/site/warehouse/purchasing/sales scope.
- Kiểm tra data access và chức năng.
- Kiểm tra SoD và approval requirement.
- Ghi audit khi truy cập hoặc thực hiện thao tác trọng yếu.

Không đặt toàn bộ authorization vào token nếu quyền thay đổi nhanh hoặc cần kiểm tra chi tiết theo record. Token có thể cũ trong suốt lifetime; ERP cần nguồn quyền đáng tin cậy và cơ chế refresh/revocation phù hợp.

### 13.3. Ví dụ role theo phạm vi

Một kế toán AP có thể cần:
- Xem invoice cho company code A.
- Tạo payment proposal trong phạm vi được giao.
- Không duyệt payment batch do chính mình tạo.
- Không thay đổi beneficiary master.
- Không truy cập company code B nếu chưa được cấp.

SSO xác thực người đó là nhân viên đúng. Role ERP và SoD quyết định họ được thực hiện các hành động trên.

## 14. Quản lý tài khoản đặc quyền và tài khoản khẩn cấp

### 14.1. Privileged account

Tài khoản admin ERP/IdP có rủi ro cao:
- Tách account thường và account quản trị.
- MFA mạnh và thiết bị được quản lý.
- Just-in-time elevation nếu có.
- Approval và thời hạn quyền.
- Session recording/command logging khi phù hợp.
- Rà soát quyền và hoạt động.
- Không dùng tài khoản admin cho email/web thường ngày.

### 14.2. Break-glass account

Tài khoản khẩn cấp dùng khi IdP/federation gặp sự cố hoặc có sự kiện đặc biệt:
- Số lượng tối thiểu.
- Credential lưu trong vault được phê duyệt.
- Người custodian và người phê duyệt xác định.
- Cảnh báo mọi lần sử dụng.
- Lý do và ticket bắt buộc.
- Hậu kiểm sau sử dụng.
- Đổi credential sau sự kiện theo policy.
- Rà soát định kỳ và diễn tập.

Break-glass không phải tài khoản dùng thường xuyên để né SSO. Không để một account local admin không giám sát tồn tại như lối vào dự phòng.

### 14.3. Service account và workload identity

Service account không phải nhân viên. Nó đại diện cho ứng dụng, job hoặc integration:
- Có owner cá nhân/nhóm chịu trách nhiệm.
- Có purpose và system dependency.
- Quyền tối thiểu và scope cụ thể.
- Credential riêng, không chia sẻ với user.
- Secret/certificate được lưu trong vault.
- Rotation và expiry.
- Monitoring, audit và alert.
- Quy trình disable khi ứng dụng ngừng hoạt động.

Ưu tiên workload identity, managed identity hoặc certificate-based authentication nếu nền tảng hỗ trợ. Tránh password tĩnh lâu dài và không hardcode secret trong script, file cấu hình hoặc pipeline.

## 15. Phân quyền và Segregation of Duties

### 15.1. Identity không đồng nghĩa entitlement

Một identity có thể có nhiều account và entitlement. Cần quản lý riêng:
- Người là ai.
- Account ở ứng dụng nào.
- Role được cấp.
- Scope pháp nhân/site.
- Quyền đặc quyền.
- Approval và ngày hiệu lực.
- SoD conflict.
- Review date.

### 15.2. SoD trong luồng cấp quyền

Ví dụ:
- Requester yêu cầu quyền.
- Manager xác nhận nhu cầu.
- Data/Process Owner duyệt role nghiệp vụ.
- Security/IGA kiểm tra SoD.
- Provisioning service cấp quyền.
- Auditor/owner review sau cấp.

Người quản trị kỹ thuật không tự quyết định rằng một người cần quyền duyệt thanh toán chỉ vì họ có thể thêm role đó trong ERP.

### 15.3. Role engineering

Role nên được thiết kế theo công việc và scope, tránh:
- Role quá rộng như **ERP_ALL**.
- Group lồng nhau không rõ tác động.
- Gán quyền theo chức danh mà không kiểm tra nhiệm vụ thực tế.
- Quyền tạm thời không có expiry.
- Role cũ không được thu hồi khi mover.
- Gán trực tiếp user vào nhiều quyền không có owner.

Cần role catalog, entitlement owner, approval matrix và periodic recertification.

## 16. Xử lý lỗi đồng bộ và sai lệch vòng đời

### 16.1. Lỗi thường gặp

- HRIS đã chấm dứt nhân viên nhưng IdP chưa disable.
- IdP user đã disable nhưng ERP account vẫn active.
- Group được xóa nhưng role ERP còn tồn tại.
- SCIM PATCH thất bại nhưng retry không được thực hiện.
- Rehire tạo identity mới nhưng liên kết nhầm account cũ.
- Email thay đổi làm tạo duplicate account.
- Vendor hết hợp đồng nhưng guest account vẫn truy cập.
- Mover được cấp role mới nhưng role cũ chưa bị thu hồi.
- Token/session cũ còn hiệu lực sau deprovisioning.
- Provisioning tạo account nhưng ERP license chưa được cấp.

### 16.2. Reconciliation định kỳ

Đối soát giữa HRIS/IGA/IdP/ERP:
- Identity count theo trạng thái.
- Active employee/vendor vs active IdP account.
- Active IdP identity vs active ERP account.
- ERP account không có identity source.
- Account không có owner/sponsor.
- Group/role không còn nguồn phê duyệt.
- Leaver account còn active.
- Mover role conflict.
- External account hết hạn.
- Privileged account và service account quá hạn review.
- Provisioning job pending/failed.

Không chỉ so số lượng. Cần so theo immutable ID, source namespace, account status, role và effective date.

### 16.3. Exception queue

Mỗi exception nên có:
- Identity/account ID.
- Source system và target system.
- Event/change ID.
- Thời điểm phát sinh và phát hiện.
- Loại sai lệch và severity.
- Owner, SLA và escalation.
- Hành động containment.
- Retry/manual remediation.
- Evidence và approver đóng.

Lỗi deprovisioning của leaver hoặc tài khoản đặc quyền cần ưu tiên cao hơn lỗi đồng bộ display name.

## 17. Bảo vệ assertion, token, key và secret

- Dùng TLS theo chuẩn doanh nghiệp cho endpoint.
- Xác minh signature và thuật toán được phép.
- Quản lý certificate/key, rotation và expiry.
- Kiểm tra issuer, audience, destination, recipient và thời hạn.
- Kiểm tra nonce/state/request correlation theo giao thức.
- Chống replay và token substitution.
- Không log toàn bộ assertion/token nếu không cần.
- Redact secret, authorization code, refresh token và credential khỏi log.
- Giới hạn redirect URI và callback endpoint.
- Bảo vệ signing/encryption private key.
- Rà quyền admin trên IdP và federation configuration.
- Có quy trình certificate rollover và incident response.

Khi certificate sắp hết hạn, cần phối hợp IdP và ERP để rollover có kiểm thử, tránh thay đổi một phía làm toàn bộ người dùng không đăng nhập được.

## 18. Chuyển đổi danh tính khi triển khai ERP mới

### 18.1. Inventory hiện trạng

Lập danh sách:
- IdP/directory hiện tại.
- ERP legacy accounts.
- Local accounts và shared accounts.
- Vendor/guest accounts.
- Service accounts và integration users.
- Privileged/emergency accounts.
- Group/role mapping.
- Account không có owner.
- Account inactive nhưng còn dữ liệu/workflow.
- Federation/application endpoint và certificate.

### 18.2. Mapping legacy identity sang ERP mới

Tạo crosswalk:
- Legacy user ID.
- Source system/namespace.
- Immutable identity ID.
- ERP target user ID.
- Account status.
- Role/entitlement mapping.
- Company/site scope.
- Effective date.
- Owner/approver.
- Migration batch và result.

Không merge account chỉ vì username/email giống nhau. Cần xác minh identity, lịch sử, ownership, dữ liệu và role.

### 18.3. Cutover SSO

Trình tự tham khảo:
1. Chốt IdP, metadata, issuer, endpoints và certificate.
2. Cấu hình ERP SP/RP ở môi trường test.
3. Test login/logout, MFA, claim mapping và role.
4. Chuẩn bị account crosswalk và provisioning.
5. Kiểm tra nhóm người dùng pilot.
6. Thiết lập fallback có kiểm soát.
7. Chốt thời điểm chuyển URL/federation config.
8. Theo dõi sign-in logs và provisioning.
9. Đối soát leaver/mover/privileged accounts.
10. Thu hồi federation cũ khi đã xác nhận và có phương án rollback.

### 18.4. Không mang nguyên quyền cũ sang ERP mới

Role legacy có thể không tương đương role mới. Phải:
- Map theo job task và risk.
- Kiểm tra SoD.
- Rà company/site scope.
- Loại quyền không còn sử dụng.
- Xác nhận owner.
- Cấp quyền tạm có expiry nếu cần.
- Ghi lại các trường hợp không mapping và quyết định xử lý.

## 19. Vận hành SSO khi IdP hoặc provisioning gián đoạn

### 19.1. IdP outage

Cần có:
- Monitoring endpoint và sign-in health.
- Kênh liên hệ IdP/platform owner.
- Break-glass theo quy trình.
- Hướng dẫn user và service desk.
- Quyết định có cho tiếp tục session hiện tại hay không.
- Kiểm soát thao tác nhạy cảm trong outage.
- Kế hoạch khôi phục và xác minh audit.

Không bật local login hàng loạt chỉ vì IdP gián đoạn. Mọi fallback phải giới hạn người dùng, thời gian, quyền và có hậu kiểm.

### 19.2. Provisioning outage

Nếu SCIM/API gián đoạn:
- Giữ queue sự kiện có thứ tự hoặc version.
- Retry theo backoff và idempotency.
- Không bỏ qua mover/leaver event.
- Ưu tiên disable rủi ro cao.
- Cảnh báo khi SLA deprovisioning bị vượt.
- Reconcile sau phục hồi.
- Kiểm tra account/role target thực tế.

Một leaver event bị trễ có thể để account active sau khi người đó nghỉ việc. Cần containment và manual disable theo quy trình khi rủi ro cao.

### 19.3. Bảo đảm thứ tự sự kiện

Ví dụ một user:
- 09:00 được tạo.
- 10:00 chuyển phòng ban.
- 11:00 nghỉ việc.

Nếu event đến sai thứ tự, hệ thống không được áp dụng lại trạng thái active cũ sau leaver. Dùng event timestamp/version, source-of-truth status và kiểm tra trạng thái hiện tại trước khi áp dụng. Leaver state thường phải ưu tiên hơn một event cũ chưa xử lý.

## 20. Mô hình vận hành và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| HR/Workforce Owner | Độ chính xác employment status và organizational data |
| Vendor/Partner Owner | Sponsor, contract dates và external identity |
| Identity Owner | Chính sách identity, source mapping và lifecycle |
| IdP/Directory Admin | Federation, MFA, directory và platform availability |
| IGA/Access Governance | Request, approval, role catalog, SoD và recertification |
| ERP Security Owner | ERP account, role, scope và application authorization |
| Application Owner | SSO/provisioning integration và session behavior |
| Service Desk | Identity proofing, user support và escalation |
| Security Operations | Monitoring, incident và privileged access |
| Internal Audit/Risk | Đánh giá evidence, policy và control effectiveness |

Cần có RACI cho:
- Tạo identity.
- Cấp ERP account.
- Gán role.
- Đổi department/legal entity.
- Khóa leaver.
- Cấp vendor access.
- Thay đổi federation config.
- Xử lý break-glass.
- Rà soát quyền.
- Đóng exception.

Không để một nhóm kỹ thuật vừa xác định nhu cầu nghiệp vụ, tự duyệt, tự cấp và tự kiểm tra quyền nhạy cảm.

## 21. KPI và dashboard quản trị danh tính

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Joiner provisioning SLA | Thời gian từ event hợp lệ đến account sẵn sàng | Khả năng cấp quyền đúng ngày |
| Mover deprovision completion | Tỷ lệ quyền cũ bị thu hồi đúng hạn | Ngăn quyền tích lũy |
| Leaver disable latency | Thời gian từ effective termination đến disable target | Rủi ro account còn active |
| Orphan account count | Account không có identity owner/source | Phát hiện tài khoản không quản lý |
| Stale external account | Guest/vendor hết hạn nhưng còn active | Kiểm soát đối tác |
| SSO success rate | Login thành công / login attempts hợp lệ | Độ ổn định xác thực |
| MFA coverage | Tài khoản thuộc scope đã áp MFA / tổng scope | Mức bao phủ MFA |
| Provisioning failure rate | Create/update/disable thất bại / tổng event | Chất lượng tích hợp |
| Deprovision reconciliation gap | Leaver đã disable ở IdP nhưng còn active tại target | Hiệu quả thu hồi |
| Privileged access review | Tài khoản đặc quyền đã review đúng hạn | Kiểm soát quyền cao |
| SoD exception aging | Tuổi xung đột chưa xử lý | Rủi ro phân quyền |
| Break-glass usage | Số lần và thời gian sử dụng | Giám sát tài khoản khẩn cấp |
| Certificate expiry coverage | Certificate federation sắp hết hạn chưa có kế hoạch | Rủi ro gián đoạn SSO |

KPI phải có công thức, nguồn, owner, population, ngưỡng và tần suất. Tỷ lệ login thành công cao không chứng minh phân quyền đúng; phải theo dõi lifecycle và authorization riêng.

## 22. Bộ test case SIT/UAT

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| IAM-01 | Nhân viên active đăng nhập SSO | IdP xác thực, ERP liên kết đúng account |
| IAM-02 | User không có ERP account | Không tự cấp role nhạy cảm; xử lý theo provisioning policy |
| IAM-03 | Email đổi nhưng immutable subject giữ nguyên | Liên kết đúng account, không tạo duplicate |
| IAM-04 | Email trùng với account người cũ | Không auto-link; yêu cầu xác minh identity |
| IAM-05 | SAML assertion sai audience/issuer/signature | ERP từ chối và ghi audit |
| IAM-06 | OIDC ID Token hết hạn hoặc sai nonce | RP từ chối |
| IAM-07 | Redirect URI không allowlist | Authorization request bị từ chối |
| IAM-08 | User chưa hoàn tất MFA theo policy | Không tạo ERP session |
| IAM-09 | User đăng nhập thành công nhưng thiếu ERP role | Authentication pass, authorization deny |
| IAM-10 | User có role nhưng sai company-code scope | Từ chối dữ liệu ngoài phạm vi |
| IAM-11 | Joiner có ngày hiệu lực tương lai | Account chưa active trước thời điểm |
| IAM-12 | Mover sang phòng ban mới | Role cũ được review/thu hồi, role mới approval |
| IAM-13 | Mover tạo SoD conflict | Chặn hoặc yêu cầu exception có phê duyệt |
| IAM-14 | Leaver event | Disable IdP/ERP và thu hồi session theo SLA |
| IAM-15 | Provisioning API timeout | Retry idempotent, không tạo account trùng |
| IAM-16 | SCIM deactivation thất bại | Exception, alert và manual containment |
| IAM-17 | Event cũ đến sau leaver event | Không re-activate account |
| IAM-18 | Vendor contract hết hạn | Guest/vendor account bị disable hoặc review |
| IAM-19 | Break-glass được sử dụng | Alert, approval/ticket và hậu kiểm |
| IAM-20 | Service account hết hạn credential | Rotation/renewal theo owner, không dùng user password |
| IAM-21 | Certificate IdP sắp hết hạn | Cảnh báo và rollover test trước expiry |
| IAM-22 | IdP outage | Fallback chỉ theo danh sách và thời hạn được duyệt |
| IAM-23 | User logout ERP nhưng IdP session còn | Hành vi SSO tiếp theo đúng policy đã công bố |
| IAM-24 | Group claim quá giới hạn | Xử lý overage/lookup đúng, không cấp role sai |
| IAM-25 | ERP account active nhưng identity source không còn | Reconciliation phát hiện orphan account |
| IAM-26 | Tạo replacement identity sau rehire | Liên kết theo policy, không mang quyền cũ tự động |

### 22.1. Tiêu chí pass/fail

- Authentication và authorization được test độc lập.
- SAML/OIDC token/assertion được kiểm tra đầy đủ.
- Không liên kết account chỉ bằng email chưa xác minh.
- Joiner/Mover/Leaver thực thi theo ngày hiệu lực và SLA.
- Leaver không còn khả năng đăng nhập hoặc truy cập target sau thời hạn quy định.
- Mover không giữ quyền cũ không cần thiết.
- SoD conflict được phát hiện.
- Retry không tạo account/entitlement trùng.
- External identity có sponsor và expiry.
- Break-glass/service account có owner và audit.
- Provisioning reconciliation không còn gap critical.
- ERP role và data scope được xác nhận bởi Process Owner.

## 23. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Nghĩ SSO đồng nghĩa phân quyền | User đăng nhập được nhưng có thể có quyền quá rộng | Tách authentication và authorization |
| Dùng email làm khóa identity duy nhất | Đổi email/tái sử dụng email tạo account nhầm | Dùng immutable subject và source namespace |
| Coi OAuth 2.0 là giao thức đăng nhập | Dùng access token sai mục đích | Dùng OIDC cho authentication |
| Coi SCIM là SSO | Không quản lý được session và login | Phân biệt federation với provisioning |
| Chỉ disable IdP mà không kiểm tra ERP | Account/role/session target còn tồn tại | Deprovision và reconciliation end-to-end |
| Chỉ thêm role khi mover | Quyền cũ tích lũy | Review và thu hồi role cũ |
| JIT tự cấp role theo email/domain | Cấp quyền không có approval | JIT chỉ tạo identity tối thiểu; role theo policy |
| Group IdP ánh xạ thẳng quyền ERP rộng | Sai phạm vi pháp nhân và SoD | Role catalog, scope và approval |
| Token chứa quá nhiều dữ liệu nhân sự | Rò rỉ thuộc tính không cần thiết | Claim minimization |
| Không kiểm tra session/token sau leaver | User còn phiên truy cập | Session revocation, lifetime và target test |
| Dùng local admin như fallback thường xuyên | Bypass SSO và audit | Break-glass giới hạn, vault và hậu kiểm |
| Service account dùng chung mật khẩu | Khó truy trách nhiệm, credential leak | Workload identity/secret vault và owner |
| Không xử lý event sai thứ tự | Leaver bị re-activate bởi event cũ | Version/timestamp và state precedence |
| Không rà guest/vendor hết hạn | Truy cập bên ngoài kéo dài | Sponsor, contract end date và expiry |
| Coi login success là nghiệm thu | Chưa chứng minh role, SoD, provisioning | Test lifecycle và authorization đầy đủ |

## 24. Checklist nghiệm thu Identity Integration, SSO và Account Lifecycle

- [ ] Có kiến trúc IdP, directory, identity source, IGA và ERP rõ ràng.
- [ ] Mỗi loại identity có nguồn chuẩn và owner.
- [ ] Identity có immutable identifier và namespace.
- [ ] Email không được dùng làm khóa liên kết duy nhất khi có thể thay đổi/tái sử dụng.
- [ ] SAML/OIDC/OAuth2/SCIM/LDAP được chọn đúng mục đích.
- [ ] Metadata, issuer, audience, endpoint, redirect URI và certificate được cấu hình đúng.
- [ ] Signature, nonce, state, replay và token lifetime được kiểm thử.
- [ ] MFA và conditional access phù hợp risk.
- [ ] Session, logout, timeout và revocation được mô tả rõ.
- [ ] Attribute/claim mapping tối thiểu và có owner.
- [ ] Group-to-role mapping có scope pháp nhân/site và approval.
- [ ] Authentication tách biệt với ERP authorization và SoD.
- [ ] Joiner có ngày hiệu lực, sponsor/manager và approval.
- [ ] Mover thu hồi role cũ và kiểm tra SoD.
- [ ] Leaver disable IdP, ERP, app vệ tinh, session và token theo SLA.
- [ ] Rehire được xác minh, không tự động mang quyền cũ.
- [ ] Vendor/guest có sponsor, contract date và expiry.
- [ ] Service account có owner, purpose, secret rotation và quyền tối thiểu.
- [ ] Privileged account tách khỏi user account thông thường.
- [ ] Break-glass được lưu vault, alert và hậu kiểm.
- [ ] Provisioning/deprovisioning có retry, idempotency và exception queue.
- [ ] Reconciliation giữa HRIS/IGA/IdP/ERP có lịch và báo cáo.
- [ ] Certificate rollover, IdP outage và provisioning outage có runbook.
- [ ] Cutover identity có crosswalk, pilot, rollback và kiểm tra orphan account.
- [ ] Audit/SIEM ghi đủ login, provisioning, role change và privileged action.
- [ ] SIT/UAT bao gồm negative case, timeout, event ordering và access scope.
- [ ] Process Owner, Security, HR, ERP Owner và Operations ký nghiệm thu.

**Ghi nhớ:** IdP xác thực danh tính; SSO chuyển kết quả xác thực đó đến ứng dụng; provisioning đưa account và thuộc tính vào ERP; authorization trong ERP quyết định người dùng được làm gì. Vòng đời Joiner–Mover–Leaver giữ các quyền thay đổi theo quan hệ và nhiệm vụ thực tế. Tích hợp chỉ hoàn chỉnh khi account, role, session, quyền đặc quyền, đối tác bên ngoài và bằng chứng đối soát đều được quản lý từ đầu đến cuối.
