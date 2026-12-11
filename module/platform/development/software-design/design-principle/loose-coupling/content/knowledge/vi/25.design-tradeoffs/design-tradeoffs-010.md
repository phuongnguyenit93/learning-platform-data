# Duy trì khả năng đọc hiểu khi áp dụng nhiều lớp trừu tượng

Trừu tượng giúp một thành phần sử dụng chức năng của thành phần khác mà không phải biết chi tiết triển khai. Khi được đặt đúng chỗ, các lớp trừu tượng tạo ranh giới ổn định, giảm phụ thuộc vào công nghệ và giúp thay đổi một phần hệ thống ít ảnh hưởng đến phần còn lại. Tuy nhiên, mỗi lớp bổ sung cũng tạo thêm một bước mà người đọc phải lần theo để hiểu chương trình.

Trong **thiết kế thành phần liên kết lỏng**, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Vì thế, một thiết kế tốt cần cân bằng hai yêu cầu: ẩn những chi tiết dễ thay đổi và giữ cho luồng nghiệp vụ đủ trực quan để người khác có thể hiểu, kiểm tra và sửa đổi.

## Trừu tượng có ích khi che giấu một quyết định dễ thay đổi

Một lớp trừu tượng có ý nghĩa khi nó tạo ra ranh giới mà người gọi có thể dựa vào. Chẳng hạn, nghiệp vụ đặt hàng cần biết liệu tồn kho có thể được giữ hay không; nó không cần biết dịch vụ tồn kho đang dùng HTTP, cơ sở dữ liệu nào hay thư viện nào.

Hợp đồng sau mô tả điều mà nghiệp vụ cần:

```ts
interface InventoryPort {
  reserve(productId: string, quantity: number): Promise<ReservationResult>;
}
```

Phần triển khai có thể thay đổi từ lời gọi HTTP sang một bộ điều hợp khác mà luồng nghiệp vụ vẫn sử dụng cùng hợp đồng. Lớp trừu tượng này có lý do tồn tại: nó bảo vệ quy tắc đặt hàng khỏi chi tiết giao tiếp và lưu trữ.

Ngược lại, nếu một lớp chỉ nhận tham số rồi chuyển nguyên vẹn sang phương thức kế tiếp, không đặt tên cho khái niệm nghiệp vụ, không kiểm soát chính sách và cũng không tạo ranh giới thay đổi, nó có thể chỉ làm tăng số lần chuyển tiếp. **Trừu tượng** tạo ra một khái niệm hoặc hợp đồng hữu ích; **chuyển tiếp thuần túy** chỉ thêm một địa chỉ phải tìm trong mã nguồn.

## Những gì người đọc cần nhìn thấy

Khi lần theo một luồng xử lý, người đọc thường cần trả lời được một số câu hỏi:

- Yêu cầu bắt đầu ở đâu và được chuyển thành hành động nghiệp vụ nào?
- Quy tắc nghiệp vụ chính nằm ở thành phần nào?
- Thành phần đó cộng tác với những phụ thuộc nào và thông qua hợp đồng gì?
- Chi tiết như HTTP, SQL, hàng đợi hoặc framework được nối vào ở đâu?
- Lỗi, kết quả và các nhánh xử lý được quyết định tại đâu?

Nếu phải mở nhiều lớp chỉ để tìm một quyết định đơn giản, hoặc luồng điều khiển bị che bởi các tên chung chung như `Manager`, `Processor`, `Helper`, khả năng đọc hiểu đang giảm. Số lớp tự nó không quyết định chất lượng; điều quan trọng là mỗi lớp có vai trò rõ và đường đi giữa chúng dễ nhận ra.

## Một cách tổ chức có ranh giới rõ

Với một trường hợp sử dụng vừa phải, có thể phân chia trách nhiệm theo hướng sau:

| Thành phần | Trách nhiệm | Điều nên được che giấu |
| --- | --- | --- |
| Điểm vào (controller hoặc consumer) | Nhận yêu cầu, kiểm tra định dạng giao tiếp và gọi trường hợp sử dụng | Chi tiết giao thức bên ngoài |
| Trường hợp sử dụng (application service) | Điều phối các bước nghiệp vụ và quyết định kết quả của luồng | Cách gọi dịch vụ ngoài và cách lưu dữ liệu |
| Mô hình nghiệp vụ | Biểu diễn quy tắc và bất biến thuộc miền nghiệp vụ | Cấu trúc request, response hoặc bảng dữ liệu |
| Cổng phụ thuộc (port) | Định nghĩa chức năng mà nghiệp vụ cần từ bên ngoài | Công nghệ triển khai |
| Bộ điều hợp (adapter) | Thực hiện hợp đồng bằng HTTP, SQL, message broker hoặc thư viện cụ thể | Chi tiết kỹ thuật khỏi các lớp bên trong |

Không phải hệ thống nào cũng cần đủ các thành phần này. Một ứng dụng nhỏ có thể gọi trực tiếp một repository đơn giản. Chỉ thêm lớp khi có trách nhiệm cần tách, một ranh giới thay đổi cần bảo vệ hoặc một hợp đồng cần kiểm soát.

```mermaid
flowchart TD
    A[HTTP Controller] --> B[PlaceOrder use case]
    B --> C[InventoryPort]
    B --> D[OrderRepository]
    C -. "được nối tại composition root" .-> E[HTTP Inventory Adapter]
    D -. "được nối tại composition root" .-> F[SQL Order Repository]
```

Các lớp bên trong diễn đạt nghiệp vụ và hợp đồng. Bộ điều hợp bên ngoài biết công nghệ cụ thể. Điểm lắp ghép (composition root) quyết định dùng bộ điều hợp nào, nhờ đó việc thay đổi cách kết nối không buộc trường hợp sử dụng phải biết chi tiết triển khai.

## Ví dụ: giữ luồng nghiệp vụ dễ lần theo

Giả sử hệ thống cần tạo đơn hàng sau khi giữ được hàng tồn kho. Trường hợp sử dụng có thể thể hiện rõ trình tự và quyết định nghiệp vụ:

```ts
type ReservationResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "INSUFFICIENT_STOCK" };

type PlaceOrderInput = {
  orderId: string;
  productId: string;
  quantity: number;
};

interface InventoryPort {
  reserve(productId: string, quantity: number): Promise<ReservationResult>;
}

interface OrderRepository {
  save(order: PlaceOrderInput & { reservationId: string }): Promise<void>;
}

class PlaceOrder {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly orders: OrderRepository,
  ) {}

  async execute(input: PlaceOrderInput) {
    const reservation = await this.inventory.reserve(
      input.productId,
      input.quantity,
    );

    if (!reservation.accepted) {
      return { status: "rejected", reason: reservation.reason } as const;
    }

    await this.orders.save({ ...input, reservationId: reservation.reservationId });
    return { status: "placed", orderId: input.orderId } as const;
  }
}
```

Ở đây, `PlaceOrder` nói rõ việc gì xảy ra: yêu cầu giữ hàng, xử lý trường hợp không đủ hàng, lưu đơn khi giữ hàng thành công và trả kết quả. Nó không biết tồn kho được gọi qua HTTP hay đơn hàng được lưu bằng SQL. Hai phụ thuộc được thể hiện ngay trong constructor, nên người đọc biết trường hợp sử dụng cần những gì.

Một bộ điều hợp triển khai cổng tồn kho có thể chứa chi tiết giao tiếp:

```ts
class HttpInventoryAdapter implements InventoryPort {
  constructor(private readonly client: InventoryHttpClient) {}

  reserve(productId: string, quantity: number) {
    return this.client.post<ReservationResult>("/reservations", {
      productId,
      quantity,
    });
  }
}
```

Ở điểm khởi tạo ứng dụng, các thành phần cụ thể được nối với nhau:

```ts
const placeOrder = new PlaceOrder(
  new HttpInventoryAdapter(inventoryHttpClient),
  new SqlOrderRepository(database),
);
```

Việc nối phụ thuộc được tập trung ở một nơi. Khi cần thay adapter bằng bản giả lập trong kiểm thử hoặc bằng một cách triển khai khác, phần nghiệp vụ không cần sửa. Đồng thời, người đọc vẫn có thể lần từ controller đến `PlaceOrder`, rồi từ các cổng đến adapter được cấu hình.

Ví dụ này tập trung vào khả năng đọc luồng chính. Trong hệ thống thực tế, giữ hàng tồn kho và lưu đơn hàng có thể là hai thao tác ở hai ranh giới khác nhau. Cần xác định cách xử lý khi giữ hàng thành công nhưng lưu đơn thất bại, chẳng hạn thao tác giải phóng giữ hàng, cơ chế thử lại có kiểm soát hoặc quy trình đối soát. Không nên giấu các tình huống lỗi phân tán trong một lớp tiện ích chung; hãy thể hiện chính sách phục hồi ở nơi có đủ ngữ cảnh nghiệp vụ.

## Cách giữ nhiều lớp trừu tượng vẫn dễ hiểu

### Đặt tên theo ý nghĩa nghiệp vụ

Tên như `PlaceOrder`, `ReserveInventory` hoặc `CalculateShippingFee` cho người đọc biết thành phần chịu trách nhiệm về việc gì. Tên như `BaseProcessor`, `GenericManager` hoặc `CommonHelper` thường không cho biết lý do tồn tại. Nếu không thể mô tả một lớp bằng một câu cụ thể, hãy xem lại phạm vi và tên của nó.

### Giữ luồng điều phối ở một nơi dễ tìm

Trường hợp sử dụng nên cho thấy thứ tự các bước nghiệp vụ và những nhánh quyết định quan trọng. Có thể chuyển thuật toán chi tiết vào một đối tượng chuyên trách, nhưng đừng phân tán toàn bộ luồng qua chuỗi callback, registry hoặc các hook khó lần theo nếu không có lợi ích rõ ràng.

### Thể hiện phụ thuộc một cách tường minh

Constructor injection hoặc tham số hàm giúp người đọc nhìn thấy thành phần cần những cộng tác viên nào. Service locator toàn cục, truy cập trạng thái ẩn hoặc tự khởi tạo hạ tầng bên trong lớp nghiệp vụ làm cho phụ thuộc khó nhận diện và khó thay thế.

### Giữ hợp đồng nhỏ và đúng nhu cầu

Một interface nên mô tả những thao tác mà bên gọi thực sự cần. Không nên đưa toàn bộ API của một thư viện hoặc một repository lớn vào hợp đồng nghiệp vụ nếu trường hợp sử dụng chỉ cần một thao tác. Hợp đồng nhỏ giúp việc đọc, giả lập và kiểm thử ranh giới dễ hơn.

### Để chi tiết kỹ thuật ở gần nơi triển khai

Việc ánh xạ HTTP status, câu SQL, cấu hình retry hoặc định dạng thông điệp nên nằm trong adapter hoặc thành phần hạ tầng phù hợp. Lớp nghiệp vụ chỉ nên biết kết quả có ý nghĩa với nó, chẳng hạn `INSUFFICIENT_STOCK` hoặc `PAYMENT_DECLINED`, thay vì mã lỗi riêng của một thư viện.

### Làm cho đường đi có thể truy vết

Tổ chức thư mục và module theo trách nhiệm, giữ tên hợp đồng nhất quán, và đặt cấu hình nối phụ thuộc ở vị trí dễ tìm. Với hệ thống có nhiều bước bất đồng bộ, log và trace nên mang định danh tương quan xuyên suốt để người vận hành theo dõi được cùng một yêu cầu qua các thành phần.

## Nhận diện trừu tượng quá mức

| Dấu hiệu | Vì sao gây khó đọc | Cách xem xét lại |
| --- | --- | --- |
| Nhiều lớp chỉ chuyển tiếp tham số | Người đọc phải mở nhiều file mà không học thêm được quy tắc nào | Gộp lớp nếu chúng không tạo ranh giới hoặc trách nhiệm riêng |
| Interface phản chiếu từng phương thức của một implementation duy nhất | Hợp đồng bị định hình bởi chi tiết hiện tại, không phải nhu cầu của bên gọi | Đặt interface theo nhu cầu nghiệp vụ và điểm thay đổi thực tế |
| Tên lớp quá chung | Không thể đoán vai trò từ tên và chữ ký | Dùng tên theo hành động hoặc khái niệm miền nghiệp vụ |
| Logic nghiệp vụ nằm rải rác trong adapter | Khó biết nơi nào quyết định hành vi | Đưa chính sách về mô hình nghiệp vụ hoặc trường hợp sử dụng phù hợp |
| Một thao tác đơn giản cần cấu hình qua nhiều registry | Khó tìm nơi các thành phần được kết nối | Tập trung wiring và làm cấu hình dễ dò tìm |
| Mọi thứ đều được bọc qua một framework nội bộ | Người đọc phải hiểu framework trước khi hiểu nghiệp vụ | Giữ cơ chế chung ở mức vừa đủ và cho phép đọc luồng cụ thể trực tiếp |

Không nên dùng số lượng lớp làm chỉ tiêu cứng. Một luồng có nhiều adapter vì phải tích hợp nhiều hệ thống bên ngoài có thể hợp lý; một luồng chỉ có hai lớp nhưng phụ thuộc ngầm và trách nhiệm lẫn lộn vẫn có thể khó bảo trì.

## Đánh đổi giữa đơn giản và khả năng thay đổi

| Lựa chọn | Lợi ích | Chi phí hoặc rủi ro |
| --- | --- | --- |
| Gọi trực tiếp implementation | Ít bước, dễ đọc trong trường hợp nhỏ | Nghiệp vụ dễ phụ thuộc công nghệ và khó thay thế khi có thay đổi |
| Thêm interface và adapter tại ranh giới thay đổi | Cô lập công nghệ, dễ kiểm thử hợp đồng | Tăng số thành phần cần điều hướng và duy trì |
| Tạo framework hoặc lớp tổng quát dùng chung | Có thể chuẩn hóa nhiều luồng lặp lại | Dễ che khuất khác biệt nghiệp vụ và tăng chi phí học framework |
| Dùng nhiều lớp điều phối lồng nhau | Có thể chia nhỏ trách nhiệm phức tạp | Khó nhìn thấy thứ tự, nhánh lỗi và nơi ra quyết định |

Một nguyên tắc thực tế là bắt đầu với cấu trúc đơn giản, sau đó tạo trừu tượng khi có bằng chứng về một ranh giới cần bảo vệ: nhiều implementation thực sự, một công nghệ dễ thay đổi, một chính sách dùng chung có ý nghĩa, hoặc nhu cầu kiểm thử độc lập. Khi thêm lớp, hãy kiểm tra xem người đọc có hiểu rõ hơn trách nhiệm và hợp đồng hay không.

## Kiểm tra khả năng đọc hiểu trước khi hoàn tất thiết kế

Trước khi chấp nhận một cấu trúc có nhiều lớp trừu tượng, hãy tự trả lời:

1. Từ điểm vào, có thể xác định nhanh trường hợp sử dụng đang thực hiện không?
2. Quy tắc nghiệp vụ và các nhánh quyết định quan trọng có nằm ở nơi dễ tìm không?
3. Mỗi interface có mô tả một nhu cầu ổn định của bên gọi không?
4. Người đọc có thể xác định phụ thuộc được nối ở đâu và implementation nào đang được sử dụng không?
5. Mỗi lớp bổ sung có trách nhiệm, chính sách hoặc ranh giới thay đổi riêng không?
6. Có thể kiểm thử trường hợp sử dụng bằng các phụ thuộc giả lập mà không cần khởi tạo hạ tầng thật không?
7. Khi một thao tác thất bại, nơi xử lý lỗi và phục hồi có rõ ràng không?

Nếu câu trả lời chưa rõ, hãy đơn giản hóa tên, hợp đồng, vị trí điều phối hoặc số bước chuyển tiếp rồi đánh giá lại. Một thiết kế liên kết lỏng có giá trị khi nó bảo vệ được những quyết định dễ thay đổi mà vẫn giúp người đọc hiểu nhanh luồng nghiệp vụ. Trừu tượng nên làm rõ ranh giới và trách nhiệm; nếu nó chỉ làm đường đi dài hơn, cần xem xét lại lý do tồn tại của nó.
