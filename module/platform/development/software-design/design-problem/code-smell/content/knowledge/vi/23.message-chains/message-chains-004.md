# Ẩn việc điều hướng bằng hành vi có ý nghĩa tại đối tượng phù hợp

> **Chương:** Chuỗi lời gọi  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng rủi ro trách nhiệm và bảo trì bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một đoạn code như `shipment.deliveryPlan.route.destination.address.countryCode` có vẻ chỉ là truy cập dữ liệu. Nhưng nếu nhiều caller phải lần qua **cùng một chuỗi đối tượng** để quyết định cùng một điều, họ đang phải hiểu cấu trúc nội bộ vượt quá trách nhiệm của mình. Khi `deliveryPlan` đổi thành `fulfillmentPlan`, `route` được gói trong một đối tượng khác, hoặc `destination.address` thay định dạng, nhiều nơi không liên quan tới vận hành tuyến đường cũng có thể phải sửa.

Đây là dấu hiệu của code smell **Message Chains** (chuỗi lời gọi): một đối tượng muốn hoàn thành công việc nhưng phải yêu cầu đối tượng khác trả đối tượng tiếp theo, rồi đi sâu qua nhiều tầng để lấy dữ liệu hay gọi hành vi. Mối nguy không nằm ở số dấu chấm `.`, mà ở **sự phụ thuộc của caller vào cấu trúc điều hướng**, thứ vốn có thể thay đổi độc lập với nhu cầu của caller.

Một hướng refactoring quan trọng là **Hide Delegate**: thay vì buộc caller biết đường đi `a.b.c.d`, cho caller hỏi **một hành vi có nghĩa** ở nơi có trách nhiệm. Khi hành vi thực sự dùng dữ liệu thuộc object sâu bên trong, có thể kết hợp **Move Method** để đặt quy tắc tại owner, rồi chỉ dùng một phương thức ủy quyền hẹp ở ranh giới phù hợp.

Tuy nhiên, **không xóa mọi chuỗi truy cập theo công thức**. DTO/read model được thiết kế để duyệt, builder/fluent API và các phép biến đổi dữ liệu có thể dùng chain rất rõ ràng. Một wrapper như `getA().getB().getC()` được đổi thành `getC()` mà không nói lên ý định đôi khi chỉ chuyển sự phụ thuộc ẩn sang một nơi khác; quá nhiều wrapper lại tạo smell **Middle Man**.

Sau bài học, bạn có thể:

- Phân biệt chuỗi điều hướng đang **lộ cấu trúc nội bộ** với chain hợp lệ của DTO, query builder và fluent API.
- Tìm **hành vi hoặc câu hỏi nghiệp vụ** thật sự ở phía sau việc caller đi sâu qua object graph.
- Chọn owner đúng cho quy tắc, áp dụng **Move Method** nếu cần và **Hide Delegate** tại API mà caller đang dùng.
- Tránh đưa policy sai chỗ hoặc tạo một lớp chỉ chuyển tiếp hàng chục getter.
- Giữ hợp đồng về dữ liệu thiếu, kết quả, ngoại lệ, mutation, I/O và identity sau refactoring.
- Viết characterization test và test caller để chứng minh thay đổi cấu trúc bên trong không làm các consumer sai.
- Đánh giá cải thiện bằng coupling, lý do thay đổi, số điểm chịu ảnh hưởng và khả năng đọc hiểu, không chỉ đếm độ dài chuỗi.

## 1. Message Chains bắt đầu khi nào?

Một chain thường có hình dạng:

```ts
const code =
  shipment.deliveryPlan.route.destination.address.countryCode;
```

Caller cần một `countryCode` nhưng phải biết cả **deliveryPlan → route → destination → address**. Nếu caller chỉ đang in một trường từ DTO ở ranh giới serialization, đây chưa chắc là smell. Nếu một use case cần biết **tuyến có đi qua biên giới quốc gia hay không**, rồi tự lấy cả điểm xuất phát và điểm đến để so sánh, nó đang mang theo hiểu biết về cấu trúc và quy tắc vốn có thể thuộc về đối tượng tuyến đường.

### Điều cần phân biệt

| Biểu hiện | Câu hỏi | Kết luận ban đầu |
| --- | --- | --- |
| `order.customer.profile.address.city` chỉ dùng khi render một DTO | DTO có cố ý công khai cấu trúc này không? | Có thể là navigation hợp lệ |
| Nhiều service dùng `shipment.plan.route.origin.address.countryCode` và `destination...` | Có một quyết định chung về tuyến đường không? | Ứng viên Message Chains/Feature Envy |
| `builder.where(...).orderBy(...).limit(...)` | Đây có phải fluent API có hợp đồng riêng không? | Không phải Message Chains chỉ vì nhiều `.` |
| `promise.then(...).catch(...).finally(...)` | Đây là pipeline xử lý Promise có chủ đích không? | Thường không cần Hide Delegate |
| `user.getAccount().getTier().getBenefit().apply(order)` | Ai sở hữu quyết định áp dụng quyền lợi? | Cần đọc chính sách và vòng đời |
| `customer?.profile?.address?.countryCode ?? "VN"` | Có đang lặng lẽ giả định dữ liệu thiếu là Việt Nam không? | Nguy cơ đổi hợp đồng/fallback, cần điều tra |
| `repository.findById(...).then(...)` | Đây là async chain hay điều hướng object graph? | Hai vấn đề khác nhau |

**Không có ngưỡng cố định** như “ba dấu chấm là code smell”. Một chuỗi hai bước lặp ở 20 caller có thể gây nhiều Shotgun Surgery hơn một chuỗi năm bước chỉ xuất hiện trong một mapper đọc dữ liệu.

### Nguyên tắc Law of Demeter và giới hạn thực hành

Law of Demeter thường được diễn giải là **chỉ nói chuyện với những đối tượng gần mình**, tránh đi sâu vào “bạn của bạn của bạn”. Nguyên tắc này giúp giảm coupling, nhưng không phải một linter tuyệt đối.

- Một object có thể cần truy cập **giá trị đầu vào hoặc DTO mà hợp đồng cho phép**.
- Một collection pipeline `items.map(...).filter(...)` không nhất thiết thể hiện rò rỉ mô hình miền.
- Một bước chuyển tiếp có tên rõ, ổn định và hữu ích có thể tốt hơn nhiều getter sâu.
- Cố che mọi trường trong mảng hoặc bản ghi có thể sinh ra **boilerplate và Middle Man**.

Mục tiêu là **tối thiểu hóa kiến thức không cần thiết** mà một consumer phải mang về cách dữ liệu được tổ chức bên trong.

## 2. Hai kỹ thuật khác nhau: Hide Delegate và Move Method

Dễ nhầm việc **ẩn đường đi** với việc **di chuyển quy tắc**.

**Move Method** đặt một quy tắc ở object sở hữu dữ liệu, bất biến hoặc lý do thay đổi. Ví dụ: để biết tuyến đi qua hai quốc gia khác nhau hay không, `DeliveryRoute` sở hữu điểm xuất phát và điểm đến nên có thể sở hữu `crossesCountryBorder()`.

**Hide Delegate** cho một caller một điểm giao tiếp gần và ổn định hơn, ví dụ `shipment.crossesCountryBorder()`, thay vì bắt caller truy cập `shipment.deliveryPlan.route.crossesCountryBorder()`. `Shipment` có thể **ủy quyền** tới `DeliveryRoute` mà không nhân đôi công thức so sánh.

| Câu hỏi | Move Method | Hide Delegate |
| --- | --- | --- |
| Vấn đề chính | Quy tắc đang ở sai owner | Caller biết quá nhiều đường điều hướng |
| Thay đổi chính | Đưa hành vi tới nơi sở hữu dữ liệu | Đưa API có nghĩa tới đối tượng caller trực tiếp biết |
| Vị trí quy tắc | Object có bất biến/logic thực | Không nhất thiết ở facade; facade có thể gọi owner |
| Rủi ro lạm dụng | Biến owner thành God Class nếu chuyển cả I/O | Tạo Middle Man nếu chỉ forwarding getter hàng loạt |
| Bằng chứng phù hợp | Phương thức đọc/ghi nhiều trường của object khác, cùng lý do thay đổi | Nhiều caller lặp đường đi sâu, cấu trúc đổi khiến sửa lan rộng |
| Kiểm thử | Bất biến và kết quả trên owner mới | Hợp đồng caller không đổi khi đường đi bên trong thay |

Một giải pháp tốt có thể dùng **cả hai**, nhưng chỉ thêm tầng ủy quyền khi có ích: ví dụ caller của Shipment có một câu hỏi phổ biến và ổn định về Shipment, còn phép so sánh quốc gia thực sự thuộc Route.

## 3. Ca nghiên cứu: nhiều caller tự đi sâu vào tuyến giao hàng

Giả sử một hệ thống theo dõi shipment. Một record từ persistence/API có cấu trúc:

```text
ShipmentRecord
└── deliveryPlan
    └── route
        ├── origin
        │   └── address
        │       └── countryCode
        └── destination
            └── address
                └── countryCode
```

Hệ thống đang cần trả lời câu hỏi **tuyến có đi từ quốc gia này sang quốc gia khác không?** Trong ví dụ, câu trả lời **chỉ** phụ thuộc hai mã quốc gia đã được chuẩn hóa. Điều đó **không đồng nghĩa** shipment bắt buộc có chứng từ hải quan, phí quốc tế hay phải qua kiểm tra thủ công; các quy tắc này có chính sách riêng, tùy khu vực và loại hàng.

### 3.1. Hợp đồng và dữ liệu giả định

Trong ví dụ:

- `countryCode` là mã quốc gia hai chữ cái, **đã được validate và chuẩn hóa viết hoa ở ranh giới dữ liệu**.
- `origin.address.countryCode !== destination.address.countryCode` nghĩa là **tuyến qua biên giới quốc gia**.
- Nếu hai mã bằng nhau, tuyến được phân vào nhóm `same-country`, không suy luận thêm về quyền vận chuyển hoặc lãnh thổ hải quan.
- DTO `ShipmentRecord` là snapshot đầy đủ, không có trường `null` hoặc `undefined` trong phạm vi ca này.
- Các caller cần **nhóm tuyến** hoặc **nhãn hiển thị**; không cần biết các tầng `deliveryPlan`, `route`, `address`.
- Ví dụ không có I/O trong phép kiểm tra biên giới; việc tải record từ DB là trách nhiệm ngoài domain object.

Các giả định này cần được xác minh với hệ thống thật. **Nếu record thiếu route hoặc country code có thể rỗng**, cách xử lý phải được quyết định theo hợp đồng, không lén lấy giá trị mặc định trong refactoring.

### 3.2. Kiểu TypeScript của dữ liệu trước refactoring

```ts
type AddressRecord = Readonly<{
  countryCode: string;
  city: string;
}>;

type StopRecord = Readonly<{
  address: AddressRecord;
}>;

type RouteRecord = Readonly<{
  origin: StopRecord;
  destination: StopRecord;
}>;

type DeliveryPlanRecord = Readonly<{
  route: RouteRecord;
  carrierCode: string;
}>;

type ShipmentRecord = Readonly<{
  id: string;
  deliveryPlan: DeliveryPlanRecord;
}>;
```

`Readonly<T>` trong TypeScript bảo vệ **các thuộc tính trực tiếp** ở compile time, không làm đóng băng toàn bộ object graph tại runtime. Chúng ta tạm coi repository trả **snapshot ổn định, hợp lệ** trong thời gian use case xử lý. Nếu có mutation bất đồng bộ hoặc mutable nested objects được chia sẻ, cần kiểm chứng khác.

### 3.3. Trước: các caller lặp cùng chuỗi

```ts
function shipmentRouteBadgeBefore(record: ShipmentRecord): string {
  const originCountry =
    record.deliveryPlan.route.origin.address.countryCode;
  const destinationCountry =
    record.deliveryPlan.route.destination.address.countryCode;

  return originCountry === destinationCountry
    ? "Cùng quốc gia"
    : "Qua biên giới";
}

function analyticsRouteBucketBefore(
  record: ShipmentRecord
): "same-country" | "cross-border" {
  const from = record.deliveryPlan.route.origin.address.countryCode;
  const to = record.deliveryPlan.route.destination.address.countryCode;

  return from === to ? "same-country" : "cross-border";
}

function routeDiffersByCountryBefore(record: ShipmentRecord): boolean {
  return record.deliveryPlan.route.origin.address.countryCode
    !== record.deliveryPlan.route.destination.address.countryCode;
}
```

Ba nơi đều biết **đường đi vào cùng các field** và đều diễn giải cùng một mối quan hệ. Nếu ngày mai `DeliveryPlanRecord` chuyển `route` vào `routing.selectedRoute`, cần chỉnh cả ba caller. Nếu một caller đổi điều kiện thành so sánh tên thành phố thay vì mã quốc gia, các báo cáo có thể không còn nhất quán.

Sự trùng lặp nằm ở **kiến thức điều hướng và phân loại tuyến**, không phải việc ba caller trả ba loại kết quả giống hệt nhau. Nhãn giao diện và mã phân tích vẫn có lý do thay đổi khác nhau; ta không cần đưa toàn bộ UI và analytics vào một domain class.

### 3.4. Ma trận trách nhiệm trước thay đổi

| Câu hỏi/hành vi | Field dùng | Caller đang làm | Nơi sở hữu phù hợp |
| --- | --- | --- | --- |
| Hai đầu tuyến có khác mã quốc gia? | `route.origin.address.countryCode`, `route.destination...` | Tự so sánh | `DeliveryRoute` |
| Shipment này có tuyến qua biên giới? | Chính route mà shipment đang chọn | Phải đi sâu qua plan và route | Có thể là facade `Shipment.crossesCountryBorder()` |
| Nhãn giao diện bằng tiếng Việt | Kết quả phân loại + locale/copywriting | Tự so sánh rồi đặt label | Presentation layer |
| Nhóm analytics `cross-border` | Kết quả phân loại + schema báo cáo | Tự so sánh rồi đặt bucket | Analytics adapter |
| Lưu/đọc `ShipmentRecord` | DTO, DB schema | Không có trong ba hàm | Repository/mapper |
| Chứng từ hải quan có bắt buộc? | Tuyến + loại hàng + chính sách | Chưa được định nghĩa trong ví dụ | Policy/use case có hợp đồng riêng |

**Chọn owner theo quyết định, không theo tên biến:** Route sở hữu dữ liệu hai đầu tuyến. Shipment là API gần caller và biết tuyến đang được sử dụng. Presentation/analytics sở hữu **cách biểu diễn** kết quả ấy, không sở hữu công thức so sánh mã quốc gia.

## 4. Sau: đặt quy tắc ở Route, ẩn đường đi qua Shipment

Một refactoring có thể giữ `ShipmentRecord` cho ranh giới storage, đồng thời tạo **domain objects** chỉ chứa hành vi cần thiết. Không cần lặp toàn bộ cây `DeliveryPlan → Stop → Address` trong domain nếu mục tiêu chỉ là trả lời một câu hỏi có nghĩa.

### 4.1. Move Method: DeliveryRoute sở hữu phép so sánh

```ts
class DeliveryRoute {
  private constructor(
    private readonly originCountryCode: string,
    private readonly destinationCountryCode: string
  ) {}

  static restore(record: RouteRecord): DeliveryRoute {
    return new DeliveryRoute(
      record.origin.address.countryCode,
      record.destination.address.countryCode
    );
  }

  crossesCountryBorder(): boolean {
    return this.originCountryCode !== this.destinationCountryCode;
  }
}
```

`DeliveryRoute` sở hữu hai giá trị cần cho phép kiểm tra. Phương thức `crossesCountryBorder()` mô tả **câu hỏi miền**, không phải thao tác “lấy origin, rồi lấy address”.

Tại đây, `restore()` tin các mã quốc gia đã chuẩn hóa. Nó **không tự validate dữ liệu không tin cậy** và không xử lý missing record; đây là tiền điều kiện đã công bố của ví dụ. Việc bổ sung validation hoặc chuẩn hóa mới trong `restore()` là thay đổi hợp đồng cần test riêng.

### 4.2. Hide Delegate: Shipment cung cấp một hành vi có nghĩa cho caller

```ts
class Shipment {
  private constructor(
    readonly id: string,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): Shipment {
    return new Shipment(
      record.id,
      DeliveryRoute.restore(record.deliveryPlan.route)
    );
  }

  crossesCountryBorder(): boolean {
    return this.route.crossesCountryBorder();
  }
}
```

Phương thức `Shipment.crossesCountryBorder()` là một **delegating method**, nhưng **có ý nghĩa**: caller đang làm việc với Shipment có thể hỏi “tuyến của shipment này có qua biên giới quốc gia không?” mà không phải biết `route` nằm trong `deliveryPlan` hay được trích ra ở đâu.

Nó **không sao chép** công thức so sánh quốc gia; nơi thực thi quy tắc vẫn là `DeliveryRoute`. Nếu object graph thay đổi, chỉ phần dựng/mapping route (hoặc implementation facade khi cần) phải biết cấu trúc mới.

Nếu thực tế caller đã trực tiếp có `DeliveryRoute` và không quan tâm Shipment, có thể gọi `route.crossesCountryBorder()` ngay. **Không nhất thiết thêm wrapper Shipment cho mọi lời gọi**.

### 4.3. Các caller sau refactor còn biết những gì?

```ts
function shipmentRouteBadge(shipment: Shipment): string {
  return shipment.crossesCountryBorder()
    ? "Qua biên giới"
    : "Cùng quốc gia";
}

function analyticsRouteBucket(
  shipment: Shipment
): "same-country" | "cross-border" {
  return shipment.crossesCountryBorder()
    ? "cross-border"
    : "same-country";
}

function routeDiffersByCountry(shipment: Shipment): boolean {
  return shipment.crossesCountryBorder();
}
```

Trong ví dụ này, `routeDiffersByCountry` là helper tương thích nếu một caller cũ cần tên hàm riêng; sau khi chuyển hết caller và xem xét API công khai, có thể không cần wrapper đó. **Không giữ ba tầng chuyển tiếp vô nghĩa** chỉ vì bản cũ có ba nơi sử dụng.

Hai caller thực sự có trách nhiệm khác nhau:

- **Presentation** quyết định nhãn `"Qua biên giới"`, và có thể đổi theo ngôn ngữ.
- **Analytics** quyết định bucket `"cross-border"` và phải bảo vệ schema báo cáo.

Cả hai chỉ dùng **một phân loại miền**. Nếu ngày mai cây DTO thay đổi, không cần sửa logic hiển thị nhãn hoặc phân nhóm ở mọi nơi.

### 4.4. Sơ đồ trước và sau

```mermaid
flowchart LR
    subgraph BEFORE["Trước: caller biết đường điều hướng"]
      UI1["UI Badge"] --> DTO1["deliveryPlan.route.origin.address.countryCode"]
      AN1["Analytics"] --> DTO1
      Q1["Other Caller"] --> DTO1
    end
    subgraph AFTER["Sau: hỏi hành vi có nghĩa"]
      UI2["UI Badge"] --> S["Shipment.crossesCountryBorder()"]
      AN2["Analytics"] --> S
      Q2["Other Caller"] --> S
      S --> R["DeliveryRoute.crossesCountryBorder()"]
      R --> DATA["origin & destination country codes"]
    end
```

Đồ thị mới thể hiện **một nơi biết quyết định nghiệp vụ** và một điểm vào ổn định cho các caller của Shipment. Tuy nhiên, nếu Shipment facade phải chuyển tiếp hàng trăm method của mọi object con, bản thân nó có thể thành **Middle Man/Large Class**. Chỉ thêm những hành vi ổn định mà caller có lý do hỏi trực tiếp ở ranh giới đó.

## 5. Kiểm chứng hợp đồng khi đổi từ chain sang hành vi

Với một refactoring có vẻ thuần túy, các thay đổi nhỏ vẫn có thể đổi ngữ nghĩa. Trước khi thay code, hãy ghi rõ:

| Hợp đồng | Bản trước | Mong đợi bản sau |
| --- | --- | --- |
| **Tuyến cùng mã quốc gia** | `"Cùng quốc gia"`, `"same-country"`, `false` | Giữ kết quả |
| **Tuyến khác mã quốc gia** | `"Qua biên giới"`, `"cross-border"`, `true` | Giữ kết quả |
| **Chiều đi VN → TH / TH → VN** | Cùng là cross-border | Giữ kết quả |
| **Hai mã quốc gia chuẩn hóa** | So sánh phân biệt chữ hoa/thường theo dữ liệu đã chuẩn | Không tự đổi quy tắc |
| **Record hợp lệ, không thiếu route** | Caller có thể truy cập đầy đủ | Bản sau đọc đầy đủ từ record |
| **Thiếu nested field ở runtime** | Có thể ném lỗi truy cập property | Không âm thầm biến thành `false` |
| **Dữ liệu snapshot ổn định** | Caller đọc từ snapshot được cung cấp | Domain object khôi phục từ cùng snapshot |
| **Nhãn giao diện và bucket báo cáo** | Được định nghĩa ở caller | Giữ ở caller, không đưa vào Route |
| **I/O** | Các helper không gọi repository hay gateway | `crossesCountryBorder()` vẫn thuần |
| **API consumer** | Có caller nhận `ShipmentRecord` | Cần adapter nếu giữ public signature cũ |

Điểm quan trọng nhất: chuyển từ `ShipmentRecord` sang `Shipment` có thể là **thay đổi kiểu tham số của API**. Nếu đây là internal helper và ta chuyển toàn bộ caller trong một phạm vi được kiểm soát, có thể chấp nhận. Nếu là public API, cần **duy trì adapter** hoặc kế hoạch versioning.

### 5.1. Giữ public adapter khi consumer vẫn nhận DTO

```ts
// Ví dụ adapter cho public boundary nhận ShipmentRecord.
function shipmentRouteBadgeFromRecord(
  record: ShipmentRecord
): string {
  const shipment = Shipment.restore(record);
  return shipmentRouteBadge(shipment);
}
```

Adapter vẫn nhận và trả đúng loại giá trị bên ngoài. Trong một use case cần cả nhãn và bucket, nên **tạo Shipment một lần**, rồi truyền domain object đó cho hai phép tính, thay vì tạo lại ở mỗi helper.

Nếu cần giữ **chính tên exported function cũ**, có thể giữ tên đó làm adapter theo contract hiện hành. Đừng đổi mọi chữ ký được publish chỉ vì domain model mới đẹp hơn.

### 5.2. Không phải mọi thay đổi cấu trúc là thay đổi hành vi

Nếu record trước đây là object mutable dùng chung và caller có thể đọc thay đổi xảy ra **sau khi** khởi tạo `Shipment`, phiên bản mới lưu hai mã country ở thời điểm `restore()` sẽ không tự thấy mutation sau đó.

Trong bài học, dữ liệu nguồn là **snapshot ổn định** nên hai phiên bản tương đương trong phạm vi đã xác định. Nếu hệ thống thực cần “luôn đọc route mới nhất”, phải thiết kế owner hoặc truy vấn trạng thái hiện hành; không nên gọi một bản sao là live object. Tương tự, nếu `route` được lazy load bằng ORM proxy, `Shipment.restore` có thể **chuyển thời điểm I/O** và làm khác lỗi/transaction. Cần test tại ranh giới persistence thực.

## 6. Characterization test: hợp đồng độc lập trước và sau

Ví dụ sử dụng **Vitest**. Các hàm `...Before` ở phần 3 và các lớp/hàm ở phần 4 được sử dụng cùng trong test để so sánh, nhưng kết quả mong đợi phải được viết độc lập từ hợp đồng đã xác nhận.

### 6.1. Fixture cho record hợp lệ

```ts
import { describe, expect, it } from "vitest";

function routeRecord(
  originCountryCode: string,
  destinationCountryCode: string
): ShipmentRecord {
  return {
    id: "SHP-001",
    deliveryPlan: {
      carrierCode: "CARRIER-DEMO",
      route: {
        origin: {
          address: {
            countryCode: originCountryCode,
            city: "Origin City"
          }
        },
        destination: {
          address: {
            countryCode: destinationCountryCode,
            city: "Destination City"
          }
        }
      }
    }
  };
}

const routeCases = [
  {
    origin: "VN", destination: "VN",
    crosses: false, badge: "Cùng quốc gia",
    bucket: "same-country"
  },
  {
    origin: "VN", destination: "TH",
    crosses: true, badge: "Qua biên giới",
    bucket: "cross-border"
  },
  {
    origin: "TH", destination: "VN",
    crosses: true, badge: "Qua biên giới",
    bucket: "cross-border"
  },
  {
    origin: "SG", destination: "SG",
    crosses: false, badge: "Cùng quốc gia",
    bucket: "same-country"
  }
] as const;
```

### 6.2. Test bảng kết quả trên cả hai implementation

```ts
describe("Shipment country-border behavior", () => {
  it.each(routeCases)(
    "$origin -> $destination giữ hợp đồng phân loại",
    ({ origin, destination, crosses, badge, bucket }) => {
      const record = routeRecord(origin, destination);
      const shipment = Shipment.restore(record);

      // Kỳ vọng viết theo hợp đồng, không tự lấy từ policy mới.
      expect(routeDiffersByCountryBefore(record)).toBe(crosses);
      expect(shipmentRouteBadgeBefore(record)).toBe(badge);
      expect(analyticsRouteBucketBefore(record)).toBe(bucket);

      expect(shipment.crossesCountryBorder()).toBe(crosses);
      expect(shipmentRouteBadge(shipment)).toBe(badge);
      expect(analyticsRouteBucket(shipment)).toBe(bucket);
      expect(shipmentRouteBadgeFromRecord(record)).toBe(badge);
    }
  );
});
```

Test này xác minh **quy tắc phân loại và các biểu diễn cụ thể**. Nó không chứng minh tuyến qua biên giới **luôn yêu cầu hải quan** hay có hỗ trợ tracking quốc tế — những quyết định khác cần policy riêng.

### 6.3. Test không thay đổi DTO hoặc phát sinh side effect

```ts
it("phép phân loại không mutate snapshot đầu vào", () => {
  const record = routeRecord("VN", "TH");
  const originalCountry =
    record.deliveryPlan.route.origin.address.countryCode;

  const shipment = Shipment.restore(record);

  expect(shipment.crossesCountryBorder()).toBe(true);
  expect(shipment.crossesCountryBorder()).toBe(true);

  expect(
    record.deliveryPlan.route.origin.address.countryCode
  ).toBe(originalCountry);
  expect(record.deliveryPlan.route.destination.address.countryCode)
    .toBe("TH");
});
```

Test trên bảo vệ **không mutation record đầu vào trong phép phân loại**, nhưng chưa chứng minh có deep immutability ở runtime. Ở đây object miền lưu **primitive strings**, không có getter trả raw route cho caller sửa.

### 6.4. Test tách trách nhiệm khi dữ liệu được tổ chức lại

Giả sử về sau `ShipmentRecord` đổi cấu trúc `deliveryPlan.route` thành một trường nằm trong DTO mới. Ta muốn **nhãn và analytics không cần đổi**; có thể kiểm tra hành vi của domain object với nguồn đã được map:

```ts
it("caller chỉ phụ thuộc hành vi, không phụ thuộc đường DTO", () => {
  const shipment = Shipment.restore(routeRecord("VN", "TH"));

  expect(shipmentRouteBadge(shipment)).toBe("Qua biên giới");
  expect(analyticsRouteBucket(shipment)).toBe("cross-border");
});
```

Test này **không tự chứng minh mapper từ schema mới là đúng**. Khi thay dữ liệu lưu trữ, phải có test adapter/repository hoặc contract test **map đúng origin/destination**, và so sánh trên record thực tế.

### 6.5. Kiểm thử hành vi khi dữ liệu thiếu phải theo hợp đồng

Trong ví dụ, `ShipmentRecord` yêu cầu route và country codes hợp lệ. Nếu thực tế API cho phép thiếu destination, cần quyết định cụ thể:

| Ngữ nghĩa cần có | Ví dụ cách thể hiện | Không nên làm |
| --- | --- | --- |
| Thiếu dữ liệu là lỗi contract | Parse/validate đầu vào và throw lỗi có tên | Lặng lẽ coi là tuyến cùng quốc gia |
| Thiếu dữ liệu là trạng thái chưa định tuyến | Trả `"UNKNOWN"` trong domain query có kiểu rõ | Trộn `undefined` với `false` |
| Có fallback hợp lệ theo nghiệp vụ | Policy được xác nhận, có test | Đặt mặc định quốc gia chỉ để tránh TypeError |
| Dữ liệu chỉ chưa lazy-load | Dùng adapter/load có contract async rõ | Ẩn I/O trong getter có vẻ thuần |

Chuyển `record.deliveryPlan?.route?.origin...` thành một method trả `false` khi thiếu route có thể **đổi lỗi thành câu trả lời sai**. Nếu business rule nói “chưa biết tuyến”, nên mô hình hóa `Unknown` có nghĩa, không lợi dụng Boolean như một trạng thái thứ ba.

## 7. Vì sao tên method phải biểu đạt hành vi, không chỉ rút ngắn chuỗi?

Xem ba phương án:

```ts
// Chỉ làm ngắn đường truy cập, chưa giúp caller hiểu mục đích.
shipment.getDeliveryPlan().getRoute().getDestination().getAddress();

// Che nửa đường nhưng vẫn lộ chi tiết không cần thiết.
shipment.getDestinationAddress().countryCode;

// Hỏi trực tiếp một điều có ý nghĩa đối với use case.
shipment.crossesCountryBorder();
```

Dạng thứ ba phù hợp **khi caller chỉ cần quyết định về biên giới**. Nếu caller thực sự cần tạo shipping label chứa địa chỉ, `crossesCountryBorder()` không đủ; một phương thức như `shipment.shippingDestination()` trả **view DTO cần thiết** có thể hợp lý, hoặc mapper được phép đọc một record công khai rõ ràng.

**Không nên** tạo `Shipment.getEverything()` trả về toàn bộ object graph để caller tiếp tục đi sâu. Nó chỉ chuyển API từ `shipment.plan.route...` sang `shipment.getEverything().plan.route...` mà coupling vẫn còn.

### Danh sách tên method đáng cân nhắc

| Nhu cầu của caller | Tên có ý nghĩa | Tránh lẫn với |
| --- | --- | --- |
| Tuyến có qua biên giới quốc gia? | `crossesCountryBorder()` | `getDestinationCountry() !== getOriginCountry()` ở mọi caller |
| Đơn còn có thể hủy theo policy đã xác nhận? | `canBeCancelledAt(nowMs)` hoặc hành vi `cancel(nowMs)` ở owner | Getter trạng thái rồi tự if ở nhiều nơi |
| Giá trị tiền sau chiết khấu? | `amountDueCents()` trên nơi sở hữu quy tắc | `getLines().reduce(...)` ở UI |
| Khách có được hưởng quyền lợi? | `isEligibleForBenefit(context)` tại policy phù hợp | `customer.account.tier.benefit.flags...` |
| Địa chỉ giao cho label | `shippingDestination()` trả read model phù hợp | Getter dây chuyền tùy tiện |
| Nhãn UI theo locale | Hàm presentation nhận classification/locale | Đưa chuỗi tiếng Việt cố định vào domain entity |

Tên method không được nói quá contract: `crossesCountryBorder()` **không** có nghĩa `requiresCustomsDeclaration()`, `isEligibleForInternationalShipping()` hay `isForeignCurrencyPayment()`.

## 8. Chọn đúng object sở hữu hành vi: không nhét mọi thứ vào facade

Sự hấp dẫn của Hide Delegate là mọi caller chỉ còn gọi một object. Nhưng nếu gom hết vào `Shipment`, object có thể phải chịu cả pricing, tracking, shipment label, invoice, customs, analytics, authentication và DB.

Một câu hỏi cần tách thành hai tầng:

1. **Ai thực sự có dữ liệu và bất biến để quyết định?** Trong ví dụ, `DeliveryRoute` sở hữu origin/destination và `crossesCountryBorder()`.
2. **Caller đang có object nào như ranh giới giao tiếp ổn định?** Với nhiều use case, đó là `Shipment`; một phương thức ủy quyền có nghĩa có thể che đường đi.

### Ma trận trách nhiệm

| Hành vi | Owner ứng viên | Vì sao |
| --- | --- | --- |
| So sánh hai mã quốc gia của tuyến | `DeliveryRoute` | Dữ liệu thuộc route |
| Hỏi tuyến hiện tại của shipment có qua biên giới không | `Shipment` ủy quyền vào route | API gần caller, không nhân đôi công thức |
| Render nhãn đa ngôn ngữ | Presentation/formatter | Locale, text và copywriting thay độc lập |
| Lưu trạng thái shipment | Repository/mapper | Hạ tầng lưu trữ |
| Xác định có cần chứng từ hải quan | CustomsPolicy/domain service | Phụ thuộc luật và loại hàng ngoài route |
| Báo giá tuyến theo carrier/tenant | PricingPolicy | Có policy version, dữ liệu ngoài |
| Thực thi tracking API | Integration adapter/application service | I/O và retry không thuộc Route |
| Phát event cập nhật vận chuyển | Use case/outbox | Ranh giới transaction và tích hợp |

Nếu một method đọc dữ liệu của **nhiều aggregate**, không object nào mặc nhiên sở hữu toàn bộ quyết định. Cân nhắc domain service/policy tường minh hơn là buộc `Shipment` import nhiều gateway.

### Ranh giới giữa Hide Delegate và Middle Man

Một class có 30 method chỉ gọi `inner.getX()`, `inner.getY()`, `inner.getZ()` có thể trở thành **Middle Man**. Đặc biệt nếu caller luôn cần trực tiếp tất cả giá trị để làm những công việc khác nhau, façade lớn làm code rối hơn.

Khi cân nhắc một phương thức ủy quyền, hỏi:

- Caller có một **câu hỏi nghiệp vụ ổn định** hay chỉ cần một field bất kỳ?
- Method mới giúp **giảm coupling thực** hay chỉ giấu `.getX()`?
- Owner thấp hơn có đủ trách nhiệm xử lý không?
- Nhiều caller cùng cần API này hay chỉ một mapper riêng có quyền thấy DTO?
- Việc đổi cấu trúc bên trong sẽ còn ảnh hưởng caller không?
- Số API ủy quyền mới và dependency có làm class khó bảo trì hơn không?

**Nếu câu trả lời không rõ, có thể giữ phép truy cập DTO hoặc tạo helper/policy bên ngoài** thay vì thêm method vào object gốc.

## 9. Các trường hợp không nên “ẩn” chuỗi lời gọi

### 9.1. DTO/read model có mục đích trình bày cấu trúc

```ts
type CustomerProfileView = Readonly<{
  customer: Readonly<{
    contact: Readonly<{
      preferredEmail: string;
    }>;
  }>;
}>;

function renderEmail(view: CustomerProfileView): string {
  return view.customer.contact.preferredEmail;
}
```

Nếu hợp đồng của `CustomerProfileView` **cố ý là cây dữ liệu để UI đọc**, phép điều hướng trên không nhất thiết là smell. Tạo class domain chỉ để render một trường có thể tăng chi phí vô ích. Rủi ro cần quan sát là **nhiều use case miền** dựa vào cấu trúc nội bộ, không phải UI đọc một DTO.

### 9.2. Fluent API và query builder

```ts
const query = dbQuery
  .where("status", "PAID")
  .orderBy("created_at", "desc")
  .limit(20);
```

Đây là ví dụ pseudo API truy vấn, không phải code chạy với một thư viện cụ thể. Chain diễn đạt **một pipeline xây câu truy vấn**: mỗi method trả cùng builder hoặc builder mới theo hợp đồng. Nó khác với việc đi từ domain object tới domain object để trích một field. Đừng áp Hide Delegate chỉ để giảm dấu chấm trong fluent API.

### 9.3. Promise chain và phép biến đổi mảng

```ts
const names = people
  .filter(person => person.active)
  .map(person => person.displayName)
  .sort();
```

Ở đây chain diễn đạt các bước biến đổi dữ liệu. Có thể có cân nhắc hiệu năng, side effects hoặc độ rõ tên, nhưng **không phải tự động là Message Chains**. Tránh đổi thành `People.getActiveSortedNames()` nếu tên mới không thuộc trách nhiệm của People hoặc chỉ thêm một tầng không cần thiết.

### 9.4. Không có object owner hợp lý

Một phép tính cần `Order`, `Customer`, `Payment`, `PricingPolicy` và nhiều dữ liệu ngoài không nhất thiết thuộc về `Order`. Việc đưa hết vào `order.doEverything()` có thể tạo coupling và Large Class. Một application/domain service nhận các input có ý nghĩa có thể minh bạch hơn.

### 9.5. Điều hướng ổn định, không lặp, được phép ở boundary

Trong một mapper nối schema JSON và DB row, việc đọc `record.deliveryPlan.route.origin.address.countryCode` có thể hợp lý nếu mapper **được giao nhiệm vụ biết schema**. Vấn đề xuất hiện khi các service không liên quan tới mapping cũng phụ thuộc chuỗi ấy. Đặt ranh giới nơi hiểu cấu trúc, không đòi mọi chỗ đều không biết DTO là gì.

## 10. Hidden navigation có thể che lỗi, chi phí I/O và vòng đời

Khi di chuyển từ chuỗi trực tiếp sang method, phải xem **đường đi đã che có tác dụng phụ gì**.

### 10.1. Lazy loading và N+1

`shipment.getPlan().getRoute().getDestination()` có thể kích hoạt nhiều lần lazy load trong một ORM. Chuyển thành `shipment.crossesCountryBorder()` khiến caller **không nhìn thấy I/O** nhưng không làm I/O biến mất. Nếu gọi trong vòng lặp hàng nghìn shipment, có thể gây N+1 queries.

Cần xác minh:

- Getter nào là pure, getter nào truy cập database hoặc network?
- Method mới có gọi nhiều lần và làm tăng số query?
- Có cần fetch join/batch loading ở repository không?
- API nên là đồng bộ hay async? Có che `Promise` thành getter tưởng là thuần?
- Thứ tự lỗi và transaction khi lazy relation bị thiếu có khác không?

Nếu dữ liệu cần I/O, đừng giả một phương thức đồng bộ có thể trả thông tin đã tải. Có thể dùng application service/repository tải **snapshot đúng nhu cầu** rồi gọi domain method thuần.

### 10.2. Null và optional chaining

`shipment.plan?.route?.destination?.address?.countryCode` trả về `undefined` nếu một bước thiếu. Nhưng câu hỏi “qua biên giới không?” không thể trả lời chỉ từ một country code thiếu.

Các lựa chọn có thể hợp lệ **tùy contract**:

- Throw `Missing route` nếu bất biến yêu cầu route luôn tồn tại.
- Trả một kiểu ba trạng thái `"SAME_COUNTRY" | "CROSS_BORDER" | "UNKNOWN"` nếu chưa định tuyến là trạng thái hợp lệ.
- Yêu cầu caller hoàn tất dữ liệu trước khi hỏi.
- Dùng policy fallback đã xác nhận và có test.

Không tự chọn `shipment.crossesCountryBorder() === false` khi thiếu route, vì **false** có thể bị caller diễn giải là “đã xác định cùng quốc gia”.

### 10.3. Caching phân loại có làm stale không?

Nếu route thay đổi trong vòng đời shipment, `crossesCountryBorder()` được cache mà không invalidation có thể trả kết quả cũ. Trong ví dụ `Shipment` giữ snapshot tại thời điểm `restore()`; nếu nghiệp vụ có `reroute()`, cần owner cập nhật route và invalidate snapshot/cache hoặc tạo instance mới.

**Một method đẹp không bảo đảm tính nhất quán dữ liệu.** Nguồn sự thật, quyền mutate, transaction và versioning vẫn phải rõ.

### 10.4. Authorization không tự được chuyển theo method

Nếu caller trước đây kiểm tra quyền đọc địa chỉ trước khi lấy `destination.address.countryCode`, chuyển API thành `shipment.shippingDestination()` mà quên kiểm tra quyền có thể làm lộ dữ liệu. Cần giữ **authorization ở ranh giới tin cậy**; domain query không thay thế cơ chế phân quyền.

### 10.5. Phụ thuộc vào dạng runtime và serialize

Class domain có private fields và method sẽ không tự serialize giống DTO phẳng. Nếu API bên ngoài trả `ShipmentRecord`, đừng thay bằng `JSON.stringify(shipment)` rồi mong schema cũ còn nguyên. Dùng mapper/serializer rõ, giữ contract test và kiểm tra consumer ngoài repo.

## 11. Test ở boundary và tác dụng phụ sau Hide Delegate

Unit test của `DeliveryRoute.crossesCountryBorder()` chứng minh quy tắc, nhưng không bảo đảm repository map đúng record hoặc một use case tải đúng dữ liệu.

### 11.1. Contract của một application service đọc shipment

```ts
interface ShipmentRepository {
  load(id: string): Promise<ShipmentRecord>;
}

interface RouteAudit {
  recordClassification(
    shipmentId: string,
    bucket: "same-country" | "cross-border"
  ): Promise<void>;
}

async function classifyAndAuditShipment(
  id: string,
  repo: ShipmentRepository,
  audit: RouteAudit
): Promise<string> {
  const record = await repo.load(id);
  const shipment = Shipment.restore(record);
  const bucket = analyticsRouteBucket(shipment);

  await audit.recordClassification(shipment.id, bucket);
  return shipmentRouteBadge(shipment);
}
```

Application service vẫn giữ trách nhiệm **load → domain → audit → return**. Không chuyển repository và audit vào `Shipment` chỉ để ẩn chuỗi. Việc phân loại tuyến đường là thuần; việc ghi audit có thể thất bại và cần được test.

### 11.2. Fake trace cho thứ tự và dữ liệu

```ts
it("service giữ thứ tự load rồi audit và cùng classification", async () => {
  const trace: string[] = [];

  const repo: ShipmentRepository = {
    async load(id) {
      trace.push("load:" + id);
      return routeRecord("VN", "TH");
    }
  };

  const audit: RouteAudit = {
    async recordClassification(id, bucket) {
      trace.push("audit:" + id + ":" + bucket);
    }
  };

  const badge = await classifyAndAuditShipment(
    "SHP-001", repo, audit
  );

  expect(badge).toBe("Qua biên giới");
  expect(trace).toEqual([
    "load:SHP-001",
    "audit:SHP-001:cross-border"
  ]);
});
```

Với dữ liệu hoặc luồng thực tế, cần thêm test:

| Trường hợp | Hợp đồng cần kiểm tra |
| --- | --- |
| Repository throw | Không gọi audit, lỗi được propagate |
| Audit throw | Caller nhận lỗi phù hợp, không tự retry nếu chưa có chính sách |
| Record thiếu route | Validation/error theo contract, không tự gán same-country |
| Mapping origin/destination bị đảo | So sánh khác quốc gia vẫn cho cùng Boolean, nên cần test **riêng mapping vị trí** nếu hướng tuyến quan trọng |
| Nhiều shipment đồng thời | Không dùng singleton mutable `currentRoute`/`currentTenant` |
| Thay schema DB | Mapper tạo đúng DeliveryRoute và giữ API consumer |
| Lazy loader | Số query và transaction còn đúng; tránh N+1 |
| Thay quốc gia đích | Cache/snapshot không trả classification cũ nếu contract yêu cầu state mới |

**Lưu ý test “đảo origin/destination”:** Với predicate `origin !== destination`, đảo hai đầu vẫn cho cùng Boolean, nên test classification **không thể phát hiện lỗi mapping đảo chiều**. Nếu tên nơi nhận hoặc logic tính chặng phụ thuộc hướng, cần test mapper/contract riêng. Đây là lý do không dùng một test Boolean duy nhất để chứng minh toàn bộ object graph đã được tái cấu trúc chính xác.

## 12. Quy trình refactoring an toàn, không xây Middle Man

```mermaid
flowchart TD
    A["Tìm chuỗi gọi sâu và caller lặp lại"] --> B["Ghi nhu cầu thật của caller"]
    B --> C["Tìm owner của dữ liệu và bất biến"]
    C --> D{"Đây là câu hỏi có nghĩa hay chỉ đọc DTO?"}
    D -- "DTO/boundary hợp lệ" --> E["Có thể giữ navigation hiện tại"]
    D -- "Chưa rõ" --> F["Xem test, lịch sử thay đổi, lý do ownership"]
    F --> C
    D -- "Câu hỏi có nghĩa" --> G["Khóa contract: kết quả, lỗi, mutation, I/O"]
    G --> H["Move Method tới owner khi cần"]
    H --> I["Hide Delegate ở API gần caller khi hữu ích"]
    I --> J["Chuyển caller, giữ adapter công khai"]
    J --> K["Test domain, caller, mapper và side effects"]
    K --> L{"Coupling giảm, không sinh Middle Man?"}
    L -- "Chưa" --> M["Xem lại boundary/giảm forwarding methods"]
    M --> I
    L -- "Đạt" --> N["Loại chain rải rác và kiểm chứng cuối"]
```

### Bước 1 — Tìm chuỗi đang lan truyền cấu trúc

Sử dụng Find References hoặc tìm các tên `getPlan`, `getRoute`, `getDestination`, `address` và property access liên quan. Chú ý cả method chain, optional chaining và những helper dùng dữ liệu lồng nhau. Không đọc mọi dấu chấm thành rủi ro: tập trung vào **cùng đường đi ở nhiều caller** hoặc những nơi có lịch sử bị sửa đồng loạt.

### Bước 2 — Viết lại câu hỏi của caller bằng ngôn ngữ nghiệp vụ

Thay vì “caller cần country code của origin và destination”, hỏi “caller đang cố phân biệt tuyến có qua biên giới không?”. Đây là bước quyết định **tên method và người sở hữu**.

Nếu caller thực sự cần postal code để in nhãn, hãy thừa nhận nó cần **dữ liệu**, không biến mọi nhu cầu đọc dữ liệu thành method Boolean.

### Bước 3 — Xác định owner của dữ liệu và quyết định

Lập bảng field đọc/ghi và reason-to-change. Trong ví dụ, `DeliveryRoute` quyết định về hai đầu tuyến. `Shipment` có thể là facade của use case. UI và analytics chỉ format kết quả. Nếu cần policy ngoài như luật hải quan, gọi domain service phù hợp.

### Bước 4 — Khóa contract trước khi thay cấu trúc

Test cùng/khác country, chiều đi, boundary dữ liệu thiếu, format nhãn và mã báo cáo. Nếu lazy load hoặc side effect, test số lần gọi và thứ tự. Ghi rõ dữ liệu đầu vào là snapshot hay live object.

### Bước 5 — Thực hiện Move Method đúng phần logic

Đặt `crossesCountryBorder()` vào Route hoặc một value object sở hữu hai mã country. Không đưa tất cả tính toán giao hàng vào một class duy nhất. Giữ method thuần khi bản chất chỉ là phép phân loại thuần.

### Bước 6 — Hide Delegate ở ranh giới cần thiết

Thêm `Shipment.crossesCountryBorder()` khi caller chủ yếu biết Shipment và nhiều nơi cần cùng câu hỏi. Không tạo hàng chục `getOriginAddress()`, `getOriginCity()` chỉ để thay thế mọi navigation.

### Bước 7 — Di chuyển caller từng bước và giữ compatibility

Với helper public nhận DTO, dùng adapter để không đổi contract ngoài ý muốn. Với caller nội bộ, có thể tạo domain object một lần và truyền vào các hàm dùng chung. Nếu consumer nằm ngoài repo, cần kiểm tra versioning và migration.

### Bước 8 — Kiểm chứng class boundary sau thay đổi

- Route có giữ phép phân loại và không phụ thuộc UI/database?
- Shipment có một facade có nghĩa, không thành Middle Man?
- UI và analytics có chỉ biết classification, không biết đường đi DTO?
- Mapper có chịu trách nhiệm schema?
- Dữ liệu thiếu/lỗi, identity và async loading có cùng semantics?
- Các caller khác có còn đi sâu để tự quyết định giống cũ không?

### Bước 9 — Đánh giá bằng thay đổi giả định

Thử thay nội bộ `deliveryPlan.route` thành một cấu trúc lưu trữ khác: bao nhiêu caller bị ảnh hưởng? Nếu chỉ mapper/owner cần sửa, coupling có thể đã giảm. Thử thay **nhãn tiếng Việt**: Route có cần sửa không? Không nên. Thử bổ sung **chính sách hải quan**: liệu Shipment có bắt đầu ôm quá nhiều dependency không?

Đây là cách xem **lý do thay đổi** thay vì chỉ xem độ dài chain trước/sau.

## 13. Các bẫy thường gặp

### 13.1. Thay getter chain bằng một getter ngắn hơn

`shipment.getPlan().getRoute().getDestination().getAddress()` đổi thành `shipment.getDestinationAddress()` có thể có lợi cho caller thực sự cần address, nhưng nếu caller chỉ muốn biết tuyến qua biên giới, nó vẫn phải tự lấy origin/destination rồi so sánh. Hãy tìm **hành vi có nghĩa**, không chỉ giảm số token.

### 13.2. Ép Shipment thành “God Facade”

Mỗi service muốn một field thì thêm một method: `getCarrierCode`, `getWarehouse`, `getCustomerEmail`, `getDiscount`, `getInsurancePolicy`. Nếu facade chỉ chuyển tiếp mọi thứ, nó làm tăng API surface, coupling và nguy cơ thay đổi lan rộng. Cân nhắc DTO/query model cho nhu cầu đọc, domain service cho policy và một facade hẹp cho câu hỏi ổn định.

### 13.3. Đặt công thức ở facade thay vì owner

`Shipment.crossesCountryBorder()` tự đọc `route.origin.countryCode` và `route.destination.countryCode` trong khi `DeliveryRoute` có khả năng sở hữu quy tắc. Nếu còn nhiều nơi khác làm vậy, chỉ đổi nơi lặp. Dùng **Move Method** tới Route, facade chỉ ủy quyền có nghĩa nếu cần.

### 13.4. Hiểu sai null thành false

Một record thiếu route và code cũ ném lỗi; code mới dùng `?.` rồi trả `false`. Caller có thể diễn giải thành “tuyến cùng quốc gia”, gây quyết định sai. Xác minh dữ liệu thiếu có hợp đồng thế nào, mô hình hóa UNKNOWN hoặc throw rõ khi cần.

### 13.5. Che I/O đắt trong method nghe như phép kiểm tra đơn giản

`shipment.crossesCountryBorder()` tự query DB ở mỗi lần gọi sẽ bất ngờ chậm và khó test; còn có thể tạo N+1. Đặt load ở repository/application service hoặc làm API async với contract rõ nếu thật sự cần.

### 13.6. Bỏ qua vấn đề stale snapshot

Dùng `Shipment.restore(record)` rồi route bị đổi tại DB; object cũ vẫn báo kết quả cũ. Đây có thể đúng nếu nó là snapshot của một lần xử lý; không đúng nếu caller cần dữ liệu mới nhất. Quyết định **vòng đời snapshot** và khi nào phải reload.

### 13.7. Sai khi hai object nhìn giống nhau nhưng khác ownership

Cùng một phép so sánh `fromCountry !== toCountry` có thể xuất hiện trong domain vận chuyển, analytics theo jurisdiction và policy hải quan; chúng có thể mang ngữ nghĩa khác nhau. Đừng gom vì cú pháp giống: cần cùng **lý do thay đổi và hợp đồng**.

### 13.8. Thay public DTO bằng domain entity

Class với private fields, getter và methods thường không serialize giống DTO. Nếu trả trực tiếp qua HTTP/message, client có thể mất field. Giữ adapter/serializer, contract test và chiến lược versioning.

### 13.9. Đặt behavior ở DTO generated

Codegen có thể ghi đè mọi method được thêm vào DTO. Nếu DTO là biểu diễn schema, giữ nó ở boundary và tạo domain object hoặc policy ở nơi sở hữu quy tắc.

### 13.10. Mở rộng behavior không kiểm chứng vì muốn “đẹp”

Đổi từ `crossesCountryBorder()` sang `requiresCustomsDeclaration()` mà không tra chính sách là **thay đổi ý nghĩa**, không chỉ Rename Method. Tuyến khác mã country chưa chắc có nghĩa vụ khai quan giống nhau. Tên method phải phản ánh đúng dữ liệu và rule đã được xác nhận.

## 14. Chỉ số giúp khoanh vùng và đo hiệu quả

| Tín hiệu | Có thể cho biết | Không chứng minh |
| --- | --- | --- |
| Độ sâu chuỗi getter/property | Vị trí caller biết nhiều cấu trúc | Chain dài luôn là smell |
| Số caller lặp cùng đường vào object graph | Coupling và nguy cơ sửa lan | Mọi caller nên gọi cùng một method |
| Số file sửa khi đổi DTO nội bộ | Shotgun Surgery do navigation rò | API contract ngoài không cần cập nhật |
| Số nơi tự lặp cùng predicate | Duplicate Code/Feature Envy | Các predicate có cùng ngữ nghĩa thật |
| Số forwarding methods ở facade | Nguy cơ Middle Man/Large Class | Mỗi forwarding method đều vô ích |
| Số unit test cần DB để kiểm tra một predicate | Khả năng tách logic thuần còn thấp | Mọi DB test là dấu hiệu thiết kế xấu |
| Số query/lazy load trong mỗi use case | Có thể xuất hiện N+1 sau Hide Delegate | Dùng method domain tự làm giảm I/O |
| Lịch sử bug do thay đường truy cập | Tác động bảo trì có thật | Chỉ đổi tên đã sửa gốc rễ |
| Số contract test bảo vệ DTO và domain | Mức bảo vệ boundary | Test có thể phủ hết mọi consumer |

**Không lấy “ít dấu chấm hơn” làm KPI.** Kết quả tốt là **consumer không cần hiểu cấu trúc không thuộc trách nhiệm, người sở hữu quy tắc rõ, số thay đổi lan rộng giảm và dữ liệu/side effects vẫn đúng**.

## 15. Bài tập vận dụng

### Bài tập A — Tìm hành vi phía sau chuỗi

Một controller dùng:

```ts
const origin = shipment.deliveryPlan.route.origin.address.countryCode;
const destination =
  shipment.deliveryPlan.route.destination.address.countryCode;
const badge = origin === destination
  ? "Cùng quốc gia"
  : "Qua biên giới";
```

Bạn sẽ đặt method nào ở `DeliveryRoute`, method nào ở `Shipment` và phần nào giữ tại UI?

*Gợi ý:* Route sở hữu `crossesCountryBorder()`; Shipment có thể ủy quyền nếu caller đã có Shipment; UI giữ nhãn và locale. Không chuyển chuỗi tiếng Việt vào Route.

### Bài tập B — DTO lồng nhau ở read model

Một trang admin hiển thị `response.customer.contact.email` đúng theo schema API, không tự quyết định nghiệp vụ. Có nên tạo `Customer.getContactEmail()` chỉ để ẩn ba dấu chấm?

*Gợi ý:* Chưa đủ lý do. Đó có thể là truy cập read model hợp lệ. Hỏi liệu DTO có cố ý công khai cấu trúc và lịch sử thay đổi có gây coupling không.

### Bài tập C — Missing route

Một API cho phép shipment ở trạng thái `DRAFT` chưa có `deliveryPlan.route`. Nếu dùng `shipment.crossesCountryBorder()`, nó nên trả gì?

*Gợi ý:* Xác định hợp đồng. Có thể dùng kiểu `UNKNOWN`/`NOT_ROUTED` hoặc throw rõ; **không mặc định false** vì chưa có route không đồng nghĩa tuyến cùng quốc gia.

### Bài tập D — Refactor gây N+1

Trước đây repository load đủ route cho 100 shipment; sau Hide Delegate, `shipment.crossesCountryBorder()` gọi lazy getter khiến mỗi shipment thêm hai query. Unit test phân loại vẫn xanh. Làm sao phát hiện và xử lý?

*Gợi ý:* Đo query count/traces, integration test trên ORM, cân nhắc prefetch/batch load hoặc projection. Hành vi có thể đúng nhưng hợp đồng hiệu năng đã suy giảm.

### Bài tập E — Middle Man

Một PR thêm 25 method lên `Order` chỉ để gọi `order.customer.profile.address.xxx`. Các caller giờ ít dấu chấm nhưng Order có rất nhiều getter. Bạn sẽ đánh giá gì?

*Gợi ý:* Xem nhu cầu caller là hành vi nghiệp vụ hay dữ liệu presentation. Chỉ giữ facade có ý nghĩa/ổn định; cân nhắc DTO, read model, mapping hoặc policy phù hợp. Đếm getter không đủ kết luận.

### Bài tập F — Phân loại khác với chính sách hải quan

Một người muốn đổi `crossesCountryBorder()` thành `requiresCustomsDeclaration()` vì “qua biên giới thì phải khai”. Cần hỏi gì?

*Gợi ý:* Điều kiện pháp lý, loại hàng, quốc gia và vùng hải quan, ngoại lệ, policy version, nơi có trách nhiệm. Phép so sánh mã quốc gia không tự trả lời nghĩa vụ khai quan; phải có hợp đồng riêng.

### Bài tập G — Snapshot bị sửa sau khi khôi phục

Một record mutable được truyền vào `Shipment.restore(record)`. Sau đó một luồng khác sửa `record.deliveryPlan.route.destination.address.countryCode`. Bản trước đọc object sống, bản sau lưu string khi restore. Hai phiên bản có còn tương đương không?

*Gợi ý:* Không chắc. Xác định record là snapshot bất biến hay live data, khi nào phải reload/áp cập nhật, ai sở hữu mutation. Nếu thay semantics cần test và quyết định rõ.

### Bài tập H — Mapper đảo đầu tuyến

Khi sửa schema, mapper lỡ đảo origin và destination. Test `crossesCountryBorder()` cho VN → TH vẫn true. Vì sao test không bắt được và cần kiểm tra gì?

*Gợi ý:* Predicate `a !== b` đối xứng, nên đảo vị trí không đổi kết quả. Cần test map hướng đi, vị trí/trường cụ thể và các use case phụ thuộc hướng tuyến.

### Bài tập I — Public API của một helper

Package bên ngoài đã dùng `shipmentRouteBadgeBefore(record: ShipmentRecord)`. Sau refactor, developer đổi thành `shipmentRouteBadge(shipment: Shipment)` và publish bản cập nhật không version. Vấn đề gì xảy ra?

*Gợi ý:* Chữ ký và serialization contract của consumer thay đổi; giữ adapter tên/chữ ký cũ hoặc thực hiện migration/versioning, test package consumers khi cần.

### Bài tập J — Method ở domain cần side effect?

Một helper trong `DeliveryRoute` muốn gọi hệ thống tỷ giá để đổi phí theo country. Có nên cho Route tự gọi HTTP nhằm “ẩn chain”?

*Gợi ý:* Không nên mặc định. Route sở hữu dữ liệu và predicate của nó, còn giá/tỷ giá ngoài cần pricing policy/application service, lấy dữ liệu đúng thời điểm và test I/O/caching/transaction.

### Mẫu phiếu review Message Chains

```text
Chuỗi hiện tại:        shipment.deliveryPlan.route.origin.address.countryCode
Caller:                Badge UI, Analytics, một số helper nội bộ
Nhu cầu thật:          Phân loại tuyến cùng/khác quốc gia
Giả định dữ liệu:      Country codes hợp lệ, chuẩn hóa, snapshot ổn định
Field quyết định:      Origin + Destination của DeliveryRoute
Owner nghiệp vụ:       DeliveryRoute.crossesCountryBorder()
Facade cần thiết:      Shipment.crossesCountryBorder() cho caller của Shipment
Không đưa vào domain:  Nhãn ngôn ngữ, bucket analytics, customs policy
Hợp đồng giữ:          Same/cross-border, lỗi dữ liệu theo boundary
Rủi ro refactor:       Mutable alias, lazy-load, null, API public, serialization
Test:                  Bảng quốc gia, caller, mapper, I/O nếu có
Phòng Middle Man:      Không tạo getter cho toàn bộ nested fields
Chỉ số:                Caller phụ thuộc DTO, file phải đổi, số query
Tiêu chí thành công:   Caller hỏi hành vi, owner rõ, không đổi kết quả
```

## Ghi nhớ

**Ẩn việc điều hướng bằng hành vi có ý nghĩa tại đối tượng phù hợp**, không phải chỉ rút ngắn chuỗi dấu chấm. Khi nhiều caller đi sâu qua `a.b.c.d` để đưa ra một quyết định chung, hãy tìm **câu hỏi nghiệp vụ**, đưa quy tắc về nơi sở hữu dữ liệu bằng **Move Method** nếu cần, và cung cấp **Hide Delegate** ở ranh giới gần caller khi thực sự giảm coupling. Giữ UI, analytics, repository và policy ngoài đúng trách nhiệm; đừng biến facade thành **Middle Man** hoặc entity thành **Large Class**. Đọc contract về dữ liệu thiếu, snapshot, mutation, lazy loading, API và side effects, rồi kiểm chứng bằng **test độc lập, test caller, test mapper và chỉ số bảo trì**. Mục tiêu là **caller ít phụ thuộc cấu trúc nội bộ hơn, quy tắc có một người sở hữu rõ và hành vi quan sát được không đổi ngoài ý muốn**.
