# Phân biệt Middle Man với Facade, Adapter, Proxy và Decorator

Một hệ thống có lớp **NotificationManager** với năm phương thức. Mỗi phương thức nhận tham số từ caller, gọi một phương thức gần như cùng tên trên **NotificationService** rồi trả nguyên kết quả. Khi thêm quy tắc mới, lập trình viên phải đi qua một tầng trung gian chỉ để tìm chỗ hành vi thực sự được triển khai. Reviewer nhận xét: “Đây là **Middle Man**; nên bỏ lớp này.”

Đề xuất nghe có lý, nhưng trong codebase cũng có **SmsGatewayAdapter**, **AuthorizedSenderProxy**, **MeasuredSenderDecorator** và **WelcomeNotificationFacade**. Nhiều phương thức trong bốn lớp ấy cũng *ủy quyền lời gọi* sang một đối tượng khác. Liệu chúng cũng là Middle Man, hay đang bảo vệ một hợp đồng và trách nhiệm có giá trị?

Câu trả lời không nằm ở **số dòng của phương thức**, tên class chứa chữ **Facade/Proxy**, hay việc có bao nhiêu lần gọi delegate. Cần kiểm tra **điều gì sẽ mất khi loại bỏ tầng trung gian**: sự đơn giản hóa API, chuyển đổi giao thức, kiểm soát truy cập, bổ sung hành vi không xâm lấn, ranh giới tương thích hay chỉ một bước nhảy không cần thiết.

Bài học thuộc chương **Trung gian dư thừa** của module Code Smell. Trọng tâm là phân biệt **Middle Man** với bốn pattern **Facade, Adapter, Proxy và Decorator**; chẩn đoán bằng ngữ cảnh, test, dependency và chi phí bảo trì; rồi chọn refactoring an toàn thay vì xóa mọi lớp có phương thức một dòng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **Middle Man** là dấu hiệu một đối tượng chuyển tiếp quá nhiều trách nhiệm mà không mang lại giá trị tương xứng.
2. Giải thích đúng mục đích của **Facade**, **Adapter**, **Proxy** và **Decorator**, dù chúng đều có thể sử dụng delegation.
3. Đánh giá một lớp trung gian qua **hợp đồng, ngữ nghĩa, phụ thuộc, thời điểm tác động và sự thay đổi được cách ly**, không chỉ qua độ dài code.
4. Phân biệt **Remove Middle Man**, **Inline Method**, **Hide Delegate**, **Extract Facade**, **Introduce Adapter**, **Proxy** và **Decorator** trong những hoàn cảnh khác nhau.
5. Viết test trước–sau bảo vệ dữ liệu truyền đi, lỗi, quyền truy cập, side effect và tính tương thích khi loại một lớp trung gian.
6. Nhận biết những trường hợp **nên giữ một delegate mỏng** vì hợp đồng công khai, ranh giới module hoặc vòng đời tích hợp vẫn có giá trị.

## 1. Delegation không phải code smell

**Delegation (ủy quyền)** là việc một thành phần giao công việc cho một thành phần khác thay vì tự triển khai. Nó là một kỹ thuật thiết kế phổ biến.

~~~typescript
interface NotificationSender {
  send(request: NotificationRequest): Promise<DeliveryReceipt>;
}

class SenderManager implements NotificationSender {
  constructor(private readonly sender: NotificationSender) {}

  send(request: NotificationRequest): Promise<DeliveryReceipt> {
    return this.sender.send(request);
  }
}
~~~

Phương thức của **SenderManager** gần như chỉ chuyển tiếp **cùng tham số, cùng kết quả và cùng lỗi**. Đây là ứng viên Middle Man nếu lớp không mang lại hợp đồng hoặc ranh giới cần thiết nào khác.

Tuy nhiên, chỉ từ đoạn code trên **chưa thể kết luận phải xóa**. Có thể **SenderManager** là API đã được phát hành cho một SDK, là cổng tương thích giữa hai module có vòng đời độc lập, hoặc là tên miền được các consumer bên ngoài cam kết sử dụng. Những giá trị ấy không nhất thiết hiện ra ngay trong thân method.

### 1.1. Middle Man là chẩn đoán về giá trị của tầng trung gian

Một lớp đáng nghi khi:

- Phần lớn API của nó chỉ chuyển tiếp **không biến đổi**.
- Nó không bảo vệ bất biến, không chuyển đổi hợp đồng, không kiểm soát quyền hoặc vòng đời.
- Nó không làm API của caller **đơn giản hoặc ổn định hơn** theo cách đo được.
- Mỗi thay đổi ở delegate buộc sửa thêm lớp trung gian và nhiều test chuyển tiếp hình thức.
- Người đọc phải lần qua lớp trung gian để tìm nơi thực thi thực sự, nhưng lớp đó không mang một khái niệm có nghĩa.
- Các caller vẫn phải hiểu chi tiết của delegate, nên lớp trung gian không che được sự phụ thuộc nào đáng kể.

**Ngược lại:** một lớp có nhiều delegation vẫn có thể đúng thiết kế nếu nó **cách ly phụ thuộc, bảo vệ hợp đồng hay bổ sung chính sách thực sự**.

### 1.2. Ví dụ lớp chỉ chuyển tiếp nhiều phương thức

~~~typescript
class CustomerServiceMiddleMan {
  constructor(private readonly customerRepo: CustomerRepository) {}

  findById(id: string) {
    return this.customerRepo.findById(id);
  }

  findByEmail(email: string) {
    return this.customerRepo.findByEmail(email);
  }

  countActive() {
    return this.customerRepo.countActive();
  }
}
~~~

Trong ví dụ, **CustomerServiceMiddleMan** có thể chỉ nhân bản bề mặt API của **CustomerRepository**. Nếu caller được phép dùng repository port trực tiếp trong cùng ranh giới và không còn nghĩa vụ nào khác, việc loại lớp trung gian là phương án đáng xem.

Nhưng nếu domain không được phụ thuộc vào repository, hoặc đây là API cấp ứng dụng dành cho một nhóm consumer nhất định, phải xem lại **hướng phụ thuộc** và **hợp đồng công khai**. Không nên xóa trước khi làm rõ chúng.

## 2. Năm khái niệm dễ bị nhầm lẫn

| Khái niệm | Câu hỏi trách nhiệm | Dấu hiệu có giá trị thực tế | Rủi ro khi lạm dụng |
| --- | --- | --- | --- |
| **Middle Man** | “Tôi đang thêm điều gì ngoài một bước nhảy?” | Thường không có lợi ích được xác nhận, hoặc lợi ích không tương xứng với chi phí. | Chồng tầng chuyển tiếp, tăng nơi sửa, khó tìm logic. |
| **Facade** | “Tôi có giúp caller dùng một **nhóm subsystem** qua giao diện đơn giản hơn không?” | Gom điều phối, che thứ tự hoặc sự phối hợp của những thành phần bên dưới. | Biến thành God Object; gom những use case không chung trách nhiệm. |
| **Adapter** | “Tôi có chuyển **một hợp đồng/giao thức** sang hợp đồng khác không?” | Dịch tên trường, kiểu dữ liệu, lỗi, đơn vị hoặc phiên bản API. | Che sai khác ngữ nghĩa; adapter trở thành nơi chứa business logic ngoài phạm vi. |
| **Proxy** | “Tôi có thay mặt đối tượng thật để **kiểm soát cách truy cập hoặc thời điểm thực thi** không?” | Authorization, lazy loading, remote access, caching có hợp đồng, bảo vệ đối tượng thật. | Che side effect, dữ liệu cũ, kiểm tra quyền sai điểm, complexity không cần. |
| **Decorator** | “Tôi có giữ **cùng giao diện** nhưng bổ sung trách nhiệm quanh lời gọi không?” | Metrics, tracing, retry có chính sách, kiểm toán hoặc xử lý phụ trợ không xâm lấn. | Thay nghĩa kết quả/lỗi, làm side effect lặp, nhiều wrapper khó theo dõi. |

Điểm chung là **một lời gọi có thể được chuyển tiếp**. Điểm khác biệt là **ý định và hợp đồng được thực thi ở tầng trung gian**. Hai mẫu có thể dùng cùng cấu trúc code nhưng phục vụ trách nhiệm khác nhau.

### 2.1. Một phép thử thực dụng

Hãy đặt câu hỏi:

> Nếu thay mọi lời gọi đến lớp trung gian bằng lời gọi trực tiếp đến đối tượng bên dưới, có điều gì về hành vi, hợp đồng, chính sách, tính bảo mật, phiên bản hoặc phụ thuộc bị mất hay không?

- **Không mất gì đáng kể, sau khi xác minh consumer:** ứng viên **Remove Middle Man**.
- **Mất khả năng dùng một API đơn giản cho nhiều subsystem:** có thể là **Facade**.
- **Mất dịch hợp đồng giữa hai API không tương thích:** có thể là **Adapter**.
- **Mất cơ chế kiểm soát quyền, truy cập từ xa hoặc vòng đời:** có thể là **Proxy**.
- **Mất hành vi bổ sung trong khi giao diện vẫn được giữ:** có thể là **Decorator**.

Phép thử này **không phải định nghĩa hình thức đủ để tự động quyết định**. Một API công khai chỉ delegate một dòng vẫn có thể là hợp đồng cần giữ.

## 3. Ví dụ xuyên suốt: gửi thông báo chào mừng

Để so sánh nhất quán, ta dùng một hệ thống **gửi SMS thông báo chào mừng**. Bài toán giả định:

- Ứng dụng gửi lời chào cho một khách hàng theo **customerId**.
- **ContactDirectory** tra số điện thoại và trạng thái người nhận có cho phép loại thông báo này không.
- **WelcomeTemplate** tạo nội dung.
- **NotificationSender** là cổng gửi tin nhắn nội bộ, độc lập nhà cung cấp.
- Một nhà cung cấp SMS cũ nhận tên trường **recipient/content/dedupKey**, trả **accepted/refId/errorCode**.
- Ứng dụng cần kiểm soát quyền thực hiện thao tác thông báo và theo dõi kết quả gửi.
- **Idempotency key** được truyền xuống nhà cung cấp theo hợp đồng giả định; việc truyền key không tự bảo đảm exactly-once.

Đây là **ngữ cảnh minh họa**, không phải đặc tả một hệ thống SMS ngoài đời. Một hệ thống thực phải tuân thủ quy định nhận thông báo, hạn mức, bảo vệ dữ liệu cá nhân, chính sách retry và sự xác nhận từ provider.

### 3.1. Kiểu dữ liệu được dùng chung

~~~typescript
type NotificationRequest = Readonly<{
  actorId: string;
  destination: string;
  body: string;
  idempotencyKey: string;
}>;

type DeliveryReceipt = Readonly<{
  providerMessageId: string;
}>;

interface NotificationSender {
  send(request: NotificationRequest): Promise<DeliveryReceipt>;
}

function requireNonBlank(
  value: unknown,
  errorCode: string
): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(errorCode);
  }
  return value;
}
~~~

**actorId** là định danh của actor đã được hệ thống xác thực ở ranh giới phù hợp; không được tin một chuỗi actorId do client tự khai báo. **destination** được giả định là số nhận đã được chuẩn hóa, nhưng ví dụ chỉ kiểm tra không rỗng ở nơi dùng; ứng dụng thực cần validation theo hợp đồng provider.

Một **DeliveryReceipt** thể hiện mã tham chiếu nhà cung cấp trả về khi tiếp nhận tin. Nó **không chứng minh** tin đã được giao tới thiết bị của người nhận. Phân biệt trạng thái **accepted/sent/delivered/failed** theo hệ thống thực rất quan trọng.

### 3.2. Một mô hình phụ thuộc định hướng

~~~mermaid
flowchart TD
  API["HTTP / Job / UI"] --> FACADE["WelcomeNotificationFacade"]
  FACADE --> CONTACT["ContactDirectory"]
  FACADE --> TEMPLATE["WelcomeTemplate"]
  FACADE --> SENDER["NotificationSender"]
  SENDER --> DECORATOR["MeasuredSenderDecorator"]
  DECORATOR --> PROXY["AuthorizedSenderProxy"]
  PROXY --> ADAPTER["LegacySmsAdapter"]
  ADAPTER --> LEGACY["LegacySmsApi"]
~~~

Trong sơ đồ này, mỗi tầng có **một lý do tồn tại có thể kiểm tra**: gom use case, đo kết quả, kiểm soát quyền, chuyển hợp đồng. Một lớp chỉ forward hoàn toàn có thể bị loại khỏi chuỗi mà không mất các trách nhiệm ấy.

Không phải mọi hệ thống đều cần cả bốn pattern. Sơ đồ là **mô hình so sánh**, không phải kiến trúc bắt buộc.

## 4. Middle Man: chuyển tiếp nhưng không thêm giá trị

Xét lớp:

~~~typescript
class SenderManager implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender
  ) {}

  send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    return this.inner.send(request);
  }
}
~~~

Nếu lớp này chỉ được dùng bên trong ứng dụng, không có hợp đồng riêng, không đổi dữ liệu, không kiểm soát lỗi và không bảo vệ ranh giới module, một caller có thể dùng **NotificationSender** trực tiếp:

~~~typescript
async function notifyCustomer(
  sender: NotificationSender,
  request: NotificationRequest
): Promise<DeliveryReceipt> {
  return sender.send(request);
}
~~~

Đây là **loại bỏ một tầng ủy quyền không cần thiết**. Khi loại **SenderManager**, chính **NotificationSender** vẫn có thể tồn tại vì nó là **port có hợp đồng**; không nên suy rằng “bỏ Middle Man” đồng nghĩa “xóa mọi interface”.

### 4.1. Dấu hiệu của forwarding hình thức

~~~text
Caller
  ↓
SenderManager.send(request)
  ↓
NotificationService.send(request)
  ↓
SmsGateway.send(request)
  ↓
LegacySmsAdapter.send(request)
~~~

Trong chuỗi này, phải kiểm tra **từng tầng**:

- SenderManager có hợp đồng độc lập không?
- NotificationService có điều phối hay chỉ gọi Gateway?
- SmsGateway có kiểm soát quyền, vòng đời hoặc chính sách không?
- LegacySmsAdapter có dịch giao thức nhà cung cấp thật không?

Không thể xóa cùng lúc cả bốn tầng chỉ dựa trên số bước. Một số tầng có thể thừa; một số tầng có thể là **ranh giới cần thiết**.

### 4.2. Những lý do có thể khiến một lớp một dòng vẫn đáng giữ

- **API đã được phát hành** và consumer ngoài còn gọi vào.
- **Port của module** giúp caller không import trực tiếp một dependency ở tầng khác.
- **Ranh giới tương thích phiên bản** tách một interface ổn định khỏi implementation thay đổi.
- **Vòng đời/tạo dependency** được quản lý bởi framework hoặc container dù method trông đơn giản.
- **Điểm mở rộng được cam kết thật** cho plugin/SDK hoặc các implementation nằm ngoài repository.
- **Quyền truy cập kỹ thuật** buộc consumer đi qua boundary dù body chỉ delegate.

Những lý do này cần **bằng chứng**, không chỉ nhắc “có thể sẽ dùng sau”. Nếu chưa có consumer, nghĩa vụ hay ranh giới rõ ràng, giữ lớp chỉ vì tương lai tưởng tượng có thể là **Premature Generalization**.

## 5. Adapter: đổi hợp đồng, không chỉ đổi tên class

**Adapter** cho phép caller dùng một interface mà hệ thống bên dưới **không cung cấp trực tiếp**. Nó có thể dịch kiểu tham số, tên trường, đơn vị, phiên bản giao thức và lỗi.

Giả định nhà cung cấp SMS cũ có API:

~~~typescript
type LegacySmsCommand = Readonly<{
  recipient: string;
  content: string;
  dedupKey: string;
}>;

type LegacySmsReply = Readonly<{
  accepted: boolean;
  refId?: string;
  errorCode?: string;
}>;

interface LegacySmsApi {
  pushSms(command: LegacySmsCommand): Promise<LegacySmsReply>;
}
~~~

Ứng dụng không nên để mọi use case tự viết **recipient/content/dedupKey** và tự diễn giải **accepted/refId**. Một adapter triển khai port nội bộ:

~~~typescript
class LegacySmsAdapter implements NotificationSender {
  constructor(
    private readonly legacy: LegacySmsApi
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const destination = requireNonBlank(
      request.destination,
      "INVALID_DESTINATION"
    );

    const body = requireNonBlank(
      request.body,
      "INVALID_MESSAGE_BODY"
    );

    const idempotencyKey = requireNonBlank(
      request.idempotencyKey,
      "INVALID_IDEMPOTENCY_KEY"
    );

    const reply = await this.legacy.pushSms({
      recipient: destination,
      content: body,
      dedupKey: idempotencyKey
    });

    if (reply.accepted !== true) {
      const reason =
        typeof reply.errorCode === "string" &&
        reply.errorCode.trim() !== ""
          ? reply.errorCode
          : "UNKNOWN";

      throw new Error("SMS_PROVIDER_REJECTED:" + reason);
    }

    const refId = requireNonBlank(
      reply.refId,
      "INVALID_PROVIDER_RECEIPT"
    );

    return Object.freeze({
      providerMessageId: refId
    });
  }
}
~~~

**LegacySmsAdapter** không phải Middle Man chỉ vì cuối cùng nó gọi **pushSms**. Nó thực hiện những việc có ý nghĩa:

1. Cách ly consumer khỏi **hợp đồng riêng của provider**.
2. Dịch **NotificationRequest** sang **LegacySmsCommand**.
3. Chuyển reply **accepted/errorCode/refId** thành lỗi hoặc **DeliveryReceipt** có nghĩa trong ứng dụng.
4. Xác thực những trường bắt buộc ở ranh giới tích hợp.
5. Khi provider đổi API, các caller nội bộ có thể vẫn dùng **NotificationSender**.

### 5.1. Adapter có thể chỉ dài một dòng

Nếu hai API có hình dạng gần giống nhau, một adapter có thể chỉ có một lời gọi. Nhưng nếu nó **bảo vệ phiên bản public contract**, thay nhà cung cấp hoặc ngăn tầng miền import SDK cụ thể, giá trị vẫn có thể thực.

Ví dụ:

~~~typescript
class SmsAdapterWithMatchingSignature
  implements NotificationSender {
  constructor(private readonly sdk: NotificationSender) {}

  send(request: NotificationRequest) {
    return this.sdk.send(request);
  }
}
~~~

Ở đoạn ví dụ này, adapter **chưa cho thấy biến đổi nào**; muốn biện minh, phải kiểm chứng ranh giới module/SDK và hợp đồng đang được bảo vệ. **Tên class chứa Adapter không tự biến nó thành adapter có ích**.

### 5.2. Đừng che sai khác ngữ nghĩa trong adapter

Nếu nhà cung cấp trả **accepted: true** nghĩa là *đã tiếp nhận yêu cầu*, không được chuyển thành **DELIVERED** và báo người dùng đã nhận tin. Nếu provider dùng giá trị tiền, thời gian hoặc mã trạng thái khác, chuyển đổi phải theo **đặc tả xác nhận** và có test biên.

Adapter không nên âm thầm dùng giá trị mặc định giả để biến response thiếu **refId** thành thành công. Trong ví dụ, nó từ chối một reply không có mã tham chiếu.

### 5.3. Khi nào adapter là đúng vị trí?

- Ranh giới với **API nhà cung cấp** hoặc thư viện cũ.
- Chuyển **DTO**, tên trường, mã lỗi và đơn vị.
- Che đổi phiên bản **V1/V2** của đối tác.
- Thực thi một port nội bộ bằng một interface khác.

Nếu logic là “khách hàng có được nhận SMS marketing không?”, đó là **chính sách nghiệp vụ/quyền sử dụng**, không chỉ biến đổi giao thức. Cần đặt nó ở owner phù hợp, không mặc định nhét vào adapter.

## 6. Proxy: đại diện đối tượng thật để kiểm soát truy cập

**Proxy** thường cung cấp **cùng interface** với đối tượng thật, nhưng kiểm soát việc **có, khi nào hoặc bằng cách nào** request đi tới nó. Một proxy có thể kiểm tra quyền, trì hoãn khởi tạo đối tượng đắt, điều khiển truy cập từ xa hoặc dùng cache có quy tắc.

Trong ví dụ, hệ thống cần từ chối những actor không được phép gửi thông báo tới recipient.

~~~typescript
interface NotificationPermission {
  canSend(
    actorId: string,
    destination: string
  ): Promise<boolean>;
}

class AuthorizedSenderProxy implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender,
    private readonly permission: NotificationPermission
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const allowed = await this.permission.canSend(
      request.actorId,
      request.destination
    );

    if (!allowed) {
      throw new Error("NOTIFICATION_FORBIDDEN");
    }

    return this.inner.send(request);
  }
}
~~~

Proxy này có trách nhiệm **chặn lời gọi trước khi tác dụng phụ gửi SMS xảy ra**. Nếu bỏ nó mà không có kiểm soát tương đương ở một ranh giới có thẩm quyền, một caller có thể vượt qua chính sách gửi thông báo.

### 6.1. Tại sao đây không phải Middle Man?

- Nó thực thi **chính sách truy cập có quan sát được**.
- Nó có một **nhánh từ chối** bảo vệ đối tượng thật khỏi lời gọi không hợp lệ.
- Nó giữ **cùng interface** để caller sử dụng như một NotificationSender khác.
- Có thể thay inner bằng implementation mới mà vẫn giữ lớp bảo vệ.

**Lưu ý bảo mật quan trọng:** một **actorId** do client tự đưa vào không chứng minh danh tính. Application boundary phải xác thực phiên làm việc/token và cung cấp actor đáng tin. Nếu có nhiều đường gọi trực tiếp đến **inner**, cần đảm bảo chúng không tạo đường bypass kiểm soát quyền. Vị trí kiểm tra quyền phải được quyết định theo threat model và có test tích hợp thích hợp.

### 6.2. Những loại proxy thường gặp

| Loại Proxy | Mục đích | Ví dụ về bằng chứng nó có giá trị |
| --- | --- | --- |
| **Protection Proxy** | Kiểm soát quyền gọi đối tượng thật. | Caller bị từ chối trước khi thực hiện side effect. |
| **Virtual/Lazy Proxy** | Chỉ tạo/tải đối tượng đắt khi cần. | Có chi phí khởi tạo đáng kể và nhiều đường không dùng đối tượng. |
| **Remote Proxy** | Đại diện lời gọi tới đối tượng hoặc dịch vụ ở nơi khác. | Caller cần một hợp đồng ổn định che chi tiết kết nối/serialization. |
| **Caching Proxy** | Trả kết quả cache nếu còn hợp lệ. | Đã có chính sách freshness/invalidation rõ và đo lợi ích. |

Một lớp gọi qua mạng có thể vừa là **Remote Proxy** vừa có đặc điểm **Adapter** nếu nó còn dịch giao thức. Pattern labels mô tả **vai trò**, không phải hệ phân loại loại trừ tuyệt đối.

### 6.3. Các rủi ro của Proxy

- **Caching Proxy** có thể trả dữ liệu cũ nếu không có invalidation.
- **Retry Proxy** có thể gửi tác dụng phụ nhiều lần nếu operation không idempotent.
- **Authorization Proxy** có thể bị bypass nếu direct reference tới subject vẫn được cấp phát.
- **Remote Proxy** có thể che latency, lỗi mạng và timeout khiến caller tưởng đây là hàm cục bộ.
- **Lazy Proxy** có thể che lỗi khởi tạo tới thời điểm gọi đầu tiên.

Vì vậy, Proxy có giá trị nhưng **không miễn trừ test và thiết kế hợp đồng side effect**.

## 7. Decorator: giữ interface, bổ sung hành vi bao quanh

**Decorator** cho phép thêm hành vi **trước, sau hoặc quanh** lời gọi của một đối tượng khác, thường bằng cách triển khai cùng interface. Decorator không nhất thiết phải biết cấu trúc sâu của đối tượng bên trong.

Ví dụ ứng dụng muốn đếm số lượt gửi thành công và thất bại, nhưng không muốn **LegacySmsAdapter** phụ thuộc vào hệ metrics.

~~~typescript
type SendOutcome = "success" | "failure";

type SendMetric = Readonly<{
  outcome: SendOutcome;
  durationMs: number;
}>;

interface NotificationMetrics {
  record(metric: SendMetric): void;
}

class MeasuredSenderDecorator implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender,
    private readonly metrics: NotificationMetrics,
    private readonly nowMs: () => number
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const started = this.nowMs();
    let succeeded = false;

    try {
      const receipt = await this.inner.send(request);
      succeeded = true;
      return receipt;
    } finally {
      const durationMs = Math.max(
        0,
        this.nowMs() - started
      );

      // Trong ví dụ, metrics là best-effort và không
      // được phép làm thay đổi kết quả gửi tin.
      try {
        this.metrics.record({
          outcome: succeeded ? "success" : "failure",
          durationMs
        });
      } catch {
        // Không thay đổi kết quả hoặc lỗi từ inner.
      }
    }
  }
}
~~~

Decorator giữ nguyên **NotificationSender.send**. Nó không dịch giao thức và không chọn người nhận. Giá trị của nó nằm ở **telemetry được gắn nhất quán**, tách khỏi adapter và use case.

### 7.1. Vì sao decorator một wrapper không là Middle Man?

Hãy xóa **MeasuredSenderDecorator** trong một bản thử:

- Việc gửi SMS vẫn có thể thành công.
- Nhưng hệ thống mất **số liệu quan sát về kết quả/thời gian gửi** mà product/operations đang dùng.

Nếu metrics là yêu cầu thật được xác nhận, lớp có trách nhiệm rõ. Nếu không có ai sử dụng metrics, sink luôn no-op và không có cam kết observability, cũng có thể xem decorator là ứng viên thừa. **Pattern có tên không bảo đảm giá trị mãi mãi.**

### 7.2. Vì sao code xử lý metrics phải cẩn thận?

Trong ví dụ, **metrics** là **best-effort**: lỗi ghi metric không làm lời gọi gửi đã thành công bị báo thất bại. Nếu metric là **audit bắt buộc theo giao dịch**, nuốt lỗi sẽ không phù hợp; cần hợp đồng khác, có thể là outbox/giao dịch bền vững.

Decorator cũng phải tránh ghi **destination, body hoặc token** vào metrics nếu không có nhu cầu và bảo vệ dữ liệu cá nhân thích hợp. Ví dụ chỉ ghi **outcome/durationMs**.

**Kết quả “success” ở đây là promise gửi trả receipt thành công**, không nhất thiết tin nhắn đã được giao. Không được dùng nhãn đó để khẳng định delivery cuối cùng.

### 7.3. Decorator khác Proxy ở đâu?

Hai mẫu có thể rất giống nhau về mã:

~~~text
Caller → Wrapper (cùng interface) → Subject
~~~

Phân biệt thường theo **trách nhiệm chính**:

- **Proxy**: kiểm soát **truy cập, đại diện, vòng đời hoặc vị trí** của subject.
- **Decorator**: **bổ sung hành vi/phẩm chất** quanh công việc của subject mà giữ cùng giao diện.

Đây là sự khác biệt về **ý định thiết kế**, không phải một phép thử cú pháp tuyệt đối. Một **caching decorator** và **caching proxy** có thể là cùng cấu trúc dưới hai cách diễn giải. Hãy mô tả **hợp đồng cụ thể** thay vì tranh luận tên pattern khi thiết kế đã rõ.

## 8. Facade: một cửa vào đơn giản cho nhiều subsystem

**Facade** cung cấp một **giao diện thuận tiện, ở mức trừu tượng cao hơn**, cho một hoặc nhiều subsystem bên dưới. Nó có thể che thứ tự thao tác, biến đổi đầu vào cấp use case và cách phối hợp các thành phần.

Trong ví dụ, caller chỉ muốn **gửi lời chào tới một customerId**, không cần tự:

1. Tìm số điện thoại.
2. Kiểm tra consent dành cho thông báo chào mừng.
3. Kết xuất mẫu tin.
4. Tạo request với idempotency key.
5. Gọi NotificationSender và nhận receipt.

### 8.1. Các cổng của use case

~~~typescript
type CustomerContact = Readonly<{
  destination: string;
  allowsWelcomeMessage: boolean;
}>;

interface ContactDirectory {
  findByCustomerId(
    customerId: string
  ): Promise<CustomerContact | null>;
}

interface WelcomeTemplate {
  render(customerId: string): string;
}

type WelcomeCommand = Readonly<{
  actorId: string;
  customerId: string;
  idempotencyKey: string;
}>;
~~~

**allowsWelcomeMessage** là thuộc tính minh họa cho trạng thái đồng ý nhận loại thông báo này. Trong hệ thống thật, quyền đồng ý có thể thay đổi theo thời gian, nguồn dữ liệu phải có thẩm quyền, và một lần kiểm tra ở bộ nhớ chưa chắc bảo vệ toàn bộ thời điểm giao dịch.

### 8.2. Facade điều phối, không tự gửi qua SDK

~~~typescript
class WelcomeNotificationFacade {
  constructor(
    private readonly contacts: ContactDirectory,
    private readonly template: WelcomeTemplate,
    private readonly sender: NotificationSender
  ) {}

  async sendWelcome(
    command: WelcomeCommand
  ): Promise<DeliveryReceipt> {
    const actorId = requireNonBlank(
      command.actorId,
      "INVALID_ACTOR_ID"
    );

    const customerId = requireNonBlank(
      command.customerId,
      "INVALID_CUSTOMER_ID"
    );

    const key = requireNonBlank(
      command.idempotencyKey,
      "INVALID_IDEMPOTENCY_KEY"
    );

    const contact = await this.contacts.findByCustomerId(
      customerId
    );

    if (contact === null) {
      throw new Error("CONTACT_NOT_FOUND");
    }

    if (!contact.allowsWelcomeMessage) {
      throw new Error("CONTACT_OPTED_OUT");
    }

    const destination = requireNonBlank(
      contact.destination,
      "INVALID_DESTINATION"
    );

    const body = requireNonBlank(
      this.template.render(customerId),
      "INVALID_MESSAGE_BODY"
    );

    return this.sender.send({
      actorId,
      destination,
      body,
      idempotencyKey: key
    });
  }
}
~~~

Caller bây giờ chỉ sử dụng:

~~~typescript
const receipt = await facade.sendWelcome({
  actorId: "USER-1",
  customerId: "CUSTOMER-42",
  idempotencyKey: "WELCOME-CUSTOMER-42-V1"
});
~~~

**Facade có giá trị vì nó che sự phối hợp của nhiều subsystem**, đặt thứ tự kiểm tra trước khi gửi, và công bố một thao tác có nghĩa. Nó không chỉ nhân bản chữ ký **sender.send**.

### 8.3. Facade và Application Service có thể giao nhau

Một class **WelcomeNotificationFacade** điều phối use case cũng có thể được gọi là **application service** hoặc **use-case service** tùy kiến trúc. Pattern **Facade** nhấn mạnh **giao diện đơn giản hóa trước subsystem**; application service nhấn mạnh **điều phối một thao tác ứng dụng**. Hai mô tả không nhất thiết loại trừ nhau.

Điều cần giữ là **ranh giới trách nhiệm**: các policy miền có chủ sở hữu, provider adapter quản lý giao thức, proxy quản lý quyền, decorator quản lý telemetry, còn facade điều phối lời gọi. Không nên bắt Facade tự xử lý mọi phương thức thông báo, mọi template, mọi quyền và mọi provider trong một lớp quá lớn.

### 8.4. Facade mỏng vẫn có thể đáng giữ

Nếu Facade chỉ còn một lời gọi sau khi hệ thống đơn giản hóa, nó vẫn có thể bảo vệ **public API đơn giản** hoặc hợp đồng use case được công bố. Nhưng phải kiểm chứng consumer, ranh giới và lợi ích thay đổi. Không nên giữ nó vĩnh viễn chỉ vì từng có thời điểm nhiều subsystem.

### 8.5. Facade không phải Generic Manager

Một lớp **EverythingFacade** chứa thao tác đặt hàng, tính thuế, xuất hóa đơn, gửi SMS, tạo user và truy vấn báo cáo có nguy cơ trở thành **Large Class**. Facade nên đơn giản hóa **một nhóm chức năng có ranh giới rõ**, không trở thành nơi đưa vào mọi phương thức chưa tìm được owner.

## 9. Khi các pattern được ghép vào một luồng

Có thể cấu hình sender trong ứng dụng:

~~~typescript
const adapter: NotificationSender =
  new LegacySmsAdapter(legacySmsApi);

const protectedSender: NotificationSender =
  new AuthorizedSenderProxy(adapter, permission);

const measuredSender: NotificationSender =
  new MeasuredSenderDecorator(
    protectedSender,
    metrics,
    clockNowMs
  );

const facade = new WelcomeNotificationFacade(
  contacts,
  template,
  measuredSender
);
~~~

Các giá trị **legacySmsApi**, **permission**, **metrics**, **clockNowMs**, **contacts** và **template** là dependency được cung cấp từ composition root; chúng không được tự khai báo trong đoạn code minh họa. **Composition root** được quyền biết các implementation cụ thể để kết nối hệ thống, còn caller của Facade không cần biết chúng.

### 9.1. Luồng thành công

~~~mermaid
sequenceDiagram
  participant Client as Caller
  participant Facade as WelcomeFacade
  participant Contacts as ContactDirectory
  participant Meter as Decorator
  participant Guard as Proxy
  participant Adapt as Adapter
  participant Provider as Legacy SMS

  Client->>Facade: sendWelcome(command)
  Facade->>Contacts: findByCustomerId
  Contacts-->>Facade: destination + consent
  Note over Facade: Render template, validate input
  Facade->>Meter: send(request)
  Meter->>Guard: send(request)
  Guard->>Guard: canSend(actor,destination)
  Guard->>Adapt: send(request)
  Adapt->>Provider: pushSms(mapped command)
  Provider-->>Adapt: accepted + refId
  Adapt-->>Guard: DeliveryReceipt
  Guard-->>Meter: DeliveryReceipt
  Meter->>Meter: record success metric
  Meter-->>Facade: DeliveryReceipt
  Facade-->>Client: DeliveryReceipt
~~~

Mỗi tầng có một điều kiện quan sát được. Nếu xóa một tầng, có thể mất **dịch giao thức**, **kiểm soát quyền**, **telemetry**, hoặc **đơn giản hóa use case**. Trong khi đó, một **SenderManager** chỉ forward có thể được loại mà không làm mất các trách nhiệm ấy.

### 9.2. Thứ tự wrapper có ý nghĩa

Hai cấu hình này không nhất thiết tương đương:

~~~text
A: MeasuredDecorator → AuthorizedProxy → Adapter
B: AuthorizedProxy → MeasuredDecorator → Adapter
~~~

Ở **A**, decorator đo cả trường hợp bị proxy từ chối quyền; ở **B**, decorator chỉ thấy những yêu cầu đã vượt qua kiểm tra quyền. Nếu metrics phục vụ audit số yêu cầu bị từ chối, A có thể phù hợp hơn. Nếu chỉ cần đo hiệu năng provider sau authorization, B có thể phù hợp hơn.

**Thứ tự wrapper là quyết định hợp đồng**, không chỉ một chi tiết refactoring. Test nên nêu rõ những trường hợp được phép, bị từ chối và provider thất bại.

### 9.3. Không mặc định “nhiều pattern = kiến trúc tốt”

Một hệ thống chỉ gửi thông báo nội bộ có thể không cần cả proxy riêng, decorator riêng và facade riêng. Nếu authorization đã được bảo vệ chắc ở use case, thêm proxy có thể làm trùng trách nhiệm mà không tăng an toàn. Nếu không có yêu cầu metrics riêng, decorator có thể không có lợi ích.

Chỉ thêm những tầng có **rủi ro cần kiểm soát** hoặc **hợp đồng cần bảo vệ** được xác nhận.

## 10. Phân biệt bằng sự thay đổi mà từng lớp cách ly

Một tiêu chí rất hữu ích là hỏi **những thay đổi nào sẽ được giữ trong phạm vi một thành phần**.

| Thay đổi | Lớp nên chịu trách nhiệm chính | Lớp không nên bị buộc sửa chỉ vì thay đổi ấy |
| --- | --- | --- |
| Provider đổi **recipient → phoneNumber**. | **Adapter** | Facade, policy quyền, caller của NotificationSender. |
| Provider đổi ý nghĩa lỗi **TEMP_UNAVAILABLE**. | **Adapter**, cùng hợp đồng lỗi nội bộ. | Template, contact lookup. |
| Thay quy tắc actor nào được gửi. | **Proxy/Authorization Policy** ở ranh giới có thẩm quyền. | Adapter giao thức SMS. |
| Cần thống kê latency gửi tin. | **Decorator** hoặc instrumentation boundary phù hợp. | Business template, provider DTO. |
| Quy trình chào mừng thêm kiểm tra consent. | **Facade/use case** hoặc policy consent có owner. | LegacySmsAdapter, trừ khi giao thức provider đòi trường mới. |
| Thay cách gọi nhiều subsystem khi gửi welcome. | **Facade/use case** | Caller cấp cao chỉ gọi sendWelcome. |
| Chỉ đổi tên một method delegate không thêm ngữ nghĩa. | Có thể phải sửa **Middle Man** không cần thiết. | Nếu loại tầng dư, giảm một nơi sửa. |

Mục tiêu là **giảm những thay đổi lan truyền không có lý do nghiệp vụ**, không phải cố ép mọi thay đổi chỉ tác động một file. Có những thay đổi hợp đồng thật sự cần sửa nhiều tầng; điều đó không tự là Shotgun Surgery.

## 11. Năm lớp có cùng phương thức, nhưng test khác nhau

Một phương thức **send** có thể trông gần giống nhau ở nhiều lớp. Để phân biệt trách nhiệm, hãy đặt **test bảo vệ điều khác biệt**.

| Lớp | Test có nghĩa |
| --- | --- |
| **SenderManager** nghi là Middle Man | Nếu bỏ lớp, request/receipt/lỗi/side effect giữ nguyên và không mất contract hay boundary đã cam kết. |
| **LegacySmsAdapter** | Mapping đúng recipient/content/dedupKey; translate lỗi provider; không báo thành công khi thiếu refId. |
| **AuthorizedSenderProxy** | Bị từ chối thì **inner không được gọi**; được phép thì gọi đúng một lần. |
| **MeasuredSenderDecorator** | Ghi đúng success/failure metric, không sửa request/receipt/lỗi và không làm lộ PII. |
| **WelcomeNotificationFacade** | Tra contact, kiểm tra consent, render template, gửi đúng một lần, từ chối trước side effect khi đầu vào sai. |

Một test kiểu “mock verify method B được gọi” thường chưa đủ để chứng minh tầng trung gian **có ích**. Cần test **hợp đồng mà tầng ấy sở hữu**.

## 12. Test Adapter: dịch đúng cả thành công và thất bại

### 12.1. Mapping từ port nội bộ sang provider

~~~typescript
it("maps notification request to legacy SMS contract", async () => {
  const captured: LegacySmsCommand[] = [];

  const legacy: LegacySmsApi = {
    pushSms: async command => {
      captured.push(command);
      return {
        accepted: true,
        refId: "PROVIDER-101"
      };
    }
  };

  const adapter = new LegacySmsAdapter(legacy);

  const receipt = await adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Chào mừng",
    idempotencyKey: "KEY-101"
  });

  expect(captured).toEqual([{
    recipient: "TEST-RECIPIENT",
    content: "Chào mừng",
    dedupKey: "KEY-101"
  }]);

  expect(receipt).toEqual({
    providerMessageId: "PROVIDER-101"
  });
});
~~~

**TEST-RECIPIENT** là dữ liệu giả chỉ phục vụ unit test, không phải một địa chỉ SMS hợp lệ để gửi thật. Điều cần bảo vệ là **ánh xạ chính xác**, không phải định dạng của một nhà cung cấp cụ thể.

### 12.2. Không hợp thức hóa lỗi provider

~~~typescript
it("translates provider rejection into application error", async () => {
  const legacy: LegacySmsApi = {
    pushSms: async () => ({
      accepted: false,
      errorCode: "RATE_LIMITED"
    })
  };

  const adapter = new LegacySmsAdapter(legacy);

  await expect(adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-102"
  })).rejects.toThrow(
    "SMS_PROVIDER_REJECTED:RATE_LIMITED"
  );
});

it("rejects a successful reply without a reference", async () => {
  const legacy: LegacySmsApi = {
    pushSms: async () => ({
      accepted: true
    })
  };

  const adapter = new LegacySmsAdapter(legacy);

  await expect(adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-103"
  })).rejects.toThrow("INVALID_PROVIDER_RECEIPT");
});
~~~

Các test này chứng minh một **chuyển đổi hợp đồng có ý nghĩa**. Nếu chỉ nhìn một call tới pushSms, reviewer sẽ bỏ qua trách nhiệm xử lý reply và lỗi.

## 13. Test Proxy: từ chối trước khi có side effect

~~~typescript
it("blocks unauthorized sending without calling inner", async () => {
  const calls: NotificationRequest[] = [];

  const inner: NotificationSender = {
    send: async request => {
      calls.push(request);
      return { providerMessageId: "UNEXPECTED" };
    }
  };

  const permission: NotificationPermission = {
    canSend: async () => false
  };

  const proxy = new AuthorizedSenderProxy(
    inner,
    permission
  );

  await expect(proxy.send({
    actorId: "USER-NO-ACCESS",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-201"
  })).rejects.toThrow("NOTIFICATION_FORBIDDEN");

  expect(calls).toEqual([]);
});
~~~

Một test khác cần xác nhận **allowed=true** thì proxy truyền đúng request và trả receipt của inner, không sửa nội dung ngoài hợp đồng. Với hệ thống thật, phải kiểm tra authorization ở tất cả các đường gọi và các tình huống TOCTOU (quyền thay đổi giữa check và side effect) nếu có yêu cầu tương ứng.

### 13.1. Vì sao test riêng của proxy quan trọng?

Nếu bỏ proxy và cho caller gọi adapter trực tiếp, test gửi tin thành công có thể **vẫn xanh**. Chỉ test đường từ chối xác minh được trách nhiệm mà proxy bảo vệ.

### 13.2. Không tự ghi nhận mọi proxy là an toàn bảo mật

Proxy hoạt động trong một chuỗi dependency được cấp phát đúng. Nếu codebase còn một đường lấy **LegacySmsAdapter** trực tiếp mà không kiểm tra quyền, proxy không bảo vệ đường ấy. Cần xem composition root, quyền tạo instance và chính sách server-side, không chỉ unit test của wrapper.

## 14. Test Decorator: thêm quan sát, không thay hợp đồng gửi

~~~typescript
it("records a success metric and preserves the receipt", async () => {
  const recorded: SendMetric[] = [];

  const inner: NotificationSender = {
    send: async () => ({
      providerMessageId: "PROVIDER-301"
    })
  };

  const metrics: NotificationMetrics = {
    record: metric => {
      recorded.push(metric);
    }
  };

  const timestamps = [100, 118];
  const clock = () => timestamps.shift() ?? 118;

  const decorated = new MeasuredSenderDecorator(
    inner,
    metrics,
    clock
  );

  const result = await decorated.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-301"
  });

  expect(result).toEqual({
    providerMessageId: "PROVIDER-301"
  });

  expect(recorded).toEqual([{
    outcome: "success",
    durationMs: 18
  }]);
});
~~~

### 14.1. Đường thất bại cũng phải giữ lỗi gốc

~~~typescript
it("records failure without replacing the original error", async () => {
  const original = new Error("PROVIDER_TIMEOUT");
  const recorded: SendMetric[] = [];

  const inner: NotificationSender = {
    send: async () => {
      throw original;
    }
  };

  const decorator = new MeasuredSenderDecorator(
    inner,
    { record: metric => recorded.push(metric) },
    () => 100
  );

  await expect(decorator.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-302"
  })).rejects.toBe(original);

  expect(recorded).toEqual([{
    outcome: "failure",
    durationMs: 0
  }]);
});
~~~

Nếu **metrics.record** có thể lỗi, test thêm rằng lỗi đo lường không làm thay kết quả gửi theo chính sách **best-effort** đã chọn. Nếu nghiệp vụ yêu cầu **audit bền vững**, phải chọn cơ chế khác, không áp dụng quy tắc nuốt lỗi cho audit.

## 15. Test Facade: giữ đơn giản hóa use case

Một test Facade nên xác minh **trình tự có ý nghĩa** và **không gửi khi thiếu consent**, chứ không cần test toàn bộ implementation bên dưới của adapter/proxy/decorator.

~~~typescript
it("looks up contact, renders, then sends welcome", async () => {
  const events: string[] = [];

  const contacts: ContactDirectory = {
    findByCustomerId: async id => {
      events.push("lookup:" + id);
      return {
        destination: "TEST-RECIPIENT",
        allowsWelcomeMessage: true
      };
    }
  };

  const template: WelcomeTemplate = {
    render: id => {
      events.push("render:" + id);
      return "Xin chào " + id;
    }
  };

  const sender: NotificationSender = {
    send: async request => {
      events.push("send:" + request.destination);
      return { providerMessageId: "PROVIDER-401" };
    }
  };

  const facade = new WelcomeNotificationFacade(
    contacts,
    template,
    sender
  );

  const result = await facade.sendWelcome({
    actorId: "USER-1",
    customerId: "CUSTOMER-1",
    idempotencyKey: "KEY-401"
  });

  expect(result.providerMessageId).toBe("PROVIDER-401");
  expect(events).toEqual([
    "lookup:CUSTOMER-1",
    "render:CUSTOMER-1",
    "send:TEST-RECIPIENT"
  ]);
});
~~~

### 15.1. Không gửi khi không được nhận thông báo

~~~typescript
it("does not send when contact opted out", async () => {
  let sent = 0;

  const contacts: ContactDirectory = {
    findByCustomerId: async () => ({
      destination: "TEST-RECIPIENT",
      allowsWelcomeMessage: false
    })
  };

  const template: WelcomeTemplate = {
    render: () => "Welcome"
  };

  const sender: NotificationSender = {
    send: async () => {
      sent += 1;
      return { providerMessageId: "UNEXPECTED" };
    }
  };

  const facade = new WelcomeNotificationFacade(
    contacts,
    template,
    sender
  );

  await expect(facade.sendWelcome({
    actorId: "USER-1",
    customerId: "CUSTOMER-1",
    idempotencyKey: "KEY-402"
  })).rejects.toThrow("CONTACT_OPTED_OUT");

  expect(sent).toBe(0);
});
~~~

Các test trên chứng minh **Facade có trách nhiệm ứng dụng**: không có contact hoặc người nhận không cho phép thì không gửi; một request hợp lệ đi qua các bước theo thứ tự có nghĩa.

**Giới hạn:** test này không chứng minh consent đã được cập nhật nguyên tử với một thao tác gửi ở hệ thống phân tán. Sự nhất quán theo thời gian, retry và audit cần được xác định ở tầng tích hợp theo chính sách thật.

## 16. Test Remove Middle Man: giữ hành vi và hợp đồng

Giả sử **SenderManager** là lớp nội bộ không có nghĩa vụ tương thích hay boundary riêng. Một migration có thể thay:

~~~typescript
const senderBefore: NotificationSender =
  new SenderManager(realSender);

const senderAfter: NotificationSender = realSender;
~~~

Cùng một bộ test hợp đồng phải áp dụng cho cả hai cách cấu hình.

### 16.1. Các điều nên đối chiếu

| Hợp đồng | Trước | Sau | Cần khớp? |
| --- | --- | --- | --- |
| Request truyền xuống provider | NotificationRequest ban đầu | Cùng nội dung | Có |
| Receipt khi thành công | providerMessageId | Cùng giá trị | Có |
| Lỗi provider | Reject với lỗi tương ứng | Giữ nguyên theo hợp đồng | Có |
| Số lần side effect | Một lần gọi sender | Một lần gọi sender | Có |
| Kiểm soát quyền | Proxy trong chuỗi khi cần | Proxy vẫn trong chuỗi | Có |
| Metrics | Decorator còn hoạt động | Decorator còn hoạt động | Có |
| Public API | Nếu có caller ngoài | Phải xử lý tương thích | Cần kế hoạch |

Nếu trong quá trình xóa **SenderManager**, lập trình viên vô tình thay **protectedSender** bằng **adapter** trực tiếp, lưới test authorization phải báo lỗi. Xóa lớp dư **không được đồng thời xóa lớp bảo vệ**.

### 16.2. Kiểm chứng loại bỏ một lời gọi chuyển tiếp

~~~typescript
it("keeps the delegated sender contract", async () => {
  const calls: NotificationRequest[] = [];

  const realSender: NotificationSender = {
    send: async request => {
      calls.push(request);
      return { providerMessageId: "PROVIDER-501" };
    }
  };

  const request: NotificationRequest = {
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-501"
  };

  const withMiddleMan = new SenderManager(realSender);
  const oldResult = await withMiddleMan.send(request);
  const newResult = await realSender.send(request);

  expect(oldResult).toEqual({
    providerMessageId: "PROVIDER-501"
  });

  expect(newResult).toEqual(oldResult);
  expect(calls).toEqual([request, request]);
});
~~~

Test này gọi cùng sender **hai lần** để so kết quả trong phạm vi unit test, chứ không có nghĩa nên gửi cùng một tin hai lần trên hệ thống thật. Khi thử với provider thật, không thực hiện so sánh bằng cách phát hai SMS; dùng fake, staging có hợp đồng hoặc characterization test an toàn. **Idempotency key không tự đảm bảo** hai lời gọi ngoài đời sẽ bị gộp.

Test chỉ là một phần của quyết định: trước khi xóa class phải xác minh **caller, hợp đồng công khai, cấu hình dependency injection và ranh giới phiên bản**.

## 17. Những trường hợp khó: tên pattern có thể chồng lấn

### 17.1. Adapter và Facade

Một Facade có thể **dịch một số dữ liệu** để caller dễ dùng; Adapter cũng có thể cung cấp API thuận tiện. Để phân biệt trọng tâm:

- **Adapter:** chính là **mismatch giữa hai contract**; khi provider đổi field, adapter thay đổi.
- **Facade:** chính là **sự phức tạp trong cách phối hợp subsystem**; khi workflow thay đổi, Facade thay đổi.

Một class có thể mang cả hai trách nhiệm nếu phạm vi nhỏ, nhưng khi lớn dần nên cân nhắc tách để giảm lý do thay đổi.

### 17.2. Proxy và Decorator

Cả hai có thể triển khai cùng interface, giữ tham chiếu tới **inner** và thực hiện hành vi trước/sau delegation.

- Authorization/lazy/remote thường được mô tả là **Proxy**.
- Metrics/tracing/behavior augmentation thường được mô tả là **Decorator**.

Một wrapper **caching** có thể được gọi theo hai pattern, tùy nó được hiểu là kiểm soát truy cập tới subject hay bổ sung năng lực cho nó. Điều quan trọng hơn là **test freshness, invalidation và hợp đồng cache**.

### 17.3. Facade và Middle Man

Một Facade thường có một số method delegate rất mỏng, đặc biệt khi subsystem đã được rút gọn. Không tự kết luận Facade trở thành Middle Man chỉ vì **một method** trả trực tiếp kết quả.

Hãy hỏi: các consumer có đang phụ thuộc vào **API Facade ổn định** không? Class có che đường đi và quyết định phối hợp cần thiết không? Nếu không còn những giá trị đó và chỉ là một lớp pass-through nội bộ, nó có thể đã trở thành Middle Man theo thời gian.

### 17.4. Proxy, Adapter và Decorator có thể cùng tồn tại

Một **remote API** có thể cần Adapter để dịch giao thức, Proxy để kiểm soát access hoặc lazy connection, Decorator để đo latency. Việc xóa lớp chỉ vì “quá nhiều wrapper” có thể phá các hợp đồng khác nhau. Nhưng nếu nhiều lớp cùng thực hiện **cùng một kiểm tra quyền** một cách trùng lặp, phải xác định đâu là ranh giới có thẩm quyền và bỏ cơ chế dư nếu an toàn.

### 17.5. Pattern không phải giấy chứng nhận chất lượng

Một class mang tên **PaymentFacade** nhưng chỉ gọi một service không có giá trị thêm vẫn đáng xem xét. Một class mang tên **NotificationProxy** nhưng không kiểm tra quyền, không quản lý truy cập, không che remote hoặc cache có thể chỉ là một Middle Man.

**Chẩn đoán thực tế hơn nhãn thiết kế.**

## 18. Khi nào một lớp mỏng vẫn bảo vệ một hợp đồng quan trọng?

Một **stable port** có thể chỉ có một implementation production. Điều đó không tự biến nó thành Middle Man.

### 18.1. Ranh giới module có vòng đời thay đổi khác nhau

Ứng dụng sử dụng **NotificationSender**, còn provider tích hợp có thể thay đổi hàng quý. Port có ích vì use case không phải import SDK provider. **LegacySmsAdapter** có ích vì mapping thay đổi riêng.

Không nên xóa **NotificationSender** rồi cho Facade import trực tiếp **LegacySmsApi** chỉ để giảm một interface; làm vậy có thể đưa coupling ngược vào application.

### 18.2. API công khai và phiên bản

Một SDK đã xuất bản **notifications.sendWelcome(...)** có thể thực hiện một lời gọi bên trong. Nếu consumer ngoài còn dùng nó, đó là **hợp đồng đã cam kết**. Muốn đơn giản hóa phải cân nhắc versioning, deprecation và lộ trình migration.

Việc “Find Usages = 0” trong một repository không chứng minh không có consumer khác; code có thể được gọi từ đối tác, plugin, cấu hình hoặc script ngoài.

### 18.3. Boundary bảo mật hoặc audit

Một Proxy có thể chỉ chứa một câu kiểm tra trước khi delegate. Số dòng ít không làm rủi ro bỏ kiểm tra nhỏ đi. Nếu đó là ranh giới quyền bắt buộc, chỉ được loại sau khi có kiểm soát thay thế **được chứng minh tương đương** ở mọi đường truy cập.

Tương tự, audit bắt buộc không nên bị coi là telemetry tùy chọn để xóa vì body method đơn giản.

### 18.4. Composition root và dependency injection

Một lớp bọc có thể được container dùng để quản lý **scope/lifecycle**. Ví dụ một proxy lazy tạo kết nối tại lần dùng đầu tiên. Nếu bỏ nó, đối tượng có thể được khởi tạo quá sớm hoặc sống sai scope.

Cần đọc cấu hình dependency injection **trong phạm vi được phép của nhiệm vụ thực tế** khi làm code review, không phán đoán chỉ từ source của một class.

## 19. Hậu quả của việc xóa Middle Man quá tay

### 19.1. Làm lộ subsystem cho caller

Facade được xóa, caller phải tự tra contact, render template, kiểm tra consent và gọi sender. Điều đó có thể tạo **Feature Envy** hoặc **Duplicate Code** mới, dù số class giảm.

### 19.2. Cho tầng miền phụ thuộc SDK bên ngoài

Xóa Adapter làm use case nhận response **accepted/refId** và tự chuyển mã lỗi provider. Từ một ranh giới rõ, chi tiết tích hợp lan ra nhiều nơi.

### 19.3. Bỏ kiểm soát quyền

Xóa Proxy khiến caller gọi trực tiếp subject. Một unit test chỉ kiểm tra đường thành công vẫn xanh, nhưng đường từ chối quyền bị phá.

### 19.4. Mất thông tin vận hành

Xóa Decorator làm mất số liệu được dùng để quan sát chất lượng provider hoặc xử lý sự cố. Tính năng chính vẫn chạy nên thiếu hụt có thể chỉ lộ ra khi incident xảy ra.

### 19.5. Phá public API

Caller cũ vẫn import tên Facade hoặc Manager và không biên dịch được sau khi xóa. Ngay cả nếu code nội bộ đã chạy, consumer ngoài có thể bị ảnh hưởng. Cần chứng cứ về phạm vi hỗ trợ.

### 19.6. Tạo phụ thuộc vòng hoặc đảo chiều

Nếu xóa tầng trung gian đang giữ boundary, module application có thể import trực tiếp module adapter, rồi adapter lại import domain. Không nhất thiết phát sinh vòng trong mọi trường hợp nhưng **hướng phụ thuộc** cần được kiểm tra.

### 19.7. Thay đổi ngầm hành vi lỗi/retry

Một wrapper có thể đang chuyển **provider timeout** thành mã lỗi ứng dụng, thêm idempotency key hoặc kiểm soát retry. Bỏ nó rồi gọi trực tiếp có thể thay **lỗi, số lần thực thi, thời gian timeout và side effect**. Phải đọc cả các decorator/proxy composition trước khi xóa.

## 20. Hậu quả của việc giữ Middle Man dư thừa quá lâu

Ngược lại, giữ quá nhiều tầng không có giá trị cũng gây vấn đề.

- **Khó truy vết:** từ use case đến hành vi thật phải qua nhiều wrapper cùng tên.
- **Thay đổi lan rộng:** sửa chữ ký phải cập nhật nhiều lớp chỉ chuyển tiếp.
- **Test trùng lặp:** hàng loạt test kiểm tra “A gọi B” không bảo vệ chính sách riêng.
- **Nhiều dependency injection binding:** thêm cấu hình và lỗi khởi tạo mà không thêm giá trị.
- **Giấu trách nhiệm thật:** tên **Manager/Service/Facade** quá chung khiến khó biết lớp nào thực hiện logic.
- **Ngăn caller dùng interface thích hợp:** một wrapper bắt caller đi qua API rất rộng dù họ chỉ cần một port nhỏ.
- **Chi phí nhận thức:** reviewer phải phân loại nhiều abstraction trước khi tìm hợp đồng thật.

Tuy nhiên, không nên suy rằng xóa wrapper luôn cải thiện hiệu năng rõ rệt. Chi phí một lời gọi trong cùng tiến trình thường không đáng kể so với mạng hoặc database. **Lợi ích chính của Remove Middle Man thường là giảm coupling và chi phí bảo trì**, không phải khẳng định cải thiện latency nếu chưa đo.

## 21. Các chỉ số nên dùng như tín hiệu chẩn đoán

| Tín hiệu | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Tỷ lệ method chỉ delegate** | Gợi ý lớp có thể ít trách nhiệm. | Proxy/Decorator/Adapter hợp lệ cũng có delegation. |
| **Số bước từ caller tới implementation thực** | Gợi ý chi phí tìm hiểu code. | Boundary chính đáng vẫn tạo nhiều bước. |
| **Số nơi phải sửa khi đổi chữ ký** | Phát hiện lớp pass-through tạo churn. | Đổi public contract thật có thể cần sửa nhiều nơi. |
| **Số hành vi riêng có test** | Cho thấy tầng có contract riêng hay không. | Một kiểm tra authorization có thể chỉ vài dòng nhưng cực kỳ quan trọng. |
| **Số consumer ngoài module/repository** | Giúp đánh giá tương thích. | Tìm references tĩnh không thấy mọi plugin và client ngoài. |
| **Số dependency hạ tầng lộ ra khi xóa** | Đánh giá boundary còn cần thiết. | Thêm một port có thể tăng file nhưng giảm coupling. |
| **Tỷ lệ mock chỉ để đi qua wrapper** | Có thể cho thấy test ràng buộc cấu trúc quá mức. | Có test contract thực sự cần mock. |
| **Lỗi vận hành do wrapper order** | Phát hiện cấu hình sai hoặc side effect trùng. | Thiếu incident không chứng minh không có rủi ro. |

Không có ngưỡng chung như “hơn 70% delegate thì bắt buộc xóa”. Hãy xem **lý do tồn tại, loại nghĩa vụ và tác động khi bỏ**.

### 21.1. Ví dụ phiếu đánh giá cho một lớp chuyển tiếp

| Câu hỏi | Bằng chứng mong muốn |
| --- | --- |
| Lớp có **public contract** không? | Tài liệu API, consumer, version và lịch deprecation. |
| Có biến đổi dữ liệu/hợp đồng không? | Mapping test, mã lỗi, chuyển kiểu/đơn vị. |
| Có kiểm soát truy cập hoặc lifecycle không? | Policy test, luồng bị từ chối, kế hoạch khởi tạo. |
| Có bổ sung hành vi hữu ích không? | Metrics/tracing/audit test và người dùng kết quả. |
| Có che nhiều subsystem không? | Caller không cần tự phối hợp các bước, test use case. |
| Khi xóa, dependency nào lộ ra? | Sơ đồ import/port trước–sau. |
| Có thể bỏ mà giữ đúng hành vi không? | Characterization + contract tests + migration. |

Nếu không tìm được giá trị nào sau khi điều tra hợp lý và lớp chỉ chuyển tiếp, đề xuất Remove Middle Man có căn cứ.

## 22. Quy trình refactoring một tầng trung gian

### Bước 1 — Xác định lớp bị nghi là Middle Man

Ghi rõ lớp nào, method nào, caller nào. Không chọn toàn bộ hệ wrapper làm mục tiêu chỉ vì các tên lớp nghe giống nhau.

### Bước 2 — Liệt kê trách nhiệm và hợp đồng thật

Tìm mapping, validation, authorization, metrics, cache, transaction, policy, compatibility hoặc lifecycle. Có trách nhiệm nào chỉ xuất hiện trong cấu hình runtime không? Xác định owner của chúng.

### Bước 3 — Vẽ đường phụ thuộc và vị trí side effect

Lập sơ đồ từ caller tới implementation. Đánh dấu nơi gọi network, gửi SMS, ghi DB, ghi metric và kiểm tra quyền. Đừng xóa một lớp trước khi biết **ai đang bảo vệ các tác dụng phụ ấy**.

### Bước 4 — Xác minh consumer và phạm vi tương thích

Kiểm tra caller trực tiếp, dependency injection, cấu hình, plugin, API công khai và client ngoài. Với thư viện/SDK, không tự suy rằng không có references trong source là không có consumer.

### Bước 5 — Ghi hành vi trước khi thay

Có test request/receipt/lỗi, đường từ chối quyền, metrics và điều phối facade. Nếu hành vi cũ sai đặc tả, phân loại **sửa lỗi** riêng thay vì xem mọi thay đổi là refactoring giữ nguyên.

### Bước 6 — Chọn thao tác nhỏ nhất

- **Inline Method / Remove Middle Man:** khi thực sự không có trách nhiệm riêng.
- **Giữ hoặc tinh gọn Facade:** khi che nhiều subsystem hoặc bảo vệ public use case.
- **Giữ Adapter:** khi có mismatch contract hoặc boundary tích hợp.
- **Giữ Proxy:** khi kiểm soát access, lazy, remote hoặc cache có giá trị.
- **Giữ Decorator:** khi bổ sung hành vi được sử dụng và có hợp đồng rõ.

### Bước 7 — Di chuyển caller theo ranh giới

Nếu loại SenderManager, inject NotificationSender đúng chỗ thay vì chuyển tất cả caller sang LegacySmsApi. Cần bảo đảm **Proxy/Decorator vẫn trong chuỗi** nếu chúng đang bảo vệ hành vi.

### Bước 8 — Kiểm tra import và dependency injection

Thay đổi constructor, composition root, type reference và test setup theo đúng phạm vi. Xác minh không tạo dependency cycle, không lộ hạ tầng vào domain và không bypass policy quan trọng.

### Bước 9 — Chạy lưới test và đánh giá side effect

Có test unit cho contract của từng pattern, integration cho adapter/provider và authorization theo rủi ro thực tế. Kiểm tra thứ tự wrapper, lỗi bị ném và số lần gửi.

### Bước 10 — Đánh giá lợi ích sau refactor

Đường đi tới implementation có rõ hơn không? Một thay đổi provider có còn được cách ly? Hợp đồng caller vẫn ổn không? Số tầng pass-through giảm mà không mất kiểm soát quyền hay khả năng quan sát không? Nếu có, refactor đạt mục tiêu.

## 23. Những sai lầm chẩn đoán thường gặp

### 23.1. Đồng nhất “một dòng return” với Middle Man

~~~typescript
send(request) {
  return this.inner.send(request);
}
~~~

Body giống nhau có thể xuất hiện trong wrapper đang bảo vệ **module contract** hoặc vị trí được composition root gắn policy. Chỉ nhìn method là chưa đủ.

### 23.2. Tin tên class hơn hợp đồng

**OrderFacade** không tự là Facade nếu nó chỉ nhân bản tên method. **PaymentProxy** không tự là Proxy có giá trị nếu không kiểm soát điều gì. Chẩn đoán bằng nhiệm vụ và test.

### 23.3. Xóa Adapter vì provider mới “gần giống” port

Dù hiện tại chữ ký tương đồng, provider có thể có lỗi, đơn vị hoặc lifecycle khác. Nếu caller bị buộc import provider SDK, cần cân nhắc boundary dài hạn. Đồng thời tránh giữ Adapter vô hạn chỉ vì tên pattern nếu ranh giới thật sự không còn.

### 23.4. Đưa authorization vào logger decorator

Nếu hệ thống coi logging/metrics là best-effort mà đặt kiểm tra quyền cùng một wrapper có thể nuốt lỗi, ranh giới bảo mật bị sai. Authorization cần chính sách fail-closed phù hợp, không được biến thất bại của policy thành cho phép gửi.

### 23.5. Gọi telemetry là audit bắt buộc

Metrics best-effort có thể bỏ qua lỗi ghi; audit nghiệp vụ cần độ tin cậy và giao dịch khác. Dùng cùng một decorator cho cả hai mà không phân biệt nghĩa vụ là rủi ro.

### 23.6. Thêm retry ở Decorator mà không xét idempotency

Retry có thể làm provider nhận nhiều lệnh gửi. Truyền idempotency key không tự đủ; cần kiểm tra provider thực sự hỗ trợ, phạm vi key, phản hồi khi timeout và xử lý trạng thái không chắc chắn.

### 23.7. Gộp toàn bộ subsystem vào Facade

Facade có thể dần thành Large Class nếu ôm mọi use case và business policy. Chia theo nhóm trách nhiệm, không gom chỉ vì caller muốn “một class duy nhất”.

### 23.8. Xóa proxy rồi giữ reference trực tiếp đến subject

Unit test khi gọi qua proxy vẫn pass, nhưng một nhánh production có thể dùng subject trực tiếp. Cần kiểm tra mọi đường gọi, composition root, quyền cấp phát instance và ranh giới server-side.

### 23.9. Thêm proxy chỉ để giữ một method forwarding

Nếu không kiểm soát access, lifecycle, remote hay caching, một lớp tên **Proxy** có thể thực chất là Middle Man. Chưa có bằng chứng không đồng nghĩa nên giữ để “future-proof”.

### 23.10. Bỏ qua lỗi khi chuyển giao diện

Một adapter trước đây chuyển provider error thành lỗi ứng dụng. Xóa nó có thể làm caller nhận mã khác hoặc một reply lỗi bị hiểu là success. Test cả đường thất bại, không chỉ happy path.

## 24. Liên hệ với các code smell khác

| Code smell | Mối liên hệ |
| --- | --- |
| **Message Chains** | Hide Delegate giúp caller không phải đi sâu vào object graph; lạm dụng Hide Delegate có thể tạo Middle Man. |
| **Feature Envy** | Một lớp chuyển tiếp không giải quyết được việc caller tự tính quy tắc thuộc object khác. |
| **Misplaced Behavior** | Đưa nghiệp vụ vào Facade/Adapter/Proxy sai trách nhiệm có thể thành hành vi đặt sai chỗ. |
| **Large Class** | Một Facade chung ôm nhiều subsystem và use case có thể có quá nhiều lý do thay đổi. |
| **Duplicate Code** | Lớp pass-through và các caller tự map provider có thể nhân bản logic; Adapter có thể tập trung mapping đúng chỗ. |
| **Shotgun Surgery** | Thay API ở delegate buộc sửa mọi lớp chuyển tiếp không có hợp đồng riêng. |
| **Premature Generalization** | Dựng nhiều interface, proxy, decorator hoặc registry chưa có consumer/nhu cầu. |
| **Lazy Class** | Một wrapper nhỏ không có nghĩa vụ riêng có thể ít giá trị, nhưng class nhỏ bảo vệ boundary vẫn đáng giữ. |
| **Temporary Field** | Proxy/Facade giữ state tạm qua nhiều request có thể dẫn tới dữ liệu cũ hoặc lỗi lifecycle. |
| **Data Class** | Một lớp chỉ giữ dependency và delegate có thể bị đánh giá sai nếu chỉ dựa vào số method, cần xem vai trò. |

Đừng giải quyết mọi tên code smell trong cùng một PR. Hãy ghi rõ **rủi ro ban đầu**, phạm vi trách nhiệm và cách test chứng minh thay đổi có ích.

## 25. Bài tập tình huống có hướng phân tích

### Bài A — Manager chuyển tiếp năm method

**NotificationManager** có năm phương thức, mỗi phương thức chuyển đúng tham số đến **NotificationService**. Không có API ngoài, policy, vòng đời hay mapping riêng được xác nhận.

**Hướng phân tích:** Ứng viên tốt cho **Remove Middle Man**. Xác minh composition root/caller và giữ mọi proxy/adapter hợp lệ. Test sự tương đương request, receipt, lỗi và side effect.

### Bài B — Adapter chỉ có một implementation

Ứng dụng dùng **PaymentGateway** nội bộ; **PartnerXAdapter** chuyển mã thanh toán và mã lỗi từ SDK đối tác. Hiện chỉ có Partner X.

**Hướng phân tích:** Không tự là Middle Man. Adapter bảo vệ **hợp đồng và sự khác biệt API** dù có một implementation. Test mapping, lỗi, đơn vị tiền và version trước khi quyết định xóa.

### Bài C — Facade điều phối ba subsystem

**ReportExportFacade.exportMonthlyReport()** tải dữ liệu, áp dụng quy tắc quyền và kết xuất report; caller chỉ cần reportId.

**Hướng phân tích:** Facade có giá trị đơn giản hóa workflow nếu trách nhiệm phù hợp. Không nên đưa I/O vào DTO chỉ để giảm số lớp; cũng tránh biến facade thành nơi chứa mọi policy không liên quan.

### Bài D — Proxy kiểm tra quyền một dòng

**ProtectedDocumentProxy.getDocument()** kiểm tra quyền rồi delegate, chỉ vài dòng. Reviewer muốn xóa vì “quá mỏng”.

**Hướng phân tích:** Kiểm tra quyền là hợp đồng có ý nghĩa. Xóa chỉ được khi mọi đường truy cập vẫn được bảo vệ tương đương. Test deny-no-side-effect và đường bypass, không đánh giá bằng số dòng.

### Bài E — Decorator chỉ ghi metric

**MeasuredHttpClient** triển khai cùng interface, đo latency rồi gọi client thật. Metrics đang được dùng cho SLO.

**Hướng phân tích:** Decorator bổ sung trách nhiệm observability. Giữ nếu hữu ích; kiểm tra metric không làm thay semantics của HTTP request hoặc che lỗi gốc. Nếu muốn xóa, phải có instrumentation thay thế đã được chứng minh.

### Bài F — Caching wrapper trả dữ liệu cũ

Một wrapper tên **ProductProxy** cache dữ liệu giá mà không có expiry/invalidation; sau khi thay giá, khách vẫn thấy giá cũ.

**Hướng phân tích:** Dù gọi là Proxy, thiết kế có lỗi. Cần hợp đồng freshness, key, invalidation, test cache miss/hit/stale hoặc bỏ cache nếu không có lợi ích.

### Bài G — Facade chỉ còn một lời gọi

Sau nhiều lần đơn giản hóa, **BillingFacade.charge()** chỉ delegate tới **BillingService.charge()**. Có một API public được đối tác sử dụng.

**Hướng phân tích:** Có thể giữ ranh giới tương thích dù body một dòng. Phải xem consumer, version, kế hoạch deprecation và coupling khi xóa. Nếu chỉ còn nội bộ, không có nghĩa vụ, có thể bỏ.

### Bài H — Adapter và Decorator cùng mapping

Một lớp **MetricsSmsAdapter** vừa dịch field nhà cung cấp vừa tạo metrics. Hai nhóm độc lập thường thay đổi từng phần, nhiều test khó setup.

**Hướng phân tích:** Có thể tách Adapter (hợp đồng provider) và Decorator (telemetry) để giảm lý do thay đổi. Nhưng không bắt buộc chia khi hệ thống nhỏ và chi phí tách không tương xứng.

### Bài I — Retry được đặt ở wrapper

**RetrySenderDecorator** tự thử lại mọi lỗi của send ba lần. Provider có thể đã tiếp nhận tin rồi timeout, nên người dùng nhận tin trùng.

**Hướng phân tích:** Retry thay đổi hành vi side effect, không phải decorator vô hại. Cần xác định idempotency, loại lỗi có thể retry, backoff, trạng thái không chắc chắn và yêu cầu nghiệp vụ trước khi áp dụng.

### Bài J — Proxy bị bypass

Application chính inject **AuthorizedSenderProxy**, nhưng một batch job gọi thẳng **LegacySmsAdapter** vì có quyền tạo instance.

**Hướng phân tích:** Proxy không còn bảo vệ mọi đường thực thi. Cần thiết kế boundary bắt buộc, phân quyền ở service có thẩm quyền hoặc composition kiểm soát đường gọi; test tích hợp về bypass.

### Bài K — Thêm nhiều Facade chỉ vì một chuỗi gọi dài

Một nhóm tạo **CustomerFacade → ProfileFacade → AddressFacade → PostalFacade** để tránh caller đọc chuỗi **customer.profile.address.postalCode**.

**Hướng phân tích:** Có thể chỉ tạo thêm Middle Man. Nên phân tích caller thực sự cần khái niệm nào, tạo một query/projection có tên tại owner thích hợp, không bọc từng mắt xích.

### Bài L — Proxy và Decorator cùng interface, tranh luận tên

Một wrapper kiểm soát cache hit/miss và ghi metric, rồi delegate khi miss. Nhóm tranh luận nó là Proxy hay Decorator.

**Hướng phân tích:** Có thể mang hai vai trò. Quan trọng là **hợp đồng cache, cách đo hit/miss, freshness, lỗi và phạm vi side effect**. Nếu code khó test hoặc nhiều lý do thay đổi, xem xét tách trách nhiệm; không cần thắng cuộc tranh luận tên gọi.

### Bài M — Tối ưu hiệu năng bằng cách xóa wrapper

Một developer muốn xóa ba lớp forwarding vì cho rằng tăng latency, nhưng chưa có profile. Hai lớp đang thực hiện kiểm tra quyền và mapping lỗi.

**Hướng phân tích:** Không có căn cứ tối ưu hiệu năng. Đo workload thực, xét chi phí mạng/DB và giữ chính sách. Có thể bỏ đúng tầng pass-through không có ích để giảm nhận thức, nhưng không tuyên bố tăng tốc nếu chưa kiểm chứng.

### Bài N — Tầng chuyển tiếp có contract riêng ngoài repository

Một SDK công bố **NotificationClient.send()**; phần triển khai hiện gọi **NotificationSender.send()** y nguyên. Không có Find Usages trong source chính.

**Hướng phân tích:** Consumer ngoài có thể sử dụng SDK. Đây là boundary phiên bản có thể cần giữ. Tìm bằng chứng tài liệu/consumer và kế hoạch tương thích trước khi xóa, không dựa vào IDE references duy nhất.

## 26. Checklist code review

Trước khi đề xuất loại bỏ một lớp chuyển tiếp, hãy kiểm tra:

- **Hợp đồng:** lớp có public API/port hoặc ranh giới module nào được cam kết không?
- **Giá trị:** lớp đơn giản hóa nhiều subsystem, dịch giao thức, kiểm soát truy cập hay bổ sung hành vi nào?
- **Ngữ nghĩa:** cùng tham số/kết quả/lỗi thật không, hay có validation/mapping ẩn?
- **Side effect:** thứ tự gọi, số lần gửi, retry, metrics, audit và idempotency có được giữ?
- **Bảo mật:** có đường nào bypass Proxy hoặc phụ thuộc vào actor chưa xác thực không?
- **Đóng gói:** loại lớp có làm caller biết trực tiếp SDK, storage hoặc object internals không?
- **Phiên bản:** consumer ngoài, plugin hoặc SDK có dùng tên/constructor/chữ ký cũ không?
- **Vòng đời:** scope, lazy loading, cache, DI và cleanup có đổi khi bỏ wrapper không?
- **Chủ sở hữu:** mỗi lớp có một lý do thay đổi rõ, hay cùng một chính sách đang trùng lặp?
- **Test:** test riêng của Adapter/Proxy/Decorator/Facade có chứng minh trách nhiệm khác biệt không?
- **Lợi ích:** sau khi bỏ Middle Man, code có ít điểm sửa và dễ hiểu hơn mà vẫn đúng hợp đồng không?

Một mô tả pull request có căn cứ:

> **Dấu hiệu:** SenderManager chỉ chuyển NotificationSender.send sang cùng một phương thức; không có mapping, validation, policy, lifecycle hay consumer ngoài được xác nhận.  
> **Giá trị cần giữ:** LegacySmsAdapter dịch contract provider; AuthorizedSenderProxy kiểm tra quyền; MeasuredSenderDecorator đo kết quả; WelcomeNotificationFacade điều phối contact/template.  
> **Phương án:** bỏ SenderManager khỏi composition root và inject NotificationSender đã được bọc đúng thứ tự; không thay API nội bộ của các pattern còn giá trị.  
> **Kiểm chứng:** test request/receipt/lỗi trước–sau, denied request không gọi provider, metric success/failure, consent được kiểm tra trước send.  
> **Tương thích:** đã xác minh không có caller ngoài cần SenderManager; nếu có, giữ wrapper/deprecation theo kế hoạch.  
> **Tiêu chí:** giảm một tầng không có trách nhiệm, không lộ SDK, không mất policy và không tăng coupling.

## Kết luận

**Middle Man** là dấu hiệu một lớp **chuyển tiếp mà không tạo giá trị tương xứng** với chi phí hiểu và bảo trì. Nhưng **delegation** cũng chính là kỹ thuật có thể thực thi những pattern quan trọng: **Facade** đơn giản hóa nhiều subsystem, **Adapter** chuyển đổi hợp đồng, **Proxy** kiểm soát truy cập hoặc vòng đời, và **Decorator** bổ sung hành vi mà vẫn giữ giao diện.

Phân biệt chúng bằng **trách nhiệm thực sự, hợp đồng quan sát được, thay đổi được cách ly và điều xảy ra khi bỏ tầng trung gian**, không bằng tên lớp, số method hay số dòng. Một lớp một dòng có thể giữ ranh giới phiên bản hoặc bảo mật thiết yếu; một class mang tên pattern vẫn có thể chỉ là Middle Man nếu không có consumer hoặc nghĩa vụ có ích.

**Hãy loại bỏ đúng tầng chuyển tiếp không cần thiết, giữ những ranh giới có bằng chứng, kiểm thử cả đường thành công lẫn thất bại và bảo đảm sau refactoring hệ thống ít coupling hơn mà không làm mất hành vi, quyền truy cập hay tương thích.**
