# Sử dụng dữ liệu bất biến khi phù hợp

Khi hai module cùng giữ một tham chiếu đến một đối tượng có thể thay đổi, một bên có thể vô tình làm thay đổi dữ liệu mà bên kia đang sử dụng. Lỗi thường không xuất hiện ngay tại nơi sửa dữ liệu: một consumer thay đổi trường của đối tượng, một consumer khác đọc lại sau đó và nhận kết quả khác với điều nó đã giả định. Những phụ thuộc qua trạng thái dùng chung như vậy làm hành vi khó dự đoán và khiến việc thay đổi triển khai dễ gây tác động dây chuyền.

**Dữ liệu bất biến (immutable data)** là dữ liệu không bị sửa tại chỗ sau khi được tạo. Khi cần một trạng thái mới, chương trình tạo ra giá trị hoặc cấu trúc mới thể hiện trạng thái đó. Các thành phần có thể cùng đọc một giá trị bất biến mà không phải lo một consumer khác âm thầm thay đổi nội dung của nó.

Trong thiết kế liên kết lỏng, dữ liệu bất biến đặc biệt hữu ích tại ranh giới giữa các module, trong thông điệp và snapshot dùng chung. Nó giúp giảm phụ thuộc vào thứ tự truy cập, hạn chế tác dụng phụ và làm rõ dữ liệu mà consumer nhận được. Tuy nhiên, không phải mọi trạng thái đều cần bất biến. Trạng thái nghiệp vụ vẫn cần thay đổi; điều quan trọng là đặt quyền thay đổi ở đúng thành phần sở hữu và công bố trạng thái mới qua hợp đồng rõ ràng.

## 1. Bất biến nghĩa là gì?

Một giá trị bất biến giữ nguyên nội dung sau khi được tạo. Nếu cần cập nhật, chương trình tạo giá trị mới thay vì sửa giá trị cũ.

Ví dụ, với một điểm hai chiều:

~~~ts
type Point = Readonly<{
  x: number;
  y: number;
}>;

const start: Point = { x: 2, y: 5 };

const moved: Point = {
  x: start.x + 3,
  y: start.y + 1
};
~~~

Sau khi tạo moved, start vẫn có tọa độ ban đầu. Hai giá trị có thể cùng tồn tại và được sử dụng độc lập.

Với dữ liệu có thể thay đổi, cập nhật thường diễn ra trực tiếp trên cùng một đối tượng:

~~~ts
type MutablePoint = {
  x: number;
  y: number;
};

const point: MutablePoint = { x: 2, y: 5 };
point.x += 3;
point.y += 1;
~~~

Cách viết mutable không tự động sai. Nó phù hợp khi một thành phần sở hữu trạng thái và kiểm soát mọi thay đổi. Rủi ro tăng lên khi nhiều thành phần cùng giữ tham chiếu có thể sửa đến cùng một đối tượng mà không có quy tắc quyền sở hữu rõ.

Cần phân biệt hai ý:

- **Dữ liệu bất biến:** một giá trị hoặc snapshot không bị sửa sau khi công bố.
- **Trạng thái nghiệp vụ:** có thể thay đổi theo thời gian thông qua các hành động hợp lệ.

Một đơn hàng có thể chuyển từ chờ xác nhận sang đã xác nhận rồi đã giao. Việc dùng dữ liệu bất biến không ngăn những chuyển đổi đó; mỗi lần chuyển đổi tạo ra trạng thái mới hoặc một sự kiện mới, theo quy tắc do Order sở hữu.

## 2. Vì sao dữ liệu mutable dùng chung tạo coupling?

Giả sử Inventory cung cấp một đối tượng thông tin sản phẩm cho Checkout. Cả hai cùng giữ tham chiếu đến một object:

~~~ts
type ProductInfo = {
  productId: string;
  name: string;
  availableQuantity: number;
};

const product: ProductInfo = {
  productId: "P-100",
  name: "Bàn phím",
  availableQuantity: 8
};

const inventoryView = product;
const checkoutView = product;

checkoutView.availableQuantity = 0;
~~~

Sau dòng cuối, inventoryView cũng nhìn thấy availableQuantity bằng 0 vì hai biến cùng trỏ đến một object. Checkout đã thay đổi dữ liệu mà Inventory có thể đang coi là trạng thái của mình.

Điều này tạo ra nhiều dạng phụ thuộc:

- **Phụ thuộc alias:** nhiều biến hoặc module cùng tham chiếu một object.
- **Phụ thuộc thứ tự:** kết quả phụ thuộc vào consumer nào sửa dữ liệu trước.
- **Phụ thuộc tác dụng phụ:** một lời gọi tưởng chỉ đọc hoặc chuẩn bị dữ liệu lại làm thay đổi trạng thái nơi khác.
- **Phụ thuộc thời điểm:** consumer giữ tham chiếu và thấy dữ liệu thay đổi ở thời điểm không dự kiến.
- **Phụ thuộc quyền sở hữu:** không rõ thành phần nào được phép sửa trường nào.
- **Khó kiểm thử:** test có thể ảnh hưởng lẫn nhau vì dùng chung object hoặc fixture mutable.

Một module có thể vô tình dựa vào việc consumer khác không sửa object. Giả định đó hiếm khi được thể hiện trong chữ ký API. Khi thêm consumer mới hoặc thay đổi cách cache dữ liệu, lỗi có thể xuất hiện dù interface không đổi.

Dữ liệu bất biến giúp loại bỏ một phần rủi ro: nếu consumer chỉ nhận được giá trị không thể sửa, nó có thể đọc và tính toán mà không làm thay đổi trạng thái nguồn.

## 3. Chia sẻ snapshot bất biến qua ranh giới module

Một cách tổ chức hữu ích là để module sở hữu dữ liệu quyết định cách cập nhật, còn các module khác nhận snapshot chỉ đọc.

Ví dụ, Order sở hữu trạng thái đơn hàng. Consumer có thể nhận một OrderSnapshot:

~~~ts
type OrderLineSnapshot = Readonly<{
  productId: string;
  quantity: number;
  unitPrice: number;
}>;

type OrderSnapshot = Readonly<{
  id: string;
  status: "draft" | "confirmed" | "cancelled";
  lines: readonly OrderLineSnapshot[];
  total: number;
  version: number;
}>;

interface OrderQueries {
  getById(orderId: string): Promise<OrderSnapshot | null>;
}
~~~

Snapshot cung cấp thông tin cần cho consumer. Các trường và danh sách được khai báo chỉ đọc ở mức kiểu dữ liệu. Consumer có thể hiển thị, tính toán hoặc tạo báo cáo mà không cần truy cập trực tiếp vào aggregate nội bộ của Order.

Khi muốn thay đổi đơn hàng, consumer gửi yêu cầu có ý nghĩa nghiệp vụ:

~~~ts
type AddOrderLine = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
  expectedVersion: number;
}>;

interface OrderCommands {
  addLine(command: AddOrderLine): Promise<OrderSnapshot>;
  cancel(orderId: string, reason: string): Promise<OrderSnapshot>;
}
~~~

Order xác thực yêu cầu, kiểm tra quyền, duy trì bất biến và quyết định trạng thái mới. Consumer không tự gán status hoặc sửa total. Nhờ vậy, quyền cập nhật vẫn nằm ở owner; dữ liệu bất biến là hình thức trao đổi an toàn giữa các thành phần.

Đây là sự kết hợp giữa encapsulation và immutable data:

- Owner giữ trạng thái có thẩm quyền và logic chuyển trạng thái.
- Consumer nhận snapshot bất biến phù hợp với nhu cầu đọc.
- Thay đổi đi qua command hoặc API công khai.
- Owner trả về snapshot mới hoặc phát sự kiện mô tả thay đổi.

## 4. Tạo trạng thái mới thay vì sửa tại chỗ

Trong lập trình theo hướng bất biến, thao tác cập nhật thường trả về một cấu trúc mới. Ví dụ, thêm một dòng hàng vào snapshot:

~~~ts
type Line = Readonly<{
  productId: string;
  quantity: number;
  unitPrice: number;
}>;

type Cart = Readonly<{
  lines: readonly Line[];
  total: number;
}>;

function addLine(cart: Cart, line: Line): Cart {
  const nextLines = [...cart.lines, line];

  return {
    lines: nextLines,
    total: nextLines.reduce(
      (sum, item) => sum + item.quantity * item.unitPrice,
      0
    )
  };
}
~~~

Hàm addLine không sửa cart. Nó tạo danh sách mới và trả về một Cart mới. Giá trị cũ vẫn có thể được dùng để so sánh, ghi lịch sử hoặc phục vụ một consumer đang xử lý snapshot trước đó.

Cách viết này cũng giúp hàm dễ kiểm thử hơn: cùng đầu vào sẽ tạo cùng đầu ra nếu hàm không phụ thuộc trạng thái bên ngoài hoặc nguồn ngẫu nhiên. Đây là một đặc điểm quan trọng của hàm thuần (pure function).

Một hàm thuần thường có hai tính chất:
- Kết quả chỉ phụ thuộc vào các đầu vào được truyền vào.
- Gọi hàm không làm thay đổi trạng thái bên ngoài hoặc tạo tác dụng phụ quan sát được.

Không phải mọi thao tác nghiệp vụ đều có thể là hàm thuần. Gửi tiền, ghi database hoặc phát thông điệp đều có tác dụng phụ. Nhưng có thể tách phần tính toán quyết định thành hàm thuần, rồi để owner thực hiện tác dụng phụ sau khi kiểm tra kết quả.

## 5. Bất biến nông và bất biến sâu

Một điểm dễ gây nhầm lẫn là khai báo một object là readonly không đồng nghĩa toàn bộ dữ liệu lồng bên trong đã bất biến.

Ví dụ:

~~~ts
type OrderView = Readonly<{
  id: string;
  address: {
    city: string;
  };
}>;

const view: OrderView = {
  id: "O-100",
  address: { city: "Hà Nội" }
};

view.address.city = "Đà Nẵng";
~~~

Trong TypeScript, Readonly ở ví dụ trên chỉ ngăn gán lại thuộc tính cấp cao nhất như id hoặc address. Object address bên trong vẫn có thể bị sửa. Đây là **bất biến nông (shallow immutability)**.

Để thể hiện bất biến sâu hơn trong kiểu dữ liệu, các lớp lồng nhau cũng cần được khai báo chỉ đọc:

~~~ts
type AddressView = Readonly<{
  city: string;
}>;

type OrderView = Readonly<{
  id: string;
  address: AddressView;
}>;
~~~

Với mảng, cần dùng kiểu mảng chỉ đọc và phần tử cũng cần là kiểu chỉ đọc khi chúng là object:

~~~ts
type OrderLine = Readonly<{
  productId: string;
  quantity: number;
}>;

type OrderView = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;
~~~

Cần lưu ý rằng readonly trong TypeScript chủ yếu là kiểm tra ở thời điểm biên dịch. Nó không tự đóng băng object khi chương trình chạy. Một tham chiếu mutable khác vẫn có thể sửa object nếu nó được giữ ở nơi khác.

Trong JavaScript, Object.freeze có thể ngăn sửa thuộc tính ở runtime đối với object được đóng băng, nhưng mặc định chỉ đóng băng nông. Các object lồng nhau cần được xử lý riêng nếu muốn đóng băng sâu; các kiểu như Map, Set, Date hoặc object có hành vi tùy chỉnh cũng cần được xem xét cẩn thận. Vì vậy, không nên xem một lệnh freeze đơn lẻ là bảo đảm bất biến sâu cho mọi cấu trúc.

## 6. Dùng DTO và value object bất biến ở ranh giới

Các thành phần thường cần trao đổi dữ liệu qua API, message hoặc interface nội bộ. Nếu truyền thẳng entity mutable hoặc object thuộc ORM ra ngoài, consumer có thể vô tình phụ thuộc vào lazy loading, tracking, quan hệ nội bộ hoặc cơ chế ghi của persistence layer.

Một lựa chọn là chuyển dữ liệu sang DTO hoặc value object có ngữ nghĩa rõ và không cho sửa:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: string;
}>;

type ProductSummary = Readonly<{
  id: string;
  displayName: string;
  price: Money;
}>;

interface CatalogQueries {
  getProduct(productId: string): Promise<ProductSummary | null>;
}
~~~

Money ở đây biểu diễn số tiền theo đơn vị nhỏ nhất của đồng tiền, ví dụ xu, cùng mã tiền tệ. Cấu trúc này tránh để consumer tự đoán đơn vị của một số number. Owner của Catalog có thể thay đổi bảng hoặc ORM mà không làm lộ chi tiết lưu trữ.

DTO bất biến phù hợp khi:
- Nhiều consumer cần đọc cùng một thông tin.
- Consumer không cần sửa trạng thái nguồn.
- Dữ liệu được gửi qua tiến trình hoặc mạng.
- Muốn tránh chia sẻ entity mutable hoặc object có vòng đời phức tạp.
- Cần lưu snapshot để audit, báo cáo hoặc xử lý sau.

Không nên biến mọi DTO thành một bản sao toàn bộ domain model. Chỉ đưa trường consumer cần và có ý nghĩa rõ trong hợp đồng. Dữ liệu thừa làm hợp đồng rộng hơn và khiến consumer phụ thuộc vào những chi tiết không cần thiết.

## 7. Dữ liệu bất biến trong thông điệp và sự kiện

Thông điệp thường được gửi đến nhiều consumer, có thể xử lý ở thời điểm khác nhau hoặc bởi các tiến trình khác nhau. Nếu payload bị thay đổi sau khi gửi, một subscriber có thể nhận nội dung khác với subscriber khác hoặc dữ liệu lưu trong log không còn phản ánh điều đã phát.

Vì vậy, payload của event nên được xem như một snapshot bất biến tại thời điểm phát:

~~~ts
type OrderPlaced = Readonly<{
  eventId: string;
  orderId: string;
  occurredAt: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
  totalMinor: number;
  currency: string;
}>;
~~~

Event mô tả một sự kiện đã xảy ra. Consumer đọc payload và xây dựng trạng thái riêng của mình. Consumer không sửa event để thay đổi dữ liệu nguồn; nếu cần điều chỉnh nghiệp vụ, nó gửi command đến owner.

Một số nguyên tắc hữu ích:

- Tạo payload từ dữ liệu đã được xác nhận, không chia sẻ trực tiếp entity mutable đang được cập nhật.
- Dùng kiểu và định dạng ổn định cho timestamp, số tiền và mã định danh.
- Không gửi trường nội bộ mà consumer không cần.
- Gắn eventId hoặc định danh tương đương để xử lý trùng lặp khi cần.
- Quy định schema version và cách consumer xử lý trường mới hoặc trạng thái mới.
- Không sửa event cũ để phản ánh trạng thái hiện tại; phát event mới hoặc cung cấp snapshot mới.

Bất biến của payload không đồng nghĩa sự kiện chỉ được xử lý một lần. Hệ thống message vẫn có thể giao lại thông điệp. Consumer cần idempotency và quy tắc xử lý trùng theo hợp đồng giao nhận.

## 8. Bất biến và trạng thái dùng chung trong hệ thống đồng thời

Khi nhiều luồng hoặc tiến trình cùng truy cập một object mutable, có thể xuất hiện race condition. Một luồng đọc trạng thái cũ, luồng khác cập nhật, rồi luồng đầu ghi đè kết quả mới. Dữ liệu bất biến giảm nguy cơ một tham chiếu bị sửa bất ngờ trong khi đang đọc.

Ví dụ, hai consumer cùng nhận snapshot số lượng tồn kho bằng 1. Cả hai đều có thể tính rằng mình được phép giữ một đơn vị. Việc snapshot bất biến giúp chúng không sửa lẫn nhau, nhưng tự nó không giải quyết xung đột cập nhật tại owner.

Owner vẫn cần cơ chế đảm bảo thao tác nguyên tử, chẳng hạn:
- Transaction và khóa phù hợp.
- Optimistic concurrency với version hoặc ETag.
- Conditional update dựa trên trạng thái hiện tại.
- Idempotency key cho yêu cầu có thể gửi lại.
- Hàng đợi hoặc bộ tuần tự hóa theo tài nguyên khi cần.

Ví dụ về version:

~~~ts
type InventorySnapshot = Readonly<{
  productId: string;
  available: number;
  version: number;
}>;

type ReserveCommand = Readonly<{
  productId: string;
  quantity: number;
  expectedVersion: number;
}>;

interface Inventory {
  getSnapshot(productId: string): Promise<InventorySnapshot>;
  reserve(command: ReserveCommand): Promise<InventorySnapshot>;
}
~~~

Consumer gửi expectedVersion cùng yêu cầu. Owner chỉ chấp nhận cập nhật nếu phiên bản hiện tại vẫn khớp và các quy tắc nghiệp vụ được đáp ứng. Nếu một consumer khác đã cập nhật trước, owner có thể trả xung đột để consumer đọc snapshot mới và quyết định lại.

Như vậy, bất biến dữ liệu giúp giảm tác dụng phụ do chia sẻ tham chiếu; transaction hoặc cơ chế đồng thời vẫn cần thiết để bảo vệ tính đúng đắn của các cập nhật cạnh tranh.

## 9. Kết hợp dữ liệu bất biến với trạng thái mutable được đóng gói

Không phải lúc nào cũng nên dùng cấu trúc bất biến cho mọi thứ. Một thành phần có thể cần quản lý trạng thái thay đổi thường xuyên và tối ưu bộ nhớ hoặc hiệu năng. Điều quan trọng là trạng thái mutable được giữ bên trong owner, mọi thay đổi đi qua hành vi có kiểm soát, và consumer chỉ nhận dữ liệu bất biến ở ranh giới.

Ví dụ, một aggregate Order có thể giữ các trường nội bộ mutable để thực hiện chuyển trạng thái trong phạm vi một đơn vị xử lý nghiệp vụ. Khi cần công bố ra ngoài, nó tạo snapshot:

~~~ts
type OrderLine = {
  productId: string;
  quantity: number;
  unitPrice: number;
};

class OrderAggregate {
  private status: "draft" | "confirmed" | "cancelled" = "draft";
  private readonly lines: OrderLine[] = [];

  constructor(private readonly id: string) {}

  addLine(line: OrderLine): void {
    this.lines.push({ ...line });
  }

  confirm(): void {
    if (this.lines.length === 0) {
      throw new Error("An empty order cannot be confirmed");
    }
    this.status = "confirmed";
  }

  toSnapshot(version: number): OrderSnapshot {
    return {
      id: this.id,
      status: this.status,
      lines: this.lines.map(line => ({
        productId: line.productId,
        quantity: line.quantity,
        unitPrice: line.unitPrice
      })),
      total: this.calculateTotal(),
      version
    };
  }

  private calculateTotal(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0
    );
  }
}
~~~

Đây là minh họa cách đóng gói trạng thái mutable bên trong aggregate và tạo snapshot cho consumer. Trong triển khai thật, cần bảo đảm các kiểu OrderLine và OrderSnapshot được khai báo nhất quán, dữ liệu được sao chép đủ sâu và việc lưu trạng thái cùng version được thực hiện theo transaction phù hợp.

Mô hình này cân bằng hai nhu cầu:
- Owner có thể tổ chức cập nhật nội bộ theo cách phù hợp với nghiệp vụ và hiệu năng.
- Consumer nhận giá trị ổn định, không có quyền sửa trực tiếp trạng thái của owner.

## 10. Khi nào nên dùng dữ liệu bất biến?

Dữ liệu bất biến đặc biệt hữu ích ở những nơi có nhiều consumer hoặc nhiều luồng xử lý cùng đọc một giá trị.

| Tình huống | Mức độ phù hợp | Lý do |
|---|---|---|
| DTO trả về từ API hoặc module khác | Rất phù hợp | Consumer chủ yếu đọc và không nên sửa dữ liệu nguồn |
| Event hoặc message payload | Rất phù hợp | Nội dung cần giữ nguyên sau khi phát |
| Snapshot dùng cho báo cáo hoặc audit | Rất phù hợp | Cần phản ánh dữ liệu tại một thời điểm |
| Cấu hình ứng dụng sau khi nạp | Phù hợp | Tránh một thành phần vô tình thay cấu hình của thành phần khác |
| Value object như Money, DateRange, Coordinates | Phù hợp | Giá trị được xác định bởi nội dung và thường không cần sửa tại chỗ |
| Trạng thái nội bộ của aggregate | Tùy thiết kế | Có thể mutable nếu owner đóng gói và kiểm soát mọi chuyển đổi |
| Buffer lớn hoặc dữ liệu nhị phân hiệu năng cao | Cần cân nhắc | Sao chép có thể tốn bộ nhớ; cần quản lý quyền sở hữu rõ |
| Socket, stream, transaction, file handle | Không phù hợp để coi như value bất biến | Đây là tài nguyên có vòng đời và trạng thái hoạt động |

Dữ liệu bất biến mang lại lợi ích rõ nhất khi giá trị được chia sẻ rộng, cần lưu lại hoặc cần được xử lý độc lập. Với tài nguyên có vòng đời như kết nối, stream hay transaction, cần quản lý trạng thái và quyền sở hữu tài nguyên thay vì áp dụng bất biến một cách máy móc.

## 11. Chi phí và giới hạn cần cân nhắc

Tạo bản sao mới khi cập nhật có thể tăng chi phí bộ nhớ và CPU, đặc biệt với cấu trúc lớn hoặc tần suất cập nhật cao. Nếu sao chép toàn bộ cây object cho mỗi thay đổi, hiệu năng có thể giảm.

Một số kỹ thuật giảm chi phí:

**Structural sharing.** Chỉ tạo mới phần cấu trúc thay đổi và tái sử dụng các nhánh bất biến không đổi. Điều này giúp giảm lượng dữ liệu phải sao chép, miễn là các phần được chia sẻ thực sự không bị sửa.

**Copy-on-write.** Chỉ tạo bản sao khi có nhu cầu thay đổi. Kỹ thuật này có thể phù hợp với cấu trúc lớn, nhưng cần hiểu rõ thời điểm sao chép và quyền sở hữu.

**Snapshot theo nhu cầu.** Chỉ tạo DTO chứa trường consumer cần thay vì sao chép toàn bộ entity hoặc aggregate.

**Giới hạn phạm vi bất biến.** Dùng bất biến tại ranh giới và cho dữ liệu được chia sẻ; giữ trạng thái mutable được đóng gói bên trong nơi sở hữu nếu có lý do hiệu năng hoặc mô hình nghiệp vụ phù hợp.

Cũng cần nhớ:
- Bất biến không tự xác thực dữ liệu. Giá trị sai vẫn có thể được tạo ra nếu không kiểm tra đầu vào.
- Bất biến không tự bảo đảm tính nhất quán giữa nhiều dịch vụ.
- Bất biến không thay thế transaction, khóa hoặc kiểm soát đồng thời.
- Readonly ở thời điểm biên dịch không tự ngăn sửa dữ liệu ở runtime.
- Sao chép nông có thể vẫn để lộ object lồng nhau có thể thay đổi.
- Việc dùng cấu trúc bất biến quá phức tạp có thể làm API khó hiểu và khó thao tác.

Hãy chọn mức bất biến dựa trên rủi ro chia sẻ trạng thái, nhu cầu consumer và chi phí thực thi.

## 12. Kiểm thử để bảo vệ dữ liệu bất biến

Kiểm thử cần xác nhận dữ liệu cũ không bị thay đổi ngoài ý muốn và consumer không thể làm sai trạng thái của owner.

Một số dạng kiểm thử hữu ích:

**Kiểm thử hàm thuần:** cùng đầu vào tạo cùng kết quả và đầu vào ban đầu không bị thay đổi.

**Kiểm thử snapshot:** sau khi tạo snapshot, thay đổi trạng thái nội bộ tiếp theo không làm snapshot cũ đổi nội dung.

**Kiểm thử ranh giới:** DTO hoặc event không để lộ tham chiếu mutable đến entity nội bộ.

**Kiểm thử bất biến sâu:** kiểm tra cả object lồng nhau, mảng và cấu trúc collection; không chỉ kiểm tra thuộc tính cấp cao nhất.

**Kiểm thử đồng thời:** nhiều yêu cầu cập nhật cùng một tài nguyên vẫn duy trì bất biến tại owner.

**Kiểm thử phiên bản:** cập nhật với expectedVersion cũ bị phát hiện và xử lý theo hợp đồng.

Ví dụ với hàm thuần:

~~~ts
it("creates a new cart without changing the original", () => {
  const original: Cart = {
    lines: [{ productId: "P-1", quantity: 1, unitPrice: 100 }],
    total: 100
  };

  const next = addLine(original, {
    productId: "P-2",
    quantity: 2,
    unitPrice: 50
  });

  expect(original.lines).toHaveLength(1);
  expect(original.total).toBe(100);
  expect(next.lines).toHaveLength(2);
  expect(next.total).toBe(200);
});
~~~

Kiểm thử này xác nhận thao tác trả về một trạng thái mới và giữ nguyên đầu vào. Các kiểm thử khác vẫn cần xác nhận owner lưu trạng thái mới đúng và consumer nhận snapshot theo hợp đồng.

## 13. Quy trình áp dụng trong một hệ thống hiện có

Khi phát hiện trạng thái dùng chung đang tạo coupling, có thể cải thiện theo các bước:

1. **Tìm dữ liệu được chia sẻ:** xác định object, collection, entity hoặc payload nào được nhiều module giữ tham chiếu.
2. **Xác định owner:** làm rõ thành phần có thẩm quyền và những bất biến cần bảo vệ.
3. **Phân loại cách sử dụng:** consumer chỉ đọc, cần snapshot, hay thực sự có yêu cầu thay đổi nghiệp vụ?
4. **Thiết kế hợp đồng đọc:** tạo DTO, value object hoặc snapshot chỉ đọc với trường và ngữ nghĩa rõ ràng.
5. **Chuyển cập nhật qua owner:** thay việc sửa object hoặc ghi trực tiếp bằng command hoặc API có thẩm quyền.
6. **Chọn mức bất biến:** xác định bất biến nông hay sâu, cách sao chép và cách xử lý collection hoặc object lồng nhau.
7. **Kiểm thử hành vi:** bảo vệ đầu vào, snapshot cũ, bất biến, tính đồng thời và khả năng thay thế.
8. **Đo chi phí:** quan sát bộ nhớ, CPU, kích thước payload và độ trễ để điều chỉnh cách sao chép hoặc structural sharing.

Không nên đổi toàn bộ model mutable sang immutable chỉ vì muốn giảm coupling. Hãy bắt đầu tại các ranh giới có nhiều consumer, nơi trạng thái bị chia sẻ hoặc nơi lỗi do tác dụng phụ khó truy vết.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Cho rằng readonly TypeScript bảo vệ runtime | Object vẫn có thể bị sửa qua tham chiếu mutable khác | Kiểm soát alias, sao chép và dùng cơ chế runtime khi cần |
| Chỉ đóng băng object cấp cao nhất | Dữ liệu lồng nhau vẫn thay đổi | Xem xét bất biến sâu hoặc DTO có cấu trúc chỉ đọc |
| Consumer nhận entity mutable của owner | Có thể sửa trạng thái mà không qua quy tắc nghiệp vụ | Trả snapshot hoặc DTO chỉ đọc |
| Dùng immutable để thay thế kiểm soát đồng thời | Cập nhật cạnh tranh vẫn có thể ghi đè hoặc dùng version cũ | Dùng transaction, version và conditional update |
| Coi event bất biến nghĩa là giao đúng một lần | Message vẫn có thể được giao lại | Thiết kế idempotency ở consumer |
| Sao chép toàn bộ dữ liệu cho mọi cập nhật | Tốn bộ nhớ và CPU | Dùng structural sharing hoặc snapshot theo nhu cầu |
| Bất biến mọi tài nguyên | Khó quản lý socket, stream và transaction | Phân biệt value data với resource có vòng đời |
| Để consumer tự tạo trạng thái mới rồi ghi vào nguồn | Owner mất quyền bảo vệ bất biến | Consumer gửi command; owner quyết định trạng thái mới |

## 15. Checklist lựa chọn dữ liệu bất biến

Trước khi công bố một cấu trúc dữ liệu cho module khác, hãy kiểm tra:

- [ ] Có nhiều consumer giữ hoặc đọc cùng một tham chiếu không?
- [ ] Consumer có thực sự cần thay đổi dữ liệu nguồn không?
- [ ] Owner và quyền cập nhật đã được xác định rõ chưa?
- [ ] Snapshot hoặc DTO có chứa đúng những trường consumer cần không?
- [ ] Kiểu dữ liệu lồng nhau và collection có được bảo vệ khỏi sửa ngoài ý muốn không?
- [ ] Cần sao chép, đóng băng runtime hay chỉ cần hợp đồng chỉ đọc ở thời điểm biên dịch?
- [ ] Trạng thái cũ có cần được giữ để audit, so sánh hoặc xử lý bất đồng bộ không?
- [ ] Cập nhật cạnh tranh có cần version, transaction hoặc idempotency không?
- [ ] Chi phí bộ nhớ và CPU của việc tạo giá trị mới có chấp nhận được không?
- [ ] Có kiểm thử xác nhận snapshot không đổi và owner vẫn bảo vệ được bất biến không?

## Kết luận

Dữ liệu bất biến giúp các thành phần cùng đọc một giá trị mà không phải lo consumer khác sửa nó tại chỗ. Cách tiếp cận này hữu ích cho DTO, snapshot, event, cấu hình và value object ở ranh giới module. Trạng thái nghiệp vụ vẫn có thể thay đổi, nhưng quyền cập nhật nên thuộc về owner và được thực hiện qua command hoặc API có ý nghĩa. Cần phân biệt bất biến nông với bất biến sâu, readonly ở thời điểm biên dịch với bảo vệ runtime, và bất biến dữ liệu với kiểm soát đồng thời. Áp dụng có chọn lọc, kết hợp đóng gói và kiểm thử hợp đồng, giúp giảm tác dụng phụ từ trạng thái dùng chung và làm cho các thành phần cộng tác ít phụ thuộc vào chi tiết triển khai hơn.
