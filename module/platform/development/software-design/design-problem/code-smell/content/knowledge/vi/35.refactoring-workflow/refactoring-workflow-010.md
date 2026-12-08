# Ghi nhận kết quả và điều kiện dừng của lần tái cấu trúc

> **Chương:** Quy trình tái cấu trúc  
> **Trọng tâm:** Một lần refactor chỉ hoàn tất khi team xác minh được hành vi cần giữ vẫn đúng, mục tiêu cấu trúc đã đạt ở mức cần thiết và rủi ro còn lại được ghi nhận. Bài học hướng dẫn xác định acceptance criteria trước khi sửa, thu thập bằng chứng trước/sau, kiểm tra test và metric, ghi lại thay đổi cùng tác động, đặt điều kiện dừng, và quyết định tiếp tục, rollback hay chấp nhận phần việc còn lại. Mục tiêu là kết thúc refactor bằng một quyết định có thể kiểm tra và bàn giao, không kéo dài vô hạn chỉ để làm code “đẹp hơn”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa kết quả mong đợi của một lần refactor bằng **behavioral invariants**, mục tiêu cấu trúc và tiêu chí chấp nhận.
2. Ghi nhận trạng thái trước thay đổi để có cơ sở so sánh sau refactor.
3. Xác minh bằng test, review dependency/call sites, metric phù hợp và bằng chứng vận hành.
4. Phân biệt **hoàn thành mục tiêu**, **đạt một phần**, **chưa đạt** và **phát hiện vấn đề ngoài phạm vi**.
5. Đặt điều kiện dừng dựa trên mục tiêu, rủi ro, chi phí, phạm vi và lợi ích biên.
6. Chọn tiếp tục, dừng có chủ đích, rollback hoặc tạo follow-up có owner.
7. Viết refactoring record ngắn gọn để người khác hiểu điều đã đổi, bằng chứng, trade-off và residual risk.

## 1. Vì sao cần ghi nhận kết quả và điều kiện dừng?

Refactor thay đổi cấu trúc code để dễ hiểu, dễ kiểm thử hoặc dễ thay đổi hơn trong khi giữ hành vi được yêu cầu. Nếu chỉ nhìn diff và thấy class/method đã được tách, team chưa biết mục tiêu có thực sự đạt hay không.

Một lần refactor có thể:

- Giữ đúng happy path nhưng làm mất một error path ít gặp.
- Giảm LOC nhưng tăng số dependency và indirection.
- Tách class thành nhiều file nhưng business rule vẫn bị copy ở các consumer.
- Làm unit test dễ hơn nhưng integration behavior thay đổi.
- Đạt mục tiêu ban đầu nhưng phát hiện thêm vấn đề khác vượt scope.
- Không thể hoàn thành an toàn vì thiếu test, contract hoặc migration plan.

Vì vậy, trước khi bắt đầu cần xác định **điều gì sẽ chứng minh công việc đã đạt**, và khi nào nên dừng. Nếu không có tiêu chí, refactor dễ kéo dài theo cảm giác hoặc dừng quá sớm khi code chỉ vừa qua compile.

## 2. Định nghĩa kết quả trước khi sửa

Một mục tiêu refactor tốt nói rõ cả behavior lẫn cấu trúc cần cải thiện.

### 2.1. Behavioral invariants

Behavioral invariant là điều phải tiếp tục đúng sau refactor, ví dụ:

- Cùng input hợp lệ cho cùng kết quả nghiệp vụ.
- Validation, authorization và error mapping giữ semantics.
- Thứ tự side effect không đổi nếu contract yêu cầu.
- Transaction, idempotency và consistency không bị suy yếu.
- API công khai giữ compatibility đã cam kết.
- Logging/audit cần thiết vẫn được ghi.

Không phải mọi implementation detail cần giữ. Hãy xác định rõ điều gì là contract và điều gì được phép thay đổi.

### 2.2. Structural outcomes

Mục tiêu cấu trúc cần cụ thể, chẳng hạn:

- Calculation policy có owner riêng, không đọc trực tiếp ORM model.
- Consumer phụ thuộc một interface theo capability thay vì repository concrete.
- Duplicate eligibility rule được gom về một nguồn có contract rõ.
- Method orchestration không còn chứa serialization và provider-specific retry.
- Dependency direction không có cycle qua các module liên quan.

Tránh tiêu chí mơ hồ như “code sạch hơn”, “kiến trúc đẹp hơn” hoặc “giảm complexity” nếu không nói rõ vùng nào và vì sao.

### 2.3. Acceptance criteria mẫu

| Nhóm | Tiêu chí có thể kiểm chứng |
| --- | --- |
| Behavior | Characterization tests cho các input/error cases trước refactor đều pass. |
| Contract | Public API và error codes không đổi ngoài thay đổi đã được phê duyệt. |
| Responsibility | Calculation được sở hữu bởi CompletionRateCalculator; persistence nằm trong adapter. |
| Dependency | Core không import ORM/provider package; không có cycle mới trong scope. |
| Tests | Unit/contract/integration tests liên quan pass. |
| Maintainability | Thay đổi KPI mẫu chỉ cần sửa policy và test của policy. |
| Operations | Log/audit/metrics quan trọng vẫn có và có correlation. |
| Scope | Không mở rộng sang module không liên quan nếu chưa có quyết định mới. |

Tiêu chí phải phù hợp với mục tiêu thực tế. Không phải lần refactor nào cũng cần metric performance hoặc deployment check.

## 3. Ghi nhận baseline trước refactor

Không thể đánh giá “tốt hơn” nếu không biết trạng thái ban đầu.

### 3.1. Baseline kỹ thuật

Ghi lại những gì có ích cho mục tiêu:

- File, class, method và consumer nằm trong scope.
- Call graph hoặc dependency direction liên quan.
- Test hiện có, test thiếu và test flaky.
- Complexity/duplication/churn nếu đây là lý do refactor.
- Public API, schema, event contract hoặc persistence behavior.
- Build/test commands và kết quả trước thay đổi.

Không cần thu thập mọi metric của repository. Chọn bằng chứng có thể dùng để trả lời acceptance criteria.

### 3.2. Baseline behavior

Characterization tests ghi lại output và side effect hiện tại. Với legacy code, chúng giúp nhận ra behavior thực tế trước khi di chuyển logic.

Tuy nhiên, test hiện tại có thể đang ghi lại bug. Đánh dấu trường hợp nào là expected behavior, trường hợp nào là bug đã biết cần xử lý riêng. Không vô tình biến bug thành contract chỉ vì snapshot đang lưu nó.

### 3.3. Baseline rủi ro

Ghi nhận các rủi ro đã biết: thiếu test ở nhánh hiếm, dependency ngoài chưa có contract, migration chưa reversible, concurrency assumptions hoặc data quality. Sau refactor cần biết rủi ro nào đã giảm và rủi ro nào vẫn còn.

## 4. Ví dụ xuyên suốt: refactor luồng báo cáo học tập

Giả sử ReportModule đang đọc dữ liệu tiến độ, tính completion rate, tạo CSV và gửi email. Mục tiêu refactor là tách policy calculation khỏi persistence/export/notification.

### 4.1. Mục tiêu và phạm vi

- Giữ nguyên công thức completion rate và rounding.
- Giữ behavior khi không có lesson required.
- Giữ error semantics cho course not found và data source unavailable.
- Đưa calculation vào một module thuần có thể test độc lập.
- Đưa database/provider details ra adapter.
- Không thay public HTTP response schema trong lần này.

### 4.2. Tiêu chí chấp nhận

1. Characterization tests trước refactor tiếp tục pass.
2. Unit tests của calculator cover empty/normal/boundary input.
3. Integration tests xác nhận repository mapping và email adapter contract.
4. Core không import database driver hoặc mail SDK.
5. Không có duplicate formula ở consumer trong scope.
6. API response, error code và audit event giữ semantics.

### 4.3. Bằng chứng baseline

| Bằng chứng | Trước refactor |
| --- | --- |
| Calculation owner | Nằm trong ReportModule.build(). |
| Persistence coupling | Module giữ concrete repository. |
| Notification | Gọi mail gateway trực tiếp. |
| Tests | Một integration test tổng thể; chưa có calculator unit test. |
| Public API | Response schema CourseProgressReport được hai consumer dùng. |
| Known risk | Error mapping của timeout và not-found chưa được test riêng. |

Các số liệu này là giả định minh họa; trong dự án thật, ghi dữ liệu đo được.

## 5. Kiểm chứng sau refactor theo nhiều lớp

Một lệnh test xanh không tự chứng minh mọi acceptance criteria đã đạt. Dùng các lớp kiểm chứng phù hợp.

### 5.1. Kiểm chứng behavior

- Chạy characterization/regression tests.
- So sánh output với baseline cho input đại diện và boundary cases.
- Kiểm tra error path, authorization và validation.
- Kiểm tra thứ tự side effect và transaction behavior nếu có.
- Kiểm tra idempotency/retry nếu refactor chạm control flow.

### 5.2. Kiểm chứng cấu trúc

- Xem dependency graph/import direction trong scope.
- Tìm concrete infrastructure types rò vào core.
- Kiểm tra duplicate rule còn lại ở consumer liên quan.
- Xem class/module mới có responsibility và contract rõ không.
- Kiểm tra abstraction mới có consumer thật hay chỉ forward.

### 5.3. Kiểm chứng khả năng bảo trì

Chọn một thay đổi đại diện và xem sau refactor cần chạm vào đâu. Ví dụ: đổi rounding policy có cần sửa serializer hoặc email adapter không? Nếu vẫn phải sửa nhiều vùng không liên quan, mục tiêu boundary chưa đạt.

Không đo maintainability chỉ bằng số file, LOC hoặc method count. Một cấu trúc có nhiều file hơn vẫn có thể tốt hơn nếu responsibility và dependency rõ.

### 5.4. Kiểm chứng vận hành khi cần

Nếu refactor ảnh hưởng runtime boundary, kiểm tra logs, metrics, traces, latency, error rate, resource usage và rollout behavior. Với thay đổi nội bộ thuần, có thể không cần production observation riêng.

## 6. So sánh trước và sau

| Tiêu chí | Trước | Sau | Kết luận |
| --- | --- | --- | --- |
| Calculation ownership | Trong ReportModule. | CompletionRateCalculator. | Đạt nếu consumer gọi policy qua contract. |
| Persistence dependency | Concrete repository trong module. | ProgressReader port và SQL adapter. | Đạt nếu core không import driver. |
| Formula duplication | Một số consumer có bản copy. | Một policy owner. | Đạt sau khi xác nhận không còn caller dùng bản cũ. |
| Behavior tests | Integration test tổng thể. | Unit + contract + integration. | Đạt nếu các nhánh đã nêu được cover. |
| Public response | Schema cũ. | Schema cũ. | Không đổi theo scope. |
| Error semantics | Một số lỗi chưa test riêng. | Typed mapping và tests. | Chỉ đạt khi cause/retryability đúng contract. |

Không ghi “giảm complexity 30%” nếu không có phép đo cùng tool/version/scope. Nếu metric được dùng, ghi công cụ, phiên bản, đơn vị và vùng đo.

## 7. Phân loại kết quả

Không phải mọi lần refactor đều kết thúc bằng PASS toàn bộ.

| Trạng thái | Khi nào dùng | Hành động tiếp theo |
| --- | --- | --- |
| **Completed** | Acceptance criteria trong scope đều đạt và rủi ro còn lại được chấp nhận. | Ghi kết quả, review và đóng work item. |
| **Partially completed** | Một số mục đạt, một số mục chưa đạt nhưng có thể tách độc lập. | Ghi phần còn lại, owner và follow-up. |
| **Blocked** | Thiếu prerequisite như test, quyền, contract hoặc môi trường. | Ghi blocker và điều kiện để tiếp tục. |
| **Rolled back** | Thay đổi tạo regression/risk không thể chấp nhận. | Khôi phục trạng thái an toàn, giữ evidence và tạo phương án khác. |
| **Stopped by decision** | Lợi ích biên thấp hơn chi phí/rủi ro hoặc scope đã đổi. | Ghi rationale, mitigation và revisit trigger. |

Đừng đánh dấu Completed chỉ vì PR đã merge. Cần kiểm tra kết quả thực tế và các tiêu chí đã cam kết.

## 8. Điều kiện dừng: dừng khi nào là đủ?

Refactor có thể tiếp tục vô hạn nếu mục tiêu là “làm mọi thứ sạch hơn”. Hãy đặt điều kiện dừng trước và xem lại khi có bằng chứng mới.

### 8.1. Dừng khi acceptance criteria đã đạt

Nếu behavior được bảo vệ, cấu trúc mục tiêu đã rõ, test phù hợp pass và không có regression mới, có thể dừng dù còn các cơ hội cải thiện khác ngoài scope.

### 8.2. Dừng khi lợi ích biên thấp

Một vòng Extract Method nữa có thể chỉ đổi tên và thêm indirection mà không làm responsibility rõ hơn. Nếu lợi ích thêm không đáng kể, dừng.

### 8.3. Dừng khi rủi ro tăng vượt khả năng kiểm soát

Nếu cần đổi API, schema và nhiều consumer nhưng thiếu migration plan hoặc rollback, không tiếp tục chỉ để hoàn thành sơ đồ mong muốn. Có thể dừng ở seam an toàn và lập kế hoạch riêng.

### 8.4. Dừng khi phát hiện scope mới

Nếu refactor một module làm lộ vấn đề ở payment, authentication hoặc data migration ngoài phạm vi, ghi issue riêng. Chỉ mở rộng lần hiện tại khi owner đánh giá và chấp nhận tác động.

### 8.5. Dừng khi bằng chứng không đủ

Nếu không có test tin cậy và không hiểu behavior, tạm dừng structural changes, tạo characterization tests hoặc spike để giảm bất định.

## 9. Quyết định tiếp tục, rollback hay giữ trạng thái một phần

### 9.1. Tiếp tục

Tiếp tục khi còn acceptance criterion chưa đạt, bước kế tiếp có scope rõ, có cách kiểm chứng và rủi ro nằm trong giới hạn đã thống nhất.

### 9.2. Rollback

Rollback khi có regression ảnh hưởng contract, data integrity, security hoặc vận hành và chưa có cách khắc phục an toàn trong scope. Giữ lại test/reproduction evidence để không lặp lại lỗi.

Rollback cần tính đến migration và side effects. Revert code không tự đảo ngược dữ liệu đã ghi hoặc message đã gửi. Có thể cần forward fix, compensation hoặc restore plan đã được kiểm chứng.

### 9.3. Giữ trạng thái một phần

Có thể giữ một bước refactor độc lập đã an toàn và dừng phần còn lại nếu dependency/contract cho phép. Ghi rõ module nào đã chuyển, module nào còn legacy, adapter nào đang duy trì compatibility và ai sở hữu bước tiếp.

Không để hai implementation cùng hoạt động mà không có routing/ownership rõ ràng.

## 10. Residual risk và follow-up

Sau refactor, có thể còn rủi ro:

- Test không cover một nhánh hiếm.
- Một consumer ngoài repository vẫn dùng API cũ.
- Adapter compatibility chỉ là giải pháp tạm.
- Metric chưa đủ dữ liệu sau rollout.
- Một duplicate rule ở module khác chưa nằm trong scope.
- Migration chưa hoàn tất hoặc cần theo dõi consistency.

Residual risk phải có mô tả, impact, owner và trigger. Không cần mở issue cho mọi khả năng tưởng tượng; chỉ ghi những rủi ro có căn cứ và cần người theo dõi.

### 10.1. Phân biệt residual risk với scope creep

Residual risk là vấn đề còn lại có liên quan tới quyết định vừa thực hiện. Scope creep là mở rộng mục tiêu sang vấn đề mới không cần thiết để xác minh kết quả hiện tại. Ghi nhận cả hai, nhưng chỉ đưa phần thực sự cần thiết vào lần refactor này.

## 11. Ví dụ: khi test pass nhưng mục tiêu chưa đạt

Giả sử team tách CompletionRateCalculator ra khỏi ReportModule, tất cả unit tests pass. Tuy nhiên, dashboard vẫn tự tính một công thức gần giống và email service vẫn làm rounding riêng.

Kết luận không thể là “duplicate policy đã được loại bỏ”. Test calculator chứng minh calculator hoạt động; nó không chứng minh mọi consumer đã dùng calculator.

Việc cần làm:

1. Tìm callers và bản copy bằng code search/dependency graph.
2. Xác minh hai công thức có cùng semantics hay không.
3. Nếu cùng policy, chuyển consumer theo từng bước.
4. Nếu khác semantics, đặt tên/owner riêng và ghi rationale.
5. Chạy contract tests ở từng consumer.

Điều kiện dừng là tất cả consumer trong scope đã phụ thuộc đúng policy owner hoặc khác biệt đã được giải thích, không phải chỉ calculator có unit tests.

## 12. Ví dụ: metric tốt hơn nhưng behavior regression

Một method được chia thành bốn function nhỏ, complexity của method chính giảm. Tuy nhiên, một function mới bỏ qua authorization check khi được gọi trực tiếp từ background job.

Metric cấu trúc đã cải thiện nhưng behavioral invariant bị phá. Kết quả là **chưa đạt**; cần khôi phục authorization semantics, bổ sung test cho mọi entry point và đánh giá lại boundary.

Không dùng metric đẹp để bù cho regression behavior.

## 13. Ví dụ: dừng có chủ đích sau một seam nhỏ

Legacy repository có nhiều caller và chưa có characterization tests. Team thêm ProgressReader facade, chuyển consumer mới sang facade, nhưng chưa di chuyển storage implementation.

Nếu mục tiêu lần này là ngăn coupling mới và tạo seam để migration sau, có thể dừng khi:

- Consumer mới chỉ import ProgressReader.
- Không phát sinh import ORM mới ngoài adapter.
- Contract tests xác nhận semantics.
- Legacy callers được liệt kê và có owner.
- Follow-up migration có trigger/roadmap rõ.

Đây là một kết quả có giới hạn nhưng hoàn chỉnh theo scope. Không tuyên bố đã loại bỏ toàn bộ legacy coupling.

## 14. Ghi nhận thay đổi và bằng chứng

Một refactoring record có thể nằm trong PR description, issue hoặc engineering decision log theo convention của team.

~~~text
Refactoring:
Problem / smell:
Scope and callers:
Behavioral invariants:
Structural outcomes:
Baseline evidence:
Changes made:
Tests and commands:
Before/after comparison:
Acceptance criteria:
Result: COMPLETED | PARTIAL | BLOCKED | ROLLED_BACK | STOPPED
Residual risks:
Follow-up owner and issue:
Stop/rollback rationale:
Review date / trigger:
~~~

### 14.1. Ghi test evidence có thể tái lập

Nên ghi command, environment cần thiết và kết quả tóm tắt. Ví dụ:

~~~text
Command: pnpm test --filter report-domain
Result: PASS (24 tests)
Command: pnpm test --filter report-adapters
Result: PASS (11 tests)
Command: pnpm lint
Result: PASS
Scope: report domain and adapter packages
Not run: full end-to-end suite (external mail sandbox unavailable)
~~~

Các command/số lượng trên chỉ là ví dụ. Không ghi một test là PASS nếu chưa thực sự chạy; nêu rõ test nào chưa chạy và vì sao.

## 15. Checklist review kết quả

### Behavior

- [ ] Các invariant và public contract trong scope vẫn đúng?
- [ ] Happy path, boundary case và error path quan trọng có test?
- [ ] Authorization, transaction, side effect và idempotency giữ semantics?
- [ ] Không có behavior thay đổi ngoài ý muốn?

### Structure

- [ ] Responsibility/ownership mục tiêu đã rõ?
- [ ] Dependency direction đúng và không có cycle mới?
- [ ] Consumer trong scope dùng contract dự kiến?
- [ ] Không tạo abstraction chỉ forward hoặc duplicate policy mới?

### Evidence

- [ ] Baseline và kết quả sau refactor được so sánh?
- [ ] Test commands/kết quả ghi đúng thực tế?
- [ ] Metric dùng cùng tool/version/scope nếu so sánh?
- [ ] Limitations và test chưa chạy được ghi rõ?

### Completion

- [ ] Acceptance criteria được đánh dấu từng mục?
- [ ] Residual risks có owner và trigger?
- [ ] Scope mới được tách thành follow-up phù hợp?
- [ ] Quyết định tiếp tục/dừng/rollback có rationale?
- [ ] PR/decision record mô tả kết quả đủ để người review hiểu?

## 16. Tình huống đối chiếu

### A — Unit tests pass, consumer chưa chuyển

Calculator mới có test tốt nhưng hai consumer vẫn dùng công thức copy. Mục tiêu single policy owner chưa đạt; tìm caller và chuyển hoặc giải thích semantics khác nhau.

### B — Behavior giữ nguyên, boundary rõ hơn

Tests và contract giữ nguyên; consumer chỉ gọi port; adapter sở hữu ORM. Nếu tiêu chí dependency direction đạt, có thể hoàn tất dù số file tăng.

### C — LOC giảm nhưng coupling tăng

Một helper lớn được chuyển sang SharedUtils và nhiều module import nó. Không kết luận thành công theo LOC; đánh giá ownership và dependency.

### D — Complexity giảm nhưng error semantics đổi

Refactor gom catch block và biến not-found thành generic 500. Đây là regression contract; chưa đạt.

### E — Test suite flaky

Một test không ổn định do external service. Ghi rõ test chưa cung cấp evidence đáng tin, thay bằng contract/integration test ổn định hoặc blocker; không tuyên bố toàn bộ behavior đã xác minh.

### F — Migration đã ghi dữ liệu

Code revert không khôi phục dữ liệu. Cần forward fix/compensation/restore plan và xác nhận data integrity trước khi đóng.

### G — Phát hiện scope mới

Refactor report phát hiện authentication module cũng có smell. Tạo follow-up và owner; không tự mở rộng PR nếu không cần cho acceptance criteria.

### H — Sunset khiến lợi ích biên thấp

Module sắp bị thay thế, acceptance criteria đã đạt và các cải thiện còn lại không giảm risk đáng kể. Dừng, ghi residual risk và sunset trigger.

### I — Chưa có rollback strategy

Refactor đổi schema và API cùng lúc. Dừng trước rollout production cho tới khi có migration/compatibility và rollback plan.

### J — Public API có consumer ngoài repo

Internal tests pass nhưng SDK consumer chưa được xác minh. Giữ compatibility hoặc ghi rõ migration/versioning blocker trước khi tuyên bố hoàn tất.

### K — Metric không so sánh được

Trước dùng analyzer version cũ, sau dùng version mới với rule khác. Không kết luận metric giảm/tăng; chạy lại baseline cùng version/scope hoặc ghi giới hạn.

### L — Refactor chia nhỏ và hoàn thành theo scope

Một bước Extract Class đạt mục tiêu responsibility, bước tách service còn lại được hoãn. Đánh dấu phần hiện tại Completed nếu acceptance criteria của bước này độc lập; ghi follow-up riêng.

### M — Regression hiếm ở concurrency

Unit tests pass nhưng integration load test phát hiện race. Behavior invariant chưa đạt; sửa hoặc rollback và bổ sung concurrency test.

### N — Chỉ còn style cleanup

Acceptance criteria đạt; còn một số tên biến hoặc formatting không ảnh hưởng mục tiêu. Dừng hoặc tạo cleanup nhỏ nếu convention yêu cầu; không kéo dài refactor.

### O — Residual risk được chấp nhận

Một consumer legacy ngoài scope vẫn dùng adapter cũ, đã có owner và migration date. Có thể đóng scope hiện tại nếu compatibility được bảo đảm và risk được ghi rõ.

### P — Không có bằng chứng trước thay đổi

Không có baseline/test và không rõ output cũ ở boundary hiếm. Tạo characterization test/spike; chưa thể kết luận behavior-preserving chỉ từ code review.

### Q — Rollback không an toàn

Side effect đã phát ra message không thể thu hồi. Cần reconciliation/compensation hoặc forward fix; revert code một mình không đủ.

### R — Refactor tiếp không còn lợi ích

Thêm abstraction chỉ làm call chain dài hơn, không giảm coupling hay change impact. Dừng theo diminishing returns và ghi lý do.

## 17. Bài tập tự kiểm tra

### Bài 1 — Test pass có đủ không?

Unit tests calculator pass nhưng dashboard còn công thức copy. **Gợi ý:** Chưa đạt tiêu chí single policy owner; kiểm tra callers và semantics.

### Bài 2 — Metric giảm, behavior sai

Complexity giảm nhưng authorization bị bỏ qua ở background job. **Gợi ý:** Regression behavior ưu tiên hơn metric; chưa đạt và cần sửa/rollback.

### Bài 3 — LOC tăng sau refactor

Code được tách thành policy và adapter với contract rõ. **Gợi ý:** LOC tăng không tự là thất bại; đánh giá responsibility, coupling và testability.

### Bài 4 — Test chưa chạy

External mail sandbox không khả dụng. **Gợi ý:** Ghi test chưa chạy, dùng contract test phù hợp và không tuyên bố integration behavior đã được xác minh.

### Bài 5 — Phát hiện thêm smell

Trong PR report, thấy auth module có vấn đề ngoài scope. **Gợi ý:** Tạo follow-up/owner; chỉ mở rộng khi cần để đạt tiêu chí hiện tại.

### Bài 6 — Migration đã commit

Revert code không đảo được dữ liệu. **Gợi ý:** Dùng forward fix, compensation hoặc restore đã kiểm chứng; kiểm tra integrity.

### Bài 7 — Không có baseline

Team không biết output cũ ở boundary hiếm. **Gợi ý:** Characterization test/spike trước structural changes; chưa thể khẳng định preservation.

### Bài 8 — Refactor không có điểm dừng

Team tiếp tục đổi tên và tách helper dù mục tiêu đã đạt. **Gợi ý:** Dùng acceptance criteria và lợi ích biên để dừng.

### Bài 9 — API consumer ngoài repo

Internal tests pass nhưng SDK client chưa kiểm tra. **Gợi ý:** Xác minh compatibility/versioning hoặc ghi blocker trước release.

### Bài 10 — Adapter cũ còn tồn tại

Một consumer legacy chưa chuyển nhưng adapter bảo đảm contract và có owner/migration date. **Gợi ý:** Có thể hoàn tất scope hiện tại nếu residual risk được ghi và không có consumer mới phụ thuộc implementation cũ.

### Bài 11 — Metric tool đổi version

Complexity sau refactor thấp hơn nhưng analyzer cũng đổi thuật toán. **Gợi ý:** So sánh lại bằng cùng version/rule/scope hoặc không đưa ra kết luận metric.

### Bài 12 — Test flaky

Một integration test pass ngẫu nhiên. **Gợi ý:** Không xem đó là evidence tin cậy; ổn định test hoặc ghi rõ blocker/limitation.

### Bài 13 — Side effect đã phát ra

Queue đã nhận command trước khi rollback. **Gợi ý:** Reconcile consumer state, idempotency và compensation; revert code không thu hồi message.

### Bài 14 — Scope hoàn tất từng phần

Một Extract Class độc lập đã đạt tiêu chí, migration service sẽ làm sau. **Gợi ý:** Có thể đóng bước độc lập và tạo follow-up rõ ràng.

### Bài 15 — Còn style issue

Acceptance criteria đạt nhưng vài tên biến chưa tối ưu. **Gợi ý:** Dừng nếu không ảnh hưởng mục tiêu; cleanup riêng theo convention.

### Bài 16 — Chưa đạt dependency direction

Core vẫn import SDK dù đã có interface. **Gợi ý:** Structural outcome chưa đạt; kiểm tra nơi đặt contract và dependency source direction.

### Bài 17 — Residual risk vô chủ

Một caller ngoài scope chưa migrate, không có owner. **Gợi ý:** Không ghi Completed toàn hệ thống; gán owner/trigger hoặc đánh dấu partial/stopped phù hợp.

### Bài 18 — Refactor tiếp không đáng

Abstraction thêm vào không giảm coupling, test cost hoặc change impact. **Gợi ý:** Dừng theo diminishing returns và ghi rationale.

## 18. Mẫu refactoring completion record

~~~text
Title / PR:
Module and scope:
Original smell / problem:
Intended outcomes:
Behavioral invariants:
Acceptance criteria:
Baseline evidence:
Changes made:
Tests / commands / results:
Before-after comparison:
Result: COMPLETED | PARTIAL | BLOCKED | ROLLED_BACK | STOPPED
Residual risks:
Out-of-scope findings:
Follow-up owner / issue:
Stop or rollback rationale:
Review date / revisit trigger:
~~~

### 18.1. Checklist trước khi đóng lần refactor

- [ ] Mục tiêu behavior và structure được viết rõ từ đầu?
- [ ] Baseline có bằng chứng đủ để so sánh?
- [ ] Acceptance criteria đã được kiểm tra từng mục?
- [ ] Test commands/kết quả ghi đúng thực tế và có thể tái lập?
- [ ] Error path, side effect, authorization và compatibility được xác minh khi liên quan?
- [ ] Dependency/call sites trong scope đã được kiểm tra?
- [ ] Metric trước/sau dùng cùng tool/version/scope?
- [ ] Regression và giới hạn kiểm chứng được ghi rõ?
- [ ] Residual risk có impact, owner và trigger?
- [ ] Follow-up ngoài scope có issue/owner?
- [ ] Quyết định Completed/Partial/Blocked/Rolled back/Stopped phản ánh bằng chứng?
- [ ] Điều kiện dừng và rollback rationale có thể giải thích cho reviewer?

## 19. Ghi nhớ

- **Định nghĩa kết quả trước khi sửa:** behavioral invariants, structural outcomes và acceptance criteria.
- **Ghi baseline:** behavior, tests, callers, dependencies, metric và risk liên quan.
- **Kiểm chứng nhiều lớp:** behavior, contract, structure, tests và vận hành khi cần.
- **So sánh trước/sau bằng cùng phạm vi và cách đo.** LOC hoặc số file không tự chứng minh chất lượng.
- **Phân loại kết quả trung thực:** Completed, Partial, Blocked, Rolled back hoặc Stopped by decision.
- **Đặt điều kiện dừng:** acceptance criteria đạt, lợi ích biên thấp, rủi ro vượt khả năng kiểm soát, scope mới hoặc thiếu bằng chứng.
- **Rollback phải tính side effect và dữ liệu.** Revert code không tự đảo ngược migration hay message đã phát.
- **Ghi residual risk và follow-up:** owner, impact, review date và trigger.
- **Không kéo dài refactor để theo đuổi sự hoàn hảo.** Dừng khi mục tiêu đã đạt và phần còn lại không đáng với chi phí/rủi ro hiện tại.

Trước khi đóng một lần refactor, hãy hỏi: **“Bằng chứng nào cho thấy behavior cần giữ vẫn đúng?”, “Mục tiêu cấu trúc nào đã thực sự đạt?”, “Rủi ro nào còn lại và ai sẽ theo dõi?”, “Điều kiện nào khiến ta nên tiếp tục hoặc rollback?”**. Khi câu trả lời được ghi rõ, team có thể kết thúc công việc một cách minh bạch và tiếp tục phát triển hệ thống với hiểu biết chung.
