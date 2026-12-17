# Kiểm tra cấu hình lệch giữa UAT với production

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **configuration drift** (cấu hình lệch) giữa môi trường kiểm thử chấp nhận người dùng (UAT) và môi trường production, phân biệt sai lệch ngoài ý muốn với khác biệt theo môi trường đã được thiết kế.
2. Xác định các lớp cấu hình ERP cần so sánh: phiên bản ứng dụng, module, tham số, workflow, vai trò, tích hợp, lịch chạy, database, hạ tầng và thiết lập vận hành.
3. Xây dựng **baseline cấu hình** và manifest release để biết chính xác cấu hình nào đã được kiểm thử, phê duyệt và triển khai.
4. Thực hiện so sánh có kiểm soát, phân loại mức độ sai lệch, đánh giá tác động và truy vết đến yêu cầu, test case, thay đổi và người phê duyệt.
5. Quản lý biến môi trường, endpoint và secret mà không làm lộ thông tin xác thực hoặc sao chép nhầm dữ liệu UAT sang production.
6. Thiết kế quy trình đưa cấu hình từ UAT sang production, kiểm tra trước/sau triển khai, xử lý drift khẩn cấp và rollback an toàn.
7. Tổ chức bằng chứng nghiệm thu và giám sát sau go-live để phát hiện cấu hình production thay đổi ngoài baseline.

Bài thuộc chương **Môi trường và phát hành** của **ERP_IMPLEMENTATION**. Module tập trung lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Việc kiểm tra cấu hình lệch giữa UAT và production bảo đảm kết quả đã được người dùng chấp nhận có thể được tái hiện trong môi trường vận hành với những khác biệt được kiểm soát và phê duyệt.

## 1. Configuration drift là gì?

**Configuration drift** là tình trạng cấu hình thực tế của một môi trường khác với cấu hình chuẩn hoặc trạng thái mong đợi đã được phê duyệt. Trong dự án ERP, drift có thể xuất hiện khi:

- Một người sửa workflow trực tiếp trên production để xử lý sự cố nhưng không cập nhật baseline.
- Tham số ngưỡng phê duyệt trên UAT là 50 triệu, còn production là 100 triệu do nhập sai khi triển khai.
- UAT sử dụng module hoặc bản vá khác production, làm hành vi giao dịch không giống nhau.
- Một endpoint tích hợp được đổi nhưng không cập nhật manifest và kiểm thử liên quan.
- Vai trò người dùng được cấp thêm quyền trực tiếp trên production sau go-live.
- Job đồng bộ hoặc scheduler được bật ở UAT nhưng bị tắt ở production, hoặc ngược lại.
- Một bản triển khai cập nhật mã ứng dụng nhưng bỏ sót cấu hình database, report template hay tham số bảo mật.

Không phải mọi khác biệt giữa UAT và production đều là drift. Hai môi trường thường cần khác nhau ở **địa chỉ endpoint, tài khoản dịch vụ, secret, dung lượng, dữ liệu, lịch bảo trì và mức giám sát**. Những khác biệt này phải được định nghĩa, quản lý và kiểm tra như một phần của cấu hình theo môi trường.

**Mục tiêu không phải làm hai môi trường giống hệt nhau về mọi giá trị.** Mục tiêu là bảo đảm cùng một release và quy tắc nghiệp vụ được triển khai nhất quán; khác biệt có chủ đích được khai báo, bảo vệ và kiểm thử tương ứng.

### 1.1. Phân biệt ba trạng thái

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Parity có kiểm soát** | Những thành phần cần giống nhau cùng một baseline; giá trị khác môi trường được khai báo và xác nhận. | Cùng phiên bản ERP, workflow và role model; endpoint UAT và production khác nhau theo manifest. |
| **Expected environment difference** | Khác biệt được thiết kế, có lý do, owner và cách kiểm thử. | UAT dùng API sandbox; production dùng API chính thức với secret riêng. |
| **Unapproved drift** | Thực tế khác baseline hoặc allowlist mà không có quyết định hợp lệ. | Người dùng production tự thêm quyền duyệt hoặc thay đổi ngưỡng không có phê duyệt. |

Khi phát hiện khác biệt, không tự động kết luận đó là lỗi. Trước tiên cần biết nó có nằm trong danh sách khác biệt được phê duyệt hay không, có ảnh hưởng hành vi nghiệp vụ/bảo mật/vận hành không và ai chịu trách nhiệm.

## 2. Vì sao UAT và production phải được so sánh?

UAT là môi trường để người dùng nghiệp vụ kiểm tra quy trình, dữ liệu, quyền và kết quả trước khi chấp nhận. Production là nơi giao dịch thật được thực hiện và có tác động tài chính, kho, khách hàng, nhà cung cấp và báo cáo chính thức.

Nếu cấu hình hai môi trường lệch ngoài dự kiến, một test PASS ở UAT có thể không còn giá trị khi triển khai:

- UAT có rule chặn đơn vượt hạn mức, production không có.
- UAT dùng đúng timezone, production lệch múi giờ khiến ngày chứng từ hoặc lịch batch sai.
- UAT có tài khoản dịch vụ được cấp quyền đọc/ghi đúng phạm vi, production dùng tài khoản khác với quyền quá rộng hoặc thiếu quyền.
- UAT gửi thông điệp vào WMS sandbox và nhận ACK, production trỏ nhầm endpoint hoặc không có chứng thư hợp lệ.
- UAT có worker và scheduler chạy, production thiếu worker nên queue tăng liên tục.
- UAT có đủ dung lượng hoặc index, production bị chậm do dữ liệu lớn và cấu hình database khác.

Các hệ quả có thể là giao dịch sai, mất/trùng dữ liệu, vi phạm SoD, lỗi đối soát, gián đoạn dịch vụ hoặc phải rollback. Vì vậy, so sánh cấu hình phải là **một hoạt động trong quản lý release và cutover**, không chỉ là việc kiểm tra của đội hạ tầng trước ngày go-live.

## 3. Những lớp cấu hình cần kiểm tra

Không nên chỉ so sánh file cấu hình ứng dụng. ERP là một hệ thống gồm ứng dụng, database, tích hợp, danh tính, dữ liệu, hạ tầng và hoạt động nền.

| Lớp | Ví dụ cần đối chiếu | Sai lệch có thể gây ra |
|---|---|---|
| **Ứng dụng và phiên bản** | Version/build, patch, module, custom app, extension, dependency | Hành vi khác nhau, lỗi tương thích, test không còn đại diện. |
| **Tham số nghiệp vụ** | Ngưỡng duyệt, dung sai nhận hàng, chính sách tồn, tiền tệ, kỳ kế toán | Đơn được duyệt sai, số liệu hoặc trạng thái sai. |
| **Workflow và trạng thái** | Bước duyệt, điều kiện chuyển trạng thái, timeout, escalation | Giao dịch bị bỏ qua kiểm soát hoặc mắc kẹt. |
| **Vai trò và quyền** | Role, permission set, phạm vi pháp nhân/kho, SoD, quyền admin | Truy cập trái phép hoặc người dùng không thể làm việc. |
| **Dữ liệu chủ/cấu trúc tổ chức** | Company, warehouse, UOM, chart of accounts, tax setup, numbering | Giao dịch vào sai pháp nhân/kho hoặc mapping sai. |
| **Tích hợp** | API URL, contract/schema, mapping, timeout, retry, idempotency, certificate | Mất, trùng hoặc sai thông điệp. |
| **Job và scheduler** | Worker count, lịch chạy, timezone, queue, batch window | Tác vụ không chạy, chạy trùng hoặc tranh tài nguyên. |
| **Database** | Version, schema/migration, extension, index, connection pool, collation | Lỗi truy vấn, dữ liệu không tương thích, hiệu năng khác. |
| **Hạ tầng và network** | CPU/RAM, storage, DNS, proxy, firewall, TLS, load balancer | Hiệu năng, kết nối hoặc availability khác UAT. |
| **Báo cáo và biểu mẫu** | Report definition, template, công thức, định dạng, quyền export | Báo cáo sai, khác cách tính hoặc lộ dữ liệu. |
| **Bảo mật và audit** | SSO, MFA, session, password policy, audit log, secret reference | Rủi ro truy cập, thiếu truy vết hoặc lộ thông tin. |
| **Vận hành và phục hồi** | Backup schedule, retention, monitoring, alert, RTO/RPO, runbook | Không phát hiện hoặc không khôi phục được sự cố. |

Mỗi lớp có owner khác nhau. Ví dụ, IT có thể quản lý endpoint và chứng thư, nhưng chủ quy trình mới có thẩm quyền xác nhận ngưỡng duyệt và quy tắc nghiệp vụ. Không để một nhóm tự phê duyệt toàn bộ sai lệch chỉ vì họ có quyền kỹ thuật.

## 4. Baseline cấu hình và manifest release

**Baseline cấu hình** là trạng thái được xác định, quản lý phiên bản và phê duyệt để làm chuẩn so sánh. Nó cần đủ thông tin để trả lời: release nào đã được UAT chấp nhận, cấu hình nào đã được kiểm thử, giá trị nào khác nhau theo môi trường và ai duyệt các khác biệt đó.

### 4.1. Nội dung baseline

Một baseline ERP có thể gồm:

- Tên sản phẩm, phiên bản, build, patch và danh sách module.
- Mã release, mã commit hoặc artifact ID của ứng dụng/custom app.
- Export cấu hình nghiệp vụ và workflow theo cơ chế được sản phẩm hỗ trợ.
- Role/permission matrix và quy tắc SoD đã phê duyệt.
- Danh mục cấu hình tổ chức, kho, tiền tệ, UOM và tham số nghiệp vụ thuộc phạm vi release.
- Định nghĩa tích hợp, schema, mapping, timeout/retry và định danh endpoint.
- Lịch job, scheduler, worker và tham số queue.
- Database schema/migration version và các thành phần phụ thuộc.
- Manifest biến môi trường: tên biến, mục đích, nơi cấp và phiên bản secret reference; không chứa plaintext secret.
- Cấu hình hạ tầng/IaC, DNS, network, certificate reference và tài nguyên.
- Test evidence, kết quả SIT/UAT, quyết định gap, danh sách lỗi tồn và phê duyệt.
- Danh sách khác biệt dự kiến giữa UAT và production, lý do, owner, cách xác minh và người duyệt.

### 4.2. Manifest release mẫu

Ví dụ dưới đây chỉ mô tả cấu trúc hồ sơ. Các giá trị placeholder phải được thay bằng thông tin của dự án:

~~~yaml
release_id: ERP-REL-2026-04
service: ERP
application:
  product_version: VERSION_DA_XAC_NHAN
  build_id: BUILD_ID_DA_KHOA
  custom_extensions:
    - name: purchase-approval-extension
      version: 1.4.2

database:
  engine_version: VERSION_DA_XAC_NHAN
  schema_migration: MIGRATION_ID
  backup_reference: BACKUP_ID

configuration:
  business_rules_baseline: CFG-BUS-014
  workflow_baseline: WF-008
  role_matrix: ROLE-BASELINE-003
  integration_contract: API-CONTRACT-012
  scheduler_profile: JOB-PROFILE-002

environment_differences:
  - key: WMS_API_BASE_URL
    uat_value_ref: UAT_ENDPOINT_REFERENCE
    production_value_ref: PROD_ENDPOINT_REFERENCE
    reason: Different environment endpoint
    owner: Integration_Lead
  - key: ERP_DB_PASSWORD
    value_source: Secret_Manager
    uat_secret_ref: UAT_SECRET_VERSION
    production_secret_ref: PROD_SECRET_VERSION
    reason: Separate credentials per environment
    owner: Platform_Operations

approval:
  uat_signoff: UAT_SIGNOFF_ID
  change_record: CHANGE_ID
  production_approval: PENDING_OR_APPROVED
~~~

Manifest là **hồ sơ kiểm soát**, không phải file cấu hình có thể áp dụng trực tiếp. Không đưa password, token, private key hoặc giá trị bí mật vào Git, ticket, biên bản hoặc output so sánh. Lưu tham chiếu đến secret manager/vault và version của secret theo chính sách.

### 4.3. Baseline phải gắn với release đã thử

Nếu UAT test trên build A nhưng production triển khai build B, việc hai môi trường có cùng tên module chưa đủ chứng minh tương đương. Cần xác định artifact được tạo một lần và được promote qua các môi trường theo quy trình đã kiểm soát, hoặc có bằng chứng tái lập cho artifact cuối cùng.

Tương tự, nếu cấu hình workflow được sửa sau khi UAT ký, phải đánh giá tiêu chí và test bị ảnh hưởng, tạo baseline mới hoặc phát hành change có kiểm soát. **Không sửa trực tiếp cấu hình UAT sau ký nghiệm thu rồi vẫn dùng kết quả cũ cho production.**

## 5. Khác biệt nào được phép giữa UAT và production?

Một số khác biệt là bắt buộc. Điều quan trọng là **khai báo trước, giới hạn phạm vi và xác minh hành vi tương đương**.

| Thành phần | UAT | Production | Cách kiểm soát |
|---|---|---|---|
| Endpoint tích hợp | Sandbox/test endpoint | Endpoint chính thức | Cùng contract/schema và mapping; kiểm tra URL, TLS, quyền, timeout và ACK. |
| Credentials/secrets | Tài khoản riêng cho test | Tài khoản riêng production | Lưu trong secret manager; không sao chép giá trị giữa môi trường. |
| Dữ liệu | Dữ liệu giả lập/ẩn danh | Dữ liệu nghiệp vụ thật | Cùng cấu trúc và phân bố đại diện; kiểm soát quyền và bảo vệ dữ liệu. |
| Dung lượng | Có thể nhỏ hơn production | Theo sizing production | Ghi sai khác và bổ sung test năng lực trên môi trường phù hợp. |
| Logging | Có thể chi tiết hơn để test | Theo chính sách vận hành/bảo mật | Cùng khả năng truy vết trọng yếu; tránh lộ dữ liệu nhạy cảm. |
| Monitoring/alert | Có thể dùng kênh test | Kênh trực production | Kiểm tra ngưỡng, người nhận, escalation và runbook. |
| Email/SMS | Sandbox hoặc chặn gửi ngoài | Nhà cung cấp chính thức | Test routing và template; xác nhận recipient/approval trước bật. |
| Job schedule | Lịch test có thể rút ngắn | Lịch nghiệp vụ thật | So sánh logic, timezone, dependency; kiểm soát bật/tắt job khi cutover. |
| SSO/identity | Identity provider test | Identity provider production | Cùng policy/claim/role mapping; xác minh tài khoản và MFA thực tế. |
| Backup/DR | Bản test và lịch riêng | Chính sách retention/DR chính thức | Thử restore, kiểm tra phạm vi dữ liệu và quyền. |

Ví dụ, UAT có thể dùng WMS sandbox còn production dùng WMS thật. Đây là khác biệt hợp lệ nếu endpoint production đã được xác nhận, schema và mapping tương thích, chứng thư và quyền được cấu hình, test kết nối có kiểm soát và quy trình xử lý lỗi đã được phê duyệt.

Ngược lại, **ngưỡng duyệt mua hàng, quy tắc SoD, logic tính giá, công thức báo cáo và điều kiện ghi nhận giao dịch** thường phải giữ cùng hành vi đã được chấp nhận. Nếu khác do chính sách production thực sự khác, cần yêu cầu/tiêu chí riêng và phê duyệt, không coi đó là khác biệt môi trường thông thường.

## 6. Cách kiểm tra cấu hình lệch có hệ thống

Một phép so sánh tốt phải so đúng thành phần, đúng phiên bản, đúng nguồn chuẩn và tránh kết luận sai từ những khác biệt được phép.

### 6.1. Xác định nguồn cấu hình chuẩn

Nguồn chuẩn có thể gồm:

- Repository cấu hình/IaC đã được review và gắn tag.
- Export cấu hình ứng dụng từ phiên bản ERP đã khóa.
- Manifest release và danh sách artifact.
- Role matrix, quy trình TO-BE và quyết định fit-gap đã duyệt.
- Secret manager/vault lưu version và quyền truy cập.
- CMDB hoặc inventory hạ tầng có quản lý thay đổi.
- Change record và biên bản phê duyệt.

Không mặc định màn hình production hiện tại là chuẩn chỉ vì nó đang chạy. Nếu cấu hình production bị sửa ngoài quy trình, dùng nó làm nguồn chuẩn sẽ hợp thức hóa drift.

### 6.2. Thu thập trạng thái thực tế

Theo từng lớp, dùng cơ chế export/API/CLI hoặc công cụ quản trị **được sản phẩm và tổ chức hỗ trợ** để thu thập trạng thái. Ghi:

- Môi trường và thời điểm snapshot.
- Phiên bản sản phẩm, build, module và schema.
- Nguồn dữ liệu và quyền thực hiện export.
- Phạm vi đối tượng cấu hình.
- Những giá trị đã được chuẩn hóa hoặc loại bỏ khỏi so sánh.
- Hash/checksum của snapshot nếu phù hợp.
- Người thực hiện và nơi lưu bằng chứng.

Nếu cấu hình không thể export toàn bộ, ghi rõ phần nào được kiểm tra thủ công và bằng chứng tương ứng. Không tuyên bố “đã so sánh toàn bộ” khi mới kiểm tra vài tham số trên giao diện.

### 6.3. Chuẩn hóa trước khi diff

Hai export có thể khác về thứ tự phần tử, timestamp tạo, internal ID hoặc trường do môi trường tự sinh. Trước khi so sánh, cần chuẩn hóa:

- Sắp xếp danh sách theo khóa nghiệp vụ ổn định.
- Loại metadata không ảnh hưởng hành vi nếu đã được phê duyệt bỏ qua.
- Chuẩn hóa định dạng ngày giờ, locale và kiểu dữ liệu.
- Thay giá trị bí mật bằng trạng thái/reference/version, không so plaintext.
- Thay endpoint theo biến môi trường bằng nhãn logical endpoint, rồi kiểm tra giá trị thực với allowlist riêng.
- Giữ nguyên các trường có tác động nghiệp vụ, quyền hoặc bảo mật; không loại chúng để giảm số diff.

**Chuẩn hóa không được che giấu sai lệch.** Nếu một trường có thể thay đổi kết quả nghiệp vụ, phải đưa vào so sánh hoặc kiểm tra riêng.

### 6.4. Phân loại kết quả diff

| Loại kết quả | Ví dụ | Hành động |
|---|---|---|
| **Match** | Cùng rule, workflow version và role permission trong baseline. | Ghi nhận đạt. |
| **Expected difference** | Endpoint sandbox khác endpoint production theo allowlist. | Xác minh giá trị, quyền và kết nối; lưu phê duyệt. |
| **Unexpected drift** | Production thay ngưỡng duyệt từ 50 lên 100 triệu không có change record. | Đánh giá rủi ro, chặn release hoặc khôi phục theo quyết định. |
| **Missing configuration** | UAT có scheduler job nhưng production chưa được cấu hình. | Xác định tác động, bổ sung và test trước khi bật. |
| **Version mismatch** | Production thiếu patch/module đã được UAT kiểm thử. | Đồng bộ artifact/version và chạy lại test liên quan. |
| **Unable to compare** | Không export được quyền của một custom app. | Ghi limitation, kiểm tra thủ công hoặc yêu cầu công cụ/bằng chứng bổ sung. |

Không chỉ đếm số dòng diff. Một sai lệch ngưỡng duyệt duy nhất có thể nghiêm trọng hơn hàng trăm khác biệt metadata không ảnh hưởng hành vi.

## 7. Phân loại mức độ nghiêm trọng và quyết định xử lý

Có thể phân loại drift theo tác động, khả năng xảy ra và phạm vi ảnh hưởng. Thang dưới đây là gợi ý; dự án phải thống nhất ngưỡng và người có thẩm quyền.

| Mức | Đặc điểm | Ví dụ | Quyết định thường cần |
|---|---|---|---|
| **Critical** | Có thể gây mất dữ liệu, giao dịch tài chính sai, bypass kiểm soát trọng yếu, lộ dữ liệu hoặc ngừng dịch vụ nghiêm trọng. | Tắt kiểm soát duyệt thanh toán; dùng endpoint thanh toán sai; production thiếu certificate bắt buộc. | Dừng triển khai/bật chức năng bị ảnh hưởng, báo cấp incident/change, xử lý trước khi tiếp tục. |
| **High** | Ảnh hưởng đáng kể tới quy trình, quyền, tích hợp hoặc đối soát; có thể gây lỗi diện rộng. | Role kho có quyền duyệt điều chỉnh tồn; mapping API khác UAT. | Phân tích tác động, sửa và retest; chỉ chấp nhận ngoại lệ theo thẩm quyền. |
| **Medium** | Ảnh hưởng một phần người dùng/báo cáo hoặc hoạt động nhưng có kiểm soát bù trừ. | Report template khác phiên bản, một job thông báo chưa cấu hình. | Giao owner, hạn xử lý, kiểm tra tác động và quyết định có chặn release không. |
| **Low** | Khác biệt kỹ thuật không ảnh hưởng yêu cầu, bảo mật hoặc vận hành trọng yếu và đã được chứng minh. | Metadata tạo tự động, nhãn môi trường khác. | Ghi nhận, loại khỏi diff có lý do và theo dõi. |

**Không dùng mức “Low” để hợp thức hóa một sai lệch chưa hiểu rõ.** Nếu chưa biết tác động, phân loại tạm là chưa xác định và yêu cầu điều tra. Một drift liên quan đến quyền hoặc dữ liệu nhạy cảm cần được xem xét bởi đúng chủ thể bảo mật/kiểm soát.

### 7.1. Thông tin cần có trong một bản ghi drift

- Drift ID và release/environment.
- Thành phần, key cấu hình và giá trị mong đợi (không chứa secret).
- Giá trị thực tế hoặc reference an toàn.
- Nguồn baseline và thời điểm so sánh.
- Loại: expected, unexpected, missing, version mismatch hoặc unable to compare.
- Mức độ, quy trình/người dùng/dữ liệu bị ảnh hưởng.
- Nguyên nhân, người tạo thay đổi và change record nếu biết.
- Phương án xử lý, owner, deadline và test cần chạy lại.
- Người phê duyệt ngoại lệ/khôi phục và bằng chứng đóng.

## 8. Ví dụ xuyên suốt: sai lệch ngưỡng duyệt mua hàng

**Tình huống giả định:** Doanh nghiệp phân phối Sao Bắc triển khai ERP cho trụ sở và ba chi nhánh. Quy tắc đã được chủ quy trình duyệt và UAT ký:

- Đơn mua **trên 50.000.000 VND** phải chuyển tới Trưởng bộ phận phê duyệt.
- Người tạo đơn không được tự duyệt theo SoD.
- Khi đơn bị từ chối, hệ thống lưu người quyết định, thời điểm và lý do.
- Thay đổi nhà cung cấp hoặc tăng giá trị sau duyệt phải chạy lại bước phê duyệt theo chính sách.
- Không xét thuế và phí trong ví dụ này.

Trong UAT, tham số **PURCHASE_APPROVAL_THRESHOLD = 50.000.000**. Khi chuẩn bị production, đội triển khai phát hiện giá trị thực tế là **100.000.000**. Khác biệt này không có trong danh sách expected environment differences và không có change record.

### 8.1. Xác định tác động

| Giá trị đơn mua | Hành vi theo UAT baseline | Hành vi nếu production giữ 100 triệu | Kết luận |
|---:|---|---|---|
| 49.000.000 VND | Không cần cấp Trưởng bộ phận theo quy tắc ngưỡng | Không cần | Cùng hành vi ở ví dụ này |
| 50.000.000 VND | Không kích hoạt nếu quy tắc là “trên 50 triệu” | Không kích hoạt | Cùng hành vi ở ranh giới |
| 75.000.000 VND | Phải chờ Trưởng bộ phận | Có thể đi qua mà không cần cấp đó | **Sai lệch kiểm soát trọng yếu** |
| 100.000.000 VND | Phải chờ Trưởng bộ phận | Theo cách so sánh “trên 100 triệu”, không kích hoạt | Sai lệch |
| 120.000.000 VND | Phải chờ Trưởng bộ phận | Phải chờ Trưởng bộ phận | Cùng hành vi ở ví dụ này |

Với đơn **75.000.000 VND**, production có thể bỏ qua bước duyệt mà UAT đã kiểm thử. Đây là drift có tác động đến kiểm soát, không phải khác biệt cấu hình môi trường được phép.

### 8.2. Cách xử lý

1. Ghi drift, bảo toàn snapshot cấu hình production và xác định nguồn phát sinh thay đổi.
2. Đánh giá các giao dịch production đã đi qua trong thời gian tham số sai; xác định đơn nào có giá trị từ trên 50 đến 100 triệu đã được xử lý mà thiếu duyệt.
3. Báo chủ quy trình mua hàng, kiểm soát nội bộ và quản lý thay đổi; quyết định biện pháp tạm thời theo thẩm quyền.
4. Khôi phục tham số đúng baseline qua change có phê duyệt; không sửa trực tiếp mà không ghi dấu vết.
5. Kiểm tra lại role, workflow, ngưỡng và điều kiện duyệt sau thay đổi.
6. Chạy regression các ca dưới ngưỡng, bằng ngưỡng, trên ngưỡng; thử người tạo tự duyệt và sửa đơn sau duyệt.
7. Đối soát các giao dịch đã phát sinh, lưu quyết định xử lý và bằng chứng.
8. Cập nhật manifest/baseline nếu có quyết định thay đổi chính sách thực sự; không cập nhật baseline chỉ để làm diff biến mất.

### 8.3. Test case cần chạy lại

| Test ID | Đầu vào | Kết quả mong đợi |
|---|---|---|
| **CFG-PUR-01** | Đơn 49.000.000 VND | Không kích hoạt cấp duyệt vượt ngưỡng, nếu không có điều kiện khác. |
| **CFG-PUR-02** | Đơn đúng 50.000.000 VND | Không kích hoạt khi chính sách dùng toán tử “lớn hơn”. |
| **CFG-PUR-03** | Đơn 50.000.001 VND | Chuyển chờ Trưởng bộ phận. |
| **CFG-PUR-04** | Người tạo đơn thử tự duyệt | Bị từ chối theo SoD. |
| **CFG-PUR-05** | Tăng giá trị từ 45 lên 75 triệu sau duyệt | Yêu cầu duyệt lại theo chính sách. |
| **CFG-PUR-06** | Người dùng không có quyền thử thay tham số ngưỡng | Bị từ chối; thay đổi được audit. |

Test cần được thực hiện ở UAT trên baseline release và kiểm tra lại sau khi triển khai production theo phương pháp smoke test phù hợp. Nếu thay đổi ảnh hưởng đến các giao dịch đã phát sinh, cần kiểm tra phạm vi lịch sử và xử lý theo quyết định của chủ quy trình.

## 9. Kiểm soát biến môi trường và secret

Các giá trị nhạy cảm thường khác giữa UAT và production, nhưng **không được so sánh hoặc chia sẻ bằng plaintext**.

### 9.1. Những gì nên quản lý

- Tên biến/cấu hình, mô tả mục đích và service sử dụng.
- Nguồn cấp giá trị: secret manager, vault, hệ thống cấu hình hoặc pipeline.
- Reference/identifier và version của secret.
- Chủ sở hữu, quyền đọc/ghi, ngày hết hạn/rotation.
- Môi trường được phép dùng.
- Cách kiểm tra giá trị có được cấp đúng mà không hiển thị bí mật.
- Cách thu hồi khi release rollback hoặc nhân sự thay đổi.

### 9.2. Những gì không nên làm

- Không đưa password, token, private key, connection string có mật khẩu vào Git hoặc manifest công khai.
- Không copy secret từ UAT sang production để “đỡ phải cấu hình lại”.
- Không in toàn bộ environment variables trong log hoặc ticket.
- Không so sánh plaintext secret bằng diff thông thường.
- Không dùng chung tài khoản dịch vụ giữa môi trường nếu chính sách yêu cầu cô lập.
- Không ghi secret vào ảnh màn hình UAT hoặc biên bản cutover.

Thay vì so secret value, so **reference, quyền truy cập, trạng thái tồn tại, version, expiry và cơ chế rotation**. Khi cần kiểm tra kết nối, dùng test an toàn trả kết quả pass/fail và định danh endpoint, không xuất credential.

### 9.3. Ví dụ allowlist theo môi trường

| Key | Phần phải tương đương | Khác biệt được phép |
|---|---|---|
| WMS_API_BASE_URL | Contract, schema, mapping và cách xác nhận giao dịch | Host sandbox và host production |
| WMS_CLIENT_SECRET | Cơ chế cấp, quyền tối thiểu, rotation | Secret reference/version riêng |
| ERP_TIMEZONE | Quy tắc tính ngày nghiệp vụ đã duyệt | Chỉ khác nếu chính sách địa điểm thực sự yêu cầu và đã phê duyệt |
| PURCHASE_APPROVAL_THRESHOLD | Giá trị và logic nghiệp vụ đã baseline | Không được tự khác chỉ vì môi trường |
| SMTP_ENDPOINT | Template, rule gửi và logic thông báo | Sandbox mail gateway so với mail service production |
| LOG_LEVEL | Trường log trọng yếu và bảo vệ dữ liệu | UAT có thể chi tiết hơn nếu không lộ dữ liệu; production theo policy |
| BACKUP_RETENTION | Phạm vi dữ liệu và khả năng phục hồi yêu cầu | Lịch/retention có thể khác theo policy từng môi trường đã duyệt |

Allowlist phải có **owner và phê duyệt**, không phải danh sách “những thứ không muốn so”. Khi một key được thêm vào allowlist, cần ghi lý do và cách kiểm chứng nó không làm thay đổi hành vi nghiệp vụ trọng yếu.

## 10. Quy trình promote cấu hình từ UAT sang production

Mục tiêu là triển khai đúng **artifact và cấu hình đã được kiểm thử**, đồng thời áp các giá trị production-specific theo cách được kiểm soát.

~~~mermaid
flowchart TD
    A["Khóa yêu cầu và baseline release"] --> B["Build / export cấu hình có version"]
    B --> C["Deploy vào UAT"]
    C --> D["SIT / UAT / regression"]
    D --> E{"Đạt và được ký?"}
    E -- "Không" --> F["Sửa backlog/change"]
    F --> B
    E -- "Có" --> G["Đóng gói artifact + manifest"]
    G --> H["Pre-deployment diff production"]
    H --> I{"Drift và khác biệt đã duyệt?"}
    I -- "Không" --> J["Điều tra, xử lý, retest"]
    J --> H
    I -- "Có" --> K["Change approval / go-no-go"]
    K --> L["Promote artifact + inject config/secrets"]
    L --> M["Post-deployment verification"]
    M --> N{"Smoke test và đối soát đạt?"}
    N -- "Không" --> O["Incident / rollback hoặc forward-fix có duyệt"]
    N -- "Có" --> P["Đóng release, giám sát drift"]
~~~

### 10.1. Trước khi triển khai

- Khóa release ID, artifact/build, phiên bản module và database migration.
- Xác nhận UAT sign-off gắn với đúng baseline.
- Export cấu hình có thể quản lý phiên bản; lưu checksum và nơi lưu.
- Tạo danh sách environment-specific values/allowlist đã duyệt.
- So sánh production hiện tại với target baseline và ghi toàn bộ drift.
- Đánh giá tác động migration, quyền, endpoint, scheduler, batch và backup.
- Kiểm tra change window, người thực hiện, người phê duyệt, phương án rollback/restore.
- Xác nhận người dùng và đội hỗ trợ được thông báo.

### 10.2. Trong khi triển khai

- Dùng pipeline hoặc quy trình deployment được phê duyệt; hạn chế sửa tay.
- Promote đúng artifact đã qua UAT; không build lại khác nội dung nếu không có lý do và kiểm soát.
- Cấp giá trị production qua cơ chế an toàn; không copy file chứa secret từ UAT.
- Áp cấu hình theo thứ tự phụ thuộc: schema/migration, application, workflow/parameters, integrations, jobs và permissions theo kế hoạch release.
- Kiểm tra trạng thái từng bước và lưu log không chứa bí mật.
- Nếu phát hiện sai lệch ngoài kế hoạch, dừng ở điểm an toàn và báo người có quyền quyết định.

### 10.3. Sau khi triển khai

- Xác nhận version/build/module và cấu hình thực tế trùng release manifest.
- Kiểm tra endpoint, TLS/certificate, kết nối và quyền service account.
- Kiểm tra role/SoD với tài khoản đại diện; không chỉ dùng admin.
- Chạy smoke test giao dịch trọng yếu và xác nhận trạng thái ở hệ thống liên quan.
- Kiểm tra queue, scheduler, batch, log, alert và dashboard.
- Đối soát dữ liệu và giao dịch phát sinh trong cửa sổ triển khai.
- Xác nhận backup, monitoring, runbook và người trực.
- Ghi post-deployment diff; mọi khác biệt còn lại phải có owner và quyết định.
- Chủ release/đại diện nghiệp vụ ký xác nhận sau triển khai theo tiêu chí đã thống nhất.

Không coi pipeline exit code 0 là đủ để nghiệm thu. Deployment thành công về kỹ thuật nhưng workflow sai, quyền thiếu hoặc WMS chưa nhận giao dịch vẫn là release chưa đạt mục tiêu nghiệp vụ.

## 11. Kiểm tra drift trước, trong và sau go-live

| Thời điểm | Mục đích | Hoạt động |
|---|---|---|
| **Trước UAT** | Tạo baseline kiểm thử đáng tin | Kiểm tra version, cấu hình, dữ liệu, role và endpoint test. |
| **Sau UAT sign-off** | Khóa trạng thái đã được chấp nhận | Export baseline, checksum, ghi change freeze hoặc quy trình thay đổi có kiểm soát. |
| **Trước production deployment** | Phát hiện khác biệt đang tồn tại ở production | Pre-deployment diff, review allowlist, phân loại drift và xử lý. |
| **Trong deployment** | Ngăn thay đổi ngoài kế hoạch | Theo dõi pipeline, approval, log và trạng thái từng bước. |
| **Sau deployment** | Xác nhận target đã được áp dụng | Post-deployment diff, smoke test, role test, integration check và đối soát. |
| **Hypercare** | Phát hiện thay đổi phát sinh trong vận hành | Theo dõi config audit, job, quyền, endpoint và ngoại lệ. |
| **Định kỳ** | Bảo đảm baseline không bị trôi theo thời gian | Reconcile cấu hình, rà soát quyền, version, secret reference và thay đổi. |

### 11.1. Khi nào cần chạy lại test?

Không phải mọi diff đều yêu cầu chạy lại toàn bộ UAT. Cần phân tích **ảnh hưởng của key cấu hình**:

- Thay đổi ngưỡng phê duyệt → chạy lại ca biên, role, workflow và giao dịch liên quan.
- Thay đổi role/permission → chạy lại test được phép/bị từ chối và SoD.
- Thay đổi API mapping/schema → chạy lại SIT end-to-end, retry, duplicate và đối soát.
- Thay đổi timezone/scheduler → kiểm tra ngày nghiệp vụ, batch window và job.
- Thay đổi report formula → kiểm tra số liệu, tổng kiểm soát và quyền truy cập.
- Thay đổi database engine/schema hoặc index → chạy migration/compatibility/performance test phù hợp.
- Thay đổi secret/certificate/endpoint → kiểm tra kết nối, quyền, TLS và hành vi lỗi.

Nếu tác động rộng hoặc không thể xác định, mở rộng phạm vi regression. Quyết định thu hẹp test phải có lý do và người phê duyệt.

## 12. Xử lý drift phát hiện trên production

Khi thấy production khác baseline, không nên lập tức ghi đè cấu hình theo UAT. Cấu hình production có thể đã được thay đổi hợp lệ bằng emergency change hoặc chính sách mới. Cần quy trình xác minh.

1. **Bảo toàn bằng chứng:** lưu snapshot/export, thời điểm, môi trường và release ID.
2. **Đánh giá mức độ:** tác động nghiệp vụ, tài chính, quyền, bảo mật, tích hợp và availability.
3. **Xác định nguồn:** change record, audit log, pipeline, người thực hiện và sự cố liên quan.
4. **Khoanh vùng:** nếu có nguy cơ critical, hạn chế giao dịch/chức năng bị ảnh hưởng theo quy trình incident; không tự ý xóa dữ liệu.
5. **Chọn phương án:** khôi phục baseline, phát hành hotfix, giữ khác biệt có phê duyệt hoặc chuyển sang phương án dự phòng.
6. **Kiểm thử:** kiểm tra hành vi, quyền, dữ liệu và tích hợp chịu ảnh hưởng trên môi trường phù hợp.
7. **Phê duyệt:** chủ quy trình/IT/bảo mật/ban change control ký đúng phạm vi trách nhiệm.
8. **Triển khai và xác minh:** dùng change có kiểm soát, smoke test và post-deployment diff.
9. **Đóng sự cố:** ghi nguyên nhân gốc, giao hành động phòng ngừa, cập nhật baseline/manifest và test liên quan.

### 12.1. Emergency change

Sự cố production đôi khi đòi hỏi thay đổi khẩn cấp. Quy trình emergency change vẫn cần tối thiểu:

- Người có quyền tuyên bố và phê duyệt.
- Phạm vi thay đổi và rủi ro dự kiến.
- Snapshot/backup hoặc phương án khôi phục phù hợp.
- Người thực hiện và người kiểm tra độc lập nếu khả thi.
- Test tối thiểu trước/sau theo mức độ và điều kiện an toàn.
- Thời hạn rà soát hậu kiểm và cập nhật baseline chính thức.

Emergency change không phải lối đi để bỏ quản trị. Sau khi ổn định, phải ghi change record, cập nhật nguồn cấu hình, đánh giá test hồi quy và kiểm tra môi trường khác có cần nhận cùng thay đổi hay không.

## 13. Rollback và khôi phục cấu hình

**Rollback** là đưa release/cấu hình trở về trạng thái trước đó hoặc một trạng thái an toàn đã xác định. Không phải mọi thay đổi đều có thể rollback đơn giản.

Trước khi release cần phân loại:

- **Thay đổi có thể đảo ngược:** tham số hoặc workflow có snapshot/export và có thể khôi phục theo cách được hỗ trợ.
- **Thay đổi dữ liệu khó đảo ngược:** chứng từ đã ghi sổ, tồn kho đã xuất/nhận, số dư và thông điệp đã gửi sang hệ thống khác.
- **Database migration không tương thích ngược:** cần phương án restore, forward-fix hoặc migration bù; không giả định chỉ đổi lại binary là đủ.
- **Secret/certificate rotation:** cần quản lý version và thời điểm hết hiệu lực; rollback credential có thể không an toàn hoặc đã bị thu hồi.
- **Tích hợp:** thông điệp đã gửi có thể đã được hệ thống đích xử lý; cần đối soát và tránh gửi trùng khi khôi phục.

### 13.1. Checklist rollback

1. Trigger rollback là gì và ai có quyền quyết định?
2. Dữ liệu nào đã thay đổi sau deployment?
3. Có backup/snapshot nhất quán và đã kiểm tra khả năng phục hồi chưa?
4. Phiên bản ứng dụng cũ có tương thích schema mới không?
5. Tích hợp đã gửi giao dịch nào và trạng thái phía đích ra sao?
6. Có cần khóa giao dịch hoặc dừng scheduler/worker trước khi khôi phục không?
7. Cách kiểm tra sau rollback: login, giao dịch, số dư, file, queue và quyền?
8. Ai thông báo cho người dùng và đơn vị liên quan?
9. Sau rollback, lỗi và drift được ghi nhận/khắc phục thế nào?

Nếu rollback kỹ thuật có nguy cơ làm mất giao dịch đã ghi, phương án **forward-fix** có thể an toàn hơn, nhưng cần phân tích và phê duyệt. Không tự chọn rollback chỉ vì nó nhanh hơn.

## 14. Bằng chứng và báo cáo kiểm soát cấu hình

Một báo cáo so sánh nên đủ để người khác xem lại và hiểu tại sao release được phép triển khai.

### 14.1. Mẫu báo cáo drift

| Trường | Ví dụ |
|---|---|
| Release ID | ERP-REL-2026-04 |
| Baseline | CFG-BUS-014 / WF-008 / ROLE-BASELINE-003 |
| Environment | UAT → Production |
| Snapshot time | Ngày giờ và timezone |
| Component/key | PURCHASE_APPROVAL_THRESHOLD |
| Expected | 50.000.000 VND |
| Actual | 100.000.000 VND |
| Classification | Unexpected drift |
| Severity | Critical/High theo tiêu chí dự án |
| Impact | Đơn 75 triệu có thể không cần cấp duyệt theo baseline |
| Owner | ERP functional lead / chủ quy trình mua hàng |
| Action | Khôi phục tham số qua change và chạy lại test biên |
| Evidence | Export ID, change record, test result |
| Decision | Người phê duyệt và thời điểm |

Không ghi secret vào cột Expected/Actual. Với key nhạy cảm, chỉ ghi secret reference/version, trạng thái hợp lệ và kết quả test.

### 14.2. Bộ bằng chứng tối thiểu

- Release manifest và artifact/build ID.
- Snapshot UAT đã ký và snapshot production tại thời điểm so sánh.
- Quy tắc chuẩn hóa/allowlist, version và người duyệt.
- Báo cáo diff với phân loại, severity và tác động.
- Change record, exception approval hoặc biên bản xử lý.
- SIT/UAT/regression evidence liên quan.
- Deployment log và post-deployment verification.
- Kết quả đối soát nghiệp vụ/tích hợp sau triển khai.
- Danh sách drift tồn, owner, hạn và rủi ro chấp nhận.
- Chữ ký go/no-go và xác nhận bàn giao vận hành.

## 15. Những sai lầm thường gặp

**Sai lầm 1: Coi UAT và production phải giống hệt nhau.**  
Endpoint, secret, dữ liệu và năng lực hạ tầng có thể khác. Cần giữ cùng hành vi đã chấp nhận và quản lý khác biệt có chủ đích.

**Sai lầm 2: Chỉ so version ứng dụng.**  
Workflow, tham số, quyền, scheduler, mapping và database có thể lệch dù build giống nhau.

**Sai lầm 3: Dùng production làm baseline vì đó là môi trường đang chạy.**  
Nếu production đã có thay đổi không được phê duyệt, lấy nó làm chuẩn sẽ hợp thức hóa sai lệch. Baseline phải dựa vào release/decision đã duyệt.

**Sai lầm 4: So sánh secret bằng plaintext.**  
Làm lộ credential và tạo rủi ro bảo mật. So reference, version, quyền, expiry và kết quả kết nối an toàn.

**Sai lầm 5: Bỏ qua khác biệt được phép.**  
Một diff endpoint sandbox/production có thể là thiết kế đúng; cần allowlist có owner và kiểm thử thay vì xóa khỏi báo cáo không lý do.

**Sai lầm 6: Chỉ đếm số dòng khác nhau.**  
Một tham số ngưỡng duyệt có thể nghiêm trọng hơn nhiều metadata. Phải phân loại theo tác động.

**Sai lầm 7: Sửa trực tiếp production rồi quên cập nhật nguồn.**  
Lần deploy tiếp theo có thể ghi đè hoặc tái tạo lỗi. Emergency change cần hậu kiểm và cập nhật baseline.

**Sai lầm 8: Chỉ kiểm tra sau deploy bằng trạng thái service xanh.**  
Cần smoke test nghiệp vụ, quyền, tích hợp, queue, batch và đối soát.

**Sai lầm 9: Rollback mà không xem xét giao dịch đã phát sinh.**  
Dữ liệu đã ghi sổ hoặc thông điệp đã được hệ thống đích xử lý không thể đơn giản hoàn tác bằng việc quay binary.

**Sai lầm 10: Không có người sở hữu drift.**  
Báo cáo diff không tạo ra hành động nếu thiếu owner, deadline, người duyệt và bằng chứng đóng.

## 16. Bài tập thực hành: đánh giá sai lệch trước khi go-live

### Đề bài

Một doanh nghiệp giả định chuẩn bị phát hành **ERP-REL-07** từ UAT sang production. Baseline UAT đã được chủ quy trình ký với các điều kiện:

- Phiên bản ứng dụng **7.4.2**, module mua hàng/kho/kế toán cùng build đã ghi nhận.
- Đơn mua **trên 40.000.000 VND** phải được Trưởng bộ phận duyệt.
- Người tạo đơn không tự duyệt.
- Job đồng bộ WMS chạy mỗi **5 phút** và có giám sát lỗi.
- Endpoint UAT là sandbox; endpoint production là địa chỉ chính thức đã được phê duyệt riêng.
- UAT dùng secret riêng; production dùng secret reference riêng trong vault.
- Báo cáo đơn mua còn mở hiển thị số lượng đặt, nhận, còn lại và có thể truy ngược chứng từ.

Kết quả so sánh trước go-live:

| Mã | Thành phần | UAT baseline | Production thực tế |
|---|---|---|---|
| D-01 | Application build | 7.4.2 | 7.4.1 |
| D-02 | Ngưỡng duyệt mua | 40.000.000 VND | 40.000.000 VND |
| D-03 | Quyền tự duyệt | Người tạo không tự duyệt | Role Nhân viên mua hàng có quyền approve |
| D-04 | WMS scheduler | Mỗi 5 phút, alert bật | Mỗi 15 phút, alert tắt |
| D-05 | WMS endpoint | Sandbox | Production endpoint được phê duyệt |
| D-06 | Secret reference | UAT vault ref | Production vault ref riêng, còn hiệu lực |
| D-07 | Báo cáo đơn mua còn mở | Có trường số đặt/nhận/còn và link chứng từ | Thiếu trường số nhận và link chứng từ |

**Yêu cầu:**

1. Phân loại từng sai lệch là expected difference, match, unexpected drift, missing configuration hoặc version mismatch.
2. Xác định những mục nào cần chặn go-live và vì sao.
3. Đề xuất hành động khắc phục, người chịu trách nhiệm và test cần chạy lại cho từng drift.
4. Nêu cách kiểm tra D-05 và D-06 an toàn mà không lộ secret.
5. Sau khi sửa, liệt kê tối thiểu sáu kiểm tra post-deployment.

### Tự đối chiếu

| Mã | Phân loại | Nhận định và hành động |
|---|---|---|
| D-01 | **Version mismatch / unexpected drift** | Production đang thấp hơn build đã UAT; đồng bộ đúng artifact 7.4.2 hoặc đánh giá lại release và test. Không mặc định tương thích ngược. |
| D-02 | **Match** | Ngưỡng khớp baseline; vẫn cần test ca biên theo logic “trên 40 triệu”. |
| D-03 | **Critical/High unexpected drift** | Vi phạm SoD; role nhân viên có thể tự duyệt. Sửa ma trận quyền, rà người dùng bị ảnh hưởng và chạy test được phép/bị từ chối. |
| D-04 | **Unexpected drift / missing monitoring configuration** | Lịch 15 phút khác baseline 5 phút, alert tắt; có thể làm chậm đồng bộ và không phát hiện lỗi. Sửa lịch, bật giám sát, thử job và lỗi. |
| D-05 | **Expected environment difference** | Endpoint khác vì production endpoint đã phê duyệt. Vẫn phải kiểm tra DNS/TLS, contract, quyền, routing và giao dịch sandbox/production theo phương pháp được phép. |
| D-06 | **Expected environment difference** | Secret reference riêng là đúng thiết kế nếu còn hiệu lực, đúng quyền và được cấp cho service account. Kiểm tra version/expiry/permission và test kết nối an toàn, không in giá trị. |
| D-07 | **Missing configuration / unexpected drift** | Báo cáo production thiếu trường quan trọng so với baseline; bổ sung definition/permission, kiểm tra công thức và truy ngược chứng từ. |

**Go-live chưa nên được phê duyệt** khi D-01, D-03, D-04 và D-07 còn chưa xử lý. Đây là các sai lệch ảnh hưởng phiên bản, kiểm soát quyền, tích hợp và khả năng đối soát. D-05/D-06 là khác biệt dự kiến nhưng vẫn cần xác minh trước khi bật kết nối chính thức. D-02 đã match nhưng vẫn phải kiểm tra hành vi thực tế.

Hành động gợi ý:

- Release/DevOps: promote đúng build 7.4.2, kiểm tra artifact và regression.
- Chủ quy trình mua hàng + IT/bảo mật: sửa role, kiểm tra SoD và rà giao dịch đã phát sinh.
- Chủ tích hợp: đưa scheduler về 5 phút theo baseline, bật alert, thử thông điệp thành công/lỗi/retry và đối soát.
- Chủ báo cáo + key user: bổ sung trường số nhận và link, kiểm tra quyền, số liệu và truy ngược.
- Chủ tích hợp/bảo mật: xác minh endpoint production và secret reference qua metadata/health check an toàn, không hiển thị secret.

Post-deployment verification tối thiểu:

1. Xác nhận build, module và migration version đúng release.
2. Thử role nhân viên mua hàng không thể tự duyệt; người đúng quyền duyệt được.
3. Kiểm tra ngưỡng 40 triệu với ca dưới, bằng và trên ngưỡng.
4. Xác nhận scheduler chạy đúng lịch và alert được gửi đến owner.
5. Gửi giao dịch thử được phép qua WMS, xác nhận ACK nghiệp vụ, trạng thái và không trùng.
6. Xác nhận báo cáo có số đặt/nhận/còn và truy ngược chứng từ.
7. Kiểm tra log, queue, lỗi và retry không có backlog bất thường.
8. Đối soát giao dịch phát sinh trong cửa sổ triển khai và xác nhận backup/monitoring.
9. Lưu post-deployment diff, biên bản và người ký.

## 17. Checklist kiểm tra cấu hình UAT với production

1. **Baseline:** Có release ID, build, module, cấu hình, quyền, tích hợp và người phê duyệt không?
2. **Artifact:** Production có đúng artifact đã qua UAT không; checksum/build ID có khớp không?
3. **Tham số nghiệp vụ:** Ngưỡng, dung sai, timezone, tiền tệ, trạng thái và công thức có khớp baseline không?
4. **Workflow:** Bước duyệt, điều kiện chuyển trạng thái, timeout và escalation có đúng không?
5. **Phân quyền:** Role, SoD, phạm vi dữ liệu và quyền admin/service account có được so sánh không?
6. **Tích hợp:** Endpoint, contract, mapping, TLS, timeout, retry, idempotency và ACK nghiệp vụ có được xác minh không?
7. **Secret:** Có dùng reference/version đúng môi trường, còn hiệu lực và không lộ plaintext không?
8. **Job/scheduler:** Lịch, timezone, worker, queue, alert và owner có đúng không?
9. **Database/storage:** Version, schema, migration, index, dung lượng, backup và retention có phù hợp không?
10. **Báo cáo:** Định nghĩa, trường, công thức, phạm vi và truy vết chứng từ có tương đương không?
11. **Allowlist:** Mọi khác biệt theo môi trường có lý do, owner, test và phê duyệt không?
12. **Diff:** Có snapshot, chuẩn hóa, phân loại severity, limitation và bản ghi drift không?
13. **Change control:** Các sửa đổi production có change record, người duyệt, test và cập nhật baseline không?
14. **Post-deploy:** Có smoke test nghiệp vụ, quyền, tích hợp, batch, đối soát và giám sát không?
15. **Go/no-go:** Sai lệch trọng yếu đã đóng hoặc được quyết định đúng thẩm quyền; rủi ro tồn được ghi rõ chưa?

## Ghi nhớ

Kiểm tra cấu hình lệch UAT–production là quá trình xác nhận **release đã được kiểm thử có được triển khai với cùng hành vi nghiệp vụ và kiểm soát hay không**. Hãy quản lý baseline và manifest, so sánh theo từng lớp ứng dụng–tham số–workflow–quyền–tích hợp–database–hạ tầng–vận hành, phân biệt khác biệt môi trường có chủ đích với drift ngoài phê duyệt, bảo vệ secret và truy vết mọi thay đổi. Trước go-live cần xử lý các sai lệch trọng yếu; sau deploy phải kiểm tra nghiệp vụ, quyền, tích hợp, batch và đối soát. Một deployment hoàn tất kỹ thuật chưa đủ: production chỉ được xác nhận sẵn sàng khi **cấu hình thực tế, bằng chứng kiểm thử và trách nhiệm vận hành** cùng đáp ứng baseline đã duyệt.
