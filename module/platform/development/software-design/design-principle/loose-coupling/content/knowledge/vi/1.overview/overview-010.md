# Thuật ngữ và thứ tự học từ nhận diện phụ thuộc đến cải tiến thiết kế

## Mục tiêu bài học

Trong nguyên tắc **Loose Coupling (liên kết lỏng)**, mục tiêu là giảm tác động dây chuyền khi một thành phần thay đổi, đồng thời giữ hợp đồng cộng tác giữa các thành phần rõ ràng. Một hệ thống vẫn cần các thành phần phụ thuộc và gọi nhau; thiết kế tốt giúp những phụ thuộc đó có phạm vi nhỏ, được thể hiện tường minh và đi qua những ranh giới ổn định.

Sau bài này, bạn có thể:

- Phân biệt phụ thuộc, mức độ liên kết và tính kết dính của một thành phần.
- Nhận ra dấu hiệu một thành phần đang phụ thuộc quá sâu vào chi tiết triển khai của thành phần khác.
- Giải thích vai trò của encapsulation, abstraction, Dependency Inversion Principle (DIP) và Dependency Injection (DI).
- Chọn thứ tự cải tiến từ việc lập bản đồ phụ thuộc đến kiểm thử ranh giới.

## 1. Các thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa | Câu hỏi giúp nhận diện |
|---|---|---|
| Thành phần (component) | Một đơn vị có trách nhiệm tương đối rõ, chẳng hạn class, module, package hoặc service. | Thành phần này chịu trách nhiệm cho việc gì? |
| Phụ thuộc (dependency) | Quan hệ trong đó một thành phần cần thành phần khác để biên dịch, chạy hoặc hoàn thành công việc. | A cần biết hoặc sử dụng điều gì từ B? |
| Liên kết (coupling) | Mức độ các thành phần bị ràng buộc với nhau. Liên kết càng chặt thì thay đổi ở một nơi càng dễ buộc nơi khác phải đổi theo. | Nếu B thay đổi, A có phải thay đổi hoặc kiểm thử lại không? |
| Tính kết dính (cohesion) | Mức độ các trách nhiệm bên trong một thành phần cùng phục vụ một mục đích. | Các chức năng trong A có thuộc về cùng một trách nhiệm không? |
| Hợp đồng (contract) | Cam kết mà bên cung cấp đưa ra cho bên sử dụng: thao tác, dữ liệu vào/ra, lỗi có thể xảy ra và ý nghĩa của hành vi. | Bên sử dụng cần biết điều gì để dùng thành phần này đúng? |
| Chi tiết triển khai (implementation detail) | Cách một thành phần thực hiện công việc nhưng không cần được bên sử dụng biết đến. | Có thông tin nội bộ nào đang rò rỉ qua ranh giới không? |
| Trừu tượng (abstraction) | Mô tả hành vi cần thiết mà không buộc bên sử dụng biết cách thực hiện. Interface hoặc port thường là một cách biểu đạt trừu tượng. | Có thể mô tả nhu cầu bằng một hợp đồng nhỏ hơn không? |
| Đóng gói (encapsulation) | Giữ trạng thái và cách triển khai bên trong một ranh giới, chỉ công khai những gì bên ngoài cần dùng. | Thành phần có thể đổi cấu trúc nội bộ mà không làm hỏng bên gọi không? |

**Phụ thuộc không đồng nghĩa với liên kết chặt.** Một `CheckoutService` cần lưu đơn hàng nên phải phụ thuộc vào khả năng lưu trữ. Nếu nó chỉ biết hợp đồng `OrderRepository`, nó ít bị ràng buộc hơn so với trường hợp phải biết lớp MySQL, câu lệnh SQL, cấu trúc bảng và cách tạo kết nối.

**Liên kết và tính kết dính cũng là hai khái niệm khác nhau.** Liên kết nói về quan hệ giữa các thành phần; tính kết dính nói về sự thống nhất trách nhiệm bên trong một thành phần. Một module có thể ít phụ thuộc ra ngoài nhưng vẫn khó bảo trì nếu nó gom nhiều trách nhiệm không liên quan. Thiết kế tốt thường hướng tới liên kết vừa đủ giữa các thành phần và tính kết dính cao bên trong từng thành phần.

## 2. Nhận diện phụ thuộc trước khi sửa thiết kế

Đừng bắt đầu bằng việc tạo interface hoặc thêm một framework DI. Trước hết, hãy chọn một luồng nghiệp vụ cụ thể và tìm xem các thành phần cần nhau ở đâu.

Ví dụ với luồng thanh toán đơn hàng:

```mermaid
flowchart LR
    UI[CheckoutController] --> S[CheckoutService]
    S --> R[MySqlOrderRepository]
    S --> N[SmtpReceiptSender]
    R --> DB[(Database)]
    N --> SMTP[Mail server]
```

Sơ đồ này giúp nhìn thấy các cạnh phụ thuộc. Với mỗi cạnh A → B, hãy hỏi:

1. A cần hành vi nào của B?
2. A đang gọi một hợp đồng ổn định hay đang truy cập chi tiết của B?
3. A có tự tạo B, tự cấu hình B hoặc tự quản lý vòng đời của B không?
4. Khi B thay đổi, những thành phần nào phải sửa, biên dịch hoặc kiểm thử lại?

Phân biệt hai góc nhìn khi lập bản đồ:

- **Phụ thuộc trong mã nguồn:** module cần import một kiểu, package hoặc API của module khác.
- **Phụ thuộc lúc chạy:** một đối tượng gọi đối tượng khác, cần dịch vụ bên ngoài hoặc cần một thứ tự thao tác nhất định.

Hai góc nhìn có liên quan nhưng không luôn trùng nhau. Chẳng hạn, `CheckoutService` có thể chỉ tham chiếu interface `OrderRepository` trong mã nguồn, trong khi lúc chạy một đối tượng `MySqlOrderRepository` được truyền vào để thực hiện việc lưu dữ liệu.

### Những dạng liên kết chặt thường gặp

Các dạng dưới đây là những góc nhìn thực tế để rà soát, không phải danh sách phân loại duy nhất hay loại trừ lẫn nhau.

| Dấu hiệu | Ví dụ | Vì sao gây khó bảo trì |
|---|---|---|
| Phụ thuộc trực tiếp vào lớp cụ thể | `CheckoutService` tự gọi `new MySqlOrderRepository()`. | Đổi cơ sở dữ liệu có thể buộc sửa logic nghiệp vụ. |
| Biết cấu trúc nội bộ | Bên gọi sửa trực tiếp field hoặc dựa vào bảng, ORM entity nội bộ của bên cung cấp. | Thay đổi cách lưu trữ có thể làm hỏng nhiều nơi. |
| Chia sẻ trạng thái có thể thay đổi | Nhiều module cùng ghi vào biến toàn cục hoặc một object dùng chung. | Khó xác định ai đã thay đổi dữ liệu và thứ tự nào gây ra lỗi. |
| Phụ thuộc điều khiển | Bên gọi truyền nhiều cờ như `mode`, `step`, `skipValidation` để điều khiển từng bước nội bộ của bên được gọi. | Bên gọi phải hiểu quy trình bên trong và dễ vỡ khi quy trình đổi. |
| Phụ thuộc thứ tự hoặc thời điểm | Phải gọi `initialize()` trước `save()`, hoặc phải chờ một dịch vụ khác sẵn sàng theo cách không được mô tả rõ. | Luồng chạy trở nên mong manh và khó kiểm thử độc lập. |
| Hợp đồng dữ liệu bị rò rỉ | Nhiều module cùng phụ thuộc vào một ORM model hoặc schema lưu trữ. | Thay đổi dữ liệu nội bộ lan sang các lớp khác. |

Một phụ thuộc riêng lẻ chưa đủ để kết luận thiết kế kém. Hãy xem xét mức độ biến động của thành phần được phụ thuộc, số nơi bị ảnh hưởng, chi phí kiểm thử và mức độ khó hiểu của hợp đồng. Một phụ thuộc ổn định, rõ ràng và có phạm vi nhỏ có thể hoàn toàn hợp lý.

## 3. Thứ tự học và cải tiến thiết kế

Trình tự dưới đây đi từ quan sát đến thay đổi. Mỗi bước tạo ra thông tin cần thiết cho bước tiếp theo.

### Bước 1: Chọn một thay đổi có khả năng xảy ra

Chọn một tình huống cụ thể, chẳng hạn thay MySQL bằng một kho lưu trữ khác, đổi nhà cung cấp gửi email hoặc thay quy tắc tính phí. Xác định phần nào được kỳ vọng thay đổi và phần nào nên giữ nguyên.

Việc chọn tình huống giúp đánh giá thiết kế dựa trên một lý do thực tế. Không cần tối ưu mọi phụ thuộc cùng lúc.

### Bước 2: Lập bản đồ và lần theo phụ thuộc

Vẽ các thành phần tham gia vào luồng, sau đó đánh dấu chiều phụ thuộc trong mã nguồn và chiều gọi lúc chạy. Đọc các điểm tạo đối tượng, import, truy cập trạng thái chung và gọi API bên ngoài.

Kết quả cần có là một danh sách ngắn các cạnh đáng chú ý, ví dụ: `CheckoutService` tự tạo repository cụ thể; controller biết cấu trúc dữ liệu lưu trữ; kiểm thử nghiệp vụ cần khởi động cơ sở dữ liệu thật.

### Bước 3: Đánh giá tác động thay đổi

Với từng cạnh, ước lượng:

- **Phạm vi ảnh hưởng:** thay đổi ở B có thể lan tới bao nhiêu thành phần A?
- **Mức độ hiểu biết:** A phải biết bao nhiêu chi tiết của B?
- **Khả năng thay thế:** có thể thay B bằng một cách triển khai khác mà không sửa A không?
- **Khả năng kiểm thử:** có thể kiểm thử A độc lập bằng một đối tượng thay thế đơn giản không?

Ưu tiên cạnh gây lan truyền thay đổi, làm lộ chi tiết nội bộ hoặc khiến kiểm thử phụ thuộc vào hạ tầng. Đây là cách tìm đúng điểm cần cải tiến thay vì tạo thêm lớp trừu tượng ở mọi nơi.

### Bước 4: Đóng gói chi tiết và xác định hợp đồng

Giữ dữ liệu và quyết định triển khai bên trong thành phần sở hữu chúng. Bên ngoài chỉ nên thấy những thao tác cần thiết cho công việc của nó.

Ví dụ, thay vì để logic nghiệp vụ tự viết SQL hoặc nhận một ORM entity có nhiều field nội bộ, hãy cung cấp thao tác theo ngôn ngữ nghiệp vụ như `save(order)` hoặc `findById(id)`. Hợp đồng nên mô tả rõ:

- thao tác nào được hỗ trợ và dữ liệu nào được chấp nhận;
- kết quả thành công có ý nghĩa gì;
- lỗi nào có thể xảy ra và bên gọi cần xử lý ra sao;
- có bảo đảm về thứ tự, tính nhất quán hoặc tính lặp an toàn nào không, nếu nghiệp vụ cần.

Hợp đồng tốt đủ nhỏ để bên gọi không phải hiểu cách triển khai, nhưng đủ rõ để hai bên cộng tác đúng. Tránh đưa toàn bộ API của lớp cụ thể ra interface nếu bên gọi chỉ cần một vài hành vi.

### Bước 5: Áp dụng Dependency Inversion Principle (DIP)

DIP là một trong các nguyên tắc SOLID. Có thể diễn đạt ngắn gọn như sau:

1. Module cấp cao chứa chính sách hoặc quy tắc nghiệp vụ không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết kỹ thuật.
2. Cả hai nên phụ thuộc vào abstraction phù hợp.
3. Abstraction không nên phụ thuộc vào chi tiết; chi tiết triển khai phụ thuộc vào abstraction.

Ví dụ, `CheckoutService` là module cấp cao. MySQL và SMTP là chi tiết hạ tầng. Hãy để nghiệp vụ định nghĩa những khả năng nó cần, chẳng hạn `OrderRepository` và `ReceiptSender`. Các adapter MySQL và SMTP thực hiện những hợp đồng đó.

```mermaid
flowchart TB
    S[CheckoutService - nghiệp vụ] --> R[OrderRepository - hợp đồng]
    S --> N[ReceiptSender - hợp đồng]
    MR[MySqlOrderRepository - adapter] --> R
    SN[SmtpReceiptSender - adapter] --> N
```

Sơ đồ thể hiện **phụ thuộc trong mã nguồn**: module nghiệp vụ và adapter cùng biết abstraction. Khi chạy, `CheckoutService` vẫn gọi đối tượng adapter đã được cung cấp. DIP thay đổi hướng phụ thuộc của mã nguồn để chi tiết kỹ thuật có thể đổi mà không kéo logic nghiệp vụ đi theo.

Không cần tạo abstraction cho mọi class. Hãy tạo nó ở ranh giới có biến động, có chi tiết cần che giấu hoặc có nhu cầu kiểm thử/thay thế thực sự. Một interface phản ánh nhu cầu của bên sử dụng thường hữu ích hơn một interface chỉ sao chép nguyên vẹn mọi phương thức của lớp triển khai.

### Bước 6: Dùng Dependency Injection (DI) để cung cấp phụ thuộc

DI là kỹ thuật truyền một phụ thuộc từ bên ngoài vào thành phần cần nó. DIP là nguyên tắc thiết kế; DI là một cách triển khai giúp hiện thực nguyên tắc đó.

Các cách phổ biến:

- **Constructor injection:** truyền phụ thuộc qua constructor. Đây thường là lựa chọn mặc định vì phụ thuộc bắt buộc được thể hiện rõ khi tạo đối tượng.
- **Method injection:** truyền phụ thuộc vào một phương thức khi chỉ cần nó cho một thao tác cụ thể.
- **Setter/property injection:** gán sau khi tạo đối tượng. Chỉ nên dùng khi phụ thuộc thực sự tùy chọn hoặc vòng đời đòi hỏi cách này; nếu lạm dụng, đối tượng có thể tồn tại ở trạng thái chưa sẵn sàng.

Ví dụ bằng TypeScript:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface ReceiptSender {
  sendFor(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.receipts.sendFor(order);
  }
}
```

`CheckoutService` chỉ biết hai hợp đồng mà nó cần. Nó không tự tạo kết nối cơ sở dữ liệu hoặc SMTP client. Các đối tượng cụ thể được lắp ghép tại **composition root** — điểm của ứng dụng chịu trách nhiệm tạo và nối các thành phần:

```typescript
const checkoutService = new CheckoutService(
  new MySqlOrderRepository(databasePool),
  new SmtpReceiptSender(smtpClient),
);
```

Với ứng dụng nhỏ, composition root có thể chỉ là một file khởi tạo. Ứng dụng lớn có thể dùng DI container để quản lý vòng đời và cấu hình. Container là công cụ tùy chọn; nó không thay thế việc thiết kế hợp đồng rõ ràng.

**Inversion of Control (IoC)** là khái niệm rộng hơn: quyền điều khiển việc tạo, gọi hoặc điều phối được chuyển cho một cơ chế bên ngoài thành phần. DI là một cách thực hiện IoC. Tránh dùng service locator như một nơi tra cứu phụ thuộc ẩn bên trong class, vì cách đó khiến danh sách phụ thuộc khó nhìn thấy và khó kiểm thử.

### Bước 7: Kiểm thử tại ranh giới

Sau khi có hợp đồng và DI, hãy kiểm tra xem các thành phần có cộng tác đúng qua ranh giới đã công bố không. Mỗi loại kiểm thử trả lời một câu hỏi khác nhau:

| Loại kiểm thử | Kiểm tra điều gì? | Ví dụ |
|---|---|---|
| Unit test của bên sử dụng | Logic nghiệp vụ dùng hợp đồng đúng và xử lý kết quả/lỗi như mong đợi không? | Cấp một fake repository và fake sender cho `CheckoutService`. |
| Contract test của adapter | Adapter có thực hiện đúng hành vi mà hợp đồng yêu cầu không? | Chạy cùng bộ kiểm tra repository contract với adapter in-memory và adapter MySQL. |
| Integration test | Các thành phần và hạ tầng thật có kết nối đúng không? | Kiểm tra adapter MySQL với cơ sở dữ liệu thử nghiệm. |
| Contract test giữa dịch vụ | API mà bên cung cấp công bố có đáp ứng kỳ vọng của bên tiêu thụ không? | Kiểm tra cấu trúc request/response và ý nghĩa các mã lỗi của API. |

Ví dụ unit test dùng fake để kiểm tra luồng nghiệp vụ:

```typescript
const savedOrders: Order[] = [];
const sentReceipts: Order[] = [];

const service = new CheckoutService(
  { save: async (order) => { savedOrders.push(order); } },
  { sendFor: async (order) => { sentReceipts.push(order); } },
);

await service.checkout(order);

expect(savedOrders).toEqual([order]);
expect(sentReceipts).toEqual([order]);
```

Test này kiểm tra hành vi quan sát được qua hai hợp đồng. Nó không cần biết repository dùng SQL nào hoặc sender kết nối SMTP ra sao. Hãy bổ sung trường hợp lỗi quan trọng, ví dụ lưu đơn hàng thất bại thì không gửi biên nhận. Nếu nghiệp vụ yêu cầu bảo đảm giao dịch giữa lưu dữ liệu và gửi thông báo, hợp đồng và thiết kế cần mô tả rõ cách đạt bảo đảm đó; DI tự nó không giải quyết tính nhất quán phân tán.

Fake giúp kiểm tra bên sử dụng độc lập, nhưng không chứng minh adapter thật tuân thủ hợp đồng. Vì vậy, khi có nhiều adapter, hãy chạy cùng bộ contract test cho từng adapter và dùng integration test ở những điểm thực sự cần hạ tầng.

### Bước 8: Cải tiến từng phần và đánh giá lại

Thực hiện thay đổi theo lát cắt nhỏ:

1. Chọn một cạnh phụ thuộc gây tác động lớn.
2. Xác định hành vi mà bên sử dụng thực sự cần.
3. Đưa hợp đồng nhỏ vào đúng ranh giới và che giấu chi tiết triển khai.
4. Cấp phụ thuộc từ composition root bằng DI.
5. Bổ sung unit test, contract test hoặc integration test phù hợp.
6. Thử thay một adapter hoặc thay đổi chi tiết triển khai để xác nhận logic nghiệp vụ không phải sửa theo.

Sau mỗi lát cắt, đánh giá lại số thành phần bị ảnh hưởng, mức độ hiểu biết lẫn nhau và chi phí kiểm thử. Nếu số lớp trung gian tăng nhưng các thành phần vẫn phải biết chi tiết của nhau, thiết kế chưa thực sự được cải thiện.

## 4. Ví dụ tổng hợp: từ phụ thuộc cụ thể đến hợp đồng rõ ràng

Ở phiên bản đầu, service tự tạo các lớp hạ tầng:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = new MySqlOrderRepository(databasePool);
    const sender = new SmtpReceiptSender(smtpClient);

    await repository.save(order);
    await sender.sendFor(order);
  }
}
```

Vấn đề nằm ở chỗ `CheckoutService` phải biết tên và cách khởi tạo các lớp cụ thể. Nếu đổi MySQL, cấu hình kết nối hoặc nhà cung cấp email, logic nghiệp vụ cũng có thể phải sửa. Unit test của service còn phải xử lý các phụ thuộc hạ tầng được tạo ngay bên trong.

Sau khi cải tiến, service chỉ nhận những khả năng mà nó cần:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface ReceiptSender {
  sendFor(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly repository: OrderRepository,
    private readonly sender: ReceiptSender,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.repository.save(order);
    await this.sender.sendFor(order);
  }
}
```

Điểm thay đổi quan trọng:

- Hợp đồng thể hiện đúng hai nhu cầu của nghiệp vụ: lưu đơn hàng và gửi biên nhận.
- Các lớp MySQL và SMTP là adapter, có thể thay thế nếu vẫn đáp ứng hợp đồng.
- Composition root chịu trách nhiệm chọn adapter và truyền chúng vào service.
- Unit test có thể truyền fake; adapter được kiểm tra riêng bằng contract test và integration test.

Thiết kế mới vẫn có phụ thuộc: `CheckoutService` cần `OrderRepository` và `ReceiptSender`. Tuy nhiên, phụ thuộc đã tường minh và hướng vào hợp đồng ổn định. Đó là mục tiêu thực tế của liên kết lỏng.

## 5. Những nhầm lẫn cần tránh

- **Cho rằng liên kết lỏng nghĩa là không có phụ thuộc:** hệ thống cần cộng tác. Mục tiêu là quản lý phụ thuộc qua ranh giới rõ ràng.
- **Tạo interface cho mọi class:** abstraction không có lý do cụ thể sẽ tăng số lớp và làm luồng đọc khó hơn. Bắt đầu từ nơi có biến động, ranh giới hoặc nhu cầu thay thế rõ ràng.
- **Đồng nhất DIP với DI:** DIP là nguyên tắc về hướng phụ thuộc; DI là kỹ thuật cung cấp đối tượng phụ thuộc.
- **Cho rằng có DI container là đã có thiết kế tốt:** container chỉ hỗ trợ lắp ghép. Một hợp đồng quá rộng hoặc rò rỉ chi tiết vẫn tạo liên kết chặt.
- **Chỉ kiểm thử bằng mock/fake:** fake kiểm tra bên sử dụng, còn adapter thật vẫn cần contract test hoặc integration test phù hợp.
- **Đưa chi tiết hạ tầng vào mô hình nghiệp vụ:** nếu logic nghiệp vụ phải biết ORM entity, SQL, HTTP client hoặc mã lỗi riêng của nhà cung cấp, ranh giới chưa che giấu đủ chi tiết.
- **Tách thành phần quá mức:** quá nhiều lớp chuyển tiếp và interface không làm thiết kế tốt hơn nếu không giảm kiến thức cần biết hoặc tác động khi thay đổi.

## 6. Checklist tự đánh giá

Khi xem xét một luồng nghiệp vụ, hãy tự trả lời:

- [ ] Tôi đã xác định các thành phần và phụ thuộc nguồn/lúc chạy của luồng chưa?
- [ ] Tôi biết thành phần nào đang tạo hoặc cấu hình trực tiếp chi tiết hạ tầng chưa?
- [ ] Bên sử dụng chỉ thấy hành vi cần thiết qua một hợp đồng nhỏ và rõ chưa?
- [ ] Chi tiết triển khai có được đóng gói bên trong adapter hoặc module sở hữu nó không?
- [ ] Quy tắc nghiệp vụ có phụ thuộc vào abstraction phù hợp theo DIP không?
- [ ] Các phụ thuộc bắt buộc có được thể hiện tường minh, thường qua constructor injection không?
- [ ] Tôi đã kiểm tra logic bên sử dụng, việc tuân thủ hợp đồng của adapter và tích hợp hạ tầng ở đúng mức chưa?
- [ ] Có thể thay đổi một chi tiết triển khai mà không buộc các thành phần không liên quan phải sửa không?

Thứ tự ghi nhớ là: **nhận diện phụ thuộc → đánh giá tác động → đóng gói chi tiết → xác định hợp đồng → áp dụng DIP → cung cấp phụ thuộc bằng DI → kiểm thử ranh giới → cải tiến từng phần**. Đi theo thứ tự này giúp mỗi quyết định thiết kế xuất phát từ một vấn đề quan sát được và có cách kiểm chứng cụ thể.
