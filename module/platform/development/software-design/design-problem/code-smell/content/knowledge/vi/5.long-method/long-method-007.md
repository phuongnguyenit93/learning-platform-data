# Xử lý dữ liệu trung gian và phạm vi biến khi tách hàm

Một phương thức dài (*Long Method*) thường không chỉ chứa nhiều câu lệnh. Các bước xử lý trong đó còn dùng chung biến tạm, sửa đi sửa lại một giá trị hoặc phụ thuộc vào kết quả được tạo ở các đoạn trước. Khi áp dụng **Extract Function/Extract Method**, khó khăn thực sự là xác định **dữ liệu nào phải đi qua ranh giới hàm**, **biến nào nên ở lại**, và **trạng thái nào tuyệt đối không được vô tình thay đổi**.

Trong chương **Hàm quá dài** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, nội dung này giúp người học nhận diện rủi ro về trách nhiệm và khả năng bảo trì, quan sát ngữ cảnh, dùng test và chỉ số hợp lý, rồi chọn cách refactoring phù hợp. Một đoạn mã có nhiều biến trung gian chưa chắc là lỗi; nhưng nếu người sửa phải lần theo hàng loạt phép gán mới hiểu một quy tắc, đó là tín hiệu nên điều tra.

**Mục tiêu sau bài học:** nhận biết đầu vào/đầu ra của một khối lệnh, quyết định khi nào trả một giá trị hoặc một cấu trúc kết quả, phân biệt biến cục bộ với trạng thái chia sẻ, tránh những lỗi do thay đổi phạm vi biến, thứ tự xử lý và tác dụng phụ khi tách hàm.

## 1. Vì sao dữ liệu trung gian làm Extract Function khó?

Xét một hàm tính tổng đơn hàng. Trong cùng một phạm vi có thể xuất hiện:

- `subtotal`: tổng tiền hàng, sinh ở bước đầu và được nhiều bước sau sử dụng.
- `tierDiscount`: mức giảm giá hội viên được tính dựa trên `subtotal`.
- `afterTier`: số tiền sau giảm hội viên, là đầu vào của mã giảm giá.
- `couponDiscount`: mức giảm mã ưu đãi, phụ thuộc `afterTier`.
- `afterDiscount`: số tiền sau tất cả giảm giá, dùng tính phí vận chuyển.
- `shippingFee` và `total`: các giá trị cuối được trả về.

Khi tách riêng khối tính giảm giá, một số biến cần được đưa **vào** hàm mới, một số cần được đưa **ra** để phần còn lại tiếp tục dùng. Nếu ta tách đoạn mã theo số dòng mà không phân tích luồng dữ liệu, những lỗi thường gặp là biến ngoài phạm vi, tham số bị gán nhưng caller không nhận giá trị mới, dùng sai trạng thái trung gian hoặc đảo thứ tự công thức.

### Bốn vai trò của biến tại ranh giới cần tách

| Vai trò | Dấu hiệu | Khi tách hàm nên làm gì? |
| --- | --- | --- |
| **Input** | Được đọc trong khối, nhưng được tạo ở ngoài khối. | Truyền giá trị/đối tượng cần thiết qua tham số hoặc lấy từ dependency đã được xác định rõ. |
| **Output** | Được tính/ghi trong khối, rồi được dùng tiếp ở ngoài. | Trả về bằng `return`; nếu có nhiều giá trị liên quan, cân nhắc đối tượng kết quả có tên trường. |
| **Local-only** | Được khai báo và sử dụng hoàn toàn trong khối. | Giữ thành biến cục bộ bên trong hàm mới, không đưa ra giao diện. |
| **Shared state/side effect** | Khối sửa object bên ngoài, field của lớp, database, log hoặc gửi sự kiện. | Ghi rõ tác động và hợp đồng; có thể cần tách phần tính toán khỏi phần thay đổi trạng thái trước khi trích xuất. |

Một biến có thể vừa là **input vừa là output** nếu khối nhận giá trị hiện tại rồi cập nhật nó. Với kiểu số/chuỗi trong JavaScript và TypeScript, thay đổi tham số cục bộ không làm biến của caller tự đổi. Với object, thay đổi thuộc tính có thể tác động tới object mà caller cùng tham chiếu; hai cơ chế này cần phân biệt.

## 2. Lập bản đồ phụ thuộc trước khi chọn ranh giới hàm

Hãy đọc đoạn cần tách từ trên xuống, ghi mọi biến được **đọc** và **ghi**, kể cả ở helper được gọi. Một bảng nhỏ thường đã đủ:

| Dữ liệu | Được tạo ở đâu? | Được dùng ở đâu? | Ý nghĩa khi tách khối giảm giá |
| --- | --- | --- | --- |
| `subtotal` | Khối cộng tiền hàng | Khối giảm giá, phần kết quả | **Input** cho hàm giảm giá |
| `membership`, `couponPercent` | Đầu vào nghiệp vụ | Khối giảm giá | **Input** cho hàm giảm giá |
| `afterTier` | Giữa khối giảm giá | Để tính mã giảm giá | **Local-only** |
| `tierDiscount`, `couponDiscount` | Khối giảm giá | Phần kết quả trả về | **Output** |
| `afterDiscount` | Cuối khối giảm giá | Tính phí giao hàng và phần kết quả | **Output** |
| `shippingFee` | Sau khối giảm giá | Tính `total` và phần kết quả | **Không thuộc** khối được tách |

Đây là một **sơ đồ luồng dữ liệu** của ca ví dụ:

```mermaid
flowchart LR
    A["items"] --> B["subtotal"]
    B --> C["tierDiscount"]
    M["membership"] --> C
    B --> D["afterTier"]
    C --> D
    D --> E["couponDiscount"]
    P["couponPercent"] --> E
    D --> F["afterDiscount"]
    E --> F
    F --> G["shippingFee"]
    F --> H["total"]
    G --> H
```

Ranh giới phù hợp bao quanh các bước từ `tierDiscount` đến `afterDiscount`: đầu vào ít, các phép tính liên quan một quy tắc, và đầu ra có ý nghĩa. Ngược lại, tách cả phí giao hàng vào cùng hàm giảm giá có thể trộn hai trách nhiệm vì việc tính phí có quy tắc và tốc độ thay đổi riêng.

**Không cần vẽ sơ đồ cho mọi đoạn mã.** Với hàm đơn giản, đọc theo vai trò input/output/local-only là đủ. Dùng sơ đồ khi nhiều phép gán và nhánh khiến thứ tự phụ thuộc khó nhìn.

## 3. Ví dụ từng bước: tách khối giảm giá khỏi một phương thức dài

Giả sử hệ thống có quy tắc sau:

1. Tổng tiền hàng bằng tổng `đơn giá × số lượng`, tính bằng số nguyên đồng Việt Nam.
2. Hội viên `gold` giảm 5% trên tổng tiền hàng, làm tròn xuống đến đồng.
3. Mã giảm giá giảm `couponPercent` phần trăm **trên số tiền sau giảm hội viên**, cũng làm tròn xuống.
4. Nếu số tiền sau giảm giá từ 500.000đ trở lên thì miễn phí giao hàng, nếu không phí là 30.000đ.
5. Đầu vào hợp lệ được kiểm tra trước khi gọi: đơn giá, số lượng không âm, tổng số tiền nằm trong miền số nguyên an toàn của JavaScript, `couponPercent` là số nguyên từ 0 đến 100.

Chữ ký và hành vi trả về là hợp đồng hiện tại. Trong bước refactoring, **không đổi quy tắc, thứ tự, cách làm tròn hoặc ngưỡng vận chuyển**.

### 3.1. Mã trước khi tách

```ts
type Membership = "regular" | "gold";

type LineItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type OrderInput = Readonly<{
  items: readonly LineItem[];
  membership: Membership;
  couponPercent: number;
}>;

type OrderQuote = Readonly<{
  subtotalVnd: number;
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

function quoteOrder(input: OrderInput): OrderQuote {
  let subtotalVnd = 0;
  for (const item of input.items) {
    subtotalVnd += item.unitPriceVnd * item.quantity;
  }

  let tierDiscountVnd = 0;
  if (input.membership === "gold") {
    tierDiscountVnd = Math.floor(subtotalVnd * 0.05);
  }

  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * input.couponPercent / 100
  );
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;

  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}
```

Phương thức này vẫn có thể hiểu được, nhưng khi số loại ưu đãi và điều kiện tăng lên, khối giảm giá sẽ dài ra. Bài toán không phải “hàm có quá nhiều dòng” theo một ngưỡng cố định; rủi ro là **hai trách nhiệm tính giảm giá và vận chuyển đang trộn trong một luồng biến trung gian**.

### 3.2. Xác định đầu vào và đầu ra trước khi sửa

Đoạn cần tách bắt đầu ở `let tierDiscountVnd = 0` và kết thúc ở `const afterDiscountVnd = ...`.

- **Input:** `subtotalVnd`, `input.membership`, `input.couponPercent`.
- **Output:** `tierDiscountVnd`, `couponDiscountVnd`, `afterDiscountVnd`.
- **Biến nội bộ:** `afterTierVnd` chỉ dùng để tính mã giảm giá nên không cần lộ ra ngoài.
- **Phần còn lại:** `shippingFeeVnd` và `totalVnd` phải tiếp tục được tính với **afterDiscountVnd**, không phải `subtotalVnd`.

Việc chọn các đầu ra này dựa trên **những gì caller thật sự cần**. Nếu một báo cáo nghiệp vụ không cần hai loại giảm giá, ta có thể cân nhắc chỉ trả số tiền còn lại; nhưng ở ví dụ này `OrderQuote` đã công khai hai mức giảm, nên bước refactoring phải giữ chúng.

### 3.3. Tách thành hàm trả về một đối tượng kết quả

```ts
type DiscountBreakdown = Readonly<{
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  afterDiscountVnd: number;
}>;

function calculateDiscounts(
  subtotalVnd: number,
  membership: Membership,
  couponPercent: number
): DiscountBreakdown {
  const tierDiscountVnd =
    membership === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;

  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * couponPercent / 100
  );

  return {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd: afterTierVnd - couponDiscountVnd,
  };
}

function quoteOrder(input: OrderInput): OrderQuote {
  let subtotalVnd = 0;
  for (const item of input.items) {
    subtotalVnd += item.unitPriceVnd * item.quantity;
  }

  const {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd,
  } = calculateDiscounts(
    subtotalVnd,
    input.membership,
    input.couponPercent
  );

  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}
```

Trong ví dụ sau refactoring, các type `Membership`, `LineItem`, `OrderInput` và `OrderQuote` **giữ nguyên** như ở đoạn trước; code mới chỉ thêm `DiscountBreakdown` và `calculateDiscounts` rồi thay khối giảm giá trong `quoteOrder`.

Lợi ích của việc trả về đối tượng có trường rõ tên:

- Caller biết từng giá trị đại diện cho điều gì, không phụ thuộc thứ tự phần tử như một tuple dài.
- `afterTierVnd` là chi tiết nội bộ; caller không cần thấy hoặc sửa nó.
- Có thể test `calculateDiscounts` độc lập với phí vận chuyển và việc duyệt danh sách hàng.
- Ranh giới nghiệp vụ “tính giảm giá” hiện diện trong code; việc đọc `quoteOrder` trở thành việc đọc các bước chính.

Tuy nhiên, **không tạo đối tượng chỉ để trả thật nhiều biến mà mọi caller không dùng**. Nếu số đầu ra tăng liên tục, cần xem lại ranh giới: có phải đang tách một khối chứa nhiều trách nhiệm, hoặc API bên ngoài đang đòi quá nhiều chi tiết?

### 3.4. Kiểm chứng các giá trị trung gian bằng test

Ví dụ dùng Vitest. Các kỳ vọng dưới đây tính theo đúng **quy tắc giả định ở mục 3**, không dựa vào kết quả chạy ngẫu nhiên:

```ts
import { expect, it } from "vitest";
import { quoteOrder } from "./pricing";

it("giữ nguyên thứ tự và cách làm tròn giảm giá", () => {
  expect(quoteOrder({
    items: [{ unitPriceVnd: 500_000, quantity: 1 }],
    membership: "gold",
    couponPercent: 10,
  })).toEqual({
    subtotalVnd: 500_000,
    tierDiscountVnd: 25_000,
    couponDiscountVnd: 47_500,
    shippingFeeVnd: 30_000,
    totalVnd: 457_500,
  });
});

it("giữ ngưỡng phí vận chuyển", () => {
  expect(quoteOrder({
    items: [{ unitPriceVnd: 500_000, quantity: 1 }],
    membership: "regular",
    couponPercent: 0,
  }).shippingFeeVnd).toBe(0);

  expect(quoteOrder({
    items: [{ unitPriceVnd: 499_999, quantity: 1 }],
    membership: "regular",
    couponPercent: 0,
  }).totalVnd).toBe(529_999);
});

it("giữ kết quả khi làm tròn số lẻ và khi giỏ rỗng", () => {
  const withRounding = quoteOrder({
    items: [{ unitPriceVnd: 101, quantity: 1 }],
    membership: "gold",
    couponPercent: 1,
  });
  expect(withRounding.tierDiscountVnd).toBe(5);
  expect(withRounding.couponDiscountVnd).toBe(0);
  expect(withRounding.totalVnd).toBe(30_096);

  expect(quoteOrder({
    items: [],
    membership: "regular",
    couponPercent: 0,
  }).totalVnd).toBe(30_000);
});
```

Ví dụ giả định dự án export `quoteOrder` để dùng từ file test; mã minh họa trước đó cần thêm `export` nếu tách thành module thực tế. **Chưa nên thay đổi trường hợp giỏ rỗng ngay trong refactoring** dù phí 30.000đ có vẻ lạ: đó có thể là bug nghiệp vụ cần kiểm tra đặc tả và xử lý riêng. Characterization test phản ánh hành vi hiện tại, còn acceptance test phải phản ánh yêu cầu đúng.

Khi đánh giá hành vi trước/sau, không chỉ so `totalVnd`. Hai phiên bản có thể trả cùng tổng tiền nhưng khác `tierDiscountVnd` và `couponDiscountVnd`, làm thay đổi dữ liệu trên hóa đơn hoặc báo cáo.

## 4. Cách xử lý khi một biến vừa nhận đầu vào vừa bị sửa

Đây là bẫy thường gặp khi kéo một phép tính ra ngoài:

```ts
function applyFee(amountVnd: number): void {
  amountVnd += 30_000;
}

let totalVnd = 100_000;
applyFee(totalVnd);
// totalVnd vẫn bằng 100_000.
```

Trong JavaScript/TypeScript, tham số có kiểu nguyên thủy như `number` chứa giá trị được truyền vào; phép gán lại tham số **không thay đổi biến của caller**. Cách rõ ràng:

```ts
function addFee(amountVnd: number, feeVnd: number): number {
  return amountVnd + feeVnd;
}

const totalVnd = addFee(100_000, 30_000); // 130_000
```

Với object, tình huống khác:

```ts
type MutableQuote = { totalVnd: number };

function addFeeInPlace(quote: MutableQuote): void {
  quote.totalVnd += 30_000;
}

const quote = { totalVnd: 100_000 };
addFeeInPlace(quote);
// quote.totalVnd đã thành 130_000.
```

Tham số `quote` là một biến cục bộ tham chiếu đến **cùng object**; sửa thuộc tính object được nhìn thấy từ caller. Nếu vô tình thay cách truyền `number` bằng object, hoặc đổi hàm trả giá trị thành hàm sửa tại chỗ, ranh giới tác dụng phụ đã thay đổi. Một lựa chọn thường dễ kiểm chứng hơn là nhận đầu vào không đổi và **trả về giá trị/đối tượng mới**, trừ khi API cố ý dùng mutation và hợp đồng yêu cầu như vậy.

### Chia biến có nhiều ý nghĩa thành biến riêng (Split Variable)

```ts
let amount = subtotalVnd;
amount -= tierDiscountVnd;
amount -= couponDiscountVnd;
const shippingFeeVnd = amount >= 500_000 ? 0 : 30_000;
```

Biến `amount` lần lượt mang nghĩa “tổng tiền hàng”, “sau hội viên” và “sau coupon”. Trước khi tách khối, có thể làm rõ từng thời điểm:

```ts
const afterTierVnd = subtotalVnd - tierDiscountVnd;
const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
const shippingFeeVnd =
  afterDiscountVnd >= 500_000 ? 0 : 30_000;
```

Đây là **Split Variable**: mỗi tên đại diện cho một ý nghĩa ổn định. Nó giúp thấy `afterTierVnd` chỉ sống trong đoạn giảm giá, còn `afterDiscountVnd` cần truyền sang bước phí vận chuyển. Nếu giá trị bị tính lại nhiều lần do side effect hoặc phụ thuộc đồng hồ, đừng tự ý thay việc gán liên tiếp thành phép tính lại mà chưa kiểm chứng.

## 5. Giới hạn phạm vi biến để giảm phụ thuộc

Phạm vi (*scope*) là nơi một tên biến có thể được truy cập. Tách hàm làm thay đổi phạm vi, vì biến cục bộ của hàm cũ không tự xuất hiện trong hàm mới.

### 5.1. Khai báo ở phạm vi hẹp nhất đủ dùng

Ví dụ không cần thiết:

```ts
function evaluateOrder(input: OrderInput) {
  let couponDiscountVnd = 0;
  let afterTierVnd = 0;

  if (input.couponPercent > 0) {
    // Nhiều câu lệnh không liên quan...
    afterTierVnd = calculateAfterTier(input);
    couponDiscountVnd =
      Math.floor(afterTierVnd * input.couponPercent / 100);
  }

  // Nhiều câu lệnh khác...
}
```

Nếu các biến chỉ được sử dụng trong nhánh giảm giá, đưa chúng vào phạm vi nhánh có thể hạn chế khả năng đọc/ghi sai từ đoạn khác:

```ts
if (input.couponPercent > 0) {
  const afterTierVnd = calculateAfterTier(input);
  const couponDiscountVnd =
    Math.floor(afterTierVnd * input.couponPercent / 100);
  // Dùng các giá trị tại đây hoặc trả kết quả ra ngoài rõ ràng.
}
```

Tuy nhiên, nếu `couponDiscountVnd` cần cho `return` bên ngoài, chỉ chuyển `const` vào khối `if` sẽ khiến tên **không còn tồn tại ở phạm vi ngoài**. Lúc ấy cần biểu diễn cả hai nhánh và hợp đồng trả giá trị:

```ts
function couponDiscountFor(
  afterTierVnd: number,
  couponPercent: number
): number {
  if (couponPercent === 0) return 0;
  return Math.floor(afterTierVnd * couponPercent / 100);
}

const couponDiscountVnd =
  couponDiscountFor(afterTierVnd, input.couponPercent);
```

Hàm trên tạo một đầu ra rõ ràng và giữ được trường hợp không có coupon. Nó chỉ phù hợp nếu `afterTierVnd` là giá trị đã được tính đúng tại thời điểm gọi, và phép tính không phụ thuộc vào trạng thái khác trong khối cũ.

### 5.2. Tránh “nâng” biến lên thành field hoặc biến global chỉ để tách hàm

Một cách sửa sai là chuyển `afterDiscountVnd` từ biến cục bộ sang `this.afterDiscountVnd` để nhiều method cùng nhìn thấy. Làm vậy khiến giá trị tạm tồn tại **ngoài vòng đời một lần tính**, gây nguy cơ bị ghi đè khi cùng instance phục vụ nhiều đơn hoặc nhiều request.

Thay vì:

```ts
class PricingService {
  private afterDiscountVnd = 0;

  calculate(input: OrderInput): number {
    this.calculateDiscountStep(input);
    return this.afterDiscountVnd;
  }

  private calculateDiscountStep(input: OrderInput): void {
    // Ghi field dùng chung làm vùng nhớ trung gian.
    this.afterDiscountVnd = 0;
  }
}
```

Hãy để dữ liệu tạm nằm trong một lần gọi và truyền/trả rõ:

```ts
class PricingService {
  calculate(input: OrderInput): number {
    const subtotalVnd = input.items.reduce(
      (sum, item) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    const breakdown = calculateDiscounts(
      subtotalVnd,
      input.membership,
      input.couponPercent
    );
    return breakdown.afterDiscountVnd;
  }
}
```

Hai đoạn ở mục này **minh họa cấu trúc trạng thái**, không phải hai phiên bản tương đương chức năng đầy đủ: đoạn đầu có phép gán giả để chỉ ra rủi ro dùng field làm biến tạm; đoạn sau dùng phép tính thật. Trong refactoring sản phẩm, vẫn cần bảo toàn toàn bộ hành vi của implementation gốc.

### 5.3. Tránh shadowing và hiểu sai khối lệnh

```ts
let feeVnd = 30_000;
if (qualifiesForFreeShipping) {
  const feeVnd = 0; // Một biến khác, chỉ tồn tại trong khối if.
}
// feeVnd bên ngoài vẫn bằng 30_000.
```

Nếu định tính lại phí bằng nhánh, biểu thức trả kết quả dễ hiểu hơn:

```ts
const feeVnd = qualifiesForFreeShipping ? 0 : 30_000;
```

TypeScript/JavaScript dùng phạm vi khối với `let` và `const`. Khi di chuyển đoạn mã giữa các khối hoặc hàm, kiểm tra xem có vô tình khai báo biến trùng tên, sử dụng giá trị ngoài phạm vi, hoặc thay `let` bằng `const` trước khi hoàn tất các phép gán hợp lệ hay không.

## 6. Khi một khối có quá nhiều đầu vào hoặc đầu ra

Một dấu hiệu quan trọng khi tách hàm là chữ ký mới trở nên khó đọc:

```ts
function calculateEverything(
  subtotalVnd: number,
  membership: Membership,
  couponPercent: number,
  shippingZone: string,
  isHoliday: boolean,
  rewardPoints: number,
  paymentMethod: string
) {
  // Rất nhiều trách nhiệm khác nhau...
}
```

Không có quy tắc tuyệt đối rằng một hàm phải có tối đa ba tham số. Nhưng khi số tham số tăng, hãy hỏi:

1. **Các giá trị này cùng mô tả một khái niệm hay đang gom nhiều trách nhiệm?** Nếu logic giảm giá không dùng `shippingZone`, đừng truyền nó chỉ vì nó có trong `OrderInput`.
2. **Có một nhóm tham số ổn định không?** Ví dụ, `DiscountPolicy` là một khái niệm thật có thể được biểu diễn bằng type, thay vì đóng gói tùy tiện mọi dữ liệu vào `context`.
3. **Các đầu ra có thuộc cùng một kết quả nghiệp vụ không?** `DiscountBreakdown` hợp lý hơn một tuple gồm ba số không có tên, nhưng một object chứa cả phí giao hàng, điểm thưởng và email cần gửi có thể cho thấy ranh giới đang quá rộng.
4. **Có đang chuyền cả object khổng lồ để chỉ đọc hai thuộc tính?** Đó có thể làm tăng coupling, che giấu phụ thuộc và khiến test khó thiết lập.

Ví dụ, nếu các loại giảm giá thật sự dùng chung một policy:

```ts
type DiscountPolicy = Readonly<{
  tierRate: number;
  couponPercent: number;
}>;

function calculateDiscountBreakdown(
  subtotalVnd: number,
  policy: DiscountPolicy
): DiscountBreakdown {
  const tierDiscountVnd = Math.floor(
    subtotalVnd * policy.tierRate
  );
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * policy.couponPercent / 100
  );
  return {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd: afterTierVnd - couponDiscountVnd,
  };
}
```

Việc chuyển từ `membership` sang `tierRate` là **một quyết định thiết kế interface**, không phải bước bảo toàn hành vi tự động: caller phải tạo policy đúng, rate phải được xác thực và phải giữ nguyên ngữ nghĩa giảm 5% cho hội viên `gold`. Khi ranh giới mới không được chứng minh tương đương, tách thành bước riêng với test.

### Có nên dùng closure để khỏi truyền tham số?

```ts
function totalAfterTierDiscount(input: OrderInput): number {
  const subtotalVnd = input.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );

  function tierDiscountVnd(): number {
    // Hàm lồng đọc subtotalVnd và input ở scope ngoài.
    return input.membership === "gold"
      ? Math.floor(subtotalVnd * 0.05)
      : 0;
  }

  return subtotalVnd - tierDiscountVnd();
}
```

Hàm lồng có thể đọc biến từ scope bao ngoài, giúp ít tham số hơn. Nhưng nó cũng làm phụ thuộc bị **ẩn** và có thể giữ tham chiếu tới dữ liệu mutable lâu hơn dự định. Trong nhiều trường hợp, một hàm riêng nhận `subtotalVnd` và các tham số cần thiết giúp test độc lập và kiểm soát phạm vi rõ hơn. Hàm lồng vẫn hợp lý nếu nó nhỏ, chỉ dùng nội bộ và phụ thuộc dễ nhìn; không có quy tắc cấm closure.

## 7. Bảo toàn thứ tự, tác dụng phụ và điều khiển luồng

Đổi phạm vi biến không chỉ là sửa lỗi biên dịch. Một Extract Function có thể **thay đổi hành vi** nếu dịch chuyển thời điểm đọc hoặc ghi dữ liệu.

### 7.1. Đừng tự ý tính lại một giá trị nếu nó có thể thay đổi

```ts
const inventoryCount = await inventory.getAvailable(sku);
if (inventoryCount > 0) {
  // Một loạt thao tác khác...
  showAvailability(inventoryCount);
}
```

Nếu trích xuất `showAvailability` rồi để helper **gọi lại** `inventory.getAvailable(sku)`, hai lần đọc có thể thấy hai giá trị khác nhau. Truyền `inventoryCount` đã đọc là cách giữ nguyên thời điểm quan sát, nếu đó là điều code ban đầu cam kết. Nếu cần một quyết định giữ hàng nguyên tử, đó là thiết kế nghiệp vụ khác và cần cơ chế đồng thời tương ứng.

### 7.2. Giữ thứ tự các phép tính phụ thuộc nhau

```ts
const tierDiscountVnd = Math.floor(subtotalVnd * 0.05);
const afterTierVnd = subtotalVnd - tierDiscountVnd;
const couponDiscountVnd =
  Math.floor(afterTierVnd * couponPercent / 100);
```

Nếu chuyển mã coupon sang helper nhưng lỡ tính nó trên `subtotalVnd` thay vì `afterTierVnd`, kết quả ở đơn có cả hai ưu đãi sẽ đổi. Ví dụ 500.000đ, hội viên `gold` và coupon 10%:

| Cách tính | Giảm hội viên | Giảm coupon | Sau giảm giá |
| --- | ---: | ---: | ---: |
| Đúng theo quy tắc ví dụ (coupon trên số tiền sau hội viên) | 25.000đ | 47.500đ | **427.500đ** |
| Tính nhầm coupon trên subtotal | 25.000đ | 50.000đ | **425.000đ** |

Hai trường hợp đều có code chạy được. Chỉ test theo **đầu vào có kết hợp ưu đãi và trường hợp biên** mới dễ phát hiện sai khác. Nếu hàm còn làm tròn nhiều lần, phép tính gộp thành một công thức có thể không tương đương do cách làm tròn.

### 7.3. Cẩn thận với `return`, `break`, `continue`, `throw`

Giả sử một vòng lặp dừng ngay khi thấy dữ liệu không hợp lệ:

```ts
function findFirstInvalid(items: readonly LineItem[]): number | undefined {
  for (let index = 0; index < items.length; index++) {
    if (items[index].quantity < 0) {
      return index;
    }
  }
  return undefined;
}
```

Khi tách đoạn lặp, cần giữ **ý nghĩa dừng sớm**. `return` ở hàm được trích xuất chỉ thoát khỏi **hàm mới**, không tự thoát khỏi hàm cha. `break` hay `continue` cũng không thể được mang sang hàm khác để điều khiển vòng lặp bên ngoài một cách trực tiếp. Thay bằng **giá trị kết quả hoặc loại kết quả** mà caller xử lý tường minh:

```ts
const invalidIndex = findFirstInvalid(input.items);
if (invalidIndex !== undefined) {
  throw new Error("Invalid quantity at item index " + invalidIndex);
}
```

Nếu mã ban đầu ghi trạng thái hoặc trả một giá trị trước khi throw, cần giữ đúng thứ tự hoặc xác nhận thay đổi hành vi theo yêu cầu riêng.

### 7.4. Đồng bộ, bất đồng bộ và giao dịch

Trích xuất các lời gọi `await` phải giữ điểm chờ và thứ tự tác dụng phụ. Đưa một phép ghi sang hàm được gọi nhưng quên `await` có thể khiến caller tiếp tục trước khi ghi xong, đổi cách báo lỗi và trạng thái khi trả về. Ngược lại, gom nhiều lời gọi vào `Promise.all` để “đẹp hơn” có thể thay thứ tự hoặc mức song song.

Với đoạn đang chạy trong transaction, không tự ý đưa thao tác ghi ra ngoài ranh giới transaction khi Extract Method. Cần kiểm tra giao dịch, isolation, rollback, idempotency và sự kiện bên ngoài; đây là phần hợp đồng quan sát được, không chỉ là chi tiết code.

### 7.5. Với method của class, kiểm tra `this` và field dùng chung

Khi chuyển một đoạn sử dụng `this.config` hoặc `this.repository` sang hàm độc lập, ta phải quyết định dependency được truyền như thế nào. Nếu giữ hàm như một method, kiểm tra cách gọi/binding `this`; nếu truyền cả service vào helper, đánh giá coupling. Với ứng dụng phục vụ nhiều request, **tránh đưa biến tạm của từng request thành field của singleton service** để làm việc tách hàm dễ hơn.

## 8. Chọn kỹ thuật refactoring theo dạng biến

| Hiện tượng quan sát | Kỹ thuật hoặc hướng thử | Điều cần kiểm chứng |
| --- | --- | --- |
| Một khối có một kết quả cuối rõ ràng | **Extract Function**, trả một giá trị | Kết quả, làm tròn và thứ tự tính giữ nguyên. |
| Khối có vài kết quả cùng ý nghĩa nghiệp vụ | **Extract Function** với **result object** có tên trường | Caller vẫn nhận đủ dữ liệu, không nhầm thứ tự hoặc tên giá trị. |
| Biến `amount` bị dùng cho nhiều giai đoạn | **Split Variable** trước khi tách hàm | Các giá trị trung gian phản ánh đúng từng bước. |
| Biến tạm chỉ dùng một lần, phép tính thuần và rẻ | Cân nhắc **Inline Variable** hoặc **Replace Temp with Query** | Không tính lại side effect, I/O, giá trị có thể đổi hoặc phép tính nặng. |
| Nhiều tham số có quan hệ nghiệp vụ ổn định | **Introduce Parameter Object** | Không tạo “context” khổng lồ che phụ thuộc. |
| Đoạn tính toán trộn với ghi trạng thái | Tách phần tính toán trước, sau đó **Extract Method** cho thao tác ghi | Side effect, transaction, thứ tự và lỗi vẫn đúng hợp đồng. |
| Khối sử dụng field mutable trong nhiều lần gọi | Truyền trạng thái cần thiết qua tham số/trả kết quả, giảm shared state | Không gây rò dữ liệu giữa request hoặc lỗi đồng thời. |

**Replace Temp with Query** chỉ hợp lý khi lời gọi lại mang cùng ý nghĩa và chi phí được chấp nhận. Ví dụ, thay biến `now = clock.now()` bằng nhiều lần `clock.now()` có thể làm thời điểm khác nhau; thay biến lấy dữ liệu từ repository bằng nhiều lần truy vấn có thể đổi dữ liệu và tăng latency. Đừng áp dụng kỹ thuật theo tên mà bỏ qua ngữ cảnh.

## 9. Quy trình thực hành để tách hàm an toàn

```mermaid
flowchart TD
    A["Nhận diện Long Method và đoạn logic có tên rõ"] --> B["Ghi input, output, local-only và shared state"]
    B --> C["Kiểm tra caller, hợp đồng và test hiện có"]
    C --> D{"Đầu ra/side effect quá phức tạp?"}
    D -- "Có" --> E["Chia biến, tách trách nhiệm hoặc thêm test làm mốc"]
    E --> B
    D -- "Không" --> F["Extract Function với tham số và return rõ"]
    F --> G["Chạy test và so diff trước/sau"]
    G --> H{"Hành vi đã cam kết tương đương?"}
    H -- "Không" --> I["Sửa trong phạm vi bước hoặc hoàn tác"]
    I --> B
    H -- "Có" --> J["Đánh giá độ rõ ràng, mức phụ thuộc và dừng khi đủ"]
```

Một trình tự gọn để áp dụng trên codebase thật:

1. **Nêu mục tiêu bằng một câu.** Ví dụ: “Tách tính giảm giá để `quoteOrder` thể hiện các bước nghiệp vụ, không đổi số tiền.”
2. **Chọn khối gắn với một ý nghĩa.** Không lấy một số dòng bất kỳ; tìm đoạn có input/output tương đối độc lập.
3. **Ghi bảng read/write.** Đánh dấu biến vào, ra, biến nội bộ, phép gán lặp và tác dụng phụ.
4. **Thiết lập characterization test và acceptance test cần thiết.** Bao phủ kết quả quan sát được, không chỉ test private helper.
5. **Làm rõ tên biến trước khi tách nếu cần.** Với biến đổi nghĩa nhiều lần, dùng Split Variable thành các giai đoạn dễ hiểu.
6. **Extract Function với hợp đồng ít phụ thuộc.** Ưu tiên nhận đầu vào cần thiết, trả kết quả tường minh; không đẩy biến tạm lên field/global.
7. **Kiểm tra ngay sau một bước có ý nghĩa.** Đọc diff, chạy test, xem warning/compiler, kiểm tra nhánh lỗi và side effect.
8. **Đánh giá kết quả và điều kiện dừng.** Code dễ hiểu hơn chưa? Số tham số/đầu ra có bộc lộ một trách nhiệm mới bị gom quá rộng không? Nếu đã đạt mục tiêu, dừng.

Một refactoring tốt không cần biến mọi biểu thức thành hàm con. Hãy giữ một khối ở cùng chỗ nếu việc trích xuất làm người đọc phải nhảy qua nhiều hàm nhỏ mà không tăng sự rõ ràng.

## 10. Bài tập thực hành

Giả sử có đoạn xử lý báo cáo:

```ts
type Sale = { channel: "web" | "store"; amountVnd: number };

function summarizeSales(sales: readonly Sale[]) {
  let webAmountVnd = 0;
  let storeAmountVnd = 0;

  for (const sale of sales) {
    if (sale.channel === "web") {
      webAmountVnd += sale.amountVnd;
    } else {
      storeAmountVnd += sale.amountVnd;
    }
  }

  const totalVnd = webAmountVnd + storeAmountVnd;
  const webShare = totalVnd === 0 ? 0 : webAmountVnd / totalVnd;
  const dominantChannel = webAmountVnd >= storeAmountVnd
    ? "web"
    : "store";

  return { totalVnd, webShare, dominantChannel };
}
```

**Câu 1:** Nếu tách riêng vòng lặp cộng doanh số, biến nào là input, output và local-only? Có nên trả một tuple hai số không tên?

**Câu 2:** Nếu chuyển `webAmountVnd` và `storeAmountVnd` thành field của service singleton để method khác dùng được, rủi ro là gì?

**Câu 3:** Một người đề xuất chỉ trả `totalVnd` từ helper, sau đó tính `webShare` bằng cách duyệt lại `sales`. Khi nào đề xuất này có thể có chi phí hoặc hành vi khác?

**Câu 4:** Nếu ban đầu quy tắc hòa (`webAmountVnd === storeAmountVnd`) trả `"web"`, việc đổi `>=` thành `>` trong lúc tách hàm thuộc refactoring thuần túy không?

### Gợi ý lời giải

Một ranh giới phù hợp là hàm cộng doanh số:

```ts
type ChannelAmounts = Readonly<{
  webAmountVnd: number;
  storeAmountVnd: number;
}>;

function sumByChannel(sales: readonly Sale[]): ChannelAmounts {
  let webAmountVnd = 0;
  let storeAmountVnd = 0;

  for (const sale of sales) {
    if (sale.channel === "web") {
      webAmountVnd += sale.amountVnd;
    } else {
      storeAmountVnd += sale.amountVnd;
    }
  }

  return { webAmountVnd, storeAmountVnd };
}

function summarizeSales(sales: readonly Sale[]) {
  const { webAmountVnd, storeAmountVnd } = sumByChannel(sales);
  const totalVnd = webAmountVnd + storeAmountVnd;
  const webShare = totalVnd === 0 ? 0 : webAmountVnd / totalVnd;
  const dominantChannel = webAmountVnd >= storeAmountVnd
    ? "web"
    : "store";

  return { totalVnd, webShare, dominantChannel };
}
```

`sales` là input; `webAmountVnd` và `storeAmountVnd` là output có tên; biến `sale` chỉ dùng trong vòng lặp. Tuple `[web, store]` vẫn làm được, nhưng người gọi cần nhớ vị trí, nên object có tên trường dễ kiểm chứng hơn trong ngữ cảnh này.

Đưa hai biến tổng vào field dùng chung có thể trộn kết quả giữa những lần gọi song song, làm lộ dữ liệu request trước hoặc tạo trạng thái phụ. Tính lại tổng web từ `sales` có thể làm tăng chi phí quét dữ liệu; nếu dữ liệu mutable hoặc được lấy từ nguồn động, còn có thể tạo kết quả không nhất quán giữa hai lần đọc. Đổi `>=` thành `>` thay đổi hành vi ở trường hợp hòa, nên **không phải refactoring bảo toàn hành vi** nếu hợp đồng hiện tại quy định ưu tiên `web`; cần quyết định và test nghiệp vụ riêng nếu muốn đổi.

### Các test tối thiểu nên nghĩ tới

| Dữ liệu vào | Kết quả quan trọng cần giữ |
| --- | --- |
| Mảng rỗng | Tổng 0; `webShare` là 0; kênh ưu tiên khi hòa vẫn là `web` theo logic gốc. |
| Chỉ có web với 100.000đ | Tổng 100.000đ; tỉ lệ web 1; kênh web. |
| Web 100.000đ, store 200.000đ | Tổng 300.000đ; tỉ lệ web `1 / 3`; kênh store. |
| Web và store cùng 100.000đ | Tổng 200.000đ; tỉ lệ web 0,5; kênh web do toán tử `>=`. |
| Nhiều bản ghi xen kẽ từng kênh | Tổng từng kênh không phụ thuộc thứ tự của bản ghi. |

Test phải tương ứng hợp đồng nghiệp vụ thực; bảng này mô tả **hành vi của ví dụ**, không khẳng định quy tắc ưu tiên kênh nào đúng cho mọi hệ thống.

## 11. Checklist khi review một Extract Function liên quan đến biến

Trước khi kết luận bước tách hàm đã ổn, tự hỏi:

1. **Ranh giới logic có ý nghĩa không?** Hàm được trích xuất biểu diễn một trách nhiệm cụ thể hay chỉ giấu dòng mã?
2. **Từng biến được phân loại đúng chưa?** Input, output, local-only và shared state có được liệt kê?
3. **Biến đầu ra có đến được caller không?** Có trường hợp gán lại tham số nguyên thủy rồi tưởng biến ngoài đã đổi?
4. **Có mutation khó thấy không?** Hàm mới sửa object đầu vào, field, global, repository hoặc event nào?
5. **Tên và phạm vi có rõ không?** Có shadowing, biến tạm sống quá lâu hoặc field tồn tại giữa nhiều request?
6. **Có giữ thứ tự tính và xử lý lỗi không?** Đặc biệt với làm tròn, `return` sớm, `throw`, `await` và transaction.
7. **API mới có ít phụ thuộc đúng nghĩa không?** Có truyền cả object lớn chỉ để lấy một giá trị hay trả quá nhiều thứ không liên quan?
8. **Test bảo vệ toàn bộ hợp đồng chưa?** Có so kết quả trung gian được công khai, biên, side effect và các caller quan trọng?
9. **Lợi ích có lớn hơn chi phí gián tiếp không?** Việc tách có giúp người đọc xác định trách nhiệm, thay đổi quy tắc và viết test dễ hơn?

**Kết luận:** Khi tách *Long Method*, hãy xem biến trung gian như **dấu vết luồng dữ liệu**. Một phép tách an toàn đặt ranh giới quanh trách nhiệm rõ ràng, giữ biến nội bộ ở phạm vi hẹp, truyền input cần thiết, trả output tường minh và kiểm chứng mọi hành vi đã cam kết. Chính cách làm có căn cứ này giúp cải thiện khả năng bảo trì mà không biến refactoring thành việc sửa máy móc theo số dòng.
