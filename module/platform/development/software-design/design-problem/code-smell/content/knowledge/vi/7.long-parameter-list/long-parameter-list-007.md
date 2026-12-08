# Tách thao tác hoặc điều chỉnh trách nhiệm để giảm tham số

Một hàm nhận chín tham số chưa chắc đã sai. Nhưng khi mỗi nơi gọi phải nhớ thứ tự `customerId`, `email`, `tier`, `lines`, `zone`, `locale` và ba đối tượng hạ tầng, việc đọc code và thay đổi quy tắc sẽ tốn công. Tình huống càng đáng lo khi một số tham số chỉ dùng để tính giá, một số chỉ phục vụ gửi email, còn một số là dependency của thao tác lưu trữ. Đó có thể là **Long Parameter List**: danh sách tham số dài làm lộ ranh giới trách nhiệm chưa phù hợp.

Bài học thuộc chương **Danh sách tham số dài** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong phạm vi module, người học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery và các dấu hiệu liên quan; kiểm chứng bằng ngữ cảnh, test, chỉ số, rồi chọn refactoring phù hợp. Chủ đề này nhấn mạnh một quyết định thiết kế: **giảm số tham số bằng cách tách thao tác hoặc điều chỉnh nơi sở hữu trách nhiệm**, không chỉ giấu một danh sách dài trong đối tượng `params`.

Sau bài này, bạn có thể:

1. Nhận ra khi nào một danh sách tham số đang làm tăng chi phí hiểu, kiểm thử và thay đổi mã.
2. Phân nhóm tham số theo **ý định sử dụng**, **dữ liệu nghiệp vụ** và **dependency kỹ thuật**.
3. Chọn giữa **Extract Function**, **Split Phase**, **Introduce Parameter Object**, **Preserve Whole Object**, **Move Method** và **Replace Parameter with Query** dựa trên nguyên nhân.
4. Bảo toàn hành vi, thứ tự side effect và hợp đồng API khi chuyển từ nhiều tham số rời rạc sang các ranh giới rõ hơn.
5. Nhận diện những trường hợp giảm số lượng tham số trên bề mặt nhưng làm **coupling** và sự phụ thuộc ẩn tăng lên.

## 1. Long Parameter List nói lên điều gì?

**Long Parameter List** là code smell xuất hiện khi một hàm, constructor hoặc phương thức yêu cầu nhiều đầu vào khiến người dùng khó hiểu **mỗi tham số có ý nghĩa gì, tham số nào đi cùng nhau, tham số nào thuộc trách nhiệm của hàm**. Nó có thể phản ánh một trong các tình huống sau:

- **Một thao tác làm quá nhiều việc:** hàm vừa tính giá, lưu đơn và gửi thông báo, nên nhận dữ liệu riêng của từng bước.
- **Một khái niệm bị xé thành nhiều giá trị:** `street`, `city`, `postalCode` và `country` thường cùng mô tả một `Address`.
- **Một đối tượng bị giải cấu trúc không cần thiết:** nơi gọi đã có `customer` nhưng phải truyền `customer.id`, `customer.email`, `customer.tier` sang hàm sử dụng cả ba.
- **Dependency được truyền lặp lại qua nhiều tầng:** `repository`, `mailer`, `clock`, `logger` chạy qua các hàm dù chỉ một tầng cần dùng.
- **Các cờ điều khiển làm API khó đọc:** `create(data, true, false, true)` buộc người gọi tra cứu ý nghĩa từng boolean; nhiều cờ còn có thể tạo các chế độ hoạt động khác nhau trong cùng một hàm.

Không có ngưỡng thống nhất kiểu “từ năm tham số trở lên là smell”. Bốn giá trị primitive cùng kiểu, không có tên ở nơi gọi, đôi khi khó hiểu hơn tám tham số có ngữ nghĩa rõ trong một thuật toán số học chuyên biệt.

### 1.1. Đánh giá chất lượng tham số, không chỉ đếm

| Câu hỏi | Tín hiệu cần điều tra | Điều chưa thể kết luận |
| --- | --- | --- |
| Người gọi có hiểu từng đối số tại call site không? | `process(a, b, true, false)` với các giá trị cùng kiểu | Không phải mọi boolean đều sai; có thể API rất rõ và cục bộ |
| Có những nhóm tham số luôn được truyền cùng nhau không? | `customerId, email, tier` xuất hiện lặp lại ở nhiều call site | Chưa chắc phải tạo class; có thể dùng value object hoặc dữ liệu gốc |
| Có tham số chỉ dùng ở một nhánh xử lý không? | `email` chỉ dùng khi gửi biên nhận, `locale` chỉ dùng khi render | Có thể cần tách thao tác hoặc thiết kế lại API |
| Tham số đại diện cho trách nhiệm của thành phần khác không? | Chính sách giá nhận đường dẫn file và SMTP client | Có thể đang sai ranh giới trách nhiệm |
| Các biến có thể suy ra từ cùng một nguồn không? | Truyền `customer` cùng `customerId` | Có thể có dữ liệu thừa hoặc không nhất quán |
| Danh sách tham số thay đổi thường xuyên không? | Thêm một cờ làm sửa hàng chục nơi gọi | Có thể là dấu hiệu API thiếu ổn định hoặc trách nhiệm đang lan rộng |

**Nguyên tắc:** Khi đề xuất refactoring, cần nói rõ *tại sao* hàm nhận quá nhiều thứ. Nếu chỉ thay `f(a, b, c, d)` thành `f(options)` mà `options` vẫn là túi chứa mọi thứ, độ phức tạp có thể chỉ chuyển từ chữ ký hàm sang nơi khác.

## 2. Nhìn danh sách tham số như một bản đồ trách nhiệm

Đối với một hàm đáng nghi, hãy ghi mỗi tham số vào một trong những nhóm có thể giải thích được:

| Nhóm | Ví dụ | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Dữ liệu đầu vào của use case** | `lines`, `deliveryZone` | Những giá trị này có cùng nằm trong một yêu cầu nghiệp vụ không? |
| **Thuộc tính của cùng một thực thể** | `customerId`, `customerEmail`, `customerTier` | Nên giữ nguyên `Customer` hoặc một snapshot phù hợp thay vì xé nhỏ không? |
| **Cấu hình của một chính sách** | `discountRate`, `minimumPoints` | Những giá trị này là dữ liệu của policy hay tham số thay đổi theo mỗi lời gọi? |
| **Đầu vào chỉ cho một pha** | `recipientEmail` dùng khi gửi thông báo | Có cần tách pha hoặc chuyển vào tác vụ phù hợp hơn không? |
| **Dependency kỹ thuật** | `inventory`, `orders`, `receipts` | Có một thành phần điều phối ổn định nên sở hữu các dependency này không? |
| **Trạng thái môi trường** | `clock`, `locale`, `requestContext` | Đây là input được chủ động kiểm soát hay một dependency ẩn cần thể hiện rõ? |

Đây không phải bảng phân loại cố định. Ví dụ, `locale` có thể thuộc yêu cầu tạo biên nhận nhưng không liên quan tới định giá; `clock` có thể là dependency được inject để test. Điều quan trọng là **ai cần thông tin nào để thực hiện hành vi nào**.

## 3. Ví dụ trước refactoring: checkout có chín tham số

Giả sử một use case thương mại điện tử áp dụng quy tắc đơn giản: khách hạng `GOLD` được giảm 10% tiền hàng, giao vùng `REMOTE` cộng 50.000 VND. Checkout phải giữ hàng, lưu đơn rồi gửi biên nhận theo thứ tự. Ví dụ dùng số nguyên VND, không xét thuế hoặc coupon, và giả định giá/số lượng đã được kiểm chứng từ nguồn đáng tin cậy ở ranh giới thích hợp.

Các kiểu hợp đồng:

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";
type DeliveryZone = "LOCAL" | "REMOTE";
type ReceiptLocale = "vi" | "en";

type OrderLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type OrderReceipt = {
  orderId: string;
  totalVnd: number;
};

interface InventoryPort {
  reserve(lines: OrderLine[]): Promise<void>;
}

interface OrderStore {
  save(data: {
    customerId: string;
    lines: OrderLine[];
    totalVnd: number;
  }): Promise<string>;
}

interface ReceiptPort {
  send(data: {
    orderId: string;
    email: string;
    locale: ReceiptLocale;
    totalVnd: number;
  }): Promise<void>;
}
~~~

Phiên bản ban đầu:

~~~typescript
async function submitOrder(
  customerId: string,
  customerEmail: string,
  customerTier: CustomerTier,
  lines: OrderLine[],
  deliveryZone: DeliveryZone,
  locale: ReceiptLocale,
  inventory: InventoryPort,
  orders: OrderStore,
  receipts: ReceiptPort
): Promise<OrderReceipt> {
  if (lines.length === 0) {
    throw new Error("Cart is empty");
  }

  const subtotalVnd = lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd = customerTier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
  const totalVnd = discountedVnd +
    (deliveryZone === "REMOTE" ? 50_000 : 0);

  await inventory.reserve(lines);
  const orderId = await orders.save({
    customerId, lines, totalVnd
  });
  await receipts.send({
    orderId,
    email: customerEmail,
    locale,
    totalVnd
  });
  return { orderId, totalVnd };
}
~~~

Ở một nơi gọi, chữ ký có thể dẫn đến:

~~~typescript
const result = await submitOrder(
  "customer-42",
  "user@example.test",
  "GOLD",
  cartLines,
  "REMOTE",
  "vi",
  inventory,
  orders,
  receipts
);
~~~

Hàm này có ít nhất **ba nhóm ý định**: tính giá dựa trên thông tin khách/giỏ hàng, điều phối lưu đơn với tồn kho, và gửi biên nhận theo email/ngôn ngữ. Để thêm một yêu cầu biên nhận, ta phải sửa chữ ký của toàn bộ hàm checkout dù chính sách giá không cần biết. Ngược lại, khi đổi quy tắc chiết khấu, reviewer lại phải xem code gửi email và lưu đơn trong cùng phương thức.

**Không nên kết luận chỉ dựa trên chín tham số:** cần xác minh `submitOrder` có phải API cục bộ, được gọi ở bao nhiêu nơi, có hợp đồng ổn định chưa và hệ thống có cần duy trì các bước trong cùng một transaction không. Nhưng việc các tham số phục vụ **những phần khác nhau** đã cung cấp lý do cụ thể để xem xét điều chỉnh trách nhiệm.

### 3.1. Đọc từng tham số để biết nên đưa về đâu

| Tham số | Đang phục vụ bước nào? | Hướng tổ chức ứng viên |
| --- | --- | --- |
| `customerId`, `customerEmail`, `customerTier` | Lưu đơn, gửi biên nhận, tính ưu đãi | Một `CustomerSnapshot` chứa dữ liệu liên quan |
| `lines`, `deliveryZone` | Đầu vào đơn hàng và định giá | `CheckoutCommand` và phần nhập cho hàm định giá |
| `locale` | Chỉ phục vụ biên nhận | Trong yêu cầu checkout hoặc đối tượng `ReceiptRequest` |
| `inventory`, `orders`, `receipts` | Các thao tác có side effect | Dependency của `CheckoutService`/application service, nếu có vòng đời phù hợp |

Không nhất thiết tạo bốn lớp mới. Có thể bắt đầu bằng **một hàm tính giá thuần** và **một command diễn đạt yêu cầu**; để service nhận dependency ở constructor là quyết định bổ sung về vòng đời và trách nhiệm.

## 4. Sau refactoring: tách tính giá và đặt dependency ở tầng điều phối

Ở thiết kế này, `CustomerSnapshot` mang các dữ liệu về khách hàng cần cho checkout. `CheckoutCommand` diễn đạt một yêu cầu cụ thể. Phép tính giá chỉ nhận đầu vào định giá, không nhận email hoặc các dependency IO.

### 4.1. Tạo các kiểu theo khái niệm nghiệp vụ

~~~typescript
type CustomerSnapshot = {
  id: string;
  email: string;
  tier: CustomerTier;
};

type CheckoutCommand = {
  customer: CustomerSnapshot;
  lines: OrderLine[];
  deliveryZone: DeliveryZone;
  locale: ReceiptLocale;
};

type QuoteInput = {
  lines: OrderLine[];
  tier: CustomerTier;
  deliveryZone: DeliveryZone;
};
~~~

Những kiểu này **không chỉ tồn tại để giảm số lượng đối số**. `CheckoutCommand` biểu diễn một thông điệp nghiệp vụ có thể được validate và test; `QuoteInput` xác định phần dữ liệu mà chính sách giá cần. `CustomerSnapshot` biểu diễn dữ liệu khách ở một thời điểm, tránh việc truyền ba thuộc tính riêng rẽ rồi gắn nhầm khách này với email của khách khác.

Trong hệ thống thật, cần phân biệt **snapshot dùng cho use case** với một domain entity có hành vi và bất biến. Không được tin các thuộc tính nhạy cảm như `tier` hoặc `unitPriceVnd` chỉ vì client gửi trong JSON; server phải lấy/kiểm chứng từ nguồn được phép.

### 4.2. Tính giá bằng hàm thuần

~~~typescript
function quoteTotalVnd(input: QuoteInput): number {
  const subtotalVnd = input.lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd = input.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;

  return discountedVnd +
    (input.deliveryZone === "REMOTE" ? 50_000 : 0);
}
~~~

`quoteTotalVnd` chỉ phụ thuộc ba dữ liệu liên quan trực tiếp đến định giá. Nó không biết mã đơn, email, locale, inventory, database hay cơ chế gửi biên nhận. Dấu hiệu tích cực không phải “3 tham số biến thành 1”, mà là **bỏ các phụ thuộc không phục vụ trách nhiệm định giá**.

### 4.3. Service nhận dependency theo vòng đời thích hợp

~~~typescript
class CheckoutService {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly orders: OrderStore,
    private readonly receipts: ReceiptPort
  ) {}

  async submit(command: CheckoutCommand): Promise<OrderReceipt> {
    if (command.lines.length === 0) {
      throw new Error("Cart is empty");
    }

    const totalVnd = quoteTotalVnd({
      lines: command.lines,
      tier: command.customer.tier,
      deliveryZone: command.deliveryZone
    });

    await this.inventory.reserve(command.lines);
    const orderId = await this.orders.save({
      customerId: command.customer.id,
      lines: command.lines,
      totalVnd
    });
    await this.receipts.send({
      orderId,
      email: command.customer.email,
      locale: command.locale,
      totalVnd
    });
    return { orderId, totalVnd };
  }
}
~~~

Nơi gọi trở thành:

~~~typescript
const checkout = new CheckoutService(
  inventory, orders, receipts
);

const result = await checkout.submit({
  customer: {
    id: "customer-42",
    email: "user@example.test",
    tier: "GOLD"
  },
  lines: cartLines,
  deliveryZone: "REMOTE",
  locale: "vi"
});
~~~

Constructor vẫn có **ba dependency**; chúng không biến mất khỏi hệ thống. Tuy nhiên, người gọi use case không cần truyền lại cùng các dependency khi xử lý từng đơn. Cần xem **vòng đời**: nếu inventory/transaction/tenant context thay đổi theo mỗi request, inject chúng ở một singleton tùy tiện có thể gây chia sẻ trạng thái sai. Khi đó, dùng một factory theo request, context tường minh hoặc cách quản lý scope phù hợp sẽ an toàn hơn.

### 4.4. Kết quả thực chất thay đổi ở đâu?

| Trước | Sau | Lợi ích có thể kiểm chứng |
| --- | --- | --- |
| Hàm gồm dữ liệu khách, giỏ hàng và ba dependency | `CheckoutCommand` là đầu vào nghiệp vụ; service sở hữu ports | Nơi gọi use case ít chi tiết hạ tầng hơn |
| Tính tiền cùng với thao tác gửi mail/lưu đơn | `quoteTotalVnd` là hàm thuần | Test giá không cần tạo fake inventory hoặc mailer |
| Ba thuộc tính khách được truyền riêng | Một `CustomerSnapshot` gắn chúng lại theo khái niệm | Giảm nguy cơ ghép nhầm các thuộc tính từ nguồn khác nhau |
| Một hàm phải đổi khi chi tiết định giá hay format thông báo đổi | Các bước có ranh giới rõ | Dễ định vị nơi sửa, giới hạn phạm vi review |

Với ví dụ này, **hợp đồng hành vi cần giữ** là: giỏ rỗng ném `"Cart is empty"` trước mọi IO; quy tắc 10% áp dụng lên subtotal trước phí giao; thứ tự `reserve → save → send`; dữ liệu được gửi và `OrderReceipt` trả về không đổi. Việc đổi cấu trúc không mặc nhiên giải quyết transaction, retry hoặc dữ liệu không đáng tin cậy.

## 5. Khi phải tách thao tác thay vì gom tham số

Một trường hợp khó hơn là hàm **thật sự làm hai việc** mà mỗi việc cần các tham số rất khác nhau. Ví dụ, một hàm `generateAndEmailRevenueReport` nhận dữ liệu báo cáo, tháng, định dạng, người nhận, storage, email adapter và cấu hình trình bày. Nếu có thể **tạo báo cáo mà chưa gửi**, hoặc **gửi báo cáo đã tạo**, ranh giới có thể nên được tách thành hai thao tác:

~~~typescript
type RevenueRow = {
  day: string;
  amountVnd: number;
};

type ReportDocument = {
  fileName: string;
  body: string;
};

function renderRevenueCsv(
  month: string,
  rows: RevenueRow[]
): ReportDocument {
  const body = [
    "day,amountVnd",
    ...rows.map(row => row.day + "," + row.amountVnd)
  ].join("\n");
  return { fileName: "revenue-" + month + ".csv", body };
}

interface ReportStorage {
  put(document: ReportDocument): Promise<string>;
}

interface ReportNotification {
  sendLink(email: string, link: string): Promise<void>;
}

class ReportPublisher {
  constructor(
    private readonly storage: ReportStorage,
    private readonly notification: ReportNotification
  ) {}

  async publish(
    document: ReportDocument,
    recipientEmail: string
  ): Promise<void> {
    const link = await this.storage.put(document);
    await this.notification.sendLink(recipientEmail, link);
  }
}
~~~

Mỗi thao tác có trách nhiệm rõ: `renderRevenueCsv` biến dữ liệu thành tài liệu; `ReportPublisher.publish` lưu tài liệu và gửi liên kết. Caller có thể quyết định khi nào gửi:

~~~typescript
const document = renderRevenueCsv("2026-12", revenueRows);
await reportPublisher.publish(document, "finance@example.test");
~~~

Đây là minh họa về **Extract Function/Split Phase** và tổ chức nơi sở hữu dependency. Kết quả là không cần truyền `recipientEmail` hoặc SMTP adapter cho hàm render CSV, đồng thời không cần truyền tập hàng doanh thu hoặc quy tắc cột cho hàm gửi.

**Giới hạn:** Nếu trước đó thao tác tạo-và-gửi có một transaction, bảo đảm idempotency hoặc quy trình audit chung, việc tách hai lời gọi công khai có thể làm phát sinh khoảng trạng thái trung gian. Khi đó, có thể giữ **một phương thức điều phối cấp cao** gọi hai thao tác bên trong, thay vì để client tự sắp xếp. Giảm tham số không phải lý do để làm yếu bất biến nghiệp vụ.

## 6. Khi nên điều chỉnh trách nhiệm thay vì thêm parameter object

Các kỹ thuật sau xử lý những nguyên nhân khác nhau. Chọn kỹ thuật nào phụ thuộc thông tin bạn xác minh được.

| Kỹ thuật | Nên cân nhắc khi | Ví dụ | Bẫy cần tránh |
| --- | --- | --- | --- |
| **Extract Function / Split Phase** | Một hàm làm nhiều bước với các nhóm dữ liệu tách biệt | Tính giá riêng, lưu và gửi sau | Di chuyển sai thứ tự side effect, phá transaction |
| **Introduce Parameter Object** | Một nhóm giá trị thực sự tạo thành một khái niệm đi cùng nhau | `MoneyRange`, `CheckoutCommand`, `DeliveryAddress` | Tạo `Options` với hàng chục field không liên quan |
| **Preserve Whole Object** | Caller đã có một đối tượng, callee thực sự cần nhiều thuộc tính cùng đối tượng đó | `quote(customer)` thay cho ba thuộc tính khách | Khiến hàm phụ thuộc toàn bộ entity chỉ để đọc một giá trị |
| **Move Method** | Hành vi đang ở sai nơi so với dữ liệu/bất biến nó sở hữu | Đưa `canUseGoldDiscount` về policy hoặc domain object thích hợp | Chuyển sang đối tượng chỉ vì dùng nhiều field của nó |
| **Replace Parameter with Query** | Giá trị có thể lấy an toàn từ một nguồn ổn định đã nằm trong phạm vi phù hợp | Lấy `customer.id` từ `customer` thay vì truyền cả hai | Đọc trạng thái thay đổi, gây IO ẩn hoặc sai snapshot |
| **Đưa dependency vào thành phần sở hữu** | Các port phục vụ cùng use case và có vòng đời rõ | `CheckoutService` sở hữu `InventoryPort`, `OrderStore` | Singleton giữ dữ liệu/request-scoped dependency sai cách |

### 6.1. Introduce Parameter Object có ý nghĩa khi nào?

Ví dụ:

~~~typescript
// Bốn thuộc tính cùng mô tả địa chỉ giao hàng.
function calculateShipping(
  street: string,
  city: string,
  postalCode: string,
  country: string
): number {
  // Minh họa chữ ký, chưa triển khai chính sách tính phí.
  throw new Error("Not implemented");
}

type ShippingAddress = {
  street: string;
  city: string;
  postalCode: string;
  country: string;
};

function calculateShippingForAddress(
  address: ShippingAddress
): number {
  // Cùng chính sách của calculateShipping sau khi được chuyển đổi.
  throw new Error("Not implemented");
}
~~~

Trong bài này, hai hàm trên là **mẫu chữ ký**, không phải triển khai sử dụng được. Điểm cần nhận diện là `ShippingAddress` có **ý nghĩa nghiệp vụ và các bất biến** riêng: mã bưu chính phải phù hợp quốc gia, địa chỉ có thể cần chuẩn hóa, một số quốc gia không dùng mã bưu chính. Khi có các quy tắc đó, một value object bất biến có thể thích hợp hơn bốn chuỗi rời rạc.

Không nên tạo `ShippingAddress` chỉ vì muốn biến “4 tham số thành 1” nếu các giá trị không cùng một khái niệm hoặc luôn biến đổi độc lập. Không gom các dependency như `clock`, `mailer`, `repository` cùng dữ liệu nghiệp vụ vào một `GeneralParams` vô nghĩa.

### 6.2. Preserve Whole Object và quyền truy cập dữ liệu

Giả sử đã có:

~~~typescript
type CustomerProfile = {
  id: string;
  tier: CustomerTier;
  points: number;
};

function qualifiesForGoldDiscount(
  tier: CustomerTier,
  points: number
): boolean {
  return tier === "GOLD" && points >= 500;
}

const isEligible = qualifiesForGoldDiscount(
  customer.tier, customer.points
);
~~~

Nếu logic thuộc về một policy làm việc với thông tin khách, có thể đổi thành:

~~~typescript
function qualifiesCustomerForGoldDiscount(
  customer: Pick<CustomerProfile, "tier" | "points">
): boolean {
  return customer.tier === "GOLD" && customer.points >= 500;
}

const isEligible = qualifiesCustomerForGoldDiscount(customer);
~~~

Hàm mới nhận một hình dạng dữ liệu cần thiết, không bắt buộc phụ thuộc vào toàn bộ entity. Trong ngôn ngữ không có cấu trúc type như TypeScript, có thể định nghĩa một interface/value object nhỏ hoặc dùng entity trực tiếp nếu hợp lý. Đừng ép domain object lộ toàn bộ field khi đáng ra hành vi nên được đóng gói.

### 6.3. Move Method khi nơi sở hữu hành vi bị lệch

Ví dụ chính sách giảm giá **GOLD** thay đổi theo chiến dịch: mức giảm và ngưỡng điểm nên thuộc chính sách, không nhất thiết thuộc `Customer` hay hàm checkout.

~~~typescript
type LoyaltyCustomer = {
  tier: CustomerTier;
  points: number;
};

class GoldDiscountPolicy {
  constructor(
    private readonly minimumPoints: number,
    private readonly discountRate: number
  ) {}

  apply(
    subtotalVnd: number,
    customer: LoyaltyCustomer
  ): number {
    const eligible =
      customer.tier === "GOLD" &&
      customer.points >= this.minimumPoints;
    return eligible
      ? Math.round(subtotalVnd * (1 - this.discountRate))
      : subtotalVnd;
  }
}

const policy = new GoldDiscountPolicy(500, 0.1);
const totalAfterDiscountVnd = policy.apply(
  200_000,
  { tier: "GOLD", points: 500 }
);
// 180_000
~~~

Trong một hệ thống có nhiều chính sách giá, `GoldDiscountPolicy` sở hữu ngưỡng và mức giảm. Caller không phải truyền hai cấu hình đó mỗi lần tính tiền. Nhưng nếu chính sách chỉ có một biểu thức cố định dùng một chỗ, tạo class chỉ để bớt tham số có thể quá mức; một hàm thuần với cấu hình rõ vẫn phù hợp.

Điểm quyết định của **Move Method** là **ai sở hữu quy tắc**, không phải đối tượng nào có nhiều field được đọc nhất. Nếu giảm giá phụ thuộc mùa khuyến mãi, chiến dịch, tenant hoặc phiên bản, đặt tất cả vào `Customer` có thể khiến entity phụ thuộc chính sách bên ngoài và tăng coupling.

### 6.4. Replace Parameter with Query cần điều kiện ổn định

Với `submit(customer, customer.id)`, truyền `customer.id` là dư thừa nếu callee đã nhận `customer` và hai giá trị phải tương ứng. Callee có thể đọc `customer.id` một cách rõ ràng. Nhưng với `submit(customer, exchangeRateSnapshot)`, **tỷ giá snapshot** không thể tự ý bỏ để gọi API lấy tỷ giá mới: thời điểm đọc và tính ổn định của dữ liệu là một phần hợp đồng. Tương tự, truy vấn database ở trong helper chỉ để giảm một tham số có thể tạo IO ẩn, lỗi mới và khó test.

Chỉ bỏ tham số khi giá trị được suy ra **chính xác, ổn định và không thêm side effect đáng kể** trong cùng phạm vi trách nhiệm.

## 7. Làm sao biết sau refactoring đã thật sự tốt hơn?

Giảm số đối số tại một nơi gọi là dấu hiệu dễ thấy, nhưng **chưa đủ**. Một đối tượng `context` chứa 30 field được chuyền qua 12 lớp có thể khiến hệ thống kém minh bạch hơn danh sách tham số ban đầu.

### 7.1. Dấu hiệu tích cực

- **Người gọi hiểu thao tác:** `checkout.submit(command)` nói rõ use case; `quoteTotalVnd(input)` nói rõ phép tính.
- **Mỗi thành phần nhận đúng dữ liệu cần dùng:** hàm giá không biết email; bộ gửi biên nhận không biết công thức khuyến mãi.
- **Đơn vị nghiệp vụ khó bị trộn:** `CustomerSnapshot` gom các thuộc tính cùng khách; `DeliveryAddress` mô tả một địa chỉ có quy tắc riêng.
- **Test cô lập được trách nhiệm:** test giá không mock database; test gửi biên nhận không cần dựng giỏ hàng hoàn chỉnh.
- **Thay đổi có phạm vi rõ:** thêm điều kiện chiết khấu không buộc sửa chữ ký của mọi hàm gửi thông báo.

### 7.2. Dấu hiệu chỉ “giấu” tham số

~~~typescript
type EverythingContext = {
  customerId: string;
  email: string;
  tier: CustomerTier;
  lines: OrderLine[];
  zone: DeliveryZone;
  locale: ReceiptLocale;
  inventory: InventoryPort;
  orders: OrderStore;
  receipts: ReceiptPort;
  // Sau này tiếp tục thêm nhiều field không liên quan...
};

async function processEverything(ctx: EverythingContext) {
  // Chỉ chuyển dữ liệu và dependency vào một túi lớn.
}
~~~

Ở đây chữ ký chỉ còn một tham số nhưng hàm vẫn có quyền đụng tới **mọi dữ liệu và mọi hệ thống**, còn `EverythingContext` khó có một bất biến hoặc trách nhiệm chung. Thêm field mới có thể khiến hàng loạt thành phần phụ thuộc cùng một type; nguy cơ **Large Class/Data Clumps/Shotgun Surgery** vẫn còn.

Một cách đánh giá là xem: “Nếu chức năng định dạng biên nhận đổi, tôi có phải sửa nơi tính tiền không?” Nếu câu trả lời vẫn là có vì mọi thành phần cùng dựa vào `EverythingContext`, refactoring chưa giải quyết đúng nguyên nhân.

### 7.3. Khi giữ nhiều tham số là hợp lý

Không phải mọi chữ ký có 6–8 tham số đều cần thay. Trong các thuật toán thuần chuyên biệt, tham số có thể biểu diễn các chiều toán học độc lập và thường được gọi qua một API ổn định. Ví dụ hàm nội bộ `interpolate(x, x0, x1, y0, y1)` có thể đúng quy ước của đội và dễ kiểm thử hơn khi tạo một đối tượng một lần sử dụng.

Tuy nhiên, nếu caller thường xuyên **nhầm thứ tự những giá trị cùng kiểu** hoặc thuật toán có yêu cầu đơn vị rõ (tọa độ, thời gian, tiền tệ), type có tên hoặc value object vẫn đáng cân nhắc. Quyết định phụ thuộc tần suất sai sót và chi phí sử dụng thực tế.

## 8. Giữ hành vi và API khi thay đổi ranh giới

Refactoring hướng tới giữ **hành vi quan sát được**. Với ví dụ checkout, không chỉ kết quả `totalVnd` mà cả việc ném lỗi, thứ tự gọi, dữ liệu lưu và biên nhận gửi đi đều thuộc hợp đồng.

### 8.1. Bảng test hành vi cần bảo vệ

Với một dòng hàng 2 × 100.000 VND:

| Hạng khách | Vùng giao | Tổng dự kiến | Điều kiện cần kiểm tra |
| --- | --- | ---: | --- |
| STANDARD | LOCAL | **200.000 VND** | Không giảm giá, không cộng phí |
| GOLD | LOCAL | **180.000 VND** | Giảm 10% subtotal |
| GOLD | REMOTE | **230.000 VND** | Giảm 10% trước, cộng 50.000 sau |
| STANDARD | REMOTE | **250.000 VND** | Chỉ cộng phí giao |
| Bất kỳ | Bất kỳ, giỏ rỗng | **Ném lỗi** | Không giữ kho/lưu đơn/gửi biên nhận |

Với tổng tiền có số lẻ, phải kiểm tra **thời điểm làm tròn**, không chỉ các số tròn trong bảng. Nếu một bước tách hàm đổi `Math.round(subtotal * 0.9)` thành `Math.round((subtotal + shippingFee) * 0.9)`, chức năng đã đổi vì phí giao cũng bị giảm.

### 8.2. Test các side effect bằng fake dependencies

Ví dụ dùng Vitest và các kiểu ở mục 3–4. Đoạn sau minh họa một test cho phiên bản `CheckoutService` sau khi chuyển trách nhiệm:

~~~typescript
import { expect, it } from "vitest";

it("tính giá và giữ thứ tự reserve-save-send", async () => {
  const calls: string[] = [];
  const inventory: InventoryPort = {
    reserve: async () => { calls.push("reserve"); }
  };
  const orders: OrderStore = {
    save: async () => {
      calls.push("save");
      return "order-7";
    }
  };
  const receipts: ReceiptPort = {
    send: async data => {
      calls.push("send:" + data.locale);
    }
  };

  const service = new CheckoutService(
    inventory, orders, receipts
  );
  const result = await service.submit({
    customer: {
      id: "customer-42",
      email: "user@example.test",
      tier: "GOLD"
    },
    lines: [{ sku: "sku-1", unitPriceVnd: 100_000, quantity: 2 }],
    deliveryZone: "REMOTE",
    locale: "vi"
  });

  expect(result).toEqual({
    orderId: "order-7",
    totalVnd: 230_000
  });
  expect(calls).toEqual(["reserve", "save", "send:vi"]);
});
~~~

Ngoài test thành công, cần kiểm tra nếu `reserve` lỗi thì `save` và `send` không chạy; nếu `save` lỗi thì `send` không chạy; giỏ rỗng bị từ chối trước mọi IO. Trong hệ thống thật còn phải xét retry, bù trừ hoặc outbox, nhưng đó là **thiết kế giao dịch riêng**, không tự động có được nhờ giảm tham số.

### 8.3. Giữ đường tương thích khi chữ ký được sử dụng bên ngoài

Nếu `submitOrder` cũ là API đang được các module hoặc client khác gọi, có thể cần một **adapter tạm thời** trong giai đoạn migration:

~~~typescript
// Phác thảo adapter giữ chữ ký cũ trong thời gian chuyển đổi.
async function submitOrderLegacy(
  customerId: string,
  customerEmail: string,
  customerTier: CustomerTier,
  lines: OrderLine[],
  deliveryZone: DeliveryZone,
  locale: ReceiptLocale,
  inventory: InventoryPort,
  orders: OrderStore,
  receipts: ReceiptPort
): Promise<OrderReceipt> {
  const service = new CheckoutService(inventory, orders, receipts);
  return service.submit({
    customer: {
      id: customerId,
      email: customerEmail,
      tier: customerTier
    },
    lines,
    deliveryZone,
    locale
  });
}
~~~

Adapter giữ hình dạng lời gọi cũ trong khi code mới chuyển dần sang `CheckoutService`. Với thư viện công khai, cần tính tới **semver, deprecation, tên export, cách resolve module, type definitions** và lịch loại bỏ adapter. Với API HTTP, thay đổi từ nhiều query parameter sang JSON object có thể là **thay đổi giao thức** cần migration độc lập. Một lớp wrapper chỉ có ý nghĩa nếu nó thực sự bảo toàn hợp đồng và có kế hoạch kết thúc rõ.

### 8.4. Những khác biệt tưởng nhỏ nhưng có thể làm đổi hành vi

| Rủi ro | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| **Thứ tự đối số** | Hai chuỗi `customerId` và `email` bị đảo khi chuyển đổi | Test dữ liệu ghi và dữ liệu gửi |
| **Giá trị mặc định/optional** | `undefined` khác `null`; object mới bổ sung default không như cũ | Test các đường gọi thiếu tham số, typecheck |
| **Snapshot vs truy vấn lại** | Chính sách giá đọc tier mới ở giữa checkout | Test ngữ cảnh thay đổi dữ liệu; làm rõ thời điểm chốt |
| **Thứ tự và số lần IO** | Lưu đơn trước khi giữ tồn kho; gửi hai lần | Fake dependencies ghi nhận call sequence và count |
| **Cách làm tròn** | Chiết khấu tính trên cả phí giao | Test số biên và các giá trị có phần thập phân |
| **Vòng đời dependency** | Singleton giữ transaction object của request cũ | Test request song song, kiểm tra DI scope |
| **Đối tượng mutable** | Một nơi sửa `CheckoutCommand.lines` sau khi quote | Xem immutability, copy/snapshot khi cần |
| **Hợp đồng công khai** | Đổi tên export, đường dẫn module, JSON field | Consumer tests, build và đánh giá tương thích |

## 9. Quy trình chọn và thực hiện refactoring

Một quy trình thực dụng giúp tránh quyết định vội:

1. **Đọc hợp đồng và nơi gọi.** Ghi số lượng call site, cách sử dụng từng tham số, các ràng buộc API và hành vi hiện tại.
2. **Vẽ bản đồ phụ thuộc tham số.** Nhóm dữ liệu nào chỉ dùng cho tính giá, nhóm nào cho gửi email, nhóm nào là dependency hạ tầng?
3. **Xác định nguyên nhân chính.** Hàm làm nhiều thao tác, dữ liệu bị xé nhỏ, hay hành vi ở sai đối tượng? Chọn một giả thuyết có thể kiểm chứng.
4. **Khóa hành vi bằng test.** Test biên nghiệp vụ, exception, dữ liệu ghi và thứ tự side effect có ý nghĩa.
5. **Tách phần thuần trước khi dời IO khi phù hợp.** Ví dụ trích `quoteTotalVnd` thành hàm nhận input đúng phạm vi, giữ nguyên công thức ban đầu.
6. **Điều chỉnh nơi sở hữu.** Tạo command/value object nếu là khái niệm thật; chuyển dependency theo vòng đời hợp lý; chỉ Move Method khi ranh giới miền rõ.
7. **Di chuyển call site có kiểm soát.** Nếu public API cần giữ, dùng adapter/deprecation có thời hạn; xác minh nơi gọi động và config ngoài type system.
8. **Chạy typecheck/test phù hợp và xem diff.** So sánh giá trị trả về, thứ tự side effect, cách ném lỗi và dữ liệu truyền xuống.
9. **Đo lại tác dụng.** Một thay đổi về ưu đãi có còn kéo theo sửa chữ ký của hàm gửi email? Test giá có còn cần mock inventory không?

Không nhất thiết phải thực hiện mọi kỹ thuật ở cùng một PR. Khi rủi ro cao, hãy chia thành các thay đổi nhỏ có thể review và quy về một nguyên nhân cụ thể.

## 10. Kết hợp với các code smell khác

Long Parameter List thường là **dấu hiệu bề mặt** của ranh giới trách nhiệm chưa hợp lý, nên có thể xuất hiện cùng những smell khác trong module.

| Smell liên quan | Mối liên hệ có thể gặp | Kiểm chứng trước khi refactor |
| --- | --- | --- |
| **Long Method** | Hàm nhiều pha cần các nhóm dữ liệu riêng | Các bước có thể đặt tên và bảo toàn thứ tự không? |
| **Large Class** | Constructor nhận rất nhiều dependency do lớp xử lý quá nhiều nghiệp vụ | Có nhiều lý do thay đổi độc lập không, hay chỉ là orchestrator? |
| **Duplicate Code** | Các nơi gọi phải lặp lại đoạn ghép `customerId, email, tier` hoặc tính giá | Có cùng tri thức nghiệp vụ cần tập trung hóa không? |
| **Feature Envy** | Hàm nhận nhiều field của một entity để tự quyết định hành vi của entity đó | Quy tắc thực sự thuộc entity hay policy nào? |
| **Shotgun Surgery** | Mỗi lần thêm tham số phải sửa nhiều lớp trung gian chỉ để truyền tiếp | Các lớp trung gian có thật sự dùng dữ liệu ấy không? |

Ví dụ, năm lớp liên tiếp đều nhận `customerId, email, tier` rồi chỉ truyền nguyên vẹn xuống lớp cuối có thể là dấu hiệu **data clumps** hoặc **pass-through parameters**. Nhưng nếu dữ liệu là một snapshot cần giữ xuyên transaction, cần xác nhận thiết kế snapshot trước khi chuyển sang đọc lại từ database.

Không nên coi “constructor dài” là bằng chứng đương nhiên của **Large Class**: thành phần điều phối có thể cần nhiều port hợp lệ. Cũng không nên tự chuyển logic sang `Customer` chỉ vì hàm dùng nhiều field của khách; đó có thể là một chính sách khuyến mãi có ranh giới riêng.

## 11. Luyện nhận diện và chọn giải pháp

Với mỗi tình huống, hãy chỉ ra **vấn đề nằm ở thao tác, dữ liệu hay nơi sở hữu trách nhiệm**; sau đó chọn hướng refactor có thể kiểm chứng.

### Tình huống A — Hai pha độc lập trong một hàm

`buildAndUploadCsv(rows, month, columnOrder, destination, storage, logger)` vừa biến dữ liệu thành CSV, vừa upload file. Nhiều màn hình chỉ muốn xem trước CSV mà không upload.

**Gợi ý:** Hai pha `renderCsv` và `uploadCsv` có ý định, input và side effect khác nhau. Trích phần render thuần và để một orchestration method gọi tiếp phần upload nếu nghiệp vụ vẫn cần một hành động xuyên suốt. Test định dạng CSV riêng; test thứ tự lưu và log riêng. Việc tách giúp các caller chỉ dùng phần cần thiết, không bắt họ truyền `storage` khi chỉ preview.

### Tình huống B — Nhóm tham số thuộc một khái niệm

`shipOrder(orderId, street, city, postalCode, country, courier)` được gọi ở 18 nơi, còn các trường địa chỉ luôn đi cùng nhau.

**Gợi ý:** Xem `ShippingAddress` có bất biến/đời sống riêng không rồi cân nhắc **Introduce Parameter Object**. Có thể giữ `orderId` và `courier` độc lập vì chúng phục vụ hai vai trò khác. Việc gom cả `courier` vào `ShippingAddress` chỉ để chữ ký còn hai tham số sẽ sai ý nghĩa.

### Tình huống C — Hàm nhận dữ liệu có thể suy ra

`calculateTotals(order, order.customerId, order.currency)` nhận `order` và hai thuộc tính đã có trong `order`.

**Gợi ý:** Nếu `order.customerId` và `order.currency` là snapshot bất biến và luôn phải khớp, xem xét **Replace Parameter with Query/Preserve Whole Object**. Nếu tham số currency cố ý là **đồng tiền mục tiêu** để chuyển đổi, nó không tương đương `order.currency`; bỏ nó sẽ làm sai chức năng. Phải hỏi ý nghĩa trước khi giảm tham số.

### Tình huống D — Cờ điều khiển che nhiều thao tác

`processInvoice(invoice, true, false, true, mailer, storage)` có cờ `previewOnly`, `persist` và `notifyCustomer`. Một số tổ hợp cờ không hợp lệ.

**Gợi ý:** Trước tiên xác định các **hành động hợp lệ của nghiệp vụ**. Có thể tách `previewInvoice` và `issueInvoice` hoặc định nghĩa một kiểu command có ý nghĩa cho các chế độ được phép. Thay ba boolean bằng `{ previewOnly, persist, notifyCustomer }` giúp đọc hơn một chút nhưng vẫn cho phép tổ hợp trạng thái sai nếu không có ràng buộc.

### Tình huống E — Tham số kỹ thuật xuyên nhiều tầng

`createReceipt(order, customer, template, locale, logger, db, mailer)` được gọi trong một application service đã sở hữu `db`, `mailer` và `logger`.

**Gợi ý:** Kiểm tra `createReceipt` đang **render nội dung** hay **gửi biên nhận**. Nếu chỉ render, nó không nên biết database và mailer. Nếu nó điều phối gửi, có thể là một `ReceiptSender` với dependency được quản lý đúng scope. Tránh kéo mọi port vào một `ReceiptContext` truyền qua nhiều tầng.

### Tình huống F — Nhiều tham số nhưng không nhất thiết cần sửa

Một thuật toán nội bộ `solveAffineTransform(a, b, c, d, tx, ty)` được dùng ở một nơi, đi kèm tài liệu toán học và test tốt, các giá trị đều có đơn vị và vai trò rõ.

**Gợi ý:** Chưa đủ bằng chứng để refactor. Nếu call site bắt đầu có lỗi đảo hệ số hoặc API được mở rộng, một cấu trúc `AffineTransform` có thể hữu ích. Quyết định xuất phát từ chi phí thay đổi và đọc hiểu thực tế, không phải máy móc áp ngưỡng sáu tham số.

## 12. Checklist trước khi chốt refactoring

- [ ] Đã tìm hiểu **vì sao** hàm có nhiều tham số, thay vì chỉ đếm chúng?
- [ ] Đã tách được tham số theo **pha xử lý, khái niệm nghiệp vụ và dependency**?
- [ ] Nếu tách thao tác, mỗi thao tác mới có **một mục tiêu và hợp đồng rõ**?
- [ ] Nếu tạo parameter object, nó có **ý nghĩa và bất biến**, không phải một túi `params` tùy tiện?
- [ ] Nếu chuyển method, đối tượng nhận có **sở hữu quy tắc** thực sự không?
- [ ] Nếu bỏ một tham số để tự truy vấn, giá trị mới có giữ **cùng snapshot và semantics** không?
- [ ] Dependency được đặt ở scope đúng, không tạo trạng thái chia sẻ hoặc IO ẩn?
- [ ] Các trường hợp biên, thứ tự side effect, exception và giá trị trả về được test?
- [ ] API công khai, import, serialization và các call site được chuyển đổi có kiểm soát?
- [ ] Số tham số có thể giảm, nhưng **coupling và phạm vi thay đổi** có giảm thật không?

**Điều cần nhớ:** Long Parameter List thường là lời nhắc xem lại **ranh giới trách nhiệm**. Khi một hàm thực hiện nhiều công việc, hãy tách những thao tác có ý định riêng; khi một tập dữ liệu thuộc cùng một khái niệm, hãy biểu diễn khái niệm đó; khi hành vi nằm sai nơi, hãy cân nhắc chuyển về đúng người sở hữu. Tối ưu cần hướng tới **dễ đọc, dễ kiểm thử, ít phụ thuộc và thay đổi an toàn**, chứ không phải đạt một con số tham số thật nhỏ trên chữ ký hàm.
