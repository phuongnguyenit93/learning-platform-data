# Nhận diện chu trình trực tiếp và chu trình qua nhiều thành phần

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Hướng phụ thuộc**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, sử dụng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào cách đọc đồ thị phụ thuộc để phát hiện chu trình trực tiếp và chu trình hình thành qua nhiều thành phần, hiểu hệ quả của chúng và lựa chọn cách phá chu trình phù hợp.

## 1. Phụ thuộc có hướng và chu trình

Một thành phần phụ thuộc vào thành phần khác khi nó cần thành phần đó để biên dịch, khởi tạo, gọi hành vi, truy cập dữ liệu hoặc hoàn thành trách nhiệm. Ta có thể mô hình hóa quan hệ này bằng một đồ thị có hướng:

- Mỗi **đỉnh (node)** đại diện cho một module, package, lớp, service hoặc thành phần kiến trúc.
- Mỗi **cạnh (edge)** biểu diễn một quan hệ phụ thuộc có hướng.
- Nếu `A` phụ thuộc vào `B`, ta vẽ cạnh `A → B`.

Một chu trình (dependency cycle) xuất hiện khi đi theo các cạnh có hướng từ một thành phần và cuối cùng quay lại chính thành phần đó. Nói cách khác, thành phần A phụ thuộc trực tiếp hoặc gián tiếp vào một thành phần nằm trong chuỗi mà chính A cần để hoạt động.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> A
```

Trong đồ thị trên, A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A. Không có một điểm bắt đầu độc lập theo hướng phụ thuộc: mỗi module đều cần một phần còn lại của chu trình.

Chu trình không chỉ là vấn đề của `import`. Nó có thể xuất hiện ở nhiều mức: module/package, lớp, service, schema, database, message contract hoặc quan hệ triển khai. Khi phân tích, cần xác định rõ loại cạnh đang xét để tránh trộn lẫn phụ thuộc mã nguồn với quan hệ gọi runtime.

## 2. Chu trình trực tiếp là gì?

Chu trình trực tiếp (direct cycle) là trường hợp hai thành phần phụ thuộc lẫn nhau, tạo thành vòng khép kín chỉ với hai đỉnh:

```mermaid
flowchart LR
    A[Order Module] --> B[Customer Module]
    B --> A
```

Ví dụ, module `orders` import `Customer` từ module `customers` để hiển thị thông tin người mua. Đồng thời, module `customers` import `Order` từ `orders` để tính số đơn hàng của khách. Hai module cần nhau ở mức mã nguồn.

```ts
// orders/order.ts
import type { Customer } from "../customers/customer";

export class Order {
  constructor(readonly customer: Customer) {}
}
```

```ts
// customers/customer.ts
import type { Order } from "../orders/order";

export class Customer {
  constructor(readonly orders: Order[]) {}

  orderCount(): number {
    return this.orders.length;
  }
}
```

Trong ví dụ này, mỗi module cần kiểu của module kia. Đây là chu trình phụ thuộc mã nguồn/biên dịch; `import type` được TypeScript xóa khỏi JavaScript đầu ra nên riêng hai dòng này không tạo lời gọi import runtime. Khi một kiểu thay đổi, cả hai phía vẫn có thể phải cập nhật hoặc biên dịch lại. Việc kiểm thử một module độc lập cũng khó hơn vì cần tạo hoặc giả lập đối tượng thuộc module còn lại.

Chu trình trực tiếp thường dễ nhận ra khi xem hai file import lẫn nhau, hai package khai báo dependency qua lại hoặc hai service có lời gọi đồng bộ hai chiều. Tuy nhiên, một chu trình có thể bị che khuất qua barrel file, alias, dependency injection registration hoặc một abstraction được đặt sai module.

## 3. Chu trình qua nhiều thành phần là gì?

Chu trình gián tiếp (indirect cycle) hình thành khi một chuỗi gồm từ ba thành phần trở lên quay lại thành phần ban đầu. Không phải cặp nào trong chu trình cũng phụ thuộc trực tiếp lẫn nhau.

```mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    B --> C[Promotions]
    C --> D[Customer Profile]
    D --> A
```

Trong ví dụ, `Checkout` phụ thuộc `Pricing`; `Pricing` phụ thuộc `Promotions`; `Promotions` phụ thuộc `Customer Profile`; và `Customer Profile` lại phụ thuộc `Checkout`. Khi nhìn riêng từng cặp module, không nhất thiết thấy hai module import nhau. Chu trình chỉ xuất hiện khi lần theo toàn bộ đường đi.

Ví dụ mã nguồn đơn giản. Kiểu `CheckoutInput` được khai báo trong module `checkout`; các snippet bên dưới là những file riêng trong cùng codebase:

```ts
// checkout/checkout-types.ts
export type CheckoutInput = {
  customerId: string;
  subtotal: number;
};
```

```ts
// checkout/checkout-service.ts
import type { CheckoutInput } from "./checkout-types";
import { quotePrice } from "../pricing/pricing-service";

export function startCheckout(input: CheckoutInput) {
  return quotePrice(input);
}
```

```ts
// pricing/pricing-service.ts
import { calculatePromotion } from "../promotions/promotion-service";

export function quotePrice(input: { customerId: string; subtotal: number }) {
  return calculatePromotion(input);
}
```

```ts
// promotions/promotion-service.ts
import { isEligibleForCheckout } from "../customers/customer-profile";

export function calculatePromotion(input: { customerId: string; subtotal: number }): number {
  return isEligibleForCheckout(input) ? input.subtotal * 0.1 : 0;
}
```

```ts
// customers/customer-profile.ts
import type { CheckoutInput } from "../checkout/checkout-types";

export function isEligibleForCheckout(input: CheckoutInput): boolean {
  // Ví dụ đơn giản: module customer nhận kiểu do checkout sở hữu.
  return input.customerId.length > 0;
}
```

Đường phụ thuộc là `checkout → pricing → promotions → customers → checkout`. Ở đây, `customers` chỉ import kiểu `CheckoutInput`, nhưng type-only import vẫn là phụ thuộc mã nguồn/biên dịch. Nó thường không tạo import runtime sau khi biên dịch TypeScript, song vẫn khiến module customer biết về kiểu do checkout sở hữu. Trong thực tế, chu trình có thể dài hơn và đi qua nhiều lớp trung gian; một module chỉ cần phụ thuộc vào một kiểu dữ liệu hoặc callback từ module tiếp theo cũng đủ tạo đường quay về điểm xuất phát.

## 4. Phân biệt chu trình mã nguồn và chu trình cộng tác runtime

Không phải mọi chu trình đều có cùng ý nghĩa. Cần phân biệt ít nhất hai loại quan hệ:

| Loại quan hệ | Ví dụ | Câu hỏi cần đặt ra |
| --- | --- | --- |
| Phụ thuộc mã nguồn/biên dịch | Package A import type từ B; B import class từ A | Build graph có chu trình không? Các module có thể biên dịch độc lập không? |
| Phụ thuộc khởi tạo | Service A cần B trong constructor; B lại cần A | DI container có thể tạo object graph không? Có thể xảy ra vòng lặp khởi tạo không? |
| Gọi hành vi runtime | A gọi B, B gọi lại A trong một luồng nghiệp vụ | Có thể lặp vô hạn, gọi lồng sâu hoặc khó kiểm soát transaction không? |
| Phụ thuộc dữ liệu/hợp đồng | Schema A tham chiếu schema B và B tham chiếu A | Có thể version, validate và triển khai các hợp đồng độc lập không? |
| Phụ thuộc triển khai | Service A cần service B sẵn sàng; B lại cần A để khởi động | Thứ tự triển khai và phục hồi có bị khóa vòng không? |

Một hệ thống có thể có tương tác runtime hai chiều hợp lệ mà không có chu trình import mã nguồn. Ví dụ, hai service trao đổi request và response qua một giao thức công khai có thể là thiết kế có chủ đích. Ngược lại, hai package có thể import lẫn nhau dù không gọi nhau ở runtime, nhưng build graph và khả năng tái sử dụng vẫn bị ràng buộc.

Vì vậy, khi phát hiện một chu trình, hãy ghi rõ đó là chu trình ở lớp nào. Không nên kết luận mọi tương tác hai chiều đều phải loại bỏ; cần đánh giá xem chu trình có làm đảo ngược hướng phụ thuộc, phá vỡ quyền sở hữu hoặc khiến thay đổi lan rộng hay không.

## 5. Vì sao chu trình làm thiết kế khó bảo trì?

Chu trình làm giảm khả năng thay đổi độc lập vì các thành phần trong vòng phụ thuộc tạo thành một cụm gắn kết về mặt kỹ thuật, dù trách nhiệm nghiệp vụ có thể khác nhau.

### 5.1. Khó hiểu và khó định vị trách nhiệm

Khi A cần B, B cần C và C cần A, người đọc phải hiểu cả vòng để biết một hành vi bắt đầu từ đâu, dữ liệu được quyết định ở đâu và module nào thực sự sở hữu quy tắc. Trách nhiệm có thể bị phân tán qua nhiều module.

### 5.2. Khó kiểm thử độc lập

Muốn kiểm thử A có thể phải khởi tạo B và C. Nếu các constructor cũng phụ thuộc vòng tròn, test cần mock hoặc container phức tạp. Một thay đổi nội bộ ở C có thể làm test của A thất bại dù API A không đổi.

### 5.3. Khó biên dịch, đóng gói và tái sử dụng

Chu trình giữa package có thể khiến build tool không xác định được thứ tự biên dịch hoặc buộc phải build cả cụm. Một package khó được tái sử dụng riêng vì phải kéo theo các package quay lại phụ thuộc nó.

### 5.4. Dễ tạo vòng lặp khởi tạo

Nếu A cần B ngay khi khởi tạo và B cần A để hoàn tất constructor, hệ thống có thể tạo object chưa hoàn chỉnh, ném lỗi hoặc phụ thuộc vào hành vi đặc thù của framework. Một số DI container phát hiện và báo lỗi circular dependency; một số cơ chế lazy provider có thể trì hoãn lỗi đến lúc sử dụng.

### 5.5. Tăng tác động dây chuyền khi thay đổi

Một thay đổi ở module nằm trong chu trình có thể buộc các module khác điều chỉnh kiểu, API hoặc cách khởi tạo. Cụm phụ thuộc trở thành một đơn vị thay đổi khó tách, làm giảm lợi ích của encapsulation và hợp đồng rõ ràng.

## 6. Cách đọc đồ thị để phát hiện chu trình

Để nhận diện chu trình, cần lần theo cạnh theo cùng một quy ước. Nếu `A → B` nghĩa là A phụ thuộc B, hãy luôn giữ chiều này trong sơ đồ và báo cáo. Đừng trộn với quy ước “B được A gọi” nếu không ghi chú, vì chiều cạnh đảo ngược có thể làm sai kết luận.

Một cách thủ công hữu ích:

1. Chọn một module hoặc thành phần làm điểm bắt đầu.
2. Liệt kê các module mà nó import, gọi, khởi tạo hoặc đọc dữ liệu.
3. Lần tiếp các phụ thuộc của từng module.
4. Đánh dấu những đỉnh đã đi qua.
5. Nếu một đường đi quay lại đỉnh đang xét, ghi nhận chu trình và đường dẫn cụ thể.
6. Lặp lại từ các module khác để không bỏ sót chu trình nằm trong cụm khác.

Ví dụ, với các cạnh `A → B`, `B → C`, `C → D`, `D → B`, ta có chu trình `B → C → D → B`. A đi vào cụm chu trình nhưng không nằm trong chu trình đó. Phân biệt này quan trọng: thành phần nằm ngoài chu trình có thể chỉ cần thay đổi cách sử dụng cụm, trong khi các đỉnh trong chu trình cần xử lý hướng phụ thuộc.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> D[Module D]
    D --> B
```

Trong đồ thị này, chu trình là B–C–D–B. A phụ thuộc vào chu trình nhưng không có đường quay từ B, C hoặc D trở lại A.

## 7. Phát hiện bằng công cụ và mã nguồn

Với hệ thống có nhiều package, không nên chỉ dựa vào review thủ công. Có thể kết hợp các nguồn sau:

- **Import graph:** công cụ phân tích import/require, static dependency hoặc module graph.
- **Build graph:** Gradle, Maven, Nx, Bazel hoặc công cụ build có thể hiển thị dependency giữa project/package.
- **Architecture test:** quy tắc kiểm tra module nào được phép phụ thuộc module nào.
- **DI container diagnostics:** log hoặc lỗi khởi tạo cho biết chuỗi dependency bị vòng.
- **Code search:** tìm import hai chiều, service locator, constructor injection và tham chiếu kiểu xuyên module.
- **Runtime trace:** theo dõi chuỗi gọi qua service để phát hiện vòng gọi hoặc phụ thuộc triển khai.

Một số lệnh khảo sát đơn giản trong repository:

```bash
# Tìm các import từ một module cụ thể
rg "from ['\"]\.\./(orders|customers)" src

# Tìm nơi khai báo package dependency
rg '"(dependencies|devDependencies)"|project\(' -g 'package.json' -g '*.gradle' -g 'pom.xml'

# Xem các tham chiếu trong một thư mục
rg "Order|Customer|Checkout" src
```

Lệnh tìm kiếm chỉ giúp thu thập manh mối. Nó không thay thế đồ thị phụ thuộc được phân tích bởi công cụ hiểu cú pháp, vì alias, barrel export, dynamic import, generated code và dependency injection có thể làm quan hệ thật khác với kết quả tìm chuỗi.

### 7.1. Dùng đồ thị phụ thuộc và SCC

Trong đồ thị có hướng, một **strongly connected component (SCC)** là tập đỉnh mà mỗi đỉnh đều có thể đi đến mọi đỉnh khác trong tập. Một SCC có từ hai đỉnh trở lên cho biết có chu trình; một đỉnh đơn cũng có chu trình nếu có self-loop.

Các thuật toán như Tarjan hoặc Kosaraju tìm SCC với độ phức tạp tuyến tính theo tổng số đỉnh và cạnh. Với repository lớn, công cụ phân tích có thể nhóm các module thuộc cùng SCC để ưu tiên xử lý. Sau đó, cần xem từng đường đi cụ thể để hiểu nguyên nhân và chọn cách phá vòng.

Không phải mọi chu trình đều có mức độ nghiêm trọng như nhau. Một self-import hoặc vòng giữa hai package nền tảng có thể cản trở build và tái sử dụng; một chu trình runtime có điều kiện có thể chỉ xảy ra trong một luồng nghiệp vụ. Hãy đánh giá tác động thay đổi, khả năng kiểm thử, khởi tạo và vận hành.

## 8. Chu trình qua kiểu dữ liệu và barrel export

Một chu trình có thể hình thành chỉ vì hai module cần kiểu dữ liệu của nhau. Ví dụ, `Order` chứa `CustomerId`, còn `Customer` lại import `Order` để khai báo danh sách đơn hàng. Nếu hai module cần các kiểu cụ thể của nhau, có thể cần xem lại quyền sở hữu kiểu và mô hình dữ liệu.

Đôi khi, chu trình bị che khuất bởi barrel file:

```ts
// orders/index.ts
export * from "./order";
export * from "./order-service";
```

```ts
// customers/customer.ts
import { Order } from "../orders";
```

```ts
// orders/order.ts
import { Customer } from "../customers";
```

Barrel export làm đường import ngắn hơn nhưng có thể khiến module vô tình import lại một package entry point đang export chính module đó. Cần xem dependency graph sau khi resolve barrel, không chỉ nhìn đường dẫn import bề mặt.

Một số ngôn ngữ hoặc runtime xử lý circular import theo cơ chế live binding, lazy resolution hoặc khởi tạo một phần. Điều đó không làm chu trình trở nên vô hại. Việc đọc một export trước khi module khởi tạo xong có thể gây lỗi runtime hoặc nhận giá trị chưa sẵn sàng. Hành vi cụ thể phụ thuộc ngôn ngữ, module system và bundler; không nên dựa vào chi tiết đó như một giải pháp kiến trúc.

## 9. Phá chu trình bằng cách xác định đúng chủ sở hữu

Trước khi sửa import, hãy hỏi: vì sao A cần B và vì sao B cần A? Có thể hai module đang sở hữu cùng một khái niệm, hoặc một module đang biết quá nhiều về nội bộ của module khác.

Một số hướng xử lý:

### 9.1. Đưa abstraction về phía cần sử dụng

Nếu module cấp cao cần một khả năng từ module khác, hãy định nghĩa port/interface theo nhu cầu của bên sử dụng. Implementation ở tầng chi tiết phụ thuộc vào abstraction đó. Đây là cách áp dụng Dependency Inversion Principle.

Ví dụ, thay vì `Pricing` import trực tiếp `CustomerProfile` để đọc cấu trúc membership, `Pricing` có thể định nghĩa `DiscountEligibility`:

```ts
// pricing/discount-eligibility.ts
export interface DiscountEligibility {
  discountRateFor(customerId: string): Promise<number>;
}
```

```ts
// pricing/pricing-service.ts
import type { DiscountEligibility } from "./discount-eligibility";

export class PricingService {
  constructor(private readonly eligibility: DiscountEligibility) {}

  async quote(customerId: string, subtotal: number): Promise<number> {
    const rate = await this.eligibility.discountRateFor(customerId);
    return subtotal * (1 - rate);
  }
}
```

Một adapter ở tầng ứng dụng hoặc hạ tầng hiện thực interface bằng cách gọi module customer. `Pricing` chỉ biết hợp đồng mà nó cần, không phụ thuộc trực tiếp cấu trúc của `CustomerProfile`.

### 9.2. Tách kiểu dùng chung thành hợp đồng ổn định

Nếu hai module chỉ cần một kiểu dữ liệu nhỏ, có thể đặt kiểu đó trong một module hợp đồng trung lập, có trách nhiệm rõ ràng. Ví dụ `CustomerId` hoặc `Money` có thể là value object thuộc một kernel chung nếu thực sự có ngữ nghĩa ổn định và được nhiều module sử dụng.

Không nên tạo package `common` rồi chuyển mọi thứ vào đó. Nếu package mới phụ thuộc ngược vào các module cũ hoặc chứa logic nghiệp vụ của nhiều lĩnh vực, chu trình chỉ bị chuyển vị trí và tạo thêm điểm phụ thuộc.

### 9.3. Dùng event để tách phụ thuộc hai chiều

Nếu B chỉ cần biết một việc đã xảy ra trong A, A có thể phát event theo hợp đồng; B đăng ký xử lý event mà không cần A import B. Ví dụ, `Orders` phát `OrderPlaced`; `Notifications` và `Inventory` tiêu thụ event.

Event phù hợp khi bên nhận phản ứng với một sự kiện nghiệp vụ và không cần kết quả đồng bộ ngay trong cùng lời gọi. Nếu caller cần quyết định dựa trên kết quả ngay lập tức, hãy dùng một port/request-response phù hợp thay vì biến mọi tương tác thành event.

### 9.4. Đưa điều phối về application layer

Đôi khi A và B gọi lẫn nhau vì cả hai đang điều phối một use case lớn. Có thể tạo một application service làm nơi điều phối, trong khi A và B chỉ thực hiện trách nhiệm riêng qua hợp đồng. Application service biết các cộng tác viên cấp cao; các module nghiệp vụ không cần import lẫn nhau.

## 10. Ví dụ phá chu trình trực tiếp giữa Order và Customer

Giả sử `Order` cần biết thông tin giao hàng của khách, còn `Customer` cần danh sách đơn hàng để tính tổng chi tiêu. Cấu trúc ban đầu có thể dẫn đến hai module import lẫn nhau.

Một cách thiết kế là xác định rõ quyền sở hữu:

- Module `customers` sở hữu hồ sơ và địa chỉ khách hàng.
- Module `orders` sở hữu đơn hàng và trạng thái đơn hàng.
- Application layer điều phối use case cần cả hai thông tin.
- Hai module trao đổi qua ID và hợp đồng đọc phù hợp, thay vì giữ object graph của nhau.

```ts
// customers/customer-query.ts
export interface CustomerAddressQuery {
  primaryAddressFor(customerId: string): Promise<AddressSnapshot>;
}
```

```ts
// orders/order-application-service.ts
export class OrderApplicationService {
  constructor(
    private readonly addresses: CustomerAddressQuery,
    private readonly orders: OrderRepository,
  ) {}

  async create(command: CreateOrderCommand): Promise<Order> {
    const address = await this.addresses.primaryAddressFor(command.customerId);
    const order = Order.create(command, address);
    await this.orders.save(order);
    return order;
  }
}
```

Trong ví dụ này, application service điều phối việc đọc địa chỉ và tạo đơn. `Order` không cần import `Customer`; module customer không cần import `Order` chỉ để cung cấp địa chỉ. Nếu nghiệp vụ tổng chi tiêu cần dữ liệu đơn hàng, customer module có thể nhận read model hoặc truy vấn qua một hợp đồng do application/reporting layer quản lý, tùy ranh giới dữ liệu được chọn.

Điểm quan trọng là không đưa toàn bộ object `Customer` vào `Order` nếu đơn hàng chỉ cần một snapshot địa chỉ tại thời điểm đặt. Snapshot làm rõ rằng địa chỉ đơn hàng là dữ liệu lịch sử và không tự thay đổi khi hồ sơ khách hàng được cập nhật.

## 11. Chu trình qua nhiều service ở mức kiến trúc

Chu trình không chỉ xuất hiện trong package. Một hệ thống có thể có service A gọi B, B gọi C và C gọi lại A. Ví dụ:

```mermaid
flowchart LR
    A[Order Service] --> B[Payment Service]
    B --> C[Risk Service]
    C --> A
```

Nếu `Order Service` gọi `Payment`, `Payment` gọi `Risk`, còn `Risk` gọi lại `Order` để cập nhật trạng thái hoặc yêu cầu thêm dữ liệu, một luồng xử lý có thể phụ thuộc vào cả ba dịch vụ. Khi một service ngừng hoạt động, chuỗi gọi có thể thất bại hoặc tạo vòng retry.

Các rủi ro ở mức service gồm:

- Chuỗi gọi đồng bộ dài, độ trễ cộng dồn và timeout lan truyền.
- Retry ở nhiều tầng tạo tải khuếch đại hoặc vòng lặp.
- Khó xác định service nào sở hữu trạng thái cuối cùng.
- Transaction phân tán hoặc cập nhật nhiều nơi có thể để lại trạng thái dở dang.
- Triển khai và phục hồi khó vì các service cần nhau để khởi động hoặc xử lý.

Một hướng xử lý là để `Order` điều phối trạng thái của quy trình bằng một workflow/saga có trạng thái rõ, hoặc để một orchestrator chuyên trách phối hợp các bước. Service rủi ro có thể trả kết quả đánh giá qua hợp đồng; không cần gọi ngược service đơn hàng để điều khiển luồng nếu workflow owner có thể xử lý kết quả.

Với event-driven architecture, các service có thể phát sự kiện và xử lý bất đồng bộ. Cần chấp nhận và thiết kế eventual consistency, idempotency, ordering, timeout và quy trình bù trừ. Message passing giảm phụ thuộc thời gian và địa chỉ, nhưng không tự động loại bỏ mọi phụ thuộc nghiệp vụ.

## 12. Phân biệt chu trình thật với quan hệ hai chiều có chủ đích

Hai thành phần trao đổi thông tin hai chiều không nhất thiết tạo thành chu trình phụ thuộc xấu. Hãy xem xét loại quan hệ và quyền sở hữu:

- **Hai module import lẫn nhau:** thường là chu trình mã nguồn cần được xem xét vì build và thay đổi bị ràng buộc.
- **Một interface được module A định nghĩa, implementation ở B:** có thể là hướng phụ thuộc hợp lý nếu B phụ thuộc abstraction của A và A không phụ thuộc implementation B.
- **Request và response trong một giao thức:** là tương tác hai chiều nhưng không nhất thiết là chu trình package; cần đánh giá timeout, ownership và coupling runtime.
- **Event producer và consumer:** producer công bố event, consumer phụ thuộc schema; producer không cần import consumer. Đây thường là hướng phụ thuộc một chiều qua hợp đồng.
- **Hai service gọi nhau đồng bộ:** có thể tạo chu trình runtime và cần xem lại nếu không có ranh giới điều phối hoặc giới hạn rõ.

Không nên chỉ nhìn mũi tên giao tiếp để kết luận. Hãy vẽ riêng đồ thị import, đồ thị khởi tạo, đồ thị gọi runtime và đồ thị quyền sở hữu dữ liệu khi cần. Một sơ đồ duy nhất trộn mọi quan hệ dễ tạo kết luận sai.

## 13. Quy trình xử lý một chu trình phụ thuộc

Khi phát hiện chu trình, có thể làm theo trình tự:

1. **Ghi lại đường chu trình:** liệt kê chính xác các đỉnh và cạnh tạo thành vòng, ví dụ `A → B → C → A`.
2. **Phân loại cạnh:** xác định cạnh là import/type, constructor, runtime call, data access hay deployment dependency.
3. **Tìm nguyên nhân nghiệp vụ:** vì sao mỗi thành phần cần thành phần tiếp theo? Có quy tắc hoặc dữ liệu nào đang bị đặt sai nơi sở hữu không?
4. **Xác định hướng phụ thuộc mong muốn:** module nào là chính sách cấp cao, module nào là chi tiết; hợp đồng nào nên thuộc về bên sử dụng?
5. **Chọn cạnh cần loại bỏ hoặc đảo hướng:** dùng port, event, snapshot, shared contract hoặc application orchestrator nếu phù hợp.
6. **Di chuyển trách nhiệm và kiểu dữ liệu:** giữ logic ở module sở hữu, giảm import vào chi tiết nội bộ.
7. **Cập nhật dependency injection và composition root:** lắp ghép implementation tại điểm khởi tạo ứng dụng.
8. **Chạy kiểm thử và phân tích lại đồ thị:** xác nhận chu trình mục tiêu đã biến mất, hành vi không đổi ngoài ý muốn và không tạo chu trình mới.
9. **Thêm quy tắc kiến trúc:** nếu chu trình có thể tái xuất hiện, bổ sung kiểm tra dependency direction trong CI hoặc architecture tests.

Không nhất thiết phá mọi chu trình bằng cách tách thêm module. Đôi khi hai thành phần có trách nhiệm thực sự không thể tách và nên được gom vào cùng một module có gắn kết cao. Điều cần tránh là một chu trình vượt qua các ranh giới được kỳ vọng phải độc lập.

## 14. Kiểm thử và ngăn chu trình quay lại

Sau khi refactor, cần xác nhận cả cấu trúc phụ thuộc lẫn hành vi.

### 14.1. Kiểm thử cấu trúc

Chạy công cụ phân tích import/build graph để xác nhận không còn SCC ngoài danh sách được chấp nhận. Nếu hệ thống cho phép một số chu trình có chủ đích, ghi rõ lý do và phạm vi ngoại lệ.

### 14.2. Kiểm thử hợp đồng

Kiểm thử port hoặc API ở ranh giới để xác nhận implementation đáp ứng đúng dữ liệu, lỗi và hành vi đã công bố. Consumer không nên cần biết implementation cụ thể.

### 14.3. Kiểm thử hành vi

Chạy test cho luồng nghiệp vụ đã bị ảnh hưởng: tạo đơn, tính giá, thanh toán, hủy hoặc cập nhật trạng thái. Với luồng bất đồng bộ, kiểm tra duplicate, retry và thứ tự nếu đó là một phần hợp đồng.

### 14.4. Quy tắc kiến trúc trong CI

Có thể định nghĩa các quy tắc như:

- Domain không import infrastructure.
- Module nghiệp vụ không import package nội bộ của module khác.
- Các module chỉ giao tiếp qua public API đã công bố.
- Không cho phép chu trình giữa package thuộc các bounded context khác nhau.
- Adapter phụ thuộc vào port; port không phụ thuộc adapter.

Quy tắc nên phản ánh kiến trúc thật. Một danh sách cấm chung chung có thể ngăn cả các phụ thuộc hợp lệ hoặc tạo nhiều ngoại lệ khó duy trì.

## 15. Những cách xử lý dễ gây phản tác dụng

**Chỉ đổi import path:** chuyển import sang barrel hoặc alias không loại bỏ chu trình nếu đồ thị sau khi resolve vẫn có vòng.

**Đưa mọi kiểu vào `common`:** package chung có thể trở thành nơi chứa đủ thứ và phụ thuộc ngược vào các module nghiệp vụ. Chỉ tách kiểu thực sự ổn định, có ý nghĩa chung và quyền sở hữu rõ.

**Dùng service locator để che chu trình:** thay constructor injection bằng tra cứu service toàn cục có thể làm lỗi khởi tạo biến mất tạm thời nhưng vẫn giữ phụ thuộc ẩn và vòng runtime.

**Dùng lazy injection mà không thay đổi trách nhiệm:** lazy provider có thể trì hoãn việc giải quyết vòng phụ thuộc, nhưng không làm các module độc lập hơn. Chỉ dùng khi vòng đời trì hoãn là một phần thiết kế có chủ đích.

**Biến mọi tương tác thành event:** event bất đồng bộ làm thay đổi thời điểm hoàn tất và nhất quán. Nếu use case cần kết quả ngay, việc đổi sang event có thể làm nghiệp vụ phức tạp hơn.

**Tách thành microservice để phá import cycle:** ranh giới mạng bổ sung timeout, retry, vận hành và consistency. Trước hết xem xét module boundary trong cùng tiến trình; chỉ tách dịch vụ khi có nhu cầu độc lập thực sự.

**Chỉ phá một cạnh mà không kiểm tra toàn đồ thị:** loại bỏ một chu trình có thể làm lộ hoặc tạo một chu trình khác. Sau refactor cần phân tích lại toàn bộ vùng phụ thuộc liên quan.

## 16. Checklist nhận diện chu trình

Khi review một module hoặc kiến trúc, hãy tự hỏi:

- Nếu A phụ thuộc B, B có đường phụ thuộc quay lại A không?
- Chu trình có trực tiếp giữa hai thành phần hay đi qua ba thành phần trở lên?
- Cạnh là import, kiểu dữ liệu, khởi tạo, gọi runtime, truy cập dữ liệu hay triển khai?
- Có barrel export, alias hoặc DI registration che giấu đường phụ thuộc không?
- Thành phần nào đang sở hữu quy tắc nghiệp vụ và dữ liệu liên quan?
- Có thể đảo hướng bằng abstraction do bên sử dụng định nghĩa không?
- Có thể dùng event hoặc application orchestrator mà vẫn giữ đúng semantics nghiệp vụ không?
- Chu trình có làm khó build, test, khởi tạo, triển khai hoặc phục hồi không?
- Sau khi refactor, dependency graph và contract tests có xác nhận hướng phụ thuộc mong muốn không?
- Có thể thêm architecture test để ngăn chu trình tái xuất hiện không?

## 17. Kết luận

Chu trình trực tiếp xuất hiện khi hai thành phần phụ thuộc lẫn nhau; chu trình qua nhiều thành phần hình thành khi một đường phụ thuộc gồm nhiều bước quay lại điểm bắt đầu. Chúng có thể tồn tại ở mức mã nguồn, khởi tạo, runtime, dữ liệu hoặc triển khai và gây khó khăn cho kiểm thử, build, quyền sở hữu và thay đổi độc lập.

Muốn xử lý đúng, hãy dựng đồ thị theo một quy ước chiều rõ ràng, phân loại loại phụ thuộc, tìm nguyên nhân nghiệp vụ và xác định hướng phụ thuộc mong muốn. Abstraction theo Dependency Inversion, event, snapshot dữ liệu hoặc application orchestrator có thể phá vòng khi phù hợp. Sau đó, kiểm thử hợp đồng và kiểm tra dependency graph để bảo đảm các thành phần cộng tác qua ranh giới ổn định mà không tái tạo chu trình ngoài ý muốn.
