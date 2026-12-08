# Nhận diện điều kiện lựa chọn bị lặp (Repeated Switches / Switch Statements)

> **Chương:** Điều kiện lặp lại (Repeated Conditionals)  
> **Trọng tâm:** Nhận ra khi cùng một quyết định phân loại được thực hiện bằng nhiều chuỗi **switch**, **if/else**, toán tử ba ngôi hoặc bảng kiểm tra mã loại rải rác. Xác minh **chủ sở hữu quyết định**, các biến thể thực sự, sự trùng lặp về tri thức và tác động khi thêm một trường hợp, rồi chọn cách tổ chức đủ đơn giản. Không mặc định mọi **switch** là code smell hay phải thay bằng đa hình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Repeated Switches** và phân biệt **các nhánh kiểm tra cùng một loại dữ liệu ở nhiều nơi** với nhiều câu lệnh **switch** độc lập, hợp lệ.
2. Tìm điểm quyết định chung: **discriminator** (trường xác định loại), tập giá trị hợp lệ, hành vi theo từng loại và nơi sở hữu quy tắc.
3. Đánh giá rủi ro khi thêm loại mới phải sửa nhiều nơi, các nhánh xử lý thiếu, **default** nuốt lỗi, luật nghiệp vụ mâu thuẫn hoặc nhánh tích hợp không đồng bộ.
4. Chọn giữa **giữ một switch rõ ràng**, **Extract Function**, **Move Method**, **bảng tra cứu**, **Replace Conditional with Polymorphism**, **Strategy**, hoặc **state machine** theo bằng chứng.
5. Bảo vệ thay đổi bằng test theo từng loại, xử lý giá trị không hợp lệ, điều kiện biên, thứ tự tác dụng phụ, hợp đồng API và phản chứng trước khi refactoring.

## 1. Repeated Switches thực sự là gì?

Một câu lệnh **switch** là công cụ điều khiển luồng bình thường. Nó có thể là cách ngắn gọn nhất để ánh xạ một giá trị vào một kết quả:

~~~typescript
type TrafficLight = "RED" | "YELLOW" | "GREEN";

function lightLabel(light: TrafficLight): string {
  switch (light) {
    case "RED": return "Dừng";
    case "YELLOW": return "Chú ý";
    case "GREEN": return "Đi";
  }
}
~~~

Chỉ vì hàm này có **switch** không có nghĩa nó cần Strategy, class con hoặc factory. Nếu có ba giá trị cố định, một nơi quyết định và các nhánh dễ hiểu, **switch có thể là thiết kế đúng**.

**Repeated Switches** trở thành ứng viên code smell khi **cùng một lựa chọn theo loại** được biểu diễn ở nhiều nơi, thường với cùng tập **case** và cùng lý do thay đổi, khiến khi thêm hoặc sửa một loại, nhóm phải cập nhật nhiều chuỗi điều kiện khác nhau.

Ví dụ, hệ thống giao hàng quyết định theo **deliveryMode**:

~~~typescript
// Nơi 1: tính phí
if (mode === "EXPRESS") feeVnd = 60_000;

// Nơi 2: tính thời gian
if (mode === "EXPRESS") etaDays = 1;

// Nơi 3: thông báo
if (mode === "EXPRESS") label = "Giao nhanh";
~~~

Nếu ba nơi đang mô tả **cùng một gói lựa chọn giao hàng**, chúng có thể tạo thành tri thức bị phân tán: thêm **SAME_DAY** sẽ buộc sửa cả ba, rất dễ quên một nhánh. Nhưng nếu ba nơi thuộc **các chính sách hoàn toàn độc lập**, việc gộp chúng chỉ vì cùng xuất hiện chuỗi **"EXPRESS"** có thể tạo coupling sai.

### 1.1. Không bắt buộc phải viết bằng từ khóa **switch**

Các cách sau đều có thể là biểu hiện của **cùng một hệ thống phân nhánh**:

~~~typescript
switch (paymentMethod) {
  case "CARD": /* ... */ break;
  case "WALLET": /* ... */ break;
}

if (paymentMethod === "CARD") {
  // ...
} else if (paymentMethod === "WALLET") {
  // ...
}

const icon = paymentMethod === "CARD" ? "card" : "wallet";

const handler = handlers[paymentMethod];
~~~

Đặc điểm cần tìm là **nhiều nơi cùng biết danh sách loại và tự phân nhánh theo loại**, không phải số lần xuất hiện ký tự **switch**. Một bảng handler cũng có thể là “switch phân tán” nếu mỗi module duy trì bảng riêng với giá trị không nhất quán.

### 1.2. Liên hệ với những code smell khác

| Code smell | Mối liên hệ | Khác biệt cần lưu ý |
| --- | --- | --- |
| **Repeated Switches** | Các lựa chọn theo cùng discriminator lặp ở nhiều nơi. | Một switch đơn lẻ rõ ràng chưa phải smell. |
| **Duplicate Code** | Nhiều nơi sao chép quy tắc theo loại. | Hai switch có cú pháp giống nhau vẫn có thể thuộc hai quyết định độc lập. |
| **Shotgun Surgery** | Thêm một loại phải sửa nhiều module/consumer. | Thêm loại mới có thể hợp lệ khi từng hệ thống có hợp đồng riêng cần cập nhật. |
| **Primitive Obsession** | Loại được biểu diễn bằng string/number tự do, có nguy cơ gõ sai. | Enum/union type ngăn một số lỗi kiểu nhưng chưa tập trung quy tắc. |
| **Large Class** | Một class chứa nhiều switch cho nhiều trách nhiệm. | Đưa tất cả switch vào một God Class không phải hướng giải quyết tốt. |
| **Feature Envy** | Phương thức ở lớp A phân nhánh bằng field loại của B để quyết định hành vi của B. | Đọc type để hiển thị hoặc tích hợp không tự chứng minh Feature Envy. |
| **Long Method** | Nhiều nhánh điều kiện làm tăng độ lồng và cognitive complexity. | Một hàm dài do thuật toán thống nhất không nhất thiết có repeated decisions. |
| **Speculative Generality** | Vội thay hai nhánh thành framework Strategy/registry dùng cho biến thể chưa có. | Giải pháp tốt cần tương xứng với biến thể và caller thực sự. |

## 2. Dấu hiệu để nghi ngờ điều kiện lựa chọn bị lặp

### 2.1. Cùng một trường xác định loại xuất hiện trong nhiều **switch**

~~~typescript
switch (order.deliveryMode) {
  case "STANDARD": /* tính phí */ break;
  case "EXPRESS": /* tính phí */ break;
  case "PICKUP": /* tính phí */ break;
}

switch (order.deliveryMode) {
  case "STANDARD": /* dự kiến giao */ break;
  case "EXPRESS": /* dự kiến giao */ break;
  case "PICKUP": /* dự kiến giao */ break;
}
~~~

Các trường **deliveryMode**, **paymentMethod**, **documentType**, **orderStatus**, **notificationChannel** thường là discriminator. Tìm chúng trong nhiều hàm/module, nhưng phải hỏi tiếp **các switch đang mô tả cùng một khái niệm hay các hợp đồng riêng?**

### 2.2. Mỗi khi thêm loại mới, cùng một yêu cầu chạm nhiều nơi

Ví dụ yêu cầu thêm **SAME_DAY** kéo theo sửa:

1. Hàm tính phí.
2. Hàm ước lượng ngày giao.
3. Danh sách tùy chọn trong UI.
4. Nhãn giao hàng.
5. Email xác nhận.
6. Payload gửi đối tác.

Danh sách này mới chỉ là **bản đồ tác động**. Một số phần có thể độc lập hợp lệ: UI, email và adapter của đối tác có hợp đồng riêng. Nhưng nếu cả ba hàm **tính phí/ETA/nhãn nội bộ** sao chép cùng một bảng gói dịch vụ, đó có thể là **một nguồn tri thức bị nhân bản**.

Không đo mức độ smell chỉ bằng số file bị sửa. Hãy xem nơi nào **tự quyết định cùng một quy tắc**, nơi nào **chỉ tiêu thụ kết quả của một quyết định**.

### 2.3. Danh sách case không đồng bộ

~~~typescript
function label(method: string): string {
  switch (method) {
    case "CARD": return "Thẻ";
    case "BANK_TRANSFER": return "Chuyển khoản";
    default: return "Khác";
  }
}

function canRefund(method: string): boolean {
  switch (method) {
    case "CARD": return true;
    // BANK_TRANSFER bị bỏ sót: default trả false.
    default: return false;
  }
}
~~~

Chỉ nhìn mã chưa biết **chuyển khoản có được hoàn tiền không**. Việc không có nhánh có thể là bug hoặc quy tắc nghiệp vụ chủ ý. Điều đáng điều tra là: **tập loại hợp lệ có được định nghĩa ở một nơi, và mỗi quyết định đã xử lý từng loại theo đúng chính sách chưa?**

Một **default** bao trùm có thể làm loại mới không bị compiler nhắc tới. Nhưng không phải cứ có **default** là sai: tại ranh giới dữ liệu ngoài, default có thể cần để **từ chối loại không hỗ trợ một cách rõ ràng**.

### 2.4. Giá trị loại và chính sách bị trộn với nhau

~~~typescript
if (order.status === "PAID") {
  // Có thể phát hành hóa đơn.
}

if (order.status === "PAID") {
  // Có thể giao hàng nếu kho và địa chỉ đã sẵn sàng.
}
~~~

Hai nơi cùng xét **"PAID"**, nhưng điều kiện **phát hành hóa đơn** và **giao hàng** không hoàn toàn giống nhau. Không được gom thành một hàm **isPaid()** rồi coi hai nghiệp vụ tương đương. Có thể chia sẻ **kiểu trạng thái và một bất biến miền**, còn chính sách ở từng use case vẫn cần tên và test riêng.

### 2.5. Kiểu dữ liệu lỏng cho phép thiếu nhánh mà không báo lỗi

~~~typescript
function iconForChannel(channel: string): string {
  if (channel === "EMAIL") return "mail";
  if (channel === "SMS") return "message";
  return "unknown";
}
~~~

Với **string**, thêm **PUSH** ở một nơi có thể không ảnh hưởng việc biên dịch các nơi khác. Tuy nhiên, đổi sang union type **"EMAIL" | "SMS" | "PUSH"** chỉ cải thiện kiểm tra kiểu; không tự quyết định ứng dụng phải hiển thị nhãn hay xử lý lỗi nào.

## 3. Phân biệt lặp cú pháp với lặp quyết định

Trước khi refactor, cần phân biệt **cùng một discriminator**, **cùng một tập loại** và **cùng một nguồn tri thức**. Ba điều này có liên hệ nhưng không tương đương.

| Cặp câu điều kiện | Có cần chung một nơi sở hữu? | Lý do |
| --- | --- | --- |
| Hai hàm cùng tự tính **phí giao EXPRESS = 60.000 VND**. | Thường đáng xem xét. | Có khả năng cùng chính sách phí được sao chép. |
| Pricing tính phí; UI chọn icon theo deliveryMode. | Chưa chắc. | Cùng loại nhưng lý do thay đổi và hợp đồng khác. |
| Hai adapter khác nhau ánh xạ **PAID** sang mã vendor. | Chưa chắc. | Mỗi vendor có hợp đồng và lịch nâng cấp độc lập. |
| Hai nơi cùng kiểm tra chuyển trạng thái **DRAFT → PAID**. | Đáng xem xét mạnh. | Luật chuyển trạng thái nên có chủ sở hữu để giữ bất biến. |
| Một switch trên **orderStatus**, một trên **deliveryMode**. | Không phải repeated switch cùng discriminator. | Hai miền phân loại độc lập. |
| Một mapper API và một serializer lưu trữ xử lý cùng union type. | Cần bảo vệ đầy đủ case, chưa chắc gộp. | Hợp đồng ngoài và lược đồ lưu trữ có thể khác nhau. |
| Ba component đều tự dựng nhãn gói **STANDARD/EXPRESS/PICKUP** bằng cùng văn bản. | Có thể chia sẻ dữ liệu nhãn hoặc localization. | Cùng nguồn tên hiển thị nếu sản phẩm xác nhận. |

**Câu hỏi cốt lõi:** nếu một trường hợp thay đổi, **những nơi nào bắt buộc cùng thay đổi bởi *cùng một quyết định nghiệp vụ*?** Những nơi đó là ứng viên tập trung hóa; các hệ thống có lý do thay đổi khác nhau nên được giữ ranh giới.

## 4. Ví dụ xuyên suốt: ba **switch** cho cùng lựa chọn giao hàng

Giả sử nền tảng bán sản phẩm học tập cung cấp ba phương thức giao hàng với hợp đồng **minh họa**:

| DeliveryMode | Phí (VND) | Thời gian dự kiến (ngày) | Nhãn tiếng Việt |
| --- | ---: | ---: | --- |
| **STANDARD** | 30.000 | 3 | Giao tiêu chuẩn |
| **EXPRESS** | 60.000 | 1 | Giao nhanh |
| **PICKUP** | 0 | 0 | Nhận tại điểm lấy hàng |

Để việc đối chiếu chính xác, ta giả định:

- Dữ liệu đầu vào đã được xác thực thuộc đúng ba mode; TypeScript sẽ kiểm tra mã nội bộ, còn JSON từ API cần được parse riêng.
- Bảng trên là **một catalogue gói dịch vụ** do cùng nhóm sở hữu; ba thuộc tính phí, ETA, nhãn đang được công bố cùng nhau theo lựa chọn.
- **PICKUP = 0 ngày** trong ví dụ nghĩa là có thể nhận ngay; nếu thực tế điểm lấy hàng cần chuẩn bị, ETA phải được mô hình hóa khác.
- Hàm chỉ trả dữ liệu dự kiến, **chưa** tính thuế, giảm giá, khoảng cách, rủi ro trễ giao hoặc gọi hãng vận chuyển.
- Giá trị phí là số nguyên VND; không tự suy ra bảng phí thực tế từ ví dụ.

### 4.1. Code ban đầu: cùng loại được quyết định ở ba nơi

~~~typescript
type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";

function assertNever(mode: never): never {
  throw new Error("Unsupported delivery mode: " + String(mode));
}

function feeVndBefore(mode: DeliveryMode): number {
  switch (mode) {
    case "STANDARD": return 30_000;
    case "EXPRESS": return 60_000;
    case "PICKUP": return 0;
    default: return assertNever(mode);
  }
}

function etaDaysBefore(mode: DeliveryMode): number {
  switch (mode) {
    case "STANDARD": return 3;
    case "EXPRESS": return 1;
    case "PICKUP": return 0;
    default: return assertNever(mode);
  }
}

function labelBefore(mode: DeliveryMode): string {
  switch (mode) {
    case "STANDARD": return "Giao tiêu chuẩn";
    case "EXPRESS": return "Giao nhanh";
    case "PICKUP": return "Nhận tại điểm lấy hàng";
    default: return assertNever(mode);
  }
}

type DeliveryOffer = Readonly<{
  feeVnd: number;
  etaDays: number;
  label: string;
}>;

function describeDeliveryBefore(mode: DeliveryMode): DeliveryOffer {
  return {
    feeVnd: feeVndBefore(mode),
    etaDays: etaDaysBefore(mode),
    label: labelBefore(mode)
  };
}
~~~

Ưu điểm của bản ban đầu: mỗi **switch** có đủ ba nhánh; **assertNever** tạo lỗi biên dịch nếu union được mở rộng mà có hàm chưa xử lý case. Nhờ đó, code chưa chắc đang sai.

Nhưng nếu **fee**, **ETA** và **label** là ba thuộc tính của **cùng gói dịch vụ** theo hợp đồng ví dụ, muốn biết toàn bộ định nghĩa **EXPRESS**, người đọc phải tìm ba hàm. Thêm mode mới phải sửa ba nơi theo cùng một yêu cầu.

### 4.2. Lập bảng quyết định trước khi sửa code

Thay vì refactor theo cảm giác “có ba switch”, hãy viết bảng trạng thái đúng như mục 4 và xác minh các câu hỏi:

1. Có chính xác **ba mode hợp lệ** trong hợp đồng hiện tại không?
2. Mỗi mode có **một phí, một ETA và một nhãn** được quy định cùng nhau không?
3. **PICKUP** có thực sự miễn phí, và ETA **0** có nghĩa gì?
4. Khi policy phí đổi, ETA/nhãn có buộc đổi cùng không? Nếu không, một catalogue chứa ba thuộc tính còn hợp lý không?
5. Có phụ phí theo địa điểm, khung giờ hoặc provider không xuất hiện trong ví dụ không?
6. Những client nào đang gọi **feeVndBefore**, **etaDaysBefore**, **labelBefore** riêng, có cần tương thích chữ ký không?

**Giả thuyết của bài học:** một **DeliveryOffer** đại diện cho gói phương thức đang được công bố cho người dùng, và một bảng dữ liệu theo mode là cấu trúc nhỏ nhất đủ diễn đạt điều đó.

### 4.3. Sơ đồ thay đổi quyền sở hữu quyết định

~~~mermaid
flowchart TD
  A["DeliveryMode"] --> B["feeVndBefore(): switch"]
  A --> C["etaDaysBefore(): switch"]
  A --> D["labelBefore(): switch"]
  B --> E["DeliveryOffer"]
  C --> E
  D --> E
  F["Định nghĩa gói dịch vụ\nmột nguồn dữ liệu"] --> G["definitionFor(mode)"]
  G --> H["DeliveryOffer gồm phí, ETA, nhãn"]
~~~

Phần trên là **ba nơi độc lập xác định thuộc tính theo cùng mode**. Phần dưới là **một nơi khai báo định nghĩa gói** rồi consumer lấy các trường cần thiết.

## 5. Giải pháp vừa đủ: bảng tra cứu có kiểu và hợp đồng rõ

Khi các nhánh chỉ trả **dữ liệu cố định**, bảng tra cứu thường dễ đọc hơn class hierarchy.

~~~typescript
type DeliveryDefinition = Readonly<{
  feeVnd: number;
  etaDays: number;
  label: string;
}>;

const DELIVERY_DEFINITIONS: Readonly<
  Record<DeliveryMode, DeliveryDefinition>
> = Object.freeze({
  STANDARD: Object.freeze({
    feeVnd: 30_000,
    etaDays: 3,
    label: "Giao tiêu chuẩn"
  }),
  EXPRESS: Object.freeze({
    feeVnd: 60_000,
    etaDays: 1,
    label: "Giao nhanh"
  }),
  PICKUP: Object.freeze({
    feeVnd: 0,
    etaDays: 0,
    label: "Nhận tại điểm lấy hàng"
  })
});

function definitionFor(mode: DeliveryMode): DeliveryDefinition {
  // Kiểm tra own property để cả dữ liệu runtime sai kiểu,
  // chẳng hạn "toString", không chui qua prototype chain.
  if (!Object.prototype.hasOwnProperty.call(DELIVERY_DEFINITIONS, mode)) {
    throw new Error("Unsupported delivery mode: " + String(mode));
  }
  return DELIVERY_DEFINITIONS[mode];
}

function describeDelivery(mode: DeliveryMode): DeliveryOffer {
  const definition = definitionFor(mode);
  return {
    feeVnd: definition.feeVnd,
    etaDays: definition.etaDays,
    label: definition.label
  };
}
~~~

Trong TypeScript, **Record<DeliveryMode, DeliveryDefinition>** yêu cầu đủ các key của union tại thời điểm biên dịch khi khai báo object literal. Bảng trên dùng **Object.freeze** cả object ngoài lẫn object từng mode để hạn chế chỉnh dữ liệu ở runtime trong phạm vi các trường nguyên thủy này. Nếu dữ liệu có object lồng, đóng băng nông không đủ.

**Không đặt bảng trong một global mutable registry** chỉ vì muốn loại bỏ switch. Bảng là hằng data theo module, còn quyết định diễn đạt rõ tại **definitionFor**. Nếu policy thực sự khác theo thị trường/ngày, dữ liệu cần được chọn theo context/phiên bản chứ không dùng một bảng cố định cho mọi nơi.

### 5.1. Giữ API cũ để migration khi cần

Nếu nhiều caller đang gọi hàm riêng và chưa thể chuyển hết trong một bước, có thể giữ adapter mỏng:

~~~typescript
function feeVnd(mode: DeliveryMode): number {
  return definitionFor(mode).feeVnd;
}

function etaDays(mode: DeliveryMode): number {
  return definitionFor(mode).etaDays;
}

function label(mode: DeliveryMode): string {
  return definitionFor(mode).label;
}
~~~

Đây là ba **điểm đọc** cùng một bảng, không còn ba nguồn định nghĩa mode. Một hàm wrapper ngắn **có thể có giá trị tương thích** nếu chữ ký được dùng bởi các module khác. Chỉ xóa adapter khi caller/contract đã được kiểm tra.

### 5.2. Vì sao không dùng chung object trả về cho mọi consumer?

**DeliveryOffer** là một đối tượng nhỏ có hợp đồng rõ, nhưng không cần truyền toàn bộ nó vào mọi hàm. Một hàm chỉ tính phí có thể gọi **definitionFor(mode).feeVnd**; component nhãn có thể chỉ nhận **label** hoặc ID localization.

Điểm tập trung là **định nghĩa gói theo mode**, không phải ép tất cả consumer phụ thuộc đồng thời vào phí, ETA và giao diện.

### 5.3. Dấu hiệu rằng bảng dữ liệu **chưa đủ**

Nếu ETA phụ thuộc vùng giao hàng, lịch nghỉ và tải kho, hoặc phí được tính theo trọng lượng, một record chứa số cố định có thể không còn mô tả chính sách đúng. Cần xác nhận input và kết quả thực:

~~~typescript
type DeliveryQuoteInput = Readonly<{
  mode: DeliveryMode;
  destinationZone: string;
  weightGrams: number;
  orderedAt: Date;
}>;
~~~

Ví dụ này chỉ minh họa những **chiều biến thiên có thể có**, không có nghĩa phải thêm chúng vào API hiện tại. Khi yêu cầu thật xuất hiện, có thể dùng một **policy function** nhận context hoặc các strategy khác nhau theo hành vi. Đừng thiết kế rule engine chỉ dựa trên khả năng tưởng tượng.

## 6. Test bảo toàn hành vi và phát hiện thiếu nhánh

Đối với ba hàm **feeVndBefore/etaDaysBefore/labelBefore**, test không nên chỉ so sánh **trước = sau**, vì hai phiên bản có thể cùng sai quy tắc. Dùng **kỳ vọng độc lập** từ hợp đồng minh họa.

### 6.1. Bảng regression theo từng loại

| Mode | Phí kỳ vọng | ETA kỳ vọng | Nhãn kỳ vọng | Ghi chú |
| --- | ---: | ---: | --- | --- |
| STANDARD | 30.000 | 3 | Giao tiêu chuẩn | Đường phổ thông. |
| EXPRESS | 60.000 | 1 | Giao nhanh | Không dùng nhầm fee STANDARD. |
| PICKUP | 0 | 0 | Nhận tại điểm lấy hàng | **0** phải được giữ, không dùng phép fallback truthy. |
| Giá trị ngoài union | Ném lỗi có kiểm soát. | Ném lỗi. | Ném lỗi. | Dữ liệu ngoài phải được parse trước. |

### 6.2. Ví dụ test Jest/Vitest

Đoạn test giả định các kiểu/hàm trong mục 4 và 5 đã được định nghĩa hoặc import. Trong codebase thật, hai snapshot **before/after** có thể sống cùng giai đoạn migration, sau đó bỏ bản cũ.

~~~typescript
describe("delivery mode refactoring", () => {
  const cases: Array<{
    mode: DeliveryMode;
    expected: DeliveryOffer;
  }> = [
    {
      mode: "STANDARD",
      expected: {
        feeVnd: 30_000,
        etaDays: 3,
        label: "Giao tiêu chuẩn"
      }
    },
    {
      mode: "EXPRESS",
      expected: {
        feeVnd: 60_000,
        etaDays: 1,
        label: "Giao nhanh"
      }
    },
    {
      mode: "PICKUP",
      expected: {
        feeVnd: 0,
        etaDays: 0,
        label: "Nhận tại điểm lấy hàng"
      }
    }
  ];

  it.each(cases)("keeps offer for $mode", ({ mode, expected }) => {
    expect(describeDeliveryBefore(mode)).toEqual(expected);
    expect(describeDelivery(mode)).toEqual(expected);
  });

  it("rejects unsupported data even when bypassing TS types", () => {
    const invalid = "DRONE" as DeliveryMode;
    expect(() => describeDeliveryBefore(invalid))
      .toThrow("Unsupported delivery mode");
    expect(() => describeDelivery(invalid))
      .toThrow("Unsupported delivery mode");
  });

  it("does not treat prototype properties as delivery modes", () => {
    const invalid = "toString" as DeliveryMode;
    expect(() => describeDelivery(invalid))
      .toThrow("Unsupported delivery mode");
  });
});
~~~

Kiểm thử **"toString"** là lời nhắc rằng một object JavaScript thường kế thừa thuộc tính từ prototype; nếu tra bằng **DELIVERY_DEFINITIONS[mode]** rồi chỉ kiểm tra truthy, key không phải mode hợp lệ vẫn có thể bị chấp nhận. Với đầu vào chưa tin cậy, validation là cần thiết ngay cả khi code có union type.

### 6.3. Đường nhập dữ liệu ngoài phải được kiểm tra runtime

~~~typescript
function parseDeliveryMode(raw: unknown): DeliveryMode {
  if (raw === "STANDARD" || raw === "EXPRESS" || raw === "PICKUP") {
    return raw;
  }
  throw new Error("Unsupported delivery mode");
}

const mode = parseDeliveryMode(requestBody.mode);
const offer = describeDelivery(mode);
~~~

Ở ví dụ trên, **requestBody** là dữ liệu JSON do caller cung cấp, chưa được coi là tin cậy. **as DeliveryMode** không kiểm tra runtime; parser mới thực sự xác nhận giá trị. Trong ứng dụng thật phải xử lý lỗi theo hợp đồng HTTP/API và phân biệt loại không hỗ trợ với payload bị thiếu hoặc sai cấu trúc nếu yêu cầu.

### 6.4. Một kết quả trả về không chứng minh mọi hành vi được giữ

Nếu switch cũ còn gọi SDK, ghi log, update DB hoặc phát sự kiện, bảng chỉ chứa fee/ETA/label **không giữ được các tác dụng phụ đó**. Cần inventory đường side effect và test:

- Thứ tự các bước trước/sau khi gọi provider.
- Hành vi khi provider lỗi hoặc timeout.
- Retry, idempotency và trạng thái đã ghi.
- Mapping lỗi của SDK sang lỗi miền.
- Sự khác biệt trong các nhánh mặc định, nhánh không hỗ trợ và dữ liệu cũ.

Ví dụ của bài là **hàm thuần chỉ đọc dữ liệu**, nên phép refactor sang bảng tương đối đơn giản. Đừng suy rộng kết luận đó cho mọi switch.

## 7. Phát hiện thiếu case bằng kiểu và kiểm thử

Một lý do phổ biến khiến repeated switches nguy hiểm là **khi thêm một loại mới, người sửa không biết còn những nơi nào phải cập nhật**.

### 7.1. Dùng union type và kiểm tra exhaustiveness

~~~typescript
type PaymentKind = "CARD" | "BANK_TRANSFER";

function assertUnreachable(x: never): never {
  throw new Error("Unexpected payment kind: " + String(x));
}

function paymentLabel(kind: PaymentKind): string {
  switch (kind) {
    case "CARD": return "Thẻ";
    case "BANK_TRANSFER": return "Chuyển khoản";
    default: return assertUnreachable(kind);
  }
}
~~~

Nếu đổi **PaymentKind** thành **"CARD" | "BANK_TRANSFER" | "WALLET"** mà chưa thêm nhánh, biến **kind** ở **default** sẽ không còn là **never**, tạo lỗi kiểu khi compile TypeScript. Đây là lợi ích của **exhaustive switch**.

**Giới hạn:** TypeScript chỉ kiểm tra giá trị ở mã đã được type-check; dữ liệu JSON sai/không hỗ trợ vẫn có thể vào runtime nếu không được parse. Ngoài ra, một nhánh **default: return "Khác"** có thể làm compiler không nhắc người sửa về trường hợp mới.

### 7.2. Record cũng giúp kiểm tra danh sách loại

~~~typescript
type CurrencyCode = "VND" | "USD";

const currencySymbol: Record<CurrencyCode, string> = {
  VND: "₫",
  USD: "$"
};
~~~

Khi bổ sung **EUR**, khai báo object literal có **Record<CurrencyCode, string>** thiếu key **EUR** sẽ lỗi biên dịch. Nhưng một bảng dữ liệu chưa chắc bảo đảm **mọi consumer** dùng bảng đó: các nhánh điều kiện cũ có thể vẫn tồn tại ở module khác.

Sau refactor, tìm lại **discriminator** để kiểm tra những đường quyết định cũ đã được chuyển hoặc có lý do tồn tại độc lập.

### 7.3. Test tập giá trị, không chỉ các case phổ biến

Với **DeliveryMode**, test đầy đủ ba mode, giá trị không hỗ trợ và ranh giới 0. Với vòng đời đơn hàng, test **từng trạng thái và từng chuyển trạng thái hợp lệ/bị cấm**; việc thiếu một case thường nghiêm trọng hơn khi nó tác động tiền, quyền truy cập hoặc trạng thái thanh toán.

**Coverage dòng/nhánh** giúp tìm nơi chưa được kiểm thử nhưng không tự chứng minh **policy đúng**. Cần expected result độc lập từ hợp đồng nghiệp vụ.

## 8. Khi nào nên giữ **switch** thay vì tạo bảng?

Một **switch** là lựa chọn tốt nếu:

- Chỉ có **một nơi** quyết định hành vi, không có nhiều bản sao tri thức.
- Số nhánh nhỏ và các nhánh có ý nghĩa rõ.
- Mỗi case gồm một vài bước đơn giản, không có side effect phức tạp.
- Tập loại ổn định; compiler/test có thể bắt case mới.
- Bảng tra cứu không làm mã rõ hơn vì nhánh cần logic chứ không chỉ dữ liệu.

Ví dụ:

~~~typescript
type UserRole = "VIEWER" | "EDITOR" | "ADMIN";

function canEdit(role: UserRole): boolean {
  switch (role) {
    case "VIEWER": return false;
    case "EDITOR": return true;
    case "ADMIN": return true;
    default: return assertNever(role);
  }
}
~~~

Hàm này có trách nhiệm rõ. Không có bằng chứng phải tạo ba class **ViewerRoleStrategy**, **EditorRoleStrategy**, **AdminRoleStrategy**. Nhưng nếu quyền thật phức tạp theo tài nguyên, vai trò và ngữ cảnh, phép kiểm tra **canEdit** đơn giản có thể không đủ; cần domain policy được xác nhận.

### 8.1. Khi một bảng tra cứu có thể **làm sai kiến trúc**

Một bảng toàn cục:

~~~typescript
const MODE_RULES = {
  STANDARD: { shippingFeeVnd: 30_000, marketingBanner: "A" },
  EXPRESS: { shippingFeeVnd: 60_000, marketingBanner: "B" }
};
~~~

đang ghép **quy tắc phí giao** với **chiến dịch marketing** chỉ vì cùng dùng mode. Nếu hai nhóm thay đổi các field độc lập, bảng chung có thể tăng coupling và vòng đời release. Có thể giữ kiểu **DeliveryMode** chung, còn bảng phí do shipping quản lý và nội dung marketing do UI/marketing quản lý.

**Một quyết định nên có một nguồn; nhiều quyết định có lý do thay đổi khác nhau không cần một owner giả.**

### 8.2. “Thêm loại phải sửa nhiều nơi” đôi khi là đúng

Thêm một phương thức thanh toán mới có thể thực sự đòi:

1. Tích hợp một SDK khác.
2. Quy tắc đối soát và hoàn tiền khác.
3. Luồng giao diện xác thực khác.
4. Schema báo cáo cho kế toán.
5. Test bảo mật và tích hợp riêng.

Tập trung toàn bộ vào **PaymentMethodGodFactory** chỉ để có một file đổi là sai. Những thay đổi khác trách nhiệm có thể cần phối hợp nhưng không nhất thiết là repeated switch có thể gộp. Mục tiêu là **các nơi chia sẻ một quyết định không bị lệch**, không phải xóa mọi điểm chạm có chủ đích.

## 9. Khi nào dùng Strategy hoặc đa hình?

Khi các nhánh không chỉ trả dữ liệu mà thực thi **những thuật toán khác nhau**, có trạng thái hoặc dependency riêng, Strategy/đa hình có thể phù hợp. Điều kiện là có **biến thể hành vi thực**, không phải “biết đâu sau này có thêm 20 loại”.

### 9.1. Ví dụ: kênh gửi thông báo có I/O khác nhau

Giả sử ứng dụng thực sự hỗ trợ **EMAIL**, **SMS** và **PUSH**. Mỗi kênh dùng provider khác và có logic xử lý lỗi, giới hạn, template riêng.

~~~typescript
type NotificationChannel = "EMAIL" | "SMS" | "PUSH";

type NotificationMessage = Readonly<{
  recipientId: string;
  content: string;
}>;

interface NotificationSender {
  send(message: NotificationMessage): Promise<void>;
}

class NotificationDispatcher {
  constructor(
    private readonly senders:
      Readonly<Record<NotificationChannel, NotificationSender>>
  ) {}

  async send(
    channel: NotificationChannel,
    message: NotificationMessage
  ): Promise<void> {
    const sender = this.senders[channel];
    if (!sender) throw new Error("Unsupported notification channel");
    await sender.send(message);
  }
}
~~~

Ở đây sự khác nhau nằm trong **các implementation** của **NotificationSender**, còn dispatcher chỉ chọn kênh. **Record<NotificationChannel, NotificationSender>** giúp khi tạo dispatcher có đủ sender trong mã TypeScript được type-check. Ở ranh giới input bên ngoài vẫn cần xác nhận channel hợp lệ.

Trong codebase thật, thay vì cho mọi module tự viết **switch(channel) → gọi email/sms/push**, các caller dùng cùng dispatcher với trách nhiệm rõ. Có thể có DI để cung cấp sender thật hoặc fake.

### 9.2. Khi Strategy gây overengineering

Nếu ba nhánh chỉ trả:

~~~typescript
switch (mode) {
  case "STANDARD": return 30_000;
  case "EXPRESS": return 60_000;
  case "PICKUP": return 0;
}
~~~

thì tạo **StandardFeeStrategy**, **ExpressFeeStrategy**, **PickupFeeStrategy**, **FeeStrategyFactory**, **FeeRegistry** có thể làm tăng số khái niệm hơn giá trị mang lại. Một **Record/Map** có thể đủ, thậm chí một switch vẫn phù hợp nếu chỉ một nơi dùng.

**Phương án tối ưu không phải luôn là đa hình.** Hãy chọn theo độ khác nhau của hành vi, ownership, tính mở rộng được xác nhận và chi phí test.

### 9.3. Đa hình không nhất thiết phải là class hierarchy

Trong TypeScript, có thể chọn các hàm có cùng chữ ký:

~~~typescript
type FeeRule = (subtotalVnd: number) => number;

const feeRules: Readonly<Record<"STANDARD" | "EXPRESS", FeeRule>> = {
  STANDARD: () => 30_000,
  EXPRESS: () => 60_000
};
~~~

Kiểu function phù hợp cho thuật toán thuần, không có lifecycle hoặc dependency phức tạp. Với provider I/O cần cấu hình, timeout, retry và test double, object có interface hoặc adapter có thể dễ quản lý hơn.

Điểm quan trọng là **có một hợp đồng lựa chọn hành vi**, không phải nhất thiết có kế thừa OOP.

## 10. Khi nhiều điều kiện biểu diễn trạng thái, hãy xem state machine

Repeated Switches thường xuất hiện quanh **vòng đời trạng thái**:

~~~typescript
switch (order.status) {
  case "DRAFT": /* nút thanh toán */ break;
  case "PAID": /* nút giao hàng */ break;
  case "SHIPPED": /* nút xác nhận */ break;
}

switch (order.status) {
  case "DRAFT": /* allowed action */ break;
  case "PAID": /* allowed action */ break;
  case "SHIPPED": /* allowed action */ break;
}
~~~

Nếu các nơi chỉ cần **hiển thị** hoặc **định dạng**, bảng nhãn có thể đủ. Nhưng nếu bài toán là **ai được chuyển trạng thái nào sang trạng thái nào**, một bảng chuyển trạng thái hoặc method trên entity có thể đúng hơn.

### 10.1. Phân biệt trạng thái và sự kiện

Giả sử:

| Trạng thái hiện tại | Hành động | Trạng thái tiếp theo |
| --- | --- | --- |
| DRAFT | pay | PAID |
| PAID | ship | SHIPPED |
| SHIPPED | confirmDelivery | COMPLETED |

Một bảng chuyển trạng thái có thể làm lộ những cặp **không được phép**. Tuy nhiên, thực tế có thể còn hoàn tiền, hủy, tranh chấp hoặc điều kiện kho; không được suy ra từ bảng tối giản này rằng mọi giao dịch đều chỉ theo tuyến tính.

### 10.2. Quy tắc chuyển trạng thái nên có owner

~~~typescript
type OrderStatus = "DRAFT" | "PAID" | "SHIPPED" | "COMPLETED";

function nextStatus(
  current: OrderStatus,
  action: "pay" | "ship" | "confirmDelivery"
): OrderStatus {
  if (current === "DRAFT" && action === "pay") return "PAID";
  if (current === "PAID" && action === "ship") return "SHIPPED";
  if (current === "SHIPPED" && action === "confirmDelivery") {
    return "COMPLETED";
  }
  throw new Error("Invalid order transition");
}
~~~

Đây là một hàm đơn giản đủ diễn đạt những chuyển trạng thái minh họa. Nếu nhiều module tự kiểm tra same transition, tập trung **nextStatus** hoặc một method miền ở owner phù hợp giúp giảm rủi ro lệch luật. Khi trạng thái hoặc điều kiện phức tạp, cân nhắc mô hình state machine với bảng/guard/action có test.

**Không cho rằng một hàm thuần thay thế transaction:** cập nhật trạng thái bền vững vẫn cần quyền truy cập, kiểm tra phiên bản và consistency khi nhiều request cùng xử lý đơn.

## 11. Những rủi ro dễ làm thay đổi hành vi khi refactor **switch**

### 11.1. **Fall-through** là hành vi thực thi

Trong JavaScript, **switch** không tự dừng ở cuối một **case** nếu không có **break/return/throw**:

~~~typescript
let result = "";

switch (level) {
  case "GOLD":
    result += "priority;";
    // Có chủ ý chạy tiếp?
  case "SILVER":
    result += "support;";
    break;
  default:
    result += "basic;";
}
~~~

Nếu **level = "GOLD"**, kết quả là **"priority;support;"**. Khi chuyển sang bảng hoặc Strategy, chỉ chọn một case có thể làm mất tác dụng rơi qua. Cần xác minh fall-through là chính sách hay bug, rồi test đúng hành vi được yêu cầu; không tự “sửa gọn” mà thay kết quả.

### 11.2. Thứ tự điều kiện có thể ảnh hưởng kết quả

~~~typescript
if (customer.isVip) return "VIP";
if (customer.isEmployee) return "EMPLOYEE";
return "REGULAR";
~~~

Khách có thể vừa VIP vừa là nhân viên. Đảo hai dòng sẽ đổi ưu tiên. Khi chuyển sang **table/dispatch**, phải xác định **precedence**. Một bảng keyed theo một discriminator chỉ phù hợp nếu mỗi trường hợp có **khóa lựa chọn rõ và độc lập**; nhiều điều kiện chồng lấn có thể cần policy có thứ tự hoặc quy tắc ưu tiên được xác nhận.

### 11.3. **default** có thể che trường hợp mới

~~~typescript
switch (status) {
  case "PAID": return "paid";
  case "CANCELLED": return "cancelled";
  default: return "pending";
}
~~~

Nếu thêm **REFUNDED**, nó âm thầm trở thành **pending**. Việc này có thể sai về nghiệp vụ. Hãy tách **trạng thái hợp lệ chưa được xử lý** khỏi **dữ liệu bên ngoài không hỗ trợ**: exhaustive check ở code nội bộ và parser/error boundary ở đầu vào.

### 11.4. Phép tra cứu với **||** làm mất các giá trị falsy hợp lệ

~~~typescript
const fee = feeByMode[mode] || 30_000;
~~~

Với **PICKUP = 0**, phép **||** coi 0 là falsy và trả **30_000**. Nếu cần fallback cho dữ liệu có thể thiếu, dùng **??** chỉ xử lý null/undefined và phải kiểm tra key hợp lệ ở ranh giới:

~~~typescript
const fee = feeByMode[mode] ?? (() => {
  throw new Error("Unsupported delivery mode");
})();
~~~

Nhưng **??** vẫn không xác nhận string **mode** thuộc union hợp lệ nếu bảng có prototype hoặc getter bất ngờ. Với dữ liệu ngoài, parser và tra cứu **own property** hoặc **Map** là cách rõ hơn.

### 11.5. Kết quả tính và tác dụng phụ không tự bảo toàn

Một nhánh có thể:

1. Ghi trạng thái vào DB.
2. Gửi yêu cầu tới provider.
3. Phát sự kiện.
4. Trả kết quả.

Khi đưa logic sang class strategy, thứ tự gọi, error mapping, retry và idempotency có thể bị thay đổi. Cần tách **quyết định chọn strategy** khỏi **trách nhiệm điều phối giao dịch**, và có test integration cho các đường lỗi.

### 11.6. Giá trị điều kiện có thể thuộc hợp đồng bên ngoài

Các string như **"CARD"**, **"BANK_TRANSFER"**, **"PAID"** có thể nằm trong JSON/API/DB. Đổi tên chúng trong mã hoặc enum có thể là **breaking change** với consumer bên ngoài. Có thể đổi tên nội bộ và dùng adapter ánh xạ, hoặc cần migration/versioning. **Refactoring nội bộ không mặc nhiên cho phép đổi mã trên wire.**

## 12. Chọn đúng kỹ thuật refactoring

| Vấn đề đã kiểm chứng | Giải pháp có thể phù hợp | Lợi ích | Điều cần tránh |
| --- | --- | --- | --- |
| Chỉ một switch đơn giản, đủ case. | **Giữ switch**; đặt tên type/hàm rõ. | Ít tầng, dễ đọc, exhaustive. | Tạo class hierarchy chỉ để loại switch. |
| Nhiều switch trả các thuộc tính cố định của cùng một catalogue. | **Record/Map** với type và một hàm tra cứu. | Một nguồn dữ liệu theo loại; thêm loại mới dễ thấy. | Gộp các chính sách độc lập vào một God Table. |
| Một chuỗi điều kiện có logic tên mơ hồ trong cùng hàm. | **Extract Function / Introduce Explaining Variable**. | Đọc rõ ý nghĩa mà không cần đổi kiến trúc. | Di chuyển side effect hoặc làm sai thứ tự. |
| Nhiều module tự ra cùng quyết định miền. | **Move Method** về owner hoặc **Extract Policy Function**. | Một nguồn quyết định; giảm lỗi lệch. | Sao chép logic trong adapter mới. |
| Tập biến thể có thuật toán/dependency khác nhau và đang được dùng. | **Strategy** hoặc **Replace Conditional with Polymorphism**. | Cô lập hành vi theo biến thể, test độc lập. | Speculative Generality khi chỉ có một phép tính đơn giản. |
| Nhiều chuyển trạng thái rải rác. | **State machine / transition table** hoặc method miền. | Bảo vệ chuyển trạng thái hợp lệ và thứ tự guard. | Coi hiển thị nhãn là cùng trách nhiệm với transition. |
| Chuỗi mã loại sai/thiếu thường xuyên. | **Union/enum**, parser runtime, exhaustiveness. | Bắt lỗi gõ và thiếu case. | Tin **as** hoặc type check tự xác thực JSON. |
| Mỗi hệ thống ngoài có mã hoặc thời điểm cập nhật khác. | **Adapter/anti-corruption layer** riêng. | Giữ hợp đồng từng bên, cô lập thay đổi. | Một bảng toàn cục ép hai vendor dùng chung semantics. |
| Nhiều nhánh do cờ boolean lồng nhau. | Đặt tên policy, mô hình trạng thái/decision table nếu cần. | Làm rõ precedence và tổ hợp. | Thay mỗi tổ hợp flag bằng một class khi chưa có bằng chứng. |

## 13. Quy trình chẩn đoán có kiểm chứng

### Bước 1 — Tìm **discriminator**, không chỉ tìm từ khóa **switch**

Tìm những nơi đọc **order.status**, **payment.kind**, **delivery.mode**, **channel** hoặc trường tương tự trong **switch, if/else, ternary, object lookup**. Ghi rõ module, tên hàm và đầu ra/tác dụng phụ của từng nơi.

**Đừng chỉ tìm chuỗi "EXPRESS":** cùng literal có thể xuất hiện ở log, tài liệu, test, API mapping hoặc một chính sách độc lập. Tìm ý nghĩa và nguồn giá trị.

### Bước 2 — Vẽ bảng các quyết định theo loại

Ví dụ:

| Nơi | Discriminator | Đầu ra | Được sửa bởi yêu cầu nào? |
| --- | --- | --- | --- |
| Pricing | deliveryMode | feeVnd | Chính sách phí giao. |
| Delivery estimate | deliveryMode | etaDays | Cam kết thời gian giao. |
| Display | deliveryMode | label | Nội dung giao diện/localization. |
| Provider adapter | deliveryMode | providerServiceCode | Hợp đồng nhà vận chuyển. |

Sau đó hỏi: bốn đầu ra này có thực sự cùng một **catalogue gói dịch vụ**, hay chỉ cùng loại nhưng thuộc bốn chủ sở hữu khác nhau? Chỉ nhóm những quyết định thật sự có cùng lý do thay đổi.

### Bước 3 — Ghi giả thuyết và phản chứng

| Giả thuyết | Bằng chứng cần tìm | Phản chứng |
| --- | --- | --- |
| Cùng một policy bị nhân bản. | Một yêu cầu đổi quy tắc phải sửa nhiều switch; từng có bug do quên nhánh. | Những nhánh thuộc các hợp đồng riêng, thay đổi độc lập. |
| Thêm loại mới dễ bị bỏ sót. | Default nuốt loại mới, test thiếu, bug runtime khi triển khai. | Union + exhaustive switch ở các nơi liên quan và test contract đầy đủ. |
| Nên thay bằng bảng dữ liệu. | Mỗi nhánh chỉ gắn loại với hằng/phần mô tả cố định. | Nhánh có thuật toán, side effect, vòng đời và dependency khác nhau. |
| Nên dùng Strategy/đa hình. | Nhiều hành vi khác bản chất, đã có biến thể thật, dễ test theo interface. | Chỉ một mode dùng thật, còn registry/factory là dự đoán. |
| Cần đưa luật về entity/domain. | Nhiều caller tự quyết định cùng invariant chuyển trạng thái. | Các nơi chỉ định dạng hoặc ánh xạ dữ liệu ở adapter. |

### Bước 4 — Kiểm tra caller và ranh giới

Ai đang gọi hàm cũ? Có plugin đăng ký thêm type, config chọn strategy, DI token hoặc consumer ngoài repo không? Những branch nào đang xử lý dữ liệu legacy? Một class hay switch có vẻ chỉ dùng nội bộ có thể nằm sau framework hook.

**Không thấy caller trong repo chưa chứng minh không có consumer.** Nếu đổi export/API, cần migration hoặc deprecation theo hợp đồng được hỗ trợ.

### Bước 5 — Đặt test cho từng case và các điều kiện khó

Với mode giao hàng: test **STANDARD/EXPRESS/PICKUP**, giá trị 0 và unknown runtime; nếu có ngưỡng phí, test đúng tại ngưỡng. Với state machine: test các chuyển hợp lệ/bị cấm và precedence. Với I/O: test lỗi, retry, thứ tự và tính idempotent.

Test cả **kết quả kỳ vọng** và **tính tương đương trước/sau** trong phần cần bảo toàn. Nếu phát hiện bug thực sự, sửa như thay đổi hành vi có chủ đích.

### Bước 6 — Chọn phạm vi refactor nhỏ nhất

Có thể chỉ cần **Extract Function** một switch, tạo **một bảng nhỏ** cho dữ liệu cố định hoặc chuyển method về owner. Khi thật sự có nhiều thuật toán và dependency thay đổi độc lập, mới cân nhắc Strategy. Giữ đơn giản nhưng không phân tán quyết định.

### Bước 7 — Di chuyển consumer và gỡ bản sao

Chuyển từng caller sang nguồn quyết định mới, giữ adapter tương thích tạm thời nếu cần. Kiểm tra không còn nhiều **switch** cùng định nghĩa chính sách đã được tập trung. Những switch còn lại phải có **lý do riêng** như UI hoặc adapter tích hợp.

### Bước 8 — Đo bằng một yêu cầu mới

Giả lập “thêm SAME_DAY” hoặc “đổi ETA EXPRESS”. Cần chạm bao nhiêu nơi? Các thành phần có sửa **vì cùng một chính sách** hay vì hợp đồng riêng? Khi thêm mode, TypeScript/test có chỉ ra nhánh thiếu không? Có tạo thêm God Object, registry/DI quá mức hoặc phụ thuộc vòng không?

Thành công là **quy tắc có chủ sở hữu rõ và thay đổi ít sai sót hơn**, không phải số lượng lệnh **switch** về 0.

## 14. Chỉ số và bằng chứng để ưu tiên

| Bằng chứng/chỉ số | Có ích | Giới hạn |
| --- | --- | --- |
| **Số điểm phân nhánh trên cùng discriminator** | Xác định vùng cần đọc cùng nhau. | Nhiều điểm phân nhánh không tự chứng minh cùng chính sách. |
| **Số case và độ giống nhau giữa các case-set** | Phát hiện nơi có thể thiếu loại mới. | Cùng danh sách case có thể là nhiều trách nhiệm hợp lệ. |
| **Cyclomatic/cognitive complexity** | Chỉ ra hàm khó theo dõi, điều kiện lồng nhau. | Giảm complexity ở một file có thể tăng coupling toàn hệ thống. |
| **Churn/co-change của một loại** | Xem thêm loại phải sửa ở đâu, đã bị sót bao giờ. | Một lần release lớn sửa nhiều file chưa chắc là smell. |
| **Lịch sử bug/incident** | Tìm kết quả lệch, default sai, thiếu case, lỗi mapping. | Một bug không tự chứng minh phải tạo Strategy. |
| **Coverage/branch tests** | Tìm nhánh chưa được kiểm thử, case mới bị bỏ. | Coverage cao không xác nhận nghiệp vụ chính xác. |
| **Dependency/call graph** | Nhìn nơi tập trung quyết định và tác động tới consumer. | Không bắt đủ dynamic dispatch, plugin, config hoặc API ngoài repo. |
| **Chi phí thêm một loại thật** | Đo số điểm phải cập nhật và thời gian kiểm tra trước/sau. | Số file không phản ánh đầy đủ rủi ro và trách nhiệm khác nhau. |

Ưu tiên cao cho các lựa chọn **liên quan tiền, trạng thái giao dịch, quyền truy cập hoặc tích hợp quan trọng**, nơi thiếu một case có thể tạo hành vi sai âm thầm.

## 15. Những tình huống đối chiếu thực tế

### Tình huống A — Một switch duy nhất cho nhãn

Hàm **labelForStatus(status)** có bốn nhánh và được dùng ở một nơi; test đầy đủ.

**Chẩn đoán:** chưa có dấu hiệu repeated switches. Có thể giữ switch với exhaustive checking. Dùng bảng nhãn/localization nếu sản phẩm có nhu cầu đa ngôn ngữ hoặc nhiều nơi tiêu thụ, nhưng không dựng Strategy chỉ vì muốn không có keyword switch.

### Tình huống B — Cùng rule hoàn tiền ở controller và job

Controller và background job đều kiểm tra:

~~~typescript
if (order.status === "PAID" && order.refundedAmountVnd === 0) {
  // Được xem xét hoàn tiền.
}
~~~

**Chẩn đoán:** nếu cả hai đang tự áp **cùng chính sách đủ điều kiện hoàn tiền**, rủi ro Duplicate Code/Shotgun Surgery. Cần xác minh các trường hợp hoàn từng phần, thời hạn, quyền truy cập và trạng thái khác; sau đó tập trung policy tại owner phù hợp. Không chỉ tạo một **isPaid** rồi coi đó là toàn bộ điều kiện.

### Tình huống C — Hai adapter vendor có switch tương tự

Adapter A và adapter B cùng switch trên **paymentMethod**, nhưng ánh xạ sang mã đối tác khác nhau.

**Chẩn đoán:** cùng discriminator nhưng **hợp đồng vendor độc lập**. Có thể chia sẻ kiểu nội bộ **PaymentMethod** và validation, còn mapping ở từng adapter để tránh coupling sai. Nếu cùng một bảng mã được hai bên cam kết sử dụng, khi đó mới cân nhắc dùng chung.

### Tình huống D — Một **default** nuốt loại mới

Hệ thống thêm **REFUNDED** vào trạng thái đơn hàng. Một nơi có **default: return "PENDING"** nên báo cáo hiển thị sai.

**Chẩn đoán:** thiếu exhaustive handling hoặc parser/hợp đồng rõ. Chuyển sang union type, thêm **assertNever** ở xử lý nội bộ và test mọi trạng thái, kể cả đường dữ liệu cũ. Default ở API boundary nên báo unsupported theo hợp đồng thay vì âm thầm coi thành pending.

### Tình huống E — Bảng tra cứu chứa phí, icon và quyền

Một object chung **MODE_EVERYTHING** định nghĩa phí, icon, quyền truy cập, màu thương hiệu và event analytics cho từng deliveryMode.

**Chẩn đoán:** có thể đã tạo **God Table**: các field thuộc nhiều nhóm với lịch thay đổi khác nhau. Tách thành owner phù hợp, chia sẻ kiểu loại và dữ liệu chung thật sự; consumer không cần đọc cả bảng.

### Tình huống F — Branch có side effect khác nhau

EMAIL gửi qua SMTP, SMS qua provider ngoài, PUSH qua gateway; mỗi luồng có retry, template và mã lỗi riêng.

**Chẩn đoán:** đây là biến thể hành vi thực. **NotificationSender** interface và dispatcher/Strategy có thể làm rõ ranh giới I/O, test fake và error mapping hơn các switch sao chép trong nhiều caller. Vẫn cần test idempotency và hợp đồng từng provider.

### Tình huống G — Thêm mode mới nhưng policy cũ không áp dụng

Thêm **PICKUP** vào phương thức giao hàng; hàm tính phí có **fee || 30_000** nên PICKUP bị thu 30.000 thay vì 0.

**Chẩn đoán:** lỗi falsy fallback, không chỉ repeated switches. Test 0 và giá trị không hỗ trợ; dùng parser/tra cứu đúng hoặc logic điều kiện rõ. Một bảng dữ liệu không tự bảo đảm cách caller dùng kết quả đúng.

### Tình huống H — Hai nơi kiểm tra cùng trạng thái nhưng mục đích khác

Kho cần biết **được phép xuất hàng**; kế toán cần biết **được phép phát hành hóa đơn**. Cả hai xét **PAID** nhưng có thêm điều kiện khác.

**Chẩn đoán:** không hợp nhất thành một **canProcessPaidOrder** mơ hồ. Có thể đặt hai policy với trách nhiệm riêng, cùng dùng kiểu **OrderStatus** và những bất biến thực sự chung.

### Tình huống I — Dùng polymorphism quá sớm

Chỉ có hai nhãn **STANDARD/EXPRESS** được lấy từ một bảng. Nhóm tạo hai class con, hai factory, một registry và nhiều DI binding.

**Chẩn đoán:** rủi ro Speculative Generality. Nếu không có hành vi hay dependency thay đổi độc lập, switch/bảng là đủ. Đo chi phí một thay đổi thực tế trước khi thêm abstraction.

### Tình huống J — Nhiều case vì trạng thái cần transition

Các service tự kiểm tra **DRAFT/PAID/SHIPPED/COMPLETED** để cho phép thao tác chuyển trạng thái. Một service bỏ qua guard khi có retry.

**Chẩn đoán:** cần tập trung chuyển trạng thái hợp lệ với một owner, kiểm tra version/transaction khi cập nhật bền vững. Một bảng label không bảo vệ được business invariant; có thể cần state machine hoặc API entity mang ý nghĩa.

## 16. Bài tập tự kiểm tra

### Bài 1 — Một switch có phải code smell?

Một hàm **statusLabel** có một switch đủ bốn case, chỉ dùng một nơi, có **assertNever** và test đầy đủ.

**Câu hỏi:** Có cần thay bằng class hierarchy?

**Gợi ý:** Không có bằng chứng. Một switch rõ ràng có thể tốt nhất. Chỉ tạo cấu trúc mới nếu có biến thể/consumer hoặc mục tiêu bảo trì thực tế.

### Bài 2 — Cùng discriminator, khác trách nhiệm

Pricing, UI và adapter hãng vận chuyển đều switch theo **DeliveryMode**.

**Câu hỏi:** Có nên gộp cả ba vào **DeliveryModeService**?

**Gợi ý:** Chưa chắc. Pricing sở hữu chính sách phí, UI sở hữu hiển thị, adapter sở hữu hợp đồng provider. Có thể chia sẻ loại và nguồn gói dịch vụ nếu được xác nhận, nhưng tránh một lớp biết mọi chi tiết.

### Bài 3 — Hai switch thực sự cùng quy tắc

Email và trang checkout đều tự tính **đủ điều kiện miễn phí vận chuyển** bằng các chuỗi **if/else**; một nơi quên điều kiện nội địa.

**Câu hỏi:** Nên refactor thế nào?

**Gợi ý:** Đặt policy có tên và kết quả rõ, để email/UI dùng **báo giá hoặc kết quả đã chốt** thay vì tự áp lại công thức. Test các ngưỡng, thị trường và phương thức.

### Bài 4 — Thêm loại với **default**

Union **PaymentKind** được thêm **WALLET**. Một hàm có **default: return false** nên vẫn compile nhưng không có nhánh WALLET.

**Câu hỏi:** Làm sao phát hiện thiếu case?

**Gợi ý:** Kiểm tra exhaustive bằng **never** trong nhánh default hoặc bảng **Record<PaymentKind, ...>**; bổ sung test cho WALLET và xử lý unknown tại ranh giới runtime.

### Bài 5 — Bảng có số 0

~~~typescript
const fees = { STANDARD: 30_000, PICKUP: 0 };
const fee = fees[mode] || 30_000;
~~~

**Câu hỏi:** PICKUP nhận phí nào? Tại sao?

**Gợi ý:** Bị trả 30.000 do **0** là falsy. Dùng tra cứu có validation và không fallback bằng **||** cho dữ liệu cho phép 0.

### Bài 6 — Có nên dùng Strategy?

Ba phương thức thanh toán **CARD**, **BANK_TRANSFER**, **WALLET** có các provider, mã lỗi, retry và thời điểm hoàn tiền khác nhau. Mỗi controller tự switch rồi gọi SDK.

**Câu hỏi:** Lựa chọn phù hợp hơn bảng hằng là gì?

**Gợi ý:** Cân nhắc port/adapter và dispatcher/Strategy theo phương thức, với contract và test riêng. Không đặt toàn bộ transaction trong các class rời mà quên orchestration, idempotency và authorization.

### Bài 7 — Một switch có fall-through

Trong ví dụ mục 11.1, **GOLD** ghi **priority** rồi chạy tiếp sang **SILVER** ghi **support**.

**Câu hỏi:** Đổi sang map chọn đúng một nhánh có giữ hành vi không?

**Gợi ý:** Không nếu fall-through là chủ ý. Cần xác nhận rule, test GOLD nhận cả hai quyền/hành vi và thiết kế data/strategy phản ánh đúng ngữ nghĩa.

### Bài 8 — Hai điều kiện có thể cùng đúng

Khách vừa **VIP** vừa là nhân viên. Code ưu tiên VIP trước.

**Câu hỏi:** Vì sao không thể chỉ chuyển sang map keyed theo một boolean?

**Gợi ý:** Hai điều kiện không loại trừ nhau; phải định nghĩa precedence hoặc chính sách kết hợp. Việc đổi thứ tự có thể thay đổi hành vi. Test trường hợp chồng lấn.

### Bài 9 — Bản đồ ảnh hưởng khi thêm loại mới

Thêm **SAME_DAY** yêu cầu sửa nhãn UI, giá, ETA, mapping vendor và thống kê. Người review kết luận cứ sửa năm file là Shotgun Surgery.

**Câu hỏi:** Kết luận đó đủ chưa?

**Gợi ý:** Chưa. Xác minh phần nào đang giữ **một quyết định bị sao chép**, phần nào là các hợp đồng riêng cần cập nhật. Đánh giá theo nguồn tri thức và quyền sở hữu thay vì số file.

### Bài 10 — Enum bảo đảm dữ liệu API?

TypeScript định nghĩa **type DeliveryMode = "STANDARD" | "EXPRESS"**. Một HTTP handler viết **req.body.mode as DeliveryMode**.

**Câu hỏi:** Có bảo đảm không nhận **"DRONE"** không?

**Gợi ý:** Không. **as** không validate runtime. Dùng parser/schema validation, quy định lỗi unsupported và test request ngoài loại.

### Bài 11 — Một bảng gói có cả policy version

Mức phí EXPRESS hiện là 60.000, nhưng báo giá đã chốt tháng trước có phí 50.000. Sau refactor, email xuất lại từ bảng hiện hành.

**Câu hỏi:** Vì sao dù không còn repeated switches vẫn có bug?

**Gợi ý:** Bảng hiện tại không thay thế snapshot giao dịch. Nếu yêu cầu giữ báo giá đã chốt, lưu fee/version/điều kiện hiệu lực theo contract và xuất lại từ dữ liệu lịch sử.

### Bài 12 — Đo thành công sau khi xóa switch

Team giảm 12 switch xuống còn một registry 40 class. Test unit xanh nhưng muốn thêm một loại mới phải sửa DI, registry, factory và ba adapter; chưa có plugin thật.

**Câu hỏi:** Có chắc thiết kế mới tốt hơn?

**Gợi ý:** Không. Đánh giá chi phí hiểu, đổi yêu cầu, coupling, test runtime và biến thể thực. Một bảng hoặc policy function có thể phù hợp hơn. Số switch giảm không phải chỉ số thành công duy nhất.

## 17. Mẫu ghi chú chẩn đoán Repeated Switches trong code review

| Trường | Bằng chứng cần ghi |
| --- | --- |
| **Discriminator** | Field hoặc loại nào được kiểm tra: mode, status, kind, role, channel? |
| **Danh sách case** | Các giá trị hợp lệ, nguồn định nghĩa và đường xử lý unknown/runtime? |
| **Vị trí phân nhánh** | Switch/if/ternary/lookup nào, trong module và caller nào? |
| **Đầu ra/tác dụng phụ** | Mỗi nơi trả dữ liệu, đổi state, gọi SDK hay phát sự kiện? |
| **Cùng một quyết định?** | Có bằng chứng cùng policy/contract và cùng lý do thay đổi không? |
| **Chủ sở hữu** | Domain policy, entity, UI, adapter, config hay vendor contract? |
| **Triệu chứng** | Thêm case phải sửa sót, case-list lệch, default nuốt lỗi hay bug thực tế? |
| **Phản chứng** | Các switch có thể là trách nhiệm độc lập, mapping bên ngoài hoặc một switch đơn lẻ phù hợp không? |
| **Lựa chọn tối thiểu** | Giữ switch, bảng dữ liệu, Extract Function/Policy, Strategy hay state machine? |
| **Bên gọi và API** | Có consumer qua DI, plugin, config, mã sinh hoặc API công khai không? |
| **Bảo toàn hành vi** | Giá trị 0, thứ tự điều kiện, fall-through, unknown, lỗi, side effect và snapshot nào? |
| **Kiểm thử** | Test từng mode, ca chồng lấn, contract ngoài, exhaustive/static type và integration? |
| **Tiêu chí thành công** | Một quyết định có một nguồn rõ, case mới ít dễ sót, không tăng abstraction/coupling không cần thiết. |

## Ghi nhớ

- **Repeated Switches không đồng nghĩa với “có switch”.** Hãy tìm nhiều nơi cùng **phân loại một discriminator** và cùng biểu diễn **một tri thức hoặc quyết định** dễ bị lệch khi thay đổi.
- **Lặp cú pháp khác lặp nghiệp vụ.** Hai module cùng kiểm tra **"PAID"** chưa chắc có cùng trách nhiệm; cần xem nguồn quyết định và lý do thay đổi.
- **Một switch có thể là giải pháp tốt nhất.** Với vài nhánh rõ, exhaustive và được test, đừng tạo Strategy/registry chỉ để xóa từ khóa.
- **Bảng tra cứu phù hợp với dữ liệu cố định; Strategy phù hợp hơn với biến thể hành vi có thật.** State machine có thể cần khi các nhánh điều khiển chuyển trạng thái và bất biến.
- **Bảo vệ toàn bộ hành vi:** giá trị **0**, **default**, **fall-through**, thứ tự ưu tiên, lỗi runtime, tác dụng phụ, hợp đồng bên ngoài và dữ liệu đã chốt.
- **TypeScript union/Record giúp phát hiện thiếu case ở compile time**, nhưng JSON/API vẫn cần validation runtime; không dùng ép kiểu để giả định dữ liệu hợp lệ.
- **Kiểm chứng bằng trường hợp thay đổi thực**, lỗi lịch sử, test và chi phí bảo trì; không đo chất lượng bằng số switch được loại bỏ.

Khi thấy cùng một **status**, **mode** hoặc **type** bị kiểm tra tại nhiều nơi, hãy đặt ba câu hỏi: **“Những nơi này đang thực hiện cùng một quyết định hay các quyết định độc lập?”, “Khi có case mới, ai chịu trách nhiệm bảo đảm mọi nơi đúng?”, “Cách tổ chức nhỏ nhất nào giữ hành vi và giúp chúng ta không bỏ sót?”**. Trả lời bằng ngữ cảnh, bằng chứng và test trước khi thay **switch** bằng một abstraction lớn hơn.
