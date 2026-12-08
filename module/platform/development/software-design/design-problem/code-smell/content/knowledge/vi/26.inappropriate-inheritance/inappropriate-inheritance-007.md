# Thay kế thừa bằng kết hợp đối tượng để chia sẻ hành vi có chọn lọc

> **Chương:** Kế thừa không phù hợp  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đánh giá rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn kỹ thuật refactoring, thay vì sửa mã máy móc.

Có những lớp dùng `extends` không phải vì đối tượng con **thực sự là một dạng của đối tượng cha**, mà vì người viết muốn dùng lại một vài dòng code: công thức tính phí, hàm validate, retry hoặc formatter. Vấn đề là kế thừa thường mang theo **nhiều thứ hơn phần ta muốn dùng lại**: API public, các giả định về vòng đời, trạng thái `protected`, dependency ở constructor và lời hứa rằng lớp con có thể được dùng như lớp cha.

Ví dụ, màn hình xem trước tổng tiền thanh toán chỉ cần công thức phí giao tiêu chuẩn. Nếu `CheckoutPreview` kế thừa `StandardDeliveryService` để gọi `protected quoteStandardFeeCents()`, nó đồng thời **thừa hưởng phương thức đặt vận chuyển thật** và phải nhận một `CarrierGateway` dù không cần gọi gateway khi chỉ xem báo giá. `CheckoutPreview` không phải một dịch vụ đặt vận chuyển; quan hệ `is-a` bị dùng để đạt mục đích `uses-a`.

Đây là một ứng viên **Inappropriate Inheritance** (kế thừa không phù hợp). Một hướng cải thiện là **Replace Inheritance with Delegation / Prefer Composition over Inheritance**: trích đúng hành vi cần tái sử dụng thành một collaborator có hợp đồng nhỏ; những lớp cần hành vi đó **nhận collaborator qua constructor** và gọi ủy quyền. Các khả năng không cần thiết như đặt vận chuyển không bị đưa vào API của màn hình báo giá.

Nhưng cũng không nên chuyển mọi cây kế thừa sang composition máy móc. Kế thừa hợp lệ khi có **quan hệ thay thế vững chắc**, hợp đồng chung ổn định và lớp con giữ được các bất biến, tiền/hậu điều kiện của lớp cha. Bài học này hướng dẫn cách **kiểm chứng lý do dùng kế thừa, chọn phần hành vi thực sự cần chia sẻ, di chuyển một cách an toàn và test hợp đồng**.

Sau bài, bạn có thể:

- Nhận diện lớp con `extends` chỉ nhằm dùng lại code, không đại diện quan hệ **is-a** có nghĩa.
- Phát hiện các dấu hiệu **refused bequest**, phương thức thừa không dùng, override ném lỗi, dependency/field `protected` và coupling vào implementation cha.
- Phân biệt **kế thừa loại (subtyping)** với **tái sử dụng hành vi (reuse)**, không dựa chỉ vào tên lớp.
- Tách hành vi chia sẻ thành **policy/value object/service có interface hẹp** rồi kết hợp có chọn lọc.
- Giữ đúng phân chia trách nhiệm giữa báo giá thuần, đặt vận chuyển có I/O và hạ tầng.
- Kiểm chứng thay đổi về **API, lỗi, thứ tự gọi gateway, kết quả tiền, phạm vi state và type/runtime** bằng Vitest và test tích hợp khi cần.
- Đánh giá trường hợp nên giữ kế thừa, dùng Strategy/Decorator hoặc helper thuần thay vì tạo abstraction dư thừa.

## 1. Vì sao kế thừa để tái sử dụng vài method dễ trở thành code smell?

Trong lập trình hướng đối tượng, quan hệ `class Child extends Parent` thường được hiểu là: **Child là một dạng của Parent**, nên nơi yêu cầu Parent có thể dùng Child mà vẫn giữ những kỳ vọng của Parent. Khi subclass chỉ muốn **mượn implementation** của một phương thức, lời hứa ấy có thể không đúng.

```ts
class ReportEmailSender {
  sendReportByEmail(): Promise<void> {
    throw new Error("Example implementation");
  }

  protected formatCsvCell(value: string): string {
    return '"' + value.replaceAll('"', '""') + '"';
  }
}

class CsvPreview extends ReportEmailSender {
  showCell(value: string): string {
    return this.formatCsvCell(value);
  }
}
```

`CsvPreview` chỉ muốn format một ô CSV nhưng **được thừa hưởng API gửi email**. Việc gọi `sendReportByEmail()` trên đối tượng preview có thể không có ý nghĩa nghiệp vụ. Nếu constructor của lớp cha cần email client, preview cũng bị phụ thuộc vào một tài nguyên mà nó không dùng. Đây là dấu hiệu, chưa phải kết luận: có thể framework có hợp đồng đặc biệt, nhưng phải có bằng chứng.

### Những tín hiệu điển hình

| Quan sát | Giả thuyết | Câu hỏi xác minh |
| --- | --- | --- |
| Lớp con chỉ dùng một hàm `protected` của cha | Kế thừa chỉ để reuse implementation | Có thể đưa hàm thành object/hàm thuần độc lập không? |
| Lớp con thừa nhiều method public không dùng | **Refused Bequest** / API không phù hợp | Người dùng Parent có kỳ vọng các method ấy trên Child không? |
| Subclass override method để `throw UnsupportedOperation` | Vi phạm kỳ vọng thay thế có thể xảy ra | Lớp con có thật sự thay thế được lớp cha không? |
| Constructor con phải nhận gateway/DB mà nó không cần | Coupling từ tầng cao xuống hạ tầng | Dependency có đến từ hành vi bị thừa kế không? |
| Thay implementation của cha làm nhiều subclass lỗi | **Fragile Base Class** | Có reliance vào thứ tự hook/field `protected` không? |
| Một thay đổi nghiệp vụ riêng của con buộc sửa cha | Trách nhiệm không đúng owner | Có phải nhiều lý do thay đổi bị nhồi vào base class? |
| Cây kế thừa có nhiều cờ `isSpecial` và override rối | Phân loại theo hành vi không ổn định | Strategy/policy riêng có rõ hơn không? |
| Subclass có ý nghĩa domain thật và tuân hợp đồng cha | Kế thừa có thể hợp lý | Có test substitutability và invariant đủ không? |

**Đếm số dòng thừa kế không đủ.** Một base class có vài method dùng chung có thể hoàn toàn đúng nếu là abstraction ổn định. Ngược lại, một subclass chỉ override một method vẫn có thể sai nếu nó phá tiền điều kiện hoặc ngữ nghĩa của Parent.

## 2. “Is-a” và “uses-a” phải được kiểm chứng bằng hợp đồng

Không thể xác định quan hệ `is-a` chỉ từ câu tiếng Việt như “đơn giao nhanh là đơn giao hàng”. Phải hỏi **caller kỳ vọng làm được gì với đối tượng**, chứ không chỉ xét danh từ.

- **Is-a / substitutability:** một implementation có thể thay implementation khác dưới **cùng contract** mà không khiến caller cần thêm nhánh hoặc xử lý lỗi mới.
- **Uses-a / composition:** một đối tượng **cần một năng lực** của đối tượng khác để hoàn thành nhiệm vụ nhưng không nhận toàn bộ danh tính và API của đối tượng kia.
- **Has-a / ownership:** một đối tượng sở hữu thành phần có vòng đời hoặc bất biến liên quan, nhưng có thể không công khai nó.

### Nguyên lý thay thế Liskov (LSP) theo cách thực hành

LSP không đơn giản là `Child extends Parent` compile thành công. Một lớp con phải giữ **những kỳ vọng quan sát được** của hợp đồng cha, ví dụ:

- Không tự đưa ra tiền điều kiện **chặt hơn** cho method đã được public hóa.
- Không trả kết quả hoặc tạo tác dụng phụ **trái kỳ vọng** của caller.
- Không làm yếu hậu điều kiện hoặc invariant mà caller dựa vào.
- Không biến một thao tác hợp lệ của Parent thành **luôn ném lỗi** chỉ vì Child không hỗ trợ.
- Giữ ý nghĩa của thời điểm, vòng đời tài nguyên, idempotency hoặc transaction nếu đó là phần contract.

Một `CheckoutPreview` kế thừa `bookStandardDelivery()` rồi override để ném `"Preview cannot book"` là dấu hiệu rõ: caller dùng kiểu `StandardDeliveryService` **được hứa có thể đặt vận chuyển**, nhưng implementation preview không đáp ứng.

Ngược lại, nếu `QuotePolicy` là interface chỉ hứa `quoteFeeCents(request)`, cả chính sách giao tiêu chuẩn và giao nhanh có thể là những implementation hợp lệ **nếu chúng tuân cùng điều kiện đầu vào, lỗi và kiểu kết quả**.

### Composition không đồng nghĩa bỏ interface

Một interface nhỏ vẫn rất hữu ích:

```ts
interface ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number;
}
```

Class sử dụng interface này **không cần kế thừa implementation cụ thể**. Nó nhận `ShippingFeePolicy` qua constructor và chỉ có quyền gọi năng lực đã khai báo. Trong TypeScript, `implements` kiểm tra cấu trúc ở compile time; interface bị xóa ở runtime, nên dữ liệu đầu vào từ JSON vẫn cần validation.

## 3. Ca nghiên cứu: màn hình báo giá kế thừa dịch vụ đặt giao hàng

Giả sử một hệ thống bán hàng có hai nhu cầu:

1. **Checkout preview:** tính tổng tiền hàng và **phí giao tiêu chuẩn dự kiến**, không đặt dịch vụ vận chuyển.
2. **Delivery booking:** tính cùng một phí, sau đó **gọi carrier gateway** để tạo đơn giao hàng thật.

Hai nhu cầu cùng dùng **chính sách phí tiêu chuẩn** nhưng có **tác dụng phụ và vòng đời khác nhau**. Preview có thể được gọi liên tục khi người dùng thay giỏ hàng, còn booking phải có authorization, idempotency, lưu trữ và kiểm soát lỗi phù hợp trong hệ thống thật.

### 3.1. Quy tắc minh họa và các giả định

Trong ví dụ:

- Khối lượng `weightGrams` phải là **số nguyên an toàn dương**.
- Vùng giao hàng `zone` chỉ nhận `"LOCAL"` hoặc `"REMOTE"`.
- Số kg tính phí bằng `Math.ceil(weightGrams / 1000)`.
- Phí cơ bản: **2.000 cents**; mỗi kg bắt đầu: **300 cents**.
- Vùng `REMOTE` cộng thêm **1.000 cents**.
- Giỏ hàng có mỗi dòng gồm đơn giá cents không âm và số lượng nguyên dương.
- Phép tính từ chối kết quả vượt `Number.MAX_SAFE_INTEGER`; ứng dụng thật còn cần ràng buộc tiền tệ và giới hạn nghiệp vụ.
- **Không** có thuế, voucher, chiết khấu, nhiều tiền tệ hoặc giá lịch sử; đây là ví dụ hẹp tập trung vào quan hệ kế thừa.

Hàm báo giá và booking **dùng chung công thức**, không cùng quyền gọi gateway. Một checkout preview không phải dịch vụ đặt giao hàng và không nên bị phụ thuộc carrier vì lý do tái sử dụng công thức.

### 3.2. Bảng hành vi cần giữ

| Tình huống | Phí giao tiêu chuẩn | Kết quả preview khi subtotal 2.700 | Ghi chú |
| --- | ---: | ---: | --- |
| `LOCAL`, 1.000 g | 2.300 cents | 5.000 cents | Đúng 1 kg bắt đầu |
| `LOCAL`, 1.001 g | 2.600 cents | 5.300 cents | Làm tròn lên 2 kg |
| `REMOTE`, 1.001 g | 3.600 cents | 6.300 cents | Có phụ phí vùng |
| `LOCAL`, 0 g | Lỗi `Invalid shipping weight` | Không có kết quả | Không gọi gateway |
| Vùng không biết tại runtime | Lỗi `Unsupported zone` | Không có kết quả | Không tự fallback |
| Dòng hàng có quantity âm | Chưa tính phí | Lỗi `Invalid cart line` | Validation giỏ trước phí |
| Phép cộng tiền vượt miền số an toàn | Lỗi `Amount exceeds safe integer range` | Không có kết quả | Tránh làm mất chính xác |

Những số liệu này là **kết quả kỳ vọng độc lập** cho test. Nếu policy thực tế có phí khác, cần thay đặc tả rồi test; không nên coi giá giả định này là bảng giá thị trường.

## 4. Các kiểu và helper dùng chung trong ví dụ

Các đoạn code tiếp theo được trình bày như **hai phiên bản trước/sau** cùng dùng các kiểu/hàm nền dưới đây. Trong dự án thực, hãy định nghĩa/import chúng một lần, và chỉ chạy một implementation của checkout/booking đang được sử dụng.

```ts
type DeliveryZone = "LOCAL" | "REMOTE";

type ShippingRequest = Readonly<{
  weightGrams: number;
  zone: DeliveryZone;
}>;

type CartLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type BookingReceipt = Readonly<{
  trackingId: string;
  feeCents: number;
}>;

interface CarrierGateway {
  createBooking(request: ShippingRequest): Promise<string>;
}

function addSafeCents(left: number, right: number): number {
  const result = left + right;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Amount exceeds safe integer range");
  }
  return result;
}

function subtotalCents(lines: ReadonlyArray<CartLine>): number {
  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid cart line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Amount exceeds safe integer range");
    }

    subtotal = addSafeCents(subtotal, lineTotal);
  }

  return subtotal;
}
```

Ở đây `subtotalCents` và `addSafeCents` là **hàm thuần, không cần trạng thái object**. Chúng dùng chung giữa hai phiên bản để bảo vệ hành vi khi so sánh; **không** được dùng làm lý do tạo một `BaseEverythingService` chỉ để chia sẻ vài helper.

**Lưu ý về số học:** việc kiểm tra `Number.isSafeInteger` giúp tránh nhiều trường hợp mất chính xác số nguyên, nhưng ứng dụng tài chính còn cần giới hạn tiền tệ, quy tắc làm tròn và kiểu dữ liệu thích hợp (ví dụ integer minor units hoặc decimal theo hợp đồng). Bài chỉ mô tả chính sách cents của một tiền tệ giả định.

## 5. Trước refactoring: `extends` để mượn một phương thức `protected`

### 5.1. Lớp cha: vừa báo phí vừa đặt giao hàng

```ts
class StandardDeliveryService {
  constructor(
    protected readonly carrier: CarrierGateway
  ) {}

  protected quoteStandardFeeCents(
    request: ShippingRequest
  ): number {
    if (!Number.isSafeInteger(request.weightGrams)
        || request.weightGrams <= 0) {
      throw new Error("Invalid shipping weight");
    }

    if (request.zone !== "LOCAL"
        && request.zone !== "REMOTE") {
      throw new Error("Unsupported zone");
    }

    const startedKg = Math.ceil(request.weightGrams / 1_000);
    const zoneSurchargeCents =
      request.zone === "REMOTE" ? 1_000 : 0;

    const feeCents = 2_000
      + 300 * startedKg
      + zoneSurchargeCents;

    if (!Number.isSafeInteger(feeCents)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return feeCents;
  }

  async bookStandardDelivery(
    request: ShippingRequest
  ): Promise<BookingReceipt> {
    // Tính và validate phí trước mọi I/O với carrier.
    const feeCents = this.quoteStandardFeeCents(request);
    const trackingId = await this.carrier.createBooking(request);

    return { trackingId, feeCents };
  }
}
```

Đối với một dịch vụ đặt giao tiêu chuẩn, method `bookStandardDelivery()` có nghĩa. Trong code mẫu, gateway trả `trackingId` và method trả receipt. **Không có** retry, auth, transaction, idempotency hoặc lưu booking; bản thực tế cần xem các hợp đồng đó.

Điểm gây vấn đề nằm ở **cách lớp khác tái sử dụng** `quoteStandardFeeCents`.

### 5.2. Lớp con: chỉ muốn xem giá nhưng nhận cả API booking

```ts
class CheckoutPreviewBefore extends StandardDeliveryService {
  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    const subtotal = subtotalCents(lines);

    // Phần duy nhất muốn mượn từ lớp cha.
    const shipping = this.quoteStandardFeeCents(request);
    return addSafeCents(subtotal, shipping);
  }
}
```

Ở đây `CheckoutPreviewBefore` phải khởi tạo với `CarrierGateway`, dù `quoteTotalCents` không gọi gateway. Tệ hơn, do kế thừa **public method**, một caller có thể gọi:

```ts
const preview = new CheckoutPreviewBefore(carrierGateway);

// Mục đích đúng:
preview.quoteTotalCents(cartLines, shippingRequest);

// API được thừa kế nhưng sai ngữ nghĩa của preview:
await preview.bookStandardDelivery(shippingRequest);
```

Hai dòng `carrierGateway`, `cartLines`, `shippingRequest` là các dependency/value giả định do caller cung cấp, không phải ví dụ hoàn chỉnh có biến khởi tạo sẵn. Điều đáng chú ý là **TypeScript chấp nhận lời gọi booking trên preview** vì method đó được kế thừa.

### 5.3. Vì sao đây là quan hệ sai?

| Phương diện | Điều xảy ra trước refactor | Rủi ro |
| --- | --- | --- |
| **Danh tính** | `CheckoutPreviewBefore extends StandardDeliveryService` | Preview bị xem là delivery booking service |
| **API public** | Preview thừa `bookStandardDelivery` | Caller có thể kích hoạt I/O ngoài mục đích |
| **Dependency** | Preview constructor cần `CarrierGateway` | Test/bố trí dependency phức tạp; coupling hạ tầng |
| **Tái sử dụng** | Chỉ cần `quoteStandardFeeCents` protected | Tái sử dụng một phần nhưng nhận toàn bộ inheritance contract |
| **Thay đổi lớp cha** | Carrier/booking flow đổi | Preview có thể bị ảnh hưởng dù không liên quan |
| **Tính thay thế** | Code nhận StandardDeliveryService cũng chấp nhận Preview | Ngữ nghĩa đối tượng bị đánh lừa; nguy cơ caller dùng sai |
| **Kiểm thử** | Test preview phải tạo fake carrier | Thêm setup cho dependency không thuộc use case |
| **Bảo trì** | Sau này thêm method public ở lớp cha | Preview sẽ tự động được thừa kế API mới |

**Không phải mọi subclass có phương thức không dùng đều sai.** Cần hỏi phương thức ấy có thuộc contract của subtype không. Với ca này, “màn hình xem trước” không phải “dịch vụ đặt giao hàng”, nên thừa hưởng hành vi đặt là không hợp lý.

### 5.4. Phản ví dụ: override method để che đi thừa kế

```ts
class CheckoutPreviewWithRefusal extends StandardDeliveryService {
  override async bookStandardDelivery(
    _request: ShippingRequest
  ): Promise<BookingReceipt> {
    throw new Error("Preview cannot book delivery");
  }
}
```

Nếu đây là đối tượng thay thế `StandardDeliveryService`, nó làm một thao tác hợp lệ theo hợp đồng cha **luôn thất bại**. Đó là tín hiệu mạnh về **Refused Bequest/LSP violation**. Việc override để ném lỗi cũng không xóa dependency carrier ở constructor hoặc coupling với method protected.

Một trường hợp ngoại lệ có thể tồn tại khi hợp đồng cha **cho phép rõ** việc method không được hỗ trợ, nhưng khi ấy abstraction cha có thể đã quá rộng và cần đánh giá tách interface. **Không tự sửa bằng một chuỗi override throw nếu cấu trúc quan hệ vốn sai.**

## 6. Sau refactoring: chia sẻ công thức qua thành phần kết hợp

Ta tách **chính sách phí giao tiêu chuẩn** ra khỏi **tác vụ booking**. Cả checkout preview và booking đều dùng cùng policy, nhưng chỉ booking cần gateway.

### 6.1. Hợp đồng nhỏ của khả năng tính phí

```ts
interface ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number;
}

class StandardShippingFeePolicy implements ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number {
    if (!Number.isSafeInteger(request.weightGrams)
        || request.weightGrams <= 0) {
      throw new Error("Invalid shipping weight");
    }

    if (request.zone !== "LOCAL"
        && request.zone !== "REMOTE") {
      throw new Error("Unsupported zone");
    }

    const startedKg = Math.ceil(request.weightGrams / 1_000);
    const zoneSurchargeCents =
      request.zone === "REMOTE" ? 1_000 : 0;

    const feeCents = 2_000
      + 300 * startedKg
      + zoneSurchargeCents;

    if (!Number.isSafeInteger(feeCents)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return feeCents;
  }
}
```

`ShippingFeePolicy` chỉ hứa một **khả năng thuần**: tính số phí theo request. Nó không hứa booking, gửi email, mở transaction hay biết application state.

Phép tính được chuyển **nguyên vẹn**, giữ thứ tự validation và cùng kết quả. Trong tài liệu này ta trình bày code trước và sau cạnh nhau nên công thức xuất hiện hai lần; **trong code sau refactor chỉ tồn tại một implementation có thẩm quyền** ở `StandardShippingFeePolicy`, không duy trì hai nguồn giá lâu dài.

### 6.2. Checkout preview dùng đúng năng lực nó cần

```ts
class CheckoutPreviewAfter {
  constructor(
    private readonly shippingFee: ShippingFeePolicy
  ) {}

  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    const subtotal = subtotalCents(lines);
    const shipping = this.shippingFee.quoteFeeCents(request);
    return addSafeCents(subtotal, shipping);
  }
}
```

`CheckoutPreviewAfter` **không kế thừa** `StandardDeliveryService`, **không biết** `CarrierGateway` và không có method booking trong API. Test unit của nó có thể cung cấp một fake `ShippingFeePolicy` để chỉ kiểm tra cách tính tổng.

**Mục đích của composition không chỉ là đổi `extends` thành một field.** Ta đang giảm quyền truy cập, dependency và nghĩa vụ thay thế của preview, trong khi làm rõ công thức phí là một **trách nhiệm chia sẻ riêng**.

### 6.3. Booking cũng kết hợp policy, nhưng thêm gateway

```ts
class StandardDeliveryBookingAfter {
  constructor(
    private readonly shippingFee: ShippingFeePolicy,
    private readonly carrier: CarrierGateway
  ) {}

  async bookStandardDelivery(
    request: ShippingRequest
  ): Promise<BookingReceipt> {
    const feeCents = this.shippingFee.quoteFeeCents(request);
    const trackingId = await this.carrier.createBooking(request);

    return { trackingId, feeCents };
  }
}
```

Có hai quyết định quan trọng:

- **Chia sẻ có chọn lọc:** `CheckoutPreviewAfter` và `StandardDeliveryBookingAfter` dùng cùng `ShippingFeePolicy`; chỉ booking nhận gateway.
- **Không chuyển I/O vào policy:** `StandardShippingFeePolicy` thuần, nên có thể dùng khi báo giá mà không vô tình đặt vận chuyển.

Việc thay đổi trách nhiệm này cũng giúp phân biệt **domain calculation** với **application/integration workflow**. Nếu booking thật cần authorization, idempotency, transaction/outbox hoặc chính sách xử lý lỗi gateway, chúng thuộc use case/adapter và phải có test riêng.

### 6.4. Sơ đồ phụ thuộc trước/sau

```mermaid
flowchart LR
  subgraph BEFORE["Trước: Preview kế thừa cả booking service"]
    C1["CheckoutPreviewBefore"] -- "extends" --> B1["StandardDeliveryService"]
    B1 --> F1["quoteStandardFeeCents"]
    B1 --> G1["CarrierGateway"]
    C1 -. "thừa API bookStandardDelivery" .-> G1
  end
  subgraph AFTER["Sau: chỉ kết hợp khả năng cần dùng"]
    C2["CheckoutPreviewAfter"] --> P["ShippingFeePolicy"]
    B2["StandardDeliveryBookingAfter"] --> P
    B2 --> G2["CarrierGateway"]
  end
```

Ở bản sau, dependency hướng tới **abstraction nhỏ**. Nếu mai này có `ExpressShippingFeePolicy` hợp lệ, hai use case có thể được cấu hình với policy cần thiết ở composition root, thay vì thêm subclass của một service vốn mang cả I/O.

### 6.5. Ma trận trách nhiệm sau refactor

| Thành phần | Trách nhiệm sau refactor | Không nên làm |
| --- | --- | --- |
| `StandardShippingFeePolicy` | Validate thông số tính phí, tính phí tiêu chuẩn | Gọi gateway, biết session, sửa giỏ |
| `CheckoutPreviewAfter` | Tính subtotal và cộng phí | Tạo booking, sửa trạng thái thanh toán |
| `StandardDeliveryBookingAfter` | Validate phí qua policy, gọi gateway, trả receipt | Trở thành base class cho mọi báo giá |
| `CarrierGateway` | Giao tiếp hệ thống vận chuyển | Quyết định giá của toàn ứng dụng nếu không thuộc contract |
| `subtotalCents` | Kiểm tra dòng hàng và tính tổng thuần | Có state hoặc I/O không cần thiết |
| Composition root | Chọn và lắp các dependency | Đưa mutable “current user” vào singleton policy |

Một phép tính **không có trạng thái** cũng có thể là hàm thuần thay vì class; ở đây dùng policy interface để minh họa **chia sẻ có thể thay thế**. Nếu hệ thống chỉ có một công thức ổn định và không cần injection, một hàm thuần được đặt đúng module có thể đơn giản hơn `StandardShippingFeePolicy`.

## 7. Kiểm chứng hành vi trước/sau bằng Vitest

**Vấn đề chính sau refactoring là hợp đồng**, không phải số dòng code. Ta phải bảo vệ con số, điều kiện biên, lỗi và trình tự I/O, đồng thời chứng minh preview **không còn được cấp quyền booking** ở API của nó.

### 7.1. Fixture chung và gateway giả

```ts
import { describe, expect, it } from "vitest";

const cart: ReadonlyArray<CartLine> = [
  { sku: "A", unitPriceCents: 1200, quantity: 2 },
  { sku: "B", unitPriceCents: 300, quantity: 1 }
];

const localWeight1000: ShippingRequest = {
  weightGrams: 1000,
  zone: "LOCAL"
};

const localWeight1001: ShippingRequest = {
  weightGrams: 1001,
  zone: "LOCAL"
};

const remoteWeight1001: ShippingRequest = {
  weightGrams: 1001,
  zone: "REMOTE"
};

function fakeGateway() {
  const calls: ShippingRequest[] = [];

  const carrier: CarrierGateway = {
    async createBooking(request) {
      calls.push({ ...request });
      return "TRACK-001";
    }
  };

  return { carrier, calls };
}
```

Dữ liệu giỏ có subtotal `1200×2 + 300 = 2700` cents, vì vậy cả giá 5000, 5300 và 6300 trong bảng trước đều có thể được kiểm tra độc lập.

### 7.2. Test contract báo giá với các giá trị cụ thể

```ts
describe("checkout total: inheritance vs composition", () => {
  it.each([
    { request: localWeight1000, expected: 5000 },
    { request: localWeight1001, expected: 5300 },
    { request: remoteWeight1001, expected: 6300 }
  ])("giữ kết quả với $request.zone, $request.weightGrams g", ({
    request, expected
  }) => {
    const oldGateway = fakeGateway();
    const before = new CheckoutPreviewBefore(oldGateway.carrier);
    const after = new CheckoutPreviewAfter(
      new StandardShippingFeePolicy()
    );

    expect(before.quoteTotalCents(cart, request)).toBe(expected);
    expect(after.quoteTotalCents(cart, request)).toBe(expected);

    // Báo giá không được gọi gateway.
    expect(oldGateway.calls).toEqual([]);
  });

  it("line không hợp lệ lỗi trước khi tính phí", () => {
    const after = new CheckoutPreviewAfter(
      new StandardShippingFeePolicy()
    );

    const badCart: CartLine[] = [
      { sku: "A", unitPriceCents: 100, quantity: 0 }
    ];

    expect(() => after.quoteTotalCents(
      badCart,
      localWeight1000
    )).toThrow("Invalid cart line");
  });

  it.each([0, -1, 1.5, Number.NaN])(
    "từ chối khối lượng sai %s",
    weightGrams => {
      const invalidRequest: ShippingRequest = {
        ...localWeight1000,
        weightGrams
      };
      const fee = new StandardShippingFeePolicy();

      expect(() => fee.quoteFeeCents(invalidRequest))
        .toThrow("Invalid shipping weight");
    }
  );
});
```

Đây là **characterization/regression test** có expected được xác định từ quy tắc, không chỉ so `before === after`. Test có ý nghĩa hơn vì một lỗi chung ở cả hai implementation không tự khiến expected sai trở thành “đúng”.

### 7.3. Test xử lý mã vùng lạ ở runtime

```ts
it("không tự fallback khi zone không thuộc union runtime", () => {
  // Cast có chủ đích để mô phỏng dữ liệu JSON/JavaScript
  // không được TypeScript kiểm tra tại runtime.
  const unknown = {
    weightGrams: 1000,
    zone: "INTERPLANETARY"
  } as unknown as ShippingRequest;

  const policy = new StandardShippingFeePolicy();

  expect(() => policy.quoteFeeCents(unknown))
    .toThrow("Unsupported zone");
});
```

**Không** dùng cast kiểu này để bỏ qua validation trong production. Dữ liệu vào từ HTTP/queue/storage cần được parse/validate ở ranh giới thích hợp, ngay cả khi type khai báo là union.

### 7.4. Test booking trước/sau với cùng hợp đồng

```ts
describe("standard delivery booking compatibility", () => {
  it("tạo booking một lần và trả cùng phí", async () => {
    const oldFake = fakeGateway();
    const newFake = fakeGateway();

    const before = new StandardDeliveryService(oldFake.carrier);
    const after = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      newFake.carrier
    );

    const expected: BookingReceipt = {
      trackingId: "TRACK-001",
      feeCents: 3600
    };

    await expect(before.bookStandardDelivery(remoteWeight1001))
      .resolves.toEqual(expected);
    await expect(after.bookStandardDelivery(remoteWeight1001))
      .resolves.toEqual(expected);

    expect(oldFake.calls).toEqual([remoteWeight1001]);
    expect(newFake.calls).toEqual([remoteWeight1001]);
  });

  it("validation lỗi trước carrier I/O", async () => {
    const fake = fakeGateway();
    const booking = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      fake.carrier
    );

    await expect(booking.bookStandardDelivery({
      zone: "LOCAL", weightGrams: 0
    })).rejects.toThrow("Invalid shipping weight");

    expect(fake.calls).toEqual([]);
  });

  it("lỗi gateway được truyền tiếp, không tạo receipt giả", async () => {
    const carrier: CarrierGateway = {
      async createBooking() {
        throw new Error("Carrier unavailable");
      }
    };

    const booking = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      carrier
    );

    await expect(booking.bookStandardDelivery(localWeight1000))
      .rejects.toThrow("Carrier unavailable");
  });
});
```

Test booking bảo vệ **phí được tính trước I/O**, gateway được gọi khi request hợp lệ và lỗi được propagate. Nếu hệ thống thật lưu đơn trước/sau khi gọi carrier, cần thêm test transaction, idempotency, retry và số lần gọi theo contract thực. Ví dụ không tự bảo đảm một booking không bị tạo trùng khi timeout.

### 7.5. Test rằng preview chỉ phụ thuộc policy mà không cần carrier

```ts
it("checkout preview nhận policy thuần, không cần gateway", () => {
  const calls: ShippingRequest[] = [];

  const fixedFee: ShippingFeePolicy = {
    quoteFeeCents(request) {
      calls.push({ ...request });
      return 777;
    }
  };

  const preview = new CheckoutPreviewAfter(fixedFee);

  expect(preview.quoteTotalCents(cart, localWeight1000)).toBe(3477);
  expect(calls).toEqual([localWeight1000]);
});
```

Test này chứng minh constructor preview chỉ cần `ShippingFeePolicy`; nó **không thể đặt booking** thông qua API được khai báo ở class preview. Có thể thêm kiểm tra kiểu (compile-time) khi project hỗ trợ:

```ts
type CheckoutExposesBooking =
  "bookStandardDelivery" extends keyof CheckoutPreviewAfter
    ? true
    : false;

const expectedNoBooking: CheckoutExposesBooking = false;
```

Đây là phép kiểm tra **bề mặt type**, không phải phép thử bảo mật. TypeScript structural type system và JavaScript runtime không thay thế authorization. Tính quan trọng của test là phân biệt **những dependency và method được cấp cho caller**.

### 7.6. Hai test dễ gây cảm giác an toàn giả

- Test chỉ gọi `new CheckoutPreviewBefore(fakeCarrier)` và `quoteTotalCents()` không phát hiện API booking thừa; phải **review API/types và caller**.
- Test `after.quoteTotalCents()` với fake policy trả 777 chứng minh cách kết hợp, nhưng **không chứng minh công thức phí thật đúng**; vì vậy cần test `StandardShippingFeePolicy` bằng bảng giá và boundary độc lập.

Một bộ test tốt bao phủ **hợp đồng của collaborator**, **hợp đồng của class dùng collaborator** và **đường gọi tích hợp**. Không dùng một test duy nhất để khẳng định mọi trách nhiệm đã được tách đúng.

## 8. Thay đổi nào về public API cần được quản lý?

Trong ví dụ, `CheckoutPreviewBefore` nhận `CarrierGateway` ở constructor và thừa hưởng `bookStandardDelivery()`. Sau refactoring, `CheckoutPreviewAfter` nhận `ShippingFeePolicy` và **không còn** method booking.

Đó là **thay đổi API công khai có chủ đích**, dù `quoteTotalCents` giữ nguyên chữ ký. Trong một app nội bộ kiểm soát mọi caller, việc đổi injection có thể hợp lý. Trong một SDK/package đã phát hành, chuyển constructor hoặc xóa inherited method có thể **breaking** với consumer ngoài repo.

### Kiểm kê tương thích

| Điểm thay đổi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Constructor từ Gateway sang Policy | Composition root và test cũ không compile | Chuyển wiring có kiểm soát, thêm adapter nếu cần |
| Mất inherited `bookStandardDelivery` trên Preview | Caller ngoài dùng hành vi cũ có thể hỏng | Kiểm kê caller; nếu có nhu cầu booking thật, chuyển sang booking service |
| Parent public API được publish | Breaking change qua package boundary | Deprecation/versioning và contract test |
| Thay lỗi/điều kiện biên của quote | Bảo toàn hành vi không đạt | Characterization test, test số tiền cụ thể |
| Thay thứ tự tính phí/gọi carrier | Side effect có thể khác | Test trace và lỗi; giữ validation trước I/O |
| Thay object lifetime hoặc scope | State rò, cache sai hoặc race | DI scope review, test đồng thời khi cần |
| Thay serialization | Client đọc JSON không tương thích | Giữ DTO/mapper ở ranh giới |
| Thêm policy theo tenant/version | Dùng nhầm giá giữa request | Truyền context/version đúng scope, không mutable global |

### Adapter tương thích nếu thật sự cần

Một lớp adapter có thể **giữ chữ ký cũ** trong giai đoạn migration, nhưng không nên giữ dependency carrier vô ích vĩnh viễn chỉ để thỏa constructor cũ. Khi có consumer cũ, có thể cân nhắc façade nhận gateway nhưng **chỉ dùng để hỗ trợ hợp đồng chuyển đổi được công bố**, hoặc duy trì lớp cũ và chuyển từng caller.

Ví dụ về adapter chỉ giữ **API báo giá cũ**, không cố giữ quyền booking gây sai trách nhiệm:

```ts
class LegacyCheckoutQuoteAdapter {
  private readonly preview = new CheckoutPreviewAfter(
    new StandardShippingFeePolicy()
  );

  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    return this.preview.quoteTotalCents(lines, request);
  }
}
```

**Cảnh báo:** adapter này không phải replacement thả vào đâu cũng được cho constructor `CheckoutPreviewBefore(carrier)` hoặc method booking được kế thừa. Nếu consumer thực phụ thuộc chữ ký đó, cần kế hoạch migration và kiểm tra riêng. **Không tuyên bố tương thích hoàn toàn** chỉ vì adapter có một method giống tên.

## 9. Điều gì không nên vô tình thay đổi khi chuyển sang composition?

### 9.1. Lỗi và thứ tự validation

Trong ca mẫu, `quoteTotalCents` tính subtotal trước, rồi tính phí. Với giỏ không hợp lệ và weight không hợp lệ, lỗi trước là `Invalid cart line`. Nếu refactor hoán đổi thứ tự thành tính phí trước subtotal, lỗi nhìn thấy có thể đổi; khi policy có I/O, số lần gọi cũng có thể đổi.

Hãy kiểm tra:

```text
Before: subtotal(lines) -> fee(request) -> addSafeCents
After:  subtotal(lines) -> fee(request) -> addSafeCents

Booking:
Before: fee(request) -> carrier.createBooking(request) -> receipt
After:  fee(request) -> carrier.createBooking(request) -> receipt
```

Sự tương đương này cần được **test**, không chỉ nhìn thấy cùng công thức.

### 9.2. Phạm vi và trạng thái của collaborator

Nếu fee policy ban đầu là method không có trạng thái ở lớp cha, bản mới có thể được **chia sẻ như stateless dependency**. Nhưng nếu nó giữ `currentTenantId` mutable trong singleton, hai request đồng thời có thể dùng nhầm policy. Nên truyền tenant/pricing context vào method, lấy snapshot version đúng thời điểm hoặc dùng DI scope phù hợp.

Một collaborator được inject không tự **an toàn khi dùng đồng thời**. Xem:

- Policy có state mutable hay cache không?
- Cache key có gồm vùng, weight, tenant và policy version cần thiết?
- Thời điểm tính phí có phải giá hiện hành hay giá đã chốt của đơn?
- Hai request có thể gọi cùng instance và sửa field không?
- Có cần cleanup tài nguyên sau request/job không?

### 9.3. Trách nhiệm của chính sách giá không phải authorization

`StandardShippingFeePolicy` chỉ tính phí. Nó **không kiểm tra** người dùng có quyền đặt dịch vụ hay không, không đánh giá địa chỉ hợp pháp, không ghi charge vào ledger. Việc Checkout không có gateway là cải thiện phạm vi API, nhưng **không thay thế** auth/authz ở application boundary.

### 9.4. Không đưa state của parent sang nhiều object mà không có owner

Nếu cha cũ chứa mutable `discount`, `zone` hoặc counter được dùng chung bởi các method, tách ra hai collaborator có thể tạo **hai bản sao không đồng bộ**. Trước khi Replace Inheritance with Delegation, cần xác định:

- Field nào là **nguồn sự thật**?
- Bất biến nào cần cập nhật nguyên tử?
- Có caller nào giữ reference tới parent hoặc protected state?
- Các object mới có cùng lifetime với object cũ hay không?
- Khi một collaborator thay đổi giá trị, collaborator kia có được thông báo theo hợp đồng không?

Đối với ca mẫu, chính sách phí thuần không có state, nên việc tách thuận lợi. Không suy rộng kết quả cho mọi class thừa kế có state.

### 9.5. Điều kiện thay thế và contract của Strategy

Nếu thêm `ExpressShippingFeePolicy` implement `ShippingFeePolicy`, không có nghĩa mọi trường hợp đều tự động thay được. Hai implementation phải cùng hiểu `ShippingRequest`, currency, đơn vị, rounding và lỗi, nhưng có thể khác công thức. Cần phân biệt:

- **Cùng interface:** caller có thể hỏi phí theo một contract nhất quán.
- **Cùng kết quả:** không bắt buộc — Express có thể đắt hơn Standard.
- **Cùng side effect:** contract `ShippingFeePolicy` ở bài này là thuần, nên implementation gọi gateway bất ngờ là dấu hiệu sai.
- **Cùng availability:** không nhất thiết; policy có thể báo lỗi có nghĩa khi vùng không được hỗ trợ nếu contract cho phép.

**Composition làm đa hình có chọn lọc**, nhưng chỉ an toàn khi abstraction đủ chính xác để cả implementation giữ hợp đồng.

## 10. Các lựa chọn khác ngoài Replace Inheritance with Delegation

Không có một công thức chung. Chọn theo sự khác nhau giữa các trách nhiệm:

| Tình huống | Ứng viên | Khi phù hợp |
| --- | --- | --- |
| Dùng lại một phép tính nhỏ không có state | **Extract Function** | Không cần object, lifecycle hay injection |
| Cần nhiều thuật toán phí thay được | **Strategy/Policy + Composition** | Caller chỉ phụ thuộc interface tính phí |
| Cần thêm logging/metrics vào một năng lực | **Decorator** | Decorator giữ cùng contract và không làm yếu invariant |
| Cần reuse hành vi và state nhưng không có quan hệ is-a | **Composition với collaborator sở hữu state** | Có owner rõ, không nhân đôi mutable state |
| Base class đã đúng là abstraction ổn định | **Giữ inheritance** | LSP và invariant được chứng minh |
| Một base class trộn nhiều khả năng không liên quan | **Tách interface + Extract Class** | Giảm bề mặt API, một lý do thay đổi mỗi phần |
| Các subtype chỉ khác cấu hình nhỏ | **Parameter object/Policy configuration** | Khác biệt dữ liệu có thể khai báo rõ |
| Các subtype khác workflow lớn | **Strategy hoặc State machine** | Hành vi và transition khác nhau được mô hình hóa rõ |
| Một lớp chỉ forwarding rất nhiều method sang collaborator | Cẩn thận **Middle Man** | Trực tiếp cấp interface hẹp cho caller nếu hợp lý |
| Nhiều caller đi sâu qua các collaborator | Cẩn thận **Message Chains** | Hide Delegate có nghĩa ở boundary phù hợp |

### Composition và Decorator khác thế nào?

- **Composition:** `CheckoutPreviewAfter` dùng `ShippingFeePolicy` để thực hiện một phần công việc của nó; Checkout **không phải** một ShippingFeePolicy.
- **Decorator:** một `InstrumentedShippingFeePolicy` có thể implement **chính `ShippingFeePolicy`** và bọc một implementation khác để đo thời gian/gọi metric, miễn giữ contract thuần và tránh làm lộ dữ liệu nhạy cảm.

Một decorator cũng cần tránh thêm side effect không mong đợi hoặc thay lỗi/đơn vị. **Tên pattern không thay được test.**

## 11. Khi nào vẫn nên giữ kế thừa?

Câu “favor composition over inheritance” là **heuristic**, không phải luật cấm `extends`. Kế thừa có thể thích hợp khi:

1. Có **quan hệ is-a thực sự** theo domain/contract, không chỉ trùng code.
2. Parent định nghĩa một **abstraction ổn định** với invariant và extension points rõ.
3. Subclass **không từ chối** khả năng công khai của Parent.
4. Caller có thể dùng subclass qua kiểu Parent mà không phải viết `if (instanceof SpecialChild)` để né lỗi.
5. Thay đổi implementation Parent được quản lý qua test contract cho các subtype.
6. Không có **protected mutable state** và thứ tự hook mơ hồ khiến sửa Parent gây vỡ subclass khó đoán.
7. Lợi ích về khả năng biểu diễn/hợp đồng tốt hơn chi phí coupling.

### Ví dụ một interface nhiều implementation lành mạnh

```ts
interface FeeQuote {
  quoteFeeCents(request: ShippingRequest): number;
}

class FlatFeeQuote implements FeeQuote {
  constructor(private readonly fixedFeeCents: number) {}

  quoteFeeCents(_request: ShippingRequest): number {
    return this.fixedFeeCents;
  }
}
```

`FlatFeeQuote` implement một interface, **không kế thừa implementation**. Đây là **ví dụ cấu trúc**: một policy phẳng thật phải định nghĩa validation, giới hạn phí và vùng hỗ trợ; đoạn code này chưa đủ thay trực tiếp `StandardShippingFeePolicy` trong mọi use case. Nó minh họa rằng **đa hình qua contract** không đòi subclass kế thừa method của một service khác.

Kế thừa class vẫn có thể phù hợp khi framework hoặc domain cung cấp một contract base chặt chẽ; đánh giá bằng **substitutability và kiểm thử**, không bằng sở thích cú pháp.

## 12. Dấu hiệu lạm dụng composition sau khi sửa kế thừa

Chuyển sang composition là bước đầu, nhưng thiết kế sau cũng có thể xấu:

### 12.1. Một class chỉ forwarding hàng chục method

```ts
class ShippingFacade {
  constructor(private readonly delegate: ShippingFeePolicy) {}

  quoteFeeCents(request: ShippingRequest): number {
    return this.delegate.quoteFeeCents(request);
  }
}
```

Method này có thể đáng giữ như một API stable, nhưng nếu class chỉ có hàng chục wrapper kiểu vậy mà caller hoàn toàn có thể phụ thuộc `ShippingFeePolicy`, nó có thể là **Middle Man** mới. Không thay một base class nặng bằng một lớp ủy quyền vô nghĩa ở mọi tầng.

### 12.2. Caller phải tự đi qua quá nhiều dependency

`checkout.getShipping().getPolicy().getCalculator().quote(request)` có thể tạo **Message Chains**. Nếu caller thực sự chỉ cần `checkout.quoteTotalCents(lines, request)`, giữ một API có nghĩa ở Checkout thay vì buộc nó hiểu object graph.

### 12.3. Một interface “mọi khả năng”

```ts
interface EverythingShippingService {
  quoteFeeCents(request: ShippingRequest): number;
  book(request: ShippingRequest): Promise<BookingReceipt>;
  cancel(trackingId: string): Promise<void>;
  emailReceipt(trackingId: string): Promise<void>;
}
```

Inject interface như vậy vào checkout preview vẫn đưa **quyền không liên quan** vào caller. Đó chỉ là chuyển vấn đề từ inheritance sang **fat interface**. Tách `ShippingFeePolicy`, `CarrierGateway` hoặc use case theo trách nhiệm thực.

### 12.4. Injection làm thay đổi policy ngầm trong một request

Một singleton `CurrentShippingPolicy` mutable có thể chuyển giữa tenant A và tenant B, khiến checkout dùng nhầm giá. Policy được lắp ở composition root hoặc truyền bằng context rõ; đừng tạo Global Data mới khi loại inheritance.

### 12.5. Dùng composition để che một bug có sẵn

Nếu công thức cũ sai ở mốc 1001 gram, chuyển nguyên code sang policy vẫn sai; nếu tiện tay đổi công thức trong lúc di chuyển, khó biết test thất bại do Move Method hay business fix. Tách **behavior-preserving refactor** và **sửa quy tắc có chủ đích**, ghi expected độc lập.

### 12.6. Chính sách chỉ ở runtime nhưng test thiếu

Compiler có thể bảo đảm policy implements `quoteFeeCents`, nhưng không kiểm tra giá vùng xa, rounding, overflow hay thứ tự lỗi. Vitest và contract/integration test vẫn cần thiết; interface không tự là spec nghiệp vụ đầy đủ.

## 13. Quy trình refactoring theo từng bước

```mermaid
flowchart TD
    A["Phát hiện subclass mượn vài method của cha"] --> B["Kiểm kê API thừa, protected state, caller"]
    B --> C["Xác định is-a thật hay chỉ uses-a"]
    C --> D{"Subclass giữ hợp đồng Parent?"}
    D -- "Có, quan hệ ổn định" --> E["Có thể giữ inheritance và test LSP"]
    D -- "Không / chỉ reuse" --> F["Khoanh vùng hành vi cần chia sẻ"]
    F --> G["Khóa kết quả, lỗi, thứ tự side effects"]
    G --> H["Extract policy/collaborator có API hẹp"]
    H --> I["Chuyển use case sang composition"]
    I --> J["Test fee, preview, booking, API và scope"]
    J --> K{"Bảo toàn contract và giảm coupling?"}
    K -- "Không" --> L["Xem lại owner, lifetime và abstraction"]
    L --> H
    K -- "Có" --> M["Chuyển caller, bỏ kế thừa dư theo kế hoạch"]
```

### Bước 1 — Liệt kê thứ subclass thật sự dùng

Tìm các phương thức inherited được gọi, các method public không có ý nghĩa trên Child, field `protected`, constructor dependency, hook override và `super` calls. Đánh dấu những phần người dùng Parent có thể kỳ vọng ở Child. **Không chỉ dựa vào tên class.**

### Bước 2 — Xác minh lý do kế thừa

Hỏi “Checkout preview là một dịch vụ đặt giao hàng sao?”; “Có chỗ nào nhận `StandardDeliveryService` rồi truyền `CheckoutPreviewBefore` vào không?”; “Subclass có override method để throw hay no-op không?”. Nếu chỉ muốn reuse công thức, composition là ứng viên mạnh.

### Bước 3 — Viết bảng hợp đồng và test baseline

Ghi công thức, cutoff, giá trị biên, currency/units, lỗi, thứ tự validation, số lần I/O và serialization. Với booking, ghi rõ **tính phí trước khi gọi gateway**, kết quả receipt và đường lỗi. Test số cụ thể, không chỉ so implementation cũ với mới.

### Bước 4 — Trích hành vi vào owner phù hợp

Có thể dùng `Extract Function` cho công thức thuần hoặc `Extract Class/Policy` nếu có nhiều implementation/lifecycle. Trong ca này, `StandardShippingFeePolicy` là nơi sở hữu phép tính và `ShippingFeePolicy` chỉ chứa một phương thức cần thiết.

### Bước 5 — Thay `extends` bằng collaborator

Cho `CheckoutPreviewAfter` nhận `ShippingFeePolicy` thay vì CarrierGateway. Cho `StandardDeliveryBookingAfter` nhận **cả policy và gateway**. Không expose booking trên preview, không bắt policy biết carrier.

### Bước 6 — Kiểm chứng không đổi các nghĩa vụ ẩn

So sánh thứ tự validation, kết quả, exception, số lần gọi gateway, xử lý overflow và type/API. Review dependency lifetime, state, transaction và quyền truy cập. Nếu đổi public constructor hoặc inherited API, lập kế hoạch migration/deprecation.

### Bước 7 — Chuyển từng caller thực tế

Sửa composition root, controller/use case và test. Với thư viện public, đừng xóa `extends` hoặc method cũ đột ngột khi consumer chưa chuyển. Giữ adapter **đủ hợp đồng**, ghi mục tiêu ngừng hỗ trợ, rồi loại bỏ phần thừa.

### Bước 8 — Thử kịch bản thay đổi trong tương lai

- Đổi giá mỗi kg của Standard: cần sửa **một policy** hay vẫn sửa cả preview và booking?
- Thêm carrier mới: checkout preview có phải sửa constructor không?
- Thêm thuật toán Express: dùng Strategy mới hay thêm nhiều override vào cây kế thừa?
- Đổi hệ thống lưu booking: chính sách phí có bị ảnh hưởng không?
- Một request cần policy version cũ: nơi nào giữ snapshot có thẩm quyền?

Một thiết kế tốt giúp **những lý do thay đổi độc lập không ép các lớp sửa theo nhau**.

## 14. Các kiểm tra tích hợp mà unit test chưa đủ

### 14.1. Transaction, retry và idempotency của booking

Trong ví dụ, `bookStandardDelivery` gọi gateway một lần. Hệ thống thật có thể timeout sau khi carrier đã tạo booking nhưng response bị mất. Retry không có idempotency key có thể tạo **booking trùng**. Đưa công thức phí sang policy không giải quyết vấn đề này.

Cần xác minh nơi quản lý:

- Idempotency key hoặc booking reference ổn định.
- Retryable error, backoff, deadline và cancellation.
- Transaction/compensation nếu vừa ghi DB vừa gọi carrier.
- Event/outbox khi cần thông báo sau booking.
- Sự kiện hoặc trạng thái thu phí đã chốt có cần snapshot/version không.

**Không tự động thêm retry vào `StandardShippingFeePolicy`** vì tính phí là hành vi thuần, không phải thao tác ngoài có thể timeout.

### 14.2. Identity, cache và phiên bản chính sách

Nếu lớp cha trước giữ một instance `protected currentRateTable` mutable, các subclass có thể đang chia sẻ table theo reference. Khi tách thành policy injected, số instance/lifetime có thể thay đổi. Kiểm tra cache key, chính sách refresh và cách “giá đang có hiệu lực” được chọn. Không để đơn đã chốt bị tính lại bằng bảng giá hiện tại nếu hợp đồng yêu cầu giữ giá lịch sử.

### 14.3. Public subtype và plugin extension points

Một package bên ngoài có thể viết `class PartnerPreview extends CheckoutPreviewBefore` hoặc override `quoteStandardFeeCents`. Nếu ta bỏ inheritance, các extension points cũ bị phá dù code nội bộ compile. Kiểm kê consumer, source/binary compatibility theo ngôn ngữ, migration guide và contract tests nếu public ecosystem tồn tại.

### 14.4. Hiệu năng khi thêm collaborator

Composition thường tạo thêm object hoặc một lời gọi ủy quyền; nhiều ứng dụng không bị ảnh hưởng đáng kể so với I/O. Nhưng không nên khẳng định **luôn nhanh hơn** hay **luôn chậm hơn** inheritance. Nếu đây là đường nóng, đo profiling/benchmark theo tải thật. Đừng hy sinh ranh giới đúng chỉ vì tối ưu microbenchmark không đại diện.

### 14.5. Bảo mật và phạm vi quyền

Một lớp không kế thừa `book` sẽ có **API hẹp hơn**, giúp hạn chế việc sử dụng sai trong code được type-check. Nhưng không đủ làm security boundary: route/API đặt booking vẫn phải có authentication/authorization, kiểm tra tenant và rate limiting theo hệ thống. JavaScript runtime không được bảo vệ bằng TypeScript interface.

## 15. Bằng chứng và chỉ số hỗ trợ quyết định

| Tín hiệu | Có thể giúp phát hiện | Không đủ để kết luận |
| --- | --- | --- |
| Số method inherited không dùng trong Child | Refused Bequest | Mọi method không dùng đều sai |
| Số override chỉ để throw/no-op | LSP risk | Mọi override đều không hợp lệ |
| Số dependency constructor không cần cho use case | Coupling không cần thiết | Một dependency có thể cần cho contract ẩn |
| Số field `protected` Child sửa trực tiếp | Fragile Base Class và mutation khó kiểm soát | Protected state luôn sai |
| Số test preview phải dựng gateway | Testability và dependency thừa | Mock nhiều luôn là dấu hiệu xấu |
| Số file sửa khi đổi phí Standard | Shotgun Surgery do reuse sai owner | Mọi thay đổi chạm nhiều tầng đều bất hợp lý |
| Số API public không đúng danh tính Child | Risk sử dụng sai | Chỉ cần 1 method là chắc chắn lỗi |
| Số bug do base class sửa làm subclass hỏng | Bằng chứng inheritance coupling | Nguyên nhân có thể là contract thiếu test |
| Test LSP/behavioral contract trên subtype | Mức bảo vệ substitutability | Test đã bao phủ toàn bộ consumer |
| Số collaborator sau chuyển composition | Chi phí cấu trúc mới | Càng nhiều object càng tốt |

Không dùng KPI **“xóa bao nhiêu `extends`”**. Thành công là **caller nhận đúng năng lực, ranh giới có ý nghĩa, lỗi và tác dụng phụ đúng hợp đồng, những thay đổi độc lập không bị trói vào một cây kế thừa**.

## 16. Bài tập thực hành

### Bài tập A — Is-a hay uses-a?

`CheckoutPreview extends StandardDeliveryService` để dùng lại `quoteStandardFeeCents`, nhưng đồng thời thừa `bookStandardDelivery`. Hãy mô tả vì sao đây là ứng viên Inappropriate Inheritance và đề xuất mối quan hệ mới.

*Gợi ý:* Preview **dùng một chính sách phí**, không phải booking service. Trích `ShippingFeePolicy`, inject vào preview và booking; chỉ booking có CarrierGateway.

### Bài tập B — Override ném lỗi

Một subclass override `book()` bằng `throw "Not supported"` để tránh bị gọi. Nếu method `book()` là một phần contract của Parent, điều gì xảy ra khi caller nhận kiểu Parent?

*Gợi ý:* Caller có thể dùng subclass như Parent nhưng nhận một lỗi mới trái kỳ vọng. Xem lại abstraction, tách interface hoặc composition; không chỉ thêm override để né.

### Bài tập C — Bảo toàn thứ tự validation

Bản cũ tính subtotal trước phí. Bản mới gọi policy trước subtotal. Giỏ hàng có quantity 0 đồng thời weight 0. Hai phiên bản có thể ném lỗi nào và vì sao điều đó quan trọng?

*Gợi ý:* Bản cũ ném `Invalid cart line`; bản mới có thể ném `Invalid shipping weight`. Đây là thay đổi hành vi quan sát được, không chỉ đổi cấu trúc. Test trạng thái lỗi kép nếu thứ tự là contract.

### Bài tập D — Giá đúng ở ranh giới khối lượng

Một developer thay `Math.ceil(weightGrams / 1000)` bằng `Math.round(...)` khi trích policy. Test tại 1000 g vẫn xanh. Cần thêm test gì?

*Gợi ý:* Test 1001 g LOCAL và REMOTE, cùng phí expected 2600/3600 cents, lỗi weight ≤0/phân số và overflow nếu có yêu cầu.

### Bài tập E — Không có booking method không đồng nghĩa security

Sau composition, `CheckoutPreviewAfter` không có `bookStandardDelivery`. Có thể bỏ auth khỏi API booking vì “preview không gọi được nữa” không?

*Gợi ý:* Không. Boundary API vẫn cần xác thực/ủy quyền. TypeScript hạn chế bề mặt compile-time, không phải security enforcement.

### Bài tập F — Khi một hàm thuần đủ dùng

Team chỉ có một công thức phí cố định và không cần lựa chọn policy hoặc fake injection. Có cần tạo `ShippingFeePolicy` interface và ba class không?

*Gợi ý:* Không nhất thiết. Một hàm thuần `calculateStandardFeeCents(request)` trong module thích hợp có thể rõ hơn. Chọn abstraction theo nhu cầu thay đổi thực tế, không áp Strategy theo phong trào.

### Bài tập G — Kế thừa vẫn hợp lý trong trường hợp nào?

Một bộ framework có base class biểu diễn `CommandHandler`, định nghĩa lifecycle và error contract rõ; các subclass thực hiện command tương ứng, test substitutability đạt. Có buộc bỏ inheritance?

*Gợi ý:* Không. Nếu is-a, invariant, extension points và contract đều đúng, kế thừa có thể là thiết kế hợp lý. Đánh giá coupling protected state và chi phí thay đổi thay vì cấm cú pháp.

### Bài tập H — State bị nhân đôi sau khi tách

Base class trước giữ một `protected currentDiscount` được nhiều method đọc/ghi. Khi chuyển sang hai collaborator, mỗi object giữ một bản `currentDiscount` và đôi khi trả kết quả khác nhau. Có thể giải quyết bằng cách nào?

*Gợi ý:* Xác định một owner/single source of truth, bất biến và vòng đời; truyền immutable value/context hoặc một component quản lý state có kiểm soát, test các đường mutate/transaction. Composition sai cũng có thể tạo Mutable Data.

### Bài tập I — Interface quá rộng

Một team bỏ inheritance nhưng inject `EverythingShippingService` gồm `quote`, `book`, `cancel`, `refund` vào CheckoutPreview. Đó có phải cải thiện đầy đủ?

*Gợi ý:* Chưa. Nó có thể vẫn mang quyền không cần thiết. Tách interface theo nhu cầu của caller, ví dụ `ShippingFeePolicy` chỉ có `quoteFeeCents`.

### Bài tập J — API public và consumer ngoài repo

Một thư viện đã publish `CheckoutPreviewBefore` với constructor `CarrierGateway` và API inherited `bookStandardDelivery`. Team muốn thay bằng `CheckoutPreviewAfter` ngay trong minor version. Những điều gì phải xem?

*Gợi ý:* Public contract, extension points, semver/versioning, deprecation, migration và test consumer. Không cho rằng “không có internal reference” là đủ để xóa method.

### Bài tập K — Sai chủ sở hữu của chính sách giá

Một thay đổi yêu cầu phí theo tenant, ngày đặt và policy version. Team đặt `currentTenantId` mutable vào singleton `StandardShippingFeePolicy` để mọi nơi không phải truyền context. Có rủi ro gì?

*Gợi ý:* Global Data và race giữa request, giá không xác định theo snapshot. Truyền dữ liệu/phiên bản policy phù hợp và kiểm tra lifecycle, cache key cùng test concurrent nếu cần.

### Phiếu review thay inheritance bằng composition

```text
Ứng viên:                CheckoutPreviewBefore extends StandardDeliveryService
Mục đích kế thừa thực:   Muốn dùng quoteStandardFeeCents()
Quan hệ is-a?:           Không; preview không là booking service
Public API thừa:         bookStandardDelivery()
Dependency thừa:         CarrierGateway trong preview
Protected state/method:  quoteStandardFeeCents() ở parent
Hành vi cần chia sẻ:     Phí giao tiêu chuẩn theo weight + zone
Owner mới:               StandardShippingFeePolicy
Contract mới:            ShippingFeePolicy.quoteFeeCents(request)
Use case Preview:        subtotal + shipping fee; không gọi gateway
Use case Booking:        tính phí trước rồi mới tạo booking
Các mốc test:            1000/1001 g, LOCAL/REMOTE, invalid input
Hợp đồng lỗi:            Invalid cart line / weight / zone / range
I/O:                     Preview không I/O; Booking gọi gateway 1 lần
Rủi ro API:              Constructor và inherited methods thay đổi
Rủi ro dài hạn:          Policy version, tenant scope, idempotency
Không làm:               Không nhét booking vào fee policy
Tiêu chí thành công:     Reuse có chọn lọc, API đúng vai trò, test PASS
```

## Ghi nhớ

**Thay kế thừa bằng kết hợp đối tượng khi lớp con chỉ muốn dùng lại một năng lực, không thực sự là một dạng của lớp cha.** Hãy kiểm tra quan hệ **is-a**, lời hứa thay thế và những API/dependency/`protected` state mà subclass thừa hưởng. Trích hành vi chung đúng trách nhiệm thành **hàm thuần hoặc collaborator/interface hẹp**, rồi chỉ inject nó vào những lớp thật sự cần dùng. Trong ví dụ, checkout preview và booking chia sẻ **`ShippingFeePolicy`**, nhưng chỉ booking biết **`CarrierGateway`**. Đừng thay mọi `extends` bằng nhiều lớp vô nghĩa, đừng để composition tạo Middle Man, Message Chains, mutable global state hay fat interface. Bảo vệ bằng **test kết quả độc lập, điều kiện biên, lỗi, thứ tự I/O, quyền API và compatibility**, rồi đo giảm coupling qua các tình huống thay đổi thực. Một refactoring tốt giúp **mỗi lớp chỉ nhận năng lực cần thiết, hợp đồng rõ và hành vi quan sát được không đổi ngoài ý muốn**.
