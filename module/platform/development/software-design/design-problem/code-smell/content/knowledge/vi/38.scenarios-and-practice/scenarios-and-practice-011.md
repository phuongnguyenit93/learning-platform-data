# Đánh giá một lần tái cấu trúc gây thêm tầng trung gian và điều chỉnh lại

Một nhóm thấy OrderService có nhiều nhánh và phụ thuộc trực tiếp vào repository. Họ refactor bằng cách tạo OrderCoordinator, OrderWorkflow, OrderProcessor, OrderManager và interface cho gần như mọi method. Mỗi class mới chỉ chuyển tiếp lời gọi. Complexity của OrderService giảm, nhưng để hiểu một thao tác đặt hàng, developer phải lần qua sáu file và nhiều constructor. Debug khó hơn; khi thêm một quy tắc nhỏ, nhiều interface và mock phải cập nhật.

Refactoring đã làm metric của một class trông tốt hơn, nhưng có thể tạo **indirection và abstraction không mang lại giá trị tương xứng**. Cần đánh giá thiết kế bằng behavior, ownership, coupling, khả năng kiểm thử và chi phí đọc code. Mục tiêu là làm hệ thống dễ hiểu và thay đổi hơn, không phải tăng số lớp hoặc giảm một chỉ số riêng lẻ.

Bài học thuộc chương **Tình huống và thực hành** của module Code Smell. Ta sẽ phân tích một lần tái cấu trúc tạo thêm tầng trung gian, phân biệt abstraction có ích với forwarding layer, tìm bằng chứng từ caller/tests/change history, chọn phần nên giữ và phần nên gộp, rồi điều chỉnh từng bước. Một tầng trung gian vẫn cần thiết khi nó bảo vệ boundary, policy hoặc contract độc lập.

**Không phải cứ có nhiều lớp là thiết kế xấu.** Câu hỏi là mỗi tầng có sở hữu trách nhiệm, invariant, policy hoặc boundary có ý nghĩa hay chỉ chuyển tiếp dữ liệu và lời gọi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện indirection không tạo thêm ý nghĩa hoặc boundary hữu ích.
2. Phân biệt forwarding layer với adapter, policy, facade và application boundary.
3. Đánh giá refactoring bằng behavior, readability, cohesion, coupling và testability.
4. Tìm bằng chứng cho thấy tầng mới làm thay đổi trở nên khó hơn.
5. Chọn giữa giữ, gộp, xóa hoặc thiết kế lại abstraction.
6. Điều chỉnh refactoring từng bước và giữ contract được bảo vệ.
7. Đo lại toàn module thay vì chỉ nhìn metric của class ban đầu.

## 1. Tình huống: từ một service sang nhiều tầng chuyển tiếp

Giả sử ban đầu use case đơn giản:

~~~typescript
class OrderService {
  constructor(private readonly orders: OrderRepository) {}

  async findOrder(id: string): Promise<Order | null> {
    return this.orders.findById(id);
  }
}
~~~

Nhóm lo rằng OrderService biết trực tiếp repository nên tạo thêm nhiều tầng:

~~~typescript
interface OrderFinder {
  find(id: string): Promise<Order | null>;
}

class OrderRepositoryAdapter implements OrderFinder {
  constructor(private readonly repository: OrderRepository) {}
  find(id: string): Promise<Order | null> {
    return this.repository.findById(id);
  }
}

class OrderProcessor {
  constructor(private readonly finder: OrderFinder) {}
  findOrder(id: string): Promise<Order | null> {
    return this.finder.find(id);
  }
}

class OrderWorkflow {
  constructor(private readonly processor: OrderProcessor) {}
  load(id: string): Promise<Order | null> {
    return this.processor.findOrder(id);
  }
}

class OrderCoordinator {
  constructor(private readonly workflow: OrderWorkflow) {}
  get(id: string): Promise<Order | null> {
    return this.workflow.load(id);
  }
}
~~~

Mỗi tầng có tên khác nhau, nhưng hành vi đều forwarding. Không có policy, validation, transformation, transaction boundary hay orchestration mới.

### 1.1. Observation và hypothesis

Có thể quan sát trực tiếp: request đi qua nhiều method chỉ để gọi tiếp; class có ít state/invariant; interface chỉ có một implementation; đổi tên method hoặc kiểu trả về cần sửa nhiều file; stack trace và navigation dài hơn.

Hypothesis cần kiểm tra:

> Một số tầng mới không sở hữu behavior hoặc boundary riêng, làm tăng chi phí điều hướng và thay đổi mà không giảm coupling thực tế.

Cần kiểm tra từng tầng. Có thể adapter thực sự bảo vệ persistence contract trong khi ba coordinator còn lại chỉ forwarding.

## 2. Phân biệt indirection với abstraction có giá trị

Indirection là việc đi qua một thành phần trung gian. Nó hữu ích nếu che giấu thay đổi, tạo boundary hoặc biểu diễn một khái niệm ổn định. Nó trở thành chi phí khi người đọc đi qua nhiều tầng mà không nhận thêm thông tin hoặc khả năng thay đổi độc lập.

| Thành phần | Giá trị có thể cung cấp | Dấu hiệu tầng thừa |
| --- | --- | --- |
| Adapter | Dịch contract giữa hai hệ thống | Chỉ đổi tên method, không mapping |
| Facade | API đơn giản cho subsystem phức tạp | Chuyển tiếp một lời gọi không thêm policy |
| Application service | Điều phối use case và transaction boundary | Nhiều class cùng forwarding workflow |
| Domain policy | Sở hữu quy tắc nghiệp vụ | Class chỉ gọi policy khác |
| Repository | Che persistence và query | Wrapper lặp lại cùng method/semantics |
| Port/interface | Boundary ổn định hoặc nhiều implementation thực | Interface tạo cho mọi class không có lý do |
| Decorator | Thêm retry, cache hoặc metrics | Không có behavior bổ sung |
| Proxy | Kiểm soát access, lifecycle hoặc lazy loading | Chỉ làm call stack dài hơn |

### 2.1. Một interface vẫn có thể hữu ích khi chỉ có một implementation

Port có thể bảo vệ domain/application khỏi SDK, database hoặc network contract. Giá trị của nó là boundary, không phải số lượng implementation.

Ngược lại, interface cho một class thuần nội bộ chỉ để dễ mock có thể không giúp gì nếu test dùng implementation thật được.

### 2.2. Một class nhỏ vẫn có thể có trách nhiệm rõ

Adapter ngắn có thể dịch error, enum, units và retry semantics của provider. Một class nhỏ chỉ chuyển tiếp find sang findById mà không tạo boundary có thể không cần tồn tại. Đánh giá behavior và ownership, không chỉ LOC.

## 3. Câu hỏi chẩn đoán cho từng tầng

1. Tầng này sở hữu quy tắc hoặc invariant nào?
2. Nó chuyển đổi dữ liệu hoặc error contract không?
3. Nó cô lập dependency bên ngoài không?
4. Nó điều phối nhiều bước với thứ tự nghiệp vụ không?
5. Nó quản lý transaction, retry, authorization hoặc observability?
6. Nó có nhiều caller cần cùng abstraction không?
7. Có thể thay implementation mà caller không đổi không?
8. Nếu xóa tầng này, điều gì cụ thể trở nên khó hơn?
9. Nếu giữ tầng này, người đọc phải trả chi phí gì?
10. Có bằng chứng thực tế về lợi ích hoặc chi phí đó?

Nếu câu trả lời chủ yếu là “nó gọi class kế tiếp”, hãy xem xét gộp hoặc xóa. Trước khi xóa, xác minh dependency injection, reflection, framework convention và consumer ngoài.

## 4. Đọc luồng gọi trước và sau

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["OrderService"]
  B --> C["OrderRepository"]
  C --> D["Database"]
~~~

Sau refactor giả định:

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["OrderCoordinator"]
  B --> C["OrderWorkflow"]
  C --> D["OrderProcessor"]
  D --> E["OrderRepositoryAdapter"]
  E --> F["OrderRepository"]
  F --> G["Database"]
~~~

Nếu mỗi node chỉ chuyển tiếp cùng input/output, số tầng tăng mà boundary không rõ hơn.

Một thiết kế nhiều tầng vẫn hợp lý khi mỗi node có vai trò:

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["GetOrder use case"]
  B --> C["OrderRepository port"]
  C --> D["SQL adapter"]
  D --> E["Database"]
~~~

Use case sở hữu application behavior; port là contract; adapter sở hữu SQL mapping.

## 5. Đo chi phí điều hướng và thay đổi

| Tín hiệu | Cách quan sát | Giới hạn |
| --- | --- | --- |
| Call depth | Số bước forwarding trong luồng | Call depth cao có thể do framework |
| Navigation hops | Số file cần mở để hiểu behavior | Phụ thuộc IDE và familiarity |
| Change amplification | Số file phải sửa cho một thay đổi đơn giản | Feature xuyên tầng cũng cần nhiều file |
| Mock count | Số collaborator cần dựng trong test | Mock nhiều không luôn xấu |
| Boilerplate | Wrapper/interface không thêm behavior | Một số boilerplate là convention |
| Duplicate contract | Nhiều interface cùng semantics | Có thể cần boundary version riêng |
| Debug effort | Thời gian truy vết lỗi | Phụ thuộc logging/tooling |

Chọn một thay đổi thường gặp từ lịch sử PR, ví dụ thêm field vào Order response hoặc đổi query. Đo file cần đọc/sửa, interface cần cập nhật, test setup và boundary thực sự được bảo vệ. Không dùng task nhân tạo để kết luận kiến trúc.

Nếu trước refactor chỉ cần thay SQL adapter, sau refactor phải sửa coordinator, workflow, processor và interface mà không thêm behavior, đó là evidence về change amplification.

## 6. Khi nào nên giữ tầng trung gian?

Giữ abstraction nếu nó làm một việc có ý nghĩa và được kiểm chứng:

- bảo vệ caller khỏi SDK/ORM/protocol thay đổi;
- chuyển đổi type, units, error hoặc serialization;
- sở hữu policy hoặc invariant riêng;
- điều phối nhiều collaborator theo use case;
- tạo transaction, retry hoặc idempotency boundary;
- quản lý lifecycle, cache hoặc authorization;
- cho phép nhiều implementation có contract thực;
- tạo seam cần thiết cho integration test hoặc deployment.

Ví dụ adapter có giá trị:

~~~typescript
interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}

class ProviderPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: ProviderSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeReceipt> {
    const response = await this.sdk.charge({
      account_ref: request.accountRef,
      amount_minor: request.amountMinor,
      request_key: request.idempotencyKey
    });

    if (response.status !== "accepted") {
      throw translateProviderError(response);
    }

    return {
      providerReference: response.transaction_id
    };
  }
}
~~~

Adapter dịch naming, units và error contract. Caller không phụ thuộc trực tiếp SDK.

## 7. Khi nào nên gộp hoặc xóa tầng?

Có thể cân nhắc đơn giản hóa nếu class chỉ forwarding một method; interface trùng contract implementation mà không tạo boundary; không có policy, transformation, state hoặc lifecycle riêng; mọi thay đổi phải đi qua tất cả tầng; test cần mock chuỗi wrapper nhưng không kiểm tra behavior mới.

Đừng xóa một tầng chỉ vì nó nhỏ. Xác minh framework, dependency injection, decorators, runtime proxy, reflection, serialization và external consumers trước.

## 8. Điều chỉnh thiết kế: giữ boundary, bỏ forwarding dư

Có thể giữ một application service và repository port:

~~~typescript
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

class GetOrder {
  constructor(private readonly orders: OrderRepository) {}

  execute(id: string): Promise<Order | null> {
    return this.orders.findById(id);
  }
}
~~~

Nếu OrderRepository đã là abstraction do application layer sở hữu và SQL implementation nằm ở infrastructure, không cần thêm OrderProcessor và OrderWorkflow chỉ để forwarding.

Nếu use case thực sự cần authorization và mapping:

~~~typescript
type OrderView = {
  id: string;
  total: number;
};

class GetOrderView {
  constructor(
    private readonly orders: OrderRepository,
    private readonly access: OrderAccessPolicy
  ) {}

  async execute(
    id: string,
    actorId: string
  ): Promise<OrderView | null> {
    const order = await this.orders.findById(id);
    if (!order) return null;

    this.access.assertCanRead(actorId, order);

    return { id: order.id, total: order.total };
  }
}
~~~

Lúc này use case có trách nhiệm: load, authorize và tạo view.

## 9. Quy trình điều chỉnh sau một refactoring quá nhiều tầng

~~~mermaid
flowchart TD
  A["Refactor đã tạo nhiều tầng"] --> B["Truy vết behavior từ caller tới side effect"]
  B --> C["Liệt kê vai trò từng node"]
  C --> D["Đánh dấu policy, boundary, transformation và forwarding"]
  D --> E["Kiểm tra caller, tests, framework và history"]
  E --> F{"Tầng có giá trị độc lập?"}
  F -->|Có| G["Giữ và làm rõ contract"]
  F -->|Không| H["Gộp hoặc xóa một tầng"]
  G --> I["Chạy contract/integration tests"]
  H --> I
  I --> J["Đọc diff, đo lại và review"]
~~~

1. Chọn một luồng đại diện thường xuyên được sửa hoặc debug.
2. Vẽ call chain, phân biệt call thật với framework dispatch/proxy.
3. Gán trách nhiệm, invariant, transformation, dependency boundary hoặc lifecycle cho từng node.
4. Đọc caller, tests, DI configuration, framework conventions và history.
5. Chọn một thay đổi nhỏ: gộp một forwarding layer hoặc xóa interface dư.
6. Chạy unit/contract/integration tests; kiểm tra API, serialization và DI registration.
7. Review lại call chain, boundary và behavior sau thay đổi.

## 10. Test khi gộp tầng

Test bảo vệ contract ở boundary có ý nghĩa, không cần giữ test riêng cho từng wrapper forwarding.

~~~typescript
it("returns the requested order", async () => {
  const repository: OrderRepository = {
    findById: async id => ({ id, total: 12500 })
  };

  const useCase = new GetOrder(repository);

  await expect(useCase.execute("O-1")).resolves.toEqual({
    id: "O-1",
    total: 12500
  });
});
~~~

Nếu wrapper chỉ forward nguyên input/output, test riêng có thể lặp assertion của use case. Nhưng nếu tầng có authorization, retry, mapping hoặc error translation, cần test contract riêng.

Giữ integration tests cho wiring thật. Unit tests không chứng minh dependency injection container đăng ký đúng implementation khi framework dùng reflection, decorators hoặc module scanning.

## 11. Rủi ro khi điều chỉnh lại

| Rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Xóa nhầm boundary | Adapter có error mapping | Giữ adapter và test contract |
| Phá public API | Consumer phụ thuộc wrapper | Deprecation/compatibility |
| Mất decorator behavior | Logging, retry hoặc authorization trong proxy | Đọc DI/wiring và integration tests |
| Tạo coupling trực tiếp | Use case gọi ORM sau khi xóa interface | Giữ port ở boundary |
| Duplicate logic | Gộp wrapper nhưng để bản logic khác | Tìm caller và source of truth |
| Thay behavior | Đổi thứ tự authorization/load | Test contract và side effects |
| Giảm test confidence | Xóa cả test behavior cùng test wrapper | Giữ test ở boundary thực |
| Rollback khó | Xóa class được nhiều module dùng | Chuyển caller theo bước |

Một port có thể tồn tại để bảo vệ application khỏi external dependency dù hiện tại chỉ có một implementation. Ngược lại, chi phí đầu tư tạo interface trước đây không phải lý do để duy trì nó mãi mãi.

## 12. Checklist đánh giá một refactoring tạo thêm tầng

- Từng class mới có trách nhiệm hoặc contract riêng?
- Tầng nào chỉ forwarding input/output?
- Interface có tạo boundary mà caller cần phụ thuộc?
- Adapter có mapping type, unit, error hoặc protocol?
- Application service có orchestration thực sự?
- Decorator/proxy có behavior runtime cần giữ?
- Thay đổi nhỏ có phải sửa nhiều tầng không?
- Call stack/navigation có khó hiểu hơn?
- Test setup và mock count có tăng mà không tăng bảo vệ behavior?
- Dependency direction có cải thiện?
- Có thể gộp một tầng mà không phá compatibility?
- Framework/DI/reflection đã được kiểm tra trước khi xóa?
- Behavior, API và side effects có giữ đúng?

## 13. Bài tập tình huống

### Bài A — Chuỗi forwarding năm lớp

Một request GET đi qua Controller, Coordinator, Workflow, Processor và Manager. Mỗi method chỉ gọi method tiếp theo.

**Hướng phân tích:** Truy vết responsibility và caller. Nếu không có policy/boundary riêng, gộp forwarding layer vào một use case. Kiểm tra framework convention trước khi xóa.

### Bài B — Adapter một implementation

Một interface có một implementation nhưng adapter chuyển snake_case sang camelCase và dịch provider errors.

**Hướng phân tích:** Giữ adapter vì nó bảo vệ external contract. Số implementation không quyết định giá trị abstraction.

### Bài C — Facade chỉ đổi tên method

Một facade có method loadOrder chỉ gọi repository.findById và không thêm authorization, mapping hoặc workflow.

**Hướng phân tích:** Nếu không có consumer cần facade contract riêng, cân nhắc bỏ facade và dùng port trực tiếp.

### Bài D — Decorator có retry

Một wrapper gọi payment adapter và thực hiện retry với idempotency key cố định.

**Hướng phân tích:** Đây là behavior có ý nghĩa. Giữ decorator nếu retry policy được đặc tả, có test backoff, retryable errors và giới hạn attempts.

### Bài E — Xóa interface làm use case phụ thuộc ORM

Sau khi gộp wrapper, application service import ORM repository concrete.

**Hướng phân tích:** Đã xóa nhầm architectural boundary. Giữ port ở application layer và adapter ở infrastructure; chỉ gộp forwarding thừa ở giữa.

### Bài F — Test giảm từ 40 xuống 10

Nhóm xóa nhiều test wrapper và báo suite đơn giản hơn.

**Hướng phân tích:** Đánh giá test nào chỉ lặp forwarding, test nào bảo vệ authorization, mapping, retry và error contract. Số test ít hơn không tự chứng minh behavior coverage đủ.

### Bài G — Call stack ngắn nhưng method phình to

Nhóm gộp mọi tầng vào một class 500 dòng để giảm indirection.

**Hướng phân tích:** Đơn giản hóa không phải gom tất cả. Giữ boundary và trách nhiệm có ý nghĩa; tách behavior theo ownership thay vì số tầng.

### Bài H — Framework proxy

Một class trông như forwarding-only nhưng framework áp dụng transaction và authorization interceptor.

**Hướng phân tích:** Đọc runtime configuration và integration tests. Tầng có thể sở hữu behavior thông qua framework metadata dù method body ngắn.

### Bài I — Change amplification

Một field response mới phải cập nhật bốn wrapper interface và ba mapper không làm transformation nào.

**Hướng phân tích:** Đây là evidence về duplicate contract/forwarding. Xác định boundary thực sự và giảm lớp dư; giữ mapper nếu nó bảo vệ schema riêng.

### Bài J — Không rõ ai sử dụng abstraction

Một interface được dùng qua dependency injection và reflection; code search không tìm thấy constructor caller.

**Hướng phân tích:** Không xóa chỉ dựa vào code search. Kiểm tra container registration, module scanning, configuration và integration tests.

## Kết luận

Một lần refactoring tạo thêm tầng trung gian cần được đánh giá bằng giá trị mà từng tầng mang lại. Adapter, policy, facade, decorator và application boundary có thể bảo vệ contract hoặc sở hữu behavior. Forwarding layer chỉ chuyển tiếp lời gọi mà không tạo thêm trách nhiệm có thể làm tăng navigation, call depth, mock setup và change amplification.

Hãy truy vết một behavior, ghi vai trò từng node, xác minh bằng caller, tests, DI configuration và change history. Giữ boundary có giá trị; gộp hoặc xóa tầng forwarding dư từng bước; chạy lại contract/integration tests và xem diff. Đừng tối ưu số lớp hay complexity của một method riêng lẻ.

**Thiết kế tốt không phải ít tầng nhất. Đó là số tầng vừa đủ để mỗi boundary có ý nghĩa, behavior có owner rõ và người bảo trì hiểu được luồng thay đổi mà không phải lần qua abstraction rỗng.**
