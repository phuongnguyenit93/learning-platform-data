# Thay cách lưu trữ khi logic nghiệp vụ đang phụ thuộc entity

Một hệ thống ban đầu dùng cơ sở dữ liệu quan hệ và ORM. Theo thời gian, entity nghiệp vụ bắt đầu kế thừa lớp của ORM, mang annotation ánh xạ bảng, dùng quan hệ lazy loading và tự gọi `save()`. Các trường hợp sử dụng cũng đọc trực tiếp thuộc tính hoặc kiểu truy vấn của ORM. Khi đội ngũ muốn chuyển sang document database, một dịch vụ lưu trữ khác hoặc cách truy cập dữ liệu mới, thay đổi có thể lan từ adapter lưu trữ đến quy tắc nghiệp vụ.

Trong **thiết kế thành phần liên kết lỏng**, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai mà vẫn giữ hợp đồng cộng tác rõ ràng. Tình huống này cần tách mô hình nghiệp vụ khỏi mô hình lưu trữ: entity giữ danh tính và quy tắc nghiệp vụ; repository port mô tả nhu cầu đọc ghi; adapter chuyển đổi giữa entity và định dạng của công nghệ lưu trữ.

## Tình huống: đơn hàng gắn chặt với ORM

Giả sử hệ thống bán hàng có entity `Order` được ánh xạ trực tiếp bằng ORM:

```ts
@Entity("orders")
class Order extends OrmBaseEntity {
  @PrimaryGeneratedColumn("uuid")
  id!: string;

  @Column()
  status!: string;

  @OneToMany(() => OrderLine, (line) => line.order, { lazy: true })
  lines!: Promise<OrderLine[]>;

  async markPaid() {
    this.status = "PAID";
    await this.save();
  }
}
```

Trường hợp sử dụng gọi trực tiếp phương thức truy vấn của ORM và quan hệ lazy loading:

```ts
class PayOrder {
  async execute(orderId: string) {
    const order = await Order.findOneByOrFail({ id: orderId });
    const lines = await order.lines;

    if (lines.length === 0) throw new Error("Order has no lines");
    await order.markPaid();
  }
}
```

Đoạn mã trộn lẫn nhiều trách nhiệm. `Order` vừa biểu diễn quy tắc đơn hàng, vừa mô tả bảng và quan hệ ORM, vừa biết cách ghi dữ liệu. `PayOrder` biết cách truy vấn theo cú pháp của ORM và phải chờ quan hệ lazy loading. Nếu đổi sang document database, nhóm có thể phải sửa entity, cách tải các dòng đơn hàng, cách lưu và cả các trường hợp sử dụng đang phụ thuộc vào những chi tiết đó.

```mermaid
flowchart TD
    U[PayOrder use case] --> E[ORM Order entity]
    E --> O[ORM base class, annotations, lazy relations]
    E --> DB[(Relational database)]
```

Đây là phụ thuộc chặt ở cả hai hướng: nghiệp vụ biết công nghệ lưu trữ, còn entity nghiệp vụ bị định hình bởi lược đồ và vòng đời của ORM.

## Xác định phần cần giữ ổn định

Trước khi thay đổi, hãy tách các khái niệm đang bị trộn lẫn:

| Khái niệm | Câu hỏi cần trả lời | Nơi nên chịu trách nhiệm |
| --- | --- | --- |
| Entity nghiệp vụ | Đơn hàng có danh tính gì, trạng thái nào hợp lệ, hành động nào được phép? | Mô hình miền nghiệp vụ |
| Hợp đồng lưu trữ | Trường hợp sử dụng cần tìm và lưu đơn hàng bằng thao tác nào? | Repository port |
| Bản ghi lưu trữ | Bảng, cột, document hoặc cấu trúc vật lý được tổ chức ra sao? | Adapter và mapper |
| Truy vấn và transaction | Cách đọc ghi, khóa đồng thời và commit được thực hiện thế nào? | Adapter lưu trữ |

Entity nghiệp vụ vẫn có thể chứa dữ liệu và hành vi. Điều cần tránh là để nó phụ thuộc vào lớp cơ sở, annotation, session, proxy, query builder hoặc kiểu dữ liệu riêng của ORM. Mô hình lưu trữ có thể thay đổi mà các bất biến nghiệp vụ vẫn được bảo vệ.

## Bước 1: Làm cho entity độc lập với công nghệ lưu trữ

Ta biểu diễn trạng thái nghiệp vụ bằng kiểu do ứng dụng kiểm soát. Ví dụ đơn giản dưới đây tập trung vào trạng thái và tổng tiền của đơn hàng:

```ts
type OrderStatus = "DRAFT" | "PAID";

type OrderSnapshot = {
  id: string;
  customerId: string;
  totalMinor: number;
  status: OrderStatus;
};

class Order {
  private constructor(private state: OrderSnapshot) {}

  static reconstitute(snapshot: OrderSnapshot): Order {
    if (!snapshot.id || !snapshot.customerId) {
      throw new Error("Order identity is required");
    }
    if (!Number.isSafeInteger(snapshot.totalMinor) || snapshot.totalMinor < 0) {
      throw new Error("Order total is invalid");
    }
    if (snapshot.status !== "DRAFT" && snapshot.status !== "PAID") {
      throw new Error("Order status is invalid");
    }

    return new Order({ ...snapshot });
  }

  get id() {
    return this.state.id;
  }

  get status() {
    return this.state.status;
  }

  markPaid() {
    if (this.state.status !== "DRAFT") {
      throw new Error("Only a draft order can be paid");
    }
    this.state.status = "PAID";
  }

  toSnapshot(): OrderSnapshot {
    return { ...this.state };
  }
}
```

`Order` giữ danh tính, kiểm tra dữ liệu hợp lệ khi được khôi phục và bảo vệ quy tắc chuyển trạng thái. Nó không kế thừa `OrmBaseEntity`, không chứa annotation và không tự mở kết nối. `reconstitute` là cách tạo entity từ dữ liệu đã lưu; nó vẫn kiểm tra bất biến để dữ liệu cũ hoặc dữ liệu không hợp lệ không âm thầm tạo ra một đối tượng sai.

Trong hệ thống lớn, snapshot có thể bao gồm các giá trị đối tượng, danh sách dòng hàng hoặc value object. Không nên biến entity thành túi dữ liệu công khai: các thay đổi trạng thái quan trọng nên đi qua hành vi có tên và có kiểm tra điều kiện.

## Bước 2: Định nghĩa repository port theo nhu cầu nghiệp vụ

Trường hợp sử dụng cần tìm một đơn hàng và lưu thay đổi. Nó không cần biết dữ liệu nằm trong bảng SQL hay một document:

```ts
type LoadedOrder = {
  order: Order;
  version: number;
};

interface OrderRepository {
  findById(id: string): Promise<LoadedOrder | null>;
  save(order: Order, expectedVersion: number): Promise<void>;
}
```

`version` là metadata để phát hiện cập nhật đồng thời. Port nói rõ rằng việc lưu phải dựa trên phiên bản mà trường hợp sử dụng đã đọc. Nếu một tiến trình khác đã cập nhật đơn hàng, adapter báo xung đột thay vì âm thầm ghi đè thay đổi mới hơn.

Port nên được đặt ở lớp ứng dụng hoặc miền tùy cách tổ chức dự án, tại nơi các trường hợp sử dụng phụ thuộc vào nó. Interface cần phản ánh thao tác thực sự cần, chẳng hạn `findById` và `save`, thay vì sao chép mọi phương thức của ORM hoặc tạo một `GenericRepository<T>` quá tổng quát.

## Bước 3: Giữ luồng nghiệp vụ chỉ làm việc với entity và port

Trường hợp sử dụng không còn gọi ORM trực tiếp:

```ts
class PayOrder {
  constructor(private readonly orders: OrderRepository) {}

  async execute(orderId: string) {
    const loaded = await this.orders.findById(orderId);
    if (!loaded) throw new Error("Order was not found");

    loaded.order.markPaid();
    await this.orders.save(loaded.order, loaded.version);

    return { orderId: loaded.order.id, status: loaded.order.status };
  }
}
```

Luồng xử lý vẫn dễ đọc: tìm đơn, kiểm tra tồn tại, yêu cầu entity thực hiện hành vi nghiệp vụ, rồi lưu với phiên bản đã đọc. `PayOrder` không biết tên bảng, tên cột, cú pháp SQL, session ORM hay document collection. Dependency Inversion được thể hiện qua việc trường hợp sử dụng phụ thuộc vào `OrderRepository`, còn adapter cụ thể triển khai hợp đồng đó.

## Bước 4: Chuyển đổi giữa entity và bản ghi bằng mapper

Mỗi công nghệ lưu trữ có thể có cấu trúc riêng. Ví dụ, bảng quan hệ dùng `order_id`, `customer_id`, `total_minor` và `payment_state`:

```ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  total_minor: number;
  payment_state: "OPEN" | "SETTLED";
  version: number;
};

class OrderMapper {
  toDomain(row: OrderRow): LoadedOrder {
    const status: OrderStatus =
      row.payment_state === "SETTLED" ? "PAID" : "DRAFT";

    return {
      order: Order.reconstitute({
        id: row.order_id,
        customerId: row.customer_id,
        totalMinor: row.total_minor,
        status,
      }),
      version: row.version,
    };
  }

  toRow(order: Order): Pick<OrderRow, "order_id" | "customer_id" | "total_minor" | "payment_state"> {
    const snapshot = order.toSnapshot();
    return {
      order_id: snapshot.id,
      customer_id: snapshot.customerId,
      total_minor: snapshot.totalMinor,
      payment_state: snapshot.status === "PAID" ? "SETTLED" : "OPEN",
    };
  }
}
```

Mapper chịu trách nhiệm dịch hai mô hình. `PAID` có thể được lưu thành `SETTLED`; tên cột vật lý không cần trùng với tên thuộc tính nghiệp vụ. Nếu sau này document database lưu `status: "paid"` và nhúng dữ liệu khách hàng, mapper của adapter mới sẽ xử lý cấu trúc đó. Entity vẫn giữ cùng quy tắc.

Không nên để mapper trở thành nơi quyết định chính sách nghiệp vụ. Nó chỉ chuyển đổi biểu diễn và kiểm tra dữ liệu lưu trữ có thể khôi phục thành mô hình hợp lệ hay không. Quyết định như đơn hàng có được thanh toán hay không vẫn thuộc entity hoặc trường hợp sử dụng.

## Bước 5: Triển khai adapter cho cơ sở dữ liệu hiện tại

Adapter SQL thực hiện truy vấn, ánh xạ bản ghi và xử lý xung đột phiên bản:

```ts
interface SqlClient {
  queryOne<T>(sql: string, parameters: unknown[]): Promise<T | null>;
  execute(sql: string, parameters: unknown[]): Promise<{ rowCount: number }>;
}

class ConcurrentOrderUpdateError extends Error {}

class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly db: SqlClient,
    private readonly mapper: OrderMapper,
  ) {}

  async findById(id: string): Promise<LoadedOrder | null> {
    const row = await this.db.queryOne<OrderRow>(
      "SELECT order_id, customer_id, total_minor, payment_state, version FROM orders WHERE order_id = ?",
      [id],
    );

    return row ? this.mapper.toDomain(row) : null;
  }

  async save(order: Order, expectedVersion: number): Promise<void> {
    const row = this.mapper.toRow(order);
    const result = await this.db.execute(
      "UPDATE orders SET customer_id = ?, total_minor = ?, payment_state = ?, version = version + 1 WHERE order_id = ? AND version = ?",
      [row.customer_id, row.total_minor, row.payment_state, row.order_id, expectedVersion],
    );

    if (result.rowCount !== 1) {
      throw new ConcurrentOrderUpdateError("Order changed after it was loaded");
    }
  }
}
```

Placeholder `?` và kiểu kết quả `rowCount` phụ thuộc driver, nên adapter thật cần điều chỉnh cho thư viện đang dùng. Ví dụ giả định `version` được tăng nguyên tử trong câu lệnh cập nhật. Nếu không có bản ghi khớp cả `order_id` lẫn `version`, adapter báo xung đột để ứng dụng quyết định tải lại, thử lại hoặc trả lỗi phù hợp.

Adapter cũng là nơi xác định transaction. Nếu một thao tác cần cập nhật nhiều bản ghi trong cùng một đơn vị nguyên tử, repository có thể dùng transaction nội bộ hoặc một unit-of-work port được thiết kế rõ. Không nên để entity tự mở transaction hoặc để trường hợp sử dụng phụ thuộc vào transaction object của ORM.

## Bước 6: Thay cách lưu trữ mà không đổi trường hợp sử dụng

Khi cần chuyển sang document database, tạo adapter mới triển khai cùng `OrderRepository`. Ví dụ về cách ánh xạ document:

```ts
type OrderDocument = {
  _id: string;
  customer: { id: string };
  amount: { minorUnits: number };
  status: "draft" | "paid";
  revision: number;
};

class DocumentOrderRepository implements OrderRepository {
  constructor(private readonly collection: OrderDocumentCollection) {}

  async findById(id: string): Promise<LoadedOrder | null> {
    const document = await this.collection.findOne({ _id: id });
    if (!document) return null;

    return {
      order: Order.reconstitute({
        id: document._id,
        customerId: document.customer.id,
        totalMinor: document.amount.minorUnits,
        status: document.status === "paid" ? "PAID" : "DRAFT",
      }),
      version: document.revision,
    };
  }

  async save(order: Order, expectedVersion: number): Promise<void> {
    const snapshot = order.toSnapshot();
    const result = await this.collection.replaceOne(
      { _id: snapshot.id, revision: expectedVersion },
      {
        _id: snapshot.id,
        customer: { id: snapshot.customerId },
        amount: { minorUnits: snapshot.totalMinor },
        status: snapshot.status === "PAID" ? "paid" : "draft",
        revision: expectedVersion + 1,
      },
    );

    if (result.matchedCount !== 1) {
      throw new ConcurrentOrderUpdateError("Order changed after it was loaded");
    }
  }
}
```

`OrderDocumentCollection` đại diện cho API của thư viện document database và cần được định nghĩa theo driver thực tế. Đoạn mã minh họa ý tưởng: document có cấu trúc lồng nhau, tên trường khác và revision riêng, nhưng adapter vẫn cung cấp cùng hợp đồng `OrderRepository`.

Ở composition root, thay implementation được nối vào trường hợp sử dụng:

```ts
const orders: OrderRepository = new DocumentOrderRepository(orderCollection);
const payOrder = new PayOrder(orders);
```

`PayOrder` và `Order` không cần biết adapter nào đang được chọn. Nếu thay đổi cấu trúc document hoặc chuyển trở lại SQL, phạm vi sửa đổi chủ yếu nằm trong adapter, mapper, cấu hình và quy trình di chuyển dữ liệu.

```mermaid
flowchart TD
    U[PayOrder use case] --> P[OrderRepository port]
    P -. "implements" .-> S[SQL adapter]
    P -. "implements" .-> D[Document adapter]
    S --> R[(Relational database)]
    D --> N[(Document database)]
    C[Composition root] -. "selects adapter" .-> P
```

## Lập kế hoạch chuyển đổi dữ liệu

Thay adapter không tự động di chuyển dữ liệu đang tồn tại. Cần một kế hoạch chuyển đổi riêng để bảo đảm dữ liệu mới, dữ liệu cũ và phiên bản ứng dụng phối hợp đúng:

1. **Kiểm kê phụ thuộc:** tìm nơi entity kế thừa lớp ORM, nơi dùng annotation, lazy relation, query builder, session hoặc kiểu row trực tiếp.
2. **Định nghĩa mô hình nghiệp vụ và port:** xác định danh tính, bất biến, thao tác đọc ghi và chính sách xung đột cần giữ ổn định.
3. **Tách mapper và adapter hiện tại:** đưa truy vấn, ánh xạ và transaction ra khỏi entity và trường hợp sử dụng. Giữ adapter SQL hoạt động trước để có một mốc hành vi.
4. **Viết kiểm thử đặc trưng:** ghi nhận các quy tắc hiện tại như trạng thái hợp lệ, tổng tiền, quan hệ, thứ tự và hành vi khi không tìm thấy dữ liệu.
5. **Xây adapter mới và chuyển dữ liệu:** xác định cách ánh xạ khóa, quan hệ, giá trị null, thời gian, số tiền, chỉ mục và dữ liệu lịch sử. Chạy đối chiếu số lượng, khóa và các bất biến nghiệp vụ.
6. **Chuyển lưu lượng có kiểm soát:** có thể dùng một giai đoạn chỉ đọc từ kho mới, hoặc chuyển theo nhóm dữ liệu/tenant. Nếu ghi kép được sử dụng tạm thời, phải xác định nguồn dữ liệu chuẩn và cách phát hiện, sửa sai lệch.
7. **Hoàn tất và loại bỏ đường cũ:** chỉ ngừng kho cũ khi dữ liệu đã được xác nhận, các consumer đã chuyển và quy trình rollback đã được thử nghiệm.

Không nên duy trì ghi kép vô thời hạn. Hai nơi nhận dữ liệu có thể lệch nhau khi một lần ghi thành công ở kho này nhưng thất bại ở kho kia. Nếu cần chuyển tiếp, hãy dùng cơ chế có thể theo dõi và đối soát, chẳng hạn outbox, log thay đổi hoặc tác vụ đồng bộ có checkpoint.

## Kiểm thử để bảo vệ hợp đồng và quy tắc nghiệp vụ

Tách entity khỏi ORM giúp kiểm thử các quy tắc mà không cần khởi động cơ sở dữ liệu. Ví dụ:

```ts
import { describe, expect, it } from "vitest";

describe("Order", () => {
  it("allows a draft order to be paid", () => {
    const order = Order.reconstitute({
      id: "order-1",
      customerId: "customer-1",
      totalMinor: 25000,
      status: "DRAFT",
    });

    order.markPaid();

    expect(order.status).toBe("PAID");
  });

  it("does not allow a paid order to be paid again", () => {
    const order = Order.reconstitute({
      id: "order-2",
      customerId: "customer-1",
      totalMinor: 25000,
      status: "PAID",
    });

    expect(() => order.markPaid()).toThrow("Only a draft order can be paid");
  });
});
```

Trường hợp sử dụng có thể kiểm thử bằng fake repository để xác nhận nó gọi đúng thao tác và truyền đúng phiên bản:

```ts
it("loads the order, applies the rule and saves with its version", async () => {
  const order = Order.reconstitute({
    id: "order-3",
    customerId: "customer-1",
    totalMinor: 25000,
    status: "DRAFT",
  });
  let savedVersion: number | undefined;
  const repository: OrderRepository = {
    findById: async () => ({ order, version: 7 }),
    save: async (_order, version) => { savedVersion = version; },
  };
  const useCase = new PayOrder(repository);

  await useCase.execute("order-3");

  expect(order.status).toBe("PAID");
  expect(savedVersion).toBe(7);
});
```

Ngoài ra, cần kiểm thử mapper với các trường hợp chuyển đổi trạng thái, dữ liệu thiếu và giá trị không hợp lệ. Mỗi adapter cần kiểm thử tích hợp với công nghệ thật để xác nhận truy vấn, transaction, khóa đồng thời và hành vi khi mất kết nối. Có thể dùng một bộ kiểm thử hợp đồng chung cho mọi implementation của `OrderRepository` để xác nhận chúng cùng tuân thủ ngữ nghĩa `findById` và `save`.

## Các đánh đổi và lỗi thường gặp

| Lựa chọn hoặc sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Entity kế thừa ORM base class | Mô hình miền phụ thuộc vòng đời và API lưu trữ | Dùng entity thuần với hành vi nghiệp vụ rõ ràng |
| Trả ORM entity trực tiếp từ repository | Consumer có thể truy cập proxy, session hoặc quan hệ lazy | Repository trả entity miền hoặc kiểu đọc được định nghĩa rõ |
| Dùng một entity duy nhất cho mọi định dạng lưu trữ | Tên cột, annotation và cấu trúc document rò rỉ vào nghiệp vụ | Tách entity miền khỏi record/document và dùng mapper |
| Tạo generic repository quá tổng quát | Hợp đồng khó diễn đạt quy tắc và nhu cầu truy vấn thực tế | Thiết kế port theo các thao tác của trường hợp sử dụng |
| Mapper chứa quy tắc nghiệp vụ | Chính sách bị phân tán giữa mapping và entity | Để mapper chuyển đổi biểu diễn; để entity bảo vệ bất biến |
| Bỏ qua version hoặc transaction | Cập nhật đồng thời có thể ghi đè dữ liệu hoặc tạo trạng thái dở dang | Giữ ngữ nghĩa concurrency và transaction trong hợp đồng/adapter |
| Nghĩ rằng đổi adapter là đủ để đổi kho dữ liệu | Dữ liệu lịch sử và tiến trình đồng bộ vẫn có thể sai | Lập kế hoạch di chuyển, đối chiếu và rollback riêng |

Tách entity khỏi ORM có chi phí: cần thêm mapper, adapter và một số kiểu dữ liệu. Với ứng dụng nhỏ, một lớp truy cập dữ liệu đơn giản có thể đủ. Trừu tượng đáng giá khi nó bảo vệ quy tắc nghiệp vụ khỏi một công nghệ có khả năng thay đổi, hoặc khi nhiều implementation cần cùng tuân thủ một hợp đồng.

## Checklist đánh giá thiết kế

Trước khi kết luận hệ thống đã sẵn sàng thay đổi cách lưu trữ, hãy kiểm tra:

1. Entity nghiệp vụ có thể được tạo và kiểm thử mà không cần khởi tạo ORM hoặc cơ sở dữ liệu không?
2. Các bất biến và hành vi nghiệp vụ có nằm trong entity hoặc trường hợp sử dụng thay vì trong callback ORM không?
3. Trường hợp sử dụng có phụ thuộc vào repository port với các thao tác rõ ràng không?
4. Adapter có sở hữu câu truy vấn, session, transaction và chi tiết driver không?
5. Mapper có chuyển đổi dữ liệu mà không tự quyết định chính sách nghiệp vụ không?
6. Danh tính, quan hệ, thứ tự, khóa đồng thời và ngữ nghĩa transaction có được giữ khi đổi kho không?
7. Có kiểm thử entity, trường hợp sử dụng, mapper và adapter tại các ranh giới phù hợp không?
8. Kế hoạch chuyển dữ liệu có bước đối chiếu, chuyển lưu lượng và rollback không?

Nếu các câu trả lời còn thiếu, hãy xử lý ranh giới hoặc kế hoạch chuyển đổi tương ứng trước khi loại bỏ cách lưu trữ cũ. Một thiết kế liên kết lỏng cho phép thay đổi công nghệ lưu trữ mà không làm thay đổi ý nghĩa của entity và quy tắc nghiệp vụ. Thành công được thể hiện ở việc adapter chịu trách nhiệm cho chi tiết kỹ thuật, còn mô hình miền tiếp tục bảo vệ cùng danh tính, hành vi và bất biến qua các cách lưu trữ khác nhau.
