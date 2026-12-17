# Bàn giao mã nguồn, tài liệu cùng danh mục dependency

## 1. Mục tiêu và bối cảnh

Khi dự án ERP hoàn tất triển khai, trách nhiệm thường chuyển từ nhóm dự án và đối tác triển khai sang đội IT nội bộ, Application Support, Infrastructure, Security, Data/Integration và các Process Owner. Để hệ thống tiếp tục vận hành an toàn, bên nhận phải có đủ mã nguồn, cấu hình, tài liệu, công cụ build/deploy, thông tin dependency, quyền truy cập và kiến thức cần thiết để xử lý sự cố cũng như thực hiện thay đổi có kiểm soát.

Bàn giao không chỉ là gửi một file nén mã nguồn hoặc một thư mục tài liệu. Bên nhận phải có khả năng xác định phiên bản đang chạy, dựng lại hoặc triển khai đúng phiên bản, hiểu các thành phần phụ thuộc, kiểm tra rủi ro bảo mật và giấy phép, vận hành interface/job, khôi phục khi có lỗi và liên hệ đúng owner khi cần hỗ trợ.

Bài học này hướng dẫn lập và nghiệm thu gói bàn giao mã nguồn, tài liệu và danh mục dependency trong dự án ERP. Phạm vi có thể gồm cấu hình chuẩn, extension/customization, report, workflow, interface, API, script, database object, middleware, integration adapter, batch job và các thành phần do đối tác hoặc đội nội bộ phát triển.

Sau bài học, người học có thể:

- Xác định phạm vi, bên giao, bên nhận và thời điểm chuyển trách nhiệm.
- Lập inventory mã nguồn, extension, cấu hình, script và artifact triển khai.
- Bàn giao repository, commit/tag, build pipeline và release artifact có thể truy vết.
- Chuẩn hóa tài liệu kiến trúc, tích hợp, dữ liệu và vận hành.
- Lập dependency catalog/SBOM gồm package trực tiếp, gián tiếp và thành phần runtime.
- Kiểm tra version, license, nguồn cung cấp, trạng thái hỗ trợ, EOL và lỗ hổng đã biết.
- Bảo vệ secret, credential, certificate, key và quyền truy cập.
- Bàn giao monitoring, backup/restore, DR, runbook và quy trình incident/change.
- Tổ chức knowledge transfer và kiểm tra khả năng tự vận hành của bên nhận.
- Nghiệm thu bàn giao bằng bằng chứng, tiêu chí rõ và danh sách ngoại lệ có owner.

## 2. Bàn giao là chuyển giao khả năng vận hành

Một gói bàn giao đạt yêu cầu phải giúp bên nhận trả lời được các câu hỏi:

1. Thành phần nào đang chạy trong production và phiên bản nào?
2. Mã nguồn/configuration tương ứng nằm ở đâu, ai sở hữu và ai có quyền truy cập?
3. Có thể dựng lại, kiểm thử và phát hành đúng artifact đang chạy không?
4. Thành phần đó phụ thuộc package, runtime, database, middleware, API hoặc dịch vụ nào?
5. Dependency có license, support lifecycle và rủi ro bảo mật ra sao?
6. Khi job/interface lỗi, người trực phải kiểm tra gì và escalation cho ai?
7. Cách backup, restore, rollback và DR đã được thử nghiệm chưa?
8. Có known issue, workaround hoặc thay đổi chưa hoàn tất nào?
9. Ai chịu trách nhiệm sau ngày chuyển giao và SLA hỗ trợ là gì?
10. Bên nhận đã thực hành và chứng minh có thể xử lý các tác vụ vận hành chưa?

Bàn giao chỉ hoàn tất khi thông tin có thể truy xuất, quyền đã được cấp đúng, tài liệu khớp với phiên bản thực tế và đội nhận có thể thực hiện các thao tác thiết yếu. Một danh sách file dài nhưng không có owner, version hoặc cách sử dụng chưa phải là bàn giao vận hành.

## 3. Xác định phạm vi và ranh giới bàn giao

Trước khi thu thập artifact, lập scope statement xác định hệ thống và trách nhiệm được chuyển giao.

### 3.1. Phạm vi kỹ thuật

- ERP core configuration và module được triển khai.
- Custom code, extension, add-on và enhancement.
- Workflow, form, report, dashboard và output layout.
- API, interface, middleware, message broker và adapter.
- Batch job, scheduler, background worker và automation.
- Database schema, view, procedure, function và migration script.
- Data conversion, cleansing, mapping và reconciliation utility.
- Identity integration, role, permission và provisioning.
- Monitoring agent, logging, alert và operational script.
- CI/CD pipeline, build tool, deployment package và release artifact.
- Infrastructure-as-code/container/deployment manifest nếu có.
- License key/entitlement reference và thông tin hợp đồng liên quan.

### 3.2. Ranh giới trách nhiệm

Phải ghi rõ thành phần nào do doanh nghiệp, nhà cung cấp ERP, SI partner, cloud provider hoặc bên thứ ba quản lý. Với dịch vụ SaaS, bên nhận có thể nhận cấu hình, integration code, export và tài liệu quản trị nhưng không có quyền truy cập mã nguồn sản phẩm lõi. Không ghi một thành phần là “đã bàn giao source” nếu hợp đồng chỉ cho phép cấu hình hoặc sử dụng dịch vụ.

### 3.3. Ngoài phạm vi

Ghi rõ những gì không được chuyển giao hoặc không thuộc quyền sở hữu của doanh nghiệp, ví dụ source code độc quyền của vendor, dữ liệu bên thứ ba bị hạn chế, credential cá nhân hoặc công cụ chưa được cấp phép. Với mỗi mục ngoài phạm vi, ghi nơi quản lý, đầu mối hỗ trợ và cách yêu cầu truy cập hợp lệ.

## 4. Vai trò và trách nhiệm trong bàn giao

| Vai trò | Trách nhiệm |
| --- | --- |
| Project Manager/Cutover Manager | Điều phối kế hoạch, phạm vi, lịch và quyết định bàn giao |
| Solution/Technical Architect | Xác nhận kiến trúc, dependency và thiết kế kỹ thuật |
| Development Lead/SI Partner | Bàn giao source, build, customization và technical documentation |
| ERP/Application Owner | Nhận quyền sở hữu ứng dụng, release và vận hành |
| Infrastructure/Cloud Operations | Nhận runtime, network, storage, backup và monitoring |
| Integration Lead | Nhận API, interface, queue, certificate và runbook |
| Data Owner/Data Lead | Nhận data mapping, data job, lineage và đối soát |
| Security/IAM | Kiểm tra quyền, secret, vulnerability và license/security evidence |
| Procurement/Legal | Xác nhận hợp đồng, quyền sở hữu trí tuệ, license và support entitlement |
| Service Desk/AMS Provider | Nhận ticket category, SLA, escalation và support procedure |
| Process Owner/Business Owner | Xác nhận tài liệu nghiệp vụ, quy trình và trách nhiệm vận hành |

Bên giao chịu trách nhiệm cung cấp thông tin đầy đủ và giải thích các thành phần do mình phát triển. Bên nhận chịu trách nhiệm kiểm tra khả năng truy cập, tính đầy đủ và thực hiện thử các thao tác vận hành. Các nội dung pháp lý/license cần được Procurement/Legal xác nhận, không chỉ dựa trên lời xác nhận của developer.

## 5. Lập inventory mã nguồn và thành phần tùy biến

Inventory là danh sách có cấu trúc của các thành phần được bàn giao. Mỗi mục cần có định danh ổn định và owner.

### 5.1. Trường inventory đề xuất

| Trường | Nội dung |
| --- | --- |
| Component ID | Mã duy nhất |
| Component name | Tên thành phần |
| Type | Core config, extension, report, API, job, script, DB object... |
| Business process | P2P, O2C, inventory, finance, manufacturing... |
| Description | Mục đích và hành vi |
| Repository/path | Nơi lưu source hoặc cấu hình |
| Version/commit/tag | Phiên bản được bàn giao |
| Production reference | Release đang chạy hoặc deployment ID |
| Owner | Nhóm chịu trách nhiệm |
| Vendor/developer | Bên phát triển hoặc cung cấp |
| Dependencies | Các thành phần cần có |
| Environment | DEV, TEST/UAT, PRE-PROD, PROD |
| Criticality | Mức độ quan trọng nghiệp vụ |
| Documentation | Tài liệu liên quan |
| Support status | In support, deprecated, EOL hoặc cần xác minh |
| Handover status | Chưa bàn giao, đã bàn giao, đã kiểm chứng |

### 5.2. Phân loại thành phần

- **Configuration:** tham số, workflow rule, form, role mapping và cấu hình ứng dụng.
- **Customization/extension:** code bổ sung, plugin, event handler hoặc enhancement.
- **Integration:** API client/provider, mapping, adapter, queue consumer/producer.
- **Data utility:** import/export, cleansing, migration, reconciliation và archival script.
- **Reporting/analytics:** report definition, query, semantic model, dashboard và schedule.
- **Operations:** health check, monitoring, backup helper, restart/cleanup script.
- **Database:** schema, index, view, procedure, trigger và migration/version script.
- **Deployment:** package, manifest, pipeline definition, container image và infrastructure template.

Không bỏ sót những thành phần nhỏ chỉ vì chúng không nằm trong repository chính. Một scheduled script hoặc certificate renewal job có thể là dependency trọng yếu của quy trình cuối kỳ.

## 6. Bàn giao repository và lịch sử phiên bản

Bên nhận phải truy xuất được đúng source tương ứng với release đang chạy.

### 6.1. Nội dung cần bàn giao

- URL/path repository và nhóm/project chứa repository.
- Default branch và branch strategy.
- Release tag, commit hash và build number.
- Lịch sử commit và pull/merge request quan trọng.
- Submodule, Git LFS hoặc external source reference.
- Repository của script, configuration và infrastructure-as-code.
- Quy tắc branch protection, review và approval.
- Quyền read/write/admin theo vai trò.
- Hướng dẫn clone, checkout và xác minh version.
- Quy trình backup/archive repository nếu áp dụng.

### 6.2. Liên kết source với production

Mỗi deployment phải truy vết được:

`Production deployment → Release artifact → Build ID → Commit/tag → Repository`

Nếu có nhiều component version khác nhau, lưu manifest release thể hiện phiên bản từng component. Không chỉ ghi “version 1.0” nếu không thể xác định commit hoặc artifact cụ thể.

### 6.3. Kiểm tra khả năng dựng lại

Bên nhận nên thực hiện một lần clone/checkout và build trong môi trường được phép. So sánh artifact tạo ra với release artifact đã bàn giao theo cách phù hợp với công nghệ. Nếu build không deterministic hoặc có file được ký/đóng gói lại, ghi rõ lý do và cách xác minh integrity thay thế.

Không đưa password, private key, token hoặc secret vào repository để “giúp build chạy được”. Sử dụng secret manager và hướng dẫn cấp quyền.

## 7. Bàn giao build, release và deployment

Mã nguồn chỉ là một phần của khả năng triển khai. Cần bàn giao cả quy trình tạo artifact và đưa artifact vào môi trường.

### 7.1. Build information

- Ngôn ngữ, SDK, compiler và runtime version.
- Build tool, package manager và lệnh build.
- Lockfile và cấu hình package registry.
- Biến môi trường bắt buộc.
- Artifact output và naming convention.
- Test, lint, static analysis và security scan trong pipeline.
- Signing, checksum và provenance nếu áp dụng.
- Hướng dẫn xử lý build failure phổ biến.

### 7.2. Release/deployment information

- Release calendar và change window.
- Pipeline/job triển khai theo môi trường.
- Thứ tự deploy các component phụ thuộc.
- Database migration và schema compatibility.
- Configuration promotion và approval.
- Smoke test/health check sau deploy.
- Rollback/forward-fix procedure.
- Người phê duyệt và người thực hiện.
- Cách xác minh phiên bản thực tế sau release.

### 7.3. Artifact cần lưu

- Release package hoặc image.
- Build manifest.
- Checksum/signature.
- Deployment manifest.
- Release notes.
- Database migration scripts.
- Test evidence và approval record.
- Rollback package hoặc phương án khôi phục tương ứng.

Không xây lại artifact bằng dependency không rõ version rồi triển khai production. Release phải gắn với bộ source và dependency đã được kiểm tra.

## 8. Bàn giao tài liệu kiến trúc và thiết kế

Tài liệu cần giúp đội vận hành hiểu thành phần, ranh giới, luồng dữ liệu và điểm lỗi.

### 8.1. Tài liệu kiến trúc

- Context diagram và system landscape.
- Logical/physical architecture.
- Component diagram và deployment topology.
- Data flow và trust boundary.
- Network zone, endpoint và port cần thiết.
- Runtime/platform version.
- High availability, failover và scaling design.
- Environment matrix.
- External service/vendor dependency.
- Security architecture và identity flow.

### 8.2. Tài liệu thiết kế chi tiết

- Functional/technical specification.
- Configuration workbook.
- Customization/extension design.
- API/interface contract.
- Message schema và mapping.
- Database object/data model.
- Report definition và business calculation.
- Workflow/approval matrix.
- Error handling và retry semantics.
- Data lineage và source-to-target mapping.

### 8.3. Đồng bộ tài liệu với phiên bản

Mỗi tài liệu cần ghi owner, version, ngày cập nhật, component/release liên quan và trạng thái phê duyệt. Tài liệu “as-designed” phải được phân biệt với “as-built”. Khi có khác biệt, đội bàn giao phải cập nhật hoặc ghi rõ gap, owner và thời hạn.

## 9. Bàn giao tài liệu vận hành

Tài liệu vận hành phải trả lời được người trực cần làm gì khi một tình huống xảy ra.

| Tài liệu | Nội dung tối thiểu |
| --- | --- |
| Application operations guide | Khởi động/dừng, health check, trạng thái và log |
| Runbook | Triệu chứng, bước kiểm tra, hành động, xác minh và escalation |
| Job schedule | Job name, lịch, dependency, SLA và owner |
| Interface catalog | Sender/receiver, endpoint, auth, format, retry và monitoring |
| User/role guide | Role, scope, approval và quy trình yêu cầu quyền |
| Backup/restore guide | Phạm vi, RPO/RTO, restore order và xác minh |
| DR procedure | Điều kiện kích hoạt, failover, failback và liên lạc |
| Monitoring/alert guide | Metric, threshold, severity và người nhận |
| Incident/problem procedure | Phân loại, escalation, RCA và known error |
| Change/release procedure | Request, impact, test, approval, deploy và rollback |
| Batch/reconciliation guide | Đối soát, xử lý late data và chạy lại an toàn |
| Period-end guide | Lịch close, dependency, cutoff và sign-off |

Runbook không nên chỉ liệt kê câu lệnh. Cần có điều kiện tiên quyết, quyền cần thiết, cảnh báo side effect, cách xác minh thành công và tiêu chí dừng/escalation.

## 10. Danh mục dependency và SBOM

Dependency catalog mô tả những thành phần phần mềm, dịch vụ và nền tảng mà ERP hoặc extension phụ thuộc. Đây là cơ sở để xử lý nâng cấp, lỗ hổng, license, support lifecycle và khả năng dựng lại.

### 10.1. Phạm vi dependency

- Runtime: operating system, JVM/.NET/runtime, browser engine nếu có.
- Framework và library trực tiếp.
- Package gián tiếp/transitive.
- SDK, compiler, build tool và package manager.
- Database engine, driver và client library.
- Middleware, broker, connector và adapter.
- Container base image và system package.
- Agent, monitoring, backup và security tool.
- External API/SaaS/service.
- Font, template, report engine hoặc commercial component.
- ERP vendor add-on và certified integration component.

### 10.2. Dependency catalog khác source inventory

Source inventory trả lời “doanh nghiệp có những thành phần nào và ai sở hữu?”. Dependency catalog trả lời “thành phần đó cần những package/dịch vụ/nền tảng nào để build hoặc chạy?”. Một component có thể có hàng chục dependency trực tiếp và gián tiếp.

### 10.3. Trường dependency catalog

| Trường | Mô tả |
| --- | --- |
| Dependency ID | Định danh duy nhất |
| Name | Tên package/service/platform |
| Version | Version thực tế, không chỉ version mong muốn |
| Ecosystem/type | npm, Maven, NuGet, Python, OS package, database, SaaS... |
| Direct/transitive | Quan hệ trực tiếp hay gián tiếp |
| Parent component | Component/repository sử dụng |
| Environment | Build, test, runtime hoặc production |
| Source | Registry, vendor, repository hoặc URL chính thức |
| License | SPDX identifier hoặc điều khoản thương mại |
| Support/EOL | Trạng thái hỗ trợ và ngày EOL nếu biết |
| Vulnerability | CVE/advisory và trạng thái xử lý |
| Owner | Nhóm chịu trách nhiệm cập nhật |
| Usage | Mục đích sử dụng |
| Update policy | Cách theo dõi, kiểm thử và nâng cấp |
| Evidence | Lockfile, SBOM, scan report hoặc vendor statement |

### 10.4. Direct và transitive dependency

- **Direct dependency:** được khai báo trực tiếp bởi component.
- **Transitive dependency:** được package khác kéo vào.
- **Build-time dependency:** cần để compile/test/package nhưng không nhất thiết chạy production.
- **Runtime dependency:** cần khi ứng dụng đang hoạt động.
- **Optional/dev dependency:** chỉ dùng trong một số tính năng hoặc môi trường.

Không bỏ qua transitive dependency vì lỗ hổng có thể nằm ở package gián tiếp. Phải lưu cây dependency hoặc SBOM đủ để xác định package nào kéo thành phần đó vào.

## 11. Tạo và kiểm tra SBOM

SBOM (Software Bill of Materials) là danh mục thành phần phần mềm theo một định dạng có cấu trúc. Có thể sử dụng SPDX hoặc CycloneDX nếu phù hợp với công cụ và yêu cầu của doanh nghiệp.

### 11.1. SBOM nên gắn với artifact

Mỗi SBOM cần xác định:

- Sản phẩm/component và release.
- Artifact digest/checksum hoặc định danh build.
- Thời điểm tạo và công cụ tạo.
- Package name/version/ecosystem.
- Package supplier/author nếu có.
- Relationship/dependency tree.
- License/concluded license khi công cụ hỗ trợ.
- External reference và advisory.
- Phạm vi completeness và giới hạn phát hiện.

Không coi một SBOM tạo từ source branch hiện tại là SBOM của production nếu artifact production được build từ commit khác.

### 11.2. Kiểm tra chất lượng SBOM

- Đủ component thuộc phạm vi đã chọn.
- Version được khóa hoặc xác định chính xác.
- Không có package không rõ nguồn.
- Có quan hệ dependency trực tiếp/gián tiếp.
- Có thể đối chiếu với lockfile/build manifest.
- Gắn được với artifact/release.
- Có thời điểm và tool version.
- Các mục không xác định được phải được ghi rõ, không để trống rồi coi như không có rủi ro.

### 11.3. SBOM không thay thế vulnerability scan

SBOM cho biết có thành phần nào; vulnerability scan đối chiếu thành phần đó với dữ liệu advisory/CVE và cấu hình sử dụng. Cần lưu cả SBOM và kết quả scan, bao gồm ngày scan, nguồn dữ liệu, phạm vi và ngoại lệ.

## 12. Kiểm tra license, quyền sở hữu và support lifecycle

### 12.1. License và quyền sử dụng

Với từng dependency, xác định:

- License identifier hoặc điều khoản thương mại.
- Quyền dùng trong môi trường production.
- Nghĩa vụ notice/attribution hoặc source disclosure nếu có.
- Giới hạn số instance/user/core hoặc tenant.
- Quyền sửa đổi, phân phối và chuyển giao.
- Entitlement, subscription và ngày gia hạn.
- Bên sở hữu source code và quyền truy cập sau khi hợp đồng kết thúc.

Không tự kết luận một package “miễn phí” là không có nghĩa vụ license. License cần được Legal/Procurement hoặc bộ phận được ủy quyền xác nhận.

### 12.2. Support và EOL

- Version còn được vendor hỗ trợ hay không.
- Ngày hết hỗ trợ chính thức.
- Có bản vá bảo mật không.
- Có yêu cầu nâng cấp trước một mốc cụ thể không.
- Vendor có cam kết SLA hoặc extended support không.
- Có dependency nào đã ngừng phát triển hoặc không còn maintainer không.

Dependency EOL không nhất thiết buộc dừng hệ thống ngay, nhưng cần risk acceptance, biện pháp bù trừ, owner và kế hoạch thay thế có thời hạn.

## 13. Kiểm tra lỗ hổng và quản lý rủi ro dependency

### 13.1. Vulnerability review

Với mỗi CVE/advisory liên quan, ghi:

- CVE/advisory ID và nguồn thông tin.
- Dependency name/version bị ảnh hưởng.
- Severity/CVSS nếu có.
- Component và môi trường bị ảnh hưởng.
- Có thực sự sử dụng code path dễ bị ảnh hưởng không.
- Biện pháp: upgrade, patch, mitigation, disable feature hoặc isolate.
- Owner và due date.
- Kết quả retest/rescan.
- Người chấp nhận ngoại lệ nếu chưa thể sửa.

Không chỉ nhìn điểm CVSS. Mức ưu tiên còn phụ thuộc exposure, khả năng khai thác, dữ liệu/tác động nghiệp vụ và biện pháp bảo vệ đang có.

### 13.2. Xử lý dependency chưa rõ

Nếu package không có version, source hoặc license rõ:

1. Xác định nó đang được dùng ở đâu.
2. Tìm bằng chứng từ lockfile, build log, image scan hoặc vendor.
3. Xác định owner và mức criticality.
4. Không tự đoán license/version.
5. Đưa vào exception register.
6. Quyết định có chặn release, thay thế hoặc chấp nhận có thời hạn theo governance.

### 13.3. Theo dõi định kỳ sau bàn giao

Dependency catalog cần được cập nhật khi build/release thay đổi. Security/Platform team cần có lịch scan định kỳ và quy trình phản ứng khi có advisory mới. Catalog tĩnh tại ngày handover nhanh chóng lỗi thời nếu không có owner duy trì.

## 14. Cấu hình, secret và certificate

Bàn giao cấu hình phải giúp vận hành nhưng không làm lộ bí mật.

### 14.1. Cấu hình cần bàn giao

- Tên biến cấu hình và mục đích.
- Giá trị theo môi trường nếu không nhạy cảm.
- Nguồn quản lý cấu hình.
- Dependency giữa các biến.
- Default/allowed range.
- Cách thay đổi và kiểm tra.
- Người phê duyệt và lịch sử thay đổi.

### 14.2. Secret không ghi vào tài liệu hoặc repository

Không bàn giao plaintext password, API token, private key, signing key, database credential hoặc secret trong file đính kèm. Thay vào đó, bàn giao:

- Secret name/reference trong vault/secret manager.
- Owner và nhóm có quyền truy cập.
- Quy trình cấp/rotate/revoke.
- Cách ứng dụng lấy secret.
- Thời hạn và lịch gia hạn.
- Bằng chứng secret đã được chuyển quyền hoặc rotate an toàn.

Nếu credential từng được chia sẻ qua kênh không an toàn, phải rotate và xác minh credential cũ đã bị thu hồi.

### 14.3. Certificate và key

Lập danh mục certificate, issuer, subject, serial/fingerprint, mục đích, endpoint, owner, expiry và quy trình renewal. Không đưa private key vào catalog. Có alert trước ngày hết hạn và runbook gia hạn.

## 15. Bàn giao quyền truy cập và quản trị repository

- Danh sách nhóm và vai trò cần truy cập.
- Repository permission: read, contribute, maintain, admin.
- CI/CD permission và approval gate.
- Cloud/platform/database access theo least privilege.
- Service account owner và mục đích.
- Break-glass/emergency access và quy trình audit.
- MFA/SSO và quy tắc offboarding đối tác.
- Access review định kỳ.
- Quy trình yêu cầu quyền mới hoặc thu hồi quyền.

Khi kết thúc hợp đồng hoặc chuyển trách nhiệm, thu hồi tài khoản cá nhân của đối tác không còn nhiệm vụ; chuyển ownership các service account/repository theo quy trình; rotate secret nếu có khả năng đối tác đã biết credential dùng chung. Không xóa account/service trước khi xác nhận dependency và ownership đã chuyển.

## 16. Bàn giao interface, API và dữ liệu

### 16.1. Interface catalog

Mỗi interface nên có:

- Interface ID và business purpose.
- Sender, receiver và owner hai đầu.
- Protocol, endpoint và direction.
- Authentication/authorization method.
- Payload schema, mapping và version.
- Frequency, schedule hoặc event trigger.
- Timeout, retry, idempotency và ordering.
- Queue/topic/file location.
- Error handling, dead-letter và replay procedure.
- Monitoring, SLA và escalation contact.
- Data classification và retention.

Không ghi secret thật vào catalog; chỉ tham chiếu tới secret manager.

### 16.2. Data handover

- Data dictionary và business definition.
- Source-to-target mapping.
- Data lineage và transformation rule.
- Data owner/steward.
- Data quality rule và reconciliation.
- Retention, archival và purge policy.
- Batch schedule, cutoff và late-arriving handling.
- Known data issue và workaround.
- Quy trình sửa dữ liệu và audit.

### 16.3. Đối soát và replay

Bên nhận phải biết cách tra cứu trạng thái trước khi retry, cách tránh duplicate và cách xử lý thông điệp đến muộn/sai thứ tự. Với interface tài chính, phải có cách đối chiếu tổng, chi tiết, currency, document reference và posting state.

## 17. Bàn giao monitoring, backup, DR và runbook

### 17.1. Monitoring

Bàn giao metric, log, trace, dashboard và alert:

- Application availability và response time.
- Error/timeout rate.
- Queue depth và oldest message age.
- Batch duration, failure và missed schedule.
- Database health, storage và connection.
- Integration success/reject/duplicate.
- Certificate expiry và dependency availability.
- Backup status và restore test.
- Business KPI/reconciliation exception.

Mỗi alert phải có severity, owner, hành động đầu tiên và escalation path.

### 17.2. Backup và disaster recovery

- Phạm vi dữ liệu/cấu hình được backup.
- Frequency, retention và encryption.
- RPO/RTO đã phê duyệt.
- Restore order và dependency.
- DR site/region và failover criteria.
- Failback procedure.
- Bằng chứng restore/DR rehearsal.
- Owner và lịch test tiếp theo.

Chỉ có lịch backup không chứng minh có thể phục hồi. Bên nhận cần xem bằng chứng restore test và biết cách xác minh dữ liệu sau restore.

### 17.3. Runbook vận hành

Runbook cần có:

1. Triệu chứng và mức độ ảnh hưởng.
2. Điều kiện tiên quyết/quyền cần thiết.
3. Kiểm tra đầu tiên và log/metric cần xem.
4. Các hành động an toàn theo thứ tự.
5. Cảnh báo side effect và bước không được làm.
6. Cách xác minh kết quả.
7. Điều kiện dừng và escalation.
8. Link tới ticket/incident/architecture liên quan.
9. Người sở hữu và ngày cập nhật.

## 18. Known issues, technical debt và ngoại lệ

Không bàn giao một hệ thống với danh sách vấn đề bị ẩn trong email hoặc trí nhớ của nhóm dự án.

### 18.1. Exception register

| Trường | Nội dung |
| --- | --- |
| Issue ID | Mã tham chiếu |
| Description | Mô tả và cách tái hiện |
| Impact | Ảnh hưởng nghiệp vụ/kỹ thuật |
| Workaround | Cách xử lý tạm và rủi ro |
| Severity/Priority | Mức độ đã thống nhất |
| Owner | Người chịu trách nhiệm |
| Target date | Thời hạn xử lý |
| Dependency | Thành phần/đối tác liên quan |
| Acceptance | Ai chấp nhận rủi ro còn lại |
| Evidence | Ticket, log, test hoặc decision record |

### 18.2. Các loại vấn đề cần ghi

- Known defect và giới hạn chức năng.
- Technical debt và code chưa refactor.
- Dependency EOL hoặc vulnerability được chấp nhận có thời hạn.
- Interface chưa có monitoring đầy đủ.
- Tài liệu chưa hoàn thiện.
- Manual step hoặc workaround đang sử dụng.
- Performance/capacity limit.
- License/contract cần gia hạn.
- Migration/reconciliation issue còn theo dõi.

Không chuyển một issue Critical thành “known limitation” chỉ để ký bàn giao. Mỗi ngoại lệ phải có người chấp nhận đúng thẩm quyền và biện pháp giảm thiểu.

## 19. Knowledge transfer và shadow/reverse shadow

Tài liệu cần đi cùng thực hành. Tổ chức chuyển giao theo ba bước:

1. **Walkthrough:** bên giao giải thích kiến trúc, component, dependency, release, runbook và các sự cố thường gặp.
2. **Shadow:** bên nhận quan sát bên giao thực hiện một tác vụ vận hành thực tế hoặc diễn tập.
3. **Reverse shadow:** bên nhận tự thực hiện; bên giao quan sát, chỉ hỗ trợ khi có nguy cơ và đánh giá mức độc lập.

### 19.1. Chủ đề knowledge transfer

- Kiến trúc và luồng nghiệp vụ.
- Cách xác định version đang chạy.
- Clone/build/test/release theo quy trình.
- Cấu hình và secret manager.
- Interface, queue, retry và reconciliation.
- Batch/job và period-end dependency.
- Monitoring, incident và problem management.
- Backup/restore/DR.
- Dependency/SBOM/license/vulnerability.
- Change request, release và rollback.
- Known issue, technical debt và escalation.

### 19.2. Bằng chứng reverse shadow

Bên nhận cần chứng minh có thể:

- Tra cứu một deployment tới đúng commit/artifact.
- Dựng hoặc xác minh build theo hướng dẫn.
- Tìm dependency và license của component.
- Xác định CVE/exception liên quan.
- Kiểm tra trạng thái interface/job.
- Thực hiện một runbook hoặc diễn tập incident.
- Tạo change request và nêu các bước kiểm thử/rollback.
- Liên hệ đúng owner khi vượt thẩm quyền.

## 20. Quy trình bàn giao theo giai đoạn

### 20.1. Chuẩn bị

1. Chốt phạm vi và acceptance criteria.
2. Lập component/source/document/dependency inventory.
3. Chỉ định owner bên giao và bên nhận.
4. Xác nhận quyền sở hữu, hợp đồng và license.
5. Chuẩn bị repository, artifact và tài liệu.
6. Lập kế hoạch access transfer và secret rotation.
7. Lập lịch knowledge transfer và reverse shadow.

### 20.2. Kiểm tra và xác minh

1. Bên nhận kiểm tra repository và version.
2. Thử clone/build hoặc xác minh artifact.
3. Đối chiếu source với production release.
4. Kiểm tra dependency catalog/SBOM và vulnerability report.
5. Kiểm tra tài liệu architecture/operations.
6. Xác nhận access, certificate và secret reference.
7. Chạy thử runbook, backup/restore evidence và interface check.
8. Ghi gap vào exception register.

### 20.3. Chuyển trách nhiệm

1. Hai bên rà soát gap và phân loại blocker/exception.
2. Process Owner xác nhận tài liệu nghiệp vụ.
3. Security/Legal/Procurement xác nhận quyền và license.
4. Application/Operations Owner xác nhận khả năng vận hành.
5. Ký biên bản với danh sách artifact và version.
6. Chuyển ticket queue, escalation và support contact.
7. Thu hồi quyền đối tác không còn cần thiết.
8. Bắt đầu warranty/hypercare hoặc support SLA theo hợp đồng.

### 20.4. Sơ đồ luồng bàn giao

~~~~mermaid
flowchart TD
    A["Chốt scope và owner"] --> B["Thu thập source, docs, artifacts"]
    B --> C["Lập dependency catalog/SBOM"]
    C --> D["Kiểm tra security, license và version"]
    D --> E["Bên nhận clone/build/verify"]
    E --> F["Walkthrough và shadow"]
    F --> G["Reverse shadow và runbook test"]
    G --> H{"Acceptance criteria đạt?"}
    H -->|Chưa| I["Ghi gap, owner và deadline"]
    I --> B
    H -->|Đạt| J["Ký biên bản và chuyển trách nhiệm"]
    J --> K["Thu hồi quyền cũ, kích hoạt support"]
~~~~

## 21. Tiêu chí nghiệm thu gói bàn giao

### 21.1. Source và release

- Inventory bao phủ thành phần thuộc phạm vi.
- Repository truy cập được bởi đúng nhóm.
- Release tag/commit/build ID khớp phiên bản production.
- Artifact, checksum và deployment instruction được lưu.
- Bên nhận có thể checkout và xác minh build.
- Script/configuration/database object có owner và version.
- Không chứa secret plaintext hoặc credential không kiểm soát.

### 21.2. Tài liệu

- Architecture và as-built diagram được cập nhật.
- Interface/API/data mapping có version và owner.
- Runbook, schedule, backup/DR và monitoring có thể thực hiện.
- Known issue, workaround và technical debt được khai báo.
- Tài liệu có ngày, owner, version và nơi lưu chính thức.

### 21.3. Dependency

- Catalog/SBOM gắn với release/artifact.
- Direct và transitive dependencies được bao phủ theo phạm vi công cụ.
- Version, source và environment được xác định.
- License/support/EOL được rà soát.
- Vulnerability scan có ngày, nguồn và trạng thái xử lý.
- Exception có owner, due date và người chấp nhận.

### 21.4. Vận hành và tổ chức

- Bên nhận có quyền cần thiết theo least privilege.
- Secret/certificate được chuyển giao hoặc rotate an toàn.
- Reverse shadow đạt cho tác vụ trọng yếu.
- Monitoring, incident, change và escalation hoạt động.
- Backup/restore/DR có bằng chứng.
- Support owner, SLA và warranty được xác nhận.
- Biên bản bàn giao có chữ ký đúng thẩm quyền.

## 22. Bộ test bàn giao tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| HDO-01 | Đối chiếu inventory với component production | Không thiếu component thuộc phạm vi |
| HDO-02 | Checkout release tag được bàn giao | Đúng commit/tag và lịch sử truy vết |
| HDO-03 | Build từ hướng dẫn | Build thành công hoặc có giới hạn được ghi rõ |
| HDO-04 | Đối chiếu artifact với production deployment | Có build ID/checksum/reference tương ứng |
| HDO-05 | Kiểm tra repository và pipeline permission | Đúng owner, least privilege, MFA/SSO |
| HDO-06 | Kiểm tra source/config không chứa secret | Không phát hiện secret plaintext; credential cũ được rotate nếu cần |
| HDO-07 | Kiểm tra dependency catalog | Có direct/transitive, version, source và owner |
| HDO-08 | Kiểm tra SBOM gắn với release | Component list truy vết được tới artifact |
| HDO-09 | Kiểm tra license/EOL | Có kết quả review hoặc exception được phê duyệt |
| HDO-10 | Chạy vulnerability scan | Có report, owner và kế hoạch xử lý |
| HDO-11 | Thực hiện runbook interface/job | Bên nhận kiểm tra, xử lý và xác minh được |
| HDO-12 | Kiểm tra backup/restore evidence | Có restore result và RPO/RTO được xác nhận |
| HDO-13 | Reverse shadow incident | Bên nhận tự thực hiện đúng bước và escalation |
| HDO-14 | Kiểm tra known issue/exception register | Mỗi issue có impact, owner, workaround và due date |
| HDO-15 | Kiểm tra support handover | Ticket queue, SLA, contact và warranty được kích hoạt |

## 23. Bài tập thực hành

### Đề bài

Một doanh nghiệp kết thúc dự án ERP với các thành phần:

- ERP core configuration và một số extension.
- API nhận đơn từ đối tác.
- Job đồng bộ tồn kho.
- Báo cáo công nợ và dashboard quản trị.
- Script đối soát dữ liệu.
- Pipeline build/deploy.
- Một số package bên thứ ba và runtime dùng chung.

Đội vận hành nội bộ sẽ tiếp nhận từ SI partner. Trong buổi kiểm tra, nhóm phát hiện:

- Repository có source nhưng không biết commit nào tương ứng release production.
- Một extension dùng package gián tiếp đã có advisory bảo mật.
- Tài liệu interface có endpoint nhưng thiếu retry/idempotency và owner phía đối tác.
- File cấu hình mẫu chứa một token đã dùng ở môi trường test.
- Backup job báo thành công nhưng chưa có bằng chứng restore.
- Một batch cuối ngày chỉ có SI partner biết cách xử lý khi lỗi.
- Có hai known issue chưa có owner và deadline.

**Yêu cầu:**

1. Phân loại các phát hiện thành blocker, high-priority gap hoặc exception.
2. Lập các trường cần có trong source inventory và dependency catalog.
3. Đề xuất cách xác định source/commit/artifact đang chạy production.
4. Xác định hành động với package có advisory, kể cả khi là transitive dependency.
5. Đề xuất xử lý token đã lộ và quy trình bàn giao secret an toàn.
6. Bổ sung tài liệu interface và runbook cho batch cuối ngày.
7. Nêu bằng chứng cần có để xác nhận backup có thể restore.
8. Lập kế hoạch walkthrough, shadow và reverse shadow.
9. Đưa ra acceptance criteria và điều kiện chưa được ký bàn giao.
10. Xác định trách nhiệm của SI partner, Application Owner, Security, Legal/Procurement và Operations.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Không xác định được release/commit production là gap trọng yếu vì không thể truy vết source và triển khai an toàn.
- Advisory trong transitive dependency vẫn cần được phân tích, xác định component ảnh hưởng, khả năng khai thác, biện pháp và owner.
- Token đã xuất hiện trong file phải được coi là có khả năng lộ: rotate/revoke, xóa khỏi artifact/repository theo quy trình, kiểm tra lịch sử và dùng secret manager.
- Interface phải có owner hai đầu, schema/version, auth reference, retry/idempotency, queue/error handling và reconciliation.
- Backup job success chưa chứng minh restore; cần restore test, dữ liệu xác minh, thời gian thực tế và người ký.
- Batch cuối ngày phải có runbook, dependency, alert, retry an toàn và reverse shadow do đội nhận thực hiện.
- Known issue phải có impact, workaround, owner, due date và người chấp nhận rủi ro.
- Chỉ ký khi source, tài liệu, dependency, quyền, vận hành và support đáp ứng tiêu chí; ngoại lệ còn lại phải được phê duyệt đúng thẩm quyền.

</details>

## 24. Checklist bàn giao mã nguồn, tài liệu và dependency

- [ ] Scope và ranh giới bàn giao được phê duyệt.
- [ ] Component/source inventory đầy đủ và có owner.
- [ ] Repository, branch, tag, commit và quyền truy cập đã bàn giao.
- [ ] Release artifact, build manifest và deployment instruction truy vết được.
- [ ] Bên nhận đã checkout/build hoặc xác minh artifact.
- [ ] Architecture/as-built, API, interface, data mapping và workflow docs được cập nhật.
- [ ] Runbook, job schedule, monitoring, backup/DR và escalation đầy đủ.
- [ ] Dependency catalog bao gồm runtime, direct và transitive dependencies.
- [ ] SBOM gắn với artifact/release và có công cụ/thời điểm tạo.
- [ ] License, entitlement, support lifecycle và EOL được rà soát.
- [ ] Vulnerability scan và exception register có owner/deadline.
- [ ] Secret không nằm trong source/docs; token/credential cũ đã rotate khi cần.
- [ ] Certificate, service account và access ownership được chuyển giao.
- [ ] Interface retry, idempotency, replay và reconciliation được tài liệu hóa.
- [ ] Known issue, technical debt và workaround được công bố.
- [ ] Backup/restore và DR có bằng chứng thử nghiệm.
- [ ] Walkthrough, shadow và reverse shadow đã hoàn tất.
- [ ] Bên nhận chứng minh có thể xử lý tác vụ vận hành trọng yếu.
- [ ] Ticket queue, SLA, warranty và support contact đã xác nhận.
- [ ] Biên bản bàn giao có danh mục artifact, version, owner và chữ ký.

**Điểm cần ghi nhớ:** bàn giao ERP hoàn tất khi đội nhận có thể truy vết đúng mã nguồn và release, hiểu kiến trúc cùng tài liệu vận hành, biết mọi dependency quan trọng và có quyền hợp lệ để hỗ trợ hệ thống. Dependency catalog/SBOM phải gắn với artifact thực tế, được rà soát license, support và vulnerability, rồi có owner duy trì sau handover. Hãy xác minh bằng build, runbook và reverse shadow; không chỉ ký nhận danh sách file.

