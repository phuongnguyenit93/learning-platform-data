# Xác định khu vực vừa phức tạp vừa thường xuyên thay đổi

Một hệ thống có hàng nghìn module. Báo cáo static analysis cho thấy một số class có complexity cao, nhưng nhóm phát triển không đủ thời gian refactor tất cả. Khi đối chiếu với lịch sử Git, nhóm nhận ra một vài module vừa có nhiều nhánh và dependency, vừa xuất hiện trong phần lớn bug fix và feature change. Những khu vực này thường tốn nhiều thời gian review, dễ gây regression và kéo theo nhiều file liên quan.

Đây là cách tìm **hotspot bảo trì**: khu vực vừa có dấu hiệu cấu trúc khó hiểu, vừa thường xuyên phải thay đổi. Complexity phản ánh một phần độ khó đọc và kiểm thử; change frequency phản ánh mức độ code bị tác động trong thực tế. Khi hai tín hiệu cùng cao, ta có lý do điều tra sâu hơn vì chi phí của thiết kế khó có thể đang được trả lặp lại.

Bài học thuộc chương **Ưu tiên và nợ kỹ thuật** của module Code Smell. Ta sẽ học cách kết hợp complexity với churn, hiểu giới hạn của hotspot metrics, đọc lịch sử thay đổi, xác định nguyên nhân và chọn thứ tự xử lý. Mục tiêu là tìm đúng khu vực đáng đầu tư, không chạy theo danh sách file có con số lớn nhất.

**Hotspot là nơi cần điều tra trước, không phải kết luận tự động rằng phải refactor.** Một module có complexity cao nhưng ổn định có thể chưa cấp thiết. Một module churn cao nhưng đơn giản có thể đang phát triển tính năng bình thường. Cần đọc context, caller, defect và test trước khi quyết định.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao complexity và change frequency bổ sung thông tin cho nhau.
2. Xác định hotspot từ lịch sử thay đổi và metric cấu trúc.
3. Phân biệt churn do phát triển tính năng với churn do thiết kế gây khó khăn.
4. Đọc co-change, defect history và blast radius để kiểm chứng rủi ro.
5. Ưu tiên hotspot theo impact, likelihood, uncertainty và chi phí xử lý.
6. Chọn một lát refactoring nhỏ có thể kiểm thử và đo lại.
7. Theo dõi nợ kỹ thuật theo owner, rationale và xu hướng thay đổi.

## 1. Hotspot là gì?

Trong ngữ cảnh bảo trì, hotspot thường là file/module có cả:

- **Complexity tương đối cao:** nhiều nhánh, nesting, dependency, trách nhiệm hoặc logic khó theo dõi.
- **Change frequency tương đối cao:** thường xuyên xuất hiện trong commit, pull request, bug fix hoặc feature change.

Ý tưởng là kết hợp một tín hiệu về cấu trúc với một tín hiệu về lịch sử thay đổi. Một vùng code khó hiểu nhưng hiếm khi thay đổi có thể ít gây chi phí hiện tại. Một vùng thay đổi liên tục nhưng rất đơn giản có thể không cần refactor. Vùng vừa khó hiểu vừa thường xuyên thay đổi có thể làm đội ngũ trả chi phí nhiều lần.

### 1.1. Complexity và churn trả lời hai câu hỏi khác nhau

| Tín hiệu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Complexity | Code khó hiểu hoặc cần nhiều đường test đến đâu? | Method có nhiều nhánh và nesting |
| Change frequency/churn | Code thường bị tác động đến mức nào? | File xuất hiện trong nhiều commit |
| Defect history | Thay đổi ở đây có từng gây lỗi? | Revert, hotfix hoặc bug liên quan |
| Co-change | File nào thường phải thay cùng? | Một thay đổi pricing chạm nhiều module |
| Ownership | Ai hiểu và chịu trách nhiệm? | Một file không có owner rõ |

Các tín hiệu này không thể thay thế nhau. Churn cao không chứng minh complexity; complexity cao không chứng minh bug risk.

### 1.2. Hotspot không đồng nghĩa với Long Method

Một file có thể có nhiều method ngắn nhưng cùng chịu nhiều lý do thay đổi. Một method dài có thể ổn định và có contract rõ. Hotspot giúp xác định nơi xem xét, sau đó cần chẩn đoán smell cụ thể như Long Method, Large Class, Divergent Change, Shotgun Surgery, Feature Envy hoặc Duplicate Code.

## 2. Đo complexity và change frequency

### 2.1. Chọn metric complexity phù hợp

Có thể dùng cyclomatic complexity, cognitive complexity, method length/LOC, số dependency/import, số field/method trong class, dependency cycles hoặc duplication theo token/AST.

Không cộng tất cả thành một điểm duy nhất nếu chúng đo cùng một khía cạnh. LOC, method length và statement count có thể tương quan mạnh.

### 2.2. Đo change frequency

Một cách đơn giản là đếm số commit chạm file trong một khoảng thời gian xác định, chẳng hạn 90 hoặc 180 ngày. Có thể mở rộng bằng:

- số PR có thay đổi file;
- số ngày khác nhau có commit;
- số lần file xuất hiện trong bug fix/hotfix;
- số lần file cùng thay đổi với module khác;
- số tác giả/nhóm khác nhau sửa file;
- churn theo dòng thêm/xóa nếu công cụ hỗ trợ.

Chọn khoảng thời gian đủ đại diện cho vòng đời sản phẩm. Một module vừa được viết mới có thể có churn cao do phát triển ban đầu; một module theo mùa có thể ít thay đổi trong vài tháng nhưng bận rộn vào mùa nghiệp vụ.

### 2.3. Churn có nhiều cách định nghĩa

| Cách đo | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Commit count | Dễ thu thập | Nhạy với cách nhóm commit |
| PR count | Phản ánh đơn vị review | Một PR có thể chạm nhiều file |
| Line churn | Phản ánh lượng sửa | Formatting có thể làm số tăng mạnh |
| Distinct change days | Giảm ảnh hưởng commit nhỏ dồn dập | Bỏ qua độ lớn thay đổi |

Ghi rõ định nghĩa trong dashboard và giữ nhất quán khi so sánh.

## 3. Đọc hotspot map

Một cách trực quan là đặt complexity trên một trục và change frequency trên trục còn lại.

~~~mermaid
quadrantChart
  title Complexity và change frequency
  x-axis "Churn thấp" --> "Churn cao"
  y-axis "Complexity thấp" --> "Complexity cao"
  quadrant-1 "Hotspot: điều tra trước"
  quadrant-2 "Phức tạp nhưng ổn định"
  quadrant-3 "Ổn định, ít phức tạp"
  quadrant-4 "Thường đổi nhưng đơn giản"
  "Checkout": [0.86, 0.88]
  "LegacyParser": [0.18, 0.83]
  "UiLabels": [0.78, 0.20]
  "StableMapper": [0.14, 0.18]
~~~

Sơ đồ là dữ liệu minh họa, không phải số đo của repository thật.

| Vùng | Diễn giải ban đầu | Hành động có thể phù hợp |
| --- | --- | --- |
| Complexity cao, churn cao | Ứng viên hotspot | Điều tra caller, defect, co-change và test |
| Complexity cao, churn thấp | Khó hiểu nhưng ít bị chạm | Ghi nhận, bổ sung tài liệu/test nếu rủi ro cao |
| Complexity thấp, churn cao | Có thể là phát triển bình thường hoặc thay đổi phân tán | Xem nguyên nhân churn và owner |
| Complexity thấp, churn thấp | Ít tín hiệu cấp bách | Theo dõi theo baseline |

### 3.1. Không chọn ngưỡng tùy tiện

Có thể dùng percentile trong repository hoặc so với module cùng loại. Ví dụ complexity trên percentile 90 và churn trên percentile 80 có thể tạo danh sách ứng viên. Đây chỉ là cách lọc, không phải tiêu chuẩn phổ quát.

Nếu toàn bộ repository có churn cao, percentile vẫn chọn ra một nhóm nhưng không cho biết mức rủi ro tuyệt đối. Nếu repository quá nhỏ, percentile có thể không ổn định. Hãy kiểm tra phân bố, số mẫu và loại module.

### 3.2. Dùng baseline theo thời gian

So sánh cùng module qua nhiều kỳ: complexity có tăng dần không; churn có tăng sau khi thêm feature không; defect có tập trung không; dependency/caller có tăng; test runtime hoặc flakiness có xấu đi?

Tool version hoặc rule set thay đổi có thể làm metric đổi dù code không đổi; phải ghi nhận thay đổi cấu hình.

## 4. Ví dụ tính hotspot score để sàng lọc

Một team có thể chuẩn hóa metric thành percentile hoặc rank rồi tạo điểm ưu tiên để sắp xếp review. Ví dụ minh họa:

\[
H = C_n \times F_n
\]

Trong đó Cn là complexity đã chuẩn hóa trong khoảng 0 đến 1; Fn là change frequency đã chuẩn hóa trong khoảng 0 đến 1.

| Module | Cn | Fn | H |
| --- | ---: | ---: | ---: |
| Checkout | 0.90 | 0.85 | 0.765 |
| LegacyParser | 0.92 | 0.15 | 0.138 |
| UiLabels | 0.20 | 0.88 | 0.176 |
| StableMapper | 0.18 | 0.12 | 0.022 |

Checkout được xếp trước để điều tra. Nhưng H không phải xác suất bug, không phải điểm chất lượng và không nên tự động mở refactoring. Công thức nhân cũng có thể đánh giá thấp module có một tín hiệu cực cao và tín hiệu kia thấp.

### 4.1. Khi nào dùng phép nhân?

Phép nhân nhấn mạnh vùng có cả hai tín hiệu cao. Nếu mục tiêu là tìm nơi complexity và churn cùng hội tụ, nó có thể hữu ích cho shortlist.

### 4.2. Giữ raw metrics bên cạnh score

Luôn hiển thị complexity và churn gốc cùng điểm tổng hợp. Người review cần biết module có score cao vì complexity cực cao hay churn cực cao. Score đơn lẻ che mất nguyên nhân.

Đừng thêm nhiều trọng số khó giải thích chỉ để tạo một con số có vẻ khoa học.

## 5. Xác minh hotspot bằng lịch sử thay đổi

Mở một số commit/PR đại diện và đọc diff. Đặt câu hỏi:

- Những loại yêu cầu nào thường làm module thay đổi?
- Các thay đổi có cùng một nguyên nhân nghiệp vụ không?
- Một bug fix có thường phải sửa nhiều file liên quan?
- Một file có bị sửa chỉ vì chi tiết kỹ thuật của module khác thay đổi?
- Có đoạn code nào được copy và chỉnh lệch dần?
- Người sửa có thường phải thêm test mới để hiểu behavior cũ?
- Có nhiều team cùng sửa nhưng không rõ owner?

### 5.1. Phân biệt churn do feature với churn do thiết kế

Churn có thể cao vì module đang là trọng tâm phát triển, yêu cầu nghiệp vụ thay đổi, module là entry point điều phối hợp lý, bug lặp do coupling không rõ, quy tắc bị copy hoặc API không ổn định kéo theo sửa caller.

Đọc commit message một mình chưa đủ. Xem nội dung diff và test thay đổi để xác định nguyên nhân.

### 5.2. Co-change và Shotgun Surgery

Nếu thay đổi một policy thường kéo theo sửa nhiều module, có thể có Shotgun Surgery hoặc boundary chưa rõ. Nhưng một feature xuyên tầng chính đáng cũng có thể sửa nhiều module.

Hãy nhóm co-change theo lý do thay đổi, không chỉ đếm file cùng xuất hiện. Một feature mới cần UI, API và database là bình thường; sửa một công thức thuế ở năm nơi mới là tín hiệu cần điều tra duplication.

## 6. Kết hợp defect history và test evidence

Một hotspot đáng chú ý hơn nếu có bug/hotfix lặp lại, regression sau thay đổi, test khó viết vì phải mock nhiều collaborator, test flaky, integration failures ở boundary, thời gian review/debug cao hoặc rollback thường xuyên.

Defect density cần ngữ cảnh. Số bug chia LOC chỉ là tỷ lệ tham khảo; không tính đầy đủ mức nghiêm trọng, số người dùng, số lần thay đổi và khả năng phát hiện. Một bug bảo mật nghiêm trọng không nên bị xem nhẹ vì tỷ lệ thấp.

Coverage thấp có thể khiến hotspot rủi ro hơn, nhưng coverage cao không bảo đảm assertion mạnh. Kết hợp branch/condition coverage, contract tests, integration tests, mutation testing có chọn lọc và review expected values.

## 7. Phân biệt hotspot với các code smell cụ thể

| Smell | Bằng chứng cần tìm |
| --- | --- |
| Long Method | Một method chứa nhiều bước/quyết định có thể tách theo ý nghĩa |
| Large Class | Nhiều nhóm field/method với lý do thay đổi khác nhau |
| Divergent Change | Một module bị sửa vì nhiều loại yêu cầu độc lập |
| Shotgun Surgery | Một thay đổi cùng loại buộc sửa nhiều module |
| Duplicate Code | Cùng quy tắc bị copy và phải sửa đồng bộ |
| Feature Envy | Method dùng nhiều dữ liệu/hành vi của object khác |
| Primitive Obsession | Giá trị primitive che đơn vị hoặc invariant |
| Data Clumps | Một nhóm tham số luôn đi cùng nhau |
| Misplaced Behavior | Logic nằm sai owner hoặc sai tầng |

Một hotspot có thể có nhiều smell, nhưng cần chọn nguyên nhân chính để bắt đầu. Đừng áp dụng tất cả kỹ thuật refactoring cùng lúc.

## 8. Ưu tiên hotspot theo rủi ro và khả năng xử lý

| Yếu tố | Câu hỏi |
| --- | --- |
| Business impact | Nếu behavior sai, hậu quả là gì? |
| Likelihood | Có defect/change evidence lặp lại không? |
| Change frequency | Module có thường bị sửa không? |
| Complexity | Logic khó hiểu hoặc nhiều đường đi đến đâu? |
| Blast radius | Bao nhiêu caller/module bị ảnh hưởng? |
| Testability | Có thể bảo vệ behavior trước–sau không? |
| Uncertainty | Domain contract và owner đã rõ chưa? |
| Effort | Có thể sửa nhỏ và rollback được không? |
| Timing | Có release hoặc migration đang diễn ra không? |

Ưu tiên cao khi impact lớn, defect lặp, churn cao, boundary khó kiểm thử và có cách giảm rủi ro rõ. Điều tra khi metric cao nhưng chưa hiểu domain. Theo dõi khi churn cao do feature đang phát triển, behavior rõ và test tốt. Chấp nhận có chủ đích khi code ổn định và chi phí refactor lớn hơn lợi ích. Không refactor thủ công generated/vendor code; xem xét sửa generator hoặc upstream.

Không để score tự động quyết định thứ tự nếu chưa review impact và uncertainty.

## 9. Chọn một lát refactoring nhỏ

Sau khi xác nhận hotspot, tránh viết lại toàn module. Chọn thay đổi có thể chứng minh:

1. Policy bị lặp: tập trung rule và chuyển từng caller.
2. Adapter provider rò vào use case: tạo port/adapter và test mapping.
3. Method có nhóm bước độc lập: Extract Method theo khái niệm nghiệp vụ.
4. Class có hai owner: Extract Class/Move Method theo dữ liệu và lý do thay đổi.
5. Dependency cycle: đảo chiều dependency bằng port hoặc tách module contract.
6. API trả sentinel mơ hồ: tạo result type rõ và migration compatibility.

Viết characterization tests cho behavior đang hỗ trợ, gồm input biên, lỗi và side effect. Nếu phát hiện bug cũ, phân biệt bug fix với refactoring trong kế hoạch và expected.

Mỗi bước nên thay đổi một trách nhiệm/boundary, giữ public contract nếu mục tiêu là refactor, chạy test liên quan, xem diff/dependency và rollback được nếu behavior sai.

## 10. Ví dụ thực hành: Checkout hotspot

Giả định dashboard cho thấy CheckoutService nằm ở vùng complexity cao/churn cao. Nó có nhiều nhánh eligibility, tính discount, gọi payment provider, lưu đơn và gửi receipt. Trong sáu tháng, file xuất hiện ở nhiều PR; một số bug fix chạm đồng thời InvoiceService và SubscriptionService.

### 10.1. Đặt giả thuyết

Có thể tồn tại Divergent Change: pricing, provider và notification cùng tác động một class; Shotgun Surgery: công thức discount hoặc eligibility bị lặp; Misplaced Behavior: mapping provider nằm trong use case; hoặc test coupling khiến test phải mock quá nhiều method nội bộ.

Đây là giả thuyết, chưa phải kết luận.

### 10.2. Kiểm chứng

- Đọc diff của PR đại diện, phân loại lý do thay đổi.
- So sánh công thức discount ở Checkout, Invoice và Subscription.
- Xem caller và owner của từng policy.
- Chạy test để tìm contract đã được bảo vệ.
- Kiểm tra side effect và failure windows của payment/save/receipt.

### 10.3. Kế hoạch nhỏ

1. Tập trung discount policy nếu ba service thực sự dùng cùng một quy tắc.
2. Tách PaymentPort/adapter nếu SDK details rò vào use case.
3. Giữ PlaceOrder làm workflow điều phối.
4. Chuyển test từ private helper sang contract pricing và payment boundary.
5. Đo lại dependency và test stability.

Nếu ba công thức discount khác nhau theo domain, không gộp chỉ vì chúng giống nhau một phần. Giữ policy riêng hoặc chia sẻ phần thuần có cùng semantics.

## 11. Những sai lầm khi dùng hotspot metrics

- Chọn file có score cao nhất rồi refactor mà không đọc context.
- Coi churn là bằng chứng code xấu.
- Coi complexity cao là lỗi.
- Cộng các metric tương quan như thể chúng độc lập.
- Dùng cửa sổ thời gian quá ngắn hoặc không xét chu kỳ nghiệp vụ.
- Bỏ qua module ít churn nhưng impact cao.
- Refactor toàn bộ hotspot trong một lần.
- Kỳ vọng churn giảm ngay sau refactor.

## 12. Theo dõi nợ kỹ thuật có owner

| Trường | Nội dung |
| --- | --- |
| Hotspot | Module/symbol cụ thể |
| Evidence | Metric, churn, defect, co-change |
| Smell hypothesis | Smell nghi ngờ và lý do |
| Business impact | Hậu quả nếu tiếp tục giữ |
| Owner | Team/cá nhân chịu trách nhiệm |
| Next slice | Thay đổi nhỏ tiếp theo |
| Test plan | Contract và failure path cần bảo vệ |
| Decision | Fix now, schedule, monitor, accept |
| Review date | Thời điểm đánh giá lại |

Nợ kỹ thuật không nên chỉ là ticket “refactor CheckoutService”. Ticket cần mô tả rủi ro và lát xử lý đủ nhỏ để review.

Không coi mọi nợ là phải trả ngay. Có nợ được chấp nhận vì lợi ích hiện tại, chi phí refactor lớn hoặc module sắp thay thế. Quyết định cần owner, rationale và thời điểm xem lại.

## 13. Checklist chẩn đoán hotspot

- Complexity được đo bằng metric nào và rule version nào?
- Change frequency/churn có định nghĩa và time window rõ không?
- Module có được so với peer cùng loại không?
- Hai tín hiệu cao có đi cùng defect, test difficulty hoặc co-change không?
- Churn đến từ feature phát triển hay do thay đổi lan rộng?
- Caller, owner và domain contract đã được đọc chưa?
- Có smell cụ thể nào được xác nhận?
- Blast radius và business impact là gì?
- Có test bảo vệ behavior trước refactor không?
- Lát refactoring có nhỏ, đúng nguyên nhân và rollback được không?
- Metric sau refactor có bị chuyển sang class/module mới không?
- Debt decision có owner, rationale và review date không?

## 14. Bài tập tình huống

### Bài A — Complexity cao, churn thấp

Một parser có complexity 22 nhưng gần như không thay đổi trong hai năm. Grammar được tài liệu hóa và test đầy đủ.

**Hướng phân tích:** Đây là vùng khó hiểu cần review, nhưng chưa chắc ưu tiên refactor ngay. Kiểm tra impact nếu grammar đổi và cân nhắc tài liệu/test bổ sung.

### Bài B — Complexity vừa, churn cao

Một module 8 nhánh nhưng xuất hiện trong gần mọi PR billing. Các thay đổi thường chạm nhiều service khác.

**Hướng phân tích:** Churn và co-change gợi ý coupling hoặc policy phân tán. Đọc diff để phân biệt feature xuyên tầng với Shotgun Surgery.

### Bài C — Cả complexity và churn cao

CheckoutService có 25 nhánh và thường phát sinh bug payment sau khi thêm discount.

**Hướng phân tích:** Ưu tiên điều tra vì có hai tín hiệu và defect evidence. Tách pricing/payment boundary theo contract, test failure windows trước khi thay đổi.

### Bài D — Generated code

Một file generated có hàng trăm field, churn cao do generator chạy lại và complexity thấp.

**Hướng phân tích:** Không refactor file sinh tự động. Xem source schema/generator và loại churn do formatting/regeneration khỏi tín hiệu maintainability phù hợp.

### Bài E — Hotspot do feature đang phát triển

Một module mới được xây dựng nên churn rất cao, complexity thấp, test rõ và owner tập trung.

**Hướng phân tích:** Churn có thể bình thường. Theo dõi xu hướng và tránh tạo debt ticket chỉ vì số commit.

### Bài F — Module ít thay đổi nhưng rủi ro cao

Authorization module complexity 6, churn thấp, nhưng một lỗi có thể cấp quyền sai.

**Hướng phân tích:** Hotspot score thấp không đồng nghĩa rủi ro thấp. Ưu tiên theo impact/security và contract tests, không chỉ complexity nhân churn.

### Bài G — Duplicate rule nhiều nơi

Cùng công thức phí được copy ở Order, Invoice và Subscription. Mỗi lần đổi phí phải sửa ba file.

**Hướng phân tích:** Có dấu hiệu Shotgun Surgery. Xác minh semantics và owner; tập trung policy nếu thực sự cùng contract.

### Bài H — Churn do đổi tên

Một file xuất hiện trong nhiều commit chỉ vì formatting, import sorting và rename.

**Hướng phân tích:** Commit count không phản ánh thay đổi behavior. Phân loại churn theo loại diff và loại bỏ noise khi tính hotspot.

### Bài I — Complexity giảm nhưng coupling tăng

Sau refactor, một method được chia thành nhiều helper trong class mới. Complexity method giảm, nhưng mọi module phải import class mới và dependency cycle xuất hiện.

**Hướng phân tích:** Không coi metric giảm là thành công. Xem dependency graph và tổng complexity; điều chỉnh boundary hoặc quay lại thiết kế đơn giản hơn.

### Bài J — Chưa có test để refactor an toàn

Hotspot có defect history cao nhưng không có characterization tests.

**Hướng phân tích:** Lát đầu tiên có thể là ghi lại behavior hiện tại và thêm tests cho contract/failure paths. Giảm uncertainty trước khi đổi cấu trúc.

## Kết luận

Kết hợp complexity với change frequency giúp tìm những vùng code vừa khó hiểu vừa thường xuyên bị tác động. Đây là **hotspot đáng điều tra**, vì chi phí thiết kế có thể đang được trả lặp lại trong review, bug fix và feature change. Nhưng hai metric không tự chứng minh code smell, cũng không quyết định refactoring.

Hãy đọc baseline và lịch sử diff, kết hợp defect, co-change, caller, owner và test. Xác định smell cụ thể, đánh giá impact và blast radius, rồi chọn một lát refactoring nhỏ có thể kiểm chứng. Theo dõi cả metric lẫn khả năng thay đổi thực tế; ghi rõ debt được sửa, theo dõi hoặc chấp nhận.

**Ưu tiên đúng không phải là refactor file có con số lớn nhất. Đó là xử lý khu vực mà bằng chứng cho thấy thiết kế đang tạo chi phí hoặc rủi ro đáng kể, với một thay đổi nhỏ đủ an toàn để chứng minh lợi ích.**
