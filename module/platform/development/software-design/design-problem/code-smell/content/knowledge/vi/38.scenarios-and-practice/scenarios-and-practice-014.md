# Giải thích quyết định giữ nguyên một dấu hiệu theo bối cảnh và rủi ro

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao code smell là tín hiệu cần đánh giá, không phải lỗi bắt buộc phải sửa.
- Phân biệt quyết định giữ nguyên có chủ đích với việc bỏ qua vấn đề hoặc trì hoãn không có owner.
- Đánh giá một smell theo tác động, khả năng xảy ra, phạm vi ảnh hưởng, tần suất thay đổi, khả năng phát hiện và chi phí sửa.
- Đọc cấu trúc trong bối cảnh vai trò module, domain semantics, lifecycle, transaction, generated code và roadmap.
- Nhận diện trường hợp một dấu hiệu bề ngoài tồn tại nhưng rủi ro thực tế thấp hoặc được kiểm soát tốt.
- Tìm bằng chứng phản chứng trước khi đề nghị refactor.
- Chọn giữa giữ nguyên, giữ có biện pháp giảm thiểu, ghi nhận nợ có thời hạn, điều tra thêm hoặc refactor.
- Ghi quyết định bằng lập luận có thể kiểm tra: bối cảnh, evidence, trade-off, owner, trigger xem lại và điều kiện thay đổi quyết định.
- Bảo vệ quyết định giữ nguyên trong code review mà không biến nó thành miễn trừ vĩnh viễn.
- Xem lại quyết định khi caller, tần suất thay đổi, hậu quả hoặc constraint đã thay đổi.

## 1. Code smell không phải lệnh bắt buộc refactor

Code smell là một dấu hiệu cho thấy cấu trúc có thể làm code khó hiểu, khó kiểm thử hoặc khó thay đổi. Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery đều đáng chú ý, nhưng tên smell không tự mô tả mức độ rủi ro của một hệ thống cụ thể.

Một method dài trong parser ổn định có thể dễ hiểu hơn nhiều method nhỏ được chia theo từng token. Một class có nhiều collaborator có thể là application orchestrator với trách nhiệm điều phối rõ. Hai đoạn code trông giống nhau có thể thuộc hai bounded context có semantics khác nhau. Một method đọc dữ liệu từ object khác có thể đang thực hiện một quyết định cần phối hợp nhiều aggregate.

Vì vậy, câu hỏi kỹ thuật không chỉ là:

- Có smell hay không?

Mà còn là:

- Smell này gây ra chi phí hoặc rủi ro gì trong hệ thống hiện tại?
- Rủi ro có thể xảy ra trong luồng nào?
- Code có thường xuyên thay đổi không?
- Hậu quả nếu sai là gì?
- Có biện pháp nào đang kiểm soát rủi ro?
- Refactor có tạo rủi ro mới lớn hơn không?
- Điều gì sẽ khiến quyết định giữ nguyên không còn hợp lý?

**Giữ nguyên một dấu hiệu có thể là quyết định kỹ thuật hợp lý nếu có bối cảnh, bằng chứng, biện pháp kiểm soát và điều kiện xem lại rõ ràng.** Đó không phải là tuyên bố rằng code hoàn hảo; đó là quyết định về mức rủi ro chấp nhận được ở thời điểm hiện tại.

## 2. Phân biệt bốn trạng thái thường bị nhầm lẫn

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Giữ nguyên có chủ đích** | Đã đánh giá và thấy lợi ích refactor hiện thấp hơn chi phí/rủi ro | Parser có method dài nhưng grammar ổn định, thuần và được test đầy đủ |
| **Giữ nguyên có giảm thiểu** | Chưa refactor, nhưng đã bổ sung test, monitoring, guard hoặc giới hạn thay đổi | Một adapter cũ được giữ lại trong lúc migration, có contract test và owner |
| **Chấp nhận nợ có thời hạn** | Có rủi ro còn tồn tại, có người chịu trách nhiệm và trigger xem lại | Giữ duplicated rule đến khi hai consumer hoàn tất migration |
| **Bỏ qua không quản lý** | Không có đánh giá, owner, biện pháp hoặc trigger | Warning đã tồn tại nhiều release nhưng không ai biết nó có ý nghĩa gì |

Chỉ hai hoặc ba trạng thái đầu có thể là quyết định có trách nhiệm. Bỏ qua không quản lý không trở thành quyết định hợp lý chỉ vì code đã tồn tại lâu.

### 2.1. Giữ nguyên không đồng nghĩa miễn trừ

Một exception có lý do cần ghi rõ:

- Phần code nào được giữ.
- Smell hoặc rủi ro nào đã nhận diện.
- Vì sao chưa refactor.
- Bằng chứng nào hỗ trợ quyết định.
- Biện pháp nào đang giảm thiểu rủi ro.
- Ai sở hữu quyết định.
- Khi nào hoặc trong điều kiện nào phải xem lại.

Không ghi một câu chung như “legacy, do not touch”. Legacy là bối cảnh, không phải bằng chứng.

## 3. Đánh giá theo rủi ro thay vì theo độ nổi bật của metric

Một smell có thể có chỉ số rất cao nhưng hậu quả thấp; một dấu hiệu nhỏ có thể gây hậu quả lớn nếu nằm trên payment, authorization hoặc data migration path.

Một đánh giá thực dụng xem xét ít nhất sáu chiều:

### 3.1. Tác động nếu xảy ra lỗi

- Có thể làm mất hoặc sai dữ liệu không?
- Có thể tạo giao dịch trùng hoặc mất tiền không?
- Có thể bỏ qua kiểm tra quyền không?
- Có thể làm gián đoạn dịch vụ hoặc vi phạm SLA không?
- Có ảnh hưởng đến dữ liệu lịch sử, audit hoặc báo cáo không?

### 3.2. Khả năng xảy ra

- Lỗi tương tự đã từng xảy ra chưa?
- Có điều kiện kích hoạt dễ gặp không?
- Có nhiều nhánh hoặc trạng thái khó kiểm soát không?
- Test hiện tại có bao phủ trường hợp quan trọng không?
- Code có thường xuyên thay đổi không?

### 3.3. Phạm vi ảnh hưởng

- Một method hay nhiều module?
- Một request hay nhiều tenant?
- Có consumer ngoài repository không?
- Một sai lệch có lan qua event, job hoặc dữ liệu persisted không?

### 3.4. Tần suất thay đổi

Một cấu trúc phức tạp nhưng ổn định có thể tạo chi phí thấp hơn một cấu trúc đơn giản nhưng được sửa hàng ngày.

Hãy xem change history theo loại thay đổi, không chỉ đếm commit. Generated code, formatting và merge có thể làm churn tăng mà không phản ánh rủi ro bảo trì.

### 3.5. Khả năng phát hiện và phục hồi

- Test có phát hiện lỗi trước release không?
- Monitoring có nhận biết lỗi production không?
- Có rollback hoặc forward-fix không?
- Dữ liệu có thể đối soát và phục hồi không?
- Có audit trail đủ để điều tra không?

Khả năng phát hiện thấp làm rủi ro tăng, ngay cả khi xác suất xảy ra không cao.

### 3.6. Chi phí và rủi ro của refactor

- Có cần thay API, schema hoặc event không?
- Có nhiều consumer phải chuyển đổi không?
- Có thay đổi transaction, locking hoặc lifecycle không?
- Test baseline có đủ không?
- Refactor có thể tạo dependency cycle hoặc abstraction sai không?
- Có release window an toàn không?

Refactor cũng là một thay đổi có rủi ro. Không được mặc định rằng sửa smell luôn làm tổng rủi ro giảm.

## 4. Ma trận quyết định giữ nguyên hay refactor

Bảng sau là công cụ thảo luận, không phải công thức chấm điểm tuyệt đối.

| Bối cảnh | Rủi ro hiện tại | Chi phí refactor | Hướng xử lý thường hợp lý |
| --- | --- | --- | --- |
| Code ổn định, ít caller, test tốt | Thấp | Vừa/cao | Giữ nguyên, ghi lý do ngắn |
| Code ổn định nhưng hậu quả lỗi cao | Vừa/cao | Cao | Giữ có giảm thiểu, tăng kiểm chứng và lập kế hoạch |
| Code thay đổi thường xuyên, smell gây test friction | Cao dần | Vừa | Ưu tiên refactor theo lát cắt |
| Chỉ có metric cảnh báo, chưa có tác động | Chưa rõ | Chưa rõ | Điều tra hoặc theo dõi |
| Abstraction chung có thể làm sai semantics | Cao nếu gộp | Vừa/cao | Giữ riêng và ghi rõ khác biệt |
| Generated code có method dài | Thường thấp ở source output | Cao nếu sửa trực tiếp | Sửa generator nếu có bằng chứng; không chỉnh tay output |
| Public API legacy có nhiều consumer | Phụ thuộc compatibility | Cao | Giữ tạm thời, dùng adapter/versioning và kế hoạch migration |
| Có lỗi bảo mật hoặc sai dữ liệu tái hiện được | Cao | Tùy | Containment hoặc sửa ngay; không dùng smell rationale để trì hoãn |

### 4.1. Dùng confidence cùng risk

Mức độ chắc chắn của bằng chứng nên được ghi riêng:

- **Cao:** reproduction, test, incident hoặc contract violation đã xác nhận.
- **Vừa:** nhiều tín hiệu cùng hướng, nhưng chưa tái hiện đầy đủ.
- **Thấp:** chỉ có metric hoặc nhận xét chưa được kiểm tra.

Rủi ro hậu quả cao với confidence thấp thường cần điều tra hoặc containment, không phải bỏ qua. Rủi ro thấp với confidence thấp có thể được theo dõi nếu có trigger cụ thể.

### 4.2. Không biến ma trận thành phép tính giả chính xác

Có thể chấm impact và likelihood từ 1 đến 5 để so sánh tương đối, nhưng không nên tuyên bố một item có điểm 20 chắc chắn gấp đôi item điểm 10. Hãy giữ nguyên giải thích định tính, giả định và dữ liệu nguồn.

## 5. Tình huống 1: Giữ một Long Method trong parser ổn định

Một thư viện nội bộ parse một định dạng file có grammar cố định. Method parseRecord() dài vì nó thực hiện các bước đọc token, xác định loại record, kiểm tra thứ tự field và xây kết quả. Công cụ static analysis cảnh báo method vượt ngưỡng dòng và complexity.

### 5.1. Vì sao dấu hiệu xuất hiện?

- Grammar có nhiều nhánh loại record.
- Các nhánh đều thuộc cùng một thuật toán parse một record.
- Thứ tự xử lý có ý nghĩa: token header phải được đọc trước payload.
- Parser không gọi database, network hoặc clock.
- Input được truyền trực tiếp và output là một record immutable.

### 5.2. Bằng chứng ủng hộ việc giữ nguyên

- Grammar được version hóa và hiếm thay đổi.
- Mỗi loại record có test fixture hợp lệ và không hợp lệ.
- Property test kiểm tra invariant của parser.
- Fuzz test chạy trên tập input giới hạn và ghi nhận crash.
- Method có cấu trúc tuyến tính theo các phase của grammar; tên biến và comment gắn với production rule.
- Không có lịch sử bug do bỏ sót nhánh trong khoảng thời gian đã xem.
- Không có caller phải dựng dependency ngoài để kiểm tra parser.

### 5.3. Bằng chứng phản chứng cần tìm

- Có nhiều nhánh thay đổi theo yêu cầu khác nhau không?
- Các phần parse có thể được gọi độc lập ở nơi khác không?
- Một nhánh có side effect hoặc validation riêng không?
- Test có thật sự bao phủ malformed input và boundary không?
- Grammar có sắp mở rộng hoặc có nhiều version mới không?
- Method có đang trộn parsing với persistence hoặc error reporting không?

### 5.4. Quyết định

Giữ method hiện tại có thể hợp lý nếu các phase cùng thuộc một thuật toán, code vẫn đọc được theo grammar và safety net đủ mạnh. Có thể cải thiện tên biến, chia comment theo production hoặc tách bảng token nếu giúp người đọc mà không làm luồng bị phân mảnh.

Không nên tách từng nhánh thành một class chỉ để hạ complexity score. Nếu grammar thay đổi mạnh hoặc nhiều format cần parser riêng, đánh giá lại cấu trúc.

### 5.5. Decision record mẫu

~~~text
Decision: Keep parseRecord() as one method for now
Smell: Long Method / high cyclomatic complexity
Context: Stable versioned file grammar; parser is pure
Evidence:
- Fixtures cover valid and malformed record types
- Property tests check parser invariants
- No external dependency or side effect
- Change history shows low, focused change frequency
Risk accepted:
- A new grammar branch may increase method complexity
Mitigation:
- Keep grammar-linked test fixtures
- Review every new record type against the parser contract
Owner: Format library maintainer
Revisit trigger:
- A second grammar version is introduced
- A branch requires external I/O
- A defect is traced to branch interaction
~~~

Đây là quyết định có điều kiện. Nếu trigger xảy ra, nhóm phải đánh giá lại; không cần chờ một incident lớn mới xem xét.

## 6. Tình huống 2: Giữ một Large Class làm application orchestrator

Một OrderWorkflowService có nhiều dependency: repository, inventory gateway, payment gateway, shipping adapter, event publisher và clock. Static analysis báo fan-out cao và class có nhiều method.

### 6.1. Bối cảnh

Class này đóng vai trò điều phối use case đặt hàng:

1. Kiểm tra request và quyền.
2. Tạo reservation.
3. Xác nhận thanh toán.
4. Chốt order.
5. Ghi outbox event.
6. Trả kết quả cho caller.

Các quyết định domain như tính giá, eligibility và reservation policy nằm trong collaborator riêng. OrderWorkflowService giữ orchestration và transaction boundary.

### 6.2. Bằng chứng có thể ủng hộ việc giữ

- Các method public tương ứng với use case rõ ràng.
- Class không chứa nhiều bản sao của business rule.
- Dependency được inject và mỗi collaborator có contract rõ.
- Transaction boundary cần bao trùm một số bước phối hợp.
- Test component kiểm tra thứ tự gọi và kết quả use case.
- Application service không được domain entity phụ thuộc ngược.
- Việc tách class sẽ tạo thêm coordinator chỉ chuyển tiếp lời gọi mà không tạo ownership mới.

### 6.3. Bằng chứng cho thấy có thể đã vượt quá vai trò

- Một nhóm method tạo PDF và gửi email có lifecycle độc lập.
- Một nhóm method tính discount và tax tự chứa business rule.
- Dependency chỉ phục vụ một nhánh hiếm nhưng constructor phải khởi tạo tất cả.
- Thay đổi document template thường xuyên làm test order workflow fail.
- Class có nhiều lý do thay đổi và nhiều team cùng chỉnh sửa.

### 6.4. Quyết định

Giữ một application orchestrator có fan-out cao có thể hợp lý nếu các dependency thuộc một use case và class chỉ điều phối contract. Nhưng nếu nó bắt đầu sở hữu policy, rendering và persistence logic, cần tách những trách nhiệm đó.

Không dùng số lượng dependency làm tiêu chí duy nhất. Hãy đọc method, owner, lifecycle và test setup.

### 6.5. Mitigation khi giữ

- Đặt tên method theo use case, không theo thao tác chung chung.
- Giữ business policy trong collaborator có contract rõ.
- Dùng component test để bảo vệ orchestration.
- Dùng integration test cho transaction/outbox boundary.
- Theo dõi change fan-out và nhóm method thay đổi độc lập.
- Không thêm collaborator mới nếu chỉ để forward một lời gọi.

## 7. Tình huống 3: Giữ Feature Envy trong application policy

Một method evaluateRenewal() đọc Subscription, TenantBillingConfig và AccountStatus. Nhìn vào số getter, reviewer nghi ngờ Feature Envy vì method đọc nhiều dữ liệu từ Subscription.

Nhưng quyết định gia hạn phụ thuộc vào ba khái niệm:

- Trạng thái subscription.
- Cấu hình billing của tenant.
- Trạng thái tài khoản và giới hạn thanh toán.

Chuyển toàn bộ method vào Subscription có thể làm entity phải biết tenant configuration và account policy, tạo coupling ngược.

### 7.1. Bằng chứng để giữ policy riêng

- Method là quyết định use case liên kết nhiều owner.
- Subscription không sở hữu billing calendar hoặc account status.
- Policy nhận các input rõ ràng, không tự truy cập global state.
- Test policy có thể tạo dữ liệu cho ba khái niệm mà không dựng persistence.
- Các rule có owner nghiệp vụ và version riêng.
- Entity Subscription chỉ giữ invariant thuộc vòng đời subscription.

### 7.2. Cần kiểm tra thêm

- Method có thực sự đọc quá nhiều field chỉ để tính một quyết định của Subscription không?
- Một phần rule có thể thuộc SubscriptionPolicy riêng không?
- Policy có đang biết chi tiết persistence hoặc HTTP không?
- Các input có thể thay bằng value object rõ nghĩa không?
- Caller nào đang sử dụng policy?

### 7.3. Quyết định

Giữ evaluateRenewal() trong application/domain policy có thể phù hợp nếu nó phối hợp nhiều owner. Đây không phải miễn trừ cho mọi Feature Envy: nếu phần lớn quyết định chỉ phụ thuộc vào Subscription và không cần context khác, Move Method có thể hợp lý.

## 8. Tình huống 4: Giữ Duplicate Code giữa hai bounded context

Một hệ thống có hai module:

- Fraud screening đánh giá rủi ro giao dịch trước khi cho phép tiếp tục.
- Credit review đánh giá khả năng cấp hạn mức.

Cả hai có đoạn chuẩn hóa địa chỉ gần giống nhau. Tuy nhiên, fraud screening cần giữ raw input để đối chiếu audit, trong khi credit review dùng địa chỉ đã chuẩn hóa cho matching.

### 8.1. Vì sao chưa nên hợp nhất?

- Hai context có mục tiêu khác nhau.
- Một bên cần bảo toàn bằng chứng đầu vào; bên kia cần representation chuẩn hóa.
- Quy tắc chuẩn hóa có thể thay đổi theo yêu cầu compliance riêng.
- Một shared abstraction có thể buộc cả hai cùng release.
- Dùng cùng một output có thể làm mất dữ liệu gốc mà fraud cần.

### 8.2. Có thể chia sẻ phần nào?

Có thể chia sẻ một thư viện thuần cho thao tác kỹ thuật ổn định, ví dụ parse country code theo chuẩn đã xác nhận. Nhưng việc quyết định trường nào được normalize, lưu raw value ra sao và dùng representation nào vẫn thuộc từng bounded context.

### 8.3. Quyết định

Giữ policy riêng, ghi rõ phần giống nhau và phần khác nhau. Nếu một chuẩn kỹ thuật được xác nhận là dùng chung, trích đúng phần đó với contract hẹp. Không tạo AddressUtils có các flag fraudMode, creditMode và auditMode để ép hai semantics vào một helper.

## 9. Khi nào giữ nguyên trở thành quyết định nguy hiểm?

Một exception từng hợp lý có thể trở nên lỗi thời. Xem lại ngay khi xuất hiện các dấu hiệu:

- Code bắt đầu thay đổi thường xuyên hơn.
- Một smell gây bug lặp lại.
- Test không còn bao phủ nhánh quan trọng.
- Một dependency mới làm thay đổi lifecycle hoặc transaction.
- Một module nhận thêm consumer.
- Team ownership thay đổi.
- Generated code không còn được sinh từ generator đã kiểm soát.
- Một public API sắp được mở rộng.
- Hệ thống chuyển sang multi-tenant hoặc concurrency cao hơn.
- SLO, security hoặc compliance requirement thay đổi.
- Mitigation hiện tại không còn hoạt động.
- Chi phí làm việc quanh code tăng nhanh hơn chi phí refactor.

### 9.1. Trigger nên đo được hoặc quan sát được

Không ghi “xem lại khi cần”. Ghi trigger cụ thể:

- Khi parser hỗ trợ grammar version thứ hai.
- Khi một defect do nhánh parser gây ra được xác nhận.
- Khi service nhận thêm hai use case độc lập.
- Khi một thay đổi cùng policy phải sửa từ ba module trở lên.
- Khi test flaky vượt ngưỡng nhóm đã thống nhất trong hai tuần liên tiếp.
- Trước khi public API được sử dụng bởi consumer ngoài tổ chức.
- Trước khi dependency hết hỗ trợ.
- Khi transaction boundary thay đổi.

Các trigger này giúp quyết định được xem lại đúng lúc.

## 10. Quyết định giữ nguyên cần những biện pháp giảm thiểu nào?

Tùy loại smell, có thể dùng các biện pháp khác nhau.

| Smell được giữ | Biện pháp giảm thiểu | Bằng chứng duy trì |
| --- | --- | --- |
| Long Method trong parser | Grammar-linked tests, property/fuzz tests, tên phase rõ | Test report, defect history |
| Large Class orchestrator | Policy tách riêng, component/integration test, owner rõ | Dependency graph, change history |
| Duplicate Code khác semantics | Tên policy riêng, contract test theo context, ghi khác biệt | Test boundary, ADR/decision note |
| Feature Envy có chủ đích | Policy nhận input rõ, không truy cập global/persistence | Unit test, dependency review |
| Shotgun Surgery tạm thời | Change checklist, test đồng bộ, owner policy, trigger hợp nhất | PR history, incident tracking |
| Generated code dài | Sửa generator, pin version, reproducible generation | Generator test, diff generated output |
| Legacy API khó bỏ | Adapter, deprecation, consumer inventory, telemetry | Usage report, contract tests |

Mitigation phải giảm rủi ro thực tế. Một comment dài giải thích vì sao code xấu không thay thế test, monitoring hoặc owner.

## 11. Viết quyết định giữ nguyên có thể kiểm tra

Một decision record ngắn nên trả lời:

1. Smell nào được nhận diện?
2. Phạm vi chính xác ở đâu?
3. Vì sao cấu trúc tồn tại?
4. Bằng chứng nào cho thấy rủi ro hiện thấp hoặc được kiểm soát?
5. Chi phí refactor và rủi ro do refactor là gì?
6. Mitigation nào được áp dụng?
7. Ai sở hữu quyết định?
8. Trigger nào yêu cầu xem lại?
9. Ngày hoặc sự kiện review tiếp theo là gì?

### 11.1. Mẫu decision record

~~~text
Decision ID: DESIGN-KEEP-014
Status: Accepted with conditions
Scope: Parser.parseRecord()
Smell: Long Method / high cyclomatic complexity

Context:
- One method implements phases of a stable, versioned grammar.
- No I/O or mutable shared state is used.
- The parser is called by two import workflows.

Evidence:
- Unit fixtures cover valid and malformed record types.
- Property tests check ordering and parser invariants.
- Recent history shows low change frequency.
- No defect has been traced to branch interaction in the review window.

Trade-off:
- Extracting every branch would create many small parser objects
  without an independent lifecycle or reuse boundary.
- The method remains longer than the team's default analyzer threshold.

Mitigation:
- Keep grammar-linked test cases.
- Require a fixture for every new record type.
- Review branch complexity when the grammar changes.

Owner:
- Format library maintainer.

Revisit triggers:
- A second grammar version is added.
- Parsing requires external I/O.
- A defect is traced to branch interaction.
- The method becomes difficult to modify in a supported change.

Next review:
- Before the next grammar extension.
~~~

Decision record không cần dài như một RFC nếu rủi ro thấp. Điều quan trọng là nó đủ cụ thể để người khác có thể xem lại và hiểu logic quyết định.

### 11.2. Phân biệt accepted với deferred

- **Accepted:** đã đánh giá, rủi ro hiện nằm trong mức nhóm chấp nhận và có thể không cần lịch refactor.
- **Accepted with conditions:** giữ nguyên nhưng có mitigation và trigger.
- **Deferred:** biết cần cải thiện nhưng đang chờ nguồn lực hoặc phụ thuộc; cần owner và mốc xem lại.
- **Unknown:** chưa đủ evidence; cần điều tra, không được ghi là accepted.

Đừng dùng từ accepted để che một việc chưa ai đánh giá.

## 12. Ghi nhận trong code review như thế nào?

### 12.1. Comment về Long Method được giữ

> parseRecord() vượt ngưỡng complexity của analyzer. Trong lần review này, các nhánh tương ứng với production rule của grammar, method không có I/O và test fixture bao phủ các loại record hợp lệ/không hợp lệ. Tách từng nhánh hiện chưa tạo boundary độc lập. Nhóm thống nhất giữ method, bổ sung fixture cho mọi grammar extension và xem lại nếu có version thứ hai hoặc defect do branch interaction.

### 12.2. Comment về Large Class được giữ

> OrderWorkflowService có fan-out cao, nhưng các method public đều là orchestration của một use case và business policy đã nằm trong collaborator riêng. Component test xác nhận thứ tự reserve, charge và commit. Giữ class ở vai trò coordinator; nếu document generation hoặc notification trở thành workflow độc lập, đánh giá tách adapter/use case riêng.

### 12.3. Comment về Duplicate Code được giữ

> Hai đoạn normalize address trông giống nhau nhưng fraud context cần lưu raw input cho audit, còn credit context dùng normalized representation để matching. Hiện chưa có bằng chứng rằng hai contract phải đồng nhất. Giữ policy riêng và chỉ chia sẻ parser country code có contract kỹ thuật chung.

### 12.4. Comment cần tránh

- “Legacy, không sửa.”
- “Complexity cao nhưng cứ để.”
- “Code này đã chạy lâu nên an toàn.”
- “Không có bug nên không cần test.”
- “Không ai hiểu phần này nên đừng chạm vào.”

Các câu trên không có phạm vi, evidence, mitigation hoặc trigger.

## 13. Quy trình review một quyết định giữ nguyên

### Bước 1 — Xác nhận smell và phạm vi

Đừng chỉ ghi tên smell. Chỉ rõ method/class/module và hành vi liên quan.

### Bước 2 — Xác minh bối cảnh

Đọc caller, owner, lifecycle, transaction, domain rule, test và lịch sử thay đổi cần thiết.

### Bước 3 — Đánh giá rủi ro

Xem impact, likelihood, blast radius, detectability, change frequency và recovery.

### Bước 4 — Ước lượng chi phí hai phía

So sánh:

- Chi phí tiếp tục giữ cấu trúc.
- Chi phí refactor.
- Rủi ro migration/compatibility.
- Chi phí test và vận hành.
- Rủi ro abstraction mới.

### Bước 5 — Tìm phản chứng

Ghi điều gì có thể khiến giả thuyết smell sai hoặc khiến quyết định refactor không còn phù hợp.

### Bước 6 — Chọn trạng thái

Giữ nguyên, giữ có mitigation, accepted with conditions, deferred, investigate hoặc refactor.

### Bước 7 — Ghi owner và trigger

Không để exception không có người chịu trách nhiệm. Trigger phải quan sát được.

### Bước 8 — Kiểm tra mitigation

Test, monitoring, fixture, contract hoặc guard phải tồn tại và được duy trì.

### Bước 9 — Xem lại khi bối cảnh thay đổi

Không chờ đến ngày review nếu incident hoặc trigger đã xảy ra. Cập nhật quyết định theo bằng chứng mới.

## 14. Những sai lầm thường gặp

1. **“Có smell là phải refactor.”** Smell là tín hiệu, cần đánh giá rủi ro.
2. **“Code đã chạy lâu thì an toàn.”** Có thể chưa gặp input hoặc workload gây lỗi.
3. **“Legacy là lý do đủ để giữ.”** Cần nêu constraint và mitigation cụ thể.
4. **“Không có incident nghĩa là rủi ro bằng không.”** Có thể thiếu detection hoặc traffic chưa kích hoạt.
5. **“Metric dưới ngưỡng nghĩa là thiết kế tốt.”** Metric không bao phủ semantics và ownership.
6. **“Metric vượt ngưỡng nghĩa phải sửa.”** Ngưỡng chỉ là trigger điều tra.
7. **“Long Method luôn khó đọc.”** Thuật toán liên tục có thể rõ hơn khi giữ một luồng.
8. **“Large Class luôn có nhiều trách nhiệm.”** Application orchestrator có thể cần nhiều collaborator.
9. **“Feature Envy luôn phải Move Method.”** Policy phối hợp nhiều aggregate có thể thuộc application/domain service.
10. **“Duplicate Code luôn phải gộp.”** Hai bounded context có thể có semantics khác.
11. **“Giữ smell là bỏ qua quality.”** Quyết định giữ cần evidence và mitigation.
12. **“Một comment là đủ mitigation.”** Comment không thay test, monitoring hoặc owner.
13. **“Accepted with conditions là accepted mãi mãi.”** Trigger yêu cầu xem lại.
14. **“Deferred không cần owner.”** Việc chờ vẫn cần người theo dõi.
15. **“Tách nhiều class sẽ luôn giảm rủi ro.”** Indirection và coupling có thể tăng.
16. **“Refactor nhỏ không có rủi ro.”** Thay transaction, lifecycle hoặc exception có thể gây regression.
17. **“Chỉ cần xem số dòng.”** Cần xem caller, branch, dependency và change history.
18. **“Không thay đổi nghĩa là không có tiến triển.”** Bổ sung test/observability có thể là cải thiện rủi ro quan trọng.
19. **“Đợi có lỗi rồi mới sửa.”** Rủi ro hậu quả cao cần containment trước incident.
20. **“Quyết định giữ nguyên không cần ghi.”** Người bảo trì sau này có thể lặp lại tranh luận hoặc phá constraint.
21. **“Tất cả smell phải có cùng thời hạn xử lý.”** Trigger và risk khác nhau.
22. **“Một owner phải tự làm toàn bộ.”** Owner chịu trách nhiệm quyết định và điều phối, không nhất thiết viết mọi code.
23. **“Có mitigation là không cần refactor nữa.”** Mitigation có thể chỉ là biện pháp tạm thời.
24. **“Một lần review đủ cho vòng đời code.”** Context và roadmap thay đổi.
25. **“Chấp nhận nợ nghĩa là thất bại.”** Trade-off có chủ đích có thể hợp lý nếu chi phí được hiểu và quản lý.

## 15. Bài tập vận dụng

### Tình huống A — Parser có Long Method

Một parser có method 250 dòng, complexity cao. Grammar được version hóa, method thuần, có unit/property/fuzz test, rất ít thay đổi và không có incident.

Câu hỏi:

1. Metric nào là tín hiệu và metric nào cho biết rủi ro thực tế?
2. Bằng chứng nào ủng hộ giữ nguyên?
3. Bằng chứng phản chứng nào cần tìm?
4. Mitigation nào phù hợp?
5. Trigger nào yêu cầu xem lại?

### Tình huống B — Orchestrator có nhiều dependency

OrderWorkflowService có 16 dependency nhưng điều phối một transaction. Business rules đã nằm trong policy riêng; test component bảo vệ thứ tự gọi.

Câu hỏi:

1. Đây có chắc là Large Class không?
2. Dependency nào chỉ phục vụ trách nhiệm khác?
3. Việc tách có tạo thêm coordinator không?
4. Contract transaction nào cần bảo vệ?
5. Điều kiện nào làm class cần được chia?

### Tình huống C — Feature Envy qua nhiều aggregate

Một policy đọc Subscription, TenantConfig và AccountStatus để quyết định gia hạn.

Câu hỏi:

1. Vì sao Move Method vào Subscription có thể sai tầng?
2. Owner nào sở hữu quyết định?
3. Input nào cần được biểu diễn bằng value object?
4. Test nào xác nhận policy?
5. Bằng chứng nào sẽ cho thấy một phần rule nên chuyển vào entity?

### Tình huống D — Duplicate Code giữa bounded context

Fraud và Credit cùng chuẩn hóa địa chỉ nhưng một bên giữ raw input cho audit.

Câu hỏi:

1. Phần nào có thể chia sẻ?
2. Phần nào phải giữ riêng?
3. Contract và owner nào cần xác minh?
4. Rủi ro nếu gộp thành AddressUtils là gì?
5. Viết decision record ngắn.

### Tình huống E — Legacy API có nhiều consumer

Một method public có thiết kế cũ nhưng được nhiều consumer ngoài repository gọi.

Câu hỏi:

1. Chi phí refactor và compatibility là gì?
2. Có thể dùng adapter/deprecation/versioning không?
3. Telemetry nào xác nhận consumer đã chuyển?
4. Khi nào xóa API cũ?
5. Ai chịu trách nhiệm theo dõi?

### Tình huống F — Smell gây bug lặp lại

Một Duplicate Code được giữ vì hai module có release cadence riêng. Sau đó ba incident xảy ra do một bản sao không được cập nhật.

Câu hỏi:

1. Bối cảnh ban đầu đã thay đổi ở điểm nào?
2. Mitigation cũ có còn hiệu quả không?
3. Có thể tạo policy contract/versioning nào?
4. Hợp nhất toàn bộ có phải lựa chọn duy nhất không?
5. Trigger nào nên được đưa vào decision record từ đầu?

### Bài tập tổng hợp — Hồ sơ quyết định giữ nguyên

Chọn một smell trong hệ thống giả định và lập hồ sơ:

| Trường | Nội dung cần ghi |
| --- | --- |
| Smell | Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery hoặc smell khác |
| Scope | File, class, method, caller và use case |
| Context | Vai trò module, domain, lifecycle, transaction, generated code |
| Observable facts | Code path, test, history, metric hoặc incident |
| Interpretation | Vì sao đây có thể là smell |
| Impact | Hậu quả nếu giữ và nếu refactor |
| Likelihood | Điều kiện và tần suất có thể kích hoạt |
| Blast radius | Consumer, tenant, dữ liệu và module ảnh hưởng |
| Detectability | Test, monitoring, audit và recovery |
| Refactor cost | Effort, migration, compatibility và rủi ro mới |
| Counter-evidence | Lý do hợp lý để giữ |
| Decision | Keep, mitigate, accept with conditions, defer, investigate hoặc refactor |
| Mitigation | Test, guard, monitoring, fixture, owner hoặc rollout |
| Owner | Người chịu trách nhiệm cập nhật quyết định |
| Revisit trigger | Sự kiện hoặc ngưỡng quan sát được |
| Review date | Ngày hoặc mốc roadmap |
| Residual risk | Rủi ro còn lại được chấp nhận |

Kết luận bằng một trong bốn trạng thái:

- **GIỮ NGUYÊN CÓ CHỦ ĐÍCH:** evidence cho thấy rủi ro hiện thấp và refactor không tạo lợi ích tương xứng.
- **GIỮ VÀ GIẢM THIỂU:** rủi ro còn tồn tại nhưng có biện pháp kiểm soát và trigger rõ.
- **ĐIỀU TRA/HOÃN CÓ OWNER:** chưa đủ evidence hoặc có dependency chưa giải quyết.
- **ƯU TIÊN REFACTOR/CONTAINMENT:** hậu quả hoặc tần suất đủ lớn; cần giảm rủi ro ngay.

Viết thêm một đoạn giải thích điều gì sẽ khiến bạn đổi quyết định. Nếu không thể nêu trigger hoặc bằng chứng phản chứng, hồ sơ chưa đủ để được xem là một quyết định có thể kiểm tra.

## Ghi nhớ

**Không phải mọi code smell đều cần được sửa ngay; mọi quyết định giữ nguyên đều cần được giải thích bằng bối cảnh và rủi ro.** Đánh giá tác động, khả năng xảy ra, phạm vi, tần suất thay đổi, khả năng phát hiện và chi phí refactor. Tìm bằng chứng ủng hộ lẫn phản chứng, chọn trạng thái giữ, giảm thiểu, điều tra hoặc sửa, rồi ghi owner và trigger xem lại. Parser ổn định, application orchestrator hoặc policy phối hợp nhiều aggregate có thể giữ cấu trúc hiện tại khi contract và safety net phù hợp. Nhưng khi code bắt đầu thay đổi thường xuyên, lỗi lặp lại hoặc mitigation không còn hiệu quả, phải mở lại quyết định. **Giữ nguyên có chủ đích là quản lý rủi ro có điều kiện, không phải miễn trừ vĩnh viễn.**
