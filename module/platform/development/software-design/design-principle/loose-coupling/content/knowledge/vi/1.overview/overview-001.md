# Liên kết lỏng (loose coupling) là gì trong thiết kế phần mềm

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích liên kết lỏng và phân biệt nó với việc loại bỏ hoàn toàn phụ thuộc.
- Nhận diện những dấu hiệu cho thấy các thành phần đang phụ thuộc chặt vào nhau.
- Giải thích vai trò của encapsulation, Dependency Inversion và dependency injection.
- Thiết kế một hợp đồng cộng tác rõ ràng và kiểm thử thành phần tại ranh giới của nó.

## 1. Khái niệm liên kết lỏng

Trong phần mềm, một thành phần thường cần cộng tác với thành phần khác để hoàn thành công việc. Ví dụ, dịch vụ xử lý đơn hàng cần lưu dữ liệu, tính phí vận chuyển hoặc gửi thông báo cho khách hàng. **Coupling (mức độ liên kết)** mô tả mức độ một thành phần phụ thuộc vào cấu trúc, hành vi hoặc quyết định triển khai của thành phần khác.

Hai thành phần có **liên kết chặt (tight coupling)** khi thay đổi bên trong một thành phần thường buộc thành phần còn lại phải thay đổi theo. Sự phụ thuộc có thể nằm ở lớp cụ thể, cách khởi tạo đối tượng, cấu trúc dữ liệu nội bộ, giao thức truyền tin hoặc những giả định không được thể hiện trong hợp đồng.

Hai thành phần có **liên kết lỏng (loose coupling)** khi chúng cộng tác qua một hợp đồng ổn định, được giới hạn rõ ràng. Mỗi thành phần có thể thay đổi cách triển khai bên trong mà ít ảnh hưởng đến thành phần còn lại, miễn là vẫn tuân thủ hợp đồng đó.

Liên kết lỏng không có nghĩa là các thành phần không phụ thuộc nhau. Một lời gọi hàm, một thông điệp hoặc một giao diện đều thể hiện một dạng phụ thuộc. Mục tiêu là làm cho phụ thuộc ấy **rõ ràng, nhỏ, có chủ đích và hướng vào điều ổn định**. Nhờ vậy, thay đổi một phần của hệ thống ít tạo ra tác động dây chuyền.

Một nguyên tắc thiết kế thường đi cùng với liên kết lỏng là **cohesion cao, coupling thấp**:

- *Cohesion (tính gắn kết nội bộ)* nói về mức độ các trách nhiệm bên trong một thành phần tập trung quanh một mục đích rõ ràng. Một thành phần có cohesion cao làm một nhóm việc liên quan chặt chẽ với nhau.
- *Coupling (mức độ liên kết)* nói về mức độ thành phần đó phụ thuộc vào những thành phần khác. Coupling thấp giúp các phần có thể được hiểu, thay đổi và kiểm thử độc lập hơn.

Không nên tối ưu một con số coupling bằng mọi giá. Một thiết kế tốt vẫn cần các thành phần cộng tác; điều quan trọng là mỗi phụ thuộc có lý do và được thể hiện qua một ranh giới phù hợp.

## 2. Vì sao liên kết lỏng quan trọng?

Hãy hình dung một hệ thống bán hàng ban đầu chỉ gửi email xác nhận đơn hàng. Sau đó, sản phẩm cần hỗ trợ thêm thông báo đẩy trên điện thoại. Nếu quy tắc xử lý đơn hàng gọi trực tiếp một thư viện SMTP, việc thay đổi có thể buộc nhóm phải sửa cả logic đơn hàng, cấu hình máy chủ email và kiểm thử. Nếu quy tắc nghiệp vụ chỉ yêu cầu một khả năng gửi thông báo qua hợp đồng chung, hệ thống có thể thay adapter email bằng adapter thông báo đẩy hoặc chọn adapter theo cấu hình.

Liên kết lỏng đem lại một số lợi ích thực tế:

| Lợi ích | Ý nghĩa trong công việc phát triển |
| --- | --- |
| Giảm phạm vi ảnh hưởng khi thay đổi | Có thể thay thư viện, nhà cung cấp hoặc cách lưu trữ mà không phải sửa mọi nơi đang sử dụng chức năng đó. |
| Dễ kiểm thử | Có thể thay dịch vụ bên ngoài bằng fake hoặc stub để kiểm tra quy tắc của thành phần gọi. |
| Dễ bảo trì | Hợp đồng rõ ràng giúp người đọc hiểu thành phần cần gì mà không phải biết toàn bộ chi tiết triển khai. |
| Hỗ trợ phát triển song song | Các nhóm có thể làm việc độc lập khi thống nhất trước về hợp đồng. |
| Tăng khả năng thay thế | Một triển khai khác có thể được đưa vào nếu đáp ứng cùng hợp đồng và yêu cầu vận hành. |

Những lợi ích này đặc biệt hữu ích khi hệ thống tích hợp với cơ sở dữ liệu, cổng thanh toán, dịch vụ gửi tin, API của đối tác hoặc các thư viện có thể thay đổi theo thời gian.

## 3. Dấu hiệu của phụ thuộc chặt

Một thành phần có thể đang liên kết quá chặt khi xuất hiện các dấu hiệu sau:

1. **Tự tạo phụ thuộc cụ thể bên trong:** lớp nghiệp vụ tự khởi tạo một lớp gửi email, kết nối cơ sở dữ liệu hoặc gọi SDK của nhà cung cấp. Thành phần gọi vừa quyết định công việc cần làm, vừa quyết định cách công việc đó được thực hiện.
2. **Biết quá nhiều về nội bộ của thành phần khác:** mã gọi phải đọc nhiều trường nội bộ, tuân theo thứ tự gọi đặc biệt hoặc tự phối hợp nhiều bước vốn nên được che giấu sau một thao tác có ý nghĩa.
3. **Chia sẻ trạng thái hoặc cấu trúc dữ liệu dễ thay đổi:** nhiều thành phần cùng sửa một đối tượng mutable hoặc phụ thuộc trực tiếp vào schema nội bộ của nhau.
4. **Dựa vào trạng thái toàn cục:** hành vi của thành phần phụ thuộc vào biến global, singleton hoặc cấu hình ẩn mà khó quan sát qua đầu vào của nó.
5. **Kiểm thử cần hạ tầng thật cho một quy tắc đơn giản:** muốn kiểm tra một phép tính hoặc quyết định nghiệp vụ lại phải khởi động cơ sở dữ liệu, gọi mạng hoặc thiết lập tài khoản ở nhà cung cấp.

Không phải mọi phụ thuộc cụ thể đều xấu. Một ứng dụng nhỏ có thể gọi trực tiếp một thư viện ổn định mà không tạo ra rủi ro đáng kể. Cần đánh giá tần suất thay đổi, phạm vi ảnh hưởng, chi phí thay thế và nhu cầu kiểm thử trước khi thêm một lớp trừu tượng.

## 4. Ví dụ: tách quy tắc nghiệp vụ khỏi dịch vụ gửi thông báo

Giả sử `OrderService` chịu trách nhiệm xác nhận đơn hàng. Trong phiên bản liên kết chặt, lớp này tự tạo một đối tượng gửi email cụ thể:

```ts
class SmtpMailer {
  async send(to: string, subject: string, body: string): Promise<void> {
    // Gửi email qua máy chủ SMTP.
  }
}

class OrderService {
  private readonly mailer = new SmtpMailer();

  async confirm(order: Order): Promise<void> {
    // Thực hiện các quy tắc xác nhận đơn hàng.
    await this.mailer.send(
      order.customerEmail,
      "Đơn hàng đã được xác nhận",
      `Đơn hàng ${order.id} đã được xác nhận.`,
    );
  }
}
```

`OrderService` phụ thuộc trực tiếp vào `SmtpMailer`. Khi muốn chuyển sang nhà cung cấp email khác, gửi thông báo đẩy hoặc kiểm thử mà không gửi email thật, lớp nghiệp vụ bị ràng buộc vào chi tiết SMTP. Việc tạo `SmtpMailer` bên trong cũng khiến người kiểm thử khó thay thế phụ thuộc.

Ta có thể đưa ra một hợp đồng mô tả đúng khả năng mà `OrderService` cần:

```ts
type NotificationMessage = {
  recipient: string;
  subject: string;
  body: string;
};

interface NotificationPort {
  send(message: NotificationMessage): Promise<void>;
}

type Order = {
  id: string;
  customerEmail: string;
};

class OrderService {
  constructor(private readonly notifications: NotificationPort) {}

  async confirm(order: Order): Promise<void> {
    // Thực hiện các quy tắc xác nhận đơn hàng.
    await this.notifications.send({
      recipient: order.customerEmail,
      subject: "Đơn hàng đã được xác nhận",
      body: `Đơn hàng ${order.id} đã được xác nhận.`,
    });
  }
}
```

Adapter cụ thể hiện thực hợp đồng đó. Ví dụ, một adapter dùng SMTP có thể chuyển `NotificationMessage` thành lời gọi SDK của nhà cung cấp:

```ts
class SmtpNotificationAdapter implements NotificationPort {
  constructor(private readonly smtpClient: SmtpClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.smtpClient.sendMail({
      to: message.recipient,
      subject: message.subject,
      text: message.body,
    });
  }
}
```

`SmtpClient` ở đây đại diện cho client của thư viện SMTP đang dùng. `OrderService` không cần biết client đó có phương thức `sendMail`, cần cấu hình máy chủ ra sao hoặc dùng giao thức nào. Nếu sau này có adapter khác, miễn là adapter tuân thủ `NotificationPort`, quy tắc xác nhận đơn hàng vẫn có thể giữ nguyên.

Luồng phụ thuộc sau khi tách có thể hình dung như sau:

```mermaid
flowchart LR
    O[OrderService\nQuy tắc nghiệp vụ] -->|gọi theo hợp đồng| P[NotificationPort\nHợp đồng gửi thông báo]
    S[SmtpNotificationAdapter\nTriển khai SMTP] -.->|hiện thực| P
    N[PushNotificationAdapter\nTriển khai thông báo đẩy] -.->|hiện thực| P
    C[Composition root\nNơi lắp ghép ứng dụng] --> O
    C --> S
```

Điểm quan trọng là `OrderService` biết **nó cần khả năng gì**, còn adapter chịu trách nhiệm **thực hiện khả năng đó bằng cách nào**.

## 5. Những kỹ thuật giúp giảm liên kết

### Encapsulation: che giấu chi tiết bên trong

Encapsulation (đóng gói) giới hạn những gì thành phần khác có thể nhìn thấy và sử dụng. Một thành phần nên công khai các thao tác cần thiết cho cộng tác, đồng thời giữ dữ liệu và quy trình nội bộ ở bên trong.

Ví dụ, thay vì để mã bên ngoài tự sửa từng trường `status`, `paidAt` và `inventoryReserved` của đơn hàng, đối tượng `Order` có thể cung cấp thao tác `confirmPayment()`. Thao tác này bảo vệ các điều kiện hợp lệ và giữ cho phần còn lại của hệ thống không phụ thuộc vào cách trạng thái được lưu.

Đóng gói tốt giúp thay đổi cấu trúc dữ liệu nội bộ mà không buộc mọi nơi sử dụng phải đổi theo. Tuy vậy, chỉ thêm getter, setter hoặc đặt trường thành `private` chưa chắc đã tạo ra encapsulation có ích. Ranh giới cần bảo vệ một quy tắc hoặc một quyết định thiết kế thực sự.

### Dependency Inversion Principle: phụ thuộc vào điều ổn định

Dependency Inversion Principle (DIP, nguyên tắc đảo ngược phụ thuộc) là một trong các nguyên tắc SOLID. Có thể diễn đạt ngắn gọn:

- Thành phần cấp cao chứa chính sách hoặc quy tắc quan trọng không nên phụ thuộc trực tiếp vào chi tiết cấp thấp.
- Cả hai nên phụ thuộc vào abstraction (trừu tượng) phù hợp.
- Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên hiện thực abstraction.

Trong ví dụ trên, `OrderService` là thành phần cấp cao vì nó điều phối quy tắc xác nhận đơn hàng. `SmtpNotificationAdapter` là chi tiết cấp thấp vì nó xử lý cách gửi email qua SMTP. Hợp đồng `NotificationPort` tạo ranh giới để cả hai phía cùng tuân theo.

DIP nói về hướng phụ thuộc trong thiết kế. Nó không yêu cầu tạo interface cho mọi lớp. Chỉ nên tạo abstraction khi có một ranh giới có ý nghĩa, chẳng hạn một khả năng bên ngoài, một chính sách có thể có nhiều triển khai hoặc một phụ thuộc cần thay thế khi kiểm thử.

### Dependency injection: đưa phụ thuộc từ bên ngoài vào

Dependency Injection (DI, tiêm phụ thuộc) là kỹ thuật cung cấp các phụ thuộc cho một thành phần từ bên ngoài, thay vì để thành phần tự tạo chúng. DI giúp áp dụng ranh giới đã thiết kế và làm cho phụ thuộc trở nên quan sát được.

Ba cách thường gặp:

| Cách tiêm | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Constructor injection | Truyền phụ thuộc qua hàm khởi tạo. | Phụ thuộc bắt buộc để đối tượng hoạt động; thường là lựa chọn mặc định. |
| Setter hoặc property injection | Gán phụ thuộc sau khi đối tượng được tạo. | Phụ thuộc thực sự tùy chọn hoặc được thay đổi có kiểm soát trong vòng đời đối tượng. |
| Method injection | Truyền phụ thuộc vào một phương thức cụ thể. | Chỉ một thao tác cần phụ thuộc đó và không cần giữ nó trong toàn bộ đối tượng. |

Ví dụ trên dùng constructor injection:

```ts
const smtpClient = createSmtpClient(configuration);
const notificationAdapter = new SmtpNotificationAdapter(smtpClient);
const orderService = new OrderService(notificationAdapter);
```

Đoạn mã lắp ghép các đối tượng thường nằm ở **composition root** (điểm lắp ghép), chẳng hạn hàm khởi động ứng dụng hoặc cấu hình dependency injection của framework. Nhờ tập trung việc lắp ghép ở một nơi, logic nghiệp vụ không phải tự biết cách khởi tạo cơ sở dữ liệu, SDK hay client mạng.

DI là cách truyền phụ thuộc; DIP là nguyên tắc định hướng phụ thuộc. Có thể dùng DI mà vẫn thiết kế kém nếu tiêm một lớp cụ thể quá lớn hoặc tạo quá nhiều abstraction không cần thiết.

## 6. Hợp đồng cộng tác cần rõ ràng

Một interface có tên đẹp chưa đủ để tạo ra ranh giới ổn định. Các bên cần hiểu giống nhau về hành vi của hợp đồng. Khi thiết kế một hợp đồng, hãy xác định:

- **Trách nhiệm:** thành phần cung cấp khả năng gì và không chịu trách nhiệm về điều gì?
- **Đầu vào và đầu ra:** dữ liệu nào được chấp nhận, dữ liệu trả về có ý nghĩa gì và trường nào là bắt buộc?
- **Điều kiện và lỗi:** trường hợp nào bị từ chối, lỗi nào có thể xuất hiện và bên gọi cần xử lý ra sao?
- **Thời gian và tác dụng phụ:** thao tác đồng bộ hay bất đồng bộ, có thể timeout, retry hoặc tạo tác dụng phụ lặp lại không?
- **Tính tương thích:** khi mở rộng hoặc thay đổi hợp đồng, các bên đang dùng có tiếp tục hoạt động được không?

Ví dụ, hợp đồng `NotificationPort.send()` cần làm rõ liệu hàm chỉ trả về khi nhà cung cấp đã chấp nhận thông điệp hay khi thông điệp đã được chuyển đến người nhận. Hai ý nghĩa này khác nhau. Nếu không thống nhất, adapter có thể hoạt động đúng theo cách hiểu riêng nhưng vẫn gây lỗi cho thành phần gọi.

Hợp đồng nên nhỏ và hướng vào nhu cầu của bên sử dụng. Một interface gom hàng chục thao tác không liên quan khiến thành phần phải phụ thuộc vào nhiều khả năng mà nó không dùng. Ngược lại, chia một thao tác đơn giản thành quá nhiều interface nhỏ cũng làm thiết kế khó theo dõi. Hãy chọn ranh giới phản ánh một trách nhiệm cộng tác có ý nghĩa.

## 7. Kiểm thử tại ranh giới

Khi thành phần phụ thuộc vào một hợp đồng, có thể kiểm thử quy tắc của nó bằng một triển khai giả tuân thủ hợp đồng. Ví dụ:

```ts
class RecordingNotifier implements NotificationPort {
  readonly messages: NotificationMessage[] = [];

  async send(message: NotificationMessage): Promise<void> {
    this.messages.push(message);
  }
}

const notifier = new RecordingNotifier();
const service = new OrderService(notifier);

await service.confirm({ id: "ORD-42", customerEmail: "customer@example.com" });

// Kiểm tra rằng quy tắc xác nhận đã yêu cầu gửi đúng thông báo.
expect(notifier.messages).toHaveLength(1);
expect(notifier.messages[0].recipient).toBe("customer@example.com");
expect(notifier.messages[0].subject).toBe("Đơn hàng đã được xác nhận");
```

Kiểm thử này tập trung vào hành vi của `OrderService`: khi xác nhận đơn hàng, dịch vụ gửi yêu cầu thông báo với nội dung phù hợp. Nó không cần kết nối SMTP hoặc gửi email thật. Nhờ vậy, lỗi trong quy tắc nghiệp vụ có thể được phát hiện nhanh và ổn định.

Tuy nhiên, fake chỉ chứng minh thành phần gọi tương tác đúng với fake. Nó không chứng minh adapter SMTP thực sự tuân thủ hợp đồng. Vì vậy, nên bổ sung các kiểm thử phù hợp ở ranh giới:

1. **Unit test với fake hoặc stub:** kiểm tra quy tắc của thành phần gọi và các trường hợp thành công, thất bại.
2. **Contract test:** xác minh từng adapter tuân thủ cùng cách hiểu về đầu vào, đầu ra và hành vi lỗi của hợp đồng.
3. **Integration test:** kiểm tra việc kết nối với hệ thống thật hoặc môi trường tương thích, tập trung vào cấu hình, giao thức và các giả định tích hợp quan trọng.

Không nên để một bộ mock mô phỏng lại toàn bộ cách triển khai của adapter. Khi mock quá sâu vào chi tiết nội bộ, kiểm thử có thể vẫn xanh dù hành vi thực tế đã thay đổi. Hãy kiểm tra những gì thành phần cam kết ở ranh giới công khai.

## 8. Những hiểu lầm và đánh đổi thường gặp

**“Càng nhiều interface càng tốt.”** Không đúng. Abstraction không có mục đích rõ ràng làm tăng số lượng khái niệm mà người đọc phải theo dõi. Hãy tạo interface khi nó bảo vệ một ranh giới, thể hiện một vai trò hoặc giúp thay thế một phụ thuộc có lý do.

**“Dùng dependency injection là tự động có loose coupling.”** Không đúng. Nếu `OrderService` được tiêm trực tiếp một `SmtpMailer` cụ thể và gọi các chi tiết riêng của nó, coupling vẫn cao. DI chỉ cung cấp cơ chế truyền phụ thuộc; chất lượng phụ thuộc vẫn do thiết kế quyết định.

**“Các thành phần không được biết gì về nhau.”** Không thực tế. Bên gọi cần hiểu hợp đồng mà bên cung cấp cam kết. Mục tiêu là giới hạn hiểu biết vào phần ổn định và cần thiết.

**“Có thể thay bất kỳ triển khai nào mà không cần kiểm tra.”** Không đúng. Hai adapter cùng hiện thực một interface nhưng có thể khác nhau về timeout, thứ tự xử lý, độ tin cậy hoặc tác dụng phụ. Cần hợp đồng đủ rõ và kiểm thử để bảo đảm hành vi tương thích.

Liên kết lỏng cũng có chi phí: thêm interface, adapter, bước lắp ghép và gián tiếp khi lần theo luồng chạy. Với một hàm thuần nhỏ hoặc một thư viện ổn định chỉ được dùng ở một nơi, abstraction có thể chưa đem lại lợi ích. Nên ưu tiên những ranh giới có khả năng thay đổi, có tác động lớn hoặc cần kiểm thử độc lập.

## 9. Cách cải thiện một thiết kế đang liên kết chặt

Khi gặp một thành phần khó thay đổi hoặc khó kiểm thử, có thể tiến hành theo các bước sau:

1. **Xác định điểm thay đổi và tác động:** tìm phụ thuộc cụ thể nào đang khiến thay đổi lan sang nhiều thành phần hoặc buộc kiểm thử phải dùng hạ tầng thật.
2. **Làm rõ trách nhiệm:** xác định thành phần cấp cao thực sự cần khả năng gì. Tránh đưa chi tiết của nhà cung cấp vào hợp đồng nghiệp vụ.
3. **Tạo hợp đồng nhỏ:** mô tả thao tác, dữ liệu và hành vi lỗi cần thiết ở ranh giới.
4. **Đưa phụ thuộc vào từ bên ngoài:** dùng constructor injection hoặc cách tiêm phù hợp; lắp ghép triển khai ở composition root.
5. **Đóng gói chi tiết:** chuyển mã phụ thuộc SDK, giao thức hoặc cơ sở dữ liệu vào adapter, giữ chúng sau ranh giới đã chọn.
6. **Kiểm thử cả hai phía:** kiểm thử quy tắc của bên gọi bằng fake, sau đó kiểm thử adapter theo hợp đồng và tích hợp cần thiết.
7. **Đánh giá lại chi phí:** xác nhận ranh giới mới làm giảm phạm vi ảnh hưởng và tăng khả năng kiểm thử mà không tạo ra quá nhiều lớp trung gian.

Ví dụ, nếu việc đổi nhà cung cấp thanh toán khiến nhiều lớp nghiệp vụ phải sửa, hãy tìm các nơi đang gọi SDK trực tiếp. Xác định một hợp đồng thanh toán phản ánh nhu cầu của nghiệp vụ, chuyển lời gọi SDK vào adapter, tiêm adapter vào thành phần sử dụng và kiểm thử hợp đồng của adapter. Cách làm này giữ cho quy tắc nghiệp vụ ổn định hơn khi chi tiết tích hợp thay đổi.

## 10. Checklist khi thiết kế thành phần

Trước khi hoàn tất một ranh giới cộng tác, hãy tự hỏi:

- Thành phần này có một trách nhiệm dễ giải thích không?
- Nó phụ thuộc vào hợp đồng hay vào chi tiết triển khai của thành phần khác?
- Hợp đồng có thể được hiểu và kiểm thử mà không cần biết nội bộ của adapter không?
- Các phụ thuộc bắt buộc có được thể hiện rõ qua đầu vào hoặc constructor không?
- Lỗi, timeout, tác dụng phụ và ý nghĩa kết quả đã được thống nhất chưa?
- Có thể thay một triển khai bằng fake hoặc adapter khác mà không sửa quy tắc nghiệp vụ không?
- Các kiểm thử có xác minh hành vi tại ranh giới thay vì phụ thuộc vào chi tiết nội bộ không?

Liên kết lỏng là một quyết định về cách quản lý phụ thuộc trong suốt vòng đời phần mềm. Khi các thành phần có trách nhiệm rõ, che giấu được chi tiết nội bộ và cộng tác qua hợp đồng ổn định, nhóm phát triển có thể thay đổi từng phần với phạm vi ảnh hưởng dễ dự đoán hơn, đồng thời duy trì khả năng kiểm thử và bảo trì của hệ thống.
