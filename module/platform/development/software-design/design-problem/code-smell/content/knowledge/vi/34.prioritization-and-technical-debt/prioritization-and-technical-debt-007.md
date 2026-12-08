# Ghi nhận nợ kỹ thuật bằng bằng chứng và hệ quả cụ thể

**Nợ kỹ thuật** là chi phí hoặc rủi ro phát sinh trong tương lai do một lựa chọn kỹ thuật làm cho việc thay đổi, vận hành hoặc kiểm chứng hệ thống khó hơn. Một lựa chọn có thể được thực hiện có chủ đích để giao hàng sớm; cũng có thể là kết quả của thiếu hiểu biết, áp lực thời gian hoặc thiết kế đã không còn phù hợp. Dù nguồn gốc nào, muốn quyết định có nên xử lý hay không, nhóm cần mô tả được **bằng chứng hiện tại, hệ quả có thể xảy ra và chi phí của các lựa chọn**.

Một code smell như Long Method, Large Class, Duplicate Code, Feature Envy hay Shotgun Surgery là **tín hiệu để điều tra**, không tự động là một khoản nợ cần trả ngay. Một method dài nhưng ổn định, có test tốt và chỉ có một lý do thay đổi có thể chưa tạo rủi ro đáng kể. Ngược lại, một quy tắc thuế ngắn nhưng bị sao chép ở nhiều nơi và thường xuyên sai lệch có thể tạo nợ lớn.

Trong chương **Ưu tiên và nợ kỹ thuật** của học phần Code Smell, bài này hướng dẫn chuyển nhận xét chung như “code khó bảo trì” thành một ghi nhận có thể review: vị trí, quan sát, bằng chứng, kịch bản tác động, mức độ phơi nhiễm, chi phí xử lý, chủ sở hữu và điều kiện hoàn thành. Từ đó, nhóm có thể chọn refactoring phù hợp, lập thứ tự ưu tiên và quyết định có chủ đích khi cần hoãn.

Sau bài học, bạn có thể:

- Phân biệt code smell, technical debt, bug và một trade-off được chấp nhận.
- Viết debt record dựa trên quan sát có thể kiểm tra, không chỉ dựa vào cảm giác.
- Mô tả tác động bằng một kịch bản thay đổi, vận hành hoặc kiểm thử cụ thể.
- Dùng lịch sử sửa đổi, test, dependency graph, metrics và incident data làm bằng chứng.
- Ước lượng chi phí trả nợ và “lãi” phải trả khi tiếp tục giữ thiết kế hiện tại.
- Ưu tiên nợ theo rủi ro, tần suất thay đổi, mức ảnh hưởng, độ tin cậy của bằng chứng và effort.
- Chọn cách xử lý: refactor, thêm test/guardrail, thay thế, chấp nhận có thời hạn hoặc bỏ khoản nợ đã hết liên quan.

## 1. Phân biệt code smell, nợ kỹ thuật và bug

Ba khái niệm có liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Code smell** | Dấu hiệu trong cấu trúc mã cho thấy có thể có vấn đề về cohesion, coupling hoặc khả năng thay đổi | Một method chứa validation, tính giá, render hóa đơn và gửi email |
| **Technical debt** | Chi phí/rủi ro tương lai do một quyết định hoặc trạng thái kỹ thuật làm giảm khả năng thay đổi/vận hành | Ba module sao chép công thức thuế; mỗi lần đổi luật phải sửa và kiểm tra cả ba |
| **Bug** | Hành vi thực tế không đáp ứng yêu cầu hoặc hợp đồng đã xác định | Công thức thuế làm tròn sai so với quy định đã được phê duyệt |

Một smell có thể tạo ra debt, nhưng chỉ khi có **hệ quả đủ cụ thể**. Một debt có thể tồn tại mà không có smell rõ ràng trong một đoạn code: ví dụ dependency của thư viện đã hết hỗ trợ, môi trường build không tái lập được, hoặc thiếu observability ở luồng thanh toán.

Một bug có thể là biểu hiện của debt, nhưng không phải bug nào cũng do cấu trúc xấu. Một lỗi do nhập sai cấu hình có thể được sửa trực tiếp mà không cần mở một khoản nợ kiến trúc.

### 1.1. Nhìn từ hệ quả thay vì nhãn

**Ghi nhận yếu**

“OrderService là Large Class. Cần refactor cho sạch.”

Không có bằng chứng về phần nào không cohesive, ai bị ảnh hưởng hoặc thay đổi nào đang tốn kém.

**Ghi nhận có thể hành động**

“Trong 5 PR thay đổi thuế gần nhất, nhóm phải sửa hàm tính tổng đơn và hai helper ở báo cáo vì cùng một quy tắc làm tròn được triển khai riêng. Hai lần review phát hiện kết quả khác nhau ở boundary amount. Đề xuất gom quy tắc vào một TaxPolicy, thêm characterization tests cho các mức biên và giữ các consumer gọi qua một contract.”

Ghi nhận thứ hai nêu **quan sát, hệ quả và hướng xử lý**. Nó vẫn cần kiểm tra bằng chứng và estimate, nhưng nhóm có thể thảo luận được.

### 1.2. Trade-off không nhất thiết là debt xấu

Đôi khi nhóm chọn giải pháp đơn giản để kiểm chứng giả thuyết thị trường hoặc giao một tính năng có thời hạn. Nếu lựa chọn được hiểu rõ, giới hạn được phạm vi và có kế hoạch xem xét lại, đó có thể là trade-off hợp lý.

Ví dụ: dùng một adapter tạm thời cho nhà cung cấp thanh toán trong một đợt thử nghiệm. Điều này trở thành debt đáng ghi nhận nếu adapter bị dùng ngoài phạm vi dự kiến, không có test contract, hoặc chi phí đổi provider tăng lên trước khi kế hoạch thay thế được thực hiện.

**Không gọi mọi code chưa hoàn hảo là debt.** Cần chỉ ra quyết định, chi phí tương lai và lý do khoản đó đáng được theo dõi.

## 2. Một debt record tốt trả lời những câu hỏi nào?

Một ghi nhận hữu ích cần trả lời sáu câu hỏi:

1. **Ở đâu?** Module, file, method, dependency hoặc quy trình vận hành nào liên quan?
2. **Đã quan sát gì?** Điều gì có thể kiểm tra lại bằng code, test, lịch sử thay đổi hoặc dữ liệu vận hành?
3. **Vì sao có thể là vấn đề?** Giả thuyết về coupling, thiếu cohesion, duplicated policy hoặc thiếu kiểm soát là gì?
4. **Khi nào nó gây đau?** Một thay đổi, incident hoặc thao tác cụ thể nào sẽ bị chậm, dễ sai hoặc khó phục hồi?
5. **Chi phí hai phía là bao nhiêu?** Tiếp tục giữ thì tốn gì; xử lý thì cần effort và có rủi ro gì?
6. **Làm sao biết đã xử lý đủ?** Tiêu chí kiểm chứng nào phải đạt?

### 2.1. Các trường nên có

| Trường | Nội dung nên ghi |
| --- | --- |
| ID và tiêu đề | Tên ngắn, mô tả hệ quả; ví dụ “Công thức thuế bị sao chép giữa checkout và báo cáo” |
| Phạm vi | Module/file/API/luồng bị ảnh hưởng |
| Smell hoặc loại debt | Duplicate Code, Shotgun Surgery, dependency risk, test gap... |
| Bối cảnh | Vì sao thiết kế hiện tại xuất hiện; constraint nào đã dẫn đến quyết định |
| Bằng chứng | PR, test, metrics, trace, incident hoặc bước tái hiện |
| Hệ quả | Thay đổi nào tốn thêm công, dễ lỗi hoặc có nguy cơ vận hành |
| Exposure | Tần suất thay đổi, số consumer, tầm quan trọng luồng |
| Confidence | Mức chắc chắn của bằng chứng và phần nào còn là giả thuyết |
| Phương án | Refactor, guardrail, thay thế, hoãn hoặc chấp nhận |
| Effort và rủi ro | Ước lượng khoảng, dependency, rollout/migration |
| Owner | Người/nhóm chịu trách nhiệm xác minh và quyết định |
| Điều kiện hoàn thành | Test, metric hoặc hành vi cần đạt sau xử lý |
| Review trigger | Ngày xem lại hoặc sự kiện khiến phải đánh giá sớm |

Không phải dự án nào cũng cần một hệ thống quản lý debt phức tạp. Một issue tracker có các trường đủ rõ thường tốt hơn một spreadsheet lớn nhưng không ai cập nhật.

### 2.2. Tách sự thật khỏi giả thuyết

Một debt record có thể chứa:

- **Fact:** hàm tính thuế được gọi từ checkout và report; hai file có công thức riêng.
- **Observation:** trong ba PR gần đây, cả hai file cùng bị sửa khi thay đổi rounding.
- **Hypothesis:** duplication có thể khiến một consumer bị bỏ sót trong lần thay đổi sau.
- **Impact scenario:** thay đổi thuế suất cần sửa hai nơi và có nguy cơ hai báo cáo hiển thị tổng khác nhau.
- **Unknown:** chưa có dữ liệu về incident thực tế hoặc số giờ phát sinh.

Viết rõ các phần này giúp người review không nhầm giả thuyết thành sự cố đã xảy ra.

## 3. Thu thập bằng chứng từ code smell và ngữ cảnh

Không chẩn đoán chỉ bằng tên smell hoặc số dòng. Bằng chứng cần gắn với **hành vi, lịch sử thay đổi và cách hệ thống được dùng**.

### 3.1. Bằng chứng trong mã nguồn

Có thể ghi:

- Một method làm nhiều nhóm việc có lý do thay đổi khác nhau.
- Một quy tắc nghiệp vụ được triển khai ở nhiều vị trí.
- Một module truy cập trực tiếp field/repository nội bộ của module khác.
- Một class phụ thuộc nhiều collaborator không cùng phục vụ một trách nhiệm.
- Một thay đổi ở policy phải cập nhật nhiều file không liên quan.
- Một phần code không thể thay đổi độc lập vì phụ thuộc vòng hoặc mutable state chia sẻ.

Khi ghi vị trí, hãy trỏ đến method/contract cụ thể và mô tả logic đang bị ảnh hưởng. “File này quá lớn” là tín hiệu sơ bộ; “method A tính phí, ghi DB và gửi event; ba phần thay đổi theo ba nhóm yêu cầu” là bằng chứng có thể kiểm tra.

### 3.2. Bằng chứng từ Git và lịch sử công việc

Lịch sử commit/PR có thể cho biết:

- File hoặc method nào thường bị sửa cùng nhau.
- Nhóm thay đổi nào làm một module phải mở ra.
- PR có thường xuyên chạm nhiều module vì một quy tắc lặp không.
- Thời gian review hoặc số vòng sửa tăng ở vùng code cụ thể không.
- Bug fix có lặp lại quanh cùng một policy hoặc boundary không.

Đọc nội dung issue/PR thay vì chỉ đếm commit. Một file có 30 commit có thể thuộc một trách nhiệm duy nhất và thay đổi thường xuyên vì sản phẩm phát triển nhanh. Một file có ít commit nhưng chứa logic bảo mật quan trọng có thể vẫn mang rủi ro lớn.

### 3.3. Bằng chứng từ test

Các tín hiệu hữu ích:

- Thay đổi nhỏ cần sửa nhiều test không liên quan.
- Test cho một policy phải khởi tạo toàn bộ ứng dụng hoặc nhiều adapter.
- Không có test cho boundary case đã từng gây lỗi.
- Test flaky khiến nhóm phải rerun hoặc bỏ qua.
- Một refactor không thể hoàn tất vì không có cách quan sát behavior cũ.
- Integration test không phát hiện một module đang truy cập dữ liệu nội bộ của module khác.

Coverage percentage không đủ để kết luận test suite tốt. Hãy hỏi test đang bảo vệ **quy tắc nào, boundary nào và failure mode nào**.

### 3.4. Bằng chứng từ metrics và vận hành

Metrics có thể giúp định vị:

| Nguồn | Tín hiệu có thể xem | Câu hỏi cần trả lời |
| --- | --- | --- |
| Static analysis | Cyclomatic complexity, coupling, duplication, dependency cycles | Có vùng nào khó thay đổi hoặc phụ thuộc quá rộng? |
| Git analytics | Churn, co-change, số file trong PR | Một thay đổi nghiệp vụ lan tới đâu? |
| CI | Thời gian build/test, flaky rate, rerun count | Thiết kế/test đang làm phản hồi chậm ở đâu? |
| Incident tracker | Tần suất lỗi, severity, repeated failure mode | Rủi ro có từng xảy ra không? |
| Observability | Latency, error rate, retry, timeout | Có hệ quả vận hành đo được không? |
| Delivery data | Lead time, review delay, rollback | Vùng code này có làm thay đổi khó giao hơn không? |

Metric chỉ là tín hiệu. Ví dụ complexity cao không tự chứng minh method cần tách; cần đọc các nhánh, invariant, test và lý do thay đổi.

## 4. Ghi nhận smell bằng một kịch bản cụ thể

Mỗi smell có cách biểu hiện khác nhau. Debt record nên giải thích **đường đi từ cấu trúc đến hệ quả**.

| Smell | Quan sát có thể ghi | Hệ quả cần xác minh |
| --- | --- | --- |
| Long Method | Một method vừa kiểm tra input, tính giá, render output và gửi notification | Thay đổi một policy có thể làm regression ở phần khác; khó test độc lập |
| Large Class | Nhiều nhóm method/field có owner và nhịp thay đổi khác nhau | Nhiều nhóm phải review cùng một class; thay đổi không liên quan dễ conflict |
| Duplicate Code | Cùng một business rule xuất hiện ở nhiều nơi | Các bản sao có thể lệch nhau; mỗi thay đổi cần tìm và sửa nhiều vị trí |
| Feature Envy | Method đọc nhiều dữ liệu của object khác và tự quyết định thay object đó | Quy tắc nằm sai nơi; thay đổi data model kéo theo nhiều caller |
| Shotgun Surgery | Một thay đổi nhỏ buộc sửa nhiều file/module | Tăng effort, khả năng bỏ sót và chi phí review/test |
| Data Clumps | Một nhóm field luôn đi cùng nhau qua nhiều method | Validation và semantics có thể bị lặp hoặc không nhất quán |
| Message Chains | Caller đi sâu qua nhiều object để lấy dữ liệu nội bộ | Consumer phụ thuộc cấu trúc object; thay đổi nội bộ lan ra |
| Dead Code | Nhánh hoặc method không còn được gọi theo bằng chứng hiện có | Tăng bề mặt cần hiểu/test, nhưng xóa nhầm có thể phá reflection/plugin |

Đừng ghi “smell = debt” như một kết luận tự động. Một smell có thể chỉ là tín hiệu để khảo sát; record cần nêu hệ quả và mức độ phơi nhiễm.

## 5. Ví dụ xuyên suốt: công thức thuế bị sao chép

Giả sử hệ thống bán hàng có CheckoutPricingService và RevenueReportBuilder. Cả hai đều tự tính thuế 8% và làm tròn half-up. Một yêu cầu thay đổi quy tắc làm tròn phải sửa cả hai.

### 5.1. Code minh họa trước khi xử lý

```ts
function checkoutTaxMinor(taxableMinor: number): number {
  return Math.floor((taxableMinor * 8 + 50) / 100);
}

function reportTaxMinor(taxableMinor: number): number {
  return Math.floor((taxableMinor * 8 + 50) / 100);
}
```

Hai hàm hiện giống nhau, nhưng chưa đủ để kết luận chắc chắn đây là duplicate policy. Cần xác minh:

- Cả hai có cùng ý nghĩa về taxable base không?
- Có cùng currency/minor unit và rounding rule không?
- Report có phải tái hiện số tiền đã chốt trong order hay tính lại theo policy hiện tại?
- Hai nơi có cùng version và cùng thời điểm hiệu lực của quy tắc không?

Nếu report phải hiển thị **số thuế đã ghi nhận tại thời điểm giao dịch**, việc gọi policy hiện tại để tính lại có thể sai nghiệp vụ. Khi đó giải pháp có thể là lưu snapshot của tax breakdown, không đơn giản là gom hai hàm.

### 5.2. Debt record mẫu

```yaml
id: DEBT-042
title: Công thức thuế được triển khai riêng ở checkout và báo cáo
category:
  - Duplicate Code
  - Change Propagation Risk
scope:
  - CheckoutPricingService
  - RevenueReportBuilder
context: >
  Hai luồng được xây dựng ở hai thời điểm khác nhau. Cả hai hiện có
  công thức thuế 8% và rounding half-up, nhưng chưa có một contract
  được công bố để xác nhận chúng phải dùng cùng policy theo thời gian.
evidence:
  facts:
    - Hai hàm hiện có cùng biểu thức tính thuế.
    - Thay đổi rounding ở lần gần nhất phải sửa cả hai file.
  observations:
    - PR thay đổi rounding đã chạm checkout và report.
  hypotheses:
    - Lần thay đổi sau có thể cập nhật thiếu một consumer.
  unknowns:
    - Report cần tính lại theo policy hiện tại hay dùng tax snapshot đã chốt?
impact:
  scenario: >
    Khi quy tắc thuế hoặc rounding thay đổi, hai luồng có thể cho
    kết quả khác nhau nếu một nơi được cập nhật và nơi còn lại bị bỏ sót.
  consequence:
    - Báo cáo và checkout có thể không đối chiếu được.
    - Reviewer phải kiểm tra cùng một policy ở nhiều nơi.
confidence: medium
priority: needs-triage
owner: team-commerce
options:
  - Xác minh semantics của report và transaction snapshot.
  - Nếu cùng policy: công bố TaxPolicy dùng chung và thêm contract tests.
  - Nếu semantics khác: đặt tên và test riêng cho hai quy tắc.
acceptance_criteria:
  - Semantics của checkout và report được xác nhận bởi owner nghiệp vụ.
  - Test boundary rounding bảo vệ từng contract.
  - Thay đổi policy có một điểm owner rõ ràng.
review_trigger:
  - Trước đợt thay đổi thuế tiếp theo.
```

Đây là record minh họa. Confidence medium và needs-triage thể hiện chưa đủ dữ liệu để quyết định refactor ngay. Một debt record tốt có thể kết thúc bằng **một câu hỏi cần xác minh**, không nhất thiết bắt đầu bằng một task code.

## 6. Mô tả hệ quả bằng tác động có thể kiểm tra

“Code khó bảo trì” không cho biết mức độ ảnh hưởng. Hãy viết một kịch bản theo cấu trúc:

**Khi [một thay đổi hoặc điều kiện xảy ra], [ai/luồng nào] phải [làm thêm việc gì], dẫn tới [chi phí/rủi ro có thể quan sát].**

Ví dụ:

- Khi Finance đổi cách làm tròn, developer phải tìm công thức trong checkout, export và report; nếu bỏ sót một nơi, các tổng số không khớp.
- Khi thêm một trạng thái đơn, controller, email handler và report cùng kiểm tra enum riêng; một consumer có thể không xử lý trạng thái mới.
- Khi thay schema của Inventory, Checkout đang import repository nội bộ nên phải sửa theo dù public API không đổi.
- Khi một method dài không có characterization tests, nhóm không thể phân biệt behavior cũ với regression sau khi tách policy.

### 6.1. Phân loại hệ quả

| Nhóm tác động | Ví dụ | Bằng chứng phù hợp |
| --- | --- | --- |
| Chi phí thay đổi | Nhiều file phải sửa, review lâu | PR history, time tracking |
| Rủi ro correctness | Hai bản sao policy lệch nhau | Differential tests, incident, reconciliation |
| Rủi ro vận hành | Retry/rollback khó, thiếu idempotency | Trace, logs, incident report |
| Rủi ro delivery | Build/test chậm, flaky | CI metrics |
| Rủi ro bảo mật/dữ liệu | Quyền truy cập hoặc validation bị phân tán | Security review, audit, test |
| Rủi ro onboarding | Khó xác định owner và luồng xử lý | Onboarding observations, support questions |

### 6.2. Nêu tác động thực tế và tác động tiềm ẩn riêng

Ví dụ:

- **Đã xảy ra:** PR-123 phải sửa hai file và thêm một vòng review để đối chiếu kết quả.
- **Có thể xảy ra:** lần đổi policy tới có thể bỏ sót report.

Không viết “đã gây sai lệch báo cáo” nếu chưa có incident hoặc test chứng minh. Độ chính xác của ngôn ngữ làm record đáng tin hơn.

## 7. Ước lượng principal và interest của nợ kỹ thuật

Ẩn dụ debt có hai phần:

- **Principal (chi phí trả nợ):** effort cần thiết để xử lý nguyên nhân và kiểm chứng giải pháp.
- **Interest (chi phí lãi):** effort hoặc rủi ro lặp lại khi tiếp tục làm việc trên thiết kế hiện tại.

Không có một công thức phổ quát cho mọi debt. Hãy chọn cách ước lượng phù hợp với dữ liệu nhóm có và ghi rõ giả định.

### 7.1. Ước lượng lãi bằng effort lặp lại

Ví dụ giả định:

- Trong quý vừa rồi có 6 thay đổi liên quan tới tax policy.
- Mỗi lần nhóm mất thêm khoảng 45 phút để tìm và đối chiếu hai implementation.
- Chi phí trực tiếp quan sát được là \(6 \times 45 = 270\) phút, tức 4,5 giờ trong quý.
- Một lần hợp nhất policy và viết test được ước lượng 6 giờ.

Nếu tần suất tương tự tiếp tục, phần effort tìm kiếm/đối chiếu tiết kiệm được sẽ bù 6 giờ sau khoảng \(6 / 0,75 = 8\) lần thay đổi. Đây chỉ là **break-even đơn giản**: chưa tính rủi ro bug, rollout, review, maintenance của abstraction mới và khả năng tần suất thay đổi giảm.

### 7.2. Ước lượng lãi bằng rủi ro

Khi có dữ liệu sự cố, có thể xem:

\[
\text{Expected loss} \approx
\text{Probability of event} \times
\text{Impact if it occurs}
\]

Ví dụ, nếu lịch sử cho thấy một loại mismatch xảy ra khoảng 1 lần trong 20 lần thay đổi và mỗi lần tốn 4 giờ để điều tra/sửa, expected effort theo mô hình đơn giản là 0,2 giờ cho mỗi lần thay đổi. Đây không phải dự báo chắc chắn; mẫu nhỏ, mức độ ảnh hưởng và điều kiện vận hành có thể thay đổi.

Với rủi ro nghiêm trọng như mất dữ liệu, security exposure hoặc vi phạm nghĩa vụ, không nên chỉ quy đổi thành giờ rồi so sánh như một khoản chi phí thông thường. Có thể cần xử lý theo policy/risk tolerance bắt buộc.

### 7.3. Ghi estimate dưới dạng khoảng và giả định

| Estimate | Ví dụ |
| --- | --- |
| Effort xử lý | 1–2 ngày developer, chưa gồm migration |
| Tần suất | Khoảng 1–3 PR liên quan mỗi tháng theo 3 tháng gần nhất |
| Extra effort | 30–60 phút đối chiếu cho mỗi PR |
| Confidence | Thấp vì dữ liệu time tracking không đầy đủ |
| Rủi ro | Có thể bỏ sót một consumer; chưa có incident xác nhận |

Ước lượng theo khoảng trung thực hơn con số chính xác giả tạo. Nếu chưa có dữ liệu, ghi unknown và đề xuất một cách đo nhỏ.

## 8. Ưu tiên debt: tác động, exposure, confidence và effort

Không nên sắp xếp debt chỉ theo số dòng, complexity hoặc số smell. Một đoạn code ít được thay đổi có thể để yên; một đoạn ngắn ở luồng thanh toán hoặc xác thực có thể cần ưu tiên cao vì hậu quả nghiêm trọng.

### 8.1. Bốn yếu tố cơ bản

1. **Impact:** nếu vấn đề xảy ra, ảnh hưởng đến khách hàng, dữ liệu, doanh thu, vận hành hoặc delivery ở mức nào?
2. **Exposure:** luồng đó được dùng/thay đổi thường xuyên đến đâu; bao nhiêu consumer phụ thuộc?
3. **Confidence:** bằng chứng mạnh tới đâu; đây là incident/đo đạc hay mới là giả thuyết?
4. **Effort and risk:** chi phí xử lý, migration, regression risk và chi phí tạo abstraction mới là bao nhiêu?

Có thể bổ sung urgency: deadline, audit, security requirement, release hoặc thay đổi sản phẩm sắp tới.

### 8.2. Ma trận triage định tính

| Impact | Exposure | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Cao | Cao | Ưu tiên xử lý; xác định guardrail tạm thời nếu chưa thể refactor ngay |
| Cao | Thấp | Đánh giá mức nghiêm trọng và khả năng kích hoạt; có thể cần xử lý theo risk policy |
| Thấp | Cao | Tìm quick win hoặc cải thiện dần nếu lãi tích lũy đáng kể |
| Thấp | Thấp | Theo dõi, chấp nhận hoặc bỏ khỏi backlog nếu không còn liên quan |

Confidence thấp không có nghĩa impact thấp. Nó có nghĩa cần thêm dữ liệu trước khi cam kết một refactor lớn, trừ trường hợp rủi ro nghiêm trọng đòi hành động phòng ngừa.

### 8.3. Scoring chỉ là công cụ thảo luận

Một nhóm có thể dùng thang điểm nhỏ, chẳng hạn:

- Impact: 1–5.
- Exposure: 1–5.
- Confidence: 1–3.
- Effort: 1–5.

Một heuristic minh họa:

\[
\text{Triage score} =
\frac{\text{Impact} \times \text{Exposure} \times \text{Confidence}}
{\text{Effort}}
\]

Điểm số không phải xác suất hay KPI chất lượng. Nếu impact là mất dữ liệu, một điểm trung bình không được phép làm nó biến mất sau một khoản effort lớn. Dùng score để so sánh các debt tương tự; giữ quyền override cho security, compliance, reliability và deadline thực.

### 8.4. WSJF và cost of delay

Trong môi trường dùng Weighted Shortest Job First (WSJF), nhóm có thể xem:

\[
\text{WSJF} =
\frac{\text{Cost of Delay}}{\text{Job Size}}
\]

Với debt, cost of delay có thể gồm:

- Chi phí rủi ro nếu trì hoãn.
- Effort lặp lại do cấu trúc hiện tại.
- Cơ hội sản phẩm bị chậm vì khó thay đổi.
- Mức khẩn cấp của deadline hoặc policy.

Không cần áp dụng WSJF nếu dữ liệu quá yếu hoặc công việc không thể so sánh cùng thang. Đừng biến ước lượng chủ quan thành thứ tự máy móc.

## 9. Ví dụ xếp ưu tiên các khoản nợ

Giả sử nhóm có bốn debt record:

| Debt | Impact | Exposure | Confidence | Effort | Đề xuất triage |
| --- | --- | --- | --- | --- | --- |
| Công thức thuế bị sao chép giữa checkout và report | Cao | Cao | Cao | Trung bình | Ưu tiên xác minh semantics và hợp nhất nếu cùng policy |
| Admin report có một Long Method, hiếm thay đổi | Thấp | Thấp | Trung bình | Trung bình | Theo dõi; chỉ tách khi có yêu cầu report mới |
| Payment retry không có idempotency rõ | Rất cao | Trung bình | Cao | Cao | Xử lý rủi ro trước; thêm guardrail và thiết kế recovery |
| Một helper format tên bị lặp ở hai màn hình nội bộ | Thấp | Cao | Thấp | Thấp | Có thể xử lý khi chạm tới vùng code; chưa cần task riêng |

Thứ tự trên là minh họa, không phải bảng điểm chuẩn. Payment retry có thể cần ưu tiên hơn dù effort lớn vì hậu quả của duplicate charge hoặc trạng thái không nhất quán nghiêm trọng. Helper format có thể là quick win nhưng không nên chiếm chỗ của rủi ro cao hơn chỉ vì dễ làm.

### 9.1. Ưu tiên theo thời điểm thay đổi

Một debt có thể không đáng xử lý ngay hôm nay nhưng trở nên ưu tiên khi:

- Sắp có feature thay đổi đúng vùng code đó.
- Một API consumer mới được thêm.
- Một thư viện hoặc runtime sắp hết hỗ trợ.
- Sắp diễn ra migration dữ liệu.
- Có incident lặp lại hoặc audit phát hiện.

Khi team chuẩn bị làm feature trong một vùng code có debt, hãy cân nhắc **pay as you touch**: xử lý phần debt trực tiếp cản trở feature nếu phạm vi và rủi ro kiểm soát được. Không nhân tiện mở rộng refactor sang toàn hệ thống.

## 10. Chọn cách xử lý phù hợp, không mặc định refactor lớn

Một debt record có thể dẫn đến nhiều cách xử lý. Hãy chọn giải pháp loại bỏ nguyên nhân hoặc giảm exposure với chi phí hợp lý.

| Cách xử lý | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Refactor | Có cấu trúc gây chi phí lặp lại, behavior cần giữ và boundary đủ rõ | Extract TaxPolicy, Move Method |
| Thêm test/characterization | Rủi ro chính là thiếu hiểu biết hoặc không thể kiểm chứng behavior | Ghi nhận rounding và error contract trước khi tách |
| Guardrail | Chưa thể refactor nhưng có thể ngăn debt tăng | Architecture test cấm import internal |
| Encapsulate | Consumer phụ thuộc chi tiết có thể thay đổi | Thay truy cập repository bằng public API |
| Replace/upgrade | Debt đến từ dependency hoặc nền tảng lỗi thời | Nâng thư viện đã hết hỗ trợ theo migration plan |
| Simplify/remove | Code hoặc abstraction không còn được dùng | Xóa dead path sau khi xác minh entrypoints |
| Accept/defer | Interest thấp, exposure thấp hoặc chi phí xử lý chưa hợp lý | Ghi owner và review trigger |

### 10.1. Khi nào Extract Class có giá trị?

Nếu một class chứa nhiều nhóm method có lý do thay đổi độc lập, có test và boundary rõ, Extract Class có thể giảm change coupling. Nhưng nếu các method cùng bảo vệ một invariant, tách có thể tạo thêm coordination và truyền state.

Debt record nên mô tả **nhóm trách nhiệm và lần thay đổi gây đau**, không chỉ ghi “class có 40 method”.

### 10.2. Khi nào hợp nhất Duplicate Code?

Chỉ hợp nhất khi các đoạn code biểu diễn cùng một policy/meaning và cần tiến hóa cùng nhau. Hai đoạn trông giống nhau nhưng thuộc hai bounded context hoặc semantics khác nhau có thể cần tách riêng.

Nếu chỉ hợp nhất vì cú pháp giống, một abstraction dùng chung có thể tạo coupling mới. Ghi rõ bằng chứng cho thấy chúng cùng owner và cùng thay đổi.

### 10.3. Khi nào thêm test là bước trả nợ đầu tiên?

Nếu nhóm chưa biết hành vi của code cũ, Extract Method hoặc Move Method ngay có thể làm tăng rủi ro. Characterization tests giúp giảm uncertainty. Trong trường hợp này, **đầu tư vào khả năng kiểm chứng** có thể là bước xử lý debt trước khi thay đổi cấu trúc.

### 10.4. Khi nào chỉ cần guardrail?

Nếu module đã có public API nhưng developer thỉnh thoảng import internal path, một architecture test có thể ngăn debt mới. Guardrail không sửa mọi consumer hiện tại; cần record riêng cho migration các vi phạm đang tồn tại nếu chúng gây impact.

## 11. Chia nhỏ việc trả nợ thành các bước kiểm chứng được

Một task “refactor toàn bộ OrderService” thường quá lớn để estimate và review. Chia theo hành vi hoặc boundary:

1. Thêm characterization tests cho quote, validation và side effects.
2. Xác minh report dùng tax snapshot hay policy hiện tại.
3. Công bố một TaxPolicy nếu semantics thật sự chung.
4. Chuyển một consumer sang policy mới.
5. Chuyển consumer còn lại và xóa implementation trùng.
6. Thêm architecture/contract tests để ngăn duplication quay lại.
7. Đo lại effort và phạm vi thay đổi trong các PR tiếp theo.

Mỗi bước nên có thể review và rollback độc lập ở mức phù hợp. Nếu migration có dữ liệu hoặc API compatibility, cần plan riêng cho backfill, dual-read/write, versioning hoặc rollback.

### 11.1. Definition of Done cho debt item

Không chỉ ghi “code đã refactor”. Tiêu chí hoàn thành có thể gồm:

- Business owner xác nhận semantics.
- Có test cho boundary và failure cases.
- Consumer chỉ phụ thuộc public contract.
- Không còn bản sao của policy đã được xác nhận là một.
- CI có guardrail ngăn import/duplicate pattern cụ thể nếu phù hợp.
- Observed change impact hoặc effort được đo lại.
- Tài liệu/record được cập nhật và owner biết trạng thái mới.

## 12. Quản lý debt register mà không tạo thêm bureaucracy

Debt register là danh sách các khoản nợ đã được mô tả đủ để nhóm ra quyết định. Nó không nên trở thành kho chứa mọi TODO.

### 12.1. Owner và review trigger

Mỗi khoản nên có:

- Một owner chịu trách nhiệm giữ record chính xác, không nhất thiết tự viết toàn bộ code.
- Một lần review lại hoặc trigger rõ ràng.
- Liên kết tới PR/incident/test/metric tạo bằng chứng.
- Trạng thái: mới phát hiện, cần xác minh, đã ưu tiên, đang xử lý, chấp nhận tạm thời, hoàn tất hoặc không còn liên quan.

Nếu khoản debt được chấp nhận tạm thời, hãy ghi **điều kiện khiến quyết định đó hết hiệu lực**. Ví dụ: “review trước khi thêm consumer thứ ba” hoặc “xem lại khi bắt đầu thay đổi tax policy”. Ngày review giúp tránh record tồn tại vô hạn mà không ai nhớ lý do.

### 12.2. Trạng thái không thay thế bằng chứng

Một ticket mang nhãn P1 nhưng không có scenario hoặc evidence vẫn khó review. Ngược lại, một record có bằng chứng tốt nhưng trạng thái needs-triage có thể là ghi nhận rất hữu ích.

### 12.3. Dọn debt register định kỳ

Mỗi lần review:

- Gộp các record trùng nguyên nhân nhưng giữ các impact scenario khác nhau.
- Tách record quá rộng thành các debt có owner/acceptance criteria độc lập.
- Đóng khoản đã xử lý và ghi evidence xác nhận.
- Bỏ khoản không còn liên quan sau khi kiểm tra caller và runtime path.
- Cập nhật exposure khi sản phẩm hoặc tần suất thay đổi đã khác.
- Không giữ task “refactor cho sạch” chỉ vì đã tồn tại lâu.

## 13. Khi nào nên chấp nhận hoặc hoãn debt?

Không phải khoản nợ nào cũng phải trả ngay. Có thể chấp nhận khi:

- Exposure thấp và không có thay đổi dự kiến trong vùng đó.
- Cost of remediation lớn hơn interest hợp lý trong vòng đời còn lại.
- Một giải pháp mới sắp thay thế module cũ.
- Chưa đủ evidence để chọn abstraction đúng.
- Có deadline quan trọng và guardrail tạm thời kiểm soát được rủi ro.

Nhưng quyết định hoãn cần nêu:

1. **Lý do hoãn:** ví dụ chỉ có một consumer, không có incident và vùng code ổn định.
2. **Rủi ro còn lại:** điều gì vẫn có thể xảy ra?
3. **Biện pháp kiểm soát:** test, monitoring, code owner hoặc hạn chế thay đổi.
4. **Trigger xem lại:** thay đổi nào, incident nào hoặc ngày nào khiến phải đánh giá lại?
5. **Người chấp nhận:** ai có quyền quyết định trong phạm vi sản phẩm/kỹ thuật?

### 13.1. Không dùng “chấp nhận” để né rủi ro bắt buộc

Security vulnerability, nguy cơ mất dữ liệu, vi phạm compliance hoặc lỗi gây ảnh hưởng nghiêm trọng có thể cần xử lý theo chính sách tổ chức. Không thể xếp chúng xuống chỉ vì điểm effort/impact trong một heuristic thấp. Khi cần, escalate theo quy trình risk owner.

## 14. Các lỗi thường gặp khi ghi nhận và ưu tiên debt

### 14.1. Chỉ ghi tên smell

“Long Method ở OrderService” không nêu hậu quả. Ghi method, nhóm trách nhiệm, thay đổi bị ảnh hưởng và bằng chứng.

### 14.2. Dùng metrics làm kết luận tự động

Complexity, LOC, churn hoặc duplication percentage chỉ là tín hiệu. Cần xem context, test, owner và semantics.

### 14.3. Đếm số dòng để ưu tiên

Một class 1.000 dòng ít thay đổi có thể ít rủi ro hơn một hàm 15 dòng xử lý quyền thanh toán. Ưu tiên theo consequence và exposure.

### 14.4. Ước lượng lãi bằng số giờ không có nguồn

Nếu không có time tracking, đừng khẳng định “mỗi PR mất 3 giờ”. Ghi estimate dạng khoảng, hỏi người thực hiện và tăng confidence bằng cách quan sát thêm.

### 14.5. Gộp nhiều smell vào một ticket quá rộng

“Refactor toàn bộ commerce” không có owner hay acceptance criteria rõ. Tách theo nguyên nhân và boundary có thể kiểm chứng.

### 14.6. Chỉ ghi principal, bỏ interest

Estimate 3 ngày refactor chưa nói vì sao làm. Cần ghi chi phí/rủi ro lặp lại nếu giữ nguyên và thời điểm khoản nợ có thể đáng trả.

### 14.7. Chỉ ghi interest, không tính cost of change

Một vấn đề lặp lại có thể đáng xử lý, nhưng nếu giải pháp đòi migration lớn và tạo coupling mới, phải ghi cả cost và rollout risk.

### 14.8. Coi mọi duplication là cùng một policy

Hai đoạn giống cú pháp có thể thuộc hai domain khác nhau. Xác minh meaning, owner, timing và invariant trước khi hợp nhất.

### 14.9. Refactor trước khi hiểu behavior

Không có characterization tests hoặc contract evidence có thể khiến refactor vô tình đổi behavior. Giảm uncertainty trước nếu behavior quan trọng.

### 14.10. Không có acceptance criteria

Task có thể đóng vì code đã đổi dù duplicate policy vẫn còn hoặc test không bảo vệ boundary. Viết điều kiện hoàn thành đo được.

### 14.11. Không có owner/review date

Debt register nhanh chóng trở thành nghĩa trang ticket. Mỗi record cần người giữ thông tin và trigger xem lại.

### 14.12. Tạo abstraction để “trả nợ” nhưng sinh nợ mới

Một CommonManager hoặc interface forwarding có thể tăng coupling. Đánh giá chi phí tổng thể sau thay đổi, không chỉ số dòng giảm.

### 14.13. Không đo sau khi xử lý

Nếu mục tiêu là giảm change propagation, xem PR tiếp theo có thực sự ít file/ít vòng review hơn không. Nếu mục tiêu là reliability, theo dõi incident/error rate phù hợp.

### 14.14. Giữ record đã hết liên quan

Module đã bị xóa hoặc thay thế có thể khiến debt item không còn giá trị. Xác minh caller và runtime path rồi đóng, thay vì để backlog phình to.

## 15. Bài tập tình huống: từ quan sát đến quyết định ưu tiên

### Tình huống A — method dài nhưng ổn định

Một method 180 dòng trong công cụ export nội bộ ít thay đổi trong hai năm. Nó có test output đầy đủ và chỉ phục vụ một định dạng đã ngừng phát triển.

**Hỏi:** Có nên ưu tiên Extract Method chỉ vì Long Method?

Gợi ý: chưa có evidence về interest đáng kể. Ghi nhận smell nếu hữu ích, kiểm tra kế hoạch thay thế và có thể chấp nhận/đóng nếu module sắp bị loại bỏ. Không để LOC quyết định ưu tiên.

### Tình huống B — duplicate policy ở luồng quan trọng

Checkout và report có hai công thức thuế. Ba PR gần nhất phải sửa cả hai; một test reconciliation phát hiện sai khác ở rounding.

**Hỏi:** Debt record cần thêm bằng chứng và tiêu chí nào?

Gợi ý: xác minh semantics/tax snapshot, ghi PR và test evidence, nêu impact report-checkout mismatch. Acceptance criteria cần một owner policy rõ và tests cho cả consumer. Không gom hai hàm trước khi xác nhận chúng phải dùng cùng semantics.

### Tình huống C — Large Class ở vùng ít exposure

Một class lớn trong admin tool có nhiều nhóm method nhưng chỉ được hai người dùng nội bộ, không có kế hoạch feature mới.

**Hỏi:** Có thể hoãn không?

Gợi ý: có thể, nếu impact/exposure thấp và không có rủi ro bắt buộc. Ghi owner, rủi ro còn lại và trigger review khi thêm workflow hoặc thay đổi ownership.

### Tình huống D — payment retry thiếu idempotency

Một endpoint retry thanh toán có thể gửi lại request sau timeout. Chưa có incident được xác nhận nhưng provider không bảo đảm request duplicate sẽ được khử.

**Hỏi:** Confidence về incident thấp có đồng nghĩa ưu tiên thấp?

Gợi ý: không. Impact tiềm tàng rất cao. Xác minh contract provider, thêm idempotency/guardrail và test retry; xử lý theo risk policy thay vì chỉ dùng score trung bình.

### Tình huống E — Feature Envy ở một method

OrderFormatter đọc 12 field của Order để quyết định trạng thái giao hàng. Nhưng formatter chỉ dùng các field ấy để hiển thị và không sở hữu state transition.

**Hỏi:** Có nên Move Method vào Order ngay?

Gợi ý: chưa chắc. Xác định đó là presentation logic hay domain policy. Nếu chỉ format, formatter có thể đúng owner; nếu nó quyết định invariant/trạng thái, cần chuyển policy về domain owner. Ghi debt theo semantics, không theo số field đọc.

### Tình huống F — Shotgun Surgery do schema contract

Một thay đổi thêm trường bắt buộc vào event làm producer, hai consumer và contract tests cùng đổi. Không có import nội bộ.

**Hỏi:** Đây có phải debt cần loại bỏ?

Gợi ý: không tự động. Thay đổi public contract có thể hợp lý lan tới consumer hợp lệ. Chỉ ghi debt nếu versioning, compatibility hoặc ownership khiến thay đổi khó kiểm soát hơn mức cần thiết.

### Tình huống G — test gap làm refactor rủi ro

Một Long Method xử lý refund có side effects tới DB và payment provider. Chưa có test rollback hoặc duplicate request.

**Hỏi:** Bước đầu tiên có nhất thiết là Extract Class?

Gợi ý: thường nên ghi nhận failure modes, characterization/contract tests trong sandbox và idempotency trước. Testability và behavior evidence là một phần debt; refactor cấu trúc sau khi hiểu contract.

### Tình huống H — duplication ở hai bounded contexts

Hai module cùng có hàm normalizeAddress, nhưng một module xử lý địa chỉ giao hàng và một module xử lý địa chỉ hóa đơn theo quy tắc pháp lý khác nhau.

**Hỏi:** Có nên gom thành shared utility?

Gợi ý: chỉ khi semantics thực sự giống và có owner chung. Nếu khác context hoặc timing, tách riêng có thể là lựa chọn đúng dù code giống nhau.

### Tình huống I — nợ đã được trả nhưng ticket còn mở

Một PR đã chuyển policy, xóa duplicate và thêm contract tests. Tuy nhiên debt ticket vẫn ở trạng thái in progress.

**Hỏi:** Cần kiểm tra gì trước khi đóng?

Gợi ý: đối chiếu acceptance criteria, test evidence, consumer migration và guardrail. Nếu đạt, ghi link PR/test, cập nhật trạng thái và đóng. Không cần giữ ticket mở để tiếp tục nhắc về code cũ đã bị xóa.

### Tình huống J — debt có effort lớn nhưng sắp xóa module

Một module có nhiều smell và test yếu, nhưng sản phẩm đã quyết định retire nó sau hai tháng. Chỉ có một thay đổi bảo trì nhỏ còn lại.

**Hỏi:** Có nên đầu tư refactor toàn diện?

Gợi ý: thường không. Đánh giá rủi ro của thay đổi cuối, thêm test/guardrail tối thiểu và tập trung retirement. Ghi rõ quyết định hoãn cùng ngày/trigger kết thúc.

### Tình huống K — metrics xấu nhưng team không gặp vấn đề

Static analysis báo complexity cao, nhưng module có contract ổn định, test tốt và ít thay đổi.

**Hỏi:** Có phải metrics sai?

Gợi ý: metric đang đo một thuộc tính cấu trúc, không đo toàn bộ risk. Giữ kết quả như tín hiệu; nếu không có impact/exposure, không cần tạo task refactor chỉ để làm đẹp dashboard.

### Tình huống L — refactor quick win nhưng không giảm interest

Team tách một class lớn thành năm class nhỏ, nhưng mỗi thay đổi vẫn phải sửa cả năm class vì chúng chia sẻ mutable context và cùng policy.

**Hỏi:** Vì sao khoản nợ chưa được trả?

Gợi ý: LOC/class size giảm nhưng change coupling chưa giảm. Cần xem lại ownership, invariant và dependency; acceptance criteria nên đo phạm vi thay đổi hoặc test boundary, không chỉ số class.

## 16. Checklist review: debt record có đủ bằng chứng và hệ quả chưa?

### A. Nhận diện và bối cảnh

- Record có mô tả code smell hoặc loại debt cụ thể không?
- Có vị trí, module, caller và owner của policy/dữ liệu liên quan không?
- Có phân biệt smell, bug và trade-off được chấp nhận không?
- Bối cảnh quyết định ban đầu và constraint còn tồn tại có được ghi lại không?

### B. Bằng chứng

- Fact có thể kiểm tra lại từ code, test, PR, metric hoặc incident không?
- Observation được tách khỏi hypothesis và unknown không?
- Lịch sử thay đổi đã được đọc theo nội dung thay vì chỉ đếm commit/file chưa?
- Test evidence có nêu behavior hoặc failure mode cụ thể không?
- Metric được dùng như tín hiệu, không phải kết luận tự động không?

### C. Hệ quả và chi phí

- Có một kịch bản cụ thể cho biết ai bị ảnh hưởng và khi nào không?
- Tác động đã xảy ra được tách khỏi rủi ro tiềm ẩn chưa?
- Principal/effort xử lý và interest khi giữ nguyên có được ước lượng riêng không?
- Estimate có range, nguồn dữ liệu và confidence không?
- Security/data loss/compliance risk có được xem theo policy bắt buộc không?

### D. Ưu tiên và phương án

- Impact, exposure, confidence, urgency và effort có được cân nhắc không?
- Có xem xét pay-as-you-touch hoặc guardrail khi chưa thể refactor không?
- Phương án có giải quyết nguyên nhân thay vì chỉ đổi tên/tách file không?
- Có đánh giá nguy cơ tạo abstraction, coupling hoặc migration debt mới không?
- Quyết định defer/accept có owner và review trigger không?

### E. Hoàn thành và duy trì

- Acceptance criteria có test/metric/hành vi kiểm chứng được không?
- Test baseline và behavior cần giữ có được bảo vệ không?
- Consumer migration và removal của implementation cũ có được xác nhận không?
- Có evidence sau xử lý cho thấy interest hoặc risk đã giảm không?
- Debt register được cập nhật, có owner và không giữ record đã hết liên quan không?

**Điểm cần nhớ:** Nợ kỹ thuật chỉ có thể được ưu tiên tốt khi nhóm mô tả được **bằng chứng và hệ quả cụ thể**. Code smell giúp tìm nơi cần điều tra; lịch sử, test, metrics và ngữ cảnh cho biết vấn đề có thật sự gây chi phí hay rủi ro. Hãy ghi riêng điều đã biết, giả thuyết và điều chưa rõ; ước lượng cả principal lẫn interest; chọn cách xử lý theo impact và exposure; rồi xác định tiêu chí để biết khoản nợ đã giảm. Mục tiêu là đầu tư vào những thay đổi làm hệ thống an toàn và dễ tiến hóa hơn, không phải xóa mọi dấu hiệu code chưa hoàn hảo.
