# Kiểm chứng khởi tạo, tái sử dụng và thực thi đồng thời của đối tượng

Một đối tượng báo giá có các trường `currentCart`, `workingSubtotal` và `selectedPolicy`. Chúng chỉ được gán khi gọi `prepare(...)`, nhưng một phương thức khác vẫn có thể đọc chúng bất kỳ lúc nào. Test tạo đối tượng mới rồi gọi đủ các bước thì xanh. Khi một đối tượng được giữ trong service và sử dụng lại, báo giá sau có thể dùng dữ liệu cũ. Khi hai yêu cầu xen kẽ nhau qua `await`, báo giá của khách A thậm chí có thể lấy thông tin từ khách B.

Đó là một cách biểu hiện quan trọng của **Temporary Field** (*trường tạm thời*): **dữ liệu chỉ có ý nghĩa trong một thao tác hoặc một giai đoạn ngắn lại được giữ dưới dạng field của đối tượng có vòng đời dài hơn**. Bài này, thuộc chương **Trường tạm thời** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, tập trung vào **kiểm chứng khởi tạo, tái sử dụng và thực thi đồng thời của đối tượng**. Chúng ta đi từ triệu chứng tới bằng chứng, dùng test kiểm soát thứ tự rồi chọn refactoring phù hợp.

Định hướng chung của mô-đun là nhận diện code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để giảm rủi ro về trách nhiệm và khả năng bảo trì. **Temporary Field là dấu hiệu cần điều tra, không phải lệnh xóa mọi field**: một field lưu trạng thái vòng đời có chủ đích hoặc một cache được quản lý rõ ràng có thể hoàn toàn hợp lý.

**Sau bài học, người học có thể** nhận ra các trường chỉ hợp lệ trong một phần vòng đời; lập bảng nơi ghi–nơi đọc; phát hiện phụ thuộc `initialize → use` và rò dữ liệu khi tái sử dụng; viết test tái hiện xen kẽ bất đồng bộ; và đánh giá lựa chọn như biến cục bộ, giá trị kết quả, đối tượng theo lượt xử lý hoặc state machine có hợp đồng.

## 1. Temporary Field là gì?

Một field là **temporary** theo nghĩa code smell khi nó được đặt trên một object tồn tại tương đối lâu nhưng chỉ có ý nghĩa cho một thao tác nhất định, chẳng hạn:

- `workingSubtotalVnd` chỉ hợp lệ trong lúc tính **một** báo giá.
- `currentRecipientEmail` chỉ có nghĩa khi đang soạn **một** email.
- `intermediateDiscount` chỉ được tạo khi chạy **một** thuật toán.
- `preparedAddress` chỉ được set khi đã gọi `prepareLabel`, còn các phương thức khác phải đoán liệu nó đã sẵn sàng.

Vấn đề không phải field “sống ngắn” hay “có kiểu optional” một cách riêng lẻ. Vấn đề là **trạng thái hợp lệ bị chia thành nhiều giai đoạn không được biểu diễn rõ trong API** hoặc **dữ liệu của một lượt chạy bị đặt trên đối tượng sẽ phục vụ nhiều lượt khác nhau**.

```ts
class ExampleFormatter {
  private pendingText?: string;

  prepare(value: string): void {
    this.pendingText = value.trim();
  }

  render(): string {
    if (this.pendingText === undefined) {
      throw new Error("Call prepare first");
    }
    return "[" + this.pendingText + "]";
  }
}
```

Ở ví dụ này, `render()` chỉ dùng được sau `prepare()`. Nhưng **kiểu của đối tượng vẫn là `ExampleFormatter` trong cả hai thời điểm**; caller có thể gọi nhầm thứ tự, hoặc chuẩn bị một giá trị rồi vô tình dùng lại giá trị cũ trong lượt sau.

### Những khái niệm dễ bị trộn lẫn

| Khái niệm | Bản chất | Có nhất thiết là code smell? |
| --- | --- | --- |
| **Local variable** | Dữ liệu gắn với một lần gọi hàm; mỗi invocation có biến cục bộ riêng. | Không. Thường phù hợp cho trung gian chỉ dùng trong một lượt tính. |
| **Temporary Field** | Field gắn vào instance dù chỉ cần trong một pha ngắn hoặc một invocation. | Là tín hiệu cần xét ownership và vòng đời. |
| **Mutable Data** | Dữ liệu được sửa sau khi tạo và có thể có alias đọc được. | Không tự động sai; cần xem ai được quyền sửa. |
| **Global Data** | State được nhiều vùng chương trình truy cập mà không truyền rõ qua API. | Có thể làm lỗi nặng hơn nếu service giữ Temporary Field là singleton. |
| **Lazy field/cache** | Field chỉ được khởi tạo khi cần rồi tái sử dụng có chủ đích. | Có thể hợp lý khi khóa cache, invalidation và scope được xác định. |
| **Domain lifecycle state** | Field phản ánh trạng thái nghiệp vụ tồn tại qua nhiều thao tác, như `order.status`. | Thường hợp lệ nếu bất biến và chuyển trạng thái được bảo vệ. |

Một biến local với tên `temp` không phải Temporary Field. Ngược lại, một field tên rất đẹp như `currentDiscount` vẫn có thể là smell nếu nó **chứa trung gian của lần gọi trước** và caller không biết.

## 2. Ba câu hỏi kiểm chứng: khởi tạo, tái sử dụng, xen kẽ

Trước khi chọn kỹ thuật refactoring, hãy xác định ba tình huống mà một thiết kế chứa trường tạm phải vượt qua:

| Góc kiểm chứng | Câu hỏi | Triệu chứng đáng chú ý |
| --- | --- | --- |
| **Khởi tạo** | Nếu gọi method trước bước thiết lập, hoặc chỉ chạy một nhánh thiết lập, chuyện gì xảy ra? | `undefined`, giá trị mặc định giả, ném lỗi muộn, đọc dữ liệu của pha trước. |
| **Tái sử dụng** | Nếu gọi đối tượng lần hai với dữ liệu khác hoặc gọi lại một method, state cũ được xóa/cập nhật đúng không? | Kết quả thứ hai chứa giá trị của lượt một; test chạy theo thứ tự mới lỗi. |
| **Xen kẽ/đồng thời** | Nếu hai thao tác trên **cùng instance** chồng lấn qua `await` hoặc callback, field thuộc thao tác nào? | Lượt A đọc field đã bị lượt B ghi đè; kết quả sai dù mỗi lượt riêng lẻ đều đúng. |

Ba trường hợp này khác nhau: một thiết kế có thể kiểm tra `undefined` rất kỹ và vẫn bị rò state khi **hai lượt cùng hợp lệ nhưng dùng chung các field**. Tương tự, dọn field sau khi gọi xong có thể sửa lỗi tái sử dụng tuần tự nhưng **không bảo vệ được thao tác đang chờ bất đồng bộ**.

### Nhận diện bằng bản đồ vòng đời

```mermaid
flowchart LR
    A["new QuoteService"] --> B["prepare(A)"]
    B --> C["finish(A): await taxRate"]
    C --> D["read scratch fields"]
    B --> E["prepare(B) trên cùng instance"]
    E --> D
    D --> F["A có thể nhận dữ liệu của B"]
```

Điểm nguy hiểm nhất nằm ở đường **`prepare(B) → read scratch fields`**: việc một invocation khác có thể thay đổi field mà invocation A dự định sử dụng.

## 3. Ví dụ xuyên suốt: báo giá checkout dùng các trường làm nơi tính tạm

Giả sử một cửa hàng áp dụng quy tắc giả định sau:

1. **Tiền hàng** bằng tổng `unitPriceVnd × quantity`, tính theo số nguyên VND.
2. Nếu tiền hàng từ `freeThresholdVnd` trở lên, **phí vận chuyển bằng 0đ**.
3. Nếu chưa đạt ngưỡng, khu vực `city` có phí `cityFeeVnd`, `remote` có phí `remoteFeeVnd`.
4. **Thuế** tính trên tiền hàng **cộng phí vận chuyển**, dùng phần trăm nhận từ một dependency bất đồng bộ và `Math.floor` để làm tròn xuống tới đồng.
5. Tổng thanh toán = tiền hàng + phí vận chuyển + thuế.
6. Cart, policy và thuế đã được kiểm tra ở boundary: số không âm, phần trăm trong miền hợp lệ và phép toán không vượt miền số nguyên an toàn.

Các giá trị được đặt như trên để bài tập có thể kiểm tra bằng số. Trong hệ thống thực, cơ sở tính thuế, mức phí và chính sách làm tròn phải theo đặc tả của sản phẩm; **không tự đổi quy tắc trong một lần refactoring**.

### 3.1. Các kiểu dữ liệu dùng trong ví dụ

```ts
type DeliveryZone = "city" | "remote";

type CartLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  lines: readonly CartLine[];
  zone: DeliveryZone;
}>;

type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

type LoadTaxPercent = () => Promise<number>;
```

### 3.2. Thiết kế trước: một instance chứa dữ liệu trung gian của request

```ts
class CheckoutQuoteService {
  private scratchSubtotalVnd: number | undefined;
  private scratchZone: DeliveryZone | undefined;
  private scratchPolicy: ShippingPolicy | undefined;

  prepare(cart: Cart, policy: ShippingPolicy): void {
    this.scratchSubtotalVnd = cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    this.scratchZone = cart.zone;
    this.scratchPolicy = policy;
  }

  async finish(loadTaxPercent: LoadTaxPercent): Promise<CheckoutQuote> {
    if (this.scratchSubtotalVnd === undefined
      || this.scratchZone === undefined
      || this.scratchPolicy === undefined) {
      throw new Error("Call prepare before finish");
    }

    const taxPercent = await loadTaxPercent();

    // Đọc field SAU await: lượt khác có thể đã prepare.
    const subtotalVnd = this.scratchSubtotalVnd;
    const zone = this.scratchZone;
    const policy = this.scratchPolicy;

    if (subtotalVnd === undefined
      || zone === undefined || policy === undefined) {
      throw new Error("Prepared state no longer available");
    }

    const shippingFeeVnd = subtotalVnd >= policy.freeThresholdVnd
      ? 0
      : zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
    const taxableVnd = subtotalVnd + shippingFeeVnd;
    const taxVnd = Math.floor(taxableVnd * taxPercent / 100);

    return {
      subtotalVnd,
      shippingFeeVnd,
      taxVnd,
      totalVnd: taxableVnd + taxVnd,
    };
  }

  quote(
    cart: Cart,
    policy: ShippingPolicy,
    loadTaxPercent: LoadTaxPercent
  ): Promise<CheckoutQuote> {
    this.prepare(cart, policy);
    return this.finish(loadTaxPercent);
  }
}
```

Nhìn từng bước, `prepare` gán đủ ba field, `finish` kiểm tra đã có giá trị rồi mới tính. Nhưng **sự hợp lệ tại thời điểm kiểm tra không đảm bảo các field vẫn thuộc cùng lượt gọi khi `await` kết thúc**. Các field là state của instance, không phải của invocation.

Một service có thể bị chia sẻ do dependency injection đăng ký singleton, do được tạo một lần khi bootstrap hoặc đơn giản vì component giữ lại instance để báo giá nhiều lần. **Không cần gọi nó là biến global** mới xuất hiện rủi ro: chỉ cần hai lời gọi cùng sở hữu **một object**.

### 3.3. Ba cách thiết kế này có thể thất bại

**Chưa khởi tạo:**

```ts
const service = new CheckoutQuoteService();
await service.finish(async () => 10);
// Rejected: "Call prepare before finish".
```

Ném lỗi có kiểm soát tốt hơn việc tự tính với `undefined`, nhưng API vẫn cho phép caller **tạo object chưa sẵn sàng rồi gọi method sai thứ tự**. Nếu `finish` là một phần public contract, điều kiện trước cần được nói rõ hoặc diễn đạt bằng thiết kế khác.

**Tái sử dụng tuần tự:**

```ts
const service = new CheckoutQuoteService();
const policy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

const cartA: Cart = {
  lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
  zone: "city",
};

service.prepare(cartA, policy);
const first = await service.finish(async () => 10);
const repeated = await service.finish(async () => 10);
```

Cả `first` và `repeated` đều trả cùng báo giá. Điều đó **chưa chắc là bug**: một API có chủ đích cho phép `finish` idempotent có thể chấp nhận được. Nhưng nếu hợp đồng yêu cầu “mỗi prepare chỉ được finish đúng một lần” hoặc lần gọi sau phải dùng cart mới, kết quả thứ hai là **dùng lại state cũ mà không có bước chuẩn bị**. Đây là lý do phải **xác nhận lifecycle được mong đợi** trước khi sửa.

**Hai lượt xen kẽ:**

```ts
const cartB: Cart = {
  lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
  zone: "remote",
};

// Giả sử cả hai lời gọi dùng cùng service và policy phía trên.
const slowA = service.quote(cartA, policy, loadTaxForA);
const fastB = service.quote(cartB, policy, loadTaxForB);
```

`loadTaxForA` và `loadTaxForB` trong phác thảo trên là những dependency bất đồng bộ do caller cung cấp. Khi A còn chờ, B có thể ghi lại cả ba field. B tính đúng, nhưng A sau khi tỉnh dậy có thể đọc **subtotal, zone và policy của B** cùng thuế của A. Chúng ta sẽ làm test xác định chính xác sự xen kẽ này.

## 4. Kiểm chứng bằng số: sai khác đến từ đâu?

Với policy ở mục 3, xét hai yêu cầu:

| | Request A | Request B |
| --- | --- | --- |
| Cart | Một sản phẩm 400.000đ, `city` | Một sản phẩm 600.000đ, `remote` |
| Ngưỡng miễn phí | 500.000đ | 500.000đ |
| Thuế từ loader | 10% | 0% |
| Tiền hàng đúng | 400.000đ | 600.000đ |
| Phí vận chuyển đúng | 25.000đ | 0đ |
| Thuế đúng | `floor(425.000 × 10%) = 42.500đ` | 0đ |
| **Tổng đúng** | **467.500đ** | **600.000đ** |

Giả sử trình tự thực thi là:

1. A gọi `prepare(cartA, policy)`, các field chứa **400.000đ, city, policy**.
2. A vào `finish` và chờ Promise trả thuế 10%.
3. B gọi `prepare(cartB, policy)` trên **cùng instance**; các field thành **600.000đ, remote, policy**.
4. B lấy thuế 0%, kết thúc và trả **600.000đ**.
5. Promise của A hoàn thành; A lấy **thuế 10%** nhưng đọc các field **của B**.
6. A trả **660.000đ** thay vì **467.500đ**.

Đây là **lỗi trộn context**, không phải lỗi làm tròn. Dù JavaScript chạy một luồng JavaScript trong event loop thông thường, các continuation qua `await` vẫn có thể **xen kẽ**. Không cần hai CPU thread ghi cùng lúc vào biến mới xảy ra lỗi.

### 4.1. Test cưỡng bức lịch thực thi, không dựa vào thời gian ngẫu nhiên

Để tái hiện ổn định, tạo một Promise chỉ hoàn thành khi test chủ động gọi `resolve`:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(settle => {
    resolve = settle;
  });
  return { promise, resolve };
}
```

Test cho **hợp đồng đúng** dưới đây sẽ **đỏ trên `CheckoutQuoteService` cũ**:

```ts
import { expect, it } from "vitest";
import { CheckoutQuoteService } from "./checkout-quote";

it("không trộn dữ liệu A và B khi hai lượt dùng cùng instance", async () => {
  const service = new CheckoutQuoteService();
  const slowTaxA = deferred<number>();

  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cartA: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };
  const cartB: Cart = {
    lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
    zone: "remote",
  };

  const pendingA = service.quote(
    cartA, policy, () => slowTaxA.promise
  );
  const resultB = await service.quote(
    cartB, policy, async () => 0
  );

  slowTaxA.resolve(10);
  const resultA = await pendingA;

  expect(resultB).toEqual({
    subtotalVnd: 600_000,
    shippingFeeVnd: 0,
    taxVnd: 0,
    totalVnd: 600_000,
  });
  expect(resultA).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});
```

Ở bản trước, kết quả A thực tế có thể là `{subtotalVnd:600000, shippingFeeVnd:0, taxVnd:60000, totalVnd:660000}` theo lịch test đã khóa. **Test đỏ là bằng chứng tái hiện lỗi**, không phải dấu hiệu rằng nên sửa assertion cho khớp implementation sai.

Ví dụ test giả định các type và class được export khi chuyển vào module `checkout-quote.ts`; các snippet trong bài là những phương án đối chiếu, **không sao chép tất cả các định nghĩa trùng tên vào một file**.

### 4.2. Vì sao test tuần tự dễ bỏ sót?

Nếu test luôn `await service.quote(A)` **trước** khi gọi `service.quote(B)`, các field được ghi đè sau khi A đã đọc xong, nên cả hai có thể trả kết quả đúng. Một test chỉ tạo **service mới cho từng ca** cũng không đi qua rủi ro chia sẻ instance.

Do đó, cần phân biệt:

- **Test một lần gọi**: xác nhận công thức nghiệp vụ.
- **Test tái sử dụng**: xác nhận lần gọi sau không thừa hưởng input ngoài ý muốn.
- **Test overlap**: xác nhận các thao tác chồng lấn trên cùng instance không trộn context.
- **Test before-init/partial-init**: xác nhận hợp đồng lỗi hoặc thiết kế không cho tạo trạng thái chưa hợp lệ.

Không kết luận “an toàn đồng thời” chỉ vì test công thức trả đúng trong một lời gọi.

## 5. Refactor phù hợp: dữ liệu trung gian gắn với một invocation

Nếu `subtotal`, `zone` và `policy` chỉ dùng để tính **một** báo giá, không có lý do nghiệp vụ nào đòi chúng nằm trên instance lâu sống. Hãy để chúng thành dữ liệu cục bộ của mỗi lời gọi.

### 5.1. Phiên bản sau: tạo snapshot đầu vào rồi tính kết quả

```ts
type QuoteContext = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

function calculateQuote(
  ctx: QuoteContext,
  taxPercent: number
): CheckoutQuote {
  const shippingFeeVnd = ctx.subtotalVnd >= ctx.freeThresholdVnd
    ? 0
    : ctx.zone === "city" ? ctx.cityFeeVnd : ctx.remoteFeeVnd;

  const taxableVnd = ctx.subtotalVnd + shippingFeeVnd;
  const taxVnd = Math.floor(taxableVnd * taxPercent / 100);

  return {
    subtotalVnd: ctx.subtotalVnd,
    shippingFeeVnd,
    taxVnd,
    totalVnd: taxableVnd + taxVnd,
  };
}

export async function quoteCheckout(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
): Promise<CheckoutQuote> {
  // Giữ dữ liệu cần cho lượt này trước thời điểm await.
  const ctx: QuoteContext = {
    subtotalVnd: cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    ),
    zone: cart.zone,
    freeThresholdVnd: policy.freeThresholdVnd,
    cityFeeVnd: policy.cityFeeVnd,
    remoteFeeVnd: policy.remoteFeeVnd,
  };

  const taxPercent = await loadTaxPercent();
  return calculateQuote(ctx, taxPercent);
}
```

Khác biệt quan trọng:

- Mỗi invocation của `quoteCheckout` có **biến `ctx` riêng**; B không thể gán lại `ctx` của A thông qua service dùng chung.
- Snapshot chứa các **primitive đã chụp**. Nếu caller sửa thuộc tính policy hoặc cart trong lúc A chờ, kết quả A vẫn dùng dữ liệu đã chụp lúc đầu, đúng với hợp đồng giả định của bài.
- Hàm `calculateQuote` là **hàm thuần** đối với input của nó, nên dễ kiểm thử công thức mà không cần dựng service hay điều khiển lifecycle.
- Không còn API `prepare`/`finish` gây phụ thuộc thứ tự ẩn.

**Chú ý về hợp đồng thời điểm đọc:** chụp dữ liệu **trước `await`** là một quyết định rõ ràng. Nếu nghiệp vụ thật yêu cầu lấy chính sách **mới nhất sau khi tải thuế**, thay đổi ấy cần đặc tả/test riêng. Refactor bảo toàn hành vi mong muốn không đồng nghĩa tự động chọn mọi snapshot “càng sớm càng tốt”.

### 5.2. Không nhầm “biến local” với “mọi dữ liệu đều bất biến”

Trong JavaScript, một biến local vẫn có thể giữ **tham chiếu tới object mutable** do caller sở hữu:

```ts
async function unsafeQuote(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
) {
  const heldCart = cart; // Local variable nhưng vẫn là alias.
  await loadTaxPercent();
  return heldCart.lines[0].quantity;
}
```

Nếu object mà `heldCart` trỏ tới bị sửa bởi caller trong lúc chờ, kết quả vẫn thay đổi. Vì vậy, lựa chọn đúng phụ thuộc **loại dữ liệu, ownership và thời điểm cần snapshot**. Trong ví dụ giá, chúng ta tính subtotal và chụp các giá trị số trước khi `await`; với object lồng hoặc Map/Set, cần thiết kế snapshot đủ sâu cho những trường thực sự cần.

### 5.3. Kiểm thử phiên bản sau với cùng lịch xen kẽ

```ts
import { expect, it } from "vitest";
import { quoteCheckout } from "./checkout-quote";

it("mỗi invocation giữ context riêng qua await", async () => {
  const slowTaxA = deferred<number>();
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cartA: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };
  const cartB: Cart = {
    lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
    zone: "remote",
  };

  const pendingA = quoteCheckout(
    cartA, policy, () => slowTaxA.promise
  );
  const resultB = await quoteCheckout(
    cartB, policy, async () => 0
  );

  slowTaxA.resolve(10);
  const resultA = await pendingA;

  expect(resultB.totalVnd).toBe(600_000);
  expect(resultA).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});

it("giữ phí ở hai phía ngưỡng miễn phí", async () => {
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };

  const justBelow = await quoteCheckout({
    lines: [{ unitPriceVnd: 499_999, quantity: 1 }],
    zone: "city",
  }, policy, async () => 0);
  expect(justBelow.totalVnd).toBe(524_999);

  const atThreshold = await quoteCheckout({
    lines: [{ unitPriceVnd: 500_000, quantity: 1 }],
    zone: "remote",
  }, policy, async () => 0);
  expect(atThreshold.totalVnd).toBe(500_000);
});
```

Hàm `deferred` ở test này là helper được định nghĩa ở mục 4.1; khi dùng thực tế, đặt helper đó trong cùng file test hoặc một test utility do nhóm quản lý. Các type và hàm được giả định đã export thích hợp.

Test overlap xanh ở phiên bản này vì mỗi lượt có **ngữ cảnh đầu vào riêng**. Các test về biên bảo vệ phép so sánh `>=` và phí, để không vô tình sửa nghiệp vụ trong lúc xóa trường tạm.

## 6. Khi thuật toán nhiều bước: Method Object có vòng đời riêng

Đôi khi một thuật toán thực sự có nhiều bước và nhiều biến trung gian; nhồi tất cả vào một hàm rất dài có thể tạo *Long Method*. Có thể dùng **Replace Method with Method Object** hoặc một đối tượng **theo một lượt xử lý** thay vì đặt field tạm lên service lâu sống.

Ví dụ nếu vẫn muốn gom thuật toán theo object:

```ts
class QuoteRun {
  private readonly ctx: QuoteContext;

  constructor(cart: Cart, policy: ShippingPolicy) {
    this.ctx = {
      subtotalVnd: cart.lines.reduce(
        (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
      ),
      zone: cart.zone,
      freeThresholdVnd: policy.freeThresholdVnd,
      cityFeeVnd: policy.cityFeeVnd,
      remoteFeeVnd: policy.remoteFeeVnd,
    };
  }

  async execute(loadTaxPercent: LoadTaxPercent): Promise<CheckoutQuote> {
    const taxPercent = await loadTaxPercent();
    return calculateQuote(this.ctx, taxPercent);
  }
}

async function quoteUsingRunObject(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
): Promise<CheckoutQuote> {
  const run = new QuoteRun(cart, policy); // Mới cho mỗi lượt.
  return run.execute(loadTaxPercent);
}
```

`QuoteRun` chỉ tồn tại cho **một lượt**, giữ context đã chụp và không ghi đè khi request khác đến. Các đoạn này dùng lại `QuoteContext` và `calculateQuote` của mục 5, thay vì định nghĩa hai thuật toán khác nhau.

Nhưng **Method Object không phải bước bắt buộc**: nếu thuật toán ngắn và biến local là đủ, tạo class mới chỉ tăng indirection. Nếu dùng Method Object, đảm bảo instance **không bị đặt vào một singleton hoặc cache rồi tái sử dụng không đúng mục đích**; làm vậy sẽ đưa rủi ro Temporary Field trở lại.

### Một lưu ý về đối tượng có method được gọi nhiều lần

`QuoteRun.execute` ở ví dụ trên hiện có thể được gọi lại và mỗi lần hỏi `loadTaxPercent`. Nếu hợp đồng thực yêu cầu **chỉ execute một lần** (ví dụ tạo giao dịch hoặc xuất hóa đơn có side effect), cần biểu diễn và kiểm tra điều kiện đó hoặc giữ instance bên trong hàm tạo/run không để caller gọi tùy ý. Không suy rằng “mỗi request một object” tự động tạo tính one-shot hoặc idempotent.

## 7. Phân biệt Temporary Field với trạng thái hợp lệ theo vòng đời

Một số field chỉ được gán ở một thời điểm **vì đối tượng thật sự có vòng đời**. Ví dụ một kết nối bắt đầu ở trạng thái `disconnected` rồi chuyển sang `connected`; một đơn hàng chuyển từ `draft` sang `submitted`. Không thể đơn giản thay mọi field này thành local.

### 7.1. Có state machine, hãy làm state hợp lệ rõ ràng

```ts
type DraftInvoice = Readonly<{
  kind: "draft";
  lineItems: readonly string[];
}>;

type IssuedInvoice = Readonly<{
  kind: "issued";
  lineItems: readonly string[];
  issuedAt: Date;
  invoiceNumber: string;
}>;

type InvoiceState = DraftInvoice | IssuedInvoice;
```

Ở mô hình này, `invoiceNumber` chỉ tồn tại với trạng thái `issued` và điều đó được **biểu diễn bằng discriminated union**. Đây không còn là một field `invoiceNumber?: string` với nhiều phương thức âm thầm giả định nó đã được gán.

Tuy nhiên, mô hình trạng thái trên mới thể hiện **hình dạng dữ liệu**. Quy tắc phát hành hóa đơn, tạo số, transaction và quyền sửa vẫn cần đặt ở owner thích hợp; không chỉ đổi TypeScript type là giải quyết toàn bộ invariant runtime.

### 7.2. Cache/lazy initialization không đương nhiên sai

```ts
class Catalog {
  private cachedCount: number | undefined;

  constructor(private readonly items: readonly string[]) {}

  count(): number {
    if (this.cachedCount === undefined) {
      this.cachedCount = this.items.length;
    }
    return this.cachedCount;
  }
}
```

`cachedCount` có thể hợp lệ vì nó là **cache của trạng thái bất biến trong vòng đời catalog**. Nhưng nếu `items` thay đổi được thông qua một alias hay method khác, cache có thể cũ; nếu tính toán cache bất đồng bộ có side effect, cần thêm ranh giới concurrency và lỗi.

Để đánh giá một field được khởi tạo muộn, hãy hỏi: **“Nó biểu diễn một sự thật lâu dài của instance, hay chỉ là dữ liệu công việc của lượt gọi gần nhất?”** Đó là khác biệt quan trọng hơn việc field có `undefined` ban đầu.

### 7.3. Resource khởi tạo bất đồng bộ

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

async function createInventoryService(
  connect: () => Promise<InventoryGateway>
) {
  const gateway = await connect();
  return {
    reserveStock(sku: string, quantity: number) {
      return gateway.reserve(sku, quantity);
    },
  };
}
```

Ở đây dependency được tạo xong **trước khi service có thể được trả ra**. Điều đó loại bỏ API “tạo service rồi nhớ gọi `initialize` trước `reserveStock`” khỏi đường dùng thông thường. Nhưng nếu gateway có thể bị ngắt kết nối hoặc cần đóng khi shutdown, vòng đời tài nguyên vẫn phải được quản lý; nó là **trách nhiệm thật**, không phải mọi field sau init đều là smell.

## 8. Vì sao reset field sau mỗi lần chạy không đủ?

Một cách sửa hay gặp là:

```ts
class QuoteServiceWithReset {
  private currentContext: QuoteContext | undefined;

  async quote(
    cart: Cart,
    policy: ShippingPolicy,
    loadTaxPercent: LoadTaxPercent
  ): Promise<CheckoutQuote> {
    this.currentContext = {
      subtotalVnd: cart.lines.reduce(
        (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
      ),
      zone: cart.zone,
      freeThresholdVnd: policy.freeThresholdVnd,
      cityFeeVnd: policy.cityFeeVnd,
      remoteFeeVnd: policy.remoteFeeVnd,
    };

    try {
      const taxPercent = await loadTaxPercent();
      if (!this.currentContext) {
        throw new Error("Prepared context was cleared");
      }
      return calculateQuote(this.currentContext, taxPercent);
    } finally {
      this.currentContext = undefined;
    }
  }
}
```

Ví dụ này dùng lại `QuoteContext` và `calculateQuote` ở mục 5. Nó diễn đạt cách sửa thường được đề xuất: “đưa context lên field, rồi clear ở `finally` là xong”. Đoạn code hợp lệ về cú pháp nhưng **chưa an toàn khi một instance phục vụ hai lượt chồng lấn**.

Vấn đề vẫn còn khi hai lượt xen kẽ:

1. A ghi `currentContext = A` rồi chờ `loadTaxPercent`.
2. B ghi `currentContext = B` và được trả thuế sớm; B hoàn thành rồi chạy `finally` và **xóa field**.
3. A tiếp tục, thấy `currentContext` đã bị xóa và ném lỗi. Nếu A tiếp tục trước lúc B clear thì A có thể đọc **context của B**.

Với test tuần tự, `finally` giúp hạn chế stale state khi chạy lượt sau. **Với instance dùng chung giữa các lượt chồng lấn, clear không phải cách cô lập context.**

Một biến thể khác là đặt một khóa **mutex** để serialize các lần gọi. Điều này có thể cần thiết nếu object thật sự sở hữu một tài nguyên chỉ cho phép một thao tác tại một thời điểm. Nhưng serialize một phép tính thuần chỉ để bảo vệ field tạm thường là tăng ràng buộc không cần thiết; biến local hoặc đối tượng theo lượt thường rõ và dễ test hơn.

### Không vô tình sửa kiểu lỗi khi “sửa race”

Nếu bản cũ có lỗi `Call prepare before finish`, phiên bản mới không còn `finish` public có thể loại bỏ hẳn điều kiện gọi sai thứ tự. Đó là thay đổi API có thể hợp lý khi code nội bộ, nhưng với **public consumer** phải có kế hoạch chuyển. Không tuyên bố “hoàn toàn tương thích” chỉ vì kết quả các báo giá hợp lệ giống nhau.

## 9. Khi nào phải kiểm chứng chuyện “đồng thời”?

Không phải mọi object có Temporary Field đều dùng chung giữa request. Cần tìm **scope thật**:

| Cách tạo và giữ instance | Có khả năng xen kẽ? | Điều phải xác nhận |
| --- | --- | --- |
| `new Quoter()` ngay trong một lời gọi, không thoát khỏi scope | Thường chỉ thuộc một lượt. | Object có bị truyền vào callback khác hoặc tái sử dụng không? |
| Singleton được tạo lúc bootstrap | Nhiều caller có thể dùng cùng instance. | Có field per-request hay state mutable không? |
| DI container scope `singleton` | Có thể chia sẻ trên nhiều request. | Những field nào chỉ hợp lệ cho một request? |
| DI container scope `request` | Mỗi request có instance riêng theo contract framework. | Một request có nhiều thao tác chồng lấn trên cùng instance không? |
| Worker pool / object pool | Instance được tái sử dụng sau khi tác vụ kết thúc. | Có reset đầy đủ và cơ chế đảm bảo không dùng đồng thời không? |
| Component UI giữ instance lâu sống | Các event có thể gọi hàm nhiều lần. | Có callback hoặc Promise cũ hoàn thành muộn không? |
| Job scheduler chạy chồng lượt | Có thể bắt đầu lượt sau trước khi lượt trước xong. | Có khóa, instance theo job hoặc cơ chế idempotency không? |

**Không khẳng định mọi singleton đều sai.** Một HTTP client hoặc connection pool dùng chung có thể được thiết kế cho concurrency. Mùi mã nằm ở việc **đặt dữ liệu trung gian của một thao tác vào trường dùng chung không có ranh giới**, chứ không phải cách gọi tên scope.

### Xen kẽ trong JavaScript và song song thực sự

Với Node.js/JavaScript, hai thao tác bất đồng bộ trên cùng event loop thường xen kẽ ở các điểm nhường quyền như `await`; đây đã đủ để làm sai nếu cùng sửa field. Trong các môi trường có worker threads hoặc nhiều tiến trình, đối tượng JavaScript thông thường **không tự động được chia sẻ trực tiếp qua tiến trình**, nhưng tài nguyên bên ngoài như database/cache vẫn có thể bị các worker dùng chung. Không nên gộp tất cả lỗi đồng thời thành một cơ chế.

Nếu có đồng thời thực trên shared memory hoặc database, còn cần xem transaction, locking và visibility; biến local chỉ giải quyết **dữ liệu tạm của invocation**, không thay thế chiến lược đồng bộ hóa tài nguyên ngoài.

## 10. Thu thập bằng chứng: field nào là “trường tạm”?

Khi nhận thấy class có nhiều field không phải trạng thái nghiệp vụ, đừng bắt đầu xóa. Lập bảng:

| Field ứng viên | Ai ghi? | Ai đọc? | Hợp lệ từ khi nào? | Phải tồn tại tới khi nào? |
| --- | --- | --- | --- | --- |
| `scratchSubtotalVnd` | `prepare(cart)` | `finish()` | Sau `prepare` | Chỉ lượt quote hiện tại |
| `scratchZone` | `prepare(cart)` | `finish()` | Sau `prepare` | Chỉ lượt quote hiện tại |
| `scratchPolicy` | `prepare(cart, policy)` | `finish()` | Sau `prepare` | Chỉ lượt quote hiện tại |
| `orderStatus` | Command nghiệp vụ | Query, workflow | Từ khi tạo order | Suốt vòng đời order |
| `cachedCount` | Lần tính count đầu | Các lần đọc sau | Khi cache đã tính | Tới khi dữ liệu nguồn thay đổi |
| `connection` | Bootstrap | Phương thức I/O | Sau kết nối thành công | Tới shutdown/đổi connection |

Ba hàng đầu là ứng viên mạnh vì dữ liệu thuộc **một lượt quote**, nhưng đang bị gắn với object có thể sống qua nhiều lượt.

### Dấu hiệu trong code review

- Field chỉ được gán trong `prepare`, `calculatePartOne` hoặc `initForRequest`.
- Nhiều method có câu `if (this.field === undefined) throw ...`.
- Class có `reset`, `clear`, `cleanup` để “giữ object sạch” giữa các lần dùng.
- Method không nhận input cần thiết mà phụ thuộc vào một method khác đã chạy trước.
- Bug chỉ xuất hiện khi dùng lại instance hoặc gọi hai request chồng lấn.
- Test bắt buộc phải dùng `beforeEach` để gọi initializer thay vì mỗi test tự tạo input hợp lệ.
- Việc tách một *Long Method* đã đưa biến cục bộ lên instance field chỉ để các method con truy cập được.

**Một dấu hiệu riêng lẻ không đủ.** `reset` có thể là phần hợp lệ của parser stateful hay pool, và check `undefined` có thể là bất biến có chủ đích. Hãy đọc **lý do tồn tại, ownership và phương thức sử dụng thật**.

### Phân biệt code smell và metric

Một analyzer báo “field được dùng ở một phương thức” hay “field chỉ được gán trong constructor/một method” có thể giúp khoanh vùng, nhưng không thể chứng minh tính tạm thời. **Giá trị phân loại nằm ở thời gian hợp lệ của dữ liệu so với vòng đời instance**, cùng bằng chứng lỗi hoặc chi phí bảo trì. Chỉ số như số trường optional, số caller của initializer, số lần `reset` hoặc tần suất bug do reuse chỉ là tín hiệu.

## 11. Chiến lược kiểm thử theo ma trận ba chiều

Thay vì chỉ test kết quả hàm trong điều kiện lý tưởng, hãy mô tả **hợp đồng của mỗi trạng thái và lịch sử lời gọi**.

| Nhóm test | Cách thực hiện | Kết quả cần bảo vệ |
| --- | --- | --- |
| **Before-init** | Gọi method trước `prepare` hoặc trước dependency sẵn sàng. | Thông báo lỗi rõ hoặc API ngăn tạo trạng thái sai. |
| **Partial-init** | Chạy nhánh khởi tạo chỉ gán một phần field. | Không cho xử lý một context chắp vá. |
| **Single invocation** | Một cart, một policy, một thuế. | Tính đúng subtotal, shipping, tax và total. |
| **Sequential reuse** | A → B → A trên cùng instance. | Kết quả A lần cuối không bị nhiễm dữ liệu B. |
| **Repeated finish** | Gọi `finish` nhiều lần sau một `prepare`. | Tuân thủ quy tắc one-shot hoặc idempotent đã được xác nhận. |
| **Overlapping calls** | A chờ Promise; B hoàn thành; A tiếp tục. | Không trộn dữ liệu giữa hai lượt. |
| **Failure then retry** | Loader thuế ném lỗi rồi request sau thực hiện lại. | Không giữ state lỗi hoặc đánh tráo dữ liệu. |
| **Different policies** | Hai request khác nhau với các ngưỡng/đơn vị rõ. | Không rò policy/tenant qua instance. |
| **Input mutation** | Caller đổi cart/policy khi A đang `await`. | Tuân thủ thời điểm snapshot hoặc cập nhật được định nghĩa. |

Khi test concurrency, ưu tiên **deferred Promise, fake dependency và barrier điều khiển được** hơn là `setTimeout` rồi hy vọng race xuất hiện. Một test “ngẫu nhiên đỏ một lần” rất khó dùng để chứng minh đã sửa.

### 11.1. Test cho lỗi before-init

```ts
import { expect, it } from "vitest";

it("finish báo lỗi rõ nếu chưa prepare", async () => {
  const service = new CheckoutQuoteService();
  await expect(service.finish(async () => 10))
    .rejects.toThrow("Call prepare before finish");
});
```

Test này kiểm tra **hợp đồng của phiên bản cũ**. Ở phiên bản mới `quoteCheckout`, không còn method `finish` công khai để gọi trước init. Vì vậy, khi thay API cần **chuyển hoặc xóa test theo quyết định thiết kế**, không giữ một test kiểm tra hành vi đã bị loại bỏ như thể đó là bug.

### 11.2. Test lỗi loader và khả năng retry

```ts
import { expect, it } from "vitest";
import { quoteCheckout } from "./checkout-quote";

it("lỗi tải thuế không làm nhiễm một lần báo giá khác", async () => {
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cart: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };

  await expect(quoteCheckout(cart, policy, async () => {
    throw new Error("Tax service unavailable");
  })).rejects.toThrow("Tax service unavailable");

  const next = await quoteCheckout(cart, policy, async () => 10);
  expect(next.totalVnd).toBe(467_500);
});
```

Test bảo vệ cách **propagate lỗi loader** và tính độc lập của lần gọi sau trong ví dụ. Nó không bao quát timeout, cancellation hoặc việc thuế thực sự được tính tại nơi nào trong hệ thống production.

### 11.3. Kiểm chứng snapshot input khi có `await`

```ts
it("định nghĩa rõ snapshot giá từ lúc bắt đầu quote", async () => {
  const pendingTax = deferred<number>();
  const mutablePolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city" as const,
  };

  const pendingQuote = quoteCheckout(
    cart, mutablePolicy, () => pendingTax.promise
  );

  // Bên ngoài sửa object cũ sau khi quote đã đọc đầu vào.
  mutablePolicy.freeThresholdVnd = 300_000;
  cart.lines[0].unitPriceVnd = 600_000;

  pendingTax.resolve(10);
  const result = await pendingQuote;

  expect(result).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});
```

Ví dụ cố tình dùng object mutable tại caller để chứng minh việc **chụp các primitive** trong `quoteCheckout` trước `await`. Nếu contract hiện hành yêu cầu tính giá theo phiên bản dữ liệu tại thời điểm commit, test này cần được thay bằng quy tắc nhất quán đúng nghiệp vụ. **Tránh tuyên bố snapshot local có thể tự ngăn mọi race trên database hoặc những object lồng chưa được sao chép.**

## 12. Lỗi phổ biến khi sửa Temporary Field

**Chỉ gán giá trị mặc định để hết `undefined`.** Gán `0` cho `scratchSubtotal` có thể làm method chạy trước init mà không báo lỗi, nhưng không làm kết quả có ngữ nghĩa đúng. Default phải đến từ hợp đồng, không dùng để che missing lifecycle.

**Chỉ reset trong `finally`.** Có thể giảm state cũ khi chạy tuần tự nhưng một lượt B có thể clear field mà A còn đang chờ. Reset không tạo cô lập invocation.

**Đặt một mutex quanh mọi phép tính.** Khóa có thể đúng nếu object sở hữu tài nguyên thực sự không cho dùng đồng thời; với hàm thuần, nó thường thay một lỗi thiết kế bằng ràng buộc tuần tự không cần thiết.

**Dùng singleton để chứa biến trung gian.** Singleton làm các trường theo request trở thành điểm chia sẻ toàn ứng dụng. Chuyển từ local sang singleton field để “tách method” có thể tạo thêm *Global Data* và *Mutable Data*.

**Dùng `Readonly` như khóa runtime.** `Readonly<T>` chỉ có hiệu lực khi type-check; alias mutable hoặc JavaScript vẫn có thể thay object. Nếu cần snapshot, xác định rõ độ sâu và thời điểm.

**Nghĩ rằng “async một luồng thì không có race”.** Trên một event loop, `await` cho phép request khác sửa field trước khi continuation chạy lại.

**Đưa mọi field lên đối tượng theo lượt rồi lại lưu nó lâu dài.** Method Object chỉ giúp khi **scope instance khớp scope thao tác**. Nếu giữ nó trong cache/singleton, Temporary Field có thể trở lại.

**Đổi thời điểm lấy dữ liệu mà không kiểm tra nghiệp vụ.** Snapshot trước `await` và đọc dữ liệu mới nhất sau `await` có thể cho các kết quả khác nhau; phải dựa vào contract và yêu cầu consistency.

**Xóa trường hợp lỗi không đúng ranh giới tương thích.** Với public API hai pha, việc thay bằng hàm một pha có thể là cải thiện nhưng cần migration, deprecation hoặc adapter thay vì đổi chữ ký đột ngột.

**Bỏ qua lỗi ở phần side effect.** Một workflow gửi email hoặc ghi đơn có thể đã làm xong bước ngoài trước khi ném lỗi. Đưa biến tạm về local không tự giải quyết transaction, retry hay idempotency.

**Test chỉ số tiền cuối cùng.** Một phép tính có thể đúng khi chạy riêng nhưng sai dưới overlap hoặc khi input bị thay giữa chừng; phải bảo vệ đúng các mối nguy của state.

## 13. Bài tập thực hành: bộ xuất báo cáo có field của lượt trước

Một service xuất CSV có hai pha:

```ts
type ReportRow = Readonly<{
  orderId: string;
  totalVnd: number;
}>;

class ReportExporter {
  private currentRows: readonly ReportRow[] | undefined;

  prepare(rows: readonly ReportRow[]): void {
    this.currentRows = rows;
  }

  async render(
    loadHeader: () => Promise<string>
  ): Promise<string> {
    if (!this.currentRows) throw new Error("Not prepared");
    const header = await loadHeader();

    // Đọc this.currentRows sau await.
    const rows = this.currentRows;
    if (!rows) throw new Error("State unavailable");

    return [
      header,
      ...rows.map(row => row.orderId + "," + row.totalVnd),
    ].join("\n");
  }
}
```

Giả định sản phẩm: mỗi lần xuất báo cáo nhận một **danh sách hàng riêng**, header do dependency tải bất đồng bộ, và hai lượt xuất có thể chồng lấn trên service dùng chung. Dữ liệu ID trong ví dụ không chứa dấu phẩy, dấu nháy kép hay xuống dòng; **đây chỉ là bài tập về lifecycle**, không phải implementation CSV production an toàn cho dữ liệu tùy ý.

### Câu hỏi

1. Trường nào là ứng viên Temporary Field? Tại sao nó không thuộc vòng đời lâu dài của exporter?
2. Nếu gọi `render` trước `prepare` thì chuyện gì xảy ra? Nếu gọi `render` lần nữa sau một báo cáo, chuyện gì có thể xảy ra?
3. Nếu A chuẩn bị dòng `A-01` rồi chờ header, B chuẩn bị `B-02` và kết thúc trước, A sẽ xuất dữ liệu nào?
4. Đề xuất API nhỏ nhất không phụ thuộc thứ tự `prepare → render` và có thể xử lý hai lượt xen kẽ.
5. Nếu dữ liệu hàng được caller thay đổi qua alias trong lúc `await`, chỉ chuyển `currentRows` thành biến local có đủ không?
6. Viết test chồng lấn không dùng sleep/timing ngẫu nhiên.
7. Khi nào vẫn nên giữ một object `ReportRun` thay vì chỉ hàm?

### Gợi ý hướng giải

`currentRows` chỉ có ý nghĩa cho **một** lần xuất. API hiện tại cho phép gọi `render` sai thứ tự, và giữ danh sách của lần trước sau khi báo cáo kết thúc. Nếu A đang chờ `loadHeader`, B có thể ghi đè `currentRows`; A khi tiếp tục sẽ xuất **hàng của B nhưng header của A**.

Một phiên bản đơn giản:

```ts
async function renderReport(
  rows: readonly ReportRow[],
  loadHeader: () => Promise<string>
): Promise<string> {
  // Snapshot các primitive cần để tạo báo cáo.
  const rowData = rows.map(row => ({
    orderId: row.orderId,
    totalVnd: row.totalVnd,
  }));

  const header = await loadHeader();
  return [
    header,
    ...rowData.map(row => row.orderId + "," + row.totalVnd),
  ].join("\n");
}
```

Hàm này không giữ field của lượt trước. Việc sao chép mỗi record sang hai giá trị primitive trước `await` còn giúp xác định rõ **snapshot dữ liệu** dùng cho báo cáo. Nếu ReportRow có object lồng hoặc cần truy xuất dữ liệu mới nhất khi xuất, phải xem lại thiết kế snapshot.

### Test kiểm chứng hai lượt chồng lấn

```ts
import { expect, it } from "vitest";

it("mỗi lần renderReport giữ đúng rows của mình", async () => {
  const headerForA = deferred<string>();

  const pendingA = renderReport(
    [{ orderId: "A-01", totalVnd: 100_000 }],
    () => headerForA.promise
  );
  const resultB = await renderReport(
    [{ orderId: "B-02", totalVnd: 200_000 }],
    async () => "header-B"
  );

  headerForA.resolve("header-A");
  const resultA = await pendingA;

  expect(resultB).toBe("header-B\nB-02,200000");
  expect(resultA).toBe("header-A\nA-01,100000");
});
```

Helper `deferred` đã được giới thiệu ở mục 4. Trong dự án thực, test cần khai báo hoặc import helper, và nên bổ sung kiểm thử escaping/encoding CSV theo contract riêng. Nếu việc tạo báo cáo gồm nhiều bước có invariant, resource hoặc cấu hình phức tạp, một **ReportRun được tạo riêng cho mỗi lượt** có thể đúng; điều cần tránh là một exporter lâu sống giữ `currentRows` của mọi lượt.

## 14. Checklist review: khởi tạo, tái sử dụng và đồng thời

Trước khi giữ một field chỉ dùng ở vài method, hãy trả lời:

1. **Field mang ý nghĩa cho cả vòng đời object hay chỉ cho một lần xử lý?** Có thể đặt tên một lượt/operation sở hữu nó không?
2. **Ai ghi, ai đọc field?** Có bảng writer–reader và thứ tự bắt buộc giữa các method chưa?
3. **Có thể gọi method trước khởi tạo không?** Điều kiện ấy được thể hiện trong API, factory hoặc state machine chưa?
4. **Có nhánh nào khởi tạo thiếu field không?** Một exception hoặc return sớm có để object ở trạng thái chắp vá?
5. **Sau khi hoàn tất, dữ liệu còn được dùng có chủ đích không?** Hay lần sau có thể thừa hưởng giá trị cũ?
6. **Nếu gọi A → B → A với cùng instance, kết quả có đúng không?** Đã test đúng dữ liệu và policy khác nhau?
7. **Có `await`, callback hoặc event nào cho phép thao tác chồng lấn không?** Lượt A có thể đọc field mà B vừa ghi?
8. **Scope thực của instance là gì?** Tạo mới mỗi invocation, request-scoped, singleton, UI component hay object pool?
9. **Reset trong `finally` có tạo vấn đề mới không?** Có lượt khác còn đang dùng field khi clear?
10. **Có thể chuyển biến thành local hoặc kết quả tường minh không?** Nếu thuật toán phức tạp, một Method Object **theo lượt** có phù hợp hơn không?
11. **Dữ liệu local có còn tham chiếu tới object mutable của caller không?** Snapshot cần sâu đến mức nào?
12. **Thời điểm snapshot có hợp đồng không?** Lấy trước hay sau I/O có ảnh hưởng nghiệp vụ và transaction?
13. **Field là cache/lifecycle state thật không?** Nếu có, ai quản lý invalidation, lỗi, khởi tạo và đóng tài nguyên?
14. **Test có tái hiện được lỗi lịch sử không?** Có kiểm tra before-init, reuse, overlap, error/retry và trường hợp biên?
15. **Public API và side effect có được bảo vệ không?** Có đang đổi chữ ký, thứ tự lỗi hoặc tính idempotent trong lúc refactor?
16. **Đã biết điểm dừng chưa?** Mục tiêu là cô lập state của mỗi operation, không phải xóa toàn bộ field trong thiết kế.

**Kết luận:** Một *Temporary Field* đáng nghi khi **dữ liệu của một lượt xử lý bị lưu trên đối tượng có thể được dùng cho nhiều lượt**. Kiểm tra khởi tạo là cần thiết nhưng chưa đủ: phải hỏi object được **tái sử dụng** ra sao và có hai lượt nào **xen kẽ** qua `await` hoặc callback hay không. Hãy xác minh bằng bản đồ vòng đời, writer–reader và test điều khiển thứ tự; sau đó ưu tiên biến local, snapshot tường minh hoặc đối tượng có vòng đời đúng bằng một operation. Giữ field trạng thái thật khi có invariant và owner rõ ràng — mục tiêu là **loại bỏ phụ thuộc thời điểm và rò dữ liệu ngoài ý muốn**, chứ không phải cấm state.
