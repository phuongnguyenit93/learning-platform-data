# Nhận diện tên khó hiểu (Mysterious Name) ở biến, hàm, lớp và mô-đun

Khi đọc `calc(x, y, z)`, người bảo trì phải đoán `x` là dữ liệu gì, `y` và `z` biểu thị điều kiện nào, `calc` tính kết quả gì. Nếu muốn hiểu một dòng mã mà phải mở nhiều file, truy ngược lịch sử commit hoặc chạy thử để đoán ý định, ta đang gặp một tín hiệu của **Mysterious Name**: tên gọi không truyền đạt đủ ý nghĩa trong ngữ cảnh sử dụng.

Bài học thuộc chương **Tên gọi và ý định** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. **Mysterious Name** thường là tín hiệu sớm giúp phát hiện trách nhiệm không rõ ràng hoặc tri thức nghiệp vụ bị che khuất; tuy nhiên, **đổi tên không tự sửa được thiết kế hay hành vi sai**.

Sau bài này, bạn có thể:

1. Phân biệt tên **ngắn nhưng đủ rõ trong phạm vi nhỏ** với tên thực sự khó hiểu.
2. Nhận diện Mysterious Name ở **biến**, **hàm**, **lớp** và **mô-đun** dựa trên ý định và nơi sử dụng.
3. Đối chiếu tên với hợp đồng hành vi, dữ liệu nghiệp vụ, nơi gọi và test trước khi kết luận.
4. Chọn cách **Rename Variable / Rename Function / Rename Class / Rename Module** có kiểm soát, đặc biệt khi tên là một phần của API công khai.

## 1. Mysterious Name là gì?

**Mysterious Name** là tên không cho người đọc biết đủ về **vai trò, ý nghĩa hoặc trách nhiệm** của một thành phần trong ngữ cảnh phù hợp. Tên có thể quá mơ hồ (`data`, `process`, `Manager`), viết tắt không quen thuộc (`dsc`, `qv`), hoặc **gây hiểu nhầm** (`getOrder()` nhưng lại cập nhật trạng thái đơn hàng).

Độ khó hiểu không phụ thuộc đơn thuần vào độ dài. Tên `i` trong một vòng lặp ba dòng có thể rất rõ, nhưng `i` được truyền qua nhiều tầng logic nghiệp vụ lại khó nhận diện. Tên `calculateTotal` có vẻ mô tả được hành động, nhưng nếu kết quả là **tổng tiền báo giá tính theo VND trước thuế**, tên `calculateQuotedTotalVnd` có thể cung cấp hợp đồng chính xác hơn khi mã nằm ở ranh giới nhiều hệ thống.

Tên tốt giúp người đọc trả lời ba câu hỏi:

| Câu hỏi | Ý nghĩa đối với tên | Ví dụ |
| --- | --- | --- |
| **Đây là gì?** | Biến biểu thị đại lượng/trạng thái nào, lớp hoặc mô-đun đại diện cho khái niệm gì? | `subtotalVnd`, `customerIds`, `Invoice` |
| **Dùng để làm gì?** | Hàm thực hiện hành vi nào, lớp chịu trách nhiệm nào? | `calculateShippingFeeVnd()`, `InvoiceRepository` |
| **Ranh giới và điều kiện nào?** | Đơn vị, thời điểm, phạm vi, trạng thái và side effect có quan trọng không? | `expiresAt`, `isEligibleForDiscount`, `reserveInventory()` |

Không phải tên nào cũng cần chứa đủ cả ba yếu tố. Chỉ thêm thông tin **người đọc chưa thể suy ra an toàn từ ngữ cảnh**. Ví dụ, trong `CustomerRepository.findById(customerId)`, tham số `customerId` rõ ràng hơn `id` khi gọi qua ranh giới rộng; bên trong một phương thức `findById(id)` của chính `CustomerRepository`, `id` có thể hoàn toàn đủ.

### 1.1. Phân biệt mơ hồ, thiếu thông tin và gây hiểu nhầm

| Vấn đề | Ví dụ | Vì sao cần xem xét? |
| --- | --- | --- |
| **Tên không nói ý định** | `tmp`, `stuff`, `handle()` | Muốn hiểu phải đọc toàn bộ phần triển khai |
| **Thiếu đơn vị hoặc phạm vi** | `timeout`, `amount`, `date` | Không biết giây/millisecond, tiền nào, ngày tạo hay hết hạn |
| **Nhầm vai trò** | `users` nhưng chỉ giữ một `User` | Nơi gọi dễ hiểu sai số lượng và cách sử dụng |
| **Hứa một hành vi khác thực tế** | `getInvoice()` nhưng lại gửi email | Che side effect và làm hợp đồng gọi hàm sai lệch |
| **Tên rộng hơn trách nhiệm** | `DataManager` chỉ kiểm tra giá đơn hàng | Không gợi được vị trí của logic khi tìm kiếm |
| **Tên quá chi tiết về cách cài đặt** | `calculateTotalByForLoop()` | Khi đổi thuật toán, tên trở nên sai dù ý định không đổi |

**Một tên là dấu hiệu cần điều tra, không phải bằng chứng tự động về bug.** Cần kiểm tra thành phần thực sự làm gì và hợp đồng yêu cầu điều gì. Nếu hàm không chỉ mang tên sai mà còn tính sai theo đặc tả, đó là hai vấn đề: naming smell và lỗi chức năng.

## 2. Ví dụ xuyên suốt: công thức giá đúng nhưng tên khó đọc

Giả sử sản phẩm bán hàng có quy tắc minh họa: cộng tiền hàng theo giá và số lượng, giảm **10%** khi đã được xác định đủ điều kiện ưu đãi, cộng **50.000 VND** cho giao hàng vùng xa. Giá nhập là số nguyên VND và không xét thuế trong ví dụ này.

### 2.1. Trước khi đổi tên

~~~typescript
function calc(
  x: Array<{ p: number; q: number }>,
  y: boolean,
  z: boolean
): number {
  let a = 0;
  for (const v of x) {
    a += v.p * v.q;
  }
  if (y) a = Math.round(a * 0.9);
  if (z) a += 50_000;
  return a;
}

const total = calc([{ p: 100_000, q: 2 }], true, true);
// total === 230_000
~~~

Để biết `calc()` có tính giá vốn, báo giá, thuế hay doanh thu không, người đọc phải xem thuật toán và nơi gọi. `y` có thể là “khách hàng VIP”, “mã giảm giá hợp lệ” hoặc “được phép khuyến mãi”; `z` cũng không tự nói đó là vùng giao hàng. Tên `a`, `p`, `q` giấu đơn vị tiền và ý nghĩa số lượng.

Việc thuật toán trả đúng `230_000` theo giả định **không loại bỏ smell về tên**. Đây chủ yếu là **rủi ro đọc hiểu và thay đổi**: người sửa dễ đảo hai cờ boolean hoặc nhầm điều kiện ưu đãi.

### 2.2. Sau khi đặt lại tên theo ý định

~~~typescript
type OrderLine = {
  unitPriceVnd: number;
  quantity: number;
};

function calculateQuotedTotalVnd(
  lines: OrderLine[],
  isDiscountEligible: boolean,
  isRemoteDelivery: boolean
): number {
  const subtotalVnd = lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );

  const discountedSubtotalVnd = isDiscountEligible
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
  const remoteDeliveryFeeVnd = isRemoteDelivery ? 50_000 : 0;

  return discountedSubtotalVnd + remoteDeliveryFeeVnd;
}

const quotedTotalVnd = calculateQuotedTotalVnd(
  [{ unitPriceVnd: 100_000, quantity: 2 }],
  true,
  true
);
// quotedTotalVnd === 230_000
~~~

Tên mới giúp nhận ra:

- `OrderLine` là một dòng hàng; `quantity` và `unitPriceVnd` có vai trò khác nhau.
- `calculateQuotedTotalVnd()` **tính** giá báo dự kiến, **không** thu tiền, lưu đơn hoặc gửi thông báo.
- Hai cờ mô tả điều kiện; `discountedSubtotalVnd` và `remoteDeliveryFeeVnd` cho thấy thành phần của tổng.
- Hậu tố `Vnd` có ích vì hệ thống có thể trao đổi các đại lượng tiền hoặc đơn vị khác nhau.

Đây là ví dụ đổi tên và làm rõ biến trung gian mà **không chủ ý thay đổi quy tắc tính**. Dù vậy, hai đối số `true, true` tại nơi gọi vẫn khó đọc. Nếu API được sử dụng rộng rãi, có thể cân nhắc gom điều kiện vào một đối tượng có tên rõ thay vì giữ các **positional booleans**:

~~~typescript
type QuoteOptions = {
  isDiscountEligible: boolean;
  isRemoteDelivery: boolean;
};

function quoteTotalVnd(lines: OrderLine[], options: QuoteOptions): number {
  return calculateQuotedTotalVnd(
    lines,
    options.isDiscountEligible,
    options.isRemoteDelivery
  );
}

const quotedTotal = quoteTotalVnd(
  [{ unitPriceVnd: 100_000, quantity: 2 }],
  { isDiscountEligible: true, isRemoteDelivery: true }
);
~~~

Ở đây, thêm `QuoteOptions` **đổi hình dạng API**, nên là bước thiết kế riêng cần đối chiếu nơi gọi, khả năng tương thích và test. Không nên mặc định mọi tên thiếu rõ ràng đều cần thêm kiểu hoặc lớp mới.

## 3. Nhận diện Mysterious Name ở biến

Biến giữ dữ liệu ngay tại thời điểm đọc code; tên của biến nên phản ánh **ý nghĩa**, không chỉ dạng dữ liệu.

| Dấu hiệu | Tên nên xem lại | Tên có thể phù hợp hơn | Ngữ cảnh phải kiểm tra |
| --- | --- | --- | --- |
| Không biết đơn vị | `timeout = 3000` | `requestTimeoutMs = 3000` | Giá trị thực sự là milliseconds hay seconds? |
| Không biết thời điểm | `date` | `paymentDueAt` | Đây là hạn thanh toán, ngày tạo hay ngày cập nhật? |
| Không biết đại lượng tiền | `amount` | `subtotalVnd` | Trước/sau giảm giá, có thuế hay chưa? |
| Số ít/số nhiều sai | `customer` nhưng là mảng | `customers` | Mảng hay một đối tượng, có thể rỗng không? |
| Cờ boolean mơ hồ | `flag`, `status`, `ok` | `isOrderPaid`, `hasPermission` | Boolean biểu thị sự kiện, điều kiện hay trạng thái? |
| Thuật ngữ viết tắt không rõ | `dsc`, `cnt2` | `discountRate`, `failedAttemptCount` | Đội ngũ có quy ước thuật ngữ nào đã được hiểu chung không? |

### 3.1. Boolean nên đọc thành một mệnh đề

~~~typescript
// Khó hiểu: "ok" là hợp lệ theo điều kiện nào?
const ok = order.paymentStatus === "PAID";

// Diễn đạt được điều kiện đang kiểm tra:
const isPaymentCompleted = order.paymentStatus === "PAID";
~~~

`isPaymentCompleted` chỉ tốt khi trạng thái `PAID` thực sự có nghĩa thanh toán hoàn tất trong miền. Nếu `PAID` mới là “đã ghi nhận yêu cầu thanh toán” thì tên này vẫn gây hiểu nhầm. **Tên phải trung thành với ngữ nghĩa thực tế**, không chỉ thêm tiền tố `is` hoặc `has`.

Tránh phủ định kép như `if (!isNotEligible)`. Nếu thật sự cần điều kiện phủ định, tên `isEligible` và một phép phủ định đơn có thể dễ đọc hơn. Dẫu vậy, tên phủ định như `isDisabled` là hợp lệ khi đó là trạng thái chính thức của miền.

### 3.2. Độ rộng phạm vi quyết định độ cụ thể

~~~typescript
// Ngữ cảnh ngắn và rất rõ: i là chỉ số vòng lặp.
for (let i = 0; i < lines.length; i++) {
  console.log(lines[i].quantity);
}

// Ngữ cảnh chứa nhiều loại chỉ số: nên phân biệt.
for (let orderIndex = 0; orderIndex < orders.length; orderIndex++) {
  const order = orders[orderIndex];
  // Xử lý các dòng của đơn này ở đây.
}
~~~

Không có quy tắc “tên càng dài càng tốt”. Tên `orderOrderLineItemsCollection` có thể gây nhiễu hơn `lines` bên trong một hàm `calculateOrderSubtotal`. Mục tiêu là **giảm lượng ngữ cảnh người đọc phải tự suy ra**, không tăng số ký tự.

## 4. Nhận diện Mysterious Name ở hàm

Tên hàm là một phần của **hợp đồng hành vi**: hàm làm gì, trả gì, có side effect gì, và trong điều kiện nào?

### 4.1. Tên mơ hồ vì không nêu hành động

~~~typescript
// Không cho biết kết quả hay tác động:
function process(data: OrderLine[]): number {
  return data.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

// Phản ánh đúng hành vi tính toán thuần:
function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

`process`, `handle`, `execute`, `run`, `doWork` đôi khi hợp lý khi đặt trong giao diện framework có hợp đồng rõ; ở một dịch vụ nghiệp vụ được gọi trực tiếp, chúng thường quá rộng. Hãy hỏi: **nếu chỉ nhìn nơi gọi, người đọc có đoán được mục đích không?**

### 4.2. Tên gây hiểu nhầm vì che tác động

~~~typescript
// Tên hứa "đọc", nhưng ví dụ này có ghi trạng thái.
async function getInvoice(invoiceId: string): Promise<Invoice> {
  const invoice = await repository.findById(invoiceId);
  await repository.markAsViewed(invoiceId);
  return invoice;
}
~~~

Nếu đây là chức năng vừa tải vừa ghi nhận lượt xem theo yêu cầu, tên như `getAndMarkInvoiceViewed` có thể rõ hơn; hoặc cân nhắc tách hành vi đọc và ghi khi hợp đồng hệ thống cho phép. Nếu logic đánh dấu “đã xem” là một hiệu ứng bắt buộc, cần **ghi rõ trong hợp đồng** và kiểm tra tính nhất quán, retry, audit. Chỉ đổi tên chưa giải quyết được các vấn đề side effect ấy.

Các cặp động từ thường gợi kỳ vọng khác nhau, nhưng vẫn phụ thuộc quy ước dự án:

| Động từ | Ý định thường gợi ra | Câu hỏi xác minh |
| --- | --- | --- |
| `calculate` / `compute` | Tính kết quả, thường không có side effect | Có cập nhật trạng thái, gọi IO hay không? |
| `find` | Tìm kiếm, có thể không có kết quả | Trả `null`, `undefined` hay ném lỗi khi không tìm thấy? |
| `require` / `getOrThrow` | Lấy giá trị hoặc thất bại | Kỳ vọng lỗi được thể hiện thế nào? |
| `fetch` / `load` | Lấy dữ liệu từ nguồn nào đó | Tên có cần phân biệt network, cache hay database không? |
| `save` / `persist` | Ghi dữ liệu | Ghi tạm, ghi bền vững hay gửi hàng đợi? |
| `reserve` / `release` | Đổi trạng thái tài nguyên | Có tính idempotent hay phát sinh side effect khác không? |
| `is` / `has` / `can` | Kiểm tra điều kiện hoặc quyền | Kết quả có phản ánh đúng ý nghĩa boolean không? |

Tên đúng còn cần tương thích **hành vi lỗi**: `findById()` thường được mong chờ có thể không tìm thấy; `requireById()` thường được mong chờ ném lỗi, nếu đó là convention của đội. Tránh coi quy ước đặt tên của một framework là luật chung cho mọi dự án.

### 4.3. Khi hàm vừa có tên khó hiểu vừa có Long Method

Hàm `processOrder()` gồm kiểm tra tồn kho, tính giá, lưu đơn và gửi email có thể mang **hai dấu hiệu**: tên quá rộng và trách nhiệm quá nhiều. Việc đổi tên thành `validateCalculateReserveSaveAndNotifyOrder()` liệt kê được nhiều bước nhưng làm lộ vấn đề thiết kế: một tên quá dài có thể là triệu chứng hàm cần **Extract Function/Method** hoặc phân tách trách nhiệm. Hãy xác minh trước khi refactor.

## 5. Nhận diện Mysterious Name ở lớp

Tên lớp nên gợi ra **vai trò ổn định** trong kiến trúc hoặc miền nghiệp vụ. Các tên `Manager`, `Helper`, `Util`, `Handler`, `Service` không sai tự thân, nhưng thường cần kiểm tra xem chúng có che một trách nhiệm cụ thể hay chứa nhiều trách nhiệm không liên quan.

### 5.1. Đổi tên khi trách nhiệm đã rõ

Giả sử lớp `DataManager` chỉ nhận danh sách dòng hàng và tính tổng tiền báo giá. Trong bối cảnh đó, `QuoteCalculator` hoặc `OrderPricingCalculator` có thể thể hiện đúng vai trò hơn:

~~~typescript
// Trước: không rõ "Data" nào đang được quản lý.
class DataManager {
  calculate(lines: OrderLine[]): number {
    return calculateSubtotalVnd(lines);
  }
}

// Sau: lớp và phương thức diễn đạt đúng trách nhiệm.
class QuoteSubtotalCalculator {
  calculateSubtotalVnd(lines: OrderLine[]): number {
    return calculateSubtotalVnd(lines);
  }
}
~~~

Ví dụ chỉ minh họa đổi tên. Lớp `QuoteSubtotalCalculator` rất mỏng và có thể **không cần tồn tại** nếu dự án chủ đích dùng một hàm thuần. Không thêm lớp chỉ để có tên “đẹp”. Lựa chọn cuối cùng phụ thuộc kiến trúc, ranh giới công khai và chính sách dependency của hệ thống.

### 5.2. Khi tên lớp và trách nhiệm không khớp

Xét lớp tên `InvoiceFormatter` nhưng vừa tính thuế, ghi database, gửi biên nhận và xuất PDF. Có hai câu hỏi tách biệt:

1. **Tên có phản ánh hành vi?** Không: `Formatter` thường chỉ gợi công việc trình bày dữ liệu, trong khi lớp còn có IO và tính nghiệp vụ.
2. **Thiết kế có quá nhiều trách nhiệm?** Có thể: đây là ứng viên **Large Class**, cần xem toàn lớp, lý do thay đổi, dependency và phạm vi test.

Đổi tên thành `InvoiceEverythingService` chỉ làm nhãn mô tả sự hỗn tạp, không làm lớp dễ bảo trì. Có thể cần tách `InvoiceTaxCalculator`, `InvoiceRepository`, `InvoicePdfRenderer` hoặc điều phối ở một tầng thích hợp **sau khi xác nhận ranh giới trách nhiệm**.

Đặc biệt, một lớp tên `PaymentService` **có thể hoàn toàn đúng** nếu trong dự án nó là application service điều phối thanh toán theo một use case rõ ràng. Không kết luận smell chỉ vì hậu tố `Service`.

## 6. Nhận diện Mysterious Name ở mô-đun

Tên mô-đun hoặc package phải giúp người phát triển tìm **đúng nơi sở hữu một khái niệm hoặc năng lực**. Các folder `common`, `misc`, `shared`, `helpers` trở nên khó hiểu khi chứa nhiều quy tắc nghiệp vụ không liên quan và không ai biết nên thêm logic mới ở đâu.

Ví dụ cấu trúc cần xem xét:

~~~text
src/
  utils/
    data.ts
    calc.ts
    helper.ts
  services/
    manager.ts
~~~

Nếu qua kiểm tra, `calc.ts` chỉ chứa phép tính báo giá và `data.ts` chỉ xử lý hạn thanh toán, có thể tổ chức theo phạm vi như sau:

~~~text
src/
  orders/
    pricing/
      quote-total.ts
  billing/
    due-date.ts
~~~

Tên `orders/pricing/quote-total.ts` giúp reviewer biết nên tìm thuật toán báo giá ở đâu; `billing/due-date.ts` giúp phân biệt thời hạn thanh toán với ngày đặt hàng. Đây là **một cách tổ chức minh họa**, không phải cấu trúc bắt buộc cho mọi repository.

### 6.1. Module name phụ thuộc ranh giới kiến trúc

Trước khi đổi `shared` thành `billing`, hãy hỏi:

- Module đang cung cấp **quy tắc miền** hay chỉ những tiện ích kỹ thuật thật sự dùng chung?
- Những lớp nào phụ thuộc vào module? Chuyển tên hoặc vị trí có tạo dependency đảo chiều/vòng lặp không?
- Tên nên phản ánh **khả năng nghiệp vụ** (`pricing`, `inventory`) hay **tầng kỹ thuật** (`http`, `persistence`)? Dự án đang tổ chức theo cách nào?
- Import path có là **public package specifier**, API cho plugin, chuỗi cấu hình hoặc tên route đang được dùng bên ngoài không?

`shared` có thể là tên chấp nhận được đối với một tập utility liên miền có chính sách rõ ràng. Vấn đề là tên đã trở thành “nơi đổ mọi thứ” và không còn cho biết trách nhiệm, chứ không phải từ `shared` tự nó là code smell.

### 6.2. Đổi tên file/module không chỉ là sửa nhãn

Trong dự án TypeScript/JavaScript, một lần đổi `utils/calc.ts` thành `orders/pricing/quote-total.ts` có thể ảnh hưởng:

- Các import, export, re-export/barrel file và alias trong cấu hình build.
- Các đường dẫn động trong `import()`, `require()`, config, dependency injection hoặc plugin registration.
- Test, script build, đường dẫn tài liệu và cách công cụ đóng gói module.
- Tên package được publish hoặc đường dẫn tiêu thụ từ ứng dụng khác.

Đổi tên đường dẫn có phân biệt chữ hoa/chữ thường cũng cần kiểm tra trên filesystem và môi trường CI tương ứng. **Rename Module** có thể là refactoring cấu trúc an toàn khi mọi tham chiếu được cập nhật và xác minh; không được mặc định nó chỉ giống đổi tên một biến cục bộ.

## 7. Phân biệt Mysterious Name với các code smell liên quan

Mysterious Name thường đi cùng các smell trong phạm vi module, nhưng quan hệ không phải lúc nào cũng là nguyên nhân trực tiếp.

| Dấu hiệu xuất hiện cùng | Cách nhận biết mối quan hệ | Khi nào đổi tên là chưa đủ? |
| --- | --- | --- |
| **Long Method** | Hàm `process()` vừa có tên mơ hồ vừa trộn nhiều bước xử lý | Khi phương thức thực sự nhiều trách nhiệm, cần xem **Extract Method** |
| **Large Class** | Lớp `DataManager` chứa các nhóm logic độc lập | Đổi thành `ApplicationManager` không thay đổi mức gắn kết của lớp |
| **Duplicate Code** | Hai hàm `calc1()`, `calc2()` không nói rõ có cùng quy tắc hay không | Nếu cùng tri thức nghiệp vụ được duy trì hai nơi, cần đánh giá trích xuất logic chung |
| **Feature Envy** | Phương thức `doCustomerStuff()` lấy nhiều dữ liệu của `Customer` | Phải xác định ai sở hữu hành vi trước khi **Move Method** |
| **Shotgun Surgery** | Mô-đun `common` chứa quy tắc rải rác, mỗi đổi chính sách phải sửa nhiều nơi | Tổ chức lại quyền sở hữu quy tắc và dependency khi có bằng chứng |

Ví dụ, nếu hàm tên `process` chứa 150 dòng, **Mysterious Name** chỉ là phần bạn nhìn thấy đầu tiên. Đổi thành `processPayment` giúp tìm kiếm, nhưng nếu hàm tính phí, gọi cổng thanh toán, gửi email và cập nhật thống kê, phải đánh giá trách nhiệm và side effect riêng.

Ngược lại, một biến tên `x` trong phép tính đơn giản có thể chỉ cần **Rename Variable**, không cần tạo class, tách module hoặc dựng design pattern. Kỹ thuật refactoring phải **tỷ lệ với bằng chứng và chi phí thay đổi**.

## 8. Quy trình chẩn đoán: quan sát, đối chiếu, xác minh rồi đổi tên

### Bước 1 — Ghi lại tên nghi vấn và nơi sử dụng

Thay vì chỉ viết “tên này xấu”, nêu rõ điều gì đang thiếu:

> `amount` được truyền từ API giá sang xử lý thanh toán; không rõ đây là giá trước hay sau thuế và đơn vị VND hay đồng tiền khác. Các nơi gọi hiện phải mở phần tính toán để đoán.

Ghi nhận **phạm vi sử dụng**: biến cục bộ, tên hàm public, lớp được export hay đường dẫn module. Rủi ro đổi tên tăng khi tên đi qua nhiều ranh giới.

### Bước 2 — Tìm ý định từ nguồn tin cậy

Đọc nơi khai báo, nơi gọi, test, kiểu dữ liệu, tài liệu API và đặc tả nghiệp vụ. Khi có nhiều cách hiểu, hỏi người hiểu miền thay vì suy đoán từ một phép tính. Đối chiếu với **ngôn ngữ chung của đội** (ubiquitous language): nếu nghiệp vụ gọi là “số dư khả dụng”, tên `availableBalance` có thể rõ hơn `moneyLeft`.

Chú ý hai khả năng:

- **Tên sai, hành vi đúng:** có thể chỉ cần đổi tên và cập nhật tham chiếu.
- **Tên gợi đúng một yêu cầu nhưng hành vi thực tế khác:** cần xác định hành vi nào mới là chuẩn. Nếu code sai đặc tả, đây còn là lỗi chức năng, không được dùng rename để “hợp thức hóa” lỗi.

### Bước 3 — Thử tên mới tại nơi gọi

Tên cần được kiểm tra **trong câu mã thực tế**, không chỉ khi đứng một mình:

~~~typescript
// Cần đọc định nghĩa để hiểu:
const value = calc(lines, true, false);

// Có thêm ý nghĩa, nhưng hai boolean còn khó phân biệt:
const quotedTotalVnd = calculateQuotedTotalVnd(lines, true, false);

// Thể hiện trực tiếp điều kiện tại nơi gọi:
const quote = quoteTotalVnd(lines, {
  isDiscountEligible: customerHasValidPromotion,
  isRemoteDelivery: deliveryZone === "REMOTE"
});
~~~

Khi tên mới khiến nơi gọi quá dài hoặc lộ các chi tiết nội bộ, đó có thể là tín hiệu **đường biên trừu tượng chưa phù hợp**. Đừng tiếp tục nối thêm từ vô hạn; cân nhắc kiểu dữ liệu, API hoặc vị trí trách nhiệm thích hợp, với test bảo vệ.

### Bước 4 — Kiểm tra độ chính xác và nhất quán

Đối chiếu các quy tắc đặt tên mà đội đang sử dụng:

1. Cùng một khái niệm có đang mang nhiều tên không, như `customerId`, `clientKey`, `userCode`? Nếu thực sự khác nghĩa, cần **giữ phân biệt**.
2. Tên có mâu thuẫn với kiểu và hành vi không? `orderIds` có phải collection? `isActive` có thực sự boolean?
3. Tên có gợi đúng đơn vị, múi giờ, trạng thái và phạm vi khi các yếu tố đó quan trọng không?
4. Tên có bị buộc theo framework, giao thức hoặc public API không? Nếu có, cần kế hoạch tương thích.
5. Tên mới có truyền đạt **ý định ổn định**, thay vì mô tả cách cài đặt có thể thay đổi không?

Không cần sửa mọi chữ viết tắt. `HTTP`, `URL`, `ID` hoặc một từ viết tắt miền được đội thống nhất có thể ngắn gọn và rõ. Điều đáng tránh là viết tắt chỉ người viết mã mới hiểu, hoặc viết tắt được dùng với nhiều nghĩa không nhất quán.

### Bước 5 — Refactor trong phạm vi an toàn

- Với **biến cục bộ**, dùng chức năng rename symbol của IDE/compiler-aware tool và kiểm tra shadowing, destructuring, ngữ cảnh đóng biến.
- Với **hàm/lớp được export**, cập nhật các call site, import, type/interface và test; xác minh phần tên có thuộc API công khai không.
- Với **module**, cập nhật đường dẫn, re-export, cấu hình alias, script, dynamic imports và người dùng bên ngoài nếu có.
- Với **tên có trong serialization, database, route, config hoặc reflection**, không tự động xem đổi tên nội bộ là đổi được định dạng bên ngoài. Có thể cần ánh xạ giữ key cũ, alias hoặc quá trình chuyển đổi tương thích.

Ví dụ, API công khai nhận JSON `{ "customer_id": "..." }` có thể vẫn giữ key `customer_id` trong payload, trong khi code nội bộ dùng `customerId`. Đổi field JSON tùy tiện sẽ làm client cũ hỏng, dù tên mới nhất quán hơn với TypeScript.

### Bước 6 — Xác minh và đánh giá hiệu quả

Với refactoring chỉ đổi tên, các phép kiểm tra thích hợp là **typecheck/build**, test liên quan, kiểm tra import/exports và review diff nhằm bảo đảm hợp đồng và hành vi giữ nguyên. Khi đổi public API hoặc module path, cần kiểm tra khả năng tương thích với bên ngoài.

Đừng ép phải có một thang điểm đặt tên. Một số bằng chứng thực dụng:

| Bằng chứng | Tín hiệu cải thiện | Giới hạn |
| --- | --- | --- |
| Người review hiểu ý nghĩa ở call site mà không mở nhiều file | Giảm chi phí đọc và suy đoán | Có yếu tố chủ quan, cần bối cảnh cùng chuyên môn |
| Số lần phải tra định nghĩa để hiểu tham số giảm | Tên có tính tự mô tả tốt hơn | Không thay thế việc kiểm chứng hành vi |
| Code search cho một khái niệm ra đúng nơi phụ trách | Hỗ trợ điều hướng và thay đổi | Không chứng minh đã xử lý Duplicate Code hoặc Shotgun Surgery |
| Test/typecheck vẫn xanh, diff không đổi logic | Có bằng chứng hành vi được giữ | Test có thể thiếu và không bao phủ dynamic references |

Các chỉ số như **độ dài tên**, tỷ lệ viết tắt hay số từ trong tên chỉ là gợi ý. Tên dài không nhất thiết tốt, tên ngắn không nhất thiết xấu; tiêu chí chính là **độ chính xác, ngữ cảnh và tính ổn định của ý định**.

## 9. Lỗi thường gặp khi chữa Mysterious Name

| Cách sửa dễ mắc | Vì sao kém hiệu quả | Cách nghĩ phù hợp |
| --- | --- | --- |
| Đổi `data` thành `importantData` | Chỉ thêm tính từ, chưa cho biết nội dung | Xác định thực chất là `invoiceLines`, `orderSummary`, v.v. |
| Đổi `process()` thành `processAllOrderThings()` | Vẫn không nói hợp đồng hoặc ranh giới | Tìm hành vi chính; xem cần tách trách nhiệm không |
| Thêm hậu tố kiểu dữ liệu mọi nơi (`nameString`, `itemsArray`) | Lặp thông tin type system đã cho biết | Thêm đơn vị/ý nghĩa khi thực sự giúp tránh nhầm |
| Gộp nhiều khái niệm khác nhau về một tên | Làm mất phân biệt miền, dễ tạo bug | Giữ tên khác nhau cho ý nghĩa khác nhau |
| Đổi toàn bộ tên lẫn sửa logic trong một diff lớn | Khó xác nhận nguồn thay đổi hành vi | Khi có thể, tách rename khỏi sửa bug/refactor cấu trúc |
| Dùng tìm-thay thế chuỗi thô cho mọi symbol | Có thể thay comment, string, symbol trùng tên hoặc bỏ sót dynamic references | Dùng rename theo ngữ nghĩa và kiểm tra mọi ranh giới |
| Đổi tên package/import công khai không chuẩn bị | Người dùng bên ngoài không resolve được module | Lập đường tương thích, migration/deprecation khi cần |

Một tên “đúng hơn” không cứu được lớp đang vi phạm trách nhiệm, cũng không cứu được công thức tính sai. Kết luận điều tra phải xác định rõ **naming smell** hay **vấn đề thiết kế/hành vi bổ sung**.

## 10. Bài luyện tự kiểm tra

Hãy đọc các tình huống, thử đề xuất tên và nói thêm **bằng chứng cần tìm** trước khi quyết định.

**Tình huống A — Biến.** Trong hàm gửi nhắc thanh toán, `const d = new Date(invoice.dueAt)`; sau đó `d` được so với thời gian hiện tại. `d` mang ý nghĩa gì?

**Tình huống B — Hàm.** `getCustomerSummary(customerId)` đọc dữ liệu rồi âm thầm cập nhật `lastViewedAt`. Tên có phản ánh toàn bộ hành vi không?

**Tình huống C — Lớp.** `ReportManager` chứa logic phân quyền, dựng PDF, lịch gửi email và ghi audit. Có thể kết luận ngay Large Class không?

**Tình huống D — Module.** `shared/helpers.ts` chứa cả cách tính phí giao hàng và tiện ích chuẩn hóa chuỗi dùng toàn dự án. Cần đổi tên hay tách file?

**Tình huống E — Biến cục bộ.** Trong hàm 3 dòng chỉ có một vòng lặp `for (let i = 0; i < 5; i++)`, reviewer muốn đổi `i` thành `currentIndexOfEachIteration`. Có cần thiết không?

### Gợi ý trả lời

| Tình huống | Nhận định hợp lý | Cách xử lý có thể cân nhắc |
| --- | --- | --- |
| **A** | `d` là **thời điểm đến hạn thanh toán** nếu `dueAt` có ý nghĩa đó; cần xác minh kiểu thời gian/múi giờ | `paymentDueAt` hoặc `invoiceDueAt`; chọn tên phù hợp với cách dự án biểu diễn thời gian |
| **B** | Có nguy cơ **tên che side effect** | Xác minh `lastViewedAt` có là hợp đồng bắt buộc không; đổi tên hoặc tách đọc/ghi nếu thiết kế cho phép |
| **C** | Tên rộng và nhiều nhóm trách nhiệm là **bằng chứng để điều tra** cả Mysterious Name và Large Class | Xem lịch sử thay đổi, phụ thuộc, test và trách nhiệm trước khi quyết định đổi tên hay tách lớp |
| **D** | Tên `helpers` không biểu thị nơi sở hữu **phí giao hàng**; hai loại logic khác nhau | Có thể chuyển chính sách sang `shipping/pricing`, giữ tiện ích kỹ thuật ở nơi dùng chung hợp lệ; cập nhật imports |
| **E** | `i` có thể đã đủ rõ trong phạm vi vòng lặp rất ngắn | Không cần sửa theo tiêu chí “phải dài hơn”; chỉ đổi khi có khả năng nhầm với chỉ số khác |

Điểm mấu chốt ở các câu A–D là **tên chỉ nên được chốt sau khi hiểu đúng ý nghĩa của thành phần**. Ví dụ A không nên tự ý đổi thành `createdAt` chỉ vì cả hai đều là thời gian; ví dụ C không thể kết luận lớp sai thiết kế chỉ từ hậu tố `Manager`.

## 11. Checklist ngắn khi review tên gọi

- [ ] Chỉ đọc nơi gọi, tôi có hiểu **ý định** của biến/hàm/lớp/mô-đun này không?
- [ ] Tên có phản ánh đúng **đơn vị, trạng thái, số lượng, thời điểm và side effect** cần thiết không?
- [ ] Có từ quá chung như `data`, `helper`, `process` mà ngữ cảnh không làm rõ được không?
- [ ] Tên có đang **nói dối** về hành vi, phạm vi hoặc trách nhiệm không?
- [ ] Khái niệm này có tên miền nghiệp vụ được đội dùng nhất quán chưa?
- [ ] Đây chỉ là naming smell, hay còn có Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery cần chứng minh riêng?
- [ ] Đổi tên có ảnh hưởng API, JSON, database, dynamic import, route, cấu hình hoặc package bên ngoài không?
- [ ] Sau đổi tên, test/build và các điểm tích hợp liên quan vẫn giữ hợp đồng mong đợi chứ?

**Thông điệp cần nhớ:** Mysterious Name không có nghĩa mọi tên ngắn đều sai. Đó là tình trạng **ý định thật của code bị che khuất hoặc bị tên gọi mô tả sai**. Hãy đọc ngữ cảnh, làm rõ hợp đồng, kiểm chứng bằng test và cách sử dụng thực tế, rồi chọn tên giúp người tiếp theo hiểu và thay đổi hệ thống an toàn hơn. Khi tên khó hiểu phản ánh một trách nhiệm đã bị đặt sai chỗ, **đổi tên là điểm bắt đầu để điều tra, không phải điểm kết thúc của refactoring**.
