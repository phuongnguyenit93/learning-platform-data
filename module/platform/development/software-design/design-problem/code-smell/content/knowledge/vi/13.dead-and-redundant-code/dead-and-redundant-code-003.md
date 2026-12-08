# Phân biệt không được gọi trực tiếp với không được dùng thực tế

Khi tìm tên một hàm trong dự án, bạn thấy **không có chỗ nào viết lời gọi `someFunction(...)`**. Liệu hàm đó là *dead code* và có thể xóa? Câu trả lời là **chưa thể kết luận**: hàm có thể được truyền như callback, đăng ký trong event registry, được framework kích hoạt theo route, được plugin gọi qua tên, hoặc được người dùng của một thư viện gọi từ bên ngoài repository.

Ngược lại, một hàm có nhiều chỗ tham chiếu vẫn có thể không còn tác dụng thực tế nếu mọi đường đi tới nó đều bất khả thi trong cấu hình sản phẩm đang hỗ trợ. Một đoạn mã cũng có thể **được thực thi nhưng dư thừa** vì kết quả không ai dùng và nó không có tác dụng phụ quan sát được. Muốn dọn đúng, phải phân biệt được các trường hợp đó.

Trong chương **Mã chết và dư thừa** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học tập trung vào cách đánh giá **không được gọi trực tiếp** so với **không được dùng thực tế**, kiểm chứng bằng ngữ cảnh, call graph, test, cấu hình và bằng chứng runtime. Đây là một phần của tư duy chẩn đoán code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*: xác định rủi ro trách nhiệm và khả năng bảo trì rồi chọn một bước refactoring có kiểm chứng, không xóa máy móc theo số lần tìm thấy tên hàm.

**Mục tiêu học tập:** phân biệt *unreferenced*, *unreachable*, *dead* và *redundant*; nhận ra nhiều kiểu sử dụng gián tiếp; chọn bằng chứng phù hợp để xác nhận mã thực sự không còn cần thiết; và xóa hoặc đơn giản hóa mã trong phạm vi an toàn mà không phá các hợp đồng công khai.

## 1. Bốn khái niệm cần tách bạch

Các từ “không được dùng”, “không được gọi” và “mã chết” thường bị trộn lẫn trong code review. Nên diễn đạt chính xác hơn:

| Khái niệm | Ý nghĩa thực dụng | Ví dụ | Điều **chưa** thể suy ra |
| --- | --- | --- | --- |
| **Không có lời gọi trực tiếp** | Không tìm thấy lời gọi bằng tên, chẳng hạn `calculateFee(...)`, trong vùng mã đã tìm. | `handler` được truyền vào `register("paid", handler)`. | Không thể kết luận hàm không chạy. |
| **Không có tham chiếu tĩnh** | IDE/analyzer không tìm thấy nơi sử dụng biểu tượng trong phạm vi nó phân tích. | Hàm export được framework tìm bằng cấu hình chuỗi. | Không loại trừ gọi động hoặc client bên ngoài. |
| **Không thể đi tới (unreachable)** | Một nhánh hoặc câu lệnh không thể được thực thi theo điều kiện/đường chạy đã xác định. | Câu lệnh nằm sau `return` vô điều kiện trong cùng nhánh. | Không chứng minh các hàm khác cùng file cũng không dùng. |
| **Mã chết/không còn dùng thực tế** | Qua phân tích hợp đồng, entry point và các môi trường được hỗ trợ, mã không còn cần thiết cho hành vi phải duy trì. | Hàm private cũ không được tham chiếu, không đăng ký, không bị gọi động, không thuộc API và không có side effect khởi tạo. | Không nên tự khẳng định chắc chắn nếu chưa kiểm tra đủ phạm vi. |
| **Mã dư thừa (redundant)** | Đoạn mã có thể chạy, nhưng có thể loại bỏ hoặc đơn giản hóa mà vẫn giữ hành vi quan sát được. | Nhánh `if/else` cùng trả một biểu thức thuần như nhau. | Việc “trông giống nhau” chưa chứng minh hai nhánh tương đương. |

Điểm quan trọng là **bằng chứng âm tính có phạm vi**. Không thấy một lời gọi trong file hiện tại chỉ chứng minh điều gì đã được tìm ở file ấy. Không thấy trong toàn repository cũng chỉ nói về mã mà công cụ quan sát được: plugin, cấu hình, reflection, khách hàng bên ngoài và môi trường chưa được kiểm tra có thể nằm ngoài phạm vi đó.

### So sánh một số tình huống

- `function legacyFormat(...)` không được export, tham chiếu hay đăng ký: **ứng viên mã chết**, nhưng vẫn nên kiểm tra đường biên và test trước khi xóa.
- `function onOrderPaid(...)` chỉ được truyền vào event registry: **được sử dụng gián tiếp**, không phải mã chết.
- `export function parseLegacyPayload(...)` không có caller nội bộ: có thể vẫn là **API của package** được ứng dụng khác dùng.
- Nhánh `if (false) { ... }` trong một build cụ thể: **không thể chạy trong build đó**, nhưng phải xét cấu hình build/feature flag khác.
- Hai nhánh `if (valid) return price; else return price;`: đều có thể chạy, nhưng **điều kiện kiểm tra có thể dư thừa** nếu `valid` là phép tính thuần, không ném lỗi hoặc gây tác dụng phụ và không nằm trong cơ chế khác.

Không gọi trực tiếp là **dấu hiệu cần điều tra**, không phải định nghĩa của dead code.

## 2. Một hàm có thể được sử dụng bằng những đường nào?

Để đánh giá đúng, phải tìm từ **entry point** — nơi hệ thống bắt đầu thực thi hoặc nơi một actor bên ngoài có thể gọi vào — rồi lần theo các quan hệ sử dụng, bao gồm quan hệ động.

| Đường sử dụng | Mô tả | Ví dụ thường gặp |
| --- | --- | --- |
| **Gọi trực tiếp** | Một hàm được gọi bằng tên biểu tượng. | `calculateTotal(cart)`. |
| **Tham chiếu như giá trị** | Hàm được truyền, trả về, đặt vào object hoặc danh sách. | `items.map(normalizeItem)`, `button.onClick = submitOrder`. |
| **Đăng ký callback/event** | Hệ thống giữ tham chiếu và gọi sau khi có sự kiện. | `bus.on("order.paid", handlePaid)`. |
| **Dependency injection** | Container khởi tạo hoặc chọn implementation qua token/cấu hình. | Đăng ký `PaymentGateway` và framework resolve khi xử lý request. |
| **Reflection/lookup động** | Tên symbol, property, route, action được tra vào runtime. | `handlers[message.type](message)`. |
| **Framework convention** | Framework tự tìm class, method, annotation hoặc file theo quy ước. | HTTP route, command handler, scheduled job, lifecycle hook. |
| **Module side effect** | Chỉ cần import module đã chạy mã khởi tạo/đăng ký. | `import "./registerMetrics"`. |
| **API/public contract** | Code được thư viện hoặc service khác sử dụng ngoài vùng tìm kiếm. | Hàm export từ package, endpoint HTTP, message consumer. |
| **Cấu hình và dữ liệu ngoài** | Một key trong file cấu hình, database hay message dẫn tới handler. | Tên task từ scheduler, template hoặc action được chọn bằng chuỗi. |

Một project có thể dùng nhiều cơ chế cùng lúc. Bởi vậy, phân tích “Find All References” là điểm bắt đầu tốt nhưng **không thay thế việc hiểu cách ứng dụng khởi động và đăng ký chức năng**.

### Entry point là thứ cần xác định trước

Ở ứng dụng web, entry point có thể là HTTP route, event consumer, cron job hoặc CLI command; ở package, **public exports** là điểm mà bên ngoài có thể gọi. Ở framework, một method tên `execute` hoặc `handle` có thể được gọi do quy ước mà không có lời gọi trực tiếp nào trong repository.

Nếu không biết **điểm vào và môi trường đang hỗ trợ**, ta không biết miền cần xét để khẳng định đoạn mã là không thể dùng.

## 3. Ví dụ: không ai gọi `handlePaidOrder(...)` trực tiếp, nhưng hàm vẫn chạy

Giả sử một service nhận sự kiện thanh toán từ hàng đợi. Tên sự kiện được gửi trong message; dispatcher tra bảng handler tại runtime.

### 3.1. Cách đăng ký handler bằng tham chiếu hàm

```ts
type OrderEvent = Readonly<{
  orderId: string;
  customerEmail: string;
}>;

type OrderEventType = "order.paid" | "order.cancelled";
type OrderHandler = (event: OrderEvent) => Promise<void>;
type HandlerTable = Partial<Record<OrderEventType, OrderHandler>>;

type SendReceipt = (email: string, orderId: string) => Promise<void>;

export function createOrderHandlers(
  sendReceipt: SendReceipt
): HandlerTable {
  async function handlePaidOrder(event: OrderEvent): Promise<void> {
    await sendReceipt(event.customerEmail, event.orderId);
  }

  return {
    "order.paid": handlePaidOrder,
  };
}

export async function dispatchOrderEvent(
  handlers: HandlerTable,
  type: OrderEventType,
  event: OrderEvent
): Promise<void> {
  const handler = handlers[type];
  if (handler) {
    await handler(event);
  }
}
```

Tìm chuỗi `handlePaidOrder(` có thể chỉ thấy **khai báo hàm**. Không có nơi nào gọi thẳng `handlePaidOrder(event)`. Tuy nhiên:

1. `createOrderHandlers` tạo hàm `handlePaidOrder` và đặt nó làm **giá trị** dưới khóa `"order.paid"`.
2. Consumer nhận loại sự kiện dưới dạng `type`, chẳng hạn `"order.paid"`.
3. `dispatchOrderEvent` tra `handlers[type]`, sau đó gọi qua biến `handler`.
4. Kết quả là email biên nhận được gửi qua dependency `sendReceipt`.

Hàm **không có lời gọi trực tiếp bằng tên** nhưng **có đường thực thi rõ ràng**. Xóa hàm sẽ làm sự kiện `"order.paid"` không còn hành vi gửi biên nhận; điều này không được phát hiện chỉ bằng số lượng chuỗi lời gọi.

### 3.2. Test chứng minh đường sử dụng gián tiếp

```ts
import { expect, it, vi } from "vitest";
import { createOrderHandlers, dispatchOrderEvent } from "./order-events";

it("sự kiện order.paid gọi handler dù không có lời gọi trực tiếp", async () => {
  const sendReceipt = vi.fn(async (_email: string, _orderId: string) => {});
  const handlers = createOrderHandlers(sendReceipt);

  await dispatchOrderEvent(handlers, "order.paid", {
    orderId: "ORD-42",
    customerEmail: "buyer@example.test",
  });

  expect(sendReceipt).toHaveBeenCalledOnce();
  expect(sendReceipt).toHaveBeenCalledWith(
    "buyer@example.test",
    "ORD-42"
  );
});

it("một event chưa đăng ký không tự ý gửi biên nhận", async () => {
  const sendReceipt = vi.fn(async (_email: string, _orderId: string) => {});

  await dispatchOrderEvent(
    createOrderHandlers(sendReceipt),
    "order.cancelled",
    { orderId: "ORD-43", customerEmail: "buyer@example.test" }
  );

  expect(sendReceipt).not.toHaveBeenCalled();
});
```

Đoạn test dùng **Vitest** và giả định hai hàm được export từ file `order-events.ts`. Đây là test mức unit của dispatcher và handler, không thay thế integration test xác nhận consumer thực sự nhận message từ broker và khởi tạo bảng handler như production.

**Điểm cần phân biệt:** tham chiếu tĩnh `"order.paid": handlePaidOrder` có thể được IDE tìm thấy nếu tìm **mọi tham chiếu**, không chỉ tìm cú pháp lời gọi `handlePaidOrder(`. Nhưng với reflection hoặc tên hàm xuất hiện trong cấu hình ngoài, ngay cả “Find All References” cũng có thể bỏ sót. Phải chọn đúng loại bằng chứng.

## 4. Những trường hợp không có lời gọi trực tiếp nhưng không được xóa

### 4.1. HTTP route và framework convention

```ts
async function getOrderStatusRoute(request: Request): Promise<Response> {
  // Đọc đơn hàng theo request...
  return new Response("ok");
}

export const routes = {
  "GET /orders/:id/status": getOrderStatusRoute,
};
```

Trong ví dụ về registry, router/framework có thể truy cập `routes[routeKey]` khi có request. Không có lời gọi trực tiếp `getOrderStatusRoute(request)` trong code ứng dụng nhưng route vẫn là **một entry point hợp lệ**. Với các framework khác, route còn có thể được phát hiện qua decorator, annotation, tên file hoặc metadata; cách hoạt động phải được xác minh ở chính framework dùng trong hệ thống.

Đừng xóa route vì test nội bộ không gọi nó. Hãy xem routing table, tài liệu API, contract tests, traffic và client bên ngoài.

### 4.2. Export công khai của thư viện

```ts
// public-api.ts
export function parseReceiptId(raw: string): string {
  if (raw.trim().length === 0) {
    throw new Error("Receipt ID cannot be empty");
  }
  return raw.trim();
}
```

Không tìm thấy caller ở repository **không chứng minh export không được dùng**. Một package có thể được nhiều dự án khác import. Việc xóa `parseReceiptId` có thể phá API tương thích ngược; cần xem public exports, bản phát hành, người dùng, kế hoạch deprecation và versioning.

Ngay cả khi không có traffic gần đây, một API hiếm dùng cho xử lý sự cố hoặc dữ liệu lịch sử vẫn có thể thuộc hợp đồng sản phẩm. **Không quan sát thấy** không đồng nghĩa **không có ai phụ thuộc**.

### 4.3. Lifecycle hook, scheduled task và job hiếm chạy

Một method `onShutdown` được runtime gọi khi dừng tiến trình; một job `reconcileYearEnd` chỉ chạy cuối năm. Báo cáo coverage từ một bộ test thường ngày hoặc telemetry trong vài ngày có thể bằng 0 dù những đoạn này quan trọng.

Khi điều tra, hãy xem **lịch chạy, config, môi trường triển khai, trigger và sự kiện hiếm**. Kiểm thử riêng đường thất bại và hoạt động định kỳ nếu chúng nằm trong hợp đồng.

### 4.4. Module được import vì side effect

```ts
// entrypoint.ts
import "./register-metrics";
```

Một module có thể đăng ký metric, polyfill hoặc plugin ngay khi import. Bỏ import vì không thấy symbol nào được dùng có thể làm biến mất hành vi khởi tạo. Nếu cân nhắc tree shaking hoặc bỏ import, phải xác nhận **module có side effect không**, cấu hình bundler và kết quả build thực tế. Không giả định mọi import không gắn tên đều dư thừa.

### 4.5. Dùng ở compile time nhưng không có lời gọi runtime

Một `type` hoặc `interface` chỉ được import với `import type` không tồn tại như hàm runtime, nhưng vẫn là một phần của **hợp đồng TypeScript**. Xóa kiểu vì “không có lời gọi” là nhầm lẫn khái niệm. Nếu một type thật sự không được tham chiếu ở bất kỳ nơi nào thuộc contract được duy trì, có thể dọn riêng sau khi kiểm tra.

## 5. Một đoạn có tham chiếu vẫn có thể không được dùng thực tế

Việc tìm thấy tham chiếu cũng chưa chứng minh mã đang sống. Mấu chốt là liệu có **đường đi khả thi từ entry point** trong các cấu hình và môi trường được hỗ trợ.

### 5.1. Nhánh bất khả thi theo cấu hình cố định

```ts
function calculateHandlingFeeVnd(
  amountVnd: number,
  useOldRule: boolean
): number {
  if (useOldRule) {
    return amountVnd >= 300_000 ? 0 : 30_000;
  }
  return amountVnd >= 500_000 ? 0 : 30_000;
}

const feeVnd = calculateHandlingFeeVnd(420_000, false);
```

Trong **lời gọi cụ thể** trên, nhánh quy tắc cũ không chạy. Nhưng hàm vẫn cho phép `useOldRule = true`. Nếu một caller khác, cấu hình triển khai hoặc feature flag có thể bật nhánh cũ thì **không được xóa chỉ vì bộ test hiện tại luôn truyền `false`**.

Nếu đã xác minh toàn bộ entry point đang được hỗ trợ **luôn dùng chính sách mới**, không còn client phụ thuộc tham số cũ, và owner xác nhận nhánh cũ hết hiệu lực, ta có thể lên kế hoạch đơn giản hóa:

```ts
function calculateHandlingFeeVnd(amountVnd: number): number {
  return amountVnd >= 500_000 ? 0 : 30_000;
}
```

Đây là **thay đổi chữ ký hàm**, nên phải cập nhật hoặc duy trì tương thích cho caller theo phạm vi API. Nếu nhánh cũ vẫn được hợp đồng cho phép thì phép xóa không còn là refactoring bảo toàn hành vi.

### 5.2. Tác dụng phụ của điều kiện và lời gọi

Đừng tối ưu một nhánh chỉ vì hai `return` giống nhau mà bỏ qua điều kiện có side effect:

```ts
function notifyAndCheck(): boolean {
  auditAttempt(); // Có tác dụng phụ quan sát được.
  return true;
}

function decidePrice(priceVnd: number): number {
  if (notifyAndCheck()) {
    return priceVnd;
  }
  return priceVnd;
}
```

Trong hàm `decidePrice`, hai đường đều trả cùng giá trị, nhưng điều kiện `notifyAndCheck()` còn gọi `auditAttempt()`. Thay cả hàm bằng `return priceVnd` sẽ **bỏ tác dụng phụ** và thay đổi hợp đồng.

Với điều kiện **thuần** và không thể ném lỗi hoặc thay đổi thứ tự đánh giá có ý nghĩa, một `if/else` có hai nhánh giống nhau mới là ứng viên đơn giản hóa. Mã **dư thừa** phải được xác định theo **hành vi quan sát được**, không phải chỉ theo giá trị trả về cuối cùng.

### 5.3. Code không thể tới, nhưng việc xóa vẫn có phạm vi

```ts
function doubleIfPositive(value: number): number {
  if (value <= 0) return 0;
  return value * 2;
  // Dòng dưới không thể chạy trong luồng đồng bộ này:
  // console.log("processed", value);
}
```

Ở đây dòng `console.log` **đã bị comment** nên không chạy vì lý do đó, chứ không nên dùng nó làm ví dụ duy nhất về mã không thể tới. Một ví dụ thực sự về mã phía sau `return` trong cùng đường đi:

```ts
function amountWithFee(amountVnd: number): number {
  return amountVnd + 30_000;
  const diagnostic = "unreachable";
  // Câu lệnh khởi tạo diagnostic không thể được thực thi.
}
```

Một số cấu hình TypeScript/linter có thể báo unreachable code. Dọn câu lệnh không thể tới thường tương đối đơn giản, nhưng cần kiểm tra cách build, directive hoặc generator và đảm bảo không vô tình thay đổi điều kiện/`return` khác trong quá trình sửa.

## 6. Phân biệt dead code và redundant code

Hai vấn đề thường được nhắc cùng nhau nhưng không giống nhau:

| Tình huống | Có chạy? | Có thể dọn khi nào? |
| --- | --- | --- |
| Hàm private không có caller/registry/đường phản chiếu và không thuộc API | Theo bằng chứng hiện tại, không có đường đi | Khi đã kiểm tra entry point, config, test và các bên phụ thuộc cần thiết. |
| Nhánh luôn `false` trong một build, nhưng bật ở build khác | Có thể chạy ở môi trường khác | Chỉ bỏ nếu nhánh hết thuộc mọi cấu hình/hợp đồng được hỗ trợ. |
| Điều kiện thuần với hai nhánh giống nhau | Có chạy | Có thể đơn giản hóa nếu không đổi giá trị, lỗi và thứ tự đánh giá có ý nghĩa. |
| Kết quả trung gian được tính nhưng không được dùng | Có chạy phép tính | Cần kiểm tra phép tính có side effect, ném lỗi, tiêu thụ tài nguyên hay không. |
| Hàm event handler đăng ký trong bảng | Có thể chạy khi sự kiện đến | **Không được xóa** chỉ vì không có lời gọi bằng tên. |
| Hàm export thuộc public package | Có thể được caller bên ngoài gọi | Chỉ đổi/xóa theo chiến lược tương thích công khai. |

### Một phép đơn giản hóa có căn cứ

```ts
type PaymentStatus = "pending" | "paid" | "failed";

function isPaid(status: PaymentStatus): boolean {
  if (status === "paid") {
    return true;
  }
  return false;
}
```

Ở đây điều kiện chỉ so sánh một giá trị chuỗi đã có và cả hai nhánh trả boolean. Có thể viết:

```ts
function isPaid(status: PaymentStatus): boolean {
  return status === "paid";
}
```

Đoạn sau vẫn trả `true` chỉ khi `status` là `"paid"`. Đây là **đơn giản hóa mã dư thừa**, không phải xóa một hàm chết. Nếu phép kiểm tra là một lời gọi có I/O hoặc side effect, không được áp dụng suy luận tương tự chỉ dựa trên vẻ ngoài của hai nhánh.

### Mã bị comment cũng khác mã chết đang biên dịch

`// oldCalculation()` không được runtime thông thường thực thi vì nó nằm trong comment. Nó là dấu hiệu *commented-out code*, có thể dùng lịch sử phiên bản để truy vết. Còn một function vẫn biên dịch nhưng không có đường sử dụng là ứng viên *dead code*. Cách xử lý cả hai đều cần ngữ cảnh, nhưng **bằng chứng thực thi và rủi ro xóa khác nhau**; đặc biệt comment dạng directive có thể được công cụ đọc.

## 7. Phương pháp chẩn đoán từ dấu hiệu đến kết luận

### Bước 1 — Nêu chính xác nghi vấn và phạm vi

Thay vì viết “hàm này không dùng”, hãy ghi: “Không tìm thấy **lời gọi trực tiếp** tới `legacyReceiptFormatter` trong phần source TypeScript của service hiện tại; chưa kiểm tra API, reflection và consumer ngoài”. Một nhận định có phạm vi rõ giúp người review biết cần kiểm chứng tiếp ở đâu.

### Bước 2 — Xác định entry point và hệ thống liên quan

Ghi rõ các nguồn có thể kích hoạt logic:

- HTTP/GraphQL/gRPC endpoints và public exports.
- Event bus, message queue, websocket, webhook và job định kỳ.
- CLI command, cron, migration, installer, lifecycle hook hoặc callback.
- Dependency injection, plugin, reflection, dynamic import, các bảng đăng ký theo chuỗi.
- Frontend, thư viện khác, external clients, phiên bản cũ và cấu hình theo môi trường.

Chỉ liệt kê **những cơ chế thực sự tồn tại trong sản phẩm đang phân tích**; không cần giả định mọi hệ thống đều dùng tất cả cơ chế.

### Bước 3 — Tìm cả lời gọi lẫn tham chiếu giá trị

Tìm toàn bộ biểu tượng trong IDE bằng **Find All References**, bao gồm nơi truyền callback, gán property, export và đăng ký. Tìm theo tên chuỗi mà framework sử dụng, không chỉ tìm cú pháp `symbol(`. Với TypeScript, analyzer có thể nhận ra nhiều tham chiếu tĩnh; nếu ứng dụng dùng reflection, runtime registry, metadata hoặc API ngoài, cần bổ sung cách kiểm tra tương ứng.

**Hãy cẩn thận với các công cụ phát hiện unused exports.** Kết quả phụ thuộc entry point, `tsconfig`, monorepo boundaries, package exports, bộ file được phân tích và khả năng hiểu gọi động. Cảnh báo “unused” là một tín hiệu có ích, **không phải phán quyết nghiệp vụ**.

### Bước 4 — Đọc caller, cấu hình và lịch sử thay đổi

Kiểm tra nơi đăng ký, mã khởi tạo và các cấu hình build/deploy. Tìm PR/issue giải thích tính năng có bị ngừng hỗ trợ không, owner đã quyết định gì, có lịch deprecation hay không. Nếu không tìm thấy nguồn, ghi rõ phần còn chưa chắc thay vì suy đoán rằng code đã chết.

### Bước 5 — Dùng test và runtime evidence đúng cách

Coverage và telemetry giúp đánh giá đường chạy đã quan sát nhưng có giới hạn:

| Bằng chứng | Kết luận có thể hỗ trợ | Không chứng minh được |
| --- | --- | --- |
| Không có tham chiếu theo IDE | Không thấy người dùng tĩnh trong phạm vi dự án đã phân tích. | Không loại trừ gọi động, plugin hay client ngoài. |
| Coverage 0% trong unit tests | Bộ test đó chưa chạy đoạn code. | Không chứng minh production không dùng. |
| Không có hit trong trace 7 ngày | Trong hệ thống, môi trường và khoảng thời gian quan sát chưa ghi nhận hit. | Không loại trừ job hàng tháng, đường lỗi hiếm hoặc telemetry bị lấy mẫu. |
| Contract/API inventory không liệt kê symbol | Chưa xác nhận nó thuộc API được ghi nhận. | Không loại trừ consumer không được quản lý hoặc tích hợp cũ. |
| Chủ sở hữu xác nhận tính năng ngừng hỗ trợ | Bằng chứng nghiệp vụ quan trọng để dọn. | Không thay thế kiểm tra mọi đường kích hoạt và tương thích. |
| Test contract, build và integration đều đạt sau xóa | Hành vi được kiểm thử trong phạm vi đã định không đổi. | Không chứng minh tuyệt đối rằng mọi tình huống runtime đều được bao phủ. |

**Không đo được không có nghĩa không tồn tại.** Một nhánh xử lý sự cố mất kết nối, một thủ tục cuối năm hoặc một API dành cho khách hàng ít hoạt động có thể không xuất hiện trong dữ liệu quan sát ngắn hạn.

### Bước 6 — Đánh giá khả năng xóa và mức độ rủi ro

Nếu hàm là private, thuần, không export, không tham chiếu, không đăng ký và mọi đường vào được khảo sát rõ, rủi ro xóa thường thấp hơn một handler có thể được gọi từ message broker hoặc một public API. Với tác vụ thanh toán, kiểm tra quyền, migration và dữ liệu lịch sử, cần tăng mức kiểm chứng tương xứng.

### Bước 7 — Thực hiện bước nhỏ và xác nhận

Xóa một hàm đã được xác nhận không dùng hoặc đơn giản hóa một biểu thức dư thừa. Sau đó kiểm tra build/typecheck, test hành vi và contract liên quan, đọc diff, xác nhận không xóa registration, side effect hoặc public export ngoài ý muốn. **Không tiện tay sửa các quy tắc nghiệp vụ khác trong cùng bước dọn mã**.

## 8. Ca đối chiếu: một hàm thực sự là ứng viên mã chết

Giả sử trong module giá đơn hàng vẫn còn một helper tính phí giao hàng theo ngưỡng cũ:

```ts
function legacyShippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 300_000 ? 0 : 30_000;
}

export function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

Nhìn riêng file này, `legacyShippingFeeVnd` **có vẻ không được sử dụng**. Nhưng trước khi xóa cần kiểm tra:

1. Hàm private này có được truyền cho callback, lưu trong registry hoặc dùng qua một đường build/codegen đặc biệt không?
2. Hàm đang nằm trong module có logic khởi tạo hoặc side effect khác không? Xóa toàn module khác với xóa riêng helper.
3. Có cấu hình/branch ở bản sản phẩm còn được hỗ trợ sử dụng ngưỡng cũ không?
4. Test và chính sách hiện hành xác nhận ngưỡng 500.000đ được áp dụng ở các entry point liên quan chứ?
5. Việc loại bỏ hàm có tác động tới typecheck, build, bundle hoặc public contract không?

Nếu đã xác nhận helper **không export, không được tham chiếu/đăng ký bằng bất kỳ cơ chế được hỗ trợ nào và không còn ràng buộc hợp đồng**, có thể xóa riêng `legacyShippingFeeVnd`:

```ts
export function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

Việc xóa này không thay công thức đang chạy. Nhưng nếu từng có client sử dụng **một export tương tự ở package public**, xóa sẽ có rủi ro khác dù repository hiện tại không có caller; đây là lý do phải phân biệt **helper private** với **API được xuất bản**.

### Test hành vi dùng để bảo vệ đường đang hoạt động

```ts
import { expect, it } from "vitest";
import { shippingFeeVnd } from "./shipping";

it("giữ đúng phí ở ranh giới mới", () => {
  expect(shippingFeeVnd(499_999)).toBe(30_000);
  expect(shippingFeeVnd(500_000)).toBe(0);
  expect(shippingFeeVnd(500_001)).toBe(0);
});

it("giữ kết quả với giá trị thấp và giá trị bằng 0", () => {
  expect(shippingFeeVnd(0)).toBe(30_000);
  expect(shippingFeeVnd(350_000)).toBe(30_000);
});
```

Các test trên bảo vệ **quy tắc hiện hành của ví dụ**, chứ không trực tiếp chứng minh helper cũ không được dùng. Chứng minh đường sử dụng cần kết hợp tham chiếu, entry point và cấu hình; test nhằm xác nhận **hành vi cần giữ sau thay đổi**.

Nếu phát hiện ngưỡng 500.000đ là bug theo đặc tả, việc đổi nó về 300.000đ là **bug fix/requirement change**, không nên hòa lẫn với PR dọn dead code.

## 9. Một quy trình xóa an toàn có thể kiểm tra

```mermaid
flowchart TD
    A["Không thấy lời gọi trực tiếp"] --> B["Tìm mọi tham chiếu, registration, exports"]
    B --> C["Xác định entry points và cấu hình được hỗ trợ"]
    C --> D{"Có đường sử dụng hợp lệ?"}
    D -- "Có" --> E["Giữ; làm rõ hợp đồng và test đường gián tiếp"]
    D -- "Chưa rõ" --> F["Điều tra framework, owner và client bên ngoài"]
    F --> C
    D -- "Không, có bằng chứng" --> G["Phân loại dead hay redundant; đánh giá side effect"]
    G --> H["Bổ sung test/contract và chọn diff nhỏ"]
    H --> I["Xóa hoặc đơn giản hóa"]
    I --> J["Typecheck, build, test, so diff"]
    J --> K{"Hành vi cần giữ được bảo toàn?"}
    K -- "Không" --> L["Khôi phục và điều tra nguyên nhân"]
    L --> C
    K -- "Có" --> M["Ghi phạm vi bằng chứng và lý do vào PR"]
```

Một checklist thực thi ngắn:

1. **Mô tả phát hiện:** chỉ rõ hàm/nhánh, nơi đã tìm và loại bằng chứng chưa có.
2. **Xác định phạm vi:** production, staging, mobile, batch, package consumers, flag và phiên bản được hỗ trợ.
3. **Tìm đường dùng trực tiếp/gián tiếp:** call graph, registry, configuration, public exports, lifecycle.
4. **Xác nhận chức năng cần giữ:** đọc contract, hỏi owner, xem lịch sử lỗi và test.
5. **Bảo vệ hành vi:** unit test, integration/contract test và kiểm tra trường hợp biên theo mức rủi ro.
6. **Thực hiện một diff tối thiểu:** xóa phần đã được xác nhận chết, không thay quy tắc đang có hiệu lực.
7. **Kiểm chứng:** typecheck/build/test, xem side effect, đối chiếu public API và đọc diff.
8. **Giữ khả năng truy vết:** commit/PR nêu lý do, phạm vi kiểm tra và nguồn quyết định có thật. Code cũ đã commit có thể xem từ Git; đừng giữ lại như comment trong source.
9. **Dừng khi đủ:** không mở rộng sang đổi kiến trúc hoặc dọn mọi chỗ “có vẻ ít chạy” mà chưa có bằng chứng.

Khi hệ thống lớn, có thể giảm rủi ro bằng cách **deprecate public API trước**, theo dõi consumer trong một giai đoạn phù hợp và phát hành thay đổi theo versioning. Tuy nhiên, telemetry chỉ hỗ trợ quyết định và có giới hạn về miền quan sát, không phải bằng chứng tuyệt đối.

## 10. Phân biệt loại bỏ mã với refactoring và thay đổi hành vi

| Thay đổi dự định | Phân loại phù hợp | Điều cần kiểm chứng |
| --- | --- | --- |
| Xóa helper private đã chứng minh không có đường dùng | Dọn dead code/refactoring bảo toàn hành vi | Không thay entry point, export, side effect, kết quả. |
| Gộp hai nhánh thuần trả cùng kết quả | Đơn giản hóa redundant code | Điều kiện không có side effect/ngoại lệ đáng giữ; cùng output. |
| Bỏ handler chỉ vì coverage 0% | **Chưa đủ bằng chứng** | Event registry, job hiếm, môi trường, client ngoài. |
| Loại một public export có client cũ | **Thay đổi hợp đồng API** | Kế hoạch deprecation, versioning, migration. |
| Đổi chính sách phí khi xóa helper cũ | Bug fix hoặc requirement change | Acceptance tests và phê duyệt đặc tả mới. |
| Gỡ nhánh feature flag đã hết rollout | Có thể là refactoring trong một phạm vi đã xác nhận | Cấu hình tất cả môi trường, rollback, caller, hợp đồng. |

**Một phép xóa an toàn không được làm mất hành vi cần duy trì.** Đôi khi phát hiện “mã chết” trong quá trình điều tra lại lộ ra một tính năng đáng lẽ phải chạy nhưng đang không được đăng ký. Khi đó việc hợp lý không phải là xóa tính năng, mà là xử lý **bug về đường kích hoạt** với test và hợp đồng riêng.

## 11. Những lỗi chẩn đoán thường gặp

**Dựa vào tìm kiếm chuỗi `name(`.** Bỏ sót việc dùng hàm như giá trị, export/registry và gọi qua property.

**Coi cảnh báo unused của linter là kết luận tuyệt đối.** Linter chủ yếu thấy cấu trúc được cấu hình để phân tích. Một public API hoặc entry point theo convention có thể không có caller nội bộ.

**Coi coverage 0% là bằng chứng mã chết.** Bộ test có thể chưa đi qua nhánh xử lý lỗi, job định kỳ hoặc sự kiện hiếm.

**Nhầm “không chạy trong môi trường dev” với “không chạy trong mọi bản phát hành”.** Feature flags, config theo tenant, migration và sản phẩm cũ có thể bật logic khác.

**Xóa import side-effect chỉ vì không có named import.** Module có thể đăng ký plugin, metric, polyfill hoặc listener khi được nạp.

**Không xét hợp đồng bên ngoài.** Xóa export, route hoặc event name có thể phá consumer khác dù test của repository hiện tại đều đạt.

**Đơn giản hóa biểu thức mà bỏ side effect.** Một điều kiện hay biến trung gian có thể log, gửi event, ném lỗi hoặc đọc dữ liệu tại thời điểm nhất định.

**Gộp dọn dead code với sửa bug.** Xóa helper cũ và đồng thời đổi giá trị làm tròn/ngưỡng/quy tắc khiến khó kiểm chứng mục tiêu nào làm hành vi thay đổi.

**Chỉ giữ code cũ trong comment để “phòng khi cần”.** Nếu mã đã có commit, Git giúp truy lại nội dung; nếu công việc còn sống, ghi ticket/nhánh rõ owner. Comment không phải quy trình rollback.

**Tìm được một tham chiếu rồi ngừng điều tra.** Có thể tham chiếu nằm trong một nhánh không tới được hoặc chỉ thuộc test fixture; phải xét đường từ entry point và hợp đồng thực tế.

## 12. Bài tập thực hành: phân loại ba chức năng “không ai gọi”

Xét code trong một ứng dụng giả định:

```ts
type Message = Readonly<{ orderId: string }>;
type AsyncHandler = (message: Message) => Promise<void>;

async function handleOrderCancelled(message: Message): Promise<void> {
  await restoreInventory(message.orderId);
}

export const eventHandlers: Record<string, AsyncHandler> = {
  "order.cancelled": handleOrderCancelled,
};

export function legacyCouponPercent(): number {
  return 5;
}

function unusedLocalFormatter(value: number): string {
  return "OLD:" + String(value);
}
```

Giả sử IDE không tìm thấy lời gọi `handleOrderCancelled(...)`, `legacyCouponPercent()` hoặc `unusedLocalFormatter(...)`. Nhưng chúng khác nhau:

- `handleOrderCancelled` được lưu trong **eventHandlers**, nên là một handler có thể được dispatcher gọi theo key.
- `legacyCouponPercent` là **public export**; chưa biết consumer bên ngoài có còn gọi không.
- `unusedLocalFormatter` là **ứng viên dead code** nếu đã xác minh không có tham chiếu, đăng ký, side effect hoặc contract nào cần giữ.

### Câu hỏi

1. Vì sao không thể kết luận cả ba hàm là dead code chỉ bằng tìm kiếm `name(`?
2. Cần kiểm tra thêm những nguồn nào để xác minh `handleOrderCancelled` có thể chạy ở production?
3. Nếu thư viện đã publish `legacyCouponPercent` từ nhiều phiên bản, nên xử lý khả năng xóa thế nào?
4. Nếu `unusedLocalFormatter` không được export và không có tham chiếu nào trong phạm vi ứng dụng, bước xóa tối thiểu là gì?
5. Nếu `restoreInventory` thất bại ở một số sự kiện hiếm mà unit test chưa bao phủ, coverage 0% cho handler có nói được gì về việc có nên xóa không?

### Gợi ý lời giải

**Câu 1:** Hàm có thể được tham chiếu mà không có lời gọi trực tiếp bằng tên. `eventHandlers` đang giữ một giá trị hàm, còn một export công khai có thể được gọi từ package khác. Chỉ `unusedLocalFormatter` có vẻ là ứng viên ít rủi ro hơn, nhưng vẫn cần xác nhận phạm vi.

**Câu 2:** Xem consumer của `eventHandlers`, nguồn sự kiện `"order.cancelled"`, cấu hình broker/queue, cách bootstrap service và integration tests. Xem cả policy xử lý retry/idempotency khi `restoreInventory` thất bại để bảo vệ hành vi hiện có.

**Câu 3:** Kiểm tra public API, consumer, thông báo deprecation và versioning. Không xóa một export đã phát hành chỉ vì nội bộ không dùng. Nếu chưa biết mức sử dụng, ghi nhận thiếu dữ liệu thay vì khẳng định chắc chắn.

**Câu 4:** Sau khi xác nhận nó không thuộc API, không có reflection/registry và không có side effect, có thể xóa riêng hàm `unusedLocalFormatter`, chạy typecheck/build/test và đọc diff. Không đổi các handler hoặc quy tắc coupon trong cùng bước.

**Câu 5:** Coverage 0% chỉ nói **bộ test đang quan sát chưa chạy** đoạn này. Sự kiện hủy đơn vẫn có thể xảy ra trong production; lỗi hiếm có thể càng đòi thêm test, không phải xóa logic.

### Tự kiểm tra phân loại

| Phát hiện | Nhận định có căn cứ nhất |
| --- | --- |
| `handler` chỉ xuất hiện như giá trị trong registry | Được tham chiếu gián tiếp; phải kiểm tra đường dispatch. |
| Hàm export không có caller trong monorepo đã tìm | Chưa biết mức dùng bên ngoài; không đủ căn cứ xóa. |
| Hàm private không tham chiếu và không đăng ký, không side effect | Ứng viên dead code mạnh hơn; tiếp tục kiểm chứng phạm vi. |
| Nhánh chỉ chạy khi flag bật ở một tenant hiếm | Vẫn là đường hợp lệ nếu tenant đó được hỗ trợ. |
| Biểu thức thuần tính ra giá trị không dùng | Có thể redundant; kiểm tra lỗi, chi phí và phụ thuộc trước khi bỏ. |
| Câu lệnh sau `return` vô điều kiện | Không thể tới trong đường đi đó; kiểm tra phạm vi rồi dọn. |

## 13. Checklist review trước khi xóa “mã không ai dùng”

1. **Mình đã phân biệt “không có lời gọi trực tiếp” với “không có mọi tham chiếu” chưa?**
2. **Đã biết tất cả loại entry point đang được hỗ trợ chưa?** Route, event, job, CLI, lifecycle, plugin, callback, import side effect?
3. **Công cụ static analysis đã nhìn toàn bộ phạm vi cần thiết chưa?** Package, exports, cấu hình và dynamic lookup?
4. **Có consumer bên ngoài repository không?** API công khai, thư viện, message schema hoặc config cũ?
5. **Bằng chứng runtime có đủ thời gian và môi trường không?** Có chức năng hiếm hoặc telemetry bị lấy mẫu?
6. **Đã xem trạng thái feature flag và các phiên bản được hỗ trợ chưa?**
7. **Mã nghi dư thừa có side effect, lỗi hay thay đổi thứ tự đánh giá không?**
8. **Việc xóa có làm đổi hợp đồng không?** Nếu có, đây có thể là change/deprecation chứ không chỉ refactoring.
9. **Test cần giữ hành vi nào?** Unit, integration, contract, biên, lỗi, tác dụng phụ?
10. **Diff có đủ nhỏ để xác nhận nguyên nhân không?** Có tránh tiện tay sửa các quy tắc khác?
11. **Có nguồn quyết định và cách truy vết không?** Owner, issue/PR, commit, test và phạm vi khảo sát?
12. **Đã biết khi nào không nên xóa chưa?** Nếu một đường sử dụng chưa được xác minh, tiếp tục điều tra hoặc ghi rõ rủi ro thay vì khẳng định mã chết.

**Ghi nhớ:** **Không được gọi trực tiếp không đồng nghĩa không được dùng.** Một hàm có thể sống qua callback, registry, framework, cấu hình hoặc API bên ngoài. Ngược lại, mã có tham chiếu vẫn có thể là dead code nếu không có đường thực thi hợp lệ, và mã chạy được vẫn có thể dư thừa nếu loại bỏ không đổi hành vi quan sát được. Chẩn đoán đúng phải đi từ **entry point → tham chiếu/đường kích hoạt → hợp đồng → test và bằng chứng thực tế**, rồi mới chọn bước dọn nhỏ có thể kiểm chứng.
