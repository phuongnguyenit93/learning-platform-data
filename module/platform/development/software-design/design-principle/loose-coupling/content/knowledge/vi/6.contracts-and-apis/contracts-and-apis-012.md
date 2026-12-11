# Nhận diện hợp đồng nhỏ về hình thức nhưng chứa nhiều giả định ngầm

Một phương thức chỉ có một tham số và trả về boolean có thể trông rất đơn giản. Nhưng consumer có thể đang dựa vào hàng loạt điều không được thể hiện trong chữ ký: đơn vị của tham số, thời điểm trạng thái được cập nhật, ý nghĩa của giá trị true, cách xử lý khi gọi lặp, hoặc việc hai yêu cầu đồng thời có thể cùng thành công hay không.

Đó là **hợp đồng nhỏ về hình thức nhưng chứa nhiều giả định ngầm**. Hình thức giao tiếp ít thành phần, song để sử dụng đúng, consumer phải biết thêm những quy tắc không được công bố rõ. Các giả định này thường tạo ra coupling khó nhìn thấy: provider thay đổi một chi tiết tưởng như nội bộ nhưng consumer lại hỏng vì đang dựa vào hành vi tình cờ.

Trong thiết kế liên kết lỏng, mục tiêu không phải biến mọi hàm thành tài liệu dài. Mục tiêu là nhận diện những giả định có ảnh hưởng đến tính đúng đắn, an toàn và khả năng thay thế; đưa chúng vào hợp đồng khi consumer thực sự cần dựa vào; rồi kiểm thử những cam kết quan trọng.

## 1. Hợp đồng nhỏ không đồng nghĩa với hợp đồng đơn giản

Một hợp đồng có thể có cú pháp rất ngắn:

~~~ts
interface Inventory {
  reserve(productId: string, quantity: number): boolean;
}
~~~

Chữ ký cho biết thao tác nhận mã sản phẩm, số lượng và trả về boolean. Nhưng consumer có thể phải tự đoán:

- quantity là số nguyên dương hay có thể là số thập phân?
- quantity được tính theo chiếc, hộp, kilogram hay đơn vị cơ sở?
- true nghĩa là hàng đã được giữ bền vững hay chỉ là yêu cầu đã được tiếp nhận?
- false chỉ có nghĩa là không đủ hàng hay còn bao gồm lỗi hệ thống?
- gọi reserve hai lần với cùng yêu cầu có tạo hai lần giữ hàng không?
- hai consumer gọi cùng lúc có thể cùng nhận true vượt quá lượng hàng không?
- reservation hết hạn khi nào và ai có trách nhiệm giải phóng?
- kết quả có được nhìn thấy ngay qua API đọc hay cần chờ đồng bộ?

Chữ ký nhỏ không thể hiện những điều này. Nếu các consumer tự suy luận khác nhau, cùng một thao tác có thể được sử dụng theo nhiều cách không tương thích.

Một hợp đồng được xem là đơn giản khi cả hình thức và ý nghĩa đều dễ hiểu, các cam kết cần thiết được công bố và không buộc consumer biết chi tiết nội bộ. Hãy đánh giá độ phức tạp theo số lượng giả định cần thiết để sử dụng đúng, không chỉ theo số phương thức hoặc tham số.

## 2. Giả định ngầm hình thành như thế nào?

Giả định ngầm thường xuất hiện khi provider và consumer cùng dựa vào một quy ước chưa được ghi thành cam kết. Quy ước có thể bắt nguồn từ cách triển khai ban đầu, dữ liệu mẫu, tài liệu cũ hoặc một cuộc trao đổi giữa hai người phát triển.

Một số nguồn phổ biến:

**Tên gọi quá chung.** Tên như save, process, update hoặc send không nói rõ thao tác đã hoàn tất ở mức nào, có tác dụng phụ gì và trạng thái nào được thay đổi.

**Kiểu dữ liệu thiếu ngữ nghĩa.** number không nói rõ đơn vị, độ chính xác hay phạm vi; string không nói rõ định dạng, múi giờ hoặc quy tắc chuẩn hóa; boolean không mô tả đầy đủ các trạng thái có thể xảy ra.

**Mặc định không được công bố.** Consumer không truyền tham số nhưng provider tự chọn timezone, locale, retry count, page size hoặc trạng thái mặc định.

**Thứ tự gọi bị ngầm định.** Một thao tác chỉ hoạt động sau initialize, beginTransaction hoặc refresh, nhưng hợp đồng không nói rõ vòng đời này.

**Trạng thái và dữ liệu bị chia sẻ.** Consumer giả định object không bị sửa, dữ liệu luôn mới nhất hoặc provider không giữ tham chiếu sau khi trả về.

**Hành vi lỗi không rõ.** Provider có thể trả null, trả false, ném exception hoặc để timeout; consumer không biết trường hợp nào có thể thử lại.

**Môi trường che giấu vấn đề.** Một triển khai cục bộ chạy trên cùng tiến trình hoặc database có độ trễ thấp, khiến giả định về thời gian và tính nhất quán có vẻ luôn đúng. Khi chuyển sang mạng hoặc hệ thống phân tán, vấn đề mới xuất hiện.

Giả định ngầm không nhất thiết là sai. Vấn đề xảy ra khi một bên dựa vào giả định mà bên kia không biết hoặc không cam kết duy trì.

## 3. Những nhóm giả định cần kiểm tra

Bảng dưới đây giúp rà soát một hợp đồng có vẻ nhỏ. Không phải hợp đồng nào cũng cần quy định mọi mục; hãy chọn các mục ảnh hưởng đến cách consumer sử dụng năng lực.

| Nhóm giả định | Câu hỏi cần làm rõ | Ví dụ rủi ro |
|---|---|---|
| Đơn vị và định dạng | Giá trị được tính theo đơn vị, độ chính xác hoặc format nào? | 100 có thể là đồng, xu hoặc kilogram |
| Miền giá trị | Giá trị nào hợp lệ, giới hạn ở đâu? | quantity âm hoặc bằng 0 |
| Null và thiếu dữ liệu | Không có giá trị khác với giá trị rỗng như thế nào? | null bị hiểu là xóa hoặc giữ nguyên |
| Mặc định | Khi bỏ qua tham số, provider chọn gì? | timezone mặc định thay đổi kết quả ngày |
| Thời gian | Múi giờ, deadline và thời điểm hiệu lực được hiểu ra sao? | ngày hết hạn lệch một ngày |
| Thứ tự | Các thao tác hoặc kết quả có được bảo đảm thứ tự không? | sự kiện cập nhật trạng thái đến sai thứ tự |
| Tính nhất quán | Ghi xong có đọc lại thấy ngay không? | consumer đọc dữ liệu cũ sau khi ghi |
| Đồng thời | Hai yêu cầu cạnh tranh được phối hợp thế nào? | giữ hàng vượt tồn kho |
| Tính lặp | Gửi lại cùng yêu cầu có tạo tác dụng phụ lần nữa không? | thu tiền hoặc gửi email hai lần |
| Lỗi và retry | Lỗi nào là nghiệp vụ, lỗi nào tạm thời? | retry vô hạn khi dữ liệu không hợp lệ |
| Vòng đời và sở hữu | Ai được sửa hoặc giải phóng đối tượng/tài nguyên? | consumer sửa object sau khi provider đã lưu |
| Bảo mật và ngữ cảnh | Danh tính, tenant và quyền được lấy từ đâu? | truyền nhầm tenant hoặc tin cậy cờ quyền từ client |
| Tác dụng phụ | Thao tác có ghi log, phát event hay gửi thông báo không? | consumer không dự kiến một email được gửi |
| Phiên bản | Quy tắc có khác giữa các phiên bản hoặc môi trường không? | cùng request nhưng kết quả khác sau nâng cấp |

Nhóm giả định nên được xem xét theo ngữ cảnh nghiệp vụ. Một hàm định dạng chuỗi có thể không cần quy định retry; một thao tác chuyển tiền thì cần xác định rất rõ tính lặp, kết quả chưa xác định và thời điểm giao dịch có hiệu lực.

## 4. Ví dụ: boolean nhỏ nhưng nhiều trạng thái bị nén vào một giá trị

Xét phương thức:

~~~ts
function pay(orderId: string, amount: number): boolean;
~~~

Consumer thấy boolean và có thể hiểu true là đã thanh toán, false là chưa thanh toán. Nhưng provider có thể dùng false cho nhiều trường hợp:

- Số tiền không hợp lệ.
- Đơn hàng không tồn tại.
- Giao dịch bị ngân hàng từ chối.
- Nhà cung cấp thanh toán không phản hồi.
- Giao dịch đã được xử lý trước đó.
- Hệ thống đã tiếp nhận yêu cầu nhưng chưa biết kết quả cuối cùng.

Các trường hợp này cần cách xử lý khác nhau. Đặc biệt, timeout không đồng nghĩa chắc chắn giao dịch thất bại: provider có thể đã thu tiền nhưng phản hồi bị mất. Nếu consumer tự động thử lại bằng một yêu cầu mới, khách hàng có thể bị thu tiền hai lần.

Một hợp đồng rõ hơn có thể biểu diễn kết quả theo trạng thái:

~~~ts
type PaymentResult =
  | { status: "accepted"; transactionId: string }
  | { status: "rejected"; reason: "invalid-amount" | "declined" }
  | { status: "pending"; transactionId: string }
  | { status: "unknown"; referenceId: string };

interface PaymentGateway {
  charge(
    request: PaymentRequest,
    idempotencyKey: string
  ): Promise<PaymentResult>;

  getStatus(referenceId: string): Promise<PaymentStatus>;
}
~~~

Hợp đồng này làm rõ các kết quả mà consumer cần xử lý. Tài liệu hành vi vẫn cần quy định:

- accepted có nghĩa giao dịch đã được xác nhận theo tiêu chí nào?
- rejected có bảo đảm không có khoản tiền nào được thu không?
- pending được theo dõi bằng transactionId hay referenceId?
- unknown xuất hiện trong tình huống nào và consumer phải tra cứu ra sao?
- idempotencyKey có phạm vi và thời hạn bao lâu?
- gửi lại cùng key với payload khác được xử lý thế nào?

Tăng số trạng thái không phải lúc nào cũng tốt. Điều quan trọng là các trạng thái thể hiện những khác biệt mà consumer phải hành động khác nhau. Nếu provider trả một boolean trong khi consumer cần phân biệt nhiều kết quả, hợp đồng đã nén quá nhiều ngữ nghĩa vào một giá trị.

## 5. Ví dụ: đơn vị và múi giờ bị ẩn sau kiểu dữ liệu

Một phương thức có thể trông rõ ràng:

~~~ts
function setExpiry(days: number): void;
~~~

Nhưng days được tính từ thời điểm hiện tại theo múi giờ máy chủ, theo UTC hay theo lịch địa phương? Ngày cuối cùng có bao gồm trọn ngày hay hết hạn đúng sau 24 giờ? Nếu consumer truyền 1 để chỉ “đến cuối ngày mai”, provider lại hiểu “sau 24 giờ”, hành vi có thể khác trong các tình huống qua nửa đêm hoặc chuyển giờ mùa hè.

Có thể biểu diễn rõ hơn bằng kiểu và tên có ngữ nghĩa:

~~~ts
type ExpiryPolicy =
  | { kind: "duration"; seconds: number }
  | { kind: "end-of-day"; date: string; timeZone: string };

function setExpiry(policy: ExpiryPolicy): Promise<void>;
~~~

Cấu trúc mới giúp phân biệt thời lượng với mốc lịch địa phương. Hợp đồng cần tiếp tục quy định date theo định dạng nào, timeZone dùng tên múi giờ chuẩn nào, và hành vi khi ngày hoặc múi giờ không hợp lệ.

Tương tự, kiểu number cho số tiền cần nêu đơn vị tiền tệ và cách làm tròn. Nếu hệ thống có nhiều loại tiền, không nên để consumer suy ra đơn vị từ cấu hình hoặc locale của máy đang chạy.

## 6. Ví dụ: thứ tự gọi và vòng đời bị ẩn

Một API có thể công bố hai thao tác:

~~~ts
interface FileWriter {
  open(path: string): Promise<void>;
  write(data: Uint8Array): Promise<void>;
}
~~~

Consumer phải tự biết write chỉ hợp lệ sau open, open lần nữa có thay thế tài nguyên cũ không, và sau khi lỗi thì phải đóng bằng cách nào. Nếu hợp đồng không mô tả vòng đời, các consumer có thể sử dụng không nhất quán.

Có thể thiết kế API để thể hiện vòng đời rõ hơn:

~~~ts
interface WritableFile {
  write(data: Uint8Array): Promise<void>;
  close(): Promise<void>;
}

interface FileStore {
  create(path: string): Promise<WritableFile>;
}
~~~

Hoặc dùng một thao tác quản lý tài nguyên có phạm vi:

~~~ts
interface FileStore {
  withWriter<T>(
    path: string,
    action: (writer: WritableFile) => Promise<T>
  ): Promise<T>;
}
~~~

Cách thiết kế thứ hai giúp provider kiểm soát thời điểm mở và đóng. Dù chọn API nào, hợp đồng vẫn cần nêu điều gì xảy ra nếu write thất bại, close có an toàn khi gọi lặp không, và dữ liệu được ghi bền vững ở thời điểm nào.

Một dấu hiệu của giả định vòng đời là consumer phải ghi nhớ một chuỗi gọi bắt buộc nhưng API không giúp phát hiện hoặc ngăn thứ tự sai.

## 7. Ví dụ: object dùng chung và quyền sở hữu dữ liệu

Xét phương thức:

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}
~~~

Chữ ký không nói object trả về là bản sao hay tham chiếu đến trạng thái nội bộ. Consumer có thể sửa trực tiếp:

~~~ts
const order = await repository.findById("O-123");
if (order) {
  order.total = 0;
}
~~~

Nếu repository trả về một object đang được chia sẻ, thay đổi này có thể làm biến đổi trạng thái mà không đi qua quy tắc nghiệp vụ. Nếu repository trả về bản sao, thay đổi có thể không được lưu. Cả hai cách đều có thể hợp lệ, nhưng consumer cần biết hợp đồng.

Một lựa chọn là trả về dữ liệu chỉ đọc và yêu cầu thay đổi qua thao tác nghiệp vụ:

~~~ts
type OrderView = Readonly<{
  id: string;
  total: number;
  status: string;
}>;

interface OrderRepository {
  findById(id: string): Promise<OrderView | null>;
}

interface OrderService {
  cancel(orderId: string, reason: string): Promise<void>;
}
~~~

Hợp đồng giờ tách dữ liệu dùng để quan sát khỏi thao tác thay đổi trạng thái. Provider sở hữu bất biến của đơn hàng; consumer yêu cầu hành động có ý nghĩa thay vì sửa cấu trúc nội bộ.

Cũng cần quy định liệu dữ liệu trả về là snapshot tại thời điểm truy vấn, có thể cũ sau khi trả về hay có phiên bản để kiểm tra xung đột khi cập nhật.

## 8. Cách phát hiện giả định ngầm trong mã và khi trao đổi

Có thể dùng một số dấu hiệu để tìm hợp đồng đang dựa vào kiến thức không được công bố.

**Consumer phải đọc mã provider mới hiểu cách gọi.** Nếu phải mở implementation để biết true nghĩa là gì, tham số dùng đơn vị nào hoặc gọi phương thức theo thứ tự nào, hợp đồng có thể thiếu ngữ nghĩa.

**Nhiều consumer tự làm cùng một bước chuẩn bị.** Ví dụ, mỗi nơi đều chuyển timezone, chuẩn hóa mã khách hàng hoặc tính lại phí trước khi gọi provider. Điều này có thể cho thấy quy tắc hoặc định dạng chưa được đóng gói ở đúng nơi.

**Có nhiều điều kiện đặc biệt quanh một lời gọi.** Các đoạn if kiểm tra cờ, delay, retry, refresh cache hoặc gọi lại sau lỗi có thể phản ánh giả định về hành vi chưa được nêu.

**Mock phải bắt chước chi tiết nội bộ.** Nếu test phải thiết lập chính xác thứ tự gọi hoặc trạng thái riêng của provider, consumer có thể đang phụ thuộc vào giao thức nội bộ thay vì hợp đồng công khai.

**Thay provider làm test consumer thất bại dù kiểu không đổi.** Điều này thường cho thấy consumer dựa vào thứ tự, thời gian, giá trị mặc định hoặc tác dụng phụ không được ghi nhận.

**Sự cố chỉ xuất hiện dưới tải hoặc khi có timeout.** Đây là dấu hiệu cần kiểm tra giả định về đồng thời, retry, tính nhất quán và kết quả không xác định.

Khi trao đổi giữa các nhóm, hãy hỏi: “Nếu tôi thay implementation bằng một bản khác nhưng giữ nguyên interface, những hành vi nào phải giữ nguyên để consumer vẫn đúng?” Nếu hai bên không thể trả lời thống nhất, hợp đồng chưa đủ rõ.

## 9. Phân biệt giả định cần công bố và chi tiết không cần phơi bày

Không phải mọi chi tiết nội bộ đều cần trở thành một phần của hợp đồng. Nếu công bố quá nhiều, consumer có thể bị khóa vào cách triển khai và làm mất khả năng thay thế.

Hãy phân loại:

| Loại thông tin | Có nên công bố? | Lý do |
|---|---|---|
| Điều kiện đầu vào ảnh hưởng tính hợp lệ | Có | Consumer phải biết cách gọi đúng |
| Ý nghĩa của kết quả và lỗi | Có | Consumer cần quyết định bước tiếp theo |
| Cam kết về trạng thái, thời gian và tính lặp | Có khi ảnh hưởng hành vi consumer | Tránh phụ thuộc ngầm và xử lý sai |
| Bất biến mà provider bảo đảm | Có | Consumer có thể dựa vào trạng thái hợp lệ |
| Tên bảng hoặc cấu trúc cache nội bộ | Thường không | Đây là chi tiết triển khai |
| Thuật toán nội bộ không ảnh hưởng kết quả | Không cần | Provider được quyền thay đổi |
| Thư viện hoặc framework provider đang dùng | Chỉ khi là yêu cầu tích hợp | Tránh ràng buộc consumer với công nghệ |
| Giới hạn vận hành có ảnh hưởng trực tiếp | Có | Consumer cần biết timeout, quota hoặc kích thước tối đa |

Một nguyên tắc hữu ích: công bố điều consumer cần biết để sử dụng năng lực đúng và dự đoán kết quả; giữ kín cách provider đạt được kết quả đó.

Ví dụ, provider nên công bố giới hạn số phần tử tối đa trong một request nếu consumer phải chia lô. Provider không cần công bố rằng bên trong đang dùng một bảng cụ thể hoặc thuật toán truy vấn nào nếu những chi tiết đó không ảnh hưởng cam kết.

## 10. Làm rõ hợp đồng theo từng bước

Khi phát hiện một hợp đồng ngắn có nhiều giả định, hãy cải thiện theo trình tự:

1. **Thu thập cách sử dụng thực tế:** tìm mọi consumer và ghi nhận cách mỗi bên gọi, diễn giải kết quả, retry và xử lý trạng thái.
2. **Liệt kê giả định:** ghi rõ đơn vị, mặc định, thứ tự, vòng đời, lỗi, thời điểm, đồng thời, tính lặp và quyền sở hữu.
3. **Phân loại theo mức ảnh hưởng:** xác định giả định nào cần thiết để bảo đảm nghiệp vụ, an toàn dữ liệu hoặc khả năng phục hồi.
4. **Xác định chủ sở hữu:** provider chịu trách nhiệm cho hành vi nào; consumer chịu trách nhiệm cung cấp đầu vào và xử lý kết quả nào?
5. **Chọn cách biểu đạt:** đổi tên tham số, dùng kiểu dữ liệu có ngữ nghĩa, kết quả phân biệt trạng thái, thao tác riêng hoặc tài liệu hợp đồng.
6. **Đưa mặc định vào nơi có thẩm quyền:** tránh để nhiều consumer tự sao chép cùng một chính sách.
7. **Kiểm thử cam kết:** kiểm tra cả cấu trúc và hành vi, bao gồm lỗi, retry, đồng thời và thay thế provider.
8. **Thông báo và quản lý chuyển đổi:** nếu hợp đồng cũ đã được sử dụng, xác định consumer bị ảnh hưởng và cách duy trì tương thích.

Không cần thay đổi tất cả cùng lúc. Có thể bắt đầu với một giả định gây lỗi hoặc chi phí phối hợp lớn nhất, làm rõ nó, kiểm thử và quan sát tác động trước khi tiếp tục.

## 11. Kiểm thử các giả định đã được làm rõ

Kiểm thử tốt cần biến những cam kết quan trọng thành điều kiện có thể xác minh.

**Kiểm thử giá trị biên:** số lượng bằng 0, âm, vượt giới hạn; chuỗi rỗng; ngày không hợp lệ; trường bị thiếu.

**Kiểm thử mặc định:** xác nhận hành vi khi consumer không truyền tham số và bảo đảm mặc định được áp dụng nhất quán.

**Kiểm thử thứ tự:** gọi thao tác sai vòng đời phải được từ chối rõ ràng hoặc API phải khiến thứ tự đó không thể biểu diễn.

**Kiểm thử lỗi và timeout:** xác nhận consumer phân biệt lỗi có thể thử lại với lỗi nghiệp vụ và kết quả chưa xác định.

**Kiểm thử đồng thời:** xác nhận bất biến vẫn đúng khi nhiều consumer cùng yêu cầu một tài nguyên.

**Kiểm thử idempotency:** gửi lại cùng yêu cầu theo chính sách đã công bố không tạo tác dụng phụ trùng.

**Kiểm thử quyền sở hữu:** dữ liệu trả về không cho phép consumer vô tình sửa trạng thái nội bộ; thao tác thay đổi đi qua API có thẩm quyền.

**Kiểm thử thay thế:** chạy cùng bộ kiểm thử hành vi với các provider khác nhau để xác nhận chúng giữ cùng cam kết.

Không nên chỉ kiểm tra các lời gọi dự kiến trong mock. Hãy kiểm tra kết quả và trạng thái mà consumer thực sự được phép dựa vào. Nhờ đó, provider có thể thay đổi thuật toán, cấu trúc dữ liệu hoặc công nghệ mà không phá vỡ các consumer tuân thủ hợp đồng.

## 12. Checklist rà soát một hợp đồng nhỏ

Trước khi công bố hoặc thay đổi một API, hãy dùng checklist sau:

- [ ] Tên thao tác và tham số có diễn đạt rõ ý nghĩa nghiệp vụ không?
- [ ] Đơn vị, định dạng, miền giá trị và cách làm tròn đã rõ chưa?
- [ ] Null, thiếu dữ liệu và giá trị mặc định có ý nghĩa thống nhất không?
- [ ] Thành công, từ chối, lỗi tạm thời và kết quả chưa xác định được phân biệt chưa?
- [ ] Thời điểm hiệu lực, thứ tự xử lý và tính nhất quán có được mô tả khi cần không?
- [ ] Thao tác có thể được gọi lặp hoặc đồng thời không, và kết quả khi đó là gì?
- [ ] Quyền sở hữu, vòng đời và tác dụng phụ đã rõ chưa?
- [ ] Consumer có phải biết chi tiết triển khai để sử dụng đúng không?
- [ ] Có kiểm thử cho những cam kết quan trọng và khả năng thay thế provider không?
- [ ] Có ghi rõ phần nào chưa được xác minh hoặc còn phụ thuộc vào giả định không?

## Kết luận

Một hợp đồng có ít phương thức và tham số vẫn có thể tạo coupling cao nếu consumer phải dựa vào nhiều giả định không được công bố. Các giả định thường nằm ở đơn vị, mặc định, thời gian, thứ tự, trạng thái, lỗi, đồng thời, tính lặp và quyền sở hữu dữ liệu. Hãy tìm chúng qua cách sử dụng thực tế, sự cố, kiểm thử và trao đổi giữa provider với consumer; sau đó chỉ công bố những cam kết cần thiết để sử dụng năng lực đúng. Hợp đồng rõ về ngữ nghĩa và được kiểm thử giúp consumer dựa vào hành vi ổn định, trong khi provider vẫn có thể thay đổi chi tiết triển khai bên trong.
