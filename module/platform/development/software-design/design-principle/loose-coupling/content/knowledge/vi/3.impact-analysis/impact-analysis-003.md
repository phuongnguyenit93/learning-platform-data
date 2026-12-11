# Vẽ đồ thị phụ thuộc từ import, lời gọi và truy cập dữ liệu

## Mục tiêu bài học

Trong thiết kế liên kết lỏng (Loose Coupling), muốn giảm tác động dây chuyền khi thay đổi một thành phần, trước hết cần biết những thành phần nào đang phụ thuộc vào nó. Đồ thị phụ thuộc giúp biến các quan hệ nằm rải rác trong mã nguồn và dữ liệu thành một mô hình có thể quan sát, thảo luận và dùng để phân tích tác động.

Sau bài này, bạn có thể:

- Xác định nút và cạnh của đồ thị phụ thuộc ở mức module, thành phần hoặc dịch vụ.
- Thu thập cạnh từ ba nguồn bằng chứng: câu lệnh `import`, lời gọi và truy cập dữ liệu.
- Phân biệt phụ thuộc trong mã nguồn với quan hệ cộng tác lúc chạy.
- Lần theo các thành phần có thể bị ảnh hưởng khi một module, hợp đồng hoặc cấu trúc dữ liệu thay đổi.
- Kiểm tra đồ thị để tìm điểm tập trung phụ thuộc, đường phụ thuộc gián tiếp và chu trình.

## 1. Đồ thị phụ thuộc biểu diễn điều gì?

Đồ thị phụ thuộc là một mô hình gồm **nút** và **cạnh có hướng**:

- **Nút (node):** một đơn vị trong hệ thống, chẳng hạn package, module, class, service, cơ sở dữ liệu, bảng, message topic hoặc API bên ngoài.
- **Cạnh (edge):** quan hệ cho biết một nút cần biết, gọi hoặc sử dụng một nút khác.

Trong bài này, thống nhất quy ước chiều cạnh như sau:

> **A → B nghĩa là A phụ thuộc vào B.**

Ví dụ, nếu `CheckoutService` gọi `OrderRepository`, ta vẽ `CheckoutService → OrderRepository`. Nếu `ReportingService` đọc bảng `orders`, ta vẽ `ReportingService → orders`. Giữ một quy ước xuyên suốt giúp việc lần ngược tác động không bị nhầm chiều.

Đồ thị nên phân biệt loại cạnh. Hai module có thể vừa import kiểu của nhau, vừa gọi nhau, hoặc cùng truy cập một bảng. Nếu chỉ vẽ một đường không nhãn, người đọc sẽ không biết quan hệ nào đang được mô tả. Một đồ thị thực tế thường là **đồ thị có hướng và có loại cạnh**; cùng một cặp nút có thể có nhiều cạnh với bằng chứng khác nhau.

| Loại cạnh | Ý nghĩa | Ví dụ |
|---|---|---|
| `import` | A tham chiếu package, module, kiểu hoặc API được xuất bởi B. | `CheckoutService` import `OrderRepository`. |
| `call` | A gọi hàm, phương thức hoặc API của B. | `CheckoutService.checkout()` gọi `OrderRepository.save()`. |
| `read` | A đọc dữ liệu do B cung cấp hoặc sở hữu. | `ReportingService` đọc bảng `orders`. |
| `write` | A ghi hoặc cập nhật dữ liệu ở B. | `MySqlOrderRepository` ghi vào bảng `orders`. |
| `publish` / `consume` | A phát thông điệp và B nhận thông điệp qua một kênh chung. | `OrderService` publish `order.created`; `AnalyticsWorker` consume topic đó. |
| `implements` | Một adapter cung cấp cách triển khai cho hợp đồng B. | `MySqlOrderRepository` implements `OrderRepository`. |
| `runtime-wiring` | Cấu hình lúc chạy nối một abstraction với một đối tượng cụ thể. | Composition root truyền `MySqlOrderRepository` vào `CheckoutService`. |

Không phải mọi loại cạnh đều có cùng ý nghĩa. `import` thường phản ánh phụ thuộc trong mã nguồn; `call` có thể là lời gọi trực tiếp hoặc lời gọi được phân giải lúc chạy; `read` và `write` cho thấy phụ thuộc dữ liệu. Ghi nhãn riêng giúp phân tích chính xác hơn.

### Chọn mức độ chi tiết của nút

Chọn mức phù hợp với câu hỏi đang điều tra:

- **Mức package/module:** phù hợp để xem ranh giới kiến trúc và phụ thuộc giữa các khu vực lớn.
- **Mức class/component:** phù hợp để tìm thành phần có nhiều bên sử dụng hoặc đang biết quá nhiều chi tiết.
- **Mức function/method:** phù hợp khi cần lần theo một luồng gọi cụ thể.
- **Mức dữ liệu:** dùng nút riêng cho bảng, schema, file, cache, topic hoặc API dữ liệu được nhiều thành phần sử dụng.

Không nên trộn các mức tùy tiện. Nếu một sơ đồ có cả package, method, database và field mà không phân nhóm, nó nhanh chóng trở nên khó đọc. Có thể bắt đầu bằng sơ đồ module, sau đó mở rộng riêng vùng có nhiều phụ thuộc.

## 2. Nguồn bằng chứng thứ nhất: import

`import`, `using`, `require` hoặc khai báo phụ thuộc tương đương cho biết một module đang tham chiếu đến thành phần nào trong mã nguồn.

Ví dụ:

```typescript
// checkout-service.ts
import type { OrderRepository } from "../ports/order-repository";
import { Order } from "../domain/order";
```

Từ đoạn mã này, ta ghi nhận:

- `checkout-service` → `order-repository` với loại cạnh `import`.
- `checkout-service` → `order` với loại cạnh `import`.

Đây là bằng chứng về phụ thuộc ở mức mã nguồn. Nó chưa chứng minh rằng mọi hàm trong module đều gọi các kiểu được import. Một module có thể import kiểu chỉ để khai báo chữ ký, hoặc import một tiện ích nhưng chỉ sử dụng trong một nhánh ít khi chạy.

Khi rà soát import, cần chú ý:

- **Import trực tiếp:** module A khai báo rõ module B.
- **Re-export hoặc barrel file:** A import từ một điểm xuất chung, nhưng kiểu hoặc hàm thực tế có thể đến từ module sâu hơn. Ghi nhận cả điểm import trực tiếp và nguồn sở hữu nếu việc truy vết yêu cầu.
- **Type-only import:** một số ngôn ngữ hoặc trình biên dịch loại bỏ import kiểu khỏi mã chạy. Nó vẫn thể hiện phụ thuộc hợp đồng/biên dịch, nhưng không nhất thiết tạo phụ thuộc lúc chạy.
- **Dynamic import hoặc plugin:** module được nạp theo tên hay cấu hình có thể không xuất hiện trong danh sách import tĩnh.
- **Import thư viện bên thứ ba:** ghi nhận thư viện và phiên bản khi nó là một phần đáng kể của ranh giới kỹ thuật.

Một danh sách import có thể được tạo bằng công cụ phân tích mã nguồn, nhưng cần đọc kết quả trong ngữ cảnh. Không phải cứ có import là hai thành phần gọi nhau trực tiếp; cũng không phải không có import là chắc chắn không có phụ thuộc.

## 3. Nguồn bằng chứng thứ hai: lời gọi

Lời gọi cho biết một thành phần yêu cầu thành phần khác thực hiện hành vi. Hãy ghi cạnh từ bên gọi đến bên được gọi theo quy ước A → B.

Ví dụ:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

Ta có cạnh `CheckoutService` → `OrderRepository` với loại `call`. Nếu đồ thị đã có cạnh `import` giữa hai nút, hãy giữ cả hai loại bằng chứng hoặc gộp cách hiển thị nhưng phải bảo toàn thông tin loại cạnh.

### Phân biệt lời gọi tĩnh và lời gọi lúc chạy

Lời gọi trực tiếp thường dễ tìm, ví dụ `repository.save(order)`. Nhưng trong hệ thống hướng đối tượng hoặc dùng framework, đích thực thi có thể được quyết định lúc chạy:

- Một biến có kiểu interface được DI container gán bằng một class cụ thể.
- Một phương thức được ghi đè trong lớp con (dynamic dispatch).
- Callback, handler hoặc listener được đăng ký rồi gọi về sau.
- Framework gọi lifecycle hook hoặc hàm được đánh dấu bằng annotation.
- Một dịch vụ gọi dịch vụ khác qua HTTP, RPC hoặc message broker.

Vì vậy, nên ghi riêng hai quan hệ khi cần:

1. **Phụ thuộc vào hợp đồng:** `CheckoutService` → `OrderRepository`.
2. **Đích thực thi lúc chạy:** `CheckoutService` → `MySqlOrderRepository` thông qua cấu hình DI.

Hai cạnh trả lời hai câu hỏi khác nhau. Cạnh thứ nhất cho biết nghiệp vụ cần khả năng nào; cạnh thứ hai cho biết ứng dụng hiện đang cung cấp khả năng đó bằng thành phần nào. Khi thay adapter, cạnh runtime wiring có thể đổi trong khi hợp đồng mà nghiệp vụ sử dụng vẫn giữ nguyên.

Với lời gọi qua mạng, hãy biểu diễn dịch vụ đích hoặc API như một nút riêng. Ví dụ `OrderService` → `Payment API` với loại `call` hoặc `remote-call`. Đừng vẽ request/response thành hai module phụ thuộc lẫn nhau nếu chỉ có một bên chủ động gọi; chiều cạnh vẫn theo bên phụ thuộc đến bên cung cấp.

## 4. Nguồn bằng chứng thứ ba: truy cập dữ liệu

Nhiều phụ thuộc không thể nhìn thấy đầy đủ qua import hoặc lời gọi. Hai module có thể không gọi nhau trực tiếp nhưng cùng phụ thuộc vào một bảng, schema, file, cache hoặc message topic.

Ví dụ:

```typescript
// reporting-service.ts
async function monthlySales(db: DatabaseClient) {
  return db.query("SELECT month, total FROM orders_summary");
}
```

`ReportingService` phụ thuộc vào cấu trúc và ý nghĩa của dữ liệu `orders_summary`. Nếu schema đổi tên cột hoặc thay đổi cách tính `total`, service có thể hỏng dù không có module nghiệp vụ nào gọi trực tiếp nó.

Hãy tạo nút dữ liệu riêng và ghi cạnh theo hành động:

- `ReportingService` → `orders_summary` (`read`).
- `OrderSummaryJob` → `orders_summary` (`write`).

Các nguồn dữ liệu cần kiểm tra gồm:

- Bảng, view, schema và stored procedure trong cơ sở dữ liệu.
- ORM entity, repository query, query builder và SQL viết trực tiếp.
- File dùng chung, object storage và định dạng file trao đổi.
- Cache key, cấu trúc value và quy tắc hết hạn.
- Message topic, event schema và queue.
- Biến toàn cục, singleton hoặc vùng trạng thái dùng chung có thể thay đổi.
- API trả về dữ liệu mà nhiều thành phần dựa vào cấu trúc hoặc ý nghĩa của nó.

### Phân biệt đọc, ghi và sở hữu dữ liệu

Ghi `read` và `write` riêng biệt vì rủi ro thay đổi có thể khác nhau. Một thành phần chỉ đọc vẫn có thể bị ảnh hưởng bởi việc đổi tên cột, kiểu dữ liệu hoặc ý nghĩa trường. Một thành phần ghi có thể ảnh hưởng đến mọi bên đọc dữ liệu đó nếu nó đổi định dạng hoặc quy tắc ghi.

Khi biết rõ thành phần sở hữu dữ liệu, có thể thêm quan hệ `owns` hoặc `publishes-contract`. Ví dụ, `OrderService` sở hữu quy tắc cập nhật đơn hàng và công bố API đọc đơn hàng; `ReportingService` tiêu thụ dữ liệu đã công bố. Nếu `ReportingService` truy cập thẳng bảng nội bộ của `OrderService`, hãy thể hiện cạnh trực tiếp đến bảng và ghi chú việc vượt qua ranh giới sở hữu.

Không phải mọi truy cập chung đều sai. Một kho dữ liệu dùng chung có thể là lựa chọn kiến trúc có chủ đích. Điều cần làm là thể hiện sự phụ thuộc vào schema, quyền đọc/ghi, quy tắc đồng bộ và trách nhiệm thay đổi để đánh giá được phạm vi tác động.

## 5. Quy trình dựng đồ thị từ mã nguồn và dữ liệu

Hãy dựng đồ thị theo một luồng nghiệp vụ hoặc một thay đổi dự kiến. Quy trình sau giúp tránh thu thập quá nhiều quan hệ không liên quan.

### Bước 1: Xác định câu hỏi và phạm vi

Chọn một câu hỏi cụ thể, ví dụ:

- Nếu thay đổi hợp đồng lưu đơn hàng, những module nào phải xem xét?
- Nếu đổi schema bảng `orders`, thành phần nào đang đọc hoặc ghi bảng đó?
- Nếu thay nhà cung cấp thanh toán, những lời gọi nào đi qua adapter thanh toán?

Chọn một điểm bắt đầu và một phạm vi đủ nhỏ để kiểm chứng. Ghi lại hệ thống, thư mục, service hoặc luồng nghiệp vụ đang được khảo sát.

### Bước 2: Liệt kê nút và ranh giới

Tạo danh sách các module, class, service và tài nguyên dữ liệu có liên quan. Đặt tên nút theo tên có thể tìm thấy trong mã nguồn hoặc cấu hình. Nếu hai tên khác nhau cùng chỉ một thành phần, ghi bí danh để tránh đếm thành hai nút.

Ở bước này, hãy xác định ranh giới sở hữu: module nào quản lý nghiệp vụ, module nào cung cấp hạ tầng, dữ liệu nào thuộc service nào và hệ thống bên ngoài nào được gọi.

### Bước 3: Thu thập cạnh import

Tìm các import và khai báo phụ thuộc từ từng module trong phạm vi. Với mỗi kết quả, ghi module nguồn, module đích, loại phụ thuộc (runtime hay type-only nếu biết) và vị trí bằng chứng như file cùng dòng mã.

Nếu import đi qua barrel file hoặc package trung gian, hãy lần theo nguồn định nghĩa khi điều đó cần thiết để hiểu đúng ranh giới.

### Bước 4: Thu thập cạnh lời gọi

Lần theo các phương thức quan trọng từ điểm vào của luồng nghiệp vụ. Ghi bên gọi, bên được gọi và cách xác định đích:

- gọi trực tiếp đến hàm/lớp cụ thể;
- gọi qua interface hoặc abstraction;
- gọi đến implementation được DI cung cấp;
- gọi qua event, callback, framework hoặc mạng.

Nếu không thể xác định đích runtime một cách chắc chắn, ghi cạnh đến abstraction và đánh dấu đích cụ thể là chưa xác minh. Không suy đoán implementation chỉ từ tên interface.

### Bước 5: Thu thập cạnh truy cập dữ liệu

Tìm truy vấn SQL, ORM mapping, repository method, cache key, thao tác file và message schema. Ghi rõ tài nguyên, bên đọc/ghi và thao tác tương ứng. Với dữ liệu quan trọng, kiểm tra schema hoặc hợp đồng dữ liệu để xác định đúng tên và ý nghĩa trường.

### Bước 6: Hợp nhất và gắn nguồn bằng chứng

Mỗi cạnh nên có ít nhất:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| `source` | Thành phần phụ thuộc. |
| `target` | Thành phần hoặc tài nguyên được phụ thuộc. |
| `kind` | `import`, `call`, `read`, `write`, `consume`, `publish`, `implements` hoặc loại phù hợp khác. |
| `evidence` | File/dòng mã, cấu hình, truy vấn, schema, trace hoặc tài liệu hợp đồng. |
| `confidence` | Đã xác minh, suy ra từ mã tĩnh hay cần kiểm tra lúc chạy. |
| `scope` | Phạm vi hoặc môi trường áp dụng, nếu quan hệ chỉ tồn tại ở một cấu hình. |

Gắn bằng chứng giúp người khác kiểm tra được vì sao cạnh tồn tại. Nó cũng giúp phân biệt quan hệ đang hoạt động với quan hệ chỉ được suy ra từ mã nguồn hoặc cấu hình ít dùng.

### Bước 7: Vẽ, rà soát và xác minh

Vẽ các nút và cạnh đã thu thập. Kiểm tra chiều cạnh theo quy ước A → B, tìm cạnh trùng, nút mồ côi bất thường và quan hệ chưa có bằng chứng. Sau đó đối chiếu sơ đồ với luồng chạy, cấu hình triển khai hoặc trace ở môi trường phù hợp.

Đồ thị là mô hình có phạm vi và thời điểm. Hãy ghi rõ phiên bản mã nguồn, môi trường và thời điểm thu thập để người đọc biết giới hạn của nó.

## 6. Ví dụ tổng hợp: luồng thanh toán đơn hàng

Giả sử ứng dụng có các thành phần:

- `CheckoutController` nhận yêu cầu thanh toán.
- `CheckoutService` điều phối nghiệp vụ.
- `OrderRepository` là hợp đồng lưu đơn hàng.
- `MySqlOrderRepository` triển khai hợp đồng bằng MySQL.
- `ReportingService` đọc bảng tổng hợp đơn hàng.
- `orders` là bảng lưu dữ liệu đơn hàng.

Đoạn mã rút gọn:

```typescript
// checkout-service.ts
import type { OrderRepository } from "../ports/order-repository";

export class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}

// mysql-order-repository.ts
import { pool } from "./database-pool";

export class MySqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    await pool.query("INSERT INTO orders (id, total) VALUES (?, ?)", [
      order.id,
      order.total,
    ]);
  }
}

// reporting-service.ts
export async function orderTotals(db: DatabaseClient) {
  return db.query("SELECT total FROM orders");
}
```

Từ import và lời gọi, ta thấy `CheckoutService` phụ thuộc vào hợp đồng `OrderRepository` và gọi `save`. Adapter MySQL triển khai hợp đồng, sử dụng database client và ghi vào bảng `orders`. `ReportingService` đọc trực tiếp cùng bảng.

```mermaid
flowchart LR
    C[CheckoutController] -->|call| S[CheckoutService]
    S -->|import / call| P[OrderRepository port]
    A[MySqlOrderRepository] -->|implements| P
    S -.->|runtime wiring / dispatch| A
    A -->|import / call| D[Database client]
    A -->|write| T[(orders table)]
    R[ReportingService] -->|read| T
```

Tất cả mũi tên đều theo quy ước **nút nguồn phụ thuộc vào nút đích**. Đường nét đứt cho biết đích triển khai được nối lúc chạy; nó không có nghĩa `CheckoutService` phải import trực tiếp class MySQL.

Một bảng cạnh mẫu:

| Nguồn | Đích | Loại cạnh | Bằng chứng |
|---|---|---|---|
| `CheckoutController` | `CheckoutService` | `call` | Handler gọi `checkout()`. |
| `CheckoutService` | `OrderRepository` | `import`, `call` | Import type và gọi `save()`. |
| `MySqlOrderRepository` | `OrderRepository` | `implements` | Khai báo triển khai hợp đồng. |
| `CheckoutService` | `MySqlOrderRepository` | `runtime-wiring` | Composition root truyền adapter vào constructor. |
| `MySqlOrderRepository` | `DatabaseClient` | `import`, `call` | Import pool và gọi `query()`. |
| `MySqlOrderRepository` | `orders` | `write` | Câu lệnh `INSERT`. |
| `ReportingService` | `orders` | `read` | Câu lệnh `SELECT`. |

Nếu thay đổi schema `orders`, đồ thị chỉ ra ít nhất hai thành phần cần xem xét: adapter ghi dữ liệu và service báo cáo đọc dữ liệu. Nếu chỉ xem import hoặc call graph giữa các module nghiệp vụ, quan hệ dữ liệu chung này có thể bị bỏ sót.

Ví dụ cũng gợi ra một câu hỏi kiến trúc: `ReportingService` có nên đọc trực tiếp bảng nội bộ hay nên dùng một read model/API được công bố? Đồ thị không tự quyết định câu trả lời; nó cung cấp bằng chứng để nhóm đánh giá mức độ phụ thuộc vào schema và quyền sở hữu dữ liệu.

## 7. Dùng đồ thị để lần theo tác động thay đổi

Với quy ước A → B nghĩa là A phụ thuộc vào B, khi B thay đổi ta cần tìm những nút có cạnh đi **vào B**. Đó là các bên phụ thuộc trực tiếp. Tiếp tục lần ngược từ các nút này để tìm phụ thuộc gián tiếp.

Ví dụ, nếu `OrderRepository` thay đổi hợp đồng:

1. Tìm các nút có cạnh `import`, `call` hoặc `implements` hướng đến `OrderRepository`.
2. Kiểm tra các bên triển khai hợp đồng, bên gọi và các test dùng hợp đồng.
3. Tiếp tục xem thành phần nào phụ thuộc vào các nút vừa tìm được.
4. Đánh dấu những cạnh liên quan trực tiếp đến phần hợp đồng bị thay đổi; không mặc định mọi cạnh đều bị ảnh hưởng như nhau.

Nếu bảng `orders` thay đổi, tìm các cạnh `read` và `write` hướng đến nút `orders`. Tập hợp này cho biết các bên tiêu thụ hoặc cập nhật dữ liệu cần được đánh giá. Sau đó lần tiếp các module phụ thuộc vào chúng để hiểu phạm vi lan truyền.

### Một số chỉ dấu hữu ích

Với quy ước cạnh đã chọn:

- **Fan-in / số bên phụ thuộc trực tiếp:** số cạnh đi vào một nút. Nút có fan-in cao thường có nhiều bên sử dụng; thay đổi hợp đồng của nó có thể cần phối hợp rộng.
- **Fan-out / số phụ thuộc trực tiếp:** số cạnh đi ra từ một nút. Nút có fan-out cao phải phối hợp với nhiều thành phần và có thể khó kiểm thử độc lập.
- **Phụ thuộc bắc cầu:** quan hệ qua một hoặc nhiều nút trung gian. Một thay đổi có thể lan đến bên không gọi trực tiếp thành phần ban đầu.
- **Chu trình:** một nhóm nút có đường phụ thuộc quay trở lại nút ban đầu. Chu trình làm khó tách module, kiểm thử và thay đổi độc lập.
- **Điểm dữ liệu dùng chung:** bảng, schema, cache hoặc topic có nhiều cạnh đọc/ghi. Đây có thể là nơi thay đổi dữ liệu gây ảnh hưởng rộng dù các service không gọi trực tiếp nhau.

Fan-in cao không tự động là lỗi. Một hợp đồng ổn định, có tài liệu và kiểm thử tốt có thể được nhiều thành phần sử dụng an toàn. Tương tự, fan-out cao đôi khi phản ánh đúng vai trò điều phối. Cần xem loại cạnh, độ ổn định, mức độ quan trọng của hành vi và khả năng kiểm thử trước khi kết luận.

### Tìm chu trình phụ thuộc

Ví dụ `OrderService → CustomerService → PricingService → OrderService` cho thấy ba module phụ thuộc vòng tròn. Một thay đổi ở hợp đồng của một module có thể buộc cả nhóm phải xem xét cùng lúc. Khi gặp chu trình:

1. Xác định trách nhiệm nào đang bị trộn hoặc gọi ngược.
2. Tìm hợp đồng nhỏ hơn mà cả hai phía cần.
3. Cân nhắc tách chính sách nghiệp vụ khỏi chi tiết hạ tầng hoặc đưa sự kiện qua một ranh giới rõ ràng.
4. Chỉ tái cấu trúc khi có lợi ích cụ thể; không phá chu trình bằng cách thêm lớp trung gian không có trách nhiệm rõ.

## 8. Công cụ và cách xác minh

Có thể kết hợp nhiều nguồn để dựng đồ thị:

| Nguồn | Hữu ích để tìm | Giới hạn cần nhớ |
|---|---|---|
| Phân tích tĩnh mã nguồn | Import, tham chiếu kiểu, lời gọi trực tiếp, một số chu trình. | Có thể bỏ sót dynamic dispatch, reflection, cấu hình và plugin. |
| Tìm kiếm mã nguồn | SQL, tên bảng, cache key, file path, endpoint, event topic. | Kết quả trùng tên hoặc nằm trong test/migration cần được phân loại. |
| Cấu hình DI và bootstrap | Quan hệ nối abstraction với implementation. | Có thể khác nhau theo môi trường hoặc feature flag. |
| Trace và log lúc chạy | Lời gọi thực tế giữa process/service, thứ tự và đích được chọn. | Chỉ phản ánh các luồng đã chạy trong khoảng thu thập. |
| Schema và hợp đồng dữ liệu | Bảng, cột, event schema, quyền đọc/ghi và phiên bản. | Cần ghép với mã nguồn để biết thành phần nào sử dụng. |
| Kiểm thử | Hợp đồng được dùng và các tương tác đã được kiểm chứng. | Test không bao phủ không chứng minh rằng không tồn tại phụ thuộc. |

Không nên coi một công cụ duy nhất là nguồn sự thật đầy đủ. Hãy kết hợp phân tích tĩnh với kiểm tra cấu hình và xác minh lúc chạy ở những ranh giới quan trọng. Nếu có nhiều môi trường, ghi rõ môi trường nào được dùng để thu thập cạnh runtime.

## 9. Sai lầm thường gặp khi dựng đồ thị

- **Đảo chiều mũi tên:** nếu A gọi B nhưng vẽ B → A, việc tìm bên bị ảnh hưởng sẽ sai. Luôn nhắc lại quy ước A → B là A phụ thuộc B.
- **Chỉ nhìn import:** import không thể hiện đầy đủ lời gọi runtime, cấu hình DI, truy cập dữ liệu hoặc giao tiếp qua message broker.
- **Chỉ nhìn call graph:** các module có thể phụ thuộc cùng schema hoặc trạng thái dùng chung mà không gọi trực tiếp nhau.
- **Coi import là bằng chứng gọi:** type-only import hoặc import không được dùng không chứng minh có lời gọi runtime.
- **Gộp mọi quan hệ thành một cạnh không nhãn:** mất thông tin đọc/ghi, hợp đồng, triển khai và cấu hình.
- **Chọn mức nút không nhất quán:** sơ đồ trở nên khó hiểu hoặc che khuất một phụ thuộc quan trọng.
- **Bỏ qua cấu hình và framework:** DI, reflection, callback và event có thể tạo quan hệ chỉ thấy được lúc chạy.
- **Kết luận không có phụ thuộc từ việc không tìm thấy:** truy cập gián tiếp, SQL sinh bởi ORM, dynamic loading hoặc tên tài nguyên được cấu hình có thể không xuất hiện trong tìm kiếm đơn giản.
- **Đánh đồng mọi cạnh với cùng mức rủi ro:** một import kiểu ổn định khác với ghi trực tiếp vào bảng dùng chung; cần xem ngữ nghĩa và phạm vi thay đổi.

## 10. Checklist hoàn thành đồ thị phụ thuộc

- [ ] Câu hỏi phân tích và phạm vi hệ thống đã được xác định.
- [ ] Mức chi tiết của nút được chọn nhất quán.
- [ ] Chiều cạnh thống nhất: A → B nghĩa là A phụ thuộc vào B.
- [ ] Import trực tiếp, re-export và type-only import được phân biệt khi cần.
- [ ] Lời gọi trực tiếp, lời gọi qua abstraction và đích runtime được ghi nhận.
- [ ] Dữ liệu đọc/ghi, schema, cache, file và message topic liên quan đã được kiểm tra.
- [ ] Mỗi cạnh quan trọng có loại, bằng chứng và mức độ xác minh.
- [ ] Đã tìm bên phụ thuộc trực tiếp, phụ thuộc bắc cầu và chu trình.
- [ ] Đã đối chiếu đồ thị với cấu hình hoặc trace ở ranh giới quan trọng.
- [ ] Đã ghi phiên bản mã nguồn, môi trường và thời điểm của đồ thị.

Đồ thị phụ thuộc có ích khi nó giúp trả lời một câu hỏi thay đổi cụ thể: thành phần nào phụ thuộc vào hợp đồng đang đổi, ai đọc hoặc ghi dữ liệu liên quan, và cần kiểm tra những ranh giới nào. Bắt đầu từ import, lần theo lời gọi, bổ sung truy cập dữ liệu rồi xác minh bằng cấu hình và hoạt động lúc chạy sẽ tạo ra bức tranh đáng tin cậy hơn để cải thiện liên kết giữa các thành phần.
