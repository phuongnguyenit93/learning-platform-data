# Đo phụ thuộc bắc cầu và khả năng lan truyền thay đổi

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Đo lường liên kết**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào cách đọc đồ thị phụ thuộc, đo các phụ thuộc trực tiếp và bắc cầu, xác định phạm vi thành phần có thể bị ảnh hưởng khi một module thay đổi, và kết hợp số liệu mã nguồn với lịch sử thay đổi để đánh giá khả năng lan truyền thay đổi.

## 1. Vì sao cần đo phụ thuộc bắc cầu?

Một module thường phụ thuộc trực tiếp vào một số module khác. Nhưng các module đó lại có thể phụ thuộc tiếp vào những thành phần khác. Vì vậy, thay đổi ở một thành phần sâu trong đồ thị có thể ảnh hưởng đến nhiều module mà thành phần đầu tiên không gọi hoặc import trực tiếp.

Ví dụ, `Checkout` phụ thuộc `Pricing` và `Inventory`; `Pricing` phụ thuộc `Catalog` và `Tax`; cả `Catalog` và `Tax` đều dùng `Currency`:

```mermaid
flowchart TD
    Checkout --> Pricing
    Checkout --> Inventory
    Pricing --> Catalog
    Pricing --> Tax
    Inventory --> Catalog
    Catalog --> Currency
    Tax --> Currency
```

`Checkout` chỉ có hai phụ thuộc trực tiếp, nhưng có năm phụ thuộc bắc cầu duy nhất: `Pricing`, `Inventory`, `Catalog`, `Tax` và `Currency`. Nếu `Currency` thay đổi hợp đồng hoặc semantics, tác động có thể đi ngược đồ thị qua `Catalog`, `Tax`, `Pricing`, `Inventory` đến `Checkout`.

Đếm dependency trực tiếp giúp hiểu một module cần cộng tác với bao nhiêu thành phần. Đếm dependency bắc cầu giúp nhìn thấy độ rộng và độ sâu của mạng lưới mà module phụ thuộc. Phân tích theo chiều ngược giúp xác định những thành phần có thể bị ảnh hưởng khi một module thay đổi.

## 2. Định nghĩa hướng cạnh trong đồ thị phụ thuộc

Trước khi đo, cần thống nhất cách biểu diễn đồ thị. Trong bài này, cạnh `A → B` có nghĩa **A phụ thuộc vào B**. Mũi tên đi từ bên sử dụng đến bên được sử dụng.

Với đồ thị \(G = (V, E)\):

- \(V\) là tập module, package, service hoặc component được phân tích.
- \(E\) là tập cạnh phụ thuộc có hướng.
- Cạnh \((A, B)\) biểu thị A cần B để biên dịch, chạy, đọc dữ liệu hoặc hoàn thành một hợp đồng.

Hướng cạnh này giúp phân biệt hai câu hỏi:

- **A phụ thuộc vào những ai?** Đi theo cạnh từ A, tìm các node có thể đến được.
- **Ai có thể bị ảnh hưởng nếu B thay đổi?** Đi ngược cạnh từ B, tìm các node phụ thuộc trực tiếp hoặc bắc cầu vào B.

Không nên trộn hai chiều này khi báo cáo metric. Một module có nhiều dependency chưa chắc có nhiều consumer; một module có ít dependency vẫn có thể là nền tảng được nhiều module khác sử dụng.

## 3. Phân biệt dependency trực tiếp và bắc cầu

**Dependency trực tiếp (direct dependency)** xuất hiện khi module A khai báo hoặc sử dụng trực tiếp module B. Ví dụ A import package của B, gọi API của B, khai báo B trong build file hoặc gửi request đến service B.

**Dependency bắc cầu (transitive dependency)** là dependency có thể đi đến qua một hoặc nhiều module trung gian. Nếu A phụ thuộc B và B phụ thuộc C, A có đường phụ thuộc bắc cầu đến C, dù A không trực tiếp import hoặc gọi C.

| Khái niệm | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| Direct dependency | `Checkout → Pricing` | Checkout cần trực tiếp thành phần nào? |
| Transitive dependency | `Checkout → Pricing → Tax` | Checkout nằm trong mạng lưới phụ thuộc nào? |
| Direct dependent | `Pricing → Checkout` theo chiều phụ thuộc ngược | Module nào đang dùng Pricing trực tiếp? |
| Transitive dependent | `Currency → Catalog → Pricing → Checkout` | Nếu Currency thay đổi, ai có thể bị ảnh hưởng? |

Một dependency bắc cầu không tự động có nghĩa A phụ thuộc vào toàn bộ implementation của C. Mức độ coupling còn phụ thuộc việc B có che giấu C hay để lộ kiểu dữ liệu, semantics hoặc giao thức của C qua hợp đồng công khai.

## 4. Các metric cơ bản của đồ thị phụ thuộc

Một số chỉ số hữu ích:

| Metric | Cách hiểu | Điều cần quan sát |
| --- | --- | --- |
| Direct fan-out | Số dependency trực tiếp mà một module sử dụng | Module phải phối hợp với bao nhiêu thành phần |
| Direct fan-in | Số module phụ thuộc trực tiếp vào module đó | Có bao nhiêu consumer trực tiếp |
| Transitive dependency count | Số node duy nhất có thể đi đến từ module | Độ rộng mạng lưới dependency của module |
| Transitive dependent count | Số node duy nhất có thể đi đến module theo chiều ngược | Phạm vi consumer tiềm năng khi module thay đổi |
| Dependency depth | Số cạnh lớn nhất trên đường đi từ module đến dependency | Độ sâu của chuỗi phụ thuộc |
| Path count | Số đường đi giữa hai node | Có bao nhiêu tuyến phụ thuộc nối hai thành phần |
| Cycle count / cycle membership | Thành phần tham gia chu trình phụ thuộc | Ranh giới module có bị tạo vòng hay không |

Các metric đếm node duy nhất và metric đếm đường đi đo hai điều khác nhau. Nếu `Checkout` đến `Catalog` qua cả `Pricing` và `Inventory`, `Catalog` chỉ được tính một lần trong transitive dependency count, nhưng có hai đường phụ thuộc. Đếm đường đi hữu ích để hiểu số tuyến kết nối; nó không nên bị nhầm thành số module bị ảnh hưởng.

## 5. Fan-in, fan-out và độ ổn định tương đối

Trong phân tích kiến trúc module, hai chỉ số thường dùng là:

- \(C_a\) (afferent coupling): số module bên ngoài phụ thuộc vào module đang xét.
- \(C_e\) (efferent coupling): số module bên ngoài mà module đang xét phụ thuộc vào.

Một chỉ số instability phổ biến được tính như sau:

\[
I = \frac{C_e}{C_a + C_e}
\]

Giá trị I nằm trong khoảng 0 đến 1 khi mẫu số khác 0:

- I gần 0: module có nhiều consumer hơn dependency; thay đổi ở module có thể tác động đến nhiều nơi, nên hợp đồng cần ổn định.
- I gần 1: module phụ thuộc nhiều thành phần khác và có ít consumer; nó tương đối dễ bị ảnh hưởng bởi thay đổi bên ngoài.
- I ở giữa: mức phụ thuộc vào và phụ thuộc ra cân bằng hơn.

Nếu \(C_a + C_e = 0\), chỉ số không xác định; có thể báo `N/A` thay vì gán một giá trị tùy tiện.

Instability không phải xác suất lỗi, điểm chất lượng hay kết luận rằng module có thiết kế tốt/xấu. Một module lõi có I thấp có thể cần hợp đồng rất ổn định vì nhiều consumer. Một module adapter ở rìa có I cao có thể chấp nhận thay đổi thường xuyên nếu nó cô lập tốt công nghệ bên ngoài.

## 6. Đo khả năng lan truyền thay đổi theo chiều ngược

Khi module B thay đổi, các module có đường phụ thuộc đến B là **potential impact set** — tập thành phần có khả năng cần xem xét. Với quy ước cạnh `A → B` nghĩa là A phụ thuộc B, tập này được tìm bằng cách đi ngược các cạnh bắt đầu từ B.

```mermaid
flowchart BT
    Currency --> Catalog
    Currency --> Tax
    Catalog --> Pricing
    Tax --> Pricing
    Catalog --> Inventory
    Pricing --> Checkout
    Inventory --> Checkout
```

Nếu `Currency` đổi kiểu biểu diễn hoặc semantics, tập có thể cần xem xét gồm `Catalog`, `Tax`, `Pricing`, `Inventory` và `Checkout`. Đây là phạm vi điều tra ban đầu, không phải khẳng định mọi module đều phải sửa. Nếu `Catalog` che giấu hoàn toàn `Currency` và giữ contract không đổi, tác động có thể dừng ở `Catalog`.

Vì vậy, nên báo cáo cả:

1. **Potential blast radius:** tất cả module có thể bị ảnh hưởng theo đồ thị phụ thuộc.
2. **Observed change propagation:** những module thực sự phải thay đổi trong các lần thay đổi trước.
3. **Contract exposure:** những module nhìn thấy kiểu dữ liệu hoặc semantics đang thay đổi.

Ba thông tin này giúp tránh coi một đồ thị tĩnh là dự đoán chắc chắn cho mọi thay đổi.

## 7. Đếm node bắc cầu mà không đếm trùng

Với một module nguồn, có thể dùng graph traversal như BFS hoặc DFS và tập `visited` để đếm mỗi dependency duy nhất một lần. Cần dùng tập đã thăm vì một node có thể được tiếp cận qua nhiều đường hoặc đồ thị có chu trình.

Ví dụ TypeScript:

```ts
type DependencyGraph = Map<string, string[]>;

function reachableDependencies(
  graph: DependencyGraph,
  source: string,
): Set<string> {
  const visited = new Set<string>();
  const pending = [...(graph.get(source) ?? [])];

  while (pending.length > 0) {
    const current = pending.pop()!;
    if (current === source || visited.has(current)) {
      continue;
    }

    visited.add(current);
    pending.push(...(graph.get(current) ?? []));
  }

  return visited;
}

const dependencies: DependencyGraph = new Map([
  ["Checkout", ["Pricing", "Inventory"]],
  ["Pricing", ["Catalog", "Tax"]],
  ["Inventory", ["Catalog"]],
  ["Catalog", ["Currency"]],
  ["Tax", ["Currency"]],
  ["Currency", []],
]);

const transitive = reachableDependencies(dependencies, "Checkout");
console.log(transitive.size); // 5
console.log([...transitive].sort());
```

Thuật toán có độ phức tạp \(O(V + E)\) trong phần đồ thị có thể đi đến từ source, nếu mỗi node và cạnh được duyệt tối đa số lần hằng định. Nó xử lý được node trùng đường và chu trình nhờ `visited`.

Để tìm module có thể bị ảnh hưởng khi một dependency thay đổi, hãy tạo đồ thị đảo cạnh rồi chạy cùng thuật toán từ node thay đổi.

## 8. Tìm tập module bị ảnh hưởng khi một node thay đổi

Đồ thị đảo đổi mỗi cạnh `A → B` thành `B → A`. Với đồ thị phụ thuộc ban đầu, adjacency của B trong đồ thị đảo chính là danh sách module phụ thuộc trực tiếp vào B.

```ts
function reverseGraph(graph: DependencyGraph): DependencyGraph {
  const reversed: DependencyGraph = new Map();

  for (const node of graph.keys()) {
    reversed.set(node, []);
  }

  for (const [consumer, dependencies] of graph) {
    for (const dependency of dependencies) {
      if (!reversed.has(dependency)) {
        reversed.set(dependency, []);
      }
      const consumers = reversed.get(dependency)!;
      consumers.push(consumer);
      reversed.set(dependency, consumers);
    }
  }

  return reversed;
}

const dependents = reverseGraph(dependencies);
const potentiallyAffected = reachableDependencies(dependents, "Currency");
console.log([...potentiallyAffected].sort());
// Catalog, Checkout, Inventory, Pricing, Tax
```

Kết quả là tập consumer bắc cầu duy nhất. Trong báo cáo thực tế, nên giữ thêm đường dẫn ngắn nhất hoặc đường dẫn đại diện để người review biết vì sao module được đưa vào danh sách. Nếu có nhiều đường đi, ghi nhận nhiều tuyến khi chúng có ý nghĩa cho việc phân tích contract.

## 9. Độ sâu và số đường đi

Transitive dependency count không cho biết chuỗi phụ thuộc dài bao nhiêu. Dependency depth đo số cạnh trên đường đi dài nhất từ module nguồn đến một dependency có thể đạt tới. Chuỗi càng sâu thường làm việc truy vết nguyên nhân và hiểu tác động trở nên khó hơn, nhưng độ sâu lớn không luôn đồng nghĩa coupling mạnh.

Path count đo số đường đi giữa hai node. Trong ví dụ, `Checkout` có hai đường đến `Catalog`:

- `Checkout → Pricing → Catalog`
- `Checkout → Inventory → Catalog`

Nếu `Catalog` đổi contract, cả hai tuyến đều có thể cần xem xét. Nhưng blast radius theo số module vẫn chỉ tính `Catalog` một lần. Số đường đi có thể tăng rất nhanh trong đồ thị dày và có thể không hữu hạn nếu đếm walk có chu trình; khi cần, hãy đếm simple paths trên đồ thị đã giới hạn hoặc dùng metric gần đúng.

Với đồ thị không chu trình (DAG), có thể tính depth bằng topological order. Nếu có chu trình, hãy phân tích strongly connected components (SCC) trước; các node trong cùng SCC tạo thành một nhóm phụ thuộc vòng cần xử lý như một cụm.

## 10. Chu trình làm sai lệch ranh giới như thế nào?

Nếu A phụ thuộc B và B phụ thuộc A, hai module không thể thay đổi độc lập hoàn toàn. Một thay đổi contract ở A có thể buộc sửa B, rồi thay đổi B lại ảnh hưởng A.

Chu trình lớn hơn có thể khiến:

- Không xác định được module nào sở hữu một quy tắc.
- Test cần khởi tạo nhiều module cùng lúc.
- Build hoặc deploy phải theo một nhóm thay vì từng module.
- Thay đổi nhỏ ở một package kích hoạt một đợt thay đổi rộng.
- Việc tách module mới trở nên khó vì phụ thuộc ngược.

Có thể dùng SCC để gom các node nằm trong chu trình thành component lớn hơn của đồ thị rút gọn. Nếu SCC có nhiều module, cần xác định liệu chúng thực sự là một đơn vị triển khai hay có phụ thuộc ngược ngoài ý muốn.

Không nên chỉ đếm số cycle đơn giản vì số chu trình có thể bùng nổ theo cấu trúc đồ thị. Các chỉ số dễ hành động hơn gồm số SCC có nhiều node, kích thước SCC lớn nhất và số module tham gia chu trình.

## 11. Không phải mọi cạnh phụ thuộc có cùng ý nghĩa

Một đồ thị chỉ có một loại cạnh thường không đủ để đánh giá khả năng lan truyền thay đổi. Cần phân biệt loại quan hệ:

| Loại cạnh | Ví dụ | Rủi ro khi thay đổi |
| --- | --- | --- |
| Compile-time | Import type, link library, build dependency | Có thể gây compile break hoặc buộc nâng version |
| Runtime call | Gọi REST/gRPC, gọi method qua interface | Thay đổi protocol, timeout hoặc behavior ảnh hưởng consumer |
| Data/schema | Cùng đọc/ghi bảng, event schema hoặc file format | Thay đổi field/meaning ảnh hưởng producer và consumer |
| Configuration | Dùng chung key, environment variable hoặc feature flag | Đổi tên/giá trị làm cấu hình consumer sai |
| Deployment/operational | Cùng database, queue, cluster hoặc quota | Sự cố và thay đổi capacity lan qua tài nguyên chung |

Nên gắn loại cạnh và mức độ contract exposure vào dependency inventory. Ví dụ hai service không gọi trực tiếp nhau nhưng cùng đọc một bảng database; đồ thị call graph không phát hiện được coupling qua schema.

## 12. Đo contract exposure thay vì chỉ đếm dependency

Hai module có cùng transitive dependency count vẫn có thể có mức độ coupling khác nhau. Module A có thể chỉ nhận một DTO ổn định từ B; module C có thể dùng trực tiếp nhiều class nội bộ của B, dựa vào schema chưa công bố hoặc phụ thuộc semantics không được đảm bảo.

Khi review một cạnh, hãy hỏi:

- Consumer dùng public API hay chi tiết nội bộ?
- Kiểu dữ liệu được trao đổi có thuộc contract công khai không?
- Có dùng chung entity/ORM model hoặc database schema không?
- Consumer có phụ thuộc vào thứ tự gọi, timing, retry hoặc side effect không?
- Có thể thay provider bằng fake hoặc implementation khác trong test không?
- Provider có cam kết tương thích ngược và chính sách versioning không?

Có thể phân loại cạnh theo mức exposure như `public-contract`, `shared-schema`, `internal-leak` hoặc `operational-shared-resource`. Phân loại này thường giúp ưu tiên refactor tốt hơn một con số tổng đơn lẻ.

## 13. Đo change propagation từ lịch sử phiên bản

Đồ thị phụ thuộc tĩnh cho biết khả năng bị ảnh hưởng theo quan hệ đã khai báo. Lịch sử thay đổi cho biết những module nào thường thực sự thay đổi cùng nhau.

Một số metric dựa trên lịch sử Git hoặc hệ thống quản lý thay đổi:

- **Co-change count:** số lần hai module cùng xuất hiện trong một change set.
- **Propagation ratio:** tỷ lệ thay đổi ở module nguồn kéo theo thay đổi ở ít nhất một consumer.
- **Average change set radius:** số module downstream trung bình được sửa cùng một thay đổi nguồn.
- **Downstream breakage rate:** tỷ lệ thay đổi provider làm test/build consumer thất bại.
- **Repair effort:** thời gian hoặc số commit cần để hoàn tất việc sửa các consumer bị ảnh hưởng.

Ví dụ, trong 20 lần thay đổi public contract của `Catalog`, có 12 lần cần sửa ít nhất một consumer. Propagation ratio quan sát được là 60% trong tập thay đổi đã phân loại. Con số này không chứng minh mọi thay đổi tương lai sẽ có cùng xác suất; nó giúp đặt câu hỏi liệu contract đang để lộ quá nhiều chi tiết hay không.

Để metric có ý nghĩa, cần phân biệt thay đổi provider với thay đổi độc lập cùng xuất hiện trong một pull request lớn. Co-change là tương quan, không tự chứng minh quan hệ nhân quả.

## 14. Phân biệt thay đổi nội bộ và thay đổi contract

Không phải mọi commit ở provider đều có khả năng lan truyền. Thay đổi private method, thuật toán nội bộ hoặc cache implementation có thể không ảnh hưởng consumer nếu public contract giữ nguyên.

Khi phân tích lịch sử, hãy phân loại change:

1. **Internal-only change:** không đổi API, schema hoặc observable behavior.
2. **Compatible contract change:** thêm trường tùy chọn, thêm endpoint hoặc capability mà consumer cũ có thể bỏ qua.
3. **Breaking contract change:** xóa/đổi field, đổi kiểu, thay semantics hoặc loại bỏ operation đang được dùng.
4. **Operational change:** đổi timeout, quota, deployment topology, credential hoặc dependency availability.

So sánh propagation ratio giữa các nhóm giúp nhận ra thay đổi nào thực sự tạo công việc cho consumer. Nếu gộp mọi commit vào một metric, kết quả có thể bị nhiễu bởi refactor nội bộ và thay đổi tài liệu.

## 15. Xây dựng chỉ số blast radius có trọng số

Đếm mọi module bị ảnh hưởng như nhau có thể gây hiểu nhầm. Một module nội bộ ít quan trọng và một service xử lý giao dịch trọng yếu không có cùng tác động.

Có thể xây dựng điểm ưu tiên định tính hoặc bán định lượng:

\[
R(c) = \sum_{m \in A(c)} w_m \times e_{m,c} \times q_{m,c}
\]

Trong đó:

- \(A(c)\) là tập module có thể bị ảnh hưởng bởi thay đổi ở component \(c\).
- \(w_m\) là trọng số mức độ quan trọng của module m, theo criticality hoặc business impact.
- \(e_{m,c}\) biểu thị mức contract exposure giữa m và c.
- \(q_{m,c}\) biểu thị mức độ consumer thực sự dùng phần contract bị thay đổi.

Các trọng số cần được định nghĩa nhất quán trong tổ chức và được xem là heuristic hỗ trợ review, không phải xác suất toán học chính xác. Nếu không có dữ liệu đủ tốt, hãy dùng nhóm `low/medium/high` thay vì tạo điểm số với nhiều chữ số thập phân.

Một cách đơn giản hơn là phân nhóm blast radius:

- **Local:** chỉ module sở hữu thay đổi và test nội bộ.
- **Bounded:** một vài consumer trực tiếp với contract rõ.
- **Broad:** nhiều consumer bắc cầu hoặc nhiều loại contract cùng bị ảnh hưởng.
- **Systemic:** thay đổi chạm vào schema, protocol hoặc thành phần nền tảng được nhiều luồng quan trọng dùng chung.

## 16. Ví dụ phân tích thay đổi ở module Currency

Giả sử `Currency` thay đổi từ mã tiền tệ dạng chuỗi sang value object có quy tắc chuẩn hóa. Đồ thị cho thấy các consumer bắc cầu gồm `Catalog`, `Tax`, `Pricing`, `Inventory` và `Checkout`.

Không nên lập tức sửa cả năm module. Hãy kiểm tra từng ranh giới:

| Consumer | Dùng phần nào của Currency? | Có cần đổi? | Lý do |
| --- | --- | --- | --- |
| Catalog | Chỉ dùng ISO code qua DTO ổn định | Có thể không | Adapter có thể chuyển đổi nội bộ |
| Tax | Dùng code và quy tắc làm tròn | Có | Semantics tính thuế bị thay đổi |
| Pricing | Nhận `Money` từ Tax và Catalog | Có thể có | Phụ thuộc kiểu/semantics ở hai port |
| Inventory | Không dùng currency, chỉ phụ thuộc Catalog | Không nhất thiết | Đường phụ thuộc bắc cầu không lộ contract Currency |
| Checkout | Nhận tổng tiền từ Pricing | Có thể không | Nếu Pricing giữ output contract cũ |

Đồ thị cho biết phạm vi cần kiểm tra. Contract exposure và usage thực tế cho biết module nào cần sửa. Nếu `Catalog` hấp thụ thay đổi kiểu dữ liệu và giữ output contract, propagation có thể dừng tại đó.

## 17. Tự động hóa thu thập dependency graph

Nguồn dữ liệu phụ thuộc vào loại kiến trúc:

- Build graph: Maven/Gradle module dependencies, package references, dependency manifests.
- Static code graph: import, symbol reference, call graph, type usage.
- Runtime graph: distributed tracing, service mesh telemetry, API gateway logs.
- Data graph: schema registry, database access inventory, event producer/consumer registry.
- Operational graph: deployment manifests, secret/config references, shared resource inventory.
- Change graph: Git history, pull request metadata, test failure và incident records.

Không có một công cụ duy nhất thấy mọi quan hệ. Static analysis có thể phát hiện import nhưng bỏ lỡ service name được cấu hình động. Distributed tracing thấy runtime call nhưng không thấy consumer chưa được chạy trong cửa sổ đo. Git co-change cho biết thay đổi cùng nhau nhưng không chắc đó là dependency.

Hãy công bố nguồn dữ liệu, thời điểm snapshot, phạm vi repository/service và giới hạn thu thập khi xuất báo cáo. Một đồ thị thiếu node hoặc cạnh có thể làm blast radius trông nhỏ hơn thực tế.

## 18. Quy trình tính toán và đọc metric

Một quy trình thực tế có thể gồm:

1. **Chọn đơn vị phân tích:** package, module, service, bounded context hoặc deployable unit.
2. **Thu thập cạnh:** build/import, runtime, schema, event, configuration và operational dependency.
3. **Chuẩn hóa node:** tránh đếm cùng một service nhiều lần do alias, package hoặc repository khác tên.
4. **Xác định hướng cạnh:** ghi rõ `consumer → dependency` và giữ quy ước trong mọi báo cáo.
5. **Tính metric trực tiếp:** fan-in, fan-out, dependency count và dependent count.
6. **Tính reachability:** BFS/DFS để đếm transitive dependencies và transitive dependents duy nhất.
7. **Phân tích cấu trúc:** depth, SCC/cycle và đường đi đại diện.
8. **Gắn contract exposure:** phân biệt public API, shared schema, internal leak và shared resource.
9. **Đối chiếu lịch sử:** co-change, propagation ratio, downstream breakage và repair effort.
10. **Xác minh thủ công:** review một số thay đổi gần đây để kiểm tra metric có phản ánh nguyên nhân thực tế.
11. **Ưu tiên hành động:** tập trung vào dependency quan trọng, contract dễ vỡ và consumer có criticality cao.

Nên lưu snapshot theo thời gian để quan sát xu hướng. Một con số tại một thời điểm không cho biết coupling đang tăng hay giảm.

## 19. Chuyển metric thành quyết định thiết kế

Metric chỉ hữu ích khi dẫn đến hành động cụ thể. Một số cách diễn giải:

| Dấu hiệu | Câu hỏi cần điều tra | Hành động có thể cân nhắc |
| --- | --- | --- |
| Fan-out trực tiếp cao | Module có đang điều phối quá nhiều trách nhiệm? | Tách use case, facade hoặc module theo ownership |
| Transitive dependencies tăng | Module có đang để lộ implementation qua nhiều tầng? | Encapsulation, port hoặc adapter |
| Transitive dependents cao | Nhiều consumer có dựa vào contract dễ thay đổi? | Ổn định/version API, compatibility tests |
| Dependency depth lớn | Chuỗi trung gian có làm khó truy vết? | Rút gọn hop, làm rõ ownership hoặc boundary |
| SCC lớn | Có phụ thuộc vòng giữa các module? | Đảo dependency, tách contract hoặc gom đúng bounded context |
| Co-change và breakage cao | Contract có thay đổi thường xuyên hoặc consumer phụ thuộc quá sâu? | Contract review, consumer-driven tests, information hiding |
| Blast radius cao ở module critical | Sự cố có thể lan đến luồng quan trọng? | Giảm shared resource, bulkhead hoặc fallback |

Không refactor chỉ để giảm một con số. Ví dụ, tạo thêm interface cho mọi cạnh có thể làm số module và abstraction tăng mà không giảm contract exposure. Chọn thay đổi giúp giảm lý do phải sửa đồng thời các thành phần.

## 20. Theo dõi xu hướng thay vì chạy theo ngưỡng tuyệt đối

Một module có 12 dependency bắc cầu không nhất thiết xấu hơn module có 5 dependency. Quy mô, vai trò và tính ổn định của các contract khác nhau. Xu hướng thường hữu ích hơn một ngưỡng áp dụng chung.

Theo dõi theo thời gian:

- Transitive dependency count tăng hay giảm sau mỗi đợt refactor.
- Số consumer bắc cầu của public contract có tăng nhanh không.
- Số module trong SCC lớn có giảm không.
- Tỷ lệ thay đổi provider buộc sửa consumer có giảm không.
- Số lỗi build/test downstream sau thay đổi contract có giảm không.
- Thời gian hoàn tất một thay đổi xuyên module có rút ngắn không.

So sánh trong cùng phạm vi và cùng cách thu thập. Nếu thay công cụ phân tích hoặc thay đơn vị node, cần ghi nhận vì xu hướng có thể thay đổi do cách đo chứ không phải kiến trúc.

## 21. Giới hạn và sai lệch thường gặp

Đồ thị phụ thuộc là mô hình, không phải bản sao hoàn hảo của hành vi hệ thống:

- Reflection, dependency injection động, plugin, service discovery và cấu hình runtime có thể che giấu cạnh.
- Shared database hoặc file schema có thể tạo coupling dù không có call edge.
- Optional dependency không có cùng mức rủi ro với dependency bắt buộc.
- Một consumer có thể chỉ dùng một phần nhỏ public API; đếm node không cho biết phần nào được dùng.
- Generated code hoặc framework wiring có thể làm graph lớn hơn ý nghĩa thiết kế.
- Co-change có thể do một feature lớn, migration hoặc refactor chung chứ không phải dependency trực tiếp.
- Một dependency ổn định, được encapsulate tốt có thể ít rủi ro dù nằm sâu trong closure.

Để tránh kết luận sai, kết hợp nhiều nguồn, đánh dấu confidence cho từng cạnh và xác minh bằng code review hoặc tracing. Không dùng transitive count như một thước đo duy nhất để xếp hạng đội nhóm hay chất lượng kiến trúc.

## 22. Anti-pattern khi sử dụng coupling metrics

**Đếm mọi dependency bắc cầu như nhau:** một kiểu dữ liệu nội bộ và một public API không có cùng mức exposure. Phân loại cạnh và hợp đồng.

**Nhầm transitive dependency với transitive impact:** module có thể nằm trong closure nhưng không dùng phần contract đang thay đổi. Xác minh usage và semantics.

**Đếm đường đi thay cho số consumer:** một module có nhiều tuyến đến cùng consumer không có nghĩa có nhiều consumer riêng. Báo node count và path count tách biệt.

**Bỏ qua chiều cạnh:** nếu không thống nhất `A → B` nghĩa là gì, fan-in/fan-out và impact set có thể bị đảo ngược.

**Bỏ qua cycle:** thuật toán reachability có thể lặp hoặc depth không có ý nghĩa nếu không xử lý SCC/visited.

**Coi co-change là quan hệ nhân quả:** hai module cùng sửa có thể do một feature lớn. Kết hợp dependency graph và review lịch sử.

**Tối ưu metric thay vì giảm coupling thực:** thêm abstraction hoặc chuyển code chỉ để giảm fan-out có thể làm kiến trúc phức tạp hơn. Tập trung vào contract exposure và chi phí thay đổi.

**Không ghi nguồn và thời điểm dữ liệu:** graph cũ hoặc thiếu runtime edge khiến báo cáo không đáng tin. Ghi provenance, snapshot và coverage.

## 23. Checklist tự đánh giá

Khi đo phụ thuộc bắc cầu và khả năng lan truyền thay đổi, hãy xác nhận:

- [ ] Đơn vị phân tích và phạm vi repository/service đã được xác định.
- [ ] Hướng cạnh `consumer → dependency` được ghi rõ.
- [ ] Direct dependency và transitive dependency được báo cáo riêng.
- [ ] Node được đếm duy nhất một lần trong reachability set.
- [ ] Transitive dependents được tính bằng đồ thị đảo cạnh.
- [ ] Fan-in, fan-out, depth và cycle/SCC được diễn giải đúng.
- [ ] Path count không bị nhầm với số module bị ảnh hưởng.
- [ ] Cạnh compile-time, runtime, data/schema và operational được phân biệt.
- [ ] Contract exposure và usage thực tế được xem xét.
- [ ] Lịch sử co-change được dùng như bằng chứng bổ sung, không coi là nhân quả.
- [ ] Potential blast radius được phân biệt với observed change propagation.
- [ ] Module quan trọng và mức độ ảnh hưởng được cân nhắc khi ưu tiên.
- [ ] Nguồn dữ liệu, snapshot và giới hạn coverage được ghi nhận.
- [ ] Metric dẫn đến quyết định thiết kế hoặc kiểm thử có thể xác minh.
- [ ] Xu hướng được so sánh qua thời gian bằng cùng phương pháp đo.

## 24. Kết luận

Phụ thuộc bắc cầu cho thấy một module nằm trong mạng lưới quan hệ rộng đến đâu; phân tích chiều ngược cho thấy những module nào có thể bị ảnh hưởng khi một thành phần thay đổi. Fan-in, fan-out, reachability, depth, cycle và instability cung cấp các góc nhìn khác nhau. Không metric đơn lẻ nào dự đoán chính xác thay đổi sẽ lan đến đâu.

Muốn đánh giá khả năng lan truyền thay đổi, hãy kết hợp đồ thị tĩnh với contract exposure, dữ liệu runtime và lịch sử co-change. Phân biệt phạm vi có thể bị ảnh hưởng với những module thực sự phải sửa; xem xét mức độ quan trọng và semantics của từng cạnh. Dùng kết quả để ổn định public contract, tăng encapsulation, loại bỏ phụ thuộc vòng và cải thiện kiểm thử ranh giới. Mục tiêu là giảm số thay đổi phải phối hợp đồng thời và làm cho phạm vi ảnh hưởng trở nên dễ dự đoán hơn.
