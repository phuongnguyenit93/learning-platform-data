# Lập hồ sơ trước và sau gồm dấu hiệu, giả thuyết, thay đổi và bằng chứng

> **Chương:** Tình huống và thực hành  
> **Trọng tâm:** Nhận diện code smell chỉ là điểm bắt đầu. Để biết một refactor có giải quyết đúng vấn đề hay không, cần lưu lại dấu hiệu quan sát được, giả thuyết về nguyên nhân, ngữ cảnh và baseline trước khi sửa; sau đó ghi chính xác thay đổi, kết quả kiểm chứng và giới hạn của bằng chứng. Bài học hướng dẫn lập hồ sơ có thể tái lập, phân biệt quan sát với suy luận, liên kết thay đổi với giả thuyết, so sánh trước/sau trong cùng điều kiện và rút ra kết luận vừa đủ. Hồ sơ tốt giúp reviewer hiểu quyết định, team sau này đánh giá hiệu quả và tránh lặp lại những refactor dựa trên cảm giác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Ghi nhận smell bằng dấu hiệu cụ thể từ code, callers, lịch sử thay đổi, tests và runtime.
2. Viết giả thuyết có thể kiểm chứng, nêu nguyên nhân dự kiến và tác động nếu đúng.
3. Tạo baseline trước refactor gồm scope, behavior, dependency, metric và rủi ro liên quan.
4. Ghi change log nối từng thay đổi với giả thuyết và tiêu chí chấp nhận.
5. Thu thập bằng chứng sau refactor từ test, code search, dependency graph, metric và vận hành khi phù hợp.
6. So sánh trước/sau mà không nhầm tương quan với quan hệ nhân quả hoặc che giấu giới hạn.
7. Hoàn thiện một evidence dossier ngắn gọn để review, bàn giao và theo dõi quyết định.

## 1. Vì sao cần một hồ sơ trước và sau?

Một PR có thể nói “Extract Class để sửa Large Class” nhưng người review vẫn chưa biết:

- Class lớn vì nhiều field/method hay vì nhiều lý do thay đổi?
- Caller nào bị ảnh hưởng và trách nhiệm nào đang trộn?
- Giả thuyết nào cho rằng việc tách class sẽ giảm change coupling?
- Behavior nào phải giữ nguyên?
- Test nào chứng minh điều đó?
- Sau thay đổi, dependency có thực sự giảm hay chỉ chuyển sang facade khác?

Nếu không có hồ sơ, team thường dùng diff làm bằng chứng duy nhất. Diff cho biết code đã đổi; nó không tự chứng minh smell ban đầu có thật, giả thuyết đúng hay kết quả tốt hơn.

Một hồ sơ hữu ích kết nối bốn phần:

1. **Dấu hiệu (signal):** điều quan sát được, có vị trí và nguồn.
2. **Giả thuyết (hypothesis):** cách giải thích dấu hiệu và dự đoán có thể kiểm tra.
3. **Thay đổi (change):** hành động được chọn để kiểm tra giả thuyết.
4. **Bằng chứng (evidence):** kết quả trước/sau, gồm điều đạt, điều chưa đạt và giới hạn.

Không cần biến mọi refactor nhỏ thành báo cáo dài. Mức độ hồ sơ nên tương xứng với blast radius, độ bất định, chi phí và rủi ro của thay đổi.

## 2. Phân biệt dấu hiệu, giả thuyết và kết luận

| Thành phần | Ví dụ | Điều chưa thể kết luận |
| --- | --- | --- |
| **Dấu hiệu** | ReportService có 14 dependency và 6 nhóm method liên quan export, email, persistence. | Chưa chứng minh class có nhiều responsibility độc lập. |
| **Giả thuyết** | Export và notification thay đổi vì lý do khác với calculation; tách boundary sẽ giảm change coupling. | Chưa biết nếu chưa xem lịch sử PR và callers. |
| **Kết luận** | Sau refactor, thay đổi rounding chỉ sửa calculator và test của nó; export/email không đổi. | Chỉ kết luận trong scope và mẫu thay đổi đã quan sát. |

### 2.1. Dấu hiệu phải quan sát được

Viết “code khó đọc” là cảm nhận. Viết “method buildReport() có ba nhánh xử lý database failure, bốn nhánh format CSV và gọi trực tiếp mail SDK; 5 PR gần nhất sửa phần export không liên quan calculation” giúp người khác kiểm tra.

Dấu hiệu có thể đến từ source code (method/class size, branch, field, import, dependency), call graph (callers, fan-in/fan-out, shared state), version control (churn, co-change, commit/PR history), tests (fixture phức tạp, mock nhiều dependency, flaky hoặc thiếu branch), runtime (latency, error rate, resource usage, duplicate event) và team workflow (nhiều owner phải phối hợp cho một thay đổi nhỏ).

Metric là tín hiệu để chọn vùng xem xét. Không dùng một con số duy nhất làm kết luận về design.

### 2.2. Giả thuyết phải có thể bị bác bỏ

Một giả thuyết tốt nêu nguyên nhân dự kiến, hậu quả quan sát được, thay đổi có thể kiểm tra, kết quả nào ủng hộ giả thuyết và kết quả nào bác bỏ hoặc buộc sửa giả thuyết.

Ví dụ:

> Giả thuyết: ReportService có nhiều responsibility vì calculation, persistence và export thay đổi độc lập. Nếu tách calculation thành policy thuần và export thành adapter, thay đổi rounding sẽ không còn cần sửa persistence/export. Giả thuyết được ủng hộ nếu một thay đổi rounding mẫu chỉ tác động calculator và test của nó, trong khi output contract giữ nguyên.

Giả thuyết này có thể bị bác bỏ nếu caller vẫn phải sửa export hoặc calculation vẫn phụ thuộc persistence.

## 3. Chọn phạm vi hồ sơ

Trước khi thu thập dữ liệu, xác định module/package và file liên quan; smell hoặc vấn đề đang điều tra; callers/consumers trực tiếp và gián tiếp; behavior/API/data contract phải giữ; khoảng thời gian lịch sử dùng để đánh giá churn; môi trường/test suite cần cho verification.

Không mở rộng hồ sơ sang toàn repository nếu câu hỏi chỉ liên quan một module. Ngược lại, không giới hạn scope ở một class nếu thay đổi API ảnh hưởng consumer bên ngoài.

### 3.1. Ghi rõ thời điểm và phiên bản

Baseline cần commit SHA hoặc branch, ngày thu thập, phiên bản analyzer/test tool và cấu hình liên quan. Nếu không, lần so sánh sau có thể khác do code, tool hoặc scope đã thay đổi.

### 3.2. Chọn khoảng lịch sử có lý do

Ví dụ xem 3–6 tháng PR history để tìm co-change. Đây chỉ là khoảng tham khảo; sản phẩm release hàng năm hoặc module ít thay đổi có thể cần khoảng dài hơn. Ghi rõ vì sao chọn khoảng đó và những thay đổi nào nằm ngoài dữ liệu.

## 4. Hồ sơ trước refactor: baseline

Một baseline tốt mô tả hiện trạng đủ để kiểm tra giả thuyết, không cố thu thập mọi thứ.

### 4.1. Baseline cấu trúc

Ghi class/method và trách nhiệm đang nhận diện; dependency chính, concrete types và shared state; callers và public API; data flow/error flow có liên quan; các vùng thường phải sửa cùng nhau.

| Thành phần | Hiện trạng |
| --- | --- |
| ReportService.build() | Đọc dữ liệu, tính rate, tạo CSV, gửi email. |
| Persistence | Gọi concrete ProgressRepository. |
| Export | Gọi CsvFormatter và ghi file trực tiếp. |
| Notification | Gọi MailClient trực tiếp. |
| Consumers | HTTP controller và scheduled job. |

### 4.2. Baseline lịch sử thay đổi

Không chỉ đếm commit. Đọc một mẫu PR để tìm thay đổi nào thường chạm nhiều trách nhiệm, file nào thường co-change, regression nào liên quan dependency/copy policy và việc sửa một rule có cần phối hợp nhiều owner không.

Chú ý commit lớn có thể làm méo số liệu. Ghi cách chọn mẫu và giới hạn của history.

### 4.3. Baseline behavior

Liệt kê output với input bình thường và boundary; empty/missing data semantics; validation, authorization và error codes; side effects, transaction và ordering; serialization/rounding/timezone; public API và compatibility.

Nếu behavior chưa rõ, ghi UNKNOWN và tạo characterization test hoặc spike trước khi refactor sâu.

### 4.4. Baseline metric

| Metric | Baseline minh họa | Ghi chú |
| --- | ---: | --- |
| Dependencies của ReportService | 9 | Đếm constructor dependencies theo scope đã định. |
| Direct responsibilities được nhận diện | 4 | Phân loại theo use case, cần review định tính. |
| Complexity của build() | 17 | Ghi analyzer/version/rule. |
| PR mẫu phải sửa đồng thời export và calculation | 4/6 | Mẫu 6 PR gần nhất, không đại diện toàn bộ lịch sử. |

Các số liệu là ví dụ minh họa, không phải dữ liệu đo của repository thật. Khi lập hồ sơ thực tế, ghi giá trị, công cụ, phạm vi và ngày đo.

## 5. Xây dựng giả thuyết tốt

### 5.1. Công thức giả thuyết

Có thể dùng cấu trúc:

> Vì **[nguyên nhân dự kiến]**, khi **[loại thay đổi]** xảy ra, **[chi phí/tác động]** xuất hiện. Nếu **[can thiệp cụ thể]**, ta dự đoán **[kết quả quan sát được]** mà vẫn giữ **[behavior invariant]**.

### 5.2. Ví dụ theo từng smell

| Smell | Giả thuyết | Cách kiểm chứng |
| --- | --- | --- |
| Long Method | Method trộn validation và persistence khiến thay đổi validation phải sửa code lưu dữ liệu. | Theo dõi một change scenario và test hai trách nhiệm độc lập. |
| Large Class | Class có hai nhóm lý do thay đổi và hai nhóm consumer khác nhau. | Đọc PR/co-change, callers và ownership. |
| Duplicate Code | Các bản copy là cùng một business policy nên có thể lệch. | So sánh semantics, lịch sử sửa và contract tests. |
| Feature Envy | Method dùng nhiều dữ liệu/hành vi của object khác và thay đổi cùng object đó. | Xem data access, callers và change history. |
| Shotgun Surgery | Một policy change cần sửa nhiều file/module. | Theo dõi một change request qua PR và dependency graph. |
| Primitive Obsession | Nhiều caller lặp lại validation cho cùng một khái niệm. | Tìm validation duplication và input invalid đi sâu vào domain. |

Không bắt buộc phải refactor ngay khi giả thuyết được ủng hộ. Có thể cần thêm evidence về cost/risk và so sánh phương án.

### 5.3. Giả thuyết đối nghịch

Để tránh confirmation bias, ghi ít nhất một cách giải thích khác:

- Method dài vì mapping generated/schema contract, không phải nhiều responsibility.
- Các đoạn code giống nhau có domain policy khác nhau.
- Nhiều file cùng đổi vì một feature cross-cutting, không phải module boundary sai.
- Test cần nhiều mock vì integration boundary thực sự có nhiều dependency, không phải class thiết kế tệ.

Hồ sơ tốt ghi cả evidence ủng hộ và evidence phản bác.

## 6. Kế hoạch thay đổi gắn với giả thuyết

Mỗi thay đổi nên liên kết với một giả thuyết hoặc acceptance criterion. Tránh refactor nhiều thứ cùng lúc khiến không biết thay đổi nào tạo kết quả.

| Bước | Thay đổi | Giả thuyết được kiểm tra | Behavior cần giữ |
| --- | --- | --- | --- |
| 1 | Thêm characterization tests. | Behavior cũ có thể được mô tả rõ. | Output/error contract. |
| 2 | Extract CompletionRateCalculator. | Calculation độc lập persistence. | Công thức và rounding. |
| 3 | Inject ProgressReader port. | Core không cần biết ORM. | Empty/not-found/error semantics. |
| 4 | Chuyển export sang adapter. | Export không phải trách nhiệm calculation. | CSV schema và encoding. |
| 5 | Chạy caller/contract tests. | Consumer không cần biết implementation mới. | Public API compatibility. |

### 6.1. Thay đổi nhỏ giúp attribution rõ hơn

Nếu cùng lúc đổi thuật toán, API, schema và deployment topology, khi test fail khó xác định nguyên nhân. Chia thay đổi thành bước có thể kiểm tra độc lập khi rủi ro cho phép.

Không chia nhỏ máy móc nếu điều đó tạo trạng thái trung gian không hợp lệ. Ghi dependency giữa các bước và điểm an toàn để dừng.

## 7. Change log: ghi điều đã làm, không chỉ điều dự định

Change log nên phản ánh diff thực tế:

| Mục | Nội dung cần ghi |
| --- | --- |
| Commit/PR | Link hoặc identifier chính xác. |
| Files/components | Thành phần đã thay đổi. |
| Structural change | Extract, Move, Replace, Introduce port/adapter, Remove duplicate. |
| Behavior change | Không đổi hoặc thay đổi đã được phê duyệt. |
| Compatibility | Adapter/versioning/deprecation nếu có. |
| Tests | Test mới, test chạy và kết quả. |
| Deviation | Khác với plan ban đầu và lý do. |
| Residual risk | Điều còn chưa được xác minh. |

Ví dụ:

~~~text
PR: refactor/report-calculation
Change: Extract CompletionRateCalculator from ReportService.
Change: Replace concrete repository dependency with ProgressReader port.
Behavior: Formula, rounding and response schema unchanged.
Tests added: calculator boundary tests and repository contract tests.
Deviation: Notification adapter not moved in this PR; no dependency on calculation extraction.
Residual risk: External scheduled consumer not covered by repository integration test.
~~~

Không ghi “đã tách toàn bộ responsibility” nếu notification/export vẫn nằm trong class. Mô tả đúng phạm vi đã hoàn thành.

## 8. Bằng chứng sau refactor

Bằng chứng nên trả lời trực tiếp giả thuyết và acceptance criteria.

### 8.1. Test evidence

Ghi test nào đã chạy, phạm vi, kết quả và test nào chưa chạy: unit tests cho policy/value object; contract tests cho port/adapter; integration tests cho persistence/provider; regression tests cho behavior cũ; concurrency/performance tests nếu refactor chạm runtime.

Test xanh chỉ chứng minh những behavior mà test thực sự cover. Không suy rộng từ một unit test sang toàn bộ caller.

### 8.2. Structural evidence

Kiểm tra core còn import infrastructure package không; consumer nào đã chuyển sang contract mới; duplicate logic còn ở đâu trong scope; dependency cycle có phát sinh không; API mới có thêm complexity cho caller không; abstraction mới có ownership/behavior rõ hay chỉ forward call.

Có thể dùng code search hoặc dependency graph, nhưng ghi chính xác query/scope và giới hạn công cụ.

### 8.3. History evidence

Sau một thời gian, theo dõi các thay đổi tương tự: một policy update còn phải sửa bao nhiêu file; có giảm co-change giữa module không; PR review/cycle time thay đổi thế nào; defect/rollback liên quan có giảm không.

Ngay sau merge thường chưa đủ dữ liệu để kết luận các metric dài hạn. Ghi PENDING và review lại sau một số change events hoặc chu kỳ phù hợp.

### 8.4. Runtime evidence

Nếu thay đổi ảnh hưởng runtime, so sánh latency, error rate, throughput, resource usage, cache freshness và retry. Dùng cùng môi trường/traffic profile khi có thể; ghi khác biệt nếu điều kiện không tương đương.

## 9. So sánh trước và sau

| Tiêu chí | Trước | Sau | Bằng chứng/kết luận |
| --- | --- | --- | --- |
| Calculation ownership | Trong ReportService. | CompletionRateCalculator. | Code search và dependency review. |
| Database coupling | Concrete repository. | ProgressReader port. | Core import graph không chứa ORM. |
| Export responsibility | Cùng class với calculation. | Adapter riêng. | Call graph và tests. |
| Formula copies | Hai bản copy trong scope. | Một policy owner. | Search + consumer contract tests. |
| Behavior | Output/error cases baseline. | Kết quả tương đương. | Characterization/regression tests. |
| Change cost | PR mẫu chạm nhiều file. | Cần quan sát các lần sửa tiếp theo. | PENDING, chưa đủ dữ liệu. |

Không dùng PENDING như thất bại hoặc thành công. Nó thể hiện rằng cần thời gian hoặc một change event để đo.

### 9.1. Dùng cùng cách đo

So sánh metric chỉ hợp lệ khi giữ cùng tool/version, rule/configuration, scope/file set, đơn vị/cách tính và môi trường/traffic profile đối với runtime metric.

Nếu analyzer đã đổi version, chạy lại baseline bằng version mới hoặc ghi rõ không thể so sánh trực tiếp.

### 9.2. Không đánh đồng correlation với causation

PR nhỏ hơn sau refactor có thể do feature đơn giản hơn, team khác hoặc ít thay đổi hơn. Muốn kết luận refactor giảm change cost, cần xem nhiều change events tương tự và các yếu tố gây nhiễu.

## 10. Đánh giá giả thuyết: được ủng hộ, bác bỏ hay chưa rõ?

| Kết quả | Ý nghĩa | Cách ghi |
| --- | --- | --- |
| **Supported** | Evidence phù hợp với dự đoán trong scope. | Nêu evidence và giới hạn. |
| **Rejected** | Evidence mâu thuẫn với dự đoán. | Nêu điều gì bác bỏ và hướng điều chỉnh. |
| **Inconclusive** | Thiếu test/data hoặc kết quả nhiễu. | Ghi phần chưa biết và kế hoạch thu thập thêm. |
| **Partially supported** | Một phần dự đoán đúng, phần khác không. | Tách kết luận theo criterion. |

Ví dụ: tách calculator giúp test độc lập và bỏ dependency ORM khỏi core, nhưng caller vẫn phải thay đổi vì response mapping chưa ổn định. Kết luận có thể là supported về dependency direction, inconclusive về caller stability.

Không ép mọi hồ sơ kết thúc bằng “refactor thành công”. Một giả thuyết bị bác bỏ sớm cũng là kết quả hữu ích nếu giúp tránh một abstraction không cần thiết.

## 11. Hồ sơ cho một số code smell thường gặp

### 11.1. Long Method

**Dấu hiệu:** method trộn nhiều giai đoạn, state/local variables không liên quan, nhiều nhóm branch.

**Giả thuyết:** các nhóm logic có thể thay đổi độc lập và có thể tách thành operation có tên theo ý nghĩa.

**Baseline:** callers, branches, behavior, test coverage, complexity và side effects.

**Sau thay đổi:** test từng operation, kiểm tra orchestration, thứ tự side effect và readability của call flow.

### 11.2. Large Class

**Dấu hiệu:** nhiều dependency, nhóm method/field khác mục đích, class cùng đổi vì nhiều loại yêu cầu.

**Giả thuyết:** class có nhiều responsibility owner và có thể tách theo change axis.

**Baseline:** co-change, fan-in/fan-out, callers, data ownership và invariant.

**Sau thay đổi:** mỗi class có responsibility rõ, dependency direction hợp lý, không tạo coordinator god object mới.

### 11.3. Duplicate Code

**Dấu hiệu:** nhiều block cùng business decision hoặc cùng quy trình biến đổi.

**Giả thuyết:** các bản copy cần thay đổi đồng thời vì cùng policy.

**Baseline:** so sánh semantics, lịch sử sửa, owner và test của từng copy.

**Sau thay đổi:** một policy owner được dùng đúng nơi; biến thể có lý do riêng vẫn được giữ và đặt tên rõ.

### 11.4. Feature Envy

**Dấu hiệu:** method truy cập nhiều field/operation của object khác.

**Giả thuyết:** behavior thuộc về object dữ liệu đó hoặc một domain collaborator có ownership phù hợp hơn.

**Baseline:** data access, invariants, callers và transaction boundary.

**Sau thay đổi:** behavior nằm đúng owner; không kéo persistence/context dependency vào value/entity một cách máy móc.

### 11.5. Shotgun Surgery

**Dấu hiệu:** một policy change phải sửa nhiều file/module.

**Giả thuyết:** policy bị phân tán hoặc dependency boundary không phản ánh ownership.

**Baseline:** PR history, co-change graph, duplicate policy và consumer contracts.

**Sau thay đổi:** một thay đổi đại diện cần ít nơi sửa hơn mà caller contract và module ownership vẫn rõ.

## 12. Các sai lầm khi lập hồ sơ

| Sai lầm | Vì sao gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Ghi “code khó đọc” làm signal duy nhất. | Không thể kiểm chứng. | Nêu location, behavior, callers và evidence. |
| Viết giả thuyết như kết luận. | Tạo confirmation bias. | Dùng ngôn ngữ dự đoán và điều kiện bác bỏ. |
| Chỉ ghi metric sau refactor. | Không có baseline để so sánh. | Đo trước với cùng scope/tool. |
| Chỉ ghi test xanh. | Không biết test cover điều gì. | Liệt kê test, behavior và giới hạn. |
| Bỏ qua caller ngoài repo. | Có thể phá public contract. | Kiểm tra API/event consumers và deployment. |
| Ghi change log theo ý định. | Không khớp diff thực tế. | Ghi commit/files và deviation. |
| Kết luận causation từ một PR. | Nhiều yếu tố gây nhiễu. | Dùng mẫu change tương tự và ghi uncertainty. |
| Không ghi vấn đề chưa giải quyết. | Người sau tưởng scope đã hoàn tất. | Ghi residual risk, owner và follow-up. |
| Chọn metric dễ đo thay vì đúng câu hỏi. | Tối ưu nhầm mục tiêu. | Map từng metric vào giả thuyết/criterion. |
| Tạo hồ sơ quá nặng cho thay đổi nhỏ. | Tốn thời gian hơn giá trị evidence. | Điều chỉnh mức chi tiết theo risk/blast radius. |

## 13. Ví dụ hồ sơ hoàn chỉnh

### 13.1. Dấu hiệu

- EnrollmentPolicy có ba implementation kiểm tra eligibility ở API, worker và admin.
- Sáu PR gần nhất có bốn PR sửa ít nhất hai bản copy.
- Một regression đã làm API và worker trả kết quả khác nhau.
- Tests của mỗi implementation có fixture và boundary cases khác nhau.

### 13.2. Giả thuyết

Ba implementation đang diễn tả cùng một eligibility policy. Một owner chung với contract tests sẽ giảm số bản copy và ngăn consumer lệch semantics.

Giả thuyết bị bác bỏ nếu khi đọc domain rules phát hiện admin có exception nghiệp vụ hợp lệ hoặc policy thực tế khác nhau theo actor/context.

### 13.3. Baseline

| Hạng mục | Giá trị |
| --- | --- |
| Implementations | 3 |
| PR mẫu có co-change | 4/6 |
| Regression đã biết | 1 |
| Consumers | API, worker, admin |
| Behavior contract | Eligibility, capacity, enrollment window |
| Known gap | Chưa thống nhất error code khi course đóng |

Đây là dữ liệu giả định cho ví dụ. Hồ sơ thực tế phải trỏ tới PR/incident/test cụ thể.

### 13.4. Thay đổi

1. Viết characterization tests cho ba consumer.
2. So sánh rule và thống nhất shared invariant với admin-specific exception.
3. Tạo EnrollmentEligibilityPolicy.
4. Chuyển worker trước, sau đó API.
5. Giữ admin-specific rule ở application layer nhưng gọi shared invariant.
6. Xóa bản copy sau khi search xác nhận không còn caller.

### 13.5. Bằng chứng sau

- Contract tests cho shared invariant pass.
- API và worker gọi cùng policy.
- Admin exception có tên và test riêng.
- Code search trong scope không còn bản copy của shared invariant.
- Chưa đủ thời gian để đo co-change sau refactor; đặt review trigger sau ba policy changes tiếp theo.

### 13.6. Kết luận

Giả thuyết được ủng hộ về ownership và duplication trong scope. Chưa có bằng chứng dài hạn rằng change cost đã giảm; kết quả này được ghi PENDING cho metric lịch sử. Error code khi course đóng là follow-up riêng có owner.

## 14. Mẫu evidence dossier

~~~text
Title:
Module / scope:
Date and baseline commit:
Tool versions/config:

SIGNALS
- Signal:
- Location/source:
- Caller/impact:
- Evidence link:

HYPOTHESIS
- Suspected cause:
- Predicted cost/risk:
- Proposed intervention:
- Expected observable outcome:
- Evidence that would reject it:
- Alternative explanation:

BASELINE
- Behavioral invariants:
- Callers/contracts:
- Dependencies/ownership:
- Tests and gaps:
- Metrics/history:
- Known risks:

CHANGE LOG
- Commit/PR:
- Components changed:
- Structural changes:
- Behavior/contract changes:
- Deviations:

AFTER EVIDENCE
- Tests/commands/results:
- Dependency/call-site checks:
- Metrics/runtime:
- Before/after comparison:
- Limitations:

CONCLUSION
- Hypothesis: SUPPORTED | REJECTED | INCONCLUSIVE | PARTIAL
- Acceptance criteria:
- Residual risks:
- Follow-up owner:
- Review trigger/date:
~~~

### 14.1. Checklist trước khi kết thúc

- [ ] Signal có location, nguồn và mô tả quan sát được?
- [ ] Hypothesis có thể kiểm chứng và có điều kiện bác bỏ?
- [ ] Có alternative explanation để giảm confirmation bias?
- [ ] Baseline ghi commit, scope, callers, behavior và tool version?
- [ ] Change log phản ánh đúng diff/PR thực tế?
- [ ] Mỗi thay đổi liên quan tới criterion hoặc hypothesis?
- [ ] Tests và commands ghi đúng kết quả đã chạy?
- [ ] Before/after dùng cùng scope/cách đo?
- [ ] Kết luận phân biệt supported/rejected/inconclusive?
- [ ] Limitations và residual risks được ghi rõ?
- [ ] Follow-up có owner và trigger?

## 15. Tình huống thực hành

### A — Long Method nhưng không có change history

Method dài được báo bởi analyzer, chưa có PR history hoặc test. Ghi signal, nhưng hypothesis về nhiều responsibility còn inconclusive; đọc callers và thêm characterization tests trước khi refactor.

### B — Large Class có nhiều field nhưng cohesion cao

Class có nhiều field nhưng tất cả bảo vệ một aggregate invariant. Ghi metric như signal, tìm evidence về change axis; không kết luận Large Class chỉ từ field count.

### C — Duplicate text không phải duplicate policy

Hai đoạn format message giống nhau nhưng một thuộc email và một thuộc audit. So sánh semantics và owner; ghi lý do giữ riêng nếu chúng thay đổi độc lập.

### D — Shotgun Surgery có evidence lịch sử

Một thay đổi eligibility phải sửa bốn module trong nhiều PR. Co-change và regression ủng hộ giả thuyết policy phân tán; lập baseline callers và contract trước khi gom.

### E — Feature Envy nhưng data ownership khác

Method đọc nhiều field của entity nhưng thực thi authorization theo request context. Không Move Method máy móc; context/permission có thể thuộc application service.

### F — Metric giảm do đổi tool

Complexity sau refactor thấp hơn nhưng analyzer version cũng đổi. Không kết luận improvement; chạy lại baseline bằng cùng version/config hoặc ghi inconclusive.

### G — Test pass nhưng caller chưa migrate

Calculator mới có unit tests nhưng hai consumer vẫn giữ logic cũ. Hypothesis single owner chưa đạt; code search và contract tests cần bao phủ callers.

### H — Refactor tạo abstraction mới

Dependency giảm ở một class nhưng mọi caller phải truyền nhiều flags. Ghi caller burden là evidence phản bác lợi ích hệ thống; xem lại API design.

### I — Chưa đủ runtime evidence

Refactor thêm cache nhưng chỉ benchmark local. Ghi latency local, đồng thời đánh dấu production freshness/load chưa được xác minh.

### J — Behavior thay đổi được phê duyệt

Team đổi end-date từ inclusive sang exclusive theo business requirement. Ghi đây là behavior change có chủ đích, không tuyên bố behavior-preserving refactor.

### K — Regression ở error path

Happy path pass nhưng timeout bị map thành not-found. Hypothesis về behavior preservation bị bác bỏ; sửa mapping và bổ sung error contract tests.

### L — Baseline có bug đã biết

Characterization test ghi lại một bug legacy. Đánh dấu expected behavior và known defect riêng; không biến bug thành invariant bắt buộc giữ.

### M — PR history bị méo bởi commit lớn

Một migration PR chạm 80 file làm co-change metric tăng. Ghi outlier và dùng mẫu PR tương đồng; không dùng raw co-change count làm kết luận.

### N — Chỉ có cảm nhận từ developer

Developer nói module “khó sửa” nhưng không có ví dụ. Phỏng vấn thêm, chọn một change scenario và quan sát files/review effort; giữ hypothesis ở trạng thái cần context.

### O — Change cost chưa thể đo ngay

Refactor vừa merge, chưa có policy change mới. Ghi structural evidence hiện tại và đặt trigger sau một số change events; không khẳng định cycle time đã giảm.

### P — Hypothesis bị bác bỏ

Tách class nhưng caller vẫn phải thay cùng số file vì API contract mới rò qua consumer. Ghi rejected/partial và điều chỉnh boundary; đây vẫn là kết quả học được.

### Q — Scope ngoài repository

SDK client bên thứ ba không có trong code search. Ghi external consumer unknown, kiểm tra versioned contract/usage telemetry trước khi xóa API cũ.

### R — Hồ sơ quá nặng

Một rename nội bộ không đổi behavior, không đổi dependency và có test sẵn. Dùng PR note ngắn thay cho dossier đầy đủ; mức evidence tương xứng risk.

## 16. Bài tập tự kiểm tra

### Bài 1 — Signal hay hypothesis?

“Class có 30 method” là signal hay hypothesis? **Gợi ý:** Signal đo được; “class có nhiều responsibility” là hypothesis cần kiểm chứng.

### Bài 2 — Giả thuyết có thể bác bỏ

Viết một giả thuyết cho ba bản copy eligibility. **Gợi ý:** Dự đoán một policy owner sẽ giảm số nơi cần sửa; nêu evidence có thể bác bỏ như policy thực sự khác theo actor.

### Bài 3 — Baseline

Bạn định Extract Method nhưng không ghi behavior hiện tại. **Gợi ý:** Liệt kê inputs, outputs, errors, side effects và callers; thêm characterization tests.

### Bài 4 — Metric không cùng điều kiện

Trước dùng analyzer v1, sau dùng v2. **Gợi ý:** Không so trực tiếp; chạy baseline với cùng tool/config hoặc ghi limitation.

### Bài 5 — Test evidence

Unit test calculator pass. **Gợi ý:** Chỉ chứng minh calculator trong test cases; không chứng minh consumer đã chuyển hoặc API contract giữ nguyên.

### Bài 6 — Alternative explanation

Nhiều file cùng đổi trong một PR. **Gợi ý:** Có thể do feature cross-cutting; đọc lý do thay đổi trước khi kết luận boundary sai.

### Bài 7 — Change log

Plan nói tách email adapter nhưng PR chưa làm. **Gợi ý:** Ghi deviation và scope thực tế; không mô tả theo dự định.

### Bài 8 — Causation

PR nhỏ hơn sau refactor. **Gợi ý:** Có thể do feature nhỏ hơn; cần nhiều change events tương tự và ghi yếu tố gây nhiễu.

### Bài 9 — Hypothesis inconclusive

Chưa có lần thay đổi tương tự sau merge. **Gợi ý:** Ghi structural evidence, đặt review trigger và để change-cost result pending.

### Bài 10 — Feature Envy

Method dùng nhiều field của entity nhưng phụ thuộc request context. **Gợi ý:** Xem ownership của context/invariant trước khi Move Method.

### Bài 11 — Duplicate code

Hai block giống syntax nhưng business meaning khác. **Gợi ý:** So sánh policy/owner và change history; có thể giữ riêng.

### Bài 12 — Behavior change

Refactor đổi rounding theo yêu cầu mới. **Gợi ý:** Ghi approved behavior change riêng; không tuyên bố behavior-preserving.

### Bài 13 — External caller

Code search không tìm SDK consumer. **Gợi ý:** Ghi unknown, xác minh contract/usage trước khi breaking change.

### Bài 14 — Baseline bug

Test cũ ghi lại bug. **Gợi ý:** Đánh dấu known defect; quyết định sửa riêng thay vì biến thành invariant.

### Bài 15 — Change attribution

Refactor đồng thời đổi API, algorithm và schema. **Gợi ý:** Attribution khó; chia bước hoặc ghi rõ không thể cô lập tác động.

### Bài 16 — Scope

Một refactor phát hiện smell ở module không liên quan. **Gợi ý:** Tạo follow-up riêng, không mở rộng dossier nếu chưa cần.

### Bài 17 — Hồ sơ tối giản

Một rename private method có test sẵn. **Gợi ý:** PR note ngắn là đủ nếu risk/blast radius thấp.

### Bài 18 — Kết luận phản bác

Sau Extract Class, caller phức tạp hơn và change coupling không giảm. **Gợi ý:** Ghi hypothesis rejected/partial và dùng evidence để chọn phương án khác.

## 17. Ghi nhớ

- **Dấu hiệu là điều quan sát được; giả thuyết là cách giải thích; kết luận cần bằng chứng.** Đừng dùng metric hoặc cảm giác thay cho cả ba.
- **Giả thuyết phải có thể bị bác bỏ.** Ghi dự đoán, cách kiểm tra và alternative explanation.
- **Baseline là điều kiện để so sánh.** Ghi commit, scope, callers, behavior, tests, tool/config và risk.
- **Change log phải phản ánh diff thực tế.** Gắn thay đổi với giả thuyết/acceptance criterion và ghi deviation.
- **Bằng chứng nhiều lớp:** tests, code search, dependency graph, history và runtime khi phù hợp.
- **So sánh cùng điều kiện.** Tool version, scope, rule và môi trường khác nhau có thể làm metric không tương đương.
- **Kết luận trung thực:** supported, rejected, inconclusive hoặc partially supported; ghi giới hạn và residual risk.
- **Không nhầm correlation với causation.** Một PR nhỏ hơn hoặc metric giảm chưa chứng minh refactor là nguyên nhân.
- **Hồ sơ tương xứng rủi ro.** Thay đổi nhỏ cần note ngắn; thay đổi rộng cần evidence có thể tái lập.

Trước khi kết thúc một refactor, hãy hỏi: **“Dấu hiệu ban đầu là gì và lấy từ đâu?”, “Giả thuyết dự đoán điều gì có thể quan sát?”, “Thay đổi nào đã thực sự được thực hiện?”, “Bằng chứng nào ủng hộ hoặc bác bỏ giả thuyết, và điều gì vẫn chưa biết?”**. Hồ sơ trả lời được những câu hỏi này giúp quyết định refactor có thể review, học hỏi và kiểm chứng lại theo thời gian.
