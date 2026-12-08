# Phân biệt tín hiệu đo được với kết luận chất lượng thiết kế

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **số đo (measurement)**, **tín hiệu (signal)**, **giả thuyết chẩn đoán** và **kết luận về thiết kế**.
- Giải thích vì sao một chỉ số như độ phức tạp, số dòng, coupling, coverage, churn hoặc duplication không tự chứng minh một code smell.
- Đọc chỉ số theo bối cảnh: ngôn ngữ, loại module, vai trò của code, lịch sử thay đổi, mức độ quan trọng nghiệp vụ và cách hệ thống được triển khai.
- Kết hợp static analysis, lịch sử Git, test, profiler và review code để kiểm chứng một giả thuyết.
- Phân biệt **ngưỡng cảnh báo của công cụ** với tiêu chuẩn chất lượng đã được nhóm xác nhận.
- Dùng baseline, xu hướng và so sánh các thành phần tương đồng thay vì áp dụng một ngưỡng chung cho mọi class.
- Nhận diện trường hợp số đo cao nhưng thiết kế vẫn hợp lý, và trường hợp số đo thấp nhưng trách nhiệm hoặc dependency đã bị đặt sai.
- Xây dựng một vòng chẩn đoán có thể lặp lại: chọn câu hỏi, thu thập bằng chứng, đọc ngữ cảnh, kiểm tra phản chứng, đưa ra quyết định và đo lại.
- Chọn hành động phù hợp: refactor, bổ sung test, sửa tooling, theo dõi thêm hoặc giữ nguyên thiết kế.
- Trình bày kết luận có mức độ chắc chắn và nêu rõ bằng chứng còn thiếu.

## 1. Vì sao phải tách tín hiệu khỏi kết luận?

Công cụ phân tích mã có thể cho biết một method có độ phức tạp điều khiển cao, một class có nhiều dòng, một module có nhiều dependency hoặc một nhóm file thường thay đổi cùng nhau. Đó là **dữ liệu quan sát được**. Dữ liệu giúp đặt câu hỏi, nhưng không tự trả lời rằng thiết kế có tốt hay không.

Ví dụ:

- Một method có 35 nhánh có thể đang mô hình hóa một bảng quyết định nghiệp vụ được quy định rõ, có test cho từng nhánh và thay đổi hiếm.
- Một method chỉ có 12 dòng vẫn có thể khó hiểu nếu nó đọc trạng thái global, gọi ba dịch vụ bên ngoài và âm thầm thay đổi dữ liệu.
- Một class có 25 dependency có thể là composition root có chủ đích.
- Một class có 4 dependency vẫn có thể vi phạm trách nhiệm nếu nó vừa tính phí, vừa lưu hóa đơn, vừa gửi email.
- Coverage 95% không chứng minh assertion đủ mạnh.
- Coverage 45% không tự chứng minh phần còn lại cần refactor; có thể module chủ yếu là adapter mỏng đã được kiểm tra ở integration boundary.

**Số đo là tín hiệu để điều tra, không phải phán quyết về thiết kế.**

Trong chủ đề Code Smell, ta cần nhận diện rủi ro về trách nhiệm và khả năng bảo trì. Vì vậy, câu hỏi không chỉ là “chỉ số bao nhiêu?” mà còn là:

1. Chỉ số được đo trên phần code nào và bằng cách nào?
2. Chỉ số đó đang phản ánh rủi ro nào?
3. Có bối cảnh nào giải thích giá trị này?
4. Bằng chứng độc lập nào ủng hộ hoặc bác bỏ giả thuyết?
5. Nếu thay đổi thiết kế, rủi ro nào sẽ giảm và chi phí nào sẽ tăng?

### 1.1. Bốn tầng tư duy

| Tầng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Measurement** | Giá trị công cụ thu thập theo định nghĩa cụ thể | Method có cyclomatic complexity bằng 18 |
| **Signal** | Dấu hiệu đáng chú ý khi đọc trong bối cảnh | Method có nhiều nhánh và thường xuyên phát sinh bug |
| **Hypothesis** | Giải thích có thể kiểm chứng | Method đang chứa nhiều quy tắc có lý do thay đổi khác nhau |
| **Conclusion** | Quyết định sau khi xem bằng chứng và phản chứng | Tách policy kiểm tra quyền khỏi bước lưu giao dịch |

Không nhảy từ tầng đầu thẳng đến tầng cuối. Một công cụ báo màu đỏ không đủ để quyết định tách class.

### 1.2. Một kết luận tốt phải có khả năng bị bác bỏ

Giả thuyết: “CheckoutService có quá nhiều trách nhiệm.”

Bằng chứng có thể ủng hộ:

- Các nhóm method xử lý định giá, xác thực địa chỉ, thanh toán và gửi thông báo.
- Những nhóm method thay đổi vì các yêu cầu nghiệp vụ khác nhau.
- Test phải dựng nhiều collaborator không liên quan.
- Một thay đổi định giá thường làm test thanh toán hoặc email thất bại.
- Lịch sử commit cho thấy các nhóm hành vi thay đổi độc lập.

Phản chứng cần xem:

- Service có thực sự là application orchestrator được thiết kế để điều phối use case không?
- Các method có cùng một lý do thay đổi ở cấp use case không?
- Các collaborator đã đóng vai trò boundary rõ ràng chưa?
- Việc tách có tạo thêm tầng forwarding hoặc transaction boundary phức tạp không?

Nếu chỉ có số dòng cao, giả thuyết chưa đủ mạnh.

## 2. Các loại số đo thường gặp

### 2.1. Số đo kích thước

- LOC: số dòng code, thường cần phân biệt dòng trống, comment và dòng thực thi.
- Số method, field, parameter và nested type.
- Kích thước module/package và số file.
- Số dòng thay đổi trong commit.

Số đo kích thước hữu ích để tìm vùng cần đọc, nhưng không phản ánh trực tiếp độ khó hiểu. Một class dài có thể là bảng mapping được sinh tự động; một class ngắn có thể là façade có coupling rất rộng.

### 2.2. Số đo độ phức tạp

- Cyclomatic complexity: số đường đi độc lập theo mô hình điều khiển.
- Cognitive complexity: mức độ khó theo dõi cấu trúc điều khiển và nesting theo định nghĩa công cụ.
- Nesting depth: độ sâu lồng nhau.
- Số nhánh điều kiện, switch case và exception path.

Các số đo này giúp tìm method có nhiều nhánh, nhưng không cho biết các nhánh có cùng trách nhiệm hay không. Một parser hoặc state machine có thể cần nhiều nhánh có cấu trúc rõ.

### 2.3. Số đo coupling và cohesion

- Fan-in: số nơi gọi hoặc phụ thuộc vào một thành phần.
- Fan-out: số dependency mà thành phần sử dụng.
- Afferent coupling: số thành phần phụ thuộc vào module.
- Efferent coupling: số module mà module phụ thuộc vào.
- Dependency cycle: chu trình giữa các module/package.
- Cohesion: mức độ các phần tử trong module cùng phục vụ một trách nhiệm; thường cần đánh giá qua cấu trúc và ngữ nghĩa, không chỉ một con số.

Fan-out cao có thể chỉ ra một class biết quá nhiều collaborator. Nhưng ở composition root, fan-out cao có thể là vai trò tự nhiên. Fan-in cao có thể là dấu hiệu một abstraction ổn định được dùng rộng rãi, hoặc là một điểm thay đổi gây ảnh hưởng lớn.

### 2.4. Số đo duplication

- Dòng hoặc khối code tương đồng.
- Clone theo token hoặc cấu trúc.
- Số bản sao của predicate, công thức hoặc mapping.
- Số nơi tự định nghĩa cùng một rule.

Công cụ clone detection thường tìm sự giống nhau về cú pháp. Nó không biết hai đoạn code có cùng ý nghĩa nghiệp vụ hay không. Hai phép tính có hình thức giống nhau nhưng khác thời điểm hiệu lực hoặc bounded context có thể cần giữ riêng.

### 2.5. Số đo thay đổi và lịch sử

- Churn: số dòng thêm, sửa, xóa trong một khoảng thời gian.
- Change frequency: tần suất file hoặc module thay đổi.
- Co-change: các file thường xuất hiện cùng trong commit.
- Hotspot: vùng vừa thay đổi nhiều vừa có độ phức tạp hoặc rủi ro cao.
- Defect history: lỗi được gắn với file/module qua thời gian.
- Ownership concentration: mức độ thay đổi phụ thuộc vào một số ít người hoặc nhóm.

Lịch sử thay đổi giúp nối cấu trúc với trải nghiệm bảo trì. Tuy nhiên, commit lớn, merge, generated code, rename và thay đổi định dạng có thể làm số liệu sai lệch.

### 2.6. Số đo kiểm thử

- Test count và test discovery count.
- Line/branch coverage.
- Mutation score.
- Test runtime và thời gian feedback.
- Flaky rate.
- Tỷ lệ test cần nhiều fixture hoặc external service.
- Thời gian chẩn đoán failure.

Coverage cao không chứng minh thiết kế tốt; test count cao cũng không chứng minh test có assertion có giá trị. Một test integration chậm có thể là cần thiết để xác nhận transaction hoặc SQL.

### 2.7. Số đo runtime và vận hành

- CPU, memory, allocation và garbage collection.
- Latency, throughput và error rate.
- Số lần gọi dịch vụ ngoài.
- Database query count và thời gian query.
- Lock contention, queue depth và retry.
- Crash, timeout và resource exhaustion.

Các số đo runtime phản ánh hành vi khi chạy. Chúng có thể chỉ ra rủi ro hiệu năng hoặc vận hành, nhưng không tự chứng minh Long Method hay Large Class. Một method dài có thể không nằm trên hot path; một method ngắn có thể phát sinh N+1 query.

## 3. Đọc chỉ số trong bối cảnh

Một giá trị chỉ có ý nghĩa khi biết nó được đo ở đâu, trong điều kiện nào và so với điều gì.

### 3.1. Bối cảnh ngôn ngữ và framework

Cùng một chỉ số có thể khác ý nghĩa giữa:

- Java với nhiều annotation, builder hoặc generated mapper.
- JavaScript/TypeScript với callback và composition function.
- SQL procedure với nhiều nhánh nghiệp vụ.
- UI component có nhiều trạng thái hiển thị.
- Adapter/framework integration có nhiều method override.

Không so sánh trực tiếp class generated với domain service viết tay. Loại code và vai trò của nó phải được phân loại trước.

### 3.2. Bối cảnh trách nhiệm

Một class điều phối có thể có nhiều collaborator nhưng chỉ một lý do thay đổi: thay đổi quy trình use case. Một domain policy có thể ít dependency nhưng chứa nhiều nhánh theo luật nghiệp vụ.

Cần hỏi:

- Class là domain model, application service, adapter, controller hay composition root?
- Nó sở hữu quyết định nào?
- Nó chỉ điều phối hay tự thực hiện nhiều quy tắc?
- Ai có quyền thay đổi hành vi?
- Các phần của class có thay đổi cùng nhau không?

### 3.3. Bối cảnh lịch sử

Một class mới tạo có churn cao trong giai đoạn phát triển ban đầu chưa chắc là hotspot. Một module lâu năm ít thay đổi có thể vẫn chứa rủi ro lớn nếu sắp nhận một yêu cầu mới.

Hãy xem:

- Cửa sổ thời gian có đủ dài không?
- Có release lớn hoặc migration trong giai đoạn đo không?
- File có được sinh tự động hoặc format hàng loạt không?
- Lịch sử Git có giữ rename/copy detection không?
- Các commit có gộp nhiều feature không?

### 3.4. Bối cảnh nghiệp vụ và mức độ rủi ro

Một rule thuế, phân quyền hoặc thanh toán có mức hậu quả cao hơn một formatter nội bộ. Cùng một complexity score có thể cần ưu tiên khác nhau.

Ưu tiên điều tra theo kết hợp:

- Tác động nếu hành vi sai.
- Khả năng xảy ra thay đổi.
- Độ khó phát hiện lỗi.
- Mức độ lan truyền qua dependency.
- Chất lượng test và khả năng rollback.

Không cần refactor một đoạn code ít thay đổi, ít rủi ro chỉ vì nó vượt một ngưỡng mặc định của công cụ.

## 4. Ngưỡng công cụ không phải tiêu chuẩn chất lượng phổ quát

Static analyzer thường có rule và ngưỡng mặc định. Ví dụ, một công cụ có thể cảnh báo method vượt một số dòng hoặc complexity vượt một giá trị cấu hình.

Ngưỡng đó hữu ích để tạo sự nhất quán trong một dự án, nhưng không phải quy luật áp dụng cho mọi ngôn ngữ, module và loại code.

### 4.1. Cách dùng ngưỡng đúng

1. Xem định nghĩa chính xác của metric.
2. Kiểm tra rule có bỏ qua generated code hoặc test fixture không.
3. Đo baseline của repository.
4. Chọn ngưỡng phù hợp với loại module và năng lực nhóm.
5. Dùng ngưỡng để yêu cầu review hoặc điều tra.
6. Theo dõi false positive và điều chỉnh rule.
7. Chỉ nâng mức chặn build khi nhóm hiểu tác động và có quy trình xử lý ngoại lệ.

### 4.2. Không dùng một ngưỡng cho mọi class

Một controller, parser, state machine, domain entity, DTO và test fixture có cấu trúc khác nhau. Một ngưỡng LOC hoặc method count giống nhau có thể tạo cảnh báo sai.

Có thể phân loại rule theo:

- Production code và test code.
- Generated code và handwritten code.
- Domain/application/infrastructure/presentation.
- Critical path và non-critical path.
- Legacy module và module mới.

### 4.3. Baseline và ratchet

Với codebase cũ có nhiều cảnh báo, việc buộc toàn repository đạt ngưỡng mới ngay có thể làm team mất thời gian xử lý noise.

Một cách tiếp cận là **baseline + ratchet**:

- Ghi nhận các vi phạm đang tồn tại.
- Không tạo thêm vi phạm mới trong phần code được sửa.
- Khi một hotspot được refactor, cập nhật baseline.
- Dần dần nâng chất lượng theo vùng có rủi ro cao.
- Không biến baseline thành danh sách miễn trừ vĩnh viễn.

Điều quan trọng là rule có mục tiêu rõ, có owner và được xem lại định kỳ.

## 5. Ví dụ: cùng một complexity score, hai kết luận khác nhau

Giả sử hai method đều có cyclomatic complexity bằng 16.

| Đặc điểm | Method A: parser | Method B: checkout |
| --- | --- | --- |
| Vai trò | Parse một grammar có nhánh rõ | Điều phối báo giá, coupon, quyền và payment |
| Nhánh | Các token/production theo grammar | Nhiều điều kiện nghiệp vụ |
| Thay đổi | Thay khi grammar version đổi | Thay bởi nhiều yêu cầu độc lập |
| Test | Có test theo grammar rule và malformed input | Test dựng nhiều collaborator và nhiều trạng thái |
| Side effect | Không có | Gọi service và cập nhật trạng thái |
| Lịch sử | Ít lỗi, thay đổi tập trung | Churn cao, bug do bỏ sót nhánh |
| Giả thuyết | Complexity có thể phản ánh cấu trúc parser cần thiết | Có thể đang trộn nhiều policy và workflow |
| Hành động | Giữ, cải thiện tên/grammar test nếu cần | Đọc sâu, xác định trách nhiệm và thử tách policy |

Không kết luận Method A tốt chỉ vì ít churn, hoặc Method B xấu chỉ vì churn cao. Các cột chỉ tạo hướng điều tra. Cần đọc code, test và caller trước khi quyết định.

## 6. Kết hợp công cụ thay vì tin một dashboard

Không có một công cụ duy nhất đo được toàn bộ chất lượng thiết kế. Dùng các nguồn bằng chứng bổ sung nhau.

| Nguồn | Nó quan sát tốt | Nó không tự trả lời |
| --- | --- | --- |
| Static analysis | Complexity, duplication, dead code, dependency rule | Rule có đúng ngữ nghĩa nghiệp vụ không? |
| Git history | Churn, co-change, change frequency, authorship | Vì sao file thay đổi và thay đổi có hợp lý không? |
| Test report | Pass/fail, runtime, discovery, coverage | Assertion có đủ mạnh và test có độc lập không? |
| Mutation testing | Một số lỗi giả định có bị test phát hiện không | Tất cả loại lỗi production có được phát hiện không? |
| Profiler/APM | Hot path, latency, allocation, dependency call | Class có cohesion tốt hay không? |
| Architecture test | Dependency direction, cycle, package access | Boundary có đúng với domain không? |
| Code review | Ngữ nghĩa, trách nhiệm, readability, trade-off | Reviewer có đủ bối cảnh hoặc dữ liệu không? |
| Production incident | Tác động và failure mode thực | Một sự cố đơn lẻ có đại diện cho xu hướng không? |

### 6.1. Ví dụ chuỗi bằng chứng

Giả thuyết: InvoiceService có thể là Large Class.

1. Static analysis cho thấy class có 900 dòng và 28 method.
2. Git history cho thấy method PDF, tax và persistence thay đổi trong các PR khác nhau.
3. Test setup cho thấy test tax phải dựng PDF renderer.
4. Dependency graph cho thấy class phụ thuộc database, template engine và tax policy.
5. Code review xác nhận ba nhóm hành vi có lý do thay đổi riêng.
6. Một refactor thử nghiệm tách renderer và policy giúp test tax chạy độc lập, trong khi contract của invoice vẫn giữ nguyên.

Kết hợp này mạnh hơn chỉ số LOC. Nhưng cần kiểm tra transaction, API và caller để tránh tách sai boundary.

## 7. Đọc các chỉ số độ phức tạp

### 7.1. Cyclomatic complexity

Cyclomatic complexity ước lượng số đường đi độc lập trong control flow. Với một method đơn giản, có thể hiểu gần đúng là số nhánh quyết định cộng một; công thức thực tế phụ thuộc cách công cụ xây control-flow graph.

Ví dụ:

~~~java
int shippingFee(boolean express, boolean remoteArea) {
    if (express && remoteArea) {
        return 80_000;
    }
    if (express) {
        return 50_000;
    }
    if (remoteArea) {
        return 30_000;
    }
    return 15_000;
}
~~~

Có nhiều nhánh nhưng quy tắc vẫn có thể rõ nếu domain nhỏ, tên tốt và test bao phủ tổ hợp đầu vào.

Cần kiểm tra:

- Các nhánh có đại diện các khái niệm khác nhau không?
- Có nhiều nhánh lặp cùng quyết định không?
- Có branch interaction làm số trạng thái tăng nhanh không?
- Test có bao phủ boundary và tổ hợp quan trọng không?
- Quy tắc có nên được biểu diễn bằng policy/table hay giữ điều kiện rõ ràng?

Không tách method chỉ để giảm complexity score. Nếu các nhánh thuộc cùng một quyết định, một method có tên rõ có thể dễ đọc hơn nhiều method nhỏ.

### 7.2. Cognitive complexity

Cognitive complexity cố gắng ước lượng mức độ khó theo dõi khi đọc, thường tính đến nesting và cấu trúc điều khiển. Hai method có cùng cyclomatic complexity có thể có cognitive complexity khác nhau.

Ví dụ:

~~~java
if (active) {
    if (verified) {
        if (hasBalance) {
            approve();
        }
    }
}
~~~

Cấu trúc lồng sâu khiến người đọc phải giữ nhiều điều kiện trong đầu. Có thể dùng guard clause nếu nó làm luồng rõ hơn:

~~~java
if (!active) return;
if (!verified) return;
if (!hasBalance) return;

approve();
~~~

Nhưng guard clause không phải lúc nào cũng tốt hơn. Nếu nó làm luồng nghiệp vụ bị phân mảnh hoặc bỏ qua cleanup cần thiết, cần xem control flow thực tế.

### 7.3. Độ sâu lồng nhau và số nhánh

Nesting depth cao có thể là tín hiệu readability. Branch count cao có thể là tín hiệu nhiều trạng thái. Cả hai cần đọc cùng:

- Tên biến và method.
- Điều kiện có cùng abstraction level không.
- Có lặp predicate không.
- Có trạng thái invalid không thể xảy ra không.
- Có thể dùng polymorphism hoặc state machine không.

### 7.4. Khi complexity cao là hợp lý

- Parser và compiler.
- Protocol decoder.
- State machine có tập trạng thái hữu hạn.
- Validation matrix theo tiêu chuẩn.
- Adapter xử lý nhiều biến thể bên ngoài.
- Rule engine có bảng quyết định được kiểm soát.

Trong các trường hợp này, mục tiêu có thể là làm rõ cấu trúc, đặt tên rule, tạo bảng test hoặc sinh test từ đặc tả, thay vì cố làm số nhánh nhỏ đi.

## 8. Đọc coupling, fan-in và fan-out

### 8.1. Fan-out cao

Một service gọi nhiều dependency. Hãy kiểm tra:

- Dependency có thuộc cùng use case không?
- Service chỉ điều phối hay biết chi tiết implementation?
- Có nhóm dependency chỉ được dùng cho một phần trách nhiệm không?
- Có thể tách application service hoặc domain policy không?
- Việc tách có làm transaction và error handling phức tạp hơn không?

Một composition root hoặc orchestrator có thể có fan-out cao một cách hợp lý.

### 8.2. Fan-in cao

Nhiều module phụ thuộc vào một class/module. Điều này có thể cho thấy:

- Một abstraction ổn định và có giá trị.
- Một utility được sử dụng rộng.
- Một module trung tâm trở thành bottleneck thay đổi.
- Một contract public có nhiều consumer cần migration.

Đọc change history và contract stability trước khi kết luận.

### 8.3. Afferent/efferent coupling

Afferent coupling thường phản ánh số thành phần phụ thuộc vào module; efferent coupling phản ánh số dependency bên ngoài module. Các chỉ số này có thể hỗ trợ xem xét stability và boundary.

Nhưng một module có nhiều incoming dependency không tự là sai. Một domain contract ổn định có thể được nhiều consumer sử dụng. Một module có ít dependency vẫn có thể có trách nhiệm sai.

### 8.4. Dependency cycle

Cycle giữa module thường làm khó kiểm soát thay đổi và thứ tự build. Đây là tín hiệu cấu trúc mạnh hơn LOC vì nó thể hiện dependency graph không có hướng rõ.

Cần kiểm tra cycle ở đúng cấp:

- Package cycle có thể xuất hiện dù module build vẫn tách.
- Module cycle có thể làm build/release khó.
- Một số framework có wiring graph nhưng không phải dependency compile-time cycle.
- Test dependency không nên bị nhầm với production dependency.

## 9. Đọc duplication và clone detection

Công cụ clone detection có thể tìm các khối giống nhau. Sau khi tìm được clone, phải xác minh ngữ nghĩa.

### 9.1. Ba loại trùng lặp

- **Trùng lặp cùng rule:** hai nơi cùng thực thi một chính sách, thay đổi phải đồng bộ.
- **Trùng lặp hình thức nhưng khác ngữ nghĩa:** cú pháp giống nhau nhưng khác bounded context, thời điểm hoặc invariant.
- **Trùng lặp có chủ đích:** adapter, serialization hoặc mapping lặp để giữ boundary độc lập.

### 9.2. Ví dụ

Hai module đều có:

~~~java
if (status == ACTIVE && expiresAt.isBefore(today)) {
    // ...
}
~~~

Có thể cùng là một quy tắc eligibility. Nhưng nếu một module xử lý subscription, module kia xử lý license theo hợp đồng khác, cần xem liệu hai khái niệm có cùng semantics và cùng owner không.

### 9.3. Xác minh trước khi Extract

- Hai đoạn có cùng input semantics không?
- Kết quả có cùng ý nghĩa không?
- Chúng thay đổi vì cùng một lý do không?
- Có cùng owner nghiệp vụ không?
- Nếu một bên thay đổi, bên kia có bắt buộc thay đổi không?
- Hợp nhất có tạo dependency không mong muốn không?

Không gộp chỉ vì tool báo clone. Cũng không giữ duplication chỉ vì muốn tránh dependency nếu hai đoạn thực sự là cùng một rule dễ lệch.

## 10. Đọc churn, co-change và hotspot

### 10.1. Churn

Churn thường được tính từ số dòng thêm, sửa và xóa. Một file có churn cao có thể là:

- Feature đang phát triển nhanh.
- Module có nhiều rule thay đổi.
- File generated hoặc format lại.
- File bị rename/move và công cụ không nhận diện.
- Vùng có trách nhiệm trộn khiến nhiều yêu cầu chạm cùng file.

Churn cần được chia theo loại thay đổi và khoảng thời gian.

### 10.2. Co-change

Co-change cho biết các file thường cùng xuất hiện trong một commit hoặc change set. Đây là tín hiệu về sự phụ thuộc trong thực tế phát triển.

Nếu mỗi lần thay đổi chính sách thuế đều chạm checkout, invoice và reporting, có thể có rule bị phân tán. Nhưng nếu mỗi lần đổi public API đều cần sửa producer, consumer và contract test, co-change có thể là hệ quả bình thường của hợp đồng.

### 10.3. Hotspot

Một cách ưu tiên điều tra là kết hợp change frequency với complexity hoặc defect history.

Không có một công thức hotspot duy nhất. Một nhóm có thể dùng ma trận:

| Churn | Complexity/risk | Cách ưu tiên |
| --- | --- | --- |
| Cao | Cao | Ưu tiên đọc sâu và kiểm chứng |
| Cao | Thấp | Kiểm tra feature churn, generated code hoặc thay đổi format |
| Thấp | Cao | Đánh giá rủi ro tiềm ẩn và kế hoạch thay đổi sắp tới |
| Thấp | Thấp | Thường theo dõi, chưa cần refactor chỉ vì metric |

### 10.4. Đừng dùng author count để đánh giá chất lượng cá nhân

Ownership concentration có thể giúp tìm module phụ thuộc vào tri thức của một nhóm nhỏ. Không dùng metric này để xếp hạng developer hoặc quy lỗi cho cá nhân. Nó phản ánh cấu trúc cộng tác và rủi ro tri thức, không phải năng lực.

## 11. Đọc coverage và mutation score

### 11.1. Coverage

Line coverage và branch coverage cho biết phần code được thực thi trong một lần chạy. Chúng không đo trực tiếp chất lượng assertion.

Một test có thể chạy qua cả hai nhánh nhưng không kiểm tra output. Một method có coverage thấp có thể là adapter mỏng được kiểm tra bằng integration test.

Đọc coverage bằng câu hỏi:

- Test có assertion về behavior quan trọng không?
- Nhánh biên nào có hậu quả lớn?
- Test có xác nhận side effect hoặc dữ liệu đã ghi không?
- Coverage được đo ở unit, integration hay toàn bộ suite?
- Có generated code hoặc code không thuộc scope làm sai mẫu số không?

### 11.2. Mutation testing

Mutation testing thay đổi code theo những cách nhỏ có chủ đích, ví dụ đổi điều kiện, toán tử hoặc giá trị. Nếu test không phát hiện, mutant có thể sống sót.

Mutation score phụ thuộc vào:

- Loại mutant được tạo.
- Mutant có thể kích hoạt không.
- Test có assertion phù hợp không.
- Công cụ có loại mutant equivalent không.
- Scope và cấu hình chạy.

Mutation score hữu ích để tìm vùng test yếu, nhưng không chứng minh hệ thống không còn lỗi.

### 11.3. Coverage cao nhưng test yếu

Ví dụ:

~~~java
@Test
void calculatesDiscount() {
    calculator.calculate(order);
}
~~~

Test thực thi code nhưng không kiểm tra kết quả. Coverage tăng mà không có bảo vệ hành vi.

Một assertion có ý nghĩa hơn:

~~~java
@Test
void appliesDiscountForEligibleCustomer() {
    Money result = calculator.calculate(orderForEligibleCustomer());

    assertEquals(Money.vnd(90_000), result);
}
~~~

Cần bổ sung test boundary, non-eligible và rounding theo yêu cầu nghiệp vụ.

## 12. Đọc runtime metrics và profiler

Một dashboard có thể cho thấy một endpoint có latency cao. Điều đó không chứng minh method dài là nguyên nhân.

Điều tra theo thứ tự:

1. Xác định endpoint/use case và phân vị latency (p50, p95, p99).
2. Xem request volume, payload và concurrency.
3. Dùng trace để phân biệt thời gian ở app, database và dependency ngoài.
4. Dùng profiler hoặc flame graph để xác định CPU/allocation hot path.
5. Kiểm tra query count, N+1, lock contention, retry và timeout.
6. Xem code path liên quan và test tái hiện ở mức phù hợp.
7. Chỉ sau đó mới chọn tối ưu thuật toán, query, cache hoặc cấu trúc.

Một method ngắn có thể gọi database 100 lần. Một method dài có thể chạy một vòng lặp tuyến tính rất nhanh. LOC và latency không có quan hệ trực tiếp.

### 12.1. Phân biệt hiệu năng với khả năng bảo trì

Một refactor có thể cải thiện cohesion nhưng không giảm latency. Một tối ưu cache có thể giảm latency nhưng làm tăng complexity và state.

Ghi rõ mục tiêu:

- Giảm latency?
- Giảm số điểm thay đổi?
- Giảm coupling?
- Tăng khả năng kiểm thử?
- Giảm lỗi do rule bị sao chép?

Không dùng một metric để tuyên bố đã cải thiện mục tiêu khác.

## 13. Ví dụ chẩn đoán: dashboard báo InvoiceService là hotspot

Giả sử công cụ cho dữ liệu trong 90 ngày:

| Metric | Giá trị giả định |
| --- | ---: |
| LOC | 780 |
| Method count | 31 |
| Maximum cyclomatic complexity | 22 |
| Fan-out | 14 |
| Change frequency | 27 commit |
| Co-change với tax module | 18 change set |
| Co-change với PDF module | 13 change set |
| Branch coverage | 52% |
| Production defect liên quan | 4 |

Các số này đáng điều tra, nhưng chưa đủ kết luận. Quy trình:

### 13.1. Kiểm tra tính hợp lệ của dữ liệu

- File có generated section không?
- 27 commit có bao gồm merge/format-only không?
- Công cụ có tính nested class và test code không?
- Co-change có nhận diện rename không?
- Defect có thật sự bắt nguồn từ class này hay chỉ được gắn nhãn rộng?

### 13.2. Đọc code theo nhóm trách nhiệm

Phân loại method:

- Tạo invoice.
- Tính thuế.
- Render PDF.
- Lưu dữ liệu.
- Gửi thông báo.
- Điều chỉnh hóa đơn.

Nếu các nhóm này có owner và lý do thay đổi riêng, giả thuyết Large Class mạnh hơn. Nếu class chỉ là application orchestrator gọi các collaborator có trách nhiệm riêng, LOC và fan-out có thể là đặc điểm vai trò.

### 13.3. Đọc test và caller

- Test tax có cần PDF renderer không?
- Test PDF có phải khởi tạo database không?
- Consumer có gọi method nội bộ hoặc truy cập field không?
- Có một transaction boundary bao trùm nhiều hành vi không?
- Khi tách class, có thay đổi transaction hoặc error semantics không?

### 13.4. Kiểm tra phản chứng

Có thể PDF renderer và invoice creation phải cùng cập nhật vì hợp đồng invoice snapshot đổi. Điều đó giải thích một phần co-change. Nếu tax policy thay đổi thường xuyên độc lập với PDF, hai nhóm hành vi có thể cần boundary riêng.

### 13.5. Đưa ra kết luận có mức độ chắc chắn

Ví dụ kết luận hợp lý:

> “Có bằng chứng vừa phải rằng InvoiceService đang tập trung nhiều trách nhiệm: nhóm method thuế, persistence và PDF thay đổi vì các lý do khác nhau; test tax phải dựng renderer. Cần thử tách tax policy trong một nhánh nhỏ và xác minh invoice contract, transaction và test. Chưa đủ bằng chứng để tách toàn bộ PDF workflow.”

Kết luận này hữu ích hơn “LOC 780 nên phải chia class”.

## 14. Dùng static analysis đúng cách

Static analysis có thể giúp phát hiện:

- Complexity cao.
- Dead code và unreachable branch.
- Duplicate blocks.
- Dependency cycle.
- API usage không an toàn.
- Nullability hoặc type inconsistency.
- Security rule violations.
- Coding convention và maintainability warnings.

### 14.1. Cấu hình rule theo mục đích

Một rule tốt nên có:

- Tên và định nghĩa metric.
- Scope áp dụng.
- Mức độ severity.
- Cách xử lý cảnh báo.
- Quy trình exception.
- Người sở hữu rule.
- Cách review lại false positive.

Không bật hàng trăm rule rồi xem số warning là thước đo chất lượng. Nếu nhóm không hiểu hoặc không xử lý warning, dashboard trở thành noise.

### 14.2. Baseline và quality gate

Quality gate có thể:

- Chặn lỗi mới nghiêm trọng.
- Chặn dependency cycle mới.
- Chặn coverage giảm dưới baseline đã thống nhất ở một module quan trọng.
- Yêu cầu review cho method có complexity tăng mạnh.
- Yêu cầu justification cho suppression.

Tránh đặt gate dựa trên một metric tùy tiện. Một ngưỡng cứng có thể khuyến khích chia method vô nghĩa, tăng interface hoặc viết code vòng để làm đẹp dashboard.

### 14.3. Suppression phải có lý do

Nếu một cảnh báo được bỏ qua, ghi:

- Vì sao metric không phản ánh rủi ro trong trường hợp này.
- Phần code nào được miễn.
- Ai chấp nhận trade-off.
- Khi nào cần xem lại.

Không dùng suppression để che warning không được điều tra.

### 14.4. Chọn công cụ theo câu hỏi cần trả lời

Với một dự án Java, có thể ghép các công cụ theo vai trò:

| Công cụ/nhóm công cụ | Số liệu hoặc bằng chứng | Câu hỏi phù hợp |
| --- | --- | --- |
| SonarQube/SonarLint | Rule violation, complexity, duplication, maintainability warning | Vùng code nào cần review theo rule đã cấu hình? |
| PMD, Checkstyle, SpotBugs | Pattern lỗi, convention, một số lỗi tiềm ẩn và cấu trúc | Có vi phạm cụ thể hoặc lỗi tĩnh nào cần xử lý? |
| JaCoCo | Line/branch coverage | Test đã thực thi phần code nào trong scope đo? |
| PIT | Mutation testing | Test có phát hiện được một số thay đổi sai có chủ đích không? |
| ArchUnit | Package/module dependency rule | Hướng phụ thuộc có tuân thủ boundary đã định nghĩa không? |
| Git history | Churn, co-change, change frequency | Những file nào thường thay đổi cùng nhau và trong loại yêu cầu nào? |
| JFR/JDK Mission Control, async-profiler hoặc APM | CPU, allocation, latency, trace và dependency call | Thời gian hoặc tài nguyên thực sự tiêu tốn ở đâu? |

Không cần cài tất cả công cụ. Chọn công cụ từ câu hỏi và quyết định cần hỗ trợ. Ví dụ, nếu nghi ngờ Shotgun Surgery, Git history và đọc các thay đổi đại diện có thể hữu ích hơn việc thêm một profiler. Nếu nghi ngờ endpoint chậm, trace/profiler quan trọng hơn LOC.

### 14.5. Ví dụ thu thập lịch sử thay đổi bằng Git

Các lệnh sau minh họa cách xem thay đổi trong một file hoặc một module; hãy thay đường dẫn bằng đường dẫn trong repository của bạn:

~~~bash
# Các lần thay đổi và số dòng thêm/xóa của một file trong 90 ngày
git log --since="90 days ago" --numstat -- path/to/InvoiceService.java

# Commit và file liên quan đến một module trong khoảng thời gian đó
git log --since="90 days ago" --date=short --format="%h %ad %s" --name-only -- path/to/invoice

# Kiểm tra một file có được rename hay không khi đọc lịch sử
git log --follow --name-status -- path/to/InvoiceService.java
~~~

Các lệnh này trả về dữ liệu thô, chưa phải kết luận về hotspot. Trước khi tổng hợp churn/co-change, loại hoặc đánh dấu merge commit, format-only change, generated file và rename; đọc một số commit đại diện để hiểu lý do thay đổi. Nếu dùng script hoặc dashboard để tính, ghi lại cách lọc và cửa sổ thời gian để lần đo sau có thể so sánh.

### 14.6. Một hồ sơ metric có thể tái lập

Một báo cáo ngắn nên ghi ít nhất:

~~~text
Scope: module invoice, production source only
Revision: <commit SHA>
Window: 90 days ending <date>
Tools: analyzer/version, coverage tool/version, Git version
Rules: complexity profile, generated-code exclusions
Signals: LOC, max complexity, fan-out, churn, co-change, branch coverage
Context: invoice orchestration, tax policy, PDF adapter
Hypothesis: tax calculation and document rendering may have separate owners
Evidence to inspect: callers, test setup, representative commits, transaction boundary
Decision: pending code review; no refactor approved by metrics alone
~~~

Ghi rõ revision và cấu hình giúp tránh so sánh hai lần đo khác scope. Trường Hypothesis là giả thuyết cần kiểm chứng; không ghi nó như một sự thật chỉ vì dashboard hiển thị cảnh báo.

## 15. Từ tín hiệu đến quyết định: ma trận hành động

| Bằng chứng | Kết luận tạm thời | Hành động phù hợp |
| --- | --- | --- |
| LOC cao, churn thấp, test tốt, trách nhiệm rõ | Có thể là code lớn nhưng ổn định | Giữ, theo dõi |
| Complexity cao, branch quan trọng thiếu test | Rủi ro hành vi chưa được bảo vệ | Bổ sung characterization/branch test trước |
| Fan-out cao, dependency cùng use case | Có thể là orchestrator hợp lý | Xem contract và transaction |
| Fan-out cao, dependency thuộc nhiều lý do thay đổi | Có thể vi phạm trách nhiệm | Thử Extract Class/Move Method |
| Clone giống cú pháp nhưng khác domain semantics | Chưa chứng minh duplicate rule | Giữ riêng, ghi rõ semantics |
| Co-change cao do API contract | Fan-out có thể hợp lý | Bảo vệ contract/versioning |
| Co-change cao vì rule copy | Có thể là Shotgun Surgery | Xác định owner và Extract Policy |
| Coverage thấp ở adapter, contract test mạnh | Có thể đủ bằng chứng ở boundary | Xem lại loại test trước khi thêm unit test |
| Coverage cao nhưng mutation sống sót | Assertion có thể yếu | Thêm test phân biệt hành vi |
| Latency cao, profiler cho thấy DB query | Bottleneck ở persistence | Tối ưu query/index/batching |
| Latency cao, CPU hot path trong thuật toán | Bottleneck tính toán | Tối ưu thuật toán và đo lại |
| Static analyzer warning ở generated code | Có thể là false positive | Điều chỉnh scope hoặc suppression có lý do |

Quyết định có thể là refactor, bổ sung test, sửa tooling, tối ưu runtime, theo dõi thêm hoặc giữ nguyên. “Không refactor” cũng là kết luận hợp lệ nếu bằng chứng không cho thấy rủi ro đủ lớn.

## 16. Xây dựng baseline và theo dõi xu hướng

Một metric snapshot chỉ cho biết trạng thái ở một thời điểm. Xu hướng cho biết chất lượng thay đổi ra sao.

### 16.1. Baseline

Ghi lại:

- Commit/version được đo.
- Phiên bản công cụ và cấu hình.
- Scope file/module.
- Loại code bị loại trừ.
- Thời gian đo.
- Giá trị metric và định nghĩa.

Không so sánh hai lần đo nếu tool hoặc scope thay đổi mà không ghi nhận.

### 16.2. Xu hướng

Quan sát:

- Complexity của hotspot tăng hay giảm?
- Churn có tập trung ở một số module?
- Defect có giảm sau refactor?
- Flaky rate có cải thiện?
- Fan-out của một loại thay đổi có giảm?
- Mutation score có cải thiện ở logic quan trọng?

Không chọn cửa sổ thời gian quá ngắn khi dữ liệu ít. Một tuần ít commit không đủ để kết luận module ổn định.

### 16.3. So sánh tương đồng

So sánh module có vai trò tương tự, ví dụ:

- Controller với controller.
- Domain policy với domain policy.
- Adapter với adapter.
- Test fixture với test fixture.

Không so sánh một parser generated với application service rồi kết luận class nào tốt hơn chỉ từ LOC.

### 16.4. Đo lại sau refactoring

Trước khi sửa, ghi metric baseline và giả thuyết cần cải thiện. Sau khi sửa:

- Chạy cùng tool/cấu hình.
- Cùng scope hoặc ghi rõ scope mới.
- Kiểm tra behavior và contract.
- Đo lại metric liên quan.
- Ghi side effect hoặc trade-off mới.
- Không tuyên bố thành công nếu chỉ giảm LOC nhưng tăng dependency cycle hoặc test complexity.

## 17. Những sai lầm thường gặp khi dùng metrics

1. **“Một số đo cao chứng minh code smell.”** Nó chỉ tạo tín hiệu điều tra.
2. **“LOC thấp luôn tốt.”** Code ngắn có thể che giấu side effect hoặc tên mơ hồ.
3. **“Complexity thấp nghĩa là dễ bảo trì.”** Dependency và semantics vẫn có thể phức tạp.
4. **“Mọi class vượt 500 dòng đều phải tách.”** Loại code, trách nhiệm và lịch sử mới quyết định.
5. **“Coverage 100% không có bug.”** Coverage không đánh giá assertion hoặc đặc tả.
6. **“Mutation score là xác suất không có lỗi.”** Nó chỉ phản ánh một tập mutant và test cụ thể.
7. **“Churn cao là developer viết code kém.”** Churn có thể phản ánh feature đang phát triển hoặc migration.
8. **“Co-change cao luôn là Shotgun Surgery.”** Contract change có thể cần nhiều consumer cùng cập nhật.
9. **“Fan-out cao luôn là coupling xấu.”** Composition root và orchestrator có vai trò riêng.
10. **“Fan-in cao luôn tốt.”** Module phổ biến có thể trở thành bottleneck.
11. **“Một dashboard tổng hợp là đủ.”** Cần đọc source code, caller, test và lịch sử.
12. **“Profiler chỉ ra class cần refactor.”** Profiler chỉ ra chi phí runtime; cần phân tích code path.
13. **“Warning đỏ phải sửa ngay.”** Cần severity, impact và false positive.
14. **“Quality gate càng chặt càng tốt.”** Gate noise làm nhóm bỏ qua cảnh báo.
15. **“Suppress warning là gian lận.”** Exception có lý do và thời hạn có thể phù hợp.
16. **“Metric tăng sau refactor nghĩa là refactor thất bại.”** Có thể scope đo thay đổi hoặc abstraction mới làm số liệu khác; cần xem mục tiêu.
17. **“Metric giảm chứng minh thiết kế tốt.”** Có thể chỉ chuyển logic hoặc làm code khó đọc hơn.
18. **“Generated code phải đạt cùng ngưỡng handwritten code.”** Generated code cần scope và tiêu chí riêng.
19. **“Một commit là một thay đổi nghiệp vụ.”** Commit có thể gộp nhiều việc hoặc chỉ format.
20. **“Author count đo bus factor chính xác.”** Nó là tín hiệu tri thức tập trung, cần xác minh ownership thực tế.
21. **“Không có warning nghĩa là không có smell.”** Công cụ chỉ phát hiện những mẫu đã được định nghĩa.
22. **“Tối ưu mọi hotspot là hợp lý.”** Một hotspot ít rủi ro có thể không đáng chi phí refactor.
23. **“Chỉ số chung áp dụng được cho mọi ngôn ngữ.”** Tool và semantics khác nhau.
24. **“Tách method luôn giảm complexity theo nghĩa tốt.”** Chia nhỏ có thể làm luồng điều khiển khó theo dõi hơn.
25. **“Đo nhiều metric sẽ cho kết luận chính xác hơn.”** Nhiều metric không liên quan có thể tạo noise và false confidence.
26. **“Chỉ cần có số liệu là khách quan.”** Định nghĩa, scope và cách diễn giải vẫn chứa lựa chọn của con người.
27. **“Một ngưỡng cảnh báo là mục tiêu cần tối ưu.”** Metric có thể bị game nếu trở thành mục tiêu duy nhất.
28. **“Không refactor là không làm gì.”** Theo dõi có kế hoạch và ghi rõ lý do giữ nguyên cũng là quyết định kỹ thuật.

## 18. Bài tập vận dụng

### Tình huống A — Class dài nhưng ổn định

Một class có 700 dòng, 18 method, ít thay đổi trong hai năm và có contract test bao phủ luồng chính.

Câu hỏi:

1. Những số đo nào mới chỉ là tín hiệu?
2. Cần xem class có bao nhiêu lý do thay đổi?
3. Có nhóm method nào thuộc owner khác nhau không?
4. Lịch sử defect và caller nói lên điều gì?
5. Có thể kết luận giữ nguyên với bằng chứng nào?

### Tình huống B — Method ngắn nhưng nhiều bug

Một method 14 dòng gọi 5 dependency, đọc global config và cập nhật hai bảng dữ liệu.

Câu hỏi:

1. Vì sao LOC thấp không chứng minh method dễ bảo trì?
2. Cần đo/đọc dependency nào?
3. Test nào xác minh transaction và side effect?
4. Có thể tách policy khỏi orchestration không?
5. Rủi ro gì nếu chỉ Extract Method?

### Tình huống C — Co-change cao

Ba module thường cùng thay đổi trong các PR liên quan đến event schema.

Câu hỏi:

1. Đây có thể là fan-out hợp lý không?
2. Cần phân loại commit theo loại thay đổi nào?
3. Có duplicate business rule hay chỉ contract consumer?
4. Versioning và compatibility test nào cần có?
5. Bằng chứng nào mới xác nhận Shotgun Surgery?

### Tình huống D — Coverage cao, mutation thấp

Module có line coverage 96% nhưng mutation score 42%.

Câu hỏi:

1. Những assertion nào có thể đang thiếu?
2. Mutant sống sót có thực sự tương đương không?
3. Test có chạy nhánh nhưng không phân biệt kết quả không?
4. Cần ưu tiên test logic nào theo rủi ro?
5. Không nên suy luận điều gì từ hai con số này?

### Tình huống E — Runtime chậm nhưng complexity thấp

Endpoint có p95 cao, method chính chỉ có complexity 3.

Câu hỏi:

1. Cần xem trace, query count và profiler nào?
2. Có N+1 query, network timeout hoặc lock contention không?
3. Đây có phải code smell hay performance issue?
4. Metric nào xác nhận cải thiện?
5. Có nên tách class chỉ để giảm latency không?

### Tình huống F — Static analysis báo nhiều warning

Một module legacy có 300 warning complexity/duplication; một module mới có 3 warning.

Câu hỏi:

1. Có nên chặn build toàn repository ngay không?
2. Baseline và ratchet giúp gì?
3. Generated code và test fixture cần scope thế nào?
4. Warning nào liên quan hotspot/defect nên ưu tiên?
5. Ai sở hữu rule và suppression?

### Bài tập tổng hợp — Hồ sơ đánh giá bằng chứng

Chọn một class hoặc module giả định và điền:

| Mục | Nội dung cần ghi |
| --- | --- |
| Câu hỏi thiết kế | Rủi ro cụ thể cần điều tra |
| Scope đo | File/module, commit, môi trường |
| Tool và phiên bản | Static analyzer, Git query, test runner, profiler |
| Metric | LOC, complexity, coupling, churn, coverage, runtime... |
| Định nghĩa metric | Công cụ tính giá trị đó như thế nào |
| Baseline | Giá trị trước và thời điểm đo |
| Bối cảnh | Vai trò module, ngôn ngữ, nghiệp vụ, lịch sử |
| Tín hiệu | Điều gì đáng chú ý |
| Giả thuyết | Code smell hoặc rủi ro có thể tồn tại |
| Bằng chứng ủng hộ | Code, caller, test, history, trace |
| Phản chứng | Điều gì có thể giải thích số đo mà không cần refactor |
| Mức chắc chắn | Thấp, vừa hoặc cao; nêu lý do |
| Quyết định | Refactor, test, tooling, optimize, monitor hoặc giữ |
| Mục tiêu đo lại | Metric và behavior nào cần thay đổi |
| Rủi ro trade-off | Coupling, abstraction, transaction, performance |
| Điểm dừng | Điều kiện để đóng chẩn đoán |

Kết luận bằng một trong bốn trạng thái:

- **ĐÃ XÁC NHẬN RỦI RO THIẾT KẾ:** có nhiều bằng chứng độc lập và ngữ cảnh phù hợp.
- **TÍN HIỆU CẦN THEO DÕI:** có dấu hiệu nhưng chưa đủ để thay đổi.
- **SỐ ĐO ĐƯỢC GIẢI THÍCH BỞI BỐI CẢNH:** metric cao/thấp nhưng vai trò và bằng chứng chưa cho thấy rủi ro đáng kể.
- **CHƯA ĐỦ BẰNG CHỨNG:** cần một phép đo hoặc kiểm tra tiếp theo.

Nêu một dữ kiện có thể khiến bạn đổi kết luận. Nếu không thể nói điều gì sẽ bác bỏ giả thuyết, có thể bạn đang biến metric thành niềm tin.

## Ghi nhớ

**Metrics giúp thu hẹp nơi cần điều tra; chúng không thay thế việc hiểu trách nhiệm, ngữ nghĩa và lịch sử của code.** Hãy biết metric được định nghĩa ra sao, đo đúng scope, so sánh với baseline và thành phần tương đồng. Sau đó kết hợp source code, caller, test, Git history và runtime trace để tìm bằng chứng ủng hộ lẫn phản chứng. Một số đo cao có thể hợp lý theo vai trò; một số đo thấp vẫn có thể che giấu coupling hoặc trách nhiệm sai. Chỉ chọn refactoring khi giả thuyết đã được kiểm chứng và lợi ích dự kiến rõ. **Đừng tối ưu dashboard; hãy giảm rủi ro bảo trì mà số đo đang giúp bạn nhìn thấy.**
