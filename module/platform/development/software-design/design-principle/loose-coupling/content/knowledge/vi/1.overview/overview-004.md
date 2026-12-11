# Mục tiêu giảm hiểu biết về chi tiết và giảm ràng buộc thay đổi

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Tổng quan**. Module hướng dẫn thiết kế các thành phần liên kết lỏng để hạn chế tác động dây chuyền khi thay đổi cách triển khai, đồng thời giữ hợp đồng cộng tác rõ ràng. Người học sẽ nhận diện phụ thuộc chặt và vận dụng encapsulation, Dependency Inversion, dependency injection cùng kiểm thử tại ranh giới để cải thiện khả năng bảo trì.

## 1. Vì sao cần giảm hiểu biết về chi tiết?

Một thành phần phải biết càng nhiều chi tiết nội bộ của thành phần khác thì càng dễ bị ảnh hưởng khi những chi tiết đó thay đổi. Ví dụ, một dịch vụ xử lý đơn hàng có thể biết lớp gửi email cụ thể, cách khởi tạo SDK SMTP, tên cấu hình máy chủ, cấu trúc yêu cầu của nhà cung cấp và các mã lỗi riêng của SDK. Khi nhà cung cấp thay đổi API hoặc hệ thống chuyển sang gửi thông báo qua một kênh khác, dịch vụ xử lý đơn hàng cũng phải thay đổi dù quy tắc nghiệp vụ đặt hàng không đổi.

Đó là dấu hiệu của phụ thuộc chặt: một thành phần phụ thuộc vào nhiều quyết định triển khai của thành phần khác. Sự phụ thuộc không chỉ nằm ở việc gọi một phương thức. Nó còn nằm trong những giả định về kiểu dữ liệu, thứ tự gọi, cách tạo đối tượng, giao thức truyền thông, định dạng lỗi và vòng đời của tài nguyên.

Thiết kế liên kết lỏng hướng đến hai mục tiêu có liên quan nhưng không đồng nhất:

1. **Giảm hiểu biết về chi tiết:** thành phần chỉ biết những thông tin cần thiết để cộng tác, chẳng hạn một hợp đồng có ý nghĩa đối với nghiệp vụ. Nó không cần biết đối tác dùng thư viện, cơ sở dữ liệu hay giao thức nào ở bên trong.
2. **Giảm ràng buộc thay đổi:** khi một chi tiết triển khai thay đổi, số thành phần cần sửa và kiểm thử lại được giới hạn trong phạm vi hợp lý. Một thay đổi ở bộ điều hợp gửi email không nên buộc quy tắc tính tổng tiền của đơn hàng phải thay đổi.

Mục tiêu không phải là xóa bỏ mọi phụ thuộc. Các thành phần vẫn cần cộng tác và phải thống nhất một hợp đồng. Điều cần giảm là mức độ phụ thuộc vào những quyết định dễ thay đổi và phạm vi lan truyền của thay đổi đó.

## 2. Phân biệt phụ thuộc vào hợp đồng và phụ thuộc vào triển khai

Hãy xét hai cách tổ chức một dịch vụ đặt hàng có nhiệm vụ gửi biên nhận.

| Khía cạnh | Phụ thuộc chặt | Liên kết lỏng |
| --- | --- | --- |
| Đối tượng được sử dụng | Lớp SMTP cụ thể | Hợp đồng thông báo biên nhận |
| Khởi tạo phụ thuộc | Dịch vụ tự tạo SDK và đọc cấu hình máy chủ | Thành phần khởi tạo ứng dụng cung cấp đối tượng phù hợp |
| Kiểu dữ liệu | Kiểu yêu cầu và phản hồi riêng của nhà cung cấp | Dữ liệu thông báo do ứng dụng định nghĩa |
| Xử lý lỗi | Quy tắc nghiệp vụ hiểu mã lỗi riêng của SDK | Bộ điều hợp chuyển lỗi sang cách biểu đạt đã thống nhất |
| Thay nhà cung cấp | Có thể phải sửa dịch vụ đặt hàng và các bài kiểm thử của nó | Thường chỉ cần thay bộ điều hợp và cấu hình lắp ghép |

Một giao diện chưa chắc đã tạo ra liên kết lỏng. Nếu giao diện trả về kiểu dữ liệu của SDK, nhận một đối tượng cấu hình riêng của nhà cung cấp hoặc để lộ các ngoại lệ đặc thù, bên gọi vẫn phải hiểu chi tiết triển khai. Hợp đồng tốt phải che giấu được những chi tiết mà bên gọi không cần biết.

Có thể dùng câu hỏi sau để đánh giá một ranh giới: **Nếu thay đổi công nghệ bên trong mà vẫn giữ nguyên ý nghĩa nghiệp vụ, bên gọi có phải thay đổi không?** Nếu câu trả lời thường xuyên là có, ranh giới đang để lộ quá nhiều chi tiết hoặc hợp đồng chưa ổn định.

## 3. Dùng hợp đồng rõ ràng để giới hạn hiểu biết

Hợp đồng cộng tác mô tả điều bên gọi có thể yêu cầu và điều bên cung cấp cam kết thực hiện. Hợp đồng nên thể hiện ý định của nghiệp vụ thay vì sao chép API của một thư viện.

Một hợp đồng hữu ích thường làm rõ:

- **Trách nhiệm:** thành phần cung cấp chịu trách nhiệm cho việc gì và không chịu trách nhiệm cho việc gì.
- **Đầu vào và đầu ra:** dữ liệu nào cần thiết, dữ liệu nào được trả về và ý nghĩa của từng trường.
- **Điều kiện và bất biến:** điều kiện để thao tác hợp lệ, trạng thái nào phải được duy trì.
- **Lỗi:** những trường hợp thất bại mà bên gọi cần xử lý và cách chúng được biểu đạt.
- **Thời điểm hoàn tất:** thao tác hoàn tất ngay, bất đồng bộ hay chỉ mới được tiếp nhận để xử lý sau.
- **Tính lặp lại:** gọi lại cùng một yêu cầu có tạo ra tác dụng phụ trùng lặp hay không, nếu điều đó quan trọng với nghiệp vụ.

Hợp đồng không cần mô tả mọi chi tiết nội bộ. Nó cần đủ rõ để hai phía có thể phát triển và kiểm thử độc lập. Ví dụ, hợp đồng thông báo biên nhận có thể nói rằng hệ thống gửi thông báo cho người nhận và báo lỗi nếu không thể tiếp nhận yêu cầu. Nó không cần công khai tên máy chủ SMTP, cấu trúc gói tin hay lớp kết nối của SDK.

```mermaid
flowchart LR
    A[OrderService] -->|gọi hợp đồng| B[ReceiptNotifier]
    C[SmtpReceiptNotifier] -->|thực thi| B
    C --> D[SMTP SDK]
    E[Composition Root] -->|cung cấp phụ thuộc| A
    E -->|lắp ghép| C
```

Trong sơ đồ, `OrderService` biết hợp đồng `ReceiptNotifier`. Bộ điều hợp `SmtpReceiptNotifier` thực hiện hợp đồng và biết chi tiết của SDK. Thành phần khởi tạo ứng dụng lắp ghép các đối tượng cụ thể. Nhờ đó, hiểu biết về SMTP được tập trung ở nơi có trách nhiệm xử lý SMTP.

## 4. Áp dụng Dependency Inversion và Dependency Injection

Hai khái niệm này thường đi cùng nhau nhưng giải quyết hai vấn đề khác nhau.

### 4.1. Dependency Inversion Principle (DIP)

Dependency Inversion Principle yêu cầu các chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp. Cả hai phía nên phụ thuộc vào một abstraction phù hợp. Abstraction diễn đạt nhu cầu của phía sử dụng; chi tiết triển khai thực hiện abstraction đó.

Ví dụ dưới đây cho thấy một dịch vụ nghiệp vụ phụ thuộc trực tiếp vào thư viện gửi email:

```ts
import { SmtpClient } from "smtp-sdk";

class OrderService {
  private readonly mailer = new SmtpClient({
    host: process.env.SMTP_HOST,
    user: process.env.SMTP_USER,
    password: process.env.SMTP_PASSWORD,
  });

  async completeOrder(order: Order): Promise<void> {
    // Lưu trạng thái hoàn tất của đơn hàng.
    await this.mailer.sendMail({
      to: order.customerEmail,
      subject: "Biên nhận đơn hàng",
      text: `Đơn hàng ${order.id} đã hoàn tất.`,
    });
  }
}
```

`OrderService` đang đảm nhận cả chính sách hoàn tất đơn hàng lẫn chi tiết kết nối SMTP. Nó biết cách khởi tạo SDK, nguồn cấu hình và cấu trúc yêu cầu gửi email. Thay SDK hoặc chuyển sang một kênh thông báo khác có thể buộc lớp nghiệp vụ phải thay đổi.

Ta có thể đảo chiều phụ thuộc bằng một hợp đồng do phía nghiệp vụ cần dùng định nghĩa:

```ts
type ReceiptNotice = {
  orderId: string;
  recipient: string;
};

interface ReceiptNotifier {
  notifyReceipt(notice: ReceiptNotice): Promise<void>;
}

class OrderService {
  constructor(private readonly notifier: ReceiptNotifier) {}

  async completeOrder(order: Order): Promise<void> {
    // Lưu trạng thái hoàn tất và áp dụng quy tắc nghiệp vụ.
    await this.notifier.notifyReceipt({
      orderId: order.id,
      recipient: order.customerEmail,
    });
  }
}
```

`OrderService` chỉ biết `ReceiptNotifier` và dữ liệu thông báo có ý nghĩa với ứng dụng. Nó không cần biết thông báo được gửi qua SMTP, API HTTP hay một hàng đợi tin nhắn.

Bộ điều hợp cụ thể hiện thực hợp đồng và giữ chi tiết nhà cung cấp ở phía hạ tầng:

```ts
class SmtpReceiptNotifier implements ReceiptNotifier {
  constructor(
    private readonly client: SmtpClient,
    private readonly sender: string,
  ) {}

  async notifyReceipt(notice: ReceiptNotice): Promise<void> {
    await this.client.sendMail({
      from: this.sender,
      to: notice.recipient,
      subject: "Biên nhận đơn hàng",
      text: `Đơn hàng ${notice.orderId} đã hoàn tất.`,
    });
  }
}
```

Nếu ứng dụng chuyển sang nhà cung cấp khác, có thể tạo một bộ điều hợp mới cùng hiện thực `ReceiptNotifier`. Miễn là bộ điều hợp tuân thủ cùng hợp đồng, `OrderService` không cần biết sự thay đổi đó.

### 4.2. Dependency Injection (DI)

Dependency Injection là cách cung cấp phụ thuộc từ bên ngoài vào thành phần cần sử dụng nó. Ví dụ trên dùng constructor injection: `OrderService` nhận `ReceiptNotifier` qua hàm khởi tạo.

Việc tạo đối tượng cụ thể được tập trung tại composition root, tức nơi lắp ghép các thành phần của ứng dụng:

```ts
const smtpClient = new SmtpClient(smtpConfig);
const notifier: ReceiptNotifier = new SmtpReceiptNotifier(
  smtpClient,
  mailConfig.sender,
);
const orderService = new OrderService(notifier);
```

Composition root có thể nằm trong tệp khởi động ứng dụng, một factory hoặc cấu hình của DI container. DI container là công cụ tùy chọn; có thể truyền phụ thuộc thủ công khi ứng dụng nhỏ. Điều quan trọng là thành phần nghiệp vụ không tự tìm hoặc tự tạo mọi phụ thuộc cụ thể của nó.

Một số hình thức DI phổ biến:

- **Constructor injection:** truyền phụ thuộc khi tạo đối tượng. Đây thường là lựa chọn tốt khi phụ thuộc là bắt buộc, vì đối tượng không thể được tạo ở trạng thái thiếu phụ thuộc.
- **Method injection:** truyền phụ thuộc vào một phương thức khi chỉ một thao tác cụ thể cần nó.
- **Property injection:** gán phụ thuộc qua thuộc tính. Cách này có thể hữu ích trong một số framework, nhưng dễ tạo đối tượng ở trạng thái chưa hoàn chỉnh nếu phụ thuộc thực sự là bắt buộc.

DIP định hướng cấu trúc phụ thuộc; DI là kỹ thuật cung cấp đối tượng để cấu trúc đó hoạt động. Có thể áp dụng DIP mà không cần DI container, và việc dùng DI container tự nó không bảo đảm thiết kế đã tuân thủ DIP.

## 5. Encapsulation giúp che giấu quyết định dễ thay đổi

Encapsulation (đóng gói) là tổ chức dữ liệu và hành vi cùng với các quy tắc bảo vệ chúng, đồng thời giới hạn cách phần còn lại của hệ thống tương tác. Một thành phần được đóng gói tốt cung cấp bề mặt sử dụng nhỏ và có ý nghĩa; phần triển khai bên trong có thể thay đổi mà không buộc bên gọi biết về thay đổi đó.

Ví dụ, thay vì cho các thành phần khác tự truy cập cấu trúc lưu trữ đơn hàng, một module có thể cung cấp các thao tác như `findOrder`, `completeOrder` hoặc `cancelOrder`. Module tự kiểm soát cách đọc, ghi, kiểm tra trạng thái và duy trì bất biến. Sau này, module có thể đổi từ một cơ sở dữ liệu sang một cơ chế lưu trữ khác mà các bên gọi vẫn sử dụng cùng hợp đồng.

Đóng gói không chỉ là đặt thuộc tính thành `private`. Nếu một API công khai trả về đối tượng ORM, đối tượng SDK hoặc cấu trúc dữ liệu nội bộ có thể bị bên ngoài sửa trực tiếp, chi tiết vẫn đang rò rỉ qua ranh giới. Cần xem xét cả kiểu dữ liệu, ngoại lệ, sự kiện và quy tắc vòng đời mà API để lộ.

Một ranh giới đóng gói tốt thường có các đặc điểm:

- Công khai đúng những thao tác mà bên gọi cần.
- Giữ dữ liệu nội bộ và quy tắc bất biến dưới quyền kiểm soát của thành phần sở hữu.
- Chuyển đổi kiểu dữ liệu bên ngoài thành kiểu dữ liệu phù hợp với hợp đồng của ứng dụng.
- Không buộc bên gọi quản lý tài nguyên hoặc thứ tự gọi nội bộ nếu trách nhiệm đó thuộc về thành phần cung cấp.
- Cho phép thay đổi cấu trúc bên trong mà không làm thay đổi ý nghĩa của hợp đồng công khai.

## 6. Kiểm thử tại ranh giới để xác nhận mức độ độc lập

Thiết kế liên kết lỏng giúp kiểm thử các thành phần độc lập hơn. Mỗi loại kiểm thử nên tập trung vào một trách nhiệm và xác nhận hợp đồng ở đúng ranh giới.

### 6.1. Kiểm thử đơn vị với một phụ thuộc giả

Trong kiểm thử `OrderService`, ta quan tâm quy tắc hoàn tất đơn hàng và việc yêu cầu gửi biên nhận được tạo đúng. Không cần kết nối SMTP thật. Có thể truyền một fake thực hiện hợp đồng:

```ts
const notices: ReceiptNotice[] = [];

const fakeNotifier: ReceiptNotifier = {
  async notifyReceipt(notice) {
    notices.push(notice);
  },
};

const service = new OrderService(fakeNotifier);
await service.completeOrder(order);

assert.equal(notices.length, 1);
assert.deepEqual(notices[0], {
  orderId: order.id,
  recipient: order.customerEmail,
});
```

Fake ở đây là một đối tượng hoạt động theo hợp đồng nhưng không gọi nhà cung cấp bên ngoài. Kiểm thử có thể xác nhận dữ liệu và thời điểm cộng tác mà không phụ thuộc vào mạng, tài khoản SMTP hay trạng thái của nhà cung cấp. Nếu nghiệp vụ quy định rằng lỗi thông báo phải ảnh hưởng đến kết quả hoàn tất đơn hàng, kiểm thử cũng cần xác nhận cách lỗi đó được truyền hoặc xử lý. Không nên âm thầm bỏ qua lỗi chỉ để bài kiểm thử dễ chạy.

### 6.2. Kiểm thử bộ điều hợp và hợp đồng

Bộ điều hợp `SmtpReceiptNotifier` cần được kiểm thử riêng để xác nhận nó chuyển dữ liệu nghiệp vụ thành yêu cầu của SDK đúng cách, cấu hình người gửi chính xác và chuyển lỗi theo hợp đồng đã công bố. Có thể dùng máy chủ SMTP giả hoặc môi trường kiểm thử tích hợp.

Kiểm thử hợp đồng xác nhận một cách triển khai tuân thủ hành vi mà abstraction cam kết. Ví dụ, nếu hợp đồng quy định phương thức chỉ hoàn tất khi nhà cung cấp đã tiếp nhận thông báo, mọi bộ điều hợp phải giữ đúng ý nghĩa đó. Chỉ kiểm tra rằng lớp có phương thức cùng tên là chưa đủ; hành vi, lỗi và điều kiện hoàn tất cũng phải nhất quán.

### 6.3. Kiểm thử ranh giới kiến trúc

Với hệ thống lớn, có thể thêm kiểm tra kiến trúc để ngăn module nghiệp vụ import trực tiếp SDK hạ tầng hoặc truy cập bảng dữ liệu của module khác. Các kiểm tra này giúp duy trì quy tắc phụ thuộc khi mã nguồn phát triển và nhiều người cùng làm việc.

Không cần mock mọi đối tượng. Nên dùng fake hoặc mock tại ranh giới có ý nghĩa, chẳng hạn hệ thống bên ngoài, đồng hồ, hàng đợi hoặc cổng lưu trữ. Những đối tượng thuần túy, ổn định và nằm trong cùng một đơn vị nghiệp vụ thường có thể dùng trực tiếp. Quá nhiều mock khiến kiểm thử phụ thuộc vào cách cài đặt nội bộ và dễ hỏng khi refactor dù hành vi bên ngoài không đổi.

## 7. Dấu hiệu nhận biết ràng buộc thay đổi quá lớn

Các dấu hiệu sau cho thấy một thành phần có thể đang biết quá nhiều về thành phần khác:

- Lớp nghiệp vụ tự khởi tạo SDK, kết nối cơ sở dữ liệu hoặc client HTTP.
- Nhiều module cùng đọc cấu hình hoặc xử lý mã lỗi riêng của một nhà cung cấp.
- Kiểu dữ liệu của ORM, framework hoặc SDK xuất hiện xuyên qua nhiều lớp nghiệp vụ.
- Một thay đổi nhỏ ở một module buộc phải sửa nhiều module không liên quan về trách nhiệm.
- Kiểm thử đơn vị cần mạng, tài khoản thật hoặc một hệ thống bên ngoài chỉ vì phụ thuộc không thể thay thế.
- Người phát triển phải đọc mã nguồn nội bộ của thành phần khác mới biết cách gọi API công khai.
- Các bài kiểm thử thất bại sau một refactor nội bộ dù hành vi quan sát được của hệ thống không đổi.

Một dấu hiệu riêng lẻ chưa đủ để kết luận thiết kế sai. Hãy truy nguyên giả định nào đang lan qua ranh giới và xác định bên nào thực sự cần biết giả định đó.

## 8. Cách cải thiện một phụ thuộc đang chặt

Có thể tiến hành refactor theo trình tự sau:

1. **Xác định trách nhiệm và điểm thay đổi:** tìm phần chính sách nghiệp vụ cần được bảo vệ và phần chi tiết có khả năng thay đổi, chẳng hạn nhà cung cấp email, cơ sở dữ liệu hoặc giao thức.
2. **Tìm hiểu bên gọi thực sự cần gì:** liệt kê thao tác, dữ liệu và kết quả mà bên gọi sử dụng. Loại bỏ những thông tin chỉ phục vụ triển khai nội bộ.
3. **Định nghĩa hợp đồng nhỏ và rõ nghĩa:** dùng tên theo ngôn ngữ nghiệp vụ, thống nhất kiểu dữ liệu, điều kiện hoàn tất và cách biểu đạt lỗi.
4. **Di chuyển chi tiết vào bộ điều hợp:** để bộ điều hợp chịu trách nhiệm chuyển đổi giữa hợp đồng của ứng dụng và API của công nghệ bên ngoài.
5. **Cung cấp phụ thuộc từ composition root:** dùng constructor injection hoặc một cơ chế DI phù hợp để lắp ghép đối tượng cụ thể.
6. **Kiểm thử từng phía:** kiểm thử quy tắc nghiệp vụ bằng fake; kiểm thử bộ điều hợp với môi trường tích hợp hoặc hợp đồng; kiểm tra quy tắc phụ thuộc nếu cần.
7. **Đánh giá tác động thay đổi:** thử thay một chi tiết triển khai hoặc dùng một fake khác. Nếu bên gọi vẫn giữ nguyên, ranh giới đã giảm được hiểu biết về chi tiết.

Refactor nên diễn ra từng bước nhỏ. Có thể giữ hành vi hiện tại, đưa phụ thuộc ra constructor trước, sau đó mới thiết kế lại hợp đồng và di chuyển chuyển đổi dữ liệu. Mỗi bước cần giữ cho hệ thống ở trạng thái có thể kiểm thử.

## 9. Những cách áp dụng dễ gây phản tác dụng

**Tạo interface cho mọi lớp:** Abstraction có chi phí về số lượng khái niệm và mức độ gián tiếp. Chỉ nên tạo ranh giới khi có lý do: một chi tiết có khả năng thay đổi, một trách nhiệm cần cô lập, một phụ thuộc bên ngoài hoặc một điểm cần thay thế trong kiểm thử. Một lớp đơn giản, ổn định và chỉ có một cách triển khai có thể không cần interface riêng.

**Hợp đồng quá tổng quát:** Một interface như `IManager` hoặc `IProcessor` không nói rõ trách nhiệm. Hợp đồng nên thể hiện khả năng mà bên gọi cần, ví dụ `ReceiptNotifier` hoặc `OrderRepository`, thay vì gom nhiều việc không liên quan vào một API.

**Để lộ kiểu dữ liệu của nhà cung cấp:** Đặt một interface ở giữa nhưng vẫn truyền nguyên đối tượng SDK hoặc ngoại lệ của SDK qua ranh giới chỉ tạo cảm giác trừu tượng. Bộ điều hợp cần chuyển đổi các kiểu đó sang kiểu dữ liệu và lỗi mà ứng dụng kiểm soát.

**Dùng service locator hoặc biến toàn cục để che việc tạo phụ thuộc:** Thành phần có thể trông như không nhận phụ thuộc, nhưng bên trong lại truy cập container toàn cục để tìm lớp cụ thể. Điều này làm phụ thuộc khó nhìn thấy và khiến kiểm thử khó thiết lập. Constructor injection thường thể hiện rõ các yêu cầu của đối tượng hơn.

**Tạo quá nhiều tầng trung gian:** Một abstraction không có ý nghĩa, chỉ chuyển tiếp từng lời gọi mà không bảo vệ hợp đồng hoặc cô lập thay đổi, có thể làm mã khó đọc hơn. Mỗi ranh giới nên có trách nhiệm cụ thể.

**Hiểu liên kết lỏng là không có quy tắc:** Các thành phần vẫn phải thống nhất dữ liệu, hành vi và thời điểm cộng tác. Một hợp đồng mơ hồ sẽ khiến các phía phải đoán ý nhau, làm tăng rủi ro thay đổi thay vì giảm nó.

## 10. Tiêu chí tự đánh giá

Khi xem xét một thiết kế, hãy tự hỏi:

- Thành phần này đang phụ thuộc vào nhu cầu nghiệp vụ hay một chi tiết công nghệ?
- Nó có biết cách tạo, cấu hình hoặc quản lý vòng đời của đối tượng mà nó chỉ cần sử dụng không?
- Kiểu dữ liệu, lỗi hoặc giao thức riêng của một thư viện có bị rò rỉ qua ranh giới không?
- Hợp đồng có mô tả đủ rõ trách nhiệm, đầu vào, đầu ra và điều kiện thất bại không?
- Có thể thay bộ điều hợp bằng một fake trong kiểm thử mà không sửa mã nghiệp vụ không?
- Nếu thay công nghệ bên trong, những thành phần nào thực sự cần thay đổi?
- Các bài kiểm thử đang xác nhận hành vi qua hợp đồng hay đang phụ thuộc vào cấu trúc nội bộ?

Một thiết kế có liên kết lỏng khi các thành phần biết đủ để cộng tác qua hợp đồng ổn định, còn các quyết định triển khai dễ thay đổi được giữ bên trong ranh giới sở hữu chúng. Khi đó, thay đổi có xu hướng tập trung ở nơi chứa chi tiết thay đổi; quy tắc nghiệp vụ, các bên gọi và kiểm thử của chúng ít bị ảnh hưởng hơn. Đây là cơ sở để hệ thống dễ bảo trì và phát triển theo thời gian.
