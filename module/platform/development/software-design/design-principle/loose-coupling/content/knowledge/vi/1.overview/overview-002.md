# Liên kết (coupling) thể hiện sự phụ thuộc giữa các phần như thế nào

Khi một thay đổi nhỏ trong một lớp buộc nhiều lớp khác phải sửa theo, hệ thống đang có dấu hiệu liên kết chặt. Chẳng hạn, thay cách lưu đơn hàng khiến cả quy trình thanh toán, gửi thông báo và báo cáo phải thay đổi dù nghiệp vụ của chúng không đổi. Để thiết kế thành phần dễ bảo trì, trước hết cần hiểu các phần phụ thuộc vào nhau ở đâu, phụ thuộc vào điều gì và sự phụ thuộc đó truyền tác động thay đổi đi xa đến mức nào.

Trong thiết kế phần mềm, **coupling (liên kết)** mô tả mức độ một thành phần cần biết hoặc dựa vào thành phần khác để hoàn thành công việc. Thành phần có thể là hàm, lớp, module, dịch vụ hoặc hệ thống bên ngoài. Phần mềm cần các thành phần cộng tác, vì vậy không thể loại bỏ mọi phụ thuộc. Mục tiêu của thiết kế liên kết lỏng là giới hạn phụ thuộc vào những hợp đồng cần thiết, ổn định và có phạm vi rõ ràng.

## 1. Nhận diện một quan hệ phụ thuộc

Giả sử **CheckoutService** xử lý thanh toán và lưu đơn hàng. Nó có thể phụ thuộc vào một kho lưu trữ đơn hàng (**OrderRepository**). Quan hệ này trở thành vấn đề khi **CheckoutService** phải biết kho lưu trữ dùng cơ sở dữ liệu nào, bảng có tên gì, câu lệnh lưu được xây dựng ra sao hoặc phải tự khởi tạo kết nối như thế nào.

Một phụ thuộc thường có một số khía cạnh:

- **Hướng phụ thuộc:** thành phần nào gọi, tạo hoặc đọc dữ liệu của thành phần nào? Phụ thuộc một chiều thường dễ lần theo hơn các quan hệ gọi qua lại.
- **Phạm vi phụ thuộc:** một thành phần chỉ biết một thao tác công khai hay phải biết nhiều lớp, cấu trúc dữ liệu và chi tiết triển khai?
- **Độ ổn định:** thành phần phụ thuộc vào hợp đồng ít thay đổi hay vào chi tiết thường xuyên thay đổi?
- **Mức độ ràng buộc:** hai bên chỉ cần thống nhất kết quả hay còn phải tuân theo thứ tự gọi, trạng thái ẩn, thời gian hoặc định dạng cụ thể?
- **Khả năng thay thế và kiểm thử:** có thể thay một thành phần bằng triển khai khác hoặc đối tượng giả mà không phải sửa thành phần sử dụng hay không?

Số lượng lời gọi tự nó chưa đủ để kết luận coupling cao hay thấp. Một module có thể gọi một API ổn định nhiều lần mà vẫn ít phụ thuộc vào cách API đó được triển khai. Ngược lại, chỉ một lần truy cập trực tiếp vào trạng thái nội bộ của module khác cũng có thể tạo ra phụ thuộc rất mong manh.

## 2. Những dạng phụ thuộc thường gặp

Các dạng dưới đây là cách phân tích thực tế, không phải một hệ phân loại duy nhất áp dụng cho mọi ngôn ngữ hay kiến trúc.

| Dạng phụ thuộc | Biểu hiện | Tác động khi thay đổi |
|---|---|---|
| Phụ thuộc triển khai | Tạo trực tiếp lớp cụ thể, gọi phương thức đặc thù của thư viện hoặc cơ sở dữ liệu | Đổi công nghệ hoặc cách triển khai có thể buộc bên sử dụng sửa theo |
| Phụ thuộc cấu trúc dữ liệu | Đọc trực tiếp trường nội bộ, chia sẻ đối tượng có thể thay đổi hoặc dựa vào cấu trúc bảng | Thay đổi biểu diễn dữ liệu lan sang nhiều nơi |
| Phụ thuộc điều khiển và thứ tự | Phải gọi initialize() trước save(), hoặc truyền cờ để điều khiển hành vi ẩn | Sai thứ tự hoặc trạng thái làm hành vi khó dự đoán |
| Phụ thuộc trạng thái dùng chung | Nhiều thành phần đọc và ghi biến toàn cục, singleton có thể thay đổi | Khó xác định thành phần nào gây ra trạng thái sai; kiểm thử dễ ảnh hưởng lẫn nhau |
| Phụ thuộc hợp đồng | Hai bên thống nhất tên thao tác, kiểu dữ liệu, ý nghĩa kết quả và lỗi | Đây là phụ thuộc cần thiết; rủi ro được giới hạn nếu hợp đồng nhỏ và ổn định |

Hãy phân biệt **phụ thuộc vào hợp đồng** với **phụ thuộc vào chi tiết triển khai**. Một dịch vụ đặt hàng cần biết rằng thao tác lưu đơn hàng có thể thành công hoặc thất bại. Nó thường không cần biết thao tác đó dùng SQL, ghi vào tệp hay gửi yêu cầu đến một dịch vụ lưu trữ từ xa.

Hợp đồng cũng có thể chứa các giả định ngầm. Ví dụ, phương thức save() có thể trả về ngay trước khi dữ liệu được lưu bền vững, hoặc chỉ hoàn tất sau khi giao dịch được xác nhận. Nếu bên gọi dựa vào giả định sai, hai thành phần vẫn liên kết chặt về mặt ngữ nghĩa dù chữ ký phương thức rất nhỏ. Vì vậy, hợp đồng cần mô tả cả ý nghĩa và điều kiện thực thi, không chỉ tên hàm và kiểu tham số.

## 3. So sánh liên kết chặt và liên kết lỏng

Ví dụ dưới đây dùng TypeScript. Ở phiên bản đầu, **CheckoutService** tự tạo một kho lưu trữ SQL cụ thể và gọi thao tác gắn với cách lưu trữ:

~~~ts
class CheckoutService {
  private readonly orders = new SqlOrderRepository();

  async checkout(order: Order): Promise<void> {
    await this.orders.insertIntoOrdersTable(order);
  }
}
~~~

Lớp này đang chịu trách nhiệm xử lý thanh toán, lựa chọn triển khai lưu trữ và khởi tạo phụ thuộc. Nếu đổi sang một kho lưu trữ khác, thay cách khởi tạo kết nối hoặc đổi tên thao tác theo chi tiết SQL, mã của **CheckoutService** cũng phải thay đổi. Việc kiểm thử riêng nghiệp vụ thanh toán còn khó hơn vì lớp tự tạo phụ thuộc thật.

Có thể đặt một hợp đồng nhỏ ở ranh giới giữa nghiệp vụ và lưu trữ:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

Một triển khai SQL đáp ứng hợp đồng đó:

~~~ts
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly database: SqlDatabase) {}

  async save(order: Order): Promise<void> {
    // Chuyển Order thành câu lệnh phù hợp với cơ sở dữ liệu.
    await this.database.insertOrder(order);
  }
}

const checkout = new CheckoutService(
  new SqlOrderRepository(database)
);
~~~

**CheckoutService** chỉ dựa vào khả năng lưu một đơn hàng. Phần khởi tạo ở điểm lắp ráp ứng dụng (composition root) chọn triển khai cụ thể và truyền nó vào. Khi cần thay cơ sở dữ liệu, có thể cung cấp một lớp khác thực hiện **OrderRepository**; nghiệp vụ thanh toán không cần biết chi tiết thay thế đó, miễn là triển khai mới giữ đúng ý nghĩa hợp đồng.

Trong kiểm thử đơn vị, có thể truyền một đối tượng giả:

~~~ts
const savedOrders: Order[] = [];

const fakeRepository: OrderRepository = {
  async save(order) {
    savedOrders.push(order);
  }
};

const checkout = new CheckoutService(fakeRepository);
await checkout.checkout(sampleOrder);

// Kiểm tra savedOrders có sampleOrder.
~~~

Đối tượng giả giúp kiểm tra hành vi của **CheckoutService** mà không cần kết nối cơ sở dữ liệu. Kiểm thử này xác nhận cách lớp sử dụng hợp đồng; nó không chứng minh triển khai SQL lưu dữ liệu đúng. Phần triển khai SQL vẫn cần kiểm thử tích hợp hoặc kiểm thử hợp đồng riêng.

## 4. Các nguyên tắc giúp giảm phụ thuộc không cần thiết

### Đóng gói chi tiết bên trong (encapsulation)

Đóng gói giữ trạng thái và cách thực hiện bên trong một ranh giới, đồng thời cung cấp các thao tác công khai có ý nghĩa. Thành phần sử dụng nên yêu cầu một hành động như save(order) thay vì tự đọc cấu trúc bảng, sửa từng trường nội bộ hoặc điều khiển nhiều bước triển khai.

Một ranh giới đóng gói tốt có các đặc điểm:

- Trạng thái nội bộ được bảo vệ khỏi việc sửa tùy tiện.
- API công khai chỉ chứa thao tác và dữ liệu cần cho cộng tác.
- Thay đổi cách biểu diễn bên trong không buộc bên gọi thay đổi.
- Quy tắc bất biến được duy trì tại nơi sở hữu dữ liệu hoặc nghiệp vụ đó.

Đóng gói không tự động tạo ra liên kết lỏng. Nếu API công khai để lộ quá nhiều chi tiết, bên gọi vẫn phụ thuộc chặt dù các trường đã được khai báo là public hay private theo đúng cú pháp ngôn ngữ.

### Đảo ngược phụ thuộc (Dependency Inversion)

Dependency Inversion khuyến khích chính sách nghiệp vụ cấp cao và chi tiết kỹ thuật cấp thấp cùng phụ thuộc vào một abstraction phù hợp. Abstraction diễn tả điều nghiệp vụ cần, còn adapter hoặc triển khai cụ thể đáp ứng hợp đồng đó.

Trong ví dụ trên, **CheckoutService** là phần nghiệp vụ cấp cao; **SqlOrderRepository** là chi tiết lưu trữ. Hợp đồng **OrderRepository** xác định khả năng nghiệp vụ cần dùng. Nhờ vậy, thay đổi ở cơ sở dữ liệu ít có lý do lan vào quy trình thanh toán.

Đảo ngược phụ thuộc không có nghĩa là tạo interface cho mọi lớp. Abstraction hữu ích khi nó bảo vệ một ranh giới có khả năng thay đổi, tách chính sách khỏi hạ tầng hoặc tạo điểm cộng tác cần kiểm thử. Một lớp nhỏ, ổn định và chỉ có một triển khai ít biến động có thể không cần thêm một tầng abstraction.

### Tiêm phụ thuộc (Dependency Injection)

Dependency Injection là cách cung cấp đối tượng cộng tác từ bên ngoài thay vì để thành phần tự tìm hoặc tự tạo chúng. Constructor injection thường dễ đọc vì danh sách tham số cho thấy rõ một lớp cần gì:

~~~ts
class NotificationService {
  constructor(
    private readonly sender: MessageSender,
    private readonly clock: Clock
  ) {}
}
~~~

Khi khởi tạo, ứng dụng truyền **MessageSender** và **Clock** phù hợp. Trong kiểm thử có thể truyền đối tượng giả; khi chạy thật có thể truyền adapter gửi tin và đồng hồ hệ thống.

Một container DI có thể hỗ trợ tạo và quản lý vòng đời đối tượng, nhưng nên được cấu hình tại điểm lắp ráp ứng dụng. Nếu mọi lớp tự truy cập một service locator hoặc singleton toàn cục để lấy phụ thuộc, các yêu cầu cộng tác sẽ bị che khuất và khó kiểm thử hơn.

### Thiết kế hợp đồng rõ ràng

Hợp đồng cộng tác nên làm rõ:

- **Năng lực:** bên cung cấp cam kết thực hiện thao tác nào?
- **Dữ liệu:** trường nào bắt buộc, định dạng và đơn vị được hiểu ra sao?
- **Kết quả và lỗi:** điều kiện thành công, lỗi có thể gặp và cách bên gọi xử lý?
- **Thời gian:** thao tác đồng bộ hay bất đồng bộ, có giới hạn thời gian chờ hay không?
- **Giao dịch và tính lặp:** dữ liệu được xác nhận khi nào, gọi lại có gây tác dụng phụ lặp hay không?
- **Tương thích:** thay đổi nào giữ tương thích với bên sử dụng hiện tại?

Một abstraction có quá nhiều phương thức, tham số tùy chọn và cờ điều khiển có thể chỉ chuyển sự phức tạp sang một interface. Hợp đồng tốt tập trung vào nhu cầu thật của bên sử dụng và tránh phơi bày chi tiết riêng của bên cung cấp.

## 5. Liên kết trong hệ thống dịch vụ và qua thông điệp

Trong kiến trúc nhiều dịch vụ, gọi HTTP hoặc gửi thông điệp có thể tạo ranh giới triển khai rõ hơn. Tuy nhiên, giao tiếp qua mạng vẫn tạo phụ thuộc: hai bên phải thống nhất schema, ý nghĩa trường, xác thực, lỗi, phiên bản và hành vi khi bên kia không sẵn sàng.

Thông điệp sự kiện có thể giảm việc bên phát sự kiện biết trực tiếp bên nhận. Ví dụ, dịch vụ đơn hàng phát **OrderPlaced**; dịch vụ thông báo đăng ký sự kiện đó để gửi email. Bên phát không cần gọi trực tiếp dịch vụ thông báo. Dù vậy, schema sự kiện, quy tắc giao nhận, thứ tự xử lý, retry và xử lý trùng lặp vẫn là một phần của hợp đồng. Giao tiếp bất đồng bộ còn có thể khiến dữ liệu ở các dịch vụ cập nhật lệch thời điểm.

Vì vậy, chọn lời gọi trực tiếp hay sự kiện dựa trên yêu cầu nghiệp vụ và vận hành. Thêm hàng đợi hoặc tách dịch vụ chỉ để giảm số lời gọi có thể làm hệ thống khó theo dõi hơn nếu chưa có nhu cầu về tính độc lập, tải hoặc thời gian xử lý.

## 6. Đánh giá và kiểm thử ranh giới

Có thể đánh giá một quan hệ phụ thuộc bằng cách đặt câu hỏi về một thay đổi cụ thể:

1. Nếu thay cơ sở dữ liệu, thư viện hoặc nhà cung cấp, những module nào phải sửa?
2. Nếu thay cấu trúc dữ liệu nội bộ, có thành phần bên ngoài nào đang dựa vào cấu trúc đó?
3. Bên sử dụng có phải biết thứ tự gọi hoặc trạng thái ẩn để dùng API đúng không?
4. Có thể thay triển khai bằng một đối tượng giả trong kiểm thử mà không sửa mã nghiệp vụ không?
5. Nếu hợp đồng thay đổi, có thể xác định rõ các bên bị ảnh hưởng và cách chuyển đổi không?

Kiểm thử nên bao phủ cả hai phía của ranh giới:

- **Kiểm thử đơn vị:** dùng fake hoặc stub để kiểm tra nghiệp vụ của bên sử dụng độc lập với hạ tầng.
- **Kiểm thử hợp đồng:** xác nhận adapter thực hiện đúng giao diện và ngữ nghĩa mà bên sử dụng trông đợi.
- **Kiểm thử tích hợp:** xác nhận các thành phần thật kết nối được, xử lý lỗi và dữ liệu đúng trong môi trường gần thực tế.

Kiểm thử với mock quá chi tiết có thể vô tình khóa chặt cách triển khai nội bộ. Hãy ưu tiên kiểm tra kết quả và hành vi được hợp đồng cam kết. Với hợp đồng liên dịch vụ, kiểm thử schema và khả năng tương thích giữa phiên bản giúp phát hiện sớm thay đổi có thể làm hỏng bên tiêu thụ.

## 7. Quy trình thực hành khi một module đang liên kết chặt

Khi nhận thấy một thay đổi đang lan qua nhiều phần, hãy thực hiện theo trình tự:

1. **Lần theo thay đổi:** xác định thành phần khởi phát, các thành phần bị ảnh hưởng và giả định đang được chia sẻ.
2. **Tìm phần dễ biến động:** ví dụ cơ sở dữ liệu, nhà cung cấp bên ngoài, định dạng tệp hoặc quy tắc giao tiếp.
3. **Chọn ranh giới:** giữ trách nhiệm và dữ liệu thuộc về một thành phần; để phần khác cộng tác qua API có ý nghĩa.
4. **Thu nhỏ hợp đồng:** chỉ công khai thao tác, dữ liệu và cam kết cần thiết.
5. **Đưa phụ thuộc từ bên ngoài vào:** dùng constructor hoặc cơ chế DI của ứng dụng để chọn triển khai.
6. **Kiểm thử hai phía:** kiểm tra nghiệp vụ qua fake, rồi kiểm tra adapter với hợp đồng và hạ tầng thật.
7. **Theo dõi chi phí:** nếu abstraction khiến việc đọc mã, điều phối hoặc xử lý lỗi phức tạp hơn lợi ích nó đem lại, hãy xem lại ranh giới.

Một thiết kế có liên kết lỏng thường kết hợp với tính gắn kết cao (high cohesion): mỗi thành phần tập trung vào một nhóm trách nhiệm liên quan, còn các thành phần cộng tác qua hợp đồng vừa đủ. Tách một module thành quá nhiều phần nhỏ có thể tăng số ranh giới phải quản lý mà không làm giảm tác động thay đổi.

## Kết luận

Coupling cho biết các phần của hệ thống phụ thuộc vào nhau đến mức nào và phụ thuộc vào những giả định gì. Liên kết trở nên khó quản lý khi một thành phần phải biết chi tiết triển khai, cấu trúc nội bộ, trạng thái dùng chung hoặc trình tự ẩn của thành phần khác. Đóng gói, hợp đồng nhỏ và rõ nghĩa, Dependency Inversion, Dependency Injection cùng kiểm thử ranh giới giúp giới hạn những giả định đó. Kết quả mong muốn là khi một chi tiết thay đổi, tác động được giữ trong phần sở hữu chi tiết ấy và các bên cộng tác tiếp tục hoạt động theo hợp đồng đã thống nhất.
