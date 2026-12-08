# Quyết định giữ nguyên khi chi phí hoặc rủi ro vượt lợi ích hiện tại

> **Chương:** Ưu tiên và nợ kỹ thuật  
> **Trọng tâm:** Nhận diện một code smell không đồng nghĩa phải refactor ngay. Có lúc việc thay đổi một module đang ổn định tốn nhiều công, tạo rủi ro regression hoặc làm gián đoạn roadmap lớn hơn lợi ích bảo trì có thể thu được trong hiện tại. Bài học hướng dẫn đánh giá **chi phí sửa, xác suất và tác động của lỗi, tần suất thay đổi, phạm vi ảnh hưởng, khả năng kiểm thử, thời hạn sử dụng và giá trị lựa chọn trong tương lai**; từ đó quyết định giữ nguyên có chủ đích, giảm thiểu rủi ro và đặt điều kiện xem xét lại. “Chưa refactor” là một quyết định kỹ thuật cần bằng chứng, owner và trigger, không phải bỏ qua vấn đề.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **phát hiện smell không tự động dẫn tới refactor**.
2. So sánh lợi ích kỳ vọng với chi phí triển khai, kiểm thử, migration, vận hành và rủi ro regression.
3. Đánh giá một smell theo tần suất thay đổi, blast radius, defect history, độ quan trọng của module và thời gian còn sử dụng.
4. Phân biệt **giữ nguyên có chủ đích**, **trì hoãn có điều kiện**, **chấp nhận nợ kỹ thuật** và **bỏ qua không có owner**.
5. Chọn biện pháp giảm thiểu rủi ro khi chưa refactor: characterization tests, monitoring, documentation, boundary protection, ownership và hạn chế thay đổi.
6. Ghi quyết định bằng evidence, options, trade-offs, owner, review date và trigger cụ thể.
7. Xem xét lại quyết định khi churn, incident, roadmap, dependency hoặc chi phí thay đổi.

## 1. Code smell là tín hiệu để đánh giá, không phải lệnh refactor

Một class có nhiều trách nhiệm, một method dài hoặc hai đoạn code tương tự có thể làm tăng chi phí thay đổi. Nhưng chi phí đó không giống nhau ở mọi module.

Hãy xem hai trường hợp:

- Một LegacyCsvExporter dài và khó đọc, nhưng chỉ chạy một lần mỗi quý để tạo file lưu trữ cho một hệ thống sắp ngừng hoạt động. Nó có test đầu ra, ít thay đổi và không nằm trên luồng giao dịch quan trọng.
- Một EnrollmentPolicy ngắn hơn nhưng được sửa hàng tuần, quyết định quyền đăng ký và có các bản copy ở API, worker và admin tool. Một sai lệch nhỏ có thể tạo đăng ký không hợp lệ.

Chỉ nhìn LOC hoặc số cảnh báo sẽ dễ ưu tiên nhầm. Trường hợp đầu có smell rõ nhưng lợi ích refactor hiện tại thấp; trường hợp sau có thể cần ưu tiên dù metric không nổi bật.

**Quyết định giữ nguyên** có nghĩa là team đã xác nhận smell và hiểu rủi ro; so sánh phương án sửa với phương án không sửa; ghi lý do chọn giữ nguyên trong bối cảnh hiện tại; chọn biện pháp giảm thiểu; chỉ định người chịu trách nhiệm và thời điểm/điều kiện xem lại.

Nó không có nghĩa là tuyên bố code hoàn hảo hoặc miễn trừ vĩnh viễn.

## 2. Bốn quyết định khác nhau

| Quyết định | Ý nghĩa | Điều cần có |
| --- | --- | --- |
| **Giữ nguyên có chủ đích** | Hiểu smell nhưng lợi ích sửa hiện tại thấp hơn chi phí/rủi ro. | Evidence, rationale, mitigation và trigger. |
| **Trì hoãn có kế hoạch** | Refactor có lợi nhưng chưa phải ưu tiên hiện tại. | Owner, backlog item, điều kiện ưu tiên và thời điểm xem lại. |
| **Chấp nhận nợ kỹ thuật** | Team chấp nhận chi phí/rủi ro bổ sung để đạt mục tiêu khác. | Mô tả debt, phạm vi, impact, owner và repayment/review strategy. |
| **Bỏ qua không có kiểm soát** | Finding không được xem xét, không owner, không kế hoạch. | Không phải một quyết định kỹ thuật có thể bảo vệ. |

Một quyết định có thể hợp lý trong quý này và không còn hợp lý sau khi sản phẩm mở rộng. Điều quan trọng là ghi rõ **bối cảnh làm cho quyết định đúng ở thời điểm đó**.

## 3. So sánh chi phí và lợi ích

Đừng chỉ hỏi “Refactor có làm code đẹp hơn không?”. Hãy hỏi “Thay đổi này sẽ giảm loại chi phí hoặc rủi ro nào, trong khoảng thời gian nào, và có đáng với chi phí chuyển đổi không?”

### 3.1. Chi phí refactor

Tính đến nhiều khoản hơn thời gian sửa code:

- **Discovery:** hiểu behavior cũ, caller, data flow, hidden dependency và invariant.
- **Implementation:** tách module, thay API, di chuyển dữ liệu hoặc cập nhật consumer.
- **Verification:** characterization, regression, contract, integration và performance tests.
- **Migration:** chuyển dữ liệu, backfill, versioning, compatibility hoặc dual-read/write.
- **Deployment:** rollout, feature flag, rollback plan, coordination giữa service/team.
- **Operational risk:** incident, latency, resource use, data inconsistency và khả năng khôi phục.
- **Opportunity cost:** công sức không dành cho feature, security, reliability hoặc mục tiêu khách hàng khác.

### 3.2. Lợi ích kỳ vọng

Lợi ích có thể gồm giảm thời gian và số file cần sửa; giảm defect, regression và incident; tăng khả năng test và thay implementation; giảm onboarding/review cost; tăng khả năng đáp ứng roadmap; giảm rủi ro bảo mật, dữ liệu hoặc compliance.

Không phải lợi ích nào cũng quy ra tiền chính xác được. Hãy dùng ước lượng có giả định và khoảng bất định, không tạo độ chính xác giả.

### 3.3. Khung so sánh thực dụng

| Yếu tố | Câu hỏi | Bằng chứng gợi ý |
| --- | --- | --- |
| Tần suất thay đổi | Module đổi bao nhiêu lần và vì lý do gì? | PR/commit 3–6 tháng, roadmap. |
| Chi phí thay đổi | Mỗi lần sửa cần bao nhiêu file, review và test? | Cycle time, PR size, review notes. |
| Defect history | Smell có liên quan incident/regression thật không? | Bug, rollback, support ticket. |
| Blast radius | Sai sót ảnh hưởng bao nhiêu user/data/system? | Dependency graph, criticality, impact analysis. |
| Testability | Có thể xác minh behavior cũ đáng tin không? | Coverage theo behavior, test reliability. |
| Refactor cost | Cần thay bao nhiêu consumer/data contract? | Spike, dependency inventory, migration plan. |
| Lifetime | Module còn tồn tại và được dùng bao lâu? | Sunset plan, product roadmap. |
| Reversibility | Có thể rollback hoặc chuyển dần không? | Feature flag, adapter, expand/contract plan. |
| Alternative | Có biện pháp rẻ hơn để giảm rủi ro không? | Tests, monitoring, boundary, documentation. |

## 4. Ước lượng rủi ro có cấu trúc

Rủi ro thường được xem xét qua **khả năng xảy ra** và **mức độ tác động**. Đây là cách xếp ưu tiên, không phải phép tính xác suất chính xác nếu thiếu dữ liệu.

### 4.1. Ma trận xác suất và tác động

| Khả năng | Tác động thấp | Tác động vừa | Tác động cao/nghiêm trọng |
| --- | --- | --- | --- |
| Thấp | Theo dõi | Ghi nhận | Xem xét biện pháp bảo vệ |
| Vừa | Theo dõi theo chu kỳ | Lập kế hoạch | Ưu tiên giảm thiểu |
| Cao | Lập kế hoạch | Ưu tiên xử lý | Xử lý khẩn cấp theo risk policy |

Không lấy “ít thay đổi” làm lý do giữ nguyên nếu hậu quả của lỗi có thể rất nghiêm trọng. Một đoạn code hiếm chạy nhưng điều khiển quyền truy cập hoặc migration dữ liệu có thể cần kiểm soát cao.

### 4.2. Phân biệt risk với certainty

“Method này có thể gây bug” là nhận định chung. “Trong ba lần thay đổi gần nhất, mỗi lần sửa điều kiện eligibility đều phải cập nhật ba bản copy; một lần đã tạo sai quyền đăng ký” là bằng chứng cụ thể hơn.

Nếu chưa có dữ liệu, ghi rõ đó là giả thuyết và tìm cách kiểm chứng: review caller, thêm logging, test, spike hoặc theo dõi lần thay đổi kế tiếp.

### 4.3. Risk exposure không phải số tuyệt đối

\[
\text{Risk score} = \text{Likelihood band} \times \text{Impact band}
\]

Ví dụ likelihood và impact mỗi loại từ 1 đến 5. Điểm 16 không có nghĩa rủi ro chính xác gấp đôi điểm 8; nó chỉ giúp xếp thứ tự trong cùng một rubric. Ghi cả mô tả band và bằng chứng, không chỉ ghi con số.

## 5. Tần suất thay đổi và thời gian còn sử dụng

Một smell thường đáng xử lý khi nằm trong vùng code liên tục thay đổi. Ngược lại, code ít đổi có thể chưa cần refactor nếu không có rủi ro lớn.

### 5.1. Hotspot quan trọng hơn số dòng đơn lẻ

Kết hợp churn, complexity, defect history, change coupling và criticality. Một method complexity cao nhưng không đổi có thể có ưu tiên thấp hơn module churn cao và nhiều defect, dù metric complexity của module đó vừa phải.

### 5.2. Sunset horizon

Nếu module sẽ bị loại bỏ sau một tháng, refactor lớn có thể không thu hồi đủ chi phí. Nhưng vẫn phải xử lý data export, security patch, audit, rollback, support và migration.

“Sắp bỏ” chỉ là rationale khi có **sunset plan đáng tin**, owner, mốc thời gian và cách xử lý nếu kế hoạch trễ. Nếu hệ thống cũ tiếp tục tồn tại thêm hai năm, quyết định phải được xem lại.

### 5.3. Code mới và code legacy

Không nên mở rộng nợ cũ khi thêm feature. Có thể giữ nguyên phần legacy nhưng đặt adapter/contract quanh nó, đồng thời viết code mới theo boundary rõ. Cách này giảm blast radius và tạo lối thoát dần.

## 6. Ví dụ 1: giữ một Long Method ít thay đổi

Giả sử LegacyCsvExporter.exportQuarterlyArchive() dài 180 dòng, có nhiều nhánh cho encoding và quoting theo format của một đối tác cũ.

Evidence:

- Chỉ chạy mỗi quý.
- Định dạng được đối tác đóng băng và có golden-file tests.
- Hệ thống thay thế đã được lên kế hoạch trong 10 tuần, có migration owner.
- Không có incident trong 18 tháng.
- Refactor dự kiến 5–7 ngày vì logic encoding phụ thuộc nhiều consumer cũ.
- Một regression có thể làm sai file lưu trữ, nhưng hiện có checksum và đối soát đầu ra.

Quyết định có thể là **giữ nguyên đến khi sunset**, với điều kiện không thêm format/feature mới vào exporter cũ nếu có thể xử lý ở hệ thống thay thế; giữ golden-file tests và checksum; chỉ định owner theo dõi job mỗi quý; ghi sunset date và trigger nếu migration chậm; không dùng ví dụ này để miễn trừ mọi Long Method khác.

Đây không phải kết luận rằng 180 dòng là tốt. Đây là quyết định rằng thay đổi cấu trúc ngay lúc này không đem lại lợi ích tương xứng với chi phí và thời gian tồn tại còn lại.

## 7. Ví dụ 2: không giữ nguyên duplicate business rule

Ba service cùng copy logic canEnroll() và đã có trường hợp trả kết quả khác nhau. Churn cao, policy tiếp tục thay đổi và sai lệch ảnh hưởng quyền đăng ký.

Trong trường hợp này, lợi ích của một owner cho policy có thể lớn hơn chi phí tách. Nếu migration rộng, triển khai theo bước: thêm characterization tests; chọn domain owner và contract; chuyển một consumer; so sánh kết quả song song nếu phù hợp; chuyển các consumer còn lại; xóa logic copy sau khi xác nhận không còn caller.

Giữ nguyên có thể vẫn là quyết định tạm thời nếu contract chưa rõ, nhưng phải có biện pháp ngăn thêm bản copy và có owner/điều kiện xem lại.

## 8. Ví dụ 3: Large Class ở module ổn định nhưng critical

Một PaymentSettlementCoordinator lớn, ít thay đổi, nhưng xử lý tiền và có side effect khó đảo ngược. Tần suất thấp không đủ để kết luận rủi ro thấp.

Trước khi refactor, đánh giá invariant về amount/currency/ledger/settlement sequence; transaction boundary và idempotency; test cho timeout sau khi provider đã nhận lệnh; audit trail và reconciliation; khả năng thay adapter mà không đổi settlement semantics.

Có thể chưa tách class ngay nếu thiếu characterization tests và rollback strategy. Nhưng phải ưu tiên **risk containment**: thêm test, audit, monitoring, hạn chế thay đổi và kế hoạch spike. Không dùng “ít đổi” làm lý do bỏ qua criticality.

## 9. Biện pháp giảm thiểu khi chưa refactor

| Biện pháp | Khi hữu ích | Giới hạn |
| --- | --- | --- |
| Characterization tests | Behavior cũ phức tạp nhưng cần bảo vệ. | Có thể ghi lại bug hiện tại; cần xác định expected behavior. |
| Contract tests | Nhiều consumer phụ thuộc API/module. | Không chứng minh mọi integration runtime. |
| Monitoring/alert | Rủi ro biểu hiện được qua metric/log. | Phát hiện sau khi xảy ra; không thay prevention. |
| Adapter/facade | Cần cô lập legacy và giữ API ổn định. | Có thể thêm indirection; phải có boundary thật. |
| Feature flag | Cần rollout dần hoặc rollback. | Flag cần owner và cleanup date. |
| Change freeze/scope limit | Module ít thay đổi và có critical risk. | Có thể làm chậm roadmap; không phù hợp dài hạn cho mọi vùng. |
| Pair review/owner approval | Kiến thức tập trung ở ít người. | Tạo bottleneck nếu không chia sẻ tri thức. |
| Runbook/documentation | Vận hành cần biết failure mode và recovery. | Không thay thế code correctness. |
| Reconciliation job | Side effect hoặc dữ liệu có thể lệch. | Cần tiêu chí đối soát và xử lý mismatch. |
| Backups/rollback plan | Migration hoặc thay đổi khó đảo ngược. | Backup phải được kiểm tra restore thực tế. |

### 9.1. Chọn mitigation tương ứng với risk

- Regression logic: characterization/contract tests.
- Provider failure: timeout, retry policy, idempotency, alert và reconciliation.
- Thiếu owner: chỉ định owner, review requirement và runbook.
- Dependency lộ rộng: thêm facade/adapter tại boundary để giới hạn consumer mới.
- Thay đổi liên tục: ưu tiên backlog refactor và ngăn thêm duplication.

Không thêm monitoring cho lỗi không có tín hiệu quan sát được; không thêm test snapshot nếu nó không kiểm tra behavior có ý nghĩa.

## 10. Giá trị lựa chọn trong tương lai (option value)

Một thay đổi nhỏ hôm nay có thể tạo đường đi an toàn hơn cho thay đổi lớn ngày mai. Ngược lại, refactor lớn có thể đóng một số lựa chọn hoặc làm tăng chi phí rollback.

Ví dụ, thêm ProgressReader facade quanh legacy repository có thể rẻ hơn việc di chuyển toàn bộ database access. Nó giúp consumer mới phụ thuộc contract, trong khi legacy implementation được thay dần khi có nhu cầu.

Đánh giá option value bằng câu hỏi: giữ nguyên có làm refactor sau này khó hơn không; có thể thêm boundary nhỏ để ngăn coupling mới không; có migration path từng bước hay phải big-bang; có thể giữ API cũ trong giai đoạn chuyển đổi không; quyết định hôm nay có khóa chặt vendor/schema không?

Đôi khi **không refactor toàn bộ nhưng tạo một seam nhỏ** là lựa chọn tốt nhất. Đừng coi các phương án chỉ có “sửa tất cả” hoặc “không làm gì”.

## 11. Nợ kỹ thuật và chi phí mang theo

Nợ kỹ thuật là chi phí tương lai phát sinh từ một lựa chọn thiết kế/triển khai. Một số nợ được chấp nhận có chủ đích để giao giá trị sớm; một số tích lũy do thiếu thời gian hoặc không nhận ra.

### 11.1. Principal và interest

- **Principal:** công sức cần để sửa hoặc loại bỏ vấn đề gốc.
- **Interest:** chi phí phát sinh mỗi lần làm việc quanh vấn đề: thêm test, workaround, review, incident, onboarding và phối hợp.

Một module có principal lớn nhưng gần như không có interest có thể được giữ lâu. Một duplicate rule nhỏ có principal thấp nhưng tạo defect mỗi tháng có thể đáng xử lý ngay.

### 11.2. Không phải mọi compromise đều là debt cần trả ngay

Một quyết định đơn giản hóa có thể hợp lý nếu nhu cầu chưa tồn tại và abstraction tương lai chưa rõ. Chỉ nên ghi là debt khi có **chi phí/rủi ro cụ thể** hoặc cam kết cần xử lý. Không tạo backlog vô hạn cho mọi chỗ code chưa hoàn hảo.

### 11.3. Debt cần owner

Không có owner thì không ai theo dõi interest, trigger hay kế hoạch trả. Owner có thể là team/module owner, không nhất thiết một cá nhân; cần rõ ai cập nhật quyết định.

## 12. Xếp ưu tiên giữa refactor và công việc khác

Refactor cạnh tranh với feature, reliability, security, compliance và vận hành. Xếp ưu tiên theo tác động và thời điểm, không theo mức khó chịu khi đọc code.

### 12.1. Một rubric đơn giản

Chấm từng yếu tố theo thang 1–5 và ghi bằng chứng:

| Yếu tố | Điểm cao có nghĩa |
| --- | --- |
| Change frequency | Vùng code thường xuyên thay đổi. |
| Defect/incident impact | Lỗi có hậu quả lớn hoặc lặp lại. |
| Blast radius | Nhiều consumer/data/system bị ảnh hưởng. |
| Strategic relevance | Nằm trên roadmap hoặc capability quan trọng. |
| Cost of delay | Trì hoãn làm chi phí/rủi ro tăng nhanh. |
| Refactor feasibility | Có test, boundary và rollout path rõ. |

Không cộng điểm cơ học nếu các yếu tố tương quan. Một security risk nghiêm trọng có thể phải xử lý theo policy bất kể tổng điểm thấp.

### 12.2. So sánh với feature

Hỏi feature có phụ thuộc module có smell không; refactor trước có giảm chi phí feature không; có thể làm refactor tối thiểu cùng feature không; trì hoãn có thể giới hạn phạm vi feature không; có deadline compliance/security bắt buộc không?

Có thể áp dụng nguyên tắc **boy scout** có giới hạn: cải thiện phần liên quan trực tiếp khi đang sửa, nhưng không mở rộng PR thành đại tu ngoài phạm vi và thiếu test.

### 12.3. Không ưu tiên theo LOC hoặc số warning

Module 2.000 dòng có thể ít thay đổi và được bao phủ tốt; module 80 dòng có thể chứa quyết định quyền truy cập quan trọng và bị sửa liên tục. Ưu tiên theo rủi ro/chi phí thực tế.

## 13. Khi nào quyết định giữ nguyên không còn hợp lý?

Ghi trigger cụ thể để quyết định không bị quên:

- Churn vượt mức đã thống nhất trong một chu kỳ.
- Có incident/defect liên quan đến smell.
- Thêm consumer hoặc feature khiến blast radius tăng.
- Bắt đầu migration/deprecation hoặc sunset bị trễ.
- Chi phí workaround/review vượt ước lượng ban đầu.
- Team owner thay đổi hoặc người duy nhất hiểu code rời dự án.
- Test không còn bảo vệ invariant sau thay đổi.
- Dependency/vendor hết hỗ trợ hoặc có security advisory.
- Volume/load thay đổi làm performance risk tăng.
- Có thay đổi roadmap khiến refactor trở nên rẻ hơn.

Trigger nên đo được hoặc có sự kiện rõ ràng. “Xem lại khi có thời gian” không phải trigger đủ tốt.

## 14. Ghi quyết định kỹ thuật

Một decision record ngắn giúp người sau biết đây là lựa chọn có chủ đích hay vấn đề bị bỏ quên.

~~~text
Decision: KEEP_AS_IS | DEFER | REFACTOR_NOW
Date:
Module / smell:
Context and affected callers:
Evidence:
Options considered:
Estimated refactor cost:
Expected benefit:
Likelihood and impact:
Decision rationale:
Mitigations:
Owner:
Review date:
Revisit triggers:
Related issue / PR:
~~~

### 14.1. Ví dụ decision record

~~~text
Decision: KEEP_AS_IS_UNTIL_SUNSET
Module: LegacyCsvExporter
Smell: Long Method / conditional formatting
Context: Quarterly archive export; replacement migration scheduled in 10 weeks.
Evidence: Stable format, golden-file tests, no incidents in 18 months.
Options: Refactor now (estimated 5-7 days); keep with safeguards; accelerate replacement.
Rationale: Refactor cost is unlikely to be recovered before planned retirement.
Mitigations: Keep golden-file tests and checksum; restrict new formats; monitor quarterly job.
Owner: Data Platform
Review date: Before next archive run
Triggers: Migration slips beyond 10 weeks, output mismatch, new format request.
~~~

Ví dụ dùng thông tin giả định để minh họa cách ghi. Trong dự án thực, dùng mốc và evidence đã được xác nhận.

## 15. Những quyết định sai thường gặp

### 15.1. “Code chạy nên không cần sửa”

Chạy đúng hôm nay không chứng minh chi phí thay đổi thấp hoặc behavior được bảo vệ. Xem churn, defect history, tests và criticality.

### 15.2. “Không ai chạm vào nên không có rủi ro”

Code ít đổi vẫn có thể chứa security/data risk nghiêm trọng. Tần suất là một yếu tố, không phải toàn bộ quyết định.

### 15.3. “Sắp rewrite nên không cần test”

Rewrite có thể trễ hoặc không thay thế hết consumer. Test hiện tại giúp xác định behavior cần giữ trong migration và phát hiện regression trước sunset.

### 15.4. “Refactor luôn có lợi dài hạn”

Lợi ích dài hạn phụ thuộc thời gian hệ thống tồn tại, số lần thay đổi, khả năng thu hồi chi phí và rủi ro mới do migration. Không phải mọi abstraction đều sinh lợi.

### 15.5. “Tốn công nên để đó”

Chi phí cao cần được so với risk exposure. Nếu smell làm sai permission, tiền hoặc dữ liệu, phải tìm mitigation hoặc phương án thay thế có mức an toàn phù hợp.

### 15.6. “Đã ghi debt nên xong”

Ticket không tự giảm interest. Cần owner, review trigger, mitigation và theo dõi xem chi phí thực có tăng không.

## 16. Tình huống đối chiếu

### A — Long Method ở exporter sắp sunset

Exporter dài, format đóng băng, có golden tests và replacement sắp hoàn tất. Có thể giữ đến sunset, giới hạn thay đổi và theo dõi job.

### B — Long Method trên luồng thanh toán

Method ít đổi nhưng thực hiện charge, ghi ledger và cập nhật booking; failure có thể tạo lệch tiền. Không kết luận giữ chỉ vì churn thấp. Ưu tiên characterization tests, idempotency và failure analysis.

### C — Duplicate policy ít dòng nhưng hay đổi

Ba bản copy eligibility rule bị lệch sau các PR gần đây. Ưu tiên một owner chung vì interest và defect risk cao.

### D — Large Class ổn định, không critical

Class chứa nhiều helper báo cáo nội bộ, ít consumer và không có defect history. Có thể ghi nhận, theo dõi churn và chờ thay đổi liên quan thay vì tách ngay.

### E — Large Class sở hữu dữ liệu nhạy cảm

Class ít method nhưng quản lý permission, audit và export dữ liệu cá nhân. Criticality cao; xem xét access boundary và audit ngay cả khi refactor lớn được trì hoãn.

### F — Refactor cần migration dữ liệu

Tách module đòi đổi schema và backfill trên dữ liệu lớn. Có thể chia thành expand/contract migration, adapter compatibility và rollout từng phần; nếu không đủ rollback, trì hoãn có kiểm soát.

### G — Module phụ thuộc một vendor sắp hết hỗ trợ

Refactor boundary có thể tránh vendor lock-in. Trigger là ngày hết hỗ trợ/security advisory; lợi ích có thể tăng nhanh gần mốc đó.

### H — Chỉ số complexity cao nhưng test tốt

Parser có branch theo grammar ổn định, test đầy đủ và ít thay đổi. Có thể giữ, ghi rationale và theo dõi khi grammar mở rộng.

### I — Test yếu nhưng refactor quá rủi ro

Không có characterization tests cho logic legacy. Bước đầu có thể thêm test theo output/contract và quan sát behavior trước khi thay cấu trúc.

### J — Roadmap feature phụ thuộc smell

Feature mới phải sửa cùng class ở nhiều điểm. Có thể thực hiện refactor tối thiểu trước/đồng thời để giảm chi phí feature, nhưng giới hạn scope và có test.

### K — Sunset bị trì hoãn

Hệ thống dự kiến bỏ sau 10 tuần nhưng đã trễ 6 tháng. Rationale giữ nguyên mất hiệu lực; xem lại chi phí interest và refactor từng phần.

### L — Không có incident nhưng blast radius cao

Một policy quyền truy cập chưa từng lỗi nhưng được dùng bởi nhiều service. Dùng threat/risk analysis và contract tests; không chờ incident đầu tiên.

### M — Refactor khó rollback

Thay đổi đồng thời API, schema và consumer. Cân nhắc seam/adapter và expand-contract để tạo đường rollback; nếu không thể bảo vệ dữ liệu, chia nhỏ rollout.

### N — Owner duy nhất sắp rời team

Code ít đổi nhưng kiến thức tập trung. Có thể ưu tiên documentation, pairing, runbook và test trước; sau đó đánh giá refactor.

### O — Smell không gây chi phí quan sát được

Code có cấu trúc chưa đẹp nhưng thay đổi nhanh, test dễ và không tạo defect. Ghi nhận nhẹ hoặc không tạo debt item nếu chưa có rủi ro cụ thể.

### P — Feature flag giữ migration an toàn

Refactor có thể rollout từng nhóm consumer và rollback. Reversibility cao làm chi phí/rủi ro thấp hơn; có thể tăng ưu tiên.

### Q — Nợ kỹ thuật có interest tăng

Mỗi thay đổi cần workaround và review thêm một ngày. Dù principal lớn, interest tích lũy có thể làm refactor đáng làm sớm.

### R — Security fix bị cạnh tranh với refactor

Một smell không ảnh hưởng security nhưng security patch có deadline. Ưu tiên nghĩa vụ security; ghi lại refactor và trigger sau khi patch ổn định.

## 17. Bài tập tự kiểm tra

### Bài 1 — Code xấu nhưng ít thay đổi

Exporter dài, chỉ chạy mỗi quý, có golden tests và sắp sunset. **Gợi ý:** Có thể giữ có chủ đích; cần owner, safeguards và trigger nếu sunset trễ.

### Bài 2 — Code ngắn nhưng critical

Một policy quyền truy cập 20 dòng có nhiều bản copy. **Gợi ý:** Ưu tiên theo blast radius/defect impact, không theo LOC.

### Bài 3 — Refactor tốn nhiều ngày

Migration cần đổi schema và nhiều consumer. **Gợi ý:** So sánh cost/benefit, xem expand-contract, adapter và rollout từng bước; chi phí cao không tự động có nghĩa giữ mãi.

### Bài 4 — Không có test

Module legacy khó refactor vì không biết behavior. **Gợi ý:** Bắt đầu bằng characterization tests và quan sát, không đại tu ngay.

### Bài 5 — Nợ có interest thấp

Module không đổi và không có defect nhưng cấu trúc không đẹp. **Gợi ý:** Có thể chưa tạo debt item nếu chưa có cost/risk cụ thể; theo dõi khi context thay đổi.

### Bài 6 — Nợ có interest cao

Mỗi lần đổi policy phải sửa bốn bản copy và review thêm nhiều ngày. **Gợi ý:** Chi phí lặp lại có thể vượt principal của refactor; ưu tiên owner chung.

### Bài 7 — Sunset không chắc chắn

Kế hoạch bỏ hệ thống không có ngày, owner hoặc migration progress. **Gợi ý:** Không dùng “sắp bỏ” làm rationale; cần xác nhận sunset plan hoặc đánh giá lại.

### Bài 8 — Chấp nhận risk

Team giữ parser complexity cao nhưng test mọi grammar variant. **Gợi ý:** Ghi accepted risk, evidence, owner và trigger khi grammar thay đổi.

### Bài 9 — Chưa có incident

Module có blast radius lớn nhưng chưa lỗi. **Gợi ý:** Xác suất lịch sử thấp không xóa impact; đánh giá threat, criticality và mitigation.

### Bài 10 — Feature sắp đến

Feature mới cần thay đổi module có smell. **Gợi ý:** So sánh refactor trước/đồng thời với workaround; giới hạn phạm vi và test behavior.

### Bài 11 — Owner rời team

Code ổn định nhưng chỉ một người hiểu. **Gợi ý:** Chuyển giao kiến thức, runbook, tests và ownership; xem lại cấu trúc nếu dependency cá nhân vẫn cao.

### Bài 12 — Metric giảm

Complexity giảm sau khi chia method nhưng defect tăng. **Gợi ý:** Metric không đại diện behavior; xem semantics, tests và root cause.

### Bài 13 — Không thể rollback

Refactor thay API/schema cùng lúc. **Gợi ý:** Tạo compatibility layer, expand-contract hoặc chia rollout; nếu không bảo vệ dữ liệu, trì hoãn và giảm thiểu.

### Bài 14 — Feature flag

Có thể chuyển consumer theo nhóm và rollback. **Gợi ý:** Reversibility tăng, có thể làm refactor an toàn hơn; flag cần owner và cleanup date.

### Bài 15 — Chỉ có cảnh báo analyzer

Tool báo Large Class nhưng không có evidence về nhiều lý do thay đổi. **Gợi ý:** Cần đọc cohesion, callers, churn và invariants trước khi quyết định.

### Bài 16 — Ticket debt vô chủ

Debt item tồn tại hai năm không ai xem lại. **Gợi ý:** Gán owner, review date, trigger hoặc đóng nếu không còn risk/cost thực tế.

### Bài 17 — Security deadline

Refactor có lợi nhưng security patch phải phát hành ngay. **Gợi ý:** Ưu tiên security obligation, tránh mở rộng patch; ghi decision và lịch xem lại refactor.

### Bài 18 — Lợi ích dài hạn không rõ

Team muốn tạo abstraction tổng quát cho biến thể có thể xuất hiện. **Gợi ý:** Không refactor speculative; chờ consumer/requirement thật hoặc tạo seam nhỏ có giá trị hiện tại.

## 18. Mẫu decision record và checklist

| Trường | Nội dung cần ghi |
| --- | --- |
| **Smell/module** | Finding, vị trí và phạm vi ảnh hưởng. |
| **Evidence** | Churn, PR, incident, callers, tests, metric và roadmap. |
| **Options** | Refactor ngay, tách từng phần, giữ nguyên, mitigation khác. |
| **Cost** | Implementation, verification, migration, deployment, opportunity cost. |
| **Benefit** | Giảm change cost, defect, coupling hoặc risk nào? |
| **Risk** | Likelihood, impact, blast radius và uncertainty. |
| **Decision** | Keep, defer, refactor now; rationale cụ thể. |
| **Mitigation** | Tests, monitoring, adapter, scope limit, runbook. |
| **Owner** | Team/cá nhân chịu trách nhiệm theo dõi. |
| **Review date** | Ngày xem lại. |
| **Trigger** | Sự kiện/metric khiến quyết định phải mở lại. |
| **Related work** | Issue, PR, ADR, migration hoặc sunset plan. |

### 18.1. Checklist trước khi giữ nguyên

- [ ] Smell và caller/context đã được xác minh?
- [ ] Đã phân biệt metric signal với risk thực tế?
- [ ] Đã ước lượng cost sửa, test, migration và rollout?
- [ ] Đã đánh giá likelihood, impact, criticality và blast radius?
- [ ] Đã xem churn, defect history và thời gian còn sử dụng?
- [ ] Đã so sánh phương án refactor từng phần và mitigation rẻ hơn?
- [ ] Có test/monitoring/boundary bảo vệ rủi ro phù hợp?
- [ ] Có owner, review date và trigger đo được?
- [ ] Sunset/roadmap assumption có evidence và người chịu trách nhiệm?
- [ ] Có kế hoạch xem lại nếu chi phí/risk thay đổi?

## 19. Ghi nhớ

- **Smell là tín hiệu, không phải lệnh refactor.** Quyết định phụ thuộc ngữ cảnh, chi phí và rủi ro.
- **So sánh toàn bộ chi phí:** discovery, implementation, tests, migration, deployment, operational risk và opportunity cost.
- **Đánh giá lợi ích kỳ vọng:** change frequency, defect history, blast radius, criticality, roadmap và thời gian còn sử dụng.
- **Giữ nguyên có chủ đích khác với bỏ qua.** Cần evidence, rationale, mitigation, owner, review date và trigger.
- **Tần suất thấp không xóa criticality.** Code quyền truy cập, tiền hoặc dữ liệu vẫn có thể cần kiểm soát cao dù ít thay đổi.
- **Dùng mitigation khi chưa refactor:** characterization/contract tests, monitoring, adapter, runbook, change limit và reconciliation.
- **Tạo đường lựa chọn tương lai:** seam nhỏ, compatibility layer và rollout từng bước có thể tốt hơn đại tu hoặc không làm gì.
- **Theo dõi technical debt interest.** Chi phí workaround, review và defect lặp lại có thể khiến quyết định giữ nguyên mất hiệu lực.
- **Xem lại khi bối cảnh đổi:** incident, churn, roadmap, sunset delay, owner hoặc dependency thay đổi.

Trước khi giữ nguyên một code smell, hãy hỏi: **“Nếu không sửa, chi phí/rủi ro nào thực sự phát sinh và ai sẽ nhận?”, “Có biện pháp nào rẻ hơn để kiểm soát rủi ro?”, “Sự kiện nào khiến quyết định này không còn đúng?”**. Khi có câu trả lời và được ghi nhận, giữ nguyên có thể là lựa chọn kỹ thuật có trách nhiệm; khi không có bằng chứng, owner hoặc trigger, đó chỉ là nợ bị bỏ quên.
