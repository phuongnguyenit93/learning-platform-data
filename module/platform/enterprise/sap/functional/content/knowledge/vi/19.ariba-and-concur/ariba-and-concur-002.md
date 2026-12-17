# Cấu hình đăng ký nhà cung cấp, sự kiện sourcing, tiêu chí chấm điểm và phê duyệt kết quả trao thầu

## 1. Thiết kế một quy trình từ supplier onboarding đến award

Một supplier có thể đã tồn tại trong danh sách nhưng chưa hoàn tất đăng ký. Một supplier đã Registered có thể chưa Qualified cho commodity và region của event. Một bid có điểm tổng cao cũng có thể chưa đáp ứng điều kiện bắt buộc hoặc chưa được phê duyệt trao thầu.

SAP Functional cần nối được các trạng thái đó với cấu hình, dữ liệu và evidence. Mục tiêu là người dùng biết ai được tham gia, ai được nhận thầu, điểm được tính từ đâu và scenario nào đã được phê duyệt.

Bài tập trung SAP Ariba Supplier Lifecycle and Performance cùng SAP Ariba Sourcing, sử dụng guided sourcing làm giao diện minh họa chính. Phần classic sourcing được nêu để phân biệt semantics cấu hình. Nội dung không mở rộng sang SAP Concur vì đề bài là supplier registration và sourcing.

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Phân biệt supplier request, registration, qualification, sourcing participation và award.
- Thiết kế registration template với questionnaires, tasks và approval flows.
- Chọn điều kiện eligibility phù hợp commodity/region và thời điểm kiểm.
- Cấu hình event template, content, scoring và event tasks.
- Phân biệt weight của tiêu chí với weight của grader.
- Tính overall weights, consensus grades và total scores.
- Tách mandatory gates với weighted scoring.
- Lập award scenarios và approval routing có thể kiểm chứng.
- Đối chiếu approved scenario với award và downstream documents.
- Thiết kế acceptance tests cho cả positive, negative và boundary cases.

### 1.2. Phạm vi và assumptions

Tên menu, rules và tính năng phụ thuộc solution subscriptions, realm/site, release, classic/guided sourcing, project type và site enablement.

Bài không giả định mọi site có SLP, optimization, grading thresholds, external graders hoặc line-item award approval. Trước cấu hình phải xác nhận availability và quyền.

Các supplier, event, mã hàng, ngưỡng, scores, amounts và approval matrix trong ca đều giả định học tập. Chúng không phải cấu hình SAP khuyến nghị cho production. Không có invitation, publication, bid submission, approval hay award trên hệ thật trong bài. Observed của mọi test là NOT RUN.

## 2. Các đối tượng và trạng thái cần tách

### 2.1. Supplier request không phải registration

Supplier request dùng để đề nghị tạo/làm việc với supplier mới. Registration thu thập và duy trì profile information chi tiết.

SAP mô tả internal supplier request có thể yêu cầu approval; khi request được approved, supplier được tạo trong site, rồi có thể bắt đầu registration theo cấu hình. Integration settings quyết định các thời điểm đồng bộ với hệ ngoài. Nguồn: [SAP Help – Internal Supplier Requests](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/about-internal-supplier-requests?locale=en-US&state=PRODUCTION&version=2611).

Không dùng “request approved” để xác nhận:

- Supplier đã hoàn tất mọi registration questionnaire.
- Supplier đã Qualified.
- Supplier đã có ERP business partner/vendor usable cho mọi purchasing organization.
- Supplier được trao thầu trong mọi event.

### 2.2. External registration và internal registration

External registration mời supplier contact đăng nhập/tạo tài khoản SAP Business Network để trả lời questionnaires. Internal registration cho internal recipient trả lời thay supplier; vẫn cần đọc quy trình approval được cấu hình.

SAP mô tả hai loại dùng registration project/template và registration statuses chung, nhưng supplier không trực tiếp tham gia internal registration. Nguồn: [SAP Help – New Supplier Registrations](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/about-new-supplier-registrations?locale=en-US&state=PRODUCTION&version=2611).

Không ghi “supplier đã xác nhận câu trả lời” nếu internal user mới trả lời thay. Evidence phải ghi rõ recipient type và nguồn dữ liệu.

### 2.3. Registered khác Qualified

Registration xác nhận một bước onboarding/profile. Qualification thường đánh giá khả năng cung cấp cho scope cụ thể.

SAP mô tả qualification theo commodity, region và có thể department trong supplier-management process; sourcing eligibility dùng commodities/regions, không dùng department theo nhánh được dẫn. Event template có thể yêu cầu status để tham gia hoặc được awarded. Nguồn: [SAP Help – Supplier Qualification and Requalification](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/about-supplier-qualification-and-requalification-using-supplier-qualification-projects?locale=en-US&state=PRODUCTION&version=2611).

Không gán một cờ Qualified toàn cục trong worksheet nếu supplier chỉ qualified cho một category/region.

Nếu site dùng process projects cho qualification, cần đọc đúng process variant; không áp màn hình qualification project cổ điển cho mọi site.

### 2.4. Participation khác award eligibility

Có thể thiết kế:

- Participation tối thiểu Registered.
- Award tối thiểu Qualified cho commodity/region phù hợp.

Như vậy supplier được gửi bid chưa chắc được nhận thầu. Đây là một policy hợp lệ để đánh giá trước trong khi qualification hoàn tất, nếu tổ chức chấp nhận và site hỗ trợ.

Eligibility criteria được duy trì ở event template; không giả định event owner có thể sửa trực tiếp trong từng event. SAP mô tả các rules participation và award riêng trong guided sourcing templates. Nguồn: [SAP Help – Guided Sourcing RFI and RFP Event Rules](https://help.sap.com/docs/strategic-sourcing/setting-up-guided-sourcing/guided-sourcing-rfi-and-rfp-event-rules).

### 2.5. Grade, score, ranking, scenario và award

| Khái niệm | Câu hỏi trả lời |
|---|---|
| Grade | Response đáp ứng tiêu chí ở mức nào? |
| Criterion weight | Tiêu chí đóng góp bao nhiêu vào tổng? |
| Grader weight | Đánh giá của người chấm có trọng số thế nào? |
| Overall score | Tổng kết quả weighted grading của supplier |
| Ranking | Thứ tự theo metric đã xác định |
| Award scenario | Supplier/quantity hoặc percentage allocation được đề xuất |
| Approved scenario | Phiên bản scenario đã được approval |
| Award | Kết quả trao thầu được tạo theo workflow |
| Downstream document | Contract/PO hoặc đối tượng ngoài Ariba theo integration |

Không gọi một ranking là approved award. Không gọi award notification là PO đã được tạo thành công.

## 3. Chốt requirements và quyền cấu hình

### 3.1. Những thông tin phải xác định

| Nhóm | Cần chốt |
|---|---|
| Solution/site | SLP, Sourcing, guided/classic, enabled features |
| Supplier scope | New/existing, internal/external registration, master-data ownership |
| Procurement scope | Commodity, region, company/purchasing context |
| Event | RFI/RFP/auction, full/single-event project |
| Eligibility | Participation và award minimum statuses |
| Gates | Mandatory conditions, target grade và xử lý thiếu evidence |
| Scoring | Criteria, grades, weights, formulas, rounding, tie-break |
| Team | Owner, graders, approvers, supplier contacts |
| Award | Single/split source, quantity/capacity constraints |
| Approval | Routing basis, thresholds, currency, serial/parallel, reapproval |
| Integration | Supplier mapping, award export, target document và status feedback |
| Evidence | Templates/versions, task logs, response versions, scorecards |

Không bắt đầu bằng một yêu cầu “tạo RFP chấm 100 điểm” mà chưa biết ai eligible và ai duyệt kết quả.

### 3.2. Quyền site và vai trò project

Quyền truy cập toàn site khác membership trong một sourcing project.

Ví dụ trách nhiệm cần map vào groups/roles thực tế:

| Trách nhiệm | Năng lực cần có |
|---|---|
| Template author | Sửa/publish template trong scope |
| Supplier registration manager | Bắt đầu/quản lý registration |
| Data steward | Review identity, duplicates, profile mapping |
| Event owner | Tạo/chỉnh event và scenarios theo quyền |
| Technical grader | Xem responses và chấm content được giao |
| Commercial evaluator | Chuẩn hóa cost và chấm commercial criteria |
| Award approver | Review/approve đúng task/scenario |
| Integration support | Kiểm mapping, messages và downstream IDs |

SAP Learning nêu các nhóm Strategic Sourcing như Template Creator và Supplier Registration Manager trong cấu hình group assignments. Nguồn: [SAP Learning – Managing Group Assignments](https://learning.sap.com/courses/configuring-a-new-strategic-sourcing-realm/managing-group-assignments).

Không cấp broad administrator chỉ để một user thấy task. Kiểm group, project team, content access và active approval step.

### 3.3. Mẫu phân tách trách nhiệm học tập

- Requester đề nghị supplier.
- Data steward kiểm identity/duplicates.
- Supplier hoặc internal recipient trả lời questionnaires.
- Functional owner review completeness và integration fields.
- Graders chấm theo rubric, ghi evidence.
- Event owner lập scenario từ approved evaluation basis.
- Approver quyết định scenario theo authority matrix.

Đây là thiết kế governance cho ca, không phải một mandatory role model cố định của SAP.

Cần test rằng người không được phân quyền không thể sửa weight, grade hoặc approve kết quả ngoài scope.

## 4. Cấu hình supplier request và registration

### 4.1. Kiểm supplier đã tồn tại trước tạo mới

Supplier request duplicate check có thể dùng name, address, D-U-N-S và các data fields theo cấu hình. SAP mô tả exact/partial matching và limitations theo source/mapping. Nguồn: [SAP Help – How Duplicate Checks Work in Submitted Supplier Requests](https://help.sap.com/docs/strategic-sourcing/managing-suppliers-and-supplier-lifecycles/how-duplicate-checks-work-in-submitted-supplier-requests-3eaa1681e3a14fdc8df0da334c7da43c?locale=en-us).

Khi có possible match:

1. So legal entity, địa chỉ và identifiers trong scope được phép.
2. Kiểm supplier status, IDs và existing Business Network relationship.
3. Xác định entity cũ hay một entity mới có tên tương tự.
4. Lưu decision và evidence.
5. Chỉ tiếp tục tạo mới khi có căn cứ.

Không coi không có warning là bằng chứng chắc chắn không trùng. Không tạo account/profile mới chỉ vì contact cũ không nhận được invitation.

### 4.2. Chọn đúng template và version

Trước edit:

- Xác định active supplier registration template.
- Ghi template ID/version và người sở hữu.
- Đọc questionnaires, tasks, phases và current mappings.
- Xác định new-registration flow khác update flow thế nào.
- Xác định tác động lên projects mới và projects đang tồn tại.
- Chuẩn bị test suppliers độc lập trong môi trường được giao.

Không sửa một project registration riêng rồi coi mọi supplier mới sẽ dùng cấu hình đó.

### 4.3. Thiết kế questionnaires theo audience

Mẫu học tập:

| Questionnaire | Audience | Nội dung ví dụ | Owner review |
|---|---|---|---|
| Q-EXT-PROFILE | Supplier hoặc internal recipient theo registration type | Tên doanh nghiệp, địa chỉ, commodity, contact nghiệp vụ |
| Q-EXT-CAPABILITY | Supplier/internal recipient | Năng lực, chứng nhận tổ chức, coverage |
| Q-INT-ORG | Internal | Company/purchasing context, ownership mapping |
| Q-INT-REVIEW | Internal | Kết quả xác minh, duplicate decision, integration readiness |

Không đưa internal-only decision fields cho supplier tự xác nhận nếu mục tiêu là kiểm chứng nội bộ.

SAP quy định registration template chỉ hỗ trợ survey documents và To Do/approval tasks; phải có ít nhất một external survey cùng associated approval task, mỗi external questionnaire cần approval task riêng. Nguồn: [SAP Help – Registration Template Requirements](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/restrictions-requirements-and-helpful-hints-for-setting-up-supplier-registration-project-template-f3babc19dff34f56b6102172822fa386?locale=en-US&source=redirect).

“External questionnaire” là loại document trong template; internal registration có thể gửi questionnaire loại này cho internal recipient.

### 4.4. Required fields, types và mappings

Với mỗi question, ghi:

| Thuộc tính | Điều cần quyết định |
|---|---|
| Answer type | Text, choice, number, attachment hoặc loại hỗ trợ |
| Required | Khi nào bắt buộc, điều kiện hiển thị |
| Allowed values | Code list và semantics |
| Mapping | Supplier profile/database/integration field |
| Editability | Ai được đổi, lúc nào |
| Approval impact | Update cần review gì |
| Evidence | Document/certificate tham chiếu |
| Ownership | Supplier cung cấp hay internal xác minh |

Một label giống nhau không chứng minh mapping giống nhau. “Region” trong free text có thể không phải region code dùng cho qualification/eligibility.

Không dùng tên hiển thị thay code khi interface cần master-data code.

Questionnaires supplier-facing phải tuân thủ giới hạn dữ liệu được product hỗ trợ; không dùng chúng để thu thập sensitive personal bank/tax information của cá nhân. Nguồn: [SAP Help – Registration Template Requirements](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/restrictions-requirements-and-helpful-hints-for-setting-up-supplier-registration-project-template-f3babc19dff34f56b6102172822fa386?locale=en-US&source=redirect).

Trong bài chỉ dùng dữ liệu tổ chức giả định và không đưa thông tin định danh cá nhân thật.

### 4.5. Thiết kế approval và dependencies

Mẫu flow mới:

~~~text
Questionnaires submitted
        ↓
Internal completeness / identity review
        ↓
Required approval tasks
        ↓
Các tasks ảnh hưởng registration hoàn tất
        ↓
Registration status được xác minh
~~~

Cần xác định mỗi task:

- Associated questionnaire.
- Owner và approvers.
- Predecessor/dependency.
- Approve/deny/request-more-information behavior.
- Due date/reminder theo chức năng.
- Điều kiện áp dụng.
- New registration hay update phase.

Nếu internal questionnaire bắt buộc nhưng không cần approval, thiết kế To Do/dependency phù hợp để không bị bỏ qua khi registration hoàn tất. Không chỉ thêm questionnaire rồi suy nó chắc chắn được submit trước Registered.

### 4.6. Phân biệt new registration với updates

Supplier profile có thể thay đổi sau onboarding. Update flow nên xác định:

- Field nào được supplier sửa.
- Field nào cần data steward review.
- Changes nào ảnh hưởng qualification/integration.
- Approval task nào được kích hoạt.
- Current status và pending update được hiển thị thế nào.
- Cách trả lại yêu cầu bổ sung và giữ history.

SAP Learning mô tả registration template hỗ trợ flows khác nhau cho initial registration và registration updates. Nguồn: [SAP Learning – Managing Internal and External Registrations](https://learning.sap.com/courses/sap-ariba-supplier-management-supplier-lifecycle-management/managing-internal-and-external-registrations).

Không thiết kế một flow chỉ chạy đúng lần đầu rồi bỏ qua profile updates trước event mới.

### 4.7. Registration status và ERP synchronization

Sau approval, cần đọc cả:

- Ariba registration status.
- Questionnaire/task completion.
- Ariba supplier identifier.
- Business Network relationship nếu process dùng.
- ERP/MDG business partner/vendor identifier.
- Integration message/result.
- Organizational extensions/blocks liên quan ở đích.

Registered không tự chứng minh ERP replication đã thành công. SAP mô tả thời điểm/mức tự động đồng bộ phụ thuộc site integration settings. Nguồn: [SAP Help – Internal Supplier Requests](https://help.sap.com/docs/strategic-sourcing/supplier-management-setup-and-administration/about-internal-supplier-requests?locale=en-US&state=PRODUCTION&version=2611).

Không tạo supplier ERP thứ hai để xử lý một replication pending khi chưa kiểm IDs và messages.

### 4.8. Readback cấu hình và test registration

Sau lưu/publish theo lifecycle của site:

1. Tạo một registration test mới từ đúng template version.
2. Xác nhận recipient type.
3. Kiểm required/conditional questions.
4. Submit câu trả lời giả định.
5. Mở approval flow và kiểm người nhận thực tế.
6. Test request-more-information/deny bằng baseline độc lập.
7. Kiểm completion/status.
8. Update một field được phép và kiểm update flow.
9. Kiểm mappings/integration trong scope.
10. Lưu expected/observed và evidence.

Không gửi invitation thật cho supplier trong bài. Một template publish thành công chưa đủ chứng minh runtime approval flow đúng.

## 5. Qualification và supplier eligibility

### 5.1. Chọn scope commodity và region

Mẫu thiết kế:

~~~text
Supplier:
Commodity code:
Region code:
Qualification status:
Effective/expiry context:
Qualification project/process:
Approval evidence:
Event participation threshold:
Award eligibility threshold:
Last status refresh:
~~~

Không dùng category label “thiết bị” ở một hệ để suy khớp commodity code ở hệ khác. Phải kiểm hierarchy/mapping.

Nếu event có nhiều categories/regions, xác định eligibility ở event level hay item level theo feature và policy. Không gán một result chung khi supplier chỉ qualified cho một phần scope.

### 5.2. Điều kiện học tập

Ca bài dùng:

- Participation: Registered.
- Award: Qualified cho commodity C-PACK và region R-SOUTH.
- Một mandatory technical condition độc lập: consensus technical grade tối thiểu70/100.
- Mọi required grading phải hoàn tất trước submission award.

Các ngưỡng là giả định policy. Native rule availability phải được xác nhận trước khi mapping vào template.

Nếu site chưa hỗ trợ một automated gate, phải thiết kế review/task/evidence thay thế rõ ràng và ghi limitation; không viết rằng hệ “tự chặn” khi mới có một dòng hướng dẫn trong attachment.

### 5.3. Kiểm status tại nhiều thời điểm

Lưu snapshot ở:

1. Supplier invitation/participation.
2. Bid evaluation.
3. Award scenario submission.
4. Approval/final award khi process cần recheck.

Qualification có thể thay đổi hoặc hết hạn giữa các mốc. Một evidence từ ngày mở event không thay cho status trước award.

SAP mô tả có thể refresh qualification data trong guided sourcing theo điều kiện hỗ trợ, chẳng hạn Sync Supplier Status trước award. Nguồn: [SAP Help – About Awarding Events](https://help.sap.com/docs/strategic-sourcing/event-management-guide/about-awarding-events).

Không giả định refresh tự diễn ra trong mọi approval step. Test timing thực tế của site.

### 5.4. Invitation, participation và award checks

Acceptance cần tách:

| Mốc | Câu hỏi |
|---|---|
| Add/invite | Supplier có được thêm/mời theo process không? |
| Respond | Supplier có được truy cập/submit bid không? |
| Evaluate | Response có nằm trong dataset nào? |
| Propose award | Supplier/item có eligible cho allocation không? |
| Create award | Approval và gates đã đạt chưa? |

Không nói “không mời được” khi actual behavior là cho thêm supplier nhưng ngăn participation hoặc award. Ghi đúng observed ở từng mốc.

### 5.5. Nếu supplier chưa eligible

Hướng xử lý:

- Xác định status/scope đang thiếu.
- Tìm registration/qualification task còn pending.
- Gửi đúng owner theo quy trình.
- Giữ supplier trong evaluation evidence nếu policy cho phép, nhưng không gán eligible khi chưa đạt.
- Không sửa event threshold sau khi xem bid chỉ để supplier đó nhận thầu.
- Nếu policy thay đổi có căn cứ, quản lý như change và re-evaluate affected suppliers.

Một exception do người có thẩm quyền chấp thuận phải được thể hiện bằng workflow/cấu hình được phép. Không dùng manual score cao để thay qualification status.


## 6. Cấu hình sourcing project và event

### 6.1. Chọn RFI, RFP hoặc auction theo mục tiêu

| Loại | Mục tiêu học tập |
|---|---|
| RFI | Thu thập thông tin/năng lực và làm rõ thị trường |
| RFP | Thu thập đề xuất giá và phi giá để đánh giá |
| Auction | Cơ chế cạnh tranh giá/terms theo auction rules |

Ca chính dùng RFP vì cần đánh giá kỹ thuật, delivery và sustainability cùng giá. Không giả định RFI có award/pricing behavior giống RFP.

SAP mô tả events nằm trong full project hoặc single-event project. Full project hỗ trợ nhiều events và project management features; single-event có một event, không có phases và chỉ hỗ trợ các event-specific tasks nhất định. Nguồn: [SAP Help – Guided Sourcing Project and Event Creation](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/guided-sourcing-project-and-event-creation).

### 6.2. Template là nơi chuẩn hóa controls

Inventory trước edit:

- Template ID/version và guided sourcing property.
- Event type, project structure và team groups.
- Delegated/hidden/read-only rule visibility.
- Supplier eligibility criteria.
- Content sections, questions, items/lots và terms.
- Currency/UoM/quantity definitions.
- Scoring type, weights, grading rules.
- Publish/grading/award tasks.
- Integration actions.
- Existing projects bị ảnh hưởng thế nào.

Một event owner không thấy rule có thể do template visibility hoặc capability, không phải chức năng đã biến mất.

Không thay một template dùng chung mà chưa biết các events nào sẽ được tạo từ version mới.

### 6.3. Content cần so sánh được

Mỗi line item/lot nên có:

| Trường | Ý nghĩa cần chốt |
|---|---|
| Item ID | Khóa ổn định để nối response/score/award |
| Description/specification | Cùng yêu cầu cho suppliers |
| Quantity/UoM | Đơn vị giá và allocation |
| Delivery scope | Địa điểm/thời hạn cần đáp ứng |
| Price term | Net/gross, per unit/per lot, currency |
| Cost components | Freight, service, setup hoặc term khác nếu dùng |
| Mandatory evidence | Attachment/reference và tiêu chí hợp lệ |
| Alternatives | Có cho alternative bid không, đánh giá thế nào |
| Capacity | Giới hạn quantity supplier nhận được |
| Award constraint | Single/split source và điều kiện allocation |

Không so unit price theo BOX với unit price theo EA mà chưa có conversion. Không dùng bid thiếu freight như cùng basis với bid đã gồm freight nếu cost policy yêu cầu landed cost.

### 6.4. Questions phải có rubric trước khi mở bid

Ví dụ:

| Question | Evidence | Cách chấm đã chốt |
|---|---|---|
| Đáp ứng thông số kỹ thuật | Test report và compliance matrix | Manual grade theo rubric |
| Lead time | Số ngày và cam kết | Defined-answer/range rule hoặc manual rubric |
| Năng lực delivery | Capacity plan và history phù hợp | Manual grade |
| Sustainability evidence | Chứng nhận tổ chức/process evidence | Defined rubric |
| Total evaluated cost | Các terms chuẩn hóa | Formula/manual verification |

Tránh câu hỏi chỉ “hãy mô tả năng lực” nhưng không có cách phân biệt80 với90 điểm.

Required answer chỉ chứng minh đã nhập/đính kèm, chưa chứng minh evidence hợp lệ. Một file sai nội dung không tự đạt mandatory requirement.

### 6.5. Timing và visibility

Chốt:

- Timezone của event.
- Response start/end, preview nếu dùng.
- Clarification/Q&A period.
- Cách xử lý late response.
- Team nào xem bid/price trước khi đóng.
- Supplier có thấy scoring weights, ranking hoặc award information không.
- Envelope/blind grading nếu dùng.
- Ai được thay timing/content và approval liên quan.

Không viết deadline “17:00” mà thiếu timezone trong ca có nhiều quốc gia.

Không thay timing sau khi event mở mà bỏ qua actual task/version rules của site.

### 6.6. Publish approval khác award approval

Approval for Publish kiểm nội dung và điều kiện công bố event. Approval for Award kiểm scenario kết quả sau evaluation.

SAP mô tả hai event task này chặn các bước tương ứng khi được cấu hình; Approval for Publish được kích hoạt khi submit event để publish, Approval for Award khi submit scenario cho award. Nguồn: [SAP Help – Managing Event Tasks in Guided Sourcing](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/managing-event-tasks-in-guided-sourcing).

Không dùng approval của event content làm evidence scenario cuối đã được duyệt. Không dùng một To Do ghi “duyệt award” thay event-specific award approval gate rồi suy hệ tự chặn award.

### 6.7. Template readback và event test

1. Save/validate/publish theo lifecycle được hỗ trợ.
2. Tạo event test mới từ đúng template.
3. Đọc lại rules và content inherited.
4. Kiểm actual project team/approvers.
5. Kiểm scoring/gates và weight hierarchy.
6. Test supplier eligible/ineligible bằng test data độc lập.
7. Submit publish approval nếu có.
8. Xác nhận event state và task state.
9. Lưu version và evidence.
10. Chỉ dùng thực tế sau khi acceptance đạt scope.

Không tuyên bố hoạt động đúng chỉ vì template không báo lỗi khi save.

## 7. Thiết kế và cấu hình chấm điểm

### 7.1. Phân biệt criterion weight và grader weight

Criterion weight quyết định phần đóng góp của một tiêu chí vào total score.

Grader weight quyết định phần đóng góp của người chấm vào consensus cho cùng response.

Ví dụ:

- Technical criterion có overall weight35%.
- Grader kỹ thuật A và B có weights60 và40.
- Không cộng60+40+35 thành một tổng100 khác.
- Đầu tiên tính consensus technical grade; sau đó nhân35%.

Đây là hai phép tính ở hai lớp.

### 7.2. Guided sourcing và classic sourcing có semantics khác

Trong guided sourcing, Weight points được gán cho content và overall weight theo hierarchy. Trong classic, Weight và Importance phối hợp giữa containers và individual content.

SAP mô tả classic scoring dùng section Weight cùng question Importance để tạo Overall %. Nguồn: [SAP Help – Scoring Concepts](https://help.sap.com/docs/strategic-sourcing/grading-and-scoring/scoring-concepts).

Không copy một bảng classic có Importance rồi nhập các số đó vào guided Weight mà không kiểm kết quả Overall weight.

Bài dùng percentage-based scoring và luôn đối chiếu overall contribution thực tế hiển thị trên event.

### 7.3. Tính hierarchical overall weights

Mô hình học tập:

- Commercial section40%.
- Technical section35%.
- Delivery section15%.
- Sustainability section10%.

Nếu Technical có hai câu:

- T1 thông số sản phẩm:60% trong section.
- T2 năng lực kiểm thử:40% trong section.

Overall weights:

~~~text
T1 = 35% × 60% = 21%
T2 = 35% × 40% = 14%
~~~

Không dùng60% và40% như global weights. Chúng là tỷ lệ nội bộ trong parent35%.

SAP mô tả hierarchy weight nhân parent-level overall weight để tạo contribution của content; weights cần được thiết lập trước publication. Nguồn: [SAP Help – About Weights in Guided Sourcing Events](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/about-weights-in-guided-sourcing-events-04b13c3500c04c2884369c5c6536420c).

Kiểm cả total tại top level và subtotals từng hierarchy. Trong ca, các sibling weights của một parent được thiết kế cộng100%.

### 7.4. Overall score

Với grades chuẩn hóa0–100 và overall weights dạng tỷ lệ:

~~~text
Total score = Σ (Overall weight_i × Grade_i)
~~~

Ví dụ criterion weight0,35 và grade88 đóng góp30,8 điểm vào total100.

SAP mô tả overall grade là tổng của overall-weight percentage nhân grade response. Nguồn: [SAP Help – How Your Sourcing Solution Calculates Overall Grades](https://help.sap.com/docs/strategic-sourcing/grading-and-scoring/how-your-sourcing-solution-calculates-overall-grades).

Không nhân thêm100 lần nữa sau khi đã dùng grade88. Không trộn grade0,88 của một export với grade88 của export khác.

### 7.5. Manual grading và auto-grading

Auto-grading phù hợp khi answer có semantics định lượng/defined values và rule được chốt trước.

Manual grading phù hợp với response cần expert judgment, nhưng phải có rubric và comment/evidence.

Guided sourcing hỗ trợ các khả năng như pre-grading, team grading, scorecards và blind grading theo cấu hình. Nguồn: [SAP Help – Grading and Scoring in Guided Sourcing Events](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/grading-and-scoring-in-guided-sourcing-events-7cb7a4675a5a4afca47477f513ceea4f).

Không gọi một formula trong workbook ngoài hệ là native auto-grading đã được configure. Cần kiểm actual event term/rule và scorecard result.

### 7.6. Rubric mẫu học tập

Technical grade:

| Grade | Evidence/rubric giả định |
|---:|---|
| 100 | Đáp ứng đầy đủ và có evidence kiểm chứng vượt yêu cầu đã mô tả |
| 85 | Đáp ứng đầy đủ các yêu cầu chính, có minor clarification không ảnh hưởng capability |
| 70 | Đạt mức tối thiểu đã xác định |
| 50 | Có gap đáng kể, chưa đáp ứng mandatory technical basis |
| 0 | Không có evidence hợp lệ hoặc không đáp ứng theo policy đã chốt |

Nếu cho phép intermediate grades, phải có hướng dẫn. Không dùng85 chỉ vì “cảm thấy khá tốt”.

Rubric không phải một universal SAP scale. Cần phân biệt missing response, not applicable và actual grade0 theo rules của event.

### 7.7. Consensus grade và trọng số người chấm

Với hai graders:

~~~text
Consensus = (w1 × g1 + w2 × g2) / (w1 + w2)
~~~

Ví dụ weights60 và40, grades90 và85:

~~~text
(60 × 90 + 40 × 85) / 100 = 88
~~~

SAP mô tả grader weights làm tăng/giảm ảnh hưởng của grade và dùng weighted average. Nguồn: [SAP Help – Assigning Weights to Graders](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/assigning-weights-to-graders).

Không lấy(90+85)/2=87,5 khi policy đã cấu hình weights60/40.

Không coi grader chưa submit là grade0 nếu hệ/policy chưa định nghĩa vậy. Kiểm actual participation và consensus calculation.

### 7.8. Hoàn tất team grading trước award

Chốt:

- Grader nào bắt buộc.
- Content nào mỗi grader được chấm.
- Blind grading visibility nếu dùng.
- Có review/approval cho team grades không.
- Ai được override consensus.
- Cần submit consensus trước award không.
- Cách xử lý conflict hoặc grade gap lớn.

SAP mô tả Review for Team Grading và Approval for Team Grading là các tasks riêng theo điều kiện hỗ trợ. Nguồn: [SAP Help – Managing Event Tasks in Guided Sourcing](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/managing-event-tasks-in-guided-sourcing).

Không đồng nhất grade approval với award approval. Một người có thể chấm tốt nhưng không có authority duyệt scenario giá trị lớn.

### 7.9. Mandatory gate không bị điểm khác bù

Policy ví dụ:

~~~text
Eligible to be considered for award
= Supplier award eligibility đạt
AND Mandatory evidence đạt
AND Technical consensus ≥70
AND Required grading đã hoàn tất
~~~

Sau gates mới dùng weighted score để xếp hạng các candidates.

Một bid giá rẻ không bù được technical55 nếu policy yêu cầu tối thiểu70. Không chỉ cho technical criterion trọng số35 rồi suy supplier tự bị loại; weighted scoring có thể vẫn tạo total cao.

Nếu dùng native grading-threshold feature, phải kiểm node/item Total grade mà Target grade thực sự so sánh. Technical-only gate không tự giống item total-score threshold.

SAP Event Rules Reference mô tả rules yêu cầu submit consensus và chặn award dưới grading threshold, với site enablement liên quan. Nguồn: [SAP Help – Event Rules Reference, Grading-Based Award Rules](https://help.sap.com/doc/e0e7870844c04e3fab1309781c534900/2608/en-US/EventRulesReference.pdf#page=56).

Nếu không map được technical-only gate vào native feature của site, dùng approval/review control rõ ràng và ghi expected manual gate. Không tuyên bố automated block chưa được chứng minh.

### 7.10. Price score là policy phải thiết kế

Bài chọn formula minh họa:

~~~text
Price grade_s = 100 × Lowest eligible evaluated cost / Evaluated cost_s
~~~

Điều kiện:

- Costs phải dương.
- Cùng quantity, currency và cost basis.
- Eligible set đã được xác định theo policy của ca.
- Không rounding giữa phép tính; chỉ round display cuối.
- Lowest cost supplier trong eligible set có grade100.
- Formula không phải mặc định universal của SAP Ariba.

Nếu dùng CurrentMinValue hoặc term formula native, phải xác minh tập responses mà hàm dùng. Không giả định nó tự loại suppliers không qua mandatory gate hoặc chưa Qualified theo cách workbook mong muốn.

Alternative price-scoring formulas có thể cho ranking khác. Formula và comparison set phải được chốt trước bid evaluation.

### 7.11. Missing, zero và not applicable

Cần có policy riêng:

| Dữ liệu | Cách xử lý cần chốt |
|---|---|
| Missing mandatory evidence | Chưa đạt gate hoặc request clarification theo rules |
| Grade0 thật | Có evidence cho không đáp ứng theo rubric |
| Not applicable | Có loại khỏi denominator/weights không? |
| Grader chưa submit | Chưa hoàn tất grading, không tự gán0 |
| Cost0 hoặc âm | Kiểm invalid/input semantics trước formula |
| Alternative bid | Có nằm cùng ranking/comparison set không? |

Không dùng blank=0 trong spreadsheet nếu source system hiểu blank là chưa chấm.

### 7.12. Freeze model và quản lý thay đổi

Lưu version của:

- Criteria/rubrics.
- Weight hierarchy.
- Grader assignments/weights.
- Auto-grading rules.
- Gates và thresholds.
- Cost formula/comparison set.
- Rounding/tie-break.
- Bid/response version.

Nếu criteria phải thay đổi sau publication, cần xem event update/version/timing controls và tác động công bằng với mọi supplier. Không sửa weight sau khi biết bidder nào sẽ thắng mà không có change basis được chốt.

## 8. Award scenarios và approval flow

### 8.1. Scenario là đề xuất allocation cụ thể

Một scenario cần nêu:

- Supplier IDs.
- Item IDs và quantity/percentage allocation.
- Giá/terms/version được dùng.
- Total evaluated cost.
- Capacity/minimum order constraints.
- Eligibility/gate result.
- Scores và justification.
- Rủi ro/benefits của single hoặc split source.
- Các exceptions được giải thích.

SAP mô tả manual scenarios và optimization scenarios để thử/so sánh allocations trước award; award có thể dẫn sang hệ ngoài nếu integration được thiết lập. Nguồn: [SAP Help – About Awarding Events](https://help.sap.com/docs/strategic-sourcing/event-management-guide/about-awarding-events).

Không coi tên “Best Bid” là “best weighted technical/commercial score”. Phải đọc objective và metric của scenario/optimizer thực tế.

### 8.2. Tổng allocation phải đối chiếu

Với requirement1.000 EA:

~~~text
Σ awarded quantity của item = 1.000 EA
~~~

Nếu dùng percentage:

~~~text
Σ allocation percentage =100%
~~~

Cần kiểm:

- Có under/over-allocation không.
- Quantity có vượt supplier capacity không.
- Price break có đổi khi split không.
- Minimum lot size/MOQ có đạt không.
- Shipping/setup cost có bị tính lại không.
- Item scope nào chưa award.

Không chỉ lấy average unit price của hai suppliers rồi nhân1.000 khi allocations và fixed costs khác nhau.

### 8.3. Approval matrix phải nêu basis

Mẫu học tập:

| Điều kiện | Flow giả định |
|---|---|
| Mọi scenario | Procurement manager |
| Scenario evaluated cost ≥100.000.000 VND | Thêm Finance approver |
| Có exception theo policy | Thêm owner có authority cho exception đó |
| Không rõ routing field/currency | Không kết luận route đúng; làm rõ trước test |

100.000.000 là ngưỡng giả định. Cần xác định condition đọc total nào: scenario, project estimate, item value hay một approved custom field.

Không tạo một project estimate100 triệu rồi suy award cost90 triệu sẽ route theo90. Phải test actual source field.

### 8.4. Serial, parallel, anyone và everyone

Chốt semantics:

- Serial: bước sau có được kích hoạt trước khi bước trước hoàn tất không?
- Parallel: những approvers nào cùng tham gia?
- Anyone: một người trong group đủ hay cần nhiều người?
- Everyone: phải đủ mọi members nào tại thời điểm nào?
- Delegation/substitution: ai được xử lý thay?
- No approver found: error, fallback hay route khác?
- Owner có thể approve chính đề xuất không theo policy?

SAP task creation hỗ trợ user/team approver selection, bao gồm Anyone on the team và Everyone on the team trong scope guided full project được mô tả. Nguồn: [SAP Help – Creating an Approval Task in a Guided Sourcing Full Project](https://help.sap.com/docs/strategic-sourcing/managing-events-with-guided-sourcing/creating-approval-task-in-guided-sourcing-full-project).

Không chỉ nhìn tên group. Mở actual runtime flow để biết resolved users và current active step.

### 8.5. Award approval task phải gắn đúng event/scenario

Nếu event có Approval for Award, submit scenario để kích hoạt review; không tạo award trước rồi mới dùng một email làm chứng minh approval.

Evidence gửi approver nên gồm:

- Scenario ID/version.
- Item/supplier allocations.
- Total cost/currency.
- Scorecard và mandatory/eligibility results.
- Comparison với scenarios khác.
- Exceptions và supporting documents.
- Người lập và thời điểm submission.

Một screenshot ranking không chứa scenario version không đủ để approver biết đang duyệt allocation nào.

### 8.6. Approve, deny và resubmit

Kiểm flow:

~~~text
Scenario draft
    ↓ submit
Approval task active
    ├─ deny → chỉnh/đề xuất lại theo workflow
    └─ approve đủ bước → award được tạo theo process
~~~

Sau deny:

- Lưu reason và task result.
- Sửa đúng scenario/version theo process.
- Kiểm reapproval flow.
- Không giữ note “đã duyệt” từ version cũ cho allocation mới.

Nếu amount, supplier hoặc quantity thay đổi sau approval, phải xác định reapproval behavior thực tế. Không giả định mọi change tự động restart task; đây là acceptance case cần test.

### 8.7. Partial line-item approval là feature riêng

Một site có thể hỗ trợ approve/deny subset line items, nhưng cần enablement và quyền. SAP mô tả line-item award approval disabled by default trong scope tài liệu và có workflow cho denied items vào scenario mới. Nguồn: [SAP Help – Approving Awards at the Line Item Level](https://help.sap.com/docs/strategic-sourcing/event-management/approving-awards-at-line-item-level).

Không mô tả chức năng này như mặc định có trên mọi event.

Nếu không có feature, dùng scenario/approval scope phù hợp thay vì click Approve rồi ghi chú “trừ item20” mà actual award vẫn gồm item20.

### 8.8. Approved award không phải PO/FI posting

Sau award:

- Kiểm actual awarded scenario/allocations.
- Kiểm supplier notifications nếu thuộc scope được phép.
- Kiểm integration export/message.
- Kiểm target contract/PO ID và line mapping.
- Kiểm supplier master mapping/organization ở đích.
- Kiểm errors/retries và duplicate downstream documents.

Award chưa phải supplier invoice, GR hoặc payment. Không lập FI liability tại sourcing award chỉ vì scenario đã approved trong bài.

Integration có thể có draft-scenario export hoặc follow-on behavior riêng. Phải kiểm event/action/version thực tế, không dùng “message sent” làm evidence PO đã được tạo và approved.


## 9. Ca chính: onboarding, chấm RFP và duyệt scenario

### 9.1. Bối cảnh và policy học tập

Doanh nghiệp cần mua1.000 EA bao bì công nghiệp, một item PK-01, commodity C-PACK, region R-SOUTH.

Realm học tập đã có SLP tích hợp Sourcing và guided RFP. Mọi thời điểm kiểm supplier status được ghi trong evidence của test.

Giả định:

- Requirement và specification giống nhau cho bốn suppliers.
- Quantity1.000 EA, VND, không tax/FX/discount trong evaluated cost.
- Giá theo1 EA; freight là fixed charge một lần cho mỗi supplier được award trong scenario.
- Capacity của SA và SB đều đủ cung cấp1.000 EA.
- Không MOQ, price break, alternative bid hoặc hidden setup cost khác.
- Participation threshold Registered.
- Award threshold Qualified cho C-PACK/R-SOUTH.
- Mandatory technical consensus tối thiểu70.
- Required grading phải hoàn tất trước award submission.
- Price model chỉ dùng suppliers qua eligibility và technical gate.
- Weight commercial40%, technical35%, delivery15%, sustainability10%.
- Technical consensus dùng grader weights60/40.
- Grade delivery/sustainability đã được đánh giá theo rubric của ca.
- Approval mọi scenario cần Procurement Manager; evaluated cost≥100.000.000 cần thêm Finance approver theo sequence đã thiết kế.
- Mọi ngưỡng, rules và data là giả định học tập, chưa cấu hình/chạy thật.

Technical gate ở đây là business rule. Khi triển khai, phải xác nhận native target-grade semantics hoặc task control thay thế; không mặc định một item-total threshold là technical-only threshold.

### 9.2. Registration và qualification của bốn suppliers

| Supplier | Registration tại mở event | Qualification cho C-PACK/R-SOUTH tại award review | Evidence trạng thái |
|---|---|---|---|
| SA | Registered | Qualified | Giả định đã có approvals hợp lệ |
| SB | Registered | Qualified | Giả định đã có approvals hợp lệ |
| SC | Registered | Pending qualification approval | Chưa được coi Qualified |
| SD | Registered | Qualified | Qualification hợp lệ trong ca |

Cả bốn đáp ứng participation threshold của policy.

SC có thể tham gia đánh giá theo policy Registered, nhưng chưa đủ award eligibility. Không đổi SC thành Qualified trong worksheet vì bid có giá hấp dẫn.

### 9.3. Cấu hình registration minh họa cho SC

SC đi qua registration template REG-PACK-v3 giả định:

| Object | Nội dung học tập |
|---|---|
| External profile questionnaire | Organization identity, address và business contact |
| External capability questionnaire | Commodity/region coverage và organization-level evidence |
| Internal organization questionnaire | Ownership, master-data mapping, integration readiness |
| Profile approval | Data steward |
| Capability approval | Category owner |
| Internal completion task | Owner được giao, prerequisite trước completion |
| Update flow | Review các updates theo field ownership |
| Integration check | Ariba ID ↔ target supplier/BP ID |

Registration completion đã đạt trong dữ kiện. Qualification là process khác còn pending.

Acceptance cho SC:

- Thấy Registered sau registration tasks đã hoàn tất theo cấu hình.
- Thấy qualification pending đúng scope.
- Không suy ERP replication thành công nếu chưa có target evidence.
- Khi vào event, kiểm participation outcome riêng với award outcome.

Không dùng Set Registered hoặc status import để thay quá trình cần thực hành mà không ghi rõ method và evidence khác biệt.

### 9.4. Bids và evaluated costs

| Supplier | Unit price | Goods amount1.000 EA | Fixed freight | Evaluated cost |
|---|---:|---:|---:|---:|
| SA | 108.000 | 108.000.000 | 2.000.000 | 110.000.000 |
| SB | 104.000 | 104.000.000 | 2.000.000 | 106.000.000 |
| SC | 98.000 | 98.000.000 | 1.000.000 | 99.000.000 |
| SD | 96.000 | 96.000.000 | 1.000.000 | 97.000.000 |

Evaluated cost =quantity×unit price+freight theo assumptions.

Không so108.000 với106.000.000. Một số là unit price, một số là total.

Nếu freight supplier-specific fixed charge được tính khác khi split, phải tính lại scenario. Không dùng giá trị tổng cho1.000 EA của một supplier để prorate freight mà chưa có căn cứ.

### 9.5. Technical consensus

| Supplier | Grader G1, weight60 | Grader G2, weight40 | Consensus |
|---|---:|---:|---:|
| SA | 90 | 85 | 88 |
| SB | 80 | 85 | 82 |
| SC | 96 | 91 | 94 |
| SD | 55 | 55 | 55 |

SA:

~~~text
(60×90 + 40×85) / (60+40)
= (5.400 + 3.400) /100
=88
~~~

SB:

~~~text
(60×80 + 40×85) /100
=82
~~~

SC technical đạt nhưng qualification pending. SD Qualified nhưng technical55<70.

Không gộp hai điều kiện thành một status “approved supplier” không rõ semantics.

### 9.6. Gate results trước ranking

| Supplier | Award qualification | Technical≥70 | Grading complete | Candidate cho award ranking |
|---|---|---|---|---|
| SA | Đạt | Đạt88 | Đạt theo dữ kiện | Có |
| SB | Đạt | Đạt82 | Đạt theo dữ kiện | Có |
| SC | Chưa đạt | Đạt94 | Đạt theo dữ kiện | Không, chờ qualification |
| SD | Đạt | Không đạt55 | Đạt theo dữ kiện | Không |

Eligible comparison set của price model =SA,SB.

Lowest eligible evaluated cost =106.000.000.

Không dùng97.000.000 của SD làm denominator cho price grades trong policy này. Nếu actual formula trong event dùng toàn submitted bids, kết quả sẽ khác; phải xác nhận comparison set trước khi gọi formula configured đúng.

### 9.7. Price grades của candidates

~~~text
SA =100×106.000.000/110.000.000
   ≈96,363636

SB =100×106.000.000/106.000.000
   =100
~~~

SC và SD vẫn được giữ trong bid/evaluation evidence với gate outcome; không gán price-grade0 để giả lập bị loại rồi cộng chung vào ranking, vì0 là một grade khác với “không eligible”.

### 9.8. Grades và weighted totals

| Candidate | Price | Technical | Delivery | Sustainability |
|---|---:|---:|---:|---:|
| SA | 96,363636… | 88 | 80 | 90 |
| SB | 100 | 82 | 95 | 80 |

SA:

~~~text
Commercial:     0,40×96,363636… =38,545454…
Technical:      0,35×88        =30,8
Delivery:       0,15×80        =12
Sustainability: 0,10×90        =9
Total:                         90,345454…
~~~

SB:

~~~text
Commercial:     0,40×100 =40
Technical:      0,35×82  =28,7
Delivery:       0,15×95  =14,25
Sustainability: 0,10×80  =8
Total:                   90,95
~~~

Display với hai chữ số:

| Candidate | Total display | Rank theo model |
|---|---:|---:|
| SB | 90,95 | 1 |
| SA | 90,35 | 2 |

Gap chính xác khoảng0,604545 điểm, không phải0,60 dùng để tính lại mọi bước.

Không gọi SB “được trao thầu” ngay sau ranking. Cần scenario, capacity/constraints, approval và actual award.

### 9.9. Check tính ổn định của quyết định

SB vừa có evaluated cost thấp hơn vừa có delivery grade cao hơn SA, nhưng technical/sustainability thấp hơn.

Bản ghi justification cần nói rõ các trade-offs này thay vì chỉ ghi “điểm cao nhất”.

Nếu hai scores rất sát:

- Kiểm grading evidence và arithmetic.
- Kiểm response version.
- Kiểm rounding/tie-break đã chốt.
- Xem sensitivity để hiểu quyết định, nếu policy cho phép.
- Không sửa weights nhằm đảo thứ tự sau khi xem kết quả.

Một sensitivity analysis không thay scoring model đã công bố. Nó chỉ cho approver thấy dependency của đề xuất vào assumptions.

### 9.10. Ba scenario học tập

**Scenario S1 – SB nhận100%**

~~~text
1.000×104.000 + freight2.000.000
=106.000.000
~~~

**Scenario S2 – SA nhận100%**

~~~text
1.000×108.000 + freight2.000.000
=110.000.000
~~~

**Scenario S3 – Split SB600 EA, SA400 EA**

~~~text
SB goods =600×104.000 =62.400.000
SA goods =400×108.000 =43.200.000
SB freight             2.000.000
SA freight             2.000.000
Total                 109.600.000
~~~

| Scenario | Allocation | Evaluated cost | Chênh với S1 |
|---|---|---:|---:|
| S1 | SB1.000 | 106.000.000 | 0 |
| S2 | SA1.000 | 110.000.000 | +4.000.000 |
| S3 | SB600 + SA400 | 109.600.000 | +3.600.000 |

S3 có hai fixed freights vì cả hai suppliers được award theo assumptions. Không lấy0,6×106m+0,4×110m=107,6m rồi bỏ qua việc freight bị tính lại.

Nếu split nhằm giảm supply concentration, justification cần nêu benefit và cost premium3.600.000. Total supplier scores không tự tạo “split scenario score” có nghĩa nếu chưa định nghĩa aggregation.

### 9.11. Approval routing của các scenarios

Theo policy học tập, cả S1/S2/S3 đều≥100.000.000:

~~~text
Scenario submitted
        ↓
Procurement Manager
        ↓ khi bước trước approve theo sequence đã thiết kế
Finance Approver
        ↓
Award outcome theo actual task result
~~~

Need-to-test:

- Runtime flow resolve đúng users.
- Finance không bị bỏ qua vì dùng sai project estimate.
- Value đúng của scenario version được submit.
- Deny ở bước nào không tạo final award cho scenario đó.
- Change allocation/cost sau deny cần resubmit theo process.
- No approver found không đi thẳng approved ngoài policy.

Không điền task state “Approved” vào workbook khi chưa có actual task evidence.

### 9.12. Scenario được chọn trong ca

Đề xuất học tập chọn S1 vì SB:

- Qua qualification/technical gates.
- Có total score cao nhất trong eligible set.
- Đủ capacity theo dữ kiện.
- Có cost thấp nhất trong candidates.
- Không có constraint bắt buộc split trong ca.

Đây là đề xuất để approval review, chưa phải award đã tạo.

Nếu Finance deny và yêu cầu bổ sung sensitivity/evidence, phải giữ task reason, hoàn thiện hồ sơ rồi submit version phù hợp. Không đổi state thủ công trong tracker.

### 9.13. Nếu SC hoàn tất qualification sau đó

Không tự động coi SC thắng chỉ vì99.000.000 thấp hơn106.000.000.

Cần xác định:

1. Qualification effective/status tại thời điểm quyết định có đáp ứng policy không.
2. Event rules/version có cho tiếp tục evaluation của bid SC không.
3. Gate evidence khác có còn valid không.
4. Price comparison set cần tính lại theo model đã chốt thế nào.
5. Scores/scenarios và approval package bị ảnh hưởng ra sao.
6. Có cần reapproval/re-evaluation cho toàn affected set không.

Nếu vẫn dùng cùng model sau thay đổi eligible set, lowest cost basis có thể đổi; vì vậy price grades của SA/SB cũng thay đổi. Không thêm SC vào ranking mà giữ các price grades cũ không cùng denominator.

Đây là nhánh change-control test độc lập; không cộng nó vào kết quả S1 đã tính ở baseline trước.

### 9.14. Downstream reconciliation

Nếu S1 được approved và award được tạo trong test:

- Award supplier phải là SB đúng ID.
- Award quantity1.000 EA.
- Unit-price/cost terms đúng scenario version.
- Total evaluated cost106.000.000 theo model của ca.
- Exported scope và target document values được kiểm theo integration mapping.
- Target supplier/BP/vendor ID liên kết đúng SB.
- Không có duplicate target document do retry.

Nếu PO chỉ chứa goods line104.000.000 và freight được map sang condition/document khác, không kết luận mismatch ngay từ một subtotal. Đối chiếu đúng mapping scope và full cost components.

Award và PO approvals có thể là hai luồng riêng. Không gọi approved sourcing award là approved purchasing document khi chưa có evidence từ đích.

## 10. Thiết lập approval và version controls có thể kiểm

### 10.1. Mẫu cấu hình review

| Control | Before | After đề xuất | Test |
|---|---|---|---|
| Participation minimum | Actual baseline | Registered trong ca | Eligible/ineligible response |
| Award minimum | Actual baseline | Qualified scope đúng | Pending qualification negative |
| Scoring | Actual baseline | Percentage-based, weights40/35/15/10 | Weight/score arithmetic |
| Team grading | Actual baseline | G1/G2 và weights60/40 | Consensus test |
| Technical gate | Actual baseline | ≥70 theo policy mapping | 69,99/70/70,01 |
| Consensus completion | Actual baseline | Required trước award | Missing grade negative |
| Publish approval | Actual baseline | Flow đã chốt | Publish pending/approve/deny |
| Award approval | Actual baseline | Procurement + Finance theo amount | Boundary routing |
| Override rights | Actual baseline | Theo policy | Unauthorized change |
| Integration | Actual baseline | Mapping được review | Award ↔ target reconciliation |

Không ghi “After=Yes” nếu control cần nhiều rules/parameters/template tasks. Nêu đủ dependencies.

### 10.2. Template version và runtime instances

Template mới không tự chứng minh existing events/registrations đã được nâng cấp. Cần:

- Phân biệt new instance từ version mới.
- Existing instances giữ gì.
- Upgrade path có được hỗ trợ và scope nào.
- Changes nào cần republish/resubmit.
- Evidence trước/sau upgrade.

Không dùng test event cũ để kiểm một template mới mà chưa xác nhận nó đã nhận cấu hình mới.

### 10.3. Conditions và field basis

Với amount approval:

- Field nguồn chính xác.
- Amount gồm/exclude components nào.
- Currency và conversion policy.
- Equality có thuộc nhánh cao hơn không.
- Blank/null hoặc invalid value được xử lý thế nào.
- Nhiều scenarios có tổng hợp hay từng scenario.
- Khi field đổi, task flow có reevaluate không.

Policy ca dùng≥100.000.000. Test riêng99.999.999,100.000.000 và100.000.001 VND với cùng scope.

Không dùng một test106 triệu để kết luận boundary100 triệu đúng.

### 10.4. Approval không có người xử lý

Test:

- Group rỗng.
- User inactive/không đủ quyền.
- Không map được category/region.
- Owner đồng thời là approver nhưng policy không cho tự duyệt.
- Delegation có/không hiệu lực.
- Người ở bước sau thấy task nhưng chưa active.

Ghi actual resolution và fallback. Một task không xuất hiện trong inbox của user không chứng minh task không được tạo.

Không thêm mình làm approver để test đi qua mà bỏ cấu hình routing sai.

### 10.5. Submission version và approval evidence

Hồ sơ cần nối:

~~~text
Event ID/version
Response/bid version
Scoring model/version
Scorecard/consensus submission
Scenario ID/version
Approval task ID/version
Approval decisions/timestamps
Award ID/result
Integration/target document IDs
~~~

Một file scorecard tải trước bid cuối không đủ để review scenario dùng bid mới. Ghi timestamp và source version.

Nếu approval PDF/summary có version, đối chiếu với actual scenario. Không re-use attachment của proposal cũ sau khi đổi supplier/quantity.

### 10.6. External approval và notifications

Nếu dùng Task Center hoặc external approval API, cần test task ID/version, approver identity, response result và synchronization. Một external system nhận request chưa chứng minh Ariba task đã approved.

Notification là tín hiệu; task state là evidence workflow. Email “approved” không thay actual task readback nếu status chưa đồng bộ.

Bài không gửi thông báo/invitations cho người thật hoặc suppliers; chỉ thiết kế expected flow.

## 11. Chẩn đoán khi kết quả không như thiết kế

### 11.1. Supplier không tham gia được

Kiểm:

1. Supplier record/contact đúng chưa.
2. Registration status và event participation minimum.
3. Business Network login/relationship theo registration type.
4. Invitation/event state/timing.
5. Prerequisite agreement và response access.
6. Qualification scope nếu participation rule dùng nó.
7. User/contact status và exact message.

Không tạo supplier record mới để né lỗi login/contact chưa rõ nguyên nhân.

### 11.2. Registered nhưng award bị chặn

Kiểm:

- Award minimum status.
- Qualification đúng commodity/region.
- Event/item-level eligibility scope.
- Effective/expiry/status refresh.
- Target grades và consensus submission.
- Mandatory evidence/task approvals.
- Actual event state và selected scenario.

Không nới participation threshold để xử lý award gate khác. Không tăng score để thay supplier qualification.

### 11.3. Score khác spreadsheet

Lần lượt so:

1. Guided hay classic scoring.
2. Percentage-based hay scoring type khác.
3. Overall weight của từng leaf content.
4. Grader weights và graders đã submit.
5. Grade0/blank/N/A semantics.
6. Pre-grade/override/consensus version.
7. Primary/alternative bid response đang dùng.
8. Formula comparison set và currency/UoM basis.
9. Display rounding so với stored precision.
10. Scorecard export timestamp.

Không chỉ sửa một cell spreadsheet để khớp màn hình; tìm khác biệt semantics.

### 11.4. Grader không thấy content

Kiểm project team, grading groups/content access, review task, event state và blind-grading setup.

Một user là approver không tự có quyền grade mọi section. Một user có site group phù hợp vẫn có thể thiếu assignment trong project/content.

Không cấp full access nếu mục tiêu chỉ là technical grading trong một section.

### 11.5. Award approval không chạy

Kiểm:

- Event có đúng Approval for Award task không.
- Task gắn đúng event/document chưa.
- Scenario đã submit bằng đúng action chưa.
- Project type/template version có đúng không.
- Conditions có match field values không.
- Flow có resolved approvers không.
- Site parameters có thay submission behavior không.
- Task đã có nhưng đang ở phase/predecessor nào.

Nếu không có award approval task, SAP có thể cho tạo award theo path không cần task đó. Không gọi đây là workflow defect trước khi kiểm template.

### 11.6. Award task approved nhưng kết quả khác proposal

Đối chiếu scenario/task version, allocations và timestamps. Kiểm có partial line-item approval, deny/rework hoặc scenario mới không.

Không gán approved label của task khác vào award hiện tại.

Nếu after-approval change không kích hoạt reapproval như policy mong muốn, ghi gap thiết kế/runtime và xử lý theo change process; không che bằng note.

### 11.7. Award có nhưng PO/contract chưa có

Kiểm:

- Award creation outcome.
- Export/integration action và message.
- Target-system response.
- Supplier/item/UoM/currency mappings.
- Required organization/account fields.
- Retry/duplicate controls.
- Target document status và approval riêng.

Không tạo target PO thủ công rồi để retry vẫn chạy mà không có đối chiếu duplicate risk và ownership rõ ràng.

### 11.8. Eligibility status thay đổi giữa approval

Giữ pre/post snapshots và xác định actual check timing. Nếu supplier hết qualification trước award/export, không dựa vào snapshot cũ để khẳng định vẫn eligible.

Nếu policy yêu cầu recheck mà site chưa tự thực hiện ở mốc đó, cần control bổ sung được phân công. Không nói một native rule bao phủ mọi thời điểm khi chưa test.

### 11.9. Issue record

~~~text
Object IDs and versions:
Known configuration:
Business policy:
Expected:
Observed:
Exact message/state:
Supplier qualification scope/timestamp:
Response/score/scenario/task versions:
Impact:
Next evidence:
Owner:
Decision: unresolved / confirmed root cause
~~~

Đừng gọi mọi sai khác là “Ariba lỗi”. Có thể là template inheritance, mapping, task conditions, version hoặc calculation basis.


## 12. Ma trận kiểm chứng từ registration đến award

### 12.1. Baseline độc lập

Registration, event và approval actions thay đổi trạng thái. Một test đã approve/deny không còn cùng baseline ban đầu.

Chuẩn bị:

- Test suppliers với IDs rõ.
- Template/version đúng.
- Event/response/scenario data độc lập hoặc lifecycle reset được hỗ trợ.
- User/group assignments được ghi.
- Required site features đã xác minh.
- Expected theo từng layer.
- Không gửi invitations hoặc awards thật trong bài.

Không dùng cùng supplier vừa bị disqualified ở test trước rồi gọi test sau là Qualified baseline nếu chưa có evidence cập nhật.

### 12.2. Matrix

| ID | Mục tiêu | Expected cần chứng minh | Observed |
|---|---|---|---|
| A01 | Duplicate supplier request | Possible match được review đúng; không tạo trùng chỉ để đi tiếp | NOT RUN |
| A02 | External registration | Supplier recipient đúng, questionnaires/tasks đúng template | NOT RUN |
| A03 | Internal registration | Internal recipient trả lời thay; evidence ghi đúng audience | NOT RUN |
| A04 | Missing required answer | Không completion ngoài policy; exact validation được ghi | NOT RUN |
| A05 | Required internal task | Predecessor/dependency thực sự ngăn completion sớm | NOT RUN |
| A06 | Registration approve/deny/more info | Status và task history đúng nhánh | NOT RUN |
| A07 | Registration update | Update flow đúng, không chỉ initial flow | NOT RUN |
| A08 | Registered, ERP sync pending | Hai status đọc riêng, không gọi replication thành công | NOT RUN |
| A09 | Participation minimum | Kiểm add/invite/respond riêng, exact outcome | NOT RUN |
| A10 | Award qualification pending | Không award ngoài eligibility policy | NOT RUN |
| A11 | Qualification sai region/commodity | Không dùng status của scope khác | NOT RUN |
| A12 | Hierarchical weights | Overall weights đúng và leaf contributions khớp100% trong ca | NOT RUN |
| A13 | Grader weights | Consensus đúng weighted average | NOT RUN |
| A14 | Missing grade | Không coi blank như0 hoặc completed khi chưa được định nghĩa | NOT RUN |
| A15 | Technical gate boundary | 69,99/70/70,01 theo policy và actual precision | NOT RUN |
| A16 | Cost formula | Cùng basis, denominator/comparison set đúng | NOT RUN |
| A17 | Publish approval | Event không publish ngoài configured gate | NOT RUN |
| A18 | Award approval amount boundary | Route dưới/bằng/trên threshold đúng field/currency | NOT RUN |
| A19 | Deny/resubmit | Version và flow mới phù hợp, không tái dùng approved label cũ | NOT RUN |
| A20 | Unauthorized override | User không được sửa grade/weight/approval ngoài scope | NOT RUN |
| A21 | Split scenario | Quantities100%, capacities và fixed costs tính đúng | NOT RUN |
| A22 | Status đổi trước award | Recheck/handling theo actual policy timing | NOT RUN |
| A23 | Award↔target integration | Supplier/item/quantity/value và IDs được nối đúng | NOT RUN |
| A24 | Retry | Không tạo duplicate award/target document ngoài expected | NOT RUN |

Feature không có trong scope được ghi N/A kèm lý do. Không ghi PASS cho một control chỉ nằm trong hướng dẫn thủ công nếu test mục tiêu là automated enforcement.

### 12.3. PASS và các kết luận khác

| Kết luận | Điều kiện |
|---|---|
| PASS | Input/configuration/version/actual outcome và evidence khớp expected hợp lệ |
| FAIL | Sai khác được chứng minh đủ context |
| INCONCLUSIVE | Thiếu status/version/field basis hoặc feature behavior chưa rõ |
| BLOCKED TEST | Không chạy được do data, environment hoặc quyền |
| NOT RUN | Chưa thực hiện |

Ví dụ A10 chưa PASS chỉ vì người dùng không thấy nút Award. Cần biết do eligibility, event state, permission hay grading chưa hoàn tất.

A18 không PASS nếu route đúng người nhưng condition đọc nhầm project estimate mà test data vô tình cùng amount với scenario. Cần test hai fields khác nhau để phân biệt basis.

### 12.4. Mẫu test record

~~~text
Test ID:
Realm / release / UI:
Solution/features:
Supplier ID and registration method:
Registration/qualification scope and timestamp:
Template ID/version:
Event ID/version:
Response version:
Scoring model/version:
Scenario ID/version:
Task ID/version:
User/group:
Input:
Expected business rule:
Expected system enforcement/manual control:
Observed: NOT RUN
Evidence:
Decision: NOT ASSESSED
Remaining action:
~~~

Giữ expected và observed riêng. Không tạo IDs hoặc timestamps giả để chứng minh đã chạy.

## 13. Thực hành triển khai và hồ sơ bàn giao

### 13.1. Thứ tự thực hiện

1. Chốt policy, scope và solution capabilities.
2. Inventory current templates/rules/groups/mappings.
3. Thiết kế registration và update workflows.
4. Thiết kế eligibility theo commodity/region.
5. Chuẩn hóa event content, cost basis và rubric.
6. Thiết kế weight hierarchy/grader model/gates.
7. Thiết kế scenarios và award approval routing.
8. Duy trì cấu hình trong môi trường được giao.
9. Save/publish/readback theo lifecycle.
10. Tạo runtime instances mới và chạy matrix.
11. Xử lý FAIL/INCONCLUSIVE liên quan.
12. Kiểm downstream mapping nếu thuộc scope.
13. Ghi remaining limitations và owners.

Không triển khai một scoring model mới vào event đang nhận bids mà chưa xác định event update/version và supplier-impact process.

### 13.2. Bằng chứng cấu hình

- Template IDs/versions và active scope.
- Questionnaire types, required/conditional fields và mappings.
- Task types, associated documents, predecessors và flows.
- Eligibility rules và commodity/region context.
- Scoring type, weights, grades/rubrics và formula definitions.
- Grader/team assignments và override rules.
- Site feature enablement cần thiết.
- Award routing basis/currency/boundaries.
- Integration mappings và target scope.

Một bảng requirements không thay actual configuration readback.

### 13.3. Bằng chứng runtime

- Registration invitation/submission/task results theo test method.
- Supplier status và qualification scope/timestamp.
- Event state/version và publish approval.
- Response versions được dùng.
- Individual/consensus grades và scorecard.
- Gate results và eligible comparison set.
- Scenario allocations/cost.
- Runtime approver flow và decisions.
- Award result.
- Integration/target-document readback.

Không dùng screenshot của supplier khác hoặc event version khác làm minh chứng.

### 13.4. Bàn giao cho người vận hành

Mẫu:

~~~text
Quy trình / scope:
Templates và versions:
Registration method / status controls:
Eligibility rules:
Scoring model / rubric:
Grader assignments / consensus:
Award scenarios / approval routing:
Integration:
Các tests đã chạy và result:
Các bước NOT RUN / N/A:
Known limitations:
Owner vận hành:
Owner cấu hình/support:
Evidence references:
~~~

Nếu technical gate đang được kiểm bằng approval review thay native block, ghi rõ. Người vận hành cần biết control nào tự động và control nào cần thực hiện/ghi evidence.

## 14. Bài tập thực hành độc lập

Dữ liệu sau là các ca mới, không cộng với RFP PK-01. Tất cả đều NOT RUN trên SAP. Giải trước khi đọc phần tự đối chiếu.

### 14.1. Bộ A – Registration và qualification

Supplier XA có:

- Supplier request approved.
- Hai external registration questionnaires.
- Questionnaire1 đã approved.
- Questionnaire2 đang request-more-information.
- Internal organization task chưa completed.
- Qualification cho commodity C-MRO/region R-NORTH đã có draft nhưng chưa approved.
- Không có ERP replication result.

Event yêu cầu Registered để participation và Qualified đúng scope để award.

Yêu cầu:

1. Có đủ evidence ghi XA Registered chưa?
2. Request approved có thay registration không?
3. Có đủ evidence ghi Qualified không?
4. Có thể ghi ERP vendor usable chưa?
5. Nêu evidence cần lấy trước khi kết luận participation/award outcome.

Không suy status từ tên supplier hoặc chỉ từ một questionnaire.

### 14.2. Bộ B – Hierarchy weights

Guided sourcing model giả định:

- Commercial40% tổng.
- Technical60% tổng.
- Technical có T1 weight25% trong parent và T2 weight75% trong parent.
- Grades: Commercial90, T1=80, T2=100.

Yêu cầu:

- Overall weights T1/T2?
- Total score?
- Vì sao không tính40%×90 +25%×80 +75%×100?
- Cần so field nào khi score hệ khác worksheet?

### 14.3. Bộ C – Grader weights và gate

Technical response được hai graders chấm:

- G1 weight70, grade80.
- G2 weight30, grade100.
- Technical gate≥85.
- Required grading đã submit.
- Supplier qualification đúng scope đã đạt.

Yêu cầu:

1. Consensus grade?
2. Gate đạt hay chưa?
3. Nếu G2 chưa submit, có được dùng grade0 tự động không?
4. Grader weight70 có phải global technical criterion weight70% không?

### 14.4. Bộ D – Price grades và weighted ranking

Hai eligible candidates, cùng quantity/currency/cost basis:

| Supplier | Evaluated cost | Technical grade | Delivery grade |
|---|---:|---:|---:|
| YA | 120.000.000 | 95 | 90 |
| YB | 100.000.000 | 80 | 95 |

Policy:

- Price grade=100×lowest eligible cost/cost supplier.
- Weights price50%, technical30%, delivery20%.
- Technical gate≥75.
- Mọi required approvals/qualification mới chỉ là preconditions đã đạt cho evaluation, chưa có award scenario approval.

Yêu cầu:

- Tính price grades và total scores.
- Rank candidates.
- Điểm cao nhất có nghĩa award đã tạo không?
- Nếu có third supplier cost80 triệu nhưng không Qualified, có tự dùng80 triệu làm denominator trong policy này không?

### 14.5. Bộ E – Gate trước ranking

Supplier Z1 có total score97 theo một bảng evaluation, nhưng chưa Qualified cho event region. Supplier Z2 Qualified và qua technical gate, total score91. Event award minimum yêu cầu Qualified.

Yêu cầu:

- Z1 có đủ điều kiện award không?
- Có nên tăng technical score Z1 để xử lý qualification pending?
- Cần làm gì nếu Z1 hoàn tất qualification sau khi approval package đã gửi?
- Có được gắn approved label của scenario Z2 sang scenario mới Z1 không?

### 14.6. Bộ F – Fixed freight trong split award

Requirement200 EA. Hai suppliers đều eligible và đủ capacity:

| Supplier | Unit price | Fixed freight khi nhận bất kỳ allocation nào |
|---|---:|---:|
| FA | 100.000 | 1.000.000 |
| FB | 98.000 | 1.200.000 |

Không có other costs/MOQ/price breaks.

Yêu cầu:

1. Cost nếu FA nhận200 EA?
2. Cost nếu FB nhận200 EA?
3. Cost nếu FA100 EA và FB100 EA?
4. Vì sao không lấy trung bình hai full-allocation costs để tính split?
5. Nếu muốn chọn split vì continuity, cần justification gì?

### 14.7. Bộ G – Approval boundary và versions

Policy giả định:

- Mọi scenario cần Procurement approver.
- Scenario evaluated cost≥50.000.000 VND cần thêm Finance.
- Đây là threshold inclusive.
- Route dùng scenario cost, không dùng project estimate.

Các independent tests:

| Câu | Scenario cost | Project estimate |
|---|---:|---:|
| G1 | 49.999.999 | 60.000.000 |
| G2 | 50.000.000 | 40.000.000 |
| G3 | 50.000.001 | 40.000.000 |

Yêu cầu:

- Expected flow từng câu?
- Vì sao hai field khác nhau có ích trong test?
- Scenario version1 được approved rồi đổi supplier ở version2: cần kiểm gì?
- Email approved của version1 có đủ cho version2 không?

### 14.8. Bộ H – Chọn bước xác minh

Nêu bước tiếp theo:

- H1: Internal user đã trả lời thay supplier nhưng tracker ghi supplier xác nhận.
- H2: Registered trong Ariba, target ERP chưa có ID.
- H3: Weight T1 hiển thị60% trong Technical parent35%; analyst dùng global60%.
- H4: Grader chưa submit, spreadsheet điền0.
- H5: Target grade70 đặt trên item total gồm cả price, nhưng business policy muốn technical-only70.
- H6: Publish approval đã approved, buyer nói award đã được duyệt.
- H7: Approval task có group tên Finance nhưng không có resolved approvers.
- H8: Scenario cost thay đổi sau deny nhưng attachment cũ được giữ.
- H9: Award đã có, integration message sent, chưa có target PO result.
- H10: SC qualification vừa approved, price grades của SA/SB vẫn dùng denominator cũ.
- H11: Line-item partial approval không enabled, approver ghi comment loại item20 nhưng bấm approve full scenario.
- H12: Event cũ dùng template version trước được dùng làm evidence cho version mới.

Không kết luận ngoài evidence.

## 15. Tự đối chiếu

### 15.1. Đáp án bộ A

Chưa đủ để ghi XA Registered chỉ từ dữ kiện. Questionnaire2 và internal required task còn pending; cần đọc actual registration status cùng task dependencies.

Supplier request approval là bước khác. Qualification draft chưa phải approved qualification đúng scope. ERP usability chưa được chứng minh vì không có target replication/organizational evidence.

Cần lấy:

- Actual registration status.
- Questionnaire/task outcomes và required dependencies.
- Qualification scope/status.
- Event participation/award rules.
- ERP integration/result nếu mục tiêu có kiểm đích.
- Runtime participation/award outcome khi test.

Không giả định event tự cho hay tự chặn chỉ từ mô tả; ghi expected theo policy và quan sát actual stage.

### 15.2. Đáp án bộ B

~~~text
T1 overall =60%×25%=15%
T2 overall =60%×75%=45%
~~~

Total:

~~~text
0,40×90 +0,15×80 +0,45×100
=36 +12 +45
=93
~~~

Không dùng25/75 như global vì chúng nằm trong Technical parent60. Công thức sai trong đề làm weights cộng140%.

So actual Overall weight/leaf content, scoring type và response/grade version, không chỉ nhìn local weights.

### 15.3. Đáp án bộ C

~~~text
Consensus=(70×80 +30×100)/(70+30)
         =(5.600+3.000)/100
         =86
~~~

86≥85 nên đạt technical gate theo dữ kiện.

Nếu G2 chưa submit, chưa được tự gán0. Kiểm actual consensus/default handling và required-grading completion.

Grader weight70 là ảnh hưởng của G1 trong consensus, không phải global contribution của technical criterion.

### 15.4. Đáp án bộ D

Price grades:

~~~text
YA=100×100/120=83,333333…
YB=100
~~~

Totals:

~~~text
YA=0,50×83,333333… +0,30×95 +0,20×90
  =41,666666… +28,5 +18
  =88,166666…

YB=0,50×100 +0,30×80 +0,20×95
  =50 +24 +19
  =93
~~~

Cả hai technical grades đều≥75. YB rank1, YA rank2 theo model.

Chưa có scenario approval/award evidence, nên chưa ghi awarded. Third supplier không Qualified bị loại khỏi eligible comparison set của policy này; không tự dùng80 triệu làm denominator.

Nếu implementation formula dùng tập khác, cần sửa mapping/model hoặc expected rõ ràng trước khi nghiệm thu.

### 15.5. Đáp án bộ E

Z1 chưa đủ award eligibility theo rule Qualified, dù score97.

Tăng technical score không giải quyết qualification pending. Qualification phải hoàn tất đúng process/scope và được kiểm tại thời điểm phù hợp.

Nếu Z1 hoàn tất sau submission:

- Giữ version/status timeline.
- Kiểm policy có cho re-evaluate bid này không.
- Cập nhật affected comparison set/scores/scenarios theo model.
- Kiểm resubmission/reapproval.
- Không tái dùng approved label của scenario Z2.

Một approval là quyết định trên proposal/version cụ thể, không phải quyền trao thầu bất kỳ supplier nào sau đó.

### 15.6. Đáp án bộ F

~~~text
FA200 =200×100.000 +1.000.000 =21.000.000
FB200 =200×98.000 +1.200.000  =20.800.000

Split =100×100.000 +100×98.000
       +1.000.000 +1.200.000
      =22.000.000
~~~

Trung bình full-allocation totals là20.900.000, không bằng split vì nó chỉ phản ánh một freight-equivalent trong cách lấy trung bình, trong khi split phát sinh cả hai fixed charges.

Nếu chọn split, cần giải thích cost premium so với single source, continuity benefit và constraints. Không tuyên bố split “rẻ hơn” khi arithmetic cho22 triệu.

### 15.7. Đáp án bộ G

| Câu | Expected flow |
|---|---|
| G1 | Procurement; chưa thêm Finance theo scenario threshold |
| G2 | Procurement + Finance |
| G3 | Procurement + Finance |

Project estimates cố ý khác scenario costs để phát hiện route đọc nhầm field.

Version2 đổi supplier cần kiểm actual task/version, resubmission/reapproval behavior và policy về approved proposal changes. Email version1 không đủ evidence version2 đã approved.

Không suy native system tự restart mọi change nếu chưa test.

### 15.8. Đáp án bộ H

| Câu | Bước xác minh tiếp |
|---|---|
| H1 | Sửa evidence audience theo actual internal registration; kiểm nguồn xác nhận supplier nếu cần |
| H2 | Kiểm mapping/messages/target IDs, giữ registration và replication statuses riêng |
| H3 | Dùng overall35%×60%=21%, so actual hierarchy |
| H4 | Kiểm required submission và blank handling; không tự đổi blank thành0 |
| H5 | Kiểm Total grade node/rule semantics; thiết kế technical gate đúng, không giả định total gate thay thế |
| H6 | Mở Approval for Award task/scenario version; publish approval là lớp khác |
| H7 | Kiểm group membership/condition/fallback và active flow |
| H8 | Đồng bộ scenario/task/attachment version trước resubmit |
| H9 | Kiểm integration response và target PO/contract readback |
| H10 | Tính lại affected eligible comparison set theo policy nếu re-evaluation được phép |
| H11 | Đối chiếu actual approval scope; comment không tự loại item khi feature không hỗ trợ |
| H12 | Tạo/readback instance đúng version hoặc xác nhận upgrade scope |

Các câu đều cần actual state và đúng object/version. Chưa xác minh thì ghi unresolved hoặc INCONCLUSIVE, không gắn PASS chỉ vì quy trình có vẻ hợp lý.

## 16. Mẫu kết luận Functional

~~~text
Scope/realm/features:
Registration template/version và method:
Supplier status/qualification scope tại thời điểm kiểm:
Event template/version:
Participation/award eligibility rules:
Scoring type, weights, rubric và grader model:
Gate outcome:
Response/scorecard versions:
Scenario allocations/cost:
Approval task/version/flow/results:
Award result:
Integration/target documents:
Evidence:
Các bước NOT RUN / limitations / remaining owner:
~~~

Trong ca chính, SA và SB qua gates; SB dẫn đầu eligible ranking với90,95 điểm. S1 đề xuất SB1.000 EA, cost106.000.000 VND, cần Procurement và Finance theo policy giả định. Những con số đó chưa chứng minh task đã approved hoặc award/PO đã được tạo.

Một cấu hình hoàn chỉnh phải giữ được chuỗi giải thích từ supplier status, response, grade và scenario đến approval/result. Khi mỗi layer có đúng scope, version và evidence, người review mới xác nhận được vì sao supplier được hoặc chưa được nhận thầu.
