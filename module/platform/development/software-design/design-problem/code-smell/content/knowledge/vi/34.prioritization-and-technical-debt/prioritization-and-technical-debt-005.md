# Ước lượng phạm vi ảnh hưởng, công sức và mức chắc chắn của thay đổi

Một nhóm phát hiện ba vấn đề trong hệ thống đặt hàng: công thức phí hủy bị sao chép ở bốn kênh; một hàm báo cáo dài nhưng chỉ có một caller; và một service lớn đang được tám module sử dụng, trong khi test của nó còn thiếu. Cả ba đều đáng quan tâm, nhưng nhóm không thể sửa cùng lúc. Nếu chỉ chọn vấn đề có số dòng nhiều nhất hoặc code trông xấu nhất, thứ tự công việc có thể không giảm rủi ro thực tế.

Để ưu tiên đúng, cần ước lượng ít nhất ba điều: **phạm vi ảnh hưởng (impact/blast radius)** nếu thay đổi sai hoặc không thay đổi; **công sức (effort)** để sửa và đưa thay đổi vào vận hành; **mức chắc chắn (confidence)** của bằng chứng và ước lượng hiện có. Cần đặt chúng cạnh **mức khẩn cấp**, chi phí trì hoãn và hậu quả của việc giữ nguyên nợ kỹ thuật.

Các con số giúp nhóm nói chuyện minh bạch hơn, nhưng không biến quyết định thành phép tính khách quan tuyệt đối. Một điểm số cao có thể là lý do ưu tiên điều tra; một điểm số thấp không có nghĩa vấn đề an toàn để bỏ qua. Đặc biệt, khi phạm vi ảnh hưởng lớn nhưng độ chắc chắn thấp, bước đúng có thể là một hoạt động khám phá nhỏ để giảm bất định trước khi cam kết refactor.

Bài thuộc chương **Ưu tiên và nợ kỹ thuật** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module học nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Bài này tập trung vào cách ước lượng phạm vi, công sức và độ chắc chắn để chọn thay đổi có giá trị và có thể kiểm soát.

## 1. Vì sao cần ước lượng trước khi refactor?

Refactoring thường được mô tả là thay đổi cấu trúc bên trong mà không đổi hành vi quan sát được. Tuy vậy, một refactor trong codebase thật vẫn có thể:

- Ảnh hưởng nhiều caller hoặc module.
- Làm thay đổi thứ tự validation, exception hoặc side effect ngoài dự kiến.
- Đụng tới dữ liệu đã lưu, schema, event hoặc API đã phát hành.
- Cần nhiều test, migration, phối hợp release và theo dõi sau triển khai.
- Có rủi ro cao vì thiếu test hoặc không rõ owner của một quy tắc.
- Tạo ra lợi ích bảo trì lâu dài nhưng chiếm thời gian có thể dùng cho tính năng khác.

Ước lượng giúp trả lời:

1. Nếu không sửa ngay, ai có thể chịu hậu quả và hậu quả lớn đến đâu?
2. Những thành phần và hợp đồng nào bị tác động nếu sửa?
3. Cần bao nhiêu công sức để hiểu, sửa, kiểm tra, triển khai và quan sát?
4. Những giả định nào đã được xác minh, những gì còn chưa rõ?
5. Có thể chia việc thành bước nhỏ, dễ rollback và tạo bằng chứng sớm không?

**Ưu tiên không phải là xếp hạng code xấu nhất.** Đó là quyết định phân bổ thời gian để giảm rủi ro, hỗ trợ mục tiêu sản phẩm và làm hệ thống dễ thay đổi hơn.

## 2. Phân biệt phạm vi ảnh hưởng với kích thước code

Một hàm 300 dòng chỉ được gọi từ một job nội bộ có thể có phạm vi thay đổi hẹp. Một helper 8 dòng được dùng trong thanh toán, hoàn tiền, đối soát và API đối tác có thể có phạm vi ảnh hưởng lớn.

| Quan sát | Nói lên điều gì | Chưa đủ để kết luận |
| --- | --- | --- |
| Số dòng code | Kích thước văn bản | Mức độ rủi ro hoặc số consumer |
| Số class/file thay đổi | Phạm vi diff dự kiến | Số hành vi bị ảnh hưởng |
| Số caller trực tiếp | Độ rộng dependency đã thấy | Consumer gián tiếp hoặc bên ngoài |
| Số module phụ thuộc | Phạm vi tích hợp nội bộ | Mức nghiêm trọng của lỗi |
| Số API/event consumer | Phạm vi hợp đồng ngoài | Tất cả consumer có đang hoạt động không |
| Số bảng/dữ liệu bị tác động | Phạm vi dữ liệu | Quyền sở hữu và khả năng rollback |
| Số người/team cần phối hợp | Phạm vi điều phối | Công sức kỹ thuật chính xác |

### 2.1. Impact và blast radius là hai góc nhìn liên quan

- **Impact** mô tả hậu quả nếu thay đổi sai hoặc vấn đề hiện tại tiếp tục tồn tại: mất tiền, sai dữ liệu, vi phạm hợp đồng, gián đoạn quy trình hoặc làm chậm phát triển.
- **Blast radius** mô tả phạm vi thành phần, người dùng, tenant, workflow và hệ thống có thể bị ảnh hưởng.

Ví dụ, một lỗi làm tròn phí hoàn tiền có thể chỉ nằm trong một hàm, nhưng ảnh hưởng mọi giao dịch qua bốn kênh. Một lỗi trong công cụ nội bộ có thể ảnh hưởng ít người dùng hơn nhưng làm dừng quy trình đối soát cuối ngày. Cần xem cả mức nghiêm trọng và độ rộng.

## 3. Lập bản đồ phạm vi ảnh hưởng

Trước khi ước lượng, lần theo các ranh giới mà thay đổi có thể chạm tới:

~~~text
                 Thay đổi policy phí hủy
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
        Customer API   Support Tool   Partner API
             |             |             |
             +-------------+-------------+
                           |
                           v
                  Cancellation Policy
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
         Refund DB      Audit Event   Reconciliation
~~~

Sơ đồ này không khẳng định mọi hệ thống đều có các thành phần trên. Nó gợi ý những câu hỏi cần kiểm tra:

- Ai gọi trực tiếp và gián tiếp vào logic đang sửa?
- Có job, queue consumer, webhook, batch hoặc CLI dùng chung không?
- API, SDK, event schema hoặc file export nào được consumer bên ngoài sử dụng?
- Có nhiều tenant, quốc gia, currency hoặc phiên bản policy không?
- Dữ liệu nào được đọc/ghi và ai sở hữu invariant?
- Thay đổi có ảnh hưởng authorization, privacy hoặc audit không?
- Nếu rollout lỗi, có thể rollback code đơn giản hay phải xử lý dữ liệu đã ghi?
- Có consumer không nằm trong repository hoặc không có trong call graph không?

### 3.1. Các lớp phạm vi nên ghi nhận

| Lớp | Ví dụ | Cách xác minh |
| --- | --- | --- |
| **Function/class** | Caller, subclass, helper dùng chung | Search symbol, IDE references, call graph |
| **Module/package** | Import, public export, dependency injection | Dependency graph, package exports, architecture tests |
| **Workflow** | Checkout, cancellation, settlement, notification | Use case, sequence diagram, integration test |
| **Data** | Table, index, event log, cache, migration | Repository, SQL, schema và data owner |
| **Contract** | REST, SDK, event, CSV, webhook | API spec, consumer contract, version history |
| **Runtime** | Worker, scheduled job, deployment unit | Configuration, job registry, deployment manifest |
| **Organization** | Owner, reviewer, consumer team | CODEOWNERS, review history, decision record |

Không dừng ở số caller trong source code. Consumer ngoài repository, dữ liệu cũ và job chạy theo lịch có thể làm phạm vi rộng hơn nhiều so với call graph.

## 4. Đánh giá mức nghiêm trọng của impact

Để thảo luận nhất quán, nhóm có thể dùng thang tương đối 1–5. Ví dụ:

| Điểm | Mức impact | Ví dụ |
| ---: | --- | --- |
| **1** | Nhỏ | Khó đọc trong một công cụ nội bộ; có workaround dễ |
| **2** | Thấp | Làm chậm một nhóm nhỏ hoặc gây sửa tay ít thường xuyên |
| **3** | Trung bình | Làm chậm release hoặc gây lỗi trong một workflow có thể khôi phục |
| **4** | Cao | Có thể làm sai tiền/dữ liệu, phá hợp đồng consumer hoặc ảnh hưởng nhiều kênh |
| **5** | Rất cao | Có thể gây mất dữ liệu nghiêm trọng, gián đoạn capability trọng yếu hoặc rủi ro bảo mật |

Điểm này phải dựa trên hậu quả đã mô tả, không dựa vào cảm giác code rất xấu. Cùng một smell có thể có impact khác nhau tùy nơi nó xuất hiện.

### 4.1. Đánh giá blast radius

Có thể dùng thang 1–5 khác để mô tả độ rộng:

| Điểm | Phạm vi minh họa |
| ---: | --- |
| **1** | Một hàm hoặc một caller, không có contract ngoài |
| **2** | Một class hoặc một module, consumer đã biết và giới hạn |
| **3** | Một workflow hoặc vài module trong cùng ứng dụng |
| **4** | Nhiều kênh, nhiều team hoặc nhiều tenant |
| **5** | Consumer bên ngoài, nhiều hệ thống hoặc dữ liệu dùng chung có phạm vi lớn |

Đây là thang quy ước cho một nhóm, không phải chuẩn ngành. Hãy ghi cả danh sách consumer quan trọng để người review hiểu tại sao cho điểm đó.

## 5. Ước lượng công sức đầy đủ

**Effort** không chỉ là số giờ sửa code. Một ước lượng có ích cần bao gồm:

1. Đọc code, truy tìm caller, xác minh rule và owner.
2. Viết characterization test hoặc bổ sung test còn thiếu.
3. Thay đổi implementation và các adapter cần thiết.
4. Cập nhật contract, schema, migration hoặc fixture nếu thực sự cần.
5. Chạy unit, integration, contract và regression tests.
6. Review, phối hợp với consumer/owner và xử lý feedback.
7. Rollout, quan sát metric/log và chuẩn bị rollback.
8. Cập nhật tài liệu vận hành hoặc hướng dẫn migration.

### 5.1. Tách effort theo loại công việc

| Hạng mục | Câu hỏi |
| --- | --- |
| **Discovery** | Có cần tìm consumer, owner hoặc semantics chưa rõ? |
| **Test** | Có test đủ để giữ behavior trước khi sửa không? |
| **Implementation** | Thay đổi cục bộ hay nhiều module? |
| **Compatibility** | Có giữ API/event/schema cũ không? |
| **Migration** | Có dữ liệu cũ hoặc consumer cần chuyển phiên bản? |
| **Coordination** | Cần nhóm khác review hoặc phát hành đồng bộ không? |
| **Rollout** | Có feature flag, canary, monitoring hoặc rollback? |

Nếu chỉ ước lượng implementation, nhóm dễ cam kết thiếu. Một refactor 2 giờ code có thể cần nhiều ngày nếu phải phối hợp consumer và migration.

### 5.2. Dùng khoảng ước lượng khi còn bất định

Thay vì ghi 3 ngày khi chưa biết số consumer, hãy ghi:

- **Optimistic:** 1 ngày nếu chỉ có ba caller nội bộ đã biết.
- **Likely:** 2–3 ngày nếu cần bổ sung contract test và chuyển từng adapter.
- **Pessimistic:** 5 ngày nếu phát hiện consumer ngoài hoặc migration.

Khoảng ước lượng không phải lời hứa. Nó làm lộ giả định và cho thấy điều gì có thể khiến công việc lớn hơn. Khi có thêm bằng chứng, cập nhật phạm vi và estimate thay vì giữ con số cũ để bảo vệ dự báo.

## 6. Đánh giá mức chắc chắn và bất định

**Confidence** cho biết nhóm tin tưởng đến đâu vào bằng chứng, phạm vi và ước lượng. Nó không phải xác suất chính xác nếu không có dữ liệu thống kê hỗ trợ.

| Điểm | Mức chắc chắn | Bằng chứng điển hình |
| ---: | --- | --- |
| **1** | Rất thấp | Chỉ có giả thuyết; chưa biết caller, owner hoặc rule |
| **2** | Thấp | Đã đọc một phần code; còn consumer hoặc behavior chưa rõ |
| **3** | Trung bình | Đã tìm caller chính và có một số test, nhưng còn giả định |
| **4** | Cao | Dependency, owner, contract và test quan trọng đã được xác minh |
| **5** | Rất cao | Có call graph/consumer inventory, test đáng tin và lịch sử thay đổi hỗ trợ |

Đừng nhầm confidence với mức impact. Một thay đổi có thể impact rất cao nhưng confidence thấp. Đây là trường hợp cần điều tra sớm, không phải tự động bỏ qua hoặc bắt đầu sửa lớn.

### 6.1. Tách điều đã biết, giả định và câu hỏi

| Loại | Ví dụ |
| --- | --- |
| **Đã biết** | Bốn adapter trong repository gọi cùng hàm tính phí |
| **Đã biết** | Ba adapter có contract response khác nhau |
| **Giả định** | Không có consumer SDK nào gọi trực tiếp hàm nội bộ |
| **Chưa rõ** | Job đối soát có tự tính lại phí hay dùng snapshot |
| **Cần xác minh** | Chủ sở hữu nghiệp vụ xác nhận ba kênh dùng cùng policy |

Một danh sách giả định rõ ràng hữu ích hơn một điểm confidence không có giải thích.

## 7. Ước lượng bất định bằng hoạt động khám phá

Khi thiếu bằng chứng, đừng cộng thêm một con số tùy ý vào estimate. Hãy xác định **câu hỏi có giá trị nhất** và thiết kế một hoạt động nhỏ để trả lời.

| Điều chưa rõ | Hoạt động khám phá | Kết quả cần có |
| --- | --- | --- |
| Có bao nhiêu consumer? | Search symbol, event topic, API usage và job registry | Consumer inventory |
| Các công thức có cùng nghĩa? | So sánh input, đơn vị, rounding, validation và owner | Bảng đối chiếu policy |
| Thay đổi có phá API? | Đọc schema/spec và consumer contract tests | Danh sách field/error cần giữ |
| Có đủ test? | Chạy test hiện có, phân tích branch và failure history | Test gap list |
| Data migration có cần thiết? | Kiểm tra schema và dữ liệu đã lưu | Migration/rollback assessment |
| Rollout có an toàn? | Kiểm tra feature flag, telemetry và rollback path | Kế hoạch rollout |

Một **spike** hoặc task discovery nên có timebox và đầu ra rõ. Ví dụ: “Trong nửa ngày, lập danh sách mọi caller và contract của policy phí hủy; kết quả là dependency map và các giả định cần hỏi owner.” Không dùng spike làm tên khác cho một task không có giới hạn.

## 8. Mô hình ưu tiên minh bạch

Một nhóm có thể dùng điểm số tương đối để sắp xếp các ứng viên. Mô hình minh họa trong bài:

\[
P = \frac{I \times B \times U \times C}{E}
\]

Trong đó:

- \(I\): impact nếu vấn đề xảy ra hoặc tiếp tục tồn tại, từ 1 đến 5.
- \(B\): blast radius/phạm vi consumer, từ 1 đến 5.
- \(U\): urgency/cost of delay, từ 1 đến 5.
- \(C\): confidence của bằng chứng và ước lượng, từ 1 đến 5.
- \(E\): effort tương đối, từ 1 đến 5.

Điểm \(P\) chỉ là **công cụ hội thoại nội bộ**. Các thang đo là ordinal, phép nhân không tạo ra xác suất hay giá trị kinh tế chính xác. Nhóm phải ghi lý do, rủi ro và giả định cạnh điểm số.

### 8.1. Vì sao có confidence trong mô hình?

Nếu impact và urgency cao nhưng chưa biết thay đổi có giải quyết đúng nguyên nhân không, điểm ưu tiên triển khai có thể bị thổi phồng. Confidence thấp làm giảm điểm implementation trong mô hình này, đồng thời gợi ý cần một task discovery riêng.

Không nên dùng confidence thấp để bỏ qua một rủi ro nghiêm trọng. Với impact lớn và confidence thấp, quyết định có thể là **ưu tiên điều tra**, bởi chi phí của việc không hiểu vấn đề có thể cao.

### 8.2. Ví dụ so sánh ba ứng viên

Giả sử nhóm có ba công việc:

| Ứng viên | Impact I | Blast radius B | Urgency U | Confidence C | Effort E |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A. Hợp nhất policy phí hủy bị sao chép ở bốn kênh** | 4 | 4 | 4 | 5 | 3 |
| **B. Tách một helper báo cáo chỉ có một caller** | 2 | 1 | 2 | 4 | 1 |
| **C. Điều tra service lớn, tám module phụ thuộc và test còn thiếu** | 5 | 5 | 3 | 2 | 5 |

Tính điểm:

- A: \(4 \times 4 \times 4 \times 5 / 3 = 106.7\).
- B: \(2 \times 1 \times 2 \times 4 / 1 = 16\).
- C: \(5 \times 5 \times 3 \times 2 / 5 = 30\).

Theo điểm implementation, A đứng đầu. B có effort nhỏ nhưng impact và phạm vi thấp. C có impact và blast radius rất lớn, nhưng confidence thấp và effort chưa rõ; **không nên bắt đầu một refactor lớn dựa trên giả định**. Nên tạo discovery task cho C để tìm owner, dependency, test gap và các failure mode.

### 8.3. Chọn công việc discovery riêng

Một kế hoạch hợp lý có thể là:

1. Bắt đầu A vì bằng chứng về policy và bốn consumer đã đủ mạnh.
2. Thực hiện discovery có timebox cho C song song hoặc trước khi cam kết implementation lớn.
3. Giữ B trong backlog nếu chưa có lợi ích khác hoặc nếu nó nằm trên đường thay đổi sắp tới.
4. Sau discovery, chấm lại C với confidence và effort mới.

Điểm số không tự quyết định thứ tự giữa các công việc có dependency hoặc rủi ro khác loại. Ví dụ, nếu B là bước bắt buộc để triển khai A, dependency có thể làm thay đổi thứ tự.

## 9. Phân biệt ưu tiên refactor với ưu tiên điều tra

Một vấn đề chưa rõ không nhất thiết nên đưa ngay vào implementation. Có hai loại công việc:

| Loại | Mục tiêu | Đầu ra |
| --- | --- | --- |
| **Discovery/investigation** | Giảm bất định và xác nhận nguyên nhân | Bản đồ dependency, test gap, owner, estimate và quyết định |
| **Implementation/refactoring** | Thay đổi cấu trúc hoặc behavior đã hiểu | Diff nhỏ, test, migration và kế hoạch rollout |

Ví dụ:

- “Service lớn gây coupling ở tám module” là giả thuyết.
- “Đã xác định ba module import entity nội bộ, hai job tự tính lại phí, và một consumer ngoài dùng response cũ” là bằng chứng cụ thể.
- “Trong một ngày, viết contract tests và thử chuyển một caller” là discovery/vertical slice.
- “Chuyển cả tám module, đổi API và migration” là implementation lớn cần estimate riêng.

**Không dùng một task duy nhất để trộn khám phá, refactor và thay đổi nghiệp vụ** nếu điều đó khiến scope và acceptance criteria không thể đánh giá.

## 10. Nợ kỹ thuật: principal, interest và chi phí trì hoãn

**Nợ kỹ thuật (technical debt)** là hệ quả của một lựa chọn kỹ thuật khiến công việc tương lai tốn thêm chi phí hoặc rủi ro. Một số nợ được chấp nhận có chủ đích để giao hàng sớm; một số tích tụ do thiếu thời gian, thiếu kiến thức hoặc thay đổi yêu cầu.

Có thể dùng phép so sánh:

- **Principal:** công sức cần để xử lý phần thiết kế hoặc code hiện tại.
- **Interest:** chi phí lặp lại mỗi lần nhóm phải làm việc quanh vấn đề đó.

Ví dụ, ba bản sao của một chính sách phí có thể chỉ cần hai ngày để hợp nhất. Nhưng mỗi lần đổi chính sách, nhóm phải tìm cả ba, review ba lần và có nguy cơ bỏ sót một kênh. Phần công sức lặp lại đó là “lãi” của nợ.

### 10.1. Dấu hiệu debt interest đang tăng

- Cùng một thay đổi phải sửa lại nhiều nơi.
- Thời gian review tăng vì reviewer phải so sánh các bản sao.
- Bug tái diễn ở một consumer đã bị bỏ sót.
- Test setup ngày càng phức tạp hoặc suite flaky.
- Một module mới cần workaround để dùng logic cũ.
- Release phải phối hợp nhiều team hoặc nhiều phiên bản.
- Onboarding mất thời gian vì quy tắc không có owner rõ.
- Incident và hotfix tập trung vào cùng một hotspot.

### 10.2. Không phải mọi debt đều cần trả ngay

Giữ một abstraction cũ có thể hợp lý nếu nó ổn định, ít thay đổi và chi phí migration lớn. Một code smell trong đường code sắp bị xóa có thể không đáng refactor. Ngược lại, một đoạn Duplicate Code nhỏ trong tính phí, quyền truy cập hoặc tính tiền có thể đáng ưu tiên vì hậu quả sai lệch cao.

Hãy hỏi:

1. Debt có đang tạo chi phí lặp lại không?
2. Có thay đổi sản phẩm nào sắp chạm vào vùng này không?
3. Nếu chờ một quý, phạm vi hoặc chi phí có tăng không?
4. Có thể giảm debt bằng một bước nhỏ trong công việc sản phẩm hiện tại không?
5. Việc trả debt có giảm rủi ro đo được hoặc tăng tốc thay đổi sắp tới không?

## 11. Tính cost of delay theo ngữ cảnh

**Cost of delay** là chi phí hoặc cơ hội mất đi khi trì hoãn một thay đổi. Nó có thể bao gồm:

- Tổn thất hoặc sai lệch tiền/dữ liệu nếu bug tiếp diễn.
- Chi phí hỗ trợ và xử lý thủ công.
- Tính năng hoặc release bị chậm vì coupling.
- Cơ hội sản phẩm bị mất khi không thể thay đổi nhanh.
- Rủi ro hợp đồng, audit hoặc vận hành.
- Chi phí phối hợp tăng khi số consumer hoặc team tăng.

Không phải lúc nào cũng quy đổi được thành tiền. Có thể dùng thứ tự tương đối như thấp/trung bình/cao hoặc 1–5, miễn là nêu rõ bằng chứng.

### 11.1. Ví dụ

| Vấn đề | Nếu trì hoãn | Cost of delay tương đối |
| --- | --- | --- |
| Duplicate policy phí hoàn tiền ở bốn kênh, đang có thay đổi ngưỡng trong sprint tới | Một kênh có thể dùng policy cũ; test và review phải lặp | Cao |
| Long Method trong báo cáo ít thay đổi, chỉ một owner dùng | Tiếp tục khó đọc nhưng không chặn roadmap hiện tại | Thấp |
| Service lớn nằm trên luồng checkout, release thường xuyên và thiếu test | Mỗi thay đổi checkout tăng regression risk và review time | Cao |
| Tên class chưa rõ nhưng không gây nhầm lẫn hoặc bug | Chi phí chủ yếu là thẩm mỹ | Thấp |

Đây là ví dụ tương đối. Cùng một smell có thể có cost of delay khác nếu roadmap, traffic hoặc mức độ quan trọng của workflow thay đổi.

## 12. Phân biệt refactor thuần với thay đổi behavior

Trước khi estimate, hãy phân loại mục tiêu:

| Loại thay đổi | Mục tiêu | Ví dụ | Cần bảo vệ |
| --- | --- | --- | --- |
| **Behavior-preserving refactor** | Đổi cấu trúc, giữ behavior quan sát được | Extract policy, thay duplicated logic bằng một implementation | Output, error, ordering, side effect và contract |
| **Behavior change** | Sửa quy tắc nghiệp vụ | Đổi ngưỡng phí hoặc thứ tự miễn phí | Yêu cầu mới, acceptance criteria, migration |
| **Boundary/contract change** | Thay API, event hoặc schema | Đổi field response của đối tác | Versioning, consumer migration, compatibility |
| **Data migration** | Thay cấu trúc/giá trị đã lưu | Backfill cột hoặc chuyển trạng thái | Backup, idempotency, rollback/forward recovery |

Nếu một task vừa hợp nhất policy vừa đổi ngưỡng phí, khó biết test nào đang bảo vệ refactor và test nào đang kiểm tra rule mới. Tách chúng hoặc ghi hai mục tiêu và acceptance criteria riêng.

### 12.1. Ví dụ policy phí hủy

Trước khi refactor, bốn adapter có công thức giống nhau. Chủ sở hữu nghiệp vụ đã xác nhận cùng đơn vị, cùng ngưỡng và cùng rounding. Thay đổi dự kiến:

- Tạo một policy nội bộ.
- Giữ nguyên bốn method/DTO công khai.
- Chuyển từng adapter sang policy mới.
- Thêm policy unit tests và contract tests.

Đây là behavior-preserving refactor theo giả định đã xác minh. Nếu đồng thời đổi phí 5% thành 6%, đó là behavior change và phải có quyết định sản phẩm riêng.

## 13. Estimate blast radius và effort cho một thay đổi cụ thể

Hãy dùng một bảng tác động:

| Thành phần | Hiện trạng | Thay đổi dự kiến | Cách xác minh |
| --- | --- | --- | --- |
| Customer API | Tự tính phí, response cancellationFeeVnd | Gọi policy, giữ response | Contract test |
| Support Tool | Tự tính phí, response fee | Gọi policy, giữ response | Contract test |
| Partner API | Tự tính phí, response feeVnd | Gọi policy, giữ response | Partner fixture/contract |
| Reconciliation job | Chưa rõ có tính lại phí không | Chưa cam kết trước discovery | Search job, kiểm tra snapshot |
| Cancellation policy | Chưa có owner duy nhất | Thêm policy nội bộ | Unit tests và owner review |
| Persistence/event | Không đổi theo scope giả định | Không đổi | Regression/integration tests hiện có |

Bảng làm rõ **điều gì thay đổi, điều gì giữ nguyên và điều gì chưa biết**. Nó giúp estimate effort và tránh scope creep.

### 13.1. Ước lượng effort theo gói công việc

Ví dụ ước lượng sơ bộ cho bốn adapter đã được xác minh:

| Công việc | Estimate minh họa |
| --- | ---: |
| Characterization/contract tests cho bốn adapter | 0,5–1 ngày |
| Tạo policy và unit tests | 0,5 ngày |
| Chuyển bốn adapter theo từng lát | 0,5–1 ngày |
| Review, regression và sửa feedback | 0,5–1 ngày |
| Rollout/quan sát nếu cần | 0,5 ngày |
| **Tổng** | **2,5–4 ngày** |

Đây là estimate minh họa, không phải dự báo cho repository thực tế. Nó giả định không có consumer ngoài chưa biết, không đổi schema và không cần migration dữ liệu. Nếu discovery phát hiện job thứ năm hoặc policy khác semantics, phải cập nhật scope.

## 14. Ưu tiên theo rủi ro, không chỉ theo điểm tổng

Một công việc có điểm thấp vẫn có thể cần xử lý trước nếu:

- Nó là prerequisite cho một thay đổi quan trọng.
- Nó có rủi ro bảo mật hoặc mất dữ liệu cần chặn ngay.
- Có deadline hợp đồng hoặc release không thể thay đổi.
- Một failure mode có xác suất thấp nhưng hậu quả rất nghiêm trọng.
- Công việc nhỏ giúp loại bỏ một blocker cho nhiều nhóm.

Vì vậy, sau khi chấm điểm, hãy kiểm tra **risk gates**:

| Câu hỏi | Hành động |
| --- | --- |
| Có nguy cơ mất dữ liệu hoặc sai giao dịch đang diễn ra? | Đánh giá mitigation khẩn cấp và owner ngay |
| Có lỗ hổng authorization/tenant isolation? | Theo quy trình xử lý bảo mật của tổ chức |
| Có deadline API/contract hoặc pháp lý? | Ghi ngày và consumer bị ảnh hưởng |
| Có dependency bắt buộc? | Sắp xếp theo thứ tự prerequisite |
| Có thể rollback không? | Nếu không, tăng mức kiểm tra và kế hoạch rollout |
| Confidence thấp nhưng impact cao? | Ưu tiên discovery trước implementation |

Không dùng một công thức điểm để ghi đè những ràng buộc an toàn hoặc deadline thực.

## 15. Chia thay đổi lớn thành lát nhỏ có thể kiểm chứng

Khi blast radius lớn, hãy giảm rủi ro bằng các lát có thể review:

~~~text
1. Lập consumer inventory và baseline
                 |
                 v
2. Viết characterization/contract tests
                 |
                 v
3. Tạo policy nội bộ, chưa đổi caller
                 |
                 v
4. Chuyển adapter A -> chạy test
                 |
                 v
5. Chuyển adapter B -> chạy test
                 |
                 v
6. Chuyển các consumer còn lại
                 |
                 v
7. Theo dõi kết quả và đóng các đường code cũ
~~~

Mỗi lát cần có:

- Mục tiêu và phạm vi rõ.
- Caller/contract cụ thể.
- Test xác nhận behavior.
- Cách nhận biết thất bại.
- Cách rollback hoặc chuyển tiếp an toàn.
- Owner review.

### 15.1. Feature flag có ích khi nào?

Feature flag có thể giúp rollout theo tenant hoặc traffic nếu thay đổi behavior có thể bật/tắt an toàn. Nhưng flag tạo thêm state và nhánh. Cần có owner, mặc định, telemetry, thời hạn xóa và test cho cả hai trạng thái. Không thêm flag cho một refactor nội bộ đã behavior-preserving nếu nó không tạo lợi ích rollout thực tế.

### 15.2. Rollback và roll-forward

- **Rollback** phù hợp khi code có thể quay về phiên bản cũ mà dữ liệu và event vẫn tương thích.
- **Roll-forward** cần thiết khi đã ghi dữ liệu hoặc phát event mà code cũ không thể hiểu; lúc đó phải sửa tiến về phía trước hoặc chạy compensation.

Ước lượng phải tính tới khả năng tương thích ngược và dữ liệu đã phát sinh, không chỉ khả năng revert commit.

## 16. Theo dõi kết quả sau khi ưu tiên

Sau refactor, kiểm tra kết quả theo mục tiêu ban đầu:

| Mục tiêu | Tín hiệu có thể theo dõi |
| --- | --- |
| Giảm Duplicate Code | Số nguồn thực thi policy đã xác minh |
| Giảm Shotgun Surgery | Số nơi phải sửa khi thay một rule cùng owner |
| Giảm blast radius | Số dependency nội bộ bị lộ hoặc consumer cần phối hợp |
| Tăng khả năng kiểm thử | Unit/contract test ổn định, ít global setup |
| Giảm regression | Lỗi lặp lại ở các kênh sau thay đổi |
| Giảm effort thay đổi | Thời gian từ yêu cầu đến merge/release của thay đổi tương đương |
| Cải thiện ownership | Số quyết định có owner rõ và review đúng nhóm |
| Tăng độ chắc chắn | Giả định đã được xác minh, contract/test gap đã đóng |

Đừng dùng số dòng giảm làm thước đo chính. Refactor có thể tăng số dòng vì thêm type, contract và test nhưng giảm rủi ro đáng kể.

### 16.1. So sánh trước và sau

Ghi baseline trước khi làm:

- Số bản sao của policy.
- Số consumer đã biết.
- Số test bảo vệ từng contract.
- Số lần thay đổi trước đây phải sửa nhiều nơi.
- Bug hoặc incident liên quan.
- Effort review và rollout gần nhất.

Sau thay đổi, đo lại cùng phạm vi và cách tính. Nếu không có baseline, hãy coi lần đầu là thiết lập dữ liệu, không tuyên bố đã cải thiện một tỷ lệ chính xác.

## 17. Sai lầm thường gặp khi ưu tiên

**Chọn code xấu nhất theo cảm giác.** Số dòng, tên class hoặc mức khó chịu của reviewer không thay thế impact và consumer inventory.

**Chỉ ước lượng giờ code.** Bỏ quên discovery, test, migration, coordination, rollout và quan sát.

**Gán confidence 5 vì cả nhóm đồng ý.** Đồng thuận không thay thế bằng chứng về caller, owner, contract và test.

**Dùng điểm số như sự thật tuyệt đối.** Các thang 1–5 là ordinal; điểm giúp so sánh tương đối trong cùng ngữ cảnh.

**Để confidence thấp làm rủi ro biến mất.** Impact cao và thiếu bằng chứng thường cần discovery sớm.

**Gộp discovery và implementation vào một estimate.** Khi chưa biết consumer, con số implementation không đáng tin.

**Coi mọi refactor là behavior-preserving mà không có test.** Nếu đổi error, ordering, rounding, event hoặc timing, behavior có thể đã đổi.

**Không tính consumer bên ngoài.** Call graph trong repository có thể bỏ sót SDK, partner, job hoặc integration.

**Chỉ nhìn số module, không nhìn mức nghiêm trọng.** Một lỗi trong một module thanh toán có thể có impact cao hơn nhiều module phụ trợ.

**Tách việc quá nhỏ nhưng không có giá trị độc lập.** Một lát cần có thể review, test và mang lại bằng chứng hoặc khả năng rollback.

**Thêm feature flag mà không có kế hoạch xóa.** Flag lâu dài làm tăng complexity và tạo nhánh mới.

**Không đo lại sau khi làm.** Nhóm không biết debt interest hoặc change amplification đã giảm chưa.

## 18. Tình huống luyện tập

### Tình huống A — Policy bị sao chép ở nhiều kênh

Bốn API tự tính cùng một phí hủy. Chủ sở hữu đã xác nhận cùng ngưỡng, đơn vị và rounding; một thay đổi chính sách dự kiến trong sprint tới.

**Câu hỏi:** Nên ưu tiên gì?

**Gợi ý:** Impact và urgency cao, consumer inventory đã rõ nên confidence cao. Ưu tiên contract tests và hợp nhất policy sau khi giữ nguyên DTO từng kênh. Estimate cả test, adapter, review và rollout.

### Tình huống B — Service lớn nhưng ít bằng chứng

Một class có 1.500 dòng và tám module import. Test thiếu, nhưng chưa biết module nào dùng method nào và có consumer ngoài không.

**Câu hỏi:** Có nên estimate một tuần để tách class ngay?

**Gợi ý:** Chưa. Tạo discovery task timebox: phân nhóm method theo capability, dựng dependency map, xác định public contract và test gap. Sau đó chọn một lát có owner rõ và estimate lại.

### Tình huống C — Long Method trong job ít thay đổi

Một job báo cáo có hàm 250 dòng, chỉ chạy nội bộ mỗi tháng, ít bug và không nằm trong roadmap.

**Câu hỏi:** Có cần ưu tiên hơn policy phí hủy?

**Gợi ý:** Không chỉ vì độ dài. So sánh impact, urgency, consumer, change frequency và cost of delay. Có thể ghi debt và chờ khi job có thay đổi.

### Tình huống D — Một helper nhỏ nhưng rủi ro cao

Một helper 6 dòng kiểm tra quyền truy cập tenant được dùng trong mọi endpoint. Test chưa bao phủ trường hợp tenant mismatch.

**Câu hỏi:** Kích thước nhỏ có làm effort/priority thấp?

**Gợi ý:** Không. Blast radius và impact bảo mật cao. Ưu tiên xác minh semantics, thêm test và xử lý theo quy trình bảo mật phù hợp.

### Tình huống E — Confidence thấp, deadline cao

Một API đối tác có thể ngừng hỗ trợ phiên bản cũ trong 30 ngày, nhưng nhóm chưa biết consumer nào còn dùng.

**Câu hỏi:** Chấm điểm implementation thế nào?

**Gợi ý:** Đừng đoán. Ưu tiên discovery ngay: telemetry, partner inventory, contract và owner. Khi có dữ liệu, estimate migration và rollout.

### Tình huống F — Điểm cao nhưng có prerequisite

Refactor policy được điểm cao, nhưng test harness chung cần sửa trước để kiểm tra bốn adapter.

**Câu hỏi:** Có bắt đầu policy trước không?

**Gợi ý:** Sắp xếp theo dependency. Có thể làm một bước test harness tối thiểu trước, sau đó chuyển policy; tính cả prerequisite vào effort.

### Tình huống G — Nợ kỹ thuật có interest tăng

Một duplicated rule chưa gây incident, nhưng mỗi tháng có hai thay đổi phải cập nhật ba bản sao và review lại nhiều lần.

**Câu hỏi:** Bằng chứng nào giúp ưu tiên?

**Gợi ý:** Lịch sử commit, effort review, số lần lệch rule, thời gian sửa và roadmap. Debt interest lặp lại có thể làm việc hợp nhất đáng ưu tiên dù chưa có incident.

### Tình huống H — Refactor có migration khó rollback

Một module thay schema và event version cùng lúc. Code mới chạy được nhưng consumer cũ không đọc event mới.

**Câu hỏi:** Estimate đã thiếu gì?

**Gợi ý:** Consumer compatibility, dual-read/write hoặc versioned event, rollout theo thứ tự, dữ liệu đã phát và kế hoạch roll-forward. Không chỉ estimate phần code migration.

## 19. Checklist ước lượng và ưu tiên thay đổi

1. **Problem statement:** Smell hoặc debt nào đang được xử lý? Có ví dụ cụ thể và owner?
2. **Behavior:** Đây là refactor giữ behavior, sửa rule hay đổi contract/data?
3. **Impact:** Hậu quả nếu bug xảy ra hoặc debt tiếp tục tồn tại là gì?
4. **Blast radius:** Caller, module, workflow, tenant, data, job và consumer ngoài nào bị ảnh hưởng?
5. **Urgency:** Có deadline, roadmap, incident hoặc cost of delay cụ thể không?
6. **Confidence:** Điều gì đã xác minh? Giả định và unknown nào còn lại?
7. **Discovery:** Có hoạt động timebox nào giảm bất định trước khi estimate implementation?
8. **Effort:** Đã tính discovery, test, implementation, migration, review, coordination và rollout chưa?
9. **Risk gates:** Có dữ liệu, bảo mật, hợp đồng hoặc failure mode nghiêm trọng cần xử lý riêng?
10. **Dependencies:** Công việc nào là prerequisite? Có thể chia lát độc lập không?
11. **Compatibility:** API, DTO, event, error, ordering và consumer nào phải giữ?
12. **Rollback:** Có thể revert không? Nếu dữ liệu/event đã thay đổi, cần roll-forward hoặc compensation?
13. **Evidence:** Có test, metric, history hoặc incident hỗ trợ điểm số?
14. **Outcome:** Sau refactor sẽ đo điều gì để biết blast radius, effort hoặc debt interest đã giảm?

## Ghi nhớ

- **Impact** mô tả hậu quả; **blast radius** mô tả phạm vi bị ảnh hưởng; kích thước file không đại diện cho cả hai.
- **Effort** phải tính discovery, test, implementation, migration, phối hợp, rollout và theo dõi, không chỉ giờ sửa code.
- **Confidence** phản ánh chất lượng bằng chứng và giả định; impact cao nhưng confidence thấp thường cần discovery sớm.
- **Điểm ưu tiên là công cụ hội thoại**, không phải chân lý toán học. Dùng cùng risk gates, dependency và cost of delay để quyết định.
- **Nợ kỹ thuật có principal và interest**: ưu tiên khi chi phí lặp lại, rủi ro hoặc thay đổi sắp tới đủ lớn; đo lại kết quả sau refactor.
