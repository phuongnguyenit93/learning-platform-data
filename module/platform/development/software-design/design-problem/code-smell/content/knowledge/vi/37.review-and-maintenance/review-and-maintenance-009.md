# Duy trì thiết kế dễ thay đổi mà không đặt mục tiêu xóa sạch mọi cảnh báo

Một nhóm phát triển đặt mục tiêu đưa dashboard chất lượng về không cảnh báo. Trong vài sprint, họ giảm hàng trăm finding bằng cách tách method, thêm suppression và đổi cấu hình analyzer. Dashboard chuyển sang màu xanh, nhưng một tháng sau nhóm lại mất nhiều ngày để thêm phương thức thanh toán mới: logic tính phí nằm ở nhiều nơi, test chậm và một thay đổi nhỏ buộc sửa hàng loạt module. Một số cảnh báo đã biến mất; chi phí thay đổi vẫn còn.

Vấn đề nằm ở cách định nghĩa thành công. **Mục tiêu của bảo trì thiết kế là giữ cho hệ thống có thể hiểu, kiểm chứng và thay đổi an toàn theo nhu cầu**, không phải làm mọi metric bằng không hoặc khiến mọi công cụ không còn cảnh báo. Một cảnh báo có thể là false positive, một trade-off được chấp nhận hoặc một vấn đề nhỏ chưa đáng ưu tiên. Ngược lại, một thiết kế khó thay đổi có thể không vi phạm bất kỳ rule nào.

Thiết kế dễ thay đổi được duy trì bằng những quyết định lặp lại: review đúng rủi ro, sửa vấn đề mới trước khi chúng tích tụ, theo dõi hotspot có bằng chứng, ghi rõ ngoại lệ, giữ test và architecture boundary hữu ích, rồi định kỳ xem lại nợ kỹ thuật. Nhóm cần một hệ thống phản hồi đủ tốt để nhận ra thiết kế đang xấu đi, nhưng không biến metric thành mục tiêu khiến mọi người tối ưu con số.

Bài thuộc chương **Rà soát và duy trì** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp. Bài này tập trung vào **duy trì thiết kế dễ thay đổi mà không đặt mục tiêu xóa sạch mọi cảnh báo**, xây dựng cách làm bền vững cho code review, quality gate, warning lifecycle, technical debt và maintenance cadence.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao zero-warning hoặc một metric score không phải mục tiêu thiết kế.
2. Phân biệt finding, risk, defect, false positive và trade-off được chấp nhận.
3. Ưu tiên cảnh báo theo impact, likelihood, change frequency, evidence và effort.
4. Thiết lập baseline và quality gate để ngăn chất lượng xấu đi mà không buộc dọn toàn bộ legacy cùng lúc.
5. Quản lý suppression/waiver có lý do, owner, phạm vi và ngày xem lại.
6. Đưa code smell, testability và change impact vào code review.
7. Duy trì architecture boundaries, tests, observability và ownership.
8. Theo dõi nợ kỹ thuật theo chi phí và rủi ro thay đổi.
9. Lập nhịp bảo trì phù hợp với release, incident và roadmap.
10. Đánh giá thành công bằng khả năng thay đổi thực tế thay vì số cảnh báo đã xóa.

## 1. Mục tiêu bảo trì là khả năng thay đổi an toàn

Một hệ thống có thể có nhiều cảnh báo nhưng vẫn thay đổi tốt nếu các finding đã được phân loại, phạm vi rủi ro được hiểu và những luồng quan trọng có test. Một hệ thống có dashboard xanh vẫn có thể khó thay đổi nếu:

- Một rule nghiệp vụ được copy ở nhiều module.
- Một class chịu nhiều lý do thay đổi.
- Caller phụ thuộc vào internal details.
- Test chỉ kiểm tra happy path.
- Module có dependency cycle.
- Không ai biết ai sở hữu một capability.
- Incident lặp lại nhưng không tạo feedback vào thiết kế.

Hãy định nghĩa mục tiêu bằng câu hỏi thực tế:

- Nhóm có thể thêm một capability phổ biến trong thời gian hợp lý không?
- Một thay đổi có phạm vi ảnh hưởng dự đoán được không?
- Test có chạy nhanh và phát hiện regression quan trọng không?
- Người review có hiểu lý do và rủi ro của diff không?
- Một lỗi có thể được khoanh vùng, rollback hoặc reconcile không?
- Các module có owner và boundary đủ rõ không?

### 1.1. Chất lượng là tập hợp tín hiệu

| Chiều | Tín hiệu có thể theo dõi | Câu hỏi quan trọng |
| --- | --- | --- |
| Khả năng hiểu | Review time, complexity, onboarding questions | Người mới có hiểu luồng và trách nhiệm không? |
| Khả năng thay đổi | Change lead time, files changed per feature, rework | Một yêu cầu thường chạm bao nhiêu nơi? |
| Độ tin cậy | Escaped defects, rollback, incident recurrence | Thay đổi có gây lỗi lặp lại không? |
| Khả năng kiểm chứng | Test runtime, flaky rate, mutation findings | Test có đáng tin và hữu ích không? |
| Kiến trúc | Dependency cycles, boundary violations | Module có phụ thuộc theo hướng mong muốn không? |
| Sở hữu | Unowned components, review routing | Ai hiểu và chịu trách nhiệm cho phần này? |
| Vận hành | Alert noise, recovery time, observability gaps | Khi có lỗi, nhóm có tìm được nguyên nhân không? |

Không có một con số nào đại diện cho toàn bộ chất lượng. Cần đọc các tín hiệu cùng nhau và đặt chúng trong bối cảnh sản phẩm.

### 1.2. Ví dụ: hai module, hai kết quả khác nhau

| Chỉ số | Module A | Module B |
| --- | ---: | ---: |
| Static findings | 18 | 0 |
| Change requests trong quý | 3 | 24 |
| Defect liên quan thay đổi | 0 | 5 |
| File trung vị bị chạm mỗi change | 2 | 11 |
| Test runtime | 40 giây | 18 phút |
| Owner rõ ràng | Có | Không |

Module A có finding nhưng ít rủi ro quan sát được. Module B không có cảnh báo analyzer nhưng có dấu hiệu thay đổi tốn kém và defect lặp lại. Nếu chỉ tối ưu số finding, nhóm có thể ưu tiên sai.

## 2. Phân loại cảnh báo trước khi hành động

Một tool finding không tự động trở thành task refactoring. Trước khi quyết định, phân loại:

| Loại | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **Confirmed risk** | Có bằng chứng thiết kế làm tăng chi phí hoặc nguy cơ lỗi | Tạo việc cải thiện có owner và success criteria |
| **Defect** | Behavior vi phạm contract hoặc yêu cầu | Sửa theo quy trình bugfix |
| **False positive** | Rule áp dụng sai hoặc thiếu context | Điều chỉnh rule/exclusion có căn cứ |
| **Accepted trade-off** | Có rủi ro nhưng lợi ích hiện tại lớn hơn chi phí | Ghi waiver và ngày review |
| **Informational** | Finding hữu ích để quan sát, chưa cần hành động | Theo dõi trend |
| **Unknown** | Chưa đủ bằng chứng để kết luận | Điều tra hoặc hỏi owner |

Không dùng cùng một trạng thái “ignored” cho tất cả. Nếu không phân biệt, nhóm sẽ không biết finding nào đã được đánh giá, finding nào bị bỏ quên và finding nào cần xem lại.

### 2.1. Finding cần bằng chứng

Ví dụ analyzer báo một method có Cognitive Complexity cao. Trước khi tạo task:

1. Đọc method và caller.
2. Xác định method có nhiều policy/decision hay chỉ có nhiều nhánh đơn giản.
3. Xem method có churn, defect hoặc review pain không.
4. Kiểm tra test bao phủ các nhánh quan trọng.
5. Xác định owner của logic.
6. Ghi giả thuyết smell và tác động nếu giữ nguyên.

Nếu không tìm thấy rủi ro đáng kể, có thể chấp nhận finding. Nếu có nhiều lý do thay đổi, caller phụ thuộc rộng và bug lặp lại, finding có cơ sở để ưu tiên.

### 2.2. Không đánh đồng smell với bug

Code smell là dấu hiệu về thiết kế. Nó không chứng minh behavior sai. Một **Large Class** có thể có cohesion tốt trong một domain boundary; một **Duplicate Code** có thể giữ policy độc lập; một **Long Method** có thể biểu diễn một thuật toán tuyến tính rõ ràng.

Ngược lại, một bug có thể xuất hiện trong code ngắn và có cấu trúc tốt. Phân biệt design improvement với bugfix giúp chọn đúng test, người phê duyệt và release plan.

## 3. Ưu tiên theo rủi ro, không theo số lượng finding

Một cách ưu tiên hữu ích kết hợp năm yếu tố:

1. **Impact**: nếu vấn đề gây lỗi, ảnh hưởng người dùng, dữ liệu hoặc hoạt động đến đâu?
2. **Likelihood**: vấn đề có khả năng gây lỗi hoặc cản thay đổi không?
3. **Exposure**: code có được thay đổi thường xuyên hoặc nằm trên luồng quan trọng không?
4. **Evidence**: có defect, incident, churn, co-change, test difficulty hoặc review feedback không?
5. **Effort/cost**: sửa có thể thực hiện an toàn trong phạm vi nhỏ không?

### 3.1. Bảng ưu tiên định tính

| Mức | Dấu hiệu | Hành động |
| --- | --- | --- |
| P0 / Immediate | Rủi ro bảo mật, mất dữ liệu, duplicate payment hoặc incident đang diễn ra | Xử lý theo incident/bugfix; không chờ cleanup |
| P1 / High | Hotspot thường thay đổi, defect tái diễn, impact lớn | Đưa vào kế hoạch gần nhất, có test và owner |
| P2 / Planned | Smell đã xác nhận, chi phí thay đổi tăng nhưng chưa gây sự cố lớn | Gộp vào feature work hoặc maintenance window |
| P3 / Observe | Finding ít impact, ít churn, chưa có bằng chứng pain | Theo dõi trend, chưa cần refactor |
| Accepted | Trade-off được hiểu và phê duyệt | Ghi rõ lý do, owner, expiry/review date |

Không cần tạo một công thức số học giả chính xác. Nếu dùng risk score, hãy công khai cách tính, nguồn dữ liệu và giới hạn; vẫn cần review của người hiểu domain.

### 3.2. Ví dụ ưu tiên

| Finding | Impact | Exposure | Evidence | Quyết định |
| --- | --- | --- | --- | --- |
| Method dài trong báo cáo nội bộ ít thay đổi | Thấp | Thấp | Không có defect | P3 / Observe |
| Tax rule copy ở checkout và refund | Cao | Cao | Sai rounding đã xảy ra | P1 / High |
| Class lớn trong generated client | Thấp | Thấp | Generated source | False positive/exclude |
| Dependency cycle giữa Billing và Order | Trung bình-cao | Cao | Feature thường chạm cả hai | P1/P2 tùy roadmap |
| Notification retry có thể gửi duplicate | Trung bình | Cao | Support ticket lặp lại | Bugfix/reliability task |

### 3.3. Ưu tiên điều tra trước khi ưu tiên sửa

Impact cao nhưng confidence thấp có thể cần một investigation task trước. Ví dụ một service thanh toán có nhiều dependency nhưng chưa rõ dependency nào thực sự gây rủi ro. Hãy dành một timebox để map caller, failure mode và test coverage rồi quyết định.

Điều tra cũng cần kết quả cụ thể: sơ đồ dependency, reproduction, decision record hoặc kết luận false positive. Không để “investigate architecture” trở thành task vô thời hạn.

## 4. Baseline và quality gate cho codebase đang tồn tại

Một repository lâu năm có thể đã có nhiều finding. Bật rule nghiêm ngặt cho toàn bộ code ngay lập tức có thể tạo quá nhiều noise, làm nhóm bỏ qua gate hoặc tạo hàng loạt suppression.

**Baseline** ghi lại trạng thái tại một commit/version xác định. Từ đó, nhóm có thể đặt quality gate ngăn finding mới hoặc ngăn metric xấu đi.

### 4.1. Chiến lược ratchet

Một cách làm theo từng giai đoạn:

1. Scan codebase và lưu baseline.
2. Phân loại finding hiện có theo owner và mức rủi ro.
3. Áp gate cho code mới và dòng code được sửa.
4. Không cho số finding nghiêm trọng tăng thêm.
5. Chọn hotspot cũ để giảm dần theo roadmap.
6. Hạ baseline sau mỗi đợt cải thiện đã xác minh.

Đây là **ratchet**: chất lượng có thể cải thiện từng bước, không bị kéo lùi bởi code mới.

### 4.2. Gate nên kiểm tra điều gì?

Ví dụ quality gate:

- Không thêm dependency cycle mới.
- Không thêm critical/high security finding chưa được xử lý.
- Không giảm branch coverage của module quan trọng dưới mức đã thống nhất.
- Không thêm duplication vượt ngưỡng nội bộ nếu semantics đã xác nhận là trùng.
- Không thêm public API thay đổi breaking mà thiếu version/approval.
- Test liên quan phải pass và không tăng flaky rate đáng kể.

Threshold phải phù hợp với tool và repository. Gate không nên chặn một thay đổi chỉ vì metric tăng nhẹ nếu có lý do hợp lệ và rủi ro được kiểm soát.

### 4.3. Quality gate không thay thế review

Tool không hiểu đầy đủ:

- Business invariants.
- Boundary giữa bounded contexts.
- Contract với partner ngoài repository.
- Tác động migration dữ liệu.
- Lý do một abstraction được giữ độc lập.

Gate cung cấp guardrail; reviewer chịu trách nhiệm xem semantics, scope và trade-off.

## 5. Quản lý suppression và waiver có trách nhiệm

Suppression có thể cần thiết cho false positive, generated code hoặc trade-off có lý do. Vấn đề không nằm ở việc có suppression; vấn đề là suppression không có owner, scope hoặc ngày xem lại.

### 5.1. Một waiver tốt cần gì?

- Rule/finding được miễn.
- File, module hoặc dòng code cụ thể.
- Lý do kỹ thuật/nghiệp vụ.
- Bằng chứng đã xem xét.
- Risk còn lại.
- Owner chịu trách nhiệm.
- Ngày review hoặc điều kiện hết hiệu lực.
- Link tới issue/decision record nếu có.

### 5.2. Ví dụ waiver

~~~text
Rule: cognitive-complexity
Scope: src/legacy/parser/parseLegacyFormat.ts
Reason: Parser implements a documented vendor grammar; splitting now
        would obscure the state machine and does not reduce change risk.
Evidence: Contract fixtures cover all supported grammar versions.
Residual risk: New vendor version may add branches.
Owner: Integration team
Review date: 2027-03-31
Exit condition: Vendor v1 support is retired or grammar changes.
Tracking: ARCH-241
~~~

Waiver trên có phạm vi và điều kiện review. Nó không phải giấy phép bỏ qua mọi finding cùng rule trong repository.

### 5.3. Tránh suppression rộng

Các cách sau thường nguy hiểm:

- Tắt rule ở toàn repository chỉ vì một file có false positive.
- Dùng comment suppression không có lý do.
- Exclude cả folder chứa cả source thật và generated code.
- Không ghi owner hoặc thời hạn.
- Copy suppression sang code mới mà không review.

Ưu tiên suppression nhỏ nhất có thể và kiểm tra lại khi code thay đổi.

### 5.4. Waiver hết hạn cần được xử lý

Đến ngày review:

1. Xem finding còn tồn tại không.
2. Kiểm tra giả định ban đầu còn đúng không.
3. Xem owner/team hoặc contract có thay đổi không.
4. Quyết định xóa waiver, gia hạn có căn cứ hoặc tạo remediation task.
5. Cập nhật record và quality gate.

Gia hạn không phải thao tác tự động. Cần xem lại evidence.

## 6. Code review là nơi ngăn smell mới tích tụ

Code review không nên biến thành cuộc thi đếm dòng hoặc liệt kê mọi rule. Review tập trung vào behavior, trách nhiệm, dependency và chi phí thay đổi.

### 6.1. Câu hỏi review theo nhóm rủi ro

| Nhóm | Câu hỏi |
| --- | --- |
| Responsibility | Class/function có một lý do thay đổi rõ không? |
| Cohesion | Method và state có cùng phục vụ một capability không? |
| Dependency | Module có phụ thuộc vào abstraction đúng boundary không? |
| Duplication | Code giống nhau có thực sự cùng semantics/owner không? |
| Change impact | Một policy đổi có buộc sửa nhiều nơi không? |
| Testability | Có thể kiểm tra behavior mà không dựng toàn hệ thống không? |
| Compatibility | API/event/data contract có thay đổi không? |
| Failure behavior | Retry, timeout, exception và side effect có rõ không? |

### 6.2. Review Long Method

Đừng yêu cầu extract chỉ vì method vượt một số dòng. Hãy hỏi:

- Có các đoạn có thể đặt tên theo bước nghiệp vụ không?
- Có nhiều abstraction level trong cùng một function không?
- Có nhiều nhánh thay đổi vì lý do khác nhau không?
- Các đoạn có thể test độc lập mà không tạo coupling giả không?
- Extract có giữ transaction, error mapping và side-effect order không?

### 6.3. Review Large Class

Hãy tìm nhóm field/method và lý do thay đổi:

- Class có nhiều nhóm dependency tách biệt không?
- Một feature thường chỉ dùng một phần state?
- Các method có owner/domain khác nhau không?
- Tách class có làm API và lifecycle rõ hơn không?
- Có tạo thêm shared mutable state hoặc circular dependency không?

### 6.4. Review Duplicate Code

Đừng chỉ nhìn block giống nhau:

- Cùng rule hay chỉ cùng cú pháp?
- Có cùng policy owner không?
- Hai nơi có thay đổi cùng nhau không?
- Một bên có yêu cầu khác về precision, rounding hoặc authorization không?
- Abstraction chung có khiến thay đổi độc lập khó hơn không?

### 6.5. Review Feature Envy và Shotgun Surgery

Với Feature Envy:

- Method có đọc nhiều state của object khác rồi quyết định thay object đó không?
- Đó là domain behavior hay application orchestration?
- Move Method có đặt behavior gần invariant hơn không?

Với Shotgun Surgery:

- Một change request có phải sửa cùng một rule ở nhiều module không?
- Các điểm sửa là duplicate policy hay boundary adapter hợp lệ?
- Có thể gom quyết định vào một owner mà không tạo central god module không?

### 6.6. Phân biệt comment review

Một review comment tốt mô tả **rủi ro và bằng chứng**, sau đó đề xuất lựa chọn. Ví dụ:

~~~text
The discount rule is repeated in checkout and refund. The two branches
currently use the same eligibility policy, and the last policy change
required updating both. Could we put the shared decision behind the
DiscountPolicy contract and keep the amount calculation local?
~~~

Comment này giải thích lý do và gợi ý boundary. Nó tốt hơn “DRY this” vì không mặc định mọi duplication đều nên extract.

## 7. Thiết kế change checklist cho pull request

Checklist nên ngắn và liên quan tới thay đổi, không yêu cầu mọi PR trả lời hàng chục câu không áp dụng.

### 7.1. Checklist tối thiểu

- [ ] Behavior/API/event/data contract có thay đổi không?
- [ ] Trách nhiệm và dependency mới có rõ không?
- [ ] Có copy rule nghiệp vụ hoặc tạo abstraction quá sớm không?
- [ ] Test bảo vệ behavior và failure path quan trọng chưa?
- [ ] Migration, compatibility và rollback có cần thiết không?
- [ ] Có suppression/waiver mới cần owner và ngày review không?
- [ ] Có metric/observability nào cần cập nhật không?

### 7.2. Checklist mở rộng theo loại thay đổi

| Loại thay đổi | Kiểm tra bổ sung |
| --- | --- |
| Domain policy | Invariant, edge cases, owner approval |
| API/event | Schema compatibility, version, consumer |
| Database | Migration, backfill, locking, rollback |
| Async workflow | Retry, idempotency, ordering, timeout |
| Security | Authorization, tenant isolation, audit |
| Refactor | Behavior equivalence, test baseline, scope |
| Performance | Profile before/after, load characteristics |

Không dùng checklist như một thủ tục tick-box. Nếu câu trả lời “không áp dụng”, reviewer nên hiểu vì sao.

## 8. Ownership: ai duy trì phần thiết kế nào?

Một finding không có owner thường tồn tại lâu vì không ai có trách nhiệm quyết định. Ownership không có nghĩa một người duy nhất phải viết mọi thay đổi; nó xác định ai hiểu contract và có thể chấp nhận trade-off.

### 8.1. Ownership map

| Thành phần | Owner | Contract quan trọng | Backup reviewer |
| --- | --- | --- | --- |
| Billing policy | Billing team | Money, rounding, tax | Finance domain reviewer |
| Order workflow | Order team | State, idempotency, event | Platform reviewer |
| Notification | Messaging team | Delivery, retry, template | Product operations |
| Shared auth | Identity team | Permission, tenant isolation | Security reviewer |

Ví dụ minh họa. Dự án thật cần owner cụ thể và kênh escalation.

### 8.2. Khi không có owner

Đừng tự động chuyển mọi code sang một team platform. Hãy:

1. Xác định domain/capability mà code phục vụ.
2. Tìm team thay đổi phần đó thường xuyên.
3. Xác nhận ai có quyền quyết định contract.
4. Ghi temporary owner nếu ownership chưa rõ.
5. Tạo việc giải quyết ownership như một phần của maintenance.

### 8.3. Shared module cần governance

Shared module thường được nhiều team dùng. Nếu không có governance, nó có thể trở thành nơi tập trung mọi abstraction và thay đổi bị nghẽn.

Quy định tối thiểu:

- Public API và compatibility policy.
- Owner/reviewer routing.
- Deprecation window.
- Versioning và release notes.
- Quy tắc dependency chiều vào/ra.
- Process cho breaking change.

## 9. Architecture fitness functions

**Architecture fitness function** là kiểm tra tự động hoặc định kỳ để phát hiện kiến trúc lệch khỏi các nguyên tắc đã chọn. Nó không chứng minh kiến trúc hoàn hảo; nó giúp phát hiện regression có thể đo được.

Ví dụ:

- Domain module không import infrastructure implementation.
- Module A không import private path của Module B.
- Không tạo dependency cycle giữa package.
- Public event schema phải có version.
- Chỉ application layer được gọi payment adapter.
- Một số boundary không được truy cập trực tiếp database của module khác.

### 9.1. Ví dụ rule dependency

~~~text
Allowed:
  order.application -> order.domain
  order.application -> order.ports
  order.infrastructure -> order.ports

Forbidden:
  order.domain -> payment.infrastructure
  billing -> order.private-internals
  notification -> billing.database
~~~

Rule cần phản ánh architecture thực tế. Đừng tạo boundary chỉ để có thêm package; boundary nên tương ứng với ownership, contract hoặc khả năng thay đổi độc lập.

### 9.2. Fitness function cần có owner

Một rule sai có thể chặn hàng loạt PR và khiến team tắt nó. Với mỗi rule:

- Ai sở hữu nguyên tắc?
- Vì sao rule tồn tại?
- Rule kiểm tra chính xác điều gì?
- False positive được xử lý ra sao?
- Ngoại lệ cần phê duyệt bởi ai?
- Khi kiến trúc đổi, rule được cập nhật thế nào?

### 9.3. Fitness function không thay thế design review

Tool có thể phát hiện import sai chiều nhưng không biết abstraction có đúng domain semantics. Cần review kiến trúc cho thay đổi có impact lớn, nhất là khi đổi ownership hoặc data boundary.

## 10. Duy trì test suite đáng tin

Thiết kế dễ thay đổi phụ thuộc vào test có thể tin cậy. Một test suite chậm, flaky hoặc chỉ kiểm tra implementation detail có thể làm nhóm ngại refactor.

### 10.1. Theo dõi test health

| Tín hiệu | Ý nghĩa có thể có | Hành động |
| --- | --- | --- |
| Flaky rate tăng | Race, time dependency, shared state | Cô lập nguyên nhân, inject clock, deterministic fixture |
| Runtime tăng | Integration setup nặng hoặc test scope rộng | Profile suite, parallelize an toàn, giảm setup dư |
| Coverage tăng nhưng escaped defects vẫn cao | Assertion yếu hoặc thiếu contract cases | Review test oracle, mutation tests, defect regression |
| Test cần nhiều mocks | Coupling hoặc boundary chưa rõ | Xem lại ports, domain logic và integration scope |
| Test fail hàng loạt khi rename class | Test phụ thuộc implementation | Chuyển sang behavior/public boundary khi phù hợp |

### 10.2. Không theo đuổi coverage tuyệt đối

Coverage có thể làm lộ vùng chưa được thực thi, nhưng không nói assertion có ý nghĩa hay không. Một module quan trọng có thể cần branch/property/contract tests sâu hơn một file adapter đơn giản.

Ưu tiên:

- Domain invariants.
- Permission và tenant boundaries.
- Payment/financial calculations.
- State transitions.
- Retry/idempotency.
- Data migration.
- Failure handling.

### 10.3. Flaky test phải có lifecycle

Khi quarantine một flaky test:

- Ghi issue và owner.
- Ghi tỷ lệ/lần tái hiện.
- Giữ test trong một suite theo dõi nếu phù hợp.
- Đặt hạn xử lý.
- Không để quarantine trở thành nơi chứa test vô thời hạn.

Flaky test bị bỏ qua làm giảm niềm tin vào toàn bộ CI, kể cả các test đáng tin.

## 11. Observability giúp bảo trì sau khi deploy

Refactor chỉ được kiểm chứng đầy đủ khi nhóm biết behavior production sau thay đổi.

Theo dõi theo use case:

- Error rate theo error category.
- Latency p50/p95/p99.
- Retry và duplicate count.
- Pending/outbox lag.
- Reconciliation backlog.
- Resource leak hoặc reservation expiry.
- Consumer lag và dead-letter queue.
- Feature-specific defect/support tickets.

### 11.1. Metric phải gắn với giả thuyết

Nếu refactor nhằm giảm duplicate event, hãy theo dõi duplicate count/deduplication. Nếu nhằm giảm lỗi do policy phân tán, theo dõi defect cùng loại và số nơi phải sửa trong change request. Không dùng CPU metric để chứng minh một thay đổi cohesion thành công.

### 11.2. Log không phải nơi lưu mọi thứ

Ghi context đủ để chẩn đoán nhưng tránh:

- Secret, token, payment data nhạy cảm.
- PII không cần thiết.
- Payload lớn không có retention policy.
- Log lặp ở mọi tầng khiến một lỗi bị đếm nhiều lần.

Dùng correlation ID, trace ID và domain identifiers phù hợp để nối các bước mà không làm lộ dữ liệu.

## 12. Quản lý technical debt như một danh mục quyết định

Technical debt không chỉ là code xấu. Nó là chi phí/rủi ro tương lai do một lựa chọn thiết kế, shortcut hoặc constraint chưa được xử lý.

Một debt item tốt mô tả:

- **Vị trí/phạm vi**: module, class, workflow.
- **Nguyên nhân**: quyết định hoặc constraint tạo ra debt.
- **Tác động hiện tại**: thay đổi chậm, defect, test khó, vận hành khó.
- **Chi phí nếu giữ**: khả năng xảy ra và hậu quả.
- **Chi phí sửa**: effort, migration, compatibility.
- **Trigger xem lại**: feature, incident, volume hoặc dependency thay đổi.
- **Owner**: người/team chịu trách nhiệm.

### 12.1. Debt register

| Debt item | Evidence | Trigger | Owner | Next action |
| --- | --- | --- | --- | --- |
| Tax logic duplicated | Hai module sửa cùng rule, từng lệch rounding | Thay tax policy | Billing | Extract policy sau khi xác nhận semantics |
| Order service high coupling | Nhiều caller và test setup phức tạp | Thêm payment provider | Order | Tách port/adapter theo use case |
| Legacy parser waiver | Vendor grammar cố định, tests đầy đủ | Vendor v2 hoặc v1 retirement | Integration | Review waiver theo release |
| Flaky notification tests | Timeout/random failure | Thay worker runtime | Messaging | Inject clock và fake broker |

### 12.2. Debt register không phải backlog vô hạn

Nếu danh sách debt chỉ tăng, nhóm sẽ ngừng đọc. Mỗi quý hoặc mỗi release:

- Gộp duplicate items.
- Xóa item đã giải quyết.
- Hạ priority item không còn evidence.
- Đưa item cần thiết vào feature work.
- Đóng item được chấp nhận có chủ đích.
- Giữ một số ít high-risk items luôn hiển thị.

Một debt item không còn trigger, owner hoặc impact rõ có thể cần đóng hoặc điều tra lại.

## 13. Đánh giá chi phí giữ và chi phí sửa

Không phải mọi debt đều đáng trả ngay. So sánh hai loại chi phí:

**Cost of carrying**:

- Mỗi feature phải sửa thêm bao nhiêu nơi?
- Có bao nhiêu regression/incident liên quan?
- Test/review/deploy chậm đến mức nào?
- Có rủi ro bảo mật, dữ liệu hoặc compliance không?

**Cost of remediation**:

- Effort refactor và test.
- Migration/backfill.
- Consumer compatibility.
- Downtime/rollout.
- Rủi ro tạo bug trong thay đổi lớn.

### 13.1. Ví dụ quyết định

Một module báo Large Class, nhưng chỉ thay đổi mỗi năm một lần, có test tốt và không có defect. Chi phí giữ thấp; refactor có thể không đáng.

Một policy thuế bị copy ở ba nơi và mỗi lần thay đổi đều tạo regression. Chi phí giữ lặp lại qua mỗi feature và có impact tài chính; extract policy có thể đáng đầu tư.

### 13.2. Ước lượng bằng dữ liệu, không bằng độ khó chịu

Có thể dùng:

- Số change request phải chạm module.
- Thời gian review và rework.
- Defect/incident theo nhóm nguyên nhân.
- Test setup/runtime.
- Thời gian tìm owner.
- Số consumer bị ảnh hưởng.

Ước lượng không cần chính xác tuyệt đối; cần đủ để so sánh lựa chọn và nêu giả định.

## 14. Maintenance cadence

Bảo trì thiết kế cần nhịp đều, không chỉ diễn ra khi code đã quá khó sửa.

### 14.1. Mỗi pull request

- Review behavior, responsibility và dependency mới.
- Chặn regression architecture quan trọng.
- Thêm test cho behavior/failure mới.
- Ghi waiver mới nếu thực sự cần.
- Không để finding mới nghiêm trọng tích tụ.

### 14.2. Mỗi sprint

- Xem hotspot vừa thay đổi nhiều.
- Xem defect/incident có root cause liên quan smell.
- Xử lý một số debt items gắn với feature đang làm.
- Xem flaky tests và CI failures.

### 14.3. Mỗi release

- Đánh giá migration, compatibility và deprecation.
- So sánh quality trends với baseline.
- Xem architecture fitness failures và ngoại lệ.
- Kiểm tra dashboard có cảnh báo noise hoặc rule lỗi thời.

### 14.4. Mỗi quý

- Review debt register và ownership map.
- Kiểm tra các waiver sắp hết hạn.
- Chọn một vài hotspot có evidence mạnh.
- Đánh giá test health và change lead time.
- Xem các boundary/contract có còn phù hợp roadmap.

Nhịp cụ thể tùy team và tốc độ release. Điều quan trọng là có người xem, có đầu ra và có follow-up.

## 15. Giữ code review tập trung vào thay đổi

Review tốt cần đủ thời gian và thông tin. Một diff quá lớn hoặc không có mô tả behavior khiến reviewer khó phát hiện design risk.

### 15.1. PR description nên nêu

- Vấn đề và behavior trước/sau.
- Vì sao thay đổi cấu trúc cần thiết.
- Contract/invariant phải giữ.
- Test đã chạy và phạm vi.
- Migration/compatibility nếu có.
- Risk còn lại và cách rollback.

### 15.2. Chia PR theo mục tiêu

Nếu vừa refactor vừa sửa behavior, có thể:

- Tách refactor behavior-preserving.
- Tách bugfix/behavior change.
- Hoặc giữ cùng PR nhưng tách commit, test và mô tả quyết định rõ.

Không bắt buộc phải chia mọi việc thành nhiều PR; mục tiêu là reviewer hiểu phần nào đổi cấu trúc, phần nào đổi semantics.

### 15.3. Review không phải quyền phủ quyết theo style cá nhân

Phân biệt:

- **Blocking**: vi phạm contract, tạo risk đã xác minh, thiếu test quan trọng.
- **Suggestion**: cải thiện readability có lợi nhưng không bắt buộc.
- **Question**: thiếu context, cần tác giả giải thích.
- **Nit**: style nhỏ không ảnh hưởng behavior.

Quy ước này giúp team không biến mọi sở thích thành quality gate.

## 16. Duy trì kiến trúc khi tổ chức hoặc ownership thay đổi

Thiết kế có thể suy giảm khi team thay đổi, product mở rộng hoặc shared platform xuất hiện.

Theo dõi:

- Module nào không còn owner?
- Capability nào bị nhiều team cùng sửa?
- Public API nào đang được dùng như internal API?
- Dependency nào được thêm vì tiện nhưng không đúng boundary?
- Có package common chứa logic domain từ nhiều context không?
- Một team có phải xin review từ quá nhiều team cho thay đổi nhỏ không?

Khi ownership thay đổi, cập nhật:

- Code owners/review routing.
- Architecture map.
- API/event contracts.
- Runbooks và escalation.
- Waiver/debt owners.
- Test ownership.

Một module không có owner có thể trở thành Large Class ở cấp tổ chức: mọi người thêm logic vào đó vì không biết nơi nào khác chịu trách nhiệm.

## 17. Đo hiệu quả bảo trì theo thời gian

Đo trước/sau và theo trend, không chỉ snapshot cuối sprint.

### 17.1. Leading indicators

Những tín hiệu sớm:

- Số dependency cycle mới.
- Finding nghiêm trọng mới trong changed code.
- Tỷ lệ PR cần sửa lại sau review.
- Flaky test rate.
- Thời gian CI.
- Số module không có owner.
- Waiver quá hạn.

### 17.2. Lagging indicators

Những kết quả đến sau:

- Escaped defects.
- Incident recurrence.
- Change failure rate.
- Mean time to restore.
- Lead time cho feature.
- Số file/module thường phải sửa cùng một change request.

### 17.3. Không tối ưu một metric đơn lẻ

Nếu nhóm chỉ đặt mục tiêu giảm số file thay đổi, họ có thể tạo một god module để mọi logic nằm chung. Nếu chỉ tối ưu coverage, họ có thể viết assertion yếu. Nếu chỉ giảm complexity, họ có thể chia method thành nhiều helper vô nghĩa.

Kết hợp metric và review outcome để tránh Goodhart effect: khi metric trở thành mục tiêu duy nhất, nó dễ mất ý nghĩa đo lường.

## 18. Ví dụ duy trì thiết kế theo một feature mới

Giả sử nhóm cần thêm phương thức thanh toán qua ví điện tử.

### Trước khi code

- Xác định Payment capability và owner.
- Đọc contract provider hiện tại.
- Xem payment logic có bị lặp trong Order, Subscription và Refund không.
- Kiểm tra idempotency, timeout và reconciliation.
- Xem test hiện có và architecture boundary.

### Trong pull request

- Dùng payment port hiện có nếu semantics tương thích.
- Không thêm provider condition rải rác ở mọi caller.
- Test success, decline, timeout và duplicate.
- Ghi metric/trace cho provider outcome.
- Nếu abstraction hiện tại không thể biểu diễn wallet flow, đề xuất thay đổi contract rõ.

### Sau release

- Theo dõi timeout, duplicate, reconciliation backlog.
- Xem feature có buộc sửa nhiều module không.
- Kiểm tra waiver mới và dependency graph.
- Ghi debt nếu cần migration sau.

### Review sau một vài lần thay đổi

Nếu mỗi provider mới đều cần sửa cùng một nhóm file và tạo nhiều nhánh, có thể cần tách strategy/adapter hoặc capability boundary. Nếu provider có semantics thực sự khác, không ép tất cả vào một interface quá chung chỉ để giảm số branch.

## 19. Những bẫy khi duy trì thiết kế

### Bẫy A — Đặt mục tiêu zero warnings

Nhóm có thể xóa finding không có impact, thêm suppression hoặc tạo abstraction để thỏa metric. Đặt mục tiêu giảm risk và cải thiện changeability.

### Bẫy B — Xem mọi warning là debt phải sửa

False positive, generated code và trade-off có thể hợp lệ. Phân loại trước khi hành động.

### Bẫy C — Bỏ qua warning vì có quá nhiều

Noise cao không có nghĩa mọi finding vô ích. Lọc theo severity, owner, changed code và evidence; sửa cấu hình tool nếu cần.

### Bẫy D — Tắt rule trên toàn repo

Một false positive cục bộ không biện minh cho việc tắt guardrail chung. Dùng suppression nhỏ và có review date.

### Bẫy E — Waiver không có expiry

Ngoại lệ có thể tồn tại mãi dù giả định đã thay đổi. Đặt owner và trigger xem lại.

### Bẫy F — Refactor mọi code smell ngay khi nhìn thấy

Thay đổi ngoài scope có thể tăng regression risk và làm PR khó review. Ghi debt, ưu tiên theo impact và gắn với feature phù hợp.

### Bẫy G — Đếm dòng để đo maintainability

LOC thấp không đảm bảo cohesion/coupling tốt. Đánh giá responsibility, dependencies và change history.

### Bẫy H — Dùng test coverage làm chứng nhận

Coverage không nói assertion đúng. Xem branch, mutation, contract và defect.

### Bẫy I — Không xử lý flaky tests

CI không đáng tin làm mọi người bỏ qua failure. Quarantine phải có owner và hạn.

### Bẫy J — Không theo dõi architecture drift

Boundary có thể bị phá dần bởi import tiện lợi. Fitness functions và review ownership giúp phát hiện sớm.

### Bẫy K — Technical debt register quá dài

Danh sách không có owner/trigger trở thành kho ghi chú. Định kỳ gộp, đóng và ưu tiên lại.

### Bẫy L — Không đo lại sau refactor

Nếu không xem change lead time, defect và dependency sau sửa, nhóm không biết vấn đề có được giải quyết.

### Bẫy M — Một abstraction dùng chung cho mọi domain

Giảm duplication bằng cách gom policy khác nhau có thể làm thay đổi độc lập trở nên khó. Shared abstraction cần cùng semantics và owner.

### Bẫy N — Bảo trì chỉ khi có thời gian rảnh

Nếu không có cadence hoặc ngân sách, debt chỉ được xử lý khi incident xảy ra. Gắn maintenance với feature, sprint và release.

### Bẫy O — Không cập nhật ownership sau tái tổ chức

Code owners lỗi thời làm review chậm và quyết định contract bị bỏ ngỏ. Ownership map cần được duy trì cùng cấu trúc team.

## 20. Bài tập quyết định: sửa, theo dõi hay chấp nhận?

Với mỗi tình huống, chọn **FIX NOW, PLAN, OBSERVE, ACCEPT hoặc INVESTIGATE** và nêu bằng chứng, owner, trigger review.

### Tình huống A — Long Method trong module ít thay đổi

Method 120 dòng, complexity vừa phải, không có defect, ít thay đổi và test rõ.

**Gợi ý:** OBSERVE. Có thể ghi finding nếu cần nhưng chưa có lý do ưu tiên refactor. Xem lại khi feature mới làm method thay đổi thường xuyên.

### Tình huống B — Duplicate tax policy gây lệch tiền

Hai module copy cùng policy; lần thay đổi gần nhất khiến invoice và refund lệch rounding.

**Gợi ý:** FIX NOW/PLAN HIGH. Xác nhận contract, thêm regression tests, extract policy có owner và kiểm tra dữ liệu lịch sử.

### Tình huống C — Generated class có hàng trăm method

Analyzer báo Large Class nhưng file được sinh từ schema.

**Gợi ý:** FALSE POSITIVE/ACCEPT với exclusion hẹp. Theo dõi schema/generator thay vì sửa file generated.

### Tình huống D — Dependency cycle mới

Một PR tạo cycle giữa Order và Billing. Cycle chưa gây lỗi nhưng làm build/test phụ thuộc chéo.

**Gợi ý:** Chặn hoặc yêu cầu INVESTIGATE trước merge nếu vi phạm architecture rule. Tìm port/event boundary phù hợp.

### Tình huống E — Waiver đã quá hạn

Một suppression được tạo cho vendor adapter ba tháng trước, nhưng vendor đã ngừng phiên bản cũ.

**Gợi ý:** Review ngay. Có thể xóa waiver và refactor/remove adapter nếu không còn consumer.

### Tình huống F — Coverage giảm một chút

Một PR xóa test snapshot dư thừa; branch coverage giảm 1%, nhưng contract tests vẫn bảo vệ behavior quan trọng.

**Gợi ý:** Đánh giá nội dung test, không chỉ phần trăm. Nếu không mất protection, có thể chấp nhận và ghi lý do.

### Tình huống G — Feature Envy trong application service

Một service đọc nhiều field từ aggregate rồi điều phối repository, event và provider.

**Gợi ý:** INVESTIGATE. Có thể đây là orchestration đúng vai trò; tìm domain decision thực sự thuộc aggregate trước khi Move Method.

### Tình huống H — Shotgun Surgery ở nhiều adapter

Một thay đổi API provider cần sửa ba adapter mapping, nhưng mỗi adapter có schema riêng.

**Gợi ý:** Có thể là boundary hợp lệ, không nhất thiết smell. Xem logic policy có bị lặp hay chỉ là mapping theo contract riêng.

### Tình huống I — Flaky test bị quarantine vô thời hạn

Một integration test payment fail ngẫu nhiên trong sáu tháng và không có owner.

**Gợi ý:** Tạo owner và deadline; xác định test instability hay product race. Không để quarantine trở thành trạng thái vĩnh viễn.

### Tình huống J — Zero warning nhưng change lead time tăng

Dashboard xanh nhưng mỗi feature cần chạm nhiều module và review kéo dài.

**Gợi ý:** Điều tra dependency, cohesion, ownership và co-change. Metric static warning không phản ánh toàn bộ changeability.

### Tình huống K — Waiver cho parser phức tạp

Parser có nhiều nhánh nhưng grammar cố định, test fixtures đầy đủ và không có thay đổi.

**Gợi ý:** ACCEPT có thời hạn/trigger. Nếu grammar thay đổi hoặc vendor version mới xuất hiện, review lại.

### Tình huống L — Large Class trong payment orchestration

Class lớn, nhiều dependency, nhưng toàn bộ method phục vụ một workflow điều phối có transaction và failure handling rõ.

**Gợi ý:** Đừng tách chỉ theo LOC. Xem cohesion, lý do thay đổi, collaborator lifecycle và khả năng test.

## 21. Mẫu operating record cho bảo trì thiết kế

~~~text
Review period:
- Sprint/release:
- Repository/module:
- Participants:

Signals:
- New findings:
- Confirmed risks:
- Defects/incidents:
- Change hotspots:
- Test health:
- Architecture violations:

Decisions:
- FIX NOW:
- PLAN:
- OBSERVE:
- ACCEPT:
- INVESTIGATE:

Waivers:
- Rule/scope:
- Reason/evidence:
- Owner:
- Review date:
- Exit condition:

Debt:
- Item:
- Impact/cost:
- Trigger:
- Owner:

Success criteria:
- Behavior/risk to improve:
- Metric/evidence:
- Review date:
- Remaining trade-offs:
~~~

## 22. Checklist duy trì thiết kế

- [ ] Mục tiêu là cải thiện changeability/reliability, không phải zero warnings?
- [ ] Finding được phân loại trước khi tạo task?
- [ ] Ưu tiên dựa trên impact, exposure, evidence và effort?
- [ ] Baseline phân biệt legacy findings với regression mới?
- [ ] Quality gate bảo vệ changed code và architecture rules quan trọng?
- [ ] Suppression có scope nhỏ, reason, owner và review date?
- [ ] Code review xem responsibility, dependency, contract và failure behavior?
- [ ] Checklist PR phù hợp loại thay đổi và không thành thủ tục hình thức?
- [ ] Mỗi module quan trọng có owner và backup reviewer?
- [ ] Architecture fitness functions có rationale và người duy trì?
- [ ] Test suite có theo dõi flaky rate, runtime và assertion quality?
- [ ] Observability có thể xác nhận refactor sau deploy?
- [ ] Technical debt item có evidence, cost, trigger và owner?
- [ ] Debt register được dọn và ưu tiên lại định kỳ?
- [ ] Maintenance có cadence trong sprint/release/quarter?
- [ ] Thành công được đánh giá bằng defect, change lead time, impact và testability?
- [ ] Trade-off được chấp nhận có thể được xem lại khi context thay đổi?

**Điều cần nhớ:** Duy trì thiết kế không phải chiến dịch xóa mọi cảnh báo. Hãy phân loại finding, ưu tiên rủi ro có bằng chứng, ngăn code mới làm chất lượng xấu đi và xử lý hotspot cũ theo chi phí thực tế. Quality gate, waiver, code review, ownership, test health và debt register chỉ hữu ích khi có người chịu trách nhiệm và được xem lại theo nhịp rõ ràng. Đo kết quả bằng khả năng thêm feature, khoanh vùng lỗi và thay đổi an toàn; giữ lại một cảnh báo có lý do đôi khi là quyết định tốt hơn một refactor chỉ để dashboard xanh.
