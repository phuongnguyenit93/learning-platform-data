# Xác định bên cung cấp và bên sử dụng của từng hợp đồng

Khi một thay đổi trong module A làm module B, C và D phải sửa theo, câu hỏi đầu tiên cần đặt ra là: các module đó đang cộng tác qua hợp đồng nào, ai cung cấp hợp đồng và ai đang sử dụng nó? Nếu không xác định được các vai trò này, nhóm phát triển dễ bỏ sót một bên phụ thuộc, đánh giá thấp phạm vi ảnh hưởng hoặc thay đổi giao diện mà không biết ai sẽ bị tác động.

Trong thiết kế thành phần liên kết lỏng, **hợp đồng (contract)** là tập hợp cam kết mà các bên cộng tác cùng hiểu và tuân theo. Hợp đồng có thể là một interface trong mã nguồn, API HTTP, cấu trúc sự kiện, schema dữ liệu, callback, giao thức hoặc định dạng tệp. Hợp đồng xác định cách một bên yêu cầu năng lực và cách bên kia đáp ứng yêu cầu đó. Để phân tích tác động thay đổi, cần nhận diện rõ **bên cung cấp (provider)**, **bên sử dụng (consumer)** và hợp đồng cụ thể nối hai bên.

## 1. Phân biệt bên cung cấp, bên sử dụng và hợp đồng

Bên cung cấp là thành phần sở hữu hoặc thực hiện một năng lực được công bố qua hợp đồng. Bên sử dụng là thành phần dựa vào năng lực hoặc thông tin được công bố đó để hoàn thành công việc của mình.

Ví dụ, dịch vụ đơn hàng cần lưu đơn. Một module lưu trữ cung cấp thao tác lưu đơn hàng qua interface; dịch vụ đơn hàng gọi thao tác đó. Trong quan hệ này:

- **Bên cung cấp:** module lưu trữ, chịu trách nhiệm thực hiện cam kết lưu đơn.
- **Bên sử dụng:** dịch vụ đơn hàng, dựa vào thao tác lưu được công bố.
- **Hợp đồng:** các thao tác, kiểu dữ liệu, kết quả, lỗi và ngữ nghĩa mà hai bên thống nhất.

Vai trò được xác định theo từng hợp đồng, không phải một nhãn cố định gắn với toàn bộ module. Một module có thể là bên sử dụng hợp đồng này và đồng thời là bên cung cấp hợp đồng khác. Chẳng hạn, dịch vụ đơn hàng sử dụng kho lưu trữ để lưu dữ liệu, nhưng lại cung cấp API tra cứu đơn cho giao diện người dùng.

~~~text
Giao diện người dùng
       |
       | sử dụng API tra cứu đơn
       v
Dịch vụ đơn hàng
       |
       | sử dụng hợp đồng lưu đơn
       v
Module lưu trữ
~~~

Sơ đồ thể hiện hai quan hệ riêng:

1. Dịch vụ đơn hàng cung cấp API tra cứu cho giao diện người dùng.
2. Module lưu trữ cung cấp năng lực lưu đơn cho dịch vụ đơn hàng.

Không nên suy ra rằng một thành phần luôn là provider chỉ vì nó nằm ở tầng dưới, hoặc luôn là consumer vì nó nằm ở tầng trên. Hãy xét từng hợp đồng và xác định thành phần nào đưa ra cam kết, thành phần nào dựa vào cam kết đó.

## 2. Nhận diện hợp đồng trong hệ thống

Không phải hợp đồng nào cũng được khai báo bằng từ khóa interface. Nhiều phụ thuộc tồn tại qua các hình thức giao tiếp khác nhau.

| Hình thức hợp đồng | Bên cung cấp thường là | Bên sử dụng thường là | Điều cần nhận diện |
|---|---|---|---|
| Interface hoặc thư viện | Module định nghĩa và triển khai năng lực | Lớp hoặc module gọi interface | Phương thức, kiểu dữ liệu, ngoại lệ và ngữ nghĩa |
| API HTTP hoặc RPC | Dịch vụ nhận và xử lý yêu cầu | Dịch vụ hoặc ứng dụng gửi yêu cầu | Endpoint, phương thức, schema, mã lỗi, xác thực và phiên bản |
| Sự kiện hoặc thông điệp | Thành phần phát sự kiện hoặc gửi thông điệp | Thành phần đăng ký, nhận và xử lý | Tên sự kiện, schema, ý nghĩa, thời điểm phát và quy tắc giao nhận |
| Schema dữ liệu | Thành phần sở hữu dữ liệu và công bố cấu trúc | Thành phần đọc, ghi hoặc chuyển đổi dữ liệu | Trường, kiểu, ràng buộc, đơn vị, quan hệ và quy tắc tương thích |
| Callback hoặc plugin hook | Thành phần gọi callback hoặc định nghĩa điểm mở rộng | Thành phần đăng ký hàm xử lý | Khi nào callback được gọi, dữ liệu truyền vào và kết quả mong đợi |
| Tệp trao đổi hoặc giao thức | Thành phần tạo tệp hoặc gửi dữ liệu | Thành phần đọc tệp hoặc nhận dữ liệu | Định dạng, encoding, quy ước tên, thứ tự và cách báo lỗi |

Cần chú ý đến hướng giao tiếp. Với một API HTTP, dịch vụ nhận yêu cầu thường là provider và ứng dụng gửi yêu cầu là consumer. Với sự kiện, dịch vụ phát sự kiện cung cấp thông tin cho các subscriber. Tuy nhiên, một consumer của sự kiện cũng có thể cung cấp một API khác cho thành phần khác. Vì vậy, hướng của từng hợp đồng phải được ghi nhận riêng.

Một số hệ thống có hợp đồng hai chiều. Ví dụ, hai dịch vụ gọi API của nhau hoặc một giao thức có yêu cầu và phản hồi. Khi đó, hãy tách các năng lực và cam kết theo từng hướng hoặc ghi rõ hợp đồng có các vai trò tương hỗ. Tránh gộp mọi thứ thành một đường phụ thuộc không có chủ thể.

## 3. Xác định provider và consumer từ mã nguồn

Khi phân tích một module, có thể bắt đầu từ điểm công khai rồi lần theo nơi định nghĩa và nơi sử dụng.

**Tìm điểm công khai.** Xác định interface, public method, endpoint, event schema, callback, kiểu dữ liệu được export hoặc tài liệu giao tiếp. Đây là ứng viên của hợp đồng. Không phải mọi hàm public đều là hợp đồng liên module; cần xác định có thành phần độc lập nào thực sự dựa vào nó hay không.

**Tìm nơi thực hiện cam kết.** Theo dõi nơi triển khai phương thức, xử lý endpoint, phát sự kiện hoặc tạo dữ liệu. Thành phần sở hữu hành vi và có trách nhiệm giữ cam kết thường là provider.

**Tìm nơi dựa vào cam kết.** Tìm các lệnh gọi, đăng ký sự kiện, import, truy vấn hoặc bộ phân tích dữ liệu. Các thành phần này là consumer của hợp đồng tương ứng.

**Ghi nhận đường phụ thuộc thực tế.** Xem cả cấu hình lắp ráp, dependency injection, đăng ký handler và định tuyến. Một lớp có thể không tạo trực tiếp provider nhưng vẫn sử dụng nó thông qua interface hoặc container DI.

Ví dụ với một hợp đồng lưu đơn hàng:

~~~ts
export interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}

export class SqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    // Lưu đơn hàng bằng cơ sở dữ liệu SQL.
  }

  async findById(id: string): Promise<Order | null> {
    // Đọc đơn hàng từ cơ sở dữ liệu SQL.
    return null;
  }
}

export class OrderService {
  constructor(private readonly orders: OrderRepository) {}

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

Trong ví dụ:

- **OrderRepository** là hợp đồng.
- **SqlOrderRepository** là một provider cụ thể, thực hiện hợp đồng.
- **OrderService** là consumer, phụ thuộc vào hợp đồng để lưu đơn.
- **OrderService** không cần biết cách provider truy cập cơ sở dữ liệu.

Có thể có nhiều provider cho cùng một hợp đồng, chẳng hạn triển khai SQL trong môi trường thật và fake repository trong kiểm thử. Khi đó, phải phân biệt provider theo môi trường hoặc cấu hình đang xét. Không ghi rằng hợp đồng chỉ có một provider nếu hệ thống cho phép nhiều triển khai.

## 4. Ghi nhận hợp đồng ở mức đủ chi tiết

Chỉ ghi tên hai module là chưa đủ để đánh giá tác động. Một hợp đồng cần được mô tả theo những cam kết mà consumer dựa vào và provider phải duy trì.

| Thành phần mô tả | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Danh tính | Hợp đồng nào đang được xem xét? | OrderRepository v1 |
| Provider | Thành phần nào sở hữu và thực hiện cam kết? | SqlOrderRepository |
| Consumer | Thành phần nào dựa vào cam kết? | OrderService |
| Năng lực | Consumer có thể yêu cầu điều gì? | Lưu đơn, tìm đơn theo mã |
| Dữ liệu | Dữ liệu có cấu trúc và ý nghĩa ra sao? | Order có id, items, total |
| Kết quả | Thành công được biểu thị thế nào? | Promise hoàn tất sau khi thao tác được xác nhận |
| Lỗi | Trường hợp thất bại được biểu diễn ra sao? | Lỗi kết nối, dữ liệu không hợp lệ |
| Thời gian và thứ tự | Có cam kết về đồng bộ, thứ tự hoặc thời hạn không? | Hoàn tất bất đồng bộ |
| Tính nhất quán | Dữ liệu có được đọc lại ngay sau khi ghi không? | Đọc được sau khi giao dịch commit |
| Phiên bản | Thay đổi nào tương thích? | Trường mới có giá trị mặc định |
| Chủ sở hữu | Ai quyết định và thông báo thay đổi? | Nhóm phụ trách lưu trữ |

Đặc biệt, cần ghi ngữ nghĩa chứ không chỉ chữ ký. Hai phương thức có cùng tên và kiểu trả về vẫn có thể không tương thích nếu thay đổi thời điểm hoàn tất, thứ tự xử lý, cách xử lý lỗi hoặc ý nghĩa dữ liệu.

Ví dụ, hợp đồng chỉ nói thao tác save trả về Promise<void> chưa làm rõ khi nào thao tác được coi là thành công. Provider có thể hoàn tất Promise ngay sau khi đưa dữ liệu vào bộ đệm, trong khi consumer hiểu rằng dữ liệu đã được lưu bền vững. Sự khác biệt này là một phụ thuộc ngữ nghĩa cần được ghi nhận.

## 5. Lập bản đồ quan hệ provider-consumer

Sau khi xác định các hợp đồng, hãy lập bảng để nhìn thấy các bên bị ảnh hưởng khi một hợp đồng thay đổi.

Ví dụ:

| Hợp đồng | Provider | Consumer | Năng lực hoặc dữ liệu |
|---|---|---|---|
| OrderRepository | Module lưu trữ | OrderService | Lưu và tìm đơn hàng |
| OrderQueryApi | OrderService | Web application | Tra cứu trạng thái đơn |
| OrderPlaced event | OrderService | NotificationService | Thông báo đơn mới |
| CustomerProfile schema | Customer module | OrderService, SupportService | Thông tin khách hàng dùng chung |

Bảng này cho thấy một provider có thể có nhiều consumer. Nếu CustomerProfile schema đổi tên trường, cả OrderService và SupportService có thể bị ảnh hưởng. Chỉ tìm consumer trực tiếp đầu tiên có thể bỏ sót các thành phần phụ thuộc qua adapter, thư viện hoặc luồng dữ liệu trung gian.

Có thể biểu diễn quan hệ bằng đồ thị có hướng. Mỗi cạnh nên gắn tên hợp đồng, còn nút là thành phần. Hướng cạnh có thể được quy ước từ consumer đến provider để biểu thị hướng phụ thuộc:

~~~text
Web application --[OrderQueryApi]--> OrderService
OrderService    --[OrderRepository]--> Storage module
NotificationService --[OrderPlaced]--> OrderService
OrderService    --[CustomerProfile]--> Customer module
SupportService  --[CustomerProfile]--> Customer module
~~~

Trong ví dụ, NotificationService tiêu thụ sự kiện OrderPlaced. Nếu sơ đồ biểu diễn luồng dữ liệu phát từ provider sang consumer thay vì hướng phụ thuộc, cần ghi rõ quy ước. Dùng nhất quán một quy ước giúp người đọc không nhầm chiều gọi với chiều dữ liệu.

Khi một provider thay đổi, hãy tìm tất cả consumer trực tiếp và sau đó lần theo các hợp đồng phụ thuộc tiếp theo. Đây là cơ sở để xây dựng danh sách tác động. Không nên mặc định rằng mọi consumer đều phải sửa; mức ảnh hưởng phụ thuộc vào phần cam kết thực sự thay đổi và cách mỗi consumer sử dụng nó.

## 6. Phân biệt quyền sở hữu hợp đồng với quyền sử dụng triển khai

Trong thiết kế liên kết lỏng, consumer nên phụ thuộc vào hợp đồng phù hợp với nhu cầu của nó. Provider chịu trách nhiệm cung cấp một triển khai tuân thủ hợp đồng. Hai vai trò này có thể được tổ chức trong các module khác nhau.

Ví dụ, một dịch vụ thanh toán cần khả năng thu tiền. Nếu consumer phụ thuộc trực tiếp vào SDK của một nhà cung cấp thanh toán, nó có thể bị ràng buộc với cách khởi tạo SDK, kiểu lỗi và cấu trúc phản hồi riêng. Có thể định nghĩa hợp đồng theo nhu cầu nghiệp vụ:

~~~ts
type PaymentRequest = {
  orderId: string;
  amount: number;
  currency: string;
};

type PaymentResult = {
  transactionId: string;
  accepted: boolean;
};

interface PaymentGateway {
  charge(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  pay(request: PaymentRequest): Promise<PaymentResult> {
    return this.gateway.charge(request);
  }
}
~~~

Adapter tích hợp với nhà cung cấp cụ thể thực hiện hợp đồng PaymentGateway và chuyển đổi dữ liệu giữa mô hình nội bộ với SDK bên ngoài. CheckoutService là consumer của PaymentGateway; adapter là provider của hợp đồng đó và đồng thời có thể là consumer của SDK bên ngoài.

Một thành phần có thể giữ nhiều vai trò ở các ranh giới khác nhau:

~~~text
CheckoutService
   | consumer của PaymentGateway
   v
Payment adapter
   | consumer của SDK thanh toán bên ngoài
   v
External payment SDK
~~~

Đây là lý do cần ghi vai trò theo từng hợp đồng thay vì theo tên module. Adapter cung cấp một hợp đồng hướng vào bên trong ứng dụng, nhưng lại sử dụng hợp đồng do thư viện bên ngoài cung cấp.

Hợp đồng nên được thiết kế từ nhu cầu của consumer và đặt ở ranh giới có ý nghĩa với chính sách nghiệp vụ. Tuy nhiên, điều đó không có nghĩa consumer tự ý áp đặt mọi chi tiết lên provider. Hai bên cần thống nhất cam kết, quyền sở hữu thay đổi và cơ chế tương thích.

## 7. Phát hiện consumer bị ẩn hoặc chưa quan sát được

Một phần khó của phân tích tác động là consumer không phải lúc nào cũng xuất hiện dưới dạng lời gọi trực tiếp trong mã nguồn.

Một số trường hợp thường gặp:

- **Cấu hình và dependency injection:** provider được chọn qua file cấu hình, container hoặc cơ chế đăng ký. Tìm constructor call đơn thuần có thể không thấy consumer hoặc provider thực tế.
- **Đăng ký sự kiện động:** consumer đăng ký topic hoặc tên sự kiện khi chạy. Quan hệ có thể nằm trong cấu hình broker, registry hoặc mã khởi tạo.
- **Plugin và extension:** một module tải plugin từ bên ngoài. Consumer của hook có thể nằm trong gói không thuộc repository hiện tại.
- **Truy vấn dữ liệu trực tiếp:** báo cáo, job hoặc công cụ vận hành đọc bảng do module khác sở hữu mà không gọi API chính thức.
- **Tích hợp bên ngoài:** đối tác, ứng dụng di động, script hoặc khách hàng API có thể sử dụng endpoint công khai.
- **Luồng dữ liệu theo lịch:** một job đọc tệp hoặc bảng được tạo bởi hệ thống khác. Không có lời gọi hàm trực tiếp nhưng vẫn tồn tại hợp đồng về định dạng và thời điểm.
- **Kiểm thử và công cụ:** test fixture, migration, dashboard hoặc công cụ hỗ trợ có thể dựa vào schema hay hành vi nội bộ.

Khi chưa quan sát được toàn bộ consumer, cần ghi rõ mức độ chắc chắn. Không được biến việc chưa tìm thấy consumer thành kết luận rằng không có consumer.

Có thể phân loại bằng trạng thái:

| Trạng thái | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| Đã xác nhận | Có mã nguồn, cấu hình hoặc bằng chứng vận hành chỉ ra quan hệ | Ghi tên consumer, hợp đồng và bằng chứng |
| Có khả năng | Có dấu hiệu sử dụng nhưng chưa xác minh đầy đủ | Ghi giả thuyết, nguồn dấu hiệu và việc cần kiểm tra |
| Chưa quan sát được | Chưa đủ quyền hoặc dữ liệu để kiểm tra một phạm vi | Ghi rõ phạm vi chưa kiểm tra và rủi ro còn mở |
| Không còn sử dụng | Có bằng chứng consumer đã bị loại bỏ hoặc chuyển đổi | Ghi bằng chứng và phiên bản/phạm vi xác nhận |

Ví dụ, nếu API được công bố cho đối tác nhưng nhóm chỉ kiểm tra được các consumer nội bộ, hãy ghi: “Consumer nội bộ đã xác nhận gồm Web application và Mobile application; consumer bên ngoài chưa có danh sách đầy đủ.” Cách ghi này giúp người thay đổi hiểu rằng phạm vi tác động còn có phần chưa biết.

## 8. Thu thập bằng chứng và xác minh quan hệ

Để xác định provider và consumer đáng tin cậy, hãy kết hợp nhiều nguồn bằng chứng:

1. **Mã nguồn:** tìm khai báo interface, implementation, import, lời gọi, endpoint, event publisher và subscriber.
2. **Cấu hình:** kiểm tra DI registration, routing, topic subscription, plugin registry, URL và tên schema.
3. **Tài liệu hợp đồng:** xem API specification, schema registry, tài liệu SDK và quy ước tích hợp.
4. **Kiểm thử:** đọc unit test, integration test, contract test và fixture để thấy giả định của consumer.
5. **Dữ liệu vận hành:** khi có quyền truy cập, kiểm tra log, trace, metric, consumer group hoặc lịch sử gọi API.
6. **Chủ sở hữu thành phần:** xác nhận với nhóm phụ trách khi quan hệ không thể suy ra chắc chắn từ mã hoặc cấu hình.

Không nguồn nào luôn đầy đủ. Mã nguồn có thể không chứa consumer bên ngoài; log chỉ phản ánh khoảng thời gian quan sát; tài liệu có thể đã cũ; test có thể mô phỏng một hợp đồng khác với môi trường thật. Vì vậy, nên ghi nguồn và thời điểm xác minh cùng kết luận.

Một bản ghi quan hệ tối thiểu có thể có dạng:

~~~yaml
contract: OrderPlaced.v1
provider:
  component: OrderService
consumers:
  - component: NotificationService
    evidence: event subscription configuration
    confidence: confirmed
  - component: AnalyticsPipeline
    evidence: topic access observed in deployment config
    confidence: confirmed
  - component: ExternalPartner
    evidence: partner integration is documented, consumer inventory incomplete
    confidence: possible
owner: Order platform team
last_verified: 2026-12-01
~~~

Đây là ví dụ minh họa cấu trúc ghi nhận, không phải định dạng bắt buộc cho mọi dự án. Điều quan trọng là người đọc biết ai cung cấp, ai sử dụng, bằng chứng ở đâu và phần nào còn chưa chắc chắn.

## 9. Dùng bản đồ hợp đồng để phân tích tác động thay đổi

Khi provider thông báo thay đổi hợp đồng, hãy so sánh cam kết cũ với cam kết mới rồi đối chiếu cách từng consumer sử dụng chúng.

Ví dụ, provider đổi trường response từ **customerName** thành **displayName**. Phân tích cần trả lời:

- Consumer nào đọc trường cũ?
- Có consumer nào chuyển tiếp nguyên response sang thành phần khác không?
- Có client hoặc đối tác bên ngoài sử dụng trường đó không?
- Có schema, tài liệu, test hoặc dashboard nào dựa vào trường cũ?
- Có thể hỗ trợ song song hai trường trong một giai đoạn chuyển đổi không?
- Khi nào có bằng chứng tất cả consumer đã chuyển đổi?

Một quy trình phân tích thực tế:

1. **Định danh hợp đồng:** ghi tên, phiên bản, provider và phạm vi thay đổi.
2. **Lập danh sách consumer:** dùng bản đồ quan hệ và tìm kiếm mã/configuration để thu thập bên sử dụng trực tiếp.
3. **Lần theo phụ thuộc tiếp nối:** xác định consumer có công bố dữ liệu hoặc hợp đồng khác dựa trên kết quả nhận được không.
4. **Đối chiếu cách sử dụng:** không chỉ hỏi consumer có import hay gọi hợp đồng; cần biết nó sử dụng trường, phương thức hoặc ngữ nghĩa nào.
5. **Đánh giá tương thích:** xác định thay đổi có phá vỡ hợp đồng, thay đổi hành vi hay chỉ bổ sung năng lực.
6. **Ghi phần chưa biết:** liệt kê consumer chưa kiểm tra, nguồn dữ liệu thiếu và người cần xác nhận.
7. **Lập kế hoạch chuyển đổi:** xác định thứ tự cập nhật provider và consumer, cơ chế tương thích và điều kiện loại bỏ hợp đồng cũ.

Thay đổi có vẻ nhỏ với provider vẫn có thể lớn với consumer. Ngược lại, provider có thể thay đổi triển khai nội bộ mà không ảnh hưởng consumer nếu mọi cam kết công khai vẫn được giữ. Bản đồ hợp đồng giúp phân biệt hai tình huống này.

## 10. Kiểm thử hợp đồng giữa provider và consumer

Sau khi xác định các bên, kiểm thử cần kiểm tra cam kết ở cả hai phía.

**Kiểm thử phía provider** xác nhận triển khai đáp ứng hợp đồng: chấp nhận đầu vào hợp lệ, trả kết quả đúng, xử lý lỗi theo quy ước và duy trì các cam kết về thời gian hoặc tính nhất quán.

**Kiểm thử phía consumer** xác nhận thành phần sử dụng dựa vào hợp đồng đúng cách: gửi dữ liệu phù hợp, xử lý kết quả và lỗi, không dựa vào chi tiết triển khai riêng.

**Kiểm thử hợp đồng** kiểm tra provider và consumer thống nhất cùng schema và ngữ nghĩa. Với API, có thể xác minh request/response theo specification. Với sự kiện, có thể xác minh publisher tạo schema mà subscriber hiểu được. Với interface nội bộ, có thể chạy cùng bộ kiểm thử hành vi cho nhiều implementation.

Ví dụ, nếu nhiều lớp triển khai OrderRepository, một bộ kiểm thử hợp đồng chung có thể kiểm tra các hành vi:

- Lưu một đơn hàng hợp lệ và đọc lại được theo mã.
- Không làm mất các trường bắt buộc.
- Trả kết quả nhất quán khi không tìm thấy đơn.
- Biểu diễn lỗi theo cam kết đã thống nhất.

Fake repository trong unit test của OrderService giúp kiểm tra consumer, nhưng không chứng minh SQL implementation tuân thủ hợp đồng. Cần kiểm thử riêng provider thật hoặc adapter với hạ tầng thích hợp.

## 11. Các sai lầm thường gặp khi xác định vai trò

| Sai lầm | Vì sao gây hiểu nhầm | Cách xử lý |
|---|---|---|
| Gán provider/consumer cố định cho cả module | Một module có thể cung cấp hợp đồng này và sử dụng hợp đồng khác | Ghi vai trò theo từng hợp đồng |
| Chỉ tìm lời gọi trực tiếp | Bỏ sót DI, event, plugin, job, client và tích hợp ngoài | Kết hợp mã nguồn, cấu hình, tài liệu và dữ liệu vận hành |
| Xem interface là toàn bộ hợp đồng | Chữ ký không thể hiện đầy đủ lỗi, thời gian, thứ tự và ngữ nghĩa | Ghi cả hành vi và cam kết phi chức năng có liên quan |
| Cho rằng không thấy consumer nghĩa là không có | Phạm vi quan sát có thể thiếu mã hoặc quyền truy cập | Ghi rõ phần chưa quan sát và mức độ tin cậy |
| Liệt kê mọi consumer nhưng không ghi cách dùng | Không biết consumer thực sự phụ thuộc vào phần nào | Ghi phương thức, trường, sự kiện và giả định được sử dụng |
| Nhầm provider với nơi khai báo interface | Interface có thể được đặt ở module consumer hoặc một gói hợp đồng riêng | Xác định riêng nơi sở hữu abstraction và nơi thực hiện cam kết |
| Không cập nhật bản đồ sau thay đổi | Danh sách consumer nhanh chóng lỗi thời | Gắn hoạt động xác minh với thay đổi hợp đồng và phát hành |

## 12. Quy trình thực hành

Khi nhận một yêu cầu thay đổi, có thể dùng danh sách kiểm tra sau để lập bản đồ provider-consumer:

- [ ] Xác định hợp đồng bị thay đổi: API, interface, event, schema hay giao thức.
- [ ] Xác định provider sở hữu và chịu trách nhiệm duy trì cam kết.
- [ ] Liệt kê consumer trực tiếp và ghi rõ cách từng bên sử dụng hợp đồng.
- [ ] Tìm các quan hệ được tạo qua DI, cấu hình, đăng ký sự kiện, plugin và job.
- [ ] Xác minh consumer bên ngoài hoặc ghi rõ phạm vi chưa thể quan sát.
- [ ] Ghi nguồn bằng chứng, người sở hữu và thời điểm xác minh.
- [ ] Đánh giá tương thích của từng consumer với thay đổi dự kiến.
- [ ] Xác định kiểm thử provider, consumer và kiểm thử hợp đồng cần cập nhật.

Một bản đồ hữu ích không cần mô tả mọi chi tiết của hệ thống. Nó cần đủ chính xác để trả lời ba câu hỏi: **ai cam kết cung cấp điều gì, ai đang dựa vào cam kết đó, và bằng chứng nào cho thấy quan hệ ấy tồn tại?** Khi có câu trả lời, nhóm phát triển có thể dự đoán phạm vi thay đổi, phối hợp với đúng chủ sở hữu và giữ các thành phần cộng tác qua những hợp đồng rõ ràng.

## Kết luận

Provider và consumer là các vai trò được xác định theo từng hợp đồng cộng tác. Provider chịu trách nhiệm thực hiện cam kết; consumer dựa vào cam kết để hoàn thành công việc. Một module có thể giữ cả hai vai trò ở những ranh giới khác nhau. Muốn phân tích tác động đáng tin cậy, cần ghi rõ hợp đồng, hướng phụ thuộc, các bên liên quan, ngữ nghĩa, bằng chứng và mức độ chắc chắn. Đặc biệt, những consumer chưa quan sát được phải được ghi nhận như một phần rủi ro còn mở. Bản đồ provider-consumer được xác minh và cập nhật giúp nhóm biết ai cần tham gia khi hợp đồng thay đổi và kiểm thử đúng các ranh giới cộng tác.
