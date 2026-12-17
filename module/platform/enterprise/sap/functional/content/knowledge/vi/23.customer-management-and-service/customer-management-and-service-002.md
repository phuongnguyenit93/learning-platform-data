# Cấu hình giai đoạn lead, opportunity, trách nhiệm bán hàng và điều kiện chuyển báo giá hoặc đơn bán

Đổi một lead sang “Hot” không tự chứng minh được tạo quotation. Đưa opportunity tới “Proposal” cũng chưa bảo đảm có customer master, product, pricing và người phê duyệt hợp lệ. Một luồng bán hàng kiểm soát được cần liên kết **trạng thái, sales phase, trách nhiệm, dữ liệu và hành động chuyển tiếp**, rồi kiểm chứng actual behavior ở từng bước.

Bài hướng dẫn cấu hình và đối chiếu những lớp đó trong SAP Functional. Kết quả cần giải thích được ai đang chịu trách nhiệm, vì sao một giao dịch được hoặc chưa được chuyển, successor document nào đã được tạo và dữ liệu nào được mang sang. Giá trị pipeline, sales order và doanh thu kế toán được đọc riêng theo đúng nghĩa.

## 1. Mục tiêu và lựa chọn giải pháp

### 1.1. Sau bài học

Người học có thể:

1. Phân biệt lead status, qualification, opportunity lifecycle và sales phase.
2. Thiết kế sales cycle có mục tiêu, evidence và exit criteria rõ.
3. Cấu hình hoặc kiểm tra responsibility routing, party roles và organizational data.
4. Phân biệt owner, sales employee, team, manager, territory và quyền truy cập.
5. Chọn conversion action theo dữ liệu, trạng thái và product capability.
6. Tách tạo quote draft, approval, gửi quote, customer acceptance và tạo order.
7. Kiểm source→target references, quantities, pricing và organizational mappings.
8. Xử lý direct order, quote revisions, reassignment và duplicate conversions.
9. Kiểm handoff sang S/4 HANA mà không gọi request thành công là order đã tồn tại.
10. Viết test, evidence và expected/actual cho positive/negative cases.

### 1.2. Product scope của bài

Main dùng **SAP Sales Cloud Version 2** cho lead và Guided Selling/opportunity. Quote/order follow-up dùng capabilities có trong tenant; handoff sang SAP S/4 HANA là một nhánh tích hợp được chuẩn bị riêng.

Không lấy configuration menu của SAP Cloud for Customer đời trước, SAP CRM, Business By Design hoặc S/4 HANA for Customer Management để mô tả như cùng một sản phẩm. Một hệ thống chỉ có S/4 HANA Sales cũng không tự có toàn bộ lead/opportunity workspace của main.

SAP mô tả Guided Selling quản lý opportunity qua sales phases, activities, team và related entities; playbooks hỗ trợ người bán trong tiến trình đó. [Guided Selling — SAP Help](https://help.sap.com/docs/CX_NG_SALES/ea5ff8b9460a43cb8765a3c07d3421fe/cf039befd3b24441b36f1d49b068d182.html).

Không có PRACTICE_CONTEXT được cung cấp cho lượt này. **CS232** là tình huống học tập tự chứa; không tái dùng hợp đồng, số liệu hoặc quy tắc của các bài khác.

### 1.3. Phiếu chốt scope

~~~text
Product/deployment/release và tenant:
Lead/Opportunity/Guided Selling capabilities:
Sales cycle/opportunity type/statuses:
Quote/order creation modes và integration architecture:
Native quote hoặc external CPQ/ERP quote:
Accounts/contacts/products/employees/org/territory:
Responsibility determination và manual overrides:
Business roles/access restrictions:
Party schemas và required-data consistency:
Playbook/validation/approval capabilities:
Quote approval availability, fields và currency rules:
Source→target mappings và systems of record:
Pricing/ATP/credit/tax ownership:
Output/customer acceptance process:
Retry/duplicate-handling contract:
Roles/cutoff/timezone/lab authority:
Unsupported steps và simulation/manual-control limitations:
~~~

Nếu một gate chưa có capability để enforce, ghi điều đó trước test. Có thể dùng controlled review trong lab nhưng không gọi là native system block.

### 1.4. Bốn lớp cần kiểm chứng

| Lớp | Câu hỏi |
|---|---|
| Process design |Business muốn chuyển ở điều kiện nào? |
| Configuration |Status/cycle/routing/party/approval rules đã được thiết lập gì? |
| Execution |User, API hoặc job thực hiện action nào trên object/version nào? |
| Readback |Source/successor/status/owner/data/log thực tế có đúng không? |

Một requirement trong tài liệu không tự là system behavior. Một button xuất hiện không chứng minh business gate đã đủ. Một target number chưa chứng minh đúng quantity, parties hoặc S/4 HANA order.

## 2. Các khái niệm phải tách

### 2.1. Lead và opportunity

Lead ghi nhận một đầu mối có khả năng phát triển thành giao dịch: nguồn, nhu cầu ban đầu, account/contact, qualification và người xử lý.

Opportunity đại diện cho một khả năng bán cụ thể: business need, products, estimated value, close date, stakeholders, competitors, sales cycle và team. Một account có thể có nhiều opportunities hợp lệ cho các nhu cầu khác nhau.

Không tạo một opportunity mới chỉ vì cùng lead được mở lại sau timeout mà chưa tra predecessor/successor. Ngược lại, đừng gộp hai nhu cầu độc lập chỉ vì cùng customer name.

### 2.2. Status, qualification và phase

| Thuộc tính | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| Lead status |Vị trí xử lý/lifecycle của lead |Mức độ hấp dẫn hoặc đủ dữ liệu order |
| Lead qualification |Đánh giá mức phù hợp/quan tâm, ví dụ Warm/Hot theo tenant |Approval hoặc customer commitment |
| Lead score |Chỉ báo ưu tiên theo model/rule |Quyền bỏ qua qualification evidence |
| Opportunity lifecycle status |Open, won, lost hoặc trạng thái tương đương |Đã GI, billed hoặc nhận tiền |
| Sales phase |Bước bán hàng trong sales cycle |Mọi task/gate đã được enforce |
| Probability |Ước lượng dùng phân tích/forecast |Revenue accounting hoặc bảo đảm thắng |
| Forecast category |Cách quản trị phân loại dự báo nếu dùng |Một synonym của phase/lifecycle |

Tên nhãn phụ thuộc tenant. Ghi exact field/code/label trong evidence, không chỉ “stage 3”.

### 2.3. Sales cycle và sequence

Cycle nhóm các phases theo methodology cho loại opportunity. Sequence giúp sắp thứ tự hiển thị/process model, nhưng không tự chứng minh không thể nhảy phase.

Stall-day threshold giúp phát hiện chậm; không là due-date legal hoặc action tự đóng deal. Probability theo phase là default/assumption được quản lý, không số khách cam kết mua.

### 2.4. Tạo, approve, gửi và chấp nhận quote

~~~text
Opportunity đủ dữ kiện để tạo quote draft
→ quote pricing/consistency đủ
→ approval theo policy nếu applicable
→ output/gửi quote theo process
→ customer acceptance của đúng version
→ tạo order khi các gates khác đạt.
~~~

Approval nội bộ khác customer acceptance. Tạo draft khác gửi ra ngoài. Customer nói đồng ý với quote cũ không tự chấp nhận giá/quantity version mới.

### 2.5. Opportunity Won khác order fulfillment

Won là kết quả bán theo quy ước quản trị. Nó không tự tạo inventory movement, invoice, AR hoặc revenue.

Order đã save cũng có thể bị credit/delivery block hoặc chưa được xác nhận supply. Bài dừng ở successful handoff/readback của order; delivery, GI, billing và accounting cần processes/evidence riêng.

## 3. Case CS232: một nhu cầu, một chuỗi có thể truy vết

### 3.1. Dữ kiện main

| Dữ kiện | Giá trị giả lập |
|---|---|
| Existing account/contact |ACC232 / CT232, contact thuộc account đúng |
| Lead |LD232, nguồn EXPO232 |
| Lead attributes |Region EAST, product group GRP232, business need confirmed |
| Sales organization/area |S232 / D20 / V20 |
| Sales unit/team |UNIT-E232 / TEAM-E232 |
| Lead owner |SDR-E232 |
| Responsible sales employee opportunity |AE-E232 |
| Manager/approver |MGR-E232 |
| Product |MAT232,10 EA |
| Initial estimated value |10.000.000 VND, không tax trong fixture |
| Commercial quote |1.000.000 VND/EA, trade discount 12%, net 8.800.000 |
| Quote/order aliases |QT232-R1 / SO232 |
| Main path |Lead→opportunity→native quote→follow-up order |
| Integration extension |SO232 hoặc quote tạo target S/4 order theo integration scope đã chọn |
| Opportunity win rule của lab |Chỉ Won khi order handoff đã được xác minh theo main |
| Other scope |Không payment, inventory, billing, revenue posting trong case |

Codes là aliases, không ép tenant dùng technical keys giống bảng. Sales-area values và parties phải tồn tại hợp lệ trong lab.

### 3.2. Lead business statuses

| Alias | Mục tiêu | Exit evidence của fixture |
|---|---|---|
| L-NEW |Ghi nhận đầu mối |Source, contactable details và triage owner |
| L-WORK |Xác minh nhu cầu |Account/contact match, need và next action |
| L-QUAL |Đủ điều kiện chuyển deal |Fit, scope, decision contact, timing, owner và no unresolved duplicate |
| L-NURTURE |Chưa tới thời điểm |Reason và next-review date |
| L-DISQ |Không phù hợp |Reason, owner và lịch sử xử lý |
| L-CONVERTED |Đã có successor theo action |Opportunity reference và actual conversion state |

Các aliases phải được map tới internal statuses/actions được product hỗ trợ. Không tự viết L-CONVERTED vào field để giả đã conversion.

Qualification của LD232 đi Warm→Hot sau evidence; đó là field riêng với status L-WORK→L-QUAL.

### 3.3. Sales cycle CYC232

| Seq | Phase alias | Probability lab | Evidence để đi tiếp |
|---|---|---:|---|
| 10 |Discover |20% |Need, account/contact, owner, next activity |
| 20 |Qualify |40% |Scope 10 EA, budget/timing, decision process, sales area |
| 30 |Propose |60% |Product/pricing basis và quote draft có reference |
| 40 |Negotiate |80% |Quote version, approval/customer feedback, next commitment |

Terminal Won/Lost thuộc lifecycle, không bắt buộc thêm một phase giả vào cycle để thay status.

Probability values là rule lab. Không gọi chúng là SAP defaults. Nếu tenant cho override, ghi policy/role và readback thay vì assume phase luôn ghi đè mọi probability.

### 3.4. Trách nhiệm của fixture

| Vai trò | Người/nhóm | Trách nhiệm |
|---|---|---|
| Lead triage/qualifier |SDR-E232 |Xác minh account/contact, need và qualification evidence |
| Deal owner/sales employee |AE-E232 |Opportunity, phases, quote content và handoff |
| Sales team |TEAM-E232 |Coverage/collaboration theo scope |
| Solution specialist |SE232 |Product/scope review, khi được thêm vào deal |
| Manager/approver |MGR-E232 |Internal commercial approval theo policy |
| Master-data owner |MD232 |Account/contact/product/org mappings |
| Order desk |OD232 |Order completeness và target-system checks |
| Integration owner |INT232 |Request/message/target refs và recovery |

Một người có thể có nhiều roles trong lab nhưng việc test access/approval cần actors phân biệt. Không mặc định owner có quyền approve quote của chính mình.

### 3.5. Quote policy của lab

Commercial arithmetic:

~~~text
10 EA×1.000.000=10.000.000.
Discount 12%=1.200.000.
Net 8.800.000 VND.
~~~

Policy:

- Tạo draft sau qualification và dữ liệu commercial tối thiểu.
- Quote net từ 8.000.000 VND trở lên cần manager approval.
- Discount 12% được manager review như một phần evidence.
- Chỉ gửi/order từ active version có approval phù hợp và customer acceptance đúng version.
- Product/account/sales data consistent và target mappings đủ.
- Không có duplicate/pending order request của cùng business acceptance.

Đây là business requirement của fixture. Native approval fields/availability phải được kiểm; không giả định item discount condition 12% luôn là một approval-rule operand được hỗ trợ.

### 3.6. Checkpoints main

| Mốc | Sự kiện | Expected |
|---|---|---|
| C0 |LD232 mới |Routing tới SDR-E232/team E, không successor |
| C1 |Qualification đủ |L-QUAL/Hot, account/contact đúng, gates có evidence |
| C2 |Convert |Một opportunity OP232 cho nhu cầu main, source link giữ |
| C3 |Qualify phase |Estimate 10 triệu/probability 40%, weighted 4 triệu theo lab |
| C4 |Quote draft R1 |QT232-R1 net 8,8, reference OP232, approval chưa xong |
| C5 |Approve vàaccept |MGR review, active R1, customer acceptance 10 EA/net 8,8 |
| C6 |Follow-up order |SO232 10 EA/net 8,8 và source/version references |
| C7 |Handoff verified |Target state đúng nếu integration trong scope; Won theo rulelab |

Request sent không đủ C7. Native local order creation và external target order creation là hai steps khác khi architecture dùng cả hai.

## 4. Thiết kế gates có thể kiểm tra

### 4.1. Bốn mức control

| Mức | Ví dụ | Acceptance cần có |
|---|---|---|
| Guidance |Playbook/task gợi ý gọi khách |Activity xuất hiện đúng phase/owner |
| Consistency |Required party/product field |Actual inconsistency/message và ảnh hưởng action |
| Approval |Manager review quote |Approver/status/log/scope/version đúng |
| Enforced action validation |Không tạo order thiếu acceptance |Action bị chặn ở intended UI/API, không chỉ checklist |

Một màu cảnh báo không là hard stop. Mandatory field có thể cho save draft nhưng làm document inconsistent; phải test exact lifecycle action thay vì assume save luôn bị chặn.

### 4.2. Gate matrix của main

| Action | Business prerequisites | Evidence quyết định |
|---|---|---|
| Lead→opportunity |L-QUAL, account/contact fit, need, owner, no unresolved duplicate |Qualification record vàsource/successor checks |
| Discover→Qualify |Scope vàdecision process đủ |Structured fields/notes/tasks theo mapping |
| Tạo quote draft |Products/org/parties vàpricing basis |Consistent source vàproposal/readback |
| Gửi quote |Active version, pricing đủ, approval theo policy |Approval log/output state |
| Quote→order |Customer accepts current approved version, order data đủ |Acceptance/reference/quantity/price/version |
| Direct order |Exception policy đủ cùng commercial controls |Authority vàcapability riêng |
| Won |Handoff/order evidence theo main |Target ID/readback vàdecision history |

Không mọi business prerequisite đều có standard switch. Configuration record phải ghi nơi enforce và fallback nếu có.

### 4.3. Enforce ở action nào?

Quote draft có thể được tạo để hoàn thiện dữ liệu trước approval. Gate gửi/order khác gate draft.

Nếu test chỉ kiểm không thể đổi phase nhưng API vẫn create order thiếu acceptance, control chưa đạt business objective. Test channels thực sự trong scope, không mở rộng tùy ý tới mọi API của product.

Nếu không có supported rule/enforcement cho gate, ghi control thủ công/extension requirement và BLOCKED native-enforcement test. Không claim dropdown sequence giải quyết business validation.

### 4.4. Evidence không phải checklist tick giả

“Budget confirmed” cần source/date/owner hoặc value/range được business chấp nhận. “Customer accepted” cần đúngquote/version/scope, không chỉ task completed.

Không tự tạo email/khách ký giả. Lab dùng explicit fixture evidence; tenant actual cần business data được phép.

## 5. Cấu hình lead: status, qualification và conversion

### 5.1. Chuẩn bị trước khi sửa settings

Chụp baseline của exact lead settings, roles và data dependencies. Xác nhận admin có quyền cấu hình, người dùng có app/action và scope đọc/ghi phù hợp.

SAP Sales Cloud Version 2 có settings cho lead statuses gắn internal statuses, qualifications, sources, party schema và routing tới employees/teams. Routing được mô tả cho lead creation; không suy mọi field change tự reroute existing leads. [Configure Leads — SAP Help](https://help.sap.com/docs/CX_NG_SALES/348d3cace0eb4146a4af6e018cbbb88c/b3200fac79ae4608ab4c758ff05005d2.html).

Trong tenant, tra nhóm Leads ở System Settings/All Settings theo release. Không mở Fine-Tuning của C 4 C đời trước rồi coi đó là menu Version 2.

### 5.2. Status record cần giữ

~~~text
Business alias/description:
Technical code hợp lệ:
Internal-status mapping:
Initial/active:
Sequence/display:
Allowed conversion actions nếu capability có:
Reason codes:
Data/consistency prerequisites:
Editable/terminal behavior theo action:
Existing records affected:
Owner và change reference:
~~~

Main chỉ có một initial business status L-NEW. Đừng đánh dấu nhiều statuses như initial để phụ thuộc thứ tự không rõ.

Codes phải theo constraints của release; không sử dụng reserved codes để bắt chước labels trong bài. Business aliases L-NEW/L-QUAL không phải literal numeric SAP keys.

### 5.3. Status sequence không là workflow hoàn chỉnh

Danh sách thứ tự hiển thị không tự xác định mọi transition được phép. Cần thử:

- L-NEW→L-QUAL khi thiếu qualification evidence.
- L-NURTURE→L-WORK khi đến review date.
- L-DISQ→working/reopen nếu policy cho.
- Convert ở L-QUAL và ở status không đủ.
- Chỉnh fields của converted record theo actual supported behavior.

Nếu native field cho chọn trạng thái tự do hơn requirement, ghi gap/control design. Không sửa data để làm test vừa khớp mong muốn.

### 5.4. Qualification và source

Source EXPO232 giữ origin của lead, không bị đổi thành nguồn của sales rep sau reassignment. Qualification Warm/Hot thể hiện review của lead, không tự là lifecycle conversion.

Lead score có thể hỗ trợ ưu tiên nhưng main gate dựa evidence. Không chọn score threshold tự nghĩ ra như rule của SAP. Nếu tenant dùng scoring model, ghi model/version/field và limitation.

### 5.5. Account/contact identification

LD232 dùng existing ACC232/CT232. Trước convert:

1. Search exact organization/customer identity vàcontact relationship.
2. Kiểm account/contact active/usable theo process.
3. Xác nhận không tạo duplicate do tên viết khác.
4. Kiểm relevant organization/sales data.
5. Ghi selected I Ds vàreason nếu tạo mới theo allowed process.

Prospect account trong CRM chưa tự là business partner/customer đủ sales-area data ở ERP. Conversion thành opportunity không tự cấp credit, payer hoặc tax data choorder.

### 5.6. Conversion policy của main

Main mong một OP232 cho một nhu cầu LD232, nhưng đó là control của fixture, không product guarantee.

SAP Version 2 có thể convert một lead nhiều lần; action còn xuất hiện sau conversion không tự là bug. [KBA 3335357 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3335357).

Do đó trước retry hoặc tạo deal mới, tra related opportunities vàbusiness scope. Một second opportunity hợp lệ cần purpose riêng vàlink/reason, không chỉ dựa button vẫn enabled.

### 5.7. Không dùng conversion như move/xóa dữ liệu

Conversion tạo successor vàreferences theo action. Không tự xóa lead để count pipeline chỉ còn một object.

Sau conversion, đọc actual source status, successor I Ds, account/contact, owner, sales area, products vàdates. Không assume mọi field copy hoặc source changes tự sync sang OP232.

Lead activity history vàopportunity history có thể khác scopes; giữ trace theo references, không copy lại tất cả như events mới.

## 6. Routing và trách nhiệm bán hàng

### 6.1. Decision table của lab

Thiết kế predicates không overlap:

| Rule alias | Điều kiện business | Owner | Sales employee/team |
|---|---|---|---|
| R-KEY |Account=ACC-KEY232 |SDR-K232 |AE-K232/TEAM-K232 |
| R-EAST |Account khác ACC-KEY232, region EAST, group GRP232 |SDR-E232 |AE-E232/TEAM-E232 |
| R-WEST |Account khác ACC-KEY232, region WEST, group GRP232 |SDR-W232 |AE-W232/TEAM-W232 |
| R-TRIAGE |Không thuộc ba scopes trên |TRIAGE232 |Team review trước successor |

Đây là ruleset yêu cầu, không khẳng định engine luôn dùng “first match wins”. Kiểm actual matching/priority behavior nếu rules overlap; ưu tiên loại overlap bằng conditions rõ khi phù hợp.

LD232 thuộc R-EAST nên expected SDR-E232/AE-E232/TEAM-E232. Missing region không được silently assign EAST chỉ vì đó là default tiện lợi.

### 6.2. Rule lifecycle

1. Xác định input attributes thực tế của routing table.
2. Xác minh employee/team/org I Ds vàeffective validity.
3. Nhập minimal conditions/results trong supported UI.
4. Save/apply vàactivate đúng ruleset.
5. Test từng disjoint branch vàfallback.
6. Readback assignment trên newly created lead.
7. Ghi version/change reference vàactivated state.

Rule draft chưa activate không chứng minh runtime đã dùng. Routing-to-employee vàrouting-to-team có thể là separate configurations; kiểm cả expected result, không suy một cái tạo luôn cái còn lại.

### 6.3. Existing lead vàrerouting

Lead created trước activation hoặc manually reassigned có thể không tự chạy lại rule. Chốt event nào trigger determination: new creation, explicit action, field update hoặc integration step theo product.

Clone ROUTECHANGE232:LD232 đang EAST, region đổi WEST. Expected phải được owner chốt:

- Giữ manual owner vàtạo reassignment task?
- Explicit reroute chọn WEST?
- Automatically redetermine nếu feature/rule hỗ trợ?

Không tự hứa change region luôn đổiowner. Read actual/history vàtest policy đã xác nhận.

### 6.4. Manual override

Nếu sales manager reassign từ AE-E232 sang AE-B232, ghi reason, effective date vàrelated open tasks/quotes.

Một routing job chạy lại không được ghi đè valid override tráipolicy. Configuration cần precedence/override handling hoặcmanual-control gap rõ.

Không change lead owner để tự lấy quyền approve quote. Responsibility change vàauthorization approval là hai layers.

### 6.5. Employee validity vàabsence

Owner phải là active employee/user hợp lệ trong tenant/org/time range. Team có người nhưng không córesponsible actor cho next action vẫn là gap.

Clone ABSENT232:AE-E232 hết hiệu lực trước create. Expected fallback/escalation phải được thiết kế; không để giao dịch orphan rồi báo routing PASS vì textfield cóname cũ.

Substitution cho absence cần explicit scope/dates/permission. Không tự chuyển toàn customer history sang substitute.

### 6.6. Owner, sales employee vàsales team

Owner là accountability ởobject; responsible sales employee/team có thể được determine riêng; collaborators không tự là owners.

Một opportunity có 3 team members không có nghĩa 3 independent deals hoặc mỗi người được toàn estimated value trong company pipeline.

Nếu córevenue-credit split/commission, key riêng vàsumweights theo policy; không cộngfull 10 triệu cho từngmember làm 30 triệu sales.

### 6.7. Organization vàterritory

Sales organization/sales unit/channel/division quyết định business scope/data mapping. Territory là coverage dimension nếu used; không thay sales area bằngterritoryname.

Account territory vàowner có thể được determine từdifferent inputs. Kiểm consistency vàexceptions, không assume account owner luôn làdeal owner.

### 6.8. Handoff lead→opportunity

Chốt owner transition:

~~~text
LD232:SDR-E232 chịu qualification.
OP232:AE-E232 chịu deal progression.
Manager:MGR-E232 chịu escalation/approval.
Source lead vàsuccessor giữrelationship.
Open qualification tasks: close/transfer theo policy, không duplicate hoạt động.
~~~

Main không yêu cầu lead owner tự đổi sang AE sauconversion. Đọc actual cảsource vàtarget; assignment rules của hai objects có thể khác.

## 7. Party schema và quyền truy cập

### 7.1. Parties nội bộ và bên ngoài

Fixture cần account, contact, owner, responsible employee và team/manager theo object. Approver có thể được xác định bằng approval rule thay vì một party field, tùy thiết kế.

Chỉ thêm role khi product/schema hỗ trợ. Một custom label “Approver” trong sales team không tự cấp permission hoặc gán approval task.

### 7.2. Required party và consistency

Tài liệu shared party processing mô tả mandatory party có thể làm transaction inconsistent thay vì ngăn lưu mọi draft; follow-up action có thể bị hạn chế. Test exact behavior của Sales Cloud Version 2 object/release. [Configure Party Processing — SAP Help](https://help.sap.com/docs/CX_NG_SVC/56436b4e8fa84dc8b4408c7795a012c4/34eb66891c854735adb0a65158523148.html).

Không dùng Mandatory=true làm proof create-order gate đã enforce. Test draft save, consistency và follow-up riêng.

### 7.3. Access không suy từ ownership

| Control | Câu hỏi |
|---|---|
| App/business-service access |User có được mở Lead, Guided Selling, Quotes, Orders không? |
| Object-data scope |User xem/sửa objects thuộc organization, team hoặc territory nào? |
| Action permission |Có convert, reassign, approve hoặc create follow-up không? |
| Field restrictions |Có sửa amount, owner, status hoặc approval fields không? |
| Administration |Có được sửa configuration hay chỉ runtime data? |

Team membership không thay business role/restrictions. Admin thấy button nhưng sales rep không thấy chưa chứng minh status configuration sai.

### 7.4. Actors để kiểm chứng

- SDR-E232 qualify/convert trong scope, không sửa global routing.
- AE-E232 quản lý deal/quote draft; policy main không cho tự phê duyệt.
- MGR-E232 approve/reassign trong authorized scope.
- AE-W232 không được xem/sửa EAST deal nếu access policy không cho.
- OD232 kiểm order handoff, không tự ghi customer acceptance.
- INT232 đọc messages theo integration role, không approve commercial terms.

Đây là expected role matrix của lab. Actual tenant cần capability/role verification; không giả định mọi triển khai tách actors giống nhau.

### 7.5. Delegation và audit

Approval substitute cần delegation hợp lệ và actual task history. Read access không phải approval authority.

Reassignment có thể đổi worklist, notifications hoặc next task. Đọc object history/tasks và responsibility report. Không xóa former owner khỏi history để làm mất người xử lý cũ.

## 8. Cấu hình opportunity cycle và playbooks

### 8.1. Cycle records

V 2 Setup Guide mô tả sales cycles/phases, sequence, probability, slow/stall thresholds, default và activation. [Set Up Guide for SAP Sales Cloud Version 2](https://help.sap.com/doc/21aeb6bd07ae450cbd8e0427487dfe4a/CSS_SHIP/en-US/df80fae25b4c4132b2643a50a3fdfee9.pdf).

Dùng CYC232 cho opportunity type đã chốt. Readback phases 20/40/60/80%, sequence và active cycle. Không đổi global default cho mọi types chỉ để test một case.

### 8.2. Exit criteria

| Phase | Evidence fixture | Owner bước tiếp |
|---|---|---|
| Discover |Need, account/contact, no unresolved duplicate, scope sơ bộ |AE-E232 |
| Qualify |10 EA, budget/timing, decision process, sales area |AE-E232+SE232 |
| Propose |Product/price basis, quote R1, approver determination |AE-E232 |
| Negotiate |Approval, current version, customer feedback, next commitment |AE-E232/MGR |
| Terminal decision |Order handoff hoặc lost reason theo policy |AE-E232/MGR |

Map fields, tasks, surveys hoặc attachments theo available features. Không tự khẳng định một task condition là native hard validation của phase.

### 8.3. Playbook guidance

Activities nên có owner, due date, completion evidence và phase context. Task Qualify “confirm 10 EA scope” khác task Propose “review quote R1”.

Completed task không tự chứng minh customer accepted quote. Playbook recommendation không luôn chặn phase change. Ghi riêng nơi enforce business gate.

### 8.4. Probability và forecast

C3 estimate 10.000.000×40%=weighted 4.000.000. Nếu quote net 8.800.000 được lấy làm estimate tại phase 60% theo policy đã chốt, weighted 5.280.000.

Cần chỉ ra estimated value lấy từ đâu và cập nhật bằng action/rule nào. Không giả định tạo quote luôn đồng bộ opportunity amount/probability ngay.

Probability 100% ở Won chỉ là forecast classification của lab, không recognized revenue 8,8 triệu. Lost deal không tạo accounting credit memo.

### 8.5. Regression và reopen

Nếu negotiation gặp scope change, policy có thể cho quay lại Qualify/Propose. Giữ reason, history, current quote version và approval impact.

Không xóa phase-entered dates để aging reset đẹp. Reopen Lost cần purpose/authority và duplicate check; nó không tự tạo order.

### 8.6. Stall và aging

Chốt ngưỡng lab, ví dụ Qualify 7 ngày/Negotiate 5 ngày; đây là policy minh họa, không SAP defaults.

Phân biệt phase age, last-activity age và days without update. Một activity save không tự được dùng để che deal stalled nếu business measure là days in phase. Đọc actual meaning của threshold field.

### 8.7. Existing opportunities

Changing cycle, probability hoặc settings không tự chứng minh existing objects được cập nhật. Đọc actual OP232 và new clones, before/after, history.

Nếu deactivating cycle/phase, kiểm records đang tham chiếu và supported migration/process. Không delete phase đang dùng để giấu dữ liệu khỏi report.

## 9. Chuyển lead thành opportunity

### 9.1. Precheck LD232

Xác minh đúng nhu cầu main; L-QUAL/Hot có evidence; ACC232/CT232 đúng; need, scope, timing và decision contact đủ; target owner AE-E232 và organization hợp lệ.

Tra related opportunities/pending requests trước action. Main chưa có OP232; one-deal expectation thuộc fixture, không phải product guarantee.

Prospect trong CRM chưa tự là customer đủ dữ liệu bán hàng tại ERP. Quote/order readiness sẽ cần master data riêng theo action.

### 9.2. Execute và readback

Dùng Convert to Opportunity được hỗ trợ trong tenant. Xác nhận target fields trước save, rồi đọc source summary/related entities và saved opportunity.

Kiểm opportunity ID thật, predecessor LD232, account/contact, owner/sales employee/team, type/cycle/phase/probability/dates, value/currency và products nếu có.

Nếu field không copy, ghi owner/default/action bổ sung. Không assume mọi dữ liệu cùng customer đều tự chuyển hoặc source changes tự sync sang successor.

Không xóa lead để pipeline chỉ còn một object. Giữ conversion history và source links.

### 9.3. Retry và nhiều successors

Timeout chưa chứng minh target absent. Tra related opportunity, request và business references trước convert lại.

Clone MULTI232 tách hardware và renewal thành hai nhu cầu hợp lệ: cần products, value allocation, purpose và links riêng. Count>1 chưa tự là duplicate; main chỉ có một nhu cầu nên unintended second deal mới là discrepancy.

Không sửa lead status để giả conversion đã hoàn tất. Source status cần được đọc từ actual action.

### 9.4. Đổi account sau conversion

Lead party change không tự chứng minh opportunity, quote và order đổi theo. Kiểm supported edit/redetermination và successor states.

Nếu source party sai, lập correction chain. Không update độc lập nhiều systems khi integration đang sở hữu mapping; cũng không chỉ sửa text trên output.

## 10. Điều kiện tạo quote

### 10.1. Source readiness

Trước C4, OP232 cần account/contact/sales data phù hợp; MAT232 10 EA; currency VND và price basis; required parties; qualification evidence; target type/action và actor có quyền.

Một opportunity chỉ có description có thể đủ discovery nhưng chưa đủ executable product. Không truyền free text như target material ID đã được map.

Kiểm pending quote requests của main trước retry. Owner tạo draft không tự có quyền approve hoặc gửi.

### 10.2. Native quote từ opportunity

V 2 hỗ trợ quote từ opportunity và giữ relationship trong related entities/document flow. Quote cần document type, partners, organizational data và products theo scenario. Đọc actual block/consistency messages thay vì bỏ controls. [Create Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCT_ID/ea5ff8b9460a43cb8765a3c07d3421fe/6af3061140894ba2911defe5e98861f6.html).

Thực hiện main:

1. Chọn create quote từ OP232.
2. Kiểm quote type và predecessor.
3. Kiểm account/contact/ship-to/owner, organization/channel/division.
4. Map MAT232, quantity 10 EA, pricing unit/currency.
5. Save QT232-R1.
6. Đọc actual pricing, consistency, approval/output state và source links.
7. Giữ draft/review state trước approval.

Tạo quote không đồng nghĩa đã gửi khách. Save không tự chứng minh đã gọi S/4 pricing nếu architecture dùng estimated/local pricing.

### 10.3. Estimate và pricing

Opportunity estimate 10 triệu là pipeline. Quote 8,8 triệu là value sau discount 12%.

Nếu S/4 HANA hoặc CPQ cung cấp pricing, giữ request/result, conditions, currency, quantity và timestamp. Nếu local estimate, ghi limitations trước order commitment.

Pricing successful không tự là ATP hoặc credit approval. Main không có stock/confirmed delivery date; không invent supply promise từ phase Propose.

### 10.4. Draft và consistency

Missing required party có thể cho save draft nhưng inconsistent; follow-up/gửi có thể bị hạn chế. Test exact action và message của tenant.

Nếu business cần hard stop mà native chỉ warning, ghi gap và supported control/extension requirement. Không đánh PASS chỉ vì field có dấu sao hoặc checklist đã tick.

Nếu design cho save draft, draft save không tự là FAIL; action cần chặn phải được xác định trước.

### 10.5. Versions và primary quote

Một opportunity có thể có nhiều quotes/revisions. Chốt primary/current version và source của opportunity value.

QT232-R1 net 8,8 là active main. Alternative R1/R2 cho cùng nhu cầu không được cộng thành total deal.

Nếu dùng primary-quote behavior, đọc actual active version và update opportunity action/result. Không assume mỗi quote creation luôn thay estimate.

## 11. Approval, acceptance và thay đổi quote

### 11.1. Header threshold của fixture

Net 8.800.000 VND từ 8.000.000 trở lên nên manager review. Discount 12% là evidence commercial cần review.

Dùng supported approval fields. Không assume item-level discount conditions luôn có thể làm rule operands; nếu không hỗ trợ, dùng header threshold phù hợp và evidence review, hoặc ghi manual/extension limitation.

Tài liệu V 2 approval nêu availability và restrictions theo feature/release, gồm condition/currency limitations. Kiểm actual tenant trước khi claim native enforcement. [Approval Process in Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/9d42492541d948d7b4abf84abdbfac79.html?locale=en-US&version=CSS_SHIP).

Không dùng C 4 C multi-step scoping menus để mô tả như V 2.

### 11.2. Approval evidence

Giữ quote ID/version, process/rule ID và validity; evaluated amount/currency; approver MGR-E232; submitted actor/time; decision/status/log; price/data version được review; delegation nếu có.

Approval Not Necessary khác Approved. Nếu high-value quote không có approver/task, không tự coi đó là approval hợp lệ.

Self-approval restriction của main cần actual role/rule tests. Owner field không thay approval authority.

### 11.3. Threshold boundary

Policy “từ 8 triệu” cần test 7.999.999,8.000.000 và 8.000.001 VND nếu precision cho phép.

Rule dùng net hay gross phải đúng requirement. Main bỏtax để rõ số học nhưng real tax/currency semantics vẫn phải chốt.

Một condition VND không tự bao phủ USD. Currency conversion/threshold rules của clone khác cần design riêng.

### 11.4. Customer acceptance

Internal approval chỉ cho phép offer. Customer acceptance cần đúng QT232-R1,10 EA, net 8,8, validity và relevant terms.

Manager approval không thay customer commitment. Email “đồng ý” thiếu version/scope không tự chấp nhận mọi revisions.

Lab dùng evidence giả lập được mô tả rõ. Bài không yêu cầu gửi email hoặc quote tới khách thật.

### 11.5. Revision sau approval

REVISION232 độc lập: R1 approved/accepted 8,8; người bán đổi discount 15% thành net 8,5 hoặc đổi quantity 12.

Old approval/acceptance không được assume cover new scope. Dùng supported withdraw/revise/reapprove/resubmit theo release, rồi đọc actual status/history/version.

Không assume mọi material change tự reset approval. Nếu native không invalidate đúng requirement, ghi gap/control thay claim tự bảo vệ.

### 11.6. Output versions

Draft PDF không là final approved offer. Recipient, quote ID, version, quantities và amounts trên output cần match source.

Nếu obsolete version đã gửi, xử lý change/cancel/reissue theo process. Không edit PDF tay để source vẫn 8,8 nhưng khách thấy 8,5.

Approval, price refresh và customer acceptance là evidence riêng khi commercial scope đổi.

### 11.7. Reject/withdraw

Rejected quote không tự làm opportunity Lost. Team có thể revise nếu policy cho, giữ reason và new approval scope.

Withdraw không xóa history. Approval của một cloned quote không được dùng cho current quote khác.

## 12. Chuyển sang sales order

### 12.1. Main gate

Order cần current quote/version, product 10 EA, price/currency/net đúng; consistent data; approval theo policy; customer acceptance đúng scope; required parties/sales area; target mappings nếu applicable; dates/terms; actor quyền hợp lệ.

Tra existing target và pending requests của cùng business acceptance trước create. Quote estimate hoặc opportunity Won không thay order identity.

### 12.2. Follow-up từ quote

V 2 có capability tạo follow-up sales order từ quote; kiểm action/status/data availability của tenant. [Follow-Up Sales Order Creation from Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/e60125dcd58e4ded8ba351b78249d38b.html?locale=en-US&version=CSS_SHIP).

Main:

1. Mở current approved/accepted quote.
2. Chọn đúng follow-up mode của architecture.
3. Kiểm copied parties, organization, products, quantities, conditions và dates.
4. Save hoặc send request theo capability.
5. Đọc actual order ID/status.
6. So 10 EA/net 8,8 theo pricing assumptions.
7. Giữ quote version và opportunity references.
8. Đọc external target nếu integration nằm scope.

Copied data là proposal phải readback. Nếu order redetermine price theo target rules, expected cần chốt trước; không assume always unchanged.

### 12.3. Direct order từ opportunity

V 2 có khả năng tạo order successor từ opportunity theo scope/availability. Capability này không cho phép bỏ business approval controls. [Create Follow-Up Sales Orders — SAP Help](https://help.sap.com/docs/help/23ec04ee830846958605622f27ff5c3d/464ed826eff743dcbf85a2c0aaf5a7c2.html).

DIRECT232 là clone exception: price agreement/PO thay quote theo approved policy, required data và authority đủ, source OP232/customer commitment giữ, no duplicate pending order.

Nếu policy bắt buộc quote, direct button tồn tại không làm path hợp lệ. Nếu capability không có, NOT RUN/BLOCKED; không tạo unrelated order rồi gắn link để giả conversion.

### 12.4. Một quote nhiều orders

Không assume product bảo đảm one-order-per-quote. Business có thể cho split/releases có control.

Main một acceptance 10 EA→một order 10 EA. SPLITORDER232 6+4 EA cần source contributions, residual/version/price/charge rules.

Hai orders 10+10 cho same acceptance 10 không được gọi partial ordering hợp lệ. Document count khác quantity conservation.

### 12.5. Won và fulfillment

Main Won sau verified handoff; doanh nghiệp khác có thể chốt Won tại accepted quote, phải ghi policy riêng.

Lost status không tự cancel existing order. Won không GI/bill/collect cash. Cross-object transitions cần actual configured behavior, không tự propagation theo label.

## 13. Handoff sang S/4 HANA

### 13.1. Chọn một mode

| Mode | Object chính | Checkpoint |
|---|---|---|
| Native local quote/order |Sales Cloud Version 2 |Saved local ID/data/status |
| Local order gửi target |Local order và target theo integration |Source/request/target I Ds và mapping |
| Quote remote-create order |Quote và external order |Remote request/result/document flow |
| CPQ quote |External quote/version theo integration |CPQ approval/configuration và order chain |

Không vừa local-order replication vừa remote-create từ cùng quote để tạo hai target orders ngoài design.

Integration không tự bật vì có cả Sales Cloud và S/4. Cần supported package, communication, mapping, target release và owner. Không lấy generic ERP integration recipe áp cho mọi S/4 deployment.

### 13.2. Mapping

Giữ CRM account/contact/party roles→target customer/BP; organization/channel/division→sales area; product/Uo M→material/Uo M; quote/order type→target type.

Chốt currency/conditions/pricing ownership, requested dates/ATP/credit, predecessor/version/customer PO references và request/correlation→target identity.

Display name không thay I Ds nếu uniqueness chưa chứng minh. Không map mọi customer vào một target account chung để tránh errors.

### 13.3. Target readback

Request accepted/sent chưa là target order saved. Tra external ID và mở target để so header/items/status/source references.

Nếu S/4 pricing/ATP/credit được gọi, chỉ claim checks thực sự có trong evidence. Main phase không proof credit approval hoặc supply confirmed.

Sai sales area có thể tạo khác price/partner hoặc target rejection. Sửa correct mapping và reprocess đúng event; không tạo manual order rồi để pending request tiếp tục.

### 13.4. Timeout/retry

Tra request/correlation/business acceptance version; tìm target theo supported refs; xác định created/pending/error/ack delay; kiểm automatic retry; rồi dùng supported recovery.

Không assume mọi API idempotent. Request ID mới có thể vẫn cùng business acceptance. Readback final one valid contribution 10 EA cho main.

Nếu target existence chưa xác minh do thiếu quyền, ghi UNKNOWN/BLOCKED; không diễn giải là target absent.

### 13.5. Reassignment sau order

Owner change trong CRM không tự đổi payer, sales area hoặc order owner bên target. Chốt field ownership/synchronization và existing-document behavior.

Không update song song hai systems khi một system of record quản lý field. Giữ exact object/version/history và target readback.

### 13.6. Order và pipeline không là revenue

SO232 net 8,8 chưa là recognized revenue, AR hoặc cash; main chưa GI, billing, payment.

Weighted pipeline 5,28 cũng không post FI. Report tách estimate, quote, booked order và accounting revenue; không SUM các biểu diễn cùng nhu cầu thành sales thêm.

## 14. Runbook thực hành CS232

Runbook là thiết kế cho lab, chưa là execution log. Điền actual I Ds, actors, settings và messages khi thực hiện.

### 14.1. Chuẩn bị

1. Chốt product/release và quote/order/integration mode.
2. Đọc baseline lead settings, sales cycle, routing và roles.
3. Map business aliases tới supported internal codes/actions.
4. Chuẩn bị employees, teams, organization, account/contact và product.
5. Ghi mỗi gate được thực hiện bằng guidance, consistency, approval hay action validation.
6. Chốt quote approval capability, threshold và approver.
7. Chốt version, acceptance, duplicate/retry và Won rules.
8. Lưu before/after, rule activation và access evidence.

Không sửa global settings ngoài scope. Nếu chỉ được đọc, hoàn thành design/diagnosis và ghi NOT RUN/BLOCKED cho mutations.

### 14.2. Lead và routing C0/C1

Tạo LD232 với source EXPO232, region EAST, group GRP232 và existing ACC232/CT232. Đọc owner, employee/team, organization, initial status và qualification.

Hoàn tất need, scope 10 EA, timing và decision contact evidence. Đưa business status tới L-QUAL và qualification Hot bằng actions hợp lệ.

Nếu assignment sai, kiểm effective inputs, activated rule, matching behavior, employee validity và manual override. Không sửa owner trực tiếp rồi bỏ qua routing discrepancy.

Test thiếu contact/qualification evidence theo gate đã thiết kế. Nếu control chỉ là review thủ công, ghi đúng phương pháp thay vì claim system đã chặn.

### 14.3. Conversion và phase C2/C3

Tra successors/pending request trước convert. Save OP232 một lần, rồi đọc predecessor LD232, parties, target owner AE-E232, type/cycle/phase/dates/value/products.

Đọc source conversion state thực tế. Không chỉnh status manual để giả history.

Hoàn tất Qualify evidence. Estimate 10 triệu với probability 40% tạo weighted 4 triệu. Test skip/regress theo policy và actual enforcement, không dựa sequence dropdown.

Nếu source chưa refresh nhưng OP232 đã tồn tại, xử lý readback/sync; không convert lại cùng nhu cầu.

### 14.4. Quote C4

Create QT232-R1 từ OP232. Đọc MAT232 10 EA, base 10 triệu, discount 1,2 triệu, net 8,8, currency VND và parties/org.

Giữ draft trước approval/output. Kiểm consistency, pricing và approval state. Nếu target draft đã có nhưng thiếu data, sửa existing draft theo capability; không tạo quote mới chỉ vì chưa gửi/order được.

Nếu estimate lấy từ quote theo policy, ghi action và actual value/probability readback riêng.

### 14.5. Approval và acceptance C5

Submit theo supported feature. Đọc evaluated header amount/currency, approver MGR-E232, decision log và version.

Customer acceptance của fixture xác nhận current R1,10 EA, net 8,8. Giữ riêng với internal approval. Test self-approval restriction theo actual policy.

Nếu native approval chưa available/enabled, ghi BLOCKED cho native test. Manual review hoặc simulation có thể dùng nếu được chốt, nhưng phải nêu giới hạn.

### 14.6. Order C6/C7

Tra existing/pending orders. Create follow-up theo mode đã chọn, đọc SO232 và target nếu applicable. Kiểm source/version, parties, sales data, quantity và pricing assumptions.

Request sent chưa đủ handoff verified. Nếu target pricing khác source, đọc expected target rules trước PASS; không chỉ nhìn source total.

Won theo rule main chỉ sau verified handoff. Fulfillment/billing/accounting vẫn ngoài scope.

### 14.7. Resume sau lỗi

| State | Bước tiếp |
|---|---|
| Lead qualified, chưa rõ target |Tra source/request/successor trước retry |
| Opportunity có, source chưa refresh |Recover readback/sync, không convert lại |
| Quote draft inconsistent |Sửa required data trên existing quote |
| Approval pending/rejected |Đúng approver/revision process |
| Quote scope đổi sau approval |Kiểm current version, reapproval và acceptance |
| Order request timeout |Tra target/correlation và automatic retry |
| Target có, acknowledgement chậm |Recover response, không tạo thêm order |
| Lost nhưng order tồn tại |Separate business correction cho order nếu cần |

Resume theo verified state. Không restart bằng lead/opportunity/quote/order mới cho cùng nhu cầu mà chưa kiểm targets.

## 15. Evidence và handoff

### 15.1. Evidence index

| Mã | Nội dung |
|---|---|
| E-SCOPE |Product/release, modes, roles, capabilities và cutoff |
| E-CONFIG |Status mapping, cycle, routing/approval rules, activation, changes |
| E-ROUTE |Effective inputs, owner/employee/team, validity và history |
| E-ACCESS |Actor/app/object/action scope và actual result |
| E-LEAD |Source, parties, status/qualification, readiness evidence |
| E-CONVERT |Source/successor I Ds, copied data và request result |
| E-PHASE |Cycle/phase/probability/value/history và exit evidence |
| E-QUOTE |ID/version, quantity/price/currency, parties, consistency |
| E-APPROVAL |Conditions, approver, decision, scope/version, delegation |
| E-ACCEPT |Customer acceptance đúng version/scope/date |
| E-ORDER |Saved/request/target I Ds, data/status/source contributions |
| E-INTEGRATION |Mappings, correlation, target check và retry result |
| E-REPORT |Population/grain, versions, open/closed và forecast definitions |
| E-RESULT |Expected/actual, limitations, deviation, owner và next action |

Screenshots cần object keys/context. Exports/API evidence cần filters, field meanings và timestamp. Dùng data lab, không đưa credentials hoặc customer production details ngoài scope chia sẻ.

### 15.2. Execution record

~~~text
Case/clone:
Environment/release:
Actors/roles:
Quote/order/integration mode:
Timestamp/cutoff:

Business requirement:
Source ID/type/status/qualification:
Cycle/phase/lifecycle/probability:
Owner/employee/team/org:
Account/contact/product/Uo M/currency:
Gate/action và nơi enforce:
Configuration/rule/approval version:

Expected:
Actual:
Saved target hoặc pending request:
Predecessor/version/customer acceptance:
External target ID/data nếu applicable:
Messages/log/correlation:
Evidence:
Result:
Cause confirmed hay hypothesis:
Owner/next action:
~~~

“Button ẩn” chưa đủ kết luận status configuration sai khi role, capability và source data chưa được kiểm.

### 15.3. Defect mẫu: routing

Expected LD232 thuộc R-EAST và được gán SDR-E232/AE-E232/TEAM-E232. Preconditions gồm active employees, activated ruleset và no manual override.

Actual record cần inputs, assigned values, creation time, rule version và matching evidence nếu có. Request owner kiểm determination rồi test new lead hoặc explicit reroute được hỗ trợ.

Không đổi owner trên transaction để che configuration failure mà thiếu ghi nhận action/history.

### 15.4. Defect mẫu: quote revision

QT232-R1 approved/accepted 8,8 nhưng active R2 đổi price/quantity; order vẫn được tạo trái current-version gate của business policy.

Evidence cần version/history, approval scope, actual reset behavior, acceptance và order action. Xác định configuration gap, unsupported condition hoặc control chưa enforce.

Không gọi “SAP approval lỗi” chỉ vì một old status còn Approved. Phải đối chiếu requirement với feature semantics và actual bypass.

### 15.5. Blocker mẫu: target existence

Request timeout, source có request ID nhưng executor không đọc được target. State là UNKNOWN/BLOCKED, không phải no order.

Order/integration owner cần kiểm exact target reference trước retry. Giữ business acceptance/version và pending state; không tạo manual order thứ hai.

### 15.6. Result meanings

PASS có actual/evidence đạt expected. FAIL là discrepancy confirmed. BLOCKED là thiếu prerequisite/capability/role/data. NOT RUN là chưa thực hiện hoặc ngoài scope. UNKNOWN là state chưa xác minh.

Manual checklist không chứng minh native action validation. Control thủ công có thể đạt mục tiêu học tập đã chốt nhưng phải gọi đúng phương pháp.

## 16. Ma trận kiểm chứng đề xuất

Các tests dưới đây là thiết kế lab, chưa phải execution log.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 |Product scope |V 2 main, quote/order/integration mode rõ |
| T02 |Initial lead status |Một initial status, internal mapping và activation đúng |
| T03 |Qualification/status |Warm/Hot khác L-WORK/L-QUAL |
| T04 |Lead source |EXPO232 giữ origin qua reassignment |
| T05 |R-EAST |Đúng owner/employee/team của LD232 |
| T06 |R-KEY |Key account không overlap R-EAST |
| T07 |Fallback |Missing region/group đi triage theo policy |
| T08 |Rule activation |Draft rule chưa được coi đã chạy runtime |
| T09 |Inactive employee |Fallback/escalation, không orphan assignment |
| T10 |Existing reroute |Đúng trigger, không assume creation behavior |
| T11 |Manual override |Precedence/history đúng, không tự ghi đè trái policy |
| T12 |Account/contact |Existing identity đúng, không duplicate master |
| T13 |Convert thiếu gate |Actual enforcement/control được ghi rõ |
| T14 |Main conversion |Một OP232 cho nhu cầu main, predecessor đúng |
| T15 |Retry conversion |Tra successor/request trước create lại |
| T16 |MULTI232 |Hai purposes hợp lệ khác duplicate same need |
| T17 |Owner handoff |Source SDR/target AE được đọc riêng |
| T18 |EAST/WEST access |Data/action restrictions đúng matrix |
| T19 |Mandatory party |Draft/consistency/follow-up behavior được test |
| T20 |CYC232 |Sequence, probability, default và active cycle đúng |
| T21 |Exit criteria |Guidance khác enforced gate |
| T22 |Skip/regress/reopen |Theo policy, giữ history |
| T23 |Weighted C3 |10 triệu×40%=4 triệu |
| T24 |Quote-based estimate |8,8×60%=5,28 khi policy update đã chạy |
| T25 |Stall |Đúng meaning phase/activity age của field |
| T26 |Quote draft |10 EA/net 8,8/OP reference và actual consistency |
| T27 |Pricing/ATP/credit |Chỉ claim checks có evidence |
| T28 |Approval threshold |Below/equal/above 8 triệu, đúng net/currency |
| T29 |Approver/self-approval |Manager authority và restriction đúng |
| T30 |Missing approver |No task không tự là Approved |
| T31 |Customer acceptance |Đúng version/scope, khác internal approval |
| T32 |Revision |Không dùng old approval vô điều kiện cho new scope |
| T33 |Obsolete output |Đúng version, recipient và state |
| T34 |Quote→order |Source version/data/order identity đúng |
| T35 |DIRECT232 |Exception đủ controls, không bypass main policy |
| T36 |SPLITORDER232 |6+4=10, không overlap 10+10 |
| T37 |Main Won |Theo verified handoff rule |
| T38 |Integration mapping |Customer/product/org/type/reference đúng |
| T39 |Request sent |Chưa claim target created khi chưa readback |
| T40 |Timeout/ack delay |Không duplicate target, recovery đúng event |
| T41 |Reassignment sau order |Không tự đổi target parties/org ngoài rules |
| T42 |Report grain |Không cộng versions/team rows/copies thành deals mới |

### 16.1. Expected negative hợp lệ

Không bịa error string hoặc button behavior chung cho mọi release. T13 có thể dùng native validation hoặc controlled review, nhưng result phải ghi enforcement type.

T19 không yêu cầu mọi draft save fail. T32 không assume auto reset. T39 thiếu target access là UNKNOWN/BLOCKED, không phải negative PASS.

### 16.2. Isolation

Reassignment, loss, reopen, quote revision, direct và split-order clones thay state. Không cộng chúng vào main values/counts.

Tests chỉ đọc có thể dùng cùng checkpoint. Reset bằng supported lab process, không xóa audit/status history hoặc sửa references để làm lại.

## 17. Bài tập tự làm

Giải trước khi xem phần tự đối chiếu. Dùng CS232 trừ khi đề nói clone riêng.

### A. Status và qualification

LD232 có qualification Hot, status L-WORK và score cao nhưng chưa xác định contact/need đủ. Có thể convert chỉ dựa Hot/score không? Cần kiểm evidence và actual controls nào?

### B. Routing

ACC232/EAST/GRP232 không override, rules active, employees active. Một lead khác ACC-KEY232 cũng EAST/GRP232.

Expected assignments là gì? Vì sao R-EAST loại key account thay vì dựa first-match behavior chưa xác minh?

### C. Existing lead đổi region

LD232 đang EAST, region đổi WEST. Tenant chưa chốt field update có trigger redetermination không.

Có thể assert owner tự đổi WEST không? Cần policy, trigger, override và history checks nào?

### D. Conversion timeout

Button vẫn hiện sau timeout nhưng OP232 đã saved và linked LD232. User muốn convert lại để chắc chắn.

Hành động đúng là gì? Khi nào second opportunity của cùng lead hợp lệ, khi nào là duplicate của main?

### E. Phase guidance

Cycle có sequence Discover→Qualify→Propose. Task “confirm budget” chưa xong nhưng dropdown cho Propose.

Đủ kết luận product bug chưa? Cần chốt gate action, enforcement và actual test nào?

### F. Weighted pipeline

Estimate 10 triệu/Qualify 40%. Sau approved update, estimate 8,8 triệu/Propose 60%.

Tính weighted values. Có được cộng opportunity 10+quote 8,8+order 8,8 thành 27,6 sales không? Main đã có accounting revenue chưa?

### G. Price và approval

10 EA×1 triệu, discount 12%, no tax. Policy net>=8 triệu cần manager.

Tính base/discount/net và threshold result. Nếu native rule không hỗ trợ item-discount operand, manual task có chứng minh native discount gate không?

### H. Hai loại acceptance

MGR-E232 approved R1 net 8,8 nhưng khách chưa accepted. Có đủ order gate chưa?

Khách accepted R1 nhưng R2 đổi quantity 12 có tự dùng R1 acceptance cho R2 không?

### I. Revision

R1 approved/accepted 10 EA, net 8,8. R2 giữ 10 EA nhưng discount 15%. Old approval state vẫn hiển thị.

Tính R2 net và nêu review/reapproval checks. Có được assume mọi change tự reset hoặc old approval cover new scope không?

### J. Direct path

Tenant có Create Order from Opportunity nhưng main policy requires approved quote và customer acceptance.

Button có nghĩa business cho bypass không? DIRECT232 cần equivalent controls/evidence nào?

### K. Split ordering

Accepted quote 10 EA. Một clone orders 6+4; clone khác 10+10 cho same acceptance.

So quantity conservation và source contributions. Count 2 orders có tự chứng minh cả hai đều duplicate không?

### L. Target timeout

Target S/4 order 10 EA đã có nhưng source acknowledgement chậm. Operator định tạo manual target order 10 EA.

Risk là gì? Cần references/target checks/recovery nào? Thiếu quyền đọc target có nghĩa target absent không?

### M. Owner và role

AE-E232 là owner và team member nhưng không approval authority. Admin approve được, sales rep không.

Owner/team có tự cấp approval permission không? Cần đọc những access/determination layers nào?

### N. Won/Lost

SO232/handoff verified, net 8,8, opportunity Won. Chưa GI, billing, payment.

Có được ghi AR/revenue/cash 8,8 không? Nếu sau đó Lost, order có tự canceled không? Evidence nào phải có riêng?

## 18. Tự đối chiếu

| Bài | Kết quả và lập luận |
|---|---|
| A |Không. Qualification/score không thay account/contact, need, owner và action gate. Status và qualification có meanings riêng. |
| B |ACC232 theo R-EAST→SDR-E232/AE-E232/TEAM-E232; key account theo R-KEY→SDR-K232/AE-K232/TEAM-K232. Disjoint rules tránh priority assumption. |
| C |Chưa assert auto. Chốt actual trigger, override policy và đọc reassignment history. Creation rule chưa chắc chạy lại khi edit. |
| D |Tra saved successor/recover response, không convert lại cùng need. Second deal cần purpose/scope riêng; unintended same-need OP là duplicate. |
| E |Chưa đủ bug. Sequence/playbook không tự hard validation; chốt exact action/control và actual bypass. |
| F |4 triệu và 5,28 triệu. Không cộng các biểu diễn cùng nhu cầu; main chưa có accounting revenue/AR/cash events. |
| G |Base 10, discount 1,2, net 8,8 triệu; cần manager. Manual review không chứng minh native item-discount validation. |
| H |Thiếu customer acceptance đúng current scope. R1 không tự cover R2 quantity 12; cần review/reapprove/reaccept theo policy. |
| I |Net 8,5 triệu. Đọc version/history, supported withdrawal/revision/resubmission và current acceptance/order gate; không assume auto reset. |
| J |Không. Exception cần price agreement/PO, commercial authority, data, source commitment và no duplicate request; main vẫn quote-gated. |
| K |6+4 có thể legitimate split; 10+10 vượt same acceptance 10 nếu chưa amended. Count 2 alone không đủ phân loại. |
| L |Có thể thành 20 EA target demand. Tra source quote/version/correlation/target ID/pending retries, recover ack. Thiếu access là UNKNOWN/BLOCKED. |
| M |Không. Kiểm app/service, data restrictions, action permission, field access, approval rule và delegation. |
| N |Không. Order/Won chưa là fulfillment/accounting. Lost không tự cancel order; cần order event/status/correction chain riêng. |

### 18.1. Số học và meanings

Initial weighted 10.000.000×40%=4.000.000. Quote 10×1.000.000−12%=8.800.000. Estimate 8,8 ở 60% cho weighted 5.280.000.

R2 discount 15% cho 10 EA tạo 8.500.000, là material commercial change cần current-version review.

Book value 8,8, weighted forecast 5,28 và recognized revenue là measures khác. Main không có accounting events để ghi recognized revenue.

### 18.2. Lời giải chức năng cho D

“OP232 đã tồn tại và linked LD232 nên cần hoàn thiện readback/response của conversion hiện có. Button vẫn available không chứng minh lần trước thất bại; Version 2 có thể cho nhiều opportunities.”

Nếu tách nhu cầu mới, cần reason, products và value allocation riêng. Không dùng conversion count như duplicate test duy nhất.

### 18.3. Lời giải chức năng cho E

“Playbook và phase order đang hướng dẫn quy trình. Muốn chặn phase change hoặc create quote/order cần control cho exact action và test actual behavior.”

Thiếu enforcement là gap cần ghi rõ. Manual checklist không thay native validation; cũng không gọi product bug khi requirement chưa được implement.

### 18.4. Lời giải chức năng cho L

“Target order đã có 10 EA; issue có thể là acknowledgement/synchronization. Không tạo order thêm. Giữ source acceptance/version/request references, xác minh target data rồi recover đúng event.”

Nếu chưa đọc được target, authorized owner phải xác minh trước retry. Worklist chưa refresh không là no order.

## 19. Báo cáo pipeline và trách nhiệm

### 19.1. Grain và population

Một pipeline row nên đại diện opportunity hoặc contribution có business meaning rõ. Giữ opportunity ID/type, account, owner/team, cycle/phase, lifecycle, probability, value/currency, close date và cutoff.

Lead, opportunity, quote và order là các objects khác của cùng chuỗi. Funnel count có thể đếm từng loại để phân tích conversion; amount report không được SUM chúng như những sales độc lập.

Quote versions/alternative offers và replicated target orders cần relationships. Không coi local SO232 8,8 và target S/4 order 8,8 là hai booked orders 17,6; chúng có thể là hai biểu diễn của cùng business order. Giá trị đúng phải theo arithmetic và mapping của scope, không theo số rows.

### 19.2. Ownership và team joins

OP232 có owner AE-E232 và nhiều sales-team members. Join team rows rồi SUM estimate 10 triệu có thể lặp parent value.

Nếu báo cáo theo individual credit/contribution, cần explicit allocation rule và weights. Nếu không có, dùng one opportunity value và membership dimension để filter/access, không phát toàn bộ amount cho mỗi người rồi cộng company total.

Reassignment history cần key date. Current owner khác owner tại creation hoặc tại close; metric phải chọn definition trước.

### 19.3. Conversion rates

Định nghĩa denominator và time window:

- Lead-created cohort hay leads được qualified trong kỳ?
- Đếm distinct leads có successor hay count opportunities?
- Multiple opportunities của cùng lead xử lý thế nào?
- Reopened/lost/merged duplicates thuộc population nào?
- Quote revisions có được tính là new quotes không?
- Order request hay actual saved target được xem converted?

Một lead tạo hai opportunities có thể làm opportunity-count/lead-count vượt 100%; điều đó chưa tự là conversion-rate business đúng. Chọn event/entity definition theo câu hỏi.

### 19.4. Phase aging

Phase age khác days since last activity hoặc last modified. Ghi entered date, calendar/business-day convention và timezone nếu metric cần.

Một note mới không tự chứng minh deal tiến triển. Đừng reset phase dates thủ công để stalled chart giảm.

Cycle changes hoặc migration cần mapping/historical interpretation; không merge phases khác nghĩa chỉ vì labels gần giống.

### 19.5. Estimate, forecast và accounting

Report phải label:

| Measure | Main example |
|---|---:|
| Initial opportunity estimate |10.000.000 VND |
| Weighted estimate tại Qualify 40% |4.000.000 VND |
| Current quote net R1 |8.800.000 VND |
| Weighted khi estimate 8,8/probability 60% |5.280.000 VND |
| Main booked order theo defined checkpoint |8.800.000 VND |
| Recognized revenue/AR/cash đã post trong case |Chưa có accounting events trong scope |

Không gọi probability-weighted value là revenue expected phải hạch toán. Won count/value phục vụ sales management; revenue cần billing/recognition rules riêng.

### 19.6. Report discrepancies

Nếu sales rep không thấy deal, kiểm access scope và filters trước kết luận record mất. Nếu amount nhân đôi, kiểm versions/team/related entities/replication joins trước tạo correction documents.

Dashboard ghi order request pending khác target booked; set conversion status theo actual evidence. Không xóa pending row thủ công để count hoàn tất.

Khi report theo currency khác, chốt rate/date/type và measure. Main một currency, không tự dùng market rate để sửa forecast.

## 20. Triage và acceptance

### 20.1. Bảng triệu chứng

| Symptom | Kiểm trước | Hướng xử lý |
|---|---|---|
| Convert bị ẩn/disabled |Product/role/status/consistency/capability |Exact message và supported action, không chỉ sửa label |
| Lead Hot nhưng chưa quote được |Source data/qualification/target mode |Phân biệt đánh giá với readiness |
| Owner sai |Routing input/activation/override/validity |Sửa đúng determination scope |
| Owner đúng nhưng user không xem được |Business role/data restrictions |Access owner, không đổi customer |
| Phase nhảy được |Guidance versus actual validation |Chốt gate/action/enforcement |
| Quote draft save thiếu party |Consistency/follow-up behavior |Test intended gate thay save assumption |
| Không có approval task |Rule condition/currency/validity/approver |Không coi automatic Approved |
| Approved quote đổi scope |Version/history/reset behavior |Reapproval và acceptance phù hợp |
| Customer đồng ý quote cũ |Active version/acceptance scope |New commitment nếu commercial change |
| Direct order button có |Business exception policy |Capability không thay authority |
| Request sent, target chưa rõ |Correlation/target search/retry |Verify trước create thêm |
| Target có, source pending |Acknowledgement/sync |Recover đúng event |
| Lost nhưng order vẫn có |Separate order lifecycle |Correction riêng nếu business cần |
| Pipeline amount lặp |Team/version/source-target grain |Sửa report definitions/joins |
| Won nhưng chưa revenue |Fulfillment/billing/accounting scope |Đọc đúng measures, không post từ pipeline |

### 20.2. Trước correction

Hỏi exact requirement đến từ đâu, actual thuộc object/version nào, actor nào thực hiện và target đã có chưa.

Phân biệt configuration, master, transaction, authorization, integration và reporting. Nếu chưa biết root cause, ghi hypothesis thay vì đổi nhiều settings một lúc.

Một fix cần before/after và readback cho object bị tác động. Nếu changing routing/type/cycle có ảnh hưởng existing objects, chốt scope trước; không mặc định retroactive hoặc forward-only.

### 20.3. Main CS232 đạt khi

- Product/mode/roles/capabilities được ghi rõ.
- Lead statuses và qualification có meanings riêng.
- Routing gán đúng actors/team và fallback được kiểm.
- OP232 có source link, parties, owner và cycle đúng.
- Phase evidence, guidance và hard controls được phân biệt.
- Estimate/probability/weighted values có source rõ.
- QT232-R1 có 10 EA/net 8,8 và correct source/version.
- Approval policy được thực hiện bằng capability đã xác minh hoặc manual-control limitation rõ.
- Customer acceptance đúng current scope.
- Order source/version/parties/quantity/pricing được đọc lại.
- Handoff target đúng nếu integration trong scope.
- Retry không tạo duplicate; Won theo defined policy.
- Không claim inventory/billing/accounting events ngoài case.

Một local draft PASS không thay external handoff PASS. Một manual gate PASS không được báo thành native validation PASS.

### 20.4. Acceptance của clones

DIRECT232, SPLITORDER232, REVISION232, MULTI232 và routing/access clones có preconditions/results riêng.

Không cộng values/orders của chúng vào main. Nếu capability thiếu, ghi NOT RUN/BLOCKED kèm exact limitation; không tạo unrelated objects để giả đã chạy supported conversion.

### 20.5. Bàn giao cuối

Giao một bộ kết quả gồm:

1. Scope/product/release và object/mode map.
2. Business status/cycle/exit-criteria matrix.
3. Routing/responsibility/access rules với activated configuration.
4. Gate matrix và enforcement type cho từng action.
5. Source→opportunity→quote version→order/target references.
6. Pricing/probability/value definitions.
7. Approval/acceptance/version evidence.
8. Tests actual/results, blocked branches và deviations.
9. Integration/retry/readback evidence.
10. Owner/next action và report limitations.

Người khác cần giải thích được vì sao LD232 được chuyển, ai chịu trách nhiệm OP232, quote version nào được khách chấp nhận và order nào đại diện đúng commitment 10 EA.

## 21. Nguồn tham khảo

Áp dụng đúng SAP Sales Cloud Version 2/release và integration target. Các business gates, I Ds, amounts và probabilities CS232 là thiết kế minh họa của bài.

1. [Guided Selling — SAP Help](https://help.sap.com/docs/CX_NG_SALES/ea5ff8b9460a43cb8765a3c07d3421fe/cf039befd3b24441b36f1d49b068d182.html): workspace opportunity, phases, activities và related entities.
2. [Configure Leads — SAP Help](https://help.sap.com/docs/CX_NG_SALES/348d3cace0eb4146a4af6e018cbbb88c/b3200fac79ae4608ab4c758ff05005d2.html): lead settings, qualifications, party schema và routing.
3. [KBA 3335357 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3335357): multiple lead conversions trong Version 2.
4. [Configure Party Processing — SAP Help](https://help.sap.com/docs/CX_NG_SVC/56436b4e8fa84dc8b4408c7795a012c4/34eb66891c854735adb0a65158523148.html): party roles, consistency và determination trong shared platform.
5. [Set Up Guide for SAP Sales Cloud Version 2](https://help.sap.com/doc/21aeb6bd07ae450cbd8e0427487dfe4a/CSS_SHIP/en-US/df80fae25b4c4132b2643a50a3fdfee9.pdf): opportunity types, cycles/phases và configuration context.
6. [Create Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCT_ID/ea5ff8b9460a43cb8765a3c07d3421fe/6af3061140894ba2911defe5e98861f6.html): quote từ opportunity, organizational/partner data và version context.
7. [Approval Process in Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/9d42492541d948d7b4abf84abdbfac79.html?locale=en-US&version=CSS_SHIP): availability và approval limitations cần kiểm theo tenant.
8. [Follow-Up Sales Order Creation from Sales Quotes — SAP Help](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/e60125dcd58e4ded8ba351b78249d38b.html?locale=en-US&version=CSS_SHIP): capability quote→order.
9. [Create Follow-Up Sales Orders — SAP Help](https://help.sap.com/docs/help/23ec04ee830846958605622f27ff5c3d/464ed826eff743dcbf85a2c0aaf5a7c2.html): opportunity→order successor capability.

Các expected tables và tests chưa là kết quả tenant. Khi thực hành, điền actual I Ds/configuration/evidence và ghi rõ native, extension, manual control hoặc simulation ở từng gate.
