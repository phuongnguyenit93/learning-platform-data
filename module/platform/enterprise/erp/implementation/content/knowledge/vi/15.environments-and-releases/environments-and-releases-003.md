# Quản lý phiên bản cấu hình, gói mở rộng và artifact triển khai

> **Chương:** Môi trường và phát hành  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cấu hình ERP, gói mở rộng (extension/package), mã nguồn tùy biến, artifact triển khai và dữ liệu vận hành.
2. Thiết lập cách đặt phiên bản, baseline, dependency và manifest để biết chính xác release chứa những thành phần nào.
3. Quản lý artifact bất biến và đưa cùng một bản build qua các môi trường DEV, SIT, UAT, PRE-PROD và PROD theo cổng phê duyệt.
4. Kiểm soát thay đổi cấu hình, nâng cấp package, migration dữ liệu/cấu trúc và tương thích giữa các thành phần.
5. Lập kế hoạch triển khai, xác minh sau phát hành, rollback hoặc forward-fix, lưu bằng chứng và bàn giao vận hành.

## 2. Vì sao ERP cần quản lý phiên bản cấu hình và artifact?

ERP có nhiều phân hệ, vai trò, quy tắc phê duyệt, biểu mẫu, báo cáo, giao diện và gói mở rộng. Một thay đổi nhỏ như tăng hạn mức duyệt PO có thể tác động đến workflow, role, dữ liệu kiểm thử, tích hợp và báo cáo. Nếu nhóm triển khai không biết môi trường đang chạy cấu hình nào hoặc package nào đã được cài, việc điều tra lỗi và tái tạo kết quả kiểm thử sẽ rất khó.

Các tình huống thường gặp:

- DEV đã sửa workflow nhưng UAT vẫn dùng cấu hình cũ, khiến kết quả kiểm thử không phản ánh bản dự kiến phát hành.
- Một extension được build lại giữa UAT và PROD; hai môi trường tưởng như cùng release nhưng thực tế chạy hai binary khác nhau.
- Package phụ thuộc API hoặc schema chưa được triển khai, gây lỗi khi kích hoạt chức năng.
- Một thay đổi tham số tại PROD không được ghi nhận trong repository; lần triển khai sau ghi đè giá trị vận hành đang đúng.
- Dữ liệu migration chạy hai lần làm tạo bản ghi trùng hoặc làm sai liên kết chứng từ.
- Có lỗi sau go-live nhưng không có manifest, checksum, thứ tự cài đặt hoặc bản backup tương ứng để khôi phục.

**Quản lý phiên bản** tạo lịch sử và baseline có thể truy vết. **Quản lý artifact** bảo đảm đúng gói đã được kiểm thử được đưa tới môi trường đích. **Quản lý phát hành** điều phối thời điểm, người phê duyệt, phụ thuộc, kiểm thử và kế hoạch phục hồi.

## 3. Phân biệt các đối tượng cần quản lý

| Đối tượng | Nội dung | Ví dụ | Cách quản lý |
|---|---|---|---|
| **Cấu hình (configuration)** | Tham số, rule, workflow, role, biểu mẫu, lịch, mapping | Ngưỡng duyệt PO, tax code, data scope | Baseline, export/compare, version và phê duyệt |
| **Extension/customization** | Thành phần bổ sung ngoài chức năng chuẩn | Extension kiểm tra dữ liệu hóa đơn, report tùy chỉnh | Source control, package version, dependency và regression |
| **Integration component** | API mapping, middleware flow, adapter, scheduler | Giao diện WMS gửi GR vào ERP | Version contract, mapping, secret reference, monitoring |
| **Deployment artifact** | Gói đã build hoặc xuất ra để cài đặt | File package, module bundle, container/image hoặc gói cấu hình | Artifact repository, checksum, immutable ID |
| **Database/schema migration** | Thay đổi cấu trúc, dữ liệu tham chiếu hoặc chuyển đổi | Thêm trường mapping, tạo bảng log tích hợp | Migration version, precheck, execution log, recovery |
| **Reference/master data** | Dữ liệu chuẩn dùng cho cấu hình và giao dịch | UoM, payment terms, item category | Data governance, migration plan, effective date |
| **Transaction data** | Giao dịch phát sinh trong vận hành | PO, GR, invoice, payment | Data lifecycle, audit, backup/restore, đối soát |
| **Vendor platform release** | Phiên bản nền tảng ERP do nhà cung cấp cập nhật | Quarterly update, service release | Release compatibility assessment, regression và lịch cập nhật |

Các loại này liên quan nhưng không đồng nhất. Một artifact có thể chứa extension và một phần cấu hình, nhưng không nên mặc định chứa toàn bộ master data hoặc transaction data. Một package extension có thể yêu cầu phiên bản ERP nền tảng tối thiểu, nhưng version của package không thay thế version của nền tảng.

### 3.1. Ba lớp version thường phải ghi riêng

1. **Platform version:** bản phát hành của sản phẩm ERP, database, middleware hoặc runtime liên quan.
2. **Solution/configuration version:** phiên bản global template, cấu hình, workflow, role, report và mapping của dự án.
3. **Custom package/artifact version:** phiên bản từng extension, integration component và gói triển khai đã build.

Ví dụ một release có thể dùng ERP platform 2026.Q4, global template 2.4.0, extension ap-approval 1.3.2, integration wms-gr 2.1.0 và deployment artifact ERP-REL-2026-12-15.02. Các chuỗi trên là **quy ước minh họa**, không phải cách đánh số bắt buộc của một nhà cung cấp.

## 4. Xây dựng configuration baseline

### 4.1. Baseline là gì?

**Configuration baseline** là tập hợp cấu hình đã được xác nhận ở một mốc cụ thể, dùng làm căn cứ so sánh và kiểm soát thay đổi. Baseline có thể bao gồm:

- Cấu trúc pháp nhân, business unit, kho và kỳ kế toán.
- Quy trình, workflow, điều kiện duyệt, hạn mức và ngoại lệ.
- Vai trò, quyền thao tác, phạm vi dữ liệu và SoD.
- Danh mục mã, mapping, tax setup và payment terms.
- Form, report, dashboard, notification và tham số.
- Endpoint, integration mapping và lịch chạy (không chứa secret thật).
- Phiên bản extension, package và cấu hình runtime liên quan.

Baseline cần có **mã, ngày hiệu lực, phạm vi môi trường/pháp nhân, người phê duyệt, bằng chứng kiểm thử và danh sách thay đổi**. Không gọi một bản export tùy ý là baseline đã duyệt.

### 4.2. Lập danh mục cấu hình (configuration inventory)

| Trường | Mục đích |
|---|---|
| Config ID | Mã duy nhất, ví dụ CFG-P2P-APP-01 |
| Thành phần/phân hệ | Procurement, AP, Inventory, Security, Integration |
| Mô tả và mục đích | Tham số hoặc rule giải quyết yêu cầu nào |
| Phạm vi | Global, pháp nhân, đơn vị, kho, nhóm người dùng |
| Giá trị theo môi trường | DEV, SIT, UAT, PRE-PROD, PROD |
| Nguồn chuẩn | Repository, export có kiểm soát hoặc system of record |
| Owner | Người chịu trách nhiệm nghiệp vụ/kỹ thuật |
| Version/baseline | Mốc cấu hình đã duyệt |
| Dependency | Role, workflow, package, API, dữ liệu tham chiếu |
| Test evidence | SIT/UAT, kết quả compare, ảnh/log và người xác nhận |
| Change history | CR, ngày, người sửa, lý do và phê duyệt |

### 4.3. Phân biệt cấu hình dùng chung và tham số theo môi trường

Một số cấu hình nên giống nhau giữa các môi trường vì chúng định nghĩa nghiệp vụ: trạng thái workflow, ngưỡng kiểm soát, mapping logic hoặc công thức tính. Một số giá trị phải khác theo môi trường: URL endpoint, tên queue, email nhận thông báo thử nghiệm, tenant ID, secret reference và lịch chạy kiểm thử.

| Nhóm | Ví dụ | Nguyên tắc |
|---|---|---|
| **Business configuration** | Rule duyệt PO trên 100 triệu, quy tắc đối chiếu | Đồng nhất theo baseline, trừ tham số local đã duyệt |
| **Environment configuration** | URL API, queue, mailbox, tenant endpoint | Inject riêng theo môi trường, có owner |
| **Secret/credential** | Password, private key, API token | Lưu trong secret vault, không đưa vào source hoặc artifact dạng rõ |
| **Operational setting** | Log level, timeout, lịch batch, retry limit | Theo chuẩn vận hành từng môi trường, phê duyệt khi ảnh hưởng SLA |

Không đưa URL hoặc secret của PROD vào package dùng cho DEV/UAT. Không để developer tự sửa trực tiếp tham số PROD rồi không cập nhật nguồn chuẩn. Nếu có ngoại lệ khẩn, phải ghi change record và đồng bộ lại baseline sau khi ổn định.

## 5. Chiến lược đánh số phiên bản

### 5.1. Quy ước version

Một quy ước đơn giản có thể dùng MAJOR.MINOR.PATCH:

- **MAJOR:** thay đổi không tương thích hoặc cần migration/đào tạo/điều chỉnh tích hợp đáng kể.
- **MINOR:** bổ sung chức năng tương thích ngược hoặc thêm cấu hình/extension có kiểm soát.
- **PATCH:** sửa lỗi nhỏ, không thay đổi hợp đồng dữ liệu hoặc hành vi công khai ngoài phạm vi sửa.

Đây là cách tổ chức version cho **solution package/extension**; không áp dụng máy móc cho mã release của ERP nền tảng nếu nhà cung cấp có lịch và quy ước riêng. Nếu một thay đổi tưởng nhỏ nhưng thay schema/API hoặc quyền, phải đánh giá mức ảnh hưởng trước khi quyết định số version.

### 5.2. Ví dụ lịch sử phiên bản

| Thành phần | Version | Thay đổi | Tương thích/phụ thuộc |
|---|---|---|---|
| Global template | 2.3.0 | Chuẩn hóa P2P cho hai pháp nhân | Nền tảng ERP 2026.Q3 |
| Global template | 2.4.0 | Bổ sung workflow phê duyệt chênh lệch AP | Cần role AP-APPROVER và regression P2P |
| AP Approval extension | 1.2.1 | Sửa lỗi hiển thị lý do từ chối | API contract 1.x |
| AP Approval extension | 1.3.0 | Thêm ngưỡng theo pháp nhân | Template 2.4.x, migration cấu hình |
| AP Approval extension | 1.3.2 | Sửa lỗi log khi ủy quyền | Không đổi schema, regression SoD |
| WMS-GR integration | 2.1.0 | Thêm correlation ID và idempotency key | API ERP receiving v2 |

Mỗi version phải có release note, commit/build ID, dependency, migration, test evidence và trạng thái phát hành. Không dùng cùng version string cho hai package có nội dung khác nhau.

### 5.3. Không sửa artifact sau khi đã phát hành

Sau khi artifact được build và lưu vào repository, coi nó là **immutable** (bất biến). Nếu phát hiện lỗi, build một artifact mới với version/build ID mới và ghi liên kết tới bản thay thế. Không ghi đè file cũ bằng nội dung khác nhưng giữ tên và version cũ, vì checksum, log test và bằng chứng phê duyệt sẽ không còn đáng tin.

## 6. Quản lý extension và dependency

### 6.1. Extension phải có hồ sơ vòng đời

Mỗi extension/package cần:

- Package ID, tên, version, owner nghiệp vụ và owner kỹ thuật.
- Mục đích, requirement/CR liên quan và phạm vi phân hệ/pháp nhân.
- Source repository, commit/tag, build pipeline và artifact location.
- Phiên bản ERP/runtime/API/schema được hỗ trợ.
- Dependency package, thư viện, cấu hình, role, bảng dữ liệu và dịch vụ ngoài.
- Quyền cần dùng, dữ liệu xử lý, thông tin nhạy cảm và logging.
- Migration/upgrade/uninstall plan, giới hạn rollback.
- Unit/integration/regression test, security scan và kết quả UAT.
- Release note, known issues, support owner và thời hạn bảo trì.

### 6.2. Dependency graph và thứ tự triển khai

Một release có thể gồm:

~~~text
ERP Platform 2026.Q4
   |
   +-- Global Template 2.4.0
   |      +-- Security Roles 1.2.0
   |      +-- AP Approval Extension 1.3.2
   |      +-- AP Configuration Bundle 2.4.0
   |
   +-- Integration Contract: Receiving API v2
          +-- WMS-GR Adapter 2.1.0
          +-- Monitoring/Retry Configuration 1.1.0
~~~

Đây là sơ đồ phụ thuộc minh họa. Trước khi cài đặt cần xác định **thứ tự thật** theo tài liệu của nền tảng: schema/data migration có thể phải chạy trước package; role phải tồn tại trước khi gán người dùng; endpoint phải sẵn sàng trước khi bật integration; feature flag chỉ được mở sau khi dependency đã đạt.

### 6.3. Kiểm tra tương thích

| Kiểm tra | Câu hỏi |
|---|---|
| Platform compatibility | Package có hỗ trợ bản ERP/runtime đích không? |
| API compatibility | Endpoint, payload, auth scope và response contract có khớp không? |
| Schema compatibility | Trường/bảng/enum đã tồn tại, có kiểu và constraint đúng không? |
| Configuration dependency | Workflow, role, lookup, sequence và tham số đã có chưa? |
| Data compatibility | Dữ liệu cũ có đáp ứng điều kiện mới? Có cần backfill/convert không? |
| Extension interaction | Hai extension có xung đột event, trigger, field hoặc quyền không? |
| Performance | Batch, report và transaction volume có nằm trong giới hạn? |
| Security | Package có quyền tối thiểu, xử lý secret an toàn và log phù hợp không? |

Không đánh giá dependency chỉ bằng việc package cài đặt thành công. Phải chạy kịch bản đầu cuối để kiểm tra **hành vi kết hợp** giữa ERP chuẩn, extension, tích hợp và dữ liệu đại diện.

## 7. Thiết kế các môi trường triển khai

### 7.1. Mục đích của từng môi trường

| Môi trường | Mục đích | Dữ liệu và quyền | Cổng trước khi chuyển tiếp |
|---|---|---|---|
| **DEV** | Phát triển, cấu hình, unit test và thử package | Dữ liệu giả lập; quyền developer có giới hạn | Build thành công, kiểm tra cơ bản, review code/config |
| **SIT** | Kiểm thử tích hợp giữa phân hệ và hệ thống ngoài | Bộ dữ liệu tích hợp được quản lý; tài khoản service thử nghiệm | Kịch bản giao diện, đối soát, retry và lỗi đạt |
| **UAT** | Người dùng nghiệp vụ xác nhận quy trình và kiểm soát | Dữ liệu đã ẩn danh hoặc dữ liệu tổng hợp; role gần thực tế | Owner ký UAT, defect trọng yếu được xử lý |
| **PRE-PROD** | Diễn tập phát hành, cutover, kiểm tra hiệu năng và cấu hình gần PROD | Bản sao dữ liệu theo chính sách, secret riêng | Release rehearsal, backup/restore, go/no-go |
| **PROD** | Giao dịch thật và vận hành chính thức | Dữ liệu thật, quyền tối thiểu, giám sát đầy đủ | Phê duyệt release, xác nhận smoke test và handover |

Không phải dự án nào cũng cần đủ năm môi trường riêng; có thể kết hợp một số tầng nếu kiến trúc và quy mô cho phép. Nhưng phải giữ **mục đích kiểm thử, quyền truy cập, dữ liệu và cổng phê duyệt** rõ ràng. Không dùng PROD làm môi trường phát triển hoặc thử nghiệm tự do.

### 7.2. Kiểm soát dữ liệu giữa môi trường

- DEV/SIT/UAT nên dùng dữ liệu giả lập, dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách bảo vệ dữ liệu.
- Nếu cần refresh dữ liệu từ PROD, phải có phê duyệt, mục đích, phương pháp masking/tokenization, quyền truy cập, thời hạn và log.
- Secret, certificate, API key, email và endpoint phải tách theo môi trường.
- Không sao chép tài khoản người dùng thật và quyền PROD vào UAT nếu không có cơ sở và phê duyệt.
- Sau refresh, xác minh lại endpoint và job schedule để tránh UAT gửi email thật, gọi ngân hàng thật hoặc tạo giao dịch trên hệ thống ngoài.

### 7.3. Quản lý environment drift

**Environment drift** là tình trạng cấu hình hoặc thành phần giữa các môi trường khác nhau ngoài những khác biệt được phê duyệt. Drift có thể xuất hiện do sửa trực tiếp, import thủ công, bản vá khẩn, refresh môi trường hoặc một package được cài lệch phiên bản.

Biện pháp kiểm soát:

1. Có inventory và baseline cho từng môi trường.
2. So sánh export/configuration snapshot định kỳ và trước mỗi release.
3. Phân loại khác biệt thành **expected** (ví dụ endpoint/secret) và **unexpected** (rule/role/version không đúng).
4. Mọi thay đổi trực tiếp phải có change record, người phê duyệt và bằng chứng.
5. Sau khi xử lý drift, đồng bộ repository/baseline để môi trường không quay lại trạng thái sai ở lần release sau.

Không ép mọi giá trị phải giống nhau tuyệt đối: URL, secret, tenant ID và một số tham số vận hành phải khác theo môi trường. Mục tiêu là **khác biệt có chủ đích, có tài liệu và có kiểm soát**.

## 8. Build, package và lưu artifact

### 8.1. Build một lần, promote cùng artifact

Quy trình tốt là tạo artifact từ source/configuration đã được chốt, kiểm tra và lưu vào nơi lưu trữ có quản lý. Sau đó **promote đúng artifact đó** qua SIT, UAT, PRE-PROD và PROD, chỉ inject environment configuration/secrets được phê duyệt.

~~~mermaid
flowchart TD
    A[Source và configuration đã review] --> B[Build/package]
    B --> C[Kiểm tra checksum, scan và manifest]
    C --> D[Artifact repository]
    D --> E[Deploy DEV/SIT]
    E --> F{SIT đạt?}
    F -->|Không| G[Fix source/config và build version mới]
    G --> B
    F -->|Có| H[Deploy UAT cùng artifact]
    H --> I{UAT được ký?}
    I -->|Không| G
    I -->|Có| J[PRE-PROD rehearsal]
    J --> K{Go/no-go?}
    K -->|Không| L[Hoãn release, xử lý issue]
    K -->|Có| M[Phê duyệt và deploy PROD cùng artifact]
    M --> N[Smoke test, monitor, handover]
~~~

Nếu phải build lại sau UAT, artifact mới phải có ID mới và cần đánh giá lại các bài kiểm thử bị ảnh hưởng. Không nói “cùng version” nếu binary hoặc package content đã thay đổi.

### 8.2. Artifact repository

Kho artifact nên cung cấp:

- Lưu trữ có phân quyền, version và retention policy.
- ID duy nhất, checksum/hash để xác minh toàn vẹn.
- Metadata về build, source commit/tag, toolchain, thời gian và người thực hiện.
- Trạng thái kiểm thử, phê duyệt, môi trường đã promote và release đang sử dụng.
- Quan hệ giữa artifact, package, dependency và manifest.
- Khả năng truy xuất bản trước, nhưng không cho ghi đè âm thầm.
- Audit log cho upload, download, promote, approve và delete theo chính sách.

Nếu nền tảng ERP không cung cấp cơ chế artifact repository, dự án có thể dùng kho package hoặc hệ thống quản lý release bên ngoài. Phải xác định **nguồn chuẩn duy nhất** để người vận hành không tải nhầm file từ email, thư mục chia sẻ hoặc máy cá nhân.

### 8.3. Checksum và tính toàn vẹn

Checksum (ví dụ SHA-256) giúp xác minh file được đưa tới môi trường đích giống file đã lưu trong kho. Nó **không chứng minh file an toàn hoặc đúng chức năng**. Cần kết hợp nguồn build tin cậy, review, scan, quyền repository và bằng chứng kiểm thử.

~~~text
Artifact ID: ERP-REL-2026-12-15.02
File: erp-release-2026-12-15.02.pkg
SHA-256: <giá trị hash do pipeline tạo>
Source revision: commit/tag đã được duyệt
Build run: pipeline/build ID
Verified by: release pipeline
~~~

Giá trị hash trong ví dụ là chỗ giữ chỗ; phải lấy hash thực tế từ công cụ khi phát hành. Không tự gõ hoặc sao chép hash từ một file khác.

## 9. Release manifest và hồ sơ triển khai

### 9.1. Manifest là bản mô tả release

**Release manifest** liệt kê toàn bộ thành phần của một release và cách triển khai. Nó là điểm nối giữa source, artifact, cấu hình, migration, test, phê duyệt và môi trường đích.

Ví dụ cấu trúc manifest minh họa:

~~~yaml
release_id: ERP-REL-2026-12-15.02
target_platform:
  product: ERP
  version: 2026.Q4
solution_baseline: 2.4.0
artifacts:
  - id: ap-approval
    version: 1.3.2
    file: ap-approval-1.3.2.pkg
    sha256: "<hash-from-build-pipeline>"
  - id: wms-gr-adapter
    version: 2.1.0
    file: wms-gr-2.1.0.pkg
    sha256: "<hash-from-build-pipeline>"
configuration:
  baseline: CFG-BASE-2.4.0
  environment_overrides: PREPROD-ERP-2026-12
migrations:
  - id: MIG-AP-014
    version: 014
    order: 1
deployment:
  sequence: release-runbook-02
  smoke_test: SMOKE-ERP-04
approvals:
  business_owner: pending
  change_authority: pending
~~~

Manifest trên chỉ minh họa cấu trúc. Khi sử dụng thật, phải kiểm tra schema, công cụ triển khai và yêu cầu nền tảng; không đưa password, token hoặc private key vào manifest. Secret chỉ được tham chiếu qua vault/secret manager và tên định danh theo môi trường.

### 9.2. Trường cần có trong manifest

| Nhóm | Thông tin tối thiểu |
|---|---|
| Identity | Release ID, tên, ngày tạo, trạng thái và owner |
| Platform | ERP version, database/runtime, module/feature liên quan |
| Baseline | Global template/config baseline và local configuration version |
| Artifact | Package ID, version, file location, checksum, build ID |
| Source | Repository, commit/tag, pipeline, build provenance |
| Dependency | Package/API/schema/role/data dependency và thứ tự |
| Migration | Script/version, precheck, execution order, recovery note |
| Environment | Target, override được phép, endpoint/secret reference |
| Test | Unit/SIT/UAT/regression/security/performance evidence |
| Deployment | Runbook, owner, thời gian, bước xác minh và rollback/forward-fix |
| Approval | Business, technical, security, change authority theo phạm vi |
| Operations | Monitoring, alert, support contact, known issue và handover |

### 9.3. Release note và traceability

Mỗi release note nên mô tả:

- Yêu cầu/CR/defect được xử lý.
- Hành vi thay đổi trước và sau.
- Package, cấu hình, migration và dependency liên quan.
- Tác động tới người dùng, role, dữ liệu và tích hợp.
- Known issues, giới hạn và workaround.
- Test đã chạy, kết quả và các phạm vi chưa kiểm tra.
- Hướng dẫn vận hành, đào tạo và thời điểm có hiệu lực.

Một thay đổi phải truy vết được theo chuỗi:

~~~text
Requirement / Change Request
    -> Design / Configuration ID
    -> Source commit / Package version
    -> Build artifact + checksum
    -> Release manifest
    -> SIT/UAT evidence
    -> Approval
    -> Deployment log
    -> Production verification
~~~

Không để package không có requirement owner hoặc không biết ai đã chấp thuận được cài vào PROD.

## 10. Quản lý migration cấu hình và dữ liệu

### 10.1. Phân biệt migration

| Loại migration | Ví dụ | Rủi ro cần kiểm soát |
|---|---|---|
| **Configuration migration** | Chuyển workflow, role, lookup và tham số | Giá trị sai môi trường, ghi đè cấu hình local |
| **Schema migration** | Thêm trường, bảng, index, constraint | Không tương thích package cũ, khóa bảng, hiệu năng |
| **Reference data migration** | Nạp UoM, tax code, payment terms | Mã trùng, mapping sai, thiếu ngày hiệu lực |
| **Master data migration** | Nhà cung cấp, khách hàng, hàng hóa | Duplicate, sai chủ sở hữu, thiếu trường |
| **Open transaction migration** | PO mở, GR chưa đối chiếu, invoice chưa thanh toán | Sai trạng thái, số lượng, số dư hoặc liên kết |
| **Historical data migration** | Lịch sử chứng từ, audit, báo cáo quá khứ | Khối lượng, retention, quyền truy cập và đối soát |

Không coi tất cả migration là một bước import. Mỗi loại có cách kiểm thử, đối soát và phê duyệt riêng.

### 10.2. Migration script cần có version và khả năng kiểm soát chạy lại

Một migration record nên có:

- Migration ID/version và release sử dụng.
- Mục đích, bảng/đối tượng/phạm vi bị ảnh hưởng.
- Precondition, dữ liệu đầu vào, số lượng dự kiến và quyền thực hiện.
- Execution order, thời gian dự kiến, lock/downtime nếu có.
- Log kết quả, số bản ghi thành công/lỗi và reconciliation.
- Cách xử lý khi chạy dở hoặc chạy lại; có idempotency hay không.
- Rollback hoặc forward-fix đã được đánh giá và phê duyệt.

Nếu migration có thể chạy lại an toàn, cần định nghĩa khóa nhận dạng và điều kiện bỏ qua bản ghi đã xử lý. Nếu không idempotent, phải có guard/checkpoint để ngăn chạy hai lần. Không chạy lại script sau lỗi chỉ vì lần đầu không thấy thông báo thành công; cần kiểm tra trạng thái thực tế.

### 10.3. Quy tắc dữ liệu sau migration

Đối soát theo:

- Số lượng bản ghi nguồn/đích, số bản ghi bỏ qua và lỗi.
- Tổng số lượng, tổng tiền theo tiền tệ, pháp nhân và kỳ.
- Trạng thái chứng từ mở/đóng và quan hệ giữa các chứng từ.
- ID nguồn, ID đích, mapping và ngày hiệu lực.
- Quyền truy cập, owner và audit trail.
- Mẫu giao dịch đầu cuối sau nạp.

Tổng số bản ghi bằng nhau không chứng minh dữ liệu đúng; cần so cả nội dung, trạng thái, khóa liên kết và các chỉ tiêu tài chính.

## 11. Quy trình phát hành và promotion qua môi trường

### 11.1. Các cổng kiểm soát

| Gate | Nội dung phải đạt | Người xác nhận |
|---|---|---|
| **G0 — Scope freeze** | Release scope, requirement, version và target environment đã chốt | Product/Process Owner, PMO |
| **G1 — Build ready** | Source review, package build, manifest, checksum và dependency hợp lệ | Technical Lead/Release Engineer |
| **G2 — SIT ready** | Cấu hình, migration và giao diện đã triển khai vào SIT; dữ liệu thử sẵn sàng | Integration/Test Lead |
| **G3 — UAT accepted** | Quy trình, quyền, ngoại lệ và tiêu chí nghiệp vụ được người dùng xác nhận | Business Owner/Key User |
| **G4 — Production readiness** | Regression, security, backup/restore, cutover rehearsal, monitoring và support đã đạt | IT Operations, Security, Business Owner |
| **G5 — Go/No-Go** | Rủi ro còn mở, lịch, người trực, phương án phục hồi và phê duyệt release rõ | Change Authority/Steering theo thẩm quyền |
| **G6 — Post-deploy verification** | Smoke test, đối soát, log, giám sát và handover đạt | Release Lead + Service Owner |

Không bỏ gate chỉ vì release nhỏ. Có thể điều chỉnh độ sâu kiểm tra theo rủi ro, nhưng phải ghi rõ gate nào áp dụng, bằng chứng nào được chấp nhận và ai có quyền miễn trừ.

### 11.2. Runbook triển khai

Một runbook nên có các bước có thể thực hiện và xác nhận:

1. **Thông báo và freeze:** xác nhận cửa sổ triển khai, giao dịch cần dừng, người liên hệ và trạng thái hệ thống.
2. **Pre-check:** xác minh platform version, disk/space, endpoint, quyền, dependency, trạng thái queue, batch và lịch tác vụ.
3. **Backup/checkpoint:** xác nhận bản backup hoặc checkpoint phù hợp, thời gian, khả năng phục hồi và người chịu trách nhiệm.
4. **Đối chiếu baseline:** so sánh môi trường đích với cấu hình được duyệt; phân loại drift.
5. **Migration:** chạy schema/config/reference migration đúng thứ tự; lưu log và số lượng.
6. **Deploy package:** lấy artifact đúng ID từ repository, kiểm tra checksum, cài theo manifest và lưu deployment log.
7. **Inject environment settings:** endpoint, secret reference, queue và lịch chạy theo môi trường; không đưa secret vào log.
8. **Cấu hình quyền:** gán role và data scope đã duyệt; kiểm tra tài khoản service và quyền đặc quyền.
9. **Enable integration/feature:** bật sau khi dependency sẵn sàng; kiểm tra route, retry và feature flag.
10. **Smoke test:** đăng nhập, kiểm tra phân hệ, tạo giao dịch thử an toàn, chạy đối soát và xác nhận log.
11. **Business verification:** key user xác nhận các giao dịch trọng yếu và dữ liệu mẫu.
12. **Monitor/handover:** theo dõi lỗi, hiệu năng, queue và ticket; chuyển trách nhiệm sang Service Owner.

Mỗi bước cần **owner, thời gian bắt đầu/kết thúc, kết quả, bằng chứng và tiêu chí dừng**. Runbook phải chỉ rõ lệnh hoặc thao tác đúng theo công cụ của nền tảng; không thay bằng câu chung như “cài package và kiểm tra”.

### 11.3. Release calendar và phối hợp liên phòng ban

Lịch phát hành phải xét:

- Chu kỳ đóng sổ, kỳ kê khai thuế, kiểm kê, mùa cao điểm và thời gian thanh toán.
- Giờ hoạt động của kho, nhà máy, trung tâm dịch vụ và các múi giờ.
- Thời gian dừng của hệ thống ngoài, ngân hàng, cổng hóa đơn và đối tác tích hợp.
- Lịch nâng cấp nền tảng của nhà cung cấp ERP.
- Năng lực trực hỗ trợ, người phê duyệt và khả năng gọi đội khôi phục.
- Release khác đang dùng chung API, database, master data hoặc môi trường.

Không lên lịch thay đổi workflow AP đúng lúc đóng kỳ nếu chưa đánh giá rủi ro. Nếu một release ảnh hưởng nhiều pháp nhân, cần thông báo và xác nhận readiness theo từng đơn vị, không chỉ theo giờ của trụ sở.

## 12. Rollback, forward-fix và phục hồi dịch vụ

### 12.1. Phân biệt các cách phục hồi

| Phương án | Ý nghĩa | Khi phù hợp |
|---|---|---|
| **Rollback application/package** | Quay về artifact ứng dụng trước | Bản mới lỗi nhưng schema/data vẫn tương thích với bản trước |
| **Restore configuration baseline** | Khôi phục cấu hình đã chụp và phê duyệt | Tham số/workflow bị thay sai và có thể phục hồi an toàn |
| **Database restore/PITR** | Khôi phục database tới checkpoint/thời điểm | Sự cố dữ liệu nghiêm trọng; cần phối hợp business continuity và đánh giá mất giao dịch |
| **Forward-fix** | Sửa tiếp trên phiên bản mới để đưa hệ thống về trạng thái đúng | Schema hoặc giao dịch đã thay đổi khiến rollback không an toàn |
| **Feature disable/traffic isolation** | Tắt chức năng mới hoặc cô lập giao diện bị lỗi | Lỗi nằm trong extension/feature hoặc hệ thống ngoài, phần lõi còn hoạt động |
| **Compensating transaction** | Ghi giao dịch đảo/điều chỉnh theo nghiệp vụ và audit | Giao dịch tài chính/kho đã ghi nhận, không thể xóa dấu vết hợp lệ |

Không đồng nhất rollback ứng dụng với rollback dữ liệu. Một package có thể quay lại version trước, nhưng migration schema hoặc transaction đã phát sinh có thể không đảo được an toàn.

### 12.2. ERP có giao dịch thật: không xóa lịch sử để quay lại

Sau khi hệ thống PROD đã nhận PO, GR, invoice hoặc payment, việc restore toàn bộ database về trước release có thể làm mất giao dịch hợp lệ phát sinh sau checkpoint. Đối với sổ kế toán và giao dịch kho, cần tuân thủ nguyên tắc **đảo/điều chỉnh bằng chứng từ hợp lệ** theo chính sách thay vì xóa hoặc sửa trực tiếp dữ liệu đã ghi sổ.

Trước release, cần xác định:

- Release có thay schema hoặc dữ liệu persistent không?
- Bản package cũ có đọc được schema mới không?
- Migration có thể đảo ngược không, và điều kiện nào khiến đảo ngược mất dữ liệu?
- Có giao dịch thật nào phát sinh sau checkpoint cần bảo toàn không?
- Cần dừng giao dịch, chuyển queue sang chế độ chờ hay cô lập một chức năng?
- RTO/RPO đã được phê duyệt và có thể đạt bằng phương án phục hồi không?

Nếu không thể chứng minh rollback an toàn, kế hoạch nên ưu tiên **forward-fix hoặc khôi phục có kiểm soát** và có người phê duyệt. Không hứa “rollback trong 15 phút” nếu chưa diễn tập và đo thời gian thực tế.

### 12.3. Điều kiện kích hoạt phục hồi

Ví dụ các trigger cần được định nghĩa trước:

- Không thể đăng nhập hoặc truy cập phân hệ trọng yếu vượt ngưỡng thời gian.
- Giao dịch bị ghi trùng, mất, sai số tiền/số lượng hoặc không đối soát được.
- Kiểm soát phê duyệt/SoD bị bypass.
- Dữ liệu nhạy cảm lộ ra ngoài phạm vi.
- Tích hợp tạo giao dịch trùng hoặc backlog vượt giới hạn an toàn.
- Hiệu năng giảm tới mức ảnh hưởng vận hành trọng yếu.

Quyết định rollback/forward-fix thuộc Change Authority/Incident Commander theo quy chế. Runbook phải có **người gọi quyết định, điều kiện tiếp tục, điều kiện dừng và người xác nhận sau phục hồi**.

### 12.4. Diễn tập phục hồi

Không chỉ đọc runbook. Cần thực hành trong PRE-PROD hoặc môi trường tương đương:

1. Deploy bản mới và tạo giao dịch thử đại diện.
2. Kích hoạt một lỗi đã chọn trước.
3. Cô lập chức năng hoặc áp dụng phương án phục hồi.
4. Kiểm tra package/version, cấu hình, schema và trạng thái giao dịch.
5. Đối soát dữ liệu trước/sau, kiểm tra log và audit.
6. Đo thời gian khôi phục, lượng dữ liệu có thể mất theo RPO và xác nhận RTO.
7. Ghi bài học, cập nhật runbook và phê duyệt lại.

## 13. Bảo mật, phân quyền và audit trong quản lý release

### 13.1. Phân tách nhiệm vụ

Một release thường có developer, người build, người triển khai, người phê duyệt nghiệp vụ và người vận hành. Tùy quy mô, một cá nhân có thể kiêm vai trò, nhưng cần kiểm soát độc lập với thay đổi rủi ro cao.

| Hoạt động | Vai trò thực hiện | Kiểm soát |
|---|---|---|
| Sửa source/configuration | Developer/Configuration Analyst | Review, branch protection, ticket |
| Phê duyệt thay đổi | Product/Process Owner, Security/Finance nếu liên quan | Không tự phê duyệt thay đổi do chính mình đề xuất ở trường hợp bị cấm |
| Build artifact | CI/CD hoặc Release Engineer | Build từ revision đã duyệt, log và checksum |
| Approve release | Change Authority | Kiểm tra test evidence, risk, dependency và lịch |
| Deploy PROD | Release/Operations role | Quyền tối thiểu, phiên triển khai có log |
| Xác nhận nghiệp vụ | Key User/Business Owner | Smoke/UAT theo tiêu chí, độc lập với người triển khai |
| Audit/access review | Security/Compliance/Internal Control | Kiểm tra lịch sử và quyền định kỳ |

### 13.2. Bảo vệ secret và thông tin môi trường

- Không commit password, token, private key, certificate private material hoặc connection string có credential vào source.
- Không đưa secret thật vào manifest, release note, ticket hoặc log.
- Dùng vault/secret manager nếu kiến trúc hỗ trợ; phân quyền theo workload và môi trường.
- Rotate secret khi lộ, thay nhà cung cấp hoặc hết hạn; thu hồi credential cũ sau xác nhận.
- Tách service account theo tích hợp; không dùng chung một tài khoản toàn quyền cho nhiều luồng.
- Mask dữ liệu cá nhân/tài chính khi sao chép môi trường; kiểm soát quyền tải và xuất dữ liệu.
- Bảo vệ artifact repository, ký artifact nếu pipeline/nền tảng hỗ trợ và kiểm tra provenance.

### 13.3. Audit trail của thay đổi

Audit log cần cho phép trả lời:

- Ai yêu cầu, ai review, ai phê duyệt và ai triển khai?
- Thành phần/version nào được thay đổi, từ trạng thái nào sang trạng thái nào?
- Artifact ID/checksum nào được cài ở môi trường nào?
- Khi nào migration chạy, ai chạy, bao nhiêu bản ghi thành công/lỗi?
- Smoke test và đối soát cho kết quả gì?
- Có ngoại lệ, thay đổi khẩn hoặc rollback không; ai chấp thuận?

Log phải được bảo vệ khỏi sửa/xóa trái phép, có thời hạn lưu giữ theo chính sách và có thể truy xuất khi điều tra. Screenshot đơn lẻ không thay thế log có định danh, thời gian và nguồn đáng tin.

## 14. Ví dụ thực hành: release ERP cho quy trình P2P

> **Tình huống giả định:** Công ty An Phú vận hành một pháp nhân và hai kho. Release R2 bổ sung kiểm soát phê duyệt chênh lệch hóa đơn, nâng adapter WMS nhận hàng và chuẩn hóa role AP. Nền tảng ERP đang ở bản 2026.Q4. Đây là dữ liệu minh họa, không đại diện một sản phẩm hoặc khách hàng cụ thể.

### 14.1. Phạm vi release

| Thành phần | Baseline hiện tại | Release R2 | Lý do |
|---|---|---|---|
| ERP platform | 2026.Q4 | 2026.Q4 | Không nâng platform trong release này |
| Global template | 2.3.0 | 2.4.0 | Thêm workflow duyệt chênh lệch AP |
| AP Approval extension | 1.2.1 | 1.3.2 | Thêm ngưỡng theo pháp nhân và sửa audit log |
| WMS-GR adapter | 2.0.0 | 2.1.0 | Bổ sung correlation ID/idempotency key |
| Security Roles | 1.1.0 | 1.2.0 | Tách quyền nhập hóa đơn và duyệt ngoại lệ |
| Configuration baseline | CFG-BASE-2.3.0 | CFG-BASE-2.4.0 | Cập nhật workflow và role mapping |

### 14.2. Dependency và thứ tự triển khai

1. Xác nhận ERP platform 2026.Q4 và API receiving v2 có mặt trên môi trường đích.
2. Kiểm tra precondition và backup/checkpoint cho schema/config migration.
3. Triển khai role catalog 1.2.0 và cấu hình workflow 2.4.0 theo thứ tự được xác nhận.
4. Cài AP Approval extension 1.3.2.
5. Cài WMS-GR adapter 2.1.0, cấu hình endpoint/secret reference riêng theo môi trường.
6. Chạy migration cấu hình và kiểm tra mapping theo pháp nhân.
7. Chỉ bật workflow và integration sau khi smoke test dependency đạt.
8. Chạy P2P end-to-end, kiểm tra SoD, đối soát và retry.

Thứ tự trên là kế hoạch minh họa. Khi thực hiện phải căn cứ dependency thực tế của sản phẩm, package và migration; nếu schema phải được nâng trước extension, cần đưa bước đó lên đúng vị trí.

### 14.3. Bộ kiểm thử và tiêu chí release

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| R2-SIT-01 | WMS gửi GR hợp lệ một lần | ERP nhận đúng một GR, có source ID và correlation ID |
| R2-SIT-02 | WMS gửi lại cùng source ID sau timeout | Không tạo GR nghiệp vụ trùng; log ghi các lần retry |
| R2-UAT-03 | Invoice lệch giá vượt ngưỡng | Vào hàng đợi phê duyệt, chưa ghi AP trái chính sách |
| R2-UAT-04 | Người nhập invoice thử tự duyệt chênh lệch | Bị chặn nếu SoD yêu cầu người khác duyệt |
| R2-UAT-05 | Approver đúng pháp nhân/hạn mức duyệt | Duyệt được, log ghi actor và thời điểm |
| R2-REG-06 | Invoice khớp PO/GR | Luồng cũ vẫn hoạt động, không phát sinh lỗi mới |
| R2-REG-07 | Đóng kỳ AP và đối soát GL | Số liệu và quyền kỳ vẫn đúng baseline |

Điều kiện phát hành: không còn defect Critical/High chưa được xử lý hoặc quyết định theo quy chế; tất cả test bắt buộc đạt; manifest/checksum khớp; role và endpoint đã xác nhận; backup/recovery rehearsal đạt; Business Owner và Change Authority ký go/no-go.

### 14.4. Phát hiện sau deploy và cách xử lý

Giả sử sau khi R2 triển khai, 3 giao dịch GR bị đưa vào hàng đợi lỗi do một mapping mới. Không được tự chạy lại toàn bộ batch trước khi xác định ba giao dịch đã được ghi một phần hay chưa.

Trình tự xử lý:

1. Tạm dừng retry tự động cho nhóm lỗi bị ảnh hưởng nếu có nguy cơ tạo trùng.
2. Dùng source ID/correlation ID kiểm tra trạng thái nguồn và ERP đích.
3. Đối soát số lượng GR đã ghi, chưa ghi và bị ghi một phần.
4. Xác định lỗi do mapping, package hay dữ liệu nguồn; lưu log.
5. Nếu có thể sửa cấu hình an toàn, thực hiện change khẩn có phê duyệt và kiểm thử trên mẫu.
6. Nếu không thể bảo đảm tính đúng, cô lập adapter và xử lý giao dịch theo quy trình dự phòng được duyệt.
7. Sau forward-fix, chạy lại từng giao dịch theo cơ chế idempotency, đối soát và xác nhận với kho.

Không rollback toàn bộ database chỉ vì ba giao dịch lỗi nếu điều đó làm mất các giao dịch hợp lệ khác đã phát sinh sau deploy. Quyết định phục hồi phải dựa trên trạng thái dữ liệu thực tế và RTO/RPO.

## 15. Bài tập thực hành

### Đề bài

Dựa trên tình huống An Phú và release R2:

1. Hãy nêu ba lớp version cần ghi riêng trong hồ sơ release và giải thích vì sao không thể chỉ ghi ERP 2026.Q4.
2. Nếu extension AP Approval được build lại sau khi UAT đã ký, nhóm dự án phải làm gì trước khi deploy PROD?
3. Manifest có thể chứa endpoint và tên secret reference không? Có được chứa token/password thật không?
4. Một migration đã chạy một phần rồi mất kết nối. Hãy liệt kê các kiểm tra trước khi quyết định chạy lại.
5. Sau deploy, ba GR lỗi do mapping. Vì sao không nên chạy lại batch ngay hoặc restore toàn bộ database ngay?
6. Nêu ít nhất năm bằng chứng cần có để Change Authority phê duyệt release.

### Tự đối chiếu

1. Ghi riêng **platform version 2026.Q4**, **global template/configuration baseline 2.4.0** và **package/artifact versions** như AP Approval 1.3.2, WMS-GR 2.1.0. Một platform version không thể cho biết cấu hình và extension nào đang chạy.
2. Build mới phải có build ID/artifact ID/checksum mới; phân tích khác biệt, chạy lại các test bị ảnh hưởng và regression cần thiết, cập nhật manifest/release note, phê duyệt lại nếu baseline thay đổi. Không dùng kết quả UAT của binary cũ để chứng minh binary mới đã đạt.
3. Manifest có thể ghi endpoint không nhạy cảm và **tên tham chiếu** tới secret vault theo môi trường. Không ghi token, password, private key hoặc credential thật.
4. Kiểm tra execution log/checkpoint, số bản ghi đã xử lý, khóa nhận dạng, trạng thái dữ liệu đích, tính idempotent, dependency và điều kiện rollback/forward-fix. Chỉ chạy lại khi biết chắc cách tránh xử lý trùng.
5. Batch có thể đã ghi một phần; chạy lại mù quáng tạo trùng. Restore database có thể làm mất giao dịch hợp lệ sau checkpoint. Cần cô lập, đối soát từng source ID, chọn forward-fix hoặc phục hồi có kiểm soát.
6. Manifest và checksum, dependency/platform compatibility, SIT/UAT/regression/security evidence, migration/reconciliation result, backup/restore rehearsal, release runbook, owner trực, risk/defect register và chữ ký Business/Technical/Change Authority.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ quản lý version của mã nguồn | Không biết cấu hình và package nào đang chạy | Version riêng platform, template/config và artifact |
| Sửa trực tiếp PROD không ghi change | Mất baseline, lần deploy sau ghi đè | Emergency change record và đồng bộ baseline |
| Build lại giữa UAT và PROD nhưng giữ version cũ | Bằng chứng UAT không còn tương ứng artifact triển khai | Artifact immutable, build ID và checksum |
| Gộp secret vào package | Lộ credential khi chia sẻ hoặc lưu artifact | Secret vault, environment injection, access review |
| Không ghi dependency | Package cài được nhưng chạy lỗi do thiếu role/schema/API | Manifest và dependency check |
| Migration không có checkpoint/idempotency | Chạy lại tạo dữ liệu trùng hoặc trạng thái nửa chừng | Migration ledger, guard, execution log và reconciliation |
| Coi mọi cấu hình giữa môi trường phải giống hệt | Dùng nhầm endpoint/secret hoặc phá dữ liệu thật | Tách business config và environment config |
| Chỉ smoke test màn hình đăng nhập | Không phát hiện lỗi workflow, tích hợp và đối soát | Test theo luồng đầu cuối, quyền và ngoại lệ |
| Rollback ứng dụng đồng nghĩa rollback dữ liệu | Mất giao dịch thật hoặc sai sổ | Kế hoạch riêng cho package, schema, config và transaction |
| Không có owner vận hành sau release | Alert và lỗi không ai tiếp nhận | Handover, monitoring owner, SLA và runbook |
| Không lưu release note và known issues | Người dùng không biết hành vi đã thay đổi | Release communication và tài liệu cập nhật |
| Không kiểm tra drift | UAT/PROD chạy cấu hình khác nhau | Snapshot, compare và change control |

## 17. Checklist quản lý phiên bản và phát hành

- [ ] Có inventory cấu hình, extension, integration, migration và dữ liệu liên quan.
- [ ] Platform, solution/configuration baseline và từng package/artifact có version riêng.
- [ ] Baseline có owner, phạm vi, ngày hiệu lực, người duyệt và test evidence.
- [ ] Cấu hình nghiệp vụ được tách khỏi endpoint, secret và tham số môi trường.
- [ ] Extension có source, dependency, compatibility matrix, migration và support owner.
- [ ] Artifact được build từ revision đã duyệt, lưu trong repository và không bị ghi đè.
- [ ] Checksum/ID được xác minh trước khi promote sang môi trường tiếp theo.
- [ ] Release manifest liệt kê artifact, version, dependency, migration, test và approval.
- [ ] DEV/SIT/UAT/PRE-PROD/PROD có mục đích, dữ liệu, quyền và cổng riêng.
- [ ] Environment drift được phát hiện, phân loại và xử lý bằng change record.
- [ ] Migration có precheck, execution log, idempotency/checkpoint và đối soát.
- [ ] Runbook có thứ tự triển khai, owner, tiêu chí dừng và smoke test.
- [ ] Có backup/restore hoặc phương án phục hồi được diễn tập; RTO/RPO rõ.
- [ ] Kế hoạch rollback/forward-fix phân biệt package, config, schema và transaction.
- [ ] Secret được quản lý an toàn; quyền triển khai PROD và phê duyệt được kiểm soát.
- [ ] UAT, regression, security và tích hợp có bằng chứng phù hợp với release cuối cùng.
- [ ] Change Authority ký go/no-go; Service Owner nhận monitoring, known issues và hỗ trợ.
- [ ] Sau deploy có smoke test, đối soát, log và xác nhận đóng release.

**Điểm cốt lõi:** Quản lý phiên bản cấu hình, gói mở rộng và artifact triển khai giúp nhóm ERP biết **đang chạy thành phần nào, được build từ đâu, phụ thuộc những gì, đã kiểm thử và phê duyệt ra sao**. Khi baseline, manifest, artifact bất biến, migration, promotion gate và phương án phục hồi được quản lý cùng nhau, mỗi release có thể được triển khai lặp lại, truy vết và bàn giao vận hành an toàn.
