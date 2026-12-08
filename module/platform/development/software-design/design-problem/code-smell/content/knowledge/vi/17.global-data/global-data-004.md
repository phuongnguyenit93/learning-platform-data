# Đánh giá sự phụ thuộc vào thứ tự khởi tạo và thứ tự chạy kiểm thử

Một test chạy riêng thì xanh, nhưng chạy sau test khác lại đỏ. Một service hoạt động khi khởi động theo cách A, nhưng ném lỗi khi module được import theo cách B. Một đơn hàng của khách A nhận ngưỡng giao hàng của khách B dù cả hai request đều truyền số tiền đúng. Những hiện tượng này có thể cùng bắt nguồn từ **trạng thái dùng chung có vòng đời và thứ tự thiết lập không được kiểm soát**.

Trong chương **Dữ liệu toàn cục (Global Data)** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học tập trung vào **đánh giá sự phụ thuộc vào thứ tự khởi tạo và thứ tự chạy kiểm thử**. Chúng ta học cách phát hiện *temporal coupling* (phụ thuộc thời điểm), lần theo dữ liệu toàn cục, tái hiện lỗi và thay bằng các ranh giới khởi tạo/cấu hình có thể kiểm chứng. Tinh thần của mô-đun là nhận diện code smell — như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* — bằng **ngữ cảnh, test và bằng chứng** rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

**Sau bài học**, người học có thể phân biệt global mutable state với hằng số dùng chung, chỉ ra điểm phụ thuộc thứ tự, thiết kế test phát hiện rò trạng thái, xác định giới hạn của các công cụ reset module/mocks và triển khai cách tiêm dependency hoặc tạo context riêng mà vẫn giữ hành vi nghiệp vụ.

## 1. Global Data trở thành code smell khi nào?

**Global Data** là dữ liệu có thể được truy cập từ nhiều vị trí mà không cần truyền qua lời gọi thông thường: biến ở phạm vi module, singleton, registry, cache dùng chung, biến trên `globalThis`, trạng thái tĩnh của class hoặc cấu hình tiến trình. Một số dữ liệu như vậy là thiết yếu; vấn đề xuất hiện khi **nhiều caller có thể đọc/ghi nhưng không rõ ai sở hữu và khi nào trạng thái hợp lệ**.

```ts
// pricing-state.ts: ví dụ tình huống cần điều tra
export let freeShippingThresholdVnd = 500_000;

export function configureThreshold(value: number): void {
  freeShippingThresholdVnd = value;
}

export function shippingFeeVnd(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= freeShippingThresholdVnd
    ? 0
    : 30_000;
}
```

Chữ ký `shippingFeeVnd(amount)` chỉ thể hiện số tiền, nhưng kết quả còn phụ thuộc vào **biến module có thể thay đổi**. Hai lần gọi cùng `400_000` có thể trả `30_000` hoặc `0` tùy có ai đã gọi `configureThreshold` trước đó. **Thứ tự thực thi trở thành một tham số ẩn**.

### Bốn điều cần phân biệt

| Trường hợp | Có phải Global Data? | Nguy cơ cần xem xét |
| --- | --- | --- |
| `const VND_MINOR_UNITS = 1` hoặc bảng quy tắc bất biến và không chứa dữ liệu theo request | Dữ liệu dùng chung trong module | Thường không phải smell chỉ vì được import ở nhiều nơi. |
| Biến `let currentPolicy` có setter công khai, được nhiều request dùng | Trạng thái toàn cục khả biến | Request này có thể ảnh hưởng request khác; test có thể rò state. |
| Singleton chứa connection pool có vòng đời rõ, do bootstrap tạo | Tài nguyên dùng chung | Cần quản lý khởi tạo, đóng, lỗi và đồng thời; không nhất thiết phải cấm. |
| Cache dùng chung theo tenant/user | Dữ liệu lưu giữa nhiều lời gọi | Cần khóa cache, invalidation, ownership và giới hạn dữ liệu phù hợp. |

**Không dùng “toàn cục” như một nhãn đủ để kết tội.** Một đối tượng cấu hình chỉ đọc, được tạo một lần từ nguồn đã validate trước khi phục vụ request, có thể hoàn toàn hợp lý. Ngược lại, một biến nằm trong module riêng nhưng có setter công khai vẫn có thể gây coupling mạnh, dù không được khai báo trên `globalThis`.

## 2. Hai dạng phụ thuộc thứ tự cần điều tra

### 2.1. Phụ thuộc thứ tự khởi tạo

Một thành phần chỉ chạy đúng nếu bước cấu hình hoặc khởi tạo khác đã xảy ra trước:

```ts
let taxRatePercent: number | undefined;

export function initializeTax(rate: number): void {
  taxRatePercent = rate;
}

export function calculateTaxVnd(amountVnd: number): number {
  if (taxRatePercent === undefined) {
    throw new Error("Tax has not been initialized");
  }
  return Math.floor(amountVnd * taxRatePercent / 100);
}
```

`calculateTaxVnd(100_000)` trông có một tham số, nhưng thực ra đòi `initializeTax(...)` chạy trước. Điều kiện trước này **không nằm trong chữ ký**. Nếu test import module rồi gọi ngay hàm, hoặc ứng dụng khởi động nhiều entry point với chuỗi bước khác nhau, lỗi xuất hiện.

Một dependency theo thời điểm không luôn sai: **server phải kết nối database trước khi nhận request** là yêu cầu hợp lệ. Code smell nằm ở chỗ **điều kiện khởi tạo bị ẩn, khó kiểm soát và khó xác minh**, không phải ở việc có thứ tự khởi động.

### 2.2. Phụ thuộc thứ tự chạy kiểm thử

Một test để lại thay đổi trong trạng thái mà test khác dùng chung. Vì vậy, kết quả phụ thuộc vào thứ tự, quá trình chạy song song, mức cô lập module hoặc cách test runner tái sử dụng tiến trình.

```ts
// pricing-state.spec.ts — ví dụ test có lỗi thiết kế
import { expect, it } from "vitest";
import { configureThreshold, shippingFeeVnd } from "./pricing-state";

it("ưu đãi đặc biệt miễn phí từ 300.000đ", () => {
  configureThreshold(300_000);
  expect(shippingFeeVnd(400_000)).toBe(0);
});

it("chính sách mặc định thu phí dưới 500.000đ", () => {
  expect(shippingFeeVnd(400_000)).toBe(30_000);
});
```

Nếu hai test dùng cùng instance của module và chạy theo trình tự được viết, test đầu **đổi ngưỡng toàn cục thành 300.000đ**, test sau nhận kết quả `0` và thất bại. Nếu chạy test thứ hai **riêng** trên trạng thái mới thì nó có thể xanh. Nếu đảo thứ tự test trong môi trường tuần tự phù hợp, cả hai có thể xanh. Đây là **test-order dependence**, không phải bằng chứng hàm tính giá sai trong mọi bối cảnh.

**Lưu ý về test runner:** không được khẳng định mọi file test Vitest luôn chia sẻ cùng module instance hoặc luôn chạy theo thứ tự file; runner có thể cô lập worker, dùng pool và lập lịch khác nhau. Ví dụ trên minh họa **khi state thật sự được chia sẻ**. Điều cần chứng minh trong dự án là *phạm vi chia sẻ cụ thể*.

## 3. Ca xuyên suốt: chính sách phí giao hàng dùng chung

Giả sử cửa hàng tính phí giao hàng tiêu chuẩn bằng số nguyên **VND**:

1. Số tiền sau giảm giá từ **ngưỡng miễn phí** trở lên thì phí là **0đ**.
2. Dưới ngưỡng, phí cố định là **30.000đ**.
3. Mặc định ngưỡng là **500.000đ**. Một cửa hàng đối tác có chính sách **300.000đ**.
4. Mỗi request phải dùng **chính sách của chính cửa hàng đó**; tính báo giá không được sửa chính sách của request khác.
5. Đầu vào đã được validate ở boundary: tiền và ngưỡng là số nguyên không âm, trong miền `Number.isSafeInteger`.

### 3.1. Thiết kế có vấn đề: mutate chính sách trước khi tính

```ts
// shipping-global.ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

let activePolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

export function configureShippingPolicy(policy: ShippingPolicy): void {
  activePolicy = policy;
}

export function quoteShippingFeeVnd(afterDiscountVnd: number): number {
  return afterDiscountVnd >= activePolicy.freeThresholdVnd
    ? 0
    : activePolicy.standardFeeVnd;
}
```

Một caller có thể viết:

```ts
async function quoteForPartner(amountVnd: number): Promise<number> {
  configureShippingPolicy({
    freeThresholdVnd: 300_000,
    standardFeeVnd: 30_000,
  });
  return quoteShippingFeeVnd(amountVnd);
}
```

Tưởng như “cấu hình một lần rồi dùng”, nhưng `activePolicy` là **trạng thái module dùng chung**. Một request khác có thể đổi chính sách trước khi lời gọi của request thứ nhất hoàn tất, nhất là nếu luồng nghiệp vụ thực có `await`, callback hoặc các bước bất đồng bộ. Kể cả khi đoạn `quoteForPartner` minh họa chưa có `await` giữa hai lời gọi, chính sách vẫn **tồn tại sau khi request kết thúc** và ảnh hưởng caller về sau.

### 3.2. Tái hiện sự rò rỉ không cần chạy song song

```ts
configureShippingPolicy({
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
});

console.log(quoteShippingFeeVnd(400_000)); // 0 (đối tác)

// Caller kế tiếp kỳ vọng chính sách mặc định 500.000đ
// nhưng không gọi configureShippingPolicy.
console.log(quoteShippingFeeVnd(400_000)); // 0, thay vì 30_000
```

Ngay cả một tiến trình chỉ xử lý tuần tự cũng có thể lộ lỗi: request sau **thừa hưởng** cấu hình của request trước. Với nhiều request đồng thời, có thêm nguy cơ các thay đổi xen kẽ giữa các bước.

### 3.3. Nguồn gốc lỗi: dependency và vòng đời không hiện trong chữ ký

| Điều cần biết để tính phí | Có hiện trong chữ ký `quoteShippingFeeVnd(afterDiscountVnd)`? | Hậu quả |
| --- | --- | --- |
| Số tiền sau giảm giá | Có | Caller có thể cung cấp đúng. |
| Ngưỡng miễn phí | **Không** | Bị quyết định bởi setter từng chạy trước. |
| Phí tiêu chuẩn | **Không** | Có thể bị caller khác ghi đè. |
| Cửa hàng nào sở hữu chính sách | **Không** | Khó chứng minh request A không dùng cấu hình B. |
| Thời điểm/cách khởi tạo | **Không** | Test và runtime có thể phụ thuộc vào thứ tự gọi. |

Đây không chỉ là “một biến `let` đáng nghi”. Đó là **hợp đồng bị thiếu đầu vào cần thiết** và **quyền thay đổi shared state không được bao đóng**.

## 4. Refactor có kiểm chứng: truyền chính sách tường minh

Với một phép tính thuần, hướng đơn giản là truyền `ShippingPolicy` vào hàm hoặc tạo **bộ tính giá riêng cho mỗi context**. Điều quan trọng là các request không sửa một biến module để chọn chính sách.

### 4.1. Một hàm thuần với dependency rõ ràng

```ts
export type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

export function quoteShippingFeeVnd(
  afterDiscountVnd: number,
  policy: ShippingPolicy
): number {
  return afterDiscountVnd >= policy.freeThresholdVnd
    ? 0
    : policy.standardFeeVnd;
}
```

Các caller phải chọn chính sách:

```ts
const defaultPolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

const partnerPolicy: ShippingPolicy = {
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
};

quoteShippingFeeVnd(400_000, defaultPolicy); // 30_000
quoteShippingFeeVnd(400_000, partnerPolicy); // 0
quoteShippingFeeVnd(400_000, defaultPolicy); // 30_000
```

Chính sách của từng request **hiển thị ở caller**. Hai lời gọi cùng số tiền nhưng khác chính sách được kỳ vọng trả kết quả khác nhau; hai lời gọi với **cùng cặp input** sẽ trả cùng kết quả vì hàm không giữ state bên ngoài.

### 4.2. Nếu nhiều lần gọi cùng policy: tạo calculator riêng

Nếu một luồng báo giá gọi nhiều lần cùng chính sách, dùng factory để **giữ một dependency ổn định cho mỗi instance** mà vẫn tránh trạng thái module khả biến:

```ts
export function createShippingCalculator(policy: ShippingPolicy) {
  const frozenPolicy: ShippingPolicy = {
    freeThresholdVnd: policy.freeThresholdVnd,
    standardFeeVnd: policy.standardFeeVnd,
  };

  return {
    quote(afterDiscountVnd: number): number {
      return quoteShippingFeeVnd(afterDiscountVnd, frozenPolicy);
    },
  };
}
```

Tên `frozenPolicy` ở đây chỉ có ý nghĩa **snapshot hai số nguyên**, không hàm ý đã gọi `Object.freeze`. Vì hai thuộc tính là primitive, copy các giá trị làm calculator không bị tác động nếu object `policy` ban đầu bị sửa qua một alias mutable. Nếu policy chứa object hoặc mảng lồng nhau, cần chọn mức snapshot/immutability phù hợp. TypeScript `Readonly` chỉ hạn chế ghi qua type-check, không tự đóng băng runtime.

```ts
const standard = createShippingCalculator(defaultPolicy);
const partner = createShippingCalculator(partnerPolicy);

standard.quote(400_000); // 30_000
partner.quote(400_000);  // 0
standard.quote(400_000); // 30_000, không rò từ partner
```

Chọn một trong hai cách dựa vào caller; không cần tạo hệ thống dependency injection phức tạp cho một hàm thuần. Nếu ứng dụng đã có DI container, vẫn có thể đăng ký **calculator theo scope thích hợp**, miễn là policy phụ thuộc request/tenant không bị lưu như singleton dùng chung cho mọi tenant.

### 4.3. Test không phụ thuộc thứ tự thực thi

```ts
import { expect, it } from "vitest";
import {
  createShippingCalculator,
  quoteShippingFeeVnd,
} from "./shipping";

const standardPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
} as const;

const partnerPolicy = {
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
} as const;

it("chính sách mặc định thu phí dưới 500.000đ", () => {
  expect(quoteShippingFeeVnd(400_000, standardPolicy)).toBe(30_000);
});

it("chính sách đối tác miễn phí từ 300.000đ", () => {
  expect(quoteShippingFeeVnd(400_000, partnerPolicy)).toBe(0);
});

it("hai calculator không làm ảnh hưởng nhau", () => {
  const standard = createShippingCalculator(standardPolicy);
  const partner = createShippingCalculator(partnerPolicy);

  expect(standard.quote(400_000)).toBe(30_000);
  expect(partner.quote(400_000)).toBe(0);
  expect(standard.quote(400_000)).toBe(30_000);
});

it("giữ quy tắc đúng tại ngưỡng", () => {
  expect(quoteShippingFeeVnd(499_999, standardPolicy)).toBe(30_000);
  expect(quoteShippingFeeVnd(500_000, standardPolicy)).toBe(0);
  expect(quoteShippingFeeVnd(500_001, standardPolicy)).toBe(0);
});
```

Những test này có **fixture tự chủ**: không test nào cần một test trước đó chạy để thiết lập chính sách, không test nào sửa cấu hình chung. Khi chạy theo thứ tự khác hoặc chạy riêng, kết quả cần giữ nguyên.

**Không tuyên bố mọi test đều độc lập chỉ vì các test này xanh.** Một tầng gọi database, cache hoặc singleton khác vẫn có thể rò state. Mục tiêu của ví dụ là cô lập **chính sách tính phí** và làm dependency hiển thị.

### 4.4. Nếu API cũ đã công khai thì sao?

Đổi `quoteShippingFeeVnd(amount)` thành `quoteShippingFeeVnd(amount, policy)` là **đổi chữ ký**, có thể phá consumer. Với helper nội bộ, có thể chuyển các caller đồng bộ. Với thư viện hoặc API public, cần kế hoạch tương thích, deprecation/versioning hoặc adapter rõ owner và **không tạo lại trạng thái global mutable** chỉ để giữ tên cũ.

Nếu chính sách mặc định **thật sự ổn định cho một ứng dụng**, có thể cung cấp adapter chỉ đọc:

```ts
const STANDARD_POLICY: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

export function quoteStandardShippingFeeVnd(amountVnd: number): number {
  return quoteShippingFeeVnd(amountVnd, STANDARD_POLICY);
}
```

Lời gọi có một tham số vẫn có kết quả xác định, nhưng **không còn setter toàn cục cho request khác ghi vào**. Nếu policy phải đổi theo runtime hoặc tenant, adapter cố định không thể thay thế nghiệp vụ đó; cần một ranh giới chọn policy rõ ràng.

## 5. Thứ tự khởi tạo còn có thể gây lỗi ngay khi import module

Trạng thái toàn cục không chỉ là setter. Trong ứng dụng Node.js, một module có thể **đọc biến môi trường vào lúc module được đánh giá**:

```ts
// config.ts — ví dụ dễ bị ràng buộc vào thời điểm import
export const freeThresholdVnd =
  Number(process.env.FREE_SHIPPING_THRESHOLD_VND ?? "500000");
```

Nếu một entry point chạy **một phép import tĩnh** của module này, nhưng chỉ gọi loader thiết lập `process.env` ở phần thân module **sau đó**, giá trị đã được chụp quá sớm. Trong ESM, các import tĩnh được liên kết/đánh giá như một phần đồ thị module trước khi thực thi phần thân của module import; vì vậy vị trí một dòng khởi tạo dưới các import không bảo đảm nó chạy trước đánh giá dependency.

Vấn đề lặp lại ở test:

```ts
// Ví dụ mang tính mô tả, không phải test được khuyên dùng.
import { freeThresholdVnd } from "./config";

process.env.FREE_SHIPPING_THRESHOLD_VND = "300000";
// freeThresholdVnd đã được tạo từ thời điểm config.ts chạy trước đó.
```

Gán vào `process.env` sau khi import **không tự cập nhật** `const freeThresholdVnd`. Nếu giá trị ban đầu là `500_000`, biến export vẫn giữ giá trị đó trong cùng instance module.

### 5.1. Phương án chủ động khởi tạo sau khi đọc cấu hình

Thay việc đọc môi trường tại import-time bằng **hàm parse có đầu vào tường minh**, rồi khởi tạo tại bootstrap:

```ts
type EnvSnapshot = Readonly<{
  FREE_SHIPPING_THRESHOLD_VND?: string;
}>;

function parseShippingThresholdVnd(env: EnvSnapshot): number {
  const raw = env.FREE_SHIPPING_THRESHOLD_VND;
  const threshold = raw === undefined ? 500_000 : Number(raw);

  if (!Number.isSafeInteger(threshold) || threshold < 0) {
    throw new Error("Invalid shipping threshold");
  }
  return threshold;
}

function buildPolicy(env: EnvSnapshot): ShippingPolicy {
  return {
    freeThresholdVnd: parseShippingThresholdVnd(env),
    standardFeeVnd: 30_000,
  };
}
```

Trong ứng dụng, bootstrap chịu trách nhiệm nạp cấu hình **trước** khi gọi `buildPolicy(...)`, sau đó tạo calculator và mới phục vụ request. Nhờ vậy, test có thể truyền môi trường giả vào `buildPolicy({ FREE_SHIPPING_THRESHOLD_VND: "300000" })` mà không sửa `process.env` toàn tiến trình.

**Cần phân biệt thêm:** nếu config được thiết kế là một **snapshot bất biến tại khởi động** thì việc đọc một lần không sai. Smell là **thời điểm đọc bị giấu hoặc thứ tự bắt buộc không được kiểm soát**, khiến test và entry point nhận những giá trị khác nhau.

### 5.2. Không nhầm “biến môi trường” với “trạng thái request”

Biến môi trường là cấu hình cấp **tiến trình**, thường không thích hợp để lưu ngưỡng theo từng tenant hoặc dữ liệu từng người dùng. Muốn dùng chính sách khác nhau theo request, đọc hoặc resolve policy bằng context request/cửa hàng rồi truyền vào hàm nghiệp vụ. Không biến `process.env` hoặc singleton cấu hình thành kênh vận chuyển thông tin request.

## 6. Khởi tạo tài nguyên bất đồng bộ: phụ thuộc vào `await`

Một service có thể cần kết nối database hoặc cổng gửi thông điệp. Đây là dependency thật, nhưng nếu khởi tạo bằng một biến toàn cục chưa sẵn sàng thì đường lỗi khó đoán.

### 6.1. Thiết kế dễ mắc lỗi

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

let inventoryGateway: InventoryGateway | undefined;

export async function initializeInventory(
  connect: () => Promise<InventoryGateway>
): Promise<void> {
  inventoryGateway = await connect();
}

export async function reserveStock(
  sku: string,
  quantity: number
): Promise<void> {
  if (!inventoryGateway) {
    throw new Error("Inventory not ready");
  }
  await inventoryGateway.reserve(sku, quantity);
}
```

Nếu bootstrap **gọi `initializeInventory(connect)` mà không chờ Promise hoàn tất** rồi bắt đầu nhận request, `reserveStock` có thể chạy trước khi gateway tồn tại. Test trước đó đã khởi tạo thành công sẽ khiến test sau chạy được, nhưng chạy riêng lại gặp `Inventory not ready`.

Một cách chữa tạm là bảo đảm startup `await initializeInventory(...)` trước khi serve. Điều này cần thiết cho thiết kế cũ nhưng **vẫn để trạng thái vòng đời bị giấu**. Nếu nhiều test/ứng dụng trong cùng tiến trình cần các gateway khác nhau, biến module vẫn có thể rò.

### 6.2. Tạo service sau khi dependency đã sẵn sàng

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

type InventoryService = {
  reserveStock(sku: string, quantity: number): Promise<void>;
};

function createInventoryService(
  gateway: InventoryGateway
): InventoryService {
  return {
    reserveStock(sku, quantity) {
      return gateway.reserve(sku, quantity);
    },
  };
}

async function bootstrapInventory(
  connect: () => Promise<InventoryGateway>
): Promise<InventoryService> {
  const gateway = await connect();
  return createInventoryService(gateway);
}
```

`bootstrapInventory` chỉ trả service sau khi `connect` hoàn tất. Caller không thể có `InventoryService` hợp lệ từ factory này trước khi gateway được cung cấp. Việc bắt đầu server, quản lý shutdown/cleanup và xử lý lỗi kết nối vẫn thuộc bootstrap; ví dụ chỉ minh họa **thứ tự khởi tạo được thể hiện trong luồng tạo đối tượng**.

### 6.3. Test với fake độc lập

```ts
import { expect, it, vi } from "vitest";

it("service dùng gateway được cấp riêng", async () => {
  const reserve = vi.fn(async (_sku: string, _quantity: number) => {});
  const gateway: InventoryGateway = { reserve };
  const service = createInventoryService(gateway);

  await service.reserveStock("BOOK-01", 2);

  expect(reserve).toHaveBeenCalledOnce();
  expect(reserve).toHaveBeenCalledWith("BOOK-01", 2);
});

it("bootstrap chờ tạo gateway trước khi trả service", async () => {
  const reserve = vi.fn(async (_sku: string, _quantity: number) => {});
  const connect = vi.fn(async (): Promise<InventoryGateway> => ({
    reserve,
  }));

  const service = await bootstrapInventory(connect);
  await service.reserveStock("BOOK-02", 1);

  expect(connect).toHaveBeenCalledOnce();
  expect(reserve).toHaveBeenCalledWith("BOOK-02", 1);
});
```

Ví dụ giả định các type/factory được export khi chuyển vào file module để test import. Hai test tạo **fake riêng**, không cần gọi initializer toàn cục hay phụ thuộc test trước đã kết nối. Với database thực, vẫn cần integration tests về connection lifecycle, transaction, retry và shutdown theo hợp đồng ứng dụng.

## 7. Vì sao test xanh khi chạy riêng nhưng đỏ khi chạy cả suite?

Có thể có nhiều nguyên nhân, không chỉ global data. Hãy phân loại để tránh chữa sai:

| Dấu hiệu | Giả thuyết cần xác minh | Bằng chứng cần tìm |
| --- | --- | --- |
| Test B chỉ lỗi sau test A trong cùng worker | A ghi module/global state và không hoàn nguyên. | Quan sát trước/sau state, thử chạy nhóm theo thứ tự khác. |
| Chạy nhiều file song song mới lỗi | Dữ liệu ngoài bị dùng chung: database, cache, file tạm, cổng mạng, tài khoản test. | Resource ID, tên bảng/schema/khóa cache, trace thời gian. |
| Test lỗi ngay lần chạy đầu khi import module | Cấu hình hoặc singleton đã được đọc quá sớm. | Module graph, bootstrap order, import-time side effect. |
| Test qua khi chạy cả suite nhưng lỗi khi chạy riêng | Test đang dựa vào initializer/fixture khác vô tình chạy trước. | Chạy test độc lập và kiểm tra setup/teardown bắt buộc. |
| Lỗi thất thường theo thời điểm | Async init chưa await, timer, race, sử dụng clock thực. | Deferred Promise, fake clock, trace thứ tự event. |
| Test B đỏ sau khi fake/mock được thay đổi | Mocks/spies/timer không được restore hoặc thư viện giữ tham chiếu đã mock. | Hoàn nguyên mock, phạm vi stub và khởi tạo fixture. |
| Chỉ thất bại theo múi giờ/môi trường | Đọc môi trường hoặc locale tại import/runtime không nhất quán. | Config snapshot, timezone, locale, seed ngẫu nhiên. |

Một test suite không ổn định có thể do **shared global data**, nhưng cũng có thể do external resource, concurrency hoặc clock. **Đừng lập tức dùng `vi.resetModules()` ở mọi test** mà chưa xác định nguồn phụ thuộc.

### Bài kiểm tra theo thứ tự có giá trị gì?

Trong phạm vi được runner hỗ trợ, có thể thử:

- Chạy test đang lỗi **một mình** và trong **cả suite**, ghi rõ pool/isolation/cấu hình.
- Thay đổi thứ tự các test có nghi vấn **trong một môi trường có chia sẻ state đã xác nhận**, quan sát test nào làm nhiễm bẩn.
- Lặp lại test trong một tiến trình mới để so sánh với cùng tiến trình.
- Chụp snapshot trạng thái toàn cục ở `beforeEach`/`afterEach` (không ghi dữ liệu nhạy cảm) để xác nhận phép ghi.
- Dùng fake clock hoặc Promise có thể điều khiển để ép hai thứ tự bất đồng bộ, thay vì dựa vào timing tình cờ.

**Lưu ý:** việc một lần chạy đảo thứ tự thành công chỉ gợi ý nguyên nhân; vẫn cần tìm **điểm ghi, scope chia sẻ và hợp đồng** trước khi sửa.

## 8. Reset test chỉ là cơ chế dọn dẹp, không phải sửa thiết kế

Trong môi trường test, có thể cần reset cấu hình, mock và tài nguyên. Nhưng mỗi cách có phạm vi giới hạn.

| Cách làm | Có thể giúp gì? | Không nên hiểu sai |
| --- | --- | --- |
| `beforeEach` tạo fixture mới | Mỗi test bắt đầu từ dữ liệu dự kiến. | Không xóa được mọi singleton hoặc tài nguyên ngoài tiến trình. |
| `afterEach` hoàn nguyên config đã sửa | Tránh test sau thừa hưởng setter. | Nếu test bị ngắt giữa chừng hoặc một module đã chụp giá trị cũ, vẫn cần xử lý. |
| `vi.restoreAllMocks()` | Khôi phục các spy/mock được Vitest quản lý theo cơ chế hỗ trợ. | **Không** reset biến module do ứng dụng tự tạo. |
| `vi.resetModules()` | Xóa module cache của Vitest để các lần import động tiếp theo có thể đánh giá lại. | **Không** tự cập nhật tham chiếu từ import tĩnh đã có; không xóa `globalThis` hay tài nguyên ngoài. |
| `vi.stubEnv(...)` và `vi.unstubAllEnvs()` | Kiểm soát và hoàn nguyên biến môi trường được stub trong test. | Không thay đổi `const` đã chụp giá trị lúc module import. |
| Test database/schema/cache riêng | Cô lập dữ liệu ngoài theo test hoặc worker. | Cần dọn đúng tài nguyên và xử lý khi chạy song song. |

### Tình huống cần cô lập module khi test import-time

Nếu thật sự đang kiểm thử một **module có ý nghĩa đọc config tại import-time**, có thể dùng một test chuyên biệt và import động sau khi chuẩn bị môi trường:

```ts
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it("đọc ngưỡng tại thời điểm import trong module test", async () => {
  vi.stubEnv("FREE_SHIPPING_THRESHOLD_VND", "300000");
  vi.resetModules();

  // Dynamic import sau khi stub; tránh static import ở đầu file.
  const config = await import("./config");
  expect(config.freeThresholdVnd).toBe(300_000);
});
```

Test này có mục đích **chứng minh hành vi import-time**, không phải đề xuất mọi module phải đọc config như vậy. Kết quả phụ thuộc module `config.ts` thực sự có đoạn xuất `freeThresholdVnd` ở mục 5 và cách runner chạy bộ test. Nếu một module khác đã giữ tham chiếu hay đóng gói giá trị cũ, reset module cache **không tự cập nhật object đó**.

Đối với logic nghiệp vụ thuần, test bằng **tiêm config tường minh** vẫn đơn giản hơn phải điều khiển module cache và biến môi trường trên mọi test.

### Dùng `try/finally` hoặc teardown khi bắt buộc phải sửa shared state

Nếu đang xử lý legacy code chưa thể refactor ngay, có thể quản lý vòng đời tạm:

```ts
const original = getCurrentPolicyForTest();
try {
  configureShippingPolicy(partnerPolicy);
  // Thực hiện các assertion liên quan.
} finally {
  configureShippingPolicy(original);
}
```

Đây là **phác thảo cách hoàn nguyên** với hàm `getCurrentPolicyForTest` giả định do test helper được kiểm soát cung cấp; không phải API của ví dụ ở mục 3. Nó giúp tránh một test để lại trạng thái khi assertion ném lỗi, nhưng **không ngăn test song song ghi vào cùng biến** hoặc một callback bất đồng bộ tiếp tục chạy sau khi hoàn nguyên.

Vì thế, cần **cô lập shared state theo test/worker** hoặc thiết kế lại dependency khi thực tế cho phép; teardown không thay thế ranh giới sở hữu tốt.

## 9. Import cycle, singleton và những trường hợp hay bị bỏ sót

### 9.1. Vòng phụ thuộc module có thể gây lỗi thứ tự đánh giá

Khi module A và B import qua lại, việc đọc một export trong lúc module chưa hoàn tất khởi tạo có thể dẫn đến giá trị chưa sẵn sàng hoặc lỗi thời điểm truy cập (tùy kiểu module, cách transpile và runtime). Không nên “chữa” bằng một thứ tự import ngẫu nhiên trong test.

Nếu lỗi chỉ xuất hiện sau khi thay đổi import order, hãy vẽ **module dependency graph**, tách điểm khởi tạo chung ra một nơi rõ owner, hoặc truyền dependency vào lúc xây đối tượng. **Không suy đoán một vòng import chắc chắn là nguyên nhân** nếu chưa xem stack trace và semantics thực tế.

### 9.2. Singleton có thể là đúng phạm vi hoặc sai phạm vi

Một connection pool dùng chung cho nhiều request là lựa chọn phổ biến nếu lifecycle được quản lý. Một biến `currentUserId` hoặc `activeTenantPolicy` dùng chung trong singleton xử lý các request khác nhau lại có nguy cơ rò dữ liệu.

| Trạng thái | Phạm vi phù hợp thường gặp | Cần kiểm tra |
| --- | --- | --- |
| Connection pool | Ứng dụng/tiến trình | Tạo một lần, chờ ready, đóng đúng lúc. |
| Configuration snapshot không đổi | Ứng dụng/phiên bản triển khai | Parse/validate trước khi phục vụ request. |
| ID người dùng hiện tại | **Request/session** | Không đọc/ghi qua biến global dùng chung cho mọi request. |
| Chính sách giá theo merchant | Merchant/request/context phù hợp | Không để setter global đổi policy của request khác. |
| Cache kết quả theo tenant | Cache có key và vòng đời phù hợp | Tránh dùng key thiếu tenant, định nghĩa invalidation. |
| Counter/metric tích lũy | Tiến trình hoặc tập trung, theo đặc tả | Tính đồng thời, reset trong test và dữ liệu cần quan sát. |

Đây là những **gợi ý về scope**, không thay thế thiết kế hạ tầng cụ thể. Một dữ liệu có chủ sở hữu rõ và bất biến có thể được chia sẻ an toàn; một đối tượng mutable bị dùng xuyên các request thì cần xem xét cả security và concurrency.

### 9.3. Trạng thái global trong trình duyệt

Một SPA có thể có store tập trung hợp lệ. Global Data trở thành smell khi **component A tự mutate state mà component B không biết**, khi việc mount/unmount thay đổi kết quả, hoặc khi test giả định store mới nhưng tái sử dụng singleton của test trước.

Cách giải thường là **action/command rõ ràng**, store factory cho test, selectors thuần và một chỗ sở hữu cập nhật, không nhất thiết “loại bỏ mọi global store”.

## 10. Quan sát và đo rủi ro trước khi refactor

Để xác định thứ tự khởi tạo/test có phải vấn đề thực, thu thập bằng chứng đúng phạm vi:

| Quan sát | Giả thuyết | Cách kiểm chứng |
| --- | --- | --- |
| Hàm được gọi trước bước `initialize` | Hidden temporal precondition | Trace startup, test đường không init, xem lỗi thực. |
| Một config setter có nhiều caller | Global state có nhiều writer | Tìm write sites, scope, đường request và owner. |
| Test xanh riêng, đỏ sau test khác | Test pollution | So state trước/sau, chạy trong cùng worker và thay thứ tự có kiểm soát. |
| Kết quả đổi khi import order đổi | Import-time side effect / cycle | Kiểm tra module graph, môi trường và thời điểm đánh giá. |
| Dữ liệu tenant A xuất hiện ở request B | State bị chia sẻ sai scope | Trace context và cache key, rà soát bảo mật; không ghi dữ liệu nhạy cảm. |
| Phát sinh lỗi `not initialized` ngẫu nhiên | Async startup race | Dùng controllable Promise, xem chỗ thiếu `await`. |
| Xóa state global làm caller phức tạp hơn | Dependency ranh giới chưa đúng | Cân nhắc factory/context ở owner phù hợp thay vì chuyền mọi thứ khắp nơi. |

Một số số liệu có ích: số nơi ghi state, số caller phụ thuộc initializer, số test thất bại khi đảo thứ tự trong môi trường kiểm soát, số lần lỗi startup, mức chồng lấn resource giữa test và số nơi phải sửa khi policy đổi.

**Đừng dùng ngưỡng máy móc.** Một biến global có **một writer duy nhất nhưng writer chạy sai thời điểm** vẫn là bug. Nhiều reader của một cấu hình bất biến lại có thể hoàn toàn tốt.

## 11. Quy trình chẩn đoán và thay đổi nhỏ

```mermaid
flowchart TD
    A["Test lỗi theo thứ tự hoặc startup không ổn định"] --> B["Xác định state/tài nguyên gây khác biệt"]
    B --> C["Lập bảng owner, writer, reader, lifecycle"]
    C --> D["Vẽ thứ tự init / import / request / test"]
    D --> E{"Dependency thật sự thuộc scope nào?"}
    E -- "Ứng dụng, bất biến" --> F["Parse/validate tại bootstrap, dùng snapshot rõ"]
    E -- "Request / tenant" --> G["Truyền policy hoặc tạo context/instance riêng"]
    E -- "Tài nguyên bất đồng bộ" --> H["Await init trước khi expose service"]
    F --> I["Test đầu vào/đầu ra và các thứ tự quan trọng"]
    G --> I
    H --> I
    I --> J{"Giữ hành vi cần thiết và độc lập hơn?"}
    J -- "Chưa" --> K["Xem lại coupling, lỗi, compatibility"]
    K --> C
    J -- "Có" --> L["Đọc diff, ghi contract và dừng"]
```

Các bước cụ thể:

1. **Nêu lỗi có thể tái hiện.** “Test báo giá mặc định đỏ sau test đối tác” rõ hơn “Global Data xấu”.
2. **Khoanh vùng state.** Xác định object, module, singleton, environment, cache hay external resource nào có trạng thái.
3. **Lập danh sách writer và reader.** Ai khởi tạo, ai sửa, ai đọc? Có tác dụng phụ khi import không?
4. **Xác định thứ tự bắt buộc.** Bootstrap → parse config → kết nối resource → tạo service → nhận request; test setup → test → teardown.
5. **So khớp vòng đời với phạm vi sử dụng.** Cấu hình app khác chính sách tenant; request ID khác metric toàn tiến trình.
6. **Viết characterization tests cho kết quả hiện có.** Bao gồm trường hợp khởi tạo, thất bại, đúng ngưỡng, hai policy khác nhau, chạy riêng và trong suite khi phù hợp.
7. **Thực hiện thay đổi tối thiểu.** Truyền dependency, tạo calculator riêng, tách khâu config parse hoặc làm bootstrap trả object đã sẵn sàng.
8. **Kiểm tra tương thích.** Public API, thứ tự lỗi, thời điểm kết nối, reset test và các môi trường triển khai.
9. **Chạy test, xem diff và xác nhận không còn state pollution.** Không sửa luôn một chính sách giá hoặc business rule không liên quan trong cùng bước.
10. **Dừng ở ranh giới đã giải quyết vấn đề.** Không cần tạo DI framework cho một helper nhỏ; cũng không nên bỏ qua một global store hợp lệ nếu owner và scope của nó đã rõ.

## 12. Những sai lầm hay gặp

**Chỉ thêm `beforeEach(resetAll)` rồi coi như đã sửa.** Nó có thể làm test xanh trong môi trường tuần tự nhưng bug tenant dùng chung state vẫn tồn tại ở runtime, hoặc những callback bất đồng bộ vẫn tiếp tục ghi sau teardown.

**Tin rằng `vi.restoreAllMocks()` xóa mọi trạng thái.** Mocks khác với biến module, biến môi trường, database và cache. Mỗi lớp state cần cơ chế xử lý riêng.

**Đổi import order ngẫu nhiên cho hết lỗi.** Nếu dependency cần một bước khởi tạo, hãy thể hiện điều đó trong bootstrap hoặc chữ ký của factory, không dựa vào may rủi của module graph.

**Đọc environment tại import mà test lại sửa environment sau import.** Giá trị đã chụp sẽ không tự cập nhật; cần test đúng thời điểm hoặc chuyển sang parse config có input tường minh.

**Đưa tất cả state vào một `AppContext` khổng lồ.** Rời khỏi biến global nhưng vẫn che phụ thuộc nếu mọi hàm được truyền một object chứa database, user, policy, logger và các cờ không cần thiết. Chọn context theo trách nhiệm thật.

**Biến singleton app thành request-scoped một cách máy móc.** Connection pool không nhất thiết phải tạo lại cho mỗi request; cần giữ scope đúng để tránh chi phí và lỗi vận hành.

**Giữ policy request trong singleton chỉ vì DI container tiện.** Singleton có thể dùng chung cho nhiều request; nếu state thuộc merchant/tenant, phải cách ly và kiểm soát vòng đời.

**Quên API/contract khi đổi thiết kế.** Chuyển hàm một tham số thành hai tham số, đổi Promise sang số hoặc làm thay đổi thời điểm ném lỗi có thể phá client bên ngoài.

**Test chỉ kiểm tra số tiền cuối.** Một request có thể nhận đúng kết quả tình cờ khi chạy riêng nhưng dùng sai policy dưới tải thật; cần test cả ranh giới lựa chọn policy.

**Nhầm lack of coverage với lack of initialization.** Một đường job hiếm không được test có thể vẫn dùng initializer cần thiết. Phải kiểm tra entry point và môi trường được hỗ trợ.

**Xem việc cô lập state là đủ để sửa mọi race.** Nếu nhiều request thao tác cùng bản ghi database, transaction/locking/idempotency vẫn là vấn đề riêng; truyền config không tự giải quyết các tranh chấp dữ liệu ngoài tiến trình.

## 13. Bài tập thực hành: locale và test chạy không ổn định

Một ứng dụng tạo nhãn tổng tiền theo ngôn ngữ:

```ts
// locale.ts
let activeLocale: "vi-VN" | "en-US" = "vi-VN";

export function setLocale(locale: "vi-VN" | "en-US"): void {
  activeLocale = locale;
}

export function formatOrderCount(count: number): string {
  return activeLocale === "vi-VN"
    ? "Số đơn: " + String(count)
    : "Orders: " + String(count);
}
```

Hai test giả định:

```ts
import { expect, it } from "vitest";
import { formatOrderCount, setLocale } from "./locale";

it("trả nhãn tiếng Anh", () => {
  setLocale("en-US");
  expect(formatOrderCount(2)).toBe("Orders: 2");
});

it("trả nhãn mặc định tiếng Việt", () => {
  expect(formatOrderCount(2)).toBe("Số đơn: 2");
});
```

**Giả định:** hai test trong ví dụ cùng dùng một instance module, có thể chạy theo hai thứ tự khác nhau. Ứng dụng thật cần hỗ trợ hai locale **theo từng request**.

### Câu hỏi

1. Vì sao test tiếng Việt có thể xanh khi chạy riêng nhưng đỏ sau test tiếng Anh?
2. Biến nào là state chia sẻ? Chữ ký `formatOrderCount(count)` đang giấu dependency gì?
3. Nếu thêm `afterEach(() => setLocale("vi-VN"))`, điều gì được cải thiện và điều gì vẫn chưa được giải quyết ở production?
4. Viết lại API để hỗ trợ locale cho từng request mà không dùng setter module.
5. Nếu cần hiển thị theo locale được lưu trong tài khoản, nên đọc tài khoản ở formatter hay ở service/caller trước khi format?
6. Nếu có một bảng tên tháng tĩnh bất biến dùng chung, có bắt buộc chuyển nó thành request-scoped không?

### Gợi ý lời giải

`setLocale("en-US")` thay đổi biến `activeLocale` trong module. Test sau thừa hưởng giá trị ấy nếu dùng cùng instance, nên `formatOrderCount(2)` trả `"Orders: 2"` thay vì `"Số đơn: 2"`. Test tiếng Việt chạy riêng từ trạng thái mặc định sẽ xanh.

Một hướng sửa đơn giản:

```ts
type Locale = "vi-VN" | "en-US";

export function formatOrderCount(
  count: number,
  locale: Locale
): string {
  return locale === "vi-VN"
    ? "Số đơn: " + String(count)
    : "Orders: " + String(count);
}
```

Các test không phụ thuộc thứ tự:

```ts
import { expect, it } from "vitest";
import { formatOrderCount } from "./locale";

it("format tiếng Anh theo đầu vào tường minh", () => {
  expect(formatOrderCount(2, "en-US")).toBe("Orders: 2");
});

it("format tiếng Việt theo đầu vào tường minh", () => {
  expect(formatOrderCount(2, "vi-VN")).toBe("Số đơn: 2");
});

it("hai locale không ảnh hưởng lẫn nhau", () => {
  expect(formatOrderCount(3, "vi-VN")).toBe("Số đơn: 3");
  expect(formatOrderCount(3, "en-US")).toBe("Orders: 3");
  expect(formatOrderCount(3, "vi-VN")).toBe("Số đơn: 3");
});
```

`afterEach` hoàn nguyên có thể giảm rò state giữa test trong một môi trường được điều phối tuần tự, nhưng **không ngăn request A thay locale toàn cục trong lúc request B đang format**. Vì locale thuộc request/tài khoản, caller hoặc service có trách nhiệm tải/xác định locale rồi truyền giá trị hợp lệ xuống formatter; formatter thuần không cần tự truy cập database hay biến module.

Một bảng dữ liệu bất biến dùng chung có thể được khai báo một lần ở phạm vi module và đọc từ nhiều nơi; **không cần tạo bản sao theo request** nếu nó thực sự không chứa state theo người dùng và không thể bị mutate ngoài ý muốn.

### Kiểm tra sau khi sửa

| Trường hợp | Kỳ vọng |
| --- | --- |
| Hai test chạy độc lập | Mỗi test cho kết quả theo locale truyền vào. |
| Hai test chạy đảo thứ tự trong cùng worker | Không thay đổi kết quả. |
| Hai request dùng hai locale trong cùng tiến trình | Không làm nhiễm locale của nhau. |
| Locale đầu vào không thuộc hai giá trị hỗ trợ | Boundary validate và báo lỗi/default theo đặc tả, không dựa vào global fallback ẩn. |
| Một hằng mapping locale bất biến được import ở nhiều file | Không coi là smell chỉ vì nằm ở phạm vi module. |

## 14. Checklist khi review Global Data và test-order dependence

1. **Dữ liệu nào được chia sẻ?** Module variable, singleton, cache, environment, `globalThis` hay tài nguyên ngoài?
2. **Nó có mutable không?** Ai có thể ghi, và phép ghi có xảy ra trong request, bootstrap hoặc test?
3. **Ai sở hữu và vòng đời hợp lệ là gì?** Ứng dụng, request, tenant, session, test hay job?
4. **Có precondition về thứ tự khởi tạo bị giấu không?** Phải gọi initializer/await/import nào trước khi sử dụng?
5. **Có đọc cấu hình tại import-time không?** Test hoặc entry point có thiết lập môi trường quá muộn?
6. **Chạy test riêng và chạy suite có khác kết quả không?** Đã xác định phạm vi chia sẻ trong runner thay vì đoán?
7. **Mocks, cache và external resources có được cô lập đúng phạm vi không?** Có hiểu giới hạn của reset/teardown?
8. **Có test tái hiện sự rò rỉ không?** Hai policy, hai request, hai locale hoặc hai instance có ảnh hưởng lẫn nhau?
9. **Có thể đưa dependency vào chữ ký hoặc factory không?** Có giữ API rõ thay vì tạo một context khổng lồ?
10. **Khởi tạo tài nguyên async đã được await trước khi sử dụng chưa?** Lifecycle và lỗi startup có rõ?
11. **Public contract có thay đổi không?** Signature, Promise, default, lỗi và versioning đã được xem xét?
12. **Đã kiểm tra tác dụng phụ và đồng thời chưa?** State trong memory khác vấn đề transaction/locking ngoài hệ thống.
13. **Lợi ích có tương xứng không?** Không cần xóa constant bất biến hay singleton đúng scope chỉ để giảm số biến global.
14. **Có điều kiện dừng không?** Đã làm rõ dependency và loại bỏ thứ tự ẩn ở use case cần thiết, không mở rộng refactor ngoài nhiệm vụ?

**Kết luận:** Global Data gây khó bảo trì khi kết quả một lời gọi phụ thuộc vào **ai đã khởi tạo hoặc sửa state trước đó**, trong khi điều kiện ấy không nằm trong hợp đồng. Test đổi thứ tự mới hỏng và startup chỉ lỗi ở một trình tự import là những tín hiệu quan trọng, nhưng phải điều tra chính xác phạm vi chia sẻ. Hãy làm rõ **owner, lifecycle, reader, writer và thời điểm sẵn sàng**; truyền dependency hoặc tạo context riêng khi thích hợp; dùng test để xác minh tính độc lập; và giữ các singleton/hằng số hợp lệ nếu chúng có trách nhiệm rõ. Mục tiêu là giảm **phụ thuộc thứ tự ẩn**, không phải xóa mọi dữ liệu dùng chung.
