# Tránh dùng một ngưỡng số học để tự động quyết định mọi lần tái cấu trúc

Một pipeline báo rằng mọi method có cyclomatic complexity lớn hơn 10 phải được refactor. Nhóm phát triển làm theo để build xanh: một parser có 14 nhánh được chia thành nhiều helper nhỏ, một workflow quan trọng có 9 nhánh nhưng vẫn giữ nguyên, còn một module thanh toán có complexity thấp nhưng chứa logic retry và trạng thái giao dịch rải rác. Dashboard trông tốt hơn, nhưng rủi ro thực tế chưa chắc đã giảm.

Đây là hệ quả của việc biến **metric thành luật quyết định tự động**. Một chỉ số có thể giúp tìm vùng đáng xem xét, nhưng không thể thay thế ngữ cảnh, hợp đồng, mức độ ảnh hưởng và phán đoán kỹ thuật. Một threshold là bộ lọc hoặc guardrail; nó không tự chứng minh một code smell tồn tại và cũng không chỉ ra refactoring nào đúng.

Bài học thuộc chương **Công cụ và chỉ số** của module Code Smell. Ta sẽ học cách diễn giải metric trong ngữ cảnh, phân biệt threshold cảnh báo với tiêu chí bắt buộc, xây baseline, đánh giá rủi ro, ưu tiên ứng viên và thiết kế quy trình review có con người tham gia. Mục tiêu là tránh refactor máy móc chỉ để đạt một con số.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một threshold không thể quyết định mọi lần refactoring.
2. Phân biệt metric dùng để sàng lọc, guardrail chất lượng và contract bắt buộc.
3. Đánh giá complexity, size, coupling, churn và defect history trong bối cảnh cụ thể.
4. Dùng baseline và xu hướng thay vì chỉ nhìn một giá trị tức thời.
5. Ưu tiên ứng viên theo rủi ro, tác động, khả năng kiểm chứng và chi phí thay đổi.
6. Ghi nhận quyết định giữ nguyên, theo dõi hoặc refactor với rationale rõ.
7. Xây quality gate ngăn debt mới mà không biến metric thành mục tiêu hình thức.

## 1. Metric là tín hiệu, không phải phán quyết

Metric chuyển một khía cạnh của code thành con số. Ví dụ:

- Cyclomatic complexity 12 gợi ý có nhiều đường đi độc lập.
- Method length 85 dòng gợi ý cần đọc để tìm trách nhiệm.
- Coupling cao gợi ý một thay đổi có thể lan rộng.
- Duplication 8% gợi ý có những vùng cấu trúc giống nhau.
- Change churn cao gợi ý module thường xuyên được sửa.

Nhưng những con số này không tự nói:

- Logic đó có khó hiểu trong ngữ cảnh domain không?
- Các nhánh có phải những trường hợp nghiệp vụ hợp lệ?
- Những dependency có cùng một lý do thay đổi không?
- Các đoạn giống nhau có cùng ngữ nghĩa không?
- Module churn cao vì thiết kế kém hay vì sản phẩm đang phát triển mạnh?
- Refactoring có làm giảm rủi ro hay chỉ chuyển complexity sang nơi khác?

Một parser có nhiều nhánh theo grammar có thể dễ hiểu và được kiểm thử tốt. Một hàm ngắn có thể chứa một biểu thức khó hiểu hoặc một side effect nguy hiểm. Metric phải dẫn tới câu hỏi tiếp theo, không tự kết thúc chẩn đoán.

### 1.1. Ba cách dùng metric khác nhau

| Vai trò | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Signal / triage | Complexity vượt percentile của repository | Mời reviewer xem xét |
| Guardrail | Không cho complexity của code mới tăng quá mức đã thống nhất nếu không có giải trình | Hạn chế debt mới |
| Contract bắt buộc | Không được có critical security finding theo policy | Điều kiện tuân thủ có owner |

Không nên đối xử với một cảnh báo maintainability như một vi phạm security policy. Một số điều kiện có thể là hard gate vì rủi ro đã được xác định; phần lớn metric maintainability phù hợp hơn với triage và review.

### 1.2. Threshold không phải định nghĩa của smell

Nếu team đặt method length 40 dòng, method 41 dòng không tự động là Long Method. Method 39 dòng không tự động tốt. Threshold chỉ chọn ứng viên để xem xét theo một quy ước của repository.

Cũng vậy, complexity 8 không chứng minh không có Divergent Change; class có thể chịu nhiều nhóm yêu cầu độc lập dù số nhánh ít.

## 2. Vì sao cùng một metric có ý nghĩa khác nhau?

Xem ba ví dụ giả định có complexity tương tự:

| Thành phần | Metric | Ngữ cảnh | Câu hỏi phù hợp |
| --- | ---: | --- | --- |
| Parser theo grammar | 14 | Nhánh tương ứng production được tài liệu hóa | Có thể biểu diễn grammar rõ hơn không? Test có bao phủ production? |
| Checkout workflow | 14 | Trộn eligibility, pricing, payment và persistence | Các policy có owner độc lập? Side effect có boundary rõ? |
| State machine | 14 | Các chuyển trạng thái được quy định rõ | Sơ đồ và invariant có dễ kiểm tra? Có thiếu transition? |

Cùng con số, nhưng các hướng xử lý có thể khác nhau: giữ nguyên, tách policy, dùng state machine rõ ràng hơn hoặc bổ sung test. Không thể quyết định chỉ từ metric.

### 2.1. Ngữ cảnh domain

Một đoạn code có thể dài vì nó diễn đạt một quy tắc domain phức tạp và có cấu trúc rõ. Ngược lại, một đoạn ngắn có thể khó bảo trì nếu dùng tên mơ hồ, primitive không thể hiện đơn vị hoặc truy cập dữ liệu của object khác.

Hãy đọc tên nghiệp vụ, invariant, caller, dữ liệu đầu vào và kết quả quan sát được.

### 2.2. Vòng đời và mức biến động

Một module ít thay đổi có thể không đáng refactor ngay dù metric cao, nếu nó ổn định, có test và chi phí thay đổi thấp. Một module thường xuyên thay đổi bởi nhiều nhóm yêu cầu độc lập có thể cần ưu tiên dù metric chưa vượt threshold.

Lịch sử thay đổi giúp hiểu **vì sao** code thay đổi, không chỉ **bao nhiêu lần**.

### 2.3. Hậu quả khi sai

Complexity của hàm dựng label UI và complexity của logic tính tiền không có cùng mức rủi ro. Cần xét khả năng gây mất dữ liệu, sai trạng thái, ảnh hưởng bảo mật, gián đoạn dịch vụ và phạm vi người dùng bị tác động.

Metric không thay thế risk assessment.

## 3. Các metric phổ biến và giới hạn diễn giải

| Metric | Có thể gợi ý | Không thể tự chứng minh |
| --- | --- | --- |
| Cyclomatic complexity | Số đường đi độc lập, nhu cầu test nhánh | Code khó hiểu hoặc phải tách method |
| Cognitive complexity | Cấu trúc điều khiển khó theo dõi | Người đọc thực tế không hiểu code |
| LOC / method length | Vùng lớn cần đọc | Nhiều trách nhiệm hoặc Long Method |
| Class size / field count | Object có thể đang ôm nhiều dữ liệu | Cohesion thấp |
| Coupling / dependency count | Phụ thuộc rộng hoặc xuyên tầng | Dependency nào là không hợp lệ |
| Cohesion metric | Nhóm method/field ít liên quan | Boundary domain nên đặt ở đâu |
| Duplication percentage | Code có cấu trúc giống nhau | Hai đoạn có cùng ngữ nghĩa và owner |
| Churn | Vùng thay đổi thường xuyên | Thiết kế kém là nguyên nhân |
| Defect density | Khu vực có lịch sử lỗi | Refactoring là biện pháp duy nhất |
| Test coverage | Phần code đã chạy qua test | Assertion đủ mạnh hoặc behavior đúng |

### 3.1. Đọc metric theo nhóm

Một cảnh báo complexity sẽ có ý nghĩa hơn khi đi cùng test difficulty, churn và defect history. Một class nhiều dependency đáng chú ý hơn nếu dependency xuyên tầng, có cycle và caller thường xuyên phải thay đổi cùng nhau.

Tuy nhiên, nhiều metric tương quan không có nghĩa nhiều bằng chứng độc lập. Ví dụ LOC, method length và statement count có thể cùng đo kích thước. Đừng cộng chúng như ba bằng chứng riêng biệt.

## 4. Baseline và phân bố thay vì một con số đơn lẻ

Trước khi đặt threshold, hãy quan sát repository:

- phân bố complexity theo loại module;
- percentile của method length;
- số cảnh báo mới và legacy;
- vùng có churn/defect cao;
- khác biệt giữa production, test và generated code;
- metric theo thời gian sau mỗi release.

Ví dụ giả định: complexity median là 3, percentile 90 là 9 và một số parser nằm ở 15. Method mới có complexity 12 có thể là outlier đáng review, nhưng cần so với module tương tự và contract.

### 4.1. Baseline là mốc, không phải mục tiêu

Baseline cho biết trạng thái ban đầu đã được ghi nhận. Nó không làm những cảnh báo cũ trở nên vô hại. Team có thể:

- ngăn số cảnh báo mới tăng;
- ưu tiên critical/high-risk legacy;
- giảm dần debt theo khu vực;
- cập nhật baseline sau khi rule/tool thay đổi có kiểm soát.

Không nên tự động nâng baseline chỉ để làm quality gate pass.

### 4.2. Percentile cũng không phải chân lý

Percentile giúp hiểu phân bố nội bộ, nhưng nếu toàn bộ codebase có chất lượng thấp, percentile cao chỉ phản ánh trạng thái chung. Kết hợp benchmark bên ngoài nếu có thể so sánh hợp lý, engineering standards và hậu quả nghiệp vụ.

### 4.3. So sánh cùng loại với nhau

So parser với parser, domain service với domain service, test fixture với test fixture. So sánh một generated model với một use case có thể dẫn tới threshold vô nghĩa.

## 5. Đánh giá rủi ro trước khi quyết định refactor

Có thể dùng một khung đánh giá định tính:

| Yếu tố | Câu hỏi |
| --- | --- |
| Impact | Nếu code sai, hậu quả lớn đến đâu? |
| Likelihood | Có bằng chứng lỗi hoặc thay đổi gây regression thường xuyên không? |
| Change frequency | Module được sửa thường xuyên đến mức nào? |
| Blast radius | Có bao nhiêu caller/module bị ảnh hưởng? |
| Testability | Có thể kiểm chứng hành vi trước–sau không? |
| Uncertainty | Ta hiểu domain contract và dependency đến đâu? |
| Refactoring cost | Thay đổi có thể làm nhỏ, cô lập và rollback được không? |

Đây là các yếu tố thảo luận, không phải công thức số học bắt buộc.

### 5.1. Ví dụ ma trận ưu tiên định tính

| Ứng viên | Impact | Bằng chứng | Hướng ưu tiên |
| --- | --- | --- | --- |
| Parser complexity cao, test đầy đủ, ít churn | Trung bình | Không có defect gần đây | Theo dõi/review |
| Payment workflow nhiều nhánh, lỗi giao dịch lặp | Cao | Defect và side effect khó test | Ưu tiên chẩn đoán |
| Generated DTO có nhiều field | Thấp | Code được sinh tự động | Không refactor thủ công |
| Công thức thuế copy ở nhiều module | Cao | Một thay đổi sửa nhiều nơi | Ưu tiên tập trung policy |
| UI formatter dài nhưng ổn định | Thấp | Không có thay đổi lan rộng | Có thể chấp nhận |

Không gán điểm rồi tự động sắp xếp mà không review. Ma trận giúp nhóm nói rõ giả định và lý do.

## 6. Khi nào threshold có thể làm hard gate?

Có những điều kiện cần được thực thi tự động vì chúng đại diện cho contract tổ chức hoặc rủi ro không được chấp nhận:

- compile/type check phải pass;
- không thêm security finding thuộc mức cấm theo policy;
- không vi phạm dependency rule được kiến trúc công bố;
- migration phải có bước kiểm tra bắt buộc;
- code mới phải có test cho behavior được yêu cầu theo standard dự án.

Ngay cả hard gate cũng cần owner, tài liệu và cơ chế exception. Threshold maintainability như LOC hoặc complexity thường phù hợp với **review gate** hơn là hard gate tuyệt đối.

### 6.1. Hard gate có thể kiểm tra điều gì?

Ví dụ CI có thể thất bại nếu một module mới tạo dependency cycle bị cấm, hoặc code mới thêm security finding critical. Đây là điều kiện có contract cụ thể.

### 6.2. Review gate có thể làm gì?

Khi method vượt threshold, CI có thể gắn annotation, tạo report hoặc yêu cầu reviewer xác nhận rationale. Người review quyết định giữ, tách hoặc lên kế hoạch sau khi đọc context.

### 6.3. Exception phải có giới hạn

Một exception nên có phạm vi nhỏ, lý do, owner và thời điểm xem xét lại. Không biến exception tạm thời thành cách vô hiệu hóa rule vĩnh viễn.

## 7. Quy trình quyết định: giữ, theo dõi hay refactor

~~~mermaid
flowchart TD
  A["Metric vượt threshold"] --> B["Xác minh rule và baseline"]
  B --> C["Đọc code, caller và domain contract"]
  C --> D["Kết hợp test, churn, defect và dependency"]
  D --> E{"Có rủi ro thiết kế được chứng minh?"}
  E -->|Chưa rõ| F["Theo dõi hoặc thu thập thêm bằng chứng"]
  E -->|Không| G["Giữ nguyên, ghi rationale"]
  E -->|Có| H{"Có thể refactor an toàn?"}
  H -->|Chưa| I["Bổ sung test, giảm uncertainty"]
  H -->|Có| J["Chọn thay đổi nhỏ theo nguyên nhân"]
  J --> K["Test, review và đo lại"]
~~~

### 7.1. Giữ nguyên có rationale

Có thể giữ code nếu metric cao nhưng:

- cấu trúc phản ánh một domain contract rõ;
- test bảo vệ các nhánh quan trọng;
- thay đổi hiếm và có owner;
- refactoring sẽ làm mất tính trực tiếp hoặc thêm indirection;
- vùng code được sinh tự động và sửa source generator là hướng đúng.

Ghi rõ lý do để người khác không phải chẩn đoán lại từ đầu.

### 7.2. Theo dõi khi chưa đủ bằng chứng

Nếu không hiểu caller, chưa có test hoặc không biết một nhánh có phải contract không, đừng refactor lớn chỉ vì threshold. Có thể tạo task điều tra, bổ sung characterization test hoặc quan sát change history.

### 7.3. Refactor khi có nguyên nhân và cách kiểm chứng

Chọn kỹ thuật theo smell đã xác nhận: Extract Method cho đoạn có ý nghĩa riêng, Move Method cho behavior thuộc object khác, Extract Class cho trách nhiệm độc lập, Replace Conditional with Polymorphism khi các biến thể thực sự cần contract chung, hoặc tách adapter để cô lập SDK.

Không chọn kỹ thuật chỉ vì nó làm metric giảm nhanh nhất.

## 8. Đo trước và sau refactoring

Đo lại không chỉ metric mục tiêu mà cả các metric có thể bị ảnh hưởng:

- complexity của method gốc và các method mới;
- tổng complexity trong module;
- dependency count và dependency direction;
- số caller cần thay đổi;
- duplication có tăng ở nơi khác không;
- test stability và thời gian chạy;
- khả năng quan sát behavior qua public contract;
- defect/regression sau khi triển khai.

### 8.1. Tránh chuyển metric sang chỗ khác

Một method 100 dòng được chia thành 10 helper nhưng tổng complexity, coupling và hiểu biết cần thiết không giảm. Dashboard có thể xanh hơn nếu chỉ đo method length, trong khi thiết kế không cải thiện.

### 8.2. Đánh giá khả năng thay đổi

Thử hai kịch bản:

1. Thêm một biến thể nghiệp vụ mới.
2. Thay một chi tiết kỹ thuật như database/provider.

Nếu thay provider vẫn buộc sửa domain policy, dependency chưa được cách ly. Nếu thêm một policy mới phải sửa hàng loạt module không liên quan, có thể còn Shotgun Surgery.

### 8.3. Không đòi metric phải giảm ở mọi lần refactor

Một refactoring có thể tăng số class hoặc dependency injection nhưng làm rõ boundary và testability. Đánh giá mục tiêu cụ thể, không buộc mọi con số phải giảm đồng thời.

## 9. Ví dụ: cùng threshold, ba quyết định

Giả định rule cảnh báo complexity trên 10.

### Trường hợp A — Parser

Parser có complexity 16. Các nhánh khớp grammar được tài liệu hóa, test cho từng production, không có bug gần đây. Một lần thay grammar hiếm khi xảy ra.

**Quyết định:** review cấu trúc và ghi rationale; có thể giữ nguyên. Nếu tách parser theo production làm rõ grammar, đó là lựa chọn thiết kế, không phải nghĩa vụ vì số 16.

### Trường hợp B — Checkout

Checkout có complexity 13, vừa quyết định discount, gọi payment provider, ghi database và gửi email. Lịch sử cho thấy đổi provider thường làm test pricing thất bại.

**Quyết định:** ưu tiên điều tra Divergent Change/Misplaced Behavior. Tách policy và adapter theo owner, giữ workflow, viết test contract trước. Complexity là tín hiệu ban đầu; evidence từ co-change và test difficulty xác nhận vấn đề.

### Trường hợp C — State machine

State machine có complexity 18 vì nhiều trạng thái được quy định. Test transition đầy đủ, mỗi transition có tên và tài liệu. Tuy nhiên một transition mới gần đây bị bỏ sót.

**Quyết định:** xem lại model và coverage của transition. Có thể dùng bảng transition hoặc state model rõ hơn. Không nhất thiết giảm complexity nếu domain thật sự có nhiều trạng thái.

## 10. Tích hợp vào CI mà không biến metric thành trò chơi

Một pipeline cân bằng có thể:

1. Chạy compiler, formatter, linter và static analyzer.
2. So sánh cảnh báo mới với baseline.
3. Hard-fail với lỗi compile và policy security/architecture đã công bố.
4. Đưa maintainability outliers vào report review.
5. Yêu cầu rationale khi chấp nhận cảnh báo mới vượt threshold.
6. Theo dõi xu hướng theo module và owner.
7. Review threshold định kỳ theo false-positive rate và loại code.

Không yêu cầu developer chia nhỏ code chỉ để qua gate. Nếu gate liên tục tạo false positives, sửa cấu hình và tiêu chí thay vì khiến mọi người tìm cách né tool.

## 11. Những cách dùng metric sai

### 11.1. “Vượt ngưỡng thì phải refactor”

Metric không chứng minh smell hoặc lợi ích. Đọc code và xác định nguyên nhân trước.

### 11.2. “Dưới ngưỡng thì an toàn”

Một class ngắn vẫn có thể sai trách nhiệm, dependency hoặc contract. Metric không bao phủ mọi smell.

### 11.3. “Giảm complexity là thành công”

Có thể complexity bị chuyển sang class khác hoặc bị che bằng nhiều tầng forwarding. Đo toàn module và khả năng kiểm chứng.

### 11.4. “Mọi module dùng cùng threshold”

Parser, generated DTO, domain policy, UI và migration có đặc tính khác nhau. Threshold cần context và scope.

### 11.5. “Chỉ số tổng hợp nói hết chất lượng”

Một maintainability score có thể che một lỗi security hoặc một contract quan trọng. Xem từng tín hiệu và hậu quả.

### 11.6. “Refactor nhiều sẽ trả nợ nhanh hơn”

Refactor hàng loạt khi chưa có test và chưa hiểu domain có thể tạo regression. Chọn một vùng nhỏ, bảo vệ behavior và lặp lại.

### 11.7. “Không có defect nghĩa là không có smell”

Có thể chưa có thay đổi đủ lớn để lộ rủi ro. Kết hợp code structure, ownership, caller và testability.

## 12. Checklist quyết định

Trước khi yêu cầu refactor vì metric vượt ngưỡng, hãy hỏi:

- Rule đo điều gì và có đúng source/symbol không?
- Metric là signal, review gate hay hard gate?
- Threshold có baseline và rationale không?
- Code thuộc loại module nào và có thể so sánh với peer phù hợp không?
- Có bằng chứng về nhiều lý do thay đổi, coupling, duplication hoặc test difficulty không?
- Hậu quả khi sai và blast radius là gì?
- Test có bảo vệ contract trước khi refactor không?
- Có cách refactor nhỏ, rollback được và đúng nguyên nhân không?
- Metric nào có thể tăng do thiết kế rõ hơn, ví dụ số class?
- Sau thay đổi, behavior và dependency có tốt hơn không?
- Nếu giữ nguyên, rationale và owner đã được ghi chưa?
- Nếu suppress/exception, scope và thời hạn có rõ không?

Một nhận xét pull request có thể viết:

> **Tín hiệu:** complexity của CheckoutService vượt threshold nội bộ.  
> **Ngữ cảnh:** method vừa xử lý pricing, provider mapping và persistence; lịch sử cho thấy thay provider thường làm test pricing vỡ.  
> **Giả thuyết:** nhiều lý do thay đổi bị đặt chung, gây coupling giữa policy và adapter.  
> **Đề xuất:** bảo vệ contract bằng test, tách pricing policy và payment adapter; giữ workflow tại use case.  
> **Kiểm chứng:** test pricing/decline/persistence, xem dependency direction và đo lại toàn module.  
> **Quyết định:** refactor vì nguyên nhân và rủi ro đã có bằng chứng, không chỉ vì con số vượt ngưỡng.

## Kết luận

Một threshold số học hữu ích để sàng lọc, theo dõi xu hướng và đặt guardrail. Nó không tự định nghĩa code smell, không hiểu đầy đủ domain và không thể chọn refactoring thay con người. Cùng một complexity có thể là parser rõ ràng, workflow trộn trách nhiệm hoặc state machine đúng theo hợp đồng.

Hãy kết hợp **metric, baseline, caller, domain contract, lịch sử thay đổi, defect và test**. Phân biệt hard gate với review signal; ưu tiên theo impact và bằng chứng; giữ nguyên khi có rationale; refactor từng bước khi đã hiểu nguyên nhân và có cách kiểm chứng.

**Thành công không phải là mọi module đều nằm dưới một con số. Thành công là nhóm hiểu rủi ro, đưa ra quyết định có căn cứ và cải thiện khả năng thay đổi mà không phá hành vi đã cam kết.**
