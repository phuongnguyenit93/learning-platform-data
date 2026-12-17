# Thiết lập trung tâm năng lực hoặc nhóm quản trị ERP

## 1. Mục tiêu của bài học

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình và kiến trúc, tổ chức tích hợp và phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi, nghiệm thu rồi hỗ trợ vận hành. Sau go-live, ERP tiếp tục thay đổi theo chiến lược, quy trình, pháp nhân, quy định và nhu cầu kinh doanh. Nếu không có cơ chế quản trị lâu dài, cấu hình có thể phân mảnh, dữ liệu mất chuẩn, thay đổi thiếu kiểm soát và lợi ích kỳ vọng không được duy trì.

**Trung tâm năng lực ERP (ERP Center of Excellence – CoE)** là mô hình tổ chức tập hợp năng lực nghiệp vụ, công nghệ, dữ liệu và quản trị thay đổi để định hướng, duy trì và cải tiến nền tảng ERP. **Nhóm quản trị ERP (ERP governance group)** là nhóm có nhiệm vụ, quyền hạn và nhịp ra quyết định được xác định để quản lý các chuẩn, ưu tiên, rủi ro và thay đổi liên quan đến ERP. Tùy quy mô doanh nghiệp, nhóm quản trị có thể là một CoE đầy đủ hoặc một nhóm liên chức năng nhỏ.

Bài học thuộc chương **Giá trị sau triển khai**, tập trung vào:

- Xác định mục đích, phạm vi và mandate của CoE/nhóm quản trị ERP.
- Chọn mô hình tập trung, liên bang hoặc kết hợp.
- Thiết kế vai trò, năng lực, quyền quyết định và cơ chế phối hợp.
- Quản trị quy trình, kiến trúc, cấu hình, tích hợp, dữ liệu, bảo mật và thay đổi.
- Xây dựng danh mục dịch vụ và quy trình làm việc của CoE.
- Kết nối backlog cải tiến với lợi ích kinh doanh và ưu tiên đầu tư.
- Đo hiệu quả hoạt động, mức độ sử dụng ERP và lợi ích sau triển khai.
- Lập lộ trình trưởng thành và kế hoạch chuyển giao từ dự án sang vận hành.

Sau bài học, người học có thể:

1. Giải thích khi nào doanh nghiệp cần CoE hoặc nhóm quản trị ERP.
2. Chọn cấu trúc tổ chức phù hợp với quy mô và mức độ phân quyền.
3. Xác định vai trò process owner, product owner, architecture, data, security và service.
4. Viết charter với mandate, phạm vi, quyền hạn, nguồn lực và cơ chế báo cáo.
5. Thiết kế governance forum và luồng phê duyệt thay đổi.
6. Xây dựng service catalogue, backlog và bộ chỉ số theo dõi.
7. Liên kết hoạt động quản trị ERP với lợi ích và kết quả kinh doanh.

**Nguyên tắc:** CoE tồn tại để giúp doanh nghiệp vận hành và cải tiến ERP nhất quán, an toàn và tạo giá trị. CoE không nên trở thành một tầng phê duyệt mọi việc nhỏ, cũng không chỉ là nhóm IT xử lý ticket. Quyền quyết định phải đặt gần chủ sở hữu nghiệp vụ, dữ liệu và rủi ro tương ứng.

## 2. Vì sao cần CoE hoặc nhóm quản trị ERP?

Sau khi dự án kết thúc, các quyết định ERP vẫn tiếp tục phát sinh:

- Thêm pháp nhân, kho, nhà máy, sản phẩm hoặc kênh bán.
- Thay đổi quy trình, hạn mức phê duyệt và kiểm soát.
- Điều chỉnh cấu hình, báo cáo, workflow và extension.
- Tích hợp hệ thống mới hoặc thay API/định dạng dữ liệu.
- Thay đổi master data, mapping và quy tắc chất lượng.
- Cập nhật role, SoD, user và service account.
- Nâng cấp phiên bản, áp dụng patch hoặc chuyển nền tảng.
- Đào tạo nhân sự mới và hỗ trợ người dùng.
- Đánh giá lợi ích thực tế so với business case.

Nếu mỗi đơn vị tự thay đổi theo cách riêng, doanh nghiệp có thể gặp:

- Cùng một quy trình nhưng cấu hình khác nhau không có lý do rõ ràng.
- Customization tăng dần, làm khó nâng cấp và bảo trì.
- Báo cáo cùng tên nhưng công thức khác nhau.
- Dữ liệu khách hàng, nhà cung cấp, vật tư và tài khoản bị trùng hoặc sai chuẩn.
- Quyền truy cập vượt nhu cầu và xung đột SoD.
- Interface không có owner, lỗi lặp và đối soát không rõ trách nhiệm.
- Backlog thay đổi ưu tiên theo tiếng nói lớn nhất thay vì lợi ích/rủi ro.
- Không ai chịu trách nhiệm đo lợi ích sau go-live.

CoE tạo một năng lực liên tục để:

1. Duy trì chuẩn chung và nguyên tắc kiến trúc.
2. Bảo đảm quyết định thay đổi có owner, đánh giá tác động và bằng chứng.
3. Điều phối đầu tư và nguồn lực theo ưu tiên kinh doanh.
4. Phát triển chuyên môn nội bộ, giảm phụ thuộc vào một vài cá nhân hoặc vendor.
5. Theo dõi adoption, chất lượng dữ liệu, hiệu năng và lợi ích.
6. Tạo vòng phản hồi từ vận hành trở lại thiết kế và cải tiến.

## 3. CoE, governance group, PMO và IT support khác nhau thế nào?

Các nhóm này có thể phối hợp chặt chẽ, nhưng cần phân biệt mandate:

| Nhóm | Trách nhiệm chính | Câu hỏi họ trả lời |
| --- | --- | --- |
| **ERP CoE** | Duy trì năng lực, chuẩn, kiến trúc, quy trình và cải tiến ERP | ERP nên phát triển và được quản trị thế nào? |
| **ERP governance group** | Đưa ra/điều phối quyết định và giám sát chính sách ERP | Ai có quyền quyết định, theo tiêu chí nào? |
| **Project Management Office (PMO)** | Quản lý chương trình/dự án, tiến độ, ngân sách và phụ thuộc | Dự án có thực hiện đúng kế hoạch không? |
| **IT service desk** | Tiếp nhận và định tuyến incident/service request | Người dùng cần hỗ trợ gì ngay lúc này? |
| **Application support** | Vận hành, xử lý lỗi ứng dụng và triển khai thay đổi đã duyệt | Dịch vụ có hoạt động ổn định không? |
| **Process owner** | Chịu trách nhiệm hiệu quả và kiểm soát quy trình nghiệp vụ | Quy trình cần hoạt động ra sao? |
| **Data governance** | Quy tắc, ownership và chất lượng dữ liệu | Dữ liệu nào là chuẩn và ai chịu trách nhiệm? |

CoE có thể sở hữu một số năng lực support hoặc PMO trong tổ chức nhỏ, nhưng phải chỉ rõ vai trò nào đang được thực hiện. Không nên gọi mọi hoạt động ERP là CoE nếu thiếu mandate, quyền quyết định và trách nhiệm về chuẩn/cải tiến.

## 4. Xác định mandate và phạm vi CoE

Mandate là lý do tồn tại và quyền hạn được lãnh đạo trao cho CoE. Cần viết rõ trước khi tuyển người hoặc lập hội đồng.

### 4.1. Mục tiêu mandate

Một mandate có thể gồm:

- Bảo đảm ERP phù hợp chiến lược và mô hình vận hành doanh nghiệp.
- Duy trì process template và các nguyên tắc chuẩn hóa.
- Quản trị solution architecture, integration và extension.
- Thiết lập governance cho master data và dữ liệu giao dịch trọng yếu.
- Duy trì security model, role design và SoD.
- Quản lý demand, change, release và roadmap.
- Điều phối năng lực, đào tạo và knowledge management.
- Theo dõi service health, adoption và benefits realization.
- Quản lý quan hệ với nhà cung cấp và kế hoạch nâng cấp.

### 4.2. Phạm vi cần xác định

- Module ERP và hệ thống vệ tinh thuộc phạm vi.
- Pháp nhân, quốc gia, nhà máy, kho và đơn vị kinh doanh.
- Quy trình toàn doanh nghiệp và quy trình đặc thù địa phương.
- Môi trường production, non-production và sandbox.
- Dữ liệu/master data thuộc governance.
- Interface, API, middleware và reporting platform.
- Customization, extension và automation.
- Hợp đồng, license và vendor support.

### 4.3. Những việc không thuộc CoE

Phải ghi rõ ranh giới với các nhóm khác, ví dụ:

- Chủ sở hữu nghiệp vụ vẫn phê duyệt chính sách và chấp nhận rủi ro nghiệp vụ.
- Security/IAM vẫn thực thi quy trình cấp quyền theo policy.
- DBA/platform team vẫn vận hành hạ tầng theo service ownership.
- PMO vẫn quản lý dự án theo governance chương trình.
- Procurement/legal vẫn quản lý hợp đồng theo thẩm quyền.

CoE đặt chuẩn, tư vấn, điều phối và giám sát theo mandate; không tự động thay thế mọi chủ sở hữu hiện hữu.

## 5. Chọn mô hình tổ chức

Không có một mô hình CoE phù hợp cho mọi doanh nghiệp. Lựa chọn phụ thuộc số pháp nhân, độ phân tán địa lý, mức độ chuẩn hóa, quy mô ERP, nguồn lực và quyền tự chủ của đơn vị.

### 5.1. Mô hình tập trung (centralized)

Một nhóm trung tâm sở hữu phần lớn năng lực, chuẩn và quyết định ERP.

**Phù hợp khi:**

- Doanh nghiệp có ít pháp nhân hoặc quy trình tương đối đồng nhất.
- Cần chuẩn hóa mạnh và kiểm soát tập trung.
- Nguồn chuyên gia khan hiếm, cần dùng chung.
- Quyết định ERP cần một đầu mối rõ.

**Ưu điểm:** dễ duy trì chuẩn, hạn chế cấu hình phân mảnh, tập trung năng lực và ưu tiên đầu tư.

**Hạn chế:** có thể thành nút thắt, xa thực tế địa phương và chậm phản hồi nếu mọi yêu cầu đều phải qua trung tâm.

### 5.2. Mô hình liên bang (federated)

CoE trung tâm đặt nguyên tắc và chuẩn; các đơn vị/pháp nhân có nhóm ERP hoặc process/data steward tại chỗ.

**Phù hợp khi:**

- Doanh nghiệp nhiều quốc gia, nhà máy hoặc đơn vị có đặc thù.
- Có yêu cầu địa phương về thuế, pháp lý, vận hành.
- Đơn vị cần quyền chủ động trong phạm vi đã định.

**Ưu điểm:** gần nghiệp vụ, phản hồi nhanh và giữ được chuyên môn địa phương.

**Hạn chế:** cần governance mạnh để tránh mỗi đơn vị tạo một biến thể không kiểm soát.

### 5.3. Mô hình kết hợp (hybrid)

Trung tâm quản trị kiến trúc, dữ liệu lõi, bảo mật, nền tảng và process template; đơn vị địa phương quản lý triển khai trong guardrail được duyệt.

Mô hình này thường cân bằng giữa chuẩn hóa và linh hoạt, nhưng cần decision matrix rõ: quyết định nào ở trung tâm, quyết định nào ở đơn vị và quyết định nào cần cả hai.

### 5.4. So sánh mô hình

| Tiêu chí | Centralized | Federated | Hybrid |
| --- | --- | --- | --- |
| Chuẩn hóa toàn doanh nghiệp | Cao | Phụ thuộc governance | Cao ở lõi, linh hoạt ở địa phương |
| Tốc độ đáp ứng địa phương | Có thể chậm | Cao | Trung bình/cao |
| Chia sẻ chuyên gia | Tập trung | Phân tán | Kết hợp |
| Nguy cơ phân mảnh | Thấp hơn | Cao hơn | Kiểm soát qua guardrail |
| Yêu cầu phối hợp | Ít đầu mối | Nhiều đầu mối | Cần cơ chế hai tầng |
| Phù hợp | Quy mô nhỏ/chuẩn hóa cao | Tập đoàn phân tán | Nhiều pháp nhân, lõi chung |

## 6. Thiết kế cấu trúc và các năng lực cốt lõi

Một CoE trưởng thành thường bao gồm các năng lực sau. Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ; trách nhiệm vẫn cần tách rõ.

| Năng lực | Phạm vi |
| --- | --- |
| Business process governance | Process template, KPI, control và process owner network |
| Product/application management | Roadmap, release, backlog và lifecycle module |
| Enterprise/solution architecture | Nguyên tắc kiến trúc, integration, extension và technical debt |
| Functional excellence | Cấu hình, nghiệp vụ và chuẩn theo module |
| Data governance | Master data, ownership, quality, mapping và stewardship |
| Integration governance | API, interface contract, monitoring và lifecycle |
| Security and controls | Role, SoD, privileged access và audit |
| Service management | Incident, problem, change, release và service health |
| Change and adoption | Truyền thông, đào tạo, key user và adoption |
| Vendor and commercial management | Hợp đồng, license, SLA, roadmap nhà cung cấp |
| Benefits management | Baseline, target, benefit owner và realized value |

### 6.1. Cấu trúc minh họa

~~~mermaid
flowchart TD
    A["Executive sponsor / Steering committee"] --> B["ERP governance board"]
    B --> C["ERP CoE lead"]
    C --> D["Process & functional excellence"]
    C --> E["Architecture & integration"]
    C --> F["Data governance"]
    C --> G["Security & controls"]
    C --> H["Service, release & operations"]
    C --> I["Change, training & adoption"]
    C --> J["Benefits & portfolio"]
    D --> K["Process owners / local key users"]
    F --> L["Data owners / stewards"]
    H --> M["Service desk / application support"]
~~~

Sơ đồ là ví dụ tổ chức, không phải yêu cầu phải tạo đủ từng phòng ban. Cấu trúc thực tế phải phù hợp quy mô và phân công hiện có.

## 7. Vai trò và trách nhiệm chính

### 7.1. Executive sponsor

- Trao mandate và bảo trợ nguồn lực.
- Giải quyết xung đột ưu tiên liên đơn vị.
- Phê duyệt định hướng và đầu tư theo thẩm quyền.
- Yêu cầu báo cáo lợi ích và rủi ro.

### 7.2. ERP governance board

- Duyệt chính sách, nguyên tắc và roadmap ERP.
- Ưu tiên demand có ảnh hưởng nhiều đơn vị.
- Quyết định ngoại lệ kiến trúc/chuẩn theo thẩm quyền.
- Theo dõi rủi ro, technical debt và benefits.

### 7.3. CoE lead

- Điều hành hoạt động và năng lực CoE.
- Duy trì service catalogue, backlog và governance calendar.
- Điều phối resource/capacity và báo cáo.
- Bảo đảm quyết định được thực thi và có hồ sơ.

### 7.4. Process owner

- Sở hữu quy trình đầu-cuối và KPI.
- Phê duyệt process template, control và ngoại lệ nghiệp vụ.
- Xác nhận tác động của change.
- Chịu trách nhiệm adoption và lợi ích quy trình.

### 7.5. Product/application owner

- Quản lý roadmap module và backlog sản phẩm.
- Phối hợp functional/technical team.
- Theo dõi lifecycle, release và vendor roadmap.
- Bảo đảm yêu cầu được chuyển thành thay đổi có thể kiểm thử.

### 7.6. Solution architect và integration lead

- Duy trì kiến trúc mục tiêu và nguyên tắc tích hợp.
- Review thiết kế, API, data flow và extension.
- Quản lý architecture decision record.
- Đánh giá technical debt, scalability và upgrade impact.

### 7.7. Data owner và data steward

- Data owner chịu trách nhiệm định nghĩa và chất lượng dữ liệu trong miền.
- Data steward quản lý quy tắc, kiểm tra và xử lý vấn đề thường ngày.
- Phê duyệt chuẩn mã, mapping, duplicate handling và data change theo quyền.

### 7.8. Security/IAM owner

- Duy trì role model, SoD và access review.
- Phê duyệt/giám sát quyền đặc biệt.
- Đảm bảo audit, identity và control phù hợp.

### 7.9. Service/release manager

- Điều phối incident, problem, change và release.
- Duy trì service health, SLA/SLO và runbook.
- Quản lý lịch release, rollback và communication.

### 7.10. Change/adoption lead

- Quản lý stakeholder, truyền thông và đào tạo.
- Duy trì mạng lưới key user.
- Đo mức sử dụng, năng lực và adoption.

### 7.11. Benefits owner

- Định nghĩa baseline, target và cách đo lợi ích.
- Theo dõi kết quả thực tế sau go-live.
- Phối hợp Finance/process owner xác nhận realized benefits.
- Đề xuất corrective action nếu lợi ích không đạt.

## 8. Quyền quyết định và nguyên tắc phân quyền

CoE cần authority rõ để điều phối nhưng không nên tập trung mọi quyết định vào một người.

### 8.1. Các loại quyết định

- **Enterprise-wide:** chuẩn quy trình lõi, kiến trúc, dữ liệu dùng chung, security baseline.
- **Domain:** quy tắc của Finance, Procurement, Sales, Inventory hoặc Manufacturing.
- **Local:** cấu hình/biến thể địa phương trong guardrail được phê duyệt.
- **Operational:** incident, job schedule, release và capacity theo runbook.
- **Investment:** ưu tiên roadmap, license và nguồn lực.

### 8.2. Decision matrix minh họa

| Quyết định | Đề xuất | Review | Phê duyệt |
| --- | --- | --- | --- |
| Thay đổi process template toàn công ty | Process owner | CoE/Architecture/Control | Governance board |
| Biến thể quy trình địa phương | Local process owner | CoE và domain owner | Theo delegation matrix |
| Thêm interface mới | Business owner/solution team | Integration/Architecture/Security | Architecture board hoặc delegate |
| Thay đổi master data chuẩn | Data steward | Data owner | Data owner theo policy |
| Cấp quyền thông thường | Manager/requester | IAM/SoD control | Approver theo access policy |
| Quyền đặc quyền | System owner | Security/risk | Authority được chỉ định |
| Release production | Application/release team | CAB/operations/business | Change authority |
| Ưu tiên đầu tư lớn | CoE/product owner | Finance/PMO | Sponsor/steering |

Decision matrix phải phù hợp với delegation of authority, hợp đồng và chính sách nội bộ.

### 8.3. Segregation of duties

Người đề xuất thay đổi không mặc nhiên tự duyệt, tự triển khai và tự xác nhận kết quả. Với thay đổi rủi ro cao, tách người build, approver, deployer và verifier theo policy.

## 9. ERP CoE charter

Charter là tài liệu nền tảng xác định lý do tồn tại, phạm vi, quyền hạn và cách CoE hoạt động.

Một charter nên có:

- Purpose và strategic alignment.
- Mandate và scope.
- Các nguyên tắc vận hành.
- Dịch vụ CoE cung cấp.
- Cấu trúc, vai trò và năng lực.
- Decision rights và escalation.
- Governance forum/cadence.
- Funding và resource model.
- KPI/benefits reporting.
- Quan hệ với PMO, IT, process owner và vendor.
- Ranh giới trách nhiệm và những việc ngoài phạm vi.
- Ngày hiệu lực, sponsor và lịch review.

Không nên bắt đầu CoE chỉ bằng sơ đồ tổ chức mà không có charter và mandate được sponsor phê duyệt.

## 10. Danh mục dịch vụ của CoE

Service catalogue làm rõ người dùng/đơn vị có thể yêu cầu CoE hỗ trợ điều gì, đầu vào cần có và kết quả nhận được.

| Dịch vụ | Đầu vào | Kết quả |
| --- | --- | --- |
| Process governance | Change/request, KPI, process issue | Quyết định process, standard hoặc exception |
| Solution/architecture review | Business case, design, interface | Architecture decision và điều kiện |
| Functional advisory | Requirement, defect, enhancement | Đề xuất cấu hình/giải pháp |
| Data governance | Data change, quality issue | Rule, approval, cleansing action |
| Integration governance | Interface request, incident | Contract, design approval, owner |
| Security/role governance | Access/change request | Role review, SoD assessment |
| Release/change governance | Change package, test evidence | Change decision và release calendar |
| Adoption/training | User impact, feedback | Training, job aid, adoption plan |
| Vendor management | Case, renewal, roadmap | Vendor action, SLA review |
| Benefits tracking | Baseline, KPI, actual result | Benefit report và corrective action |

Mỗi dịch vụ nên có owner, kênh tiếp nhận, thời gian phản hồi mục tiêu, biểu mẫu đầu vào và điều kiện hoàn tất.

## 11. Quy trình demand và quản lý backlog

Yêu cầu mới cần được đánh giá thống nhất thay vì đi thẳng tới nhóm kỹ thuật.

### 11.1. Các bước

1. Tiếp nhận demand từ business, IT, audit hoặc vendor.
2. Kiểm tra tính đầy đủ và xác định business owner.
3. Phân loại: incident/problem, regulatory, mandatory, enhancement hoặc project.
4. Đánh giá lợi ích, chi phí, rủi ro, urgency và dependency.
5. Kiểm tra fit với process template và architecture.
6. Xác định phương án standard/configure/extend/integrate/process change.
7. Xếp ưu tiên và capacity.
8. Phê duyệt, từ chối hoặc yêu cầu thêm thông tin.
9. Đưa vào roadmap/backlog và theo dõi đến khi nghiệm thu.

### 11.2. Tiêu chí ưu tiên

- Giá trị/lợi ích kinh doanh.
- Tuân thủ pháp lý và kiểm soát.
- Rủi ro nếu không làm.
- Số đơn vị/người dùng bị ảnh hưởng.
- Tính cấp thiết và deadline.
- Chi phí triển khai và vận hành.
- Độ phức tạp và technical debt.
- Phụ thuộc và năng lực sẵn có.

Không ưu tiên chỉ dựa trên số lượng người yêu cầu hoặc chức vụ của người gửi.

## 12. Quản trị quy trình nghiệp vụ

CoE duy trì process template và nguyên tắc end-to-end:

- Process owner và KPI rõ.
- Quy trình hiện tại/to-be được lưu version.
- Điểm kiểm soát và segregation được xác định.
- Các biến thể địa phương có lý do và owner.
- Exception được phê duyệt và có ngày review.
- Change đánh giá tác động liên phòng ban.
- Process performance được theo dõi sau go-live.

Ví dụ, thay đổi approval trong Procure-to-Pay có thể ảnh hưởng requester, buyer, approver, warehouse, AP và Finance. CoE cần điều phối review toàn chuỗi, không chỉ cấu hình một workflow.

## 13. Quản trị kiến trúc, cấu hình và technical debt

### 13.1. Architecture principles

- Ưu tiên khả năng chuẩn của ERP khi phù hợp.
- Giảm custom code không tạo giá trị đủ lớn.
- Tích hợp theo chuẩn API/event/interface được duyệt.
- Xác định system of record và data ownership.
- Thiết kế logging, monitoring, retry và reconciliation.
- Đảm bảo scalability, availability, recovery và security.
- Giữ khả năng nâng cấp và hỗ trợ của nhà cung cấp.

### 13.2. Configuration governance

Mọi cấu hình quan trọng cần:

- Owner và mục đích.
- Requirement/process reference.
- Môi trường và version.
- Approval/change record.
- Test evidence.
- Deployment/rollback evidence.
- Người xác nhận sau triển khai.

### 13.3. Technical debt register

Ghi nhận customizations, workaround, unsupported components, duplicate integrations, manual reconciliations và cấu hình khó nâng cấp.

Mỗi mục cần mô tả tác động, rủi ro, chi phí duy trì, owner, phương án giảm nợ và thời hạn xem xét. Không phải mọi customization đều xấu; cần đánh giá giá trị so với chi phí vòng đời.

## 14. Quản trị dữ liệu và master data

CoE phối hợp với data governance để duy trì dữ liệu tin cậy.

### 14.1. Data ownership

- Mỗi miền dữ liệu có data owner.
- Có data steward và quy trình tạo/sửa/duyệt.
- Có source of truth và quy tắc đồng bộ.
- Có data dictionary, naming, code set và validation rule.
- Có quy trình duplicate detection và remediation.

### 14.2. Data quality dimensions

- Completeness.
- Accuracy.
- Consistency.
- Uniqueness.
- Validity.
- Timeliness.

### 14.3. Theo dõi sau go-live

Đo tỷ lệ record thiếu trường, duplicate, invalid code, orphan reference và lỗi interface. Theo dõi theo source, pháp nhân, owner và thời gian. Dùng trend để xác định quy trình tạo lỗi thay vì chỉ sửa từng record.

### 14.4. Quyền sửa dữ liệu

CoE không tự động được quyền sửa master data production. Data owner/steward xử lý theo workflow, approval và audit trail đã duyệt.

## 15. Quản trị tích hợp và hệ thống vệ tinh

CoE duy trì danh mục tích hợp:

- Interface ID và business purpose.
- Source/target và system owner.
- API/schema/version.
- Data classification và security.
- Frequency/latency expectation.
- Retry/idempotency/deduplication.
- Error handling và dead-letter.
- Monitoring, reconciliation và support route.
- Vendor/partner dependency.
- Deprecation/retirement plan.

Thay đổi interface cần đánh giá tác động hai chiều, contract compatibility, data mapping, test evidence và khả năng rollback. Không để interface production không có owner hoặc không có cách đối soát.

## 16. Quản trị bảo mật, quyền và kiểm soát

CoE phối hợp Security/IAM, Internal Control và process owner để:

- Duy trì role catalogue và role-to-job mapping.
- Kiểm tra SoD và xung đột quyền.
- Quản lý privileged/service accounts.
- Review quyền định kỳ và khi thay đổi nhân sự.
- Theo dõi access exception và thời hạn.
- Kiểm tra audit trail và logging.
- Đánh giá tác động bảo mật trong change/release.
- Phối hợp xử lý access incident và audit finding.

Người dùng chỉ được cấp quyền theo công việc và phê duyệt. CoE không được biến vai trò quản trị thành quyền truy cập không giới hạn.

## 17. Quản trị change, release và nâng cấp

CoE giúp bảo đảm mọi thay đổi ERP được đánh giá theo cùng một nguyên tắc, có kiểm thử và có kế hoạch vận hành.

### 17.1. Change lifecycle

1. Ghi nhận yêu cầu và business owner.
2. Phân loại incident fix, standard change, normal change, emergency change hoặc project.
3. Đánh giá lợi ích, rủi ro, phạm vi và phụ thuộc.
4. Review process, architecture, data, security và integration impact.
5. Ước lượng effort, cost và capacity.
6. Phê duyệt theo change authority.
7. Build/configure và kiểm thử.
8. Lập release plan, communication và rollback.
9. Triển khai theo cửa sổ được duyệt.
10. Xác minh, cập nhật tài liệu và đóng change.

### 17.2. Release calendar

Lịch release cần tính đến:

- Chu kỳ chốt sổ và payment cut-off.
- Mùa cao điểm bán hàng/sản xuất.
- Lịch maintenance của đối tác.
- Thay đổi pháp lý hoặc thuế.
- Phụ thuộc giữa module và interface.
- Khả năng kiểm thử và hỗ trợ sau release.

Không triển khai nhiều thay đổi xung đột trong cùng cửa sổ nếu không có kế hoạch kiểm soát.

### 17.3. Upgrade roadmap

Theo dõi phiên bản ERP, ngày hết hỗ trợ, compatibility, custom code, interface, database, security patch và license. Đánh giá sớm tác động nâng cấp để tránh dồn rủi ro vào cuối vòng đời.

## 18. Quản trị dịch vụ và vận hành

CoE phối hợp service owner để duy trì chất lượng dịch vụ:

- Incident và major incident management.
- Problem management và root-cause analysis.
- Service request và access request.
- Change/release management.
- Batch/interface monitoring.
- Capacity/performance management.
- Backup/restore/DR.
- Service level review.
- Known error và knowledge base.

### 18.1. Phân biệt trách nhiệm

CoE thường xác định chuẩn, ưu tiên cải tiến và giám sát vấn đề xuyên module. Service desk và application support xử lý vận hành theo SLA/runbook. Process owner quyết định tác động nghiệp vụ. Security/IAM xử lý quyền theo policy.

### 18.2. Service review

Review định kỳ nên xem:

- SLO/SLA và xu hướng incident.
- Top recurring problem.
- Batch/interface failure và reconciliation gap.
- Capacity/performance trend.
- Change success/failure rate.
- Open risk, technical debt và vendor issue.
- Tác động tới KPI quy trình.

Không chỉ báo cáo số lượng ticket; cần chỉ ra nguyên nhân và hành động giảm sự cố lặp.

## 19. Quản lý nhà cung cấp và hệ sinh thái

ERP phụ thuộc vào vendor phần mềm, implementation partner, cloud/platform provider và đối tác tích hợp.

CoE phối hợp Procurement/Legal/IT để:

- Duy trì danh mục hợp đồng, license và support entitlement.
- Theo dõi SLA, service credit và escalation path.
- Review ticket mở, thời gian phản hồi và chất lượng fix.
- Theo dõi product roadmap, patch và end-of-support.
- Đánh giá release note và security advisory.
- Quản lý partner access và dữ liệu được chia sẻ.
- Kiểm tra deliverable và nghĩa vụ chuyển giao.
- Đánh giá vendor dependency và khả năng thay thế.

### 19.1. Vendor performance review

Có thể theo dõi:

- SLA attainment.
- MTTA/MTTR của case theo severity.
- Tỷ lệ lỗi tái diễn sau fix.
- Chất lượng root-cause analysis.
- Tỷ lệ change/release thành công.
- Chất lượng tài liệu và knowledge transfer.
- Chi phí license/support so với usage.

Không đánh giá vendor chỉ dựa trên số ticket đóng; cần xem chất lượng khắc phục và tác động kinh doanh.

## 20. Năng lực con người, đào tạo và quản lý tri thức

CoE phải giữ tri thức trong doanh nghiệp, tránh phụ thuộc vào một chuyên gia hoặc đối tác.

### 20.1. Competency matrix

Xác định năng lực cần có theo vai trò:

- ERP functional theo module.
- Process design và control.
- Architecture và integration.
- Data governance và reconciliation.
- Security/IAM/SoD.
- Application/service operations.
- Testing và release.
- Change management, training và adoption.
- Vendor/commercial management.
- Benefits analysis và reporting.

### 20.2. Phát triển năng lực

- Đào tạo nội bộ và chứng nhận theo vai trò.
- Train-the-trainer và mạng lưới key user.
- Pairing với vendor/partner.
- Luân chuyển kiến thức giữa các pháp nhân.
- Thực hành incident/release/DR.
- Kế hoạch backup cho vai trò trọng yếu.

### 20.3. Knowledge management

Duy trì SOP, process map, configuration catalogue, architecture decision record, interface specification, runbook, known issue, FAQ và release note. Mỗi tài liệu cần owner, version, ngày review và nơi lưu chính thức.

## 21. Liên kết CoE với hiện thực hóa lợi ích

CoE không chỉ bảo đảm ERP ổn định; CoE còn giúp doanh nghiệp đạt được lợi ích đã cam kết trong business case.

### 21.1. Benefit register

Mỗi lợi ích cần:

- Benefit ID và mô tả.
- Business case/source.
- Baseline trước triển khai.
- Target và thời hạn đạt.
- Công thức đo và nguồn dữ liệu.
- Benefit owner.
- Đơn vị đo và tần suất báo cáo.
- Giả định/phụ thuộc.
- Actual result.
- Trạng thái và corrective action.

### 21.2. Ví dụ nhóm lợi ích

| Nhóm | Ví dụ lợi ích | Chỉ số |
| --- | --- | --- |
| Finance | Rút ngắn thời gian đóng sổ | Số ngày từ period end đến close |
| Procurement | Tăng tỷ lệ mua theo hợp đồng | Tỷ lệ spend under contract |
| Inventory | Giảm tồn kho chậm luân chuyển | Giá trị/tuổi tồn kho |
| Warehouse | Tăng độ chính xác tồn kho | Tỷ lệ khớp kiểm kê |
| Sales | Rút ngắn order-to-cash | Thời gian từ SO đến thu tiền |
| Operations | Giảm xử lý thủ công | Giờ công/manual touchpoint |
| Data | Nâng chất lượng master data | Duplicate/completeness/error rate |
| IT | Giảm custom và chi phí duy trì | Customization count/cost of change |

### 21.3. Phân biệt output, outcome và benefit

- **Output:** hệ thống hoặc chức năng đã được triển khai.
- **Outcome:** hành vi/quy trình thay đổi nhờ hệ thống.
- **Benefit:** giá trị đo được từ outcome, ví dụ giảm chi phí, thời gian hoặc rủi ro.

Go-live là output. Tỷ lệ người dùng xử lý đơn trên ERP là adoption/outcome. Giảm thời gian xử lý đơn và chi phí vận hành là benefit nếu có baseline và cách đo đáng tin.

### 21.4. Attribution và giả định

Không mặc nhiên quy toàn bộ cải thiện cho ERP. Kết quả có thể bị ảnh hưởng bởi sản lượng, giá thị trường, thay đổi nhân sự, chính sách hoặc chương trình cải tiến khác. CoE phối hợp Finance/process owner xác định cách so sánh, điều chỉnh và ghi rõ giả định.

## 22. KPI đánh giá hoạt động CoE

Không dùng số lượng cuộc họp hoặc số tài liệu tạo ra làm thước đo duy nhất. KPI cần phản ánh chất lượng governance, dịch vụ và giá trị.

| Nhóm | KPI tham khảo | Ý nghĩa |
| --- | --- | --- |
| Governance | Tỷ lệ decision đúng SLA | Tốc độ và kỷ luật ra quyết định |
| Process | Process compliance / cycle time | Mức chuẩn hóa và hiệu quả quy trình |
| Architecture | Tỷ lệ change theo standard pattern | Mức tuân thủ kiến trúc |
| Technical debt | Backlog và tuổi technical debt | Rủi ro vòng đời |
| Data | Data quality score | Chất lượng dữ liệu |
| Integration | Interface success/reconciliation rate | Độ tin cậy trao đổi dữ liệu |
| Security | Access review completion / SoD exception age | Hiệu quả kiểm soát |
| Service | SLO attainment / recurring incident rate | Chất lượng vận hành |
| Change | Change success rate / emergency change rate | Chất lượng release |
| Adoption | Active usage / task completion / training coverage | Mức sử dụng hiệu quả |
| Benefits | Realized benefit vs target | Giá trị sau triển khai |
| Vendor | SLA attainment / fix recurrence | Chất lượng nhà cung cấp |

### 22.1. Định nghĩa KPI

Mỗi KPI phải có:

- Tên, mục đích và owner.
- Công thức và đơn vị.
- Nguồn dữ liệu.
- Baseline và target.
- Tần suất đo.
- Phạm vi và phân đoạn.
- Ngưỡng cảnh báo.
- Hành động khi không đạt.

Không chọn target chỉ để báo cáo đẹp. Target phải có căn cứ và được owner chấp nhận.

## 23. Funding và mô hình nguồn lực

CoE cần nguồn lực đủ để duy trì năng lực sau khi dự án kết thúc.

### 23.1. Các mô hình funding

- **Central budget:** ngân sách tập trung cho nền tảng và chuẩn chung.
- **Business/domain contribution:** đơn vị đóng góp theo nhu cầu hoặc phạm vi sử dụng.
- **Hybrid:** nền tảng lõi được tài trợ tập trung, cải tiến đặc thù do đơn vị tài trợ.

### 23.2. Thành phần chi phí

- Nhân sự và đào tạo.
- License/subscription.
- Vendor support.
- Hạ tầng/cloud và monitoring.
- Nâng cấp, patch và security.
- Tích hợp và cải tiến.
- Kiểm thử, môi trường và data management.
- Change/adoption và truyền thông.

### 23.3. Nguyên tắc phân bổ

Minh bạch phần chi phí chung và phần chi phí do đơn vị yêu cầu. Không để các đơn vị né governance bằng cách tự xây dựng giải pháp ngoài ERP chỉ vì không thấy chi phí nền tảng.

## 24. Governance forum và nhịp hoạt động

| Diễn đàn | Tần suất tham khảo | Nội dung |
| --- | --- | --- |
| ERP governance board | Hằng tháng/quý | Chiến lược, ưu tiên, rủi ro, đầu tư và exception |
| Architecture review board | Theo demand/release | Kiến trúc, integration, extension và technical debt |
| Process owner council | Hằng tháng | Quy trình, KPI, control và biến thể |
| Data governance council | Hằng tháng | Data quality, master data và ownership |
| Change advisory board (CAB) | Theo lịch release | Change risk, deployment và rollback |
| Service review | Hằng tuần/tháng | Incident, SLO, capacity và vendor |
| Benefits review | Hằng quý hoặc theo business case | Baseline, actual, target và corrective action |
| CoE operations meeting | Hằng tuần | Backlog, resource, action và dependency |

Tần suất là ví dụ. Forum phải có agenda, decision rights, quorum phù hợp, minutes, action owner và due date.

## 25. Lộ trình thành lập và trưởng thành CoE

Không nhất thiết phải thành lập một bộ phận lớn ngay sau go-live. Có thể xây dựng năng lực theo từng giai đoạn.

### 25.1. Giai đoạn 1 – Establish

- Xác định sponsor, mandate và charter.
- Lập inventory ERP, process owner và system owner.
- Xác định các rủi ro vận hành lớn nhất.
- Thành lập governance forum tối thiểu.
- Chốt demand/change intake và decision log.

### 25.2. Giai đoạn 2 – Stabilize

- Chuẩn hóa incident/problem/change/release.
- Duy trì service map, runbook và knowledge base.
- Thiết lập role/data/integration governance.
- Theo dõi recurring issues và service KPI.
- Xác nhận BAU ownership.

### 25.3. Giai đoạn 3 – Standardize

- Xây process template và architecture principles.
- Chuẩn hóa service catalogue và competency matrix.
- Thiết lập RTM/change evidence cho cải tiến.
- Xây data quality dashboard và technical debt register.
- Kết nối backlog với roadmap và ngân sách.

### 25.4. Giai đoạn 4 – Optimize

- Theo dõi benefits realization theo baseline.
- Tối ưu quy trình dựa trên dữ liệu.
- Tự động hóa kiểm soát và monitoring.
- Tối ưu license, vendor và capacity.
- Lập kế hoạch nâng cấp và loại bỏ custom không còn giá trị.

### 25.5. Maturity model tham khảo

| Mức | Đặc điểm |
| --- | --- |
| 1. Ad hoc | Quyết định phân tán, phụ thuộc cá nhân, tài liệu thiếu |
| 2. Repeatable | Có nhóm phụ trách và quy trình cơ bản |
| 3. Defined | Charter, role, process, service catalogue và KPI rõ |
| 4. Measured | Quyết định dựa trên dữ liệu, benefits và risk được đo |
| 5. Optimized | Cải tiến liên tục, tự động hóa và quản trị chủ động |

Không đánh giá trưởng thành chỉ bằng số lượng quy trình/tài liệu. Cần xem mức áp dụng và kết quả thực tế.

## 26. Kế hoạch 90 ngày đầu sau khi thành lập nhóm

Một kế hoạch khởi động tham khảo:

| Thời gian | Hoạt động | Đầu ra |
| --- | --- | --- |
| Ngày 1–15 | Sponsor, mandate, scope, stakeholder và risk scan | Draft charter, stakeholder map |
| Ngày 16–30 | Xác định process/system/data owner, inventory và forum | Ownership map, governance calendar |
| Ngày 31–45 | Chốt demand/change intake, service catalogue và escalation | Service catalogue, intake workflow |
| Ngày 46–60 | Thiết lập KPI, baseline, dashboard và backlog | KPI dictionary, prioritized backlog |
| Ngày 61–75 | Thử nghiệm governance trên một quy trình/module | Pilot decisions, lessons learned |
| Ngày 76–90 | Review, điều chỉnh charter và mở rộng | Approved operating model, 6–12 month roadmap |

Không coi mốc 90 ngày là tiêu chuẩn cứng. Quy mô, tình trạng ERP và khả năng sẵn có có thể yêu cầu lộ trình khác.

## 27. RACI cho hoạt động CoE

| Hoạt động | Sponsor/Board | CoE lead | Process owner | IT/Architecture | Data/Security | Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Phê duyệt charter | A | R | C | C | C | I |
| Process template | I | C | A/R | C | C | I |
| Architecture principle | I | C | C | A/R | C | C |
| Data standard | I | C | C | C | A/R | I |
| Security/SoD policy | I | C | C | C | A/R | C |
| Demand prioritization | A | R | C | C | C | C |
| Release approval | I | C | C | R | C | A |
| Incident/problem trend | I | C | C | C | C | A/R |
| Benefits tracking | A | R | R | C | C | C |
| Vendor performance | I | A/R | C | C | I | C |

RACI là mẫu để điều chỉnh. A là người chịu trách nhiệm cuối cùng, R là người thực hiện, C là người được tham vấn, I là người được thông báo. Mỗi hoạt động nên có một A rõ ràng.

## 28. Ví dụ: CoE cho doanh nghiệp nhiều pháp nhân

### 28.1. Bối cảnh giả định

Một tập đoàn có công ty mẹ, bốn pháp nhân, hai nhà máy và nhiều kho. Các đơn vị dùng chung ERP core nhưng có khác biệt về thuế, lịch vận hành, quy trình phê duyệt và hệ thống vệ tinh.

### 28.2. Mô hình đề xuất

- CoE trung tâm sở hữu architecture principles, core process template, master data standard, integration pattern và security baseline.
- Mỗi domain có process owner: Finance, Procurement, Sales, Inventory và Manufacturing.
- Mỗi pháp nhân có local key user/process coordinator.
- Data owner/steward chịu trách nhiệm miền dữ liệu.
- IT operations/application support vận hành dịch vụ theo SLA.
- Governance board quyết định ngoại lệ lớn, đầu tư và roadmap.

### 28.3. Ranh giới quyết định

| Chủ đề | Trung tâm | Địa phương |
| --- | --- | --- |
| Chart of accounts core | Định nghĩa chuẩn | Áp dụng theo pháp nhân |
| Tax/local statutory | Đặt nguyên tắc và review | Đề xuất yêu cầu pháp lý địa phương |
| Customer/vendor master | Quy tắc và data ownership | Tạo/sửa theo workflow |
| Approval limit | Guardrail và policy | Đề xuất hạn mức theo delegation |
| Warehouse process | Template chung | Biến thể vận hành được duyệt |
| Interface | Pattern và security standard | Yêu cầu tích hợp địa phương |

### 28.4. Đo giá trị

CoE theo dõi thời gian đóng sổ, tỷ lệ mua theo hợp đồng, độ chính xác tồn kho, thời gian xử lý đơn, số interface lỗi, chất lượng master data và chi phí custom. Process owner chịu trách nhiệm outcome; Finance xác nhận cách đo lợi ích tài chính.

## 29. Mẫu ERP CoE charter

~~~text
ERP CENTER OF EXCELLENCE CHARTER

1. PURPOSE
   Why the CoE exists and business outcomes supported.

2. MANDATE
   Standards, governance, architecture, data, security,
   change, adoption and benefits responsibilities.

3. SCOPE
   ERP modules, entities, sites, integrations and environments.

4. OPERATING MODEL
   Centralized / Federated / Hybrid.

5. ROLES AND CAPABILITIES
   Sponsor, board, CoE lead, process/data/system owners,
   architecture, security, operations and change.

6. DECISION RIGHTS
   Decision categories, approvers, delegation and escalation.

7. SERVICES
   Service catalogue, intake channels and expected outputs.

8. GOVERNANCE CADENCE
   Forums, frequency, quorum, agenda and decision records.

9. FUNDING AND RESOURCES
   Budget, capacity, sourcing and succession.

10. PERFORMANCE AND BENEFITS
    KPI, baseline, target, benefit owner and reporting.

11. INTERFACES
    PMO, IT, business, Finance, Procurement, Security and vendors.

12. REVIEW
    Sponsor, effective date, version and review cycle.
~~~

Đây là cấu trúc mẫu. Charter chính thức phải được điều chỉnh và phê duyệt theo governance của doanh nghiệp.

## 30. Rủi ro thường gặp khi thành lập CoE

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Không có mandate từ sponsor | Nhóm không có quyền điều phối | Charter và sponsor approval |
| CoE chỉ gồm IT | Quyết định thiếu góc nhìn nghiệp vụ | Process owner và business representation |
| Quá tập trung phê duyệt | Tạo bottleneck | Delegation và guardrail |
| Federated nhưng thiếu chuẩn | ERP phân mảnh | Core template và architecture governance |
| Vai trò chồng lấn | Không ai chịu trách nhiệm cuối | RACI và decision rights |
| Không có funding ổn định | Phụ thuộc dự án/vendor | Operating budget và resource plan |
| Chỉ xử lý ticket | Không cải tiến quy trình | Problem, demand và benefits backlog |
| Chỉ đo hoạt động | Không biết giá trị thực | KPI outcome và benefit owner |
| Thiếu data ownership | Dữ liệu suy giảm | Data owner/steward network |
| Không quản lý technical debt | Nâng cấp khó và tốn kém | Debt register và roadmap |
| Không đầu tư năng lực | Mất tri thức khi vendor rời | Competency matrix và succession |
| Governance quá nặng | Change chậm | Risk-based approval |

## 31. Checklist nghiệm thu mô hình CoE/nhóm quản trị ERP

- [ ] Sponsor và mandate được xác nhận.
- [ ] Charter nêu purpose, scope, quyền hạn và ranh giới trách nhiệm.
- [ ] Mô hình centralized/federated/hybrid có lý do lựa chọn.
- [ ] Governance board và CoE lead được chỉ định.
- [ ] Process owner, product/application owner và system owner được xác định.
- [ ] Architecture, integration, data, security, service và change capabilities có owner.
- [ ] Decision matrix và delegation được phê duyệt.
- [ ] Segregation of duties trong quy trình thay đổi được xác định.
- [ ] Service catalogue và kênh demand intake được công bố.
- [ ] Backlog có tiêu chí ưu tiên, owner và trạng thái.
- [ ] Process template và architecture principles được duy trì.
- [ ] Data ownership, master data và quality metrics được thiết lập.
- [ ] Interface inventory, owner và reconciliation được quản lý.
- [ ] Role/SoD/access review có quy trình và lịch.
- [ ] Incident/problem/change/release phối hợp với service management.
- [ ] Vendor, license, SLA và roadmap có owner.
- [ ] Competency matrix, đào tạo và knowledge management có kế hoạch.
- [ ] Benefit register có baseline, target, formula và benefit owner.
- [ ] KPI CoE có định nghĩa, nguồn dữ liệu và hành động khi không đạt.
- [ ] Funding/resource model được thống nhất.
- [ ] Governance forums có cadence, agenda, decision log và action owner.
- [ ] Lộ trình trưởng thành và roadmap 6–12 tháng được phê duyệt.

## 32. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| ERP CoE | Trung tâm năng lực ERP |
| ERP governance | Cơ chế quản trị quyết định, chuẩn và rủi ro ERP |
| Mandate | Nhiệm vụ và quyền hạn được giao |
| Centralized | Mô hình quản trị tập trung |
| Federated | Mô hình trung tâm đặt chuẩn, đơn vị thực hiện trong phạm vi |
| Hybrid | Mô hình kết hợp tập trung và phân quyền |
| Process owner | Chủ sở hữu quy trình đầu-cuối |
| Product/application owner | Người chịu trách nhiệm roadmap và hiệu quả ứng dụng |
| Data steward | Người quản lý dữ liệu theo quy tắc đã duyệt |
| Architecture board | Hội đồng review kiến trúc |
| CAB | Change Advisory Board |
| Technical debt | Chi phí/rủi ro tích lũy do quyết định kỹ thuật trước đó |
| Benefits realization | Hiện thực hóa lợi ích sau triển khai |
| Benefit owner | Người chịu trách nhiệm theo dõi một lợi ích |
| BAU | Vận hành thường xuyên |

**Kết quả mong đợi:** CoE hoặc nhóm quản trị ERP có mandate, vai trò, quyền quyết định, dịch vụ và chỉ số rõ ràng sẽ giúp doanh nghiệp duy trì chuẩn chung nhưng vẫn đáp ứng nhu cầu đơn vị. Khi quản trị quy trình, kiến trúc, dữ liệu, bảo mật, thay đổi và năng lực con người được kết nối với benefit register và KPI kinh doanh, ERP có thể tiếp tục cải tiến và tạo giá trị sau khi dự án kết thúc.
