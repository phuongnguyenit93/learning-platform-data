# Nhận diện ám ảnh kiểu nguyên thủy (Primitive Obsession)

**Primitive Obsession** (ám ảnh kiểu nguyên thủy) là một *code smell* xuất hiện khi mã dùng quá nhiều kiểu dữ liệu cơ bản như `string`, `number`, `boolean` hoặc các cấu trúc thô để biểu diễn những khái niệm miền nghiệp vụ **đã có ý nghĩa, quy tắc và hành vi riêng**. Lúc đó, phần mềm dễ phải ghi nhớ bằng quy ước rằng một `number` là tiền theo đồng hay xu, một `string` là mã tiền tệ hay mã khách hàng, hoặc một nhóm ba tham số phải luôn đi cùng nhau.

Vấn đề không nằm ở bản thân `string` hay `number`. Chúng là công cụ bình thường và cần thiết. Mùi mã xuất hiện khi **người sử dụng phải tự nhớ hoặc lặp lại tri thức nghiệp vụ** mà kiểu dữ liệu không thể biểu đạt hay bảo vệ. Một số rủi ro thường gặp là truyền nhầm giá trị cùng kiểu, tạo trạng thái vô nghĩa, kiểm tra dữ liệu không nhất quán và phải sửa hàng loạt nơi khi quy tắc đổi.

Bài học thuộc chương **Ám ảnh kiểu nguyên thủy** trong học phần Code Smell. Đây là một trong những dấu hiệu cần nhận diện cùng Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để cải thiện trách nhiệm và khả năng bảo trì. Cần đánh giá bằng ngữ cảnh, lỗi thật, cách dùng dữ liệu và test; **không chuyển mọi primitive thành class một cách máy móc**.

Sau bài này, bạn có thể giải thích dấu hiệu Primitive Obsession, phân biệt nó với việc dùng kiểu cơ bản hợp lý, tìm dữ liệu đang thiếu ngữ nghĩa, thử một hướng refactoring và kiểm chứng xem cấu trúc mới có làm hệ thống rõ ràng, an toàn và dễ bảo trì hơn không.

## 1. Kiểu nguyên thủy chưa nói đủ ý nghĩa nghiệp vụ

Xét chữ ký:

```ts
function calculateTotal(
  subtotal: number,
  discount: number,
  shipping: number,
  currency: string
): number;
```

Đọc riêng chữ ký này, người gọi chưa biết:

- Ba số là tiền theo đơn vị chính hay đơn vị nhỏ nhất (VND theo đồng, USD theo cent)?
- Chúng có thể âm, là số thực, `NaN` hoặc vượt miền số nguyên an toàn không?
- Giá trị trả về thuộc loại tiền tệ nào? Caller có được phép cộng kết quả với giá trị tiền tệ khác không?
- `discount` có được lớn hơn `subtotal`? Ai xác nhận điều kiện này?
- `currency` chấp nhận bất kỳ chuỗi nào hay chỉ một tập mã được hỗ trợ?

Nếu các câu trả lời chỉ tồn tại trong comment, tài liệu hoặc những lệnh `if` lặp ở nhiều caller, kiểu dữ liệu đã truyền tải quá ít về hợp đồng nghiệp vụ. Lập trình viên có thể vô tình gọi `calculateTotal(subtotal, shipping, discount, currency)`: chương trình vẫn biên dịch vì cả hai tham số đều là `number`, nhưng nghĩa của chúng bị đảo.

So sánh một số kiểu với ý nghĩa mà chúng có thể đang che giấu:

| Biểu diễn đơn giản | Ý nghĩa cần xác minh | Dấu hiệu đáng điều tra |
| --- | --- | --- |
| `amount: number` | Tiền, điểm thưởng, khối lượng hay phần trăm? | Phải nhớ đơn vị và giới hạn ở nhiều nơi |
| `currency: string` | Mã tiền tệ được phép | Kiểm tra tập mã ở mỗi dịch vụ, truyền sai vẫn biên dịch |
| `status: string` | Trạng thái có tập giá trị và chuyển trạng thái hợp lệ | Nhiều magic string, điều kiện đổi trạng thái phân tán |
| `email: string` | Địa chỉ email đã chuẩn hóa/xác minh? | Cùng một quy tắc xác thực lặp ở nhiều caller |
| `start: number`, `end: number` | Khoảng thời gian với điều kiện `start <= end` | Hàm nào cũng kiểm tra và dễ đảo thứ tự |
| `customerId: string`, `orderId: string` | Hai định danh khác miền | Dễ truyền nhầm hai chuỗi có cùng kiểu |
| `enabled: boolean` | Lựa chọn nghiệp vụ hoặc nhiều chế độ? | `submit(order, true, false)` khó đọc ở điểm gọi |

**Không phải mọi dòng trong bảng đều phải tạo class.** Ví dụ, `status` với vài trạng thái cố định có thể dùng union type; một cặp `start`/`end` chỉ xuất hiện trong một phép tính đơn giản có thể giữ nguyên. Việc đóng gói chỉ có ích khi giúp giảm hiểu nhầm, đặt quy tắc tại đúng nơi sở hữu hoặc tạo một biên kiểm chứng thật sự.

## 2. Nhận diện dấu hiệu từ mã và lịch sử thay đổi

Một đoạn mã có thể mang nhiều dấu hiệu cùng lúc. Primitive Obsession thường dễ thấy qua các hình thái sau:

1. **Đoàn tham số cùng kiểu:** hàng loạt `string`/`number` đi qua nhiều lớp, trong khi mỗi giá trị mang nghĩa khác nhau. Sai vị trí vẫn qua kiểm tra kiểu.
2. **Nhóm dữ liệu luôn đi cùng nhau:** `amount` và `currency`, hoặc `startAt` và `endAt` được truyền cùng nhau xuyên nhiều hàm, nhưng không có chủ thể bảo vệ sự nhất quán. Đó cũng có thể là *Data Clumps*.
3. **Kiểm tra lặp lại:** nhiều nơi tự xác minh `amount >= 0`, currency hợp lệ hoặc `startAt <= endAt`. Có thể đồng thời là *Duplicate Code*.
4. **Magic values:** những giá trị như `"PENDING"`, `"PAID"`, `0`, `1` hoặc chuỗi tự do đại diện cho trạng thái/chế độ nhưng không có tên và hợp đồng rõ.
5. **Hành vi đi theo primitive:** mỗi khi xử lý tiền đều phải chuyển đơn vị, làm tròn, kiểm tra currency và cộng trừ. Logic liên quan đến cùng một khái niệm bị đặt ở nhiều nơi.
6. **Chú thích chỉ để giải mã tham số:** “`x` là số cent”, “`t` là UTC milliseconds”. Một tên có đơn vị hoặc kiểu có ý nghĩa có thể giúp hơn một chú thích dễ cũ.
7. **Lỗi xuất hiện ở ranh giới tích hợp:** API A gửi mili-giây, API B nhận giây; hai định danh cùng là chuỗi; giá trị đo lường thiếu đơn vị khiến dữ liệu sai vẫn lọt qua.

Hãy phân biệt **quan sát** với **kết luận**:

| Điều quan sát được | Giả thuyết cần kiểm chứng | Bằng chứng hữu ích |
| --- | --- | --- |
| Ba tham số `number` thường truyền cùng nhau | Giá trị có nguy cơ bị đảo hoặc sai đơn vị | Call sites, bug report, ví dụ dữ liệu thực |
| Cùng logic kiểm tra tiền xuất hiện ở nhiều module | Quy tắc bị sao chép và có thể lệch | Tìm các biến thể điều kiện, test hiện có |
| Nhiều `if (status === "...")` | Quy tắc trạng thái phân tán | Hợp đồng chuyển trạng thái, lịch sử thay đổi |
| Các API dùng tên `amount` nhưng đơn vị khác nhau | Dễ có lỗi chuyển đổi/serialization | Schema, tài liệu tích hợp, kiểm thử ranh giới |
| Thay quy định tiền tệ phải sửa nhiều nơi | Có thể là Shotgun Surgery | Diff qua các lần sửa chính sách |

Không thể chẩn đoán chỉ bằng số lượng primitive trong lớp. Cùng một `number` có thể là lựa chọn tự nhiên cho tọa độ, chỉ số hoặc vòng lặp thuần; một ứng dụng nhỏ có thể không cần hệ thống value object phức tạp. Câu hỏi chính là: **ý nghĩa nghiệp vụ đang bị che giấu đến mức làm tăng rủi ro hoặc chi phí thay đổi hay chưa?**

## 3. Ví dụ trước refactoring: số tiền bị tách khỏi đơn vị

Giả sử dịch vụ checkout tính số tiền cần thanh toán từ ba khoản: giá trị hàng hóa, số tiền giảm giá và phí vận chuyển. Để đơn giản, ví dụ chỉ hỗ trợ `VND` và `USD`, trong đó:

- Mọi khoản được biểu diễn bằng **số nguyên đơn vị tiền nhỏ nhất**: VND theo đồng, USD theo cent.
- Các khoản phải không âm và là số nguyên an toàn của JavaScript.
- Giảm giá không được lớn hơn tiền hàng.
- Tổng tiền bằng `subtotal - discount + shipping` và phải nằm trong miền số nguyên an toàn.
- Không có chuyển đổi ngoại tệ; ba khoản trong một quote phải thuộc cùng loại tiền.

Đây là **hợp đồng của ví dụ**, không thay thế quy tắc tiền tệ/thanh toán thực tế, nơi có thể cần Decimal, BigInt, xử lý thuế, tỷ giá và chính sách làm tròn.

Phiên bản đầu dùng toàn primitive:

```ts
type RawCheckoutQuote = {
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
  currency: string;
};

function calculatePayableMinorBefore(
  quote: RawCheckoutQuote
): number {
  if (quote.currency !== "VND" && quote.currency !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }

  for (const amount of [
    quote.subtotalMinor,
    quote.discountMinor,
    quote.shippingMinor,
  ]) {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_AMOUNT");
    }
  }
  if (quote.discountMinor > quote.subtotalMinor) {
    throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
  }

  const payableMinor =
    quote.subtotalMinor - quote.discountMinor + quote.shippingMinor;
  if (!Number.isSafeInteger(payableMinor)) {
    throw new Error("AMOUNT_OVERFLOW");
  }
  return payableMinor;
}

const total = calculatePayableMinorBefore({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
  currency: "VND",
});
// total === 390_000; kiểu trả về chỉ là number.
```

Trong ví dụ đơn lẻ, các tên `subtotalMinor`, `discountMinor` và `shippingMinor` đã cung cấp một phần ngữ nghĩa. Mã cũng có kiểm tra dữ liệu, nên chưa thể tuyên bố nó sai. Mùi mã rõ hơn khi **nhiều nơi khác** đều phải tự nhớ quy ước “Minor” và currency, rồi nhân bản các điều kiện tương tự cho refund, voucher hoặc billing.

Kiểu `number` không thể tự phân biệt một giá trị `1_000` VND với `1_000` cent USD. Truyền thiếu hoặc sai `currency` có thể tạo số tiền hợp lệ về mặt tính toán nhưng sai nghiệp vụ. Ngoài ra, kết quả `total` không còn thông tin về đơn vị; nếu caller ghép nó vào một yêu cầu thanh toán mà mặc định là USD thì hợp đồng đã bị hiểu nhầm.

Mục tiêu của refactoring được xem xét tiếp theo là **đặt đơn vị và bất biến cạnh số tiền**, để các phép toán có API rõ ràng và sự kiểm tra không bị phân tán. Không phải cứ thấy một phép cộng `number` là cần tạo `Money`.

## 4. Sau refactoring: đặt tiền và quy tắc chung vào value object

Một hướng xử lý là áp dụng **Replace Primitive with Object**, tạo *value object* mang cùng lúc số tiền và đơn vị tiền tệ, kiểm tra đầu vào tại nơi tạo và bảo vệ các phép toán. Vì ví dụ chỉ cho phép số tiền không âm, ta đặt tên lớp là `NonNegativeMoney` thay vì tuyên bố rằng *mọi* giá trị tiền tệ trong hệ thống đều phải không âm.

```ts
type Currency = "VND" | "USD";

class NonNegativeMoney {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    // Tránh thay đổi field tại runtime qua JavaScript thuần hoặc ép kiểu.
    Object.freeze(this);
  }

  static fromMinorUnits(
    minorUnits: number,
    currency: string
  ): NonNegativeMoney {
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    if (!Number.isSafeInteger(minorUnits) || minorUnits < 0) {
      throw new Error("INVALID_AMOUNT");
    }
    return new NonNegativeMoney(minorUnits, currency);
  }

  add(other: NonNegativeMoney): NonNegativeMoney {
    this.requireSameCurrency(other);
    const sum = this.minorUnits + other.minorUnits;
    if (!Number.isSafeInteger(sum)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    return NonNegativeMoney.fromMinorUnits(sum, this.currency);
  }

  subtract(other: NonNegativeMoney): NonNegativeMoney {
    this.requireSameCurrency(other);
    if (other.minorUnits > this.minorUnits) {
      throw new Error("NEGATIVE_RESULT");
    }
    return NonNegativeMoney.fromMinorUnits(
      this.minorUnits - other.minorUnits,
      this.currency
    );
  }

  private requireSameCurrency(other: NonNegativeMoney): void {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
  }
}
```

Điểm khác biệt nằm ở **ngữ nghĩa được đóng gói**:

- `minorUnits` và `currency` nằm trong cùng một giá trị; truyền một giá trị tiền không phải truyền riêng số và chuỗi đơn vị.
- Factory từ chối số âm, số không nguyên, `NaN`, `Infinity` và loại tiền chưa hỗ trợ.
- `add`, `subtract` không tự cộng trừ các giá trị khác currency và không tạo số âm/giá trị vượt miền an toàn.
- Kết quả phép tính là một `NonNegativeMoney` khác; các phép toán không sửa đối tượng nguồn.
- TypeScript đánh dấu thuộc tính `readonly`; `Object.freeze(this)` bổ sung bảo vệ ở runtime cho hai field primitive, nhưng không biến các cấu trúc lồng nhau tùy ý thành bất biến.

Một value object cho **quy tắc của bản thân số tiền**; các điều kiện liên quan chính sách checkout vẫn được giữ ở nơi điều phối nghiệp vụ:

```ts
type CheckoutQuote = {
  subtotal: NonNegativeMoney;
  discount: NonNegativeMoney;
  shipping: NonNegativeMoney;
};

function calculatePayableAfter(
  quote: CheckoutQuote
): NonNegativeMoney {
  // Một quote phải dùng cùng loại tiền cho tất cả khoản.
  if (
    quote.subtotal.currency !== quote.discount.currency ||
    quote.subtotal.currency !== quote.shipping.currency
  ) {
    throw new Error("CURRENCY_MISMATCH");
  }

  // Đây là chính sách của checkout, không phải quy tắc của mọi Money.
  if (quote.discount.minorUnits > quote.subtotal.minorUnits) {
    throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
  }

  return quote.subtotal.subtract(quote.discount).add(quote.shipping);
}

const quote: CheckoutQuote = {
  subtotal: NonNegativeMoney.fromMinorUnits(400_000, "VND"),
  discount: NonNegativeMoney.fromMinorUnits(40_000, "VND"),
  shipping: NonNegativeMoney.fromMinorUnits(30_000, "VND"),
};

const payable = calculatePayableAfter(quote);
console.log(payable.minorUnits); // 390000
console.log(payable.currency);   // "VND"
```

Một quy tắc có thể đặt ở hai nơi khác nhau tùy nhu cầu, nhưng nên **tránh để cả hai nơi cùng sở hữu nó**. `NonNegativeMoney.subtract` bảo vệ kết quả không âm trong mọi phép trừ tiền theo kiểu này. `calculatePayableAfter` biết lỗi “giảm giá quá tiền hàng” và dùng thông báo lỗi phù hợp với use case checkout. Nếu code trải rộng thêm nhiều chính sách giảm giá, một `DiscountPolicy` có thể thích hợp; ta chỉ tạo thêm khi có lý do thay đổi đủ rõ.

### Tích hợp dữ liệu cũ qua một ranh giới chuyển đổi

API, JSON hoặc database có thể vẫn lưu các field số nguyên và currency như trước. Không nhất thiết đổi ngay toàn bộ schema để tận dụng value object bên trong:

```ts
function parseCheckoutQuote(
  raw: RawCheckoutQuote
): CheckoutQuote {
  return {
    subtotal: NonNegativeMoney.fromMinorUnits(
      raw.subtotalMinor, raw.currency
    ),
    discount: NonNegativeMoney.fromMinorUnits(
      raw.discountMinor, raw.currency
    ),
    shipping: NonNegativeMoney.fromMinorUnits(
      raw.shippingMinor, raw.currency
    ),
  };
}

function calculatePayableMinorFromRaw(
  raw: RawCheckoutQuote
): number {
  return calculatePayableAfter(parseCheckoutQuote(raw)).minorUnits;
}
```

Nhờ adapter, caller cũ vẫn có thể nhận một `number` theo **đơn vị nhỏ nhất** như trước, còn logic nội bộ dùng `NonNegativeMoney`. Khi cần trả kết quả kèm đơn vị qua API, phải có quyết định hợp đồng rõ ràng; tự ý đổi kiểu JSON từ số sang object trong một refactoring có thể phá client.

Đoạn sau cho thấy sai khác từng khó nhận biết ở kiểu primitive:

```ts
const inVnd = NonNegativeMoney.fromMinorUnits(1_000, "VND");
const inUsd = NonNegativeMoney.fromMinorUnits(1_000, "USD");

// Trước đây, 1000 + 1000 vẫn là một phép cộng number hợp lệ.
// Sau refactoring, phép cộng khác tiền tệ bị từ chối:
// inVnd.add(inUsd) -> throw CURRENCY_MISMATCH
```

Đây là năng lực bảo vệ mới đối với tổ hợp dữ liệu **không thể biểu diễn đúng trong đầu vào RawCheckoutQuote**, vì đầu vào cũ chỉ có một field currency dùng chung. Với các đầu vào hợp lệ của hợp đồng cũ, ta vẫn phải đối chiếu để chắc chắn công thức, lỗi và kết quả không thay đổi.

## 5. Đánh giá đúng loại refactoring cho từng biểu hiện

Không nên áp dụng `NonNegativeMoney` cho mọi tình huống. Các kỹ thuật sau giải quyết những vấn đề khác nhau:

| Vấn đề thực tế | Kỹ thuật có thể phù hợp | Chú ý |
| --- | --- | --- |
| `number` có đơn vị, phép toán và invariant riêng | **Replace Primitive with Object** / value object | Giá trị âm, làm tròn, tiền tệ và overflow phải theo đúng nghiệp vụ |
| 3–5 tham số thường đi cùng nhau, dễ đảo thứ tự | **Introduce Parameter Object** | Cần xem nhóm dữ liệu có trách nhiệm và hành vi chung không |
| Một khối điều kiện lặp lại quanh primitive | **Extract Function** hoặc đưa hành vi vào value object | Không dồn một chính sách use case vào kiểu giá trị chung một cách vô lý |
| `status: string` chỉ được dùng trong một tập trạng thái | **Union type** / enum / kiểu giới hạn giá trị | Nếu có chuyển trạng thái phức tạp, cần owner bảo vệ vòng đời |
| `CustomerId` và `OrderId` đều là `string` | **Branded/nominal type** hoặc value object ID | Type branding thường chỉ bảo vệ lúc compile; vẫn cần kiểm tra input runtime |
| `sendEmail(user, true)` khó hiểu | **Named parameter/options object** hoặc phương thức đặt tên rõ | Không nhất thiết tạo class cho một boolean |
| Số nguyên chỉ là bộ đếm vòng lặp nội bộ | Giữ `number` | Tạo lớp `LoopCounter` thường không thêm giá trị |

**Value object** là đối tượng được nhận diện bởi *giá trị* và có thể đóng gói quy tắc; **entity** có *identity* và vòng đời riêng. Một `Money` thường được truyền như giá trị; `CustomerAccount` thường là entity. Không nên biến giá trị tiền thành entity có ID, repository và CRUD chỉ vì muốn tránh primitive.

### Một ví dụ khác: trạng thái bằng magic string

```ts
function canShip(status: string): boolean {
  return status === "PAID" || status === "PACKED";
}
```

Chữ ký nhận mọi chuỗi, dù domain có thể chỉ dùng ba trạng thái. Một bước nhẹ nhàng là giới hạn kiểu:

```ts
type OrderStatus = "PENDING" | "PAID" | "PACKED" | "CANCELLED";

function canShip(status: OrderStatus): boolean {
  return status === "PAID" || status === "PACKED";
}
```

Union type giúp phát hiện một số lỗi tại lúc biên dịch và cho phép công cụ gợi ý giá trị. Nó **không kiểm tra JSON không tin cậy tại runtime**; API vẫn cần parse và xác thực. Nếu quy tắc thực tế còn bao gồm các chuyển trạng thái hợp lệ, chính đối tượng quản lý đơn hàng hoặc state policy phải bảo vệ việc chuyển trạng thái; chỉ dùng union type chưa đủ.

## 6. Kiểm chứng trước/sau bằng characterization test

Một thay đổi được gọi là **refactoring** khi giữ nguyên hành vi có thể quan sát trong phạm vi hợp đồng đang được bảo vệ. Chuyển từ primitive sang value object có thể làm thay đổi chữ ký nội bộ hoặc thêm kiểm tra; vì vậy cần phân biệt rõ phần nào chỉ tổ chức lại mã và phần nào là quy tắc mới.

Ở ví dụ checkout, ta giữ nguyên hàm nhận `RawCheckoutQuote` và trả số nguyên đơn vị nhỏ nhất thông qua adapter. Cùng một tập ca thử nên chạy cho cả `calculatePayableMinorBefore` và `calculatePayableMinorFromRaw`.

Ví dụ Vitest sau minh họa kiểm tra cả đường thành công và lỗi:

```ts
import { describe, expect, it } from "vitest";

describe("checkout quote trước và sau refactoring", () => {
  const successfulCases: Array<{
    name: string;
    quote: RawCheckoutQuote;
    expectedMinor: number;
  }> = [
    {
      name: "mua hàng VND, có giảm giá và phí vận chuyển",
      quote: {
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
        currency: "VND",
      },
      expectedMinor: 390_000,
    },
    {
      name: "đơn hàng USD theo cent, không giảm giá",
      quote: {
        subtotalMinor: 1_250,
        discountMinor: 0,
        shippingMinor: 250,
        currency: "USD",
      },
      expectedMinor: 1_500,
    },
    {
      name: "giảm toàn bộ tiền hàng, vẫn thu phí giao",
      quote: {
        subtotalMinor: 50_000,
        discountMinor: 50_000,
        shippingMinor: 15_000,
        currency: "VND",
      },
      expectedMinor: 15_000,
    },
    {
      name: "tổng bằng không cũng hợp lệ",
      quote: {
        subtotalMinor: 0,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedMinor: 0,
    },
  ];

  for (const { name, quote, expectedMinor } of successfulCases) {
    it(name, () => {
      expect(calculatePayableMinorBefore(quote)).toBe(expectedMinor);
      expect(calculatePayableMinorFromRaw(quote)).toBe(expectedMinor);
    });
  }

  const rejectedCases: Array<{
    name: string;
    quote: RawCheckoutQuote;
    expectedError: string;
  }> = [
    {
      name: "currency chưa hỗ trợ",
      quote: {
        subtotalMinor: 10,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "EUR",
      },
      expectedError: "UNSUPPORTED_CURRENCY",
    },
    {
      name: "số tiền âm",
      quote: {
        subtotalMinor: -1,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedError: "INVALID_AMOUNT",
    },
    {
      name: "số tiền không nguyên",
      quote: {
        subtotalMinor: 10.5,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "USD",
      },
      expectedError: "INVALID_AMOUNT",
    },
    {
      name: "giảm giá quá tiền hàng",
      quote: {
        subtotalMinor: 100,
        discountMinor: 101,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedError: "DISCOUNT_EXCEEDS_SUBTOTAL",
    },
    {
      name: "tổng tiền bị overflow",
      quote: {
        subtotalMinor: Number.MAX_SAFE_INTEGER,
        discountMinor: 0,
        shippingMinor: 1,
        currency: "VND",
      },
      expectedError: "AMOUNT_OVERFLOW",
    },
  ];

  for (const { name, quote, expectedError } of rejectedCases) {
    it(name, () => {
      expect(() => calculatePayableMinorBefore(quote))
        .toThrow(expectedError);
      expect(() => calculatePayableMinorFromRaw(quote))
        .toThrow(expectedError);
    });
  }

  it("value object không được cộng lẫn tiền tệ", () => {
    const vnd = NonNegativeMoney.fromMinorUnits(1_000, "VND");
    const usd = NonNegativeMoney.fromMinorUnits(1_000, "USD");
    expect(() => vnd.add(usd)).toThrow("CURRENCY_MISMATCH");
    expect(vnd.minorUnits).toBe(1_000);
    expect(vnd.currency).toBe("VND");
  });

  it("không sửa giá trị đã tạo sau phép toán", () => {
    const a = NonNegativeMoney.fromMinorUnits(100, "USD");
    const b = NonNegativeMoney.fromMinorUnits(20, "USD");
    const result = a.subtract(b);
    expect(result.minorUnits).toBe(80);
    expect(a.minorUnits).toBe(100);
    expect(b.minorUnits).toBe(20);
  });
});
```

Các ca thử này có ích vì nêu **hành vi định lượng rõ ràng**, thay vì chỉ so sánh hai phiên bản với nhau rồi coi hai kết quả giống nhau là chắc chắn đúng. Kiểm thử cả lỗi giúp nhận ra trường hợp refactoring vô tình làm đổi thứ tự validation hay loại lỗi công khai.

Đối với hệ thống thật, có thể cần bổ sung dữ liệu bất thường như `NaN`, `Infinity`, giá trị tràn, số âm, tiền tệ chưa hỗ trợ; kiểm thử ranh giới serialize/deserialize, dữ liệu lịch sử và quá trình chuyển số tiền sang cổng thanh toán. Test trên **không chứng minh tương đương cho mọi trạng thái hay hệ tích hợp**, chỉ bảo vệ các kịch bản đang được lựa chọn. Không cần chạy chúng như một phần viết tài liệu; code được cung cấp để người học hiểu quy trình kiểm chứng.

### Hành vi thay đổi cần được tách thành yêu cầu riêng

Giả sử phiên bản cũ cho phép số âm để biểu diễn khoản hoàn tiền, hoặc làm tròn giá trị `10.5` xuống `10` trước khi gửi thanh toán. Dùng ngay `NonNegativeMoney` từ ví dụ mới sẽ **từ chối** những giá trị đó. Đây là thay đổi hành vi, dù tên class và code trông “chuẩn” hơn.

Tương tự, nếu chuẩn mới yêu cầu mọi khoản trong cùng quote phải có currency riêng và bỏ qua khác biệt khi cộng, thì chuyển sang kiểm tra `CURRENCY_MISMATCH` là quy tắc mới cần được thống nhất. Không âm thầm coi mọi điều kiện bổ sung là refactoring an toàn.

Khi phát hiện logic hiện tại trái kỳ vọng, ghi lại hành vi cũ bằng test, xác minh yêu cầu, rồi tách **sửa lỗi hoặc thay quy tắc** khỏi thay đổi cấu trúc. Điều này giúp đánh giá hậu quả của mỗi bước một cách độc lập.

## 7. Chọn ranh giới: giá trị, entity và lớp điều phối

Một sai lầm khác là chuyển mọi kiểm tra liên quan tới primitive vào một lớp duy nhất. Đặt quy tắc sai ranh giới có thể tạo ra **Large Class mới** hoặc làm phát sinh **Feature Envy** giữa các lớp.

| Quy tắc | Nơi phù hợp để cân nhắc | Lý do |
| --- | --- | --- |
| Số tiền trong miền giá trị hợp lệ, có đơn vị; cộng/trừ cùng currency | `NonNegativeMoney` (value object) | Thuộc bản thân giá trị tiền |
| Giảm giá không vượt tiền hàng | Checkout pricing/application policy | Phụ thuộc ý nghĩa của các khoản trong một giao dịch |
| Khách hàng có được sử dụng voucher không | Domain policy/service | Có thể cần trạng thái khách hàng, thời hạn và chiến dịch |
| Mã khách hàng có được truy cập tài khoản khác không | Authorization boundary | Phụ thuộc người gọi và quyền truy cập, không phải hình dạng `CustomerId` |
| Payload JSON có field bắt buộc đúng kiểu hay không | Input parser/validator | Dữ liệu bên ngoài không tự có kiểu TypeScript runtime |
| Cập nhật số dư giữa các request có nhất quán không | Transaction/database/application service | Value object tự nó không giải quyết tranh chấp ghi dữ liệu |

Đường dữ liệu gợi ý:

```text
HTTP / message / database record
        │
        ▼
Parse & validate input shape
        │
        ▼
Tạo value objects từ raw primitives
        │
        ▼
Domain / application policy
  ├─ kết hợp các giá trị có nghĩa
  └─ áp dụng quy tắc use case
        │
        ▼
Serialize output / lưu trữ / gửi provider
```

Giá trị nguyên thủy vẫn xuất hiện ở **ranh giới hệ thống**: JSON, SQL, giao thức mạng và nhiều SDK thường trao đổi số hoặc chuỗi. Mục tiêu của refactoring là đặt bước chuyển đổi tại những nơi dễ kiểm soát, không phải xóa hoàn toàn các kiểu nguyên thủy khỏi codebase.

Đối với giá trị tiền, quyết định đơn vị nhỏ nhất cũng có giới hạn: `number` của JavaScript chỉ biểu diễn chính xác các số nguyên trong miền an toàn. Nếu nghiệp vụ có tổng rất lớn hoặc quy định làm tròn thập phân phức tạp, cần chọn kiểu biểu diễn phù hợp hơn. Lớp value object **không sửa được** giới hạn của biểu diễn số đang dùng.

## 8. Khi nào chưa nên refactor?

**Cảnh báo lớn nhất khi học Primitive Obsession là tạo quá nhiều kiểu chỉ vì chúng nghe có vẻ “hướng đối tượng”.** Cần cân nhắc những trường hợp sau:

- **Dữ liệu ngắn hạn và hiển nhiên:** `const count = items.length` hoặc `for (let index = 0; ... )` có phạm vi nhỏ, không có invariant miền nghiệp vụ đặc biệt.
- **DTO chỉ chuyển dữ liệu:** một API response gồm `priceMinor` và `currency` có thể cần dùng primitive để giữ hợp đồng JSON. Có thể chuyển thành value object sau bước parse nội bộ, nhưng không nhất thiết công khai class ra network.
- **Logic chỉ xuất hiện một nơi:** nếu một nhóm field nhỏ được đọc ở một hàm rõ ràng và gần như không thay đổi, tạo lớp mới có thể khiến người đọc phải nhảy file mà chưa có lợi ích.
- **Yêu cầu hiệu năng thực tế:** trong vòng xử lý dữ liệu khối lượng rất lớn, phân bổ nhiều object có thể tạo chi phí đo được. Có thể giữ biểu diễn mảng/primitive ở phần tính toán chuyên dụng và kiểm tra ranh giới bằng API có nghĩa.
- **Quy tắc chưa đủ rõ:** nếu chưa xác minh liệu số dư có được âm, khoảng thời gian có bao gồm mốc kết thúc, hay mã định danh có phân biệt chữ hoa/chữ thường, một value object với invariant sai sẽ gom và nhân rộng hiểu nhầm.
- **Kiểu mới chỉ đổi tên nhưng không bảo vệ gì:** `class CustomerName { value: string }` với setter tùy ý chưa chắc tạo lợi ích hơn một type alias hoặc branded type.

Tránh cả hai cực đoan: để mọi ý nghĩa ẩn trong primitive và thêm một lớp cho từng chuỗi. Mức trừu tượng vừa đủ là mức khiến **ý định ở điểm gọi rõ hơn** và **quy tắc thay đổi có một nơi chịu trách nhiệm**.

## 9. Quy trình điều tra và ưu tiên refactoring

Có thể dùng trình tự sau trong code review hoặc khi xử lý bug:

1. **Xác định khái niệm miền nghiệp vụ.** Những `string`/`number` nào có tên, đơn vị, giới hạn hoặc hành vi đặc biệt? Hỏi người sở hữu nghiệp vụ về các điều kiện còn mơ hồ.
2. **Tìm các điểm sử dụng.** Có bao nhiêu caller tạo, kiểm tra, cộng trừ, đổi đơn vị, serialize hoặc lưu giá trị? Có nơi nào dùng cách làm khác nhau không?
3. **Nhận diện lỗi và chi phí bảo trì.** Tìm lỗi nhầm đơn vị, nhầm tham số, đổi chính sách phải sửa nhiều file, hoặc test lập lại cùng invariant. Không dựa riêng vào số lượng `number`.
4. **Ghi hợp đồng hiện tại bằng ví dụ và test.** Xác nhận dữ liệu hợp lệ/bất hợp lệ, giá trị biên, kiểu lỗi và hành vi API. Đặc biệt kiểm tra dữ liệu lịch sử và các caller ngoài module.
5. **Chọn kỹ thuật ít nhất đủ dùng.** Rename đơn vị, dùng union type, parameter object, branded type hoặc value object. Tạo object khi có lợi ích thực tế về invariant/hành vi, không mặc định.
6. **Di chuyển ở ranh giới ổn định.** Parse từ primitive một lần, thao tác bằng kiểu có ý nghĩa trong domain, serialize khi ra bên ngoài. Đừng vội thay public API, schema hay event contract cùng lúc.
7. **Đối chiếu hành vi và loại bỏ code lặp đã thay thế.** So sánh test trước/sau, kiểm tra caller, lỗi, ranh giới tiền tệ và phương thức chuyển đổi. Tránh duy trì hai nguồn quy tắc.
8. **Đánh giá lại sau khi sửa.** Người dùng mã có thể truyền nhầm giá trị không? Khi quy tắc đổi, cần sửa bao nhiêu nơi? Test có đơn giản hơn và quy tắc có dễ tìm hơn không?

Nếu dự án có nhiều chỗ dùng tiền, có thể refactor **một đường dữ liệu** trước để quan sát tác động, thay vì đổi toàn bộ codebase trong một thay đổi lớn. Nên giữ một adapter có thời hạn khi cần tương thích, và xóa các đường cũ khi mọi caller đã chuyển xong để tránh kiểm tra bị nhân đôi.

### Dùng chỉ số như tín hiệu, không như phán quyết

| Tín hiệu đo được | Có thể giúp nhận ra | Không chứng minh được |
| --- | --- | --- |
| Số lần lặp điều kiện kiểm tra currency hoặc amount | Logic bị phân tán | Mọi bản sao đều giống nghĩa nghiệp vụ |
| Số tham số cùng kiểu trong public method | Rủi ro truyền nhầm | Tất cả cần gộp thành một class |
| Tần suất sửa nhiều module khi thay chính sách tiền | Coupling hoặc Shotgun Surgery | Nguyên nhân chắc chắn do primitive |
| Bug report về sai đơn vị/tham số | Bằng chứng thực tế về rủi ro | Một value object duy nhất sẽ sửa hết lỗi |
| Khả năng viết unit test không cần I/O | Quy tắc có thể được cô lập | Mọi domain đều cần tạo entity hoặc class riêng |

Thậm chí một function 5 dòng cũng có thể chứa Primitive Obsession nếu dùng nhầm đơn vị gây hậu quả nghiêm trọng; một class 500 dòng có thể không liên quan vấn đề này. Chỉ số hỗ trợ điều tra trong ngữ cảnh, không phải công thức tự động kết luận code smell.

## 10. Tự luyện nhận diện

**Tình huống A — nhầm hai định danh.** Một controller gọi `cancelOrder(customerId, orderId)`, cả hai đều là `string`. Trong log có lần tham số bị đảo vì tên đều là `id`. Bạn sẽ cân nhắc thay đổi gì?

Gợi ý: đặt tên tham số rõ hơn; dùng branded type `CustomerId`/`OrderId` hoặc value object định danh nếu chúng có nhiều quy tắc/được truyền rộng. Kiểm tra validate ID từ JSON ở runtime vì branding TypeScript không tự xác thực chuỗi.

**Tình huống B — thời gian lẫn đơn vị.** Một provider trả `expiresAtSeconds`, còn hệ thống dùng `nowMs`. Code so sánh trực tiếp và lỗi chỉ xảy ra với một số sự kiện. Có nên tạo lớp `Time` ngay không?

Gợi ý: trước tiên xác nhận đơn vị và phép chuyển đổi ở ranh giới, đặt tên rõ và có test giá trị cụ thể. Nếu hệ thống liên tục đổi giây/mili-giây ở nhiều nơi, type có đơn vị hoặc API thời gian rõ nghĩa có thể giúp giảm sai sót. Chưa đủ bằng chứng để bắt buộc thêm class.

**Tình huống C — khoản tiền âm.** Hệ thống dùng giá trị âm để hạch toán hoàn tiền. Đồng đội đề xuất thay mọi `amount: number` bằng `NonNegativeMoney` trong bài này. Điều gì sẽ sai?

Gợi ý: giá trị âm đang có ý nghĩa hợp lệ trong ledger; áp dụng invariant không âm toàn hệ thống có thể chặn nghiệp vụ. Cần phân loại miền giá trị, xác định `Money` có dấu hay kiểu `Debit`/`Credit` phù hợp trước khi refactor.

**Tình huống D — trạng thái đơn hàng.** Nhiều module kiểm tra `status === "PAID"`, `status === "PENDING"` và cho cập nhật tự do. Đổi thành union type đã đủ chưa?

Gợi ý: union giúp giới hạn giá trị ở compile time, còn quy tắc `PENDING → PAID`, không cho `CANCELLED → PAID` và đồng bộ khi lưu cần được bảo vệ trong entity/application service và database khi phù hợp.

**Tình huống E — lớp quá lớn do refactor.** Bạn gom email, số điện thoại, currency, trạng thái, tiền, điểm thưởng và ngày tháng vào lớp `DomainPrimitiveUtils`. Vì sao đây có thể là bước lùi?

Gợi ý: không có một trách nhiệm nghiệp vụ thống nhất. Khi mỗi nhóm quy tắc đổi, mọi team lại sửa cùng một lớp; tái tạo Large Class và làm tăng coupling. Nên tách theo khái niệm và invariant thực sự, chứ không theo nhãn chung “primitive”.

**Tình huống F — đầu vào không đáng tin cậy.** Một request JSON gửi `amountMinor: "200"` (chuỗi), nhưng code ép kiểu TypeScript để gọi `NonNegativeMoney.fromMinorUnits`. Liệu `readonly` hoặc private constructor có đủ an toàn?

Gợi ý: không. Cần parse và xác thực runtime. Factory của ví dụ dùng `Number.isSafeInteger` nên sẽ từ chối chuỗi khi thật sự được gọi; các ranh giới khác cũng cần kiểm soát dữ liệu theo loại thích hợp. Không dùng type assertion để bỏ qua kiểm tra.

## 11. Checklist khi đọc một đoạn mã có nhiều primitive

- Có thể **nói rõ ý nghĩa và đơn vị** của mỗi `string`, `number`, `boolean` ở điểm gọi không?
- Có kiểu cùng biểu diễn nhưng **khác miền giá trị** và có thể bị truyền nhầm không?
- Các giá trị có **đi cùng nhau** và cần giữ một bất biến chung không?
- Có validation, chuyển đơn vị, làm tròn hoặc phép toán được lặp ở nhiều caller không?
- Một quy tắc đổi có buộc sửa ở nhiều module hoặc gây bug thực tế không?
- Value object hoặc kiểu giới hạn có giúp giữ dữ liệu hợp lệ từ lúc tạo đến lúc dùng không?
- API, dữ liệu lưu trữ và các nhà cung cấp ngoài có cần adapter khi thay kiểu nội bộ không?
- Test đã bảo vệ hành vi hiện có, giá trị biên và đường lỗi chưa?
- Trừu tượng mới có đúng trách nhiệm và vừa đủ mức độ phức tạp không?

**Điều cần nhớ:** Primitive Obsession là dấu hiệu rằng **ý nghĩa nghiệp vụ đang bị đặt ngoài kiểu dữ liệu**, khiến chương trình dựa vào quy ước, chú thích và kiểm tra phân tán. Hãy bắt đầu bằng bằng chứng về hiểu nhầm hoặc khó bảo trì; sau đó chọn tên rõ hơn, kiểu giới hạn, parameter object hay value object theo đúng nhu cầu. Một refactoring tốt không cần triệt tiêu mọi primitive: nó giúp người đọc hiểu dữ liệu, bảo vệ quy tắc ở nơi phù hợp và giữ được hành vi đã xác nhận.
