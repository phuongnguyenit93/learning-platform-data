# Đối chiếu chỉ số với thời gian sửa đổi, kiểm thử và chẩn đoán

Một module có nhiều dependency chưa chắc đã gây khó thay đổi. Một module có ít dependency cũng chưa chắc đã độc lập nếu nó chia sẻ dữ liệu, dựa vào thứ tự chạy ngầm hoặc cần nhiều nhóm phối hợp mỗi lần sửa. Chỉ số cấu trúc giúp nhìn thấy một phần đồ thị phụ thuộc; thời gian sửa đổi, phạm vi kiểm thử và thời gian chẩn đoán cho biết các phụ thuộc đó đang ảnh hưởng đến công việc thực tế như thế nào.

**Đối chiếu chỉ số coupling với thời gian sửa đổi, kiểm thử và chẩn đoán** là cách kết hợp số liệu kiến trúc với bằng chứng từ vòng đời thay đổi và vận hành. Thay vì kết luận một module liên kết chặt chỉ vì có nhiều import, ta kiểm tra xem thay đổi tại đó mất bao lâu, lan đến bao nhiêu thành phần, cần chạy những test nào, lỗi được phát hiện và định vị mất bao lâu, và có phải chờ nhiều owner hoặc triển khai đồng thời hay không.

Với module hướng đến thiết kế liên kết lỏng, việc đo lường cần phục vụ một quyết định cụ thể: ranh giới nào đang làm thay đổi lan rộng, ranh giới nào cần được bảo vệ, và sau khi refactor thì khả năng thay đổi có thực sự cải thiện không. Không có một chỉ số đơn lẻ nào chứng minh coupling tốt hay xấu. Cần đọc các chỉ số cùng nhau, so sánh trên những thay đổi tương đương và xác minh bằng ví dụ thực tế.

## 1. Vì sao cần đối chiếu nhiều nhóm chỉ số?

Có ba nhóm bằng chứng chính:

1. **Chỉ số cấu trúc** cho biết thành phần phụ thuộc vào ai, ai phụ thuộc vào nó và đồ thị có vòng hay không.
2. **Chỉ số thay đổi và kiểm thử** cho biết một thay đổi có lan rộng, kéo dài thời gian phản hồi hoặc buộc chạy một phạm vi regression lớn không.
3. **Chỉ số chẩn đoán và vận hành** cho biết khi lỗi xảy ra, hệ thống có dễ xác định thành phần gây lỗi và giới hạn ảnh hưởng không.

Ví dụ, một module Pricing có fan-in cao vì nhiều consumer gọi API giá. Fan-in cao có thể là hợp lý nếu API ổn định, contract tests bảo vệ consumer và implementation thay đổi mà không cần sửa các caller. Ngược lại, một module chỉ có hai dependency nhưng cả hai đều truy cập cùng mutable state và phải deploy theo thứ tự, có thể gây coupling vận hành rất lớn.

| Nhóm bằng chứng | Câu hỏi cần trả lời | Ví dụ chỉ số |
|---|---|---|
| Cấu trúc | Dependency được kết nối như thế nào? | Fan-in, fan-out, CBO, cycles, shared data access |
| Thay đổi | Sửa một yêu cầu cần tác động đến bao nhiêu nơi và mất bao lâu? | Change lead time, active time, change amplification, số module/owner bị chạm |
| Kiểm thử | Phạm vi regression và feedback có rộng hoặc chậm không? | Test scope, test duration, flaky rate, contract failures, escaped defects |
| Chẩn đoán | Khi lỗi xảy ra, cần bao lâu để tìm đúng owner và nguyên nhân? | Time to detect, time to isolate, MTTR, trace fan-out, alert fan-out |
| Phát hành | Các thành phần có thể phát hành độc lập không? | Số lần deploy đồng thời, release blocking, rollback coordination |

Mục tiêu là tìm mối liên hệ giữa cấu trúc và hậu quả. Nếu số dependency tăng nhưng thời gian sửa, phạm vi test và chẩn đoán vẫn ổn định, chưa có bằng chứng rằng phải refactor chỉ để giảm con số. Nếu các chỉ số cấu trúc có vẻ nhỏ nhưng mọi thay đổi đều cần sửa nhiều module, đó là tín hiệu cần tìm coupling ngầm.

## 2. Đo cấu trúc phụ thuộc

Các chỉ số cấu trúc là điểm bắt đầu để xác định vùng cần điều tra. Chúng mô tả đồ thị dependency của source code hoặc module, không trực tiếp đo chi phí thay đổi.

### Fan-in và fan-out

- **Fan-in** là số thành phần phụ thuộc vào một thành phần.
- **Fan-out** là số thành phần mà một thành phần phụ thuộc vào.

Một module có fan-in cao có thể là abstraction dùng chung, nhưng cũng có thể là điểm thay đổi có blast radius lớn. Module có fan-out cao có thể đang điều phối quá nhiều năng lực hoặc biết quá nhiều chi tiết bên ngoài.

Ví dụ:

~~~text
       Order ----+
       Checkout -+----> Pricing Contract
       Catalog --+
       Report ---+

       Checkout ----> Payment
       Checkout ----> Inventory
       Checkout ----> Customer
       Checkout ----> Promotion
~~~

Pricing Contract có fan-in cao vì nhiều consumer cần giá. Checkout có fan-out cao vì điều phối nhiều dependency. Cả hai cần được đánh giá theo trách nhiệm, hợp đồng và tần suất thay đổi.

### Afferent và efferent coupling

Trong một số mô hình đo module/package:

- **Ca (afferent coupling)**: số module bên ngoài phụ thuộc vào module đang xét.
- **Ce (efferent coupling)**: số module bên ngoài mà module đang xét phụ thuộc vào.

Một chỉ số thường dùng để tham khảo là instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

Nếu cả Ca và Ce bằng 0, chỉ số không xác định và cần xử lý riêng trong báo cáo. I gần 0 biểu thị module có nhiều consumer phụ thuộc vào nó so với số dependency đi ra; I gần 1 biểu thị module phụ thuộc vào nhiều module khác hơn số consumer phụ thuộc vào nó.

Instability không phải điểm chất lượng. Một module domain cốt lõi có thể có Ca cao và cần hợp đồng rất ổn định. Một adapter ở rìa hệ thống có thể có Ce cao nhưng được cô lập tốt. Hãy đọc chỉ số cùng vai trò của module và chi phí thay đổi thực tế.

### CBO, dependency cycles và shared data

Một số công cụ đo **Coupling Between Objects (CBO)** hoặc số kiểu mà một lớp phụ thuộc trực tiếp. Chỉ số này giúp tìm class biết quá nhiều loại khác nhau, nhưng không thể hiện mức độ phụ thuộc về semantics hay ownership.

Các dấu hiệu cấu trúc khác:
- Dependency cycle giữa package hoặc module.
- Nhiều module import internal package của cùng một owner.
- Nhiều thành phần ghi vào cùng một bảng hoặc mutable object.
- Một interface công khai phơi bày nhiều kiểu SDK/ORM.
- Một thay đổi schema buộc nhiều consumer cùng cập nhật.

Cần phân biệt dependency được phép qua public contract với dependency vào implementation. Hai import có thể có cùng trọng số trong đồ thị nhưng rủi ro thay đổi rất khác nhau.

## 3. Đo thời gian sửa đổi

Thời gian sửa đổi cho biết một yêu cầu thay đổi đi từ lúc được bắt đầu đến khi có kết quả được tích hợp hoặc phát hành. Đây là bằng chứng quan trọng về chi phí coupling.

Các chỉ số có thể dùng:

- **Change lead time:** thời gian từ lúc công việc thay đổi được bắt đầu hoặc được chấp nhận theo định nghĩa của nhóm đến khi thay đổi được phát hành.
- **Active implementation time:** thời gian thực sự dành cho phân tích, sửa code và review.
- **Waiting/coordination time:** thời gian chờ owner khác, quyết định contract, môi trường hoặc lịch deploy.
- **Change amplification:** số module, package, repository hoặc service phải sửa cho một yêu cầu.
- **Rework rate:** phần công việc phải sửa lại vì thay đổi lan sang consumer hoặc contract chưa rõ.
- **Parallel release dependency:** số thành phần cần phát hành đồng bộ để một thay đổi có hiệu lực.

Cần định nghĩa mốc bắt đầu và kết thúc nhất quán. Nếu nhóm này đo từ lúc ticket được tạo, nhóm khác đo từ commit đầu tiên, số liệu không thể so sánh trực tiếp.

### Change amplification

Có thể bắt đầu bằng một phép đếm đơn giản:

\[
A = \text{số module phải thay đổi để hoàn thành một yêu cầu}
\]

Ví dụ một thay đổi quy tắc tính giá cần sửa Pricing, Order, Checkout, Report và hai consumer API, thì số module bị chạm là 5 nếu các consumer API nằm trong hai module riêng. Con số này không tự nói thay đổi có tệ hay không; cần biết các module đó có thực sự phải đổi contract hay chỉ cập nhật test/adapter.

Nên phân loại:
- Module thay đổi implementation.
- Consumer thay đổi do contract thay đổi.
- Module chỉ cập nhật test hoặc fixture.
- Module phải thay đổi vì truy cập internal detail.
- Module phải thay đổi vì migration dữ liệu hoặc rollout.

Phân loại giúp phân biệt một thay đổi có phạm vi hợp lý với coupling lan truyền.

### Ví dụ về thời gian và phạm vi

Một thay đổi trước đây cần:
- 2 ngày để xác định consumer bị ảnh hưởng.
- 3 ngày để sửa 4 module.
- 2 ngày chờ nhóm khác xác nhận API.
- 1 ngày để deploy theo thứ tự.

Sau khi tạo một Pricing contract ổn định và chuyển consumer sang adapter, thay đổi tương đương có thể cần:
- Nửa ngày sửa implementation.
- Một ngày review và chạy contract tests.
- Không cần sửa consumer hoặc deploy đồng thời.

Đây là bằng chứng tốt hơn việc chỉ báo rằng số import giữa các module đã giảm. Tuy vậy, phải so sánh các thay đổi có độ phức tạp và rủi ro tương đương.

## 4. Đo phạm vi và chi phí kiểm thử

Coupling thường thể hiện qua phạm vi kiểm thử cần thiết để tự tin thay đổi một thành phần. Nếu sửa một module nhỏ mà phải chạy toàn bộ hệ thống, chờ nhiều môi trường hoặc sửa hàng loạt test của consumer, cần tìm hiểu vì sao ranh giới chưa bảo vệ được hợp đồng.

Các tín hiệu cần quan sát:

- Số module hoặc package có test bị ảnh hưởng.
- Số test phải chạy cho một thay đổi.
- Thời gian feedback từ test nhanh nhất đến bộ test bắt buộc hoàn tất.
- Thời gian chờ môi trường integration hoặc test data.
- Tỷ lệ test flaky và số lần rerun.
- Số lỗi contract phát hiện trước khi merge.
- Số lỗi tương thích bị phát hiện sau khi deploy.
- Số consumer cần cập nhật fixture hoặc mock sau thay đổi nội bộ.

### Phân biệt test scope và test duration

Một test suite lớn có thể chạy nhanh nhờ parallelization; một test suite nhỏ có thể rất chậm do chờ hệ thống ngoài. Vì vậy nên đo cả:
- **Scope:** bao nhiêu test/module/service được kích hoạt.
- **Duration:** mất bao lâu để có feedback.
- **Stability:** test có cho kết quả nhất quán không.
- **Diagnostic quality:** khi fail, có xác định được contract hoặc component vi phạm không.

Ví dụ, một thay đổi nội bộ của Inventory làm 25 consumer tests thất bại vì tất cả đang mock InventoryEntity. Đây là dấu hiệu kiểu nội bộ đã rò qua ranh giới. Nếu consumer tests chỉ phụ thuộc InventoryPort và vẫn pass khi schema entity đổi, phạm vi test phản ánh hợp đồng ổn định hơn.

### Phân biệt test rộng hợp lý và test rộng do coupling

Một thay đổi có thể tác động thực sự đến nhiều module, ví dụ thay đổi quy tắc thuế ảnh hưởng tính giá, hóa đơn và báo cáo. Khi đó test rộng là cần thiết.

Ngược lại, nếu thay tên cột nội bộ của Pricing cũng làm test Order, Checkout và Reporting thất bại, test scope rộng có thể phản ánh rò rỉ implementation.

Hãy xem nguyên nhân test thất bại:
- Hợp đồng công khai thực sự thay đổi?
- Consumer dựa vào kiểu hoặc schema nội bộ?
- Test fixture mô phỏng sai provider?
- Test dùng chung database state?
- Một test integration đang xác minh một workflow liên miền cần thiết?

Không nên đặt mục tiêu giảm số test chạy bằng mọi giá. Mục tiêu là chọn đúng test dựa trên hợp đồng và rủi ro.

## 5. Đo thời gian chẩn đoán và khả năng cô lập lỗi

Coupling không chỉ làm thay đổi khó hơn; nó còn làm lỗi khó định vị hơn. Một request có thể đi qua nhiều service, nhiều queue và nhiều lớp adapter. Nếu thiếu correlation ID, trace và ownership rõ, nhóm vận hành phải lần theo log rời rạc.

Các chỉ số hữu ích:

- **Time to detect:** từ lúc lỗi bắt đầu đến khi hệ thống hoặc người vận hành nhận ra.
- **Time to isolate:** từ lúc phát hiện đến khi xác định được thành phần hoặc ranh giới gây lỗi.
- **MTTR (Mean Time to Restore/Recover):** thời gian trung bình để khôi phục dịch vụ theo định nghĩa vận hành của tổ chức.
- **Alert fan-out:** số nhóm hoặc service nhận cảnh báo cho một sự cố.
- **Trace fan-out:** số span hoặc dependency hop cần xem để hiểu một request.
- **Unknown ownership rate:** tỷ lệ incident mà không rõ team hoặc component chịu trách nhiệm.
- **Cross-service diagnosis count:** số service phải điều tra trước khi tìm ra nguyên nhân.

Một service có nhiều dependency vẫn có thể dễ chẩn đoán nếu mỗi ranh giới có trace context, error classification và owner rõ. Ngược lại, một ứng dụng monolith có thể khó chẩn đoán nếu các module ghi chung log không có correlation hoặc cùng sửa shared state.

### Dùng trace để tìm đường phụ thuộc thực tế

Một distributed trace có thể cho thấy:

~~~text
HTTP request
  |
  +-- Checkout (120 ms)
       |
       +-- Pricing (20 ms)
       |
       +-- Inventory (timeout 2 s)
       |     |
       |     +-- Stock database (1.8 s)
       |
       +-- Payment (80 ms)
~~~

Nếu một request chậm do Inventory timeout, trace giúp xác định dependency nào chi phối latency. Khi đó cần xem thêm:
- Inventory có đang bị gọi quá nhiều lần không?
- Checkout có retry chồng lặp không?
- Contract có timeout/deadline rõ không?
- Có thể trả trạng thái pending hoặc dùng workflow bất đồng bộ không?
- Lỗi thuộc Inventory, database hay cách consumer sử dụng API?

Không nên suy ra rằng phải xóa dependency chỉ vì trace có nhiều hop. Cần phân biệt số hop cần thiết với giao tiếp vụn, vòng lặp retry và dependency không có fallback.

## 6. Bảng đối chiếu: chỉ số nào đi cùng triệu chứng nào?

Bảng dưới đây giúp nối dấu hiệu cấu trúc với bằng chứng từ thay đổi, kiểm thử và chẩn đoán.

| Chỉ số cấu trúc | Dấu hiệu khi thay đổi | Dấu hiệu kiểm thử | Dấu hiệu chẩn đoán | Hướng điều tra |
|---|---|---|---|---|
| Fan-in cao | Một thay đổi nhỏ ảnh hưởng nhiều consumer | Nhiều contract tests phải cập nhật | Một lỗi lan tới nhiều luồng | Kiểm tra contract stability và compatibility |
| Fan-out cao | Sửa một use case cần phối hợp nhiều owner | Integration suite rộng, nhiều fixture | Trace có nhiều dependency hop | Xem lại orchestration và cohesion |
| CBO cao | Một class đổi kéo theo nhiều kiểu khác đổi | Unit tests cần nhiều mocks | Stack trace đi qua nhiều abstraction | Tách trách nhiệm và port theo capability |
| Dependency cycle | Thay đổi cần build/deploy theo nhóm | Test setup khó cô lập module | Ownership incident không rõ | Loại vòng và xác định owner |
| Shared database writes | Migration gây sửa nhiều service | Integration tests dùng chung state | Khó xác định ai ghi dữ liệu sai | Chuyển write authority về owner |
| Leaked SDK types | Nâng SDK lan ra nhiều package | Consumer tests vỡ vì kiểu vendor | Error handling phân tán | Bọc SDK ở adapter và map lỗi |
| Temporal dependency | Chờ deploy hoặc khởi động theo thứ tự | Test phải sleep hoặc flaky | Timeout và race khó tái hiện | Công bố readiness, deadline và clock |
| Shared mutable state | Thay đổi một nơi gây side effect nơi khác | Test phụ thuộc thứ tự chạy | Lỗi không tái hiện ổn định | Encapsulate state và ownership |

Bảng này là công cụ tạo giả thuyết, không phải kết luận tự động. Một dấu hiệu có thể có nhiều nguyên nhân. Ví dụ test flaky có thể do test data dùng chung, scheduler hoặc môi trường chứ không nhất thiết do coupling kiến trúc.

## 7. Đọc tổ hợp chỉ số thay vì một con số riêng lẻ

Một số tổ hợp thường cho tín hiệu rõ hơn:

**Fan-in cao + thời gian sửa dài + nhiều consumer phải đổi.** Có thể contract của module trung tâm không ổn định hoặc đang phơi bày implementation. Hãy xem consumer nào thực sự cần thay đổi và có thể thêm compatibility layer hay không.

**Fan-in cao + implementation thay đổi thường xuyên + consumer tests vẫn ổn định.** Có thể ranh giới đang làm đúng nhiệm vụ: nhiều consumer dùng một contract ổn định trong khi owner thay implementation. Không nên giảm fan-in chỉ vì con số cao.

**Fan-out cao + change amplification cao + thời gian chờ nhiều owner lớn.** Có thể use case đang điều phối quá nhiều năng lực hoặc ranh giới nghiệp vụ chưa phù hợp. Xem xét workflow orchestration, event hoặc tách capability.

**CBO thấp + diagnosis time cao + nhiều incident không rõ owner.** Coupling có thể nằm trong shared state, cấu hình, event semantics hoặc runtime dependency mà đồ thị import không thể hiện.

**Test scope lớn + test duration tăng + nhiều lỗi contract sau deploy.** Có thể thiếu contract tests hoặc consumer phụ thuộc vào chi tiết nội bộ. Kiểm tra test nào đang bảo vệ public behavior và test nào chỉ khóa implementation.

**Dependency count giảm + thời gian sửa không đổi.** Có thể refactor chỉ di chuyển dependency hoặc thêm abstraction không làm giảm số consumer phải phối hợp. Đánh giá lại kết quả theo change data.

## 8. Thiết lập baseline trước khi refactor

Để biết refactor có cải thiện không, cần ghi lại trạng thái trước thay đổi.

Một baseline thực tế có thể thu thập:
- Fan-in/fan-out hoặc Ca/Ce cho các module mục tiêu.
- Số dependency cycle và shared data access.
- Số module/file/owner bị chạm trong các thay đổi gần đây.
- Median và p75/p90 change lead time theo loại thay đổi.
- Thời gian test feedback và tỷ lệ flaky.
- Số consumer contract tests bị ảnh hưởng.
- Time to isolate và MTTR của incident liên quan.
- Số lần phải deploy đồng thời hoặc chờ rollout dependency.

Không cần thu thập mọi chỉ số cho toàn bộ codebase ngay lập tức. Chọn một vùng có dấu hiệu rõ, xác định một số loại thay đổi đại diện và thu thập đủ dữ liệu để so sánh.

### Chuẩn hóa dữ liệu

So sánh hai thay đổi chỉ hợp lý khi chúng tương đương ở mức đủ dùng. Hãy ghi nhận:
- Độ phức tạp nghiệp vụ.
- Số yêu cầu và điều kiện acceptance.
- Mức độ rủi ro hoặc yêu cầu bảo mật.
- Số consumer thực sự bị ảnh hưởng.
- Số nhóm tham gia.
- Thay đổi có cần migration dữ liệu hay không.
- Thay đổi có phụ thuộc release window hoặc phê duyệt bên ngoài không.

Một migration lớn sẽ mất lâu hơn một thay đổi copy nhỏ ngay cả khi coupling tốt. Không điều chỉnh theo độ phức tạp sẽ khiến nhóm quy nhầm mọi chênh lệch thời gian cho kiến trúc.

## 9. Thiết kế phép đo trước và sau thay đổi

Một phép đo hữu ích cần có:
1. **Phạm vi:** module hoặc ranh giới nào đang được đánh giá.
2. **Giả thuyết:** loại coupling nào được cho là làm tăng chi phí.
3. **Chỉ số chính:** ví dụ số consumer phải sửa hoặc time to isolate.
4. **Chỉ số bảo vệ:** ví dụ defect rate, latency, test reliability hoặc data consistency.
5. **Khoảng quan sát:** đủ số thay đổi tương đương trước và sau refactor.
6. **Điều kiện so sánh:** cùng cách định nghĩa, công cụ và quy trình đo.

Ví dụ giả thuyết:

> Nếu Order chỉ phụ thuộc InventoryPort thay vì InventoryRepository nội bộ, thay đổi schema tồn kho sẽ không cần sửa Order và không làm tăng phạm vi contract tests của Order.

Chỉ số chính:
- Số thay đổi schema Inventory cần sửa Order.
- Số consumer test bị ảnh hưởng.
- Thời gian từ lúc thay schema đến khi có thể phát hành.

Chỉ số bảo vệ:
- Inventory behavior tests vẫn pass.
- Contract tests của Order vẫn pass.
- Không tăng lỗi tồn kho hoặc sai lệch reservation.
- Latency và error rate của luồng reserve không xấu đi.

Sau refactor, hãy theo dõi nhiều thay đổi schema hoặc implementation thực tế. Một lần deploy thành công chưa đủ để kết luận ranh giới đã ổn định.

## 10. Ví dụ tổng hợp: module Pricing có nhiều consumer

Giả sử Pricing được gọi bởi Checkout, Catalog, Promotion và Reporting. Trước refactor, các consumer import PriceEntity và gọi PricingRepository để tự tính giá.

Bằng chứng ban đầu:

| Bằng chứng | Trước refactor |
|---|---:|
| Consumer phụ thuộc entity/repository nội bộ | 4 module |
| Module bị chạm khi đổi schema giá | 4 |
| Contract test độc lập | Chưa có |
| Test cần chạy để an tâm | Toàn bộ integration suite |
| Thời gian xác định consumer ảnh hưởng | 1–2 ngày |
| Số nhóm cần phối hợp | 3 |

Nhóm tạo PricingQuery contract trả về PriceQuote với currency, amount, applied rules và version cần thiết. Pricing giữ quyền sở hữu tính giá; consumer không import entity hoặc repository. Adapter và contract tests xác nhận semantics.

Sau một số lần thay implementation:

| Bằng chứng | Sau refactor |
|---|---:|
| Consumer phụ thuộc entity/repository nội bộ | 0 |
| Module consumer cần sửa khi đổi schema nội bộ | 0 trong các thay đổi quan sát |
| Contract tests độc lập | Có |
| Test cần chạy | Pricing tests và contract suite liên quan |
| Thời gian xác định consumer ảnh hưởng | Vài phút qua catalog/CI |
| Số nhóm cần phối hợp | 1 owner, trừ khi contract đổi |

Đây là ví dụ minh họa, không phải số liệu chuẩn. Điều quan trọng là số liệu sau refactor phải đến từ các thay đổi thật và cùng cách đo. Nếu contract thay đổi ngữ nghĩa, consumer vẫn có thể cần sửa; mục tiêu là tránh lan truyền khi implementation nội bộ đổi.

## 11. Đối chiếu thời gian sửa với thời gian kiểm thử

Thời gian tổng của một thay đổi có thể được chia thành các phần:

\[
T_{total} = T_{analysis} + T_{implementation} + T_{review} + T_{test} + T_{coordination} + T_{release}
\]

Đây là mô hình phân tích đơn giản; trong thực tế một số giai đoạn chạy song song hoặc chồng lấp. Dù vậy, việc ghi lại từng thành phần giúp tìm đúng nơi mất thời gian.

Ví dụ:
- Tỷ lệ test duration tăng nhưng active implementation không tăng: có thể suite quá rộng hoặc môi trường test chậm.
- Coordination time tăng: có thể nhiều owner hoặc release dependency.
- Analysis time tăng: có thể thiếu contract catalog, ownership hoặc trace.
- Rework tăng: có thể semantics của contract chưa rõ hoặc test không bao phủ behavior.
- Release time tăng: có thể phải deploy theo thứ tự hoặc chờ consumer migration.

Không nên chỉ dùng tổng lead time. Hai thay đổi có cùng lead time nhưng nguyên nhân khác nhau sẽ cần giải pháp khác nhau.

## 12. Đối chiếu test failures với thay đổi contract

Một thay đổi nội bộ có thể làm test consumer thất bại vì:
- Consumer đang import kiểu nội bộ.
- Mock của consumer mô phỏng implementation thay vì public behavior.
- Contract tests ghi nhận một hành vi thực sự đã thay đổi.
- Fixture hoặc shared database state khiến test phụ thuộc nhau.
- Version của contract schema chưa được đồng bộ.

Hãy phân loại test failure:
- **Contract regression:** provider vi phạm cam kết đã công bố.
- **Consumer migration required:** contract đã thay đổi có chủ đích và consumer cần nâng cấp.
- **Implementation leakage:** consumer phụ thuộc chi tiết không thuộc hợp đồng.
- **Test coupling:** test phụ thuộc dữ liệu hoặc thứ tự không ổn định.
- **Environment failure:** lỗi do môi trường, mạng hoặc dịch vụ test.

Nếu mọi test failure đều được gọi là regression, nhóm có thể giữ lại implementation cũ không cần thiết. Nếu mọi failure đều bị bỏ qua như test flaky, contract có thể bị phá mà không ai nhận ra.

## 13. Đối chiếu chẩn đoán với ranh giới ownership

Thời gian chẩn đoán dài có thể đến từ nhiều nguyên nhân:
- Không biết service nào sở hữu dữ liệu.
- Log không có correlation ID xuyên qua các ranh giới.
- Error code không phân biệt lỗi provider và lỗi nghiệp vụ.
- Consumer retry che khuất lỗi đầu tiên.
- Nhiều module cùng ghi shared state.
- Alert chỉ báo symptom ở consumer thay vì root cause ở provider.
- Không có dashboard hoặc runbook của owner.

Để đo và cải thiện:
- Ghi correlation/trace ID xuyên qua request và message.
- Gắn service/module owner vào catalog.
- Phân loại error theo contract.
- Theo dõi dependency latency và timeout riêng.
- Đo thời gian từ alert đến component isolation.
- Ghi nhận số lần incident cần nhiều nhóm cùng điều tra.
- Kiểm tra blast radius và hành vi fallback.

Một ranh giới tốt không có nghĩa consumer không bao giờ nhận lỗi provider. Nó giúp consumer biết lỗi thuộc loại nào, owner nào chịu trách nhiệm và hành vi tiếp theo là retry, fallback, pending hay trả lỗi.

## 14. Các chỉ số có thể gây hiểu nhầm

Chỉ số coupling dễ bị tối ưu sai nếu biến chúng thành mục tiêu độc lập.

**Giảm số import bằng cách tạo một Shared package.** Dependency count của module có thể giảm nhưng tất cả vẫn phụ thuộc vào package trung gian thay đổi thường xuyên.

**Giảm test scope bằng cách bỏ test.** Thời gian pipeline ngắn hơn nhưng rủi ro defect và chi phí incident tăng.

**Giảm change amplification bằng cách gộp nhiều module.** Số module bị chạm giảm nhưng module lớn hơn, nhiều owner và lý do thay đổi có thể trộn lẫn.

**Giảm MTTR bằng cách restart service nhanh.** Dịch vụ có thể phục hồi tạm thời nhưng root cause chưa được xác định, lỗi lặp lại.

**Giảm fan-out bằng cách gọi một aggregator.** Số dependency trực tiếp giảm nhưng aggregator có thể trở thành nơi chứa logic và coupling của nhiều miền.

**Giảm lead time bằng cách bỏ review hoặc rollout.** Tốc độ tăng nhưng chất lượng và khả năng kiểm soát rủi ro suy giảm.

Do đó, luôn đặt chỉ số chính cạnh chỉ số bảo vệ. Ví dụ giảm test duration phải đi cùng defect rate, contract coverage và escaped failures. Giảm change amplification phải đi cùng correctness, data consistency và số lần deploy đồng bộ.

## 15. Chọn ngưỡng và xu hướng thay vì ngưỡng phổ quát

Không có ngưỡng fan-in, CBO hoặc change lead time nào phù hợp cho mọi module. Một domain contract dùng chung có thể có fan-in rất cao mà vẫn ổn định. Một adapter ít consumer có thể có risk cao nếu nó sở hữu credential hoặc thực hiện tác dụng phụ quan trọng.

Nên dùng:
- Baseline riêng cho module hoặc nhóm module tương đồng.
- Xu hướng theo thời gian thay vì một snapshot.
- Phân vị p50/p75/p90 thay vì chỉ trung bình khi dữ liệu lệch.
- So sánh theo loại thay đổi.
- Ngưỡng cảnh báo để điều tra, không phải tự động kết luận kiến trúc sai.
- Mục tiêu cải thiện có thời hạn và owner.

Nếu số lượng thay đổi ít, đừng diễn giải một giá trị trung bình như bằng chứng mạnh. Ghi rõ số mẫu, khoảng quan sát và các ngoại lệ lớn.

## 16. Quy trình đối chiếu chỉ số trong một lần đánh giá

Có thể dùng quy trình sau khi review một module:

1. **Xác định ranh giới:** mô tả capability, owner, consumer và public contract.
2. **Thu thập cấu trúc:** fan-in, fan-out, Ca/Ce, cycles, CBO và shared data access.
3. **Chọn thay đổi đại diện:** lấy một số change request gần đây, phân loại độ phức tạp.
4. **Đo thời gian:** tách analysis, implementation, review, test, coordination và release.
5. **Đo change amplification:** ghi module, file, consumer và owner bị chạm.
6. **Đo kiểm thử:** test scope, duration, flaky rate, contract failure và escaped defect.
7. **Đo chẩn đoán:** time to detect, time to isolate, MTTR và số service/team tham gia.
8. **Đối chiếu:** tìm tổ hợp chỉ số cho thấy dependency đang tạo chi phí.
9. **Đặt giả thuyết:** nêu rõ ranh giới hoặc contract nào cần thay đổi và kết quả kỳ vọng.
10. **Thử thay đổi nhỏ:** refactor một capability hoặc một consumer path trước.
11. **Đo lại:** dùng cùng định nghĩa và loại thay đổi tương đương.
12. **Quyết định:** tiếp tục, điều chỉnh hoặc dừng refactor dựa trên bằng chứng và chỉ số bảo vệ.

Không nên bắt đầu bằng việc đặt mục tiêu “giảm fan-out 20%” nếu chưa biết fan-out đang gây hậu quả gì. Hãy bắt đầu từ một vấn đề quan sát được như thay đổi schema phải sửa nhiều consumer hoặc lỗi provider mất quá lâu để định vị.

## 17. Mẫu bảng theo dõi

Một bảng theo dõi đơn giản có thể chứa:

| Trường | Nội dung |
|---|---|
| Module/Boundary | Thành phần hoặc hợp đồng được đánh giá |
| Owner | Người/nhóm chịu trách nhiệm |
| Change ID | Định danh thay đổi đại diện |
| Change type | Internal implementation, contract, schema, behavior, operational |
| Structural metrics | Fan-in, fan-out, Ca, Ce, cycles |
| Change impact | Số module/file/consumer/owner bị chạm |
| Change time | Analysis, implementation, coordination, test, release |
| Test impact | Scope, duration, flaky rate, contract failures |
| Diagnosis | Time to isolate, MTTR, trace/alert fan-out |
| Risk guardrails | Defects, latency, data consistency, rollback |
| Evidence | PR, CI run, trace, incident hoặc release record |
| Decision | Refactor, monitor, accept, hoặc không thay đổi |
| Review date | Ngày xem xét lại |

Dữ liệu phải có nguồn và định nghĩa. Ví dụ, “time to isolate = 40 phút” cần nêu mốc bắt đầu là alert đầu tiên và mốc kết thúc là lúc xác định owner/root cause. Nếu không, người đọc không thể so sánh giữa các incident.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng fan-in/fan-out làm điểm chất lượng duy nhất | Refactor nhầm abstraction dùng chung ổn định | Đối chiếu với change impact và contract stability |
| So sánh thay đổi không cùng độ phức tạp | Kết luận sai về thời gian sửa | Phân loại và chuẩn hóa change sample |
| Chỉ đo tổng lead time | Không biết thời gian mất ở đâu | Tách active, wait, test và release time |
| Xem test suite lớn là coupling xấu | Có thể bỏ test cần thiết | Đánh giá scope, duration, risk và failure reason |
| Giảm test bằng cách bỏ assertion | Pipeline nhanh nhưng defect tăng | Theo dõi escaped defect và contract coverage |
| Chỉ đo MTTR trung bình | Che giấu sự cố hiếm nhưng nghiêm trọng | Xem phân vị, mức độ và time to isolate |
| Đếm dependency trực tiếp mà bỏ qua shared data | Bỏ sót coupling ngầm | Kiểm tra ownership, write path và runtime trace |
| Kết luận từ một lần deploy | Bằng chứng không đủ | Theo dõi nhiều thay đổi tương đương |
| Đặt ngưỡng giống nhau cho mọi module | Phạt sai các module có vai trò khác nhau | Baseline theo vai trò và xu hướng |
| Tối ưu chỉ số mà không có guardrail | Chuyển chi phí sang defect hoặc vận hành | Dùng chỉ số bảo vệ và review định kỳ |

## 19. Checklist review

Khi đối chiếu coupling metrics với khả năng thay đổi, hãy hỏi:

- [ ] Đã xác định rõ module, capability, owner và consumer chưa?
- [ ] Fan-in/fan-out/Ca/Ce có được đọc theo vai trò của module không?
- [ ] Có dependency cycle, shared mutable state hoặc shared write path không?
- [ ] Đã đo số module, file, consumer và owner bị chạm cho mỗi thay đổi chưa?
- [ ] Change lead time được định nghĩa thống nhất và tách thời gian chờ chưa?
- [ ] Test scope và test duration có được đo riêng không?
- [ ] Flaky rate, contract failure và escaped defect có được theo dõi không?
- [ ] Có phân biệt test rộng do rủi ro thật với test rộng do implementation leakage không?
- [ ] Time to detect, time to isolate và MTTR có mốc đo rõ không?
- [ ] Trace và log có đủ correlation để tìm dependency gây lỗi không?
- [ ] Baseline trước refactor có đủ mẫu và được chuẩn hóa theo độ phức tạp không?
- [ ] Có giả thuyết và chỉ số bảo vệ cho thay đổi kiến trúc không?
- [ ] Sau refactor đã đo lại bằng cùng định nghĩa chưa?
- [ ] Kết luận có dựa trên nhiều bằng chứng thay vì một con số riêng lẻ không?

## Kết luận

Chỉ số cấu trúc cho thấy dependency nằm ở đâu; thời gian sửa đổi, phạm vi kiểm thử và thời gian chẩn đoán cho biết dependency đó đang tạo chi phí nào. Hãy kết hợp fan-in/fan-out, Ca/Ce, cycles và shared data với change amplification, lead time, test scope, flaky rate, time to isolate và MTTR. Định nghĩa cách đo nhất quán, so sánh các thay đổi tương đương và giữ chỉ số bảo vệ như defect rate, latency và tính nhất quán dữ liệu. Nếu số import giảm nhưng thời gian sửa, kiểm thử và chẩn đoán không cải thiện, cần xem lại giả thuyết refactor. Mục tiêu của đo lường không phải tối ưu một con số mà là xác định ranh giới nào đang cản trở thay đổi, kiểm chứng cải thiện bằng dữ liệu thực tế và duy trì khả năng thay đổi độc lập theo thời gian.
