# Phá chu trình bằng chuyển trách nhiệm hoặc tách điểm phối hợp

Một chu trình phụ thuộc xuất hiện khi thành phần A cần B để hoàn thành công việc, đồng thời B lại cần A. Chu trình có thể trực tiếp như A gọi B rồi B gọi ngược A, hoặc gián tiếp qua nhiều module: A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A.

Chu trình khiến ranh giới giữa các thành phần mất rõ ràng. Một thay đổi nhỏ có thể yêu cầu sửa nhiều module cùng lúc; việc khởi tạo và kiểm thử trở nên khó khăn; thứ tự gọi dễ tạo vòng lặp lúc chạy. Trong thiết kế liên kết lỏng, cần phá chu trình bằng cách đặt trách nhiệm về đúng nơi sở hữu hoặc đưa phần phối hợp xuyên thành phần vào một điểm có chủ đích.

Bài học này tập trung vào hai hướng xử lý:

- **Chuyển trách nhiệm:** đưa một hành vi hoặc quyết định về thành phần sở hữu dữ liệu, quy tắc và kiến thức cần thiết để thực hiện nó.
- **Tách điểm phối hợp:** tạo một use case, process manager hoặc mediator điều phối các thành phần cùng tham gia một quy trình, để chúng không phải gọi ngược lẫn nhau.

Mục tiêu là làm cho đồ thị phụ thuộc có hướng rõ ràng, giữ hợp đồng cộng tác ổn định và giúp nhóm vẫn hiểu được luồng nghiệp vụ sau khi chu trình bị loại bỏ.

## 1. Nhận diện chu trình phụ thuộc

### 1.1. Chu trình là gì?

Trong đồ thị phụ thuộc, quy ước:

**A → B nghĩa là A phụ thuộc vào B để thực hiện trách nhiệm của mình.**

Một chu trình tồn tại khi có thể đi theo các cạnh phụ thuộc từ một thành phần và quay trở lại chính thành phần đó.

Ví dụ trực tiếp:

~~~mermaid
flowchart LR
    A[OrderService] --> B[InventoryService]
    B --> A
~~~

OrderService gọi InventoryService để giữ hàng. InventoryService lại gọi OrderService để kiểm tra hoặc cập nhật trạng thái đơn. Hai thành phần cùng biết quá nhiều về nhau.

Chu trình gián tiếp có thể dài hơn:

~~~mermaid
flowchart LR
    A[Order] --> B[Inventory]
    B --> C[Shipping]
    C --> A
~~~

Order phụ thuộc Inventory, Inventory phụ thuộc Shipping, còn Shipping phụ thuộc Order. Dù không có cặp nào gọi trực tiếp ngược nhau, đồ thị vẫn chứa một chu trình.

### 1.2. Phân biệt các loại chu trình

Chu trình có thể xuất hiện ở nhiều lớp:

| Loại chu trình | Biểu hiện | Hệ quả thường gặp |
|---|---|---|
| Mã nguồn hoặc package | Module import lẫn nhau | Khó biên dịch, đóng gói, tái sử dụng hoặc xác định thứ tự build |
| Dependency injection | Constructor của A cần B và constructor của B cần A | Container không thể khởi tạo hoặc phải dùng workaround |
| Lời gọi lúc chạy | A gọi B, trong quá trình xử lý B gọi lại A | Đệ quy ngoài ý muốn, stack tăng hoặc luồng xử lý khó theo dõi |
| Dữ liệu và schema | Hai thành phần cùng sở hữu hoặc cập nhật trạng thái của nhau | Quy tắc ghi chồng lấn, migration và thay đổi dữ liệu khó phối hợp |
| Quy trình nghiệp vụ | Hai bước chờ nhau hoặc phát sự kiện kích hoạt lẫn nhau | Quy trình lặp, không kết thúc hoặc khó phục hồi |

Một chu trình import không nhất thiết tạo ra vòng lặp lời gọi lúc chạy. Ngược lại, hai module có thể không import trực tiếp nhau nhưng vẫn tạo chu trình qua event, callback hoặc dữ liệu dùng chung. Cần xác định chính xác loại chu trình đang gây vấn đề trước khi chọn cách sửa.

### 1.3. Vì sao chu trình làm tăng liên kết?

Khi A và B phụ thuộc hai chiều:

- Khó thay đổi A mà không hiểu chi tiết của B.
- Khó thay B mà không kiểm tra các giả định của A.
- Kiểm thử riêng một thành phần thường cần mock hoặc khởi tạo thành phần còn lại.
- Khởi tạo đối tượng phụ thuộc vào thứ tự hoặc container phải xử lý vòng tham chiếu.
- Hai nhóm có thể phải phối hợp và phát hành thay đổi cùng lúc.
- Trách nhiệm nghiệp vụ có thể bị chia đôi, không rõ thành phần nào bảo vệ bất biến.

Chu trình còn làm cho tác động thay đổi khó dự đoán. Một thay đổi trong B có thể ảnh hưởng A, rồi lan sang mọi thành phần phụ thuộc A. Khi chu trình nối với nhiều module khác, phạm vi ảnh hưởng càng khó giới hạn.

## 2. Tìm nguyên nhân trước khi phá chu trình

### 2.1. Vẽ đồ thị phụ thuộc theo một quy ước thống nhất

Bắt đầu bằng việc liệt kê các module hoặc thành phần liên quan. Với mỗi quan hệ, ghi rõ:

- Bên nào cần bên nào?
- Phụ thuộc ở mức mã nguồn, lời gọi lúc chạy, dữ liệu hay quy trình?
- Phụ thuộc vào abstraction hay implementation cụ thể?
- Ai sở hữu dữ liệu và quy tắc đang được gọi?
- Quan hệ có bắt buộc hay chỉ phục vụ một luồng tùy chọn?

Không vẽ lẫn chiều gọi lúc chạy và chiều phụ thuộc mã nguồn. Ví dụ, use case có thể gọi adapter lúc chạy thông qua interface, trong khi adapter phụ thuộc mã nguồn vào interface do lõi ứng dụng định nghĩa. Hai góc nhìn có hướng mũi tên khác nhau và cần được ghi chú.

### 2.2. Tìm cả phụ thuộc tường minh và phụ thuộc ẩn

Các dấu hiệu cần kiểm tra:

- Import hai chiều giữa package hoặc module.
- Constructor của hai lớp nhận nhau làm dependency.
- Service locator, singleton hoặc registry được dùng để gọi ngược.
- Callback hoặc listener được đăng ký ngầm trong quá trình khởi tạo.
- Event consumer phát một event khác khiến producer ban đầu phản ứng lại.
- Hai thành phần truy cập trực tiếp cùng bảng, cache key hoặc biến toàn cục.
- Một module gọi API của module khác, còn module kia lại gọi API ngược để hoàn tất cùng một nghiệp vụ.

Dependency injection không tự động phá chu trình. Nếu A cần B và B cần A, việc truyền cả hai qua container chỉ chuyển nơi tạo vòng tham chiếu. Lazy injection hoặc service locator có thể trì hoãn lỗi, nhưng vẫn giữ nguyên sự phụ thuộc hai chiều về mặt thiết kế.

### 2.3. Xác định cạnh nào không thuộc về trách nhiệm của thành phần

Không phải mọi cạnh trong chu trình đều sai. Có thể một thành phần đang gọi đúng hợp đồng của thành phần khác, nhưng cạnh ngược xuất hiện vì trách nhiệm điều phối bị đặt sai chỗ.

Hãy hỏi:

1. Thành phần nào sở hữu dữ liệu cần được thay đổi?
2. Thành phần nào có đủ kiến thức để thực thi quy tắc nghiệp vụ?
3. Hành vi nào là quyết định cục bộ và hành vi nào là phối hợp nhiều bước?
4. Vì sao thành phần B cần gọi ngược A? B đang thiếu dữ liệu, thiếu một hợp đồng hay đang làm thay trách nhiệm điều phối?
5. Có thể truyền kết quả qua hợp đồng hoặc phát sự kiện mà không cần phụ thuộc ngược không?

Câu trả lời giúp chọn giữa chuyển trách nhiệm và tách điểm phối hợp.

## 3. Cách thứ nhất: chuyển trách nhiệm về đúng thành phần sở hữu

### 3.1. Nguyên tắc lựa chọn nơi sở hữu

Một hành vi nên nằm gần dữ liệu và bất biến mà nó bảo vệ. Thành phần sở hữu dữ liệu thường có thông tin cần thiết để xác định hành động hợp lệ.

Ví dụ:

- Quy tắc số lượng khả dụng và giữ hàng thuộc thành phần Kho.
- Quy tắc trạng thái hợp lệ của đơn thuộc thành phần Đơn hàng.
- Quy tắc ủy quyền và hoàn tiền thuộc thành phần Thanh toán.
- Quy tắc định tuyến thông báo thuộc thành phần Thông báo.

Nếu một thành phần phải gọi sang nơi khác để yêu cầu nơi đó quyết định quy tắc mà chính nó sở hữu, trách nhiệm có thể đang bị đặt sai chỗ.

### 3.2. Ví dụ: chuyển quy tắc kiểm tra tồn kho về Inventory

Giả sử ban đầu OrderService tự đọc số lượng tồn kho và cập nhật trực tiếp:

~~~ts
class OrderService {
  constructor(
    private readonly inventoryRepository: InventoryRepository,
    private readonly orderRepository: OrderRepository,
  ) {}

  async placeOrder(input: PlaceOrderInput): Promise<void> {
    const stock = await this.inventoryRepository.find(input.sku);

    if (!stock || stock.available < input.quantity) {
      throw new Error("Insufficient stock");
    }

    await this.inventoryRepository.updateAvailable(
      input.sku,
      stock.available - input.quantity,
    );

    await this.orderRepository.save(input);
  }
}
~~~

OrderService đang biết cấu trúc lưu trữ và quy tắc tồn kho. Một thành phần Inventory có thể lại cần gọi OrderService để kiểm tra đơn, tạo quan hệ phụ thuộc ngược.

Hãy chuyển quy tắc giữ hàng về thành phần Kho:

~~~ts
interface Inventory {
  reserve(input: {
    sku: string;
    quantity: number;
    orderId: string;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}

class InventoryService implements Inventory {
  constructor(
    private readonly inventoryRepository: InventoryRepository,
  ) {}

  async reserve(input: {
    sku: string;
    quantity: number;
    orderId: string;
    requestId: string;
  }): Promise<{ reservationId: string }> {
    const reservation = await this.inventoryRepository.transaction(async (tx) => {
      const stock = await tx.findForUpdate(input.sku);

      if (!stock || stock.available < input.quantity) {
        throw new Error("Insufficient stock");
      }

      const reservationId = createReservationId();

      await tx.reserveAtomically({
        sku: input.sku,
        quantity: input.quantity,
        orderId: input.orderId,
        reservationId,
        requestId: input.requestId,
      });

      return { reservationId };
    });

    return reservation;
  }
}
~~~

OrderService chỉ yêu cầu giữ hàng qua hợp đồng Inventory. Nó không tự đọc hoặc sửa bảng tồn kho:

~~~ts
class OrderService {
  constructor(
    private readonly inventory: Inventory,
    private readonly orderRepository: OrderRepository,
  ) {}

  async placeOrder(input: PlaceOrderInput): Promise<void> {
    const reservation = await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
      orderId: input.orderId,
      requestId: input.requestId,
    });

    await this.orderRepository.save({
      ...input,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

Trong ví dụ này, Inventory không cần gọi ngược OrderService để giữ hàng. Nó nhận orderId như dữ liệu tham chiếu và thực thi bất biến tồn kho của mình. Nếu Kho cần xác minh đơn tồn tại, cần đánh giá xem xác minh đó thuộc hợp đồng đầu vào của quy trình, một dịch vụ tra cứu độc lập hay một bước do coordinator chịu trách nhiệm. Không nên đưa toàn bộ OrderService vào Inventory chỉ để kiểm tra một điều kiện.

Lưu ý: ví dụ trên minh họa quyền sở hữu và hướng phụ thuộc. Nếu giữ hàng và lưu đơn phải nhất quán qua nhiều tài nguyên, cần thiết kế transaction hoặc saga phù hợp; hai lời gọi riêng không tự tạo thành một giao dịch nguyên tử.

### 3.3. Ví dụ: chuyển phép tính về nơi có đủ dữ liệu

Giả sử OrderService và ShippingService cùng cần tính trọng lượng kiện hàng. Ban đầu OrderService gọi ShippingService để tính, còn ShippingService gọi OrderService để lấy các dòng hàng. Hai thành phần phụ thuộc vòng.

Có thể chuyển phép tính về nơi sở hữu dữ liệu cần thiết:

- Nếu trọng lượng là thuộc tính của sản phẩm, Product/Catalog sở hữu giá trị trọng lượng chuẩn.
- Nếu trọng lượng kiện phụ thuộc vào cách đóng gói và vật liệu, Shipping sở hữu quy tắc đóng gói.
- Nếu phép tính chỉ là quy đổi đơn vị thuần túy, có thể đặt trong value object hoặc module dùng chung có hợp đồng nhỏ.

Không nên tạo một SharedUtils khổng lồ chỉ để tránh một cạnh phụ thuộc. Chuyển trách nhiệm cần dựa vào ngữ nghĩa và quyền sở hữu, không chỉ dựa vào nơi có thể đặt hàm.

### 3.4. Khi nào chuyển trách nhiệm là phù hợp?

Chuyển trách nhiệm thường phù hợp khi:

- Một thành phần đang truy cập dữ liệu nội bộ của thành phần khác.
- Quy tắc nghiệp vụ rõ ràng thuộc về một domain cụ thể.
- Một service chỉ gọi ngược để hỏi điều mà nơi sở hữu dữ liệu có thể tự quyết định.
- Một phép tính hoặc chuyển đổi đang nằm sai lớp.
- Việc đưa hành vi về đúng chủ sở hữu giúp hợp đồng nhỏ hơn và dễ hiểu hơn.

Không chuyển một quy tắc xuyên nhiều domain vào một domain chỉ vì muốn loại bỏ cạnh phụ thuộc. Nếu hành vi thật sự điều phối nhiều thành phần, hãy dùng một điểm phối hợp rõ ràng.

## 4. Cách thứ hai: tách điểm phối hợp thành use case hoặc coordinator

### 4.1. Khi hành vi thuộc về quy trình, không thuộc một domain đơn lẻ

Một quy trình có thể cần nhiều thành phần thực hiện các trách nhiệm riêng:

- Kiểm tra điều kiện đơn hàng.
- Giữ hàng.
- Ủy quyền thanh toán.
- Xác nhận đơn.
- Phát sự kiện sau khi hoàn tất.

Không một thành phần nào nên sở hữu tất cả quy tắc này. Nếu OrderService và InventoryService gọi ngược nhau để hoàn thành quy trình, có thể phần điều phối đang bị phân tán.

Hãy tạo một application use case hoặc process manager chịu trách nhiệm trình tự. Nó phụ thuộc vào các hợp đồng của những thành phần tham gia; các domain service không cần phụ thuộc lẫn nhau.

### 4.2. Trước khi tách: hai service điều phối lẫn nhau

~~~ts
class OrderService {
  constructor(private readonly inventory: InventoryService) {}

  async confirm(orderId: string): Promise<void> {
    await this.inventory.reserveForOrder(orderId);
    // Cập nhật trạng thái đơn.
  }
}

class InventoryService {
  constructor(private readonly orders: OrderService) {}

  async reserveForOrder(orderId: string): Promise<void> {
    const order = await this.orders.getPendingOrder(orderId);
    // Kiểm tra và giữ các dòng hàng.
  }
}
~~~

Hai service có constructor phụ thuộc lẫn nhau. Cả hai cùng biết chi tiết của nhau và không thể khởi tạo độc lập theo cách thông thường.

### 4.3. Sau khi tách: coordinator gọi các hợp đồng

Định nghĩa các hợp đồng nhỏ cho từng khả năng:

~~~ts
interface PendingOrderReader {
  getPendingOrder(orderId: string): Promise<PendingOrder>;
}

interface OrderConfirmation {
  confirm(input: {
    orderId: string;
    reservationId: string;
  }): Promise<void>;
}

interface InventoryReservation {
  reserve(input: {
    orderId: string;
    lines: Array<{ sku: string; quantity: number }>;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}
~~~

Các service thực hiện phần trách nhiệm của mình:

~~~ts
class OrderApplicationService
  implements PendingOrderReader, OrderConfirmation {
  async getPendingOrder(orderId: string): Promise<PendingOrder> {
    // Đọc đơn và kiểm tra nó đang chờ xử lý.
    return loadPendingOrder(orderId);
  }

  async confirm(input: {
    orderId: string;
    reservationId: string;
  }): Promise<void> {
    // Bảo vệ chuyển trạng thái đơn sang CONFIRMED.
    await saveConfirmedOrder(input);
  }
}

class InventoryApplicationService implements InventoryReservation {
  async reserve(input: {
    orderId: string;
    lines: Array<{ sku: string; quantity: number }>;
    requestId: string;
  }): Promise<{ reservationId: string }> {
    // Kiểm tra tồn kho và tạo reservation theo quy tắc của Kho.
    return reserveLinesAtomically(input);
  }
}
~~~

Điểm phối hợp gọi từng hợp đồng theo trình tự nghiệp vụ:

~~~ts
class ConfirmOrderWorkflow {
  constructor(
    private readonly orders: PendingOrderReader & OrderConfirmation,
    private readonly inventory: InventoryReservation,
  ) {}

  async execute(orderId: string, requestId: string): Promise<void> {
    const order = await this.orders.getPendingOrder(orderId);

    const reservation = await this.inventory.reserve({
      orderId,
      lines: order.lines,
      requestId,
    });

    await this.orders.confirm({
      orderId,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

Đồ thị phụ thuộc lúc này:

~~~mermaid
flowchart TD
    W[ConfirmOrderWorkflow] --> O[Order contracts]
    W --> I[Inventory contract]
    OA[Order implementation] -.-> O
    IA[Inventory implementation] -.-> I
~~~

Workflow hiểu thứ tự phối hợp. Order sở hữu trạng thái đơn. Inventory sở hữu reservation. Hai implementation không cần gọi ngược nhau.

Trong kiến trúc thực tế, các interface có thể được đặt trong application layer hoặc module sở hữu hợp đồng. Composition root kết nối implementation với các interface. Sơ đồ trên minh họa quan hệ hợp đồng và triển khai; cần ghi rõ chiều phụ thuộc mã nguồn nếu tổ chức package cụ thể khác nhau.

### 4.4. Phân biệt coordinator với service trung tâm

Coordinator không phải nơi chứa mọi quy tắc nghiệp vụ. Trách nhiệm của nó thường là:

- Xác định thứ tự các bước.
- Truyền dữ liệu cần thiết giữa các bước.
- Xử lý kết quả và chọn bước tiếp theo.
- Quản lý trạng thái của quy trình nếu quy trình kéo dài.
- Khởi tạo retry, thao tác bù hoặc chuyển xử lý thủ công theo chính sách.

Coordinator không nên:

- Đọc trực tiếp bảng nội bộ của từng domain.
- Tự thực hiện quy tắc giữ hàng hoặc thanh toán.
- Chứa logic định giá, tồn kho, trạng thái đơn và bảo mật của mọi domain.
- Trở thành nơi mọi module phải import để thực hiện cả thao tác cục bộ.

Nếu coordinator trở thành một lớp lớn mà mọi thay đổi nghiệp vụ đều phải chạm vào, có thể nó đã hấp thụ quá nhiều trách nhiệm. Hãy giữ phần quy tắc cục bộ tại domain sở hữu và chỉ để coordinator quản lý quy trình xuyên ranh giới.

## 5. Chọn giữa chuyển trách nhiệm và tách điểm phối hợp

Hai cách xử lý có thể kết hợp. Bảng sau giúp lựa chọn:

| Tình huống | Hướng xử lý phù hợp | Lý do |
|---|---|---|
| A gọi B để B kiểm tra bất biến thuộc dữ liệu của B | Giữ quy tắc tại B và cung cấp hợp đồng phù hợp | B có quyền sở hữu và thông tin cần thiết |
| A và B gọi nhau để thực hiện một quy trình nhiều bước | Tách use case/coordinator | Trình tự thuộc quy trình, không thuộc một domain đơn lẻ |
| Một hàm tiện ích dùng chung nhưng chứa kiến thức riêng của một domain | Chuyển về domain sở hữu | Tránh abstraction chung sai ngữ nghĩa |
| Nhiều domain cần một phép quy đổi thuần túy, ổn định | Tạo value object hoặc abstraction dùng chung nhỏ | Không tạo phụ thuộc vào domain cụ thể |
| Hai thành phần cùng sửa một dữ liệu nghiệp vụ | Xác định một chủ sở hữu và hợp đồng ghi | Tránh quyền ghi chồng lấn |
| Hai module chỉ phụ thuộc nhau qua kiểu dữ liệu chung | Tách hợp đồng hoặc mô hình dùng chung có chủ đích | Giảm import implementation lẫn nhau |

Câu hỏi quyết định là: **hành vi này thuộc về một chủ sở hữu hay là trình tự phối hợp nhiều chủ sở hữu?** Nếu thuộc một chủ sở hữu, chuyển trách nhiệm. Nếu là quy trình, tách điểm phối hợp.

## 6. Phá chu trình mã nguồn bằng abstraction và Dependency Inversion

### 6.1. Đặt abstraction tại phía cần sử dụng

Một nguyên nhân phổ biến của chu trình package là module cấp cao import implementation của module cấp thấp, trong khi module cấp thấp lại import kiểu hoặc service của module cấp cao.

Ví dụ:

~~~text
Order module -> Inventory implementation
Inventory module -> Order implementation
~~~

Có thể đưa hợp đồng mà Order cần vào application core hoặc module sở hữu use case:

~~~ts
export interface InventoryPort {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }>;
}
~~~

Adapter hạ tầng triển khai hợp đồng:

~~~ts
export class SqlInventoryAdapter implements InventoryPort {
  constructor(private readonly database: DatabaseClient) {}

  async reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }> {
    // Thực thi transaction giữ hàng.
    return this.database.reserveStock(input);
  }
}
~~~

Use case chỉ phụ thuộc vào InventoryPort:

~~~ts
export class PlaceOrder {
  constructor(private readonly inventory: InventoryPort) {}

  async execute(input: PlaceOrderInput): Promise<void> {
    await this.inventory.reserve({
      orderId: input.orderId,
      sku: input.sku,
      quantity: input.quantity,
    });
  }
}
~~~

Composition root tạo và nối các thành phần:

~~~ts
const inventory = new SqlInventoryAdapter(database);
const placeOrder = new PlaceOrder(inventory);
~~~

Về phụ thuộc mã nguồn, adapter biết abstraction để triển khai nó; use case biết abstraction; composition root biết cả hai để lắp ghép. Use case không cần import class SqlInventoryAdapter.

### 6.2. Không đặt interface vào module chỉ để né lỗi import

Vị trí của abstraction cần phản ánh ai định nghĩa nhu cầu. Nếu interface chứa các phương thức chỉ phục vụ một client, hãy cân nhắc đặt interface gần client đó. Nếu nhiều client thực sự chia sẻ một hợp đồng ổn định, có thể đặt nó ở một module hợp đồng có chủ sở hữu rõ ràng.

Không nên tạo một package Common hoặc Shared chỉ để chứa mọi interface. Package dùng chung quá lớn sẽ trở thành điểm phụ thuộc trung tâm và có thể tạo ra chu trình mới ở mức khái niệm.

### 6.3. Type-only import và service locator

Một số ngôn ngữ có thể loại bỏ type-only import khỏi mã chạy. Điều này có thể giải quyết một vòng tham chiếu runtime cụ thể, nhưng không nhất thiết loại bỏ sự phụ thuộc kiến trúc: module vẫn cần biết kiểu của module kia.

Service locator cũng có thể ẩn cạnh phụ thuộc khỏi constructor, nhưng thành phần vẫn phụ thuộc vào registry và tên dịch vụ. Nếu registry phân giải ngược trở lại thành phần ban đầu, chu trình vẫn tồn tại.

Hãy sửa quyền sở hữu và hợp đồng trước; dùng type-only import hoặc cơ chế container như chi tiết triển khai khi phù hợp.

## 7. Dùng sự kiện để tách quan hệ gọi ngược

### 7.1. Khi một thành phần chỉ cần thông báo kết quả

Một service có thể gọi ngược service khác chỉ để báo rằng một hành động đã xảy ra. Trong trường hợp đó, event có thể tách quan hệ gọi trực tiếp.

Ví dụ, sau khi xác nhận đơn, Order phát OrderConfirmed. Notification consumer nhận sự kiện và gửi thông báo. Order không cần phụ thuộc vào NotificationService.

~~~mermaid
flowchart LR
    O[Order] --> E[Event Publisher]
    E --> B[(Message Broker)]
    N[Notification Worker] --> B
~~~

Sơ đồ thể hiện các thành phần sử dụng hợp đồng broker; luồng dữ liệu message đi từ publisher qua broker đến consumer. Publisher không cần biết danh sách consumer cụ thể.

### 7.2. Event không phải cách thay mọi lời gọi

Event phù hợp khi bên nhận phản ứng với một sự kiện đã xảy ra và không cần kết quả đồng bộ ngay lập tức. Nếu bên gọi cần biết một quyết định để tiếp tục, một hợp đồng request/response có thể phù hợp hơn.

Cần tránh:

- Phát event chỉ để che giấu một lời gọi đồng bộ bắt buộc.
- Tạo chuỗi event vòng quanh mà không có trạng thái quy trình.
- Để nhiều consumer cùng ghi một dữ liệu mà không có chủ sở hữu.
- Không có idempotency, retry hoặc dead-letter handling.
- Không ghi correlation ID hoặc không có cách truy vết chuỗi sự kiện.

Event có thể giảm phụ thuộc trực tiếp, nhưng nếu producer và consumer cùng phụ thuộc vào schema và ngữ nghĩa message, đó vẫn là một hợp đồng cần quản lý.

### 7.3. Transactional outbox khi cần bảo đảm phát sự kiện

Nếu một thay đổi dữ liệu và việc phát event phải nhất quán, có thể dùng transactional outbox. Trong cùng transaction của database, thành phần lưu thay đổi nghiệp vụ và một bản ghi outbox. Một publisher riêng đọc outbox và gửi message, sau đó đánh dấu đã phát.

Cách này giảm nguy cơ dữ liệu đã commit nhưng event bị mất do process dừng giữa hai thao tác. Consumer vẫn cần xử lý message lặp một cách an toàn vì việc phát lại có thể xảy ra.

Không nên thêm broker và outbox chỉ để loại một chu trình đơn giản trong cùng module. Chọn event khi nhu cầu bất đồng bộ, tách vòng đời hoặc tích hợp thực sự phù hợp.

## 8. Xử lý chu trình trong quy trình phân tán

### 8.1. Chu trình điều phối và saga

Trong quy trình nhiều dịch vụ, một chu trình có thể xuất hiện khi service A phát event khiến B thực hiện hành động, B phát event khiến C thực hiện hành động, rồi C lại kích hoạt A. Một chuỗi phản ứng như vậy có thể hợp lệ nếu có điều kiện kết thúc rõ ràng, nhưng cũng có thể tạo vòng lặp không giới hạn.

Để kiểm soát:

- Xác định trạng thái quy trình và bước hiện tại.
- Ghi rõ event nào được phép kích hoạt chuyển trạng thái nào.
- Dùng processId hoặc correlationId để liên kết các bước.
- Bảo đảm consumer idempotent.
- Định nghĩa điều kiện dừng và xử lý message trùng.
- Có thao tác bù hoặc trạng thái xử lý thủ công khi bước không thể hoàn tất.

Saga thường mô tả một chuỗi hành động cục bộ cùng các hành động bù. Process manager có thể giữ trạng thái saga và quyết định bước tiếp theo. Các domain service vẫn sở hữu dữ liệu và quy tắc cục bộ.

### 8.2. Phân biệt vòng lặp hợp lệ và chu trình phụ thuộc

Một quy trình có thể lặp theo nghiệp vụ, ví dụ người dùng bổ sung thông tin rồi gửi lại. Điều đó không đồng nghĩa đồ thị phụ thuộc giữa module có chu trình.

Ngược lại, đồ thị module có chu trình dù luồng chạy bình thường không bao giờ đi theo vòng lặp. Cần phân biệt:

- **Chu trình phụ thuộc:** quan hệ kiến trúc giữa các thành phần tạo thành vòng.
- **Vòng lặp điều khiển:** luồng thực thi quay lại bước trước.
- **Retry:** một thao tác được thực hiện lại theo chính sách.
- **Event feedback loop:** consumer phát sự kiện kích hoạt lại chính nó hoặc producer.

Mỗi trường hợp có cách kiểm soát khác nhau. Không nên xóa một vòng lặp nghiệp vụ hợp lệ chỉ vì muốn đồ thị luồng thẳng; cũng không nên giữ một chu trình phụ thuộc hai chiều chỉ vì hệ thống hiện chạy được.

## 9. Kiểm thử sau khi phá chu trình

### 9.1. Kiểm thử riêng từng thành phần

Sau khi chuyển trách nhiệm, kiểm thử thành phần sở hữu quy tắc với các trường hợp thành công và thất bại. Ví dụ:

- Inventory từ chối giữ hàng khi số lượng không đủ.
- Inventory xử lý request lặp theo idempotency contract.
- Order không xác nhận khi reservation chưa thành công.
- Notification consumer xử lý một OrderConfirmed hợp lệ.

Mỗi unit test nên tập trung vào hành vi của thành phần, dùng fake cho các hợp đồng bên ngoài khi phù hợp.

### 9.2. Contract test tại ranh giới

Contract test xác nhận implementation đáp ứng hợp đồng mà bên sử dụng kỳ vọng:

- Adapter tồn kho trả reservation ID và lỗi theo quy ước.
- Repository đơn hàng bảo vệ các chuyển trạng thái hợp lệ.
- Consumer xử lý đúng schema và phiên bản event.
- Adapter của nhiều nhà cung cấp đáp ứng cùng interface nếu chúng được thay thế cho nhau.

Contract test giúp xác nhận việc phá chu trình không làm thay đổi ngữ nghĩa cộng tác.

### 9.3. Integration test cho điểm phối hợp

Một coordinator mới cần được kiểm thử với thứ tự và nhánh nghiệp vụ quan trọng:

- Giữ hàng thất bại thì không gọi bước xác nhận đơn.
- Giữ hàng thành công rồi xác nhận đơn thành công thì quy trình hoàn tất.
- Bước sau thất bại thì thao tác bù được khởi tạo theo chính sách.
- Timeout không rõ kết quả được tra cứu trước khi retry.
- Quy trình có thể tiếp tục sau khi process manager khởi động lại nếu đây là quy trình dài hạn.

### 9.4. Kiểm tra đồ thị phụ thuộc sau refactor

Sau khi sửa, hãy dựng lại đồ thị và xác nhận:

- Không còn cạnh ngược tạo thành chu trình trong phạm vi cần phá.
- Các module nghiệp vụ không import implementation hạ tầng không cần thiết.
- Interface nằm ở nơi có chủ sở hữu rõ ràng.
- Composition root là nơi lắp ghép các implementation.
- Không có service locator hoặc callback mới che giấu một chu trình tương đương.

Một đồ thị không chu trình không tự chứng minh thiết kế tốt. Cần kiểm tra thêm trách nhiệm, ngữ nghĩa và khả năng hiểu luồng.

## 10. Quy trình refactor có kiểm soát

Có thể dùng trình tự sau khi gặp một chu trình phụ thuộc:

1. **Khoanh vùng chu trình:** liệt kê các thành phần và cạnh tạo thành vòng; ghi rõ loại phụ thuộc.
2. **Xác minh lý do của từng cạnh:** tìm lời gọi, import, dữ liệu, event hoặc cấu hình tạo ra quan hệ.
3. **Xác định chủ sở hữu:** xác định thành phần nào sở hữu dữ liệu và bất biến liên quan.
4. **Phân loại hành vi:** quyết định hành vi thuộc một domain hay là phối hợp nhiều bước.
5. **Chọn cách phá vòng:** chuyển trách nhiệm, định nghĩa port/abstraction, tách coordinator hoặc dùng event khi phù hợp.
6. **Thiết kế hợp đồng tối thiểu:** chỉ truyền dữ liệu cần thiết, tránh lộ model nội bộ.
7. **Chuyển từng cạnh:** cập nhật implementation và client theo từng bước nhỏ.
8. **Kiểm thử:** chạy unit, contract và integration test cho các ranh giới bị ảnh hưởng.
9. **Kiểm tra đồ thị:** xác nhận chu trình đã được loại bỏ và không tạo một chu trình mới.
10. **Cập nhật tài liệu:** mô tả trách nhiệm mới, luồng phối hợp và cách xử lý lỗi.

Khi refactor hệ thống đang chạy, có thể duy trì adapter tương thích tạm thời để chuyển client theo từng đợt. Tuy nhiên, adapter chuyển tiếp cần có kế hoạch loại bỏ; nếu giữ lâu dài, nó có thể trở thành một điểm phụ thuộc vòng mới.

## 11. Những cách phá chu trình dễ gây tác dụng ngược

### 11.1. Tạo một God Coordinator

Đưa mọi hành vi vào một coordinator lớn có thể loại bỏ cạnh phụ thuộc trực tiếp nhưng tập trung tất cả quy tắc vào một lớp. Kết quả là một thành phần khó thay đổi, khó kiểm thử và trở thành điểm nghẽn.

Giữ coordinator ở mức quy trình. Chuyển quy tắc cục bộ về domain sở hữu.

### 11.2. Tạo Shared hoặc Common module không có chủ sở hữu

Đưa các interface, model và helper vào một module chung có thể giảm import giữa hai module ban đầu. Nhưng nếu module chung chứa khái niệm của nhiều domain, mọi module sẽ phụ thuộc vào nó và thay đổi ở đó lan rộng.

Chỉ dùng module chung cho khái niệm thực sự dùng chung, ổn định và có ngữ nghĩa độc lập. Hợp đồng riêng cho một client nên ở gần client hoặc module sở hữu nhu cầu đó.

### 11.3. Dùng event để che giấu một lời gọi bắt buộc

Nếu A phát event và chờ B phản hồi để tiếp tục, nhưng không có trạng thái hoặc quy trình theo dõi, luồng có thể khó điều tra hơn lời gọi trực tiếp. Hãy dùng event khi bất đồng bộ có ý nghĩa và có cơ chế theo dõi, retry, idempotency.

### 11.4. Dùng lazy injection hoặc service locator để trì hoãn lỗi

Cơ chế trì hoãn khởi tạo có thể giải quyết một giới hạn kỹ thuật cụ thể, nhưng không thay đổi quyền sở hữu và quan hệ phụ thuộc. Nếu A vẫn cần B và B vẫn cần A, chu trình kiến trúc chưa được phá.

### 11.5. Tách interface nhưng không chuyển trách nhiệm

Tạo hai interface nhỏ mà implementation vẫn gọi ngược nhau có thể chỉ làm chu trình khó nhìn thấy hơn. Hãy xem cả đồ thị mã nguồn lẫn luồng thực thi và quyền sở hữu dữ liệu.

## 12. Checklist đánh giá sau khi phá chu trình

- [ ] Chu trình ban đầu đã được mô tả với hướng phụ thuộc rõ ràng chưa?
- [ ] Đã phân biệt chu trình mã nguồn, khởi tạo, runtime, dữ liệu và quy trình chưa?
- [ ] Mỗi quy tắc nghiệp vụ được đặt tại thành phần sở hữu dữ liệu và bất biến chưa?
- [ ] Các hành vi phối hợp nhiều domain có điểm điều phối rõ ràng chưa?
- [ ] Coordinator có chỉ điều phối mà không hấp thụ quy tắc cục bộ không?
- [ ] Các thành phần phụ thuộc vào hợp đồng ổn định thay vì implementation cụ thể không?
- [ ] Composition root lắp ghép implementation mà không tạo tham chiếu ngược không?
- [ ] Event có ngữ nghĩa rõ, điều kiện kết thúc, idempotency và cơ chế retry không?
- [ ] Trạng thái dài hạn và thao tác bù được lưu bền vững khi quy trình cần không?
- [ ] Unit test, contract test và integration test bao phủ các ranh giới thay đổi chưa?
- [ ] Đồ thị sau refactor không còn chu trình ngoài ý muốn không?
- [ ] Tài liệu và sơ đồ có giải thích được luồng nghiệp vụ mới không?

**Kết luận:** Phá chu trình phụ thuộc cần bắt đầu từ nguyên nhân và quyền sở hữu. Nếu một quy tắc thuộc về một thành phần, hãy chuyển trách nhiệm về đúng nơi đó. Nếu nhiều thành phần cần phối hợp một quy trình, hãy tách use case hoặc coordinator để điều khiển các bước qua hợp đồng rõ ràng. Dependency Inversion, dependency injection và event có thể hỗ trợ tổ chức lại hướng phụ thuộc, nhưng không thay thế việc xác định trách nhiệm. Khi đồ thị phụ thuộc không còn vòng ngoài ý muốn và luồng nghiệp vụ vẫn có thể giải thích, kiểm thử và phục hồi, hệ thống sẽ dễ thay đổi và bảo trì hơn.

