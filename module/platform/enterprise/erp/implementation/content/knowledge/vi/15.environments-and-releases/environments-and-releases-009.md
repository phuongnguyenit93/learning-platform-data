# Phê duyệt release, kế hoạch quay lui và lưu vết thay đổi

## 1. Vì sao phát hành ERP cần phê duyệt và phương án quay lui?

Một release ERP có thể thay đổi cấu hình mua hàng, cách tính giá vốn, quyền phê duyệt, giao diện WMS, báo cáo tài chính hoặc dữ liệu chủ. Một thay đổi nhỏ trên màn hình đôi khi tác động đến nhiều pháp nhân và quy trình; một gói phát hành lớn có thể ảnh hưởng đồng thời kho, bán hàng, công nợ, sổ cái, thuế và các hệ thống bên ngoài. Vì vậy, việc đưa phiên bản mới lên production phải được kiểm soát như một **quyết định nghiệp vụ và vận hành**, không chỉ là thao tác kỹ thuật.

Ba năng lực cần đi cùng nhau:

- **Phê duyệt release:** xác định chính xác nội dung được phát hành, bằng chứng chất lượng, người có thẩm quyền, thời điểm và điều kiện triển khai.
- **Kế hoạch quay lui (rollback):** chuẩn bị cách khôi phục dịch vụ hoặc đưa hệ thống về trạng thái được kiểm soát khi release không đạt, bao gồm dữ liệu, tích hợp và giao dịch đang xử lý.
- **Lưu vết thay đổi (change traceability):** chứng minh thay đổi bắt nguồn từ yêu cầu/issue nào, được thiết kế và kiểm thử ra sao, ai phê duyệt, đã triển khai phiên bản nào và kết quả sau phát hành là gì.

Trong dịch vụ **ERP_IMPLEMENTATION**, ba năng lực này nối tiếp việc lựa chọn giải pháp, khảo sát fit–gap, thiết kế To-Be, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Nếu release không có truy vết, nhóm không thể xác định cấu hình production khác UAT ở đâu; nếu không có phương án quay lui, một lỗi tài chính hoặc kho có thể lan rộng trước khi được phát hiện.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt change request, change record, release, deployment, cutover, rollback và roll-forward.
2. Thiết kế luồng phê duyệt release theo mức độ rủi ro và phạm vi ảnh hưởng.
3. Chuẩn bị release package có phiên bản, cấu hình, mã, dữ liệu, kiểm thử và hướng dẫn triển khai.
4. Xây dựng rollback plan có trigger, thời hạn quyết định, người chỉ huy, phương án dữ liệu và kiểm chứng sau khôi phục.
5. Thiết lập chuỗi truy vết từ yêu cầu/issue tới thay đổi, test, phê duyệt, deployment, log và nghiệm thu.
6. Quản lý thay đổi khẩn cấp, release nhiều đợt và điều kiện bàn giao vận hành.

## 2. Phân biệt thay đổi, release và deployment

Các thuật ngữ liên quan nhưng mô tả những phần việc khác nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ ERP |
| --- | --- | --- |
| **Change request (CR)** | Yêu cầu thay đổi phạm vi, chức năng, cấu hình, dữ liệu, lịch hoặc kiểm soát | Thêm bước duyệt hóa đơn vượt ngưỡng |
| **Change record** | Hồ sơ quản trị một thay đổi đã được ghi nhận và theo dõi trong vòng đời | CHG-ERP-026 có owner, rủi ro, phê duyệt, kế hoạch và kết quả |
| **Build/package** | Tập hợp mã, cấu hình, script, tài liệu và thành phần được đóng phiên bản | ERP release 2.4.1 gồm cấu hình AP, API WMS và báo cáo |
| **Release** | Phiên bản hoặc tập thay đổi được quản trị, kiểm thử, phê duyệt và đưa ra sử dụng | Release R-2026.09 cho công ty VN01 |
| **Deployment** | Hoạt động cài đặt/áp dụng thành phần lên một môi trường cụ thể | Triển khai package lên production |
| **Cutover** | Chuỗi hoạt động chuyển từ cách vận hành/hệ thống cũ sang cách mới tại thời điểm đã định | Freeze giao dịch, chuyển số dư, bật tích hợp và mở ERP mới |
| **Rollback** | Quay lại phiên bản hoặc trạng thái trước đó theo phương án đã thiết kế | Khôi phục cấu hình ứng dụng hoặc chuyển traffic về phiên bản cũ |
| **Roll-forward** | Sửa lỗi bằng một thay đổi mới có kiểm soát để tiếp tục vận hành trên nền phiên bản hiện tại | Hotfix lỗi mapping sau khi release đã ghi nhận giao dịch |
| **Hotfix** | Bản sửa khẩn cấp/phạm vi hẹp cho lỗi cần xử lý nhanh | Sửa lỗi tính thuế làm sai hóa đơn |
| **Release note** | Thông tin nội dung, tác động, yêu cầu và lưu ý của phiên bản | Danh sách chức năng mới, lỗi sửa, thay đổi quyền và ảnh hưởng người dùng |

Một change request có thể được đưa vào một release hoặc bị tách ra nhiều release. Một release có thể chứa nhiều change record. Deployment là một lần thực thi release trên một môi trường; cùng một package có thể được triển khai lên UAT rồi production theo quy trình kiểm soát. **Không dùng từ “đã release” để thay cho mọi trạng thái**, vì package đã được tạo, đã được duyệt, đã triển khai và đã nghiệm thu là các mốc khác nhau.

## 3. Mô hình môi trường và ranh giới phát hành

### 3.1. Các môi trường thường gặp

| Môi trường | Mục đích | Dữ liệu và quyền |
| --- | --- | --- |
| **Development (DEV)** | Phát triển, cấu hình ban đầu và kiểm thử thành phần | Dữ liệu giả lập; quyền kỹ thuật giới hạn theo nhóm |
| **System Integration Test (SIT)** | Kiểm thử tích hợp giữa ERP và các hệ thống khác | Bộ dữ liệu tích hợp được kiểm soát, log và tài khoản service test |
| **User Acceptance Test (UAT)** | Người dùng nghiệp vụ xác nhận quy trình và tiêu chí chấp nhận | Dữ liệu đã được duyệt/ẩn danh, role gần với thực tế |
| **Pre-production / Staging** | Diễn tập release/cutover trong cấu hình gần production | Cấu hình, phiên bản và topology tương đồng; dữ liệu được kiểm soát |
| **Production (PROD)** | Giao dịch thật và ghi nhận chính thức | Dữ liệu thật, quyền nghiêm ngặt, giám sát và kiểm toán |
| **Training / Sandbox** | Đào tạo hoặc thử nghiệm có giới hạn | Không dùng để tạo nghĩa vụ tài chính thật; reset theo chính sách |

Không phải mọi dự án đều cần đủ sáu môi trường. Tuy nhiên, phải xác định **môi trường nào là nguồn kiểm thử chính thức, nơi nào được chứa dữ liệu thật, ai có quyền triển khai và cách promotion giữa các môi trường**.

### 3.2. Tách biệt môi trường và promotion

Một quy trình điển hình:

~~~mermaid
flowchart LR
    A["DEV: cấu hình / phát triển"] --> B["Build và kiểm tra package"]
    B --> C["SIT: tích hợp và kỹ thuật"]
    C --> D["UAT: xác nhận nghiệp vụ"]
    D --> E["Staging: diễn tập release / cutover"]
    E --> F{"Release approval"}
    F -- "Được duyệt" --> G["PROD: triển khai có kiểm soát"]
    F -- "Chưa đạt" --> H["Giữ release, xử lý issue"]
    H --> A
    G --> I["Smoke test, đối soát, giám sát"]
    I --> J{"Ổn định?"}
    J -- "Có" --> K["Đóng release / bàn giao BAU"]
    J -- "Không" --> L["Rollback hoặc roll-forward theo quyết định"]
~~~

Các môi trường nên được phân tách về **quyền, dữ liệu, credential, endpoint và trách nhiệm**. Không để script test vô tình chạy vào production hoặc dùng cùng một tài khoản tích hợp ở cả sandbox và production. Khi cần sao chép cấu hình, dùng quy trình promotion có phiên bản và kiểm tra khác biệt thay vì chỉnh tay không ghi nhận.

### 3.3. Nguyên tắc promotion

- Một package đã được kiểm thử cần có mã phiên bản hoặc checksum để xác định đúng nội dung.
- Không sửa trực tiếp package sau khi UAT đã ký; nếu thay đổi, tạo phiên bản mới và đánh giá lại test bị ảnh hưởng.
- Cấu hình theo môi trường (endpoint, secret, tham số kết nối) được quản lý riêng và không nhúng bí mật vào package.
- Quyền deploy production tách khỏi quyền phát triển và quyền phê duyệt nghiệp vụ.
- Lưu log người thực hiện, thời điểm, môi trường, phiên bản trước/sau và kết quả.
- Nếu sản phẩm SaaS không cho phép tách môi trường theo cách mong muốn, phải xác định cơ chế sandbox/preview, lịch release của nhà cung cấp và giới hạn quyền thực tế.

## 4. Phân loại thay đổi và mức kiểm soát

Không phải mọi thay đổi đều cần cùng một hội đồng phê duyệt. Tuy nhiên, mức kiểm soát phải tỷ lệ với **rủi ro, ảnh hưởng và khả năng khôi phục**.

| Loại thay đổi | Ví dụ | Cách quản trị thường dùng |
| --- | --- | --- |
| **Standard change** | Thay đổi lặp lại, rủi ro thấp, quy trình đã được phê duyệt trước | Mẫu thay đổi chuẩn, kiểm soát định kỳ, ghi change record |
| **Normal change** | Cấu hình workflow, thêm trường, đổi mapping hoặc báo cáo | Đánh giá tác động, test, phê duyệt theo change authority |
| **Major/high-risk change** | Thay mô hình pháp nhân, nâng phiên bản lớn, thay đổi sổ cái hoặc tích hợp thanh toán | Đánh giá đa chuyên môn, CAB/steering approval, diễn tập và Go/No-Go |
| **Emergency change** | Hotfix lỗi đang gây sai giao dịch hoặc gián đoạn nghiêm trọng | Quy trình khẩn cấp, người phê duyệt được ủy quyền, log đầy đủ và hậu kiểm |
| **Regulatory/security change** | Thay quy tắc thuế, quyền truy cập hoặc biện pháp bảo mật bắt buộc | Chủ chuyên môn và compliance/security xác nhận; test trọng yếu bắt buộc |

Standard change chỉ được áp dụng khi **mẫu, điều kiện và giới hạn đã được phê duyệt trước**. Không tự gọi một thay đổi là standard để tránh đánh giá. Emergency change cũng không có nghĩa là được bỏ audit trail, backup, test tối thiểu hoặc hậu kiểm.

### 4.1. Tiêu chí phân loại rủi ro

Đánh giá tối thiểu:

- **Tác động nghiệp vụ:** mua, bán, kho, sản xuất, kế toán, thuế, lương, báo cáo và dịch vụ khách hàng.
- **Phạm vi:** một người dùng, một kho, một pháp nhân hay toàn tập đoàn.
- **Dữ liệu:** có chuyển đổi schema, thay mapping, ghi lại số dư, thay master data hoặc cập nhật hàng loạt không?
- **Tài chính/tuân thủ:** có ảnh hưởng bút toán, hóa đơn, công nợ, thuế, báo cáo pháp định không?
- **Bảo mật:** có thay quyền, xác thực, API, secret hoặc dữ liệu nhạy cảm không?
- **Tích hợp:** có thay contract, event, retry, thứ tự hoặc nguồn sự thật không?
- **Khả năng khôi phục:** có thể quay lại mà không mất giao dịch hay tạo lệch dữ liệu không?
- **Thời gian/cửa sổ:** có ảnh hưởng close kỳ, mùa cao điểm hoặc SLA vận hành không?

### 4.2. Ma trận kiểm soát minh họa

| Mức | Ví dụ | Kiểm soát tối thiểu |
| --- | --- | --- |
| Thấp | Sửa nhãn báo cáo không ảnh hưởng số liệu | Owner duyệt, kiểm tra giao diện, change log |
| Trung bình | Thêm workflow phê duyệt hoặc trường dữ liệu | Impact analysis, SIT/UAT, backup cấu hình, release approval |
| Cao | Thay logic định khoản, giá vốn, thuế hoặc mapping thanh toán | Kế toán/chuyên môn duyệt, regression, đối soát, diễn tập rollback/roll-forward |
| Rất cao | Migration số dư, thay quyền admin, nâng phiên bản nền tảng hoặc cutover nhiều pháp nhân | Ban chỉ đạo/CAB theo thẩm quyền, kiểm thử đầu cuối, recovery rehearsal, Go/No-Go chính thức |

Đây là khung tham khảo; tổ chức phải xác định ngưỡng, người phê duyệt và yêu cầu bằng chứng cụ thể.

## 5. Release package: phải biết chính xác điều gì sẽ được phát hành

### 5.1. Thành phần package

Một release ERP thường gồm nhiều loại hiện vật:

- Mã nguồn, extension, custom module, report hoặc workflow.
- Cấu hình ứng dụng, role, approval matrix, tham số nghiệp vụ.
- API contract, schema, mapping, middleware và certificate/secret reference.
- Database migration script, data conversion, master data hoặc opening balance nếu có.
- Feature flag, tham số bật/tắt chức năng và quy tắc theo pháp nhân.
- Hướng dẫn triển khai, thứ tự phụ thuộc, kiểm tra trước/sau.
- Test evidence, defect disposition, release note và hướng dẫn người dùng.
- Rollback/roll-forward plan, backup/restore reference và runbook hỗ trợ.

Không đưa mật khẩu, private key, token hoặc dữ liệu production nhạy cảm trực tiếp vào release package. Secret phải được cấp từ kho quản lý bí mật hoặc cơ chế được phê duyệt ở môi trường đích.

### 5.2. Manifest release

Mỗi package nên có manifest để nhận diện nội dung:

| Trường | Ví dụ minh họa |
| --- | --- |
| Release ID | REL-ERP-2026.09 |
| Package version | 2.4.1 |
| Source baseline | BASE-ERP-1.8 |
| Change records | CHG-ERP-026, CHG-ERP-031 |
| Requirement IDs | FR-P2P-012, IR-WMS-006 |
| Build/artifact reference | BUILD-2026-0912.3 |
| Checksum/signature | Hash hoặc chữ ký của artifact theo cơ chế tổ chức |
| Database/config changes | DBM-014, CFG-AP-022 |
| Target environments | SIT → UAT → Staging → PROD |
| Dependencies | API WMS v3, IdP policy v2 |
| Test evidence | SIT-EXIT-009, UAT-SIGN-004 |
| Release owner | Release Manager |
| Planned window | Ngày/giờ, múi giờ và thời lượng |

Mã ví dụ chỉ minh họa cấu trúc. Trong dự án thật, manifest cần chỉ đến hiện vật thực tế, phiên bản và vị trí được kiểm soát.

### 5.3. Release note

Release note cần mô tả:

1. Mục tiêu và phạm vi release.
2. Chức năng mới, lỗi sửa, thay đổi cấu hình và thay đổi quyền.
3. Quy trình/pháp nhân/đơn vị bị ảnh hưởng.
4. Tương thích với hệ thống, API, báo cáo và dữ liệu hiện tại.
5. Hành động người dùng cần thực hiện trước/sau release.
6. Hạn chế đã biết, workaround và issue chưa đóng.
7. Thời gian triển khai, gián đoạn dự kiến và đầu mối hỗ trợ.
8. Phiên bản trước, phương án quay lui hoặc roll-forward.

Không ghi “không ảnh hưởng” nếu chưa đánh giá các quy trình liên quan. Nếu thay đổi không ảnh hưởng người dùng cuối, vẫn cần nêu các tác động kỹ thuật và kiểm soát.

## 6. Chuỗi truy vết từ yêu cầu đến production

Một release có thể được phê duyệt đầy đủ về thủ tục nhưng vẫn thiếu truy vết nội dung. Cần duy trì chuỗi liên kết:

~~~mermaid
flowchart LR
    A["Business requirement / issue"] --> B["Change request và impact analysis"]
    B --> C["Design / configuration / code / interface"]
    C --> D["Build và release package"]
    D --> E["SIT / UAT / regression evidence"]
    E --> F["Release approval và risk decision"]
    F --> G["Deployment record trên PROD"]
    G --> H["Smoke test / đối soát / monitoring"]
    H --> I["Acceptance và BAU handover"]
    H --> J["Incident / defect / rollback decision"]
    J --> B
~~~

### 6.1. Các liên kết bắt buộc

| Từ | Đến | Câu hỏi kiểm soát |
| --- | --- | --- |
| Requirement/issue | Change record | Vì sao phải thay đổi? Ai sở hữu nhu cầu? |
| Change record | Design/technical item | Giải pháp nào xử lý yêu cầu? |
| Design | Config/code/interface/data script | Thành phần nào được thay đổi? |
| Build | Release package | Phiên bản nào chứa thay đổi? |
| Release package | Test run/evidence | Đúng package nào đã được kiểm thử? |
| Test evidence | Approval | Tiêu chí nào đạt, lỗi nào còn mở? |
| Approval | Deployment record | Ai cho phép triển khai, trên môi trường nào? |
| Deployment | Post-release validation | Phiên bản thực tế và kết quả sau triển khai? |
| Validation | Acceptance/incident | Có ổn định, có issue, có cần rollback? |

### 6.2. Kiểm soát hai chiều

**Truy vết xuôi:** từ yêu cầu tới thiết kế, package, test và triển khai để phát hiện yêu cầu chưa được thực hiện hoặc chưa kiểm thử.

**Truy vết ngược:** từ một cấu hình, script, API hoặc thay đổi production quay về change record và yêu cầu đã duyệt để phát hiện thành phần không có căn cứ.

Một thay đổi production không có change record hoặc không nằm trong release manifest là **configuration drift/unauthorized change** cần được điều tra. Không sửa lịch sử để làm cho thay đổi đó trông như đã được phê duyệt từ trước.

## 7. Quy trình quản trị change trước release

### 7.1. Ghi nhận và phân tích

Mỗi change record cần:

- ID duy nhất, người yêu cầu, ngày và lý do.
- Yêu cầu nguồn, quy trình, pháp nhân và người dùng bị ảnh hưởng.
- Mô tả hiện trạng, trạng thái mong muốn và tiêu chí chấp nhận.
- Mức độ ưu tiên, loại thay đổi và phân loại rủi ro.
- Thành phần kỹ thuật/dữ liệu/quyền liên quan.
- Phụ thuộc, lịch, chi phí, vendor và hợp đồng.
- Kế hoạch test, migration, deployment và recovery.

### 7.2. Đánh giá tác động

Đánh giá cả tác động trực tiếp và gián tiếp:

| Lĩnh vực | Câu hỏi |
| --- | --- |
| Quy trình | Luồng nào thay đổi? Có ngoại lệ mới hoặc bước duyệt bị bỏ? |
| Dữ liệu | Có thay schema, mapping, master, opening balance hoặc lịch sử? |
| Tích hợp | API/event nào đổi? Có tương thích ngược? |
| Bảo mật | Có quyền mới, scope rộng hơn, secret hoặc dữ liệu nhạy cảm? |
| Kế toán/thuế | Có thay định khoản, kỳ, hóa đơn, công nợ hoặc báo cáo? |
| Hiệu năng | Có thay batch, truy vấn, dung lượng hoặc thời gian xử lý? |
| Vận hành | Có thay ca trực, runbook, giám sát, backup hoặc SLA? |
| Release | Có phụ thuộc package khác hoặc cần triển khai theo thứ tự? |

### 7.3. Quyết định chấp thuận thay đổi

Thay đổi được chấp thuận khi:

1. Có owner nghiệp vụ và lý do hợp lệ.
2. Thiết kế và phương án thực hiện đủ rõ.
3. Rủi ro, chi phí, thời gian và phạm vi đã được đánh giá.
4. Có test strategy, acceptance criteria và kế hoạch recovery phù hợp.
5. Được người/cấp có thẩm quyền phê duyệt.

Phê duyệt CR cho phép nhóm thực hiện thay đổi; **không tự động là phê duyệt release production**. Release vẫn phải qua gate chất lượng và quyết định triển khai.

## 8. Gate kiểm soát trước khi phê duyệt release

### 8.1. Gate kỹ thuật

- Package có ID, phiên bản, checksum/chữ ký hoặc cơ chế xác thực tính toàn vẹn.
- Thành phần được build từ nguồn đã kiểm soát; dependency và license được rà soát.
- Cấu hình theo môi trường rõ ràng; secret không nằm trong artifact.
- Script triển khai và script dữ liệu đã được review.
- Tương thích phiên bản, schema, API và hệ thống liên quan đã được xác minh.
- Có backup/snapshot phù hợp và biết giới hạn khôi phục.
- Monitoring, alert, log và quyền hỗ trợ sẵn sàng.

### 8.2. Gate chất lượng và nghiệp vụ

- SIT đạt tiêu chí exit, bao gồm lỗi và tình huống tích hợp trọng yếu.
- UAT có chữ ký của chủ quy trình/đại diện được ủy quyền.
- Regression test cho chức năng hiện hữu bị ảnh hưởng đã chạy.
- Các test bảo mật, SoD, phân quyền và dữ liệu đã hoàn tất theo mức rủi ro.
- Dữ liệu migration và đối soát được xác nhận nếu release có thay đổi dữ liệu.
- Lỗi còn mở có mức độ, owner, hạn và quyết định chấp nhận theo thẩm quyền.
- Tài liệu người dùng, đào tạo, runbook và hỗ trợ đã sẵn sàng.

### 8.3. Gate vận hành

- Cửa sổ triển khai được xác nhận với đơn vị kinh doanh và bên thứ ba.
- Có Release Manager, technical lead, business lead, data lead và incident commander/đầu mối điều phối.
- Có danh sách liên hệ, escalation, lịch trực và quyền truy cập đúng phạm vi.
- Có kế hoạch truyền thông, freeze window, xử lý giao dịch đang mở.
- Có rollback/roll-forward plan, trigger và người có quyền quyết định.
- Có kế hoạch post-deployment validation, reconciliation và hypercare.

### 8.4. Điều kiện không được bỏ qua

Không nên phê duyệt release khi chưa biết chính xác package nào sẽ triển khai, test trọng yếu chưa có kết quả, không có người chịu trách nhiệm hoặc không có cách xử lý khi deployment thất bại. Với thay đổi ảnh hưởng tài chính, quyền nhạy cảm, dữ liệu hoặc hóa đơn, phải có người chuyên môn xác nhận; không dùng phê duyệt kỹ thuật thay cho phê duyệt nghiệp vụ.

## 9. Vai trò và thẩm quyền phê duyệt

### 9.1. RACI mẫu

Quy ước: A = chịu trách nhiệm cuối cùng cho đầu ra; R = thực hiện; C = tham vấn; I = được thông báo. Cần điều chỉnh theo điều lệ dự án và quy chế thay đổi của doanh nghiệp.

| Đầu ra | Sponsor/CAB | Change Owner | Release Manager | Technical Lead | Business/Data Owner | Operations |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Ghi nhận và làm rõ yêu cầu thay đổi | I | **A/R** | I | C | C | I |
| Phân tích tác động kỹ thuật | I | C | C | **A/R** | C | C |
| Xác nhận tác động nghiệp vụ/dữ liệu | I | C | I | C | **A/R** | C |
| Đóng gói và kiểm tra artifact | I | C | C | **A/R** | I | C |
| Xác nhận SIT/UAT | I | C | I | R | **A** | C |
| Phê duyệt release rủi ro cao | **A** | R | C | C | C | C |
| Điều phối deployment | I | I | **A/R** | R | C | R |
| Quyết định rollback trong cửa sổ release | **A** theo ngưỡng | C | R | C | C | R |
| Xác nhận ổn định và bàn giao BAU | I | C | R | C | C | **A/R** |

Với từng quyết định cụ thể phải xác định **một A duy nhất**. Ví dụ, CAB có thể phê duyệt release lớn, nhưng chủ dữ liệu vẫn chịu trách nhiệm xác nhận số liệu; release manager điều phối triển khai nhưng không tự ký UAT thay nghiệp vụ.

### 9.2. Change Advisory Board (CAB)

CAB là cơ chế tư vấn/phê duyệt thay đổi theo governance của tổ chức, không phải bắt buộc mọi dự án phải có một hội đồng cố định. Thành phần có thể gồm PMO, chủ quy trình, IT, kiến trúc, bảo mật, vận hành, kế toán và nhà cung cấp khi cần.

CAB nên tập trung vào:

- Thay đổi có rủi ro hoặc ảnh hưởng liên đơn vị.
- Xung đột lịch release và cửa sổ nghiệp vụ.
- Thay đổi baseline, phạm vi, chi phí hoặc cam kết dịch vụ.
- Rủi ro còn mở và biện pháp bù.
- Điều kiện Go/No-Go và quyết định ngoại lệ.

Không cần đưa mọi thay đổi nhỏ vào họp CAB nếu đã có quy trình standard change được phê duyệt trước.

## 10. Thiết kế rollback: bắt đầu từ tác động có thể không đảo ngược

Rollback không chỉ là “cài lại phiên bản cũ”. ERP có thể đã tạo giao dịch, thay schema, phát hành hóa đơn, gửi lệnh thanh toán, xuất hàng hoặc đồng bộ dữ liệu sang hệ thống khác. Khôi phục ứng dụng nhưng bỏ qua những tác động đó có thể làm hệ thống **chạy lại trên dữ liệu không tương thích hoặc mất giao dịch hợp lệ**.

### 10.1. Phân loại khả năng quay lui

| Thành phần thay đổi | Cách khôi phục có thể xem xét | Rủi ro cần đánh giá |
| --- | --- | --- |
| Ứng dụng/package | Redeploy artifact phiên bản trước hoặc chuyển traffic về phiên bản ổn định | Schema/config có còn tương thích không? |
| Cấu hình | Khôi phục snapshot/export cấu hình hoặc áp dụng config version trước | Có thay đổi nghiệp vụ đã phát sinh sau đó không? |
| Database schema | Migration ngược nếu đã thiết kế và kiểm thử; hoặc roll-forward | Có mất dữ liệu mới, khóa ngoại hoặc chuyển đổi không đảo được? |
| Master data | Khôi phục bản trước hoặc sửa có kiểm soát theo lịch sử | Có giao dịch mới tham chiếu mã đã đổi không? |
| Transactional data | Đảo/điều chỉnh theo chứng từ và chính sách | Không xóa bút toán/hóa đơn hợp lệ để quay về trạng thái giả định |
| Tích hợp/message queue | Dừng, cách ly, replay có kiểm soát hoặc đối soát | Gửi lại có tạo giao dịch trùng không? |
| Báo cáo/BI | Khôi phục model/version và refresh lại dữ liệu | Snapshot có khớp nguồn và thời điểm không? |
| Hạ tầng/identity | Khôi phục cấu hình, credential hoặc route theo kế hoạch | Có làm mất quyền, session hoặc truy cập khẩn cấp không? |

### 10.2. Ba chiến lược cần phân biệt

- **Rollback kỹ thuật:** đưa thành phần ứng dụng/cấu hình về phiên bản trước nếu dữ liệu và tương thích cho phép.
- **Data recovery:** khôi phục dữ liệu từ backup/snapshot hoặc point-in-time recovery theo quy trình được phê duyệt. Có thể làm mất các giao dịch phát sinh sau điểm khôi phục nếu không được bảo toàn riêng.
- **Business compensation / roll-forward:** giữ hệ thống hiện tại, sửa lỗi bằng phiên bản mới hoặc tạo chứng từ đối ứng để khắc phục tác động nghiệp vụ.

Với ERP, nhiều trường hợp **roll-forward hoặc bút toán/chứng từ bù trừ** an toàn hơn việc phục hồi toàn bộ database. Ví dụ, nếu đã phát hành hóa đơn hợp lệ hoặc ghi nhận thanh toán, không nên khôi phục database cũ chỉ để xóa hóa đơn/tiền; cần xử lý theo quy định và chứng từ hợp lệ.

### 10.3. Không giả định mọi migration đều có thể đảo ngược

Script thay đổi schema có thể xóa cột hoặc chuyển dữ liệu theo cách mất thông tin; việc tạo lại cột không khôi phục giá trị đã mất. Trước release cần phân loại:

- **Backward-compatible change:** phiên bản cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.
- **Forward-only migration:** chỉ có thể tiến lên, không có migration ngược an toàn.
- **Destructive migration:** xóa/thay đổi dữ liệu không thể khôi phục bằng thao tác ngược đơn giản.
- **Reversible migration:** có script ngược đã thử với dữ liệu tương đương và có kiểm soát.

Với thay đổi không thể đảo, cần chiến lược tương thích, backup, export dữ liệu, dual-write/read hoặc roll-forward đã được thử. Không ghi “rollback: redeploy bản cũ” nếu bản cũ không đọc được schema mới.

## 11. Cấu trúc rollback plan

### 11.1. Thông tin bắt buộc

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Scope | Release, module, pháp nhân, môi trường và thành phần bị ảnh hưởng |
| Baseline ổn định | Phiên bản ứng dụng, cấu hình, schema và endpoint trước release |
| Trigger | Điều kiện cụ thể khiến cần dừng hoặc quay lui |
| Decision deadline | Mốc cuối phải quyết định trước khi mất khả năng khôi phục an toàn |
| Decision authority | Ai được quyết định rollback/roll-forward theo mức rủi ro |
| Incident commander | Người điều phối, phân vai và truyền thông |
| Technical steps | Thứ tự dừng job, chuyển route, redeploy, khôi phục cấu hình |
| Data strategy | Snapshot, backup, point-in-time, reverse script, compensation hoặc reconciliation |
| Integration strategy | Dừng queue, lưu event, retry/replay, đối soát hai đầu |
| Business continuity | Cách tiếp tục giao dịch, biểu mẫu tạm và kiểm soát nhập lại |
| Validation | Smoke test, đối soát dữ liệu, kiểm tra quyền và xác nhận nghiệp vụ |
| Communication | Nhóm nhận thông báo, nội dung và kênh |
| Evidence | Log, thời gian, người thực hiện, phiên bản trước/sau và kết quả |

### 11.2. Trigger rollback/roll-forward

Trigger cần đo được, ví dụ:

- Tỷ lệ lỗi đăng nhập hoặc lỗi giao dịch vượt ngưỡng đã phê duyệt trong khoảng quan sát xác định.
- Lệnh thanh toán, hóa đơn hoặc bút toán bị tạo trùng.
- Số dư tồn kho, AR/AP hoặc sổ cái lệch vượt ngưỡng trọng yếu.
- Quyền truy cập chéo pháp nhân hoặc hành động trái quyền xảy ra.
- Tích hợp trọng yếu không thể phục hồi trong thời gian cho phép.
- Batch/close job không hoàn tất và có nguy cơ ảnh hưởng cut-off.
- Thời gian phản hồi hoặc tỷ lệ lỗi vượt ngưỡng SLA/SLO.

Không đặt trigger chung chung như “nếu hệ thống có vấn đề”. Mỗi trigger cần nguồn đo, người giám sát, khoảng thời gian, mức độ và hành động tương ứng.

### 11.3. Decision tree

~~~mermaid
flowchart TD
    A["Release triển khai"] --> B["Smoke test và giám sát"]
    B --> C{"Có vi phạm trigger trọng yếu?"}
    C -- "Không" --> D["Tiếp tục quan sát và đối soát"]
    D --> E{"Ổn định trong cửa sổ?"}
    E -- "Có" --> F["Chấp nhận release, bàn giao BAU"]
    E -- "Không" --> C
    C -- "Có" --> G["Dừng mở rộng tác động, bảo toàn log/giao dịch"]
    G --> H{"Có thể rollback an toàn và dữ liệu tương thích?"}
    H -- "Có" --> I["Thực hiện rollback đã phê duyệt"]
    H -- "Không" --> J["Chọn roll-forward / compensation / recovery"]
    I --> K["Kiểm chứng ứng dụng, dữ liệu, tích hợp và quyền"]
    J --> K
    K --> L{"Đạt tiêu chí phục hồi?"}
    L -- "Có" --> M["Thông báo trạng thái và tiếp tục vận hành có kiểm soát"]
    L -- "Không" --> N["Escalate, duy trì phương án liên tục và xử lý tiếp"]
~~~

## 12. Backup, restore và bảo toàn dữ liệu

### 12.1. Backup không tự động là rollback plan

Backup chỉ có giá trị khi biết:

- Backup loại gì: full, incremental, transaction log, snapshot hay export logic.
- Thời điểm và consistency point; có bao gồm database, file đính kèm, cấu hình, queue và secret reference không?
- RPO (Recovery Point Objective) và RTO (Recovery Time Objective) được phê duyệt là bao nhiêu?
- Ai được quyền restore và trong môi trường nào?
- Đã thử restore và kiểm tra tính toàn vẹn chưa?
- Giao dịch phát sinh sau backup được giữ, tái nhập hoặc đối soát như thế nào?

**RPO** là mức mất dữ liệu tối đa có thể chấp nhận tính theo thời gian; **RTO** là mục tiêu thời gian khôi phục dịch vụ. Hai chỉ số phải được thống nhất với chủ nghiệp vụ và năng lực thực tế của nền tảng, không chỉ ghi theo tài liệu nhà cung cấp.

### 12.2. Kiểm tra consistency

Một ERP có thể lưu database, file chứng từ, attachment, message queue, audit log và dữ liệu trên hệ thống tích hợp. Backup database tại một thời điểm nhưng file hoặc queue ở thời điểm khác có thể làm quan hệ chứng từ bị lệch. Kế hoạch cần xác định:

- Điểm dừng giao dịch hoặc cơ chế snapshot nhất quán.
- Các batch/job và queue cần pause, drain hoặc giữ lại.
- Mốc backup và thứ tự phục hồi các thành phần.
- Cách xử lý sự kiện đã gửi nhưng chưa nhận ACK.
- Cách đối chiếu số lượng và giá trị sau restore.

### 12.3. Khôi phục có thể làm mất giao dịch sau snapshot

Ví dụ giả định: backup lúc 22:00; sau đó đến 22:20 hệ thống đã nhận hàng, phát hành hóa đơn và nhận thanh toán. Nếu restore về 22:00, các giao dịch sau mốc có thể biến mất khỏi database, trong khi ngân hàng hoặc WMS vẫn giữ bản ghi. Do đó phải bảo toàn danh sách giao dịch sau snapshot, xác định nguồn sự thật và có phương án tái nhập/đối soát. Không thực hiện restore production nếu chưa có người có thẩm quyền, incident plan và xác nhận tác động.

## 13. Chiến lược dữ liệu khi phát hành ERP

### 13.1. Phân loại thay đổi dữ liệu

| Loại | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Master data | Thêm thuộc tính nhà cung cấp, chuẩn hóa mã hàng | Version, mapping, kiểm tra quan hệ và lịch sử |
| Transactional data | Cập nhật trạng thái chứng từ hoặc dữ liệu đang mở | Ghi log, khóa phạm vi, kiểm tra số lượng/giá trị |
| Schema | Thêm cột, đổi kiểu, xóa bảng | Migration script, compatibility, backup và kế hoạch ngược/tiến |
| Opening balance | Chuyển số dư đầu kỳ hoặc số dư bổ sung | Chủ dữ liệu/kế toán ký đối soát |
| Reference/config data | Tham số thuế, đơn vị, điều khoản, workflow | Export/version, phê duyệt và kiểm tra theo môi trường |
| Historical/archive | Chuyển dữ liệu lịch sử hoặc lưu trữ | Phạm vi truy cập, retention, kiểm tra truy vấn và bằng chứng |

### 13.2. Nguyên tắc migration script

- Có version, checksum, owner, điều kiện chạy và log kết quả.
- Có kiểm tra tiền điều kiện và post-condition.
- Chạy thử với bản sao dữ liệu phù hợp và đo thời gian/khối lượng.
- Hỗ trợ idempotency nếu script có thể được chạy lại; nếu không, có cơ chế khóa và phát hiện đã chạy.
- Ghi số bản ghi đọc, tạo, cập nhật, bỏ qua và lỗi.
- Có phương án reverse/compensation hoặc nêu rõ vì sao chỉ roll-forward.
- Không hard-code bí mật hoặc dữ liệu nhạy cảm.
- Chỉ chạy production theo change approval và cửa sổ được duyệt.

### 13.3. Đối soát sau migration

Tối thiểu cần so sánh:

1. **Số lượng bản ghi:** theo loại chứng từ, pháp nhân, trạng thái và nguồn.
2. **Giá trị:** tồn kho, AR/AP, số dư tài khoản và tổng theo tiền tệ.
3. **Quan hệ:** chứng từ gốc–điều chỉnh, đối tác, lô/serial, đơn vị tính và tham chiếu tích hợp.
4. **Trạng thái:** nháp, đã duyệt, đã giao/nhận, đã ghi sổ, đã thanh toán, đang tranh chấp.
5. **Quyền:** người dùng/role/scope sau chuyển đổi.

Một lần migration báo 100% success về mặt kỹ thuật chưa chứng minh dữ liệu nghiệp vụ đúng. Biên bản đối soát cần owner dữ liệu và kế toán xác nhận theo phạm vi.

## 14. Quy trình phê duyệt release

### Bước 1 – Đăng ký release candidate

Release Manager tạo Release ID, phạm vi, lịch dự kiến, danh sách change record, requirement và package version. Chốt người chịu trách nhiệm cho từng thành phần.

### Bước 2 – Kiểm tra tính toàn vẹn package

Xác minh build source, artifact, checksum/chữ ký, dependency, cấu hình, script và phiên bản. So sánh với package đã kiểm thử; không dùng file đã chỉnh tay sau UAT.

### Bước 3 – Thu thập bằng chứng test và sign-off

Tập hợp SIT, UAT, regression, security, migration, performance và các test theo rủi ro. Xác nhận lỗi còn mở, waiver và owner.

### Bước 4 – Rà soát readiness

Kiểm tra runbook, backup/restore, rollback/roll-forward, cửa sổ, nguồn lực, vendor, monitoring, hỗ trợ, giao dịch đang mở và thông báo.

### Bước 5 – Họp/luồng phê duyệt

Người có thẩm quyền xem xét rủi ro, tiêu chí, ngoại lệ, kế hoạch và điều kiện Go/No-Go. Ghi rõ **Approved, Rejected, Deferred hoặc Approved with conditions** cùng người quyết định.

### Bước 6 – Freeze package và lịch triển khai

Sau phê duyệt, cố định package version, manifest, checksum, lịch và người thực hiện. Thay đổi bất kỳ nội dung nào cần đánh giá lại phạm vi phê duyệt.

### Bước 7 – Thực hiện deployment

Release Manager điều phối; Technical Lead thực hiện các bước; Operations giám sát; Business Owner xác nhận giao dịch mẫu. Mọi bước ghi thời điểm, người làm, trạng thái và lỗi.

### Bước 8 – Post-release validation

Chạy smoke test, đối soát số liệu, kiểm tra quyền, tích hợp, batch và monitoring. Ghi kết quả, incident và quyết định tiếp tục/rollback/roll-forward.

### Bước 9 – Đóng release và bàn giao

Chỉ đóng khi tiêu chí ổn định đạt, tài liệu và release record đầy đủ, issue còn lại có owner và BAU tiếp nhận. Lưu baseline phiên bản production thực tế.

## 15. Cửa sổ triển khai và runbook cutover

### 15.1. Chuẩn bị trước cửa sổ

- Xác nhận change freeze và phạm vi giao dịch bị tạm dừng.
- Thông báo giờ bắt đầu/kết thúc, ảnh hưởng người dùng và kênh hỗ trợ.
- Xác minh người thực hiện, quyền production và người phê duyệt có mặt.
- Kiểm tra backup, restore point, phiên bản hiện tại, dung lượng và trạng thái queue.
- Chốt giao dịch đang mở, batch, thanh toán, hóa đơn, kho và kỳ kế toán.
- Xác nhận endpoint, certificate, feature flag và secret reference đúng môi trường.
- Kiểm tra checklist và tiêu chí abort.

### 15.2. Trong cửa sổ

Một runbook nên ghi rõ **thứ tự, người thực hiện, thời lượng dự kiến, điều kiện thành công và bằng chứng**:

1. Release Manager tuyên bố bắt đầu và ghi timestamp.
2. Operations bật change freeze/maintenance banner theo kế hoạch.
3. Các nhóm dừng hoặc drain batch/job/queue được chỉ định.
4. Tạo backup/snapshot theo quy trình đã thử và xác nhận kết quả.
5. Technical Lead triển khai package theo thứ tự dependency.
6. Chạy migration/configuration script, ghi log và số liệu.
7. Cập nhật endpoint/feature flag/route theo change record.
8. Chạy smoke test kỹ thuật và nghiệp vụ trọng yếu.
9. Đối soát dữ liệu, giao dịch và tích hợp; xác nhận quyền.
10. Business Owner/Operations xác nhận mở hệ thống hoặc kích hoạt quyết định dừng.
11. Release Manager công bố trạng thái và chuyển sang hypercare.

Không dùng runbook chỉ ghi “deploy xong” hoặc “kiểm tra OK”. Mỗi bước phải có kết quả quan sát và người xác nhận.

### 15.3. Tiêu chí abort

Abort là dừng quy trình triển khai trước khi mở lại giao dịch hoặc trước khi tiếp tục bước có nguy cơ. Trigger ví dụ:

- Package không đúng checksum/phiên bản đã phê duyệt.
- Migration thất bại hoặc số bản ghi/giá trị ngoài ngưỡng.
- Smoke test giao dịch trọng yếu thất bại.
- Quyền truy cập trái phép hoặc dữ liệu lộ chéo pháp nhân.
- Queue/batch không thể kiểm soát trạng thái hoặc có giao dịch trùng.
- Không còn đủ thời gian để hoàn tất xác minh trước khi kết thúc cửa sổ.

Abort không đồng nghĩa tự động restore. Release Manager/Incident Commander phải chuyển sang nhánh rollback hoặc roll-forward đã được phê duyệt, dựa trên trạng thái thực tế và rủi ro dữ liệu.

## 16. Ví dụ release: thay đổi đối chiếu hóa đơn theo lượng nhận

### 16.1. Bối cảnh giả định

Doanh nghiệp muốn phát hành thay đổi quy trình P2P: hóa đơn nhà cung cấp phải đối chiếu với lượng hàng đã nhận và được chấp nhận. Dung sai số lượng bằng **0**. Khi PO đặt 100 chiếc, kho nhận 60 chiếc thì hóa đơn 61 chiếc phải bị giữ hoặc chặn ghi sổ; hóa đơn 60 chiếc có thể đi tiếp theo workflow đã duyệt.

Release REL-ERP-2026.09 gồm:

- CFG-AP-022: cấu hình dung sai và trạng thái hold.
- ROLE-AP-04: quyền người nhập và người duyệt hóa đơn.
- INT-WMS-006: mapping trạng thái nhận hàng từ WMS.
- RPT-AP-013: báo cáo hóa đơn đang giữ và lý do.
- TC-P2P-034/035: nhận một phần và hóa đơn vượt lượng nhận.

### 16.2. Điều kiện phê duyệt

| Gate | Bằng chứng |
| --- | --- |
| Yêu cầu/thiết kế | FR-P2P-012 và BRL-P2P-006 được chủ quy trình/kế toán duyệt |
| Cấu hình | CFG-AP-022 export/version và so sánh với UAT |
| Tích hợp | INT-WMS-006 có log nhận 60, trạng thái QC và kiểm thử retry |
| SIT/UAT | TC-P2P-034/035 pass; người dùng thử tài khoản đúng role |
| Dữ liệu | Báo cáo PO–GR–Invoice đối soát 60 nhận, 40 còn mở |
| Rollback/recovery | Có phiên bản cấu hình trước, backup tham số, cách xử lý hóa đơn đã bị giữ và queue đang chờ |
| Vận hành | Runbook, cảnh báo hóa đơn hold, owner xử lý và đào tạo AP |

### 16.3. Tình huống release thất bại

Sau khi triển khai, nhóm phát hiện một số hóa đơn hợp lệ 60 chiếc bị giữ do mapping WMS gửi trạng thái “received” nhưng thiếu trạng thái “accepted”. Trước khi quyết định:

1. Dừng mở rộng rollout sang pháp nhân tiếp theo.
2. Bảo toàn log, danh sách hóa đơn bị hold, PO/GR và event ID.
3. Xác định có giao dịch nào bị ghi sai hay chỉ bị giữ; không tự xóa hold hàng loạt.
4. So sánh hai lựa chọn:
   - **Roll-forward:** sửa mapping và kiểm thử lại trên staging, sau đó phát hành hotfix có kiểm soát.
   - **Rollback cấu hình:** chỉ áp dụng nếu cấu hình trước tương thích với dữ liệu và không làm mất kiểm soát đã cam kết; cần có phương án giám sát thủ công tạm thời được phê duyệt.
5. Kế toán xác nhận danh sách hóa đơn được giải phóng; IT đối soát event; Release Manager ghi quyết định và thời điểm.
6. Sau khắc phục, chạy lại regression và test một giao dịch mới trước khi mở rollout.

Không thể kết luận rollback là lựa chọn an toàn hơn nếu đã có giao dịch được xử lý theo cấu hình mới. Quyết định phải căn cứ trạng thái dữ liệu và khả năng bảo toàn chứng từ.

## 17. Quản lý release khẩn cấp và hotfix

### 17.1. Điều kiện dùng emergency change

Emergency change có thể cần khi lỗi gây gián đoạn nghiêm trọng, sai lệch tài chính, lỗ hổng bảo mật hoặc rủi ro tuân thủ cần xử lý ngay. Hồ sơ tối thiểu vẫn phải ghi:

- Incident/defect liên quan và tác động.
- Phạm vi sửa, phiên bản/package và thành phần bị ảnh hưởng.
- Người đề xuất, người đánh giá, người có thẩm quyền phê duyệt khẩn cấp.
- Test tối thiểu phù hợp rủi ro và bằng chứng.
- Kế hoạch triển khai, rollback/roll-forward và giám sát.
- Thời điểm, người thực hiện, kết quả và thông báo.

### 17.2. Hậu kiểm bắt buộc

Sau hotfix cần:

1. Bổ sung change record đầy đủ nếu quy trình khẩn cấp cho phép ghi nhận sau triển khai.
2. Rà soát log, package, test và phê duyệt.
3. Chạy regression phù hợp và xác nhận nghiệp vụ.
4. Cập nhật RTM, release note, CMDB/inventory nếu có và tài liệu vận hành.
5. Phân tích nguyên nhân gốc và hành động ngăn tái diễn.
6. Kiểm tra quyền khẩn cấp đã được thu hồi.

Không dùng emergency change lặp lại như một lối đi mặc định vì sẽ làm mất khả năng dự báo và kiểm soát chất lượng.

## 18. Kiểm thử rollback và diễn tập phục hồi

Một kế hoạch quay lui chỉ đáng tin khi đã được thử trong môi trường đại diện. Tùy rủi ro, diễn tập có thể gồm:

- Triển khai package mới rồi quay về artifact cũ.
- Khôi phục cấu hình và kiểm tra tham số theo pháp nhân.
- Thử migration ngược trên bản sao dữ liệu đủ đại diện.
- Thử phục hồi database và file/attachment nhất quán.
- Kiểm tra giao dịch phát sinh sau snapshot và khả năng tái nhập/đối soát.
- Dừng và mở lại queue, kiểm tra event không bị mất hoặc xử lý trùng.
- Kiểm tra SSO, role, service account và quyền admin sau phục hồi.
- Đo RTO/RPO thực tế và so với mục tiêu được phê duyệt.

### 18.1. Bộ ca kiểm thử mẫu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| REL-T01 | Package sai checksum | Deployment bị chặn, có log và cảnh báo |
| REL-T02 | Thiếu phê duyệt business owner | Không cho mở gate production |
| REL-T03 | UAT pass nhưng artifact production khác package | Phát hiện sai khác, dừng triển khai |
| REL-T04 | Migration lỗi giữa chừng | Trạng thái và số bản ghi được xác định; chạy lại/khôi phục có kiểm soát |
| REL-T05 | Rollback ứng dụng khi schema đã thay đổi | Không redeploy bản cũ nếu không tương thích; dùng phương án đã duyệt |
| REL-T06 | Restore về snapshot cũ có giao dịch mới phát sinh | Có danh sách giao dịch, nguồn sự thật và kế hoạch tái nhập/đối soát |
| REL-T07 | WMS gửi lại event sau khi queue được mở | Không tạo giao dịch trùng |
| REL-T08 | Release làm role AP thay đổi ngoài dự kiến | Phát hiện qua test quyền và log; khôi phục policy |
| REL-T09 | Hotfix khẩn cấp | Có phê duyệt, test tối thiểu, log và hậu kiểm |
| REL-T10 | Roll-forward sau lỗi mapping | Phiên bản mới được kiểm thử, issue gốc và regression được đóng |

### 18.2. Tiêu chí đạt diễn tập

- Người thực hiện có thể làm theo runbook mà không cần suy đoán bước chưa ghi.
- Thời gian phục hồi nằm trong mục tiêu đã được duyệt hoặc sai lệch được báo cáo.
- Dữ liệu và chứng từ quan trọng không mất/nhân đôi ngoài mức chấp nhận.
- Tích hợp, quyền, báo cáo và batch được kiểm chứng sau phục hồi.
- Chủ nghiệp vụ xác nhận giao dịch trọng yếu; Operations xác nhận khả năng tiếp nhận.
- Các phát hiện diễn tập có owner, hạn và được xử lý trước release rủi ro cao.

## 19. Theo dõi sau release và đóng thay đổi

### 19.1. Hypercare và monitoring

Trong cửa sổ hypercare, theo dõi:

- Lỗi đăng nhập, quyền truy cập, session và tài khoản dịch vụ.
- Tỷ lệ lỗi API, queue backlog, retry và event trùng.
- Giao dịch mua/bán, nhập/xuất kho, hóa đơn, thanh toán và bút toán.
- Sai lệch tồn kho, AR/AP, sổ cái và báo cáo trọng yếu.
- Hiệu năng, batch, close job, cảnh báo hạ tầng và lỗi người dùng.
- Ticket, mức độ, thời gian phản hồi/khôi phục và xu hướng lỗi lặp.

Chỉ đóng release khi cửa sổ quan sát đạt tiêu chí, lỗi trọng yếu đã xử lý hoặc có quyết định ngoại lệ đúng thẩm quyền, dữ liệu đã đối soát và đội BAU nhận đủ hồ sơ.

### 19.2. Hồ sơ đóng release

- Release manifest và package/checksum đã triển khai.
- Danh sách change record, requirement và defect liên quan.
- Phê duyệt release, quyết định ngoại lệ và Go/No-Go.
- Deployment log: người, thời điểm, môi trường, phiên bản trước/sau.
- Kết quả smoke test, regression, reconciliation và monitoring.
- Incident/rollback/roll-forward record nếu có.
- Release note, tài liệu đào tạo, runbook và danh sách known issues.
- Biên bản bàn giao BAU, owner và SLA/OLA hỗ trợ.

## 20. Chỉ số quản trị phát hành

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Release success rate | Release đạt tiêu chí sau triển khai / tổng release | Đánh giá chất lượng phát hành, cần định nghĩa cửa sổ quan sát |
| Change failure rate | Tỷ lệ thay đổi gây incident, rollback hoặc hotfix | Theo dõi rủi ro thay đổi |
| Deployment frequency | Số lần triển khai trong kỳ | Chỉ có ý nghĩa cùng chất lượng và phạm vi |
| Lead time for change | Từ lúc change được duyệt/đưa vào thực hiện đến production | Nhìn điểm nghẽn phê duyệt, build và test |
| Mean time to restore (MTTR) | Thời gian trung bình từ sự cố đến phục hồi dịch vụ | Đo khả năng phản ứng và khôi phục |
| Unauthorized change count | Số thay đổi production không có record/phê duyệt hợp lệ | Theo dõi drift và kiểm soát |
| Rollback rehearsal pass rate | Số lần diễn tập đạt / tổng lần diễn tập | Đánh giá độ tin cậy của recovery plan |
| Post-release defect rate | Defect phát hiện sau release theo mức độ | Đánh giá chất lượng test và readiness |
| Traceability completeness | Thay đổi có đủ liên kết requirement–test–approval–deployment / tổng thay đổi | Đánh giá khả năng kiểm toán |

Không dùng số lần release cao làm mục tiêu độc lập. Một release nhỏ thường xuyên có thể tốt nếu kiểm soát, tự động hóa và chất lượng phù hợp; nhưng với ERP có giao dịch tài chính, dữ liệu và quy định, nhịp phát hành phải phù hợp khả năng kiểm chứng và cửa sổ nghiệp vụ.

## 21. Mẫu biểu dùng trong dự án

### 21.1. Mẫu Release Approval Record

| Trường | Nội dung cần ghi |
| --- | --- |
| Release ID/version | Mã và phiên bản chính xác |
| Scope | Module, pháp nhân, quy trình, môi trường |
| Change IDs / Requirement IDs | Các thay đổi và yêu cầu nguồn |
| Artifact/checksum | Package, script, config và checksum |
| Test evidence | SIT/UAT/regression/security/migration |
| Open defects | Mức độ, owner, hạn, quyết định |
| Data/Integration impact | Migration, queue, API, đối soát |
| Rollback/roll-forward | Trigger, bước, authority, RTO/RPO |
| Deployment window | Ngày/giờ, múi giờ, thời lượng |
| Readiness | Người trực, vendor, runbook, monitoring |
| Decision | Approved/Rejected/Deferred/Conditional |
| Approver/date | Người ký và thời điểm |

### 21.2. Mẫu Deployment Record

| Trường | Giá trị cần ghi |
| --- | --- |
| Deployment ID | DEPLOY-ERP-2026-091 |
| Release ID | REL-ERP-2026.09 |
| Môi trường | PROD |
| Người thực hiện | Release Manager/Technical Lead |
| Bắt đầu/kết thúc | Timestamp và múi giờ |
| Version trước/sau | Artifact/config/schema |
| Các bước thực hiện | Runbook step và trạng thái |
| Kết quả script | Số bản ghi, lỗi, log, checksum |
| Validation | Smoke test, quyền, tích hợp, đối soát |
| Incident/decision | Incident ID, rollback/roll-forward nếu có |
| Người xác nhận | Business Owner/Operations |

### 21.3. Mẫu Rollback Decision Record

| Trường | Nội dung |
| --- | --- |
| Incident/Release | Mã incident và release liên quan |
| Trigger | Chỉ số/điều kiện đã vượt ngưỡng |
| Current state | Phiên bản, dữ liệu và queue hiện tại |
| Impact | Pháp nhân, quy trình, giao dịch và giá trị ảnh hưởng |
| Options | Rollback, roll-forward, compensation, recovery |
| Data safety | Backup point, giao dịch sau snapshot, cách đối soát |
| Decision authority | Người có thẩm quyền và thời điểm |
| Action owner | Người thực hiện từng bước |
| Validation | Tiêu chí phục hồi và bằng chứng |
| Communication | Đơn vị nhận thông báo và trạng thái dịch vụ |
| Closure | Kết quả, issue còn lại, bài học và sign-off |

## 22. Bài tập thực hành

### 22.1. Đề bài

Một công ty phân phối chuẩn bị release thay đổi quy trình nhận hàng và hóa đơn:

- ERP hiện tại đang chạy production phiên bản 2.3.
- Release REL-2.4 thêm kiểm soát đối chiếu hóa đơn theo lượng đã nhận, cập nhật mapping WMS và bổ sung role AP Approver.
- SIT đã đạt; UAT đạt cho nhận hàng một phần và hóa đơn đúng lượng, nhưng test gửi lại event WMS sau timeout còn Blocked.
- Một lỗi báo cáo AP mức trung bình còn mở; chưa có người nhận và hạn xử lý.
- Package đã được build nhưng có một file cấu hình endpoint được chỉnh trực tiếp sau khi UAT ký.
- Backup database đã tạo, nhưng chưa có biên bản thử restore và chưa rõ file đính kèm có nằm trong backup hay không.
- Release Manager đề nghị triển khai trong cửa sổ cuối tuần vì lịch kinh doanh đang thuận lợi.

Yêu cầu:

1. Xác định các điều kiện chưa đạt và phân loại rủi ro.
2. Nêu vì sao package hiện tại chưa đủ điều kiện được coi là đúng package đã UAT.
3. Đề xuất hành động trước khi release được phê duyệt.
4. Xây dựng rollback/roll-forward plan ở mức khung, gồm trigger, authority và kiểm tra dữ liệu.
5. Liệt kê các liên kết change traceability bắt buộc.
6. Xác định test nào phải hoàn thành trước production và test nào có thể chuyển backlog nếu được chấp thuận.
7. Đưa ra quyết định Go/No-Go có điều kiện rõ ràng.

### 22.2. Gợi ý tự đối chiếu

- Event retry Blocked là khoảng trống ở tích hợp có nguy cơ tạo phiếu nhận trùng; cần xác định đây có phải giao dịch trọng yếu và chạy lại test idempotency trước khi mở luồng thật.
- Lỗi báo cáo AP cần owner, mức độ, ảnh hưởng đến quyết định nghiệp vụ và hạn xử lý; không thể để “mức trung bình” thay cho đánh giá tác động.
- Endpoint bị chỉnh sau UAT làm package/config production không còn khớp bản đã kiểm thử. Cần đưa thay đổi vào change record, version hóa, kiểm tra endpoint/credential và chạy lại test liên quan.
- Backup chưa có restore rehearsal và chưa rõ attachment coverage nên recovery readiness chưa được chứng minh. Cần xác minh phạm vi backup, consistency, RPO/RTO và cách khôi phục file/log/queue.
- Release approval cần manifest, checksum, test evidence, sign-off, runbook, rollback/roll-forward, cửa sổ và người trực.
- Nếu retry là kiểm soát bắt buộc, dữ liệu backup chưa bảo đảm hoặc endpoint chưa được xác minh, lựa chọn phù hợp là **No-Go/Deferred** cho đến khi các điều kiện trọng yếu đạt. Nếu issue báo cáo được đánh giá không trọng yếu, có thể đề nghị chấp nhận ngoại lệ với owner, hạn và biện pháp bù; phải có người có thẩm quyền ký.
- Chuỗi truy vết: Requirement → CR/change record → design/config/interface/role → package/build → SIT/UAT test run → approval → deployment record → post-release validation/BAU.

## 23. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Phê duyệt theo tên release mà không kiểm tra package | Production nhận artifact khác UAT | Dùng manifest, version và checksum |
| Cho rằng backup đồng nghĩa rollback được | Không biết khôi phục database, file và queue nhất quán | Diễn tập restore và đối soát |
| Redeploy bản cũ sau khi schema đã thay | Ứng dụng lỗi hoặc mất khả năng đọc dữ liệu | Kiểm tra compatibility; dùng roll-forward khi cần |
| Rollback database để xóa giao dịch sai | Mất giao dịch hợp lệ, lệch WMS/ngân hàng | Dùng reversal/compensation và đối soát |
| Bỏ test retry vì API trả thành công | Tạo chứng từ trùng sau timeout | Test idempotency và kết quả nghiệp vụ |
| Sửa endpoint sau UAT mà không chạy lại test | Production khác cấu hình đã nghiệm thu | Version hóa config và re-test |
| Người phát triển tự duyệt release | Thiếu kiểm soát độc lập | Tách developer, approver và deployer |
| Emergency change không hậu kiểm | Mất truy vết và lặp lỗi | Change record, regression và review sau sự cố |
| Đóng release ngay sau deploy | Không phát hiện lỗi batch, đối soát hoặc quyền | Cửa sổ quan sát và post-release validation |
| Chỉ ghi release note mà thiếu deployment record | Không biết thực tế đã chạy phiên bản nào | Lưu log deploy, người, thời gian và version |
| Chuyển issue sang BAU mà không có owner | Đội vận hành nhận rủi ro không rõ trách nhiệm | Bàn giao có chữ ký, hạn và SLA/OLA |

## 24. Checklist trước khi phê duyệt và đóng release

- [ ] Change record có ID, owner, nguồn yêu cầu, impact analysis và phân loại rủi ro.
- [ ] Release manifest xác định package, version, checksum, config, script và dependency.
- [ ] Package production giống package đã qua các bước kiểm thử hoặc có đánh giá lại thay đổi.
- [ ] SIT, UAT, regression và các test bảo mật/dữ liệu trọng yếu đạt tiêu chí.
- [ ] Lỗi còn mở có mức độ, owner, hạn và quyết định ngoại lệ hợp lệ.
- [ ] Business Owner, Data Owner, Security và Operations ký đúng phạm vi chuyên môn.
- [ ] Backup/snapshot có phạm vi, thời điểm, consistency, RPO/RTO và kết quả restore phù hợp.
- [ ] Rollback/roll-forward plan có trigger, decision deadline, authority, runbook và validation.
- [ ] Migration script được version hóa, thử chạy lại/khôi phục và có đối soát.
- [ ] Queue, batch, API, file attachment và hệ thống ngoài có cách bảo toàn/đối soát.
- [ ] Cửa sổ triển khai, freeze, người trực, vendor và truyền thông đã xác nhận.
- [ ] Deployment record ghi người, thời điểm, môi trường, phiên bản trước/sau và kết quả.
- [ ] Post-release validation gồm smoke test, dữ liệu, quyền, tích hợp và batch.
- [ ] Incident, rollback/roll-forward và quyết định ngoại lệ có hồ sơ đầy đủ.
- [ ] BAU nhận release note, runbook, known issues, owner và SLA/OLA.

**Nguyên tắc cần nhớ:** một release ERP chỉ nên đi vào production khi tổ chức biết rõ **đang phát hành phiên bản nào, thay đổi nào được duyệt, bằng chứng nào chứng minh đạt, ai chịu trách nhiệm và điều gì sẽ xảy ra nếu triển khai không thành công**. Rollback phải tính đến dữ liệu và giao dịch đã phát sinh; khi không thể quay lui an toàn, cần phương án roll-forward hoặc bù trừ có kiểm soát. Lưu vết xuyên suốt từ yêu cầu đến deployment và vận hành giúp doanh nghiệp kiểm toán được thay đổi, xử lý sự cố và duy trì hệ thống sau mỗi lần phát hành.
