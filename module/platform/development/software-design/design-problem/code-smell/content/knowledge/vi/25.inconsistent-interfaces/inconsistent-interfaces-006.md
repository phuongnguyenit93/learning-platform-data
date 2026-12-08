# Hợp nhất phần chung sau khi hiểu rõ các khác biệt về ngữ nghĩa

Hai nhà cung cấp có thể cùng trả lời câu hỏi "giao đơn hàng này mất bao nhiêu tiền?" nhưng một bên trả **giá đã cam kết**, bên kia chỉ trả **ước tính chưa bao gồm phí hải quan**. Nếu ứng dụng chuẩn hóa cả hai bằng một hàm `getShippingFee(): number`, các màn hình sẽ dễ dùng hơn về mặt cú pháp, nhưng cũng có thể hiển thị giá ước tính như giá cuối cùng và cho phép xác nhận đơn sai điều kiện.

Đây là bài toán thường gặp khi xử lý **Inconsistent Interfaces** (*giao diện thiếu thống nhất*). Một số khác biệt chỉ là tên phương thức hoặc cách biểu diễn dữ liệu; một số khác biệt nói lên **hai hợp đồng không tương đương**. Refactoring chỉ nên hợp nhất phần thực sự chung **sau khi** đã hiểu ngữ nghĩa, thay vì ép mọi implementation vào một mẫu chữ ký giống nhau.

Bài học thuộc chương **Giao diện thiếu thống nhất** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc. Trọng tâm của bài:

> **Hợp nhất giao diện tốt là giảm kiến thức đặc thù mà caller phải mang, đồng thời giữ nguyên những khác biệt có ý nghĩa về kết quả, bảo đảm, lỗi, thời điểm và khả năng thực hiện. Một API đồng nhất về cú pháp nhưng che mất ngữ nghĩa có thể nguy hiểm hơn những API khác nhau ban đầu.**

Mục tiêu không phải "mọi adapter phải có cùng số phương thức". Mục tiêu là **người sử dụng nhận được một hợp đồng đúng, kiểm thử được và không phải tự suy đoán hành vi của từng provider**.

## 1. Inconsistent Interfaces: giống khác ở những tầng nào?

Một hệ thống có thể làm cùng một việc qua nhiều API với tên, đầu vào hoặc hợp đồng khác nhau:

~~~ts
// Ví dụ tên API; chưa phản ánh đầy đủ hợp đồng:
domesticCarrier.quoteDomestic({ zip, massGrams });
globalCarrier.estimateWorldwide({
  postal_code: zip,
  billable_weight_kg: massKg,
});
~~~

Hai tên gọi khác nhau chưa chắc là code smell. Từ `quote` và `estimate` có thể nhấn mạnh **độ chắc chắn khác nhau**. Ngược lại, hai phương thức cùng tên `getQuote` vẫn có thể không thay thế được cho nhau nếu một bên trả giá cam kết, bên kia trả giá gần đúng.

### 1.1. Ba tầng khác biệt cần tách

| Tầng | Ví dụ | Có thể hợp nhất bằng cách nào? |
| --- | --- | --- |
| **Khác biệt hình thức (syntactic)** | `postalCode` so với `zip`, `getById` so với `find` | Đặt tên/hợp đồng thống nhất hoặc adapter |
| **Khác biệt biểu diễn (representational)** | Gram so với kilogram; millisecond epoch so với ISO date; dữ liệu lồng sâu so với phẳng | Chuyển đổi đơn vị, mapping dữ liệu, validation |
| **Khác biệt ngữ nghĩa (semantic)** | Giá cam kết so với giá ước tính; authorization so với capture; không hỗ trợ so với lỗi mạng | Giữ khác biệt trong type/result, khả năng và workflow |

Đổi tên `estimateWorldwide` thành `getQuote` chỉ giải quyết tầng thứ nhất. Nếu vẫn trả về giá ước tính nhưng type kết quả tuyên bố là `finalTotal`, ta đã **làm mất sự thật nghiệp vụ**.

### 1.2. Dấu hiệu đáng điều tra trong codebase

- Các caller có nhiều nhánh `if (provider === "A")` và `switch` để tự mapping dữ liệu.
- Mỗi team có một wrapper riêng cho cùng một SDK, khiến lỗi và đơn vị tiền bị xử lý khác nhau.
- Một thay đổi provider làm phải sửa controller, UI, batch, service và integration tests.
- Các method cùng mục đích nhưng truyền `null`, `undefined`, ném exception hoặc trả mã lỗi theo những quy ước khác nhau.
- Cùng một từ "success" nhưng một nơi nghĩa là *đã nhận yêu cầu*, nơi khác nghĩa là *đã hoàn tất*.
- Interface chung có quá nhiều cờ `supportsX`, tham số tùy chọn hoặc `any` để che những capability không giống nhau.
- Consumer phải import kiểu SDK chỉ để đọc một giá trị nghiệp vụ.

**Không nên chẩn đoán chỉ từ số phương thức khác tên**. Cần xem mức phụ thuộc của caller, lịch sử sửa lỗi, lý do thay đổi và semantics khi thực thi.

## 2. Hợp nhất phần chung khác với ép tất cả thành cùng một hành vi

Hai implementation có thể chia sẻ:

1. **Đầu vào chung:** yêu cầu giao hàng có vùng, mã bưu chính, khối lượng.
2. **Hành vi truy vấn chung:** thử lấy một báo giá vận chuyển cho yêu cầu hợp lệ.
3. **Thông tin hiển thị chung:** nhà cung cấp, mã báo giá, tiền tệ, khoảng thời gian giao dự kiến.
4. **Lỗi/capability chung có thể định nghĩa:** không hỗ trợ tuyến, dữ liệu sai, lỗi dịch vụ tạm thời.

Nhưng vẫn khác ở:

- **Mức độ cam kết:** báo giá có thể được dùng để chốt giao dịch hay chỉ để tham khảo.
- **Phạm vi chi phí:** giá đã bao gồm những khoản nào, còn khoản nào chưa biết.
- **Thời điểm hiệu lực:** hết hạn lúc nào, giá có thể đổi không.
- **Hình thức vận chuyển được hỗ trợ:** nội địa, quốc tế, hàng quá khổ.
- **Chính sách lỗi và retry:** timeout không đồng nghĩa không có dịch vụ.

Thiết kế tốt là **hợp nhất bốn phần đầu nếu chúng thật sự tương đương**, rồi biểu diễn các khác biệt còn lại bằng kiểu và điều kiện sử dụng rõ.

### 2.1. Một bảng đối chiếu hợp đồng trước khi viết interface

Giả sử có hai provider giả định:

| Thuộc tính | LocalFast | GlobalShip | Quyết định thiết kế |
| --- | --- | --- | --- |
| Phạm vi | Giao nội địa | Giao quốc tế | `not_supported` có nghĩa rõ |
| Input khối lượng | Gram nguyên | Kilogram tính cước, làm tròn lên **kg nguyên** | Adapter chuyển đổi theo hợp đồng từng provider |
| Kết quả tiền | `totalCents` đã gồm các phụ phí trong phạm vi báo giá | `baseCents + fuelSurchargeCents`, **chưa gồm hải quan** | Không gộp cả hai thành `finalTotalCents` |
| Mức chắc chắn | Giá cam kết tới hạn đã cấp | Giá ước tính, không cam kết thanh toán cuối | `kind: "firm" \| "estimate"` |
| Thời hạn | ISO timestamp | Unix epoch milliseconds | Chuẩn hóa `expiresAtMs` |
| Thời gian giao | Một số ngày làm việc dự kiến | Khoảng ngày làm việc sớm/muộn | Chuẩn hóa khoảng `min/max` nhưng không bịa "ngày chính xác" |
| Mã tham chiếu | `reference` | `quoteRef` | Chuẩn hóa `quoteId` |
| Không hỗ trợ tuyến | LocalFast không phục vụ quốc tế | GlobalShip không phục vụ nội địa | Kết quả phân biệt "không hỗ trợ" |
| Timeout | Promise bị reject | Promise bị reject | Không biến timeout thành giá 0 hoặc `not_supported` |

Đây là **giả định cụ thể của ví dụ**, không phải đặc tả của nhà vận chuyển ngoài đời thực. Khi làm dự án thật, bảng phải được xác minh từ hợp đồng provider, dữ liệu mẫu, người sở hữu nghiệp vụ và các test hiện có.

### 2.2. Tập hợp thuộc tính chung không đồng nghĩa thay thế tùy ý

Nếu `LocalFast` chỉ hỗ trợ nội địa và `GlobalShip` chỉ hỗ trợ quốc tế, cả hai có thể triển khai một thao tác **truy vấn báo giá**, nhưng caller không được giả định **mọi provider phục vụ mọi tuyến**.

Nếu một hàm cần *báo giá có thể dùng để xác nhận đơn*, nó không thể nhận kết quả `estimate` rồi xử lý như `firm`. Hợp đồng phải chỉ rõ trường hợp nào phù hợp và cách caller phản ứng khi chưa đủ thông tin.

## 3. Những câu hỏi ngữ nghĩa cần trả lời trước khi gộp

### 3.1. Đầu vào có cùng nghĩa không?

Một API nhận `weightGrams`; API khác nhận `billable_weight_kg`. Việc đổi đơn vị có thể cần **làm tròn theo quy tắc tính cước**, không phải chỉ chia 1.000 rồi giữ số thập phân.

~~~ts
// Nếu nhà vận chuyển B yêu cầu kg nguyên và làm tròn lên:
const billableWeightKg = Math.ceil(weightGrams / 1_000);
~~~

Với 1.001 gram, `billableWeightKg` là 2, không phải 1,001. Nếu provider quy định làm tròn theo bước **0,5 kg**, đoạn mã trên sẽ sai; phải theo hợp đồng thật của provider.

Tương tự, `priceCents` và `amountMinor` chỉ có thể gộp khi **tiền tệ, đơn vị, thời điểm và chính sách làm tròn** tương đương. Không nên đặt tên chung `amount` rồi để caller tự đoán đơn vị.

### 3.2. Đầu ra có cùng bảo đảm không?

Hai giá trị cùng là `number` có thể là:

- **Giá đã cam kết** tới thời hạn cụ thể;
- **Giá ước tính** trước phụ phí;
- **Giá tối thiểu**;
- **Giá sau thuế**;
- **Giá lịch sử đã chốt**.

Đây không phải các biến thể chỉ về cú pháp. Nếu client cần hiển thị "Số tiền phải thanh toán", nó không được tự suy ra kết quả từ một `estimatedAmount`.

### 3.3. Lỗi và việc thiếu dữ liệu mang nghĩa gì?

`undefined` có thể mang nghĩa "không tìm thấy", "không hỗ trợ", "chưa thử" hoặc "dịch vụ chưa phản hồi". Các trạng thái ấy cần hướng xử lý khác nhau.

| Tình trạng | Ý nghĩa | Phản ứng thường hợp lý |
| --- | --- | --- |
| Không hỗ trợ tuyến | Provider không nhận loại yêu cầu này | Thử provider khác hoặc báo không phục vụ |
| Dữ liệu đầu vào sai | Yêu cầu không hợp lệ | Trả lỗi validation, không retry vô hạn |
| Hết thời hạn | Báo giá không còn hiệu lực | Lấy báo giá mới |
| Timeout/lỗi mạng | Chưa biết kết quả truy vấn | Retry có kiểm soát hoặc hiển thị trạng thái chưa xác định |
| Báo giá ước tính | Có chỉ báo chi phí nhưng chưa thể chốt | Hiển thị rõ ước tính, xử lý bước xác nhận riêng |
| Giá cam kết còn hiệu lực | Có thể dùng trong bước chốt *nếu* các điều kiện khác thỏa | Tiếp tục workflow theo hợp đồng |

**Một API trả `0` để diễn tả timeout rất nguy hiểm**: `0` còn có thể là phí vận chuyển miễn phí hợp lệ. Phải phân biệt **giá trị nghiệp vụ** với **trạng thái thành công/thất bại**.

### 3.4. Tác dụng phụ và idempotency có giống nhau không?

Hai phương thức có tên `createPayment` có thể khác ở việc một bên chỉ **authorize**, bên kia **capture** ngay. Hai thao tác đó **không tương đương**, dù đều trả mã giao dịch.

Nếu một API chỉ **đọc** mà API kia **tạo reservation** hoặc trừ tồn kho, đặt cả hai dưới tên `getQuote` mà không công bố side effect là sai hợp đồng. Với thao tác ghi, phải định nghĩa idempotency, retry, timeout và cách kiểm chứng trạng thái sau khi lỗi.

## 4. Ví dụ trước refactoring: caller tự xử lý hai API khác nhau

Ta xây một ví dụ TypeScript đủ nhỏ để theo dõi. Hai nhà vận chuyển giả định có API như bảng trên; tất cả số tiền bằng cent trong cùng đồng USD, nên ví dụ không xử lý chuyển đổi ngoại tệ.

### 4.1. Kiểu API nhà cung cấp

~~~ts
// carrier-sdks.ts
export interface LocalFastApi {
  quoteDomestic(input: {
    zip: string;
    massGrams: number;
  }): Promise<{
    reference: string;
    totalCents: number;
    etaDays: number;
    validUntilIso: string;
  }>;
}

export interface GlobalShipApi {
  estimateWorldwide(input: {
    postal_code: string;
    billable_weight_kg: number;
  }): Promise<{
    quoteRef: string;
    baseCents: number;
    fuelSurchargeCents: number;
    earliestBusinessDays: number;
    latestBusinessDays: number;
    expiresAtEpochMs: number;
    excludesCustomsDuties: true;
  }>;
}
~~~

Các interface trên là **hợp đồng giả định được cung cấp cho bài học**. TypeScript không tự bảo đảm dữ liệu JSON runtime hợp lệ, nên adapter sẽ kiểm tra những trường ảnh hưởng quan trọng đến kết quả.

### 4.2. Code trước: một số tiền cho mọi loại báo giá

~~~ts
// shipping-before.ts
import {
  type LocalFastApi,
  type GlobalShipApi,
} from "./carrier-sdks";

type RawShippingRequest = {
  destination: "domestic" | "international";
  postalCode: string;
  weightGrams: number;
};

export async function getShippingFeeBefore(
  request: RawShippingRequest,
  local: LocalFastApi,
  global: GlobalShipApi
): Promise<number> {
  if (request.destination === "domestic") {
    const quote = await local.quoteDomestic({
      zip: request.postalCode,
      massGrams: request.weightGrams,
    });
    return quote.totalCents;
  }

  const estimate = await global.estimateWorldwide({
    postal_code: request.postalCode,
    billable_weight_kg: Math.ceil(request.weightGrams / 1_000),
  });
  return estimate.baseCents +
    estimate.fuelSurchargeCents;
}
~~~

Hàm có vẻ tiện: bên gọi chỉ cần `number`. Nhưng nó **xóa đi** những thông tin khác nhau giữa hai nguồn:

- Phí nội địa là **giá cam kết**, phí quốc tế là **ước tính chưa gồm hải quan**.
- Không còn thời hạn hiệu lực, mã báo giá, khoảng ngày giao và cách nhận biết nên tính lại.
- Checkout dễ dùng con số quốc tế như tổng phải trả cuối cùng.
- Validation và policy lỗi có thể bị tản ra các caller khi xuất hiện ca đặc biệt.

Ngay cả khi `getShippingFeeBefore` tính đúng phép cộng `base + fuel`, **kiểu trả về vẫn không đủ diễn tả nghiệp vụ**. Đây là vấn đề **ngữ nghĩa hợp đồng**, không chỉ Duplicate Code.

### 4.3. Một cách "chuẩn hóa" sai khác

~~~ts
// Anti-pattern: xóa sự khác biệt bằng tên field đồng nhất.
type BadUnifiedQuote = {
  feeCents: number;
  guaranteed: boolean; // Caller có thể quên kiểm tra.
};
~~~

Một flag `guaranteed` đã tốt hơn việc chỉ trả `number`, nhưng một caller vẫn có thể dùng `feeCents` mà bỏ qua flag. Khi hai nhánh có **các trường và điều kiện sử dụng khác nhau**, một **discriminated union** giúp compiler bắt caller phân nhánh có chủ đích. Boolean không sai tuyệt đối; tuy nhiên không nên dùng nó để làm mờ hai kết quả mang ý nghĩa khác nhau.

## 5. Sau refactoring: thống nhất thao tác truy vấn, giữ khác biệt trong kiểu kết quả

Ta chọn hợp đồng chung **"yêu cầu báo giá"**, chứ không phải **"luôn trả giá cuối cùng"**. Kết quả có thể là báo giá có thể dùng, hoặc thông báo tuyến không được hỗ trợ. Báo giá dùng một tập trường chung và một trong hai biến thể **firm** và **estimate**.

### 5.1. Định nghĩa hợp đồng phía ứng dụng

~~~ts
// delivery-contract.ts
export type Destination = "domestic" | "international";

export type DeliveryRequest = Readonly<{
  destination: Destination;
  postalCode: string;
  weightGrams: number;
}>;

export type DeliveryQuoteCommon = Readonly<{
  provider: "local-fast" | "global-ship";
  quoteId: string;
  currency: "USD";
  etaBusinessDays: Readonly<{
    min: number;
    max: number;
  }>;
  expiresAtMs: number;
}>;

export type FirmQuote = DeliveryQuoteCommon & Readonly<{
  kind: "firm";
  totalCents: number;
}>;

export type EstimatedQuote = DeliveryQuoteCommon & Readonly<{
  kind: "estimate";
  estimatedCents: number;
  excludedCosts: readonly "customs-duties"[];
}>;

export type DeliveryQuote = FirmQuote | EstimatedQuote;

export type QuoteOutcome =
  | Readonly<{ kind: "available"; quote: DeliveryQuote }>
  | Readonly<{
      kind: "not_supported";
      reason: "route" | "weight";
    }>;

export interface DeliveryQuoteSource {
  getQuote(request: DeliveryRequest): Promise<QuoteOutcome>;
}
~~~

**Điểm cố ý trong thiết kế:**

- `getQuote` nói rõ thao tác *truy vấn*, không hứa luôn nhận được giá.
- `QuoteOutcome` phân biệt **có báo giá** với **không phục vụ tuyến**.
- `DeliveryQuote` phân biệt **firm** với **estimate**, nên checkout phải phân nhánh.
- `etaBusinessDays` luôn là khoảng; LocalFast có thể dùng `min === max` khi đối tác chỉ cung cấp một số ngày dự kiến. Điều này không tự biến dự kiến thành **cam kết giao đúng ngày**.
- `expiresAtMs` cùng một **đơn vị epoch milliseconds**.
- `excludedCosts` chỉ có trên estimate; caller thấy rõ phần chi phí chưa bao gồm.
- `provider` và `quoteId` giữ khả năng truy vết và tích hợp bước tiếp theo.

Trong thực tế, có thể tách interface **chỉ lấy firm quote** cho bước thanh toán và interface **lấy estimate** cho bước hiển thị nếu các consumer có nhu cầu và bảo đảm quá khác nhau. Ở đây hai dạng được gom trong **một truy vấn tìm khả năng giao**, còn logic xác nhận bắt buộc kiểm tra `kind`.

### 5.2. Quy ước lỗi ở lớp hợp đồng

`QuoteOutcome.not_supported` chỉ dành cho tình huống provider **đã được xác định là không nhận tuyến/khối lượng**. Nó không thay thế exception do request sai hoặc lỗi mạng:

- **Input không hợp lệ:** reject với lỗi validation.
- **Provider không phục vụ tuyến:** kết quả `not_supported`.
- **Timeout, lỗi xác thực provider, response hỏng:** reject hoặc lỗi tích hợp có kiểu; không gọi là "không hỗ trợ".
- **Giá ước tính:** `available` với `quote.kind === "estimate"`, không phải error.

Quy tắc này cần được ghi trong API docs và kiểm thử; nếu một hệ thống dùng `Result` thay exception, có thể mô hình hóa lỗi ở union riêng, nhưng không được vô tình coi timeout là `feeCents = 0`.

## 6. Đặt validation chung ở ranh giới, mapping riêng trong adapter

Các adapter nên dùng một hợp đồng đầu vào giống nhau, đồng thời **chịu trách nhiệm dịch chính xác ngữ nghĩa provider**. Không nên để consumer biết `quoteDomestic`, `estimateWorldwide`, đơn vị khối lượng hoặc JSON lồng sâu của SDK.

### 6.1. Hàm validation chung

~~~ts
// delivery-validation.ts
import {
  type DeliveryRequest,
} from "./delivery-contract";

export function assertValidDeliveryRequest(
  request: DeliveryRequest
): void {
  if (
    !request ||
    (request.destination !== "domestic" &&
     request.destination !== "international")
  ) {
    throw new Error("Unsupported destination value");
  }
  if (
    typeof request.postalCode !== "string" ||
    !request.postalCode.trim()
  ) {
    throw new Error("Postal code is required");
  }
  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
}

export function requireNonNegativeCents(
  value: number,
  field: string
): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("Invalid provider money field: " + field);
  }
}

export function requirePositiveDays(
  value: number,
  field: string
): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new Error("Invalid provider days field: " + field);
  }
}
~~~

Các validation này tập trung những điều **thực sự chung**: hình dạng request, cent không âm, số ngày làm việc dương. Quy tắc làm tròn khối lượng và trạng thái cam kết vẫn ở adapter tương ứng.

### 6.2. Adapter LocalFast — giá firm

~~~ts
// local-fast-adapter.ts
import { type LocalFastApi } from "./carrier-sdks";
import {
  type DeliveryQuoteSource,
  type DeliveryRequest,
  type QuoteOutcome,
} from "./delivery-contract";
import {
  assertValidDeliveryRequest,
  requireNonNegativeCents,
  requirePositiveDays,
} from "./delivery-validation";

export class LocalFastAdapter implements DeliveryQuoteSource {
  constructor(private readonly sdk: LocalFastApi) {}

  async getQuote(
    request: DeliveryRequest
  ): Promise<QuoteOutcome> {
    assertValidDeliveryRequest(request);
    if (request.destination !== "domestic") {
      return { kind: "not_supported", reason: "route" };
    }

    const raw = await this.sdk.quoteDomestic({
      zip: request.postalCode,
      massGrams: request.weightGrams,
    });

    requireNonNegativeCents(raw.totalCents, "totalCents");
    requirePositiveDays(raw.etaDays, "etaDays");
    const expiresAtMs = Date.parse(raw.validUntilIso);
    if (!Number.isFinite(expiresAtMs)) {
      throw new Error("Invalid provider expiry");
    }
    if (
      typeof raw.reference !== "string" ||
      !raw.reference.trim()
    ) {
      throw new Error("Invalid provider quote id");
    }

    return {
      kind: "available",
      quote: {
        kind: "firm",
        provider: "local-fast",
        quoteId: raw.reference,
        currency: "USD",
        totalCents: raw.totalCents,
        etaBusinessDays: {
          min: raw.etaDays,
          max: raw.etaDays,
        },
        expiresAtMs,
      },
    };
  }
}
~~~

Adapter không trả nguyên dữ liệu SDK; một consumer đọc `DeliveryQuote` không cần biết `validUntilIso`. Ở ví dụ, LocalFast là nhà cung cấp **giá cam kết theo hợp đồng giả định**, nên chỉ adapter này đặt `kind: "firm"`.

**Giới hạn:** code không mô tả giới hạn cân nặng thực tế của LocalFast; nếu provider giới hạn trọng lượng, cần thêm capability/validation dựa trên đặc tả, và có thể trả `not_supported: weight` khi biết chắc không hỗ trợ. Không nên bịa giới hạn chỉ để dùng hết mọi nhánh union.

### 6.3. Adapter GlobalShip — giá estimate

~~~ts
// global-ship-adapter.ts
import { type GlobalShipApi } from "./carrier-sdks";
import {
  type DeliveryQuoteSource,
  type DeliveryRequest,
  type QuoteOutcome,
} from "./delivery-contract";
import {
  assertValidDeliveryRequest,
  requireNonNegativeCents,
  requirePositiveDays,
} from "./delivery-validation";

export class GlobalShipAdapter implements DeliveryQuoteSource {
  constructor(private readonly sdk: GlobalShipApi) {}

  async getQuote(
    request: DeliveryRequest
  ): Promise<QuoteOutcome> {
    assertValidDeliveryRequest(request);
    if (request.destination !== "international") {
      return { kind: "not_supported", reason: "route" };
    }

    // Hợp đồng giả định của provider: làm tròn lên kg nguyên.
    const billableWeightKg =
      Math.ceil(request.weightGrams / 1_000);
    if (!Number.isSafeInteger(billableWeightKg)) {
      throw new Error("Billable weight out of range");
    }

    const raw = await this.sdk.estimateWorldwide({
      postal_code: request.postalCode,
      billable_weight_kg: billableWeightKg,
    });

    requireNonNegativeCents(raw.baseCents, "baseCents");
    requireNonNegativeCents(
      raw.fuelSurchargeCents,
      "fuelSurchargeCents"
    );
    requirePositiveDays(
      raw.earliestBusinessDays,
      "earliestBusinessDays"
    );
    requirePositiveDays(
      raw.latestBusinessDays,
      "latestBusinessDays"
    );

    if (
      raw.latestBusinessDays < raw.earliestBusinessDays
    ) {
      throw new Error("Invalid provider ETA range");
    }
    if (
      !Number.isFinite(raw.expiresAtEpochMs) ||
      !Number.isSafeInteger(raw.expiresAtEpochMs)
    ) {
      throw new Error("Invalid provider expiry");
    }
    if (
      typeof raw.quoteRef !== "string" ||
      !raw.quoteRef.trim()
    ) {
      throw new Error("Invalid provider quote id");
    }
    if (raw.excludesCustomsDuties !== true) {
      throw new Error("Unsupported provider cost semantics");
    }

    const estimatedCents =
      raw.baseCents + raw.fuelSurchargeCents;
    if (!Number.isSafeInteger(estimatedCents)) {
      throw new Error("Estimated cost exceeds safe integer range");
    }

    return {
      kind: "available",
      quote: {
        kind: "estimate",
        provider: "global-ship",
        quoteId: raw.quoteRef,
        currency: "USD",
        estimatedCents,
        excludedCosts: ["customs-duties"],
        etaBusinessDays: {
          min: raw.earliestBusinessDays,
          max: raw.latestBusinessDays,
        },
        expiresAtMs: raw.expiresAtEpochMs,
      },
    };
  }
}
~~~

Chú ý cách adapter **chủ động bảo toàn khác biệt**:

- `base + fuel` cho **estimatedCents**, không gán vào `totalCents`.
- `excludesCustomsDuties` được kiểm tra ở runtime; nếu SDK thay semantics, adapter báo lỗi thay vì lặng lẽ khẳng định một khoản chưa biết.
- Khối lượng đã được chuyển theo **quy tắc tính cước cụ thể**, không nằm rải rác ở UI/checkout.
- Lỗi response hỏng được nhận diện là **lỗi tích hợp**, không phải `not_supported`.
- `etaBusinessDays` giữ khoảng dự kiến, không làm giả một thời điểm giao chính xác.

Việc dữ liệu có chữ `expiresAt` **không làm ước tính trở thành cam kết**. Thời hạn ở đây chỉ nói kết quả ước tính còn được phép dùng để hiển thị/tham khảo trong một khoảng thời gian đã xác định.

### 6.4. Sơ đồ chuyển đổi

~~~mermaid
flowchart LR
    A["Consumer: DeliveryRequest"] --> I["DeliveryQuoteSource.getQuote"]
    I --> L["LocalFastAdapter"]
    I --> G["GlobalShipAdapter"]
    L --> LS["LocalFast SDK: gram, ISO, firm"]
    G --> GS["GlobalShip SDK: kg nguyên, epoch, estimate"]
    L --> F["QuoteOutcome.available + FirmQuote"]
    G --> E["QuoteOutcome.available + EstimatedQuote"]
    F --> U["Consumer phân nhánh theo kind"]
    E --> U
~~~

Hai adapter có một **hợp đồng truy vấn** ở phía ứng dụng, nhưng không che đi khác biệt nghiệp vụ giữa kết quả. Đây là **hợp nhất có chọn lọc**, không phải một tầng tên gọi duy nhất.

## 7. Caller sử dụng hợp đồng mới đúng cách

Một consumer hiển thị báo giá có thể hỗ trợ cả hai dạng. Một bước chốt đơn cần **giá firm còn hiệu lực**, nên không được coi estimate là kết quả đủ điều kiện.

### 7.1. Hiển thị rõ loại báo giá

~~~ts
// delivery-presentation.ts
import {
  type DeliveryQuote,
} from "./delivery-contract";

export function labelForQuote(
  quote: DeliveryQuote
): string {
  if (quote.kind === "firm") {
    return (
      "Phí cam kết: " + quote.totalCents +
      " cents (USD), hiệu lực tới " +
      new Date(quote.expiresAtMs).toISOString()
    );
  }

  return (
    "Phí ước tính: " + quote.estimatedCents +
    " cents (USD), chưa gồm " +
    quote.excludedCosts.join(", ")
  );
}
~~~

Đây là **chuỗi minh họa**; một UI production cần định dạng tiền, giờ địa phương, khả năng truy cập và bản dịch phù hợp. Nếu `expiresAtMs` của estimate cũng cần hiển thị, consumer có thể dùng trường chung; **không được bỏ nhãn ước tính**.

### 7.2. Bước chốt chỉ nhận báo giá firm và còn hạn

~~~ts
// delivery-checkout.ts
import {
  type DeliveryQuote,
  type FirmQuote,
} from "./delivery-contract";

export function isUsableFirmQuote(
  quote: DeliveryQuote,
  nowMs: number
): quote is FirmQuote {
  if (!Number.isFinite(nowMs)) {
    throw new Error("Invalid current time");
  }
  return quote.kind === "firm" &&
    quote.expiresAtMs > nowMs;
}

export function feeForCheckout(
  quote: DeliveryQuote,
  nowMs: number
): number {
  if (!isUsableFirmQuote(quote, nowMs)) {
    throw new Error("Firm shipping quote required");
  }
  return quote.totalCents;
}
~~~

Trong TypeScript, sau khi kiểm tra `kind === "firm"`, compiler cho phép đọc `totalCents`; nó không cho phép đọc trường ấy trên một `EstimatedQuote` hợp lệ. Đó là giá trị của **discriminated union**.

**Lưu ý:** phép kiểm tra `expiresAtMs > nowMs` chỉ là điều kiện minh họa để dùng báo giá. Khi chốt giao dịch thật, hệ thống có thể cần xác nhận quote token với provider, kiểm tra route/khối lượng không đổi, giá vẫn hiệu lực và thực hiện transaction theo hợp đồng. Một union type **không tự thực thi** cam kết của nhà vận chuyển.

### 7.3. Không để UI quyết định quyền chốt

UI có thể gọi `isUsableFirmQuote` để bật/tắt nút, nhưng backend vẫn phải xác thực dữ liệu và báo giá ở **đúng thời điểm thực hiện**. Không tin trường `kind` hoặc `totalCents` do client gửi như nguồn có thẩm quyền để tính tiền cuối.

Đây cũng là cách phân biệt **giảm Inconsistent Interfaces** với việc vô tình đổi **bảo mật/hợp đồng**. Chuẩn hóa API không cho phép bỏ kiểm tra ở boundary có thẩm quyền.

## 8. Kiểm thử: giống nhau ở phần chung, khác nhau ở phần phải khác

Một bộ test chỉ xác nhận `getQuote` trả object có `currency` và `quoteId` là **chưa đủ**. Phải test **mức độ cam kết, đơn vị khối lượng, phí còn thiếu, lỗi và khả năng dùng kết quả**.

Các đoạn **Vitest** dưới đây là ví dụ thiết kế kiểm thử, không phải kết quả test đã được thực thi trong dự án. Khi tích hợp thật, cần đối chiếu phiên bản thư viện, fixtures và hợp đồng provider thực tế.

### 8.1. Test adapter LocalFast

Các file trong ví dụ được giả định nằm cùng thư mục. `LocalFastApi` là interface từ `carrier-sdks.ts`:

~~~ts
// local-fast-adapter.test.ts
import { describe, expect, it, vi } from "vitest";
import { type LocalFastApi } from "./carrier-sdks";
import { LocalFastAdapter } from "./local-fast-adapter";

const domestic = {
  destination: "domestic",
  postalCode: "70000",
  weightGrams: 1_250,
} as const;

describe("LocalFastAdapter", () => {
  it("giữ giá cam kết và chuyển ISO thành milliseconds", async () => {
    const quoteDomestic = vi.fn(async () => ({
      reference: "LF-100",
      totalCents: 2_400,
      etaDays: 2,
      validUntilIso: "2030-05-02T10:00:00.000Z",
    }));
    const api: LocalFastApi = { quoteDomestic };
    const adapter = new LocalFastAdapter(api);

    expect(await adapter.getQuote(domestic)).toEqual({
      kind: "available",
      quote: {
        kind: "firm",
        provider: "local-fast",
        quoteId: "LF-100",
        currency: "USD",
        totalCents: 2_400,
        etaBusinessDays: { min: 2, max: 2 },
        expiresAtMs: Date.parse("2030-05-02T10:00:00.000Z"),
      },
    });
    expect(quoteDomestic).toHaveBeenCalledWith({
      zip: "70000",
      massGrams: 1_250,
    });
  });

  it("không gọi SDK khi tuyến không thuộc khả năng phục vụ", async () => {
    const quoteDomestic = vi.fn(async () => ({
      reference: "unused",
      totalCents: 0,
      etaDays: 1,
      validUntilIso: "2030-05-02T10:00:00.000Z",
    }));
    const adapter = new LocalFastAdapter({ quoteDomestic });

    await expect(adapter.getQuote({
      ...domestic,
      destination: "international",
    })).resolves.toEqual({
      kind: "not_supported",
      reason: "route",
    });
    expect(quoteDomestic).not.toHaveBeenCalled();
  });

  it("không chấp nhận provider trả tiền sai", async () => {
    const adapter = new LocalFastAdapter({
      async quoteDomestic() {
        return {
          reference: "LF-invalid",
          totalCents: -1,
          etaDays: 2,
          validUntilIso: "2030-05-02T10:00:00.000Z",
        };
      },
    });
    await expect(adapter.getQuote(domestic))
      .rejects.toThrow("Invalid provider money field");
  });
});
~~~

Đây là **test hợp đồng adapter giả định**, chưa thực hiện network. Với SDK thực, có thể cần contract test theo fixture/provider sandbox để kiểm tra mapping khi phiên bản SDK thay đổi.

### 8.2. Test GlobalShip: phí ước tính và làm tròn khối lượng

~~~ts
// global-ship-adapter.test.ts
import { describe, expect, it, vi } from "vitest";
import { GlobalShipAdapter } from "./global-ship-adapter";

const international = {
  destination: "international",
  postalCode: "10001",
  weightGrams: 1_001,
} as const;

describe("GlobalShipAdapter", () => {
  it("làm tròn lên kg và không che phí hải quan", async () => {
    const estimateWorldwide = vi.fn(async () => ({
      quoteRef: "GS-200",
      baseCents: 2_400,
      fuelSurchargeCents: 600,
      earliestBusinessDays: 5,
      latestBusinessDays: 9,
      expiresAtEpochMs: Date.parse("2030-05-04T00:00:00Z"),
      excludesCustomsDuties: true as const,
    }));
    const adapter = new GlobalShipAdapter({
      estimateWorldwide,
    });

    expect(await adapter.getQuote(international)).toEqual({
      kind: "available",
      quote: {
        kind: "estimate",
        provider: "global-ship",
        quoteId: "GS-200",
        currency: "USD",
        estimatedCents: 3_000,
        excludedCosts: ["customs-duties"],
        etaBusinessDays: { min: 5, max: 9 },
        expiresAtMs: Date.parse("2030-05-04T00:00:00Z"),
      },
    });
    expect(estimateWorldwide).toHaveBeenCalledWith({
      postal_code: "10001",
      billable_weight_kg: 2,
    });
  });

  it("không biến lỗi mạng thành not_supported", async () => {
    const adapter = new GlobalShipAdapter({
      async estimateWorldwide() {
        throw new Error("provider timeout");
      },
    });
    await expect(adapter.getQuote(international))
      .rejects.toThrow("provider timeout");
  });

  it("từ chối response mất thông tin chi phí bị loại trừ", async () => {
    const adapter = new GlobalShipAdapter({
      async estimateWorldwide() {
        return {
          quoteRef: "GS-bad",
          baseCents: 2_400,
          fuelSurchargeCents: 600,
          earliestBusinessDays: 5,
          latestBusinessDays: 9,
          expiresAtEpochMs: Date.parse("2030-05-04T00:00:00Z"),
          // Giả lập dữ liệu runtime không tuân thủ type SDK.
          excludesCustomsDuties: false as unknown as true,
        };
      },
    });
    await expect(adapter.getQuote(international))
      .rejects.toThrow("Unsupported provider cost semantics");
  });
});
~~~

`false as unknown as true` chỉ dùng trong **test cố ý mô phỏng response runtime sai hợp đồng**. Không sử dụng ép kiểu kiểu này để lách validation trong production. Test cho thấy interface TypeScript chưa thể bảo đảm dữ liệu từ bên ngoài đúng tại runtime.

### 8.3. Test consumer không coi estimate là firm

~~~ts
// delivery-checkout.test.ts
import { describe, expect, it } from "vitest";
import { type DeliveryQuote } from "./delivery-contract";
import {
  feeForCheckout,
  isUsableFirmQuote,
} from "./delivery-checkout";
import { labelForQuote } from "./delivery-presentation";

const nowMs = Date.parse("2030-05-01T10:00:00Z");

const firm: DeliveryQuote = {
  kind: "firm",
  provider: "local-fast",
  quoteId: "LF-100",
  currency: "USD",
  totalCents: 2_400,
  expiresAtMs: Date.parse("2030-05-02T10:00:00Z"),
  etaBusinessDays: { min: 2, max: 2 },
};

const estimate: DeliveryQuote = {
  kind: "estimate",
  provider: "global-ship",
  quoteId: "GS-200",
  currency: "USD",
  estimatedCents: 3_000,
  excludedCosts: ["customs-duties"],
  expiresAtMs: Date.parse("2030-05-04T10:00:00Z"),
  etaBusinessDays: { min: 5, max: 9 },
};

describe("ngữ nghĩa firm và estimate", () => {
  it("dùng được firm khi còn hạn", () => {
    expect(isUsableFirmQuote(firm, nowMs)).toBe(true);
    expect(feeForCheckout(firm, nowMs)).toBe(2_400);
  });

  it("firm hết hạn không được dùng chốt", () => {
    expect(isUsableFirmQuote(
      firm,
      Date.parse("2030-05-02T10:00:00Z")
    )).toBe(false);
  });

  it("estimate không bị hiểu nhầm là giá cam kết", () => {
    expect(isUsableFirmQuote(estimate, nowMs)).toBe(false);
    expect(() => feeForCheckout(estimate, nowMs))
      .toThrow("Firm shipping quote required");
    expect(labelForQuote(estimate)).toContain("ước tính");
    expect(labelForQuote(estimate)).toContain("customs-duties");
  });
});
~~~

**Ý nghĩa của bộ test:** cùng một phương thức truy vấn nhưng không ép tất cả kết quả vào một ý nghĩa. Nếu một bản refactor xóa nhánh `estimate` và trả `feeCents`, test nghiệp vụ này phải phát hiện **sự mất mát hợp đồng**.

## 9. Không phải mọi trường hợp đều cần một interface thống nhất

Một abstraction có thể hữu ích cho **phần chung**, nhưng không nên tạo **giao diện giả thống nhất** với nhiều phương thức vô nghĩa.

### 9.1. Anti-pattern: interface ôm mọi capability

~~~ts
// Anti-pattern: không phải provider nào cũng hỗ trợ tất cả.
interface MegaShippingProvider {
  quoteDomestic(input: unknown): Promise<unknown>;
  quoteWorldwide(input: unknown): Promise<unknown>;
  reserve(input: unknown): Promise<unknown>;
  cancelReservation(id: string): Promise<void>;
  requestPickup(input: unknown): Promise<unknown>;
}
~~~

Nếu GlobalShip không hỗ trợ reserve, developer có thể viết:

~~~ts
reserve(): Promise<never> {
  return Promise.reject(
    new Error("Not implemented")
  );
}
~~~

Hợp đồng trông đồng nhất nhưng **caller vẫn phải biết provider nào có khả năng nào**. Điều đó làm giảm khả năng thay thế và tạo lỗi runtime. Thay vì bắt mọi implementation có các method không thuộc năng lực, cân nhắc **Interface Segregation**:

~~~ts
interface QuoteSource {
  getQuote(request: DeliveryRequest): Promise<QuoteOutcome>;
}

interface ReservableFirmQuoteSource {
  reserve(
    quoteId: string,
    idempotencyKey: string
  ): Promise<{ reservationId: string }>;
}
~~~

Ở đây `DeliveryRequest` và `QuoteOutcome` là type từ `delivery-contract.ts`. Interface đặt cạnh nhau chỉ để mô tả khả năng; triển khai `reserve` thực tế cần hợp đồng provider, lỗi, concurrency và idempotency riêng. Nếu có loại provider chỉ hỗ trợ estimate, **đừng buộc nó giả vờ hỗ trợ reserve**.

### 9.2. Khi nào nên giữ API khác nhau có chủ đích?

- Hai phương thức có **tác dụng phụ khác nhau**: `authorize` và `capture`.
- Hai thuật toán có **hợp đồng thời gian khác nhau**: realtime với batch eventual consistency.
- Một chức năng chỉ phù hợp với **một nhóm provider hoặc một use case**.
- Hai nguồn dữ liệu có **cấp độ quyền và tính tin cậy khác nhau**.
- Các hợp đồng có **nguyên nhân thay đổi độc lập** dù tên hoặc định dạng gần giống.

Có thể chia sẻ validator, value object, converter hoặc phép tính nhỏ đúng nghĩa mà **không cần chung một public interface cho mọi hành vi**.

### 9.3. Sự thống nhất có thể ở tầng kết quả, không phải tầng operation

Hai API có thể không cùng cách được gọi vì một bên là event-driven, bên kia là truy vấn. Tuy nhiên, cả hai có thể chuyển về một **sự kiện miền** hoặc **read model** ổn định khi đã đi qua adapter.

Ngược lại, cùng một endpoint `POST /quotes` ở hai provider không đảm bảo kết quả tương đương nếu thời hạn, trạng thái xác nhận hoặc tác dụng phụ khác nhau. Đánh giá ở tầng **hợp đồng người sử dụng cần**, không theo độ giống của URL.

## 10. Bẫy thường gặp khi hợp nhất ngữ nghĩa

### 10.1. "Success" không đồng nghĩa "hoàn tất"

Một provider trả `accepted` nghĩa là **đã nhận yêu cầu xử lý**, provider khác trả `settled` nghĩa là **hoàn tất giao dịch**. Một enum chung `success: true` có thể làm consumer bỏ qua trạng thái đang xử lý.

Nên định nghĩa **state machine** hoặc union theo những trạng thái nghiệp vụ thật; không dịch `accepted` thành `completed` chỉ để hai response có cùng kiểu.

### 10.2. `null` và exception không phải hai cách viết giống nhau

Một repository trả `undefined` nếu không tìm thấy; một API HTTP ném `404`. Có thể chuẩn hóa thành `not_found` khi chúng thực sự cùng nghĩa. Nhưng lỗi `403` do thiếu quyền và timeout không được gọi là "không tìm thấy" chỉ để ứng dụng không cần bắt exception.

Chính sách **lộ sự tồn tại của tài nguyên** cũng có thể phụ thuộc yêu cầu bảo mật. Một số hệ thống cố ý trả 404 thay 403 tại boundary ngoài. Phải xác nhận hợp đồng trước khi chuẩn hóa.

### 10.3. Đồng bộ và bất đồng bộ khác về thời điểm quan sát

Một implementation lấy dữ liệu trong bộ nhớ đồng bộ; một implementation gọi dịch vụ ngoài bất đồng bộ. Ta có thể dùng chung `Promise<Result>` nếu caller chỉ cần kết quả sau I/O, nhưng đó là **thay đổi chữ ký** nếu API cũ đồng bộ.

Đừng âm thầm đổi hàm `getPrice(): number` thành `getPrice(): Promise<number>` rồi cho rằng đó chỉ là refactoring giao diện; cần migration và contract tests cho caller.

### 10.4. Thứ tự và phân trang có thể là contract

Hai `listOrders` có thể khác về thứ tự mặc định, bao gồm bản ghi archived, timezone của filter hoặc cách sử dụng cursor. Gộp chúng thành một method nhận nhiều optional flags có thể làm caller chọn nhầm semantics.

Hãy định nghĩa **thứ tự, tính nhất quán, phân trang và lọc** như một phần của hợp đồng nếu cần chuẩn hóa. Nếu không thể thống nhất đúng, tách capability hoặc đặt tên khác rõ ràng hơn.

### 10.5. Làm tròn và đơn vị

Các giá trị `0.1`, `10` và `1_000` có thể cùng nói về tỷ lệ 10% theo ba đơn vị khác nhau. Cần kiểu có tên như `discountBasisPoints` hoặc `taxRate` và quy tắc làm tròn. Đừng gộp các phép tính chỉ vì cùng kiểu `number`.

### 10.6. Retry có thể thay đổi tác dụng phụ

Với một API đọc thuần, retry có thể tương đối an toàn theo chính sách giới hạn. Với API tạo đặt chỗ hoặc thanh toán, retry sau timeout có thể tạo **hai tác dụng phụ** nếu provider không hỗ trợ idempotency.

Một adapter không nên áp dụng cùng chính sách retry cho mọi method chỉ vì chúng cùng interface. Cần phân loại read/write, idempotency key, timeout, trạng thái không rõ và cơ chế kiểm tra kết quả.

## 11. Lựa chọn kỹ thuật refactoring phù hợp

| Vấn đề đã xác nhận | Kỹ thuật cân nhắc | Lợi ích | Cẩn trọng |
| --- | --- | --- | --- |
| Hai method cùng semantics, khác tên | **Change Function Declaration / Rename Method** | Caller dùng tên thống nhất, dễ tìm | Cần adapter/deprecation với API public |
| Tham số cùng nghĩa nhưng thứ tự và kiểu khác | **Introduce Parameter Object**, typed value object | Giảm nhầm thứ tự/đơn vị | Không tạo object chứa quá nhiều field |
| SDK khác định dạng | **Adapter / Anti-corruption layer** | Hạn chế phụ thuộc SDK ở boundary | Mapping phải giữ semantics thật |
| Nhiều caller lặp mapping giống nhau | **Extract Function** hoặc mapper chung | Giảm Duplicate Code | Không gom hai policy khác lý do đổi |
| Có phần thao tác chung nhưng capability khác | **Extract Interface** nhỏ theo năng lực | Caller phụ thuộc vào điều nó thật sự cần | Tránh method `not implemented` |
| Kết quả có hai trạng thái nghiệp vụ | **Discriminated Union / Result type** | Bắt caller xử lý trường hợp quan trọng | Không tạo quá nhiều biến thể không cần |
| Một nơi gộp `if provider` liên tục | **Polymorphism / Strategy / Adapter** | Đưa chi tiết từng provider về đúng nơi | Không che lỗi và khác biệt bằng một interface quá rộng |
| Một facade chỉ gọi tiếp SDK, trả nguyên SDK type | **Thay bằng adapter có mapping hoặc Remove Middle Man** | Che phụ thuộc hoặc bỏ indirection dư | Kiểm tra hợp đồng và consumer hiện có |
| Có nhiều policy khác lý do thay đổi | **Giữ tách biệt**, chỉ chia sẻ phần toán học/validator chung | Tránh coupling sai | Chấp nhận một ít trùng cú pháp có chủ đích |

Đừng cố chọn **một mẫu thiết kế cho mọi tình huống**. Trong ví dụ, việc kết hợp **adapter + interface truy vấn nhỏ + union kết quả** có giá trị vì nó bảo vệ rõ mức cam kết của hai carrier. Với hai hàm nội bộ chỉ khác tên nhưng hoàn toàn cùng semantics, một hàm có tên tốt và cập nhật caller có thể đã đủ.

## 12. Migration: phân biệt sửa lỗi hành vi với chuẩn hóa cấu trúc

Trong `getShippingFeeBefore`, một estimate bị đưa về `number` giống final fee. Nếu khách hàng đã dùng giá quốc tế đó để thanh toán, việc sau refactor **ngăn chốt estimate** là **thay đổi hành vi có chủ đích**, không phải refactoring bảo toàn 100% output.

Cần phân biệt:

1. **Characterization:** code cũ trả tổng `base + fuel` và không nói đây là estimate.
2. **Yêu cầu đúng:** estimate chưa gồm hải quan phải được ghi nhãn và không được coi như giá cuối.
3. **Sửa bug/hợp đồng:** giới thiệu `kind`, `excludedCosts` và quy tắc checkout.
4. **Hợp nhất phần chung:** đưa mapping tên, đơn vị, expiry về adapter và định nghĩa `DeliveryQuoteSource`.
5. **Migration consumer:** UI, checkout, support tool dùng kiểu/kết quả mới theo lộ trình rõ.

### 12.1. Khi API đang được nhiều consumer sử dụng

Không nên thay chữ ký `getShippingFeeBefore(): Promise<number>` thành `getQuote(): Promise<QuoteOutcome>` rồi xóa ngay trong thư viện công khai. Có thể:

- Giới thiệu **API mới** có hợp đồng chuẩn hóa và version rõ.
- Giữ **compatibility adapter** cho những consumer mà semantics cũ vẫn hợp lệ và an toàn.
- **Không** giữ compatibility sai nghiệp vụ nếu nó tiếp tục cho thanh toán bằng estimate; trường hợp đó cần xử lý thay đổi bảo mật/kinh doanh như một migration có chủ đích.
- Đặt deprecation, theo dõi usage và chuyển caller từng nhóm.
- Viết contract tests cho cả public entry hiện tại và entry mới khi chúng cùng tồn tại.

Với luồng hiển thị, adapter cũ có thể tiếp tục cung cấp một **giá tham khảo** được ghi nhãn đúng mà không hứa giá cuối. Với luồng checkout, cần hợp đồng cam kết phù hợp; không có adapter nào có thể tạo cam kết từ một estimate chỉ bằng cách đổi tên field.

### 12.2. Chọn thứ tự thay đổi dễ kiểm chứng

~~~mermaid
flowchart TD
    A["Tìm các API có vẻ cùng chức năng"] --> B["Liệt kê caller, input, output, lỗi và side effect"]
    B --> C["Lập ma trận tương đương ngữ nghĩa"]
    C --> D{"Có phần chung thật?"}
    D -- "Không" --> E["Giữ API riêng, chia sẻ utility an toàn nếu có"]
    D -- "Có" --> F["Định nghĩa hợp đồng tối thiểu phía consumer"]
    F --> G["Biểu diễn khác biệt bằng union/capability"]
    G --> H["Adapter chuyển đơn vị, field, lỗi theo hợp đồng"]
    H --> I["Test mapping + trường hợp biên + failure"]
    I --> J["Di chuyển từng caller và public API"]
    J --> K{"Hợp đồng, an toàn và vận hành còn đúng?"}
    K -- "Có" --> L["Chấp nhận, theo dõi và bỏ code cũ khi đủ điều kiện"]
    K -- "Không" --> M["Tách behavior change / sửa phạm vi abstraction"]
~~~

**Bước 1 — Ghi bằng chứng về khác biệt.** Xem SDK contracts, fixture response, test, production logs đã được xử lý quyền riêng tư và lịch sử bug. Không dựa vào tên `get` hoặc `fetch` để suy semantics.

**Bước 2 — Lập bảng hợp đồng.** So đơn vị, trạng thái, lỗi, tính thời gian, độ cam kết, phạm vi hỗ trợ và side effect. Nêu rõ những trường chưa biết cần xác minh với owner.

**Bước 3 — Xác định consumer thực sự cần gì.** UI báo giá có thể dùng firm và estimate; checkout chỉ dùng firm. Điều đó dẫn tới một contract truy vấn chung nhưng **hợp đồng chốt riêng**.

**Bước 4 — Dùng type để giữ khác biệt.** Tránh nullable fields và boolean flags mà caller dễ quên; dùng discriminated union khi có vài biến thể khác nhau có ý nghĩa.

**Bước 5 — Đưa mapping về boundary.** Mỗi adapter xử lý tên/đơn vị/khoảng ngày/trạng thái provider, validate runtime và không để SDK type lan vào domain.

**Bước 6 — Giữ test độc lập với code mới.** Dùng fixture theo hợp đồng thực và test nghiệp vụ (estimate không được chốt), không chỉ test hai adapter có cùng shape.

**Bước 7 — Chuyển API có kiểm soát.** Nhận diện caller đồng bộ/bất đồng bộ, lỗi, version, side effect. Nếu sửa bug, ghi riêng phạm vi behavior change.

**Bước 8 — Đánh giá khả năng bảo trì.** Sau khi provider đổi field, có bao nhiêu consumer phải sửa? Khi thêm provider mới, có phải thêm `if provider` ở mọi màn hình hay chỉ adapter/mapping?

## 13. Các bằng chứng và chỉ số nên theo dõi

| Bằng chứng/chỉ số | Câu hỏi giúp trả lời | Giới hạn |
| --- | --- | --- |
| **Số nhánh theo provider tại caller** | Caller còn hiểu chi tiết từng SDK không? | Có nhánh hợp lệ theo capability hoặc nghiệp vụ |
| **Số import kiểu SDK ngoài integration layer** | Provider type có đang rò vào core/UI không? | Một số adapter thuộc integration được phép import |
| **Co-change giữa caller và adapter** | Đổi provider có làm sửa nhiều consumer không? | Một thay đổi semantics thật có thể cần nhiều consumer cập nhật |
| **Số chỗ tự chuyển đơn vị** | Quy tắc gram/kg hoặc cent/dollar có bị lặp không? | Mapping khác provider có thể cố ý khác |
| **Lỗi do nhầm estimate/firm** | Hợp đồng mới có ngăn hiểu sai kết quả? | Cần test và quan sát, không chỉ đếm bug |
| **Tỷ lệ `not implemented` trong interface** | Interface có ôm capability không được hỗ trợ? | Một số triển khai thử nghiệm có giới hạn tạm thời |
| **Số optional fields/flags đặc thù** | Kết quả chung có đang che biến thể ngữ nghĩa? | Không phải mọi optional field đều xấu |
| **Contract test pass theo provider** | Mapping và lỗi có đúng với fixture thực? | Provider có thể thay đổi không báo trước |
| **Test ca biên đơn vị/expiry** | Có bảo toàn giá trị, ngưỡng và thời hạn? | Không tự bảo đảm business policy đầy đủ |
| **Thời gian thêm provider mới** | Có giảm việc sửa nhiều caller? | Chịu ảnh hưởng độ phức tạp hợp đồng provider |
| **Latency, retry, lỗi mạng** | Adapter có phát sinh chi phí/rủi ro mới? | Không suy ra chất lượng thiết kế từ tốc độ đơn thuần |

Không có chỉ số chuẩn kiểu "mọi API phải có cùng tên" hoặc "không được có `if`". Một interface hợp lý có thể giữ các nhánh `kind` quan trọng, và điều đó là **đúng thiết kế** vì nó bảo vệ semantics.

## 14. Mối liên hệ với các code smell khác

| Code smell | Mối liên hệ với giao diện thiếu thống nhất | Cách tránh sửa sai |
| --- | --- | --- |
| **Duplicate Code** | Nhiều caller lặp mapping `kg/gram`, `ISO/epoch` | Tập trung mapping nếu cùng semantics, không sao chép policy khác nhau |
| **Shotgun Surgery** | Đổi một provider bắt UI, checkout và service sửa theo | Chuyển chi tiết provider về adapter/hợp đồng ổn định |
| **Long Method** | Một method lớn có nhiều nhánh provider và xử lý mọi lỗi | Tách adapter và phép quyết định theo trách nhiệm |
| **Large Class** | `UniversalProviderManager` ôm mọi SDK và capability | Interface nhỏ, adapter riêng, tránh God Service |
| **Feature Envy** | Caller đọc sâu response SDK để ra quyết định | Mapping tại boundary hoặc policy có input miền |
| **Middle Man** | Wrapper chỉ đổi tên method mà vẫn trả SDK DTO | Bỏ forwarding dư hoặc làm thành adapter có giá trị |
| **Inappropriate Intimacy** | Core phải biết field và enum private của provider | Định nghĩa kiểu kết quả ở phía consumer |
| **Repeated Conditionals** | Nhiều chỗ `if provider === X` và kiểm tra trạng thái | Tập trung quyết định tương đương nhưng giữ capability khác nhau |
| **Speculative Generality** | Tạo rule engine/framework adapter quá tổng quát từ hai API | Bắt đầu bằng contract nhỏ nhất có use case thật |

Giảm Inconsistent Interfaces có thể giúp giảm Duplicate Code và Shotgun Surgery. Nhưng nếu cố tạo **một generic interface cho mọi provider**, ta có thể đồng thời tạo Middle Man, Large Class hoặc Speculative Generality. Chọn refactoring dựa trên **lý do thay đổi được xác nhận**, không theo mong muốn đồng nhất hình thức.

## 15. Tình huống thực hành

### Tình huống A — Hai hàm lấy khách hàng khác tên

Module A dùng `lookupCustomer(id): Customer | undefined`, module B dùng `findCustomer(id): Customer | undefined`. Cả hai có cùng quy tắc phân quyền, freshness, lỗi và schema được công bố.

**Câu hỏi:** cần adapter lớn không?

**Gợi ý:** nếu semantics thực sự tương đương và consumer cần một hợp đồng chung, có thể thống nhất tên hoặc dùng adapter nhỏ để giữ public compatibility. Không tự tạo factory/strategy và nhiều lớp chỉ để chuẩn hóa một chữ ký đơn giản.

### Tình huống B — Cùng tên "charge", khác trạng thái thanh toán

Provider A `charge()` **capture** ngay; provider B `charge()` chỉ **authorize**. Một đề xuất đặt chung `PaymentResult { success: boolean }`.

**Gợi ý:** không hợp nhất `authorized` với `captured` thành "thành công hoàn tất". Dùng trạng thái nghiệp vụ có nghĩa hoặc capability riêng; kiểm tra side effect, idempotency, refund và lỗi trước khi chuẩn hóa.

### Tình huống C — Hai báo giá có giá trị số giống nhau

LocalFast trả giá cam kết 3.000 cent; GlobalShip trả ước tính 3.000 cent chưa gồm hải quan. UI yêu cầu "hiển thị cả hai nhưng checkout chỉ nhận giá chắc chắn".

**Gợi ý:** có thể chuẩn hóa thông tin chung như currency, ETA và quote ID; dùng `kind: "firm" | "estimate"`. Không để cả hai là `finalFeeCents = 3000` hoặc suy từ giá trị bằng nhau rằng semantics tương đương.

### Tình huống D — Timeout bị map thành "không tìm thấy"

SDK B ném lỗi mạng; adapter trả `undefined`, nên UI hiển thị "không có dịch vụ". Business bắt đầu ghi nhận sai rằng tuyến không được phục vụ.

**Gợi ý:** phân biệt unsupported/not-found với provider unavailable. Thiết kế error taxonomy và test lỗi. Retry chỉ khi phù hợp với tính chất thao tác và hợp đồng provider.

### Tình huống E — Gram và kilogram

API A cần gram, B cần kg nguyên làm tròn lên; developer dùng `weightGrams / 1000` và gọi cả hai như nhau. Đơn 1.001 gram bị tính theo 1,001 kg thay vì 2 kg.

**Gợi ý:** conversion thuộc adapter B và phải dựa trên hợp đồng provider. Test các điểm 999, 1.000, 1.001, 2.000 gram; không đổi cách làm tròn ở tất cả provider.

### Tình huống F — Giao diện chung bắt mọi nhà cung cấp có `cancelReservation`

Một provider chỉ hỗ trợ estimate, nên implement `cancelReservation()` bằng cách ném `NotImplementedError`.

**Gợi ý:** interface quá rộng. Tách capability truy vấn, đặt chỗ và hủy đặt chỗ theo use case. Caller cần reserve phải nhận đúng capability thay vì gọi thử rồi catch lỗi.

### Tình huống G — Hai repository khác cách hiểu "không tìm thấy"

Repository A trả `undefined` khi ID không tồn tại. Repository B trả `undefined` khi không có quyền xem. Team đề nghị chuẩn hóa cả hai thành `not_found`.

**Gợi ý:** cần xác định chính sách bảo mật. Không gộp thiếu quyền với không tồn tại theo bản năng; nếu boundary cố ý che sự tồn tại, phải nêu hợp đồng và test authorization. Truy vấn nội bộ vẫn có thể cần hai trạng thái khác nhau.

### Tình huống H — Một lớp trung gian chỉ đổi tên method

`ShippingFacade.getQuote()` chỉ gọi `sdk.estimateWorldwide()` và trả nguyên JSON SDK. Caller vẫn truy cập `baseCents`, `fuelSurchargeCents`, `excludesCustomsDuties`.

**Gợi ý:** lớp chưa giảm coupling vào biểu diễn và semantics SDK. Chuyển thành adapter có type hợp đồng riêng, hoặc bỏ Middle Man nếu không có giá trị bảo vệ.

### Tình huống I — Bảng API quá nhiều optional fields

`UnifiedResult` có `amount?`, `base?`, `tax?`, `authorized?`, `captured?`, `expires?`, `providerCode?` và `isFinal?`. Consumer phải kiểm tra nhiều field tùy provider.

**Gợi ý:** hợp đồng mới có thể đang che sự khác nhau không tương đương. Xem nhóm các biến thể bằng discriminated union, hoặc tách interface theo capability. Chỉ giữ trường chung có nghĩa ở cả hai.

### Tình huống J — Thay SDK làm nhiều nơi phải sửa

Provider đổi `validUntilIso` thành `expiresAtEpochMs`. Dù có `DeliveryFacade`, mọi màn hình vẫn phải sửa parser.

**Gợi ý:** facade chưa che biểu diễn. Đưa chuẩn hóa thời gian về adapter, xuất một trường có nghĩa `expiresAtMs`. Test với fixture từ hai phiên bản SDK và xem consumer còn import type ngoài không.

### Tình huống K — API đồng bộ chuyển thành bất đồng bộ

Một hàm core `getPrice(): number` được thay bởi `async getPrice(): Promise<number>` vì provider mới phải gọi mạng. Developer gọi đây là "đổi tên giao diện cho thống nhất".

**Gợi ý:** đó là thay đổi hợp đồng. Có thể chuẩn hóa tầng async riêng hoặc lấy dữ liệu trước khi tính core sync. Cần migration caller, test lỗi/timing và xác nhận side effect, không thể coi là refactor cú pháp.

## 16. Checklist review việc hợp nhất interface

- [ ] Đã xác định **người sử dụng** và hành vi thực sự cần chung, không chỉ so tên phương thức.
- [ ] Đã lập ma trận **đầu vào, đơn vị, đầu ra, trạng thái, lỗi, thời gian và side effect**.
- [ ] Đã phân biệt **khác biệt hình thức** với **khác biệt ngữ nghĩa**.
- [ ] Đã ghi chính xác **mức bảo đảm** của mỗi provider, không đổi estimate thành firm.
- [ ] Đã xác nhận việc làm tròn, currency, timezone và phiên bản dữ liệu.
- [ ] Đã tách **unsupported** khỏi invalid input, timeout và provider failure.
- [ ] Đã chọn một **hợp đồng nhỏ ở phía consumer** thay vì phản chiếu toàn bộ SDK.
- [ ] Đã dùng adapter để chuyển đơn vị, tên trường và lỗi mà không che mất semantics.
- [ ] Đã xem có cần **discriminated union** hoặc interface theo capability thay vì optional flags.
- [ ] Đã tránh method `NotImplemented` trên những provider không có khả năng tương ứng.
- [ ] Đã tách query khỏi reserve/capture hoặc tác dụng phụ không tương đương.
- [ ] Đã viết test business độc lập cho những khác biệt phải được giữ.
- [ ] Đã test fixture provider, lỗi, hạn hiệu lực, thiếu dữ liệu và các ngưỡng làm tròn.
- [ ] Đã phân biệt **bug fix/hợp đồng mới** với refactoring bảo toàn hành vi.
- [ ] Đã kiểm tra public API, backward compatibility, DI và consumer migration.
- [ ] Đã đánh giá **số nhánh provider tại caller**, mức phụ thuộc SDK và phạm vi thay đổi sau khi refactor.
- [ ] Đã cân nhắc latency, retry, idempotency, tính nhất quán và phân quyền ở boundary thật.

### Ghi nhớ

**Hợp nhất interface chỉ mang lại giá trị khi nó làm phần thật sự chung trở nên rõ ràng mà không xóa những khác biệt nghiệp vụ quan trọng.** Hai phương thức cùng tên chưa chắc cùng semantics; hai phương thức khác tên có thể đang thực hiện đúng một việc. Hãy phân tích **đơn vị, trạng thái, bảo đảm, thời điểm, lỗi, capability và tác dụng phụ** trước, sau đó chuẩn hóa bằng tên, value object, adapter, interface nhỏ hoặc union kết quả phù hợp. Kiểm chứng với test hợp đồng và các ca mà hai provider **phải cư xử khác nhau**, không chỉ test chúng trả cùng cấu trúc. Một thiết kế tốt giúp caller ít biết chi tiết SDK hơn, nhưng biết **chính xác** ý nghĩa của dữ liệu nó đang sử dụng.
