# Chẩn đoán hàm dài xử lý nhiều bước và đề xuất ranh giới tách

Một use case xác nhận đơn hàng bắt đầu bằng việc tải khách hàng và giỏ hàng, kiểm tra điều kiện, tính giảm giá và phí vận chuyển, giữ hàng trong kho, yêu cầu thanh toán, lưu đơn và phát sự kiện. Theo thời gian, các bước được thêm vào cùng một method. Khi có thay đổi chính sách giảm giá, reviewer phải đọc cả phần kho, thanh toán và persistence để biết có ảnh hưởng gì. Khi một test thất bại, nhóm khó xác định lỗi nằm ở quy tắc giá, điều phối hay side effect.

Đây là tình huống thường gặp của **Long Method**. Vấn đề không đơn giản là method có nhiều dòng. Một method trở nên khó bảo trì khi nó trộn nhiều mức trừu tượng, nhiều lý do thay đổi, nhiều nhóm dữ liệu và side effect, khiến người đọc khó hiểu luồng hoặc kiểm tra một quy tắc độc lập.

Mục tiêu của bài thực hành là chẩn đoán một method nhiều bước, dựng bản đồ trách nhiệm và luồng dữ liệu, rồi đề xuất ranh giới tách có căn cứ. Ta sẽ giữ phần điều phối của use case ở một nơi, tách chính sách tính giá có quy tắc riêng, và xác định rõ boundary cho I/O, giao dịch và bù trừ. **Không tách method chỉ vì muốn giảm số dòng**; mỗi ranh giới cần có một ý nghĩa, contract và lý do thay đổi rõ.

Bài thuộc chương **Tình huống và thực hành** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module học nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Bài này dùng một use case checkout để luyện chẩn đoán Long Method và đề xuất ranh giới tách mà vẫn giữ hành vi.

## 1. Tình huống và mục tiêu nghiệp vụ

Một cửa hàng trực tuyến có use case confirmOrder với quy tắc hiện tại:

1. Tải khách hàng và giỏ hàng theo ID trong command.
2. Từ chối nếu khách hàng không tồn tại hoặc không active.
3. Từ chối nếu giỏ hàng không tồn tại, không thuộc khách hàng hoặc không có sản phẩm.
4. Kiểm tra quantity và unit price là số nguyên hợp lệ, không âm; quantity phải lớn hơn 0.
5. Tính subtotal từ các dòng hàng.
6. Khách hàng GOLD đang active được giảm 10% nếu subtotal từ 1.000.000 VND trở lên. Phần giảm giá được làm tròn xuống đến VND nguyên.
7. Nếu giao trong Việt Nam, phí vận chuyển là 0 khi số tiền sau giảm giá từ 500.000 VND trở lên, nếu không là 30.000 VND. Giao ngoài Việt Nam có phí 100.000 VND.
8. Giữ hàng trong kho. Nếu không giữ được hàng, từ chối xác nhận.
9. Yêu cầu cổng thanh toán authorize tổng tiền. Nếu bị từ chối hoặc phát sinh lỗi, phải giải phóng reservation.
10. Sau khi thanh toán được authorize, lưu đơn và sự kiện ORDER_CONFIRMED trong cùng transaction dữ liệu.
11. Nếu bước lưu thất bại, yêu cầu bù trừ: void authorization nếu đã có và giải phóng reservation.
12. Trả receipt với order ID, tổng tiền và authorization ID.

Đây là **quy tắc minh họa** để luyện phân tích. Mức giảm, ngưỡng và phí không phải chính sách thương mại thực tế. Ta giả định các contract của inventory/payment đã hỗ trợ idempotency theo request ID, và saveOrderWithOutbox bảo đảm lưu order cùng outbox event trong một transaction cục bộ.

### 1.1. Điều gì phải giữ nguyên khi refactor?

| Hành vi | Điều kiện cần bảo vệ |
| --- | --- |
| Tải dữ liệu | Tải theo customer ID và cart ID của command |
| Validation | Giữ nguyên điều kiện và error code |
| Pricing | Giữ ngưỡng, tỷ lệ, đơn vị VND và rounding |
| Reservation | Chỉ yêu cầu thanh toán sau khi giữ hàng thành công |
| Payment | Chỉ lưu order sau khi authorization được chấp thuận |
| Persistence | Order và outbox event được commit cùng transaction |
| Compensation | Khi lỗi sau reservation, giải phóng hàng; void authorization nếu đã có |
| Receipt | Giữ field và semantics của kết quả |

Nếu muốn đổi một quy tắc nghiệp vụ trong lúc refactor, hãy ghi đó là behavior change riêng. Không dùng việc tách method để âm thầm thay ngưỡng, rounding hoặc thứ tự side effect.

## 2. Đọc method trước khi gắn nhãn Long Method

Giả sử code hiện tại có cấu trúc như sau:

~~~ts
type CheckoutCommand = Readonly<{
  customerId: string;
  cartId: string;
  orderId: string;
  requestId: string;
}>;

async function confirmOrder(command: CheckoutCommand): Promise<Receipt> {
  const customer = await customers.findById(command.customerId);
  if (customer === null) throw new CheckoutError("CUSTOMER_NOT_FOUND");
  if (!customer.active) throw new CheckoutError("CUSTOMER_INACTIVE");

  const cart = await carts.findById(command.cartId);
  if (cart === null || cart.customerId !== customer.id) {
    throw new CheckoutError("CART_NOT_AVAILABLE");
  }
  if (cart.items.length === 0) {
    throw new CheckoutError("EMPTY_CART");
  }

  let subtotal = 0n;
  for (const item of cart.items) {
    if (!Number.isSafeInteger(item.unitPriceVnd) ||
        item.unitPriceVnd < 0) {
      throw new CheckoutError("INVALID_UNIT_PRICE");
    }
    if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
      throw new CheckoutError("INVALID_QUANTITY");
    }
    subtotal += BigInt(item.unitPriceVnd) * BigInt(item.quantity);
  }

  const discountBps =
    customer.active && customer.tier === "GOLD" && subtotal >= 1_000_000n
      ? 1_000n
      : 0n;
  const discount = subtotal * discountBps / 10_000n;
  const afterDiscount = subtotal - discount;

  const shippingFee = cart.country === "VN"
    ? (afterDiscount >= 500_000n ? 0n : 30_000n)
    : 100_000n;
  const total = afterDiscount + shippingFee;

  if (subtotal > BigInt(Number.MAX_SAFE_INTEGER) ||
      total > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CheckoutError("TOTAL_OUT_OF_RANGE");
  }

  const reservation = await inventory.reserve({
    orderId: command.orderId,
    requestId: command.requestId,
    items: cart.items,
  });
  if (!reservation.accepted) {
    throw new CheckoutError("INVENTORY_UNAVAILABLE");
  }

  let authorizationId: string | undefined;
  try {
    const payment = await payments.authorize({
      orderId: command.orderId,
      requestId: command.requestId,
      amountVnd: Number(total),
    });
    if (!payment.approved || !payment.authorizationId) {
      throw new CheckoutError("PAYMENT_DECLINED");
    }
    authorizationId = payment.authorizationId;

    const order = {
      id: command.orderId,
      customerId: customer.id,
      cartId: cart.id,
      subtotalVnd: Number(subtotal),
      discountVnd: Number(discount),
      shippingFeeVnd: Number(shippingFee),
      totalVnd: Number(total),
      status: "CONFIRMED" as const,
    };

    await unitOfWork.run(async tx => {
      await tx.orders.save(order);
      await tx.outbox.add({
        type: "ORDER_CONFIRMED",
        orderId: order.id,
        requestId: command.requestId,
      });
    });

    return {
      orderId: order.id,
      totalVnd: order.totalVnd,
      authorizationId,
    };
  } catch (error) {
    await checkoutCompensator.rollback({
      reservationId: reservation.reservationId,
      authorizationId,
    });
    throw error;
  }
}
~~~

Ví dụ rút gọn một số type và adapter để tập trung vào method. Các dependency customers, carts, inventory, payments, unitOfWork và checkoutCompensator đã được cấu hình ở application layer.

### 2.1. Những tín hiệu đáng điều tra

- Method vừa tải dữ liệu, vừa kiểm tra điều kiện, vừa tính tiền, vừa gọi hệ thống ngoài, vừa lưu dữ liệu.
- Các dòng trong cùng method thuộc nhiều mức trừu tượng: quy tắc giảm giá, chi tiết BigInt, điều phối payment và transaction.
- Có nhiều nhóm biến có vòng đời khác nhau: customer/cart, subtotal/discount, reservation, authorization và order.
- Một thay đổi chính sách phí có thể buộc người sửa đi qua code inventory và payment.
- Test cho công thức giá phải dựng các dependency không liên quan.
- Method có nhiều điểm lỗi và side effect cần giữ đúng thứ tự.

Các dấu hiệu này mạnh hơn việc chỉ đếm dòng. Nếu method có 80 dòng nhưng là một pipeline tuyến tính, mỗi bước có tên và một owner, nó có thể dễ đọc. Ngược lại, method 25 dòng vẫn có thể là Long Method về mặt nhận thức nếu nó trộn nhiều trách nhiệm và side effect.

## 3. Chia method thành các bước có nghĩa

Đọc từ trên xuống và gắn nhãn cho từng đoạn:

| Vùng | Công việc | Loại trách nhiệm |
| --- | --- | --- |
| A | Tải customer và cart | Đọc dữ liệu / application boundary |
| B | Kiểm tra customer, cart và items | Validation / invariant |
| C | Tính subtotal, discount, shipping và total | Pricing policy / tính toán |
| D | Reserve inventory | Side effect với inventory owner |
| E | Authorize payment | Side effect với payment owner |
| F | Tạo order và ghi order + outbox | Persistence / transaction |
| G | Rollback khi lỗi | Compensation / recovery |
| H | Tạo receipt | Kết quả trả về / mapping |

Đây là **bản đồ ban đầu**, chưa phải quyết định tách. Một bước có thể vẫn thuộc cùng use case. Chẳng hạn reserve inventory và authorize payment đều là lời gọi collaborator, nhưng thứ tự giữa chúng thuộc workflow. Không nên tách chúng thành hai use case độc lập chỉ vì mỗi bước có một API.

### 3.1. Nhìn vào luồng dữ liệu

~~~text
CheckoutCommand
      |
      v
Load Customer + Cart
      |
      v
Validate Checkout Context
      |
      v
Pricing Policy
      |
      +----> subtotal
      +----> discount
      +----> shipping
      +----> total
      |
      v
Reserve Inventory
      |
      v
Authorize Payment
      |
      v
Save Order + Outbox Event
      |
      v
Receipt

Payment / Persistence failure
      |
      v
Compensation: void authorization if present
              + release reservation
~~~

Các giá trị đi qua boundary rất rõ: context được tải, quote được tính, reservation được tạo, authorization có thể có, rồi order được lưu. Đây là gợi ý để xác định input/output của các phần có thể tách.

## 4. Tìm ranh giới tách dựa trên trách nhiệm

Một candidate boundary tốt thường có các đặc điểm:

1. **Có ý nghĩa nghiệp vụ hoặc kỹ thuật rõ:** có thể đặt tên bằng động từ/danh từ thể hiện mục đích.
2. **Có input/output xác định:** dữ liệu cần thiết đi qua tham số hoặc contract.
3. **Có cohesion:** các dòng trong nhóm cùng phục vụ một quyết định hoặc một nhiệm vụ.
4. **Có lý do thay đổi tương đối độc lập:** policy giá thay đổi theo chương trình; inventory thay đổi theo tồn kho.
5. **Có owner phù hợp:** invariant nằm ở module chịu trách nhiệm bảo vệ nó.
6. **Có thể kiểm thử ở boundary:** có thể xác nhận kết quả mà không phải dựng toàn bộ workflow.
7. **Giữ được side effect và thứ tự:** transaction, retry, idempotency và compensation vẫn rõ.

### 4.1. Dùng câu hỏi “vì sao nhóm dòng này thay đổi?”

| Nhóm dòng | Lý do thay đổi thường gặp | Candidate boundary |
| --- | --- | --- |
| Tải customer/cart | Cách truy cập hoặc nguồn dữ liệu đổi | Giữ tuần tự trong use case nếu thứ tự lỗi là contract; chỉ tách reader khi bảo toàn thứ tự đó |
| Kiểm tra customer/cart | Quy tắc eligibility thay đổi | Giữ trong use case nếu chỉ dùng tại đây; tách policy khi có owner/caller dùng chung |
| Tính discount/shipping | Chương trình, ngưỡng và giá thay đổi | CheckoutPricingPolicy |
| Reserve inventory | Quy tắc giữ hàng, timeout, kho thay đổi | InventoryPort do Inventory owner cung cấp |
| Authorize payment | Provider, retry, idempotency thay đổi | PaymentPort do Payments owner cung cấp |
| Save order + outbox | Schema, transaction hoặc persistence thay đổi | OrderWriter.saveWithOutbox |
| Compensation | Quy tắc phục hồi và xử lý lỗi thay đổi | CheckoutCompensator |
| Receipt mapping | DTO hoặc response contract đổi | Giữ ở use case hoặc mapper nếu dùng chung |

Không phải mỗi dòng trong bảng phải trở thành class mới. Candidate boundary có thể là một private method, một pure function, một interface port hoặc một module riêng. Chọn mức nhỏ nhất đủ làm rõ ownership và test seam.

### 4.2. Tách theo data flow, không theo số dòng

Nếu một nhóm dòng chỉ dùng một biến cục bộ và không có tên nghiệp vụ, việc tách có thể làm code khó theo dõi hơn:

~~~ts
const x = calculateA(a, b);
const y = calculateB(x);
const z = calculateC(y);
~~~

Tên calculateA, calculateB, calculateC không giải thích vì sao các bước tồn tại. Nếu chúng tạo thành một quyết định giá, có thể đặt một contract có nghĩa như pricing.quote(context) và trả về CheckoutQuote.

Ngược lại, không cần gom các bước độc lập vào một hàm processCheckoutEverything. Tên tổng quát không tạo ra ranh giới.

## 5. Phân biệt phần điều phối với phần policy

Đây là quyết định quan trọng nhất trong tình huống:

- **Use case/application service** điều phối các bước và giữ thứ tự workflow.
- **Policy/domain function** tính toán hoặc quyết định theo quy tắc nghiệp vụ.
- **Port/adapter** giao tiếp với hệ thống ngoài và dữ liệu.
- **Transaction boundary** bảo vệ các thay đổi cần atomic.
- **Compensation** xử lý side effect đã xảy ra khi workflow thất bại.

Không nên chuyển toàn bộ workflow sang domain entity chỉ vì method dài. Domain entity không nên tự gọi payment gateway, inventory API hoặc database. Ngược lại, không nên để application service tự sở hữu mọi công thức giá và invariant của các module khác.

### 5.1. Ranh giới đề xuất cho ví dụ

| Phần | Quyết định | Lý do |
| --- | --- | --- |
| Đọc customer/cart | Giữ tuần tự trong use case nếu thứ tự lỗi là contract; chỉ tách reader khi bảo toàn thứ tự đó | Tránh đổi error precedence hoặc tạo abstraction không cần thiết |
| Validate context | Giữ ở use case nếu chỉ dùng tại đây; tách policy nếu nhiều caller | Tránh abstraction không cần thiết |
| Pricing | Tách thành policy thuần | Quy tắc giá có thể đổi và test độc lập |
| Inventory reserve | Giữ ở workflow qua port | Thứ tự và kết quả reservation thuộc orchestration |
| Payment authorize | Giữ ở workflow qua port | Cần phối hợp với reservation và compensation |
| Save order + outbox | Một port/transaction contract | Bảo vệ atomicity dữ liệu |
| Compensation | Boundary riêng nếu có logic phục hồi thực | Gom rollback/void/release theo một contract |
| Receipt mapping | Giữ inline nếu đơn giản | Không cần class chỉ để đổi vài field |

Đề xuất này giữ use case là một câu chuyện điều phối dễ đọc, đồng thời đưa pricing ra đúng nơi có thể kiểm thử riêng.

## 6. Refactor phần tính giá thành policy có input/output rõ

Đầu tiên định nghĩa snapshot và quote:

~~~ts
type CustomerTier = "GOLD" | "STANDARD";
type Country = "VN" | "OTHER";

type CartItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type CustomerSnapshot = Readonly<{
  id: string;
  active: boolean;
  tier: CustomerTier;
}>;

type CartSnapshot = Readonly<{
  id: string;
  customerId: string;
  country: Country;
  items: readonly CartItem[];
}>;

type CheckoutContext = Readonly<{
  customer: CustomerSnapshot;
  cart: CartSnapshot;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;
~~~

Policy chỉ nhận dữ liệu cần cho quyết định. Nó không tự đọc customer repository, clock, environment hoặc global state.

~~~ts
function toSafeVnd(value: bigint): number {
  if (value < 0n || value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CheckoutError("TOTAL_OUT_OF_RANGE");
  }
  return Number(value);
}

class CheckoutPricingPolicy {
  quote(context: CheckoutContext): CheckoutQuote {
    const { customer, cart } = context;
    let subtotal = 0n;

    for (const item of cart.items) {
      if (!Number.isSafeInteger(item.unitPriceVnd) ||
          item.unitPriceVnd < 0) {
        throw new CheckoutError("INVALID_UNIT_PRICE");
      }
      if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
        throw new CheckoutError("INVALID_QUANTITY");
      }
      subtotal += BigInt(item.unitPriceVnd) * BigInt(item.quantity);
    }

    const discountBps =
      customer.active && customer.tier === "GOLD" && subtotal >= 1_000_000n
        ? 1_000n
        : 0n;
    const discount = subtotal * discountBps / 10_000n;
    const afterDiscount = subtotal - discount;

    const shippingFee = cart.country === "VN"
      ? (afterDiscount >= 500_000n ? 0n : 30_000n)
      : 100_000n;
    const total = afterDiscount + shippingFee;

    return {
      subtotalVnd: toSafeVnd(subtotal),
      discountVnd: toSafeVnd(discount),
      shippingFeeVnd: toSafeVnd(shippingFee),
      totalVnd: toSafeVnd(total),
    };
  }
}
~~~

### 6.1. Vì sao đây là ranh giới hợp lý?

- Một policy có tên phản ánh capability: tính quote cho checkout.
- Input là snapshot bất biến; không có truy cập ẩn.
- Output là CheckoutQuote, không để caller tự ghép các con số.
- Quy tắc discount và shipping có thể test độc lập.
- Khi ngưỡng hoặc tier thay đổi, reviewer tập trung vào policy và test liên quan.
- Use case không phải biết chi tiết cách tính từng mức phí.

### 6.2. Vì sao không tách từng phép tính thành class?

subtotal, discount, shippingFee và total là các bước liên quan trong cùng một quyết định quote. Tách thành bốn service riêng sẽ tạo wiring và contract thừa nếu không có owner hoặc cách tái sử dụng độc lập. Một class policy nhỏ có thể đủ.

## 7. Giữ use case làm nơi điều phối

Sau khi tách, method chính có thể đọc như một workflow:

~~~ts
class ConfirmOrderUseCase {
  constructor(
    private readonly customers: CustomerReader,
    private readonly carts: CartReader,
    private readonly pricing: CheckoutPricingPolicy,
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orderWriter: OrderWriter,
    private readonly compensator: CheckoutCompensator
  ) {}

  async execute(command: CheckoutCommand): Promise<Receipt> {
    const customer = await this.customers.findById(command.customerId);
    if (customer === null) {
      throw new CheckoutError("CUSTOMER_NOT_FOUND");
    }
    if (!customer.active) {
      throw new CheckoutError("CUSTOMER_INACTIVE");
    }

    const cart = await this.carts.findById(command.cartId);
    if (cart === null || cart.customerId !== customer.id) {
      throw new CheckoutError("CART_NOT_AVAILABLE");
    }
    if (cart.items.length === 0) {
      throw new CheckoutError("EMPTY_CART");
    }

    const context: CheckoutContext = { customer, cart };

    const quote = this.pricing.quote(context);
    const reservation = await this.inventory.reserve({
      orderId: command.orderId,
      requestId: command.requestId,
      items: context.cart.items,
    });
    if (!reservation.accepted) {
      throw new CheckoutError("INVENTORY_UNAVAILABLE");
    }

    let authorizationId: string | undefined;
    try {
      const payment = await this.payments.authorize({
        orderId: command.orderId,
        requestId: command.requestId,
        amountVnd: quote.totalVnd,
      });
      if (!payment.approved || !payment.authorizationId) {
        throw new CheckoutError("PAYMENT_DECLINED");
      }
      authorizationId = payment.authorizationId;

      const order = createConfirmedOrder(command, context, quote);
      await this.orderWriter.saveWithOutbox(order, {
        type: "ORDER_CONFIRMED",
        orderId: order.id,
        requestId: command.requestId,
      });

      return {
        orderId: order.id,
        totalVnd: quote.totalVnd,
        authorizationId,
      };
    } catch (error) {
      await this.compensator.rollback({
        reservationId: reservation.reservationId,
        authorizationId,
      });
      throw error;
    }
  }
}
~~~

Các interface CustomerReader, CartReader, InventoryPort, PaymentPort, OrderWriter và CheckoutCompensator đại diện cho contract của ví dụ; implementation cụ thể phụ thuộc hệ thống. Việc đọc customer và kiểm tra active vẫn diễn ra trước khi đọc cart để giữ nguyên thứ tự validation và error contract. createConfirmedOrder chỉ ánh xạ snapshot và quote thành order.

### 7.1. Ranh giới persistence phải giữ tính atomic

saveWithOutbox được thiết kế như một thao tác contract duy nhất vì order và event phải được ghi cùng transaction. Nếu tách thành:

~~~ts
await orders.save(order);
await outbox.add(event);
~~~

ở hai transaction độc lập, có thể xảy ra trường hợp order đã lưu nhưng event chưa được ghi. Một refactor không được phá invariant này chỉ để mỗi method ngắn hơn. Nếu hệ thống hiện tại đã có UnitOfWork, giữ đúng transaction boundary đó.

### 7.2. Compensation không phải cleanup tùy tiện

Sau khi reservation hoặc authorization đã xảy ra, rollback có semantics riêng:

- Chỉ void authorization nếu authorization ID đã được tạo.
- Luôn giải phóng reservation khi workflow thất bại theo contract hiện tại.
- Dùng request/idempotency key để retry không tạo tác dụng phụ lặp.
- Ghi nhận trường hợp compensation thất bại để có thể xử lý vận hành.
- Giữ nguyên lỗi gốc và báo lỗi phục hồi theo quy ước của hệ thống.

Không tách catch ra một helper rồi bỏ qua thứ tự hoặc điều kiện bù trừ. Đây là một phần quan trọng của behavior.

Đoạn use case minh họa giả định compensator ghi nhận lỗi phục hồi theo contract và không ném đè lỗi gốc. Nếu implementation có thể phát sinh lỗi khi rollback, cần bắt riêng lỗi đó, lưu cả lỗi workflow lẫn lỗi compensation theo quy ước vận hành của hệ thống.

## 8. Kiểm tra các candidate boundary trước khi chấp nhận

Không phải candidate nào cũng cần tách ngay. Dùng bảng đánh giá:

| Candidate | Cohesion | Có contract rõ? | Có lý do thay đổi riêng? | Quyết định |
| --- | --- | --- | --- | --- |
| CheckoutPricingPolicy | Cao: toàn bộ bước tạo quote | Có: context → quote | Có: chính sách giá | Tách |
| CheckoutContextReader | Cao: tải dữ liệu đầu vào | Có: command → context | Có thể có nếu nhiều nguồn/caller | Tách nếu query có ý nghĩa riêng |
| assertCheckoutAllowed | Cao nếu nhóm validation có tên nghiệp vụ | Có: context → pass/error | Chỉ riêng nếu policy được chia sẻ | Giữ function hoặc tách policy khi cần |
| createConfirmedOrder | Cao nếu chỉ mapping và tạo object | Có: command/context/quote → order | Thường nhỏ, ổn định | Giữ function nếu làm rõ use case |
| InventoryPort | Ranh giới external owner | Có: reservation request → result | Có: inventory capability | Giữ port |
| PaymentPort | Ranh giới external owner | Có: authorization request → result | Có: payment capability | Giữ port |
| OrderWriter.saveWithOutbox | Cao: persistence atomic | Có: order/event → persisted | Có: persistence contract | Giữ port/transaction boundary |
| Receipt mapper class | Có thể rất nhỏ | Có nhưng không phức tạp | Chưa rõ | Chưa cần tạo class |

Một candidate có thể bắt đầu là private function và chỉ trở thành module/service khi có thêm caller, owner hoặc lý do thay đổi. **Không cần quyết định toàn bộ kiến trúc chỉ từ một method dài.**

## 9. Những cách tách sai thường gặp

### 9.1. Tách theo số dòng

~~~ts
function step1() { /* 8 dòng */ }
function step2() { /* 9 dòng */ }
function step3() { /* 7 dòng */ }
~~~

Tên không có nghĩa và ranh giới không có contract. Người đọc phải mở từng helper để hiểu một quy trình vẫn liền nhau.

### 9.2. Tạo một God Helper

~~~ts
async function processEverything(
  command: CheckoutCommand,
  customer: Customer,
  cart: Cart
) {
  // validate, price, reserve, authorize, save, publish, compensate...
}
~~~

Method được di chuyển sang file khác nhưng vẫn có cùng trách nhiệm trộn lẫn. Đây không phải cải thiện cấu trúc.

### 9.3. Tạo service locator để rút ngắn constructor

~~~ts
class ConfirmOrderUseCase {
  constructor(private readonly services: ApplicationServices) {}

  async execute(command: CheckoutCommand) {
    const payments = this.services.resolve("payments");
    // ...
  }
}
~~~

Dependency bị che giấu trở lại. Constructor injection hoặc port tường minh giúp caller thấy workflow cần những capability nào.

### 9.4. Chuyển workflow sang entity

~~~ts
class Order {
  async confirm() {
    // tự gọi inventory, payment, database và event bus
  }
}
~~~

Entity trở thành nơi điều phối hệ thống ngoài, khó tạo và test độc lập. Giữ orchestration ở application use case; đưa invariant và hành vi thuộc order vào domain model.

### 9.5. Tách một dòng thành abstraction không cần thiết

~~~ts
const isGold = customer.tier === "GOLD";
~~~

Không cần tạo CustomerTierInspector chỉ để trả về một phép so sánh. Nếu điều kiện có semantics và được dùng ở nhiều nơi, đặt tên bằng function/policy có thể hữu ích; nếu chỉ có một lần dùng và rõ nghĩa, giữ inline.

## 10. Bảo vệ behavior bằng test trước và sau

Trước khi refactor, hãy ghi lại các trường hợp cần giữ. Với ví dụ này, ít nhất cần:

| Nhóm | Trường hợp |
| --- | --- |
| Validation | Customer không tồn tại, inactive, cart không thuộc customer, cart rỗng |
| Item | Quantity bằng 0, âm hoặc không nguyên; unit price không hợp lệ |
| Discount | GOLD active tại ngưỡng 1.000.000; dưới ngưỡng; inactive; STANDARD |
| Shipping | VN dưới 500.000 sau giảm giá; đúng ngưỡng; ngoài VN |
| Inventory | Reservation thành công và thất bại |
| Payment | Approved, declined và lỗi transport |
| Persistence | Commit thành công và lỗi transaction |
| Compensation | Chỉ release khi reservation đã tạo; void khi authorization đã có |
| Receipt | ID, tổng tiền và authorization ID chính xác |

### 10.1. Test policy độc lập

~~~ts
import { describe, expect, it } from "vitest";

describe("CheckoutPricingPolicy", () => {
  const policy = new CheckoutPricingPolicy();

  it("giảm 10% cho GOLD active khi subtotal đạt ngưỡng", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [
          { sku: "SKU-1", quantity: 2, unitPriceVnd: 600_000 },
        ],
      },
    });

    expect(quote).toEqual({
      subtotalVnd: 1_200_000,
      discountVnd: 120_000,
      shippingFeeVnd: 0,
      totalVnd: 1_080_000,
    });
  });

  it("áp dụng giảm giá khi subtotal đúng 1.000.000 VND", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 1_000_000 }],
      },
    });

    expect(quote.discountVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(900_000);
  });

  it("làm tròn xuống phần giảm giá tới VND nguyên", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 1_000_001 }],
      },
    });

    expect(quote.discountVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(900_001);
  });

  it("không giảm giá cho GOLD inactive", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 600_000 }],
      },
    });

    expect(quote.discountVnd).toBe(0);
    expect(quote.shippingFeeVnd).toBe(0);
    expect(quote.totalVnd).toBe(600_000);
  });

  it("tính phí VN khi số tiền sau giảm giá dưới ngưỡng miễn phí", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "STANDARD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 400_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(30_000);
    expect(quote.totalVnd).toBe(430_000);
  });

  it("miễn phí VN tại đúng ngưỡng 500.000 VND sau giảm giá", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "STANDARD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 500_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(0);
    expect(quote.totalVnd).toBe(500_000);
  });

  it("tính phí ngoài VN theo chính sách minh họa", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "OTHER",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 100_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(200_000);
  });

  it("từ chối quantity không hợp lệ", () => {
    expect(() => policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 0, unitPriceVnd: 100_000 }],
      },
    })).toThrow(new CheckoutError("INVALID_QUANTITY"));
  });
});
~~~

Các test trên minh họa các trường hợp chính và boundary giảm giá/vận chuyển. Bộ test đầy đủ còn cần case unit price không hợp lệ và tổng vượt Number.MAX_SAFE_INTEGER.

### 10.2. Test orchestration theo contract

Use case cần test riêng để xác nhận thứ tự và bù trừ. Có thể dùng fakes/spies cho ports:

~~~ts
describe("ConfirmOrderUseCase", () => {
  it("reserve trước, authorize sau, rồi lưu order cùng outbox", async () => {
    const calls: string[] = [];
    const deps = createCheckoutFakes({
      calls,
      reservationAccepted: true,
      paymentApproved: true,
      saveSucceeds: true,
    });

    const receipt = await deps.useCase.execute({
      customerId: "C-1",
      cartId: "CART-1",
      orderId: "ORD-1",
      requestId: "REQ-1",
    });

    expect(calls).toEqual([
      "customer.read",
      "cart.read",
      "inventory.reserve",
      "payment.authorize",
      "order.save-with-outbox",
    ]);
    expect(receipt).toEqual({
      orderId: "ORD-1",
      totalVnd: 1_080_000,
      authorizationId: "AUTH-1",
    });
  });

  it("giải phóng reservation khi payment bị từ chối", async () => {
    const calls: string[] = [];
    const deps = createCheckoutFakes({
      calls,
      reservationAccepted: true,
      paymentApproved: false,
      saveSucceeds: true,
    });

    await expect(deps.useCase.execute(validCommand))
      .rejects.toThrow(new CheckoutError("PAYMENT_DECLINED"));

    expect(calls).toContain("inventory.release");
    expect(calls).not.toContain("order.save-with-outbox");
  });
});
~~~

createCheckoutFakes và validCommand là fixture minh họa cần được định nghĩa theo interface của dự án. Test cần xác nhận thêm trường hợp save thất bại sau authorization: compensator phải void authorization và release reservation. Nếu compensation thất bại, test phải kiểm tra contract ghi nhận lỗi phục hồi mà không làm mất thông tin lỗi gốc.

## 11. Cách làm thực tế: từ chẩn đoán đến diff nhỏ

Một refactor an toàn có thể chia thành các bước:

1. **Ghi behavior hiện tại:** error, ngưỡng, rounding, thứ tự reserve/authorize/save và compensation.
2. **Tạo characterization tests:** kiểm tra output và side effect trước khi di chuyển code.
3. **Đánh dấu các nhóm trong method:** load, validate, price, reserve, authorize, persist, compensate, receipt.
4. **Kiểm tra owner và caller:** xác định pricing thuộc capability nào; inventory/payment/persistence có port hiện hữu không.
5. **Tách policy thuần trước:** chuyển logic tính quote, giữ nguyên biểu thức và thứ tự phép tính.
6. **Chạy policy tests:** kiểm tra boundary và giá trị trước/sau.
7. **Giữ workflow orchestration:** use case gọi ports theo đúng thứ tự và giữ compensation.
8. **Tách transaction contract nếu cần:** order và outbox vẫn atomic.
9. **Chuyển caller từng bước:** nếu có nhiều adapter, giữ public contract và chuyển từng consumer.
10. **Đọc diff:** tìm behavior ngoài mục tiêu, thay đổi DTO, error, side effect hoặc dependency.
11. **Chạy regression/integration tests:** kiểm tra adapter thật và transaction boundary.
12. **Đánh giá lại boundary:** bỏ helper hoặc abstraction không còn làm rõ trách nhiệm.

### 11.1. Mỗi bước cần có bằng chứng

| Bước | Bằng chứng hoàn tất |
| --- | --- |
| Characterization | Test mô tả behavior trước refactor |
| Pricing extraction | Policy nhận input rõ và trả quote xác định |
| Orchestration | Thứ tự port và error path được test |
| Persistence | Order/outbox atomic theo contract |
| Compensation | Failure path release/void đúng |
| Caller migration | DTO và error contract của từng consumer không đổi |
| Final review | Diff chỉ chứa thay đổi có lý do và test liên quan |

Không cần tạo một commit cho mọi dòng, nhưng chia thành các lát có thể review giúp xác định lỗi phát sinh ở bước nào.

## 12. Những ranh giới khác có thể đúng trong bối cảnh khác

Ranh giới tách phụ thuộc vào ngữ cảnh:

### Trường hợp A — Chỉ có một caller và pricing rất nhỏ

Nếu policy chỉ có hai dòng, không có khả năng thay đổi riêng và chỉ dùng trong một method, giữ inline hoặc private function có thể đủ. Không cần tạo package mới.

### Trường hợp B — Nhiều use case dùng cùng quote

Nếu checkout, order preview và support cùng cần tính quote theo đúng một semantics, policy có owner rõ và được chia sẻ qua public module API. Đây là lý do tốt để tách thành module-level policy.

### Trường hợp C — Membership sở hữu eligibility

Nếu định nghĩa GOLD active thuộc Membership context, Shipping không nên tự đọc bảng membership. Membership có thể cung cấp một eligibility result hoặc contract. Shipping vẫn sở hữu phí vận chuyển.

### Trường hợp D — Pricing cần cấu hình theo thời điểm

Nếu policy phụ thuộc bảng giá có version và thời điểm hiệu lực, input quote phải bao gồm policy snapshot/version. Không để hàm thuần tự đọc global config; application boundary tải snapshot rồi truyền vào policy.

### Trường hợp E — Workflow chuyển sang xử lý bất đồng bộ

Nếu reserve, authorize và persist được điều phối qua saga, ranh giới orchestration có thể chuyển sang process manager. Đây là thay đổi kiến trúc và vận hành lớn hơn việc Extract Function; cần đánh giá riêng về retry, idempotency, timeout và compensation.

## 13. Bài tập thực hành

Hãy dùng đoạn method ở mục 2 và tự hoàn thành các bước sau trước khi xem gợi ý:

1. Đánh dấu từng vùng A–H và ghi input/output của nó.
2. Chọn tối đa ba ranh giới đầu tiên mà bạn muốn tách.
3. Với mỗi ranh giới, ghi lý do thay đổi, owner và test seam.
4. Liệt kê ba hành vi có thể vô tình thay đổi.
5. Nêu một nhóm dòng bạn sẽ giữ trong use case và giải thích tại sao.

### 13.1. Gợi ý phân tích

Một phương án hợp lý:

| Ranh giới | Lý do | Owner/test |
| --- | --- | --- |
| CheckoutPricingPolicy.quote | Công thức và ngưỡng là policy riêng, không cần I/O | Shipping/Pricing owner; unit tests |
| Đọc customer/cart | Giữ thứ tự customer rồi cart để không đổi validation | Application/data access; test thứ tự lỗi |
| OrderWriter.saveWithOutbox | Bảo vệ atomicity của order và event | Persistence owner; integration test |

Giữ reserve, authorize và thứ tự gọi trong use case vì đó là workflow. Giữ compensation ở một contract rõ ràng vì nó phụ thuộc trạng thái reservation và authorization. Validation có thể ở use case nếu chỉ dùng tại đây; nếu nhiều consumer cần cùng invariant, chuyển nó về policy hoặc owner tương ứng.

Ba hành vi dễ vô tình đổi:

- Tính ngưỡng miễn phí vận chuyển trên subtotal trước giảm giá thay vì sau giảm giá.
- Gọi payment trước khi inventory xác nhận reservation.
- Lưu order và outbox event ở hai transaction riêng.

Một phương án khác cũng có thể đúng nếu giải thích được semantics và owner. Không có một sơ đồ class duy nhất đúng cho mọi codebase.

## 14. Tình huống phản biện

### Tình huống A — Tách mỗi bước thành một service

Một developer đề xuất tạo CustomerLoader, CartLoader, DiscountCalculator, ShippingCalculator, InventoryReserver, PaymentAuthorizer, OrderSaver, EventPublisher và ReceiptBuilder.

**Câu hỏi:** Cách tách này có tốt hơn không?

**Gợi ý:** Chưa chắc. Nó có thể tạo quá nhiều class và wiring. Nhóm discount/shipping có thể thuộc một pricing policy; order và outbox cần cùng transaction; inventory/payment là ports được điều phối bởi use case. Tách theo ownership và contract, không theo từng động từ.

### Tình huống B — Giữ toàn bộ trong một private method

Method chỉ có một caller và hiện tại không dài, nhưng chứa phép tính giá phức tạp với nhiều boundary.

**Câu hỏi:** Có cần đợi method dài mới tách?

**Gợi ý:** Không. Độ phức tạp của quy tắc và nhu cầu test độc lập có thể biện minh cho policy riêng dù số dòng ít.

### Tình huống C — Method dài nhưng tuyến tính

Một method dài 100 dòng gồm 10 bước mapping, mỗi bước có tên, không có branch phức tạp và một owner.

**Câu hỏi:** Có phải Long Method cần refactor?

**Gợi ý:** Đọc theo mức trừu tượng và lý do thay đổi. Nếu pipeline dễ theo dõi, cohesive và có test tốt, có thể giữ. Độ dài chỉ là tín hiệu.

### Tình huống D — Extract Function làm mất error order

Trước refactor, code kiểm tra customer trước cart. Sau refactor, loadCheckoutContext tải cả hai và ném lỗi cart trước.

**Câu hỏi:** Có còn behavior-preserving không?

**Gợi ý:** Không nếu caller quan sát được error code hoặc thứ tự validation. Giữ thứ tự lỗi theo contract hoặc xác nhận thay đổi nghiệp vụ riêng.

### Tình huống E — Chuyển pricing sang module khác

Checkout gọi ShippingPricingPolicy, nhưng policy mới tự truy cập customer database và bảng discount.

**Câu hỏi:** Ranh giới đã tốt hơn chưa?

**Gợi ý:** Có thể chưa. Policy nên nhận snapshot/contract cần thiết; data ownership vẫn thuộc module tương ứng. Tránh tạo coupling ẩn qua repository.

### Tình huống F — Compensation được tách khỏi use case

Developer tạo CheckoutCompensator, nhưng khi payment authorize thành công rồi save thất bại, helper chỉ release inventory mà quên void authorization.

**Câu hỏi:** Test nào bắt lỗi?

**Gợi ý:** Test failure sau authorization, xác nhận cả void và release; test failure trước authorization, xác nhận chỉ release. Kiểm tra idempotency và lỗi khi compensation thất bại.

## 15. Checklist đề xuất ranh giới tách

1. **Mục tiêu:** Method đang thực hiện workflow hoặc behavior nào?
2. **Bằng chứng Long Method:** Có nhiều mức trừu tượng, lý do thay đổi, nhóm biến hoặc side effect không?
3. **Bản đồ bước:** Đã phân nhóm load, validate, calculate, persist, external calls và recovery?
4. **Data flow:** Mỗi nhóm nhận dữ liệu gì, trả gì và có mutate state không?
5. **Cohesion:** Các dòng trong candidate có cùng một mục đích và một tên rõ?
6. **Ownership:** Invariant và policy thuộc module/capability nào?
7. **Change reason:** Nhóm code có lý do thay đổi độc lập hay chỉ tách vì số dòng?
8. **Side effects:** I/O, transaction, event, retry và compensation có boundary rõ?
9. **Test seam:** Có thể test candidate độc lập bằng input xác định?
10. **Abstraction cost:** Có tạo class/interface/wiring không cần thiết?
11. **Behavior:** Validation order, error, rounding, output và contract có giữ nguyên?
12. **Workflow:** Thứ tự gọi collaborator và failure path có được bảo vệ?
13. **Diff:** Thay đổi có tập trung vào mục tiêu và dễ review?
14. **Follow-up:** Những smell ngoài scope có owner và điều kiện xem lại?

## Ghi nhớ

- **Long Method là vấn đề về khả năng theo dõi trách nhiệm và luồng xử lý**, không chỉ là số dòng.
- **Lập bản đồ bước, dữ liệu, owner, lý do thay đổi và side effect** trước khi chọn ranh giới tách.
- **Tách policy có quy tắc riêng và contract rõ**; giữ workflow orchestration ở use case khi thứ tự các bước là một phần behavior.
- **Không tách từng dòng hoặc tạo service cho mọi động từ**; abstraction phải làm rõ cohesion, ownership hoặc khả năng kiểm thử.
- **Bảo vệ validation order, rounding, transaction, event và compensation bằng test** để refactor không vô tình đổi hành vi.
