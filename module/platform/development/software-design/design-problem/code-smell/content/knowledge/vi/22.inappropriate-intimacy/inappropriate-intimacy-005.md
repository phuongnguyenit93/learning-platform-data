# Tách hành vi chung khi nhiều lớp thật sự chia sẻ cùng một trách nhiệm

Trong một hệ thống bán hàng, `CheckoutQuote` tính tổng tiền phải trả và `DeliveryPreview` hiển thị phí giao hàng. Ban đầu hai lớp làm việc riêng. Theo thời gian, `CheckoutQuote` bắt đầu đọc `deliveryPreview.zone`, còn `DeliveryPreview` lại duyệt `checkoutQuote.lines` để tính trọng lượng. Cả hai cùng chứa một bảng phí `LOCAL/REMOTE` và một điều kiện “hàng nặng trên 2.000 gram”. Khi đổi mức phí giao vùng xa, đội phát triển phải sửa cả hai lớp; một lần sửa sót khiến màn hình xem trước và số tiền chốt khác nhau.

Đây là ví dụ của **Inappropriate Intimacy** (*phụ thuộc quá sâu vào chi tiết nội bộ của nhau*) đi cùng một trách nhiệm bị phân tán. Một giải pháp phù hợp có thể là **tách phần tính phí thực sự chung thành một hàm hoặc chính sách có chủ sở hữu rõ**, rồi để mỗi lớp sử dụng kết quả mà không cần biết cấu trúc nội bộ của lớp kia. Nhưng **không phải mọi đoạn code giống nhau đều nên đưa vào chung một nơi**: nếu hai lớp có quy tắc độc lập, việc “chia sẻ” giả tạo sẽ tạo coupling mới.

Bài thuộc chương **Phụ thuộc chi tiết nội bộ** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, dùng ngữ cảnh, test và chỉ số để hiểu rủi ro về trách nhiệm và khả năng bảo trì, rồi chọn kỹ thuật refactoring thay vì sửa máy móc. Bài này tập trung vào quyết định **khi nào nhiều lớp thật sự chia sẻ một trách nhiệm và cách tách đúng phần chung** mà vẫn bảo vệ các ranh giới nghiệp vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **Inappropriate Intimacy** qua việc các lớp hiểu quá nhiều cấu trúc, trạng thái và quy trình nội bộ của nhau.
2. Phân biệt **cùng trách nhiệm** với **giống cú pháp hoặc tình cờ dùng cùng dữ liệu**; xác định nguồn chính sách, lý do thay đổi và người sở hữu.
3. Xác định đúng phạm vi để **Extract Function, Extract Class, Move Method, Hide Delegate** hoặc dùng một **domain policy/value object** chung.
4. Tách hành vi chung mà không tạo một **God Utility**, base class giả tạo hoặc coupling hai chiều mới.
5. Bảo vệ hợp đồng tính toán, giá trị biên, API, side effect, persistence và khả năng mở rộng hợp lệ bằng test.
6. Giải thích khi nào **giữ riêng**, **đưa về một entity** hoặc **tạo một cộng tác viên chung** là quyết định tốt hơn.

## 1. Inappropriate Intimacy là vấn đề về ranh giới, không phải số dòng

Hai lớp có thể cần cộng tác mà không có gì sai. Một `CheckoutService` gọi `InventoryPort.reserve()` và `OrderRepository.save()` là sự phối hợp có chủ đích. Vấn đề xuất hiện khi chúng **biết và thao tác những chi tiết đáng lẽ đối phương phải tự quản lý**, làm một thay đổi nội bộ có thể lan sang nhiều nơi.

Ví dụ đáng nghi:

~~~typescript
class LoyaltyAccount {
  public points = 500;
  public suspended = false;
}

class PromotionCheckout {
  apply(account: LoyaltyAccount, cost: number): void {
    if (!account.suspended && account.points >= cost) {
      account.points -= cost;
    }
  }
}
~~~

`PromotionCheckout` biết cụ thể hai field và tự quyết định cách trừ điểm. Nếu **đổi điểm** là bất biến của `LoyaltyAccount`, có thể nên gọi `account.redeemPoints(cost)`. Đây là trường hợp **chuyển một hành vi về đối tượng sở hữu**, chưa chắc cần tạo lớp chung thứ ba.

Một tình huống khác: `CheckoutQuote` và `DeliveryPreview` cùng **tính lại phí giao theo một biểu phí**. Nếu hai lớp phải luôn áp cùng một phiên bản biểu phí, phần tính phí có thể nên nằm ở **một chính sách dùng chung** mà cả hai phụ thuộc vào. Cần phân biệt hai dạng trước khi chọn kỹ thuật.

### 1.1. Những dấu hiệu có thể quan sát

| Dấu hiệu | Vì sao đáng điều tra? | Chưa đủ để kết luận điều gì? |
| --- | --- | --- |
| A đọc nhiều field/getter của B và B lại đọc dữ liệu của A | Hai lớp có thể biết quá sâu cấu trúc nhau | Có thể là hai adapter làm nhiệm vụ chuyển đổi dữ liệu hợp lệ |
| A trực tiếp sửa state của B | Có thể bỏ qua invariant của B | ORM/mapper có thể có đường hydrate chuyên biệt và kiểm soát |
| Cùng công thức nghiệp vụ ở nhiều class | Có nguy cơ không đồng bộ khi thay chính sách | Hai công thức giống nhau có thể thuộc hai chính sách khác nhau |
| Đổi private field của A buộc đổi B | Nội bộ A có thể bị lộ thành hợp đồng ngầm | Một thay đổi ở public contract được thiết kế rõ vẫn có thể cần cập nhật consumer |
| A gọi `b.getX().getY().getZ()` ở nhiều nơi | Phụ thuộc sâu vào object graph | Đường truy cập trong projection/serializer không tự là smell |
| Hai class cùng sở hữu nửa workflow và thường sửa đồng thời | Ranh giới trách nhiệm có thể đặt sai | Một orchestrator chủ ý phối hợp nhiều aggregate vẫn có thể đúng |
| Code review phải mở cả A và B để hiểu một phép tính nhỏ | Chi phí nhận thức tăng không tương xứng | Một giao dịch thật sự liên hai hệ thống tất nhiên cần đọc nhiều nơi |

Không có quy tắc “hai lớp biết nhau là sai”. Hãy tìm **mức độ biết chi tiết**, **ai có quyền thay đổi**, **nơi bảo vệ invariant** và **hợp đồng mà các lớp đang thực hiện**.

### 1.2. Coupling một chiều và hai chiều

~~~mermaid
flowchart LR
  subgraph BEFORE["Trước: phụ thuộc qua lại"]
    A["CheckoutQuote"] -->|"đọc zone/biểu phí"| B["DeliveryPreview"]
    B -->|"đọc lines/trọng lượng"| A
  end
  subgraph AFTER["Sau: dùng một chính sách có owner"]
    C["CheckoutQuote"] --> P["DeliveryTariff: quy tắc phí"]
    D["DeliveryPreview"] --> P
    C --> E["Cart: subtotal, weight"]
    D --> E
  end
~~~

Sơ đồ chỉ minh họa **hướng phụ thuộc mong muốn**; phải xem nội dung code và hành vi thật mới biết hai lớp có đang chia sẻ đúng một chính sách hay không. Đổi mũi tên trên sơ đồ mà giữ các public field mutable cho caller tùy ý sửa thì chưa chắc giải quyết vấn đề.

## 2. “Thật sự chia sẻ trách nhiệm” nghĩa là gì?

Hai đoạn code **thật sự cùng chịu một trách nhiệm** khi việc thay đổi một quy tắc hoặc hợp đồng **có lý do chung**, và các nơi sử dụng phải đồng bộ theo **cùng một nguồn sự thật**.

Để kết luận, cần xét ít nhất năm yếu tố:

1. **Nguồn quy tắc:** cả hai dựa trên cùng bảng phí, invariant, chuẩn định dạng hay hợp đồng nghiệp vụ được công nhận?
2. **Người sở hữu:** cùng một bộ phận/nhóm chịu trách nhiệm phê duyệt thay đổi, hay hai bộ phận có quyền đổi độc lập?
3. **Lý do thay đổi:** một yêu cầu thay đổi có buộc cả hai chỗ cập nhật giống nhau không?
4. **Thời điểm hiệu lực:** cùng version/snapshot chính sách hay một bên phải giữ số liệu lịch sử trong khi bên kia dùng giá hiện hành?
5. **Hành vi quan sát được:** có phải cả hai phải cho cùng kết quả trên cùng input theo một đặc tả không?

Nếu câu trả lời chủ yếu là **có**, có cơ sở để **tập trung phần quy tắc chung**. Nếu một hoặc nhiều câu trả lời là **không**, việc tạo abstraction dùng chung có thể làm hai module vốn độc lập bắt buộc thay đổi cùng nhau.

### 2.1. Bảng quyết định nhanh

| Tình huống | Có khả năng chung trách nhiệm? | Hướng xem xét |
| --- | --- | --- |
| Màn hình báo giá và checkout cùng tra biểu phí giao theo một policy version | Có, nếu cả hai dùng cùng nguồn phí | Trích quy tắc tính phí hoặc dùng snapshot chung |
| Hóa đơn lịch sử và báo giá hiện tại cùng dùng một con số phí | Chưa chắc | Kiểm tra version, thời điểm và hợp đồng chốt giá |
| Marketing và finance cùng dùng ngưỡng 500.000 VND | Chưa đủ | Giữ quy tắc riêng nếu owner và lý do đổi khác nhau |
| Hai mapper cùng convert timestamp theo một chuẩn giao thức | Có thể | Tách hàm conversion thuần, nhưng giữ DTO/schema riêng |
| Hai API handler cùng kiểm tra quyền truy cập đơn hàng | Có thể | Dùng policy/authorization boundary đáng tin cậy; không chỉ helper UI |
| Hai lớp đều gọi `logger.info()` | Không đủ | Dùng cùng công cụ không đồng nghĩa cùng nghiệp vụ |
| Hai class cùng sửa số dư của một account | Quy tắc số dư có một owner tự nhiên | Đưa chuyển trạng thái về account hoặc policy đúng chủ sở hữu |

### 2.2. “Trùng cú pháp” khác “trùng tri thức”

~~~typescript
function hasFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}

function requiresManagerApproval(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}
~~~

Hai hàm cùng biểu thức so sánh, nhưng **miễn phí giao hàng** có thể do nhóm bán hàng quyết định, còn **phê duyệt chi** do bộ phận tài chính quy định. Nếu tách thành `isLargeAmount()` rồi dùng ở cả hai nơi, khi marketing đổi ngưỡng lên 600.000 VND, điều kiện phê duyệt có thể thay theo ngoài ý muốn. Đây là **coupling do abstraction không đúng nguồn sở hữu**.

Một phép tính chỉ nên dùng chung nếu nó biểu diễn **cùng một tri thức**. Trong ví dụ, có thể dùng chung kiểu `MoneyVnd` hoặc helper kiểm tra số nguyên an toàn, nhưng **không buộc hai chính sách kinh doanh chia sẻ ngưỡng**.

## 3. Ví dụ trước refactoring: CheckoutQuote và DeliveryPreview biết quá nhiều về nhau

Giả sử ứng dụng có đúng hai vùng giao hàng, một biểu phí đang có hiệu lực và giỏ hàng gồm các dòng đã có giá và trọng lượng được xác thực:

| Vùng giao | Tổng trọng lượng tối đa 2.000 g | Tổng trọng lượng trên 2.000 g |
| --- | ---: | ---: |
| `LOCAL` | 0 VND | 30.000 VND |
| `REMOTE` | 50.000 VND | 80.000 VND |

Đây là **chính sách giả định để học**. Phí chỉ phụ thuộc **vùng giao và tổng gram của giỏ**; không có khoảng cách, bảo hiểm, miễn phí theo hạng, tenant hay tỷ lệ giá trị đơn. Nếu những chiều này tồn tại trong sản phẩm, cần thêm vào dữ liệu đầu vào và test của policy thực, không lấy nguyên biểu phí minh họa.

### 3.1. Các kiểu dữ liệu

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  unitWeightGrams: number;
}>;
~~~

Giả định mỗi `CartLine` đã được kiểm tra ở ranh giới nhập: `unitPriceVnd`, `quantity` và `unitWeightGrams` là số nguyên an toàn và không âm; số lượng cần theo hợp đồng thực tế (thường phải dương). Nếu bỏ validation ở biên, ví dụ không có nghĩa hệ thống tính tiền an toàn với dữ liệu tùy ý.

### 3.2. Hai lớp tương tác qua chi tiết nội bộ và chép cùng công thức

~~~typescript
class CheckoutQuote {
  constructor(public readonly lines: readonly CartLine[]) {}

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  totalWith(preview: DeliveryPreview): number {
    const grams = this.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );

    // CheckoutQuote biết chi tiết zone của DeliveryPreview
    // và sở hữu một bản sao của biểu phí.
    const shippingFeeVnd =
      preview.zone === "LOCAL"
        ? (grams > 2_000 ? 30_000 : 0)
        : (grams > 2_000 ? 80_000 : 50_000);

    return this.subtotalVnd() + shippingFeeVnd;
  }
}

class DeliveryPreview {
  constructor(public readonly zone: DeliveryZone) {}

  feeFor(cart: CheckoutQuote): number {
    // DeliveryPreview phụ thuộc vào cách CheckoutQuote lưu lines.
    const grams = cart.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );

    // Bản sao thứ hai của cùng biểu phí.
    if (this.zone === "LOCAL") {
      return grams > 2_000 ? 30_000 : 0;
    }
    return grams > 2_000 ? 80_000 : 50_000;
  }
}

const cart = new CheckoutQuote([
  { sku: "P-01", unitPriceVnd: 200_000,
    quantity: 1, unitWeightGrams: 2_100 }
]);
const preview = new DeliveryPreview("REMOTE");

const feeShown = preview.feeFor(cart);       // 80_000
const amountToPay = cart.totalWith(preview); // 280_000
~~~

Cả hai lớp đều đọc chi tiết của nhau và đều có biểu thức quyết định **phí vận chuyển**. Khi các lớp tiếp tục phát triển, một trong hai có thể đổi ngưỡng từ `> 2_000` thành `>= 2_000`, hoặc một nơi đổi phí REMOTE lên 90.000 VND còn nơi kia vẫn 80.000 VND.

Đặc biệt, **chữ ký `CheckoutQuote.totalWith(DeliveryPreview)` và `DeliveryPreview.feeFor(CheckoutQuote)` tạo vòng tham chiếu trực tiếp ở mức khái niệm**. Không phải mọi vòng tham chiếu là lỗi runtime, nhưng người đọc phải hiểu hai class mới chắc chắn một phép cộng tiền hoạt động ra sao.

### 3.3. Phân tích trách nhiệm trước khi tách

| Thành phần | Trách nhiệm có ý nghĩa | Phần đang biết hoặc sở hữu quá mức |
| --- | --- | --- |
| `CheckoutQuote` | Tính subtotal và tổng thanh toán từ giỏ cùng một khoản phí | Tự biết biểu phí chi tiết và thuộc tính `zone` của preview |
| `DeliveryPreview` | Hiển thị/ước tính phí giao cho lựa chọn giao hàng | Tự duyệt `CheckoutQuote.lines` và chép biểu phí |
| Quy tắc **giá giao hàng** | Ánh xạ vùng + trọng lượng sang phí theo version | Bị sao chép ở hai class, thiếu một owner |
| Dữ liệu `CartLine` | Số lượng, đơn giá, trọng lượng sản phẩm | Được public theo một representation khiến collaborator có thể phụ thuộc sâu |

**Giả thuyết refactoring:** tách **chỉ hành vi chọn mức phí** thành một chính sách dùng chung; cho Cart/Quote cung cấp **subtotal và trọng lượng** qua giao diện có ý nghĩa; để preview chỉ lo trình bày và checkout chỉ lo tổng tiền. Đây là thay đổi tập trung vào **chỗ giao nhau có cùng nguồn quy tắc**, không phải gộp hai lớp thành một.

## 4. Sau refactoring: tách chính sách phí chung, giữ trách nhiệm riêng

Thiết kế sau có ba tầng trách nhiệm nhỏ:

1. **Cart** biết cách tính subtotal và tổng trọng lượng từ các dòng hàng của chính nó.
2. **Hàm biểu phí dùng chung** biết phí theo `DeliveryZone` và `weightGrams`, không cần biết `CheckoutQuote` hay `DeliveryPreview`.
3. **CheckoutQuote** tính tổng thanh toán; **DeliveryPreview** biểu diễn thông tin xem trước. Cả hai dùng chung chính sách phí, không phụ thuộc vào chi tiết của nhau.

### 4.1. Một hàm chính sách thuần là đủ

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

type DeliveryFeeInput = Readonly<{
  zone: DeliveryZone;
  weightGrams: number;
}>;

function assertNever(value: never): never {
  throw new Error("Unsupported delivery zone: " + String(value));
}

function deliveryFeeVnd(input: DeliveryFeeInput): number {
  if (
    !Number.isSafeInteger(input.weightGrams) ||
    input.weightGrams < 0
  ) {
    throw new Error("Invalid parcel weight");
  }

  const heavy = input.weightGrams > 2_000;

  switch (input.zone) {
    case "LOCAL":
      return heavy ? 30_000 : 0;
    case "REMOTE":
      return heavy ? 80_000 : 50_000;
    default:
      return assertNever(input.zone);
  }
}
~~~

Hàm này không đọc database, không ghi vào class nào và không giữ `currentZone` dạng mutable singleton. Nó nhận toàn bộ dữ liệu quyết định phí, áp dụng **một policy version** rồi trả số tiền. Nếu bảng giá thay đổi, chỉ **một nguồn quy tắc** cần cập nhật cùng test.

`assertNever` giúp TypeScript phát hiện khi union `DeliveryZone` được mở rộng nhưng chưa có case tương ứng. Tuy nhiên, **giá trị JSON runtime vẫn cần validation**: ép `raw as DeliveryZone` không làm dữ liệu từ HTTP an toàn. Nếu ứng dụng hỗ trợ loại vùng khác, phải đưa vào contract và test rõ ràng.

### 4.2. Cart sở hữu việc tổng hợp dữ liệu của chính giỏ

~~~typescript
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  unitWeightGrams: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    this.lines = lines.map(line => ({ ...line }));
    for (const line of this.lines) {
      if (
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitWeightGrams) ||
        line.unitWeightGrams < 0
      ) {
        throw new Error("Invalid cart line");
      }
    }
  }

  subtotalVnd(): number {
    const amount = this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Cart subtotal exceeds safe integer range");
    }
    return amount;
  }

  weightGrams(): number {
    const weight = this.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );
    if (!Number.isSafeInteger(weight)) {
      throw new Error("Cart weight exceeds safe integer range");
    }
    return weight;
  }
}
~~~

`Cart` không biết biểu phí LOCAL/REMOTE. Nó chỉ chịu trách nhiệm **tính hai thuộc tính nội tại từ các dòng hàng của mình**. Hai lớp dùng Cart không cần duyệt `cart.lines` hoặc biết field nào lưu trọng lượng.

Ví dụ chấp nhận giỏ rỗng theo logic tổng bằng 0; nếu checkout thực tế không cho đặt giỏ rỗng, hãy kiểm tra ở use case/command thích hợp. `Cart` dùng số nguyên an toàn VND để minh họa; với tiền/khối lượng lớn hoặc thập phân cần thiết kế representation và rounding theo hợp đồng thật.

### 4.3. Quote chỉ tính tổng, preview chỉ trình bày

~~~typescript
type QuoteResult = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

class CheckoutQuote {
  quote(cart: Cart, zone: DeliveryZone): QuoteResult {
    const subtotalVnd = cart.subtotalVnd();
    const shippingFeeVnd = deliveryFeeVnd({
      zone,
      weightGrams: cart.weightGrams()
    });
    const totalVnd = subtotalVnd + shippingFeeVnd;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("Total exceeds safe integer range");
    }
    return { subtotalVnd, shippingFeeVnd, totalVnd };
  }
}

class DeliveryPreview {
  feeLabel(cart: Cart, zone: DeliveryZone): string {
    const feeVnd = deliveryFeeVnd({
      zone,
      weightGrams: cart.weightGrams()
    });
    const zoneLabel = zone === "LOCAL" ? "Nội vùng" : "Ngoại vùng";
    return zoneLabel + ": " + feeVnd + " VND";
  }
}

const cart = new Cart([
  { sku: "P-01", unitPriceVnd: 200_000,
    quantity: 1, unitWeightGrams: 2_100 }
]);
const quote = new CheckoutQuote().quote(cart, "REMOTE");
const label = new DeliveryPreview().feeLabel(cart, "REMOTE");

// quote = { subtotalVnd: 200000,
//           shippingFeeVnd: 80000, totalVnd: 280000 }
// label = "Ngoại vùng: 80000 VND"
~~~

Các tên `CheckoutQuote` và `DeliveryPreview` vẫn có thể tồn tại như các application/presentation collaborator. Chúng **không cần biết field hoặc method của nhau**. Trách nhiệm chung duy nhất — **chọn mức phí giao** — được chia sẻ bằng hàm có dữ liệu đầu vào tường minh.

Đây không phải cách chia bắt buộc cho mọi ứng dụng. Nếu `DeliveryPreview` chỉ đơn giản hiển thị `QuoteResult` đã được tạo một lần, có thể cho nó nhận `shippingFeeVnd` từ quote, tránh tính lại hoàn toàn. Nếu cả hai gọi `deliveryFeeVnd` ở hai thời điểm khác nhau trong khi policy có thể đổi, cần **version/snapshot** để bảo đảm một đơn được chốt theo đúng báo giá; xem mục 8.

### 4.4. Những gì đã thay đổi và những gì không nên thay đổi

| Khía cạnh | Trước | Sau |
| --- | --- | --- |
| Quy tắc tính phí | Hai bản sao trong hai class | Một hàm `deliveryFeeVnd` |
| Checkout biết preview | Đọc `preview.zone` và dùng biểu phí riêng | Nhận `zone`, không cần `DeliveryPreview` |
| Preview biết checkout | Duyệt `cartQuote.lines` | Dùng `Cart.weightGrams()` |
| Sở hữu dữ liệu Cart | Expose trực tiếp mảng line | Cart giữ dữ liệu và trả phép tổng hợp có ý nghĩa |
| Kết quả cho giỏ 2.100 g REMOTE | Phí 80.000, tổng 280.000 VND | Cùng các giá trị trên dữ liệu hợp lệ |
| Đổi mức phí | Phải kiểm tra hai nơi | Sửa một chính sách và test |
| Public API | Signature có thể thay | Nếu đã public, cần adapter/migration thay vì đổi ngầm |

Điểm cuối cùng rất quan trọng: các snippet là thiết kế minh họa nội bộ. Nếu `totalWith(preview)` hoặc `feeFor(cart)` đã là **public SDK API**, đổi chữ ký là thay đổi hợp đồng. Có thể tạo **compatibility adapter tạm thời**, chuyển consumer từng bước và chỉ bỏ API cũ theo kế hoạch deprecation.

## 5. Vì sao không trích luôn mọi hành vi vào một class chung?

Một phản ứng sai thường gặp là tạo `CommonCartDeliveryManager` chứa cả tính subtotal, phí giao, định dạng nhãn, tồn kho, địa chỉ, gửi thông báo và lưu đơn. Điều đó giảm số lời gọi giữa hai class ban đầu nhưng tạo **một lớp có quá nhiều lý do thay đổi**.

**Tách hành vi chung** không đồng nghĩa **gộp mọi thứ vào một chỗ**. Hãy xác định ranh giới nhỏ nhất của tri thức có cùng nguồn sở hữu:

- `Cart` biết **giá và trọng lượng** của chính những dòng hàng đã được chốt.
- `DeliveryTariff` biết **phí theo vùng và trọng lượng** với một policy version.
- `CheckoutQuote` biết **cách tạo kết quả báo giá tổng**.
- `DeliveryPreview` biết **cách hiển thị thông tin** cho người dùng.
- Application service hoặc checkout workflow biết **khi nào lưu và khi nào chốt snapshot phí**.

Việc cả `CheckoutQuote` lẫn `DeliveryPreview` phải dùng `Cart.weightGrams()` **không phải vấn đề**. Đây là phụ thuộc một chiều vào **hợp đồng có nghĩa** của Cart, khác với hai class tự duyệt và sửa chi tiết mutable của nhau.

### 5.1. Một hàm thuần hay một class Policy?

Với bảng phí nhỏ, không có version/runtime selection, `deliveryFeeVnd(input)` thường đủ. Có thể nâng lên thành `DeliveryTariff` khi **nhu cầu thật** đòi nạp biểu phí theo tenant, ngày hiệu lực, đơn vị vận chuyển hoặc version:

~~~typescript
type DeliveryTariffVersion = Readonly<{
  id: string;
  localLightVnd: number;
  localHeavyVnd: number;
  remoteLightVnd: number;
  remoteHeavyVnd: number;
}>;

class DeliveryTariff {
  constructor(private readonly version: DeliveryTariffVersion) {}

  quote(input: DeliveryFeeInput): number {
    if (
      !Number.isSafeInteger(input.weightGrams) ||
      input.weightGrams < 0
    ) {
      throw new Error("Invalid parcel weight");
    }
    const heavy = input.weightGrams > 2_000;
    if (input.zone === "LOCAL") {
      return heavy
        ? this.version.localHeavyVnd
        : this.version.localLightVnd;
    }
    if (input.zone === "REMOTE") {
      return heavy
        ? this.version.remoteHeavyVnd
        : this.version.remoteLightVnd;
    }
    return assertNever(input.zone);
  }
}
~~~

Ví dụ class versioned chỉ minh họa hướng thiết kế, không được xem là triển khai hoàn chỉnh: cần validate **ID phiên bản, mức phí nguyên không âm, nguồn policy tin cậy, hiệu lực thời gian và hợp đồng chọn phiên bản**. Không cần tạo class này chỉ vì “có thể một ngày sẽ có phiên bản thứ hai”. Nếu policy đã có version thật, instance mang một snapshot bất biến có thể giúp **giữ tính nhất quán** khi một yêu cầu chạy qua nhiều bước.

### 5.2. Đừng chuyển chính sách vào lớp không sở hữu nó

Nếu cho `Cart.shippingFee(zone)` tự chứa bảng phí, Cart bắt đầu biết **chính sách giao hàng**. Nếu phí theo khu vực được đội logistics sửa độc lập với cấu trúc Cart, việc đưa vào Cart sẽ tạo coupling mới. Ngược lại, `Cart.weightGrams()` thuộc Cart vì nó chỉ tính dữ liệu của những dòng hàng do Cart sở hữu. Phân biệt **dữ liệu đầu vào của chính sách** với **chính chính sách**.

## 6. Quy trình xác định trách nhiệm chung trước khi Extract Class/Function

Để không biến một mùi phụ thuộc thành abstraction sai, hãy thực hiện điều tra theo các bước dưới đây.

### Bước 1 — Liệt kê chính xác các đường truy cập qua lại

Ghi A đọc/ghi field nào của B, B đọc/ghi field nào của A, đâu là public API đã được cam kết và đâu là truy cập cấu trúc nội bộ. Trong ví dụ, `CheckoutQuote` đọc `zone` của preview; `DeliveryPreview` đọc `lines` của checkout; cả hai tự tính phí.

### Bước 2 — Tách quyết định khỏi thao tác dữ liệu

Hỏi **điểm chung** là gì. Có thể cùng một công thức `fee(zone, weight)`, nhưng tính subtotal và render nhãn là hai trách nhiệm khác nhau. Không trích cả hai chỉ vì chúng cùng được gọi trong checkout.

### Bước 3 — Kiểm chứng cùng một nguồn quy tắc

Đọc yêu cầu và dữ liệu thực tế: cả hai phải dùng cùng **biểu phí và thời điểm hiệu lực** không? Màn hình xem trước có phải hiển thị giá tạm thời, còn hóa đơn cần giữ snapshot lúc chốt không? Nếu version khác nhau, chung một hàm có thể vẫn được, nhưng phải truyền **version/snapshot** thay vì dùng ngầm giá mới nhất.

### Bước 4 — Chọn nơi sở hữu nhỏ nhất

Thử hỏi: quy tắc là invariant của một entity, giá trị của một value object, chính sách của một domain, hay chuyển đổi thuộc adapter? Đừng chọn nơi có “nhiều dữ liệu nhất” nếu đó không phải chủ sở hữu **lý do thay đổi**.

### Bước 5 — Viết test trước khi di chuyển

Test bảng phí, ngưỡng đúng 2.000 g và trên 2.000 g, tính subtotal, đầu vào không hợp lệ, sự đồng nhất giữa preview và checkout, và các hợp đồng bên ngoài nếu đã công bố. Giữ fixture theo **đặc tả**, không chỉ so sánh hai implementation cùng có lỗi.

### Bước 6 — Extract Function/Method hoặc Extract Class nhỏ

Trích một phép tính thuần `deliveryFeeVnd(zone, weight)` trước; sau đó đổi từng caller sang dùng chính sách mới. Chỉ nâng thành class/port nếu có version, DI hoặc ranh giới cần thay thế có thật.

### Bước 7 — Giảm coupling vào cấu trúc chi tiết

Cho `Cart` trả phép tổng hợp `weightGrams()`, `subtotalVnd()`; không để preview tự duyệt `lines`. Đối với object lớn, có thể cung cấp **snapshot/DTO có mục đích**, không bắt caller đọc sâu hàng loạt field.

### Bước 8 — Duy trì API và kiểm tra luồng thực tế

Chuyển call site theo thứ tự an toàn; nếu có consumer ngoài, giữ adapter hoặc versioning. Chạy typecheck, unit/integration/consumer tests theo phạm vi và xác minh side effect/order nếu có.

### Bước 9 — Đánh giá tổng chi phí sau khi tách

Có phải khi sửa một biểu phí, người bảo trì biết **một nơi rõ ràng** để thay? Có tránh được vòng phụ thuộc A ↔ B không? Hay lớp mới chỉ là `EverythingPolicy` chứa các trách nhiệm rời rạc? Chỉ giữ abstraction nếu nó **giảm chi phí hiểu và thay đổi toàn hệ thống**.

## 7. Khi nào hai lớp không thật sự chia sẻ một trách nhiệm?

Một lớp chung chỉ có ích khi mối liên hệ giữa các hành vi là **quan hệ nghiệp vụ bền vững**, không chỉ cùng code hôm nay.

### 7.1. Quy tắc đổi điểm và quy tắc khuyến mãi

~~~typescript
function canRedeemPoints(
  account: LoyaltyAccountFacts,
  requiredPoints: number
): boolean {
  return account.points >= requiredPoints;
}

function canUseCampaignVoucher(
  customer: CustomerFacts,
  requiredPoints: number
): boolean {
  return customer.points >= requiredPoints;
}
~~~

Đoạn code trông giống nhau nhưng có thể khác: **đổi điểm** thuộc chương trình loyalty; **voucher** thuộc chiến dịch marketing và có thể phụ thuộc ngân sách, thời gian hiệu lực hoặc hạng khách hàng. Không nên trích `CommonPointsEligibility` cho cả hai nếu chúng có **owner và lý do thay đổi riêng**.

Các kiểu `LoyaltyAccountFacts` và `CustomerFacts` ở ví dụ là snapshot minh họa; cần phân tích hợp đồng thực tế trước khi chốt owner.

### 7.2. Hai serializer cùng định dạng ngày khác hợp đồng

`InvoiceApiV1Serializer` và `InvoiceApiV2Serializer` đều xử lý timestamp. V1 có thể yêu cầu `"issued_at": null`, V2 có thể dùng `"issuedAt"` và bỏ trường khi chưa phát hành. Có thể chia sẻ **hàm chuyển Date sang UTC canonical** nếu chuẩn thật sự giống nhau, nhưng không gộp cả hai schema vào một DTO “universal” với hàng chục flag, vì **hợp đồng version khác nhau**.

### 7.3. Xem trước giá và giá giao dịch lịch sử

Ngay cả khi cùng tính phí theo `zone` và `weight`, **giá đã chốt trên đơn hàng** không được tự đổi khi biểu phí hiện hành thay. Có thể dùng chung policy function **ở thời điểm tính**, nhưng cần lưu `tariffVersion`, `quotedShippingFeeVnd` hoặc một snapshot phù hợp theo yêu cầu. Đừng thay bản ghi lịch sử bằng lời gọi lại chính sách hiện tại rồi tuyên bố “tránh Duplicate Code”.

### 7.4. Cùng gọi một dependency không có nghĩa chung trách nhiệm

Một `BillingService` và một `ShipmentService` đều gọi `Logger` hoặc `Clock`. Điều đó không tạo ra một nghiệp vụ chung. Có thể dùng cùng **dependency kỹ thuật** mà vẫn giữ lý do thay đổi độc lập.

## 8. Kiểm soát version và snapshot khi nhiều nơi dùng chính sách chung

Khi một biểu phí được dùng ở nhiều bước, **tập trung code là cần nhưng chưa đủ** để giữ đồng nhất nếu dữ liệu chính sách có thể thay đổi theo thời gian.

Ví dụ:

1. Lúc 09:00, màn hình báo giá cho REMOTE 2.100 g là 80.000 VND theo `tariff-2026-12`.
2. Lúc 09:10, đội vận hành kích hoạt biểu phí `tariff-2027-01` với REMOTE heavy = 90.000 VND.
3. Lúc 09:11, checkout tính lại phí theo “giá hiện hành”.

Nếu hợp đồng nói báo giá chỉ là tạm tính, hệ thống có thể chủ đích hiển thị lại giá và yêu cầu người mua xác nhận. Nếu hợp đồng nói báo giá có hiệu lực trong một khoảng thời gian, checkout cần **giữ snapshot hoặc token quote được ký/kiểm chứng**. Không có một đáp án duy nhất; phải xác định **semantics thời điểm chốt**.

### 8.1. Quote snapshot có ý nghĩa nghiệp vụ

~~~typescript
type ShippingQuoteSnapshot = Readonly<{
  zone: DeliveryZone;
  weightGrams: number;
  shippingFeeVnd: number;
  tariffVersion: string;
  quotedAtIso: string;
}>;

function createShippingQuoteSnapshot(
  input: DeliveryFeeInput,
  tariffVersion: string,
  quotedAtIso: string
): ShippingQuoteSnapshot {
  return {
    ...input,
    shippingFeeVnd: deliveryFeeVnd(input),
    tariffVersion,
    quotedAtIso
  };
}
~~~

Hàm trên chỉ là phác thảo shape: `deliveryFeeVnd` đang dùng biểu phí cố định của ví dụ, nên **không thực sự chọn giá theo `tariffVersion`**. Trong hệ thống có nhiều version, phải lấy một đối tượng tariff/version đã xác thực rồi tính từ **đúng phiên bản được lưu**, không chỉ gắn một chuỗi version sau khi tính. Snapshot cũng phải được tạo từ nguồn đáng tin cậy, bảo vệ chống người dùng sửa giá và có quy tắc hết hạn rõ.

Điểm cần nhớ: **cùng trách nhiệm không đồng nghĩa cùng trạng thái mutable toàn cục**. Dùng một class policy được khởi tạo theo version hoặc hàm thuần nhận version tường minh thường dễ kiểm chứng hơn một `CurrentTariffSingleton` bị cập nhật giữa các lời gọi.

## 9. Kiểm thử trước/sau: bảo vệ cả chính sách và ranh giới giữa lớp

Những test quan trọng nhất ở đây bảo vệ **quy tắc dùng chung**, **biên chính xác** và **các consumer khác nhau**.

### 9.1. Bảng test biểu phí

| Vùng | Trọng lượng | Phí dự kiến | Ý nghĩa |
| --- | ---: | ---: | --- |
| LOCAL | 0 g | 0 VND | Hợp đồng tính phí cho input hợp lệ ở mức 0 |
| LOCAL | 2.000 g | 0 VND | Đúng ngưỡng vẫn thuộc nhóm nhẹ |
| LOCAL | 2.001 g | 30.000 VND | Bắt đầu nhóm nặng |
| REMOTE | 2.000 g | 50.000 VND | Nhóm nhẹ ở vùng xa |
| REMOTE | 2.001 g | 80.000 VND | Nhóm nặng ở vùng xa |

Điều kiện **`> 2_000`** thay vì `>= 2_000` phải được ghi theo đặc tả. Đây là lỗi biên rất thường xảy ra khi hai class sao chép cùng quy tắc.

### 9.2. Vitest bảo vệ một nguồn quy tắc

Ví dụ dưới đây giả định các kiểu/hàm ở mục 4 được import từ module ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

describe("deliveryFeeVnd", () => {
  it.each([
    ["LOCAL", 0, 0],
    ["LOCAL", 2_000, 0],
    ["LOCAL", 2_001, 30_000],
    ["REMOTE", 2_000, 50_000],
    ["REMOTE", 2_001, 80_000]
  ] as const)(
    "%s, %i gram -> %i VND",
    (zone, weightGrams, expectedVnd) => {
      expect(deliveryFeeVnd({ zone, weightGrams }))
        .toBe(expectedVnd);
    }
  );

  it("từ chối trọng lượng không hợp lệ", () => {
    expect(() => deliveryFeeVnd({
      zone: "LOCAL", weightGrams: -1
    })).toThrow("Invalid parcel weight");
    expect(() => deliveryFeeVnd({
      zone: "REMOTE", weightGrams: 1.5
    })).toThrow("Invalid parcel weight");
    expect(() => deliveryFeeVnd({
      zone: "REMOTE", weightGrams: Number.NaN
    })).toThrow("Invalid parcel weight");
  });
});
~~~

Các expected value đến từ **bảng phí được nêu độc lập**, không sinh expected bằng cách gọi `CheckoutQuote` hay `DeliveryPreview` hiện tại. Nếu cả hai class cùng sai công thức, test chỉ so sánh hai output với nhau vẫn có thể xanh.

### 9.3. Test riêng cho các consumer

~~~typescript
describe("CheckoutQuote và DeliveryPreview", () => {
  const cart = new Cart([
    { sku: "P-01", unitPriceVnd: 200_000,
      quantity: 1, unitWeightGrams: 2_100 }
  ]);

  it("checkout dùng đúng subtotal và phí trong tổng", () => {
    expect(new CheckoutQuote().quote(cart, "REMOTE"))
      .toEqual({
        subtotalVnd: 200_000,
        shippingFeeVnd: 80_000,
        totalVnd: 280_000
      });
  });

  it("preview hiển thị đúng phí mà không biết lines", () => {
    expect(new DeliveryPreview().feeLabel(cart, "REMOTE"))
      .toBe("Ngoại vùng: 80000 VND");
  });

  it("Cart bảo vệ tính đúng của input", () => {
    expect(() => new Cart([
      { sku: "P-02", unitPriceVnd: -1,
        quantity: 1, unitWeightGrams: 500 }
    ])).toThrow("Invalid cart line");
  });
});
~~~

Các test bảo vệ **hai nhiệm vụ khác nhau**: tính tổng và hiển thị, đồng thời sử dụng cùng chính sách. Nếu chỉ gộp test thành một khẳng định `total - subtotal === feeLabelParsed`, vẫn chưa chắc các con số **đúng với đặc tả**.

### 9.4. Test tương thích và hệ quả ngoài phép tính

| Hợp đồng bị ảnh hưởng | Khi nào cần kiểm tra? | Ví dụ |
| --- | --- | --- |
| **Public API/import** | Khi đổi signature, tên class hoặc package export | Consumer vẫn gọi `totalWith(preview)` |
| **JSON/DTO** | Khi thay object hiển thị hoặc quote response | Tên `shipping_fee_vnd`, `null`, đơn vị |
| **Persistence** | Khi quote được lưu để chốt đơn | Phí và tariff version không tự tính lại |
| **Error mapping** | Khi hàm chính sách bắt đầu throw | API vẫn trả mã lỗi/hợp đồng phù hợp |
| **Transaction/side effects** | Khi pricing chạy trong checkout workflow | Không thay thứ tự reserve, save, charge, notify |
| **Concurrency/cache** | Khi tariff là singleton mutable hoặc cache dùng chung | Quote theo tenant/version và snapshot không bị trộn |
| **Precision/rounding** | Khi phí/tổng dùng tiền | Không mất số nguyên VND hoặc đổi thứ tự làm tròn |

Không phải refactor hàm thuần nào cũng cần mọi integration test. Hãy chọn theo **đường biên thực sự thay đổi**. Nếu phần tính phí đã thành một hàm chung mà checkout vẫn gọi nó với dữ liệu của tenant khác, trách nhiệm dùng chung được tổ chức tốt hơn nhưng **hệ thống vẫn sai**.

## 10. Khi hai lớp cùng nắm một invariant: nên Move Method hay Extract Policy?

Giả sử `AccountPage` và `RedemptionJob` đều kiểm tra `account.points` và `account.suspended`, rồi tự trừ điểm. **Đổi điểm** có thể là invariant thuộc tài khoản. Ở đây giải pháp đầu tiên có thể là:

~~~typescript
class LoyaltyAccount {
  private points: number;
  private suspended: boolean;

  constructor(points: number, suspended: boolean) {
    if (!Number.isSafeInteger(points) || points < 0) {
      throw new Error("Invalid points");
    }
    this.points = points;
    this.suspended = suspended;
  }

  redeem(amount: number): number {
    if (!Number.isSafeInteger(amount) || amount <= 0) {
      throw new Error("Invalid redemption amount");
    }
    if (this.suspended || amount > this.points) {
      throw new Error("Redemption is not allowed");
    }
    this.points -= amount;
    return this.points;
  }
}
~~~

Đây là **Move Method/Encapsulate Field** theo chủ sở hữu tự nhiên, không cần một `AccountRedemptionUtil` độc lập nếu behavior chỉ phụ thuộc invariant của `LoyaltyAccount`. Application service vẫn giữ **authorization, transaction, load/save và idempotency**. Domain method **không tự giải quyết** hai request cùng đọc/ghi số dư trong database; cần cơ chế concurrency phù hợp như optimistic locking hoặc conditional update.

Ngược lại, nếu một quyết định cần đồng thời **ShippingTariff, CartWeight, DeliveryZone** nhưng không phải invariant nội tại của một object, đặt nó vào **chính sách giao hàng** thường hợp lý hơn nhét vào Cart hay DeliveryPreview. Đó là trường hợp tách **cộng tác viên chung** có vai trò rõ.

### 10.1. So sánh chọn nơi đặt hành vi

| Dạng hành vi | Nơi đặt thường phù hợp | Cần tránh |
| --- | --- | --- |
| Quy tắc thuộc trạng thái của một entity | Method của entity, có invariant và test | Một service ngoài tự set field, hoặc helper vô chủ |
| Công thức thuần dùng bởi nhiều consumer và cùng policy | Hàm/module policy có tên, input tường minh | Sao chép công thức hoặc tạo framework khi chưa cần |
| Giá trị có invariant riêng | Value object `MoneyVnd`, `WeightGrams` | Primitive bị trộn đơn vị, object bọc không giá trị |
| Use case phối hợp nhiều repository/gateway | Application service/orchestrator | Đưa transaction và IO vào entity chỉ vì nhiều collaborator |
| Biến thể hành vi cần dependency riêng | Strategy/handler có hợp đồng thật | Registry cho những plugin chưa có |
| Chuyển dữ liệu API/DB | Mapper/serializer tại biên | Cho domain biết JSON snake_case, SQL row |
| Hai hệ thống có quy tắc khác phiên bản hoặc ownership | Giữ policy riêng, chỉ chia sẻ kỹ thuật hợp lệ | Một abstraction chung làm thay đổi cả hai hệ thống khi sửa một quy tắc |

## 11. Chỉ số giúp tìm coupling, nhưng không thay thế hiểu nghiệp vụ

| Tín hiệu | Ý nghĩa khi điều tra | Nguy cơ diễn giải sai |
| --- | --- | --- |
| **Hai chiều tham chiếu A ↔ B** | Có thể là mối phụ thuộc vòng và rò rỉ trách nhiệm | Một hệ thống event/visitor có thể có vòng hợp đồng hợp lệ |
| **Số field ngoài được đọc hoặc ghi** | Một class có thể hiểu quá sâu cấu trúc class kia | Serializer và projection cố ý đọc nhiều field |
| **Độ sâu getter chain** | Tăng phụ thuộc vào object graph | Dữ liệu đầu vào có thể là DTO công khai ổn định |
| **Số đoạn công thức giống nhau** | Có khả năng Duplicate Code với cùng nguồn quy tắc | Giống cú pháp không đồng nghĩa chung sở hữu |
| **Các file cùng thay theo một yêu cầu** | Co-change có thể chứng minh Shotgun Surgery | Một lần migration lớn không đủ chứng minh |
| **Số nơi cập nhật public field của entity khác** | Có thể bypass invariant | ORM/adapter có đường hydration đặc biệt có kiểm soát |
| **Test phải mock cả object graph** | Coupling khiến đơn vị khó kiểm thử | Integration test cố ý dùng nhiều collaborator |
| **Số lỗi khác biệt giữa UI/checkout/receipt** | Tín hiệu mạnh một chính sách bị copy | Phải loại trừ việc các contract vốn khác phiên bản |
| **Số dependency/import sau refactor** | Có giảm vòng phụ thuộc và địa chỉ sửa không? | Giảm import bằng singleton toàn cục có thể tệ hơn |

Không áp ngưỡng “trên năm getter thì cần Extract Class” hay “hai class cùng dùng phép tính thì bắt buộc chung module”. Cần dùng các chỉ số để chọn **ứng viên điều tra**, sau đó xác minh **quyền sở hữu, vòng đời và yêu cầu thay đổi thực**.

### 11.1. Bằng chứng mạnh hơn phép đếm

Ví dụ trong một dự án giả định:

1. Tài liệu logistics xác định **một biểu phí** cho cả preview và checkout.
2. Hai class có **cùng công thức** theo vùng và trọng lượng.
3. Một PR đổi mức phí REMOTE nhưng chỉ sửa một class.
4. Test đối chiếu với tài liệu cho thấy preview và checkout khác nhau.

Đó là bằng chứng tốt để tách một **DeliveryTariff** chung. Ngược lại, nếu preview là **ước tính** và checkout do **hãng vận chuyển tính phí theo API realtime**, hai kết quả có thể khác có chủ đích; việc ép dùng một công thức sẽ sai nghiệp vụ.

## 12. Các bẫy khi tách hành vi chung

### Bẫy A — Tách vì code giống nhau, không vì trách nhiệm giống nhau

Hai chính sách cùng dùng ngưỡng 500.000 VND có thể thay đổi độc lập. Gộp chúng vào một helper chung khiến chủ sở hữu này ảnh hưởng đến chủ sở hữu kia. Hãy tìm **nguồn đặc tả và lý do thay đổi**.

### Bẫy B — Tạo `CommonUtils` hoặc `EverythingService`

Một file chứa `calculateShipping`, `formatEmail`, `validateTax` và `sendInvoice` có thể giảm trùng lặp file ban đầu nhưng tạo **Low Cohesion/Large Class**. Đặt hàm chung trong **module có ngữ nghĩa nghiệp vụ** rõ, không chỉ trong một thư mục `utils` vô chủ.

### Bẫy C — Di chuyển toàn bộ hành vi thay vì phần chung

`CheckoutQuote` và `DeliveryPreview` chia sẻ **tính phí**, không chia sẻ **tính subtotal** hay **render giao diện**. Nếu tạo một class nắm cả ba việc, chi phí hiểu và thay đổi có thể tăng.

### Bẫy D — Tách class nhưng vẫn đọc/ghi state của nhau

Thêm `DeliveryTariff` mà `CheckoutQuote` vẫn sửa `preview.selectedZone` hoặc `DeliveryPreview` vẫn tự duyệt `cart.lines` sẽ giữ nguyên các đường phụ thuộc thân mật. Cần thu hẹp **API và quyền ghi** chứ không chỉ chuyển hàm tính ra file mới.

### Bẫy E — Dùng inheritance để chia sẻ implementation không phù hợp

Cho `CheckoutQuote` và `DeliveryPreview` kế thừa `BaseDeliveryPricing` chỉ để tái sử dụng hai dòng tính phí tạo quan hệ *is-a* không đúng. Ưu tiên **composition hoặc hàm thuần** khi không có mô hình phân cấp thật.

### Bẫy F — Đổi policy version khi đang refactor

Thay tính phí từ 80.000 lên 90.000 VND cùng lúc chuyển hàm sẽ làm test khó xác định nguyên nhân. Giữ nguyên các giá trị và điều kiện trong bước refactor; tách yêu cầu nghiệp vụ thành thay đổi riêng.

### Bẫy G — Bỏ public API hoặc ORM contract mà không kiểm tra

Khi field `lines` hoặc method `totalWith(preview)` được plugin hoặc client ngoài sử dụng, đổi sang constructor và method mới có thể gây breaking change. Cần adapter, deprecation, consumer tests và lộ trình version khi ranh giới là public.

### Bẫy H — Dùng một singleton mutable cho chính sách dùng chung

`CurrentTariff.currentTenantId` hoặc `CurrentTariff.currentZone` dạng global có thể bị request khác ghi đè giữa `await`. Hãy đưa **tenant, version, zone và weight** vào input/snapshot có nguồn đáng tin cậy, thay vì đặt request state trên một policy singleton.

### Bẫy I — Tính lại giá lịch sử từ bảng phí hiện tại

Kết quả chốt đơn có thể phải giữ phí đã thanh toán. Nếu `OrderReceipt` dùng lại policy hiện tại để dựng hóa đơn cũ, khi biểu phí đổi, lịch sử sai. Chia sẻ **công thức tính tại thời điểm chốt** khác với chia sẻ **một giá trị sống suốt lịch sử**.

### Bẫy J — Quá tổng quát khi mới có một quy tắc

Một hàm thuần có thể giải quyết trùng lặp. Không cần tạo `IDeliveryFeeStrategyFactory`, ba class con và plugin registry nếu chưa có biến thể hoặc khả năng mở rộng đã được yêu cầu. Tránh chuyển **Inappropriate Intimacy** thành **Speculative Generality**.

## 13. Liên hệ với các code smell khác của module

| Smell | Có thể xuất hiện cùng Inappropriate Intimacy | Phải kiểm chứng riêng |
| --- | --- | --- |
| **Feature Envy** | A đọc nhiều field của B để thực hiện một hành vi thuộc B | Hành vi có thực sự thuộc invariant của B hay một policy bên ngoài? |
| **Duplicate Code** | A và B sao chép cùng một biểu phí hoặc điều kiện | Có cùng source-of-truth, version và lý do thay đổi không? |
| **Shotgun Surgery** | Đổi một rule phải sửa nhiều class dùng rule đó | Có lịch sử bỏ sót đồng bộ hoặc nhiều điểm sửa bắt buộc không? |
| **Long Method** | Một hàm vừa tính, render, lưu, gửi email và đọc nhiều object | Có thể tách logic thuần và side effect theo ý định không? |
| **Large Class** | Một class ôm dữ liệu và quy tắc của các lớp khác | Có nhiều trách nhiệm và owner độc lập không? |
| **Data Class** | Một object expose field để các class khác tự thao tác | Object là domain entity cần invariant hay DTO thuần? |
| **Middle Man** | Sau khi tách, một wrapper chỉ chuyển gọi sang policy | Wrapper còn public API/authorization/boundary hợp lệ không? |
| **Speculative Generality** | Tạo framework cho khả năng trừu tượng chưa có | Có consumer, biến thể và yêu cầu thật không? |
| **Global Data** | Các lớp chia sẻ mutable singleton để đỡ truyền tham số | Có bleed giữa request/tenant hoặc cache scope sai không? |
| **Primitive Obsession** | Trộn `weightGrams` với kilogram hoặc `feeVnd` với đơn vị khác | Value object có giúp bảo vệ đơn vị và precision không? |

Một hệ thống có thể đồng thời có nhiều smell, nhưng **mỗi kết luận cần bằng chứng riêng**. Ví dụ, hai lớp phụ thuộc vòng chưa tự chứng minh họ có Duplicate Code; hai lớp có cùng công thức chưa tự chứng minh trách nhiệm phải chung.

## 14. Bài tập tình huống: tách hay giữ riêng?

Với mỗi tình huống, hãy trả lời: **(1)** điều gì đang bị chia sẻ hoặc phụ thuộc sâu, **(2)** trách nhiệm thật thuộc ai, **(3)** nên tách thế nào, **(4)** cần test hợp đồng nào?

### Tình huống A — Hai màn hình dùng cùng biểu phí

Màn hình báo giá và màn hình checkout tự tính phí giao hàng theo cùng bảng `zone × weight`. Khi bảng giá đổi, cả hai phải cập nhật trong cùng kỳ hiệu lực.

**Gợi ý:** Có căn cứ chia sẻ một **DeliveryTariff policy**. Dùng hàm thuần/instance policy nhận đủ input, để mỗi màn hình tiếp tục sở hữu presentation. Test mọi vùng/ngưỡng và giá trị biên; xác định snapshot giá nếu giữa hai màn hình có thời gian trễ.

### Tình huống B — Marketing và finance cùng kiểm tra ngưỡng

`MarketingCampaign` miễn phí giao hàng từ 500.000 VND; `FinanceApproval` yêu cầu duyệt giao dịch từ cùng 500.000 VND. Hai nhóm có quyền đổi ngưỡng độc lập.

**Gợi ý:** Giữ **hai chính sách riêng**. Chia sẻ type tiền/validation kỹ thuật nếu có lý do, không tạo `CommonAmountThreshold` chung khiến hai nghiệp vụ thay theo nhau.

### Tình huống C — Một account bị nhiều service tự trừ điểm

Các service ưu đãi và đổi quà đều đọc `account.points` và gán số dư mới, đôi lúc bỏ qua `suspended`.

**Gợi ý:** Nếu trừ điểm là invariant của account, dùng **Move Method/Encapsulate Field** vào Account (hoặc domain service đúng owner). Phải test trạng thái không hợp lệ, lost update và các đường thực thi khác; không nhất thiết Extract Class độc lập.

### Tình huống D — Hai version API cùng serialize ngày

API V1 xuất `issued_at` luôn có `null` khi thiếu, API V2 xuất `issuedAt` và có thể bỏ field. Cả hai phải dùng timezone UTC canonical.

**Gợi ý:** Có thể chia sẻ **hàm chuyển Date → canonical UTC**, nhưng giữ **serializer V1/V2** vì hợp đồng khác. Test từng shape, null/missing và timezone; không dùng một DTO “hợp nhất” che semantics.

### Tình huống E — Cart và DeliveryPreview biết field của nhau

`Cart` truy cập `preview.selectedZone` và `DeliveryPreview` tự duyệt `cart.lines` để chọn mức phí. Cả hai có bản sao công thức biểu phí.

**Gợi ý:** Tách policy phí chung, để Cart trả `weightGrams()`, nhận `zone` như input. Sau refactor, hai class không cần đọc field nội bộ của nhau. Test fee/total/label và compatibility nếu API đã được dùng ngoài.

### Tình huống F — Hai class cùng gọi PaymentGateway

`CheckoutService` gọi `gateway.charge()`; `RefundService` gọi `gateway.refund()`. Mỗi service có transaction, quyền và idempotency riêng.

**Gợi ý:** Dùng **cùng dependency hạ tầng** không có nghĩa cùng trách nhiệm nghiệp vụ. Không gộp charge/refund thành một God Service chỉ để “chia sẻ gateway”. Có thể dùng port chung nếu hợp đồng gateway thực sự có cả hai hành vi.

### Tình huống G — Preview tính phí ước lượng, thanh toán lấy giá từ hãng

Preview dùng bảng phí cục bộ để báo ước tính; khi đặt đơn, hãng vận chuyển tính lại theo vùng, cân nặng quy đổi và khả năng phục vụ.

**Gợi ý:** Chưa có bằng chứng hai luồng có **cùng chính sách tính phí**. Có thể chia sẻ kiểu `DeliveryFacts` và chuẩn đơn vị, nhưng giữ adapter/logic riêng; UI cần diễn đạt rõ **ước tính vs giá cuối**. Không ép hai kết quả phải luôn bằng nhau.

### Tình huống H — Hai class cùng sở hữu một transaction phức tạp

`InventoryReservation` gọi `Order.save()` và `Order` lại gọi `InventoryReservation.release()`; các thao tác có rollback, retry và lỗi hạ tầng.

**Gợi ý:** Có dấu hiệu **coupling hai chiều** và lẫn điều phối transaction. Cân nhắc một **application workflow/orchestrator** làm chủ thứ tự, để mỗi aggregate bảo vệ invariant riêng. Không đặt IO chéo trực tiếp vào một entity chỉ vì nó đọc nhiều dữ liệu bên kia.

### Tình huống I — Formatter địa chỉ và entity Customer

`ShippingLabelFormatter` đọc name, city, postal code từ Customer để in nhãn theo hợp đồng hãng vận chuyển. Một số field đang sâu qua `customer.profile.address`.

**Gợi ý:** Có coupling vào cấu trúc sâu, nhưng **format nhãn** có thể thuộc adapter, không thuộc Customer. Dùng recipient snapshot/value object hoặc Hide Delegate có mục đích; không Move Method toàn bộ formatter vào Customer.

### Tình huống J — Hai class dùng đúng một helper nhưng vẫn sửa nhau

Đội đã tạo `deliveryFeeVnd()`, nhưng `CheckoutQuote` vẫn gán `deliveryPreview.zone` và `DeliveryPreview` vẫn thay `checkoutQuote.lines` để giả lập trọng lượng.

**Gợi ý:** Mới xử lý được **Duplicate Code**, chưa sửa **Inappropriate Intimacy**. Cần loại đường ghi vào internal state, dùng input/snapshot có chủ sở hữu và test đảm bảo các caller không ảnh hưởng nhau.

## 15. Quy trình refactoring an toàn trong dự án thật

Một quy trình có thể review, kiểm chứng và rollback:

1. **Khoanh vùng hai lớp và luồng nghiệp vụ.** Ghi các điểm A đọc/ghi B và B đọc/ghi A; xác định caller, public API, dữ liệu lưu trữ và dependency liên quan.
2. **Tách phần có cùng nguồn quy tắc.** Đối chiếu đặc tả, owner, policy version và lịch sử thay đổi, không chỉ diff code.
3. **Viết hợp đồng trước.** Với phí giao: region, weight, ngưỡng, đơn vị, rounding, snapshot, lỗi, trường hợp input không hợp lệ.
4. **Chụp behavior hiện tại và test theo đặc tả.** Unit cho biểu phí, contract cho preview/checkout, integration cho dữ liệu lưu nếu có.
5. **Trích phần chung nhỏ nhất.** Thường thử một hàm thuần hoặc value object trước; chỉ dùng class policy/Strategy nếu trách nhiệm, version hoặc dependency thật đòi hỏi.
6. **Đổi input/output của các lớp cũ.** Cho Cart chịu trách nhiệm subtotal/weight, CheckoutQuote chịu trách nhiệm total, DeliveryPreview chịu trách nhiệm label; không để chúng sửa internals của nhau.
7. **Chuyển từng caller.** Giữ compatibility adapter cho public contract, làm deprecation/semver nếu cần; kiểm tra dynamic imports hoặc plugin ngoài.
8. **Bảo vệ vòng đời và concurrency.** Không đặt request/tenant context mutable trên shared singleton; dùng immutable policy snapshot hoặc input tường minh.
9. **Chạy test/typecheck/build/integration phù hợp.** Quan sát phí hiện trên UI, phí chốt lưu DB, lỗi, rounding và thứ tự side effect; xem legacy data.
10. **Đánh giá lại tổng chi phí.** Quy tắc nay có một owner chưa? Các vòng phụ thuộc đã giảm chưa? Có tạo class tổng quát quá mức hoặc tăng coupling không?

Tách behavior chung là một **quyết định thiết kế**, không phải lý do thay đổi chính sách giá hoặc làm tròn. Nếu hai implementation cũ đã khác nhau, **đừng chọn đại một công thức** rồi gọi đó là “bảo toàn hành vi”: cần xác minh source-of-truth với người sở hữu, phân loại bug và migration nếu có.

### 15.1. Mẫu ghi nhận bằng chứng cho code review

~~~text
Vị trí:
- CheckoutQuote.totalWith(DeliveryPreview)
- DeliveryPreview.feeFor(CheckoutQuote)

Quan sát:
- Hai class truy cập chi tiết của nhau.
- Hai nơi cùng tính phí theo zone + weight.
- Ngưỡng 2000g và biểu phí được copy.

Giả thuyết:
- Đây là cùng chính sách giao hàng; duplication và coupling
  làm preview/checkout dễ lệch khi policy đổi.

Cần xác minh:
- Hai luồng dùng cùng tariff version không?
- Có trường hợp quote tạm tính vs giá giao dịch cuối không?
- Có public consumer/serializer phụ thuộc signature cũ không?

Phương án:
- Trích deliveryFeeVnd({ zone, weightGrams }) làm nguồn phí chung.
- Cart cung cấp subtotalVnd() và weightGrams().
- CheckoutQuote và DeliveryPreview không đọc internals của nhau.

Kiểm chứng:
- Test LOCAL/REMOTE, đúng và trên ngưỡng 2000g.
- Test tổng tiền, nhãn, lỗi input, API/persistence contract.
- Bảo vệ snapshot giá đã chốt khi policy version đổi.

Kết luận chỉ khi:
- Owner xác nhận cùng nguồn quy tắc;
- Đường phụ thuộc chéo không còn;
- Không phát sinh class tổng quát sai hoặc đổi hợp đồng ngoài ý muốn.
~~~

## 16. Checklist cuối bài

- [ ] Tôi đã tìm **điểm A biết quá nhiều về B và B biết quá nhiều về A** chưa?
- [ ] Những field/method đang bị truy cập là **chi tiết nội bộ** hay public contract có chủ đích?
- [ ] Hai lớp có thật sự dùng **một chính sách, một nguồn đặc tả và một lý do thay đổi** không?
- [ ] Có xác nhận **owner, version và thời điểm hiệu lực** của hành vi chung chưa?
- [ ] Nếu hai công thức giống nhau, có khả năng chúng thuộc **hai quy tắc độc lập** không?
- [ ] Đâu là phần **chung nhỏ nhất** nên trích: phép tính, value object, domain policy hay invariant của entity?
- [ ] Những phần **khác nhau** như subtotal, hiển thị, transaction và lưu trữ có còn đúng nơi sở hữu không?
- [ ] Có thể dùng **hàm thuần và input tường minh** thay vì tạo base class/factory/registry không cần thiết không?
- [ ] Sau khi trích, các lớp có thôi **đọc hoặc sửa mutable internals của nhau** không?
- [ ] Có test **giá trị biên, loại đầu vào, rounding, output và error semantics** theo đặc tả không?
- [ ] UI, checkout, receipt và bản ghi lịch sử có cần **cùng snapshot/version giá** hay các contract khác nhau?
- [ ] Public API/DTO/ORM/plugin có phụ thuộc chữ ký hoặc field cũ cần adapter/versioning không?
- [ ] Dùng policy chung có vô tình tạo **global mutable state giữa request/tenant** không?
- [ ] Refactor có giảm **Duplicate Code/Shotgun Surgery/Feature Envy** mà không tạo **Large Class/Speculative Generality** mới không?
- [ ] Kết luận có dựa vào **lịch sử thay đổi, đặc tả và test**, không chỉ số getter, số dòng hay hình dạng class không?

**Điều cần nhớ:** Inappropriate Intimacy xuất hiện khi nhiều lớp phụ thuộc sâu vào chi tiết của nhau, làm ranh giới và lý do thay đổi trở nên mờ. **Tách hành vi chung** là giải pháp tốt khi các lớp thực sự cần **cùng một quy tắc có nguồn sở hữu rõ**; khi ấy nên trích phần chung nhỏ nhất, cho mỗi lớp sử dụng qua hợp đồng có ý nghĩa và giữ trách nhiệm riêng. Nếu chỉ trùng cú pháp, khác policy version hoặc khác chủ sở hữu, gộp code có thể tạo coupling sai. Hãy dùng ngữ cảnh, test và bằng chứng thay đổi để xác định **cái gì nên chia sẻ, cái gì phải độc lập**, rồi refactor theo đúng ranh giới thay vì cố giảm số lớp hay số câu gọi phương thức.
