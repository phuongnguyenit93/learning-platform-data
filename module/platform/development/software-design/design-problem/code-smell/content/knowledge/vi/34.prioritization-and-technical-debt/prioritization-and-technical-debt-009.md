# Theo dõi hiệu quả qua công việc thay đổi thực tế sau khi xử lý

Một nhóm vừa refactor module tính phí giao hàng vì cùng một quy tắc miễn phí vận chuyển bị sao chép trong ba luồng checkout. Số class giảm, cấu trúc thư mục gọn hơn và báo cáo static analysis đẹp hơn. Nhưng sau hai tháng, khi thêm một vùng giao hàng mới, kỹ sư vẫn phải tìm ở nhiều nơi, sửa nhiều nhánh và nhờ một người hiểu hệ thống cũ giải thích thứ tự tính phí. Refactor có thay đổi hình thức code, nhưng chưa chứng minh được rằng công việc bảo trì đã dễ hơn.

Một nhóm khác ghi nhận từng yêu cầu thay đổi trước và sau refactor. Họ so sánh thời gian hoàn thành các yêu cầu cùng loại, số module phải hiểu/sửa, số vòng review, lỗi hồi quy và công việc sửa lại. Sau một số thay đổi thực tế, họ thấy việc thêm vùng giao hàng đã tập trung vào một policy, test xác nhận rõ hơn và ít phát sinh sửa bù. Nhóm có bằng chứng để quyết định nên tiếp tục đầu tư hay dừng lại.

Bài **“Theo dõi hiệu quả qua công việc thay đổi thực tế sau khi xử lý”** thuộc chương **Ưu tiên và nợ kỹ thuật**, mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp.

**Sau bài học**, người học có thể lập baseline trước refactor; theo dõi các thay đổi thật sau refactor; chọn chỉ số phản ánh effort, change surface, rework và regression; so sánh các yêu cầu tương đương; nhận biết yếu tố gây nhiễu; và dùng kết quả để quyết định tiếp tục, điều chỉnh hay dừng đầu tư vào một khoản nợ kỹ thuật.

## 1. Vì sao cần đo công việc thay đổi thực tế?

Refactoring nhằm làm cho thay đổi tiếp theo an toàn và ít tốn công hơn. Vì thế, câu hỏi quan trọng không phải là “sau refactor có ít dòng hơn không?” mà là:

- Khi yêu cầu mới xuất hiện, kỹ sư mất bao lâu để hiểu và hoàn thành?
- Phải đọc, sửa hoặc kiểm tra bao nhiêu phần của hệ thống?
- Có bao nhiêu người hoặc nhóm phải tham gia để giải thích và review?
- Có phải sửa lại vì bỏ sót caller, rule hoặc side effect không?
- Thay đổi có gây lỗi hồi quy, rollback, hotfix hoặc incident không?
- Công việc tiếp theo có tập trung ở đúng nơi sở hữu trách nhiệm không?

Một refactor có giá trị khi **giảm chi phí và rủi ro của các thay đổi có khả năng xảy ra**, trong khi vẫn giữ đúng hành vi. Không nhất thiết mọi thay đổi đều nhanh hơn: một thay đổi hiếm gặp có thể cần nhiều bước hơn vì policy được kiểm tra chặt chẽ hơn. Cần nhìn cả lợi ích và chi phí bảo đảm chất lượng.

### Không dùng hình thức code làm đại diện cho kết quả

Các tín hiệu sau có thể hữu ích khi điều tra nhưng không tự chứng minh maintainability tốt hơn:

- Số dòng code giảm.
- Số class hoặc method tăng/giảm.
- Số file thay đổi trong commit refactor.
- Điểm complexity của một method.
- Số test tăng.
- Số ticket đóng trong sprint.

Ví dụ, tách một class 800 dòng thành 20 class nhỏ có thể làm từng file ngắn hơn nhưng tăng số dependency, wiring và vị trí phải đọc. Thêm test có thể tăng số lượng nhưng không kiểm tra đúng hành vi rủi ro. Hãy đo **công việc của người thực hiện thay đổi**, không chỉ đo hình dạng của sản phẩm.

## 2. Đơn vị đo: một yêu cầu thay đổi có thể quan sát được

Để so sánh trước và sau, hãy xác định một đơn vị công việc có đầu vào và kết quả rõ. Ví dụ:

- Thêm một vùng giao hàng mới.
- Điều chỉnh ngưỡng miễn phí vận chuyển.
- Thay đổi mức giảm giá của một hạng khách.
- Bổ sung trạng thái đơn hàng.
- Thay đổi cách tính thuế cho một loại giao dịch.
- Thêm một provider thanh toán.
- Sửa lỗi do một rule bị áp dụng không đồng nhất.

Mỗi đơn vị nên liên kết được với issue/ticket, pull request, commit, test run và incident/hotfix nếu có. Không nên gom một đợt nâng cấp lớn nhiều mục tiêu thành một quan sát duy nhất, vì sẽ không biết phần nào tạo ra thay đổi.

### Xác định thời điểm bắt đầu và kết thúc

Một định nghĩa thực dụng:

- **Bắt đầu:** thời điểm kỹ sư bắt đầu điều tra hoặc thực hiện thay đổi, được ghi trong issue/engineering log.
- **Kết thúc:** thay đổi được merge và các kiểm tra bắt buộc đã đạt.
- **Thời gian lịch (elapsed time):** thời gian từ bắt đầu đến kết thúc, tính cả chờ review/CI.
- **Thời gian chủ động (active effort):** thời gian thực sự dành cho đọc hiểu, code, test, review và sửa lỗi.
- **Thời gian chờ (waiting time):** thời gian đợi reviewer, pipeline, quyết định nghiệp vụ hoặc dependency bên ngoài.

Ba loại thời gian trả lời ba câu hỏi khác nhau. Elapsed time phản ánh tốc độ đưa thay đổi vào codebase; active effort phản ánh công sức kỹ thuật; waiting time giúp tìm nghẽn trong quy trình. Không trộn chúng thành một số duy nhất.

## 3. Lập baseline trước khi refactor

Baseline là bức ảnh có phương pháp về cách công việc diễn ra trước thay đổi kiến trúc. Nếu chỉ bắt đầu đo sau refactor, ta không biết kết quả tốt hay xấu hơn so với điều gì.

### 3.1. Chọn phạm vi có liên quan

Ví dụ muốn đánh giá refactor module shipping policy, hãy chọn các yêu cầu thực sự cần thay đổi quy tắc vận chuyển. Không đưa mọi ticket checkout, logging, giao diện và database migration vào cùng một nhóm chỉ vì chúng nằm trong một repository.

Ghi rõ:

- Module hoặc capability được xử lý.
- Code smell và rủi ro đã quan sát.
- Loại thay đổi dự kiến xảy ra.
- Nhóm kỹ sư và các dependency liên quan.
- Thời gian baseline được thu thập.
- Tiêu chí để một yêu cầu được tính là tương đương.

### 3.2. Thu thập các thay đổi đã hoàn thành

Lấy một số thay đổi gần đây có cùng loại công việc. Với mỗi thay đổi, ghi lại:

| Trường dữ liệu | Ý nghĩa |
| --- | --- |
| Change ID | Mã issue hoặc PR. |
| Change type | Ví dụ thêm policy, sửa rule, thêm caller, thay adapter. |
| Complexity/context | Phạm vi, số rule, dependency ngoài, mức độ chưa rõ. |
| Start/end | Thời điểm bắt đầu và merge. |
| Active effort | Thời gian kỹ sư thực sự làm việc, nếu có thể ghi nhận. |
| Change surface | Module, boundary hoặc policy phải hiểu/sửa/kiểm tra. |
| Review | Số vòng phản hồi có nội dung cần sửa, không tính mọi comment nhỏ. |
| Rework | Công việc phát sinh do bỏ sót hoặc hiểu sai yêu cầu. |
| Regression | Lỗi được phát hiện sau khi merge và có liên hệ với thay đổi. |
| Evidence | PR, test, incident, follow-up ticket hoặc ghi chú review. |

Nếu lịch sử không có dữ liệu active effort, đừng suy ra nó từ số commit. Có thể bắt đầu ghi từ bây giờ, và dùng elapsed time với định nghĩa rõ cho giai đoạn lịch sử.

### 3.3. Baseline không phải một ticket đặc biệt

Một thay đổi khẩn cấp, một migration lớn hoặc một kỹ sư mới vào dự án có thể làm số đo lệch mạnh. Hãy xem nhiều quan sát và ghi chú những trường hợp đặc biệt. Median thường hữu ích hơn mean khi phân phối có một vài ticket rất dài; vẫn cần giữ cả khoảng min/max hoặc percentile để không che các trường hợp đuôi dài.

## 4. Những chỉ số nên theo dõi

Không cần thu thập mọi chỉ số. Chọn một tập nhỏ gắn với vấn đề mà refactor muốn giải quyết.

| Chỉ số | Cách hiểu | Điều cần cẩn trọng |
| --- | --- | --- |
| **Time to change** | Thời gian từ lúc bắt đầu xử lý yêu cầu đến khi merge. | Tách elapsed, active và waiting time. |
| **Active engineering effort** | Công sức đọc hiểu, code, test và sửa. | Ghi theo cách nhất quán; không giả vờ chính xác nếu chỉ ước lượng. |
| **Change surface** | Số module/boundary có liên quan phải hiểu, sửa hoặc xác minh. | Không đếm file máy móc; một file có thể chứa nhiều trách nhiệm. |
| **Review rounds** | Số vòng phản hồi yêu cầu thay đổi thiết kế/code/test. | Comment về format hoặc câu chữ không tương đương rework. |
| **Rework effort** | Công sức làm lại do bỏ sót, sai giả định hoặc không hiểu tác động. | Phân biệt rework với yêu cầu mới được bổ sung hợp lệ. |
| **Change failure rate** | Tỷ lệ thay đổi gây rollback, hotfix hoặc incident cần khắc phục. | Cần định nghĩa cửa sổ quan sát và quan hệ nhân quả. |
| **Escaped defects** | Lỗi liên quan đến thay đổi được phát hiện sau merge hoặc bởi người dùng. | Mức phát hiện phụ thuộc độ phủ monitoring/test. |
| **Follow-up fixes** | Số PR/ticket sửa bù cho cùng một thay đổi. | Có thể là phát hiện mới hoặc scope mới; cần phân loại. |
| **Co-change spread** | Các module thường phải cùng thay đổi khi xử lý một loại yêu cầu. | Co-change là tín hiệu, không tự chứng minh ranh giới sai. |
| **Onboarding/explanation effort** | Thời gian cần người khác giải thích hoặc hỗ trợ để hoàn tất thay đổi. | Ghi nhận định tính, tránh biến thành đánh giá cá nhân. |

### 4.1. Time to change

Đo thời gian hoàn thành một thay đổi thực tế, không dùng story points thay cho thời gian. Story points là công cụ lập kế hoạch nội bộ, cách chấm khác nhau giữa nhóm và không phải đơn vị đo công sức phổ quát.

Có thể báo cáo:
- Median elapsed days.
- Median active hours.
- Median waiting hours.
- P75 elapsed time để thấy nhóm yêu cầu chậm hơn.

### 4.2. Change surface

Đừng chỉ đếm số file chạm đến. Một PR có thể thay đổi 15 file generated hoặc snapshot nhưng chỉ có một quyết định nghiệp vụ. Một PR khác sửa hai file nhưng phải hiểu ba policy và bốn caller.

Hãy ghi hai loại:

1. **Implementation surface:** module/boundary thực sự cần sửa.
2. **Understanding/verification surface:** module, caller, rule và side effect cần đọc hoặc kiểm tra để tự tin thay đổi.

Ví dụ, sau khi gom quy tắc vào ShippingPolicy, một yêu cầu thêm vùng mới có thể chỉ sửa policy config và test. Các caller vẫn cần được xác minh, nhưng không phải tự triển khai lại rule.

### 4.3. Rework

Rework là phần công việc phát sinh để sửa một thay đổi đã được coi là hoàn thành do thiếu sót trong hiểu biết, implementation, test hoặc review. Ví dụ:

- Bổ sung caller bị bỏ quên.
- Sửa một rule khác với rule đã thay ở luồng checkout thứ hai.
- Khắc phục regression vì thay đổi thứ tự tính phí.
- Bổ sung migration hoặc compatibility mà PR ban đầu không xét đến.

Không tính mọi thay đổi tiếp theo là rework. Nếu product owner thêm yêu cầu mới sau khi PR đã hoàn tất, đó là scope mới; nếu PR ban đầu hiểu sai acceptance criteria, đó có thể là rework.

### 4.4. Change failure và escaped defects

Một thay đổi có thể merge nhanh nhưng tạo hotfix hoặc incident sau đó. Theo dõi các sự cố liên quan trong một cửa sổ thời gian nhất quán, ví dụ 14 hoặc 30 ngày tùy tốc độ phát hiện của sản phẩm. Đây là lựa chọn đo lường của nhóm, không phải chuẩn bắt buộc.

Định nghĩa rõ:
- Điều gì được tính là failure: rollback, hotfix khẩn cấp, incident hay lỗi production cần sửa?
- Làm sao liên kết incident với PR/change?
- Một incident do nhiều thay đổi thì phân bổ thế nào?
- Lỗi được phát hiện trước production có tính vào escaped defect không?

## 5. So sánh trước và sau bằng các thay đổi tương đương

Đây là bước quan trọng nhất. Nếu baseline gồm những ticket đơn giản nhưng giai đoạn sau gồm migration lớn, so sánh trực tiếp sẽ dẫn đến kết luận sai.

### 5.1. Ghép nhóm theo loại thay đổi

Ví dụ so sánh:

| Nhóm thay đổi | Trước refactor | Sau refactor |
| --- | --- | --- |
| Thêm vùng giao hàng | Các ticket thêm zone/fee rule | Các ticket thêm zone/fee rule |
| Điều chỉnh ngưỡng miễn phí | Các ticket đổi threshold | Các ticket đổi threshold |
| Thêm caller mới | Các ticket tích hợp một use case mới | Các ticket tích hợp một use case mới |
| Sửa lỗi rule không đồng nhất | Các ticket sửa nhiều luồng tính phí | Các ticket sửa nhiều luồng tính phí |

Không so ticket thêm một hằng số với ticket thay đổi contract của payment provider.

### 5.2. Ghép theo độ phức tạp và bối cảnh

Ngoài loại công việc, ghi nhận:
- Số rule và trường hợp biên.
- Số hệ thống bên ngoài cần tích hợp.
- Có thay đổi schema/API/event contract không.
- Mức độ rõ của acceptance criteria.
- Kinh nghiệm của người thực hiện với module.
- Có thay đổi framework, CI hoặc quy trình review trong cùng giai đoạn không.

Không cần tạo một mô hình thống kê phức tạp cho mọi nhóm. Mục tiêu là tránh so sánh hai việc khác nhau rồi quy toàn bộ chênh lệch cho refactor.

### 5.3. Nếu không có nhóm tương đương

Hãy ghi rõ giới hạn và dùng nhiều loại bằng chứng:
- Thay đổi thực tế mới.
- Test và change surface.
- Review từ người thực hiện.
- Lịch sử bug và follow-up.
- Quan sát từ các nhóm consumer.

Có thể dùng một pilot trên một capability nhỏ để thu thập baseline trước khi mở rộng. Đừng dựng một con số “trước refactor” từ trí nhớ nếu không có dữ liệu.

## 6. Ví dụ tính toán: module ShippingPolicy

Giả sử trước refactor, quy tắc miễn phí vận chuyển và biểu phí theo vùng được lặp trong ba luồng checkout. Nhóm trích policy chung, thêm test contract và cập nhật các caller.

Bảng dưới đây là **dữ liệu giả định để minh họa cách đọc kết quả**, không phải dữ liệu đo từ repository thực tế. Nhóm ghép năm yêu cầu cùng loại: thêm hoặc điều chỉnh rule vận chuyển có phạm vi tương đương.

| Change ID | Trước: elapsed days | Sau: elapsed days | Trước: review rounds | Sau: review rounds |
| --- | ---: | ---: | ---: | ---: |
| SH-01 | 4 | 3 | 3 | 2 |
| SH-02 | 5 | 3 | 2 | 1 |
| SH-03 | 7 | 4 | 4 | 2 |
| SH-04 | 6 | 4 | 3 | 2 |
| SH-05 | 9 | 5 | 3 | 1 |

Median trước:
- Elapsed days: median của 4, 5, 6, 7, 9 là **6 ngày**.
- Review rounds: median của 2, 3, 3, 3, 4 là **3 vòng**.

Median sau:
- Elapsed days: median của 3, 3, 4, 4, 5 là **4 ngày**.
- Review rounds: median của 1, 1, 2, 2, 2 là **2 vòng**.

Trong ví dụ giả định này, median elapsed giảm từ 6 xuống 4 ngày, tương đương giảm khoảng một phần ba; median review rounds giảm từ 3 xuống 2. Điều này là tín hiệu tốt, nhưng chưa chứng minh refactor là nguyên nhân duy nhất. Cần xem change surface, active effort, regression và các yếu tố bối cảnh trước khi quyết định.

### 6.1. Đừng dừng ở thời gian

Giả sử nhóm cũng ghi nhận:

| Chỉ số | Trước | Sau | Cách diễn giải |
| --- | ---: | ---: | --- |
| Median modules cần sửa | 3 | 1 | Rule tập trung hơn. |
| Median modules cần xác minh | 5 | 3 | Consumer vẫn được kiểm tra nhưng phạm vi hiểu biết giảm. |
| Follow-up fix liên quan | 4 | 1 | Ít sửa bù hơn trong mẫu quan sát. |
| Regression liên quan | 2 | 1 | Có tín hiệu cải thiện, nhưng mẫu quá nhỏ để kết luận chắc. |
| Median active effort | 10 giờ | 8 giờ | Công sức chủ động giảm trong mẫu. |

Số liệu nhỏ này phù hợp để tạo giả thuyết và quyết định tiếp tục quan sát, không phù hợp để tuyên bố một mức cải thiện ổn định cho mọi thay đổi vận chuyển.

## 7. Ví dụ tính change failure rate và rework rate

Giả sử trong một giai đoạn, nhóm hoàn thành 20 thay đổi thuộc cùng capability. Có 3 thay đổi cần rollback hoặc hotfix do regression liên quan. Change failure rate của mẫu là:

\[
\text{Change failure rate} = \frac{3}{20} \times 100\% = 15\%
\]

Sau refactor, nhóm quan sát 18 thay đổi tương đương, có 1 thay đổi gây hotfix:

\[
\text{Change failure rate} = \frac{1}{18} \times 100\% \approx 5.6\%
\]

Đây là tỷ lệ mô tả trong hai mẫu. Trước khi quy kết cải thiện, hãy kiểm tra:
- Cửa sổ quan sát có giống nhau không?
- Mức độ rủi ro của thay đổi có tương đương không?
- Có thay đổi monitoring, test coverage hoặc release process không?
- Có sự cố nào được phát hiện nhưng không liên kết với PR?
- Có thay đổi nào bị loại khỏi mẫu không?

Rework rate có thể định nghĩa theo hai cách:
- Tỷ lệ change có ít nhất một follow-up fix do thiếu sót của change ban đầu.
- Tổng active effort rework chia cho tổng active effort của tất cả changes.

Chọn một định nghĩa và giữ ổn định. Không thay đổi công thức giữa các giai đoạn chỉ để kết quả trông tốt hơn.

## 8. Ghi nhận change surface bằng bản đồ trách nhiệm

Khi đo code smell, số file chạm đến thường không đủ. Hãy vẽ bản đồ những trách nhiệm và consumer liên quan đến một yêu cầu.

Ví dụ trước refactor:

~~~mermaid
flowchart TD
    A["Yêu cầu: thêm vùng mới"] --> B["Checkout API"]
    A --> C["Mobile checkout"]
    A --> D["Renewal job"]
    B --> E["Rule miễn phí riêng"]
    C --> F["Rule miễn phí riêng"]
    D --> G["Rule miễn phí riêng"]
    E --> H["Test checkout"]
    F --> I["Test mobile"]
    G --> J["Test renewal"]
~~~

Sau refactor:

~~~mermaid
flowchart TD
    A["Yêu cầu: thêm vùng mới"] --> B["ShippingPolicy"]
    B --> C["Checkout API"]
    B --> D["Mobile checkout"]
    B --> E["Renewal job"]
    B --> F["Policy contract tests"]
    C --> G["Integration tests"]
    D --> H["Integration tests"]
    E --> I["Integration tests"]
~~~

Sơ đồ chỉ minh họa sự thay đổi trong quyền sở hữu. Một caller vẫn cần integration test; việc dùng chung policy không có nghĩa bỏ qua xác minh từng workflow. Điểm cần đo là số nơi phải **triển khai lại quyết định**, số nơi cần hiểu nội bộ policy và số contract phải kiểm tra.

### Phân biệt ba phạm vi

- **Change surface:** nơi thực sự cần sửa.
- **Verification surface:** nơi cần test hoặc review vì có thể bị ảnh hưởng.
- **Knowledge surface:** nơi người thực hiện cần đọc để hiểu quyết định.

Refactor tốt có thể giảm change surface và knowledge surface nhưng vẫn giữ verification surface đủ rộng. Nếu số file sửa giảm nhưng số lỗi production tăng, không thể gọi đó là cải thiện.

## 9. Liên kết chỉ số với code smell

Không phải smell nào cũng cần cùng một bộ đo. Chọn chỉ số theo cơ chế gây tốn công.

| Code smell | Rủi ro trong công việc thay đổi | Bằng chứng nên theo dõi |
| --- | --- | --- |
| **Long Method** | Một yêu cầu nhỏ buộc đọc nhiều nhánh, dễ bỏ sót side effect. | Active effort hiểu method, review rounds, branch-related regressions, test setup. |
| **Large Class** | Nhiều lý do thay đổi tập trung trong một nơi, xung đột và review khó. | Change type diversity, co-change, ownership spread, regression/follow-up. |
| **Duplicate Code** | Một rule phải sửa ở nhiều nơi, dễ cập nhật thiếu hoặc không đồng nhất. | Số implementation phải sửa, follow-up fix, số caller lệch hành vi. |
| **Feature Envy** | Thay đổi một hành vi cần đọc/sửa dữ liệu của object khác, coupling tăng. | Dependency/call surface, module chạm tới, review explanation, co-change. |
| **Shotgun Surgery** | Một yêu cầu nhỏ buộc sửa nhiều module và nhiều PR. | Change surface, số PR/module liên quan, elapsed/active effort, missed updates. |

Các cột chỉ là gợi ý. Ví dụ, một Large Class có thể không gây tốn công nếu nó ổn định và có owner rõ; một class nhỏ có thể gây Shotgun Surgery nếu policy bị chia rải rác.

## 10. Thiết kế bảng ghi nhận cho mỗi thay đổi

Một change record có thể chứa:

~~~yaml
change_id: SH-021
capability: shipping-policy
change_type: add_delivery_zone
phase: after_refactor
scope:
  rules_changed: 1
  external_dependencies: 0
  contract_changes: false
timing:
  started_at: "2026-04-03T09:00:00Z"
  merged_at: "2026-04-04T15:00:00Z"
  active_effort_hours: 5.5
  waiting_hours: 18
surface:
  modules_changed:
    - shipping-policy
  modules_verified:
    - shipping-policy
    - checkout-api
    - mobile-checkout
    - renewal-worker
review:
  substantive_rounds: 2
rework:
  follow_up_fixes: 0
  effort_hours: 0
quality:
  escaped_defects: 0
  rollback_or_hotfix: false
evidence:
  issue: SH-021
  pull_request: PR-1842
  test_run: CI-9921
notes:
  - "Rule added to shared policy configuration"
  - "Consumer integration tests passed"
~~~

Đây là schema minh họa. Thời gian, ID và số liệu là giả định; không phải sự kiện thực. Có thể lưu trong issue tracker, spreadsheet hoặc data warehouse miễn là nhóm có thể truy lại nguồn.

### Tránh tạo gánh nặng nhập liệu

Không yêu cầu kỹ sư điền hàng chục trường cho mọi PR. Tự động thu thập các dữ liệu sẵn có như:
- Issue ID và PR ID.
- Thời điểm tạo, review, merge.
- Số file/module thay đổi.
- CI result.
- Linked rollback/hotfix/incident.

Chỉ bổ sung thủ công những điều công cụ không biết: loại thay đổi, mức độ phức tạp, active effort nếu nhóm chọn đo, rework do nguyên nhân gì và module nào cần hiểu. Bắt đầu với vài trường đủ để trả lời câu hỏi, rồi mở rộng khi có nhu cầu.

## 11. Tính toán metric bằng dữ liệu nhất quán

Một bảng tổng hợp nhỏ có thể tính median và tỷ lệ. Ví dụ TypeScript dưới đây minh họa cách xử lý các change record đã được chuẩn hóa:

~~~ts
type ChangeRecord = Readonly<{
  elapsedDays: number;
  activeHours: number;
  reviewRounds: number;
  followUpFixes: number;
  changeFailed: boolean;
}>;

function median(values: readonly number[]): number | null {
  if (values.length === 0) return null;

  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);

  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function summarize(records: readonly ChangeRecord[]) {
  if (records.length === 0) {
    return null;
  }

  const failures = records.filter((item) => item.changeFailed).length;
  const followUps = records.reduce(
    (sum, item) => sum + item.followUpFixes,
    0
  );

  return {
    sampleSize: records.length,
    medianElapsedDays: median(records.map((item) => item.elapsedDays)),
    medianActiveHours: median(records.map((item) => item.activeHours)),
    medianReviewRounds: median(records.map((item) => item.reviewRounds)),
    followUpFixes: followUps,
    changeFailureRate: failures / records.length,
  };
}
~~~

Hàm chỉ tổng hợp số liệu. Nó không tự bảo đảm hai nhóm tương đương, không xác định nguyên nhân incident và không thay thế review dữ liệu. Trước khi so sánh, phải lọc theo capability, loại change, độ phức tạp và giai đoạn.

### Quy tắc dữ liệu

- Không trộn giờ với ngày.
- Không thay null bằng 0 nếu dữ liệu chưa được ghi.
- Không tính ticket chưa hoàn tất như một change đã merge.
- Không tính một incident hai lần vì liên kết nhiều PR.
- Giữ sample size và khoảng thời gian cùng kết quả.
- Lưu định nghĩa metric để mọi người tính giống nhau.

## 12. Những yếu tố gây nhiễu khi đánh giá hiệu quả

Thời gian thay đổi có thể giảm vì refactor, nhưng cũng có thể giảm vì:
- Kỹ sư thực hiện đã quen module hơn.
- Acceptance criteria rõ hơn.
- Reviewer phản hồi nhanh hơn.
- CI nhanh hơn hoặc test suite được tối ưu.
- Số lượng dependency ngoài giảm.
- Thay đổi được chia nhỏ hơn.
- Nhóm có thêm công cụ hoặc tài liệu tốt hơn.

Ngược lại, thời gian có thể tăng dù refactor hữu ích vì:
- Giai đoạn sau có nhiều yêu cầu phức tạp hơn.
- Nhóm bổ sung test cho các trường hợp trước đây không được kiểm tra.
- Policy mới cần migration hoặc compatibility.
- Một sự cố production làm gián đoạn công việc.
- Người thực hiện mới tiếp nhận module.

### Cách xử lý yếu tố gây nhiễu

1. Ghi chú thay đổi về team, tooling, CI và quy trình.
2. Ghép các change cùng loại và độ phức tạp gần nhau.
3. Báo cáo active effort riêng với waiting time.
4. Giữ lại outlier và giải thích, không xóa chỉ vì làm xấu số liệu.
5. So sánh nhiều giai đoạn nếu tần suất thay đổi thấp.
6. Kết hợp số liệu với review và incident evidence.
7. Dùng ngôn ngữ thận trọng: “cùng xuất hiện với”, “gợi ý”, “chưa đủ dữ liệu để kết luận”.

Nếu có thể, triển khai thay đổi theo từng capability và quan sát nhóm tương tự chưa refactor như một đối chứng. Nhưng không trì hoãn sửa lỗi nghiêm trọng chỉ để tạo thí nghiệm.

## 13. Đọc kết quả như một ma trận, không phải một điểm tổng

Ví dụ sau refactor:

| Quan sát | Ý nghĩa có thể có | Hành động tiếp theo |
| --- | --- | --- |
| Thời gian giảm, rework giảm, regression không tăng | Bằng chứng thuận lợi cho hiệu quả. | Tiếp tục quan sát thêm các change tương tự. |
| Thời gian giảm nhưng regression tăng | Có thể đã tối ưu tốc độ bằng cách giảm kiểm tra. | Xem lại test, verification surface và quality gate. |
| Thời gian tăng nhưng rework giảm rõ | Có thể đang đầu tư kiểm tra kỹ hơn và tránh sửa bù. | Tách active/waiting time, theo dõi lợi ích dài hạn. |
| Số module sửa giảm nhưng số module cần xác minh không đổi | Ownership có thể tốt hơn, nhưng consumer vẫn cần kiểm thử. | Giữ integration tests, không thu hẹp kiểm tra máy móc. |
| Review rounds giảm nhưng active effort tăng | Có thể review tốt hơn nhưng implementation khó hơn. | Phân tích loại công việc và complexity. |
| Không có thay đổi đáng kể | Refactor có thể chưa tác động tới bottleneck đo được hoặc mẫu quá nhỏ. | Hỏi kỹ sư và xem change surface thực tế. |

Không cộng các chỉ số thành một điểm duy nhất nếu chưa có lý do và trọng số rõ. Một điểm tổng có thể che tình huống thời gian giảm nhưng lỗi nghiêm trọng tăng.

## 14. Theo dõi hiệu quả theo chu kỳ

Một quy trình nhẹ có thể vận hành như sau:

~~~mermaid
flowchart TD
    A["Chọn code smell và capability"] --> B["Xác định change types"]
    B --> C["Thu baseline trước refactor"]
    C --> D["Thực hiện refactor và giữ hành vi"]
    D --> E["Ghi nhận các change thực tế tiếp theo"]
    E --> F["Ghép nhóm tương đương"]
    F --> G["So sánh effort, surface, rework và quality"]
    G --> H{"Có bằng chứng cải thiện?"}
    H -- "Có" --> I["Tiếp tục theo dõi và mở rộng có chọn lọc"]
    H -- "Chưa rõ" --> J["Thu thêm mẫu hoặc điều tra bottleneck"]
    H -- "Không" --> K["Điều chỉnh ranh giới hoặc dừng đầu tư"]
    I --> E
    J --> E
~~~

### Nhịp xem xét

- **Sau mỗi change:** liên kết issue, PR, test và follow-up.
- **Trong review định kỳ của nhóm:** xem các thay đổi tương tự, các lỗi phát sinh và nơi phải sửa bù.
- **Sau một tập hợp đủ quan sát:** đánh giá xu hướng và quyết định có tiếp tục đầu tư.
- **Khi có incident:** cập nhật change record và xem refactor đã giúp khoanh vùng hoặc phục hồi không.

Không đặt cứng “sau đúng hai tuần phải cải thiện”. Nếu capability chỉ có một thay đổi mỗi tháng, cần khoảng thời gian dài hơn. Số quan sát và nhịp đo phải phù hợp tần suất thay đổi thực tế.

## 15. Ưu tiên nợ kỹ thuật dựa trên chi phí thay đổi

Theo dõi hiệu quả giúp quyết định khoản nợ nào đáng xử lý tiếp. Một cách ước lượng đơn giản:

\[
\text{Expected maintenance cost}
= \text{change frequency}
\times \text{average effort per change}
\]

Có thể bổ sung xác suất lỗi và impact:

\[
\text{Risk-adjusted cost}
= \text{expected maintenance cost}
+ \text{incident likelihood} \times \text{incident impact}
\]

Đây là mô hình hỗ trợ thảo luận, không phải công thức chính xác để định giá mọi nợ kỹ thuật. Không gán số giả cho tần suất hoặc xác suất chỉ để xếp hạng.

Ví dụ:
- Một module ít thay đổi nhưng mỗi lần sửa có nguy cơ gây lỗi thanh toán lớn.
- Một module được sửa hàng tuần, mỗi lần phải cập nhật bốn nơi.
- Một utility có code cũ nhưng ổn định và hiếm khi thay đổi.

Module thứ hai có chi phí bảo trì tích lũy rõ; module thứ nhất có rủi ro cao; utility cũ có thể chưa đáng ưu tiên. Hãy xét tần suất, effort, blast radius, impact và roadmap.

### Phân biệt chi phí refactor với lợi ích tương lai

Một khoản refactor cũng tiêu tốn công:
- Điều tra và thiết kế.
- Thay đổi code và test.
- Migration hoặc compatibility.
- Review và rollout.
- Hỗ trợ các consumer.

Nếu refactor tốn 5 ngày nhưng chỉ tiết kiệm 30 phút mỗi quý và không giảm rủi ro đáng kể, lợi ích có thể không bù chi phí. Nếu mỗi tuần tiết kiệm nhiều giờ và giảm lỗi production, khoản đầu tư có thể hợp lý. Dùng dữ liệu change thực tế để ước lượng, không chỉ dựa trên cảm giác code “xấu”.

## 16. Tránh biến metric thành chỉ tiêu gây hại

Metric dùng để học và ra quyết định, không phải xếp hạng cá nhân.

Không nên:
- Đặt mục tiêu giảm số dòng code.
- Thưởng theo số PR hoặc số commit.
- So sánh active hours của các kỹ sư như thước đo năng suất cá nhân.
- Phạt nhóm vì báo cáo incident trung thực.
- Ép mọi thay đổi phải giảm elapsed time.
- Bỏ qua ticket khó để giữ median đẹp.
- Chỉ ghi rework khi lỗi đã lộ ra ngoài production.
- Chọn cửa sổ quan sát khác nhau cho trước và sau.

Khi metric trở thành mục tiêu, người làm có thể tối ưu con số thay vì kết quả: chia một PR thành nhiều PR nhỏ, giảm test để merge nhanh, hoặc không ghi thời gian điều tra. Hãy dùng dữ liệu để tìm trở ngại trong hệ thống và cải thiện quy trình.

## 17. Kết hợp số liệu với phản hồi định tính

Một số khía cạnh không dễ đo bằng telemetry:
- Người mới có thể tìm đúng owner của policy nhanh hơn không?
- Reviewer có hiểu vì sao một thay đổi an toàn không?
- Có còn cần người hiểu module cũ để giải thích các nhánh ẩn?
- Test có giúp xác định nơi lỗi xuất phát không?
- Khi rule thay đổi, nhóm có tự tin rằng các consumer đã được kiểm tra không?

Sau một change, có thể hỏi người thực hiện ba câu ngắn:

1. Phần nào mất nhiều thời gian nhất: tìm hiểu, code, test, review hay chờ?
2. Có nơi nào bạn phải sửa hoặc đọc mà không mong đợi không?
3. Nếu làm lại cùng yêu cầu, điều gì trong cấu trúc hiện tại giúp hoặc cản trở?

Ghi nhận câu trả lời theo capability và loại thay đổi, không gắn nhãn năng lực cá nhân. Một nhận xét định tính có thể giải thích tại sao active effort giảm nhưng elapsed time không đổi, hoặc tại sao change surface nhỏ nhưng review vẫn khó.

## 18. Bài tập thực hành: đánh giá refactor Duplicate Code

Một ứng dụng có ba luồng checkout áp dụng cùng ngưỡng miễn phí vận chuyển nhưng mỗi nơi giữ một bản rule. Nhóm refactor bằng cách tạo ShippingPolicy dùng chung và test contract.

Dữ liệu giả định:

| Chỉ số | Trước refactor | Sau refactor |
| --- | ---: | ---: |
| Thay đổi thêm vùng giao hàng | 3 module sửa | 1 policy sửa |
| Module cần xác minh | 5 | 4 |
| Median elapsed time | 6 ngày | 4 ngày |
| Median active effort | 10 giờ | 8 giờ |
| Median review rounds | 3 | 2 |
| Follow-up fixes trong mẫu | 4 | 1 |
| Regression liên quan | 2 | 1 |

### Câu hỏi

1. Những chỉ số nào trực tiếp phản ánh việc rule không còn phải sửa ở nhiều nơi?
2. Vì sao module cần xác minh chỉ giảm từ 5 xuống 4 dù module sửa giảm từ 3 xuống 1?
3. Có thể kết luận refactor làm thời gian giảm một phần ba không? Cần thêm bằng chứng nào?
4. Nếu regression giảm nhưng sample size chỉ có năm thay đổi, nên diễn đạt kết luận ra sao?
5. Có yếu tố nào khác thay đổi cùng thời điểm như reviewer, CI hoặc kinh nghiệm của kỹ sư?
6. Nhóm nên tiếp tục đo loại change nào để xác nhận lợi ích?
7. Nếu sáu tháng tới không còn yêu cầu thêm vùng giao hàng, có nên tiếp tục tách các helper còn lại không?

### Gợi ý phân tích

- Việc số module sửa giảm từ 3 xuống 1 phù hợp với mục tiêu tập trung ownership.
- Verification surface vẫn cần kiểm tra các consumer vì cùng policy được dùng ở nhiều luồng.
- Median thời gian và review giảm là tín hiệu thuận lợi trong mẫu giả định, chưa đủ chứng minh quan hệ nhân quả.
- Follow-up fixes và regression cần tiếp tục theo dõi với cửa sổ quan sát nhất quán.
- Nếu thay đổi cùng loại hiếm khi xảy ra, có thể dùng bằng chứng qualitative và kiểm tra một change pilot thay vì cố tạo thêm abstraction.
- Không cần refactor tiếp chỉ vì còn helper nhỏ; hãy ưu tiên nơi có chi phí hoặc rủi ro thay đổi thực tế.

## 19. Checklist: đo đúng hiệu quả sau refactor

1. **Mục tiêu refactor có gắn với một loại công việc cụ thể không?** Ví dụ thêm policy, sửa rule hoặc tích hợp caller.
2. **Baseline có được thu trước khi refactor không?** Có ticket/PR và nguồn dữ liệu truy lại?
3. **Định nghĩa start/end có nhất quán không?** Elapsed, active và waiting time có tách riêng?
4. **Các change trước/sau có tương đương không?** Loại công việc, complexity và dependency có được ghi nhận?
5. **Change surface có đo theo module/trách nhiệm không?** Có phân biệt nơi sửa, nơi xác minh và nơi cần hiểu?
6. **Rework có được phân biệt với scope mới không?** Có follow-up fix do bỏ sót hoặc hiểu sai?
7. **Quality có được theo dõi cùng tốc độ không?** Regression, escaped defects, rollback và incident có liên kết change?
8. **Sample size có được công bố không?** Có median và khoảng phân bố thay vì chỉ một con số trung bình?
9. **Outlier có được giải thích không?** Có giữ lại ticket khó thay vì loại khỏi mẫu?
10. **Yếu tố gây nhiễu có được ghi nhận không?** Team, reviewer, CI, tooling, scope và quy trình có thay đổi?
11. **Metric có phản ánh mục tiêu code smell không?** Duplicate Code cần xem số nơi phải cập nhật; Shotgun Surgery cần xem change surface.
12. **Có dùng số dòng, class hoặc PR làm proxy duy nhất không?** Hình thức code không chứng minh chi phí bảo trì.
13. **Có kết hợp phản hồi người thực hiện/reviewer không?** Có ghi nhận nơi phải tìm hiểu hoặc nhờ hỗ trợ?
14. **Có tránh biến metric thành chỉ tiêu cá nhân không?** Dữ liệu được dùng để cải thiện hệ thống.
15. **Kết quả dẫn tới quyết định nào?** Tiếp tục, điều chỉnh ranh giới, thu thêm mẫu hay dừng đầu tư?
16. **Có ghi rõ giới hạn kết luận không?** Tín hiệu quan sát không tự chứng minh refactor là nguyên nhân duy nhất.

**Kết luận:** Hiệu quả của refactoring cần được kiểm chứng bằng những thay đổi thật xảy ra sau đó. Hãy lập baseline trước khi sửa, theo dõi thời gian chủ động và thời gian lịch, phạm vi phải hiểu/sửa/xác minh, review, rework và lỗi hồi quy; sau đó so sánh các yêu cầu tương đương và ghi rõ yếu tố gây nhiễu. Dùng median, sample size, lịch sử PR/incident và phản hồi của kỹ sư như các nguồn bằng chứng bổ trợ. Không tối ưu một con số riêng lẻ hoặc biến metric thành chỉ tiêu cá nhân. **Một refactor đáng giữ khi nó giúp công việc thay đổi tiếp theo rõ ràng, ít sửa bù và an toàn hơn với chi phí hợp lý.**
