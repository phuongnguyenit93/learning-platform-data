# Đo hiệu năng khi thay đổi cấu trúc có khả năng ảnh hưởng đường chạy quan trọng

## Mục tiêu bài học

Refactoring thay đổi cách tổ chức code để mã dễ hiểu, dễ kiểm thử và dễ thay đổi hơn. Tuy vậy, một thay đổi cấu trúc cũng có thể ảnh hưởng đường chạy quan trọng: thêm một lần gọi qua abstraction, tăng số query, tạo object nhiều hơn, làm mất cache locality, đổi thứ tự xử lý hoặc thêm bước tuần tự vào luồng vốn có thể chạy song song.

Hai implementation có cùng output vẫn có thể có chi phí thực thi khác nhau. Test chức năng pass không chứng minh latency, throughput, memory hoặc khả năng chịu tải được giữ nguyên. Khi thay đổi có khả năng tác động tới hiệu năng, nhóm cần đo trước và sau bằng cùng workload, cùng môi trường và cùng phương pháp.

Bài học **“Đo hiệu năng khi thay đổi cấu trúc có khả năng ảnh hưởng đường chạy quan trọng”** hướng dẫn cách xác định critical path, chọn chỉ số phù hợp, xây dựng benchmark có thể tái lập, profile để tìm nguyên nhân và đánh giá đánh đổi giữa cấu trúc với hiệu năng. Mục tiêu là đưa ra quyết định dựa trên bằng chứng, không tối ưu theo cảm giác hoặc một lần chạy may mắn.

Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì. Đo hiệu năng bổ sung bằng chứng khi chọn kỹ thuật refactoring: có thể tách trách nhiệm mà vẫn giữ đường chạy quan trọng trong giới hạn chấp nhận được, hoặc cần điều chỉnh thiết kế khi chi phí runtime tăng đáng kể.

Sau bài học, bạn có thể:

- Xác định đường chạy quan trọng và workload đại diện trước khi thay đổi cấu trúc.
- Phân biệt latency, throughput, error rate, resource usage và chi phí theo từng request.
- Chọn p50, p95, p99, throughput và số liệu CPU, memory, allocation hoặc query theo mục tiêu.
- Thiết lập baseline và so sánh trước/sau trong điều kiện tương đương.
- Phân biệt benchmark vi mô với đo hiệu năng ở cấp use case hoặc hệ thống.
- Dùng profiler, trace và flame graph để xác định nơi tiêu tốn thời gian.
- Nhận biết warm-up, JIT, cache, GC, concurrency và dữ liệu thử nghiệm có thể làm sai lệch kết quả.
- Đánh giá trade-off giữa abstraction, coupling, maintainability và runtime cost.
- Đặt ngưỡng chấp nhận, điều kiện dừng và phương án rollback.
- Viết báo cáo hiệu năng có phương pháp, kết quả, độ biến động và giới hạn.

## 1. Vì sao refactoring cần đo hiệu năng?

Refactoring thường được kỳ vọng giữ hành vi quan sát được. Tuy nhiên, cùng một kết quả nghiệp vụ có thể được tạo ra bằng những đường thực thi có chi phí khác nhau.

Ví dụ, một method trước đây truy cập dữ liệu trực tiếp trong bộ nhớ. Sau khi tách thành nhiều service, mỗi bước lại truy vấn repository hoặc gọi qua network. Kết quả vẫn đúng, nhưng một request có thể tăng từ một query lên nhiều query.

Một số thay đổi cấu trúc có thể ảnh hưởng runtime:

- Extract Method tạo thêm call boundary; thường nhỏ nhưng có thể quan trọng trong vòng lặp cực nóng hoặc khi runtime không inline được.
- Extract Class có thể tăng object allocation hoặc tạo nhiều indirection.
- Dependency Injection có thể thêm lookup hoặc proxy nếu wiring nằm trên hot path.
- Move Method có thể làm thay đổi dữ liệu cần truyền, số lần đọc hoặc cache locality.
- Tách module có thể biến lời gọi nội bộ thành RPC hoặc message.
- Thay Duplicate Code bằng abstraction có thể thêm dispatch, allocation hoặc lookup.
- Tách một Long Method thành pipeline có thể tạo collection trung gian hoặc nhiều lần duyệt dữ liệu.
- Thay cache cục bộ bằng service dùng chung có thể tăng contention.
- Thay tuần tự bằng async/event có thể cải thiện throughput nhưng tăng latency từng giao dịch hoặc độ trễ nhất quán.

Không phải mọi chi phí đều đáng lo. Một vài nanosecond ở đường không quan trọng có thể không đáng để đổi thiết kế. Một lần gọi database thêm vào endpoint có lưu lượng lớn có thể đáng kể.

**Đo hiệu năng để hiểu tác động của thay đổi trong workload thật sự có ý nghĩa, không phải để chứng minh mọi abstraction đều miễn phí.**

## 2. Xác định critical path trước khi đo

Critical path là đường xử lý có ảnh hưởng đáng kể đến mục tiêu hiệu năng của hệ thống. Nó có thể là:

- Request HTTP từ lúc nhận đến lúc trả response.
- Luồng xác nhận ghi danh có gọi payment gateway.
- Một job xử lý hàng nghìn bản ghi.
- Consumer xử lý message trong queue.
- Trang báo cáo cần tổng hợp nhiều dữ liệu.
- Một vòng lặp tính toán được gọi hàng triệu lần.
- Startup path ảnh hưởng thời gian sẵn sàng nhận traffic.

Hãy bắt đầu bằng câu hỏi sản phẩm/vận hành:

1. Người dùng hoặc hệ thống đang chờ điều gì?
2. Đoạn xử lý nào chiếm phần lớn thời gian?
3. Đường chạy nào có tần suất cao hoặc tải lớn?
4. Chỉ số nào có SLO/SLA hoặc ngưỡng vận hành?
5. Thay đổi refactor có chạm vào đoạn đó không?
6. Nếu chậm hơn, tác động tới người dùng, chi phí hoặc backlog là gì?

### Ví dụ đường chạy

~~~mermaid
flowchart LR
    A["HTTP Request"] --> B["Controller"]
    B --> C["Enrollment Use Case"]
    C --> D["Load Enrollment"]
    C --> E["Eligibility Policy"]
    C --> F["Payment Gateway"]
    C --> G["Save State"]
    G --> H["Publish Event"]
    H --> I["HTTP Response"]
~~~

Nếu refactor chỉ tách Eligibility Policy nhưng policy được gọi trong mỗi request, hãy đo latency của use case và CPU time của policy. Nếu refactor thay event publishing hoặc transaction, cần đo cả request latency lẫn queue lag/processing delay.

### Đừng chỉ đo method vừa sửa

Một method có thể nhanh hơn nhưng toàn request chậm hơn vì caller tạo thêm object, query hoặc serialization. Ngược lại, một method riêng lẻ chậm hơn đôi chút có thể giúp giảm tổng số thao tác hoặc contention.

Đo ở ít nhất một cấp phù hợp với mục tiêu:

- Method/function.
- Use case hoặc endpoint.
- Worker/job.
- Hệ thống hoặc service boundary.

## 3. Chọn workload đại diện

Benchmark chỉ có ý nghĩa nếu workload tương tự điều kiện cần phục vụ.

Ghi lại:

- Kích thước và phân bố dữ liệu.
- Tỷ lệ request theo từng loại.
- Tỷ lệ cache hit/miss.
- Mức concurrency.
- Tần suất lỗi/retry.
- Kích thước payload.
- Số lượng consumer hoặc worker.
- Warm/cold start.
- Độ dài batch.
- Các trường hợp hiếm nhưng có chi phí cao.

Ví dụ với endpoint ghi danh:

| Workload | Dữ liệu | Tỷ lệ minh họa | Vì sao cần đo |
| --- | --- | ---: | --- |
| Tra cứu thành công | Ghi danh tồn tại, cache hit | 60% | Luồng phổ biến |
| Tra cứu cache miss | Phải đọc database | 20% | Đo chi phí nguồn dữ liệu |
| Không đủ điều kiện | Policy trả kết quả từ chối | 10% | Kiểm tra nhánh business |
| Tenant lớn | Nhiều dữ liệu liên quan | 8% | Phát hiện tăng chi phí theo quy mô |
| Dependency chậm | Gateway/repository latency cao | 2% | Kiểm tra tail latency và timeout |

Tỷ lệ chỉ minh họa. Hãy lấy phân bố từ telemetry hợp lệ hoặc yêu cầu sản phẩm, không tự coi ví dụ là traffic thật.

### Workload trung bình có thể che giấu trường hợp xấu

Một benchmark chỉ dùng 10 bản ghi có thể không phát hiện thuật toán \(O(n^2)\) khi dữ liệu tăng lên 100.000 bản ghi. Một benchmark chỉ dùng cache hit có thể bỏ qua query chậm khi cache miss.

Chọn nhiều kích thước dữ liệu khi độ phức tạp tăng theo input. Ghi rõ workload nào là phổ biến, workload nào đại diện cho giới hạn hoặc worst case hợp lý.

## 4. Chọn chỉ số theo câu hỏi

Không có một chỉ số duy nhất mô tả toàn bộ hiệu năng.

| Chỉ số | Ý nghĩa | Hữu ích khi |
| --- | --- | --- |
| Latency | Thời gian hoàn tất một thao tác | Đo trải nghiệm một request/job |
| Throughput | Số thao tác hoàn tất trong một đơn vị thời gian | Đánh giá năng lực xử lý |
| Error rate | Tỷ lệ thao tác lỗi hoặc timeout | Kiểm tra hiệu năng có làm tăng lỗi |
| CPU usage/time | Tài nguyên xử lý hoặc thời gian CPU | Tìm chi phí tính toán |
| Memory/heap | Bộ nhớ sử dụng | Phát hiện allocation hoặc retention |
| Allocation rate | Tốc độ tạo object/byte | Đánh giá allocation pressure và GC |
| GC pause/time | Chi phí garbage collection | Runtime có GC |
| I/O wait | Thời gian chờ I/O | Database, file, network |
| Query count | Số query trên một use case | Phát hiện N+1 hoặc query dư |
| Queue lag | Độ trễ giữa message được tạo và xử lý | Async/event processing |
| Lock/contention | Thời gian chờ khóa/tài nguyên dùng chung | Concurrency và shared cache |

Chọn 2–5 chỉ số chính có liên hệ trực tiếp với rủi ro. Các chỉ số khác có thể dùng để giải thích nguyên nhân.

### Latency không phải throughput

- Latency trả lời: một request mất bao lâu?
- Throughput trả lời: hệ thống hoàn tất bao nhiêu request trong một khoảng thời gian?

Một hệ thống có thể tăng throughput bằng cách xử lý nhiều request song song nhưng làm tail latency tăng do contention. Cần đo cả hai nếu thay đổi liên quan đến concurrency.

## 5. Dùng percentile thay vì chỉ nhìn trung bình

Latency thường có phân bố lệch. Một số request rất chậm có thể bị che bởi nhiều request nhanh.

- **p50:** một nửa request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- **p95:** 95% request hoàn tất không vượt quá giá trị này; 5% còn lại chậm hơn.
- **p99:** 99% request hoàn tất không vượt quá giá trị này; 1% còn lại chậm hơn.

Ví dụ:

| Phiên bản | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Trước refactor | 42 ms | 110 ms | 240 ms |
| Sau refactor | 40 ms | 165 ms | 410 ms |

p50 tốt hơn nhưng p95/p99 xấu hơn đáng kể. Điều này có thể cho thấy phần lớn request không đổi, nhưng một nhóm nhỏ gặp contention, cache miss hoặc đường xử lý chậm.

Đây là số liệu minh họa. Khi báo cáo thật, ghi số request, thời gian thu thập, cách tính percentile và độ ổn định của môi trường.

### Percentile không phải trung bình cộng của các batch

Nếu gộp percentile từ nhiều nhóm, không lấy trung bình đơn giản của p95 từng nhóm để suy ra p95 toàn bộ. Cần tính percentile trên dữ liệu mẫu phù hợp hoặc dùng histogram có thể merge đúng cách.

## 6. Tạo baseline trước khi thay đổi

Baseline là kết quả đo trên implementation hiện tại trong điều kiện đã xác định. Nó cho phép so sánh sau refactor.

Một baseline tối thiểu ghi:

- Commit SHA và branch.
- Phiên bản runtime/compiler/dependency.
- Cấu hình build và feature flags.
- Hardware/container resource limit.
- Dataset và seed.
- Workload và concurrency.
- Warm-up và thời gian đo.
- Lệnh benchmark/test.
- Số lần lặp và kết quả từng lần.
- p50/p95/p99 hoặc metric phù hợp.
- CPU/memory/query count nếu liên quan.
- Known issue hoặc biến động môi trường.

Ví dụ mẫu:

~~~text
Baseline:
  Commit: abc1234
  Runtime: Node.js version được ghi trong CI
  Build: production mode
  Dataset: enrollment-seed-v3
  Workload: 70% lookup, 20% cache miss, 10% policy reject
  Concurrency: 40 clients
  Warm-up: 2 phút
  Measurement: 8 phút
  Runs: 5

Metrics:
  p50 latency:
  p95 latency:
  p99 latency:
  throughput:
  error rate:
  CPU:
  memory:
  query/request:

Environment:
  runner/container:
  database:
  cache:
  network:
  notes:
~~~

Không ghi credential, token hoặc dữ liệu cá nhân thật vào benchmark artifact. Dùng dataset giả lập hoặc đã được xử lý theo chính sách dữ liệu.

## 7. Thiết kế phép đo trước/sau công bằng

So sánh có ý nghĩa cần giữ các điều kiện giống nhau:

- Cùng hardware hoặc cùng loại runner.
- Cùng giới hạn CPU/memory.
- Cùng runtime và compiler flags.
- Cùng database schema, index và dataset.
- Cùng cache state hoặc đo riêng warm/cold.
- Cùng request mix và concurrency.
- Cùng số lần warm-up.
- Cùng thời gian đo.
- Cùng cách tính percentile.
- Cùng mức tải của các dependency ngoài.

Nếu thay đổi runtime version cùng lúc với refactor, không thể quy toàn bộ khác biệt cho refactor. Hãy tách biến hoặc ghi rõ đây là phép so sánh nhiều thay đổi.

### Chạy theo cặp khi có thể

Một cách giảm ảnh hưởng drift của môi trường:

1. Chạy baseline A.
2. Chạy candidate B.
3. Chạy lại A nếu môi trường có thể thay đổi.
4. Lặp chuỗi A/B nhiều lần.
5. So sánh phân bố và độ biến động, không chỉ một con số.

Nếu môi trường dùng chung và có traffic khác, chạy benchmark trong cửa sổ yên tĩnh hoặc môi trường cô lập. Ghi các yếu tố không kiểm soát được.

## 8. Warm-up, JIT, cache và garbage collection

Kết quả lần chạy đầu có thể khác các lần sau.

### Warm-up

Runtime có JIT có thể tối ưu code sau một số lần thực thi. Class loading, connection pool và lazy initialization cũng có thể làm lần đầu chậm hơn.

Tách:

- Startup/cold-start latency.
- Warm-up period.
- Steady-state measurement.

Nếu mục tiêu là startup, không loại bỏ cold start. Nếu mục tiêu là steady-state request, warm-up cần đủ để hệ thống ổn định.

### Cache

Đo warm cache và cold cache riêng nếu cache ảnh hưởng đáng kể. Không so bản A có cache nóng với bản B vừa restart.

### Garbage collection

Allocation cao có thể làm GC chạy thường xuyên hơn hoặc pause dài hơn. Ghi allocation rate, heap và GC time khi nghi ngờ refactor tạo nhiều object trung gian.

### Connection pool

Số connection, pool warm-up và giới hạn database có thể thay đổi kết quả. Đảm bảo cả hai phiên bản dùng cùng cấu hình và trạng thái pool.

## 9. Benchmark vi mô và benchmark cấp use case

### Microbenchmark

Đo một hàm hoặc thao tác nhỏ:

- Parser.
- Mapping.
- Tính toán.
- Collection traversal.
- Serialization một object.

Microbenchmark hữu ích để so hai thuật toán trong điều kiện hẹp. Nhưng nó có thể bị ảnh hưởng bởi JIT, dead-code elimination, constant folding, allocation và harness.

Không kết luận endpoint nhanh hơn chỉ vì một helper microbenchmark nhanh hơn 20%.

### Benchmark cấp use case

Đo một luồng thực tế từ entry point đến kết quả:

- HTTP endpoint.
- Use case xác nhận ghi danh.
- Batch job.
- Message consumer.
- Query báo cáo.

Nó phản ánh phối hợp giữa code, database, cache, network và serialization. Đổi lại, khó cô lập nguyên nhân hơn; cần trace/profile để phân tích.

### Nên dùng cả hai khi nào?

Nếu nghi ngờ một hàm tính toán là hotspot:

1. Benchmark use case xác nhận tác động tới người dùng.
2. Profile xác định phần chi phí.
3. Microbenchmark so các cách triển khai nếu chi phí nằm trong helper.
4. Đo use case lại sau khi chọn phương án.

## 10. Dùng profiler để tìm nguyên nhân

Profiler thu thập bằng chứng về nơi CPU hoặc thời gian thực thi được tiêu tốn. Nó giúp trả lời “vì sao chậm?” sau khi benchmark đã chỉ ra khác biệt.

Các loại profiling thường gặp:

- **CPU sampling:** lấy mẫu stack để tìm function tiêu tốn CPU.
- **Instrumentation profiling:** đo thời gian từng function; có thể tạo overhead lớn hơn.
- **Allocation profiling:** tìm nơi tạo nhiều object.
- **Heap profiling:** xem object được giữ lại và đường tham chiếu.
- **I/O tracing:** theo dõi query, network và file operations.
- **Lock profiling:** xác định contention và thời gian chờ khóa.

Dùng sampling profiler trong workload gần thực tế khi cần giảm overhead. Instrumentation có thể hữu ích cho phạm vi nhỏ nhưng cần lưu ý bản thân phép đo làm thay đổi thời gian chạy.

### Đọc flame graph

Flame graph biểu diễn stack trace được lấy mẫu:

- Trục ngang thể hiện tỷ trọng mẫu, không nhất thiết là thời gian tuần tự theo timeline.
- Khối rộng cho thấy stack/function xuất hiện trong nhiều mẫu.
- Các khối xếp chồng biểu diễn call stack.
- Một function rộng có thể là nơi tiêu tốn CPU hoặc chỉ là frame cha chứa nhiều công việc con.

Đừng chọn function chỉ vì nó nằm trên cùng hoặc tên có vẻ đáng ngờ. Đọc call stack, loại mẫu và profile metadata.

~~~mermaid
flowchart TD
    A["Benchmark cho thấy p95 tăng"] --> B["Capture profile ở workload tương đương"]
    B --> C{"Chi phí chính nằm ở đâu?"}
    C --> D["CPU / algorithm"]
    C --> E["Allocation / GC"]
    C --> F["Database / network"]
    C --> G["Lock / contention"]
    D --> H["Kiểm tra thuật toán và call path"]
    E --> I["Kiểm tra object lifetime và allocation"]
    F --> J["Kiểm tra query count, index và round-trip"]
    G --> K["Kiểm tra shared state và critical section"]
~~~

## 11. Trace và phân rã thời gian theo dependency

Một request thường đi qua nhiều dependency. Distributed trace hoặc timing span có thể cho thấy:

- Thời gian trong application code.
- Database query duration.
- External API latency.
- Queue publish/consume.
- Serialization/deserialization.
- Cache lookup.
- Lock wait.

Ví dụ một request 800 ms:

| Span | Thời gian |
| --- | ---: |
| Controller/application | 45 ms |
| Enrollment repository | 60 ms |
| Eligibility policy | 8 ms |
| Payment gateway | 620 ms |
| Event publish | 25 ms |
| Other/overhead | 42 ms |

Nếu refactor chỉ tác động Eligibility Policy, tối ưu 8 ms không thể giải thích hoặc giải quyết phần lớn latency. Có thể vẫn đáng cải thiện CPU ở lưu lượng cao, nhưng không nên kỳ vọng giảm p95 request đáng kể.

### Không cộng span lồng nhau một cách máy móc

Span cha thường bao gồm thời gian của span con. Cộng tất cả duration có thể đếm trùng. Xem timeline và quan hệ parent-child để phân biệt self time với inclusive time.

### Correlation

Gắn trace/request ID để đối chiếu cùng một luồng giữa service. Không ghi dữ liệu nhạy cảm vào span attribute. Sampling rate và tracing overhead cũng cần được ghi khi so sánh.

## 12. Đo database và I/O

Refactor có thể thay đổi query pattern dù code trông đơn giản hơn.

Các dấu hiệu:

- N+1 query sau khi tách method.
- Một query lớn được thay bằng nhiều query nhỏ.
- Lazy loading xảy ra trong vòng lặp.
- Một repository được gọi lặp lại.
- Transaction mở lâu hơn.
- Index không còn được dùng do predicate thay đổi.
- Nhiều round-trip network hơn.
- Batch size giảm hoặc tăng không hợp lý.

Đo:

- Query count trên mỗi use case.
- Tổng thời gian query và p95 query duration.
- Rows read/returned.
- Query plan.
- Connection pool wait.
- Transaction duration.
- Network round-trip.
- Cache hit ratio.

Ví dụ, một danh sách 100 enrollment:

- Trước: 1 query lấy enrollment + 1 query lấy course.
- Sau khi tách mapper: 1 query enrollment + 100 query course do lazy loading.

Output giống nhau, nhưng số query tăng từ 2 lên 101. Đây là regression có thể phát hiện bằng integration test hoặc query-count assertion, sau đó xác minh bằng trace/database metrics.

## 13. Đo allocation, memory và GC

Tách class hoặc tạo pipeline có thể tạo object trung gian. Điều đó không luôn xấu: object nhỏ, lifetime ngắn có thể rẻ; nhưng ở đường chạy có hàng triệu lần lặp, allocation rate tăng có thể tạo GC pressure.

Quan sát:

- Bytes allocated per operation.
- Objects allocated per operation.
- Heap size và retained heap.
- GC frequency và pause time.
- Memory peak dưới concurrency.
- Object lifetime và reference retention.

Phân biệt:

- **Allocation:** object được tạo.
- **Retention:** object còn được giữ và không thể thu hồi.
- **Leak:** memory tăng không kiểm soát do object/reference không được giải phóng đúng.
- **Peak memory:** lượng memory cao nhất trong workload.

Nếu heap sau benchmark cao, chưa chắc có leak; runtime có thể giữ heap đã cấp phát để tái sử dụng. Cần profile heap và quan sát qua nhiều chu kỳ.

## 14. Đo concurrency, contention và throughput

Một refactor có thể làm code tuần tự hơn hoặc tăng chia sẻ state.

Ví dụ:

- Thêm một lock quanh service dùng chung.
- Chuyển computation vào singleton có mutable cache.
- Gộp nhiều request vào một critical section.
- Tăng số lần truy cập một connection pool.
- Thay async parallel calls bằng chuỗi await tuần tự.

Đo dưới nhiều mức concurrency:

| Concurrency | Throughput | p95 latency | Error rate |
| ---: | ---: | ---: | ---: |
| 1 | 40 req/s | 24 ms | 0.0% |
| 10 | 280 req/s | 48 ms | 0.1% |
| 40 | 620 req/s | 130 ms | 0.3% |
| 100 | 650 req/s | 480 ms | 1.8% |

Ví dụ này cho thấy throughput gần bão hòa ở mức tải cao trong khi p95 và error rate tăng. Cần tìm bottleneck như lock, pool saturation hoặc dependency limit.

Không chỉ đo một concurrency. Nếu production chạy nhiều request đồng thời, một benchmark tuần tự có thể bỏ qua contention.

## 15. Phân biệt chi phí cố định và chi phí tăng theo dữ liệu

Một refactor có thể thêm chi phí cố định nhỏ nhưng không đổi độ phức tạp; một thay đổi khác có thể làm thuật toán tăng nhanh theo kích thước input.

\[
T(n) \approx a + b n
\]

hoặc khi có thể:

\[
T(n) \approx a + b n \log n
\]

Các công thức là mô hình gần đúng để quan sát xu hướng, không phải bằng chứng chính xác về Big-O từ vài điểm đo.

Ví dụ:

| Số bản ghi | Trước | Sau |
| ---: | ---: | ---: |
| 100 | 4 ms | 5 ms |
| 1.000 | 18 ms | 29 ms |
| 10.000 | 150 ms | 410 ms |

Chênh lệch tăng nhanh khi dữ liệu lớn có thể chỉ ra nested loop, query lặp hoặc allocation tăng theo input. Profile và phân tích thuật toán để xác nhận.

## 16. Đánh giá abstraction và runtime cost

Abstraction có thể tăng maintainability nhưng thêm chi phí runtime. Hãy phân biệt:

- **Compile-time abstraction:** interface/type được xóa ở runtime trong một số ngôn ngữ/cấu hình.
- **Runtime dispatch:** virtual call, dynamic dispatch hoặc reflection.
- **Indirection:** thêm lớp wrapper, delegate hoặc lookup.
- **Allocation:** tạo object, closure, collection hoặc context.
- **I/O boundary:** chuyển lời gọi nội bộ thành network/message.
- **Synchronization:** lock, queue hoặc shared cache.

Đừng giả định interface luôn chậm hoặc function call luôn miễn phí. Runtime, compiler/JIT, inlining và workload ảnh hưởng kết quả.

### Chọn đúng nơi cần tối ưu

Nếu một abstraction làm rõ domain boundary và chỉ thêm chi phí rất nhỏ trong đường không nóng, có thể chấp nhận. Nếu abstraction nằm trong vòng lặp hàng triệu lần và profile cho thấy dispatch/allocation chiếm tỷ trọng đáng kể, cân nhắc:

- Đưa computation ra ngoài vòng lặp.
- Truyền dữ liệu đã chuẩn bị thay vì lookup lặp.
- Dùng batch thay cho từng item.
- Cache kết quả có lifecycle rõ.
- Giữ abstraction ở boundary nhưng dùng implementation hiệu quả bên trong hot path.
- Chọn cấu trúc dữ liệu phù hợp.

Không bỏ abstraction ở mọi nơi chỉ vì một microbenchmark cho thấy chênh lệch nhỏ.

## 17. Refactor Long Method mà không làm chậm đường chạy

Giả sử một method xử lý 10.000 dòng dữ liệu:

1. Validate từng record.
2. Tìm policy áp dụng.
3. Tính kết quả.
4. Tạo object output.
5. Ghi batch.

Tách thành nhiều method có thể cải thiện khả năng đọc. Nhưng nếu mỗi bước tạo collection mới, gọi repository riêng hoặc serialize trung gian, tổng chi phí có thể tăng.

Trước khi refactor:

- Benchmark toàn bộ batch.
- Ghi throughput, p95 per batch và peak memory.
- Profile số lần gọi repository.
- Ghi allocation per record.
- Có test cho thứ tự xử lý và lỗi từng record.

Sau khi tách:

- Đo lại cùng batch size.
- Kiểm tra query count và allocation.
- So sánh output, error handling và side effect.
- Nếu chậm hơn, profile để biết chi phí đến từ call, allocation, I/O hay thuật toán.

Có thể giữ các method riêng để rõ trách nhiệm, nhưng truyền một context đã chuẩn bị hoặc batch data để tránh lookup lặp. Thiết kế cuối cùng cần cân bằng khả năng hiểu và chi phí đã đo.

## 18. Refactor Large Class và nguy cơ tăng giao tiếp

Tách một Large Class thành nhiều class có thể giảm trách nhiệm, nhưng cũng có thể tạo quá nhiều lời gọi qua lại.

Ví dụ một EnrollmentManager được tách thành:

- EligibilityPolicy
- PaymentCoordinator
- CertificateService
- NotificationService
- EnrollmentRepository

Đây có thể là boundary hợp lý nếu mỗi thành phần sở hữu capability riêng. Nhưng nếu mỗi request phải gọi nhiều service chỉ để đọc vài field, hoặc các service gọi vòng qua nhau, latency và coupling có thể tăng.

Kiểm tra:

- Số collaborator trên hot path.
- Số lần gọi repository/API.
- Có network call mới không?
- Có tạo object/context mới trên mỗi bước không?
- Có call chain sâu hơn nhưng không tạo lợi ích?
- Có thể batch hoặc truyền value object nhỏ không?
- Tách class có giảm change coupling và tăng testability thật không?

Số class tăng không tự động làm hiệu năng giảm; số thao tác thực tế và vị trí chúng xảy ra mới quan trọng.

## 19. Refactor Duplicate Code: abstraction hay specialization?

Gộp code trùng có thể giảm bảo trì nhưng abstraction dùng chung có thể tạo chi phí dispatch hoặc cấu hình.

Ví dụ hai formatter giống nhau được gom vào một formatter generic với nhiều option. Nếu mỗi lần gọi phải tạo strategy, lookup config và chuyển đổi object, đường chạy có thể tốn thêm chi phí.

Trước khi gom:

- Xác nhận hai đoạn có cùng semantics.
- Đo cả hai đường chạy đại diện.
- Xem tần suất gọi và kích thước input.
- Kiểm tra code trùng có nằm trong hot path không.

Sau khi gom:

- Đo lại từng consumer.
- Kiểm tra branch/dispatch mới.
- Xem có cache config hoặc compile-time specialization phù hợp không.
- Đảm bảo không tạo abstraction chung quá rộng.

Một chút duplication có thể chấp nhận nếu hai đường chạy có yêu cầu hiệu năng và vòng đời khác nhau. Quyết định cần dựa trên chi phí thay đổi và chi phí runtime đã quan sát.

## 20. Refactor Feature Envy và chi phí truy cập dữ liệu

Move Method có thể đặt behavior gần dữ liệu mà nó sở hữu. Điều đó thường làm ownership rõ hơn, nhưng cần xem dữ liệu có còn ở cùng process hoặc cùng transaction không.

Nếu method chuyển từ application service sang domain object nhưng domain object phải gọi repository hoặc remote API, refactor có thể làm domain phụ thuộc hạ tầng và tăng I/O.

Trước khi di chuyển:

- Xác định method dùng field/method của object nào.
- Phân biệt computation thuần với truy cập dữ liệu.
- Xem data đã được load đầy đủ chưa.
- Đếm lazy load và query phát sinh.
- Kiểm tra aggregate boundary và transaction.
- Đo đường chạy trước/sau.

Có thể đưa policy thuần vào domain object, còn việc tải dữ liệu và điều phối nằm ở application service. Không chuyển toàn bộ workflow vào entity chỉ vì method đọc nhiều field của entity.

## 21. Refactor Shotgun Surgery và chi phí giao tiếp giữa module

Tách module có thể giảm change coupling nhưng nếu mỗi thay đổi phải gọi nhiều service hoặc đi qua nhiều network boundary, runtime cost có thể tăng.

Phân biệt:

- Tách package trong cùng process: có thể chỉ thay compile-time dependency.
- Tách module runtime nhưng cùng deployment: có thể thêm serialization hoặc dispatch.
- Tách thành service riêng: có network latency, retry, timeout và failure mode.
- Chuyển sang event: giảm đồng bộ nhưng tăng eventual consistency và queue lag.

Đo đúng boundary sau refactor:

- Request latency end-to-end.
- Số network round-trip.
- Payload size.
- Retry và timeout rate.
- Queue lag.
- Số lần serialize/deserialize.
- Throughput mỗi service.
- Chi phí vận hành và tài nguyên.

Không tách microservice chỉ để giải quyết một code smell nội bộ nếu lợi ích về ownership/deploy chưa bù được chi phí phân tán.

## 22. Phân tích kết quả và độ tin cậy

Một chênh lệch nhỏ có thể do noise. Cần lặp lại và báo độ biến động.

Ví dụ:

| Run | Trước p95 | Sau p95 |
| ---: | ---: | ---: |
| 1 | 108 ms | 112 ms |
| 2 | 115 ms | 111 ms |
| 3 | 109 ms | 114 ms |
| 4 | 112 ms | 110 ms |
| 5 | 111 ms | 113 ms |

Chênh lệch giữa hai nhóm nhỏ so với biến động từng run. Không nên kết luận refactor làm chậm 3–5 ms nếu phép đo chưa đủ độ chính xác.

Cần ghi:

- Số lần chạy.
- Số request/sample.
- Median của các run.
- Percentile theo request nếu có raw/histogram data.
- Range hoặc độ phân tán.
- Outlier và lý do loại bỏ nếu có.
- Mức tải và trạng thái môi trường.
- Phương pháp so sánh.

Nếu hệ thống có SLO, đánh giá theo ngưỡng và error budget liên quan. Không chỉ xem phần trăm thay đổi trung bình.

### Tính phần trăm thay đổi

Với metric mà giá trị thấp hơn là tốt hơn, như latency:

\[
Change\% = \frac{After - Before}{Before} \times 100
\]

Ví dụ từ 100 ms lên 110 ms:

\[
Change\% = \frac{110-100}{100}\times100 = 10\%
\]

Với throughput, giá trị cao hơn thường tốt hơn nên diễn giải dấu theo hướng ngược lại. Luôn ghi đơn vị và chiều tốt/xấu.

## 23. Đặt ngưỡng chấp nhận trước khi chạy

Nếu chỉ đặt ngưỡng sau khi nhìn thấy kết quả, nhóm dễ hợp thức hóa một regression.

Trước benchmark, ghi:

- Metric chính.
- Mức cải thiện mong đợi nếu có.
- Regression tối đa chấp nhận.
- Điều kiện p95/p99.
- Error rate không được vượt.
- Resource ceiling.
- Workload bắt buộc.
- Cách xử lý nếu kết quả nằm sát ngưỡng.

Ví dụ chính sách minh họa:

| Metric | Điều kiện chấp nhận |
| --- | --- |
| p95 latency | Không tăng quá 5% ở workload chính |
| p99 latency | Không vượt SLO đã công bố |
| Error rate | Không tăng có ý nghĩa |
| Throughput | Không giảm quá mức đã thống nhất |
| Memory peak | Không vượt giới hạn container |
| Query/request | Không tăng nếu không có lý do được chấp nhận |

Đây không phải ngưỡng mặc định cho mọi hệ thống. Owner sản phẩm/vận hành cần chọn ngưỡng theo SLO, chi phí và rủi ro thực tế.

## 24. Quyết định khi maintainability và performance đánh đổi

Có thể gặp các tình huống:

| Kết quả | Cách cân nhắc |
| --- | --- |
| Code rõ hơn, hiệu năng tương đương | Refactor có lợi nếu test và boundary tốt |
| Code rõ hơn, chậm nhẹ dưới ngưỡng | Có thể chấp nhận và ghi trade-off |
| Code rõ hơn, p99 vượt SLO | Cần tối ưu lại hot path hoặc đổi cách tổ chức |
| Nhanh hơn nhưng coupling tăng mạnh | Đánh giá chi phí bảo trì và rủi ro thay đổi |
| Microbenchmark tốt hơn, endpoint không đổi | Chưa chứng minh lợi ích người dùng |
| Throughput tăng, latency tail xấu | Kiểm tra contention, queue và saturation |
| Performance không đo được đáng tin | Thu hẹp kết luận hoặc cải thiện phương pháp đo |

Không phải lúc nào cũng phải hy sinh thiết kế để đạt vài phần trăm latency. Nhưng cũng không thể bỏ qua regression vượt SLO vì code trông sạch hơn.

### Tách hot path khỏi phần còn lại

Một chiến lược thường hữu ích:

- Giữ boundary/domain model rõ ràng.
- Tối ưu implementation bên trong hot path.
- Batch I/O hoặc precompute dữ liệu.
- Tránh allocation/lookup lặp nếu profile xác nhận.
- Không làm lộ implementation detail ra toàn hệ thống chỉ để tối ưu một đường chạy.
- Viết test/benchmark bảo vệ lý do tối ưu.

## 25. Sai lầm thường gặp khi đo hiệu năng

### 25.1. Đo một lần rồi kết luận

Một lần chạy chịu ảnh hưởng của OS scheduling, cache, network, JIT và load. Lặp lại và xem phân bố.

### 25.2. Chỉ đo trung bình

Average có thể che p95/p99. Chọn percentile phù hợp với trải nghiệm và SLO.

### 25.3. Dùng dữ liệu quá nhỏ

Dữ liệu nhỏ có thể che thuật toán tăng nhanh, query lặp và memory pressure. Dùng kích thước đại diện.

### 25.4. Chỉ microbenchmark

Một function nhanh hơn không đảm bảo endpoint nhanh hơn. Đo use case.

### 25.5. So môi trường khác nhau

Khác CPU, container limit, runtime hoặc database state làm kết quả khó quy nguyên nhân. Chuẩn hóa điều kiện.

### 25.6. Bỏ qua warm-up và cache

Bản A warm, bản B cold tạo so sánh sai. Đo riêng cold và steady-state nếu cả hai quan trọng.

### 25.7. Profile khi chưa có baseline

Profiler giúp tìm nguyên nhân nhưng có overhead. Trước tiên xác nhận có vấn đề và phạm vi của nó.

### 25.8. Tối ưu metric không liên quan

Giảm CPU một helper không cải thiện request nếu thời gian chủ yếu nằm ở external API. Dùng trace để ưu tiên.

### 25.9. Tối ưu trước khi hiểu contract

Thay đổi batching, caching hoặc concurrency có thể làm đổi consistency, ordering hoặc side effect. Bảo vệ hành vi trước.

### 25.10. Bỏ qua chi phí vận hành

Một thiết kế nhanh hơn nhưng cần thêm cache phân tán, worker và cơ chế invalidation có thể tăng độ phức tạp vận hành. Đánh giá toàn bộ trade-off.

## 26. Quy trình đo hiệu năng cho một lần refactor

~~~mermaid
flowchart TD
    A["Xác định mục tiêu refactor"] --> B["Chọn critical path và workload"]
    B --> C["Chọn metric và ngưỡng"]
    C --> D["Ghi baseline trên commit hiện tại"]
    D --> E["Chạy test bảo toàn hành vi"]
    E --> F["Refactor theo bước nhỏ"]
    F --> G["Chạy lại test và benchmark"]
    G --> H{"Có regression hoặc vượt ngưỡng?"}
    H -- "Không" --> I["Profile/ghi kết quả và review trade-off"]
    H -- "Có" --> J["Profile tìm nguyên nhân"]
    J --> K["Tối ưu, thu hẹp hoặc rollback"]
    K --> G
~~~

### Các bước chi tiết

1. **Nêu mục tiêu:** smell nào đang được xử lý và cấu trúc nào cần cải thiện?
2. **Chọn đường chạy:** endpoint, job, consumer hoặc method thực sự chịu tác động.
3. **Chọn workload:** dữ liệu, mix, concurrency và trạng thái cache.
4. **Chọn metric:** latency/throughput/resource/query phù hợp.
5. **Đặt ngưỡng:** xác định trước điều kiện chấp nhận.
6. **Ghi baseline:** commit, môi trường, lệnh, run count và kết quả.
7. **Bảo vệ hành vi:** unit/integration/contract test cho output và side effect.
8. **Thay đổi từng bước:** dễ quy nguyên nhân khi có khác biệt.
9. **Chạy lại:** cùng workload và phương pháp.
10. **Profile nếu cần:** xác định CPU, I/O, allocation, GC hoặc contention.
11. **Đánh giá:** so với ngưỡng và lợi ích maintainability.
12. **Quyết định:** tiếp tục, tối ưu, thu hẹp, chấp nhận trade-off hoặc rollback.
13. **Ghi báo cáo:** kết quả, giới hạn và cách tái lập.

## 27. Mẫu báo cáo hiệu năng trong pull request

~~~text
Mục tiêu refactor:
  [...]

Code smell / cấu trúc:
  [...]

Critical path:
  [endpoint, use case, job, method]

Workload:
  Dataset:
  Request mix:
  Concurrency:
  Cache state:
  Duration:

Môi trường:
  Commit:
  Runtime:
  Hardware/container:
  Database/cache:
  Config:

Metric và ngưỡng:
  Primary:
  Secondary:
  Acceptance threshold:

Phương pháp:
  Warm-up:
  Number of runs:
  Measurement window:
  Tool/command:

Baseline:
  p50:
  p95:
  p99:
  throughput:
  error rate:
  CPU/memory:
  query/request:

Candidate:
  p50:
  p95:
  p99:
  throughput:
  error rate:
  CPU/memory:
  query/request:

Profile findings:
  [...]

Behavior tests:
  [...]

Trade-offs:
  [...]

Limitations:
  [...]

Decision:
  [accept / optimize / narrow / rollback]
~~~

Báo cáo cần đủ để reviewer tái lập hoặc hiểu vì sao không thể tái lập. Không đưa dữ liệu nhạy cảm, secret hoặc trace chứa payload cá nhân vào artifact.

## 28. Bài tập thực hành: tách Eligibility Policy khỏi EnrollmentManager

Một hệ thống ghi danh có endpoint xác nhận enrollment. Nhóm muốn tách logic eligibility khỏi EnrollmentManager vì class đang lớn và nhiều tính năng cùng sửa.

Baseline giả định trong môi trường benchmark:

| Metric | Trước refactor |
| --- | ---: |
| p50 latency | 38 ms |
| p95 latency | 105 ms |
| p99 latency | 230 ms |
| Throughput | 520 req/s |
| Error rate | 0.2% |
| Query/request | 3 |
| Allocation/request | 42 KB |

Sau refactor, cùng workload và môi trường:

| Metric | Sau refactor |
| --- | ---: |
| p50 latency | 39 ms |
| p95 latency | 109 ms |
| p99 latency | 245 ms |
| Throughput | 515 req/s |
| Error rate | 0.2% |
| Query/request | 5 |
| Allocation/request | 58 KB |

Đây là số liệu giả định để luyện phân tích, không phải benchmark của repository thật.

### Câu hỏi

1. Tính phần trăm thay đổi p95 và throughput.
2. Query/request tăng từ 3 lên 5 gợi ý điều gì cần kiểm tra?
3. Allocation/request tăng 16 KB có thể tác động gì dưới concurrency cao?
4. p50 chỉ tăng 1 ms nhưng p99 tăng 15 ms: vì sao cần xem tail latency?
5. Những nguyên nhân nào có thể khiến số query tăng sau khi tách policy?
6. Dùng trace và profiler để xác định phần chi phí tăng nằm ở application, database hay allocation như thế nào?
7. Nếu endpoint có SLO p95 120 ms, kết quả sau refactor có vượt ngưỡng không? Có thể chấp nhận không nếu p99 xấu hơn?
8. Nếu abstraction mới giúp giảm coupling và số file phải sửa, cần bằng chứng nào để cân nhắc trade-off?
9. Đề xuất một thay đổi tối ưu nhỏ, chẳng hạn batch/load dữ liệu trước, nhưng vẫn giữ boundary của policy.
10. Sau tối ưu, cần chạy lại workload và test nào?
11. Nếu benchmark chỉ có 100 request mỗi run, kết luận về p99 có đáng tin không?
12. Viết quyết định review: accept, optimize, narrow hoặc rollback; nêu bằng chứng và điều còn chưa biết.

### Gợi ý đối chiếu

- p95 tăng khoảng \((109-105)/105 \times 100 \approx 3.81\%\).
- Throughput giảm khoảng \((515-520)/520 \times 100 \approx -0.96\%\).
- Query count tăng có thể do policy gọi repository riêng, lazy loading hoặc lookup lặp; cần query trace để xác nhận.
- Allocation tăng có thể tạo GC pressure khi concurrency cao, nhưng cần allocation/GC profile thay vì suy đoán.
- p99 phản ánh nhóm request chậm nhất; sample nhỏ làm percentile này thiếu ổn định.
- Nếu SLO p95 là 120 ms, p95 hiện tại 109 ms vẫn dưới ngưỡng giả định; nhưng phải xem p99, error rate và headroom.
- Có thể load dữ liệu cần thiết một lần ở application boundary và truyền snapshot/value object cho policy, nếu semantics và consistency cho phép.
- Chạy lại unit/contract test của policy, integration test query behavior và benchmark endpoint cùng workload.
- Quyết định phải ghi độ tin cậy, số sample, biến động và lợi ích maintainability đã đo.

## 29. Ghi nhớ

Đo hiệu năng khi refactor không phải cuộc thi tìm implementation có con số nhỏ nhất. Đó là cách xác minh thay đổi cấu trúc có làm tổn hại đường chạy quan trọng hay không và liệu lợi ích về maintainability có xứng đáng với chi phí runtime.

Trước khi kết luận, hãy hỏi:

1. **Đường chạy nào thật sự quan trọng và workload có đại diện không?**
2. **Metric nào phản ánh mục tiêu: latency, tail latency, throughput, error rate hay resource?**
3. **Baseline và candidate có được đo trong điều kiện tương đương không?**
4. **Kết quả có lặp lại và đủ mẫu để tin cậy không?**
5. **Profiler/trace xác nhận nguyên nhân nào thay vì chỉ cho thấy tương quan?**
6. **Regression có vượt ngưỡng hoặc SLO đã thống nhất không?**
7. **Có cách giảm runtime cost mà vẫn giữ boundary và trách nhiệm mới không?**
8. **Lợi ích maintainability, độ tin cậy và chi phí vận hành đã được cân nhắc cùng nhau chưa?**

Hãy xác định critical path, đo bằng workload thực tế, bảo vệ hành vi bằng test, rồi so sánh trước/sau với cùng phương pháp. **Một quyết định refactoring tốt giải thích được cả cấu trúc đã cải thiện, hiệu năng đã thay đổi ra sao và vì sao trade-off đó chấp nhận được.**
