# So sánh phạm vi thay đổi, độ rõ ràng và chi phí trước sau

Một refactor nhằm giảm coupling chỉ có giá trị khi nó làm cho thay đổi thực tế dễ thực hiện và an toàn hơn. Số interface tăng lên, số dòng code giảm xuống hoặc sơ đồ có nhiều module nhỏ hơn chưa đủ để chứng minh thiết kế tốt hơn. Cần so sánh cùng một yêu cầu thay đổi trên thiết kế trước và sau refactor, rồi ghi lại phạm vi code bị ảnh hưởng, mức độ dễ hiểu của trách nhiệm và hợp đồng, cùng chi phí thực hiện và xác minh.

Bài thực hành này dùng một chức năng gửi xác nhận đơn hàng. Phiên bản ban đầu truy cập database và cấu trúc hồ sơ khách hàng trực tiếp, đọc cấu hình toàn cục và khởi tạo SMTP client ngay trong service. Sau đó, người học refactor bằng port, adapter, dependency injection và hợp đồng dữ liệu rõ ràng. Cùng hai yêu cầu thay đổi được áp dụng cho cả hai phiên bản: đổi nhà cung cấp email và thay đổi cấu trúc dữ liệu liên hệ giao hàng.

Mục tiêu là tạo bằng chứng trước/sau có thể review được. Kết quả cần thể hiện thay đổi nào được cô lập, trách nhiệm thuộc về ai, test nào xác minh hợp đồng và tổng chi phí có thực sự giảm hay không. Một thiết kế mới chỉ được xem là cải thiện khi nó giảm tác động dây chuyền mà vẫn giữ luồng nghiệp vụ dễ hiểu.

## 1. Mục tiêu và cách tổ chức bài thực hành

### 1.1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Vẽ dependency map của một chức năng trước và sau refactor.
- Xác định những file, module, consumer và contract bị ảnh hưởng bởi cùng một yêu cầu.
- Phân biệt thay đổi nghiệp vụ với thay đổi implementation/hạ tầng.
- Đánh giá độ rõ ràng của ownership, dependency direction và data flow.
- Ước lượng chi phí phân tích, sửa code, test, review, deploy và phối hợp.
- Dùng bằng chứng để quyết định refactor có đáng giữ hay cần điều chỉnh.

### 1.2. Thời lượng và cách làm

Không có yêu cầu phải hoàn thành trong một khoảng thời gian cố định. Có thể thực hiện cá nhân hoặc theo cặp; nếu làm theo cặp, một người đo phiên bản trước và người còn lại review cách đo.

Thực hiện theo ba lượt:

1. Ghi nhận baseline và thực hiện các thay đổi trên phiên bản ban đầu.
2. Refactor theo ranh giới cộng tác rõ, sau đó thực hiện lại đúng các thay đổi đó.
3. So sánh dữ liệu, giải thích khác biệt và đưa ra quyết định.

Không thay đổi yêu cầu giữa hai lượt. Nếu phát hiện một yêu cầu cần bổ sung, ghi nhận nó như một thay đổi riêng để phép so sánh không bị lệch.

### 1.3. Quy tắc đo

- Dùng cùng repository snapshot và cùng tiêu chí đếm cho hai phiên bản.
- Tính cả production code, test, cấu hình, manifest và tài liệu contract cần sửa.
- Phân biệt số file thay đổi với số module/owner bị ảnh hưởng.
- Ghi riêng thay đổi bắt buộc và thay đổi phát sinh do thiết kế hiện tại.
- Đo thời gian thực tế nếu có; nếu ước lượng, ghi rõ đó là estimate.
- Không dùng số dòng code làm đại diện duy nhất cho chi phí.
- Không tính việc viết lại toàn bộ module là thành công nếu yêu cầu ban đầu chỉ cần thay một adapter.

## 2. Bối cảnh hệ thống

Một ứng dụng thương mại điện tử gửi email xác nhận sau khi đơn hàng được xác nhận. Chức năng hiện tại có trách nhiệm lấy dữ liệu đơn hàng, lấy email khách hàng, tạo nội dung và gửi email.

Các yêu cầu nghiệp vụ:

- Chỉ gửi xác nhận cho đơn đã được xác nhận.
- Email phải có mã đơn, tổng tiền và thông tin người nhận.
- Nếu không tìm thấy đơn hoặc đơn chưa được xác nhận, không gửi email.
- Lỗi gửi email được trả về cho tầng xử lý để retry hoặc ghi nhận theo chính sách của ứng dụng.
- Thông tin liên hệ được lấy từ nguồn dữ liệu khách hàng.

Hai thay đổi cần đánh giá:

**Thay đổi A — Đổi nhà cung cấp email:** hệ thống chuyển từ SMTP nội bộ sang một provider email khác. Nội dung nghiệp vụ và thời điểm gửi không đổi.

**Thay đổi B — Đổi cấu trúc liên hệ giao hàng:** trước đây email nằm trong customer.profile.address.email; phiên bản mới lưu tại customer.contacts.shipping.email. Ý nghĩa nghiệp vụ vẫn là email nhận xác nhận giao hàng.

Đây là hai thay đổi có phạm vi khác nhau: A thay implementation ở ranh giới hạ tầng; B thay representation dữ liệu do Customer sở hữu.

## 3. Phiên bản trước refactor

### 3.1. Mã nguồn ban đầu

Giả sử service hiện tại được viết như sau:

~~~ts
type LegacyOrder = {
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  totalMinorUnits: number;
  customerId: string;
};

type LegacyCustomer = {
  id: string;
  profile: {
    displayName: string;
    address: {
      email: string;
      city: string;
    };
  };
};

declare const AppConfig: {
  smtpHost: string;
  smtpUser: string;
  smtpPassword: string;
};

declare const database: {
  findOrder(id: string): Promise<LegacyOrder | null>;
  findCustomer(id: string): Promise<LegacyCustomer | null>;
};

class SmtpClient {
  constructor(
    private readonly host: string,
    private readonly user: string,
    private readonly password: string,
  ) {}

  async send(input: {
    to: string;
    subject: string;
    body: string;
  }): Promise<void> {
    // Kết nối SMTP và gửi email.
  }
}

export class OrderConfirmationService {
  async send(orderId: string): Promise<void> {
    const order = await database.findOrder(orderId);

    if (!order || order.status !== "CONFIRMED") {
      return;
    }

    const customer = await database.findCustomer(order.customerId);

    if (!customer) {
      throw new Error("Customer not found");
    }

    const recipient = customer.profile.address.email;
    const body = [
      "Hello " + customer.profile.displayName,
      "Order: " + order.id,
      "Total: " + order.totalMinorUnits,
    ].join("\n");

    const smtp = new SmtpClient(
      AppConfig.smtpHost,
      AppConfig.smtpUser,
      AppConfig.smtpPassword,
    );

    await smtp.send({
      to: recipient,
      subject: "Order confirmation",
      body,
    });
  }
}
~~~

Đoạn mã là ví dụ rút gọn. Trong repository thực tế, database, SMTP client và cấu hình có thể nằm ở các file khác nhau. Khi đo, hãy ghi đúng các file thật sự bị ảnh hưởng.

### 3.2. Những phụ thuộc đang bị trộn

OrderConfirmationService biết trực tiếp:

- Cách truy vấn database.
- Cấu trúc dữ liệu Customer.
- Quy tắc kiểm tra trạng thái Order.
- Cách tạo nội dung email.
- Cấu hình SMTP.
- Class cụ thể dùng để gửi email.

Một thay đổi ở một trong các chi tiết này có thể khiến service phải sửa. Test của service cũng có thể phải mock database toàn cục, cấu hình và SMTP client hoặc cần dựng nhiều chi tiết hạ tầng.

### 3.3. Dependency map trước refactor

~~~mermaid
flowchart TD
    CALLER[Application Caller] --> SERVICE[OrderConfirmationService]
    SERVICE --> DB[(Global Database)]
    SERVICE --> CUSTOMER[Customer Profile Shape]
    SERVICE --> CONFIG[Global AppConfig]
    SERVICE --> SMTP[SmtpClient]
    SMTP --> SERVER[SMTP Server]
~~~

Trong sơ đồ này, service vừa thực hiện use case vừa biết chi tiết hạ tầng. Customer data representation và SMTP implementation đều lọt vào logic điều phối.

### 3.4. Ghi nhận baseline

Trước khi sửa code, hãy điền:

| Hạng mục | Baseline cần ghi |
|---|---|
| Production files | Các file production mà service trực tiếp sửa hoặc phụ thuộc |
| Test files | Unit, integration và fixture liên quan |
| Modules/owners | Các module hoặc team cần phối hợp |
| Concrete dependencies | Database API, SMTP client, global config, customer model |
| Data access path | Đường dẫn field mà caller đang biết |
| Contract | API hoặc schema nào được consumer sử dụng |
| Deployment units | Các service/package cần build hoặc deploy |
| Test evidence | Test nào thực sự chạy adapter/database/provider |
| Analysis time | Thời gian tìm hiểu phạm vi |
| Implementation time | Thời gian sửa code và cấu hình |
| Verification time | Thời gian viết/chạy test và xử lý lỗi |
| Coordination time | Thời gian chờ review, consumer hoặc release |

Không tự điền số liệu nếu chưa khảo sát repository. Bảng này là baseline của bài thực hành.

## 4. Hai thay đổi cần áp dụng trên phiên bản ban đầu

### 4.1. Thay đổi A: thay SMTP bằng provider khác

Thực hiện thay đổi theo yêu cầu: email phải được gửi qua provider mới, nội dung và điều kiện gửi giữ nguyên.

Ghi lại:

- Những file production cần sửa.
- Những file test cần sửa hoặc thêm.
- Có phải sửa OrderConfirmationService không?
- Có phải thay global config hoặc manifest không?
- Có cần thay test fixture hoặc mock không?
- Có phải thay đổi module khác hoặc consumer nào không?
- Có cần phối hợp release với service khác không?

Đừng chỉ ghi file được sửa trực tiếp. Ghi cả module phải review hoặc deploy vì contract/implementation thay đổi.

### 4.2. Thay đổi B: thay cấu trúc địa chỉ liên hệ

Thay customer.profile.address.email bằng customer.contacts.shipping.email.

Ghi lại:

- Mọi caller nào đang đọc cấu trúc cũ?
- Có bao nhiêu test fixture chứa object graph cũ?
- Có mapper hoặc API nào phải đổi?
- Service gửi email có phải biết Customer model mới không?
- Có consumer nào khác đang phụ thuộc vào cùng representation không?

Nếu một thay đổi schema nội bộ buộc nhiều module sửa, ghi rõ đó là coupling vào representation hay một contract công khai có chủ đích.

### 4.3. Giữ nguyên điều kiện so sánh

Không bổ sung chức năng mới như template engine, queue, retry framework hoặc event bus trong lượt đầu nếu yêu cầu ban đầu không cần. Nếu phải thêm vì repository thực tế có ràng buộc, ghi rõ lý do và áp dụng cùng tiêu chí khi so sánh.

## 5. Phiên bản sau refactor

Mục tiêu refactor là để use case phụ thuộc vào hợp đồng theo nhu cầu, còn adapter giữ chi tiết database và provider. Customer data được chuyển thành một snapshot có ý nghĩa thay vì để caller truy cập object graph.

### 5.1. Xác định port theo capability

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type OrderConfirmationDetails = Readonly<{
  orderId: string;
  customerId: string;
  totalMinorUnits: number;
  status: OrderStatus;
}>;

type ShippingContact = Readonly<{
  recipientName: string;
  email: string;
}>;

type NotificationMessage = Readonly<{
  messageId: string;
  recipient: string;
  subject: string;
  body: string;
}>;

interface OrderConfirmationReader {
  findById(orderId: string): Promise<OrderConfirmationDetails | null>;
}

interface ShippingContactReader {
  findShippingContact(customerId: string): Promise<ShippingContact | null>;
}

interface NotificationSender {
  send(message: NotificationMessage): Promise<void>;
}
~~~

Các port diễn đạt nhu cầu của use case:

- OrderConfirmationReader cung cấp snapshot đơn hàng; use case tự kiểm tra trạng thái theo hợp đồng.
- ShippingContactReader cung cấp thông tin liên hệ giao hàng.
- NotificationSender gửi một thông điệp theo hợp đồng nội bộ.

Không đưa SMTP, tên provider hoặc database entity vào các interface này.

### 5.2. Tách nội dung thuần khỏi I/O

~~~ts
function createOrderConfirmationMessage(
  order: OrderConfirmationDetails,
  contact: ShippingContact,
): NotificationMessage {
  return {
    messageId: "order-confirmation-" + order.orderId,
    recipient: contact.email,
    subject: "Order confirmation",
    body: [
      "Hello " + contact.recipientName,
      "Order: " + order.orderId,
      "Total: " + order.totalMinorUnits,
    ].join("\n"),
  };
}
~~~

Hàm này là logic thuần: cùng input sẽ tạo cùng nội dung. Có thể kiểm thử trực tiếp mà không cần mock.

Trong hệ thống thật, messageId cần có chính sách duy nhất và idempotency phù hợp. Ví dụ cố định theo order chỉ phù hợp nếu mỗi đơn chỉ có một thông điệp xác nhận trong vòng đời đã định nghĩa.

### 5.3. Use case chỉ điều phối hợp đồng

~~~ts
type SendConfirmationResult =
  | { kind: "SENT" }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ORDER_NOT_CONFIRMED" }
  | { kind: "SHIPPING_CONTACT_NOT_FOUND" };

export class SendOrderConfirmation {
  constructor(
    private readonly orders: OrderConfirmationReader,
    private readonly contacts: ShippingContactReader,
    private readonly notifications: NotificationSender,
  ) {}

  async execute(orderId: string): Promise<SendConfirmationResult> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    if (order.status !== "CONFIRMED") {
      return { kind: "ORDER_NOT_CONFIRMED" };
    }

    const contact = await this.contacts.findShippingContact(
      order.customerId,
    );

    if (!contact) {
      return { kind: "SHIPPING_CONTACT_NOT_FOUND" };
    }

    const message = createOrderConfirmationMessage(order, contact);
    await this.notifications.send(message);

    return { kind: "SENT" };
  }
}
~~~

Use case không biết database schema, Customer object graph hoặc provider email cụ thể. Nó vẫn điều phối các bước bắt buộc và xác định kết quả nghiệp vụ.

### 5.4. Adapter sở hữu chi tiết tích hợp

Ví dụ adapter SMTP:

~~~ts
class SmtpNotificationAdapter implements NotificationSender {
  constructor(private readonly client: SmtpClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.client.send({
      to: message.recipient,
      subject: message.subject,
      body: message.body,
    });
  }
}
~~~

Adapter cho provider mới cũng triển khai NotificationSender:

~~~ts
class ProviderNotificationAdapter implements NotificationSender {
  constructor(private readonly client: ProviderEmailClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.client.sendEmail({
      recipient: message.recipient,
      title: message.subject,
      content: message.body,
      idempotencyKey: message.messageId,
    });
  }
}
~~~

ProviderEmailClient là contract mà SDK provider cung cấp, ví dụ:

~~~ts
interface ProviderEmailClient {
  sendEmail(input: {
    recipient: string;
    title: string;
    content: string;
    idempotencyKey: string;
  }): Promise<void>;
}
~~~

ProviderEmailClient là client cụ thể của SDK provider. Nó chỉ xuất hiện trong adapter và composition root.

### 5.5. Adapter sở hữu mapping dữ liệu Customer

~~~ts
type CustomerRecordV1 = {
  id: string;
  profile: {
    displayName: string;
    address: {
      email: string;
    };
  };
};

type CustomerRecordV2 = {
  id: string;
  contacts: {
    shipping: {
      name: string;
      email: string;
    };
  };
};

type CustomerRecord = CustomerRecordV1 | CustomerRecordV2;

interface CustomerRecordRepository {
  findById(customerId: string): Promise<CustomerRecord | null>;
}

function mapCustomerToShippingContact(
  customer: CustomerRecord,
): ShippingContact {
  if ("contacts" in customer) {
    return {
      recipientName: customer.contacts.shipping.name,
      email: customer.contacts.shipping.email,
    };
  }

  return {
    recipientName: customer.profile.displayName,
    email: customer.profile.address.email,
  };
}

class CustomerShippingContactAdapter implements ShippingContactReader {
  constructor(private readonly repository: CustomerRecordRepository) {}

  async findShippingContact(
    customerId: string,
  ): Promise<ShippingContact | null> {
    const customer = await this.repository.findById(customerId);

    if (!customer) {
      return null;
    }

    return mapCustomerToShippingContact(customer);
  }
}
~~~

Hàm mapCustomerToShippingContact chuyển đổi record theo schema đang được repository hỗ trợ. Use case chỉ nhận ShippingContact. Khi cấu trúc persistence thay đổi, mapping được sửa tại adapter.

Nếu repository có giai đoạn chuyển tiếp hỗ trợ cả V1 và V2, mapper cần xác định rõ precedence và cách xử lý dữ liệu thiếu. Không âm thầm trả email rỗng hoặc dùng email liên hệ không đúng mục đích.

### 5.6. Composition root chọn implementation

~~~ts
const notificationSender: NotificationSender =
  new ProviderNotificationAdapter(providerEmailClient);

const orderConfirmation = new SendOrderConfirmation(
  orderConfirmationReader,
  shippingContactReader,
  notificationSender,
);
~~~

Composition root là nơi biết implementation cụ thể. Thay provider chỉ cần lắp adapter khác, miễn là nó đáp ứng contract và được cấu hình đúng.

### 5.7. Dependency map sau refactor

~~~mermaid
flowchart TD
    CALLER[Application Caller] --> USECASE[SendOrderConfirmation]
    USECASE --> ORDERPORT[ConfirmedOrderReader]
    USECASE --> CONTACTPORT[ShippingContactReader]
    USECASE --> NOTIFYPORT[NotificationSender]
    USECASE --> FORMAT[Pure Message Builder]
    ORDERADAPTER[Order Repository Adapter] --> ORDERPORT
    CUSTOMERADAPTER[Customer Contact Adapter] --> CONTACTPORT
    SMTPADAPTER[SMTP Adapter] --> NOTIFYPORT
    PROVIDERADAPTER[Provider Adapter] --> NOTIFYPORT
    CUSTOMERADAPTER --> CUSTOMERDB[(Customer Storage)]
    SMTPADAPTER --> SMTP[SMTP Client]
    PROVIDERADAPTER --> SDK[Provider SDK]
~~~

Use case phụ thuộc vào abstraction; adapter triển khai abstraction. Các adapter không cần được nạp đồng thời. Composition root chọn một implementation.

## 6. Thực hiện lại hai thay đổi trên phiên bản sau refactor

### 6.1. Thay đổi A: thay nhà cung cấp email

Thực hiện thay đổi tương tự lượt baseline:

- Tạo hoặc cấu hình ProviderNotificationAdapter.
- Cấu hình composition root để chọn adapter mới.
- Viết adapter contract/integration test cho provider.
- Giữ nguyên SendOrderConfirmation.
- Giữ nguyên message builder và business result.
- Chạy lại use case test để xác nhận hành vi không đổi.

Ghi số file, module, contract và test thực sự bị ảnh hưởng. Nếu use case phải sửa chỉ vì SDK provider mới có kiểu dữ liệu khác, kiểm tra xem chi tiết provider đã lọt qua port hay chưa.

### 6.2. Thay đổi B: đổi schema liên hệ giao hàng

Thực hiện thay đổi từ profile.address.email sang contacts.shipping.email:

- Cập nhật Customer repository/adapter hoặc mapper.
- Cập nhật fixture/schema integration test liên quan.
- Giữ nguyên ShippingContact contract nếu semantics không đổi.
- Giữ nguyên SendOrderConfirmation.
- Chạy adapter mapping test và use case test.

Nếu contract ShippingContact vẫn đáp ứng nhu cầu, use case không cần biết schema lưu trữ mới.

### 6.3. Kiểm tra tính tương thích

Nếu có consumer khác đang dùng CustomerRecordV1, không được xóa schema cũ ngay khi một adapter đã chuyển sang V2. Cần migration hoặc compatibility window:

1. Bổ sung schema/field mới.
2. Hỗ trợ đọc hoặc ghi theo chính sách chuyển đổi.
3. Chuyển consumer từng nhóm.
4. Quan sát dữ liệu và usage.
5. Loại bỏ field cũ khi không còn consumer.

Bài thực hành đo phạm vi code thay đổi, nhưng cũng cần ghi nhận migration dữ liệu và rollout nếu hệ thống thực tế có chúng.

## 7. Bảng đo phạm vi thay đổi

### 7.1. Đếm các loại tác động riêng biệt

Với mỗi yêu cầu, ghi:

| Loại tác động | Cách đếm |
|---|---|
| Production files | Số file source/config production cần sửa |
| Test files | Số file test/fixture cần sửa hoặc thêm |
| Modules | Số module hoặc package cần thay đổi |
| Owners/teams | Số owner cần review hoặc phối hợp |
| Contracts | Số API/schema/port contract thay đổi |
| Consumers | Số consumer phải cập nhật |
| Deploy units | Số service/package cần deploy hoặc rollout |
| Data migrations | Số migration/backfill/compatibility step |

Không cộng tất cả thành một con số duy nhất nếu các đơn vị có ý nghĩa khác nhau. Sáu file trong cùng một adapter không tương đương sáu service độc lập.

### 7.2. Bảng ghi nhận cho hai thay đổi

| Đo lường | Trước A | Sau A | Trước B | Sau B |
|---|---:|---:|---:|---:|
| Production files |  |  |  |  |
| Test files |  |  |  |  |
| Modules |  |  |  |  |
| Owners/teams |  |  |  |  |
| Contracts |  |  |  |  |
| Consumers |  |  |  |  |
| Deploy units |  |  |  |  |
| Data migration steps |  |  |  |  |

Đánh dấu rõ file nào bắt buộc thay đổi và file nào chỉ thay đổi do test fixture hoặc cấu hình. Điều này giúp phân biệt phạm vi nghiệp vụ với chi phí do kiến trúc hiện tại.

## 8. Đánh giá độ rõ ràng trước và sau

Số file ít hơn chưa đủ chứng minh code dễ hiểu. Hãy dùng cùng một bộ câu hỏi để review cả hai phiên bản.

### 8.1. Ownership

- Có thể chỉ ra một nơi sở hữu trạng thái Order không?
- Có thể chỉ ra nơi sở hữu Customer contact data không?
- Có thể chỉ ra nơi sở hữu việc giao tiếp với email provider không?
- Ai chịu trách nhiệm khi provider thay đổi schema hoặc lỗi?
- Ai quyết định contract thay đổi?

### 8.2. Dependency direction

- Use case có phụ thuộc vào SDK/database cụ thể không?
- Adapter có triển khai port theo nhu cầu consumer không?
- Composition root có phải nơi chọn implementation không?
- Có dependency ngược từ domain/application vào infrastructure không?
- Có service locator hoặc global mutable state ẩn dependency không?

### 8.3. Data flow và error semantics

- Dữ liệu đi từ source đến message qua những bước nào?
- Mapping schema nằm ở đâu?
- Dữ liệu thiếu được xử lý rõ ràng không?
- Lỗi provider được phân loại ở boundary nào?
- Retry/idempotency được sở hữu ở đâu?
- Có thể xác định điều kiện nào làm use case không gửi email không?

### 8.4. Chấm độ rõ ràng theo thang 1–5

| Điểm | Mô tả |
|---:|---|
| 1 | Không rõ owner; phải đọc nhiều implementation và global state để hiểu luồng |
| 2 | Có thể lần theo luồng nhưng trách nhiệm hoặc dependency direction còn mơ hồ |
| 3 | Owner và luồng chính nhận diện được; một số chi tiết vẫn rò rỉ qua boundary |
| 4 | Contract và owner rõ; implementation được cô lập; lỗi và data flow dễ lần theo |
| 5 | Consumer chỉ biết đúng capability cần thiết; thay implementation không làm lộ chi tiết; test và tài liệu boundary nhất quán |

Chấm riêng từng chiều: ownership, dependency direction, data flow và error semantics. Ghi ví dụ làm bằng chứng cho điểm số. Không chấm 5 chỉ vì có nhiều interface.

## 9. Tính chi phí trước và sau

### 9.1. Chi phí không chỉ là thời gian sửa code

Tổng chi phí của một thay đổi có thể gồm:

\[
C_{total} =
C_{analysis} +
C_{implementation} +
C_{tests} +
C_{review} +
C_{coordination} +
C_{deployment} +
C_{rework}
\]

Trong đó:

- Analysis: tìm owner, dependency path và consumer.
- Implementation: sửa source, config và migration.
- Tests: viết/chạy unit, contract, integration và regression test.
- Review: thời gian đọc và xác nhận thay đổi.
- Coordination: trao đổi giữa owner/team và chờ release.
- Deployment: rollout, compatibility, monitoring và rollback readiness.
- Rework: sửa lỗi phát sinh do giả định sai hoặc test không đủ.

Nếu không có số liệu giờ thực tế, dùng estimate theo cùng một cách cho cả hai phiên bản và đánh dấu rõ mức tin cậy.

### 9.2. Bảng ghi chi phí

| Hạng mục | Trước A | Sau A | Trước B | Sau B |
|---|---:|---:|---:|---:|
| Analysis |  |  |  |  |
| Implementation |  |  |  |  |
| Test writing/running |  |  |  |  |
| Review |  |  |  |  |
| Coordination/waiting |  |  |  |  |
| Deployment/rollout |  |  |  |  |
| Rework |  |  |  |  |
| **Tổng** |  |  |  |  |

Dùng một đơn vị thống nhất, chẳng hạn giờ công. Không cộng thời gian chờ lịch với thời gian làm việc nếu chưa định nghĩa cách tính; có thể báo riêng elapsed time và person-hours.

### 9.3. Chi phí đầu tư refactor

Refactor có chi phí ban đầu. Ghi riêng:

- Thời gian phân tích và thiết kế port.
- Thời gian viết adapter và mapper.
- Thời gian chuyển consumer.
- Thời gian thêm contract/integration test.
- Chi phí compatibility hoặc migration.
- Chi phí bảo trì abstraction mới.

Không kết luận refactor thất bại chỉ vì lần thay đổi đầu tiên tốn nhiều thời gian hơn. Cần xem lợi ích qua các lần thay đổi sau và rủi ro được giảm.

### 9.4. Ước lượng break-even

Nếu cùng loại thay đổi lặp lại, có thể ước lượng số lần thay đổi cần thiết để bù chi phí refactor:

\[
N_{break-even} =
\frac{C_{refactor}}
{C_{before\ per\ change} - C_{after\ per\ change}}
\]

Chỉ dùng công thức khi chi phí mỗi lần thay đổi trước lớn hơn sau và các lần thay đổi có mức độ tương đương. Nếu mẫu số bằng hoặc nhỏ hơn 0, refactor chưa có break-even theo giả định hiện tại.

Đây là mô hình ước lượng, không tính đầy đủ giá trị giảm rủi ro, khả năng rollback hoặc lợi ích về tốc độ phát triển trong tương lai.

## 10. Ví dụ kết quả đo minh họa

Bảng sau chỉ là ví dụ để hiểu cách tổng hợp, không phải kết quả bắt buộc. Một repository thực tế có thể có con số khác.

Giả sử thay đổi A được ghi nhận như sau:

| Chỉ số | Trước refactor | Sau refactor |
|---|---:|---:|
| Production files | 4 | 2 |
| Test files | 3 | 2 |
| Modules | 3 | 1 |
| Owners/teams | 2 | 1 |
| Contracts thay đổi | 1 implementation detail lan ra caller | 1 adapter contract được giữ ổn định |
| Deploy units | 2 | 1 |
| Person-hours | 9.0 | 4.5 |
| Clarity score trung bình | 2.3/5 | 4.2/5 |

Giả sử thay đổi B:

| Chỉ số | Trước refactor | Sau refactor |
|---|---:|---:|
| Production files | 5 | 2 |
| Test/fixture files | 4 | 2 |
| Modules | 3 | 1 |
| Owners/teams | 2 | 1 |
| Consumer phụ thuộc vào Customer object graph | 3 | 0 qua boundary này |
| Data migration steps | 1 | 1 |
| Person-hours | 11.0 | 5.5 |
| Clarity score trung bình | 2.0/5 | 4.0/5 |

Kết quả minh họa cho thấy refactor giảm số module và owner phải phối hợp, nhưng không loại bỏ chi phí migration dữ liệu. Nếu adapter mới cần thêm contract test hoặc compatibility rollout, test/deploy cost có thể tăng ở lần đầu. Hãy giải thích trade-off thay vì chỉ chọn cột có số thấp hơn.

## 11. Kiểm tra chất lượng bằng test evidence

### 11.1. Unit test của use case

Dùng fake/stub cho các port để kiểm tra:

- Không gửi nếu không tìm thấy đơn.
- Không gửi nếu đơn chưa được xác nhận.
- Không gửi nếu thiếu shipping contact.
- Tạo message đúng recipient, subject và body.
- Trả kết quả SENT khi sender thành công.
- Lỗi sender được truyền hoặc ánh xạ theo hợp đồng.

Unit test chứng minh use case điều phối đúng các hợp đồng mà nó nhận.

### 11.2. Adapter contract/integration test

Với provider email, kiểm tra:

- Adapter ánh xạ NotificationMessage sang request provider.
- Credential/config được truyền đúng.
- Response được xử lý đúng.
- Lỗi rate limit, unauthorized và provider unavailable được ánh xạ rõ.
- Idempotency key được truyền nếu provider hỗ trợ và hệ thống yêu cầu.

Với Customer adapter, kiểm tra:

- Schema record mới được ánh xạ sang ShippingContact.
- Field thiếu được xử lý theo policy.
- Không trả nhầm email billing hoặc contact khác.
- Thay đổi schema không làm lộ record persistence ra use case.

### 11.3. Contract test giữa các module

Nếu NotificationSender là port nội bộ, test adapter theo port. Nếu đây là API/message contract giữa hai service, cần kiểm tra consumer và provider theo contract được công bố.

Không coi một mock của NotificationSender là bằng chứng provider thật tuân thủ contract. Giữ rõ phạm vi mỗi test.

### 11.4. Kiểm thử hồi quy

Sau refactor, chạy lại cùng các scenario nghiệp vụ và so sánh observable behavior:

| Scenario | Kết quả mong đợi |
|---|---|
| Đơn CONFIRMED, contact hợp lệ, provider thành công | Gửi đúng một thông điệp |
| Không tìm thấy đơn | Không gửi |
| Đơn PENDING | Không gửi |
| Không tìm thấy shipping contact | Không gửi, trả kết quả rõ |
| Provider từ chối hoặc timeout | Lỗi được truyền/ánh xạ theo policy |
| Đổi provider adapter | Use case behavior không đổi |
| Đổi Customer storage shape | ShippingContact contract không đổi |

Nếu retry có thể gửi lại thông điệp, cần test idempotency và duplicate behavior theo hợp đồng thực tế.

## 12. Phân tích kết quả và đưa ra quyết định

### 12.1. Khi nào có thể kết luận coupling đã giảm?

Có bằng chứng tốt khi:

- Thay provider chỉ tác động adapter và composition/configuration.
- Thay Customer representation chỉ tác động owner/mapper.
- Use case không phải sửa cho hai thay đổi implementation.
- Contract giữ nguyên semantics.
- Consumer không truy cập schema nội bộ.
- Test boundary xác minh implementation thật.
- Số owner/module cần phối hợp giảm hoặc có lý do rõ cho phần phối hợp còn lại.
- Chi phí thay đổi lặp lại giảm mà độ tin cậy không giảm.

### 12.2. Khi nào refactor chưa đạt mục tiêu?

Cần xem lại nếu:

- Use case vẫn import SDK hoặc database entity.
- Adapter chỉ chuyển tiếp toàn bộ API vendor qua port.
- Có một service locator lớn che giấu dependency.
- Nhiều interface được tạo nhưng không có ownership rõ.
- Test chỉ mock tất cả port và không có adapter test.
- Việc đổi schema vẫn buộc consumer sửa field access.
- Tổng chi phí tăng do abstraction và mapping không mang lại lợi ích tương xứng.
- Người đọc cần theo dõi quá nhiều lớp để hiểu một luồng đơn giản.

### 12.3. Cân nhắc chi phí và lợi ích dài hạn

Một refactor có thể làm tăng một số chỉ số:

- Số file vì adapter và contract được tách.
- Số test vì mỗi boundary có test riêng.
- Số dòng code do mapping tường minh.
- Chi phí review ban đầu do cần hiểu kiến trúc mới.

Đó không tự động là thất bại. Đánh giá xem các chi phí này có đổi lại khả năng thay implementation, test độc lập, giảm phối hợp và giảm lỗi tích hợp hay không.

Ngược lại, giảm số file hoặc số dòng nhưng chuyển mọi thứ vào một facade lớn có thể làm coupling khó nhìn hơn.

## 13. Phiếu thực hành cần nộp

Hoàn thành các bảng sau cho repository hoặc ví dụ đã được giao.

### 13.1. Bản đồ trước và sau

| Nội dung | Trước refactor | Sau refactor |
|---|---|---|
| Thành phần điều phối |  |  |
| Owner dữ liệu Order |  |  |
| Owner dữ liệu Contact |  |  |
| Owner gửi notification |  |  |
| Dependency cụ thể |  |  |
| Contract/port |  |  |
| Composition root |  |  |
| Test boundary |  |  |

### 13.2. Kết quả hai thay đổi

| Chỉ số | Trước A | Sau A | Trước B | Sau B |
|---|---:|---:|---:|---:|
| Production files |  |  |  |  |
| Test files |  |  |  |  |
| Modules |  |  |  |  |
| Owners/teams |  |  |  |  |
| Consumers |  |  |  |  |
| Contracts |  |  |  |  |
| Deploy units |  |  |  |  |
| Person-hours |  |  |  |  |
| Clarity score |  |  |  |  |

### 13.3. Giải thích quyết định

Viết câu trả lời cho từng câu hỏi:

1. Thay đổi nào có phạm vi giảm rõ nhất? Bằng chứng là gì?
2. Có thay đổi nào vẫn cần phối hợp nhiều module? Vì sao?
3. Contract nào giữ nguyên và contract nào thực sự phải thay đổi?
4. Owner nào hiện kiểm soát dữ liệu hoặc implementation?
5. Test nào trước đây chỉ dựa vào mock, nay đã có contract/integration evidence?
6. Refactor tạo thêm chi phí nào ở lần đầu?
7. Nếu có năm thay đổi tương tự trong tương lai, lợi ích nào có thể tích lũy?
8. Có abstraction nào nên bỏ vì không giảm coupling hoặc không làm rõ trách nhiệm?

### 13.4. Đính kèm bằng chứng

Bài nộp cần có:

- Dependency map trước và sau.
- Danh sách file/module thay đổi cho A và B.
- Bảng giờ công hoặc estimate kèm giả định.
- Clarity score kèm nhận xét cụ thể.
- Test run hoặc test evidence.
- Một đoạn kết luận có trade-off và đề xuất tiếp theo.

Không chỉ nộp sơ đồ đẹp hoặc nhận xét “sau tốt hơn”. Mỗi kết luận cần chỉ ra bằng chứng có thể kiểm tra.

## 14. Rubric tự đánh giá

| Tiêu chí | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Xác định baseline và dependency map | 15 | Sơ đồ đúng hướng và có owner |
| Áp dụng cùng thay đổi trước/sau | 15 | Hai scenario có phạm vi tương đương |
| Đo change scope nhất quán | 15 | Có file, module, owner, contract và deploy unit |
| Đánh giá clarity | 15 | Có rubric và ví dụ cụ thể |
| Tính cost đầy đủ | 15 | Có analysis, implementation, tests, coordination và deploy |
| Test evidence | 15 | Có unit và boundary contract/integration test phù hợp |
| Phân tích trade-off | 10 | Không chỉ tối ưu số lượng; nêu chi phí đầu tư và lợi ích |
| **Tổng** | **100** |  |

Một bài thực hành tốt có thể kết luận refactor chỉ cải thiện một phần. Điều quan trọng là số liệu trung thực, tiêu chí nhất quán và đề xuất dựa trên bằng chứng.

## 15. Những sai lầm khi so sánh trước và sau

### 15.1. So sánh hai yêu cầu thay đổi khác nhau

Nếu trước refactor đo thay provider, sau refactor lại đo thay cả provider và business rule, kết quả không thể so sánh. Giữ cùng yêu cầu, dữ liệu và tiêu chí.

### 15.2. Chỉ đếm file

Một file facade lớn có thể che giấu nhiều dependency. Một thay đổi một file cũng có thể buộc deploy nhiều service. Ghi cả module, owner, contract, consumer và deploy unit.

### 15.3. Bỏ qua test và rollout

Thay đổi source ít nhưng không có contract test hoặc phải deploy đồng thời có thể có chi phí rủi ro cao. Tính test, migration, compatibility và rollback.

### 15.4. Dùng estimate thiên lệch

Không ước lượng phiên bản trước theo chi phí thực tế rồi ước lượng phiên bản sau theo kịch bản lý tưởng. Dùng cùng người đo, cùng cách tính và ghi rõ độ không chắc chắn.

### 15.5. Coi mọi abstraction mới là cải thiện

Interface, adapter và mapper có chi phí. Nếu chỉ thêm lớp trung gian nhưng consumer vẫn phụ thuộc vào implementation hoặc không có khả năng thay thế thực, refactor chưa đạt mục tiêu.

### 15.6. Bỏ qua hành vi đã thay đổi

Một refactor có thể làm code rõ hơn nhưng vô tình thay đổi điều kiện gửi, nội dung email hoặc error handling. Phải kiểm tra observable behavior trước khi kết luận.

### 15.7. Tối ưu một chỉ số làm xấu chỉ số khác

Giảm số module thay đổi nhưng tăng thời gian điều phối hoặc làm test khó hiểu không nhất thiết là cải thiện. Hãy xem toàn bộ trade-off.

## 16. Checklist kết thúc

- [ ] Hai phiên bản được đánh giá trên cùng repository scope và cùng yêu cầu?
- [ ] Baseline có dependency map và owner?
- [ ] Đã thực hiện lại cả thay đổi A và B trên phiên bản sau refactor?
- [ ] Đã đếm production/test files, modules, owners, contracts và deploy units?
- [ ] Đã tách person-hours khỏi elapsed time?
- [ ] Đã đánh giá ownership, dependency direction, data flow và error semantics?
- [ ] Đã kiểm tra adapter thật thay vì chỉ mock port?
- [ ] Đã chạy regression test để xác nhận hành vi không đổi?
- [ ] Đã ghi chi phí đầu tư refactor?
- [ ] Đã phân tích break-even hoặc lợi ích qua các thay đổi tương lai?
- [ ] Đã nêu các trường hợp refactor không giúp ích hoặc tạo thêm phức tạp?
- [ ] Kết luận có bằng chứng và trade-off cụ thể?

**Kết luận:** So sánh trước và sau refactor phải dùng cùng một yêu cầu thay đổi và cùng tiêu chí đo. Phạm vi thay đổi cho biết bao nhiêu file, module, owner, contract và deploy unit bị ảnh hưởng; độ rõ ràng cho biết trách nhiệm, hướng phụ thuộc và data flow có dễ hiểu không; chi phí bao gồm phân tích, triển khai, test, review, phối hợp và rollout. Một thiết kế liên kết lỏng tốt giúp thay implementation tại đúng adapter hoặc owner, giữ hợp đồng ổn định và giảm phối hợp bắt buộc. Hãy kết luận từ bằng chứng và trade-off, không chỉ từ số dòng code hay số interface mới.

