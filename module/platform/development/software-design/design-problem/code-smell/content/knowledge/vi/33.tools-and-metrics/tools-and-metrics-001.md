# Sử dụng phân tích tĩnh để tìm ứng viên cần xem xét

Một nhóm bảo trì hệ thống chạy công cụ phân tích tĩnh và nhận hàng trăm cảnh báo: hàm dài, độ phức tạp cao, class nhiều field, code trùng lặp và dependency vòng. Danh sách này giúp khoanh vùng, nhưng không tự trả lời đoạn nào thực sự là code smell, rủi ro nào cần xử lý trước và refactoring nào phù hợp.

**Static analysis (phân tích tĩnh)** kiểm tra source code hoặc mô hình đã biên dịch mà không cần thực thi toàn bộ ứng dụng. Nó cung cấp tín hiệu có thể đo để tìm ứng viên; người review vẫn phải xác minh bằng ngữ cảnh nghiệp vụ, caller, lịch sử thay đổi và test.

Bài học thuộc chương **Công cụ và chỉ số** của module Code Smell. Ta sẽ học cách đọc cảnh báo, hiểu complexity, coupling, cohesion, duplication, size và churn, chọn ngưỡng theo bối cảnh, xử lý false positives, ưu tiên rủi ro và kiểm chứng refactoring.

**Mục tiêu không phải làm dashboard xanh bằng cách xóa cảnh báo.** Mục tiêu là tìm vùng code có chi phí thay đổi hoặc nguy cơ lỗi cao, hiểu nguyên nhân, rồi quyết định nên sửa, theo dõi, chấp nhận hay điều chỉnh rule.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích static analysis phát hiện được gì và không thể kết luận điều gì về code smell.
2. Đọc cảnh báo và truy vết từ rule đến method, class, module và caller.
3. Diễn giải complexity, coupling, cohesion, duplication, size và change churn.
4. Chọn threshold dựa trên baseline, loại code và hậu quả thay đổi.
5. Phân loại false positive, accepted risk, technical debt và defect thật.
6. Kết hợp phân tích tĩnh với test, lịch sử commit, defect data và review.
7. Ưu tiên refactoring theo rủi ro và xác minh kết quả sau thay đổi.

## 1. Static analysis làm được gì?

Tùy ngôn ngữ và cấu hình, công cụ có thể tìm:

- lỗi cú pháp, kiểu, nullability và một số lỗi compile;
- biến không dùng, unreachable code và nhánh điều kiện đáng ngờ;
- resource disposal hoặc một số đường dữ liệu nguy hiểm;
- method/class quá lớn hoặc có nhiều nhánh;
- dependency vòng, coupling và một số dấu hiệu cohesion thấp;
- code trùng theo token, AST hoặc cấu trúc;
- naming, formatting và coding conventions;
- một số pattern bảo mật như tainted input đi vào sink nguy hiểm;
- cảnh báo mới so với baseline.

Khả năng thực tế phụ thuộc rule set, plugin, type information, framework và cấu hình source roots.

### 1.1. Static analysis không tự hiểu toàn bộ ngữ cảnh

Một công cụ có thể cảnh báo method 90 dòng nhưng không biết đó là parser theo grammar hay một workflow trộn nhiều trách nhiệm. Nó có thể báo duplicate code cho hai đoạn giống nhau nhưng thuộc hai chính sách có owner và vòng đời khác nhau.

Ngược lại, code smell có thể không bị cảnh báo: method ngắn nhưng phụ thuộc quá nhiều dữ liệu object khác; class ít dòng nhưng có nhiều lý do thay đổi; quy tắc bị copy với cú pháp khác nhau; API trả sentinel mơ hồ; hierarchy bị ghép cứng qua factory.

**Công cụ tìm tín hiệu có thể đo; người review xác định ý nghĩa.**

### 1.2. Ba lớp bằng chứng

| Lớp | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Tín hiệu công cụ | Complexity cao, duplicate block, dependency cycle | Có điều gì đáng xem xét? |
| Bằng chứng trong code | Nhiều trách nhiệm, caller lặp logic, dependency sai tầng | Nguyên nhân thiết kế là gì? |
| Bằng chứng hành vi | Test khó, bug lặp, thay đổi lan rộng, lỗi production | Rủi ro có ảnh hưởng thực tế không? |

Một cảnh báo có thể đủ để mở review; refactoring cần lý do rõ hơn.

## 2. Quy trình đọc một cảnh báo

~~~mermaid
flowchart TD
  A["Cảnh báo từ static analysis"] --> B["Mở rule và vị trí code"]
  B --> C["Đọc method/class cùng caller"]
  C --> D["Xác định giả thuyết smell"]
  D --> E["Kiểm chứng bằng tests, history, dependency"]
  E --> F{"Có rủi ro thực và cách sửa rõ?"}
  F -->|Có| G["Ưu tiên refactoring nhỏ"]
  F -->|Chưa rõ| H["Ghi nhận, hỏi thêm hoặc theo dõi"]
  F -->|Không| I["Giải trình false positive/accepted risk"]
  G --> J["Chạy test và phân tích lại"]
~~~

### 2.1. Xác minh rule

Đọc mô tả rule, ví dụ và điều kiện kích hoạt. Một cảnh báo Long Method có thể dựa trên số dòng; rule khác dựa trên số statement hoặc cognitive complexity. Hai công cụ dùng cùng tên rule chưa chắc đo cùng thứ.

Ghi lại tên rule/phiên bản, file/symbol/dòng, metric, threshold, trạng thái so với baseline và việc tool có nhận đúng generated code, test code, source mapping hay không.

### 2.2. Đọc code trong ngữ cảnh

Mở toàn method và các method được gọi. Xem input/output, invariant, caller, dữ liệu đọc/ghi, dependency, side effect và test đang bảo vệ contract nào. Không kết luận chỉ từ vài dòng quanh vị trí cảnh báo.

### 2.3. Đặt giả thuyết có thể bác bỏ

Ví dụ: CheckoutCoordinator có cognitive complexity cao vì vừa kiểm tra eligibility, vừa tính giá, vừa gọi provider và chuyển trạng thái đơn. Giả thuyết là policy và adapter đang bị trộn, làm thay đổi provider có thể ảnh hưởng logic giá.

Giả thuyết tốt có thể kiểm chứng bằng dependency, lịch sử sửa code, test boundary và mô phỏng thay provider. “Method 70 dòng nên phải Extract Method” chưa phải chẩn đoán.

## 3. Các nhóm công cụ phân tích

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| Compiler/type checker | Kiểu, nullability và lỗi compile | TypeScript compiler, Kotlin compiler, javac |
| Linter | Style và pattern đáng ngờ | ESLint, Ruff, Pylint, RuboCop |
| Static analyzer | Data flow, bug patterns, complexity, security | SonarQube, Semgrep, CodeQL |
| Duplication detector | Block code tương đồng | PMD CPD, jscpd |
| Dependency analyzer | Import graph và cycles | Madge, dependency-cruiser, ArchUnit |
| IDE inspection | Cảnh báo trong lúc viết | IntelliJ inspections, Visual Studio analyzers |
| Security scanner | Pattern lỗ hổng và dependency risk | CodeQL, Semgrep rules, SAST tools |

Đây là ví dụ về nhóm công cụ, không phải xếp hạng. Chọn theo ngôn ngữ, CI, khả năng tích hợp và độ tin cậy của rule.

Linter không thay compiler. SAST tập trung vào rủi ro bảo mật; code smell tập trung vào khả năng hiểu, thay đổi và bảo trì. Có vùng giao nhau, nhưng security finding cần xử lý theo mức độ bảo mật, không chỉ theo maintainability score.

## 4. Complexity: đo nhánh và gánh nặng hiểu code

### 4.1. Cyclomatic complexity

Cyclomatic complexity xấp xỉ số đường đi độc lập trong control flow graph. Công thức phổ biến:

\[
M = E - N + 2P
\]

Trong đó E là số cạnh, N là số node, P là số thành phần liên thông. Với một function đơn, P thường bằng 1. Nhiều công cụ tính gần đúng bằng 1 cộng số điểm quyết định như if, for, while, case và toán tử điều kiện; cách đếm tùy tool.

~~~typescript
function shippingFee(
  weight: number,
  express: boolean,
  remote: boolean
): number {
  if (weight <= 0) throw new Error("INVALID_WEIGHT");

  let fee = weight * 1000;
  if (express) fee += 20_000;
  if (remote) fee += 15_000;

  return fee;
}
~~~

Metric gợi ý cần kiểm tra các tổ hợp input và test paths. Nhưng không phải mọi nhánh đều là thiết kế xấu; quy tắc nghiệp vụ thật có thể cần nhánh.

### 4.2. Cognitive complexity

Cognitive complexity cố gắng ước lượng độ khó theo dõi luồng đọc, thường tăng với nesting và chuyển hướng điều khiển. Nó không phải phép đo khách quan tuyệt đối.

~~~typescript
function classify(value: number): string {
  if (value < 0) return "negative";
  if (value === 0) return "zero";
  return "positive";
}
~~~

~~~typescript
function classifyNested(
  value: number,
  enabled: boolean,
  strict: boolean
): string {
  if (enabled) {
    if (strict) {
      if (value < 0) return "negative";
      else if (value === 0) return "zero";
    }
  }
  return "other";
}
~~~

Metric nesting có thể gợi ý guard clauses, tách policy hoặc làm rõ điều kiện. Nhưng phải kiểm tra semantics sau thay đổi.

### 4.3. Không phân mảnh vô nghĩa để giảm metric

Chia mỗi nhánh thành method một dòng có thể giảm complexity tại method gốc nhưng tăng indirection. Một hàm có tên tốt nên thể hiện một khái niệm hoặc quyết định có ý nghĩa. Nếu method mới chỉ forwarding, việc extract có thể không đáng.

## 5. Size metrics: LOC, method length và class size

Các metric phổ biến gồm LOC, số statement, số method/class, số field, số parameter, số nhánh và số dependency/import.

LOC hữu ích để tìm outlier nhưng không đo trực tiếp độ phức tạp. Một dòng có thể chứa biểu thức rất phức tạp; method dài có thể chỉ là danh sách dữ liệu hoặc bảng ánh xạ.

Một class 40 method có thể đáng xem xét, nhưng generated DTO hoặc schema mapping có profile khác. Một class 5 method vẫn có thể có nhiều nhóm trách nhiệm độc lập.

### 5.1. Threshold không phải luật phổ quát

Không có ngưỡng LOC, method length hay class size đúng cho mọi ngôn ngữ và codebase. Hãy xem phân bố metric hiện tại, loại module và mức rủi ro; chọn threshold để tìm outlier; review cảnh báo đại diện; điều chỉnh theo false-positive rate; ngăn code mới làm xấu baseline trước khi dọn toàn bộ legacy.

Ngưỡng quá thấp tạo noise; quá cao bỏ sót vùng khó bảo trì.

## 6. Coupling và cohesion

Coupling mô tả mức một module/class phụ thuộc thành phần khác. Tín hiệu có thể gồm số dependency/import, fan-in/fan-out, dependency xuyên tầng, cycles và số kiểu bên ngoài xuất hiện trong public API.

Một class nhiều dependency chưa chắc xấu nếu nó là application orchestrator có trách nhiệm rõ. Nhưng domain policy phụ thuộc trực tiếp HTTP client, ORM và UI framework có thể là dấu hiệu sai hướng phụ thuộc.

Cohesion mô tả mức các thành phần bên trong cùng phục vụ một mục đích liên quan. Class có nhiều nhóm method/field ít dùng chung dữ liệu hoặc lý do thay đổi có thể có cohesion thấp. Không có một metric cohesion duy nhất mà mọi tool tính giống nhau; xem nhóm method, field access, caller và change reasons.

~~~mermaid
flowchart LR
  A["Order"] --> B["Pricing"]
  B --> C["Customer"]
  C --> A
~~~

Dependency cycle cần được truy vết thực tế. Cycle giữa domain và infrastructure có thể gây khó khăn lớn hơn cycle trong test utilities. Sơ đồ chỉ là tín hiệu để kiểm tra import/runtime dependency và tác động build/test.

## 7. Duplication: giống nhau chưa chắc cùng nghĩa

Công cụ tìm duplicate theo token hoặc AST có thể phát hiện validation bị copy, mapping provider trùng, công thức nghiệp vụ lặp hoặc các nhánh gần giống đã lệch dần.

Nhưng hai đoạn giống cú pháp có thể thuộc hai policy độc lập. Trước khi Extract Method, hãy hỏi: cùng invariant không, có cùng lý do thay đổi không, caller có cùng contract/error không, cùng owner/lifecycle không, tham số hóa có làm abstraction khó hiểu hơn không?

Một quy tắc nghiệp vụ bị copy với cú pháp khác nhau có thể bị detector bỏ sót. Cần tìm theo domain term, lịch sử commit và behavior tests.

## 8. Churn và defect history

Một vùng code có complexity vừa phải nhưng thay đổi liên tục và hay gây lỗi có thể đáng ưu tiên hơn method lớn hiếm khi sửa.

Bằng chứng có thể gồm số commit chạm file trong một khoảng thời gian, số lần file cùng thay đổi, defect/revert/hotfix liên quan, nhóm thường sửa, test failure hoặc thời gian review nếu có dữ liệu đáng tin.

Churn không chứng minh smell. Module churn cao có thể là nơi sản phẩm phát triển nhanh với owner rõ và test tốt; module churn thấp có thể ít được động tới nhưng nguy hiểm khi sửa. Kết hợp churn với complexity, dependency và defect history.

Co-change cũng cần đọc diff: hai file cùng thay có thể do một tính năng xuyên tầng chính đáng, không nhất thiết coupling sai.

## 9. Triage cảnh báo có cấu trúc

| Trường | Nội dung |
| --- | --- |
| Rule/metric | Tên rule và số đo |
| Location | Module, symbol, dòng |
| Baseline | Có mới phát sinh không |
| Context | Caller, contract, domain owner |
| Evidence | Test, churn, defect, dependency |
| Hypothesis | Smell/rủi ro nghi ngờ |
| Decision | Fix, monitor, accept, suppress |
| Rationale | Vì sao quyết định hợp lý |
| Verification | Test/metric cần chạy sau thay đổi |

Phân loại kết quả:

- Confirmed issue: có bằng chứng code làm tăng coupling, bug risk hoặc chi phí thay đổi.
- Needs investigation: metric cao nhưng chưa hiểu ngữ cảnh.
- Accepted risk: có lý do giữ nguyên và người chịu trách nhiệm chấp nhận.
- False positive: rule không áp dụng đúng vào loại code này.
- Out of scope: generated/vendor hoặc vùng không thuộc quyền sở hữu hiện tại.

Không gọi cảnh báo là false positive chỉ vì gây bất tiện. Ghi rationale để người khác xem lại được.

### 9.1. Suppression có trách nhiệm

Nếu suppress cảnh báo, ghi lý do, phạm vi nhỏ nhất, owner, điều kiện xem xét lại và issue theo dõi nếu cần. Tránh tắt toàn bộ rule cho project chỉ vì một số cảnh báo không phù hợp.

## 10. Threshold, baseline và quality gate

Codebase lâu năm có thể có hàng nghìn cảnh báo. Chặn build vì toàn bộ legacy debt chưa giải quyết có thể làm pipeline mất tác dụng. Một cách là tạo baseline đã review, rồi ngăn cảnh báo mới hoặc cảnh báo nghiêm trọng hơn được thêm vào.

Baseline không phải giấy phép bỏ qua vĩnh viễn; nó là mốc đo có thể giảm dần.

Quality gate có thể kiểm tra compile/type errors mới, security findings nghiêm trọng, blocker/critical mới, test status, duplication/complexity ở code mới và dependency rules. Không dùng một điểm maintainability tổng hợp làm điều kiện duy nhất.

Generated code, migration scripts, parser, security boundary, domain policy và UI component có profile khác nhau. Threshold đồng nhất có thể tạo noise. Có thể cấu hình scope khác nhau nhưng phải review; không exclude vùng nhạy cảm khỏi security analysis chỉ vì khó đạt metric.

## 11. Ví dụ thực hành: từ cảnh báo đến refactoring

Analyzer báo CheckoutService.placeOrder có cognitive complexity 24, 95 dòng, 8 dependencies, ba nhánh gọi payment provider; method vừa tính discount, ghi repository và tạo email. Lịch sử cho thấy file thường đổi khi provider hoặc khuyến mại đổi.

Không kết luận “complexity 24 nghĩa là phải Extract Method”. Đọc method và nhóm trách nhiệm: pricing policy, provider mapping, persistence, notification, workflow. Xem caller và test để xác định contract.

Một kế hoạch có thể là:

1. Bảo vệ expected pricing và failure behavior bằng tests.
2. Tách pricing policy thuần nếu quy tắc có owner riêng.
3. Tách provider adapter nếu SDK details rò vào use case.
4. Giữ workflow trong application service.
5. Chỉ tách notification nếu template/channel có lifecycle độc lập.
6. Chạy lại static analysis và kiểm tra dependency direction.

Sau refactor, không chỉ nhìn complexity của CheckoutService giảm. Kiểm tra tổng complexity có bị chuyển sang class mới lớn hơn không, dependency xuyên tầng có giảm không, test có khóa private methods không, thêm provider có chỉ cần adapter mới không và thay discount policy có tránh sửa payment adapter không.

Metric giảm nhưng coupling tăng thì chưa chắc là cải thiện.

## 12. Dùng công cụ trong IDE và CI

IDE inspection giúp developer thấy cảnh báo gần thời điểm viết code. Cấu hình IDE và CI nên đồng nhất để tránh kết quả khác nhau.

Pull request analysis có thể hiển thị cảnh báo mới, metric trước/sau, duplication, dependency violations, security findings và coverage của code thay đổi. Review tập trung vào new issues và rủi ro hiện tại, không biến mọi PR thành chiến dịch dọn legacy không liên quan.

Scheduled analysis giúp tìm xu hướng, cycles và debt tích lũy. Kết quả cần owner và cách ưu tiên; dashboard không có hành động sẽ thành noise.

Version công cụ, rule set, exclusions và threshold nên được quản lý có version. Khi nâng tool, ghi nhận thay đổi rule để tránh so sánh metric không tương đương.

## 13. Những sai lầm khi dùng metric

- Tối ưu số thay vì rủi ro: giảm LOC/complexity không tự làm code dễ bảo trì.
- Dùng threshold như luật thiết kế: method vượt 50 dòng không tự động là Long Method.
- Chạy analyzer rồi refactor hàng loạt: thay nhiều module một lượt làm khó xác định regression.
- Suppress để dashboard xanh: suppression rộng che vấn đề.
- Chỉ đo production hoặc chỉ đo test: hai loại code có profile khác nhau.
- Nhầm coverage với chất lượng: coverage cao không bảo đảm assertion tốt.
- Không cập nhật baseline: baseline cũ có thể bỏ sót rule mới hoặc giữ issue đã sửa.

## 14. Checklist chẩn đoán

Khi nhận cảnh báo static analysis:

- Rule và phiên bản công cụ có rõ không?
- Source root và generated/vendor/test code có được phân loại đúng?
- Metric được tính như thế nào?
- Cảnh báo mới hay tồn tại từ baseline?
- Caller và contract của symbol đã được đọc chưa?
- Có dấu hiệu trách nhiệm độc lập, coupling hoặc duplication theo ngữ nghĩa không?
- Test nào bảo vệ behavior liên quan?
- Lịch sử churn/defect có thêm bằng chứng không?
- False positive/accepted risk có rationale và owner không?
- Refactoring giải quyết nguyên nhân hay chỉ giảm metric?
- Có thể sửa nhỏ và kiểm chứng trước–sau không?
- Phân tích lại có xác nhận kết quả mà không chuyển debt sang chỗ khác không?

## 15. Bài tập tình huống

### Bài A — Method dài nhưng ổn định

Analyzer báo parser 120 dòng. Method triển khai grammar có thứ tự, mỗi nhánh tương ứng một production và có test đầy đủ.

**Hướng phân tích:** Đọc grammar, contract và test. Có thể giữ nguyên hoặc tách theo production nếu làm rõ cấu trúc; LOC cao đơn lẻ chưa đủ kết luận smell.

### Bài B — Complexity cao do chính sách

Hàm eligibility có 18 nhánh theo loại khách, khu vực và trạng thái hợp đồng.

**Hướng phân tích:** Kiểm tra các trục policy có owner độc lập không, nhánh có lặp không, có bảng quyết định/Strategy phù hợp không. Test boundary từng quy tắc trước khi refactor.

### Bài C — Class ít dòng nhưng churn cao

Class 60 dòng bị sửa trong gần mọi PR billing và thường phát sinh regression.

**Hướng phân tích:** Churn và defect history là tín hiệu. Xem nhóm lý do thay đổi, caller và dependency; có thể có Divergent Change dù size thấp.

### Bài D — Duplicate code ở hai module

Detector báo hai block giống nhau, nhưng một block áp dụng refund, block kia chargeback.

**Hướng phân tích:** Xác nhận ngữ nghĩa, owner và vòng đời. Cú pháp giống nhau không đủ để Extract Method.

### Bài E — Dependency cycle giữa domain và infrastructure

Analyzer báo Domain import ORM repository và ORM model import domain entity.

**Hướng phân tích:** Kiểm tra hướng phụ thuộc và serialization. Cân nhắc port, mapper hoặc module contract; test wiring và migration.

### Bài F — Cảnh báo nullability ở generated code

Tool báo hàng trăm warning trong mã sinh tự động.

**Hướng phân tích:** Xác minh nguồn generated và quy trình sinh. Có thể exclude đúng output folder khỏi maintainability rule, nhưng không loại source input hoặc security boundary một cách rộng.

### Bài G — Metric giảm nhưng test vỡ

Sau Extract Method, complexity method gốc giảm nhưng test private helper thất bại; behavior public vẫn đúng.

**Hướng phân tích:** Xem assertion có khóa implementation không. Thay bằng behavior tests nếu contract không đổi; vẫn chạy test liên quan để phát hiện lỗi thật.

### Bài H — Metric xanh nhưng production bug

Dashboard không có warning, nhưng caller bỏ qua not-found và gửi email thiếu tên.

**Hướng phân tích:** Static analysis không hiểu mọi semantics. Bổ sung contract/type rõ, test behavior và review caller; dashboard xanh không chứng nhận chất lượng.

### Bài I — Threshold quá thấp

Rule method length báo hàng nghìn issue, đa số là mapper/generated DTO.

**Hướng phân tích:** Đánh giá phân bố, source set và false-positive rate. Điều chỉnh scope/threshold có lý do; tạo baseline đã review và ngăn issue mới ở vùng phù hợp.

### Bài J — Threshold quá cao

Không có warning, nhưng một method điều phối 400 dòng có nhiều policy và side effect.

**Hướng phân tích:** Tìm smell bằng review, churn, test difficulty và dependency. Metric không cảnh báo không có nghĩa không có rủi ro.

## Kết luận

Static analysis là công cụ **sàng lọc và đo tín hiệu**, không phải người thay thế code review. Complexity, size, coupling, duplication và churn giúp tìm vùng đáng đọc; ngữ cảnh, caller, contract, lịch sử và test giúp xác định vấn đề thật.

Hãy bắt đầu từ một cảnh báo cụ thể, đọc rule và code, hình thành giả thuyết có thể kiểm chứng, rồi quyết định fix, monitor, accept hoặc suppress có rationale. Đặt threshold theo baseline và loại code; dùng CI để ngăn debt mới mà không biến metric thành mục tiêu trang trí.

**Một refactoring tốt làm giảm rủi ro và tăng khả năng thay đổi có kiểm soát. Metric chỉ có ý nghĩa khi kết quả được kiểm chứng bằng hành vi, dependency và chi phí bảo trì thực tế.**
