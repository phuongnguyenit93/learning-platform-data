# Kiểm chứng các đường lỗi, tác dụng phụ và tính độc lập giữa kiểm thử

Một use case tạo đơn hàng thường đi qua nhiều bước: giữ hàng, xin xác nhận thanh toán, lưu đơn và phát thông báo cho các module khác. Test chỉ kiểm tra “khi mọi thứ thành công thì trả về mã đơn” chưa đủ. Nếu cổng thanh toán từ chối, hệ thống có giải phóng hàng đã giữ không? Nếu database lỗi sau khi thanh toán được xác nhận, hệ thống có hoàn tác hoặc đối soát không? Nếu test chạy sau một test khác, dữ liệu cũ có làm kết quả thay đổi không?

Đây là những câu hỏi về **đường lỗi (error paths), tác dụng phụ (side effects) và tính độc lập giữa kiểm thử (test isolation)**. Một bài test đáng tin cậy phải kiểm tra cả điều hệ thống làm và điều hệ thống không được làm khi một bước thất bại. Nó cũng phải cho cùng kết quả khi chạy riêng, chạy cùng suite hoặc chạy song song trong điều kiện được hỗ trợ.

Bài học thuộc chương **Kiểm thử và chẩn đoán** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp. Trong bài này, ta dùng các lỗi có chủ đích để kiểm tra hành vi thất bại, side effect, compensation, idempotency và isolation; từ đó tìm ra nơi một use case đang trộn trách nhiệm hoặc phụ thuộc vào trạng thái ngoài tầm kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt happy path, business rejection và infrastructure failure.
2. Liệt kê side effect có thể xảy ra trước, trong và sau mỗi bước của một use case.
3. Viết test xác minh side effect cần xảy ra và side effect phải không xảy ra khi lỗi.
4. Kiểm tra compensation, idempotency và retry khi quy trình gồm nhiều hệ thống.
5. Phân biệt state verification với behavior verification, tránh mock quá mức.
6. Nhận diện test phụ thuộc dữ liệu dùng chung, thứ tự chạy, clock, random, environment hoặc tác vụ bất đồng bộ.
7. Cô lập test bằng fixture riêng, fake có trạng thái rõ, transaction cleanup và dependency được inject.
8. Chọn unit, component, integration và end-to-end test theo loại lỗi cần phát hiện.
9. Dùng failure matrix, mutation hoặc fault injection có chọn lọc để đánh giá độ bao phủ đường lỗi.
10. Chẩn đoán flaky test và liên hệ các vấn đề testability với Long Method, Large Class, Shotgun Surgery và các smell liên quan.

## 2. Ba loại kết quả không nên gộp

Khi một bước xử lý không tiếp tục, nguyên nhân có thể thuộc ba nhóm:

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Business rejection** | Yêu cầu không thỏa quy tắc nghiệp vụ | Hết hàng, thẻ bị từ chối, đơn đã hủy |
| **Infrastructure failure** | Không thể hoàn thành thao tác do dependency hoặc môi trường | Database timeout, provider mất kết nối |
| **Unexpected defect** | Code gặp trạng thái hoặc lỗi ngoài dự kiến | Null không hợp lệ, invariant bị phá, lỗi lập trình |

Ba loại có thể dẫn đến response khác nhau, retry khác nhau và side effect khác nhau. Hết hàng thường không cần retry ngay; timeout có thể thử lại nếu thao tác an toàn; bug bất ngờ cần được ghi nhận và xử lý như lỗi hệ thống.

### 2.1. Happy path chỉ là một phần hợp đồng

Happy path cho biết luồng thành công. Nó không chứng minh hệ thống:

- Không ghi đơn khi thanh toán bị từ chối.
- Giải phóng reservation nếu bước tiếp theo thất bại.
- Không phát event thành công khi transaction rollback.
- Không tạo hai lần thu tiền khi request bị retry.
- Không giữ trạng thái global giữa các test.

Một test suite có nhiều happy-path test nhưng thiếu các trường hợp này vẫn có thể bỏ sót lỗi nghiêm trọng.

### 2.2. Đường lỗi cần được mô tả trước khi viết test

Với mỗi bước, hãy ghi:

1. Điều kiện để bước bắt đầu.
2. Side effect có thể phát sinh.
3. Những lỗi có thể xảy ra.
4. Trạng thái đã thay đổi trước khi lỗi xuất hiện.
5. Hành động bù trừ hoặc cách phục hồi.
6. Trạng thái cuối cùng mà caller được phép quan sát.

Nếu không biết một bước đã tạo side effect nào, rất khó viết test có ý nghĩa cho lỗi xảy ra sau bước đó.

## 3. Side effect là gì và vì sao cần kiểm tra?

Side effect là thay đổi hoặc tương tác quan sát được bên ngoài phép tính thuần:

- Ghi hoặc xóa dữ liệu.
- Gửi tiền, authorize/capture/void payment.
- Giữ hoặc giải phóng hàng.
- Gửi email, SMS, webhook hoặc message.
- Ghi file, cache, audit log hoặc metric.
- Thay đổi trạng thái singleton, biến môi trường hoặc clock giả.

Không phải side effect nào cũng xấu. Một use case thường tồn tại để tạo side effect. Điều cần kiểm tra là **side effect đúng, đúng thời điểm, đúng số lần và không xảy ra khi điều kiện chưa cho phép**.

### 3.1. Phân biệt kết quả với tương tác

Nếu test tính discount, kiểm tra số tiền đầu ra thường đủ. Nếu test use case thu tiền, chỉ kiểm tra response thành công chưa đủ; cần xác minh gateway được gọi với số tiền và idempotency key đúng, và không có lệnh thu tiền thứ hai.

### 3.2. Side effect không xảy ra cũng là một assertion

Khi payment bị từ chối:

- Không lưu đơn ở trạng thái confirmed.
- Không ghi event OrderConfirmed.
- Không gọi shipment provider.
- Có thể phải giải phóng inventory reservation.

Các assertion “không gọi” này bảo vệ những bất biến quan trọng như “không giao đơn chưa thanh toán” hoặc “không công bố một đơn chưa được xác nhận”.

## 4. Tình huống xuyên suốt: đặt hàng qua nhiều bước

Giả sử use case SubmitOrder thực hiện:

1. Kiểm tra và giữ hàng trong kho.
2. Xin authorization từ payment provider.
3. Xác nhận đơn trong Orders.
4. Ghi một outbox event cùng transaction với đơn đã xác nhận.
5. Một publisher riêng gửi event đến các consumer.

Các module có owner riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| **SubmitOrderUseCase** | Điều phối quy trình đặt hàng |
| **InventoryPort** | Giữ và giải phóng hàng |
| **PaymentPort** | Authorize và void khoản thanh toán |
| **OrderStore** | Lưu đơn và outbox theo transaction |
| **OutboxPublisher** | Phát event đã commit |
| **Billing/Customer Notification** | Phản ứng với event theo hợp đồng riêng |

Ví dụ dùng authorization thay vì capture ngay. Quy trình thanh toán thật có thể khác; cần tuân theo provider và nghiệp vụ cụ thể. Mục tiêu là làm rõ side effect và trạng thái khi từng bước lỗi.

### 4.1. Failure matrix trước khi viết test

| Điểm lỗi | Side effect đã xảy ra | Hành vi cần kiểm chứng |
| --- | --- | --- |
| Reserve thất bại | Chưa có payment authorization | Không authorize, không confirm, không outbox event |
| Payment bị từ chối | Inventory đã reserve | Release reservation; không confirm đơn |
| Payment timeout | Kết quả provider có thể chưa rõ | Dùng idempotency/reconciliation; không tạo authorization trùng |
| Lưu đơn thất bại | Reservation và authorization đã có | Void authorization, release reservation; không có event đã commit |
| Outbox publisher lỗi | Đơn và outbox đã commit | Giữ outbox để retry; không rollback đơn đã xác nhận |
| Consumer nhận event lặp | Event có thể đã được xử lý | Consumer idempotent, không tạo side effect trùng |

Failure matrix giúp test bao phủ theo từng điểm lỗi thay vì chỉ viết một test “nếu lỗi thì throw”.

### 4.2. Sơ đồ luồng và điểm lỗi

~~~mermaid
flowchart TD
    A["Submit order"] --> B["Reserve inventory"]
    B --> C{"Reserved?"}
    C -->|No| X["Return failure"]
    C -->|Yes| D["Authorize payment"]
    D --> E{"Authorized?"}
    E -->|No| F["Release reservation"]
    F --> X
    E -->|Yes| G["Commit order + outbox"]
    G --> H{"Commit success?"}
    H -->|No| I["Void payment + release stock"]
    I --> X
    H -->|Yes| J["Return accepted"]
    J --> K["Outbox publisher retries delivery"]
~~~

Outbox publisher chạy sau commit. Nếu publisher tạm thời lỗi, đơn vẫn đã được xác nhận; đó là lỗi giao nhận event, không phải lý do để xóa đơn hoặc void thanh toán tự động.

## 5. Định nghĩa port và kết quả use case

Các interface giúp kiểm soát side effect trong test. Chúng cũng làm rõ owner của từng hành vi.

~~~ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type SubmitOrder = Readonly<{
  orderId: string;
  customerId: string;
  lines: readonly OrderLine[];
  amountCents: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
}>;

type Reservation = Readonly<{ id: string }>;
type Authorization = Readonly<{ id: string }>;

type ConfirmedOrder = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  authorizationId: string;
  amountCents: number;
  currency: "VND" | "USD";
}>;

interface InventoryPort {
  reserve(
    orderId: string,
    lines: readonly OrderLine[],
    idempotencyKey: string
  ): Promise<Reservation>;
  release(reservationId: string, idempotencyKey: string): Promise<void>;
}

interface PaymentPort {
  authorize(
    orderId: string,
    amountCents: number,
    currency: "VND" | "USD",
    idempotencyKey: string
  ): Promise<Authorization>;
  void(authorizationId: string, idempotencyKey: string): Promise<void>;
}

interface OrderStore {
  confirmAndAppendOutbox(order: ConfirmedOrder): Promise<void>;
}
~~~

Trong production, các port cần thêm authorization, tenant scope, timeout, tracing và contract theo nghiệp vụ. Ví dụ cố ý giữ interface nhỏ để nhìn rõ những side effect cần test.

## 6. Use case có bù trừ rõ ràng

Nếu reserve thành công nhưng payment bị từ chối, reservation phải được release. Nếu payment authorize thành công nhưng commit đơn thất bại, hệ thống cần void authorization và release hàng. Bù trừ không phải rollback phân tán tự động; đó là các hành động nghiệp vụ riêng có thể thất bại.

### 6.1. Giữ lại lỗi gốc và lỗi bù trừ

~~~ts
class WorkflowFailure extends Error {
  constructor(
    readonly causeError: unknown,
    readonly compensationErrors: readonly unknown[]
  ) {
    super("SUBMIT_ORDER_FAILED");
  }
}

async function failWithCompensation(
  causeError: unknown,
  actions: readonly (() => Promise<void>)[]
): Promise<never> {
  const results = await Promise.allSettled(actions.map(action => action()));
  const compensationErrors = results
    .filter((result): result is PromiseRejectedResult => result.status === "rejected")
    .map(result => result.reason);

  throw new WorkflowFailure(causeError, compensationErrors);
}
~~~

Không được bỏ mất lỗi ban đầu khi compensation cũng thất bại. Vận hành cần biết thao tác chính thất bại và hành động bù trừ nào chưa hoàn tất để có thể reconciliation hoặc can thiệp.

### 6.2. Điều phối reserve, authorize và commit

~~~ts
class SubmitOrderUseCase {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderStore
  ) {}

  async execute(command: SubmitOrder): Promise<{ orderId: string }> {
    const reservation = await this.inventory.reserve(
      command.orderId,
      command.lines,
      command.idempotencyKey + ":reserve"
    );

    let authorization: Authorization;
    try {
      authorization = await this.payments.authorize(
        command.orderId,
        command.amountCents,
        command.currency,
        command.idempotencyKey + ":authorize"
      );
    } catch (error) {
      return failWithCompensation(error, [
        () => this.inventory.release(
          reservation.id,
          command.idempotencyKey + ":release"
        )
      ]);
    }

    try {
      await this.orders.confirmAndAppendOutbox({
        orderId: command.orderId,
        customerId: command.customerId,
        reservationId: reservation.id,
        authorizationId: authorization.id,
        amountCents: command.amountCents,
        currency: command.currency
      });
    } catch (error) {
      return failWithCompensation(error, [
        () => this.payments.void(
          authorization.id,
          command.idempotencyKey + ":void"
        ),
        () => this.inventory.release(
          reservation.id,
          command.idempotencyKey + ":release"
        )
      ]);
    }

    return { orderId: command.orderId };
  }
}
~~~

Đây là mô hình minh họa cho một workflow có compensation. Nó giả định lệnh reserve, authorize, release và void có thể dùng idempotency key. Trong hệ thống thật, nếu provider trả timeout sau khi đã thực hiện side effect nhưng response bị mất, caller chưa biết authorization có tồn tại hay không. Khi đó cần truy vấn trạng thái theo idempotency key hoặc chạy reconciliation; không được giả định timeout đồng nghĩa thao tác chưa xảy ra.

### 6.3. Commit đơn và outbox phải cùng transaction

OrderStore.confirmAndAppendOutbox cần ghi trạng thái confirmed và bản ghi outbox trong cùng transaction database. Nếu commit thất bại, không có order confirmed và không có outbox event. Publisher riêng đọc outbox đã commit rồi gửi event theo cơ chế retry.

Không nên publish message trực tiếp giữa lúc transaction chưa commit. Nếu publish thành công rồi database rollback, consumer nhận sự kiện cho một đơn không tồn tại. Nếu database commit rồi process crash trước khi publish, outbox giúp phát lại.

## 7. Kiểm tra side effect bằng fake và spy

Một fake có trạng thái cho phép test quan sát kết quả và số lần gọi. Một spy ghi nhận tương tác có ý nghĩa. Chỉ dùng mock cho các hành vi mà contract yêu cầu kiểm tra.

### 7.1. Fake Inventory và Payment

~~~ts
class FakeInventory implements InventoryPort {
  readonly reserved: string[] = [];
  readonly released: string[] = [];
  failReserve = false;

  async reserve(
    orderId: string,
    _lines: readonly OrderLine[],
    _key: string
  ): Promise<Reservation> {
    if (this.failReserve) throw new Error("OUT_OF_STOCK");
    const id = "RES-" + orderId;
    this.reserved.push(id);
    return { id };
  }

  async release(id: string, _key: string): Promise<void> {
    this.released.push(id);
  }
}

class FakePayments implements PaymentPort {
  readonly authorized: string[] = [];
  readonly voided: string[] = [];
  failAuthorize = false;

  async authorize(
    orderId: string,
    _amount: number,
    _currency: "VND" | "USD",
    _key: string
  ): Promise<Authorization> {
    if (this.failAuthorize) throw new Error("PAYMENT_DECLINED");
    const id = "AUTH-" + orderId;
    this.authorized.push(id);
    return { id };
  }

  async void(id: string, _key: string): Promise<void> {
    this.voided.push(id);
  }
}
~~~

Fake này chỉ mô phỏng contract cần cho unit/component test. Nó không chứng minh provider thật xử lý idempotency, timeout hoặc void đúng; những điều đó cần contract/integration test riêng.

### 7.2. Fake OrderStore

~~~ts
class FakeOrderStore implements OrderStore {
  readonly confirmed: ConfirmedOrder[] = [];
  failCommit = false;

  async confirmAndAppendOutbox(order: ConfirmedOrder): Promise<void> {
    if (this.failCommit) throw new Error("DATABASE_COMMIT_FAILED");
    this.confirmed.push(order);
  }
}
~~~

Ở đây confirmed đại diện cho một commit thành công có outbox record. Một fake phức tạp hơn có thể lưu hai collection riêng để test invariant “order và outbox cùng commit hoặc cùng không commit”.

### 7.3. Factory tạo use case cho từng test

~~~ts
function makeSubmitOrderTestRig() {
  const inventory = new FakeInventory();
  const payments = new FakePayments();
  const orders = new FakeOrderStore();
  const useCase = new SubmitOrderUseCase(inventory, payments, orders);

  return { inventory, payments, orders, useCase };
}

function makeSubmitCommand(
  overrides: Partial<SubmitOrder> = {}
): SubmitOrder {
  return {
    orderId: "ORD-TEST-1",
    customerId: "CUS-TEST-1",
    lines: [{ sku: "SKU-1", quantity: 2 }],
    amountCents: 150_000,
    currency: "VND",
    idempotencyKey: "REQ-TEST-1",
    ...overrides
  };
}
~~~

Mỗi test nhận một rig mới. Không chia sẻ fake mutable giữa test, vì các mảng reserved, authorized và confirmed sẽ giữ state của lần chạy trước.

## 8. Test happy path và các side effect mong đợi

~~~ts
import assert from "node:assert/strict";

const successRig = makeSubmitOrderTestRig();
const success = await successRig.useCase.execute(makeSubmitCommand());

assert.deepEqual(success, { orderId: "ORD-TEST-1" });
assert.deepEqual(successRig.inventory.reserved, ["RES-ORD-TEST-1"]);
assert.deepEqual(successRig.inventory.released, []);
assert.deepEqual(successRig.payments.authorized, ["AUTH-ORD-TEST-1"]);
assert.deepEqual(successRig.payments.voided, []);
assert.equal(successRig.orders.confirmed.length, 1);
~~~

Test không chỉ xác nhận response. Nó xác minh reservation, authorization và commit đều xảy ra đúng một lần; không có release hoặc void trong luồng thành công.

## 9. Test đường lỗi: reserve thất bại

Nếu không giữ được hàng, payment và order commit không được gọi.

~~~ts
const reserveFailureRig = makeSubmitOrderTestRig();
reserveFailureRig.inventory.failReserve = true;

await assert.rejects(
  () => reserveFailureRig.useCase.execute(makeSubmitCommand()),
  /OUT_OF_STOCK/
);

assert.deepEqual(reserveFailureRig.inventory.reserved, []);
assert.deepEqual(reserveFailureRig.inventory.released, []);
assert.deepEqual(reserveFailureRig.payments.authorized, []);
assert.deepEqual(reserveFailureRig.payments.voided, []);
assert.equal(reserveFailureRig.orders.confirmed.length, 0);
~~~

Đây là kiểm tra negative side effect: không authorize, không ghi đơn và không release một reservation chưa từng được tạo.

## 10. Test đường lỗi: payment bị từ chối

Reservation đã tồn tại trước khi payment thất bại, nên nó cần được release.

~~~ts
const paymentFailureRig = makeSubmitOrderTestRig();
paymentFailureRig.payments.failAuthorize = true;

await assert.rejects(
  () => paymentFailureRig.useCase.execute(makeSubmitCommand()),
  /SUBMIT_ORDER_FAILED/
);

assert.deepEqual(
  paymentFailureRig.inventory.reserved,
  ["RES-ORD-TEST-1"]
);
assert.deepEqual(
  paymentFailureRig.inventory.released,
  ["RES-ORD-TEST-1"]
);
assert.deepEqual(paymentFailureRig.payments.authorized, []);
assert.equal(paymentFailureRig.orders.confirmed.length, 0);
~~~

Nếu release thất bại, WorkflowFailure phải giữ cả lỗi payment ban đầu lẫn lỗi compensation. Test nên xác minh hệ thống ghi nhận trạng thái cần reconciliation thay vì chỉ assert rằng promise bị reject.

## 11. Test đường lỗi: commit đơn thất bại sau authorization

Đây là nhánh có nhiều side effect cần bù trừ:

~~~ts
const commitFailureRig = makeSubmitOrderTestRig();
commitFailureRig.orders.failCommit = true;

await assert.rejects(
  () => commitFailureRig.useCase.execute(makeSubmitCommand()),
  /SUBMIT_ORDER_FAILED/
);

assert.deepEqual(
  commitFailureRig.payments.authorized,
  ["AUTH-ORD-TEST-1"]
);
assert.deepEqual(
  commitFailureRig.payments.voided,
  ["AUTH-ORD-TEST-1"]
);
assert.deepEqual(
  commitFailureRig.inventory.released,
  ["RES-ORD-TEST-1"]
);
assert.equal(commitFailureRig.orders.confirmed.length, 0);
~~~

Test này kiểm tra rằng lỗi ở bước sau không để lại authorization và reservation như thể quy trình đã thành công. Trong hệ thống thực, void có thể chờ xử lý hoặc bị từ chối; trạng thái compensation pending cần được lưu và retry, không thể chỉ dựa vào một lần gọi.

## 12. Test thứ tự side effect khi thứ tự là một phần contract

Đôi khi chỉ kiểm tra số lần gọi chưa đủ. Ví dụ payment không được authorize trước khi inventory reservation thành công. Có thể dùng spy ghi nhận sequence:

~~~ts
type Step = "reserve" | "authorize" | "confirm" | "release" | "void";

const steps: Step[] = [];

const inventorySpy: InventoryPort = {
  async reserve() {
    steps.push("reserve");
    return { id: "RES-1" };
  },
  async release() {
    steps.push("release");
  }
};

const paymentSpy: PaymentPort = {
  async authorize() {
    steps.push("authorize");
    return { id: "AUTH-1" };
  },
  async void() {
    steps.push("void");
  }
};

const orderSpy: OrderStore = {
  async confirmAndAppendOutbox() {
    steps.push("confirm");
  }
};

const sequenceUseCase = new SubmitOrderUseCase(
  inventorySpy,
  paymentSpy,
  orderSpy
);
await sequenceUseCase.execute(makeSubmitCommand());
assert.deepEqual(steps, ["reserve", "authorize", "confirm"]);
~~~

Đoạn minh họa nên dùng một union đầy đủ cho tất cả step trong test thực tế; ở đây các cast được thêm để rút gọn ví dụ. Không nên dùng sequence assertion cho mọi lời gọi nội bộ. Chỉ kiểm tra thứ tự khi nó bảo vệ một bất biến hoặc side effect có ý nghĩa.

## 13. Idempotency và retry: một request không được tạo side effect lặp

Request có thể bị gửi lại do client timeout, gateway retry hoặc message được giao ít nhất một lần. Nếu use case không có idempotency, một order có thể giữ hàng hoặc authorize nhiều lần.

### 13.1. Idempotency key là hợp đồng của side effect

Một thao tác có side effect nên nhận key ổn định theo ý định nghiệp vụ. Nếu cùng một lệnh được retry, provider/repository cần trả lại kết quả trước hoặc đảm bảo không lặp thao tác. Key phải được tạo từ request/business command và giữ ổn định qua retry; không tạo UUID mới ở mỗi lần thử.

### 13.2. Test cùng một key

Fake đơn giản có thể mô phỏng hành vi idempotent:

~~~ts
class IdempotentFakePayment implements PaymentPort {
  private readonly byKey = new Map<string, Authorization>();
  readonly authorizeCalls: string[] = [];
  readonly voidCalls: string[] = [];

  async authorize(
    orderId: string,
    _amount: number,
    _currency: "VND" | "USD",
    key: string
  ): Promise<Authorization> {
    this.authorizeCalls.push(key);
    const existing = this.byKey.get(key);
    if (existing) return existing;

    const created = { id: "AUTH-" + orderId };
    this.byKey.set(key, created);
    return created;
  }

  async void(id: string, key: string): Promise<void> {
    this.voidCalls.push(id + ":" + key);
  }
}
~~~

Đây chỉ là fake theo contract dự kiến. Test provider thật phải xác minh semantics của idempotency key, thời hạn lưu key, response khi payload khác nhau và cách truy vấn trạng thái khi timeout.

### 13.3. Timeout sau side effect là trạng thái không chắc chắn

Một payment provider có thể đã authorize thành công nhưng response bị mất trên mạng. Client nhận timeout, nhưng không thể kết luận authorization chưa tồn tại. Retry bằng key mới có thể tạo khoản authorize thứ hai. Retry bằng key cũ hoặc truy vấn theo key giúp xác định trạng thái.

Test cần mô phỏng:

- Provider ghi nhận authorization rồi ném timeout.
- Lần gọi lại với cùng key trả về cùng authorization.
- Use case không tạo thêm một authorization khác.
- Nếu kết quả vẫn không xác định, workflow đánh dấu pending/reconciliation thay vì báo thất bại chắc chắn.

## 14. Outbox và consumer: kiểm tra side effect sau commit

Một use case có thể lưu đơn và outbox trong transaction, còn publisher gửi event sau. Hai tầng có trách nhiệm khác nhau:

- **OrderStore:** bảo đảm order và outbox cùng commit hoặc cùng rollback.
- **OutboxPublisher:** retry gửi event cho tới khi được xác nhận theo chính sách.
- **Consumer:** xử lý event idempotent, không tạo side effect trùng khi nhận lại.

### 14.1. Test transaction boundary

Integration test với database thật hoặc môi trường tương đương nên xác minh:

1. Khi confirm thành công, order confirmed và outbox record đều tồn tại.
2. Khi transaction fail, cả hai đều không tồn tại.
3. Không có event được publish trước commit.

Fake OrderStore có thể kiểm tra use case gọi một contract, nhưng không chứng minh transaction database hoạt động.

### 14.2. Test duplicate delivery

Consumer có thể lưu eventId đã xử lý hoặc dùng unique constraint trên business key. Test gửi cùng event hai lần và xác minh side effect nghiệp vụ chỉ xảy ra một lần.

Không nên giả định broker bảo đảm exactly-once end-to-end. Hệ thống thường phải thiết kế cho at-least-once delivery và consumer idempotency.

## 15. Tính độc lập giữa các test

Một test độc lập khi kết quả của nó không phụ thuộc test khác đã chạy trước, dữ liệu còn sót, thời điểm thực tế hoặc thứ tự scheduler ngoài contract. Độc lập không có nghĩa mọi test phải chạy trong process riêng; nó có nghĩa **mỗi test kiểm soát state và tài nguyên mà nó cần**.

### 15.1. Dấu hiệu test phụ thuộc nhau

- Test B chỉ pass sau khi test A tạo một record.
- Test thất bại khi chạy song song nhưng pass khi chạy riêng.
- Test dùng cùng email, order ID hoặc unique key cố định trong database.
- Test thay đổi biến môi trường nhưng không khôi phục.
- Test dùng Date.now() và thất bại gần thời điểm đổi ngày.
- Test tạo timer/event listener nhưng không cleanup.
- Test dựa vào thứ tự phần tử trong collection không có guarantee.
- Test dùng singleton cache đã được test trước làm nóng.

### 15.2. Một test phải tự chuẩn bị và tự dọn dữ liệu

Mỗi test nên tạo fixture riêng, dùng ID duy nhất hoặc namespace riêng, rồi dọn tài nguyên sau khi hoàn thành. Nếu test dùng transaction rollback, cần hiểu transaction có bao phủ được connection/worker mà code đang dùng hay không.

## 16. Cô lập database và dữ liệu test

### 16.1. Không dùng ID cố định trên database dùng chung

~~~ts
// Có thể xung đột khi chạy song song hoặc chạy lại.
await repository.insert({
  id: "ORDER-1",
  customerId: "CUSTOMER-1"
});
~~~

Nếu hai test cùng insert ORDER-1, một test có thể gặp unique constraint. Nếu test khác xóa record này trong cleanup, nó có thể xóa dữ liệu mà test kia đang cần.

### 16.2. Tạo ID riêng theo test

~~~ts
function testId(prefix: string): string {
  return prefix + "-" + crypto.randomUUID();
}

const orderId = testId("ORDER");
const customerId = testId("CUSTOMER");
~~~

Trong môi trường cần reproducibility, có thể dùng ID từ test name/worker ID hoặc generator seed cố định thay vì random. Điều quan trọng là **không va chạm giữa test** và có thể truy vết khi thất bại.

### 16.3. Transaction rollback có giới hạn

Transaction per test hữu ích khi mọi thao tác dùng cùng connection/transaction context. Nó có thể không dọn được:

- Worker chạy trên connection khác.
- Message đã publish ra broker.
- Email hoặc webhook đã gửi.
- File đã ghi ngoài transaction.
- Background job còn chạy.

Các side effect ngoài database cần fake, namespace riêng, cleanup rõ hoặc test environment cô lập.

### 16.4. Cleanup phải an toàn khi test thất bại

Dùng afterEach/finally để dọn tài nguyên ngay cả khi assertion fail. Cleanup không nên xóa theo một điều kiện quá rộng như “xóa mọi đơn test”; nó nên xóa đúng ID/namespace mà test sở hữu. Nếu cleanup thất bại, ghi nhận lỗi để tránh rò rỉ dữ liệu âm thầm.

## 17. Clock, random, environment và global state

### 17.1. Clock phải có thể kiểm soát

Không để domain policy gọi Date.now() rải rác nếu thời gian là một phần quyết định. Inject Clock hoặc truyền instant vào hàm:

~~~ts
interface Clock {
  now(): Date;
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}
  now(): Date {
    return new Date(this.instant);
  }
}
~~~

Tạo Date mới khi trả về giúp caller không sửa object instant dùng chung. Test có thể kiểm tra hạn coupon, deadline hoặc retry window ở thời điểm cố định.

### 17.2. Random và ID generator

Nếu code gọi Math.random() để chọn retry jitter hoặc tạo token, test có thể không ổn định. Inject RandomSource/IdGenerator hoặc seed generator trong test. Không dùng seed chung mutable giữa các test chạy song song.

### 17.3. Environment variable

Test thay process.env cần lưu giá trị cũ và khôi phục trong finally/afterEach. Nếu nhiều test chạy song song trong cùng process, thay global env có thể gây race. Tốt hơn là parse env thành config tại composition root rồi truyền config bất biến vào object cần dùng.

### 17.4. Singleton, cache và module state

Cache singleton có thể làm test thứ hai nhận dữ liệu test thứ nhất. Có thể tạo instance mới mỗi test, cung cấp reset có kiểm soát hoặc dùng namespace. Không dựa vào việc test runner tình cờ chạy file theo thứ tự cố định.

## 18. Tác vụ bất đồng bộ và race condition trong test

### 18.1. Không bỏ quên Promise

~~~ts
// Không an toàn: assertion có thể chạy trước tác vụ bất đồng bộ.
publisher.publish(event);
assert.equal(outbox.sent.length, 1);
~~~

Hãy await tác vụ hoặc đợi một điều kiện đồng bộ rõ ràng. Nếu test không chờ promise, lỗi có thể xuất hiện sau khi test đã kết thúc hoặc bị runner bỏ qua.

### 18.2. Tránh sleep tùy tiện

~~~ts
// Fragile: máy chậm có thể cần lâu hơn, máy nhanh phải chờ vô ích.
await new Promise(resolve => setTimeout(resolve, 500));
~~~

Thay bằng promise hoàn thành, fake scheduler, polling có timeout và điều kiện quan sát được. Không dùng một khoảng sleep cố định làm bằng chứng message đã được xử lý.

### 18.3. Dọn timer và listener

Test đăng ký event listener hoặc interval phải gỡ listener/clear timer sau khi hoàn thành. Nếu không, test khác có thể nhận event cũ, process không thoát hoặc side effect chạy muộn.

### 18.4. Test race cần điều khiển thứ tự một cách tường minh

Nếu muốn kiểm tra hai request cùng cập nhật một version, dùng barrier/latch trong test để cho cả hai cùng đọc version trước khi một request commit. Không dựa vào timing ngẫu nhiên để “hy vọng” tạo race.

## 19. Chọn loại test theo side effect

| Loại test | Side effect phù hợp để kiểm tra | Không chứng minh được một mình |
| --- | --- | --- |
| Unit | Quy tắc thuần, nhánh lỗi, invariant | SQL, transaction, provider thật |
| Component | Use case phối hợp port/fake, compensation được gọi | Hành vi thực của DB/provider |
| Integration | Transaction, schema, adapter, serialization | Toàn bộ luồng người dùng |
| Contract | Request/response/event compatibility | Vận hành end-to-end |
| End-to-end | Luồng qua nhiều boundary thực | Bao phủ mọi tổ hợp lỗi hiếm |

Một test suite tốt dùng các tầng bổ trợ nhau. Không cần chạy mọi permutation qua end-to-end; hãy kiểm tra phần lớn nhánh logic ở unit/component, contract ở boundary và một số luồng quan trọng bằng integration/e2e.

## 20. Đo chất lượng kiểm chứng và chẩn đoán flaky test

| Chỉ số/bằng chứng | Có thể chỉ ra | Cách dùng |
| --- | --- | --- |
| Tỷ lệ lỗi được mô phỏng trong failure matrix | Độ bao phủ các điểm lỗi đã biết | Đối chiếu với rủi ro nghiệp vụ |
| Số assertion về side effect không xảy ra | Bất biến âm có được bảo vệ | Chỉ thêm assertion có ý nghĩa |
| Test pass riêng nhưng fail trong suite | State leakage hoặc thứ tự phụ thuộc | Chạy lại theo seed/order và kiểm tra global state |
| Test fail khi chạy song song | Collision tài nguyên hoặc race | Namespace dữ liệu, cô lập connection |
| Số lần retry/fallback trong test | Chính sách resilience có được xác minh | Phân biệt retry hợp lệ với retry che lỗi |
| Flaky rate theo test | Mức độ không ổn định | Ưu tiên test có tần suất fail cao |
| Thời gian cleanup và tài nguyên rò rỉ | Isolation/cleanup chưa tốt | Theo dõi record, listener, timer, container |
| Mutation score trên nhánh quan trọng | Test có phát hiện thay đổi logic không | Xem mutation bị sống sót ở error branch |
| Số lỗi production do side effect trùng | Idempotency/retry chưa đủ | Truy vết key, eventId và provider |

Không có một coverage percentage nào chứng minh đường lỗi đã được kiểm tra đầy đủ. Một nhánh có thể được thực thi nhưng không có assertion kiểm tra side effect; coverage cao vẫn bỏ sót bug.

### 20.1. Mutation testing có thể tìm assertion yếu

Thử cố ý bỏ lệnh release reservation hoặc bỏ kiểm tra payment state. Nếu test vẫn xanh, suite có thể chưa bảo vệ bất biến đó. Mutation testing nên tập trung vào logic rủi ro; không cần chạy toàn bộ mutation trên mọi file nếu chi phí quá lớn.

### 20.2. Re-run không phải cách sửa flaky test

Retry test tự động có thể giúp CI hoàn tất, nhưng nếu dùng để che lỗi ngẫu nhiên thì độ tin cậy giảm. Hãy thu thập seed, thứ tự chạy, worker ID, thời gian, log side effect và tài nguyên dùng chung để tìm nguyên nhân.

## 21. Liên hệ với các code smell trong học phần

| Code smell | Liên hệ với error path và test isolation | Dấu hiệu cần xem |
| --- | --- | --- |
| **Long Method** | Một method trộn nhiều bước và compensation | Test phải kích hoạt nhiều nhánh không liên quan |
| **Large Class** | Một class sở hữu nhiều dependency/side effect | Fixture cần dựng nhiều collaborator chỉ cho một hành vi |
| **Divergent Change** | Nhiều chính sách lỗi làm một class thay đổi | Mỗi error category có owner hoặc policy riêng? |
| **Shotgun Surgery** | Một thay đổi side-effect policy phải sửa nhiều consumer | Retry, event hoặc cleanup logic bị sao chép? |
| **Duplicate Code** | Nhiều test tự viết cleanup hoặc fake không nhất quán | Có test utility theo contract chung không? |
| **Feature Envy** | Service đọc state nội bộ để quyết định hành vi | Quyết định có thuộc aggregate/owner không? |
| **Inappropriate Intimacy** | Test phải sửa private state của object khác | API công khai có diễn đạt được hành vi cần test? |

Các smell chỉ là giả thuyết ban đầu. Một use case orchestration có nhiều bước không tự động là Long Method; một integration test cần nhiều adapter không tự động là Large Class. Hãy xem xét trách nhiệm, dependency và đường thay đổi trước khi refactor.

## 22. Quy trình viết test đường lỗi và isolation

1. **Viết happy path trước:** ghi rõ kết quả và side effect cần xảy ra.
2. **Vẽ failure matrix:** đánh dấu từng bước có thể lỗi và trạng thái đã thay đổi trước đó.
3. **Xác định bất biến:** ví dụ không confirm đơn nếu payment chưa authorize; không publish event trước commit.
4. **Chọn failure point:** mô phỏng business rejection, timeout, database failure và lỗi compensation.
5. **Kiểm tra positive/negative side effects:** đúng số lần gọi, đúng payload, và những hành động bị cấm.
6. **Kiểm tra idempotency:** retry cùng key, duplicate event và response timeout không tạo side effect trùng.
7. **Cô lập fixture:** mỗi test sở hữu data, fake, clock, ID và resource riêng.
8. **Kiểm soát async:** await promise, dọn timer/listener, đồng bộ message bằng condition thay vì sleep.
9. **Chọn tầng test:** unit/component cho nhánh logic; integration cho transaction/adapter; E2E cho một số luồng trọng yếu.
10. **Chạy độc lập, theo suite và song song:** so sánh kết quả, thu thập seed và phát hiện state leakage.
11. **Đánh giá test có thể phát hiện bug không:** thử mutation nhỏ ở nhánh lỗi và side effect.
12. **Refactor theo bằng chứng:** tách policy/port/compensation khi có trách nhiệm rõ; không xóa assertion hoặc side effect chỉ để test dễ.

## 23. Bài tập tình huống và gợi ý lời giải

### Bài 1. Payment bị từ chối sau khi đã giữ hàng

Inventory reserve thành công, payment provider trả PAYMENT_DECLINED. Test hiện chỉ assert promise reject.

**Gợi ý:** Bổ sung assertion reservation được release đúng một lần, payment authorize đúng một lần, order không confirmed và không có outbox event. Nếu release thất bại, xác minh lỗi compensation được giữ lại.

### Bài 2. Database lỗi sau authorization

Payment authorize thành công, OrderStore commit thất bại.

**Gợi ý:** Test void authorization và release reservation. Thêm trường hợp void hoặc release thất bại để bảo đảm workflow ghi nhận trạng thái cần reconciliation. Với provider thật, kiểm tra idempotency key.

### Bài 3. Timeout không rõ kết quả

Payment provider đã tạo authorization nhưng response bị mất. Client retry request.

**Gợi ý:** Retry cùng idempotency key hoặc truy vấn trạng thái theo key; không tạo key mới. Test provider fake mô phỏng side effect trước timeout và trả lại authorization cũ ở lần retry.

### Bài 4. Test pass riêng nhưng fail trong suite

Hai test cùng dùng order ID ORDER-1 và một test cleanup xóa toàn bộ dữ liệu có prefix ORDER.

**Gợi ý:** Mỗi test cần namespace/ID riêng; cleanup chỉ xóa resource test sở hữu. Kiểm tra parallel execution và transaction connection scope.

### Bài 5. Event được gửi hai lần

Outbox publisher gửi lại event vì ACK bị mất; consumer tạo hai shipment notification.

**Gợi ý:** Consumer cần idempotency theo eventId hoặc business key. Test duplicate delivery và xác minh side effect chỉ xảy ra một lần.

### Bài 6. Test phụ thuộc thời gian thực

Coupon hết hạn lúc nửa đêm; test đôi khi fail khi chạy gần thời điểm chuyển ngày.

**Gợi ý:** Inject Clock hoặc truyền instant vào policy. Test boundary trước, đúng và sau thời điểm hết hạn; không dùng Date.now() trực tiếp trong logic cần kiểm chứng.

### Bài 7. Test async dùng sleep

Test publish event rồi sleep 500 ms trước khi kiểm tra consumer.

**Gợi ý:** Chờ promise/ack hoặc một điều kiện quan sát được với timeout; dọn listener và background task. Sleep cố định không bảo đảm message đã được xử lý.

### Bài 8. Coverage cao nhưng vẫn giao đơn chưa thanh toán

Mọi nhánh trong SubmitOrderUseCase đều được chạy, nhưng test không assert rằng Fulfillment không được gọi khi payment fail.

**Gợi ý:** Thêm negative side-effect assertion hoặc mutation test bỏ guard payment. Coverage không thay thế assertion về invariant.

### Bài 9. Compensation thất bại

Payment decline, Inventory.release cũng timeout.

**Gợi ý:** Giữ cả lỗi gốc và lỗi compensation; lưu trạng thái pending cleanup/reconciliation, metric và retry có idempotency. Không coi workflow đã rollback hoàn toàn.

### Bài 10. Test dùng fake database

Fake repository trả lỗi đúng như mong đợi nhưng production transaction vẫn commit một nửa dữ liệu.

**Gợi ý:** Fake chỉ kiểm tra logic use case. Bổ sung integration test với database thật hoặc môi trường tương đương để kiểm tra transaction và outbox atomicity.

## 24. Checklist review

Trước khi chấp nhận test cho một use case có side effect, hãy hỏi:

1. Happy path có xác minh kết quả và các side effect cần thiết không?
2. Mỗi failure point đã có test phù hợp với loại lỗi chưa?
3. Khi lỗi xảy ra, side effect nào đã xảy ra và side effect nào phải không xảy ra?
4. Compensation có được gọi đúng, và lỗi compensation có được giữ lại không?
5. Retry có idempotency key ổn định và giới hạn rõ không?
6. Timeout có thể là kết quả không chắc chắn sau side effect không?
7. Outbox chỉ phát event sau commit và consumer có chịu duplicate delivery không?
8. Mỗi test có fixture, ID, fake và resource riêng không?
9. Clock, random, environment, singleton và cache có được kiểm soát không?
10. Promise, timer, listener và background task có được await/cleanup không?
11. Test có pass độc lập, theo suite và khi chạy song song không?
12. Test double có mô phỏng đúng contract, và integration test có bảo vệ adapter/transaction thật không?
13. Assertion có bảo vệ invariant hay chỉ kiểm tra method đã được gọi?
14. Có thể dùng mutation nhỏ để xác nhận test phát hiện lỗi quan trọng không?

## 25. Tổng kết

Kiểm thử đáng tin cậy phải bảo vệ cả **đường thành công, đường lỗi và tác dụng phụ**. Khi một bước thất bại, test cần chứng minh hệ thống không tạo trạng thái hoặc thông báo sai, đồng thời thực hiện compensation hoặc reconciliation theo hợp đồng. Retry, outbox và consumer cần idempotency vì timeout và duplicate delivery không bảo đảm side effect chưa xảy ra hoặc chỉ xảy ra một lần.

Tính độc lập giữa test đòi hỏi mỗi test kiểm soát dữ liệu, clock, random, environment, singleton và tác vụ bất đồng bộ mà nó sử dụng. Chạy test riêng, chạy cả suite và chạy song song là những cách quan sát khác nhau; test chỉ ổn định ở một chế độ chưa đủ.

Hãy bắt đầu bằng failure matrix và invariant, sau đó chọn test double hoặc môi trường thật theo loại side effect cần xác minh. Một test tốt không chỉ nói “lệnh bị lỗi”; nó chứng minh **điều gì đã xảy ra, điều gì không được xảy ra, trạng thái nào cần phục hồi và vì sao test tiếp theo không bị ảnh hưởng**. Đây là bằng chứng thiết thực để chẩn đoán trách nhiệm, dependency và khả năng bảo trì của hệ thống.
