# Phân tích bên gọi phụ thuộc vào cấu trúc bên trong qua nhiều bước truy cập

Một service điều phối giao hàng nhận **Order** nhưng muốn biết mã bưu chính của điểm nhận. Thay vì hỏi đơn hàng về **điểm giao đã được lựa chọn**, service tự lần theo **order.fulfillment.shipment.destination.postalCode**. Một số nơi khác cũng lần qua chính đường truy cập ấy để kiểm tra vùng hỗ trợ, tạo nhãn vận chuyển hoặc ghi sự kiện. Khi mô hình bên trong Order đổi từ **shipment.destination** sang **delivery.location**, các caller phải sửa dù **nghiệp vụ xác định điểm giao không đổi**.

Tình huống này gợi ý code smell **Message Chains (chuỗi lời gọi)**: bên gọi phải biết **nhiều lớp trung gian** để đến dữ liệu hoặc hành vi mà nó thực sự cần. Điều đáng ngại không chỉ là một dòng code dài, mà là **phụ thuộc vào cấu trúc nội bộ** của những đối tượng ở xa, từ đó làm tăng coupling, khiến việc thay đổi mô hình dữ liệu lan ra ngoài phạm vi sở hữu.

Nhưng một chuỗi dấu chấm **không tự động là code smell**. Việc duyệt JSON ở một adapter, truy vấn cây cú pháp, sử dụng API fluent được thiết kế có chủ đích hoặc biến đổi một bản ghi dữ liệu bất biến có thể hoàn toàn hợp lý. Bài học thuộc chương **Chuỗi lời gọi** của module Code Smell, tập trung vào cách **phân tích bản chất của đường truy cập, kiểm chứng tác động khi thay đổi và chọn cách giảm phụ thuộc cấu trúc mà không refactor máy móc**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện Message Chains qua các đường truy cập nhiều bước như **a.getB().getC().getD()** hoặc **a.b.c.d**, và mô tả chính xác rủi ro coupling mà chúng gây ra.
2. Phân biệt truy cập qua **các collaborator/đối tượng có trách nhiệm riêng** với thao tác hợp lệ trên **cấu trúc dữ liệu thuần, DTO, AST hoặc fluent API**.
3. Thu thập bằng chứng từ caller, hợp đồng công khai, lịch sử thay đổi, test và sơ đồ phụ thuộc để đánh giá có thật sự cần refactor hay không.
4. Chọn nơi đặt **truy vấn hoặc hành vi có ngữ nghĩa** bằng Hide Delegate, Extract Function, Move Method, domain query/selector hoặc adapter.
5. Tránh cách sửa hình thức như thay chuỗi dài bằng hàng loạt getter trung gian, dùng optional chaining để che trạng thái lỗi hoặc đưa I/O vào domain.
6. Kiểm thử trước–sau để giữ dữ liệu, mã lỗi, thứ tự tác dụng phụ và khả năng tương thích khi thay đổi đường truy cập.

## 1. Message Chains là vấn đề gì?

Một *message chain* xuất hiện khi một đối tượng gọi đối tượng thứ hai, lấy đối tượng thứ ba, tiếp tục lấy đối tượng thứ tư rồi mới thực hiện việc mong muốn:

~~~typescript
const postalCode =
  order.getFulfillment()
    .getShipment()
    .getDestination()
    .getPostalCode();
~~~

Trong cách biểu diễn bằng property:

~~~typescript
const postalCode =
  order.fulfillment.shipment.destination.postalCode;
~~~

Hai cách đều có thể tạo rủi ro tương tự. Dòng thứ hai không có method call, nhưng caller vẫn cần biết **Fulfillment chứa Shipment, Shipment chứa Destination, Destination chứa postalCode**.

### 1.1. Vì sao rủi ro xuất hiện?

Giả sử trách nhiệm của caller là **lên lịch giao hàng**. Caller cần biết **điểm giao hàng**, chứ không nhất thiết cần biết cấu trúc nội bộ của Order có những lớp **Fulfillment**, **Shipment** và **Destination** nào.

Khi service phải hiểu cấu trúc đó:

- **Thay đổi biểu diễn nội bộ lan ra ngoài:** di chuyển trường, đổi tên lớp trung gian hoặc tách aggregate có thể buộc nhiều caller sửa.
- **Ranh giới đóng gói bị suy yếu:** caller bắt đầu phụ thuộc vào cách Order được cấu tạo, thay vì những khả năng Order công bố.
- **Trách nhiệm bị phân tán:** nhiều caller tự chọn “địa chỉ nào là địa chỉ giao hàng có hiệu lực” và có nguy cơ chọn khác nhau.
- **Kiểm tra null/undefined tăng lên:** mỗi tầng có thể không tồn tại, khiến caller tự viết fallback.
- **Khó phát hiện nơi sở hữu quy tắc:** tìm một phép tính phải lần theo các object trung gian và các helper ngoài.

Những hệ quả này là **giả thuyết cần kiểm chứng**, không phải điều chắc chắn xảy ra chỉ vì một dòng có ba dấu chấm.

### 1.2. Liên hệ với nguyên tắc Law of Demeter

**Law of Demeter (nguyên tắc ít biết về cấu trúc bên trong)** thường được diễn đạt ngắn gọn: một đối tượng nên tương tác chủ yếu với **các cộng tác viên trực tiếp mà nó được phép biết**, thay vì lần theo toàn bộ mạng đối tượng của chúng.

Đây là **heuristic về mức độ phụ thuộc**, không phải luật cú pháp “mỗi dòng chỉ được có một dấu chấm”. Một biểu thức như **Math.max(a, b)** hoặc **data.items.map(...)** có nhiều dấu chấm nhưng không nhất thiết là Message Chains. Ngược lại, các getter tách trên nhiều dòng vẫn có thể tạo cùng coupling:

~~~typescript
const fulfillment = order.getFulfillment();
const shipment = fulfillment.getShipment();
const destination = shipment.getDestination();
const postalCode = destination.getPostalCode();
~~~

**Tách dòng, thêm biến trung gian hoặc dùng optional chaining không tự thay đổi đối tượng nào mà caller phải biết.** Muốn giảm coupling, cần thay đổi **hợp đồng giữa các thành phần** hoặc đưa quyết định về đúng chủ sở hữu.

## 2. Phân biệt chuỗi cấu trúc với những chuỗi có chủ đích

Không phải mọi chuỗi lời gọi đều đáng sửa. Trước khi chẩn đoán, cần xác định **bản chất từng mắt xích**.

| Kiểu truy cập | Ví dụ | Khi nào đáng nghi? | Khi nào có thể hợp lý? |
| --- | --- | --- | --- |
| **Đi qua nhiều object miền** | order.fulfillment.shipment.destination.postalCode | Caller ở ngoài Order phải biết cách Order lồng cấu trúc và tự quyết định nghiệp vụ. | Caller là một thành phần nội bộ của cùng mô hình, ranh giới cố ý công bố. |
| **Đọc DTO hoặc JSON** | payload.data.items[0].sku | Nhiều tầng ứng dụng phụ thuộc trực tiếp schema của đối tác. | Trong adapter/parser chịu trách nhiệm hợp đồng dữ liệu. |
| **Duyệt cấu trúc cây** | node.children[0].value | Caller không phải chủ sở hữu cấu trúc lại biết nhiều chi tiết không ổn định. | Trong thuật toán duyệt AST, DOM, biểu thức hoặc cây dữ liệu. |
| **Fluent API/Builder** | query.where(...).orderBy(...).limit(...) | Chuỗi phụ thuộc vào chi tiết bị công bố không ổn định. | Các method trả builder theo một API thiết kế để ghép thao tác. |
| **Chuỗi Optional** | order?.customer?.profile?.email | Các tầng có thể thiếu khiến caller phải đoán fallback nghiệp vụ. | Một giao diện chỉ hiển thị dữ liệu thực sự tùy chọn. |
| **Chuỗi qua service locator** | context.services.get("x").client.send(...) | Caller phụ thuộc nhiều chi tiết resolution và hạ tầng. | Ranh giới kỹ thuật được công bố và có lý do rõ. |
| **Bản ghi giá trị bất biến** | point.coordinates.latitude | Không tự là smell; cần xem ownership và churn. | Dữ liệu có schema ổn định, được công bố để đọc và tính toán. |

**Một đường truy cập nhiều cấp có thể hợp lệ ở adapter nhưng đáng nghi ở domain service.** Ngữ cảnh quan trọng hơn hình thức.

### 2.1. Sự khác biệt giữa “biết một giá trị” và “biết đường đi tới giá trị”

Caller có thể cần **mã bưu chính giao hàng** để gọi một nhà vận chuyển. Đó là nhu cầu hợp lệ.

Nhưng caller có thể **không cần biết**:

1. Đơn có đối tượng fulfillment.
2. Fulfillment hiện đang chứa shipment.
3. Shipment có destination.
4. Destination cất postalCode.

Nhu cầu nghiệp vụ là một điều; đường truy cập hiện tại là **chi tiết triển khai**. Tách hai việc này giúp xác định API công khai nên biểu diễn **khái niệm ổn định nào**.

### 2.2. Kiểm tra lý do thay đổi

Hãy thử hai thay đổi giả định:

- **Thay cấu trúc nội bộ:** Shipment được gộp vào Fulfillment, nhưng địa chỉ giao không đổi. Những caller nào phải sửa?
- **Thay quy tắc nghiệp vụ:** địa chỉ giao có hiệu lực phải lấy từ snapshot trên đơn thay vì địa chỉ mặc định của khách. Những nơi nào đang tự chọn địa chỉ?

Nếu nhiều caller ngoài phạm vi sở hữu phải sửa ở hai tình huống, Message Chains có thể đã dẫn đến **coupling cấu trúc hoặc rò rỉ quy tắc**. Nếu chỉ một adapter biết cấu trúc ngoài và phần còn lại dùng khái niệm ổn định, mô hình hiện tại có thể đã hợp lý.

## 3. Ca thực hành: Order và điểm giao của đơn hàng

Ta dùng một ví dụ TypeScript có **các kiểu miền minh họa**. Giả sử hệ thống chỉ xét đơn giao tận nhà, và điểm giao được chốt trong **Order** tại thời điểm tạo đơn.

Cấu trúc lưu trữ hiện tại:

~~~typescript
type ShippingAddress = Readonly<{
  countryCode: string;
  postalCode: string;
  streetLine: string;
}>;

type ShipmentData = Readonly<{
  destination: ShippingAddress;
}>;

type FulfillmentData = Readonly<{
  shipment: ShipmentData;
}>;

type OrderSnapshot = Readonly<{
  orderId: string;
  fulfillment: FulfillmentData;
}>;
~~~

Một đối tác giao hàng chỉ cần **orderId, countryCode và postalCode** để chọn vùng phục vụ trong ví dụ.

~~~typescript
type ShippingRequest = Readonly<{
  orderId: string;
  countryCode: string;
  postalCode: string;
}>;

interface CourierPort {
  schedule(request: ShippingRequest): Promise<string>;
}
~~~

**Lưu ý:** đây là hợp đồng giả định. Trên thực tế, việc lên lịch thường cần địa chỉ đầy đủ, thông tin liên lạc, dịch vụ vận chuyển, chính sách bảo mật và mã vùng phù hợp. Ta giới hạn ba trường để tập trung vào **đường phụ thuộc dữ liệu**. Mã bưu chính là **string**, vì có thể có số 0 đầu hoặc ký tự theo quy định từng quốc gia.

### 3.1. Phiên bản trước: caller đi qua ba cấp lồng nhau

~~~typescript
async function scheduleShipmentBefore(
  order: OrderSnapshot,
  courier: CourierPort
): Promise<string> {
  return courier.schedule({
    orderId: order.orderId,
    countryCode:
      order.fulfillment.shipment.destination.countryCode,
    postalCode:
      order.fulfillment.shipment.destination.postalCode
  });
}
~~~

**scheduleShipmentBefore** có trách nhiệm hợp lệ là **gọi CourierPort**. Nhưng nó đang hiểu:

- Order có fulfillment.
- Fulfillment có shipment.
- Shipment có destination.
- Country và postal code nằm trong destination.

Giả sử một use case khác kiểm tra vùng giao và một API mapper cũng đọc cùng chuỗi. Khi đổi **fulfillment.shipment.destination** sang **delivery.location**, các nơi ấy bị ảnh hưởng **dù dữ liệu cuối cùng cần dùng không đổi**.

### 3.2. Ranh giới đang bị lẫn

Ta có thể tách hai trách nhiệm:

1. **Order/domain boundary:** điểm giao nào là điểm giao có hiệu lực của đơn?
2. **Application/integration boundary:** dùng điểm giao ấy để gọi nhà vận chuyển nào và xử lý kết quả ra sao?

Nếu chuyển cả hàm **scheduleShipmentBefore** vào Order, Order sẽ phải biết **CourierPort** và thao tác I/O. Đó không nhất thiết là cải thiện; có thể biến một Message Chains thành **Misplaced Behavior** hoặc phụ thuộc tầng không mong muốn.

**Mục tiêu ban đầu** nên là làm rõ **cách lấy thông tin giao hàng ổn định**, trong khi giữ việc lên lịch ở nơi điều phối.

## 4. Phân tích các mối phụ thuộc trước khi sửa

Một sơ đồ nhỏ giúp thấy caller đang biết các chi tiết nào:

~~~mermaid
flowchart LR
  CALLER["Shipping Use Case"] --> ORDER["OrderSnapshot"]
  CALLER -. "biết hình dạng" .-> FULL["fulfillment"]
  CALLER -. "biết hình dạng" .-> SHIP["shipment"]
  CALLER -. "biết hình dạng" .-> DEST["destination"]
  CALLER --> PORT["CourierPort"]
  ORDER --> FULL --> SHIP --> DEST
~~~

Đường **OrderSnapshot → Fulfillment → Shipment → Destination** có thể là mô hình nội bộ hợp lý. Rủi ro phát sinh khi **caller nằm ngoài mô hình ấy phải điều hướng qua toàn bộ đường**.

### 4.1. Những câu hỏi cụ thể với caller

- Caller thực sự cần **địa chỉ giao đã chốt**, hay cần **địa chỉ mặc định của khách hàng**?
- Đường truy cập có thuộc **hợp đồng công khai ổn định** hay chỉ tình cờ có thể đọc vì các field public?
- Nhiều caller đang **chọn cùng một khái niệm** bằng chuỗi đó, hay mỗi caller có trách nhiệm khác nhau?
- Nếu một mắt xích bị đổi tên hoặc tách/gộp, có bao nhiêu file ở ngoài module sở hữu phải sửa?
- Caller có tự đặt fallback khi **shipment/destination** không có không? Đó là dữ liệu tùy chọn hay lỗi trạng thái?
- Có test nào xác nhận chính xác **điểm giao theo đơn** không, thay vì mặc định lấy địa chỉ hiện tại của customer?

### 4.2. Lập bảng điều caller biết

| Chi tiết | Caller cần biết? | Lý do |
| --- | --- | --- |
| Order identifier | Có | Cần tham chiếu đơn khi đặt lịch. |
| Country và postal code giao hàng | Có, theo hợp đồng minh họa | CourierPort cần thông tin định tuyến. |
| Địa chỉ đầy đủ và cách lưu nó | Không phải luôn luôn | Chỉ cần nếu use case/courier yêu cầu. |
| Có lớp Fulfillment trung gian | Thường không | Là cấu trúc nội bộ của mô hình Order. |
| Có lớp Shipment trung gian | Thường không | Caller chỉ cần kết quả truy vấn địa chỉ. |
| Dữ liệu đến từ bảng DB hay event | Không | Thuộc repository/adapter. |
| Cách xác định địa chỉ hợp lệ | Không nên tự suy ở mỗi caller | Cần chủ sở hữu quy tắc hoặc ranh giới xác thực. |
| Courier SDK cụ thể | Không ở domain | Thuộc adapter của port. |

Lựa chọn API tốt thường **giảm số chi tiết không cần biết**, không cố che giấu mọi dữ liệu mà consumer có lý do sử dụng.

## 5. Phương án đầu tiên: Extract Function với một tên miền rõ

Không cần lập tức biến OrderSnapshot thành class. Ta có thể đặt một **domain query/selector có tên** trong module sở hữu dữ liệu Order.

~~~typescript
type ShippingDestination = Readonly<{
  countryCode: string;
  postalCode: string;
}>;

function shippingDestinationOf(
  order: OrderSnapshot
): ShippingDestination {
  const address =
    order.fulfillment.shipment.destination;

  return Object.freeze({
    countryCode: address.countryCode,
    postalCode: address.postalCode
  });
}
~~~

Sau đó, use case gọi:

~~~typescript
async function scheduleShipmentAfter(
  order: OrderSnapshot,
  courier: CourierPort
): Promise<string> {
  const destination = shippingDestinationOf(order);

  return courier.schedule({
    orderId: order.orderId,
    countryCode: destination.countryCode,
    postalCode: destination.postalCode
  });
}
~~~

**Khác biệt có ý nghĩa:**

- Caller không còn phải biết đường đi qua **fulfillment.shipment.destination** để xác định điểm giao.
- Một nơi có tên **shippingDestinationOf** sở hữu chi tiết cấu trúc.
- **CourierPort** vẫn được gọi ở use case, không bị đưa vào Order.
- Hợp đồng trả về là **ShippingDestination** gồm đúng những dữ liệu caller cần trong ví dụ.
- Kết quả được tạo thành **object mới** với những trường nguyên thủy; caller không nhận tham chiếu mutable tới toàn bộ cấu trúc nội bộ.

### 5.1. Đừng nhầm Extract Function với phép màu giảm coupling

Nếu **shippingDestinationOf** được khai báo ngay trong file của use case, còn những nơi khác vẫn copy đường truy cập cũ, lợi ích kiến trúc rất nhỏ. Một hàm trích xuất tại chỗ chỉ giúp đọc mã; nó **chưa thiết lập được chủ sở hữu ổn định**.

Lợi ích giảm coupling rõ hơn khi:

1. Query nằm trong **module chủ sở hữu Order** hoặc ranh giới adapter thích hợp.
2. Những caller cần cùng ngữ nghĩa dùng query ấy.
3. Chi tiết đường đi có thể thay đổi bên trong module mà không buộc mọi caller cập nhật.
4. Trả về dữ liệu **đủ để thực hiện use case**, không chuyển nguyên đồ thị object ra ngoài.

Nếu một nơi khác vẫn cần địa chỉ đầy đủ vì đó là trách nhiệm khác, có thể có một hợp đồng tương ứng. Không nhất thiết ép mọi caller dùng cùng projection ba trường.

### 5.2. Khi Order đổi cấu trúc, điều gì phải sửa?

Ví dụ đội domain đổi cách biểu diễn thành:

~~~typescript
type OrderSnapshotV2 = Readonly<{
  orderId: string;
  delivery: Readonly<{
    location: ShippingAddress;
  }>;
}>;

function shippingDestinationOfV2(
  order: OrderSnapshotV2
): ShippingDestination {
  const address = order.delivery.location;

  return Object.freeze({
    countryCode: address.countryCode,
    postalCode: address.postalCode
  });
}
~~~

Hai hàm trong bài là **hai phiên bản minh họa**. Trong codebase thực, có thể thay implementation của cùng một **shippingDestinationOf** trong module Order sau khi chuyển kiểu đầu vào, hoặc giữ adapter tương thích cho những consumer đang dùng schema cũ.

Điểm được bảo vệ là **khái niệm ShippingDestination và sự phân công trách nhiệm**, không phải cam kết rằng mọi caller không bao giờ cần sửa type hoặc import. Nếu caller còn phụ thuộc trực tiếp vào kiểu snapshot cũ cho việc khác, những phụ thuộc ấy vẫn có thể cần migration.

## 6. Phương án thứ hai: Hide Delegate qua một API của đối tượng miền

Nếu codebase tổ chức Order thành entity có hành vi và trạng thái đóng gói, ta có thể cho Order công bố một khả năng truy vấn có tên:

~~~typescript
class Order {
  private constructor(
    private readonly snapshot: OrderSnapshot
  ) {}

  static fromSnapshot(snapshot: OrderSnapshot): Order {
    // Ví dụ này nhận snapshot đã được kiểm chứng ở ranh giới.
    return new Order(snapshot);
  }

  get id(): string {
    return this.snapshot.orderId;
  }

  shippingDestination(): ShippingDestination {
    const address =
      this.snapshot.fulfillment.shipment.destination;

    return Object.freeze({
      countryCode: address.countryCode,
      postalCode: address.postalCode
    });
  }
}
~~~

Use case chỉ biết:

~~~typescript
async function scheduleWithDomainOrder(
  order: Order,
  courier: CourierPort
): Promise<string> {
  const destination = order.shippingDestination();

  return courier.schedule({
    orderId: order.id,
    countryCode: destination.countryCode,
    postalCode: destination.postalCode
  });
}
~~~

**Hide Delegate** ở đây không nhất thiết là tạo **getShipment()**, **getDestination()** và **getPostalCode()** theo từng bước. Ta công bố một **khả năng có ý nghĩa nghiệp vụ**: “điểm giao của đơn”.

**Giới hạn ví dụ:** **Order.fromSnapshot** giả định dữ liệu đã được xác thực; nó không thực hiện deep clone hay validate kiểu runtime. Một hệ thống thật cần ranh giới tạo/khôi phục đối tượng đáng tin cậy, kiểm tra các trường bắt buộc và quy tắc địa chỉ. Nếu snapshot có thể bị sửa bởi alias bên ngoài, nên sao chép/đóng băng hoặc thiết kế lưu state phù hợp. Không được suy rằng private constructor tự bảo đảm bất biến ở runtime.

### 6.1. Đặt API có ngữ nghĩa thay vì phủ một chuỗi getter mới

Hai cách dưới đây khác nhau:

~~~typescript
// Cách A: caller vẫn đi qua nhiều cấu trúc.
order.getFulfillment()
  .getShipment()
  .getDestination()
  .getPostalCode();

// Cách B: caller hỏi đúng khái niệm mình cần.
order.shippingDestination().postalCode;
~~~

Cách B giúp caller không cần biết **Fulfillment/Shipment**. Tuy nhiên, nếu mọi field được bọc thêm một phương thức:

~~~typescript
order.getShippingCountryCode();
order.getShippingPostalCode();
order.getShippingStreetLine();
order.getShippingCity();
order.getShippingRegion();
~~~

và class chỉ chuyển tiếp hàng chục getter, rủi ro **Middle Man** có thể xuất hiện. Một **ShippingDestination** bất biến có tên rõ thường phù hợp hơn việc bọc từng primitive không có lý do riêng.

### 6.2. Phương thức có nên nằm trên Order hay một policy?

Nếu cần dữ liệu **mà Order thực sự sở hữu**, **order.shippingDestination()** có thể là API hợp lý.

Nếu câu hỏi là **“Đơn này có được giao xuyên biên giới không?”**, kết quả có thể phụ thuộc **quốc gia xuất kho**, luật vận chuyển và chính sách nhà cung cấp, không chỉ dữ liệu của Order. Một **ShippingEligibilityPolicy** nhận OrderDestination và thông tin nguồn đã xác thực có thể phù hợp hơn. Đừng ép mọi phép tính đọc dữ liệu Order thành method của Order chỉ để xóa dấu chấm.

## 7. Chuỗi lời gọi và Tell, Don't Ask

Nguyên tắc **Tell, Don't Ask** khuyến khích yêu cầu đối tượng **thực hiện hành vi mà nó có trách nhiệm thực hiện**, thay vì lấy toàn bộ state rồi tự quyết định thay nó.

Ví dụ dễ đáng nghi:

~~~typescript
function cancelIfNotPaid(order: MutableOrder): void {
  if (order.payment.status === "UNPAID") {
    order.status = "CANCELLED";
  }
}
~~~

Nếu **Order** sở hữu vòng đời xác nhận/hủy và điều kiện thanh toán, việc caller đọc status rồi sửa trạng thái trực tiếp dễ phá bất biến. Một API **order.cancelIfEligible()** hoặc **order.requestCancellation(...)** có thể bảo vệ ý nghĩa tốt hơn.

Tuy nhiên, **đừng biến Tell, Don't Ask thành “mọi truy vấn đều phải là method trên entity”**. Presenter cần đọc dữ liệu để hiển thị; serializer cần đọc DTO; một domain policy có thể cần dữ kiện từ nhiều aggregate. Khi đó hỏi dữ liệu qua **projection rõ hợp đồng** rồi quyết định ở đúng chủ sở hữu vẫn hợp lý.

### 7.1. Câu hỏi phân biệt truy vấn và quyết định

- Caller chỉ cần **biết một giá trị** để gọi port khác?
- Hay caller đang **thay đối tượng sở hữu dữ liệu quyết định điều gì là hợp lệ**?
- Quy tắc có thể thay mà không đổi cấu trúc dữ liệu không?
- Đưa quyết định vào Order có buộc Order biết hạ tầng, API hay chính sách của hệ thống khác không?

Nếu caller đang điều phối I/O, thường nên **giữ điều phối ở application service** và chỉ chuyển phần có ngữ nghĩa nội tại về domain.

## 8. Tại sao optional chaining không xóa được Message Chains?

Một cách sửa nhanh thường gặp:

~~~typescript
const postalCode =
  order?.fulfillment?.shipment?.destination?.postalCode;
~~~

Biểu thức này giúp tránh một số lỗi truy cập property trên **null/undefined**, nhưng caller vẫn biết **đúng các lớp lồng nhau**. Nếu thay **shipment.destination** bằng **delivery.location**, phải sửa chuỗi tương tự.

Nó còn đặt ra câu hỏi mới: **postalCode là undefined có nghĩa gì?**

- Đơn không giao tận nhà mà là **PICKUP**?
- Dữ liệu giao hàng chưa được tải?
- Snapshot từ DB bị thiếu trường bắt buộc?
- Đơn chưa đến giai đoạn có destination?
- API bên ngoài không cung cấp postal code ở một quốc gia?

Những trường hợp ấy có **cách xử lý nghiệp vụ khác nhau**, không nên gộp vào một fallback mặc định.

### 8.1. Fallback ngầm có thể che dữ liệu sai

~~~typescript
const code =
  order?.fulfillment?.shipment?.destination?.postalCode
  ?? "00000";
~~~

Nếu **"00000"** không phải giá trị hợp đồng cho một trường hợp hợp lệ, việc gán mặc định có thể khiến yêu cầu giao được gửi tới vùng sai. **Không biết địa chỉ** không đồng nghĩa **địa chỉ có mã 00000**.

Nếu điểm giao là bắt buộc, parser hoặc constructor phải từ chối input thiếu. Nếu một số loại đơn không có địa chỉ, dùng một **kiểu trạng thái có phân biệt** để caller biết đang xử lý loại nào.

### 8.2. Một trường nullable đôi khi hoàn toàn hợp lý

Một trang tổng quan có thể hiển thị **customer?.profile?.middleName** vì tên đệm thực sự không bắt buộc. Nếu UI chỉ cần trình bày dữ liệu tùy chọn, optional chaining có thể rõ ràng, không cần tạo nhiều lớp hay phương thức chuyển tiếp.

**Phân biệt:** null check ở ranh giới dữ liệu hoặc giá trị tùy chọn có thật không phải vấn đề; nhiều null checks nhằm đoán **cấu trúc hoặc vòng đời nội bộ** là dấu hiệu cần xem lại mô hình.

## 9. Chuỗi lời gọi qua trạng thái thay đổi theo pha

Một số message chain dài vì code đi qua nhiều dữ liệu chưa chắc tồn tại:

~~~typescript
session.checkout.quote.shipping.destination.postalCode
~~~

Nếu **checkout** có các pha **DRAFT**, **QUOTED**, **RESERVED**, chuỗi truy cập có thể không hợp lệ trước khi báo giá được tạo. Khi đó vấn đề không chỉ là Message Chains mà còn là **Temporary Field** hoặc **mô hình trạng thái không rõ**.

### 9.1. Biểu diễn giai đoạn có dữ liệu bắt buộc

~~~typescript
type DraftState = Readonly<{
  kind: "DRAFT";
  orderId: string;
}>;

type QuotedState = Readonly<{
  kind: "QUOTED";
  orderId: string;
  destination: ShippingDestination;
}>;

type CheckoutState = DraftState | QuotedState;
~~~

Một hàm yêu cầu **QuotedState** có thể sử dụng destination mà không phải tự lần qua các lớp có thể thiếu:

~~~typescript
function quoteDestination(
  state: QuotedState
): ShippingDestination {
  return state.destination;
}
~~~

Trong code được typecheck, **DraftState** không phù hợp với chữ ký này. Tuy nhiên, dữ liệu JSON/DB vẫn cần parser runtime; TypeScript union không tự ngăn dữ liệu giả hoặc ép kiểu không an toàn.

### 9.2. Không thêm một hàm trung gian chỉ để bọc null check

Nếu vấn đề thật là “DRAFT chưa có destination”, tạo **session.getShippingPostalCode()** rồi trả **undefined** không làm rõ điều kiện trước. Thiết kế tốt hơn có thể là **chuyển pha** hoặc **hàm chỉ nhận QuotedState**, tùy mô hình miền.

### 9.3. Không dùng các lớp trạng thái khi bài toán chỉ là dữ liệu lồng bình thường

Nếu một DTO hoàn toàn ổn định và luôn có địa chỉ, tạo bốn class trạng thái chỉ để giảm đường truy cập có thể là **Premature Generalization**. Chọn cấu trúc ít phức tạp nhất bảo vệ được trách nhiệm cần thiết.

## 10. Khi dữ liệu đến từ API hoặc database: đặt việc điều hướng ở adapter

Giả sử đối tác giao vận trả về:

~~~json
{
  "payload": {
    "shipment": {
      "destination": {
        "country": "VN",
        "zip": "00500"
      }
    }
  }
}
~~~

Đối tác có quyền đổi cấu trúc theo phiên bản hợp đồng. **Adapter** chính là nơi hợp lý để biết đường **payload.shipment.destination.zip**. Điều đáng nghi là để đường này xuất hiện ở nhiều domain service và use case.

### 10.1. Parser nhỏ kiểm tra dữ liệu thay vì ép kiểu

~~~typescript
function objectRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new Error("INVALID_OBJECT");
  }
  return value as Record<string, unknown>;
}

function nonBlankString(value: unknown, name: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + name);
  }
  return value;
}

function parsePartnerDestination(
  raw: unknown
): ShippingDestination {
  const root = objectRecord(raw);
  const payload = objectRecord(root.payload);
  const shipment = objectRecord(payload.shipment);
  const destination = objectRecord(shipment.destination);

  return Object.freeze({
    countryCode: nonBlankString(
      destination.country,
      "COUNTRY_CODE"
    ),
    postalCode: nonBlankString(
      destination.zip,
      "POSTAL_CODE"
    )
  });
}
~~~

Parser này **biết cấu trúc nhiều cấp** vì nhiệm vụ của nó là **dịch hợp đồng ngoài sang loại dữ liệu nội bộ**. Đó có thể là sự phụ thuộc **đúng chỗ**. Đừng chuyển parser vào Order domain nếu làm vậy khiến Order biết tên trường **payload**, **shipment** hoặc **zip** của một đối tác cụ thể.

### 10.2. Nếu API thay cấu trúc?

Chỉ adapter phải biết chi tiết thay đổi; các consumer nhận **ShippingDestination** vẫn cần countryCode/postalCode theo hợp đồng nội bộ. Khi hệ thống có V1 và V2 đồng thời, có thể cần hai parser hoặc bộ chọn phiên bản có quy tắc rõ, không nhất thiết để domain biết cả hai schema.

### 10.3. Tránh cho dữ liệu raw xuyên các tầng

~~~typescript
// Dễ làm nhiều caller lệ thuộc API ngoài:
function regionFromRawPartnerResponse(raw: any): string {
  return raw.payload.shipment.destination.zip;
}
~~~

Dùng **any** có thể che lỗi trường thiếu cho tới runtime. Nếu nhiều nơi nhận raw, mỗi nơi có thể tự diễn giải zip theo cách khác. Parser ở biên làm ranh giới lỗi và nghĩa của dữ liệu dễ kiểm chứng hơn.

**Lưu ý:** parser trên chỉ kiểm tra non-blank; không xác thực quốc gia có được hỗ trợ hoặc postal code có đúng quy tắc quốc gia. Những điều kiện đó thuộc hợp đồng hoặc policy được xác nhận của hệ thống, không được tự sáng tác trong một refactoring về Message Chains.

## 11. Trường hợp chain dài nhưng đáng giữ

### 11.1. Fluent API được thiết kế để ghép bước

~~~typescript
const query = db
  .selectFrom("orders")
  .where("status", "=", "OPEN")
  .orderBy("created_at", "desc")
  .limit(50);
~~~

Đây là **API fluent**: mỗi lời gọi diễn đạt một phép xây query, không nhất thiết để caller đi qua những object nội bộ của một aggregate. Nếu API được thiết kế ổn định và người dùng hiểu từng bước, chuỗi có thể rất dễ đọc.

Không nên tạo **db.buildMyOpenOrdersQuery()** cho mọi biến thể chỉ vì một dòng có nhiều dấu chấm. Một query nghiệp vụ được dùng nhiều lần có thể đáng đặt tên, nhưng lý do là **chính sách truy vấn được chia sẻ**, không phải số dấu chấm.

### 11.2. Duyệt cây, AST và cấu trúc dữ liệu

~~~typescript
type ExpressionNode = Readonly<{
  kind: string;
  children: ReadonlyArray<ExpressionNode>;
}>;
~~~

Một thuật toán phân tích cú pháp có thể đi qua **children** nhiều cấp. Nếu chính nhiệm vụ của nó là **duyệt cấu trúc cây**, việc biết shape của cây là hợp lý. Dù vậy, khi các consumer bên ngoài phải tự duyệt AST để lấy một khái niệm ổn định, một **visitor/query** có tên có thể giảm coupling.

### 11.3. DTO hoặc dữ liệu xuất báo cáo

Một renderer có thể đọc **report.sections[0].totals.netVnd** vì schema của báo cáo là hợp đồng của nó. Nếu renderer và schema cùng được quản lý, truy cập trực tiếp có thể đơn giản hơn hàng loạt lớp chuyển tiếp.

Cần kiểm tra **chủ sở hữu và vòng đời thay đổi**: dữ liệu chỉ đọc được công bố có thể cố ý để caller điều hướng. Đánh giá khác với việc caller lén điều khiển state nội bộ của một entity.

### 11.4. Giá trị thuần có cấu trúc ổn định

~~~typescript
type Coordinate = Readonly<{
  latitude: number;
  longitude: number;
}>;

type GeoPoint = Readonly<{
  coordinate: Coordinate;
}>;
~~~

**point.coordinate.latitude** không tự là vi phạm đóng gói nếu đây là mô hình dữ liệu thuần với schema được công bố. Tạo **point.getLatitude()** chỉ để rút ngắn đường truy cập có thể thêm gián tiếp mà không cải thiện ý nghĩa.

### 11.5. Khi một chuỗi thuộc API công khai

Một thư viện có thể đã công bố chuỗi **client.orders.v2.create(...)** như API điều hướng có chủ đích. Thay đổi nó chỉ để tuân theo một cách hiểu máy móc của Law of Demeter có thể gây breaking change không cần thiết.

## 12. Hide Delegate, Move Method hay một projection?

Ba kỹ thuật thường được đề xuất nhưng không có phương án nào luôn đúng.

| Tình huống | Lựa chọn phù hợp | Giới hạn |
| --- | --- | --- |
| Caller cần một **khả năng có tên** của Order, không cần biết đường truy cập. | **Hide Delegate**: order.shippingDestination(). | Nếu mỗi field đều có wrapper, dễ thành Middle Man. |
| Nhiều caller tự giải thích cùng quy tắc nội tại của Order. | **Move Method** hoặc hành vi thuộc module Order. | Không kéo database, notification, HTTP vào domain. |
| Codebase dùng immutable records và hàm thuần. | **Domain query/selector** như shippingDestinationOf(order). | Đặt tại module có chủ sở hữu; không chỉ trích xuất trong caller. |
| Caller cần một nhóm dữ liệu ổn định. | **Projection/Parameter Object** như ShippingDestination. | Đừng trả toàn bộ object graph chỉ để tránh thêm kiểu. |
| Nhiều nơi biết cấu trúc JSON/DB bên ngoài. | **Adapter/Mapper** tại ranh giới tích hợp. | Không làm domain biết schema đối tác. |
| Caller cần một thuật toán dựa vào dữ liệu từ nhiều nguồn. | **Domain Policy/Application Service** có đầu vào rõ. | Không ép một entity gánh nghiệp vụ liên aggregate. |
| Một chuỗi chỉ là fluent API hoặc duyệt cây đúng trách nhiệm. | **Giữ nguyên** khi không có rủi ro được xác nhận. | Vẫn cần test và quản lý hợp đồng công khai. |

### 12.1. “Move Method” có thể đặt sai chủ sở hữu

Ví dụ một service cần xác định **nhà vận chuyển nào rẻ nhất** theo báo giá từ nhiều đối tác. Phương thức có thể đọc **order.fulfillment.shipment.destination** và **courierQuotes**.

Chuyển cả logic gọi báo giá và chọn đối tác vào **Order** vì nó đọc địa chỉ Order sẽ tạo phụ thuộc không cần thiết vào API đối tác. Tốt hơn:

1. Order hoặc module Order cung cấp **ShippingDestination**.
2. Application service lấy báo giá qua các port.
3. Chính sách chọn đối tác nhận dữ liệu báo giá và yêu cầu cần thiết.
4. Application service điều phối lệnh giao và persistence.

**Move phần hành vi thuộc Order, không nhất thiết move toàn bộ use case.**

### 12.2. “Extract Function” trong caller có thể vẫn rò cấu trúc

~~~typescript
function getPostalCode(order: OrderSnapshot): string {
  return order.fulfillment.shipment.destination.postalCode;
}
~~~

Nếu đây là helper private của **ShippingUseCase**, một service khác lại có helper riêng tương tự, ta chỉ **đổi hình thức lặp**. Nên xem query có thuộc module Order hay adapter không, và có cần dùng một projection ý nghĩa hơn string đơn lẻ không.

### 12.3. “Introduce Parameter Object” không chữa mọi thứ

Một đối tượng **ShippingDestination** có tên tốt hơn việc truyền hai string không rõ vai trò. Nhưng nếu caller vẫn phải tự điều hướng Order để dựng nó ở nhiều nơi, **tri thức cấu trúc vẫn bị phân tán**. Cần xác định ai có quyền xây projection và kiểm tra tính hợp lệ.

## 13. Không làm lộ phụ thuộc mới khi giảm chuỗi cũ

Một refactoring thất bại có thể giảm số dấu chấm nhưng tạo dependency mới.

### 13.1. Ví dụ chuyển quá tay

~~~typescript
class OrderWithCourier {
  async scheduleShipment(courier: CourierPort): Promise<string> {
    // Bây giờ entity phải trực tiếp điều phối hạ tầng.
    throw new Error("Implementation intentionally omitted");
  }
}
~~~

Cách này có thể hợp lý trong một kiến trúc cụ thể nếu Order thực sự là một service boundary có nghĩa vụ điều phối, nhưng với **entity miền** đang đại diện dữ liệu/trạng thái đơn, thường không nên đưa thao tác network vào chỉ vì muốn “Tell, Don't Ask”.

### 13.2. So sánh phụ thuộc trước–sau

~~~mermaid
flowchart TD
  subgraph Risk["Rủi ro ban đầu"]
    SC["Shipping Use Case"] -. "biết từng mắt xích" .-> SN["Order/Fulfillment/Shipment/Destination"]
    SC --> CP["CourierPort"]
  end
  subgraph Preferred["Một cách phân chia phù hợp"]
    AC["Shipping Use Case"] --> PQ["Order domain query / API"]
    PQ --> OI["Order internal structure"]
    AC --> CO["CourierPort"]
  end
~~~

Hướng giảm coupling là **giữ phụ thuộc tới hợp đồng có ý nghĩa**, không phải chuyển dependency I/O theo phương thức đang refactor.

### 13.3. Bốn điều nên đo sau thay đổi

- **Cấu trúc bên trong còn được bao nhiêu caller ngoài module biết?**
- **Đổi đường lưu địa chỉ có còn làm nhiều service sửa không?**
- **Có phải thêm hàng loạt getter/setter để caller giữ lối cũ không?**
- **Domain có import thêm SDK, repository, presenter hay use case không?**

Nếu chỉ thay **a.b.c.d** bằng **a.getD()** nhưng mọi nơi vẫn tự diễn giải chọn D theo cùng quy tắc, cần xem liệu trách nhiệm đã được cải thiện thực sự hay chưa.

## 14. Kiểm thử trước–sau: dữ liệu đúng và side effect ổn định

Trong ví dụ, contract **ShippingRequest** gồm ba trường. Test cần bảo vệ **mã bưu chính dưới dạng string**, điểm giao của chính đơn hàng và số lần gọi CourierPort.

### 14.1. Bảng expected độc lập

| ID | Order ID | Country | Postal code | Kết quả ShippingRequest |
| --- | --- | --- | --- | --- |
| A | O-101 | VN | 00500 | O-101 / VN / 00500 |
| B | O-102 | US | 02108 | O-102 / US / 02108 |
| C | O-103 | JP | 100-0001 | O-103 / JP / 100-0001 |

Các giá trị là **fixture minh họa**, không khẳng định mã bưu chính cụ thể là hợp lệ cho mọi loại dịch vụ. Expected được viết theo **hợp đồng đầu vào/đầu ra**, không được tạo bằng cách gọi implementation mới để tránh test tự xác nhận sai.

### 14.2. Test kết quả và lời gọi port

~~~typescript
function orderFixture(
  orderId: string,
  countryCode: string,
  postalCode: string
): OrderSnapshot {
  return {
    orderId,
    fulfillment: {
      shipment: {
        destination: {
          countryCode,
          postalCode,
          streetLine: "Ví dụ"
        }
      }
    }
  };
}

describe("shipping request mapping", () => {
  const cases = [
    ["O-101", "VN", "00500"],
    ["O-102", "US", "02108"],
    ["O-103", "JP", "100-0001"]
  ] as const;

  for (const [orderId, countryCode, postalCode] of cases) {
    it("preserves destination for " + orderId, async () => {
      const capturedBefore: ShippingRequest[] = [];
      const courierBefore: CourierPort = {
        schedule: async request => {
          capturedBefore.push(request);
          return "SCHEDULE-1";
        }
      };

      const capturedAfter: ShippingRequest[] = [];
      const courierAfter: CourierPort = {
        schedule: async request => {
          capturedAfter.push(request);
          return "SCHEDULE-1";
        }
      };

      const order = orderFixture(
        orderId,
        countryCode,
        postalCode
      );

      const oldResult = await scheduleShipmentBefore(
        order,
        courierBefore
      );

      const newResult = await scheduleShipmentAfter(
        order,
        courierAfter
      );

      const expected: ShippingRequest = {
        orderId,
        countryCode,
        postalCode
      };

      expect(oldResult).toBe("SCHEDULE-1");
      expect(newResult).toBe("SCHEDULE-1");
      expect(capturedBefore).toEqual([expected]);
      expect(capturedAfter).toEqual([expected]);
    });
  }
});
~~~

Test theo phong cách Jest/Vitest. Nó xác nhận:

- **Kết quả từ port** không đổi.
- **CourierPort được gọi một lần** ở mỗi phiên bản.
- Mã bưu chính **giữ dạng chuỗi và số 0 đầu**, không bị chuyển thành number.
- Đầu vào mà adapter nhận là dữ liệu có nghĩa đã được xác nhận.

**Chỉ so newResult với oldResult là chưa đủ**: cả hai có thể cùng gửi sai country hoặc postal code. Vì thế test còn có **expected độc lập**.

### 14.3. Test query miền

~~~typescript
it("projects the shipping destination without exposing the graph", () => {
  const order = orderFixture("O-104", "VN", "00500");

  const destination = shippingDestinationOf(order);

  expect(destination).toEqual({
    countryCode: "VN",
    postalCode: "00500"
  });

  expect(Object.keys(destination).sort()).toEqual([
    "countryCode",
    "postalCode"
  ]);
});
~~~

Nếu sau này implementation của Order đổi, test này vẫn bảo vệ **hợp đồng ShippingDestination**, còn các test chi tiết về snapshot/mapper nằm ở module chịu trách nhiệm dữ liệu. Không cần test private helper từng bước nếu chúng không phải hợp đồng.

### 14.4. Test adapter từ dữ liệu ngoài

~~~typescript
describe("partner destination parser", () => {
  it("extracts a valid destination", () => {
    expect(parsePartnerDestination({
      payload: {
        shipment: {
          destination: {
            country: "VN",
            zip: "00500"
          }
        }
      }
    })).toEqual({
      countryCode: "VN",
      postalCode: "00500"
    });
  });

  it("rejects missing required structure", () => {
    expect(() => parsePartnerDestination({
      payload: {}
    })).toThrow("INVALID_OBJECT");
  });

  it("rejects a blank postal code", () => {
    expect(() => parsePartnerDestination({
      payload: {
        shipment: {
          destination: {
            country: "VN",
            zip: " "
          }
        }
      }
    })).toThrow("INVALID_POSTAL_CODE");
  });
});
~~~

Các test **parser** có thể khác test **domain query** vì trách nhiệm khác nhau. Việc tách hai ranh giới làm lỗi dữ liệu ngoài dễ phát hiện mà không khiến tất cả caller phụ thuộc vào tên trường của đối tác.

## 15. Bảo toàn lỗi khi thay đổi đường truy cập

Một chuỗi sâu có thể ném **TypeError** nếu thiếu một tầng. Refactoring tốt có thể muốn thay bằng lỗi nghiệp vụ rõ ràng, nhưng phải phân biệt:

- **Refactoring giữ hành vi:** đầu vào hợp lệ và hợp đồng đã công bố phải cho kết quả tương đương.
- **Sửa lỗi/siết validation:** dữ liệu thiếu hoặc sai kiểu được từ chối với mã lỗi mới, cần được xem là thay đổi có chủ đích.
- **Thay đổi hợp đồng đầu vào:** caller bắt đầu truyền Order mới hoặc DTO khác, có thể cần adapter và kế hoạch tương thích.

Ví dụ, nếu một API cũ đã trả **null** khi chưa có địa chỉ, thay nó bằng **throw** có thể ảnh hưởng client. Không được đánh đồng việc thay lỗi runtime bằng lỗi miền với một đổi cấu trúc không tác động bên ngoài.

### 15.1. Đầu vào thiếu không nên biến thành mặc định giả

~~~typescript
function shippingPostalOrUnknown(
  order: Partial<OrderSnapshot>
): string {
  // Chỉ minh họa ý tưởng nguy hiểm:
  return order.fulfillment?.shipment?.destination?.postalCode
    ?? "UNKNOWN";
}
~~~

Nếu **UNKNOWN** được gửi vào hệ thống giao hàng như một mã bưu chính hợp lệ, ứng dụng có thể tạo yêu cầu sai. Cần trả **Result**, loại trạng thái không giao tận nhà hoặc lỗi đã được đặc tả, tùy đúng nghĩa nghiệp vụ.

### 15.2. Khi có pickup và home delivery

Nếu Order có thể là đơn **PICKUP** hoặc **HOME**, một mô hình rõ hơn:

~~~typescript
type FulfillmentChoice =
  | Readonly<{
      kind: "PICKUP";
      storeId: string;
    }>
  | Readonly<{
      kind: "HOME";
      destination: ShippingDestination;
    }>;

function homeDestination(
  fulfillment: FulfillmentChoice
): ShippingDestination | null {
  return fulfillment.kind === "HOME"
    ? fulfillment.destination
    : null;
}
~~~

Ở đây **null** có nghĩa rõ: **PICKUP không có địa chỉ giao tận nhà**. Một use case chỉ xử lý HOME có thể nhận trực tiếp loại HOME để không cần kiểm tra null. Còn use case xử lý cả hai phải chọn theo **kind**.

**Giảm Message Chains** không có nghĩa phải ẩn luôn sự khác biệt nghiệp vụ giữa pickup và home.

## 16. Chỉ số chẩn đoán: chiều dài không phải thước đo duy nhất

Một số tín hiệu hữu ích:

| Tín hiệu | Vì sao hữu ích | Giới hạn |
| --- | --- | --- |
| **Độ sâu chuỗi truy cập** | Gợi ý caller có thể biết nhiều tầng. | Fluent API, DTO và AST có thể sâu hợp lệ. |
| **Số caller dùng cùng đường** | Cho thấy phạm vi ảnh hưởng khi đổi cấu trúc. | Nếu là contract công khai ổn định, nhiều consumer là bình thường. |
| **Số module ngoài owner biết chi tiết lồng** | Đánh giá rò rỉ cấu trúc giữa các ranh giới. | Phụ thuộc có chủ ý vẫn có thể chấp nhận. |
| **Churn khi đổi một mắt xích** | Đo chi phí thay đổi lan rộng. | Một thay đổi nghiệp vụ thật có thể cần sửa nhiều tầng. |
| **Số fallback/null check theo đường** | Gợi ý trạng thái hoặc nghĩa tùy chọn chưa rõ. | Validation ranh giới có thể đúng trách nhiệm. |
| **Số nơi tự chọn cùng khái niệm** | Gợi ý chính sách bị phân tán. | Hai use case có thể cần hai loại địa chỉ khác nhau. |
| **Mức lộ trạng thái mutable** | Caller có thể sửa object trung gian để phá bất biến. | Dữ liệu bất biến công bố để đọc khác với entity mutable. |
| **Độ khó test quyết định** | Nhiều mock để đi qua chuỗi có thể báo coupling. | Một số integration test cần collaborator thật. |
| **Số dependency mới sau refactor** | Phát hiện chuyển phương thức làm tăng coupling sai tầng. | Thêm một type/value object đúng chủ sở hữu có thể hợp lý. |

**Không có ngưỡng bắt buộc** như “ba dấu chấm là smell” hoặc “chuỗi dài hơn bốn method phải Move Method”. Hãy dùng các chỉ số để **đặt câu hỏi**, kết hợp với chủ sở hữu và lịch sử thay đổi.

### 16.1. Một phép thử tác động thay đổi

Viết giả định: **Order đổi cách lưu điểm giao nhưng yêu cầu lên lịch không đổi**.

Liệt kê các file dự kiến phải sửa:

- Nếu phải sửa mười use case và màn hình chỉ để thay **fulfillment.shipment.destination** bằng **delivery.location**, có dấu hiệu coupling cấu trúc.
- Nếu chỉ **module Order** và một mapper phải đổi, còn các service gọi **shippingDestination()** hoặc **shippingDestinationOf()** vẫn ổn, ranh giới đã phát huy giá trị.
- Nếu cả mười nơi thực sự có **nghiệp vụ riêng mới**, không nên coi mọi sửa đổi là Shotgun Surgery.

Số file chỉ có ý nghĩa khi biết **vì sao** mỗi file phải thay đổi.

## 17. Những cách sửa dễ tạo smell mới

### 17.1. Tạo một lớp trung gian cho mỗi mắt xích

~~~typescript
const postal = order
  .getOrderFacade()
  .getFulfillmentFacade()
  .getShipmentFacade()
  .getDestinationFacade()
  .getPostalCode();
~~~

Số lớp tăng nhưng caller vẫn đi qua một chuỗi dài; việc điều hướng càng phức tạp. Nếu các facade chỉ forward, **Middle Man** có thể xuất hiện.

**Hướng tránh:** tạo một khả năng hoặc projection đúng **khái niệm caller cần**, không tạo thêm wrapper chỉ để giữ từng bước.

### 17.2. Tạo một method tên quá cụ thể theo một consumer

Ví dụ **order.getPostalCodeForCourierXTemplateY()** buộc domain biết chi tiết phiên bản của đối tác. Một **ShippingDestination** trung lập có thể tốt hơn; việc format theo Courier X thuộc adapter.

**Hướng tránh:** API domain đặt tên theo **ngữ nghĩa ổn định của domain**, adapter đặt tên theo hợp đồng bên ngoài.

### 17.3. Kéo I/O vào entity khi Move Method

Order bắt đầu import CourierClient hoặc gọi HTTP trực tiếp chỉ vì service đang đọc nhiều trường của Order. Điều này giảm một dòng chain nhưng tạo **phụ thuộc hạ tầng**.

**Hướng tránh:** chuyển phần truy vấn dữ liệu/hành vi nội tại vào domain; giữ việc gọi courier ở application/adapter.

### 17.4. Dùng optional chaining để che lỗi mô hình

Nhiều chuỗi **?.** và **?? default** có thể biến trạng thái sai thành dữ liệu tưởng hợp lệ. Nếu destination bắt buộc với đơn giao tận nhà, hãy xác thực ở ranh giới và sử dụng kiểu thể hiện điều kiện đó.

### 17.5. Tạo “CommonUtils” chứa mọi đường đi

Một file **DomainUtils** với các hàm **getOrderPostal**, **getCustomerEmail**, **getPaymentStatus** và hàng chục helper khác có thể làm trách nhiệm trở nên mơ hồ. Dù giảm chuỗi tại caller, kiến thức cấu trúc vẫn tập trung ở một nơi không có chủ sở hữu khái niệm.

**Hướng tránh:** nhóm query theo domain hoặc adapter chịu trách nhiệm, không theo việc chúng đều là “getter”.

### 17.6. Thay một chuỗi bằng getter trả object nội bộ mutable

~~~typescript
// Nguy hiểm nếu caller có thể sửa destination trong Order.
const destination = order.getInternalDestination();
destination.postalCode = "00000";
~~~

Một getter có thể giảm độ dài chuỗi nhưng phá đóng gói nếu nó trả tham chiếu mutable. Cân nhắc value object, snapshot phòng thủ hoặc API hành vi có guard. **Readonly** ở TypeScript là bảo vệ kiểu tĩnh và không tự ngăn alias JavaScript sửa dữ liệu.

### 17.7. Gộp các truy vấn có cùng hình dạng nhưng khác ngữ nghĩa

**Địa chỉ giao tại thời điểm đặt đơn**, **địa chỉ mặc định hiện tại của khách** và **địa chỉ xuất hóa đơn** có thể cùng chứa postalCode/countryCode nhưng có **nguồn sở hữu và vòng đời khác nhau**.

Gộp thành **getAddress()** không rõ nghĩa có thể làm caller nhận sai dữ liệu. Hãy đặt tên theo mục đích và đặc tả.

### 17.8. Giữ cache sai vòng đời

Một service lưu **lastDestination** để tránh đi qua chain, rồi tái sử dụng cho request khác. Kết quả có thể là địa chỉ của đơn trước.

**Hướng tránh:** query rõ trạng thái, context theo request, cache có key/invalidation đúng hoặc không cache khi chưa cần.

### 17.9. Tạo generic deep accessor để che toàn bộ cấu trúc

Một helper kiểu **getPath(order, "fulfillment.shipment.destination.postalCode")** không tự giảm coupling: chuỗi path vẫn là cấu trúc nội bộ ở caller, nay mất thêm hỗ trợ typecheck.

**Hướng tránh:** dùng **truy vấn có tên và hợp đồng**, không chuyển đường truy cập thành string để né refactor.

### 17.10. Đổi cấu trúc và quy tắc cùng lúc

Khi chuyển sang shippingDestinationOf, người sửa đồng thời đổi cách chọn địa chỉ từ **địa chỉ của đơn** sang **địa chỉ mặc định hiện tại của customer**. Các test chỉ kiểm tra địa chỉ trùng nhau nên vẫn xanh.

**Hướng tránh:** test các tình huống dữ liệu **khác nhau theo nguồn và thời điểm**, tách việc đổi chính sách khỏi việc che đường truy cập.

## 18. Quy trình refactoring an toàn

### Bước 1 — Ghi đường truy cập đáng nghi

Ví dụ: **order.fulfillment.shipment.destination.postalCode** xuất hiện ở shipping use case, bộ lọc vùng và mapper.

Đừng quyết định ngay chỉ vì đường dài. Ghi **điều mỗi caller muốn đạt được**, không chỉ chép lại chuỗi.

### Bước 2 — Xác định owner và ranh giới

Ai sở hữu Order? **Fulfillment/Shipment** có phải chi tiết nội bộ, DTO được công bố hay model tích hợp? Nếu schema ngoài, adapter có thể là nơi đúng để điều hướng. Nếu entity miền, tránh bắt các use case biết cấu trúc sâu.

### Bước 3 — Lập bản đồ phụ thuộc

Tìm vị trí truy cập cùng path, nơi tự kiểm tra null, nơi dùng kết quả để quyết định và nơi thực hiện side effect. Ghi rủi ro thay đổi lan truyền và các module đang phụ thuộc cấu trúc.

### Bước 4 — Nêu ý nghĩa ổn định của dữ liệu

Ở ví dụ, đó là **ShippingDestination của Order**, không phải “trường postalCode ở tầng thứ tư”. Xác định những trường caller thực sự cần, vòng đời và khác biệt với địa chỉ khách hàng hiện tại.

### Bước 5 — Viết test và bảng expected

Có test với các giá trị mã bưu chính **có số 0 đầu**, nhiều quốc gia, dữ liệu bắt buộc thiếu và hợp đồng gọi CourierPort. Bảo vệ đúng số lần gọi, mã lỗi và thứ tự side effect nếu chúng là hợp đồng.

### Bước 6 — Thử thay đổi nhỏ nhất

Bắt đầu bằng **domain query/selector có tên** hoặc method **shippingDestination()** nếu phù hợp kiến trúc. Không cần dựng một hierarchy mới chỉ để thay một đường truy cập.

### Bước 7 — Di chuyển các caller có cùng nhu cầu

Những caller cần **điểm giao của đơn** chuyển sang API mới. Presenter hoặc adapter có nhiệm vụ khác có thể tiếp tục dùng data contract của chính mình.

### Bước 8 — Giữ tương thích nếu có consumer ngoài

Nếu snapshot hoặc getter cũ thuộc public API, không tự xóa ngay. Có thể giữ adapter/wrapper có thời hạn, đo usage và công bố lộ trình. Nếu chỉ là implementation private, phạm vi thay đổi có thể nhỏ hơn.

### Bước 9 — Kiểm tra dependency graph sau refactor

Xem Order có import CourierPort, logger, database hoặc presenter không; query có nằm đúng module không; có lớp chỉ chuyển tiếp không; có rò mutable reference không.

### Bước 10 — Đo lại bằng thay đổi giả định

Thử mô phỏng việc chuyển **shipment.destination** sang cấu trúc khác. Bao nhiêu caller ngoài module phải sửa? Khi chính sách địa chỉ thay đổi, có một nơi quyết định không? Nếu lợi ích không rõ hoặc abstraction mới làm code khó hơn, cân nhắc giữ nguyên đường truy cập ở ranh giới hợp lý.

## 19. Liên hệ với những code smell khác

| Code smell | Quan hệ với Message Chains |
| --- | --- |
| **Feature Envy** | Caller đi sâu vào dữ liệu đối tượng khác rồi tự thực hiện nhiều quy tắc của đối tượng ấy. |
| **Misplaced Behavior** | Logic thuộc Order có thể đang nằm tại ShippingUseCase; nhưng I/O điều phối vẫn nên ở use case. |
| **Shotgun Surgery** | Đổi một tầng cấu trúc Order buộc sửa nhiều caller ở ngoài module sở hữu. |
| **Middle Man** | Hide Delegate quá mức có thể tạo hàng loạt phương thức chỉ chuyển tiếp. |
| **Data Class** | Một model chỉ công bố nhiều field có thể khiến caller tự suy trạng thái và quy tắc; nhưng DTO/immutable record không tự sai. |
| **Temporary Field** | Chuỗi có nhiều đoạn nullable vì dữ liệu chỉ tồn tại trong một pha. |
| **Primitive Obsession** | Một địa chỉ hoặc mã vùng có ngữ nghĩa bị truyền rải dưới dạng string không rõ vai trò. |
| **Duplicate Code** | Nhiều caller copy cùng đường truy cập và cùng fallback/validation. |
| **Large Class** | Đưa tất cả hành vi đọc dữ liệu về Order có thể khiến entity ôm cả UI, tích hợp và policy. |
| **Premature Generalization** | Tạo generic navigation framework cho một đường truy cập đơn giản có thể làm phức tạp quá sớm. |

**Đây là các giả thuyết, không phải chẩn đoán tự động.** Một thay đổi giảm Message Chains có thể làm tăng Middle Man hoặc Misplaced Behavior nếu không xác định trách nhiệm.

## 20. Các bài tập tình huống

### Bài A — Đổi cấu trúc Order làm sửa mười service

Mười use case đều đọc **order.fulfillment.shipment.destination.postalCode**. Nhóm domain chuẩn bị đổi sang **order.delivery.location.postalCode** nhưng ngữ nghĩa điểm giao không đổi.

**Hướng phân tích:** Đây là tín hiệu mạnh về coupling cấu trúc. Đề xuất một query/domain API có tên **shippingDestination** tại owner của Order, test kết quả và di chuyển caller có cùng nhu cầu. Không chuyển các lời gọi courier/network vào Order.

### Bài B — Parser đọc JSON nhiều tầng

Một adapter phiên bản V1 lấy **payload.shipment.destination.zip** từ response bên ngoài, xác thực trường bắt buộc, rồi trả **ShippingDestination**.

**Hướng phân tích:** Chain nằm đúng nơi chịu trách nhiệm chuyển đổi schema. Không nhất thiết là smell. Chỉ cần đảm bảo các service còn lại không phụ thuộc trực tiếp path V1 và contract test của adapter đủ rõ.

### Bài C — Chuỗi builder của thư viện

Một query builder viết **select().where().orderBy().limit()**. Reviewer muốn tạo wrapper để chỉ còn một dấu chấm.

**Hướng phân tích:** Chuỗi fluent có thể là API công khai có chủ đích; dấu chấm không phải tiêu chí. Chỉ trích xuất query nếu có chính sách được dùng lại hoặc độ phức tạp thật.

### Bài D — Optional chaining trả mã giả

Một use case dùng **order?.delivery?.address?.postalCode ?? "00000"** rồi gọi courier, dù đơn giao tận nhà bắt buộc có địa chỉ.

**Hướng phân tích:** Optional chaining không giải quyết hợp đồng thiếu dữ liệu. Cần parser/constructor bảo vệ required fields và xử lý sai trạng thái bằng lỗi phù hợp, không dùng mã giả nếu chưa được nghiệp vụ cho phép.

### Bài E — Getter trả tham chiếu mutable

**order.getDeliveryAddress()** trả object nội bộ có **postalCode** public. Caller sửa mã trực tiếp, bỏ qua validation.

**Hướng phân tích:** Đường truy cập ngắn hơn nhưng đóng gói kém hơn. Cần projection/snapshot phòng thủ, value object hoặc hành vi cập nhật có guard, tùy quyền sở hữu.

### Bài F — Một domain policy cần dữ liệu của hai aggregate

Một quy tắc xác định giao xuyên biên giới dựa trên **điểm xuất kho** và **điểm nhận hàng**. Một người muốn đặt toàn bộ logic vào Order chỉ vì Order có destination.

**Hướng phân tích:** Nếu Order không sở hữu điểm xuất kho và chính sách vùng, một domain policy nhận hai dữ kiện có thể là nơi đúng hơn. Không kéo StoreRepository vào Order để loại chuỗi lời gọi.

### Bài G — Ba loại địa chỉ khác nhau

Order có **shippingDestination**, Customer có **defaultAddress** và Invoice có **billingAddress**. Một helper chung **getPostalCode(object)** cố trả mã bưu chính cho cả ba.

**Hướng phân tích:** Cùng cấu trúc field không đồng nghĩa cùng ngữ nghĩa. Nên giữ tên theo vai trò và vòng đời, tránh gộp sai nguồn sự thật.

### Bài H — Hàm trích xuất vẫn ở sai module

Một developer chuyển chuỗi dài thành **getPostalCode(order)** nhưng đặt helper riêng ở năm service. Khi đổi cấu trúc Order, năm helper vẫn phải sửa.

**Hướng phân tích:** Extract Function cải thiện đọc mã cục bộ nhưng chưa giảm coupling xuyên module. Cần một owner cho truy vấn có cùng ngữ nghĩa.

### Bài I — Bỏ chuỗi bằng cách kéo SDK vào entity

Service cũ gọi **order.delivery.address** rồi dùng CourierSDK. Sau refactor, **Order.scheduleViaCourierSdk()** trực tiếp gọi network.

**Hướng phân tích:** Có thể làm giảm đường truy cập nhưng tạo phụ thuộc hạ tầng tại domain. Giữ Order chỉ cung cấp dữ kiện/biến đổi nội tại; application service chịu I/O, transaction và retry.

### Bài J — Duyệt AST trong compiler

Một thuật toán compiler đi qua nhiều **node.children[i].children[j]** vì nó đang phân tích cấu trúc cây.

**Hướng phân tích:** Đó có thể là trách nhiệm chính đáng. Cần đánh giá liệu có traversal API/visitor giúp giảm logic lặp không, không áp dụng Hide Delegate máy móc.

### Bài K — Chuỗi ở public API đã công bố

SDK cho phép **client.orders.v2.create(...)** và nhiều bên ngoài đang sử dụng. Nhóm muốn rút ngắn thành **client.createOrder(...)** rồi xóa API cũ ngay.

**Hướng phân tích:** Phải xem hợp đồng tương thích. Chuỗi API công khai được thiết kế có chủ đích không mặc nhiên là smell; nếu có API mới cần deprecation/versioning và kiểm tra consumer.

### Bài L — Refactor đổi nguồn địa chỉ

Trước refactor, courier dùng địa chỉ đã chốt trên Order; sau refactor, **shippingDestinationOf** lấy địa chỉ mặc định hiện tại từ Customer.

**Hướng phân tích:** Đây là thay đổi ngữ nghĩa, không chỉ che cấu trúc. Cần test hai địa chỉ khác nhau, xác nhận nguồn sự thật và tách quyết định nghiệp vụ khỏi refactoring cấu trúc.

## 21. Checklist cho code review

Trước khi đề xuất xử lý một Message Chains, hãy trả lời:

- **Ranh giới:** chain nằm trong adapter/algorithm được quyền biết schema, hay ở caller ngoài owner?
- **Ngữ nghĩa:** caller thực sự muốn biết dữ kiện nào hoặc thực hiện hành vi gì?
- **Tính ổn định:** đường đi là hợp đồng công khai hay chi tiết nội bộ có thể đổi?
- **Phụ thuộc:** có bao nhiêu module ngoài owner biết các lớp trung gian?
- **Quy tắc:** caller chỉ đọc dữ liệu hay đang tự đưa ra quyết định thuộc đối tượng khác?
- **Null:** một mắt xích vắng mặt là tình huống hợp lệ, trạng thái chưa sẵn sàng hay dữ liệu lỗi?
- **Đóng gói:** API mới có lộ tham chiếu mutable hoặc yêu cầu thêm setter không?
- **Chủ sở hữu:** query/method nên nằm trong domain, module hàm thuần, adapter, presenter hay policy?
- **Phụ thuộc mới:** chuyển hành vi có đưa repository, SDK, HTTP, UI hoặc vòng import vào domain không?
- **Trùng lặp:** những caller có thật sự cần cùng một projection/nguồn sự thật không?
- **Test:** có expected độc lập, giá trị biên, mã bưu chính dạng string, lỗi và side effect không?
- **Tương thích:** có consumer ngoài phụ thuộc vào schema/path/getter cũ không?
- **Hiệu quả:** một thay đổi cấu trúc nội bộ có còn lan đến nhiều use case không?

Một nhận xét pull request có thể viết:

> **Dấu hiệu:** nhiều use case truy cập **order.fulfillment.shipment.destination** để lấy countryCode/postalCode, dù các use case chỉ cần điểm giao của đơn.  
> **Rủi ro:** thay chi tiết lưu trữ trong Order buộc sửa caller; một số nơi tự chọn địa chỉ và fallback khác nhau.  
> **Phạm vi đề xuất:** thêm **shippingDestinationOf(order)** trong module Order (hoặc **order.shippingDestination()** nếu dùng entity có hành vi), trả **ShippingDestination** gồm dữ liệu cần thiết.  
> **Phạm vi giữ nguyên:** ShippingUseCase vẫn gọi CourierPort; adapter vẫn chịu schema ngoài và validation của provider.  
> **Kiểm chứng:** test các fixture VN/US/JP với postal code giữ số 0 đầu, so request trước–sau và xác nhận port được gọi một lần; test lỗi parser ở ranh giới.  
> **Ràng buộc thiết kế:** không trả tham chiếu mutable, không tạo getter cho mọi mắt xích, không kéo CourierSDK vào Order.  
> **Tiêu chí:** khi đổi nội bộ **Shipment → Delivery**, các use case không phải tự lần lại cấu trúc để tìm điểm giao.

## Kết luận

**Message Chains** đáng nghi khi **bên gọi phải hiểu nhiều lớp cấu trúc bên trong của đối tượng khác** để lấy một dữ kiện hoặc thực hiện một quyết định mà nó không thực sự sở hữu. Rủi ro nằm ở **coupling và thay đổi lan rộng**, không nằm ở số dấu chấm trong một biểu thức. Những chuỗi được thiết kế có chủ đích trong fluent API, adapter, DTO hoặc thuật toán duyệt cây có thể hoàn toàn hợp lý.

Khi có bằng chứng về vấn đề, hãy xác định **khái niệm caller thực sự cần**, chọn đúng nơi sở hữu truy vấn hoặc hành vi, rồi đưa ra API/projection có tên và hợp đồng rõ. Dùng Hide Delegate, Extract Function, Move Method hoặc adapter theo ngữ cảnh; không chuyển I/O vào entity, không phơi trạng thái mutable và không biến một chuỗi dài thành nhiều lớp Middle Man.

**Refactoring có giá trị khi caller bớt phụ thuộc vào cấu trúc nội bộ, những quy tắc quan trọng có chủ sở hữu rõ, hành vi được test bảo vệ và hệ thống có thể thay đổi mô hình mà không kéo theo những sửa đổi không cần thiết.**
