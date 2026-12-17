# Thực hành truy expense report bị trả về hoặc đã phê duyệt đến chứng từ FI và trạng thái chi trả

## 1. Mục tiêu của một lần truy report

Employee hỏi “report đã approved nhưng chưa nhận tiền” hoặc “report bị trả về, sửa xong có cần lập lại không”. Câu trả lời cần dựa trên đúng report, workflow history, financial posting và payee; không chỉ dựa trên một nhãn trạng thái.

SAP Learning mô tả report sau submit có thể đi qua approval, expense processing, financial integration, payment và notification. Nếu bị send back, người dùng đọc comments, sửa và resubmit theo process. Nguồn: [SAP Learning – Submitting an Expense Report](https://learning.sap.com/courses/concur-expense-learning-journey-for-customer-end-users/submitting-an-expense-report-claim_e7c596e0-56a7-4ae1-bf19-07ed483527a8).

Bài thực hành cách nối dữ liệu Concur với SAP FI để xác định:

- Report đang ở bước nào và ai cần xử lý.
- Lần send back nào yêu cầu sửa dữ liệu gì.
- Phiên bản nội dung nào đã được approved/exported.
- FI document nào thực sự đã được tạo.
- Số tiền nào thuộc employee reimbursement, card settlement hoặc clearing khác.
- Payee nào đã được xử lý và feedback về Concur đã đến đâu.

### 1.1. Kết quả học tập

Người học cần có thể tạo một hồ sơ trace có:

1. Identity report và employee/system đúng.
2. Timeline submission, send-back, correction và approval.
3. Liên kết queue/import/acknowledgment/posting confirmation.
4. Journal entry và amount/cost-object/payment-type reconciliation.
5. Open item, payment/clearing references và remaining amounts.
6. Payment confirmation theo cơ chế thực tế.
7. Kết luận giới hạn và next action/owner.

Không cần ép mọi trạng thái thành “Paid” để hoàn tất việc phân tích. Một kết quả đúng có thể là “FI đã post, employee item còn open do payment block, AP đang xử lý”.

### 1.2. Phạm vi

Bài dùng Concur Expense tích hợp SAP ECC/SAP S/4HANA qua SAP Integration with Concur Solutions, thường gọi ICS, làm architecture minh họa chính.

Cần phân biệt:

- ICS/FIS financial-posting flow.
- Standard Accounting Extract/file integration.
- Expense Pay.
- Payroll reimbursement.
- Custom integration.

Các luồng có thể dùng labels và payment-feedback semantics khác nhau. Không áp một workflow, app hoặc transaction cho mọi implementation.

Bài không mở rộng sang supplier invoice của Concur Invoice hoặc Ariba procurement chỉ vì cùng chương.

### 1.3. Dữ liệu và giới hạn

Mọi employee, company code, report, amounts, dates và document IDs trong ca là giả định học tập. Các IDs dạng RPT-A, FI-A là nhãn, không phải actual SAP documents.

Không có report được gửi, trả về, approve, recall, post hoặc pay trên hệ thật. Mọi Observed là NOT RUN. Người học phải thay các labels bằng actual keys và lấy evidence khi chạy trong môi trường được phép.

## 2. Đọc status theo đúng lớp

### 2.1. Status map

| Lớp | Câu hỏi |
|---|---|
| Report content | Report nào, entries/payment types/receipts/allocations hiện tại? |
| Approval | Đang chờ ai, bị trả về hay đã qua bước nào? |
| Processor | Đã review và Approved for Payment chưa? |
| Queue/extract/import | Document đã được chuyển/nhận ở financial integration chưa? |
| Posting | FI đã tạo hay failed? |
| FI item | Liability/clearing item nào open, blocked, due hoặc cleared? |
| Payment execution | Proposal, payment posting, payment medium/bank result ra sao? |
| Feedback | Posting/payment confirmation đã phản ánh về Concur chưa? |

Không dùng approval status thay posting status. Không dùng integration acknowledgment thay payment confirmation.

### 2.2. Sent Back không tự đồng nghĩa có FI reversal

Trong workflow, Sent Back to Employee là report được trả về để sửa. Approval labels có thể được cấu hình khác nhau. Nguồn: [SAP Help – Processing a Report](https://help.sap.com/docs/CONCUR_EXPENSE/13094e09188143b09cef21883ba5873e/be515e56b9804ac990a5f91346229b4d.html).

Nếu report bị trả về trước financial eligibility/import, có thể chưa có FI document nào trong scope. Không lập reversal cho một FI posting chưa tồn tại.

Nếu report từng posted rồi mới reopen/correction theo supported feature, đó là nhánh khác cần revision/posting history. Không áp procedure “sửa draft rồi resubmit” cho mọi report có historical FI documents.

### 2.3. Manager approved khác final processing

Report có thể qua manager nhưng đang:

- Chờ approver thứ hai.
- Accounting/processor review.
- Receipt hold.
- Financial posting queue.
- Posting failed.
- Payment pending.

Mở Report Timeline và Audit Trail để đọc actual steps. SAP Learning nêu hai nơi này để xem status/approval flow và history trong report. Nguồn: [SAP Learning – Monitoring the Approval Process](https://learning.sap.com/courses/working-with-the-approve-then-book-process-in-concur-request-travel-and-expense/submitting-the-expense-report_e8bd16c5-a2b6-43a7-858a-5b915c64d67f).

Email/notification là cách báo tin, không thay current state nếu report đã có thay đổi sau email.

### 2.4. Paid, Sent for Payment, Posted cần đọc theo cơ chế

Một standard workflow/extract có thể hiển thị Paid khi amount được extracted để đưa sang financial system. ICS implementation có thể cấu hình Posted hoặc Sent for Payment cho financial-posting result.

SAP tài liệu payment statuses nêu ví dụ amount đã extracted có thể mang Paid, và Payment Confirmed phụ thuộc confirmation mechanism. Nguồn: [SAP Help – Understanding Payment Statuses](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/understanding-payment-statuses).

Vì vậy không trả lời “employee đã nhận tiền” chỉ từ chữ Paid mà chưa biết integration/payment setup và payee details.

### 2.5. Acknowledgment và posting confirmation khác nhau

Trong ICS financial flow:

~~~text
Approved/eligible document
    ↓
Queue
    ↓ import request
SAP nhận dữ liệu
    ↓ acknowledgment
SAP post business document
    ↓
Posting success hoặc failure confirmation
~~~

Acknowledgment cho biết đã nhận ở mốc đó, không chứng minh FI đã post.

SAP Learning cũng cảnh báo process-completed message không tự có nghĩa expenses posted; cần Document Protocol/result. Nguồn: [SAP Learning – Setting Up Financial Posting](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/setting-up-financial-posting_e361781a-0b30-4a01-9c87-55ce60d05db3).

### 2.6. Payment confirmation phụ thuộc payees và implementation

Với ICS/FIS payment-confirmation flow được SAP mô tả, audit trail được cập nhật theo payees và report tới Payment Confirmed khi tất cả report payees thuộc scope đã confirmed paid. Nguồn: [SAP Help – Process Reports Page, ICS](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/process-reports-page?locale=en-US&state=PRODUCTION&version=2026_03).

Không mở rộng quy tắc này sang mọi payment engine/import. Expense Payment Manager có tài liệu payee/report status riêng và có thể cập nhật report-level status theo một payee trong scope được mô tả. Nguồn: [SAP Help – Report Payee Status](https://help.sap.com/docs/CONCUR_EXPENSE/bb83754b1c5541808d50c09901e11475/2ec7715d01514150b5b6766bfe367b40.html?locale=en-US&version=LATEST).

Khi site dùng nhiều cơ chế, ghi từng payee/source/status; không đọc một report-level label như bằng chứng mọi dòng đã được thanh toán.

## 3. Chuẩn bị hồ sơ trace

### 3.1. Khóa định danh

| Đối tượng | Key cần lưu |
|---|---|
| Concur entity/environment | Entity/site, production/test |
| Employee | Employee ID/user identity và mapping tới SAP |
| Expense report | Report ID, report number/key nếu có, name |
| Content iteration | Submission/reopen/revision context và timestamps |
| Expense entry/itemization | Entry IDs, parent-child relationship |
| Integration | System key, financial document ID/revision, message/batch IDs |
| SAP FI | Company code, accounting document, fiscal year |
| Open/cleared item | FI line/payee, clearing document/date |
| Payment | Run/batch/payment document/payment medium/reference |
| Feedback | Posting/payment confirmation result và timestamp |

Report name không đủ unique. Hai employees có thể đặt cùng tên “Công tác tháng12”.

### 3.2. Không coi các số giống nhau là cùng key

Report ID khác report number; FI document number khác financial integration document ID.

SAP có feature dùng report number làm reference trong posting journal, với setting/behavior theo release. Nguồn: [SAP Help – Support of Report Number](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e296651f454c4284ade361292c633d69/8adac747ee2647138e0717144f9e699c.html?q=AMRP&version=2022.000).

Do đó đọc actual reference mapping. Không hard-code rằng FI Reference luôn là full Concur Report ID.

Nếu mapping field có truncation/format/hierarchy, cần business/system keys bổ sung để tránh ghép nhầm.

### 3.3. Date map

Giữ riêng:

- Expense transaction date.
- Report creation date.
- Submit/resubmit dates.
- Send-back/approval/processor dates.
- Queue import/acknowledgment/posting dates.
- FI posting/document dates.
- Due date.
- Payment/clearing/value dates.
- Feedback timestamp.
- Key date của report phân tích.

Không dùng transaction date làm FI posting date mặc định. Posting-date determination có nhiều lựa chọn theo cấu hình ICS.

### 3.4. Population, currency và payee basis

Trước tính amount:

- Company code và ledger/view.
- Transaction/report/reimbursement currency.
- Gross amount.
- Personal amount.
- Business/approved amount.
- Out-of-pocket.
- Corporate card/company paid.
- Cash advance/offset nếu có.
- Tax/FX/deductions nếu có.
- Payee nào thuộc payment-confirmation scope.

Không cộng USD với VND rồi gọi total. Không dùng gross report làm employee reimbursement khi một phần đã company paid.

### 3.5. Bằng chứng tối thiểu trước action

Mở/read-only trước:

1. Current report.
2. Timeline/audit trail.
3. Send-back comments và exceptions.
4. Payment totals/payee details.
5. Financial-integration status.
6. SAP imported/posting document history.
7. FI open/cleared items nếu có.
8. Payment/feedback evidence.

Không recall/reprocess/delete/copy report để tìm hiểu trạng thái. Những actions đó có thể làm baseline thay đổi và che nguyên nhân.

## 4. Truy report bị trả về

### 4.1. Xác định ai trả về, khi nào và vì sao

Từ timeline/audit trail, ghi:

~~~text
Report:
Submission iteration:
Send-back step:
Actor/role:
Decision time:
Comment:
Exceptions/data liên quan:
Financial state tại thời điểm đó:
~~~

Không chỉ nhìn current status “Returned”. Cần phân biệt manager send-back, processor send-back và posting failure có recall/correction.

### 4.2. Tách các loại lỗi

| Reason | Evidence cần kiểm |
|---|---|
| Missing receipt | Đúng entry/parent, requirement, attachment/declaration |
| Amount/limit | Actual amount/date/aggregation/exception authority |
| Wrong expense type | Receipt/business nature, form/account mapping |
| Wrong payment type | Card feed/payment source, employee vs card payable |
| Missing business purpose | Entry/report fields và source evidence |
| Allocation sai | Cost object/percentage/company code/date validity |
| Duplicate | Card/manual entry, transaction IDs/reference |
| Master-data mismatch | Employee/vendor/cost-object mapping |
| Posting failure | Document protocol/error, có FI được tạo chưa |

Không dùng “receipt fixed” để kết luận payment-type/cost-object errors cũng hết.

### 4.3. Lập correction checklist

Với từng reason:

- Field/evidence trước sửa.
- Source sự thật để sửa.
- Correction cần thực hiện.
- Ai có quyền sửa.
- Rule/receipt/workflow cần chạy lại.
- Control totals bị thay đổi.
- Evidence sau sửa.

Không giảm amount xuống policy limit nếu actual expense thật cao hơn. Không đổi Taxi thành Other để né receipt requirement.

### 4.4. Sửa đúng report, giữ history

Nếu supported process là returned report correction, dùng original report. Không tạo bản copy mới chỉ vì report cũ có comment bất lợi hoặc history dài.

Copy có thể tạo một report ID khác và duplicate expenses nếu bản gốc vẫn có hiệu lực. Cần decision riêng nếu thực sự phải tạo report mới, kèm xử lý original và downstream state.

Khi resubmit, giữ comments/evidence đủ để reviewer thấy đã xử lý từng reason. Không xóa audit history.

### 4.5. Recompute totals sau correction

Amount có thể không đổi nhưng payee thay đổi.

Ví dụ entry200.000 bị đổi từ company card sang out-of-pocket đúng source:

- Gross total không đổi.
- Business total không đổi nếu vẫn business.
- Card payable giảm200.000.
- Employee payable tăng200.000.

Đây là thay đổi quan trọng với FI/payment. Không chỉ so gross total trước/sau rồi ghi “không có financial impact”.

### 4.6. Resubmit và actual route

Sau correction:

1. Kiểm required fields/receipts/itemizations/allocations.
2. Kiểm exceptions còn valid.
3. Submit theo actual lifecycle.
4. Mở timeline/flow mới.
5. Xác định active approver.
6. Ghi decision/processor result.
7. Kiểm eligibility cho financial integration.

Không giả định mọi site dùng lại hoặc bỏ mọi prior approvals theo cùng cách. Test actual workflow rules và content changes.

### 4.7. Returned trước export: kiểm bằng evidence

Để kết luận chưa có FI:

- Queue/import history không có financial transfer tương ứng trong scope.
- SAP monitor không có imported document sau tìm đúng keys/environment/time.
- FI search/source-reference không có actual posting.
- Không có older successful revision.

Không tìm thấy một màn hình do filter/quyền chưa đủ thì chỉ ghi chưa xác minh, không kết luận chắc không có posting.

Nếu chưa có export/FI đúng theo dữ kiện, việc sửa returned report không cần tạo FI reversal. Nếu đã có posting, chuyển sang nhánh correction sau posting.

## 5. Truy report đã approved đến financial posting

### 5.1. Eligibility và queue

Cần xác định approved ở bước nào và financial integration có enabled cho report/group không.

Trong ICS, documents tới Approved for Payment được đưa vào processing queue; SAP yêu cầu/nhận dữ liệu theo schedule được cấu hình. Nguồn: [SAP Help – Financial Posting, ICS for SAP S/4HANA Cloud](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/financial-posting?locale=en-US&state=PRODUCTION&version=2026_07).

Một report manager-approved nhưng chưa processor-approved có thể chưa eligible. Một report eligible nhưng không ở đúng integration scope có thể dùng extract/payment path khác.

### 5.2. Không tìm thấy report trong SAP

Kiểm:

- Concur current approval/payment state.
- Financial integration enabled/scope.
- Entity/system connection.
- Employee/report relevance filters.
- Report ID/document type.
- Import schedule và last run.
- Queue request/response.
- Errors/authorization.
- Existing imported history/obsolete filters.

Không import toàn bộ documents hoặc copy report để “kích” queue khi chưa biết nguyên nhân.

### 5.3. SAP monitors theo edition

S/4HANA Cloud có các apps cho Concur Communication Monitor, Posting Documents Monitor, Application Log và Integration Setup/display; company-code authorizations ảnh hưởng scope nhìn/xử lý. Nguồn: [SAP Help – Integration Between Travel and Expense Management and Finance](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/e91c8b8d35c74269b0118f4e9726ff9d.html%3Flocale%3Des-ES).

ECC/Private/on-premise có các tools/transactions theo add-on/release. Bài dùng chức năng monitor và document protocol làm trọng tâm, không bắt mọi user gõ cùng transaction code.

Một business report không xuất hiện có thể do company-code authorization/filter. Không cấp quyền rộng chỉ để bypass mà chưa xác định đúng scope.

### 5.4. Feedback-loop checkpoints

| Checkpoint | Evidence |
|---|---|
| Imported | Financial document/revision trong SAP monitor |
| Acknowledgment sent | Request/response/result đúng key |
| Posting attempted | Protocol/log và business validation |
| Posting successful | Actual FI document(s) |
| Posting failed | Exact error và xác minh không có partial/unrelated document |
| Confirmation sent | Posting feedback về Concur |
| Concur updated | Audit trail/status đúng report/iteration |
| Attachments | Imported/linked nếu configuration có dùng |

Không coi process job finished là tất cả individual documents posted. Mở document-specific protocol.

### 5.5. Posting failed khác send-back nghiệp vụ

FIS/ICS có thể trả failure message về report. Processor có thể recall để sửa theo supported lifecycle, rồi đưa lại vào queue sau correction.

SAP FIS Process Reports mô tả posting-failed exception/query và audit trail để xem failure, cùng correction/resubmission path. Nguồn: [SAP Help – Process Reports Page, FIS](https://help.sap.com/docs/SAP_CONCUR/be5c9913e66445efbef21f9653d308ca/750c7f431cf844fca425f0902bfc091c.html).

Không tự sửa ở Concur khi nguyên nhân là cost-object master data đúng nghiệp vụ nhưng chưa replicated/valid. Trước hết xác định source of truth và owner.

### 5.6. Các lỗi cần phân loại

- Employee/vendor mapping.
- Personnel validity tại posting date.
- Company code determination.
- Account code/expense type.
- Cost center/WBS/order status và validity.
- Tax/currency/balancing.
- Posting date/period.
- Intercompany clearing.
- Technical authentication/delivery.
- Test/prod user/system relevance.

SAP KBA có case personnel number hợp lệ ngoài posting date gây KI211, và case missing posting-date input gây CTE_FND_POSTING011. Đây là ví dụ cho việc phải đọc actual date/data context. Nguồn: [SAP KBA3367244 – Personnel number validity](https://userapps.support.sap.com/sap/support/knowledge/en/3367244), [SAP KBA3726859 – Missing posting date](https://userapps.support.sap.com/sap/support/knowledge/en/3726859).

Không áp resolution của một KBA cho mọi message tương tự khi chưa kiểm applicability.

### 5.7. Posting success nhưng feedback thiếu

Nếu FI document đã có mà Concur còn Financial Posting Failed hoặc chờ:

1. Xác minh FI source reference và latest integration revision.
2. Đọc posting result/protocol.
3. Kiểm confirmation sent flag/message.
4. Kiểm Concur audit trail/current status.
5. Tìm feedback error hoặc old revision correlation.
6. Chọn re-send/reprocess feedback theo tool được hỗ trợ.
7. Không post business document lần nữa mặc định.

Một lỗi thông báo sau commit không chứng minh FI posting chưa xảy ra. Luôn tìm actual target trước retry.


## 6. Đối chiếu financial document với report

### 6.1. Không giả định một report bằng một FI document

Một report có thể có nhiều expense entries, itemizations, allocations, payment types và company codes. Integration có thể summarize hoặc split theo cấu hình.

Cần nối:

~~~text
Report / content iteration
    ↓ financial document/revision
FI document(s)
    ↓ line mapping hoặc grouping đã giải thích
Expense / tax / personal / employee / card / clearing lines
~~~

SAP Learning mô tả mapping document có các lựa chọn financial documents, allocations, payment notifications và line condensation. Nguồn: [SAP Learning – Implementation Mapping Document](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/explaining-the-implementation-mapping-document_a243a0a9-aef6-4631-980d-fe0ab29c0d8b).

Không yêu cầu mỗi receipt phải có một FI line nếu hệ summarize đúng setup. Cũng không bỏ một FI document chỉ vì đã tìm thấy document đầu tiên của report.

### 6.2. Reconcile amounts theo lớp

| Basis | Điều cần tính |
|---|---|
| Parent transactions | Tổng gross thực tế, không double-count itemizations |
| Personal | Phần được phân loại personal theo policy |
| Business/approved | Phần chi business được duyệt |
| Employee | Amount phải reimburse sau các adjustments hợp lệ |
| Corporate card | Card amount/liability/clearing theo program |
| Company paid | Clearing/settlement đã trả bởi company |
| Cash advance | Issued, applied, returned và residual nếu có |
| Tax/FX/deductions | Tách riêng theo actual postings |
| FI total | Debit=credit và account/payee mapping đúng |

Đừng cố ép mọi total về cùng một số. Chúng đo các đối tượng khác nhau.

### 6.3. Itemization và allocations

Itemizations không cộng ngoài parent. Allocations phân bổ amount theo cost objects, không tạo thêm gross spend.

Ví dụ business hotel1.950.000 được allocate60/40:

~~~text
Project allocation=1.170.000
Cost-center allocation=780.000
Total=1.950.000
~~~

Cần kiểm rounding/remaining và effective cost object. Không đưa personal150.000 vào business allocation chỉ vì parent gross2.100.000.

### 6.4. FI line controls

Đọc:

- G/L account và description.
- Debit/credit direction.
- Amount/currency types.
- Employee/BP/vendor/card account.
- Company code/fiscal year/posting date.
- Cost center/WBS/order/asset theo nghiệp vụ.
- Tax code/base/amount nếu có.
- Payment terms/method/block/due date.
- Source/reference fields.
- Reversal/clearing status.

Một FI document cân không chứng minh supplier/employee đúng. Sai payee vẫn có thể debit=credit.

### 6.5. Key date và current view

FI item có thể open ngày10/12 và cleared ngày12/12. Current open list sau12/12 có thể không còn thấy item.

Khi trả lời “đã trả tại ngày nào”, dùng đúng key-date/clearing-date scope và history. Không lấy current snapshot thay số dư tại thời điểm employee hỏi.

Tương tự, report transaction tháng11 có thể FI-posted tháng12 theo cấu hình/ngày được phép. Ghi cả hai dates thay vì gán chúng bằng nhau.

### 6.6. Personal và corporate card

Nếu company settle gross card transaction gồm personal amount, personal cần receivable/settlement treatment theo program.

Không:

- Xóa personal card transaction khỏi report.
- Reimburse gross card amount cho employee.
- Tự net personal khỏi out-of-pocket nếu policy không có path đó.
- Post card liability lần nữa khi statement integration đã ghi nhận nó.

Đối chiếu financial architecture trước chọn bút toán. Các bảng trong bài chỉ là simplified control model.

## 7. Từ FI open item đến chi trả

### 7.1. Posted không tự paid

SAP KBA cho Public Edition mô tả reports imported/posted nhưng payment status Not Paid vì payments chưa được thực hiện; cần FI kiểm payment jobs/selection. Nguồn: [SAP KBA3686942 – Payment Status Not Paid](https://userapps.support.sap.com/sap/support/knowledge/en/3686942).

Nếu FI liability đã có, bước tiếp theo thường thuộc AP/payment process trong architecture của ca, không phải employee submit lại report.

### 7.2. Kiểm employee item

Từ report tới FI payable:

1. Xác định employee/vendor mapping đúng.
2. Mở line item trong đúng company code.
3. Kiểm amount/currency.
4. Kiểm open/cleared.
5. Kiểm due date/payment terms.
6. Kiểm payment block/method/master data.
7. Tìm payment proposal/run/history.
8. Tìm payment/clearing document nếu đã có.
9. Kiểm feedback payee/reference.

Không so employee bank payment với gross report nếu report gồm card/company-paid spend.

### 7.3. Proposal chưa phải actual payment

SAP Learning phân biệt payment proposal review với payment run, logs, payment media và cleared supplier items. Nguồn: [SAP Learning – Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8).

Một item nằm trong proposal chưa đủ để nói tiền đã tới employee. Cần payment execution/clearing và payment channel evidence theo scope.

Nếu item bị excluded, đọc reason trong log. Không tự remove payment block chỉ để nó được chọn; xác định business owner và căn cứ.

### 7.4. Payment posting, bank clearing và beneficiary result

Tách:

- Payment document đã post.
- Payable được cleared hoặc residual/partial treatment.
- Payment medium/batch được tạo.
- Bank transmission/release.
- Bank/provider acceptance/rejection.
- Bank statement/settlement hoặc evidence phù hợp.
- Concur feedback.

Một clearing document cho biết accounting treatment, không tự mô tả mọi bước ngân hàng. Nếu user nói chưa nhận tiền, AP cần trace payment/reference/value date theo phương thức thật.

Không lặp payment khi bank outcome chưa rõ.

### 7.5. Nhiều reports trong một payment

Một payment có thể gộp nhiều open items theo setup. Employee nhận một tổng không bằng một report đơn lẻ có thể là hợp lệ.

Cần payment-detail bridge:

| Report/FI item | Amount included | Currency | Payment/clearing reference |
|---|---:|---|---|
| ReportA | Theo actual | Theo actual | Theo actual |
| ReportB | Theo actual | Theo actual | Theo actual |
| Adjustments | Theo actual | Theo actual | Theo actual |

Không chia tổng payment theo tỷ lệ nếu không có item-level allocation evidence.

### 7.6. Một report nhiều payees

Employee và corporate-card program có thể là hai payees khác nhau. Company-paid clearing có thể có flow khác và không phải một payee mới cần report reimbursement.

Ghi expected payee set và amounts theo implementation, rồi so từng payee. Không suy “employee paid” nghĩa card settled, hoặc “card paid” nghĩa employee reimbursed.

Với ICS payment confirmation, cần feature enabled ở cả SAP và Concur và audit trail feedback theo payee. Không gọi thiếu feedback là employee chưa được trả khi FI/bank evidence đã xác nhận payment.

### 7.7. Expense Pay là nhánh riêng

Nếu site dùng Expense Pay, trace payment demands/batches/payee statuses và provider/trace references theo tool/quyền.

Expense Payment Manager có các payee states như Accepted, Paid, Aborted hoặc Failed Account theo process; Paid có thể còn khả năng bị ngân hàng reject sau đó trong scope tài liệu. Nguồn: [SAP Help – Report Payee Status](https://help.sap.com/docs/CONCUR_EXPENSE/bb83754b1c5541808d50c09901e11475/2ec7715d01514150b5b6766bfe367b40.html?locale=en-US&version=LATEST).

Không áp câu “SAP FI payment run sẽ xử lý” nếu reimbursement của employee thực sự do Expense Pay hoặc payroll.

### 7.8. Payment confirmation chưa tới

Nếu payee đã được xử lý trong SAP:

- Kiểm feature và workflow Payment Confirmation step.
- Kiểm payee/financial document references.
- Kiểm payment-confirmation schedule/messages.
- Kiểm payment/clearing dates/amounts/currency.
- Kiểm report có other payees chưa confirmed không.
- Kiểm Concur audit trail.
- Kiểm reversal/returned payment sau đó.

Không sửa report payment status thủ công để thay feedback chưa rõ nguyên nhân.

## 8. Ca chính: returned report được sửa, posted rồi chờ một payee

### 8.1. Baseline mới

Company code học tập L920, employee EMP-62, report RPT-A, currency VND.

Giả định:

- Professional Concur Expense dùng ICS financial posting.
- Một report, không intercompany split.
- Không tax, FX, cash advance, payroll hoặc Expense Pay.
- Card program là company liability; company settle gross card charge.
- Company-paid airfare đã được xử lý qua separate clearing process; report chỉ cần reconcile, không trả lại cho employee.
- Payment-confirmation scope của ca gồm employee payable và corporate-card payee được cấu hình theo integration.
- Không có receipt duplicate, no old posted revisions trước initial submission.
- Mọi IDs/dates/results là giả định học tập.
- Không có bank/payment actions thật.

### 8.2. Current source transactions

| Entry | Gross | Business | Personal | Đúng payment type |
|---|---:|---:|---:|---|
| Airfare | 2.400.000 | 2.400.000 | 0 | Company paid |
| Hotel parent | 2.100.000 | 1.950.000 | 150.000 | Corporate card |
| Meals | 900.000 | 900.000 | 0 | Out-of-pocket |
| Taxi T1 | 160.000 | 160.000 | 0 | Out-of-pocket |
| Taxi T2 | 200.000 | 200.000 | 0 | Out-of-pocket |
| Tổng | 5.760.000 | 5.610.000 | 150.000 | — |

Hotel itemizations:

~~~text
Business room/service components1.950.000
Personal component150.000
Parent total2.100.000
~~~

Không cộng parent2,1 triệu với child totals lần nữa.

### 8.3. Initial submission bị trả về

Ngày07/12/2026, employee submit RPT-A với ba vấn đề:

1. Taxi T2 thiếu receipt theo policy của ca.
2. Taxi T2 bị nhập payment type Corporate card, trong khi source evidence là out-of-pocket.
3. Allocation dùng cost center CC-OLD không đúng organizational assignment cho trip.

Ngày08/12, approver send back với comments chỉ rõ ba reason.

Dữ kiện baseline xác nhận:

- Chưa processor final approval.
- Chưa có financial queue/import trong scope.
- Chưa có FI document.
- Chưa có payment.

Các nhãn “submission1/submission2” trong bài là audit iterations để đối chiếu, không giả định bằng technical ICS revision numbering.

### 8.4. Totals trước correction

Sai payment type không đổi amount:

~~~text
Gross5.760.000
Business5.610.000
Personal150.000
~~~

Nhưng payment buckets sai:

~~~text
Employee out-of-pocket =Meals900.000+TaxiT1 160.000
                      =1.060.000

Card gross =Hotel2.100.000+TaxiT2 200.000
           =2.300.000

Company paid=2.400.000
Total=1.060.000+2.300.000+2.400.000=5.760.000
~~~

Mọi totals vẫn reconcile về gross nên một control chỉ kiểm gross sẽ không phát hiện wrong payee.

### 8.5. Correction checklist

| Reason | Source evidence giả định | Correction | Readback expected |
|---|---|---|---|
| Taxi receipt | Receipt thật của T2 | Attach đúng entry | Requirement đáp ứng |
| Payment type T2 | Employee trả bằng nguồn cá nhân | Corporate card→Out-of-pocket theo quyền | Employee/card buckets đúng |
| Cost center | Authorized trip coding | CC-OLD→CC-62 hợp lệ theo dates/company code | Entry/allocation đúng |

Không tạo report mới RPT-A-COPY. Không xóa RPT-A để bỏ send-back comments.

Ngày09/12, employee sửa trên returned RPT-A và resubmit theo workflow. Actual report history cần giữ các changes và new decision timeline.

### 8.6. Totals sau correction

~~~text
Employee base=Meals900.000+Taxi160.000+Taxi200.000
             =1.260.000

Card gross=2.100.000
Company paid=2.400.000
Gross=1.260.000+2.100.000+2.400.000=5.760.000
~~~

Business amount vẫn5.610.000 và personal150.000 vẫn cần reconciliation.

Delta do payment-type correction:

| Bucket | Trước | Sau | Change |
|---|---:|---:|---:|
| Employee payable base | 1.060.000 | 1.260.000 | +200.000 |
| Card gross | 2.300.000 | 2.100.000 | −200.000 |
| Company paid | 2.400.000 | 2.400.000 | 0 |
| Gross | 5.760.000 | 5.760.000 | 0 |

Không nói “correction không ảnh hưởng FI vì report total không đổi”.

### 8.7. Approval và processor evidence

Ngày10/12, manager và các approvers theo policy hoàn tất; processor review và mark Approved for Payment.

Expected evidence:

- RPT-A đúng employee/policy.
- Current entries và receipts đúng.
- Payment type T2 đã sửa.
- CC-62 trong allocations.
- Send-back reasons đã được xử lý.
- Actual runtime approvals/processor result.
- Integration eligibility sau processor step.

Bài không cung cấp actual task logs; đây là timeline input để thực hành reasoning, chưa chạy SAP.

### 8.8. Financial posting timeline

| Ngày | Mốc giả định |
|---|---|
| 10/12 | Approved for Payment, vào queue |
| 11/12 | SAP import financial document FD-A |
| 11/12 | Acknowledgment sent |
| 11/12 | FI-A posted thành công |
| 11/12 | Posting confirmation về Concur, current posting status phản ánh đúng |
| 12/12 | Employee payment được xử lý và confirmed theo dữ kiện |
| 14/12 | Card payee được xử lý và confirmed theo dữ kiện |

Không dùng acknowledgment11/12 để nói employee paid11/12.

### 8.9. Accounting control model

Giả định implementation tạo các counterparties dưới đây, không có prior liability duplicate:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| Business expenses, CC-62 theo allocation | 5.610.000 | — |
| Employee personal-card receivable/settlement | 150.000 | — |
| Employee payable EMP-62 | — | 1.260.000 |
| Corporate-card payable/clearing | — | 2.100.000 |
| Company-paid airfare clearing | — | 2.400.000 |
| Tổng | 5.760.000 | 5.760.000 |

Actual G/Ls và sequence phụ thuộc mapping. Nếu company-paid/card liability đã được tạo qua statement khác, report posting có thể dùng clearing thay vì ghi liability mới. Phải đọc architecture trước khi dùng bảng này.

Personal receivable150.000 không nằm trong business expenses5.610.000. Nó cũng không tự bị trừ khỏi employee reimbursement1.260.000 trong assumptions.

### 8.10. Reconcile FI-A

Checklist:

- FI-A thuộcL920/year2026.
- Reference/monitor relationship nối đúng FD-A/RPT-A.
- Employee line1.260.000 đúng EMP-62.
- Card counterpart2.100.000.
- Airfare clearing2.400.000.
- Personal150.000 đúng treatment.
- Business5.610.000 đúng expense/cost objects.
- Debits/credits balance.
- Posting date11/12 theo dữ kiện.
- No duplicate FI for initial returned submission.

Không có bút toán đảo cho submission1, vì dữ kiện xác nhận nó chưa được posted.

### 8.11. Ngày11/12: posted nhưng chưa trả

Tại cuối11/12:

| Item | State giả định |
|---|---|
| Employee payable1.260.000 | Open, chưa payment |
| Card payable2.100.000 | Open, chưa settlement trong ca |
| Company-paid airfare clearing | Được reconcile theo separate process, không employee due |
| Personal150.000 | Còn xử lý theo policy |
| Concur posting | Success |
| Report payment confirmation | Chưa tất cả payees confirmed |

Kết luận: financial posting đã thành công; employee chưa được trả theo dữ kiện. Next owner AP/payment, không yêu cầu employee submit report lần nữa.

### 8.12. Ngày12/12: employee payee đã confirmed

Giả định có actual payment/clearing evidence cho employee1.260.000 và feedback đã tới Concur.

Simplified payment accounting:

| Dòng | Nợ | Có |
|---|---:|---:|
| Employee payable | 1.260.000 | — |
| Bank/payment clearing | — | 1.260.000 |

Đây là accounting step; các bank/payment-channel checks phải theo data thật nếu bài thực hành chạy.

Card payee2.100.000 chưa confirmed. Với ICS setup của ca, chưa ghi toàn report Payment Confirmed trước khi đủ expected payees.

Câu trả lời giới hạn cho employee:

~~~text
Employee portion1.260.000 đã có payment/clearing và feedback theo evidence.
Card portion2.100.000 còn chờ, nên report-level completion chưa kết thúc theo ICS flow của ca.
~~~

Không nói employee “chưa được trả” chỉ vì toàn report còn chờ card.

### 8.13. Ngày14/12: card confirmed

Giả định card settlement/clearing2.100.000 và payment feedback hoàn tất. Expected payee set của ca đã đủ:

| Payee | Amount | Confirmation |
|---|---:|---|
| Employee EMP-62 | 1.260.000 | Đã có theo dữ kiện |
| Corporate-card payee | 2.100.000 | Đã có theo dữ kiện |

Expected report final Payment Confirmed theo ICS configuration.

Nhưng personal-card150.000 vẫn cần settlement/recovery nếu chưa xử lý. Report payment status không tự đóng mọi personal receivable.

Company-paid airfare clearing2.400.000 cũng cần reconciliation evidence theo process riêng; nó không được cộng thành khoản phải trả lại employee.

### 8.14. Control totals của chuỗi

~~~text
Employee + Card + Company-paid
=1.260.000+2.100.000+2.400.000
=5.760.000 gross

Business + Personal
=5.610.000+150.000
=5.760.000 gross
~~~

Nếu employee chỉ nhận1.260.000, không có thiếu4.500.000 reimbursement trong mô hình.4.500.000 là card/company-paid gross.

Không dùng bank payment1.260.000 để chứng minh personal150.000 đã được recovered hoặc airfare clearing đã cân.

### 8.15. Bản kết luận practice

~~~text
RPT-A bị trả về trước export; đã xử lý receipt, payment type và cost center trên cùng report.
Current employee base1.260.000, card2.100.000, company-paid2.400.000.
FD-A/FI-A cần được nối và đối chiếu đúng source/version khi chạy thật.
Employee và card payees được theo dõi riêng.
Report-level payment completion theo ICS không thay personal/clearing reconciliation.
Observed toàn ca: NOT RUN.
~~~

Đây là expected self-check. Không trình bày timeline giả định như giao dịch đã thực hiện trên site.

## 9. Ca posting failed sau khi đã approved

### 9.1. Baseline độc lập

Report RPT-B, employee EMP-71, company codeL930, toàn bộ là out-of-pocket business2.400.000 VND.

Giả định:

- Approved for Payment và integration enabled.
- SAP đã import FD-B.
- Acknowledgment đã gửi.
- Posting attempt failed do employee/vendor mapping không resolve.
- Document protocol và target search xác nhận chưa có FI document.
- Failure feedback đã về Concur.
- Không payment, không cash advance/card/tax/FX.

Đây là lỗi integration/master-data sau approval, khác missing receipt send-back.

### 9.2. Phân tích đúng scope

Evidence:

| Lớp | Result |
|---|---|
| Business approval | Đã hoàn tất theo input |
| Import/acknowledgment | Đạt |
| FI posting | Failed |
| FI document | Chưa có theo input |
| Payment | Chưa có liability để trả trong flow |
| Concur | Failure feedback cần được đọc |

Không trả lời “đã approved thì đợi ngân hàng” khi FI posting chưa thành công.

### 9.3. Correction plan

1. Xác định employee ID và intended vendor/BP mapping.
2. Kiểm company code và effective dates.
3. Master-data owner sửa/replicate mapping đúng sự thật.
4. Readback mapping ở cả nguồn/đích liên quan.
5. Kiểm processor recall/correction path của failed report.
6. Nếu phải sửa report/profile, dùng quyền/lifecycle phù hợp.
7. Mark eligible/Approved for Payment lại theo process.
8. Theo dõi financial document revision/attempt mới.
9. Kiểm một successful posting effect2.400.000, không duplicate.
10. Kiểm posting feedback và subsequent AP payment.

Không tạo arbitrary vendor chỉ để posting qua. Không thay employee ID của report thành người khác.

### 9.4. Profile dữ liệu và copied fields

FIS documentation nêu employee information được lấy từ user profile tại lúc report đưa vào queue, không dùng copied-down employee fields ở report header/entry theo flow được mô tả. Nguồn: [SAP Help – Process Reports Page, FIS](https://help.sap.com/docs/SAP_CONCUR/be5c9913e66445efbef21f9653d308ca/750c7f431cf844fca425f0902bfc091c.html).

Vì vậy sửa một display/custom field trong report chưa chắc sửa data integration dùng. Kiểm exact field mapping và queue payload.

Không gán mọi implementation có cùng field ownership; đây là điểm phải đối chiếu với selected integration.

### 9.5. Sau retry

Expected:

- FD-B new attempt/revision được liên kết.
- Old failure retained trong history.
- Actual FI-B2.400.000 được tạo đúng EMP-71/L930.
- Posting feedback success đúng current report.
- Employee payable open trước payment.
- Payment/confirmation chỉ theo sau khi FI/AP xử lý.

Không ghi Paid ngay sau FI-B success. Không xóa old error log để làm report chỉ còn success.

### 9.6. Nếu target đã có FI nhưng feedback failure

Đây là baseline khác: không dùng “chưa có FI” của9.1.

Hành động đầu tiên là tìm/match existing FI và xác định feedback issue. Không repeat full post hoặc tạo manual FI2,4 triệu ngoài source flow khi existing posting chưa được xử lý.

Một retry-safe plan phải nêu expected target count/economic effect và actual duplicate-control behavior.

## 10. Khi sai sót được phát hiện sau khi FI đã post

### 10.1. Đổi baseline trước khi chọn thao tác

Nếu đã tìm thấy FI document thành công, không tiếp tục dùng quy trình của một report bị trả về trước posting. Hồ sơ hiện tại có ít nhất hai hệ thống đã ghi nhận dữ liệu; có thể đã có payment hoặc clearing.

Trước action, lập một bản chụp trạng thái:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Original posting | Document nào, company code nào, fiscal year nào? |
| Source version | Nội dung report ở lần posting đó là gì? |
| Current report | Có reopen, correction hoặc revision nào sau đó? |
| Payment | Payee nào đã paid/cleared; số tiền bao nhiêu? |
| Correction requirement | Sai cost object, amount, payment type hay chỉ receipt? |
| Supported path | Tenant cho phép sửa theo cơ chế nào? |
| Reconciliation boundary | Phải đối chiếu original và corrections đến ngày nào? |

Một ảnh report hiện tại không đủ chứng minh FI ban đầu dùng cùng allocations. Cần timeline và version liên quan.

### 10.2. Reopen và delta posting là tính năng có điều kiện

SAP Help mô tả một số report Paid có thể được mở lại khi doanh nghiệp dùng ICS và đã bật delta posting. Nút Reopen Report chỉ xuất hiện với report đủ điều kiện; khi mở lại, hệ thống ghi audit trail và đặt lại workflow. Các trường được sửa phụ thuộc cấu hình. Nguồn: [SAP Help – Reopen an Expense Report](https://help.sap.com/docs/CONCUR_EXPENSE/cd24ad794821491e8f65f76f61dffcc6/d277d1a1afc24780bc37576685ce6b1d.html?locale=en-US&q=Create+Query&version=LATEST).

Cấu hình group còn quy định cấp độ thay đổi được phép trong delta posting. Vì vậy không hướng dẫn mọi người dùng sửa amount hoặc payment type chỉ vì họ thấy nút Reopen Report. Nguồn: [SAP Help – Adding Groups, Delta Posting](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/adding-groups).

Điều kiện phải được kiểm trên tài liệu đúng integration/version và report thực tế. Hướng dẫn ICS nêu các giới hạn như thời gian từ lần post thành công, trạng thái workflow, Expense Pay, cash advance và thời điểm tạo report so với lúc bật tính năng. Đây không phải thao tác sửa chung cho mọi accounting extract. Nguồn: [SAP Help – Financial Posting, Delta Posting After Initial Post](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/financial-posting?locale=en-US&state=PRODUCTION&version=2026_07).

Không tạo một thay đổi giả để ép phát sinh correction. Nếu chỉ thiếu ảnh hoặc cần bổ sung hồ sơ, xác định quy trình bổ sung chứng từ và ảnh hưởng integration thực tế.

### 10.3. Điều cần đối chiếu sau correction

Mục tiêu kiểm soát là tác động kinh tế cuối cùng đúng, không phải ép số lượng FI documents bằng một.

Ví dụ giả định độc lập:

- Report RPT-C đã post business expense 1.800.000 VND.
- Toàn bộ là employee out-of-pocket.
- Allocation ban đầu: cost center CC-A.
- Allocation đúng: cost center CC-B.
- Amount, employee payee và currency không đổi.
- Tenant được giả định hỗ trợ correction cho trường allocation của report này.
- Chưa có payment tại thời điểm bắt đầu correction.

Expected economic effect:

| Chỉ tiêu | Trước correction | Sau toàn bộ correction |
|---|---:|---:|
| Business expense tổng | 1.800.000 | 1.800.000 |
| Expense tại CC-A | 1.800.000 | 0 |
| Expense tại CC-B | 0 | 1.800.000 |
| Employee payable tổng | 1.800.000 | 1.800.000 |

Bảng này mô tả mục tiêu đối chiếu, không quy định hệ thống phải sinh đúng hai dòng journal hoặc một document riêng cho mỗi dòng.

Khi thực hành, người học cần:

1. Giữ key của original FI.
2. Ghi evidence reopen/correction, field thay đổi và approval mới.
3. Thu thập toàn bộ financial documents của original và correction.
4. Phân biệt reversal, replacement, correcting entries và những dòng không liên quan.
5. Đối chiếu tổng có dấu theo account và cost center.
6. Kiểm payable sau correction không bị nhân đôi.
7. Kiểm payment feedback có đang liên quan đúng revision và payee.

Nếu phát hiện hai employee liabilities cùng 1.800.000 còn open, chưa được kết luận thành công chỉ vì CC-B đã có expense đúng. Phải giải thích khoản ở original và cơ chế correction.

### 10.4. Nếu report đã được thanh toán

Correction về expense không tự chứng minh tiền đã trả được thu hồi hoặc một khoản chi mới đã phát sinh.

Trong hồ sơ trace, tách:

- Accounting correction của expense/assignment.
- Liability hoặc receivable do correction.
- Payment và bank outcome trước correction.
- Khoản thực trả thêm hoặc cần thu hồi, nếu có.
- Source feedback về report và từng payee.

Ví dụ report đã trả employee 1.800.000 nhưng amount hợp lệ cuối cùng chỉ 1.650.000. Chênh lệch là 150.000 VND. Đây mới là phép tính cần giải thích; chưa đủ dữ kiện để tự kết luận hệ thống sẽ khấu trừ kỳ lương hay tự tạo khoản thu hồi.

Cần có chính sách, mapping, approval và actual documents của nhánh xử lý đó. Không sửa số tiền payment history thành 1.650.000 để khớp report mới.

### 10.5. Không dùng FI reversal tùy ý để làm sạch màn hình

Trước khi reverse hoặc post thủ công, phải biết cách source integration nhận biết correction và cách payment đã được xử lý. Một manual journal có thể điều chỉnh sổ cái nhưng chưa cập nhật report, payee feedback hoặc integration history.

Nếu đội FI được giao xử lý một correction ngoài standard integration, hồ sơ cần nêu rõ:

- Lý do dùng quy trình đó.
- Approval và owner.
- Original document và correction references.
- Cách ngăn source tạo thêm tác động trùng.
- Cách reconcile report với ledger sau xử lý.
- Các bước xử lý payment/clearing liên quan.

Không viết “reverse rồi submit report mới” như giải pháp mặc định. Phải chọn quy trình được triển khai cho đúng lỗi và trạng thái.

## 11. Bốn tình huống “approved nhưng chưa nhận tiền”

Các tình huống dưới đây độc lập với RPT-A, RPT-B và RPT-C. Mọi ID, số tiền và trạng thái là dữ liệu giả định để luyện phân tích; chưa được thực thi trên SAP.

### 11.1. FI đã post nhưng payment block còn hiệu lực

Dữ kiện:

- RPT-D, company L940, employee EMP-82.
- Employee payable: 980.000 VND.
- FI-D tồn tại và posting feedback thành công.
- Item còn open ở ngày kiểm tra.
- Payment proposal không chọn item; log cho biết payment block.
- Chưa có actual payment document.

Kết luận:

> Report đã hoàn thành financial posting. Khoản employee 980.000 VND còn open, chưa có bằng chứng đã trả. Điểm chặn hiện tại thuộc AP/payment block, không phải thiếu FI posting.

Next action là AP kiểm nguyên nhân và owner của block. Việc bỏ block chỉ thực hiện khi điều kiện nghiệp vụ được đáp ứng. Không đề nghị employee tạo report khác hoặc integration chạy lại posting.

SAP Learning phân biệt proposal với payment run và mô tả chức năng quản lý payment block. Nguồn: [SAP Learning – Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8).

Evidence để đóng vấn đề payment block không chỉ là ảnh field đã trống. Cần theo dõi lần payment tiếp theo và chứng từ thực tế nếu phạm vi công việc bao gồm chi trả.

### 11.2. Employee đã được trả, card payee đang chờ

Dữ kiện:

- RPT-E có employee portion 1.100.000 VND.
- Corporate-card portion 2.700.000 VND.
- Cả hai portion đã có posting evidence.
- Employee portion có payment/clearing và feedback thành công.
- Card portion chưa có payment confirmation.
- Bài tập giả định dùng ICS với workflow đợi tất cả expected payees.

Kết luận theo payee:

| Payee | Amount | Kết luận tại thời điểm kiểm |
|---|---:|---|
| Employee | 1.100.000 | Đã có payment/clearing và feedback theo dữ kiện |
| Corporate card | 2.700.000 | Chưa có bằng chứng payment confirmation |
| Toàn report | 3.800.000 | Chưa hoàn tất bước xác nhận tất cả payees của baseline này |

Không yêu cầu trả lại employee 1.100.000 chỉ để report chuyển trạng thái. Không nói “employee chưa được thanh toán” khi employee evidence đã rõ.

Đây là ứng dụng của nguyên tắc tách payees ở phần 2.6; không áp nguyên tắc ICS này cho một flow Payment Manager khác khi chưa kiểm cấu hình.

### 11.3. Payment đã xử lý nhưng feedback về Concur thiếu

Dữ kiện:

- RPT-F, employee portion 720.000 VND.
- FI-F và payment/clearing references đã được match.
- Ngân hàng/provider có outcome được chấp nhận theo quy trình của doanh nghiệp.
- Concur chưa có payment confirmation event tương ứng.
- Không có reversal hoặc rejection được ghi nhận trong population đã kiểm.

Kết luận:

> Bằng chứng hiện có cho thấy khoản 720.000 VND đã được xử lý ở nhánh payment. Thiếu sót đang nằm ở payment confirmation về source; cần integration owner kiểm feedback mapping, job và message history.

Không chạy một payment mới chỉ để cập nhật nhãn Concur.

Tại S/4HANA Cloud, SAP Learning mô tả Monitor Payments theo dõi các batch và item ở những giai đoạn như chờ duyệt, đã tạo payment medium, gửi tới ngân hàng hoặc completed. Việc đọc trạng thái phải đi cùng setup và dữ liệu bank feedback thực tế. Nguồn: [SAP Learning – Monitor Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/monitor-payments_af51801a-45e0-4a11-9362-245e00822b4d).

Khi tiếp nhận một case thật, ghi chính xác loại outcome đang có. Không đổi “file đã tạo” thành “beneficiary đã nhận” trong kết luận.

### 11.4. Một payment gồm hai reports

Dữ kiện độc lập:

| Report | Employee payable |
|---|---:|
| RPT-G1 | 1.200.000 |
| RPT-G2 | 800.000 |
| Tổng | 2.000.000 |

Actual payment PAY-G: 2.000.000 VND cho cùng employee/company/currency. Clearing detail chỉ rõ PAY-G được phân bổ hết cho hai items nêu trên; không có fee, discount, withholding, FX hoặc item khác trong bài tập.

Đối chiếu:

~~~text
PAY-G 2.000.000
= RPT-G1 allocation 1.200.000
+ RPT-G2 allocation   800.000
Remaining payment allocation = 0
Remaining report payable = 0 cho từng report theo dữ kiện
~~~

Trong trace của RPT-G1, payment evidence có tổng 2.000.000 nhưng amount attributed to this report là 1.200.000. Không yêu cầu payment document phải bằng đúng report total.

Nếu chỉ tìm thấy PAY-G 2.000.000 cùng tên employee nhưng chưa có clearing/allocation, kết luận vẫn là chưa match đủ. Sự bằng nhau của phép cộng chưa thay thế actual document linkage.

### 11.5. Item gốc đã cleared nhưng vẫn còn khoản phải trả

Một ca giả định khác:

- Original employee payable 1.500.000 VND.
- Actual disbursement 1.200.000 VND.
- Không có discount, tax, FX, charge hoặc write-off.
- Ledger evidence cho thấy original item được cleared bằng quy trình tạo residual item.
- Residual item 300.000 VND còn open và có reference về original.

Kết luận đúng là còn nghĩa vụ 300.000 VND; không phải đã trả đủ 1.500.000 chỉ vì original có clearing document.

SAP Learning phân biệt partial payment, nơi các items vẫn open, với residual item, nơi original được cleared và một khoản chênh lệch còn open được tạo mới. Nguồn: [SAP Learning – Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

Không suy cơ chế partial/residual chỉ từ phép trừ. Trong case thật phải đọc actual items và references; cách integration chuyển chúng thành confirmation cũng cần kiểm riêng.

### 11.6. Trạng thái source đi trước bằng chứng ngân hàng

Nếu source hiển thị Paid hoặc Payment Confirmed, vẫn phải ghi cơ chế tạo trạng thái đó khi yêu cầu công việc là xác nhận beneficiary đã nhận tiền.

Câu trả lời có thể phân thành:

- Source workflow: đã đạt trạng thái X lúc T1.
- FI/AP: có document Y, clearing Z lúc T2.
- Bank/provider: hiện có acknowledgment hoặc outcome loại Q lúc T3.
- Remaining uncertainty: chưa có/đã có evidence của giai đoạn cần kiểm.

Cách diễn đạt này cho phép trả lời đúng ngay cả khi một số hệ thống cập nhật lệch thời gian. Không dùng một report label để che một bank rejection đã có bằng chứng.

## 12. Trình tự thực hành trong môi trường được giao

### 12.1. Chọn một câu hỏi có giới hạn

Không bắt đầu bằng “kiểm hết Concur”. Chọn một report và câu hỏi cụ thể, chẳng hạn:

> Tại 16:00 ngày kiểm tra, report RPT-TEST đã được trả lại employee hay chưa, và nếu chưa thì đang dừng ở bước nào?

Điền environment, company code, employee, report identity, currency và mốc thời gian trước khi tìm kiếm.

Nếu mục tiêu chỉ là truy đến FI, payment có thể ghi ngoài phạm vi nhưng phải tránh kết luận đã paid. Nếu mục tiêu bao gồm employee đã nhận tiền, FI posting success chưa đủ để đóng case.

### 12.2. Bước 1 — Chụp source history

Thu thập bằng quyền truy cập được cấp:

- Report identity và current status.
- Report total, employee amount, card/company-paid amounts.
- Entries, itemization và allocations cần kiểm.
- Workflow/audit trail.
- Comments của lần send back.
- Approval/processor events.
- Integration-related events nếu được hiển thị.
- Thời điểm quan sát và người thu thập evidence.

Giữ nguyên nội dung message cần phân tích. Trong tài liệu chia sẻ rộng, che dữ liệu cá nhân không cần thiết nhưng vẫn giữ khóa trace theo quy định của môi trường.

Output bước này là một timeline có evidence reference, không phải suy đoán từ current label.

### 12.3. Bước 2 — Xác định selected integration và route

Ghi rõ ít nhất:

~~~text
Concur edition/group/workflow:
Financial data route:
  ICS / FIS custom or partner integration / accounting extract / khác
Target SAP system/client:
Company code scope:
Payment route:
  SAP AP / Expense Pay / payroll / khác
Posting status mapping:
Payment confirmation enabled:
Expected payees:
Evidence used to determine these settings:
~~~

Không tự điền ICS vì target là SAP. Một doanh nghiệp có thể có nhiều route; report đang kiểm phải thuộc route cụ thể.

Nếu chưa đủ quyền xem cấu hình, ghi UNKNOWN và owner cần xác nhận. Vẫn có thể tiếp tục đọc report và FI evidence; chưa được dùng một semantics chưa xác nhận để kết luận cuối.

### 12.4. Bước 3 — Lập reconciliation trước thao tác sửa

Tính độc lập bằng dữ liệu source:

1. Gross amount theo đúng population.
2. Business và personal theo cách phân loại của baseline.
3. Employee portion.
4. Card portion.
5. Company-paid/clearing portions.
6. Cash advance/offset nếu case thực sự có.
7. Tax, FX và rounding nếu có.
8. Allocation totals.

Trong RPT-A, phép kiểm quan trọng là gross không đổi nhưng employee/card amounts thay đổi 200.000 VND khi sửa Taxi T2. Vì vậy phải có cả amount reconciliation và payment-type reconciliation.

Nếu source có nhiều currency, không cộng VND với USD. Tạo bảng theo currency và nêu conversion basis trước khi so với local-currency ledger.

### 12.5. Bước 4 — Nối integration attempts

Tạo một dòng cho mỗi attempt hoặc revision có ý nghĩa, ví dụ:

| Source report | Revision/attempt | Import evidence | Ack | Posting result | FI target | Feedback |
|---|---|---|---|---|---|---|
| Report đang kiểm | Lần đầu | Evidence ID | Có/không/chưa rõ | Success/failure/unknown | Key đầy đủ hoặc chưa có | Message/time |
| Report đang kiểm | Retry/correction | Evidence ID | Có/không/chưa rõ | Success/failure/unknown | Key đầy đủ hoặc chưa có | Message/time |

Không lấy acknowledgment của lần đầu ghép với FI document của correction mà không ghi quan hệ.

Cần phân biệt ba tình trạng:

- Chưa có evidence import vào target.
- Có import/ack nhưng chưa xác định posting result.
- Có posting success/failure rõ ràng.

Chỉ trạng thái thứ ba mới cho phép kết luận chắc về kết quả posting của attempt đó.

### 12.6. Bước 5 — Xác minh FI target

Mở target bằng company code, document number và fiscal year hoặc key được hệ thống cung cấp. Kiểm tiếp report reference và nội dung; không dừng ở việc số chứng từ tồn tại.

Đối chiếu:

- Employee/BP/vendor và company code.
- Posting date, document date và currency.
- Relevant expense/accounts.
- Cost objects/allocations.
- Employee/card/company-paid liability hoặc clearing.
- Debit/credit signs.
- Document status, reversal/correction relations.
- Tổng có dấu sau toàn bộ relevant revisions.

Nếu không thấy chứng từ, ghi phạm vi đã tìm: system, client, authorization, date range, keys và filters. “Không thấy trong màn hình của tôi” khác với “đã xác nhận không có target posting”.

Một hồ sơ chưa đủ quyền xem company code phải chuyển tới người có quyền, không sửa source chỉ vì search chưa có kết quả.

### 12.7. Bước 6 — Theo dõi từng nghĩa vụ chi trả

Từ FI lines, lập payee sheet:

| Payee hoặc clearing scope | Expected amount | FI item(s) | Current open | Cleared amount | Payment reference | Bank/provider evidence | Source feedback |
|---|---:|---|---:|---:|---|---|---|
| Employee | Theo report và offsets thực tế | Full key | Amount | Amount | Key hoặc chưa có | Loại evidence | Event/time |
| Card | Theo setup | Full key | Amount | Amount | Key hoặc chưa có | Loại evidence | Event/time |
| Other clearing | Theo setup | Full key | Amount | Amount | Reference | Evidence liên quan | Có áp dụng hay không |

Một cột “Paid: Yes/No” duy nhất thường không đủ khi report có nhiều payees hoặc nhiều payment attempts.

Nếu payment bị rejected sau khi từng có accepted status, giữ cả hai events và ghi current outcome. Không xóa event cũ để timeline trông đơn giản.

### 12.8. Bước 7 — Chọn action ở đúng lớp

| Evidence hiện tại | Action phù hợp để đề xuất cho owner |
|---|---|
| Returned trước posting do thiếu receipt | Employee sửa receipt và resubmit theo workflow |
| Returned do sai payment type/assignment | Sửa đúng dữ liệu, tính lại payee/allocations và resubmit |
| Approved nhưng chưa có queue eligibility | Processor/configuration owner kiểm route và eligibility |
| Imported nhưng posting failed | FI/master-data/integration owner xử lý exact error rồi dùng supported retry |
| FI đã có, posting feedback thiếu | Integration owner xử lý feedback; kiểm existing target trước retry |
| FI open do block/not due | AP kiểm payment conditions/log |
| Payment đã có, bank/provider xử lý chưa xong | Payment operations/treasury theo dõi outcome |
| Employee paid, card còn chờ | Card/AP owner xử lý phần card; giữ employee evidence |
| Payment xong, source confirmation thiếu | Integration owner kiểm payment feedback |
| Sai dữ liệu sau successful posting | Kiểm supported correction và toàn bộ original/correction/payment chain |

Bảng này phân công điểm kiểm tiếp theo. Nó không tự cấp quyền cho người học thực hiện posting, release payment hoặc bỏ approval.

### 12.9. Bước 8 — Viết kết luận tại một mốc thời gian

Một kết luận hữu ích có cấu trúc:

~~~text
Report identity:
As-of time:
Source workflow:
Financial posting:
Amount reconciliation:
Employee payment:
Other payees:
Feedback to Concur:
Remaining issue:
Owner and next action:
Evidence references:
Limitations:
~~~

Ví dụ với RPT-D:

> Tại mốc kiểm tra, FI-D đã ghi employee payable 980.000 VND và posting feedback thành công. Item vẫn open, proposal log ghi payment block; chưa có actual payment document trong phạm vi đã kiểm. AP cần xác minh lý do block và xử lý theo quy trình. Không cần repost report.

Không viết “đã kiểm, OK” khi còn thiếu một payee hoặc chưa biết bank outcome mà câu hỏi yêu cầu xác nhận chi trả.

## 13. Retry có kiểm soát và tiêu chí đóng case

### 13.1. Kiểm target trước retry

Trước một action có thể tạo thêm FI document hoặc payment:

1. Định danh đúng source report và attempt.
2. Đọc exact error, không chỉ severity icon.
3. Kiểm target posting/payment đã tồn tại hay chưa.
4. Kiểm có correction hoặc parallel job đang xử lý.
5. Chỉ ra dữ liệu hoặc điều kiện đã sửa.
6. Xác định supported action và owner.
7. Nêu expected economic effect sau action.
8. Giữ references của lần trước để so sánh.

Nếu job timeout nhưng target có FI thành công, timeout không phải bằng chứng được phép post lại. Nếu không thể xác minh target do quyền hạn, cần owner có quyền xác minh trước action tạo mới.

### 13.2. Không sửa nhầm environment hoặc bỏ qua kiểm tra test

Ghi system/client và loại user ngay trong preflight của bài thực hành. Không đổi dữ liệu người thật thành một test case chỉ để làm cho integration nhận report.

SAP có KBA cho kiểm tra khi dữ liệu từ productive Concur được post vào SAP test system, với yêu cầu Concur test user trong phạm vi lỗi được mô tả. Khi gặp lỗi này, dùng đúng test data/user và cấu hình môi trường theo quy trình; không hướng dẫn vô hiệu hóa kiểm tra để tiếp tục. Nguồn: [SAP KBA 3786238 – Concur test-user/system check](https://userapps.support.sap.com/sap/support/knowledge/en/3786238).

Nếu môi trường được giao không phù hợp, trạng thái thực hành là BLOCKED với evidence và owner, không phải PASS vì đã tìm cách vượt kiểm tra.

### 13.3. Retry ledger

Mẫu theo dõi:

| Attempt | Trigger | Before-state evidence | Change made | Authorized owner | Expected effect | Actual result | Next step |
|---|---|---|---|---|---|---|---|
| 1 | Initial import | Report/queue snapshot | Không áp dụng | Owner | Tạo đúng nghĩa vụ | Error hoặc success | Theo evidence |
| 2 | Correct exact error | Old log + target search | Mapping/data/config hợp lệ | Owner | Một economic effect đúng | New protocol + FI | Kiểm feedback |
| 3 nếu cần | Lỗi còn tồn tại | Evidence mới | Chỉ thay đổi có căn cứ | Owner | Effect được nêu rõ | Actual | Không retry mù |

Attempt mới không được làm mất old error. Có thể sửa được lỗi nghiệp vụ mà vẫn còn lỗi feedback; cần ghi hai lớp đó riêng.

### 13.4. Đóng case theo phạm vi đã cam kết

Có thể đóng một case truy nguồn lỗi khi đã xác định được vị trí chặn và bàn giao owner, dù payment chưa hoàn tất. Khi đó ghi rõ kết quả là diagnosis/handoff, không phải payment completed.

| Scope của case | Điều kiện kết luận đạt |
|---|---|
| Returned report correction | Từng comment được xử lý, source readback đúng, resubmission/route có evidence |
| Approved-to-FI trace | Report/revision nối được đến actual FI, amount/assignment đúng hoặc variance giải thích |
| Employee reimbursement trace | Employee payable nối được đến payment/clearing và outcome theo yêu cầu kiểm |
| All expected payees | Từng payee được reconcile, không bỏ card/other scope cần theo dõi |
| Source status issue | Đã xác định mapping/feedback, current state có evidence |
| End-to-end correction | Original + corrections + payment effect reconcile, không trùng nghĩa vụ |

Đừng dùng cùng một chữ PASS cho “đã lập kế hoạch retry” và “đã post thành công sau retry”. Plan có thể đạt về mặt chuẩn bị, còn execution vẫn NOT RUN.

### 13.5. Ma trận kiểm chứng của bài học này

Các dòng dưới đây là expected checks để người học thực hiện; tài liệu không ghi nhận đã chạy SAP.

| Check | Expected evidence | Trạng thái hiện tại trong bài |
|---|---|---|
| RPT-A returned history | Actor/comment/time trước final processing | NOT RUN; dữ kiện giả định |
| RPT-A correction | Receipt, payment type T2, CC-62 | NOT RUN |
| RPT-A totals | Gross 5.760.000; employee 1.260.000; card 2.100.000 | NOT RUN |
| RPT-A financial posting | FD-A, protocol, FI-A, posting feedback | NOT RUN |
| RPT-A employee scope | 1.260.000 payment/clearing + feedback | NOT RUN |
| RPT-A card scope | 2.100.000 settlement + feedback | NOT RUN |
| RPT-B failure | Mapping error, target search không có posting | NOT RUN |
| RPT-B retry | Mapping hợp lệ, FI-B và feedback | NOT RUN |
| RPT-C correction | Net CC-A = 0; CC-B = 1.800.000; payable không tăng | NOT RUN |
| Payment scenarios | Actual allocations, remaining items và outcomes | NOT RUN |

Chỉ chuyển một dòng thành PASS khi evidence thực tế đã có. Nếu learner không có tenant, kết quả nộp là phân tích dữ liệu giả định và kế hoạch kiểm chứng, không phải screenshot hoặc document key bịa.

## 14. Bài tập độc lập

Làm phần đề trước khi đọc phần tự đối chiếu. Các bài dưới đây không cộng dồn với ca chính hoặc với nhau.

### 14.1. Bài 1 — Gross không đổi, payee thay đổi

Report RPT-P1 có currency VND, không tax, FX, cash advance, payroll hoặc Expense Pay:

| Payment type sau kiểm tra | Gross | Business | Personal |
|---|---:|---:|---:|
| Company paid | 1.500.000 | 1.500.000 | 0 |
| Corporate card | 2.000.000 | 1.800.000 | 200.000 |
| Out-of-pocket | 1.300.000 | 1.300.000 | 0 |

Giả định:

- Company settles gross corporate-card amount.
- Personal card amount được theo dõi riêng; chưa có offset vào employee reimbursement.
- Một taxi 150.000 VND thực tế do employee trả đã bị gán nhầm Corporate card trong initial submission.
- Bảng trên là dữ liệu đúng sau correction.
- Report bị trả về trước queue/import/posting.
- Không có successful revision cũ.

Yêu cầu:

1. Tính gross, business và personal totals.
2. Tính employee/card/company-paid portions trước correction.
3. Tính các portions sau correction.
4. Nêu những totals thay đổi và không thay đổi.
5. Viết control model debit/credit đơn giản sau correction.
6. Nêu evidence cần có trước khi kết luận không có duplicate FI.

### 14.2. Bài 2 — Imported không đồng nghĩa posted

Dữ kiện:

- RPT-P2 đã Approved for Payment.
- Có import record và acknowledgment.
- Protocol ghi posting failure vì cost center hết hiệu lực tại posting date.
- Search đúng target/system/company/date và references xác nhận chưa có FI document cho attempt này.
- Không có payment.
- Cost object owner xác nhận cost center đúng hiện hành, có hiệu lực tại ngày cần dùng; không yêu cầu lùi posting date.

Yêu cầu:

1. Viết kết luận về workflow, posting và payment.
2. Đề xuất correction plan theo owner.
3. Nêu bằng chứng sau retry để đóng scope approved-to-FI.
4. Giải thích tại sao không sửa posting date tùy ý để né lỗi.
5. Nếu sau đó phát hiện FI document của một attempt khác, cần thay đổi quyết định retry thế nào?

### 14.3. Bài 3 — Payment document lớn hơn report

Dữ kiện:

- RPT-P3A có employee payable 640.000 VND.
- RPT-P3B có employee payable 960.000 VND.
- Cùng employee, company và currency.
- PAY-P3 là payment 1.600.000 VND.
- Clearing details phân bổ 640.000 cho P3A và 960.000 cho P3B.
- Không có payment difference hoặc item khác.
- Bank outcome chưa được cung cấp.
- Concur payment confirmation của P3A chưa có.

Yêu cầu:

1. Xác định phần PAY-P3 thuộc P3A.
2. Xác định còn open employee amount theo dữ kiện clearing.
3. Có thể kết luận beneficiary đã nhận tiền không?
4. Có thể chạy payment mới để source hiện confirmed không?
5. Viết next action cho phần thiếu evidence.

### 14.4. Bài 4 — Report status và payees

Dữ kiện:

- RPT-P4 thuộc ICS; Payment Confirmation được bật và đợi tất cả expected payees.
- Employee 900.000 VND có payment/clearing và confirmation event.
- Corporate-card 1.600.000 VND có posting nhưng chưa có payment confirmation.
- Không có company-paid phần khác.
- Một người ghi trong ticket: “Report chưa Payment Confirmed, vậy cần trả employee 900.000”.

Yêu cầu:

1. Chỉ ra điểm sai trong đề xuất.
2. Lập bảng status theo employee/card/report.
3. Nêu owner cần xử lý phần còn thiếu.
4. Nếu đây là Payment Manager flow khác, thông tin nào cần xác minh lại trước khi áp kết luận về report-level status?

### 14.5. Bài 5 — Original đã cleared nhưng còn residual

Dữ kiện độc lập:

- Original employee payable 2.200.000 VND.
- Payment thực tế 1.700.000 VND.
- Original được cleared, residual item 500.000 VND còn open.
- Residual reference trỏ về original.
- Không có FX, fee, discount hoặc write-off.
- Source hiển thị một nhãn Paid nhưng chưa biết route tạo nhãn.

Yêu cầu:

1. Tính nghĩa vụ còn lại.
2. Giải thích vì sao original cleared chưa đủ.
3. Nêu dữ liệu phải kiểm trước khi kết luận source sai.
4. Viết một kết luận giới hạn không che khoản còn open.

### 14.6. Bài 6 — Sửa allocation sau posting

Dữ kiện:

- RPT-P6, all out-of-pocket business 2.600.000 VND.
- Original FI phân bổ CC-X 2.600.000.
- Correct allocation: CC-X 1.040.000 và CC-Y 1.560.000.
- Amount/currency/payee không đổi.
- Chưa có payment.
- Admin xác nhận report đủ điều kiện cho supported allocation correction.
- Chưa chạy correction.

Yêu cầu:

1. Tính tỷ lệ allocation đích.
2. Tính net change cần có trên CC-X và CC-Y.
3. Nêu employee payable đích.
4. Lập evidence checklist sau correction.
5. Có được đánh dấu execution PASS ngay từ dữ kiện này không?

## 15. Tự đối chiếu

### 15.1. Đáp án bài 1

Sau correction:

~~~text
Gross = 1.500.000 + 2.000.000 + 1.300.000 = 4.800.000 VND
Business = 1.500.000 + 1.800.000 + 1.300.000 = 4.600.000 VND
Personal = 200.000 VND
Gross = Business + Personal
~~~

Taxi 150.000 ban đầu nằm nhầm ở card thay vì out-of-pocket. Vì vậy:

| Portion | Trước correction | Sau correction | Change |
|---|---:|---:|---:|
| Employee | 1.150.000 | 1.300.000 | +150.000 |
| Corporate card | 2.150.000 | 2.000.000 | -150.000 |
| Company paid | 1.500.000 | 1.500.000 | 0 |
| Gross | 4.800.000 | 4.800.000 | 0 |

Business và personal totals không đổi theo dữ kiện. Employee reimbursement không tự trừ personal card 200.000 vì baseline đã quy định theo dõi riêng và chưa có offset.

Control model minh họa, không phải account determination bắt buộc:

| Side | Nội dung | Amount |
|---|---|---:|
| Dr | Business expense | 4.600.000 |
| Dr | Personal card receivable/settlement | 200.000 |
| Cr | Employee payable | 1.300.000 |
| Cr | Corporate-card payable/clearing | 2.000.000 |
| Cr | Company-paid clearing | 1.500.000 |

Debit = credit = 4.800.000. Trong setup thật, phải tránh ghi thêm liability đã tồn tại từ card statement hoặc luồng khác.

Để kết luận không có duplicate FI, cần source revisions/history, integration attempts, actual target search và final successful posting effect; gross report đúng chưa đủ.

### 15.2. Đáp án bài 2

Report đã được Approved for Payment và imported, nhưng attempt được mô tả chưa post thành công. Không có payment. Acknowledgment xác nhận tiếp nhận, không thay posting success.

Correction plan:

1. FI/CO owner kiểm cost center và validity theo exact posting date.
2. Dùng cost center đúng được xác nhận, giữ mục đích nghiệp vụ.
3. Processor/integration owner chọn supported correction/reapproval/requeue path.
4. Theo dõi attempt mới.
5. Đối chiếu actual FI, assignments, amounts và posting feedback.
6. Kiểm không tạo thêm posting ngoài intended economic effect.

Không tự lùi ngày vì ngày ảnh hưởng kỳ kế toán và validity; sửa date phải có căn cứ nghiệp vụ, không nhằm làm mất error.

Nếu xuất hiện FI của attempt khác, dừng việc coi report “chưa có FI”. Match document đó với source/revision, kiểm original/correction/reversal rồi quyết định phần còn thiếu là posting hay feedback.

### 15.3. Đáp án bài 3

PAY-P3 thuộc P3A: 640.000 VND. Phần còn lại 960.000 thuộc P3B. Theo clearing data, employee item của P3A không còn open; tổng payment 1.600.000 không phải amount của riêng P3A.

Chưa thể kết luận beneficiary đã nhận tiền vì bank outcome chưa có. Không chạy payment mới để sửa status source.

Next action:

- Payment operations cung cấp outcome của PAY-P3.
- Integration owner kiểm payment confirmation của P3A và link tới đúng cleared item.
- Giữ payment/allocation references để không trả trùng.
- Kết luận hiện tại phải phân biệt accounting clearing với bank evidence còn thiếu.

### 15.4. Đáp án bài 4

Đề xuất trả lại employee là sai vì employee đã có payment/clearing và confirmation theo dữ kiện. Report chưa đạt final confirmation vì card payee còn thiếu confirmation trong baseline ICS này.

| Scope | Amount | Kết luận |
|---|---:|---|
| Employee | 900.000 | Đã có evidence payment/confirmation |
| Card | 1.600.000 | Posted; confirmation chưa có |
| Report | 2.500.000 | Chưa đủ tất cả expected payees |

Card/AP owner kiểm payment/settlement card; integration owner kiểm feedback nếu actual card payment đã có. Chưa biết actual card payment thì không mặc định feedback lỗi.

Nếu là flow Payment Manager khác, cần xác minh report-level confirmation rule, payee statuses, route và ý nghĩa của nhãn hiển thị. Không chuyển nguyên quy tắc “all payees” của ICS sang flow đó.

### 15.5. Đáp án bài 5

Nghĩa vụ còn lại:

~~~text
2.200.000 - 1.700.000 = 500.000 VND
~~~

Original cleared không nghĩa là toàn bộ nghĩa vụ đã thanh toán: residual item 500.000 vẫn open và nối về original.

Trước khi kết luận source sai, kiểm route, status mapping, payment feedback criteria, payee population và timestamp; đồng thời kiểm không có payment/reversal/correction mới ngoài phạm vi dữ kiện.

Kết luận phù hợp:

> Theo ledger evidence đã cung cấp, original được xử lý bằng residual item; 500.000 VND còn open. Nhãn Paid ở source chưa được xác minh semantics và không đủ để kết luận nghĩa vụ đã được thanh toán đầy đủ. AP kiểm khoản còn lại, integration owner xác minh status/feedback.

### 15.6. Đáp án bài 6

Allocation đích:

~~~text
CC-X = 1.040.000 / 2.600.000 = 40%
CC-Y = 1.560.000 / 2.600.000 = 60%
Net change CC-X = 1.040.000 - 2.600.000 = -1.560.000
Net change CC-Y = 1.560.000 - 0 = +1.560.000
Business expense tổng không đổi: 2.600.000
Employee payable đích: 2.600.000
~~~

Sau correction cần evidence của supported action, approval, relevant financial revisions, original/correcting FI documents, totals theo cost center và payable. Kiểm không có duplicate employee liability hoặc payment phát sinh do correction.

Execution vẫn NOT RUN. Admin xác nhận eligibility chỉ đủ cho bước chuẩn bị; chưa có actual correction/posting/readback để đánh dấu PASS.

## 16. Mẫu bài nộp thực hành

Người học có thể dùng cấu trúc sau mà không cần sao chép mọi ảnh màn hình:

~~~text
1. Phạm vi
- Report identity:
- Employee/company/currency:
- Environment và integration route:
- As-of time:
- Câu hỏi cần trả lời:

2. Source workflow
- Current status:
- Send-back event/comment:
- Corrections:
- Resubmission và approval evidence:

3. Financial posting
- Financial document/attempts:
- Import và acknowledgment:
- Posting protocol:
- Actual FI keys:
- Posting feedback:
- Original/correction relations:

4. Reconciliation
- Gross/business/personal:
- Employee/card/company-paid:
- Cash advance/offset/tax/FX nếu có:
- Allocations:
- Variances và giải thích:

5. Payment
- Relevant payable items:
- Open/cleared/remaining:
- Payment/clearing keys:
- Amount allocated to this report:
- Bank/provider outcome:
- Per-payee feedback:

6. Kết luận
- Điều đã chứng minh:
- Điều chưa đủ evidence:
- Owner:
- Next action:
- Tiêu chí đóng case:
- Execution: NOT RUN / RUN WITH EVIDENCE
~~~

Một bài nộp đạt yêu cầu phải cho người khác lần theo cùng chuỗi evidence và đi đến cùng kết luận. Điểm quyết định là nối đúng report, revision, FI effect, payee và payment outcome ở một mốc thời gian cụ thể.

Report bị trả về cần correction có history. Report approved cần actual posting evidence. FI đã post cần payee/payment evidence khi câu hỏi là chi trả. Khi mỗi lớp được chứng minh riêng, người xử lý mới chọn đúng owner và tránh việc repost hoặc trả trùng chỉ để đổi nhãn trạng thái.
