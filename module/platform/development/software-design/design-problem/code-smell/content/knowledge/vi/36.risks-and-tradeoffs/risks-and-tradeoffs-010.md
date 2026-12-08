# Phân biệt rủi ro đã kiểm chứng với giả định cần theo dõi

Trong một đợt refactoring, nhóm nhận thấy OrderService có nhiều nhánh, thường xuyên thay đổi và phụ thuộc trực tiếp vào payment SDK. Một developer kết luận class có quá nhiều trách nhiệm và đề xuất tách ngay thành ba service. Reviewer khác cho rằng module thay đổi nhiều chỉ vì đang triển khai chương trình khuyến mại mới. Cả hai nhận định đều có thể hợp lý, nhưng hiện tại chúng vẫn là giả thuyết.

Chẩn đoán code smell đòi hỏi phân biệt **điều đã được chứng minh bằng bằng chứng** với **điều đang được suy đoán**. Metric, commit history, test failure và dependency graph cung cấp tín hiệu; chúng không tự giải thích nguyên nhân. Nếu biến giả định thành sự thật quá sớm, nhóm có thể chọn sai refactoring, tạo abstraction không cần thiết hoặc trì hoãn một rủi ro quan trọng.

Bài học thuộc chương **Rủi ro và đánh đổi** của module Code Smell. Ta sẽ học cách ghi nhận bằng chứng, xác định giả thuyết, đánh giá mức tin cậy, tìm cách xác minh hoặc bác bỏ, và theo dõi điều chưa thể kiểm chứng. Mục tiêu là đưa ra quyết định có thể giải thích và cập nhật khi có dữ liệu mới.

**Một giả thuyết hợp lý chưa phải là một rủi ro đã được xác nhận.** Hãy ghi rõ nguồn bằng chứng, giới hạn của nó và điều kiện nào sẽ làm thay đổi quyết định.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt observation, evidence, hypothesis, assumption và conclusion.
2. Đánh giá chất lượng và giới hạn của metric, history, tests và code review.
3. Xác định bằng chứng nào có thể xác nhận hoặc bác bỏ một smell hypothesis.
4. Ghi mức độ tin cậy mà không biến nó thành xác suất giả tạo.
5. Theo dõi giả định chưa kiểm chứng bằng owner, due date và trigger.
6. Chọn hành động tương xứng: refactor, điều tra, monitor hoặc accept.
7. Cập nhật quyết định khi bằng chứng mới xuất hiện.

## 1. Năm khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Observation | Điều trực tiếp quan sát được | File xuất hiện trong 18 pull request trong 90 ngày |
| Evidence | Dữ liệu có liên quan tới câu hỏi đang điều tra | Các pull request đó sửa cùng logic discount |
| Hypothesis | Giải thích có thể đúng hoặc sai | Discount policy bị phân tán giữa nhiều module |
| Assumption | Điều đang tạm chấp nhận nhưng chưa xác minh | Các module phải luôn dùng cùng một quy tắc discount |
| Conclusion | Nhận định sau khi đánh giá evidence và alternative explanations | Có duplication theo ngữ nghĩa cần được xử lý |

Một observation không tự trở thành evidence mạnh. Ví dụ file thay đổi 18 lần là quan sát; nếu các thay đổi chỉ là formatting hoặc generated output, nó không chứng minh thiết kế gây churn.

### 1.1. Viết giả thuyết có thể kiểm tra

Giả thuyết yếu:

> OrderService quá lớn và nên tách.

Giả thuyết có thể kiểm tra:

> OrderService thay đổi vì ba nhóm yêu cầu độc lập: pricing policy, provider integration và persistence. Các thay đổi provider thường làm test pricing thất bại. Nếu tách adapter khỏi use case, thay provider sẽ không cần sửa pricing policy và các pricing tests vẫn giữ nguyên.

Giả thuyết thứ hai nêu cơ chế, bằng chứng cần tìm và kết quả có thể quan sát sau refactoring.

### 1.2. Tách symptom khỏi cause

- Complexity cao là symptom có thể đo.
- Test phải mock nhiều helper là symptom của coupling hoặc boundary khó kiểm tra.
- Nhiều file cùng thay đổi là co-change.
- Sai ownership hoặc policy phân tán có thể là cause.

Không được gọi symptom là nguyên nhân nếu chưa truy vết.

## 2. Bằng chứng có chất lượng khác nhau

Không phải nguồn dữ liệu nào cũng trả lời được mọi câu hỏi.

| Nguồn | Có thể hỗ trợ điều gì? | Giới hạn |
| --- | --- | --- |
| Source code | Trách nhiệm, dependency, data access và control flow | Không luôn thể hiện lịch sử hoặc ý định domain |
| Static analysis | Complexity, duplication, cycles, suspicious patterns | Rule có false positives và không hiểu đầy đủ semantics |
| Git/PR history | Churn, co-change, nhóm lý do thay đổi | Commit message có thể thiếu hoặc sai ngữ cảnh |
| Tests | Behavior được bảo vệ và failure paths | Test có thể thiếu, brittle hoặc lặp implementation |
| Defect/incident records | Hậu quả đã xảy ra | Thiên lệch về lỗi được phát hiện và ghi nhận |
| Review/interview | Ý định, ownership và pain points | Nhận định cá nhân cần đối chiếu |
| Production telemetry | Tần suất và tác động runtime | Không trực tiếp chứng minh cấu trúc code là nguyên nhân |

### 2.1. Bằng chứng trực tiếp và gián tiếp

Một test tái hiện được lỗi khi provider timeout và cho thấy use case lưu đơn sai trạng thái là bằng chứng trực tiếp về behavior regression.

Một metric complexity cao là bằng chứng gián tiếp về khả năng hiểu/test. Nó hữu ích để chọn nơi đọc, nhưng cần thêm code context và behavior evidence.

### 2.2. Bằng chứng phủ định cũng quan trọng

Nếu giả thuyết nói pricing thay đổi độc lập với provider, nhưng lịch sử cho thấy mọi thay đổi pricing đều đi cùng một policy do domain yêu cầu, giả thuyết ban đầu có thể sai.

Tìm bằng chứng có thể bác bỏ nhận định của mình. Chỉ tìm bằng chứng ủng hộ dễ dẫn đến confirmation bias.

## 3. Kiểm tra alternative explanations

Một tín hiệu thường có nhiều cách giải thích.

Ví dụ churn cao có thể do:

- module đang là trọng tâm phát triển;
- yêu cầu nghiệp vụ thay đổi liên tục;
- một team đang di chuyển dữ liệu;
- generated code được tạo lại thường xuyên;
- bug lặp do coupling hoặc duplication;
- một API chưa ổn định kéo theo sửa nhiều caller.

Trước khi kết luận, ghi ít nhất một alternative explanation hợp lý và cách phân biệt chúng.

| Tín hiệu | Giả thuyết smell | Alternative explanation | Cách phân biệt |
| --- | --- | --- | --- |
| Churn cao | Shotgun Surgery | Feature xuyên tầng | Phân loại lý do từng diff |
| Complexity cao | Long Method | Parser theo grammar | Đối chiếu grammar và test production |
| Duplicate block | Duplicate Code | Hai policy độc lập | So sánh invariant và owner |
| Nhiều dependency | Large Class | Application orchestrator | Xem method có cùng workflow không |
| Test brittle | Implementation coupling | Contract thực sự yêu cầu interaction | Xác định boundary và hậu quả side effect |

Không cần chứng minh mọi alternative đều sai. Cần đủ bằng chứng để chọn quyết định hợp lý với mức rủi ro hiện tại.

## 4. Đánh giá độ tin cậy

Có thể dùng các mức định tính:

- **Chưa rõ:** chỉ có tín hiệu ban đầu; thiếu context hoặc dữ liệu.
- **Có cơ sở:** nhiều nguồn phù hợp, nhưng còn alternative explanation quan trọng.
- **Được xác nhận:** behavior/code/history nhất quán với giả thuyết và đã kiểm tra alternative chính.
- **Bị bác bỏ:** bằng chứng cho thấy giả thuyết không giải thích đúng vấn đề.

Đây là ngôn ngữ giao tiếp, không phải xác suất thống kê. Không ghi “confidence 93%” nếu không có mô hình và dữ liệu hiệu chỉnh hỗ trợ.

### 4.1. Confidence gắn với một claim cụ thể

Có thể tin cậy cao rằng một method có 22 nhánh vì tool đo trực tiếp. Nhưng mức tin cậy về kết luận “method có nhiều trách nhiệm” có thể thấp nếu chưa đọc domain context.

Không gộp tất cả thành một nhãn confidence duy nhất cho cả module.

### 4.2. Ghi điều chưa biết

Ví dụ:

- Chưa biết consumer ngoài repository có phụ thuộc JSON field cũ không.
- Chưa xác minh timeout retry có thể charge trùng hay không.
- Chưa biết hai công thức discount có cùng owner hay chỉ giống cú pháp.
- Chưa có test cho record database lịch sử thiếu field.

Viết rõ unknown giúp nhóm chọn bước thu thập evidence tiếp theo.

## 5. Risk register cho code smell

Một risk record ngắn có thể gồm:

| Trường | Nội dung |
| --- | --- |
| Area | Module, class, method hoặc boundary |
| Observation | Điều đã quan sát |
| Hypothesis | Smell hoặc failure mechanism nghi ngờ |
| Evidence | Link/test/metric/commit có thể kiểm tra |
| Confidence | Chưa rõ, có cơ sở, xác nhận, bác bỏ |
| Impact | Hậu quả nếu giả thuyết đúng |
| Likelihood | Khả năng xảy ra dựa trên bằng chứng |
| Unknowns | Điều chưa xác minh |
| Owner | Người/team theo dõi |
| Next action | Test, inspect, monitor, refactor hoặc accept |
| Trigger/date | Khi nào xem lại hoặc hành động |

### 5.1. Ví dụ risk record

| Trường | Giá trị minh họa |
| --- | --- |
| Area | CheckoutService payment flow |
| Observation | Complexity cao; thay đổi provider và pricing thường cùng chạm file |
| Hypothesis | Provider mapping và pricing policy bị trộn |
| Evidence | 6 PR đại diện; 2 test pricing thay đổi khi provider đổi |
| Confidence | Có cơ sở |
| Impact | Thay provider có thể gây regression pricing |
| Unknowns | Chưa xác định consumer ngoài module |
| Owner | Checkout team |
| Next action | Tạo test contract pricing, truy vết provider adapter |
| Trigger | Review trước lần nâng cấp SDK tiếp theo |

Các con số chỉ minh họa. Trong dự án thật, liên kết tới PR, test run và issue cụ thể để reviewer có thể xác minh.

## 6. Chọn hành động theo mức độ bằng chứng

Không phải mọi giả thuyết đều cần refactor ngay.

| Trạng thái | Hành động phù hợp |
| --- | --- |
| Chưa rõ, impact thấp | Ghi nhận và monitor |
| Chưa rõ, impact cao | Thu thập evidence trước khi thay đổi lớn |
| Có cơ sở, dễ kiểm chứng | Viết test hoặc thực hiện experiment nhỏ |
| Được xác nhận, risk đáng kể | Lập lát refactoring có owner |
| Bị bác bỏ | Đóng giả thuyết, giữ rationale |
| Không thể xử lý ngay | Accept risk có thời hạn và trigger |

### 6.1. Impact cao nhưng evidence yếu

Ví dụ nghi ngờ payment retry gây charge trùng nhưng chưa có incident. Không nên đợi incident để quan tâm; nhưng cũng không nên viết lại payment workflow chỉ dựa vào phỏng đoán.

Có thể kiểm tra idempotency contract, đọc provider documentation, viết integration test cho retry và quan sát request key. Đây là hành động điều tra có chi phí nhỏ hơn rewrite lớn.

### 6.2. Evidence mạnh nhưng impact thấp

Một formatter có duplicate code đã xác nhận nhưng chỉ dùng trong công cụ nội bộ ổn định. Có thể đưa vào backlog thay vì chen vào release có rủi ro cao.

### 6.3. Không dùng confidence để thay impact

Một lỗi bảo mật có bằng chứng vừa phải nhưng hậu quả rất lớn vẫn cần xử lý nhanh. Confidence thấp có thể yêu cầu containment và điều tra song song, không phải bỏ qua.

## 7. Thiết kế experiment để xác minh giả thuyết

Một experiment tốt thu thập thông tin với phạm vi nhỏ, không cần cam kết refactor toàn bộ.

Ví dụ giả thuyết: thay payment provider buộc phải sửa pricing logic.

Experiment:

1. Chọn một thay đổi provider giả lập hoặc adapter test.
2. Ghi lại file/module cần sửa.
3. Chạy pricing contract tests.
4. Quan sát dependency và test failures.
5. Thêm port/adapter ở branch thử nghiệm nếu cần.
6. So sánh số caller và vùng code bị ảnh hưởng.
7. Ghi kết quả và giới hạn.

Experiment không phải lúc nào cũng cần merge. Một spike có thời hạn có thể giúp giảm uncertainty, nhưng phải ghi rõ điều gì đã được thử và điều gì chưa.

### 7.1. Characterization test là bằng chứng về behavior

Test có thể xác nhận output hiện tại, nhưng không tự chứng minh output đó đúng nghiệp vụ. Xác minh expected với contract, acceptance criteria hoặc người sở hữu domain.

### 7.2. Không để experiment tạo production side effect

Không thử charge thật, gửi email thật hoặc chạy migration destructive chỉ để kiểm tra giả thuyết. Dùng sandbox, fake, fixture hoặc môi trường thử nghiệm được kiểm soát.

## 8. Theo dõi giả định chưa kiểm chứng

Một assumption cần có:

- câu hỏi cụ thể;
- lý do nó quan trọng;
- owner chịu trách nhiệm xác minh;
- nguồn dữ liệu cần tìm;
- ngày hoặc sự kiện xem lại;
- trigger khiến phải hành động sớm.

Ví dụ:

> Assumption: không có client ngoài repository sử dụng field display_name.
>
> Unknown: API gateway logs chỉ giữ dữ liệu 30 ngày; chưa kiểm tra SDK cũ.
>
> Owner: API team.
>
> Validation: inventory consumer và contract tests.
>
> Trigger: trước khi phát hành API version mới.
>
> Nếu chưa xác minh: giữ field cũ trong compatibility window.

Không ghi “có lẽ ổn” rồi để đó vô thời hạn.

### 8.1. Monitoring có thể là hành động đúng

Nếu rủi ro phụ thuộc runtime behavior, thêm metric hoặc alert có thể cung cấp bằng chứng. Ví dụ theo dõi tỷ lệ fallback sang legacy field hoặc số lần payment retry dùng cùng idempotency key.

Telemetry phải tránh log secret, dữ liệu cá nhân hoặc payload nhạy cảm. Chỉ thu thập điều cần thiết để trả lời câu hỏi.

### 8.2. Trigger phải dẫn tới quyết định

Trigger tốt có dạng:

- Nếu fallback legacy vẫn xuất hiện sau ngày rollout đã định, chưa xóa field cũ.
- Nếu payment retry không dùng cùng idempotency key, dừng rollout và điều tra.
- Nếu defect cùng loại tái diễn trong module, nâng ưu tiên refactoring.
- Nếu consumer adoption đạt điều kiện đã định và không còn lỗi parse, chuyển sang contract phase.

Trigger mơ hồ như “theo dõi thêm” không chỉ ra khi nào cần hành động.

## 9. Ví dụ xuyên suốt: có nên tách CustomerProfile?

Một class CustomerProfile có 35 method, 12 dependency và churn cao. Một developer cho rằng đây là Large Class. Người khác cho rằng nó là facade hợp lý cho use case khách hàng.

### 9.1. Observation

- Static analyzer báo số method và dependency cao.
- Git cho thấy nhiều PR chạm class.
- Một số test khởi tạo nhiều fake collaborator.

### 9.2. Hypotheses

- H1: class chứa nhiều trách nhiệm độc lập.
- H2: class là application facade điều phối một workflow khách hàng.
- H3: churn cao do sản phẩm đang thêm tính năng customer mới.

### 9.3. Evidence cần thu thập

- Nhóm method theo domain capability và lý do thay đổi.
- Đọc diff của các PR gần đây.
- Xem method nào dùng chung dữ liệu và collaborator.
- Kiểm tra caller có gọi nhiều nhóm method không.
- Đọc test để xem setup phức tạp do boundary hay do class design.

### 9.4. Kết luận có điều kiện

Nếu các nhóm method có owner và lifecycle khác nhau, H1 được củng cố; có thể tách một responsibility trước. Nếu class chủ yếu điều phối một workflow và dependency được inject theo boundary rõ, H2 có thể hợp lý; giữ facade và cải thiện test fixture. Nếu churn chỉ do feature growth, H3 có thể giải thích dữ liệu; theo dõi xu hướng.

Không quyết định chỉ bằng 35 method hoặc 12 dependency.

## 10. Ghi quyết định và cập nhật theo evidence mới

Một decision record nên trả lời:

1. Quyết định gì: refactor, monitor, accept hay reject hypothesis?
2. Bằng chứng nào hỗ trợ?
3. Alternative nào đã xem xét?
4. Unknown nào còn lại?
5. Rủi ro khi quyết định sai?
6. Owner và thời điểm review?
7. Điều kiện nào làm quyết định thay đổi?

Ví dụ:

> Decision: chưa tách CustomerProfile trong release này.
>
> Rationale: phần lớn method cùng điều phối customer onboarding; churn hiện tại chủ yếu từ một feature rollout.
>
> Evidence: PR history, caller graph và integration tests.
>
> Unknown: nhóm notification có thể có lifecycle độc lập.
>
> Trigger: nếu notification changes tiếp tục buộc sửa onboarding flow trong hai release kế tiếp, đánh giá Extract Class.
>
> Owner: Customer team.

### 10.1. Quyết định không phải cam kết vĩnh viễn

Bằng chứng mới có thể làm tăng hoặc giảm confidence. Cập nhật record thay vì âm thầm thay đổi rationale. Một quyết định hợp lý tại thời điểm trước có thể cần đổi khi consumer, defect hoặc workload thay đổi.

## 11. Những sai lầm khi đánh giá rủi ro

- Biến metric thành kết luận về nguyên nhân.
- Chỉ tìm bằng chứng ủng hộ giả thuyết ban đầu.
- Dùng confidence phần trăm không có cơ sở.
- Bỏ qua alternative explanation.
- Nhầm bug đã xảy ra với mọi rủi ro có thể xảy ra.
- Chờ incident dù impact tiềm năng rất lớn.
- Refactor lớn để kiểm chứng một giả định chưa rõ.
- Theo dõi mà không có owner, thời hạn hoặc trigger.
- Ghi decision record nhưng không cập nhật khi evidence thay đổi.
- Log payload nhạy cảm để thu thập bằng chứng.

## 12. Checklist review

- Observation có được tách khỏi interpretation?
- Hypothesis có mô tả cơ chế và có thể bác bỏ?
- Evidence có nguồn cụ thể và giới hạn được ghi rõ?
- Có alternative explanation hợp lý?
- Có tìm bằng chứng phủ định không?
- Confidence áp dụng cho claim cụ thể hay bị gộp cho cả module?
- Impact và likelihood có được đánh giá riêng?
- Unknown có owner và cách xác minh?
- Next action có tương xứng với mức bằng chứng?
- Trigger/date có dẫn tới quyết định cụ thể?
- Experiment có an toàn và không gây production side effect?
- Decision record có thể cập nhật khi dữ liệu mới xuất hiện?

## 13. Bài tập tình huống

### Bài A — Complexity cao

Một method có complexity 24. Reviewer kết luận phải Extract Method.

**Hướng phân tích:** Metric là observation. Đọc control flow, domain rule, caller và tests. Giả thuyết cần nêu đoạn nào có trách nhiệm độc lập và cách xác minh readability/testability sau extract.

### Bài B — Churn cao

Một file xuất hiện trong 30 commit. Nhóm kết luận Shotgun Surgery.

**Hướng phân tích:** Phân loại diff và lý do thay đổi. Nếu commit thuộc một feature xuyên tầng, churn chưa chứng minh smell. Tìm một thay đổi nghiệp vụ đơn lẻ có buộc sửa nhiều module không.

### Bài C — Duplicate code

Hai đoạn validation giống nhau. Nhóm muốn tạo một shared validator.

**Hướng phân tích:** So sánh invariant, error contract, owner và lifecycle. Nếu chỉ giống cú pháp nhưng policy khác, abstraction chung có thể tạo coupling.

### Bài D — Test brittle

Sau refactor, 20 test private helper thất bại. Nhóm kết luận test sai.

**Hướng phân tích:** Kiểm tra behavior contract trước/sau. Giữ assertion cho side effect được cam kết; viết lại assertion khóa private implementation nếu behavior vẫn đúng.

### Bài E — Payment retry

Không có incident charge trùng, nhưng nhóm nghi retry thiếu idempotency.

**Hướng phân tích:** Impact cao dù evidence còn yếu. Đọc provider contract, kiểm tra request key và viết test retry trong sandbox trước khi thay workflow.

### Bài F — Consumer ngoài repository

Team tin rằng không có client nào dùng JSON field cũ vì code search không thấy.

**Hướng phân tích:** Search nội bộ không chứng minh absence của consumer ngoài. Kiểm tra API gateway/SDK inventory, giữ compatibility window hoặc versioning.

### Bài G — Churn do generated code

Một file thay đổi mỗi lần generator chạy.

**Hướng phân tích:** Tách churn cơ học khỏi behavior change. Xem source schema/generator và không refactor generated output thủ công.

### Bài H — Không có defect nhưng impact cao

Authorization module ít churn và chưa có incident, nhưng lỗi có thể cấp quyền sai.

**Hướng phân tích:** Không dùng defect history bằng không để kết luận an toàn. Đánh giá impact, threat model và contract tests; thu thập evidence chủ động.

### Bài I — Giả thuyết bị bác bỏ

Nhóm nghi CustomerProfile có nhiều trách nhiệm. Caller graph và PR history cho thấy các method đều phục vụ cùng onboarding workflow.

**Hướng phân tích:** Ghi hypothesis rejected hoặc giảm confidence; giữ facade nếu boundary hợp lý. Không ép Extract Class chỉ vì metric.

### Bài J — Monitoring không có trigger

Team thêm dashboard cho fallback legacy nhưng không định nghĩa khi nào xóa compatibility code.

**Hướng phân tích:** Đặt điều kiện adoption, error rate, thời gian quan sát, owner và ngày review. Monitoring cần gắn với quyết định.

## Kết luận

Chẩn đoán code smell là quá trình suy luận có thể cập nhật. Metric, code, history, tests và telemetry cung cấp những mảnh bằng chứng khác nhau; mỗi nguồn đều có giới hạn. Hãy tách observation, hypothesis, assumption và conclusion, đồng thời tìm alternative explanation và bằng chứng có thể bác bỏ nhận định của mình.

Ghi rõ confidence theo từng claim, impact, unknown, owner và trigger. Khi bằng chứng yếu, chọn experiment hoặc monitoring có phạm vi nhỏ; khi rủi ro đã được xác nhận, lập lát refactoring có test và tiêu chí hoàn thành. Khi giả thuyết bị bác bỏ, giữ rationale để tránh lặp lại cuộc điều tra.

**Quyết định kỹ thuật đáng tin cậy không cần giả vờ biết chắc mọi thứ. Nó cần nói rõ điều gì đã biết, điều gì chưa biết, vì sao hành động được chọn là phù hợp và bằng chứng nào sẽ khiến nhóm thay đổi quyết định.**
