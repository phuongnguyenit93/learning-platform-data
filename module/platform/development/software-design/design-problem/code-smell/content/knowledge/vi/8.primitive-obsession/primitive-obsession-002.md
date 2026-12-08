# Phân biệt dữ liệu đơn giản phù hợp với khái niệm nghiệp vụ cần kiểu riêng

Một biến `number` có thể biểu diễn số lần thử, độ tuổi, số tiền hoặc khoảng thời gian. Một `string` có thể là tên hiển thị, mã đơn hàng, mã khách hàng hoặc trạng thái thanh toán. Về mặt kỹ thuật, những giá trị đó cùng dùng kiểu nguyên thủy; về mặt nghiệp vụ, **chúng có ý nghĩa, quy tắc hợp lệ và cách sử dụng khác nhau**.

Điều này dẫn đến một câu hỏi thiết kế: **khi nào nên giữ `number`, `string`, `boolean` đơn giản và khi nào cần kiểu dữ liệu riêng cho khái niệm nghiệp vụ?** Chọn kiểu riêng quá sớm làm mã phức tạp; giữ mọi thứ ở kiểu nguyên thủy quá lâu có thể khiến lỗi lặp lại ở nhiều nơi.

Trong chương **Ám ảnh kiểu nguyên thủy** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, chúng ta luyện cách nhận diện *Primitive Obsession* dựa trên ngữ cảnh, test và bằng chứng về rủi ro trách nhiệm, bảo trì. Cách suy nghĩ này cũng áp dụng khi phân tích *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*: **không thay thế kiểu dữ liệu theo phong trào**, mà chọn refactoring có thể kiểm chứng hành vi.

## 1. Primitive Obsession là gì và không phải là gì?

*Primitive Obsession* là code smell xuất hiện khi một **khái niệm nghiệp vụ có quy tắc riêng** liên tục được biểu diễn bằng những giá trị nguyên thủy rời rạc, khiến ý nghĩa và bất biến phải được ghi nhớ hoặc kiểm tra ở nhiều nơi.

Ví dụ:

```ts
function transfer(
  fromAccountId: string,
  toAccountId: string,
  amount: number,
  currency: string
): void {
  // ...
}
```

Chữ ký này hợp lệ về cú pháp nhưng chưa nói được:

- `fromAccountId` và `toAccountId` có thể đảo chỗ mà TypeScript vẫn chấp nhận; liệu đây có phải hai vai trò cần phân biệt?
- `amount` là số đồng, số xu, số tiền thực có phần thập phân hay giá trị có thể âm?
- `currency` chấp nhận mã nào? `"VND"`, `"USD"` hay chuỗi bất kỳ?
- Có thể cộng `amount` bằng VND với một khoản bằng USD mà không cần quy đổi hay không?

**Không phải mọi biến nguyên thủy đều là smell.** Những giá trị như chỉ số vòng lặp `index`, số lần lặp `retryCount`, cờ nội bộ rõ nghĩa hoặc chuỗi dùng một lần để hiển thị thường hoàn toàn phù hợp. Mục tiêu không phải “loại bỏ primitive”, mà là **đặt tên và thực thi các quy tắc nghiệp vụ ở ranh giới phù hợp**.

### Nhận diện bằng tác động thực tế

| Quan sát trong mã | Câu hỏi cần kiểm chứng | Kết luận có thể xảy ra |
| --- | --- | --- |
| Cùng kiểm tra `amount >= 0` ở nhiều nơi | Đây có phải bất biến chung của **một loại tiền** không? | Có thể cần `NonNegativeAmount` hoặc `Price`; chưa chắc mọi `Money` đều không âm. |
| Nhiều hàm nhận `customerId: string` và `orderId: string` | Có lỗi truyền nhầm mã ID hoặc khó đọc ở caller không? | Có thể dùng branded type hoặc wrapper ID. |
| Trạng thái `"paid"`, `"pending"` nằm trong các chuỗi rời | Có typo, điều kiện bỏ sót hoặc giá trị không hợp lệ không? | Union type/enum có thể đủ. |
| Một cặp `startDate`, `endDate` luôn phải đi cùng nhau | Ai bảo đảm mốc đầu trước mốc cuối? | Có thể tạo `DateRange` nếu quan hệ đó có ý nghĩa ổn định. |
| Hàm nhận `pageSize: number` trong một file | Có quy tắc lặp lại và nhầm lẫn thực tế không? | Có thể giữ `number` và kiểm tra ở đầu vào. |
| Logic định dạng một nhãn dùng `text: string` | `text` có hành vi nghiệp vụ riêng không? | Thường không cần value object. |

Không sử dụng một số lượng biến hoặc câu lệnh làm ngưỡng tự động. **Bằng chứng lỗi, sự lặp lại của cùng bất biến và độ khó thay đổi** thường quan trọng hơn việc nhìn thấy bao nhiêu `string`/`number`.

## 2. Tiêu chí quyết định: giữ primitive hay tạo kiểu riêng?

Để chọn ranh giới phù hợp, hãy đánh giá năm yếu tố:

1. **Có ý nghĩa nghiệp vụ độc lập không?** `Money`, `OrderId`, `DateRange` thường mang ý nghĩa riêng; `loopIndex` ít khi có.
2. **Có bất biến đáng bảo vệ không?** Chẳng hạn mã phải có định dạng nhất định, ngày bắt đầu không sau ngày kết thúc, hai số tiền chỉ được cộng khi cùng đơn vị.
3. **Có hành vi đi kèm dữ liệu không?** Ví dụ, tiền cần cộng, so sánh và kiểm tra đơn vị; khoảng ngày có thể kiểm tra một ngày có nằm trong khoảng hay không.
4. **Có nhiều điểm sử dụng hoặc từng có lỗi không?** Nếu cùng logic validate/convert lặp khắp service, kiểu riêng có thể tập trung một nguồn quy tắc.
5. **Chi phí chuyển đổi và sử dụng có xứng đáng không?** Wrapper bổ sung code, API, serialization và đôi khi cấp phát bộ nhớ; phải so với lợi ích phòng ngừa lỗi.

### Ma trận lựa chọn ban đầu

| Dữ liệu và ngữ cảnh | Lựa chọn thường đủ | Lý do |
| --- | --- | --- |
| Chỉ số trong vòng lặp nội bộ | `number` | Không có khái niệm nghiệp vụ cần bảo vệ. |
| Số lần thử được dùng ở một hàm | `number` + tên `retryCount` | Một bất biến đơn giản có thể kiểm tra ngay tại nơi nhận. |
| Trạng thái có vài giá trị cố định | String literal union, ví dụ `"pending" | "paid"` | Hạn chế giá trị hợp lệ ở mức type mà chưa cần class. |
| Hai ID cùng là chuỗi, dễ truyền nhầm | Branded types hoặc wrapper ID | Giúp phân biệt miền nghiệp vụ ở compile time; cần validate ở runtime. |
| Số tiền có đơn vị và nhiều phép toán | `Money` value object | Gom kiểm tra số tiền, đơn vị và phép toán để tránh cộng sai tiền tệ. |
| Hai thời điểm có bất biến quan hệ và nhiều thao tác | `DateRange`/`Period` | Đặt kiểm tra và hành vi thuộc cùng khái niệm ở một chỗ. |
| Một tập tùy chọn ngắn chỉ dùng trong một API | Options object/interface | Làm rõ lời gọi; chưa chắc cần class hoặc value object có hành vi. |

Đây là **gợi ý khởi đầu**, không phải quy tắc bắt buộc. Một hệ thống hiệu năng cao hoặc giao thức bên ngoài có thể lưu dữ liệu nguyên thủy ở lớp truyền tải, rồi dùng kiểu chuyên biệt ở vùng nghiệp vụ có rủi ro cao.

## 3. Ví dụ xuyên suốt: số tiền là `number` nhưng thiếu đơn vị

Giả sử ứng dụng thanh toán dùng đồng Việt Nam, số nguyên VND cho phí nội địa, và có tích hợp quốc tế trả số tiền theo **đơn vị nhỏ nhất của tiền tệ**: ví dụ USD tính bằng cent. Mỗi loại tiền được biểu diễn bằng một `number` ở hệ thống cũ:

```ts
function calculatePayable(subtotal: number, shipping: number): number {
  return subtotal + shipping;
}

const subtotalVnd = 200_000; // 200.000 đồng
const shippingUsdCents = 500; // 5,00 USD (cent)

const wrongTotal = calculatePayable(subtotalVnd, shippingUsdCents);
// 200_500: code chạy, nhưng phép cộng vô nghĩa về nghiệp vụ.
```

Tên biến tại caller có đơn vị nhưng **chữ ký hàm không bảo vệ được đơn vị**. Type checker chỉ nhìn thấy hai giá trị `number`. Đây là dấu hiệu mạnh hơn một phép tính dùng `number` bình thường, vì lỗi có thể làm sai tiền thật.

### 3.1. Làm rõ hợp đồng trước khi refactor

Đối với ví dụ này, quy ước là:

- `VND` dùng đồng (không có phần nhỏ trong ví dụ); `USD` dùng cent.
- Một số tiền gồm **giá trị nguyên ở đơn vị nhỏ nhất** và **mã tiền tệ**.
- Chỉ được cộng hai giá trị nếu cùng tiền tệ.
- Cho phép số tiền âm ở tầng `Money` vì hoàn tiền, bút toán điều chỉnh hoặc số dư có thể âm. Quy tắc “giá bán không âm” sẽ được kiểm soát ở khái niệm thích hợp hơn.
- Dữ liệu đầu vào phải là số nguyên an toàn của JavaScript (`Number.isSafeInteger`); miền giá trị lớn vượt giới hạn đó cần cơ chế số nguyên khác.
- Phép tính cộng không tự chuyển đổi tiền tệ; quy đổi là nghiệp vụ riêng cần tỷ giá, thời điểm và quy tắc làm tròn.

Việc mô tả hợp đồng trước giúp tránh một refactoring tưởng như “chỉ bọc kiểu” nhưng âm thầm đổi quy tắc nghiệp vụ.

### 3.2. Tạo value object `Money` vừa đủ trách nhiệm

```ts
type Currency = "VND" | "USD";

class Money {
  private constructor(
    private readonly minorUnits: number,
    public readonly currency: Currency
  ) {}

  static fromMinorUnits(value: number, currency: Currency): Money {
    if (!Number.isSafeInteger(value)) {
      throw new RangeError("Amount must be a safe integer");
    }
    return new Money(value, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }

    const sum = this.minorUnits + other.minorUnits;
    return Money.fromMinorUnits(sum, this.currency);
  }

  toMinorUnits(): number {
    return this.minorUnits;
  }
}
```

**Value object** ở đây đại diện cho **giá trị**, không phải danh tính độc lập như một bản ghi khách hàng. Nó được tạo trong trạng thái hợp lệ, không bị sửa thuộc tính sau khi tạo và phép cộng trả **đối tượng mới**. Đặt `constructor` riêng tư ngăn code TypeScript bình thường tạo instance mà bỏ qua factory.

```ts
const subtotal = Money.fromMinorUnits(200_000, "VND");
const shipping = Money.fromMinorUnits(30_000, "VND");
const payable = subtotal.add(shipping);

payable.toMinorUnits(); // 230_000
payable.currency;       // "VND"

const usdShipping = Money.fromMinorUnits(500, "USD");
subtotal.add(usdShipping); // Ném lỗi do khác tiền tệ.
```

Hàm `add` giờ không cho phép phép cộng sai đơn vị một cách âm thầm. Bằng việc giữ phép tính trong `Money`, ta tránh lặp điều kiện kiểm tra tiền tệ ở từng service.

**Giới hạn cần nắm:** TypeScript chỉ kiểm tra kiểu khi biên dịch, không biến dữ liệu JSON thành `Money`; runtime vẫn phải kiểm tra. Class này chỉ minh họa cộng tiền và kiểm soát đơn vị; phần mềm tài chính thực còn cần quy tắc làm tròn, giới hạn số tiền, tỉ giá, thuế, giá trị tuyệt đối và mô hình kế toán phù hợp.

### 3.3. Bảo vệ quy tắc “giá bán không âm” ở đúng tầng

Không nên nhét `value >= 0` vào mọi đối tượng `Money`: vì một khoản hoàn tiền hoặc điều chỉnh âm có thể hợp lệ. Thay vì ép toàn bộ miền `Money` phải dương, hãy validate ở **ngữ cảnh giá bán**:

```ts
function createProductPrice(amount: Money): Money {
  if (amount.toMinorUnits() < 0) {
    throw new RangeError("Product price cannot be negative");
  }
  return amount;
}
```

Đây là bước đơn giản thể hiện nguyên tắc **bất biến thuộc khái niệm nào, kiểm tra ở khái niệm đó**. Nếu nhiều nơi cùng có bất biến “giá không âm” và nhiều hành vi khác liên quan, có thể tiến tới một `ProductPrice` value object. Nhưng nếu chỉ dùng một lần ở ranh giới nhỏ, hàm validate cũng có thể đủ.

### 3.4. Test cho quy tắc của kiểu riêng

```ts
import { expect, it } from "vitest";

it("cộng đúng hai khoản cùng tiền tệ", () => {
  const first = Money.fromMinorUnits(200_000, "VND");
  const second = Money.fromMinorUnits(30_000, "VND");

  const total = first.add(second);
  expect(total.currency).toBe("VND");
  expect(total.toMinorUnits()).toBe(230_000);
  expect(first.toMinorUnits()).toBe(200_000); // Không mutate đầu vào.
});

it("từ chối cộng khác tiền tệ", () => {
  const vnd = Money.fromMinorUnits(200_000, "VND");
  const usd = Money.fromMinorUnits(500, "USD");

  expect(() => vnd.add(usd)).toThrow("Cannot add different currencies");
});

it("từ chối số không an toàn", () => {
  expect(() => Money.fromMinorUnits(Number.NaN, "VND")).toThrow();
  expect(() => Money.fromMinorUnits(1.5, "VND")).toThrow();
  expect(() => Money.fromMinorUnits(Number.MAX_SAFE_INTEGER + 1, "VND"))
    .toThrow();
});
```

Test cho `Money` quan trọng, nhưng **không thay thế test tích hợp tính tiền**. Khi chuyển các phép tính cũ sang kiểu mới, phải xác nhận giá trị hiển thị, làm tròn, đầu ra API, thanh toán, hóa đơn và cách ghi dữ liệu vẫn tương đương với hợp đồng đã được chấp thuận.

## 4. Không phải trường hợp nào cũng cần class: chọn mức trừu tượng

Cùng mục tiêu biểu diễn nghiệp vụ có nhiều cách, với mức bảo vệ khác nhau.

### 4.1. Đặt tên rõ cho primitive

```ts
function calculateShippingFeeVnd(
  subtotalVnd: number,
  freeShippingThresholdVnd: number
): number {
  return subtotalVnd >= freeShippingThresholdVnd ? 0 : 30_000;
}
```

Với helper nhỏ, chỉ dùng trong luồng VND và đã validate đầu vào, tên có đơn vị là một cải thiện thực tế. Nếu không có lỗi trộn tiền tệ và hàm không vượt ranh giới nghiệp vụ, **không cần tạo `Money` chỉ để bọc hai số**.

### 4.2. Type alias: giúp đọc nhưng không phân biệt về kiểu

```ts
type CustomerId = string;
type OrderId = string;

function findOrder(id: OrderId): void {
  // ...
}

const customerId: CustomerId = "cus-42";
findOrder(customerId); // TypeScript vẫn chấp nhận.
```

Alias làm ý định rõ hơn ở chữ ký nhưng không tạo sự phân biệt khi kiểm tra kiểu. Với những ID dễ truyền nhầm giữa các service, có thể cần bước tiếp theo.

### 4.3. Branded types: phân biệt tại compile time

```ts
declare const customerIdBrand: unique symbol;
declare const orderIdBrand: unique symbol;

type CustomerId = string & {
  readonly [customerIdBrand]: true;
};
type OrderId = string & {
  readonly [orderIdBrand]: true;
};

function parseCustomerId(raw: string): CustomerId {
  if (!/^cus-[0-9]+$/.test(raw)) {
    throw new Error("Invalid customer ID");
  }
  return raw as CustomerId;
}

function parseOrderId(raw: string): OrderId {
  if (!/^ord-[0-9]+$/.test(raw)) {
    throw new Error("Invalid order ID");
  }
  return raw as OrderId;
}

function loadOrder(id: OrderId): void {
  // ...
}

const customerId = parseCustomerId("cus-42");
const orderId = parseOrderId("ord-7");

loadOrder(orderId);    // Hợp lệ.
// loadOrder(customerId); // Lỗi type nếu mở comment.
```

Các pattern `cus-...` và `ord-...` **chỉ là quy ước giả định cho ví dụ**. Trong hệ thống thật, định dạng ID phải lấy từ hợp đồng dữ liệu hiện có. Branded type giúp TypeScript nhận ra hai vai trò khác nhau **khi code tuân thủ type checker**. Nó **không tự thêm dấu brand vào giá trị runtime**, không ngăn `as OrderId` cố ý ép kiểu và không tự validate dữ liệu nhận qua HTTP/JSON. Factory/parser mới là điểm kiểm tra đầu vào.

### 4.4. Value object: khi có bất biến và hành vi cần gom lại

Một `Money` có `add`, kiểm tra tiền tệ và phương thức biểu diễn giá trị thực thi quy tắc bên cạnh dữ liệu. Với `DateRange`, có thể cần kiểm tra mốc thời gian, thao tác `contains`, `overlaps`. Trong những tình huống này, value object giúp **một khái niệm tự bảo vệ bất biến của nó**.

So sánh:

| Giải pháp | Bảo vệ được gì? | Hạn chế chính |
| --- | --- | --- |
| Tên `amountVnd` | Người đọc hiểu đơn vị khi nhìn biến. | Type checker vẫn thấy `number`. |
| `type AmountVnd = number` | Làm chữ ký dễ đọc. | Không ngăn truyền một `number` sai ngữ nghĩa. |
| Branded type `AmountVnd` | Phân biệt vai trò ở compile time. | Cần parser/validation ở runtime; không mang hành vi. |
| `Money` value object | Có thể gom bất biến, đơn vị và phép toán. | Thêm API, chi phí chuyển đổi, serialization và quản lý phiên bản. |

**Chọn mức đủ dùng để giảm rủi ro thực tế.** Không phải cứ thấy `string` là tạo class; cũng không phải cứ có brand là đã giải quyết mọi rủi ro nghiệp vụ.

## 5. Bất biến nghiệp vụ khác với định dạng dữ liệu

Một kiểu riêng có thể bảo vệ **định dạng** hoặc **ngữ nghĩa**; hai mục tiêu này không giống nhau.

### 5.1. Định dạng không đồng nghĩa hợp lệ về nghiệp vụ

Một chuỗi nhìn giống địa chỉ email không bảo đảm hộp thư tồn tại hay người dùng sở hữu nó. Một `CustomerId` đúng regex cũng không bảo đảm khách hàng đang tồn tại trong database. `OrderStatus = "paid"` chỉ là giá trị hợp lệ về loại trạng thái, không bảo đảm đơn đã được thanh toán thành công.

Do đó cần phân biệt:

- **Kiểu và parser:** bảo vệ hình dạng dữ liệu, miền giá trị, đơn vị và những bất biến có thể kiểm tra tại chỗ.
- **Domain service/repository:** xác nhận thực thể tồn tại, quyền sử dụng, chính sách hiện hành và những điều phụ thuộc trạng thái bên ngoài.
- **Workflow/transaction:** kiểm soát các chuyển trạng thái, thay đổi dữ liệu đồng thời và tác dụng phụ.

Không nhồi mọi truy vấn database vào constructor value object. Một value object như `Money` nên có ý nghĩa giá trị ổn định ngay cả khi không có kết nối mạng.

### 5.2. Hai khái niệm dùng chung đơn vị vẫn có bất biến khác nhau

Ví dụ `ProductQuantity` và `InventoryQuantity` đều là số nguyên:

- Số lượng mua một dòng hàng thường phải **lớn hơn 0**.
- Tồn kho có thể **bằng 0**.
- Khi trả hàng hoặc điều chỉnh kho, một **delta** âm có thể hợp lệ.

Nếu tạo một kiểu `PositiveNumber` và dùng cho tất cả, nó sẽ cấm nhầm tồn kho bằng 0; nếu dùng `number` cho tất cả, nhiều nơi có thể quên kiểm tra. Tên và bất biến cần phản ánh **vai trò thực** của dữ liệu, không gom những miền có vẻ giống nhau vì cùng là số.

```ts
function parseOrderQuantity(raw: number): number {
  if (!Number.isSafeInteger(raw) || raw <= 0) {
    throw new RangeError("Order quantity must be a positive integer");
  }
  return raw;
}

function parseStockQuantity(raw: number): number {
  if (!Number.isSafeInteger(raw) || raw < 0) {
    throw new RangeError("Stock quantity cannot be negative");
  }
  return raw;
}
```

Hai hàm trên có chủ đích **trả `number`** sau khi validate. Nếu bất biến đã được kiểm soát tại ranh giới gần như duy nhất, đây có thể là giải pháp đơn giản phù hợp. Nếu những giá trị tiếp tục đi qua nhiều tầng và liên tục bị nhầm, có thể nâng chúng thành hai type riêng trong bước refactoring tiếp theo.

### 5.3. Thời gian có ranh giới cần diễn đạt

```ts
function filterOrders(from: Date, to: Date) {
  // Bao gồm from, loại trừ to hay bao gồm cả hai?
}
```

Khi khoảng ngày xuất hiện ở nhiều API, một `DateRange` có thể bảo vệ `from <= to` và diễn đạt rõ cách tính **inclusive/exclusive**. Nhưng phải xác định múi giờ, ngày theo lịch hay thời điểm tuyệt đối, và xử lý chuyển giờ ở địa phương. Việc chỉ bọc hai `Date` trong một class không tự giải quyết các quy tắc thời gian này.

## 6. Dấu hiệu mạnh cho thấy đã đến lúc tạo kiểu nghiệp vụ

Sau khi đọc caller và lịch sử thay đổi, những bằng chứng sau thường đáng chú ý:

| Bằng chứng | Nguy cơ | Hướng thử |
| --- | --- | --- |
| Nhiều nơi kiểm tra cùng một regex hoặc điều kiện số | Quy tắc bị sửa lệch và code bị lặp | Parser/factory chung; value object nếu có thêm hành vi. |
| Cùng nhóm trường `amount` + `currency` phải đi cùng nhau | Thiếu đơn vị hoặc cộng sai loại tiền | `Money` hoặc kiểu kết hợp có kiểm tra. |
| Lỗi từng xảy ra do đảo `customerId`/`orderId` | Hai `string` không phân biệt vai trò | Branded IDs, type wrapper hoặc đối tượng tham số có tên. |
| Nhiều `if (status === "...")` phân tán | Trạng thái thiếu giới hạn, chuyển trạng thái không nhất quán | Union/enum trước; state machine/domain service nếu cần quy tắc chuyển. |
| Thay đổi một bất biến phải sửa ở nhiều nơi | Dạng *Shotgun Surgery* | Tập trung logic ở một khái niệm chủ sở hữu. |
| Một method nhận nhiều primitive có quan hệ | *Long Parameter List* và khả năng *Data Clumps* | Parameter Object/value object cho nhóm dữ liệu thật sự gắn kết. |

Vẫn cần tìm nguyên nhân thực tế. Lặp một biểu thức `age >= 18` có thể phản ánh **nhiều chính sách tuổi khác nhau**; gộp chúng vào một `Age` với một ngưỡng chung có thể tạo bug. **Không trích xuất cùng một kiểu chỉ vì điều kiện giống nhau về cú pháp**.

## 7. Khi nào giữ primitive là quyết định tốt?

Primitive có ưu điểm: dễ hiểu, ít lớp trung gian, truyền/ghi dữ liệu đơn giản và tương thích tốt với nhiều giao thức. Hãy cân nhắc giữ primitive nếu:

1. **Dữ liệu chỉ là chi tiết cục bộ.** `index`, `counter`, `elapsedMs` trong một hàm không thường cần object chỉ để giữ giá trị.
2. **Quy tắc đã rõ và nằm ở một điểm.** `pageSize` được xác thực tại API endpoint, rồi chỉ dùng cho phép cắt trang; thêm wrapper có thể không đem lại nhiều lợi ích.
3. **Ngữ nghĩa không ổn định hoặc đang thăm dò.** Tạo sớm `CustomerScore` với hàng loạt method khi chính sách chưa thống nhất có thể khóa hệ thống vào abstraction sai.
4. **Tính tương thích/chi phí chuyển đổi lớn hơn lợi ích.** Schema lưu trữ và API có thể vẫn nhận `string`/`number`, trong khi tầng domain dùng kiểu riêng có kiểm chứng.
5. **Code nằm ở vùng xử lý dữ liệu khối lượng lớn.** Việc cấp phát object cho mỗi giá trị có thể có chi phí thực. Quyết định nên dựa trên benchmark và yêu cầu xử lý, không suy đoán.

Đặt tên có đơn vị, đặt type alias dễ đọc, kiểm tra đầu vào và test các trường hợp biên thường là **bước cải thiện nhỏ đủ dùng**. Mức độ trừu tượng nên tăng tương ứng với rủi ro và hành vi nghiệp vụ, không phải theo sở thích dùng class.

### Ví dụ không cần value object

```ts
function clampPageSize(requested: number): number {
  if (!Number.isFinite(requested)) return 20;
  return Math.max(1, Math.min(100, Math.trunc(requested)));
}
```

Trong một endpoint phân trang, quy tắc trên có thể dễ hiểu và đủ test. Nếu chính sách kích thước trang trở thành contract dùng chung cho nhiều service, hoặc `requested` luôn được truyền cùng các giá trị khác, khi ấy mới đánh giá thêm một type hoặc options object.

## 8. Refactoring tăng dần: từ primitive sang kiểu riêng

Việc thay ngay mọi `number` hoặc `string` trong một hệ thống lớn có thể phá API, dữ liệu lưu trữ hoặc code client. Nên chọn một ranh giới hẹp và đo hiệu quả.

```mermaid
flowchart TD
    A["Quan sát primitive dễ nhầm hoặc bất biến lặp lại"] --> B["Tìm caller, lỗi và quy tắc hiện hành"]
    B --> C{"Có rủi ro nghiệp vụ rõ?"}
    C -- "Chưa" --> D["Giữ primitive, đặt tên/test phù hợp"]
    C -- "Có" --> E["Chọn khái niệm và bất biến chính xác"]
    E --> F["Viết test và parser tại ranh giới"]
    F --> G["Giới thiệu type/value object nhỏ"]
    G --> H["Chuyển một luồng, so kết quả trước/sau"]
    H --> I{"Hành vi và hợp đồng được giữ?"}
    I -- "Không" --> J["Sửa trong phạm vi bước hoặc hoàn tác"]
    J --> E
    I -- "Có" --> K["Đánh giá lợi ích, chuyển thêm khi cần"]
```

### Bước 1 — Ghi vấn đề cụ thể

Ví dụ: “Có hai caller chuyển `shippingUsdCents` vào hàm cộng tiền VND; type checker không phát hiện”. Phát biểu này hữu ích hơn “có quá nhiều `number`”. Với `CustomerId`, ghi lỗi truyền nhầm hoặc sự lặp lại của validation ở các tầng.

### Bước 2 — Xác định hợp đồng trước và sau

Mô tả giá trị hợp lệ, trường hợp biên, hành vi lỗi, đơn vị, cách làm tròn và nơi nào chịu trách nhiệm validate. Với `Money`, xác định các phép toán trên hai tiền tệ có được phép hay phải bị từ chối. Tránh tự áp thêm luật “không bao giờ âm” nếu có nhu cầu refund.

### Bước 3 — Chọn thay đổi ít ảnh hưởng nhất

Có thể bắt đầu bằng **đổi tên chứa đơn vị** (`amount` → `amountVnd`), thêm parser ở ranh giới hoặc type alias/union. Nếu vẫn xuất hiện nhầm lẫn và nhiều bất biến, mới giới thiệu brand hoặc value object.

### Bước 4 — Duy trì ranh giới chuyển đổi rõ ràng

Một API/JSON thường chứa giá trị primitive. Chuyển từ raw payload sang domain type **một lần tại boundary** rồi dùng kiểu đó trong nghiệp vụ:

```ts
type RawMoney = {
  amountMinor: number;
  currency: string;
};

function parseMoney(raw: RawMoney): Money {
  if (raw.currency !== "VND" && raw.currency !== "USD") {
    throw new Error("Unsupported currency");
  }
  return Money.fromMinorUnits(raw.amountMinor, raw.currency);
}

function serializeMoney(value: Money): RawMoney {
  return {
    amountMinor: value.toMinorUnits(),
    currency: value.currency,
  };
}
```

Đây là ví dụ khi `raw` **đã được kiểm tra hình dạng bởi lớp nhận dữ liệu**. Nếu đầu vào đến trực tiếp từ JSON không đáng tin, parser phải nhận `unknown` và xác minh `raw` thật sự là object, `amountMinor` là `number`, `currency` là `string` trước khi gọi `parseMoney`. Không dùng ép kiểu TypeScript để giả vờ rằng dữ liệu ngoài đã hợp lệ.

### Bước 5 — Bảo toàn hành vi khi di chuyển phép toán

Trước và sau refactoring, test cần so sánh đúng đơn vị và công thức theo hợp đồng. Nếu việc thêm `Money` phát hiện một phép cộng sai tiền tệ có từ trước, đó là **bug fix cần test nghiệp vụ riêng**, không nên trình bày toàn bộ khác biệt là “chỉ refactoring”.

### Bước 6 — Đánh giá chi phí mới

Sau khi chuyển một use case, kiểm tra xem:

- Việc cộng tiền, kiểm tra đơn vị và xử lý lỗi có rõ hơn không?
- Các caller còn phải liên tục chuyển đổi qua lại `Money ↔ number` không?
- Có phát sinh nhiều wrapper chỉ chuyển tiếp, làm debug khó hơn không?
- Serialization, ORM, validation, tracing và chi phí hiệu năng có phù hợp không?
- Có nên giới hạn `Money` trong domain layer rồi trả primitive rõ schema cho API không?

Nếu một type riêng không làm giảm lỗi hoặc độ khó sử dụng, có thể dừng ở giải pháp đơn giản hơn.

## 9. Các sai lầm thường gặp khi xử lý Primitive Obsession

**Tạo một class cho mỗi `string`/`number`.** Nhiều wrapper không có bất biến hoặc hành vi khiến code trở nên rối. Type riêng nên diễn đạt một khái niệm thật, không chỉ thay vỏ cú pháp.

**Tin rằng type alias tạo an toàn danh nghĩa.** `type OrderId = string` vẫn nhận mọi chuỗi. Nếu cần phân biệt vai trò, dùng branded type/wrapper, parser và test phù hợp.

**Chỉ kiểm tra ở compile time.** Dữ liệu từ HTTP, hàng đợi, database hoặc JavaScript ngoài hệ thống không tự có brand hoặc instance class. Validate tại boundary và xử lý lỗi chuyển đổi rõ ràng.

**Gộp các khái niệm giống kiểu nhưng khác bất biến.** `Money` có thể âm trong bút toán; `ProductPrice` thường không. `StockQuantity` có thể bằng 0; `OrderQuantity` thường phải lớn hơn 0.

**Đặt quy tắc phụ thuộc hệ thống bên ngoài vào value object.** Kiểm tra `CustomerId` đúng định dạng là việc cục bộ; kiểm tra khách hàng tồn tại, tài khoản bị khóa hay còn quyền mua cần repository/domain service.

**Đổi phép tính khi bọc kiểu.** Thay số thập phân bằng số nguyên minor units có thể đúng hướng nhưng ảnh hưởng làm tròn và API. Cần mô tả hợp đồng mới rõ ràng, migration dữ liệu và test; không gọi đó là rename/refactor thuần túy khi kết quả thay đổi.

**Bỏ qua ranh giới serialize/deserialize.** JSON không giữ prototype class. `JSON.parse` trả object thuần, không tự có method `Money.add`; phải dựng lại qua factory/parser.

**Quên giới hạn biểu diễn số.** `Number.isSafeInteger` kiểm tra từng đầu vào nhưng phép cộng hoặc nhân vẫn có thể vượt miền an toàn. Các phép toán phải kiểm tra kết quả; hệ thống cần độ chính xác lớn có thể dùng `bigint` hoặc thư viện decimal theo yêu cầu.

**Dùng một kiểu riêng như “túi dữ liệu”.** Một `BusinessContext` chứa user, order, price, locale và flags không biến tất cả thành cùng một khái niệm. Nó có thể làm che phụ thuộc và tạo smell mới.

## 10. Bài tập thực hành

Xét API đặt vé:

```ts
function reserveTickets(
  eventId: string,
  userId: string,
  quantity: number,
  unitPrice: number,
  currency: string,
  expiresAt: string
): Promise<string> {
  // ...
}
```

**Câu hỏi 1:** Những giá trị nào có nguy cơ bị dùng sai dù TypeScript cho biên dịch? Không dựa vào số lượng sáu tham số để kết luận.

**Câu hỏi 2:** Chọn **hai cải thiện nhỏ** đáng ưu tiên nhất khi có báo cáo lỗi truyền nhầm `eventId` và `userId`, đồng thời hệ thống sắp hỗ trợ thanh toán bằng USD.

**Câu hỏi 3:** `quantity` luôn phải lớn hơn 0; thời điểm `expiresAt` phải sau hiện tại tại lúc tạo reservation. Có nên đặt cả hai quy tắc vào cùng một generic `PositiveValue` hay một class chứa mọi thứ?

**Câu hỏi 4:** Nếu `expiresAt` là chuỗi ISO 8601 nhưng có nhiều cách diễn giải múi giờ, việc chỉ tạo `type Expiry = string` có giải quyết được vấn đề không?

### Gợi ý giải

`eventId`/`userId` đều là `string` nên có thể đảo vị trí; `unitPrice` không rõ đơn vị; `currency` có thể chứa giá trị không hỗ trợ; `quantity` có thể âm/không nguyên; `expiresAt` có thể thiếu timezone hoặc bị hiểu theo múi giờ địa phương.

Hai cải thiện có bằng chứng rõ là: **(1)** phân biệt `EventId` và `UserId` bằng parser + branded type hoặc ID wrapper; **(2)** tạo ranh giới tiền tệ tường minh như `Money` cho giá vé và quy ước minor units, kiểm tra currency. Cả hai phải đi kèm test, đối chiếu contract và cập nhật caller trong phạm vi kiểm soát.

`quantity > 0` là bất biến của số lượng vé; `expiresAt` phụ thuộc thời điểm hiện tại và chính sách đặt chỗ. Có thể dùng `TicketQuantity` để bảo vệ số lượng, nhưng kiểm tra reservation còn hiệu lực cần xét **đồng hồ**, trạng thái hệ thống và thời điểm thực hiện. Một generic `PositiveValue` không thể diễn đạt đúng hết các quy tắc khác nhau.

Alias `Expiry = string` không kiểm tra định dạng, múi giờ hay quan hệ thời gian. Có thể parse thành thời điểm tuyệt đối rõ nghĩa, validate dữ liệu ở boundary và dùng clock được tiêm vào service để test. Thay đổi cách diễn giải ngày hết hạn có thể làm thay đổi hành vi nghiệp vụ, nên phải phân loại và kiểm chứng riêng.

### Bảng kiểm tra các trường hợp biên

| Giá trị đầu vào | Điều cần xác nhận |
| --- | --- |
| `quantity = 0`, `-1`, `1.5` | Bị từ chối nếu hợp đồng yêu cầu số nguyên dương. |
| `unitPrice = -100` | Có phải giá vé âm là bất hợp lệ, khác với bút toán hoàn tiền? |
| `currency = "US"` | Bị từ chối hoặc được chuẩn hóa theo đặc tả đã có; không tự đoán. |
| ID sự kiện đưa vào vị trí user ID | Type checker hoặc parser có phát hiện không? |
| `expiresAt` không chứa múi giờ | Parser và hợp đồng xử lý rõ, không phụ thuộc timezone ngầm. |
| Tiền VND cộng tiền USD | Bị chặn nếu chưa qua bước quy đổi được phê duyệt. |

## 11. Checklist để đưa ra quyết định

Trước khi tạo một kiểu nghiệp vụ mới hoặc giữ nguyên primitive, hãy tự hỏi:

1. **Dữ liệu biểu diễn khái niệm nghiệp vụ nào?** Khái niệm đó có tên và trách nhiệm rõ không?
2. **Có bất biến ổn định nào cần bảo vệ?** Quy tắc định dạng, miền giá trị, đơn vị, quan hệ với dữ liệu khác?
3. **Có bằng chứng rủi ro thực tế không?** Lỗi truyền nhầm, kiểm tra lặp, thay đổi nhiều nơi, khó test?
4. **Bất biến thuộc giá trị hay thuộc hệ thống?** Điều gì kiểm tra tại chỗ, điều gì cần repository, clock hoặc transaction?
5. **Mức trừu tượng nhỏ nhất có ích là gì?** Tên biến, type alias, union, brand, parser, options object hay value object?
6. **Kiểu mới có làm rõ caller và giảm phụ thuộc không?** Hay chỉ thêm lớp trung gian?
7. **Có chỗ nào cần chuyển đổi dữ liệu ngoài không?** JSON, database, API, ORM, message queue?
8. **Phép toán và xử lý lỗi có được bảo toàn không?** Đơn vị, làm tròn, biên, overflow, âm/dương và đối tượng không đổi?
9. **Có chi phí tương thích, vận hành hoặc hiệu năng cần đo không?** Có thể di chuyển từng luồng và rollback không?
10. **Có điều kiện dừng rõ không?** Dừng khi type mới đã giải quyết một rủi ro có căn cứ, không mở rộng chỉ vì thích dùng class.

**Ghi nhớ:** Primitive là công cụ cần thiết; *Primitive Obsession* xuất hiện khi một **ý nghĩa nghiệp vụ quan trọng bị mất trong những `string`, `number` và `boolean` không đủ bảo vệ**. Hãy chọn kiểu riêng khi nó giúp diễn đạt bất biến, hành vi và quan hệ dữ liệu có giá trị thực; giữ dữ liệu đơn giản khi tên, validation và test đã đủ. Quyết định đúng được chứng minh bằng **ngữ cảnh, hành vi được bảo toàn và chi phí bảo trì giảm xuống**, không bằng số lượng class tạo ra.
