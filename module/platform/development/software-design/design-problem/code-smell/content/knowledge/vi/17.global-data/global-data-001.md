# Nhận diện dữ liệu toàn cục (Global Data) và phụ thuộc ngầm

Một hàm có chữ ký **calculateTotal(order)** trông như chỉ phụ thuộc vào đơn hàng. Nhưng trong thân hàm, nó có thể đọc **currentZone** ở cấp module, một singleton cấu hình, biến môi trường hoặc một registry toàn cục. Khi hai lời gọi có cùng **order** lại cho kết quả khác nhau vì một thành phần khác vừa sửa **currentZone**, người đọc phải tìm hiểu trạng thái bên ngoài mới dự đoán được hành vi. Đây là biểu hiện thường gặp của code smell **Global Data** (*dữ liệu toàn cục*) và **hidden dependency** (*phụ thuộc ngầm*).

Global Data không có nghĩa “mọi biến khai báo ngoài hàm đều sai”. Bảng hằng số không thay đổi, cấu hình thực sự có phạm vi toàn ứng dụng hoặc bộ đếm metric được quản lý tập trung có thể hợp lý. Rủi ro xuất hiện khi **phạm vi chia sẻ, quyền ghi, vòng đời và nguồn phụ thuộc** không rõ, khiến một nơi sửa dữ liệu nhưng một nơi xa khác nhận kết quả ngoài dự kiến.

Bài thuộc chương **Dữ liệu toàn cục** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ học cách phát hiện global state và phụ thuộc ngầm, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi lựa chọn refactoring tương xứng. Cách chẩn đoán này còn giúp hiểu các mùi mã **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, thay vì máy móc biến mọi biến toàn cục thành một framework dependency injection.

## 1. Global Data là gì?

**Global Data** là dữ liệu có phạm vi truy cập hoặc phạm vi ảnh hưởng rộng hơn nhu cầu của một thao tác, thành phần hay request. Trong thực tế, nó có thể hiện diện dưới dạng biến ở cấp module, trường **static**, singleton, object được export, registry, cache hoặc một giá trị có thể truy cập thông qua tiện ích dùng chung.

~~~ts
// settings.ts
export let currentDiscountPercent = 0;

export function changeDiscount(percent: number): void {
  currentDiscountPercent = percent;
}

// pricing.ts
import { currentDiscountPercent } from "./settings";

export function discountedPrice(priceVnd: number): number {
  return Math.round(
    priceVnd * (100 - currentDiscountPercent) / 100
  );
}
~~~

**discountedPrice** không ghi trong chữ ký rằng nó cần một chính sách giảm giá. Muốn hiểu kết quả, người đọc phải biết trạng thái **currentDiscountPercent** lúc gọi. Nếu code khác đã gọi **changeDiscount(20)**, hàm có thể trả giá khác dù đầu vào **priceVnd** không đổi.

**Phụ thuộc ngầm** không chỉ đến từ biến có tên **global**. Một hàm có thể đọc **process.env**, singleton service, thời gian hệ thống hoặc một context ẩn. Điểm chung là **đầu vào hoặc collaborator ảnh hưởng hành vi không được thể hiện rõ ở ranh giới đang xem**.

### Global Data và Mutable Data không hoàn toàn giống nhau

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Global Data** | Ai cũng có thể tiếp cận trạng thái nào, phạm vi ảnh hưởng rộng tới đâu? | Singleton chứa lựa chọn tenant hiện tại |
| **Mutable Data** | Dữ liệu được sửa ra sao, ai sở hữu quyền ghi và bất biến có được giữ không? | Mảng private bị nhiều method sửa |
| **Hidden Dependency** | Hàm phụ thuộc vào cái gì mà chữ ký hoặc API không thể hiện? | Hàm đọc clock, env hay registry toàn cục |
| **Shared Mutable State** | Có nhiều tác nhân cùng nhìn và sửa một giá trị dùng chung không? | Config mutable sống qua nhiều request |

Các nhóm có thể chồng nhau. Một hằng số **const MAX_ITEMS = 100** là dữ liệu có phạm vi rộng nhưng không có quyền ghi runtime; nó không mang rủi ro như biến **currentTenantId** có thể bị mọi request thay đổi. Ngược lại, một object mutable chỉ dùng trong một hàm nhỏ thường không phải Global Data.

## 2. Nhận diện những hình thức dữ liệu toàn cục dễ bỏ sót

| Hình thức | Ví dụ | Rủi ro hoặc điều cần xét |
| --- | --- | --- |
| Biến ở **module scope** | **let activeZone = "CITY"** | Một module được import ở nhiều nơi cùng đọc một trạng thái |
| Trường **static** mutable | **CheckoutConfig.currentCoupon** | Nhiều instance chia sẻ cấu hình thay vì có cấu hình riêng |
| **Singleton/service locator** | **Services.get("pricing")** | Đọc code khó thấy dependency thật; thay singleton có thể đổi nhiều luồng |
| Object **export** có thể sửa | **export const settings = { mode: "A" }** | **const** không ngăn **settings.mode = "B"** |
| Registry/cache toàn ứng dụng | **handlers.set(name, fn)** | Cần xác định quyền đăng ký, thời điểm cache invalidation và phạm vi dữ liệu |
| Biến môi trường | **process.env.PAYMENT_MODE** | Cấu hình được đọc ngầm; test phụ thuộc môi trường chạy |
| Default mutable được giữ trong closure | Hàm factory đóng trên một **let state** dùng chung | Không cần dùng từ khóa global vẫn gây chia sẻ ngoài ý muốn |
| Phạm vi ngầm của framework | Context theo request/luồng, dependency container | Có thể phù hợp cho tracing nhưng phải biết lifecycle và cách truyền context |
| Thời gian/ngẫu nhiên hệ thống | **Date.now()**, **Math.random()** | Đây là **ambient dependencies** liên quan, không nhất thiết là kho global mutable |

Một số điều cần phân biệt:

- **process.env** thường là cấu hình ở cấp process, không phải dữ liệu chia sẻ giữa mọi process trong một cụm triển khai. Các process khác nhau có thể có giá trị khác nhau.
- **Date.now()** và **Math.random()** là nguồn đầu vào ngầm ảnh hưởng kết quả; chúng không phải ví dụ điển hình của một biến trạng thái nghiệp vụ được các module cùng ghi.
- **Module singleton** có phạm vi phụ thuộc cơ chế module và môi trường chạy. Một process, serverless instance, worker hoặc test runner có thể có instance module khác nhau; đừng mặc định nó là một biến duy nhất cho toàn hệ thống phân tán.
- **readonly** hay **const** ở lớp ngoài không bảo đảm các object lồng bên trong không thể bị sửa.

## 3. Khi nào dữ liệu toàn cục trở thành code smell?

Hãy đặt câu hỏi **“điều gì khiến thay đổi này có thể ảnh hưởng người không biết về nó?”**

### 3.1. Không biết ai sở hữu quyền ghi

~~~ts
export const featureSettings = {
  enablePriority: false,
  shippingZone: "CITY",
};
~~~

Nhiều module có thể thực hiện **featureSettings.enablePriority = true** mà không đi qua một API bảo vệ hoặc cơ chế ghi nhận. Nếu giá trị thực sự là cấu hình bất biến khi khởi động, một object mutable được export rộng đã mở quyền mà caller không cần.

### 3.2. Kết quả phụ thuộc thứ tự gọi

~~~ts
setCurrentTenant("TENANT-A");
const first = loadOffers(); // Dùng tenant A.

setCurrentTenant("TENANT-B");
const second = loadOffers(); // Dùng tenant B.
~~~

Hàm **loadOffers()** có cùng chữ ký nhưng trả kết quả dựa trên lời gọi trước đó. Khi logic được chia thành nhiều callback hoặc request, thứ tự này dễ bị mất kiểm soát. Nếu có caller quên gọi **setCurrentTenant**, hàm có thể vô tình dùng tenant của lần gọi trước.

### 3.3. Trạng thái sống lâu hơn tác vụ cần nó

Thông tin **tenant, người dùng, coupon, locale** thường thuộc request hoặc một phiên nghiệp vụ cụ thể. Khi chúng nằm trong singleton dùng chung, request sau có thể đọc dữ liệu của request trước. Đây không chỉ là vấn đề bảo trì mà có thể dẫn tới **sai kết quả hoặc lộ dữ liệu giữa các đối tượng sử dụng**.

### 3.4. Test phải reset biến toàn cục

Các test chạy riêng đều xanh nhưng chạy chung thì có test thất bại vì một test đã đổi giá trị singleton. Dấu hiệu này cần được xác minh bằng việc kiểm tra state, thứ tự test và vòng đời module; không phải mọi test flaky đều do global state.

### 3.5. Một thay đổi lan qua nhiều nơi không liên quan

Sửa ngưỡng giảm giá global có thể khiến logic checkout, báo cáo và hoàn tiền cùng thay đổi. Nếu các nghiệp vụ đó không thật sự dùng chung chính sách, biến global đã che giấu coupling và làm tăng nguy cơ **Shotgun Surgery**.

### 3.6. Hàm không thể hiểu hoặc test độc lập

Muốn test **calculateTotal**, người viết phải thiết lập singleton, chỉnh env, reset cache và chọn hệ thống thời gian. Khi không thể truyền collaborator mong muốn, test dễ phụ thuộc vào môi trường và chạy không ổn định.

**Không kết luận chỉ bằng số biến global.** Một state dùng chung có một chủ sở hữu, lifecycle rõ, phương thức cập nhật được kiểm soát và yêu cầu chia sẻ có thật có thể là thiết kế phù hợp.

## 4. Đường đọc, đường ghi và phạm vi chia sẻ

Trước khi refactor, hãy lập bản đồ dữ liệu:

~~~text
                 Cấu hình toàn cục
                  activeZone
                   /     \
                  v       v
             Preview   Checkout
                  \       /
                   v     v
            Báo giá cho caller

       Ai được ghi activeZone?
       Giá trị này thuộc process,
       tenant, session hay request?
~~~

Nếu một request gọi setter để thay **activeZone**, cả Preview và Checkout trong cùng process có thể bị ảnh hưởng. Nếu **zone** thực chất là lựa chọn của **từng đơn hàng**, scope global là không phù hợp với khái niệm miền.

Một bảng điều tra:

| Câu hỏi | Cách tìm bằng chứng | Kết quả cần ghi lại |
| --- | --- | --- |
| Giá trị được tạo từ đâu? | Điểm khai báo, import, khởi tạo, cấu hình | Nguồn sự thật, default, thời điểm tạo |
| Ai đọc? | Find References, call graph, logging phù hợp | Danh sách module/chức năng phụ thuộc |
| Ai ghi? | Setter, gán trực tiếp, **set/delete/push**, callback | Chủ sở hữu quyền thay đổi hoặc sự thiếu vắng nó |
| Phạm vi sống là gì? | DI scope, module cache, process/worker, session | Process-wide, request-scoped, tenant-scoped, instance-scoped |
| Có caller động không? | Plugin, reflection, cấu hình, framework hook | Phụ thuộc mà phân tích tĩnh có thể bỏ sót |
| Khi nào giá trị đổi? | Thời điểm deploy, thao tác của người dùng, cron, callback | Luồng trạng thái, trigger và khả năng xen kẽ |
| Hợp đồng nào dựa vào nó? | Test, API docs, dữ liệu đã lưu, consumer ngoài repository | Đầu vào, đầu ra, lỗi, side effect cần bảo toàn |

Với một biến có nhiều người đọc, việc đổi tên hoặc di chuyển nó chỉ giải quyết vị trí source; **không tự làm dependency trở nên tường minh** nếu mọi người vẫn đọc qua **GlobalContext.get()**.

## 5. Ví dụ xuyên suốt: phí checkout phụ thuộc biến toàn cục

Ví dụ sử dụng TypeScript và một chính sách phí giao hàng giả định. Lựa chọn **zone** thuộc đơn hàng nhưng code cũ lưu ở cấp module. Mục tiêu của bước đầu là làm rõ dependency trong phần tính toán, **giữ API cũ khi consumer còn phụ thuộc**, rồi mới có căn cứ chuyển các caller mới sang cách gọi không dùng global.

### 5.1. Hợp đồng hiện hữu cần ghi nhận

Giả định các caller đang dựa vào các điểm sau:

1. **Cart** có **subtotalVnd** là số nguyên an toàn không âm; **zone** là **"CITY"** hoặc **"REMOTE"**.
2. Khi khởi tạo module, zone mặc định là **"CITY"**.
3. **setSelectedZone(zone)** lưu zone dùng cho những lần gọi **checkoutTotal(cart)** sau đó trong **cùng instance module**.
4. Với **CITY** và **subtotalVnd >= 500_000**, phí giao hàng bằng **0**.
5. CITY không đủ ngưỡng có phí **30.000 VND**; REMOTE có phí **55.000 VND** ở mọi mức subtotal thuộc miền đã nêu.
6. **checkoutTotal** trả về **subtotalVnd + shippingFeeVnd**, không sửa **cart**, không thực hiện I/O và không ném lỗi với đầu vào hợp lệ.
7. Setter, hàm checkout và kiểu dữ liệu là API công khai hiện tại. Không có consumer dùng reflection hoặc tên private của state.

Đây là **hợp đồng minh họa**, không phải bảng giá thực tế. Điểm đáng chú ý là việc dùng setter làm trạng thái dùng chung **đang được caller quan sát**. Xóa setter hay tự thay ngữ nghĩa sẽ là **thay đổi hợp đồng**, dù ta nhận thấy thiết kế cũ có rủi ro.

### 5.2. Trước refactoring — biến ở cấp module bị đọc ngầm

~~~ts
// checkout.ts — phiên bản trước
export type ShippingZone = "CITY" | "REMOTE";

export type Cart = Readonly<{
  subtotalVnd: number;
}>;

let selectedZone: ShippingZone = "CITY";

export function setSelectedZone(zone: ShippingZone): void {
  selectedZone = zone;
}

export function checkoutTotal(cart: Cart): number {
  let shippingFeeVnd: number;

  if (selectedZone === "CITY" && cart.subtotalVnd >= 500_000) {
    shippingFeeVnd = 0;
  } else {
    shippingFeeVnd = selectedZone === "REMOTE" ? 55_000 : 30_000;
  }

  return cart.subtotalVnd + shippingFeeVnd;
}
~~~

Từ chữ ký **checkoutTotal(cart)** không thể biết hàm cần **selectedZone**. Cùng một cart có thể cho hai tổng tiền khác nhau tùy lời gọi **setSelectedZone** trước đó. Nếu một HTTP handler dùng setter để lưu zone của request, request khác trong cùng process có thể ghi đè giá trị.

### 5.3. Một thay đổi “dọn sạch” sai: xóa ngay setter

~~~ts
// KHÔNG tương thích nếu consumer cũ còn dùng setSelectedZone().
export function checkoutTotal(cart: Cart): number {
  return cart.subtotalVnd >= 500_000
    ? cart.subtotalVnd
    : cart.subtotalVnd + 30_000;
}
~~~

Mã ngắn hơn nhưng đã **bỏ REMOTE**, bỏ cấu hình hiện tại và xóa API setter. Đây không phải refactoring bảo toàn hợp đồng của phiên bản trước.

### 5.4. Sau refactoring — tách phần tính thuần, duy trì adapter cũ

Các kiểu **ShippingZone** và **Cart** giữ nguyên. Ta tạo hàm mới nhận zone tường minh, đồng thời giữ API cũ tại ranh giới chuyển tiếp:

~~~ts
// checkout.ts — phiên bản sau
export type ShippingZone = "CITY" | "REMOTE";

export type Cart = Readonly<{
  subtotalVnd: number;
}>;

/**
 * Hàm tính toán rõ dependency: zone thuộc lựa chọn của caller.
 * Không đọc hay ghi trạng thái toàn cục.
 */
export function checkoutTotalFor(
  cart: Cart,
  zone: ShippingZone
): number {
  let shippingFeeVnd: number;

  if (zone === "CITY" && cart.subtotalVnd >= 500_000) {
    shippingFeeVnd = 0;
  } else {
    shippingFeeVnd = zone === "REMOTE" ? 55_000 : 30_000;
  }

  return cart.subtotalVnd + shippingFeeVnd;
}

// Chỉ giữ ở biên tương thích cho caller đang dùng API cũ.
let selectedZone: ShippingZone = "CITY";

export function setSelectedZone(zone: ShippingZone): void {
  selectedZone = zone;
}

export function checkoutTotal(cart: Cart): number {
  return checkoutTotalFor(cart, selectedZone);
}
~~~

**Điều gì được cải thiện?**

- Hàm **checkoutTotalFor(cart, zone)** cho thấy đầy đủ dữ liệu nghiệp vụ quyết định kết quả; caller mới không phải đọc/sửa biến module.
- Thuật toán tính phí nằm ở một nơi, tránh sao chép hai biểu thức cùng chính sách.
- Phạm vi tồn tại của **selectedZone** được cô lập ở adapter tương thích; phần tính thuần không biết đến nó.

**Điều gì chưa được giải quyết?** Các caller tiếp tục dùng **setSelectedZone + checkoutTotal** vẫn có thể ảnh hưởng lẫn nhau. Refactoring này **không chữa hoàn toàn nguy cơ rò rỉ trạng thái giữa request**; nó tạo một con đường không có phụ thuộc ngầm cho caller mới, đồng thời duy trì behavior cũ trong thời gian chuyển đổi. Để bỏ setter và loại bỏ global state, cần xác minh consumer, lên kế hoạch thay API và triển khai riêng.

### 5.5. Cách dùng mới biểu đạt đúng phạm vi đơn hàng

~~~ts
const cart: Cart = { subtotalVnd: 500_000 };

const cityTotal = checkoutTotalFor(cart, "CITY");     // 500000
const remoteTotal = checkoutTotalFor(cart, "REMOTE"); // 555000
~~~

Mỗi lời gọi tự mang **zone**. Việc lời gọi trước dùng REMOTE không làm lời gọi sau ngầm trở thành REMOTE. Đây là lợi ích của explicit dependency trong một phép tính vốn không cần duy trì state.

### 5.6. Test hợp đồng trước và sau

Trong Vitest, dùng cùng test cho chữ ký cũ và thử riêng hàm mới:

~~~ts
import {
  beforeEach,
  describe,
  expect,
  it,
} from "vitest";
import {
  checkoutTotal,
  checkoutTotalFor,
  setSelectedZone,
  type Cart,
} from "./checkout";

describe("legacy checkout contract", () => {
  beforeEach(() => {
    // Reset state dùng chung để mỗi test khởi đầu đã biết.
    setSelectedZone("CITY");
  });

  it("giữ default CITY và ngưỡng bao gồm", () => {
    expect(checkoutTotal({ subtotalVnd: 499_999 })).toBe(529_999);
    expect(checkoutTotal({ subtotalVnd: 500_000 })).toBe(500_000);
  });

  it("giữ ý nghĩa setter cho caller cũ", () => {
    setSelectedZone("REMOTE");
    expect(checkoutTotal({ subtotalVnd: 500_000 })).toBe(555_000);
    expect(checkoutTotal({ subtotalVnd: 100_000 })).toBe(155_000);
  });
});

describe("explicit checkout dependency", () => {
  it("không bị setter toàn cục ảnh hưởng", () => {
    const cart: Cart = Object.freeze({ subtotalVnd: 500_000 });
    const cityBefore = checkoutTotalFor(cart, "CITY");
    setSelectedZone("REMOTE");
    const cityAfter = checkoutTotalFor(cart, "CITY");

    expect(cityBefore).toBe(500_000);
    expect(cityAfter).toBe(500_000);
    expect(checkoutTotalFor(cart, "REMOTE")).toBe(555_000);
    expect(cart.subtotalVnd).toBe(500_000);
  });

  it("xác minh phí khi dưới ngưỡng và ở REMOTE", () => {
    expect(checkoutTotalFor(
      { subtotalVnd: 499_999 },
      "CITY"
    )).toBe(529_999);
    expect(checkoutTotalFor(
      { subtotalVnd: 499_999 },
      "REMOTE"
    )).toBe(554_999);
  });
});
~~~

**Lưu ý khi dùng test với global state:** **beforeEach** giúp cô lập các test tuần tự trong một suite, nhưng không tự giải quyết việc các test **concurrent**, test suite khác hoặc tiến trình khác đồng thời sửa cùng state. Ở dự án thật, cần xem cấu hình test runner, module isolation và các đường gọi đang chia sẻ instance; không dùng test xanh của hàm thuần để tuyên bố adapter cũ đã an toàn đa request.

### 5.7. Bug fix khác với refactoring

Nếu yêu cầu thực tế là **zone của mỗi người dùng phải độc lập**, mã cũ đã có lỗi thiết kế. Việc chuyển toàn bộ HTTP handler sang **checkoutTotalFor(cart, request.zone)** là thay đổi cần thiết, nhưng có thể làm một số luồng trước đây phụ thuộc setter cho kết quả khác. Phải xác nhận phạm vi người dùng, contract và test; loại bỏ setter là một bước **migration/bug fix** có chủ đích, không giấu trong PR “đổi cấu trúc” thuần túy.

## 6. Singleton và Dependency Injection: khác nhau ở đâu?

**Dependency Injection (DI)** cho phép một thành phần nhận collaborator từ bên ngoài thay vì tự tìm nó. Nhưng **DI không tự động loại bỏ Global Data**: nếu container luôn tiêm cùng một object mutable chứa **currentTenant**, các request vẫn có thể chia sẻ state sai phạm vi.

~~~ts
interface ShippingRules {
  feeVnd(subtotalVnd: number, zone: ShippingZone): number;
}

class CheckoutService {
  constructor(private readonly rules: ShippingRules) {}

  total(cart: Cart, zone: ShippingZone): number {
    return cart.subtotalVnd
      + this.rules.feeVnd(cart.subtotalVnd, zone);
  }
}
~~~

Hợp đồng của **ShippingRules** có thể hữu ích nếu có nhiều implementation thật hoặc một boundary cần thay thế. Nếu chỉ có phép tính thuần đơn giản, việc truyền một hàm hoặc tham số **zone** trực tiếp có thể đủ; không bắt buộc tạo interface chỉ để tăng số pattern.

| Phạm vi dependency | Ví dụ phù hợp | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Application singleton** | Config bất biến, client kết nối được thiết kế an toàn chia sẻ | Đặt dữ liệu theo request/tenant vào cùng instance |
| **Request-scoped** | Thông tin người dùng và quyền riêng của request | Kéo dài vòng đời hoặc lưu reference sang job khác |
| **Tenant-scoped** | Policy được xác định rõ theo tenant | Thiếu tenant key hoặc cache sai phạm vi |
| **Transient/per-operation** | Calculator có state riêng cho mỗi lần tính | Tạo nhiều object tốn kém không cần thiết |

Một **service locator** như **GlobalServices.get("pricing")** thường giữ dependency ngầm: chữ ký constructor không cho biết service cần gì. DI qua constructor hoặc tham số làm quan hệ phụ thuộc dễ đọc và dễ thay thế trong test hơn, miễn scope được chọn đúng.

### Không tạo một GodContext mới

~~~ts
type EverythingContext = {
  tenantId: string;
  currentUserId: string;
  logger: unknown;
  database: unknown;
  shippingZone: ShippingZone;
  paymentGateway: unknown;
};

function calculateShipping(cart: Cart, context: EverythingContext) {
  // Hàm chỉ cần context.shippingZone.
  return checkoutTotalFor(cart, context.shippingZone);
}
~~~

Hàm **calculateShipping** chỉ cần **zone**, nhưng lại phụ thuộc vào kiểu chứa cả database, thanh toán và người dùng. Việc thay **GlobalState** bằng một object có tên **Context** và truyền nó mọi nơi có thể chỉ di chuyển phụ thuộc ngầm thành một dependency quá rộng. **Truyền đúng dữ liệu hàm thật sự cần.**

## 7. Phụ thuộc môi trường, thời gian và ngẫu nhiên

Một hàm có thể không dùng biến global mutable nhưng vẫn có nguồn đầu vào ngầm.

~~~ts
function isPromotionActive(expiresAtMs: number): boolean {
  return Date.now() < expiresAtMs;
}
~~~

Kết quả phụ thuộc **thời điểm gọi**, nên các test dùng thời gian thực có thể thất bại ở ranh giới. Có thể tách dependency:

~~~ts
function isPromotionActiveAt(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs < expiresAtMs;
}

function isPromotionActive(expiresAtMs: number): boolean {
  return isPromotionActiveAt(expiresAtMs, Date.now());
}
~~~

Giống ví dụ checkout, API cũ được giữ, còn hàm mới có thể test ở đúng ranh giới **nowMs === expiresAtMs**. Nếu caller đã dựa vào việc đọc clock tại chính thời điểm gọi, adapter duy trì ý nghĩa đó.

Các dependency tương tự:

- **Math.random()**: test và logic phân bổ có thể cần một nguồn random được tiêm vào để tái lập kết quả; không tự dùng seed cố định trong production nếu có yêu cầu bảo mật.
- **process.env**: có thể đọc/chuẩn hóa tại điểm khởi động rồi truyền cấu hình bất biến vào các thành phần. Nhưng nếu hợp đồng hiện tại đòi hỏi đọc lại env trong lúc chạy, việc chuyển sang snapshot lúc khởi động có thể đổi hành vi.
- **Global logger/metrics**: có thể có phạm vi toàn ứng dụng hợp lý. Nên xác định logger có lưu thông tin request mutable hay không và cách context được gắn an toàn.
- **Locale/time zone mặc định**: có thể đến từ runtime/OS. Nếu logic cần kết quả độc lập môi trường, hãy ghi rõ locale và time zone, đồng thời kiểm tra hợp đồng serialization.

**Tách dependency không có nghĩa luôn phải tạo một interface.** Tham số **nowMs: number** đủ rõ cho một hàm thuần. Với nhiều thao tác cần cùng clock, một **Clock** có thể là abstraction có ý nghĩa nếu nhu cầu được xác minh.

## 8. Global state trong xử lý bất đồng bộ: thứ tự xen kẽ nguy hiểm

Trong một event loop JavaScript, các đoạn code đồng bộ chạy theo thứ tự xác định. Nhưng giữa các điểm **await**, nhiều handler có thể xen kẽ. Một biến module dùng để lưu tenant hiện tại là rủi ro:

~~~ts
let currentTenantId = "";

async function loadForTenantUnsafe(
  tenantId: string,
  pause: () => Promise<void>
): Promise<string> {
  currentTenantId = tenantId;
  await pause();
  return currentTenantId;
}
~~~

Nếu thao tác A đặt **TENANT-A**, tạm dừng, rồi thao tác B đặt **TENANT-B** trước khi A tiếp tục, A có thể trả **TENANT-B**. Đây là một kiểu **interleaving**; không cần hai CPU cùng ghi một biến đúng một lúc.

Thay bằng dữ liệu thuộc từng lời gọi:

~~~ts
async function loadForTenant(
  tenantId: string,
  pause: () => Promise<void>
): Promise<string> {
  await pause();
  return tenantId;
}
~~~

Đoạn mã mới minh họa loại bỏ đường rò rỉ state. Nếu API cũ công khai cho phép set/get currentTenant, việc thay thế nó là **thay đổi hành vi/thiết kế cần kế hoạch riêng**; không mặc định hai hàm là tương đương dưới mọi caller.

### Context theo luồng bất đồng bộ có phải giải pháp?

Các runtime có cơ chế *request-local* hoặc *async-local context*, ví dụ **AsyncLocalStorage** trong Node.js. Chúng có thể phù hợp để truyền **trace ID**, thông tin logging hoặc dữ liệu request xuyên nhiều tầng mà không phải bổ sung một tham số vào mọi hàm. Nhưng đây vẫn là **ambient context**: người đọc cần biết nơi nào thiết lập, vòng đời kết thúc khi nào, callback nào giữ được context và cách test cô lập.

Không nên tự suy rằng dùng request-local storage đã an toàn về authorization hoặc tenant isolation. Với quyết định có rủi ro cao, cần xác định nguồn danh tính, phạm vi tin cậy và đảm bảo context thực sự thuộc request đang xử lý.

### Global state và tính nguyên tử

Ngay cả khi đổi global variable thành object bất biến, hai request vẫn có thể cùng đọc dữ liệu tồn kho trước khi ghi. **Bất biến trong bộ nhớ không tự tạo transaction nguyên tử** trên database, cache phân tán hoặc nhiều process. Nếu vấn đề là read–modify–write đồng thời, cần cơ chế phù hợp như conditional update, transaction, version check hoặc locking; đó là vấn đề riêng với việc làm dependency tường minh.

## 9. Khi nào giữ dữ liệu chia sẻ toàn ứng dụng là hợp lý?

Một số dữ liệu cần có phạm vi rộng vì bản chất yêu cầu:

| Trường hợp | Có thể chấp nhận khi | Điều cần bảo vệ |
| --- | --- | --- |
| **Hằng số miền** | Giá trị thật sự dùng chung và không đổi trong phiên bản đã công bố | Tên/đơn vị rõ; không dùng hằng số chung cho hai chính sách độc lập |
| **Cấu hình khởi động** | Có một nguồn cấu hình, rõ thời điểm nạp và phạm vi process | Validation, mặc định, cách đổi cấu hình và secret |
| **Kết nối/connection pool** | Client được thiết kế cho chia sẻ, lifecycle quản lý tập trung | Thread safety, cleanup, không gắn dữ liệu người dùng trực tiếp |
| **Cache dùng chung** | Key biểu đạt đầy đủ phạm vi và có quy tắc invalidation | Stale data, tenant isolation, memory, đồng thời |
| **Metric registry** | Counter/aggregator được thiết kế cho các thành phần cùng ghi | Nhãn dữ liệu, độ chính xác và tránh chứa thông tin nhạy cảm |
| **Bảng tra cứu chỉ đọc** | Không đổi trong vòng đời cần thiết | Bất biến thực sự ở runtime, quy tắc versioning |
| **Feature flag service** | Có owner, cách phân phối/refresh và fallback rõ ràng | Flag theo tenant/user phải được đánh giá đúng context |

Một biến **shared** không phải lúc nào cũng **publicly writable**. Có thể cho phép nhiều caller đọc một snapshot bất biến, còn việc cập nhật được tập trung tại một chủ sở hữu rõ ràng.

Ví dụ:

~~~ts
const internalConfig = Object.freeze({
  maxCartItems: 100,
  defaultZone: "CITY" as ShippingZone,
});

export function getDefaultZone(): ShippingZone {
  return internalConfig.defaultZone;
}
~~~

Ở đây, code chỉ xuất một phép truy vấn cho cấu hình bất biến của module. Nhưng **Object.freeze()** là nông với object thường; nếu config có object hoặc array lồng nhau, cần xem cách bảo vệ thích hợp. Không cần bọc mọi hằng số trong class nếu primitive và tên gọi đã đủ rõ.

## 10. Công cụ và bằng chứng để phát hiện phụ thuộc ngầm

### 10.1. Tìm tham chiếu tĩnh và điểm ghi

Trong một dự án TypeScript, cách sàng lọc có thể gồm tìm **export let**, field **static**, singleton, **process.env**, import của module config, lời gọi setter và service locator.

Ví dụ lệnh **minh họa**, không phải kết quả chạy trên repository:

~~~bash
rg -n "export let|static .*=" src
rg -n "process\.env|globalThis|window\." src
rg -n "getInstance\(|GlobalServices|getService\(" src
rg -n "currentTenant|selectedZone|setSelectedZone" src
~~~

Kết hợp **Find References**, call graph và tìm kiếm chuỗi tên ở cấu hình nếu runtime dùng reflection/DI. Các quy tắc grep có thể bỏ sót factory, alias, dynamic import hoặc framework hook; chúng chỉ tạo **ứng viên để điều tra**.

### 10.2. Quan sát runtime đúng phạm vi

Đặt log/metric ở điểm ghi quan trọng hoặc trong API cập nhật có chủ sở hữu, ghi những thông tin **không nhạy cảm** như loại thay đổi, phiên bản config và bối cảnh request đã được làm sạch. Kiểm tra hai request hoặc hai test có đang dùng cùng instance không.

Không ghi secret, token, thông tin định danh người dùng hoặc dữ liệu riêng tư chỉ để điều tra một singleton. Việc thêm quan sát cũng phải cân nhắc hiệu năng và phạm vi truy cập dữ liệu.

### 10.3. Dùng test bác bỏ giả thuyết

Giả thuyết: **checkoutTotal** bị ảnh hưởng bởi zone lưu trong module. Thử gọi với cùng cart trước/sau **setSelectedZone**. Nếu kết quả đổi theo đặc tả cũ, đã có bằng chứng về phụ thuộc ngầm.

Giả thuyết đối lập: **checkoutTotalFor** không phụ thuộc setter. Thử thay setter giữa hai lời gọi với cùng **cart** và **zone**; kết quả phải giữ nguyên trong miền đầu vào hợp lệ.

### 10.4. Không xem việc test xanh là bằng chứng đầy đủ

Test đơn luồng có thể không thấy race condition. Test của một process không chứng minh hành vi của hai process. Không thể phát hiện mọi consumer ngoài repository chỉ bằng tìm code. Cần phối hợp tài liệu API, cấu hình triển khai, dữ liệu quan sát và người sở hữu nghiệp vụ.

## 11. Các bước refactoring an toàn

1. **Mô tả rủi ro cụ thể.** Ví dụ “zone của request B làm đổi phí của request A” thay vì “có một biến toàn cục”.
2. **Xác định owner và scope.** Giá trị thuộc request, tenant, session, process hay toàn cụm? Ai được phép thay đổi?
3. **Vẽ tất cả đường đọc/ghi.** Kể cả import, getter, setter, callback, registry, job, dữ liệu lịch sử và consumer ngoài repository.
4. **Ghi lại hợp đồng hiện tại.** Giá trị mặc định, thời điểm cập nhật, kết quả, lỗi, thứ tự tác dụng phụ, public API và vòng đời.
5. **Thiết lập test/quan sát.** Test baseline của API cũ, đường lỗi quan trọng, test về thứ tự thao tác và scope khi cần.
6. **Tách phần tính toán khỏi state.** Extract Function nhận tham số thật cần thiết; giữ logic tại một nơi. Không tạo **EverythingContext** khổng lồ.
7. **Giữ adapter tương thích khi có caller cũ.** Đưa global access về một ranh giới nhỏ; công khai API rõ dependency cho caller mới.
8. **Chuyển caller theo kế hoạch.** Thay handler/worker để truyền dữ liệu theo request; xác minh các bản đã phát hành và điều kiện loại bỏ API cũ.
9. **Kiểm tra và theo dõi.** Chạy unit/contract/integration test trong môi trường thật, đo lỗi rò rỉ state, số lần reset và chi phí chuyển đổi.
10. **Đánh giá lại abstraction.** Chỉ thêm DI container, request scope hay policy interface khi chúng phục vụ ranh giới đã xác minh.

Sơ đồ quyết định:

~~~text
Thấy dữ liệu phạm vi rộng
             |
             v
Ai đọc, ai ghi, scope nào?
             |
             v
Có phụ thuộc ngầm / chia sẻ sai phạm vi?
         /                \
       Chưa               Có
        |                  |
  Ghi bằng chứng     Ghi hợp đồng + test
  / quan sát thêm          |
                           v
                 Làm rõ dependency
                           |
                           v
                 Giữ adapter nếu cần
                           |
                           v
                    Test và migration
~~~

**Điểm mấu chốt:** thay đổi API từ phụ thuộc ngầm sang phụ thuộc tường minh có thể là cải tiến thiết kế, nhưng vẫn cần tách **refactoring bảo toàn hành vi hiện tại** khỏi **thay đổi hành vi nhằm sửa lỗi chia sẻ state**.

## 12. Liên hệ với năm code smell trong module

| Code smell | Dấu hiệu liên quan tới Global Data | Kỹ thuật cần cân nhắc sau khi kiểm chứng |
| --- | --- | --- |
| **Long Method** | Hàm dài vừa đọc config, sửa singleton, gọi I/O và tính kết quả | Extract Function để tách phần tính thuần, làm dependency hiển thị, giữ thứ tự side effect |
| **Large Class** | Một **AppManager** nắm state toàn ứng dụng, từ coupon đến tenant và logger | Xác định nhóm trách nhiệm/scope; Extract Class khi bất biến độc lập |
| **Duplicate Code** | Nhiều module đọc/sao chép cùng quy tắc từ biến global hoặc tự tính lại | Đặt nguồn chính sách đúng owner; không gom hai policy độc lập chỉ vì giống tên |
| **Feature Envy** | Service liên tục lấy và sửa trường của **GlobalContext** | Move Method hoặc encapsulate hành vi tại nơi sở hữu bất biến, nếu hợp đồng cho phép |
| **Shotgun Surgery** | Thay cấu trúc global config buộc sửa nhiều module và test | Tạo API đọc/ghi ổn định, giảm dependency vào cấu trúc nội bộ, migration có kiểm chứng |

Global Data và Mutable Data thường xuất hiện cùng nhau nhưng không trùng hoàn toàn. Một singleton bất biến có thể không gây lỗi sửa state; một object mutable riêng của một request không phải global. Chọn kỹ thuật theo **nguyên nhân đã xác minh**, không theo tên smell.

## 13. Sai lầm phổ biến khi xử lý dữ liệu toàn cục

**Xóa singleton mà không tìm consumer ngoài repository.** Framework, plugin hoặc library đã phát hành có thể dựa vào tên và vòng đời của instance. Find References không đủ chứng minh không có sử dụng.

**Chuyển mọi global thành một Context object.** Nếu một helper chỉ cần zone nhưng phải nhận container gồm database, logger và người dùng, coupling vẫn lớn và ý định chưa rõ.

**Dùng DI rồi tin rằng đã hết shared state.** Một singleton mutable được tiêm qua constructor vẫn là shared mutable state; phải chọn đúng scope và bảo vệ quyền ghi.

**Đọc cấu hình env một lần mà không kiểm tra hợp đồng.** Nếu logic cũ được thiết kế để phản ánh thay đổi cấu hình runtime, việc cache giá trị khi startup có thể làm thay đổi hành vi.

**Đóng băng config rồi coi là bảo vệ toàn bộ.** **Object.freeze** là shallow; dữ liệu lồng nhau hoặc các đối tượng đặc biệt cần cơ chế khác. Nó cũng không giải quyết atomic update trong database.

**Giữ state theo người dùng trong biến module.** Các request có thể chia sẻ instance và đọc dữ liệu sai phạm vi. Dù đang hoạt động trong test đơn, đây là rủi ro cần điều tra khẩn trương với ranh giới dữ liệu.

**Trộn bug fix với refactoring.** Nếu loại bỏ setter làm thay đổi behavior consumer cũ, cần mô tả đó là migration hoặc thay đổi hợp đồng, không chỉ ghi “xóa global cho sạch”.

**Cố làm mọi hàm thuần.** Logging, metric, cache và I/O cần quản lý tác dụng phụ. Điều quan trọng là **chúng có ranh giới rõ**; không nhất thiết mọi thứ đều phải không có state.

**Đếm biến global làm KPI duy nhất.** Một biến global nguy hiểm có thể gây nhiều lỗi hơn hàng chục hằng số chỉ đọc. Nên đo quyền ghi, phạm vi chia sẻ và rủi ro thay đổi thực tế.

## 14. Tình huống tự luyện

### Tình huống A — Request A nhận coupon của request B

Một ứng dụng dùng singleton **CheckoutContext.currentCoupon**. Request A gọi **setCoupon("SAVE10")**, chờ đọc giỏ hàng; request B gọi **setCoupon("NONE")**; A tiếp tục tính phí và không được giảm.

**Câu hỏi:** Rủi ro nằm ở logic tính tiền hay scope của state? Hai bước chẩn đoán ưu tiên là gì?

**Gợi ý:** Bắt đầu bằng xác định **currentCoupon** có được lưu ở instance chung qua hai request không và thời điểm thay đổi có thể xen kẽ qua **await**. Xác nhận bằng test kiểm soát thứ tự. Nếu coupon thuộc request, truyền rõ dữ liệu vào phép tính hoặc dùng context request-scope phù hợp. Thay đổi hợp đồng cũ cần quản lý riêng.

### Tình huống B — Biến cấu hình toàn cục chỉ đọc

Ứng dụng có bảng hằng số **TAX_CATEGORY_CODES** bất biến, dùng ở nhiều service. Một reviewer nói mọi dữ liệu toàn cục đều xấu và yêu cầu đưa bảng vào constructor của từng lớp.

**Câu hỏi:** Có đủ lý do chưa?

**Gợi ý:** Chưa. Hãy kiểm tra bảng có thực sự bất biến, có cùng nguồn đặc tả, phạm vi dùng và khả năng thay đổi theo tenant hay không. Nếu là hằng số miền chung, truyền qua nhiều constructor có thể chỉ tăng chi phí. Việc có phạm vi rộng chưa đủ kết luận code smell.

### Tình huống C — Test thất bại theo thứ tự

Test A thay **settings.mode = "EXPERIMENT"** rồi không reset. Test B chỉ kiểm tra chế độ mặc định, chạy riêng xanh nhưng chạy sau A thì thất bại.

**Câu hỏi:** Có thể phát hiện và ngăn bằng những cách nào?

**Gợi ý:** Kiểm tra lifecycle module, nơi ghi settings và khả năng reset/test isolation. Về thiết kế, có thể tránh cho test sửa cấu hình dùng chung hoặc truyền config vào thành phần cần test. Đổi setup test chỉ là giảm triệu chứng nếu production cũng có quyền ghi không kiểm soát.

### Tình huống D — Service locator ẩn dependency

Hàm **createInvoice(order)** lấy **GlobalServices.get("exchangeRate")**, **GlobalServices.get("database")** và **GlobalServices.get("mailer")**. Unit test phải dựng cả container dù chỉ muốn kiểm tra phép quy đổi.

**Câu hỏi:** Làm sao giảm phụ thuộc ngầm mà không tạo một GodContext?

**Gợi ý:** Phân tách phần tính thuần nhận tỷ giá và số tiền, còn phần điều phối I/O nhận các collaborator cần thiết. Có thể inject vào constructor hoặc truyền tham số rõ ràng theo nhiệm vụ. Giữ adapter nếu API public vẫn cần service locator trong giai đoạn chuyển tiếp.

### Tình huống E — Cache theo tenant

Một cache singleton lưu **productPricesBySku[sku]**. Hai tenant cùng có SKU **P-1** nhưng chính sách giá khác nhau; giá của tenant này đôi khi được trả cho tenant kia.

**Câu hỏi:** Cache singleton có phải nguyên nhân duy nhất không?

**Gợi ý:** Rủi ro chính là **cache key không biểu thị đúng phạm vi dữ liệu**; một cache dùng chung vẫn có thể phù hợp nếu key chứa tenant và version chính sách cần thiết, dữ liệu có quyền truy cập đúng, invalidation rõ. Đổi cache thành request-scope là một phương án nhưng có thể tăng tải. Cần xác minh contract và security của dữ liệu.

### Tình huống F — Đồng hồ và tính tái lập

Hàm **isExpired(expiryMs)** dùng **Date.now()** và test đôi khi thất bại đúng thời điểm hết hạn. Nhóm muốn đưa clock vào tham số.

**Câu hỏi:** Đây có phải thay đổi tương thích hoàn toàn không?

**Gợi ý:** Có thể tạo **isExpiredAt(expiryMs, nowMs)** để test thuần, giữ wrapper **isExpired** gọi **Date.now()** khi còn consumer cũ. Nếu đổi thời điểm đọc clock hoặc policy biên **< / <=**, cần kiểm tra hợp đồng riêng.

## 15. Checklist trước khi refactor Global Data

1. **Khái niệm:** Giá trị này thực sự thuộc phạm vi toàn ứng dụng, process, tenant, request hay từng phép tính?
2. **Nguồn sự thật:** Nó được khởi tạo ở đâu, default là gì, có cần refresh lúc chạy không?
3. **Đọc/ghi:** Những module và consumer nào đọc hoặc sửa? Có đường gọi động và package bên ngoài không?
4. **Quyền sở hữu:** Ai được phép thay đổi, có API cập nhật và bất biến được bảo vệ không?
5. **Phụ thuộc ngầm:** Chữ ký hàm/constructor có che giấu biến, env, clock hoặc service locator nào?
6. **State chia sẻ:** Có nguy cơ interleaving qua **await**, khác process, worker hoặc tenant không?
7. **Hợp đồng:** Default, thứ tự gọi, kết quả, lỗi, side effect và API cũ có được bảo toàn không?
8. **Chiến lược:** Truyền đúng tham số, constructor DI, request scope, facade tương thích hay cache có key đúng miền?
9. **Kiểm thử:** Có test API cũ, explicit API mới, test scope/interleaving và integration khi cần không?
10. **Hiệu quả:** Việc refactor có giảm khó hiểu, test-order dependence và rủi ro sửa lan rộng không?
11. **Chi phí:** Có vô tình tạo GodContext, framework tổng quát sớm hoặc tăng memory/latency đáng kể không?
12. **Migration:** Nếu phải thay hợp đồng, có consumer inventory, lịch chuyển đổi, deprecation và rollback không?

## Ghi nhớ

- **Global Data là tín hiệu cần điều tra phạm vi chia sẻ và quyền ghi**, không phải lời kết tội mọi hằng số hoặc singleton.
- **Phụ thuộc ngầm khiến kết quả của một hàm thay đổi bởi trạng thái không thể thấy ở chữ ký.** Cần lần theo nguồn, các caller và thời điểm cập nhật.
- **Đưa dependency về tham số hoặc collaborator rõ ràng** thường giúp hiểu và test dễ hơn; nhưng DI container hoặc Context rộng không tự bảo đảm trạng thái an toàn.
- **Refactoring bảo toàn hành vi có thể giữ adapter global cũ trong giai đoạn chuyển tiếp.** Loại bỏ hoàn toàn API cũ và sửa rò rỉ trạng thái giữa request là quyết định thay đổi hợp đồng cần được kiểm chứng riêng.
- **Dùng ngữ cảnh, test ở ranh giới, bằng chứng vận hành và chỉ số bảo trì** để chọn ranh giới state hợp lý, thay vì xóa hoặc bọc mọi global một cách máy móc.
