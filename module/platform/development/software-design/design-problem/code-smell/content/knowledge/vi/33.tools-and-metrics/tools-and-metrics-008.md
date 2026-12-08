# Điều chỉnh luật và xử lý cảnh báo không phù hợp có giải thích

> **Chương:** Công cụ và chỉ số  
> **Trọng tâm:** Công cụ phân tích code smell phát hiện vùng code đáng xem xét, nhưng rule mặc định không hiểu đầy đủ ngữ cảnh nghiệp vụ, kiến trúc và lịch sử thay đổi. Một cảnh báo có thể chỉ ra rủi ro thật, có thể là false positive, hoặc là trade-off đã được chấp nhận. Bài học hướng dẫn điều chỉnh rule, ngưỡng và severity dựa trên bằng chứng; phân loại cảnh báo; xử lý ngoại lệ có phạm vi, lý do và thời hạn; xây baseline; và kiểm chứng rằng suppression không che lỗi thật. Mục tiêu là làm cho cảnh báo **có thể hành động, giải thích được và được xem xét lại**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích giới hạn của static analysis, linter, complexity metric, duplication detector và architecture rule.
2. Phân biệt **true positive**, **false positive**, **accepted risk**, **needs context** và **out-of-scope finding**.
3. Điều chỉnh rule, threshold, scope, severity và confidence theo ngữ cảnh codebase.
4. Xử lý cảnh báo không phù hợp bằng suppression/waiver có **lý do, người chịu trách nhiệm, phạm vi nhỏ và ngày xem xét lại**.
5. Thiết lập baseline cho legacy code, ngăn cảnh báo mới và tránh biến baseline thành miễn trừ vĩnh viễn.
6. Đo hiệu quả qua signal-to-noise, thời gian xử lý, recurrence và chất lượng refactoring.
7. Viết review note giải thích vì sao giữ, sửa, hạ mức, cấu hình lại hoặc miễn trừ một cảnh báo.

## 1. Vì sao cần điều chỉnh luật?

Static analyzer có thể phát hiện method dài, độ phức tạp cao, class nhiều trách nhiệm, code trùng lặp hoặc dependency bất thường. Nhưng tool thường chỉ nhìn được cú pháp, cấu trúc, call graph và một phần cấu hình. Nó không tự biết:

- Method dài đang biểu diễn một state machine có invariant cần đọc liền mạch hay đã trộn nhiều trách nhiệm.
- Hai đoạn code giống nhau là cùng một business rule hay chỉ tình cờ có cấu trúc tương tự.
- Class có nhiều method nhưng tất cả bảo vệ một aggregate invariant hay đang làm nhiều việc độc lập.
- Dependency bị cấm trong production có được phép trong adapter/test fixture không.
- Generated file có nên bị đo duplication/complexity như source do team viết không.

Nếu bật tất cả rule nghiêm ngặt trên toàn repository, kết quả có thể là hàng trăm cảnh báo không thể xử lý. Team dần bỏ qua dashboard, trong khi cảnh báo có ý nghĩa cũng bị chìm. Ngược lại, tắt rule vì nhiều cảnh báo gây phiền khiến code mới tiếp tục tích lũy smell.

**Điều chỉnh luật** là xác định tín hiệu nào hữu ích trong codebase và ngữ cảnh nào cần ngoại lệ. **Xử lý cảnh báo không phù hợp** là ghi lại quyết định có căn cứ để người sau hiểu vì sao finding không dẫn đến thay đổi code ở thời điểm đó.

## 2. Công cụ đang đo điều gì?

| Loại công cụ/rule | Tín hiệu thường đo | Không tự kết luận được |
| --- | --- | --- |
| Linter | Pattern cú pháp, style, một số lỗi tiềm ẩn. | Thiết kế domain có đúng không. |
| Cyclomatic complexity | Số nhánh độc lập ước tính trong control flow. | Method có dễ hiểu trong ngữ cảnh không. |
| Cognitive complexity | Độ khó theo nesting và luồng đọc. | Thuật toán dài có nhất thiết là smell không. |
| Method/class size | LOC, số method, số field. | Cohesion và lý do thay đổi. |
| Duplication detector | Token/AST blocks tương tự. | Hai đoạn có cùng tri thức nghiệp vụ không. |
| Dependency rule | Import, package direction, cycle, forbidden dependency. | Ranh giới đó có phù hợp domain không. |
| Security/static bug analyzer | Data flow, taint, API misuse, suspicious pattern. | Mọi đường chạy runtime hoặc cấu hình triển khai. |
| Change/churn metric | Tần suất sửa, co-change, số file đổi. | Nguyên nhân thay đổi nếu chưa đọc PR/issue. |

### 2.1. Metric là bằng chứng, không phải phán quyết

Method 70 dòng không tự động là Long Method. Class 25 method không tự động là Large Class. Complexity 18 không tự động chứng minh code cần Extract Method. Ngược lại, method 15 dòng vẫn có thể trộn authorization, tính phí, persistence và notification.

Hãy dùng metric để **chọn nơi xem xét**, sau đó kiểm tra semantics, callers, test, invariant và lịch sử thay đổi.

### 2.2. Đọc rule description trước khi thay cấu hình

Với mỗi rule, ghi lại rule ID, phiên bản tool, pattern/AST/token được kiểm tra, default threshold và đơn vị, severity, scope include/exclude, false-positive caveats, và cách suppression hiển thị trong CI/IDE. Không tăng threshold chỉ vì một finding cụ thể không đúng; có thể rule đúng nhưng code cần sửa, hoặc scope đang bao gồm generated/test code không phù hợp.

## 3. Phân loại cảnh báo trước khi quyết định

| Nhãn | Ý nghĩa | Hành động |
| --- | --- | --- |
| **True positive** | Rule phát hiện vấn đề có ý nghĩa trong ngữ cảnh. | Sửa, refactor hoặc tạo work item có owner. |
| **False positive** | Detector nhận diện nhầm do giới hạn phân tích hoặc ngữ cảnh không được mô hình hóa. | Ghi lý do; chỉnh scope/rule hoặc suppression hẹp. |
| **Accepted risk** | Rủi ro có thật nhưng được chấp nhận vì trade-off cụ thể. | Ghi người chấp nhận, lý do, mitigation và review date. |
| **Needs context** | Chưa đủ thông tin để kết luận. | Đọc caller/test/PR hoặc hỏi owner; chưa suppression vội. |
| **Out of scope** | Finding thuộc generated/vendor/test fixture được policy loại khỏi rule này. | Chỉnh scope có chủ đích; giữ các kiểm tra cần thiết khác. |
| **Duplicate finding** | Nhiều alert đại diện cùng root cause. | Gom theo nguyên nhân, giữ liên kết tới từng location. |

**False positive khác accepted risk.** False positive là tool kết luận sai trong trường hợp đó. Accepted risk là cảnh báo có cơ sở nhưng team quyết định chưa sửa vì lý do được ghi nhận. Không dùng nhãn false positive để né một vấn đề thật nhưng khó sửa.

## 4. Quy trình triage một cảnh báo

### Bước 1 — Xác minh finding

Mở file và dòng được báo, kiểm tra rule ID, tool version, commit và cấu hình chạy. Finding cũ có thể đã biến mất sau refactor hoặc line mapping bị lệch.

### Bước 2 — Đọc ngữ cảnh

Đọc method/class bao quanh, callers, dữ liệu được truy cập, test và boundary. Với smell về trách nhiệm, xem ai yêu cầu thay đổi và các method nào thường cùng đổi.

### Bước 3 — Kiểm chứng rủi ro

Hỏi: có nhiều lý do thay đổi độc lập không; có nhiều consumer tự quyết định cùng rule không; thay đổi nhỏ có làm test không liên quan thất bại không; complexity tập trung ở business branch hay parsing cần thiết; test có bảo vệ invariant và error path không?

### Bước 4 — Chọn quyết định

1. Sửa code vì finding là true positive.
2. Chỉnh rule/threshold vì cấu hình chung chưa phản ánh policy.
3. Chỉnh scope vì file/đường dẫn thuộc loại code khác.
4. Suppress finding cụ thể với giải thích.
5. Chấp nhận rủi ro có thời hạn và owner.
6. Xin thêm context vì chưa đủ bằng chứng.

### Bước 5 — Kiểm tra tác động

Chạy lại rule trên vùng liên quan; xác minh finding mục tiêu đã được xử lý và rule khác vẫn chạy. Kiểm tra CI để chắc suppression không vô tình tắt cả category hoặc repository.

## 5. Điều chỉnh threshold có căn cứ

Threshold là điểm bắt đầu cho review, không phải hằng số tự nhiên. Mỗi codebase có convention, ngôn ngữ, framework và độ trưởng thành khác nhau.

### 5.1. Ví dụ complexity threshold

Giả sử tool báo method có cyclomatic complexity lớn hơn 10. Một số handler có switch theo 12 loại event nhưng các nhánh đều là mapping đơn giản, test đầy đủ và cùng một protocol contract.

Không nên tự động tăng threshold toàn repo lên 20. Hãy xem các method bị báo có cùng pattern không; xác định nhóm file cụ thể; so sánh với method nghiệp vụ có nhiều nhánh quyết định; nếu cần thì cấu hình scope hẹp hoặc rule riêng; theo dõi finding mới và defect rate.

Nếu một method có nhiều nhánh business policy độc lập, complexity là tín hiệu cần refactor ngay cả khi threshold bị vượt ít.

### 5.2. Chọn threshold theo phân phối và khả năng xử lý

Có thể xem histogram/percentile của metric để hiểu baseline:

- Median cho biết vùng điển hình.
- P90/P95 cho biết đuôi phân phối.
- Số finding mới mỗi tuần cho biết workload review.
- Số finding được xác nhận true positive cho biết signal quality.

Không đặt threshold chỉ để 90% code hiện tại pass. Nếu toàn bộ legacy có metric xấu, threshold cao sẽ hợp thức hóa vấn đề. Dùng baseline để quản lý nợ cũ và giữ rule chặt cho code mới.

### 5.3. Threshold phải có rationale

Một cấu hình tốt giải thích vì sao chọn ngưỡng, scope nào áp dụng, metric tính theo method/class/file/package, khi nào xem xét lại và ai sở hữu policy.

Ví dụ ghi chú: Rule method-complexity áp dụng cho production source. Ngưỡng 12 được chọn sau khi review các method trên 10 và xác nhận nhóm handler có branch mapping rõ ràng; method chứa business decision vẫn phải review theo semantics. Xem lại sau hai sprint dựa trên finding mới và defect rate. Đây là ví dụ, không phải ngưỡng khuyến nghị chung.

## 6. Điều chỉnh severity và confidence

Severity biểu thị mức tác động nếu finding đúng; confidence biểu thị khả năng detector nhận diện đúng pattern. Hai khái niệm không nên trộn.

| Severity | Ý nghĩa tham khảo | Ví dụ |
| --- | --- | --- |
| Blocker/Critical | Rủi ro cao, cần xử lý trước merge/release theo policy. | Security-sensitive path có defect chắc chắn. |
| High | Tác động lớn hoặc dễ gây regression. | Shared policy bị nhân bản ở nhiều nơi quan trọng. |
| Medium | Tăng chi phí thay đổi, cần lên kế hoạch. | Class có nhiều lý do thay đổi đã xác nhận. |
| Low/Info | Gợi ý cải thiện, không nhất thiết chặn. | Method hơi dài nhưng cohesive, test tốt. |

Không nâng mọi code smell lên Critical. Nếu mọi finding đều chặn, team sẽ tìm cách tắt rule. Một cảnh báo xuất hiện thường xuyên không vì thế mà severity thấp; hãy xem impact. Confidence thấp cần xác minh thủ công, không auto-suppress.

## 7. Scope: production, test, generated và vendor code

| Scope | Rule thường hữu ích | Lưu ý |
| --- | --- | --- |
| Production source | Complexity, duplication, architecture, bug/security. | Đây thường là scope chính. |
| Unit/integration tests | Assertion quality, flaky patterns, duplication chọn lọc. | Test setup dài không đồng nghĩa production smell. |
| Generated code | Syntax/build/security theo yêu cầu. | Thường exclude khỏi maintainability metric nếu team không sửa trực tiếp. |
| Vendor/third-party | License/security/version scanning. | Không sửa trực tiếp như source nội bộ; cập nhật dependency. |
| Migration/scripts | Safety, idempotency, destructive operation checks. | LOC/complexity có thể cần policy khác. |
| Examples/fixtures | Correctness và security cần thiết. | Tránh để fixture làm nhiễu metric production. |

Exclude scope phải cụ thể. Ví dụ exclude src/generated/** không có nghĩa exclude mọi folder tên generated nếu có source viết tay quan trọng. Review glob pattern và file list thực tế.

## 8. False positive: xử lý đúng mức

### 8.1. Khi nào thật sự là false positive?

- Tool không phân tích được macro/generated syntax và báo dependency không tồn tại.
- Duplication detector gộp hai block giống cấu trúc nhưng domain semantics độc lập.
- Rule không nhận biết framework annotation đã bảo đảm invariant.
- Line mapping/source map trỏ vào đoạn code không còn tương ứng.
- Rule áp dụng cho production nhưng finding nằm trong fixture được policy loại trừ.

### 8.2. Khi nào không phải false positive?

- Method dài nhưng team không muốn refactor.
- Test hiện tại pass nhưng không có test cho branch quan trọng.
- Code khó hiểu nhưng chưa có bug.
- Legacy code có quá nhiều cảnh báo.
- Refactor tốn thời gian trong sprint này.

Đó có thể là accepted risk hoặc deferred work, không phải false positive.

### 8.3. Ưu tiên sửa rule/scope trước suppression cục bộ

Nếu 200 generated files cùng tạo false positive do scope sai, sửa include/exclude rule một lần tốt hơn 200 suppression. Nếu chỉ một call site đặc biệt có lý do, suppression tại vị trí đó phù hợp hơn.

## 9. Suppression và waiver có trách nhiệm

Suppression là cơ chế kỹ thuật để bỏ qua finding; waiver là quyết định có trách nhiệm chấp nhận rủi ro. Không nên coi chúng là một việc.

### 9.1. Thứ tự ưu tiên

1. **Sửa code** nếu finding đúng và rủi ro đáng kể.
2. **Sửa rule/scope** nếu policy chung đang cấu hình sai.
3. **Suppress hẹp** nếu detector sai trong trường hợp cụ thể.
4. **Waive có thời hạn** nếu rủi ro thật nhưng có lý do trì hoãn.

### 9.2. Một suppression tốt cần gì?

- Rule ID chính xác.
- Finding/location cụ thể.
- Lý do có thể kiểm chứng.
- Người/team sở hữu quyết định.
- Link issue/PR/design note nếu có.
- Ngày hết hạn hoặc ngày review.
- Biện pháp giảm rủi ro nếu finding là accepted risk.

Ví dụ comment minh họa; cú pháp suppression thực tế tùy tool:

~~~typescript
// analyzer-disable-next-line complexity
// Reason: maps variants from one versioned external protocol.
// Contract tests cover every known variant and unknown-event behavior.
// Owner: platform-integrations. Review: 2027-03-31.
function mapExternalEvent(event: ExternalEvent): InternalEvent {
  return mapKnownEvent(event);
}
~~~

### 9.3. Không suppress cả file hoặc category nếu chỉ có một finding

Ưu tiên suppress một dòng/rule, một method/symbol hoặc exclude một generated path rõ ràng. Chỉ disable toàn file khi limitation áp dụng thật sự cho toàn file và có review date. Không tắt toàn bộ complexity/duplication rule vì một method không phù hợp.

### 9.4. Waiver không phải giấy miễn trừ vĩnh viễn

Waiver cần trigger xem lại: deadline, owner thay đổi, code được sửa, dependency cập nhật hoặc rủi ro tăng. Waiver quá hạn phải vào review queue, không tự động kéo dài vô thời hạn.

## 10. Baseline cho legacy code

Codebase lâu năm có thể có nhiều finding trước khi team bắt đầu cải thiện. Nếu CI chặn mọi finding cũ, team có thể không merge được thay đổi nhỏ. Nếu bỏ qua toàn bộ, code mới tiếp tục xấu đi.

### 10.1. Baseline theo snapshot

Baseline ghi lại findings hiện có tại một commit/version tool: rule ID, file/symbol fingerprint, severity, first-seen commit/date và owner nếu đã xác định. CI có thể so sánh findings mới với baseline và chỉ yêu cầu xử lý new findings.

Baseline cần cập nhật có kiểm soát; không được tự động chấp nhận mọi finding mới khi file thay đổi.

### 10.2. Baseline không thay thế backlog

Finding cũ vẫn có thể là rủi ro. Gắn owner/priority cho nhóm quan trọng, chọn vùng churn cao hoặc thay đổi thường xuyên để refactor trước.

### 10.3. Không reset baseline để làm đẹp số liệu

Regenerate baseline sau mỗi lần CI đỏ có thể làm finding mới biến thành legacy chỉ bằng một commit. Baseline update cần review, ghi lý do và giữ lịch sử.

## 11. Điều chỉnh duplication rule

Duplication detector có thể báo các đoạn code cùng cấu trúc. Trước khi Extract Function/Class, xác định hai đoạn có cùng **tri thức cần thay đổi cùng nhau** không.

| Finding | Diễn giải | Quyết định có thể phù hợp |
| --- | --- | --- |
| Hai đoạn cùng validate email syntax. | Có thể là invariant chung. | Shared validator có owner. |
| Hai module cùng có literal 24 nhưng policy khác nhau. | Trùng giá trị, không cùng semantics. | Giữ riêng; đặt tên theo domain. |
| Hai adapter map cùng vendor response. | Có thể là mapping chung. | Extract mapper nếu contract cùng phiên bản. |
| Hai test setup giống nhau. | Có thể là test helper. | Extract nếu test dễ đọc hơn. |
| Hai đoạn if/else giống nhau nhưng quyết định khác. | Structural similarity, domain meaning khác. | Không gom chỉ vì detector báo. |

### 11.1. Điều chỉnh minimum block size

Nếu detector báo các block rất nhỏ như hai dòng logging, threshold thấp có thể tạo noise. Tăng minimum block size có thể hữu ích, nhưng đừng bỏ sót duplication nhỏ của security/business rule quan trọng. Có thể dùng rule chuyên biệt cho pattern nguy hiểm và detector tổng quát cho duplication lớn.

### 11.2. AST/token không thay thế semantics

Text similarity dễ bị nhiễu bởi format/identifier. AST-based detection có thể nhận ra cấu trúc tương tự dù tên biến khác, nhưng vẫn không hiểu semantics hoàn chỉnh. Tool tốt hơn không thay thế review domain.

## 12. Điều chỉnh Long Method, Large Class và complexity rule

### 12.1. Long Method

Trước khi đổi threshold LOC, kiểm tra method có nhiều giai đoạn độc lập không; nhóm biến/local state và dữ liệu được dùng cùng nhau; có thể Extract Function theo ý nghĩa không; callers và tests có bảo vệ behavior không.

Method dài do danh sách mapping generated có thể được xem xét khác với method trộn validation, calculation, persistence và notification.

### 12.2. Large Class

Đừng đặt rule chỉ theo số method. Kết hợp số field/dependency, change churn, co-change và trách nhiệm. Class nhiều method cùng bảo vệ một aggregate invariant có thể cohesive; class nhỏ nhưng có nhiều lý do thay đổi vẫn có thể mắc smell.

### 12.3. Complexity

Cyclomatic complexity hữu ích để ước tính số path cần test, nhưng branch count không nói hết độ khó hiểu. Cognitive complexity bổ sung tín hiệu về nesting/flow. Đọc cả hai cùng tests và domain branching.

### 12.4. Rule theo scope

Nếu framework handler có boilerplate lặp lại, có thể exclude một generated section hoặc áp threshold khác cho adapter. Không dùng exclusion chung cho mọi file tên Handler; production business handler vẫn cần được kiểm tra.

## 13. Kiểm soát thay đổi cấu hình

Cấu hình analyzer cũng là code và cần review.

### 13.1. Version pinning

Pin tool/plugin version trong CI để cùng commit không thay kết quả vì máy developer tự cập nhật plugin. Khi nâng version:

1. Đọc release notes.
2. Chạy trên baseline branch và branch hiện tại.
3. Phân loại finding mới/biến mất.
4. Điều chỉnh cấu hình có rationale.
5. Ghi lại tool version và baseline change.

### 13.2. Review config như source code

Mỗi PR đổi config cần nêu rule nào thay đổi; scope/threshold/severity đổi thế nào; finding nào bị ảnh hưởng; rule khác có bị disable gián tiếp không; false positive nào được giải quyết; rủi ro nào có thể bị bỏ sót; ai review và khi nào xem lại.

### 13.3. Không để local và CI khác nhau không giải thích

IDE có thể dùng config local để feedback nhanh; CI là enforcement source of truth. Nếu hai môi trường khác nhau, ghi rõ vì sao và bảo đảm developer có thể chạy cùng rule set trước khi push.

## 14. Đo chất lượng cảnh báo

Không đánh giá analyzer chỉ bằng số finding giảm. Dashboard xanh có thể do code tốt lên, nhưng cũng có thể do rule bị tắt.

| Metric | Cách hiểu | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **New findings** | Finding mới theo commit/PR. | Chuẩn hóa theo LOC/change volume. |
| **Confirmed true-positive rate** | Tỷ lệ finding được review xác nhận có vấn đề. | Reviewer có thể phân loại không nhất quán. |
| **False-positive rate** | Tỷ lệ finding không phù hợp. | Phải định nghĩa rõ denominator. |
| **Time to triage** | Thời gian từ lúc báo đến quyết định. | Finding đơn giản và phức tạp khác nhau. |
| **Time to resolve** | Thời gian đến khi fix/waive/close. | Waiver không tính như fix. |
| **Suppression count/age** | Số ngoại lệ và thời gian tồn tại. | Count thấp không chứng minh hợp lý. |
| **Recurrence rate** | Smell quay lại sau refactor. | Có thể root cause chưa giải quyết. |
| **Signal-to-noise** | Tỷ lệ cảnh báo có hành động hữu ích. | Cần lấy mẫu review. |
| **Rule coverage** | Scope thực sự được phân tích. | Exclusion rộng làm metric giả tốt. |

### 14.1. Định nghĩa mẫu số rõ ràng

\[
\text{FPR} = \frac{\text{False-positive findings reviewed}}{\text{All findings reviewed}} \times 100\%
\]

Đây là tỷ lệ trên **findings đã review**, không phải mọi finding analyzer phát ra. Nếu chỉ review cảnh báo dễ, tỷ lệ không đại diện toàn bộ hệ thống.

### 14.2. Theo dõi trend, không chỉ snapshot

Quan sát theo sprint/release: new findings, suppression quá hạn, rule có false-positive rate cao, thời gian triage, smell tái xuất và change impact ở module churn cao.

Không dùng ranking team/developer theo số finding. Điều đó khuyến khích né rule hoặc không báo vấn đề.

## 15. Ví dụ review một finding từ đầu đến cuối

Giả sử analyzer báo complexity > 12 trong ExternalEventMapper.map().

### 15.1. Kiểm tra

- Finding nằm trong adapter tích hợp event provider.
- Method có switch trên 14 event type.
- Mỗi nhánh chỉ map schema field sang internal event type.
- Schema provider là nguồn sinh type; mapping phải giữ đầy đủ event variants.
- Contract test có test cho từng event type và unknown event.
- Các nhánh không thực hiện business policy hay side effect.

### 15.2. Phân loại

Không đủ cơ sở gọi đây là false positive chỉ vì method là adapter. Complexity metric phản ánh nhiều path thực sự, nhưng độ khó hiểu có thể thấp do switch phẳng và mapping tuyến tính.

Có thể là **accepted risk** nếu reviewer xác nhận các nhánh thuộc một contract mapping duy nhất, test cover từng variant, method không chứa quyết định nghiệp vụ độc lập và không có churn/bug evidence cho thấy khó bảo trì.

Nếu branch tăng thường xuyên hoặc mapping chứa nhiều policy, cần refactor thành handler map/registry hoặc tách mapping theo nhóm event.

### 15.3. Ghi quyết định

~~~text
Rule: complexity
Finding: ExternalEventMapper.map
Decision: ACCEPTED_RISK
Reason: Flat mapping of one versioned external schema; no independent business decisions.
Evidence: Contract tests cover all known variants and unknown-event behavior.
Owner: platform-integrations
Review date: 2027-03-31
Trigger: New event variants or repeated mapping defects.
~~~

Review date/owner là dữ liệu ví dụ. Trong repository thật, ghi theo convention của team và gắn link test/issue/PR.

## 16. Tình huống đối chiếu

### A — Generated code bị báo Long Method

Code sinh tự động có method dài theo schema. Nếu team không sửa trực tiếp, có thể exclude khỏi maintainability rule; vẫn giữ build/security checks phù hợp và theo dõi generator version.

### B — Method nghiệp vụ dài bị xin suppress

Method trộn eligibility, pricing và email. Đây là true positive cần refactor hoặc work item; sprint bận là lý do trì hoãn, không làm finding sai.

### C — Hai policy cùng dùng literal 24

Reminder window và cancellation cutoff cùng giá trị nhưng owner khác. Duplication detector báo; kiểm tra semantics trước khi gom.

### D — Complexity cao do parser

Parser có nhiều branch theo grammar. Có thể là complexity cần thiết; đánh giá bằng grammar, test coverage, generated source và change frequency.

### E — Complexity cao do nhiều business rule

Method tính giá chứa eligibility, discount, tax, refund và notification. Nhiều change axis là bằng chứng cần tách; hạ threshold không giải quyết root cause.

### F — Một finding cũ trong legacy

Baseline ghi nhận finding trước ngày enforcement. Không chặn mọi PR vì nợ cũ, nhưng giữ owner/priority và không cho finding mới tăng.

### G — Suppression toàn file

Một method false positive nhưng directive tắt rule cho cả file. Thu hẹp suppression hoặc cấu hình scope chính xác hơn.

### H — Rule thay đổi không có review

Threshold tăng và CI xanh nhưng không ai biết bao nhiêu finding bị che. Yêu cầu config diff, before/after report và rationale.

### I — Severity Critical cho mọi smell

Team bỏ qua cảnh báo vì tất cả đều block. Phân severity theo impact và confidence, giữ blocker cho rủi ro thực sự cao.

### J — False positive do framework

Analyzer không nhận annotation bảo vệ transaction và báo missing boundary. Xác minh framework semantics, cập nhật rule/plugin nếu có hỗ trợ hoặc suppression hẹp có test.

### K — Duplication do copy policy

Hai service tự tính cùng eligibility rule. Đây là duplication tri thức có nguy cơ Shotgun Surgery; tìm một owner và contract dùng chung.

### L — Duplication cấu trúc nhưng khác semantics

Hai workflow có cùng shape nhưng một bên xử lý payment, bên kia xử lý enrollment. Không extract abstraction chỉ vì token similarity.

### M — Test fixture làm nhiễu

Fixture lặp dữ liệu để mỗi test độc lập. Không nhất thiết cần helper chung; có thể exclude duplication rule cho fixture hoặc chỉ extract khi readability tăng.

### N — Suppression không có ngày review

Waiver có thật nhưng không có expiry. Bổ sung owner, review date và trigger; nếu không còn lý do thì xóa suppression và xử lý finding.

### O — Rule coverage giảm

Finding giảm mạnh sau khi exclude toàn bộ src/**. Đây không phải cải thiện chất lượng; kiểm tra file coverage và khôi phục scope.

### P — Analyzer nâng version

Tool mới báo thêm nhiều finding do rule thay đổi. Chạy trên baseline, phân loại thay đổi và cập nhật policy có kiểm soát thay vì suppress hàng loạt.

### Q — False positive được xác nhận lặp lại

Một rule liên tục báo sai cùng framework pattern. Cân nhắc cấu hình rule hoặc upstream fix; không để hàng trăm inline suppressions tồn tại mãi.

### R — Finding đóng nhưng smell tái xuất

Method được Extract Function nhưng trách nhiệm vẫn trộn ở class khác. Recurrence cho thấy root cause hoặc boundary chưa được giải quyết.

## 17. Bài tập tự kiểm tra

### Bài 1 — True positive hay false positive?

Method dài trộn pricing, persistence và email. **Gợi ý:** True positive cần xem xét refactor; sprint bận là lý do trì hoãn, không làm finding sai.

### Bài 2 — Generated source

Method dài do generator tạo. **Gợi ý:** Có thể out-of-scope cho maintainability rule nếu không sửa trực tiếp; vẫn giữ các kiểm tra cần thiết khác.

### Bài 3 — Cùng cấu trúc, khác policy

Hai đoạn validation giống nhau nhưng một áp dụng cho reminder, một cho cancellation. **Gợi ý:** Xác minh semantics/owner; không gom theo token similarity.

### Bài 4 — Threshold tăng

CI giảm finding sau khi complexity threshold tăng gấp đôi. **Gợi ý:** Không đủ chứng minh code tốt hơn; cần before/after findings và rationale.

### Bài 5 — Accepted risk

Adapter có switch phẳng trên schema versioned, test mọi variant. **Gợi ý:** Có thể accepted risk với evidence, owner, review date và trigger.

### Bài 6 — False positive

Rule không nhận framework annotation và báo thiếu transaction. **Gợi ý:** Kiểm tra framework semantics; chỉnh rule hoặc suppression hẹp, kèm test.

### Bài 7 — Suppress toàn file

Chỉ một method bị báo sai. **Gợi ý:** Thu hẹp directive tới finding cụ thể; không tắt category toàn file.

### Bài 8 — Baseline legacy

Repository có 500 finding cũ. **Gợi ý:** Snapshot baseline, chặn finding mới, ưu tiên nợ cũ theo risk/churn; không xóa baseline để làm đẹp.

### Bài 9 — False-positive rate

Team tính false positive trên tất cả finding nhưng chỉ review một phần. **Gợi ý:** Mẫu số phải là findings đã review; mô tả sampling bias.

### Bài 10 — Severity

Một smell medium được đặt Critical để buộc team sửa. **Gợi ý:** Severity phản ánh impact/confidence; dùng owner/deadline thay vì thổi phồng mức độ.

### Bài 11 — Rule coverage

Finding giảm sau khi exclude toàn bộ production source. **Gợi ý:** Kiểm tra coverage; dashboard xanh do analyzer không chạy trên code cần kiểm tra.

### Bài 12 — Suppression quá hạn

Waiver đã qua review date. **Gợi ý:** Đưa vào queue xem lại, xác nhận risk/owner; không tự gia hạn.

### Bài 13 — Duplicate policy

Hai service có copy eligibility rule và đã lệch kết quả. **Gợi ý:** True positive; tìm owner của policy và test contract.

### Bài 14 — Tool nâng version

Một bản plugin mới thêm rule và báo 80 findings. **Gợi ý:** Pin/version diff, chạy baseline, phân loại và rollout có kiểm soát.

### Bài 15 — Finding lặp lại

Refactor một method nhưng smell tái xuất ở service khác. **Gợi ý:** Xem root cause, ownership và boundary; không chỉ đóng alert cũ.

### Bài 16 — Local và CI khác nhau

IDE không báo nhưng CI báo. **Gợi ý:** So tool version/config/scope; xác định CI là source of truth và cung cấp cách chạy local tương đương.

### Bài 17 — Chỉ số giảm nhưng bug tăng

Complexity trung bình giảm nhưng defect rate tăng. **Gợi ý:** Không tối ưu metric riêng; xem thay đổi test, semantics, review và incident.

### Bài 18 — Suppression hợp lệ?

Developer thêm disable all không có lý do. **Gợi ý:** Không chấp nhận; cần rule-specific scope, rationale, owner và expiry hoặc sửa code.

## 18. Mẫu ghi chú xử lý cảnh báo

~~~text
Rule ID:
Tool/version:
File/symbol:
Commit/PR:
Classification: TRUE_POSITIVE | FALSE_POSITIVE | ACCEPTED_RISK | NEEDS_CONTEXT | OUT_OF_SCOPE
Evidence:
Caller/domain context:
Decision: FIX | CONFIGURE | SUPPRESS | WAIVE | INVESTIGATE
Scope of exception:
Risk/impact:
Mitigation/tests:
Owner:
Issue/PR link:
Review date:
Expiry/trigger:
Verification command/result:
~~~

### 18.1. Checklist trước khi duyệt suppression/config PR

- [ ] Rule ID và tool version được xác định?
- [ ] Finding đã được xác minh ở đúng commit/file/symbol?
- [ ] Đã đọc caller, tests, invariant và change context?
- [ ] Phân biệt false positive với accepted risk?
- [ ] Threshold/severity/scope có rationale và dữ liệu?
- [ ] Suppression có phạm vi nhỏ nhất?
- [ ] Có owner, link evidence, review date và expiry/trigger?
- [ ] Baseline update không hấp thụ finding mới ngoài ý muốn?
- [ ] CI vẫn chạy rule cần thiết trên production source?
- [ ] Đã xác minh finding mục tiêu và các rule lân cận sau thay đổi?
- [ ] Metric dashboard không bị cải thiện giả do giảm coverage?

## 19. Ghi nhớ

- **Tool phát hiện tín hiệu, người review xác minh ngữ cảnh.** Complexity, LOC và duplication không tự kết luận smell.
- **Phân loại đúng trước khi xử lý:** true positive, false positive, accepted risk, needs context và out-of-scope có hành động khác nhau.
- **Điều chỉnh threshold bằng bằng chứng:** phân phối metric, workload, true-positive rate, churn và defect history; không chỉ để CI xanh.
- **Severity phản ánh impact; confidence phản ánh độ chắc chắn của detector.** Không dùng Critical cho mọi warning.
- **Scope phải rõ:** production, tests, generated, vendor, migration và fixture có nhu cầu rule khác nhau.
- **Suppression phải hẹp và giải thích được:** rule ID, lý do, evidence, owner, issue/link, review date và expiry/trigger.
- **Baseline quản lý legacy, không miễn trừ code mới.** Cập nhật baseline cần review và giữ lịch sử.
- **Đo chất lượng bằng signal-to-noise và hành động thực:** thời gian triage, recurrence, suppression age, coverage và defect trend.
- **Mọi thay đổi config là thay đổi policy.** Pin tool version, review diff và xác minh rule không bị disable ngoài ý muốn.

Khi một cảnh báo gây tranh luận, hãy hỏi: **“Tool đã đo chính xác điều gì?”, “Bằng chứng nào cho thấy đây là false positive hay accepted risk?”, “Phạm vi ngoại lệ nhỏ nhất là gì và ai sẽ xem lại?”**. Một quyết định có giải thích giúp team tin vào cảnh báo hữu ích, sửa đúng rủi ro và giữ chất lượng phân tích theo thời gian.
