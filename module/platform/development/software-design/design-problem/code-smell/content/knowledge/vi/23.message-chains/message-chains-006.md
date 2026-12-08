# Liên hệ nguyên tắc biết ít về cộng tác viên với thiết kế giao diện

Một màn hình checkout chỉ cần trả lời câu hỏi **“Phí giao hàng ước tính cho giỏ này là bao nhiêu?”**. Nhưng trong một hệ thống nhiều lớp, presenter có thể phải đi qua `cart.customer.profile.defaultAddress.geography.zone.code`, đọc `cart.customer.membership.tier`, mở `cart.fulfillment.preference.serviceLevel` và tự tính phí. Khi đội địa chỉ đổi cấu trúc lưu vùng, màn hình checkout phải sửa. Khi chính sách giảm phí đổi, presenter, API và job cùng phải sửa. Đó là dấu hiệu **Message Chains** và nguy cơ phụ thuộc vào chi tiết không thuộc trách nhiệm của caller.

**Nguyên tắc biết ít về cộng tác viên** (*Principle of Least Knowledge*, thường gắn với **Law of Demeter**) đề xuất một định hướng: mỗi thành phần nên giao tiếp qua **những cộng tác viên và hợp đồng gần với trách nhiệm của mình**, thay vì phải biết đường đi xuyên qua đồ thị object. Nhưng đây không phải mệnh lệnh cấm mọi dấu chấm. API fluent, DTO, immutable value object và mapper có thể cho phép truy cập nhiều tầng một cách có chủ đích.

Bài **“Liên hệ nguyên tắc biết ít về cộng tác viên với thiết kế giao diện”** thuộc chương **Chuỗi lời gọi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Nội dung đặt Message Chains trong bối cảnh nhận diện code smell **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**: quan sát ngữ cảnh, test và lịch sử thay đổi để nhận diện rủi ro về trách nhiệm/khả năng bảo trì, sau đó chọn refactoring thực sự cải thiện interface thay vì sửa máy móc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Message Chains và Principle of Least Knowledge qua các ví dụ có và không có tác hại.
- Phân biệt **biết một cộng tác viên trực tiếp** với **biết cấu trúc và hợp đồng nội bộ của nhiều đối tượng trung gian**.
- Phân tích interface theo nhu cầu consumer: **consumer muốn làm gì/hỏi gì**, dữ liệu tối thiểu, quyền truy cập, lỗi và vòng đời.
- Tìm những chỗ cùng một chuỗi truy cập xuất hiện trong UI, API, use case, report hoặc worker.
- Phân biệt **Message Chains**, **Inappropriate Intimacy**, **Feature Envy**, **Data Class**, **Middle Man** và **Global Data**.
- Cân nhắc `Hide Delegate`, `Move Method`, `Extract Function`, **domain policy**, **application port** và projection/read model hẹp.
- Hiểu tại sao chuyển mọi chuỗi thành getter chuyển tiếp, một `EverythingFacade` hoặc `AppContext` không giải quyết nguyên nhân.
- Viết test cho hành vi, contract, khả năng thay đổi schema, quyền truy cập và trạng thái lịch sử.
- Đánh giá refactoring qua **phạm vi thay đổi, năng lực được cấp và độ ổn định hợp đồng**, không chỉ số dấu chấm được xóa.

## 2. Message Chains là gì?

Một chuỗi lời gọi xuất hiện khi caller đi qua nhiều đối tượng trung gian để lấy thông tin hoặc thực hiện hành vi ở đối tượng xa:

~~~typescript
const zoneCode =
  cart.customer.profile.defaultAddress.geography.zone.code;
~~~

Hoặc:

~~~typescript
cart.getCustomer()
  .getProfile()
  .getDefaultAddress()
  .getGeography()
  .getZoneCode();
~~~

Cả hai đều khiến code của caller **biết đường đi chi tiết** từ `Cart` qua `Customer`, `Profile`, `Address`, `Geography` tới `Zone`. Nếu các đối tượng trung gian thay đổi tên hoặc cách tổ chức, caller có thể phải sửa dù nhu cầu của nó không đổi.

Một chuỗi đáng nghi thường có một hoặc nhiều đặc điểm:

- Caller chỉ cần một câu trả lời nhưng phải **đi qua nhiều bước điều hướng**.
- Caller phải biết null có thể xuất hiện ở từng cấp và tự chọn fallback.
- Caller tự ghép quy tắc bằng các field bên trong của đối tượng khác.
- Caller nhận tham chiếu mutable và có thể sửa trạng thái sâu.
- Cùng chuỗi xuất hiện tại nhiều nơi với cách xử lý lỗi khác nhau.
- Một thay đổi schema nội bộ tạo ra nhiều thay đổi ở module không sở hữu schema.
- Test của caller buộc dựng cả đồ thị object hoặc mock hàng loạt getter.

### 2.1. Message Chains khác “code có nhiều dấu chấm”

~~~typescript
const slug = "  Hello World  "
  .trim()
  .toLowerCase()
  .replaceAll(" ", "-");
~~~

Ở đây chuỗi method làm việc trên giá trị string qua API công khai ổn định. Nó không yêu cầu code hiểu nhiều collaborator ẩn của domain. Tương tự, builder hoặc query DSL được thiết kế để chain là một lựa chọn interface hợp lệ.

Ngược lại, chỉ một cấp truy cập cũng có thể gây rủi ro:

~~~typescript
order.status = "PAID";
~~~

Nếu `Order` có bất biến phức tạp về payment, một assignment ngắn có thể phá quy tắc nhiều hơn chuỗi fluent dài. **Cú pháp chỉ là tín hiệu để điều tra, không phải phán quyết.**

### 2.2. Truy cập sâu để đọc khác với truy cập sâu để ghi

~~~typescript
// Đọc dữ liệu từ một DTO công khai.
const city = response.shippingAddress.city;

// Đi xuyên qua các object rồi tự sửa trạng thái nghiệp vụ.
order.payment.capture.state = "REFUNDED";
~~~

Câu thứ nhất có thể là contract của DTO. Câu thứ hai có thể bỏ qua việc gateway đã hoàn tiền thật hay chưa. Khi đọc một chuỗi, hãy ghi rõ **caller đang quan sát, quyết định hay thay đổi trạng thái**.

## 3. Nguyên tắc biết ít về cộng tác viên

Một cách diễn đạt thực hành của Law of Demeter là:

> Hãy để một thành phần làm việc với những đối tượng mà nó có quan hệ trực tiếp và giao tiếp qua hành vi/hợp đồng của chúng, thay vì mò qua toàn bộ đồ thị bên trong.

Trong các diễn giải hướng đối tượng cổ điển, những đối tượng “gần” thường gồm chính đối tượng hiện tại, các tham số, thành phần được tạo tại chỗ và những collaborator trực tiếp được sở hữu/nhận hợp lệ. Đây là **hướng dẫn giảm phụ thuộc vào cấu trúc xa**, không phải một quy tắc máy móc dựa trên số dấu chấm.

### 3.1. Một tác vụ nhưng nhiều mức biết

Giả sử cần tính phí giao hàng cho giỏ `cart-1`.

| Caller biết gì? | Ví dụ | Đánh giá ban đầu |
| --- | --- | --- |
| **Mục tiêu** | “Lấy phí giao ước tính cho cart-1” | Phù hợp nhu cầu UI |
| **Hợp đồng trực tiếp** | `shippingQuotes.quoteForCart(request)` | Có ranh giới chức năng rõ |
| **Facts tối thiểu của policy** | `zone, serviceLevel, memberTier` | Phù hợp khi là input của pricing |
| **Đường lồng trong object** | `cart.customer.profile.address.zone.code` | Có thể làm UI lệ thuộc cấu trúc |
| **Triển khai đối tác** | `provider.rateTable.zones[...].surcharge` | Không nên rò vào checkout UI |
| **Quyền ghi ngoài nhu cầu** | `cart.customer.profile.defaultAddress = ...` | Rủi ro lớn nếu UI chỉ cần đọc phí |

Nguyên tắc “biết ít” không có nghĩa **giấu mọi dữ liệu**. Nó đòi hỏi mỗi bên **chỉ cần biết đúng khái niệm và khả năng phục vụ trách nhiệm của mình**.

### 3.2. “Bạn muốn làm gì?” thay vì “Bạn lưu dữ liệu ra sao?”

Một thiết kế interface tốt thường bắt đầu từ câu hỏi của consumer:

- Presenter muốn **hiển thị báo giá giao hàng**.
- Pricing policy muốn **tính phí từ facts đã chuẩn hóa**.
- Adapter địa chỉ muốn **chuyển schema vùng địa lý sang zone có nghĩa trong domain**.
- Repository muốn **lưu/tải cấu trúc theo schema**.
- Command checkout muốn **chốt giá và tạo đơn** với kiểm tra tại thời điểm ghi.

Nếu một presenter phải hiểu cả cấu trúc địa chỉ, chính sách membership và cách gọi pricing provider, trách nhiệm đã bị trượt khỏi những nơi chuyên môn.

### 3.3. Không đồng nhất Principle of Least Knowledge với Principle of Least Privilege

Hai nguyên tắc liên quan nhưng khác nhau:

- **Least Knowledge:** hạn chế hiểu biết về chi tiết và đường đi qua cộng tác viên.
- **Least Privilege:** chỉ cấp quyền/năng lực tối thiểu cần thiết, chẳng hạn một query service không có quyền ghi database.

Một interface có thể ngắn nhưng vẫn trao `DatabaseClient` hoặc `AdminToken` cho mọi consumer; như vậy chưa đáp ứng least privilege. Ngược lại, một DTO chứa nhiều field nhưng chỉ có quyền đọc có thể phù hợp với nhiệm vụ tích hợp.

## 4. Tình huống xuyên suốt: presenter phải hiểu quá nhiều về Cart

Giả sử trang checkout hiển thị phí giao dự kiến. Có hai vùng giao trong ví dụ:

| Vùng | STANDARD | EXPRESS |
| --- | ---: | ---: |
| `INNER` | 20.000 VND | 50.000 VND |
| `OUTER` | 40.000 VND | 70.000 VND |

Khách `GOLD` được giảm thêm 5.000 VND phí giao, tối thiểu phí là 0. Đây là **số liệu giả định để học**, không phải chính sách của một doanh nghiệp thật. Ví dụ không xử lý thuế, nhiều loại tiền, giới hạn giỏ, phiên bản chính sách hoặc SLA thực tế.

### 4.1. Cấu trúc dữ liệu ban đầu

~~~typescript
type DeliveryZone = "INNER" | "OUTER";
type ServiceLevel = "STANDARD" | "EXPRESS";
type MemberTier = "REGULAR" | "GOLD";

type CartBefore = Readonly<{
  id: string;
  customer: {
    profile: {
      membership: { tier: MemberTier };
      defaultAddress: {
        geography: {
          zone: { code: DeliveryZone };
        };
      };
    };
  };
  fulfillment: {
    preference: { serviceLevel: ServiceLevel };
  };
}>;
~~~

`CartBefore` là một type chỉ phục vụ ví dụ, chưa có xử lý null, version, schema validation hoặc API authorization. Trong thiết kế thật, việc chọn địa chỉ giao có thể độc lập với địa chỉ mặc định của khách và phải được xác nhận tại checkout.

### 4.2. Presenter đọc sâu và tự tính giá

~~~typescript
class CheckoutPresenterBefore {
  shippingFeeVnd(cart: CartBefore): number {
    const zone =
      cart.customer.profile.defaultAddress.geography.zone.code;
    const service =
      cart.fulfillment.preference.serviceLevel;
    const tier =
      cart.customer.profile.membership.tier;

    let baseFeeVnd: number;

    if (zone === "INNER") {
      baseFeeVnd = service === "EXPRESS" ? 50_000 : 20_000;
    } else {
      baseFeeVnd = service === "EXPRESS" ? 70_000 : 40_000;
    }

    return Math.max(
      0,
      baseFeeVnd - (tier === "GOLD" ? 5_000 : 0)
    );
  }
}
~~~

Vấn đề không chỉ ở **ba chuỗi truy cập**. Presenter đã nhận cả trách nhiệm:

1. Hiểu cấu trúc `Customer.Profile.DefaultAddress.Geography.Zone`.
2. Hiểu cách `Cart` lưu mức dịch vụ giao.
3. Hiểu nơi membership được lưu.
4. Sở hữu bảng phí `INNER/OUTER` và giảm phí `GOLD`.
5. Giả định tất cả thông tin trên luôn tồn tại và đủ mới.

Khi chính sách tăng phí EXPRESS, presenter phải sửa. Khi team địa chỉ đổi model vùng giao, presenter cũng phải sửa. Khi một worker lập đơn dùng logic tương tự, quy tắc phí có thể bị nhân bản và sai lệch.

### 4.3. Bản đồ phụ thuộc trước refactoring

~~~mermaid
flowchart TD
    UI["CheckoutPresenter"] --> C["Cart"]
    C --> CU["Customer"]
    CU --> PR["Profile"]
    PR --> AD["DefaultAddress"]
    AD --> GE["Geography"]
    GE --> Z["Zone.code"]
    C --> FU["Fulfillment.preference.serviceLevel"]
    PR --> ME["Membership.tier"]
    UI --> P["Tự tính chính sách phí"]
    UI --> R["Render UI"]
~~~

Ở sơ đồ này, presenter chịu ảnh hưởng khi một mắt xích phía dưới đổi. Phần lớn những mắt xích ấy **không phải hợp đồng giao diện cần thiết để render phí**.

## 5. Xác định trách nhiệm nào nên biết điều gì

Một hướng tốt là chia rõ:

| Thành phần | Cần biết | Không cần biết |
| --- | --- | --- |
| **Checkout presenter** | Cart ID hoặc request hợp lệ, kết quả báo giá, format hiển thị | Cấu trúc sâu của Cart, ORM, bảng phí nội bộ |
| **Shipping quote query** | Cách cung cấp ước lượng cho request được phép | Field JSON của provider vận chuyển |
| **Facts reader/mapper** | Cách lấy những facts từ schema hiện tại | Cách trình bày UI hoặc gửi email |
| **Shipping pricing policy** | Zone, service level, tier và công thức phí | Customer graph, database, HTTP controller |
| **Checkout command** | Snapshot giá và điều kiện chốt đơn | Kết quả preview cũ như bằng chứng vĩnh viễn |
| **Provider adapter** | Schema và error contract của đối tác | UI nên dùng mấy chữ để hiển thị |

Bảng này không bắt buộc một microservice cho mỗi hàng. Các thành phần có thể nằm trong **cùng ứng dụng và cùng module**, nhưng có những interface đủ hẹp để từng trách nhiệm thay đổi độc lập.

### 5.1. Đầu ra nên phản ánh câu hỏi của consumer

Presenter hỏi “phí giao hàng dự kiến là bao nhiêu?”; một kết quả hẹp là:

~~~typescript
type ShippingQuoteView = Readonly<{
  cartId: string;
  feeVnd: number;
  currency: "VND";
  serviceLevel: ServiceLevel;
  estimated: true;
}>;
~~~

Không cần trả về toàn bộ `CartBefore`, `CustomerProfile`, `AddressGraph` và `ProviderSettings`. Field `estimated` nhắc rằng báo giá **chưa phải phí đã chốt**, có thể cần tính lại khi checkout.

### 5.2. Input nên phản ánh trách nhiệm của consumer

~~~typescript
type ShippingQuoteRequest = Readonly<{
  cartId: string;
  actorId: string;
}>;
~~~

Đây là payload nội bộ **sau khi danh tính actor đã được xác thực**. Không được lấy `actorId` do client tùy ý khai rồi coi đó là bằng chứng quyền truy cập. Bước auth ở HTTP/worker boundary và khả năng giới hạn tenant khi đọc dữ liệu vẫn phải được kiểm chứng.

### 5.3. Interface hẹp cho consumer

~~~typescript
interface ShippingQuoteReader {
  quoteForCart(
    request: ShippingQuoteRequest
  ): Promise<ShippingQuoteView>;
}
~~~

Presenter phụ thuộc vào **một năng lực đúng nhiệm vụ**: yêu cầu báo giá cho một cart. Nó không cần biết `getCustomer()` hoặc `getAddress()`, càng không được nhận quyền gọi `reserveStock` hay `chargePayment` chỉ để render.

## 6. Presenter sau refactoring: dựa vào hợp đồng, không vào cấu trúc sâu

~~~typescript
class CheckoutPresenter {
  constructor(private readonly quotes: ShippingQuoteReader) {}

  async shippingFeeLabel(
    request: ShippingQuoteRequest
  ): Promise<string> {
    const quote = await this.quotes.quoteForCart(request);
    return "Phí giao hàng dự kiến: " +
      quote.feeVnd.toLocaleString("vi-VN") +
      " " + quote.currency;
  }
}
~~~

Điểm thay đổi:

- Presenter biết `ShippingQuoteReader` là **cộng tác viên trực tiếp**.
- Presenter không biết địa chỉ nằm ở `customer.profile.defaultAddress` hay `cart.shippingAddress`.
- Presenter không tự tính phí, nên một ticket pricing không bắt sửa UI nếu output contract giữ nguyên.
- Presenter không có quyền ghi giá hay thay đổi trạng thái đơn.
- Hợp đồng lỗi và quyền truy cập của `quoteForCart` có thể được test riêng.

Đây không chỉ là cách “giảm dấu chấm”. Nó giảm **tri thức nội bộ cần thiết** để một component hoàn thành trách nhiệm.

### 6.1. Không phải lúc nào cũng cần một interface mới

Nếu chỉ có một hàm thuần và một caller trong cùng module, việc tách thành `formatShippingQuote(quote)` và `calculateShippingFee(facts)` có thể đã đủ. Interface `ShippingQuoteReader` có giá trị khi cần cô lập **quy tắc, nguồn dữ liệu, quyền truy cập hoặc dependency** khỏi presenter. Tránh tạo một interface cho mọi lệnh gọi nhỏ chỉ để có thêm layer.

## 7. Domain policy nhận facts tối thiểu, không nhận nguyên object graph

Để trả lời bài toán báo giá, policy chỉ cần ba giá trị:

~~~typescript
type ShippingPricingFacts = Readonly<{
  zone: DeliveryZone;
  serviceLevel: ServiceLevel;
  memberTier: MemberTier;
}>;

class ShippingPricingPolicy {
  feeVnd(facts: ShippingPricingFacts): number {
    const baseFees: Readonly<
      Record<DeliveryZone, Record<ServiceLevel, number>>
    > = {
      INNER: {
        STANDARD: 20_000,
        EXPRESS: 50_000
      },
      OUTER: {
        STANDARD: 40_000,
        EXPRESS: 70_000
      }
    };

    const base = baseFees[facts.zone][facts.serviceLevel];
    const memberDiscountVnd =
      facts.memberTier === "GOLD" ? 5_000 : 0;

    return Math.max(0, base - memberDiscountVnd);
  }
}
~~~

Trong ví dụ, `zone`, `serviceLevel` và `memberTier` là các union type có tập giá trị khép kín. **TypeScript không xác thực JSON runtime**; khi dữ liệu đến từ database hoặc API, cần validate trước khi dựng `ShippingPricingFacts`.

Hàm không cần:

- `Cart`, `Customer` và đường truy cập field lồng nhau.
- Database connection.
- Đối tác vận chuyển hoặc người có quyền tạo đơn.
- Token thanh toán và chức năng gửi email.
- Một `EverythingContext` chứa đủ mọi dependency.

Đó là **interface được thiết kế theo thông tin tối thiểu thực sự cần dùng**, không phải việc đưa cả đồ thị object vào một tham số khác tên.

### 7.1. Chuyển đổi schema phải diễn ra ở nơi biết schema

Một adapter/reader có thể biết rằng địa chỉ được lưu ở `customer.profile.defaultAddress.geography.zone.code`. Đó là **trách nhiệm đọc và ánh xạ dữ liệu**. Khi cấu trúc thay đổi, adapter được phép sửa; presenter và pricing policy không cần hiểu version schema.

Không thể làm mọi chi tiết biến mất khỏi toàn hệ thống: **một nơi có trách nhiệm biến đổi schema cần biết schema**. Nguyên tắc biết ít hướng tới **cô lập tri thức**, không phải phủ nhận sự tồn tại của nó.

## 8. Query service nối những cộng tác viên trực tiếp

Một lớp ứng dụng có thể kết hợp permission check, reader và pricing policy:

~~~typescript
interface CartQuoteFactsReader {
  readFactsForCart(
    cartId: string
  ): Promise<ShippingPricingFacts | null>;
}

interface QuoteAccessPolicy {
  canReadQuote(
    actorId: string,
    cartId: string
  ): Promise<boolean>;
}

class CheckoutShippingQuoteService implements ShippingQuoteReader {
  constructor(
    private readonly access: QuoteAccessPolicy,
    private readonly factsReader: CartQuoteFactsReader,
    private readonly pricing: ShippingPricingPolicy
  ) {}

  async quoteForCart(
    request: ShippingQuoteRequest
  ): Promise<ShippingQuoteView> {
    if (!(await this.access.canReadQuote(
      request.actorId,
      request.cartId
    ))) {
      throw new Error("Quote unavailable");
    }

    const facts = await this.factsReader.readFactsForCart(
      request.cartId
    );

    if (facts === null) {
      throw new Error("Quote unavailable");
    }

    return {
      cartId: request.cartId,
      feeVnd: this.pricing.feeVnd(facts),
      currency: "VND",
      serviceLevel: facts.serviceLevel,
      estimated: true
    };
  }
}
~~~

Ví dụ dùng cùng lỗi `"Quote unavailable"` để tránh lộ sự tồn tại của cart qua khác biệt thông báo. Một API thật phải cân nhắc mã HTTP, logging nội bộ, quyền xem thông tin và hợp đồng sản phẩm. `QuoteAccessPolicy` ở đây là **boundary được giả định đã thực hiện đúng việc xác thực**, không phải bảo mật được chứng minh chỉ bằng interface.

**Lưu ý quan trọng về tenant isolation:** kiểm tra quyền ở một port rồi đọc dữ liệu ở port khác vẫn cần bảo đảm reader áp phạm vi tenant/actor đúng. Với dữ liệu nhạy cảm hoặc cập nhật đồng thời, có thể cần query có ràng buộc quyền ngay trong storage hoặc giao dịch thích hợp; không coi check-then-read là bằng chứng tuyệt đối an toàn.

### 8.1. Nơi nào vẫn cần biết chi tiết sâu?

Implementation của `CartQuoteFactsReader` có thể phải đọc schema hiện tại và chuyển nó sang `ShippingPricingFacts`. Đây là một **adapter có trách nhiệm rõ**, không phải một presenter đi xuyên qua graph.

Trong code thật, có thể lấy projection trực tiếp từ SQL hoặc một read model:

~~~typescript
type ShippingQuoteRow = Readonly<{
  zoneCode: string;
  requestedService: string;
  membershipTier: string;
}>;

// Adapter phải validate/map từng field trước khi trả
// ShippingPricingFacts cho domain policy.
~~~

Nếu làm SQL query hoặc đọc event, cần xác minh schema version, quyền truy cập, tính nhất quán và dữ liệu có thể null. Không cast bừa `ShippingQuoteRow as ShippingPricingFacts` chỉ để TypeScript xanh.

### 8.2. Bản đồ phụ thuộc sau refactoring

~~~mermaid
flowchart TD
    P["CheckoutPresenter"] --> Q["ShippingQuoteReader<br/>quoteForCart(request)"]
    Q --> A["QuoteAccessPolicy"]
    Q --> R["CartQuoteFactsReader<br/>projection / adapter"]
    R --> S["Cart + Customer + Address schema"]
    Q --> D["ShippingPricingPolicy<br/>feeVnd(facts)"]
    D --> F["ShippingPricingFacts<br/>zone / service / tier"]
    Q --> V["ShippingQuoteView"]
    V --> P
~~~

**Chỉ adapter đọc facts mới cần biết cấu trúc lưu trữ**. Presenter biết một interface trực tiếp và kết quả trình bày; pricing policy biết những facts có ý nghĩa với chính nó.

## 9. Interface là lời hứa, không chỉ là nhóm method

Một interface tốt phải làm rõ ít nhất các khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ `ShippingQuoteReader` |
| --- | --- | --- |
| **Mục đích** | Consumer muốn hỏi/làm gì? | Lấy phí giao dự kiến của cart |
| **Đầu vào** | Cần thông tin nào? | Cart ID và actor đã xác thực |
| **Đầu ra** | Consumer cần biết gì? | Fee, currency, service level, estimated |
| **Quyền** | Ai được phép gọi? | Actor có quyền xem cart |
| **Side effect** | Có thay đổi nghiệp vụ không? | Không được tự tạo shipment hoặc reserve |
| **Thời điểm** | Dữ liệu có thể lỗi thời không? | Có, chỉ là preview |
| **Lỗi** | Không tìm thấy/không có quyền ra sao? | Hợp đồng có mã lỗi phù hợp |
| **Version** | Khi schema ngoài đổi, contract có giữ? | Reader chuyển schema thành facts |
| **Hiệu năng** | Gọi có kích hoạt I/O bất ngờ? | Được mô tả là query bất đồng bộ |
| **Kiểm thử** | Điều gì phải ổn định? | Giá, quyền truy cập, no mutation |

Chỉ thêm `getShippingFee()` mà không xác định **ai chốt giá, lúc nào, có đổi sau preview không** có thể để lại một interface bề ngoài đơn giản nhưng mơ hồ.

### 9.1. Query và command cần hợp đồng khác nhau

`quoteForCart` là truy vấn; `placeOrder` là lệnh. Người dùng có thể xem báo giá nhiều lần nhưng đơn chỉ được tạo khi xác nhận. Không nên để một query lấy phí vô tình ghi `cart.reservedInventory` hoặc gọi payment gateway.

Nếu checkout dùng phí từ lần preview trước, chính sách có thể đã thay. Command tạo đơn cần xác minh lại điều kiện, currency, thời điểm và ghi **snapshot giá đã chốt** theo contract, có bảo vệ concurrency/idempotency. Nguyên tắc biết ít về cộng tác viên không thay thế quy tắc giao dịch.

### 9.2. Tránh interface trả object quá rộng

~~~typescript
interface EverythingReader {
  getEntireCartGraph(cartId: string): Promise<CartBefore>;
}
~~~

Interface này có tên mới nhưng vẫn trao cho presenter toàn bộ graph. Nếu caller tiếp tục đọc `customer.profile.defaultAddress...`, coupling không giảm đáng kể. Cần hỏi **consumer thực sự dùng bao nhiêu field và vì sao**, rồi tạo projection phù hợp.

### 9.3. Tránh interface chia vụn vô nghĩa

~~~typescript
interface CheckoutLookup {
  getCustomer(cartId: string): Promise<Customer>;
  getProfile(customerId: string): Promise<Profile>;
  getAddress(profileId: string): Promise<Address>;
  getZone(addressId: string): Promise<Zone>;
}
~~~

Presenter giờ gọi bốn method thay vì bốn field. Nó vẫn phải biết đường đi qua các collaborator và có thể tạo nhiều round-trip I/O. Đây là **message chain bị chuyển thành chuỗi request**, không phải cải thiện rõ ràng. Một query phục vụ câu hỏi checkout thường hữu ích hơn.

## 10. Hide Delegate: che một đường đi khi có ranh giới đáng giữ

**Hide Delegate** có thể đưa việc điều hướng một collaborator vào nơi phù hợp:

~~~typescript
// Trước: caller phải biết cặp địa chỉ và khu vực.
const zone = cart.customer.profile.defaultAddress.geography.zone.code;

// Sau: một boundary chuyên trách trả đúng thông tin.
const zone = await deliveryFactsReader.zoneForCart(cart.id);
~~~

Đoạn sau giảm tri thức của caller về cấu trúc, nhưng cần hỏi thêm:

- `deliveryFactsReader` có thực sự là owner của mapping và validation không?
- Caller có cần đúng `zone`, hay thực ra chỉ cần **phí giao dự kiến**?
- Việc lấy zone có cần kiểm tra actor/tenant không?
- Method mới có làm tăng số round-trip hoặc khiến N+1 query không?
- Khi schema đổi, có đúng một boundary cần sửa không?

Nếu presenter chỉ cần phí, `quoteForCart` thường phù hợp hơn `zoneForCart` vì nó bám sát **ý định consumer**. Ngược lại, một policy thật sự cần `zone` thì một facts reader hẹp là hợp lý.

### 10.1. Hide Delegate khác tạo Middle Man

~~~typescript
class CartFacade {
  constructor(private readonly cart: CartBefore) {}

  getCustomer() {
    return this.cart.customer;
  }

  getFulfillment() {
    return this.cart.fulfillment;
  }
}
~~~

Sau đó caller vẫn làm:

~~~typescript
const zone = facade.getCustomer()
  .profile.defaultAddress.geography.zone.code;
~~~

`CartFacade` chỉ tạo một tầng chuyển tiếp, không che phần cấu trúc mà caller thực sự bị phụ thuộc. Đây có thể là **Middle Man** không đem lại giá trị.

Một facade có thể hữu ích nếu bảo vệ **public API ổn định**, điều phối quyền truy cập hoặc thu gọn một workflow có nghĩa. Đừng chỉ thêm facade để giảm số lần import.

## 11. Move Method: chuyển hành vi về đúng nơi có trách nhiệm

Nếu `CheckoutPresenterBefore.shippingFeeVnd` tự tính chính sách phí bằng ba field của cart, **Move Method** là ứng viên. Nhưng câu hỏi “chuyển vào đâu?” mới quan trọng.

### 11.1. Không mặc định đưa hết vào Cart

Một phương án hấp tấp:

~~~typescript
cart.calculateShippingFeeVnd();
~~~

Nó có thể đúng **nếu Cart sở hữu và có đủ thông tin cho quy tắc phí**. Nhưng trong nhiều hệ thống, phí phụ thuộc vào bảng giá theo thời gian, vùng, carrier, tenant, thành viên, currency và khuyến mãi bên ngoài. Nếu nhồi tất cả vào `Cart`, nó có nguy cơ thành **Large Class/God Object** hoặc phải tự gọi nhiều service.

### 11.2. Chuyển tới policy chuyên trách

~~~typescript
const feeVnd = pricingPolicy.feeVnd(facts);
~~~

`ShippingPricingPolicy` sở hữu công thức; `CartQuoteFactsReader` sở hữu cách tạo facts từ dữ liệu; `CheckoutPresenter` sở hữu cách hiển thị. Đây là một câu trả lời phù hợp với **ba lý do thay đổi khác nhau**.

### 11.3. Khi phương thức thuộc Value Object

Nếu class `Money` có lượng tiền và currency, các thao tác như `add` hoặc `isZero` có thể thuộc Value Object khi bảo vệ quy tắc tiền tệ. Không cần `Money` tự gọi pricing provider.

Nguyên tắc chọn chỗ đặt hành vi:

> Hành vi nên ở nơi có thông tin, quyền và **lý do thay đổi** phù hợp; không chỉ ở nơi đang chứa nhiều field mà nó đọc.

## 12. Tell, Don't Ask: liên hệ nhưng không phủ định truy vấn

**Tell, Don't Ask** nhắc rằng một caller không nên liên tục đọc trạng thái rồi tự thay một object khác khi đối tượng đó nên bảo vệ hành vi.

Thiết kế đáng nghi:

~~~typescript
if (
  order.payment.capture.state === "CAPTURED" &&
  order.fulfillment.shipment.state === "NOT_DISPATCHED"
) {
  order.status = "CANCEL_REQUESTED";
}
~~~

Nếu đó là quyết định hủy đơn, một operation như `requestCancellation()` hoặc domain policy có input rõ sẽ phù hợp hơn: quy tắc sống một nơi và caller không được tự gán trạng thái.

Tuy nhiên, **Tell, Don't Ask không cấm mọi query**. Dashboard cần lấy dữ liệu để vẽ biểu đồ; API trả DTO; một phép tính thuần có thể nhận record bất biến. Mục tiêu là **không để nhiều consumer tự tái tạo cùng bất biến hoặc thay đổi state qua cấu trúc sâu**.

### 12.1. Method có tên nhưng vẫn quá rộng

~~~typescript
order.doEverythingForCheckout();
~~~

Tên phương thức không bộc lộ ý định và có thể che giấu payment, inventory, shipping, email, persistence. Một interface ngắn không đồng nghĩa thiết kế tốt nếu **quyền và side effect mơ hồ**.

### 12.2. Operation nên thể hiện kết quả và lỗi

Ví dụ: `order.requestCancellation()` nên nêu điều kiện, trạng thái sau và lỗi khi đơn không hủy được. Nếu nó cần gọi gateway, phải thể hiện dependency và xử lý transaction phù hợp; tránh giấu I/O trong một getter hoặc method tưởng như thuần.

## 13. Message Chains và Inappropriate Intimacy không hoàn toàn giống nhau

Một Message Chain là **hình dạng tương tác qua nhiều đối tượng trung gian**. Inappropriate Intimacy là **phụ thuộc quá sâu vào chi tiết hoặc quy tắc nội bộ của nhau**. Chúng có thể xuất hiện cùng lúc:

~~~typescript
const refundable =
  order.payment.capture.refundPolicy.isEligible;
~~~

Nhưng cũng có trường hợp:

~~~typescript
order.payment.capture.status = "REFUNDED";
~~~

Chỉ một chuỗi vừa phải cũng có thể mang rủi ro quyền ghi. Ngược lại:

~~~typescript
const name = apiResponse.customer.profile.displayName;
~~~

có thể là thao tác hợp lệ với DTO công khai theo contract.

| Hiện tượng | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| **Message Chains** | Caller đi qua nhiều cấp object | Có cần biết đường đi không? |
| **Inappropriate Intimacy** | Caller đọc/sửa chi tiết và quy tắc nội bộ | Ai sở hữu bất biến/hành vi? |
| **Feature Envy** | Method liên tục dùng dữ liệu của đối tượng khác | Nên chuyển method tới đâu? |
| **Data Class** | Object chủ yếu có data/getter/setter, hành vi ở ngoài | Có quy tắc nên tập trung không? |
| **Middle Man** | Object chỉ forward lời gọi mà không bảo vệ contract | Tầng trung gian có giá trị gì? |
| **Global Data** | Object/context dùng chung bị đọc/ghi ở mọi nơi | Scope, ownership và quyền truy cập có đúng? |

Không phải cứ thấy `a.b.c` là phải gắn tất cả các nhãn trên. Một chẩn đoán có ích nêu **cơ chế gây thay đổi lan rộng hoặc sai bất biến**.

## 14. API fluent, builder và DSL: ngoại lệ hợp lệ

Một chain có thể chính là interface được thiết kế công khai:

~~~typescript
const normalized = "  Hello World  "
  .trim()
  .toLowerCase()
  .replaceAll(" ", "-");
~~~

Hoặc:

~~~typescript
const statement = queryBuilder
  .select("id", "status")
  .from("orders")
  .where("status", "=", "PLACED")
  .orderBy("createdAt");
~~~

Nếu các method trả về builder có hợp đồng rõ, caller không phải hiểu nhiều đối tượng domain lồng nhau. Đây thường là **fluent API** để thể hiện một tác vụ.

### 14.1. Fluent API cũng có thể bị lạm dụng

~~~typescript
paymentBuilder
  .withOrder(order)
  .withCustomer(customer)
  .withDb(db)
  .withAdminToken(secret)
  .executeRefund();
~~~

Chain ngắn hay mượt không chứng minh least privilege hoặc ranh giới an toàn. Cần xem các dependency, side effect, quyền và bảo mật. Một builder nhận cả database và secret có thể trao năng lực dư.

### 14.2. Optional chaining không tự chữa Message Chains

~~~typescript
const zone =
  cart?.customer?.profile?.defaultAddress?.geography?.zone?.code
  ?? "INNER";
~~~

`?.` giúp tránh một số lỗi khi giá trị null/undefined, nhưng **không giảm tri thức về cấu trúc**. Việc fallback mặc định sang `INNER` còn có thể định giá sai nếu địa chỉ thiếu. Trong nghiệp vụ nhạy cảm, có thể phải trả lỗi hoặc trạng thái “chưa thể báo giá”, không tự đoán vùng.

### 14.3. Tìm hiểu data-oriented style

Một hàm thuần xử lý record bất biến theo schema công khai có thể đọc các trường cần thiết mà vẫn bảo trì tốt. Nguyên tắc biết ít là **quản lý ranh giới kiến thức**, không bắt mọi thao tác phải là `object.method()` hoặc cấm phương thức `function(data)`.

## 15. DTO, read model và adapter có thể được thiết kế để phơi dữ liệu

Bối cảnh rất quan trọng:

| Vùng code | Truy cập field có hợp lý? | Điều cần bảo vệ |
| --- | --- | --- |
| HTTP DTO | Có, khi field là public contract | Version, validation, quyền truy cập |
| CQRS read model | Có, để phục vụ màn hình/báo cáo | Projection, khả năng mở rộng, dữ liệu stale |
| Event payload | Có, vì consumer cần schema sự kiện | Event version, replay/historical semantics |
| Persistence mapper | Có, để chuyển cấu trúc database | Không rò ORM/SQL vào domain |
| Provider adapter | Có, để parse schema của bên ngoài | Validate dữ liệu, xử lý lỗi và tương thích |
| Domain entity | Cẩn trọng với field mutable và graph sâu | Bất biến, vòng đời, trách nhiệm |
| Immutable value object | Có thể, nếu field là contract giá trị | Không làm lộ mutability ngoài ý muốn |
| Fluent/DSL | Có thể, nếu chaining là interface | Hợp đồng method, side effect rõ |

### 15.1. Adapter nên biết schema đối tác, caller không cần biết

Một response từ hãng vận chuyển có thể là:

~~~json
{
  "meta": { "schemaVersion": 2 },
  "data": {
    "fee": {
      "amountMinor": 50000,
      "currency": "VND"
    }
  }
}
~~~

Một adapter có thể phải đọc `raw.data.fee.amountMinor`, xác minh schema version và chuyển sang `ShippingQuoteView`. Đó là trách nhiệm hợp lệ của nó. Nhưng nếu presenter, checkout command, notification và reporting đều trực tiếp đọc đường field ấy, schema nhà cung cấp đã **lan vượt qua boundary**.

### 15.2. Truy cập sâu không đồng nghĩa đã được validate

Một TypeScript type cast như `raw as ProviderQuoteResponse` không kiểm tra dữ liệu runtime. Trước khi dùng để tính tiền hoặc tạo đơn, adapter phải xác minh số tiền nguyên không âm, currency được hỗ trợ, mã lỗi, phiên bản và quyền sử dụng dữ liệu.

Không nên dựng chuỗi getter dài để né validation. Ranh giới có giá trị khi nó **thực sự hiểu và chuẩn hóa dữ liệu**.

## 16. Interface nhỏ giúp giới hạn quyền và dependency

Để chỉ render phí giao hàng, presenter cần `ShippingQuoteReader` chứ không cần:

~~~typescript
interface ApplicationEverythingContext {
  db: unknown;
  paymentGateway: unknown;
  shippingProvider: unknown;
  mailer: unknown;
  currentUserId: string;
  currentTenantId: string;
  quoteForCart(id: string): Promise<ShippingQuoteView>;
}
~~~

Một `EverythingContext` được đưa vào mọi component có thể tạo vấn đề:

- Consumer có quyền truy cập tài nguyên không cần thiết.
- Dependency thật không thể hiện rõ qua chữ ký.
- Giá trị request-scoped như `currentTenantId` có thể bị giữ ở singleton process-wide.
- Test phải tạo nhiều fake không liên quan.
- Một đổi cấu trúc context lan qua nhiều module.

Truyền một object lớn **không tự giảm coupling** so với các import global. Interface phù hợp phải có phạm vi, thời gian sống và quyền hạn rõ.

### 16.1. Constructor injection khác service locator

~~~typescript
class CheckoutPresenter {
  constructor(private readonly quotes: ShippingQuoteReader) {}
}
~~~

Ở đây collaborator được công khai tại constructor. Ngược lại:

~~~typescript
class CheckoutPresenterUsingLocator {
  async show(cartId: string): Promise<ShippingQuoteView> {
    const quotes = ServiceLocator.get<ShippingQuoteReader>(
      "shippingQuotes"
    );
    return quotes.quoteForCart({
      cartId,
      actorId: "actor-from-example"
    });
  }
}
~~~

Ví dụ locator có `ServiceLocator` giả định không được định nghĩa trong snippet và `actorId` là placeholder, **không phải code production**. Mục đích là cho thấy dependency bị tìm động trong method. Một DI container ở **composition root** có thể hợp lý; domain/presenter tự lấy service từ global registry lại làm “nguyên tắc biết ít” bị sai lệch vì mọi consumer biết container.

### 16.2. Một interface hẹp không bảo đảm authorization

Nếu caller lấy được `ShippingQuoteReader` nhưng tự đặt `actorId` của người khác, API vẫn có thể bị truy cập sai. Thẩm quyền phải đến từ boundary đã xác thực và adapter/query phải thực thi tenant scoping/authorization. Interface giúp giảm bề mặt năng lực, không thay thế cơ chế kiểm soát bảo mật.

## 17. Giữ đúng owner của thông tin: có lúc data, có lúc operation

Câu hỏi “nên gọi một method hay nhận data?” có thể quyết định bằng việc phân loại **ai sở hữu quyết định**.

### 17.1. Nếu consumer chỉ cần một quyết định domain

Ví dụ “đơn có thể chuyển sang `CANCEL_REQUESTED` không?” có thể thích hợp với `order.requestCancellation()` hoặc `CancellationPolicy.assess(facts)`. Caller không nên tự ghép điều kiện từ `order.payment.capture.state` và `shipment.state`.

### 17.2. Nếu consumer cần trình bày dữ liệu

Một `OrderSummaryDto` với `id`, `statusLabel` và `totalVnd` có thể hợp lý. Đưa hành vi `renderPdf` hoặc `sendEmail` vào entity chỉ vì nó có dữ liệu tương ứng có thể tạo Large Class.

### 17.3. Nếu consumer cần một thuật toán từ facts

`ShippingPricingPolicy.feeVnd(facts)` là giải pháp phù hợp: policy biết dữ liệu tối thiểu và tự ra quyết định. Bản thân `Cart` không nhất thiết phải biết giá provider hoặc chính sách giảm cho mọi thị trường.

### 17.4. Nếu consumer đang thực hiện I/O

`ShippingProviderAdapter.quote(...)` là port có hợp đồng rõ. Nó có thể gọi mạng, timeout và trả lỗi; không nên giả làm getter thuần. Khi ghép nhiều hệ thống, application use case điều phối theo transaction/idempotency cần thiết.

## 18. Kỹ thuật refactoring và điều kiện áp dụng

| Tín hiệu đã được xác minh | Ứng viên | Cần kiểm tra |
| --- | --- | --- |
| Caller đọc sâu để lấy một thông tin có nghĩa | **Hide Delegate**, projection/read model | Tầng mới có bảo vệ contract hay chỉ forward? |
| Method tự quyết theo state của object khác | **Move Method** hoặc domain policy | Hành vi thuộc bất biến của ai? |
| Một chuỗi dài che nhiều quyết định | **Extract Function**, **Decompose Conditional** | Không trộn side effect vào query |
| Object lộ field mutable | **Encapsulate Field**, immutable snapshot | Có operation thay đổi state đúng nghĩa? |
| Caller nhận cả graph chỉ để dùng vài field | **Introduce Parameter Object** với facts có cohesion | Có trở thành EverythingContext không? |
| Nhiều service phụ thuộc schema bên ngoài | Adapter/Anti-Corruption Layer | Version, validation, mapping lỗi |
| Một UI cần nhiều dữ liệu cho màn hình | Read projection/query use-case-specific | Không lạm dụng N+1 query hoặc overfetch |
| Lặp cùng business rule giữa caller | Policy chung có cùng ngữ nghĩa | Cùng rule và cùng version thật không? |
| Interface quá nhiều method không liên quan | Interface Segregation, tách port theo năng lực | Tránh tạo hàng chục interface không có giá trị |
| Method gọi lần lượt những object xa để ghi | Command/use case orchestration | Transaction, side effect order, idempotency |

**Không có một kỹ thuật áp cho mọi Message Chains.** Đôi khi cách tốt nhất là **giữ nguyên** khi chuỗi thuộc schema công khai đã có contract và khó khăn bảo trì không đáng kể.

## 19. Test presenter: không cần dựng đồ thị Cart sâu

Sau refactoring, test có thể dùng fake đúng interface:

~~~typescript
describe("CheckoutPresenter", () => {
  it("formats shipping quote without knowing cart internals", async () => {
    const reader: ShippingQuoteReader = {
      async quoteForCart(request) {
        expect(request).toEqual({
          cartId: "cart-1",
          actorId: "user-1"
        });
        return {
          cartId: "cart-1",
          feeVnd: 45_000,
          currency: "VND",
          serviceLevel: "EXPRESS",
          estimated: true
        };
      }
    };

    const presenter = new CheckoutPresenter(reader);

    await expect(presenter.shippingFeeLabel({
      cartId: "cart-1",
      actorId: "user-1"
    })).resolves.toBe(
      "Phí giao hàng dự kiến: 45.000 VND"
    );
  });
});
~~~

Test chỉ cần collaborator `ShippingQuoteReader` và kết quả quote. Không cần tạo `Customer.Profile.Address.Geography.Zone` hoặc giả lập các getter bên trong. Đây là một lợi ích **có thể nhìn thấy** của ranh giới interface: test bám vào **hành vi trình bày** chứ không bám vào cấu trúc lưu trữ.

**Giới hạn:** test presenter không chứng minh policy đã tính đúng, reader có quyền truy cập hợp lệ hoặc adapter xử lý schema mới. Những trách nhiệm đó cần test riêng.

## 20. Test pricing policy: ma trận theo facts, không theo graph

~~~typescript
describe("ShippingPricingPolicy", () => {
  const policy = new ShippingPricingPolicy();

  it.each([
    ["INNER", "STANDARD", "REGULAR", 20_000],
    ["INNER", "STANDARD", "GOLD", 15_000],
    ["INNER", "EXPRESS", "REGULAR", 50_000],
    ["INNER", "EXPRESS", "GOLD", 45_000],
    ["OUTER", "STANDARD", "REGULAR", 40_000],
    ["OUTER", "STANDARD", "GOLD", 35_000],
    ["OUTER", "EXPRESS", "REGULAR", 70_000],
    ["OUTER", "EXPRESS", "GOLD", 65_000]
  ] as const)(
    "%s %s %s => %i VND",
    (zone, serviceLevel, memberTier, expected) => {
      expect(policy.feeVnd({
        zone,
        serviceLevel,
        memberTier
      })).toBe(expected);
    }
  );
});
~~~

Cấu trúc test thể hiện **cùng một policy** nhận facts. Nếu sau này địa chỉ nằm ở một schema khác, test pricing không cần thay chỉ vì đường dẫn field đã đổi.

### 20.1. Giữ policy version của dữ liệu đã chốt

`ShippingPricingPolicy` ở đây mô tả **quy tắc hiện tại trong ví dụ**. Một đơn đã chốt phí giao từ tháng trước phải dùng **fee snapshot** hoặc policy version có hiệu lực lúc đó nếu cần đối soát. Không được lấy mọi đơn lịch sử rồi tính lại bằng policy hiện tại để “thống nhất interface”.

## 21. Test use case: quyền truy cập trước, mapping sau

~~~typescript
describe("CheckoutShippingQuoteService", () => {
  const pricing = new ShippingPricingPolicy();

  it("does not read facts for an unauthorized request", async () => {
    const readFactsForCart = jest.fn();
    const service = new CheckoutShippingQuoteService(
      {
        canReadQuote: jest.fn().mockResolvedValue(false)
      },
      { readFactsForCart },
      pricing
    );

    await expect(service.quoteForCart({
      cartId: "cart-private",
      actorId: "unknown"
    })).rejects.toThrow("Quote unavailable");

    expect(readFactsForCart).not.toHaveBeenCalled();
  });

  it("returns a quote for authorized normalized facts", async () => {
    const service = new CheckoutShippingQuoteService(
      { canReadQuote: async () => true },
      {
        readFactsForCart: async () => ({
          zone: "OUTER",
          serviceLevel: "EXPRESS",
          memberTier: "GOLD"
        })
      },
      pricing
    );

    await expect(service.quoteForCart({
      cartId: "cart-1",
      actorId: "user-1"
    })).resolves.toEqual({
      cartId: "cart-1",
      feeVnd: 65_000,
      currency: "VND",
      serviceLevel: "EXPRESS",
      estimated: true
    });
  });
});
~~~

Đây là test **hợp đồng cấp use case với fake dependency**. Nó chưa chứng minh một database thật luôn áp tenant scoping hoặc một actor không thể đoán ID của cart khác. Cần integration/security test, đặc biệt khi logic authorization và truy vấn dữ liệu nằm ở những hệ thống riêng.

### 21.1. Test điều gì sau khi schema nguồn thay đổi?

Giả sử schema cũ:

~~~text
customer.profile.defaultAddress.geography.zone.code
~~~

và schema mới:

~~~text
cart.delivery.destinationZoneId
~~~

Test contract của `CartQuoteFactsReader` nên kiểm tra cả mapping phù hợp với dữ liệu/phiên bản được hỗ trợ, nhưng `CheckoutPresenter` và `ShippingPricingPolicy` vẫn giữ nguyên input/output. Đó là cách chứng minh refactoring giảm phạm vi đổi khi nội bộ thay đổi.

### 21.2. Consumer contract test và snapshot UI

Nếu `ShippingQuoteView` được trả qua public API, các field `feeVnd`, `currency`, `serviceLevel` và `estimated` có thể là contract đã phát hành. Cần kiểm tra versioning, null/unknown case và cách hiển thị. Không thay public JSON chỉ vì đã đổi class nội bộ, trừ khi có kế hoạch migration rõ.

## 22. Một ví dụ phản chứng: sửa quá tay thành nhiều round-trip

Trước:

~~~typescript
const zone =
  cart.customer.profile.defaultAddress.geography.zone.code;
~~~

Một người muốn áp Law of Demeter bằng cách đổi thành:

~~~typescript
const customer = await customerService.getCustomer(cart.customerId);
const profile = await profileService.getProfile(customer.id);
const address = await addressService.getDefaultAddress(profile.id);
const zone = await geographyService.getZone(address.zoneId);
~~~

Code không còn chain field dài trong một dòng, nhưng:

- Presenter vẫn biết bốn bước điều hướng.
- Mỗi bước có thể gọi mạng/DB, tăng latency và rủi ro lỗi.
- Có thể tạo **N+1 queries** nếu gọi cho từng cart trong danh sách.
- Quyền truy cập qua mỗi boundary phải được xác minh; một service có thể phơi dữ liệu nhiều hơn cần thiết.
- Nếu dữ liệu thay đổi giữa các lần đọc, kết quả có thể không nhất quán.

Đây không phải một cải thiện theo nguyên tắc biết ít, chỉ là **chuyển phụ thuộc cấu trúc thành phụ thuộc quy trình gọi dịch vụ**.

### 22.1. Một query theo ý định consumer có thể tốt hơn

~~~typescript
const quote = await shippingQuotes.quoteForCart({
  cartId: "cart-1",
  actorId: "user-1"
});
~~~

Implementation có thể tối ưu query, batching hoặc projection theo thực tế. Presenter không bị buộc vào cách dữ liệu được tập hợp.

### 22.2. Không hứa query mới luôn nhanh hơn

Một interface hẹp dễ hiểu nhưng implementation tệ có thể vẫn gọi nhiều dịch vụ hoặc tải cả graph ở bên dưới. Cần đo query count, latency, cache hit, overfetch và error rate theo use case. **Giảm coupling về mặt cấu trúc** và **cải thiện hiệu năng runtime** là hai tiêu chí riêng.

## 23. Tránh tạo interface che giấu trạng thái không nhất quán

Một query báo giá giao hàng cần facts về địa chỉ, membership và lựa chọn dịch vụ. Các facts có thể thay trong khi đang được đọc.

Ví dụ một luồng:

~~~text
T0: Người dùng chọn địa chỉ khu INNER.
T1: Reader tải zone = INNER.
T2: Người dùng đổi địa chỉ sang OUTER.
T3: Reader tải serviceLevel = EXPRESS.
T4: Quote trả phí dựa trên zone INNER và serviceLevel EXPRESS.
~~~

Kết quả có thể là một **snapshot không đại diện trạng thái nhất quán** của cart nếu hợp đồng yêu cầu ảnh chụp tại một thời điểm. Tách interface không tự giải quyết TOCTOU hoặc race.

Tùy nghiệp vụ, cần:

- Đọc facts từ một snapshot có version phù hợp.
- Kèm `cartVersion`/`quoteVersion` trong kết quả khi cần.
- Tính lại và chốt phí trong command checkout.
- Dùng optimistic concurrency hoặc transaction để kiểm tra bản ghi chưa đổi.
- Giữ quote snapshot có thời hạn nếu sản phẩm cam kết báo giá.
- Có policy rõ khi nguồn địa chỉ/membership không sẵn sàng.

**Law of Demeter giúp giảm tri thức**, không thay thế tính nhất quán của dữ liệu.

## 24. Interface không nên để lộ dependency nội bộ của provider

Một hợp đồng UI không nên là:

~~~typescript
type LeakyQuote = Readonly<{
  rateApiResponse: {
    data: {
      prices: {
        baseMinor: number;
        surchargeMinor: number;
      };
    };
  };
}>;
~~~

Caller buộc phải biết cách nhà cung cấp chia tiền thành base và surcharge, và tự tính tổng. Nếu đối tác thay format, UI, API và báo cáo đều bị ảnh hưởng.

Một kết quả đã được chuẩn hóa:

~~~typescript
type ShippingQuoteView = Readonly<{
  cartId: string;
  feeVnd: number;
  currency: "VND";
  serviceLevel: ServiceLevel;
  estimated: true;
}>;
~~~

Nó giảm bề mặt phải biết cho consumer. **Không có nghĩa adapter được quyền bịa hoặc bỏ qua chi tiết cần thiết.** Nếu UI cần hiển thị thuế/phụ phí theo yêu cầu pháp lý, contract phải biểu diễn các mục đó rõ ràng. Không giấu thông tin có nghĩa chỉ để interface nhỏ.

### 24.1. Interface tốt không nhất thiết nhỏ nhất về số field

Một `QuoteBreakdown` có thể cần `baseFee`, `surcharge`, `discount` và `tax` nếu sản phẩm bắt buộc minh bạch từng khoản. Dùng **tiêu chí consumer thực sự cần và bất biến nghiệp vụ**, không tối thiểu hóa số field tuyệt đối.

## 25. Refactoring từng bước, không đổi toàn bộ đồ thị ngay

### Bước 1 — Chọn một tình huống thay đổi thực tế

Ví dụ ticket:

> “Đội địa chỉ chuyển zone của địa chỉ giao hàng từ `customer.profile.defaultAddress.geography.zone.code` sang read model cart. Phí giao hàng và UI của khách phải giữ đúng; không tăng số lần gọi provider.”

Đây là mục tiêu cụ thể để đánh giá cải thiện.

### Bước 2 — Tìm tất cả caller của đường đi sâu

Tìm nơi đọc `defaultAddress`, `geography.zone`, `membership.tier`, `serviceLevel`, các helper tính phí và API route. Đọc consumer trong phạm vi được hỗ trợ, kể cả job, event hoặc plugin nếu có.

**Không xem tìm kiếm text là bằng chứng đầy đủ** khi dùng reflection, mapping động, serialized JSON hoặc client ngoài repository.

### Bước 3 — Phân loại mỗi truy cập

- Có phải adapter đang chuyển schema? **Có thể giữ**.
- Có phải UI đang hiển thị field DTO theo hợp đồng? **Có thể giữ**.
- Có phải một service đang tự quyết định pricing từ graph? **Ứng viên chuyển trách nhiệm**.
- Có phải một caller đang sửa nested mutable state? **Ưu tiên vì bất biến và quyền ghi**.
- Có phải một chain fluent có chủ đích? **Không tự sửa**.

### Bước 4 — Ghi hành vi hiện có bằng test

Bảo vệ các kết quả báo giá theo zone/service/tier, lỗi khi không có quyền, format VND và trường hợp dữ liệu thiếu. Nếu hiện tại có bug, ghi rõ acceptance criteria sửa bug, không gọi mọi thay đổi là refactoring bảo toàn hành vi.

### Bước 5 — Đặt một contract hẹp ở đúng boundary

Giới thiệu `ShippingPricingFacts`, `ShippingQuoteView` và `ShippingQuoteReader` khi phù hợp. Đừng lập tức tạo `CartEverythingService` hay `EverythingContext`.

### Bước 6 — Tách chính sách khỏi đường đi dữ liệu

Di chuyển công thức pricing về `ShippingPricingPolicy` hoặc một hàm domain thuần. Mapper/reader chuyển model cũ thành facts, rồi test policy độc lập với schema.

### Bước 7 — Chuyển một caller có test

Cho checkout presenter dùng `quoteForCart`. Giữ API/DTO public nếu cần. Sau khi chuyển, kiểm tra presenter không còn đọc trực tiếp graph để tính phí.

### Bước 8 — Xác minh side effect, quyền và hiệu năng

Query không tự tạo vận đơn hoặc ghi trạng thái. Authorization được thực thi ở boundary; không lộ thông tin cart khác. Kiểm tra số query, latency và consistency của dữ liệu tổng hợp.

### Bước 9 — Chuyển những caller còn lại theo trách nhiệm

Nếu báo cáo lịch sử cần snapshot phí đã chốt, nó **không** nên gọi query pricing hiện tại chỉ để “dùng chung policy”. Cần phân biệt policy theo version và nghĩa của read model.

### Bước 10 — Loại bỏ API/field nội bộ thừa có kiểm soát

Khi các consumer đã chuyển, thu hẹp getter/setter hoặc entry point cũ nếu không còn trách nhiệm. Với public API, schema version hoặc dữ liệu archive, cần kế hoạch deprecation/migration trước khi xóa.

## 26. Bằng chứng từ lịch sử thay đổi và chỉ số

Một bảng PR giả định:

| Ticket | Trước refactoring | Sau refactoring mong muốn |
| --- | --- | --- |
| Đổi cấu trúc địa chỉ | Presenter, checkout service, notification và mapper cùng sửa | Chủ yếu adapter/reader mapping |
| Tăng giá EXPRESS | Presenter và hai worker phải sửa cùng công thức | Pricing policy và test chính sách |
| Đổi cách hiển thị VND | Pricing helper cũng bị sửa | Presenter/formatter |
| Thêm zone OUTER | Nhiều nơi tự tính phí | Policy + adapter nếu thay schema |
| Bổ sung permission xem quote | Từng caller tự kiểm tra | Access policy/query boundary rõ |
| Đối soát phí đơn lịch sử | Dùng policy hiện tại gây chênh lệch | Dùng snapshot/version lịch sử đúng |

Dữ liệu thực tế có thể phức tạp hơn; mục đích là hỏi **một thay đổi vốn thuộc trách nhiệm nào, và vì sao những nơi không liên quan phải sửa?**

### 26.1. Các số đo hỗ trợ chẩn đoán

| Số đo/tín hiệu | Điều có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số chuỗi truy cập sâu | Có nhiều nơi biết cấu trúc graph | DTO/fluent API có thể hợp lệ |
| Fan-out của presenter | Presenter biết nhiều dependency | Một màn hình phức tạp có thể cần nhiều query độc lập |
| Số lần đổi model làm hỏng test UI | Coupling vào schema có thể cao | Public contract change hợp lệ cũng làm test đổi |
| Số fixture dựng graph | Test phải biết nhiều chi tiết | Test integration có thể cần dữ liệu thật |
| Change coupling giữa UI và persistence | Ranh giới có thể rò | Cần phân biệt sửa cùng contract có chủ đích |
| Số field “exposed but unused” | Interface có thể rộng hơn nhu cầu | Có thể phục vụ consumer khác hợp lệ |
| N+1/latency | Ranh giới query có thể quá vụn | Interface ít method không tự nhanh |
| Số lỗi quyền truy cập | Có thể thiếu auth/tenant isolation | Không quy mọi lỗi cho Message Chains |
| Số rule phí bị sao chép | Duplicate Code, thay đổi lệch nhau | Có thể là policy version khác nhau |
| Tỷ lệ rollback lỗi sau schema migration | Consumer biết chi tiết nội bộ quá rộng | Cần phân tích chính xác nguyên nhân |

Không có ngưỡng phổ quát “ba dấu chấm = smell”. Chỉ số chỉ giúp **chọn ứng viên xem xét**, không xác định nguyên nhân và giải pháp thay cho người đọc code.

## 27. Khi nào không nên refactor Message Chains?

Có những trường hợp giữ nguyên hợp lý:

1. **DTO công khai có schema rõ:** caller chủ đích đọc field; không có quy tắc domain bị rải.
2. **Fluent builder/DSL:** chain là interface có chủ ý, mỗi method không làm lộ graph domain.
3. **Immutable value object đơn giản:** đọc các thành phần của giá trị không phá bất biến.
4. **Mapper/adaptor chuyên trách:** code được giao chuyển đổi từ schema bên ngoài sang domain.
5. **Một lần truy cập ngắn, ít thay đổi:** thêm tầng abstraction không làm trách nhiệm rõ hơn.
6. **Performance-critical projection:** dữ liệu được truy xuất theo schema đã được cam kết, mapping thêm có thể tốn phí mà không cải thiện ranh giới.
7. **Hợp đồng yêu cầu consumer biết thành phần:** báo cáo cần breakdown phí rõ, không thể giấu vào một con số.

Ngay cả trong các trường hợp này, vẫn phải kiểm tra quyền truy cập, null safety, versioning và dữ liệu có thể biến đổi. “Không phải smell” không đồng nghĩa “không có rủi ro nào”.

## 28. Những sai lầm khi áp dụng Principle of Least Knowledge

### Sai lầm 1 — Đếm dấu chấm và tạo getter cho tất cả

`getA().getB().getC()` chuyển thành `getC()` nhưng caller vẫn tự kiểm tra rule và sửa state. Đã giảm cú pháp, chưa chắc giảm phụ thuộc về ngữ nghĩa.

### Sai lầm 2 — Tạo một facade chuyển tiếp mọi method

Một `EverythingFacade` biết database, thanh toán, địa chỉ, vận chuyển và email có thể chỉ biến thành **Middle Man** hoặc **Large Class**. Đặt interface theo use case/năng lực thật.

### Sai lầm 3 — Chuyển mọi hành vi đọc dữ liệu vào entity

Giá giao theo carrier, tỷ giá và thời điểm có thể thuộc policy riêng, không phải Cart. Đừng tạo God Object để tránh một chain.

### Sai lầm 4 — Thay một truy cập sâu bằng nhiều remote call

Đi qua customer service, profile service, address service, geography service vẫn buộc caller biết cấu trúc và có thể tăng latency/N+1. Thiết kế query/port theo ý định consumer.

### Sai lầm 5 — Giấu authorization sau interface rồi bỏ test

Một `quoteForCart(cartId)` ngắn không chứng minh caller có quyền xem cart. Boundary auth và tenant scoping vẫn phải được kiểm chứng.

### Sai lầm 6 — Dùng optional chaining rồi mặc định giá trị nghiệp vụ

`zone ?? "INNER"` có thể tính phí quá thấp cho dữ liệu thiếu. Null handling phải theo policy, không phải giải pháp mặc định cho Message Chains.

### Sai lầm 7 — Trao toàn bộ context để chỉ dùng một khả năng

`AppContext` hoặc service locator mutable có thể làm phụ thuộc rộng hơn và khiến request này ảnh hưởng request kia. Inject collaborator hẹp hoặc truyền facts có vòng đời rõ.

### Sai lầm 8 — Dời rule sang getter có side effect

Getter `getCurrentQuote` tự tạo shipment hoặc reserve stock không còn là query vô hại. Tách quyết định đọc khỏi command ghi.

### Sai lầm 9 — Bỏ qua dữ liệu lịch sử và public contract

Đổi field trong persistence không cho phép xóa parser event v1 hoặc đổi response JSON đã cam kết. Dùng adapter/versioning khi cần.

### Sai lầm 10 — Chỉ test stub interface, không test mapper thực

Unit test presenter và policy có thể xanh dù adapter map nhầm `OUTER` thành `INNER`. Test contract/integration là cần thiết ở ranh giới dữ liệu.

### Sai lầm 11 — Coi cùng logic hiển thị và giá là một trách nhiệm

Đưa format VND vào pricing policy khiến đổi locale phải sửa domain. Giữ phân chia giữa quyết định phí và trình bày.

### Sai lầm 12 — Gộp chính sách khác phiên bản vì cùng facts

Hai rule phí v1/v2 dùng chung zone và tier chưa chắc có thể bỏ một phiên bản. Đơn đã chốt có thể cần snapshot hoặc policy cũ cho đối soát.

### Sai lầm 13 — Lạm dụng interface segregation thành quá nhiều loại vô nghĩa

Một hàm thuần nhỏ không nhất thiết cần abstract factory, interface, implementation và registry. Chọn mức abstraction đủ để bảo vệ ranh giới thực.

### Sai lầm 14 — Nghĩ có method tên tốt thì chắc chắn thiết kế tốt

`cart.doAllCheckoutWork()` có thể che giấu payment, inventory và email; cần nhìn **hợp đồng, side effect và quyền** chứ không chỉ tên.

## 29. Bài tập thực hành

### Bài A — Chuỗi DTO có phải vi phạm Law of Demeter?

~~~typescript
const city = response.customer.shippingAddress.city;
~~~

`response` là DTO của một API phiên bản ổn định, chỉ dùng để hiển thị.

**Gợi ý:** Chưa có bằng chứng smell. Đây có thể là schema công khai đã cam kết. Cần kiểm tra khả năng null, version và việc consumer có tự ra quyết định domain từ field hay không.

### Bài B — Presenter tự tính phí từ graph

~~~typescript
const zone = cart.customer.profile.address.zone.code;
const tier = cart.customer.membership.tier;
const fee = computeFee(zone, tier);
~~~

Nhiều presenter và worker sao chép quy tắc giống nhau.

**Gợi ý:** Tín hiệu Message Chains + Duplicate Code. Chọn policy phí chung theo nghĩa nghiệp vụ; presenter nên nhận quote/projection, không tự duyệt graph.

### Bài C — Hide Delegate có đủ chưa?

Team thay chuỗi dài bằng `cart.getShippingZone()` nhưng các caller vẫn dùng `if (zone === ... && tier === ...)` để quyết định phí.

**Gợi ý:** Đã giảm phụ thuộc vào cấu trúc lấy zone, nhưng quy tắc pricing còn phân tán. Cần xem nơi sở hữu policy; có thể hỏi trực tiếp `quoteForCart` hoặc dùng `ShippingPricingPolicy`.

### Bài D — Facade chuyển tiếp

`CartFacade.getCustomer()` trả nguyên `Customer`; caller tiếp tục `.profile.defaultAddress...`.

**Gợi ý:** Đây có thể là Middle Man vô giá trị; interface chưa giới hạn tri thức. Thiết kế lại theo thông tin/hành động caller thực sự cần.

### Bài E — Fluent API

`query.select(...).where(...).orderBy(...).limit(...)` tạo một câu query theo DSL công khai.

**Gợi ý:** Nhiều method chaining không đồng nghĩa Message Chains smell. Đánh giá contract, tính thuần/side effect và việc caller có phụ thuộc nội bộ của những object không liên quan không.

### Bài F — Dời fee vào Cart?

Phí phụ thuộc carrier, zone, tenant policy và thời điểm. Team đề nghị `cart.calculateShippingFee()` để “nói chuyện với Cart”.

**Gợi ý:** Không tự động đúng. Cart có thể không sở hữu policy/nguồn dữ liệu. Cân nhắc facts reader + pricing policy + quote service, tránh Large Class.

### Bài G — Đổi schema provider

Nhà vận chuyển đổi `result.data.price.amountMinor` thành `quote.fee.totalMinor`. Mười presenter và worker phải sửa.

**Gợi ý:** Schema provider đã rò khỏi adapter. Map sang domain quote ổn định tại boundary; test cả version provider được hỗ trợ.

### Bài H — Query vs command

`getDeliveryQuote(cartId)` tự gọi `reserveStock` và giảm tồn kho.

**Gợi ý:** Query che side effect. Tách preview/read với command checkout/reservation, làm rõ retry/idempotency và thời điểm quyết định.

### Bài I — Null fallback

`cart?.customer?.address?.zone ?? "INNER"`. Khách chưa chọn địa chỉ nhưng hệ thống báo phí INNER.

**Gợi ý:** Optional chaining không giải quyết hợp đồng thiếu dữ liệu. Có thể phải trả trạng thái “chưa thể báo giá” thay vì tự gán một vùng có giá thấp.

### Bài J — Thêm field vào DTO

UI cần hiển thị breakdown phí gồm base, surcharge và discount. Nhóm lo interface quote có quá nhiều field nên chỉ trả total.

**Gợi ý:** Mục tiêu là **đúng nhu cầu consumer** chứ không phải ít field nhất. Nếu breakdown có nghĩa nghiệp vụ, thiết kế result hẹp nhưng đủ các khoản với contract rõ.

### Bài K — Authorization bị bỏ qua

Presenter gọi `quoteForCart({ cartId, actorId })`, nhưng actorId lấy trực tiếp từ body HTTP và reader không kiểm tra tenant.

**Gợi ý:** Interface hẹp chưa bảo vệ quyền. Actor phải đến từ auth boundary; kiểm soát quyền/tenant ở data access và test truy cập chéo.

### Bài L — Dữ liệu giá lịch sử

Worker đối soát dùng `ShippingPricingPolicy` mới để tính lại phí của đơn đã chốt với chính sách cũ.

**Gợi ý:** Sai mục đích của policy hiện tại. Cần đọc fee snapshot hoặc policy version lịch sử, không gộp mọi truy vấn vào “một interface dùng chung” nếu nghĩa khác nhau.

### Bài M — Một thay đổi làm vỡ nhiều test

Đổi `defaultAddress.geography.zone.code` sang `selectedDestination.zoneId` khiến test presenter, pricing, email và adapter đồng loạt lỗi.

**Gợi ý:** Điều tra vì sao các thành phần không sở hữu schema phải dựng graph đó. Chuyển mapping về adapter, test policy bằng facts, test presenter bằng quote view.

### Bài N — Bắt buộc dùng một pattern?

Một màn hình nhỏ chỉ cần hiển thị `cart.totalVnd`, không có tác dụng phụ và contract ổn định. Team muốn tạo `CartTotalProviderFactory` vì nguyên tắc biết ít.

**Gợi ý:** Không cần. Một field public có contract rõ hoặc hàm thuần nhỏ có thể là giải pháp đơn giản nhất. Chỉ thêm abstraction khi có rủi ro thực hoặc nhu cầu thay đổi.

## 30. Checklist phân tích interface và Message Chains

- [ ] Tôi xác định **consumer đang cần câu trả lời/hành động nào** trước khi thiết kế method.
- [ ] Tôi không kết luận smell chỉ từ số dấu chấm, getter hoặc độ dài một biểu thức.
- [ ] Tôi biết chain đang đọc DTO, immutable value, builder, adapter hay domain entity.
- [ ] Tôi phân biệt **đọc dữ liệu**, **quyết định nghiệp vụ** và **ghi mutable state**.
- [ ] Tôi đã lần theo caller, requirement, lỗi và lịch sử thay đổi thực tế.
- [ ] Tôi biết bên nào sở hữu schema, chính sách, quyền và vòng đời của dữ liệu.
- [ ] Caller không phải biết cấu trúc sâu chỉ để thực hiện một use case đơn giản.
- [ ] Interface được thiết kế theo **intention**, không chỉ chuyển tiếp các getter.
- [ ] Data/facts được truyền có **cohesion** và không thành `EverythingContext`.
- [ ] Những nơi thực sự cần map schema được cô lập tại adapter/reader.
- [ ] Policy độc lập với ORM/provider/DTO khi không cần chúng.
- [ ] Tôi không đưa pricing, email và payment vào một entity chỉ vì nó chứa dữ liệu.
- [ ] Query không âm thầm tạo side effect nghiệp vụ; command có hợp đồng ghi rõ.
- [ ] Quyền truy cập và tenant isolation được thực thi ở boundary phù hợp.
- [ ] Tôi kiểm tra null handling, stale state và thời điểm chốt dữ liệu.
- [ ] Tôi bảo vệ public API, event, dữ liệu lịch sử và policy version khi thay schema.
- [ ] Test presenter không cần dựng graph nội bộ; test policy dùng facts rõ.
- [ ] Test mapper/adapter kiểm chứng schema thật và trường hợp lỗi.
- [ ] Tôi kiểm tra hiệu năng, số round-trip và N+1 khi thay chuỗi field bằng service calls.
- [ ] Tôi tránh một facade chỉ chuyển tiếp hoặc hệ thống interface chia vụn vô nghĩa.
- [ ] Sau refactoring, thay đổi ở một nơi **ít kéo theo sửa nơi không cùng trách nhiệm hơn**.

## 31. Kết luận

**Nguyên tắc biết ít về cộng tác viên là một nguyên tắc thiết kế interface theo ranh giới trách nhiệm, không phải quy tắc đếm dấu chấm.** Message Chains đáng điều tra khi một consumer phải biết những bước trung gian, cấu trúc con và quy tắc nội bộ mà nó không sở hữu. Một thay đổi schema khi ấy có thể kéo theo sửa UI, business logic, worker và test ở nhiều nơi không cần thiết.

Hãy bắt đầu từ **câu hỏi hoặc hành động thật của consumer**. Nếu presenter chỉ cần phí giao, cho nó một quote interface; nếu policy cần zone/tier/service, truyền facts có nghĩa; nếu adapter phải đọc JSON sâu, giữ tri thức đó trong adapter. Đồng thời kiểm tra quyền truy cập, trạng thái lỗi thời, side effect, dữ liệu lịch sử và hiệu năng, bởi interface ngắn không tự giải quyết các bài toán này.

Refactoring thành công khi **mỗi thành phần cần biết ít chi tiết không liên quan hơn, phụ thuộc được công khai và những thay đổi đúng trách nhiệm có phạm vi ảnh hưởng nhỏ hơn** — ngay cả khi ở một số nơi ta vẫn quyết định giữ một chuỗi lời gọi hoàn toàn hợp lệ.
