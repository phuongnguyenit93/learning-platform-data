# Tài liệu vận hành và trách nhiệm bảo trì sau bàn giao

## 1. Vì sao bàn giao ERP phải đi kèm tài liệu vận hành và trách nhiệm bảo trì?

Một phần mở rộng ERP có thể chạy đúng trong môi trường kiểm thử và được nghiệm thu, nhưng vẫn gây rủi ro sau go-live nếu đội vận hành không biết nó làm gì, phụ thuộc vào dịch vụ nào, theo dõi lỗi ở đâu, ai có quyền triển khai bản sửa hoặc cách khôi phục khi phát sinh sự cố. Tư vấn triển khai có thể rời dự án, nhân sự chủ chốt có thể thay đổi, nhà cung cấp có thể kết thúc hợp đồng; hệ thống vẫn phải được giám sát, hỗ trợ, vá lỗi và nâng cấp.

**Bàn giao vận hành (operational handover/service transition)** là quá trình chuyển giao có kiểm chứng từ đội dự án sang đội chịu trách nhiệm vận hành lâu dài. **Bảo trì (maintenance)** bao gồm các hoạt động giữ cho giải pháp hoạt động an toàn, ổn định và tương thích trong suốt vòng đời. Với phần mở rộng và tùy chỉnh ERP, công việc này cần bao gồm cả tài liệu nghiệp vụ, thiết kế kỹ thuật, mã nguồn hoặc gói triển khai, cấu hình, tích hợp, quyền, kiểm thử, giám sát, xử lý sự cố và hợp đồng hỗ trợ.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — bàn giao phải nối được quyết định fit-gap và blueprint với cấu hình đã triển khai, phần mở rộng, runbook, người sở hữu dịch vụ, nhà cung cấp và kế hoạch hỗ trợ sau go-live.

Một bàn giao đạt yêu cầu giúp người vận hành trả lời được:

- Phần mở rộng nào đang chạy, phục vụ quy trình nào và vì sao doanh nghiệp cần nó?
- Nó chạy ở đâu, kết nối với thành phần nào, dùng dữ liệu và quyền gì?
- Ai sở hữu nghiệp vụ, ai chịu trách nhiệm kỹ thuật, ai trực hỗ trợ và ai phê duyệt thay đổi?
- Khi có lỗi, cần kiểm tra log/metric nào, xử lý bước nào và khi nào phải escalation?
- Làm thế nào triển khai bản sửa, kiểm thử hồi quy, rollback và xác minh sau triển khai?
- Khi ERP được nâng cấp, ai kiểm tra tương thích và ai quyết định giữ, sửa hay loại bỏ phần mở rộng?
- Tài liệu, mã nguồn, credential, license, hợp đồng và kiến thức có được lưu ở nơi đội vận hành truy cập được không?

### Kết quả học tập

Sau bài này, người học có thể lập gói tài liệu vận hành cho phần mở rộng ERP; phân định ownership và RACI; thiết kế quy trình incident, problem, change và release; xác định SLA/OLA và cơ chế hỗ trợ; lập kế hoạch bảo trì, vá lỗi, nâng cấp, kiểm thử hồi quy và khôi phục; tổ chức chuyển giao kiến thức; và xác nhận điều kiện nghiệm thu service transition.

## 2. Phân biệt bảo hành, hỗ trợ, bảo trì và phát triển mới

Các khái niệm này thường bị gộp vào một dòng “support sau go-live”, dẫn đến tranh chấp về trách nhiệm và chi phí.

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| **Warranty / bảo hành** | Khắc phục lỗi của deliverable trong thời hạn và điều kiện hợp đồng | Phần mở rộng không đáp ứng acceptance criteria đã ký |
| **Incident support** | Khôi phục dịch vụ hoặc giảm tác động khi có gián đoạn | API tạo đơn bán bị lỗi, hàng đợi tích hợp tăng |
| **Corrective maintenance** | Sửa nguyên nhân gây lỗi đã xác định | Sửa lỗi xử lý timeout khiến giao dịch bị ghi trùng |
| **Preventive maintenance** | Giảm khả năng phát sinh lỗi trong tương lai | Xóa log hết hạn theo chính sách, rà certificate sắp hết hạn |
| **Adaptive maintenance** | Điều chỉnh để tương thích môi trường hoặc hệ thống thay đổi | Cập nhật extension khi ERP đổi API hoặc schema |
| **Perfective maintenance** | Cải thiện hiệu năng, khả năng sử dụng hoặc khả năng vận hành | Tối ưu truy vấn báo cáo tùy chỉnh |
| **Enhancement / change request** | Bổ sung hoặc thay đổi nhu cầu ngoài baseline | Thêm trường phê duyệt hoặc một bước workflow mới |

Phân loại đúng rất quan trọng. Nếu phần mở rộng không đáp ứng yêu cầu đã nghiệm thu, có thể là defect thuộc trách nhiệm bảo hành hoặc hợp đồng. Nếu doanh nghiệp muốn thêm hành vi mới, đó có thể là enhancement cần đánh giá chi phí, lịch và phê duyệt. Nếu lỗi xuất phát từ dữ liệu đầu vào sai hoặc hệ thống bên thứ ba ngừng hoạt động, trách nhiệm có thể thuộc một bên khác hoặc cần phối hợp nhiều bên.

**Thời hạn bảo hành, phạm vi miễn phí, thời gian phản hồi và nghĩa vụ hỗ trợ phải lấy từ hợp đồng/SOW thực tế.** Không mặc định mọi lỗi trong hypercare đều được nhà cung cấp sửa miễn phí hoặc mọi yêu cầu sau go-live đều là change request.

## 3. Phạm vi bàn giao: kiểm kê phần mở rộng và tùy chỉnh

Trước khi viết runbook, phải biết chính xác những gì đang được bàn giao. Danh mục không chỉ liệt kê tên chương trình; nó phải nối được nghiệp vụ, kỹ thuật, môi trường, dữ liệu, quyền và người sở hữu.

### 3.1. Phân loại tài sản cần kiểm kê

| Nhóm | Ví dụ | Thông tin cần ghi |
|---|---|---|
| Extension/code | Plugin, class, package, event handler, custom API | ID, version, repository, owner, build artifact |
| Configuration | Workflow, rule, mapping, parameter, feature flag | Config ID, baseline, scope, cách export/import |
| Integration | API, message queue, ETL, webhook, scheduled job | Interface ID, source/target, schema, retry, owner |
| Report/form | Báo cáo, biểu mẫu, template chứng từ | ID, dữ liệu nguồn, lịch chạy, quyền, người dùng |
| Database object | View, stored procedure, custom table, index | Schema, owner, migration script, retention |
| Security object | Role, permission, service account, certificate | Owner, scope, expiry, approval, rotation |
| Platform dependency | Middleware, runtime, library, agent, connector | Version, license, vendor, compatibility |
| Operations asset | Dashboard, alert, job schedule, runbook | Location, owner, escalation path |

### 3.2. Mẫu extension register

| Trường | Mô tả |
|---|---|
| Extension ID / name | Mã ổn định và tên dễ hiểu |
| Business process | P2P, O2C, R2R, Inventory, Manufacturing… |
| Business purpose | Nhu cầu/gap được giải quyết |
| Requirement / gap / ADR | Liên kết yêu cầu, quyết định fit-gap và kiến trúc |
| Type | Extension, integration, report, workflow, data object… |
| Criticality | Mức ảnh hưởng khi ngừng hoạt động |
| Environment / tenant | DEV, TEST, PRE-PROD, PROD và phạm vi triển khai |
| Version / release | Phiên bản đang chạy và ngày triển khai |
| Source / artifact | Repository, package, build artifact và checksum nếu áp dụng |
| Technical owner | Nhóm chịu trách nhiệm kỹ thuật |
| Business owner | Chủ quy trình xác nhận kết quả nghiệp vụ |
| Support owner | Đầu mối vận hành và xử lý ticket |
| Dependencies | API, ERP release, middleware, library, certificate, job |
| Data / security scope | Dữ liệu xử lý, phân loại nhạy cảm và quyền cần thiết |
| SLA / support window | Mức hỗ trợ và giờ hỗ trợ đã thống nhất |
| Warranty / contract | Thời hạn, nhà cung cấp, nghĩa vụ và điều kiện |
| Lifecycle status | Active, deprecated, retired, replacement planned |

Một extension có thể gồm nhiều thành phần triển khai. Ví dụ luồng tạo đơn từ CRM sang ERP có API gateway, mapping service, queue, custom validation và báo cáo đối soát; phải ghi liên kết giữa các thành phần để đội vận hành không chỉ thấy một dòng “CRM integration”.

### 3.3. Xác định mức độ quan trọng

Có thể phân loại theo ảnh hưởng tới giao dịch và khả năng vận hành:

- **Critical:** ngừng hoạt động làm dừng giao dịch cốt lõi, sai số dư hoặc mất kiểm soát trọng yếu.
- **High:** ảnh hưởng lớn tới một quy trình/đơn vị, có workaround giới hạn.
- **Medium:** ảnh hưởng một chức năng hỗ trợ, có thể xử lý tạm thời.
- **Low:** ảnh hưởng nhỏ, không chặn giao dịch chính.

Mức độ phải được chủ nghiệp vụ và service owner xác nhận dựa trên tác động thực tế. Không dùng số lượng người dùng hoặc kích thước code làm đại diện duy nhất cho criticality.

## 4. Gói tài liệu vận hành cần bàn giao

Tài liệu cần đủ để người mới có thể hiểu, vận hành và xử lý tình huống thường gặp mà không phụ thuộc hoàn toàn vào người đã phát triển.

| Tài liệu | Nội dung tối thiểu | Người sử dụng chính |
|---|---|---|
| Solution/technical overview | Mục đích, sơ đồ, thành phần, luồng dữ liệu, ranh giới trách nhiệm | Service owner, kiến trúc, support |
| Functional specification | Quy trình, điều kiện, quy tắc, ngoại lệ và kết quả mong đợi | Business owner, BA, L2 |
| Configuration register | Tham số, scope, baseline, phụ thuộc và cách triển khai | Application support, configuration owner |
| Interface specification | API/schema, auth, timeout, retry, idempotency, error handling | Integration support, L2/L3 |
| Data dictionary/mapping | Trường, nguồn/đích, định nghĩa, quy tắc chuyển đổi và owner | Data owner, integration/data support |
| Security design | Role, permission, service account, SoD, audit, secret ownership | Security, IAM, application support |
| Deployment guide | Artifact, thứ tự triển khai, prerequisite, smoke test, rollback | Release manager, DevOps, vendor |
| Operations runbook | Monitoring, job, alert, triage, restart/replay, escalation | Service desk, L1/L2/L3 |
| Troubleshooting guide | Triệu chứng, nguyên nhân thường gặp, bước chẩn đoán và cách phục hồi | Service desk, application support |
| Test pack | Unit, SIT, UAT, regression, performance/security test và evidence | Test lead, support, release |
| Backup/restore and DR | Thành phần cần sao lưu, restore sequence, RTO/RPO và test | Infrastructure/operations |
| Support model | Owner, giờ hỗ trợ, SLA/OLA, vendor contacts, escalation | Service owner, PMO, procurement |
| Known errors/workarounds | Lỗi đã biết, điều kiện, giới hạn và biện pháp tạm | L1/L2, key user |
| Handover/training record | Người nhận, nội dung đào tạo, câu hỏi, xác nhận năng lực | Project manager, service owner |

Tài liệu phải phản ánh đúng phiên bản đang chạy. Nếu blueprint mô tả một thiết kế nhưng PROD đã có thay đổi được duyệt sau đó, cần cập nhật tài liệu hoặc ghi rõ phần khác biệt và tham chiếu CR. Tài liệu chưa được xác minh không nên gắn nhãn “as-built”.

## 5. Tài liệu kiến trúc và mô tả luồng xử lý

### 5.1. Sơ đồ thành phần

Sơ đồ phải cho thấy:

- Người dùng hoặc hệ thống khởi tạo.
- ERP module hoặc điểm mở rộng.
- API gateway, middleware, queue hoặc batch.
- Hệ thống nguồn/đích.
- Kho dữ liệu, bảng tùy chỉnh hoặc nơi lưu file.
- Ranh giới mạng và bảo mật ở mức cần thiết.
- Monitoring, alerting, logging và nơi lưu bằng chứng.

~~~mermaid
flowchart LR
    CRM[CRM / OMS] --> GW[API Gateway]
    GW --> Q[Message Queue]
    Q --> EXT[ERP Extension]
    EXT --> ERP[ERP Core]
    EXT --> LOG[Log / Trace]
    EXT --> MON[Metrics / Alerts]
    ERP --> REC[Reconciliation Report]
    LOG --> OPS[Operations Support]
    MON --> OPS
    REC --> BO[Business Owner]
~~~

Đây là sơ đồ minh họa cho một tích hợp có extension; kiến trúc thực tế có thể khác. Sơ đồ as-built cần có tên thành phần thật, môi trường, owner và phiên bản, đồng thời tránh đưa secret, token hoặc địa chỉ nội bộ nhạy cảm vào tài liệu chia sẻ rộng.

### 5.2. Mô tả luồng xử lý

Với mỗi luồng quan trọng, ghi:

1. Trigger: người dùng, sự kiện, lịch batch hoặc thông điệp nào khởi tạo?
2. Preconditions: quyền, trạng thái chứng từ, dữ liệu chủ và kỳ hạch toán nào cần có?
3. Processing: extension kiểm tra, biến đổi, gọi API hoặc cập nhật dữ liệu thế nào?
4. Transaction boundary: bước nào commit, bước nào có thể retry?
5. Error path: lỗi được trả về, đưa vào queue hay tạo ticket?
6. Idempotency: gửi lại cùng yêu cầu có tạo bản ghi trùng không?
7. Reconciliation: làm sao biết nguồn và đích đã khớp?
8. Completion: trạng thái nào được coi là thành công và ai xác nhận?

### 5.3. Sơ đồ trình tự ví dụ

~~~mermaid
sequenceDiagram
    participant CRM
    participant GW as API Gateway
    participant Q as Queue
    participant EXT as ERP Extension
    participant ERP as ERP Core
    participant OPS as Operations
    CRM->>GW: Gửi đơn với message ID
    GW->>Q: Xác thực và nhận thông điệp
    Q->>EXT: Chuyển xử lý
    EXT->>EXT: Kiểm tra schema và khóa chống trùng
    EXT->>ERP: Tạo đơn ERP
    ERP-->>EXT: Trả ERP document ID
    EXT-->>Q: Cập nhật trạng thái hoàn tất
    Q-->>CRM: Phản hồi trạng thái
    Note over EXT,OPS: Khi lỗi, lưu correlation ID và phát cảnh báo
~~~

Runbook cần mô tả cả nhánh timeout sau khi ERP đã commit nhưng phản hồi chưa quay lại; đây là trường hợp dễ gây tạo trùng nếu retry không dùng khóa idempotency.

## 6. Source code, artifact và quyền sở hữu trí tuệ

Đối với phần mở rộng có mã nguồn, bàn giao phải bảo đảm tổ chức có thể bảo trì trong phạm vi quyền hợp đồng và giấy phép.

### Thông tin cần bàn giao

- Repository URL hoặc vị trí lưu trữ được tổ chức phê duyệt.
- Branch/tag/commit tương ứng với bản đang chạy.
- Build instructions, toolchain, runtime và dependency versions.
- Package/artifact đã triển khai, checksum hoặc build ID.
- Cấu hình build/deploy và pipeline có liên quan.
- License của thư viện, SDK, connector và sản phẩm bên thứ ba.
- Quyền truy cập repository, registry và pipeline của đội vận hành.
- Quy trình xử lý lỗ hổng dependency và cập nhật phiên bản.
- Chủ sở hữu mã nguồn, quyền sử dụng, quyền sửa đổi và nghĩa vụ bàn giao theo hợp đồng.

### Không chỉ bàn giao file binary

Nếu chỉ nhận package đã biên dịch mà không có source, build guide hoặc quyền sửa đổi, doanh nghiệp có thể bị phụ thuộc vào nhà cung cấp khi cần sửa lỗi hoặc nâng cấp. Nếu hợp đồng quy định mã nguồn thuộc nhà cung cấp, cần làm rõ quyền sử dụng, escrow nếu có, quyền truy cập khi chấm dứt hợp đồng và phương án thay thế. Không tự suy diễn quyền sở hữu trí tuệ từ việc doanh nghiệp đã thanh toán chi phí triển khai.

### Bảo vệ bí mật và thông tin xác thực

- Không lưu password, API key, private key, token hoặc connection string có secret trong runbook.
- Ghi tên vault/secret manager và quy trình yêu cầu quyền, rotation, revoke.
- Dùng service account riêng theo chức năng và nguyên tắc least privilege.
- Thu hồi tài khoản tạm của tư vấn sau bàn giao theo kế hoạch được duyệt.
- Rà quyền repository, CI/CD, artifact registry và môi trường PROD.
- Lưu log truy cập đặc quyền và kiểm tra định kỳ.

## 7. Hướng dẫn triển khai, rollback và xác minh sau release

Một bản hướng dẫn deployment cần giúp người vận hành triển khai lặp lại được, có thể kiểm tra và biết cách phục hồi khi thất bại.

### 7.1. Nội dung deployment guide

| Phần | Cần mô tả |
|---|---|
| Release identification | Version, build ID, change ticket, ngày phát hành |
| Prerequisites | ERP release, database schema, runtime, role, endpoint, dependency |
| Impact scope | Pháp nhân, module, interface, job và người dùng bị ảnh hưởng |
| Pre-deployment checks | Backup, queue state, batch, health check, thông báo |
| Deployment sequence | Thứ tự package/config/schema/service và dependency |
| Configuration steps | Tham số cần đổi, scope, nguồn giá trị, approval |
| Smoke tests | Kịch bản ngắn xác nhận luồng chính sau triển khai |
| Monitoring | Dashboard, alert và người theo dõi sau release |
| Rollback criteria | Điều kiện dừng/khôi phục đã thống nhất |
| Rollback procedure | Artifact/config/schema cần phục hồi và thứ tự |
| Post-release validation | Đối soát, log, giao dịch mẫu và xác nhận nghiệp vụ |

### 7.2. Trình tự release tham khảo

1. Được phê duyệt change/release và xác định cửa sổ triển khai.
2. Kiểm tra version, dependency, backup và trạng thái queue/job.
3. Đóng băng hoặc kiểm soát giao dịch liên quan nếu kế hoạch yêu cầu.
4. Triển khai artifact/config/schema theo đúng thứ tự.
5. Chạy smoke test kỹ thuật và nghiệp vụ.
6. Xác nhận log, metric, quyền, interface và kết quả đối soát.
7. Chủ nghiệp vụ xác nhận luồng quan trọng.
8. Theo dõi tăng cường trong khoảng thời gian đã thống nhất.
9. Cập nhật release record, CMDB/extension register và tài liệu as-built.

### 7.3. Rollback phải có giới hạn rõ

Rollback code không luôn đảo ngược được thay đổi dữ liệu. Nếu release đã tạo cột mới, chuyển đổi dữ liệu, phát sinh chứng từ hoặc gửi thông điệp sang hệ thống khác, việc quay lại version cũ có thể gây mất tương thích hoặc tạo lệch dữ liệu.

Trước release phải xác định:

- Có thể rollback artifact/config trực tiếp hay cần forward fix?
- Database migration có bước reverse an toàn không?
- Thông điệp đã gửi sang hệ thống ngoài có thể hủy hoặc bù trừ không?
- Chứng từ đã post có được phép đảo theo nghiệp vụ không?
- Ai quyết định rollback và ai xác nhận dữ liệu sau phục hồi?

Không dùng rollback để xóa dấu vết giao dịch hoặc thay đổi kế toán đã phát sinh. Khi không thể rollback an toàn, cần phương án forward recovery, bù trừ nghiệp vụ và phê duyệt phù hợp.

## 8. Runbook và hướng dẫn xử lý sự cố

Runbook nên viết theo triệu chứng và hành động, không chỉ mô tả kiến trúc. Người trực cần biết bắt đầu từ đâu và khi nào phải dừng để escalation.

### 8.1. Cấu trúc runbook

| Trường | Nội dung |
|---|---|
| Runbook ID/version | Mã, phiên bản, ngày cập nhật |
| Service/extension | Thành phần và quy trình liên quan |
| Trigger | Alert, ticket hoặc triệu chứng khởi đầu |
| Impact | Giao dịch, pháp nhân, người dùng và dữ liệu bị ảnh hưởng |
| Preconditions | Quyền, môi trường, backup hoặc điều kiện an toàn |
| Diagnostic steps | Dashboard, log, query/report và correlation ID cần kiểm tra |
| Safe actions | Restart, replay, retry hoặc tạm ngừng theo điều kiện được phép |
| Prohibited actions | Hành động không được làm, ví dụ sửa trực tiếp GL hoặc xóa queue |
| Escalation | Khi nào chuyển L2/L3/vendor/security/business owner |
| Recovery validation | Cách xác nhận dịch vụ phục hồi và không tạo dữ liệu trùng |
| Evidence | Ticket, log reference, timestamp và người thực hiện |

### 8.2. Ví dụ runbook: queue tích hợp tăng và đơn chưa tạo trong ERP

**Triệu chứng:** CRM đã gửi đơn nhưng trạng thái ở CRM là Pending; dashboard queue cho thấy số thông điệp chờ tăng.

1. Xác định thời gian bắt đầu, interface ID, pháp nhân và số lượng message đang chờ.
2. Kiểm tra trạng thái API gateway, queue consumer, ERP endpoint và certificate.
3. Lấy correlation ID/message ID của một giao dịch đại diện; kiểm tra log đã loại secret và dữ liệu không cần thiết.
4. Tra cứu ERP document theo khóa idempotency để xác định giao dịch đã commit hay chưa.
5. Nếu ERP chưa tạo chứng từ và nguyên nhân kỹ thuật đã khắc phục, replay theo runbook và theo giới hạn batch được phê duyệt.
6. Nếu ERP đã tạo chứng từ nhưng phản hồi mất, cập nhật trạng thái nguồn bằng cơ chế đối soát; không gửi lại bằng khóa mới.
7. Kiểm tra queue backlog giảm, không có chứng từ trùng, số đơn nguồn/đích khớp và cảnh báo được đóng.
8. Nếu lỗi kéo dài, ảnh hưởng nhiều pháp nhân hoặc có nguy cơ trùng/sai dữ liệu, escalation cho L2/L3 và chủ quy trình.

**Không thực hiện:** xóa hàng đợi để giảm backlog; sửa trực tiếp bảng giao dịch; replay hàng loạt khi chưa kiểm tra idempotency; dùng credential cá nhân để chạy lại batch.

### 8.3. Mức độ sự cố

| Mức | Tác động tham khảo | Hành động |
|---|---|---|
| **Sev 1 / Critical** | Dừng giao dịch cốt lõi, sai dữ liệu tài chính diện rộng, rủi ro bảo mật nghiêm trọng | Kích hoạt incident commander, thông báo owner và lãnh đạo theo playbook, ưu tiên khôi phục |
| **Sev 2 / High** | Một quy trình/đơn vị quan trọng gián đoạn, workaround hạn chế | Escalation nhanh tới L2/L3 và business owner, theo dõi liên tục |
| **Sev 3 / Medium** | Một chức năng phụ bị lỗi, giao dịch chính vẫn hoạt động | Xử lý theo queue ưu tiên và hạn hỗ trợ đã thỏa thuận |
| **Sev 4 / Low** | Câu hỏi, lỗi hiển thị nhỏ hoặc yêu cầu thông tin | Service desk tiếp nhận và xử lý theo quy trình thường |

Mức severity thực tế phải dựa trên impact, urgency, số đơn vị bị ảnh hưởng, dữ liệu/tài chính và nghĩa vụ SLA. Không lấy ví dụ này làm cam kết thời gian phản hồi hay khôi phục nếu hợp đồng chưa xác nhận.

## 9. Monitoring, logging và cảnh báo

Không thể bảo trì hiệu quả nếu đội vận hành chỉ biết có lỗi khi người dùng gọi. Mỗi extension quan trọng cần có khả năng quan sát đủ để phát hiện sớm và chẩn đoán.

### 9.1. Các tín hiệu cần theo dõi

| Lớp | Metrics/logs cần xem |
|---|---|
| Availability | Endpoint health, service uptime, dependency availability |
| Throughput | Số request/message nhận, xử lý, thành công và thất bại |
| Latency | Thời gian xử lý theo percentile và thời gian chờ queue |
| Error | Tỷ lệ lỗi theo mã, exception type, timeout và retry |
| Queue | Backlog, tuổi message cũ nhất, dead-letter count |
| Business outcome | Đơn nguồn/đích, chứng từ được tạo, giao dịch pending, mismatch |
| Batch/job | Lần chạy, thời lượng, trạng thái, số bản ghi và lỗi |
| Security | Failed login, privilege change, secret expiry, access anomaly |
| Resource | CPU, memory, connection pool, storage và database utilization |

### 9.2. Quy tắc log an toàn

- Có timestamp và timezone thống nhất.
- Có correlation ID để nối log giữa gateway, middleware, extension và ERP.
- Có service/extension version và environment.
- Có error code và trạng thái giao dịch; tránh chỉ ghi “failed”.
- Mask dữ liệu cá nhân, tài khoản ngân hàng, token và secret.
- Giới hạn quyền đọc log và thời hạn lưu theo chính sách.
- Không log payload đầy đủ nếu chứa dữ liệu nhạy cảm mà không có lý do/phê duyệt.

### 9.3. Alert cần có hành động

Mỗi alert cần định nghĩa owner, mức độ, ngưỡng, thời gian duy trì, hướng dẫn triage và escalation. Ví dụ, cảnh báo queue backlog nên xét cả số lượng và tuổi message; một queue có 100 thông điệp mới trong vài giây có thể bình thường, nhưng một thông điệp quan trọng tồn nhiều giờ có thể cần xử lý ngay.

Tránh tạo quá nhiều alert không có owner hoặc không gắn runbook. Alert liên tục bị bỏ qua sẽ mất giá trị cảnh báo.

## 10. Quy trình incident, problem và knowledge management

### Incident management

Mục tiêu là khôi phục dịch vụ và giảm tác động. Ticket cần ghi:

- Incident ID, thời gian phát hiện, thời gian bắt đầu ước tính và người báo.
- Service/extension, pháp nhân, module và giao dịch bị ảnh hưởng.
- Severity, impact, workaround và người điều phối.
- Log/correlation ID, các bước đã thử và kết quả.
- Thời điểm phục hồi, cách xác nhận và người chấp nhận.
- Liên kết problem/defect/change nếu cần xử lý lâu dài.

### Problem management

Incident lặp lại cần được phân tích nguyên nhân gốc. Problem record nên ghi:

- Các incident liên quan và mẫu lỗi.
- Root cause hoặc giả thuyết cần xác minh.
- Điều kiện kích hoạt và phạm vi ảnh hưởng.
- Corrective/preventive action, owner, due date.
- Known error và workaround đã được duyệt.
- Cách xác minh lỗi không tái diễn.

### Knowledge management

Sau mỗi incident đáng kể, cập nhật troubleshooting guide, known error, FAQ hoặc runbook. Bài học chỉ hữu ích khi có bước xử lý được xác minh, người duyệt và phiên bản; không sao chép log thô hoặc dữ liệu nhạy cảm vào kho tri thức.

## 11. Change, release và quản lý cấu hình sau bàn giao

Phần mở rộng thường thay đổi khi quy trình, API, dữ liệu, ERP release hoặc chính sách bảo mật thay đổi. Sau bàn giao, mọi thay đổi phải đi qua cơ chế quản trị thống nhất.

### 11.1. Phân loại thay đổi

| Loại | Ví dụ | Kiểm soát |
|---|---|---|
| Standard change | Thao tác lặp lại, rủi ro thấp, đã có quy trình phê duyệt sẵn | Runbook, giới hạn, log thực hiện |
| Normal change | Sửa logic, config, mapping hoặc dependency | Impact assessment, test, approval, release plan |
| Emergency change | Sửa khẩn để khôi phục dịch vụ hoặc xử lý lỗ hổng nghiêm trọng | Phê duyệt khẩn theo policy, ghi nhận sau thay đổi, kiểm thử bù |
| Enhancement | Bổ sung nghiệp vụ ngoài baseline | Requirement, estimate, CR, budget/scope approval |

### 11.2. Quy trình change

1. Tạo Change ID và mô tả vấn đề/mục tiêu.
2. Xác định thành phần, môi trường, pháp nhân và quy trình bị ảnh hưởng.
3. Phân tích tác động đến dữ liệu, quyền, API, performance, SLA, license và upgrade compatibility.
4. Đánh giá rủi ro, kế hoạch test, triển khai, rollback/forward recovery.
5. Xin phê duyệt đúng thẩm quyền.
6. Triển khai DEV/TEST, review code/config và chạy regression.
7. Release theo cửa sổ, có người theo dõi và tiêu chí dừng.
8. Xác minh kỹ thuật/nghiệp vụ, cập nhật as-built, extension register và runbook.
9. Đóng change khi có evidence, sign-off và thông tin hỗ trợ đã cập nhật.

### 11.3. Quản lý baseline cấu hình

Giữ baseline của cấu hình, source, package, schema, API contract và môi trường. Với mỗi release, ghi:

- Version trước/sau và lý do thay đổi.
- Artifact/config item và checksum hoặc mã build.
- Change ID, approver, người triển khai và timestamp.
- Kết quả test, defect còn mở và ngoại lệ được chấp nhận.
- Kế hoạch rollback/forward recovery và kết quả thực tế.

Không dùng tài liệu Word hoặc spreadsheet làm nơi duy nhất lưu cấu hình nếu không có quyền kiểm soát phiên bản và lịch sử. Chọn repository hoặc công cụ quản lý cấu hình phù hợp với nền tảng ERP và quy trình của doanh nghiệp.

## 12. Bảo trì, vá lỗi và tương thích khi nâng cấp ERP

Một extension có thể chạy tốt hôm nay nhưng bị ảnh hưởng khi ERP thay đổi API, event, data model, permission, runtime hoặc database. Vì vậy, bảo trì phải gắn với lộ trình sản phẩm nền.

### 12.1. Các loại bảo trì định kỳ

- Rà soát alert, queue, batch, log và ticket tồn.
- Kiểm tra certificate, key rotation, service account và quyền đặc quyền.
- Cập nhật dependency có lỗ hổng theo quy trình security.
- Rà dung lượng log, bảng tùy chỉnh, file và dữ liệu lưu trữ.
- Kiểm tra job schedule, retry policy và đối soát giao dịch.
- Review access, license, support contract và contact list.
- Kiểm thử backup/restore và DR theo kế hoạch.
- Rà extension không còn được dùng, thay thế hoặc có kế hoạch retire.

### 12.2. Đánh giá tương thích trước khi nâng cấp

Với mỗi ERP upgrade/patch, kiểm tra:

1. API hoặc event được extension sử dụng có thay đổi/deprecate không?
2. Schema, data type, index hoặc transaction behavior có thay đổi?
3. Runtime, SDK, library và middleware có còn tương thích?
4. Role, permission, authentication flow và certificate có thay đổi?
5. Custom object có phụ thuộc vào bảng/API nội bộ không được hỗ trợ?
6. Performance, batch window, queue volume và concurrency có thay đổi?
7. License hoặc quyền sử dụng extension/connector có bị ảnh hưởng?
8. Regression test nào cần chạy theo quy trình và pháp nhân?

### 12.3. Chiến lược xử lý extension

| Quyết định | Khi phù hợp | Việc cần làm |
|---|---|---|
| Keep | Còn cần thiết, tương thích và có owner | Duy trì, giám sát, kiểm thử định kỳ |
| Refactor | Có giá trị nhưng phụ thuộc cũ hoặc khó bảo trì | Lập kế hoạch kỹ thuật, test và release |
| Replace with standard | ERP mới đã có chức năng chuẩn đáp ứng | Fit-gap, migration, regression, đào tạo |
| Retire | Không còn người dùng hoặc nhu cầu | Phê duyệt, tắt theo kế hoạch, lưu trữ và thu hồi quyền |
| Isolate temporarily | Chưa thể thay ngay, còn rủi ro tương thích | Giới hạn phạm vi, thời hạn và kế hoạch thoát |

Không giữ extension chỉ vì đã đầu tư nhiều chi phí; cũng không loại bỏ nó chỉ vì ERP có chức năng trông tương tự. Cần so yêu cầu, ngoại lệ, dữ liệu, kiểm soát và tổng chi phí vòng đời.

## 13. SLA, OLA và mô hình hỗ trợ nhiều cấp

SLA là cam kết dịch vụ với khách hàng nội bộ hoặc bên nhận dịch vụ; OLA là thỏa thuận vận hành giữa các nhóm nội bộ để hỗ trợ đạt SLA; hợp đồng vendor xác định nghĩa vụ của nhà cung cấp bên ngoài.

### 13.1. Thành phần SLA cần định nghĩa

- Service hours: giờ làm việc, ngày nghỉ, múi giờ và phạm vi trực ngoài giờ.
- Availability target: dịch vụ nào được đo, cửa sổ đo và cách loại trừ bảo trì.
- Response time: thời gian xác nhận tiếp nhận sự cố.
- Restore/workaround target: mục tiêu khôi phục hoặc có giải pháp tạm.
- Resolution target: mục tiêu giải quyết, nếu có thể cam kết.
- Severity definition: tiêu chí phân loại và quyền nâng/hạ mức.
- Communication: tần suất cập nhật, người nhận và kênh liên lạc.
- Escalation: L1/L2/L3, vendor, security, business owner và quản lý.
- Measurement/reporting: nguồn timestamp, ticketing, báo cáo và xử lý vi phạm.

### 13.2. Mô hình L1/L2/L3

| Cấp | Trách nhiệm điển hình | Ví dụ |
|---|---|---|
| **L1 — Service desk/key user** | Tiếp nhận, phân loại, xác minh thông tin, hướng dẫn thao tác và workaround đã duyệt | Người dùng không thấy nút gửi đơn; kiểm tra role và hướng dẫn |
| **L2 — Application/integration support** | Phân tích log, config, queue, job, dữ liệu và lỗi ứng dụng | Tìm message lỗi, kiểm tra mapping và trạng thái ERP |
| **L3 — Development/vendor/platform specialist** | Sửa code, lỗi nền tảng, kiến trúc hoặc dependency phức tạp | Sửa lỗi extension, phát hành patch hoặc làm việc với vendor ERP |

Không mặc định L1 được sửa dữ liệu hoặc replay giao dịch; chỉ cấp quyền theo runbook và SoD. L2 cũng không tự thay đổi cấu hình PROD nếu chưa có change approval.

### 13.3. Ví dụ SLA minh họa

| Severity | Response target ví dụ | Restore/workaround target ví dụ | Kênh escalation |
|---|---:|---:|---|
| Sev 1 | 15 phút | 4 giờ | Incident commander, service owner, vendor on-call |
| Sev 2 | 1 giờ | 1 ngày làm việc | L2 lead, business owner |
| Sev 3 | 4 giờ làm việc | 3 ngày làm việc | Application support |
| Sev 4 | 1 ngày làm việc | Theo backlog đã duyệt | Service desk |

Các con số chỉ dùng để minh họa cách trình bày. Không được đưa vào hợp đồng hoặc cam kết nội bộ nếu chưa có đánh giá năng lực, giờ hỗ trợ, múi giờ, chi phí và phê duyệt.

## 14. RACI và trách nhiệm sau bàn giao

Phải tách rõ người chịu trách nhiệm nghiệp vụ, kỹ thuật, vận hành và nhà cung cấp. Một bên không thể tự nghiệm thu chính phần việc của mình mà không có người chấp nhận độc lập.

| Vai trò | Trách nhiệm chính |
|---|---|
| Business/process owner | Xác nhận mục đích, quy tắc nghiệp vụ, ưu tiên và chấp nhận kết quả |
| Service owner | Chịu trách nhiệm tổng thể về chất lượng dịch vụ, SLA, rủi ro và kế hoạch vòng đời |
| Application owner | Quản lý cấu hình, version, quyền, roadmap và vận hành ứng dụng |
| Technical owner | Chịu trách nhiệm kiến trúc, code, dependency, chất lượng kỹ thuật |
| Integration owner | Theo dõi API, queue, mapping, retry và đối soát |
| Data owner | Định nghĩa, chất lượng, quyền truy cập và xử lý dữ liệu |
| Security/IAM | Phân quyền, SoD, secret, audit và xử lý sự cố bảo mật |
| Service desk | Tiếp nhận, phân loại, truyền thông và điều phối ticket |
| Infrastructure/operations | Runtime, network, database, backup, monitoring và DR |
| Vendor/implementation partner | Hỗ trợ theo hợp đồng, sửa lỗi/patch và cung cấp chuyên gia |
| Change/release manager | Lập lịch, kiểm soát phê duyệt, triển khai và evidence |
| Internal control/audit | Rà kiểm soát và bằng chứng theo chức năng |

### RACI minh họa

Ký hiệu: **R** = thực hiện; **A** = chịu trách nhiệm cuối cùng; **C** = tham vấn; **I** = được thông báo. Mỗi hoạt động cần một A rõ ràng; điều chỉnh theo cơ cấu thật của doanh nghiệp.

| Hoạt động | Business owner | Service owner | App/Tech owner | IT Ops | Vendor | Change manager |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Xác nhận quy tắc nghiệp vụ | A/R | C | C | I | C | I |
| Cập nhật extension register | C | A | R | C | C | I |
| Giám sát dịch vụ hằng ngày | I | A | R | R | C | I |
| Phân loại incident nghiệp vụ | R | A | C | C | C | I |
| Điều tra lỗi code | C | I | A/R | C | R | I |
| Phê duyệt thay đổi PROD | C | A | C | C | C | R |
| Triển khai release | I | A | R | R | C | R |
| Xác nhận nghiệp vụ sau release | A/R | C | C | I | I | I |
| Phê duyệt kế hoạch upgrade | C | A | R | C | C | C |
| Chấp nhận bàn giao dịch vụ | R | A | R | R | C | I |

Nếu cùng một người kiêm nhiều vai trò, ghi rõ kiểm soát bù, người review độc lập và giới hạn quyền. Không để nhà cung cấp vừa thay đổi, vừa tự phê duyệt và tự nghiệm thu thay doanh nghiệp.

## 15. Chuyển giao kiến thức và năng lực đội vận hành

Gửi tài liệu qua email không đồng nghĩa đội vận hành đã tiếp nhận được kiến thức. Chuyển giao cần có thực hành, kiểm tra khả năng xử lý và thời gian hỗ trợ sau bàn giao.

### 15.1. Kế hoạch knowledge transfer

| Buổi | Nội dung | Người hướng dẫn | Bằng chứng hoàn tất |
|---|---|---|---|
| KT-01 | Mục đích nghiệp vụ, quy trình và ngoại lệ | BA/business owner | Người nhận giải thích được luồng và owner |
| KT-02 | Kiến trúc, thành phần và dependency | Solution/technical architect | Người nhận đọc được sơ đồ và xác định điểm lỗi |
| KT-03 | Cấu hình, version, repository và deployment | Technical owner/vendor | Thực hành tra version và chuẩn bị release |
| KT-04 | Monitoring, log, alert và triage | L2/IT Ops | Xử lý được tình huống giả lập |
| KT-05 | Incident, replay, reconciliation và escalation | Integration owner | Hoàn thành runbook exercise |
| KT-06 | Security, role, secret và access review | Security/IAM | Thực hành yêu cầu quyền và kiểm tra audit |
| KT-07 | Backup/restore, DR và continuity | Infrastructure/operations | Tham gia diễn tập hoặc kiểm tra evidence |
| KT-08 | Change, patch, upgrade và regression | Release manager/vendor | Lập được change plan và test scope |

### 15.2. Kiểm tra năng lực

Người nhận bàn giao nên thực hiện ít nhất một số tình huống có giám sát:

- Tra cứu một giao dịch từ nguồn tới chứng từ ERP bằng correlation ID.
- Phân loại một incident và chọn đúng cấp escalation.
- Chạy một bước runbook an toàn trong môi trường thử.
- Xác định version, dependency và change liên quan.
- Đọc dashboard và nhận biết alert có hành động.
- Mô tả rollback/forward recovery và điều kiện cần phê duyệt.

Ghi danh sách người tham gia, câu hỏi còn mở, kết quả thực hành, tài liệu thiếu và người chịu trách nhiệm bổ sung. Nếu đội vận hành chưa đủ năng lực, cần giữ hỗ trợ tăng cường và hạn chế quyền tự xử lý cho tới khi đạt tiêu chí.

## 16. Hypercare và chuyển sang vận hành thường xuyên

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live. Nó cần có ngày bắt đầu/kết thúc, phạm vi, đội trực, cách ưu tiên ticket và điều kiện chuyển sang steady state.

### Trong hypercare

- Theo dõi giao dịch cốt lõi, interface, queue, batch và báo cáo đối soát.
- Có war room hoặc kênh điều phối theo lịch, owner và escalation rõ.
- Phân biệt incident, defect, data issue, user training issue và enhancement.
- Theo dõi ticket theo severity, tuổi ticket, pháp nhân và quy trình.
- Xác nhận các workaround có người duyệt, giới hạn và thời hạn.
- Cập nhật known errors, runbook, FAQ và tài liệu as-built.

### Exit criteria tham khảo

| Điều kiện | Bằng chứng |
|---|---|
| Không còn incident Sev 1 chưa xử lý | Incident register và xác nhận service owner |
| Defect nghiêm trọng có quyết định rõ | Defect list, workaround/target fix và approver |
| Giao dịch và đối soát ổn định theo ngưỡng đã duyệt | Dashboard, reconciliation report |
| Queue/job trong giới hạn vận hành | Monitoring report và lịch batch |
| Đội vận hành nhận runbook và có năng lực | KT attendance, exercise, sign-off |
| SLA/OLA, support contact và vendor path hoạt động | Support roster và ticket routing test |
| Tài liệu as-built, version, access và asset register đầy đủ | Handover pack đã duyệt |
| Chủ quy trình xác nhận nghiệp vụ | Business acceptance |

Không kết thúc hypercare chỉ vì hết số tuần đã ghi trong kế hoạch nếu còn blocker trọng yếu hoặc chưa có đội nhận vận hành. Nếu cần kéo dài, ghi rõ phạm vi, owner, chi phí và ngày đánh giá lại theo hợp đồng.

## 17. Backup, restore, DR và tính liên tục kinh doanh

Runbook vận hành phải chỉ rõ phần nào được sao lưu cùng ERP core và phần nào cần quy trình riêng. Extension có thể có queue, file staging, database riêng, secret, certificate hoặc cấu hình bên ngoài ERP.

### Thành phần cần xem xét

- Source repository, build artifacts và deployment manifests.
- Extension configuration, feature flags và interface mapping.
- Database object, custom table, attachment và file staging.
- Queue state hoặc chính sách phục hồi/replay thông điệp.
- Certificate, secret reference và quy trình cấp lại.
- Dashboard, alert rules, job schedule và runbook.
- License, vendor contact, support entitlement và package installer.

### RTO và RPO

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, tính theo thời gian hoặc mốc dữ liệu.

RTO/RPO phải được business owner, service owner và IT phê duyệt theo mức độ quan trọng. Kiểm tra backup thành công không chứng minh restore thành công; cần có diễn tập khôi phục với thời gian, dữ liệu, thứ tự dependency và bằng chứng.

Với tích hợp, cần xác định sau DR:

1. Queue được phục hồi từ snapshot nào?
2. Message nào đã được ERP commit trước sự cố?
3. Làm sao chống replay trùng?
4. Hệ thống nguồn và đích đối soát lại bằng khóa nào?
5. Ai quyết định mở lại giao dịch và ai ký xác nhận?

## 18. Quản lý vendor, hợp đồng và phụ thuộc bên thứ ba

Phần mở rộng có thể phụ thuộc vào nhà cung cấp ERP, implementation partner, middleware provider, ngân hàng, nhà cung cấp hóa đơn điện tử hoặc dịch vụ cloud.

### Danh mục hợp đồng và phụ thuộc

| Nội dung | Cần xác nhận |
|---|---|
| Contract/SOW | Phạm vi support, warranty, deliverables, exclusions |
| SLA | Response, restoration, resolution, service hours, measurement |
| Support entitlement | Số ticket, version được hỗ trợ, cách mở case |
| License | Runtime, SDK, connector, third-party library, user/volume limit |
| End-of-support | Ngày kết thúc hỗ trợ của ERP release và dependency |
| Escalation contact | Kênh, giờ trực, người liên hệ và quy trình khẩn |
| Source/IP rights | Quyền truy cập, sửa, phân phối và escrow theo hợp đồng |
| Data processing | Dữ liệu được truy cập, lưu ở đâu, retention và trách nhiệm |
| Exit/transition | Bàn giao khi chấm dứt hợp đồng, xuất dữ liệu và thu hồi quyền |

Không để một credential hoặc tài khoản vendor là con đường duy nhất để vận hành. Tổ chức cần có owner nội bộ, quyền truy cập được quản trị, tài liệu và phương án thay thế khi nhà cung cấp không sẵn sàng.

## 19. Vòng đời extension: review, thay thế và retire

Sau bàn giao, danh mục extension cần được rà soát định kỳ. Mục tiêu là duy trì các phần còn tạo giá trị và loại bỏ phần không còn cần thiết một cách có kiểm soát.

### Câu hỏi review

- Còn quy trình hoặc người dùng nào phụ thuộc extension không?
- Có chức năng chuẩn ERP mới thay thế được không?
- Extension còn tương thích với ERP release và dependency được hỗ trợ?
- Có owner, repository, license và runbook hiện hành?
- Có incident lặp lại, rủi ro bảo mật hoặc chi phí bảo trì tăng?
- Có dữ liệu lịch sử, report hoặc interface nào phụ thuộc?
- Có thể tắt an toàn và khôi phục nếu phát hiện ảnh hưởng?

### Quy trình retire

1. Xác nhận business owner và lý do ngừng sử dụng.
2. Tìm tất cả dependency, interface, report, role, job và dữ liệu liên quan.
3. Xác định người dùng, pháp nhân và quy trình bị ảnh hưởng.
4. Lập kế hoạch chuyển sang chức năng chuẩn hoặc phương án thay thế.
5. Chạy test, đối soát và thông báo người dùng.
6. Tắt theo change/release đã duyệt; giữ khả năng khôi phục trong thời hạn phù hợp.
7. Thu hồi role, service account, certificate và license không còn dùng.
8. Lưu source/artifact, tài liệu, dữ liệu và audit theo chính sách.
9. Cập nhật extension register, CMDB, sơ đồ và support catalog.

Không xóa code, dữ liệu hoặc log chỉ vì chức năng đã tắt. Thời hạn lưu và quyền truy cập phải theo chính sách doanh nghiệp và nghĩa vụ áp dụng.

## 20. KPI quản trị dịch vụ và bảo trì

| Chỉ số | Cách đo | Mục đích |
|---|---|---|
| Service availability | Thời gian dịch vụ sẵn sàng / thời gian đo theo SLA | Theo dõi khả dụng |
| Incident volume | Số incident theo extension, severity và pháp nhân | Nhận biết điểm nóng |
| MTTA | Thời gian trung bình từ phát hiện tới xác nhận tiếp nhận | Đo khả năng phản ứng |
| MTTR | Thời gian trung bình khôi phục dịch vụ; cần định nghĩa rõ điểm bắt đầu/kết thúc | Đo khả năng phục hồi |
| Repeat incident rate | Tỷ lệ incident lặp cùng nguyên nhân | Đánh giá hiệu quả problem management |
| Change failure rate | Tỷ lệ change gây incident/rollback trên tổng change | Đo chất lượng release |
| Patch compliance | Tỷ lệ thành phần được vá trong thời hạn policy | Theo dõi bảo mật |
| Documentation freshness | Tỷ lệ tài liệu quan trọng được review đúng chu kỳ | Đánh giá tính cập nhật |
| Runbook coverage | Tỷ lệ extension critical có runbook được kiểm chứng | Đánh giá sẵn sàng vận hành |
| Knowledge coverage | Tỷ lệ vai trò trực có người đủ năng lực/backup | Giảm phụ thuộc cá nhân |
| Upgrade compatibility | Tỷ lệ extension qua test trên phiên bản ERP mục tiêu | Theo dõi rủi ro nâng cấp |
| Backlog aging | Ticket/change quá hạn theo mức ưu tiên | Điều phối nguồn lực |

KPI phải có nguồn, phạm vi, cách tính và owner. MTTR có thể gây hiểu nhầm nếu không phân biệt thời gian chờ vendor, thời gian khôi phục và thời gian sửa triệt để. Không tối ưu một chỉ số bằng cách đóng ticket sớm khi nghiệp vụ chưa xác nhận.

## 21. Tình huống thực hành: bàn giao extension CRM–ERP

**Bối cảnh giả định:** Công ty phân phối An Phú sử dụng một extension nhận đơn bán từ CRM và tạo sales order trong ERP. Extension có API gateway, queue, mapping service và báo cáo đối soát. Sau go-live, đội dự án bàn giao cho IT application support. Một tháng sau, queue backlog tăng; một số đơn ở CRM vẫn Pending dù ERP đã tạo chứng từ. Đội vận hành chưa có runbook replay và chưa biết ai sở hữu khóa idempotency.

### 21.1. Tài liệu hiện có và khoảng trống

| Tài liệu/tài sản | Hiện trạng giả định | Khoảng trống |
|---|---|---|
| Sơ đồ kiến trúc | Có sơ đồ tổng quan | Chưa có owner, version, luồng lỗi |
| API specification | Có endpoint và payload mẫu | Thiếu retry, timeout, idempotency |
| Source code | Vendor giữ repository | Đội nội bộ chưa có quyền hoặc quy trình yêu cầu |
| Runbook | Chỉ có bước restart service | Không có bước kiểm tra ERP đã commit hay chưa |
| Monitoring | Có queue depth | Không có oldest message age, business reconciliation |
| Support model | IT service desk nhận ticket | Chưa rõ L2/L3 và vendor escalation |
| Security | Có service account | Chưa có owner rotation và review quyền |

### 21.2. Bài tập

1. Xác định tài liệu và quyền nào cần hoàn tất trước khi nhận bàn giao cuối cùng.
2. Thiết kế các bước triage để phân biệt lỗi chưa tạo đơn với lỗi ERP đã tạo nhưng CRM chưa nhận phản hồi.
3. Xác định owner cho idempotency key, replay, đối soát và cập nhật trạng thái CRM.
4. Đề xuất các metric/alert để phát hiện backlog trước khi người dùng báo.
5. Lập RACI ngắn cho incident và release sửa lỗi.
6. Nêu điều kiện để chuyển từ hypercare sang steady state.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Cần extension register, sơ đồ as-built, API/schema, source/artifact và quyền theo hợp đồng, deployment/rollback guide, runbook có replay an toàn, security design, monitoring, test pack, vendor support path, RACI, SLA/OLA và knowledge transfer. Nếu chưa thể chuyển source vì điều khoản IP, phải có quyền sử dụng/hỗ trợ và phương án truy cập theo hợp đồng rõ ràng.
2. Lấy message ID/correlation ID; tra trạng thái queue và log gateway; tra ERP theo idempotency key; nếu ERP đã commit thì reconcile trạng thái về CRM, không gửi bằng khóa mới; nếu chưa commit thì chỉ replay sau khi xác định lỗi và kiểm tra điều kiện chống trùng. Mọi thao tác phải ghi ticket và audit.
3. Business owner sở hữu quy tắc giao dịch; integration/technical owner chịu trách nhiệm triển khai khóa kỹ thuật; application support vận hành replay theo quyền; data/process owner xác nhận đối soát; service owner chịu trách nhiệm tổng thể; vendor L3 hỗ trợ theo hợp đồng.
4. Theo dõi queue depth, oldest message age, consumer lag, request success/error rate, retry count, dead-letter count, API latency, ERP document creation rate và tỷ lệ CRM–ERP reconciliation mismatch. Alert phải có ngưỡng, owner và runbook.
5. Service desk tiếp nhận/phân loại; L2 kiểm tra log/queue/ERP; integration owner điều tra; vendor L3 sửa code nếu cần; business owner xác nhận giao dịch; service owner điều phối; change manager kiểm soát release.
6. Không còn incident critical chưa xử lý; backlog và đối soát trong ngưỡng được duyệt; runbook/replay đã diễn tập; đội vận hành có người trực và backup; source/config/version được kiểm soát; SLA/vendor path hoạt động; tài liệu và owner ký nhận.

</details>

## 22. Checklist nghiệm thu bàn giao vận hành

### Tài sản và tài liệu

1. **Extension register đầy đủ:** ID, mục đích, quy trình, criticality, version, environment, dependency và owner.
2. **Tài liệu as-built:** sơ đồ, luồng xử lý, API, data mapping, config, security và NFR.
3. **Source/artifact:** repository hoặc quyền truy cập theo hợp đồng, build guide, version và license.
4. **Deployment/rollback:** prerequisite, thứ tự, smoke test, rollback/forward recovery và release record.
5. **Runbook/troubleshooting:** triệu chứng, bước chẩn đoán, hành động an toàn, escalation và recovery validation.
6. **Monitoring:** dashboard, metrics, alert, log, correlation ID, retention và owner.
7. **Security:** role, service account, secret vault, certificate, audit và thu hồi quyền tạm.

### Trách nhiệm và hỗ trợ

8. **Ownership/RACI:** business, service, application, technical, integration, data, security và vendor owner.
9. **SLA/OLA/hợp đồng:** giờ hỗ trợ, severity, response/restore, support entitlement và escalation.
10. **Incident/problem/change:** quy trình ticket, root cause, release, emergency change và knowledge update.
11. **Maintenance/upgrade:** lịch patch, dependency review, ERP compatibility, regression và lifecycle decision.
12. **Backup/DR:** thành phần sao lưu, RTO/RPO, restore test, queue recovery và người phê duyệt.
13. **Hypercare exit:** tiêu chí ổn định, ticket tồn, đối soát, đội trực và business sign-off.
14. **Knowledge transfer:** đào tạo, thực hành, câu hỏi còn mở và năng lực người nhận.
15. **Acceptance record:** người bàn giao, người nhận, ngày hiệu lực, ngoại lệ và hành động còn lại.

### Điều kiện đóng bàn giao

Một mục bàn giao chỉ nên được đánh dấu hoàn tất khi có **bằng chứng và người xác nhận**. Nếu tài liệu hoặc quyền chưa sẵn sàng, ghi rõ ngoại lệ, rủi ro, owner, thời hạn và điều kiện hạn chế vận hành. Với phần mở rộng critical, thiếu runbook, thiếu người hỗ trợ hoặc không có phương án khôi phục có thể là blocker cho việc nhận vận hành chính thức.

Tài liệu vận hành và trách nhiệm bảo trì sau bàn giao là một phần của deliverable ERP. Khi extension có danh mục, tài liệu as-built, source/artifact theo quyền hợp đồng, runbook, monitoring, owner, SLA, quy trình change và kế hoạch nâng cấp rõ ràng, đội vận hành có thể tiếp quản có kiểm soát và duy trì giá trị của phần mở rộng trong suốt vòng đời hệ thống.
