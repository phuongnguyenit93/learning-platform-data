# Tách hàm theo ý định và đặt tên làm rõ từng bước xử lý

Khi đọc một phương thức dài, người bảo trì thường phải giữ trong đầu nhiều chi tiết cùng lúc: điều kiện đầu vào, phép tính, thao tác lưu trữ, việc gửi thông báo và cách xử lý lỗi. Chỉ cần một nhánh nhỏ thay đổi, họ phải rà lại cả đoạn để tránh ảnh hưởng các bước khác. **Extract Function/Method** giúp chia phương thức thành các phần có tên mô tả *ý định*, để phần điều phối cho thấy hệ thống đang làm gì và từng hàm con giải thích làm như thế nào.

Bài học thuộc chương **Hàm quá dài** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Phạm vi module là nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp. Ở đây, trọng tâm là dùng **tên có nghĩa và ranh giới trách nhiệm rõ** khi tách một **Long Method**, thay vì cắt máy móc theo số dòng.

Sau bài này, bạn có thể:

1. Xác định các bước nghiệp vụ có thể được đặt tên trong một hàm dài.
2. Chọn ranh giới tách hàm từ **ý định, dữ liệu đầu vào/đầu ra và side effect**.
3. Thực hiện **Extract Function/Method** mà vẫn giữ thứ tự xử lý, kết quả và cách phát sinh lỗi.
4. Đặt tên giúp người đọc hiểu luồng chính mà không cần mở tất cả hàm con.
5. Nhận ra lúc nên dừng tách, lúc cần thay đổi thiết kế lớn hơn và cách kiểm chứng bằng test.

## 1. Tách hàm theo ý định nghĩa là gì?

**Long Method** là dấu hiệu một phương thức có thể đang ôm quá nhiều chi tiết, cấp độ trừu tượng hoặc trách nhiệm, làm việc đọc và sửa đổi khó khăn. Nó không được xác định chỉ bằng ngưỡng như 30, 50 hay 100 dòng: một thuật toán thuần, dài nhưng mạch lạc có thể dễ hiểu hơn phương thức 25 dòng trộn xác thực, tính tiền, gọi mạng và cập nhật trạng thái.

**Tách theo ý định** nghĩa là xác định một nhóm câu lệnh thực hiện **một bước có thể giải thích bằng tên**, rồi chuyển nhóm đó thành hàm có hợp đồng rõ. Ví dụ, trong luồng đặt hàng:

~~~text
checkoutOrder
  ├── validateCheckoutRequest
  ├── calculateCheckoutTotalVnd
  ├── inventory.reserve
  ├── orders.save
  └── receipts.send
~~~

Người đọc có thể hiểu *trình tự* ngay ở phương thức chính. Khi cần tìm chính sách giảm giá, họ mở hàm tính tổng; khi cần xem trường hợp khách hàng không đủ điều kiện, họ mở hàm xác thực.

Tách theo ý định khác với tách theo số dòng:

| Cách chia | Dấu hiệu | Hệ quả thường gặp |
| --- | --- | --- |
| **Theo số dòng** | Cứ 10–15 dòng tạo một hàm; đặt tên `step1()`, `processPart2()` | Phương thức chính vẫn khó hiểu; người đọc phải mở hàm con để biết nội dung |
| **Theo dạng cú pháp** | Bất cứ vòng lặp hay câu `if` nào cũng thành một hàm riêng | Nhiều hàm nhỏ tách rời cùng một ý định, tăng chi phí điều hướng |
| **Theo ý định** | Chuyển nhóm câu lệnh thành bước có thể đặt tên nghiệp vụ hoặc trách nhiệm kỹ thuật rõ | Đọc luồng ở một mức trừu tượng; dễ chọn nơi sửa và test |

Không cần áp dụng Extract Function cho mọi khối code. Chỉ tách khi **tên mới thực sự cung cấp thông tin**, làm rõ trách nhiệm, giảm trùng lặp hoặc tạo ranh giới kiểm thử/thay đổi hữu ích.

## 2. Tìm ý định trước khi đụng tới code

Trước khi sửa, hãy đọc một lượt từ đầu đến cuối và ghi ra các câu mô tả *chuyện gì xảy ra*, không ghi tên từng toán tử:

- “Từ chối đơn hàng rỗng hoặc khách hàng không hoạt động.”
- “Tính tổng tiền theo quy tắc ưu đãi và vùng giao hàng.”
- “Giữ số lượng hàng cần mua.”
- “Lưu đơn hàng.”
- “Gửi biên nhận sau khi lưu đơn.”

Sau đó đối chiếu từng câu với khối lệnh tương ứng. Nếu không thể đặt một tên trung thực cho một khối, có thể khối đó đang chứa nhiều ý định, hoặc ta chưa hiểu đủ yêu cầu nghiệp vụ.

**Ba câu hỏi trước khi tách:**

1. **Hợp đồng đầu vào/đầu ra là gì?** Hàm con dùng những giá trị nào, trả về gì, lỗi nào có thể phát sinh?
2. **Nó có side effect không?** Nó đọc/ghi database, gửi request, phát sự kiện, cập nhật object hay chỉ tính toán?
3. **Trình tự có bắt buộc không?** Có phải giữ tồn kho trước khi lưu đơn? Biên nhận phải gửi sau khi lưu? Khi một bước lỗi, bước tiếp theo có được chạy không?

Các câu hỏi này giúp tránh những lần refactoring làm code trông sạch hơn nhưng thay đổi hợp đồng hệ thống.

## 3. Ví dụ xuyên suốt: một phương thức checkout làm nhiều việc

Giả sử nghiệp vụ của hệ thống bán hàng có quy tắc:

1. Giỏ hàng phải có ít nhất một dòng và khách hàng phải đang hoạt động.
2. Tiền hàng là tổng `unitPriceVnd × quantity` của từng dòng.
3. Khách hàng hạng **GOLD**, còn hoạt động và có ít nhất **500 điểm** được giảm **10%** tiền hàng. Làm tròn sau khi áp dụng mức giảm.
4. Giao hàng vùng **REMOTE** cộng **50.000 VND** sau khi giảm giá.
5. Hệ thống **giữ tồn kho → lưu đơn → gửi biên nhận** theo đúng thứ tự đó.

Để tập trung vào Long Method, ví dụ giả định **`unitPriceVnd` và `quantity` đã được xác thực hợp lệ trước đó**, cùng các phụ thuộc làm đúng hợp đồng. Trong hệ thống thực, cần xác định quy tắc chống giá giả mạo, kiểm tra quyền, giới hạn số lượng, giao dịch và xử lý lỗi theo kiến trúc cụ thể.

Các kiểu dữ liệu dùng cho ví dụ:

~~~typescript
type OrderLine = {
  productId: string;
  unitPriceVnd: number;
  quantity: number;
};

type Customer = {
  id: string;
  email: string;
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type CheckoutRequest = {
  customer: Customer;
  lines: OrderLine[];
  deliveryZone: "LOCAL" | "REMOTE";
};

type CheckoutResult = {
  orderId: string;
  totalVnd: number;
};

type CheckoutDependencies = {
  inventory: {
    reserve(lines: OrderLine[]): Promise<void>;
  };
  orders: {
    save(data: { customerId: string; totalVnd: number }): Promise<string>;
  };
  receipts: {
    send(data: {
      orderId: string;
      email: string;
      totalVnd: number;
    }): Promise<void>;
  };
};
~~~

### 3.1. Trước refactoring

~~~typescript
async function checkoutOrder(
  request: CheckoutRequest,
  dependencies: CheckoutDependencies
): Promise<CheckoutResult> {
  if (request.lines.length === 0) {
    throw new Error("Cart is empty");
  }
  if (!request.customer.active) {
    throw new Error("Customer is inactive");
  }

  let subtotalVnd = 0;
  for (const line of request.lines) {
    subtotalVnd += line.unitPriceVnd * line.quantity;
  }

  let totalVnd = subtotalVnd;
  if (
    request.customer.tier === "GOLD" &&
    request.customer.active &&
    request.customer.points >= 500
  ) {
    totalVnd = Math.round(subtotalVnd * 0.9);
  }
  if (request.deliveryZone === "REMOTE") {
    totalVnd += 50_000;
  }

  await dependencies.inventory.reserve(request.lines);
  const orderId = await dependencies.orders.save({
    customerId: request.customer.id,
    totalVnd
  });
  await dependencies.receipts.send({
    orderId,
    email: request.customer.email,
    totalVnd
  });
  return { orderId, totalVnd };
}
~~~

Phương thức này không quá dài theo mọi chuẩn, nhưng đang trộn **hai mức công việc**: quyết định nghiệp vụ (điều kiện giảm giá, phí giao hàng) và điều phối các thao tác có side effect. Nếu tương lai quy tắc ưu đãi thay đổi thường xuyên, người sửa phải vào thẳng `checkoutOrder()` và kiểm tra cả những bước không liên quan.

**Điểm quan trọng:** chưa có bằng chứng mã này sai chức năng. Refactoring ở bài này có mục tiêu **giữ nguyên hành vi**, làm rõ các bước. Nếu phát hiện chính sách giá đang sai đặc tả, đó là một việc sửa bug cần được xử lý và kiểm thử riêng.

### 3.2. Chia khối theo ý định, thay vì vị trí dòng

| Khối hiện tại | Ý định nên thể hiện | Đầu vào / kết quả | Side effect |
| --- | --- | --- | --- |
| Hai điều kiện đầu hàm | `validateCheckoutRequest` | `request`; trả `void` hoặc ném lỗi | Không chủ động IO |
| Vòng lặp cộng tiền | `calculateSubtotalVnd` | `lines` → tổng tiền hàng | Không |
| Điều kiện GOLD và `Math.round` | `applyGoldDiscountVnd` | tổng tiền hàng, `customer` → giá sau giảm | Không |
| Điều kiện phí REMOTE | `calculateDeliveryFeeVnd` | `deliveryZone` → phí giao | Không |
| Kết hợp tiền hàng và phí | `calculateCheckoutTotalVnd` | `request` → tổng tiền | Không |
| Giữ kho/lưu/gửi biên nhận | Điều phối `checkoutOrder` | `request` và `dependencies` → kết quả checkout | Có, giữ thứ tự bắt buộc |

Đây là **ranh giới đề xuất**; không bắt buộc phải tạo tất cả hàm trong mọi codebase. Ở ví dụ này, việc tách nhỏ chính sách giá giúp minh họa sự khác biệt giữa *tính tiền hàng*, *áp dụng ưu đãi* và *tính phí giao*. Trong một hàm đơn giản chỉ dùng một lần, giữ các phép tính gắn kết cùng nhau có thể dễ đọc hơn.

## 4. Sau refactoring: phương thức chính kể câu chuyện nghiệp vụ

Các hàm dưới đây dùng các kiểu dữ liệu đã định nghĩa ở phần 3. Chúng giữ nguyên điều kiện, phép làm tròn, thứ tự IO và giá trị trả về của ví dụ ban đầu.

~~~typescript
function validateCheckoutRequest(request: CheckoutRequest): void {
  if (request.lines.length === 0) {
    throw new Error("Cart is empty");
  }
  if (!request.customer.active) {
    throw new Error("Customer is inactive");
  }
}

function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (subtotalVnd, line) =>
      subtotalVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function applyGoldDiscountVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  const isEligible =
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;

  return isEligible ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
}

function calculateDeliveryFeeVnd(
  deliveryZone: CheckoutRequest["deliveryZone"]
): number {
  return deliveryZone === "REMOTE" ? 50_000 : 0;
}

function calculateCheckoutTotalVnd(
  request: CheckoutRequest
): number {
  const subtotalVnd = calculateSubtotalVnd(request.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd,
    request.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(
    request.deliveryZone
  );

  return discountedSubtotalVnd + deliveryFeeVnd;
}

async function checkoutOrder(
  request: CheckoutRequest,
  dependencies: CheckoutDependencies
): Promise<CheckoutResult> {
  validateCheckoutRequest(request);
  const totalVnd = calculateCheckoutTotalVnd(request);

  await dependencies.inventory.reserve(request.lines);
  const orderId = await dependencies.orders.save({
    customerId: request.customer.id,
    totalVnd
  });
  await dependencies.receipts.send({
    orderId,
    email: request.customer.email,
    totalVnd
  });

  return { orderId, totalVnd };
}
~~~

**Cách đọc kết quả:** `checkoutOrder()` giờ cho thấy công việc ở **tầng điều phối**: kiểm tra đầu vào, tính tổng, giữ kho, lưu, gửi biên nhận, trả kết quả. Người quan tâm chi tiết quy tắc GOLD có thể mở `applyGoldDiscountVnd()`; người chỉ cần hiểu luồng checkout không phải đọc điều kiện điểm thành viên.

Một số điểm được bảo toàn có chủ ý:

- Kiểm tra **giỏ hàng rỗng trước khách hàng không hoạt động**; nếu cả hai không hợp lệ, thông báo lỗi đầu tiên vẫn là `"Cart is empty"`.
- Chiết khấu chỉ tính trên **subtotal**, dùng `Math.round` **trước** khi cộng phí giao; không vô tình giảm 10% cả phí vận chuyển.
- `reserve → save → send` vẫn chạy tuần tự; nếu `reserve` thất bại, `save` và `send` không được gọi.
- `orderId` được lấy từ thao tác lưu và được dùng trong biên nhận như trước.
- Không biến các hàm tính toán thuần thành nơi ghi dữ liệu hoặc gửi email.

Việc đổi vòng lặp `for` sang `reduce` trong ví dụ nhằm giữ phần tính tiền ngắn và rõ; trong một refactor thực tế cần kiểm tra kiểu số, thứ tự cộng và trường hợp biên. Để giảm bề mặt thay đổi khi cần, có thể **giữ nguyên vòng lặp cũ** trong `calculateSubtotalVnd()`; Extract Function không đòi hỏi viết lại thuật toán.

## 5. Đặt tên cho từng bước: tên phải nói được *vì sao*

Tên hàm là công cụ chính giúp Extract Function nâng cấp khả năng đọc. Một tên tốt nén chi tiết thành một **khái niệm đáng tin cậy**; tên sai buộc người đọc mở hàm để đoán.

| Tên khó hiểu | Vì sao yếu | Tên có ý định rõ hơn | Điều kiện để tên đúng |
| --- | --- | --- | --- |
| `step1()` | Chỉ nói vị trí trong chuỗi | `validateCheckoutRequest()` | Hàm thực sự kiểm tra các điều kiện checkout |
| `doMath()` | Không biết tính đại lượng nào | `calculateSubtotalVnd()` | Trả tổng tiền hàng, chưa cộng phí khác |
| `checkVip()` | “VIP” và “check” thiếu hợp đồng | `isEligibleForGoldDiscount()` | Trả boolean đủ điều kiện theo chính sách GOLD |
| `fixPrice()` | Không biết điều chỉnh gì | `applyGoldDiscountVnd()` | Trả giá sau chiết khấu theo quy tắc GOLD |
| `handleZone()` | Thiếu kết quả | `calculateDeliveryFeeVnd()` | Tính phí giao hàng, không điều phối vận chuyển |
| `saveEverything()` | Phạm vi mơ hồ | `saveOrder()` | Chỉ lưu đơn hoặc đại diện đúng thao tác repository |
| `notify()` | Không biết loại thông báo | `sendReceipt()` | Thực sự gửi biên nhận, có side effect |

### 5.1. Tên diễn đạt điều kiện, không diễn đạt cú pháp

~~~typescript
// Tên chỉ nói về biểu thức.
function checkThreeFields(customer: Customer): boolean {
  return customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;
}

// Tên nói quy tắc nghiệp vụ.
function isEligibleForGoldDiscount(
  customer: Customer
): boolean {
  return customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;
}
~~~

Tuy nhiên, không nên tách mọi `if` thành một hàm boolean. Hãy tách khi điều kiện đại diện cho **một khái niệm miền** có khả năng thay đổi, cần giải thích, hoặc đang che khuất luồng chính. Nếu điều kiện chỉ là `if (items.length === 0)` rõ ràng, tách thành `isListEmpty(items)` có thể chỉ làm tăng số bước điều hướng.

### 5.2. Tên phải trung thực về side effect và mức trừu tượng

Không gọi hàm ghi database là `getOrder()`, không gọi hàm tính toán thuần là `sendTotal()`. Trong nhiều dự án, `calculate`/ `compute` gợi hàm chỉ tính và trả giá trị, còn `save`/ `send`/ `reserve` gợi tác động bên ngoài. Các quy ước này là **kỳ vọng giao tiếp**, cần khớp hợp đồng của đội.

Nhìn vào nơi gọi:

~~~typescript
// Vẫn khó hiểu dù đã tách thành nhiều hàm:
check(request);
const x = doPrice(request);
await processA(x);
await processB(x);

// Thể hiện trình tự và trách nhiệm:
validateCheckoutRequest(request);
const totalVnd = calculateCheckoutTotalVnd(request);
await inventory.reserve(request.lines);
await orders.save({ customerId: request.customer.id, totalVnd });
~~~

Tên tốt còn khớp **mức trừu tượng** của nơi gọi. Phương thức điều phối không nên xen lẫn `sendReceipt()` với các thao tác rất thấp như `buffer[2] = value`, trừ khi chi tiết đó thực sự cần thiết để hiểu luồng.

## 6. Kiểm soát dữ liệu đi qua ranh giới hàm

Để tách đúng, xác định mọi biến mà khối code **đọc từ bên ngoài**, **ghi ra bên ngoài** và **thay đổi tại chỗ**. Dấu hiệu một hàm con có ranh giới tốt là có thể mô tả đầu vào và kết quả mà không phải phụ thuộc nhiều trạng thái ẩn.

| Kiểu ranh giới | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Giá trị vào → giá trị ra** | `calculateSubtotalVnd(lines): number` | Thường dễ test, dễ hiểu, ít coupling |
| **Đối tượng nghiệp vụ vào → kết quả miền** | `calculateCheckoutTotalVnd(request): number` | Hợp lý nếu thực sự cần phần dữ liệu đó; xem có thể thu gọn đầu vào |
| **Đọc nhiều biến cục bộ không liên quan** | `step(a,b,c,d,e,f)` | Có thể đã tách nhầm phạm vi hoặc dữ liệu chưa được nhóm theo khái niệm |
| **Sửa biến bên ngoài qua closure** | `updateTotal()` âm thầm sửa `totalVnd` | Dễ bỏ sót dữ liệu bị đổi; cân nhắc trả về giá trị |
| **Làm IO, trả kết quả tác động** | `orders.save(data): Promise<id>` | Hợp lý nếu side effect rõ trong tên/hợp đồng |

### 6.1. Không đẩy trạng thái ra ngoài chỉ để tách

Ví dụ chưa tốt:

~~~typescript
let totalVnd = 0;

function updateTotal(): void {
  // Đọc request từ closure và sửa totalVnd bên ngoài.
  totalVnd = request.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

updateTotal();
~~~

Ở đoạn minh họa này, `request` là biến trong phạm vi bao ngoài. Hàm `updateTotal()` có hai phụ thuộc ẩn: đọc `request` và ghi `totalVnd`. Trong trường hợp không có yêu cầu đặc biệt về state, một hàm `calculateSubtotalVnd(request.lines)` **nhận dữ liệu và trả kết quả** sẽ dễ hiểu hơn.

Đừng máy móc biến mọi hàm thành pure function. Các thao tác như giữ tồn kho và lưu đơn **bắt buộc có side effect**; điều quan trọng là chúng nằm ở ranh giới rõ và không bị giấu trong hàm tên `calculate`.

### 6.2. Khi xuất hiện quá nhiều tham số

Giả sử sau khi tách ta có:

~~~typescript
calculateQuote(
  customerTier,
  customerPoints,
  customerActive,
  subtotalVnd,
  deliveryZone,
  couponCode,
  orderCreatedAt
);
~~~

Đây có thể là tín hiệu rằng các dữ liệu thuộc về **khái niệm** `Customer`, `Cart`, `PromotionContext` hoặc `PricingPolicy`. Cân nhắc đưa các tham số có liên hệ vào kiểu/đối tượng có ý nghĩa, hoặc điều chỉnh ranh giới hàm. Không tạo một `Context` khổng lồ chỉ để khỏi khai báo tham số; như vậy dễ hình thành **Long Parameter List** và phụ thuộc mơ hồ dưới vỏ bọc mới.

Nếu việc tách một nhóm dòng đòi hỏi truyền vào rồi trả ra nhiều biến trạng thái (`subtotal`, `total`, `isValid`, `error`, `index`), có thể khối đó chưa có một ý định độc lập. Hãy xem lại ranh giới hoặc dùng một đối tượng kết quả đúng với khái niệm miền.

## 7. Giữ nguyên hành vi bằng test trước và sau refactoring

Refactoring là thay đổi **cấu trúc** với kỳ vọng **hành vi quan sát được không đổi**. Hành vi không chỉ là giá trị trả về; nó còn gồm **ngoại lệ, thứ tự gọi, số lần tác động, dữ liệu được ghi và tương tác với dependency**.

### 7.1. Bảng trường hợp nghiệp vụ cần khóa

Theo quy tắc giả định trong ví dụ:

| Khách hàng / giao hàng | Tiền hàng | Giảm giá | Phí giao | Tổng dự kiến |
| --- | ---: | ---: | ---: | ---: |
| STANDARD, LOCAL | 200.000 | 0 | 0 | **200.000 VND** |
| GOLD active, 500 điểm, LOCAL | 200.000 | 20.000 | 0 | **180.000 VND** |
| GOLD active, 500 điểm, REMOTE | 200.000 | 20.000 | 50.000 | **230.000 VND** |
| GOLD active, **499** điểm, REMOTE | 200.000 | 0 | 50.000 | **250.000 VND** |
| GOLD **inactive**, REMOTE | Bất kỳ | Không tính | Không tính | **Ném lỗi**, không làm IO |
| Giỏ rỗng | 0 | Không tính | Không tính | **Ném lỗi**, không làm IO |

Test biên **499/500 điểm** đặc biệt có ích: chỉ một thay đổi `>=` thành `>` khi chuyển code cũng làm sai quy tắc, dù phương thức mới rất dễ đọc.

### 7.2. Test hành vi trên API công khai

Ví dụ với Vitest. Các kiểu dữ liệu và `checkoutOrder()` là những thành phần đã định nghĩa ở trên; đoạn test giả định chúng được import từ module tương ứng trong codebase.

~~~typescript
import { describe, expect, it } from "vitest";

describe("checkoutOrder", () => {
  it("tính tổng GOLD vùng xa và giữ thứ tự side effect", async () => {
    const events: string[] = [];
    const dependencies: CheckoutDependencies = {
      inventory: {
        reserve: async () => { events.push("reserve"); }
      },
      orders: {
        save: async () => {
          events.push("save");
          return "order-123";
        }
      },
      receipts: {
        send: async () => { events.push("send"); }
      }
    };
    const request: CheckoutRequest = {
      customer: {
        id: "customer-1",
        email: "customer@example.test",
        tier: "GOLD",
        active: true,
        points: 500
      },
      deliveryZone: "REMOTE",
      lines: [
        { productId: "item-1", unitPriceVnd: 100_000, quantity: 2 }
      ]
    };

    const result = await checkoutOrder(request, dependencies);

    expect(result).toEqual({
      orderId: "order-123",
      totalVnd: 230_000
    });
    expect(events).toEqual(["reserve", "save", "send"]);
  });
});
~~~

Thực tế cần bổ sung test cho trường hợp khách hàng thường, điểm dưới ngưỡng, giỏ hàng rỗng, khách hàng không hoạt động và lỗi của từng dependency. Đặc biệt:

- `reserve` thất bại ⇒ không gọi `save` hoặc `send`.
- `save` thất bại ⇒ không gọi `send`.
- `send` thất bại ⇒ lời gọi checkout hiện tại cũng thất bại **sau khi đã lưu đơn**, đúng như trước refactor.

Điểm cuối cùng là **hành vi hiện hữu cần ghi nhận**, không phải lời khuyên về thiết kế giao dịch. Một hệ thống thật có thể cần outbox, retry, idempotency hoặc xử lý bù trừ; đó là **thay đổi kiến trúc riêng** với test và yêu cầu khác. Không lén bổ sung hành vi giao dịch mới trong một PR chỉ nhằm Extract Function.

### 7.3. Test characterization khi thiếu đặc tả

Với mã cũ không có test, có thể viết **characterization test** để ghi lại cách hệ thống thực sự hoạt động ở những trường hợp quan trọng. Tuy vậy, nếu hành vi cũ **trái yêu cầu**, test ghi nhận nó không tự biến hành vi đó thành đúng: cần hỏi người sở hữu nghiệp vụ và tách việc sửa lỗi ra khỏi refactoring khi khả thi.

Các test tính tiền và kiểm thử side effect là bằng chứng tốt hơn việc chỉ so sánh độ dài phương thức trước và sau.

## 8. Quy trình Extract Function/Method theo bước nhỏ

Không nên cắt toàn bộ hàm cùng một lúc rồi mới chạy test. Một chuỗi thao tác dễ review hơn:

1. **Xác nhận hợp đồng:** ghi đầu vào, đầu ra, quy tắc biên, side effect, thứ tự và thông báo lỗi quan trọng.
2. **Đánh dấu các pha có tên:** chỉ chọn nhóm dòng có ý định rõ và ranh giới dữ liệu tương đối gọn.
3. **Bảo vệ hành vi:** thêm/chạy test liên quan, nhất là nhánh và side effect dễ thay đổi.
4. **Chọn khối ít rủi ro:** thường bắt đầu từ phép tính thuần (ví dụ `calculateSubtotalVnd`) trước khi đụng các thao tác IO.
5. **Extract Function bằng công cụ có hiểu ngữ nghĩa** nếu có, rồi xem lại tham số, biến cục bộ, giá trị trả về và tên.
6. **Đặt tên theo mục đích:** đọc hàm gọi mới như một đoạn văn. Nếu vẫn chỉ có `doPart1`, `doPart2`, hãy xem lại ranh giới.
7. **Chạy test/typecheck và soát diff** sau thay đổi nhỏ; kiểm tra không chuyển, nhân đôi hoặc bỏ sót side effect.
8. **Lặp lại nếu có lợi:** tiếp tục tách phần chính sách giá; dừng khi phương thức chính đã rõ và các hàm con đủ gắn kết.
9. **Đánh giá tác động thực tế:** một thay đổi về phí giao hàng giờ tìm và sửa ở đâu? Mức độ phụ thuộc có giảm không?

**Không bắt buộc** mỗi bước đều phải tạo một commit, nhưng nên giữ diff đủ nhỏ để có thể xác định lỗi nếu test thất bại.

### 8.1. Những điểm kỹ thuật dễ làm sai khi tách

| Nguy cơ | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| **Đổi thứ tự** | Tính phí sau khi lưu đơn, trong khi trước đó đã tính trước | Giữ thứ tự các phép tính có tác động đến dữ liệu và IO |
| **Đổi điều kiện biên** | `points >= 500` thành `points > 500` | Test 499, 500, 501; đối chiếu diff |
| **Đổi thời điểm làm tròn** | Làm tròn sau khi cộng phí giao thay vì sau chiết khấu | Test các giá lẻ và quy tắc làm tròn |
| **Nhân đôi tác động** | Gọi `reserve()` cả trong helper và bên ngoài | Đặt ranh giới side effect rõ; test số lần gọi |
| **Thay đổi cách ném lỗi** | Gom validation nên lỗi inactive xuất hiện trước lỗi cart rỗng | Test thứ tự lỗi/exception nếu là hành vi quan sát được |
| **Che phụ thuộc ẩn** | Hàm con đọc global config, thời gian hiện tại hoặc biến closure | Truyền dependency cần thiết một cách tường minh |
| **Thay đổi bất đồng bộ** | Quên `await` hoặc đổi sang `Promise.all` | Giữ thứ tự và semantics nếu chưa có yêu cầu đổi |
| **Không xử lý transaction** | Bắt đầu tách hàm rồi đồng thời thêm retry/rollback | Xác định đó là bài toán riêng; tránh trộn scope không cần thiết |

Tách hàm không phải giấy phép bỏ qua **chi phí lời gọi, phân bổ bộ nhớ** hay hiệu năng trên đường nóng. Đối với phần lớn logic ứng dụng, khả năng đọc quan trọng; đối với xử lý hàng triệu phần tử hoặc vòng lặp nhạy hiệu năng, hãy đo trước/sau nếu chi phí thay đổi có thể đáng kể.

## 9. Khi nào không nên tách thêm?

Một dấu hiệu của refactoring tốt là biết **dừng lại**. Các trường hợp sau cần cân nhắc:

- **Biểu thức vốn đã rõ:** `if (items.length === 0)` có thể dễ hiểu hơn `if (isEmpty(items))` nếu không có khái niệm nghiệp vụ đằng sau.
- **Các dòng phụ thuộc chặt một thuật toán:** tách mỗi bước tính toán thành helper riêng có thể buộc người đọc nhảy liên tục giữa file.
- **Tên không mang thêm ý nghĩa:** `processPartA()` và `processPartB()` chỉ chuyển độ phức tạp sang nơi khác.
- **Hàm con cần quá nhiều trạng thái:** 8–10 tham số hoặc nhiều biến truyền ra vào có thể chỉ ra ranh giới bị chọn sai.
- **Hàm được tách chỉ dùng một lần, rất ngắn và không che chi tiết:** chưa chắc có lợi ích đọc hiểu, tái sử dụng hay kiểm thử.
- **Refactoring vượt qua ranh giới công khai/transaction:** di chuyển code có thể thay đổi thứ tự gọi, tính nhất quán hoặc quyền truy cập.
- **Tên/hàm mới làm lớp khác phải biết chi tiết không cần thiết:** giảm dòng trong một lớp nhưng tăng coupling toàn hệ thống chưa chắc là cải thiện.

**Một hàm có thể dài mà vẫn hợp lý** nếu thực hiện một thuật toán nguyên khối dễ theo dõi, có tên chính xác, test tốt và chi phí tách vượt lợi ích. Hãy xem Long Method là **tín hiệu chẩn đoán**, không phải định luật.

## 10. Liên hệ với các code smell khác

Extract Function có thể giúp phát hiện, nhưng không tự giải quyết mọi vấn đề thiết kế:

| Smell liên quan | Trong lúc tách hàm có thể phát hiện gì? | Hướng xem xét tiếp |
| --- | --- | --- |
| **Large Class** | Sau khi tách, một lớp vẫn sở hữu nhiều nhóm trách nhiệm độc lập | Kiểm tra toàn lớp, cân nhắc **Extract Class** nếu đúng ranh giới |
| **Duplicate Code** | Hai hàm ở hai luồng cùng tính một chính sách tiền hàng | Xác minh cùng quy tắc trước khi dùng chung phép tính |
| **Feature Envy** | Helper mới chỉ đọc field của `Customer` để quyết định ưu đãi | Xác định quy tắc thuộc `Customer` hay một `PricingPolicy` |
| **Shotgun Surgery** | Đổi một chính sách buộc sửa ở nhiều service/file | Xem lịch sử thay đổi và quyền sở hữu tri thức nghiệp vụ |
| **Mysterious Name** | Tên `calc2`, `checkFlag` che giấu ý định các bước | Đặt tên theo đầu ra/hành vi và hợp đồng thực tế |

Ví dụ, `calculateCheckoutTotalVnd()` vẫn trực tiếp xét thuộc tính của `Customer`. Đó có thể là **nghi vấn Feature Envy**, nhưng chuyển logic sang `Customer` chỉ đúng khi đối tượng này **thực sự sở hữu** quy tắc đủ điều kiện. Nếu giảm giá thay đổi theo chiến dịch, `PricingPolicy` có thể hợp lý hơn. Đừng tạo một class mới chỉ vì phát hiện thêm một smell khi đang refactor Long Method.

Tương tự, gom một đoạn code chỉ vì cú pháp giống nhau có thể gộp nhầm các quy tắc nghiệp vụ độc lập. Mỗi hướng refactoring cần bằng chứng riêng.

## 11. Bài luyện phân tích và tách hàm

### Bài tập A — Đặt tên các bước

Đọc hàm rút gọn:

~~~typescript
async function process(report: Report, deps: Dependencies) {
  if (!report.ownerId) throw new Error("Owner required");
  if (report.rows.length === 0) throw new Error("No rows");

  const csv = report.rows
    .map(row => row.join(","))
    .join("\n");

  const destination = deps.pathFor(report.ownerId);
  await deps.storage.write(destination, csv);
  await deps.notifications.send(report.ownerId, destination);
}
~~~

Giả định `Report` chứa `ownerId: string`, `rows: string[][]`; `Dependencies` cung cấp `pathFor`, `storage.write`, `notifications.send`. Đoạn CSV chỉ minh họa luồng, **chưa xử lý escaping giá trị CSV**; ở hệ thống thật cần thư viện hoặc quy tắc xuất CSV đúng để bảo toàn dữ liệu.

Hãy xác định ít nhất hai khối có tên theo **ý định**, nêu tham số và side effect của từng khối. Bạn có thể đề xuất:

| Khối | Tên ứng viên | Lý do |
| --- | --- | --- |
| Hai điều kiện đầu vào | `validateReportForExport(report)` | Một bước kiểm tra điều kiện xuất báo cáo |
| Chuyển dòng dữ liệu thành CSV | `serializeReportToCsv(report.rows)` | Chỉ chuyển đổi dữ liệu; dễ test riêng |
| Xác định đường dẫn | `buildReportDestination(ownerId)` hoặc giữ `deps.pathFor` | Xác định vị trí lưu; tên phải phản ánh hợp đồng thật |
| Ghi và thông báo | Giữ rõ `storage.write` rồi `notifications.send` ở điều phối | Thứ tự tác động là thông tin có giá trị khi đọc |

**Lưu ý:** không bắt buộc trích riêng bước ghi và gửi vào `finish()` mơ hồ. Nếu tách, tên phải thể hiện tác động và thứ tự, đồng thời giữ nguyên hành vi lỗi.

### Bài tập B — Phát hiện refactor có thể làm đổi hành vi

Trước:

~~~typescript
const discountedVnd = Math.round(subtotalVnd * 0.9);
const totalVnd = discountedVnd + shippingFeeVnd;
~~~

Một refactor đề xuất:

~~~typescript
function calculateTotalVnd(
  subtotalVnd: number,
  shippingFeeVnd: number
): number {
  return Math.round((subtotalVnd + shippingFeeVnd) * 0.9);
}
~~~

Hỏi: tên mới có vẻ rõ ràng, nhưng hàm có giữ hành vi không? **Không.** Đoạn mới áp dụng giảm giá cho **cả phí giao hàng**; trước đó chỉ giảm tiền hàng. Chỉ với `subtotalVnd = 200_000` và `shippingFeeVnd = 50_000`, kết quả ban đầu là **230.000 VND**, kết quả mới là **225.000 VND**.

Một phiên bản giữ đúng quy tắc ban đầu:

~~~typescript
function calculateTotalAfterItemDiscountVnd(
  subtotalVnd: number,
  shippingFeeVnd: number
): number {
  const discountedSubtotalVnd = Math.round(subtotalVnd * 0.9);
  return discountedSubtotalVnd + shippingFeeVnd;
}
~~~

Ví dụ cho thấy tên tốt **không chứng minh code đúng**; cần test và kiểm tra ngữ nghĩa trước/sau.

### Bài tập C — Có nên trích hàm không?

Một hàm chỉ có:

~~~typescript
function isEmptyCart(cart: { lines: OrderLine[] }): boolean {
  return cart.lines.length === 0;
}
~~~

Nếu điều kiện này xuất hiện duy nhất một lần trong `checkout` và người đọc hiểu rõ ngay, có thể dùng trực tiếp `cart.lines.length === 0`. Nếu “giỏ hàng được coi là rỗng” là **quy tắc miền** phức tạp hơn (ví dụ bỏ qua dòng đã hủy), hàm `isCartEmpty()` lại có thể là ranh giới phù hợp. **Quy tắc nghiệp vụ và lợi ích đọc hiểu** quan trọng hơn độ dài của helper.

## 12. Checklist trước khi hoàn thành Extract Function

- [ ] Mỗi hàm con có **một ý định có thể diễn đạt bằng tên**; không chỉ tên `stepN`.
- [ ] Phương thức chính nói được **trình tự xử lý** ở một cấp trừu tượng tương đối nhất quán.
- [ ] Tham số, dữ liệu trả về và trạng thái bị thay đổi đều rõ; không vô tình tạo phụ thuộc ẩn.
- [ ] Các hàm tính toán thuần không âm thầm làm IO hoặc sửa trạng thái bên ngoài.
- [ ] Điều kiện biên, thứ tự `if`, thời điểm làm tròn và giá trị trả về được giữ nguyên.
- [ ] Thứ tự `await`, số lần gọi dependency, dữ liệu ghi và hành vi ngoại lệ vẫn đúng.
- [ ] Các test có ý nghĩa và bước typecheck/build liên quan đã được chạy hoặc có kế hoạch xác minh.
- [ ] Tên mới phản ánh **nghiệp vụ và hợp đồng thực tế**, không chỉ mô tả cú pháp.
- [ ] Không gộp nhầm các quy tắc có ý nghĩa khác nhau chỉ vì code tương tự.
- [ ] Lợi ích của từng hàm mới lớn hơn chi phí điều hướng, coupling và tham số tăng thêm.

**Điều cần nhớ:** Extract Function/Method thành công khi giúp người đọc thấy **ý định của từng bước**, biết **nơi cần sửa** và có thể **kiểm chứng hành vi vẫn đúng**. Với Long Method, câu hỏi hữu ích không phải “tách thành bao nhiêu hàm?” mà là “các trách nhiệm nào có thể được gọi đúng tên và có ranh giới đủ rõ để thay đổi an toàn?”. Đặt tên theo ý định, khóa hành vi bằng test và dừng khi luồng đã dễ hiểu hơn là cách refactoring có cơ sở, thay vì chỉnh sửa máy móc.
