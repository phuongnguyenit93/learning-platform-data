# Đơn giản hóa thiết kế bị lạm dụng interface và lớp trung gian

Một nhóm phát triển nhận nhiệm vụ bổ sung màn hình xem tóm tắt đơn hàng. Khi lần theo một request, họ thấy controller gọi OrderFacade, facade gọi OrderApplicationService, service gọi IOrderReader, implementation IOrderReader lại gọi OrderReadAdapter, adapter gọi SqlOrderGateway, rồi gateway mới truy vấn database. Hầu hết các lớp chỉ chuyển tiếp tham số và kết quả. Mỗi class có một interface riêng, nhưng nhiều interface chỉ có đúng một implementation và không bảo vệ một hợp đồng có ý nghĩa.

Kiến trúc ban đầu được tạo ra với ý định tốt: tách trách nhiệm, dễ mock và chuẩn bị thay database trong tương lai. Sau một thời gian, nhóm nhận thấy thêm một trường dữ liệu đơn hàng phải sửa nhiều file, người mới khó lần theo luồng, test cần dựng nhiều mock, còn việc đổi schema vẫn tác động đến các lớp application vì kiểu dữ liệu persistence đã rò qua interface.

**Đơn giản hóa thiết kế bị lạm dụng interface và lớp trung gian** là tình huống cần đánh giá từng abstraction theo giá trị thực tế, sau đó loại bỏ indirection chỉ chuyển tiếp trong khi vẫn giữ các ranh giới có trách nhiệm rõ. Mục tiêu không phải giảm số class bằng mọi giá. Mục tiêu là làm cho luồng cộng tác dễ đọc, dependency đi đúng hướng, hợp đồng phản ánh capability thực và thay đổi implementation được cô lập tại nơi phù hợp.

Bài này sử dụng một tình huống thiết kế để thực hành cách đọc dependency graph, nhận diện lớp trung gian rỗng, quyết định giữ hay gộp interface, refactor an toàn và đo kết quả. Đây là một phần của thiết kế liên kết lỏng: giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng.

## 1. Tình huống: một request đi qua quá nhiều lớp

Một sản phẩm có chức năng hiển thị tóm tắt đơn hàng. Request cần lấy mã đơn, khách hàng, tổng tiền, trạng thái và thời điểm tạo. Hệ thống hiện có cấu trúc:

~~~text
HTTP Controller
      |
      v
OrderSummaryFacade
      |
      v
OrderApplicationService
      |
      v
IOrderReader
      |
      v
SqlOrderReadAdapter
      |
      v
SqlOrderGateway
      |
      v
Database
~~~

Khi xem code, nhóm nhận thấy:
- Controller chỉ gọi facade rồi chuyển kết quả thành HTTP response.
- Facade chỉ gọi application service với cùng tham số.
- Application service chỉ gọi IOrderReader.
- SqlOrderReadAdapter chỉ gọi SqlOrderGateway và đổi tên method.
- SqlOrderGateway chỉ thực hiện một câu query.
- Mỗi class có một interface riêng, nhưng phần lớn interface có một implementation duy nhất.
- Các kiểu OrderRow, SqlResult và DatabaseRecord xuất hiện trong interface mà application đang sử dụng.

Chuỗi có nhiều lớp nhưng trách nhiệm chưa được phân chia tương ứng. Một lớp trung gian chỉ tạo thêm một bước điều hướng nếu nó không bảo vệ policy, ownership, protocol, transaction hoặc một ranh giới thay đổi thật.

### Một ví dụ về các lớp chỉ chuyển tiếp

~~~ts
interface IOrderReader {
  getSummary(orderId: string): Promise<OrderSummary>;
}

class SqlOrderReadAdapter implements IOrderReader {
  constructor(private readonly gateway: SqlOrderGateway) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.gateway.getSummary(orderId);
  }
}

class OrderApplicationService {
  constructor(private readonly reader: IOrderReader) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.reader.getSummary(orderId);
  }
}

class OrderSummaryFacade {
  constructor(private readonly service: OrderApplicationService) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.service.getSummary(orderId);
  }
}
~~~

Các lớp trên không thêm quyết định hoặc semantics mới. Chúng nhận một tham số, gọi đúng một method khác với tham số tương tự và trả kết quả nguyên vẹn. Nếu không có yêu cầu framework hoặc boundary cụ thể, có thể bỏ các lớp chuyển tiếp và để controller gọi use case phù hợp.

Tuy nhiên, không nên kết luận rằng mọi facade, adapter hoặc interface một implementation đều thừa. Controller vẫn có thể chịu trách nhiệm chuyển HTTP request thành input của use case. Adapter SQL vẫn có thể là boundary cần thiết để cô lập persistence. Điều cần đánh giá là lớp đó đang bảo vệ điều gì.

## 2. Vì sao lạm dụng abstraction làm tăng chi phí?

Một abstraction hữu ích giảm kiến thức mà consumer phải biết. Một abstraction không có trách nhiệm mới buộc người đọc lần theo thêm tên gọi mà không giảm phụ thuộc thực tế.

Các chi phí thường xuất hiện:

| Chi phí | Biểu hiện trong tình huống |
|---|---|
| Điều hướng | Phải mở nhiều file để theo một lời gọi đơn giản |
| Thay đổi lan truyền | Một đổi tên method cần sửa interface, facade, service và adapter |
| Test setup | Phải tạo nhiều mock cho các lớp chỉ chuyển tiếp |
| Hợp đồng giả | Interface mô tả API của implementation thay vì nhu cầu consumer |
| Kiểu dữ liệu rò rỉ | Application biết SqlResult hoặc DatabaseRecord |
| Ownership mơ hồ | Không rõ lớp nào sở hữu quy tắc hoặc quyết định |
| Khó debug | Stack trace dài nhưng không có thêm ngữ cảnh |
| Khó tiến hóa | Mỗi abstraction trở thành một điểm cần giữ tương thích |

Thêm một interface có thể làm source dependency trông trừu tượng hơn nhưng không thay đổi coupling về dữ liệu hoặc semantics. Nếu application vẫn phụ thuộc SQL row, việc đổi schema vẫn lan lên application dù giữa chúng có interface.

Một thiết kế có ít lớp hơn cũng có thể coupling chặt nếu use case truy cập trực tiếp SDK, database hoặc shared mutable state. Vì vậy cần đo chất lượng boundary, không chỉ đếm file.

## 3. Dấu hiệu nhận diện lớp trung gian không tạo giá trị

Hãy kiểm tra một lớp theo các dấu hiệu sau:

- Method của lớp chỉ gọi một method ở collaborator và trả kết quả nguyên vẹn.
- Không có validation, policy, mapping có ý nghĩa, transaction hoặc error translation.
- Tên interface gần như trùng với tên implementation và phản ánh cấu trúc class thay vì capability.
- Interface chỉ tồn tại để container có thể inject một class.
- Không có consumer nào cần hợp đồng độc lập với implementation.
- Mọi thay đổi đều phải sửa cả interface lẫn implementation dù behavior không đổi.
- Lớp không sở hữu state, invariant hoặc lifecycle.
- Lớp chỉ đổi tên tham số hoặc đóng gói một lời gọi thành một method khác.
- Test cho lớp chỉ xác nhận collaborator được gọi với cùng tham số, không bảo vệ behavior riêng.

Một method một dòng không tự động là thừa. Ví dụ, adapter một dòng có thể là seam cần thiết để bảo vệ domain khỏi SDK. Một facade chỉ forward có thể là điểm tương thích trong quá trình migration. Dấu hiệu cần xem xét là lớp không có lý do tồn tại lâu dài hoặc lý do chuyển tiếp đã kết thúc.

### Câu hỏi review cho từng lớp

1. Nếu xóa lớp này, consumer nào phải biết thêm chi tiết mà hiện tại nó không cần biết?
2. Lớp này có quyết định, invariant, policy hoặc mapping nào thuộc trách nhiệm riêng không?
3. Nó có bảo vệ một dependency bên ngoài hoặc một ownership boundary không?
4. Có nhiều consumer cần cùng contract này không?
5. Có yêu cầu framework hoặc protocol buộc phải giữ lớp không?
6. Nếu implementation đổi, lớp này giúp cô lập thay đổi ở đâu?
7. Nếu giữ lớp, chi phí điều hướng và test setup có được bù bằng lợi ích cụ thể không?

Nếu không có câu trả lời cụ thể, lớp đó có thể chỉ là indirection.

## 4. Phân biệt interface có giá trị với interface theo thói quen

Một interface đáng giữ khi nó mô tả một hợp đồng có ý nghĩa đối với consumer. Nó không nhất thiết phải có nhiều implementation ngay hôm nay.

### Interface có giá trị

~~~ts
type OrderSummary = Readonly<{
  orderId: string;
  customerName: string;
  totalMinor: number;
  currency: string;
  status: "pending" | "paid" | "cancelled";
}>;

interface OrderSummaryQuery {
  get(orderId: string): Promise<OrderSummary | null>;
}
~~~

Contract này mô tả nhu cầu của consumer: lấy một OrderSummary theo ID. Nó không tiết lộ SQL table, ORM entity hoặc cách join dữ liệu. Một implementation SQL có thể thực hiện query; một implementation in-memory có thể dùng trong test; một implementation khác có thể đọc từ read model. Consumer không cần biết cách lấy dữ liệu.

### Interface chỉ lặp lại implementation

~~~ts
interface IOrderSummaryService {
  getSummary(orderId: string): Promise<OrderSummary>;
}

class OrderSummaryService implements IOrderSummaryService {
  getSummary(orderId: string): Promise<OrderSummary> {
    return this.repository.getSummary(orderId);
  }
}
~~~

Nếu interface chỉ được tạo theo thói quen cho mọi class, không bảo vệ dependency direction, không có contract riêng và không có consumer độc lập, nó có thể không đem lại lợi ích. Container DI có thể bind trực tiếp concrete class khi không cần abstraction.

### Không dùng số implementation làm tiêu chí duy nhất

Một port có một implementation vẫn có thể cần thiết nếu:
- Nó cô lập SDK hoặc database khỏi application/domain.
- Nó là contract giữa hai module có owner khác nhau.
- Nó tạo seam cho dependency không kiểm soát trong test.
- Nó giữ dependency direction đúng theo Dependency Inversion.
- Nó bảo vệ semantics ổn định trong khi implementation có vòng đời riêng.

Ngược lại, có ba implementation không tự chứng minh interface tốt. Nếu cả ba đều phải biết cùng một internal model hoặc thay đổi cùng nhau, abstraction có thể đang đặt sai.

## 5. Phân loại các lớp trong tình huống

Trước khi refactor, lập bảng trách nhiệm cho từng lớp:

| Thành phần | Câu hỏi | Quyết định ban đầu |
|---|---|---|
| HTTP Controller | Có chuyển protocol và validate input ở biên không? | Giữ nếu có mapping HTTP rõ |
| OrderSummaryFacade | Có phối hợp nhiều use case hoặc policy không? | Bỏ nếu chỉ forward |
| OrderApplicationService | Có điều phối use case hoặc áp dụng policy không? | Giữ nếu có behavior; nếu chỉ forward thì gộp |
| IOrderReader | Contract có phản ánh nhu cầu consumer và giấu SQL không? | Giữ, đổi tên/thu hẹp nếu cần |
| SqlOrderReadAdapter | Có cô lập SQL/ORM và map sang model ứng dụng không? | Giữ nếu là persistence boundary |
| SqlOrderGateway | Chỉ bọc một lời gọi không có trách nhiệm riêng? | Gộp vào adapter nếu không có reuse hoặc lifecycle riêng |
| Database driver | Dependency ngoài và implementation cụ thể | Giữ ở infrastructure |

Bảng này là giả thuyết cần xác minh bằng code và callers. Không xóa lớp chỉ vì tên có chữ Facade, Service, Adapter hoặc Gateway. Tên gọi không quyết định giá trị; trách nhiệm thực tế mới quyết định.

## 6. Thiết kế mục tiêu: giữ boundary, bỏ chuyển tiếp rỗng

Với use case đơn giản, kiến trúc có thể rút gọn thành:

~~~text
HTTP Controller
      |
      v
GetOrderSummary
      |
      v
OrderSummaryQuery (port)
      ^
      |
SqlOrderSummaryQuery (adapter)
      |
      v
Database
~~~

Controller chuyển request thành input và chuyển kết quả thành HTTP response. GetOrderSummary chứa use case nếu có policy hoặc kiểm soát quyền. Port mô tả capability đọc summary. Adapter thực hiện query và ánh xạ record sang kiểu dữ liệu application.

Nếu use case chỉ có một query và không có policy, controller có thể gọi một application query handler ngắn. Không cần tạo facade riêng chỉ để chuyển tiếp. Nếu framework cần controller gọi service class, chính service đó có thể là use case; không cần thêm một interface trùng lặp.

Mục tiêu không phải gom mọi thứ vào controller. Controller không nên biết SQL, tự áp dụng domain rule hoặc dựng SDK. Boundary persistence và boundary bên ngoài vẫn cần được bảo vệ.

## 7. Refactor code: trước và sau

### Trước: nhiều lớp cùng chuyển tiếp

~~~ts
interface IOrderReader {
  getSummary(orderId: string): Promise<OrderSummary | null>;
}

class SqlOrderGateway {
  constructor(private readonly db: SqlClient) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.db.queryOne(
      "SELECT order_id, customer_name, total_minor, currency, status FROM order_summary WHERE order_id = ?",
      [orderId]
    );
  }
}

class SqlOrderReadAdapter implements IOrderReader {
  constructor(private readonly gateway: SqlOrderGateway) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.gateway.getSummary(orderId);
  }
}

class OrderApplicationService {
  constructor(private readonly reader: IOrderReader) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.reader.getSummary(orderId);
  }
}

class OrderSummaryFacade {
  constructor(private readonly service: OrderApplicationService) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.service.getSummary(orderId);
  }
}
~~~

Ở đây SqlOrderGateway và SqlOrderReadAdapter có thể được gộp nếu gateway không có lifecycle, transaction, reuse hoặc trách nhiệm riêng. OrderSummaryFacade có thể bỏ nếu chỉ forward. OrderApplicationService có thể giữ nếu nó thực hiện use case, ví dụ kiểm tra quyền truy cập, ghi audit hoặc kết hợp nhiều nguồn dữ liệu.

### Sau: port nhỏ và adapter chịu trách nhiệm persistence

~~~ts
type OrderSummary = Readonly<{
  orderId: string;
  customerName: string;
  totalMinor: number;
  currency: string;
  status: "pending" | "paid" | "cancelled";
}>;

interface OrderSummaryQuery {
  get(orderId: string): Promise<OrderSummary | null>;
}

interface SqlClient {
  queryOne<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;
}

type OrderSummaryRow = {
  order_id: string;
  customer_name: string;
  total_minor: number;
  currency: string;
  status: string;
};

class SqlOrderSummaryQuery implements OrderSummaryQuery {
  constructor(private readonly db: SqlClient) {}

  async get(orderId: string): Promise<OrderSummary | null> {
    const row = await this.db.queryOne<OrderSummaryRow>(
      "SELECT order_id, customer_name, total_minor, currency, status FROM order_summary WHERE order_id = ?",
      [orderId]
    );

    if (!row) {
      return null;
    }

    return {
      orderId: row.order_id,
      customerName: row.customer_name,
      totalMinor: row.total_minor,
      currency: row.currency,
      status: mapOrderStatus(row.status)
    };
  }
}
~~~

Port không chứa OrderSummaryRow hoặc SqlClient. Adapter biết SQL và map kiểu dữ liệu persistence sang contract application. Khi cột database đổi, thay đổi tập trung ở adapter và migration liên quan.

Use case có thể giữ đơn giản:

~~~ts
class GetOrderSummary {
  constructor(private readonly summaries: OrderSummaryQuery) {}

  execute(orderId: string): Promise<OrderSummary | null> {
    return this.summaries.get(orderId);
  }
}
~~~

Nếu GetOrderSummary không có policy, mapping hoặc orchestration riêng và chỉ tồn tại để forward, có thể bỏ class này và để controller phụ thuộc trực tiếp vào OrderSummaryQuery. Quyết định phụ thuộc framework, quy ước application layer và trách nhiệm thực tế. Không nên giữ một lớp chỉ vì sơ đồ kiến trúc thường có đủ Controller, Service, Repository.

## 8. Ranh giới controller không phải lớp trung gian rỗng

Controller có trách nhiệm riêng khi nó:
- Parse route parameter và request body.
- Kiểm tra định dạng protocol.
- Xác thực identity và chuyển context cần thiết.
- Gọi use case.
- Chuyển kết quả thành status code, header và response body.
- Ánh xạ lỗi application thành lỗi HTTP theo quy ước.

Controller không nên:
- Viết SQL.
- Quyết định domain policy.
- Biết ORM entity.
- Chọn payment provider tùy tiện.
- Tạo dependency hạ tầng trong từng request.

Ví dụ:

~~~ts
class OrderSummaryController {
  constructor(private readonly getSummary: GetOrderSummary) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const orderId = parseOrderId(request.params.orderId);
    const summary = await this.getSummary.execute(orderId);

    if (!summary) {
      return { statusCode: 404, body: { error: "order-not-found" } };
    }

    return { statusCode: 200, body: summary };
  }
}
~~~

Controller không phải indirection vô ích vì nó chuyển HTTP semantics sang application use case. Nếu framework đã cung cấp route handler với cùng trách nhiệm, không cần thêm một controller wrapper khác chỉ để gọi controller.

## 9. Giữ lớp trung gian khi nó thực sự điều phối

Một lớp điều phối có thể cần thiết khi use case gồm nhiều hành động hoặc policy. Ví dụ, màn hình Order Summary cần:
- Đọc dữ liệu đơn từ Order owner.
- Kiểm tra quyền xem từ AccessPolicy.
- Đọc trạng thái giao hàng từ Fulfillment.
- Che một số trường theo vai trò người dùng.

Khi đó một query handler có trách nhiệm thực sự:

~~~ts
interface AccessPolicy {
  canViewOrder(userId: string, orderId: string): Promise<boolean>;
}

interface FulfillmentQuery {
  getStatus(orderId: string): Promise<string | null>;
}

class GetOrderDetails {
  constructor(
    private readonly orders: OrderSummaryQuery,
    private readonly access: AccessPolicy,
    private readonly fulfillment: FulfillmentQuery
  ) {}

  async execute(
    userId: string,
    orderId: string
  ): Promise<OrderDetails | null> {
    if (!(await this.access.canViewOrder(userId, orderId))) {
      throw new AccessDeniedError();
    }

    const order = await this.orders.get(orderId);
    if (!order) {
      return null;
    }

    const fulfillmentStatus = await this.fulfillment.getStatus(orderId);

    return {
      ...order,
      fulfillmentStatus
    };
  }
}
~~~

GetOrderDetails không phải lớp chuyển tiếp. Nó điều phối ba collaborator, thực thi policy và tạo read model theo use case. Nếu xóa nó, controller sẽ phải biết quyền truy cập, nguồn dữ liệu và cách kết hợp kết quả. Điều đó chuyển coupling lên một boundary không phù hợp.

Một lớp trung gian đáng giữ khi nó có quyết định, orchestration hoặc mapping thuộc trách nhiệm riêng; không phải chỉ vì nó nằm ở giữa hai class.

## 10. Đặt interface ở phía consumer và giữ dependency direction

Khi application cần một capability từ persistence, port nên phản ánh nhu cầu application. Adapter infrastructure triển khai port đó.

~~~text
Application
    |
    v
OrderSummaryQuery (port)
    ^
    |
Infrastructure adapter
    |
    v
SQL client / ORM
~~~

Không cần interface cho SqlOrderSummaryQuery nếu không có consumer nào cần hợp đồng khác. Interface hữu ích là OrderSummaryQuery vì application phụ thuộc vào nó và nó che chi tiết persistence.

Đây là cách áp dụng Dependency Inversion: policy cấp cao không phụ thuộc vào chi tiết database; chi tiết database phụ thuộc vào contract mà application sở hữu. Nếu interface chỉ được tạo cạnh mỗi class để mô phỏng class đó, Dependency Inversion có thể chưa được áp dụng đúng.

Một nguyên tắc thực dụng:
- Định nghĩa port từ nhu cầu của consumer.
- Đặt port ở layer/owner kiểm soát semantics mà consumer cần.
- Để adapter phụ thuộc vào port và implementation cụ thể.
- Không đưa kiểu vendor, ORM hoặc SQL result vào port.
- Không tạo interface chỉ vì dependency injection container có thể bind nó.

## 11. Composition root vẫn cần biết implementation cụ thể

Sau khi gộp các lớp chuyển tiếp, nơi lắp ráp dependency cần đơn giản và rõ ràng:

~~~ts
const db = createSqlClient(config.database);
const orderSummaryQuery = new SqlOrderSummaryQuery(db);
const getOrderSummary = new GetOrderSummary(orderSummaryQuery);
const controller = new OrderSummaryController(getOrderSummary);
~~~

Nếu đã quyết định bỏ GetOrderSummary vì nó chỉ forward:

~~~ts
const db = createSqlClient(config.database);
const orderSummaryQuery = new SqlOrderSummaryQuery(db);
const controller = new OrderSummaryController(orderSummaryQuery);
~~~

Cả hai cách có thể hợp lý tùy use case và framework. Điều quan trọng là không tạo một registry, factory hoặc container abstraction chỉ để lắp ráp một dependency đơn giản nếu composition root có thể làm việc đó trực tiếp.

DI container là công cụ wiring, không phải lý do để mọi class phải có interface. Container có thể bind trực tiếp concrete class khi không cần abstraction. Hợp đồng nên được tạo vì boundary và semantics, không vì cấu hình container.

## 12. Kiểm thử sau khi đơn giản hóa

Một refactor tốt phải giữ behavior và làm test dễ hiểu hơn.

### Unit test cho use case có policy

Nếu GetOrderDetails kiểm tra quyền và phối hợp nguồn dữ liệu, dùng fake cho đúng các port:

~~~ts
class FakeOrderSummaryQuery implements OrderSummaryQuery {
  constructor(private readonly value: OrderSummary | null) {}

  async get(): Promise<OrderSummary | null> {
    return this.value;
  }
}

class FakeAccessPolicy implements AccessPolicy {
  constructor(private readonly allowed: boolean) {}

  async canViewOrder(): Promise<boolean> {
    return this.allowed;
  }
}

class FakeFulfillmentQuery implements FulfillmentQuery {
  constructor(private readonly value: string | null) {}

  async getStatus(): Promise<string | null> {
    return this.value;
  }
}
~~~

Test cần bảo vệ:
- Người không có quyền không đọc dữ liệu nhạy cảm nếu policy được kiểm tra trước.
- Đơn không tồn tại trả kết quả not found.
- Đơn hợp lệ kết hợp trạng thái fulfillment đúng.
- Lỗi từ provider được ánh xạ theo contract.

Nếu class chỉ forward, không cần tạo một unit test riêng chỉ để xác nhận nó gọi collaborator với cùng tham số. Hãy test behavior tại boundary có ý nghĩa và adapter bằng integration/contract test phù hợp.

### Integration test cho adapter

SqlOrderSummaryQuery cần được kiểm thử với database test hoặc test adapter để xác nhận:
- SQL query đúng.
- Row được map sang OrderSummary đúng.
- Trường thiếu hoặc status không hợp lệ được xử lý theo contract.
- Query không trả SQL row ra application.
- Migration/schema mới vẫn tương thích.

### Architecture test

Có thể đặt rule ngăn application import SQL client hoặc ORM model:

~~~ts
it("keeps SQL implementation details outside application", async () => {
  const imports = await analyzeImports("src/application");

  expect(imports).not.toContain("src/infrastructure/sql/SqlClient");
  expect(imports).not.toContain("src/infrastructure/sql/OrderSummaryRow");
});
~~~

Đây là pseudo-code; analyzeImports đại diện cho công cụ kiểm tra dependency của dự án. Rule cần được kiểm tra với một fixture vi phạm để xác nhận nó thực sự phát hiện import sai.

## 13. Quy trình refactor an toàn

Không xóa nhiều lớp cùng lúc khi chưa biết consumer và compatibility. Thực hiện theo từng bước:

1. **Lập call graph:** ghi đường đi của một request từ controller đến database hoặc provider.
2. **Tìm callers:** xác định mọi consumer của từng interface và class.
3. **Đọc method body:** đánh dấu lớp chỉ forward, lớp map, lớp validate và lớp điều phối.
4. **Xác định owner:** tìm nơi sở hữu policy, dữ liệu, transaction và contract.
5. **Phân loại boundary:** framework, module, persistence, SDK, message hoặc test seam.
6. **Đề xuất target graph:** vẽ luồng ngắn hơn và giải thích trách nhiệm còn lại.
7. **Viết characterization tests:** khóa behavior hiện tại trước khi di chuyển code.
8. **Gộp lớp chuyển tiếp rỗng:** inline forwarding method vào consumer hoặc use case phù hợp.
9. **Giữ/thu hẹp port có giá trị:** đổi kiểu dữ liệu nếu contract đang lộ implementation.
10. **Chuyển callers:** cập nhật từng consumer theo contract mới.
11. **Xóa đường cũ:** chỉ xóa interface/adapter cũ khi không còn caller.
12. **Thêm architecture rule:** ngăn dependency sai hướng quay lại.
13. **Đo lại:** số bước điều hướng, số file bị chạm, test setup và phạm vi thay đổi.
14. **Quan sát sau release:** kiểm tra lỗi, latency và hành vi tích hợp.

Nếu interface đã là public API hoặc được module khác sử dụng, cần migration có kế hoạch. Có thể giữ façade tương thích trong một khoảng thời gian, đánh dấu API cũ deprecated và xóa sau khi consumer chuyển đổi. Không xóa hợp đồng công khai chỉ vì code nội bộ thấy nó thừa.

## 14. Ví dụ quyết định giữ, gộp hoặc bỏ

| Thành phần | Giữ khi | Gộp/bỏ khi |
|---|---|---|
| Controller | Chuyển protocol, auth context và HTTP response | Chỉ gọi một controller khác không thêm behavior |
| Facade | Che nhiều subsystem hoặc điều phối use case | Chỉ forward một method |
| Application service | Thực hiện policy, transaction hoặc orchestration | Chỉ đổi tên method rồi gọi repository |
| Port/interface | Bảo vệ dependency direction, owner hoặc contract | Chỉ lặp lại public method của concrete class |
| Adapter | Map protocol/SDK/ORM sang contract nội bộ | Chỉ forward mà không cô lập dependency nào |
| Repository | Giữ persistence boundary và aggregate semantics | Là generic CRUD wrapper làm lộ ORM |
| Factory | Có logic tạo object theo policy hoặc lifecycle | Chỉ gọi một constructor cố định |
| Manager | Quản lý lifecycle/state có quy tắc | Là nơi gom các method không liên quan |
| DTO mapper | Chuyển schema giữa hai boundary có semantics khác | Chỉ đổi tên field không có ý nghĩa hoặc được lặp vô ích |
| DI container | Wiring phức tạp có scope/lifecycle thực | Được dùng để resolve mọi dependency từ trong domain |

Bảng là hướng dẫn đánh giá, không phải quy tắc tự động. Hãy dùng trách nhiệm và caller thực tế để quyết định.

## 15. Các tình huống cần giữ indirection dù có vẻ đơn giản

Có những adapter hoặc lớp một method vẫn có giá trị:

**Bọc SDK bên thứ ba:** adapter map vendor errors, retry semantics, timeout và kiểu dữ liệu sang contract nội bộ. Nếu bỏ nó, SDK lan vào application.

**Ranh giới module:** một public contract giúp consumer dùng capability mà không import internal classes. Adapter hoặc façade có thể giữ compatibility khi module refactor.

**Transaction boundary:** một application service điều phối nhiều repository trong cùng transaction có trách nhiệm riêng, dù method có vẻ ngắn.

**Authorization policy:** một handler kiểm tra quyền trước khi trả dữ liệu bảo vệ invariant và không nên bị xóa để controller tự xử lý.

**Test seam:** port cho clock, filesystem hoặc provider không kiểm soát giúp kiểm thử thời gian, lỗi và side effect. Chỉ tạo seam nếu behavior thực sự cần điều khiển.

**Compatibility façade:** trong quá trình thay API, một lớp chuyển tiếp tạm thời có thể giảm rủi ro cho consumer. Cần có owner và điều kiện xóa rõ.

Đơn giản hóa không có nghĩa làm phẳng mọi layer. Giữ đúng các seam có trách nhiệm, loại bỏ indirection không còn lý do tồn tại.

## 16. Các lỗi khi đơn giản hóa quá tay

| Cách làm quá tay | Rủi ro | Cách kiểm soát |
|---|---|---|
| Cho controller truy cập database trực tiếp | Protocol layer biết persistence và SQL | Giữ adapter và port ở boundary |
| Xóa mọi interface một implementation | Application phụ thuộc concrete adapter hoặc SDK | Đánh giá ownership và dependency direction |
| Gộp domain service vào controller | Policy nghiệp vụ gắn với HTTP | Giữ use case/domain responsibility |
| Xóa facade đang là public contract | Consumer ngoài module bị phá | Migration và compatibility window |
| Gộp các service có lý do thay đổi khác nhau | Cohesion giảm, coupling tăng | Nhóm theo capability và ownership |
| Bỏ test vì ít lớp hơn | Regression không được phát hiện | Giữ behavior/contract/integration tests |
| Tạo một class lớn thay cho nhiều lớp nhỏ | God object, nhiều dependency không liên quan | Kiểm tra cohesion và change reasons |
| Để adapter map sai semantics | Consumer nhận dữ liệu hoặc lỗi không đúng contract | Contract tests và mapping tests |
| Xóa orchestration thật | Quy trình và thứ tự nghiệp vụ bị phân tán | Giữ coordinator có trách nhiệm rõ |

Khi đơn giản hóa, số class giảm không đủ chứng minh thiết kế tốt hơn. Nếu controller phải biết thêm SQL, hoặc một service phải điều phối mọi domain, coupling chỉ chuyển vị trí.

## 17. Đo kết quả trước và sau

Hãy ghi baseline trước khi refactor để đánh giá hiệu quả. Một số chỉ số thực tế:

| Chỉ số | Trước refactor | Sau refactor cần quan sát |
|---|---|---|
| Số bước điều hướng từ controller đến query | Đếm lớp và method forwarding | Ít hơn nhưng boundary vẫn rõ |
| Số file phải sửa khi đổi query/schema | Đếm file thực sự bị chạm | Thay đổi tập trung ở adapter/migration |
| Số interface không có contract độc lập | Liệt kê callers và implementation | Chỉ giữ port có owner/capability |
| Test setup cho use case | Số mock/fake và wiring cần dựng | Chỉ cần fake các collaborator thực |
| Thời gian hiểu một request path | Quan sát onboarding/debug | Call graph ngắn và rõ hơn |
| Dependency leakage | Import SQL/ORM/SDK ở application | Không còn kiểu hạ tầng rò qua port |
| Test feedback | Phạm vi và thời gian test | Test đúng boundary, không bỏ bảo vệ cần thiết |
| Regression | Lỗi do thay đổi schema/implementation | Không tăng defect hoặc lỗi runtime |

Không đặt mục tiêu giảm 50% số class nếu chưa biết class nào gây chi phí. Một adapter cần thiết có thể giữ nguyên dù số file không giảm. Thành công thể hiện ở việc thay đổi implementation ít lan truyền hơn, test dễ điều khiển hơn và người đọc hiểu được ownership.

## 18. Tình huống mở rộng: khi xuất hiện consumer thứ hai

Sau khi rút gọn kiến trúc, một màn hình Reporting mới cũng cần OrderSummary. Lúc này có thêm một consumer thực sự.

Không nên tự động thêm Facade hoặc Manager. Hãy kiểm tra:
- Hai consumer cần cùng semantics hay mỗi bên cần dữ liệu khác?
- Contract hiện tại có đủ nhỏ và ổn định không?
- Có trường nào chỉ một consumer cần?
- Có policy truy cập khác nhau không?
- Có cần read model riêng cho reporting không?

Nếu cả hai consumer cần cùng capability, OrderSummaryQuery có thể tiếp tục là port chung. Nếu Reporting cần dữ liệu tổng hợp lớn và freshness khác, có thể tạo OrderReportingQuery riêng thay vì làm contract hiện tại phình ra.

Nhiều consumer là bằng chứng để đánh giá contract, không phải lý do tự động thêm một lớp trung gian.

## 19. Checklist review tình huống

Trước khi merge refactor, hãy xác nhận:

- [ ] Đã lập call graph từ entry point đến dependency ngoài chưa?
- [ ] Đã tìm tất cả caller của interface/lớp sắp gộp chưa?
- [ ] Mỗi lớp còn lại có policy, mapping, ownership, lifecycle hoặc boundary cụ thể không?
- [ ] Lớp chỉ forward đã được cân nhắc inline hoặc loại bỏ chưa?
- [ ] Port còn lại mô tả capability của consumer thay vì API implementation không?
- [ ] SQL, ORM và SDK types có được giữ ngoài application/domain contract không?
- [ ] Controller vẫn chỉ chịu trách nhiệm protocol và không chứa persistence/domain logic không?
- [ ] Orchestration và transaction boundary cần thiết có được giữ không?
- [ ] Public API và consumer ngoài module có migration plan không?
- [ ] Characterization, unit, contract và integration tests bảo vệ behavior chưa?
- [ ] Architecture rule có chặn dependency sai hướng quay lại không?
- [ ] Sau refactor đã đo change amplification, test setup và dependency leakage chưa?
- [ ] Không tạo một lớp hoặc interface mới chỉ để thay thế tên lớp đã xóa chưa?

## Kết luận

Đơn giản hóa kiến trúc bị lạm dụng interface và lớp trung gian bắt đầu bằng việc theo dấu một request và hỏi mỗi lớp đang bảo vệ trách nhiệm nào. Có thể bỏ facade, service hoặc gateway chỉ chuyển tiếp; có thể gộp adapter kỹ thuật không có lifecycle riêng; nhưng cần giữ port bảo vệ dependency direction, adapter cô lập SDK/ORM, controller xử lý protocol và application handler thực hiện policy hoặc orchestration. Một interface một implementation vẫn có giá trị khi nó là hợp đồng của consumer; một interface có nhiều implementation vẫn có thể sai nếu không chia sẻ semantics. Refactor an toàn cần tìm callers, kiểm thử behavior, chuyển đổi theo từng bước và đo lại phạm vi thay đổi. Thiết kế tốt không phải thiết kế có nhiều abstraction nhất hoặc ít class nhất, mà là thiết kế có đúng số ranh giới cần thiết để mỗi thành phần thay đổi trong phạm vi trách nhiệm của mình.
