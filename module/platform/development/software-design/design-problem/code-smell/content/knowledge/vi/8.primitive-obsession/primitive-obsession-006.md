# Đóng gói giá trị cùng quy tắc hợp lệ trong kiểu có ý nghĩa

Trong nhiều hệ thống, giá tiền, tỷ lệ giảm giá, định danh, khoảng thời gian hay trạng thái đơn hàng đều được biểu diễn bằng những kiểu nguyên thủy như `number`, `string` và `boolean`. Điều này không tự động là sai. Vấn đề xuất hiện khi **những khái niệm có quy tắc nghiệp vụ riêng bị đối xử như các giá trị không có ý nghĩa**, khiến mỗi nơi phải tự nhớ đơn vị, phạm vi hợp lệ và cách kết hợp chúng. Đây là dấu hiệu thường được gọi là **Primitive Obsession** (*ám ảnh kiểu nguyên thủy*).

Bài học thuộc chương **Ám ảnh kiểu nguyên thủy** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong module này, người học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Chủ đề của bài là một cách xử lý Primitive Obsession: **đóng gói giá trị cùng quy tắc hợp lệ trong kiểu có ý nghĩa** để người gọi làm việc với khái niệm nghiệp vụ, thay vì liên tục kiểm tra các con số và chuỗi rời rạc.

## 1. Khi nào dùng primitive trở thành một vấn đề thiết kế?

Xét một hàm minh họa tính số tiền sau giảm giá:

~~~ts
function payable(
  price: number,
  quantity: number,
  discount: number,
  currency: string
): number {
  return Math.round(price * quantity * (1 - discount));
}

const total = payable(1_499, 2, 0.15, "USD");
~~~

Nhìn vào chữ ký, ta chưa biết:

- `price` là **USD**, **cent**, hay đơn vị nào khác?
- `discount` dùng số thực `0.15`, phần trăm `15` hay basis points `1500`?
- `quantity` có được bằng 0, số âm hay số thập phân không?
- Kết quả được làm tròn theo quy tắc nào, tại bước nào?
- `currency` chỉ dùng để hiển thị hay bắt buộc kiểm tra khi cộng hai số tiền?

Hàm vẫn có thể được gọi với `payable(1499, -2, 15, "USDD")`; TypeScript chỉ thấy các kiểu nguyên thủy hợp lệ theo chữ ký. Giá trị đầu vào có thể sai **ngữ nghĩa** dù đúng **kiểu kỹ thuật**.

Trong hệ thống lớn, những quy tắc này thường bị lặp lại ở nhiều nơi:

~~~ts
// Ở màn hình đặt hàng.
if (priceCents < 0) throw new Error("invalid price");

// Ở dịch vụ thanh toán.
if (amount < 0 || !Number.isInteger(amount)) {
  throw new Error("invalid amount");
}

// Ở luồng xuất hóa đơn.
if (currency === "USD") {
  // ... làm tròn và hiển thị theo một cách riêng
}
~~~

Các đoạn kiểm tra có vẻ giống nhau nhưng dễ lệch về quy tắc: nơi cho phép `0`, nơi không; nơi yêu cầu số nguyên, nơi quên; nơi làm tròn từng dòng, nơi làm tròn trên tổng. Đó là lý do Primitive Obsession có thể kéo theo **Duplicate Code**, **Long Parameter List** và các thay đổi trải rộng (**Shotgun Surgery**).

Primitive Obsession không được định nghĩa bằng một ngưỡng cố định như "có trên ba tham số `number`". Nó là **giả thuyết về việc thiếu một mô hình miền nghiệp vụ có khả năng bảo vệ bất biến**.

## 2. Khái niệm cốt lõi: giá trị đi cùng bất biến

**Bất biến (invariant)** là điều phải đúng đối với mọi instance hợp lệ trong một ngữ cảnh xác định. Ví dụ:

| Khái niệm | Giá trị cần lưu | Bất biến hoặc quy tắc |
| --- | --- | --- |
| **Số tiền không âm** | Số đơn vị nhỏ nhất và loại tiền | Không âm; phép cộng phải cùng đơn vị tiền; không bỏ qua quy tắc làm tròn |
| **Tỷ lệ giảm giá** | Basis points hoặc một biểu diễn được quy định | Thuộc khoảng từ 0 đến 100%; đầu vào phải có đơn vị rõ |
| **Số lượng hàng** | Số nguyên | Trong ví dụ, số lượng phải là số nguyên không âm |
| **Khoảng thời gian** | Thời điểm bắt đầu và kết thúc | Cả hai thời điểm hợp lệ; bắt đầu không sau kết thúc |
| **Định danh đơn hàng** | Chuỗi được cấp theo quy ước | Đáp ứng định dạng; không nhầm với định danh khách hàng |
| **Địa chỉ email** | Chuỗi liên hệ | Phải qua kiểm tra ở ranh giới; chuẩn hóa theo quy định của hệ thống |

Đưa dữ liệu và quy tắc này vào **value object** (đối tượng giá trị), kiểu có tên hoặc một module nhỏ có hợp đồng rõ giúp:

1. **Tập trung điểm kiểm tra hợp lệ** khi tạo giá trị.
2. **Diễn đạt ý nghĩa trong API**: `Money` và `DiscountRate` cho biết nhiều hơn hai tham số `number`.
3. **Cô lập thao tác hợp lệ**: `money.add(other)`, `discount.applyTo(money)` thay cho phép cộng/nhân không kiểm soát.
4. **Giảm trường hợp phải kiểm tra lặp ở mọi caller**, miễn là không có đường tạo object không hợp lệ.
5. **Đặt quy tắc ở đúng nơi sở hữu**, giúp thay đổi có thể kiểm thử và review tập trung.

### 2.1. Value object khác entity thế nào?

**Value object** thường được phân biệt bằng **giá trị**: hai khoản tiền 1.000 cent USD có cùng ý nghĩa trong phép tính, bất kể được tạo ở hai vị trí. **Entity** được phân biệt bằng **danh tính theo vòng đời**: hai đơn hàng có tổng tiền bằng nhau vẫn là hai đơn hàng khác nhau vì mã đơn và lịch sử khác nhau.

Ví dụ:

- `Money(1000, "USD")` là một value object; việc so sánh nên theo số tiền và loại tiền.
- `Order(id="ord_1")` là entity: tổng tiền có thể thay đổi nhưng đơn hàng vẫn giữ danh tính.
- `OrderId` có thể là một kiểu giá trị có ý nghĩa, nhưng bản thân một `OrderId` không chứa toàn bộ vòng đời của `Order`.

Trong JavaScript, hai object được tạo riêng **không bằng nhau với toán tử `===`**, ngay cả khi mọi thuộc tính giống nhau. Nếu cần so sánh value object, phải định nghĩa phép so sánh theo giá trị hoặc dùng cơ chế so sánh phù hợp.

## 3. Từ primitive sang kiểu có ý nghĩa: ví dụ Money và DiscountRate

Giả sử một ứng dụng báo giá hỗ trợ **USD và EUR**, đều được tính bằng **cent**, và chỉ dùng **số tiền không âm**. Khách hàng có thể được giảm một tỷ lệ từ 0% đến 100%. Để tránh số thực trong lưu trữ tiền, ví dụ dùng `bigint` cho số cent và `number` nguyên từ 0 đến 10.000 cho tỷ lệ theo **basis points** (10.000 điểm = 100%).

Đây là **hợp đồng minh họa**. Hệ thống tài chính thực còn phải quy định thuế, chiết khấu chồng nhau, tỷ giá, đồng tiền có số chữ số thập phân khác nhau, kiểm toán và quy tắc hoàn tiền.

### 3.1. Đặt tên cho hai khái niệm

Thay vì định nghĩa:

~~~ts
function total(price: number, count: number, rate: number): number {
  return Math.round(price * count * (1 - rate));
}
~~~

Ta mong muốn một API có thể đọc như:

~~~ts
const price = Money.fromCents(1_499n, "USD");
const discount = DiscountRate.fromBasisPoints(1_500);
const payable = priceAfterDiscount(price, 2, discount);

// 2 món × 1.499 cent = 2.998 cent.
// Giảm 15%: 449,7 cent, làm tròn thành 450 cent.
// Phải trả: 2.548 cent.
~~~

Người đọc không phải nhớ `0.15` là tỷ lệ dạng số thực hay 15%; số tiền mang đơn vị tiền trong kiểu; việc tính sau giảm giá được đặt tên theo miền nghiệp vụ.

### 3.2. Triển khai value object cùng kiểm tra hợp lệ

Ví dụ TypeScript hoàn chỉnh, có thể đặt vào `pricing.ts`. Dùng `bigint` để các phép tính trung gian trên số cent và basis points trong ví dụ không chịu sai số của số thực:

~~~ts
export type Currency = "USD" | "EUR";

/** Giá trị tiền không âm, tính bằng cent cho USD/EUR. */
export class Money {
  private constructor(
    public readonly cents: bigint,
    public readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static fromCents(cents: bigint, currency: Currency): Money {
    if (typeof cents !== "bigint" || cents < 0n) {
      throw new RangeError("Amount must be non-negative bigint cents");
    }
    if (currency !== "USD" && currency !== "EUR") {
      throw new RangeError("Unsupported currency");
    }
    return new Money(cents, currency);
  }

  times(quantity: number): Money {
    if (!Number.isSafeInteger(quantity) || quantity < 0) {
      throw new RangeError("Quantity must be a non-negative integer");
    }
    return Money.fromCents(
      this.cents * BigInt(quantity),
      this.currency
    );
  }

  add(other: Money): Money {
    this.requireSameCurrency(other);
    return Money.fromCents(this.cents + other.cents, this.currency);
  }

  subtract(other: Money): Money {
    this.requireSameCurrency(other);
    if (other.cents > this.cents) {
      throw new RangeError("Negative result is not allowed");
    }
    return Money.fromCents(this.cents - other.cents, this.currency);
  }

  equals(other: Money): boolean {
    return this.cents === other.cents &&
      this.currency === other.currency;
  }

  private requireSameCurrency(other: Money): void {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
  }
}

/** 0..10_000 basis points = 0..100%. */
export class DiscountRate {
  private constructor(public readonly basisPoints: number) {
    Object.freeze(this);
  }

  static fromBasisPoints(basisPoints: number): DiscountRate {
    if (
      !Number.isInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new RangeError("Discount must be 0..10_000 bps");
    }
    return new DiscountRate(basisPoints);
  }

  discountFor(amount: Money): Money {
    // Làm tròn nửa cent lên cho số tiền không âm.
    const discountCents =
      (amount.cents * BigInt(this.basisPoints) + 5_000n) / 10_000n;
    return Money.fromCents(discountCents, amount.currency);
  }
}

export function priceAfterDiscount(
  unitPrice: Money,
  quantity: number,
  discount: DiscountRate
): Money {
  const subtotal = unitPrice.times(quantity);
  return subtotal.subtract(discount.discountFor(subtotal));
}
~~~

Ở đây có những quyết định thiết kế đáng chú ý:

- Constructor là `private`, nên code TypeScript thông thường phải đi qua `fromCents` và `fromBasisPoints` thay vì tự tạo instance không hợp lệ.
- Kiểm tra **runtime** được đặt tại điểm tạo. TypeScript chỉ giúp ở thời điểm biên dịch; dữ liệu nhận từ HTTP, JSON hay JavaScript vẫn cần được kiểm tra khi chạy.
- `Money` mang **loại tiền**, không cho cộng USD với EUR. Cộng hai khoản tiền khác đơn vị cần một nghiệp vụ quy đổi với tỷ giá và thời điểm xác định; không nên ngầm cộng.
- `readonly` và `Object.freeze(this)` giúp instance của ví dụ không bị thay đổi thuộc tính sau khi tạo. Mỗi phép toán trả một instance mới.
- `DiscountRate` quản lý phạm vi 0–10.000 basis points; caller không phải tự thống nhất cách hiểu `0.15`, `15` và `1500`.
- `Money` trong ví dụ chỉ biểu diễn tiền **không âm**. Nếu miền nghiệp vụ cần số dư âm hoặc khoản điều chỉnh âm, phải thiết kế rõ kiểu hoặc phép toán tương ứng, không lén bỏ điều kiện kiểm tra.

**Lưu ý kỹ thuật:** ví dụ sử dụng `bigint`, cần target/runtime hỗ trợ ES2020 hoặc tương đương. `JSON.stringify` không tự serialize giá trị `bigint`; API và storage cần chuyển đổi qua dạng chuỗi/số theo hợp đồng rõ ràng. `Object.freeze` cũng không thay thế việc xác thực dữ liệu đầu vào và không tự động đóng băng object lồng sâu nếu value object chứa cấu trúc mutable.

### 3.3. Bất biến được bảo vệ ở đâu?

| Bất biến | Nơi bảo vệ | Nếu chỉ dùng primitive thì sao? |
| --- | --- | --- |
| Không được tạo số tiền âm | `Money.fromCents` | Mỗi caller phải nhớ kiểm tra dấu |
| Chỉ hỗ trợ loại tiền định nghĩa trong hợp đồng | `Money.fromCents` | Dễ truyền chuỗi tự do hoặc nhầm đơn vị |
| Không cộng tiền khác loại | `Money.add` | `100 USD + 50 EUR` có thể trở thành `150` mà không có cảnh báo |
| Không tạo số lượng âm/thập phân | `Money.times` | Tính giá có thể nhận số lượng sai |
| Giảm giá trong khoảng 0–100% | `DiscountRate.fromBasisPoints` | Giá trị `-20` hoặc `15000` có thể lọt vào |
| Cách làm tròn giảm giá thống nhất | `DiscountRate.discountFor` | Mỗi chỗ tính có thể làm tròn khác |
| Số tiền cuối cùng không âm | `Money.subtract` | Phép trừ tự do có thể tạo số tiền âm ngoài hợp đồng |

Một thiết kế tốt không chỉ thay tên `number` thành `Money`; nó làm **các thao tác không hợp lệ khó biểu diễn hơn**, và tập trung quy tắc ở nơi có thể test.

## 4. Kiểm thử value object theo hợp đồng, không chỉ theo constructor

Value object có giá trị nhất khi test mô tả **bất biến và hành vi**, không chỉ việc khởi tạo thành công. Ví dụ với Vitest, giả sử code ở mục 3 được export từ `pricing.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  DiscountRate,
  Money,
  priceAfterDiscount,
} from "./pricing";

describe("Money", () => {
  it("cộng tiền cùng loại và giữ ngữ nghĩa giá trị", () => {
    const a = Money.fromCents(500n, "USD");
    const b = Money.fromCents(200n, "USD");
    const sum = a.add(b);

    expect(sum.cents).toBe(700n);
    expect(sum.currency).toBe("USD");
    expect(a.cents).toBe(500n); // Không sửa đầu vào.
    expect(sum.equals(Money.fromCents(700n, "USD"))).toBe(true);
  });

  it("từ chối tiền âm và phép cộng khác loại", () => {
    expect(() => Money.fromCents(-1n, "USD")).toThrow(RangeError);
    expect(() =>
      Money.fromCents(500n, "USD")
        .add(Money.fromCents(500n, "EUR"))
    ).toThrow("Currency mismatch");
  });

  it("không cho số lượng không hợp lệ", () => {
    const price = Money.fromCents(100n, "USD");
    expect(() => price.times(-1)).toThrow(RangeError);
    expect(() => price.times(1.5)).toThrow(RangeError);
  });
});

describe("DiscountRate", () => {
  it("không cho tỷ lệ vượt biên", () => {
    expect(() => DiscountRate.fromBasisPoints(-1))
      .toThrow(RangeError);
    expect(() => DiscountRate.fromBasisPoints(10_001))
      .toThrow(RangeError);
    expect(() => DiscountRate.fromBasisPoints(12.5))
      .toThrow(RangeError);
  });

  it("tính giảm giá và làm tròn đúng theo quy ước", () => {
    const price = Money.fromCents(1_499n, "USD");
    const discount = DiscountRate.fromBasisPoints(1_500);

    expect(priceAfterDiscount(price, 2, discount).cents)
      .toBe(2_548n);
    // 105 cent giảm 10% = 10,5 cent, làm tròn giảm 11 cent.
    expect(
      priceAfterDiscount(
        Money.fromCents(105n, "USD"),
        1,
        DiscountRate.fromBasisPoints(1_000)
      ).cents
    ).toBe(94n);
  });
});
~~~

**Phạm vi test:** các test chứng minh một số quy tắc được ví dụ xác định. Hệ thống thực cần kiểm tra thêm dữ liệu biên, tính đúng đắn của chính sách và test tích hợp tại ranh giới API/thanh toán. Kiểm thử không được bỏ qua chỉ vì kiểu được gọi là "an toàn".

## 5. Ranh giới HTTP/JSON: xác thực trước khi tạo value object

TypeScript **không thể tự bảo đảm dữ liệu mạng có hình dạng đúng ở runtime**. Một client có thể gửi:

~~~json
{
  "cents": "-1000",
  "currency": "USDD"
}
~~~

Giả sử hợp đồng truyền tiền qua JSON dùng trường `cents` là **chuỗi số nguyên thập phân không âm** để không mất chính xác, và `currency` là `USD` hoặc `EUR`. Ta cần chuyển dữ liệu từ kiểu `unknown` thành `Money` tại ranh giới:

~~~ts
import { Money } from "./pricing";

export function parseMoneyDto(value: unknown): Money {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    throw new TypeError("Expected money object");
  }

  const fields = value as Record<string, unknown>;
  if (
    typeof fields.cents !== "string" ||
    !/^\d+$/.test(fields.cents)
  ) {
    throw new TypeError("cents must be decimal digits");
  }
  if (fields.currency !== "USD" && fields.currency !== "EUR") {
    throw new TypeError("Unsupported currency");
  }

  return Money.fromCents(BigInt(fields.cents), fields.currency);
}

export function moneyToDto(money: Money): {
  cents: string;
  currency: "USD" | "EUR";
} {
  return {
    cents: money.cents.toString(),
    currency: money.currency,
  };
}
~~~

Quy trình dữ liệu lý tưởng:

~~~mermaid
flowchart LR
    A["HTTP/JSON: unknown"] --> B["Validate và parse DTO"]
    B --> C["Money/DiscountRate hợp lệ"]
    C --> D["Quy tắc nghiệp vụ"]
    D --> E["Chuyển value object sang DTO"]
    E --> F["JSON/storage"]
~~~

Khi đã qua bước kiểm tra, phần nghiệp vụ có thể yêu cầu `Money` thay vì tự diễn giải chuỗi ở mỗi hàm. Nếu cần dùng thư viện schema validation, có thể triển khai cùng nguyên tắc; không cần bắt buộc một thư viện cụ thể để hiểu bài.

**Không được xem `as Money` là xác thực.** Ép kiểu chỉ nói với TypeScript tin rằng một giá trị có kiểu đó; nó không chạy constructor hoặc kiểm tra bất biến. Tương tự, dữ liệu từ ORM/JSON được deserialize không tự trở thành instance `Money` có phương thức và hợp đồng hợp lệ.

## 6. Những kiểu có ý nghĩa khác: không chỉ tiền

### 6.1. Khoảng thời gian phải có thứ tự hợp lệ

Hai tham số `Date` riêng lẻ dễ tạo ra một khoảng thời gian đảo ngược, và `Date` của JavaScript là đối tượng có thể sửa đổi. Có thể lưu giá trị thời gian bên trong kiểu không thay đổi:

~~~ts
export class TimeRange {
  private constructor(
    private readonly startMillis: number,
    private readonly endMillis: number
  ) {
    Object.freeze(this);
  }

  static between(start: Date, end: Date): TimeRange {
    const from = start.getTime();
    const to = end.getTime();
    if (!Number.isFinite(from) || !Number.isFinite(to)) {
      throw new RangeError("Invalid date");
    }
    if (from > to) {
      throw new RangeError("Start must not be after end");
    }
    return new TimeRange(from, to);
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return Number.isFinite(time) &&
      time >= this.startMillis &&
      time <= this.endMillis;
  }

  getStart(): Date {
    return new Date(this.startMillis);
  }
}
~~~

Trong ví dụ, khoảng thời gian **bao gồm hai đầu mút**. Hệ thống thực có thể cần khoảng nửa mở `[start, end)`, múi giờ, lịch kinh doanh hoặc quy tắc ngày địa phương; cần thể hiện rõ ở tên, test và hợp đồng. Việc giữ milliseconds bên trong tránh caller sửa `Date` sau khi đã tạo để phá bất biến.

### 6.2. Định danh có cùng biểu diễn nhưng khác loại

Nếu `OrderId` và `CustomerId` đều là `string`, code dễ truyền nhầm mà compiler không biết:

~~~ts
function loadOrder(orderId: string): void {
  // ...
}

const customerId = "customer_42";
loadOrder(customerId); // TypeScript chấp nhận.
~~~

Trong các trường hợp chỉ cần phân biệt kiểu tại compile time, có thể dùng **branded type** với hàm tạo có kiểm tra:

~~~ts
declare const orderIdBrand: unique symbol;
export type OrderId = string & {
  readonly [orderIdBrand]: "OrderId";
};

export function parseOrderId(raw: string): OrderId {
  if (!/^ord_[a-z0-9]+$/.test(raw)) {
    throw new TypeError("Invalid order id");
  }
  return raw as OrderId;
}

function loadOrder(orderId: OrderId): void {
  // ...
}

loadOrder(parseOrderId("ord_42"));
// loadOrder("customer_42"); // Lỗi kiểu khi biên dịch.
~~~

Branded type **không tạo object ở runtime**; nó nhẹ, phù hợp khi chỉ cần dấu phân biệt và parser ở biên. Nhưng đây **không phải an toàn tuyệt đối**: `as OrderId`, dữ liệu JS không kiểm soát hoặc truy cập qua `any` vẫn có thể vượt kiểm tra. Nếu khái niệm còn có nhiều quy tắc/hành vi phức tạp, value object thực sự có thể phù hợp hơn.

### 6.3. Tập giá trị đóng thay vì chuỗi tự do

Với trạng thái có danh sách hữu hạn:

~~~ts
type OrderStatus = "created" | "paid" | "cancelled";

function canShip(status: OrderStatus): boolean {
  return status === "paid";
}
~~~

Một **union type** đơn giản đã giúp API rõ hơn `status: string`, không nhất thiết cần tạo một class. Khi nhận JSON vẫn phải xác nhận chuỗi thuộc tập giá trị cho phép. Nếu trạng thái có **quy tắc chuyển** hoặc tác dụng phụ cần bảo vệ, có thể đặt chuyển trạng thái vào domain object chịu trách nhiệm duy trì bất biến.

## 7. Chọn hình thức đóng gói phù hợp với chi phí

Không phải kiểu có ý nghĩa nào cũng cần class. Mức đóng gói nên tương xứng với hành vi và số nơi dùng:

| Giải pháp | Phù hợp khi | Giới hạn cần nhớ |
| --- | --- | --- |
| **Tên kiểu / union type** | Có tập giá trị hữu hạn hoặc cần diễn đạt ý nghĩa API | Mất tác dụng khi dữ liệu bị bỏ qua runtime validation |
| **Branded type + parser** | Muốn phân biệt nhiều giá trị cùng nền tảng `string`/`number` | Brand bị bypass bằng ép kiểu; không có hành vi runtime riêng |
| **Parameter object / record** | Có nhóm dữ liệu thường đi cùng, cùng vai trò | Chỉ gom trường không tự bảo vệ bất biến |
| **Value object bất biến** | Có quy tắc hợp lệ và phép toán cần dùng thống nhất ở nhiều nơi | Thêm constructor/factory, mapping DTO và thao tác mới |
| **Domain entity / aggregate** | Có danh tính, vòng đời, trạng thái và bất biến thay đổi theo thao tác | Đắt hơn nhiều so với value object; không nên dùng cho từng chuỗi nhỏ |
| **Giữ primitive** | Phép tính cục bộ đơn giản, không có ngữ nghĩa miền nghiệp vụ cần bảo vệ | Nếu quy tắc lặp ở nhiều nơi, nên đánh giá lại |

Ví dụ, một hàm cục bộ `sum(a: number, b: number)` không cần `SummableNumber`. Một hàm xử lý đồ họa nhận tọa độ `x, y` có thể nhận một `Point` nếu tọa độ luôn đi cùng, nhưng không phải lúc nào cũng cần class phức tạp. Mục tiêu là làm rõ **quy tắc thực tế**, không phải đạt số lượng kiểu lớn nhất.

### 7.1. Value object không thay thế mọi tầng kiểm tra

Một `Money` hợp lệ cho biết **giá trị không âm và có loại tiền hỗ trợ**. Nó chưa chứng minh:

- Khách hàng được phép mua sản phẩm hoặc nhận giảm giá hay không;
- Người gọi được phép dùng loại tiền này trên tài khoản hay không;
- Có đủ số dư hay hạn mức thanh toán hay không;
- Tỷ giá hoặc chính sách giảm còn hiệu lực tại thời điểm giao dịch hay không;
- Tổng cuối cùng có tuân thủ luật thuế và quy tắc nghiệp vụ của sản phẩm hay không.

Các quy tắc phụ thuộc **ngữ cảnh giao dịch, quyền truy cập, dữ liệu ngoài hoặc trạng thái nhiều thực thể** thường thuộc về domain service, aggregate hay use case tương ứng. Không nên nhồi mọi điều kiện vào constructor của `Money`.

### 7.2. Vấn đề về đơn vị và độ chính xác

Một value object dùng tiền phải nói rõ:

1. **Đơn vị:** cent, đồng, hoặc số đơn vị nhỏ nhất theo loại tiền;
2. **Miền giá trị:** cho phép số âm hay không; giới hạn lưu trữ;
3. **Làm tròn:** khi tính thuế, giảm giá, phân bổ; làm tròn trên dòng hay trên tổng;
4. **Đổi tiền:** không ngầm quy đổi nếu thiếu tỷ giá và mốc thời gian;
5. **Serialization:** giao diện với JSON, database và hệ thống khác;
6. **Tính nhất quán lịch sử:** hóa đơn đã chốt không được tự động tính lại bằng chính sách hôm nay.

Ví dụ ở mục 3 dùng `bigint` để thực hiện phép toán nguyên, nhưng cần quy định cụ thể phép làm tròn (mục 3 chọn làm tròn nửa cent lên cho khoản giảm giá không âm). Các ứng dụng khác có thể dùng thư viện decimal chính xác hoặc quy tắc banker's rounding; quan trọng là **cùng một khái niệm dùng nhất quán một quy tắc đã được xác nhận**.

## 8. Lộ trình refactoring từ primitive sang kiểu có ý nghĩa

Không nên thay toàn bộ `string` và `number` trên codebase trong một lần. Hãy bắt đầu ở một điểm mà dữ liệu có ý nghĩa và nguy cơ sai rõ ràng.

~~~mermaid
flowchart TD
    A["Nhiều primitive có quy tắc nghiệp vụ"] --> B["Tìm lỗi, kiểm tra lặp và cách dữ liệu được truyền"]
    B --> C["Xác định khái niệm cùng bất biến"]
    C --> D{"Quy tắc có ổn định và được sở hữu rõ?"}
    D -- "Chưa" --> E["Làm rõ hợp đồng; giữ cách biểu diễn đơn giản"]
    D -- "Có" --> F["Chọn union / brand / parameter object / value object"]
    F --> G["Viết parser/factory và test giá trị hợp lệ, không hợp lệ"]
    G --> H["Chuyển một luồng sử dụng, giữ adapter ở ranh giới nếu cần"]
    H --> I["Kiểm tra dữ liệu, serialization và contract cũ"]
    I --> J{"Lỗi và chi phí thay đổi có giảm?"}
    J -- "Có" --> K["Mở rộng dần sang các caller phù hợp"]
    J -- "Không" --> L["Điều chỉnh thiết kế hoặc giữ primitive"]
~~~

**Bước 1 — Chỉ ra smell bằng bằng chứng.** Ví dụ: "Ba service kiểm tra giảm giá khác nhau; đã xảy ra lỗi dùng 15 thay cho 0,15", thay vì chỉ nói "code dùng quá nhiều `number`".

**Bước 2 — Viết hợp đồng trước khi thiết kế kiểu.** Nêu đơn vị, miền hợp lệ, trường hợp biên, quyền sở hữu dữ liệu, thời điểm chính sách và tác dụng phụ. Phân biệt **giá trị có thể suy ra** với **snapshot đã chốt**.

**Bước 3 — Tạo một kiểu nhỏ có tên đúng.** Bắt đầu từ phép kiểm tra đang lặp; tránh dựng hierarchy, registry hay interface tổng quát khi chưa có biến thể thật sự.

**Bước 4 — Chuyển kiểm tra về ranh giới tạo.** Constructor/factory nhận và kiểm tra dữ liệu; các API bên trong nhận kiểu đã hợp lệ. Nếu dữ liệu đi qua JSON/ORM, tạo mapping có validate hai chiều theo hợp đồng.

**Bước 5 — Giữ hành vi trong quá trình di chuyển.** Thêm test trước, chuyển một nhóm caller nhỏ, có adapter cho API cũ nếu cần. Chú ý đặc biệt đến làm tròn, kiểu lỗi, định dạng lưu trữ, thời điểm hiệu lực và tính đúng đắn của các phép toán.

**Bước 6 — Đánh giá sau thay đổi.** Số lần kiểm tra lặp có giảm không? Caller có còn truyền nhầm đơn vị, loại tiền hoặc định danh không? Test có đơn giản hơn? Có phát sinh conversion/boxing nhiều lớp, thay đổi performance hay phụ thuộc dữ liệu mới không?

### 8.1. Tách thay đổi cấu trúc khỏi thay đổi nghiệp vụ

Giả sử code cũ dùng `Math.round` với số thực, còn value object mới tính bằng số nguyên và làm tròn theo phép chia. Dù ý định công thức giống nhau, **kết quả có thể khác tại các trường hợp biên**. Khi chưa xác nhận đó là thay đổi được phép, phải so sánh đầu ra cũ/mới với tập dữ liệu đại diện và test các điểm làm tròn.

Việc sửa bug sai đơn vị hoặc đổi quy tắc tính thuế nên được quản lý như **thay đổi hành vi có chủ đích**. Refactoring nhằm cải thiện cấu trúc và thường giữ nguyên hành vi quan sát được; không nên gộp hai mục tiêu rồi khó xác định nguyên nhân khi số tiền thay đổi.

## 9. Mối liên hệ với các code smell khác

| Code smell | Primitive Obsession có thể góp phần tạo ra điều gì? | Cách kiểm tra trước khi refactor |
| --- | --- | --- |
| **Long Method** | Hàm vừa tính vừa kiểm tra nhiều giá trị và đơn vị rời rạc | Có nhóm quy tắc giá trị nào đủ gắn kết để đóng gói không? |
| **Large Class** | Lớp ôm hàng loạt trường nguyên thủy và logic hợp lệ cho nhiều khái niệm | Những bất biến nào thực sự cùng một trách nhiệm? |
| **Duplicate Code** | Mỗi caller tự validate email, tiền, phần trăm theo cách riêng | Các nơi có cùng ngữ nghĩa hay quy tắc khác nhau theo phiên bản? |
| **Feature Envy** | Hàm ngoài đọc nhiều trường primitive của đối tượng để tự áp quy tắc | Bất biến thuộc về đối tượng nào, hành vi có nên chuyển gần dữ liệu không? |
| **Shotgun Surgery** | Đổi cách làm tròn hay giới hạn giá trị phải sửa nhiều file | Có thể đặt một nguồn chân lý cho phép toán để giảm phạm vi sửa không? |
| **Long Parameter List** | Một hàm nhận nhiều `string`, `number` dễ nhầm thứ tự | Tham số có tạo thành value object/parameter object tự nhiên không? |

Không có ánh xạ máy móc "Primitive Obsession → tạo class cho mọi trường". Đôi khi union type là đủ. Đôi khi lỗi thật đến từ chính sách bị phân tán giữa các dịch vụ, và tạo `Money` không tự sửa được cấu trúc sở hữu chính sách đó.

## 10. Khi nào **không nên** tạo value object?

### 10.1. Giá trị không có quy tắc miền nghiệp vụ độc lập

Biến `pageIndex` chỉ dùng trong một vòng lặp nội bộ, hay `length` để tính kích thước mảng, thường không cần class. Nếu chưa có nguy cơ nhầm đơn vị hoặc bất biến lặp, primitive có thể là lựa chọn sáng sủa hơn.

### 10.2. Đóng gói tạo chi phí lớn hơn lợi ích

Một thư viện xử lý dữ liệu tần suất rất cao có thể nhạy cảm với số lần cấp phát và chuyển đổi. Trong một số runtime, đóng gói giá trị bằng object mới trên mỗi phép toán có thể có chi phí đáng kể. Cần benchmark với tải thực tế trước khi thay đổi đường chạy nóng. Các value object có thể dùng biểu diễn hiệu quả hơn nếu thiết kế cần, nhưng **lý do hiệu năng phải được đo**, không suy từ cảm giác.

### 10.3. Kiểu mới tạo vòng phụ thuộc

Nếu `Money` cần import `OrderService`, `PaymentRepository` và `HttpRequest` chỉ để kiểm tra số tiền có hợp lệ không, ranh giới đã bị chọn sai. Value object thường nên giữ các **bất biến nội tại**, còn kiểm tra dựa vào quyền truy cập, trạng thái tài khoản hoặc mạng nên đặt ở tầng sở hữu use case.

### 10.4. Tưởng một kiểu đã được validate vĩnh viễn

Một `DateRange` hợp lệ ở thời điểm tạo không chứng minh phòng họp vẫn trống vào thời điểm đặt lịch. Một `EmailAddress` có định dạng chấp nhận được không chứng minh địa chỉ tồn tại. Một `DiscountRate` trong khoảng 0–100% không chứng minh khách có quyền nhận mức giảm ấy. **Kiểu bảo vệ quy tắc nội tại; ngữ cảnh hệ thống vẫn có quy tắc riêng**.

### 10.5. Value object cho sai khái niệm

Nếu `CustomerId` và `OrderId` được gộp vào `AnyId`, compiler lại mất cơ hội phân biệt hai loại. Nếu `Money` được gộp với `Points` chỉ vì đều có thể biểu diễn bằng số nguyên, phép cộng có thể vô tình trộn tiền và điểm thưởng. **Ranh giới phải theo ý nghĩa và lý do thay đổi**, không chỉ theo kiểu dữ liệu nền.

## 11. Thực hành chẩn đoán

### Tình huống A — Giá trị phần trăm truyền sai đơn vị

Nhóm có hai API: `applyDiscount(price, 0.15)` và `calculateTax(price, 15)`. Một developer tái sử dụng biến `rate` nên kết quả bị sai 100 lần.

**Hỏi:** đây có phải vấn đề Primitive Obsession? Cách sửa nào có cơ sở?

**Gợi ý:** đây là bằng chứng cụ thể về hai khái niệm tỷ lệ/đơn vị được biểu diễn bằng `number` mơ hồ. Xác định hợp đồng từng API và chọn kiểu `DiscountRate`, `TaxRate` hoặc một `Percentage` dùng chung **chỉ khi chúng thực sự có cùng bất biến và cách làm tròn**. Cần test chuyển đổi giữa fraction, percent và basis points; không tự động gom chính sách thuế và chính sách giảm giá vào một class.

### Tình huống B — Hai loại định danh đều là chuỗi

`loadInvoice(customerId)` không báo lỗi biên dịch vì tham số và giá trị đều là `string`. Hậu quả là truy vấn trả rỗng hoặc dữ liệu sai.

**Gợi ý:** đặt `InvoiceId` và `CustomerId` thành kiểu phân biệt; validate tại boundary. Nếu chỉ cần phân biệt compile time, branded type có thể đủ. Nếu mỗi định danh cần quy tắc biến đổi/định dạng, cân nhắc value object. Cần bảo vệ trước việc ép kiểu cưỡng bức.

### Tình huống C — Dữ liệu tiền tệ phải giữ lịch sử

Một hóa đơn cũ ghi `chargedCents = 9000` và `currency = "USD"`. Quy tắc giá hiện tại đã đổi; kỹ sư đề nghị bỏ lưu `chargedCents` và mỗi lần hiển thị thì tính lại từ giỏ hàng.

**Gợi ý:** số tiền đã chốt là dữ kiện lịch sử, không nhất thiết là giá trị dẫn xuất theo quy tắc hiện tại. Value object `Money` có thể giúp diễn đạt đơn vị và bất biến, nhưng vẫn cần **snapshot của giao dịch** và kiểm tra tương thích dữ liệu. Đừng biến một đợt refactor thành thay đổi cách ghi nhận kế toán.

### Tình huống D — Ngày bắt đầu và kết thúc truyền riêng

Các endpoint khác nhau kiểm tra `startDate <= endDate` theo cách khác nhau. Một endpoint bỏ sót và tạo báo cáo cho khoảng thời gian đảo ngược.

**Gợi ý:** một `TimeRange` với factory kiểm tra thứ tự và semantics đầu mút rõ có thể tập trung bất biến. Đảm bảo parse ngày, múi giờ và cách biểu diễn thời điểm nhất quán, đồng thời test ngày không hợp lệ và khoảng rỗng.

### Tình huống E — Tối ưu gây cấp phát object

Một pipeline xử lý hàng chục triệu điểm dữ liệu tạo `Money` mới cho từng bước tính. Benchmark cho thấy tăng cấp phát/GC và độ trễ vượt SLO.

**Gợi ý:** giữ hợp đồng miền nghiệp vụ có ý nghĩa ở boundary, nhưng cân nhắc biểu diễn nội bộ tối ưu khi có bằng chứng đo và test xác nhận bất biến không bị phá. Không kết luận value object sai trong mọi bối cảnh; điều chỉnh nơi và cách dùng để đáp ứng cả tính đúng đắn lẫn hiệu năng.

## 12. Checklist khi review Primitive Obsession

- [ ] Đã chỉ ra **khái niệm nghiệp vụ** đang bị mã hóa bằng primitive, không chỉ thấy `string` hoặc `number`.
- [ ] Có bằng chứng về nhầm đơn vị, kiểm tra lặp, giá trị không hợp lệ hoặc nhiều nguồn chân lý.
- [ ] Đã định nghĩa phạm vi hợp lệ, bất biến, đơn vị, quy tắc làm tròn và cách so sánh giá trị.
- [ ] Đã xác định **ai sở hữu** phép kiểm tra và khi nào dữ liệu được coi là hợp lệ.
- [ ] Đã chọn hình thức phù hợp: union, brand, parameter object, value object hoặc giữ primitive.
- [ ] Constructor/factory/parser ngăn dữ liệu sai vào phần nghiệp vụ; không dựa vào ép kiểu TypeScript để xác thực runtime.
- [ ] Đã kiểm tra tính bất biến khi object chứa `Date`, mảng hoặc đối tượng mutable khác.
- [ ] Đã thiết kế serialization và tái tạo từ JSON/database phù hợp với kiểu dữ liệu.
- [ ] Test bao phủ giá trị hợp lệ, biên, giá trị sai, phép toán và khả năng tương thích cũ.
- [ ] Refactoring giữ đúng hành vi hiện có hoặc tách riêng thay đổi quy tắc đã được xác nhận.
- [ ] Đã cân nhắc chi phí bổ sung về phụ thuộc, chuyển đổi và hiệu năng.

### Ghi nhớ

**Primitive Obsession trở thành vấn đề khi các giá trị có ý nghĩa và quy tắc hợp lệ bị phân tán thành những `number`/`string` không tự bảo vệ bất biến.** Value object, kiểu có tên và factory kiểm tra tại ranh giới giúp dữ liệu tự mang ngữ nghĩa, giảm kiểm tra lặp và làm API khó dùng sai hơn. Hãy đóng gói **đúng khái niệm và đúng quy tắc**, xác minh bằng test và bối cảnh thực tế; đừng tạo class chỉ để thay thế mọi primitive.
