# Quản lý mã nguồn, review và kiểm thử tự động khi phù hợp

## 1. Vì sao dự án ERP cần quản lý thay đổi bằng mã nguồn?

Triển khai ERP không chỉ có cấu hình màn hình. Một dự án có thể chứa extension, tích hợp API, mapping dữ liệu, báo cáo, workflow, script chuyển đổi, package cấu hình, tài liệu kỹ thuật và bộ kiểm thử. Khi nhiều nhóm cùng thay đổi, thiếu quản lý phiên bản và review, tổ chức khó biết **ai đã thay đổi gì, thay đổi vì yêu cầu nào, đã kiểm thử ở đâu và bản nào đang chạy ở production**.

Quản lý mã nguồn (source control/version control) tạo lịch sử thay đổi có thể truy vết. Code review giúp người khác kiểm tra tính đúng, an toàn và khả năng bảo trì trước khi hợp nhất thay đổi. Kiểm thử tự động phát hiện lỗi lặp lại nhanh và hỗ trợ nâng cấp, phát hành có kiểm soát. Ba hoạt động này phải gắn với quy trình triển khai ERP: fit–gap, thiết kế extension, tích hợp, migration, SIT/UAT, cutover và hỗ trợ vận hành.

Bài học thuộc module **ERP_IMPLEMENTATION**, tập trung vào cách tổ chức mã nguồn và kiểm thử cho phần mở rộng/tùy chỉnh ERP. Sau bài học, người học có thể:

1. Phân loại artifact ERP và xác định phần nào cần version control.
2. Chọn cấu trúc repository, chiến lược nhánh, commit và pull request phù hợp.
3. Thiết kế review có trách nhiệm, tiêu chí rõ và bằng chứng phê duyệt.
4. Chọn loại kiểm thử tự động phù hợp cho extension, API, mapping và quy tắc nghiệp vụ.
5. Thiết lập pipeline CI/CD với quality gate, kiểm thử và quản lý artifact.
6. Quản lý dependency, secret, dữ liệu thử, release, rollback và tương thích phiên bản ERP.
7. Đo hiệu quả và cải tiến quy trình sau go-live.

**Đầu ra cần có** là repository có cấu trúc và quyền rõ, quy tắc nhánh/commit, mẫu pull request, checklist review, test strategy, pipeline quality gate, release manifest và bằng chứng liên kết từ yêu cầu đến phiên bản production.

> Tên sản phẩm, nhánh, số phiên bản, ngưỡng coverage và ví dụ trong bài là giả định học tập. Khả năng export/version control và cách đóng gói extension khác nhau theo ERP; cần xác minh tài liệu sản phẩm và chính sách hỗ trợ của nhà cung cấp trước khi áp dụng.

## 2. Phân loại artifact trước khi đưa vào repository

Không phải mọi thứ trong dự án ERP đều là source code, và không phải mọi cấu hình đều có thể đưa thẳng vào Git. Trước tiên cần lập danh mục artifact, chủ sở hữu, nguồn chuẩn, định dạng và cách promote giữa môi trường.

| Loại artifact | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Mã nguồn extension | Plugin, custom service, event handler, UI extension | Version control, branch, review, build và test |
| Tích hợp | API adapter, message consumer, transformation code | Version control cùng interface contract và test |
| Cấu hình có thể export | Workflow, role, parameter, report definition | Package/config export có version; diff/review nếu định dạng hỗ trợ |
| Database/schema change | Bảng extension, index, migration script | Migration script có version, thứ tự và rollback/forward plan |
| Script vận hành | Import/export, reconciliation, deployment helper | Version control, review, kiểm soát quyền chạy |
| Test automation | Unit, contract, integration, regression test | Cùng repo hoặc test repo có version liên kết |
| Tài liệu kỹ thuật | API spec, mapping, architecture decision, runbook | Lưu cùng release hoặc kho tài liệu có version và owner |
| Dữ liệu thử | Fixture, synthetic data, masked sample | Lưu dữ liệu giả/đã mask; không commit dữ liệu production nhạy cảm |
| Secret/credential | Password, API token, private key, certificate secret | Không commit; dùng secret manager/vault và quyền runtime |
| Binary/vendor package | SDK, connector, installer, ERP library | Dependency/artifact repository có version, checksum và license |

### 2.1. Xác định nguồn chuẩn (source of truth)

Với mỗi artifact, ghi rõ:

- Hệ thống nào là nguồn chuẩn: Git, ERP configuration repository, vendor portal hay document management.
- Ai được tạo, review, phê duyệt và phát hành.
- Cách nhận diện phiên bản và môi trường đang áp dụng.
- Có thể export, diff, merge và rollback không.
- Artifact có phụ thuộc vào tenant, pháp nhân, môi trường hoặc dữ liệu cụ thể không.

Nếu một workflow được sửa trực tiếp trong production nhưng không export lại về kho version control, repository không còn phản ánh trạng thái thật. Cần quy định thay đổi production phải có change record và đồng bộ artifact trở lại nguồn chuẩn.

### 2.2. Cấu hình không thể quản lý như code trong mọi trường hợp

Một số ERP lưu cấu hình trong metadata/tenant và chỉ hỗ trợ package export/import; một số có thể serialize thành file. Không nên giả định mọi tham số đều có thể merge bằng Git. Với cấu hình không thể diff tự động, cần:

1. Lưu export/package nếu sản phẩm hỗ trợ.
2. Ghi thay đổi theo change request và ảnh chụp/manifest cấu hình.
3. Dùng môi trường DEV/TEST để tạo và kiểm tra.
4. Review bằng checklist và so sánh giá trị trước/sau.
5. Gắn version package với release và ghi rõ thao tác import production.

### 2.3. Không đưa dữ liệu thật và bí mật vào lịch sử Git

Repository có thể được clone, cache hoặc sao lưu ở nhiều nơi. Xóa secret trong commit mới không làm secret cũ biến mất khỏi lịch sử. Không commit:

- Password, API token, private key, certificate private material.
- Dữ liệu khách hàng/nhân viên, tài khoản ngân hàng, hồ sơ thuế thật.
- Database dump production, log chứa thông tin cá nhân hoặc payload nhạy cảm.
- File cấu hình chứa credential thật hoặc endpoint quản trị không dành cho công khai.

Dùng secret manager, biến môi trường được bảo vệ và dữ liệu giả/đã mask. Nếu secret đã bị commit, phải coi là lộ, thu hồi/rotate và đánh giá ảnh hưởng; không chỉ xóa dòng trong commit sau.

## 3. Version control và Git trong dự án ERP

### 3.1. Repository là lịch sử có thể kiểm tra

Git lưu các snapshot và quan hệ giữa commit. Một commit tốt nên thể hiện một thay đổi có mục đích, đủ nhỏ để review và liên kết được với requirement, defect hoặc change request.

Các khái niệm cơ bản:

- **Repository:** kho chứa mã nguồn, tài liệu kỹ thuật, test và lịch sử.
- **Commit:** một tập thay đổi được ghi nhận, có tác giả, thời điểm và message.
- **Branch:** dòng phát triển độc lập.
- **Merge:** tích hợp thay đổi từ nhánh này vào nhánh khác.
- **Tag:** dấu mốc tên phiên bản/release.
- **Pull request/merge request:** yêu cầu hợp nhất kèm mô tả, review và kiểm tra.
- **Conflict:** hai thay đổi cùng ảnh hưởng vùng không thể tự hợp nhất; cần người hiểu nghiệp vụ giải quyết.

Git không thay thế change management, phê duyệt nghiệp vụ hay kiểm thử. Nó cung cấp lịch sử kỹ thuật để các kiểm soát đó có thể truy vết.

### 3.2. Cấu trúc repository

Một dự án có thể dùng monorepo (nhiều thành phần trong một repo) hoặc nhiều repository theo bounded context/đội sở hữu.

**Monorepo** có lợi khi extension, integration và test thay đổi cùng nhau, cần một lịch sử và pipeline thống nhất. Cần kiểm soát quyền theo thư mục, thời gian build và ownership.

**Multi-repo** phù hợp khi thành phần có vòng đời, quyền, nhóm phát triển hoặc lịch phát hành độc lập. Cần quản lý dependency, version contract và release compatibility giữa các repo.

Không có lựa chọn duy nhất. Quyết định theo khả năng quản trị, ranh giới triển khai, quyền truy cập, tốc độ build và mức độ phụ thuộc.

### 3.3. Ví dụ cấu trúc repo

~~~text
erp-customizations/
  README.md
  docs/
    architecture/
    api-contracts/
    decisions/
    runbooks/
  src/
    extensions/
    integrations/
    reporting/
  config/
    exportable-packages/
    manifests/
  database/
    migrations/
  tests/
    unit/
    contract/
    integration/
    regression/
  scripts/
    build/
    deploy/
    reconciliation/
  ci/
    pipelines/
  CODEOWNERS
  CONTRIBUTING.md
~~~

Tên thư mục chỉ là ví dụ. Cần theo convention của công cụ ERP, ngôn ngữ lập trình và nền tảng CI của tổ chức. Không lưu artifact do nhà cung cấp quản lý nếu license hoặc chính sách không cho phép phân phối trong repo.

### 3.4. Tổ chức dependency và phiên bản

Mỗi extension cần ghi:

- ERP product/edition và version được hỗ trợ.
- SDK/API version và runtime target.
- Dependency bên ngoài cùng version đã khóa.
- Database/schema version nếu có.
- Connector/interface contract version.
- Build tool và runtime version.
- License, nguồn tải và checksum khi cần.

Tránh phụ thuộc không khóa version như latest trong build production. Nếu dependency cập nhật ngoài dự kiến, build có thể khác nhau dù source code không đổi.

## 4. Chiến lược nhánh và quy tắc commit

### 4.1. Chọn chiến lược nhánh theo nhịp phát hành

| Chiến lược | Cách hoạt động | Phù hợp khi | Rủi ro cần quản lý |
|---|---|---|---|
| **Trunk-based** | Nhánh ngắn, hợp nhất thường xuyên vào main; dùng feature flag khi cần | Phát hành thường xuyên, CI mạnh, đội nhỏ/đa chức năng | Nhánh dài hoặc feature flag không dọn sẽ tạo nợ kỹ thuật |
| **GitHub Flow/simple feature branch** | Tạo nhánh từ main, PR, review, merge rồi deploy theo pipeline | Phần mở rộng có nhịp release vừa phải | Cần quản lý release candidate và môi trường |
| **GitFlow** | Có main/develop, feature, release và hotfix branch | Nhiều giai đoạn kiểm thử, phát hành theo lịch, cần nhánh release riêng | Nhiều nhánh dài, merge phức tạp và dễ lệch code |
| **Release branch** | Tạo nhánh ổn định cho từng phiên bản hỗ trợ | Nhiều phiên bản ERP/extension đang vận hành song song | Phải backport fix và tránh sửa nhầm phiên bản |

Chọn mô hình mà đội có thể tuân thủ. ERP thường có cửa sổ release, kiểm thử UAT và cutover dài hơn ứng dụng web thông thường; cần cân bằng nhánh phát triển ngắn với khả năng khóa release candidate.

### 4.2. Quy tắc đặt tên nhánh

~~~text
feature/REQ-ERP-142-idempotent-order
bugfix/DEF-ERP-087-rounding-error
hotfix/INC-ERP-031-payment-validation
release/erp-ext-2.4.0
chore/upgrade-sdk-2027
~~~

Tên nhánh nên chứa loại thay đổi và ID yêu cầu/defect. Không đặt tên chung chung như test, new, fix-final2.

### 4.3. Commit nhỏ, có mục đích

Một commit nên:

- Thực hiện một thay đổi logic hoặc tài liệu có thể review.
- Có message mô tả hành động và mục đích.
- Liên kết requirement/defect/change ID.
- Không chứa file build tạm, secret hoặc dữ liệu thật.
- Không trộn refactor lớn với thay đổi nghiệp vụ không liên quan.

Ví dụ message:

~~~text
feat(order-sync): prevent duplicate inbound order events
fix(tax): preserve currency precision before rounding
test(payment): cover rejected bank-account changes
docs(release): document ERP extension 2.4.0 promotion
~~~

Nếu tổ chức dùng Conventional Commits hoặc quy tắc khác, cần cấu hình validator thống nhất. Message tốt giúp release note, tìm lỗi và audit dễ hơn.

### 4.4. Không dùng force-push hoặc sửa lịch sử tùy tiện trên nhánh dùng chung

Rebase hoặc amend có thể hữu ích trên nhánh cá nhân, nhưng không nên viết lại lịch sử đã chia sẻ nếu đội chưa thống nhất. Với nhánh release/main, giữ lịch sử có thể truy vết và dùng revert/forward fix theo quy trình. Quyền branch protection phải ngăn xóa hoặc force-push trái phép.

## 5. Pull request và review có chất lượng

### 5.1. Pull request là điểm kiểm soát trước khi hợp nhất

Pull request (PR) không chỉ là thông báo “đã code xong”. PR là hồ sơ cho biết:

- Vấn đề nghiệp vụ hoặc kỹ thuật cần giải quyết.
- Phạm vi thay đổi và phần không nằm trong phạm vi.
- Requirement, defect, change request hoặc ADR liên quan.
- Thiết kế đã chọn và tác động tới ERP core, dữ liệu, API, quyền hoặc báo cáo.
- Cách kiểm thử, kết quả chạy và giới hạn còn lại.
- Cách phát hành, rollback hoặc xử lý migration.

Một PR quá lớn khó review và dễ che lỗi. Nên chia theo thay đổi có ý nghĩa, nhưng không tách đến mức reviewer không hiểu được toàn bộ hành vi. Khi cần nhiều PR, dùng liên kết và thứ tự merge rõ ràng.

### 5.2. Mẫu nội dung PR

~~~markdown
## Mục đích
Mô tả vấn đề và kết quả mong muốn.

## Liên kết
- Requirement:
- Defect/change request:
- Design/ADR:

## Thay đổi
- Extension/config/API/schema nào thay đổi?
- Có thay đổi hành vi, quyền, dữ liệu hoặc báo cáo không?

## Kiểm thử
- Unit/contract/integration/regression:
- Kết quả pipeline:
- Dữ liệu và môi trường:
- Phần chưa kiểm thử, lý do:

## Phát hành
- Dependency/configuration/migration:
- Thứ tự triển khai:
- Feature flag:
- Rollback/forward-fix:

## Rủi ro và phê duyệt
- Tác động tới pháp nhân/phân hệ:
- Security/SoD/data review:
- Người chịu trách nhiệm nghiệp vụ:
~~~

### 5.3. Review theo nhiều góc nhìn

Tùy mức độ thay đổi, reviewer có thể gồm:

- **Developer/technical peer:** logic, cấu trúc, xử lý lỗi, khả năng bảo trì.
- **Solution architect:** ranh giới extension, API được hỗ trợ, dependency và tác động kiến trúc.
- **ERP functional owner/key user:** quy tắc nghiệp vụ, ngoại lệ, dữ liệu và hành vi mong đợi.
- **Security reviewer:** quyền, secret, dữ liệu nhạy cảm, logging và lỗ hổng.
- **Data/DB owner:** schema, migration, index, hiệu năng và khả năng tương thích.
- **QA/test owner:** độ bao phủ, test data, tính ổn định và bằng chứng.
- **Release/operations owner:** triển khai, monitoring, backup, rollback và runbook.

Không phải PR nào cũng cần tất cả vai trò. Dùng risk-based review; thay đổi payment, quyền, posting, dữ liệu chủ hoặc schema có rủi ro cao cần reviewer chuyên trách.

### 5.4. Checklist review kỹ thuật

**Tính đúng và dễ hiểu**

- Logic có đúng requirement và xử lý đủ happy path/negative path?
- Tên hàm, biến, interface và cấu trúc có thể hiểu được?
- Có logic trùng lặp hoặc giải pháp phức tạp không cần thiết?
- Có xử lý null, boundary, timezone, precision, currency và trạng thái chưa xác định?
- Có lỗi bị nuốt, retry vô hạn hoặc exception không được ghi nhận?

**ERP và tích hợp**

- Có dùng extension point/API được nhà cung cấp hỗ trợ?
- Có sửa trực tiếp mã lõi hoặc schema nội bộ không được hỗ trợ?
- Có giữ transaction boundary và tính idempotent khi retry?
- Có xử lý timeout, duplicate, out-of-order, partial success và reconciliation?
- Có bảo đảm pháp nhân, ledger, warehouse và dữ liệu chủ đúng phạm vi?

**Bảo mật và dữ liệu**

- Có kiểm tra quyền phía server/API, không chỉ ẩn nút trên giao diện?
- Có lộ secret, PII, dữ liệu ngân hàng hoặc payload trong log?
- Có input validation, output encoding, chống injection và giới hạn dữ liệu?
- Tài khoản dịch vụ có quyền tối thiểu?
- Có audit trail cho thay đổi quan trọng?

**Vận hành**

- Có log, metric, trace/correlation ID và cảnh báo phù hợp?
- Có timeout, retry có giới hạn, backoff và dead-letter handling?
- Có migration/rollback hoặc forward-fix plan?
- Có tài liệu, cấu hình và dependency được cập nhật?
- Có test chứng minh hành vi và tránh hồi quy?

### 5.5. Quy tắc phê duyệt PR

Tổ chức nên xác định:

- Số reviewer tối thiểu theo mức rủi ro.
- Nhóm/code owner bắt buộc phải review.
- Điều kiện pipeline phải xanh.
- Cách xử lý comment chưa giải quyết.
- Ai được quyền override và trong trường hợp nào.
- Có cần functional owner ký trước release hay không.

Không dùng số lượng approval thay cho chất lượng. Hai reviewer không hiểu nghiệp vụ vẫn có thể bỏ sót lỗi; một thay đổi rủi ro cao cần đúng chuyên môn và bằng chứng.

## 6. Code ownership và quản trị quyền repository

### 6.1. Quyền tối thiểu

Phân biệt quyền đọc, tạo nhánh, tạo PR, approve, merge, quản lý pipeline và quản trị repository. Không cấp quyền admin cho toàn đội chỉ để tránh chờ hỗ trợ.

Các kiểm soát nên có:

- Branch protection cho main/release branch.
- Bắt buộc PR và review độc lập.
- Không cho force-push hoặc xóa nhánh quan trọng.
- Bắt buộc status check từ pipeline.
- CODEOWNERS hoặc quy tắc ownership cho thành phần trọng yếu.
- MFA/SSO và rà soát quyền định kỳ.
- Tài khoản service/bot riêng, token có scope và hạn sử dụng.

### 6.2. Code owner

Code owner là nhóm/cá nhân chịu trách nhiệm review một phần repository. Ví dụ:

| Đường dẫn | Owner |
|---|---|
| src/extensions/finance/ | Finance application team |
| src/integrations/warehouse/ | Integration team + WMS owner |
| database/migrations/ | Data platform owner |
| config/security/ | ERP security owner |
| tests/regression/ | QA lead + functional owner |

Ownership không có nghĩa người đó tự quyết mọi vấn đề nghiệp vụ. Với thay đổi ảnh hưởng kế toán, thuế, phân quyền hoặc quy trình, vẫn cần owner chức năng phê duyệt theo quy chế.

### 6.3. Xử lý xung đột review

Nếu reviewer và tác giả bất đồng:

1. Đối chiếu requirement, policy và thiết kế đã duyệt.
2. Làm rõ rủi ro hoặc giả định bằng ví dụ/test.
3. Mời owner có thẩm quyền quyết định nếu là vấn đề nghiệp vụ/kiến trúc.
4. Ghi quyết định và lý do trong PR/ADR.
5. Không merge khi comment chặn trọng yếu chưa được giải quyết.

## 7. CI – tích hợp liên tục và quality gate

### 7.1. Pipeline CI làm gì?

Continuous Integration (CI) tự động kiểm tra thay đổi khi commit hoặc PR được cập nhật. Một pipeline cơ bản có thể:

1. Lấy source và dependency theo version đã khóa.
2. Kiểm tra format/lint và quy tắc mã.
3. Biên dịch/package extension.
4. Chạy unit test.
5. Chạy static analysis và secret/dependency scan.
6. Kiểm tra schema/config manifest.
7. Chạy contract test hoặc integration test ở môi trường phù hợp.
8. Tạo artifact có version/checksum và lưu kết quả.

Pipeline nên phản hồi đủ nhanh để developer sửa lỗi sớm. Test chậm hoặc phụ thuộc môi trường có thể chạy ở stage sau; không vì vậy mà bỏ quality gate của thay đổi trọng yếu.

### 7.2. Sơ đồ CI/CD tham chiếu

~~~mermaid
flowchart TD
    A["Developer commit / push"] --> B["Pull request"]
    B --> C["Lint + format + static analysis"]
    C --> D["Build / package"]
    D --> E["Unit + component tests"]
    E --> F["Security / dependency / secret scan"]
    F --> G["Contract + integration tests"]
    G --> H{"Quality gates pass?"}
    H -->|No| X["Fail pipeline / fix"]
    H -->|Yes| I["Peer review + required approvals"]
    I --> J["Merge to protected branch"]
    J --> K["Immutable release artifact"]
    K --> L["Deploy DEV / TEST"]
    L --> M["SIT / UAT / release approval"]
    M --> N["Promote same artifact to PROD"]
    N --> O["Smoke test + monitoring"]
    O --> P["Release record / rollback readiness"]
~~~

CI xác minh chất lượng kỹ thuật tự động; review và UAT xác nhận các khía cạnh con người/nghiệp vụ. Không thể thay toàn bộ UAT bằng unit test.

### 7.3. Ví dụ pipeline logic

~~~yaml
stages:
  - validate
  - build
  - unit_test
  - security_scan
  - integration_test
  - publish_artifact

validate:
  script:
    - run-format-check
    - run-linter
    - validate-config-manifest

build:
  script:
    - restore-locked-dependencies
    - build-extension
    - package-extension

unit_test:
  script:
    - run-unit-tests
    - publish-test-results

security_scan:
  script:
    - scan-secrets
    - scan-dependencies
    - run-static-analysis

integration_test:
  script:
    - deploy-to-ephemeral-test
    - run-contract-tests
    - run-integration-tests

publish_artifact:
  script:
    - calculate-checksum
    - publish-versioned-package
~~~

Đây là pseudoconfiguration minh họa, không phải YAML chạy trực tiếp trên một nền tảng CI cụ thể. Tên lệnh cần được thay bằng tool của tổ chức và phải bảo vệ credential, environment và artifact.

### 7.4. Quality gate không chỉ là coverage

Quality gate có thể yêu cầu:

- Build thành công và không có lỗi compile.
- Unit/contract test trọng yếu đạt.
- Không có secret hoặc lỗ hổng nghiêm trọng chưa xử lý.
- Dependency có license/version được chấp thuận.
- Không vi phạm rule architecture hoặc API compatibility.
- PR đủ review và comment blocking đã giải quyết.
- Artifact có version, checksum và traceability.

Coverage là chỉ số hỗ trợ, không phải bằng chứng rằng logic đã được kiểm thử đúng. 95% line coverage vẫn có thể bỏ sót một nhánh tính thuế hoặc quyền truy cập quan trọng.

## 8. Các loại kiểm thử và chọn mức tự động hóa

### 8.1. Phân biệt các lớp test

| Loại test | Mục đích | Ví dụ ERP |
|---|---|---|
| **Static analysis/lint** | Phát hiện lỗi cú pháp, quy tắc mã, nguy cơ bảo mật | Null handling, hard-coded secret, API không được hỗ trợ |
| **Unit test** | Kiểm tra hàm/logic nhỏ cô lập | Tính ngưỡng, rounding, mapping trạng thái |
| **Component test** | Kiểm tra thành phần với dependency giả lập | Extension nhận event và ghi kết quả vào repository test |
| **Contract test** | Xác minh hợp đồng API/schema giữa nguồn và đích | JSON field, type, required field, error response |
| **Integration test** | Kiểm tra nhiều thành phần/hệ thống tương tác | ERP extension ↔ message broker ↔ WMS |
| **Regression test** | Bảo đảm chức năng cũ không bị hỏng | Đơn bán, posting, tồn kho sau khi nâng SDK |
| **End-to-end test** | Kiểm tra quy trình từ đầu đến cuối | Đơn → giữ tồn → giao → hóa đơn → GL |
| **Performance/load test** | Kiểm tra tải, độ trễ, throughput và queue | Giờ cao điểm, batch cuối ngày |
| **Security test** | Kiểm tra xác thực, quyền, input và lỗ hổng | User VN01 truy cập dữ liệu SG01 bị chặn |
| **UAT** | Người dùng xác nhận phù hợp nghiệp vụ | Key user thực hiện ngoại lệ và ký nghiệm thu |

### 8.2. Kim tự tháp kiểm thử

~~~text
                 /\
                /  \
               / E2E\       Ít hơn, chậm hơn, kiểm tra luồng trọng yếu
              /------\
             / Integr. \    Kết nối hệ thống, contract, database test
            /------------\
           /   Unit /     \  Nhiều hơn, nhanh, cô lập logic
          / Static checks  \
         /__________________\
~~~

Đây là hướng phân bổ phổ biến, không phải quy tắc cứng. ERP có những luồng chỉ kiểm chứng được bằng môi trường tích hợp thật; cần giữ một số E2E trọng yếu nhưng tránh biến mọi trường hợp thành E2E chậm và dễ lỗi.

### 8.3. Khi nào nên tự động hóa?

Ưu tiên tự động hóa khi:

- Quy tắc lặp lại nhiều lần, đầu vào/đầu ra xác định.
- Có rủi ro cao nếu hồi quy sai: posting, tax, pricing, inventory, permissions.
- Cần kiểm tra nhiều tổ hợp dữ liệu hoặc boundary.
- Test chạy thường xuyên theo mỗi PR/release.
- Có thể tạo dữ liệu thử và môi trường ổn định.
- Kết quả có thể xác định rõ pass/fail.

Cân nhắc kiểm thử thủ công hoặc exploratory khi:

- Giao diện/luồng còn thay đổi mạnh.
- Đánh giá trải nghiệm người dùng, khả năng hiểu và thao tác.
- Cần phán đoán nghiệp vụ hoặc kiểm tra tài liệu/chứng từ phức tạp.
- Chi phí bảo trì automation lớn hơn lợi ích do test chạy rất hiếm.

Không tự động hóa chỉ vì công cụ có thể click màn hình. Chọn điểm có rủi ro và lợi ích rõ; có thể kết hợp automation cho setup/validation và người dùng kiểm tra kết quả.

## 9. Thiết kế test có giá trị cho extension ERP

### 9.1. Bắt đầu từ requirement và rủi ro

Mỗi test cần trả lời:

1. Requirement hoặc control nào cần xác minh?
2. Hành vi đúng là gì, trong điều kiện nào?
3. Trường hợp biên/ngoại lệ nào có thể gây thiệt hại?
4. Kết quả có thể đo/đối chiếu bằng dữ liệu nào?
5. Test chạy ở tầng nào và cần môi trường/dependency nào?
6. Ai sở hữu test và ai xác nhận kết quả nghiệp vụ?

Không viết test chỉ để tăng coverage. Test phải có assertion về hành vi cần bảo vệ; nếu test chỉ gọi hàm mà không kiểm tra kết quả, nó không cung cấp bằng chứng.

### 9.2. Ví dụ extension nhận đơn từ kênh bán

Giả sử extension nhận event đơn hàng từ kênh online. Requirement:

**REQ-INT-022:** cùng một event ID của cùng nguồn và pháp nhân không được tạo tác động nghiệp vụ hai lần; nếu gửi lại sau timeout, phải truy được ERP order ID đã xử lý. Nếu dữ liệu SKU/UoM không hợp lệ, event phải vào trạng thái lỗi có thể theo dõi và không tạo giữ tồn sai.

Các test unit có thể kiểm tra:

- Tạo idempotency key từ source system + legal entity + external order ID + event version.
- Validate trường bắt buộc, mã pháp nhân, SKU, UoM và số lượng.
- Xử lý cùng key nhưng payload giống nhau.
- Phát hiện cùng key nhưng payload khác nhau và đưa vào conflict.
- Tính số lượng/đơn vị và không làm tròn sai.

### 9.3. Ma trận test minh họa

| Test ID | Dữ liệu/thao tác | Kết quả mong đợi | Tầng test |
|---|---|---|---|
| INT-UT-01 | Event mới với ID duy nhất và SKU hợp lệ | Tạo một yêu cầu xử lý | Unit |
| INT-UT-02 | Gửi lại cùng event ID, payload giống | Trả về kết quả đã có, không tạo mới | Unit/component |
| INT-UT-03 | Cùng event ID nhưng payload khác | Conflict/exception, không ghi đè âm thầm | Unit |
| INT-UT-04 | Thiếu legal entity hoặc external ID | Validation error có mã | Unit |
| INT-UT-05 | SKU/UoM không mapping | Không tạo giữ tồn; tạo lỗi có thể theo dõi | Unit/integration |
| INT-IT-06 | ERP commit thành công nhưng response timeout, nguồn retry | Chỉ một order/stock impact | Integration |
| INT-IT-07 | Message đến sai thứ tự hoặc trùng lặp | Quy tắc version/order được áp dụng | Integration |
| INT-IT-08 | Broker/database gián đoạn rồi phục hồi | Retry có giới hạn, không mất hoặc nhân đôi event | Integration |
| INT-E2E-09 | Đơn được giao một phần rồi hoàn tất | Trạng thái và lượng còn mở đúng | E2E/UAT |

### 9.4. Test theo boundary và negative path

Với mọi rule có ngưỡng hoặc tính toán, kiểm thử:

- Giá trị nhỏ hơn, đúng bằng và lớn hơn ngưỡng.
- Số âm, số 0, null, giá trị cực lớn và precision khác nhau.
- Tiền tệ không có hai chữ số thập phân.
- Múi giờ, ngày cuối tháng/năm và kỳ đã khóa.
- Dữ liệu lặp, thiếu, sai định dạng hoặc không theo thứ tự.
- Quyền hợp lệ và quyền bị từ chối.
- Timeout trước commit và timeout sau commit.

Đặc biệt phân biệt **timeout trước khi hệ thống ghi dữ liệu** với **timeout sau khi đã commit**. Hai trường hợp có thể cần cách retry khác nhau.

## 10. Test data và môi trường kiểm thử

### 10.1. Dữ liệu thử phải an toàn và tái lập được

Ưu tiên:

- Synthetic data tạo theo kịch bản.
- Dữ liệu đã mask hoặc tokenized nếu cần hình dạng dữ liệu thực.
- Fixture nhỏ, có ID xác định và có thể reset.
- Bộ dữ liệu biên cho tiền tệ, thuế, tồn, quyền và kỳ.

Không sao chép toàn bộ database production sang laptop hoặc CI. Nếu cần dữ liệu production-like, phải có phê duyệt, masking, giới hạn truy cập, retention và kiểm soát export.

### 10.2. Tính xác định và cô lập test

Test tự động nên có kết quả ổn định. Cần tránh:

- Phụ thuộc dữ liệu test do người khác thay đổi.
- Dùng timestamp hiện tại mà không cố định clock/test date.
- Gọi API ngoài thật gây thay đổi dữ liệu hoặc chi phí.
- Chia sẻ cùng account/record khiến test chạy song song xung đột.
- Không dọn dữ liệu sau test.
- Dùng thứ tự test ngầm định.

Dùng mock/stub cho unit test, test double cho dependency khó kiểm soát và môi trường integration cô lập cho các hợp đồng quan trọng. Không mock toàn bộ hệ thống trong integration test rồi gọi đó là tích hợp thật.

### 10.3. Test environment phải tương thích

Ghi rõ:

- ERP edition/version/build.
- Extension package và dependency version.
- Database/schema version.
- Interface/API contract version.
- Feature flags và configuration package.
- Role, legal entity và test data set.
- Múi giờ, locale, currency và fiscal calendar.

Một test PASS ở môi trường có config khác production có thể không chứng minh bản release thật an toàn.

### 10.4. Làm sạch và bảo vệ môi trường

Sau test, xóa/đóng giao dịch thử theo quy tắc, reset queue, thu hồi token tạm và giữ log cần thiết. Không dùng môi trường production làm nơi chạy test tự động phá hủy dữ liệu. Test performance hoặc migration phải có môi trường và phê duyệt riêng.

## 11. Kiểm thử hợp đồng và tương thích API

### 11.1. Vì sao contract test quan trọng?

ERP thường tích hợp WMS, POS, MES, ngân hàng, hóa đơn điện tử và hệ thống dữ liệu. Một thay đổi nhỏ như đổi tên trường, kiểu số, enum hoặc quy tắc null có thể làm hỏng hệ thống nhận. Contract test giúp xác minh hai bên hiểu cùng một schema và hành vi.

### 11.2. Các phần của interface contract

| Thành phần | Cần kiểm tra |
|---|---|
| Endpoint/topic/file | Tên, version, method, route và quyền |
| Schema | Field, type, required/optional, length, precision |
| Semantic | Ý nghĩa trường, timezone, currency, UoM, status |
| Error model | Mã lỗi, retryable/non-retryable, correlation ID |
| Idempotency | Key, duplicate handling và replay |
| Ordering/version | Sequence, event version, stale update |
| Security | AuthN/AuthZ, certificate, scope và data classification |
| Compatibility | Consumer cũ có đọc được payload mới không |

### 11.3. Quy tắc thay đổi tương thích

Thay đổi API có thể được phân loại:

- **Backward compatible:** thêm trường optional, không đổi ý nghĩa cũ, consumer cũ vẫn hoạt động nếu contract cho phép.
- **Potentially breaking:** đổi kiểu dữ liệu, enum, precision, required field hoặc semantics.
- **Breaking:** xóa/đổi tên trường, đổi endpoint, thay hành vi hoặc authentication.

Không mặc định thêm field luôn an toàn. Một consumer có thể từ chối field lạ; phải kiểm tra contract và consumer thực tế. Khi breaking change, cần version mới, giai đoạn chạy song song, kế hoạch migrate consumer và ngày ngừng version cũ.

### 11.4. Ví dụ contract regression

Một API trước đây trả quantity dưới dạng decimal với ba chữ số thập phân; bản mới đổi thành integer. Contract test phải phát hiện sự thay đổi trước khi deploy, vì hàng cân theo kg có thể mất phần lẻ. Kiểm thử thêm các giá trị 0,125 kg, 1,500 kg, null/empty và UoM chuyển đổi.

## 12. Migration script và thay đổi schema

### 12.1. Schema change là một phần của release

Extension có thể thêm bảng, cột, index hoặc constraint. Migration phải có version, thứ tự, điều kiện chạy và khả năng khôi phục. Không chỉnh database production thủ công mà không có script hoặc hồ sơ tương đương có thể truy vết.

### 12.2. Nguyên tắc migration an toàn

1. Script có version duy nhất và chạy có kiểm soát.
2. Có kiểm tra trạng thái hiện tại để tránh chạy lặp gây lỗi.
3. Có backup/restore hoặc forward-fix plan trước thay đổi phá hủy.
4. Tách thay đổi tương thích và thay đổi breaking nếu cần.
5. Xử lý dữ liệu lớn theo batch, có checkpoint và logging.
6. Kiểm tra khóa ngoại, index, dữ liệu null/trùng và thời gian lock.
7. Chạy thử trên bản sao dữ liệu có quy mô đại diện.
8. Đối soát số dòng và dữ liệu nghiệp vụ sau migration.

### 12.3. Mô hình expand-and-contract

Khi cần đổi schema mà ứng dụng cũ/mới có thể cùng hoạt động trong thời gian chuyển tiếp:

1. **Expand:** thêm cột/bảng mới theo cách tương thích; chưa xóa trường cũ.
2. **Dual-read/dual-write có kiểm soát:** ứng dụng chuyển dần sang schema mới, đối chiếu kết quả.
3. **Backfill:** chuyển dữ liệu lịch sử và kiểm tra số lượng/chất lượng.
4. **Switch:** ứng dụng mới dùng trường/bảng mới sau khi đủ điều kiện.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi xác nhận không còn consumer và có phê duyệt.

Không phải mọi ERP cho phép tự quản lý schema lõi; chỉ áp dụng cho schema/extension point được hỗ trợ. Với SaaS, có thể chỉ được phép migration qua package hoặc API do vendor cung cấp.

### 12.4. Rollback hay forward-fix?

Rollback schema có thể mất dữ liệu hoặc không tương thích với code đã ghi dữ liệu mới. Cần quyết định trước:

- Có thể rollback an toàn không?
- Nếu đã có giao dịch production, cần chuyển đổi ngược dữ liệu thế nào?
- Có thể khắc phục bằng forward migration không?
- Khi nào phải dừng xử lý giao dịch và ai quyết định?
- Cách đối soát sau rollback/forward-fix?

Không đưa câu lệnh DROP/DELETE phá hủy vào pipeline production mà không có review chuyên trách, backup và điều kiện dừng.

## 13. Bảo mật chuỗi cung ứng phần mềm

### 13.1. Dependency và package

Extension ERP thường dùng SDK, thư viện mã hóa, HTTP client, connector và package do đối tác cung cấp. Cần kiểm soát:

- Nguồn package được phép và repository tin cậy.
- Version được khóa và cập nhật có kiểm thử.
- License và nghĩa vụ phân phối.
- Vulnerability advisory và thời gian xử lý.
- Checksum/signature để xác minh artifact.
- Dependency transitive và package không còn được bảo trì.

Không tải thư viện từ nguồn không rõ chỉ để sửa lỗi nhanh. Với package vendor, lưu phiên bản, nguồn, checksum và điều khoản license; không đưa binary có bản quyền vào repository công khai.

### 13.2. Quét bảo mật tự động

Pipeline có thể kết hợp:

- **SAST:** phân tích mã nguồn để tìm pattern lỗi bảo mật.
- **SCA:** kiểm tra thư viện/dependency có lỗ hổng hoặc license không phù hợp.
- **Secret scanning:** phát hiện token, password, private key.
- **Container/image scanning:** kiểm tra image nếu có thành phần container.
- **IaC/config scanning:** kiểm tra cấu hình hạ tầng, quyền và network policy.
- **DAST/API testing:** kiểm tra ứng dụng đang chạy trong môi trường kiểm thử.

Không công cụ nào phát hiện mọi lỗi. Kết quả cần được phân loại theo mức độ, khả năng khai thác, phạm vi và biện pháp khắc phục; false positive phải có lý do và người chấp thuận.

### 13.3. Quy tắc xử lý secret

1. Lấy secret từ vault/secret manager khi runtime hoặc deploy.
2. Dùng token có scope tối thiểu và hạn sử dụng.
3. Không in secret/payload nhạy cảm ra log pipeline.
4. Tách credential DEV, TEST và PROD.
5. Rotate khi có nghi ngờ lộ hoặc khi nhân sự/đối tác rời dự án.
6. Không dùng secret production trong test.

Nếu phát hiện secret trong Git, xử lý như sự cố bảo mật: thu hồi, thay mới, xác định nơi đã clone/cache, đánh giá quyền truy cập và làm sạch lịch sử theo quy trình được duyệt.

## 14. Quản lý build, artifact và release

### 14.1. Build một lần, promote cùng artifact

Một nguyên tắc quan trọng là build package từ commit/tag xác định một lần, sau đó promote **cùng artifact** qua DEV/TEST/UAT/PROD khi có thể. Không build lại riêng cho production với dependency hoặc cấu hình khác mà không có bằng chứng tương đương.

Mỗi artifact nên có:

- Product/extension name và semantic version hoặc version scheme của tổ chức.
- Git commit SHA và release tag.
- Build ID, pipeline run và thời điểm.
- Dependency manifest và SDK/API version.
- Checksum/signature.
- Environment/config package reference.
- Test result, review approval và change/release ID.

### 14.2. Phân biệt code artifact và environment configuration

Một package code có thể giống nhau giữa TEST và PROD, nhưng endpoint, tenant ID, secret, feature flag hoặc tham số pháp nhân có thể khác. Cấu hình môi trường phải được quản lý riêng, có schema/manifest và validation; không nhúng credential hoặc URL production vào mã nguồn.

### 14.3. Semantic versioning và tương thích

Nếu dùng semantic versioning:

- **MAJOR:** thay đổi không tương thích hoặc cần migration đáng kể.
- **MINOR:** thêm chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Không áp dụng máy móc nếu ERP vendor có quy tắc package riêng. Quan trọng là version có ý nghĩa, không tái sử dụng và có quy tắc tương thích với ERP release, SDK, database và interface.

### 14.4. Release manifest

~~~yaml
release:
  name: erp-extension-suite
  version: 2.4.0
  source_commit: 7f3a9c1
  build_id: CI-2027-0418
  target_erp:
    edition: enterprise
    version: 2027.1
  packages:
    - name: order-sync
      version: 2.4.0
      checksum: sha256:example-checksum
    - name: finance-rules
      version: 1.8.2
      checksum: sha256:example-checksum
  migration:
    version: db-014
  tests:
    unit: passed
    contract: passed
    integration: passed
    uat_reference: UAT-ERP-2027-04
  approvals:
    technical: approved
    business: approved
    release: approved
~~~

Đây là manifest minh họa, không phải dữ liệu release thật. Checksum phải được pipeline tạo từ artifact; không dùng chuỗi ví dụ. Manifest production cần lưu nơi bất biến, gắn với change record và package đã triển khai.

## 15. CD – triển khai và promote qua môi trường

### 15.1. Phân biệt CI và CD

- **Continuous Integration:** tích hợp thay đổi thường xuyên và tự động kiểm tra.
- **Continuous Delivery:** luôn duy trì artifact ở trạng thái có thể phát hành; production deploy có thể cần phê duyệt.
- **Continuous Deployment:** thay đổi đạt gate tự động được triển khai production.

ERP có thể không phù hợp continuous deployment hoàn toàn do cửa sổ close, yêu cầu UAT, migration dữ liệu, phối hợp nhiều pháp nhân và lịch vận hành. Có thể tự động hóa build/test/deploy DEV, TEST và yêu cầu phê duyệt thủ công trước PROD.

### 15.2. Promotion flow

~~~text
Commit / PR
  → CI validation and tests
  → Review and merge
  → Build immutable package
  → Deploy DEV
  → SIT / regression
  → Promote to UAT
  → Business sign-off
  → Change/release approval
  → Deploy the same package to PROD
  → Smoke test / monitor / handover
~~~

Ở mỗi bước phải ghi artifact version, environment, config version, người/identity triển khai và kết quả. Không dùng thao tác copy file thủ công không có log làm quy trình phát hành chính.

### 15.3. Deployment strategy

| Cách triển khai | Ý nghĩa | Lưu ý ERP |
|---|---|---|
| In-place upgrade | Thay phiên bản tại môi trường hiện có | Có thể cần downtime và backup/restore |
| Blue-green | Hai môi trường, chuyển traffic sang bản mới | Phù hợp dịch vụ tích hợp/extension độc lập hơn ERP core |
| Canary | Mở cho nhóm/luồng nhỏ trước | Cần giới hạn giao dịch và tránh dữ liệu hai version xung đột |
| Feature flag | Deploy code nhưng bật chức năng theo cấu hình | Flag phải có owner, ngày hết hạn và kiểm thử cả hai trạng thái |
| Rolling deployment | Thay từng instance | Chỉ khi kiến trúc và schema hỗ trợ mixed version |

Không phải nền tảng ERP SaaS cho phép khách hàng tự chọn deployment strategy; có thể nhà cung cấp kiểm soát lịch release. Khi đó cần kiểm thử preview/sandbox và chuẩn bị regression theo lịch vendor.

### 15.4. Kiểm soát cấu hình và migration trong CD

Trước production:

- Xác minh đúng tenant, pháp nhân và environment.
- Kiểm tra dependency/ERP version tương thích.
- Xác nhận schema/config migration theo đúng thứ tự.
- Kiểm tra backup/restore hoặc phương án forward-fix.
- Kiểm tra secret, certificate, connection và service identity.
- Xác nhận approval và change window.
- Kiểm tra giao dịch đang mở, batch và kỳ kế toán.

## 16. Rollback, hotfix và quản lý sự cố

### 16.1. Rollback không phải lúc nào cũng là quay lại code cũ

Nếu phiên bản mới đã ghi dữ liệu theo schema mới hoặc tạo giao dịch ERP, quay lại code cũ có thể không đọc được dữ liệu. Kế hoạch rollback phải xét:

- Code/package có thể quay lại không?
- Schema đã thay đổi chưa?
- Dữ liệu production đã được ghi theo format mới chưa?
- Có giao dịch tài chính/kho đã post không?
- Có event/message đang chờ hoặc đã phát lại không?
- Cần đảo chứng từ hay forward-fix?

### 16.2. Hotfix

Hotfix xử lý lỗi production khẩn cấp, nhưng vẫn cần kiểm soát tối thiểu:

1. Incident ID và mức độ ảnh hưởng.
2. Xác định version/build bị lỗi và phạm vi giao dịch.
3. Nhánh hotfix từ đúng release đang chạy.
4. Review độc lập phù hợp rủi ro.
5. Test tối thiểu cho lỗi và hồi quy liên quan.
6. Phê duyệt change/emergency theo quy chế.
7. Build artifact, deploy có kiểm soát và smoke test.
8. Theo dõi, đối soát dữ liệu và đóng incident.
9. Merge/backport fix về nhánh phát triển và các release được hỗ trợ.

Không để hotfix chỉ tồn tại trên production hoặc một nhánh release mà không được đưa về dòng phát triển chính; lỗi sẽ tái xuất hiện ở lần phát hành sau.

### 16.3. Rollback và forward-fix decision

| Điều kiện | Hướng xử lý có thể phù hợp |
|---|---|
| Chưa có dữ liệu mới, package độc lập, tương thích bản cũ | Có thể rollback package |
| Schema đã mở rộng tương thích và chưa xóa dữ liệu | Có thể rollback code, giữ schema nếu an toàn |
| Đã ghi giao dịch mới không tương thích | Cân nhắc forward-fix hoặc migration ngược có kiểm soát |
| Đã post kế toán/đã xuất hàng | Có thể cần chứng từ đảo/điều chỉnh nghiệp vụ, không chỉ revert code |
| Event đã phát tới hệ thống ngoài | Cần đối soát và xử lý compensation/replay |

Quyết định do release/incident owner và chủ nghiệp vụ có thẩm quyền đưa ra. Developer không tự đảo chứng từ tài chính để khớp với trạng thái code.

## 17. Truy vết từ yêu cầu đến commit, test và production

### 17.1. Chuỗi truy vết

Một thay đổi ERP nên nối được:

**Business need → requirement/defect → design/ADR → branch/commit → PR/review → build artifact → test run → release approval → deployment → production evidence.**

Mỗi mắt xích trả lời một câu hỏi:

| Mắt xích | Câu hỏi |
|---|---|
| Requirement/defect | Vì sao thay đổi này cần thiết? |
| Design/ADR | Đã chọn giải pháp nào và vì sao? |
| Commit | Chính xác dòng thay đổi nào được đưa vào? |
| PR/review | Ai đã kiểm tra và những comment nào được xử lý? |
| Build artifact | Package nào được tạo từ commit nào? |
| Test run | Bản nào được test, ở môi trường và dữ liệu nào? |
| Approval | Ai chấp thuận phát hành theo quyền? |
| Deployment | Artifact và config nào được triển khai vào tenant/môi trường nào? |
| Production evidence | Smoke test, log, metric và đối soát có đạt không? |

### 17.2. Ví dụ RTM cho extension đồng bộ đơn

| ID | Nội dung | Bằng chứng |
|---|---|---|
| BG-ORD-02 | Đơn trùng sau timeout gây giữ tồn sai | Incident/đối soát hiện trạng |
| REQ-INT-022 | Cùng event ID chỉ tạo một tác động nghiệp vụ | Requirement đã duyệt |
| DES-INT-011 | Idempotency key, inbox, retry và hàng đợi lỗi | Design v1.2 |
| BR-142 | Nhánh phát triển xử lý event trùng | Branch và commit SHA |
| PR-219 | Review logic, security và retry | PR approval/comment resolution |
| BUILD-0418 | Package order-sync 2.4.0 | Artifact checksum |
| INT-UT-02 | Test cùng event ID hai lần | Unit test result |
| INT-IT-06 | Timeout sau commit rồi retry | Integration test log |
| UAT-ORD-08 | Key user xác nhận đơn và tồn | UAT sign-off |
| REL-ERP-024 | Release đã duyệt | Release manifest/change ID |
| DEP-PROD-024 | Artifact triển khai production | Deployment record |
| OPS-ORD-024 | Không tạo đơn/giữ tồn trùng trong smoke test | Log và đối soát sau deploy |

Các mã là ví dụ. Mục tiêu là có thể truy ngược từ incident production về artifact và commit, cũng như từ commit về yêu cầu và bằng chứng nghiệm thu.

### 17.3. Traceability phải dùng ID ổn định

Không chỉ dựa vào tên PR hoặc message tự do. Dùng ID từ hệ thống quản lý công việc, defect, change và release; liên kết tự động khi có thể. Nếu requirement thay đổi sau khi code đã merge, tạo version/decision mới và đánh giá test/release bị ảnh hưởng.

## 18. Mô hình trách nhiệm trong nhóm ERP

### 18.1. Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Product/business owner | Xác định mục tiêu, ưu tiên và chấp nhận hành vi nghiệp vụ |
| Solution architect | Kiểm tra extension point, ranh giới, dependency và tác động tổng thể |
| Developer | Thiết kế/viết code, test phù hợp, tài liệu và xử lý review |
| Code owner/peer reviewer | Review logic, chất lượng, bảo mật và khả năng bảo trì |
| Functional consultant/key user | Xác nhận quy tắc nghiệp vụ, ngoại lệ và UAT |
| QA/test engineer | Thiết kế test, automation, test data và báo cáo lỗi |
| Security/data owner | Kiểm tra quyền, dữ liệu nhạy cảm, schema và audit |
| Release manager/DevOps | Pipeline, artifact, promotion, change window và deployment evidence |
| Operations/support | Monitoring, incident, runbook, backup và handover |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng các phê duyệt độc lập và SoD phải được giữ ở những bước rủi ro cao.

### 18.2. RACI mẫu cho một thay đổi extension

| Hoạt động | Business owner | Architect | Developer | QA | Security/DB owner | Release/Operations |
|---|---|---|---|---|---|---|
| Xác nhận requirement | A/R | C | I | C | C | I |
| Thiết kế kỹ thuật | C | A/R | R | C | C | C |
| Code và unit test | I | C | A/R | C | C | I |
| Code review | I | A/R | C | C | R nếu liên quan | I |
| SIT/regression | C | C | R | A/R | C | C |
| UAT/sign-off | A/R | C | C | R | C | I |
| Release/deploy | I | C | C | C | C | A/R |
| Theo dõi sau deploy | C | C | R | C | C | A/R |

R = thực hiện, A = chịu trách nhiệm cuối, C = tham vấn, I = nhận thông tin. RACI phải điều chỉnh theo cơ cấu và chính sách thực tế; không dùng bảng mẫu để thay quy chế ký duyệt.

### 18.3. Quy tắc không tự phê duyệt thay đổi của mình

Developer có thể tự kiểm tra code và chạy test, nhưng PR vào nhánh quan trọng nên cần reviewer độc lập. Người triển khai production không nên đồng thời tự sửa rule pipeline để bỏ qua gate của chính release đó. Nếu tổ chức nhỏ không thể tách vai trò, cần kiểm soát bù trừ như review hậu kiểm, log bất biến và phê duyệt cấp quản lý.

## 19. Chỉ số chất lượng và hiệu quả

Không nên đo thành công chỉ bằng số commit, số test hoặc phần trăm coverage. Theo dõi cả tốc độ, chất lượng, khả năng phục hồi và chi phí bảo trì.

| Chỉ số | Cách đọc | Lưu ý |
|---|---|---|
| PR lead time | Từ lúc mở PR đến merge | Phân biệt thời gian chờ reviewer và thời gian sửa |
| Review turnaround | Thời gian phản hồi review đầu tiên | Không khuyến khích approve vội |
| Change failure rate | Tỷ lệ release gây incident/rollback/hotfix | Cần định nghĩa phạm vi incident |
| Escaped defects | Lỗi phát hiện sau UAT hoặc production | Phân loại mức độ và nguyên nhân |
| Mean time to restore | Thời gian phục hồi sau incident | Đo theo quy trình, không chỉ thời gian deploy |
| Automated test reliability | Tỷ lệ test pass ổn định khi không có code regression | Flaky test làm giảm niềm tin vào pipeline |
| Critical path coverage | Requirement/rủi ro trọng yếu có test phù hợp | Hữu ích hơn một con số coverage tổng |
| Dependency/security debt | Lỗ hổng và package cũ chưa xử lý | Theo dõi tuổi tồn và mức độ |
| Release traceability | Tỷ lệ release truy được commit, test và approval | Cần đạt cho mọi release trọng yếu |
| Hotfix/rework rate | Tỷ lệ công việc phải sửa nóng hoặc làm lại | Phân tích theo nguyên nhân và phân hệ |

### 19.1. Cải thiện từ dữ liệu

Nếu PR chờ review lâu, có thể chia PR nhỏ hơn, chỉ định code owner và phân bổ thời gian review. Nếu nhiều lỗi lọt production, kiểm tra test data, contract test, UAT coverage và quality gate. Nếu pipeline flaky, ổn định môi trường/test trước khi thêm nhiều test mới.

Không đặt mục tiêu coverage cao hơn mà không phân tích giá trị test. Test nhiều nhưng không ổn định có thể khiến đội bỏ qua pipeline, làm giảm kiểm soát thực tế.

## 20. Ví dụ tổng hợp: phát hành extension xử lý đơn hàng

### 20.1. Bối cảnh giả định

Doanh nghiệp dùng ERP để quản lý đơn và tồn kho, kênh online gửi event đặt hàng qua message broker. Một lỗi đã xảy ra khi ERP commit đơn nhưng response timeout; nguồn gửi lại event và extension tạo đơn/giữ tồn lần hai. Nhóm dự án cần sửa extension, thêm test và phát hành có kiểm soát.

**Yêu cầu:** cùng source system + legal entity + external order ID + event version không được tạo tác động nghiệp vụ lặp; lỗi SKU/UoM phải vào hàng đợi ngoại lệ và không tạo giữ tồn sai.

### 20.2. Luồng phát triển

1. Ghi defect/requirement và liên kết incident.
2. Tạo branch từ main có ID requirement.
3. Thiết kế idempotency key và lưu kết quả xử lý gắn ERP order ID.
4. Viết unit test cho duplicate, conflict, invalid SKU/UoM và version.
5. Viết integration test mô phỏng commit thành công nhưng response timeout.
6. Mở PR kèm design, test result, migration/config impact và release plan.
7. Reviewer kiểm tra logic, quyền, retry, logging, data ownership và API compatibility.
8. CI build package, chạy test, scan dependency/secret và tạo artifact có checksum.
9. Deploy artifact vào TEST, chạy SIT/regression; chuyển UAT để key user xác nhận.
10. Promote đúng artifact sang PROD theo change window; chạy smoke test và đối soát.

### 20.3. Ma trận bằng chứng

| Mốc | Bằng chứng cần lưu |
|---|---|
| Requirement | REQ-INT-022, owner, acceptance criteria |
| Design | DES-INT-011, idempotency key, error handling |
| Source | Commit SHA và branch |
| Review | PR ID, reviewer, approval, comment resolution |
| Build | Version, build ID, checksum, dependency manifest |
| Test | Unit, integration, regression và UAT result |
| Release | Change ID, release manifest, approvals |
| Deployment | Tenant/environment, package, timestamp, operator identity |
| Post-deploy | Smoke test, log, order count, inventory reconciliation |

### 20.4. Tiêu chí chấp nhận

- Cùng event ID gửi hai lần không tạo hai order hoặc hai lần giữ tồn.
- Timeout sau commit và retry trả về/tra được ERP order ID đã có.
- Event có SKU/UoM không hợp lệ không tạo tác động tồn và có lỗi truy vết.
- Conflict khi cùng ID nhưng payload khác được giữ để xử lý, không ghi đè âm thầm.
- API contract và consumer cũ vẫn tương thích theo phạm vi đã duyệt.
- Pipeline và review đạt quality gate; artifact production đúng checksum với artifact đã nghiệm thu.
- Smoke test và đối soát sau triển khai đạt; có người vận hành tiếp nhận.

### 20.5. Nếu production phát sinh lỗi

Nếu sau deploy có giao dịch trùng:

1. Tạm dừng/giới hạn consumer theo runbook nếu có nguy cơ tạo thêm giao dịch.
2. Xác định build, config, event ID, ERP order ID và phạm vi bị ảnh hưởng.
3. Đối soát đơn, tồn, giao hàng và bút toán liên quan.
4. Quyết định rollback hay forward-fix dựa trên trạng thái dữ liệu đã ghi.
5. Sửa lỗi qua hotfix branch, review, test tối thiểu và phê duyệt khẩn cấp.
6. Deploy, smoke test, xử lý dữ liệu bằng chứng từ điều chỉnh đúng thẩm quyền.
7. Backport fix, cập nhật test regression và hoàn tất incident review.

## 21. Bài tập tự thực hành

**Tình huống giả định:** Nhóm triển khai ERP đang duy trì extension tính chiết khấu cho đơn bán và một API nhận xác nhận xuất kho từ WMS. Có ba developer, một QA, một functional consultant và một release manager. ERP dự kiến nâng phiên bản trong sáu tuần. Hiện code nằm trên máy cá nhân; cấu hình workflow sửa trực tiếp ở TEST và đôi khi ở PROD; test chủ yếu chạy thủ công. Gần đây có lỗi làm tròn chiết khấu và API gửi lại xác nhận xuất kho tạo bản ghi trùng.

**Yêu cầu:**

1. Phân loại artifact nào cần đưa vào version control, artifact nào cần export/package và artifact nào không được commit.
2. Đề xuất cấu trúc repository và chiến lược nhánh phù hợp với nhóm nhỏ và lịch nâng cấp sáu tuần.
3. Viết mẫu branch name, commit message và nội dung PR cho lỗi duplicate shipment.
4. Lập checklist review cho extension chiết khấu và API WMS.
5. Chọn unit, contract, integration, regression và UAT test; nêu test nào nên tự động hóa trước.
6. Thiết kế pipeline CI có quality gate và cách promote cùng artifact qua TEST/UAT/PROD.
7. Nêu cách quản lý cấu hình workflow hiện đang sửa trực tiếp và cách ngăn drift giữa môi trường.
8. Đề xuất kế hoạch release/rollback khi nâng ERP version sau sáu tuần.
9. Xác định dữ liệu, log và quyền nào cần bảo vệ trong repository/pipeline.

### 21.1. Gợi ý tự đối chiếu

- Mã extension, API, test, migration script, tài liệu API và release manifest nên có version. Workflow/config nếu export được thì lưu package; nếu không, quản lý change record, manifest và bằng chứng trước/sau. Không commit credential, database dump hoặc dữ liệu production chưa mask.
- Với nhóm nhỏ, feature branch ngắn + PR + branch protection có thể đơn giản hơn GitFlow đầy đủ; release branch có thể dùng khi cần giữ bản tương thích ERP cũ trong giai đoạn nâng cấp.
- Unit test phù hợp cho tính chiết khấu/rounding; contract test cho schema WMS; integration test cho retry/duplicate; regression test cho luồng bán–kho–GL; UAT do key user xác nhận quy trình.
- Ưu tiên tự động hóa logic tính toán, boundary, duplicate event và contract trước. E2E giữ một số luồng trọng yếu, không cần tự động hóa mọi thao tác giao diện.
- Pipeline nên lint/build/unit/security/contract/integration, tạo artifact bất biến có checksum; chỉ promote artifact đã test. Production cần change approval và smoke test.
- Cấu hình workflow phải được tạo/đổi ở DEV, export hoặc ghi manifest, review, import TEST/UAT và PROD qua release; hạn chế sửa trực tiếp production, có audit và đối chiếu drift.
- Trước nâng ERP version, kiểm tra SDK/API compatibility, chạy regression trên bản preview, kiểm thử migration và có phương án forward-fix/rollback dữ liệu.

## 22. Checklist nghiệm thu quản lý mã nguồn, review và test

### Repository và version control

- [ ] Có repository và owner rõ cho extension/integration/config/test.
- [ ] Artifact có nguồn chuẩn, version và mapping sang yêu cầu.
- [ ] Có branch strategy, branch protection, commit convention và release tag.
- [ ] Dependency được khóa version, kiểm tra license và nguồn package.
- [ ] Secret, dữ liệu thật và artifact không được phép không nằm trong Git.
- [ ] Cấu hình ERP có export/version hoặc change record thay thế.

### Review và kiểm soát

- [ ] PR có mục đích, requirement, design, test, rủi ro và release impact.
- [ ] Có reviewer độc lập và code owner theo thành phần.
- [ ] Comment blocking được giải quyết; không merge khi thiếu approval bắt buộc.
- [ ] Security, data, API, schema và nghiệp vụ được review theo rủi ro.
- [ ] Không có bypass quyền/quality gate không được phê duyệt.

### Test và CI

- [ ] Test strategy liên kết requirement và rủi ro.
- [ ] Unit/contract/integration/regression/E2E/UAT được chọn đúng mục đích.
- [ ] Test data synthetic/masked, tái lập và được cô lập.
- [ ] Pipeline có build, test, static/security/dependency/secret scan.
- [ ] Quality gate định nghĩa rõ; flaky test và false positive có quy trình xử lý.
- [ ] ERP version, SDK, config, schema và environment được ghi trong test result.

### Release và vận hành

- [ ] Artifact có commit SHA, version, build ID và checksum.
- [ ] Cùng artifact được promote qua các môi trường nếu khả thi.
- [ ] Migration, configuration, feature flag và dependency có kế hoạch.
- [ ] UAT, release approval, deployment log và smoke test có bằng chứng.
- [ ] Rollback/forward-fix, hotfix và backport được quy định.
- [ ] Runbook, monitoring, incident owner và reconciliation sẵn sàng.
- [ ] Truy vết được từ requirement đến commit, test, release và production.

**Kết quả cần đạt** là mọi thay đổi extension ERP có lịch sử rõ ràng, được review đúng chuyên môn, kiểm thử ở mức phù hợp và phát hành bằng artifact có thể truy vết. Khi ERP nâng phiên bản hoặc sự cố xảy ra, đội dự án biết chính xác bản nào thay đổi, tác động tới quy trình nào, bằng chứng nào đã đạt và cách khôi phục dịch vụ an toàn.
