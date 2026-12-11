# Xác định ranh giới theo năng lực nghiệp vụ và quyết định cần sở hữu

Một ranh giới phần mềm tốt giúp mỗi thành phần chịu trách nhiệm cho một phần công việc có ý nghĩa, giữ được các quy tắc thuộc về phần đó và cộng tác với thành phần khác qua hợp đồng rõ ràng. Khi ranh giới được đặt tùy tiện theo lớp kỹ thuật, sơ đồ thư mục hoặc cơ cấu nhóm, một thay đổi nghiệp vụ nhỏ có thể buộc nhiều module cùng sửa. Muốn giảm tác động dây chuyền, cần xác định thành phần dựa trên **năng lực nghiệp vụ** và **những quyết định mà thành phần phải sở hữu**.

Trong thiết kế liên kết lỏng, ranh giới không chỉ là đường phân chia mã nguồn. Nó xác định dữ liệu và quy tắc nào thuộc về một thành phần, thành phần nào có quyền đưa ra quyết định, các bên giao tiếp bằng hợp đồng nào và những thay đổi nào có thể được giữ bên trong. Một ranh giới hợp lý thường giúp tăng tính gắn kết bên trong (cohesion) và giảm phụ thuộc không cần thiết giữa các thành phần (coupling).

## 1. Bắt đầu từ năng lực nghiệp vụ

**Năng lực nghiệp vụ (business capability)** mô tả điều một tổ chức hoặc hệ thống cần có khả năng thực hiện để tạo ra kết quả có giá trị. Ví dụ trong hệ thống thương mại điện tử có thể có các năng lực như quản lý danh mục sản phẩm, tiếp nhận đơn hàng, tính giá, xử lý thanh toán, quản lý tồn kho và giao hàng.

Năng lực nghiệp vụ trả lời câu hỏi “hệ thống cần làm được việc gì?” thay vì “hệ thống đang dùng công nghệ nào?” hoặc “nhóm nào đang sở hữu màn hình nào?”. Vì vậy, năng lực thường là điểm xuất phát hữu ích để tìm ranh giới phần mềm.

Ví dụ, một hệ thống bán hàng có thể được mô tả bằng các năng lực sau:

| Năng lực | Kết quả nghiệp vụ cần tạo ra | Một số quy tắc có liên quan |
|---|---|---|
| Quản lý danh mục | Người mua tra cứu sản phẩm đang được kinh doanh | Sản phẩm được công bố, phân loại và mô tả |
| Tiếp nhận đơn hàng | Yêu cầu mua hàng trở thành đơn hàng hợp lệ | Kiểm tra mặt hàng, địa chỉ, trạng thái đơn |
| Tính giá | Xác định số tiền khách hàng cần thanh toán | Giá, chiết khấu, thuế và phí |
| Thanh toán | Ghi nhận kết quả thu hoặc hoàn tiền | Trạng thái giao dịch, đối soát, xử lý lặp |
| Quản lý tồn kho | Theo dõi lượng hàng có thể phân bổ | Giữ chỗ, xuất kho, hoàn nhập |
| Giao hàng | Chuyển đơn đã sẵn sàng đến người nhận | Địa chỉ, phương thức giao, trạng thái vận chuyển |

Các năng lực này có thể cộng tác với nhau, nhưng mỗi năng lực có mục tiêu và quy tắc riêng. Không nên mặc định rằng mỗi dòng trong bảng phải trở thành một microservice. Năng lực là cơ sở để khám phá trách nhiệm; quyết định chia module, tiến trình hay dịch vụ còn phụ thuộc vào quy mô, rủi ro thay đổi, yêu cầu triển khai và chi phí vận hành.

### Năng lực khác với chức năng giao diện

Một màn hình có thể hiển thị dữ liệu từ nhiều năng lực. Chẳng hạn, màn hình chi tiết đơn hàng có thể lấy thông tin đơn, trạng thái thanh toán, tồn kho và giao hàng. Việc các dữ liệu xuất hiện cùng một trang không có nghĩa chúng thuộc cùng một ranh giới sở hữu.

Tương tự, một thao tác của người dùng có thể kích hoạt nhiều năng lực. Nút “Đặt hàng” có thể dẫn đến kiểm tra đơn, giữ hàng và khởi tạo thanh toán. Ranh giới nên phản ánh trách nhiệm và quy tắc của các năng lực tham gia, thay vì gom tất cả vào thành phần xử lý sự kiện nút bấm.

## 2. Xác định quyết định nào cần được sở hữu

Một thành phần cần có quyền sở hữu đối với những quyết định mà nó chịu trách nhiệm duy trì nhất quán. Quyết định ở đây bao gồm quy tắc nghiệp vụ, cách chuyển trạng thái, điều kiện chấp nhận yêu cầu và cách diễn giải dữ liệu.

Ví dụ, năng lực quản lý tồn kho cần quyết định liệu một mặt hàng còn đủ số lượng để giữ chỗ hay không. Dịch vụ đặt hàng có thể yêu cầu giữ hàng, nhưng không nên tự đọc rồi sửa trực tiếp số lượng tồn kho để thay thế quyết định của thành phần sở hữu tồn kho.

Có thể nhận diện quyết định cần sở hữu bằng các câu hỏi:

- Thành phần nào hiểu rõ nhất quy tắc nghiệp vụ này?
- Thành phần nào có đủ dữ liệu có thẩm quyền để đưa ra quyết định?
- Nếu quy tắc thay đổi, phần mã nào nên chịu trách nhiệm cập nhật?
- Thành phần nào phải bảo vệ bất biến (invariant) của dữ liệu?
- Ai có quyền chấp nhận, từ chối hoặc chuyển trạng thái?
- Những thành phần khác cần biết kết quả nào để tiếp tục công việc?

Một quy tắc nên có một nơi chịu trách nhiệm chính. Điều này không có nghĩa toàn hệ thống chỉ được kiểm tra quy tắc ở một điểm. Các lớp khác có thể xác thực dữ liệu đầu vào sơ bộ hoặc kiểm tra quyền truy cập, nhưng quyết định có thẩm quyền về nghiệp vụ phải nằm ở thành phần sở hữu quy tắc.

### Ví dụ: ai quyết định đơn hàng có thể được xác nhận?

Giả sử một đơn hàng chỉ được xác nhận khi:

- Có ít nhất một mặt hàng hợp lệ.
- Giá và chiết khấu được tính theo chính sách hiện hành.
- Hàng có thể được giữ chỗ.
- Thông tin người mua đáp ứng yêu cầu đặt hàng.

Không nên để giao diện, dịch vụ thanh toán và dịch vụ giao hàng mỗi nơi tự đưa ra kết luận đơn hàng hợp lệ. Năng lực tiếp nhận đơn hàng cần sở hữu trạng thái và quy tắc chuyển đơn sang trạng thái đã xác nhận. Nó có thể yêu cầu năng lực tính giá hoặc giữ hàng từ thành phần khác và sử dụng kết quả theo hợp đồng.

Sơ đồ trách nhiệm có thể như sau:

~~~text
Yêu cầu đặt hàng
      |
      v
Order capability
  |       |        |
  |       |        +--> Yêu cầu giữ hàng
  |       +-----------> Yêu cầu tính giá
  +-------------------> Kiểm tra quy tắc của đơn
      |
      v
Quyết định xác nhận hoặc từ chối đơn
~~~

Order capability sở hữu quyết định về trạng thái đơn. Thành phần tồn kho sở hữu quyết định giữ chỗ; thành phần tính giá sở hữu cách tính giá. Mỗi bên cung cấp một năng lực qua hợp đồng, còn quy trình đặt hàng phối hợp các kết quả đó.

## 3. Gom trách nhiệm có gắn kết cao

**Tính gắn kết (cohesion)** phản ánh mức độ các trách nhiệm bên trong một thành phần cùng phục vụ một mục tiêu có ý nghĩa. Một module có gắn kết cao thường tập trung vào một nhóm quy tắc, dữ liệu và hành vi liên quan.

Ví dụ, module tồn kho có thể sở hữu:

- Số lượng hàng hiện có và số lượng đã giữ chỗ.
- Quy tắc giữ, giải phóng và xác nhận xuất kho.
- Trạng thái của một lần giữ hàng.
- Cách xử lý yêu cầu giữ hàng lặp lại.
- Các sự kiện phản ánh thay đổi tồn kho.

Các trách nhiệm này cùng phục vụ năng lực quản lý tồn kho. Nếu logic giữ chỗ bị phân tán giữa OrderService, CheckoutService và InventoryService, các thành phần có thể cùng đưa ra quyết định về một trạng thái mà không có nơi sở hữu rõ ràng.

Một dấu hiệu của gắn kết thấp là module chứa các hàm ít liên quan, mỗi hàm thay đổi vì một nhóm lý do khác nhau. Chẳng hạn, một module tên `CommonService` vừa định dạng tiền, vừa quyết định quyền hoàn tiền, vừa gửi email và cập nhật tồn kho. Tên chung có thể che giấu việc module đang gom nhiều năng lực khác nhau.

Ngược lại, không nên gom tất cả thứ liên quan đến một danh từ vào một module. “Đơn hàng” có thể liên quan đến tính giá, thanh toán, tồn kho và giao hàng, nhưng mỗi phần có quy tắc và nhịp thay đổi riêng. Cần xem xét trách nhiệm và quyết định cụ thể thay vì chỉ nhìn tên thực thể.

## 4. Đặt ranh giới theo quyền sở hữu dữ liệu và bất biến

Dữ liệu thường cho biết nơi nào cần có ranh giới rõ. Thành phần sở hữu dữ liệu phải chịu trách nhiệm duy trì các bất biến của dữ liệu đó.

**Bất biến** là điều kiện phải luôn đúng đối với trạng thái hợp lệ. Ví dụ:

- Số lượng hàng đã giữ chỗ không được vượt quá số lượng có thể phân bổ.
- Tổng tiền đơn hàng phải nhất quán với các dòng hàng, thuế và chiết khấu theo quy tắc đã áp dụng.
- Một giao dịch thanh toán đã được xác nhận không thể bị ghi nhận như thể chưa từng xảy ra.
- Một đơn hàng đã giao không thể quay về trạng thái chưa xử lý nếu không có quy trình nghiệp vụ hợp lệ.

Nếu nhiều module cùng ghi trực tiếp vào một bảng hoặc cùng sửa trạng thái, quyền sở hữu bất biến trở nên mơ hồ. Một thành phần có thể cập nhật dữ liệu mà không chạy các quy tắc của thành phần còn lại. Điều này làm tăng phụ thuộc ngầm vào cấu trúc bảng và thứ tự xử lý.

Một hướng thiết kế là để module sở hữu dữ liệu cung cấp các thao tác có ý nghĩa nghiệp vụ:

~~~ts
interface Inventory {
  reserve(
    orderId: string,
    items: Array<{ productId: string; quantity: number }>
  ): Promise<ReserveResult>;

  releaseReservation(orderId: string): Promise<void>;
}
~~~

Consumer yêu cầu giữ hoặc giải phóng hàng qua hợp đồng. Inventory kiểm tra khả năng phân bổ và bảo vệ quy tắc của chính nó. Consumer không cần biết cách lưu bảng tồn kho hay công thức tính số lượng có thể bán.

Việc sở hữu dữ liệu không bắt buộc phải tương ứng với một cơ sở dữ liệu riêng. Một ứng dụng dạng modular monolith vẫn có thể dùng chung một database vật lý, nhưng nên giới hạn quyền ghi và truy cập dữ liệu qua API hoặc module sở hữu. Ranh giới logic cần rõ trước khi cân nhắc tách hạ tầng.

## 5. Phân biệt chính sách nghiệp vụ và cơ chế thực thi

Một ranh giới thường trở nên lỏng lẻo khi chính sách nghiệp vụ bị trộn với chi tiết kỹ thuật. **Chính sách** xác định điều gì nên xảy ra và trong điều kiện nào; **cơ chế** là cách thực hiện quyết định đó bằng công nghệ cụ thể.

Ví dụ:

- Chính sách thanh toán: chỉ đánh dấu đơn đã thanh toán sau khi có kết quả xác nhận hợp lệ.
- Cơ chế thanh toán: gọi SDK của cổng thanh toán, gửi HTTP request và chuyển đổi response.
- Chính sách giữ hàng: không cho phép phân bổ vượt số lượng khả dụng.
- Cơ chế lưu tồn kho: truy vấn và cập nhật cơ sở dữ liệu trong một transaction.

Năng lực nghiệp vụ nên sở hữu chính sách thuộc về nó. Chi tiết kỹ thuật nên nằm sau hợp đồng để có thể thay đổi hoặc thay thế mà không làm thay đổi quy tắc nghiệp vụ.

~~~ts
interface PaymentGateway {
  charge(amount: number, currency: string): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async completePayment(order: Order): Promise<void> {
    const result = await this.gateway.charge(
      order.total,
      order.currency
    );

    if (!result.accepted) {
      throw new PaymentRejectedError();
    }

    order.markPaid(result.transactionId);
  }
}
~~~

CheckoutService điều phối quy tắc của quy trình thanh toán và quyết định khi nào đơn được đánh dấu đã thanh toán. PaymentGateway cung cấp khả năng thực hiện giao dịch qua một hợp đồng. Adapter cụ thể có thể dùng nhà cung cấp thanh toán hoặc môi trường thử nghiệm khác nhau.

Đây là cách áp dụng Dependency Inversion: chính sách cấp cao dựa vào abstraction mô tả năng lực cần thiết, còn adapter kỹ thuật thực hiện hợp đồng. Dependency Injection cung cấp adapter tại điểm lắp ráp ứng dụng. Khi thay SDK hoặc môi trường, phần nghiệp vụ không phải biết chi tiết thay đổi đó.

## 6. Xác định ranh giới qua lý do và nhịp thay đổi

Hai nhóm quy tắc có thể nằm cùng một module nếu chúng thường thay đổi cùng nhau và phục vụ một mục tiêu chung. Ngược lại, nếu hai phần thay đổi vì những lý do độc lập, có ngôn ngữ nghiệp vụ riêng hoặc có người chịu trách nhiệm khác nhau, đó là dấu hiệu cần xem xét ranh giới.

Ví dụ, chính sách chiết khấu có thể thay đổi theo chiến dịch kinh doanh; cách kết nối cổng thanh toán thay đổi theo nhà cung cấp kỹ thuật. Nếu hai phần bị đặt trong một lớp lớn, một thay đổi về chiến dịch có thể kéo theo sửa mã tích hợp thanh toán hoặc ngược lại.

Một số tín hiệu hữu ích:

| Tín hiệu | Câu hỏi phân tích | Ý nghĩa đối với ranh giới |
|---|---|---|
| Lý do thay đổi | Hai phần có thường thay đổi vì cùng một yêu cầu không? | Lý do thay đổi độc lập gợi ý trách nhiệm khác nhau |
| Ngôn ngữ nghiệp vụ | Người phụ trách dùng cùng thuật ngữ và quy tắc không? | Ngôn ngữ khác nhau có thể phản ánh mô hình khác nhau |
| Quyền sở hữu dữ liệu | Ai có quyền cập nhật và bảo vệ bất biến? | Cần xác định nơi có thẩm quyền |
| Tính nhất quán | Những quyết định nào cần cùng một transaction hoặc trạng thái tức thời? | Cho biết phạm vi cần phối hợp chặt |
| Nhịp triển khai | Các phần có cần phát hành độc lập không? | Có thể cần ranh giới triển khai riêng |
| Quyền truy cập | Có nhóm hoặc vai trò nào được phép xem/sửa dữ liệu khác nhau? | Ranh giới có thể hỗ trợ kiểm soát truy cập |
| Tải và vận hành | Một năng lực có yêu cầu mở rộng hoặc độ sẵn sàng khác biệt không? | Có thể là lý do tách tiến trình hoặc dịch vụ |

Không tín hiệu riêng lẻ nào tự quyết định ranh giới. Chẳng hạn, hai nhóm khác nhau chưa chắc cần hai dịch vụ; hai phần có nhịp triển khai khác nhau có thể vẫn được quản lý bằng module riêng trong cùng ứng dụng. Cần cân nhắc đồng thời chi phí giao tiếp, triển khai, quan sát và xử lý lỗi.

## 7. Ranh giới không đồng nghĩa với microservice

Có thể tổ chức ranh giới ở nhiều mức:

- **Hàm hoặc lớp:** đóng gói trách nhiệm nhỏ và kiểm soát cách truy cập trạng thái.
- **Package hoặc module:** nhóm các lớp theo năng lực, công bố API nội bộ và giới hạn phụ thuộc.
- **Thành phần trong modular monolith:** có dữ liệu và quy tắc sở hữu rõ, giao tiếp qua interface hoặc application API.
- **Dịch vụ độc lập:** có thể triển khai, mở rộng và vận hành riêng, giao tiếp qua mạng hoặc thông điệp.

Một modular monolith có thể có ranh giới logic tốt mà không phải chịu chi phí mạng. Khi cần tách một năng lực thành dịch vụ, hợp đồng và quyền sở hữu đã rõ sẽ giúp quá trình đó ít rủi ro hơn.

Tách microservice quá sớm có thể làm tăng độ phức tạp: gọi mạng, retry, timeout, xác thực, giám sát phân tán, nhất quán dữ liệu và triển khai độc lập. Nếu các năng lực vẫn cần thay đổi cùng nhau và thường xuyên thực hiện giao dịch nguyên tử, chia chúng thành dịch vụ riêng có thể tạo ra một hệ thống phân tán khó vận hành mà ranh giới nghiệp vụ chưa thực sự độc lập.

## 8. Ví dụ: ranh giới giữa đặt hàng, tồn kho và thanh toán

Giả sử một hệ thống ban đầu có một lớp `OrderManager` thực hiện tất cả:

~~~ts
class OrderManager {
  async place(order: Order): Promise<void> {
    // Đọc và cập nhật tồn kho.
    // Tính chiết khấu và tổng tiền.
    // Gọi cổng thanh toán.
    // Cập nhật trạng thái đơn.
    // Gửi thông báo.
  }
}
~~~

Lớp này có thể phát triển thành nơi chứa nhiều quyết định: hàng có đủ không, áp dụng khuyến mãi nào, thanh toán có được chấp nhận không, khi nào gửi thông báo. Mỗi thay đổi nghiệp vụ hoặc kỹ thuật có thể tác động vào cùng một lớp. Việc kiểm thử cũng khó vì phải thiết lập nhiều phụ thuộc và trạng thái.

Có thể phân tách trách nhiệm theo năng lực:

| Thành phần | Quyết định sở hữu | Hợp đồng cung cấp |
|---|---|---|
| Order | Tính hợp lệ và vòng đời trạng thái đơn | Tạo đơn, xác nhận, hủy |
| Pricing | Cách tính giá, thuế và chiết khấu | Báo giá cho giỏ hàng |
| Inventory | Khả năng giữ, giải phóng và xuất hàng | Reserve, release, commit |
| Payment | Kết quả giao dịch và đối soát | Charge, refund, query status |
| Notification | Kênh và cách gửi thông báo | Gửi thông báo theo yêu cầu hoặc sự kiện |

Quy trình điều phối có thể nằm ở một application service:

~~~ts
class PlaceOrderUseCase {
  constructor(
    private readonly pricing: PricingService,
    private readonly inventory: Inventory,
    private readonly payments: PaymentGateway,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrderCommand): Promise<void> {
    const quote = await this.pricing.quote(command.items);

    const reservation = await this.inventory.reserve(
      command.orderId,
      command.items
    );

    if (!reservation.accepted) {
      throw new InventoryUnavailableError();
    }

    const order = Order.create(command, quote);
    await this.orders.save(order);

    const payment = await this.payments.charge(
      quote.total,
      quote.currency
    );

    if (!payment.accepted) {
      await this.inventory.releaseReservation(command.orderId);
      throw new PaymentRejectedError();
    }

    await this.orders.confirmPayment(order.id, payment.transactionId);
  }
}
~~~

Đây là ví dụ giản lược về cách điều phối; các phương thức xác nhận đơn và kết quả thanh toán được minh họa ở mức khái niệm. Một quy trình thực tế cần xác định rõ khi thanh toán thất bại thì giải phóng giữ chỗ ra sao, xử lý timeout hoặc kết quả không xác định thế nào, và cách chống thực hiện lặp. Nếu cổng thanh toán đã thu tiền nhưng việc ghi nhận kết quả vào đơn thất bại, hệ thống cần cơ chế đối soát hoặc bù trừ phù hợp. Các quy tắc đó cần được giao cho thành phần có trách nhiệm và được mô tả trong hợp đồng. Không nên giả định một transaction cơ sở dữ liệu có thể bao trùm mọi dịch vụ từ xa.

Ví dụ cho thấy ranh giới có thể được xác định từ quyền sở hữu quyết định: Pricing sở hữu cách tính giá; Inventory sở hữu tính khả dụng và giữ hàng; Payment sở hữu trạng thái giao dịch; Order sở hữu vòng đời đơn. Use case điều phối trình tự cộng tác và xử lý kết quả ở cấp quy trình.

## 9. Kiểm tra ranh giới bằng thay đổi giả định

Một cách thực tế để đánh giá ranh giới là mô phỏng một số thay đổi có khả năng xảy ra:

- Thay nhà cung cấp thanh toán.
- Thay chính sách chiết khấu.
- Thêm phương thức giao hàng.
- Thay cách lưu trữ tồn kho.
- Thay đổi điều kiện hủy đơn.

Với mỗi thay đổi, hãy hỏi:

1. Thành phần nào cần sửa vì nó sở hữu quy tắc hoặc chi tiết thay đổi?
2. Thành phần nào chỉ cần tiếp tục dùng hợp đồng hiện tại?
3. Có module nào phải đọc dữ liệu nội bộ hoặc sửa trực tiếp trạng thái của module khác không?
4. Hợp đồng nào cần thay đổi và consumer nào bị ảnh hưởng?
5. Có thể kiểm thử thành phần liên quan bằng fake hoặc adapter thay thế không?

Nếu thay nhà cung cấp thanh toán khiến Pricing và Inventory phải sửa, cần xem lại việc rò rỉ chi tiết triển khai. Nếu thay chính sách chiết khấu buộc PaymentGateway đổi giao diện dù năng lực thanh toán không đổi, có thể hợp đồng đang gộp những trách nhiệm không liên quan.

Một ranh giới tốt không bảo đảm mọi thay đổi chỉ chạm một file. Nó giúp giới hạn thay đổi vào đúng chủ sở hữu và chỉ yêu cầu các consumer cập nhật khi cam kết họ dựa vào thực sự thay đổi.

## 10. Kiểm thử để bảo vệ ranh giới

Kiểm thử ranh giới cần xác nhận thành phần sở hữu quyết định đúng và consumer cộng tác qua hợp đồng đã công bố.

**Kiểm thử đơn vị cho chủ sở hữu nghiệp vụ** xác nhận quy tắc và bất biến, chẳng hạn tồn kho từ chối giữ hàng khi số lượng không đủ hoặc Order không cho chuyển từ trạng thái đã giao về trạng thái mới tạo.

**Kiểm thử consumer** dùng fake hoặc stub để xác nhận thành phần gửi đúng yêu cầu và xử lý kết quả, lỗi, timeout theo hợp đồng.

**Kiểm thử hợp đồng** xác nhận các implementation khác nhau đáp ứng cùng cam kết. Ví dụ, SQL repository và fake repository phải tuân theo các hành vi mà OrderService cần.

**Kiểm thử tích hợp** xác nhận adapter và hạ tầng thật hoạt động đúng: truy cập database, gọi API, xác thực, transaction hoặc giao nhận sự kiện.

Một số câu hỏi kiểm thử hữu ích:

- Có thành phần nào sửa trạng thái thuộc sở hữu của module khác không?
- Nếu thay provider bằng fake, consumer có thể kiểm thử mà không đổi mã không?
- Khi provider trả lỗi hoặc timeout, consumer có giữ trạng thái nhất quán không?
- Các implementation có cùng diễn giải thành công, thất bại và dữ liệu không?
- Có kiểm thử nào phụ thuộc vào cấu trúc nội bộ thay vì hợp đồng công khai không?

Kiểm thử nên tập trung vào hành vi và cam kết. Nếu một module đổi cách lưu dữ liệu nội bộ mà hợp đồng vẫn giữ nguyên, các kiểm thử consumer không nên thất bại chỉ vì chi tiết nội bộ đó thay đổi.

## 11. Quy trình tìm và xác nhận ranh giới

Có thể áp dụng quy trình sau khi phân tích một hệ thống hiện có hoặc thiết kế một module mới:

1. **Liệt kê năng lực nghiệp vụ:** mô tả kết quả hệ thống phải tạo ra bằng ngôn ngữ của nghiệp vụ.
2. **Tìm quyết định và quy tắc:** xác định điều kiện chấp nhận, chuyển trạng thái, tính toán và bất biến thuộc từng năng lực.
3. **Xác định dữ liệu có thẩm quyền:** ghi rõ thành phần nào sở hữu dữ liệu và quyền thay đổi dữ liệu đó.
4. **Nhóm trách nhiệm liên quan:** đặt các quy tắc thường thay đổi cùng nhau và cùng phục vụ một mục tiêu vào một ranh giới.
5. **Định nghĩa hợp đồng cộng tác:** công bố năng lực, dữ liệu, kết quả, lỗi và ngữ nghĩa cần thiết.
6. **Đảo ngược phụ thuộc và tiêm phụ thuộc:** để chính sách dựa vào abstraction phù hợp; cung cấp triển khai tại điểm lắp ráp.
7. **Mô phỏng thay đổi:** kiểm tra tác động của thay đổi nghiệp vụ và kỹ thuật lên các ranh giới đã chọn.
8. **Kiểm thử và điều chỉnh:** bảo vệ bất biến, hợp đồng và khả năng thay thế; điều chỉnh khi ranh giới gây phụ thuộc vòng hoặc điều phối quá phức tạp.

Khi thực hiện, hãy ghi lại lý do chọn ranh giới và các giả định chưa được xác minh. Ranh giới là quyết định thiết kế có thể tiến hóa khi hiểu biết về nghiệp vụ, tải, đội ngũ hoặc vận hành thay đổi. Việc có bằng chứng và tiêu chí rõ giúp nhóm điều chỉnh có chủ đích thay vì tách hoặc gộp module theo cảm tính.

## Kết luận

Ranh giới nên được đặt quanh năng lực nghiệp vụ và những quyết định mà một thành phần cần chịu trách nhiệm duy trì. Thành phần sở hữu quy tắc, dữ liệu có thẩm quyền và bất biến nên công bố năng lực qua hợp đồng rõ ràng; các consumer sử dụng hợp đồng thay vì truy cập chi tiết nội bộ. Kết hợp tính gắn kết cao, đóng gói, Dependency Inversion, Dependency Injection và kiểm thử ranh giới giúp giới hạn tác động thay đổi. Ranh giới hợp lý không nhất thiết phải là một dịch vụ độc lập; điều quan trọng là quyền sở hữu quyết định và cách cộng tác giữa các thành phần được xác định rõ.
