# Phân biệt Feature Envy với dịch vụ điều phối hoặc chiến lược dùng nhiều đối tượng

Một phương thức trong `DispatchCoordinator` đọc `order.address.street`, `ward`, `district`, `city`, `postalCode` rồi tự chuẩn hóa địa chỉ. Cũng chính lớp này gọi kho để giữ hàng, gọi hãng vận chuyển để lấy mã nhãn và gửi sự kiện vận đơn đã tạo. Nên chuyển toàn bộ phương thức, thậm chí cả lớp, vào `ShippingAddress` vì nó sử dụng nhiều thuộc tính của đối tượng khác?

**Không.** Phần **biến đổi địa chỉ theo quy tắc do địa chỉ sở hữu** có thể đang ở sai chỗ. Nhưng phần **điều phối các dịch vụ và tác dụng phụ** có lý do chính đáng để nằm ngoài đối tượng địa chỉ. Một chiến lược định giá đọc đồng thời dữ liệu đơn hàng, hạng khách, khu vực và chương trình ưu đãi cũng chưa chắc là *Feature Envy*: nếu các dữ liệu ấy cùng là đầu vào cho **một quy tắc giá riêng**, chuyển quy tắc vào một đối tượng bất kỳ có thể làm mô hình kém đúng hơn.

Trong chương **Hành vi đặt sai chỗ**, bài học **“Phân biệt Feature Envy với dịch vụ điều phối hoặc chiến lược dùng nhiều đối tượng”** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun hướng đến việc nhận diện code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*, kiểm tra chúng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì dịch chuyển code máy móc.

**Mục tiêu:** sau bài học, người học có thể phân biệt mối quan tâm quá mức tới dữ liệu lớp khác với vai trò phối hợp hợp lệ; xác định đúng chủ sở hữu của một bất biến, chính sách hoặc quy trình; kiểm chứng bằng call graph, điểm đọc/ghi và test; áp dụng **Move Function/Move Method** ở phần thật sự thuộc dữ liệu, nhưng giữ **orchestration** và **strategy/policy** ở ranh giới thích hợp.

## 1. Feature Envy: câu hỏi về quyền sở hữu hành vi

**Feature Envy** là code smell khi một hàm hoặc phương thức dường như quan tâm đến dữ liệu và hành vi của **một đối tượng khác** nhiều hơn đến trách nhiệm nơi nó đang được đặt. Ví dụ điển hình: lớp A liên tục đọc thuộc tính của B, tự thực hiện các phép tính thuộc bất biến của B, rồi trả kết quả mà B đáng lẽ có thể cung cấp.

```ts
type Rectangle = Readonly<{
  width: number;
  height: number;
}>;

class ReportBuilder {
  area(rect: Rectangle): number {
    return rect.width * rect.height;
  }
}
```

Nếu `width`, `height` và phép tính diện tích là **khái niệm ổn định, được sở hữu bởi mô hình hình chữ nhật**, `area` có thể thích hợp gần `Rectangle` hơn. Nhưng trong kiến trúc data-oriented, một **hàm thuần `rectangleArea(rect)` trong module hình học** cũng có thể là vị trí rất hợp lý. *“Gần dữ liệu”* không đồng nghĩa **bắt buộc chuyển mọi function thành method của class**.

### Không đồng nhất “nhiều lần truy cập dữ liệu khác” với Feature Envy

Một hàm đọc nhiều object vì cần **kết hợp** chúng có thể đang làm đúng việc:

- Một application service lấy đơn từ repository, gọi inventory, thanh toán và event publisher.
- Một policy tính phí giao hàng dựa trên giá giỏ, hạng hội viên, khu vực và mã ưu đãi.
- Một adapter chuyển dữ liệu từ DTO của API bên ngoài thành dữ liệu nội bộ.
- Một report projection tổng hợp các bản ghi để trả về màn hình.
- Một use case kiểm tra điều kiện giữa nhiều aggregate có chủ sở hữu riêng.

Trong những trường hợp này, không có một đối tượng dữ liệu nào hiển nhiên sở hữu **tất cả** hành vi. Ép chuyển code vào một đối tượng bất kỳ chỉ để giảm số lần truy cập thuộc tính có thể tạo **coupling, vòng phụ thuộc và trách nhiệm sai**.

## 2. Ba vai trò cần phân biệt trước khi refactor

| Vai trò | Câu hỏi mà nó trả lời | Dữ liệu thường đọc | Vị trí thường phù hợp |
| --- | --- | --- | --- |
| **Hành vi thực sự thuộc dữ liệu** | “Giá trị này có đúng, chuẩn hóa hoặc tính toán thế nào theo quy tắc của chính nó?” | Nhiều field của **một** object/value object | Method trên owner, hoặc hàm thuần trong module của khái niệm đó |
| **Dịch vụ điều phối (orchestrator)** | “Các bước của use case diễn ra theo thứ tự nào? Gọi hệ thống nào, xử lý lỗi và kết quả ra sao?” | Nhiều entity, repository, gateway, event và kết quả trung gian | Application service, use-case handler, coordinator |
| **Chiến lược/chính sách (strategy/policy)** | “Trong bối cảnh hiện tại, quy tắc lựa chọn hoặc tính toán nào áp dụng?” | Các **facts từ nhiều object**, có thể qua một hợp đồng đầu vào | Domain service, policy object, strategy hoặc hàm thuần có tên theo quy tắc |

**Ranh giới quan trọng:** chỉ riêng việc hàm đọc `order`, `customer` và `address` **không chứng minh** nó là coordinator. Nếu hàm chủ yếu tính một chính sách phí, nó có thể là **policy**, không phải application service. Ngược lại, một coordinator có thể đọc nhiều trường của đơn để chuyển dữ liệu cho gateway mà không trực tiếp sở hữu phép tính của từng value object.

### Dấu hiệu về ngôn ngữ đặt tên

Hãy thử mô tả hành vi bằng một câu:

- “Chuẩn hóa và trình bày **địa chỉ bưu chính**”: ứng viên thuộc `ShippingAddress` hoặc module formatter địa chỉ.
- “Đặt hàng trong kho, tạo nhãn vận chuyển rồi phát sự kiện”: một **workflow điều phối**.
- “Chọn mức phí dựa trên hạng khách, giá trị đơn, khu vực và ưu đãi”: một **quy tắc định giá**.

Tên gọi chỉ là gợi ý. Cần xem **bất biến, lý do thay đổi, hợp đồng và tác dụng phụ** để xác nhận chỗ đặt đúng.

## 3. Sáu câu hỏi kiểm chứng quyền sở hữu

Trước khi dùng **Move Method**, hãy lập giả thuyết rồi trả lời:

1. **Hành vi bảo vệ bất biến nào?** Đó là bất biến của một value object, một aggregate, một policy hay toàn bộ use case?
2. **Thay đổi nào khiến hàm phải đổi?** Sửa quy tắc chuẩn hóa địa chỉ, đổi nhà vận chuyển, hay đổi chính sách giảm giá? Những thay đổi có chung owner không?
3. **Hàm đọc và ghi vào đâu?** Đọc dữ liệu của một đối tượng chủ đạo hay cần phối hợp nhiều dependency và side effect?
4. **Ai có thông tin cần thiết mà không phải kéo thêm phụ thuộc?** Chuyển hàm vào `Customer` có khiến `Customer` phải biết `ShippingGateway`, `Campaign` hoặc API thanh toán không?
5. **Hợp đồng bên ngoài có đang ổn định không?** Object có được serialize, lưu ORM, dùng qua API/SDK hoặc là type do thư viện ngoài sở hữu không?
6. **Refactor có giữ nguyên hành vi không?** Điều kiện biên, cách trim/round, thứ tự I/O, exception, mutation, transaction và các caller có giữ được không?

Nếu chỉ đếm “đọc 6 thuộc tính của B, 2 thuộc tính của A” rồi chuyển code, ta bỏ qua phần quan trọng nhất: **ý nghĩa và vòng đời thay đổi của hành vi**.

## 4. Ca xuyên suốt: điều phối vận đơn và chuẩn hóa địa chỉ

Một ứng dụng xuất vận đơn cho đơn đã sẵn sàng giao. Trong ví dụ, hợp đồng đã được xác nhận:

1. Địa chỉ gồm `street`, `ward`, `district`, `city` và `postalCode`; tất cả là chuỗi đã được kiểm tra ở boundary.
2. Dòng địa chỉ chuẩn hóa dùng `trim()` cho từng phần, nối các phần chính bằng dấu phẩy và đặt mã bưu chính trong ngoặc.
3. Workflow **giữ hàng trước**, rồi gửi dòng địa chỉ cho hãng vận chuyển để lấy `labelId`, cuối cùng phát sự kiện `shipment.created`.
4. Hàm trả `labelId` và `destination`; test bảo vệ cả kết quả lẫn thứ tự ba tác dụng phụ.
5. Việc xử lý lỗi nghiệp vụ, rollback, idempotency và transaction ở hệ thống thực cần đặc tả riêng. Ví dụ tập trung vào **vị trí hành vi**, không khẳng định một quy trình gửi hàng production đã an toàn.

### 4.1. Các đối tượng và cổng tích hợp

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

class ShippingAddress {
  constructor(
    readonly street: string,
    readonly ward: string,
    readonly district: string,
    readonly city: string,
    readonly postalCode: string
  ) {}
}

type DispatchOrder = Readonly<{
  id: string;
  address: ShippingAddress;
  lines: readonly OrderLine[];
}>;

type InventoryPort = {
  reserve(orderId: string, lines: readonly OrderLine[]): Promise<void>;
};

type CarrierPort = {
  createLabel(orderId: string, destination: string): Promise<string>;
};

type EventPort = {
  publish(
    eventName: "shipment.created",
    payload: Readonly<{ orderId: string; labelId: string }>
  ): Promise<void>;
};

type DispatchResult = Readonly<{
  labelId: string;
  destination: string;
}>;
```

`ShippingAddress` đang mang dữ liệu địa chỉ. `InventoryPort`, `CarrierPort` và `EventPort` là các hợp đồng thật của **use case gửi hàng**, không phải những thuộc tính vốn có của địa chỉ.

### 4.2. Trước refactoring: một phương thức thực sự “ghen tị” với Address

```ts
class DispatchCoordinator {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly carrier: CarrierPort,
    private readonly events: EventPort
  ) {}

  private formatAddress(order: DispatchOrder): string {
    const a = order.address;
    return a.street.trim()
      + ", " + a.ward.trim()
      + ", " + a.district.trim()
      + ", " + a.city.trim()
      + " (" + a.postalCode.trim() + ")";
  }

  async dispatch(order: DispatchOrder): Promise<DispatchResult> {
    await this.inventory.reserve(order.id, order.lines);
    const destination = this.formatAddress(order);
    const labelId = await this.carrier.createLabel(
      order.id,
      destination
    );
    await this.events.publish("shipment.created", {
      orderId: order.id,
      labelId,
    });
    return { labelId, destination };
  }
}
```

Trong `formatAddress`, **toàn bộ phép tính** dựa vào năm field của `order.address`. Hàm không cần inventory, carrier, event publisher hay state của coordinator. Đây là **ứng viên Feature Envy có cơ sở**, nếu dòng địa chỉ ấy là một biểu diễn chuẩn chung của `ShippingAddress`.

Tuy vậy, `dispatch` còn làm công việc khác: điều phối thứ tự và kết quả của **ba cổng tích hợp**. Chuyển cả `dispatch` vào `ShippingAddress` sẽ khiến đối tượng địa chỉ phải biết giữ hàng, tạo vận đơn và phát sự kiện. Đó là **sai trách nhiệm**, dù `dispatch` nhận `order.address` làm đầu vào cho một bước.

### 4.3. Quyết định vị trí của phép định dạng

Giả định của ví dụ là `formatAddress` tạo **dòng địa chỉ bưu chính chuẩn dùng chung trong domain**, không phải một định dạng riêng của một carrier, một UI locale hay một giao thức bên ngoài.

Do đó, có hai hướng hợp lý:

- **Move Method** vào `ShippingAddress` với tên `canonicalLine()` khi biểu diễn ấy thực sự thuộc **khái niệm địa chỉ**.
- **Move Function** vào module `address-formatting` hoặc adapter `CarrierAddressFormatter` nếu format phụ thuộc quốc gia, địa phương hóa hoặc quy tắc riêng của bên vận chuyển. Không ép các chi tiết presentation/integration vào entity chỉ vì code đọc nhiều thuộc tính entity.

Trong ca xuyên suốt này, ta chọn **Move Method cho dòng địa chỉ chuẩn**, và giữ **orchestration** ở `DispatchCoordinator`.

## 5. Sau refactoring: hành vi địa chỉ ở đúng nơi, workflow vẫn ngoài

### 5.1. Bổ sung hành vi có nghĩa cho `ShippingAddress`

```ts
class ShippingAddress {
  constructor(
    readonly street: string,
    readonly ward: string,
    readonly district: string,
    readonly city: string,
    readonly postalCode: string
  ) {}

  canonicalLine(): string {
    return this.street.trim()
      + ", " + this.ward.trim()
      + ", " + this.district.trim()
      + ", " + this.city.trim()
      + " (" + this.postalCode.trim() + ")";
  }
}
```

Đây là **phiên bản thay thế** của class `ShippingAddress` ở mục 4.1, không phải một class thứ hai đặt cùng tên trong cùng file. Phép ghép chuỗi được giữ nguyên, không tự thay quy tắc mã bưu chính, khoảng trắng nội bộ hoặc thứ tự thành phần. Nếu nhiều định dạng có quy ước khác, có thể chọn hàm/module đúng ranh giới thay vì thêm hàng chục method giao diện vào Address.

### 5.2. Coordinator gọi hành vi của địa chỉ thay vì tự mổ xẻ nó

```ts
class DispatchCoordinator {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly carrier: CarrierPort,
    private readonly events: EventPort
  ) {}

  async dispatch(order: DispatchOrder): Promise<DispatchResult> {
    await this.inventory.reserve(order.id, order.lines);

    const destination = order.address.canonicalLine();
    const labelId = await this.carrier.createLabel(
      order.id,
      destination
    );

    await this.events.publish("shipment.created", {
      orderId: order.id,
      labelId,
    });
    return { labelId, destination };
  }
}
```

Hai thay đổi có thể quan sát:

1. Coordinator không còn biết **cách chuẩn hóa từng field** của địa chỉ; nếu quy tắc canonical của `ShippingAddress` đổi, nơi sở hữu đã rõ.
2. Coordinator vẫn quyết định **thứ tự reserve → createLabel → publish** và chuyển kết quả giữa các cổng. Ta **không chuyển quy trình** vào Address, Inventory hay Carrier.

**Dừng tại đây cũng có thể là lựa chọn tốt.** Một coordinator đọc nhiều đối tượng không tự động cần thêm các tầng `AbstractWorkflowFactory` hoặc `GenericOrchestrator`.

## 6. Kiểm thử để phân biệt “move behavior” với đổi workflow

Trước/sau refactor, cần bảo vệ ít nhất:

- Dòng địa chỉ với đầu vào có khoảng trắng.
- Kết quả `destination`/`labelId` của coordinator.
- **Thứ tự** và số lần gọi ba dependency.
- Phạm vi side effect: không sửa địa chỉ nguồn.
- Hành vi lỗi của cổng tích hợp nếu API có hợp đồng rõ.

### 6.1. Test đơn vị cho đối tượng địa chỉ

```ts
import { expect, it } from "vitest";
import {
  ShippingAddress,
  DispatchCoordinator,
} from "./dispatch";

it("định dạng dòng địa chỉ chuẩn mà không sửa input", () => {
  const address = new ShippingAddress(
    " 12 Tran Phu ",
    " Phuong A ",
    " Quan B ",
    " Da Nang ",
    " 550000 "
  );

  expect(address.canonicalLine()).toBe(
    "12 Tran Phu, Phuong A, Quan B, Da Nang (550000)"
  );
  expect(address.street).toBe(" 12 Tran Phu ");
  expect(address.postalCode).toBe(" 550000 ");
});
```

Test này giả định các class được `export` từ module `dispatch.ts` trong dự án thật. Dòng test không khẳng định một quy tắc địa chỉ chuẩn toàn Việt Nam; nó kiểm thử đúng **hợp đồng đã nêu cho ví dụ**.

### 6.2. Test coordinator bằng fake ports và thứ tự gọi

```ts
it("giữ thứ tự reserve → carrier → event", async () => {
  const calls: string[] = [];
  const destination =
    "12 Tran Phu, Phuong A, Quan B, Da Nang (550000)";

  const inventory: InventoryPort = {
    async reserve(orderId, lines) {
      calls.push("reserve");
      expect(orderId).toBe("ORD-01");
      expect(lines).toEqual([{ sku: "BOOK-01", quantity: 2 }]);
    },
  };
  const carrier: CarrierPort = {
    async createLabel(orderId, addressLine) {
      calls.push("carrier");
      expect(orderId).toBe("ORD-01");
      expect(addressLine).toBe(destination);
      return "LBL-01";
    },
  };
  const events: EventPort = {
    async publish(eventName, payload) {
      calls.push("event");
      expect(eventName).toBe("shipment.created");
      expect(payload).toEqual({
        orderId: "ORD-01",
        labelId: "LBL-01",
      });
    },
  };

  const order: DispatchOrder = {
    id: "ORD-01",
    lines: [{ sku: "BOOK-01", quantity: 2 }],
    address: new ShippingAddress(
      " 12 Tran Phu ", " Phuong A ", " Quan B ",
      " Da Nang ", " 550000 "
    ),
  };

  const result = await new DispatchCoordinator(
    inventory, carrier, events
  ).dispatch(order);

  expect(result).toEqual({
    labelId: "LBL-01",
    destination,
  });
  expect(calls).toEqual(["reserve", "carrier", "event"]);
});
```

Test ở trên dùng các type `InventoryPort`, `CarrierPort`, `EventPort` và `DispatchOrder` từ phần khai báo mục 4; khi chuyển vào file test thực tế, cần export/import chúng đúng chỗ. Kết quả có thể khác nếu code production thêm giao dịch hoặc cơ chế retry; hãy kiểm thử theo **contract hiện hành**, không sao chép test ví dụ một cách máy móc.

### 6.3. Test lỗi: điều gì được giữ, điều gì chưa được đảm bảo?

```ts
it("không phát sự kiện khi carrier tạo nhãn thất bại", async () => {
  const calls: string[] = [];
  const inventory: InventoryPort = {
    async reserve() {
      calls.push("reserve");
    },
  };
  const carrier: CarrierPort = {
    async createLabel() {
      calls.push("carrier");
      throw new Error("Carrier unavailable");
    },
  };
  const events: EventPort = {
    async publish() {
      calls.push("event");
    },
  };
  const order: DispatchOrder = {
    id: "ORD-02",
    lines: [],
    address: new ShippingAddress(
      "Main St", "Ward", "District", "City", "000001"
    ),
  };

  await expect(
    new DispatchCoordinator(inventory, carrier, events)
      .dispatch(order)
  ).rejects.toThrow("Carrier unavailable");
  expect(calls).toEqual(["reserve", "carrier"]);
});
```

Test chứng minh **không publish event** khi `createLabel` lỗi trong workflow minh họa. Nó **không chứng minh đã hoàn tác giữ hàng**: `reserve` có thể đã tạo side effect trước khi carrier lỗi. Nếu nghiệp vụ yêu cầu bù trừ, transaction, outbox hay retry, đó là một bài toán workflow thực và phải được xử lý có đặc tả riêng. **Move Method** không tự tạo rollback an toàn.

## 7. Trường hợp đối lập: chiến lược giá dùng nhiều đối tượng nhưng không “ghen tị”

Giả sử cửa hàng có chính sách phí giao hàng hiện hành:

1. Nếu chiến dịch có `freeShipping = true`, miễn phí.
2. Nếu khách `gold` và tổng tiền hàng từ **300.000đ** trở lên, miễn phí.
3. Với mọi khách, nếu tổng tiền hàng từ **500.000đ** trở lên, miễn phí.
4. Trường hợp còn lại, khu vực `city` thu **25.000đ**, khu vực `remote` thu **45.000đ**.
5. Các dữ liệu tiền và trạng thái đã được validate ở boundary; phép tính chỉ trả phí, không thay đổi các đối tượng đầu vào.

Hàm cần đọc **cart**, **customer**, **address** và **promotion**. Đây là một quy tắc **giao thoa** giữa nhiều đối tượng, không phải bất biến riêng của Cart, Customer hay Address.

### 7.1. Đầu vào của một policy

```ts
type CustomerFacts = Readonly<{
  tier: "standard" | "gold";
}>;

type CartFacts = Readonly<{
  subtotalVnd: number;
}>;

type AddressFacts = Readonly<{
  zone: "city" | "remote";
}>;

type PromotionFacts = Readonly<{
  freeShipping: boolean;
}>;

type ShippingFeeFacts = Readonly<{
  customer: CustomerFacts;
  cart: CartFacts;
  address: AddressFacts;
  promotion: PromotionFacts;
}>;

class DomesticShippingFeePolicy {
  calculate(facts: ShippingFeeFacts): number {
    if (facts.promotion.freeShipping) {
      return 0;
    }
    if (
      facts.customer.tier === "gold"
      && facts.cart.subtotalVnd >= 300_000
    ) {
      return 0;
    }
    if (facts.cart.subtotalVnd >= 500_000) {
      return 0;
    }
    return facts.address.zone === "city" ? 25_000 : 45_000;
  }
}
```

Nhìn cú pháp, `DomesticShippingFeePolicy` đọc `facts.customer.tier`, `facts.cart.subtotalVnd`, `facts.address.zone` và `facts.promotion.freeShipping`. **Không một đối tượng nào trong bốn đối tượng sở hữu toàn bộ quy tắc**.

Nếu chuyển method vào `Customer`, Customer phải biết `cart.subtotalVnd`, địa chỉ giao hàng và chiến dịch — những thứ không nhất thiết thuộc vòng đời khách hàng. Nếu chuyển vào `Address`, địa chỉ phải biết hạng khách và ưu đãi. Cả hai cách đều dễ làm **sai ranh giới trách nhiệm**.

Ở đây, một **policy có tên rõ**, nhận facts đầu vào và trả một số tiền là một vị trí hợp lý. Nếu không cần class/đa chiến lược, hàm thuần `calculateDomesticShippingFeeVnd(facts)` trong module pricing cũng có thể đủ. **Không tự tạo interface hay strategy registry khi chưa có biến thể thực.**

### 7.2. Test bảo vệ ranh giới chính sách

```ts
import { expect, it } from "vitest";
import { DomesticShippingFeePolicy } from "./shipping-policy";

const policy = new DomesticShippingFeePolicy();

it("chiến dịch miễn phí được ưu tiên", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 100_000 },
    address: { zone: "remote" },
    promotion: { freeShipping: true },
  })).toBe(0);
});

it("khách gold tại đúng ngưỡng 300.000đ được miễn phí", () => {
  expect(policy.calculate({
    customer: { tier: "gold" },
    cart: { subtotalVnd: 300_000 },
    address: { zone: "remote" },
    promotion: { freeShipping: false },
  })).toBe(0);
});

it("gold dưới ngưỡng vẫn trả phí khu vực", () => {
  expect(policy.calculate({
    customer: { tier: "gold" },
    cart: { subtotalVnd: 299_999 },
    address: { zone: "remote" },
    promotion: { freeShipping: false },
  })).toBe(45_000);
});

it("khách standard được miễn phí từ 500.000đ", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 500_000 },
    address: { zone: "city" },
    promotion: { freeShipping: false },
  })).toBe(0);
});

it("standard dưới ngưỡng trả phí city", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 499_999 },
    address: { zone: "city" },
    promotion: { freeShipping: false },
  })).toBe(25_000);
});
```

Test giả định class được export từ module `shipping-policy.ts`. Chính sách được đặt ở một vị trí riêng bởi **lý do thay đổi chung của nghiệp vụ giao hàng**, không phải bởi số lần truy cập thuộc tính.

### 7.3. Khi nào Strategy là nhu cầu thật?

Nếu có **nhiều chính sách phí đã được xác nhận**, chẳng hạn `DomesticShippingFeePolicy` và `InternationalShippingFeePolicy`, với cùng một hợp đồng cần lựa chọn theo thị trường, việc đặt interface/strategy có thể có giá trị:

```ts
interface ShippingFeePolicy {
  calculate(facts: ShippingFeeFacts): number;
}

function quoteShipping(
  facts: ShippingFeeFacts,
  policy: ShippingFeePolicy
): number {
  return policy.calculate(facts);
}
```

Đây chỉ là **hợp đồng ví dụ cho những implementation thực sự tương thích về đầu vào/đơn vị**. Với chính sách quốc tế có tiền tệ, thuế, lỗi và input khác, không được ép mọi thứ vào `ShippingFeeFacts` giả định như thể một interface là đủ; cần thiết kế contract dựa trên biến thể thật.

**Một policy đọc nhiều object không phải Feature Envy chỉ vì nhiều dấu chấm.** Hãy hỏi: “Quy tắc này thuộc ai?” và “Nếu di chuyển, coupling có giảm hay tăng?”

## 8. Dịch vụ điều phối: khi phối hợp nhiều đối tượng là nhiệm vụ chính

Một coordinator thường có hành vi như:

```ts
async function fulfillOrder(
  orderId: string,
  orders: OrderRepository,
  stock: InventoryPort,
  shipping: CarrierPort,
  events: EventPort
): Promise<void> {
  const order = await orders.load(orderId);
  order.assertReadyForDispatch();

  await stock.reserve(order.id, order.lines);
  const destination = order.address.canonicalLine();
  const labelId = await shipping.createLabel(order.id, destination);

  await orders.markDispatched(order.id, labelId);
  await events.publish("shipment.created", {
    orderId: order.id, labelId,
  });
}
```

`OrderRepository` và method `order.assertReadyForDispatch()` trong snippet này là **hợp đồng minh họa**, không phải định nghĩa có sẵn ở ví dụ mục 4–6. Đoạn code nêu rõ sự phân chia:

- **Order** bảo vệ bất biến *có thể đưa đi giao hay chưa*.
- **ShippingAddress** cung cấp biểu diễn địa chỉ.
- **Coordinator** quyết định **thứ tự nghiệp vụ** và gọi các port.
- **Repository/Gateway/Event** thực hiện hoặc điều phối I/O tương ứng.

Việc `fulfillOrder` chạm tới nhiều đối tượng là **đặc điểm hợp lệ của use case nhiều bước**. Nó chỉ trở thành nơi đặt hành vi sai nếu coordinator tự tính từng bất biến chuyên biệt bằng cách đào sâu vào state của từng đối tượng.

Ví dụ đáng nghi bên trong coordinator:

```ts
// Ví dụ biểu diễn logic đáng nghi, không dùng trực tiếp trong snippet trên:
if (
  order.status === "paid"
  && !order.cancelled
  && order.items.every(item => item.reservedQuantity >= item.quantity)
) {
  // Cho phép giao.
}
```

Nếu điều kiện này là **bất biến có thể dispatch của Order**, lặp nó ở nhiều coordinator sẽ khiến mỗi nơi tự hiểu state của Order. Một method `order.assertReadyForDispatch()` hoặc `order.canDispatch()` với hợp đồng rõ có thể tốt hơn. Nhưng nếu đây là **quy tắc liên aggregate** phụ thuộc vào thông tin mới nhất của Inventory service, chuyển toàn bộ về Order có thể không đúng; cần chính sách hay workflow thích hợp.

### “Tell, Don't Ask” có giới hạn

Nguyên tắc *Tell, Don't Ask* hữu ích khi một đối tượng **đã sở hữu dữ liệu và bất biến** cần xử lý. Nhưng không nên biến nó thành quy tắc cấm đọc dữ liệu từ object:

- Một report cần đọc nhiều record để tổng hợp.
- Một policy cần các facts từ nhiều domain object.
- Một adapter cần đọc DTO để chuyển sang wire format.
- Một hàm thuần có thể nhận dữ liệu bất biến theo phong cách data-oriented.

Nếu buộc các đối tượng tự làm mọi phép tính liên quan đến chúng, code có thể phát sinh những method không có trách nhiệm rõ, thậm chí tạo phụ thuộc ngược vào tầng application hoặc infrastructure.

## 9. Ranh giới khó: logic trình bày, adapter và dữ liệu của bên thứ ba

Không phải method đọc một object sâu nào cũng nên chuyển vào object đó.

### 9.1. Định dạng theo carrier

Nếu hãng vận chuyển A đòi `street | city | postalCode` còn hãng B đòi JSON với trường `postal_code`, **định dạng đó thuộc hợp đồng tích hợp** hơn là quy tắc chung của địa chỉ. Khi ấy:

```ts
type CarrierAddressPayload = Readonly<{
  address_line: string;
  locality: string;
  postal_code: string;
}>;

function toCarrierPayload(
  address: ShippingAddress
): CarrierAddressPayload {
  return {
    address_line: address.street.trim(),
    locality: address.city.trim(),
    postal_code: address.postalCode.trim(),
  };
}
```

Đoạn trên đọc ba field từ Address, nhưng **chủ sở hữu thay đổi** là API của carrier. Nó có thể nằm trong **adapter của carrier**, không cần đưa `toCarrierPayload()` vào `ShippingAddress`. Nếu carrier đổi schema, Address không nên phải đổi chỉ vì chi tiết transport.

### 9.2. DTO và ORM entity không phải lúc nào cũng cho phép thêm method

Một DTO từ HTTP, protobuf, ORM proxy hoặc package bên thứ ba có thể có **vòng đời, tính bất biến và quy ước serialization riêng**. Chuyển hàm vào type ấy có thể bất khả thi hoặc phá API.

Hướng thay thế:

- Đặt **hàm thuần trong domain module** quản lý ý nghĩa dữ liệu.
- Chuyển DTO thành **value object** có bất biến rõ nếu việc chuyển đổi là một phần thiết kế hợp lý.
- Giữ **adapter/mapper** ở boundary đối với chuyển đổi format.
- Giữ **policy** riêng nếu quy tắc kết hợp nhiều domain object.

Đừng xóa ranh giới package hay bounded context chỉ để làm cho IDE hiển thị ít truy cập field.

### 9.3. Projection và báo cáo

```ts
type ReceiptView = Readonly<{
  orderId: string;
  customerName: string;
  destination: string;
}>;

function toReceiptView(
  order: DispatchOrder,
  customer: Readonly<{ displayName: string }>
): ReceiptView {
  return {
    orderId: order.id,
    customerName: customer.displayName,
    destination: order.address.canonicalLine(),
  };
}
```

`toReceiptView` phải dùng **Order và Customer** vì output là một **projection** từ nhiều nguồn. Không hợp lý khi chuyển toàn bộ vào `Customer` hoặc `Order` chỉ vì có hai nhóm field. Đây là một ranh giới read-model/presenter hợp lệ nếu không lẫn logic bất biến hoặc workflow nghiệp vụ không liên quan.

## 10. Khi nào Move Method giúp, và khi nào gây hại?

### 10.1. Tín hiệu ủng hộ di chuyển

- Phương thức gần như **chỉ đọc/ghi state của một object chủ đạo**.
- Có **một bất biến/thuật toán vốn thuộc owner đó**.
- Hành vi thay đổi cùng quy tắc của object, không phụ thuộc luồng application.
- Cần gọi qua nhiều use case; giữ ở vị trí cũ gây **Duplicate Code** hoặc làm lộ cấu trúc nội bộ của object.
- Di chuyển có thể **giảm dữ liệu phải truyền đi** và bớt coupling, không đưa thêm dependency hạ tầng vào domain.

### 10.2. Tín hiệu cần giữ bên ngoài

- Method phối hợp **nhiều owner độc lập** và quyết định thứ tự.
- Method thực thi **một chính sách liên đối tượng** với owner riêng.
- Method là **adapter** cho giao thức, quốc gia, carrier hoặc framework.
- Method cần repository, network, event, transaction hoặc retry không thuộc vòng đời của object dữ liệu.
- Di chuyển sẽ buộc object nhận **nhiều dependency không liên quan** hoặc tạo vòng import.
- Object là **record/DTO thuần** của một boundary có chủ đích.

### 10.3. Không chỉ có lựa chọn “giữ” hoặc “Move Method”

| Dấu hiệu | Hướng refactoring có thể thử | Lý do |
| --- | --- | --- |
| Hàm chủ yếu đọc field của một value object | **Move Function/Method** đến owner hoặc module gần dữ liệu | Gom bất biến/biểu diễn ổn định ở đúng nơi. |
| Hàm đang điều phối cổng tích hợp và tính toán chi tiết cùng lúc | **Extract Function** cho phần domain thuần; giữ orchestration | Phân biệt tính toán với tác dụng phụ và thứ tự workflow. |
| Quy tắc kết hợp Cart, Customer, Campaign, Address | **Domain Service/Policy Object** | Không có một entity đơn lẻ sở hữu quy tắc. |
| Đã có hai hoặc nhiều thuật toán có hợp đồng thay thế thật | **Strategy/Composition** | Giữ biến thể có owner và test rõ. |
| Phần định dạng phụ thuộc API bên ngoài | **Adapter/Mapper** | Cách biểu diễn phụ thuộc integration, không phụ thuộc core domain. |
| Hàm lặp nhiều phép truy cập sâu vào cấu trúc bên trong một object | **Encapsulate Variable/Move Method**, nếu object là owner | Giảm train wreck và chỗ phá invariant. |
| Một phương thức vừa tính và cập nhật nhiều aggregate | Tách **domain rule** và **application command** có transaction rõ | Không chuyển side effect phân tán vào một entity tùy tiện. |

**Đừng chọn pattern trước khi hiểu lý do thay đổi**. Một hàm thuần đặt đúng module đôi khi tốt hơn cả class Strategy; một orchestrator ngắn có thể tốt hơn framework điều phối chung.

## 11. Đọc dữ liệu khác: đo lường và những giới hạn

Có thể dùng tín hiệu tĩnh để ưu tiên review:

| Tín hiệu | Giúp đặt câu hỏi gì? | Không chứng minh được |
| --- | --- | --- |
| **Số truy cập field nước ngoài** | Có một đối tượng nào bị đào sâu quá mức? | Không cho biết logic thực sự thuộc owner nào. |
| **Số object cung cấp dữ liệu** | Hàm phụ thuộc một nguồn hay nhiều nguồn? | Nhiều nguồn có thể đúng cho policy/orchestrator. |
| **Độ sâu chuỗi truy cập** | `order.customer.address...` có làm lộ cấu trúc nội bộ? | Một DTO theo schema phẳng/sâu đôi khi là hợp đồng cần chuyển đổi. |
| **Số dependency I/O** | Method có đang điều phối cổng tích hợp hay trộn side effect? | Một dependency I/O không tự động làm phương thức sai chỗ. |
| **Những nơi cùng sửa khi một quy tắc đổi** | Có dấu hiệu *Shotgun Surgery* do quy tắc bị rải? | Một commit sửa nhiều file có thể là thay đổi có chủ đích. |
| **Lịch sử bug về invariant** | Có nơi ngoài owner tự tính/ghi sai dữ liệu? | Thiếu bug history không chứng minh code đúng. |
| **Coupling sau khi di chuyển** | Move Method làm giảm hay tăng số phụ thuộc giữa module? | Ít import hơn chưa chắc architecture tốt hơn. |
| **Test hành vi và contract** | Di chuyển có giữ kết quả, lỗi và side effect? | Test xanh không tự chứng minh đúng trách nhiệm. |

Một phép đếm như “nhiều hơn năm lần đọc thuộc tính B” có thể hữu ích để **xếp hạng nơi cần đọc**, nhưng không nên thành luật “vượt ngưỡng là Feature Envy”. Số lần đọc còn có thể tăng khi mapper xử lý schema ngoài hoặc khi policy có nhiều đầu vào hợp lệ.

### Ma trận ownership khi phân tích ca địa chỉ

| Phần hành vi | Dữ liệu chính | Lý do thay đổi | Owner hợp lý |
| --- | --- | --- | --- |
| Chuẩn hóa dòng địa chỉ canonical | `street, ward, district, city, postalCode` | Quy tắc canonical của địa chỉ đổi | `ShippingAddress` hoặc module domain address |
| Lập payload riêng cho carrier | Địa chỉ + schema hãng | Hãng đổi giao thức | Adapter của carrier |
| Giữ hàng, lấy nhãn, phát event | Order, Inventory, Carrier, Events | Workflow dispatch đổi | Coordinator/application service |
| Phí giao hàng theo hội viên và campaign | Cart, Customer, Address, Promotion | Chính sách giao hàng đổi | ShippingFeePolicy/domain service |
| Tạo màn hình receipt | Order, Customer, nhãn địa chỉ | Yêu cầu hiển thị đổi | Presenter/read-model mapper |

**Đây là bảng quyền sở hữu theo yêu cầu giả định**, không phải cách phân lớp bắt buộc cho mọi hệ thống. Trong một ứng dụng data-oriented, “owner hợp lý” có thể là **một module hàm thuần** thay vì một class.

## 12. Quy trình chẩn đoán thay vì chuyển hàm theo cảm giác

```mermaid
flowchart TD
    A["Thấy hàm đọc nhiều dữ liệu của đối tượng khác"] --> B["Ghi mục đích, input/output, side effect"]
    B --> C["Lập bảng read/write và lý do thay đổi"]
    C --> D{"Có một owner dữ liệu/bất biến chủ đạo?"}
    D -- "Có" --> E["Xem Move Function/Method hoặc đóng gói invariant"]
    D -- "Không" --> F{"Là quy tắc liên đối tượng?"}
    F -- "Có" --> G["Giữ/đặt tại Policy hoặc Strategy có tên rõ"]
    F -- "Không" --> H{"Là phối hợp I/O, thứ tự workflow?"}
    H -- "Có" --> I["Giữ Application Service/Coordinator"]
    H -- "Không" --> J["Xem Adapter, Projection, module phù hợp"]
    E --> K["Bổ sung test và refactor từng bước"]
    G --> K
    I --> K
    J --> K
    K --> L{"Giữ hợp đồng, giảm coupling?"}
    L -- "Chưa" --> M["Xem lại owner, phạm vi hoặc hoàn tác"]
    M --> C
    L -- "Có" --> N["Đọc diff, dừng khi đủ"]
```

### Quy trình làm việc có thể áp dụng trong review

1. **Chọn một hàm cụ thể.** Đừng chuyển cả class khi chưa biết method nào đặt sai chỗ.
2. **Mô tả hành vi bằng một câu.** Câu mô tả nên nêu quy tắc, use case hoặc contract mà hàm thực hiện.
3. **Ghi nguồn dữ liệu và các phép ghi.** Field nào của owner nào được đọc, có setter, database, network hay event nào bị gọi?
4. **Xác định những lý do có thể khiến hàm đổi.** Quy tắc địa chỉ, phí giao hàng, API hãng, UI locale, transaction hay trạng thái đơn?
5. **Chọn một giả thuyết owner.** Value object/module nếu là bất biến nội tại; policy nếu là quy tắc liên đối tượng; coordinator nếu là workflow; adapter nếu là chuyển đổi cho boundary.
6. **Kiểm tra dependency sau khi di chuyển.** Có thêm import vòng, domain phụ thuộc hạ tầng, object bị nhét nhiều tham số hay không?
7. **Viết characterization tests trước.** Đầu ra, null/empty/biên, cách làm tròn, mutation, thứ tự I/O, lỗi và các caller chính.
8. **Refactor từng phần nhỏ.** Tách logic thuần ra khỏi orchestration rồi mới Move Method/Function; có thể giữ adapter tương thích nếu có public contract.
9. **So diff và chạy test phù hợp.** Chỉ thay cấu trúc trong PR refactor; nếu phát hiện bug, tạo yêu cầu/test riêng cho thay đổi hành vi.
10. **Đánh giá lại ranh giới và dừng.** Nếu policy đã có owner và coordinator chỉ làm điều phối, không cần tiếp tục “đẩy mọi hành vi vào entity”.

## 13. Những sai lầm thường gặp

**Đếm dấu chấm để quyết định Move Method.** `facts.customer.tier` và `facts.cart.total` có thể là dữ kiện hợp lệ của policy, không phải vi phạm đóng gói.

**Chuyển cả workflow vào object có nhiều field được đọc.** Một địa chỉ không nên sở hữu gọi kho, thanh toán, event hoặc transaction chỉ vì coordinator dùng địa chỉ để gửi hàng.

**Đẩy policy vào một entity bất kỳ.** Quy tắc phụ thuộc nhiều aggregate thường có vòng đời và owner riêng; chuyển vào Customer/Cart có thể làm chúng biết quá nhiều về nhau.

**Để entity biết format của mọi API ngoài.** Nếu Carrier A/B đổi schema, core `ShippingAddress` không nên phải đổi vì chi tiết transport.

**Giữ method đặt sai chỉ vì đang nằm trong một service “tổng hợp”.** Nếu thuật toán chỉ liên quan một value object, để ở coordinator có thể khiến quy tắc bị lặp và làm lộ field.

**Tạo `God Service` hoặc `CommonUtils` khi chưa tìm được owner.** Chuyển mọi thứ sang một utility không làm trách nhiệm rõ hơn; nó chỉ chuyển vị trí coupling.

**Tạo Strategy cho một biến thể chưa tồn tại.** Nếu hiện chỉ có một chính sách và không có ranh giới plugin thật, một hàm thuần có tên rõ có thể tốt hơn nhiều interface.

**Dựa vào tên `get` hoặc `calculate` để đoán không có side effect.** Helper có thể cập nhật object, cache hoặc gọi API; Move Method có thể làm đổi thứ tự tác dụng phụ nếu không đọc code.

**Đổi cách trim, format, round trong lúc Move Method.** Cần bảo toàn kết quả và các trường hợp biên; việc sửa chính sách là mục tiêu khác.

**Bỏ qua bên gọi ngoài repository.** Đổi public API, class shape, serialization hoặc method của DTO có thể gây lỗi tương thích dù unit tests nội bộ xanh.

**Nhầm mọi domain logic với logic phải nằm trong entity.** Một chính sách nhiều đầu vào, phép tổng hợp báo cáo hoặc projection có thể thuộc module/service độc lập.

**Chỉ xem test giá trị cuối, không xem side effect.** Một coordinator có thể trả đúng `labelId` nhưng đã đổi thứ tự reserve/publish, tạo sự kiện khi carrier lỗi hoặc xử lý retry sai.

## 14. Bài tập thực hành: thư điện tử và chính sách ưu đãi

Một hệ thống có hai phương thức trong cùng `OrderApplicationService`:

```ts
type Contact = Readonly<{
  firstName: string;
  lastName: string;
  email: string;
}>;

type Customer = Readonly<{
  id: string;
  contact: Contact;
  tier: "standard" | "gold";
}>;

type Cart = Readonly<{
  subtotalVnd: number;
}>;

type Campaign = Readonly<{
  discountPercent: number;
}>;

type MailerPort = {
  send(to: string, subject: string, body: string): Promise<void>;
};

class OrderApplicationService {
  constructor(private readonly mailer: MailerPort) {}

  formatRecipient(customer: Customer): string {
    const contact = customer.contact;
    return contact.lastName.trim() + " "
      + contact.firstName.trim()
      + " <" + contact.email.trim() + ">";
  }

  calculateCampaignDiscountVnd(
    cart: Cart,
    customer: Customer,
    campaign: Campaign
  ): number {
    const applicable = customer.tier === "gold"
      ? campaign.discountPercent
      : Math.floor(campaign.discountPercent / 2);
    return Math.floor(cart.subtotalVnd * applicable / 100);
  }

  async sendReceipt(
    customer: Customer,
    orderId: string,
    totalVnd: number
  ): Promise<void> {
    const recipient = this.formatRecipient(customer);
    await this.mailer.send(
      customer.contact.email,
      "Receipt " + orderId,
      recipient + ": " + totalVnd + " VND"
    );
  }
}
```

**Giả định hợp đồng:**

- `formatRecipient` tạo một chuỗi tên/hòm thư theo quy ước nội bộ đã xác nhận; chỉ trim trường, không thay đổi `Contact`.
- Chiết khấu dùng tỷ lệ từ campaign; khách `gold` hưởng toàn bộ tỷ lệ, khách `standard` hưởng **một nửa tỷ lệ được làm tròn xuống**, rồi tiền giảm được làm tròn xuống theo VND.
- `sendReceipt` điều phối việc gửi một thư, với subject, body và địa chỉ người nhận như ví dụ. Các kiểm tra email hợp lệ, bảo mật, retry và idempotency thuộc contract production riêng.

### Câu hỏi

1. Trong ba method, method nào là **ứng viên Feature Envy rõ nhất**? Nó đọc và xử lý dữ liệu chủ đạo của đối tượng nào?
2. Nên chuyển `formatRecipient` vào `Contact`, vào module formatter, hay giữ ở application service? Điều kiện ngữ cảnh nào thay đổi quyết định?
3. `calculateCampaignDiscountVnd` dùng dữ liệu của ba đối tượng. Tại sao chuyển nó vào `Customer` hoặc `Cart` chưa chắc là đúng?
4. `sendReceipt` đọc Contact và gọi Mailer. Tại sao không nên chuyển toàn bộ việc gửi thư vào `Contact`?
5. Nếu gọi `calculateCampaignDiscountVnd` với `subtotalVnd = 199_999`, `campaign.discountPercent = 9`, hạng `gold` và `standard`, kết quả giảm giá là bao nhiêu?
6. Viết một test xác nhận `sendReceipt` vẫn gửi đúng email và body sau khi tách formatter, đồng thời không thay đổi Contact.
7. Nếu đối tác email yêu cầu định dạng người nhận riêng, owner của formatter thay đổi ra sao?

### Hướng giải tham khảo

**Câu 1–2:** `formatRecipient` là ứng viên mạnh vì nó lấy `customer.contact` rồi chỉ đọc `lastName`, `firstName` và `email` để tạo một biểu diễn. Nếu biểu diễn là **quy tắc ổn định của Contact** dùng chung trong domain, có thể đặt:

```ts
class ContactInfo {
  constructor(
    readonly firstName: string,
    readonly lastName: string,
    readonly email: string
  ) {}

  displayRecipient(): string {
    return this.lastName.trim() + " "
      + this.firstName.trim()
      + " <" + this.email.trim() + ">";
  }
}
```

Nếu Contact là DTO từ API hoặc format chỉ phục vụ một mail provider, giữ một **hàm thuần trong module presentation/adapter** có thể đúng hơn. Việc chuyển từ object dữ liệu thuần sang class cũng có thể đổi serialization và API; không nên xem đây là refactoring miễn phí. Có thể dùng hàm thuần:

```ts
function formatRecipient(contact: Contact): string {
  return contact.lastName.trim() + " "
    + contact.firstName.trim()
    + " <" + contact.email.trim() + ">";
}
```

Với cách này, application service gọi `formatRecipient(customer.contact)`. Nếu DTO giữ nguyên và hàm được đặt trong module **Contact/recipient formatting** có owner rõ, ta vẫn đạt mục tiêu tách trách nhiệm mà không thêm method vào DTO.

**Câu 3:** Chiết khấu là **chính sách giữa Customer, Campaign và Cart**. Nếu chuyển vào Customer, Customer sẽ biết giá trị giỏ và tỷ lệ của campaign; nếu vào Cart, Cart phải biết hạng khách và campaign. Một `CampaignDiscountPolicy` hoặc hàm thuần `calculateCampaignDiscountVnd(facts)` ở module pricing có owner rõ là lựa chọn hợp lý.

**Câu 4:** `sendReceipt` là **orchestration**: xác định người nhận, xây message và gọi Mailer. `Contact` không có trách nhiệm gửi thư, giữ retry hay quản lý lỗi I/O.

**Câu 5:** Với khách `gold`, rate **9%**, giảm `floor(199.999 × 9 / 100) = floor(17.999,91) = 17.999đ`. Với `standard`, rate `floor(9/2) = 4%`, giảm `floor(199.999 × 4 / 100) = floor(7.999,96) = 7.999đ`. Không được tính `4,5%` cho standard vì hợp đồng đã làm tròn **tỷ lệ** trước khi tính tiền giảm.

**Câu 6:** Test với fake mailer sau khi phương thức dùng hàm formatter tách ra (giả định API `sendReceipt` vẫn như cũ):

```ts
import { expect, it } from "vitest";
import { OrderApplicationService } from "./order-application";

it("giữ nội dung thư và không sửa Contact", async () => {
  const sent: Array<{
    to: string;
    subject: string;
    body: string;
  }> = [];
  const mailer: MailerPort = {
    async send(to, subject, body) {
      sent.push({ to, subject, body });
    },
  };
  const customer: Customer = {
    id: "C-01",
    tier: "gold",
    contact: {
      firstName: " An ",
      lastName: " Nguyen ",
      email: " an@example.test ",
    },
  };
  const beforeContact = { ...customer.contact };

  await new OrderApplicationService(mailer)
    .sendReceipt(customer, "ORD-01", 125_000);

  expect(sent).toEqual([{
    to: " an@example.test ",
    subject: "Receipt ORD-01",
    body: "Nguyen An <an@example.test>: 125000 VND",
  }]);
  expect(customer.contact).toEqual(beforeContact);
});
```

Ở ví dụ, `to` của `mailer.send` vẫn nhận **email gốc có khoảng trắng** vì đó là cách `sendReceipt` ban đầu truyền dữ liệu. Nếu contract production yêu cầu chuẩn hóa email người nhận trước khi gửi, phải thêm một bước xử lý có test riêng; **không tự sửa side effect trong lần Move Function**. Test minh họa cố ý bảo vệ đúng hành vi hiện hữu để người học nhận ra sự khác biệt.

**Câu 7:** Nếu format bị chi phối bởi API hãng gửi thư, chủ sở hữu là **adapter của nhà cung cấp** hoặc formatter chuyên biệt; không nên đưa chi tiết ấy vào Contact chỉ vì cần đọc tên và email.

## 15. Checklist khi review một hàm “đọc quá nhiều đối tượng”

1. **Hàm đang làm gì?** Tính một bất biến, thi hành một chính sách, điều phối use case hay chuyển đổi dữ liệu?
2. **Có một owner dữ liệu chủ đạo không?** Hay kết quả cần kết hợp nhiều nguồn độc lập?
3. **Lý do thay đổi thuộc ai?** Address, Customer, Campaign, một carrier, UI hay workflow?
4. **Các phép đọc có gây lộ cấu trúc/bất biến không?** Hàm khác có đang tự kiểm tra state mà owner phải bảo vệ?
5. **Có I/O và side effect nào?** Thứ tự, retry, transaction, rollback và event thuộc lớp nào?
6. **Hàm có phải một policy liên đối tượng?** Nếu có, một domain service/hàm thuần có thể đúng hơn Move Method vào entity.
7. **Hàm có phải application coordinator?** Nếu có, đọc nhiều dependency có phục vụ một use case với thứ tự rõ không?
8. **Đối tượng được đọc là domain object hay DTO/ORM/external type?** Có vấn đề serialization hoặc ownership nếu thêm method?
9. **Có ranh giới adapter/presentation cần giữ không?** Format riêng của API ngoài không nên làm bẩn core domain.
10. **Move Method sẽ làm dependency tốt hơn hay xấu đi?** Có import vòng, pass-through nhiều tham số hay làm entity biết infrastructure?
11. **Test có bảo vệ cả kết quả và tác dụng phụ không?** Công thức, định dạng, biên, thứ tự gọi, lỗi và trạng thái nguồn.
12. **Đã tách thay đổi nghiệp vụ khỏi refactoring chưa?** Đổi fee, validation hoặc timing phải được đặc tả riêng.
13. **Có đang tổng quát hóa quá sớm không?** Strategy registry, factory hay interface mới có consumer thật và contract rõ chưa?
14. **Có đo chi phí thay đổi thực tế không?** Lịch sử bug, số nơi lặp quy tắc, chỗ phải sửa cùng lúc và mức coupling sau di chuyển.
15. **Điểm dừng đã rõ chưa?** Khi hành vi nội tại đã nằm đúng owner và coordinator/policy rõ nghĩa, không tiếp tục chuyển chỉ để giảm dấu chấm.

**Kết luận:** *Feature Envy* không phải “hàm đọc nhiều thuộc tính của nơi khác” theo nghĩa đếm ký tự. Nó là **tín hiệu hành vi có thể nằm xa nơi sở hữu bất biến hoặc tri thức của nó**. Một **dịch vụ điều phối** cần đọc nhiều đối tượng để quản lý thứ tự và side effect; một **chiến lược** cần dữ liệu từ nhiều đối tượng để áp dụng một chính sách liên đối tượng. Hãy quyết định dựa trên **ý nghĩa, owner, lý do thay đổi, dependency và hợp đồng quan sát được**, rồi chỉ Move Function/Method ở phần thật sự thuộc nơi mới. Refactoring tốt làm ranh giới rõ hơn mà **không biến Address thành workflow hay Customer thành engine định giá**.
