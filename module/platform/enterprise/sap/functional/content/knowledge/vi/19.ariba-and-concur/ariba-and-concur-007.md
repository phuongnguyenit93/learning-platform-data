# Cấu hình loại chi phí, giới hạn, biên nhận và phê duyệt Concur theo chính sách công tác đã duyệt

## 1. Chuyển chính sách thành controls có thể kiểm chứng

Chính sách công tác thường viết “khách sạn tối đa theo đêm”, “chi ăn theo ngày”, “taxi cần biên nhận từ một mức tiền” và “ngoại lệ phải được người có thẩm quyền duyệt”. Mỗi câu cần được chuyển thành scope, dữ liệu, phép so sánh, thời điểm kiểm và phản ứng cụ thể.

SAP Functional không chỉ nhập một ngưỡng tiền. Cần xác định người nào dùng policy nào, expense type nào được chọn, khoản nào được cộng vào limit, receipt nào đáp ứng yêu cầu và report được route tới ai.

Trong Concur Expense Professional Edition, policy liên kết data-entry requirements, expense types và workflow; policies được assign cho groups, và một group có thể có nhiều policies với một policy mặc định. Nguồn: [SAP Learning – Understanding Expense Policy Configuration](https://learning.sap.com/courses/working-with-primary-configuration-in-concur-expense-professional-edition/understanding-expense-policy-configuration_ca1cff6d-7d01-40ba-9bd9-56edc1aa5d0f).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Dịch policy đã được duyệt thành bảng rule có basis rõ ràng.
- Phân biệt employee group, report policy, expense type, payment type và workflow.
- Thiết kế limits theo transaction, ngày, đêm, attendee hoặc trip mà không dùng sai denominator.
- Tách warning, submission block, workflow review và payment outcome.
- Cấu hình receipt requirements cùng missing-receipt exception process phù hợp.
- Kiểm itemization, personal amounts, allocation và accounting mapping.
- Kiểm actual report với approved travel/request scope khi có tích hợp.
- Thiết kế approval routing và test boundaries.
- Đối chiếu gross spend, business amount và employee reimbursement.
- Lưu evidence trước/sau cấu hình và runtime results.

### 1.2. Phạm vi

Bài tập trung Concur Expense, dùng Professional Edition làm mô hình cấu hình chính. Standard Edition được nêu riêng khi có controls tương ứng; không ghép hai bộ màn hình thành một procedure.

Concur Travel booking rules, Concur Request pre-trip approval, Budget và Expense approval là các lớp liên quan nhưng khác nhau. Không giả định mua thêm hoặc đã enable mọi product chỉ vì doanh nghiệp có Concur Expense.

Mức tiền, loại chi phí, report, employee, dates và approval matrix trong bài đều giả định học tập. Chúng không phải quy định SAP, quy định thuế hoặc mức chi công tác chung tại một quốc gia. Không có cấu hình, submission, approval hay payment trên hệ thật. Observed của mọi test là NOT RUN.

### 1.3. “Đã duyệt chính sách” cần có version và authority

Đầu vào để cấu hình nên có:

- Policy document ID/version và effective date.
- Population áp dụng.
- Domestic/international và geography/currency basis.
- Expense types, limits và required evidence.
- Exception authority và workflow.
- Payment/card/personal-spend treatment.
- Deadline và pre-approval requirements.
- Người sở hữu policy.

Nếu một câu còn mơ hồ, ghi requirement cần làm rõ. Không tự biến “khuyến nghị” thành hard block hoặc bỏ một approval step vì khó map.

## 2. Phân biệt các lớp cấu hình

### 2.1. Object map

| Đối tượng | Vai trò |
|---|---|
| Employee/group | Scope người dùng, settings và quyền theo implementation |
| Expense policy | Report forms, available types, workflow và settings liên quan |
| Expense type | Loại chi, form, spend category, itemization/attendee/account mapping |
| Payment type | Ai đã thanh toán và cách xử lý payment/accounting |
| Expense entry | Một transaction hoặc một khoản nhập |
| Itemization | Phân rã parent transaction thành các thành phần |
| Allocation | Phân bổ cost vào cost objects |
| Receipt limit/handling | Receipt nào cần và bằng chứng nào đáp ứng |
| Audit rule/exception | Điều kiện phát hiện và phản ứng theo event |
| Workflow | Các bước approval/processing |
| Request association | Liên kết pre-trip request khi products/process hỗ trợ |
| Financial integration/payment | Export/posting và reimbursement/card settlement |

Không dùng một expense type tên “Taxi có biên nhận” để thay receipt rule nếu policy chỉ cần một type Taxi với điều kiện amount.

### 2.2. Report policy khác văn bản policy

Report policy là configuration object. Văn bản chính sách là business authority.

Một document policy có thể map vào nhiều configuration objects. Ngược lại, hai employee groups có thể dùng chung report policy nếu forms/types/workflow phù hợp.

Không tạo policy mới cho mỗi ngưỡng nhỏ trước khi đánh giá group conditions, limits và maintainability.

### 2.3. Approval không thay mọi control

Một manager approve report không tự chứng minh:

- Receipt đã hợp lệ.
- Tax treatment đúng.
- Expense type/account code đúng.
- Corporate card transaction không trùng cash entry.
- Personal expense đã được xử lý.
- Report đã post vào FI.
- Employee đã nhận tiền.

Approval result phải được nối với audit/receipt/processor/financial evidence trong scope.

### 2.4. Concur Request approved khác Expense approved

Khi Concur Request và Expense được tích hợp, approved request có thể được associate với expense report theo configuration. Nó là evidence pre-approval của chuyến đi/expected expenses, trong khi report ghi actual expenses.

SAP mô tả tạo report từ approved request hoặc gắn request vào report; có thể có nhiều reports liên quan một request. Nguồn: [SAP Help – Apply a Request to an Expense Report](https://help.sap.com/docs/CONCUR_REQUEST/ccfb1b533dd24f569506dc7fcad15891/4207c4fcd9a04755ae32c1594832285d.html).

Không suy pre-approved estimate cho phép mọi actual spend hoặc tự bỏ Expense approval. Không coi link request tồn tại là actual amounts đã match.

### 2.5. Expense approved khác paid

Workflow có thể đi qua approvers, processor rồi extract/integration vào financial system, và payment confirmation tùy implementation. Nguồn: [SAP Help – Workflow Basics, Professional Edition](https://help.sap.com/docs/CONCUR_EXPENSE/bb83754b1c5541808d50c09901e11475/084979eed00d4b79a3fcf8851ff46bbb.html?locale=en-US&state=PRODUCTION&version=2026_02).

Cần giữ riêng approval status, payment status, export/posting status và actual payment evidence. Một chữ Approved chưa đủ để ghi “đã hoàn ứng”.

## 3. Lập bảng policy rules trước cấu hình

### 3.1. Mỗi rule cần bảy thành phần

~~~text
Population/scope:
Data object và fields:
Calculation basis:
Comparison operator và threshold:
Trigger/time:
Response:
Evidence/owner:
~~~

Ví dụ:

~~~text
Scope: nhân viên nhóm DOM-TRAVEL theo policy v4.
Basis: tổng business meals của cùng employee/cùng expense date.
Condition: total >550.000 VND.
Trigger: được kiểm trước submission và khi sửa dữ liệu liên quan.
Response: warning + exception review theo workflow.
Evidence: daily total, entries, exception và approver decision.
~~~

Đây là requirement logic, chưa phải syntax Concur. Cần map sang feature/fields thực sự được site hỗ trợ.

### 3.2. Limit basis

| Policy viết | Basis phải làm rõ |
|---|---|
| Theo giao dịch | Parent amount hay itemized business amount? |
| Theo ngày | Expense date, timezone, cùng loại hoặc nhóm loại nào? |
| Theo đêm | Nightly room rate, tax/include meals không? |
| Theo người | Attendees nào tính, có host/no-show không? |
| Theo report | Gross, business, reimbursable hoặc approved amount? |
| Theo trip | Một request hay nhiều reports, date scope nào? |
| Theo tháng | Calendar month hay rolling period, cross-report scope? |

Không cấu hình550.000 trên mỗi meal entry rồi gọi đó là daily meal cap. Hai entries300.000 cùng ngày đều dưới550.000 nhưng tổng600.000 vượt policy ngày.

### 3.3. Boundary và equality

Viết rõ:

- “Vượt500.000”: điều kiện >500.000.
- “Từ200.000”: điều kiện ≥200.000.
- “Dưới30 ngày”: không giống “không quá30 ngày”.
- “Tối thiểu”: cần nêu inclusive hay exclusive nếu policy chưa rõ.

Một rule threshold đúng amount nhưng sai operator vẫn là sai nghiệp vụ.

Không dùng display rounding để quyết định boundary nếu underlying amount có precision khác.

### 3.4. Warning, block và exception approval

| Phản ứng | Ý nghĩa cần thiết kế |
|---|---|
| Information | Hướng dẫn người dùng, chưa tự chặn |
| Warning | Cho tiếp tục theo event nhưng cần biết action/review |
| Submission block | Không cho submit khi điều kiện còn valid |
| Workflow gate | Chặn bước tiếp theo đến khi đúng review/approval |
| Send back | Trả report về người dùng theo process |
| Reject/disallow amount | Quyết định business cần evidence và supported lifecycle |
| Payment hold | Trạng thái payment/receipt cần kiểm riêng |

Không ghi “limit1 triệu” mà không nói vượt thì warning, block hay cần additional approval.

Nếu policy cho ngoại lệ có thẩm quyền, một hard block không có exception path có thể không đáp ứng yêu cầu. Nếu policy cấm tuyệt đối, warning mà ai cũng tiếp tục được cũng không đủ.

### 3.5. Currency và conversion

Xác định:

- Transaction currency.
- Reimbursement/report currency.
- Currency của limit.
- Conversion source/date/method của implementation.
- Rounding và displayed precision.
- Policy cho domestic/international.

Ca chính dùng toàn VND để cô lập controls. Không suy các comparison fields trong mọi Concur rule tự quy đổi theo cùng cách.

Không nhân ngoại tệ bằng tỷ giá hiện tại của worksheet rồi so với system amount mà không kiểm actual conversion basis.

### 3.6. Effective dates và reports đang tồn tại

Một cấu hình mới có thể ảnh hưởng report/entry đã tạo khác report mới, tùy feature/trigger.

Cần chốt:

- Rule effective theo transaction date hay configuration activation.
- Report cũ draft/submitted xử lý thế nào.
- Có re-evaluation khi sửa employee/report fields không.
- Khi đổi policy/group, entry cũ có cần save/recheck không.
- Cách ghi exception trước/sau thay đổi.

Không tạo một rule inactive hoặc không đúng group rồi coi policy đã enforce.

## 4. Expense types, forms và accounting mapping

### 4.1. Expense type là category có behavior

Professional Edition cho phép cấu hình name/spend category, availability, itemization, policies/forms, attendee settings và accounting details. Nguồn: [SAP Help – Creating a New Expense Type](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/creating-new-expense-type).

Mẫu types học tập:

| Type | Business meaning | Form/control chính |
|---|---|---|
| Airfare | Vé công tác | Ticket/business purpose/payment type |
| Hotel | Parent hotel transaction | Itemization bắt buộc theo policy |
| Room Rate | Nightly lodging business charge | Night/date/rate basis |
| Business Meals | Meals cá nhân công tác theo ngày | Expense date/daily aggregate |
| Taxi | Ground transport | Route/purpose/receipt amount rule |
| Laundry | Dịch vụ giặt trong trip nếu policy cho | Trip duration/justification |
| Personal component | Phần cá nhân | Personal classification/settlement path |

Không tạo type chung “Other” để người dùng né receipt/limit của type đúng.

### 4.2. Availability theo policy

Kiểm:

- Type active.
- Type enabled cho đúng policy.
- Parent/category display.
- Entry/itemized-entry forms.
- Mobile availability nếu dùng.
- Required/optional/read-only fields.

Một type active toàn cấu hình chưa chứng minh user thấy nó trong report policy đang chọn.

SAP Learning nêu users thấy types theo policy của report; type choice liên quan entry form/account code/vendor list. Nguồn: [SAP Learning – Activating Expense Types and Account Codes](https://learning.sap.com/courses/getting-started-with-concur-expense-professional-edition-for-administrators/activating-expense-types-and-account-codes_eef0ba97-19d5-489a-8458-c0f7884e3a6f).

### 4.3. Không tùy tiện đổi system type

Một số spend categories/types có built-in behavior như hotel itemization hoặc mileage/travel allowance. Đổi label không làm thay nature của chúng.

Trước thêm/rename:

- Kiểm category và wizard.
- Kiểm existing rules/mappings/reports.
- Kiểm historical data classification.
- Kiểm account code.
- Chọn một naming convention dễ hiểu.
- Test cả new và existing entries trong scope.

Không đổi Hotel thành “Entertainment” rồi kỳ vọng behaviors tự thành entertainment.

### 4.4. Itemization khác allocation

Itemization phân rã một receipt/transaction theo thành phần chi phí.

Allocation phân bổ business cost sang cost center/project/WBS hoặc cost objects theo process.

Ví dụ:

- Hotel parent4.000.000 gồm room3.600.000, laundry200.000 và personal200.000: cần itemization/classification.
- Business3.800.000 phân bổ60% projectA và40% cost centerB: allocation.

Không dùng allocation để tách personal amount rồi vẫn giữ nó reimbursable business expense.

### 4.5. Parent và child không được double-count

SAP Learning mô tả itemizations là các thành phần của parent expense, với total/itemized/remaining amounts để đối chiếu. Nguồn: [SAP Learning – Itemizing Expenses](https://learning.sap.com/courses/concur-expense-learning-journey-for-customer-end-users/itemizing-expenses_fc90fd9a-6eba-4a59-b12e-df565f9e9bb9).

Control:

~~~text
Σ child itemization amounts = parent amount
Remaining =0 theo scope itemization
~~~

Report/control totals không cộng cả parent và children như các transactions độc lập.

Audit rules phải xác định chạy trên parent hay itemized lines. Hotel limit theo đêm không được so parent total ba đêm với one-night threshold.

### 4.6. Personal và payment type

Personal classification cho biết khoản không thuộc business reimbursement theo policy. Payment type cho biết cách đã trả và settlement responsibility.

Một hotel company-card charge4 triệu có personal200.000:

- Gross card transaction vẫn4 triệu.
- Business amount3,8 triệu theo ca.
- Personal200.000 cần reconciliation/settlement theo card policy.
- Không mặc định employee được reimburse4 triệu.
- Không mặc định hệ tự trừ200.000 vào out-of-pocket reimbursement.

SAP Learning mô tả personal checkbox ở itemization và nhấn mạnh cách reconcile personal expenses tùy policy công ty. Nguồn: [SAP Learning – Itemizing and Allocating Expenses](https://learning.sap.com/courses/working-with-the-approve-then-book-process-in-concur-request-travel-and-expense/itemizing-and-allocating-expenses_c08f568b-b459-4f91-a361-a90c9a51bb3e).

Không xóa personal card line chỉ để report total giảm; cần giữ gross transaction và đúng accounting/payment treatment.

### 4.7. Account code và cost objects

Mỗi expense type phải map đúng account code theo ledger/hierarchy và organizational context.

Professional account-code hierarchy có thể dùng report, entry hoặc allocation criteria tùy setup. Nguồn: [SAP Help – Account Code Hierarchy](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/account-code-hierarchy?locale=en-US&q=SU26&state=PRODUCTION&version=2026_04).

Cần đối chiếu:

- Type/category.
- G/L/account code.
- Company code/ledger mapping.
- Cost center/project/WBS.
- Tax fields nếu có.
- Payment type/liability mapping.
- Personal/card clearing path.

Một type có tên đúng chưa chứng minh financial posting đúng. Không đổi account code chỉ để một entry post qua khi cost object thật không hợp lệ.

## 5. Thiết kế limits và audit rules

### 5.1. Built-in expense type limits

Professional Edition có Expense Type Limits với Warn Over This Amount và Block Over This Amount theo expense type/group/currency trong guide được dẫn. Block ở đây liên quan submission theo description của feature. Nguồn: [SAP Concur – Expense Types Setup Guide, Limits](https://www.concurtraining.com/customers/tech_pubs/Docs/_Current/SG_Exp/Exp_SG_Expense_Types.pdf#page=20).

Không coi type limit đơn giản là engine cho mọi cumulative/trip/per-attendee policy. Chọn feature phù hợp basis và verify actual scope.

Mẫu:

| Type/basis | Warn over | Block over | Response học tập |
|---|---:|---:|---|
| Taxi per transaction | 300.000 | 500.000 | Warning hoặc block submit theo configured amount |
| Room rate per night | 1.200.000 | 1.600.000 | Chạy trên nightly component/basis phù hợp |
| Meals daily aggregate | 550.000 | Không hard cap trong ca | Warning + exception review |

Daily aggregate không được giả lập bằng per-entry type limit550.000.

### 5.2. Standard Edition cần mapping riêng

Standard có controls cho flag/prevent expense amounts và Expense Limits theo expense type hoặc nhóm types/time period theo tính năng enabled.

SAP Standard Compliance Controls mô tả cumulative limits có thể span nhiều expense reports, với scope country-specific cho feature được dẫn. Nguồn: [SAP Help – Compliance Controls, Standard Edition](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-administration-help/compliance-controls?locale=en-GB).

Không copy đường dẫn Professional Expense Type Limits sang Standard. Cũng không suy feature daily/cross-report ở Standard có cùng scope/semantics với mọi rule Professional.

### 5.3. Custom audit rules

Một rule cần:

- Name/code có thể truy.
- Trigger event.
- Applies-to scope.
- Conditional expression.
- Exception code/message.
- Severity/visibility.
- Active state.
- Re-evaluation behavior.
- Test cases.

SAP Professional mô tả custom audit rule monitor dữ liệu được nhập và được trigger bởi event; có thể tailor theo T&E rules của công ty. Nguồn: [SAP Help – Audit Rules Overview, Professional Edition](https://help.sap.com/docs/CONCUR_EXPENSE/bb83754b1c5541808d50c09901e11475/187a3b4a6f09101499a5b55cc96decaf.html).

Audit rule phát hiện điều kiện; workflow/payment controls quyết định hệ dừng hay tiếp tục ở các mốc liên quan. Không mặc định mọi exception có cùng behavior.

### 5.4. Trigger phải đúng mốc cần ngăn

Nếu muốn ngăn submit, rule chạy sau khi report đã vào workflow không thể được coi là pre-submission block.

Cần phân biệt Entry Save, Entry Submit, Report Save, Report Submit và Post Report Submit theo feature. SAP mô tả Post Report Submit exceptions không ngăn bước submission đã diễn ra. Nguồn: [SAP Concur – Audit Rules Setup Guide, Events](https://community.concur.com/marav43842/attachments/marav43842/ConcurExpense/25514/1/Exp_SG_Audit_Rules.pdf#page=15).

Test cả:

- Save entry.
- Submit report.
- Approver/processor edit.
- Send-back và resubmit.
- Thay field liên quan.
- Import/card/mobile path nếu có.

Không nói “rule không chạy” chỉ vì chưa tới event đã cấu hình.

### 5.5. Severity phải map với edition và workflow

Standard custom audit rules có Warn cho tiếp tục event và Block ngăn event theo guide. Nguồn: [SAP Help – Add a Custom Audit Rule, Standard Edition](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-administration-guides/add-custom-audit-rule).

Professional dùng exception levels và workflow thresholds/settings theo configuration. Không hard-code “level99 luôn block trong mọi site” hoặc “level1 luôn được bỏ qua”.

Readback actual exception severity, visibility và workflow settings trước khi ghi expected outcome.

### 5.6. AND/OR và quantified data

Ví dụ requirement:

~~~text
(Type = Taxi)
AND (Business amount ≥200.000)
AND (Receipt requirement chưa được đáp ứng)
~~~

Khác với:

~~~text
(Type = Taxi AND Amount ≥200.000)
OR Receipt missing
~~~

Biểu thức thứ hai có thể flag cả types không thuộc Taxi.

SAP hướng dẫn viết logic trước cấu hình và cảnh báo event/data-object combinations có thể có nhiều cách diễn giải. Nguồn: [SAP Help – Understanding Conditional Expressions](https://help.sap.com/docs/sap_concur/bb83754b1c5541808d50c09901e11475/84439f08bc9940d1bffbbb9003c6d2cc.html).

Với report-level rule dùng entry data, cần hiểu ANY/ALL/aggregation semantics. Một entry đạt không có nghĩa toàn report đạt.

### 5.7. Exception message phải hướng dẫn action

Mẫu học tập:

~~~text
Tổng Business Meals ngày… vượt550.000 VND theo policyTRV-v4.
Kiểm expense date và các entries cùng ngày. Nếu số liệu đúng, bổ sung lý do và gửi đúng luồng exception review.
~~~

Mẫu receipt:

~~~text
Taxi từ200.000 VND cần biên nhận theo policyTRV-v4.
Đính kèm receipt đúng entry hoặc dùng missing-receipt process nếu policy và cấu hình cho phép.
~~~

Không dùng message chỉ “Policy violation” làm người dùng không biết sửa field nào. Không ghi “sửa amount xuống hạn mức” khi actual expense thật cao hơn.

### 5.8. Duplicate controls độc lập

Card import và manual cash entry có thể mô tả cùng transaction. Duplicate alert là tín hiệu cần review, không tự chứng minh fraud hoặc chắc chắn duplicate.

Cần so transaction/reference/date/vendor/amount/currency/payment type và receipt. Không claim hệ luôn tự nhận diện mọi duplicate hoặc tự merge chính xác.

Một entry bị thiếu receipt không nên được tạo lại như cash entry chỉ để đính file thuận tiện.

### 5.9. Travel Allowance và actual-expense policy

Daily meals actual cap khác fixed/per-diem Travel Allowance.

Nếu dùng allowance:

- Xác định itinerary/days/country/rates/meal deductions.
- Kiểm loại expenses được tính vào allowance.
- Tránh reimbursing meal thực tế đồng thời allowance trái policy.
- Đọc feature/localization cụ thể.

Ca chính không dùng Travel Allowance hoặc mức luật định. Không lấy daily550.000 của ca làm per diem tự động phải trả dù employee không chi.

## 6. Biên nhận và missing-receipt process

### 6.1. Required receipt khác ảnh đã tải lên

Receipt controls cần trả lời:

- Expense types/payment types nào cần.
- Amount basis và operator.
- Line-level hay report-level attachment.
- Image, e-receipt, original paper hoặc loại được hỗ trợ.
- Itemization dùng receipt của parent thế nào.
- Missing-receipt declaration có được phép.
- Evidence review và workflow hold.

Một file tồn tại chưa chứng minh nội dung đọc được, đúng amount/date/vendor hoặc đúng transaction.

### 6.2. Receipt Handling trong Professional Edition

Receipt Limits có scope groups, active state, receipt type và condition editor; guide nêu rule dùng dữ liệu tại thời điểm expense được saved, cần thận trọng với employee/report fields thay đổi sau đó. Nguồn: [SAP Help – Create a New Receipt Limit](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/create-new-receipt-limit?q=SU26).

Do đó test:

- Entry mới.
- Entry save lại sau policy/group/report change.
- Itemization.
- Report submission.
- Approver/processor update.

Không suy receipt requirement tự reevaluate ở mọi field change nếu feature không làm vậy.

### 6.3. Standard receipt controls

Standard receipt settings có thể require line receipts theo types/cash/card amounts, allow report-level receipts, missing-receipt prompts và prevention tùy configuration. Nguồn: [SAP Help – Configure Receipt Handling Options, Standard Edition](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-administration-guides/configure-receipt-handling-options).

Không dùng một screenshot “report có attachment” để PASS line-level receipt requirement nếu line association chưa đúng.

### 6.4. Threshold học tập

| Type | Receipt requirement của ca |
|---|---|
| Airfare | Luôn cần evidence phù hợp |
| Hotel | Luôn cần hotel folio/receipt gắn đúng parent |
| Taxi | Amount≥200.000 VND cần receipt |
| Business Meals | Mỗi transaction≥200.000 cần receipt |
| Laundry | Luôn cần evidence trong hotel folio hoặc receipt phù hợp |
| Personal itemization | Giữ reconciliation/evidence của parent theo process |

Các thresholds là policy giả định, không phải luật thuế.

Taxi200.000 phải cần receipt theo inclusive condition. Taxi199.999 chưa chạm điều kiện này, nhưng có thể có controls khác.

### 6.5. E-receipt, rich data và card transaction

Card transaction chứng minh payment data, không tự luôn là receipt hợp lệ. Một số configurations/countries có thể chấp nhận rich data như đáp ứng receipt requirement.

SAP Standard Compliance Controls có mô tả rich-data treatment trong scope được hỗ trợ. Nguồn: [SAP Help – Compliance Controls, Standard Edition](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-administration-help/compliance-controls?locale=en-GB).

Trong ca chính giả định không dùng rich-data exemption. Nếu test thật dùng exemption, expected phải ghi rõ source/type và điều kiện áp dụng.

Không nói card feed luôn thay receipt hoặc e-receipt luôn cần thêm ảnh trong mọi site.

### 6.6. Missing receipt declaration là exception path có điều kiện

Cần chốt:

- Types nào cho declaration.
- Trường hợp nào không được thay receipt.
- Amount/period/population.
- Người được tạo/ký theo release và quyền.
- Text/attestation đã duyệt.
- Additional review/approval.
- Audit history và receipt-found-later process.

SAP Help mô tả missing receipt declaration như affidavit thay required receipt image khi feature/configuration cho phép. Nguồn: [SAP Help – Missing Receipt Declarations](https://help.sap.com/docs/CONCUR_EXPENSE/f45ee181c99e4d93afbab48a5b75ea50/74cee77cf6d24c43a3c5ecea1daeee31.html).

Quyền delegate/proxy có thể thay đổi theo edition/release/feature; kiểm actual capability, không suy mọi user thay người khác ký được.

Declaration không tự xóa limit violation hoặc chứng minh expense có business purpose.

### 6.7. Không dùng declaration để hợp thức hóa dữ liệu sai

Nếu receipt có nhưng amount/date/type nhập sai, sửa entry theo source đúng. Nếu transaction không có thật hoặc personal, declaration không biến nó thành business expense.

Nếu policy không cho missing receipt ở Hotel, không đổi Hotel thành Other để mở declaration path. Cần gửi lại hoặc xử lý theo authority của policy.

### 6.8. Receipt hold và approval gate

Nếu receipt được nộp sau submission hoặc có hold step, xác định:

- Report vào workflow lúc nào.
- Ai kiểm receipt.
- Điều kiện thoát hold.
- Report có đi tiếp/được extract trước receipt không.
- Missing-receipt exception đã được review chưa.

Không gọi submission thành công là receipt compliance đã hoàn tất.

## 7. Approval workflow theo chính sách

### 7.1. Phân công đúng mục đích

| Bước | Review chính |
|---|---|
| Employee submission | Accuracy, business purpose, receipts, attestation |
| Manager | Business necessity và policy exceptions thuộc authority |
| Cost object owner nếu có | Cost center/project allocation và budget ownership |
| Finance/authorized approver nếu cần | Amount/exception authority theo matrix |
| Expense processor | Receipt/coding/compliance và readiness cho integration |
| Financial/payment steps | Posting, card settlement và reimbursement theo implementation |

Không thay processor bằng manager nếu policy cần hai responsibilities khác nhau.

### 7.2. Workflow là policy-linked configuration

Professional workflows có steps/rules/options và có thể cần SAP Concur support tùy quyền/implementation. Nguồn: [SAP Help – Procedure: Creating a New Workflow](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/procedure-creating-new-workflow?locale=en-US&q=SU26&state=PRODUCTION&version=2026_05).

Không cấp administrator rộng chỉ để user sửa workflow. Xác nhận group-aware rights và các changes được tổ chức cho phép.

### 7.3. Matrix học tập

Ca chính dùng:

1. Manager review mọi report.
2. Finance review nếu business amount≥8.000.000 VND hoặc có exception cần Finance theo policy.
3. Expense processor review.
4. Export/payment flow theo implementation, ngoài kết quả approval của ca.

Finance rule đọc business amount sau loại personal theo defined field/mapping, không phải employee reimbursement.

Nếu native field/source chưa có đúng basis, phải cấu hình/mapping đúng hoặc dùng supported process control; không ghi đã tự động route theo business amount khi thực tế dùng gross.

### 7.4. Exception authority khác amount authority

Một approver được duyệt report10 triệu không tự có quyền chấp thuận mọi loại exception.

Cần matrix:

| Exception | Authority học tập |
|---|---|
| Room rate vượt warning, dưới hard cap | Manager ghi justification, Finance review |
| Daily meals vượt warning | Manager justification, Finance review |
| Missing receipt declaration hợp lệ | Reviewer/processor theo policy |
| Taxi vượt hard cap | Sửa/correction hoặc exception path đã chốt; không tự manager override |
| Personal card spend | Reconcile theo card policy, không reimbursable business |

Không dùng free-text comment như một approved override nếu hệ vẫn chưa có workflow/evidence phù hợp.

### 7.5. No approver, delegation và send back

Test:

- Manager mapping trống.
- Approver inactive.
- Employee đồng thời là approver.
- Delegation/substitution hợp lệ.
- Cost-object owner không resolve.
- Additional approver có/không authority.
- Send-back, correction, resubmit.
- Report amount đổi qua threshold sau correction.

Không cho test đi qua bằng gán tạm mình làm approver rồi bỏ mapping lỗi.

### 7.6. Blocking exceptions và step exit

Professional workflow có settings liên quan việc thoát step khi còn blocking exceptions; phải đọc actual options/rules. Không coi manager approve tự clear mọi exception. Nguồn: [SAP Help – Procedure: Creating a New Workflow](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/procedure-creating-new-workflow?locale=en-US&q=SU26&state=PRODUCTION&version=2026_05).

Readback cần gồm exception state tại submission, từng approval step và processor step nếu scope yêu cầu.

Một warning có thể vẫn hiện sau approved decision để audit; đừng xóa evidence chỉ để màn hình sạch.

### 7.7. Request/budget comparison không mặc định là Budget feature

Nếu approved request estimate8,5 triệu và actual business8,94 triệu:

- Difference440.000.
- Percentage khoảng5,176%.
- Cần rule/approval nào phụ thuộc policy và available fields/integration.
- Không tự đồng nghĩa budget availability đã được kiểm.

Nếu dùng SAP Concur Budget, đó là product/configuration scope riêng. Bài không giả định budget step đã enabled chỉ vì policy có từ “ngân sách”.

### 7.8. Readback runtime flow

Bằng chứng:

- Report ID/version/history.
- Policy/group.
- Actual resolved approvers và step sequence.
- Active/current step.
- Decisions/comments/timestamps.
- Exceptions tại decision.
- Send-back/resubmit changes.
- Processor result.
- Export/payment status trong scope.

Một approval email không thay actual report/task state. Không copy Approved từ request sang expense report.


## 8. Ca chính: một report có hotel itemization, daily meals và corporate card

### 8.1. Policy học tập TRV-DOM-v4

Nhóm employee DOM-TRAVEL, report policy P-DOM-v4, reimbursement currency VND.

Chuyến công tác giả định từ10/11 đến13/11/2026,4 ngày và3 đêm. Địa điểm là phạm vi nội địa giả định; không áp dụng mức luật định nào.

Concur Request được giả định đã tích hợp. Request RQ-A approved với expected business amount8.500.000 VND. Report ER-A được associate đúng request.

Rules:

| Rule ID học tập | Policy |
|---|---|
| L-ROOM | Room rate theo từng đêm: warning khi>1.200.000, block khi>1.600.000 |
| L-MEAL | Business meals cùng employee/ngày: warning khi tổng>550.000 |
| L-TAXI | Taxi mỗi transaction: warning khi>300.000, block khi>500.000 |
| R-HOTEL | Hotel luôn cần folio/receipt đúng parent |
| R-MEAL | Meal transaction≥200.000 cần receipt |
| R-TAXI | Taxi transaction≥200.000 cần receipt |
| R-LAUNDRY | Laundry cần evidence; được phép cho trip này theo policy |
| P-PERSONAL | Personal components không thuộc business/reimbursable amount |
| W-FIN | Finance review nếu business amount≥8.000.000 hoặc exceptions cần Finance |
| W-REQUEST | Actual business>105% request estimate cần Finance review trong ca |

W-REQUEST là policy comparison được thiết kế cho ca, không phải mặc định Concur tự có cùng rule/fields. Khi triển khai phải xác minh request/report amount semantics và cross-report scope.

### 8.2. Assumptions của ca

- Mọi transaction/report/limit amounts đều VND.
- Không tax, FX, cash advance hoặc Travel Allowance.
- Không duplicate card/manual entries.
- Airfare là company paid, không employee reimbursable.
- Hotel4 triệu là corporate card theo program có company settlement cho gross card transaction.
- Meals và taxis là out-of-pocket.
- Personal card amount không tự net against employee reimbursement trong mô hình.
- Approval chưa thực hiện; không có actual posting/payment.
- Các itemizations và daily rules có feature/mapping phù hợp trong thiết kế expected.
- Mọi data là giả định học tập, không personal data thật.

Không mang assumptions này sang mọi corporate card program. Liability/settlement arrangements phải được xác nhận ở implementation.

### 8.3. Transactions

| Parent/entry | Ngày/basis | Payment type | Gross amount |
|---|---|---|---:|
| Airfare E-AIR | Vé chuyến công tác | Company paid | 3.000.000 |
| Hotel E-HOT |3 đêm | Corporate card | 4.000.000 |
| Meals ngày10/11 |180.000 +220.000 | Out-of-pocket | 400.000 |
| Meals ngày11/11 |250.000 +330.000 | Out-of-pocket | 580.000 |
| Meals ngày12/11 |200.000 +350.000 | Out-of-pocket | 550.000 |
| Meals ngày13/11 |190.000 | Out-of-pocket | 190.000 |
| Taxi E-T1 |180.000 | Out-of-pocket | 180.000 |
| Taxi E-T2 |240.000 | Out-of-pocket | 240.000 |

Hotel được itemize thành:

| Child | Business/personal | Amount |
|---|---|---:|
| Room đêm10/11 | Business | 1.200.000 |
| Room đêm11/11 | Business | 1.300.000 |
| Room đêm12/11 | Business | 1.100.000 |
| Laundry | Business theo policy của ca | 200.000 |
| Personal minibar | Personal | 200.000 |
| Tổng | — | 4.000.000 |

Control hotel:

~~~text
1.200.000 +1.300.000 +1.100.000 +200.000 +200.000
=4.000.000
~~~

Không tạo5 entries mới ngoài parent rồi cộng thêm4 triệu parent trong report total.

### 8.4. Room-rate limit

| Nightly rate | So warning1.200.000 | So block1.600.000 | Expected |
|---:|---|---|---|
| 1.200.000 | Bằng, chưa vượt | Dưới | Không room-limit exception theo ca |
| 1.300.000 | Vượt100.000 | Dưới | Warning + exception review |
| 1.100.000 | Dưới | Dưới | Không room-limit exception |

Tổngroom3.600.000 chia3=1.200.000 là average, nhưng policy kiểm từng đêm. Average bằng threshold không xóa warning của đêm1.300.000.

Không so hotel parent4.000.000 với block1.600.000 để kết luận report bị block; basis của L-ROOM là room per night.

Personal minibar và laundry không thuộc room-rate basis của ca. Chúng vẫn phải đúng types/personal/evidence rules riêng.

### 8.5. Daily meals

~~~text
10/11:180.000 +220.000 =400.000
11/11:250.000 +330.000 =580.000
12/11:200.000 +350.000 =550.000
13/11:190.000         =190.000
~~~

| Date | Daily total | Compare550.000 | Expected |
|---|---:|---|---|
| 10/11 | 400.000 | Dưới | Không daily-meal warning |
| 11/11 | 580.000 | Vượt30.000 | Warning + exception review |
| 12/11 | 550.000 | Bằng | Không vượt theo rule> |
| 13/11 | 190.000 | Dưới | Không daily-meal warning |

Total meals:

~~~text
400.000 +580.000 +550.000 +190.000=1.720.000
~~~

Mỗi entry đều dưới550.000. Một per-entry limit550.000 sẽ không phát hiện ngày580.000; đây là test phân biệt rule basis.

Không đổi expense date của bữa330.000 sang ngày13/11 để né daily warning nếu receipt/business event xảy ra11/11.

### 8.6. Taxi và receipts

Taxi180.000:

- Dưới warning300.000.
- Dưới receipt threshold200.000.
- Không yêu cầu receipt bởi R-TAXI trong ca; vẫn cần required fields/business purpose.

Taxi240.000:

- Dưới warning300.000.
- Từ200.000 nên cần receipt.
- Ban đầu thiếu receipt theo dữ kiện test.

Expected initial receipt exception/requirement cho E-T2. Nó độc lập với taxi amount limit: expense trong limit vẫn thiếu receipt.

Policy ca cho phép missing receipt declaration cho Taxi theo conditions/authority đã chốt, nhưng không cho Hotel. Test cần xác minh available action, attestation và review, không tự giả định declaration làm mọi exception biến mất.

### 8.7. Meal receipts

Theo threshold≥200.000, các transactions cần receipt:

- 220.000.
- 250.000.
- 330.000.
- 200.000.
- 350.000.

Các transactions180.000 và190.000 chưa đạt threshold của R-MEAL.

Tất cả meal receipts cần thiết được giả định có đúng entry association trong baseline, ngoài Taxi E-T2 đã nêu.

Daily meal warning ngày11/11 vẫn còn dù cả250.000 và330.000 có receipt. Receipt compliance không tự chấp thuận vượt daily limit.

### 8.8. Initial expected state

| Control | Expected trước sửa receipt |
|---|---|
| Request association | RQ-A đúng employee/trip/report scope |
| Hotel itemization | Total4.000.000, remaining0 |
| Room warning | Có ở nightly1.300.000 |
| Room hard block | Không, mọi night≤1.600.000 |
| Meal daily warning | Có ngày580.000 |
| Taxi amount warning/block | Không |
| Taxi E-T2 receipt | Missing theo requirement |
| Personal component | 200.000 loại khỏi business/reimbursement |
| Approval | Chưa chạy, workflow chưa được coi approved |
| Observed | NOT RUN |

Nếu receipt rule được cấu hình là block submission, report chưa được submit khi E-T2 requirement chưa được đáp ứng. Nếu implementation dùng receipt hold thay vì submission block, expected lifecycle phải ghi lại theo thiết kế; không gọi hai cấu hình giống nhau.

Ca chính chọn required receipt phải được đáp ứng trước submission.

### 8.9. Sửa receipt bằng đúng path

Hai independent variants:

**Variant A:** Employee tìm được receipt E-T2 và attach đúng entry.

**Variant B:** Receipt thực sự mất; employee dùng declaration nếu feature, policy và authority cho phép.

Không chạy hai variants cộng dồn như hai receipts cần xử lý. Mỗi variant bắt đầu từ baseline missing receipt.

Readback:

- E-T2 requirement status.
- Đúng receipt/declaration association.
- Attestation/history nếu dùng.
- Exceptions khác còn hay hết.
- Report submission eligibility.

Room warning và daily-meal warning không tự hết do attach taxi receipt. Cần justification/review đúng workflow.

### 8.10. Gross, business và payment totals

Gross transactions:

~~~text
Airfare            3.000.000
Hotel              4.000.000
Meals              1.720.000
Taxi                 420.000
Gross total        9.140.000
~~~

Personal:

~~~text
Hotel personal       200.000
Business total     8.940.000
~~~

Out-of-pocket business:

~~~text
Meals1.720.000 +Taxi420.000=2.140.000
~~~

Company-paid/card gross:

~~~text
Airfare3.000.000 +Hotel4.000.000=7.000.000
~~~

Control:

~~~text
7.000.000 +2.140.000=9.140.000 gross
Business company-paid/card6.800.000
+Out-of-pocket business2.140.000
=8.940.000 business
~~~

Không gọi9.140.000 hoặc8.940.000 là employee reimbursement. Trong assumptions của ca, base employee reimbursement2.140.000 trước các settlement/cash-advance adjustments khác, vốn không có trong đề.

Personal corporate-card200.000 cần xử lý riêng theo policy; không tự giảm reimbursement xuống1.940.000 khi chưa có configured/legal business process cho offset đó.

### 8.11. Request comparison

Request expected business8.500.000. Actual business8.940.000.

~~~text
Difference=8.940.000−8.500.000=440.000

Difference%=440.000/8.500.000×100
           ≈5,1764706%

105% request=8.925.000
Actual vượt mốc này15.000
~~~

Theo W-REQUEST của ca, Finance review cần vì actual>105% request.

Không dùng out-of-pocket2.140.000 để nói report “thấp hơn request” khi request estimate bao gồm company-paid/card business amounts. Hai số không cùng basis.

Nếu nhiều expense reports dùng cùng request, policy cần xác định cumulative comparison. Bài baseline chỉ có một report; không suy native rule tự cộng mọi associated reports theo đúng model này.

### 8.12. Approval route

W-FIN cũng đạt vì business8.940.000≥8.000.000.

Expected:

~~~text
Employee submit sau khi receipt requirement đạt
    ↓
Manager review business purpose và exceptions
    ↓
Finance review theo amount/request/exception policy
    ↓
Expense processor review receipts/coding/personal/payment type
    ↓
Financial export/payment process theo implementation
~~~

Hai conditions Finance true không có nghĩa cần tạo hai Finance steps trùng nhau nếu design là OR. Phải kiểm actual flow deduplication/routing.

Không ghi Finance approved từ việc route có tên Finance. Cần active approver và decision evidence.

### 8.13. Expected decisions và giới hạn

Bài không quyết định thay approvers rằng room1.300.000 và meals580.000 được chấp thuận. Nó thiết kế route và hồ sơ:

- Reason vượt room rate.
- Reason meals vượt ngày.
- Valid receipt hoặc declaration của Taxi E-T2.
- Personal minibar excluded và settlement path.
- Request variance.
- Correct account/cost-object/payment mapping.

Nếu approver send back, employee sửa hoặc bổ sung evidence đúng sự thật rồi resubmit. Không giảm actual amounts xuống limits chỉ để rule hết.

### 8.14. Accounting illustration theo assumptions

Nếu mọi business expenses được approved và exported đúng, một mô hình tổng quát để đối chiếu là:

| Thành phần giả định | Amount |
|---|---:|
| Business expense charges | 8.940.000 |
| Personal/card receivable hoặc settlement account theo mapping | 200.000 |
| Total gross liabilities/clearing/payment counterparties | 9.140.000 |

Mô hình tách counterparties:

- Airfare company-paid clearing3.000.000.
- Corporate-card payable/clearing4.000.000.
- Employee payable2.140.000.

Actual FI entry/account sequence phụ thuộc integration và settlement timing; có thể đã có card/company-paid accounting trước đó. Không post cùng liability hai lần.

Đây là control model để review payment type mapping, không phải bút toán đã chạy hoặc một universal SAP Concur journal template. Tax/cash advances không nằm trong ca.

### 8.15. Completion criteria của ca

| Layer | Evidence cần có |
|---|---|
| Policy/group | ER-A dùng P-DOM-v4 đúng employee scope |
| Types/forms | Hotel/meals/taxi/payment fields đúng |
| Limits | Night/day/transaction basis đúng |
| Receipts | Required entries đáp ứng hoặc declaration được phép |
| Personal |200.000 giữ reconciliation và excluded đúng |
| Request | RQ-A và amount basis đúng |
| Workflow | Manager/Finance/processor thực tế đúng sequence |
| Financial | Export/target/payment statuses đọc riêng nếu scope có |
| Results | Gross9,14m, business8,94m, reimbursement base2,14m được giải thích |

Observed: NOT RUN. Các amounts trên là expected/input học tập; không có evidence approval hoặc payment thật.

## 9. Thiết lập, readback và quản lý thay đổi

### 9.1. Inventory trước thay đổi

Lưu:

- Entity/edition/release/UI.
- Employee groups và policy assignments.
- Report forms/entry forms/allocation forms.
- Active expense types/spend categories/itemization.
- Payment types và card programs.
- Current limits/audit rules/exceptions.
- Receipt/declara­tion/hold settings.
- Workflow steps/rules/approver mappings.
- Request/Budget/integration scope nếu có.
- Account-code/cost-object mappings.
- Change log và active version/context.

Không chụp một dòngTaxi limit rồi gọi đó là toàn bộ policy configuration.

### 9.2. Mapping document

| Requirement | Configuration mechanism | Actual fields/basis | Response | Runtime evidence |
|---|---|---|---|---|
| Taxi per-entry cap | Type limit hoặc rule phù hợp | Amount/type/group/currency | Warn/block | Entry/report exceptions |
| Meals daily | Cumulative feature/audit design hỗ trợ | Employee/date/types/personal scope | Warn + review | Daily total và task |
| Hotel nightly | Itemization/rate basis + limits | Room child/night/date | Warn/block | Nightly items |
| Receipt | Receipt Handling + enforcement | Type/amount/payment/group | Required/hold/block | Attachment/status |
| Finance route | Workflow conditions | Business amount/request/exception | Additional step | Runtime flow |
| Personal | Classification/payment mapping | Parent/child/payment type | Exclude/reconcile | Report/financial totals |

Nếu feature không hỗ trợ exact basis, ghi gap và proposed control. Không dùng custom field nhập tay mà gọi nó là automatic daily calculation nếu chưa có automation/evidence.

### 9.3. Trình tự thực hành

1. Chốt policy requirements và test expected.
2. Chuẩn bị cấu hình/test users phù hợp scope.
3. Tạo/copy policy theo hướng dẫn edition.
4. Duy trì types/forms/account mapping.
5. Duy trì limits/audit rules/exceptions.
6. Duy trì receipt handling và declarations.
7. Duy trì workflow/routing.
8. Save/activate theo lifecycle được hỗ trợ.
9. Rời màn hình, mở lại và readback.
10. Tạo reports/entries test mới.
11. Chạy positive/negative/boundary cases.
12. Kiểm runtime effects và remaining limitations.

Không cần xin thêm quyền người dùng chỉ để đọc/test trong scope đã được giao; nhưng actual restricted administrator changes phải do người có quyền của tổ chức thực hiện. Bài không thao tác trên site thật.

### 9.4. Kiểm hierarchy và overlapping rules

Hai rules cùng áp có thể:

- Tạo hai exceptions độc lập.
- Dùng group inheritance khác.
- Có type-limit rule cùng custom daily rule.
- Receipt requirement và receipt audit rule cùng hiện.
- Workflow condition route duplicate steps nếu thiết kế không rõ.

Lưu active matching rules và exact scope. Không chỉ tắt một rule để warning biến mất mà chưa biết policy nào bị mất control.

Ví dụ meals230.000 có thể vừa cần receipt per-entry vừa thuộc daily total vượt550.000. Hai exceptions không nhất thiết là duplicate configuration.

### 9.5. Rule activation và existing data

Test theo trạng thái:

- New entry/new report.
- Draft entry đã có trước activation.
- Report saved/submitted trước change.
- Send-back rồi resubmit.
- Policy/group change.
- Itemization edit.
- Processor reclassification.

Không suy one-time save của admin tự reevaluate mọi historical report. Ghi rõ test nào đã xác minh và test nào N/A.

### 9.6. Rollback có giới hạn

Phục hồi configuration không tự đảo:

- Approval decisions đã có.
- Exceptions/history đã ghi.
- Reports đã exported.
- FI postings.
- Card settlements/payments.

Nếu rollback cần, inventory affected reports và downstream states. Không delete audit history để làm giống chưa từng đổi.

## 10. Các ca mở rộng cần kiểm riêng

### 10.1. Một ngày nằm trên nhiều reports

Daily meals300.000 ở reportA và280.000 ở reportB cùng employee/date.

Policy daily aggregate580.000 có thể vượt550.000, nhưng implementation chỉ cộng trong một report sẽ bỏ sót.

Cần chốt feature có cross-report aggregation không và report statuses nào được tính. Nếu không tự động bao phủ, thiết kế monitoring/review phù hợp và ghi limitation.

Không hướng dẫn employee tách reports để né limit.

### 10.2. Meals trong hotel folio

Breakfast200.000 trong hotel itemization có tính vào daily meals không?

Cần đọc policy:

- Nếu có, mapping type/category/date phải đưa nó vào đúng daily total.
- Nếu không, xác định room package hoặc allowance treatment và tránh double reimbursement.
- Receipt parent không tự chứng minh daily aggregation đúng.

Không bỏ meal child khỏi daily calculation chỉ vì parent type là Hotel.

### 10.3. Attendee-based expenses

Nếu business meal có nhiều attendees, cần xác định:

- Ai nằm trong denominator.
- Host có được tính.
- Unnamed attendees/no-shows.
- Personal participant treatment.
- Cost per attendee equal hay actual allocation.
- Receipt/attendee fields required.
- Limits theo entry/per attendee/day.

Không chia total cho một attendee count nhập tùy ý để expense xuống threshold.

### 10.4. Trip dates và personal extension

Nếu employee ở thêm cuối tuần cá nhân:

- Tách business itinerary/purpose với personal period.
- Itemize personal hotel/transport theo policy.
- Kiểm request dates và approved changes.
- Không tự biến tất cả charges trong cùng trip thành business.

Không dùng report name “Công tác” làm evidence mọi entry thuộc business purpose.

### 10.5. Currency và card feed

Card amount có thể dùng settlement currency khác receipt currency. Itemization phải reconcile đúng selected amount basis và FX handling của site.

Không nhập lại manual expense nếu card transaction đang về chậm mà chưa có matching/duplicate plan. Không dùng receipt net amount và card gross/FX amount như cùng một số.

### 10.6. Mileage và allowances

Mileage cần quantity/unit/rate/date/car configuration phù hợp; không nhập amount như taxi nếu thực tế là personal car mileage.

Allowances cần itinerary/rate/deduction logic riêng. Policy actual-meals cap không tự thành allowance.

Các mức rates thật phải lấy từ policy/configuration/localization có hiệu lực; bài không quy định mileage hoặc per-diem statutory rates.

### 10.7. Receipt compliance và tax reclaim

Receipt policy của công ty khác điều kiện thuế. Không kết luận được khấu trừ/hoàn thuế chỉ vì hệ cho submit image hoặc declaration.

Nếu có tax configuration, cần đúng country/type/receipt/evidence và validation theo process chuyên trách. Bài không đưa lời khuyên thuế hoặc gán tax deductibility cho các examples.

### 10.8. Mobile/delegate/processor paths

Kiểm cùng policy rules qua:

- Web manual entry.
- Mobile capture.
- Card import.
- ExpenseIt/e-receipt nếu có.
- Delegate preparation/submission theo quyền.
- Approver/processor edits.

Không coi OCR đọc được amount là receipt validity đã được xác nhận. Không coi delegate có quyền prepare là có quyền ký mọi declaration/attestation; kiểm release và policy cụ thể.


## 11. Chẩn đoán khi observed khác expected

### 11.1. User không thấy expense type

Kiểm:

1. Đúng employee/group và report policy chưa.
2. Type active và enabled cho policy chưa.
3. Entry hay itemized-entry availability.
4. Form/spend category/parent.
5. Web/mobile scope.
6. Rule/policy effective context.
7. Actual user permission/profile.

Không tạo thêm type gần giống chỉ để type xuất hiện khi nguyên nhân là policy assignment sai.

### 11.2. Limit không phát hiện khoản vượt

Kiểm:

- Amount field và currency.
- Per-entry hay aggregate.
- Parent hay child itemization.
- Expense date/ngày lưu trú/ngày report.
- Group scope/hierarchy.
- Active state.
- Trigger đã chạy chưa.
- Operator > hay ≥.
- Personal/credit/negative entries có được include không.
- Có missing data khiến calculation khác không.

Một rule đúng syntax nhưng so parent4 triệu với nightly cap là sai basis. Một daily rule chỉ tính một report là chưa bao phủ cross-report policy.

### 11.3. Block trong khi policy chỉ yêu cầu review

Kiểm exception level, workflow submission/step-exit thresholds, type-limit block và receipt blocks.

Có thể hai controls cùng tác động. Không chỉ hạ severity toàn site để một report đi qua.

Nếu policy cho exception approval, thiết kế path có authority/evidence; đừng biến block thành warning mà bỏ additional review.

### 11.4. Receipt có nhưng requirement chưa đạt

Kiểm:

- File attached đúng report hay đúng line.
- Parent/child association.
- Receipt type/source.
- Entry đã save/re-evaluate chưa.
- Image còn processing hoặc không đọc được.
- E-receipt/rich-data treatment.
- Wrong expense/payment type.
- Current rule/group/policy.

Không duplicate entry để attach receipt lần nữa. Không đánh dấu receipt received thủ công nếu actual evidence chưa có và quyền/process không cho.

### 11.5. Declaration không available

Kiểm edition/release, policy/type settings, receipt-required status, payment type, report state và user/delegate/proxy capability.

Không kết luận feature lỗi từ một user không thấy menu. Không đổi type hoặc log in như employee khác để tạo declaration.

Nếu policy không cho declaration, remaining action là tìm receipt hoặc đúng exception process được chốt.

### 11.6. Approval route khác matrix

So:

- Policy workflow assignment.
- Amount basis và personal inclusion.
- Request amount/cross-report scope.
- Condition AND/OR.
- Manager/authorized-approver mapping.
- Cost-object allocations.
- Current step và skip/timeout rules.
- Resubmission/re-evaluation behavior.

Một report gross9,14 triệu và business8,94 triệu đều vượt8 triệu nên không phân biệt được route dùng field nào. Test thêm dữ liệu hai values nằm hai phía threshold để xác định basis.

### 11.7. Approved report nhưng reimbursement khác expected

Kiểm:

- Company paid/corporate card/out-of-pocket.
- Personal amount.
- Cash advances.
- Approved/reimbursable amounts khác transaction total.
- Payment-type program/liability.
- Allocation/accounting extracts.
- FX/tax/fees.
- Existing payment/clearing.

Không nói thiếu reimbursement chỉ vì bank payment nhỏ hơn gross report. Trong ca, out-of-pocket2,14 triệu mới là reimbursement base theo assumptions.

### 11.8. Report approved nhưng FI/payment chưa có

Truy riêng export/batch, integration message, target accounting document, posting error và payment status.

Không submit lại report để tạo payment khi export outcome chưa rõ. Tìm existing downstream documents trước retry để tránh duplicate liability/payment.

### 11.9. Issue note

~~~text
Entity / edition / release:
Employee/group/report policy:
Report/entry/itemization IDs:
Policy document/version:
Expected rule basis:
Actual data/amount/currency:
Active configuration:
Trigger/event:
Exception code/severity/text:
Workflow state/resolved approver:
Receipt/request/payment context:
Observed:
Evidence:
Root cause confirmed/suspected:
Next action/owner:
~~~

Không gọi mọi sai khác là “Concur không áp policy”. Nêu đúng layer chưa được xác minh.

## 12. Ma trận nghiệm thu

### 12.1. Independent baselines

Mỗi test cần data/status phù hợp. Một report đã submit/approve/export không còn baseline draft ban đầu.

Không gắn cả “có receipt” và “không receipt” vào cùng một run rồi đánh dấu hai cases PASS. Chuẩn bị variants độc lập hoặc ghi rõ correction/retest sequence.

### 12.2. Tests tối thiểu

| ID | Test | Expected cần chứng minh | Observed |
|---|---|---|---|
| C01 | Type/policy assignment | User thấy đúng types/forms trong policy được giao | NOT RUN |
| C02 | Taxi warning boundary |300.000 chưa vượt;300.001 vượt theo> | NOT RUN |
| C03 | Taxi block boundary |500.000 chưa vượt;500.001 block theo> | NOT RUN |
| C04 | Receipt inclusive boundary |199.999/200.000/200.001 đúng requirement≥ | NOT RUN |
| C05 | Missing receipt trong amount limit | Receipt control vẫn tác động độc lập | NOT RUN |
| C06 | Valid receipt nhưng over daily meal | Receipt không xóa amount exception | NOT RUN |
| C07 | Daily meals split entries |300.000+280.000 cùng ngày được so aggregate580.000 | NOT RUN |
| C08 | Daily equality |550.000 không vượt rule>550.000 | NOT RUN |
| C09 | Across reports | Scope aggregation đúng hoặc limitation ghi rõ | NOT RUN |
| C10 | Nightly hotel | Average không che một night vượt | NOT RUN |
| C11 | Parent/child counting | Không double-count; itemizations reconcile parent | NOT RUN |
| C12 | Personal card amount | Business/reimbursement/settlement tách đúng | NOT RUN |
| C13 | Missing-receipt declaration | Chỉ path/roles/types được phép | NOT RUN |
| C14 | Trigger timing | Save/submit/post-submit cho đúng response stage | NOT RUN |
| C15 | Rule groups/hierarchy | Đúng population và overlapping controls | NOT RUN |
| C16 | Approval amount boundary |7.999.999/8.000.000/8.000.001 theo inclusive threshold | NOT RUN |
| C17 | Approval basis discrimination | Gross và business nằm hai phía threshold | NOT RUN |
| C18 | Request comparison | Đúng request/version/amount và operator | NOT RUN |
| C19 | No approver/send-back/resubmit | Runtime flow đúng; không bypass ngoài policy | NOT RUN |
| C20 | Approver/processor edits | Rules/receipts re-evaluate theo actual feature | NOT RUN |
| C21 | Web/mobile/card path | Same policy semantics trong supported channels | NOT RUN |
| C22 | Account/payment mapping | Export/target amounts không double-post | NOT RUN |
| C23 | Existing report sau config change | Ghi actual behavior, không suy new-report result | NOT RUN |
| C24 | Duplicate/retry | Không tạo lại expense/payment khi outcome chưa rõ | NOT RUN |

Với C17, baseline riêng có gross8.100.000 và personal300.000, business7.800.000, không other Finance exceptions. Policy chỉ dùng business amount nên không route Finance theo amount; nếu actual route có Finance, điều tra source condition trước kết luận.

### 12.3. PASS/FAIL và giới hạn

| Result | Khi dùng |
|---|---|
| PASS | Đúng data/configuration/event và actual outcomes khớp expected có evidence |
| FAIL | Sai khác đã được chứng minh đủ context |
| INCONCLUSIVE | Thiếu basis/trigger/status hoặc bị control khác che |
| BLOCKED TEST | Không thể chạy do quyền/môi trường/data |
| NOT RUN | Chưa thực hiện |

Một report không submit được vì thiếu cost center không đủ PASS cho missing-receipt block. Cần isolate đúng cause.

Một test warning phải chứng minh exception và continuation behavior theo stage, không chỉ nhìn màu icon.

### 12.4. Test record

~~~text
Test ID:
Entity/edition/release:
Policy/group/user:
Configuration version:
Report/entry/itemization IDs:
Input/payment type/currency:
Receipt/request context:
Calculation and comparison:
Trigger:
Expected exception/message:
Expected submit/workflow outcome:
Observed: NOT RUN
Actual approvers:
Evidence:
Decision: NOT ASSESSED
Remaining action:
~~~

Không điền fake report IDs hoặc approval timestamps để trình bày như đã chạy.

## 13. Bài tập thực hành độc lập

Mỗi bộ là dữ liệu giả định riêng. Không cộng với report ER-A. Tất cả đều NOT RUN trên SAP.

### 13.1. Bộ A – Per-entry và daily aggregate

Policy:

- Meals daily total>500.000 tạo warning.
- Mỗi meal transaction≥200.000 cần receipt.
- Không per-entry hard cap trong bài.
- Cùng employee/date, cùng VND, business expenses.
- Hai transactions180.000 và340.000.
- Receipt của340.000 đã có hợp lệ;180.000 không có receipt.
- Không other controls.

Yêu cầu:

1. Daily total và amount vượt?
2. Entry nào cần receipt?
3. Daily warning có còn khi receipt340.000 đã attach?
4. Per-entry limit500.000 có phát hiện daily breach không?
5. Có đổi date của340.000 sang hôm sau để né warning không?

### 13.2. Bộ B – Nightly hotel và itemization

Parent hotel5.000.000, gồm:

- Room3 đêm:1.400.000,1.700.000,1.500.000.
- Business parking200.000.
- Personal200.000.

Policy:

- Room warning khi>1.500.000/đêm.
- Room block khi>1.800.000/đêm.
- Hotel cần receipt.
- Business parking được phép trong ca.
- No tax/FX/other controls.

Yêu cầu:

- Parent reconciliation?
- Night nào warning/block?
- Average nightly rate có thay từng night không?
- Business amount?
- Nếu corporate card trả parent5 triệu, employee có tự được reimburse5 triệu không?

### 13.3. Bộ C – Receipt và severity boundaries

Taxi policy:

- Warning>250.000.
- Block submission>400.000.
- Receipt≥150.000.
- Block missing-required-receipt trước submission trong ca.

Các dòng độc lập:

| Câu | Amount | Receipt |
|---|---:|---|
| C1 | 149.999 | Không |
| C2 | 150.000 | Không |
| C3 | 250.000 | Có |
| C4 | 250.001 | Có |
| C5 | 400.000 | Có |
| C6 | 400.001 | Có |

Yêu cầu chỉ ra receipt requirement, amount warning và hard-block result. Nếu vừa warning vừa block áp dụng, nêu cả hai conditions hoặc behavior display cần kiểm; không suy một message duy nhất.

### 13.4. Bộ D – Payment totals

Report có:

- Airfare company-paid2.000.000, toàn business.
- Hotel corporate-card3.300.000, business3.000.000 và personal300.000.
- Meals out-of-pocket900.000, toàn business.
- Taxi out-of-pocket200.000, toàn business.

Không cash advance/tax/FX. Card program giả định company settle gross card amount; personal card reconciliation không tự offset reimbursement.

Yêu cầu:

1. Gross total?
2. Business total?
3. Personal total?
4. Employee reimbursement base?
5. Company-paid/card gross?
6. Có tự giảm reimbursement base thêm300.000 không?
7. Vì sao approval basis phải nêu gross/business/reimbursable?

### 13.5. Bộ E – Request comparison

Approved request estimate5.000.000 cho toàn business spend.

Report actual:

- Gross5.600.000.
- Personal200.000.
- Business5.400.000.
- Out-of-pocket1.000.000.

Policy Finance review khi business actual>110% request. Không other Finance route condition.

Yêu cầu:

- Correct actual basis?
- Threshold amount?
- Difference và percentage vs request?
- Finance route có do rule này kích hoạt không?
- Nếu business actual5.500.000 hoặc5.500.001 thì sao?
- Có dùng out-of-pocket1 triệu để kết luận actual dưới request không?

### 13.6. Bộ F – Trigger và workflow

Một custom rule được thiết kế cho Post Report Submit. Condition phát hiện missing business purpose. Policy requirement lại muốn ngăn report đi vào workflow nếu missing purpose.

Yêu cầu:

- Thiết kế trigger hiện tại có đáp ứng pre-submission block không?
- Cần kiểm/mapping gì?
- Nếu manager approve sau đó, có tự chứng minh purpose đã đầy đủ không?
- Message/field requirement nên được ghi thế nào trong test?

### 13.7. Bộ G – Approval amount basis

Policy cần Finance nếu business amount≥6.000.000.

Các reports independent, không exceptions khác:

| Câu | Gross | Personal | Business |
|---|---:|---:|---:|
| G1 | 6.100.000 | 300.000 | 5.800.000 |
| G2 | 6.000.000 | 0 | 6.000.000 |
| G3 | 6.400.000 | 100.000 | 6.300.000 |

Yêu cầu:

- Expected amount routing?
- Test nào phân biệt rõ gross vs business field?
- Nếu group Finance rỗng, có được ghi route PASS chỉ vì tên step xuất hiện?
- Nếu send-back correction làm business amount đổi qua threshold, cần test gì?

### 13.8. Bộ H – Chẩn đoán evidence

Nêu bước tiếp theo:

- H1: Type active nhưng employee không thấy.
- H2: Hotel parent lớn hơn one-night cap, system block toàn amount.
- H3: Receipt ở report level nhưng rule cần line-level.
- H4: Meal daily total bị thiếu breakfast child trong Hotel.
- H5: Declaration được tạo, taxi amount vẫn vượt hard cap.
- H6: Request Approved, expense report vẫn Pending Approval.
- H7: Expense approved, integration error chưa có FI document.
- H8: Card transaction và manual cash entry cùng receipt.
- H9: Admin đổi policy rồi chờ entry cũ tự reevaluate mà chưa save/test.
- H10: Approver chỉ xem warning message, chưa có decision authority cho exception.
- H11: Report reimbursement nhỏ hơn gross đúng bằng company-paid/card amounts.
- H12: Mobile OCR nhập sai currency.

Không dùng một giải pháp “tắt rule” cho mọi trường hợp.

## 14. Tự đối chiếu

### 14.1. Đáp án bộ A

~~~text
Daily total=180.000+340.000=520.000
Excess=20.000
~~~

340.000 cần receipt theo≥200.000, đã có.180.000 chưa chạm receipt threshold của ca.

Daily warning vẫn có vì total520.000>500.000. Receipt không giải quyết amount breach.

Per-entry500.000 sẽ bỏ sót hai entries đều dưới500.000. Không đổi ngày trái actual transaction để né policy.

### 14.2. Đáp án bộ B

~~~text
Room total=1.400.000+1.700.000+1.500.000=4.600.000
+Parking200.000+Personal200.000=5.000.000
~~~

Night1.700.000 vượt warning1.500.000 nhưng dưới block1.800.000. Night1.500.000 bằng warning threshold nên chưa vượt. Night1.400.000 dưới.

Average≈1.533.333 không thay requirement per night. Business amount4.800.000.

Corporate-card gross5 triệu không phải employee reimbursement. Cần payment-type/card-program mapping và personal settlement; không tự tạo employee payable5 triệu.

### 14.3. Đáp án bộ C

| Câu | Receipt requirement | Amount condition | Submission theo assumptions |
|---|---|---|---|
| C1 | Chưa cần bởi threshold | Không warning/block | Không bị các controls này chặn |
| C2 | Cần, đang thiếu | Không amount warning | Bị receipt control chặn |
| C3 | Cần, đã có | Bằng250.000, chưa warning | Không amount block |
| C4 | Cần, đã có | Warning | Có thể tiếp tục theo warning policy |
| C5 | Cần, đã có | Warning; bằng400.000, chưa hard block | Không hard block theo> |
| C6 | Cần, đã có | Vượt warning và block | Block submission |

Actual display có thể gộp hoặc hiện exceptions theo implementation; phải kiểm. Không bỏ condition warning chỉ vì block cũng đúng, hoặc suy hai separate messages luôn hiện.

### 14.4. Đáp án bộ D

~~~text
Gross=2.000.000+3.300.000+900.000+200.000
     =6.400.000

Business=2.000.000+3.000.000+900.000+200.000
        =6.100.000

Personal=300.000
Employee reimbursement base=900.000+200.000=1.100.000

Company-paid/card gross=2.000.000+3.300.000=5.300.000
~~~

5.300.000+1.100.000=6.400.000.

Không tự giảm1.100.000 thành800.000 vì đề không có offset process. Personal300.000 cần reconciliation riêng.

Gross/business/reimbursable khác nhau, nên routing có thể khác nếu dùng sai field.

### 14.5. Đáp án bộ E

Correct actual basis5.400.000.

~~~text
110% request=5.500.000
Difference=5.400.000−5.000.000=400.000
Difference%=8%
~~~

Rule actual>110% chưa true. Gross5.600.000 không phải basis được chốt.

Business5.500.000 bằng threshold, chưa vượt.5.500.001 vượt theo operator>.

Out-of-pocket1 triệu không cùng scope với request toàn business spend. Không dùng nó để so.

### 14.6. Đáp án bộ F

Post Report Submit không ngăn submission đã diễn ra theo semantics event. Cần mapping required field/pre-submit validation hoặc trigger/block ở mốc phù hợp, cùng actual exception/workflow settings.

Manager approval không tự chứng minh field purpose đã được điền/correct. Phải đọc actual data và authority.

Test ghi expected “không vào workflow khi purpose thiếu”, actual entry/report field, event fired và submit result. Nếu report vào workflow rồi mới alert, requirement chưa đạt.

### 14.7. Đáp án bộ G

| Câu | Finance theo amount |
|---|---|
| G1 | Không |
| G2 | Có |
| G3 | Có |

G1 phân biệt gross6,1 triệu và business5,8 triệu hai phía threshold.

Step tên Finance nhưng không resolve được approver chưa đủ PASS cho usable route. Cần actual user/group/fallback và task state.

Send-back correction cần kiểm reevaluation và route của report sau resubmission, tránh giữ/skip step theo amount version cũ ngoài policy.

### 14.8. Đáp án bộ H

| Câu | Bước kiểm tiếp |
|---|---|
| H1 | Policy assignment/availability/forms/mobile scope của user |
| H2 | Parent-vs-nightly itemization basis và active limit rule |
| H3 | Line association/receipt type/re-evaluation, không chỉ attachment tồn tại |
| H4 | Meal type/date/category mapping và daily aggregation scope |
| H5 | Declaration chỉ xử lý receipt path; amount hard cap còn cần xử lý riêng |
| H6 | Request approval và Expense workflow là hai trạng thái khác |
| H7 | Truy export/target error, không submit lại để thử payment |
| H8 | Review matching/duplicate data và payment types trước correction |
| H9 | Test actual trigger/existing-data behavior sau configuration change |
| H10 | Kiểm exception authority/workflow decision evidence |
| H11 | So payment-type totals trước kết luận thiếu reimbursement |
| H12 | Sửa currency theo source, kiểm conversion/receipt và rule rerun |

Không hạ severity hoặc đổi expense type để giấu dữ liệu sai. Giải thích actual cause và dùng đúng correction lifecycle.

## 15. Evidence và bàn giao

### 15.1. Gói cấu hình

- Business policy ID/version/effective scope.
- Employee groups/report policies.
- Types/forms/itemization/attendee settings.
- Limit/audit/receipt rules với operators/currency/basis.
- Exceptions/messages/severity/visibility.
- Workflow steps/conditions/approver mapping.
- Request/payment/card/financial mappings.
- Active configuration readback.
- Tests và limitations.

Nếu một control manual, nêu rõ owner và evidence cần ghi. Không gọi attachment hướng dẫn là automated enforcement.

### 15.2. Gói runtime

- Report/entry/itemization IDs và dates.
- Actual data/payment types.
- Receipt/declaration associations.
- Daily/nightly/transaction calculations.
- Request link và comparison basis.
- Exception codes/timestamps/events.
- Resolved approvers, decisions và processor result.
- Gross/business/reimbursable totals.
- Export/FI/payment evidence nếu thuộc scope.
- Remaining issues/owners.

Không tạo IDs hoặc screenshots giả. Các cases trong bài chỉ là expected học tập.

### 15.3. Mẫu kết luận Functional

~~~text
Policy và population:
Expense types/forms/mapping:
Limits và basis:
Receipt requirements:
Exceptions và authority:
Workflow actual:
Request comparison:
Gross/business/reimbursement reconciliation:
Financial/payment status:
Evidence:
Các bước NOT RUN / limitations:
Remaining action/owner:
~~~

Kết quả review phải giải thích vì sao một khoản được cảnh báo, bị chặn hoặc cần thêm phê duyệt, và số tiền nào thực sự thuộc reimbursement. Một report submit thành công chỉ xác nhận một mốc trong chuỗi kiểm soát đó.
