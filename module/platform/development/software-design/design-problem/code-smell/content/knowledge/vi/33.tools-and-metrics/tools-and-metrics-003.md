# Diễn giải số dòng, số tham số và kích thước lớp trong bối cảnh

Một nhóm review một pull request và thấy `OrderPricingService` có 620 dòng, constructor nhận 9 dependency, còn method `calculateTotal` nhận 11 tham số. Một người đề nghị chia class vì "quá 500 dòng"; người khác đề nghị gom tham số vào một object để giảm con số từ 11 xuống 1. Cả hai thay đổi đều có thể hữu ích, nhưng **những con số đó chưa đủ để kết luận**. Class có thể chứa một thuật toán phức tạp nhưng cohesion cao; 11 tham số có thể là một giao thức rõ ràng; một object có 11 field có thể chỉ che giấu API khó hiểu.

Số dòng, số tham số và kích thước lớp là **tín hiệu định lượng để đặt câu hỏi**. Chúng giúp tìm vùng code cần xem xét, so sánh xu hướng và ưu tiên review. Chúng không trực tiếp đo trách nhiệm, độ dễ hiểu, mức coupling hoặc khả năng bảo trì. Muốn kết luận, cần đặt số liệu cạnh ngữ cảnh nghiệp vụ, cấu trúc phụ thuộc, lịch sử thay đổi và test.

Bài học thuộc chương **Công cụ và chỉ số** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc.

Trọng tâm của bài:

> **Đừng refactor vì một con số vượt ngưỡng tùy ý. Hãy dùng số dòng, số tham số và kích thước lớp để tìm câu hỏi cần điều tra: code đang làm bao nhiêu việc, những việc đó thay đổi vì lý do nào, và người gọi có phải biết quá nhiều chi tiết không?**

Ta sẽ phân biệt các cách đếm, đọc ba nhóm chỉ số trong ngữ cảnh, xem một ví dụ TypeScript trước–sau, kết hợp lịch sử thay đổi và test, rồi chọn công cụ/metric phù hợp để theo dõi xu hướng mà không biến số liệu thành mục tiêu hình thức.

## 1. Chỉ số là tín hiệu, không phải phán quyết

Một metric chỉ đo một thuộc tính được định nghĩa. Ví dụ:

- **Lines of Code (LOC):** số dòng theo một quy tắc đếm cụ thể;
- **Parameter count:** số tham số trong chữ ký một hàm/method;
- **Class size:** có thể là số dòng, số method, số field hoặc một tập metric khác;
- **Cyclomatic complexity:** số đường đi độc lập ước lượng từ cấu trúc điều khiển;
- **Cohesion/coupling:** các khái niệm về mức liên quan nội bộ và phụ thuộc giữa thành phần.

Không metric đơn lẻ nào trả lời đầy đủ câu hỏi "class này có một trách nhiệm không?".

### 1.1. Ba tầng khi diễn giải số liệu

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quan sát** | Công cụ đo được gì? | Class có 620 dòng theo bộ đếm hiện tại |
| **Giả thuyết** | Điều đó có thể báo hiệu điều gì? | Có thể class chứa nhiều workflow hoặc nhiều loại logic |
| **Kiểm chứng** | Bằng chứng nào xác nhận hoặc bác bỏ? | Method, caller, co-change, test, owner và các lý do thay đổi |

Không nhảy thẳng từ quan sát sang quyết định refactor. Hãy viết giả thuyết trước, rồi tìm bằng chứng.

### 1.2. Cùng một số liệu có thể mang ý nghĩa khác nhau

| Quan sát | Có thể là vấn đề khi... | Có thể hợp lý khi... |
| --- | --- | --- |
| File 700 dòng | Chứa nhiều trách nhiệm, nhiều nhánh thay đổi độc lập | Là generated code, bảng dữ liệu hoặc parser đặc thù có cohesion cao |
| Method 90 dòng | Trộn validation, I/O, policy và formatting | Là thuật toán tuần tự có một mục đích rõ, được đặt tên tốt và có test |
| Hàm 8 tham số | Caller phải phối hợp nhiều khái niệm và thường truyền sai thứ tự | Mỗi tham số là một lựa chọn độc lập, rõ ràng và ổn định |
| Class 25 method | Method phục vụ nhiều nhóm nghiệp vụ không liên quan | Class là một façade/aggregate có API cohesive và các method nhỏ |
| Constructor 10 dependency | Một service gánh nhiều lý do thay đổi | Application orchestrator thật sự điều phối một workflow có 10 boundary |

### 1.3. Không đặt một ngưỡng phổ quát

Các ngưỡng như "method không quá 20 dòng", "class không quá 200 dòng" hay "hàm không quá 5 tham số" có thể dùng làm **quy ước cảnh báo ban đầu** của một đội, nhưng không phải định luật thiết kế.

Một ngưỡng chỉ hữu ích nếu:

- Phù hợp ngôn ngữ, framework và loại code;
- Được áp dụng nhất quán;
- Có cách xử lý ngoại lệ rõ;
- Tạo ra tín hiệu đủ tốt, không gây quá nhiều cảnh báo vô ích;
- Được xem lại khi kiến trúc hoặc codebase thay đổi.

Nếu nhóm chỉ tối ưu để qua rule, code có thể bị chia thành nhiều function/class vô nghĩa hoặc gom tham số vào object khó hiểu hơn.

## 2. Hiểu đúng số dòng code

"Số dòng" nghe đơn giản nhưng có nhiều cách đếm. Trước khi so sánh hai file hoặc đặt threshold, cần biết công cụ đang tính loại dòng nào.

### 2.1. Các loại LOC thường gặp

| Chỉ số | Đếm gì? | Cần lưu ý |
| --- | --- | --- |
| **Physical LOC** | Số dòng vật lý trong file | Một statement có thể trải qua nhiều dòng |
| **SLOC / Source LOC** | Dòng chứa source code theo quy tắc công cụ | Có thể bỏ dòng trống/comment; cách xử lý macro và continuation khác nhau |
| **Comment LOC** | Dòng comment | Comment dài không tự chứng minh code dễ hiểu |
| **Blank LOC** | Dòng trống | Phụ thuộc formatter |
| **Logical statements** | Số statement hoặc đơn vị logic được parser nhận diện | Khó so sánh xuyên ngôn ngữ |
| **Executable LOC** | Dòng có khả năng thực thi theo quy tắc công cụ | Không đồng nghĩa số nhánh hay độ phức tạp |

Một file có 100 dòng vật lý có thể chứa 30 statement hoặc 100 statement. Formatter có thể làm số dòng tăng mà logic không đổi.

### 2.2. Ví dụ cùng logic, khác số dòng

~~~ts
// Cách viết gọn
export function total(items: readonly number[]): number {
  return items.reduce((sum, item) => sum + item, 0);
}
~~~

~~~ts
// Cùng logic, xuống dòng nhiều hơn
export function total(
  items: readonly number[]
): number {
  return items.reduce(
    (sum, item) => {
      return sum + item;
    },
    0
  );
}
~~~

Hai phiên bản có số dòng vật lý khác nhau, nhưng không khác bản chất trách nhiệm. Không nên dùng physical LOC để kết luận phiên bản nào dễ bảo trì hơn nếu chưa xem style và ngữ nghĩa.

### 2.3. File nào cần loại khỏi phép đo?

Khi đo source code do đội phát triển duy trì, cần xác định phạm vi:

- Generated code và file build output;
- Vendor/dependency được copy vào repository;
- Snapshot, fixture lớn hoặc file dữ liệu;
- Schema/generated client;
- Migration;
- Test code;
- Configuration và markup;
- Notebook, SQL hoặc DSL.

Không có một cách loại trừ đúng cho mọi mục tiêu. Ví dụ, nếu muốn đo **gánh nặng bảo trì tổng thể**, test code cũng quan trọng. Nếu muốn đo production source, có thể tách riêng test/generated/vendor. Luôn ghi rõ phạm vi để so sánh được.

### 2.4. LOC không đo trực tiếp độ phức tạp

Một file 1.000 dòng chứa bảng mapping tĩnh có thể ít nhánh hơn một function 30 dòng với nhiều nhánh lồng nhau. Một parser 200 dòng có thể là một đơn vị cohesive; một method 40 dòng có thể vừa tính thuế, gửi email, cập nhật trạng thái và render HTML.

Hãy kết hợp LOC với:

- Cyclomatic/cognitive complexity;
- Số trách nhiệm và lý do thay đổi;
- Call graph/dependency graph;
- Cohesion/coupling;
- Lịch sử co-change;
- Test coverage và khả năng kiểm tra behavior.

## 3. Diễn giải kích thước method và Long Method

Method size thường được đo bằng số dòng, statement hoặc token. Kích thước lớn là dấu hiệu để đọc kỹ, nhưng **Long Method là vấn đề về mức độ tập trung và khả năng hiểu**, không phải phép đếm thuần túy.

### 3.1. Những dấu hiệu mạnh hơn số dòng

- Method có nhiều đoạn được đặt tên theo các giai đoạn nghiệp vụ khác nhau;
- Một nhóm dòng chỉ đọc dữ liệu, nhóm khác tính policy, nhóm khác ghi dữ liệu;
- Có nhiều biến tạm sống qua nhiều đoạn không liên quan;
- Nhiều mức lồng nhau khiến người đọc phải giữ nhiều điều kiện trong đầu;
- Cùng method có nhiều lý do để thay đổi;
- Caller chỉ cần một phần kết quả nhưng phải chạy toàn bộ workflow;
- Test phải dựng nhiều collaborator để kiểm tra một nhánh nhỏ.

Một method 15 dòng vẫn có thể là Long Method về mặt nhận thức nếu mỗi dòng chứa nhiều biểu thức và nhiều quyết định. Một method 80 dòng vẫn có thể dễ hiểu nếu đó là thuật toán tuần tự có các bước rõ và không trộn trách nhiệm.

### 3.2. Đừng nhầm số dòng với độ phức tạp điều khiển

Một method 40 dòng có thể có một nhánh đơn giản. Một method 20 dòng có thể chứa 8 nhánh và nhiều điều kiện kết hợp. Cyclomatic complexity thường dựa trên số điểm quyết định; cognitive complexity cố gắng phản ánh độ khó đọc do cấu trúc điều khiển/lồng nhau. Hai metric này có mục đích khác LOC.

### 3.3. Ví dụ method dài vì trộn nhiều công việc

~~~ts
export type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type CheckoutRequest = Readonly<{
  customerId: string;
  lines: readonly CartLine[];
  couponCode?: string;
  deliveryZone: "local" | "remote";
}>;

type CheckoutResult = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

class CheckoutService {
  async checkout(
    request: CheckoutRequest
  ): Promise<CheckoutResult> {
    // Validation đầu vào
    if (request.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    for (const line of request.lines) {
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0
      ) {
        throw new Error("Invalid cart line");
      }
    }

    // Tính subtotal
    let subtotalVnd = 0;
    for (const line of request.lines) {
      subtotalVnd += line.quantity * line.unitPriceVnd;
    }

    // Đọc và áp coupon
    let discountVnd = 0;
    if (request.couponCode) {
      const coupon = await this.coupons.find(request.couponCode);
      if (
        coupon &&
        coupon.customerId === request.customerId &&
        coupon.active
      ) {
        discountVnd = Math.min(
          Math.floor(subtotalVnd * coupon.rateBasisPoints / 10_000),
          coupon.maximumDiscountVnd
        );
      }
    }

    // Tính phí giao hàng
    let shippingVnd = request.deliveryZone === "local"
      ? 15_000
      : 45_000;
    if (subtotalVnd - discountVnd >= 300_000) {
      shippingVnd = 0;
    }

    // Lưu đơn và phát thông báo
    const totalVnd = subtotalVnd - discountVnd + shippingVnd;
    await this.orders.create({
      customerId: request.customerId,
      subtotalVnd,
      discountVnd,
      shippingVnd,
      totalVnd,
    });
    await this.email.sendCheckoutConfirmation(request.customerId);

    return {
      subtotalVnd,
      discountVnd,
      shippingVnd,
      totalVnd,
    };
  }

  // Dependency declarations omitted from this example.
  private coupons!: {
    find(code: string): Promise<{
      customerId: string;
      active: boolean;
      rateBasisPoints: number;
      maximumDiscountVnd: number;
    } | undefined>;
  };
  private orders!: {
    create(input: unknown): Promise<void>;
  };
  private email!: {
    sendCheckoutConfirmation(customerId: string): Promise<void>;
  };
}
~~~

Điều cần điều tra không phải method dài bao nhiêu dòng. Method này chứa ít nhất các nhóm hành vi:

1. Validation cart;
2. Tính subtotal;
3. Lấy và áp coupon;
4. Tính phí giao hàng;
5. Tính tổng;
6. Lưu đơn;
7. Gửi email.

Các nhóm có thể có owner và lý do thay đổi khác nhau. Đó là bằng chứng mạnh hơn con số LOC.

### 3.4. Hướng refactor

- Giữ validation ở boundary hoặc value object phù hợp;
- Tách phép tính subtotal/discount/shipping thành policy/function có input/output rõ;
- Để application use case điều phối dữ liệu và persistence;
- Gửi email qua event/notification handler nếu không cần đồng bộ trong request;
- Test từng policy độc lập và test workflow ở application boundary.

Không nhất thiết tạo một class cho mỗi đoạn. Một function thuần có thể là abstraction phù hợp hơn.

## 4. Diễn giải số tham số

Số tham số giúp đánh giá **chi phí sử dụng API**. Một hàm nhiều tham số có thể khiến caller khó nhớ thứ tự, truyền sai đơn vị hoặc phải biết quá nhiều khái niệm. Nhưng số lượng tham số không nói trực tiếp mức coupling hay cohesion.

### 4.1. Khi nhiều tham số thực sự gây rủi ro

- Nhiều tham số có cùng kiểu nguyên thủy như `number`, `string`, `boolean`;
- Thứ tự truyền khó nhớ;
- Một số tham số luôn xuất hiện cùng nhau;
- Caller phải đọc implementation để hiểu tham số có liên quan thế nào;
- Nhiều tham số tùy chọn tạo tổ hợp trạng thái khó kiểm thử;
- Thêm một quy tắc mới làm chữ ký liên tục thay đổi;
- Method cần một phần nhỏ dữ liệu từ object lớn nhưng nhận cả object;
- Một tham số boolean điều khiển hai hành vi khác nhau.

Ví dụ:

~~~ts
function createInvoice(
  customerId: string,
  subtotal: number,
  tax: number,
  discount: number,
  currency: string,
  country: string,
  dueDays: number,
  includePdf: boolean
): void {
  // ...
}
~~~

Caller có thể vô tình đảo `tax` và `discount`, hoặc truyền `dueDays` vào vị trí `country` nếu kiểu dữ liệu không giúp phát hiện. Một chữ ký dài cũng làm việc thêm field mới lan đến nhiều caller.

### 4.2. Số tham số không phản ánh semantics

Một hàm có 6 tham số được đặt tên tốt, mỗi tham số độc lập và cần thiết, có thể dễ dùng hơn hàm có 2 tham số mơ hồ:

~~~ts
calculate(a, b);
~~~

Vì vậy, hãy kiểm tra **số khái niệm mà caller phải phối hợp**, không chỉ đếm dấu phẩy.

### 4.3. Primitive obsession và đơn vị

~~~ts
function charge(
  accountId: string,
  amount: number,
  currency: string,
  timeout: number,
  retry: number
): Promise<void> {
  // ...
}
~~~

`amount` có thể là VND, cent hoặc số thực; `timeout` có thể là ms hoặc seconds; `retry` có thể là số lần tối đa hoặc số lần đã thử. Chữ ký này chứa ít tham số nhưng ngữ nghĩa chưa rõ.

Value object/type alias có thể làm rõ:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: "VND";
}>;

type RetryPolicy = Readonly<{
  maxAttempts: number;
  timeoutMs: number;
}>;

function charge(
  accountId: string,
  amount: Money,
  retryPolicy: RetryPolicy
): Promise<void> {
  // ...
}
~~~

Object có ích vì nhóm những dữ liệu có ý nghĩa cùng nhau. Nhưng nếu `RetryPolicy` chỉ gom hai giá trị không có lifecycle chung và không có behavior liên quan, một object có thể là ceremony không cần thiết.

## 5. Parameter Object: gom khái niệm, không giấu vấn đề

**Introduce Parameter Object** phù hợp khi nhiều tham số tạo thành một khái niệm có tên, được dùng cùng nhau hoặc có quy tắc/invariant chung.

### 5.1. Trước: nhiều tham số liên quan

~~~ts
function calculateShipping(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express",
  weightGrams: number,
  fragile: boolean
): number {
  // ...
  return 0;
}
~~~

### 5.2. Sau: input mô tả yêu cầu giao hàng

~~~ts
type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: "local" | "remote";
  speed: "standard" | "express";
  weightGrams: number;
  fragile: boolean;
}>;

function calculateShipping(
  request: ShippingRequest
): number {
  // ...
  return 0;
}
~~~

Caller giờ truyền một khái niệm `ShippingRequest`. Type có thể được validate ở boundary và mở rộng có kiểm soát.

### 5.3. Khi Parameter Object không có ích

~~~ts
type Everything = {
  customerId: string;
  emailTemplate: string;
  databaseTimeoutMs: number;
  taxRate: number;
  logLevel: string;
  shippingZone: string;
};

function processEverything(input: Everything): void {
  // ...
}
~~~

Object này gom dữ liệu không có cùng semantics chỉ để method có một tham số. Nó không làm API rõ hơn, không giảm coupling và có thể tạo một "parameter bag" khó kiểm soát.

### 5.4. Dấu hiệu Parameter Object tốt

- Có tên khái niệm mà người dùng API hiểu được;
- Các field thường được dùng cùng nhau;
- Có validation/invariant chung;
- Có lifecycle hoặc version phù hợp;
- Caller có thể tạo object từ một nguồn dữ liệu có ý nghĩa;
- Không buộc consumer biết những field không liên quan.

## 6. Tham số tùy chọn, boolean flag và overload

Một method có ít tham số vẫn có thể khó dùng nếu nhiều tham số tùy chọn tạo các tổ hợp không hợp lệ.

### 6.1. Boolean flag làm API mơ hồ

~~~ts
renderInvoice(invoice, true, false);
~~~

Caller không biết `true` có nghĩa là render PDF, gửi email hay bao gồm thuế. Hãy dùng object với tên field:

~~~ts
renderInvoice(invoice, {
  format: "pdf",
  includeTaxBreakdown: false,
});
~~~

Hoặc tách các hành động nếu chúng có tác dụng phụ khác nhau:

~~~ts
const pdf = renderInvoicePdf(invoice);
await sendInvoiceEmail(invoice, pdf);
~~~

### 6.2. Optional parameters có thể tạo trạng thái không hợp lệ

~~~ts
function schedule(
  date: Date,
  timezone?: string,
  recurrence?: string,
  endDate?: Date
): void {
  // ...
}
~~~

Có thể caller truyền `endDate` nhưng không có recurrence, hoặc timezone không phù hợp. Một discriminated union có thể diễn tả các biến thể hợp lệ:

~~~ts
type ScheduleRequest =
  | Readonly<{
      kind: "once";
      date: Date;
      timezone: string;
    }>
  | Readonly<{
      kind: "recurring";
      date: Date;
      timezone: string;
      recurrence: "daily" | "weekly";
      endDate?: Date;
    }>;
~~~

### 6.3. Overload có thể giúp hoặc làm khó

Overload hữu ích khi cùng một operation có các dạng đầu vào rõ ràng. Nếu overload chỉ tồn tại để hỗ trợ nhiều tổ hợp tham số tùy chọn, API có thể đang cần một model input tốt hơn.

### 6.4. Rest parameters không làm biến mất trách nhiệm

`fn(...args: unknown[])` làm số tham số trong chữ ký trông ít hơn nhưng chuyển validation và semantics sang runtime. Đừng xem đó là cách giải quyết parameter smell.

## 7. Diễn giải kích thước lớp

"Class size" không phải một metric duy nhất. Có thể đo:

- Physical LOC của class;
- Số method;
- Số field/property;
- Số public method;
- Weighted Methods per Class (WMC);
- Response for a Class (RFC);
- Coupling Between Objects (CBO);
- Cohesion metrics như LCOM;
- Số caller và nhóm trách nhiệm.

Mỗi metric mô tả một khía cạnh. Một class có nhiều method nhỏ không nhất thiết phức tạp; một class ít method có thể phụ thuộc vào nhiều module hoặc sở hữu nhiều state.

### 7.1. Số method và field

Số method/field tăng có thể báo hiệu class tích lũy trách nhiệm. Hãy xem:

- Các method có dùng chung cùng một nhóm state không?
- Có nhóm method chỉ dùng một số field riêng biệt không?
- Có method thuộc nhóm nghiệp vụ khác không?
- Có nhiều public API phục vụ nhiều loại consumer không?
- Một thay đổi nhỏ thường phải sửa nhiều method trong class không?

### 7.2. Weighted Methods per Class (WMC)

WMC thường được định nghĩa là tổng độ phức tạp của các method trong class. Cách tính phụ thuộc công cụ và metric configuration; có công cụ đơn giản dùng số method như trọng số, có công cụ dùng complexity của từng method.

WMC cao có thể gợi ý:

- Nhiều behavior;
- Nhiều đường đi cần kiểm thử;
- Class có thể khó hiểu hoặc khó thay đổi.

Nhưng WMC không nói method có cùng trách nhiệm hay không. Một class thuật toán có nhiều method cohesive vẫn có thể có WMC cao.

### 7.3. Response for a Class (RFC)

RFC thường đếm tập các method có thể được thực thi để đáp ứng một message gửi tới class, bao gồm method của class và các method được gọi trực tiếp/gián tiếp theo định nghĩa công cụ.

RFC cao có thể phản ánh:

- Nhiều hành vi được kích hoạt từ class;
- Nhiều phụ thuộc hoặc đường tương tác;
- Phạm vi test cần xem xét rộng hơn.

RFC phụ thuộc cách tool xây call graph và cách xử lý dynamic dispatch, reflection, callbacks, async. Đừng so số RFC giữa hai công cụ với cấu hình khác nhau như thể chúng là cùng một phép đo.

### 7.4. Coupling Between Objects (CBO)

CBO đo số lượng class/component khác mà một class phụ thuộc hoặc có liên kết theo quy tắc của công cụ. CBO cao có thể khiến thay đổi ở module khác lan tới class này.

Nhưng coupling không luôn xấu. Một application orchestrator có thể cần gọi nhiều port. Cần xem dependency đó có:

- Cùng phục vụ một use case cohesive;
- Được trừu tượng hóa qua contract phù hợp;
- Thay đổi độc lập hay cùng nhau;
- Bị lộ qua public API hay chỉ nằm trong adapter.

### 7.5. Lack of Cohesion in Methods (LCOM)

LCOM là một họ metric đo mức độ method trong class chia sẻ field/state. Có nhiều biến thể và công thức khác nhau. Một class có các nhóm method dùng các nhóm field tách biệt có thể có cohesion thấp, gợi ý nhiều trách nhiệm.

Tuy nhiên:

- Pure service có thể ít field nhưng vẫn cohesive quanh một policy;
- Getter/setter có thể làm metric lệch;
- Static method, inheritance và generated code ảnh hưởng kết quả;
- Một class không có state vẫn có thể có một trách nhiệm rõ.

Dùng LCOM để tìm nhóm method/field cần đọc, không tự động tách class theo con số.

## 8. Ví dụ Large Class: một class có nhiều nhóm thay đổi

Giả sử `OrderOperations` có các method:

- `calculateTax`;
- `calculateShipping`;
- `authorizePayment`;
- `capturePayment`;
- `renderInvoiceHtml`;
- `sendConfirmationEmail`;
- `loadOrder`;
- `saveOrder`;
- `cancelOrder`;
- `expireOrder`;
- `formatCurrency`;
- `writeAudit`.

Class này có thể có nhiều dòng và nhiều method, nhưng điều quan trọng là các nhóm method có lý do thay đổi khác nhau:

| Nhóm | Lý do thay đổi | Owner có thể phù hợp |
| --- | --- | --- |
| Thuế/phí | Chính sách giá, jurisdiction | Pricing/tax policy |
| Payment | Provider, quy trình authorize/capture/refund | Payment integration |
| Hóa đơn/email | Branding, ngôn ngữ, format | Presentation/notification |
| Order lifecycle | Invariant, trạng thái, nghiệp vụ | Order domain/application |
| Persistence | Schema, transaction, query | Repository adapter |
| Audit | Chính sách truy vết và bảo mật | Audit boundary |

Đây là bằng chứng của **nhiều lý do thay đổi**. Chỉ đếm method chưa đủ; cần xem co-change, caller và ownership.

### 8.1. Cohesion quan trọng hơn kích thước

Một class 300 dòng chứa một parser có thể cohesive. Một class 80 dòng chứa payment, email và tax có thể có nhiều trách nhiệm. Mục tiêu không phải làm mọi class nhỏ; mục tiêu là mỗi module có một lý do thay đổi rõ và boundary dễ hiểu.

### 8.2. Tách quá mức cũng có chi phí

Nếu tách 12 method thành 12 class mỗi class chỉ forward một lời gọi, ta có thể tạo:

- Nhiều indirection;
- Nhiều file khó điều hướng;
- Dependency graph phức tạp hơn;
- Interface không có semantics;
- Khó debug vì phải nhảy qua nhiều lớp.

Refactor nên tạo boundary có ý nghĩa, không chạy theo kích thước tối thiểu.

## 9. Kết hợp ba nhóm số liệu

Số dòng, số tham số và kích thước lớp mạnh hơn khi được đọc cùng nhau.

| LOC | Parameter count | Class size/coupling | Giả thuyết cần điều tra |
| --- | --- | --- | --- |
| Cao | Cao | Cao | Method/class có thể điều phối quá nhiều khái niệm và workflow |
| Cao | Thấp | Cao | Logic lớn hoặc nhiều nhánh; kiểm tra complexity và trách nhiệm |
| Thấp | Cao | Thấp | API khó gọi, có thể cần Parameter Object hoặc value type |
| Thấp | Thấp | Cao | Nhiều method nhỏ/field; kiểm tra cohesion và coupling |
| Cao | Thấp | Thấp | File dữ liệu/generated/thuật toán cohesive có thể hợp lý |
| Thấp | Cao | Cao | Class có API phức tạp dù code ít; kiểm tra caller và semantics |

Không nên dùng bảng này như luật phân loại. Nó giúp tạo giả thuyết để đọc code.

### 9.1. Ví dụ kết hợp tín hiệu

Giả sử một method có:

- 95 dòng;
- 10 tham số;
- 7 nhánh điều kiện;
- Nằm trong class 480 dòng, 24 method;
- 6 dependency constructor.

Đây là vùng đáng xem xét, nhưng vẫn chưa đủ kết luận. Hãy tìm:

- 10 tham số có cùng thuộc một input concept không?
- 95 dòng có các bước nghiệp vụ độc lập không?
- 24 method có chia thành nhóm field/state khác nhau không?
- 6 dependency có cùng phục vụ một use case không?
- Các thay đổi gần đây có thường sửa method này cùng nhiều module không?
- Test có phải mock cả 6 dependency chỉ để kiểm tra một phép tính không?

## 10. Đọc lịch sử thay đổi để hiểu metric trong ngữ cảnh

Một class lớn nhưng hiếm khi thay đổi có thể ít rủi ro hơn một class nhỏ thường xuyên thay đổi và gây lỗi. Lịch sử Git giúp đặt metric cạnh hành vi thực tế.

### 10.1. Code churn

**Code churn** thường là lượng dòng thêm/sửa/xóa trong một khoảng thời gian. Nó giúp tìm vùng code thay đổi nhiều.

Churn cao có thể do:

- Feature phát triển liên tục;
- Bug hotspot;
- Refactor đang diễn ra;
- Generated code được cập nhật;
- Formatting hoặc migration hàng loạt.

Không kết luận class kém thiết kế chỉ vì churn cao. Cần phân biệt thay đổi nghiệp vụ với thay đổi cơ học.

### 10.2. Co-change

Co-change xem những file nào thường thay đổi cùng nhau trong commit/PR. Nếu thay đổi policy thuế thường xuyên phải sửa `OrderOperations`, `InvoiceRenderer` và `PaymentAdapter`, có thể có coupling hoặc trách nhiệm bị trộn.

Nhưng co-change có thể là hợp lý nếu các file cùng hiện thực một requirement. Cần xem lý do thay đổi, không chỉ tương quan.

### 10.3. Hotspot

Hotspot thường kết hợp một thước đo hoạt động thay đổi (churn) với kích thước/độ phức tạp. Một vùng vừa phức tạp vừa thay đổi thường xuyên có thể đáng ưu tiên review hơn vùng chỉ lớn nhưng ổn định.

Không có một công thức hotspot duy nhất. Ghi rõ cách tính, khoảng thời gian, phạm vi file và cách xử lý generated/test.

### 10.4. Ví dụ ưu tiên review

| Thành phần | LOC | Churn 90 ngày | Sự cố gần đây | Ưu tiên điều tra |
| --- | ---: | ---: | ---: | --- |
| `LegacyReportParser` | 900 | Thấp | Không | Trung bình/thấp, kiểm tra khi có thay đổi |
| `OrderOperations` | 420 | Cao | Nhiều bug regression | Cao |
| `MoneyFormatter` | 70 | Thấp | Không | Thấp |
| `CampaignRules` | 180 | Cao | Lỗi ngưỡng biên | Cao |

Các số trong bảng là ví dụ minh họa. Mục tiêu là ưu tiên nơi có **độ phức tạp + tần suất thay đổi + tác động lỗi**, không phải class dài nhất.

## 11. Dùng test để xác minh giả thuyết metric

Metric tạo câu hỏi; test và code review giúp kiểm chứng. Trước khi refactor:

1. Xác định behavior quan trọng;
2. Viết hoặc chạy characterization tests cho behavior hiện tại;
3. Bổ sung edge cases mà metric khiến ta nghi ngờ;
4. Tách logic thuần để test riêng nếu cần;
5. Giữ integration tests cho transaction và side effect;
6. Sau refactor, xác minh behavior không đổi ngoài phần requirement được chủ động sửa.

### 11.1. Test số tham số nhiều có thật sự gây lỗi không?

Ví dụ hàm nhận các giá trị cùng kiểu:

~~~ts
function createTransfer(
  fromAccountId: string,
  toAccountId: string,
  amountVnd: number,
  requestedAtMs: number
): void {
  // ...
}
~~~

Caller có thể đảo hai account ID mà TypeScript không phát hiện. Test nên có các trường hợp xác minh source/destination, amount và timestamp. Một type riêng có thể giúp compiler ngăn lỗi:

~~~ts
type AccountId = string & { readonly __brand: "AccountId" };
type MoneyVnd = number & { readonly __brand: "MoneyVnd" };

type TransferRequest = Readonly<{
  from: AccountId;
  to: AccountId;
  amount: MoneyVnd;
  requestedAtMs: number;
}>;
~~~

Branded type chỉ giúp khi giá trị được tạo qua constructor/validator đáng tin cậy; ép kiểu tùy tiện có thể vô hiệu hóa bảo đảm. Parameter Object giúp tên field rõ hơn, nhưng cần validation ở boundary.

### 11.2. Test class lớn có nhiều trách nhiệm

Nếu một class vừa tính thuế vừa gửi email, test cần xác minh hai nhóm hành vi:

- Thuế được tính đúng theo policy và ngưỡng;
- Email được gửi đúng khi workflow đã đạt trạng thái cần thiết.

Nếu hai nhóm thay đổi độc lập, có thể tách test theo policy và notification boundary. Test không nên phải dựng payment provider chỉ để xác minh format email.

### 11.3. Test không thay thế việc xem caller

Một method có thể pass unit tests nhưng caller vẫn dùng sai API, truyền nhầm đơn vị hoặc dựa vào side effect ẩn. Cần xem call sites, contract, integration và behavior xuyên tầng.

## 12. Chọn kỹ thuật refactoring theo bằng chứng

| Bằng chứng | Kỹ thuật có thể phù hợp | Khi nào nên dùng |
| --- | --- | --- |
| Method dài vì các đoạn có mục đích riêng | **Extract Function / Extract Method** | Các đoạn có thể đặt tên và test độc lập |
| Method trộn query với write | **Separate Query from Modifier / CQS** | Caller cần phân biệt đọc và thay đổi |
| Tham số liên quan thường đi cùng nhau | **Introduce Parameter Object** | Chúng tạo thành một khái niệm có invariant |
| Nhiều primitive cùng biểu diễn một khái niệm | **Introduce Value Object** | Cần đơn vị, validation hoặc behavior |
| Class có nhóm method/field ít liên quan | **Extract Class / Move Method** | Có boundary và owner rõ |
| Class chứa nhiều lý do thay đổi | **Split by Responsibility / Extract Class** | Các nhóm thay đổi độc lập |
| Một class chỉ chuyển tiếp lời gọi | **Remove Middle Man** | Indirection không thêm contract hay policy |
| Nhiều caller lặp cùng quy tắc | **Move Function / Extract Policy** | Cùng semantics và ownership |
| API có boolean/optional tổ hợp khó hiểu | **Replace Parameter with Explicit Options / Discriminated Union** | Có các biến thể hành vi rõ |
| Class lớn nhưng cohesive | **Giữ nguyên, cải thiện tên/test/documentation** | Không có bằng chứng về nhiều trách nhiệm |
| Constructor nhiều port của một workflow | **Giữ orchestrator hoặc tách workflow con** | Dependency đều phục vụ cùng use case |

### 12.1. Ví dụ tách method theo trách nhiệm

~~~ts
export type Coupon = Readonly<{
  customerId: string;
  active: boolean;
  rateBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export function calculateSubtotal(lines: readonly CartLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  );
}

export function calculateCouponDiscount(
  subtotalVnd: number,
  coupon: Coupon | undefined,
  customerId: string
): number {
  if (
    !coupon ||
    !coupon.active ||
    coupon.customerId !== customerId
  ) {
    return 0;
  }

  const raw = Math.floor(
    subtotalVnd * coupon.rateBasisPoints / 10_000
  );
  return Math.min(raw, coupon.maximumDiscountVnd);
}
~~~

Hai function có input/output rõ và có thể test riêng. Không cần tạo `SubtotalCalculatorClass` và `CouponDiscountCalculatorClass` nếu function thuần đã đủ.

### 12.2. Ví dụ Parameter Object có ngữ nghĩa

~~~ts
type DeliveryRequest = Readonly<{
  zone: "local" | "remote";
  speed: "standard" | "express";
  weightGrams: number;
}>;

function quoteDelivery(request: DeliveryRequest): number {
  // ...
  return 0;
}
~~~

Object này mô tả một yêu cầu giao hàng. Nếu chỉ gom các tham số không liên quan, đừng tạo object để làm đẹp metric.

### 12.3. Ví dụ tách class theo lý do thay đổi

~~~ts
interface TaxPolicy {
  quote(subtotalVnd: number, countryCode: string): number;
}

interface ReceiptRenderer {
  render(input: ReceiptSnapshot): string;
}

interface OrderRepository {
  save(order: ConfirmedOrder): Promise<void>;
}

class PlaceOrder {
  constructor(
    private readonly tax: TaxPolicy,
    private readonly orders: OrderRepository
  ) {}

  async execute(input: PlaceOrderInput): Promise<ConfirmedOrder> {
    const taxVnd = this.tax.quote(
      input.subtotalVnd,
      input.countryCode
    );
    const order = buildConfirmedOrder(input, taxVnd);
    await this.orders.save(order);
    return order;
  }
}
~~~

Ví dụ cho thấy use case điều phối policy và persistence; renderer nằm ở boundary khác. Không phải dự án nào cũng cần interface cho mỗi class, và contract thực tế cần định nghĩa currency, error, tax version và transaction đầy đủ.

### 12.4. Test behavior sau khi tách function

Các đoạn **Vitest** dưới đây minh họa cách bảo vệ hành vi sau refactor. Chúng chưa được thực thi trong repository này; khi áp dụng cần đặt các function đã export vào module thực tế và dùng đúng cấu hình test của dự án.

~~~ts
// pricing-functions.test.ts
import { describe, expect, it } from "vitest";
import {
  calculateSubtotal,
  calculateCouponDiscount,
  type CartLine,
  type Coupon,
} from "./pricing-functions";

describe("pricing functions", () => {
  it("tính subtotal từ số lượng và đơn giá", () => {
    const lines: readonly CartLine[] = [
      { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000 },
      { sku: "PEN", quantity: 3, unitPriceVnd: 10_000 },
    ];

    expect(calculateSubtotal(lines)).toBe(130_000);
  });

  it("chỉ áp coupon đúng customer và giới hạn mức giảm", () => {
    const coupon: Coupon = {
      customerId: "customer-1",
      active: true,
      rateBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    };

    expect(calculateCouponDiscount(
      1_000_000,
      coupon,
      "customer-1"
    )).toBe(20_000);

    expect(calculateCouponDiscount(
      200_000,
      coupon,
      "customer-2"
    )).toBe(0);
  });
});
~~~

Test này không cần mock repository, email hay logger vì đang kiểm tra function thuần. Test không chứng minh class đã có đúng một trách nhiệm; nó chỉ bảo vệ behavior của hai phép tính. Việc phân chia trách nhiệm vẫn cần xem caller, owner và lịch sử thay đổi.

## 13. Công cụ đo và cách dùng

Công cụ giúp thu thập số liệu nhất quán. Trước khi thêm tool vào CI, hãy xác định **metric nào đang cần trả lời câu hỏi nào**.

### 13.1. Công cụ đếm LOC

Một số công cụ thường dùng:

- **cloc:** đếm source/comment/blank theo ngôn ngữ và hỗ trợ loại trừ đường dẫn;
- **scc:** thống kê code theo file/ngôn ngữ, có thông tin kích thước và một số chỉ số;
- **tokei:** đếm LOC theo ngôn ngữ với tốc độ cao;
- IDE/editor: xem số dòng, symbol và cấu trúc file;
- Công cụ phân tích repository: thống kê churn/co-change theo lịch sử Git.

Ví dụ lệnh minh họa:

~~~bash
# Đếm theo ngôn ngữ trong repository.
cloc .

# Loại bỏ thư mục build/dependency phổ biến.
cloc . --exclude-dir=node_modules,dist,coverage,vendor

# Xem chi tiết theo file (tùy phiên bản công cụ).
cloc . --by-file
~~~

Hãy kiểm tra phiên bản và `cloc --help` của môi trường trước khi đưa option vào script CI. Không dùng cùng một báo cáo nếu lần trước có tính generated code còn lần sau đã loại trừ.

### 13.2. Công cụ phân tích TypeScript/JavaScript

- **ESLint:** có thể đặt rule cảnh báo như `max-lines`, `max-lines-per-function`, `max-params`, `complexity`; các rule và option cần được cấu hình phù hợp với phiên bản.
- **SonarQube/SonarCloud:** phân tích maintainability, complexity, duplication và các rule theo ngôn ngữ/cấu hình.
- **IDE code metrics:** xem symbol, method, reference, call hierarchy và dependency.
- **TypeScript compiler:** kiểm tra type contract; không đo cohesion hay trách nhiệm.

Rule lint là **cơ chế cảnh báo**, không phải bằng chứng rằng một refactor cụ thể là đúng. Có thể dùng warning trước, quan sát false positive rồi mới cân nhắc chặn CI.

### 13.3. Ví dụ cấu hình ESLint

~~~js
// eslint.config.js — minh họa, cần điều chỉnh theo phiên bản ESLint.
export default [
  {
    rules: {
      "max-lines": ["warn", {
        max: 400,
        skipBlankLines: true,
        skipComments: true
      }],
      "max-lines-per-function": ["warn", {
        max: 60,
        skipBlankLines: true,
        skipComments: true
      }],
      "max-params": ["warn", 5],
      complexity: ["warn", 10]
    }
  }
];
~~~

Các giá trị 400, 60, 5 và 10 ở đây chỉ là **ví dụ cấu hình**, không phải khuyến nghị phổ quát. Hãy chọn theo phân bố thực tế của codebase, loại file và mục tiêu review. Một dự án có parser/algorithm đặc thù có thể cần ngoại lệ có giải thích.

### 13.4. Metric class và dependency

Các công cụ phân tích tĩnh có thể báo:

- Số method/field;
- Complexity của method và tổng class;
- CBO hoặc dependency count;
- LCOM/cohesion variants;
- Fan-in/fan-out;
- Duplication;
- Code hotspots.

Không phải tool nào cũng tính metric cùng công thức. Khi so sánh giữa dashboard hoặc qua lần nâng cấp tool, hãy giữ lại **định nghĩa metric, phiên bản và cấu hình**.

### 13.5. Công cụ lịch sử Git

Có thể dùng Git log hoặc công cụ mining repository để tìm:

- File thay đổi thường xuyên;
- File thường đổi cùng nhau;
- Tác giả/nhóm thường chạm vào vùng code;
- Bug-fix commit và regression;
- Churn theo thời gian.

Ví dụ:

~~~bash
# Xem lịch sử thay đổi của một file.
git log --oneline --follow -- path/to/OrderOperations.ts

# Thống kê tên file được chạm trong một khoảng commit.
git log --name-only --pretty=format: BASE..HEAD
~~~

Các lệnh trên chỉ là điểm bắt đầu. Muốn tính co-change/churn có ý nghĩa, cần script/tool tổng hợp commit, loại merge/format-only nếu phù hợp và chọn khoảng thời gian nhất quán. Không suy ra ownership hoặc chất lượng cá nhân từ commit count.

## 14. Thiết lập baseline và theo dõi xu hướng

Một metric chỉ hữu ích nếu phép đo có thể so sánh theo thời gian.

### 14.1. Ghi rõ phạm vi đo

Một báo cáo baseline nên ghi:

- Repository/branch/commit;
- Ngày và thời điểm đo;
- Ngôn ngữ và đường dẫn được tính;
- Thư mục bị loại trừ;
- Công cụ và version;
- Metric và công thức;
- Rule threshold và ngoại lệ;
- Có tính test, generated, migration, config hay không.

### 14.2. Đo theo cùng đơn vị

Không so số dòng của một file TypeScript với file generated JSON như thể cùng loại. Không so LOC giữa hai nhánh nếu một nhánh bao gồm generated client còn nhánh kia không. Không so CBO của hai tool nếu công thức khác nhau.

### 14.3. Theo dõi xu hướng thay vì chỉ nhìn snapshot

| Kỳ đo | LOC của module | Method vượt rule | Class có CBO cao | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Tháng 1 | 8.400 | 14 | 6 | Baseline |
| Tháng 2 | 8.750 | 15 | 7 | Thêm workflow mới |
| Tháng 3 | 8.600 | 9 | 5 | Tách pricing policy |
| Tháng 4 | 8.720 | 8 | 5 | Chỉ số ổn định |

Số liệu trên là ví dụ minh họa. LOC có thể tăng sau refactor vì code được đặt tên và tách dòng rõ hơn, trong khi số method/class vượt rule giảm. Không nên đặt mục tiêu giảm LOC bằng mọi giá.

### 14.4. Baseline theo hotspot

Có thể ưu tiên một module khi đồng thời:

- Complexity hoặc coupling cao;
- Churn cao;
- Có regression/incident;
- Nhiều team phải sửa cùng vùng;
- Test setup khó và feedback chậm.

Đây là cơ sở ưu tiên công việc, không phải công thức tự động xác định "class xấu nhất".

## 15. Ví dụ diễn giải một báo cáo metric

Giả sử công cụ báo:

| Thành phần | LOC | Method | Parameter tối đa | Complexity tối đa | CBO |
| --- | ---: | ---: | ---: | ---: | ---: |
| `OrderOperations` | 620 | 31 | 11 | 18 | 14 |
| `MoneyParser` | 340 | 8 | 2 | 16 | 3 |
| `ReceiptTemplate` | 510 | 4 | 1 | 2 | 2 |
| `CampaignPolicy` | 180 | 12 | 3 | 7 | 4 |

### 15.1. OrderOperations

Nhiều tín hiệu cùng cao: LOC, method count, parameter count, complexity và CBO. Đây là hotspot đáng điều tra. Cần đọc method, nhóm field, caller, lịch sử co-change và test. Có thể có nhiều lý do thay đổi như payment, order lifecycle, tax và receipt.

### 15.2. MoneyParser

LOC và complexity tương đối cao, nhưng CBO thấp và chỉ có 8 method. Có thể đây là parser có thuật toán phức tạp nhưng cohesive. Hãy xem test case, branch coverage và input grammar trước khi tách.

### 15.3. ReceiptTemplate

LOC cao nhưng ít method, complexity và CBO thấp. Có thể file chứa markup/template. Nếu nó được generated hoặc có nội dung tĩnh, số dòng không phải bằng chứng của Large Class.

### 15.4. CampaignPolicy

Các số thấp hơn không có nghĩa thiết kế chắc chắn tốt. Nếu policy dùng global state, đọc clock ẩn hoặc thay đổi nhiều lần do nhiều owner, vẫn có rủi ro. Metric không thay thế review semantics.

## 16. Tránh metric gaming và các kết luận sai

### 16.1. Chia function chỉ để qua max-lines

Tách một method thành 10 function tên `step1`, `step2` không làm logic dễ hiểu hơn. Extract Function nên tạo tên mô tả một ý nghĩa và boundary có thể hiểu/test độc lập.

### 16.2. Gom mọi tham số vào một object

Chuyển 12 tham số thành `Options` với 12 field không tự động cải thiện API. Nếu object không có semantics, nó chỉ che dấu complexity.

### 16.3. Chia class thành nhiều class một method

Tạo nhiều class chỉ forward lời gọi có thể làm dependency graph phức tạp hơn và tạo Middle Man. Tách khi có responsibility/ownership riêng.

### 16.4. Loại comment để giảm LOC

Comment có thể giải thích rationale, constraint hoặc quyết định khó suy ra. Không xóa comment hữu ích để giảm số dòng. Ngược lại, comment lặp lại code có thể được thay bằng tên rõ hơn.

### 16.5. Viết code ngắn hơn bằng biểu thức khó đọc

Một dòng nested ternary có thể giảm LOC nhưng tăng cognitive complexity. Tối ưu số dòng không đồng nghĩa tăng khả năng đọc.

### 16.6. Tối ưu class size nhưng tạo coupling mới

Tách method sang class khác nhưng truyền nguyên mutable state và để hai class gọi qua lại có thể làm coupling tăng. Đánh giá contract và hướng phụ thuộc sau refactor.

### 16.7. Dùng constructor parameter count làm mục tiêu

Gom 10 dependency vào `Dependencies` không giảm dependency thật. Nếu một orchestrator cần nhiều port hợp lý, có thể giữ constructor dài hoặc chia workflow khi có cohesion riêng. Không che dependency graph chỉ để metric đẹp.

### 16.8. So sánh metric giữa ngôn ngữ không tương đương

Một class TypeScript, một module Python và một struct Rust có khái niệm method/field/visibility khác nhau. Không áp cùng một threshold mà không điều chỉnh định nghĩa.

### 16.9. Xem coverage cao là bằng chứng class nhỏ/gọn

Coverage đo phần code được chạy theo test, không đo trách nhiệm hoặc độ dễ hiểu. Một class lớn có coverage 100% vẫn có thể khó thay đổi; một module nhỏ có coverage thấp vẫn có thể là rủi ro.

## 17. Chẩn đoán theo ngữ cảnh: câu hỏi trước khi refactor

Khi thấy một metric vượt ngưỡng, hãy lần lượt hỏi:

### 17.1. Về LOC

- Phép đếm có bao gồm comment, blank, generated, test hoặc template không?
- File dài vì nhiều behavior hay vì dữ liệu/markup?
- Có method nào dài do nhiều giai đoạn khác trách nhiệm?
- Có nhiều nhánh hoặc nested control flow?
- Các đoạn có thể đặt tên theo nghiệp vụ riêng không?

### 17.2. Về parameter count

- Các tham số có cùng kiểu nguyên thủy không?
- Có tham số nào thường xuất hiện cùng nhau?
- Có thể truyền sai thứ tự/đơn vị không?
- Optional/boolean có tạo tổ hợp không hợp lệ?
- Parameter Object có một semantics thực hay chỉ là túi field?
- Caller có cần toàn bộ tham số hay chỉ một phần?

### 17.3. Về class size

- Method có chia thành nhóm dùng các field khác nhau?
- Các nhóm thay đổi do cùng một owner hay nhiều owner?
- Class có nhiều caller với nhu cầu khác nhau?
- CBO/RFC/WMC/LCOM đang đo theo công thức nào?
- Co-change có cho thấy các nhóm nên tách?
- Tách class có tạo boundary có ý nghĩa không?

### 17.4. Về test và lịch sử

- Test nào phải mock nhiều dependency?
- Test có kiểm tra behavior hay implementation?
- Những file nào thường cùng thay đổi?
- Churn có đến từ formatting/generated code không?
- Có bug/regression tập trung ở hotspot không?
- Refactor có thể được bảo vệ bởi characterization tests không?

## 18. Tình huống thực hành

### Tình huống A — File 900 dòng nhưng là bảng mapping

Một file chứa 900 dòng mã vùng và tên hiển thị, không có method phức tạp.

**Gợi ý:** kiểm tra file có generated/data source không, ownership và cách cập nhật. LOC cao chưa đủ để kết luận Large Class; có thể cần quản lý dữ liệu thay vì Extract Class.

### Tình huống B — Method 25 dòng nhưng có 12 nhánh

Method ngắn, nhưng có nhiều điều kiện lồng nhau về trạng thái payment, tenant và refund.

**Gợi ý:** xem cyclomatic/cognitive complexity và state machine. Có thể cần tách policy/decision table hoặc mô hình trạng thái; LOC không phản ánh độ khó đọc.

### Tình huống C — Method 100 dòng nhưng là một thuật toán

Một parser xử lý grammar có nhiều bước tuần tự, test đầy đủ và chỉ thay đổi khi grammar thay đổi.

**Gợi ý:** kiểm tra cohesion, tên các phase và test. Có thể giữ một module cohesive hoặc extract function theo các bước có ý nghĩa; không chia chỉ để đạt 50 dòng.

### Tình huống D — Hàm 9 tham số cùng thuộc một yêu cầu giao hàng

Các tham số zone, speed, weight, dimensions, destination và service date luôn đi cùng nhau.

**Gợi ý:** cân nhắc `DeliveryRequest`/value object có validation và unit rõ. Kiểm tra caller và các tổ hợp hợp lệ trước khi gom.

### Tình huống E — Hàm 3 tham số nhưng khó gọi

`charge(accountId, amount, currency)` dùng `amount` là số thực không rõ đơn vị.

**Gợi ý:** vấn đề là semantics, không phải count. Dùng Money/value object, kiểm tra currency và giới hạn.

### Tình huống F — Class 700 dòng, 35 method, 4 nhóm owner

Các method thuế, thanh toán, hóa đơn và vòng đời đơn thường được thay đổi bởi các nhóm khác nhau.

**Gợi ý:** đây là bằng chứng mạnh của nhiều lý do thay đổi. Phân nhóm theo invariant và owner; tách policy, adapter và domain workflow với contract rõ.

### Tình huống G — Constructor 11 dependency trong orchestrator

Một use case điều phối 11 bước ngoài, có idempotency và compensation; test xác minh workflow.

**Gợi ý:** không tự động chia class. Kiểm tra các dependency có phục vụ một use case cohesive không; có thể giữ orchestrator, nhóm workflow con hoặc dùng state machine nếu điều đó làm control flow rõ.

### Tình huống H — LOC giảm sau khi gom code thành one-liner

Team dùng nested ternary và chain expression để giảm 30% số dòng; reviewer khó theo dõi điều kiện.

**Gợi ý:** metric đã bị gaming. Đánh giá cognitive complexity, tên biến, readability và test; format lại theo logic có ý nghĩa.

### Tình huống I — Class nhỏ nhưng thường xuyên gây regression

Class 80 dòng, 5 method, nhưng thay đổi thường xuyên và bug tập trung quanh một trạng thái.

**Gợi ý:** xem churn, co-change, state transitions và test. Có thể thiếu invariant hoặc contract, dù class size thấp.

### Tình huống J — Lint báo max-params

Một method có 7 tham số nhưng tất cả là lựa chọn độc lập, được gọi bởi hai consumer và tên rõ.

**Gợi ý:** cảnh báo không phải lệnh refactor. Xem API usability và lỗi caller thực tế; có thể giữ nguyên và ghi ngoại lệ nếu phù hợp.

### Tình huống K — LCOM cao do class chỉ có static utility

Một class static chứa hàm format date, parse currency và normalize postal code.

**Gợi ý:** các method không chia sẻ state có thể làm LCOM báo thấp cohesion; thực tế class có thể gom tiện ích không cùng domain. Chia module theo semantics nếu có ích, nhưng không dùng metric một mình.

### Tình huống L — CBO cao vì application service gọi nhiều port

Service điều phối repository, payment, inventory và outbox. Các dependency là boundary của một workflow.

**Gợi ý:** kiểm tra use case cohesion, error/transaction semantics và test. CBO cao có thể phản ánh orchestration hợp lý; chỉ tách khi có nhóm trách nhiệm hoặc workflow con độc lập.

## 19. Quy trình đưa metric vào review và CI

~~~mermaid
flowchart TD
    A["Thu thập LOC, parameter count, class metrics"] --> B["Xác nhận phạm vi và công thức đo"]
    B --> C["So với baseline cùng cấu hình"]
    C --> D["Tìm hotspot và thay đổi co-change"]
    D --> E["Đọc method, caller, owner và dependency"]
    E --> F["Đặt giả thuyết smell"]
    F --> G["Kiểm chứng bằng test và lịch sử lỗi"]
    G --> H{"Có bằng chứng về vấn đề trách nhiệm?"}
    H -- "Không" --> I["Giữ code, ghi nhận ngoại lệ nếu cần"]
    H -- "Có" --> J["Chọn refactoring nhỏ theo nguyên nhân"]
    J --> K["Chạy test và đo lại cùng cấu hình"]
    K --> L["Theo dõi trend, churn và regression"]
    I --> L
~~~

### Bước 1 — Chọn metric phục vụ một câu hỏi

Ví dụ:

- LOC để tìm file dài cần review;
- Parameter count để tìm API khó gọi;
- CBO/RFC để tìm vùng phụ thuộc rộng;
- Churn/co-change để tìm hotspot;
- Complexity để tìm logic khó kiểm thử.

Đừng thu thập 30 metric chỉ vì dashboard có thể hiển thị.

### Bước 2 — Tạo baseline

Ghi commit, tool version, config và phạm vi. Không thay đổi cách đếm giữa các kỳ mà không ghi chú.

### Bước 3 — Ưu tiên hotspot

Kết hợp độ phức tạp, churn, sự cố và tác động nghiệp vụ. Review nơi có bằng chứng rủi ro trước.

### Bước 4 — Kiểm chứng ownership

Đọc method, class, caller, test và lịch sử thay đổi. Xác định các nhóm code có cùng lý do thay đổi hay không.

### Bước 5 — Chọn refactoring nhỏ

Extract Function, Introduce Parameter Object, Move Method, Extract Class hoặc giữ nguyên nếu không có vấn đề được chứng minh.

### Bước 6 — Test và đo lại

Chạy test phù hợp, xem behavior, complexity và dependency sau thay đổi. LOC có thể tăng; hãy đánh giá mục tiêu thiết kế ban đầu.

### Bước 7 — Theo dõi tác động

Quan sát thời gian review, bug/regression, co-change, churn và khả năng thêm requirement. Không dùng metric để xếp hạng cá nhân.

## 20. Checklist diễn giải số dòng, tham số và kích thước lớp

- [ ] Đã xác định metric đang đo physical LOC, SLOC, logical statements hay loại khác.
- [ ] Đã ghi phạm vi file và quy tắc loại generated/vendor/test/data.
- [ ] Đã dùng cùng tool version và configuration khi so sánh.
- [ ] Đã xem LOC cạnh complexity, cohesion, coupling và lịch sử thay đổi.
- [ ] Đã kiểm tra method có nhiều giai đoạn hoặc nhiều lý do thay đổi không.
- [ ] Đã xem parameter count cùng semantics, kiểu dữ liệu, đơn vị và optional combinations.
- [ ] Đã xác nhận Parameter Object có ý nghĩa nghiệp vụ hoặc invariant chung.
- [ ] Đã xem class size qua method, field, public API, CBO/RFC/WMC/LCOM nếu phù hợp.
- [ ] Đã hiểu công thức metric và giới hạn của tool.
- [ ] Đã kiểm tra caller, dependency graph, owner và co-change.
- [ ] Đã xem test setup có phải mô phỏng quá nhiều collaborator không.
- [ ] Đã viết/kiểm tra test trước refactor cho behavior quan trọng.
- [ ] Đã chọn kỹ thuật theo nguyên nhân, không theo threshold đơn lẻ.
- [ ] Đã tránh chia nhỏ chỉ để giảm LOC hoặc gom tham số chỉ để qua lint.
- [ ] Đã xem xét chi phí indirection và coupling mới sau khi tách.
- [ ] Đã đo lại với cùng phạm vi và ghi rõ các thay đổi trong cách đo.
- [ ] Đã theo dõi regression, churn và thời gian bảo trì sau refactor.

### Ghi nhớ

**Số dòng, số tham số và kích thước lớp chỉ có ý nghĩa khi biết chúng đang đo gì và code đang phục vụ trách nhiệm nào.** LOC cao có thể là dữ liệu hoặc thuật toán cohesive; method dài có thể trộn nhiều workflow; nhiều tham số có thể tạo API khó gọi nhưng Parameter Object chỉ hữu ích khi các field thuộc cùng một khái niệm; class lớn có thể là Large Class hoặc một đơn vị có cohesion tốt. Hãy kết hợp metric với complexity, dependency, caller, owner, co-change, churn và test để kiểm chứng giả thuyết. Dùng công cụ như cloc, ESLint hoặc Sonar để tìm vùng cần xem, giữ baseline nhất quán và chọn refactoring theo nguyên nhân. **Mục tiêu là làm trách nhiệm và thay đổi dễ hiểu hơn, không phải làm dashboard có những con số đẹp hơn.**
