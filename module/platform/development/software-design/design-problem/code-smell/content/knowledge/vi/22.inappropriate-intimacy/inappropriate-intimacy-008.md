# Kiểm chứng giảm mức phụ thuộc mà không chỉ thêm lớp chuyển tiếp

Hai lớp có thể được chia thành nhiều file, có interface và facade đầy đủ, nhưng vẫn phụ thuộc quá sâu vào chi tiết nội bộ của nhau. Ví dụ: một bộ hiển thị biên nhận biết khách hàng được lưu ở `order.customer.profile.displayName`, dòng hàng ở `order.pricing.lines` và phí giao ở `order.fulfillment.shipping.feeMinor`. Mỗi khi cách lưu đơn đổi, nhiều màn hình và job phải sửa. Nếu chỉ thêm `OrderFacade.getCustomer()` rồi cho các caller tiếp tục truy cập `.profile.displayName`, thiết kế đã thêm một tầng gọi, **chưa giảm tri thức nội bộ mà caller phải biết**.

Đó là vấn đề trọng tâm của **Inappropriate Intimacy** (*phụ thuộc chi tiết nội bộ*): các thành phần biết hoặc can thiệp quá nhiều vào biểu diễn, vòng đời và bất biến của nhau. Code smell này thường đi cùng **Feature Envy, Message Chains, Data Class, Duplicate Code và Shotgun Surgery**.

Bài học thuộc chương **Phụ thuộc chi tiết nội bộ** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng qua ngữ cảnh, test và chỉ số, rồi chọn refactoring có bằng chứng thay vì sửa máy móc.

Trọng tâm của bài:

> **Một thay đổi chỉ thực sự giảm coupling nếu các bên gọi biết ít hơn về cấu trúc và quy tắc nội bộ, có hợp đồng phù hợp với trách nhiệm của mình, và khi một chi tiết bên trong đổi thì phạm vi thay đổi không còn lan rộng. Số lượng lớp trung gian hoặc số dòng gọi hàm không phải thước đo thành công.**

## 1. Nhận diện phụ thuộc chi tiết nội bộ

**Coupling** là mức độ các thành phần phụ thuộc vào nhau. Mọi hệ thống có tương tác đều có coupling; điều cần xem là **phụ thuộc vào điều gì**. Phụ thuộc vào một hợp đồng ổn định có tên rõ là chuyện bình thường. Phụ thuộc vào đường dẫn các field, kiểu lưu trữ, thứ tự gọi private method hoặc ngoại lệ của SDK ngoài có thể khiến chi tiết thay đổi lan sang nhiều nơi.

Những dấu hiệu thường gặp:

- Một lớp liên tục truy cập chuỗi sâu như `order.customer.profile.preferences.locale`.
- Caller trực tiếp sửa collection, trạng thái hoặc field của đối tượng khác để đạt kết quả nghiệp vụ.
- Code ở module A phải import lớp `internal`, entity ORM hoặc kiểu request của SDK thuộc module B.
- Một thay đổi tên trường, cách lưu hay schema khiến nhiều presenter, service và job phải sửa.
- Test của một chức năng nhỏ phải dựng toàn bộ cấu trúc object và mock sâu của module khác.
- Hai lớp biết chi tiết vòng đời của nhau: A phải gọi `prepare()`, sửa field rồi mới gọi `commit()` trên B.
- Interface chỉ lặp lại các getter của đối tượng gốc; consumer vẫn phải hiểu cấu trúc lồng sâu.

### 1.1. Phân biệt loại coupling

| Loại phụ thuộc | Ví dụ | Vì sao đáng quan tâm? |
| --- | --- | --- |
| **Phụ thuộc hợp đồng có ý nghĩa** | `receiptView.totalMinor` từ một read model ổn định | Caller biết giá trị cần hiển thị, không biết dữ liệu gốc được tổ chức thế nào |
| **Phụ thuộc biểu diễn** | `order.pricing.lines[0].unitPriceMinor` | Caller biết schema nội bộ và cách lưu các dòng |
| **Phụ thuộc hành vi nội bộ** | Caller phải gọi `order.beginEdit()` trước khi sửa các trường riêng | Caller mang tri thức về thứ tự và vòng đời của đối tượng |
| **Phụ thuộc vào bất biến** | Controller tự gán `order.status = "confirmed"` | Bỏ qua điểm kiểm soát hợp lệ của miền |
| **Phụ thuộc vào SDK/hạ tầng** | Domain import `PaymentProviderSdkResponse` | Thay SDK có thể lan vào domain |
| **Phụ thuộc thời điểm** | Renderer luôn đọc hồ sơ khách hiện tại để in biên nhận cũ | Cách nhìn dữ liệu thay đổi theo thời gian ngoài ý muốn |

**Không có quy tắc "càng ít dependency càng tốt trong mọi trường hợp".** Một adapter mới có thể thêm một cạnh phụ thuộc nhưng khiến 20 consumer không còn phụ thuộc vào SDK. Giá trị nằm ở **hướng và tính ổn định của các cạnh phụ thuộc**, không chỉ ở tổng số cạnh.

### 1.2. Khi nào truy cập trực tiếp không phải smell?

Một DTO được định nghĩa để truyền qua HTTP hoặc một cấu trúc dữ liệu công khai dùng cho tính toán có thể chủ ý cho caller đọc trường trực tiếp. Khi biểu diễn **chính là hợp đồng**, truy cập `response.status` không phải Inappropriate Intimacy chỉ vì có dấu chấm.

Vấn đề xuất hiện khi caller biết những thứ **không được cam kết ổn định** hoặc dùng những đường truy cập ấy để thực thi quy tắc thuộc chủ thể khác. Cần xác định ranh giới kiến trúc, người sở hữu dữ liệu và kỳ vọng thay đổi trước khi gắn nhãn code smell.

## 2. Chỉ thêm lớp chuyển tiếp vì sao chưa giảm coupling?

Giả sử code ban đầu:

~~~ts
function recipientName(order: OrderRecord): string {
  return order.customer.profile.displayName;
}
~~~

Một refactoring vội vàng tạo facade:

~~~ts
class OrderFacade {
  constructor(private readonly order: OrderRecord) {}

  getCustomer() {
    return this.order.customer;
  }

  getPricing() {
    return this.order.pricing;
  }

  getFulfillment() {
    return this.order.fulfillment;
  }
}

function recipientNameThroughFacade(facade: OrderFacade): string {
  return facade.getCustomer().profile.displayName;
}
~~~

Trong đoạn trên, `OrderRecord` là kiểu minh họa cho cấu trúc nội bộ; phần định nghĩa đầy đủ nằm ở mục 4. Facade chỉ trả các object bên trong. Caller giờ biết thêm `OrderFacade` nhưng **vẫn biết `profile.displayName`**, và có thể còn chỉnh sửa object được trả nếu nó mutable.

### 2.1. Một lớp chuyển tiếp có thể làm xấu hơn

| Tiêu chí | Truy cập trực tiếp ban đầu | Thêm facade trả object nội bộ |
| --- | --- | --- |
| Caller biết đường dẫn `profile.displayName` | Có | **Vẫn có** |
| Caller biết kiểu biểu diễn `Customer` nội bộ | Có | **Vẫn có** qua kiểu trả về |
| Khi `profile` đổi thành `identity` | Phải sửa caller | **Vẫn phải sửa caller** |
| Số thành phần cần lần theo | Ít hơn | Nhiều hơn một tầng |
| Bất biến được bảo vệ | Không nhất thiết | Không cải thiện nếu trả object mutable |
| Có hợp đồng mới phù hợp use case | Chưa | **Chưa** |

Đây là nguy cơ **Middle Man**: lớp mới chủ yếu ủy quyền mà không che được chi tiết cần che, không giữ tương thích, không validate hay chuyển đổi ngữ nghĩa, cũng không cung cấp ranh giới kiến trúc hữu ích.

### 2.2. Nhưng không phải mọi facade ngắn đều thừa

Một facade có thể **có giá trị dù chỉ vài dòng** nếu nó:

- Giữ hợp đồng công khai ổn định trong khi implementation đổi;
- Chuyển DTO hoặc lỗi SDK sang kiểu miền nghiệp vụ;
- Kiểm tra quyền ở ranh giới phù hợp và không cho caller truy cập state nguy hiểm;
- Chọn phiên bản/implementation theo hợp đồng;
- Đóng gói những chi tiết nội bộ mà caller không còn biết;
- Cung cấp một API có ý nghĩa với người dùng, thay vì lặp lại đường dẫn field.

Ví dụ, `order.receiptFacts()` có thể hữu ích nếu đó là **phép chiếu ngữ nghĩa ổn định** do chủ thể đúng sở hữu, không làm lộ cấu trúc trong. Nhưng nếu ta tạo hàng chục getter `getCustomerName()`, `getProfile()`, `getPaymentResult()` chỉ chuyển tiếp mà vẫn yêu cầu caller phối hợp chính sách, chi phí điều hướng có thể tăng.

## 3. Tiêu chí kiểm chứng: giảm **tri thức cần biết**, không chỉ giảm số lần gọi

Trước khi sửa, hãy mô tả một kịch bản thay đổi:

> "Đổi cách lưu tên người nhận từ `customer.profile.displayName` sang một trường `recipient.label` nội bộ, không đổi dữ liệu và định dạng biên nhận đã cam kết."

Hỏi:

1. **Ai phải sửa code?** Chỉ bộ chuyển đổi được giao trách nhiệm, hay mọi renderer?
2. **Ai phải cập nhật test?** Test của core presentation có còn dựng cây order nội bộ không?
3. **Ai nhìn thấy schema?** Giao diện nào còn import kiểu `OrderRecord` của persistence?
4. **Ai có thể sửa state?** Caller có còn giữ tham chiếu tới mảng/đối tượng mutable không?
5. **Ai tính quy tắc?** Giá trị tổng được quyết định một nơi hay mỗi consumer tự cộng khác nhau?
6. **Điều gì được giữ nguyên?** Output, lỗi, side effect, thứ tự và public API?

Một thiết kế sau refactoring đạt được mục tiêu khi **những thay đổi thuần nội bộ của order không còn buộc consumer biên nhận hiểu và sửa theo**.

### 3.1. Bảng phân biệt tiến bộ thực và tiến bộ hình thức

| Dấu hiệu sau thay đổi | Tiến bộ hình thức | Tiến bộ có ý nghĩa |
| --- | --- | --- |
| Thêm interface | Interface trả về toàn bộ object nội bộ | Interface mô tả giá trị/tác vụ cần thiết với kiểu độc lập |
| Thêm facade | `getCustomer().profile` | `toReceiptFacts()` cung cấp dữ kiện đúng hợp đồng |
| Giảm chuỗi getter trong caller | Giấu chuỗi trong nhiều proxy, caller vẫn tự tính | Một nơi chuyển đổi/kiểm tra, caller chỉ hiển thị |
| Đổi schema đơn hàng | Nhiều renderer vẫn sửa | Chỉ adapter/projection và test của nó cần sửa |
| Test trình bày | Cần tạo entity/ORM graph lớn | Chỉ tạo `ReceiptFacts` nhỏ, rõ semantics |
| Quyền thay đổi | Getter cho phép sửa mảng gốc | Có snapshot bất biến/defensive copy khi cần |
| Coupling vào SDK | Bọc SDK nhưng vẫn trả `SdkResponse` | Map kết quả và lỗi về hợp đồng thuộc ứng dụng |

Không cần đạt tất cả hàng trong một lần sửa. Chọn **một ranh giới và một thay đổi cụ thể** để đánh giá, rồi mở rộng có kiểm soát.

## 4. Ví dụ xuyên suốt: bộ hiển thị biên nhận hiểu quá sâu mô hình đơn hàng

Giả sử một hệ thống có **đơn đã xác nhận**; email và màn hình biên nhận đều hiển thị ID, người nhận, số tiền phải trả và đơn vị tiền. Hình dạng dữ liệu nội bộ:

- Thông tin người nhận nằm trong `customer.profile.displayName`.
- Giá dòng hàng nằm ở `pricing.lines`; mỗi dòng có `unitPriceMinor` và `quantity`.
- Phí giao hàng nằm trong `fulfillment.shipping.feeMinor`.
- Đơn có trạng thái `draft` hoặc `confirmed`.

Ví dụ dùng `USD` và `EUR`, với số tiền nguyên theo **đơn vị nhỏ nhất của từng loại tiền** (cent trong hai loại này). Không thực hiện chuyển đổi tỷ giá, thuế, hoàn tiền hay tái tính tiền cho hóa đơn lịch sử. Giả định dữ liệu đầu vào đã được validate tại ranh giới: đơn giá và phí không âm, số lượng nguyên dương, tất cả phép cộng/nhân nằm trong dải số nguyên an toàn. Đây là ví dụ về **hợp đồng đọc dữ liệu**, không phải triển khai hệ thống thanh toán hoàn chỉnh.

### 4.1. Kiểu biểu diễn nội bộ đang bị lộ

~~~ts
// internal-order.ts
export type Currency = "USD" | "EUR";

export type OrderRow = Readonly<{
  orderId: string;
  state: "draft" | "confirmed";
  customer: Readonly<{
    profile: Readonly<{
      displayName: string;
    }>;
  }>;
  pricing: Readonly<{
    currency: Currency;
    lines: readonly Readonly<{
      unitPriceMinor: number;
      quantity: number;
    }>[];
  }>;
  fulfillment: Readonly<{
    shipping: Readonly<{
      feeMinor: number;
    }>;
  }>;
}>;
~~~

Với TypeScript, các `Readonly` chỉ mô tả ý định ở compile time; chúng **không tự đóng băng dữ liệu tại runtime**. Điều quan trọng ở ví dụ này là cả hai consumer đang phụ thuộc trực tiếp vào cấu trúc **không dành cho biên nhận**.

### 4.2. Trước: hai consumer cùng biết sâu và tự tính tổng

~~~ts
// receipt-before.ts
import { type OrderRow } from "./internal-order";

export function renderReceiptEmail(order: OrderRow): string {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  return (
    "Receipt " + order.orderId + " for " +
    order.customer.profile.displayName + ": " +
    payableMinor + " " + order.pricing.currency
  );
}

export function renderReceiptScreen(order: OrderRow): string {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  return (
    order.customer.profile.displayName + " | " +
    payableMinor + " " + order.pricing.currency
  );
}
~~~

Hai renderer làm những công việc trình bày khác nhau nhưng:

- Cùng biết tên nội bộ `profile`, `pricing.lines` và `shipping.feeMinor`.
- Cùng lặp công thức `itemsMinor + shippingFee`.
- Cùng kiểm tra trạng thái `confirmed`, nhưng việc kiểm tra này thuộc điều kiện được phép tạo biên nhận, không phải định dạng email/màn hình.
- Phải thay theo nếu schema nội bộ đổi, dù hợp đồng hiển thị không đổi.

Nếu một nơi sửa quy tắc cộng phí mà quên nơi kia, có thể phát sinh **Duplicate Code**. Nếu đổi đường dẫn field bắt buộc sửa nhiều presenter, có thể phát sinh **Shotgun Surgery**. Đó là bằng chứng tốt hơn việc chỉ nói "có nhiều dấu chấm".

### 4.3. Đường phụ thuộc trước refactor

~~~mermaid
flowchart LR
    A["Email renderer"] --> I["OrderRow nội bộ"]
    B["Screen renderer"] --> I
    I --> C["customer.profile.displayName"]
    I --> D["pricing.lines"]
    I --> E["fulfillment.shipping.feeMinor"]
    A --> F["Tự cộng tiền"]
    B --> G["Tự cộng tiền"]
~~~

Thay đổi cách lưu dữ liệu trong `OrderRow` lan sang cả renderer A và B. Biểu đồ này minh họa **phụ thuộc biểu diễn**, không chỉ đường gọi runtime.

## 5. Phương án chưa đạt: tạo facade nhưng vẫn để lộ biểu diễn

Một cách sửa chưa đủ:

~~~ts
// Không nên xem đây là refactoring hoàn tất.
class OrderReadFacade {
  constructor(private readonly order: OrderRow) {}

  getCustomer() {
    return this.order.customer;
  }

  getPricing() {
    return this.order.pricing;
  }

  getFulfillment() {
    return this.order.fulfillment;
  }
}

function renderViaFacade(facade: OrderReadFacade): string {
  const customerName =
    facade.getCustomer().profile.displayName;
  const shipping =
    facade.getFulfillment().shipping.feeMinor;
  const lines = facade.getPricing().lines;
  const items = lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  return customerName + " | " + (items + shipping);
}
~~~

Trong snippet này, `OrderRow` là kiểu từ `internal-order.ts`. Method wrapper chỉ **đổi đường đi lấy dữ liệu**, không thay đổi điều caller cần biết hoặc tự quyết định.

**Nếu schema đổi** từ `customer.profile.displayName` sang `recipient.label`, các caller vẫn phải sửa. **Nếu quy tắc tính tiền đổi**, caller vẫn đang tự cộng. Đây là **lớp chuyển tiếp không tạo ranh giới**.

So sánh:

~~~text
Trước:  renderer → OrderRow.customer.profile.displayName
Chưa tốt: renderer → facade.getCustomer().profile.displayName
Tốt hơn: renderer → ReceiptFacts.recipientName
                      ^
                      |
               projector/adapter
                      ^
                      |
                  OrderRow
~~~

Với phương án thứ ba, renderer không biết `profile` hay `shipping`; projector là nơi duy nhất hiểu cách lấy dữ kiện cần cho biên nhận. **Projector phải có trách nhiệm thực**, không chỉ proxy qua từng getter.

## 6. Sau refactor: hợp đồng dữ liệu chuyên biệt theo use case

Ta tạo một kiểu **`ReceiptFacts`** — các dữ kiện đã được quyết định, đã sẵn sàng để trình bày biên nhận. Nó không chứa entity ORM, mảng dòng hàng hay object con của khách.

### 6.1. Hợp đồng mà các renderer thực sự cần

~~~ts
// receipt-contract.ts
import { type Currency } from "./internal-order";

export type ReceiptFacts = Readonly<{
  orderId: string;
  recipientName: string;
  payableMinor: number;
  currency: Currency;
}>;
~~~

Ở ví dụ này `Currency` là một union type nhỏ được sử dụng chung. Trong codebase thật, **nếu `Currency` được export từ một file "internal-order" chứa nhiều chi tiết persistence**, nên đặt nó ở một module value type/hợp đồng ổn định, hoặc định nghĩa kiểu tiền tệ của riêng boundary. Mục tiêu là renderer không phải import một gói private chỉ để lấy enum.

Để minh họa tách hoàn toàn compile-time dependency, có thể viết hợp đồng độc lập:

~~~ts
// receipt-contract.ts — lựa chọn tách hẳn khỏi internal-order
export type ReceiptCurrency = "USD" | "EUR";

export type ReceiptFacts = Readonly<{
  orderId: string;
  recipientName: string;
  payableMinor: number;
  currency: ReceiptCurrency;
}>;
~~~

**Trong các đoạn code tiếp theo, dùng lựa chọn thứ hai**. Không đồng thời khai báo hai kiểu `ReceiptFacts` trong cùng một file; hai block là **hai phương án loại trừ nhau** được trình bày để so sánh ranh giới.

### 6.2. Một projector có trách nhiệm thực sự

~~~ts
// receipt-projection.ts
import { type OrderRow } from "./internal-order";
import { type ReceiptFacts } from "./receipt-contract";

export function projectReceipt(order: OrderRow): ReceiptFacts {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  // Chỉ chiếu các giá trị biên nhận được phép hiển thị.
  // Các trường ở ví dụ đều là primitive, không lộ mảng nội bộ.
  return Object.freeze({
    orderId: order.orderId,
    recipientName: order.customer.profile.displayName,
    payableMinor,
    currency: order.pricing.currency,
  });
}
~~~

Khác với facade chuyển tiếp, `projectReceipt` có trách nhiệm cụ thể:

1. **Kiểm tra khả năng tạo biên nhận** từ trạng thái `confirmed`.
2. **Tập trung một phép tính** số tiền trả trong phạm vi ví dụ.
3. **Chiếu và đặt tên dữ liệu** theo ngữ nghĩa của biên nhận, không theo schema lưu trữ.
4. **Giới hạn dữ liệu được công bố**: không chuyển toàn bộ customer/payment/order graph cho renderer.
5. **Cố định một value snapshot nhỏ** từ dữ liệu dùng cho một lần hiển thị.

Lưu ý: nếu `payableMinor` là khoản tiền đã chốt và lưu cùng giao dịch, **không nên tính lại từ dòng hàng theo policy hiện tại**. Ví dụ này giả định tổng trả được định nghĩa đúng bằng tổng dòng cộng phí giao, và các field trên là snapshot nguồn có thẩm quyền. Với đơn đã thanh toán thực, projector có thể nên đọc `order.chargedAmountMinor` đã lưu thay vì tự cộng; thay đổi nguồn giá trị là quyết định nghiệp vụ riêng.

### 6.3. Các renderer chỉ biết dữ kiện cần trình bày

~~~ts
// receipt-renderers.ts
import { type ReceiptFacts } from "./receipt-contract";

export function renderReceiptEmailFacts(
  facts: ReceiptFacts
): string {
  return (
    "Receipt " + facts.orderId + " for " +
    facts.recipientName + ": " +
    facts.payableMinor + " " + facts.currency
  );
}

export function renderReceiptScreenFacts(
  facts: ReceiptFacts
): string {
  return (
    facts.recipientName + " | " +
    facts.payableMinor + " " + facts.currency
  );
}
~~~

Hai renderer **không import `OrderRow`**, không biết `pricing.lines` hay `customer.profile`, không tự tính số tiền. Chúng vẫn có các định dạng khác nhau như yêu cầu và có thể test bằng một object bốn trường.

Đây không phải "đẩy mọi thứ vào một lớp": quy tắc tạo facts thuộc projector; định dạng email và màn hình vẫn do renderer tương ứng sở hữu. Khi định dạng có thêm HTML escape, locale hoặc khả năng truy cập, xử lý đó vẫn thuộc presentation và cần test phù hợp.

### 6.4. Giữ điểm vào tương thích khi consumer chưa đổi

Nếu trước đây `renderReceiptEmail(order)` và `renderReceiptScreen(order)` được các caller trong ứng dụng sử dụng, có thể giữ một **adapter mỏng ở boundary**:

~~~ts
// receipt-entry.ts
import { type OrderRow } from "./internal-order";
import { projectReceipt } from "./receipt-projection";
import {
  renderReceiptEmailFacts,
  renderReceiptScreenFacts,
} from "./receipt-renderers";

export function renderReceiptEmail(order: OrderRow): string {
  return renderReceiptEmailFacts(projectReceipt(order));
}

export function renderReceiptScreen(order: OrderRow): string {
  return renderReceiptScreenFacts(projectReceipt(order));
}
~~~

Adapter này vẫn ủy quyền, nhưng **khác facade vô nghĩa ở mục 5**: nó giữ một **hợp đồng vào cũ** trong quá trình di chuyển và đặt một **phép chuyển đổi có ngữ nghĩa** tại boundary. Core renderers đã không còn phụ thuộc vào biểu diễn nội bộ.

Nếu các hàm cũ thực sự là **public API ngoài package**, cần giữ đúng tên export, vị trí, chữ ký và hành vi theo policy tương thích. `receipt-entry.ts` ở đây minh họa vị trí hợp lý của adapter; trong dự án thật có thể phải giữ nguyên module path cũ bằng cách thay implementation trong file public đang tồn tại. Chỉ xóa adapter sau khi xác nhận không còn consumer phụ thuộc hợp đồng cũ.

### 6.5. Đồ thị phụ thuộc sau refactor

~~~mermaid
flowchart LR
    A["Email renderer"] --> C["ReceiptFacts: stable contract"]
    B["Screen renderer"] --> C
    D["Receipt projector"] --> C
    D --> I["OrderRow nội bộ"]
    L["Legacy entry / adapter"] --> D
    L --> A
    L --> B
~~~

**Một** nơi còn hiểu schema order: projector. **Hai** renderer chỉ hiểu hợp đồng biên nhận. Đường gọi runtime có thể dài hơn một bước, nhưng **mức phụ thuộc vào biểu diễn đã giảm**. Đây chính là lý do không nên dùng số bước gọi hàm làm thước đo coupling.

## 7. Kiểm thử: chứng minh hành vi được giữ

Refactoring một ranh giới dữ liệu có thể vô tình đổi **giá trị hiển thị, lỗi, thời điểm lấy snapshot hoặc đơn vị tiền**. Test cần khóa hợp đồng trước khi sửa và xác minh kết quả sau.

### 7.1. Characterization và test đầu ra công khai

Ví dụ Vitest với những file ở mục 4 và mục 6:

~~~ts
// receipt.test.ts
import { describe, expect, it } from "vitest";
import { type OrderRow } from "./internal-order";
import {
  renderReceiptEmail as renderEmailBefore,
  renderReceiptScreen as renderScreenBefore,
} from "./receipt-before";
import {
  renderReceiptEmail,
  renderReceiptScreen,
} from "./receipt-entry";

const confirmedOrder: OrderRow = {
  orderId: "o-42",
  state: "confirmed",
  customer: {
    profile: { displayName: "An" },
  },
  pricing: {
    currency: "USD",
    lines: [
      { unitPriceMinor: 1_000, quantity: 2 },
      { unitPriceMinor: 500, quantity: 1 },
    ],
  },
  fulfillment: {
    shipping: { feeMinor: 300 },
  },
};

describe("receipt compatibility", () => {
  it("giữ nguyên nội dung email", () => {
    expect(renderReceiptEmail(confirmedOrder)).toBe(
      "Receipt o-42 for An: 2800 USD"
    );
    expect(renderReceiptEmail(confirmedOrder)).toBe(
      renderEmailBefore(confirmedOrder)
    );
  });

  it("giữ nguyên nội dung màn hình", () => {
    expect(renderReceiptScreen(confirmedOrder)).toBe(
      "An | 2800 USD"
    );
    expect(renderReceiptScreen(confirmedOrder)).toBe(
      renderScreenBefore(confirmedOrder)
    );
  });

  it("vẫn từ chối bản nháp", () => {
    const draft: OrderRow = {
      ...confirmedOrder,
      state: "draft",
    };
    expect(() => renderReceiptEmail(draft))
      .toThrow("Receipt requires confirmed order");
    expect(() => renderReceiptScreen(draft))
      .toThrow("Receipt requires confirmed order");
  });
});
~~~

Các test này ghi nhận **output và exception** ở entry cũ, và đối chiếu implementation. Nhưng nếu implementation trước vốn sai yêu cầu, việc so sánh hai bản có thể giữ lại bug. Cần test độc lập từ đặc tả, đặc biệt với làm tròn, thuế, tiền đã chốt và cách xử lý dữ liệu cũ.

### 7.2. Test renderer không cần dựng cả OrderRow

~~~ts
// receipt-renderers.test.ts
import { describe, expect, it } from "vitest";
import {
  renderReceiptEmailFacts,
  renderReceiptScreenFacts,
} from "./receipt-renderers";
import { type ReceiptFacts } from "./receipt-contract";

describe("receipt renderer uses stable facts", () => {
  const facts: ReceiptFacts = {
    orderId: "o-42",
    recipientName: "An",
    payableMinor: 2_800,
    currency: "USD",
  };

  it("định dạng email", () => {
    expect(renderReceiptEmailFacts(facts)).toBe(
      "Receipt o-42 for An: 2800 USD"
    );
  });

  it("định dạng màn hình", () => {
    expect(renderReceiptScreenFacts(facts)).toBe(
      "An | 2800 USD"
    );
  });
});
~~~

Đây là một **bằng chứng quan trọng về ranh giới**: test của presentation không cần biết `customer.profile`, `pricing.lines`, `shipping` hay đối tượng ORM. Nó chỉ sử dụng contract cần thiết.

Tuy nhiên, **test xanh không tự chứng minh không còn phụ thuộc cấu trúc**. Cần kết hợp với việc đọc import, kiểu tham số, dependency graph và lịch sử thay đổi. Một renderer có thể có test dùng facts nhưng production vẫn import object nội bộ ở một nhánh khác.

### 7.3. Test projector đúng nơi và đúng phép tính

~~~ts
// receipt-projection.test.ts
import { describe, expect, it } from "vitest";
import { type OrderRow } from "./internal-order";
import { projectReceipt } from "./receipt-projection";

describe("receipt projection", () => {
  const row: OrderRow = {
    orderId: "o-7",
    state: "confirmed",
    customer: {
      profile: { displayName: "Mai" },
    },
    pricing: {
      currency: "EUR",
      lines: [
        { unitPriceMinor: 225, quantity: 2 },
        { unitPriceMinor: 120, quantity: 1 },
      ],
    },
    fulfillment: {
      shipping: { feeMinor: 80 },
    },
  };

  it("chiếu chính xác dữ kiện cần trình bày", () => {
    expect(projectReceipt(row)).toEqual({
      orderId: "o-7",
      recipientName: "Mai",
      payableMinor: 650,
      currency: "EUR",
    });
  });

  it("không trả nguyên object nội bộ", () => {
    const facts = projectReceipt(row);
    expect(Object.isFrozen(facts)).toBe(true);
    expect("customer" in facts).toBe(false);
    expect("pricing" in facts).toBe(false);
    expect("fulfillment" in facts).toBe(false);
  });
});
~~~

Test này bảo vệ **ràng buộc dữ liệu tối thiểu**. Không nên diễn giải `Object.freeze` là bảo mật tuyệt đối: kiểm soát quyền truy cập nằm tại boundary, và bản sao chứa các trường nhạy cảm vẫn cần phân quyền, masking/escaping và chính sách lưu giữ dữ liệu.

## 8. Kiểm chứng thực sự giảm coupling bằng kịch bản thay đổi nội bộ

Một cách kiểm tra mạnh hơn "hai test đều xanh" là giả lập một **thay đổi cấu trúc nội bộ** mà hợp đồng biên nhận không đổi.

Giả sử phiên bản storage mới đặt:

- Tên người nhận ở `recipient.label` thay cho `customer.profile.displayName`;
- Tổng dòng hàng đã chốt ở `amounts.itemsMinor`;
- Phí giao hàng ở `amounts.deliveryMinor`.

### 8.1. Kiểu dữ liệu nội bộ v2

~~~ts
// internal-order-v2.ts
export type OrderRowV2 = Readonly<{
  orderId: string;
  state: "draft" | "confirmed";
  recipient: Readonly<{
    label: string;
  }>;
  amounts: Readonly<{
    itemsMinor: number;
    deliveryMinor: number;
    currency: "USD" | "EUR";
  }>;
}>;
~~~

Trong ví dụ này, `amounts.itemsMinor` được giả định là **số tiền dòng hàng đã chốt và có cùng ý nghĩa** với tổng các dòng của v1. Nếu v2 có thuế, ưu đãi, điều chỉnh hoặc quy tắc tiền mới, phép cộng có thể **không tương đương**; đó là thay đổi nghiệp vụ cần xác nhận riêng, không chỉ đổi schema.

### 8.2. Chỉ projector được đổi để hiểu v2

~~~ts
// receipt-projection-v2.ts
import { type OrderRowV2 } from "./internal-order-v2";
import { type ReceiptFacts } from "./receipt-contract";

export function projectReceiptV2(
  order: OrderRowV2
): ReceiptFacts {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  return Object.freeze({
    orderId: order.orderId,
    recipientName: order.recipient.label,
    payableMinor:
      order.amounts.itemsMinor + order.amounts.deliveryMinor,
    currency: order.amounts.currency,
  });
}
~~~

**`receipt-renderers.ts` không phải sửa.** Test renderer cũng không cần cập nhật fixture theo v2. Thay đổi chỉ ảnh hưởng thành phần *có trách nhiệm chuyển từ dữ liệu nội bộ sang hợp đồng biên nhận* và các điểm đọc schema cần thiết ở tầng phù hợp.

Nếu có nhiều phiên bản dữ liệu cùng tồn tại, có thể dùng hai projector trong giai đoạn migration, hoặc mapper chọn theo version. Không nên để renderer tự kiểm tra `"profile" in order` rồi quyết định cách đọc v1/v2; làm vậy sẽ đẩy coupling ngược vào consumer.

### 8.3. Cách diễn giải kết quả

| Hệ quả khi đổi `OrderRow` v1 → v2 | Trước | Sau |
| --- | --- | --- |
| Sửa code biết tên field nội bộ | Email và screen renderer | Projector/adapter ở boundary |
| Đổi fixture unit test của renderer | Có | Không |
| Đổi cách tính/tạo dữ kiện biên nhận | Hai nơi tính riêng | Một nguồn chuyển đổi |
| Đổi public output | Không được phép tự ý | Vẫn không được phép tự ý |
| Thêm bước gọi runtime | Có thể không | Có thể thêm một projector |
| Kiểm chứng giảm coupling | Nhiều consumer bị ảnh hưởng | Consumer không biết schema v1/v2 |

Đây là **đánh giá trên ví dụ được xây dựng**, không phải số liệu đo từ một codebase thật. Để kết luận dự án đã cải thiện, cần kiểm tra dependency graph, các package consumer và thay đổi thực tế qua PR.

## 9. Những thay đổi vẫn có thể làm lộ coupling dù đã có projection

### 9.1. Contract mới là một "túi dữ liệu" quá rộng

Nếu `ReceiptFacts` chứa toàn bộ `Customer`, `Order`, `PaymentProviderResponse`, `ShippingQuote` rồi mỗi renderer tự chọn trường, ta chỉ đổi tên object. Contract nên mang **dữ liệu thật sự cần cho quyết định hoặc hiển thị**, có kiểu và ngữ nghĩa rõ.

Nhưng cũng không nên tách thành hàng chục tham số primitive vô danh. Một `ReceiptFacts` có tên đủ rõ sẽ hữu ích khi những trường này có cùng **vòng đời của việc tạo biên nhận**.

### 9.2. Projection vẫn lặp quy tắc kinh doanh

Nếu `projectReceipt`, `projectInvoicePdf` và `projectTaxReport` đều tính tổng từ dòng hàng theo ba công thức khác nhau, ta vẫn có vấn đề **Duplicate Code** và nguồn chân lý. Cần xác định giá trị nào thuộc **policy hiện hành** và giá trị nào đã **chốt trong giao dịch**.

Một phép tính có thể thuộc domain service/value object; projector chỉ nên dùng **kết quả có thẩm quyền** để trình bày. Không tự áp dụng một policy mới cho dữ liệu lịch sử trong lúc "giảm coupling".

### 9.3. Một projector chung cho mọi use case trở thành God Object

Nếu tất cả DTO của email, API, báo cáo tài chính, màn hình quản trị và thanh toán đều phải đi qua `UniversalOrderFacade`, thành phần này có thể trở thành **Large Class/Middle Man** mới. Tách theo **ranh giới có ý nghĩa**: receipt projection, shipping view, payment adapter, v.v. có thể dùng chung value types khi cùng ngữ nghĩa.

### 9.4. Dùng dữ liệu nội bộ mutable và trả alias

~~~ts
// Rủi ro nếu trả đúng mảng nội bộ cho caller.
function getReceiptLines(order: MutableOrder) {
  return order.pricing.lines;
}
~~~

Với snippet này, `MutableOrder` là kiểu minh họa cho entity có collection mutable. Nếu caller được phép `push` hoặc sửa `quantity`, state của entity bị thay ngoài đường kiểm soát. Projection có thể dùng **bản sao phòng vệ**, value object bất biến hoặc query API; `readonly` TypeScript một mình không đủ bảo vệ runtime.

### 9.5. Chỉ che field nhưng vẫn để caller điều phối vòng đời

~~~text
caller:
  order.beginUpdate()
  order.setStatus("confirmed")
  order.recalculateTotals()
  order.commitUpdate()
~~~

Đổi thành `facade.beginUpdate()` và `facade.setStatus()` vẫn buộc caller hiểu **trình tự nội bộ** của đơn. Nếu invariant là "chỉ xác nhận đơn hợp lệ", một API `order.confirm()` hoặc use case có contract rõ có thể phù hợp hơn, vì **chủ thể có trách nhiệm bảo vệ bất biến**.

Đừng nhầm giảm số getter với giảm **coupling về hành vi**.

## 10. Khi nào nên Move Method, Hide Delegate, Extract Class hoặc giữ adapter?

| Vấn đề đã xác nhận | Kỹ thuật có thể dùng | Mục tiêu | Cảnh báo |
| --- | --- | --- | --- |
| Caller biết chuỗi object nội bộ | **Hide Delegate** qua API ngữ nghĩa hoặc projection | Caller không cần biết cấu trúc sâu | Tránh sinh getter chuyển tiếp theo từng field |
| Service ngoài tự thay trạng thái entity | **Move Method / Encapsulate Field** | Bất biến được bảo vệ tại chủ thể sở hữu | Không đẩy I/O và policy ngoài vào entity |
| Hai class chia sẻ state lẫn trách nhiệm không rõ | **Extract Class** hoặc **Move Field** có kiểm soát | Chủ sở hữu dữ liệu/hành vi rõ ràng | Xem vòng đời và schema migration |
| Nhiều consumer đọc cùng dữ liệu trình bày | **Read model/projection** | Hợp đồng phù hợp use case, giảm tri thức schema | Không dùng DTO làm nơi chứa mọi logic nghiệp vụ |
| Domain phụ thuộc kiểu SDK | **Adapter/Anti-corruption layer** | Map dữ liệu và lỗi ngoài sang hợp đồng ứng dụng | Không để kiểu SDK rò qua interface |
| Nhiều tầng chỉ gọi tiếp nhau | **Remove Middle Man / Inline Method** khi đủ điều kiện | Giảm tầng không mang giá trị | Giữ facade public khi cần tương thích |
| Hai lớp cùng cần chính sách độc lập | **Domain service/Policy** nhận input rõ | Quy tắc tập trung, không buộc entity biết SDK | Không tạo God Service |

**Hide Delegate** có thể giảm coupling nếu che được **thay đổi biểu diễn**, nhưng nó cũng thêm một bước ủy quyền. Vì vậy chỉ nên chọn khi **lợi ích ổn định hợp đồng lớn hơn chi phí điều hướng**. Một lời gọi forwarding đơn thuần không tự là sai; điều quyết định là **giá trị của ranh giới**.

### 10.1. Trường hợp nên chuyển hành vi vào entity

~~~ts
class Order {
  private status: "draft" | "confirmed" = "draft";

  confirm(hasItems: boolean): void {
    if (this.status !== "draft" || !hasItems) {
      throw new Error("Cannot confirm order");
    }
    this.status = "confirmed";
  }
}
~~~

Đây là minh họa **API theo ý định nghiệp vụ**, không phải mô hình đơn hoàn chỉnh. Trong hệ thống thực, `hasItems` nên được xác định từ dữ liệu được entity/aggregate sở hữu hoặc dữ kiện đáng tin; nếu caller tự truyền `true` tùy ý, nó vẫn có thể phá bất biến.

Ngược lại, đưa logic HTML email, gọi SDK hoặc render PDF vào `Order` chỉ vì những hành vi đó đọc nhiều trường đơn hàng có thể làm entity phụ thuộc sai ranh giới.

### 10.2. Một adapter có hành vi khác wrapper hình thức

Một adapter thanh toán có thể chuyển:

- Mã tiền/đơn vị tiền của ứng dụng sang định dạng provider;
- Lỗi timeout/rate limit của provider sang lỗi được application hiểu;
- ID giao dịch và trạng thái provider sang kết quả miền;
- Quy tắc retry/idempotency theo hợp đồng được thiết kế.

Nếu interface `PaymentPort` vẫn trả toàn bộ `SdkChargeResponse` và consumer truy cập `.data.result.status_code`, một tầng mới có thể **chưa cách ly SDK thật sự**. Để giảm coupling, cần **kiểu hợp đồng độc lập** và test adapter khi SDK thay đổi.

## 11. Giữ tương thích mà vẫn giảm phụ thuộc theo từng bước

Không nên xóa mọi public API cũ ngay khi thấy chúng đưa `OrderRow` ra ngoài. Có thể tách thành hai phạm vi:

1. **Bên trong module mới:** renderer nhận `ReceiptFacts`, không biết schema.
2. **Ở ranh giới tương thích:** một adapter còn nhận `OrderRow` cho caller cũ, và chiếu sang `ReceiptFacts`.

Sau khi chuyển caller, có thể giảm dần việc xuất `OrderRow` ra ngoài. Việc loại bỏ hẳn kiểu/entry cũ là **quyết định vòng đời hợp đồng** có thể cần semantic versioning, migration và contract tests.

### 11.1. Những gì cần giữ

| Khía cạnh | Rủi ro khi thay refactoring | Cách kiểm chứng |
| --- | --- | --- |
| Public API/module path | Consumer không import được hoặc thiếu tham số | Build/typecheck và contract test trên consumer |
| Giá trị trả về | Khác nội dung hoặc đơn vị tiền | Test kỳ vọng độc lập và ca biên |
| Ngoại lệ | Thay loại/mã lỗi hoặc thời điểm ném | Test error contract |
| Thứ tự/tác dụng phụ | Audit/email được gọi thêm hoặc thiếu | Integration test theo use case |
| Serialization | Trường JSON hoặc schema thay đổi | Contract/schema test |
| Dữ liệu lịch sử | Tính lại giá bằng policy hiện tại | Kiểm chứng snapshot và policy version |
| Phân quyền | Projection lộ thông tin không thuộc người gọi | Test access control tại boundary có thẩm quyền |
| Hiệu năng | Tạo nhiều object/copy ở hot path | Profiling/benchmark với dữ liệu đại diện |

Nếu hệ thống trước đây *đã* rò dữ liệu qua public API, sửa rò rỉ là thay đổi **bảo mật/hành vi có chủ đích**. Đừng che giấu nó dưới nhãn "chỉ đổi cấu trúc". Có thể tách refactoring khỏi bug fix và migration để review, rollback và giải thích tác động rõ ràng.

### 11.2. Chọn ranh giới nhỏ nhất có ích

Với hai renderer đọc cùng dữ kiện, một `ReceiptFacts` và một projector có thể đủ. Không cần thêm `ReceiptFactsManager`, `ReceiptProjectionFacade` và `ReceiptViewExecutor` nếu chúng chỉ gọi nhau.

Tập trung vào **nơi có quyết định** và **hợp đồng ít thay đổi**. Đó là cách tránh việc sửa Inappropriate Intimacy bằng cách tạo thêm Middle Man.

## 12. Quy trình chẩn đoán và kiểm chứng theo kịch bản thay đổi

~~~mermaid
flowchart TD
    A["Nghi ngờ Inappropriate Intimacy"] --> B["Ghi nơi đọc/ghi chi tiết nội bộ"]
    B --> C["Chọn một kịch bản đổi schema hoặc invariant"]
    C --> D{"Consumer có thực sự cần biết biểu diễn đó?"}
    D -- "Có: DTO công khai theo hợp đồng" --> E["Giữ truy cập hợp lệ; test contract"]
    D -- "Không" --> F["Xác định owner của data, behavior và version"]
    F --> G{"Logic là bất biến nội tại của entity?"}
    G -- "Có" --> H["Move Method/Encapsulate Field"]
    G -- "Không" --> I["Projection, policy hoặc adapter có ý nghĩa"]
    H --> J["Giữ API/side effect khi cần"]
    I --> J
    J --> K["Test hành vi + giới hạn phụ thuộc"]
    K --> L{"Khi schema đổi, consumer có ít phải sửa hơn?"}
    L -- "Có" --> M["Đánh giá chi phí và chấp nhận"]
    L -- "Không" --> N["Xem lại contract: có chỉ thêm forwarding?"]
~~~

**Bước 1 — Chọn một hành vi cụ thể.** Ví dụ tạo biên nhận, không đánh giá cả codebase bằng câu "hai module quá thân nhau". Ghi ra những đường dẫn field, kiểu internal, trạng thái và thứ tự gọi đang bị lộ.

**Bước 2 — Xác định ai sở hữu dữ liệu.** Phân biệt dữ liệu lưu trữ, miền nghiệp vụ, read model và hợp đồng bên ngoài. Dữ liệu nào là snapshot đã chốt? Dữ liệu nào có thể thay đổi theo request/tenant? Có caller nào được phép sửa trực tiếp không?

**Bước 3 — Đặt giả thuyết có thể bác bỏ.** "Đổi `customer.profile.displayName` thành `recipient.label` chỉ phải sửa projector, không sửa renderer" là giả thuyết kiểm chứng được. "Code trông sạch hơn" thì không.

**Bước 4 — Xác định behavior cần giữ.** Ghi output, lỗi, side effect, thứ tự, cách làm tròn, đơn vị tiền, hợp đồng API và dữ liệu lịch sử. Nếu hành vi cũ sai, tách bug fix hoặc chính sách mới khỏi refactoring bảo toàn hành vi.

**Bước 5 — Tạo ranh giới có ngữ nghĩa.** Có thể là query trên entity, value object, projection hoặc adapter. Caller phải thấy **những gì cần cho trách nhiệm của mình**, không thấy nguyên vẹn cấu trúc nội bộ dưới tên khác.

**Bước 6 — Di chuyển từng consumer.** Giữ compatibility adapter tại entry nếu cần. Chuyển test của renderer sang fixtures nhỏ theo `ReceiptFacts`; test của projector kiểm tra đường mapping từ dữ liệu gốc.

**Bước 7 — Thực hiện "thử đổi schema".** Xem schema v2 ảnh hưởng những file nào. Không nhất thiết phải thay schema production thật để kiểm chứng: có thể dùng thiết kế dự kiến hoặc một branch thử nghiệm nhỏ, nhưng không suy luận số liệu giả thành kết quả thực nghiệm.

**Bước 8 — Xem chi phí và rủi ro mới.** Một projection tốt không nên trở thành God Object, làm rò PII, tạo clone tốn kém hoặc làm thay phiên bản giá. Nếu chỉ có thêm vài proxy, cần xem lại thiết kế.

## 13. Đo và quan sát mức coupling một cách thực tế

| Chỉ báo | Câu hỏi thực dụng | Giới hạn |
| --- | --- | --- |
| **Số import kiểu private/ORM/SDK ở consumer** | Consumer còn biết implementation không? | Một import có thể hợp lệ trong module sở hữu |
| **Số đường truy cập sâu qua boundary** | Có lộ nhiều đường như `a.b.c.d` không? | Độ sâu cú pháp không tự chứng minh coupling sai |
| **Số consumer phải sửa khi một field nội bộ đổi** | Thay đổi biểu diễn có lan rộng không? | Thay đổi public contract có thể buộc nhiều consumer cập nhật hợp lệ |
| **Co-change/PR history** | Các file có thường đổi cùng vì một quy tắc? | Tương quan không tự chứng minh nguyên nhân |
| **Bề mặt public API** | API có lộ object nội bộ và cho quyền ghi không? | API hẹp quá mức có thể tăng tầng ủy quyền |
| **Độ phức tạp fixture/test** | Test trình bày có cần dựng toàn bộ graph không? | Integration tests vẫn cần object thật |
| **Số bước forwarding không mang trách nhiệm** | Có Middle Man không? | Facade compatibility và boundary adapter vẫn có giá trị |
| **Kết quả thử đổi schema** | Renderer còn phải đổi theo v2 không? | Bài thử cần đại diện cho thay đổi thật |
| **Lỗi bỏ qua bất biến** | Có consumer sửa state sai không? | Cần tìm nguyên nhân, không chỉ đếm lỗi |
| **CPU/memory/latency** | Projection/copy có đắt ở hot path không? | Hiệu năng không chứng minh coupling hợp lý |

Không có ngưỡng chuẩn kiểu "ba dấu chấm là smell" hay "một facade là đủ". Đánh giá bằng **đường thay đổi, chủ sở hữu và tác động quan sát được**.

### 13.1. Trước/sau trên ví dụ, không phải benchmark thật

| Mục tiêu | Trước refactor | Sau refactor |
| --- | --- | --- |
| Renderer biết `OrderRow` | Cả email và screen | Không; chỉ adapter/projector |
| Renderer biết `customer.profile` | Có | Không |
| Nơi tính tổng đơn trong ví dụ | Hai renderer | Một projector |
| Unit test của renderer dựng cây order | Có | Không, dùng facts nhỏ |
| Khi đổi schema v1 → v2 | Nhiều renderer sửa | Chỉ projector/adapter liên quan |
| Tổng số bước gọi | Ít hơn | Có thể nhiều hơn |
| Ranh giới có trách nhiệm | Mơ hồ | Projection theo use case rõ |

Kết luận hợp lý cho ví dụ là **phụ thuộc vào biểu diễn đã được thu hẹp**, không phải "số lớp ít hơn" hoặc "đã chứng minh toàn hệ thống không còn coupling".

## 14. Khi nào không nên tạo projection/facade mới?

### 14.1. Dữ liệu đã là DTO công khai ổn định

Một `ReceiptResponseDto` với các trường được quản lý bằng phiên bản API có thể được renderer đọc trực tiếp; thêm `ReceiptResponseFacade.getTotal()` chỉ để trả `dto.total` không giúp nhiều nếu không che được thay đổi thực.

### 14.2. Vấn đề là bất biến bị bỏ qua, không phải đường đọc

Nếu nhiều controller tự gán `order.status = "confirmed"`, giải pháp thường là **đóng gói phép chuyển trạng thái** tại domain object/module có quyền sở hữu, không tạo DTO khác để chứa status rồi tiếp tục cho caller gán tự do.

### 14.3. Một tính toán rất nhỏ và chỉ có một caller được kiểm soát

Nếu một helper private chỉ được một caller sử dụng và không phụ thuộc biểu diễn bên ngoài module, tạo thêm nhiều abstraction có thể tăng chi phí điều hướng. Có thể giữ một hàm rõ tên và test nó ở đúng phạm vi.

### 14.4. Tách lớp nhưng tất cả vẫn thay cùng một lý do

Một lớp adapter + projector + formatter có thể hợp lý khi chúng **thực sự có trách nhiệm và lý do thay đổi độc lập**. Nếu ba lớp chỉ gọi nhau và phải sửa cùng lúc cho mọi thay đổi, cách tách có thể chưa đem lại lợi ích.

### 14.5. Chia sẻ dữ liệu nhạy cảm không cần thiết

Một projection mang toàn bộ hồ sơ khách cho email renderer có thể làm tăng phạm vi thông tin cá nhân. Chỉ đưa dữ liệu cần thiết; backend có thẩm quyền phải kiểm tra người gọi được phép xem hoặc gửi biên nhận. Giảm coupling không được đánh đổi phân quyền và bảo mật.

## 15. Tình huống thực hành

### Tình huống A — Facade trả nguyên object nội bộ

`OrderFacade.getCustomer()` trả `CustomerEntity`; phía ngoài vẫn gọi `customer.profile.contact.address.region`. Khi schema địa chỉ đổi, 12 consumer phải sửa.

**Câu hỏi:** đã giảm coupling chưa?

**Gợi ý:** chưa đáng kể. Facade chưa che được cấu trúc sâu. Xác định consumer thật sự cần gì: `ShippingRegion`, `RecipientAddress` hay một thao tác có tên. Tạo value object/projection ở đúng boundary, rồi thử đổi schema để kiểm tra số nơi phải sửa.

### Tình huống B — Adapter thanh toán trả kiểu SDK

Domain phụ thuộc vào `PaymentProviderSdkResponse` dù team đã tạo `PaymentGatewayFacade.charge()`. Provider đổi trường `response.data.state.code`, nhiều lớp domain hỏng.

**Gợi ý:** adapter đang chuyển tiếp chứ chưa chống phụ thuộc vào SDK. Hãy map sang `ChargeResult` thuộc ứng dụng, chuyển lỗi đã được xác định, giữ SDK type ở integration layer và viết contract tests. Không cần tạo nhiều lớp trung gian chỉ cùng trả `SdkResponse`.

### Tình huống C — Renderer đọc toàn bộ Order

Email và màn hình biên nhận đều tính tiền từ `order.pricing.lines`, đọc người nhận từ `order.customer.profile` và tự kiểm tra `confirmed`.

**Gợi ý:** cân nhắc `ReceiptFacts` và projector; giữ presentation riêng. Đảm bảo nguồn tiền là giá trị đúng theo hợp đồng và không tự tính lại giao dịch đã chốt bằng policy hiện tại. Test cả output và ranh giới dependency.

### Tình huống D — DTO đã là contract public

Một frontend nhận `ReceiptResponseDto` có `recipientName`, `payableMinor` và `currency`. Developer tạo `ReceiptFacade` với ba getter chỉ trả lại các field ấy.

**Gợi ý:** xem có nhu cầu tương thích, chuyển đổi hay che biểu diễn thật không. Nếu không, facade chỉ thêm navigation cost. Truy cập trực tiếp DTO công khai là phù hợp với hợp đồng.

### Tình huống E — Entity không tự bảo vệ invariant

Một admin controller trực tiếp sửa `order.status` và `order.lines` thông qua setter public. Một facade mới có `setOrderStatus()` vẫn cho phép chuyển trạng thái tùy ý.

**Gợi ý:** vấn đề là **quyền thay đổi và bất biến**, không chỉ đường truy cập. Cân nhắc `Order.confirm()`, `Order.cancel()` hoặc domain module tập trung guard, hạn chế setter; vẫn cần kiểm soát transaction/concurrency tại storage.

### Tình huống F — Test presentation cần dựng 20 object ORM

Một test kiểm tra định dạng email phải tạo database fake, payment entity, shipping entity và customer profile chỉ để biết `recipientName` và tổng tiền.

**Gợi ý:** đó là tín hiệu fixture coupling. Nếu có `ReceiptFacts` ổn định, test renderer chỉ cần các trường liên quan. Vẫn phải test projector/adapter riêng với dữ liệu ORM thực hoặc contract của repository.

### Tình huống G — Projection làm giá lịch sử đổi theo hôm nay

Sau khi tạo `ReceiptProjector`, team dùng `CurrentDiscountPolicy` để tính `payableMinor` cho mọi đơn đã thanh toán. Khách thấy biên nhận năm ngoái đổi theo ưu đãi mới.

**Gợi ý:** đó là lỗi **nguồn chân lý và thời điểm**, không phải lợi ích của projection. Biên nhận lịch sử cần đọc số đã chốt/snapshot đúng phiên bản. Việc sửa này có thể là bug fix hoặc migration nghiệp vụ, phải được kiểm chứng riêng.

### Tình huống H — Tách thành năm lớp không có hành vi

`ReceiptController → ReceiptFacade → ReceiptManager → ReceiptDelegate → ReceiptFormatter`, nhưng bốn lớp đầu chỉ truyền nguyên `OrderRow` và trả lại chuỗi. Không có contract/transaction/logging/authorization riêng.

**Gợi ý:** nhiều tầng forwarding không giảm coupling nếu formatter vẫn biết sâu `OrderRow`. Cân nhắc bỏ middle men và tạo **một ranh giới chuyển đổi có ý nghĩa** nếu cần; giữ tầng thật sự bảo vệ hợp đồng công khai hoặc đảm nhiệm orchestration.

### Tình huống I — Một projection cho toàn bộ công ty

Team tạo `UniversalCustomerView` chứa email, địa chỉ, thẻ, lịch sử mua, cờ rủi ro và quyền truy cập, rồi truyền vào mọi service để khỏi "phụ thuộc entity".

**Gợi ý:** projection quá rộng dễ biến thành **God DTO** và làm lộ dữ liệu không cần thiết. Tách theo use case và quyền đọc: shipping input, receipt facts, risk decision input. Giữ contract tối thiểu, có version khi cần.

## 16. Checklist xác minh giảm Inappropriate Intimacy

- [ ] Đã chọn **một kịch bản thay đổi nội bộ** cụ thể để đánh giá coupling.
- [ ] Đã xác định **hợp đồng công khai** và **biểu diễn private** khác nhau thế nào.
- [ ] Đã liệt kê nơi import kiểu `internal`, ORM, SDK và truy cập chuỗi field sâu.
- [ ] Đã xem caller có trực tiếp sửa state, truyền alias mutable hoặc bỏ qua invariant không.
- [ ] Đã xác định ai sở hữu **dữ liệu, hành vi, quyết định và vòng đời**.
- [ ] Đã chọn projection/value object/domain method/adapter **theo trách nhiệm**, không theo số dấu chấm.
- [ ] Đã đảm bảo interface mới **không trả nguyên object nội bộ** dưới tên khác.
- [ ] Đã tránh tạo facade/manager/delegate chỉ gọi tiếp nhau mà không có hợp đồng riêng.
- [ ] Đã test output, lỗi, side effect, đơn vị tiền, snapshot và khả năng tương thích với consumer cũ.
- [ ] Đã viết unit test cho consumer bằng hợp đồng nhỏ, và test projector ở ranh giới nội bộ.
- [ ] Đã thử đổi schema v1 → v2 để xem **consumer có còn phải sửa không**.
- [ ] Đã kiểm tra kiểu import của consumer không còn phụ thuộc vào implementation khi không cần.
- [ ] Đã tránh God DTO, God Service và việc đưa I/O/SDK/serialization sai lớp.
- [ ] Đã kiểm tra dữ liệu nhạy cảm, authorization, mutation, thời điểm và policy version.
- [ ] Đã đánh giá chi phí copy, latency và số tầng mới trên hot path nếu liên quan.
- [ ] Đã ghi nhận lợi ích qua phạm vi thay đổi, độ rõ của test và lịch sử lỗi, không chỉ số lượng lớp.

### Ghi nhớ

**Giảm phụ thuộc chi tiết nội bộ không phải tạo thêm một object để chuyển lời gọi.** Điều quan trọng là **consumer chỉ biết hợp đồng phù hợp với trách nhiệm**, không cần hiểu cấu trúc lưu trữ, đường gọi private, SDK ngoài hoặc trạng thái có thể bị thay đổi tùy ý. Một projection, domain method hay adapter có giá trị khi nó **che được biến động thật, tập trung quy tắc và bảo vệ bất biến**. Hãy kiểm chứng bằng test hành vi, import/dependency graph và một kịch bản đổi schema cụ thể: nếu thay đổi bên trong còn buộc hàng loạt consumer sửa theo, việc refactoring có thể mới chỉ thêm một tầng Middle Man.
