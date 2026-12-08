# Cân nhắc để bên gọi tiếp cận thành phần phù hợp mà không lộ chi tiết quá mức

> **Chương:** Trung gian dư thừa  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng rủi ro về trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc.

Một object được dùng để **che đi thành phần bên trong** có thể giúp caller bớt phụ thuộc cấu trúc. Ví dụ, `shipment.crossesCountryBorder()` cho phép một luồng nghiệp vụ hỏi về tuyến của shipment mà không phải lần qua nhiều getter. Đây thường là một phương thức ủy quyền **có ý nghĩa**.

Nhưng nếu `Shipment` có thêm hàng chục phương thức như `getRouteOriginCountry()`, `getRouteDestinationCountry()`, `getRouteServiceLevel()`, `getRouteDisplayCode()`, mỗi phương thức chỉ gọi cùng phương thức ở `DeliveryRoute` mà không bổ sung bất biến, chính sách hoặc hợp đồng nào, nó có thể trở thành **Middle Man** (trung gian dư thừa). Mỗi lần `DeliveryRoute` thêm một khả năng mới, team lại phải mở `Shipment` để thêm một wrapper; người đọc phải đi qua hai file để hiểu một phép truy cập đơn giản.

Hướng refactoring **Remove Middle Man** có thể cho bên gọi tiếp cận trực tiếp thành phần phù hợp. Tuy nhiên, nếu làm máy móc bằng cách trả về toàn bộ object mutable, ta có thể làm **rò trạng thái, phá bất biến, lộ chi tiết persistence hoặc tạo Message Chains** ở nhiều caller. Bài toán không phải “giảm số lớp ở giữa”, mà là chọn **ranh giới hợp đồng đủ hẹp và đủ đúng**.

Bài học này hướng dẫn cân nhắc **giữ ủy quyền có ý nghĩa** với **bỏ ủy quyền dư thừa**, sử dụng một **read-only interface hoặc view có chủ đích** khi hợp lý, kiểm chứng caller thực tế và đánh giá khả năng thay đổi của từng lớp.

Sau bài này, bạn có thể:

- Nhận diện **Middle Man** dựa trên tỉ lệ hành vi chuyển tiếp, coupling và lý do thay đổi, thay vì đếm getter máy móc.
- Phân biệt Middle Man với **Facade, Adapter, Anti-Corruption Layer và Application Service** có trách nhiệm thật.
- Xác định khi nào caller nên nhận **một thành phần cụ thể, một interface hẹp, một snapshot** hoặc vẫn dùng **phương thức cấp cao**.
- Áp dụng **Remove Middle Man**, **Inline Method**, **Replace Delegation with Direct Access** và phân biệt với **Hide Delegate**.
- Bảo vệ bất biến, quyền truy cập, vòng đời, serialization, thời điểm I/O và hợp đồng tương thích trong lúc thay đổi.
- Viết test TypeScript/Vitest cho hành vi trước–sau, ranh giới read-only và adapter tương thích.
- Review thiết kế bằng các kịch bản thay đổi thực tế: thêm thuộc tính route, đổi policy shipment hoặc thay schema lưu trữ.

## 1. Middle Man là dấu hiệu gì?

Một class là **ứng viên Middle Man** khi phần lớn API của nó chỉ **chuyển lời gọi sang object khác** mà không mang lại ý nghĩa tương ứng.

```ts
class RouteFacade {
  constructor(private readonly route: DeliveryRoute) {}

  originCountryCode(): string {
    return this.route.originCountryCode;
  }

  destinationCountryCode(): string {
    return this.route.destinationCountryCode;
  }

  serviceLevel(): ServiceLevel {
    return this.route.serviceLevel;
  }
}
```

Từng method có thể hoạt động đúng, nhưng nếu caller thực sự cần đọc **thông tin tuyến**, `RouteFacade` chỉ đang lặp lại bề mặt API của `DeliveryRoute`. Việc thay một tên trường hoặc thêm một phép đọc có thể buộc sửa hai class.

**Đây chỉ là ví dụ một phần của hệ thống**, không đủ để kết luận tất cả các Facade đều dư thừa. Có thể `RouteFacade` là contract công khai được version riêng, bảo vệ quyền truy cập, đo logging, hỗ trợ compatibility, ngăn dependency ngoài hoặc chuẩn hóa dữ liệu. Khi đó ủy quyền có thể là **nhiệm vụ thực**.

### Các tín hiệu cần điều tra

| Quan sát | Giả thuyết | Bằng chứng cần tìm |
| --- | --- | --- |
| Hàng loạt method chỉ có một dòng `return delegate.x()` | API đang sao chép API của delegate | Caller có thật sự cần làm việc với delegate? |
| Thêm một field ở delegate luôn phải thêm wrapper ở facade | Hai bề mặt API buộc phát triển cùng nhau | Lịch sử PR và cách mở rộng đã xảy ra |
| Lớp không giữ bất biến hoặc quyết định gì | Trách nhiệm của lớp không rõ | Nó có phục vụ authorization, compatibility, lifecycle, transaction không? |
| Caller gọi facade để lấy ba getter liên tiếp rồi tự xử lý | Facade không che được quyết định thuộc caller | Có thể truyền view/interface phù hợp hơn? |
| Facade được tạo và truyền xuyên nhiều lớp chỉ để chuyển lời gọi | Tăng indirection không cần thiết | Dependency và test setup có giảm nếu bỏ tầng? |
| Dùng `getDelegate()` rồi caller đi sâu qua nhiều tầng | Rủi ro **Message Chains** | Có nên trả một view hẹp hoặc hành vi có nghĩa? |
| Wrapper được dùng ở ranh giới package ổn định | Có thể là Adapter hợp lệ | Có consumer ngoài repo hoặc yêu cầu versioning không? |

Không dùng luật như “trên 50% method chuyển tiếp là Middle Man”. Một gateway Adapter có thể 100% là lời gọi chuyển tiếp nhưng **dịch giao thức, chuẩn hóa lỗi, bảo vệ hợp đồng và cô lập hệ thống bên ngoài** — đó là giá trị chính đáng.

## 2. Sự căng thẳng giữa Middle Man và Message Chains

Hai code smell thường đưa ra gợi ý ngược nhau:

- **Message Chains:** caller phải đi sâu `a.getB().getC().getD()` để làm công việc; cân nhắc **Hide Delegate**.
- **Middle Man:** `a` chỉ có hàng chục method thay caller gọi `b`, không thêm hành vi; cân nhắc **Remove Middle Man**.

Không có mâu thuẫn nếu ta hỏi **caller cần làm việc với cái gì và vì lý do gì**.

| Nhu cầu | Gợi ý ranh giới | Vì sao |
| --- | --- | --- |
| Caller muốn một quyết định nghiệp vụ về Shipment | `shipment.requiresManualReview()` | Shipment có thể sở hữu quyết định dựa trên nhiều dữ liệu của chính nó |
| Caller muốn nhiều thuộc tính của tuyến giao hàng | `shipment.routeView()` trả view hẹp, chỉ đọc | Không cần thêm getter cho mọi field của Route |
| Caller đã trực tiếp được cung cấp `DeliveryRoute` | Gọi API của route, không quay vòng qua Shipment | Tránh tầng chuyển tiếp không tạo giá trị |
| Caller chỉ muốn hỏi tuyến có qua biên giới không | `route.crossesCountryBorder()`; hoặc `shipment.crossesCountryBorder()` nếu Shipment là ranh giới ổn định | Chọn theo trách nhiệm và API caller biết |
| Caller cần JSON cho UI | DTO/read model có schema được quản lý | Không nhất thiết dựng domain facade cho mọi field |
| Caller cần thay trạng thái Shipment | Một command có validation và bất biến | Không trả delegate mutable để caller tự sửa |
| Caller cần policy thuộc nhiều hệ thống | Application/domain service phù hợp | Không ép toàn bộ policy vào một object con |

**Quy tắc thực hành:** cho bên gọi tiếp cận **thành phần gần đúng với nhu cầu**, nhưng chỉ cung cấp **quyền và dữ liệu cần thiết**. Trực tiếp hơn không có nghĩa là không còn encapsulation.

### Ủy quyền có tên mang ý nghĩa vẫn có giá trị

```ts
// Một câu hỏi nghiệp vụ có thể đáng xuất hiện ở API của Shipment.
shipment.requiresManualReview();

// Một caller muốn đọc chi tiết tuyến có thể nhận view phù hợp.
const route = shipment.routeView();
const origin = route.originCountryCode;
```

Ở ví dụ này, hai method không cạnh tranh:

- `requiresManualReview()` có thể kết hợp trạng thái Shipment và Route, bảo vệ một chính sách đã được xác nhận.
- `routeView()` mở ra **một năng lực đọc thuộc tuyến**, không sao chép mọi getter của tuyến lên Shipment.

Việc `routeView()` tồn tại vẫn là một tầng trung gian, nhưng nó là **một ranh giới có chủ đích**. Không phải mọi delegation đều là Middle Man.

## 3. Ca nghiên cứu: Shipment chuyển tiếp quá nhiều lời gọi về DeliveryRoute

Giả định hệ thống vận chuyển có `Shipment` và một tuyến giao hàng `DeliveryRoute`. Tuyến gồm **mã quốc gia xuất phát**, **mã quốc gia đích** và **mức dịch vụ**. Một màn hình điều phối muốn hiển thị ba dữ liệu ấy.

Một quy tắc **nội bộ minh họa** của sản phẩm: shipment sẽ cần kiểm tra thủ công khi tuyến qua hai quốc gia khác nhau **và** giá trị khai báo lớn hơn 100.000 cents. Đây không phải quy tắc hải quan hay luật quốc tế; chỉ là một policy giả định để phân biệt hành vi miền có nghĩa với các getter chuyển tiếp.

### 3.1. Kiểu dữ liệu và điều kiện biên

```ts
type ServiceLevel = "STANDARD" | "EXPRESS";

type RouteRecord = Readonly<{
  originCountryCode: string;
  destinationCountryCode: string;
  serviceLevel: ServiceLevel;
}>;

type ShipmentRecord = Readonly<{
  id: string;
  route: RouteRecord;
  declaredValueCents: number;
}>;

const MANUAL_REVIEW_THRESHOLD_CENTS = 100_000;
```

Để tập trung vào ranh giới Middle Man, ví dụ **giả định** adapter đã xác nhận `id` không rỗng, country codes đã chuẩn hóa, `declaredValueCents` là số nguyên an toàn không âm và service level hợp lệ. Việc thêm validation vào constructor sẽ là thay đổi hành vi phải đánh giá riêng.

Các object trong ví dụ **không có I/O**. Repository, transaction, quyền truy cập và JSON mapping nằm ngoài hai class miền. Cũng giả định **route không đổi sau khi Shipment được khôi phục** trong phạm vi của ví dụ; phần sau sẽ xét mô hình có reroute.

### 3.2. DeliveryRoute là đối tượng chỉ đọc, sở hữu dữ liệu và một phép tính

```ts
interface RouteReadView {
  readonly originCountryCode: string;
  readonly destinationCountryCode: string;
  readonly serviceLevel: ServiceLevel;
  crossesCountryBorder(): boolean;
}

class DeliveryRoute implements RouteReadView {
  readonly #origin: string;
  readonly #destination: string;
  readonly #level: ServiceLevel;

  private constructor(record: RouteRecord) {
    this.#origin = record.originCountryCode;
    this.#destination = record.destinationCountryCode;
    this.#level = record.serviceLevel;
    Object.freeze(this);
  }

  static restore(record: RouteRecord): DeliveryRoute {
    return new DeliveryRoute(record);
  }

  get originCountryCode(): string {
    return this.#origin;
  }

  get destinationCountryCode(): string {
    return this.#destination;
  }

  get serviceLevel(): ServiceLevel {
    return this.#level;
  }

  crossesCountryBorder(): boolean {
    return this.#origin !== this.#destination;
  }
}
```

Ở đây:

- `DeliveryRoute` sở hữu phép so sánh quốc gia, vì dữ liệu hai đầu tuyến thuộc nó.
- `RouteReadView` chỉ mở những năng lực **đọc tuyến** mà caller được phép dùng.
- `#origin` và các trường tương tự là private fields ở runtime JavaScript; instance được `Object.freeze` sau khi tạo, không có method đổi route.
- Các giá trị exposed là string và union literal, không chứa reference tới mảng/object con mutable.
- `restore()` sao chép giá trị primitive từ `RouteRecord`; thay record nguồn về sau không tự sửa instance.

**Giới hạn:** `readonly` trong interface TypeScript là bảo vệ ở compile time; `Object.freeze` không deep-freeze dữ liệu lồng nhau và không thay cơ chế authorization. Với mô hình khác có nested mutable data hoặc API cho phép reroute, phải cân nhắc snapshot, copy và vòng đời khác.

### 3.3. Trước refactoring: Shipment lặp lại API của route

```ts
class ShipmentBefore {
  private constructor(
    readonly id: string,
    readonly declaredValueCents: number,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): ShipmentBefore {
    return new ShipmentBefore(
      record.id,
      record.declaredValueCents,
      DeliveryRoute.restore(record.route)
    );
  }

  // Các wrapper chủ yếu chỉ chuyền lời gọi.
  routeOriginCountryCode(): string {
    return this.route.originCountryCode;
  }

  routeDestinationCountryCode(): string {
    return this.route.destinationCountryCode;
  }

  routeServiceLevel(): ServiceLevel {
    return this.route.serviceLevel;
  }

  routeCrossesCountryBorder(): boolean {
    return this.route.crossesCountryBorder();
  }

  // Đây là hành vi CÓ Ý NGHĨA của Shipment trong ví dụ.
  requiresManualReview(): boolean {
    return this.routeCrossesCountryBorder()
      && this.declaredValueCents > MANUAL_REVIEW_THRESHOLD_CENTS;
  }
}
```

Các getter về origin, destination và service level **không thêm quy tắc**. Chúng là ứng viên loại bỏ, vì caller muốn đọc các thuộc tính của `DeliveryRoute` chứ không cần `Shipment` tự giải thích từng field. Phương thức `routeCrossesCountryBorder()` cũng chỉ chuyển tiếp; tuy nhiên, nếu nhiều caller chỉ làm việc với Shipment và đây là một câu hỏi ổn định, vẫn có thể **cố ý giữ nó**. Điều đó tùy hợp đồng, không phụ thuộc chỉ vào số dòng code.

Ngược lại, `requiresManualReview()` kết hợp **giá trị khai báo của Shipment** với **phân loại tuyến**. Nó không chỉ chuyển tiếp. Dù policy này trong thực tế có thể cần tách riêng theo ngữ cảnh, với giả định bài toán, đây là ứng viên hành vi có lý do rõ để giữ tại Shipment.

### 3.4. Caller trước refactoring

```ts
function renderDispatchCardBefore(shipment: ShipmentBefore): string {
  return shipment.routeOriginCountryCode()
    + " -> " + shipment.routeDestinationCountryCode()
    + " | " + shipment.routeServiceLevel();
}

function flagHighValueCrossBorderBefore(
  shipment: ShipmentBefore
): boolean {
  return shipment.requiresManualReview();
}
```

Màn hình chỉ cần ba field tuyến nhưng phải đi qua ba API forwarding trên Shipment. Nếu Route được thêm `estimatedDistanceKm` hoặc `transportMode`, team dễ tiếp tục thêm `Shipment.routeEstimatedDistanceKm()` và `Shipment.routeTransportMode()`, khiến Shipment phải thay vì những chi tiết hiển thị thuộc Route.

Trong khi đó, use case xét kiểm tra thủ công có thể tiếp tục gọi một **hành vi cấp Shipment**, không nên bị bắt tự so sánh `declaredValueCents` với threshold ở mọi caller.

### 3.5. Ma trận trách nhiệm hiện tại

| Hành vi/thông tin | Nơi thật sự sở hữu | ShipmentBefore đang làm | Nhận xét |
| --- | --- | --- | --- |
| Country code xuất phát | DeliveryRoute | Chuyển tiếp getter | Ứng viên Remove Middle Man |
| Country code đích | DeliveryRoute | Chuyển tiếp getter | Ứng viên Remove Middle Man |
| Mức dịch vụ tuyến | DeliveryRoute | Chuyển tiếp getter | Ứng viên Remove Middle Man |
| Tuyến qua biên giới quốc gia? | DeliveryRoute | Chuyển tiếp phép tính | Có thể bỏ hoặc giữ như façade có nghĩa tùy caller |
| Shipment cần kiểm tra thủ công? | Shipment hoặc policy nghiệp vụ thích hợp | Kết hợp route với declared value | **Không** nên bỏ chỉ vì có lời gọi delegate |
| Nhãn và bố cục dispatch card | Presentation | Caller đang tạo chuỗi | Giữ ở UI/presentation |
| Khôi phục record | Mapper/domain factory | Shipment tạo route | Cần hợp đồng tương thích khi đổi nguồn |
| Lưu, gửi event, kiểm tra quyền | Repository/use case/adapter | Chưa có ở ví dụ | Không đưa vào getter route |

**Điểm cần xác nhận bằng thực tế:** các wrapper có làm thêm normalization, metrics, kiểm tra quyền hay tương thích với bên ngoài không? Nếu có, chúng không còn là “chỉ forwarding” theo nghĩa đơn giản.

## 4. Sau refactoring: mở một RouteReadView hẹp, giữ hành vi có nghĩa

Hướng này chỉ hợp lý vì `DeliveryRoute` ở ca mẫu **bất biến**, giao diện đọc có chủ đích và caller cần làm việc với **thành phần Route**, không cần đi sâu vào cấu trúc lưu trữ.

### 4.1. Shipment sau Remove Middle Man có kiểm soát

```ts
class ShipmentAfter {
  private constructor(
    readonly id: string,
    readonly declaredValueCents: number,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): ShipmentAfter {
    return new ShipmentAfter(
      record.id,
      record.declaredValueCents,
      DeliveryRoute.restore(record.route)
    );
  }

  routeView(): RouteReadView {
    // Chỉ công khai năng lực đọc; route bất biến trong ca mẫu.
    return this.route;
  }

  requiresManualReview(): boolean {
    return this.route.crossesCountryBorder()
      && this.declaredValueCents > MANUAL_REVIEW_THRESHOLD_CENTS;
  }
}
```

Không cần ba getter chuyển tiếp trên Shipment. Thay vì công khai `route: DeliveryRoute` mutable hoặc toàn bộ `ShipmentRecord`, API chỉ trả về **`RouteReadView`**. Caller không có API đổi origin/destination, không thấy persistence schema, không phải biết route được tạo từ record ở đâu.

**Đây không phải lời khuyên luôn trả reference nội bộ.** Nó an toàn trong ví dụ vì:

1. Route chỉ chứa primitive bất biến, không có đường mutate nội tại.
2. Caller được cấp một **interface đọc hẹp**.
3. Ý định của màn hình là đọc *chi tiết tuyến*, không sửa shipment.
4. Vòng đời route trong ví dụ không có thay đổi sau restore.
5. Quy tắc kiểm tra thủ công của Shipment vẫn do Shipment quản lý.

Nếu route có mutable state, callback tới gateway, dữ liệu nhạy cảm hoặc lazy relation, cách trả reference có thể không còn phù hợp. Một **snapshot/copy**, read model hoặc hành vi ở owner sẽ đáng cân nhắc hơn.

### 4.2. Caller sau refactoring tiếp cận thành phần phù hợp

```ts
function renderDispatchCardAfter(shipment: ShipmentAfter): string {
  const route = shipment.routeView();

  return route.originCountryCode
    + " -> " + route.destinationCountryCode
    + " | " + route.serviceLevel;
}

function flagHighValueCrossBorderAfter(
  shipment: ShipmentAfter
): boolean {
  return shipment.requiresManualReview();
}
```

Caller đọc ba thuộc tính liên quan tại một object `route` có tên rõ; nếu cần `route.crossesCountryBorder()`, phương thức ấy nằm đúng nơi chứa dữ liệu liên quan. Nhưng khi use case chỉ quan tâm **shipment cần kiểm tra thủ công hay không**, caller tiếp tục gọi `Shipment.requiresManualReview()`, không tự tái tạo quy tắc từ trường route và declared value.

### 4.3. Sơ đồ trước/sau

```mermaid
flowchart LR
    subgraph BEFORE["Trước: nhiều wrapper trên Shipment"]
      UI1["Dispatch UI"] --> S1["ShipmentBefore"]
      S1 --> W1["routeOriginCountryCode()"]
      S1 --> W2["routeDestinationCountryCode()"]
      S1 --> W3["routeServiceLevel()"]
      W1 --> R1["DeliveryRoute"]
      W2 --> R1
      W3 --> R1
    end
    subgraph AFTER["Sau: expose read-only capability"]
      UI2["Dispatch UI"] --> S2["ShipmentAfter.routeView()"]
      S2 --> R2["RouteReadView"]
      R2 --> D["Route country codes + service level"]
      U["Business use case"] --> BR["ShipmentAfter.requiresManualReview()"]
      BR --> R2
    end
```

Số lượng lời gọi có thể vẫn là hai bước (`shipment.routeView().originCountryCode`), nhưng coupling có tính **chủ đích**: presentation được phép hiểu **hợp đồng đọc của tuyến**, không phải cách Shipment giữ route trong database hay các thuộc tính mutable khác.

Một cái giá thực tế là UI giờ biết đến `RouteReadView` thay vì chỉ `Shipment`. Nếu mục tiêu kiến trúc là **không cho UI biết Route dưới bất kỳ hình thức nào**, một view DTO riêng hoặc những hành vi cấp Shipment ổn định có thể tốt hơn. Đây là **trade-off**, không phải chiến thắng tự động.

## 5. Tại sao không công khai toàn bộ delegate mutable?

Một refactoring quá tay có thể như sau:

```ts
// Phản ví dụ: không nên mặc định cho caller sửa trực tiếp state.
class UnsafeShipment {
  constructor(public route: {
    originCountryCode: string;
    destinationCountryCode: string;
    serviceLevel: ServiceLevel;
  }) {}
}

const unsafe = new UnsafeShipment({
  originCountryCode: "VN",
  destinationCountryCode: "TH",
  serviceLevel: "EXPRESS"
});

unsafe.route.destinationCountryCode = "SG"; // Không qua invariant.
```

Ở đây caller có thể tự sửa cấu trúc route, không có API cập nhật địa điểm, test bất biến hay cơ chế phát sự kiện. Những thành phần khác đang giữ kết quả tính từ tuyến cũ có thể không được invalidation. Bỏ Middle Man đã biến thành **Mutable Data** và có thể gây **Shotgun Surgery** mỗi khi thay cách route được biểu diễn.

### So sánh các kiểu “tiếp cận delegate”

| Cách | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| Trả **reference mutable** tới delegate | Ngắn, caller toàn quyền | Dễ bypass invariant và tạo coupling mạnh |
| Trả **interface đọc hẹp** của object bất biến | Caller dùng hành vi cần thiết, không sửa nội bộ | Cần bảo đảm bất biến thực và scope phù hợp |
| Trả **snapshot DTO** | Ổn định contract trình bày, không lộ domain instance | Cần copy/mapper, có thể stale nếu dữ liệu đổi |
| Giữ **method nghiệp vụ trên facade** | Caller không phải hiểu delegate, bảo vệ policy | Dễ thành Middle Man nếu quá nhiều wrapper không ý nghĩa |
| Tiêm **delegate vào caller** ngay từ composition root | Caller làm việc trực tiếp với dependency cần thiết | Có thể tăng scope và thay dependency graph |
| Đặt **policy ở domain service** | Quy tắc liên nhiều object có owner rõ | Không nên dùng như “EverythingService” |
| Giữ Adapter ở ranh giới package | Bảo vệ compatibility/versioning | Có chi phí chuyển tiếp; cần xác định khi nào bỏ |

Phương án nào hợp lý tùy **độ ổn định của hợp đồng, vòng đời state, tính bảo mật, phạm vi consumer và lý do thay đổi**. Không thể ra quyết định chỉ từ việc method có một dòng.

## 6. Phân biệt Middle Man với các lớp trung gian có trách nhiệm thật

### 6.1. Facade có ích khi nó giảm sự phức tạp mà caller phải hiểu

Một facade có thể tập hợp nhiều thao tác thành một hành vi ổn định:

```ts
interface PaymentGateway {
  authorize(amountCents: number): Promise<string>;
}

interface PaymentRepository {
  recordAuthorization(
    orderId: string,
    authorizationId: string
  ): Promise<void>;
}

class PaymentUseCase {
  constructor(
    private readonly gateway: PaymentGateway,
    private readonly repo: PaymentRepository
  ) {}

  async authorizeOrder(
    orderId: string,
    amountCents: number
  ): Promise<void> {
    const authorizationId =
      await this.gateway.authorize(amountCents);

    await this.repo.recordAuthorization(orderId, authorizationId);
  }
}
```

Method này ngắn nhưng **không phải Middle Man chỉ vì gọi hai dependency**. Nó đang điều phối thứ tự và ranh giới I/O. Trong hệ thống thật còn cần kiểm tra authorization, idempotency, chính sách lỗi và nhất quán khi gateway thành công nhưng lưu DB thất bại; chúng là rủi ro riêng, không phải lý do xóa use case.

### 6.2. Adapter có ích khi nó dịch giao thức hoặc bảo vệ hợp đồng

Một `LegacyShippingAdapter` có thể chỉ gọi các method ở service mới, nhưng đồng thời **chuyển tên field, mã lỗi, đơn vị tiền, version hoặc protocol**. Đây là trách nhiệm về tương thích. Việc bỏ Adapter có thể khiến consumer cũ hỏng dù code nội bộ gọn hơn.

### 6.3. Anti-Corruption Layer có ích tại ranh giới mô hình

Một lớp chống ô nhiễm miền (*Anti-Corruption Layer*) dịch những khái niệm của hệ thống đối tác sang domain nội bộ. Nó có thể chủ yếu gọi delegation, nhưng bảo vệ **ngôn ngữ miền và schema của hệ thống** khỏi thay đổi bên ngoài. Nếu bỏ nó, caller có thể phải biết enum, tên field và trạng thái sai khác của đối tác.

### 6.4. Proxy có trách nhiệm về truy cập hoặc vòng đời

Một proxy có thể kiểm soát lazy loading, caching, authorization, tracing hoặc retry. Trước khi gọi nó là Middle Man, hãy kiểm tra **mỗi trách nhiệm có hợp đồng cụ thể và test không**. Ngược lại, nếu proxy chỉ được giữ vì thói quen và các chức năng ấy không tồn tại, bỏ tầng có thể giúp đơn giản hóa.

### 6.5. Application Service có ích khi nó là ranh giới transaction

Một use case có thể chỉ chuyển lời gọi tới domain object và repository, nhưng là nơi quản lý **transaction, idempotency, authorization, event/outbox và lỗi**. Xóa tầng đó để controller gọi trực tiếp repository/domain có thể làm vỡ ranh giới kiến trúc.

**Tóm lại:** khác biệt giữa *trung gian dư thừa* và *trung gian cần thiết* nằm ở **hợp đồng và trách nhiệm mà nó bảo vệ**, không phải số dòng code.

## 7. Các kỹ thuật refactoring liên quan

| Kỹ thuật | Dùng khi nào? | Điều cần kiểm tra |
| --- | --- | --- |
| **Remove Middle Man** | Wrapper chuyển tiếp không còn giá trị; caller thật sự cần delegate | API, invariant, quyền truy cập và coupling |
| **Inline Method** | Phương thức chỉ là một phép chuyển tiếp không cần tên riêng | Có ai phụ thuộc vào signature hay interception không? |
| **Replace Delegation with Direct Access** | Caller có thể nhận thành phần đúng mức qua API hẹp | Đừng expose mutable implementation |
| **Hide Delegate** | Caller đang đi quá sâu vào cấu trúc không cần biết | Tránh tạo quá nhiều forwarding method |
| **Move Method** | Quy tắc đang đặt ở object không sở hữu dữ liệu/hành vi | Giữ nguyên invariant, lỗi và side effect |
| **Extract Class** | Một class đang gom nhiều trách nhiệm có lifecycle khác | Dữ liệu/hành vi liên quan phải đi cùng |
| **Introduce Parameter Object** | Nhóm dữ liệu đầu vào đi cùng, có ngữ nghĩa chung | Không biến mọi thứ thành context mutable |
| **Introduce Read Model / DTO** | Caller chỉ cần tập dữ liệu để hiển thị/query | Giữ rõ snapshot, mapping và contract |
| **Encapsulate Collection / Field** | Trả delegate làm lộ mutable state | Mutation cần đi qua hành vi có kiểm soát |

Trên ca minh họa, **Remove Middle Man** dùng bằng cách **bỏ các getter forwarding** và bổ sung một `routeView()` có chủ đích. Nhưng **không** bỏ `requiresManualReview()`, vì đó là hành vi nghiệp vụ cấp Shipment chứ không phải getter được viết lại.

Không cần áp dụng nhiều pattern nếu chưa có rủi ro thực: một class có hai method chuyển tiếp rõ nghĩa và ổn định có thể đáng giữ nguyên.

## 8. Hợp đồng trước/sau phải được ghi rõ

Một bản refactor “đổi quyền truy cập” thường mang theo thay đổi mà unit test happy path chưa phát hiện.

| Khía cạnh | Trước trong ví dụ | Sau kỳ vọng |
| --- | --- | --- |
| Trình bày origin/destination | Qua ba wrapper Shipment | Qua `RouteReadView` |
| Chuỗi UI | `"VN -> TH | EXPRESS"` | **Không đổi** |
| Phân loại cross-border | `DeliveryRoute.crossesCountryBorder()` | Không đổi |
| Ngưỡng review | Cross-border và declared value **lớn hơn** 100.000 | Không đổi |
| Đúng 100.000 cents | Không review | Không đổi |
| 100.001 cents, cross-border | Cần review | Không đổi |
| Country codes đã chuẩn hóa | So sánh chuỗi chính xác | Không đổi |
| Dữ liệu nguồn | Snapshot hợp lệ, route bất biến | Giữ snapshot |
| Quyền sửa route từ caller | Không có setter public | View không cung cấp setter |
| I/O | Không có trong domain methods | Không thêm I/O ẩn |
| API public | Wrapper cũ có thể đã được dùng | Cần adapter/deprecation nếu consumer ngoài |
| Serialization | DTO do mapper quản lý | Không tự serialize domain class |

**Mấu chốt:** nếu đổi chữ ký public từ `shipment.routeOriginCountryCode()` sang `shipment.routeView().originCountryCode`, đây **không còn là refactoring giữ nguyên API bên ngoài**. Có thể giữ tương thích tạm thời, chuyển caller trong phạm vi quản lý hoặc version API theo chính sách.

### Dấu hiệu một thay đổi “nhìn sạch hơn” nhưng sai contract

- Xóa forwarding method từng **kiểm tra quyền** rồi trả reference raw cho caller.
- Getter cũ lấy snapshot một lần, method mới **truy vấn DB mỗi lần gọi**.
- Bản cũ trả tên quốc gia chuẩn hóa, bản mới trả raw code không được xử lý.
- Bản cũ ném lỗi rõ khi thiếu route, bản mới optional-chain và trả `undefined`.
- Delegate có setter bị lộ, dẫn đến trạng thái route thay đổi mà không qua validation.
- Public package consumer còn gọi method cũ nhưng đã bị xóa không có migration.
- View mới trả object mutable có cùng reference với cache được chia sẻ.
- Application service bị bỏ, khiến transaction hoặc audit không còn đúng thời điểm.

Những trường hợp này cần **test theo hợp đồng thực tế**, không chỉ so số dòng và số lớp.

## 9. Test Vitest: hành vi nghiệp vụ trước/sau và API mới

Các snippet ở phần 3–4 tạo hai phiên bản `ShipmentBefore` và `ShipmentAfter` cùng sử dụng `DeliveryRoute`. Điều đó giúp kiểm thử kết quả mà không phải ghi đè class cũ trong cùng module.

### 9.1. Fixture cho dữ liệu hợp lệ

```ts
import { describe, expect, it } from "vitest";

function shipmentRecord(
  origin: string,
  destination: string,
  declaredValueCents: number,
  level: ServiceLevel = "EXPRESS"
): ShipmentRecord {
  return {
    id: "SHP-101",
    declaredValueCents,
    route: {
      originCountryCode: origin,
      destinationCountryCode: destination,
      serviceLevel: level
    }
  };
}

const behaviorCases = [
  {
    origin: "VN",
    destination: "VN",
    declaredValueCents: 100_001,
    manualReview: false
  },
  {
    origin: "VN",
    destination: "TH",
    declaredValueCents: 100_000,
    manualReview: false
  },
  {
    origin: "VN",
    destination: "TH",
    declaredValueCents: 100_001,
    manualReview: true
  },
  {
    origin: "TH",
    destination: "VN",
    declaredValueCents: 200_000,
    manualReview: true
  }
] as const;
```

### 9.2. Kiểm tra hợp đồng nghiệp vụ độc lập

```ts
describe("Shipment review contract", () => {
  it.each(behaviorCases)(
    "$origin to $destination, declared=$declaredValueCents",
    ({ origin, destination, declaredValueCents, manualReview }) => {
      const record = shipmentRecord(
        origin, destination, declaredValueCents
      );

      const before = ShipmentBefore.restore(record);
      const after = ShipmentAfter.restore(record);

      expect(before.requiresManualReview()).toBe(manualReview);
      expect(after.requiresManualReview()).toBe(manualReview);
    }
  );

  it("giữ ngưỡng strict >, không đổi thành >=", () => {
    const atThreshold = shipmentRecord("VN", "TH", 100_000);
    const aboveThreshold = shipmentRecord("VN", "TH", 100_001);

    expect(
      ShipmentAfter.restore(atThreshold).requiresManualReview()
    ).toBe(false);
    expect(
      ShipmentAfter.restore(aboveThreshold).requiresManualReview()
    ).toBe(true);
  });
});
```

Các expected được viết từ **hợp đồng giả định**, không lấy từ chính implementation mới rồi so “sau bằng trước”. Nếu cả hai phiên bản cùng sai quy tắc, test có expected độc lập vẫn có cơ hội phát hiện.

### 9.3. Kiểm tra UI giữ giá trị, không lẫn trách nhiệm

```ts
describe("dispatch card compatibility", () => {
  it("giữ output từ các wrapper sang route view", () => {
    const record = shipmentRecord("VN", "TH", 100_001);

    expect(
      renderDispatchCardBefore(ShipmentBefore.restore(record))
    ).toBe("VN -> TH | EXPRESS");

    expect(
      renderDispatchCardAfter(ShipmentAfter.restore(record))
    ).toBe("VN -> TH | EXPRESS");
  });

  it("giữ service level Standard trong view", () => {
    const record = shipmentRecord(
      "TH", "SG", 20_000, "STANDARD"
    );
    const shipment = ShipmentAfter.restore(record);

    expect(shipment.routeView().serviceLevel).toBe("STANDARD");
    expect(renderDispatchCardAfter(shipment))
      .toBe("TH -> SG | STANDARD");
  });
});
```

Test UI dùng một **mẫu chuỗi độc lập**; việc đổi format, locale hoặc nhãn thị trường cần hợp đồng ở presentation layer. Không đưa logic render string vào `DeliveryRoute` chỉ vì nó có country codes.

### 9.4. Kiểm tra view không là đường sửa trạng thái

```ts
describe("RouteReadView encapsulation", () => {
  it("route exposed là immutable trong mô hình ví dụ", () => {
    const record = shipmentRecord("VN", "TH", 100_001);
    const shipment = ShipmentAfter.restore(record);
    const view = shipment.routeView();

    expect(view.originCountryCode).toBe("VN");
    expect(view.destinationCountryCode).toBe("TH");
    expect(Object.isFrozen(view)).toBe(true);

    // Reflect.set trả false thay vì lặng lẽ đổi getter readonly.
    expect(
      Reflect.set(view as object, "originCountryCode", "SG")
    ).toBe(false);

    expect(shipment.routeView().originCountryCode).toBe("VN");
    expect(shipment.requiresManualReview()).toBe(true);
  });

  it("record nguồn thay đổi không làm đổi route đã restore", () => {
    // Dùng một record mutable cục bộ để mô phỏng external mutation.
    const source = {
      id: "SHP-101",
      declaredValueCents: 100_001,
      route: {
        originCountryCode: "VN",
        destinationCountryCode: "TH",
        serviceLevel: "EXPRESS" as ServiceLevel
      }
    };
    const shipment = ShipmentAfter.restore(source);

    source.route.destinationCountryCode = "SG";

    expect(shipment.routeView().destinationCountryCode).toBe("TH");
    expect(shipment.requiresManualReview()).toBe(true);
  });
});
```

Test thứ hai chứng minh **route được khôi phục bằng cách sao chép string**, không phải chứng minh mọi nested object trong ứng dụng đều bất biến. Nếu Shipment trong hệ thống thật phải phản ánh **reroute đang diễn ra**, cần mô hình thay đổi route và cơ chế invalidation/reload đúng, không dùng kết quả snapshot này để khẳng định state luôn mới nhất.

Với TypeScript, `RouteReadView` khai báo các thuộc tính `readonly` để compiler ngăn assignment trong code được type-check, còn private fields và `Object.freeze` bảo vệ thêm ở runtime trong ví dụ. **Không xem đó là cơ chế phân quyền đối với caller không tin cậy**.

### 9.5. Test cả những method thực sự nên giữ trên facade

Một test chỉ đếm số forwarding method biến mất **không chứng minh** API mới đúng. Khi team muốn bỏ mọi method của Shipment, test `requiresManualReview()` tại đúng 100.000 và 100.001 sẽ bảo vệ quyết định rằng **caller không tự lặp lại policy** ở presentation hoặc controller.

Nếu thay vì gọi `requiresManualReview()`, UI viết:

```ts
// Phản ví dụ: caller tự lập lại policy Shipment.
const mustReview = shipment.routeView().crossesCountryBorder()
  && shipment.declaredValueCents > 100_000;
```

logic nghiệp vụ bị phân tán trở lại. **Loại trung gian dư thừa không có nghĩa buộc caller tự tái tạo tất cả quyết định.** Giữ hành vi có tên đúng nơi sở hữu dữ liệu hoặc policy.

## 10. API compatibility: loại Middle Man không nhất thiết xóa wrapper ngay

Nếu `ShipmentBefore.routeOriginCountryCode()` đã được publish ra một package mà client bên ngoài sử dụng, xóa method có thể là **breaking change**. Đối với TypeScript nội bộ kiểm soát toàn bộ caller, chuyển dần qua `routeView()` có thể đơn giản. Đối với package/public API, cần:

1. **Kiểm kê caller và hợp đồng đã phát hành**: TypeScript, JavaScript, plugin hoặc package khác.
2. Giới thiệu `routeView()`, công bố semantics và thời điểm tạo view.
3. Giữ method cũ như **compatibility surface có chủ đích** khi còn consumer, có `@deprecated` và đường thay thế.
4. Chuyển caller nội bộ trước, bổ sung API/contract test.
5. Xác nhận chính sách versioning và trạng thái consumer trước khi xóa.
6. Loại wrapper thật sự không cần nữa theo kế hoạch, không xóa theo giả định “không có internal references”.

### Adapter minh họa trong giai đoạn chuyển tiếp

```ts
class LegacyShipmentRouteAdapter {
  constructor(private readonly shipment: ShipmentAfter) {}

  /** @deprecated Dùng shipment.routeView().originCountryCode. */
  routeOriginCountryCode(): string {
    return this.shipment.routeView().originCountryCode;
  }

  /** @deprecated Dùng shipment.routeView().destinationCountryCode. */
  routeDestinationCountryCode(): string {
    return this.shipment.routeView().destinationCountryCode;
  }

  /** @deprecated Dùng shipment.routeView().serviceLevel. */
  routeServiceLevel(): ServiceLevel {
    return this.shipment.routeView().serviceLevel;
  }
}
```

Adapter này **cố ý vẫn có delegation**, vì trách nhiệm của nó là giữ hợp đồng tương thích trong một giai đoạn. Nó không phải mục tiêu cuối cùng nếu không còn consumer.

**Chú ý:** Tạo một class `LegacyShipmentRouteAdapter` mới **không tự giữ tương thích** nếu client hiện tại đã gọi những method đó **trên class `Shipment` cũ**. Trong một thư viện thực, có thể phải giữ method cũ ngay trên public class cho tới khi migration hoàn tất, hoặc cung cấp wrapper qua factory với hợp đồng đã được phê duyệt. Đừng quảng bá adapter ví dụ là giải pháp drop-in cho mọi API.

### Test adapter khi được dùng

```ts
it("adapter trả cùng route fields trong giai đoạn chuyển tiếp", () => {
  const shipment = ShipmentAfter.restore(
    shipmentRecord("VN", "TH", 120_000)
  );
  const legacy = new LegacyShipmentRouteAdapter(shipment);

  expect(legacy.routeOriginCountryCode()).toBe("VN");
  expect(legacy.routeDestinationCountryCode()).toBe("TH");
  expect(legacy.routeServiceLevel()).toBe("EXPRESS");
});
```

Việc cần làm thêm trong production là kiểm tra **caller thực tế dùng public signature nào**, cùng với contract runtime/serialization khi có JavaScript hoặc dữ liệu ngoài.

## 11. Khi delegate có I/O, authorization hoặc transaction

Bài toán phức tạp hơn nhiều nếu wrapper cũ không chỉ đọc vài string bất biến.

### 11.1. Lazy-loading delegate

Giả sử `shipment.getRouteOriginCountry()` trong ORM cũ tự tải relation đúng một lần. Bản mới `shipment.routeView().originCountryCode` nếu `routeView()` trả một proxy có thể gọi DB mỗi lần truy cập, gây N+1 queries trong bảng hàng nghìn Shipment.

Phải kiểm chứng:

- Getter cũ có eager/lazy loading và cache gì?
- Có query mới, query lặp hoặc mất cache không?
- Có đổi sync thành async hoặc ngược lại không?
- Ranh giới transaction và thời điểm I/O có thay không?
- Một vòng lặp qua nhiều Shipment có tăng số query không?
- Nếu query lỗi, lỗi xuất hiện ở call site nào?

Một read model/snapshot được repository tải đúng dữ liệu có thể an toàn hơn expose ORM entity. **Remove Middle Man không tự cải thiện hiệu năng**.

### 11.2. Quyền truy cập chi tiết

Một facade có thể chỉ cho caller đọc **thành phố giao nhận**, đồng thời ẩn số điện thoại và địa chỉ cụ thể. Nếu thay nó bằng `getCustomer()` trả cả object, caller có thể vô tình xem hoặc log PII. Quyết định interface hẹp **không chỉ là style** mà còn liên quan kiểm soát dữ liệu.

`Readonly<FullCustomer>` không che trường nhạy cảm, nó chỉ nói rằng caller không nên gán lại các property trong TypeScript. Để giảm quyền nhìn thấy, cần **projection/interface thực sự hạn chế dữ liệu xuất ra**, authorization và kiểm tra serialization phù hợp. TypeScript type erasure không phải security boundary.

### 11.3. Transaction và lệnh thay đổi trạng thái

Nếu wrapper hiện tại `shipment.cancel()` thực hiện validation, ghi database và phát event trong transaction, việc bỏ nó để caller gọi `shipment.order().setStatus(...)` là thay đổi trách nhiệm có nguy cơ. Đây có thể là **Facade/Use Case thực sự**, không phải Middle Man.

Giữ command có ý nghĩa khi nó bảo vệ:

- Bất biến và luật chuyển trạng thái.
- Authentication/authorization theo context.
- Transaction hoặc optimistic concurrency.
- Retry và idempotency có kiểm soát.
- Event emission/outbox và audit.
- Sự thống nhất lỗi đối với client.

Chỉ loại các **forwarding methods dư**, không xóa những điểm điều phối có hợp đồng thật.

### 11.4. Đối tượng sống lâu và state stale

Trong ví dụ, `routeView()` trả route được tạo khi khôi phục shipment. Nếu route thay đổi, view cũ có thể không cập nhật, và việc expose reference có thể giúp caller giữ snapshot quá lâu. Phải quyết định rõ:

- View biểu diễn **snapshot tại thời điểm đọc** hay **trạng thái live**?
- Có thể reroute, thay country, đổi service level không?
- Khi mutation hợp lệ, ai invalidate view hoặc cập nhật instance?
- Có bao nhiêu caller giữ reference qua transaction/job?
- Caller có cần version number hoặc giá trị `updatedAt` không?

Nếu vòng đời phức tạp, cung cấp **DTO snapshot với version** hoặc hành vi command/query đúng owner có thể tốt hơn direct delegate.

### 11.5. Thread safety và tính bất biến

Một singleton delegate chứa `currentTenantId` hay cache mutable dùng chung có thể rò trạng thái giữa request. Chỉ vì caller truy cập trực tiếp delegate hơn không có nghĩa nó đúng scope. Đánh giá request/session/process lifetime, ownership và test đồng thời, nhất là khi bắt đầu đưa delegate ra ngoài composition root.

## 12. Ma trận lựa chọn: bỏ, giữ hay thay hình thức ủy quyền?

| Tình huống thực tế | Hướng ứng viên | Điểm quyết định |
| --- | --- | --- |
| 20 getter chỉ chuyển tiếp field của một component bất biến | Expose read-only component/view và xóa dần getter | Caller thực sự muốn đọc component; API không bị phá |
| Chỉ có một method `order.canCancel()` ủy quyền policy | Có thể giữ | Tên diễn đạt quyết định cấp Order và ổn định với caller |
| Wrapper vừa map lỗi SDK cũ sang lỗi domain | Giữ Adapter/ACL | Đang dịch contract, không chỉ forwarding |
| Facade là entry point duy nhất bảo vệ auth/transaction | Giữ use case | Xóa sẽ làm rò trách nhiệm hệ thống |
| Getter chỉ trả object mutable gồm nhiều field | Encapsulate Field, snapshot hoặc interface hẹp | Không phá invariant hay quyền truy cập |
| UI cần DTO để vẽ bảng | Read model/projection | Không buộc domain class có mọi getter UI |
| Caller phải lần sâu qua object graph để lấy một Boolean | Hide Delegate / Move Method phù hợp | Tránh tái tạo Message Chains |
| Caller cần nhiều hoạt động thuộc một delegate ổn định | Cho nhận delegate qua capability interface | Giảm wrapper nhưng giới hạn surface |
| Public SDK có nhiều consumer chưa nâng cấp | Deprecation + compatibility adapter có thời hạn | Không breaking change bất ngờ |
| Thành phần được tải lazy từ DB | Repository query/view riêng khi cần | Không che chi phí I/O và N+1 |

Một kỹ thuật có thể **đúng trong package nội bộ** nhưng **không phù hợp ở public API**. Kết luận phải dựa trên phạm vi consumer và hợp đồng đã xác minh.

## 13. Workflow thực hành từ phát hiện đến kiểm chứng

```mermaid
flowchart TD
    A["Quan sát lớp có nhiều forwarding methods"] --> B["Kiểm kê caller, delegate, hợp đồng"]
    B --> C["Phân loại: chỉ forward hay có trách nhiệm thật?"]
    C --> D{"Có contract giá trị gia tăng?"}
    D -- "Có" --> E["Giữ facade/adapter/use case cần thiết"]
    D -- "Không/chưa thấy" --> F["Xem caller thực sự cần năng lực nào"]
    F --> G{"Delegate có an toàn để expose?"}
    G -- "Không" --> H["View hẹp, DTO snapshot hoặc behavior có nghĩa"]
    G -- "Có" --> I["Expose interface/read-only component phù hợp"]
    H --> J["Khóa contract bằng tests"]
    I --> J
    J --> K["Chuyển caller từng bước; giữ adapter khi cần"]
    K --> L["Kiểm tra invariant, lỗi, I/O, API"]
    L --> M{"Coupling giảm mà không làm lộ chi tiết?"}
    M -- "Chưa" --> N["Xem lại API boundary, quyền truy cập, ownership"]
    N --> F
    M -- "Có" --> O["Xóa wrapper đã hết consumer, ghi lại quyết định"]
```

### Bước 1 — Xem wrapper đang thực sự làm gì

Không chỉ nhìn method một dòng. Đọc **caller, comment về tương thích, test, middleware, override, instrumentation, error mapping** và hợp đồng phiên bản. Một wrapper có thể nhìn đơn giản nhưng chặn dữ liệu nhạy cảm hoặc giữ API stable.

### Bước 2 — Vẽ sơ đồ dependency và lý do thay đổi

Ghi lớp nào sở hữu data, logic và I/O. Một lớp vừa proxy `Route` vừa giữ policy Shipment không nhất thiết phải bỏ hoàn toàn. Tách **phần delegation trống** khỏi **hành vi mang nghĩa**.

### Bước 3 — Phát biểu nhu cầu của caller

“UI cần originCountryCode, destinationCountryCode, serviceLevel” khác với “use case cần biết shipment có phải review không”. Nhu cầu đầu thích hợp với `RouteReadView` hoặc DTO; nhu cầu sau thích hợp với method/policy có tên.

### Bước 4 — Đánh giá độ ổn định và bảo mật của delegate

Có mutable fields, lazy relation, secret, token, ownership nội bộ, transaction handle hoặc policy per-tenant không? Nếu có, không expose raw object. Chọn một interface/năng lực **ít quyền nhất** hoặc snapshot.

### Bước 5 — Viết test hợp đồng trước

Ghi kết quả, boundary, trường hợp dữ liệu thiếu, mutation, side effects và trình tự I/O của wrapper hiện hữu. Test tất cả public API quan trọng và các caller có rủi ro. Nếu có bug cũ, tách sửa bug khỏi refactor.

### Bước 6 — Tạo API mới có mục tiêu

Có thể là `routeView()`, `routeSummary()`, `currentRoute(): RouteReadView`, hoặc đưa dependency route tới caller qua composition root. Đặt tên theo ý định; không thêm `getInnerThing()` nếu vẫn làm caller hiểu object graph không cần thiết.

### Bước 7 — Chuyển caller có kiểm soát

Chuyển một luồng đọc đơn giản trước, test và so sánh. Những phương thức có hợp đồng nghiệp vụ giữ nguyên. Đối với client bên ngoài, thêm deprecation/versioning và kế hoạch chuyển thay vì xóa đột ngột.

### Bước 8 — Bảo vệ invariant sau khi mở delegate

Test không thể sửa route qua API mới, không bị lộ dữ liệu nhạy cảm, không đổi thời điểm load hoặc number of queries, không làm trạng thái cached stale. TypeScript `readonly` chỉ là một phần, phải xem runtime và serialization.

### Bước 9 — Kiểm tra coupling và hiểu biết của caller

Sau refactor, caller có cần biết nhiều hơn về implementation của Shipment/DB không? Nếu chuyển từ 20 getter sang `shipment.getEverything().route.internalX`, có thể đã tạo **Message Chains** thay vì cải thiện. Tìm một API phù hợp hơn.

### Bước 10 — Đo tác động bằng kịch bản thay đổi

Thử ba câu hỏi:

- Thêm `transportMode` vào DeliveryRoute: phải đổi Shipment không, hay caller có thể dùng contract của Route?
- Đổi chính sách `requiresManualReview`: có phải sửa UI hay chỉ policy owner?
- Đổi storage schema hoặc ORM: có ảnh hưởng caller không, hay chỉ mapper/repository?

Một thiết kế tốt **giảm số lý do khiến các lớp phải thay đổi cùng nhau**, không chỉ làm số method ít đi.

## 14. Phản ví dụ: bỏ Middle Man tạo một Message Chain mới

Giả sử có một API ban đầu:

```ts
// Caller chỉ cần một quyết định đã được domain owner xác nhận.
const eligible = shipment.canUseExpressDelivery();
```

Nếu người refactor xóa method này để dùng:

```ts
// Phản ví dụ: caller biết nhiều chi tiết bên trong hơn.
const eligible = shipment.routeView().serviceLevel === "EXPRESS"
  && shipment.declaredValueCents <= 100_000;
```

thì caller đã tự tạo lại **một chính sách giả định** bằng hai field. Nếu `canUseExpressDelivery` thật sự bao gồm quyền, vùng, gói hàng, thời gian hoặc hợp đồng khách hàng, đoạn code mới có thể sai ngay. Ngoài ra, cùng điều kiện có thể được sao chép ở nhiều controller, tạo Duplicate Code và Shotgun Surgery.

**Nhãn “middle man” không áp lên một method chỉ vì nó gọi component khác**. Một method có tên là quyết định nghiệp vụ ở ranh giới ổn định có thể cần giữ, ngay cả khi implementation bên trong đơn giản.

### Khi getter có thể là một contract công khai có chủ đích

`customer.emailForReceipt()` có thể chỉ trả một giá trị từ `profile.contact.email`, nhưng nó ngụ ý một **địa chỉ được phép dùng cho biên nhận**, có thể chứa validation hoặc quyền nhận thông báo theo chính sách. Đổi thành `customer.profile.contact.email` khiến caller tự chọn địa chỉ hoặc quên quy tắc bảo mật.

Ngược lại, một getter `order.getOrderId()` chỉ trả ID immutable có thể hoàn toàn hợp lệ, không cần refactor chỉ vì một dòng. **Một ít delegation không tạo thành vấn đề đáng ưu tiên** nếu không có rủi ro bảo trì thực.

## 15. Các bẫy hay gặp

### 15.1. Xóa mọi wrapper khi thấy một dòng

Một wrapper có thể là điểm **logging, auth, deprecation, lazy loading, fallback hoặc chuẩn hóa lỗi**. Đọc implementation và contract; test là bằng chứng, không chỉ dấu hiệu code ngắn.

### 15.2. Trả delegate mutable thay vì view giới hạn

Caller trực tiếp gán state, bypass invariant và làm lệch cache. Chọn immutable value, read-only interface, snapshot hoặc method command có nghĩa; quyền compile-time không thay quyền runtime.

### 15.3. Dùng `Readonly` để che mọi bí mật

`Readonly<InternalUser>` vẫn chứa secret hoặc trường riêng tư ở runtime nếu object thực được trả. TypeScript chỉ thay khả năng gán khi type-check, không cắt dữ liệu. Với dữ liệu nhạy cảm, tạo **projection mới** chỉ gồm field được phép xem.

### 15.4. Bắt UI dựng domain method không cần thiết

Một UI chỉ cần danh sách field hiển thị từ DTO không nhất thiết phải gọi domain facade từng field. Một query/read model phù hợp có thể ít coupling hơn và hiệu quả hơn.

### 15.5. Xóa use case chỉ vì nó gọi một service khác

Một method application service có thể quản lý transaction, retry, auth, mapping lỗi hoặc boundary giữa packages. Nếu bỏ nó, controller nhận trách nhiệm không thuộc mình.

### 15.6. Giữ adapter vĩnh viễn mà không có lý do

Nếu public consumer đã chuyển và không còn hợp đồng tương thích, adapter chỉ forwarding có thể trở thành Middle Man thật. Cần owner, tiêu chí ngừng và evidence trước khi xóa. Không giữ code cũ chỉ vì “có thể một ngày cần”.

### 15.7. Tạo view quá rộng để “sau này khỏi sửa”

Một `RouteEverythingView` chứa cả internal IDs, ORM metadata, mutable stops, pricing cache, credentials là **bề mặt API quá rộng**. Nó tăng coupling và có thể lộ dữ liệu. Bắt đầu từ năng lực caller thật sự cần, mở rộng có kiểm soát khi có use case.

### 15.8. Bỏ qua object identity và thay đổi sau restore

Caller giữ `routeView()` rất lâu; route được reroute trong Shipment hoặc ở database nhưng view không được cập nhật. Phải xác định snapshot/live, ownership mutation và versioning. Nếu cần dữ liệu hiện hành, gọi query được quản lý thay vì giả một reference luôn mới.

### 15.9. Che N+1 sau một phương thức “đọc”

Một view method có thể kích hoạt lazy load; calling hàng loạt tạo nhiều truy vấn. Test ORM query count và transaction ở phạm vi tích hợp khi cần.

### 15.10. Tối ưu theo số lớp hoặc dòng code

Loại ba wrapper nhưng tạo một interface lớn gấp đôi, nhiều adapter và vòng dependency mới có thể **không** cải thiện bảo trì. Đánh giá theo lý do thay đổi, ranh giới và hiệu quả đo được.

## 16. Các chỉ số và bằng chứng hữu ích

| Tín hiệu | Hỗ trợ quyết định | Không kết luận được |
| --- | --- | --- |
| Tỉ lệ method chỉ forwarding | Tìm ứng viên Middle Man | 100% forwarding luôn là lỗi |
| Số lần thay delegate buộc sửa wrapper | Coupling và chi phí duy trì | Mọi thay đổi wrapper đều không có ích |
| Số caller cần ba hay nhiều getter cùng component | Caller có thể cần view/component | Trực tiếp expose raw object luôn an toàn |
| Số public API consumer chưa migrate | Chi phí tương thích | Không thấy caller nội bộ nghĩa là có thể xóa |
| Số lần bypass invariant sau expose mutable state | Rủi ro của Remove Middle Man | Bất kỳ reference sharing đều sai |
| Số method nghiệp vụ chuyển từ owner sang UI | Rủi ro Feature Envy/Shotgun Surgery | Mọi điều kiện ở UI đều bất hợp lý |
| Số query per use case | Rủi ro lazy-loading/N+1 | Hide Delegate tự gây query |
| Số regression về serialization hoặc auth | Bằng chứng ranh giới bị phá | Test unit đủ bao phủ security/persistence |
| Thời gian review khi thay route | Mức dễ hiểu của API | Ít phút hơn luôn là thiết kế tốt |
| Số dependency hoặc vòng phụ thuộc mới | Khả năng coupling tăng | Mọi dependency đều xấu |

**Không đặt KPI “loại sạch tất cả method forwarding”.** Một API ổn định có thể cần một số lớp chuyển tiếp, nhất là tại ranh giới public, auth hoặc giao thức bên ngoài. Thành công là **caller hiểu đúng năng lực cần dùng, các bất biến và hợp đồng được bảo vệ, và chi phí thay đổi thực sự giảm**.

## 17. Bài tập vận dụng

### Bài tập A — Ba getter forwarding

`Shipment` có `originCountryCode()`, `destinationCountryCode()` và `serviceLevel()`, mỗi method chỉ trả giá trị của `DeliveryRoute`. Một màn hình dùng cả ba. Bạn cân nhắc API gì để bớt Middle Man?

*Gợi ý:* Nếu route bất biến và dữ liệu được phép công khai, có thể trả `RouteReadView` hẹp hoặc snapshot; UI làm việc với component phù hợp. Đừng trả raw route mutable hoặc expose ORM relation chỉ để giảm getter.

### Bài tập B — Một method forwarding nhưng có ý nghĩa

`Shipment.requiresManualReview()` chỉ gọi `reviewPolicy.evaluate(shipment)`. Reviewer muốn xóa vì “một dòng gọi delegate”. Điều gì cần xác minh?

*Gợi ý:* Nó có phải một **câu hỏi nghiệp vụ ổn định** của Shipment/use case? Có che context và quyền hợp lệ không? Giữ method có nghĩa khi nó bảo vệ contract, dù implementation chỉ forward.

### Bài tập C — Interface readonly có đủ an toàn không?

Một interface `ReadonlyCustomer` chứa `email`, `phone`, `accessToken` và `passwordHash`. API trả object thực nhưng đánh dấu tất cả field `readonly`. Có đạt mục tiêu “không lộ chi tiết” không?

*Gợi ý:* Không. Readonly chỉ ngăn gán khi type-check, không loại field nhạy cảm ở runtime. Cần projection/DTO chỉ chứa dữ liệu được phép, auth và contract test.

### Bài tập D — Wrapper có lazy load

Một wrapper cũ `shipment.routeCode()` đọc từ cache đã được nạp trong query ban đầu. Sau khi expose `shipment.routeView()`, mỗi lần gọi kéo thêm một ORM lazy query. Điều gì cần đo?

*Gợi ý:* Số query, N+1, thời điểm load, transaction, lỗi và performance trên use case thực. Có thể cần fetch/batch projection thay vì trả ORM proxy.

### Bài tập E — API public chưa thể xóa

Một package phát hành `Shipment.routeOriginCountryCode()` cho client JavaScript bên ngoài. TypeScript app nội bộ đã chuyển sang `routeView()`; search trong repo không thấy caller cũ. Có thể xóa ngay không?

*Gợi ý:* Chưa đủ. Kiểm kê contract public, phiên bản consumer, deprecation và versioning. Giữ wrapper có chủ đích tới khi tiêu chí migration được đáp ứng.

### Bài tập F — Bỏ một facade làm mất authorization

`DocumentFacade.download(id)` kiểm tra quyền rồi gọi `storage.read(id)`. Reviewer muốn controller gọi thẳng `storage.read(id)`. Đó có phải Remove Middle Man hợp lý?

*Gợi ý:* Không nếu quyền truy cập bị bỏ. Facade là một security/use-case boundary. Nếu muốn đổi cấu trúc, phải giữ authorization và test người dùng hợp lệ/không hợp lệ.

### Bài tập G — Middle Man đối lập với Message Chains

Bỏ `order.customerEmail()` rồi cho UI đọc `order.customer.profile.contact.email`. Ở ba UI, mọi nơi phải sửa khi cấu trúc profile đổi. Tình huống này nên ưu tiên gì?

*Gợi ý:* Caller chỉ cần **địa chỉ email dùng cho mục đích cụ thể**, có thể giữ hành vi có nghĩa hoặc tạo read model. Không loại delegation chỉ để tạo chain sâu và Shotgun Surgery.

### Bài tập H — Thành phần có thể mutable

`Order.getItems()` trả trực tiếp mảng mutable. Caller dùng `push()` và bypass validation. Bạn sẽ thay API thế nào?

*Gợi ý:* Có thể cung cấp snapshot `itemsView()` hoặc `ReadonlyArray` với thực thi bất biến phù hợp, và command `addItem` bảo vệ invariant. Readonly shallow không đủ nếu phần tử còn mutable.

### Bài tập I — Hai lý do thay đổi độc lập

`Shipment` chứa các wrapper về tuyến, giá bảo hiểm và tracking của carrier. Route thay đổi thường nhưng price policy do một team khác quản lý. Có nên gom cả thành `ShipmentDetailsFacade` vì caller chỉ muốn một object?

*Gợi ý:* Coi chừng Large Class/Middle Man mới. Phân chia capability hoặc view theo use case; để policy độc lập có owner riêng và chỉ phối hợp ở boundary phù hợp.

### Bài tập J — Test nào chứng minh refactor tốt hơn?

Một PR xóa mười forwarding method, thêm một `getDelegate()` và test output tương đương. Sau đó các controller truy cập `delegate.internal.state`. Test vẫn xanh. Thiếu bằng chứng gì?

*Gợi ý:* Phải kiểm tra coupling và invariant, không chỉ output. Xem caller có biết nhiều chi tiết implementation hơn không, có đường mutate không, có tạo Message Chains hoặc giảm auth/validation không, và việc thay delegate có còn gây sửa lan rộng?

### Phiếu review Remove Middle Man

```text
Ứng viên:              ShipmentBefore route forwarding methods
Dấu hiệu:              Origin/destination/serviceLevel chỉ delegate
Caller thực tế:        Dispatch card cần thông tin tuyến để hiển thị
Hành vi có nghĩa:      requiresManualReview() kết hợp route + value
Nơi sở hữu dữ liệu:    DeliveryRoute
Nơi sở hữu policy:    Shipment hoặc policy miền tương ứng
Delegate mutable?:    Không trong ví dụ; primitive + frozen instance
API đề xuất:           routeView(): RouteReadView
Không expose:          Mutable route record, repository, ORM state, secret
Hợp đồng kết quả:      "VN -> TH | EXPRESS", strict > 100000
Contract cần giữ:      Cùng label, review, error, serialization/permissions
Public consumer:       Kiểm kê; giữ adapter/deprecation nếu cần
Rủi ro:                Live vs snapshot, lazy load, N+1, API breaking
Test:                  Kết quả trước/sau, boundary, immutable view
Thành công:            Ít wrapper rỗng, không tái tạo policy ở caller
Không làm:             Không công khai toàn bộ object graph
```

## Ghi nhớ

**Cân nhắc để bên gọi tiếp cận thành phần phù hợp mà không lộ chi tiết quá mức.** Middle Man đáng xử lý khi một lớp chỉ sao chép hàng loạt lời gọi của delegate, khiến thay đổi phải đi qua hai bề mặt API mà không có giá trị rõ. Có thể dùng **Remove Middle Man**, **Inline Method** hoặc mở một **read-only capability/view** phù hợp để giảm chuyển tiếp. Nhưng **đừng** để caller sửa state, xem dữ liệu nhạy cảm, biết ORM hay tự lặp chính sách nghiệp vụ. Giữ những phương thức ủy quyền có **ý nghĩa và hợp đồng thật**, như hành vi miền, Adapter tương thích, Facade bảo vệ authorization hay Application Service quản lý transaction. Dựa vào **caller thực tế, trách nhiệm, test hợp đồng, API compatibility, I/O và chỉ số coupling** để quyết định. Refactoring tốt không xóa mọi tầng trung gian, mà đặt **đường tiếp cận đúng cấp độ, bảo vệ encapsulation và giúp từng thành phần thay đổi độc lập hơn**.
