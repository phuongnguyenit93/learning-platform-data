# Loại bỏ chuyển tiếp không cần thiết khi chỉ làm tăng chi phí điều hướng

Một yêu cầu lấy thông tin đơn hàng đi qua **OrderController → OrderLookupFacade → OrderLookupService → OrderSummaryReader**. Khi cần đổi cách đọc dữ liệu, lập trình viên mở ba class đầu chỉ để thấy mỗi nơi gọi method cùng tên của lớp kế tiếp và trả nguyên kết quả. Những lớp trung gian không kiểm tra bất biến, không chuyển đổi dữ liệu, không kiểm soát lỗi hoặc quyền truy cập, cũng không bảo vệ một hợp đồng công khai riêng. Đường đi dài hơn nhưng giá trị thiết kế không tăng.

Đây có thể là **Middle Man (trung gian dư thừa)**: một lớp, hàm hoặc module tồn tại chủ yếu để **ủy quyền/chuyển tiếp (delegation)** cho nơi khác, trong khi không sở hữu một trách nhiệm đủ rõ để bù lại chi phí điều hướng, thêm phụ thuộc, đăng ký dependency injection và bảo trì. Kỹ thuật refactoring có thể là **Remove Middle Man**, **Inline Class**, **Inline Function** hoặc chuyển các caller đến một hợp đồng hiện hữu. Tuy nhiên, một controller mỏng, facade ổn định, adapter, lớp kiểm tra quyền hoặc transaction boundary **không tự động là smell** dù thân method chỉ vài dòng.

Trong học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, người học luyện nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery theo ngữ cảnh, test và bằng chứng thay đổi, rồi chọn refactoring thay vì sửa máy móc. Bài thuộc chương **Trung gian dư thừa** và tập trung vào câu hỏi: **“Tầng chuyển tiếp này bảo vệ trách nhiệm hoặc hợp đồng nào? Nếu bỏ nó, điều gì thật sự mất?”**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **Middle Man** từ các method chỉ chuyển tiếp, chuỗi wrapper không thêm hành vi, class mỏng thiếu lý do thay đổi độc lập.
2. Phân biệt **ủy quyền có giá trị** với **ủy quyền thừa** dựa trên bảo mật, hợp đồng API, cách ly hạ tầng, giao dịch, audit, cache, tổ chức use case và quyền sở hữu.
3. Đọc một call graph để xác định bước nào chỉ tăng **chi phí điều hướng** và bước nào thực sự biến đổi hoặc bảo vệ dữ liệu.
4. Refactor ví dụ TypeScript từ **Controller → Facade → Service → Reader** sang đường đi ngắn hơn mà vẫn giữ kiểm tra quyền, xử lý không tìm thấy và hợp đồng response.
5. Chọn kỹ thuật **Remove Middle Man**, **Inline Class**, **Inline Function** hoặc giữ **Adapter/Facade/Port** với lý do xác thực.
6. Viết unit/contract/integration test bảo vệ đầu ra, lỗi, số lần gọi, thứ tự kiểm tra, tác dụng phụ và compatibility.
7. Đánh giá hiệu quả qua sự rõ trách nhiệm, phụ thuộc, phạm vi sửa và thời gian tìm nơi thay đổi; tránh kết luận chỉ từ số lượng lớp hoặc dòng code.

## 2. Middle Man là gì, và điều gì không phải?

**Delegation** là việc một thành phần yêu cầu thành phần khác làm việc. Delegation là một công cụ thiết kế quan trọng: controller chuyển yêu cầu vào use case; application service nhờ repository đọc dữ liệu; adapter gọi SDK theo giao thức của nhà cung cấp. Có delegation không đồng nghĩa có smell.

**Middle Man** xuất hiện khi phần lớn giá trị của một thành phần chỉ là **chuyển tiếp cuộc gọi** trong khi các caller vẫn phải biết một đường đi phức tạp hơn, và lớp trung gian không che một ranh giới hoặc quy tắc cần giữ.

Ví dụ dạng rút gọn:

~~~ts
class OrderLookupFacade {
  constructor(private readonly service: OrderLookupService) {}

  findById(id: string) {
    return this.service.findById(id);
  }
}
~~~

Đoạn trên **là ứng viên để kiểm tra**, chưa đủ bằng chứng để xóa. Nếu facade là public API có version và nhiều consumer, nó có giá trị tương thích. Nếu nó bảo vệ audit bằng decorator hoặc một interceptor ở DI container, trách nhiệm có thể **không nhìn thấy trong thân method**. Ngược lại, nếu nó chỉ là class nội bộ, không có hợp đồng hay side effect riêng, nó có thể là một bước điều hướng thừa.

### 2.1. Câu hỏi quyết định

> Nếu caller gọi thẳng thành phần được ủy quyền, liệu **hành vi, quyền truy cập, hợp đồng, mức độ phụ thuộc và khả năng thay đổi** có thực sự còn phù hợp không?

Nếu câu trả lời là **có**, tầng trung gian có thể bỏ. Nếu câu trả lời là **không** vì nó bảo vệ một trách nhiệm quan trọng, hãy **giữ hoặc làm rõ trách nhiệm ấy**, không xóa chỉ để giảm số class.

### 2.2. So sánh nhanh

| Dấu hiệu | Trung gian nghi dư thừa | Trung gian có thể hợp lý |
| --- | --- | --- |
| Method | Chỉ gọi method cùng tên, chuyển nguyên tham số/kết quả | Kiểm tra quyền, chuyển DTO, áp transaction hoặc dịch giao thức |
| Hợp đồng | Không có consumer độc lập, không có ranh giới rõ | Public API, boundary hạ tầng hoặc port đã cam kết |
| Lý do thay đổi | Chỉ sửa theo service phía sau | Có chính sách/lifecycle/version riêng |
| Tác dụng phụ | Không có hoặc chỉ thêm logging vô nghĩa | Audit bắt buộc, metrics, timeout, idempotency có yêu cầu |
| Phụ thuộc | Thêm tên lớp và wiring nhưng không giảm coupling | Cách ly SDK/ORM hoặc hướng dependency |
| Khi bỏ | Caller bớt một bước, không mất hành vi | Có thể mất quyền, compatibility hoặc khả năng thay nhà cung cấp |

**“Không có logic trong thân method”** không phải điều kiện đủ. Cần xem cả metadata, decorator, cấu hình DI, interceptor, consumer và hoạt động runtime.

## 3. Tín hiệu nhận diện một tầng chuyển tiếp đáng điều tra

### 3.1. Nhiều method có cùng mẫu ủy quyền

~~~ts
class CustomerRelay {
  constructor(private readonly customers: CustomerService) {}

  get(id: string) {
    return this.customers.get(id);
  }

  list() {
    return this.customers.list();
  }

  updateName(id: string, name: string) {
    return this.customers.updateName(id, name);
  }
}
~~~

Nếu tất cả method chỉ **chuyển đúng tham số và trả đúng kết quả**, lớp có thể không sở hữu quyết định riêng. Tuy nhiên, đừng tự kết luận nó vô dụng khi chưa kiểm tra **API public, lifecycle, tracing, interceptors và permissions**.

### 3.2. Đường gọi dài nhưng mỗi bước không giải thích được mình làm gì

~~~mermaid
flowchart LR
    A["Controller"] --> B["OrderFacade"]
    B --> C["OrderCoordinator"]
    C --> D["OrderQueryService"]
    D --> E["OrderReader"]
    E --> F["Data source"]
~~~

Một đường gọi dài có thể hợp lệ nếu các tầng tương ứng với **protocol, application, domain và infrastructure**. Nhưng nếu B, C, D đều chỉ gọi **getById(id)** không thay đổi gì, việc sửa một query buộc người đọc lần qua những tên nghe có vẻ quan trọng nhưng thực chất không có trách nhiệm.

### 3.3. DI container có quá nhiều binding chuyển tiếp

Ví dụ **OrderFacade → OrderService → OrderManager → OrderRepository** đều có một implementation và không thêm hành vi độc lập. Để chạy một test nghiệp vụ, người viết phải khởi tạo hoặc mock nhiều object chỉ chuyển tiếp. Đây là **chi phí kiểm thử và điều hướng**, nhất là khi một thay đổi rất nhỏ phải cập nhật một chuỗi constructor.

Ngược lại, **dependency injection** có thể đặt decorator bảo mật hoặc monitoring ở các binding đó. Không nên coi **một implementation** là bằng chứng chắc chắn không cần interface hay adapter.

### 3.4. Một thay đổi tên/hợp đồng phải đi qua nhiều wrapper

Nếu đổi tên **findById** hoặc bổ sung một tham số được yêu cầu thật mà phải sửa đồng loạt nhiều facade/service/helper vốn không xử lý tham số đó, đây có thể là tín hiệu **Shotgun Surgery** do tầng chuyển tiếp. Vẫn cần kiểm chứng những chỉnh sửa này có phải để giữ **hợp đồng công khai hoặc anti-corruption layer** hay không.

### 3.5. Class tồn tại chỉ để “trông có kiến trúc”

Những tên như **UniversalCoordinator**, **AbstractMediator**, **GenericDelegator** chưa phải lỗi tự thân. Dấu hiệu là nhóm không giải thích được:

- Thành phần đó bảo vệ bất biến/hợp đồng nào?
- Điều gì sẽ thay đổi độc lập ở lớp này?
- Ai sử dụng nó như một ranh giới?
- Nếu bỏ nó, caller sẽ phụ thuộc trực tiếp vào **điều gì**?

Không có câu trả lời rõ là lý do để **điều tra**, không phải tự động xóa.

## 4. Tình huống xuyên suốt: đọc bản tóm tắt đơn hàng

Giả sử một API có endpoint nội bộ xem tóm tắt đơn hàng, với hợp đồng minh họa:

1. Nhận **actorId** đã được hệ thống xác thực và **orderId** theo mẫu **ORD-** cộng sáu chữ/số in hoa.
2. **Kiểm tra quyền xem đơn trước khi đọc bản tóm tắt**; actor không có quyền không được truy vấn dữ liệu đơn.
3. Nếu đơn không tồn tại, trả một lỗi nghiệp vụ được tầng HTTP ánh xạ ra status phù hợp.
4. Nếu tồn tại, trả **orderId**, **status** và **totalCents** đúng từ dữ liệu đọc; không lộ toàn bộ entity hoặc record DB.
5. Tầng **OrderSummaryReader** có trách nhiệm đọc projection; thay đổi cách truy vấn thuộc hạ tầng, không thuộc controller.

Các điều kiện là **giả định để học**, không phải đầy đủ bảo mật cho một API thật. Trong hệ thống nhiều tenant, quyền đọc có thể cần được áp trực tiếp trong query hoặc qua policy có bảo đảm chống rò rỉ; việc kiểm tra quyền trước rồi đọc không tự xử lý các thay đổi quyền đồng thời hay yêu cầu transaction đặc thù.

### 4.1. Các hợp đồng TypeScript dùng chung

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  totalCents: number;
}>;

type OrderResponseDto = Readonly<{
  orderId: string;
  status: OrderStatus;
  totalCents: number;
}>;

interface OrderSummaryReader {
  findById(id: string): Promise<OrderSummary | null>;
}

interface OrderSummaryAuthorizer {
  assertCanRead(actorId: string, orderId: string): Promise<void>;
}

function assertValidOrderId(orderId: string): void {
  if (!/^ORD-[A-Z0-9]{6}$/.test(orderId)) {
    throw new Error("INVALID_ORDER_ID");
  }
}

function toOrderResponseDto(summary: OrderSummary): OrderResponseDto {
  return {
    orderId: summary.id,
    status: summary.status,
    totalCents: summary.totalCents
  };
}
~~~

Trong ví dụ này, **OrderSummary** là read model đã được tầng lưu trữ kiểm tra, còn **OrderResponseDto** là hợp đồng phản hồi. Trong sản phẩm thật, cần kiểm tra nguồn dữ liệu chưa tin cậy, tính hợp lệ của status/số xu, quyền, tenant, mã hóa lỗi HTTP và thông tin nhạy cảm ở các biên tương ứng.

### 4.2. Reader minh họa: khác vai trò với middle man

~~~ts
class InMemoryOrderSummaryReader implements OrderSummaryReader {
  constructor(
    private readonly records: ReadonlyMap<string, OrderSummary>
  ) {}

  async findById(id: string): Promise<OrderSummary | null> {
    const found = this.records.get(id);
    return found ? { ...found } : null;
  }
}
~~~

Đây là **adapter giả lập để minh họa/test**, không phải code truy vấn SQL. Nó che cách lưu và trả bản sao dữ liệu chỉ gồm primitive, nên caller không nhận tham chiếu Map nội bộ. Trong hệ thống thật, reader có thể dùng SQL, search index hoặc API khác và cần định nghĩa mức độ mới của dữ liệu.

## 5. Trước refactoring: hai lớp chỉ chuyển tiếp

~~~ts
class OrderLookupService {
  constructor(private readonly reader: OrderSummaryReader) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.reader.findById(id);
  }
}

class OrderLookupFacade {
  constructor(private readonly service: OrderLookupService) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.service.findById(id);
  }
}

class OrderControllerBefore {
  constructor(
    private readonly facade: OrderLookupFacade,
    private readonly authorization: OrderSummaryAuthorizer
  ) {}

  async get(actorId: string, orderId: string): Promise<OrderResponseDto> {
    assertValidOrderId(orderId);
    await this.authorization.assertCanRead(actorId, orderId);

    const summary = await this.facade.findById(orderId);
    if (summary === null) throw new Error("ORDER_NOT_FOUND");

    return toOrderResponseDto(summary);
  }
}
~~~

**OrderLookupService** và **OrderLookupFacade** có chữ ký giống **OrderSummaryReader**, chỉ chuyển ID và trả Promise. Trong phạm vi ví dụ:

- Không validate, đổi dữ liệu, áp quy tắc hay giới hạn số lần đọc.
- Không có public consumer hoặc versioning riêng.
- Không mang transaction, permission, audit hoặc cache.
- Không đổi lỗi, kết quả hoặc lifecycle của lời gọi.

Vì vậy hai class là **ứng viên Middle Man**. Ngược lại, **OrderControllerBefore** vẫn thực hiện **validate orderId, gọi authorization và mapping response**, nên không phải chỉ có trách nhiệm chuyển tiếp.

### 5.1. Chi phí điều hướng của đường gọi

~~~mermaid
flowchart LR
    A["OrderControllerBefore"] --> B["OrderLookupFacade"]
    B --> C["OrderLookupService"]
    C --> D["OrderSummaryReader"]
    D --> E["Projection / DB"]
~~~

Khi hỏi “dữ liệu orderId bị lọc ở đâu?”, người bảo trì phải đọc thêm hai class để xác nhận chúng không làm gì. Mỗi lần thêm một phương thức đọc khác, nhóm có thể phải thêm chữ ký tại ba nơi mà không tạo thêm hành vi. Đây là **chi phí thực**, dù thời gian chạy của hai lời gọi hàm trong cùng process thường nhỏ hơn chi phí truy vấn dữ liệu.

### 5.2. Đừng kết luận bằng số class

Đường gọi có năm ô không đủ chứng minh smell. Nếu **OrderLookupService** được dùng bởi nhiều entry point và chứa một policy bắt buộc, còn facade là public API ổn định, cả hai có thể đáng giữ. **Bài học này cố ý giả định hai lớp không có giá trị bổ sung** để có cơ sở thực hiện refactoring.

## 6. Sau refactoring: controller dùng thẳng hợp đồng đọc

Nếu đã xác minh không có consumer/hành vi ẩn ở hai lớp trung gian, controller có thể phụ thuộc trực tiếp vào **OrderSummaryReader**:

~~~ts
class OrderControllerAfter {
  constructor(
    private readonly reader: OrderSummaryReader,
    private readonly authorization: OrderSummaryAuthorizer
  ) {}

  async get(actorId: string, orderId: string): Promise<OrderResponseDto> {
    assertValidOrderId(orderId);
    await this.authorization.assertCanRead(actorId, orderId);

    const summary = await this.reader.findById(orderId);
    if (summary === null) throw new Error("ORDER_NOT_FOUND");

    return toOrderResponseDto(summary);
  }
}
~~~

**Điều thay đổi**: constructor nhận reader thay vì facade. **Điều không thay đổi**: orderId được validate, actor được kiểm tra quyền trước khi truy vấn, dữ liệu không tồn tại vẫn báo lỗi, và response mapping giữ nguyên.

~~~mermaid
flowchart LR
    A["OrderControllerAfter"] --> B["OrderSummaryReader"]
    B --> C["Projection / DB"]
    A --> D["OrderSummaryAuthorizer"]
~~~

Đây là một ví dụ về **Remove Middle Man**: bỏ hai class nội bộ không có trách nhiệm, để caller gọi ranh giới có giá trị. **OrderSummaryReader** có thể vẫn là port cần thiết, vì nó che nguồn dữ liệu khỏi controller; **OrderSummaryAuthorizer** vẫn là policy bảo mật cần gọi.

### 6.1. Tại sao không xóa cả reader?

Nếu controller viết SQL hoặc gọi thẳng SDK của database thay cho reader, nó có thể bị ràng buộc với chi tiết truy vấn, mã lỗi hạ tầng, schema và connection. Trong một ứng dụng cực nhỏ, cách gọi trực tiếp có thể hợp lý, nhưng **ví dụ này chủ ý giữ ranh giới đọc** để minh họa rằng “giảm tầng” khác “xóa mọi abstraction”.

### 6.2. Trường hợp phải giữ application service

Nếu đơn hàng được đọc qua **nhiều entry point** — HTTP, batch, GraphQL, event consumer — và **tất cả** bắt buộc kiểm tra quyền, tenant, chính sách masking hoặc audit, việc chuyển trách nhiệm đó ra khỏi service chung và chỉ đặt trong HTTP controller có thể mở đường bypass. Khi ấy, **application service hoặc một policy/decorator tập trung** có giá trị thật. Không được suy từ code ví dụ một endpoint mà kết luận mọi ứng dụng nên cho controller gọi repository trực tiếp.

### 6.3. Không nhầm thay đổi kiến trúc với thay đổi nghiệp vụ

Nếu trước refactoring facade có caching hoặc trả lỗi **null** thay vì throw, việc bỏ nó mà không chuyển chính sách ấy sẽ thay đổi hành vi. Trong bài này, hai wrapper **hoàn toàn chuyển tiếp**; đó là điều kiện để phép thay thế giữ nguyên hợp đồng. Code production cần xác minh bằng test và quan sát runtime thay vì chỉ tin vào tên class.

## 7. Test chứng minh hành vi vẫn được giữ

Các ví dụ test bên dưới dùng **node:assert/strict**, giả định các type/class ở phần 4–6 được đặt trong cùng mô-đun test hoặc đã import đúng. Cần kiểm chứng **kết quả và thứ tự kiểm tra**, không kiểm tra số lượng class như một mục tiêu tự thân.

### 7.1. Hai đường gọi trả cùng kết quả

~~~ts
import assert from "node:assert/strict";

const readIds: string[] = [];
const authorizationCalls: string[] = [];

const reader: OrderSummaryReader = {
  async findById(id: string) {
    readIds.push(id);
    return {
      id,
      status: "confirmed" as const,
      totalCents: 12_500
    };
  }
};

const authorization: OrderSummaryAuthorizer = {
  async assertCanRead(actorId: string, orderId: string) {
    authorizationCalls.push(actorId + ":" + orderId);
  }
};

const oldController = new OrderControllerBefore(
  new OrderLookupFacade(new OrderLookupService(reader)),
  authorization
);
const newController = new OrderControllerAfter(reader, authorization);

const oldResponse = await oldController.get("ACTOR-1", "ORD-A1B2C3");
const newResponse = await newController.get("ACTOR-1", "ORD-A1B2C3");

assert.deepEqual(newResponse, oldResponse);
assert.deepEqual(newResponse, {
  orderId: "ORD-A1B2C3",
  status: "confirmed",
  totalCents: 12_500
});
assert.deepEqual(readIds, ["ORD-A1B2C3", "ORD-A1B2C3"]);
assert.deepEqual(authorizationCalls, [
  "ACTOR-1:ORD-A1B2C3",
  "ACTOR-1:ORD-A1B2C3"
]);
~~~

Hai lời gọi trong test được thực hiện **lần lượt**, vì mục tiêu là so sánh kết quả trước/sau. Nếu reader có state mutable hoặc cache, cần test độc lập trên fixture để tránh kết quả bị ảnh hưởng bởi lần gọi trước.

### 7.2. Test không làm mất kiểm tra quyền

~~~ts
const deniedReadIds: string[] = [];
const deniedReader: OrderSummaryReader = {
  async findById(id: string) {
    deniedReadIds.push(id);
    return null;
  }
};

const deniedAuthorization: OrderSummaryAuthorizer = {
  async assertCanRead() {
    throw new Error("FORBIDDEN");
  }
};

const deniedController = new OrderControllerAfter(
  deniedReader,
  deniedAuthorization
);

await assert.rejects(
  () => deniedController.get("ACTOR-X", "ORD-A1B2C3"),
  /FORBIDDEN/
);
assert.deepEqual(deniedReadIds, []);

await assert.rejects(
  () => deniedController.get("ACTOR-X", "BAD"),
  /INVALID_ORDER_ID/
);
~~~

Điều quan trọng là **authorization được thực hiện trước khi reader được gọi** và lỗi đầu vào không bị “biến mất” khi bỏ wrapper. Trong hệ thống bảo mật thực, hành vi khi actor không có quyền với một orderId có tồn tại/không tồn tại còn phụ thuộc chính sách chống lộ thông tin; test cần phản ánh hợp đồng đã phê duyệt.

### 7.3. Test not found, lỗi adapter và response schema

~~~ts
const notFoundReader: OrderSummaryReader = {
  async findById() {
    return null;
  }
};
const allowAll: OrderSummaryAuthorizer = {
  async assertCanRead() {}
};
const controller = new OrderControllerAfter(
  notFoundReader, allowAll
);

await assert.rejects(
  () => controller.get("ACTOR-1", "ORD-A1B2C3"),
  /ORDER_NOT_FOUND/
);
~~~

Nếu reader ném lỗi hạ tầng, controller hoặc boundary xử lý lỗi cần ánh xạ theo hợp đồng chung. Đừng âm thầm chuyển lỗi database thành **ORDER_NOT_FOUND** chỉ vì rút ngắn đường gọi. Với endpoint thật cần contract test cả **HTTP status, response JSON, header, authorization và trace/audit**.

## 8. Quy trình xác minh một class có thật sự “chỉ chuyển tiếp”

Trước khi xóa, khảo sát cả **đường gọi tĩnh lẫn hành vi runtime**:

1. **Đọc method:** có mapping, kiểm tra, biến đổi lỗi, caching, retry hoặc business rule không?
2. **Đọc nơi khởi tạo:** DI container có gắn interceptor, decorator, scope hoặc lazy proxy không?
3. **Kiểm tra consumer:** class được export từ package, gọi qua reflection, plugin hoặc API công khai không?
4. **Xem side effect:** audit, tracing, metrics, transaction, rate limit hoặc publish event có xảy ra không?
5. **Xem dependency direction:** xóa lớp có khiến domain phải import SDK/database hoặc HTTP không?
6. **Kiểm tra lifecycle:** class có giữ state, cache, mutex hoặc resource riêng không?
7. **Xem lịch sử:** wrapper được thêm để giải quyết yêu cầu nào? Lý do đó còn tồn tại không?
8. **Kiểm tra hành vi lỗi:** có thay đổi loại lỗi, thứ tự exception, timeout hoặc kết quả null không?

Không nên quyết định chỉ bằng một công cụ tìm **method một dòng**. Một method một dòng có thể được bao quanh bởi **authorization decorator**, còn một method hai mươi dòng cũng có thể chỉ kiểm tra và forward nhiều tham số không có giá trị.

### 8.1. Bảng phân tích một ứng viên

| Phát hiện | Diễn giải ban đầu | Hành động tiếp theo |
| --- | --- | --- |
| Mọi method chỉ gọi tầng kế tiếp | Ứng viên Middle Man | Kiểm tra consumer, DI và side effect |
| Có annotation giao dịch | Có thể là transaction boundary | Xác minh transaction thực sự bắt đầu ở đâu |
| Được export thành public package API | Có hợp đồng với consumer | Lập kế hoạch tương thích/deprecation |
| Chuyển lỗi SDK sang lỗi domain | Anti-corruption/adapter có giá trị | Giữ hoặc làm rõ tên |
| Chỉ đổi tên tham số rồi forward | Có thể dư hoặc là mapper tối thiểu | Xem schema và nguồn thay đổi có khác nhau không |
| Có cache với TTL và invalidation | Có trách nhiệm về dữ liệu đọc | Test cache trước khi cân nhắc gộp |
| Được dùng bởi HTTP và batch | Có thể tập trung policy chung | Không chuyển policy chỉ vào controller |

## 9. Trường hợp không nên xóa: security và tenant boundary

Một wrapper có thể bảo vệ chính sách mà code bên dưới **không thể hoặc không nên biết**:

~~~ts
interface ScopedOrderReader {
  findForActor(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null>;
}

class AuthorizedOrderReader implements ScopedOrderReader {
  constructor(
    private readonly reader: OrderSummaryReader,
    private readonly authorizer: OrderSummaryAuthorizer
  ) {}

  async findForActor(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null> {
    await this.authorizer.assertCanRead(actorId, orderId);
    return this.reader.findById(orderId);
  }
}
~~~

Trong ví dụ, wrapper thêm **quy tắc authorization** trước khi đọc. Nó có thể là một ranh giới có giá trị nếu nhiều caller cần tuân thủ cùng chính sách. Đổi nó thành lời gọi thẳng **reader.findById()** làm mất quyền kiểm tra. Một thiết kế nhiều tenant có thể cần **scoped query tại database** thay vì tách bước authorization và đọc; điều này phụ thuộc mô hình đe dọa và yêu cầu nhất quán.

### 9.1. Method ngắn nhưng quyền truy cập không hề nhỏ

Nếu authorization được thực hiện bằng decorator, middleware hoặc DI interceptor, code method đôi khi chỉ là **return reader.findById(id)**. Không xem cấu hình runtime mà xóa wrapper có thể bỏ **security boundary** dù unit test của method đơn giản vẫn xanh.

### 9.2. Giữ trách nhiệm ở nơi không thể bypass

Nếu có nhiều entry point, một quy tắc chỉ nằm trong controller HTTP có thể bị batch job bỏ qua. Cần kiểm tra nơi **mọi caller bắt buộc đi qua** và khả năng truy cập repository nội bộ. Giữ wrapper bảo mật hoặc hợp đồng scoped reader là một lựa chọn có cơ sở, không phải Middle Man tự thân.

## 10. Trường hợp không nên xóa: adapter và anti-corruption layer

Một adapter có thể chỉ vài dòng nhưng **chuyển từ hợp đồng bên ngoài sang hợp đồng của ứng dụng**:

~~~ts
type CaptureRequest = Readonly<{
  orderId: string;
  amountCents: number;
}>;

type CaptureResult = Readonly<{
  providerReference: string;
}>;

interface PaymentGateway {
  capture(request: CaptureRequest): Promise<CaptureResult>;
}

interface ExternalPaymentSdk {
  charge(args: {
    reference: string;
    minorUnits: number;
  }): Promise<{ transactionCode: string }>;
}

class PaymentSdkAdapter implements PaymentGateway {
  constructor(private readonly sdk: ExternalPaymentSdk) {}

  async capture(request: CaptureRequest): Promise<CaptureResult> {
    const result = await this.sdk.charge({
      reference: request.orderId,
      minorUnits: request.amountCents
    });
    return { providerReference: result.transactionCode };
  }
}
~~~

Adapter chuyển **reference/minorUnits** sang ngôn ngữ của ứng dụng và giữ chi tiết SDK ở hạ tầng. Dù có một provider duy nhất, adapter có giá trị vì **hướng phụ thuộc** và hợp đồng độc lập. Nếu SDK trả lỗi, adapter còn có thể phải chuẩn hóa timeout, lỗi có thể retry, mã giao dịch và idempotency; ví dụ chưa cài các chính sách ấy.

**Không chuyển adapter vào domain entity** chỉ vì muốn xóa một lớp. Domain Order không nên import SDK thanh toán, key cấu hình hoặc mã lỗi network để xử lý một invariant thuần.

### 10.1. Mapper rất ngắn cũng có thể hữu ích

Một mapper một dòng từ **id** sang **orderId** có thể đáng giữ nếu **schema API và domain thay đổi độc lập**. Ví dụ **toOrderResponseDto()** của phần 4 giữ quyền quyết định dữ liệu nào xuất ra. Nếu không có hợp đồng cần cách ly và mapper thực sự chỉ là identity function, có thể xem xét inline nó. Quyết định dựa trên **ranh giới**, không chỉ độ dài hàm.

### 10.2. Facade có thể là sản phẩm thực

Một SDK công bố **Client.getOrder(id)** dù nội bộ nó dùng nhiều endpoint/định dạng là facade có giá trị. Ngay cả khi hiện tại method chỉ chuyển tiếp tới một backend, nó có thể là **public contract được khách hàng sử dụng**. Xóa sẽ gây breaking change; phải xét versioning, compatibility và nghĩa vụ hỗ trợ.

## 11. Trường hợp không nên xóa: transaction, idempotency và audit

Một lớp điều phối có thể thêm một hành vi không thể thấy nếu chỉ nhìn return statement:

~~~ts
interface PaymentCaptureUseCase {
  capture(orderId: string): Promise<void>;
}

interface IdempotencyStore {
  executeOnce(
    key: string,
    operation: () => Promise<void>
  ): Promise<void>;
}

class IdempotentCaptureDecorator implements PaymentCaptureUseCase {
  constructor(
    private readonly inner: PaymentCaptureUseCase,
    private readonly idempotency: IdempotencyStore
  ) {}

  capture(orderId: string): Promise<void> {
    return this.idempotency.executeOnce(
      "capture:" + orderId,
      () => this.inner.capture(orderId)
    );
  }
}
~~~

Đây là **mã mô tả trách nhiệm**, không phải một hệ thống thanh toán hoàn chỉnh. **executeOnce** cần được triển khai bằng cơ chế bền vững và có hợp đồng rõ về lỗi, giao dịch, kết quả và khóa; nếu dùng lock bộ nhớ thì không đủ cho nhiều process. Nhưng decorator này **không chỉ chuyển tiếp**: nó yêu cầu idempotency để tránh một ý định capture có nhiều hiệu ứng.

### 11.1. Audit và logging khác nhau thế nào?

Một wrapper chỉ ghi debug log có thể không đáng tồn tại nếu logging đã có ở hạ tầng. Ngược lại, **audit trail bắt buộc** cho quyền truy cập dữ liệu hoặc thanh toán có thể là một **trách nhiệm vận hành/pháp lý**. Xóa wrapper audit để giảm call depth là thay đổi chức năng đáng kể.

### 11.2. Transaction boundary có thể nằm ngoài code body

Một method có annotation/decorator giao dịch thường trông giống chuyển tiếp, nhưng framework **mở và commit/rollback transaction** khi lời gọi đi qua proxy đó. Gọi thẳng implementation có thể làm mất transaction; thay đổi này phải được test ở tầng integration, không chỉ unit test mock.

### 11.3. Cache cũng có hợp đồng

Một cache wrapper có thể xử lý **TTL, invalidation, stampede prevention và consistency**. Nếu loại nó, chi phí đọc tăng hoặc dữ liệu đổi hành vi. Ngược lại, một cache không có consumer, không giảm tải đáng kể và tạo rủi ro stale read có thể cần được đơn giản hóa theo ngữ cảnh. Đừng xóa hoặc giữ dựa vào số method.

## 12. Middle Man khác gì Feature Envy, Lazy Class và Message Chains?

| Khái niệm | Trọng tâm | Câu hỏi phân biệt |
| --- | --- | --- |
| **Middle Man** | Lớp chủ yếu chuyển lời gọi sang nơi khác, ít giá trị riêng | “Nếu gọi thẳng phía sau thì mất trách nhiệm gì?” |
| **Lazy Class** | Lớp không mang đủ giá trị so với chi phí tồn tại | “Nó có vai trò đáng tách không, dù không ủy quyền?” |
| **Feature Envy** | Một method quan tâm dữ liệu của lớp khác nhiều hơn của mình | “Hành vi thuộc đối tượng hay policy nào?” |
| **Message Chains** | Caller điều hướng qua nhiều object để tới dữ liệu/hành vi | “Có đang dựa vào cấu trúc nội bộ của chuỗi không?” |
| **Inappropriate Intimacy** | Hai thành phần biết quá nhiều về chi tiết của nhau | “Có rò rỉ representation và quyền cập nhật?” |
| **Speculative Generality** | Dựng điểm mở rộng cho biến thể chưa có căn cứ | “Lớp này tồn tại để đáp ứng nhu cầu thực hay tương lai đoán trước?” |

Các smell có thể chồng lấp. **OrderFacade** chỉ forward thường là Middle Man và có thể đồng thời là Lazy Class. Nhưng một **AuthorizedOrderReader** dù chỉ có hai method vẫn có hợp đồng bảo mật thật; không nên dán nhãn chỉ vì nó đơn giản.

### 12.1. Xóa middle man có thể tạo Inappropriate Intimacy

Nếu một wrapper đang cung cấp **order.canShip()** có nghĩa, nhưng sau khi bỏ nó, caller phải đọc **order.payment.status**, **order.fulfillment.phase** và tự ghép điều kiện, refactoring đã **làm lộ chi tiết và phân tán trách nhiệm**. Có thể cần Move Method về Order, không phải xóa hoàn toàn điểm truy cập có nghĩa.

### 12.2. Xóa middle man có thể tạo Feature Envy

Nếu controller bắt đầu tự duyệt danh sách OrderLine và tính subtotal chỉ để tránh **CartService**, ta đã đưa một quy tắc miền ra tầng giao tiếp. Hãy xác định chủ sở hữu quy tắc rồi chuyển đúng nơi, thay vì coi caller đầu đường gọi là nơi chứa mọi logic.

## 13. Chọn kỹ thuật refactoring phù hợp

### 13.1. Remove Middle Man

Cho caller gọi trực tiếp collaborator đang thực hiện hành vi, khi wrapper không thêm giá trị và không có consumer/hợp đồng cần giữ. Ví dụ bỏ **OrderLookupFacade** và **OrderLookupService** trong phạm vi minh họa.

### 13.2. Inline Class

Nếu một class gần như không có trách nhiệm ngoài chuyển tiếp hoặc giữ vài field hoàn toàn thuộc class khác, có thể chuyển các method/field hợp lý về nơi đang có trách nhiệm rồi bỏ class. Không áp dụng nếu class là **DTO, port, adapter hoặc boundary có vai trò riêng**.

### 13.3. Inline Function

Nếu một helper chỉ gọi một helper khác và tên của nó không mang thêm ngữ nghĩa, có thể thay các caller bằng lời gọi trực tiếp. Nhưng helper có thể là **public API**, guard bảo mật hoặc tên miền giúp mô tả mục đích; hãy kiểm tra trước.

### 13.4. Move Method/Move Function

Đôi khi wrapper tồn tại vì hành vi bị đặt sai chỗ. Thay vì chỉ xóa lớp, cần chuyển đoạn quyết định về chủ sở hữu phù hợp. Ví dụ quy tắc **Cart subtotal** thuộc Cart hoặc policy có trách nhiệm, còn kết nối DB vẫn ở repository.

### 13.5. Collapse Hierarchy

Nếu một abstract class với một subclass chỉ forward **super.method()**, không có extension point có giá trị, có thể xem xét gộp phân cấp. Nhưng framework, DI proxy và public subclassing contract có thể yêu cầu giữ.

### 13.6. Giữ facade nhưng đặt tên theo giá trị thật

Nếu facade gắn transaction, audit hoặc bảo mật, có thể đặt tên **AuthorizedOrderReader**, **TransactionalCheckout** hoặc **PaymentSdkAdapter** để trách nhiệm rõ hơn. “Middle man” có thể là một **nhận định sai do tên quá chung**, không phải cấu trúc thừa.

## 14. Bảo toàn hành vi khi rút ngắn đường gọi

Một tầng chuyển tiếp có thể vô tình hoặc chủ ý thay đổi nhiều thứ:

- **Input:** chuẩn hóa ID, bổ sung tenantId, kiểm tra required fields.
- **Output:** map DTO, sort, lọc field nhạy cảm hoặc đổi null thành lỗi.
- **Errors:** bắt exception, ánh xạ lỗi hệ thống hoặc thực hiện retry.
- **Ordering:** xác thực trước khi đọc, log trước khi commit, cập nhật trước khi publish.
- **Side effects:** audit, metrics, cache, rate limit, event/outbox.
- **Concurrency:** transaction, lock, version hoặc idempotency.
- **Lifecycle:** khởi tạo client, gắn request context, giải phóng resource.
- **Contract:** public package export, REST response, method signature, default params.

Nếu một lớp trước đây làm bất kỳ việc nào trong danh sách, việc xóa nó **không còn là Remove Middle Man thuần túy** nếu trách nhiệm ấy bị mất. Cần hoặc **giữ lớp**, hoặc **chuyển chính xác trách nhiệm đến nơi phù hợp** và test.

### 14.1. Promise và lỗi không hoàn toàn là “chi tiết không quan trọng”

Một method **return inner.execute()** thường bảo toàn Promise rejection, nhưng **async/await** có thể thay đổi stack trace và nơi xử lý lỗi; một wrapper có **try/catch/finally** còn thay đổi lỗi hoặc dọn tài nguyên. Không nên xóa chỉ nhìn dòng return khi method có cleanup, timeout hoặc context propagation qua async local storage.

### 14.2. Số lần gọi là hành vi quan sát được trong một số hợp đồng

Nếu adapter hứa chỉ gửi một lệnh thanh toán cho cùng requestId, bỏ một lớp dedup có thể tăng số lần gọi nhà cung cấp dù phản hồi HTTP vẫn giống. Khi đó **test chỉ so sánh JSON không đủ**; phải kiểm tra side effect, idempotency và persistence.

## 15. API công khai và migration không phá consumer

Giả sử **OrderLookupFacade** được export từ một SDK nội bộ và nhiều module chưa thể nâng cấp cùng lúc. Ngay cả khi implementation hiện tại chỉ forward, việc xóa ngay là breaking change.

Một kế hoạch thường an toàn:

1. Đưa các caller nội bộ mới sang **OrderSummaryReader** hoặc use case mới.
2. Giữ **facade tương thích** trong một giai đoạn nếu public contract yêu cầu.
3. Đánh dấu deprecation và ghi rõ hướng chuyển.
4. Dùng contract test đảm bảo facade cũ vẫn trả đúng dữ liệu/lỗi.
5. Theo dõi consumer thực; bỏ facade tại phiên bản và thời điểm cho phép.

~~~ts
/** @deprecated Caller mới nên sử dụng OrderSummaryReader phù hợp. */
class LegacyOrderLookupFacade {
  constructor(private readonly reader: OrderSummaryReader) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.reader.findById(id);
  }
}
~~~

Trong trường hợp này, **chuyển tiếp có chủ đích để bảo vệ compatibility** là giá trị thật. Không nên vội gọi đó là code smell phải xóa; thay vào đó, đặt **kế hoạch kết thúc hoặc trách nhiệm duy trì** cho API cũ.

### 15.1. Khi nào lớp tương thích có thể sống lâu?

Nếu một package đã cam kết hỗ trợ API cũ nhiều năm, lớp chuyển tiếp có thể tồn tại lâu như một ranh giới. Nó có chi phí bảo trì nhưng chi phí ấy được trả để giữ hợp đồng khách hàng. Chỉ có thể đánh giá giá trị của nó khi tính cả **nghĩa vụ tương thích**.

## 16. Test có mục tiêu trước/sau refactoring

### 16.1. Test kết quả nghiệp vụ

Dùng cùng dữ liệu và kỳ vọng cho old/new, như phần 7. Với API thật, kiểm chứng cả **status code, schema JSON, header quan trọng và lỗi**.

### 16.2. Test thứ tự, quyền và thiếu dữ liệu

Test **authorization trước read**, không rò rỉ khi từ chối, not found không bị biến thành forbidden ngoài chính sách, và lỗi hạ tầng được xử lý theo hợp đồng. Nếu có nhiều entry point, kiểm tra chúng không bypass security.

### 16.3. Test tác dụng phụ và transaction

Nếu đang bỏ một decorator transaction, phải chạy integration test với DB thật để xác nhận rollback khi lỗi. Nếu đang bỏ wrapper idempotency, chạy test retry sau timeout. Nếu bỏ cache, kiểm tra latency, tải và freshness.

### 16.4. Test cấu hình khởi tạo

Nếu ứng dụng dùng DI container, cần kiểm tra **binding, scope, proxy, startup** sau khi xóa lớp. Unit test chỉ khởi tạo class trực tiếp có thể không phát hiện một binding bị thiếu trong runtime.

### 16.5. Test compatibility

Nếu phải giữ adapter API cũ, viết contract test cho cả method cũ và mới. Chỉ gỡ export sau khi policy versioning cho phép, không dùng build xanh của một module để suy rằng mọi consumer bên ngoài đều an toàn.

### 16.6. Test hiệu năng theo dấu vết thực

Một hàm forward nội bộ thường có chi phí CPU rất nhỏ; lợi ích chính khi bỏ có thể là **công đọc hiểu**. Nhưng nếu mỗi “middle man” tương ứng một hop mạng, RPC hoặc serialization thật, rút ngắn đường gọi có thể giảm latency và điểm lỗi. Cần đo **p95/p99, tỉ lệ timeout, số RPC và tracing**, không cộng số method tĩnh rồi suy ra tốc độ.

## 17. Quy trình refactoring từng bước

### Bước 1. Chọn một luồng thay đổi cụ thể

Ví dụ: “Đổi cách đọc OrderSummary làm người sửa phải lần qua hai class chỉ forward”. Ghi lại đường gọi và triệu chứng: số nơi phải mở, wiring cần sửa, test cần mock.

### Bước 2. Gắn nhãn chức năng ở từng chặng

Với mỗi lớp, ghi: validation, authorization, mapping, domain rule, transaction, caching, adapter, public contract hay **chỉ ủy quyền**. Đừng bỏ tầng chưa hiểu tác dụng.

### Bước 3. Tìm các consumer ngoài đường chính

Kiểm tra module khác, batch job, plugin/reflection, DI config, monitoring/tracing, subclass và API public. Một lớp nhìn dư thừa ở controller có thể là điểm vào chung của hệ thống.

### Bước 4. Ghi hành vi bằng test/trace

Trước khi sửa, test input/output, lỗi, thứ tự gọi và side effect. Ghi nhận transaction hoặc security decorator nếu có. Tách bugfix khỏi công việc rút ngắn đường đi nếu có thể.

### Bước 5. Chọn hợp đồng đích còn có giá trị

Trong ví dụ, đó là **OrderSummaryReader**. Không cho controller phụ thuộc vào chi tiết SQL/Map chỉ để xóa thêm một lớp.

### Bước 6. Chuyển một caller, xác minh rồi chuyển tiếp

Thay constructor/call site, cập nhật DI và test. Tránh sửa một lần toàn bộ hệ thống khi không có test integration đủ tốt. Chuyển các consumer còn lại theo cùng hợp đồng.

### Bước 7. Xóa lớp thừa khi không còn consumer

Khi đã kiểm tra tất cả tham chiếu và API compatibility, bỏ wrapper, binding, import, test chỉ xác nhận forward và cấu hình không còn dùng. Không xóa những test bảo vệ hợp đồng trước đó.

### Bước 8. So sánh khả năng sửa đổi

Người bảo trì giờ có nhận ra **nơi kiểm tra quyền, nơi đọc dữ liệu và nơi mapping** ngay từ call graph không? Có ít phụ thuộc và tên trùng hơn không? Kết quả và lỗi có giữ đúng không? Nếu rút ngắn làm mất boundary, hãy cân nhắc phục hồi một tầng có ý nghĩa.

## 18. Chi phí điều hướng: những gì có thể quan sát

| Dấu hiệu | Câu hỏi giúp trả lời | Giới hạn |
| --- | --- | --- |
| Độ sâu call chain | Có bao nhiêu chặng phải theo để tìm nơi xử lý thật? | Nhiều tầng có thể là các ranh giới có giá trị |
| Tỉ lệ method chỉ forward | Class có quyền quyết định/hợp đồng riêng không? | Một method ngắn vẫn có thể gắn interceptor |
| Số binding DI | Startup/test cần wiring nhiều lớp chuyển tiếp không? | DI có thể quản lý scope và decorator thật |
| Số file sửa khi đổi chữ ký | Một thay đổi nhỏ có lan qua wrapper rỗng không? | Public contract có thể cần cập nhật hợp lệ |
| Thời gian tìm nơi thực thi | Người mới có mất công mở nhiều file để tìm logic? | Tùy công cụ IDE và kinh nghiệm |
| Số mock cho một use case | Có mock nhiều lớp chỉ forward không? | Một số mock ranh giới là cần thiết |
| Dependency/fan-out của caller sau xóa | Có giảm chi phí hay làm caller biết nhiều nội bộ hơn? | Số lượng phụ thuộc không nói hết chất lượng |
| Thay đổi p95/p99 và RPC count | Có hop network dư gây latency không? | Biến động theo tải, cache và môi trường |
| Lỗi hồi quy và review comments | Refactoring có làm dễ bảo trì hơn không? | Cần so sánh các thay đổi tương đương |

Không có ngưỡng phổ quát như **“trên hai lần forward là smell”**, **“một implementation thì bỏ interface”**, **“method dưới ba dòng là thừa”**. Chỉ số giúp chọn điểm điều tra; quyết định cuối cùng dựa trên **hợp đồng và trách nhiệm thực**.

### 18.1. Chi phí điều hướng khác chi phí runtime

Đi qua nhiều method trong **cùng một process** thường không phải điểm nghẽn hiệu năng lớn so với network/DB, và compiler/runtime có thể tối ưu một số lời gọi. Tuy nhiên, mỗi tầng vẫn có **chi phí nhận thức, DI, test và bảo trì**. Ngược lại, một API gateway thực sự tạo hop mạng có thể ảnh hưởng đáng kể tới timeout và độ trễ; cần kiểm chứng bằng trace.

## 19. Liên hệ với năm code smell cốt lõi

| Code smell | Middle Man có thể liên quan ra sao? | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhóm tách Long Method thành nhiều helper chỉ chuyển tiếp rồi luồng bị phân mảnh | Helper có tên/hợp đồng rõ hay chỉ tăng số bước điều hướng? |
| **Large Class** | Một manager ôm nhiều facade chuyển tiếp không cùng lý do thay đổi | Có thể thu hẹp interface và bỏ những delegation không giá trị không? |
| **Duplicate Code** | Nhiều wrapper lặp cùng method signature và mapping vô nghĩa | Có thực sự cùng một quy tắc hay là hợp đồng khác nhau cần giữ? |
| **Feature Envy** | Wrapper cố đọc dữ liệu của entity rồi gọi tiếp một service khác | Hành vi đang ở sai chủ sở hữu hay chỉ là adapter hợp lý? |
| **Shotgun Surgery** | Đổi một contract phải cập nhật nhiều tầng forward song song | Những tầng nào chỉ tái phát cùng thay đổi mà không thêm trách nhiệm? |

**Middle Man** có thể là hậu quả của **Speculative Generality** (“dựng Facade/Manager vì biết đâu tương lai cần”) hoặc của việc tách lớp cơ học để “đúng kiến trúc”. Nhưng không phải mọi layer thuần điều phối đều sai; mỗi ranh giới phải được đánh giá theo trách nhiệm và khả năng thay đổi.

### 19.1. Cẩn trọng với Inappropriate Intimacy

Nếu bỏ facade nhưng làm controller trực tiếp chỉnh **order.status** hoặc dùng **repository.internalRows**, ta vừa giảm call depth vừa tăng phụ thuộc chi tiết nội bộ. Refactoring cần giữ những **hợp đồng có ý nghĩa** và bảo vệ bất biến.

### 19.2. Không dùng DRY để xóa các hợp đồng khác nhau

Hai wrapper có method cùng tên **get(id)** nhưng một cái áp quy tắc quyền theo tenant, cái khác trả projection public được cache, chưa chắc trùng trách nhiệm. Gộp hoặc inline vì cùng cú pháp có thể làm sai policy. **Trùng code về hình thức không đồng nghĩa trùng ngữ nghĩa**.

## 20. Những sai lầm thường gặp

**“Một class chỉ có một method là Middle Man.”** Không nhất thiết. Adapter, policy hoặc interface với một hành vi cốt lõi có thể là ranh giới quan trọng.

**“Controller mỏng là code smell.”** Không tự động. Controller có thể chủ ý chỉ nhận request, xác thực đầu vào, chuyển use case và ánh xạ response. Ranh giới HTTP vẫn có giá trị.

**“Chỉ cần xóa class trung gian là tăng tốc rõ rệt.”** Chưa chắc. Lời gọi nội bộ thường rẻ; lợi ích hay thấy là bớt công điều hướng. Đối với hop mạng, cần đo.

**“Một tầng forward không có logic trong thân method thì không có tác dụng phụ.”** Có thể sai vì middleware, decorator, interceptor, transaction hoặc tracing được gắn từ bên ngoài.

**“Giữ mọi facade để tương lai dễ mở rộng.”** Không nhất thiết. Một interface/lớp chưa có nhu cầu và không bảo vệ hợp đồng thật có thể tạo Speculative Generality.

**“Xóa adapter và gọi thẳng SDK sẽ giảm coupling.”** Thường ngược lại nếu domain/application bắt đầu biết kiểu lỗi, payload và lifecycle của nhà cung cấp.

**“Một interface chỉ có một implementation phải bị loại.”** Không có quy tắc ấy. Một port đơn nhất vẫn có thể cách ly persistence hoặc cổng thanh toán.

**“Nếu bỏ cache wrapper thì hệ thống vẫn trả cùng dữ liệu nên tương đương.”** Không hẳn. TTL, freshness, tải lên database, timeout và chính sách lỗi có thể thay đổi.

**“Method chuyển tiếp đang là API public thì cứ đổi hết consumer trong repo là xong.”** Có thể còn consumer ngoài repo; phải có kế hoạch deprecation/versioning.

**“Tránh middle man nghĩa là caller phải biết implementation.”** Không. Caller nên gọi **đúng chủ sở hữu và đúng hợp đồng**, không mặc định chạm thẳng field, SQL, Map hay SDK.

## 21. Bài tập tình huống và gợi ý lời giải

### Bài 1. Hai lớp ủy quyền có cần giữ?

~~~ts
class ProductFacade {
  constructor(private readonly service: ProductService) {}

  list() {
    return this.service.list();
  }
}
~~~

**Gợi ý:** Chưa thể kết luận chỉ từ đoạn này. Nếu ProductFacade là lớp nội bộ, không có interceptor, policy hoặc consumer riêng, đây là ứng viên Remove Middle Man. Nếu được export làm API ổn định hoặc giữ bảo mật, nó có trách nhiệm thật. Hãy kiểm tra nơi khởi tạo và cách dùng trước.

### Bài 2. Thin controller có nên xóa?

Controller nhận request, kiểm tra quyền, gọi use case và chuyển kết quả sang JSON; tổng cộng chỉ khoảng mười dòng.

**Gợi ý:** Không nên xóa chỉ vì ngắn. HTTP, authorization và serialization là các ranh giới có nghĩa. Có thể vẫn giữ controller mỏng trong khi xóa hai lớp relay nội bộ không đem lại giá trị.

### Bài 3. Facade có transaction ẩn

Một method **execute()** chỉ trả **inner.execute()**, nhưng DI container cấu hình transaction interceptor trên facade.

**Gợi ý:** Nếu chuyển caller gọi thẳng inner, transaction có thể mất. Xác minh interceptor và kiểm thử rollback với database trước. Có thể giữ facade và đổi tên theo trách nhiệm, hoặc chuyển transaction boundary đến nơi phù hợp.

### Bài 4. Adapter thanh toán một method

**PaymentSdkAdapter.capture()** chỉ gọi SDK rồi đổi tên **transactionCode** thành **providerReference**. Nhóm muốn xóa class để giảm số file.

**Gợi ý:** Adapter đang bảo vệ hợp đồng và hướng phụ thuộc. Xóa có thể khiến domain/application biết kiểu dữ liệu và lỗi của nhà cung cấp. Số dòng ít không phủ nhận giá trị của anti-corruption boundary.

### Bài 5. Một facade chỉ tồn tại “để dành”

Ứng dụng chỉ có một định dạng xuất CSV, nhưng nhóm đã dựng **ExporterFacade → ExportManager → ExportFactory → CsvExporter**; các lớp đầu chỉ forward và chưa có plugin/format khác.

**Gợi ý:** Có dấu hiệu Middle Man kết hợp Speculative Generality. Xác minh hợp đồng và consumer, rồi cân nhắc gọi thẳng hàm hoặc class xuất CSV có trách nhiệm. Đừng xóa validation/encoding/escaping cần thiết, cũng đừng giả định sớm sẽ có PDF.

### Bài 6. Cắt một tầng làm mất quyền

Nhóm xóa **AuthorizedOrderReader** vì thấy method cuối chỉ gọi reader. Sau đó batch job mới gọi repository trực tiếp và lộ đơn hàng của tenant khác.

**Gợi ý:** Đây là refactoring sai vì đã bỏ security boundary. Cần tập trung quyền truy cập ở nơi không thể bypass hoặc dùng scoped query phù hợp, test cả entry point ngoài HTTP. Không nên chỉ thêm lại tên class mà bỏ trống cơ chế quyền.

### Bài 7. Lớp tương thích được xuất ra SDK

**LegacyOrderFacade** chỉ gọi reader mới, nhưng nhiều khách hàng dùng phiên bản SDK cũ và contract còn được hỗ trợ.

**Gợi ý:** Lớp chuyển tiếp có giá trị compatibility. Có thể deprecate và kiểm tra consumer theo kế hoạch, nhưng xóa ngay là breaking change. Công bỏ lớp phải được cân nhắc với nghĩa vụ hỗ trợ.

### Bài 8. Một manager lớn với nhiều method forward

**AppManager** có 30 method chuyển tiếp cho Catalog, Order, Payment, Customer; mỗi chức năng có chủ sở hữu riêng và manager không phối hợp quy trình nào.

**Gợi ý:** Có thể là Large Class lẫn Middle Man. Cần đánh giá có public facade/permission chung không. Nếu không, chuyển caller tới những hợp đồng phù hợp, tránh một điểm trung tâm chỉ để điều hướng và tránh làm caller phụ thuộc chi tiết nội bộ.

### Bài 9. Giảm một RPC hop

Một yêu cầu phải gọi hai gateway khác nhau trước khi đến service đọc; một gateway chỉ chuyển tiếp HTTP không auth, cache, rate limit hay routing cần thiết.

**Gợi ý:** Có thể giảm hop mạng để bớt latency và điểm lỗi. Nhưng cần kiểm tra DNS, TLS, service discovery, observability, load balancing, contract và failover. Đo trace thực trước/sau; không dựa vào số class trong code.

### Bài 10. Xóa wrapper nhưng số test giảm mạnh

Trước refactoring, nhóm có 40 test chỉ khẳng định **Facade.findById(id)** gọi **Service.findById(id)**, nhưng ít test authorization hoặc not found.

**Gợi ý:** Có thể bỏ test chỉ khóa delegation sau khi xóa lớp. Tuy nhiên cần **bổ sung/giữ test hành vi**, bảo mật, response và failure modes. “Ít test hơn” không phải thành công nếu mức bảo vệ hợp đồng giảm.

## 22. Checklist review trước khi loại bỏ tầng trung gian

1. **Đường gọi thực sự là gì?** Có thể vẽ từ entry point đến nơi xử lý thật không?
2. **Tầng này thêm giá trị gì?** Validation, policy, transaction, audit, cache, mapping, adapter hoặc public contract?
3. **Hành vi nào có thể bị ẩn ngoài thân method?** Decorator, DI proxy, interceptor, middleware, instrumentation?
4. **Nếu xóa, caller sẽ phụ thuộc vào gì?** Hợp đồng có ý nghĩa hay representation, SDK và SQL?
5. **Có consumer nào ngoài repo/module không?** Cần versioning hoặc facade tương thích?
6. **Thứ tự lỗi và tác dụng phụ có đổi không?** Authorization, not found, retry, audit, idempotency?
7. **Nguồn dữ liệu và concurrency** có được bảo vệ đúng không?
8. **Có nên Move một phần logic trước khi Inline?** Không để policy bị chuyển sai tầng.
9. **Test nào chứng minh kết quả và side effect trước/sau?** Unit, contract, DI và integration?
10. **Chi phí điều hướng đã giảm thật chưa?** Người bảo trì có biết ngay nơi sửa và không mất ranh giới quan trọng?

Nếu không tìm thấy trách nhiệm hoặc hợp đồng có giá trị, và test cho thấy thay thế trực tiếp không đổi hành vi, **Remove Middle Man** có thể làm thiết kế đơn giản hơn. Nếu có ranh giới thật, **giữ nó và đặt tên đúng trách nhiệm** có thể tốt hơn xóa.

## 23. Tổng kết

**Middle Man là dấu hiệu một lớp hoặc hàm chủ yếu chuyển tiếp cho nơi khác nhưng không tạo đủ giá trị để biện minh cho một tầng điều hướng mới.** Khi một luồng **Controller → Facade → Service → Reader** có hai lớp chỉ chuyển nguyên tham số và kết quả, bỏ các lớp ấy có thể giảm phụ thuộc, wiring và công đọc hiểu. Nhưng xóa theo số method, độ dài thân hàm hoặc số lớp là cách làm thiếu căn cứ.

Hãy kiểm tra **hợp đồng, quyền truy cập, adapter, transaction, cache, audit, consumer và hành vi runtime** trước khi thay đổi. Dùng **Remove Middle Man, Inline Class/Function hoặc Move Method** khi đúng trách nhiệm; giữ facade/port/decorator khi nó bảo vệ một ranh giới thực. Test phải xác minh **kết quả, lỗi, thứ tự và tác dụng phụ**, không chỉ rằng code đã ít lớp hơn.

Mục tiêu là **đường đi đủ ngắn để nhận ra ai làm việc gì, nhưng vẫn có những ranh giới cần thiết để bảo vệ bất biến, bảo mật và khả năng thay đổi độc lập**. Một thiết kế dễ bảo trì không phải thiết kế không có trung gian, mà là thiết kế **mỗi trung gian còn tồn tại đều giải thích được giá trị của mình**.
