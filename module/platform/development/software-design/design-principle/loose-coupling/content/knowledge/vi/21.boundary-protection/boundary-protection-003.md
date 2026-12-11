# Phát hiện chu trình trên đồ thị phụ thuộc

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô hình hóa quan hệ phụ thuộc giữa class, package, module và service thành đồ thị có hướng.
- Phân biệt chu trình trực tiếp, chu trình gián tiếp và self-loop.
- Giải thích strongly connected component (SCC), topological sort và cách chúng giúp phát hiện chu trình.
- Nhận diện phụ thuộc ẩn qua dependency injection, callback, shared state, database và event.
- Dùng phân tích tĩnh, kiểm thử kiến trúc và đồ thị build để tìm chu trình.
- Đánh giá mức độ rủi ro của một chu trình theo phạm vi thay đổi và quyền sở hữu.
- Chọn cách tái cấu trúc phù hợp để phá chu trình mà vẫn giữ trách nhiệm cohesive.

## 1. Đồ thị phụ thuộc biểu diễn điều gì?

Một hệ thống phần mềm có nhiều thành phần: class, package, module, thư viện, service hoặc bounded context. Một thành phần phụ thuộc vào thành phần khác khi nó cần thành phần đó để biên dịch, khởi tạo, gọi hành vi, đọc dữ liệu hoặc hoàn thành một trách nhiệm.

Ta biểu diễn hệ thống bằng đồ thị có hướng:

- **Vertex (đỉnh):** một thành phần được đưa vào phạm vi phân tích.
- **Edge (cạnh):** một quan hệ phụ thuộc giữa hai thành phần.
- **Path (đường đi):** chuỗi cạnh nối từ một đỉnh đến đỉnh khác.
- **Cycle (chu trình):** đường đi có hướng bắt đầu và kết thúc tại cùng một đỉnh.

Trong bài học này, quy ước cạnh `A → B` có nghĩa **A phụ thuộc vào B**. Ví dụ, `Checkout → Pricing` nghĩa là Checkout cần capability hoặc kiểu dữ liệu do Pricing cung cấp.

~~~mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    A --> C[Inventory]
    B --> D[Catalog]
    C --> D
~~~

Đồ thị trên không có chu trình. Các thành phần có thể được sắp xếp theo một thứ tự phụ thuộc hợp lệ.

Nếu có thêm cạnh `Catalog → Checkout`, ta có:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    B --> C[Catalog]
    C --> A
    A --> D[Inventory]
    D --> C
~~~

Đường `Checkout → Pricing → Catalog → Checkout` là một chu trình. Mỗi thành phần trong vòng đều cần một thành phần khác trong cùng vòng. Một thay đổi ở một đỉnh có thể lan qua các cạnh và tác động ngược trở lại đỉnh ban đầu.

Chu trình không chỉ là vấn đề của sơ đồ class. Nó có thể xuất hiện trong import, dependency giữa package, module build, bean wiring, lời gọi runtime, event flow hoặc quyền sở hữu dữ liệu.

## 2. Phân biệt các loại chu trình

### 2.1. Self-loop

Self-loop là một thành phần phụ thuộc vào chính nó:

~~~mermaid
flowchart LR
    A[ReportModule] --> A
~~~

Trong mã, trường hợp này có thể đến từ module tự khai báo dependency vào chính nó, một package import lại chính package đó qua cấu hình, hoặc một quy tắc build tạo vòng tự tham chiếu. Ở cấp class, một method gọi đệ quy không điều kiện cũng là vòng gọi, nhưng không nhất thiết là dependency cycle giữa module.

### 2.2. Chu trình trực tiếp

Hai thành phần phụ thuộc lẫn nhau:

~~~mermaid
flowchart LR
    A[OrderService] <--> B[InventoryService]
~~~

Ví dụ, OrderService gọi InventoryService để giữ hàng, trong khi InventoryService gọi OrderService để truy vấn toàn bộ đơn.

### 2.3. Chu trình gián tiếp

Chu trình có từ ba thành phần trở lên:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Order]
    B --> C[Promotion]
    C --> D[Customer]
    D --> A
~~~

Chu trình gián tiếp dễ bị bỏ sót vì không có cặp class nào thể hiện sự phụ thuộc hai chiều ngay trong cùng một file. Cần lần theo toàn bộ path.

### 2.4. Chu trình ở các mức khác nhau

Một hệ thống có thể không có chu trình ở mức module nhưng có chu trình ở mức class, hoặc ngược lại nếu cách gom class vào module che giấu các cạnh.

Hãy xác định rõ phạm vi đồ thị:

- **Class-level:** quan hệ giữa class, interface và object collaborator.
- **Package-level:** quan hệ import hoặc sử dụng giữa package.
- **Module-level:** quan hệ compile/build giữa module.
- **Service-level:** quan hệ gọi API, command hoặc event giữa dịch vụ.
- **Data-level:** quan hệ chia sẻ bảng, schema, cache hoặc nguồn dữ liệu.

Không nên kết luận kiến trúc toàn hệ thống không có chu trình chỉ vì đồ thị Maven/Gradle không có vòng. Build graph thường không nhìn thấy callback runtime, database chung hoặc luồng event tạo vòng phản hồi.

## 3. Khi nào một đồ thị có chu trình?

Với quy ước `A → B` nghĩa là A phụ thuộc B, một chu trình tồn tại khi có một đường có hướng đi từ một đỉnh quay lại chính nó.

Ví dụ:

~~~mermaid
flowchart TD
    A[Application] --> B[Order]
    B --> C[Inventory]
    C --> D[Catalog]
    D --> B
~~~

Trong ví dụ này, `Order`, `Inventory` và `Catalog` thuộc cùng một vòng phụ thuộc. Application chỉ phụ thuộc vào Order, nên không nằm trong SCC của chu trình.

### 3.1. Strongly connected component

Một strongly connected component (SCC) là tập đỉnh mà từ bất kỳ đỉnh nào trong tập cũng có đường đi có hướng đến mọi đỉnh còn lại. SCC có nhiều hơn một đỉnh luôn chứa chu trình. SCC chỉ có một đỉnh cũng chứa chu trình nếu đỉnh đó có self-loop.

SCC hữu ích vì nó gom toàn bộ nhóm thành phần bị ràng buộc vòng vào một đơn vị phân tích. Thay vì chỉ sửa cạnh đầu tiên được phát hiện, nhóm có thể xem toàn bộ thành phần liên thông mạnh và tìm nguyên nhân ownership hoặc boundary chưa rõ.

### 3.2. Topological sort

Topological sort sắp xếp các đỉnh của đồ thị có hướng không chu trình (DAG) sao cho mọi cạnh tuân theo thứ tự topo.

Với quy ước `A → B` nghĩa là A phụ thuộc B, thứ tự topo thông thường sẽ đặt A trước B. Nếu cần thứ tự build hoặc khởi tạo theo dependency-first, hãy đảo thứ tự topo để B được xử lý trước A.

Nếu không thể tạo thứ tự topo bao phủ tất cả các đỉnh, đồ thị có ít nhất một chu trình.

## 4. Cách phát hiện chu trình bằng thuật toán

Có nhiều thuật toán phát hiện chu trình. Chọn thuật toán dựa trên kích thước đồ thị, loại kết quả cần và việc có cần liệt kê toàn bộ nhóm chu trình hay không.

### 4.1. DFS với ba trạng thái

Depth-first search (DFS) có thể dùng ba trạng thái:

- `WHITE`: chưa thăm đỉnh.
- `GRAY`: đang nằm trên đường đệ quy hiện tại.
- `BLACK`: đã duyệt xong đỉnh và các cạnh đi ra.

Khi DFS từ A đi đến một đỉnh B đang `GRAY`, cạnh `A → B` quay lại một đỉnh trên đường hiện tại. Đây là bằng chứng có chu trình.

~~~text
visit(node):
    mark node GRAY

    for each dependency of node:
        if dependency is GRAY:
            report cycle
        else if dependency is WHITE:
            visit(dependency)

    mark node BLACK

for each node:
    if node is WHITE:
        visit(node)
~~~

Với adjacency list, DFS duyệt mỗi đỉnh và cạnh tối đa một số lần hằng định. Độ phức tạp thời gian là `O(V + E)`, trong đó V là số đỉnh và E là số cạnh.

DFS phù hợp khi cần tìm một chu trình hoặc báo đường đi dẫn đến chu trình. Nếu cần nhóm tất cả các đỉnh cùng thuộc vùng phụ thuộc vòng, SCC thường hữu ích hơn.

### 4.2. Kahn's algorithm

Kahn's algorithm tìm topological order bằng cách liên tục lấy các đỉnh có indegree bằng 0:

1. Tính số cạnh đi vào mỗi đỉnh.
2. Đưa tất cả đỉnh có indegree bằng 0 vào queue.
3. Lấy một đỉnh khỏi queue và đưa vào kết quả.
4. Giảm indegree của các đỉnh mà nó phụ thuộc theo chiều cạnh đã chọn.
5. Đưa đỉnh có indegree mới bằng 0 vào queue.
6. Kết thúc khi queue rỗng.

Nếu số đỉnh trong kết quả nhỏ hơn V, vẫn còn một nhóm đỉnh nằm trong chu trình hoặc bị giữ lại bởi chu trình.

Lưu ý hướng cạnh. Với `A → B` nghĩa là A phụ thuộc B, indegree của B tăng khi có A phụ thuộc B. Kết quả Kahn theo hướng cạnh này là thứ tự topo của đồ thị đã mô hình hóa; để có thứ tự dependency-first cho build, có thể đảo cạnh hoặc đảo kết quả.

Độ phức tạp của Kahn cũng là `O(V + E)` với adjacency list và queue phù hợp.

### 4.3. Tarjan hoặc Kosaraju để tìm SCC

Nếu cần biết chính xác nhóm module nào đang tạo thành chu trình, có thể dùng thuật toán SCC:

- **Tarjan:** dùng DFS, discovery index và low-link value để tìm SCC trong một lần duyệt.
- **Kosaraju:** DFS lần đầu để lấy thứ tự kết thúc, đảo cạnh rồi DFS lần hai để tìm SCC.

Cả hai có độ phức tạp `O(V + E)`. Sau khi tìm SCC, báo cáo các component có nhiều hơn một đỉnh hoặc có self-loop.

Không cần tự viết thuật toán nếu công cụ kiến trúc đã cung cấp báo cáo SCC. Tuy nhiên, hiểu nguyên lý giúp đọc kết quả và xác định đúng phạm vi phụ thuộc.

## 5. Mô hình hóa cạnh phụ thuộc đúng cách

Kết quả phát hiện chu trình chỉ đáng tin khi cạnh trong đồ thị phản ánh quan hệ thật.

### 5.1. Cạnh compile-time

Ví dụ:

- Package import class từ package khác.
- Module khai báo dependency trong build file.
- Type public trong API yêu cầu consumer tham chiếu module cung cấp type đó.
- Annotation processor hoặc generated source tạo phụ thuộc.

Các cạnh này thường có thể trích xuất bằng compiler, build tool hoặc static analyzer.

### 5.2. Cạnh runtime

Ví dụ:

- Constructor hoặc setter nhận một bean khác.
- Service gọi method của collaborator.
- Callback giữ tham chiếu đến thành phần đăng ký callback.
- Service Locator hoặc `ApplicationContext.getBean()` resolve dependency tại runtime.
- Reflection tạo object theo tên class hoặc cấu hình.

Các cạnh runtime có thể không xuất hiện rõ trong import graph. Cần đọc cấu hình DI, factory, reflection và luồng gọi thực tế.

### 5.3. Cạnh dữ liệu và vận hành

Ví dụ:

- Hai service cùng đọc/ghi một bảng hoặc schema.
- Service A phụ thuộc vào cache key do service B tạo.
- Một consumer giả định event của service khác luôn đến trước.
- Hai module cùng sửa một file cấu hình hoặc registry.
- Một service cần biết cách một service khác deploy hoặc khởi động.

Đây là các phụ thuộc có thể gây tác động dây chuyền dù không tạo vòng import. Khi đánh giá boundary, hãy đưa chúng vào đồ thị khái niệm hoặc sơ đồ luồng dữ liệu riêng.

### 5.4. Ghi rõ loại cạnh

Một báo cáo hữu ích nên phân biệt:

| Loại cạnh | Nguồn bằng chứng | Rủi ro chính |
| --- | --- | --- |
| Import/type | Source code, compiler graph | Thay đổi API lan sang consumer. |
| Build/module | Maven, Gradle hoặc build metadata | Module không thể build độc lập, build order bị khóa. |
| DI/wiring | Constructor, configuration, bean graph | Circular bean creation hoặc lifecycle phức tạp. |
| Runtime call | Call graph, trace, code path | Vòng gọi, recursion hoặc orchestration bị phân tán. |
| Event | Publisher/subscriber và schema | Feedback loop, ordering và retry khó kiểm soát. |
| Data/shared state | Database, cache, file hoặc schema ownership | Nhiều owner, invariant bị chia cắt. |

Không nên gộp mọi cạnh thành một loại. Một chu trình import có cách sửa khác với một vòng event hoặc vòng gọi runtime.

## 6. Ví dụ: chu trình giữa Order và Inventory

Giả sử hai package có các class:

~~~java
// package com.example.order
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    void confirm(Order order) {
        inventoryService.reserve(order.id(), order.lines());
        order.markConfirmed();
    }
}
~~~

~~~java
// package com.example.inventory
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }

    void reserve(OrderId orderId, List<OrderLine> lines) {
        Order order = orderService.find(orderId);
        // Kiểm tra đơn rồi mới giữ hàng.
    }
}
~~~

Đồ thị phụ thuộc:

~~~mermaid
flowchart LR
    O[Order module] --> I[Inventory module]
    I --> O
~~~

Phân tích nguyên nhân:

- Order điều phối xác nhận và cần capability giữ hàng.
- Inventory cần thông tin của Order để quyết định reservation.
- Inventory đang lấy cả Order aggregate qua service phía trên, dù có thể chỉ cần order ID, SKU và quantity.
- Hai module cùng biết quá nhiều về mô hình và lifecycle của nhau.

Việc đổi một constructor sang setter có thể giúp một số cấu hình container tạo được bean, nhưng cạnh phụ thuộc vẫn tồn tại. Chu trình kiến trúc chưa được giải quyết.

### 6.1. Truyền đúng dữ kiện qua một contract

Inventory chỉ cần command rõ ràng:

~~~java
public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(String sku, int quantity) {}

public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}
~~~

Order gọi capability qua contract:

~~~java
class OrderApplicationService {
    private final OrderRepository orders;
    private final InventoryReservation inventory;

    OrderApplicationService(
        OrderRepository orders,
        InventoryReservation inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    void confirm(String orderId) {
        Order order = orders.getRequired(orderId);
        var command = new ReserveInventoryCommand(
            order.id(),
            order.lines().stream()
                .map(line -> new ReservationLine(line.sku(), line.quantity()))
                .toList()
        );

        ReservationResult result = inventory.reserve(command);
        if (!result.accepted()) {
            throw new InventoryUnavailableException();
        }

        order.markConfirmed();
        orders.save(order);
    }
}
~~~

Inventory implementation sở hữu invariant tồn kho và không cần gọi ngược OrderService. Đồ thị trở thành:

~~~mermaid
flowchart LR
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryReservation port]
    C --> D[InventoryReservation adapter]
    D --> E[InventoryRepository]
~~~

Trong ứng dụng thực tế, port có thể được đặt ở module consumer hoặc contract module trung lập tùy kiến trúc. Điều quan trọng là module thấp hơn không phụ thuộc vào application service cấp cao chỉ để lấy dữ liệu.

## 7. Các cách phá chu trình theo nguyên nhân

Không nên áp dụng một kỹ thuật cho mọi chu trình. Hãy xác định cạnh nào không nên tồn tại và vì sao.

### 7.1. Dependency Inversion và port do consumer sở hữu

Nếu module A cần một capability từ module B, A có thể định nghĩa port mô tả đúng nhu cầu của mình. Adapter ở composition root hoặc module tích hợp cung cấp implementation.

Điều này giúp A phụ thuộc vào hợp đồng phù hợp với consumer thay vì toàn bộ API của B.

Tuy nhiên, chỉ tạo interface không đủ. Nếu runtime implementation của port vẫn gọi ngược về A để lấy dữ liệu hoặc điều phối, chu trình logic vẫn còn. Hãy kiểm tra cả source graph lẫn runtime wiring.

### 7.2. Chuyển orchestration lên application layer

Nếu A và B phụ thuộc nhau vì cùng tham gia một use case, application service hoặc process manager ở tầng điều phối có thể gọi từng capability theo trình tự.

Quy tắc nghiệp vụ vẫn thuộc owner tương ứng. Application service quyết định thứ tự phối hợp, không nên trở thành một CommonService chứa mọi logic.

### 7.3. Tách abstraction ổn định có owner rõ

Nếu hai module cần một khái niệm thực sự độc lập, có thể tách một contract nhỏ hoặc value object vào module ổn định hơn.

Ví dụ, cả Order và Inventory có thể dùng `ProductReference` gồm SKU và đơn vị đo. Module contract chỉ chứa khái niệm chung cần thiết, không kéo toàn bộ entity hoặc repository vào một package `common`.

Không di chuyển class sang `shared` chỉ để làm hết vòng. Nếu shared module phụ thuộc ngược vào cả hai module, chu trình vẫn còn và ownership càng mờ.

### 7.4. Dùng event khi nghiệp vụ cho phép bất đồng bộ

Thay lời gọi đồng bộ bằng event có thể phá một cạnh runtime trực tiếp:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant B as Broker
    participant I as Inventory
    O->>B: OrderSubmitted
    B->>I: OrderSubmitted
    I->>I: Check and reserve stock
    I->>B: InventoryReserved or InventoryRejected
    B->>O: Reservation result
~~~

Event tách thời điểm xử lý nhưng thay đổi semantics. Consumer có thể nhận duplicate, trễ hoặc sai thứ tự. Cần event ID, idempotency, trạng thái workflow, timeout và cách phục hồi. Nếu event phải được phát cùng transaction nghiệp vụ, cân nhắc transactional outbox.

Event cũng có thể tạo chu trình phản hồi mới. Ví dụ, A phát X, B nhận X rồi phát Y, A nhận Y và lại phát X. Không có import cycle nhưng vẫn có feedback loop. Cần kiểm tra causation, điều kiện phát và trạng thái để tránh vòng lặp vô hạn.

### 7.5. Đóng gói quy trình nhiều bước

Nếu consumer phải gọi `start()`, `prepare()`, `commit()` và `finish()` theo một thứ tự, hợp đồng đang phơi bày lifecycle. Có thể cung cấp một thao tác use case hoàn chỉnh hoặc một session abstraction với trạng thái hợp lệ và cleanup rõ ràng.

Đừng tạo thêm dependency ngược chỉ để một collaborator biết workflow hiện đang ở bước nào. Thành phần sở hữu quy trình nên quản lý trạng thái đó.

### 7.6. Gộp lại khi hai module không có ranh giới thực

Nếu hai module luôn thay đổi cùng nhau, chia sẻ cùng invariant và không có consumer độc lập, việc tách chúng có thể tạo ra coupling xuyên module không cần thiết.

Trong trường hợp đó, có thể gộp vào một module cohesive. Mục tiêu là ranh giới phản ánh trách nhiệm và lý do thay đổi thực tế, không phải tối đa số module.

## 8. Công cụ và cách kiểm tra trong dự án

### 8.1. Tìm dependency từ source code

Có thể bắt đầu bằng:

- Import giữa package.
- Constructor parameter và field type.
- Method call qua collaborator.
- `@Autowired`, `@Bean`, `@Import` và configuration class.
- Reflection, Service Locator và `ApplicationContext.getBean()`.
- Callback, listener và static registry.

IDE thường hỗ trợ xem usages, dependency hierarchy và call hierarchy. Với hệ thống lớn, dùng static analyzer để xuất đồ thị thay vì lần thủ công từng file.

### 8.2. Kiểm tra chu trình package trong Java bằng ArchUnit

ArchUnit có thể kiểm tra các slice/package không tạo dependency cycle:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule modulesShouldBeFreeOfCycles =
        slices()
            .matching("com.example.(*)..")
            .should()
            .beFreeOfCycles();
}
~~~

Pattern matching cần điều chỉnh theo package layout thực tế. Nếu project có package test, generated code hoặc adapter được phép phụ thuộc đặc biệt, hãy xác định phạm vi rule rõ ràng.

Rule có thể chạy trong CI để ngăn chu trình mới được thêm vào. Nếu hệ thống đã có chu trình lịch sử, có thể bắt đầu bằng baseline và ngăn số chu trình tăng, sau đó giảm dần theo kế hoạch.

### 8.3. Kiểm tra module/build graph

Build tool có thể phát hiện module dependency cycle trước khi biên dịch. Với Gradle hoặc Maven, hãy xem dependency report và cấu trúc module để tìm module nào kéo module khác vào.

Build graph không phát hiện mọi phụ thuộc runtime hoặc data-level. Dùng nó cùng static code analysis và kiểm thử kiến trúc.

### 8.4. Kiểm tra Spring bean graph

Với ứng dụng Spring, lỗi circular reference khi khởi động có thể cho biết đường bean đang được tạo. Tuy nhiên, ứng dụng có thể không có lỗi khởi động nhưng vẫn có vòng gọi runtime hoặc phụ thuộc ẩn qua Service Locator.

Hãy kiểm tra constructor injection, setter/field injection, factory method, `@PostConstruct`, `@Lazy`, `ObjectProvider` và bean configuration. Đừng coi việc bật circular references là cách loại bỏ chu trình kiến trúc.

### 8.5. Quan sát runtime call graph

Distributed tracing và application tracing có thể cho thấy chuỗi gọi A → B → C → A hoặc event feedback loop. Kiểm tra trace ID, span parent, causation ID và số lần lặp.

Runtime trace chỉ ghi nhận những đường đã chạy trong khoảng quan sát. Nó không chứng minh không tồn tại chu trình ở đường code hiếm hoặc nhánh chưa được kích hoạt.

## 9. Đọc và ưu tiên kết quả phát hiện

Một báo cáo chu trình nên có đủ thông tin để người review hiểu và xử lý:

| Thông tin | Ý nghĩa |
| --- | --- |
| Thành phần trong SCC | Nhóm package/module đang phụ thuộc vòng. |
| Đường đi minh họa | Một chu trình cụ thể, ví dụ A → B → C → A. |
| Loại cạnh | Import, build, DI, runtime call, event hoặc shared data. |
| Nguồn bằng chứng | File, cấu hình, rule hoặc trace đã tạo cạnh. |
| Owner | Nhóm chịu trách nhiệm từng thành phần và dữ liệu. |
| Lý do phụ thuộc | Capability, type, state hoặc workflow mà consumer cần. |
| Phạm vi ảnh hưởng | Build, test, deploy, runtime hoặc thay đổi schema. |
| Hướng xử lý | Loại bỏ cạnh, đảo hướng, chuyển orchestration, event hoặc gộp module. |

Ưu tiên theo tác động:

1. Chu trình giữa service hoặc module độc lập làm cản trở deploy/build riêng.
2. Chu trình liên quan đến dữ liệu có nhiều owner hoặc invariant bị chia cắt.
3. Chu trình khiến thay đổi một module bắt buộc sửa nhiều module khác.
4. Chu trình bean làm ứng dụng không khởi động hoặc phụ thuộc vào early reference.
5. Chu trình nội bộ nhỏ có phạm vi thay đổi hẹp và trách nhiệm vẫn cohesive.

Không phải mọi SCC đều có mức độ nghiêm trọng như nhau. Một vòng tham chiếu giữa hai class nội bộ có thể là chi tiết triển khai chấp nhận được; một vòng dependency giữa ba bounded context có thể khóa chặt toàn bộ release. Đánh giá theo ranh giới, quyền sở hữu và chi phí thay đổi.

## 10. Phòng ngừa chu trình bằng quy tắc kiến trúc

Phát hiện chu trình sau khi nó xuất hiện thường tốn kém hơn việc giữ một số quy tắc hướng phụ thuộc ngay từ đầu.

Các quy tắc thường hữu ích:

- Domain model không phụ thuộc vào web framework, database adapter hoặc UI.
- Module cấp thấp không import application service của module cấp cao.
- Adapter phụ thuộc vào port và model của consumer; consumer không phụ thuộc SDK cụ thể.
- Module contract chỉ chứa kiểu và semantics ổn định, không chứa repository hoặc service implementation.
- Chỉ owner mới được ghi dữ liệu thuộc phạm vi của nó.
- Composition root là nơi lắp implementation; service nghiệp vụ không tự tìm bean qua global context.
- Event contract mô tả sự kiện công khai; consumer không truy cập trực tiếp object nội bộ của producer.

Có thể mã hóa quy tắc thành:

- Architecture test trong unit/CI test suite.
- Module boundary trong build tool.
- Static analysis rule.
- Code review checklist.
- Dependency graph report theo từng release.

### 10.1. Đặt ngưỡng và baseline hợp lý

Nếu hệ thống đã có chu trình, bật rule “không có chu trình nào” có thể làm cả nhóm không thể merge thay đổi nhỏ. Một lộ trình thực tế:

1. Xuất báo cáo chu trình hiện tại.
2. Phân nhóm theo owner và mức rủi ro.
3. Ghi baseline có kiểm soát.
4. Ngăn chu trình mới ngoài baseline.
5. Xóa từng nhóm chu trình có tác động lớn.
6. Thu hẹp hoặc loại bỏ baseline khi các vòng cũ đã được xử lý.

Không nên dùng một con số tổng duy nhất nếu số chu trình tăng/giảm không phản ánh đúng mức rủi ro. Theo dõi cả thành phần, loại cạnh và đường đi cụ thể.

## 11. Các hiểu lầm thường gặp

**Chỉ tìm import trực tiếp.** Chu trình có thể gián tiếp qua package trung gian, DI, reflection, callback hoặc dữ liệu dùng chung. Theo dõi toàn bộ path và phân loại cạnh.

**Chỉ tìm cặp class phụ thuộc lẫn nhau.** Chu trình có thể đi qua nhiều module. SCC và topological sort giúp tìm nhóm liên quan.

**Tạo interface là chu trình tự biến mất.** Interface đổi loại cạnh source dependency nhưng không tự loại bỏ vòng runtime. Kiểm tra cả wiring implementation.

**Chuyển sang event là không còn chu trình.** Event có thể tạo feedback loop qua subscriber. Cần kiểm tra causation, idempotency và điều kiện phát.

**Đưa mọi thứ vào Common hoặc Shared.** Shared module có thể trở thành hub phụ thuộc và nơi ownership không rõ. Chỉ tách contract ổn định, có trách nhiệm thống nhất.

**Dùng @Lazy hoặc Service Locator để né lỗi.** Các kỹ thuật này có thể trì hoãn resolve và che dependency, không sửa hướng phụ thuộc.

**Cấm mọi chu trình ở mọi cấp.** Một số tương tác nội bộ có thể không ảnh hưởng đến boundary hoặc khả năng thay đổi. Đánh giá ở đúng mức module và lý do thay đổi.

**Chỉ chạy phân tích một lần.** Chu trình mới có thể được thêm sau refactor. Tích hợp rule vào CI và review kiến trúc.

## 12. Kịch bản thực hành: phân tích một dependency graph

Giả sử có đồ thị:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Order]
    A --> C[Pricing]
    B --> D[Inventory]
    C --> E[Catalog]
    D --> E
    E --> B
    F[Notification] --> B
~~~

Thực hiện theo các bước:

1. Ghi danh sách đỉnh và cạnh theo quy ước A phụ thuộc B.
2. Tìm các path có thể quay lại đỉnh ban đầu.
3. Xác định SCC và thành phần nằm ngoài chu trình.
4. Truy nguồn cạnh `Catalog → Order`: import, query trực tiếp, callback hay shared table?
5. Hỏi vì sao Catalog cần Order. Có thể nó chỉ cần ProductReference hoặc trạng thái được công bố?
6. Xác định owner của product data và order data.
7. Chuyển phần phụ thuộc không cần thiết thành contract nhỏ hoặc read model có owner.
8. Chạy lại phân tích và xác minh SCC đã được tách.
9. Thêm architecture test để ngăn cạnh cũ quay lại.

Một hướng xử lý có thể là để Order gửi yêu cầu chứa ProductReference và các dòng hàng đã chốt; Catalog không cần import Order để tra cứu aggregate. Nếu Catalog cần phát thay đổi sản phẩm, nó công bố event hoặc read API có schema riêng. Cần kiểm tra semantics của dữ liệu snapshot và thời điểm cập nhật trước khi chọn cách giao tiếp.

## 13. Checklist review

- Đã xác định rõ đỉnh trong đồ thị là class, package, module hay service chưa?
- Quy ước hướng cạnh có được ghi rõ chưa?
- Đã tìm chu trình trực tiếp, gián tiếp và self-loop chưa?
- Có SCC hoặc path cụ thể để giải thích chu trình không?
- Đã phân biệt compile-time, runtime, DI, event và data dependency chưa?
- Có phụ thuộc ẩn qua reflection, Service Locator, callback hoặc shared state không?
- Dữ liệu và invariant trong chu trình thuộc owner nào?
- Cạnh nào thực sự không cần thiết và có thể loại bỏ?
- Có thể dùng port theo nhu cầu consumer hoặc chuyển orchestration lên application layer không?
- Event có tạo feedback loop hoặc thay đổi semantics quan trọng không?
- Việc tách shared contract có giữ được cohesion và ownership không?
- Architecture test hoặc build rule nào sẽ ngăn chu trình tái xuất hiện?
- Đã có baseline và kế hoạch xử lý chu trình cũ chưa?
- Kết quả sau tái cấu trúc đã được phân tích lại ở đúng cấp độ chưa?

Đồ thị phụ thuộc giúp nhìn thấy các quan hệ mà việc đọc từng class riêng lẻ dễ bỏ sót. Chu trình cho biết một nhóm thành phần đang ràng buộc lẫn nhau và cần được phân tích theo loại cạnh, quyền sở hữu và phạm vi thay đổi. Hãy mô hình hóa đúng, tìm SCC hoặc đường đi cụ thể, xác định lý do mỗi cạnh tồn tại rồi loại bỏ quan hệ ngược không cần thiết bằng contract, application orchestration hoặc event phù hợp. Kiểm tra kiến trúc trong CI giúp giữ hướng phụ thuộc rõ khi hệ thống tiếp tục phát triển.
