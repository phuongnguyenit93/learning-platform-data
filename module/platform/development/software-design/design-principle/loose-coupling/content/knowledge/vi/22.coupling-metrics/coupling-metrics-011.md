# Chọn mục tiêu cải tiến dựa trên rủi ro thay vì tối ưu một con số

**Chương:** Đo lường liên kết  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi đánh giá coupling, nhóm phát triển thường nhìn vào các con số như CBO, fan-in, fan-out, số dependency hoặc số chu trình trong dependency graph. Những chỉ số này giúp phát hiện nơi đáng xem xét, nhưng chúng không tự cho biết nơi nào cần refactor trước. Một class có CBO cao có thể là orchestrator hợp lý, còn một class chỉ phụ thuộc vào ba kiểu có thể tạo rủi ro lớn nếu cả ba đều là SDK biến động, nằm trên đường thanh toán và không có hợp đồng lỗi ổn định.

Nếu đặt mục tiêu “giảm CBO xuống dưới 10” cho mọi class, nhóm có thể tách lớp theo cách làm tăng số abstraction, chuyển dependency qua một facade khổng lồ hoặc dùng `Object` để che giấu kiểu. Báo cáo metric đẹp hơn nhưng chi phí thay đổi và rủi ro vận hành không giảm. Cải tiến coupling cần bắt đầu từ rủi ro cụ thể: điều gì có thể thay đổi, khả năng thay đổi xảy ra bao nhiêu, tác động tới ai, mức độ khó phát hiện/phục hồi ra sao và có biện pháp nào giảm rủi ro hiệu quả nhất.

Bài học này trình bày cách kết hợp metric cấu trúc với change history, ownership, runtime traces, incident và contract tests để chọn mục tiêu cải tiến. Trọng tâm là ưu tiên hotspot theo rủi ro và kết quả mong muốn, không tối ưu một con số độc lập. Điều đó phù hợp với mục tiêu của `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`: giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng.

## 1. Metric là tín hiệu để điều tra, không phải mục tiêu cuối

Các metric coupling mô tả những góc nhìn khác nhau:

- **CBO/distinct type count:** một class tham chiếu tới bao nhiêu kiểu hoặc class khác theo quy tắc đếm đã chọn;
- **fan-out/Ce:** một package hoặc module phụ thuộc ra bao nhiêu thành phần;
- **fan-in/Ca:** có bao nhiêu thành phần phụ thuộc vào một package hoặc module;
- **instability:** tỷ lệ giữa dependency đi ra và tổng dependency vào/ra theo một mô hình đo;
- **dependency cycles:** các nhóm package/module tạo thành vòng phụ thuộc.

Các con số này mô tả cấu trúc tĩnh. Chúng không trực tiếp đo khả năng một dependency thay đổi, xác suất lỗi, mức độ quan trọng của luồng nghiệp vụ, thời gian phục hồi hoặc số consumer thực sự bị ảnh hưởng.

Ví dụ, một lớp có 14 dependency qua các port nhỏ, ổn định và có contract tests có thể dễ thay đổi hơn một lớp có 4 dependency trực tiếp tới SDK thanh toán, shared database, global configuration và một service không có owner rõ ràng. Số lượng không thể hiện toàn bộ semantics và operational coupling.

Vì vậy, hãy dùng metric để tìm nơi cần đặt câu hỏi. Mục tiêu cải tiến phải mô tả một rủi ro cần giảm hoặc một khả năng thay đổi cần cải thiện, ví dụ:

- thay SDK thanh toán mà không sửa application/domain layer;
- đổi schema persistence mà không làm thay đổi response API;
- thêm consumer mới cho event mà không phải sửa producer;
- ngăn một dependency tùy chọn làm hỏng luồng nghiệp vụ cốt lõi;
- loại bỏ chu trình package đang khiến build và release phải phối hợp;
- giảm số module phải sửa cùng nhau khi thay đổi một quy tắc.

## 2. Định nghĩa rủi ro coupling

Coupling trở thành rủi ro khi thay đổi hoặc sự cố ở một thành phần có khả năng lan sang thành phần khác, gây chi phí hoặc tác động đáng kể. Một cách phân tích hữu ích là xem xét bốn yếu tố:

1. **Khả năng xảy ra:** dependency hoặc hợp đồng có thường xuyên thay đổi, lỗi hoặc bị thay thế không?
2. **Tác động:** nếu thay đổi xảy ra, có bao nhiêu consumer, luồng nghiệp vụ hoặc dữ liệu bị ảnh hưởng?
3. **Khả năng phát hiện và phục hồi:** lỗi có được test/monitoring phát hiện sớm không; rollback hoặc khôi phục có khó không?
4. **Chi phí phối hợp:** cần bao nhiêu nhóm, module, release hoặc migration cùng tham gia?

Một dependency có thể không thay đổi thường xuyên nhưng vẫn có rủi ro cao nếu tác động của một lần thay đổi rất lớn và không có cách phục hồi an toàn. Ngược lại, một dependency thay đổi thường xuyên nhưng có contract ổn định, adapter cô lập và test đầy đủ có thể có rủi ro thấp hơn.

### 2.1. Xem khả năng xảy ra

Các bằng chứng có thể giúp đánh giá khả năng thay đổi hoặc lỗi:

- số lần dependency/API/schema thay đổi trong một khoảng thời gian;
- tần suất release của thư viện hoặc provider;
- lịch sử breaking changes;
- số pull request thường phải sửa đồng thời các module;
- tần suất lỗi, timeout hoặc incident của dependency;
- thay đổi ownership hoặc roadmap của nhà cung cấp;
- cấu hình hoặc feature flag thường xuyên được điều chỉnh.

Không nên dùng số lần commit như một đại diện tuyệt đối cho xác suất. Một module có nhiều commit do format hoặc refactor nhỏ không nhất thiết rủi ro hơn module ít commit nhưng chứa logic thanh toán quan trọng. Cần xem loại thay đổi và bối cảnh.

### 2.2. Xem tác động

Đánh giá tác động theo những gì có thể bị ảnh hưởng:

- số consumer trực tiếp và gián tiếp;
- số workflow nghiệp vụ phụ thuộc;
- mức độ quan trọng của dữ liệu hoặc giao dịch;
- phạm vi người dùng và khu vực bị ảnh hưởng;
- khả năng vi phạm bảo mật, tính đúng đắn hoặc tính nhất quán;
- số hệ thống ngoài cần phối hợp;
- khả năng gây gián đoạn hoặc mất dữ liệu.

Fan-in cao có thể báo hiệu nhiều consumer, nhưng cần kiểm tra consumer nào thực sự hoạt động và mức độ quan trọng của chúng. Một package được nhiều module test hoặc công cụ nội bộ tham chiếu không có cùng tác động với một API dùng trong luồng thu tiền.

### 2.3. Xem khả năng phát hiện và phục hồi

Hai thay đổi có tác động tiềm năng giống nhau nhưng rủi ro thực tế khác nhau nếu một bên có kiểm thử và rollback tốt hơn.

Hãy xem:

- có unit/contract/integration tests bao phủ hợp đồng không;
- có monitoring cho error rate, latency và trạng thái workflow không;
- có correlation ID và trace để xác định phạm vi lỗi không;
- có thể rollback độc lập hay phải release nhiều module cùng lúc;
- dữ liệu đã migrate có thể khôi phục hoặc backfill không;
- có idempotency, retry có giới hạn và reconciliation không;
- consumer cũ có thể tiếp tục chạy trong giai đoạn chuyển tiếp không.

Thiếu khả năng phát hiện hoặc phục hồi làm tăng tác động của một thay đổi dù metric cấu trúc không đổi.

### 2.4. Xem chi phí phối hợp

Một thay đổi nhỏ nhưng yêu cầu nhiều nhóm đồng bộ lịch release có thể là dấu hiệu hợp đồng chưa ổn định hoặc ownership chưa rõ. Theo dõi số module/nhóm phải sửa, số version phải phát hành cùng nhau và số migration cần phối hợp.

Không phải mọi phối hợp đều là vấn đề. Thay đổi một business rule cốt lõi có thể hợp lý khi cần nhiều module cùng cập nhật. Rủi ro nằm ở sự phối hợp không cần thiết do implementation bị lộ hoặc hợp đồng không có compatibility strategy.

## 3. Ưu tiên theo rủi ro thay vì xếp hạng metric

Một cách đơn giản để tổ chức thảo luận là đánh giá khả năng xảy ra và tác động theo thang định tính, ví dụ thấp, trung bình, cao. Có thể bổ sung khả năng phát hiện/phục hồi và chi phí phối hợp để giải thích ưu tiên.

| Khả năng xảy ra | Tác động thấp | Tác động trung bình | Tác động cao |
|---|---|---|---|
| Thấp | Theo dõi | Xem xét khi có cơ hội | Lập kế hoạch giảm thiểu |
| Trung bình | Theo dõi hoặc xử lý nhỏ | Ưu tiên theo nguồn lực | Ưu tiên cao |
| Cao | Xử lý nếu chi phí thấp | Ưu tiên cao | Xử lý sớm và có kế hoạch giảm rủi ro |

Ma trận này chỉ là công cụ thảo luận. Nó không phải mô hình xác suất chính xác và không thay thế quy trình risk management của tổ chức. Khi rủi ro liên quan đến an toàn, bảo mật, pháp lý hoặc tài chính, phải áp dụng tiêu chí và owner chuyên môn tương ứng.

### 3.1. Một thang điểm tùy chọn

Nếu nhóm cần so sánh nhiều hotspot, có thể dùng thang 1–5 cho khả năng xảy ra và tác động:

\[
RiskIndex = Likelihood \times Impact
\]

Ví dụ:

| Điểm | Khả năng xảy ra | Tác động |
|---:|---|---|
| 1 | Hiếm | Giới hạn trong một thành phần không trọng yếu |
| 2 | Ít gặp | Một luồng phụ có workaround rõ |
| 3 | Có thể xảy ra | Một module hoặc một nhóm consumer bị ảnh hưởng |
| 4 | Thường xuyên | Nhiều consumer hoặc luồng nghiệp vụ quan trọng bị ảnh hưởng |
| 5 | Rất thường xuyên hoặc đã lặp lại | Có thể gây gián đoạn lớn, sai dữ liệu hoặc tác động tới giao dịch cốt lõi |

Chỉ số nhân này giúp sắp xếp cuộc thảo luận, nhưng có giới hạn:

- các mức 1–5 là thứ bậc, không phải xác suất/thiệt hại đo chính xác;
- hai rủi ro có cùng tích số có thể khác bản chất;
- một tác động cực lớn không nên bị hạ ưu tiên chỉ vì likelihood thấp;
- thiếu dữ liệu không đồng nghĩa likelihood thấp;
- không nên cộng/trộn các điểm tùy ý rồi trình bày như một số khoa học.

Hãy lưu cả lý do và độ tin cậy của đánh giá. Nếu không đủ bằng chứng, ghi `unknown` hoặc `low confidence` và lên kế hoạch thu thập dữ liệu thay vì gán điểm thấp.

### 3.2. Bổ sung chi phí cải tiến và hiệu quả giảm thiểu

Sau khi đánh giá rủi ro, xem chi phí và mức giảm rủi ro dự kiến của phương án. Một hotspot rủi ro cao có thể cần migration lớn, trong khi một thay đổi nhỏ ở adapter có thể giảm phần lớn tác động.

Có thể so sánh định tính:

| Phương án | Rủi ro giảm được | Chi phí | Ghi chú |
|---|---|---|---|
| Thêm contract tests | Tăng khả năng phát hiện breaking change | Thấp–trung bình | Không tự loại bỏ coupling |
| Thêm adapter quanh SDK | Giới hạn thay đổi vào một boundary | Trung bình | Cần error/data mapping rõ |
| Version hóa API | Giảm ép buộc consumer release đồng thời | Trung bình–cao | Cần vận hành nhiều version tạm thời |
| Tách service | Có thể tạo ownership/deployment boundary | Cao | Có thể tăng distributed/operational coupling |
| Xóa dependency không dùng | Loại bỏ coupling thực sự | Thấp | Cần xác minh không còn consumer |

Không nên chọn phương án chỉ vì nó làm metric giảm nhiều nhất. Chọn phương án giảm rủi ro quan trọng với chi phí và độ phức tạp chấp nhận được.

## 4. Kết hợp nhiều nguồn bằng chứng

Để chọn đúng mục tiêu, kết hợp số liệu cấu trúc với bằng chứng về thay đổi, runtime và ownership.

| Nguồn bằng chứng | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Static metrics | Dependency nào nhiều hoặc có hướng bất thường? | CBO, Ca/Ce, cycles, package fan-out |
| Change history | Các module nào thường phải sửa cùng nhau? | Co-change trong pull request/commit |
| Release history | Thay đổi có buộc release đồng thời? | Coordinated releases, compatibility incidents |
| Ownership | Ai sở hữu contract và implementation? | Không có owner, nhiều team sửa cùng một schema |
| Runtime traces | Dependency nào nằm trên critical path? | Synchronous fan-out, latency, timeout |
| Incident history | Coupling đã gây tác động thực tế chưa? | Cascade failure, data inconsistency, rollback |
| Test coverage | Có phát hiện breaking change trước production? | Contract test, adapter test, consumer verification |
| Operational data | Có thể phát hiện và phục hồi không? | SLO, alert, DLQ, reconciliation time |

### 4.1. Change coupling

Nếu mỗi lần đổi schema của module A đều phải sửa B, C và D, đó là tín hiệu cần điều tra. Có thể các module đang dùng chung database table, chia sẻ DTO nội bộ hoặc dựa vào semantics chưa được công bố.

Phân tích co-change có thể tìm các cặp file/module thường thay đổi cùng nhau. Tuy nhiên, tương quan không chứng minh nguyên nhân. Một yêu cầu nghiệp vụ có thể chủ động cần cập nhật nhiều thành phần. Hãy đọc pull request và lý do thay đổi trước khi kết luận coupling là không mong muốn.

### 4.2. Runtime coupling

Một module có thể có ít dependency tĩnh nhưng mỗi request lại gọi đồng bộ nhiều dịch vụ qua một gateway. Trace cho biết dependency nào nằm trên đường xử lý, fan-out thực tế, latency và lỗi. Điều này giúp nhận diện availability coupling mà CBO không thể hiện.

### 4.3. Ownership và release coupling

Nếu một hợp đồng có nhiều consumer nhưng không có owner, thay đổi thường bị trì hoãn hoặc tạo breaking change bất ngờ. Nếu nhiều service buộc phải phát hành cùng nhau vì dùng chung class hoặc database schema, có thể cần tách contract hoặc thiết kế migration tương thích.

## 5. Ví dụ: chọn giữa lớp có CBO cao và lớp có CBO thấp

Giả sử báo cáo static analysis đưa ra hai hotspot:

| Đặc điểm | `OrderWorkflowService` | `LegacyPaymentManager` |
|---|---:|---:|
| CBO theo công cụ hiện tại | 16 | 5 |
| Loại dependency | 12 port nội bộ, 4 kiểu nền tảng | 3 kiểu SDK, 1 shared config, 1 repository |
| Tần suất thay đổi | Thấp | Cao |
| Consumer bị ảnh hưởng | Một use case chính | Checkout, refund, reconciliation và batch |
| Runtime importance | Điều phối cốt lõi nhưng có test | Nằm trên critical path thanh toán |
| Test boundary | Contract tests cho port | Chủ yếu mock SDK, ít adapter tests |
| Release coordination | Có thể release độc lập | Thường phải phối hợp với provider integration |

`OrderWorkflowService` có CBO cao hơn, nhưng các dependency là port ổn định, ownership rõ và có test bảo vệ. Nó có thể là orchestrator có chủ đích. `LegacyPaymentManager` có CBO thấp hơn nhưng phụ thuộc trực tiếp vào kiểu SDK, global config và shared repository; nhiều luồng quan trọng bị ảnh hưởng khi thay đổi.

Trong tình huống này, ưu tiên hợp lý có thể là cô lập SDK và cấu hình trong payment adapter, chuẩn hóa error contract và thêm contract/integration tests cho `LegacyPaymentManager`. Không cần tách `OrderWorkflowService` chỉ để giảm CBO từ 16 xuống một ngưỡng tùy ý.

### 5.1. Mô tả mục tiêu theo rủi ro

Mục tiêu chưa đủ tốt:

> Giảm CBO của `LegacyPaymentManager` từ 5 xuống 3.

Mục tiêu tốt hơn:

> Khi nâng hoặc thay payment SDK, chỉ payment adapter và cấu hình provider cần thay đổi; checkout, refund và reconciliation tiếp tục dùng application-owned payment contract. Các lỗi decline, temporary unavailable và outcome unknown được giữ đúng semantics.

Mục tiêu thứ hai mô tả kết quả mà caller cần, phạm vi thay đổi được chấp nhận và hành vi cần bảo vệ. CBO vẫn có thể được theo dõi như tín hiệu phụ, nhưng không phải tiêu chí thành công duy nhất.

## 6. Chọn loại cải tiến theo nguyên nhân rủi ro

Không phải mọi hotspot đều cần cùng một kỹ thuật. Hãy xác định nguyên nhân trước khi chọn giải pháp.

| Nguyên nhân | Dấu hiệu | Hướng cải tiến có thể phù hợp |
|---|---|---|
| Concrete implementation leakage | Application import SDK/JPA/framework class | Port, adapter, application-owned types |
| Hợp đồng quá rộng | Caller phải biết nhiều method/kiểu không cần thiết | Interface segregation, facade theo capability |
| Shared database/schema coupling | Nhiều module đọc/ghi cùng bảng hoặc cột | Data ownership, API/event contract, migration tương thích |
| Temporal coupling | Caller phải gọi nhiều bước theo thứ tự ngầm | Workflow/state machine, API thể hiện trạng thái rõ |
| Availability coupling | Dependency tùy chọn làm hỏng request cốt lõi | Async event, timeout, fallback có giới hạn, bulkhead |
| Cycle trong dependency graph | Package/module phụ thuộc vòng | Đưa abstraction về owner phù hợp, tách module boundary |
| Semantic coupling | Cùng hiểu một enum/format/config theo quy ước ẩn | Công bố schema/contract, chuẩn hóa semantics và owner |
| Thiếu khả năng phát hiện | Breaking change chỉ phát hiện ở production | Contract tests, compatibility checks, observability |
| Ownership không rõ | Nhiều nhóm sửa cùng contract, không ai quyết định | Chỉ định owner, version policy và change process |

Một giải pháp có thể xử lý nhiều nguyên nhân, nhưng cần nêu rõ rủi ro nào được giảm. Ví dụ, event hóa một dependency có thể giảm availability coupling nhưng tăng eventual consistency và operational burden. Cần đánh giá tổng thể thay vì coi một kỹ thuật là đáp án mặc định.

## 7. Đặt mục tiêu cải tiến có thể kiểm chứng

Một mục tiêu tốt mô tả hành vi hoặc khả năng thay đổi cần đạt, bằng chứng kiểm chứng và giới hạn không được vi phạm.

### 7.1. Viết outcome trước, metric sau

Ví dụ mục tiêu:

- Thay implementation của `CustomerRepository` mà không sửa domain/application tests.
- Thay JPA entity hoặc tên cột mà response API không đổi.
- Thêm một consumer mới cho `OrderConfirmed` mà producer không cần import consumer type.
- Khi notification provider lỗi, đơn đã xác nhận vẫn giữ trạng thái đúng và notification được retry độc lập.
- Nâng SDK payment không làm kiểu SDK xuất hiện trong application/domain package.
- Xóa dependency cycle giữa hai package để build/test có thể chạy độc lập theo boundary.

Các mục tiêu này có thể được kiểm tra qua contract tests, architecture tests, integration tests và thay đổi thực tế trong một lần nâng cấp.

### 7.2. Chọn chỉ số hỗ trợ

Sau khi xác định outcome, chọn một vài chỉ số hỗ trợ có liên quan:

- số module cần sửa khi nâng SDK;
- số consumer phải release đồng thời;
- số breaking contract test;
- số dependency concrete ngoài adapter;
- số chu trình package;
- tỷ lệ request thất bại do dependency tùy chọn;
- thời gian phát hiện và phục hồi incident;
- số workflow bị pending quá thời hạn.

Không cần thu thập mọi metric. Chọn những chỉ số có thể thay đổi theo outcome và có dữ liệu đủ tin cậy.

### 7.3. Đặt guardrail

Refactor không nên làm giảm một loại coupling bằng cách tạo rủi ro nghiêm trọng khác. Guardrail có thể gồm:

- API behavior và error semantics không đổi nếu refactor thuần túy;
- latency không vượt ngân sách;
- không thêm broker/service mới nếu chưa có lý do vận hành;
- không đưa dữ liệu nhạy cảm vào event hoặc log;
- không phá backward compatibility của consumer đang được hỗ trợ;
- có rollback hoặc migration plan;
- test quan trọng vẫn chạy được ở boundary tương ứng.

## 8. Lập danh sách hotspot và xếp ưu tiên

Một backlog cải tiến coupling nên lưu cả bằng chứng và quyết định, thay vì chỉ là danh sách class có metric cao.

Ví dụ:

| Hotspot | Bằng chứng | Rủi ro chính | Hành động đề xuất | Ưu tiên |
|---|---|---|---|---|
| Payment adapter boundary | SDK types xuất hiện trong application; nhiều incident khi nâng SDK | Thay provider gây sửa nhiều consumer | Tạo port, error contract và adapter tests | Cao |
| Shared customer table | Ba module cùng ghi cột status; migration thường phải release đồng thời | Data/schema coupling | Xác định owner và API/migration transition | Cao |
| Order workflow | CBO cao nhưng port ổn định, test đầy đủ | Trách nhiệm có thể rộng nhưng chưa có bằng chứng rủi ro | Theo dõi, review cohesion | Trung bình/thấp |
| Notification consumer | Timeout email làm chậm request đặt hàng | Availability coupling | Phát event sau commit, retry riêng | Trung bình/cao |
| Utility formatter | CBO thấp, thay đổi hiếm, không có incident | Rủi ro thấp | Không ưu tiên | Thấp |

### 8.1. Chọn một lát cắt nhỏ có thể hoàn tất

Thay vì “tái cấu trúc toàn bộ payment module”, chọn một lát cắt:

1. Xác định một use case đang import SDK.
2. Viết hoặc bổ sung characterization/contract tests cho hành vi hiện tại.
3. Định nghĩa port và kiểu nội bộ chỉ cho use case đó cần.
4. Tạo adapter mapping SDK request, response và lỗi.
5. Chuyển một caller sang port và chạy tests.
6. Theo dõi phạm vi file/module phải thay đổi khi nâng SDK hoặc sửa contract.

Lát cắt nhỏ giúp kiểm chứng giả thuyết trước khi mở rộng pattern. Nếu chi phí adapter lớn hơn lợi ích và dependency ổn định, có thể dừng hoặc điều chỉnh mục tiêu.

## 9. Đánh giá trade-off trước khi chọn giải pháp

Mỗi kỹ thuật giảm coupling có thể tạo loại chi phí khác.

### 9.1. Tạo abstraction hoặc port

**Lợi ích:** che concrete implementation, cho phép fake/test và thay adapter.  
**Chi phí:** thêm interface, mapping và điểm điều phối; abstraction có thể sai nếu chỉ sao chép API SDK.

Nên tạo port khi nó thể hiện một khả năng ứng dụng cần và có ranh giới thay đổi thực sự.

### 9.2. Tách service hoặc module

**Lợi ích:** ownership, build và deployment boundary có thể rõ hơn.  
**Chi phí:** network calls, observability, deployment, data consistency và vận hành phân tán.

Không tách service chỉ vì class có nhiều dependency. Một module trong cùng process có thể cung cấp boundary tốt với chi phí thấp hơn.

### 9.3. Dùng event thay synchronous call

**Lợi ích:** consumer xử lý độc lập, giảm dependency thời gian chạy và hỗ trợ nhiều subscriber.  
**Chi phí:** eventual consistency, retry, duplicate, ordering, DLQ, outbox và workflow tracking.

Chỉ chuyển sang event khi tác vụ có thể hoàn tất sau và caller chấp nhận semantics đó. Nếu caller cần kết quả ngay, giữ call đồng bộ qua port có thể đơn giản và đúng hơn.

### 9.4. Thêm facade

**Lợi ích:** công bố một lối vào hẹp, che nhiều lớp nội bộ.  
**Chi phí:** facade có thể thành điểm tập trung quá rộng và che giấu dependency graph.

Facade nên theo capability hoặc use case, không gom mọi thao tác không liên quan vào một interface duy nhất.

## 10. Theo dõi kết quả sau cải tiến

Sau khi refactor, hãy kiểm tra outcome đã cam kết chứ không chỉ nhìn metric mới.

### 10.1. Kiểm tra phạm vi thay đổi

Trong một thay đổi dependency tiếp theo, ghi nhận:

- file/module nào phải sửa;
- consumer nào phải release;
- test nào phát hiện khác biệt;
- có cần migration hoặc phối hợp team không;
- thời gian từ phát hiện tới khắc phục.

Nếu mục tiêu là cô lập SDK, một bản nâng SDK thành công chỉ sửa adapter và configuration là bằng chứng hữu ích hơn việc CBO giảm một đơn vị.

### 10.2. Kiểm tra hợp đồng và khả năng thay thế

Chạy shared contract suite trên implementation cũ/mới nếu có thể. Xác nhận caller không dựa vào kiểu nội bộ hoặc behavior ngoài hợp đồng. Kiểm tra error mapping, idempotency và các trường hợp biên.

### 10.3. Kiểm tra runtime

Nếu mục tiêu liên quan availability hoặc latency, theo dõi trace, error rate, timeout, consumer lag và trạng thái workflow. Refactor có thể giảm synchronous coupling nhưng làm tăng queue delay; cần xác nhận trade-off có chấp nhận được.

### 10.4. Cập nhật baseline và quyết định

Ghi lại metric trước/sau, quy tắc đo, outcome, các rủi ro còn lại và lý do giữ hoặc không tiếp tục refactor. Một metric tăng không nhất thiết là thất bại nếu ranh giới và khả năng thay đổi đã tốt hơn; ngược lại, metric giảm không chứng minh rủi ro đã giảm.

## 11. Tránh gaming metric và các phản ứng sai

Khi metric trở thành KPI cứng, nhóm có thể vô tình tối ưu cách đo thay vì chất lượng thiết kế.

| Phản ứng sai | Vì sao gây hại | Cách đánh giá đúng hơn |
|---|---|---|
| Tách class chỉ để giảm CBO | Tăng số lớp và mapping mà không giảm rủi ro | Kiểm tra trách nhiệm, contract và change impact |
| Gom dependency vào một facade khổng lồ | Che số dependency, tạo abstraction tập trung | Đánh giá capability và fan-in của facade |
| Dùng `Object`, `Map` hoặc chuỗi để giảm type count | Hợp đồng yếu, lỗi chuyển sang runtime | Dùng kiểu rõ theo ngữ nghĩa caller cần |
| Chuyển mọi call sang event | Tăng consistency và vận hành phân tán | Xác định tác vụ nào thực sự có thể async |
| Tách mọi module thành service riêng | Tăng network, deployment và data coupling | Chọn boundary theo ownership và lý do thay đổi |
| Loại dependency khỏi báo cáo bằng cách đổi package | Chỉ thay cách phân loại metric | Công bố quy tắc đo và kiểm tra dependency graph |
| Đặt ngưỡng chung cho mọi loại class | Bỏ qua vai trò và bối cảnh | So sánh thành phần cùng vai trò, cùng quy tắc đo |
| Chỉ báo cáo điểm tổng | Không thấy dependency nào tạo rủi ro | Lưu danh sách, nguồn và lý do đánh giá |

Một chỉ số nên được xem là công cụ hỗ trợ quyết định. Nếu một nhóm có thể làm con số đẹp lên mà caller vẫn phải sửa cùng lúc hoặc incident vẫn lan rộng, metric đang bị dùng sai mục đích.

## 12. Ghi nhận quyết định cải tiến

Với một hotspot quan trọng, lưu một decision record ngắn để nhóm sau hiểu lý do và cách đánh giá kết quả.

Mẫu nội dung:

```text
Hotspot:
  LegacyPaymentManager

Observed evidence:
  - Provider SDK types appear in application package.
  - Checkout and refund callers change together during SDK upgrades.
  - Adapter contract tests do not cover outcome-unknown behavior.

Risk:
  A provider API change can affect several payment workflows and cause
  inconsistent retry behavior for operations whose outcome is unknown.

Target outcome:
  Provider SDK types and exceptions remain inside the payment adapter.
  Application callers use a stable payment port and error contract.

Verification:
  - Application/domain packages have no provider SDK dependency.
  - Contract tests cover decline, temporary failure and unknown outcome.
  - A provider SDK upgrade changes only adapter/configuration code.

Trade-offs and residual risks:
  - Mapping code must track provider semantics.
  - Sandbox integration tests remain necessary for provider behavior.
```

Decision record giúp phân biệt mục tiêu thực tế với metric theo dõi. Nó cũng làm rõ các rủi ro còn lại; không có refactor nào loại bỏ mọi coupling.

## 13. Quy trình chọn mục tiêu cải tiến dựa trên rủi ro

1. **Tìm hotspot bằng metric.** Dùng CBO, Ca/Ce, dependency cycles hoặc fan-out để tạo danh sách cần điều tra.
2. **Xem dependency cụ thể.** Phân loại abstraction/implementation, nội bộ/ngoài, ổn định/biến động và owner.
3. **Thu thập bằng chứng thay đổi.** Đọc change history, pull request, release coordination và incident.
4. **Xác định runtime impact.** Dùng trace, SLO, latency, failure rate và workflow state khi phù hợp.
5. **Đánh giá khả năng xảy ra và tác động.** Ghi độ tin cậy; không biến dữ liệu thiếu thành điểm rủi ro thấp.
6. **Xem khả năng phát hiện/phục hồi.** Đánh giá tests, monitoring, rollback, idempotency và reconciliation.
7. **Viết outcome cụ thể.** Mô tả caller hoặc module nào sẽ ít bị ảnh hưởng khi một thay đổi xác định xảy ra.
8. **So sánh phương án và chi phí.** Cân nhắc port/adapter, facade, module boundary, event, versioning hoặc không thay đổi.
9. **Chọn lát cắt nhỏ.** Có test, owner, guardrail và tiêu chí hoàn tất rõ.
10. **Đo lại outcome.** Theo dõi phạm vi thay đổi, consumer coordination, lỗi và khả năng thay thế; dùng metric cấu trúc như bằng chứng bổ sung.
11. **Ghi nhận rủi ro còn lại.** Cập nhật decision record và backlog khi có bằng chứng mới.

## 14. Câu hỏi review để tránh tối ưu một con số

- Metric đang đo class, package hay module; quy tắc đếm là gì?
- Dependency cụ thể nào tạo rủi ro và vì sao?
- Dependency đó thay đổi thường xuyên hay có lịch sử breaking change không?
- Nếu dependency đổi hoặc lỗi, caller, dữ liệu và workflow nào bị ảnh hưởng?
- Có bằng chứng từ change history, release, trace hoặc incident không?
- Hợp đồng có owner, version policy và contract tests không?
- Caller có cần kết quả ngay hay có thể chấp nhận event/pending state?
- Phương án có làm tăng distributed, operational hoặc semantic coupling không?
- Thành công sẽ được chứng minh bằng outcome nào ngoài metric?
- Có thể hoàn thành một lát cắt nhỏ và rollback an toàn không?

## 15. Kết luận

Mục tiêu cải tiến coupling nên xuất phát từ rủi ro thay đổi và tác động thực tế. CBO, fan-in, fan-out, instability và dependency cycles giúp tìm hotspot, nhưng không thể tự đánh giá độ ổn định của dependency, tầm quan trọng của workflow, coupling ngữ nghĩa, khả năng phục hồi hoặc chi phí phối hợp.

Hãy kết hợp metric với lịch sử thay đổi, ownership, runtime traces, incident và contract tests. Sau đó mô tả outcome cụ thể, chọn giải pháp theo nguyên nhân và kiểm chứng bằng phạm vi thay đổi, khả năng thay thế, độ tin cậy và chi phí vận hành. Một thiết kế tốt không nhất thiết có con số thấp nhất; nó giúp thay đổi được thực hiện ở đúng boundary, với caller và consumer chỉ chịu tác động đã được dự kiến.
