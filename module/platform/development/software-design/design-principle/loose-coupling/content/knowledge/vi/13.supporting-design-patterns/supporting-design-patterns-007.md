# Mediator để tập trung phối hợp và giảm quan hệ trực tiếp

Khi nhiều thành phần cần phối hợp để hoàn thành một quy trình, cách đơn giản ban đầu thường là để chúng gọi trực tiếp lẫn nhau. Một màn hình có thể gọi bộ xác thực, bộ lưu dữ liệu và dịch vụ thông báo; dịch vụ đặt hàng có thể gọi kho hàng, thanh toán, vận chuyển và gửi email. Khi số quan hệ tăng lên, mỗi thành phần phải biết nhiều chi tiết hơn về các thành phần còn lại. Một thay đổi trong trình tự xử lý hoặc cách một thành phần phản hồi có thể buộc nhiều nơi cùng sửa.

**Mediator** là mẫu thiết kế đưa một đối tượng trung gian vào để điều phối giao tiếp giữa các thành phần cộng tác. Mỗi thành phần gửi yêu cầu hoặc thông báo đến Mediator; Mediator quyết định thành phần nào cần được gọi tiếp và theo trình tự nào. Các thành phần không cần giữ tham chiếu trực tiếp đến tất cả thành phần còn lại.

Mediator giúp giảm quan hệ trực tiếp, tập trung quy trình phối hợp ở một nơi và làm rõ trách nhiệm giao tiếp. Tuy nhiên, nếu Mediator ôm quá nhiều quy tắc hoặc biết mọi chi tiết nội bộ, nó có thể trở thành một đối tượng điều phối khổng lồ. Vì vậy, cần xác định rõ phạm vi của quy trình, hợp đồng giữa các bên và những quyết định nào thực sự thuộc Mediator.

## 1. Vấn đề của giao tiếp trực tiếp giữa nhiều thành phần

Giả sử một màn hình đặt hàng cần phối hợp các thành phần sau:

- Bộ kiểm tra dữ liệu đầu vào.
- Dịch vụ tính giá.
- Dịch vụ tồn kho.
- Dịch vụ thanh toán.
- Thành phần hiển thị kết quả và thông báo.

Nếu mỗi thành phần gọi trực tiếp các thành phần khác, luồng phụ thuộc có thể trở nên đan chéo:

~~~text
CheckoutView ----> Validator
     |                 |
     |                 +----> CustomerService
     |
     +-------------> PricingService
     |                    |
     |                    +----> PromotionService
     |
     +-------------> InventoryService
     |
     +-------------> PaymentService
     |
     +-------------> NotificationService
~~~

Khi CheckoutView phải biết trình tự gọi, định dạng lỗi và điều kiện chuyển bước, nó đang gánh cả trách nhiệm điều phối. Nếu PricingService cũng tự gọi PromotionService và InventoryService lại gọi OrderService, luồng xử lý càng khó lần theo.

Những vấn đề thường xuất hiện:

- **Coupling nhiều chiều:** mỗi thành phần phải biết interface, dữ liệu hoặc trạng thái của nhiều thành phần khác.
- **Thay đổi lan rộng:** đổi trình tự hoặc hợp đồng giao tiếp buộc nhiều consumer sửa theo.
- **Logic điều phối bị phân tán:** cùng một quy trình có thể được thực hiện hơi khác ở nhiều nơi.
- **Khó kiểm thử:** kiểm thử một thành phần phải dựng nhiều collaborator và trạng thái liên quan.
- **Khó tái sử dụng:** một thành phần khó dùng trong quy trình khác vì nó đã tự gọi các dịch vụ cụ thể.
- **Khó quan sát lỗi:** khi một bước thất bại, trách nhiệm xử lý và nơi ghi nhận trạng thái không rõ ràng.

Mediator đưa logic phối hợp vào một đối tượng có phạm vi rõ. Các thành phần cộng tác chỉ cần biết Mediator hoặc hợp đồng giao tiếp mà Mediator cung cấp.

## 2. Mediator là gì?

Mediator là một đối tượng trung gian đóng vai trò điều phối tương tác giữa các thành phần. Thay vì các thành phần gọi trực tiếp nhau, chúng gửi yêu cầu hoặc sự kiện cho Mediator. Mediator hiểu quy trình phối hợp và chuyển tiếp thông tin đến bên cần xử lý.

Một cấu trúc khái quát:

~~~text
          +------------------+
          |     Mediator     |
          | Quyết định luồng |
          +------------------+
             ^     ^     ^
             |     |     |
          gửi yêu cầu/thông báo
             |     |     |
        +----+     |     +----+
        |          |          |
   Component A  Component B  Component C
~~~

Các vai trò:

- **Colleague/participant:** thành phần tham gia quy trình. Nó thực hiện trách nhiệm chuyên biệt và gửi thông tin đến Mediator khi cần phối hợp.
- **Mediator:** nhận yêu cầu hoặc sự kiện, áp dụng quy tắc điều phối và gọi các participant phù hợp.
- **Hợp đồng giao tiếp:** mô tả các lệnh, sự kiện, kết quả hoặc lỗi mà Mediator và participant trao đổi.

Mediator không nhất thiết phải là một lớp có tên Mediator. Nó có thể là application service, workflow coordinator, controller có phạm vi nhỏ hoặc một đối tượng điều phối sự kiện. Điều quan trọng là trách nhiệm điều phối được tập trung và các participant không cần phụ thuộc trực tiếp vào nhau.

## 3. Ví dụ: các thành phần UI phối hợp qua Mediator

Một ví dụ trực quan là hộp thoại đặt vé gồm các thành phần chọn ngày, chọn chỗ và hiển thị tổng tiền. Khi ngày thay đổi, danh sách chỗ cần tải lại; khi chỗ thay đổi, tổng tiền cần tính lại; khi dữ liệu không hợp lệ, nút xác nhận cần bị vô hiệu hóa.

Nếu các thành phần UI gọi trực tiếp nhau, DatePicker phải biết SeatSelector, SeatSelector phải biết PriceSummary và BookingButton có thể phải biết cả ba. Mediator tập trung luồng cập nhật:

~~~ts
type BookingEvent =
  | { type: "date-changed"; date: string }
  | { type: "seat-selected"; seatId: string }
  | { type: "availability-loaded"; seatIds: string[] }
  | { type: "price-calculated"; totalMinor: number };

interface BookingMediator {
  notify(event: BookingEvent): void;
}

class DatePicker {
  constructor(private readonly mediator: BookingMediator) {}

  select(date: string): void {
    this.mediator.notify({ type: "date-changed", date });
  }
}

class SeatSelector {
  constructor(private readonly mediator: BookingMediator) {}

  select(seatId: string): void {
    this.mediator.notify({ type: "seat-selected", seatId });
  }
}
~~~

Mediator điều phối các participant:

~~~ts
class BookingDialogMediator implements BookingMediator {
  constructor(
    private readonly seats: SeatSelectorView,
    private readonly price: PriceSummaryView,
    private readonly bookingButton: BookingButtonView,
    private readonly availability: AvailabilityService,
    private readonly pricing: PricingService
  ) {}

  notify(event: BookingEvent): void {
    switch (event.type) {
      case "date-changed":
        this.seats.clearSelection();
        this.bookingButton.disable();
        void this.loadAvailability(event.date);
        return;

      case "seat-selected":
        void this.updatePrice(event.seatId);
        return;

      case "availability-loaded":
        this.seats.showAvailable(event.seatIds);
        return;

      case "price-calculated":
        this.price.show(event.totalMinor);
        this.bookingButton.enable();
        return;
    }
  }

  private async loadAvailability(date: string): Promise<void> {
    const seatIds = await this.availability.getAvailableSeats(date);
    this.notify({ type: "availability-loaded", seatIds });
  }

  private async updatePrice(seatId: string): Promise<void> {
    const totalMinor = await this.pricing.quoteSeat(seatId);
    this.notify({ type: "price-calculated", totalMinor });
  }
}
~~~

Ví dụ trên minh họa ý tưởng, chưa mô tả đầy đủ xử lý lỗi và request cũ hoàn tất sau request mới. Trong ứng dụng thật, Mediator cần xử lý trạng thái loading, lỗi, hủy request hoặc kiểm tra mã phiên để tránh kết quả cũ ghi đè lựa chọn mới.

Điểm quan trọng: DatePicker chỉ phát sự kiện ngày được chọn. Nó không cần biết SeatSelector hay PriceSummary tồn tại. Mediator quyết định các bước tiếp theo.

## 4. Ví dụ nghiệp vụ: điều phối quy trình đặt hàng

Mediator cũng hữu ích trong application layer khi một use case cần phối hợp nhiều năng lực nhưng không muốn các service gọi chéo lẫn nhau.

Giả sử đặt hàng gồm các bước:

1. Kiểm tra dữ liệu đơn.
2. Tính giá và áp dụng khuyến mãi.
3. Yêu cầu Inventory giữ hàng.
4. Yêu cầu Payment thu tiền.
5. Lưu kết quả và phát thông báo.

Có thể định nghĩa các hợp đồng mà Mediator cần:

~~~ts
type PlaceOrderCommand = Readonly<{
  orderId: string;
  customerId: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
}>;

type Quote = Readonly<{
  totalMinor: number;
  currency: string;
}>;

type ReservationResult =
  | Readonly<{ accepted: true; reservationId: string }>
  | Readonly<{ accepted: false; reason: string }>;

type PaymentResult =
  | Readonly<{ status: "accepted"; transactionId: string }>
  | Readonly<{ status: "declined"; reason: string }>
  | Readonly<{ status: "pending"; referenceId: string }>;

interface OrderValidator {
  validate(command: PlaceOrderCommand): Promise<void>;
}

interface Pricing {
  quote(command: PlaceOrderCommand): Promise<Quote>;
}

interface Inventory {
  reserve(command: PlaceOrderCommand): Promise<ReservationResult>;
  release(reservationId: string): Promise<void>;
}

interface Payments {
  charge(
    orderId: string,
    quote: Quote,
    idempotencyKey: string
  ): Promise<PaymentResult>;
}

interface Orders {
  confirm(
    orderId: string,
    reservationId: string,
    transactionId: string
  ): Promise<void>;
  markPaymentPending(orderId: string, referenceId: string): Promise<void>;
  reject(orderId: string, reason: string): Promise<void>;
}

interface OrderNotifications {
  orderConfirmed(orderId: string): Promise<void>;
}
~~~

Mediator giữ trình tự phối hợp:

~~~ts
class PlaceOrderMediator {
  constructor(
    private readonly validator: OrderValidator,
    private readonly pricing: Pricing,
    private readonly inventory: Inventory,
    private readonly payments: Payments,
    private readonly orders: Orders,
    private readonly notifications: OrderNotifications
  ) {}

  async handle(command: PlaceOrderCommand): Promise<void> {
    await this.validator.validate(command);

    const quote = await this.pricing.quote(command);
    const reservation = await this.inventory.reserve(command);

    if (!reservation.accepted) {
      await this.orders.reject(command.orderId, reservation.reason);
      return;
    }

    const payment = await this.payments.charge(
      command.orderId,
      quote,
      command.orderId
    );

    if (payment.status === "declined") {
      await this.inventory.release(reservation.reservationId);
      await this.orders.reject(command.orderId, payment.reason);
      return;
    }

    if (payment.status === "pending") {
      await this.orders.markPaymentPending(
        command.orderId,
        payment.referenceId
      );
      return;
    }

    await this.orders.confirm(
      command.orderId,
      reservation.reservationId,
      payment.transactionId
    );

    await this.notifications.orderConfirmed(command.orderId);
  }
}
~~~

Trong ví dụ, Mediator biết quy trình đặt hàng cần các bước nào và cách phản ứng với từng kết quả. Inventory không cần gọi Payment; Payment không cần gọi Orders; Notification không cần biết cách tính giá. Mỗi thành phần thực hiện một năng lực và công bố kết quả qua hợp đồng riêng.

Đây là cách tập trung **điều phối**. Các quy tắc nội bộ như kiểm tra số lượng khả dụng, quyết định giao dịch có được chấp nhận hay không và bất biến của đơn vẫn thuộc về owner tương ứng. Mediator không nên tự tính lại tồn kho hoặc tự sửa trạng thái nội bộ của Payment.

Ví dụ trên là minh họa luồng đơn giản. Trong hệ thống phân tán, việc thu tiền có thể thành công nhưng phản hồi bị timeout; việc lưu xác nhận hoặc giải phóng giữ chỗ cũng có thể thất bại. Quy trình thật cần idempotency, trạng thái trung gian, đối soát và cơ chế bù phù hợp. Không nên coi một chuỗi lời gọi bất đồng bộ là một transaction nguyên tử xuyên nhiều dịch vụ.

## 5. Mediator giảm coupling bằng cách nào?

Giả sử có n thành phần cùng tham gia một quy trình. Nếu mỗi thành phần có thể gọi nhiều thành phần còn lại, số quan hệ trực tiếp có thể tăng nhanh khi số participant tăng. Mediator tạo một điểm giao tiếp chung: mỗi participant biết Mediator hoặc port của Mediator, còn Mediator biết những participant mà quy trình cần.

| Trước khi dùng Mediator | Sau khi dùng Mediator |
|---|---|
| Participant gọi trực tiếp nhiều participant khác | Participant gửi yêu cầu hoặc sự kiện đến Mediator |
| Mỗi bên phải biết API của bên kia | Mediator chịu trách nhiệm ánh xạ và điều phối |
| Logic thứ tự xử lý phân tán | Quy trình được tập trung ở một nơi |
| Thay đổi luồng có thể sửa nhiều thành phần | Thay đổi điều phối thường tập trung trong Mediator |
| Khó kiểm thử một luồng độc lập | Có thể kiểm thử Mediator với participant giả |

Mediator không làm số dependency biến mất hoàn toàn. Nó thay các quan hệ trực tiếp giữa participant bằng quan hệ với Mediator. Tổng số quan hệ có thể giảm và có một điểm kiểm soát rõ hơn, nhưng Mediator trở thành thành phần cần được thiết kế và quản lý cẩn thận.

Nếu mọi thay đổi của mọi participant đều buộc Mediator sửa, hợp đồng Mediator có thể quá rộng hoặc đang biết quá nhiều chi tiết. Hãy giữ thông điệp tập trung vào ý định nghiệp vụ và để participant sở hữu logic riêng.

## 6. Mediator khác Observer và Event Bus như thế nào?

Mediator, Observer và Event Bus đều có thể giảm giao tiếp trực tiếp, nhưng chúng giải quyết những vấn đề khác nhau.

**Observer** mô tả quan hệ một đối tượng phát thông báo khi trạng thái hoặc sự kiện xảy ra; các subscriber đăng ký nhận thông báo. Publisher thường không cần biết subscriber cụ thể.

**Event Bus** cung cấp cơ chế phân phối sự kiện đến một hoặc nhiều handler. Nó có thể là hạ tầng cho Observer hoặc kiến trúc event-driven.

**Mediator** tập trung quy tắc phối hợp: khi nhận một yêu cầu hoặc sự kiện, nó quyết định bước nào tiếp theo, participant nào cần được gọi và cách kết hợp kết quả.

| Tiêu chí | Mediator | Observer | Event Bus |
|---|---|---|---|
| Mục tiêu chính | Điều phối tương tác và quy trình | Thông báo thay đổi cho subscriber | Phân phối message/event |
| Ai quyết định bước tiếp theo? | Mediator | Thường do subscriber tự xử lý | Handler hoặc thành phần tiêu thụ |
| Quan hệ giữa các bên | Participant gửi đến Mediator | Publisher phát cho subscriber | Producer gửi lên bus |
| Kiểu giao tiếp | Có thể đồng bộ hoặc bất đồng bộ | Thường theo cơ chế notification | Thường bất đồng bộ, nhưng tùy triển khai |
| Phù hợp | Quy trình có trình tự và nhánh xử lý | Một sự kiện cần nhiều bên quan sát | Phân phối sự kiện giữa module hoặc dịch vụ |

Một Mediator có thể sử dụng Event Bus để nhận và phát sự kiện. Nhưng nếu nó chỉ chuyển tiếp mọi event mà không chứa quy tắc điều phối, nó gần với event dispatcher hơn là một Mediator có ý nghĩa nghiệp vụ.

Ngược lại, không nên đưa toàn bộ hệ thống vào một Mediator chỉ vì muốn thay thế Event Bus. Hãy chọn cơ chế dựa trên nhu cầu: điều phối quy trình, thông báo thay đổi hay phân phối thông điệp.

## 7. Mediator khác Facade và Application Service ra sao?

Một số mẫu thiết kế có vẻ tương tự vì đều tạo một điểm truy cập hoặc phối hợp.

- **Facade** cung cấp một giao diện đơn giản cho một subsystem phức tạp. Nó thường giúp consumer gọi một nhóm chức năng qua một điểm vào, nhưng không nhất thiết quản lý giao tiếp qua lại giữa các thành phần.
- **Mediator** quản lý tương tác giữa các participant, giúp chúng không phải gọi trực tiếp nhau.
- **Application Service** điều phối một use case ở tầng ứng dụng. Nó có thể được thiết kế theo vai trò Mediator nếu nó tập trung giao tiếp giữa các collaborator.
- **Workflow/Saga coordinator** quản lý một quy trình nhiều bước, đặc biệt khi có trạng thái lâu dài và hành động bù. Đây là hình thức điều phối chuyên biệt hơn cho quy trình phân tán.

Không cần tranh luận tên lớp để quyết định mẫu nào đang được dùng. Hãy nhìn trách nhiệm thực tế: đối tượng chỉ cung cấp API đơn giản, điều phối tương tác, hay quản lý tiến trình nghiệp vụ có trạng thái?

Một application service nhỏ có thể là Mediator phù hợp. Nhưng một lớp có hàng chục phương thức, hàng loạt nhánh nghiệp vụ không liên quan và hiểu chi tiết nội bộ của mọi module thường đã vượt khỏi phạm vi điều phối lành mạnh.

## 8. Thiết kế hợp đồng giao tiếp cho Mediator

Participant cần một cách gửi thông tin đến Mediator. Hợp đồng có thể là:

- Interface với các phương thức cụ thể.
- Một phương thức notify nhận các event có kiểu.
- Một phương thức handle nhận command.
- Một message contract được gửi qua hàng đợi.
- Callback hoặc function được cung cấp cho participant.

Ví dụ command có kiểu phân biệt:

~~~ts
type BookingCommand =
  | Readonly<{ type: "select-date"; date: string }>
  | Readonly<{ type: "select-seat"; seatId: string }>
  | Readonly<{ type: "confirm-booking" }>;

interface BookingMediator {
  handle(command: BookingCommand): Promise<void>;
}
~~~

Cách dùng command giúp thể hiện ý định của participant. Mediator có thể kiểm tra trạng thái quy trình trước khi chuyển tiếp. Nếu command chỉ mang dữ liệu cần thiết, participant không phải truyền object nội bộ của mình cho các bên khác.

Hợp đồng cần làm rõ:

- Ai được gửi command nào?
- Command là yêu cầu hay thông báo một việc đã xảy ra?
- Mediator trả kết quả trực tiếp hay chỉ xác nhận đã tiếp nhận?
- Lỗi được trả về, ném ra hay phát thành sự kiện?
- Có thể gửi lặp command không?
- Các command có thứ tự bắt buộc không?
- Có trạng thái nào khiến command bị từ chối?
- Dữ liệu có nhạy cảm hoặc cần phân quyền không?

Đừng dùng một object message tùy ý chứa nhiều trường không liên quan. Hợp đồng quá rộng làm participant và Mediator cùng phụ thuộc vào một cấu trúc khó quản lý.

## 9. Giữ Mediator tập trung vào điều phối

Một Mediator có trách nhiệm hợp lý thường làm các việc:

1. Nhận command hoặc event từ participant.
2. Kiểm tra trạng thái và điều kiện của quy trình ở phạm vi điều phối.
3. Gọi các collaborator qua hợp đồng công khai.
4. Chuyển kết quả của bước trước sang bước tiếp theo.
5. Quyết định nhánh xử lý khi một bước thành công, từ chối hoặc thất bại.
6. Ghi nhận trạng thái tiến trình nếu quy trình cần theo dõi lâu dài.
7. Trả kết quả hoặc phát thông báo theo hợp đồng.

Mediator không nên:

- Truy cập trực tiếp bảng dữ liệu nội bộ của participant để tự sửa trạng thái.
- Sao chép toàn bộ quy tắc nghiệp vụ mà owner đã sở hữu.
- Phơi bày chi tiết SDK, schema database hoặc cấu trúc private của các collaborator.
- Biến thành một registry tổng quát để mọi thành phần tìm mọi dịch vụ.
- Gộp các quy trình không liên quan chỉ vì chúng dùng chung vài collaborator.
- Trở thành nơi chứa mọi điều kiện và chính sách của hệ thống.

Ví dụ, Mediator có thể quyết định rằng nếu Inventory từ chối thì quy trình đặt hàng kết thúc với trạng thái phù hợp. Nhưng Inventory phải tự quyết định số lượng khả dụng và lý do giữ hàng bị từ chối. Mediator điều phối kết quả, không thay thế owner.

## 10. Tránh Mediator trở thành God Object

Một rủi ro phổ biến là mọi thành phần đều gửi mọi yêu cầu qua một Mediator duy nhất. Ban đầu, điều đó làm giảm tham chiếu trực tiếp. Theo thời gian, Mediator có thể chứa logic của đơn hàng, khách hàng, thanh toán, vận chuyển, báo cáo và thông báo.

Dấu hiệu Mediator đang quá lớn:

- Có nhiều nhánh switch hoặc if không liên quan đến cùng một quy trình.
- Constructor nhận quá nhiều collaborator từ nhiều miền nghiệp vụ.
- Thay đổi ở một quy trình thường làm ảnh hưởng kiểm thử của quy trình khác.
- Mediator tự truy cập repository của nhiều module và tự sửa trạng thái của chúng.
- Participant không còn có trách nhiệm rõ vì Mediator làm thay phần lớn công việc.
- Tên và hợp đồng trở nên chung chung như SystemMediator hoặc GlobalCoordinator.
- Không thể mô tả ngắn gọn một trách nhiệm duy nhất của Mediator.

Cách xử lý:

- Chia Mediator theo use case hoặc quy trình nghiệp vụ.
- Tạo application service riêng cho từng luồng có vòng đời và mục tiêu khác nhau.
- Giữ logic bảo vệ bất biến trong participant hoặc owner.
- Tách các chính sách có thể kiểm thử độc lập thành collaborator.
- Dùng command và result cụ thể thay vì message tổng quát.
- Chỉ đưa vào constructor những dependency thực sự cần cho quy trình đó.

Không nên chia Mediator thành nhiều lớp nhỏ chỉ để giảm số dòng. Ranh giới nên phản ánh một quy trình hoặc quyết định có ý nghĩa, để người đọc vẫn theo dõi được luồng xử lý.

## 11. Xử lý lỗi và trạng thái trong Mediator

Khi Mediator điều phối nhiều bước, lỗi của một participant ảnh hưởng đến quy trình. Cần phân biệt các loại kết quả:

- **Từ chối nghiệp vụ:** yêu cầu không thỏa điều kiện, chẳng hạn không đủ hàng.
- **Lỗi tạm thời:** dịch vụ không sẵn sàng hoặc timeout, có thể thử lại theo chính sách.
- **Kết quả chưa xác định:** request có thể đã được xử lý nhưng phản hồi bị mất.
- **Lỗi không thể phục hồi:** dữ liệu hoặc cấu hình không hợp lệ, cần dừng hoặc chuyển xử lý thủ công.

Mediator cần quyết định bước tiếp theo dựa trên hợp đồng của participant. Nó không nên coi mọi lỗi là cùng một dạng hoặc tự động retry mọi thao tác.

Với quy trình ngắn trong một tiến trình, Mediator có thể trả lỗi cho caller và để transaction ở tầng phù hợp xử lý rollback. Với quy trình nhiều dịch vụ, cần quản lý trạng thái trung gian và có thể dùng Saga hoặc workflow engine.

Ví dụ luồng đặt hàng có thể có trạng thái:

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_PENDING
   |             |
   v             v
CONFIRMED     PAYMENT_REJECTED
                  |
                  v
             RELEASE_PENDING
                  |
                  v
               REJECTED
~~~

Nếu thanh toán bị từ chối, Mediator yêu cầu Inventory giải phóng reservation. Nếu giải phóng thất bại, trạng thái cần thể hiện công việc bù còn dang dở để có thể retry hoặc đối soát. Không nên đánh dấu quy trình hoàn tất chỉ vì đã gửi yêu cầu bù.

## 12. Mediator đồng bộ và bất đồng bộ

Mediator có thể điều phối lời gọi đồng bộ hoặc bất đồng bộ.

**Đồng bộ** phù hợp khi participant phản hồi nhanh, caller cần kết quả ngay và luồng xử lý có phạm vi ngắn. Ví dụ một dialog UI cập nhật các view trong cùng tiến trình.

**Bất đồng bộ** phù hợp khi có I/O, xử lý lâu, nhiều dịch vụ hoặc không cần giữ request mở đến khi mọi bước hoàn tất. Mediator có thể phát command, lưu trạng thái tiến trình và nhận kết quả qua event.

Khi dùng bất đồng bộ, cần quy định:

- Mã tương quan để nối các bước của cùng một quy trình.
- Idempotency để xử lý message giao lại.
- Timeout và thời hạn của một bước.
- Thứ tự sự kiện và cách xử lý sự kiện đến trễ.
- Retry có giới hạn và dead-letter hoặc cơ chế xử lý lỗi.
- Cách khôi phục quy trình sau khi tiến trình Mediator khởi động lại.
- Quyền sở hữu trạng thái workflow và cách audit.

Một Mediator chạy trong bộ nhớ không đủ để quản lý một quy trình cần tiếp tục sau khi ứng dụng khởi động lại. Khi cần độ bền, hãy lưu trạng thái workflow hoặc dùng một cơ chế điều phối có khả năng phục hồi.

## 13. Kiểm thử Mediator và các participant

Mediator tạo một điểm tập trung luồng phối hợp, nên có thể kiểm thử quy trình mà không cần dựng mọi hạ tầng thật.

**Unit test Mediator:** dùng fake participant để xác nhận đúng thứ tự gọi, dữ liệu được truyền, nhánh thành công và nhánh từ chối.

Ví dụ:

~~~ts
it("releases inventory when payment is declined", async () => {
  const calls: string[] = [];

  const inventory: Inventory = {
    async reserve() {
      calls.push("reserve");
      return { accepted: true, reservationId: "R-1" };
    },
    async release(id) {
      calls.push("release:" + id);
    }
  };

  const payments: Payments = {
    async charge() {
      calls.push("charge");
      return { status: "declined", reason: "declined" };
    }
  };

  const mediator = createPlaceOrderMediator({
    inventory,
    payments,
    calls
  });

  await mediator.handle(sampleCommand);

  expect(calls).toEqual([
    "reserve",
    "charge",
    "release:R-1"
  ]);
});
~~~

Đây là ví dụ minh họa; factory tạo mediator trong test cần cung cấp các collaborator giả còn lại theo hợp đồng thực tế.

Các loại kiểm thử khác:

- **Contract test participant:** mỗi implementation giữ đúng kết quả, lỗi và ngữ nghĩa đã công bố.
- **Integration test:** xác nhận adapter và hệ thống ngoài hoạt động đúng.
- **Workflow test:** kiểm tra quy trình qua nhiều bước, timeout, retry và bù trừ.
- **Failure test:** mô phỏng participant từ chối, lỗi mạng, kết quả chưa xác định hoặc phản hồi đến trễ.
- **Concurrency test:** xác nhận hai quy trình đồng thời không dùng nhầm trạng thái hoặc ghi đè dữ liệu của nhau.

Không nên kiểm thử chỉ bằng cách xác nhận Mediator đã gọi mọi phương thức. Cần xác nhận kết quả nghiệp vụ và trạng thái cuối cùng đúng với hợp đồng.

## 14. Khi nào nên dùng Mediator?

Mediator phù hợp khi:

- Nhiều thành phần cần phối hợp trong một quy trình có trình tự hoặc nhánh xử lý rõ.
- Các thành phần đang giữ nhiều tham chiếu trực tiếp đến nhau.
- Logic điều phối bị lặp hoặc phân tán ở nhiều consumer.
- Muốn thay đổi luồng cộng tác mà không sửa mọi participant.
- Có thể mô tả một trách nhiệm điều phối tập trung với hợp đồng rõ.
- Muốn kiểm thử quy trình bằng cách thay participant bằng fake.

Mediator có thể không cần thiết khi:

- Chỉ có hai thành phần với một lời gọi đơn giản và ổn định.
- Quan hệ trực tiếp phản ánh đúng quyền sở hữu và không tạo coupling đáng kể.
- Một event notification đơn giản đã đủ; không có logic điều phối trung tâm.
- Mediator sẽ chỉ chuyển tiếp lời gọi mà không mang lại giá trị về điều phối.
- Quy trình quá rộng, có thể cần chia thành workflow hoặc nhiều application service.

Đừng áp dụng Mediator chỉ vì số lượng class tăng. Hãy xác định chi phí của quan hệ trực tiếp và giá trị của việc tập trung điều phối.

## 15. Quy trình đưa Mediator vào một thiết kế hiện có

Có thể chuyển đổi từng bước:

1. **Vẽ luồng giao tiếp hiện tại:** liệt kê participant và các lời gọi trực tiếp giữa chúng.
2. **Chọn một quy trình cụ thể:** chọn luồng có nhiều nhánh, thay đổi thường xuyên hoặc khó kiểm thử.
3. **Xác định trách nhiệm từng participant:** làm rõ dữ liệu và bất biến mà mỗi bên sở hữu.
4. **Định nghĩa hợp đồng giao tiếp:** chọn command, event hoặc phương thức Mediator nhận.
5. **Tạo Mediator theo phạm vi quy trình:** tập trung thứ tự gọi và cách xử lý kết quả.
6. **Chuyển giao tiếp trực tiếp:** để participant gửi yêu cầu đến Mediator thay vì gọi chéo các participant.
7. **Giữ logic nghiệp vụ ở owner:** không chuyển quy tắc nội bộ của participant sang Mediator.
8. **Kiểm thử các nhánh:** thành công, từ chối, lỗi, timeout, retry và bù trừ khi cần.
9. **Quan sát coupling sau thay đổi:** kiểm tra participant còn import hoặc giữ tham chiếu trực tiếp không cần thiết đến nhau không.
10. **Đánh giá phạm vi:** nếu Mediator phình to, tách theo quy trình thay vì tạo một trung tâm toàn cục.

Có thể áp dụng dần bằng adapter hoặc façade chuyển tiếp để consumer cũ và mới cùng tồn tại trong giai đoạn di chuyển. Khi tất cả luồng đã chuyển, loại bỏ các đường giao tiếp cũ để tránh duy trì hai cơ chế phối hợp song song quá lâu.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo một Mediator toàn cục cho toàn hệ thống | God Object, nhiều quy trình không liên quan hội tụ vào một nơi | Chia theo use case hoặc workflow |
| Mediator sở hữu dữ liệu của mọi participant | Quyền sở hữu và bất biến bị mờ | Để owner quyết định và cập nhật dữ liệu của mình |
| Participant vẫn gọi trực tiếp nhau bên cạnh Mediator | Có hai luồng phối hợp, khó biết nơi nào có thẩm quyền | Chuyển hẳn giao tiếp thuộc quy trình qua hợp đồng đã chọn |
| Message quá chung và không có kiểu rõ | Khó kiểm tra tính hợp lệ và xử lý nhánh | Dùng command/event có cấu trúc và ngữ nghĩa cụ thể |
| Mediator chỉ chuyển tiếp lời gọi | Thêm tầng mà không giảm coupling hoặc tập trung quyết định | Chỉ dùng khi thực sự có logic phối hợp |
| Retry mọi lỗi giống nhau | Gây tác dụng phụ lặp hoặc trạng thái không nhất quán | Phân loại lỗi, dùng idempotency và chính sách retry |
| Không lưu trạng thái quy trình lâu dài | Mất khả năng phục hồi khi tiến trình dừng | Dùng workflow state hoặc Saga khi cần |
| Kiểm thử chỉ thứ tự gọi | Không phát hiện sai trạng thái nghiệp vụ | Kiểm tra kết quả, bất biến và hành vi lỗi |

## 17. Checklist review Mediator

Trước khi chấp nhận một Mediator, hãy kiểm tra:

- [ ] Có một quy trình hoặc trách nhiệm điều phối cụ thể được mô tả rõ không?
- [ ] Participant có giảm được các tham chiếu trực tiếp đến nhau không?
- [ ] Mỗi participant vẫn sở hữu dữ liệu và bất biến của mình không?
- [ ] Hợp đồng command/event có kiểu, ngữ nghĩa và lỗi rõ ràng không?
- [ ] Mediator có tập trung điều phối thay vì thực hiện thay nghiệp vụ của participant không?
- [ ] Mediator có phạm vi vừa đủ hay đã trở thành God Object?
- [ ] Các bước đồng bộ/bất đồng bộ, timeout, retry và idempotency đã được xem xét chưa?
- [ ] Quy trình nhiều bước có cần lưu trạng thái và hành động bù không?
- [ ] Có unit test Mediator với participant giả và integration test cho adapter không?
- [ ] Có kế hoạch loại bỏ các đường gọi trực tiếp cũ sau khi chuyển đổi không?

## Kết luận

Mediator tập trung quy tắc phối hợp giữa các thành phần vào một đối tượng trung gian. Participant gửi command hoặc event đến Mediator thay vì giữ quan hệ trực tiếp với nhiều participant khác. Cách này giúp giảm coupling nhiều chiều, làm rõ trình tự xử lý và kiểm thử luồng cộng tác độc lập hơn. Mediator cần giữ phạm vi theo một quy trình, để mỗi participant tiếp tục sở hữu logic và dữ liệu của mình. Với quy trình bất đồng bộ hoặc phân tán, cần bổ sung trạng thái bền vững, idempotency, retry và hành động bù phù hợp. Chọn Mediator khi chi phí giao tiếp trực tiếp đáng kể và có một trách nhiệm điều phối rõ; tránh biến nó thành trung tâm chứa mọi chính sách của hệ thống.
