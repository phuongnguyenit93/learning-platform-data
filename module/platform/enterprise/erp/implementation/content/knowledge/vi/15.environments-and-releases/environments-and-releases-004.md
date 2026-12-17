# Chuyển cấu hình giữa môi trường theo quy trình có kiểm soát

## 1. Mục tiêu và bối cảnh phát hành ERP

Trong **ERP_IMPLEMENTATION**, cấu hình quyết định cách hệ thống thực thi quy trình mua hàng, bán hàng, kho, kế toán, sản xuất, nhân sự và các kiểm soát liên quan. Một thay đổi nhỏ như hạn mức phê duyệt, tài khoản hạch toán, dung sai đối chiếu hóa đơn, đơn vị tính hoặc quy tắc định tuyến tích hợp có thể tác động đến nhiều pháp nhân và giao dịch đang chạy.

Dự án ERP thường có nhiều môi trường: môi trường phát triển/cấu hình, kiểm thử tích hợp, kiểm thử người dùng, tiền sản xuất và sản xuất. Nhóm triển khai phải chuyển cấu hình đã xây dựng và kiểm thử từ môi trường này sang môi trường khác. Nếu người dùng sửa trực tiếp ở production, nhóm quên một dependency, dùng nhầm endpoint hoặc đưa cấu hình chưa được UAT xác nhận, các môi trường sẽ lệch nhau và kết quả kiểm thử không còn đại diện cho bản phát hành thật.

**Chuyển cấu hình có kiểm soát** (*configuration promotion*) là quy trình quản lý thay đổi từ lúc yêu cầu được duyệt, cấu hình được tạo và đóng gói, qua các môi trường kiểm thử, đến khi được triển khai vào production với phiên bản, người chịu trách nhiệm, bằng chứng và phương án xử lý sự cố rõ ràng.

Sau bài học, người học có thể:

- Phân biệt cấu hình dùng chung, cấu hình phụ thuộc môi trường, dữ liệu chủ, dữ liệu giao dịch, mã tùy biến và thông tin bí mật.
- Thiết kế luồng promotion giữa DEV/CONFIG, TEST/SIT, UAT, PRE-PROD và PROD.
- Quản lý phiên bản, dependency, package, tham số môi trường và lịch sử thay đổi.
- Thiết lập kiểm soát phê duyệt, phân tách nhiệm vụ, kiểm thử và điều kiện go/no-go.
- Lập release manifest, runbook triển khai, kế hoạch rollback/roll-forward và quy trình emergency change.
- Phát hiện configuration drift, kiểm soát thay đổi sau go-live và bảo đảm khả năng tái lập một bản phát hành.

## 2. Phân biệt cấu hình, mã nguồn, dữ liệu và bí mật

Trước khi thiết kế quy trình promotion, cần phân loại đúng thứ sẽ được chuyển. Không phải mọi thứ nhìn thấy trên màn hình ERP đều là cấu hình có thể export rồi import nguyên trạng.

| Loại | Ví dụ | Cách quản lý |
| --- | --- | --- |
| **Cấu hình nghiệp vụ** | Workflow phê duyệt, dung sai đối chiếu PO–GR–IV, quy tắc phân bổ, điều kiện trạng thái | Version, review, package, kiểm thử và phê duyệt |
| **Cấu hình tổ chức/pháp nhân** | Company code, kho, đơn vị, kỳ kế toán, tài khoản hạch toán | Quản lý theo phạm vi, dependency và ngày hiệu lực |
| **Cấu hình tích hợp** | Endpoint, mapping, schema version, routing, timeout, retry | Chuyển phần logic có kiểm soát; giá trị endpoint tách theo môi trường |
| **Cấu hình bảo mật** | Role, permission, SoD, chính sách xác thực | Review độc lập, kiểm thử quyền, giới hạn truy cập |
| **Mã nguồn/tùy biến** | Extension, plugin, script, API adapter, report code | Quản lý trong hệ thống version control/build pipeline phù hợp |
| **Dữ liệu chủ** | Nhà cung cấp, khách hàng, hàng hóa, đơn vị tính, chart of accounts | Data governance và migration; không coi là package cấu hình thông thường |
| **Dữ liệu giao dịch/số dư** | PO, hóa đơn, tồn kho, AR/AP, số dư mở | Quy trình migration/cutover hoặc giao dịch vận hành riêng |
| **Thông tin bí mật** | Password, API key, certificate private key, token | Secret vault/secure parameter store; không nhúng vào package |
| **Tham số riêng môi trường** | URL API, tenant ID, email nhận cảnh báo, tên queue, path lưu file | Externalize và gán giá trị theo từng môi trường |

Một package có thể chứa quy tắc nghiệp vụ và tham chiếu tới một role, nhưng không nên mang theo mật khẩu, token hay dữ liệu giao dịch thật. Cấu hình role cũng cần được xem xét kỹ: một role ID ở DEV có thể không tương ứng với role ID ở PROD nếu tạo thủ công không thống nhất.

### 2.1. Ba lớp cấu hình quan trọng

Có thể phân thành:

1. **Cấu hình nền tảng và tổ chức:** pháp nhân, lịch kỳ, kho, ngôn ngữ, múi giờ, chart of accounts, cấu trúc tổ chức.
2. **Cấu hình quy trình và kiểm soát:** workflow, hạn mức, dung sai, định tuyến, tài khoản định khoản, điều kiện ghi sổ, phân quyền.
3. **Cấu hình kỹ thuật theo môi trường:** URL, queue, certificate reference, tên tenant, lịch job, endpoint đối tác, ngưỡng giám sát.

Lớp 1 và 2 thường cần có phiên bản và được kiểm soát qua các môi trường. Lớp 3 cần cùng một **cấu trúc tham số** nhưng giá trị thực tế khác nhau theo môi trường. Không nên thay URL production bằng URL test trong một package dùng chung rồi quên đổi khi phát hành.

## 3. Vai trò của các môi trường trong vòng đời phát hành

Tên và số lượng môi trường tùy sản phẩm ERP, quy mô dự án và hợp đồng triển khai. Mô hình tham khảo:

| Môi trường | Mục đích | Ai sử dụng | Quy tắc thay đổi |
| --- | --- | --- | --- |
| **DEV/CONFIG** | Tạo, thử cấu hình và phát triển phần mở rộng | Tư vấn chức năng, developer, architect | Thay đổi thường xuyên; phải có ticket và version |
| **TEST/SIT** | Kiểm thử chức năng và tích hợp liên hệ thống | QA, IT, data, key user được phân công | Chỉ nhận package đã qua review/build; giữ ổn định theo chu kỳ test |
| **UAT** | Người dùng xác nhận quy trình và kết quả nghiệp vụ | Process owner, key user, Finance, Operations | Thay đổi có kiểm soát; chỉ sửa lỗi đã ghi nhận và kiểm thử lại |
| **PRE-PROD** | Diễn tập gần production, kiểm tra quyền, hiệu năng, runbook và cutover | Release lead, IT Ops, key user, vendor | Cấu hình và dữ liệu gần production; truy cập chặt |
| **PROD** | Xử lý giao dịch thật | Người dùng nghiệp vụ và đội vận hành | Chỉ triển khai qua release được phê duyệt; hạn chế quyền sửa trực tiếp |

Không phải mọi dự án đều cần một môi trường riêng cho từng mục đích. Có thể dùng một TEST cho cả functional test và SIT, nhưng phải quản lý lịch sử package, dữ liệu và trạng thái test để không ghi nhận nhầm kết quả từ phiên bản khác.

### 3.1. Luồng promotion tham chiếu

```mermaid
flowchart LR
    A["DEV / CONFIG\nTạo cấu hình, lưu version"] --> B["Review & Package\nDependency, manifest, phê duyệt"]
    B --> C["TEST / SIT\nKiểm thử chức năng và tích hợp"]
    C --> D{"SIT đạt?"}
    D -->|Không| A
    D -->|Có| E["UAT\nNgười dùng xác nhận nghiệp vụ"]
    E --> F{"UAT ký duyệt?"}
    F -->|Không| A
    F -->|Có| G["PRE-PROD\nDiễn tập release và cutover"]
    G --> H{"Readiness đạt?"}
    H -->|Không| A
    H -->|Có| I["PROD\nTriển khai có kiểm soát"]
    I --> J["Smoke test, monitoring, handover"]
```

Package phải được nhận diện xuyên suốt bằng **cùng một version hoặc artifact ID**. Không nên cấu hình lại bằng tay ở UAT sau khi SIT đạt rồi vẫn gọi đó là cùng bản release; nếu có thay đổi, cần tạo version mới và đánh giá lại test bị ảnh hưởng.

## 4. Thiết kế promotion theo hướng “một lần đóng gói, nhiều lần triển khai”

Một nguyên tắc quan trọng là **build/package một lần, promote cùng artifact qua các môi trường** (*build once, promote many*), khi nền tảng ERP và công cụ hỗ trợ cho phép.

Điều này giúp giảm nguy cơ:

- DEV dùng cấu hình A, TEST được nhập lại thành A', UAT lại thành A''.
- Một trường bị bỏ sót khi thao tác thủ công ở môi trường kế tiếp.
- Không biết production đang chạy đúng phiên bản nào.
- Không thể tái lập kết quả kiểm thử từ package đã phát hành.

Nếu ERP không hỗ trợ package/transport tự động, có thể dùng export cấu hình, file mapping, script triển khai hoặc checklist có kiểm soát. Khi đó cần ghi **nguồn xuất, phiên bản, checksum hoặc cách xác minh tính toàn vẹn phù hợp, người nhập, kết quả và khác biệt sau import**.

### 4.1. Không sửa trực tiếp production như một con đường bình thường

Sửa trực tiếp trên PROD có thể cần thiết trong sự cố khẩn cấp, nhưng không phải cách triển khai chuẩn. Nếu phải làm:

1. Mở emergency change/ticket và ghi lý do, tác động, phạm vi.
2. Có người phê duyệt theo quy trình khẩn cấp; người thực hiện không tự duyệt thay.
3. Ghi giá trị trước/sau, người thao tác, thời điểm và bằng chứng.
4. Kiểm tra nhanh tác động và xác nhận kết quả.
5. Backport thay đổi về DEV/CONFIG và package chuẩn.
6. Promote lại qua các môi trường cần thiết, kiểm thử hồi quy và đóng emergency change.

Nếu không backport, môi trường sẽ drift và release kế tiếp có thể ghi đè thay đổi khẩn cấp hoặc làm mất kiểm soát.

## 5. Quản lý phiên bản và dấu vết cấu hình

Mỗi thay đổi cấu hình cần được quản lý như một đơn vị thay đổi có thể truy vết.

### 5.1. Thông tin phiên bản tối thiểu

| Trường | Nội dung |
| --- | --- |
| Change ID | Mã yêu cầu thay đổi hoặc ticket |
| Configuration ID | Mã đối tượng/nhóm cấu hình được thay đổi |
| Version | Phiên bản package hoặc revision |
| Environment source | Môi trường và tenant nơi tạo |
| Owner | Người sở hữu nghiệp vụ |
| Author | Người thực hiện cấu hình |
| Reviewer/Approver | Người rà soát và phê duyệt |
| Dependencies | Module, role, data object, interface hoặc package cần có trước |
| Before/After | Giá trị trước và sau hoặc diff có thể kiểm tra |
| Reason | Mục tiêu, vấn đề hoặc yêu cầu được đáp ứng |
| Tests | SIT/UAT và bằng chứng liên quan |
| Effective date | Ngày/giờ hiệu lực |
| Deployment result | Môi trường, thời gian, người triển khai và kết quả |
| Rollback/forward plan | Cách xử lý nếu phát sinh lỗi |

Không nên chỉ ghi “đã cập nhật workflow” trong ticket. Cần xác định workflow nào, version nào, thay đổi điều kiện gì, role nào bị ảnh hưởng và test case nào chứng minh hành vi mới.

### 5.2. Quy tắc đặt version

Có thể dùng quy ước đơn giản như:

```text
Release: ERP-2026.06.2
Package: P2P-WF-1.4.0
Change: CHG-ERP-0187
Environment: UAT
Artifact ID: cfg-8f31...
```

Các mã trên chỉ minh họa. Doanh nghiệp cần một quy ước thống nhất để nhận diện release, package và change; không nhất thiết phải dùng semantic versioning nếu nền tảng có cơ chế version khác.

Một thay đổi nhỏ nhưng ảnh hưởng hành vi nghiệp vụ vẫn cần version mới. Version không chỉ dành cho code; **workflow, mapping, rule và quyền** cũng phải có dấu vết.

### 5.3. So sánh trước/sau (configuration diff)

Trước khi promote, cần xác định:

- Đối tượng nào được thêm, sửa hoặc ngừng hiệu lực?
- Giá trị nào thay đổi?
- Có dependency hoặc tham số môi trường nào cần bổ sung?
- Có cấu hình ngoài phạm vi bị ghi đè không?
- Có thay đổi ảnh hưởng dữ liệu hiện hữu hoặc giao dịch đang mở không?

Nếu công cụ không xuất được diff, lập bảng so sánh có kiểm soát hoặc export snapshot trước/sau. Không dựa vào trí nhớ của người cấu hình để xác nhận thay đổi.

## 6. Dependency và thứ tự triển khai

Cấu hình ERP thường phụ thuộc lẫn nhau. Ví dụ workflow phê duyệt PO phụ thuộc role người duyệt, cấu trúc tổ chức, hạn mức và trạng thái nhà cung cấp. Nếu promote workflow trước role hoặc dữ liệu tham chiếu, hệ thống có thể lỗi hoặc không định tuyến được.

### 6.1. Ví dụ dependency

| Cấu hình/đối tượng | Phụ thuộc | Thứ tự gợi ý |
| --- | --- | ---: |
| Pháp nhân và đơn vị | Cấu trúc tổ chức, chart of accounts | 1 |
| Kho và vị trí | Pháp nhân, đơn vị tính, cấu trúc kho | 2 |
| Tài khoản hạch toán | Chart of accounts, kỳ và chính sách kế toán | 3 |
| Role và phạm vi quyền | Người dùng/nhóm, pháp nhân, kho, chức năng | 4 |
| Quy tắc mua hàng | Nhà cung cấp, hàng hóa, đơn vị tính, hạn mức | 5 |
| Workflow phê duyệt | Role, cơ cấu phê duyệt, quy tắc hạn mức | 6 |
| Mapping tích hợp | Canonical ID, mã nội bộ, endpoint và schema | 7 |
| Job và cảnh báo | Queue, endpoint, role service account, lịch chạy | 8 |

Thứ tự chính xác tùy kiến trúc. Bảng giúp phát hiện phụ thuộc, không phải danh sách cố định cho mọi sản phẩm.

### 6.2. Dependency graph

```mermaid
flowchart TD
    A["Organization / Legal Entity"] --> B["Chart of Accounts & Fiscal Calendar"]
    A --> C["Warehouse / Location"]
    D["Users / Identity Groups"] --> E["Roles & Permissions"]
    A --> E
    B --> F["Posting Rules"]
    C --> G["Inventory Rules"]
    E --> H["Approval Workflow"]
    F --> I["P2P Configuration"]
    G --> I
    H --> I
    J["Canonical IDs / Master Data Mapping"] --> K["Integration Contracts"]
    I --> L["SIT / UAT"]
    K --> L
```

Package cần khai báo dependency và precondition. Khi thiếu dependency, pipeline hoặc release lead phải dừng trước khi import thay vì tiếp tục rồi xử lý hàng loạt lỗi sau đó.

## 7. Phân biệt cấu hình dùng chung và tham số riêng môi trường

Một lỗi phổ biến là đóng cứng giá trị môi trường vào cấu hình nghiệp vụ. Ví dụ, workflow gọi endpoint TEST; khi chuyển sang PROD, package mang theo URL cũ. Hoặc service account production bị lưu trong file export và vô tình được import vào UAT.

### 7.1. Ma trận phân loại

| Giá trị | Có thể giống giữa các môi trường? | Cách quản lý |
| --- | --- | --- |
| Quy tắc duyệt PO | Thường có cùng logic đã phê duyệt | Package versioned |
| Dung sai đối chiếu hóa đơn | Cùng logic nghiệp vụ nếu phạm vi giống | Package và kiểm thử |
| Chart of accounts | Có thể khác theo pháp nhân hoặc tenant | Mapping theo pháp nhân, không giả định đồng nhất |
| URL API | Không | External parameter theo môi trường |
| Queue/topic name | Thường khác | Parameter theo môi trường |
| Email nhận cảnh báo | Thường khác | Environment-specific config |
| Secret/API key | Luôn quản lý riêng theo môi trường | Vault/secret manager |
| ID nội bộ của role/user | Có thể khác | Resolve bằng logical key hoặc mapping |
| Mã pháp nhân/kho | Có thể khác theo môi trường test/production | Mapping có kiểm soát và xác minh |
| Ngày hiệu lực | Phải theo release và lịch nghiệp vụ | Manifest/runbook, phê duyệt |

### 7.2. Externalize tham số

Package nên tham chiếu tên tham số logic, ví dụ:

```text
ERP_API_BASE_URL
WMS_EVENT_QUEUE
SUPPLIER_PORTAL_CALLBACK
ALERT_RECIPIENT_GROUP
SERVICE_ACCOUNT_SECRET_REF
```

Giá trị thật được gán trong secure configuration của từng môi trường. Không ghi secret trực tiếp vào Markdown, ticket, file cấu hình có quyền đọc rộng hoặc log triển khai. Không dùng một credential cho DEV, UAT và PROD nếu chính sách yêu cầu tách biệt.

### 7.3. Kiểm tra tham số trước promote

- Tất cả tham số bắt buộc đã có giá trị ở môi trường đích.
- URL/tenant/queue trỏ đúng hệ thống đích.
- Chứng thư và secret reference còn hiệu lực, không in secret ra log.
- Email, webhook và lịch job không gửi thông báo thử tới người dùng thật.
- Service account có quyền tối thiểu và không dùng tài khoản cá nhân.
- Có smoke test kết nối và xác nhận đúng môi trường.

## 8. Quy trình promotion từng bước

### Bước 1 — Mở change request

Yêu cầu phải nêu vấn đề, mục tiêu, phạm vi, pháp nhân/đơn vị ảnh hưởng, mức độ ưu tiên, rủi ro và thời điểm mong muốn. Liên kết với yêu cầu nghiệp vụ hoặc lỗi đã được xác nhận.

### Bước 2 — Phân tích tác động và dependency

Xác định module, workflow, role, dữ liệu, tích hợp, báo cáo, pháp nhân và giao dịch đang mở có thể bị ảnh hưởng. Kiểm tra dependency và thứ tự triển khai.

### Bước 3 — Thiết kế và tạo cấu hình ở DEV/CONFIG

Người được phân quyền thực hiện thay đổi. Ghi before/after, lý do, version, môi trường và các tham số cần cấu hình riêng. Không dùng dữ liệu thật hoặc secret trong bản cấu hình chia sẻ.

### Bước 4 — Peer review và kiểm tra an toàn

Một người đủ năng lực khác rà soát logic, quyền, dependency, naming, tham số, tác động và khả năng rollback. Với thay đổi nhạy cảm như quyền phê duyệt, tài khoản hạch toán hoặc thông tin thanh toán, cần người sở hữu nghiệp vụ/kiểm soát xác nhận.

### Bước 5 — Đóng package và release manifest

Export hoặc build artifact theo cơ chế sản phẩm. Tạo manifest ghi các đối tượng, version, dependency, tham số môi trường, thứ tự import, test liên quan và người phê duyệt. Khóa artifact để không bị chỉnh sau khi test.

### Bước 6 — Promote vào TEST/SIT

Import package, kiểm tra kết quả, chạy smoke test và SIT. Ghi lỗi, log và bằng chứng. Nếu phải sửa, tạo revision mới; không âm thầm thay package đang được kiểm thử.

### Bước 7 — Promote vào UAT và xác nhận nghiệp vụ

Dùng cùng artifact đã qua SIT. Key user chạy test case, xác nhận hành vi, quyền, báo cáo và ngoại lệ. Mọi thay đổi sau UAT phải đánh giá lại phạm vi test và yêu cầu ký duyệt lại nếu ảnh hưởng nghiệp vụ.

### Bước 8 — Diễn tập PRE-PROD

Kiểm tra gần production: thời gian triển khai, tham số, backup/restore, dữ liệu cần giữ, khóa kỳ, quyền, tích hợp và runbook. Dùng dữ liệu đã được ẩn danh hoặc dữ liệu thử phù hợp.

### Bước 9 — Phê duyệt release và triển khai PROD

Release manager xác nhận điều kiện go/no-go. Thực hiện theo runbook, có người theo dõi, checkpoint và bằng chứng. Không cho phép bỏ qua bước phê duyệt chỉ vì package đã qua UAT.

### Bước 10 — Smoke test, theo dõi và bàn giao

Chạy kiểm tra sau triển khai, đối soát các giao dịch trọng yếu, theo dõi lỗi và xác nhận với process owner. Cập nhật release register, CMDB/config catalog nếu có, tài liệu vận hành và trách nhiệm support.

## 9. Phê duyệt, RACI và phân tách nhiệm vụ

Một người có thể tạo cấu hình nhưng không nên tự phê duyệt toàn bộ thay đổi có rủi ro cao và tự triển khai vào production. Cần tách trách nhiệm nghiệp vụ, kỹ thuật, kiểm thử và vận hành.

| Hoạt động | Requester/Process Owner | Functional Consultant | Architect/IT | QA/Key User | Release Manager/Operations |
| --- | --- | --- | --- | --- | --- |
| Đề xuất thay đổi | **A/R** hoặc R | C | C | I | I |
| Phân tích tác động | A/C | **R** | **R/C** | C | C |
| Tạo cấu hình | I/C | **R** | R với phần kỹ thuật | I | I |
| Peer review | C | C | **A/R** theo phạm vi kỹ thuật | C | I |
| SIT | C | R | R | **A/R** theo kế hoạch test | I |
| UAT sign-off | **A** | C | C | **R** | I |
| Phê duyệt release | C | C | C | C | **A/R** theo ủy quyền |
| Triển khai PROD | I | C | R nếu được giao | I | **A/R** |
| Theo dõi và handover | A theo nghiệp vụ | C | R | C | **A/R** |

RACI là mẫu; doanh nghiệp phải xác định một **Accountable** phù hợp cho từng quyết định theo cơ cấu thực tế. Nếu release manager đồng thời là người tạo cấu hình, cần cơ chế kiểm tra độc lập bù đắp và được phê duyệt.

### 9.1. Kiểm soát quyền production

- Chỉ nhóm được chỉ định mới có quyền import package vào PROD.
- Quyền admin không mặc nhiên bao gồm quyền phê duyệt nghiệp vụ.
- Tài khoản triển khai nên là tài khoản dịch vụ/role có kiểm soát, không chia sẻ credential cá nhân.
- Quyền khẩn cấp có thời hạn, lý do và log.
- Sau triển khai, rà soát quyền tạm thời và thu hồi khi hết nhu cầu.
- Mọi thay đổi production phải có change ID và dấu vết trước/sau.

## 10. Release manifest và hồ sơ phát hành

Release manifest là danh sách có cấu trúc cho biết chính xác **bản nào sẽ được triển khai, gồm những gì và cần làm theo thứ tự nào**.

### 10.1. Nội dung tối thiểu

| Trường | Ví dụ |
| --- | --- |
| Release ID | ERP-R2026.06 |
| Change IDs | CHG-0187, CHG-0191 |
| Package IDs | P2P-WF-1.4.0, AP-MATCH-2.1.0 |
| Source revision | Commit/export/snapshot reference |
| Target environments | TEST → UAT → PRE-PROD → PROD |
| Dependencies | Role AP-APPROVER, legal entity TM01, chart mapping |
| Parameters | ERP_API_BASE_URL, WMS_EVENT_QUEUE |
| Secrets | Secret reference, không lưu giá trị bí mật |
| Import order | Org → Role → Workflow → Integration |
| Pre-checks | Backup, freeze, permission, parameter validation |
| Tests | SIT-04, UAT-12, smoke test |
| Approvals | Process Owner, IT/Security, Release Manager |
| Deployment window | Ngày/giờ, timezone, blackout check |
| Rollback/forward | Trigger, owner, steps, data implications |
| Evidence | Log, screenshots đã xử lý dữ liệu nhạy cảm, reconciliation |

### 10.2. Mẫu manifest rút gọn

```yaml
release_id: ERP-R2026.06
description: "Cập nhật workflow phê duyệt PO"
source:
  environment: DEV-CONFIG
  revision: "cfg-rev-0142"
packages:
  - id: ORG-BASE
    version: "1.2.0"
  - id: ROLE-PROCUREMENT
    version: "1.1.0"
  - id: P2P-APPROVAL
    version: "2.3.0"
dependencies:
  - ORG-BASE
  - ROLE-PROCUREMENT
target:
  environments:
    - TEST
    - UAT
    - PRE-PROD
    - PROD
parameters:
  - ERP_API_BASE_URL
  - WMS_EVENT_QUEUE
secrets:
  - SERVICE_ACCOUNT_SECRET_REF
approvals:
  process_owner: pending
  it_security: pending
  release_manager: pending
tests:
  - SIT-P2P-04
  - UAT-P2P-12
```

Đây là **mẫu minh họa**, không phải schema bắt buộc của một sản phẩm ERP. Trong thực tế cần kiểm tra định dạng công cụ release, cách tham chiếu dependency, khả năng export/import và chính sách quản lý secret. Manifest không chứa mật khẩu hoặc token.

## 11. Kiểm thử cấu hình trước và sau promotion

Một cấu hình import thành công về mặt kỹ thuật chưa chứng minh quy trình nghiệp vụ đúng. Cần kiểm thử ở nhiều lớp.

### 11.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Static/config validation | Kiểm tra cấu trúc, giá trị bắt buộc và dependency | Workflow tham chiếu role tồn tại |
| Unit/functional test | Kiểm tra từng quy tắc | PO dưới hạn mức đi đúng cấp duyệt |
| Integration test (SIT) | Kiểm tra luồng giữa ERP và hệ thống khác | WMS gửi GR, ERP nhận đúng một lần |
| Regression test | Đảm bảo luồng cũ không bị ảnh hưởng | PO chuẩn và PO khẩn vẫn đúng |
| UAT | Người dùng xác nhận yêu cầu nghiệp vụ | Người duyệt đúng quyền, hóa đơn lệch bị giữ |
| Security/SoD test | Kiểm tra truy cập và xung đột nhiệm vụ | Người tạo PR không tự duyệt nếu chính sách cấm |
| Smoke test | Xác nhận chức năng trọng yếu sau deploy | Đăng nhập, mở workflow, truy cập báo cáo, giao diện kết nối |
| Operational test | Xác nhận giám sát, backup, job và hỗ trợ | Cảnh báo lỗi, retry, runbook hoạt động |

### 11.2. Ví dụ thay đổi workflow phê duyệt PO

Giả định thay đổi: PO có giá trị dưới **100 triệu VND** cần trưởng bộ phận duyệt; từ **100 triệu VND trở lên** cần thêm cấp giám đốc theo ma trận đã được doanh nghiệp phê duyệt. Số tiền chỉ là dữ liệu ví dụ.

| Test ID | Dữ liệu/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| WF-01 | PO 50 triệu, người tạo hợp lệ | Chuyển đúng trưởng bộ phận |
| WF-02 | PO 100 triệu | Bắt buộc qua cả cấp theo quy tắc ngưỡng |
| WF-03 | PO 150 triệu | Đủ các cấp duyệt, không bỏ qua cấp giữa |
| WF-04 | Người tạo không có quyền duyệt | Không tự phê duyệt giao dịch của mình |
| WF-05 | Người duyệt vắng mặt, có ủy quyền hợp lệ | Chuyển tới người được ủy quyền trong thời gian hiệu lực |
| WF-06 | Người được ủy quyền đã hết hạn | Không cho duyệt bằng quyền cũ |
| WF-07 | Workflow import thiếu role tham chiếu | Promotion bị dừng hoặc validation báo lỗi rõ |
| WF-08 | Đã duyệt PO, sau đó workflow đổi version | Giao dịch đang mở được xử lý theo quy tắc chuyển đổi đã duyệt |

Không chỉ kiểm tra happy path. Cần kiểm tra biên ngưỡng, thiếu role, thay đổi cơ cấu, người duyệt vắng mặt, giao dịch đang mở và quyền của tài khoản dịch vụ.

### 11.3. Bằng chứng kiểm thử

Mỗi kết quả cần có:

- Test ID và version package.
- Môi trường, tenant và ngày/giờ.
- Dữ liệu đầu vào đã ẩn danh.
- Người thực hiện và vai trò.
- Kết quả mong đợi/thực tế.
- Log, chứng từ, trạng thái trước/sau và ảnh chụp nếu cần.
- Defect/change ID nếu không đạt.
- Người xác nhận và quyết định pass/fail.

Nếu package thay đổi sau khi UAT đạt, không được dùng lại chữ ký cũ cho phiên bản mới mà chưa đánh giá phạm vi kiểm thử hồi quy.

## 12. Kiểm soát dữ liệu trong môi trường test và UAT

Môi trường UAT thường cần dữ liệu đủ gần thực tế để người dùng kiểm tra, nhưng không nên sao chép dữ liệu nhạy cảm nguyên trạng nếu không có quyền và biện pháp bảo vệ.

Các nguyên tắc:

- Dùng dữ liệu giả lập hoặc dữ liệu đã ẩn danh khi có thể.
- Nếu refresh từ production, có phê duyệt, phạm vi tối thiểu, masking và kiểm soát quyền.
- Không gửi email, SMS, hóa đơn điện tử, lệnh ngân hàng hoặc thông báo tới khách hàng/nhà cung cấp thật.
- Chuyển endpoint tích hợp sang sandbox/test double.
- Tắt hoặc mô phỏng job có tác động thật.
- Kiểm tra tài khoản người dùng, service account và quyền admin sau mỗi lần refresh.
- Xác định dữ liệu test có thể bị xóa/reset và dữ liệu nào cần lưu để tái lập kết quả.

Một bản refresh môi trường có thể ghi đè cấu hình đã test hoặc dữ liệu bằng chứng. Vì vậy cần **quy trình refresh riêng**, backup/restore và kiểm tra lại version sau refresh.

## 13. Configuration drift và cách phát hiện

*Configuration drift* là tình trạng cấu hình thực tế của một môi trường lệch khỏi baseline/version đã được phê duyệt. Drift có thể phát sinh do sửa tay, emergency change, import thiếu, refresh môi trường hoặc package khác phiên bản.

### 13.1. Dấu hiệu drift

- Workflow ở UAT có thêm cấp duyệt không có trong manifest.
- Role production có quyền rộng hơn ma trận đã ký.
- Endpoint hoặc queue của PROD bị trỏ nhầm sang TEST.
- Tài khoản định khoản khác giữa UAT và PROD mà không có quyết định.
- Một job được bật ở DEV nhưng chưa được duyệt ở PROD.
- Bản sửa khẩn cấp ở PROD không có change record hoặc chưa backport.
- Hai pháp nhân có cùng cấu hình nhưng khác giá trị tham số không được giải trình.

### 13.2. Cơ chế phát hiện

1. Lưu baseline cấu hình đã duyệt theo release.
2. Export/snapshot định kỳ các đối tượng quan trọng.
3. So sánh diff với baseline hoặc package version.
4. Ghi nhận ngoại lệ, owner, lý do và mức rủi ro.
5. Khắc phục bằng promotion có kiểm soát hoặc phê duyệt giữ khác biệt có lý do.
6. Kiểm tra lại sau mỗi release, refresh và emergency change.

Không phải mọi khác biệt giữa môi trường đều là drift sai. URL, tenant, secret reference, email cảnh báo và một số tham số hiệu năng phải khác nhau. Cần so sánh **giá trị logic chung** và **tham số được phép khác**, không yêu cầu các môi trường giống hệt nhau.

### 13.3. Ma trận kiểm tra drift

| Hạng mục | Giống nhau giữa môi trường? | Cách xác minh |
| --- | --- | --- |
| Quy tắc nghiệp vụ đã phê duyệt | Thường phải giống trong cùng release | Config diff và test |
| Role logic và SoD | Ý nghĩa phải tương đương; ID nội bộ có thể khác | Permission matrix và role mapping |
| Chart of accounts | Theo phạm vi pháp nhân; không nhất thiết giống tenant | Mapping và sign-off Finance |
| Endpoint và queue | Không | Environment parameter validation |
| Secret | Không | Vault reference và kiểm tra quyền |
| Lịch job | Có thể khác theo thời điểm và mục đích | Schedule register |
| Dữ liệu test | Có thể khác; phải kiểm soát phiên bản và tính phù hợp | Data manifest, masking |
| Package version | Phải truy vết được; UAT và PROD dùng đúng bản đã duyệt | Release register |

## 14. Triển khai production và runbook

### 14.1. Nội dung runbook

Runbook cần đủ chi tiết để một đội vận hành có thể thực hiện theo trình tự mà không phải suy đoán:

1. Release ID, phạm vi, hệ thống/pháp nhân/đơn vị ảnh hưởng.
2. Cửa sổ triển khai, múi giờ, blackout và lịch thông báo.
3. Người chỉ huy, người thực hiện, người phê duyệt và kênh liên lạc.
4. Pre-check: backup, dung lượng, trạng thái job, endpoint, quyền và tham số.
5. Thứ tự package/dependency và lệnh hoặc thao tác import được hỗ trợ.
6. Checkpoint sau mỗi bước: kết quả import, log, cấu hình và smoke test.
7. Hành động khi lỗi: dừng, retry, rollback/forward fix và người quyết định.
8. Đối soát dữ liệu và giao dịch đầu tiên sau release.
9. Tiêu chí mở lại giao dịch, truyền thông cho người dùng và handover.
10. Bằng chứng hoàn tất và cập nhật release register.

### 14.2. Checklist trước khi triển khai

- Package ID và version khớp release manifest.
- Artifact được khóa, kiểm tra toàn vẹn và đúng môi trường đích.
- Tất cả dependency đã có đúng version.
- Tham số và secret reference đã được xác nhận.
- Backup/restore hoặc phương án phục hồi đã sẵn sàng.
- Không có thay đổi khác đang chạy xung đột trên cùng đối tượng.
- Process owner, IT/Security và release approver đã ký.
- Lịch trực, kênh escalation và cửa sổ triển khai được xác nhận.

### 14.3. Sau khi triển khai

- Xác nhận package/version trong môi trường đích.
- Chạy smoke test và một số giao dịch kiểm tra có kiểm soát.
- Kiểm tra quyền, workflow, interface, job và cảnh báo.
- Đối chiếu số liệu trọng yếu nếu thay đổi tác động kế toán/kho.
- Theo dõi lỗi và performance trong khoảng hypercare của release.
- Thu hồi quyền tạm thời, đóng change và bàn giao vận hành.

## 15. Rollback, roll-forward và tác động dữ liệu

Không phải mọi cấu hình đều có thể rollback bằng cách import package cũ. Nếu workflow mới đã xử lý giao dịch, role đã được dùng để phê duyệt, hoặc mapping mới đã tạo bút toán, quay lại version cũ có thể không khôi phục được trạng thái trước đó.

### 15.1. Phân biệt các cách phục hồi

| Cách | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| **Rollback package** | Khôi phục cấu hình version trước | Thay đổi có thể đảo ngược và không tạo tác động dữ liệu không thể đảo |
| **Roll-forward fix** | Phát hành package mới sửa lỗi | Cấu hình đã có giao dịch phụ thuộc hoặc rollback có rủi ro |
| **Disable/feature toggle** | Tắt tạm hành vi mới theo cơ chế đã thiết kế | Có toggle an toàn, không làm hỏng giao dịch đang xử lý |
| **Compensating transaction** | Tạo giao dịch điều chỉnh hợp lệ thay cho xóa lịch sử | Đã phát sinh nghiệp vụ/kế toán cần bù trừ |
| **Restore environment** | Khôi phục backup/snapshot | Phương án khôi phục toàn môi trường đã được kiểm tra; phải xử lý giao dịch phát sinh ngoài backup |

### 15.2. Đánh giá trước khi rollback

- Package có ghi đè dữ liệu hoặc thay đổi schema không?
- Workflow mới đã có PO/hóa đơn được duyệt hoặc ghi sổ chưa?
- Integration đã gửi message ra hệ thống ngoài chưa?
- Có giao dịch đang ở trạng thái giữa chừng không?
- Phiên bản cũ có tương thích với dữ liệu mới đã phát sinh không?
- Có cần dừng giao dịch hoặc khóa một chức năng tạm thời?
- Ai quyết định rollback và ai xác nhận dữ liệu sau phục hồi?

**Không xóa chứng từ đã ghi sổ chỉ để đưa hệ thống về trạng thái giống trước release.** Các điều chỉnh kế toán và nghiệp vụ phải theo quy trình được phê duyệt, giữ audit trail.

### 15.3. Mẫu tiêu chí kích hoạt rollback/forward fix

Ví dụ tiêu chí cần được dự án phê duyệt trước:

- Workflow cốt lõi không định tuyến được hoặc bỏ qua cấp phê duyệt bắt buộc.
- Giao diện tạo giao dịch trùng/mất dữ liệu và không thể khắc phục trong ngưỡng thời gian.
- Quyền truy cập vượt phạm vi hoặc có nguy cơ lộ dữ liệu.
- Bút toán/tồn kho bị ảnh hưởng sai và không có biện pháp bù trừ an toàn.
- Lỗi vượt ngưỡng ảnh hưởng hoạt động hoặc không thể hoàn tất smoke test.

Chỉ số cụ thể và thời gian cho phép phải phù hợp mức độ trọng yếu của quy trình, không lấy một ngưỡng chung cho mọi hệ thống.

## 16. Emergency change và hotfix

Sự cố production đôi khi cần thay đổi nhanh. Quy trình khẩn cấp phải rút ngắn thời gian phê duyệt nhưng vẫn giữ được trách nhiệm và dấu vết.

### 16.1. Luồng khẩn cấp

1. Ghi nhận sự cố, mức độ ảnh hưởng, giao dịch/pháp nhân liên quan.
2. Xác định thay đổi tối thiểu cần thiết và tác động có thể phát sinh.
3. Xin phê duyệt khẩn theo cơ chế đã ban hành; ghi người quyết định.
4. Thực hiện bởi người được chỉ định; lưu before/after và log.
5. Chạy smoke test/kiểm tra nghiệp vụ phù hợp trước khi mở lại chức năng.
6. Thông báo cho process owner và support.
7. Backport vào DEV/CONFIG, tạo package/version chuẩn và chạy hồi quy cần thiết.
8. Rà soát sau sự cố, đóng emergency change và cập nhật tài liệu.

### 16.2. Không dùng emergency change để né release governance

Nếu một thay đổi được lên kế hoạch nhưng không kịp lịch release, không nên gắn nhãn khẩn cấp chỉ để bỏ qua UAT hoặc phê duyệt. Emergency change dành cho tình huống có tác động cấp thiết đã được xác định, với tiêu chí và người có thẩm quyền rõ.

## 17. Vận hành lịch phát hành và quản lý xung đột

Nhiều nhóm có thể thay đổi cùng một ERP: Finance, Procurement, Warehouse, HR, IT và đối tác triển khai. Nếu không có lịch release, hai package có thể cùng sửa workflow, role hoặc bảng mapping và ghi đè lẫn nhau.

Nên duy trì:

- **Release calendar:** cửa sổ freeze, SIT/UAT, production deployment và blackout.
- **Release train:** nhóm thay đổi được phát hành theo nhịp thống nhất, nếu phù hợp.
- **Change freeze:** hạn chế thay đổi không thiết yếu trước các mốc chốt sổ, cao điểm hoặc cutover.
- **Conflict register:** đối tượng cấu hình bị nhiều change cùng tác động.
- **Release owner:** người điều phối thứ tự và giải quyết xung đột.
- **Environment reservation:** lịch sử dụng UAT/PRE-PROD để tránh một nhóm refresh khi nhóm khác đang kiểm thử.
- **Version compatibility:** kiểm tra package và schema/interface phụ thuộc lẫn nhau.

### 17.1. Khi hai change cùng sửa một đối tượng

Ví dụ Finance đổi tài khoản hạch toán của hóa đơn mua, còn Procurement thay workflow duyệt PO. Nếu hai change cùng dùng một package cấu hình chung, cần tách đối tượng hoặc phối hợp merge/rebase theo công cụ; không import lần lượt rồi mặc định kết quả cuối giữ cả hai thay đổi.

Release lead cần:

1. Xác định object/config ID bị trùng.
2. So sánh diff và mục tiêu từng change.
3. Thống nhất thứ tự hoặc hợp nhất thay đổi.
4. Chạy test tích hợp/hồi quy trên package tổng hợp.
5. Ghi quan hệ giữa change và release.
6. Chỉ promote artifact đã được kiểm tra.

## 18. Chỉ số đánh giá chất lượng quy trình phát hành

| Chỉ số | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| Release success rate | Release hoàn tất không cần rollback/major hotfix / tổng release | Độ ổn định phát hành |
| Change failure rate | Thay đổi gây sự cố cần khắc phục khẩn / tổng thay đổi production | Rủi ro thay đổi |
| Lead time for change | Từ khi change được duyệt đến khi production áp dụng | Tốc độ chuyển đổi |
| Deployment frequency | Số lần phát hành trong kỳ | Nhịp phát hành; không phải mục tiêu độc lập |
| Configuration drift count | Số sai khác ngoài baseline chưa được phê duyệt | Mức kiểm soát môi trường |
| Promotion rework rate | Package phải sửa do thiếu dependency/parameter/test | Chất lượng chuẩn bị |
| Emergency change ratio | Emergency change / tổng thay đổi production | Mức ổn định kế hoạch |
| Mean time to restore | Thời gian khôi phục dịch vụ sau release failure | Khả năng phục hồi |
| Evidence completeness | Release có đủ manifest, approvals, tests và deployment log / tổng release | Khả năng kiểm toán |

Không tối ưu riêng số lần phát hành hoặc thời gian triển khai nếu điều đó làm giảm kiểm soát. Với ERP, một thay đổi tác động tới sổ cái, công nợ, kho hoặc phân quyền có thể cần đánh giá sâu hơn thay đổi giao diện ít rủi ro.

## 19. Bài tập thực hành

### Đề bài

Một doanh nghiệp chuẩn bị phát hành thay đổi workflow mua hàng trên ERP:

- PO dưới **50 triệu VND** do trưởng bộ phận duyệt.
- PO từ **50 triệu đến dưới 200 triệu VND** cần trưởng bộ phận và giám đốc chức năng duyệt.
- PO từ **200 triệu VND trở lên** cần thêm cấp phê duyệt theo ma trận thẩm quyền.
- Cấu hình được tạo ở DEV/CONFIG và đã qua kiểm thử ban đầu.
- UAT yêu cầu kiểm tra người tạo PO không tự duyệt PO của mình.
- ERP tích hợp WMS qua API; endpoint và queue của TEST, UAT và PROD khác nhau.
- Release dự kiến diễn ra trước kỳ chốt sổ tháng; trong UAT có một thay đổi khẩn cấp về role được thực hiện trực tiếp để xử lý lỗi test, nhưng chưa được backport.

**Yêu cầu:**

1. Phân loại các thành phần: workflow, role, endpoint, queue, secret, dữ liệu nhà cung cấp và PO đang mở. Thành phần nào thuộc package, tham số môi trường, secret store hoặc migration?
2. Lập thứ tự dependency và các bước promotion từ DEV đến PROD.
3. Nêu nội dung release manifest và ai cần phê duyệt trước khi vào UAT/PROD.
4. Xây ít nhất **sáu test case** bao gồm ngưỡng 50/200 triệu, SoD, thiếu role, endpoint sai và giao dịch đang mở.
5. Xử lý thay đổi role trực tiếp ở UAT: cần làm gì để version UAT có thể tái lập và không lệch với DEV?
6. Đề xuất pre-check, go/no-go và kế hoạch rollback/roll-forward cho cửa sổ trước kỳ chốt sổ.
7. Nêu ba chỉ số để đánh giá chất lượng phát hành sau go-live.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Phân loại:** workflow và role logic thuộc cấu hình versioned; endpoint/queue là tham số riêng môi trường; secret nằm trong vault; dữ liệu nhà cung cấp thuộc master data; PO đang mở là dữ liệu giao dịch cần được bảo toàn, không đóng gói như cấu hình.

**2. Dependency:** tổ chức/pháp nhân và cấu trúc phê duyệt → role/permission → workflow → mapping/tích hợp → test. Tạo package, review, promote cùng artifact qua TEST/SIT, UAT, PRE-PROD rồi PROD; cấu hình tham số đích riêng.

**3. Manifest:** release/change ID, package version, dependency, target, tham số, secret reference, thứ tự import, test ID, phê duyệt, lịch, runbook và rollback. Process Owner xác nhận logic; IT/Security xác nhận quyền/tích hợp; QA/key user ký UAT; Release Manager phê duyệt cửa sổ production theo ủy quyền.

**4. Test:** PO 49,9 triệu; đúng 50 triệu; PO 199,9 triệu; đúng 200 triệu; người tạo tự duyệt bị chặn; thiếu role tham chiếu bị validation fail; endpoint UAT trỏ đúng UAT; PO đang mở giữ trạng thái và không bị ghi đè.

**5. Role hotfix:** ghi change/ticket, before/after, người thực hiện/duyệt, tác động và test; backport thay đổi về DEV/CONFIG, tạo package revision mới; promote lại và chạy hồi quy ở TEST/UAT. Không dùng UAT đã sửa tay làm nguồn không có version.

**6. Pre-check:** package/hash/version, dependency, endpoint/queue/secret, backup, lịch chốt sổ, người trực, quyền, UAT sign-off, giao dịch đang mở và diễn tập. No-go nếu workflow bỏ qua phê duyệt, tích hợp sai môi trường, thiếu người xác nhận hoặc phương án phục hồi chưa đạt. Nếu rollback có nguy cơ với giao dịch đã phát sinh, cân nhắc forward fix và giao dịch bù trừ có kiểm soát.

**7. Chỉ số:** release success rate, change failure rate, configuration drift, emergency change ratio, thời gian phục hồi hoặc mức đầy đủ bằng chứng.

</details>

## 20. Checklist phê duyệt quy trình promotion

- [ ] Đã phân loại rõ cấu hình nghiệp vụ, cấu hình kỹ thuật, code, dữ liệu chủ, giao dịch và secret.
- [ ] Các môi trường có mục đích, người sở hữu và quy tắc thay đổi rõ ràng.
- [ ] Mỗi change có ID, owner, before/after, lý do, tác động và version.
- [ ] Dependency và thứ tự import được xác định.
- [ ] Package được đóng gói và nhận diện nhất quán qua các môi trường.
- [ ] Tham số riêng môi trường được externalize; secret không nằm trong package/log.
- [ ] Peer review, phê duyệt nghiệp vụ, kiểm thử và release approval được phân tách phù hợp.
- [ ] SIT/UAT có test case, dữ liệu, kết quả và bằng chứng theo đúng version.
- [ ] Dữ liệu UAT được bảo vệ; endpoint/job không tác động nhầm hệ thống thật.
- [ ] Release manifest, runbook, lịch, blackout và người trực đã sẵn sàng.
- [ ] Backup/restore, rollback hoặc roll-forward được đánh giá theo tác động dữ liệu.
- [ ] Production chỉ nhận release được phê duyệt; thay đổi khẩn có quy trình riêng và backport.
- [ ] Configuration drift được kiểm tra và có owner xử lý.
- [ ] Smoke test, monitoring, reconciliation và handover sau release được xác định.
- [ ] Release register và tài liệu vận hành được cập nhật sau khi triển khai.

**Điểm cần ghi nhớ:** chuyển cấu hình ERP an toàn không chỉ là export ở DEV rồi import vào PROD. Mỗi thay đổi phải có **chủ sở hữu, phiên bản, dependency, tham số đúng môi trường, bằng chứng kiểm thử, phê duyệt và phương án phục hồi**. Khi cùng một artifact được quản lý xuyên các môi trường và mọi khác biệt được giải thích, dự án có thể phát hành nhất quán, giảm drift, bảo vệ giao dịch và duy trì khả năng kiểm toán sau go-live.

