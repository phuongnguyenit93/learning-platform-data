# Tổng kết bài học về kế hoạch, đối tác, dữ liệu và phối hợp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích và thời điểm phù hợp để tổng kết bài học trong dự án triển khai ERP.
2. Phân biệt sự kiện, vấn đề, nguyên nhân, tác động, bài học và hành động cải tiến.
3. Thu thập bằng chứng từ kế hoạch, tiến độ, thay đổi phạm vi, kiểm thử, migration, cutover, hypercare và bàn giao.
4. Đánh giá chất lượng lập kế hoạch, ước lượng, dependency, nguồn lực, decision gate và quản lý rủi ro.
5. Đánh giá hiệu quả phối hợp với SI, vendor, nhà cung cấp tích hợp và các đối tác bên ngoài.
6. Phân tích chất lượng dữ liệu, mapping, cleansing, migration, reconciliation và quyền sở hữu dữ liệu.
7. Phân tích nguyên nhân của vấn đề phối hợp liên phòng ban, escalation, phê duyệt và truyền thông.
8. Tổ chức workshop lessons learned công bằng, dựa trên bằng chứng và không quy kết cá nhân.
9. Chuyển phát hiện thành bài học có thể tái sử dụng, hành động có owner, deadline và tiêu chí kiểm tra.
10. Ưu tiên hành động theo mức độ rủi ro, khả năng tái diễn, tác động và chi phí.
11. Lưu trữ, phân loại và phổ biến bài học để các dự án ERP tiếp theo có thể áp dụng.
12. Xác nhận điều kiện đóng dự án và bàn giao trách nhiệm theo dõi hành động còn mở.

Bài thuộc chương **Nghiệm thu và đóng dự án** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khi dự án kết thúc, nhóm cần nhìn lại những gì đã diễn ra để biết cách lập kế hoạch, làm việc với đối tác, quản trị dữ liệu và phối hợp có thể được cải thiện ra sao. Một buổi họp kể lại khó khăn chưa tạo thành bài học. Bài học chỉ có giá trị khi chỉ ra bằng chứng, điều kiện gây ra kết quả, tác động, nguyên tắc có thể áp dụng và hành động thay đổi cách làm trong tương lai.

## 1. Vì sao phải tổng kết bài học dự án ERP?

Dự án ERP thường kéo dài qua nhiều giai đoạn và liên quan nhiều nhóm: lãnh đạo, process owner, key user, IT, tài chính, kho, mua hàng, bán hàng, nhà cung cấp giải pháp, SI, đơn vị tích hợp và các đối tác bên ngoài. Mỗi nhóm có góc nhìn khác nhau về thành công, rủi ro và cách xử lý.

Nếu không tổng kết có hệ thống:
- Cùng một lỗi mapping có thể lặp lại ở dự án sau.
- Kế hoạch thường tiếp tục đánh giá thấp thời gian cleansing và reconciliation.
- Hợp đồng với SI có thể vẫn thiếu tiêu chí bàn giao hoặc trách nhiệm sau go-live.
- Phụ thuộc giữa các phòng ban tiếp tục bị phát hiện muộn.
- Quyết định cutover có thể vẫn thiếu dữ liệu để chọn GO/NO-GO.
- Kiến thức chỉ nằm trong đầu một vài thành viên và mất đi khi họ rời dự án.
- Tổ chức không phân biệt được lỗi cá biệt với điểm yếu của quy trình quản trị.

### 1.1. Mục tiêu của lessons learned

Tổng kết bài học cần trả lời:
1. Mục tiêu và kết quả thực tế khác nhau ở đâu?
2. Điều gì đã giúp dự án đạt kết quả tốt?
3. Điều gì gây chậm, tăng chi phí, tăng rủi ro hoặc làm giảm chất lượng?
4. Nguyên nhân nằm ở kế hoạch, quy trình, dữ liệu, giải pháp, đối tác hay phối hợp?
5. Bằng chứng nào hỗ trợ kết luận?
6. Điều gì có thể kiểm soát trong dự án tiếp theo?
7. Thay đổi cụ thể nào sẽ được thực hiện?
8. Ai chịu trách nhiệm và làm sao biết thay đổi đã có hiệu quả?

### 1.2. Lessons learned không phải danh sách phàn nàn

Một nhận xét như “SI phản hồi chậm” chưa đủ để thành bài học. Cần làm rõ:
- Ticket nào và trong giai đoạn nào?
- SLA/response expectation đã thỏa thuận ra sao?
- Tác động đến đường găng hoặc quyết định nào?
- Nguyên nhân là thiếu người, thiếu thông tin, phạm vi trách nhiệm chưa rõ hay quy trình escalation chưa hiệu quả?
- Điều gì cần thay đổi trong hợp đồng, governance hoặc cách chuẩn bị yêu cầu?

Tương tự, “dữ liệu kém” phải được phân tích thành nguồn dữ liệu, field lỗi, tỷ lệ lỗi, owner, quy tắc chất lượng, thời gian phát hiện và chi phí sửa.

### 1.3. Tổng kết cả điều làm tốt

Bài học tích cực cũng cần được ghi lại:
- Data owner được chỉ định sớm giúp mapping và cleansing nhanh hơn.
- Mock migration nhiều vòng giúp phát hiện lỗi trước cutover.
- Daily cross-functional checkpoint giúp xử lý dependency sớm.
- Có bank simulator giúp kiểm tra payment mà không tạo giao dịch thật.
- Process owner ký tiêu chí UAT rõ giúp tránh tranh luận cuối dự án.

Những thực hành hiệu quả cần được chuẩn hóa thành checklist, template, tiêu chuẩn hoặc cách tổ chức công việc để dự án khác có thể dùng lại.

## 2. Phân biệt các loại thông tin trong tổng kết

Một hồ sơ lessons learned tốt không trộn lẫn sự kiện với suy đoán hoặc hành động.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Observation / Fact | Điều gì đã xảy ra? | Mock migration lần 1 có 8% dòng bị reject |
| Impact | Kết quả bị ảnh hưởng ra sao? | Phải làm thêm một vòng cleansing và lùi mock 2 ba ngày |
| Cause | Vì sao xảy ra? | Rule chuẩn hóa mã đối tác chưa được phê duyệt trước khi extract |
| Contributing factor | Yếu tố nào làm vấn đề nghiêm trọng hơn? | Data owner tham gia muộn, mapping thay đổi sát lịch |
| Lesson | Lần sau cần hiểu hoặc làm khác điều gì? | Phải duyệt data rule và owner trước khi khóa extract |
| Action | Cần làm gì cụ thể? | Bổ sung sign-off data rule trước mỗi mock migration |
| Measure | Đo hiệu quả thế nào? | Không còn thay đổi mapping trọng yếu sau data freeze |

### 2.1. Observation phải kiểm chứng được

Observation nên có:
- Mốc thời gian.
- Giai đoạn và phạm vi.
- Mã issue, decision hoặc deliverable.
- Kết quả mong đợi.
- Kết quả thực tế.
- Nguồn dữ liệu.
- Người xác nhận.

Tránh câu như “mọi người không phối hợp tốt”. Thay bằng một sự kiện có thể kiểm tra, ví dụ “ba quyết định mapping bị treo hơn năm ngày làm việc vì không có người phê duyệt được chỉ định trong decision log”.

### 2.2. Cause khác symptom

Ví dụ:
- Symptom: UAT bị lùi một tuần.
- Cause gần: 12 scenario không thể chạy vì test data thiếu.
- Cause hệ thống: data owner và test data owner chưa được phân công.
- Contributing factor: kế hoạch UAT được chốt trước khi kiểm tra độ sẵn sàng dữ liệu.
- Lesson: data readiness phải là entry gate trước khi khóa lịch UAT.

Không dừng phân tích ở “người dùng chưa chuẩn bị”. Cần xem thiết kế trách nhiệm, thời gian, thông tin và cơ chế hỗ trợ có tạo điều kiện để họ chuẩn bị hay không.

### 2.3. Lesson phải khái quát được

Một lesson không nên chỉ ghi “hãy cẩn thận hơn”. Nó phải mô tả nguyên tắc có thể áp dụng trong tình huống tương tự.

Ví dụ:
- Kém: “Cần kiểm tra dữ liệu kỹ hơn.”
- Tốt: “Trước mỗi mock migration, data owner phải ký data profiling, mapping và quy tắc reject; kết quả reconciliation phải có cả tổng số và drill-down theo business key.”

### 2.4. Action phải thực hiện được

Một action tốt có:
- Động từ rõ.
- Deliverable hoặc thay đổi cụ thể.
- Owner có quyền thực hiện.
- Deadline.
- Mức ưu tiên.
- Nguồn lực hoặc dependency.
- Tiêu chí hoàn thành.
- Cách xác nhận hiệu quả.

“Cải thiện giao tiếp” không đủ cụ thể. “Thiết lập decision log dùng chung, yêu cầu mỗi quyết định có owner, due date và escalation sau hai ngày quá hạn” có thể thực hiện và kiểm tra.

## 3. Thời điểm và phạm vi tổng kết

### 3.1. Không chỉ tổng kết vào ngày đóng dự án

Nên thu thập lessons learned tại các mốc:
- Kết thúc discovery và fit-gap.
- Sau solution selection và thiết kế.
- Sau mỗi mock migration.
- Sau SIT và UAT.
- Sau cutover rehearsal.
- Sau go-live và chu kỳ nghiệp vụ đầu tiên.
- Sau khi kết thúc hypercare.
- Khi đóng dự án.

Tổng kết theo từng mốc giúp bằng chứng còn mới và hành động có thể áp dụng ngay trong dự án hiện tại. Buổi tổng kết cuối dự án tổng hợp xu hướng, hiệu quả dài hạn và những vấn đề chỉ nhìn thấy sau vận hành.

### 3.2. Phạm vi cần xem xét

| Miền | Nội dung xem xét |
|---|---|
| Planning/governance | Scope, schedule, estimate, resource, risk, dependency, decision |
| Solution/process | Fit-gap, design, customization, configuration, acceptance |
| Partner/SI/vendor | Contract, deliverable, SLA, staffing, escalation, knowledge transfer |
| Data | Ownership, profiling, cleansing, mapping, migration, reconciliation |
| Integration | Interface, dependency, message, monitoring, partner coordination |
| Testing | Test strategy, data, environment, defects, UAT, evidence |
| Cutover/go-live | Readiness, freeze, rollback, decision gate, communication |
| Cross-functional collaboration | RACI, handoff, meeting, approval, issue resolution |
| Change/training | Stakeholder readiness, training, documentation, adoption |
| Operations/handover | Runbook, support, monitoring, backlog, service ownership |
| Benefits/closure | Outcome, KPI, acceptance, contract, financial closure |

### 3.3. Giữ đúng ranh giới đánh giá

Phân biệt:
- Kết quả thuộc phạm vi dự án.
- Kết quả phụ thuộc nhà cung cấp hoặc đối tác.
- Yếu tố ngoài kiểm soát nhưng có thể chuẩn bị phương án.
- Vấn đề vận hành mới phát sinh sau bàn giao.
- Thay đổi phạm vi được phê duyệt.
- Kỳ vọng không có trong baseline hoặc hợp đồng.

Không quy trách nhiệm cho đối tác về một yêu cầu chưa nằm trong scope; đồng thời cũng không bỏ qua việc đối tác đã cam kết deliverable nhưng không hoàn thành.

## 4. Chuẩn bị dữ liệu cho buổi lessons learned

### 4.1. Nguồn bằng chứng

Thu thập:
- Project charter và business case.
- Scope baseline và change request.
- Master schedule, milestone và actual dates.
- Resource plan và effort actual.
- RAID log: risk, assumption, issue, dependency.
- Decision log.
- Meeting minutes và action tracker.
- Fit-gap register và design decision.
- Requirement traceability và configuration/transport log.
- Partner contract, SOW, SLA và acceptance record.
- Data profiling, mapping, cleansing và mock migration report.
- Reject log và reconciliation report.
- SIT/UAT test execution, defect và sign-off.
- Cutover plan, rehearsal log, go/no-go record.
- Hypercare incident, service request và backlog.
- Training attendance, assessment và user feedback.
- Handover checklist và operational KPI.

### 4.2. So sánh baseline với actual

Mỗi chỉ số cần có:
- Baseline được phê duyệt.
- Actual.
- Variance.
- Nguyên nhân.
- Tác động.
- Thay đổi đã được phê duyệt nếu có.

Ví dụ:
- Mock migration 2 dự kiến ngày 10, thực tế ngày 13.
- Nguyên nhân không chỉ là “trễ ba ngày”; cần xác định có bao nhiêu ngày do reject data, bao nhiêu do mapping approval và bao nhiêu do môi trường.
- Nếu baseline đã thay đổi hợp lệ, phải so với baseline phiên bản tương ứng và lưu lịch sử thay đổi.

### 4.3. Phân biệt dữ liệu định lượng và định tính

Định lượng:
- Milestone variance.
- Effort overrun.
- Defect leakage.
- Rejection rate.
- Reconciliation variance.
- Ticket aging.
- Response time của đối tác.
- First-time-right rate.

Định tính:
- Mức rõ ràng của quyết định.
- Mức độ tin cậy giữa nhóm.
- Chất lượng bàn giao.
- Khả năng người dùng tự thực hiện.
- Sự phù hợp của quy trình.
- Mức dễ sử dụng và chất lượng tài liệu.

Định tính vẫn cần ví dụ, phạm vi và người xác nhận; không nên biến một ý kiến đơn lẻ thành kết luận toàn dự án.

## 5. Tổng kết về lập kế hoạch và quản trị dự án

### 5.1. Phạm vi và fit-gap

Câu hỏi:
- Scope có đủ rõ để ước lượng và ký hợp đồng không?
- Requirement có owner và acceptance criteria không?
- Fit-gap được xác nhận bởi process owner chưa?
- Customization có được so sánh với configuration/standard process không?
- Thay đổi scope có được đánh giá tác động lịch, chi phí, dữ liệu và kiểm thử không?
- Có yêu cầu phát sinh muộn do thiếu discovery không?

Bài học có thể là: tổ chức workshop theo end-to-end process và yêu cầu process owner ký fit-gap trước khi baseline solution design.

### 5.2. Lịch và ước lượng

Đánh giá:
- Ước lượng theo deliverable hay chỉ theo tháng tổng?
- Dependency giữa data, environment, interface, testing và training có thể hiện?
- Có buffer cho defect, retest và approval không?
- Nguồn lực key user có được bảo đảm trong giai đoạn cao điểm?
- Lịch vendor và lịch đối tác có được tích hợp?
- Critical path có được cập nhật khi scope hoặc dependency thay đổi?

Không dùng một mốc “UAT start” nếu test data, environment và role chưa có readiness criteria.

### 5.3. Governance và decision gate

Đánh giá:
- Ai có quyền quyết định?
- Decision log có ghi rationale và evidence không?
- Escalation có thời hạn không?
- Risk owner có thực sự quản lý mitigation?
- Có phân biệt issue, risk và assumption không?
- Ban chỉ đạo nhận thông tin đủ sớm để xử lý không?

Một bài học thường gặp: decision gate phải có tiêu chí đo được và người có thẩm quyền ký; không dựa vào trạng thái màu xanh của báo cáo tổng hợp.

### 5.4. Quản lý thay đổi

- Thay đổi có request, impact assessment và approval không?
- Tác động tới interface, role, data, report và training có được xem xét?
- Transport/release có traceability?
- Có regression test cho quy trình liên quan?
- Người dùng được thông báo đúng lúc?
- Có thay đổi ngoài quy trình hoặc sửa trực tiếp production không?

Bài học cần dẫn đến một cải tiến trong change control, không chỉ nhắc mọi người “tuân thủ quy trình”.

## 6. Tổng kết về đối tác SI, vendor và nhà cung cấp

### 6.1. Đánh giá theo cam kết và kết quả

Không đánh giá đối tác chỉ theo cảm nhận hoặc số lượng cuộc họp. Xem:
- Deliverable theo SOW.
- Acceptance criteria.
- Chất lượng và đúng hạn.
- Defect/rework do phía nào gây ra.
- Tính đầy đủ của tài liệu.
- Tính sẵn sàng của chuyên gia.
- Thời gian phản hồi và xử lý.
- Chất lượng root cause.
- Knowledge transfer.
- Hỗ trợ cutover và hypercare.
- Tình trạng bàn giao và quyền sở hữu artifact.

Phải xem cả phần doanh nghiệp đã cung cấp đầu vào đúng hạn hay chưa. Nếu data extract hoặc quyết định nghiệp vụ đến muộn, cần tách phần tác động do dependency của khách hàng và phần hiệu suất của đối tác.

### 6.2. Scope of Work và ranh giới trách nhiệm

Rà soát:
- Deliverable nào nằm trong scope.
- Deliverable nào là assumption hoặc exclusion.
- Ai chịu trách nhiệm cung cấp dữ liệu.
- Ai phê duyệt mapping và design.
- Ai chịu trách nhiệm interface endpoint và certificate.
- Ai chuẩn bị test environment.
- Ai sửa defect và ai xác nhận.
- Ai thực hiện cutover và ai có quyền quyết định.
- Ai cung cấp runbook, source/configuration artifact và tài liệu vận hành.
- Cơ chế xử lý change request và chi phí phát sinh.

Một lesson có thể là: mỗi deliverable phải có acceptance criteria, owner phía khách hàng, owner phía đối tác, dependency và ngày cần có; tránh deliverable “hoàn thành” nhưng không ai xác nhận.

### 6.3. SLA và escalation

Đánh giá:
- Response time có phù hợp severity?
- Có phân biệt response, workaround và resolution?
- Có đầu mối escalation đủ thẩm quyền?
- Có lịch trực cho cutover?
- Ticket có được cập nhật thường xuyên?
- Có báo cáo recurring defect?
- Có phụ thuộc vào một chuyên gia duy nhất?

Nếu đối tác phản hồi chậm, cần xác định SLA đã ký và loại ticket cụ thể. Nếu SLA không quy định thời gian xử lý cho cutover-critical issue, hành động cải tiến phải đưa yêu cầu này vào SOW/SLA của dự án sau.

### 6.4. Knowledge transfer và quyền sở hữu

Trước khi đóng dự án cần đánh giá:
- Tài liệu kiến trúc, configuration và interface có đầy đủ?
- Runbook có được kiểm tra thực tế?
- Source code/custom object và quyền truy cập được bàn giao theo hợp đồng?
- Credential/secret được chuyển giao an toàn?
- Nhóm vận hành đã thực hành xử lý incident?
- Known error và workaround có owner?
- Vendor support path sau hypercare rõ?

Không coi buổi training hoặc một thư mục tài liệu là bằng chứng bàn giao hoàn tất. Cần xác minh nhóm nhận có thể thực hiện công việc.

## 7. Tổng kết về dữ liệu và migration

### 7.1. Ownership và chất lượng dữ liệu

Đánh giá:
- Data owner có được chỉ định theo domain?
- Source of truth có rõ?
- Quy tắc duplicate, inactive, missing và invalid có được duyệt?
- Có data profiling trước khi lập mapping?
- Ai chịu trách nhiệm sửa dữ liệu nguồn?
- Có kiểm tra dữ liệu tự do và file đính kèm?
- Có tiêu chuẩn chất lượng và ngưỡng chấp nhận?

Bài học có thể là: data owner phải ký data quality profile và cleansing rules trước khi khóa extract cho mỗi mock migration.

### 7.2. Mapping và transformation

Rà soát:
- Mapping có business owner phê duyệt?
- Khóa có duy nhất và ổn định?
- Có xử lý mã trùng, mã rút gọn hoặc thay đổi legal entity?
- Currency, UOM, timezone và date rule có thống nhất?
- Rule transformation có version?
- Có kiểm tra chiều ngược từ target về source?
- Mapping exception có disposition?

Một lỗi tổng số khớp nhưng phân bổ theo đối tác sai cho thấy reconciliation chỉ theo tổng là chưa đủ. Cần kiểm tra theo business key, đối tác, chứng từ, due date, quantity và value.

### 7.3. Mock migration và reconciliation

Đánh giá:
- Có bao nhiêu vòng mock?
- Mỗi vòng có mục tiêu và exit criteria?
- Tỷ lệ reject được theo dõi theo nguyên nhân?
- Có record-level result?
- Có kiểm tra duplicate và idempotency?
- Có đối chiếu subledger với GL?
- Có drill-down theo item/location/lot?
- Có lưu run ID, mapping version và input reference?
- Có kiểm tra reset/reversal trước rerun?

Không chỉ so tổng record count hoặc trial balance. Cần xác minh các quan hệ nghiệp vụ và các khoản mở.

### 7.4. Cutoff và dữ liệu phát sinh

- Cutoff được thông báo và thực thi nhất quán?
- Batch/interface đã dừng đúng?
- Giao dịch ngoại tuyến có transaction register?
- Giao dịch gửi ra đối tác có trạng thái rõ?
- Snapshot và delta được phân biệt?
- Có chống nhập trùng khi rollback/replay?
- Latest rollback start được tính từ restore, verify và buffer?

Bài học cần thể hiện cách quản lý transaction register, system of record và disposition cho giao dịch phát sinh trong freeze.

### 7.5. Data handover

- Data dictionary và mapping được bàn giao?
- Reject và exception còn mở có owner?
- Data quality rule được chuyển cho vận hành?
- Master data change process có người nhận?
- Báo cáo reconciliation có thể chạy lại?
- Data retention và archive được xác định?

## 8. Tổng kết về phối hợp liên phòng ban

### 8.1. Ranh giới giữa các phòng ban

Các vấn đề thường phát sinh tại handoff:
- Buyer tạo PO nhưng approver chưa duyệt.
- Kho nhận hàng nhưng AP chưa có receipt reference.
- Sales xác nhận giao hàng nhưng 3PL chưa gửi POD.
- AP ghi invoice nhưng Treasury chưa biết payment status.
- Subledger đã post nhưng Finance chưa đối chiếu GL.
- IT đánh dấu interface thành công trong khi process owner chưa xác nhận business outcome.

Mỗi handoff cần xác định:
- Input tối thiểu.
- Output phải bàn giao.
- Người gửi và người nhận.
- SLA/điều kiện tiếp nhận.
- Trạng thái và bằng chứng.
- Quy trình xử lý khi thiếu hoặc sai.
- Người quyết định khi có tranh chấp.

### 8.2. RACI và quyền quyết định

Rà soát:
- Responsible có thực sự làm công việc?
- Accountable có một người chịu trách nhiệm cuối?
- Consulted có được hỏi trước quyết định ảnh hưởng?
- Informed có nhận thông tin đúng lúc?
- Có nhiệm vụ không có owner?
- Có hai nhóm cùng nghĩ nhóm kia chịu trách nhiệm?
- Có quyền phê duyệt xung đột với SoD?

Một RACI tốt phải đi cùng workflow, decision rights và escalation. Bảng RACI không tự tạo ra khả năng phối hợp nếu người có trách nhiệm không có thời gian hoặc quyền thực hiện.

### 8.3. Nhịp điều hành

Đánh giá hiệu quả của:
- Daily stand-up.
- Cross-functional checkpoint.
- Design authority.
- Data governance forum.
- Defect triage.
- Cutover command center.
- Steering committee.
- Hypercare war room.

Mỗi cuộc họp cần mục đích, đầu vào, quyết định cần đưa ra, người có quyền và action log. Tránh họp chỉ để đọc trạng thái mà không giải quyết dependency.

### 8.4. Truyền thông và escalation

- Ai cần được thông báo khi scope hoặc lịch đổi?
- Thời hạn escalation là bao lâu?
- Thông tin có thống nhất giữa nhóm dự án và vendor?
- Có một nguồn thông tin chính thức?
- Quyết định có được ghi lại và gửi tới người bị ảnh hưởng?
- Có quy trình khi owner vắng mặt?
- Rủi ro có được báo trước khi thành issue?

Bài học nên xác định một cơ chế rõ, ví dụ mọi dependency ảnh hưởng critical path phải có owner, due date, escalation trigger và phương án thay thế.

## 9. Tổng kết về kiểm thử, cutover và go-live

### 9.1. Kiểm thử

- Requirement có trace tới test scenario?
- Test data có đại diện?
- Environment có đúng version?
- Role và SoD có được kiểm tra?
- E2E cross-functional có được thực thi?
- Defect có severity và owner?
- Retest/regression có đủ?
- UAT sign-off có dựa trên evidence?
- Các ngoại lệ và giao dịch một phần có được kiểm tra?

Bài học: walkthrough hoặc demo thiết kế không thay thế execution giao dịch đầu-cuối khi mục tiêu là xác nhận nghiệp vụ.

### 9.2. Cutover rehearsal

Đánh giá:
- Có runbook và owner từng bước?
- Có timestamp và dependency?
- Có cutoff/freeze?
- Có record-level reconciliation?
- Có latest rollback start?
- Có rehearsal rollback?
- Có xử lý delta/offline transaction?
- Có tiêu chí GO/NO-GO?
- Có đủ người ký và người trực?

Một rehearsal chỉ hoàn thành khi có bằng chứng thực thi và đối soát, không phải chỉ đọc runbook trong workshop.

### 9.3. Go-live decision

- Gate có điều kiện bắt buộc rõ?
- Tổng số dư có được drill-down?
- Process owner có quyền từ chối ký?
- Có đủ cửa sổ rollback?
- Có đánh giá rủi ro payment, shipment và message unknown?
- Có điều kiện hạn chế phạm vi mở?
- Có decision record và approver?

Bài học quan trọng: không dùng tổng AR hoặc trial balance cân để bù lỗi gán sai đối tác hoặc sai due date. Không tiếp tục sửa khi đã qua latest rollback start mà không còn đủ thời gian phục hồi an toàn.

## 10. Tổng kết về đào tạo, thay đổi và mức sẵn sàng người dùng

Đánh giá:
- Training có theo role và quy trình thật?
- Dữ liệu training có liên kết và đủ ngoại lệ?
- User có được thực hành maker-checker?
- Có đánh giá năng lực thay vì chỉ điểm danh?
- Tài liệu có đúng release?
- Key user có đủ thời gian hỗ trợ?
- Super user network có hoạt động?
- Người dùng có biết cách báo incident và không retry khi trạng thái unknown?
- Adoption được đo bằng khả năng thực hiện công việc?

Một bài học có thể là: cần kiểm tra năng lực theo tác vụ và role trước go-live; không lấy attendance làm bằng chứng user readiness.

## 11. Phương pháp phân tích nguyên nhân

### 11.1. Timeline analysis

Dựng timeline sự kiện:
- Kế hoạch ban đầu.
- Quyết định.
- Thay đổi.
- Lỗi phát hiện.
- Escalation.
- Hành động.
- Kết quả.

Timeline giúp nhìn thấy vấn đề phát sinh trước hay sau một quyết định, tránh kết luận dựa trên trí nhớ cuối dự án.

### 11.2. 5 Whys

Dùng chuỗi câu hỏi tại sao để tìm nguyên nhân sâu hơn, nhưng không ép mọi vấn đề phải có đúng năm câu trả lời.

Ví dụ:
1. Vì sao reconciliation phát hiện sai BP? Vì mapping AR-01/AR-02 bị hoán đổi.
2. Vì sao mapping bị hoán đổi? Vì hai mã khách bị rút về cùng khóa rút gọn.
3. Vì sao dùng khóa rút gọn? Vì rule chuẩn hóa chưa xét tính duy nhất toàn bộ nguồn.
4. Vì sao rule chưa được phát hiện? Vì data profiling không có test collision.
5. Vì sao test collision không có? Vì data quality acceptance criteria chưa được thiết kế và ký trước mock.

Bài học không phải “nhân viên nhập sai”. Hành động có thể là bổ sung unique-key profiling, approval rule và test collision trước mỗi mock.

### 11.3. Fishbone / nhóm nguyên nhân

Có thể nhóm nguyên nhân:
- People: năng lực, thời gian, vai trò, staffing.
- Process: quy trình, approval, handoff, escalation.
- Data: quality, ownership, mapping, volume.
- Technology: configuration, integration, environment, performance.
- Partner: scope, deliverable, SLA, knowledge.
- Governance: decision rights, baseline, risk, control.

Không mặc định nguyên nhân chỉ thuộc một nhóm. Một vấn đề có thể do nhiều yếu tố tương tác.

### 11.4. Phân biệt nguyên nhân và điều kiện góp phần

Ví dụ một interface lỗi:
- Root cause: mapping field không tương thích.
- Contributing factor: partner thay schema nhưng change notice đến muộn.
- Detection gap: không có contract test tự động.
- Impact amplifier: không có dead-letter alert.
- Recovery gap: runbook không chỉ rõ replay từ checkpoint.

Một hành động chỉ xử lý một yếu tố có thể không ngăn tái diễn. Cần chọn hành động theo cả cause, detection và recovery.

## 12. Tổ chức workshop lessons learned

### 12.1. Thành phần tham gia

- Project manager/program manager.
- Process owner và key user.
- Functional lead.
- Data/migration lead.
- Integration/technical lead.
- Test/UAT lead.
- Cutover manager.
- Operations/service owner.
- SI/vendor đại diện phù hợp.
- PMO/project governance.
- Sponsor hoặc steering representative khi cần quyết định.

Mời đúng người có thông tin và quyền hành động. Không cần mời toàn bộ dự án vào mọi phiên; có thể tổ chức phiên theo chủ đề rồi tổng hợp.

### 12.2. Chuẩn bị trước workshop

Gửi trước:
- Mục đích và phạm vi.
- Timeline và baseline/actual.
- Các chỉ số chính.
- Danh sách sự kiện/issue tiêu biểu.
- Hướng dẫn ghi observation.
- Quy tắc thảo luận không quy kết cá nhân.
- Cách bảo vệ thông tin hợp đồng và dữ liệu nhạy cảm.

Người điều phối cần chuẩn bị câu hỏi trung lập và bằng chứng; không đặt sẵn kết luận rồi yêu cầu nhóm đồng ý.

### 12.3. Agenda gợi ý

| Thời lượng | Nội dung |
|---:|---|
| 10 phút | Mục tiêu, phạm vi và nguyên tắc |
| 15 phút | Kết quả so với baseline |
| 20 phút | Planning/governance |
| 20 phút | Partner/SI/vendor |
| 25 phút | Data/migration/integration |
| 20 phút | Cross-functional coordination |
| 15 phút | Testing/cutover/go-live |
| 15 phút | Điều làm tốt và cần duy trì |
| 20 phút | Chọn lesson và action ưu tiên |
| 10 phút | Xác nhận owner, deadline và bước tiếp theo |

Có thể chia thành nhiều phiên. Không nên cố xử lý mọi chủ đề sâu trong một buổi ngắn.

### 12.4. Câu hỏi điều phối

- Chúng ta kỳ vọng điều gì?
- Điều gì thực sự xảy ra?
- Bằng chứng nào cho thấy điều đó?
- Điều gì đã giúp kết quả tốt?
- Điều kiện nào dẫn tới kết quả chưa tốt?
- Vấn đề có thể phát hiện sớm hơn ở đâu?
- Điều gì nằm trong quyền kiểm soát của dự án?
- Điều gì cần thay đổi ở hợp đồng, quy trình, template hoặc governance?
- Lần sau chúng ta sẽ làm gì khác?
- Ai có thể sở hữu hành động này?

### 12.5. Nguyên tắc trao đổi

- Nói về hành vi, quy trình và điều kiện, không gán nhãn con người.
- Phân biệt fact và opinion.
- Cho các nhóm liên quan cơ hội bổ sung bằng chứng.
- Không che giấu vấn đề để bảo vệ hình ảnh dự án.
- Không biến buổi họp thành phiên xử trách nhiệm cá nhân.
- Ghi cả điểm tốt và điểm cần cải thiện.
- Nếu chưa đủ bằng chứng, đánh dấu cần xác minh.
- Đưa vấn đề hợp đồng hoặc nhân sự nhạy cảm vào kênh governance phù hợp.

## 13. Ưu tiên bài học và hành động

Không phải mọi phát hiện đều cần một dự án cải tiến lớn. Cần xếp hạng theo tác động và khả năng tái diễn.

### 13.1. Tiêu chí ưu tiên

Có thể chấm:
- Severity/impact: ảnh hưởng tài chính, khách hàng, vận hành, kiểm soát.
- Likelihood: khả năng tái diễn.
- Recurrence: đã xảy ra bao nhiêu lần.
- Detectability: khả năng phát hiện sớm.
- Rework/cost: chi phí sửa và độ trễ.
- Scope: có thể ảnh hưởng nhiều module/dự án không.
- Effort: nguồn lực cần để cải thiện.

Ví dụ thang 1–5 cho Impact và Likelihood:

\[
PriorityScore=Impact\times Likelihood
\]

Điểm số chỉ hỗ trợ sắp xếp, không thay thế đánh giá rủi ro. Một lỗi có xác suất thấp nhưng có thể gây thanh toán trùng hoặc sai báo cáo pháp định vẫn có thể cần ưu tiên cao.

### 13.2. Nhóm hành động

- Immediate correction: sửa vấn đề còn tồn tại trong dự án.
- Preventive action: thay đổi cách làm để ngăn tái diễn.
- Detection action: thêm kiểm tra để phát hiện sớm.
- Recovery action: cải thiện cách phục hồi khi lỗi xảy ra.
- Governance action: thay đổi quyền, phê duyệt hoặc hợp đồng.
- Knowledge action: cập nhật template, checklist, runbook hoặc training.

### 13.3. Action register

| Trường | Nội dung |
|---|---|
| Action ID | Mã hành động |
| Linked lesson | Bài học liên quan |
| Action statement | Thay đổi cụ thể |
| Priority | Critical/High/Medium/Low |
| Owner | Người chịu trách nhiệm |
| Due date | Hạn hoàn thành |
| Dependency | Nguồn lực/đơn vị liên quan |
| Deliverable | Bằng chứng hoàn thành |
| Success measure | Cách đo hiệu quả |
| Status | Open/In progress/Done/Deferred |
| Reviewer | Người xác nhận |
| Residual risk | Rủi ro còn lại |

### 13.4. Không đóng action chỉ vì có tài liệu

Ví dụ, hành động “bổ sung checklist migration” chỉ hoàn tất khi:
- Checklist được phê duyệt.
- Owner được chỉ định.
- Đã dùng trong một mock migration hoặc dự án phù hợp.
- Kết quả kiểm tra cho thấy checklist phát hiện đúng các lỗi cần ngăn.
- Reviewer xác nhận.

Tạo tài liệu là deliverable; thay đổi kết quả mới là hiệu quả.

## 14. Chuyển bài học thành tài sản tri thức của tổ chức

### 14.1. Phân loại nơi lưu

Có thể lưu bài học vào:
- ERP implementation playbook.
- Project governance standard.
- SI/vendor selection checklist.
- SOW and acceptance template.
- Data migration standard.
- Reconciliation checklist.
- Integration design/test standard.
- UAT and cutover runbook.
- Training curriculum.
- Operations knowledge base.
- Risk library.

Chọn nơi người dùng tương lai sẽ tìm thấy khi cần. Không lưu mọi thứ trong một file tổng kết dài mà không có phân loại hoặc chỉ mục.

### 14.2. Mẫu lesson record

Một lesson record nên gồm:
- Lesson ID.
- Project/program.
- Giai đoạn.
- Chủ đề.
- Observation.
- Impact.
- Root cause và contributing factors.
- Lesson statement.
- Recommended action.
- Owner.
- Evidence reference.
- Reuse condition.
- Date reviewed.
- Status.

Không đưa thông tin bí mật, dữ liệu cá nhân hoặc nội dung hợp đồng hạn chế vào kho dùng chung nếu chưa được phép.

### 14.3. Reuse có điều kiện

Bài học không phải quy tắc áp dụng máy móc cho mọi dự án. Cần ghi:
- Quy mô dự án.
- Mô hình triển khai.
- Cloud/on-premise.
- Số pháp nhân.
- Độ phức tạp dữ liệu.
- Số lượng interface.
- Mô hình SI/vendor.
- Mức độ tùy chỉnh.
- Quy định địa phương.
- Điều kiện khiến lesson phù hợp hoặc không phù hợp.

Ví dụ, cách quản lý migration của dự án một pháp nhân có thể không đủ cho dự án nhiều quốc gia và nhiều ledger.

### 14.4. Chuyển lesson vào giai đoạn khởi động dự án sau

Ở project kickoff, PMO nên:
- Tra cứu lesson theo quy mô và chủ đề.
- Chọn lesson áp dụng.
- Đưa action vào charter, schedule, risk register hoặc SOW.
- Chỉ định owner.
- Ghi lý do không áp dụng nếu cần.
- Review lại trong design, data, testing và cutover gates.

Nếu chỉ lưu lesson mà không đưa vào quy trình lập kế hoạch, tổ chức chưa thực sự tái sử dụng tri thức.

## 15. Đánh giá hiệu quả tổng kết

Có thể theo dõi:
- Tỷ lệ lesson có evidence.
- Tỷ lệ lesson có root cause rõ.
- Tỷ lệ action có owner và deadline.
- Tỷ lệ action hoàn thành đúng hạn.
- Tỷ lệ action được áp dụng ở dự án sau.
- Tỷ lệ vấn đề tái diễn.
- Thời gian phát hiện lỗi ở dự án sau.
- Rework/cost do nguyên nhân đã biết.
- Mức độ sử dụng playbook/checklist.
- Chất lượng bàn giao và vận hành.

Không dùng số lượng lesson nhiều làm thước đo thành công. Một dự án có 100 dòng phàn nàn nhưng không có action hữu hiệu có thể kém hơn dự án có 10 bài học rõ và được áp dụng.

### 15.1. Kiểm tra hiệu quả sau một dự án tiếp theo

Với mỗi action đã áp dụng:
- Xác định baseline trước cải tiến.
- Xác định dự án/chu kỳ dùng cải tiến.
- Đo kết quả sau áp dụng.
- Kiểm tra yếu tố khác ảnh hưởng.
- Xác định lesson có cần điều chỉnh không.
- Cập nhật trạng thái và evidence.

Bài học có thể không loại bỏ hoàn toàn vấn đề nhưng vẫn giảm khả năng, mức độ hoặc thời gian phục hồi. Ghi rõ kết quả thực tế.

## 16. Đóng dự án và trách nhiệm còn lại

### 16.1. Điều kiện đóng dự án

Trước khi đóng:
- Deliverable trong scope đã nghiệm thu hoặc có disposition chính thức.
- Hợp đồng và SOW được đối chiếu.
- Tài liệu, source/configuration artifact và quyền sở hữu được bàn giao.
- Finance/commercial closure được xử lý.
- Service owner nhận trách nhiệm.
- Backlog/defect còn mở có owner và kế hoạch.
- Risk được đóng hoặc chuyển giao.
- Lessons learned được ghi và review.
- Action sau dự án có người nhận.
- Quyền truy cập dự án được thu hồi hoặc chuyển đổi.
- Dữ liệu và tài liệu được lưu theo retention policy.

### 16.2. Phân biệt project closure và action closure

Dự án có thể đóng khi các hành động cải tiến dài hạn được chuyển giao cho PMO, service owner hoặc process owner với owner và deadline rõ. Không cần giữ dự án mở vô thời hạn chỉ để chờ mọi action tương lai. Tuy nhiên, không được bỏ các action hoặc rủi ro chưa xử lý mà không có người nhận.

### 16.3. Biên bản bàn giao action

Mỗi action còn mở cần:
- Action ID.
- Lesson liên quan.
- Owner mới.
- Due date.
- Mức ưu tiên.
- Tài nguyên.
- Tiêu chí hoàn thành.
- Người review.
- Nơi lưu evidence.
- Cơ chế escalation.

Người nhận phải xác nhận đã nhận trách nhiệm. Việc gửi email hoặc ghi tên vào tracker chưa đủ nếu không có sự chấp nhận của owner.

## 17. Ví dụ tổng kết bốn miền

### 17.1. Planning

Observation:
- UAT bị lùi ba ngày vì test data chưa sẵn sàng.
- Data profiling và role setup bắt đầu sau khi lịch UAT đã khóa.

Lesson:
- Data, role và environment readiness phải là entry gate trước khi bắt đầu UAT.

Action:
- Thêm readiness checklist và sign-off của Data Owner, IAM Owner và Test Lead trước khi xác nhận lịch.

### 17.2. Partner/SI

Observation:
- Một interface quan trọng bị trễ vì trách nhiệm certificate và endpoint test chưa được phân định.
- Khách hàng nghĩ SI quản lý certificate; SI cho rằng khách hàng cung cấp.

Lesson:
- SOW/interface responsibility matrix phải chỉ rõ owner cho endpoint, certificate, firewall, test data, monitoring và support.

Action:
- Bổ sung responsibility matrix và kiểm tra dependency trong design approval.

### 17.3. Data

Observation:
- Tổng AR khớp nhưng hai khoản mở bị hoán đổi giữa BP-A và BP-B.
- Due date và aging theo khách hàng bị sai.

Lesson:
- Reconciliation phải có drill-down theo source key, target key, business partner, document, due date và amount.

Action:
- Thêm unique-key/collision test và chi tiết open item reconciliation vào mỗi mock migration.

### 17.4. Coordination

Observation:
- Quyết định mapping chờ nhiều ngày vì không có decision owner và escalation trigger.
- Các nhóm tiếp tục làm trên các phiên bản mapping khác nhau.

Lesson:
- Mỗi quyết định liên phòng ban cần một accountable owner, version được kiểm soát, due date và escalation.

Action:
- Dùng decision log chung và chỉ cho phép một mapping baseline được phê duyệt sử dụng trong mỗi mock.

Các ví dụ trên minh họa cách viết observation, lesson và action. Dự án thực tế phải thay bằng bằng chứng và phạm vi đã xác minh.

## 18. Bài tập thực hành: lập tổng kết bài học ERP

### Đề bài

Dự án ERP Minh Phát vừa kết thúc hypercare. Nhóm tổng kết có các phát hiện:

**Planning**
- UAT dự kiến bắt đầu ngày 10/06, thực tế bắt đầu ngày 13/06.
- Data profiling hoàn thành muộn hai ngày.
- Role matrix được duyệt sau khi test script đã phát hành.
- Có ba quyết định thiết kế quá hạn trên năm ngày vì decision log không có escalation owner.

**Partner/SI**
- Interface ngân hàng chậm bốn ngày.
- SOW không chỉ rõ bên nào cung cấp certificate và mở firewall.
- Vendor phản hồi incident critical trong 90 phút; SLA chỉ quy định response trong 2 giờ.
- Một số runbook được bàn giao nhưng operations chưa diễn tập.

**Data**
- Mock migration có 8% dòng reject ở vòng đầu.
- 5% do thiếu master data, 2% do mapping sai và 1% do format.
- Một lần reconciliation tổng AR khớp nhưng hai khoản phải thu bị hoán đổi khách hàng.
- Mock tiếp theo phát hiện lỗi nhờ drill-down theo business key và due date.

**Coordination**
- Kho xác nhận receipt nhưng AP không nhận được thông báo có correlation ID.
- Sales và 3PL dùng hai timestamp khác timezone.
- Một payment timeout được người dùng đề nghị gửi lại trước khi Treasury tra cứu ngân hàng.
- Daily checkpoint giúp xử lý backlog, nhưng action không có due date nên một số việc bị treo.

**Yêu cầu:**

1. Phân biệt observation, impact, cause, lesson và action cho ít nhất bốn phát hiện.
2. Xác định bằng chứng cần bổ sung trước khi kết luận về SI/vendor.
3. Đề xuất các hành động cho planning, partner, data và coordination.
4. Ưu tiên hành động theo impact và likelihood.
5. Viết ít nhất hai lesson record có owner, deadline và success measure.
6. Đề xuất agenda workshop và thành phần tham gia.
7. Nêu cách đưa bài học vào playbook và dự án ERP tiếp theo.
8. Xác định điều kiện đóng dự án khi vẫn còn action cải tiến dài hạn.

### Tự đối chiếu

**1. Planning — UAT trễ**

- Observation: UAT bắt đầu 13/06 thay vì 10/06.
- Impact: lịch UAT lùi ba ngày; cần kiểm tra ảnh hưởng retest, training và cutover.
- Cause gần: data profiling và role matrix hoàn thành muộn.
- Contributing factor: readiness chưa được dùng làm entry gate; decision log thiếu escalation owner.
- Lesson: lịch UAT chỉ được baseline khi data, role, environment và test scenario đạt readiness.
- Action: bổ sung readiness gate có sign-off của Data Owner, IAM Owner và Test Lead; decision log có owner, due date và escalation.

**2. Partner/SI — interface ngân hàng trễ**

- Observation: interface chậm bốn ngày; SOW không chỉ rõ certificate/firewall owner.
- Impact: cần kiểm tra critical path, test window và nguy cơ lùi cutover.
- Cause: responsibility boundary trong SOW/interface matrix chưa rõ.
- Evidence bổ sung: SOW, interface design, ticket timeline, dependency owner, actual response time, change log.
- Lesson: hợp đồng và interface matrix phải nêu rõ từng dependency kỹ thuật và đầu mối phê duyệt.
- SLA: phản hồi 90 phút so với cam kết 2 giờ là trong giới hạn response SLA nêu trong đề; không thể chỉ dựa vào dữ kiện này để kết luận vendor vi phạm. Cần phân biệt response với workaround/resolution và kiểm tra các cam kết khác.

**3. Data — tổng AR khớp nhưng khách hàng sai**

- Observation: hai open item bị hoán đổi customer.
- Impact: aging, collection, credit exposure và xác nhận công nợ sai.
- Cause cần xác minh: mapping/unique key/collision rule.
- Lesson: reconciliation phải theo business key và đối tác, không chỉ tổng.
- Action: thêm collision test, open item drill-down và sign-off của AR Data Owner trước mỗi mock.

**4. Coordination — payment timeout**

- Observation: người dùng đề nghị gửi lại payment trước khi Treasury tra cứu ngân hàng.
- Impact tiềm ẩn: payment duplicate.
- Cause cần xem xét: runbook chưa nhấn mạnh trạng thái Unknown và quy tắc tra cứu trước retry; giao diện có thể chưa hiển thị rõ trạng thái.
- Lesson: trạng thái timeout sau gửi lệnh phải chuyển Unknown cho tới khi ngân hàng xác nhận.
- Action: cập nhật payment incident runbook, thêm bank reference lookup và escalation; đào tạo Treasury/user.

**5. Ưu tiên minh họa**

| Hành động | Impact | Likelihood | Priority score |
|---|---:|---:|---:|
| Kiểm soát payment Unknown/duplicate | 5 | 3 | 15 |
| Reconciliation open item theo BP/key | 5 | 3 | 15 |
| Data/role readiness gate trước UAT | 4 | 4 | 16 |
| SOW responsibility matrix interface | 4 | 3 | 12 |
| Decision log có escalation | 3 | 4 | 12 |
| Timestamp/timezone standard | 4 | 3 | 12 |

Điểm chỉ minh họa. Tổ chức cần dùng risk appetite và thang điểm đã phê duyệt.

**6. Lesson record mẫu**

- Lesson ID: LL-DATA-01.
- Observation: tổng AR khớp nhưng hai open item hoán đổi khách hàng.
- Impact: aging và collection theo BP sai.
- Cause: unique key/collision validation chưa có trong data profiling.
- Lesson: đối soát theo business key, BP, document, due date và amount.
- Action: thêm collision test và open item drill-down vào mock migration exit criteria.
- Owner: Data Migration Lead và AR Data Owner.
- Due date: trước khi khởi động mock migration tiếp theo.
- Success measure: không còn open item sai BP/due date trong reconciliation sample; mọi reject có disposition.
- Evidence: profiling report, mapping sign-off và reconciliation output.

**7. Workshop**

Mời PM, PMO, Data Lead, AR Owner, Test Lead, IAM Owner, Integration Lead, Treasury, Operations, SI/vendor và sponsor phù hợp. Gửi baseline/actual, issue timeline, SOW/SLA và các report trước buổi họp. Tổ chức phiên theo bốn miền rồi tổng hợp action register.

**8. Đóng dự án**

Dự án có thể đóng khi deliverable đã nghiệm thu hoặc có disposition, service owner nhận bàn giao, backlog và risk có owner, hợp đồng/tài chính được xử lý, knowledge được lưu và các action dài hạn được một đơn vị nhận trách nhiệm. Không giữ dự án mở chỉ vì action cải tiến dài hạn, nhưng cũng không được bỏ action không có owner.

## 19. Checklist nghiệm thu tổng kết và đóng dự án

1. **Scope:** phạm vi tổng kết và các giai đoạn đã xác định?
2. **Evidence:** observation có nguồn, thời gian và phạm vi?
3. **Baseline:** kế hoạch và kết quả thực tế được so sánh đúng version?
4. **Planning:** estimate, schedule, resource, dependency và governance được xem xét?
5. **Partner:** SOW, deliverable, SLA, escalation và knowledge transfer được đánh giá bằng bằng chứng?
6. **Data:** ownership, profiling, cleansing, mapping, migration và reconciliation được xem xét?
7. **Integration:** endpoint, message, certificate, ACK, retry và support responsibility được đánh giá?
8. **Coordination:** RACI, handoff, decision log và escalation được xem xét?
9. **Testing:** SIT/UAT, test data, role, defect và evidence được tổng kết?
10. **Cutover:** freeze, rehearsal, rollback và GO/NO-GO được đánh giá?
11. **Training:** user readiness và tài liệu được kiểm tra?
12. **Operations:** hypercare, runbook, monitoring và backlog được bàn giao?
13. **Cause:** phân biệt symptom, root cause và contributing factor?
14. **Lesson:** bài học có thể áp dụng cho tình huống tương tự?
15. **Action:** mỗi hành động có owner, deadline và success measure?
16. **Priority:** hành động được xếp hạng theo rủi ro và khả năng tái diễn?
17. **Knowledge:** bài học được lưu đúng playbook/knowledge base?
18. **Reuse:** dự án tiếp theo có cơ chế tra cứu và áp dụng?
19. **Closure:** deliverable, contract, financial closure và access được xử lý?
20. **Handover:** action và risk còn mở có owner mới xác nhận nhận trách nhiệm?

## Ghi nhớ

Tổng kết dự án ERP cần biến bằng chứng thực tế thành bài học và hành động cải tiến. Phân biệt observation, impact, cause, lesson, action và success measure. Đánh giá riêng kế hoạch, đối tác, dữ liệu và phối hợp; đồng thời xem xét kiểm thử, cutover, đào tạo và vận hành. Không quy kết từ cảm nhận hoặc chỉ nhìn một chỉ số tổng. Mỗi hành động cần owner, deadline, deliverable và cách xác nhận hiệu quả. Lưu bài học vào playbook, template và governance để dự án tiếp theo áp dụng từ giai đoạn khởi động. Có thể đóng dự án khi các trách nhiệm còn mở đã được chuyển giao và chấp nhận rõ, không để bài học hoặc rủi ro mất chủ sở hữu.
