# Kho tri thức và kế hoạch đào tạo nhân sự mới

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình đến cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Mỗi giai đoạn tạo ra quyết định, cấu hình, dữ liệu, hướng dẫn và bài học cần được lưu giữ để nhóm dự án và đội vận hành có thể sử dụng lại.

Kho tri thức (Knowledge Repository) là nơi lưu trữ có tổ chức các tài liệu đã được kiểm soát như quy trình, quyết định thiết kế, cấu hình, mapping dữ liệu, hướng dẫn thao tác, test evidence, runbook, bài học kinh nghiệm và tài liệu đào tạo. Kế hoạch đào tạo nhân sự mới giúp người tham gia hiểu bối cảnh dự án, vai trò, quy trình, công cụ, kiểm soát và cách làm việc trước khi được giao nhiệm vụ độc lập.

Bài học tập trung vào hai năng lực liên kết:
- **Quản trị kho tri thức:** xác định cấu trúc, metadata, owner, quyền truy cập, phiên bản, phê duyệt, thời hạn rà soát và vòng đời tài liệu.
- **Đào tạo nhân sự mới:** phân tích nhu cầu theo vai trò, thiết kế learning path, tổ chức thực hành, đánh giá năng lực và theo dõi sau onboarding.

Sau bài này, người học có thể xây dựng kho tri thức dùng xuyên suốt dự án ERP, thiết kế chương trình onboarding theo vai trò và xác định bằng chứng để chứng minh nhân sự đã sẵn sàng làm việc.

## 2. Vì sao dự án ERP cần kho tri thức?

Dự án ERP thường kéo dài qua nhiều giai đoạn, có nhiều nhóm nội bộ và đối tác triển khai cùng tham gia. Kiến thức quan trọng dễ bị phân tán trong email, chat, file cá nhân, ticket, slide workshop và ghi chú họp. Khi một consultant rời dự án hoặc một key user đổi vai trò, nhóm có thể mất bối cảnh về quyết định, lý do cấu hình hoặc cách xử lý ngoại lệ.

Kho tri thức giúp:
- Giữ lại quyết định và lý do thiết kế để tránh tranh luận lại.
- Chuẩn hóa cách thực hiện giữa các pháp nhân, đơn vị và nhóm dự án.
- Hỗ trợ người mới tự học trước khi tham gia công việc.
- Giảm thời gian tìm tài liệu và phụ thuộc vào một cá nhân.
- Tạo bằng chứng cho kiểm thử, nghiệm thu, kiểm toán và vận hành.
- Hỗ trợ xử lý sự cố bằng runbook và known errors đã được xác minh.
- Chuyển giao tri thức từ đối tác triển khai sang đội nội bộ.
- Bảo đảm tài liệu được cập nhật khi quy trình, cấu hình hoặc phiên bản ERP thay đổi.

Một thư mục chứa nhiều file chưa phải là kho tri thức. Kho tri thức cần có cấu trúc, người chịu trách nhiệm, metadata, kiểm soát phiên bản, trạng thái phê duyệt, tìm kiếm và quy tắc sử dụng.

## 3. Phân biệt tài liệu, tri thức và hồ sơ dự án

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Tài liệu tham khảo | Giải thích khái niệm hoặc hướng dẫn chung. | Hướng dẫn nghiệp vụ, tài liệu sản phẩm được phép sử dụng. |
| Tài liệu kiểm soát | Quy định cách làm và tiêu chuẩn đã được phê duyệt. | SOP, policy, work instruction. |
| Thiết kế/Quyết định | Ghi nhận lựa chọn, cấu hình và lý do. | Solution Design, Decision Log, Fit-Gap Register. |
| Bằng chứng dự án | Chứng minh hoạt động đã diễn ra và kết quả. | UAT sign-off, migration reconciliation, test log. |
| Hồ sơ vận hành | Hướng dẫn duy trì và khôi phục dịch vụ. | Runbook, monitoring guide, support matrix. |
| Bài học kinh nghiệm | Ghi nhận điều đã xảy ra và cách cải thiện. | Retrospective, lessons learned, known issue. |
| Tài liệu học tập | Hỗ trợ phát triển năng lực. | Learning path, slide, video, exercise, quiz. |

Không dùng tài liệu đào tạo thay cho policy hoặc SOP chính thức. Slide có thể giải thích quy trình nhưng không tự tạo quyền phê duyệt. Bằng chứng test phải giữ theo quy định lưu trữ; không thay bằng bản tóm tắt đào tạo.

## 4. Nguyên tắc thiết kế kho tri thức

Một kho tri thức hiệu quả cần các nguyên tắc:

1. **Một nguồn tham chiếu được chỉ định:** người dùng biết đâu là bản chính thức.
2. **Có owner:** mỗi nội dung có người chịu trách nhiệm tính đúng và cập nhật.
3. **Có trạng thái:** phân biệt draft, review, approved, obsolete và archived.
4. **Có ngữ cảnh:** biết tài liệu thuộc quy trình, module, pháp nhân, phiên bản và giai đoạn nào.
5. **Có khả năng tìm kiếm:** dùng metadata và từ khóa thống nhất.
6. **Có quyền phù hợp:** chỉ người được phép mới xem, sửa, tải hoặc phê duyệt.
7. **Có lịch rà soát:** tài liệu quan trọng không bị lỗi thời âm thầm.
8. **Có liên kết:** requirement, design, configuration, test, training và runbook truy vết được.
9. **Có thể sử dụng lại:** mẫu, checklist và bài học được chuẩn hóa.
10. **Có thể đo lường:** theo dõi độ mới, mức sử dụng, chất lượng và hiệu quả đào tạo.

Ưu tiên nội dung đã được xác minh và phê duyệt. Nếu chưa chắc chắn, gắn trạng thái draft hoặc unverified và nêu rõ người cần xác nhận.

## 5. Cấu trúc nội dung theo vòng đời triển khai ERP

Có thể tổ chức kho theo các miền tri thức và giai đoạn dự án:

| Miền/giai đoạn | Nội dung cần lưu |
|---|---|
| Governance và quản lý dự án | Charter, scope, plan, RAID log, RACI, decision log. |
| Lựa chọn giải pháp | Evaluation criteria, vendor response, demo script, scoring và quyết định. |
| Khảo sát Fit-Gap | As-Is, requirement, gap, workaround, customization decision. |
| Solution design | Process design, architecture, integration, data, security, reporting. |
| Cấu hình và phát triển | Configuration workbook, specification, transport/release record. |
| Tích hợp | Interface catalog, mapping, API contract, error handling, certificate/endpoint reference. |
| Data migration | Data inventory, mapping, cleansing rule, load runbook, reconciliation. |
| Testing | Strategy, test case, evidence, defect, UAT sign-off. |
| Cutover | Cutover plan, freeze, sequence, rollback, readiness checklist. |
| Hypercare và vận hành | Runbook, known error, support rota, incident trend, handover. |
| Đào tạo và thay đổi | Audience analysis, curriculum, training material, attendance, competency result. |

Cấu trúc này nên phản ánh cách doanh nghiệp tìm và sử dụng tri thức. Có thể tổ chức theo quy trình nghiệp vụ hoặc module ERP, nhưng phải có metadata chung để người dùng tìm được tài liệu xuyên nhiều miền.

## 6. Taxonomy và metadata của tài liệu

Taxonomy là bộ phân loại thống nhất. Metadata giúp mô tả một tài liệu mà không cần đọc toàn bộ nội dung.

Trường metadata tham chiếu:

| Trường | Ý nghĩa |
|---|---|
| Document ID | Mã ổn định, duy nhất. |
| Title | Tên dễ hiểu, phản ánh đúng nội dung. |
| Document type | SOP, design, decision, mapping, test, runbook, training... |
| Business process | O2C, P2P, R2R, Inventory, HCM... |
| ERP module | SD, MM, FI/CO, EWM, PP... theo phạm vi thực tế. |
| Project/Release | Dự án, wave, release hoặc phiên bản áp dụng. |
| Legal entity/site | Pháp nhân, nhà máy hoặc địa điểm áp dụng. |
| Language | Ngôn ngữ nội dung. |
| Owner/Steward | Người chịu trách nhiệm nội dung và metadata. |
| Approver | Người có thẩm quyền phê duyệt. |
| Status | Draft, In Review, Approved, Superseded, Archived. |
| Version | Phiên bản tài liệu. |
| Effective date | Ngày bắt đầu áp dụng. |
| Review date | Ngày rà soát tiếp theo. |
| Classification | Public/Internal/Confidential/Restricted theo policy. |
| Keywords | Từ khóa và thuật ngữ đồng nghĩa. |
| Related IDs | Requirement, decision, change, test, training hoặc incident liên quan. |

Không dùng tên file làm metadata duy nhất. Tên file có thể thay đổi hoặc trùng; Document ID và metadata mới là khóa quản trị.

## 7. Quy tắc đặt tên và cấu trúc thư mục

Tên tài liệu nên ngắn, mô tả đúng nội dung và có quy ước nhất quán. Ví dụ:

~~~text
ERP-<DOMAIN>-<DOCTYPE>-<SEQUENCE>-<VERSION>
ERP-FI-SOP-0042-v1.3
ERP-INT-MAP-0018-v2.0
ERP-DATA-RUNBOOK-0007-v1.1
ERP-UAT-EVIDENCE-0125-v1.0
~~~

Có thể dùng thư mục theo miền và trạng thái:
- 01-governance
- 02-solution-design
- 03-process
- 04-data
- 05-integration
- 06-testing
- 07-cutover
- 08-operations
- 09-training
- 10-lessons-learned

Không tạo quá nhiều tầng thư mục đến mức người dùng không biết lưu ở đâu. Tìm kiếm nên dựa trên metadata, không buộc người dùng nhớ toàn bộ đường dẫn. Không đưa mật khẩu, token, số tài khoản hoặc dữ liệu cá nhân vào tên file.

## 8. Owner, steward và approver

Mỗi tài liệu cần phân biệt người tạo, người quản lý và người có quyền phê duyệt.

- **Author/Contributor:** tạo hoặc cập nhật nội dung.
- **Document Owner:** chịu trách nhiệm nội dung đúng, đầy đủ và phù hợp phạm vi.
- **Data/Knowledge Steward:** quản lý metadata, taxonomy, liên kết và chất lượng.
- **Approver:** xác nhận tài liệu có thể áp dụng.
- **Repository Administrator:** quản lý nền tảng, quyền, backup và cấu hình.
- **Reader/Consumer:** sử dụng tài liệu theo quyền được cấp.

Một người có thể kiêm nhiệm ở dự án nhỏ, nhưng phải xác định cách kiểm soát độc lập với tài liệu có rủi ro cao như payment, quyền truy cập, thuế, GL, dữ liệu cá nhân và cutover.

## 9. Vòng đời tài liệu và phê duyệt

Một workflow tham chiếu:

~~~mermaid
flowchart TD
    A["Create / Capture"] --> B["Draft"]
    B --> C["Peer review"]
    C --> D{"Approved?"}
    D -->|No| E["Revise"]
    E --> C
    D -->|Yes| F["Publish / Effective"]
    F --> G["Periodic review or change trigger"]
    G --> H{"Still valid?"}
    H -->|Yes| F
    H -->|No| I["Revise / Supersede"]
    I --> B
    I --> J["Archive old version"]
~~~

Trạng thái gợi ý:
- **Draft:** đang soạn, chưa dùng làm hướng dẫn chính thức.
- **In Review:** chờ kiểm tra.
- **Approved:** đã được phê duyệt, có hiệu lực theo phạm vi.
- **Superseded:** đã có bản thay thế.
- **Obsolete:** không còn áp dụng.
- **Archived:** lưu trữ theo policy, không dùng trong công việc thường ngày.

Không xóa bản cũ nếu cần giữ audit hoặc chứng minh quyết định lịch sử. Bản cũ phải có liên kết tới bản thay thế và ngày hết hiệu lực.

## 10. Versioning và quản lý thay đổi

Mọi thay đổi quan trọng cần có:
- Change request hoặc lý do cập nhật.
- Tài liệu/đối tượng bị ảnh hưởng.
- Version trước và version mới.
- Người tạo, reviewer, approver.
- Nội dung thay đổi và lý do.
- Ngày hiệu lực.
- Quy trình, cấu hình, test và tài liệu đào tạo liên quan.
- Quyết định cần cập nhật tài liệu cũ hoặc restate.

Quy tắc version có thể dùng:
- Major: thay đổi quy trình, trách nhiệm, kiểm soát hoặc kết quả có ý nghĩa.
- Minor: bổ sung nội dung tương thích, thêm ví dụ hoặc phạm vi.
- Patch: sửa lỗi trình bày, chính tả hoặc liên kết không đổi ý nghĩa.

Quy ước major/minor/patch phải được tổ chức thống nhất. Không tự tăng version chỉ dựa vào số lần lưu file.

## 11. Rà soát định kỳ và trigger cập nhật

Không phải tài liệu nào cũng cần cùng chu kỳ. Đặt tần suất theo rủi ro và tốc độ thay đổi.

| Loại nội dung | Trigger rà soát tham chiếu |
|---|---|
| SOP và control | Khi thay policy, quy trình, hệ thống hoặc ít nhất theo chu kỳ kiểm soát. |
| Configuration/design | Khi thay cấu hình, release, integration hoặc architecture. |
| Mapping dữ liệu | Khi source/target schema, master data hoặc migration rule thay đổi. |
| Runbook | Sau incident, drill, thay đổi vận hành hoặc định kỳ. |
| Security/access guide | Khi role, SoD, policy hoặc threat thay đổi. |
| Training material | Khi UI, quy trình, role hoặc nội dung kiểm soát thay đổi. |
| Lessons learned | Sau milestone, incident lớn hoặc retrospective. |

Mỗi tài liệu cần next review date và người chịu trách nhiệm. Nếu quá hạn, gắn trạng thái review overdue; không âm thầm coi nội dung cũ vẫn đúng.

## 12. Quyền truy cập, bảo mật và lưu trữ

Kho tri thức có thể chứa dữ liệu nhạy cảm như giá mua, hợp đồng, thông tin khách hàng, tài khoản ngân hàng, cấu hình bảo mật và dữ liệu nhân sự. Cần áp dụng:
- Role-based access và nguyên tắc least privilege.
- Tách quyền đọc, tạo, sửa, approve, publish, export và administer.
- Phân loại nội dung theo policy.
- Masking hoặc loại bỏ thông tin không cần thiết.
- Audit truy cập và thay đổi đối với nội dung quan trọng.
- Quy định chia sẻ với đối tác và thời hạn truy cập.
- Retention, legal hold và disposal theo policy.
- Backup, restore và kiểm tra khả năng phục hồi kho.

Không lưu credential, private key, secret hoặc token trong tài liệu hướng dẫn. Lưu tham chiếu tới vault/secret manager được phê duyệt nếu cần. Không đưa dữ liệu production vào ví dụ đào tạo nếu chưa được cho phép và bảo vệ.

## 13. Tìm kiếm và khả năng sử dụng lại tri thức

Một kho tri thức chỉ hữu ích khi người dùng tìm được nội dung phù hợp và biết nội dung đó có còn hiệu lực hay không.

Nên hỗ trợ:
- Tìm theo Document ID, title, keyword, process, module và release.
- Bộ lọc theo status, owner, effective date và classification.
- Từ đồng nghĩa nghiệp vụ và viết tắt.
- Liên kết giữa requirement, design, configuration, test, defect và runbook.
- Hiển thị bản mới nhất được phê duyệt.
- Cảnh báo nội dung hết hiệu lực hoặc đang review.
- Template dùng chung cho decision log, mapping, SOP, test evidence và runbook.

Không xếp hạng bản draft cao hơn bản approved chỉ vì được cập nhật gần đây. Kết quả tìm kiếm cần hiển thị trạng thái, version và effective date.

## 14. Quản lý bài học kinh nghiệm và tri thức ngầm

Tri thức ngầm thường nằm trong kinh nghiệm của consultant, key user và support engineer. Cần chuyển thành nội dung có thể chia sẻ.

Cách thu thập:
- Workshop retrospective sau mỗi milestone.
- Post-incident review sau sự cố.
- Interview chuyên gia khi bàn giao.
- Ghi lại workaround, root cause và điều kiện áp dụng.
- Shadowing và reverse shadowing.
- FAQ từ câu hỏi support lặp lại.
- Video demo quy trình, có phụ đề và ngày ghi hình.

Một lesson learned cần có:
- Bối cảnh và vấn đề.
- Tác động.
- Nguyên nhân đã xác minh hoặc giả thuyết còn mở.
- Hành động đã thực hiện.
- Kết quả và bằng chứng.
- Điều kiện có thể tái sử dụng.
- Owner và ngày rà soát.

Không biến suy đoán thành quy tắc. Nếu nguyên nhân chưa được xác nhận, gắn nhãn hypothesis và tiếp tục điều tra.

## 15. Kiến trúc liên kết kho tri thức với công cụ dự án

Tùy nền tảng, kho có thể liên kết với:
- Project management: milestone, task, RAID, action.
- Requirements/ALM: requirement, fit-gap, change request.
- ITSM: incident, problem, known error, service request.
- DevOps/release: build, deployment, configuration item.
- Test management: test case, run, defect, sign-off.
- Data platform: data catalog, lineage, quality rule.
- LMS/HR: audience, course, attendance, competency.
- Identity platform: group, role, access review.

Mỗi liên kết nên dùng ID ổn định. Không dựa hoàn toàn vào URL có thể thay đổi. Nếu một công cụ không tích hợp, có thể lưu reference ID và owner để người dùng truy cập đúng nơi.

## 16. Đo chất lượng kho tri thức

Một số chỉ số có thể theo dõi:
- Tỷ lệ tài liệu trọng yếu có owner.
- Tỷ lệ tài liệu approved và còn hiệu lực.
- Tỷ lệ review đúng hạn.
- Số tài liệu trùng lặp hoặc không có người sở hữu.
- Thời gian trung vị để tìm được tài liệu.
- Tỷ lệ câu hỏi support được giải quyết bằng knowledge article.
- Tỷ lệ incident có known error/runbook liên quan.
- Số lần sử dụng template hoặc nội dung tái sử dụng.
- Tỷ lệ liên kết requirement–design–test–operation đầy đủ.
- Số tài liệu có nội dung nhạy cảm vượt classification.

Không chỉ đo số lượng file hoặc lượt xem. Tài liệu được xem nhiều nhưng sai hoặc lỗi thời làm tăng rủi ro.

## 17. Phân tích nhu cầu đào tạo nhân sự mới

Trước khi lập curriculum, xác định:
- Nhân sự mới là nhân viên doanh nghiệp, consultant, developer, tester, data specialist hay support.
- Họ tham gia giai đoạn nào của ERP lifecycle.
- Kiến thức nền hiện có và khoảng trống năng lực.
- Công việc nào họ phải thực hiện độc lập.
- Công việc nào cần giám sát hoặc phê duyệt.
- Hệ thống, dữ liệu và quyền cần dùng.
- Rủi ro nếu thao tác sai.
- Tiêu chí chứng minh năng lực.

Không áp dụng một khóa học giống nhau cho mọi vai trò. Một buyer key user cần hiểu P2P, PO, GR, invoice và approval; một integration engineer cần hiểu API, mapping, retry, monitoring và idempotency; một support analyst cần biết incident, log, runbook, escalation và quyền truy cập.

## 18. Xây dựng competency framework theo vai trò

Năng lực nên chia thành các nhóm:

| Nhóm năng lực | Nội dung |
|---|---|
| Business/domain | Quy trình nghiệp vụ, thuật ngữ, policy, KPI. |
| ERP application | Module, transaction, master data, configuration awareness. |
| Data | Data ownership, quality, migration, reconciliation, lineage. |
| Integration/technology | API, file, event, middleware, error handling. |
| Testing/quality | Test design, evidence, defect, UAT, regression. |
| Security/control | Role, SoD, privacy, audit, approval. |
| Project delivery | Scope, plan, RAID, change, documentation, communication. |
| Operations | Monitoring, incident, backup/restore, runbook, handover. |

Có thể dùng bốn mức:
- **L1 — Awareness:** hiểu khái niệm và biết tìm tài liệu.
- **L2 — Assisted:** thực hiện tác vụ theo hướng dẫn và có giám sát.
- **L3 — Independent:** thực hiện đúng quy trình, tự xử lý tình huống thông thường.
- **L4 — Coach/Owner:** hướng dẫn người khác, xử lý ngoại lệ và phê duyệt trong thẩm quyền.

Mức năng lực không đồng nghĩa quyền hệ thống. Đạt L4 không tự động cấp quyền admin hoặc quyền phê duyệt tài chính.

## 19. Learning path theo nhóm nhân sự

| Nhóm | Nội dung trọng tâm | Bằng chứng năng lực |
|---|---|---|
| Business Key User | Quy trình, role, transaction, exception, report và UAT. | Thực hiện kịch bản và giải thích kết quả. |
| Process Owner | Policy, process design, KPI, control, sign-off và change. | Review/approve case và xử lý ngoại lệ mô phỏng. |
| Functional Consultant | Fit-gap, solution design, configuration, test và documentation. | Thiết kế/cấu hình bài tập có review. |
| Developer/Integration Engineer | API, mapping, event, retry, security, observability và release. | Xây dựng hoặc debug luồng sandbox và cung cấp evidence. |
| Data/Migration Specialist | Profiling, mapping, cleansing, load, reconciliation và lineage. | Chạy migration thử và giải thích sai lệch. |
| Tester/QA | Strategy, test case, data, defect, UAT, regression và sign-off. | Thiết kế và chạy test có evidence. |
| Security/IAM | Role design, SoD, access review, audit và privacy. | Phân tích role và kiểm thử quyền. |
| Support/Operations | Monitoring, incident, known error, runbook, escalation, recovery. | Xử lý incident mô phỏng và bàn giao ca. |
| Project Manager | Governance, scope, plan, RAID, dependency, change và reporting. | Điều phối workshop hoặc milestone simulation. |

Một người có thể thuộc nhiều nhóm; learning path phải gắn với nhiệm vụ thực tế và phân quyền được cấp.

## 20. Nội dung onboarding chung cho mọi nhân sự

Trước khi học chuyên sâu theo vai trò, mọi người tham gia ERP nên hoàn thành phần chung:

1. Mục tiêu, phạm vi và mô hình quản trị dự án.
2. Kiến trúc tổng thể và hệ thống liên quan.
3. Bản đồ quy trình O2C, P2P, R2R, Inventory và các miền trong scope.
4. Thuật ngữ, master data và nguồn dữ liệu chủ.
5. Cách truy cập kho tri thức, tìm SOP và xác định bản approved.
6. Quy tắc bảo mật, phân loại dữ liệu, privacy và sử dụng môi trường.
7. RACI, escalation, change request và incident process.
8. Cách ghi nhận quyết định, bằng chứng và bàn giao.
9. Kênh hỗ trợ, lịch họp, công cụ dự án và người hướng dẫn.
10. Quy tắc không thao tác production ngoài quyền và change window.

Phần chung giúp nhân sự hiểu bối cảnh và ranh giới trách nhiệm trước khi thực hiện công việc chuyên môn.

## 21. Kế hoạch onboarding 30–60–90 ngày

Lộ trình tham chiếu; điều chỉnh theo vai trò, độ phức tạp và giai đoạn dự án.

| Giai đoạn | Mục tiêu | Hoạt động | Đầu ra/đánh giá |
|---|---|---|---|
| Ngày 1–30: Learn | Hiểu dự án, quy trình, công cụ và kiểm soát. | Orientation, đọc tài liệu approved, e-learning, shadowing, sandbox cơ bản. | Quiz nền tảng, sơ đồ quy trình, hoàn thành access/security training. |
| Ngày 31–60: Practice | Thực hiện tác vụ có giám sát. | Workshop, guided exercise, test run, data exercise, reverse shadowing. | Bài thực hành đạt rubric, evidence được mentor review. |
| Ngày 61–90: Perform | Thực hiện phạm vi được giao độc lập. | Nhận task có kiểm soát, xử lý case thường gặp, cập nhật knowledge article. | Sign-off theo competency level, kế hoạch phát triển tiếp theo. |

Không mặc định mọi nhân sự phải đạt L3 sau 90 ngày. Công việc rủi ro cao như payment, security, migration sign-off và production deployment có thể cần đào tạo dài hơn, giám sát và ủy quyền riêng.

## 22. Lập curriculum và lịch học

Một curriculum nên xác định:
- Course/module ID và learning objective.
- Audience và prerequisite.
- Nội dung bắt buộc/tự chọn.
- Phương pháp: đọc, video, instructor-led, workshop, sandbox, shadowing.
- Thời lượng và lịch.
- Trainer/mentor.
- Tài liệu và version.
- Bài tập, quiz, rubric và pass mark.
- Điều kiện hoàn thành.
- Ngày hiệu lực và lịch cập nhật.

Ví dụ lịch onboarding:
- Tuần 1: orientation, governance, security và quy trình tổng thể.
- Tuần 2: module/role training và đọc SOP.
- Tuần 3: sandbox exercise và workshop theo tình huống.
- Tuần 4: shadowing và quiz nền tảng.
- Tuần 5–8: guided task, test/data exercise và reverse shadowing.
- Tuần 9–12: task độc lập trong phạm vi được phép, review và competency sign-off.

Lịch phải phối hợp với project calendar; không tổ chức đào tạo đúng lúc key user đang ở critical UAT hoặc cutover window nếu không có kế hoạch thay thế.

## 23. Thiết kế bài thực hành và môi trường học

Đào tạo ERP hiệu quả cần thực hành trong môi trường tách biệt:
- Dùng training tenant/sandbox có dữ liệu synthetic hoặc đã mask.
- Tạo user role theo nhiệm vụ học.
- Có dataset và trạng thái ban đầu được reset.
- Có hướng dẫn, expected result và hint.
- Cho phép học viên thực hiện, sai và thử lại trong phạm vi an toàn.
- Lưu kết quả và feedback.
- Không kết nối nhầm ngân hàng, email khách hàng hoặc hệ thống production.
- Có người quản lý refresh và quyền môi trường.

Bài tập nên phản ánh luồng thực tế: tạo sales order, giữ chỗ, giao hàng, lập hóa đơn, trả hàng, thu tiền; hoặc tạo PR, PO, GR, invoice và payment proposal. Mỗi bài cần nêu rõ dữ liệu đầu vào, bước thực hiện, kết quả mong đợi và cách tự kiểm tra.

Không dùng bản sao production chưa được phê duyệt làm dữ liệu đào tạo. Không cho học viên thực hành thao tác có thể phát sinh giao dịch thật.

## 24. Đánh giá năng lực và tiêu chí hoàn thành

Không đánh giá chỉ bằng attendance. Có thể kết hợp:
- **Knowledge check:** quiz thuật ngữ, policy và quy trình.
- **Demonstration:** học viên thực hiện thao tác trên sandbox.
- **Scenario assessment:** xử lý tình huống bình thường và ngoại lệ.
- **Evidence review:** kiểm tra log, chứng từ, mapping hoặc test result.
- **Observation:** mentor quan sát thực hiện công việc.
- **Reverse shadowing:** người mới làm, người hướng dẫn quan sát.
- **Manager/Owner sign-off:** xác nhận đủ năng lực cho nhiệm vụ cụ thể.

Rubric tham chiếu:
- Pass: tất cả bước trọng yếu đúng, dữ liệu và quyền đúng, bằng chứng đầy đủ.
- Conditional: còn điểm cần cải thiện không ảnh hưởng kiểm soát; có kế hoạch, mentor và hạn hoàn thành.
- Fail: sai bước trọng yếu, vi phạm quyền/SoD, sai số liệu hoặc không giải thích được kết quả.

Điều kiện hoàn thành phải gắn với công việc thực tế. Đạt quiz 90% không tự động chứng minh có thể phê duyệt payment hoặc triển khai production.

## 25. Mentor, shadowing và chuyển giao tri thức

Mentor cần được phân công chính thức, có thời gian và mục tiêu. Mô hình tham chiếu:
1. **Observe:** người mới quan sát người có kinh nghiệm thực hiện.
2. **Explain:** người hướng dẫn giải thích quyết định, kiểm soát và ngoại lệ.
3. **Guided practice:** người mới thực hiện với hướng dẫn trực tiếp.
4. **Reverse shadow:** người mới thực hiện, mentor quan sát và ghi nhận.
5. **Independent task:** người mới nhận phạm vi nhỏ, có reviewer.
6. **Sign-off:** owner xác nhận năng lực và giới hạn quyền.

Mỗi lần shadowing nên có mục tiêu, quy trình, câu hỏi, kết quả và follow-up. Không chỉ ghi “đã tham gia họp” như bằng chứng năng lực.

## 26. Phân công trách nhiệm đào tạo

| Hoạt động | Người thực hiện | Người chịu trách nhiệm/phê duyệt |
|---|---|---|
| Phân tích nhu cầu | HR/L&D và Project Manager | Functional/Business Lead |
| Xác định competency | Role Manager/Process Owner | Department Head |
| Thiết kế curriculum | L&D/Subject Matter Expert | Training Owner |
| Soạn tài liệu | SME/Consultant/Key User | Document Owner |
| Review nội dung nghiệp vụ | Domain SME | Process Owner |
| Review bảo mật/kiểm soát | Security/Control Owner | Security Owner |
| Tổ chức lớp và sandbox | Trainer/Environment Admin | Training/Environment Owner |
| Đánh giá thực hành | Mentor/Assessor | Competency Owner |
| Sign-off nhiệm vụ | Line Manager/Process Owner | Department Head theo policy |
| Cập nhật kho tri thức | Author/Steward | Document Owner |

HR/L&D quản lý phương pháp học và hồ sơ đào tạo; Process Owner xác nhận nội dung nghiệp vụ; Security xác nhận nội dung kiểm soát; Manager quyết định phân công công việc theo thẩm quyền.

## 27. Liên kết đào tạo với thay đổi quy trình và release ERP

Mỗi release có thể làm thay đổi màn hình, role, bước phê duyệt, báo cáo hoặc cách xử lý ngoại lệ. Cần đánh giá tác động đào tạo trong change management.

Khi có change request:
- Xác định nhóm người dùng và công việc bị ảnh hưởng.
- Xác định tài liệu, SOP, video, quiz và bài tập cần cập nhật.
- Đánh giá nhu cầu retraining hoặc awareness.
- Cập nhật version và effective date.
- Phê duyệt nội dung trước khi phát hành.
- Đào tạo trước ngày áp dụng.
- Kiểm tra mức độ hoàn thành và năng lực.
- Thu hồi hoặc đánh dấu tài liệu cũ.
- Theo dõi lỗi người dùng sau release để cập nhật nội dung.

Không gửi tài liệu hướng dẫn phiên bản mới nếu cấu hình production chưa được phát hành hoặc chưa có ngày hiệu lực rõ.

## 28. Đo hiệu quả đào tạo

Chỉ số tham chiếu:
- Training completion rate theo role.
- Assessment pass rate và số lần thi lại.
- Time-to-competency.
- Tỷ lệ nhân sự có competency sign-off.
- Số lỗi thao tác theo nhóm người dùng.
- Ticket support trong 30/60/90 ngày sau onboarding.
- Tỷ lệ self-service qua knowledge base.
- Mức độ hài lòng của học viên và manager.
- Tỷ lệ tài liệu được cập nhật đúng khi release thay đổi.
- Số nhiệm vụ phải làm lại do thiếu năng lực.

Không dùng số lượt tham dự hoặc điểm hài lòng làm chỉ số duy nhất. Cần xem người học có thực hiện được công việc đúng và giảm lỗi hay không. So sánh theo vai trò, độ phức tạp và mức độ tiếp xúc công việc; tránh quy kết mọi sự cố cho đào tạo nếu nguyên nhân là cấu hình hoặc quy trình.

## 29. Hỗ trợ sau onboarding và cộng đồng thực hành

Sau 90 ngày, nhân sự vẫn cần:
- Knowledge article và FAQ có thể tìm kiếm.
- Office hours với SME.
- Community of Practice theo module/process.
- Q&A được kiểm duyệt và gắn owner.
- Refresher training khi thay quy trình.
- Incident review và lessons learned.
- Kênh escalation cho vấn đề chưa có tài liệu.
- Lịch competency review và phát triển chuyên sâu.

Câu hỏi lặp lại nên được phân tích để cải thiện tài liệu hoặc sản phẩm. Không coi chat cá nhân là nơi lưu trữ chính thức của quyết định hoặc hướng dẫn vận hành.

## 30. Quản trị nhà cung cấp và tài liệu bàn giao

Trong dự án có đối tác triển khai, hợp đồng/SOW cần xác định:
- Tài liệu nào phải bàn giao.
- Định dạng có thể chỉnh sửa và vị trí lưu.
- Metadata, version và owner.
- Quyền sử dụng lại nội dung và tài sản trí tuệ.
- Tiêu chí chất lượng và ngôn ngữ.
- Lịch bàn giao theo milestone.
- Training-the-trainer và knowledge transfer.
- Runbook, interface catalog, mapping và configuration documentation.
- Known issue, workaround và support transition.
- Tiêu chí nghiệm thu tài liệu và bàn giao.

Không chấp nhận một thư mục file không có index, version hoặc owner như một gói chuyển giao hoàn chỉnh. Đội nội bộ cần chứng minh có thể tìm, hiểu, cập nhật và sử dụng tài liệu mà không phụ thuộc hoàn toàn vào đối tác.

## 31. Rủi ro thường gặp và cách kiểm soát

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| Tài liệu trùng lặp | Người dùng chọn sai bản. | Một bản chính thức, ID và trạng thái rõ. |
| Không có owner | Nội dung lỗi thời. | Owner và review date bắt buộc. |
| Lưu file cá nhân | Mất tri thức khi nhân sự rời dự án. | Repository chung, backup và handover. |
| Draft bị dùng như SOP | Thao tác sai. | Workflow phê duyệt và hiển thị status. |
| Quyền quá rộng | Lộ dữ liệu hoặc thay đổi trái phép. | Least privilege và access review. |
| Training một khóa cho mọi vai trò | Thiếu năng lực chuyên môn. | Learning path theo role và task. |
| Chỉ đo attendance | Không biết người học làm được hay không. | Practical assessment và competency sign-off. |
| Tài liệu không theo release | Người dùng thao tác theo hướng dẫn cũ. | Change impact và version control. |
| Đối tác không bàn giao tri thức | Phụ thuộc vendor. | Contract deliverable và reverse shadowing. |
| Dùng dữ liệu production để học | Rò rỉ hoặc phát sinh giao dịch thật. | Sandbox và synthetic/masked data. |

## 32. Lộ trình triển khai kho tri thức và onboarding

Có thể triển khai theo các bước:

1. **Khảo sát:** lập danh mục tài liệu, nhóm người dùng, công cụ và vấn đề tìm kiếm hiện tại.
2. **Thiết kế:** thống nhất taxonomy, metadata, Document ID, quyền và workflow.
3. **Chọn nội dung ưu tiên:** SOP trọng yếu, solution decision, data mapping, integration catalog, test evidence và runbook.
4. **Làm sạch:** loại bản trùng, xác định owner, version và trạng thái.
5. **Thiết lập nền tảng:** search, access control, audit, backup và liên kết công cụ.
6. **Xây competency framework:** xác định vai trò, nhiệm vụ, mức năng lực và điều kiện quyền.
7. **Thiết kế curriculum:** học chung, học theo role, bài thực hành và assessment.
8. **Pilot:** thử với một nhóm key user/consultant/support.
9. **Đo và cải tiến:** theo dõi time-to-find, time-to-competency, lỗi và feedback.
10. **Mở rộng:** đưa vào governance dự án, release và quy trình HR/L&D.

Bắt đầu với nội dung có rủi ro và tần suất sử dụng cao. Không cần di chuyển mọi file cũ trước khi kho có taxonomy và owner.

## 33. Checklist nghiệm thu kho tri thức

- [ ] Có taxonomy theo process/module/giai đoạn.
- [ ] Mỗi tài liệu có Document ID, title, type, owner và status.
- [ ] Có version, effective date và review date.
- [ ] Có workflow draft/review/approve/publish/archive.
- [ ] Có một bản chính thức và liên kết tới bản thay thế.
- [ ] Quyền đọc/sửa/approve/publish/export được phân tách.
- [ ] Có classification, retention, audit và backup.
- [ ] Có search/filter và metadata đồng nhất.
- [ ] Liên kết requirement/design/change/test/runbook truy vết được.
- [ ] Tài liệu trọng yếu có owner và lịch rà soát.
- [ ] Tài liệu đối tác bàn giao có thể chỉnh sửa và có index.
- [ ] Có quy trình lessons learned và knowledge transfer.

## 34. Checklist nghiệm thu kế hoạch đào tạo nhân sự mới

- [ ] Đã phân tích nhóm vai trò và nhiệm vụ.
- [ ] Có competency framework và mức năng lực mục tiêu.
- [ ] Có onboarding chung và learning path theo role.
- [ ] Có lịch 30–60–90 ngày và mentor.
- [ ] Có curriculum, learning objective và prerequisite.
- [ ] Có sandbox, test data và role phù hợp.
- [ ] Có quiz, practical exercise và rubric.
- [ ] Có reverse shadowing và competency sign-off.
- [ ] Quyền production được cấp riêng theo policy, không tự động theo kết quả học.
- [ ] Nội dung được version theo release và quy trình.
- [ ] Có đánh giá sau onboarding và kế hoạch cải thiện.
- [ ] Có bàn giao từ đối tác sang đội nội bộ.

**Kết luận:** kho tri thức và kế hoạch đào tạo là hai cơ chế duy trì năng lực triển khai ERP. Kho tri thức bảo đảm quyết định, quy trình, dữ liệu, kiểm thử và runbook được lưu giữ, tìm kiếm và cập nhật có kiểm soát. Chương trình onboarding chuyển các nội dung đó thành năng lực theo vai trò qua học tập, thực hành, mentoring và đánh giá. Khi mỗi tài liệu có owner/version/trạng thái và mỗi nhân sự có learning path, tiêu chí năng lực cùng sign-off phù hợp, doanh nghiệp giảm phụ thuộc cá nhân, rút ngắn thời gian làm quen và bàn giao dự án sang vận hành bền vững hơn.
