# Quan sát mức phụ thuộc, tính gắn kết và điểm tập trung thay đổi

Một nhóm bảo trì hệ thống đặt hàng có hơn một nghìn file. Trong buổi review, mọi người đều nhận thấy `CheckoutService` “có vẻ phức tạp”, nhưng mỗi người đề xuất một chỗ sửa khác nhau. Dashboard static analysis đánh dấu nhiều hàm có độ phức tạp cao; báo cáo coverage lại cho thấy phần lớn module đã có test. Nhóm chưa biết nên bắt đầu ở đâu.

Khi đối chiếu thêm lịch sử Git, họ phát hiện một cụm file trong checkout vừa có độ phức tạp cao, vừa thường xuyên thay đổi cùng nhau và đã gây nhiều lỗi regression. Một vài file khác có nhiều dòng nhưng gần như ổn định, ít lỗi và ít được chạm tới. Để tìm đúng điểm cần điều tra, nhóm phải quan sát đồng thời **mức phụ thuộc**, **tính gắn kết bên trong module** và **nơi thay đổi tập trung theo thời gian**. Điểm nóng không nhất thiết là file dài nhất; đó thường là nơi các tín hiệu cấu trúc và lịch sử cùng chỉ ra rủi ro.

Công cụ phân tích và chỉ số giúp thu hẹp vùng cần điều tra. Chúng không tự xác định code smell, không biết đầy đủ ý nghĩa nghiệp vụ và không thể thay quyết định của người hiểu hệ thống. Một ngưỡng complexity bị vượt là **tín hiệu để đọc code**; một dòng trùng lặp là **đầu mối để so sánh semantics**; coverage cao là **thông tin về mức độ thực thi test**, không phải giấy chứng nhận behavior đúng.

Bài thuộc chương **Công cụ và chỉ số** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng dẫn nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, rồi kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring. Bài này tập trung vào **quan sát mức phụ thuộc, tính gắn kết và điểm tập trung thay đổi**, dùng dependency metrics, cohesion signals và Git history để tìm vùng cần điều tra rồi xác minh bằng code, test và bối cảnh nghiệp vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt metric, tool finding, code smell và quyết định refactor.
2. Chọn nhóm công cụ phù hợp: static analysis, duplication detection, dependency analysis, Git history, test analysis và runtime profiling.
3. Đọc các chỉ số như cyclomatic complexity, cognitive complexity, LOC, duplication, churn, co-change, fan-in/fan-out, cohesion và test coverage.
4. Kết hợp nhiều tín hiệu để xác định hotspot thay vì xếp hạng theo một con số.
5. Dùng baseline, trend và phạm vi module để tránh áp threshold máy móc.
6. Xác minh một finding bằng caller, domain context, tests, production evidence và người sở hữu nghiệp vụ.
7. Chuyển kết quả đo thành một refactoring nhỏ, có giả thuyết, test và tiêu chí đánh giá sau sửa.

## 1. Công cụ đo được gì, và không đo được gì?

Một công cụ phân tích thường nhìn thấy một phần của hệ thống:

- **Static analyzer** đọc source, AST, type information hoặc rule set để phát hiện cấu trúc đáng nghi.
- **Duplication detector** tìm các đoạn code giống nhau theo token hoặc cấu trúc.
- **Dependency analyzer** dựng graph import/call/package để tìm coupling, cycle và dependency direction.
- **Git analytics** tổng hợp file thay đổi, tác giả, commit, co-change và churn.
- **Test tooling** cho biết test nào chạy code nào, mutation nào bị test phát hiện hoặc còn sống.
- **Runtime profiler/observability** cho biết code thực thi thế nào khi có tải thật.

Các công cụ trả lời câu hỏi khác nhau. Không thể dùng một metric để kết luận tất cả smell.

| Nguồn dữ liệu | Có thể giúp phát hiện | Không tự chứng minh |
| --- | --- | --- |
| Static analysis | Hàm dài, nhánh nhiều, code unreachable, rule violation | Method có sai trách nhiệm nghiệp vụ hay không |
| Duplication detector | Code trùng theo token/AST | Hai đoạn có cùng semantics và nên dùng chung abstraction |
| Dependency graph | Coupling, cycle, fan-in/fan-out | Một dependency là xấu trong mọi ngữ cảnh |
| Git history | Hotspot, churn, co-change | Một file đổi nhiều là thiết kế tệ |
| Coverage | Code được thực thi trong test | Assertion có kiểm tra kết quả đúng hay không |
| Mutation testing | Test có phát hiện một số thay đổi giả định không | Hệ thống không còn bug |
| Profiler/trace | Đường chạy nóng, latency và thời gian chờ | Code nóng cần refactor cấu trúc |
| Incident/defect data | Vùng liên quan lỗi thực tế | Nguyên nhân gốc là code smell nào |

**Metric là tín hiệu, không phải verdict.** Một finding đáng ưu tiên khi nó có bằng chứng từ nhiều nguồn và liên quan đến một vấn đề thực tế.

## 2. Điểm tập trung thay đổi và hotspot là gì?

Một **hotspot** là một phần code có mức rủi ro hoặc chi phí bảo trì đáng quan tâm. Có thể hình dung hotspot qua năm chiều:

1. **Complexity**: khó hiểu, nhiều nhánh hoặc nhiều trạng thái.
2. **Cohesion**: các method/field trong một module có cùng phục vụ một trách nhiệm hay bị gom từ nhiều lý do thay đổi.
3. **Dependency**: module phụ thuộc bao nhiêu thành phần, có vòng lặp hoặc contract quá rộng không.
4. **Change concentration**: thay đổi có tập trung vào một số file và những file nào thường đổi cùng nhau.
5. **Impact/evidence**: caller quan trọng, bug, incident, rollback, test khó viết hoặc lỗi tái diễn.

Một file có complexity cao nhưng ổn định, cohesive và ít ảnh hưởng có thể chưa cần ưu tiên. Một module có complexity vừa phải nhưng cohesion thấp, phụ thuộc nhiều nơi và liên tục đổi cùng các consumer có thể cần được điều tra sớm hơn.

### 2.1. Bản đồ hotspot minh họa

| Thành phần | Complexity | Cohesion | Dependency | Churn/co-change | Defect gần đây |
| --- | ---: | ---: | ---: | ---: | ---: |
| `CheckoutService` | Cao | Thấp | Fan-out cao | Cao | Nhiều |
| `DateFormatter` | Thấp | Cao | Fan-in cao | Cao, ít co-change | Ít |
| `LegacyReportBuilder` | Cao | Trung bình | Thấp | Thấp | Ít |
| `TaxPolicy` | Trung bình | Cao | Fan-in cao | Trung bình | Có lỗi tính tiền |
| `InvoicePresenter` | Thấp | Trung bình | Co-change với TaxPolicy | Thấp | Sai total hiển thị |

Đây là dữ liệu giả định. Không có công thức xếp hạng phổ quát cho mọi dự án. Bảng cho thấy cần kết hợp **độ phức tạp, cohesion, dependency, thay đổi tập trung và lỗi**.

### 2.2. Hotspot không đồng nghĩa với code smell

Hotspot là nơi nên điều tra trước. Code smell là một dấu hiệu thiết kế cần xác minh. Ví dụ:

- Một file generated có hàng nghìn dòng nhưng không nên refactor thủ công.
- Một adapter có nhiều nhánh vì phải map nhiều vendor, có thể là trách nhiệm hợp lệ.
- Một hàm tính thuế có nhiều nhánh do luật nghiệp vụ phức tạp; cần kiểm tra liệu các nhánh có thể được biểu diễn bằng policy rõ ràng.
- Một module ít churn nhưng là điểm vào của luồng thanh toán quan trọng; impact cao vẫn đáng kiểm tra.

## 3. Nhóm công cụ nên biết

Không cần cài mọi công cụ. Chọn theo câu hỏi cần trả lời và hệ sinh thái của repository.

| Nhóm | Ví dụ công cụ | Dùng để |
| --- | --- | --- |
| Static analysis / lint | ESLint, typescript-eslint, SonarQube, compiler diagnostics | Complexity, rule violation, dead code, maintainability findings |
| Duplication | jscpd, Sonar duplication analysis | Tìm đoạn code giống nhau |
| Dependency architecture | dependency-cruiser, Nx module boundaries, Madge | Dependency graph, cycle, import boundary |
| Git history | git log, Code Maat, git-of-theseus | Churn, co-change, ownership và hotspot |
| Coverage | Vitest coverage, Jest coverage, Istanbul/nyc | Statement/branch/function coverage |
| Mutation testing | Stryker Mutator | Đánh giá test có phát hiện thay đổi sai không |
| Runtime profiling | Node.js profiler, Chrome DevTools, clinic.js | CPU profile, memory và event-loop behavior |
| Observability | OpenTelemetry, tracing/metrics backend | Latency, error rate, dependency timing |

Tên công cụ chỉ là ví dụ. Trước khi chọn, kiểm tra ngôn ngữ, build system, CI, license, khả năng tích hợp và chi phí vận hành của dự án.

### 3.1. Bắt đầu bằng công cụ sẵn có

Một quy trình thực tế có thể bắt đầu với:

- Compiler và linter đã được CI chạy.
- Coverage report của test suite hiện tại.
- Git history trong khoảng thời gian đủ đại diện.
- Search/import graph cho các module đang được điều tra.
- Incident hoặc defect list đã có.

Chỉ bổ sung công cụ mới khi nó trả lời một câu hỏi chưa được giải đáp. Một dashboard phức tạp không tự làm thiết kế tốt hơn.

## 4. Độ phức tạp: Cyclomatic và Cognitive Complexity

### 4.1. Cyclomatic Complexity

**Cyclomatic Complexity** (độ phức tạp chu trình) ước lượng số đường đi độc lập trong control flow. Một cách diễn giải đơn giản là bắt đầu từ 1 rồi cộng thêm cho các điểm quyết định như `if`, `case`, vòng lặp và một số toán tử điều kiện tùy quy tắc của công cụ.

Ví dụ:

~~~typescript
function calculateFee(
  amount: number,
  isMember: boolean,
  region: "NORTH" | "SOUTH"
): number {
  let fee = 0;
  if (amount > 1_000_000) {
    fee = 0;
  } else {
    fee = 20_000;
  }
  if (isMember) {
    fee -= 5_000;
  }
  if (region === "SOUTH") {
    fee += 3_000;
  }
  return fee;
}
~~~

Hàm có nhiều điểm quyết định độc lập. Cyclomatic Complexity giúp ước lượng số nhánh cần chú ý khi test, nhưng **không đo trực tiếp mức khó hiểu của domain**. Một switch có 15 case nhưng mỗi case đơn giản có thể dễ hiểu hơn ba nested condition phụ thuộc nhiều trạng thái.

### 4.2. Cognitive Complexity

**Cognitive Complexity** cố gắng phản ánh mức khó theo dõi của người đọc, thường tăng khi có nested control flow, break in linear flow hoặc cấu trúc điều kiện phức tạp. Quy tắc cụ thể phụ thuộc analyzer.

So sánh:

~~~typescript
function canIssueA(invoice: Invoice, user: User): boolean {
  if (invoice.status === "DRAFT") {
    if (user.active) {
      if (user.permissions.includes("INVOICE_ISSUE")) {
        return invoice.totalVnd >= 0;
      }
    }
  }
  return false;
}
~~~

và:

~~~typescript
function canIssueB(invoice: Invoice, user: User): boolean {
  if (invoice.status !== "DRAFT") return false;
  if (!user.active) return false;
  if (!user.permissions.includes("INVOICE_ISSUE")) return false;
  return invoice.totalVnd >= 0;
}
~~~

Hai hàm có thể có logic tương đương nhưng cấu trúc lồng nhau khác nhau. Guard clauses làm luồng đọc tuyến tính hơn. Tuy nhiên, không phải cứ giảm Cognitive Complexity là đúng; hãy xác nhận **cùng behavior, cùng thứ tự validation và cùng error semantics**.

### 4.3. Đọc metric ở đúng cấp độ

Đừng chỉ xem complexity trung bình của repository. Hãy xem:

- Complexity theo method/function.
- Complexity theo class/module.
- Top findings có ảnh hưởng tới luồng nghiệp vụ quan trọng.
- Trend qua các lần build.
- Complexity kết hợp churn và defect.

Một repository có điểm trung bình thấp vẫn có thể chứa một hotspot nghiêm trọng bị che bởi hàng nghìn file đơn giản.

## 5. LOC, class size và số trách nhiệm

**Lines of Code (LOC)** thường được dùng để nhận diện file/class lớn, nhưng LOC chỉ đo kích thước văn bản.

Một class dài có thể chứa:

- Nhiều method nhỏ, mỗi method có một trách nhiệm rõ.
- Một nhóm mapping/generated code ít thay đổi.
- Một class có nhiều lý do thay đổi và phụ thuộc không liên quan.

Vì vậy, hãy kết hợp:

| Tín hiệu | Có thể gợi ý | Cần xác minh |
| --- | --- | --- |
| LOC cao | Large Class hoặc module quá rộng | Có nhiều lý do thay đổi không? |
| Method count cao | Nhiều hành vi trong một class | Các method có cohesion không? |
| Field count cao | Nhiều state/knowledge | Các field có cùng vòng đời không? |
| Dependency count cao | Coupling lớn | Có thể tách port/adapter không? |
| Public method count cao | API surface rộng | Consumer cần bao nhiêu contract? |
| Method dài | Long Method | Có nhiều đoạn có ý nghĩa riêng không? |

### 5.1. Ví dụ class lớn nhưng chưa chắc xấu

Một generated API client có 300 method tương ứng endpoint. Nếu file được sinh tự động, không chứa domain policy và có owner rõ, không nên refactor bằng tay chỉ vì method count cao.

Một class chỉ 120 dòng nhưng vừa kiểm tra quyền, tính tiền, ghi DB, gửi email và tạo report có thể đáng lo hơn. **Số lượng trách nhiệm quan trọng hơn kích thước thuần túy.**

## 6. Duplication detection: giống cú pháp chưa chắc giống quy tắc

Duplication detector tìm code giống nhau bằng:

- Token sequence.
- AST hoặc cấu trúc cú pháp.
- Block similarity.
- Similarity sau khi chuẩn hóa tên biến/literal.

Ví dụ hai hàm:

~~~typescript
function taxForInvoice(amount: number): number {
  return Math.round(amount * 0.1);
}

function taxForCreditNote(amount: number): number {
  return Math.round(amount * 0.1);
}
~~~

Hai đoạn giống nhau. Nhưng trước khi extract, cần hỏi:

- Invoice và credit note có cùng policy thuế không?
- Rounding có cùng semantics không?
- Hai nghiệp vụ có cùng owner và lifecycle không?
- Khi một policy đổi, chúng có phải đổi cùng nhau không?

Nếu cùng contract, có thể tạo một policy dùng chung. Nếu khác semantics dù code hiện tại giống, giữ riêng hoặc dùng abstraction có tên thể hiện khác biệt.

### 6.1. Ví dụ false positive

~~~typescript
function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

function normalizeCouponCode(value: string): string {
  return value.trim().toLowerCase();
}
~~~

Code giống nhau, nhưng email và coupon có thể có quy tắc case sensitivity khác nhau trong tương lai. Nếu domain owner và contract độc lập, một chút duplication có thể là lựa chọn tốt để giữ quyền thay đổi riêng.

### 6.2. Dùng duplication finding như danh sách điều tra

Với mỗi cụm trùng:

1. Đọc cả hai đoạn trong context caller.
2. So sánh input, output, exception và side effect.
3. Kiểm tra lịch sử thay đổi có co-change không.
4. Xác định owner và lý do thay đổi.
5. Chỉ extract khi semantics thực sự chung.

**Không refactor hàng loạt mọi finding của duplication detector.**

## 7. Git churn và change coupling

Một file thường xuyên bị sửa có thể là hotspot. Hai file thường xuyên thay đổi cùng nhau có thể đang chia sẻ một quyết định hoặc bị ghép cứng.

### 7.1. Churn

**Churn** là lượng thay đổi của file trong một khoảng thời gian, có thể tính theo số commit, số lần sửa hoặc số dòng thêm/xóa. Cách đo khác nhau giữa công cụ.

Churn cao có thể do:

- Một module đang phát triển tích cực.
- Một file được dùng làm integration point.
- Nhiều thay đổi nghiệp vụ đổ vào một class.
- Code generated hoặc formatting khiến diff lớn.
- Một file có nhiều bug/regression.

Churn là tín hiệu, không phải verdict. Hãy loại trừ generated files, vendored code, lockfiles và các thay đổi format hàng loạt.

### 7.2. Change coupling / co-change

Hai file có **co-change** khi thường xuất hiện trong cùng commit/PR. Co-change cao có thể gợi ý:

- Một quy tắc bị phân tán.
- Hai module phụ thuộc nhau qua contract chưa rõ.
- Một change request hợp lệ cần cập nhật nhiều boundary.
- PR thường gom nhiều việc không liên quan.

Ví dụ: mỗi lần sửa `TaxPolicy` lại phải sửa `InvoicePresenter` để tính lại thuế là tín hiệu đáng điều tra. Nhưng mỗi lần đổi schema API, cả request DTO và response DTO cùng đổi có thể là thay đổi hợp lệ.

### 7.3. Đọc lịch sử theo yêu cầu, không chỉ theo commit

Hãy chọn một nhóm issue/PR cùng loại, chẳng hạn:

- Thêm payment provider.
- Thay đổi invoice status.
- Thêm subscription plan.
- Điều chỉnh tax rule.

Sau đó lập ma trận:

| Yêu cầu | Billing service | Tax policy | Invoice presenter | Report | Test |
| --- | --- | --- | --- | --- | --- |
| Thay rate | Sửa | Sửa | Sửa | Sửa | Sửa |
| Thêm category | Sửa | Sửa | Có thể | Có thể | Sửa |
| Đổi label | Không | Không | Sửa | Không | Sửa |

Nếu thay rate luôn làm các consumer tự sửa công thức, có thể có rule duplication. Nếu chỉ thêm field vào report thì nhiều file thay đổi chưa chắc là smell.

## 8. Dependency metrics: fan-in, fan-out và cycles

### 8.1. Fan-in

**Fan-in** là số thành phần phụ thuộc vào một module/class/function. Fan-in cao có thể cho thấy thành phần đó là API trung tâm hoặc shared dependency.

Rủi ro khi:

- API thay đổi thường xuyên.
- Consumer phụ thuộc vào internal details.
- Behavior không tương thích có thể ảnh hưởng nhiều luồng.
- Không có owner hoặc versioning rõ.

Fan-in cao cũng có thể là điều mong muốn đối với một interface ổn định.

### 8.2. Fan-out

**Fan-out** là số dependency mà một module/class sử dụng. Fan-out cao có thể làm unit test và thay đổi khó hơn vì module biết quá nhiều collaborator.

Hãy xem:

- Có dependency nào không cần cho mọi method không?
- Một class có đang điều phối nhiều domain không?
- Có thể dùng port nhỏ theo use case không?
- Dependency có đảo chiều không?

### 8.3. Circular dependency

Một cycle giữa các module có thể làm build, test, migration và ownership khó hiểu. Tuy nhiên, cần đọc cycle ở cấp **module/package**, không chỉ một import type được compiler erase.

~~~mermaid
flowchart LR
  A["Order"] --> B["Billing"]
  B --> C["Notification"]
  C --> A
~~~

Ví dụ vòng phụ thuộc Order → Billing → Notification → Order. Có thể cần event/port hoặc một orchestration layer có owner rõ. Không nên phá cycle bằng cách chuyển mọi interface vào một package common không có ownership.

### 8.4. Tính gắn kết: LCOM và cohesion theo trách nhiệm

**Cohesion (tính gắn kết)** mô tả mức độ các thành phần bên trong một module/class cùng phục vụ một mục đích. Một class có cohesion tốt thường có các method phối hợp trên cùng một nhóm state hoặc cùng hoàn thành một trách nhiệm dễ gọi tên. Cohesion thấp có thể xuất hiện khi một class chứa nhiều nhóm method gần như độc lập, mỗi nhóm dùng một phần field khác nhau và thay đổi vì lý do khác nhau.

Một số công cụ báo các metric như:

- **LCOM (Lack of Cohesion of Methods)**: một họ metric ước lượng mức độ method trong class không chia sẻ field/quan hệ. Có nhiều biến thể LCOM với công thức và chiều diễn giải khác nhau; cần đọc đúng định nghĩa của tool đang dùng.
- **TCC (Tight Class Cohesion)**: trong một số định nghĩa, đo tỷ lệ cặp method có liên hệ trực tiếp thông qua field chung. TCC cao có thể gợi ý method gắn với cùng state, nhưng không chứng minh class có một trách nhiệm nghiệp vụ đúng.
- **Module cohesion theo dependency**: xem các thành phần nội bộ có kết nối để cùng cung cấp một capability hay tạo thành nhiều cụm ít liên quan.

Ví dụ một `BillingManager` có nhóm method `calculateTax`, `createInvoice`, `sendReminder` và `buildRevenueReport`. Nếu nhóm tính thuế dùng `TaxRule`, nhóm invoice dùng `InvoiceRepository`, nhóm reminder dùng `Mailer`, nhóm report dùng `ReportQuery`, các cụm field/dependency tách rời có thể gợi ý nhiều trách nhiệm. Nhưng trước khi tách, cần đọc workflow: một application service có thể điều phối nhiều collaborator mà vẫn có một use case cohesive.

| Tín hiệu cohesion | Có thể gợi ý | Cần xác minh |
| --- | --- | --- |
| LCOM cao theo định nghĩa tool | Nhiều method không chia sẻ state | Các method có thuộc nhiều trách nhiệm hay chỉ là pure functions? |
| TCC thấp | Ít liên hệ trực tiếp giữa method | Có nên tách module hay class chỉ đang cung cấp API chức năng? |
| Nhiều cụm field/dependency riêng | Một class có nhiều nhóm nội bộ | Mỗi nhóm có owner/lý do thay đổi riêng không? |
| Cohesion thấp và co-change theo cụm | Nhóm method thay đổi theo các yêu cầu khác nhau | Có thể tách theo capability mà không phá transaction/workflow không? |

**Không so sánh LCOM giữa các tool như cùng một đơn vị** nếu chúng dùng biến thể khác nhau. Metric cohesion có thể báo một class đáng xem, nhưng không thể thay việc xác định trách nhiệm, invariant và lifecycle.

### 8.5. Ghép cohesion với coupling

Cohesion và coupling nên được đọc cùng nhau:

- **Cohesion cao, coupling hợp lý**: module có trách nhiệm rõ và chỉ phụ thuộc các contract cần thiết.
- **Cohesion thấp, coupling cao**: ứng viên mạnh để điều tra vì class/module vừa gom nhiều việc vừa biết quá nhiều collaborator.
- **Cohesion cao, fan-in cao**: có thể là capability ổn định được nhiều nơi dùng; fan-in cao không tự là vấn đề.
- **Cohesion thấp, fan-in thấp**: có thể là module ít dùng hoặc code legacy; mức ưu tiên phụ thuộc impact và lịch sử defect.

Không cố tối đa hóa cohesion bằng cách tách mỗi method thành một class. Một abstraction quá nhỏ có thể tăng coupling và navigation cost.

## 9. Test metrics: coverage và mutation score

### 9.1. Coverage đo điều gì?

Coverage thường có nhiều dạng:

- **Statement coverage**: tỷ lệ statement được thực thi.
- **Branch coverage**: tỷ lệ nhánh điều khiển được thực thi.
- **Function coverage**: tỷ lệ function được gọi.
- **Line coverage**: tỷ lệ dòng được chạy.

Ví dụ một function:

~~~typescript
function discount(amount: number, isMember: boolean): number {
  if (isMember) return amount * 0.9;
  return amount;
}
~~~

Test chỉ gọi với `isMember = true` có thể cho statement coverage cao nhưng không chạy nhánh false. Branch coverage giúp nhận ra thiếu nhánh này.

### 9.2. Coverage không chứng minh assertion có ý nghĩa

~~~typescript
it("calls discount", () => {
  discount(100, true);
  expect(true).toBe(true);
});
~~~

Test thực thi code nhưng không kiểm tra kết quả. Coverage có thể tăng mà chất lượng bảo vệ behavior không tăng.

### 9.3. Mutation testing

Mutation testing tạo thay đổi nhỏ có chủ đích trong source, ví dụ:

- Đổi `>` thành `>=`.
- Đổi `&&` thành `||`.
- Đổi return value.
- Bỏ một validation.
- Thay một constant hoặc branch.

Nếu test vẫn xanh, mutation đó **survived**; test suite có thể chưa phát hiện một lỗi tương ứng. Mutation score là một tín hiệu về sức mạnh của test, nhưng mutation tool có thể tạo equivalent mutants hoặc mutation không liên quan contract.

### 9.4. Ví dụ

~~~typescript
function canRefund(amountVnd: number, captured: boolean): boolean {
  return captured && amountVnd > 0;
}
~~~

Nếu mutation đổi `amountVnd > 0` thành `amountVnd >= 0` mà test vẫn xanh, cần thêm test amount bằng 0. Đây là một test case biên có ý nghĩa nếu contract quy định refund phải lớn hơn 0.

### 9.5. Đừng đặt mục tiêu coverage tuyệt đối

Một ngưỡng coverage có thể hữu ích như guardrail, nhưng:

- Không phải mọi dòng đều có cùng mức rủi ro.
- Generated code và adapter mỏng có thể cần chiến lược khác.
- Test khó viết có thể chỉ ra coupling, nhưng cũng có thể do môi trường phức tạp.
- Coverage cao không thay thế contract, integration hoặc production monitoring.

Ưu tiên test cho **logic quan trọng, nhánh rủi ro và regression đã xảy ra**.

## 10. Runtime profiling: tìm code nóng, không tìm code xấu

Profiler và tracing giúp xác định nơi tiêu tốn tài nguyên:

- CPU time.
- Memory allocation/retention.
- Event loop delay.
- Database query latency.
- External dependency latency.
- Request error rate và tail latency.

Một hàm xuất hiện nhiều trong CPU profile có thể là hotspot hiệu năng, nhưng chưa chắc là code smell. Nếu thời gian chủ yếu nằm ở network/DB wait, refactor method có thể không cải thiện latency.

### 10.1. Phân biệt CPU time với wall-clock time

Ví dụ request mất 900 ms:

| Thành phần | Thời gian |
| --- | ---: |
| CPU xử lý | 40 ms |
| DB wait | 500 ms |
| External payment provider | 300 ms |
| Queue/scheduling/other | 60 ms |

Tối ưu một method chiếm 15 ms CPU không thể giải quyết phần lớn 800 ms chờ. Cần trace theo span và xác định bottleneck trước.

### 10.2. Performance hotspot và maintainability hotspot

| Loại hotspot | Bằng chứng | Mục tiêu |
| --- | --- | --- |
| Performance hotspot | CPU/memory/latency cao | Tối ưu runtime |
| Maintainability hotspot | Complexity, churn, defect và review pain cao | Refactor cấu trúc |
| Reliability hotspot | Incident, retry, timeout và error rate | Tăng độ tin cậy |
| Security hotspot | Boundary, authorization và data exposure | Sửa control/security design |

Một vùng code có thể thuộc nhiều nhóm, nhưng phải ghi rõ mục tiêu. Đừng dùng refactor cấu trúc để tuyên bố đã giải quyết bottleneck chưa được đo.

## 11. Ghép metric với từng code smell

| Code smell | Tín hiệu công cụ/chỉ số | Bằng chứng cần đọc |
| --- | --- | --- |
| **Long Method** | LOC/function, Cognitive Complexity, branch count | Các đoạn có mục đích/abstraction riêng không? |
| **Large Class** | LOC/class, method/field count, dependency count, LCOM/TCC hoặc cohesion theo dependency | Có nhiều lý do thay đổi và nhóm trách nhiệm không? |
| **Duplicate Code** | Duplication percentage, repeated blocks | Semantics, owner và lịch sử thay đổi có giống nhau không? |
| **Feature Envy** | Access đến nhiều field/method của object khác, dependency patterns | Quyết định thực sự thuộc object/module nào? |
| **Shotgun Surgery** | Churn/co-change, số file sửa theo một change request | Nhiều điểm sửa có cùng một quy tắc bị phân tán không? |

Một số tool có rule gần với smell, nhưng **Feature Envy và Shotgun Surgery thường cần context/history** mà static analyzer không thể suy ra đầy đủ.

### 11.1. Long Method

Đừng chỉ chọn function dài nhất. Tìm function vừa:

- Có complexity cao.
- Bị sửa nhiều.
- Có nhiều lỗi hoặc test khó.
- Chứa các block có thể mô tả bằng tên nghiệp vụ riêng.

Một hàm 80 dòng với một thuật toán tuyến tính có thể dễ hiểu; một hàm 25 dòng có 6 nested condition có thể khó hơn.

### 11.2. Large Class

Kết hợp LOC, dependency count, co-change và ownership. Nếu một class thay đổi vì invoice formatting, authorization và payment retry, có thể có nhiều trách nhiệm. Nếu class lớn vì chứa một bảng dữ liệu/enum ổn định, không nhất thiết cần tách.

### 11.3. Duplicate Code

Dùng detector để tìm candidate, sau đó so sánh behavior. Đoạn code giống cú pháp có thể thuộc policy khác nhau; đoạn code không giống cú pháp vẫn có thể lặp cùng một quyết định nghiệp vụ.

### 11.4. Feature Envy

Static analysis có thể báo một method truy cập nhiều field từ collaborator. Hãy kiểm tra method có:

- Đọc dữ liệu rồi quyết định thay object đó.
- Chỉ chuyển tiếp hoặc map dữ liệu ở boundary.
- Thực thi policy thuộc aggregate khác.

Không move method máy móc nếu method là application service hoặc adapter đúng vai trò.

### 11.5. Shotgun Surgery

Dùng Git history và issue/PR để tìm thay đổi cùng một rule lan nhiều file. Xác minh từng file là logic lặp hay boundary cần cập nhật. Số file trong diff không đủ để kết luận.

## 12. Ví dụ thực hành: chọn hotspot từ nhiều nguồn

Giả sử nhóm có các finding:

| Finding | Static analysis | Git history | Test/defect | Bối cảnh |
| --- | --- | --- | --- | --- |
| `CheckoutService.calculateTotal` | Complexity cao | Churn cao | Lỗi rounding lặp lại | Nhiều policy trong một method |
| `DateFormatter.format` | Complexity thấp | Churn cao | Không có defect | Nhiều locale được bổ sung |
| `InvoicePresenter.render` | LOC trung bình | Co-change với TaxPolicy | Sai total hiển thị | Có thể tự tính lại thuế |
| `LegacyReportBuilder` | LOC rất cao | Churn thấp | Không có defect gần đây | Generated/template mapping |

### 12.1. Chọn điểm điều tra

`CheckoutService.calculateTotal` và `InvoicePresenter.render` là hai ứng viên đáng đọc cùng nhau:

- Một nơi có complexity và churn cao.
- Một nơi co-change với tax policy và từng hiển thị sai total.
- Cả hai có thể đang tự quyết định cách tính tiền.

Không cần bắt đầu bằng `LegacyReportBuilder` chỉ vì nó dài nhất.

### 12.2. Đưa ra giả thuyết

> Giả thuyết: Quy tắc tính thuế và làm tròn đang bị phân tán giữa checkout và presenter. Khi policy đổi, cả hai phải sửa; presenter có thể tính lại từ dữ liệu không cùng snapshot.

Giả thuyết này có thể đúng hoặc sai. Cần đọc code, caller, contract và invoice data để xác minh.

### 12.3. Xác minh bằng test và lịch sử

- Tìm các PR thay đổi tax rate và xem file nào cùng sửa.
- So sánh công thức giữa checkout và presenter.
- Tạo input edge case làm hai kết quả khác nhau.
- Kiểm tra invoice có lưu tax amount/rate/policy version không.
- Xem presenter đang đọc snapshot hay tự gọi policy hiện hành.
- Viết test bảo vệ contract trước khi thay cấu trúc.

Nếu xác nhận cùng một rule bị copy, có thể extract TaxPolicy/PriceSnapshot. Nếu presenter cần hiển thị một giá trị đã lưu, chuyển nó sang read snapshot thay vì tính lại.

## 13. Dùng ngưỡng và baseline một cách thận trọng

Một số công cụ cho phép cấu hình threshold, ví dụ:

- Function có Cognitive Complexity trên ngưỡng.
- File có duplication vượt tỷ lệ.
- Class có LOC hoặc dependency count lớn.
- Coverage branch giảm dưới baseline.
- Module tạo cycle mới.

Ngưỡng chỉ hữu ích khi phù hợp ngôn ngữ, framework, quy mô và lịch sử của repository.

### 13.1. Baseline thay vì áp luật toàn repo ngay lập tức

Nếu repository legacy có hàng trăm finding:

1. Ghi baseline tại một commit/version xác định.
2. Không để finding cũ tăng thêm trong code mới.
3. Ưu tiên sửa hotspot có defect/churn/impact cao.
4. Hạ baseline theo từng đợt có mục tiêu.
5. Định kỳ xem lại rule/threshold khi kiến trúc thay đổi.

Một quality gate có thể áp dụng quy tắc **không làm xấu thêm** trước, rồi mới giảm nợ kỹ thuật cũ. Điều này giúp nhóm không phải refactor hàng loạt chỉ để pipeline xanh.

### 13.2. Trend có ý nghĩa hơn snapshot

Một file complexity 18 không nói nhiều nếu không biết:

- Trước đây là 30 hay 5?
- Nó có đang tăng không?
- Có thêm test tương ứng không?
- Có giảm defect sau refactor không?
- Module có thêm capability mới khiến complexity tăng hợp lý không?

Theo dõi trend qua nhiều release để xem thiết kế đang cải thiện hay xấu đi.

### 13.3. Threshold không phải chuẩn chất lượng phổ quát

Không nên tuyên bố mọi method phải dưới 10 nhánh, mọi class dưới 200 dòng hoặc coverage phải 100%. Có thể dùng threshold làm cảnh báo nội bộ, nhưng phải có **lý do, ngoại lệ có owner và review định kỳ**.

## 14. Ví dụ command và cách đọc output

Các lệnh sau chỉ là ví dụ cho một repository TypeScript/JavaScript. Chỉ chạy công cụ phù hợp với package manager và script thực tế; không sao chép nguyên lệnh nếu project dùng cấu hình khác.

### 14.1. ESLint

~~~bash
npx eslint src --format stylish
~~~

Dùng để tìm rule violation, complexity rule nếu đã bật, unused code và các pattern đáng nghi. ESLint không tự phát hiện mọi smell; rule set cần được cấu hình và review.

### 14.2. jscpd

~~~bash
npx jscpd src --min-lines 8 --min-tokens 60
~~~

Tìm block có mức tương đồng theo cấu hình. Kiểm tra false positives do generated code, fixtures, schema hoặc code template trước khi tạo refactor task.

### 14.3. dependency-cruiser

~~~bash
npx depcruise src --output-type err
~~~

Lệnh cần file cấu hình dependency-cruiser trong project. Dùng để phát hiện cycle hoặc vi phạm rule architecture đã khai báo; không có config thì tool chưa biết boundary mong muốn.

### 14.4. Coverage

~~~bash
npx vitest run --coverage
~~~

Chạy theo cấu hình Vitest và provider coverage của repository. Đọc cả branch coverage và file trọng yếu, không chỉ tổng phần trăm.

### 14.5. Mutation testing

~~~bash
npx stryker run
~~~

Chạy theo cấu hình Stryker đã có. Mutation testing có thể tốn thời gian; bắt đầu ở một module/hotspot quan trọng thay vì toàn repo nếu chi phí lớn.

### 14.6. Git churn cơ bản

~~~bash
git log --since="90 days ago" --name-only --pretty=format: -- src
~~~

Lệnh liệt kê file xuất hiện trong lịch sử 90 ngày. Nó chưa tính churn chính xác, không loại mọi noise và không phân biệt commit format với thay đổi nghiệp vụ. Có thể dùng script hoặc công cụ Git analytics để tổng hợp theo file/PR.

### 14.7. Không đọc output như danh sách việc phải làm

Với mỗi finding:

- Mở source và caller.
- Xem rule/tool version và config.
- Kiểm tra file generated/test/fixture.
- So sánh với baseline.
- Tìm bằng chứng defect hoặc change coupling.
- Ghi quyết định: refactor, theo dõi, chấp nhận hoặc false positive.

## 15. Ưu tiên công việc: impact × evidence × effort

Khi có nhiều hotspot, nhóm cần một cách ưu tiên minh bạch. Có thể dùng một bảng định tính:

| Yếu tố | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Impact | Nội bộ, ít caller | Một luồng nghiệp vụ | Payment, identity, dữ liệu quan trọng |
| Evidence | Một tool finding | Nhiều metric cùng báo | Finding + defect/incident thực |
| Change frequency | Hiếm | Thỉnh thoảng | Thường xuyên |
| Change risk | Dễ rollback | Có consumer | Có dữ liệu/contract khó phục hồi |
| Effort | Nhỏ | Vừa | Lớn/khó tách |

Không cần cộng thành điểm chính xác nếu dữ liệu không đáng tin. Dùng bảng để giải thích tại sao nhóm chọn một hotspot trước. Một refactor nhỏ ở vùng rủi ro cao có thể đáng ưu tiên hơn một đợt làm sạch lớn nhưng không có evidence.

### 15.1. Tách mức ưu tiên khỏi mức độ chắc chắn

Một vấn đề có impact cao nhưng evidence yếu có thể cần **điều tra trước**, chưa phải refactor ngay. Một vấn đề impact trung bình nhưng đã có defect tái diễn và test reproduction có thể đủ điều kiện sửa.

Ghi riêng:

- **Priority**: nếu vấn đề đúng, hậu quả lớn đến đâu?
- **Confidence**: bằng chứng cho giả thuyết mạnh đến mức nào?
- **Effort**: thay đổi có thể triển khai và rollback ra sao?

## 16. Chọn refactoring sau khi đã xác minh

| Finding đã xác minh | Kỹ thuật có thể phù hợp | Bằng chứng cần giữ |
| --- | --- | --- |
| Một method có nhiều bước nghiệp vụ rõ | Extract Method / Decompose Conditional | Output và nhánh cũ |
| Class có nhóm trách nhiệm độc lập | Extract Class / Move Method | Contract của từng owner |
| Hai đoạn trùng cùng semantics | Extract Function / Pull Up Method | Tests cho cả hai caller |
| Một method dùng nhiều dữ liệu của object khác | Move Method hoặc domain service | Invariant và dependency direction |
| Một rule sửa nhiều nơi | Encapsulate Policy / Move Method / Extract Module | Change-impact tests |
| Module phụ thuộc vòng | Introduce Port/Adapter, dependency inversion | Architecture fitness tests |
| Test không phát hiện lỗi nhỏ | Thêm behavior/contract/property test | Mutation và regression evidence |

Không chọn refactoring chỉ vì metric giảm. Một Extract Class có thể làm LOC của class cũ nhỏ hơn nhưng tạo coupling mới. Một Strategy có thể giảm switch nhưng tăng abstraction không cần thiết. Mỗi refactor cần giải thích **vấn đề, mục tiêu, behavior phải giữ và cách đo lại**.

## 17. Bẫy khi dùng công cụ và chỉ số

### Bẫy A — Tối ưu để đạt điểm

Chia một method thành nhiều hàm một dòng chỉ để giảm complexity có thể làm code khó theo dõi hơn. Hãy tối ưu khả năng hiểu và trách nhiệm, không tối ưu con số.

### Bẫy B — Refactor file dài nhất

LOC không cho biết risk. Generated code hoặc dữ liệu khai báo có thể dài nhưng ổn định.

### Bẫy C — Extract mọi duplication

Code giống nhau chưa chắc có cùng semantics hoặc owner. Extract sai có thể tạo coupling và thay đổi độc lập trở nên khó.

### Bẫy D — Dùng coverage làm thước đo đúng/sai

Coverage không kiểm tra assertion có giá trị. Bổ sung expected behavior, branch tests và mutation evidence cho hotspot.

### Bẫy E — Dùng co-change mà không đọc PR

Một commit có thể chứa formatting, rename hoặc việc gom nhiều task. Xem change request và lý do file cùng sửa.

### Bẫy F — Bỏ qua generated/vendor code

Tool có thể báo hàng loạt finding không thuộc source do team sở hữu. Cấu hình exclusion rõ, nhưng không loại file chỉ để dashboard đẹp.

### Bẫy G — Threshold giống nhau cho mọi module

Một parser, controller và domain policy có đặc tính khác nhau. Threshold nên là guardrail theo context, không phải luật tuyệt đối.

### Bẫy H — Chỉ đo static code, bỏ runtime

Một module có complexity thấp vẫn có thể là bottleneck DB hoặc network. Dùng profiler/trace khi mục tiêu là hiệu năng.

### Bẫy I — Chỉ đo runtime, bỏ maintainability

Code chạy nhanh có thể khó thay đổi và liên tục gây lỗi. Performance profile không thay thế Git history và design review.

### Bẫy J — Chạy mutation testing toàn repo quá sớm

Mutation testing tốn thời gian. Bắt đầu từ hotspot có rủi ro và test suite ổn định, sau đó mở rộng.

### Bẫy K — Gộp metric thành một điểm số bí ẩn

Một risk score không giải thích được vì sao module được xếp hạng có thể gây tranh cãi. Giữ các chiều riêng và nêu evidence.

### Bẫy L — Dùng tool finding thay cho domain owner

Static analyzer không biết policy thuế, quyền hoặc contract ngoài. Xác nhận semantics với người sở hữu nghiệp vụ.

### Bẫy M — Không có baseline

Một lần scan mới có thể tạo hàng trăm finding. So sánh trend và phân biệt nợ cũ với regression mới.

### Bẫy N — Không kiểm tra false negative

Tool không báo lỗi không có nghĩa code không có smell. Feature Envy, Shotgun Surgery và ownership problems thường cần đọc context/history.

### Bẫy O — Không đo lại sau refactor

Nếu không so sánh test, churn, complexity hoặc defect sau sửa, nhóm không biết refactor đã giải quyết giả thuyết hay chỉ di chuyển code.

## 18. Bài tập đọc dashboard và chọn hotspot

Với mỗi tình huống, hãy nêu **(1) metric nào đáng chú ý, (2) bằng chứng còn thiếu, (3) giả thuyết smell, (4) test/inspection cần làm, (5) quyết định tiếp theo**.

### Tình huống A — Method complexity cao nhưng không churn

Một parser có Cognitive Complexity cao, nhưng ít thay đổi trong hai năm, có test branch tốt và không có incident.

**Gợi ý:** Đưa vào danh sách theo dõi. Xem parser có dễ hiểu và có contract ổn định không; chưa cần refactor chỉ vì vượt threshold.

### Tình huống B — Complexity vừa, churn và defect cao

Một hàm tính phí chỉ có 12 nhánh nhưng thường xuyên sửa, nhiều lỗi rounding và nhiều caller.

**Gợi ý:** Ưu tiên điều tra. Kiểm tra policy duplication, caller, test edge cases và lịch sử change request.

### Tình huống C — Duplication detector báo hai đoạn giống nhau

Một đoạn nằm ở Billing, đoạn khác ở Analytics; cùng công thức nhưng một bên dùng rounding half-up, một bên half-even.

**Gợi ý:** Không extract ngay. Hai semantics khác nhau; xác định owner và contract. Có thể chỉ chia sẻ primitive, giữ policy riêng.

### Tình huống D — Coverage 95% nhưng lỗi vẫn lọt

Branch quan trọng chưa có assertion về quyền truy cập; test chỉ kiểm tra response tồn tại.

**Gợi ý:** Coverage cao không bảo vệ behavior. Thêm contract/authorization tests và cân nhắc mutation test cho điều kiện quyền.

### Tình huống E — Shared package fan-in rất cao

Nhiều module import một package logging có API ổn định, không co-change và không có incident.

**Gợi ý:** Fan-in cao là bình thường với platform capability. Theo dõi compatibility, không chia package chỉ để giảm fan-in.

### Tình huống F — Hai module thường co-change

Billing và InvoicePresenter cùng sửa mỗi lần thay tax policy; presenter tự tính lại thuế.

**Gợi ý:** Nghi ngờ rule duplication/Shotgun Surgery. Kiểm tra snapshot và chuyển presenter sang đọc kết quả đã lưu nếu contract yêu cầu.

### Tình huống G — File lớn do generated code

Một file 4.000 dòng có LOC cao, không có churn nghiệp vụ và được sinh từ OpenAPI.

**Gợi ý:** Loại khỏi refactoring thủ công; kiểm tra generator/source schema và cấu hình analyzer.

### Tình huống H — Method nhỏ nhưng Feature Envy

Một method 15 dòng đọc 12 field của Subscription để quyết định quyền gia hạn.

**Gợi ý:** Độ dài thấp không loại trừ smell. Xem quyết định thuộc Subscription, domain policy hay application service; test invariant trước khi Move Method.

### Tình huống I — Profiler báo database chiếm 80% latency

Method điều phối có complexity cao nhưng CPU time thấp.

**Gợi ý:** Tối ưu query/index/round trip trước nếu mục tiêu là latency; refactor cấu trúc là mục tiêu riêng.

### Tình huống J — Mutation score thấp ở hotspot thanh toán

Nhiều mutation đổi điều kiện amount/authorization vẫn sống.

**Gợi ý:** Bổ sung tests cho biên amount, quyền và idempotency; kiểm tra mutation có tương đương hay không trước khi kết luận.

### Tình huống K — Churn cao do formatting

Một file xuất hiện trong nhiều commit nhưng nội dung chỉ đổi format/import ordering.

**Gợi ý:** Lọc noise hoặc phân loại commit. Không kết luận hotspot nghiệp vụ từ churn thô.

### Tình huống L — Complexity giảm nhưng class coupling tăng

Sau Extract Class, method cũ ngắn hơn nhưng hai class mới gọi lẫn nhau và có nhiều shared mutable state.

**Gợi ý:** Refactor chưa chắc cải thiện. Đánh giá cohesion, dependency direction và ownership; có thể cần thiết kế lại boundary.

## 19. Mẫu ghi nhận hotspot và quyết định refactor

~~~text
Hotspot:
- Module/file/function:
- Owner:
- Luồng nghiệp vụ:

Signals:
- Cyclomatic/Cognitive Complexity:
- LOC/dependencies:
- Duplication:
- Churn/co-change window:
- Fan-in/fan-out/cycles:
- Coverage/branch/mutation:
- Runtime/incident:

Context:
- Caller:
- Contract:
- Data/side effects:
- Known defects:

Hypothesis:
- Smell nghi vấn:
- Vì sao các signals liên quan:
- Điều gì có thể là false positive:

Validation:
- Source inspection:
- Tests:
- Domain owner:
- Production evidence:

Decision:
- Refactor / Fix bug / Monitor / Accept:
- Technique:
- Behavior cần giữ:
- Success criteria:

After:
- Metric trend:
- Test result:
- Defect/change coupling:
- Remaining risks:
~~~

Ghi **chưa có dữ liệu** khi chưa đo được. Không tự điền số ước lượng thành metric.

## 20. Quy trình áp dụng và checklist cuối bài

### Quy trình thực tế

1. **Xác định mục tiêu**: maintainability, reliability, performance hay security.
2. **Chọn nguồn dữ liệu** phù hợp: static analysis, Git, test, dependency graph hoặc runtime trace.
3. **Thiết lập baseline và scope**: loại generated/vendor noise, xác định thời gian đo và module owner.
4. **Tìm hotspot bằng nhiều tín hiệu**: complexity, churn, impact và defect.
5. **Đọc code và caller** để kiểm tra giả thuyết smell.
6. **Xác nhận semantics** với contract, test, production evidence và domain owner.
7. **Chọn refactoring nhỏ nhất** giải quyết nguyên nhân đã xác minh.
8. **Bảo vệ behavior** bằng characterization/contract/regression tests phù hợp.
9. **Đo lại sau sửa**: behavior, complexity, coupling, test quality và defect.
10. **Ghi quyết định**: refactor, bugfix, theo dõi hoặc chấp nhận rủi ro.

### Checklist

- [ ] Tôi biết mình đang tìm hotspot về maintainability, performance, reliability hay security chưa?
- [ ] Metric được lấy từ tool/config/version nào và trong khoảng thời gian nào?
- [ ] Có baseline và đã loại generated/vendor/formatting noise chưa?
- [ ] Tôi có kết hợp complexity với churn, impact và defect không?
- [ ] Finding có được xác minh bằng source và caller không?
- [ ] Duplication có cùng semantics, owner và lý do thay đổi không?
- [ ] Fan-in/fan-out/co-change có được diễn giải theo boundary thật không?
- [ ] Coverage có assertion hữu ích và branch quan trọng không?
- [ ] Mutation finding có phải mutant thực sự liên quan contract không?
- [ ] Runtime bottleneck đã được xác định bằng trace/profile thay vì phỏng đoán chưa?
- [ ] Có false positive/false negative nào cần ghi rõ không?
- [ ] Domain owner đã xác nhận behavior cần giữ hoặc thay đổi chưa?
- [ ] Refactoring được chọn có giải quyết nguyên nhân, không chỉ làm đẹp metric không?
- [ ] Test bảo vệ output, lỗi, side effect và compatibility chưa?
- [ ] Tiêu chí thành công có thể đo lại sau refactor không?
- [ ] Kết quả được ghi vào decision/review để nhóm học từ lần sau không?

**Điều cần nhớ:** Công cụ và chỉ số giúp tìm **nơi đáng điều tra**, không tự quyết định **nơi phải refactor**. Hãy quan sát **mức phụ thuộc, cohesion và điểm tập trung thay đổi** cùng với complexity, test evidence, runtime và defect để tìm hotspot; sau đó đọc source, caller, contract và xác nhận với owner. Threshold là guardrail theo baseline của dự án, không phải luật phổ quát. Refactor khi đã có giả thuyết và bằng chứng, bảo vệ behavior bằng test, rồi đo lại để xem rủi ro thực sự giảm hay chỉ chuyển sang nơi khác.
