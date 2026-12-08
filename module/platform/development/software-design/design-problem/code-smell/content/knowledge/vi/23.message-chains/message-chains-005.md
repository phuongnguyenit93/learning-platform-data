# Chuyển một phần xử lý về nơi sở hữu thông tin cần thiết

> **Chương:** Chuỗi lời gọi (Message Chains)  
> **Trọng tâm:** Khi một thành phần phải lần theo nhiều đối tượng trung gian để lấy dữ liệu rồi tự xử lý, nó có thể đang biết quá nhiều về cấu trúc bên trong của thành phần khác. Một hướng refactoring là **chuyển đúng phần quyết định/tính toán về nơi sở hữu thông tin và bất biến liên quan**, để caller dùng một hợp đồng có ý nghĩa thay vì phụ thuộc vào chuỗi cấu trúc. Điều này cần được kiểm chứng theo trách nhiệm, test và phạm vi consumer; không áp dụng máy móc cho mọi đường truy cập lồng nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **Message Chains** qua các chuỗi getter/field như **a.getB().getC().getD()**, nhưng không nhầm một DTO hoặc JSON schema có chủ đích với code smell.
2. Phân tích **ai sở hữu thông tin**, **ai đang thực hiện quyết định** và **ai cần kết quả**, từ đó tìm đoạn xử lý nên đặt gần dữ liệu hoặc invariant của nó.
3. Phân biệt và phối hợp **Move Method**, **Extract Function**, **Hide Delegate**, **Encapsulate Collection**, **Introduce Value Object** và **read model/projection** theo vấn đề thực tế.
4. Bảo vệ **hành vi, thứ tự, trường hợp null, tính bất biến, tiền tệ, side effect và tính tương thích** khi cắt ngắn chuỗi lời gọi hoặc chuyển hành vi sang đối tượng khác.
5. Dùng test, lịch sử thay đổi và bản đồ phụ thuộc để đánh giá có thực sự giảm coupling hay chỉ tạo thêm các lớp trung gian vô nghĩa.

## 1. Chuỗi lời gọi là gì và vì sao có thể gây khó bảo trì?

Một **message chain** là đường mà caller phải đi qua nhiều đối tượng để lấy thứ nó cần:

~~~typescript
const currencyCode =
  checkout.order.customer.profile.preferences.currency.code;
~~~

Hoặc trong phong cách object:

~~~text
checkout
  .getOrder()
  .getCustomer()
  .getProfile()
  .getPreferences()
  .getCurrency()
  .getCode()
~~~

Caller không chỉ biết **mã tiền tệ**. Nó còn biết Checkout giữ Order, Order truy cập Customer, Customer có Profile, Profile có Preferences, Preferences giữ Currency. Nếu một mắt xích đổi cách tổ chức mà kết quả cần cung cấp vẫn là currency code, caller có thể phải sửa **chỉ vì representation thay đổi**.

Một biểu hiện đáng chú ý hơn là caller **không dừng ở việc đọc**, mà dùng chi tiết vừa lấy để thực hiện nghiệp vụ:

~~~typescript
const totalVnd = checkout.order.details.lines.reduce(
  (sum, line) =>
    sum + line.product.pricing.unitPrice.amountVnd * line.quantity,
  0
);
~~~

Hàm checkout phải hiểu **đơn giá nằm ở đâu trong mỗi dòng**, **số lượng được lưu thế nào** và **công thức tính thành tiền**. Nếu đó là trách nhiệm của dòng hàng/đơn hàng, đây là ứng viên cho việc **chuyển xử lý về nơi sở hữu thông tin**.

**Điểm quan trọng:** Chuỗi dài là **tín hiệu để đặt câu hỏi**, không phải bằng chứng tự động cho kết luận thiết kế sai.

### 1.1. Ba dạng cần phân biệt

| Dạng | Ví dụ | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Điều hướng để lấy một giá trị** | **order.customer.profile.displayName**. | Đây là DTO có schema công khai hay representation nội bộ không ổn định? |
| **Điều hướng rồi tự tính toán** | **line.product.pricing.unitPrice.amountVnd × line.quantity**. | Phép tính có thuộc trách nhiệm của Line không? |
| **Điều hướng rồi sửa state** | **order.payment.internal.status = "PAID"**. | Caller đang vượt quyền sở hữu bất biến hoặc tạo trạng thái sai không? |

Loại thứ hai và thứ ba thường đáng điều tra hơn, đặc biệt nếu cùng quy tắc xuất hiện ở nhiều caller. Tuy nhiên, ngay cả một hàm truy xuất thông tin thuần cũng có thể gây coupling không cần thiết nếu representation thay đổi thường xuyên.

### 1.2. Số dấu chấm không phải một chỉ số chất lượng

~~~typescript
const city = apiResponse.customer.shippingAddress.city;
~~~

Nếu **apiResponse** là JSON/DTO với schema mà consumer được phép biết, đọc field nested có thể hoàn toàn hợp lý. Trái lại:

~~~typescript
const canConfirm =
  order.state.payment.internal.providerPayload.status === "CAPTURED";
~~~

Chuỗi này có thể **ngắn hơn** một chuỗi getter dài nhưng đáng lo hơn: logic miền đang biết response nội bộ của payment provider. Hãy đánh giá **ranh giới tri thức**, không đếm ký tự **"."**.

## 2. “Nơi sở hữu thông tin” không nhất thiết là đối tượng sâu nhất

Heuristic quen thuộc là **đưa hành vi đến gần dữ liệu mà hành vi cần**. Nhưng “gần dữ liệu” không đồng nghĩa **đẩy hết code vào object ở cuối chuỗi**.

Ví dụ:

~~~text
Checkout
    └── Order
         └── OrderLine
              └── ProductSnapshot
                   └── UnitPrice
                        └── amountVnd
~~~

Nếu caller muốn **thành tiền của một dòng**, nơi hợp lý có thể là **OrderLine**, vì nó kết hợp **số lượng** với **đơn giá**.

Nếu caller muốn **tổng tiền hàng của đơn**, nơi hợp lý có thể là **Order**, vì nó sở hữu danh sách dòng và phép tổng hợp.

Nếu caller muốn biết **có được miễn phí giao tiêu chuẩn tại Việt Nam không**, quyết định đó có thể thuộc **ShippingPolicy**. Order có thể cung cấp subtotal làm input, nhưng không nhất thiết biết thị trường, phương thức giao, chương trình khuyến mại hay cấu hình nhà vận chuyển.

Nếu caller muốn **hiển thị tổng và nhãn phí trên UI**, việc định dạng và localization thường thuộc **presentation layer**, không phải OrderLine.

### 2.1. Bản đồ trách nhiệm minh họa

| Thông tin/quy tắc | Chủ sở hữu phù hợp trong ví dụ | Consumer nên nhận |
| --- | --- | --- |
| Đơn giá đã chốt của một dòng | **OrderLine** hoặc value object giá trong dòng. | **lineTotalVnd()** thay vì đường đi qua ProductSnapshot. |
| Số lượng của một dòng | **OrderLine**. | **units()** hoặc kết quả query rõ tên. |
| Tổng tiền hàng của đơn | **Order**, dựa trên các OrderLine. | **subtotalVnd()**. |
| Tổng số đơn vị trong đơn | **Order**, tổng từ các OrderLine. | **totalUnits()**. |
| Quy tắc miễn phí giao hàng | **ShippingPolicy**, theo thị trường/phương thức và subtotal. | **isEligibleForFreeShipping(...)**. |
| Chuỗi trình bày, tiền tệ theo locale | **Presenter/formatter**. | Dữ liệu số và mã tiền tệ theo hợp đồng. |
| Kiểm tra quyền và xử lý request | **Application/API boundary**. | Input đã xác thực và dữ liệu domain cần thiết. |

Không có “class đúng” cho mọi hệ thống. Trong một thiết kế data-oriented, phép tổng có thể nằm trong **module function** nhận OrderSnapshot thay vì method class. Tiêu chuẩn vẫn là **một nơi chịu trách nhiệm với quyết định**, rõ contract và ít phụ thuộc representation không cần thiết.

### 2.2. Chuyển hành vi khác với chỉ che đường đi

Hai cách sau có ý nghĩa khác nhau:

~~~typescript
// Chỉ che đường đi: client vẫn tự thực hiện chính sách.
const priceVnd = line.getUnitPriceAmountVnd();
const totalVnd = priceVnd * line.getQuantity();

// Chuyển phép tính về nơi sở hữu hai dữ liệu liên quan.
const totalVnd = line.lineTotalVnd();
~~~

Cách đầu có thể là bước chuyển tiếp, nhưng caller vẫn quyết định **đơn giá × số lượng**. Cách sau đưa **quy tắc tính thành tiền dòng** vào cùng nơi quản lý giá và lượng. Nếu sau này giá đã chốt được biểu diễn khác, caller không cần cập nhật công thức.

Tuy nhiên, method **lineTotalVnd()** chỉ nên chứa quy tắc mà OrderLine thật sự sở hữu. Nếu thuế/phí phụ thuộc vào quốc gia, khách hàng hoặc policy theo thời điểm, không tự nhét mọi luật đó vào dòng hàng.

## 3. Nhận diện thông qua mối quan hệ giữa caller và dữ liệu

Thay vì vội tạo method **getX()**, hãy lập bản đồ:

1. **Caller cần kết quả gì?** Tổng tiền, khả năng chuyển trạng thái, địa chỉ giao, dữ liệu trình bày hay một lệnh ghi?
2. **Đang đi qua những đối tượng nào?** Đó là mô hình miền, DTO, record ORM, SDK hay dữ liệu API?
3. **Đoạn xử lý cần những field nào?** Các field thuộc cùng một object/invariant hay nhiều nguồn độc lập?
4. **Ai sở hữu quy tắc hiện tại?** Một entity, domain service, policy, adapter hay chính caller?
5. **Nếu thay representation bên trong, caller có đáng phải sửa không?**
6. **Có nhiều caller sao chép chuỗi và công thức không?**
7. **Có điểm mở rộng hoặc hợp đồng ngoài repo cần giữ không?**

### 3.1. Dấu hiệu thường gặp

| Tín hiệu | Nguy cơ | Bước xác minh |
| --- | --- | --- |
| Nhiều caller dùng cùng chuỗi **a.b.c.d**. | Thay một mắt xích làm nhiều module hỏng. | Đọc call sites, phân loại DTO hay internals, xem lịch sử thay đổi. |
| Caller dùng field sâu để tính cùng một công thức. | Duplicate Code, Feature Envy, Shotgun Surgery. | Xác nhận đó thực sự là **cùng một quy tắc**. |
| Caller điều hướng tới collection rồi **push/splice**. | Lộ mutable state, bypass invariant. | Xác định owner và contract đọc/ghi. |
| Method chỉ forward qua nhiều class. | Middle Man, tăng độ dài đường đọc. | Wrapper có thêm semantics, compatibility hoặc authorization không? |
| Getter dày đặc nhưng entity không có hành vi. | Domain model có thể bị dùng như cấu trúc dữ liệu thô. | Domain này có cần invariant và lifecycle hay chủ ý data-oriented? |
| Code phụ thuộc internal DTO của vendor. | Thay SDK lan vào nghiệp vụ. | Adapter nào phải sở hữu chuyển đổi hợp đồng? |
| Thêm một field mới phải đổi nhiều presentation helper. | Coupling dữ liệu hoặc thiếu read model. | Có thể tạo projection/DTO phục vụ consumer không? |
| Test mock chuỗi **getA().getB().getC()**. | Test phụ thuộc cấu trúc thay vì hành vi. | Có thể test bằng contract public và fixture gần domain hơn không? |

### 3.2. Tìm đúng câu hỏi về thay đổi

Giả sử **ProductSnapshot** đổi từ:

~~~typescript
product.pricing.unitPrice.amountVnd
~~~

thành:

~~~typescript
product.priceAtPurchase.valueVnd
~~~

Nếu mỗi màn hình checkout, email, invoice và batch job đều phải sửa **dù công thức thành tiền không đổi**, đó là bằng chứng mạnh rằng representation của ProductSnapshot đã bị lan quá rộng.

Ngược lại, nếu các màn hình đọc **schema đã phát hành công khai**, việc thay field là **một thay đổi contract**. Không thể kết luận chỉ bằng cách thấy nhiều chỗ sửa; có thể cần versioning và adapter thay vì Move Method.

## 4. Ví dụ xuyên suốt: checkout đọc sâu đơn giá của từng dòng

Giả sử nền tảng bán sách và video học tập có một use case **dựng bản xem trước thanh toán**. Hợp đồng minh họa được xác nhận như sau:

- Một Order chứa các dòng đã được **chốt đơn giá VND tại thời điểm tạo đơn**; không đọc giá niêm yết hiện hành của catalog khi dựng preview.
- Mỗi dòng có **SKU**, **quantity** là số nguyên dương và đơn giá **amountVnd** là số nguyên không âm.
- **subtotalVnd** bằng tổng **quantity × amountVnd** của mọi dòng.
- **totalUnits** là tổng số lượng đơn vị, không phải số dòng.
- Đủ điều kiện **miễn phí giao tiêu chuẩn** chỉ khi **market = VN**, **mode = STANDARD** và **subtotalVnd từ 500.000 trở lên**.
- Với **EXPRESS** hoặc **SG**, kết quả đủ điều kiện miễn phí theo chính sách minh họa là **false**.
- Hàm chỉ dựng dữ liệu xem trước; **không** ghi DB, thu tiền, giữ tồn kho hoặc gửi thông báo.
- JSON ở ranh giới vào đã được parse/validate; tổng số nguyên phải nằm trong giới hạn chính xác an toàn của JavaScript.

Những điều kiện và số tiền trên **chỉ phục vụ bài học**, không đại diện chính sách thực tế của một doanh nghiệp. Với hệ thống thật, cần xác nhận đơn vị tiền tệ, giới hạn, rounding, giảm giá, thuế, version và quy tắc snapshot riêng.

### 4.1. Mô hình input lồng nhau đang được dùng

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingSelection = Readonly<{
  market: Market;
  mode: DeliveryMode;
}>;

type OrderLineSnapshot = Readonly<{
  product: Readonly<{
    sku: string;
    pricing: Readonly<{
      unitPrice: Readonly<{
        amountVnd: number;
        currency: "VND";
      }>;
    }>;
  }>;
  quantity: number;
}>;

type OrderRecord = Readonly<{
  id: string;
  details: Readonly<{
    lines: readonly OrderLineSnapshot[];
  }>;
}>;

type CheckoutInputBefore = Readonly<{
  order: OrderRecord;
  shipping: ShippingSelection;
}>;

type CheckoutPreview = Readonly<{
  orderId: string;
  subtotalVnd: number;
  totalUnits: number;
  qualifiesForFreeStandardShipping: boolean;
}>;
~~~

Ở đây **pricing.unitPrice.amountVnd** được hiểu là **snapshot giá VND đã chốt trong đơn**, không phải một tham chiếu sống tới catalog có giá thay đổi theo thời gian. Nếu nó là giá hiện hành từ product catalog, chuyển code vào OrderLine **không tự giải quyết vấn đề lịch sử giá**; cần xác nhận nơi lưu snapshot.

### 4.2. Trước refactoring: checkout biết đường đi sâu và công thức

~~~typescript
function qualifiesForFreeStandardShipping(
  subtotalVnd: number,
  shipping: ShippingSelection
): boolean {
  return shipping.market === "VN"
    && shipping.mode === "STANDARD"
    && subtotalVnd >= 500_000;
}

function buildCheckoutPreviewBefore(
  input: CheckoutInputBefore
): CheckoutPreview {
  const subtotalVnd = input.order.details.lines.reduce(
    (sum, line) =>
      sum + line.product.pricing.unitPrice.amountVnd * line.quantity,
    0
  );

  const totalUnits = input.order.details.lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  );

  return {
    orderId: input.order.id,
    subtotalVnd,
    totalUnits,
    qualifiesForFreeStandardShipping:
      qualifiesForFreeStandardShipping(subtotalVnd, input.shipping)
  };
}
~~~

Hàm trên **chưa có bug được chứng minh** với input hợp lệ. Vấn đề là **quyền hiểu cấu trúc và quyền quyết định** bị đặt chưa hợp lý:

1. Checkout biết Order có **details.lines**.
2. Checkout biết OrderLine chứa **product.pricing.unitPrice.amountVnd**.
3. Checkout biết công thức **đơn giá × số lượng** của dòng.
4. Checkout biết cách tổng hợp qua toàn bộ dòng.
5. Checkout còn cần chính sách miễn phí giao hàng, một trách nhiệm khác.

Để sửa representation của đơn giá, developer phải sửa checkout dù **đầu ra nghiệp vụ không đổi**. Nếu email và invoice có công thức tương tự, các nơi này cũng có thể bị ảnh hưởng.

**Không nên kết luận rằng toàn bộ xử lý của hàm phải chuyển vào Order.** Phép tính dòng và tổng đơn có thể chuyển, nhưng chính sách giao hàng cần được xem như một ranh giới riêng.

### 4.3. Sơ đồ phụ thuộc trước refactoring

~~~mermaid
flowchart TD
    C["Checkout preview builder"] --> O["OrderRecord.details"]
    O --> L["lines[]"]
    L --> P["product.pricing"]
    P --> U["unitPrice.amountVnd"]
    L --> Q["quantity"]
    U --> M["Checkout tự tính dòng và subtotal"]
    Q --> M
    M --> S["Shipping free-standard rule"]
    S --> R["CheckoutPreview"]
~~~

Trong sơ đồ này, **Checkout phải đi tới representation sâu nhất rồi mới tính**. Một thay đổi nội bộ từ product snapshot sang line snapshot có thể lan lên cả tầng dựng preview.

## 5. Bước 1: chuyển phép tính thành tiền về OrderLine

Đoạn **amountVnd × quantity** cần đúng **hai thông tin cùng thuộc một dòng**. Khi OrderLine sở hữu **số lượng và đơn giá đã chốt**, một phương thức **lineTotalVnd()** là lựa chọn có thể kiểm chứng.

~~~typescript
class OrderLine {
  private constructor(
    private readonly sku: string,
    private readonly quantity: number,
    private readonly unitPriceVnd: number
  ) {}

  static fromSnapshot(snapshot: OrderLineSnapshot): OrderLine {
    return new OrderLine(
      snapshot.product.sku,
      snapshot.quantity,
      snapshot.product.pricing.unitPrice.amountVnd
    );
  }

  lineTotalVnd(): number {
    return this.unitPriceVnd * this.quantity;
  }

  units(): number {
    return this.quantity;
  }
}
~~~

**Điều đã đổi:**

- Chỉ **OrderLine.fromSnapshot** hiểu cấu trúc **product.pricing.unitPrice** của input.
- Những bên dùng **OrderLine.lineTotalVnd()** không cần biết giá được lưu ở field nào.
- Phép tính thành tiền dòng có một nguồn được đặt tên.
- **units()** giúp tầng tổng hợp biết số lượng mà không truy cập representation.
- Không thêm validation mới trong bước chuyển cấu trúc này; input vẫn phải đáp ứng giả định của mục 4.

### 5.1. Đây là Move Method hay Extract Function?

Nếu ban đầu tồn tại method **CheckoutBuilder.calculateLineTotal(line)** nhưng nó dùng chủ yếu dữ liệu của **OrderLine**, chuyển method sang OrderLine gần với kỹ thuật **Move Method**.

Nếu chỉ có biểu thức lặp trong một hàm, trước tiên có thể **Extract Function** thành **lineTotalVnd(line)** rồi cân nhắc vị trí sở hữu. Trong kiến trúc data-oriented, giữ hàm thuần ở module OrderLine có thể phù hợp hơn tạo một class chỉ để có method.

Quan trọng nhất là **giao diện và trách nhiệm trở nên rõ**, không phải phải dùng cú pháp class mới được xem là đúng.

### 5.2. Vì sao không chuyển hết vào UnitPrice?

**UnitPrice** biết giá của **một đơn vị**, nhưng không nhất thiết biết **quantity** của dòng. Nếu chuyển:

~~~typescript
unitPrice.calculateLineTotalVnd(quantity)
~~~

thì vẫn có thể hợp lý nếu UnitPrice là **value object chuyên biệt cho phép nhân số lượng**. Tuy nhiên, nếu phép tính của dòng liên quan giảm giá theo lượng, thuế của dòng, định danh sản phẩm hoặc quantity hợp lệ, **OrderLine** có thể là owner tốt hơn.

Một phép toán nhỏ có thể có hơn một vị trí hợp lý. Hãy chọn theo **bất biến và loại thay đổi đã được xác nhận**, không theo quy tắc luôn đưa method xuống object cuối cùng.

### 5.3. Không để factory trở thành cửa cho mọi caller đi xuyên cấu trúc

**fromSnapshot** đọc đường **product.pricing.unitPrice** vì nó đang ở **ranh giới chuyển dữ liệu**. Đây có thể là coupling có chủ đích giữa input DTO và domain.

Không nên để các use case khác tạo OrderLine rồi lại gọi một getter kiểu **getProduct().getPricing().getUnitPrice()** để tính. Nếu đổi schema snapshot, chỉ boundary mapper/factory cần thay khi API miền vẫn giữ nguyên.

## 6. Bước 2: đưa phép tổng hợp về nơi sở hữu collection

Order sở hữu tập OrderLine trong ví dụ, nên Order có thể cung cấp **subtotalVnd()** và **totalUnits()**.

~~~typescript
class Order {
  private constructor(
    readonly id: string,
    private readonly lines: readonly OrderLine[]
  ) {}

  static fromRecord(record: OrderRecord): Order {
    const lines = record.details.lines.map(
      line => OrderLine.fromSnapshot(line)
    );
    return new Order(record.id, lines);
  }

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.lineTotalVnd(),
      0
    );
  }

  totalUnits(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.units(),
      0
    );
  }
}
~~~

**Phân chia trách nhiệm trong hai cấp:**

- **OrderLine** biết giá/quantity của một dòng và tính **lineTotalVnd**.
- **Order** biết những dòng nào thuộc đơn và cộng chúng thành **subtotalVnd**.
- **Checkout** không cần biết đường đi đến **product.pricing.unitPrice.amountVnd**.

Nếu sau này Order lưu dòng bằng Map, thêm nhóm dòng hoặc thay cách tạo snapshot, tầng dựng checkout vẫn có thể chỉ gọi **order.subtotalVnd()** và **order.totalUnits()**.

### 6.1. Tránh lộ collection mutable qua getter

Một giải pháp yếu hơn:

~~~typescript
class OrderWithLeakyGetter {
  constructor(public readonly lines: OrderLine[]) {}

  getLines(): OrderLine[] {
    return this.lines;
  }
}
~~~

Caller vẫn có thể:

~~~typescript
orderWithLeakyGetter.getLines().splice(0, 1);
~~~

Một getter ngắn hơn chuỗi cũ **không tự bảo vệ ownership**. Trong ví dụ sau refactoring, Order giữ collection private và không cho checkout sửa/duyệt trực tiếp vì checkout chỉ cần các kết quả tổng hợp.

Nếu consumer cần chi tiết từng dòng để hiển thị, có thể dùng **order.linesSnapshot()** trả read model hoặc projection có contract; không bắt buộc công khai collection domain mutable.

### 6.2. Không tạo method cho mỗi phép truy cập vô nghĩa

Tránh tạo hàng loạt wrapper:

~~~text
Checkout.getOrder()
  -> Order.getLines()
  -> OrderLine.getProduct()
  -> Product.getPricing()
  -> Pricing.getUnitPrice()
  -> UnitPrice.getAmount()
~~~

Nếu **sau refactor caller vẫn phải nối toàn bộ chuỗi đó**, ta chỉ đổi nơi khai báo getter, chưa giảm coupling. **subtotalVnd()** có ý nghĩa vì nó che giấu cả **đường đi lẫn phép tổng hợp**.

## 7. Bước 3: giữ chính sách độc lập ở ShippingPolicy

Mục tiêu là chuyển **phần xử lý đúng trách nhiệm**, không nhét mọi logic từ checkout vào Order. Điều kiện miễn phí giao hàng phụ thuộc vào **market**, **delivery mode** và **subtotal**, chứ không chỉ dữ liệu bên trong Order.

~~~typescript
class ShippingPolicy {
  qualifiesForFreeStandardShipping(
    subtotalVnd: number,
    selection: ShippingSelection
  ): boolean {
    return selection.market === "VN"
      && selection.mode === "STANDARD"
      && subtotalVnd >= 500_000;
  }
}

function buildCheckoutPreviewAfter(
  order: Order,
  shipping: ShippingSelection,
  policy: ShippingPolicy
): CheckoutPreview {
  const subtotalVnd = order.subtotalVnd();

  return {
    orderId: order.id,
    subtotalVnd,
    totalUnits: order.totalUnits(),
    qualifiesForFreeStandardShipping:
      policy.qualifiesForFreeStandardShipping(
        subtotalVnd,
        shipping
      )
  };
}
~~~

**Điều đã đạt:**

1. Checkout chỉ biết **Order API** và **ShippingPolicy API**, không biết nội bộ từng dòng.
2. Order không phải biết **VN/SG** hoặc mode giao, tránh dependency ngược về shipping.
3. ShippingPolicy không cần biết cây **order.details.lines**; nó nhận **subtotalVnd** là dữ liệu nghiệp vụ đủ cho quyết định minh họa.
4. Nếu Order đổi representation, Checkout không sửa công thức.
5. Nếu phí miễn thay đổi, sửa tại ShippingPolicy và test đúng policy.

### 7.1. Dependency rõ hơn, chưa cần framework

Ở ví dụ, **ShippingPolicy** là một class nhỏ để đặt tên ranh giới. Nếu policy không có trạng thái hoặc dependency, một hàm thuần:

~~~typescript
function qualifiesForFreeStandardShipping(
  subtotalVnd: number,
  selection: ShippingSelection
): boolean {
  return selection.market === "VN"
    && selection.mode === "STANDARD"
    && subtotalVnd >= 500_000;
}
~~~

cũng hợp lý. Không cần Strategy, Factory hay DI container nếu chỉ có một quy tắc cố định đang được xác nhận.

### 7.2. Khi phí giao cần nhiều dữ liệu hơn

Nếu yêu cầu mới thêm **khối lượng, vùng giao, thời gian đặt hàng, điều kiện khách hàng**, policy có thể cần **ShippingContext** có các field được xác thực. Nhưng đừng truyền toàn bộ Order object để policy tự lần theo **Order.customer.account.shippingPreferences...**.

Hãy chọn input **tối thiểu nhưng đủ** và có ngữ nghĩa; tạo **ShippingQuoteInput** hoặc value object nếu các giá trị phải đi cùng để giữ bất biến.

### 7.3. Sơ đồ sau khi tách trách nhiệm

~~~mermaid
flowchart TD
    C["Checkout preview builder"] -->|"subtotalVnd(), totalUnits()"| O["Order"]
    O -->|"lineTotalVnd(), units()"| L["OrderLine"]
    L --> P["Đơn giá đã chốt + quantity"]
    C -->|"subtotal + market + mode"| S["ShippingPolicy"]
    S -->|"quyết định miễn phí"| C
    C --> R["CheckoutPreview DTO"]
~~~

Chuỗi navigation không nhất thiết biến mất khỏi **toàn hệ thống**. Nó được **giới hạn trong nơi chịu trách nhiệm hoặc boundary mapping**, thay vì lan tới mọi consumer.

## 8. Trước/sau khác nhau thế nào trong bảo trì?

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| **Checkout biết representation dòng?** | Có: **product.pricing.unitPrice.amountVnd**. | Không: chỉ gọi **Order.subtotalVnd()**. |
| **Chủ sở hữu công thức thành tiền dòng** | Checkout. | **OrderLine.lineTotalVnd()**. |
| **Chủ sở hữu phép cộng qua dòng** | Checkout. | **Order.subtotalVnd()** và **totalUnits()**. |
| **Chính sách miễn giao** | Hàm policy nhận subtotal/market/mode. | Vẫn ở policy chuyên trách, không nhét vào Order. |
| **Đổi cách lưu đơn giá** | Có thể phải sửa Checkout, email, invoice nếu dùng cùng chuỗi. | Tập trung ở mapper/OrderLine theo contract. |
| **Khả năng kiểm thử** | Phải dựng cả cây dữ liệu để test mọi phép tính ở Checkout. | Test riêng dòng, đơn và shipping; vẫn có test tích hợp preview. |
| **Rủi ro overengineering** | Ít class, nhưng representation bị lộ sâu. | Có owner rõ; cần tránh thêm các wrapper không giá trị. |

Giảm coupling cần được đánh giá với **một yêu cầu thực tế**. Nếu codebase chỉ có một nơi dùng snapshot JSON và schema được công bố ổn định, cách trước có thể đã đủ đơn giản. Không nhất thiết phải tạo domain object mới chỉ vì nhìn thấy nhiều dấu chấm.

## 9. Bộ test xác nhận hành vi và điểm chuyển ownership

### 9.1. Ca dữ liệu đầu vào

Chọn hai dòng:

| SKU | Đơn giá VND | Số lượng | Thành tiền VND |
| --- | ---: | ---: | ---: |
| BOOK-1 | 150.000 | 2 | 300.000 |
| VIDEO-1 | 100.000 | 2 | 200.000 |
| **Tổng** | | **4 đơn vị** | **500.000** |

Với **VN/STANDARD**, vừa đủ ngưỡng miễn giao **500.000 VND**. Với VN/EXPRESS và SG/STANDARD, không miễn theo hợp đồng ví dụ.

### 9.2. Regression test trước và sau

~~~typescript
// Jest/Vitest; giả định các type/hàm/class ở mục 4–7
// đã được import từ phiên bản trước và sau.
describe("message chain refactoring for checkout", () => {
  const record: OrderRecord = {
    id: "order-1",
    details: {
      lines: [
        {
          product: {
            sku: "BOOK-1",
            pricing: {
              unitPrice: { amountVnd: 150_000, currency: "VND" }
            }
          },
          quantity: 2
        },
        {
          product: {
            sku: "VIDEO-1",
            pricing: {
              unitPrice: { amountVnd: 100_000, currency: "VND" }
            }
          },
          quantity: 2
        }
      ]
    }
  };

  const vnStandard: ShippingSelection = {
    market: "VN", mode: "STANDARD"
  };
  const policy = new ShippingPolicy();

  const expected: CheckoutPreview = {
    orderId: "order-1",
    subtotalVnd: 500_000,
    totalUnits: 4,
    qualifiesForFreeStandardShipping: true
  };

  it("preserves expected checkout data", () => {
    const before = buildCheckoutPreviewBefore({
      order: record, shipping: vnStandard
    });
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(record), vnStandard, policy
    );

    expect(before).toEqual(expected);
    expect(after).toEqual(expected);
  });

  it.each([
    [{ market: "VN", mode: "EXPRESS" }, false],
    [{ market: "SG", mode: "STANDARD" }, false]
  ] as const)(
    "preserves shipping distinction for %j",
    (shipping, expectedFree) => {
      const before = buildCheckoutPreviewBefore({
        order: record, shipping
      });
      const after = buildCheckoutPreviewAfter(
        Order.fromRecord(record), shipping, policy
      );

      expect(before.qualifiesForFreeStandardShipping)
        .toBe(expectedFree);
      expect(after).toEqual(before);
    }
  );

  it("keeps the threshold boundary below 500000", () => {
    const oneUnitShorter: OrderRecord = {
      id: "order-2",
      details: {
        lines: record.details.lines.map((line, index) =>
          index === 1 ? { ...line, quantity: 1 } : line
        )
      }
    };
    const before = buildCheckoutPreviewBefore({
      order: oneUnitShorter, shipping: vnStandard
    });
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(oneUnitShorter), vnStandard, policy
    );

    expect(before.subtotalVnd).toBe(400_000);
    expect(before.qualifiesForFreeStandardShipping).toBe(false);
    expect(after).toEqual(before);
  });

  it("handles empty order consistently", () => {
    const empty: OrderRecord = {
      id: "empty", details: { lines: [] }
    };
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(empty), vnStandard, policy
    );
    expect(after).toEqual({
      orderId: "empty",
      subtotalVnd: 0,
      totalUnits: 0,
      qualifiesForFreeStandardShipping: false
    });
  });
});
~~~

Test bảo vệ **expected output từ hợp đồng**, không chỉ so hai implementation. Test không chứng minh dữ liệu nhận qua HTTP đã được validate hoặc bên ngoài không còn dùng chuỗi cũ; cần kiểm tra thêm các boundary liên quan.

### 9.3. Test chống alias tới dữ liệu input

Trong ví dụ, **OrderLine.fromSnapshot** giữ giá trị number, không giữ object **product/pricing**. Nếu caller đổi snapshot sau khi Order được tạo, Order không nên đổi giá đã chốt.

~~~typescript
const mutableLine = {
  product: {
    sku: "BOOK-1",
    pricing: {
      unitPrice: {
        amountVnd: 150_000,
        currency: "VND" as const
      }
    }
  },
  quantity: 2
};
const record: OrderRecord = {
  id: "order-snapshot",
  details: { lines: [mutableLine] }
};

const order = Order.fromRecord(record);
mutableLine.product.pricing.unitPrice.amountVnd = 1;

// Giá trong Order là snapshot lúc tạo, không đổi theo input.
expect(order.subtotalVnd()).toBe(300_000);
~~~

Một lưu ý: **Readonly** trong TypeScript chủ yếu giúp ở compile time; nó không tự copy hoặc đóng băng mọi object tại runtime. Ở đây boundary **fromSnapshot** lấy primitive **number**, nên không giữ tham chiếu tới object giá mutable ban đầu. Nếu dùng object nested trong domain, cần kiểm tra chiến lược copy/ownership riêng.

### 9.4. Kiểm tra tại ba cấp

| Cấp | Test có ích | Tại sao? |
| --- | --- | --- |
| **OrderLine** | Giá nhân quantity, 0 nếu contract cho phép, số lớn. | Xác nhận phép tính nằm đúng owner. |
| **Order** | Tổng nhiều dòng, dòng rỗng, totalUnits là số đơn vị. | Xác nhận aggregation không lệch. |
| **Checkout/Shipping** | Ngưỡng 500.000, market/mode, expected preview. | Xác nhận orchestration và ranh giới policy. |
| **API/persistence** | Runtime validation, snapshot đã chốt, dữ liệu từ version cũ. | Không kết luận từ unit test rằng migration/hợp đồng ngoài đều đúng. |

## 10. Trường hợp có **null**, dữ liệu thiếu và fallback

Một chuỗi lời gọi có thể dùng optional chaining:

~~~typescript
const email =
  account?.profile?.contacts?.primaryEmail ?? null;
~~~

Khi chuyển sang **account.primaryEmail()**, cần xác nhận những tình huống trước đây được phân biệt:

- **account** chưa được tải.
- **profile** chưa tạo.
- **contacts** không tồn tại.
- **primaryEmail** có giá trị null, undefined hay chuỗi rỗng.
- Dữ liệu **không được phép truy cập** vì thiếu quyền.

Một getter mới trả **""** thay vì **null** đã thay đổi contract ngay cả khi UI nhìn có vẻ giống nhau.

### 10.1. Đừng giấu sự khác biệt giữa “không có” và “chưa tải”

~~~typescript
type EmailLookup =
  | { kind: "FOUND"; email: string }
  | { kind: "MISSING" }
  | { kind: "NOT_LOADED" };
~~~

Nếu nghiệp vụ cần phân biệt ba trường hợp, một contract có tên có thể rõ hơn chuỗi optional chaining trả undefined. Nhưng **không tạo discriminated union phức tạp** nếu sản phẩm chỉ thực sự cần một email tùy chọn và không có hành vi khác biệt.

### 10.2. Nơi xử lý default cũng thuộc trách nhiệm

~~~typescript
// Caller tự đoán fallback:
const country = customer.address?.countryCode ?? "VN";
~~~

Việc mặc định quốc gia **VN** có thể làm sai phí giao hoặc quyền xử lý nếu thiếu địa chỉ. Hãy xác định **nguồn quy tắc mặc định**: yêu cầu có thực sự cho phép fallback hay cần trả lỗi?

Chuyển thành **customer.getShippingCountry()** không mặc nhiên cho phép giữ nguyên một fallback tùy ý; cần test các trường hợp thiếu dữ liệu theo contract.

### 10.3. Không đổi kiểu exception ngoài dự đoán

Nếu chuỗi cũ throw khi một mắt xích null, còn method mới trả **null** để “an toàn”, behavior đã đổi. Điều này có thể là cải tiến có chủ đích, nhưng không còn là refactoring bảo toàn hành vi. Tách rõ bug fix và structural refactor trong test/review.

## 11. Khi thông tin thuộc nhiều nguồn, policy có thể đúng hơn Move Method

Một công thức cần dữ liệu từ **Order**, **Customer**, **ShippingProvider** và **PromotionCampaign** không tự có một object cuối chuỗi làm owner.

Ví dụ:

~~~typescript
type FreeShippingInput = Readonly<{
  subtotalVnd: number;
  market: Market;
  mode: DeliveryMode;
  membershipTier: "REGULAR" | "GOLD";
}>;

function qualifiesForPromotion(
  input: FreeShippingInput
): boolean {
  return input.market === "VN"
    && input.mode === "STANDARD"
    && (input.subtotalVnd >= 500_000 ||
        input.membershipTier === "GOLD");
}
~~~

Đây là **một chính sách mới chỉ để minh họa**, không phải thay đổi tự động của policy trong ví dụ checkout. Nếu tính năng GOLD đã được xác nhận, một **PromotionPolicy** hoặc **ShippingPolicy** có thể sở hữu quyết định, nhận các input có tên; Order không cần tự truy cập **customer.account.membership.tier**.

### 11.1. Lợi ích của input tường minh

- Policy thể hiện chính xác thông tin nó cần.
- Không phải import cây Customer/Order hoặc SDK của bên ngoài.
- Test được ca ngưỡng, GOLD, market, mode một cách độc lập.
- Có thể xác định dữ liệu đã được xác thực/chốt ở boundary nào.
- Thay representation Customer không kéo theo đổi công thức.

Nhưng nếu truyền **50 tham số rời rạc**, có thể cần parameter object hoặc value object. Nếu nhét cả **AppContext** gồm token, database, logger, account, tenant, cart, profile chỉ để đọc tier, dependency lại trở nên khó thấy.

### 11.2. Không gom các chính sách độc lập chỉ vì cùng đọc một cây object

Giả sử email formatter và shipping policy đều đọc **customer.profile.locale**. Chúng cùng cần locale nhưng lý do thay đổi khác:

- Formatter cần locale để hiển thị văn bản.
- Shipping policy có thể không cần locale, mà cần **market** đã được xác thực.

Đừng tạo **CustomerEverythingPolicy** để gom mọi method nhìn vào Customer. Chia sẻ dữ liệu có contract, giữ ownership quyết định phù hợp từng miền.

## 12. Hide Delegate: hữu ích nhưng không phải mục tiêu tự thân

**Hide Delegate** giảm việc caller phải biết cấu trúc đối tượng được ủy quyền.

~~~typescript
// Trước: client biết Manager nằm trong Person.
const manager = employee.department.manager;

// Sau: employee công bố một query có nghĩa,
// nếu nghiệp vụ coi manager là thông tin của employee.
const manager = employee.getManager();
~~~

Lợi ích: khi cấu trúc tổ chức chuyển từ **department.manager** sang một cấu trúc khác, caller dùng **getManager** có thể không phải sửa.

Tuy nhiên, nếu mọi lớp chỉ forward một getter:

~~~text
Checkout.getManager()
  -> Order.getManager()
  -> Customer.getManager()
  -> Department.getManager()
~~~

thì chuỗi nội bộ vẫn tồn tại và có thể tạo **Middle Man**, mặc dù consumer nhìn thấy một method ngắn. Cần hỏi **ai thật sự sở hữu hợp đồng “manager”** và có nên đưa query vào tầng dữ liệu đọc hơn là thêm getter khắp nơi?

### 12.1. Hide Delegate so với Move Method

| Kỹ thuật | Bản chất | Khi nên cân nhắc |
| --- | --- | --- |
| **Hide Delegate** | Công bố một API truy vấn/ủy quyền để caller không biết đường đi tới delegate. | Caller chỉ cần kết quả qua một chuỗi internal dễ đổi. |
| **Move Method** | Chuyển chính phần tính toán/quyết định về component sở hữu dữ liệu hoặc bất biến. | Caller đang làm thay owner, tái tạo cùng công thức/luật. |
| **Extract Function** | Đặt tên một đoạn xử lý và cô lập input/output. | Muốn làm rõ ý định trước khi quyết định location/ownership. |
| **Extract Class** | Tách trách nhiệm riêng khỏi object hiện có. | Một object đang giữ nhiều lý do thay đổi thật. |
| **Introduce Parameter Object** | Gom nhóm input có nghĩa dùng chung. | Policy cần nhiều tham số gắn kết hoặc bất biến liên quan. |
| **Read Model/Projection** | Công bố dữ liệu dành cho consumer thay vì lộ entity internals. | UI, API, báo cáo cần nhiều field để đọc, không phải xử lý luật của entity. |

Đôi khi chỉ cần **Hide Delegate**. Trong ví dụ thành tiền, **Move Method** có giá trị hơn vì caller không chỉ đọc unit price mà còn **quyết định phép nhân và cộng**.

## 13. Tránh chuyển hành vi sang sai tầng

Một số lựa chọn có vẻ “rút ngắn chuỗi” nhưng tăng coupling:

### 13.1. Đưa presentation vào entity

~~~typescript
// Rủi ro: Order phải biết locale, format và chi tiết UI.
order.renderCheckoutHtml("vi-VN");
~~~

Nếu Order chỉ sở hữu tiền và dòng hàng, **render HTML** là trách nhiệm khác. Hợp đồng tốt hơn có thể là **order.subtotalVnd()** + **MoneyFormatter**/presenter. Domain không cần import UI framework hoặc stylesheet.

### 13.2. Đưa I/O của provider vào value object

~~~typescript
// Rủi ro: giá trị dòng hàng tự gọi mạng để lấy phí.
await orderLine.fetchCourierFeeFromProvider();
~~~

Line không nhất thiết là owner của shipping provider. Việc phụ thuộc I/O làm phép tính vốn thuần trở nên bất đồng bộ và khó test. Để application service lấy dữ liệu ngoài, đưa về policy hoặc operation phù hợp.

### 13.3. Đưa mọi thứ vào God Object

Một **Order** có thể bắt đầu nhỏ nhưng lớn dần khi mọi caller chuyển các chuỗi sâu vào đó: tiền, tồn kho, quyền truy cập, email, analytics, xuất PDF, retry, webhook.

**Move Method** không có nghĩa “thấy order trong chuỗi thì dồn hết vào Order”. Hãy xem **lý do thay đổi** và phần nào Order có dữ liệu/bất biến cần bảo vệ.

### 13.4. Tạo nhiều getter công khai không bảo vệ invariants

~~~typescript
class OrderWithSetters {
  setUnitPriceVnd(value: number): void { /* ... */ }
  setQuantity(value: number): void { /* ... */ }
  setSubtotalVnd(value: number): void { /* ... */ }
}
~~~

Nếu **subtotalVnd** là dữ liệu suy ra từ giá và quantity, ba setter có thể tạo giá trị lệch nhau. API có ý nghĩa hơn có thể là **changeQuantity(sku, quantity)** với điều kiện hợp lệ và tính subtotal khi đọc, hoặc cơ chế snapshot/bất biến được xác nhận.

### 13.5. “Không có chain” nhưng phụ thuộc vẫn ẩn

~~~typescript
function subtotalVnd(): number {
  return GlobalOrderContext.getCurrentOrder().computeSubtotal();
}
~~~

Hàm không còn chuỗi dài ở caller, nhưng giờ phụ thuộc vào **Global Data**. Nếu hai request cùng dùng context singleton, có thể lẫn đơn. Tốt hơn là truyền **Order** hoặc snapshot cụ thể vào use case theo đúng scope.

## 14. Side effect, lazy loading và hiệu năng của chuỗi lời gọi

Một chuỗi getter có thể trông như truy cập field nhưng thực tế **gây I/O**:

~~~typescript
const total = await order.getLinesFromRepository()
  .then(lines => calculateSubtotal(lines));
~~~

Nếu **getLines** qua ORM/proxy có lazy loading, việc chuyển method có thể đổi:

- Số truy vấn database.
- Thời điểm load dữ liệu.
- Transaction scope và session lifecycle.
- Lỗi khi dữ liệu chưa được nạp.
- Cache, invalidation hoặc lazy proxy behavior.

### 14.1. Tránh N+1 khi “đưa method vào entity”

Ví dụ một báo cáo danh sách 1.000 Order. Nếu mỗi lần gọi **order.subtotalVnd()** tự lazy-load lines, hệ thống có thể chạy một truy vấn lấy orders và 1.000 truy vấn lấy lines.

Không thể kết luận refactor tốt chỉ vì API ngắn hơn. Có thể cần:

- Eager/batched loading có giới hạn hợp lý.
- Projection/query aggregate tại database nếu báo cáo chỉ cần tổng.
- Read model lưu snapshot tổng theo yêu cầu tính nhất quán.
- Domain method thuần hoạt động trên dữ liệu đã có, còn việc load do application/query layer điều phối.

**Không tự đưa DB query vào OrderLine.lineTotalVnd()** nếu phép tính ban đầu là thuần. Việc này thay hành vi, hiệu năng và khả năng test.

### 14.2. Tách dữ liệu đọc khỏi dữ liệu điều khiển

Một trang danh sách có thể cần **100.000 bản ghi tổng hợp**. Dùng entity Order đầy đủ cho từng dòng chỉ để đọc subtotal chưa chắc phù hợp. Read model/projection tại query boundary có thể giảm tải và vẫn che giấu schema nội bộ khỏi UI.

Điều quan trọng là **quy tắc tổng tiền đã được xác nhận** phải nhất quán giữa đường command và đường đọc. Nếu dùng cached total, cần chính sách cập nhật/versioning rõ; không âm thầm có hai phép tính độc lập dễ lệch.

### 14.3. Tính toán số học không thể tùy tiện đổi

Trong ví dụ tiền VND, **amountVnd × quantity** dùng number. Khi giá lớn, quantity lớn hoặc tổng vượt **Number.MAX_SAFE_INTEGER**, kết quả có thể mất độ chính xác. Nếu refactor từ number sang **Money/BigInt** hay decimal:

- Phải xác nhận đơn vị, currency và chính sách rounding.
- Các thao tác **JSON serialization** của BigInt khác number.
- Test boundary và dữ liệu cũ phải được cập nhật.
- Đây là thay đổi model/contract có chủ đích, không chỉ Move Method.

Lợi ích của ranh giới OrderLine là có **một nơi chủ đạo** để thay cách biểu diễn giá khi yêu cầu thật xuất hiện.

## 15. Bảo toàn hợp đồng, lỗi và dữ liệu lịch sử

### 15.1. Một chuỗi sâu có thể thuộc hợp đồng công khai

Nếu **product.pricing.unitPrice.amountVnd** là schema SDK đã công bố cho đối tác, không thể xóa field ngay chỉ vì nội bộ chuyển sang **lineTotalVnd()**. Cần phân biệt:

- **Representation nội bộ** của domain có thể thay đổi sau khi di chuyển caller.
- **Schema public/API** đã có consumer có thể phải giữ, version hoặc deprecate.
- **Database schema** có dữ liệu lịch sử cần migration/rehydration.
- **Generated code/plugin** có thể phụ thuộc vào tên field dù tìm kiếm tĩnh nội bộ không phát hiện.

Tạo một adapter/facade tương thích trong quá trình migration có thể đúng. Nhưng không duy trì **hai công thức thành tiền khác nhau** độc lập.

### 15.2. Bảo toàn thứ tự lỗi và kiểm tra đầu vào

Giả sử trước đây checkout:

1. Kiểm tra quyền đọc đơn.
2. Kiểm tra input shipping.
3. Lấy dữ liệu đơn.
4. Tính subtotal.

Nếu chuyển sang **Order.fromRecord** và gọi ngay **subtotalVnd()** trước bước kiểm tra quyền, ta có thể làm lộ thông tin hoặc thay loại lỗi trả về.

**Refactoring không được tự đổi thứ tự kiểm tra bảo mật**, exception hoặc side effect. Test cần bao phủ những luồng lỗi quan trọng trong phạm vi hợp đồng.

### 15.3. Snapshot đã chốt không nên bị tính lại từ giá hiện hành

Một giá Product trong catalog có thể thay đổi sau khi đơn được xác nhận. Nếu OrderLine sử dụng **CatalogProduct.currentPriceVnd()** mỗi lần tính, invoice lịch sử có thể đổi tổng khi mở lại.

Trong ví dụ, OrderLine được tạo từ **price snapshot của dòng đơn**, nên thay giá trong object nguồn sau đó không đổi kết quả. Trong sản phẩm thật, bản chốt có thể cần lưu thêm currency, discount version, tax rule, ngày hiệu lực và bằng chứng quyết định. **Chuyển method gần dữ liệu không tự tạo snapshot lịch sử**; data contract phải được xác nhận riêng.

### 15.4. Concurrency và transaction vẫn là trách nhiệm cần xem

Một phương thức **order.subtotalVnd()** đúng trên một instance không bảo đảm hai request tải/sửa/lưu Order cùng lúc không ghi đè nhau. Nếu OrderLine quantity được sửa trong quá trình checkout, cần xác định lúc chốt snapshot và dùng transaction/optimistic concurrency/idempotency theo yêu cầu.

**Giảm Message Chains** là cải thiện kiến trúc và coupling. Nó không thay thế cơ chế đảm bảo tính nhất quán ở storage.

## 16. Các code smell liên quan và cách phân biệt

| Smell | Liên hệ với Message Chains | Điều cần phân biệt |
| --- | --- | --- |
| **Inappropriate Intimacy** | Caller biết quá sâu representation và có thể sửa bất biến của module khác. | Một DTO theo schema công khai có chuỗi field sâu nhưng không nhất thiết sai. |
| **Feature Envy** | Method chủ yếu dùng dữ liệu của đối tượng khác để thực hiện quyết định. | Đọc dữ liệu theo contract trong presentation có thể hợp lý. |
| **Middle Man** | Che chuỗi bằng nhiều phương thức forward vô nghĩa có thể tạo smell mới. | Một adapter tương thích hoặc facade use case có thể có giá trị. |
| **Shotgun Surgery** | Thay representation của một object làm nhiều caller dùng chuỗi phải sửa. | Public contract thay đổi thật có thể buộc consumer cập nhật hợp lệ. |
| **Duplicate Code** | Nhiều caller cùng tính **price × quantity** sau chuỗi getter. | Hai phép tính chỉ giống cú pháp nhưng khác policy chưa chắc nên gộp. |
| **Long Method** | Chuỗi dài kèm điều kiện và nhiều bước làm luồng khó hiểu. | Tách hàm không nhất thiết chuyển ownership; cần chọn đúng nơi. |
| **Large Class** | Dồn mọi method vào Order để xóa chain có thể tạo God Object. | Một aggregate nhiều hành vi liên quan cùng invariant có thể hợp lý. |
| **Mutable Data** | Getter trả collection/nested object cho caller sửa ngoài owner. | Read-only DTO với field public có thể hoàn toàn phù hợp. |
| **Global Data** | Giấu chain sau singleton/service locator có thể tăng phụ thuộc ngầm. | Config immutable có scope process là nhu cầu hợp lệ. |
| **Data Clumps** | Nhiều field nested luôn được truyền cùng nhau có thể cần value/parameter object. | Không tạo wrapper chỉ vì hai giá trị cùng xuất hiện một lần. |
| **Speculative Generality** | Tạo registry/strategy cho mỗi mắt xích dù mới có một use case. | Ranh giới test/I-O/hợp đồng thật có thể cần abstraction sớm. |

### 16.1. Tại sao hai smell có thể có cùng triệu chứng?

Một **CheckoutService** tự đọc **order.customer.profile.membership.tier** và tính giảm giá:

- Có **Message Chains** vì caller điều hướng qua nhiều object.
- Có thể có **Feature Envy** vì quyết định dựa trên nhiều dữ liệu của Customer/Membership.
- Có thể có **Inappropriate Intimacy** nếu caller biết các field private hoặc tự sửa state.
- Có thể có **Shotgun Surgery** nếu đổi cấu trúc membership phải sửa email, checkout, batch.

Không cần “chữa” từng tên smell bằng một pattern riêng. Chọn một thay đổi **giảm nguyên nhân chung**: đặt policy tại đúng owner và cho caller một contract cần thiết.

## 17. Quy trình refactoring từng bước

### Bước 1 — Ghi một triệu chứng có thể kiểm chứng

Ví dụ: “Đổi cách biểu diễn đơn giá đã chốt khiến Checkout, email và invoice phải sửa cùng biểu thức **product.pricing.unitPrice.amountVnd**; ba nơi còn tự nhân quantity.”

Đây là giả thuyết cụ thể hơn “có nhiều dấu chấm”.

### Bước 2 — Tìm toàn bộ consumer theo phạm vi được phép

Rà các nơi đọc chuỗi, getter, mapper, serializer, DI/config, ORM, plugin, tests và public API. Ghi rõ **đã kiểm**, **chưa kiểm** và **ngoài phạm vi**. **Không thấy usage trong một repo** không chứng minh external consumer bằng 0.

### Bước 3 — Viết bảng về ownership

Xác định **OrderLine** sở hữu gì, **Order** sở hữu gì, **ShippingPolicy** quyết định gì, **Checkout** chỉ điều phối gì. Với dữ liệu thuộc hai miền khác nhau, cân nhắc policy hoặc input context thay vì dồn vào một entity.

### Bước 4 — Đặt expected behavior và characterization tests

Test subtotal, totalUnits, ngưỡng miễn giao, case rỗng, market/mode và snapshot. Với code có I/O, thêm test lỗi và side effect. Nếu phát hiện hành vi cũ sai, tách bug fix có chủ đích khỏi structural refactor.

### Bước 5 — Chuyển một phép tính nhỏ trước

Trích **lineTotalVnd** và đưa về OrderLine hoặc module tương ứng. Kiểm tra compiler và test phạm vi liên quan. Không chuyển cùng lúc cả schema, rounding, validation và toàn bộ flow thanh toán.

### Bước 6 — Chuyển phần tổng hợp về owner collection

Thêm **Order.subtotalVnd()** và **Order.totalUnits()**. Đảm bảo caller không cần biết **Order.details.lines**. Nếu UI cần chi tiết, cung cấp read model có contract thay vì mutable collection.

### Bước 7 — Giữ policy và boundary đúng chỗ

Hàm preview vẫn gọi ShippingPolicy. Không chuyển HTTP/SDK, format UI, timezone hoặc authorization vào Order chỉ vì code cũ nằm trong một chuỗi.

### Bước 8 — Chuyển caller và giữ tương thích có chủ đích

Di chuyển Checkout trước, rồi email/invoice/job theo phạm vi. Có thể giữ shim cũ gọi API mới nếu contract phải duy trì. Tránh hai nơi thực hiện cùng một quy tắc độc lập trong giai đoạn migration.

### Bước 9 — Gỡ quyền truy cập nội bộ không còn cần

Khi mọi consumer được hỗ trợ đã chuyển, có thể thu hẹp export/getter hoặc đổi mapper. Nếu API công khai, dùng deprecation và version theo chính sách; không xóa tức thì chỉ vì test nội bộ xanh.

### Bước 10 — Đánh giá theo thay đổi tiếp theo

Thử đổi representation từ **unitPrice.amountVnd** sang **priceAtPurchase.valueVnd**. Nếu chỉ nơi map dữ liệu/OrderLine phải sửa còn Checkout vẫn giữ nguyên, đó là bằng chứng giảm coupling. Đo thêm performance và số truy vấn nếu có lazy loading.

## 18. Tình huống đối chiếu: khi nên và không nên chuyển xử lý

### Tình huống A — UI đọc schema công khai

Một component đọc **apiResponse.customer.address.city** để hiển thị. Schema API có version và được thiết kế cho consumer.

**Đánh giá:** Đây có thể là cách đọc dữ liệu bình thường. Không nhất thiết tạo class Customer với **getCity()** chỉ để ít dấu chấm hơn. Nếu API schema thay đổi thường xuyên, một frontend adapter/projection có thể che sự thay đổi tốt hơn.

### Tình huống B — Service tự tính tổng tiền dòng

Email, checkout và invoice đều viết **line.product.price.amount × line.quantity** trên snapshot của cùng order.

**Đánh giá:** Nếu đó là cùng một nguồn quyết định, chuyển **lineTotal** về owner và **subtotal** về Order/policy module có thể giảm duplication. Với hóa đơn đã chốt, phải dùng snapshot lịch sử, không giá catalog hiện hành.

### Tình huống C — Getter lộ mảng mutable

**Cart.getLines().push(...)** được gọi từ controller, worker và UI state adapter.

**Đánh giá:** Rủi ro ở **quyền sửa collection ngoài owner**, có thể dùng Encapsulate Collection và command như **addLine**. Trả một getter khác nhưng vẫn trả cùng mảng chưa giải quyết vấn đề.

### Tình huống D — Thông tin nằm ở nhiều miền

Muốn xét miễn phí giao hàng cần market, subtotal, delivery mode và tier. Developer định chuyển toàn bộ logic vào Customer vì chuỗi cũ bắt đầu từ **customer.profile...**.

**Đánh giá:** Customer không sở hữu tất cả dữ liệu. Policy chuyên trách nhận input tường minh thường phù hợp hơn, tránh Customer import Order/Shipping hoặc tạo cycle.

### Tình huống E — Một façade chỉ forward

**Checkout.getCustomerTier() → Order.getCustomerTier() → Customer.getTier() → Membership.getTier()**; controller vẫn tự tính loyalty discount.

**Đánh giá:** Có thể chỉ tạo Middle Man. Cần xác định ai sở hữu chính sách chiết khấu; đưa quyết định về policy, không chỉ thêm các getter.

### Tình huống F — ORM lazy loading

**Order.subtotalVnd()** mới gọi **order.getLines()** để lazy-load từ DB. Trang báo cáo hiển thị 2.000 đơn và mỗi đơn gây một truy vấn.

**Đánh giá:** API có vẻ đẹp hơn nhưng hiệu năng có thể kém hơn. Query projection, preloading hoặc batch fetching có thể phù hợp; giữ domain method thuần khi có thể.

### Tình huống G — Đường chain vào SDK thanh toán

**order.payment.providerSdk.currentTransaction.state** được controller dùng để quyết định đánh dấu PAID.

**Đánh giá:** Đây có thể là Inappropriate Intimacy với SDK và invariant Order. Adapter xác thực callback rồi trả **VerifiedPayment**; Order quyết định transition, application orchestration lưu/commit.

### Tình huống H — Null có ý nghĩa khác nhau

**account.profile?.manager?.email ?? ""** được chuyển thành **account.getManagerEmail()** luôn trả chuỗi rỗng.

**Đánh giá:** Cần xác nhận **manager chưa có**, **chưa tải dữ liệu** và **không được xem** có tương đương không. Getter có thể cần Option/Result hoặc exception đúng contract, không tự nuốt lỗi.

### Tình huống I — Value object Money nhỏ

**Money** giữ amount và currency, kiểm tra cộng cùng đơn vị, nhân theo quantity. Team muốn bỏ để giảm số class.

**Đánh giá:** Đây có thể là owner tốt cho bất biến tiền tệ. Không đồng nhất “ít class” với “ít coupling”; việc đưa phép tính vào OrderLine có thể dùng Money bên trong thay vì number nếu đã có yêu cầu thật.

### Tình huống J — Chuỗi sâu nhưng là thuật toán trên cây

Một parser đọc **node.children[i].token.position.offset** theo AST schema ổn định.

**Đánh giá:** Thuật toán cần biết cấu trúc cây/token như một contract. Không nhất thiết thêm **node.getOffsetForChildAt(i)** cho mọi chỗ nếu điều đó làm API phình ra. Xem quyền ownership, ổn định schema và mức đổi thực tế.

### Tình huống K — Sau refactor phát sinh cycle

Checkout không còn truy cập Product nhưng Order import ShippingPolicy, ShippingPolicy lại import Order để lấy tier.

**Đánh giá:** Đã giảm chuỗi ở caller nhưng tạo coupling hai chiều. Rà chính sách nào cần input nào; có thể truyền subtotal và market vào policy và giữ Order độc lập với shipping.

### Tình huống L — Thay schema public

SDK của đối tác đang công bố **order.details.lines[].product.pricing.unitPrice**. Nội bộ đã chuyển sang OrderLine và muốn xóa field từ API ngay.

**Đánh giá:** Cần migration/deprecation/version và contract tests. Refactor nội bộ không cho phép phá hợp đồng công khai không được xác nhận.

### Tình huống M — Dữ liệu snapshot và dữ liệu live bị nhầm

Invoice dựng lại **currentProduct.price** từ catalog thay vì giá đã bán.

**Đánh giá:** Move Method đến Product có thể làm bug nghiêm trọng hơn vì owner của giá hiện hành không phải owner của giá đã chốt. Cần đưa tiền giao dịch vào OrderLineSnapshot và test lịch sử.

### Tình huống N — Test bám vào internal getter

Một unit test mock **order.getDetails().getLines()[0].getProduct().getPricing()...** để xác nhận phí.

**Đánh giá:** Test đang phụ thuộc representation. Test domain behavior qua **subtotalVnd** và policy qua input đơn giản có thể bền hơn; với mapper/schema, vẫn cần contract test đúng cấp.

## 19. Bài tập tự kiểm tra

### Bài 1 — Nhìn chuỗi chưa đủ

~~~typescript
const city = dto.customer.deliveryAddress.city;
~~~

**Câu hỏi:** Có nhất thiết phải chuyển xử lý thành **dto.getCity()**?

**Gợi ý:** Không. Nếu đây là DTO/schema công khai, consumer được phép đọc field. Cần biết representation có phải internal dễ đổi không và có logic miền bị đặt sai chỗ không.

### Bài 2 — Ai sở hữu phép nhân?

Checkout tính **line.product.pricing.unitPrice.amountVnd × line.quantity** cho từng dòng.

**Câu hỏi:** Nên đặt phép tính ở đâu nếu dòng sở hữu giá đã chốt và số lượng?

**Gợi ý:** **OrderLine.lineTotalVnd()** hoặc hàm module OrderLine là ứng viên tốt. Product catalog không nhất thiết sở hữu quantity của đơn.

### Bài 3 — Ai sở hữu subtotal?

Sau khi có **OrderLine.lineTotalVnd()**, Checkout vẫn gọi **order.getLines().reduce(...)**.

**Câu hỏi:** Có thể giảm coupling tiếp thế nào?

**Gợi ý:** Nếu Order là owner collection và tổng tiền, **Order.subtotalVnd()** có thể tập trung aggregation; Checkout chỉ đọc kết quả.

### Bài 4 — Không chuyển sai chính sách

Điều kiện miễn ship phụ thuộc **market, mode, subtotal**. Có đề xuất đưa nó vào Order vì Checkout đã lấy subtotal từ Order.

**Câu hỏi:** Phản chứng nào quan trọng?

**Gợi ý:** Order có thực sự sở hữu market/mode và vòng đời policy không? Nếu thuộc shipping, để ShippingPolicy nhận subtotal và ShippingSelection rõ ràng.

### Bài 5 — Getter ngắn nhưng nguy hiểm

~~~typescript
const lines = order.getLines();
lines[0].quantity = 999;
~~~

**Câu hỏi:** Message Chain đã biến mất, vậy thiết kế đã an toàn chưa?

**Gợi ý:** Chưa; getter trả mutable reference nên caller vẫn sửa bất biến. Cần ownership, snapshot/read model hoặc command có kiểm tra.

### Bài 6 — Vòng phụ thuộc mới

Để tránh chain, Order import ShippingPolicy; ShippingPolicy import Order và Customer.

**Câu hỏi:** Rủi ro và lựa chọn khác?

**Gợi ý:** Có thể tạo phụ thuộc hai chiều, khó test và mở rộng. Policy nhận input có tên như subtotal/market/mode thay vì import toàn bộ object.

### Bài 7 — Một context quá lớn

**PricingPolicy.calculate(appContext)** nhận object gồm token, user, logger, DB connection, cart và shipping config dù chỉ đọc subtotal, market.

**Câu hỏi:** Có phải API tường minh không?

**Gợi ý:** Có tên input nhưng dependency thực bị giấu. Truyền một Pricing/ShippingContext nhỏ hoặc các giá trị tối thiểu có nghĩa.

### Bài 8 — Lazy loading bất ngờ

Trong báo cáo 1.000 đơn, mỗi lần gọi **order.subtotalVnd()** gây query lấy lines.

**Câu hỏi:** Vì sao không thể kết luận refactor thành công chỉ từ code?

**Gợi ý:** Có thể N+1. Cần đo query count/latency và chọn eager load, batch hoặc read projection phù hợp.

### Bài 9 — Giá đang chạy hay giá lịch sử?

Một đơn đã bán giá 100.000, catalog giờ là 120.000. OrderLine sau refactor gọi **Product.currentPrice()**.

**Câu hỏi:** Điều gì sai?

**Gợi ý:** Đã đổi nguồn giá sang dữ liệu live. Snapshot đơn phải giữ giá đã chốt theo hợp đồng; test khi catalog thay đổi không làm invoice đổi.

### Bài 10 — Fallback âm thầm

Chuỗi cũ **customer.address?.countryCode** trả undefined khi thiếu địa chỉ; method mới **getCountryCode()** trả **"VN"**.

**Câu hỏi:** Đây có phải refactoring bảo toàn hành vi không?

**Gợi ý:** Không nếu fallback chưa được yêu cầu. Cần kiểm tra trường hợp không có địa chỉ và policy xử lý lỗi/thông báo.

### Bài 11 — Một lớp chỉ forward

Ba class mới xuất hiện để các consumer gọi **getUnitPriceAmountVnd()**, nhưng vẫn tự nhân quantity, làm tròn và cộng tổng ở nhiều nơi.

**Câu hỏi:** Vì sao chưa giải quyết nguyên nhân?

**Gợi ý:** Chỉ Hide Delegate mà không chuyển quyết định về owner. Cần nhận diện nơi sở hữu phép tính, tránh nhiều Middle Man.

### Bài 12 — Đổi representation

**unitPrice.amountVnd** đổi thành **priceAtPurchase.valueVnd**. Trước refactor, bảy caller phải sửa; sau, chỉ mapper OrderLine phải sửa.

**Câu hỏi:** Đây là bằng chứng cho điều gì? Cần kiểm gì thêm?

**Gợi ý:** Giảm coupling vào representation. Vẫn cần test tiền, snapshot, API public, persistence và hiệu năng nếu nơi lấy dữ liệu đổi.

### Bài 13 — Public API

SDK đã công bố cấu trúc **order.details.lines** cho plugin đối tác. Internal code mới dùng **Order.subtotalVnd()**.

**Câu hỏi:** Có được xóa trường JSON cũ ngay không?

**Gợi ý:** Không khi còn hợp đồng được hỗ trợ. Xác minh consumer ngoài repo, deprecation/versioning và migration.

### Bài 14 — Truy cập dữ liệu trong adapter

Một adapter đọc **paymentResponse.data.transaction.status.code** để chuyển thành **VerifiedPayment**.

**Câu hỏi:** Có tự động là Message Chains smell không?

**Gợi ý:** Đây có thể là trách nhiệm đúng tại biên provider; adapter có quyền hiểu schema ngoài. Smell đáng lo nếu controller/Order khắp nơi cũng biết cấu trúc SDK.

### Bài 15 — Bài toán cần hai nguồn dữ liệu

Tính phí bảo hiểm cần tuổi người dùng, loại sản phẩm, mức rủi ro và lịch sử từ hệ thống ngoài.

**Câu hỏi:** Có nên đưa mọi logic vào Person vì chuỗi truy cập bắt đầu từ Person?

**Gợi ý:** Không nhất thiết. Một domain policy/use case nhận input đã xác thực có thể đúng hơn. Owner của một field không tự là owner của toàn bộ quyết định.

### Bài 16 — Kiểm chứng thay vì đếm dấu chấm

Một code review phát hiện 14 chuỗi truy cập sâu, 10 thuộc DTO công khai, 2 thuộc AST, 2 nằm trong domain service tự tính nghiệp vụ từ object khác.

**Câu hỏi:** Nên ưu tiên điều tra phần nào?

**Gợi ý:** Hai chuỗi ở domain service đáng ưu tiên nếu chúng dẫn đến duplicated policy, vi phạm invariant hoặc Shotgun Surgery. Không refactor 14 chỗ chỉ theo số dấu chấm.

## 20. Mẫu ghi chú chẩn đoán và quyết định trong code review

| Mục | Bằng chứng cần ghi |
| --- | --- |
| **Caller và chuỗi hiện tại** | Hàm nào đang truy cập qua những object/field/getter nào? |
| **Kết quả thật sự cần** | Một giá trị, một quyết định, một bản đọc hay một hành động thay đổi trạng thái? |
| **Phân loại dữ liệu** | Internal representation, DTO, ORM, SDK, AST hay public API có schema? |
| **Phần xử lý đang sai owner** | Phép tính, invariant hoặc cập nhật state nào caller đang làm thay? |
| **Chủ sở hữu đề xuất** | OrderLine, Order, policy, adapter, query projection hay module function? Vì sao? |
| **Những input thực sự cần** | Thông tin cùng một object hay nhiều miền? Có nên dùng parameter object nhỏ không? |
| **Bên gọi và hợp đồng** | Import, DI, plugin, public exports, generated code, ORM và consumer ngoài repo? |
| **Phản chứng** | DTO/schema ổn định, thuật toán cây, adapter có trách nhiệm riêng, hoặc scope đã hợp lý? |
| **Giải pháp tối thiểu** | Move Method, Hide Delegate, Extract Function, Encapsulate Collection, read model hay giữ nguyên? |
| **Rủi ro sau chuyển** | God Object, Middle Man, cycle, global state, lazy load/N+1, stale snapshot? |
| **Bảo vệ hành vi** | Test expected totals, thứ tự lỗi, null/default, tiền tệ, side effects, data history. |
| **Migration** | Caller nào chuyển, shim nào giữ, khi nào gỡ, version/schema nào cần cập nhật? |
| **Tiêu chí thành công** | Ít consumer biết internals hơn, quy tắc đúng owner, thay representation không lan rộng. |

## Ghi nhớ

- **Message Chains là tín hiệu coupling, không phải bản án dựa trên dấu chấm.** Chuỗi trên DTO công khai hoặc AST có thể chính là hợp đồng dữ liệu cần dùng.
- **Chuyển một phần xử lý về đúng owner** thường có giá trị hơn việc tạo getter rút ngắn chuỗi. OrderLine có thể tính thành tiền dòng; Order tổng hợp; ShippingPolicy quyết định phí theo ngữ cảnh.
- **Đừng chuyển toàn bộ nghiệp vụ vào object cuối chuỗi.** Khi quyết định cần dữ liệu từ nhiều miền, dùng policy/use case với input rõ và giữ I/O ở boundary phù hợp.
- **Ẩn representation, không ẩn dependency quan trọng.** Tránh getter trả mutable collection, service locator, context khổng lồ hoặc chuỗi Middle Man chỉ forward.
- **Giữ hợp đồng về null, lỗi, thứ tự, giá đã chốt và dữ liệu công khai.** Move Method không mặc nhiên bảo toàn validation, snapshot, persistence và API compatibility.
- **Test theo các cấp trách nhiệm**: phép tính dòng, tổng của đơn, policy, preview và integration khi cần; kèm expected result độc lập với code cũ.
- **Đo cả chi phí thay đổi và hiệu năng.** Một API ngắn hơn nhưng gây N+1 hoặc transaction lỗi không phải refactor thành công.
- **Không áp dụng refactoring máy móc.** Chọn kỹ thuật theo trách nhiệm thật, test, các bên gọi và rủi ro bảo trì đã xác nhận.

Khi gặp một chuỗi **a.b.c.d**, đừng hỏi ngay “làm sao rút còn một dấu chấm?”. Hãy hỏi: **“Caller thật sự cần kết quả hoặc hành vi nào?”, “Đoạn xử lý đang dựa vào thông tin và bất biến của ai?”, “Nếu chủ sở hữu thay representation, những consumer nào đáng lẽ không phải đổi?”**. Trả lời ba câu hỏi đó bằng ngữ cảnh và test sẽ giúp chuyển đúng phần xử lý về nơi sở hữu thông tin cần thiết, thay vì chỉ che một chuỗi dài bằng một lớp trung gian mới.
