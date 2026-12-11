# Duy trì quy tắc ranh giới và điều chỉnh theo bằng chứng mới

Quy tắc ranh giới giúp hệ thống giữ quyền sở hữu và hướng phụ thuộc đã thống nhất. Ví dụ, module Checkout chỉ gọi public API của Customer; domain không import database adapter; chỉ Order Service được ghi vào dữ liệu đơn hàng; consumer trao đổi qua contract có version. Nhưng quy tắc kiến trúc chỉ có ích khi được duy trì cùng với hệ thống thực tế.

Nếu quy tắc chỉ nằm trong tài liệu, code mới có thể đi vòng qua boundary. Nếu quy tắc được áp dụng cứng nhắc mà không xem xét bằng chứng mới, nó có thể cản trở thay đổi nghiệp vụ hợp lệ hoặc giữ lại ranh giới đã không còn phù hợp. Kiến trúc cần được quản lý như tập hợp quyết định có thể kiểm tra, có owner, có ngoại lệ được kiểm soát và có cơ chế xem xét lại.

Bài học này trình bày cách chuyển boundary rules thành kiểm tra tự động, theo dõi sự tuân thủ và drift, đánh giá ngoại lệ, thu thập bằng chứng từ pull request, dependency graph, production telemetry và incident, rồi điều chỉnh quy tắc mà vẫn giữ lịch sử quyết định rõ ràng. Mục tiêu là giữ các ranh giới có giá trị và thay đổi chúng khi bằng chứng cho thấy mô hình hiện tại không còn phục vụ tốt trách nhiệm, khả năng bảo trì hoặc vận hành.

## 1. Quy tắc ranh giới là gì và bảo vệ điều gì?

### 1.1. Quy tắc cần mô tả quan hệ được phép

Boundary rule xác định thành phần nào được phép biết, gọi, import, đọc hoặc ghi thành phần nào. Quy tắc tốt mô tả một quan hệ có thể kiểm tra.

Ví dụ:

- Domain không phụ thuộc vào framework HTTP, ORM hoặc vendor SDK.
- Checkout chỉ sử dụng public API của Customer.
- Chỉ Order Service được ghi vào Order database.
- Package contract không import implementation adapter.
- Consumer không đọc trực tiếp bảng nội bộ của producer.
- Module không tạo dependency cycle với module khác.
- Event consumer phải xử lý message theo semantics idempotent đã công bố.

Quy tắc cần xác định phạm vi, ngoại lệ và lý do. Câu “module phải loosely coupled” quá chung để kiểm tra; câu “checkout không được import customer internal package” có thể được kiểm tra bằng architecture test hoặc lint rule.

### 1.2. Ranh giới có nhiều chiều

| Chiều ranh giới | Điều cần kiểm soát | Ví dụ quy tắc |
|---|---|---|
| Source/code | Import, package reference, dependency direction | Domain không import infrastructure |
| API/contract | Schema, endpoint, message semantics | Consumer chỉ dùng public contract đã version |
| Data ownership | Quyền đọc/ghi và invariant | Chỉ Order owner được ghi Order aggregate |
| Runtime | Lời gọi, timeout, failure isolation | Optional dependency không chặn capability chính |
| Deployment | Version và release dependency | Package độc lập không bắt consumer nâng version không liên quan |
| Team/ownership | Trách nhiệm review và thay đổi | Mỗi public contract có owner và deprecation process |

Không dùng một công cụ duy nhất để kiểm tra mọi chiều. Static analysis phát hiện import; database permission và query audit giúp xác minh quyền ghi; tracing cho biết runtime call; release history cho thấy coordination.

### 1.3. Phân biệt boundary rule với implementation detail

Một quy tắc nên bảo vệ kiến trúc hoặc cam kết quan trọng, không nên đóng băng cách code được viết nếu không có lý do.

Ví dụ, yêu cầu “module phải dùng class tên CustomerClient” là implementation detail. Quy tắc có ý nghĩa hơn là “Checkout chỉ phụ thuộc vào public Customer contract và không import Customer persistence model”.

Khi implementation thay đổi từ REST client sang generated client hoặc message projection, boundary vẫn có thể được giữ nguyên.

### 1.4. Ranh giới phải có owner

Mỗi boundary quan trọng cần biết ai chịu trách nhiệm:

- Owner của module hoặc capability.
- Owner của public API/event schema.
- Owner của dữ liệu và quyền ghi.
- Owner của architecture rule và công cụ kiểm tra.
- Người có quyền phê duyệt ngoại lệ.

Nếu không có owner, lỗi vi phạm dễ bị chuyển qua lại giữa các nhóm và quy tắc dần mất hiệu lực.

## 2. Viết quy tắc sao cho có thể kiểm tra

### 2.1. Dùng cấu trúc rule rõ ràng

Một boundary rule có thể được mô tả bằng các trường:

| Trường | Câu hỏi |
|---|---|
| Rule ID | Quy tắc này được tham chiếu bằng mã nào? |
| Scope | Áp dụng cho module/package/service nào? |
| Constraint | Quan hệ nào được phép hoặc bị cấm? |
| Rationale | Quy tắc bảo vệ điều gì? |
| Enforcement | Công cụ hoặc quy trình nào kiểm tra? |
| Owner | Ai duy trì và xử lý vi phạm? |
| Exception policy | Khi nào có thể miễn trừ và trong bao lâu? |
| Review trigger | Bằng chứng nào khiến quy tắc cần được xem lại? |

Ví dụ:

~~~yaml
id: ARCH-ORDER-001
scope: services/checkout/**
constraint:
  forbiddenImports:
    - services/order/src/persistence/**
  allowedDependencies:
    - packages/order-contracts/**
rationale: Checkout uses Order public contract and does not own Order persistence.
enforcement: architecture-test
owner: order-platform
exception:
  requires: owner-approval
  expires: required
reviewWhen:
  - order-contract changes
  - repeated consumer migration failures
~~~

Đây là cấu trúc minh họa; repository có thể dùng YAML, code, ADR hoặc policy engine khác. Điều quan trọng là rule có scope, rationale, owner và cách xác minh.

### 2.2. Tránh quy tắc mơ hồ

Các câu như “không được coupling quá chặt”, “nên dùng abstraction” hoặc “module phải độc lập” không chỉ ra điều kiện pass/fail.

Chuyển thành điều có thể quan sát:

- Không import path thuộc internal.
- Không có edge từ domain package đến adapter package.
- Không có dependency cycle giữa các bounded context.
- Chỉ một service principal có quyền ghi vào schema owner.
- API breaking change phải có contract verification và migration plan.
- Exception phải có owner và ngày hết hạn.

Có thể giữ nguyên tắc định tính trong tài liệu, nhưng CI và review cần quy tắc đủ cụ thể để áp dụng nhất quán.

### 2.3. Phân biệt must, should và guidance

Không phải mọi hướng dẫn đều cần build fail:

- Must: invariant kiến trúc hoặc bảo mật quan trọng; vi phạm phải chặn merge/release.
- Should: hướng dẫn mặc định; có thể ngoại lệ khi có lý do và review.
- Guidance: lời khuyên giúp thiết kế tốt hơn; dùng để thảo luận, không tự động chặn.

Ví dụ, cấm domain import database adapter có thể là must. Giới hạn số collaborator của một class có thể là should vì một orchestrator có lý do chính đáng để phối hợp nhiều port. Khuyến nghị đặt tên adapter theo capability có thể là guidance.

Nếu mọi lời khuyên đều là hard rule, nhóm sẽ tìm cách né kiểm tra hoặc tạo nhiều ngoại lệ không có ý nghĩa.

## 3. Chuyển boundary rules thành architecture fitness functions

### 3.1. Fitness function là kiểm tra lặp lại được

Architecture fitness function là một kiểm tra tự động hoặc bán tự động giúp xác nhận một thuộc tính kiến trúc còn đúng khi code thay đổi. Nó có thể chạy trong CI, pipeline phát hành hoặc lịch kiểm tra định kỳ.

Ví dụ:

- Không có dependency cycle giữa module.
- Domain không import infrastructure.
- Package chỉ sử dụng public export của module khác.
- API schema không có breaking change ngoài quy trình versioning.
- Một service không có quyền ghi vào database của service khác.
- Dependency graph không kéo vendor SDK vào domain package.

Fitness function không chứng minh toàn bộ kiến trúc tốt. Nó bảo vệ một thuộc tính cụ thể đã được xác định.

### 3.2. Ví dụ: kiểm tra dependency direction

~~~text
Rule:
  domain/**
  MUST NOT depend on:
    application/infrastructure/**
    adapters/**
    web-framework/**
    vendor-sdk/**
~~~

Một architecture test có thể phân tích import graph để phát hiện cạnh cấm. Khi vi phạm xuất hiện trong pull request, CI hiển thị file nguồn, dependency đích và rule bị vi phạm.

Nếu dùng TypeScript, có thể kết hợp ESLint restricted imports, dependency-cruiser, Nx module boundaries hoặc custom graph test. Với Java, có thể dùng ArchUnit; với .NET, có thể dùng architecture test phù hợp. Công cụ cụ thể phụ thuộc stack, nhưng rule nên độc lập với tên công cụ.

### 3.3. Ví dụ: kiểm tra public API boundary

Một module có thể chia code thành public và internal:

~~~text
customer/
  src/
    public/
      CustomerReader.ts
      CustomerSummary.ts
    internal/
      CustomerEntity.ts
      CustomerRepositorySql.ts
      CustomerMapper.ts
    index.ts
~~~

Consumer chỉ được import từ public entry point:

~~~ts
import { CustomerReader } from "@company/customer";
~~~

Không được import:

~~~ts
import { CustomerEntity } from "@company/customer/src/internal/CustomerEntity";
~~~

Một lint rule hoặc package export map có thể ngăn truy cập đường dẫn nội bộ. Tuy nhiên, cần kiểm tra generated code, alias và test setup để không có đường vòng ngoài ý muốn.

### 3.4. Ví dụ: kiểm tra dependency cycle

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> ORDER[Order]
    ORDER --> INVENTORY[Inventory]
    INVENTORY -. forbidden reverse edge .-> CHECKOUT
~~~

Nếu Inventory cần thông báo cho Checkout rằng reservation đã thay đổi, có thể dùng contract/event hoặc application orchestration phù hợp. Không tạo import trực tiếp quay ngược chỉ để truy cập một helper.

Không phải mọi cycle đều có cùng mức độ nghiêm trọng. Cần xác định phạm vi: cycle ở class, package, module hay service. Nhưng nếu cycle làm build, test, ownership hoặc deploy phụ thuộc lẫn nhau, nên được xử lý.

### 3.5. Kiểm tra quyền sở hữu dữ liệu

Source dependency test không phát hiện mọi service cùng ghi vào một database. Cần bổ sung:

- Database role/permission theo service.
- Schema ownership.
- Query audit hoặc connection identity.
- Migration owner và review.
- Kiểm tra consumer không query bảng nội bộ.
- Alert khi quyền truy cập ngoài owner xuất hiện.

Một rule về data ownership nên được thực thi ở cả thiết kế và hạ tầng khi có thể.

## 4. Đưa quy tắc vào quy trình phát triển

### 4.1. Kiểm tra sớm trong pull request

~~~mermaid
flowchart TD
    PR[Pull request] --> LINT[Lint and import rules]
    LINT --> GRAPH[Dependency graph checks]
    GRAPH --> CONTRACT[Contract compatibility]
    CONTRACT --> TEST[Unit and integration tests]
    TEST --> REVIEW[Owner review]
    REVIEW --> MERGE[Merge]
~~~

Các kiểm tra nhanh nên chạy sớm để developer nhận phản hồi trước khi chờ test dài. Contract và integration test có thể chạy theo phạm vi dependency bị ảnh hưởng, nhưng phải đảm bảo thay đổi public boundary kích hoạt đúng consumer/provider verification.

### 4.2. Phân biệt lỗi chặn merge và cảnh báo

Chặn merge khi vi phạm:

- Boundary bảo mật hoặc quyền ghi dữ liệu.
- Dependency direction cốt lõi.
- Contract breaking không có version/migration được phê duyệt.
- Dependency cycle bị cấm.
- Import private API đã được bảo vệ.

Cảnh báo hoặc tạo task khi:

- Một module tăng số dependency nhưng vẫn hợp lý.
- Một class có nhiều collaborator cần review.
- Package có dấu hiệu tăng transitive dependencies.
- Exception sắp hết hạn.
- Một metric thay đổi nhưng chưa đủ bằng chứng để kết luận.

Không đặt ngưỡng số học tùy tiện nếu chưa biết baseline và ngữ cảnh. Ce tăng từ 4 lên 6 không tự động là lỗi; cần biết các dependency đó có cùng phục vụ một use case không.

### 4.3. Owner review phải tập trung vào ý nghĩa

CI có thể xác nhận import hợp lệ nhưng không biết contract có phản ánh đúng nhu cầu nghiệp vụ. Review của owner cần xem:

- Capability nào sở hữu dữ liệu và quy tắc?
- Consumer có cần toàn bộ API hay chỉ một phần?
- Có làm lộ implementation detail không?
- Contract có backward compatibility không?
- Lỗi và timeout được biểu diễn thế nào?
- Thay đổi có tạo thêm coordination hoặc runtime dependency không?

Tự động hóa bảo vệ điều có thể kiểm tra; review quyết định điều cần hiểu ngữ nghĩa.

## 5. Quản lý ngoại lệ mà không làm mất ý nghĩa quy tắc

### 5.1. Ngoại lệ có thể cần thiết

Có trường hợp một service phải truy cập trực tiếp dữ liệu trong migration ngắn hạn, một module phải import legacy package trong khi chuyển đổi hoặc một adapter tạm thời cần gọi API cũ.

Ngoại lệ có thể hợp lý nếu:

- Có lý do kỹ thuật hoặc nghiệp vụ cụ thể.
- Phạm vi được giới hạn.
- Có owner chịu trách nhiệm.
- Có thời hạn hoặc điều kiện kết thúc.
- Có cách kiểm soát rủi ro.
- Có kế hoạch loại bỏ hoặc chuyển sang boundary chuẩn.

Ngoại lệ không nên trở thành cách bỏ qua rule lâu dài.

### 5.2. Ghi nhận exception rõ ràng

~~~yaml
ruleId: ARCH-CUSTOMER-002
requester: checkout-team
ownerApproval: customer-platform
scope:
  - services/checkout/src/migration/**
reason: Temporary dual-read during customer schema migration.
risk: Checkout temporarily knows the legacy response shape.
mitigation:
  - Add compatibility test for both schema versions.
  - Emit metric for legacy path usage.
expiresOn: 2027-03-31
exitCondition: All supported customer records use the new contract.
~~~

Đây là ví dụ minh họa. Dùng hệ thống quản lý decision/exception thực tế của tổ chức nếu có. Không ghi secret hoặc dữ liệu nhạy cảm vào exception record.

### 5.3. Đặt expiry và nhắc xem lại

Một ngoại lệ không có expiry dễ trở thành dependency vĩnh viễn. Có thể dùng:

- Ngày hết hạn.
- Release milestone.
- Tỷ lệ consumer đã migrate.
- Khi legacy API bị loại bỏ.
- Khi migration data hoàn tất.

Nếu điều kiện kết thúc chưa đạt, owner phải gia hạn có lý do mới và đánh giá rủi ro còn lại. Không tự động gia hạn chỉ vì deadline đã đến.

### 5.4. Không biến exception thành một kiến trúc song song

Nếu nhiều consumer đều xin cùng một ngoại lệ, đó có thể là bằng chứng boundary rule hoặc public API hiện tại không phù hợp. Khi đó cần xem lại thiết kế chung thay vì phê duyệt từng exception vô thời hạn.

## 6. Thu thập bằng chứng mới từ nhiều nguồn

### 6.1. Bằng chứng từ thay đổi code

Theo dõi:

- Pull request thường xuyên chạm nhiều module không?
- Một thay đổi implementation có làm consumer sửa code không?
- Có import private path mới không?
- Có dependency cycle hoặc transitive dependency bất thường không?
- Test nào thường xuyên phải sửa chỉ vì cấu trúc nội bộ thay đổi?

Dùng code ownership, import graph và lịch sử commit để tìm xu hướng. Một pull request lớn có thể do feature xuyên module hợp lệ; cần phân loại trước khi xem đó là coupling.

### 6.2. Bằng chứng từ release và deployment

Theo dõi:

- Tỷ lệ release cần deploy đồng thời.
- Consumer phải nâng version vì thay đổi không liên quan.
- Thời gian chờ owner khác review hoặc phát hành.
- Số lần rollback nhiều service cùng lúc.
- Breaking change và thời gian migrate consumer.
- Tần suất dùng compatibility exception.

Nếu package đã tách nhưng mọi nhóm vẫn phát hành cùng lúc do pipeline hoặc version policy, boundary kỹ thuật có thể đã cải thiện nhưng release autonomy chưa đạt.

### 6.3. Bằng chứng từ runtime và production

Dùng tracing, metrics và logs để xem:

- Service nào gọi service nào trong luồng thực tế.
- Dependency nào thường gây latency hoặc timeout.
- Lỗi có lan qua nhiều capability không?
- Fallback có được sử dụng và có an toàn không?
- Consumer có thực sự dùng API/event field được giữ lại không?
- Có truy vấn dữ liệu ngoài owner không?

Runtime evidence giúp phát hiện dependency động mà static graph không nhìn thấy, như plugin, reflection, message broker hoặc shared database.

### 6.4. Bằng chứng từ incident và support

Incident có thể chỉ ra boundary đang đặt sai:

- Một schema migration làm nhiều service ngừng hoạt động.
- Một service chậm làm toàn bộ checkout không phản hồi.
- Một consumer ghi dữ liệu không hợp lệ vào bảng owner.
- Một API thay đổi semantics mà contract test không phát hiện.
- Rollback không thể thực hiện riêng.
- Team không biết ai chịu trách nhiệm khôi phục capability.

Sau incident, không chỉ thêm retry hoặc dashboard. Hãy xem nguyên nhân có liên quan đến ownership, contract hoặc dependency direction hay không.

### 6.5. Bằng chứng từ người phát triển

Developer feedback có thể tiết lộ chi phí không hiện rõ trong telemetry:

- Khó chạy test module độc lập.
- Không thể hiểu luồng nếu không hỏi team khác.
- Phải đọc implementation nội bộ của dependency.
- Mỗi thay đổi đều cần nhiều reviewer.
- Local development phải khởi động quá nhiều service.
- Một abstraction có quá nhiều option để phục vụ consumer khác nhau.

Phản hồi định tính cần được đối chiếu với ví dụ và xu hướng. Không thay đổi kiến trúc chỉ dựa vào một ý kiến đơn lẻ.

## 7. Đánh giá bằng chứng trước khi sửa quy tắc

### 7.1. Phân biệt triệu chứng và nguyên nhân

Ví dụ, số lượng pull request chạm nhiều module tăng có thể do:

- Một feature mới thật sự xuyên suốt nhiều capability.
- Shared model đang làm lộ representation.
- Public contract thiếu field cần thiết.
- Package release coupling.
- Ownership chưa rõ.
- Team chia nhỏ không phù hợp với workflow.

Không nên ngay lập tức tạo thêm abstraction. Trước hết xác định dependency nào tạo ra chi phí và vì sao.

### 7.2. Đánh giá độ tin cậy của bằng chứng

| Bằng chứng | Độ tin cậy thường gặp | Giới hạn |
|---|---|---|
| Import graph | Cao với dependency tĩnh | Không thấy mọi runtime dependency |
| Deployment history | Cao với release thực tế | Không giải thích nguyên nhân coordination |
| Distributed trace | Cao cho request đã quan sát | Không đại diện mọi luồng hoặc tải |
| Incident report | Cao cho failure đã xảy ra | Có thể thiên về sự cố nổi bật |
| Developer survey | Hữu ích để tìm friction | Chủ quan, cần đối chiếu |
| Một PR lớn | Thấp nếu đứng riêng | Có thể là feature xuyên module hợp lệ |
| Dependency count | Hữu ích theo xu hướng | Không đo semantics/cohesion |

Bằng chứng mạnh thường là nhiều nguồn độc lập cùng chỉ ra một vấn đề.

### 7.3. Đặt câu hỏi phản chứng

Trước khi thay đổi rule, thử bác bỏ giả thuyết:

- Nếu import này bị cấm, có public API phù hợp để thay thế không?
- Nếu tách package, owner và pipeline có thực sự độc lập không?
- Nếu chuyển sang event, ai xử lý retry, duplicate và ordering?
- Nếu bỏ shared database access, consumer có dữ liệu đủ mới không?
- Nếu giới hạn fan-out, có làm mất một bước nghiệp vụ bắt buộc không?

Một quyết định tốt phải giải thích được cả lợi ích và điều kiện khiến nó không phù hợp.

## 8. Quy trình điều chỉnh boundary rules

### 8.1. Một vòng điều chỉnh có kiểm soát

~~~mermaid
flowchart TD
    OBSERVE[Observe code, release and runtime evidence] --> HYPOTHESIS[Form a boundary hypothesis]
    HYPOTHESIS --> REVIEW[Review with owners and consumers]
    REVIEW --> DECISION[Record decision and trade-offs]
    DECISION --> UPDATE[Update rule and enforcement]
    UPDATE --> MIGRATE[Apply changes incrementally]
    MIGRATE --> VERIFY[Verify tests and production signals]
    VERIFY --> OBSERVE
~~~

Thực hiện theo trình tự:

1. **Quan sát:** thu thập bằng chứng từ code, release, runtime, incident và developer feedback.
2. **Đặt giả thuyết:** xác định boundary hoặc rule nào tạo chi phí hay rủi ro.
3. **Xác minh phạm vi:** tìm consumer, owner và contract liên quan.
4. **Đề xuất thay đổi:** mô tả rule mới, ngoại lệ và tác động.
5. **Review:** mời owner của producer, consumer và platform/security khi cần.
6. **Ghi quyết định:** lưu rationale, alternatives và consequences.
7. **Cập nhật enforcement:** sửa architecture test, lint rule, permission hoặc pipeline.
8. **Migration:** chuyển consumer theo giai đoạn, giữ compatibility.
9. **Đo lại:** so sánh cùng loại bằng chứng trước và sau.
10. **Giữ hoặc điều chỉnh tiếp:** rule chỉ được coi là có hiệu lực khi enforcement và ownership đã cập nhật.

### 8.2. Thay đổi rule và code cùng một kế hoạch

Nếu tài liệu nói consumer không được import internal API nhưng CI chưa kiểm tra, rule mới chỉ là lời khuyên. Nếu CI chặn import nhưng chưa có public API thay thế, developer có thể bị block mà không thể tiến hành.

Mỗi thay đổi boundary nên có:

- Rule/documentation update.
- Public API hoặc adapter cần thiết.
- Migration plan.
- Architecture/contract test.
- Exception policy.
- Owner và ngày có hiệu lực.

### 8.3. Dùng rollout theo giai đoạn khi có legacy dependency

Có thể:

- Bắt đầu ở chế độ report-only để đo vi phạm hiện tại.
- Phân loại vi phạm và gán owner.
- Chặn vi phạm mới trước, chưa chặn toàn bộ legacy.
- Tạo public API/adapter thay thế.
- Migrate consumer theo từng nhóm.
- Bật enforcement nghiêm ngặt sau khi đường chuyển đổi sẵn sàng.
- Xóa exception khi migration hoàn tất.

Không dùng report-only vô thời hạn. Đặt mốc review để chuyển sang enforcement hoặc quyết định rule không phù hợp.

## 9. Ghi lại quyết định kiến trúc và lịch sử thay đổi

### 9.1. Dùng Architecture Decision Record (ADR)

Một ADR có thể ghi:

- Context: tình huống và bằng chứng.
- Decision: rule hoặc boundary được chọn.
- Alternatives: phương án đã cân nhắc.
- Consequences: lợi ích, chi phí và rủi ro.
- Enforcement: test/pipeline nào bảo vệ.
- Owners: ai chịu trách nhiệm.
- Review trigger: khi nào cần xem lại.

Ví dụ:

~~~text
ADR-024: Checkout uses Customer public contract

Context:
  Checkout imports Customer persistence types.
  Customer schema migrations repeatedly require Checkout changes.

Decision:
  Checkout may depend on Customer public contract only.
  Customer persistence remains private to Customer service.

Alternatives:
  Keep shared entity.
  Introduce a shared database view.

Consequences:
  Add an adapter and contract tests.
  Consumer migration can proceed incrementally.

Review trigger:
  Revisit if the public contract cannot meet checkout's freshness
  or latency requirements.
~~~

ADR không phải tài liệu để hợp thức hóa quyết định đã xong. Nó giúp người sau hiểu lý do và điều kiện khiến quyết định có thể thay đổi.

### 9.2. Ghi nhận supersede thay vì xóa lịch sử

Khi rule mới thay thế rule cũ:

- Đánh dấu rule/ADR cũ là superseded.
- Liên kết tới quyết định mới.
- Ghi ngày hiệu lực.
- Ghi migration hoặc exception còn tồn tại.
- Cập nhật test và owner.

Lịch sử giúp phân biệt một rule đã được cân nhắc và thay đổi có chủ đích với một rule bị bỏ quên.

### 9.3. Tránh tài liệu và CI mâu thuẫn

Nếu ADR nói một điều nhưng lint/architecture test kiểm tra điều khác, developer sẽ mất niềm tin vào governance.

Mỗi rule nên có nguồn tham chiếu rõ. Khi thay đổi, cập nhật tài liệu và enforcement trong cùng một change set hoặc một kế hoạch rollout liên kết.

## 10. Điều chỉnh quy tắc khi bằng chứng mới xuất hiện

### 10.1. Khi nào nên nới rule?

Có thể nới một rule nếu:

- Rule chặn một capability hợp lệ và có owner.
- Một dependency được xác minh là ổn định và public.
- Chi phí adapter cao hơn rủi ro coupling trong phạm vi cụ thể.
- Runtime evidence cho thấy cần một giao tiếp đồng bộ có deadline rõ.
- Một exception lặp lại cho thấy rule quá rộng.

Nới rule phải có scope và rationale. Ví dụ cho phép một adapter import một SDK cụ thể không có nghĩa toàn bộ domain được phép import SDK đó.

### 10.2. Khi nào nên siết rule?

Có thể siết rule khi:

- Consumer bắt đầu import internal path.
- Nhiều service ghi vào dữ liệu ngoài ownership.
- Contract breaking gây incident.
- Dependency cycle xuất hiện.
- Shared package tăng dependency bắc cầu không cần thiết.
- Một lỗi downstream lan sang capability không liên quan.
- Exception cũ không còn lý do nhưng vẫn tồn tại.

Rule mới cần có đường migration và thời điểm enforcement. Không áp dụng hard block đột ngột cho legacy code nếu chưa có kế hoạch thay thế.

### 10.3. Khi nào nên thay đổi ranh giới thay vì sửa ngưỡng?

Nếu một module liên tục vi phạm giới hạn dependency vì nó đang sở hữu nhiều capability không gắn kết, tăng ngưỡng có thể che vấn đề. Cần xem lại module boundary và responsibility.

Nếu nhiều consumer cần một contract giống nhau nhưng package hiện tại kéo theo implementation không liên quan, có thể tách contract package thay vì tăng ngoại lệ import.

Nếu một service thường xuyên cần truy cập dữ liệu của service khác, có thể ownership hoặc bounded context đang đặt sai; chỉ thêm API mới chưa chắc giải quyết được.

### 10.4. Không thay đổi rule theo một sự cố đơn lẻ mà chưa phân tích

Một incident có thể là tín hiệu quan trọng nhưng cần xác định:

- Lỗi do vi phạm boundary hay do implementation bug?
- Có phải một dependency bất thường hoặc một lần cấu hình sai?
- Rule hiện tại có thể ngăn lỗi này không?
- Siết rule có tạo chi phí lớn cho các use case hợp lệ khác không?
- Có thể giải quyết bằng test, observability hoặc runtime protection thay vì thay boundary không?

Sau một incident nghiêm trọng, có thể áp dụng biện pháp giảm rủi ro tạm thời ngay, nhưng quyết định kiến trúc lâu dài cần có phân tích.

## 11. Theo dõi sức khỏe của boundary rules

### 11.1. Chỉ số tuân thủ

| Chỉ số | Cách hiểu |
|---|---|
| New boundary violations | Số vi phạm mới trong pull request |
| Existing violations | Nợ kiến trúc còn lại |
| Exception count | Số ngoại lệ đang hoạt động |
| Expired exceptions | Ngoại lệ đã quá hạn |
| Public API usage | Consumer dùng public API đúng quy định |
| Forbidden import count | Import vào internal/forbidden package |
| Dependency cycle count | Chu trình theo cấp phân tích |
| Unauthorized data access | Truy cập/ghi dữ liệu ngoài owner |

Đừng tối ưu để mọi số bằng zero nếu điều đó dẫn đến workaround. Hãy theo dõi xu hướng, mức độ nghiêm trọng và thời gian xử lý.

### 11.2. Chỉ số tác động thay đổi

- Số module phải sửa cho một thay đổi implementation.
- Số consumer bị ảnh hưởng bởi breaking contract.
- Tỷ lệ release cần phối hợp nhiều team.
- Thời gian chờ owner review.
- Số service bị ảnh hưởng trong một incident.
- Thời gian khôi phục capability sau lỗi downstream.
- Tỷ lệ rollback có thể thực hiện độc lập.

Đây là bằng chứng để xem boundary rules có tạo ra lợi ích thực tế hay chỉ làm tăng số lượng kiểm tra.

### 11.3. Chỉ số runtime và reliability

- Dependency latency p95/p99.
- Timeout và retry rate.
- Circuit breaker open duration.
- Consumer lag và dead-letter count.
- Failure propagation.
- Fallback activation và fallback correctness.
- Error rate theo capability.

Metrics runtime giúp xác định boundary có cô lập lỗi tốt không. Không dùng số lượng service hoặc số request như đại diện duy nhất cho coupling.

### 11.4. Theo dõi chất lượng test

- Tỷ lệ public contract có contract test.
- Adapter có integration test phù hợp.
- Architecture rules được thực thi trong CI.
- Thời gian phát hiện boundary regression.
- Test flaky hoặc test phụ thuộc toàn hệ thống.
- Defect thoát ra production do incompatibility.

Coverage cao không đảm bảo boundary đúng. Ưu tiên test cho semantics và rủi ro ở ranh giới.

## 12. Ví dụ: điều chỉnh rule sau khi có bằng chứng mới

### 12.1. Rule ban đầu

~~~text
ARCH-HTTP-001:
  Domain and application modules must not call remote services directly.
  All outbound calls go through an adapter.
~~~

Mục đích là tránh domain/application phụ thuộc vào HTTP client và vendor SDK.

### 12.2. Bằng chứng mới

Sau vài tháng, một nhóm có use case cần gọi một service định danh nội bộ để xác minh token. Tracing cho thấy lời gọi này xảy ra trong application boundary, có timeout ngắn, contract ổn định và cần kết quả đồng bộ trước khi tiếp tục.

Nhóm đề xuất bỏ rule cho toàn application. Tuy nhiên, bằng chứng chỉ hỗ trợ một capability cụ thể, không hỗ trợ việc mở quyền gọi HTTP tùy ý.

### 12.3. Điều chỉnh có phạm vi

Rule mới:

~~~text
ARCH-HTTP-001:
  Domain must not depend on transport clients.
  Application may depend on an application-owned port.
  Only the approved identity adapter may use the identity HTTP client.
  The adapter must enforce the configured deadline and map errors.
~~~

Bổ sung:

- Identity port do application boundary sở hữu.
- Adapter có integration/contract test.
- Timeout và error mapping được kiểm tra.
- Các outbound call khác vẫn theo rule cũ.
- Exception có owner và review trigger.

Đây là điều chỉnh dựa trên bằng chứng, không phải bỏ nguyên tắc dependency inversion.

### 12.4. Kiểm tra sau điều chỉnh

Sau khi cập nhật rule:

- Architecture test xác nhận domain không import HTTP client.
- Chỉ identity adapter được import client cụ thể.
- Contract test xác minh request/response.
- Tracing xác nhận deadline và failure rate.
- Review sau một khoảng thời gian xác định xem ngoại lệ có còn cần thiết không.

Nếu sau này identity provider được thay, port vẫn giữ nguyên và chỉ adapter thay đổi.

## 13. Quy trình review định kỳ

Một chu kỳ review có thể gồm:

1. **Hàng tuần hoặc theo sprint:** xem vi phạm mới và ngoại lệ sắp hết hạn.
2. **Theo release:** kiểm tra breaking contract, dependency graph và compatibility.
3. **Sau incident:** xác định boundary có góp phần vào blast radius hay không.
4. **Theo quý hoặc khi có thay đổi lớn:** đánh giá lại ownership, module boundaries và fitness functions.
5. **Sau migration:** xóa exception, rule cũ và compatibility path không còn dùng.

Tần suất cần phù hợp quy mô hệ thống. Một module nhỏ có thể review trong code review thông thường; một nền tảng nhiều service có thể cần architecture owner và dashboard riêng.

Mỗi lần review cần kết thúc bằng một trong các quyết định:

- Giữ rule hiện tại vì bằng chứng vẫn ủng hộ.
- Nới rule có giới hạn và ghi exception.
- Siết rule để xử lý rủi ro mới.
- Thay boundary hoặc ownership.
- Loại bỏ rule đã lỗi thời.
- Thu thập thêm bằng chứng trước khi quyết định.

Không nên để review chỉ tạo danh sách vấn đề mà không có owner và hành động tiếp theo.

## 14. Những sai lầm khi duy trì boundary rules

### 14.1. Tài liệu hóa nhưng không enforce

Nếu quy tắc không được kiểm tra hoặc review, code có thể dần đi lệch. Chọn enforcement phù hợp với mức độ quan trọng.

### 14.2. Enforce cứng nhắc mà không có migration path

Một rule mới có thể chặn hàng trăm import legacy. Dùng report-only, chặn vi phạm mới và chuyển dần nếu cần.

### 14.3. Tạo quá nhiều rule nhỏ

Quá nhiều rule trùng lặp khiến developer khó hiểu điều gì thực sự quan trọng. Nhóm theo invariant và giữ một nguồn sự thật.

### 14.4. Đặt ngưỡng metrics tùy tiện

Giới hạn số dependency hoặc số file thay đổi không có ngữ cảnh dễ tạo workaround. Dùng metrics để phát hiện điểm cần review, không biến chúng thành mục tiêu máy móc.

### 14.5. Exception không có owner hoặc expiry

Ngoại lệ tồn tại lâu làm boundary mất ý nghĩa. Ghi rõ phạm vi, mitigation và điều kiện kết thúc.

### 14.6. Sửa rule nhưng quên sửa CI

Tài liệu và enforcement lệch nhau sẽ làm giảm niềm tin. Cập nhật đồng bộ và kiểm tra rule mới thực sự chạy.

### 14.7. Không lưu lịch sử quyết định

Nếu chỉ ghi trạng thái mới, người sau không biết vì sao rule thay đổi. Dùng ADR/supersede để giữ rationale và trade-off.

### 14.8. Chỉ nhìn source graph

Source graph không cho biết đầy đủ runtime, data access và release coordination. Kết hợp nhiều nguồn bằng chứng.

### 14.9. Không xem lại lợi ích sau khi enforce

Một rule có thể giảm import nhưng tăng coordination hoặc làm test khó hơn. Đo lại tác động thực tế và sẵn sàng điều chỉnh.

## 15. Checklist duy trì và điều chỉnh quy tắc

- [ ] Mỗi boundary rule có ID, scope, rationale và owner?
- [ ] Constraint có đủ cụ thể để kiểm tra?
- [ ] Must/should/guidance được phân biệt?
- [ ] Có fitness function hoặc review process phù hợp?
- [ ] CI và tài liệu mô tả cùng một rule?
- [ ] Vi phạm mới và legacy được phân loại riêng?
- [ ] Exception có requester, approver, mitigation và expiry?
- [ ] Có theo dõi exception hết hạn?
- [ ] Bằng chứng đến từ code, release, runtime, incident và developer feedback?
- [ ] Có phân biệt triệu chứng với nguyên nhân?
- [ ] Đã đặt câu hỏi phản chứng trước khi thay rule?
- [ ] ADR ghi context, decision, alternatives và consequences?
- [ ] Rule cũ được đánh dấu superseded khi thay thế?
- [ ] Có migration plan và compatibility window?
- [ ] Đã đo tác động sau thay đổi boundary?
- [ ] Có lịch review và owner cho hành động tiếp theo?

**Kết luận:** Boundary rules cần đủ cụ thể để được kiểm tra, đủ linh hoạt để đáp ứng thay đổi hợp lệ và đủ minh bạch để mọi nhóm hiểu lý do. Hãy bảo vệ các invariant quan trọng bằng fitness functions, gán owner cho rule và contract, quản lý exception có thời hạn, rồi điều chỉnh dựa trên bằng chứng từ code, release, runtime, incident và phản hồi phát triển. Mỗi thay đổi quy tắc cần đi cùng quyết định được ghi lại, enforcement và migration plan. Một kiến trúc bền vững không phải kiến trúc không bao giờ đổi ranh giới; đó là kiến trúc có thể giải thích vì sao ranh giới tồn tại, nhận ra khi bằng chứng đã đổi và điều chỉnh mà vẫn giữ được quyền sở hữu cùng khả năng cộng tác rõ ràng.

