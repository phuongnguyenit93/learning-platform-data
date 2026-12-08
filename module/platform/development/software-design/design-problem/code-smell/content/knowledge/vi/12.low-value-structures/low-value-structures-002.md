# Phân biệt thành phần nhỏ có trách nhiệm rõ với lớp tồn tại không cần thiết

Một lớp chỉ có mười dòng chưa chắc là *code smell*. Ngược lại, một lớp có hàng trăm dòng cũng không tự động cần tách thêm. Khi gặp một **cấu trúc ít giá trị** (*low-value structure*), điều cần đánh giá là: **nó có đang sở hữu một trách nhiệm rõ ràng, bảo vệ một quy tắc, thiết lập một ranh giới phụ thuộc hay hỗ trợ một nhu cầu thay đổi cụ thể không?**

Trong chương **Cấu trúc ít giá trị** của học phần Code Smell, ta tập nhận diện ranh giới thiết kế có ích và phân biệt chúng với lớp chỉ chuyển tiếp lời gọi, tên gọi dư thừa hoặc trừu tượng chưa có người dùng. Mối quan tâm xuyên suốt vẫn là khả năng bảo trì: các dấu hiệu như Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery cần được kiểm chứng bằng ngữ cảnh, test, lịch sử sửa đổi và mức độ lan truyền thay đổi; không có công thức “càng ít lớp càng tốt” hoặc “càng nhiều lớp càng sạch”.

Sau bài này, người học có thể:

- Giải thích vì sao **kích thước không đồng nghĩa với giá trị trách nhiệm**.
- Phân biệt một lớp nhỏ có bất biến/chính sách rõ với một lớp *Lazy Class* chỉ thêm tầng gọi.
- Kiểm tra một tầng trung gian có đang bảo vệ hợp đồng, che giấu hạ tầng, phối hợp I/O hoặc tạo điểm mở rộng có thật không.
- Chọn **Inline Class**, **Inline Function** hoặc giữ nguyên cấu trúc, đồng thời bảo toàn hành vi qua kiểm thử.
- Biết khi nào không nên xóa một adapter, facade hay wrapper nhỏ dù mã bên trong chỉ có một dòng.

## 1. “Lớp nhỏ” và “lớp ít giá trị” là hai nhận định khác nhau

Hai lớp dưới đây đều rất ngắn, nhưng sở hữu những trách nhiệm khác nhau:

```ts
// Lớp nhỏ nhưng có bất biến của miền nghiệp vụ.
class CustomerId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static parse(raw: string): CustomerId {
    const value = raw.trim();
    if (value.length === 0) {
      throw new Error("EMPTY_CUSTOMER_ID");
    }
    return new CustomerId(value);
  }
}

// Lớp chỉ chuyển nguyên lời gọi, chưa thể hiện quy tắc nào.
class CustomerIdForwarder {
  constructor(private readonly parser: typeof CustomerId) {}

  parse(raw: string): CustomerId {
    return this.parser.parse(raw);
  }
}
```

`CustomerId` ngắn nhưng có ý nghĩa: mã không thể tạo một instance hợp lệ qua factory nếu chuỗi rỗng sau khi `trim()`, và dữ liệu đã lưu trong object không bị đổi theo ý caller qua API công khai. Nó có thể giúp các use case cùng thống nhất cách tạo định danh. Còn `CustomerIdForwarder` hiện tại chỉ **đổi đường đi** từ `CustomerId.parse(raw)` thành `forwarder.parse(raw)` mà chưa cung cấp thêm bất biến hay hành vi.

Từ “hiện tại” là quan trọng: nếu forwarder được dùng để bảo vệ hợp đồng tương thích công khai, áp dụng kiểm tra quyền, ghi metrics hay che giấu một thư viện cụ thể, nó **có thể có trách nhiệm thật**. Không được kết luận chỉ từ một phương thức một dòng.

| Góc nhìn | Thành phần nhỏ có giá trị | Thành phần có nguy cơ ít giá trị |
| --- | --- | --- |
| **Trách nhiệm** | Có thể nói rõ bằng một câu nghiệp vụ hoặc kiến trúc | Mô tả chỉ là “gọi tiếp vào lớp X” |
| **Bất biến / chính sách** | Có quy tắc mà caller không được bỏ qua | Không kiểm tra, không chuyển đổi, không điều phối |
| **Phụ thuộc** | Cô lập một cơ chế bên ngoài hoặc giới hạn hiểu biết | Thêm một hop mà không giảm phụ thuộc cần biết |
| **Thay đổi** | Có lý do sửa riêng, được thể hiện qua lịch sử/yêu cầu | Luôn đổi theo lớp được bọc, API nhân bản 1:1 |
| **Kiểm thử** | Có test độc lập chứng minh hợp đồng cần giữ | Test chỉ xác nhận “gọi phương thức A thì gọi tiếp B” |
| **Lợi ích dài hạn** | Thu hẹp phạm vi thay đổi, bảo vệ tính nhất quán | Tạo thêm file, constructor, DI, tên và điểm phải lần theo |

Không cần đủ mọi tiêu chí ở cột trái mới giữ một lớp; một ranh giới API hoặc adapter ổn định cũng có thể đáng giá dù không chứa điều kiện nghiệp vụ. Bảng là **gợi ý điều tra**, không phải thang điểm tự động.

## 2. Những dấu hiệu cần xem xét trong codebase

Một cấu trúc có thể đáng nghi khi:

1. **Một wrapper chuyển tiếp tất cả phương thức** với cùng tên, cùng tham số và cùng kết quả, không làm gì khác.
2. **Hai lớp luôn phải sửa cùng nhau**: đổi chữ ký ở lớp dưới thì lớp trên phải sửa tương ứng, nhưng không có chủ sở hữu API riêng.
3. **Tên lớp mang tính tổ chức hơn là trách nhiệm** như `DataManager`, `GeneralHelper` hoặc `ServiceFacade` mà không thể giải thích hành vi cụ thể.
4. **Một abstraction có đúng một implementation và không có khác biệt dự kiến đã được xác nhận**; nó có thể đang được tạo chỉ cho trường hợp “biết đâu sau này cần”.
5. **Lớp từng hữu ích đã mất trách nhiệm** sau khi tái cấu trúc, chỉ còn vài lệnh forwarding và không có hợp đồng, quyền, metrics hoặc lifecycle cần giữ.
6. **Khi xem một use case phải nhảy qua nhiều lớp chuyển tiếp**, trong khi mọi lớp đều cần biết cách hoạt động của lớp sâu nhất.

Những dấu hiệu này có thể liên quan đến *Lazy Class*, *Middle Man*, *Speculative Generality* hoặc *Message Chains*. Tuy nhiên, nhiều lớp nhỏ có một implementation là hoàn toàn hợp lý: **port/adapter bảo vệ phụ thuộc ngoài**, mô hình domain nhỏ giàu bất biến, hoặc một thành phần nằm ở ranh giới bảo mật. Tên “Helper” không tự nó chứng minh thiết kế sai; phải xem các nhiệm vụ thực sự mà mã sở hữu.

Một câu hỏi thực dụng hơn “lớp có bao nhiêu dòng?” là: **Nếu bỏ lớp này, phần còn lại sẽ phải học thêm quy tắc hoặc phụ thuộc gì?** Nếu bỏ đi mà hành vi, ranh giới và khả năng thay đổi vẫn được giữ nguyên với ít mã hơn, đây là một ứng viên hợp lý để inline. Nếu bỏ đi khiến caller phải biết SQL, JSON của provider, chính sách tiền tệ hoặc cấu hình giao dịch, lớp đang có giá trị che giấu quan trọng.

## 3. Tình huống trước refactoring: một quy tắc có ích và một tầng chuyển tiếp

Ta xét một dịch vụ checkout tính số tiền phải thanh toán bằng VND. Hợp đồng **của ví dụ**:

- `subtotalMinor`, `discountMinor`, `shippingMinor` là số nguyên không âm, trong miền số nguyên an toàn của JavaScript. VND được biểu diễn theo đồng, tức đơn vị tiền nhỏ nhất của ví dụ.
- `discountMinor` không được lớn hơn `subtotalMinor`.
- `payableMinor = subtotalMinor - discountMinor + shippingMinor`, và kết quả phải là số nguyên an toàn.
- Dữ liệu bất hợp lệ gây lỗi, không thay đổi bất kỳ trạng thái bên ngoài nào. Thành phần tính toán không gọi database hay cổng thanh toán.

Trước tiên, một kiểu đầu vào dùng chung:

```ts
type QuoteInput = Readonly<{
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
}>;
```

Lớp `VndQuoteCalculator` tương đối nhỏ nhưng chứa quy tắc có ý nghĩa:

```ts
class VndQuoteCalculator {
  calculate(input: QuoteInput): number {
    const {
      subtotalMinor,
      discountMinor,
      shippingMinor,
    } = input;

    for (const amount of [
      subtotalMinor,
      discountMinor,
      shippingMinor,
    ]) {
      if (!Number.isSafeInteger(amount) || amount < 0) {
        throw new Error("INVALID_AMOUNT");
      }
    }

    if (discountMinor > subtotalMinor) {
      throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
    }

    const payableMinor =
      subtotalMinor - discountMinor + shippingMinor;
    if (!Number.isSafeInteger(payableMinor)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    return payableMinor;
  }
}
```

Trong ứng dụng đang xét, một lớp khác chỉ gọi lại `VndQuoteCalculator`:

```ts
class QuoteFacadeBefore {
  constructor(
    private readonly calculator: VndQuoteCalculator
  ) {}

  calculate(input: QuoteInput): number {
    return this.calculator.calculate(input);
  }
}

function prepareCheckoutBefore(
  input: QuoteInput,
  facade: QuoteFacadeBefore
): number {
  return facade.calculate(input);
}

const calculator = new VndQuoteCalculator();
const facade = new QuoteFacadeBefore(calculator);
const total = prepareCheckoutBefore({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
}, facade);

console.log(total); // 390000
```

Để rõ phạm vi, giả định `QuoteFacadeBefore` là **lớp nội bộ**, không được export cho SDK, không gắn decorator/transaction, không được framework phát hiện qua reflection, không giữ cache/metric, không làm authorization và không có runtime configuration đặc biệt. Các caller trong ví dụ đã kiểm tra đều gọi cùng một phương thức `calculate`. Đây là thông tin ngữ cảnh bắt buộc phải xác minh trong hệ thống thật, không thể đoán từ code một dòng.

Nhận xét:

| Thành phần | Trách nhiệm quan sát được | Giá trị khi thay đổi quy tắc |
| --- | --- | --- |
| `VndQuoteCalculator` | Kiểm tra số tiền, điều kiện giảm giá, tính payable và bảo vệ overflow | Sửa và test chính sách tính tổng ở một nơi |
| `QuoteFacadeBefore` | Chuyển `calculate(input)` đến calculator không biến đổi | Chưa có trách nhiệm độc lập hay hợp đồng công khai |
| `prepareCheckoutBefore` | Minh họa caller cần số tiền | Có thể gọi thẳng calculator nếu facade biến mất |

Vì **quy tắc** nằm trong `VndQuoteCalculator`, xóa lớp này và sao chép công thức trực tiếp vào mọi caller sẽ làm mất điểm sở hữu chung. Ngược lại, inlining `QuoteFacadeBefore` có thể giảm một tầng phụ thuộc mà không làm phân tán công thức.

## 4. Sau refactoring: bỏ tầng trung gian, giữ chủ thể sở hữu quy tắc

Trong các giả định đã xác minh, ta áp dụng **Inline Class** cho `QuoteFacadeBefore`: chuyển các điểm gọi sang đối tượng đã thực hiện công việc thực chất, rồi loại bỏ lớp chuyển tiếp. `VndQuoteCalculator` giữ nguyên nội dung và hợp đồng.

```ts
function prepareCheckoutAfter(
  input: QuoteInput,
  calculator: VndQuoteCalculator
): number {
  return calculator.calculate(input);
}

const priceRules = new VndQuoteCalculator();
const payable = prepareCheckoutAfter({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
}, priceRules);

console.log(payable); // 390000
```

Sau khi mọi caller chuyển xong, không còn mã cho `QuoteFacadeBefore`. Ta giữ duy nhất:

```text
Trước
  prepareCheckoutBefore
       -> QuoteFacadeBefore.calculate
           -> VndQuoteCalculator.calculate
               -> kiểm tra và tính giá

Sau
  prepareCheckoutAfter
       -> VndQuoteCalculator.calculate
           -> kiểm tra và tính giá
```

Việc này đem lại lợi ích cụ thể: một constructor/đăng ký DI/khái niệm công khai trong nội bộ ít hơn; khi lần theo lỗi tính giá không cần mở một file chỉ chuyển tiếp; quy tắc tính tiền vẫn ở một nơi. **Số tầng giảm không phải mục đích tự thân**: nếu facade thực sự có nhiệm vụ, việc xóa nó sẽ khiến những nhiệm vụ đó bị bỏ sót.

### Giữ một lớp nhỏ có giá trị: không bắt buộc chuyển tất cả thành hàm

`VndQuoteCalculator` không có trạng thái mutable và *có thể* được biểu diễn bằng một hàm thuần `calculateVndQuote`. Nhưng quyết định đó khác với việc loại bỏ `QuoteFacadeBefore`:

- Một lớp tính giá có hợp đồng riêng là lựa chọn có thể chấp nhận nếu hệ thống dùng dependency injection, cấu hình các implementation hoặc đặt nhiều hành vi nhất quán của cùng chính sách vào đó.
- Một hàm thuần là lựa chọn có thể gọn hơn khi chỉ cần một phép tính độc lập, không có state và không cần thay implementation qua interface.
- Dù dùng class hay function, **kiểm tra và phép tính phải có một nơi sở hữu rõ**. Tách hoặc inline theo chi phí hiểu, khả năng test và nhu cầu thay đổi thực tế.

Đặc biệt, đừng kết luận “lớp chỉ có một phương thức thì ít giá trị”. Một `TaxPolicy` 15 dòng nhưng giữ đúng quy tắc thuế, một `Money` value object bảo vệ loại tiền, hoặc một adapter 12 dòng che giấu SDK là những ví dụ có thể nhỏ và vẫn có giá trị.

## 5. Giữ hành vi bằng test trước và sau

Khi đơn giản hóa cấu trúc, ta cần giữ **đầu vào, kết quả, lỗi và tác dụng phụ có thể quan sát** trong phạm vi được bảo vệ. Trong ví dụ, cả hai đường gọi tính giá đều trả về số nguyên VND và cùng ném lỗi khi vi phạm hợp đồng.

Đoạn test minh họa bằng Vitest sau có thể đặt cùng các khai báo `QuoteInput`, `VndQuoteCalculator`, `QuoteFacadeBefore`, `prepareCheckoutBefore` và `prepareCheckoutAfter` ở trên (hoặc import chúng từ module tương ứng):

```ts
import { describe, expect, it } from "vitest";

type CalculateQuote = (input: QuoteInput) => number;

const calculatorForTest = new VndQuoteCalculator();
const facadeForTest = new QuoteFacadeBefore(calculatorForTest);
const variants: Array<{ name: string; calculate: CalculateQuote }> = [
  {
    name: "trước: caller thông qua facade",
    calculate: (input) => prepareCheckoutBefore(input, facadeForTest),
  },
  {
    name: "sau: caller dùng calculator trực tiếp",
    calculate: (input) => prepareCheckoutAfter(input, calculatorForTest),
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("giữ nguyên kết quả tính giá", () => {
      const input: QuoteInput = {
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
      };
      expect(variant.calculate(input)).toBe(390_000);
      expect(input).toEqual({
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
      });
    });

    it("cho phép giảm hết giá trị đơn", () => {
      expect(variant.calculate({
        subtotalMinor: 100_000,
        discountMinor: 100_000,
        shippingMinor: 15_000,
      })).toBe(15_000);
    });

    it("không chấp nhận số âm và số thập phân", () => {
      expect(() => variant.calculate({
        subtotalMinor: -1,
        discountMinor: 0,
        shippingMinor: 0,
      })).toThrow("INVALID_AMOUNT");

      expect(() => variant.calculate({
        subtotalMinor: 100.5,
        discountMinor: 0,
        shippingMinor: 0,
      })).toThrow("INVALID_AMOUNT");
    });

    it("từ chối giảm giá lớn hơn tiền hàng", () => {
      expect(() => variant.calculate({
        subtotalMinor: 100,
        discountMinor: 101,
        shippingMinor: 0,
      })).toThrow("DISCOUNT_EXCEEDS_SUBTOTAL");
    });

    it("từ chối tổng vượt số nguyên an toàn", () => {
      expect(() => variant.calculate({
        subtotalMinor: Number.MAX_SAFE_INTEGER,
        discountMinor: 0,
        shippingMinor: 1,
      })).toThrow("AMOUNT_OVERFLOW");
    });

    it("chấp nhận tổng bằng không", () => {
      expect(variant.calculate({
        subtotalMinor: 0,
        discountMinor: 0,
        shippingMinor: 0,
      })).toBe(0);
    });
  });
}
```

Trong ví dụ, `calculate` không có side effect; nếu facade trước đây ghi log, thêm transaction, retry hoặc phát event, test cần ghi lại cả những tác dụng đó. Tương tự, nếu facade trả `Promise` hoặc đổi lỗi thành một kiểu domain error khác, không được tự thay đổi contract khi inline. **Chỉ xóa đường chuyển tiếp sau khi xác minh không còn trách nhiệm nào ở đường đó.**

Test minh họa chưa kiểm chứng mọi trường hợp trong JavaScript hoặc tương thích của một package thật. Với code sản phẩm, kiểm tra thêm caller, cấu hình DI, public export, reflection, serialization, khả năng khởi tạo và các hành vi tích hợp theo phạm vi. Lỗi do nhầm `this` khi chuyển phương thức thành callback cũng cần xem xét: không nên truyền thẳng `calculator.calculate` nếu bên trong phương thức dùng state mà chưa bảo đảm binding.

## 6. Bốn kiểu lớp nhỏ nên giữ khi có trách nhiệm rõ

### 6.1. Value object nhỏ nhưng bảo vệ bất biến

Một `DateRange` có thể chỉ vài dòng, nhưng sở hữu điều kiện `start <= end` và cách kiểm tra một thời điểm nằm trong khoảng:

```ts
class DateRange {
  private constructor(
    readonly startEpochMs: number,
    readonly endEpochMs: number
  ) {
    Object.freeze(this);
  }

  static create(startEpochMs: number, endEpochMs: number): DateRange {
    if (
      !Number.isSafeInteger(startEpochMs) ||
      !Number.isSafeInteger(endEpochMs) ||
      startEpochMs > endEpochMs
    ) {
      throw new Error("INVALID_DATE_RANGE");
    }
    return new DateRange(startEpochMs, endEpochMs);
  }

  contains(epochMs: number): boolean {
    return (
      Number.isSafeInteger(epochMs) &&
      epochMs >= this.startEpochMs &&
      epochMs <= this.endEpochMs
    );
  }
}
```

Trong ví dụ, khoảng bao gồm cả hai đầu, dùng milliseconds kể từ Unix epoch và cho phép giá trị âm (thời điểm trước năm 1970). `DateRange` có ít mã nhưng giới hạn các trạng thái có thể tạo, và một chỗ quy định phép so sánh. Nếu chỉ dùng một cặp ngày ở một phép tính đơn giản, chưa chắc cần thêm lớp; giá trị của nó tăng khi cùng quy tắc phải được sử dụng tại nhiều nơi.

### 6.2. Adapter che giấu một nhà cung cấp bên ngoài

```ts
type Receipt = Readonly<{ id: string; amountMinor: number }>;

interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

interface VendorMailSdk {
  sendMessage(payload: {
    subject: string;
    body: string;
  }): Promise<void>;
}

class VendorReceiptAdapter implements ReceiptSender {
  constructor(private readonly vendor: VendorMailSdk) {}

  send(receipt: Receipt): Promise<void> {
    return this.vendor.sendMessage({
      subject: "Receipt " + receipt.id,
      body: "Amount (minor units): " + receipt.amountMinor,
    });
  }
}
```

Lớp adapter rất nhỏ, nhưng nó **chuyển đổi hợp đồng nội bộ** (`ReceiptSender`) sang hợp đồng của vendor. Application service không cần biết kiểu payload của SDK. Khi vendor đổi, adapter có lý do sửa độc lập. Cần kiểm tra thêm yêu cầu bảo mật, idempotency, retry, lỗi và cách gửi tiền trong hệ thống thật; ví dụ chỉ minh họa ranh giới phụ thuộc.

### 6.3. Một policy nhỏ có quyết định riêng

```ts
class MarketingMessagePolicy {
  canSend(accountActive: boolean, consent: boolean): boolean {
    return accountActive && consent;
  }
}
```

Phương thức chỉ một dòng, nhưng nếu nhiều kênh marketing **cùng sở hữu một chính sách consent**, nó có thể là một điểm tập trung tri thức nghiệp vụ. Nếu ngược lại hai kênh phải thay quy tắc độc lập, chia sẻ class này có thể là **trừu tượng hóa sai**. Số dòng không cho biết câu trả lời: quyền sở hữu chính sách và lịch sử thay đổi mới quan trọng.

### 6.4. Facade giữ một hợp đồng công khai ổn định

```ts
// Một SDK có thể đã công khai method này cho bên ngoài.
class LegacyPricingApi {
  constructor(private readonly calculator: VndQuoteCalculator) {}

  calculateV1(input: QuoteInput): number {
    return this.calculator.calculate(input);
  }
}
```

Nếu `calculateV1` là API có khách hàng ngoài ứng dụng đang dùng, lớp chuyển tiếp có **trách nhiệm tương thích** dù chỉ có một dòng. Xóa nó khi chưa có kế hoạch migration có thể phá caller. Trong ví dụ `QuoteFacadeBefore` ban đầu, ta cố ý đã xác minh nó chỉ là nội bộ, không có hợp đồng như vậy; hai trường hợp không nên được đánh đồng.

## 7. Khi nào cấu trúc nhỏ thực sự là một gánh nặng?

Một lớp trung gian có thể dần mất giá trị sau những lần thay đổi thiết kế. Ví dụ trước đây `QuoteFacadeBefore` từng chuyển đổi đơn vị tiền hoặc lưu cache, nhưng các trách nhiệm đó đã được chuyển sang bộ tính giá và adapter riêng. Lớp còn lại chỉ forwarding vì team chưa rà soát việc xóa.

Lúc ấy có thể xuất hiện:

- **Chi phí dò luồng:** người mới phải mở `CheckoutController` → `QuoteFacadeBefore` → `VndQuoteCalculator` chỉ để tìm một phép kiểm tra.
- **Chi phí đổi API:** mỗi lần `calculate` thay chữ ký, hai lớp phải thay dù chỉ một nơi thật sự sở hữu quy tắc.
- **Gánh nặng cấu hình:** constructor, đăng ký dependency injection và mock dư thừa làm test setup khó hơn.
- **Tên gây hiểu nhầm:** tên “Facade”, “Coordinator” hoặc “Manager” gợi ý có chính sách/điều phối, nhưng mã không thực hiện gì ngoài gọi tiếp.
- **Cơ hội sửa sai lớp:** lập trình viên có thể thêm validation vào tầng trung gian, trong khi các caller gọi trực tiếp calculator sẽ bỏ qua validation ấy.

Nếu các chi phí này đã được quan sát, **Inline Class** hợp lý hơn việc thêm comment giải thích từng lớp. Ngược lại, một lớp đang thiết lập ranh giới transaction hoặc audit thực sự có giá trị ngay cả khi code trong phương thức ngắn; quyết định phải dựa vào chức năng đang chạy, annotation, middleware và hợp đồng triển khai.

### Không nhầm “một implementation” với “không cần interface”

Một interface chỉ có một implementation hôm nay có thể đáng giữ khi nó là **ranh giới ngoài của ứng dụng**: domain/service không phụ thuộc trực tiếp API của nhà cung cấp; fake adapter được dùng trong test; hoặc nhiều triển khai được lựa chọn theo môi trường. Nhưng nếu một interface được tạo chỉ vì “phòng khi tương lai sẽ có implementation thứ hai”, không có nhu cầu thay thế nào được xác nhận, nó có thể thêm chi phí mà chưa đem lại lợi ích.

Chẳng hạn:

```text
Ứng dụng cần gửi biên nhận:
  CheckoutService -> ReceiptSender (hợp đồng ứng dụng)
                     -> VendorReceiptAdapter -> Vendor SDK

Ứng dụng chỉ cần tính giá nội bộ:
  prepareCheckoutAfter -> VndQuoteCalculator
```

Hai sơ đồ có số tầng khác nhau vì **trách nhiệm và phụ thuộc khác nhau**. Không áp dụng cùng một số tầng kiến trúc cho mọi đường gọi.

## 8. Phân biệt cấu trúc ít giá trị với các code smell lân cận

| Dấu hiệu liên quan | Vấn đề trọng tâm | Cách điều tra |
| --- | --- | --- |
| **Lazy Class** | Lớp hiện không mang đủ trách nhiệm để biện minh cho chi phí tồn tại | Đọc caller, lý do thay đổi, contract và khả năng bỏ đi |
| **Middle Man** | Một đối tượng chủ yếu ủy quyền cho đối tượng khác | Hỏi ủy quyền có bảo vệ invariant, giao dịch hoặc ranh giới không |
| **Speculative Generality** | Trừu tượng được dựng cho một biến thể chưa có nhu cầu | Tìm use case thật, lịch sử thay đổi và biến thể đã được xác nhận |
| **Data Class** | Lớp chỉ giữ dữ liệu, hành vi xử lý thường nằm ở nơi khác | Xem bất biến có đang bị phân tán, có Feature Envy không |
| **Large Class** | Một lớp gánh nhiều nhóm trách nhiệm | Tìm lý do thay đổi độc lập, không dùng số dòng làm phán quyết |
| **Feature Envy** | Hành vi chủ yếu đọc/sửa dữ liệu của đối tượng khác | Xác định owner của quy tắc; cân nhắc Move Method hoặc ranh giới service |
| **Shotgun Surgery** | Một thay đổi nghiệp vụ buộc sửa nhiều nơi | Kiểm tra thay đổi lịch sử và phụ thuộc, kể cả lớp forwarding |

Một `Middle Man` không luôn là mùi mã: facade cách ly API bên thứ ba, anti-corruption layer chuyển thuật ngữ giữa hai miền hoặc adapter gắn observability có thể cần tồn tại. Một `Data Class` cũng có thể hoàn toàn phù hợp nếu nó là DTO chỉ vận chuyển dữ liệu. **Đọc trách nhiệm trước khi áp dụng tên mùi mã.**

## 9. Quy trình quyết định giữ, inline hoặc kết hợp

Một checklist theo thứ tự công việc:

1. **Mô tả trách nhiệm bằng một câu.** Với mỗi lớp, viết câu “lớp này chịu trách nhiệm…” mà không chỉ lặp lại tên hàm nó gọi. Nếu không diễn đạt được, hãy khảo sát thêm.
2. **Tìm toàn bộ caller và cấu hình.** Kiểm tra các điểm gọi trực tiếp, DI, reflection, decorators, dynamic import, serialization, public exports và nơi tạo instance. Không kết luận từ đúng một file.
3. **Xác định bất biến và ranh giới.** Thành phần có sở hữu kiểm tra trạng thái, quyền, định dạng, transaction, log, retry, cache, bảo vệ SDK hay hợp đồng ổn định không?
4. **Ghi nhận hành vi hiện có.** Viết hoặc chọn test bao gồm kết quả, ngoại lệ, tác dụng phụ, thứ tự xử lý và tính tương thích trước khi xóa/ghép.
5. **Chọn thay đổi nhỏ nhất.** Nếu lớp chỉ chuyển tiếp, cân nhắc Inline Class. Nếu chỉ có một phương thức trừu tượng không được dùng, có thể bỏ tầng interface. Nếu hai lớp mỗi lớp có phần nhiệm vụ nhỏ nhưng cùng lý do thay đổi, cân nhắc kết hợp vào một chủ thể rõ ràng.
6. **Chuyển caller và loại bỏ đường cũ.** Cập nhật nhập/xuất module, đăng ký DI và tên API theo phạm vi được phép. Tránh để hai cách gọi song song dài hạn mà không có kế hoạch chấm dứt.
7. **Kiểm chứng và so sánh lợi ích.** Chạy test phù hợp trong dự án thật; đo số điểm cần sửa khi quy tắc đổi, độ khó test và số lớp phải lần theo. Kiểm tra lại một thời gian sau khi phát sinh yêu cầu mới.

### Ranh giới giữa “inline” và “đổi nghiệp vụ”

Ví dụ `VndQuoteCalculator` hiện từ chối `discountMinor > subtotalMinor`. Nếu xóa facade và đồng thời tự ý cho phép discount vượt subtotal, đó là **thay đổi hành vi** chứ không còn là refactoring thuần. Tương tự, xóa một wrapper có retry có thể thay đổi số lần gọi nhà cung cấp và lỗi trả về; xóa một wrapper có transaction có thể thay đổi tính nhất quán dữ liệu.

Một refactoring tốt làm code dễ hiểu và dễ thay đổi **trong khi giữ hợp đồng đã thống nhất**. Nếu phát hiện hành vi cũ không đúng, hãy ghi lại bằng test, xác nhận quy tắc mới và xử lý như thay đổi nghiệp vụ có kiểm chứng riêng.

## 10. Đánh giá bằng dữ liệu, không đặt ngưỡng số dòng

Các chỉ số dưới đây giúp ưu tiên điểm cần điều tra; không tiêu chí nào là ngưỡng tự động xóa lớp:

| Tín hiệu | Có thể cho thấy | Giới hạn cần nhớ |
| --- | --- | --- |
| Lớp có một method/ít dòng | Vai trò nhỏ, có thể dễ hiểu | Value object, adapter, policy cũng thường rất nhỏ |
| 100% method chỉ forward cùng tham số | Có thể là Middle Man | Proxy, facade tương thích, decorator có hợp đồng vẫn có giá trị |
| Lớp luôn đổi cùng dependency | Không có lý do sửa độc lập | Hai lớp cùng đổi có thể do một quy tắc xuyên tầng hợp lệ |
| Mỗi test setup phải tạo thêm một mock vô nghĩa | Chi phí thiết lập test tăng | Một mock có thể là ranh giới I/O rất đáng giữ |
| Số tệp phải mở để hiểu một tính giá trị tăng | Đường gọi khó đọc | Tính bảo mật hoặc tách phụ thuộc có thể cần nhiều lớp |
| Lịch sử lỗi từ bỏ qua kiểm tra vì có nhiều lối vào | Ranh giới quy tắc không rõ | Cần truy nguyên lỗi thực, không suy diễn từ số lần xuất hiện |
| Thay provider chỉ cần sửa adapter | Có ranh giới phụ thuộc hữu ích | Vẫn cần kiểm thử hợp đồng của adapter |

Nếu nhóm dùng các metric như LCOM, fan-in/fan-out, số dependency, số lớp hoặc độ phủ test, hãy xem chúng là **manh mối**. Chúng không hiểu được tại sao một lớp được giữ cho tương thích, ai sở hữu chính sách, hoặc mức độ độc lập của các thay đổi nghiệp vụ.

## 11. Tự luyện qua năm tình huống

**Tình huống A — lớp một phương thức có nên xóa?** `Money` có factory kiểm tra currency, minor units và phép cộng cùng loại tiền, nhưng hiện chỉ có một hàm gọi phép cộng. Đồng đội muốn thay class bằng `number` để giảm số file.

Gợi ý: việc thay bằng `number` có thể làm mất đơn vị, invariant và điều kiện cộng khác currency. Số người gọi hiện tại không phải bằng chứng duy nhất; cần xác định độ tin cậy và phạm vi dùng của khái niệm tiền.

**Tình huống B — proxy “không làm gì”.** Một lớp `InvoiceRepository` có `save(record)` chỉ gọi `databaseClient.insert(record)`, nhưng cho phép domain không biết SDK và kiểm thử bằng fake repository. Có thể inline không?

Gợi ý: lớp có ranh giới phụ thuộc rõ, đặc biệt nếu hợp đồng của repository thuộc application/domain và SDK chỉ ở hạ tầng. Có thể giữ dù body một dòng; vẫn phải xem interface và phương thức có phản ánh một abstraction thật hay không.

**Tình huống C — wrapper nội bộ không còn trách nhiệm.** `QuoteFacade` đã bỏ cache và validation sang calculator, không được export hay framework phát hiện, chỉ còn chuyển `calculate`; mọi caller đều thuộc một ứng dụng và có test hiện hành.

Gợi ý: cân nhắc Inline Class theo ví dụ, cập nhật caller, bỏ đăng ký DI dư, chạy test trước/sau và bảo đảm thứ tự xử lý lỗi như cũ.

**Tình huống D — tầng compatibility.** `LegacyDiscountService` đã có 20 khách hàng SDK gọi `calculateV1`. Method chỉ chuyển tiếp sang `NewDiscountPolicy`. Có nên xóa để code gọn?

Gợi ý: chưa nên nếu chưa có kế hoạch chuyển đổi contract. Tầng này đang sở hữu trách nhiệm tương thích; có thể đánh dấu deprecation, cung cấp lộ trình migration và thống kê số caller còn dùng trước khi loại bỏ.

**Tình huống E — abstraction cho tương lai.** Một dự án tạo `IUserNameFormatter`, `DefaultUserNameFormatter`, `UserNameFormatterFactory` và `FormatterFacade`, tất cả chỉ để nối hai chuỗi trong một use case và chưa có biến thể được yêu cầu.

Gợi ý: cân nhắc giữ một hàm có tên rõ trong module phù hợp. Khi xuất hiện chính sách quốc tế hóa hoặc định dạng theo locale, thiết kế lại trên nhu cầu có thật; không suy ra bắt buộc cần cả phân cấp từ bây giờ.

## 12. Checklist trước khi xóa hoặc giữ một lớp nhỏ

- Thành phần này có **một trách nhiệm diễn đạt được** và lý do thay đổi riêng không?
- Nó có bảo vệ invariant, policy, quyền truy cập, transaction, hợp đồng hoặc SDK không?
- Nếu inline, caller có phải biết thêm chi tiết mà trước đây được che giấu không?
- Nó có public API, DI token, annotation, reflection, lifecycle hoặc state cần giữ không?
- Có test bảo vệ giá trị trả về, lỗi, thứ tự và tác dụng phụ đang tồn tại không?
- Mọi caller đã được kiểm tra trước khi xóa lớp hoặc interface chưa?
- Khi quy tắc đổi, cấu trúc mới có ít nơi sửa hơn mà vẫn giữ trách nhiệm tập trung không?
- Lợi ích về độ rõ, khả năng test và bảo trì có lớn hơn chi phí migration không?

**Điểm cần nhớ:** Một thành phần nhỏ có thể **rất đáng giữ** khi nó định nghĩa trách nhiệm, bảo vệ bất biến hoặc che giấu phụ thuộc hữu ích. Một lớp dài cũng có thể **ít giá trị** nếu chỉ nhân bản API và đẩy công việc sang nơi khác. Hãy xét lý do thay đổi, cấu trúc phụ thuộc và test ở ngữ cảnh thực tế; chỉ inline khi đã biết rõ trách nhiệm nào sẽ được giữ ở đâu và hành vi sau sửa vẫn tương đương.
