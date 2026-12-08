# Phân biệt Data Clumps với Primitive Obsession và Long Parameter List

> **Chương:** Cụm dữ liệu (Data Clumps)  
> **Trọng tâm:** Nhìn ra những nhóm dữ liệu có cùng ý nghĩa và thường di chuyển cùng nhau, sau đó phân biệt chúng với vấn đề kiểu nguyên thủy và chữ ký hàm quá dài. Chỉ tạo đối tượng hoặc kiểu miền khi có bằng chứng về trách nhiệm, bất biến và lợi ích bảo trì.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác **Data Clumps**, **Primitive Obsession** và **Long Parameter List**; chỉ ra vì sao ba code smell có thể cùng xuất hiện nhưng không đồng nghĩa.
2. Phát hiện một cụm dữ liệu trong danh sách tham số, trường của nhiều lớp, biến cục bộ hoặc lời gọi giữa các tầng.
3. Phân biệt **những giá trị đi cùng nhau vì một khái niệm miền** với các tham số chỉ tình cờ đứng cạnh nhau trong một use case.
4. Dùng thử nghiệm “bỏ một thành phần của nhóm”, lịch sử thay đổi, caller, test, dữ liệu và bất biến để kiểm chứng giả thuyết.
5. Chọn **Introduce Parameter Object**, **Preserve Whole Object**, **Extract Class**, **Value Object** hoặc giữ nguyên tùy trách nhiệm thực tế; bảo toàn hành vi khi refactoring.

## 1. Ba code smell nhìn từ ba câu hỏi khác nhau

Các biểu hiện dưới đây thường xuất hiện cùng lúc:

~~~typescript
function createShipment(
  orderId: string,
  street: string,
  city: string,
  postalCode: string,
  countryCode: string,
  requestedAt: Date
): void {
  // ...
}
~~~

Chỉ cần nhìn chữ ký hàm này, ta thấy **nhiều tham số**; các tham số địa chỉ có vẻ liên quan, và mỗi trường địa chỉ chỉ mang kiểu **string**. Nhưng để quyết định refactor, cần tách ba câu hỏi:

| Code smell | Câu hỏi chính | Đơn vị quan sát | Điều *chưa thể* kết luận |
| --- | --- | --- | --- |
| **Data Clumps** | Một **nhóm giá trị** có liên tục đi cùng nhau qua nhiều vị trí, cùng biểu diễn một khái niệm không? | Nhóm field, tham số, biến cục bộ hoặc dữ liệu truyền qua nhiều lời gọi. | Không phải cứ có nhiều tham số là có một cụm đáng trích xuất. |
| **Primitive Obsession** | Ta có đang dùng **string/number/boolean** để biểu diễn khái niệm miền có luật, đơn vị hoặc giá trị hợp lệ riêng không? | Một hoặc nhiều giá trị nguyên thủy, kể cả trong hàm chỉ có một tham số. | Không phải mọi string/number đều cần một class. |
| **Long Parameter List** | Chữ ký hàm có buộc caller và người đọc quản lý **quá nhiều đối số**, dễ nhầm lẫn hoặc khó thay đổi không? | Một hàm/constructor và các lời gọi của nó. | Không phải mọi tham số cần được gom vào một object duy nhất. |

**Cốt lõi:** Data Clumps nói về **mối quan hệ giữa các dữ liệu**; Primitive Obsession nói về **cách biểu diễn ngữ nghĩa bằng kiểu**; Long Parameter List nói về **giao diện gọi hàm và gánh nặng của caller**.

### 1.1. Có thể cùng xảy ra, nhưng không phải là cùng một vấn đề

Trong ví dụ mở đầu:

- **street + city + postalCode + countryCode** có thể là Data Clumps nếu chúng liên tục xuất hiện cạnh nhau trong các chức năng khác và cùng được hiểu là **địa chỉ giao hàng**.
- Chúng đang được biểu diễn bằng **string**; nếu ứng dụng phải bảo đảm mã quốc gia hợp lệ, định dạng địa chỉ theo thị trường hoặc cấm hoán đổi địa chỉ thanh toán với địa chỉ giao hàng, có thêm dấu hiệu Primitive Obsession.
- Hàm có sáu tham số, có thể gây Long Parameter List vì rất khó nhìn một lời gọi toàn chuỗi mà biết đâu là city, postalCode hay countryCode.

Một thay đổi **Introduce Parameter Object** có thể làm giảm cả ba triệu chứng ở ví dụ này. Nhưng nếu bốn string đó có lý do thay đổi độc lập, việc gộp có thể tạo mô hình sai. Ta phải xác minh ngữ nghĩa trước khi chọn kỹ thuật.

## 2. Nhận diện Data Clumps: những dữ liệu nào thực sự thuộc về nhau?

**Data Clumps** là nhóm các giá trị có xu hướng xuất hiện và được sử dụng cùng nhau tại nhiều vị trí trong mã, gợi ý rằng cả nhóm có thể đại diện cho một **khái niệm chưa được đặt tên hoặc đóng gói**.

Ví dụ thường gặp:

| Nhóm giá trị | Vị trí có thể xuất hiện | Khái niệm cần xác minh |
| --- | --- | --- |
| **street, city, postalCode, countryCode** | Tham số API giao hàng, hàm định dạng nhãn, lưu địa chỉ. | **DeliveryAddress** hoặc một địa chỉ bưu chính, nếu cùng contract. |
| **amount, currencyCode** | Tính giá, lập hóa đơn, xử lý thanh toán. | **Money** hoặc giá trị tiền tệ gắn đơn vị. |
| **startAt, endAt** | Bộ lọc báo cáo, đặt lịch, kiểm tra xung đột. | **TimeInterval**, nếu cùng khái niệm khoảng thời gian và quy tắc biên. |
| **latitude, longitude** | Đo khoảng cách, bản đồ, kiểm tra vùng. | **GeoPoint**, kèm hệ tọa độ và đơn vị nếu cần. |
| **width, height, unit** | Xử lý ảnh, diện tích, kích thước gói hàng. | **Dimensions**, với điều kiện hợp lệ và cùng ý nghĩa. |
| **min, max** | Hạn mức, bộ lọc, miền giá trị. | **Range**, chỉ khi biết rõ kiểu giá trị và ràng buộc. |

Một nhóm có hai giá trị cũng có thể là Data Clumps. Ngược lại, năm giá trị cùng nằm trong một phương thức duy nhất chưa đủ để khẳng định chúng tạo thành một khái niệm.

### 2.1. Data Clumps có thể nằm ở đâu?

**Trong chữ ký hàm và lời gọi:**

~~~typescript
function formatAddress(
  street: string, city: string, postalCode: string, countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}

function calculateDeliveryZone(
  street: string, city: string, postalCode: string, countryCode: string
): string {
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}
~~~

**Trong các field của nhiều lớp:**

~~~typescript
class DeliveryRequest {
  street = "";
  city = "";
  postalCode = "";
  countryCode = "";
}

class ShippingLabel {
  street = "";
  city = "";
  postalCode = "";
  countryCode = "";
}
~~~

Nếu cả hai lớp đều đại diện cho một địa chỉ giao hàng theo cùng định nghĩa, bốn field có thể là một cụm. Nhưng nếu **ShippingLabel** là snapshot đã phát hành, còn **DeliveryRequest** là input chưa được duyệt, chúng có thể có **vòng đời và bất biến khác**. Không nên dùng chung mutable object khi việc sửa địa chỉ yêu cầu không được phép làm thay đổi nhãn đã in.

**Trong các biến cục bộ và đường gọi dài:**

~~~typescript
const street = input.street;
const city = input.city;
const postalCode = input.postalCode;
const countryCode = input.countryCode;

validateDestination(street, city, postalCode, countryCode);
quoteDelivery(street, city, postalCode, countryCode);
renderDeliveryLabel(street, city, postalCode, countryCode);
~~~

Từng biến có tên rõ, nhưng cả nhóm phải đi qua nhiều bước. Nếu các bước thực sự xử lý cùng một **địa chỉ**, truyền một object có hợp đồng rõ có thể giảm nhầm lẫn và làm lộ ý nghĩa.

### 2.2. Phép thử “nếu bỏ một thành phần”

Một heuristic hữu ích khi nghi ngờ Data Clumps:

1. Ghi lại nhóm dữ liệu thường đi cùng nhau.
2. Bỏ thử một giá trị khỏi nhóm trong tư duy thiết kế: **phần còn lại có còn biểu diễn cùng khái niệm không?**
3. Hỏi thêm: **các giá trị có được tạo, kiểm tra, truyền và thay đổi cùng nhau không?**
4. Xem có bất biến chung, ví dụ **startAt < endAt**, **min <= max**, hoặc **amount phải gắn đơn vị tiền tệ** không.

Ví dụ, **amount** không đủ nghĩa khi thiếu **currencyCode** trong một hệ thống đa tiền tệ. Hai giá trị có quan hệ miền đáng đặt thành **Money**.

Phép thử này chỉ là **gợi ý**, không phải luật hình thức. Địa chỉ ở một số quốc gia không bắt buộc postal code; thiếu một trường không nhất thiết làm mất khái niệm địa chỉ. Đặc tả sản phẩm và quốc gia hỗ trợ mới quyết định trường nào bắt buộc và bất biến nào đúng.

### 2.3. “Đi cùng nhau” phải được hiểu theo ngữ cảnh

Các tham số **userId**, **password**, **requestId** thường có mặt trong một use case đăng nhập, nhưng không tự động tạo thành một **UserIdentityPasswordRequestId** có trách nhiệm lâu dài. Chúng có lý do tồn tại khác nhau: định danh, thông tin xác thực và tương quan yêu cầu.

Ngược lại, **latitude + longitude** thường đại diện một điểm, ngay cả khi mới xuất hiện ở một vài vị trí. Ý nghĩa chung có thể đủ mạnh để tạo kiểu **GeoPoint**, đặc biệt nếu cần bảo vệ thứ tự hai số hoặc giới hạn tọa độ.

**Không áp một ngưỡng “phải lặp đúng N lần”**. Tần suất là bằng chứng, còn ý nghĩa, quyền sở hữu và hậu quả khi đổi mới quyết định thiết kế.

## 3. Primitive Obsession: vấn đề có thể tồn tại dù không có cụm

Hãy xem một hàm chỉ có **một** tham số:

~~~typescript
function markOrderPaid(orderId: string): void {
  // ...
}
~~~

Không có nhóm giá trị lặp, cũng không có danh sách tham số dài. Tuy nhiên, nếu mã định danh đơn hàng có định dạng bắt buộc và dễ bị truyền nhầm với **customerId**, dùng **string** cho mọi ID có thể là Primitive Obsession.

Một cách cải thiện ở mức kiểu TypeScript là dùng **branded type** khi có nhu cầu phân biệt ID trong code:

~~~typescript
declare const orderIdBrand: unique symbol;
type OrderId = string & { readonly [orderIdBrand]: true };

function parseOrderId(raw: string): OrderId {
  if (!/^ord_[a-z0-9]+$/.test(raw)) {
    throw new Error("Invalid order ID");
  }
  return raw as OrderId;
}

function markOrderPaid(orderId: OrderId): void {
  // ...
}
~~~

Kiểu này giúp compiler hạn chế truyền nhầm **string** tùy ý trong mã được kiểm tra kiểu, còn **parseOrderId** kiểm tra dữ liệu ở runtime theo quy tắc minh họa. Nó **không đảm bảo chống lại mọi phép ép kiểu**; một người dùng **as OrderId** vẫn có thể bỏ qua validation. Quy tắc regex là giả định ví dụ, không phải định dạng ID chung cho mọi sản phẩm.

### 3.1. Khi nào Data Clumps và Primitive Obsession giao nhau?

~~~typescript
function quotePrice(amount: number, currencyCode: string): number {
  // ...
}
~~~

**amount + currencyCode** có thể vừa là:

- **Data Clumps** nếu hai giá trị lặp đi lặp lại trong tính toán, báo cáo và thanh toán.
- **Primitive Obsession** nếu hệ thống không bảo vệ đơn vị, tính chính xác, đơn vị nhỏ nhất, hay không cho phép cộng tiền khác loại tiền tệ.

Khi đó một **Money value object** với phép toán và invariant hợp lệ có thể tốt hơn việc chỉ tạo **PriceParameters** chứa hai trường nguyên thủy. Nhưng nếu chỉ truyền một cặp giá trị một lần, chưa có bất biến đáng kể và mô hình tiền rất đơn giản, một record có tên rõ có thể đủ.

### 3.2. Tạo object không tự chữa Primitive Obsession

~~~typescript
type LooseMoney = {
  amount: number;
  currency: string;
};
~~~

Record này giải quyết một phần việc **truyền chung**, nhưng vẫn cho phép **amount = NaN**, **currency = "???"** hoặc phép cộng khác đơn vị nếu caller tự viết. Khi yêu cầu có bất biến thật, cần kiểm soát tạo giá trị và thao tác trên nó.

Một lớp có tên **Money** nhưng chỉ có public field và getter/setter có thể không mang nhiều giá trị hơn record. Mục tiêu là **đóng gói đúng luật của khái niệm**, không phải biến mọi primitive thành class.

## 4. Long Parameter List: vấn đề tại ranh giới gọi hàm

**Long Parameter List** chỉ một hàm có quá nhiều tham số khiến chữ ký, thứ tự đối số, lời gọi hoặc việc thêm/sửa API khó quản lý. Không có một con số ngưỡng duy nhất; độ khó phụ thuộc kiểu, ý nghĩa và cách sử dụng.

Ví dụ:

~~~typescript
function publishOrder(
  orderId: string,
  actorId: string,
  correlationId: string,
  requestedAt: Date,
  dryRun: boolean,
  locale: string,
  retryLimit: number
): void {
  // ...
}
~~~

Hàm có bảy tham số, nhiều tham số dễ lẫn khi cùng kiểu **string**. Nhưng chúng **không nhất thiết tạo Data Clumps**: orderId, actorId, correlationId, locale và retryLimit có những mục đích khác nhau. Gộp tất cả vào một **OrderPublishEverything** không tự tạo một khái niệm miền gắn kết.

Có thể dùng một **command/request object** cho ranh giới application:

~~~typescript
type PublishOrderCommand = {
  orderId: string;
  actorId: string;
  correlationId: string;
  requestedAt: Date;
  dryRun: boolean;
  locale: string;
  retryLimit: number;
};

function publishOrder(command: PublishOrderCommand): void {
  // ...
}
~~~

Đây có thể giảm **Long Parameter List** nhờ đối số có tên, thuận tiện truyền qua tầng use case. Tuy nhiên, command object không tự tạo ra một nhóm dữ liệu có **đời sống và bất biến chung**. Nó là hình dạng dữ liệu cho một lời gọi, không nhất thiết là value object miền.

### 4.1. Long Parameter List có thể không kèm Data Clumps

Trong một phép tính thống kê, một hàm duy nhất có thể cần **dataset**, **samplingMethod**, **confidenceLevel**, **seed**, **outputFormat**. Các tham số mô tả các khía cạnh khác nhau của công việc; nếu ít được truyền thành nhóm ở nơi khác, chưa có Data Clumps. Một **options object** có thể giúp đọc lời gọi nhưng không nên áp đặt nó thành một entity nghiệp vụ.

### 4.2. Data Clumps có thể không kèm Long Parameter List

~~~typescript
class MapPin {
  constructor(
    readonly latitude: number,
    readonly longitude: number
  ) {}
}

class DeliveryLocation {
  constructor(
    readonly latitude: number,
    readonly longitude: number
  ) {}
}
~~~

Mỗi constructor chỉ có hai tham số, không dài. Nhưng nếu cùng cặp tọa độ xuất hiện khắp hệ thống, chúng có thể gợi ý **GeoPoint**. Khi đó cần xác nhận hai nơi dùng cùng hệ tọa độ và ý nghĩa; **MapPin** và **DeliveryLocation** có thể có các ràng buộc riêng dù đều dùng một điểm.

### 4.3. Một hàm vừa có Data Clumps vừa có Long Parameter List

Hàm **createShipment(orderId, street, city, postalCode, countryCode, requestedAt)** trong phần mở đầu có cả hai dấu hiệu. Việc gộp bốn giá trị địa chỉ thành **DeliveryAddress** giảm độ dài chữ ký đồng thời diễn đạt một khái niệm có thể dùng lại. **orderId** và **requestedAt** vẫn là tham số độc lập vì chúng không thuộc nội dung một địa chỉ.

## 5. Sơ đồ nhận diện: tránh chẩn đoán theo số lượng tham số

~~~mermaid
flowchart TD
    A["Quan sát nhiều giá trị hoặc tham số"] --> B{"Cùng nhóm xuất hiện và thay đổi ở nhiều nơi?"}
    B -- "Có" --> C["Ứng viên Data Clumps"]
    B -- "Không/Chưa rõ" --> D["Chưa kết luận Data Clumps"]
    C --> E{"Nhóm có khái niệm và hợp đồng chung?"}
    E -- "Có" --> F["Cân nhắc Parameter Object/Value Object"]
    E -- "Không" --> G["Giữ ranh giới; kiểm tra trùng cú pháp"]
    D --> H{"Chữ ký hàm khó dùng vì nhiều tham số?"}
    H -- "Có" --> I["Long Parameter List: cân nhắc options/command object"]
    H -- "Không" --> J["Có thể giữ nguyên"]
    F --> K{"Kiểu primitive có cho phép giá trị sai miền/đơn vị?"}
    I --> K
    G --> K
    J --> K
    K -- "Có" --> L["Kiểm tra Primitive Obsession và bất biến"]
    K -- "Không" --> M["Đánh giá chi phí thực tế, test và hành vi"]
    L --> M
~~~

Sơ đồ là khung đặt câu hỏi, không phải công cụ tự động chọn refactoring. Một nhóm dữ liệu có thể **chưa lặp nhiều** nhưng vẫn xứng đáng có kiểu riêng vì bất biến quan trọng; ngược lại, một nhóm lặp nhiều lần có thể là những field thuộc định dạng giao thức mà việc giữ phẳng ở ranh giới tích hợp là có chủ đích.

## 6. Ví dụ xuyên suốt: địa chỉ giao hàng truyền qua nhiều hàm

Giả sử một ứng dụng nhận yêu cầu tạo lô hàng, tính vùng vận chuyển và định dạng nhãn. Để tập trung vào việc tổ chức dữ liệu, ví dụ dùng quy tắc minh họa:

- Nếu mã quốc gia là **"VN"**, vùng giao là **DOMESTIC**; các mã khác là **INTERNATIONAL**.
- Nhãn địa chỉ ghép theo thứ tự **street, city, postalCode, countryCode**, ngăn bằng dấu phẩy và khoảng trắng.
- Mã đơn hàng được giữ nguyên khi tạo Shipment.
- Phiên bản ban đầu **chưa validation** street/city/postalCode/countryCode; refactoring ban đầu sẽ không tự thay đổi cách chấp nhận input.

Những quy tắc này chỉ là hợp đồng của ví dụ. Định dạng địa chỉ bưu chính thật phụ thuộc quốc gia, vùng, bảng mã được hỗ trợ và yêu cầu tích hợp.

### 6.1. Trước refactoring: bốn trường địa chỉ xuất hiện cùng nhau

~~~typescript
type Shipment = {
  orderId: string;
  destinationLabel: string;
  zone: "DOMESTIC" | "INTERNATIONAL";
};

function formatDeliveryLabelBefore(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}

function classifyDeliveryZoneBefore(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): Shipment["zone"] {
  // Ba tham số đầu chưa cần trong quy tắc vùng hiện tại,
  // nhưng caller vẫn phải truyền cùng cả cụm.
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}

function createShipmentBefore(
  orderId: string,
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): Shipment {
  return {
    orderId,
    destinationLabel: formatDeliveryLabelBefore(
      street, city, postalCode, countryCode
    ),
    zone: classifyDeliveryZoneBefore(
      street, city, postalCode, countryCode
    )
  };
}
~~~

**Quan sát đúng phạm vi:**

1. **street, city, postalCode, countryCode** luôn đi chung giữa các lời gọi. Đây là ứng viên **Data Clumps** rõ ràng.
2. **createShipmentBefore** có năm tham số, bốn tham số đều là **string**, dễ bị truyền đảo vị trí. Đây là dấu hiệu **Long Parameter List**.
3. **countryCode** là string tự do; các giá trị rỗng hoặc sai chuẩn vẫn được chấp nhận. Nếu miền có tập mã và bất biến riêng, đây có thể là **Primitive Obsession**.
4. **classifyDeliveryZoneBefore** chỉ dùng **countryCode**, ba tham số còn lại không phục vụ chính sách hiện tại. Khi thiết kế object chung, đừng mặc định mọi hàm phải nhận **toàn bộ object** nếu một trường đơn lẻ mới đủ diễn đạt chức năng.

Số lượng tham số chỉ là manh mối. Lý do chính để gom là **bốn trường cùng biểu diễn một địa chỉ tại ranh giới tạo lô hàng**, được truyền nhất quán qua các bước.

### 6.2. Refactoring nhỏ: đặt tên cho cụm và giữ nguyên hành vi

Tạo một kiểu dữ liệu có tên thể hiện ý nghĩa; ở bước đầu, vẫn giữ **cùng cấu trúc dữ liệu và phép tính**, chưa thêm validation:

~~~typescript
type DeliveryAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

function formatDeliveryLabel(address: DeliveryAddress): string {
  return [
    address.street,
    address.city,
    address.postalCode,
    address.countryCode
  ].join(", ");
}

function classifyDeliveryZone(countryCode: string): Shipment["zone"] {
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}

function createShipment(
  orderId: string,
  deliveryAddress: DeliveryAddress
): Shipment {
  return {
    orderId,
    destinationLabel: formatDeliveryLabel(deliveryAddress),
    zone: classifyDeliveryZone(deliveryAddress.countryCode)
  };
}
~~~

Điểm đáng chú ý:

- **Introduce Parameter Object:** nhóm bốn trường có một tên, được truyền như một giá trị **DeliveryAddress**.
- **Long Parameter List** được rút ngắn tại **createShipment**; call site dùng tên field để giảm lỗi tráo chuỗi.
- **classifyDeliveryZone** được thu hẹp còn **countryCode**, vì hiện tại chỉ cần một giá trị. Việc gộp Data Clumps không có nghĩa mọi hàm liên quan phải nhận cả object.
- **Readonly** ngăn gán lại các thuộc tính trên biến có kiểu DeliveryAddress tại thời điểm kiểm tra kiểu TypeScript; nó không tự đóng băng object ở runtime. Nếu cần bảo toàn snapshot, phải xét cơ chế tạo và lưu giá trị phù hợp.
- Quy tắc “VN thì DOMESTIC” và định dạng nhãn không đổi, nên bước này có thể được kiểm tra như **refactoring bảo toàn hành vi**.

Ví dụ lời gọi:

~~~typescript
const address: DeliveryAddress = {
  street: "12 Example Street",
  city: "Ho Chi Minh City",
  postalCode: "700000",
  countryCode: "VN"
};

const shipment = createShipment("ord-42", address);

// shipment.destinationLabel:
// "12 Example Street, Ho Chi Minh City, 700000, VN"
// shipment.zone: "DOMESTIC"
~~~

Trong triển khai thật, format nhãn và mã bưu chính phải được xác nhận theo đối tác vận chuyển; chuỗi ví dụ không đại diện cho một định dạng bắt buộc trên thực tế.

### 6.3. Refactoring tiếp theo: chỉ thêm bất biến khi có yêu cầu

Nếu sản phẩm yêu cầu **địa chỉ giao hàng hợp lệ phải có street, city, countryCode** và mã quốc gia phải là hai chữ cái Latinh viết hoa, có thể tạo factory với kiểm tra:

~~~typescript
function createDeliveryAddress(
  input: DeliveryAddress
): DeliveryAddress {
  if (!input.street.trim() || !input.city.trim()) {
    throw new Error("Street and city are required");
  }

  if (!/^[A-Z]{2}$/.test(input.countryCode)) {
    throw new Error("Country code must be two uppercase letters");
  }

  return Object.freeze({ ...input });
}
~~~

**Lưu ý phạm vi:**

- Biểu thức chính quy chỉ kiểm tra **hình dạng** gồm hai chữ cái, không chứng minh mã đó thuộc danh sách quốc gia được hệ thống chấp nhận.
- Mã bưu chính có thể không bắt buộc ở mọi địa chỉ; cần đặc tả theo quốc gia trước khi ép quy tắc.
- Hàm **trim()** ở ví dụ chỉ dùng để kiểm tra rỗng, chưa thay đổi chuỗi hiển thị.
- Factory **ném lỗi** với input mà phiên bản cũ có thể chấp nhận. Vì thế, **bổ sung validation là thay đổi hành vi/hợp đồng**, phải được xác nhận và kiểm thử riêng, không âm thầm coi đó là một phần của việc gom tham số.

Nếu dữ liệu địa chỉ là input không tin cậy từ JSON, **type DeliveryAddress** không tự bảo vệ runtime. Phải parse/validate trước khi tạo giá trị miền; **as DeliveryAddress** không phải phép kiểm tra hợp lệ.

### 6.4. Vì sao chưa cần một hệ thống class phức tạp?

Với hợp đồng nhỏ hiện tại, một **record có tên rõ** và vài hàm thuần có thể đáp ứng yêu cầu. Tạo ngay **AddressFactory → AddressBuilder → AddressValidatorStrategy → GeoAddressRegistry** chỉ để bọc bốn string sẽ làm tăng chi phí hiểu và test.

Khi địa chỉ có nhiều biến thể thực sự, định dạng theo quốc gia, kiểm soát chuẩn hóa, so sánh, chuyển đổi hoặc phải giữ bất biến tại nhiều điểm, một **value object** có hành vi phù hợp mới trở nên đáng cân nhắc. Quyết định theo **ngữ cảnh, DRY, KISS và YAGNI**, không theo áp lực “mọi tham số nguyên thủy phải thành class”.

## 7. Các trường hợp trông giống Data Clumps nhưng không nên gộp

### 7.1. Cùng hình dạng nhưng khác khái niệm nghiệp vụ

Hai lời gọi có **startAt/endAt**:

~~~typescript
function reserveRoom(startAt: Date, endAt: Date): void {
  // Khoảng sử dụng phòng.
}

function queryReport(startAt: Date, endAt: Date): void {
  // Khoảng lọc dữ liệu báo cáo.
}
~~~

Chúng giống tên và cùng kiểu, nhưng có thể khác **quy tắc đóng/mở biên**, múi giờ, ngày hiệu lực và khả năng cho phép khoảng trống. Một **BookingPeriod** có bất biến **start < end** có thể không phù hợp cho một **ReportFilterPeriod** cho phép cùng thời điểm hoặc dùng mốc inclusive. Không dùng một **CommonDateRange** chỉ vì cấu trúc giống nhau.

Nếu ứng dụng đã chuẩn hóa hai loại khoảng thời gian theo cùng định nghĩa như **[startInclusive, endExclusive)**, có thể chia sẻ một cấu trúc nền *khi thật sự có cùng hợp đồng*, rồi vẫn giữ riêng các chính sách đặc thù.

### 7.2. Nhiều tham số phục vụ một hành động, không cùng vòng đời

Một hàm **submitPayment(orderId, payerId, amount, currency, idempotencyKey, correlationId)** có nhiều tham số. **amount + currency** có thể là **Money**, còn **idempotencyKey** thuộc yêu cầu chống xử lý lặp và **correlationId** phục vụ truy vết. Gộp cả sáu thành một value object miền tên **PaymentDetails** có thể che đi các trách nhiệm khác nhau.

Có thể cân nhắc một **SubmitPaymentCommand** ở ranh giới ứng dụng, với **amount** được biểu diễn bằng **Money** nếu bất biến cần thiết. Command phục vụ gọi use case; Money phục vụ quy tắc số tiền.

### 7.3. Những trường lặp do giao thức hoặc định dạng trao đổi

Một API có JSON phẳng:

~~~json
{
  "street": "12 Example Street",
  "city": "Ho Chi Minh City",
  "postalCode": "700000",
  "countryCode": "VN"
}
~~~

Ngay cả khi miền dùng **DeliveryAddress**, API đối tác vẫn có thể yêu cầu bốn field phẳng. Việc ánh xạ **DTO → domain object** tại adapter là hợp lý; không cần thay đổi hợp đồng giao thức chỉ để mã nội bộ trông gọn. Thay cấu trúc JSON bên ngoài là **thay đổi API**, không thuần túy refactoring.

### 7.4. Dữ liệu có vòng đời khác nhau

**billingAddress** và **deliveryAddress** có thể có cùng các trường. Nhưng địa chỉ thanh toán được lưu theo hóa đơn đã chốt, còn địa chỉ giao hàng có thể đổi trước khi bàn giao cho hãng vận chuyển. Nếu dùng một object mutable chia sẻ cả hai, sửa địa chỉ giao hàng có thể làm sai hóa đơn lịch sử.

Có thể **dùng chung định nghĩa dạng dữ liệu bất biến hoặc phép định dạng thuần** khi cùng ngữ nghĩa, nhưng phải giữ ranh giới snapshot và quyền sửa của mỗi vai trò. Nếu domain cần phân biệt mạnh, có thể có **BillingAddress** và **DeliveryAddress** riêng dù cấu trúc tương tự.

### 7.5. Gộp tạo “parameter bag” không có trách nhiệm

Một object mang 15 trường vì “thường cùng xuất hiện” trong các function có thể khiến mọi function nhận cả 15 trường dù chỉ dùng hai. Khi đó phụ thuộc bị **che trong object**, sự gắn kết thấp và thay đổi schema ảnh hưởng nhiều caller. Kiểm tra lại đâu là nhóm nhỏ có **lý do thay đổi và bất biến** chung.

## 8. Chọn đúng kỹ thuật refactoring

| Dấu hiệu đã kiểm chứng | Kỹ thuật cân nhắc | Mục đích | Điều cần tránh |
| --- | --- | --- | --- |
| Một nhóm giá trị liên tục được truyền cùng nhau và có tên miền rõ. | **Introduce Parameter Object**. | Đặt tên cụm, giảm nhầm thứ tự tham số và chi phí sửa chữ ký. | Bọc những tham số không liên quan chỉ để làm ngắn hàm. |
| Caller đã có sẵn một object chứa nhóm field được truyền rời rạc. | **Preserve Whole Object**. | Truyền trực tiếp object phù hợp thay vì tách rồi ghép lại. | Truyền cả entity có quá nhiều quyền/trạng thái vào hàm chỉ cần hai giá trị, gây coupling. |
| Một nhóm field và method cùng giữ một bất biến, thay đổi độc lập với phần còn lại. | **Extract Class** hoặc **Value Object**. | Đưa dữ liệu và hành vi liên quan về một chủ sở hữu. | Tách method nhưng để dữ liệu ở class cũ, tạo hàng loạt getter hoặc vòng phụ thuộc. |
| Một giá trị nguyên thủy dễ lẫn với loại khác hoặc có miền hợp lệ riêng. | **Introduce Value Object**, branded type, enum/union hoặc factory validation. | Bảo vệ ngữ nghĩa, đơn vị và giá trị hợp lệ. | Cho rằng định nghĩa type sẽ xác thực JSON ở runtime. |
| Một hàm có quá nhiều tham số nhưng không có cụm miền rõ. | **Command/Options Object**, chia trách nhiệm hoặc đơn giản hóa API. | Làm caller dễ dùng và ý nghĩa đối số rõ. | Gọi command object là domain entity rồi ép mọi nơi dùng chung. |
| Một nhóm lặp nhưng các nơi có contract khác nhau. | **Giữ riêng**, có thể chia sẻ phép toán thuần khi hợp đồng thật sự giống. | Tránh tạo phụ thuộc giả giữa hai chính sách độc lập. | Gộp theo tên field hay số lần lặp. |
| Có nhiều nơi tự áp cùng quy tắc lên nhóm dữ liệu. | Tập trung **policy/domain behavior**, dùng kết quả ở nơi tiêu thụ. | Giảm Duplicate Code/Shotgun Surgery đi kèm. | Chỉ tạo object dữ liệu mà vẫn để logic quyết định lặp khắp hệ thống. |

### 8.1. Introduce Parameter Object khác Extract Class thế nào?

**Introduce Parameter Object** thường bắt đầu từ **giao diện hàm**: nhiều tham số có quan hệ được thay bằng một tham số đại diện nhóm. Object đó có thể chỉ là record bất biến, chưa cần phương thức.

**Extract Class** thường bắt đầu từ **một lớp hiện hữu**: tìm nhóm field và method thuộc một trách nhiệm độc lập, chuyển cả dữ liệu và hành vi liên quan vào thành phần mới. Một số Data Clumps có thể dẫn đến Extract Class nếu nhóm giá trị có quy tắc riêng, nhưng không phải mọi cụm dữ liệu đều đòi một class có hành vi.

### 8.2. Preserve Whole Object có thể tăng coupling nếu chọn sai

Giả sử hàm định dạng nhãn chỉ cần **DeliveryAddress**, nhưng caller truyền toàn bộ **Order** vì “Order có address”:

~~~typescript
function formatLabelFromOrder(order: Order): string {
  return [
    order.customer.name,
    order.delivery.street,
    order.delivery.city
  ].join(", ");
}
~~~

Nếu mục tiêu thật sự là định dạng địa chỉ, phụ thuộc vào **Order** và **customer** có thể làm hàm chịu nhiều thay đổi không liên quan. Hãy xác định chức năng mong đợi: nhãn giao hàng có thể cần **tên người nhận**, vậy một **ShippingLabelInput** có tên rõ có thể hợp lý; nếu chỉ định dạng địa chỉ, truyền **DeliveryAddress** là đủ.

Nguyên tắc không phải “luôn truyền object lớn nhất”, mà là **truyền thông tin tối thiểu có đủ ngữ nghĩa và bất biến** để thực hiện trách nhiệm.

## 9. Kiểm thử trước và sau khi gom nhóm dữ liệu

Một refactoring đúng nghĩa phải giữ hành vi quan sát được của mã hiện tại, trừ khi có thay đổi yêu cầu được xác nhận riêng. Để so sánh hai phiên bản ở mục 6, có thể dùng test:

~~~typescript
// Ví dụ Jest/Vitest với các hàm và kiểu đã định nghĩa ở mục 6.
describe("DeliveryAddress refactoring", () => {
  const examples: Array<{
    orderId: string;
    address: DeliveryAddress;
  }> = [
    {
      orderId: "ord-1",
      address: {
        street: "12 Example Street",
        city: "Ho Chi Minh City",
        postalCode: "700000",
        countryCode: "VN"
      }
    },
    {
      orderId: "ord-2",
      address: {
        street: "45 Example Road",
        city: "Singapore",
        postalCode: "123456",
        countryCode: "SG"
      }
    }
  ];

  it.each(examples)("preserves shipment for $orderId", ({
    orderId, address
  }) => {
    const before = createShipmentBefore(
      orderId,
      address.street,
      address.city,
      address.postalCode,
      address.countryCode
    );

    const after = createShipment(orderId, address);
    expect(after).toEqual(before);
  });

  it("keeps the exact domestic label and zone", () => {
    expect(createShipment(examples[0].orderId, examples[0].address))
      .toEqual({
        orderId: "ord-1",
        destinationLabel:
          "12 Example Street, Ho Chi Minh City, 700000, VN",
        zone: "DOMESTIC"
      });
  });
});
~~~

Các test này giúp bảo toàn **định dạng và cách phân loại vùng** cho một số input. Chúng không chứng minh mọi địa chỉ hợp lệ, không thay thế validation runtime và không đảm bảo mọi hợp đồng giao hàng trên thực tế.

### 9.1. Test những nhầm lẫn phổ biến của Data Clumps

- **Đảo vị trí tham số:** truyền **postalCode** thay **city** có thể vẫn biên dịch trong phiên bản nhiều string; dùng object có tên field giảm xác suất lỗi này.
- **Thiếu trường:** nếu **countryCode** thiếu ở ranh giới JSON, phải xác định cách parse/validation, tránh dùng ép kiểu TypeScript để che lỗi.
- **Bất biến giữa các trường:** với **TimeInterval**, test điều kiện **start < end** nếu yêu cầu; với **Money**, test không cộng tiền sai đơn vị.
- **Thay đổi vòng đời:** snapshot địa chỉ đã in có bị tác động khi input gốc được chỉnh sửa không?
- **Contract ngoài hệ thống:** nếu API yêu cầu các trường phẳng, test serialization DTO không thay đổi khi domain chuyển sang object.
- **Tương tác giữa nhiều chính sách:** nếu nhiều nơi dùng cùng một đối tượng nhưng tự quyết định quy tắc riêng, phải kiểm tra liệu chính sách có cần tập trung hay không.

### 9.2. Đừng đưa validation mới vào cùng bước với đổi cấu trúc

Ở ví dụ, **createShipmentBefore** nhận bất kỳ countryCode nào, còn **createDeliveryAddress** minh họa có thể từ chối giá trị không đúng hình dạng. Nếu một PR vừa gom tham số vừa thêm kiểm tra, khi test thất bại sẽ khó xác định lỗi do **refactor** hay **đổi yêu cầu**.

Trình tự dễ kiểm soát hơn là: bảo vệ hành vi cũ bằng test → tạo kiểu/parameter object giữ hành vi → cập nhật caller → test lại → sau đó thêm validation theo đặc tả đã xác nhận trong thay đổi riêng.

## 10. Sử dụng bằng chứng và chỉ số để chẩn đoán

Đừng đặt một ngưỡng “từ bốn tham số trở lên luôn là Data Clumps”. Các bằng chứng đáng xem gồm:

| Nguồn | Cách sử dụng | Giới hạn |
| --- | --- | --- |
| **Tìm kiếm nhóm field/parameter** | Xem các cặp/nhóm tên nào liên tục đi cùng nhau ở class, hàm và caller. | Tên giống nhau không bảo đảm chung ngữ nghĩa. |
| **Call graph và luồng dữ liệu** | Lần theo nhóm giá trị được tạo, truyền, kiểm tra và sử dụng ở đâu. | Gọi động/DI hoặc mapping có thể che các đường dữ liệu. |
| **Lịch sử commit/PR** | Xem thêm trường mới phải sửa nhiều chữ ký và lời gọi; tìm lỗi bỏ sót. | Nhiều file đổi vì rename/format chưa chứng minh Data Clumps. |
| **Test, đặc tả và dữ liệu thật** | Xác định bất biến, trường tùy chọn, phạm vi quốc gia và hành vi khi thiếu dữ liệu. | Coverage cao không chứng minh abstraction đúng. |
| **Thống kê số tham số** | Phát hiện Long Parameter List để xem xét lại API. | Tham số nhiều không tự tạo thành nhóm dữ liệu miền. |
| **Churn, coupling, lỗi phát sinh** | Ưu tiên vùng đang đổi nhiều, dễ lẫn tham số, phải phối hợp nhiều nơi. | Chỉ số không thay thế việc hiểu lý do thay đổi. |
| **Người sở hữu nghiệp vụ** | Kiểm chứng nhóm giá trị có cùng vòng đời, quyền sửa và ý nghĩa không. | Cần đối chiếu với hợp đồng và hành vi thực tế. |

Một phép đo **có ý nghĩa bảo trì** là: khi thêm **provinceCode** vào địa chỉ, có bao nhiêu hàm phải đổi chữ ký, bao nhiêu lời gọi phải bổ sung đối số và bao nhiêu nơi phải sửa cùng quy tắc? Sau khi có **DeliveryAddress**, nhiều điểm truyền nhóm có thể giữ nguyên chữ ký; nhưng nếu phía tích hợp vẫn cần field mới, việc cập nhật mapping và validation là hợp lý.

**Giảm số chữ ký phải sửa là lợi ích, không phải bằng chứng đủ**: nếu object đã trở thành “túi dữ liệu” với quá nhiều trường không liên quan, chi phí hiểu và phụ thuộc có thể tăng.

## 11. Quy trình refactoring Data Clumps có kiểm chứng

### Bước 1 — Nêu triệu chứng bằng ví dụ cụ thể

Ghi: “**street, city, postalCode, countryCode** được truyền cùng nhau trong bốn chức năng giao hàng; việc thêm một trường mới bắt buộc sửa bốn chữ ký và nhiều caller”. Tránh nói ngay “phải tạo Address class” trước khi hiểu dữ liệu.

### Bước 2 — Vẽ ranh giới và ý nghĩa nhóm

Hỏi đây là **địa chỉ nhận hàng**, **địa chỉ xuất hóa đơn**, **địa chỉ lưu sẵn của khách** hay một dạng khác. Các nhóm có cùng field có thể khác vòng đời và bất biến. Xác định trường nào bắt buộc, trường nào tùy chọn và ai được phép thay đổi.

### Bước 3 — Phân biệt ba chẩn đoán

- Nếu chủ yếu khó gọi hàm do nhiều tham số độc lập, xem **Long Parameter List** và options/command object.
- Nếu nhóm field thường đi cùng và có một ý nghĩa, xem **Data Clumps** và parameter/value object.
- Nếu kiểu primitive cho phép truyền sai ID/đơn vị/trạng thái hoặc không bảo vệ invariant, xem **Primitive Obsession** và kiểu miền/validation.

Nhiều nguyên nhân có thể cùng tồn tại; chọn cách tổ chức giải quyết **nguyên nhân có bằng chứng**, không ép mọi tình huống vào một kỹ thuật.

### Bước 4 — Kiểm tra mọi caller và dữ liệu lịch sử

Xem method nào thật sự cần cả nhóm, method nào chỉ cần một field; kiểm tra API bên ngoài, serialization, dữ liệu cũ và những nơi có snapshot đã chốt. **Không chuyển toàn bộ object xuyên mọi tầng** nếu nó chỉ làm tăng phụ thuộc.

### Bước 5 — Đặt test bảo vệ hành vi

Ghi kết quả hiện tại với input hợp lệ, trường hợp thiếu, đơn vị/định dạng biên và hợp đồng khi có lỗi. Nếu biết hành vi cũ sai, tách việc sửa bug khỏi việc đổi cấu trúc để dễ kiểm soát.

### Bước 6 — Đưa cụm có ý nghĩa vào một hợp đồng rõ

Tạo một record/value object đơn giản, cập nhật chữ ký và caller theo từng bước. Nếu cần bất biến, quyết định factory/constructor ở nơi xác thực phù hợp; tránh tạo lớp trung gian không mang hành vi.

### Bước 7 — Đo lại và xem phản chứng

Mô phỏng thay đổi thêm một trường địa chỉ hoặc thay một quy tắc định dạng. Có ít chỗ phải quyết định cùng vấn đề hơn không? Luồng dữ liệu có dễ truy hơn không? Test còn bảo toàn hành vi không? Có tăng quá nhiều phụ thuộc vào một object lớn không? Nếu object mới làm mọi hàm biết thêm dữ liệu không liên quan, cân nhắc thu hẹp hoặc tách theo trách nhiệm.

## 12. Các tình huống thực hành

### Tình huống A — Hai số biểu diễn một điểm địa lý

~~~typescript
function distanceToWarehouse(lat: number, lng: number): number {
  // ...
}

function isInsideServiceArea(lat: number, lng: number): boolean {
  // ...
}
~~~

**Chẩn đoán:** hai số thường đi cùng, dễ bị hoán đổi; đây là ứng viên Data Clumps dù không có Long Parameter List. Nếu yêu cầu có giới hạn vĩ độ/kinh độ và hệ tọa độ xác định, **GeoPoint** cùng validation có thể còn giải quyết Primitive Obsession. Cần test **lat** thuộc [-90, 90], **lng** thuộc [-180, 180] theo hệ tọa độ được xác nhận; không nên giả định mọi hệ tọa độ là WGS84 nếu sản phẩm dùng chuẩn khác.

### Tình huống B — Bảy tham số không có nhóm rõ

~~~typescript
function renderReport(
  reportId: string,
  audience: string,
  locale: string,
  requestedAt: Date,
  includeCharts: boolean,
  dryRun: boolean,
  outputPath: string
): void {
  // ...
}
~~~

**Chẩn đoán:** dễ gặp Long Parameter List. Nhưng **reportId**, **locale**, **dryRun** và **outputPath** không tự hình thành một value object miền chung chỉ vì là tham số của cùng hàm. Một **RenderReportOptions/Command** với tên trường có thể cải thiện API nếu hợp đồng use case cần, đồng thời nên kiểm tra liệu hàm đang trộn quá nhiều trách nhiệm hay không.

### Tình huống C — Một email duy nhất

~~~typescript
function sendReceiptTo(email: string): void {
  // ...
}
~~~

**Chẩn đoán:** chỉ một tham số, không có Data Clumps hay Long Parameter List. Nếu hệ thống cần phân biệt email đã xác minh với email tự do, kiểm tra định dạng hoặc trạng thái xác thực, có thể có Primitive Obsession. Nếu không, string với validation ở ranh giới có thể đủ. Đừng tạo nhiều class chỉ vì muốn tránh primitive.

### Tình huống D — start/end trùng cú pháp nhưng khác biên

Một bộ lọc log dùng **start <= t < end**, còn một lịch đặt phòng dùng cả hai ngày **bao gồm ngày kết thúc**. Cả hai đều truyền **startAt/endAt** qua vài hàm.

**Chẩn đoán:** có thể là hai Data Clumps **khác ngữ nghĩa**, không nên hợp nhất thành một **UniversalRange** thiếu quy tắc biên. Cần đặt tên type, giải thích inclusive/exclusive, timezone và thời điểm hiệu lực. Nếu muốn chia sẻ kiểu nền, vẫn phải bảo vệ hợp đồng từng miền.

### Tình huống E — Tạo object nhưng code smell vẫn còn

Nhóm đổi **amount, currency** thành **PaymentData {amount, currency}**, nhưng mọi service vẫn tự kiểm tra mã tiền, làm tròn khác nhau và cộng các khoản không cùng đơn vị.

**Chẩn đoán:** Parameter Object chỉ giảm số tham số; **Primitive Obsession về tiền tệ và quy tắc miền** chưa được xử lý. Cần xác nhận khái niệm Money, biểu diễn đơn vị, bất biến và nguồn quyết định tính toán trước khi chọn value object hoặc policy.

### Tình huống F — Cùng field nhưng hai snapshot độc lập

**DeliveryAddress** đã được chốt cho lô hàng, còn **CustomerSavedAddress** vẫn được khách chỉnh. Cùng có street/city/postalCode/countryCode.

**Chẩn đoán:** có thể tái sử dụng cấu trúc dữ liệu bất biến hoặc phép định dạng phù hợp; nhưng không dùng một object mutable chia sẻ hai vòng đời. Phải bảo vệ dữ liệu lịch sử và cập nhật đúng nơi có quyền sửa.

## 13. Bài tập tự kiểm tra

### Bài 1 — Gọi tên đúng code smell

Một hàm có 8 tham số, phần lớn chỉ dùng ở một chức năng duy nhất và không có nhóm dữ liệu ổn định. Một hàm khác có 2 tham số **amount** và **currency**, hai giá trị thường đi cùng trong nhiều module.

**Hỏi:** Hai trường hợp nên chẩn đoán thế nào?

**Gợi ý:** Hàm 8 tham số là ứng viên Long Parameter List, chưa chắc có Data Clumps. **amount + currency** là ứng viên Data Clumps và có thể Primitive Obsession nếu quy tắc tiền tệ không được bảo vệ. Xác minh cùng ngữ nghĩa và bất biến trước khi tạo Money.

### Bài 2 — Có nên gộp mọi start/end?

Lịch học, bộ lọc log và khoảng áp dụng ưu đãi đều dùng hai mốc **start/end**. Có người đề xuất một class **DateRange** dùng chung toàn hệ thống.

**Hỏi:** Cần xác nhận điều gì?

**Gợi ý:** So sánh **kiểu thời gian** (Date/Instant/LocalDate), timezone, khoảng đóng/mở, liệu cho phép bằng nhau, thời điểm hiệu lực và quyền sửa. Nếu các hợp đồng khác, tách khái niệm; có thể chia sẻ phép toán thuần nhưng không ép cùng một bất biến.

### Bài 3 — Nguyên nhân chưa được giải quyết

Nhóm đổi **createShipment(id, street, city, postalCode, countryCode)** thành **createShipment(id, address)**. Ba chức năng khác vẫn tự so sánh **countryCode === "VN"** để quyết định phí và điều kiện miễn.

**Hỏi:** Refactoring đã giải quyết hết rủi ro chưa?

**Gợi ý:** Đã giải quyết phần Data Clumps/Long Parameter List của lời gọi, nhưng **chính sách vận chuyển** có thể vẫn phân tán (Duplicate Code/Shotgun Surgery). Cần xem các nơi có đang quyết định cùng một quy tắc hay không và có nên tập trung policy, truyền kết quả.

### Bài 4 — Validation có phải chỉ là refactoring?

Trước đây địa chỉ có countryCode trống vẫn được ghi. Khi tạo **DeliveryAddress**, constructor bắt đầu từ chối giá trị trống.

**Hỏi:** Điều gì cần chú ý?

**Gợi ý:** Đây là thay đổi hành vi đối với input trước đây được chấp nhận. Nếu đúng yêu cầu, thêm validation với test và kế hoạch xử lý dữ liệu cũ; nếu chưa, trước tiên gom dữ liệu bảo toàn hành vi, rồi xác nhận chính sách trong thay đổi riêng.

### Bài 5 — Tách object quá rộng

Một class **RequestContext** có 25 field được truyền đến mọi helper. Từ khi thêm một field báo cáo, 12 module phụ thuộc context đều phải cập nhật. Chỉ 4 field thật sự cần cho shipping.

**Hỏi:** Có nên tiếp tục truyền toàn bộ RequestContext?

**Gợi ý:** Cần thu hẹp contract. Đặt kiểu **ShippingInput/DeliveryAddress** có dữ liệu tối thiểu nhưng đúng ý nghĩa, tách khỏi những trường dành cho authorization hoặc báo cáo. Parameter Object không nên trở thành một God Object.

### Bài 6 — Đảo hai tham số cùng kiểu

Hai lời gọi **calculateDistance(latitude, longitude)** và **calculateDistance(longitude, latitude)** đều biên dịch khi cả hai là **number**.

**Hỏi:** Có cách nào giảm lỗi?

**Gợi ý:** Dùng **GeoPoint {latitude, longitude}** hoặc một kiểu miền phù hợp với validation và test. Điều này xử lý nhóm dữ liệu và giảm nguy cơ đảo vị trí; nếu cần nhiều hệ tọa độ, hợp đồng phải ghi rõ hệ quy chiếu.

### Bài 7 — Một lần thêm trường mới

Trước refactor, thêm **provinceCode** buộc sửa sáu chữ ký hàm nhận cả cụm địa chỉ. Sau refactor, chỉ cần bổ sung trường vào **DeliveryAddress** và mapping đầu vào.

**Hỏi:** Kết luận refactor đã thành công hoàn toàn chưa?

**Gợi ý:** Đây là dấu hiệu cải thiện về giao diện, nhưng chưa đủ. Cần xem có thêm trường ở những nơi không cần, có làm thay đổi serialization, test và dữ liệu lịch sử không; chi phí hiểu, bất biến và khả năng sửa chính sách có tốt hơn không.

## 14. Mẫu ghi chú chẩn đoán trong code review

| Trường | Câu cần trả lời |
| --- | --- |
| **Triệu chứng** | Nhóm field/parameter nào lặp? Chữ ký nào dài? Primitive nào thiếu ngữ nghĩa? |
| **Khái niệm được nghi ngờ** | Nhóm biểu diễn Address, Money, TimeInterval, GeoPoint hay chỉ là dữ liệu của một lần gọi? |
| **Bằng chứng đi cùng** | Các giá trị thường được tạo, truyền, validate, lưu và đổi cùng nhau ở đâu? |
| **Bất biến và đơn vị** | Có điều kiện liên trường, hợp đồng giá trị hợp lệ, đơn vị hoặc lifecycle riêng không? |
| **Caller và ranh giới** | Hàm nào dùng cả nhóm, hàm nào chỉ dùng một phần? Có API/DTO hoặc snapshot lịch sử? |
| **Giả thuyết khác** | Nhóm có thể chỉ tình cờ giống cú pháp, thuộc hai chính sách độc lập hoặc định dạng giao thức không? |
| **Tác động thực tế** | Đảo tham số, bỏ sót field, vi phạm bất biến hoặc sửa nhiều nơi đã xảy ra chưa? |
| **Refactoring vừa đủ** | Giữ nguyên, Introduce Parameter Object, Preserve Whole Object, Value Object, Extract Class hay command object? |
| **Test và bảo toàn hành vi** | Những ca biên, lỗi runtime, serialization và dữ liệu lịch sử nào phải giữ? |
| **Điều kiện thành công** | Caller dễ đọc hơn, phạm vi thay đổi giảm, trách nhiệm rõ, không tăng coupling và các test phù hợp đạt. |

## Ghi nhớ

- **Data Clumps**: các giá trị **liên hệ về ý nghĩa** và thường xuất hiện cùng nhau; xem xét nhóm dữ liệu trước khi quyết định đặt tên và đóng gói.
- **Primitive Obsession**: kiểu nguyên thủy **không diễn đạt hoặc bảo vệ đủ** ngữ nghĩa, đơn vị, giá trị hợp lệ hay bất biến của miền; có thể xảy ra ngay với một tham số.
- **Long Parameter List**: chữ ký hàm khiến **caller khó truyền, hiểu hoặc thay đổi** nhiều đối số; danh sách dài không tự động chứng minh Data Clumps.
- **Ba smell có thể giao nhau nhưng không đồng nghĩa.** Một parameter object có thể làm API ngắn hơn mà chưa xử lý bất biến miền; một value object có thể hữu ích dù hàm chỉ có một tham số.
- **Refactoring theo ngữ cảnh**: đọc caller, hợp đồng, dữ liệu và lịch sử thay đổi; dùng test để bảo toàn hành vi, tránh gom các khái niệm chỉ giống hình dạng.
- **Đủ đơn giản để dễ bảo trì**: chọn record, kiểu miền hoặc class có hành vi theo nhu cầu thực tế; không tạo “parameter bag” khổng lồ hay hệ thống class mới chỉ để giảm số tham số.

Khi bắt gặp một dãy tham số, hãy hỏi ba câu theo thứ tự: **“Các giá trị này có tạo thành một khái niệm chung không?”**, **“Kiểu hiện tại có bảo vệ ý nghĩa và bất biến của khái niệm đó không?”**, và **“Cách truyền dữ liệu hiện tại có làm người gọi khó dùng hàm không?”**. Từng câu trả lời dẫn đến một dạng refactoring khác nhau, và chỉ bằng chứng trong mã cùng yêu cầu nghiệp vụ mới cho biết mức thay đổi nào thực sự cần thiết.
