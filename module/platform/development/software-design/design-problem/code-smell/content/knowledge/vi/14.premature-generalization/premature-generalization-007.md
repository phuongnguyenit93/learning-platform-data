# Phân biệt thiết kế linh hoạt với dự đoán mọi thay đổi tương lai

“Sau này có thể hỗ trợ thêm năm nhà vận chuyển, nhiều loại khuyến mại, đơn hàng quốc tế và cả giao bằng drone. Vậy ngay bây giờ nên tạo `ShippingStrategyFactory`, `PluginRegistry`, `RuleResolver` và hàng chục tùy chọn cấu hình.” Cách nghĩ đó nghe có vẻ chuẩn bị kỹ cho tương lai, nhưng cũng có thể khiến **một yêu cầu đơn giản hôm nay** phải đi qua nhiều tầng chưa mang lại giá trị nào.

Mặt khác, cố tình viết mọi thứ thành mã cứng và bỏ qua những thay đổi **đã có bằng chứng** cũng không phải thiết kế tốt. Hệ thống cần khả năng thay đổi, nhưng khả năng thay đổi có ích khác với việc cố đoán mọi tình huống chưa xuất hiện.

Trong chương **Tổng quát hóa sớm** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, chúng ta phân biệt **thiết kế linh hoạt theo nhu cầu đã hiểu** với **Premature Generalization / Speculative Generality**: đưa vào abstraction, điểm mở rộng hoặc cấu hình chỉ vì dự đoán về tương lai. Tinh thần chung của mô-đun là phát hiện các rủi ro về trách nhiệm và khả năng bảo trì như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* bằng ngữ cảnh, test và bằng chứng, sau đó refactor có mục tiêu thay vì áp dụng công thức máy móc.

**Sau bài học**, người học có thể nhận diện dấu hiệu tổng quát hóa sớm, giải thích khi nào một abstraction thật sự giảm chi phí thay đổi, so sánh lựa chọn thiết kế trong một ca TypeScript cụ thể, đánh giá rủi ro xóa tầng dư thừa và chọn bước cải thiện nhỏ có thể kiểm chứng.

## 1. Hai khái niệm dễ nhầm: linh hoạt và tổng quát hóa sớm

**Thiết kế linh hoạt** là cách tổ chức code để những **thay đổi hợp lý, đã biết hoặc có bằng chứng rõ** có thể được thực hiện tại đúng nơi chịu trách nhiệm, với tác động được kiểm soát.

**Tổng quát hóa sớm** là tạo cơ chế hỗ trợ nhiều kiểu thay đổi **chưa có nhu cầu hoặc chưa hiểu ràng buộc**, dẫn đến các tầng gián tiếp, tham số, interface hay quy ước mà người bảo trì phải gánh ngay từ hôm nay.

Hai cách tiếp cận có thể cùng dùng interface, strategy, composition hoặc configuration. **Không phải tên pattern quyết định đúng sai**. Sự khác biệt nằm ở **vấn đề thật mà abstraction giải quyết**, mức hiểu biết về các biến thể, chi phí vận hành và khả năng kiểm chứng.

| Câu hỏi | Thiết kế linh hoạt có căn cứ | Tổng quát hóa sớm |
| --- | --- | --- |
| **Thay đổi nào đang được chuẩn bị?** | Có yêu cầu, consumer, hợp đồng hoặc rủi ro đã xác nhận. | “Biết đâu sau này...” nhưng chưa rõ hành vi hay chủ sở hữu. |
| **Ranh giới đặt ở đâu?** | Ở nơi quy tắc/phụ thuộc thật sự thay đổi. | Ở mọi nơi “cho linh hoạt”, kể cả logic không đổi. |
| **Abstraction mô tả gì?** | Một trách nhiệm/khả năng có tên rõ. | Các tên mơ hồ như `GenericProcessor`, `BaseManager`, `CommonContext`. |
| **Độ phức tạp hôm nay?** | Có chi phí nhưng được đổi lấy lợi ích kiểm chứng được. | Nhiều loại, nhánh, cấu hình và bước debug dù chỉ có một đường chạy. |
| **Các biến thể được thử nghiệm thế nào?** | Có ít nhất những trường hợp quan trọng được test/contract hóa. | Nhiều hook/option không có consumer hoặc không ai biết cách chúng phải hoạt động. |
| **Khi yêu cầu đổi?** | Một owner và vị trí sửa rõ, khác biệt hợp lệ vẫn độc lập. | Cần thêm flag/hook vào framework chung hoặc sửa nhiều lớp trung gian. |

Nguyên tắc **YAGNI** (*You Aren't Gonna Need It*) nhắc chúng ta không triển khai chức năng **chỉ vì có khả năng một ngày sẽ cần**. Nó **không** có nghĩa cấm tách module, cấm interface, bỏ test, bỏ kiểm tra bảo mật, hay chờ cho hệ thống thành *Large Class* mới bắt đầu thiết kế.

### Đừng nhầm “thiết kế cho thay đổi” với “dự đoán tên từng thay đổi”

Một thiết kế có thể linh hoạt nhờ:

- Có **một nơi sở hữu quy tắc**, không sao chép chính sách giữa nhiều caller.
- Các hàm có **đầu vào/đầu ra rõ**, ít phụ thuộc ẩn và có test hành vi.
- Dữ liệu và trách nhiệm được nhóm theo **khái niệm đang tồn tại**.
- Ranh giới gọi API, database hoặc dịch vụ ngoài được quản lý, vì đây là phụ thuộc thật.
- Những quyết định chưa chắc chắn được giữ **dễ thay đổi hoặc dễ hoàn tác**, thay vì làm toàn hệ thống phụ thuộc vào một dự đoán.

Đây thường là sự linh hoạt tốt hơn việc tạo sẵn class cho năm tính năng chưa được phê duyệt.

## 2. Dấu hiệu đáng điều tra của Premature Generalization

Một số tín hiệu hay gặp:

| Dấu hiệu | Câu hỏi chẩn đoán | Rủi ro |
| --- | --- | --- |
| Một interface chỉ có một implementation và **không có ranh giới phụ thuộc đáng kể** | Interface bảo vệ điều gì, hay chỉ chuyển tiếp một lời gọi? | Tăng số file, tăng bước tìm code. |
| Nhiều abstract/base class có method mặc định rỗng | Có consumer nào dùng các hook này chưa? | Khuyến khích override khó kiểm soát, hợp đồng thiếu rõ. |
| `PluginRegistry` hoặc `FactoryFactory` chỉ chứa một lựa chọn | Ai có quyền đăng ký plugin? Quy tắc versioning và bảo mật ở đâu? | Cơ chế mở rộng chưa có nhu cầu nhưng đã có chi phí. |
| Trường `futureOption`, `reserved`, `extraConfig` | Có yêu cầu hiện tại định nghĩa giá trị và tác động không? | API rộng, tổ hợp trạng thái khó hiểu. |
| Nhiều cờ `isLegacy`, `useNewFlow`, `enableSpecialMode` | Đây là rollout thật hay các kịch bản tưởng tượng? | Nhiều tổ hợp phải test, dễ lệch hành vi. |
| Generic type sâu dù chỉ xử lý một loại dữ liệu | Có biến thiên kiểu nào thật sự cần biểu diễn? | Đọc, debug và báo lỗi type khó hơn. |
| Hai use case giống nhau bị ép vào một abstraction tổng quát | Chúng có **cùng lý do thay đổi** không? | Coupling giữa các chính sách độc lập. |
| Consumer phải đi qua nhiều adapter chỉ để làm một việc đơn giản | Abstraction nào thật sự mang một quy tắc? | Giảm khả năng lần theo nguyên nhân lỗi. |

**Đây là tín hiệu, không phải kết luận tự động.** Một interface với một implementation vẫn có thể hoàn toàn hợp lý nếu đang tạo một **port cho dịch vụ ngoài**, cần mock/fake có hợp đồng rõ, cần hỗ trợ nhiều bản triển khai ở môi trường khác nhau, hoặc là API mở rộng được yêu cầu bởi plugin host.

Ngược lại, có **hai implementation** cũng chưa chứng minh abstraction đúng nếu chúng tình cờ cùng tên nhưng thuộc hai chính sách độc lập, dễ đổi theo hai hướng khác nhau.

### Bằng chứng mạnh hơn “nhìn thấy nhiều lớp”

Hãy tìm các dữ kiện:

1. **Nhu cầu hiện tại:** use case, hợp đồng, consumer hoặc ràng buộc chính thức nào đang sử dụng điểm mở rộng?
2. **Lịch sử thay đổi:** đã từng thêm biến thể thật chưa; nhiều caller có thường phải sửa đồng thời vì cùng một quy tắc?
3. **Code thực thi:** có đường chạy cho các hook và option không; hay tất cả đều giữ giá trị mặc định?
4. **Test:** mỗi biến thể có được định nghĩa kỳ vọng và trường hợp lỗi hay không?
5. **Ownership:** ai có quyền thay đổi abstraction, ai chịu trách nhiệm cho tương thích và migration?
6. **Chi phí nhận thức:** để sửa một quy tắc nhỏ, phải mở bao nhiêu file, hiểu bao nhiêu flag và lần qua bao nhiêu lớp?

Không có ngưỡng cứng “một implementation là smell” hoặc “năm tham số là quá nhiều”. Đánh giá **lợi ích so với chi phí trong ngữ cảnh thực** mới là trọng tâm.

## 3. Ca xuyên suốt: tính phí giao hàng

Giả sử một cửa hàng **hiện chỉ cung cấp giao hàng tiêu chuẩn** tới hai khu vực: `city` và `remote`. Chính sách đã được xác nhận:

- Nếu **giá trị đơn sau giảm giá** từ **500.000đ trở lên**, phí giao tiêu chuẩn là **0đ**.
- Nếu thấp hơn ngưỡng, khu vực `city` có phí **25.000đ**, `remote` có phí **45.000đ**.
- Số tiền tính bằng **đồng Việt Nam nguyên**, và đầu vào số tiền đã được kiểm tra là số nguyên không âm, không vượt miền số nguyên an toàn của JavaScript.
- Không có chính sách giao nhanh, lấy hàng tại cửa hàng hoặc plugin nhà vận chuyển nào được phê duyệt ở giai đoạn này.

Đây là một hợp đồng tương đối nhỏ. Hãy so sánh hai cách triển khai.

### 3.1. Phương án quá sớm: framework cho mọi kiểu giao hàng tưởng tượng

Một lập trình viên giả định tương lai sẽ có delivery, pickup, express, locker, drone, thị trường quốc tế và từng đối tác riêng. Họ tạo API:

```ts
type HypotheticalShippingContext = Readonly<{
  amountAfterDiscountVnd: number;
  zone: string;
  provider?: string;
  express?: boolean;
  pickupStoreId?: string;
  droneRouteId?: string;
  fallbackPolicy?: string;
  experimentalOptions?: Record<string, unknown>;
}>;

interface ShippingStrategy {
  readonly key: string;
  supports(input: HypotheticalShippingContext): boolean;
  calculate(input: HypotheticalShippingContext): Promise<number>;
}

class StandardShippingStrategy implements ShippingStrategy {
  readonly key = "standard";

  supports(input: HypotheticalShippingContext): boolean {
    return input.provider === undefined || input.provider === this.key;
  }

  async calculate(input: HypotheticalShippingContext): Promise<number> {
    if (input.amountAfterDiscountVnd >= 500_000) return 0;
    return input.zone === "city" ? 25_000 : 45_000;
  }
}

class ShippingStrategyRegistry {
  constructor(private readonly strategies: readonly ShippingStrategy[]) {}

  async calculate(input: HypotheticalShippingContext): Promise<number> {
    const strategy = this.strategies.find(item => item.supports(input));
    if (!strategy) throw new Error("No matching shipping strategy");
    return strategy.calculate(input);
  }
}

const shippingRegistry = new ShippingStrategyRegistry([
  new StandardShippingStrategy(),
]);
```

**Đây là một ví dụ chẩn đoán, không phải thiết kế được khuyến nghị trong bối cảnh giả định.** Hệ thống chỉ có một chiến lược thật. Các trường như `droneRouteId`, `fallbackPolicy` và `experimentalOptions` chưa có hợp đồng, chưa có test và chưa được dùng.

Các vấn đề có thể quan sát:

- **Phụ thuộc ngầm:** `zone` là `string` chung; nếu caller truyền giá trị không nhận diện, implementation trên mặc định tính như `remote`. Kiểu hẹp có thể bảo vệ caller tốt hơn.
- **Độ phức tạp gọi hàm:** một phép tính thuần trở thành `async`, yêu cầu `await` và có thêm đường lỗi `No matching shipping strategy` dù sản phẩm chưa cần lookup.
- **Điểm mở rộng mơ hồ:** chưa rõ plugin có thể đổi thuế, ngưỡng miễn phí, cách làm tròn hay tác dụng phụ đến đâu.
- **Chi phí test:** mỗi option tương lai có thể tạo tổ hợp khác, nhưng chưa có yêu cầu để viết expected result.
- **Chi phí điều hướng:** khi sửa ngưỡng, lập trình viên phải lần qua registry, interface, strategy và cấu hình để thấy công thức.

Đáng lưu ý, đây **không phải bằng chứng rằng Strategy pattern luôn xấu**. Nó không phù hợp với **thông tin và nhu cầu hiện tại**. Nếu đã có nhiều nhà vận chuyển thực sự cần được chọn theo runtime và một plugin contract rõ, Registry có thể là giải pháp đúng.

### 3.2. Phương án vừa đủ: một hàm rõ hợp đồng

```ts
export type DeliveryZone = "city" | "remote";

export type DeliveryQuoteInput = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

export function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  if (input.amountAfterDiscountVnd >= 500_000) {
    return 0;
  }

  return input.zone === "city" ? 25_000 : 45_000;
}
```

Phương án này:

- Có **một nơi chịu trách nhiệm** cho chính sách phí giao tiêu chuẩn.
- Dùng `DeliveryZone` thể hiện **hai giá trị thật được hỗ trợ**, thay vì chấp nhận chuỗi tùy ý.
- Hàm **thuần, đồng bộ**: cùng input cho cùng output, không có state hay I/O không cần thiết.
- Có thể kiểm thử từng điều kiện và thay đổi khi yêu cầu thực xuất hiện.
- Không bắt caller biết những khái niệm chưa có như provider, drone hay fallback.

Không có `ShippingStrategy` không có nghĩa hệ thống kém linh hoạt. Mọi caller đang cần đúng một chính sách sẽ gọi `deliveryFeeVnd`; khi chính sách đó đổi, có một nơi để sửa và test. **Sự tập trung trách nhiệm** là dạng linh hoạt đang có giá trị.

### 3.3. Giữ hợp đồng bằng test, không bằng suy đoán

```ts
import { expect, it } from "vitest";
import { deliveryFeeVnd } from "./shipping";

it("tính phí cho cả hai khu vực khi dưới ngưỡng", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "city",
  })).toBe(25_000);

  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "remote",
  })).toBe(45_000);
});

it("miễn phí đúng tại ngưỡng và phía trên ngưỡng", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 500_000, zone: "city",
  })).toBe(0);

  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 500_001, zone: "remote",
  })).toBe(0);
});

it("giữ hành vi với đơn sau giảm giá bằng 0", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 0, zone: "city",
  })).toBe(25_000);
});
```

Các test phản ánh **hợp đồng giả định ở mục 3**. Giá trị 0đ vẫn chịu phí theo biểu thức hiện tại; nếu nghiệp vụ muốn đơn rỗng được miễn phí, đó là yêu cầu/bug fix riêng cần xác nhận, không tự gộp trong bước loại bỏ abstraction dư thừa.

TypeScript union chỉ bảo vệ các lời gọi được type-check. Nếu `zone` đến từ HTTP/JSON, cần kiểm tra runtime tại boundary thay vì tin rằng dữ liệu ngoài tự thuộc `DeliveryZone`. Nhu cầu validation thật **không phải tổng quát hóa sớm**.

## 4. Khi thay đổi tương lai trở thành yêu cầu thật

Ba tháng sau, cửa hàng xác nhận một yêu cầu mới: **khách có thể tự đến cửa hàng nhận hàng (pickup), với phí giao hàng bằng 0đ**. Khách chọn giao hàng tiêu chuẩn vẫn giữ chính sách cũ. Đây không còn là “có thể sau này”: đã có **biến thể nghiệp vụ thứ hai**, hợp đồng và kết quả kỳ vọng.

Ta có thể bổ sung đúng biến thể đó mà không dựng plugin system:

```ts
import { deliveryFeeVnd, type DeliveryZone } from "./shipping";

type FulfillmentChoice =
  | Readonly<{ kind: "delivery"; zone: DeliveryZone }>
  | Readonly<{ kind: "pickup"; storeId: string }>;

function fulfillmentFeeVnd(
  amountAfterDiscountVnd: number,
  choice: FulfillmentChoice
): number {
  if (choice.kind === "pickup") {
    return 0;
  }

  return deliveryFeeVnd({
    amountAfterDiscountVnd,
    zone: choice.zone,
  });
}
```

Đây là **discriminated union**: lựa chọn `delivery` có `zone`, lựa chọn `pickup` có `storeId`. Type checker hỗ trợ phân biệt trường hợp hợp lệ thay vì cho phép mọi tổ hợp `isPickup`, `zone`, `pickupStoreId`.

Trong ví dụ tính phí, `storeId` chưa được sử dụng để tính giá, nhưng là dữ liệu thật của lựa chọn pickup phục vụ bước tạo đơn và chọn cửa hàng. Nếu helper chỉ cần biết **có pickup hay không**, một type đầu vào hẹp hơn cho riêng phép tính cũng có thể hợp lý; không nhất thiết truyền cả đối tượng nghiệp vụ lớn xuyên mọi tầng.

### 4.1. Test cho biến thể đã được xác nhận

```ts
import { expect, it } from "vitest";
import { fulfillmentFeeVnd } from "./fulfillment";

it("pickup miễn phí kể cả khi dưới ngưỡng giao tiêu chuẩn", () => {
  expect(fulfillmentFeeVnd(100_000, {
    kind: "pickup", storeId: "STORE-01",
  })).toBe(0);
});

it("delivery vẫn giữ hai mức phí và ngưỡng cũ", () => {
  expect(fulfillmentFeeVnd(100_000, {
    kind: "delivery", zone: "remote",
  })).toBe(45_000);

  expect(fulfillmentFeeVnd(500_000, {
    kind: "delivery", zone: "city",
  })).toBe(0);
});
```

Ví dụ giả định `fulfillmentFeeVnd` được export từ module `fulfillment` để file test import được; code minh họa trước đó cần thêm `export` khi tách thành module thực tế. Ngoài test phí, luồng pickup thật còn cần kiểm tra cửa hàng tồn tại, có nhận hàng, thời gian phục vụ và quyền của khách. Những việc đó thuộc workflow/domain service thích hợp, không tự nhét vào hàm thuần tính phí.

### 4.2. Bước này có phải refactoring thuần túy?

Không hoàn toàn. **Thêm lựa chọn pickup là thay đổi tính năng** có hợp đồng mới, phải có acceptance test. Nếu cùng lúc tái tổ chức code để dùng chung phép tính `deliveryFeeVnd`, hãy phân biệt hai mục tiêu:

1. **Bảo toàn** kết quả cho các lựa chọn delivery đã tồn tại.
2. **Bổ sung** hành vi mới cho pickup theo đặc tả được duyệt.

Nếu `deliveryFeeVnd` là API public, không được xóa hoặc đổi chữ ký của nó chỉ để thêm loại lựa chọn mới. Một wrapper `fulfillmentFeeVnd` như trên có thể giữ API cũ trong giai đoạn chuyển đổi; quyết định bỏ API cũ cần xét consumer và versioning.

### 4.3. Bao giờ một Strategy hoặc registry trở nên đáng giá?

Ví dụ sau này hệ thống **thật sự tích hợp** hai hoặc nhiều hãng vận chuyển với những hợp đồng độc lập:

- Một hãng cần gọi API báo giá và xử lý timeout.
- Một hãng khác dùng bảng giá đã đồng bộ; chính sách retry khác.
- Merchant có thể chọn provider khi chạy; các provider có thể được phát hành hoặc quản trị riêng.
- Cần test contract chung về đơn vị tiền, kết quả lỗi và trách nhiệm trả báo giá.

Lúc đó, một interface như `ShippingRateProvider` với nhiều implementation thực, dependency injection và chiến lược chọn provider **có thể tạo ra giá trị**. Ranh giới ấy được tạo vì **biến thiên và phụ thuộc đã hiện diện**, không phải vì muốn hỗ trợ “mọi phương thức vận chuyển tương lai”.

Không cần chờ tới một số lượng implementation nhất định: một adapter cho API bên ngoài đã có giá trị kiểm soát side effect và test, ngay cả khi chưa có provider thứ hai. **Lý do tồn tại của interface** quan trọng hơn số class.

## 5. Linh hoạt thông qua ranh giới đúng, không thông qua số lượng pattern

Các kỹ thuật có thể mang giá trị ngay hôm nay:

### 5.1. Đặt tên theo trách nhiệm hiện tại

```ts
function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  // Một chính sách giao hàng có tên và giới hạn rõ.
  return input.amountAfterDiscountVnd >= 500_000
    ? 0
    : input.zone === "city" ? 25_000 : 45_000;
}
```

Tên `deliveryFeeVnd` thể hiện được điều code đang làm. Ngược lại, `calculateAnyPriceForAnyFulfillmentInAnyMarket` tạo cảm giác tổng quát nhưng không cung cấp hợp đồng chính xác. Một tên có phạm vi hẹp không cản trở việc đổi tên hoặc tách khái niệm khi nhu cầu thật phát sinh.

### 5.2. Cô lập quy tắc dễ thay đổi

Nếu nhiều caller cần phí, đừng sao chép ngưỡng miễn phí ở năm nơi. Dùng một hàm tính phí chung thuộc chính sách hiện hành. Đây là cách xử lý *Duplicate Code* có cơ sở: **cùng một tri thức nghiệp vụ** cần một nguồn sự thật, không phải một engine cho hàng trăm luật giả định.

### 5.3. Phân tách phép tính khỏi I/O thực tế

Một luồng tạo đơn có thể cần repository, payment gateway và event publisher. Đó là **phụ thuộc thật** cần cách kiểm thử và quản lý lỗi, bất kể có một hay nhiều implementation. Có thể tách:

```ts
type OrderRepository = {
  save(order: Order): Promise<void>;
};

async function persistQuotedOrder(
  order: Order,
  repository: OrderRepository
): Promise<void> {
  await repository.save(order);
}
```

Đoạn này giả định `Order` là một type đã có của ứng dụng và chỉ minh họa **ranh giới với I/O**. Truyền một repository theo hợp đồng có thể giúp test và đổi hạ tầng mà không buộc chính sách giá phụ thuộc database. Nhưng nếu chỉ tạo thêm năm lớp `RepositoryAdapterFactory`, `RepositoryAdapterProvider` và `RepositoryAdapterResolver` dù không có lý do vận hành, đó lại là tầng tổng quát hóa cần xem xét.

### 5.4. Giữ những quyết định chưa chắc chắn có thể thay đổi

Đặt validation ở boundary, dùng các type rõ nghĩa, tránh giấu dữ liệu request vào singleton, và viết test hành vi cho API public. Những việc này **giảm chi phí thay đổi thật**, kể cả khi chưa dự đoán được thay đổi nào sẽ đến.

Thiết kế linh hoạt không có nghĩa “không bao giờ phải sửa caller”. Nó có nghĩa khi yêu cầu đến, **phạm vi và nguyên nhân thay đổi có thể hiểu và kiểm soát**.

## 6. Khi nào đầu tư trước là hợp lý?

Không nên biến YAGNI thành lý do bỏ qua các rủi ro đã biết. Có những trường hợp việc xây một ranh giới hoặc khả năng mở rộng **trước khi có nhiều implementation** là hợp lý:

| Tình huống | Vì sao có căn cứ? | Điều cần chứng minh |
| --- | --- | --- |
| **Public API khó thay đổi về sau** | Consumer ngoài có chi phí nâng cấp lớn. | Hợp đồng và khả năng tương thích thực tế, thay vì đoán hết mọi trường tùy chọn. |
| **Plugin system đã là yêu cầu sản phẩm** | Bên thứ ba thực sự cần cung cấp implementation riêng. | Cách đăng ký, kiểm soát quyền, version, lỗi và contract tests. |
| **Ranh giới hạ tầng có I/O** | Phải quản lý retry, timeout, test fake, thay provider theo môi trường. | Hợp đồng tối thiểu và mức phụ thuộc cần thiết. |
| **Dữ liệu/schema thay đổi khó hoàn tác** | Migration có ảnh hưởng dữ liệu lịch sử và client. | Quy tắc tương thích, kế hoạch chuyển đổi và điều kiện rollback. |
| **Tính an toàn và tuân thủ** | Một quyết định khó thay đổi hoặc sai gây hậu quả lớn. | Yêu cầu kiểm soát cụ thể, owner và test/audit tương ứng. |
| **Biến thể đã nằm trong kế hoạch được phê duyệt** | Có tiêu chí nghiệm thu và dự kiến tích hợp rõ, không chỉ lời đồn. | Ranh giới thật giữa các biến thể, không mở rộng quá phạm vi đã hiểu. |

Ngay cả ở các trường hợp trên, nên thiết kế **hợp đồng hẹp và rõ**, không biến “khó thay đổi” thành lý do thêm những điểm cấu hình không có yêu cầu.

### Quyết định một chiều và hai chiều

- Quyết định **tương đối dễ đảo ngược** (chuyển một hàm nội bộ sang Strategy khi có biến thể) thường có thể hoãn đến khi có bằng chứng.
- Quyết định **khó đảo ngược** (công khai wire format, thay mô hình dữ liệu lưu trữ, cam kết version API với đối tác) cần xem xét sớm hơn và kiểm tra tương thích.

Sự phân biệt này phụ thuộc kiến trúc thực: một refactoring nội bộ trong monorepo có thể rẻ, nhưng cùng thay đổi ấy ở thư viện đã phát hành lại đắt. **Không dùng một khuyến nghị chung cho mọi ranh giới.**

## 7. Chi phí của abstraction sớm không chỉ là số dòng

Đánh giá chi phí cần nhìn vào những việc một nhóm phải duy trì:

| Loại chi phí | Biểu hiện trong thực tế | Cách thu thập bằng chứng |
| --- | --- | --- |
| **Nhận thức** | Một thay đổi phí nhỏ phải lần qua nhiều interface/registry. | Đọc đường đi một request, xem review và thời gian tìm nguyên nhân lỗi. |
| **Tương thích** | Một interface chung buộc giữ các tham số không còn dùng. | Xem caller, public contract, số bản triển khai bị ảnh hưởng. |
| **Kiểm thử** | Nhiều option/hook chưa có yêu cầu nhưng tạo trạng thái tổ hợp. | Ma trận test, lỗi ở nhánh hiếm, coverage theo đường thật. |
| **Vận hành** | Plugin/cấu hình mở thêm điểm thất bại, lựa chọn provider mơ hồ. | Log, trace, sự cố và thủ tục cấu hình. |
| **Coupling** | Thay đổi một chính sách đòi sửa nhiều consumer độc lập. | Lịch sử PR, phụ thuộc module và số file thường đổi cùng nhau. |
| **Hiệu năng** | Nhiều phép tra registry, serialize hoặc gọi async không cần thiết. | Benchmark/profile khi đường chạy nhạy cảm; không đoán dựa trên hình thức. |

Các con số này là **tín hiệu định hướng**. Không có ngưỡng “ba lớp là quá nhiều” hay “hai lần sửa chung là phải Extract Class”. Một framework có thể xứng đáng nếu nó đang giải quyết vấn đề thật với nhiều consumer, dù nội bộ phức tạp.

**Bài toán giá trị:** lợi ích phòng tránh lỗi và giảm chi phí thay đổi trong các kịch bản đáng tin phải đủ lớn để bù cho chi phí API, test, triển khai và bảo trì ngay hôm nay.

## 8. Liên hệ với các code smell khác

Tổng quát hóa sớm có thể **tạo ra hoặc che giấu** các mùi mã khác:

| Code smell liên quan | Mối liên hệ | Cách xem xét |
| --- | --- | --- |
| **Large Class** | `UniversalManager` được tạo để xử lý mọi loại nghiệp vụ tương lai. | Xác định trách nhiệm thật đang tồn tại, rồi tách theo owner và thay đổi có căn cứ. |
| **Long Method** | Một engine tổng quát có nhiều nhánh `mode`, `strategy`, `fallback`. | Tìm nhánh có consumer thật; không Extract Method hàng loạt chỉ để giấu độ dài. |
| **Duplicate Code** | Quá sợ trùng khiến hai chính sách độc lập bị ép chia sẻ abstraction. | Chỉ chia sẻ khi cùng ý nghĩa, hợp đồng và lý do thay đổi. |
| **Feature Envy** | Helper tổng quát phải đọc rất nhiều trường từ đối tượng khác. | Đánh giá chủ sở hữu dữ liệu và hành vi, giảm dependency dư. |
| **Shotgun Surgery** | Thêm một tùy chọn vào engine khiến nhiều strategy, config và adapter phải sửa. | Xem lại thiết kế điểm mở rộng và phạm vi biến thiên. |
| **Long Parameter List** | Một hàm nhận các tham số `futureOption`, `reserved` và boolean mode. | Bỏ những đầu vào không phục vụ hành vi hiện có trước khi nghĩ đến parameter object. |
| **Dead Code** | Abstract hooks, plugin placeholders và nhánh tương lai không có đường thực thi. | Kiểm tra registration, public API, feature flags rồi mới xóa có kiểm chứng. |

Ví dụ một `GenericRuleEngine` có thể loại vài dòng *Duplicate Code* về mặt cú pháp, nhưng lại khiến toàn bộ sản phẩm phụ thuộc vào một mô hình rule khó hiểu. **Giảm một chỉ số đơn lẻ không chứng minh chất lượng thiết kế tăng lên.**

## 9. Quy trình chọn mức linh hoạt đủ dùng

```mermaid
flowchart TD
    A["Có ý tưởng thêm abstraction/điểm mở rộng"] --> B["Nêu thay đổi cụ thể và owner"]
    B --> C{"Nhu cầu, ràng buộc hay biến thể đã được xác nhận?"}
    C -- "Chưa" --> D["Giữ code rõ, trách nhiệm hẹp và test"]
    D --> E["Ghi lại giả thuyết, không xây framework"]
    C -- "Có" --> F["So biến thể, hợp đồng và ranh giới"]
    F --> G["Chọn abstraction nhỏ nhất giải quyết nhu cầu"]
    G --> H["Thêm test cho cũ và mới"]
    H --> I["Thực hiện thay đổi nhỏ, đọc diff"]
    I --> J{"Lợi ích lớn hơn coupling/chi phí mới?"}
    J -- "Chưa" --> K["Giảm scope hoặc điều chỉnh ranh giới"]
    K --> F
    J -- "Có" --> L["Dừng ở nhu cầu đã biết"]
```

Một trình tự thực hành:

1. **Viết yêu cầu ở thì hiện tại.** “Có hai nhà vận chuyển cần tính phí theo hai hợp đồng đã phê duyệt” cụ thể hơn “sau này chắc nhiều nhà vận chuyển”.
2. **Ghi những gì giống nhau và khác nhau thật.** Input, output, lỗi, thời điểm đọc, policy owner và tác dụng phụ.
3. **Tìm ranh giới sở hữu ổn định.** Một helper thuần, adapter hạ tầng hoặc module domain có thể đủ; đừng bắt đầu từ một pattern tên đẹp.
4. **Đánh giá khả năng hoãn quyết định.** Nếu thay đổi nội bộ và rẻ, có thể làm đơn giản hôm nay. Nếu là contract công khai khó đổi, thiết kế và test sớm đúng phần contract đó.
5. **Viết test hành vi trước khi refactor.** Bao gồm biến thể hiện tại, trường hợp biên và lỗi có ý nghĩa.
6. **Giảm abstraction không dùng, hoặc thêm đúng một điểm mở rộng có thật.** Không mở rộng API vì kịch bản chưa được yêu cầu.
7. **Chạy typecheck/test và đọc diff.** So kết quả, side effect, lỗi và các caller. Với public API, kiểm tra versioning và consumer.
8. **Đánh giá chi phí điều hướng.** Sửa một quy tắc có dễ hơn không? Có cần thêm nhiều cờ khi yêu cầu mới đến? Nếu chưa, abstraction có thể vẫn sai.
9. **Dừng khi giải quyết xong thay đổi thật.** Không cố hoàn thiện “hệ thống hỗ trợ mọi khả năng” trong cùng PR.

## 10. Refactor ngược: loại bỏ tầng tổng quát hóa chưa dùng

Một thiết kế quá tổng quát đã tồn tại không có nghĩa phải viết lại từ đầu. Có thể **thu hẹp dần abstraction** nếu đã kiểm tra phạm vi và hợp đồng.

### 10.1. Nhận diện đường thực thi hiện tại

Ở ví dụ `ShippingStrategyRegistry`:

- Registry đang có đúng một `StandardShippingStrategy`.
- Không có consumer hợp lệ nào đăng ký thêm strategy.
- Các trường `droneRouteId` và `experimentalOptions` không có hợp đồng được sử dụng.
- Phép tính hiện tại là thuần, không cần `Promise` hay dependency ngoài.

Đó là các **giả định phải xác nhận trên codebase thật**. Trước khi xóa registry, phải xem public exports, runtime registration, cấu hình, dependency injection và các bản phát hành được hỗ trợ. “IDE chỉ thấy một class” không chứng minh plugin bên ngoài không tồn tại.

### 10.2. Bảo vệ hành vi

Thêm characterization tests ở **lớp caller** đối với mọi giá trị hiện được hỗ trợ: `city`, `remote`, dưới/đúng/trên ngưỡng, miền input hợp lệ và hành vi lỗi đã cam kết. Nếu có caller đang dùng `await registry.calculate(...)`, việc thay bằng một hàm đồng bộ có thể vẫn cần adapter để giữ **hợp đồng kiểu trả về và cách xử lý lỗi** ở boundary.

Không tự biến một API async thành sync nếu public consumer phụ thuộc vào `Promise`, ngay cả khi kết quả số tiền giống nhau.

### 10.3. Tách lõi tính toán, giữ adapter nếu cần

Một đường chuyển đổi có thể là:

```ts
// Lõi: phép tính đồng bộ theo chính sách thật.
function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  if (input.amountAfterDiscountVnd >= 500_000) return 0;
  return input.zone === "city" ? 25_000 : 45_000;
}

// Adapter chỉ khi cần bảo toàn API async đã có consumer:
async function calculateShippingLegacy(
  input: DeliveryQuoteInput
): Promise<number> {
  return deliveryFeeVnd(input);
}
```

Ở đây adapter có lý do **tương thích thực tế** nếu một contract cũ yêu cầu Promise, không phải vì “để linh hoạt cho mọi tương lai”. Khi không có consumer cần adapter, giữ nó lại có thể chỉ tái tạo tầng dư thừa.

Nếu interface cũ đã nhận `zone: string` với các giá trị khác được xử lý như `remote`, việc chuyển sang union chặt hơn là **thay đổi hợp đồng kiểu**. Phải xác nhận miền dữ liệu đã được hỗ trợ và cách validate trước khi quyết định bỏ hành vi cũ.

### 10.4. Xóa phần không dùng rồi kiểm tra

Sau khi caller đã dùng lõi mới và đường cũ được xác nhận không còn consumer, xóa plugin placeholders, flags và registry không dùng. Đọc diff để bảo đảm không xóa side effect của module khởi tạo, registration động hay đường rollback còn hợp lệ.

Đây là hướng **Remove Middle Man / Collapse Hierarchy / Inline Function** hoặc đơn giản hóa luồng gọi, tùy cấu trúc thật. Không cần áp dụng tất cả kỹ thuật cùng lúc. Mục tiêu là **giảm indirection vô ích** trong khi giữ hợp đồng cần thiết.

## 11. Những hiểu lầm và bẫy thường gặp

**“YAGNI nghĩa là không cần kiến trúc.”** Sai. Đặt trách nhiệm rõ, test hành vi, quản lý dữ liệu và kiểm soát side effect là công việc hiện tại. YAGNI chống lại việc xây năng lực chưa cần, không chống thiết kế tốt.

**“Cứ một interface, một implementation thì chắc chắn là smell.”** Sai. Interface cho cổng I/O, API plugin đã cam kết hoặc fake test có thể có giá trị. Hỏi lý do và bằng chứng thay vì đếm.

**“Càng nhiều điểm mở rộng càng linh hoạt.”** Không nhất thiết. Mỗi hook mở thêm hợp đồng, trạng thái và nghĩa vụ tương thích. Một hệ thống khó hiểu và khó kiểm thử có thể **kém linh hoạt hơn** dù rất nhiều interface.

**“Không được tạo abstraction cho tới bản sao thứ ba.”** “Rule of three” là gợi ý, không phải luật. Một khái niệm nghiệp vụ với bất biến rõ có thể đáng tách ngay lần đầu; ngược lại, ba đoạn giống cú pháp thuộc ba policy độc lập vẫn không nên ép dùng chung.

**“Dự đoán càng nhiều càng giảm công sửa.”** Nếu dự đoán sai, nhóm phải duy trì lớp thừa và sửa API tưởng tượng. Thiết kế tốt để thay đổi khi có thông tin mới thường kinh tế hơn.

**“Biến mọi lựa chọn thành config sẽ tránh sửa code.”** Config cũng là một API, cần schema, validate, default, bảo mật, test và vận hành. Một tham số cấu hình không có use case có thể làm tăng lỗi hơn là giảm thay đổi.

**“Một engine chung luôn tốt hơn code lặp.”** Chia sẻ khi **cùng trách nhiệm và lý do thay đổi**; nếu hai chính sách có owner riêng, một ít trùng cú pháp có thể giúp chúng tiến hóa độc lập.

**“Bỏ registry không thể thay đổi hành vi.”** Có thể thay đổi Promise, lỗi, thứ tự lựa chọn, registration, logs hoặc side effect. Cần phân tích caller và contract thay vì chỉ so con số cuối.

**“Test xanh chứng minh abstraction hợp lý.”** Test bảo vệ hành vi được kiểm tra, không tự chứng minh tổng chi phí bảo trì hay hướng thay đổi trong tương lai. Vẫn phải đánh giá độ rõ ràng và coupling.

**“Đầu tư trước luôn sai.”** Với dữ liệu khó migration, public API, yêu cầu an toàn hoặc plugin platform đã có cam kết, chuẩn bị ranh giới sớm có thể đúng. Điều cần tránh là **cam kết những biến thể chưa hiểu**.

## 12. Bài tập thực hành: có nên xây một engine xuất báo cáo?

Một ứng dụng hiện chỉ cần xuất báo cáo CSV. Đội phát triển đã có:

```ts
type ReportRow = Readonly<{
  orderId: string;
  totalVnd: number;
}>;

function escapeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportCsv(rows: readonly ReportRow[]): string {
  const header = "orderId,totalVnd";
  const body = rows.map(row =>
    escapeCsvCell(row.orderId) + "," + String(row.totalVnd)
  );
  return [header, ...body].join("\n");
}
```

Chính sách giả định: đầu vào đã có ID và số tiền hợp lệ, CSV được tạo thành chuỗi, mọi trường ID được bao trong dấu nháy kép và dấu nháy kép bên trong được escape; hàng đầu là header. Đoạn này là **ví dụ tối giản**, chưa bao quát mọi biến thể encoding, formula injection hoặc dialect CSV trong sản phẩm thực.

Một người đề nghị xây ngay:

```ts
interface ReportExporter {
  supports(format: string): boolean;
  export(rows: readonly ReportRow[]): Promise<Uint8Array>;
}

interface ReportExporterFactory {
  create(format: string, version: string): ReportExporter;
}
```

Lý do đưa ra: “Sau này chắc có PDF, XLSX, XML, lưu cloud, streaming và thêm 10 tùy chọn khác.” Nhưng **chưa có yêu cầu hoặc consumer nào** cho các định dạng đó.

### Câu hỏi

1. Vấn đề nào **đang tồn tại** mà interface/factory giải quyết? Hay chủ yếu đang xây cho dự đoán?
2. Những phần nào của `exportCsv` là **trách nhiệm thực** nên được giữ dễ hiểu, kiểm thử được?
3. Nếu tuần sau sản phẩm xác nhận thêm **JSON download**, bước thay đổi nhỏ nhất là gì? Có lập tức cần factory và registry không?
4. Nếu PDF sau này phải gọi một service ngoài và trả binary bất đồng bộ, có nên ép `exportCsv` hôm nay phải trả `Promise<Uint8Array>` chỉ để mọi định dạng giống nhau không?
5. Giả sử public API đã cam kết kiểu trả về `string` cho CSV, đổi nó thành `Uint8Array` chỉ để tổng quát hóa có phải refactoring bảo toàn hợp đồng không?
6. Những test nào cần thiết trước khi chỉnh `exportCsv` để tránh mất dữ liệu, đổi thứ tự hoặc escape sai?

### Hướng giải và một bước mở rộng có căn cứ

**Câu 1–2:** Khi chỉ có CSV, `exportCsv` là hàm có đầu vào/đầu ra rõ; một interface chứa `supports`, factory nhận `version` và API binary async chưa giải quyết nhu cầu đã xác nhận. Một số vấn đề hiện tại vẫn cần làm đúng: escape, thứ tự cột, quy ước xuống dòng và các ràng buộc bảo mật khi xuất CSV.

**Câu 3:** Khi JSON download được phê duyệt, có thể bổ sung một hàm đơn giản:

```ts
function exportJson(rows: readonly ReportRow[]): string {
  return JSON.stringify(rows);
}

type ReportFormat = "csv" | "json";

function exportReportText(
  rows: readonly ReportRow[],
  format: ReportFormat
): string {
  return format === "csv" ? exportCsv(rows) : exportJson(rows);
}
```

Đây là **thay đổi tính năng** có test mới, không phải một “refactoring” chỉ đổi cấu trúc. Hai định dạng thật đều trả text trong ví dụ nên một nhánh nhỏ, dễ nhìn có thể phù hợp. Nếu sau này có nhiều implementation độc lập, stream, binary hoặc plugin, có thể đánh giá lại contract ở thời điểm đó.

**Câu 4–5:** Không nên ép CSV thành API async/binary chỉ vì tưởng tượng một đường PDF tương lai, trừ khi hệ thống có **hợp đồng bao phủ cả hai thật sự cần thiết**. Đổi return type public có thể phá consumer, dù bytes có thể biểu diễn cùng thông tin; phải xem versioning và migration.

**Câu 6:** Tối thiểu nên test thứ tự header và dòng, ký tự dấu phẩy trong ID, dấu nháy kép, chuỗi rỗng, ký tự xuống dòng trong trường được quote, danh sách rỗng và quy ước đầu ra. Với CSV mở bằng spreadsheet, cần cân nhắc **formula injection** theo threat model và cơ chế escape/neutralize đã được chấp thuận; đừng nghĩ thêm một vài ký tự quote là luôn đủ.

Ví dụ test cho hợp đồng hiện tại:

```ts
import { expect, it } from "vitest";
import { exportCsv } from "./report";

it("giữ header và thứ tự hàng", () => {
  expect(exportCsv([
    { orderId: "A-1", totalVnd: 100_000 },
    { orderId: "B-2", totalVnd: 200_000 },
  ])).toBe(
    'orderId,totalVnd\n"A-1",100000\n"B-2",200000'
  );
});

it("escape dấu nháy kép trong mã đơn", () => {
  expect(exportCsv([
    { orderId: 'A"2', totalVnd: 10 },
  ])).toBe('orderId,totalVnd\n"A""2",10');
});

it("chỉ xuất header khi danh sách rỗng", () => {
  expect(exportCsv([])).toBe("orderId,totalVnd");
});
```

Ví dụ test giả định `exportCsv` được export từ file `report.ts`; mã minh họa ban đầu cần thêm `export` khi dùng dưới dạng module riêng. Các tình huống test này không tự chứng minh an toàn cho toàn bộ dữ liệu có thể mở bằng phần mềm bảng tính.

### Tự đánh giá chi phí

| Phương án | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Giữ `exportCsv` với test rõ | Ít phần phải hiểu, hợp đồng đơn giản. | Khi có định dạng thứ hai, cần thêm API phù hợp. |
| Thêm `exportJson` khi có yêu cầu thật | Mỗi định dạng có trách nhiệm rõ, dễ kiểm thử riêng. | Có một điểm chọn format; cần quản lý input và response type. |
| Xây factory/plugin cho mọi format ngay từ ngày đầu | Có vẻ mở rộng được trên giấy. | Hợp đồng chưa biết, nhiều hook không dùng, thay đổi kiểu trả về có thể phá client. |
| Tách service export khi PDF/streaming/các nhà cung cấp thật xuất hiện | Có thể kiểm soát I/O, lỗi và vòng đời deployment. | Chi phí mạng, vận hành và tương thích phải được chứng minh bằng nhu cầu thực. |

## 13. Checklist trước khi thêm hoặc xóa một abstraction

1. **Thay đổi thật nào cần được hỗ trợ?** Có user story, API contract, bug hoặc phụ thuộc hiện hữu?
2. **Biến thể đã được hiểu chưa?** Khác biệt về input, output, lỗi, side effect, ownership và phiên bản đã rõ?
3. **Abstraction có một trách nhiệm diễn đạt được không?** Hay tên chung che một nhóm tính năng chưa biết?
4. **Có consumer thực cho điểm mở rộng không?** Nếu chỉ một implementation, nó có bảo vệ ranh giới đáng kể như I/O hay plugin contract không?
5. **Có đang tạo flag/option chưa dùng không?** Ai đảm bảo các tổ hợp hợp lệ và có test?
6. **Có thể chọn một thiết kế đơn giản mà vẫn giữ quy tắc tập trung không?** Hàm thuần, module rõ hoặc union type có đủ?
7. **Quyết định này dễ hay khó đảo ngược?** Public API, schema và dữ liệu lịch sử cần bảo vệ từ sớm hơn không?
8. **Tổng chi phí của abstraction có được chứng minh không?** Code navigation, test, coupling, deploy, versioning, debugging?
9. **Nếu đang bỏ tầng thừa, đã xác nhận đường dùng và hợp đồng chưa?** Public export, DI, dynamic registry, Promise, side effect?
10. **Test bảo vệ hành vi hiện tại và thay đổi mới chưa?** Có tách characterization test khỏi acceptance test?
11. **Refactoring có làm ranh giới rõ hơn không?** Hay chỉ giảm số file/nâng số class theo sở thích?
12. **Đã có điều kiện dừng chưa?** Dừng ở biến thể đã biết, không cố hoàn thiện các kịch bản chưa có đặc tả.

**Kết luận:** Thiết kế linh hoạt không phải cuộc thi tạo nhiều interface, strategy hay cấu hình. Nó là khả năng **thay đổi đúng trách nhiệm với phạm vi và rủi ro kiểm soát được**. *Premature Generalization* xảy ra khi chúng ta trả chi phí cho những biến thể chưa hiểu, làm code hôm nay khó đọc và khó bảo trì hơn. Hãy ưu tiên hợp đồng rõ, phụ thuộc tường minh, test và một nguồn sự thật cho quy tắc thật; thêm điểm mở rộng **khi có bằng chứng về biến thiên hoặc ràng buộc khó đảo ngược**, và giữ quyền điều chỉnh thiết kế khi thông tin mới xuất hiện.
