# So sánh lợi ích cục bộ với chi phí cho bên gọi và toàn mô-đun

> **Chương:** Rủi ro và đánh đổi  
> **Trọng tâm:** Một thay đổi có thể làm class hoặc function hiện tại ngắn hơn, nhanh hơn hay dễ test hơn, nhưng đồng thời chuyển độ phức tạp sang caller, tăng coupling giữa module, thay đổi error semantics hoặc làm migration khó hơn. Bài học hướng dẫn đánh giá refactor ở nhiều cấp: implementation, API contract, consumer, module và hệ thống; nhận diện chi phí bị đẩy ra ngoài; so sánh lợi ích cục bộ với tổng chi phí vòng đời; và chọn phương án giữ cân bằng thay vì tối ưu một điểm đo riêng lẻ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **local improvement** với cải thiện thực sự của caller và toàn mô-đun.
2. Xác định externalities mà một thay đổi tạo ra: coupling, complexity, latency, error handling, data ownership, migration và operational burden.
3. Đánh giá API qua số lượng/độ khó của caller, semantics, compatibility và khả năng tiến hóa.
4. Dùng dependency graph, call sites, contract tests, change history và runtime evidence để kiểm chứng đánh đổi.
5. So sánh nhiều phương án bằng chi phí vòng đời, blast radius, reversibility và ownership.
6. Phát hiện tối ưu cục bộ như helper quá tổng quát, API quá linh hoạt, cache che latency, hoặc abstraction đẩy quyết định sang consumer.
7. Ghi quyết định refactor cùng lợi ích, chi phí, bên chịu tác động và điều kiện xem xét lại.

## 1. Vì sao lợi ích cục bộ có thể tạo chi phí hệ thống?

Khi refactor, developer thường nhìn vùng code đang sửa: method bớt dòng, class ít field, test chạy nhanh hơn hoặc complexity giảm. Những thay đổi đó có thể hữu ích, nhưng không nói hết tác động.

Ví dụ, một method nội bộ được rút gọn bằng cách thêm mười tham số tùy chọn cho caller. Implementation ngắn hơn, nhưng mọi consumer phải hiểu tổ hợp tham số, tự chọn default và xử lý những trạng thái không hợp lệ.

Một ví dụ khác: module report được tăng tốc bằng cache local. Latency của một request giảm, nhưng giờ phải xử lý invalidation, stale data, memory limit, cache stampede và consistency giữa nhiều instance.

**Local optimization** cải thiện một thành phần theo một tiêu chí. **System-level improvement** giảm tổng chi phí và rủi ro của những người/cấu phần chịu ảnh hưởng trong suốt vòng đời.

Không phải mọi externality đều xấu. Một adapter có thể tăng chút code trong module hiện tại nhưng giảm coupling ở hàng chục consumer. Cần đánh giá nơi chi phí xuất hiện và ai nhận được lợi ích.

## 2. Bốn góc nhìn khi đánh giá một thay đổi

| Góc nhìn | Câu hỏi chính | Bằng chứng |
| --- | --- | --- |
| **Implementation** | Code bên trong có đơn giản và đúng hơn không? | Complexity, tests, duplication, invariants. |
| **Caller/API** | Consumer phải làm thêm gì hoặc hiểu thêm gì? | Call sites, signatures, error handling, contract tests. |
| **Module** | Ownership, cohesion và dependency có tốt hơn không? | Import graph, change coupling, responsibility, public surface. |
| **System/operations** | Runtime, deployment và vận hành có thêm chi phí không? | Latency, throughput, failure rate, resource use, rollout, alerts. |

Một refactor có thể cải thiện một góc và làm xấu góc khác. Review cần nêu rõ trade-off thay vì kết luận bằng một metric.

## 3. Xác định bên chịu chi phí

Trước khi chọn phương án, lập danh sách ai bị ảnh hưởng: người gọi trực tiếp; consumer gián tiếp qua API/event/job/shared library; module sở hữu dữ liệu hoặc business policy; team vận hành và hỗ trợ; developer cần test/debug/migrate; người dùng cuối chịu latency, lỗi hoặc dữ liệu stale.

### 3.1. Caller không chỉ là call site trong cùng repository

Caller có thể là frontend/mobile client, service khác, scheduled job, message consumer, plugin/SDK bên thứ ba, script vận hành hoặc data pipeline. Nếu chỉ tìm references trong một folder, có thể bỏ sót contract bên ngoài. Xác minh API/event schema, deployment topology và integration docs trước khi thay public behavior.

### 3.2. Ma trận tác động

| Bên liên quan | Trước thay đổi | Sau thay đổi | Chi phí/lợi ích |
| --- | --- | --- | --- |
| Implementation owner | Logic phức tạp trong một method. | Logic tách thành policy và adapter. | Dễ test hơn; thêm wiring. |
| API caller | Gọi một operation đơn giản. | Phải truyền nhiều options. | Caller phức tạp hơn. |
| Module consumer | Phụ thuộc concrete repository. | Phụ thuộc contract ổn định. | Ít coupling hơn. |
| Operations | Một request/one read. | Cache và invalidation. | Latency thấp hơn; vận hành phức tạp hơn. |
| Migration team | Không có compatibility layer. | Adapter hỗ trợ hai contract. | Chuyển dần dễ hơn; adapter có thời hạn sống. |

## 4. Ví dụ xuyên suốt: tối ưu API tính tiến độ

Giả sử ProgressReportModule cung cấp:

~~~typescript
interface ProgressReportService {
  build(courseId: string): Promise<CourseProgressReport>;
}
~~~

Bên trong, service đọc rows, tính completion rate, làm rounding và định dạng report. Tách calculator có thể làm implementation rõ hơn:

~~~typescript
class CompletionRateCalculator {
  calculate(rows: readonly LearnerProgressRow[]): number {
    const required = rows.reduce(
      (sum, row) => sum + row.requiredLessons,
      0
    );
    if (required === 0) return 0;

    const completed = rows.reduce(
      (sum, row) => sum + Math.min(row.completedLessons, row.requiredLessons),
      0
    );
    return Math.round((completed / required) * 100);
  }
}
~~~

Đây là local improvement nếu calculator có responsibility rõ và có thể test độc lập. Nhưng cần xem API và consumer có phải thay đổi không.

### 4.1. Tối ưu implementation nhưng làm caller phức tạp

~~~typescript
interface ProgressReportService {
  build(
    courseId: string,
    includeInactive?: boolean,
    useCache?: boolean,
    roundingMode?: "floor" | "round" | "ceil",
    includeDetails?: boolean,
    fallbackToSnapshot?: boolean
  ): Promise<CourseProgressReport>;
}
~~~

Method implementation có thể ngắn nhờ helper, nhưng caller phải hiểu sáu tùy chọn và tổ hợp hợp lệ. Nếu options ảnh hưởng semantics, mỗi caller có thể tự chọn khác nhau.

### 4.2. Giữ API đơn giản và đưa policy về đúng owner

Nếu rounding mode là policy của report, service có thể lấy từ cấu hình/strategy thuộc module owner. Nếu caller thật sự cần chọn loại report, dùng request object có tên theo use case và validation rõ:

~~~typescript
type ProgressReportRequest = Readonly<{
  courseId: string;
  view: "active-learners" | "all-learners";
}>;

interface ProgressReportService {
  build(request: ProgressReportRequest): Promise<CourseProgressReport>;
}
~~~

Không phải mọi option đều sai. Hãy đặt quyết định ở nơi có ownership và lý do nghiệp vụ; tránh đẩy chi tiết implementation như useCache ra caller.

## 5. API surface và chi phí cho consumer

API là lời hứa với caller. Thêm tham số, kiểu trả về hoặc error variant đều có thể làm thay đổi công việc của consumer.

### 5.1. Tham số tùy chọn có thể tạo tổ hợp trạng thái

Với n boolean options, số tổ hợp có thể lên tới 2^n. Không phải tổ hợp nào cũng hợp lệ hoặc được test. Sáu boolean có thể tạo 64 trạng thái.

Một API có nhiều options thường cần quy tắc tương thích, validation tổ hợp không hợp lệ, documentation về default, tests cho combination có ý nghĩa và kế hoạch khi thêm option mới. Nếu options biểu diễn use case khác nhau, tách operation hoặc request type theo intent.

### 5.2. Default là một quyết định API

Thêm includeArchived = false có vẻ tiện, nhưng default có thể thay đổi kết quả caller cũ mong đợi nếu behavior trước đó khác. Default cần tương thích, được ghi rõ và test.

### 5.3. Error contract cũng là API surface

Đổi CourseNotFound thành ReportUnavailable có thể làm frontend retry sai hoặc trả thông báo sai. Đổi lỗi transient thành permanent ảnh hưởng queue. Giữ status/code/cause/retryability theo contract, hoặc version hóa thay đổi có chủ đích.

### 5.4. Compatibility và expand/contract

1. Thêm contract mới song song với contract cũ.
2. Adapter chuyển đổi request/response nếu cần.
3. Migrate consumer theo nhóm.
4. Đo usage và lỗi của contract cũ.
5. Thông báo deprecation và thời hạn.
6. Xóa contract cũ khi không còn consumer và có bằng chứng.

Không giữ compatibility layer vô thời hạn; ghi owner và removal condition.

## 6. Chi phí chuyển giao (cost shifting)

Một thay đổi có thể làm công việc của module A dễ hơn bằng cách bắt module B hoặc caller làm thêm.

### 6.1. Trả raw data để caller tự xử lý

Module report bỏ logic filter và trả toàn bộ rows. Module nhẹ hơn, nhưng mỗi caller phải lọc, hiểu schema và xử lý inactive learners. Một consumer quên filter có thể lộ dữ liệu hoặc tạo số liệu sai.

Nếu filter là business policy chung, module sở hữu policy nên thực hiện. Nếu mỗi consumer có nhu cầu khác nhau, contract phải biểu diễn capability và quyền truy cập rõ ràng.

### 6.2. Đẩy retry sang caller

Service bỏ retry để đơn giản implementation. Mỗi caller tự viết retry, với số lần, timeout và backoff khác nhau. Hệ thống có thể tạo retry storm và duplicate side effect.

Nếu retry thuộc semantics của adapter/use case, cần một owner thống nhất. Nếu caller thực sự quyết định deadline, contract nên cho truyền deadline/budget thay vì buộc từng nơi tự triển khai thuật toán retry.

### 6.3. Dùng exception chung để giảm class

Gộp nhiều error type thành OperationFailed làm số class ít đi, nhưng caller mất khả năng phân biệt not-found, forbidden, conflict và transient failure. Implementation gọn hơn, control flow toàn hệ thống kém chính xác.

## 7. Dependency và change coupling

Tách class không đảm bảo coupling giảm. Một abstraction mới có thể khiến nhiều module phụ thuộc vào shared package quá rộng.

### 7.1. Đếm consumer và hướng phụ thuộc

Kiểm tra module import module nào, dependency cycle mới, public type lộ từ infrastructure, consumer có phải sửa khi implementation đổi và interface có operation không được dùng.

### 7.2. Fan-in và fan-out

- **Fan-in:** số consumer phụ thuộc vào một module/API.
- **Fan-out:** số dependency mà một module gọi tới.

Fan-in cao không tự xấu; một domain policy ổn định có thể được nhiều consumer dùng. Nhưng API fan-in cao cần contract và compatibility cẩn trọng. Fan-out cao có thể tăng failure modes và chi phí test.

### 7.3. Shared utility có thể thành coupling hub

Extract logic vào SharedUtils giúp bỏ duplicate tại chỗ nhưng tạo module chung không có domain ownership. Consumer phụ thuộc helper details, và thay đổi nhỏ ảnh hưởng nhiều nơi. Chỉ tạo shared abstraction khi semantics và lý do thay đổi thực sự chung; đặt owner, contract và scope rõ.

## 8. Runtime trade-offs: latency, throughput và resource

| Thay đổi | Lợi ích cục bộ | Chi phí/rủi ro toàn hệ thống |
| --- | --- | --- |
| Thêm cache trong module | Request nhanh hơn. | Staleness, invalidation, memory, stampede. |
| Parallelize calls | Giảm latency một request. | Tăng concurrency, load downstream và rate limit. |
| Batch nhiều request | Giảm round trips. | Payload lớn, latency tail và retry granularity. |
| Lazy load | Tránh tải dữ liệu không dùng. | N+1 query và latency khó dự đoán. |
| Retry tại nhiều tầng | Một lỗi đơn lẻ có vẻ tự phục hồi. | Khuếch đại traffic và kéo dài request. |
| Tăng timeout | Ít lỗi timeout hơn ở một caller. | Giữ connection/thread/resource lâu hơn. |

### 8.1. Đo đúng loại latency

Không chỉ đo average latency. Xem p95/p99, queue wait, downstream time, retry count và resource saturation. Một thay đổi có thể cải thiện median nhưng làm tail latency xấu hơn.

### 8.2. Cache là một hợp đồng consistency

Trước khi thêm cache, xác định TTL/invalidation owner, read-your-writes requirement, stale data tolerance, cache key/tenant isolation, behavior khi cache unavailable, memory limit và eviction. Nếu query có thể index tốt, cache có thể là chi phí không đáng.

### 8.3. Parallelism không miễn phí

Gọi đồng thời nhiều provider có thể giảm latency nếu chúng độc lập, nhưng tăng peak concurrency và load. Cần bounded concurrency, cancellation, timeout và rate limit. Không parallelize khi có ordering/invariant giữa các bước.

## 9. Data ownership và consistency

Một refactor có thể làm module nhỏ hơn bằng cách chuyển dữ liệu hoặc cập nhật sang nơi khác. Điều này thay đổi consistency model và failure modes.

### 9.1. Single source of truth

Nếu cùng một business fact được lưu ở hai module, xác định module nào sở hữu, ai được ghi và cách đồng bộ. Duplicate storage không tự sai nếu là read model/materialized view có contract rõ; nhưng không nên có hai nơi cùng tự quyết định giá trị canonical.

### 9.2. Transaction boundary

Tách một operation thành hai service có thể làm mất atomic transaction. Nếu bước đầu commit nhưng bước sau thất bại, cần saga/compensation/outbox hoặc trạng thái pending được biểu diễn rõ.

### 9.3. Eventual consistency phải được caller hiểu

Nếu API trước đây trả dữ liệu vừa ghi, sau refactor chuyển sang event-driven projection cập nhật trễ, caller cần biết freshness guarantee. Đây không còn là implementation detail nếu thay đổi user-visible behavior.

## 10. Error handling và observability là chi phí của caller

Khi chuyển logic sang adapter hoặc module khác, đảm bảo thông tin lỗi không bị mất: error code ổn định, cause chain, retryability/Retry-After, correlation/operation ID, partial outcome và safe message cho public caller.

Nếu module mới log nhưng không propagate error, caller có thể tưởng operation thành công. Nếu mọi tầng đều log cùng lỗi, vận hành nhận log trùng. Chọn boundary có đủ context để log và giữ semantics cho caller.

## 11. Testability: dễ test cho ai?

Tách class có thể làm unit test dễ hơn nhưng integration test khó hơn nếu tạo nhiều seam hoặc mock sâu. Đánh giá:

- Caller có thể test contract mà không biết implementation không?
- Có cần mock quá nhiều interface chỉ để dựng một use case?
- Test có còn xác nhận behavior end-to-end quan trọng?
- Fake implementation có thể lệch semantics của real adapter?
- Test setup có chuyển thành graph phức tạp?

Mục tiêu là test ở đúng boundary, không tối đa hóa số unit test hoặc số interface.

## 12. Ma trận đánh đổi khi review refactor

| Dimension | Cải thiện cục bộ | Chi phí cần kiểm tra |
| --- | --- | --- |
| Readability | Method ngắn hơn. | Caller phải hiểu nhiều abstraction hơn? |
| Reuse | Một helper dùng chung. | Semantics có thật sự chung; coupling hub? |
| API flexibility | Nhiều options. | Số trạng thái hợp lệ, documentation, testing? |
| Performance | Cache/parallel/batch. | Freshness, load, memory, tail latency? |
| Error handling | Một exception type. | Caller mất khả năng phân loại? |
| Persistence | Tách repository/service. | Transaction/consistency có thay đổi? |
| Testability | Nhiều interface/mock. | Integration behavior có còn được kiểm chứng? |
| Deployment | Chia module/service. | Versioning, network failure, observability, ownership? |
| Migration | Adapter compatibility. | Adapter tồn tại bao lâu, ai xóa? |

Một review tốt nêu lợi ích chính, chi phí chuyển sang đâu và ai sẽ sở hữu chi phí đó.

## 13. Quy trình đánh giá phương án

1. **Mô tả vấn đề:** smell nào, ở đâu, evidence nào cho thấy chi phí hiện tại?
2. **Xác định mục tiêu:** điều gì cần tốt hơn và behavior nào phải giữ?
3. **Liệt kê caller/owner:** trực tiếp, gián tiếp, external và operational.
4. **Đề xuất nhiều phương án:** refactor nhỏ, thay contract, adapter, giữ nguyên, mitigation.
5. **Vẽ tác động:** dependency, data flow, error flow, runtime và migration.
6. **Ước lượng lifecycle cost:** implementation, tests, rollout, support và removal.
7. **Kiểm chứng rủi ro:** characterization/contract tests, spike, benchmark hoặc production evidence.
8. **Chọn phương án:** nêu trade-off được chấp nhận và người chịu trách nhiệm.
9. **Đặt trigger xem lại:** metric, incident, consumer growth, contract change hoặc deadline.
10. **Review sau rollout:** kiểm tra kết quả thực tế có đúng giả định ban đầu không.

## 14. Ví dụ review: cache để làm report module nhanh hơn

### Phương án A — Cache bên trong module

Module tự cache report 5 phút. Caller vẫn dùng API cũ.

**Lợi ích:** caller đơn giản; implementation giảm database reads.

**Chi phí:** module phải quản lý invalidation, tenant-aware cache key, memory, stale data, stampede và fallback.

### Phương án B — Mỗi caller tự cache

Module không đổi; frontend, job và API gateway tự cache.

**Lợi ích:** mỗi caller tự chọn TTL theo nhu cầu.

**Chi phí:** freshness phân tán; invalidation không đồng nhất; một caller có thể hiển thị stale report lâu hơn caller khác.

### Phương án C — Read model có freshness contract

Một projection chuyên biệt cập nhật bất đồng bộ; API trả generatedAt/freshness metadata.

**Lợi ích:** query rẻ, semantics freshness minh bạch, owner rõ.

**Chi phí:** eventual consistency, projection lag, rebuild/reconciliation và vận hành pipeline.

Không có phương án luôn đúng. Chọn dựa trên freshness requirement, load, số consumer, khả năng vận hành và chi phí vòng đời.

## 15. Các anti-pattern tối ưu cục bộ

### 15.1. Extract mọi thứ vào SharedUtils

LOC trong module giảm, nhưng semantics bị gom vào package không owner. Consumer phụ thuộc helper chung và thay đổi lan rộng.

### 15.2. API có quá nhiều boolean/options

Implementation linh hoạt, nhưng caller phải hiểu nhiều tổ hợp và default. Tách use case hoặc policy về đúng owner.

### 15.3. Caller phải tự tái tạo business rule

Module trả raw data để đơn giản; consumer mỗi nơi lọc/tính khác nhau. Policy bị phân tán và có thể lệch.

### 15.4. Retry ở mọi tầng

Mỗi module tự retry để tăng resilience cục bộ; toàn hệ thống khuếch đại traffic. Chỉ định retry owner và budget.

### 15.5. Cache không có freshness contract

Request nhanh hơn nhưng caller không biết dữ liệu cũ đến đâu. Định nghĩa consistency và metadata.

### 15.6. Interface chỉ chuyển tiếp

Thêm abstraction nhưng không che dependency, không định nghĩa contract và không có consumer benefit. Đây là indirection, không phải boundary hữu ích.

### 15.7. Chuyển lỗi thành generic success/failure

Code ngắn hơn nhưng caller không phân biệt expected error, transient failure và partial success. Giữ error semantics.

## 16. Tình huống đối chiếu

### A — Method ngắn hơn, caller dài hơn

Một function nhận sáu flags; mỗi caller tự phối hợp flags. Lợi ích cục bộ đã chuyển complexity sang consumer. Đánh giá request type theo intent hoặc operation riêng.

### B — Duplicate logic được gom đúng owner

Ba consumer cùng tính eligibility. Policy module có contract rõ và test dùng chung. Caller giảm logic, module owner nhận responsibility có chủ đích.

### C — Shared helper trở thành hub

Helper được dùng bởi 20 module nhưng không có domain owner. Thay đổi nhỏ tạo regression rộng. Xem lại cohesion và tách capability/ownership.

### D — Cache giảm latency, tăng stale data

Median latency giảm nhưng report cũ xuất hiện sau enrollment update. Freshness là contract; cần invalidation/version hoặc chấp nhận stale window rõ ràng.

### E — Parallelism làm quá tải downstream

Một request gọi 10 API đồng thời. Latency đơn request giảm nhưng rate limit tăng. Giới hạn concurrency và đánh giá load toàn hệ thống.

### F — Repository split làm mất transaction

Hai bước trước cùng transaction nay ở hai service. Cần xác định consistency/compensation; không coi là refactor thuần cấu trúc.

### G — Generic exception làm caller retry sai

Not-found và timeout cùng thành OperationFailed. Queue retry not-found vô hạn. Khôi phục error taxonomy và retryability.

### H — API mới phá consumer cũ

Một parameter bắt buộc được thêm vào shared SDK. Consumer chưa deploy cùng lúc bị lỗi. Dùng default tương thích hoặc versioned contract/expand-contract.

### I — Adapter giúp migration

Adapter thêm code trong module nhưng giữ public contract ổn định khi chuyển database. Đây có thể là system-level improvement dù local LOC tăng.

### J — Tách microservice để giảm class size

Class nhỏ hơn nhưng thêm network, deployment, tracing, retries và distributed failure. Chỉ tách khi boundary/ownership và operational capability đủ rõ.

### K — Lazy loading tạo N+1

Một module chỉ load data khi caller truy cập; số query tăng theo số row. Đo query count và latency tail; cân nhắc explicit batch API.

### L — Bỏ validation để đơn giản module

Caller được yêu cầu validate input. Một consumer quên kiểm tra, dữ liệu sai đi vào core. Validation invariant phải được bảo vệ ở boundary có ownership.

### M — Tách interface quá nhỏ

Consumer cần mock 12 interface để test một use case. Kiểm tra capability cohesion; nhóm operation có semantics/owner chung khi hợp lý.

### N — Tăng timeout che lỗi downstream

Timeout tăng làm ít request fail hơn ở caller nhưng giữ connection lâu và làm queue backlog. Theo dõi saturation và p95/p99.

### O — Async projection thay read-your-writes

API trả projection trễ sau khi command thành công. Nếu caller cần đọc ngay dữ liệu mới, phải có freshness/consistency contract hoặc read-your-writes path.

### P — Metric local đẹp nhưng change coupling tăng

Complexity giảm, nhưng mỗi policy change phải sửa adapter, facade và ba consumer. Đánh giá change impact thực tế, không chỉ complexity.

### Q — Compatibility adapter tồn tại mãi

Adapter giúp chuyển dần nhưng không có usage metric/removal date. Đặt owner, deprecation signal và condition để xóa.

### R — Local optimization đúng mục tiêu

Pure calculator được tách ra, API không đổi, caller không thêm bước, tests dễ hơn và dependency giảm. Đây là cải thiện có lợi cả local lẫn module.

## 17. Bài tập tự kiểm tra

### Bài 1 — Method ngắn, API phức tạp

Một method được rút gọn nhưng thêm sáu boolean options. **Gợi ý:** Đếm tổ hợp, xác định intent và caller burden; local LOC không đủ.

### Bài 2 — Cache ở nhiều caller

Frontend và job có TTL khác nhau, dữ liệu hiển thị không nhất quán. **Gợi ý:** Xác định freshness policy và owner; đừng phân tán invalidation nếu policy chung.

### Bài 3 — SharedUtils

Helper dùng chung làm 20 module phụ thuộc. **Gợi ý:** Kiểm tra semantics/owner và change coupling; có thể tách theo capability.

### Bài 4 — Generic error

Not-found và timeout cùng thành OperationFailed. **Gợi ý:** Caller mất khả năng retry đúng; giữ error code/cause/retryability.

### Bài 5 — Transaction bị chia

Refactor tách hai repository sang hai service. **Gợi ý:** Đánh giá atomicity, compensation, outbox và partial state.

### Bài 6 — Performance benchmark

Local benchmark nhanh hơn 30%, production p99 tăng. **Gợi ý:** Đo downstream load, contention, concurrency và tail latency; benchmark local không đại diện hệ thống.

### Bài 7 — Public API option

SDK thêm parameter bắt buộc. **Gợi ý:** Xác định external callers, compatibility/versioning và rollout.

### Bài 8 — Raw data

Module bỏ filter để caller tự lọc. **Gợi ý:** Xác định business policy owner và nguy cơ consumer bỏ sót filter.

### Bài 9 — Parallel calls

Request nhanh hơn nhưng downstream throttling tăng. **Gợi ý:** Bounded concurrency, budget và load test.

### Bài 10 — Lazy loading

Code ít query ban đầu nhưng phát sinh N+1. **Gợi ý:** Đo query count, batch semantics và latency tail.

### Bài 11 — Interface proliferation

Test cần mock 12 interface. **Gợi ý:** Xem interface có capability cohesion không; test contract thay vì mock implementation graph.

### Bài 12 — Compatibility adapter

Adapter tăng LOC nhưng consumer chuyển dần không downtime. **Gợi ý:** Có thể là lợi ích hệ thống; ghi owner và removal trigger.

### Bài 13 — Timeout tăng

Request ít timeout nhưng connection pool cạn. **Gợi ý:** Đánh giá resource occupancy, queue wait và downstream saturation.

### Bài 14 — Eventual consistency

Command trả thành công nhưng read model cập nhật sau vài giây. **Gợi ý:** Caller phải biết freshness contract; thêm version/timestamp hoặc read-your-writes strategy.

### Bài 15 — Duplicate policy

Ba consumer có rule giống nhau nhưng một consumer cần biến thể hợp lệ. **Gợi ý:** Tách shared invariant khỏi policy riêng; không ép abstraction quá rộng.

### Bài 16 — Microservice split

Class nhỏ hơn nhưng thêm deploy/observability/network. **Gợi ý:** Tính total lifecycle cost và operational ownership trước khi tách.

### Bài 17 — Metric đẹp, caller burden tăng

Complexity giảm nhưng mọi consumer phải truyền 8 tham số. **Gợi ý:** Đánh giá API surface và nơi sở hữu policy; không dùng metric local làm kết luận.

### Bài 18 — Local improvement toàn diện

Calculator thuần được tách, API giữ nguyên, dependency giảm và test dễ hơn. **Gợi ý:** Đây là cải thiện nhiều cấp; ghi baseline/after evidence để xác nhận.

## 18. Mẫu review trade-off

~~~text
Change / refactor:
Local benefit:
Affected callers / consumers:
Module owners:
API or behavior changes:
Dependency impact:
Runtime / data / operational impact:
Cost shifted to:
Lifecycle cost:
Alternatives considered:
Evidence / tests / measurements:
Accepted trade-offs:
Mitigations:
Owner:
Revisit trigger:
~~~

### 18.1. Checklist trước khi duyệt

- [ ] Lợi ích cục bộ được mô tả cụ thể?
- [ ] Đã liệt kê direct, indirect và external callers?
- [ ] API/error/data semantics có thay đổi không?
- [ ] Complexity có bị chuyển sang caller/module khác?
- [ ] Dependency direction, fan-in/fan-out và change coupling đã được xem?
- [ ] Latency, throughput, resource, consistency và failure modes được kiểm tra khi liên quan?
- [ ] Migration/compatibility/rollback có owner?
- [ ] Tests xác minh contract ở đúng boundary?
- [ ] Tổng chi phí vòng đời có hợp lý so với lợi ích?
- [ ] Trade-off, mitigation và trigger được ghi rõ?

## 19. Ghi nhớ

- **Đừng chỉ tối ưu nơi đang sửa.** Theo dõi caller, module consumer và vận hành.
- **Lợi ích cục bộ có thể chuyển chi phí ra ngoài:** options, retry, filtering, error handling, cache invalidation và migration.
- **API là hợp đồng với consumer.** Tham số, default, error type, freshness và compatibility đều ảnh hưởng caller.
- **Dependency và ownership quan trọng hơn số file.** Shared helper không có owner có thể trở thành coupling hub.
- **Runtime thay đổi tạo externality:** cache, parallelism, timeout, batching và lazy loading ảnh hưởng load/freshness/tail latency.
- **Tách module có thể thay consistency và transaction semantics.** Ghi rõ partial failure và recovery.
- **Đo ở cấp hệ thống:** call sites, change impact, contract tests, p95/p99, resource use và operational burden.
- **Chọn phương án theo lifecycle cost.** Một adapter làm local code dài hơn vẫn có thể giảm tổng chi phí.
- **Ghi trade-off và trigger.** Người review cần biết ai nhận chi phí và khi nào quyết định được xem lại.

Trước khi chấp nhận một refactor, hãy hỏi: **“Ai được lợi, ai phải làm thêm việc?”, “Độ phức tạp đã biến mất hay chỉ chuyển sang caller/module khác?”, “Contract, consistency và vận hành có thay đổi không?”**. Một thay đổi tốt làm rõ nơi sở hữu quyết định và giảm tổng chi phí thay đổi, thay vì chỉ làm một phần code trông đơn giản hơn.
