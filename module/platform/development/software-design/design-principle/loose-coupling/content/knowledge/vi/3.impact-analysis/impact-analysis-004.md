# Nhận diện phụ thuộc ẩn qua cấu hình, reflection và quy ước tên

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao một thành phần có thể phụ thuộc vào thành phần khác dù mã nguồn không có lời gọi hoặc import trực tiếp.
- Nhận diện phụ thuộc được tạo ra bởi cấu hình, reflection và cơ chế tự động phát hiện theo quy ước tên.
- Truy vết đường đi từ cấu hình hoặc metadata đến hành vi thực tế lúc chạy.
- Phân tích phạm vi ảnh hưởng khi đổi tên lớp, đổi khóa cấu hình hoặc thay cách đăng ký thành phần.
- Giảm phụ thuộc ẩn bằng hợp đồng rõ ràng, cấu hình có kiểu, registry tường minh và kiểm thử khởi động.

## 1. Phụ thuộc không phải lúc nào cũng hiện ra trong mã nguồn

Khi đọc một chương trình, ta thường tìm phụ thuộc bằng cách xem import, constructor và lời gọi phương thức. Tuy nhiên, hệ thống còn có thể kết nối các thành phần thông qua thông tin chỉ được diễn giải lúc chạy. Một lớp có thể không import trực tiếp adapter thanh toán, nhưng cấu hình lại chứa tên lớp adapter đó. Một handler có thể không được gọi trực tiếp, nhưng framework tự tìm và đăng ký nó vì tên lớp hoặc annotation phù hợp.

Những mối quan hệ này là **phụ thuộc ẩn (hidden dependency)**: quan hệ cộng tác tồn tại trong hành vi của hệ thống nhưng không thể nhìn thấy đầy đủ chỉ bằng cách đọc các tham chiếu tĩnh trong mã nguồn.

Ba nguồn phổ biến là:

1. **Cấu hình:** khóa cấu hình, biến môi trường, tệp cấu hình hoặc bản ghi trong cơ sở dữ liệu quyết định thành phần nào được tạo, endpoint nào được gọi hay hành vi nào được bật.
2. **Reflection (phản chiếu):** chương trình tra cứu lớp, phương thức, thuộc tính hoặc annotation bằng tên hay metadata lúc chạy, sau đó tạo đối tượng hoặc gọi hành vi mà trình biên dịch không thể hiện thành tham chiếu trực tiếp.
3. **Quy ước tên (naming convention):** framework hoặc ứng dụng tự phát hiện thành phần dựa trên tên lớp, tên phương thức, tên tệp, vị trí thư mục hoặc cấu trúc module.

Các cơ chế này có ích. Chúng giúp mở rộng hệ thống bằng plugin, giảm mã lắp ghép thủ công và tạo cách tổ chức thống nhất. Rủi ro xuất hiện khi quan hệ ngầm không được ghi nhận như một phần của hợp đồng. Khi đó, đổi tên một lớp, di chuyển tệp hoặc thay khóa cấu hình có thể làm chức năng ngừng hoạt động mà công cụ tìm tham chiếu không phát hiện được.

Liên kết lỏng đòi hỏi ta nhìn vào **đồ thị phụ thuộc lúc chạy**, không chỉ đồ thị import trong mã nguồn. Một thành phần có thể phụ thuộc vào tên lớp, khóa cấu hình, metadata, thứ tự khởi tạo hoặc quy tắc quét module dù không gọi trực tiếp thành phần được chọn.

## 2. Phụ thuộc ẩn qua cấu hình

Cấu hình thường quyết định cách ứng dụng được lắp ghép ở từng môi trường. Ví dụ, cùng một `PaymentService` có thể dùng cổng thanh toán giả trong môi trường kiểm thử và cổng thanh toán thật khi triển khai.

Một cấu hình có thể chứa giá trị đơn giản:

```yaml
payment:
  provider: primary
  timeoutMs: 3000
```

Ứng dụng đọc `payment.provider` rồi chọn adapter tương ứng. Đây là một phụ thuộc: hành vi của `PaymentService` phụ thuộc vào khóa `payment.provider`, tập giá trị hợp lệ và ý nghĩa của từng giá trị. Nếu ai đó đổi khóa thành `payment.gateway` mà không cập nhật nơi đọc cấu hình, ứng dụng có thể dùng giá trị mặc định hoặc khởi động thất bại.

### 2.1. Cấu hình chứa tên lớp cụ thể

Một dạng phụ thuộc ẩn mạnh hơn là lưu tên lớp đầy đủ trong cấu hình:

```properties
payment.gatewayClass=com.example.payment.PrimaryPaymentGateway
```

Ứng dụng có thể dùng reflection để tạo đối tượng:

```java
String className = config.getRequired("payment.gatewayClass");

Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();

if (!(instance instanceof PaymentGateway gateway)) {
    throw new IllegalStateException(
        "Configured class must implement PaymentGateway"
    );
}

PaymentService service = new PaymentService(gateway);
```

Ở đây, `PaymentService` có thể chỉ phụ thuộc vào interface `PaymentGateway`. Nhưng ứng dụng vẫn có một phụ thuộc runtime vào tên lớp `com.example.payment.PrimaryPaymentGateway`, khả năng tải lớp đó, constructor không tham số và việc lớp ấy hiện thực đúng interface.

Nếu đổi package, đổi tên lớp hoặc đổi constructor, mã nguồn có thể biên dịch thành công nhưng ứng dụng thất bại khi khởi động. Công cụ tìm tham chiếu có thể không phát hiện chuỗi tên lớp trong tệp cấu hình, đặc biệt khi cấu hình nằm ngoài repository hoặc được cung cấp qua biến môi trường.

### 2.2. Cấu hình còn bao gồm những hợp đồng nào?

Khi một hành vi phụ thuộc vào cấu hình, hợp đồng thực tế thường bao gồm nhiều yếu tố hơn tên khóa:

- Tên khóa và vị trí cấu hình, ví dụ `payment.provider` hoặc `PAYMENT_PROVIDER`.
- Kiểu dữ liệu, định dạng, giá trị mặc định và đơn vị, ví dụ `timeoutMs` tính bằng mili giây.
- Tập giá trị được hỗ trợ và ý nghĩa của từng giá trị.
- Quy tắc ưu tiên khi nhiều nguồn cấu hình cùng tồn tại, chẳng hạn tham số dòng lệnh, biến môi trường và tệp cấu hình.
- Thời điểm cấu hình được đọc: lúc khởi động, lúc tạo đối tượng hay mỗi lần xử lý yêu cầu.
- Điều kiện hợp lệ và cách ứng dụng phản ứng khi thiếu hoặc sai cấu hình.

Một giá trị mặc định có thể che giấu lỗi. Ví dụ, nếu `payment.provider` bị thiếu và hệ thống âm thầm chọn `sandbox`, môi trường production có thể khởi động nhưng không xử lý thanh toán thật. Với cấu hình quyết định hành vi quan trọng, nên xác thực sớm và báo lỗi rõ ràng.

### 2.3. Cách làm cấu hình dễ truy vết

Nên tập trung việc đọc và kiểm tra cấu hình ở một điểm, sau đó chuyển giá trị đã xác thực vào các thành phần cần dùng. Ví dụ:

```ts
type PaymentProviderName = "sandbox" | "primary";

type PaymentSettings = {
  provider: PaymentProviderName;
  timeoutMs: number;
};

function loadPaymentSettings(env: Record<string, string | undefined>): PaymentSettings {
  const provider = env.PAYMENT_PROVIDER;
  if (provider !== "sandbox" && provider !== "primary") {
    throw new Error("PAYMENT_PROVIDER must be 'sandbox' or 'primary'");
  }

  const timeoutMs = Number(env.PAYMENT_TIMEOUT_MS ?? "3000");
  if (!Number.isInteger(timeoutMs) || timeoutMs <= 0) {
    throw new Error("PAYMENT_TIMEOUT_MS must be a positive integer");
  }

  return { provider, timeoutMs };
}
```

Sau khi tải, `PaymentSettings` trở thành một đầu vào tường minh của bước lắp ghép ứng dụng. Các lớp nghiệp vụ không cần tự đọc `process.env` hoặc tự đoán tên biến môi trường. Kiểu dữ liệu cũng giúp giới hạn những giá trị mà ứng dụng chấp nhận.

## 3. Phụ thuộc ẩn qua reflection

Reflection cho phép chương trình kiểm tra hoặc thao tác với cấu trúc của chính chương trình lúc chạy. Tùy ngôn ngữ và framework, reflection có thể được dùng để:

- Tải lớp theo tên chuỗi và tạo đối tượng.
- Tìm phương thức hoặc thuộc tính theo tên.
- Đọc annotation, attribute hoặc metadata.
- Gọi phương thức mà không có lời gọi trực tiếp trong mã nguồn.
- Tự động ánh xạ dữ liệu, đăng ký route, dependency hoặc plugin.

Ví dụ Java ở phần trước dùng `Class.forName()` để tải lớp theo chuỗi. Trong trường hợp đó, trình biên dịch không thể bảo đảm tên lớp trong cấu hình vẫn tồn tại sau khi refactor.

Một ví dụ khác là framework gọi phương thức theo tên:

```java
Method method = handler.getClass().getMethod("handlePayment", PaymentEvent.class);
method.invoke(handler, event);
```

Nếu ai đó đổi `handlePayment` thành `processPayment` mà không cập nhật chuỗi tên phương thức, đường gọi động sẽ hỏng lúc chạy. Việc đổi tên có thể không tạo lỗi biên dịch vì trình biên dịch không biết chuỗi đó đại diện cho một phương thức.

### 3.1. Reflection làm thay đổi cách ta đánh giá phụ thuộc

Reflection tạo ra một số loại ràng buộc:

| Ràng buộc | Ví dụ | Điều có thể hỏng khi thay đổi |
| --- | --- | --- |
| Tên lớp | `Class.forName("...PrimaryPaymentGateway")` | Đổi package hoặc tên lớp làm không tải được lớp. |
| Constructor | `getDeclaredConstructor()` | Thêm tham số bắt buộc làm cơ chế tạo đối tượng thất bại. |
| Tên phương thức | `getMethod("handlePayment", ...)` | Đổi tên hoặc chữ ký phương thức làm lời gọi động thất bại. |
| Metadata | Tìm annotation `@EventHandler` | Xóa hoặc đổi annotation làm handler không được đăng ký. |
| Quyền truy cập | Gọi phương thức private qua reflection | Thay đổi module hoặc chính sách truy cập có thể chặn lời gọi. |

Vì reflection trì hoãn việc kiểm tra đến runtime, lỗi thường xuất hiện muộn hơn và khó truy ra hơn. Một bài kiểm thử unit có thể chạy qua đường gọi trực tiếp nhưng bỏ sót bước quét metadata hoặc khởi tạo plugin thực tế.

### 3.2. Giới hạn vùng sử dụng reflection

Reflection phù hợp ở ranh giới framework, plugin hoặc cơ chế mở rộng. Hãy giới hạn nó trong một thành phần chuyên trách, ví dụ `PluginLoader` hoặc `HandlerRegistry`. Thành phần này nên:

1. Nhận một định danh đã được xác thực.
2. Tra cứu triển khai trong danh sách được phép.
3. Kiểm tra kiểu hoặc hợp đồng mà triển khai phải đáp ứng.
4. Kiểm tra khả năng khởi tạo và các phụ thuộc bắt buộc.
5. Báo lỗi có ngữ cảnh nếu cấu hình không hợp lệ.

Tránh để các lớp nghiệp vụ tự gọi reflection hoặc tự tìm lớp bằng chuỗi. Nếu có thể, dùng constructor injection hoặc registry có kiểu để giữ việc lắp ghép ở một nơi.

Không nên tải tùy ý tên lớp do người dùng hoặc nguồn không đáng tin cậy cung cấp. Cơ chế tải plugin cần danh sách cho phép, kiểm tra nguồn gốc và quyền thực thi phù hợp; tên lớp hợp lệ về mặt cú pháp không có nghĩa là triển khai đó an toàn hoặc tương thích.

## 4. Phụ thuộc ẩn qua quy ước tên

Một số framework giảm cấu hình thủ công bằng cách tự phát hiện thành phần dựa trên quy tắc đặt tên. Ví dụ:

- Tự đăng ký lớp có hậu tố `Controller`, `Repository`, `Service` hoặc `Handler`.
- Tìm tệp `*.controller.ts` trong một thư mục để tạo route.
- Ghép tên bảng từ tên lớp entity.
- Tìm migration theo tên tệp có tiền tố timestamp.
- Tự ánh xạ trường JSON theo camelCase hoặc snake_case.
- Đăng ký handler dựa trên tên sự kiện hoặc tên phương thức.

Trong các trường hợp này, tên hoặc vị trí trở thành một phần của hợp đồng. Đổi `CreateOrderHandler` thành `SubmitOrderHandler` có thể khiến framework không tìm thấy handler nếu quy tắc đăng ký dựa trên tên lớp. Di chuyển `users.controller.ts` sang một thư mục không được quét có thể làm endpoint biến mất dù mã controller vẫn biên dịch.

### 4.1. Quy ước tên tạo quan hệ như thế nào?

Hãy hình dung framework quét các lớp trong module và tự đăng ký mọi lớp kết thúc bằng `Handler`:

```ts
// Quy ước: mọi lớp có tên kết thúc bằng "Handler" sẽ được framework phát hiện.
class RefundPaymentHandler {
  async handle(command: RefundPayment): Promise<void> {
    // Xử lý hoàn tiền.
  }
}
```

Không có lời gọi trực tiếp đến `RefundPaymentHandler` trong mã khởi động. Quan hệ chỉ xuất hiện khi bộ quét tìm thấy lớp phù hợp. Việc đổi tên lớp có thể thay đổi hành vi của hệ thống.

Quy ước thường ít gây rủi ro khi được dùng thống nhất, có tài liệu và có kiểm thử xác nhận. Chúng trở nên khó quản lý khi nhiều quy ước chồng lên nhau hoặc chỉ tồn tại trong mã framework mà nhóm không biết.

### 4.2. Những nơi thường chứa quy ước ngầm

| Khu vực | Quy ước có thể tồn tại | Tác động khi đổi tên hoặc vị trí |
| --- | --- | --- |
| Web framework | Hậu tố `Controller`, tên route hoặc cấu trúc thư mục | Endpoint có thể không được đăng ký. |
| ORM | Tên lớp entity, tên thuộc tính, tên bảng và khóa ngoại | Truy vấn hoặc mapping có thể trỏ sai schema. |
| Serialization | Quy tắc chuyển camelCase thành snake_case | Payload gửi/nhận có thể đổi tên trường. |
| Event handling | Tên lớp hoặc annotation để phát hiện handler | Sự kiện không còn được xử lý. |
| Plugin loader | Tên module hoặc vị trí thư mục | Plugin không được tìm thấy hoặc không được nạp. |
| Migration runner | Tiền tố, hậu tố hoặc thứ tự tên tệp | Migration bị bỏ qua hoặc chạy sai thứ tự. |

Khi refactor tên hoặc cấu trúc thư mục, cần kiểm tra cả quy tắc tự phát hiện của framework. Tìm tham chiếu văn bản trong repository có thể hữu ích, nhưng chưa đủ nếu quy tắc được định nghĩa trong thư viện, cấu hình bên ngoài hoặc metadata được tạo tự động.

## 5. Phân biệt phụ thuộc ẩn với phụ thuộc tường minh

Phụ thuộc tường minh được thể hiện qua constructor, tham số, interface hoặc lời gọi có thể lần theo bằng công cụ phân tích mã. Phụ thuộc ẩn được quyết định qua cấu hình, reflection, metadata hoặc quy ước.

| Tiêu chí | Phụ thuộc tường minh | Phụ thuộc ẩn |
| --- | --- | --- |
| Nơi thể hiện | Mã nguồn và chữ ký API. | Cấu hình, chuỗi tên, metadata hoặc quy tắc framework. |
| Khả năng tìm tham chiếu | Thường có thể dùng IDE hoặc compiler. | Có thể cần tìm cấu hình, xem runtime hoặc đọc quy tắc framework. |
| Thời điểm phát hiện lỗi | Có thể phát hiện khi biên dịch hoặc kiểm thử sớm. | Thường phát hiện khi khởi động hoặc khi luồng đặc biệt được chạy. |
| Cách kiểm thử | Unit test và kiểm tra kiểu. | Thêm kiểm thử cấu hình, khởi tạo, discovery và runtime wiring. |
| Cách giảm rủi ro | Interface nhỏ, DI và encapsulation. | Tập trung metadata, registry tường minh, xác thực cấu hình và kiểm thử discovery. |

Không phải phụ thuộc ẩn nào cũng cần loại bỏ. Một framework có thể dùng annotation hoặc convention để giảm mã lặp. Điều cần làm là biến quy tắc quan trọng thành hợp đồng có thể quan sát, kiểm tra và thay đổi có kiểm soát.

## 6. Kịch bản phân tích tác động: thay adapter thanh toán

Giả sử một ứng dụng đang dùng `PrimaryPaymentGateway`. Nhóm muốn chuyển sang `BackupPaymentGateway` để đáp ứng yêu cầu dự phòng. Nhìn vào `PaymentService`, ta thấy nó chỉ nhận `PaymentGateway` qua constructor. Có thể kết luận thay adapter là việc nhỏ. Nhưng kết luận đó chưa đủ nếu ứng dụng còn lựa chọn adapter bằng cấu hình, reflection và quy ước tự quét.

Một cấu hình cũ có thể là:

```yaml
payment:
  gatewayClass: com.example.payment.PrimaryPaymentGateway
```

Một bộ nạp plugin đọc giá trị này, dùng reflection tạo đối tượng, rồi framework tự đăng ký các lớp có annotation `@PaymentPlugin`. Để thay adapter an toàn, cần xem xét toàn bộ đường đi:

```mermaid
flowchart TD
    C[Tệp cấu hình hoặc biến môi trường] --> L[Configuration loader]
    L --> R[Plugin loader / reflection]
    R --> G[PaymentGateway implementation]
    G --> P[PaymentService qua PaymentGateway]
    A[Annotation hoặc quy ước tên] --> D[Discovery và đăng ký]
    D --> G
    T[Kiểm thử khởi động và contract test] -. xác minh .-> L
    T -. xác minh .-> D
    T -. xác minh .-> G
```

### 6.1. Lập danh sách câu hỏi trước khi đổi

- Khóa cấu hình nào chọn adapter? Có nhiều tệp hoặc biến môi trường ghi đè không?
- Giá trị cấu hình là alias ổn định như `primary`, hay tên lớp đầy đủ?
- Bộ nạp có yêu cầu constructor không tham số, annotation hoặc interface cụ thể không?
- Framework phát hiện adapter theo package, tên lớp, annotation hay tệp đăng ký nào?
- Adapter mới có đáp ứng cùng hợp đồng về lỗi, timeout, idempotency và kết quả không?
- Có kiểm thử nào khởi tạo ứng dụng bằng đúng cấu hình production-like không?
- Có tài liệu triển khai, secret hoặc biến môi trường cần cập nhật cùng lúc không?

### 6.2. Lập ma trận tác động

| Thành phần | Điều cần kiểm tra | Tác động nếu bỏ sót |
| --- | --- | --- |
| Tệp cấu hình | Đổi alias hoặc tên lớp được chọn. | Ứng dụng nạp adapter cũ hoặc không khởi động. |
| Configuration loader | Kiểu dữ liệu, giá trị mặc định và thứ tự ưu tiên. | Cấu hình mới bị ghi đè hoặc diễn giải sai. |
| Plugin loader | Tên lớp, constructor và interface. | Không tạo được adapter. |
| Discovery | Package scan, annotation hoặc naming convention. | Adapter mới không được đăng ký. |
| PaymentService | Hợp đồng `PaymentGateway` và ngữ nghĩa kết quả. | Quy tắc nghiệp vụ nhận kết quả sai hoặc xử lý lỗi khác trước. |
| Triển khai | Secret, endpoint, quyền truy cập và biến môi trường. | Khởi động được nhưng không kết nối được nhà cung cấp. |
| Kiểm thử | Cấu hình thực tế, contract test và integration test. | Lỗi chỉ xuất hiện sau khi triển khai. |

Ma trận này giúp phân biệt thay đổi mã nguồn với thay đổi cấu hình và vận hành. Một thay adapter có thể chỉ sửa một lớp, nhưng vẫn cần cập nhật cấu hình, đăng ký plugin, secret và kiểm thử tích hợp.

### 6.3. Xác minh sau thay đổi

Một kết luận như “chỉ cần đổi tên lớp trong cấu hình” cần bằng chứng. Có thể kiểm chứng bằng các bước:

1. Khởi tạo ứng dụng bằng cấu hình mới trong môi trường kiểm thử gần với production.
2. Kiểm tra registry hoặc container thực sự cung cấp `BackupPaymentGateway` cho `PaymentService`.
3. Gửi một thao tác thử trong sandbox và xác minh request, response, lỗi và timeout.
4. Kiểm tra rằng adapter cũ không còn được chọn do giá trị mặc định hoặc nguồn cấu hình có độ ưu tiên cao hơn.
5. Chạy kiểm thử hợp đồng chung để xác minh adapter mới tuân thủ cùng ngữ nghĩa với adapter cũ.

Chỉ khi các bước này thành công mới có cơ sở nói rằng phạm vi thay đổi đã được cô lập. Việc mã nguồn biên dịch thành công chưa chứng minh cấu hình và cơ chế discovery lúc chạy hoạt động đúng.

## 7. Cách giảm phụ thuộc ẩn

### 7.1. Dùng alias ổn định thay cho tên lớp

Thay vì lưu tên lớp đầy đủ trong cấu hình, hãy dùng một alias có ý nghĩa như `primary` hoặc `sandbox`. Một registry tường minh ánh xạ alias sang factory:

```ts
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

const paymentGatewayFactories: Record<PaymentProviderName, () => PaymentGateway> = {
  sandbox: () => new SandboxPaymentGateway(),
  primary: () => new PrimaryPaymentGateway(),
};

function createPaymentGateway(name: PaymentProviderName): PaymentGateway {
  return paymentGatewayFactories[name]();
}
```

Đổi package hoặc tên lớp chỉ cần cập nhật registry. Cấu hình vẫn dùng alias ổn định. Registry là một điểm lắp ghép tường minh và có thể được kiểm tra bằng compiler hoặc unit test.

### 7.2. Tập trung việc đọc cấu hình

Tạo một bước tải cấu hình duy nhất, kiểm tra kiểu, giá trị hợp lệ và quan hệ giữa các trường. Truyền đối tượng settings đã xác thực vào composition root hoặc container. Tránh để nhiều lớp tự đọc biến môi trường vì như vậy thứ tự ưu tiên và giá trị mặc định bị phân tán.

### 7.3. Hạn chế reflection ở ranh giới

Nếu framework yêu cầu reflection, gom thao tác đó vào plugin loader hoặc module wiring. Bên ngoài vùng này, dùng interface và constructor injection. Kiểm tra kiểu triển khai trước khi đưa nó vào luồng nghiệp vụ.

### 7.4. Làm rõ quy ước discovery

Ghi tài liệu quy tắc phát hiện thành phần: package nào được quét, tên hoặc annotation nào được yêu cầu, cách xử lý trùng lặp và thứ tự đăng ký. Khi quy ước ảnh hưởng tới hành vi production, thêm kiểm thử xác nhận framework tìm thấy đúng thành phần.

### 7.5. Tránh phụ thuộc vào trạng thái toàn cục

Các biến global và service locator có thể giấu nơi cung cấp phụ thuộc. Thay vì gọi `Container.resolve("paymentGateway")` từ nhiều lớp, hãy tiêm `PaymentGateway` qua constructor. Khi đó, người đọc nhìn chữ ký lớp đã biết nó cần gì.

## 8. Kiểm thử phụ thuộc ẩn

Một bộ kiểm thử chỉ gọi trực tiếp phương thức nghiệp vụ có thể bỏ qua cấu hình, reflection và discovery. Cần bổ sung kiểm thử đúng nơi các quan hệ ngầm được tạo ra.

| Loại kiểm thử | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Configuration validation test | Khóa bắt buộc, giá trị và kiểu cấu hình có hợp lệ không? | Thiếu `PAYMENT_PROVIDER` hoặc đặt timeout âm phải tạo lỗi rõ ràng. |
| Composition root test | Các phụ thuộc được lắp ghép có đúng không? | `PaymentService` nhận đúng adapter theo alias đã cấu hình. |
| Discovery test | Framework có tìm và đăng ký đúng thành phần không? | `RefundPaymentHandler` xuất hiện trong registry sau khi quét module. |
| Reflection test | Lớp, constructor và hợp đồng runtime có tương thích không? | Plugin được tải và xác nhận là `PaymentGateway`. |
| Contract test | Adapter được chọn có giữ hành vi đã cam kết không? | Cùng bộ test kiểm tra kết quả thành công, lỗi và timeout. |
| Startup smoke test | Ứng dụng có khởi động với cấu hình triển khai thực tế không? | Khởi chạy container trong môi trường kiểm thử với các biến cấu hình cần thiết. |

Các kiểm thử này nên chạy đủ sớm để phát hiện lỗi trước khi triển khai. Đặc biệt, startup test có giá trị khi hệ thống dựa vào plugin, quét annotation hoặc cấu hình động.

Không nên chỉ kiểm tra rằng một chuỗi tên lớp tồn tại. Hãy xác minh đối tượng thực tế được tạo, đăng ký và tiêm vào đúng nơi, đồng thời đáp ứng hợp đồng cộng tác cần thiết.

## 9. Quy trình truy vết phụ thuộc ẩn khi có thay đổi

Khi một thay đổi tưởng như nhỏ có thể ảnh hưởng đến hành vi runtime, hãy đi theo quy trình sau:

1. **Xác định điểm thay đổi:** tên lớp, package, khóa cấu hình, alias, annotation, tên tệp hoặc quy ước nào đang thay đổi?
2. **Tìm nơi định nghĩa hợp đồng:** kiểm tra schema cấu hình, tài liệu framework, registry, plugin descriptor và quy tắc discovery.
3. **Truy vết nguồn cấu hình:** xác định giá trị đến từ tệp nào, biến môi trường nào, secret store hay tham số triển khai; ghi nhận thứ tự ưu tiên.
4. **Theo dõi lúc chạy:** tìm nơi đọc cấu hình, gọi reflection, quét module, tạo đối tượng và đăng ký thành phần.
5. **Vẽ đường phụ thuộc:** ghi rõ thành phần nào chọn, tạo, cung cấp và sử dụng triển khai. Đừng dừng ở interface nếu runtime wiring còn có lựa chọn động.
6. **Đánh giá phạm vi ảnh hưởng:** xem xét mã nguồn, cấu hình, triển khai, metadata, plugin, kiểm thử và tài liệu vận hành.
7. **Thêm bằng chứng kiểm thử:** xác nhận cấu hình, discovery, wiring và hợp đồng bằng các kiểm thử tương ứng.
8. **Cập nhật tài liệu vận hành:** ghi rõ khóa cấu hình, giá trị hợp lệ, cách chọn triển khai và dấu hiệu lỗi khi khởi động.

Nếu không tìm được nơi định nghĩa một quy ước, đó là dấu hiệu cần làm rõ trước khi refactor. Hỏi người sở hữu framework hoặc module, xem hành vi runtime trong môi trường thử nghiệm và bổ sung kiểm thử để biến hiểu biết ngầm thành hợp đồng có thể duy trì.

## 10. Checklist nhận diện và kiểm soát phụ thuộc ẩn

- Có tên lớp hoặc tên phương thức được lưu dưới dạng chuỗi trong cấu hình hay dữ liệu không?
- Có `Class.forName`, reflection, dynamic import, metadata lookup hoặc service locator không?
- Framework có tự quét package, thư mục, annotation, hậu tố lớp hoặc tên tệp không?
- Các biến môi trường và khóa cấu hình đã có schema, kiểu, giá trị hợp lệ và mặc định rõ ràng chưa?
- Có biết nguồn cấu hình và thứ tự ưu tiên khi nhiều nguồn cùng khai báo một giá trị không?
- Có thể thay tên lớp hoặc di chuyển tệp mà không làm mất đăng ký runtime không? Bằng chứng kiểm thử nào xác nhận điều đó?
- Reflection và discovery có được giới hạn ở ranh giới lắp ghép không?
- Có kiểm thử cấu hình, khởi động, discovery và hợp đồng cho các phụ thuộc động không?
- Người vận hành có thể nhận ra nhanh lỗi cấu hình hoặc lỗi nạp plugin qua thông báo và log không?

Phụ thuộc ẩn không nhất thiết là thiết kế sai, nhưng chúng làm cho phạm vi ảnh hưởng của thay đổi khó nhìn thấy nếu không được quản lý. Khi cấu hình có kiểu, reflection được giới hạn, quy ước được ghi nhận và wiring được kiểm thử, nhóm có thể dự đoán tốt hơn điều gì sẽ thay đổi khi đổi một lớp, một khóa cấu hình hoặc một quy tắc discovery. Đó là cơ sở để duy trì liên kết lỏng và giảm tác động dây chuyền trong suốt vòng đời phần mềm.
