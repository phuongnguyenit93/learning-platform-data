# Tách giao diện hoặc điều chỉnh ranh giới trách nhiệm khi phù hợp

Một lớp `NotificationChannel` hứa rằng mọi kênh đều có thể **gửi ngay**, **hẹn giờ gửi**, **hủy lịch** và **xem trước nội dung**. Kênh email được nhà cung cấp hỗ trợ hẹn giờ, nhưng hộp thư trong ứng dụng (*in-app inbox*) chỉ hỗ trợ gửi ngay. Để kế thừa cho được lớp cha, `InAppChannel` cài đặt `schedule()` và `cancelScheduled()` bằng cách ném lỗi `"Not supported"`. Một use case nhận `NotificationChannel` rồi gọi `schedule()`, đúng chữ ký TypeScript nhưng thất bại chỉ vì nhận kênh in-app.

Đây là dấu hiệu của **Inappropriate Inheritance** (*kế thừa không phù hợp*): mối quan hệ `extends` hoặc hợp đồng kiểu chung buộc đối tượng con mang theo **khả năng, tiền điều kiện hoặc trách nhiệm mà nó không thực sự đáp ứng**. Vấn đề không chỉ là “lớp cha quá to”: đôi khi chức năng đặt sai tầng. Việc lập lịch gửi thông báo có thể thuộc **hệ thống job**, không phải thuộc từng adapter giao hàng; việc xem trước thuộc **tầng soạn nội dung**, không phải transport.

Bài **“Tách giao diện hoặc điều chỉnh ranh giới trách nhiệm khi phù hợp”** thuộc chương **Kế thừa không phù hợp** trong mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun rèn cách nhận diện code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* bằng ngữ cảnh, test và dấu hiệu bảo trì, rồi chọn refactoring phù hợp thay vì sửa máy móc.

**Mục tiêu học tập:** phát hiện hợp đồng kế thừa bị phình to, dùng nguyên tắc thay thế và phân tách giao diện để tìm ranh giới đúng, phân biệt **tách interface** với **chuyển trách nhiệm sang tầng khác**, thiết kế composition theo capability thực có, kiểm thử tính thay thế và lập kế hoạch chuyển API mà không âm thầm đổi hành vi.

## 1. Dấu hiệu của một quan hệ kế thừa bị ép

Hãy nghi vấn một hệ phân cấp khi xuất hiện:

1. **Phương thức không được hỗ trợ:** lớp con cài đặt bằng `throw new Error("Not supported")`, trả giá trị giả hoặc cố tình bỏ qua thao tác.
2. **Điều kiện đặc biệt theo subtype:** caller phải kiểm tra `instanceof`, `kind` hoặc `supportsX` trước khi gọi method đã được lớp cha hứa hẹn.
3. **Thừa hưởng dữ liệu/hành vi không dùng:** lớp con nhận field, lifecycle, dependency hoặc method chỉ dành cho loại khác.
4. **Override làm yếu hoặc đổi nghĩa hợp đồng:** cùng tên `save` nhưng một lớp con lại chỉ log, trì hoãn không có cam kết, hoặc có tiền điều kiện mạnh hơn.
5. **Thay đổi nhỏ ở một khả năng kéo theo sửa các lớp con không liên quan:** thêm method lên base khiến mọi subclass phải thêm stub.
6. **Lớp cha trộn nhiều lý do thay đổi:** transport, scheduling, rendering, audit và lưu trữ cùng được định nghĩa trên một kiểu.

**Không phải mọi ngoại lệ đều vi phạm nguyên tắc thay thế.** Một lời gọi gửi email thất bại vì mạng là lỗi vận hành được hợp đồng gửi cho phép. Lỗi `"Scheduling unsupported"` đối với một đối tượng vốn được công bố là `NotificationChannel` **có thể** vi phạm tính thay thế nếu base contract hứa mọi channel đều lập lịch được.

Một subclass nhỏ, chỉ kế thừa vài method, cũng chưa chắc sai. Hãy nhìn **hợp đồng quan sát được và các caller**, không kết luận từ số method thừa.

## 2. Ba nguyên tắc bổ trợ: LSP, ISP và trách nhiệm

### 2.1. Liskov Substitution Principle (LSP)

Nếu `S` được công bố là subtype của `T`, code đang dùng `T` phải có thể nhận `S` mà vẫn giữ **những điều T đã cam kết**: tiền điều kiện, hậu điều kiện, invariant, lỗi và tác dụng phụ liên quan.

```ts
abstract class Channel {
  abstract schedule(message: string, atIso: string): Promise<string>;
}

async function scheduleReminder(channel: Channel): Promise<string> {
  return channel.schedule("Remember to review", "2027-01-10T09:00:00Z");
}
```

Nếu `Channel` hứa rằng mọi triển khai đều có khả năng tạo lịch, nhưng một subtype chỉ ném `Unsupported`, việc thay subtype có thể làm lỗi một caller vốn hợp lệ. Giải pháp không nhất thiết là bắt subtype “giả vờ” lập lịch; có thể **sửa hợp đồng kiểu chung**.

### 2.2. Interface Segregation Principle (ISP)

Caller không nên bị buộc phụ thuộc vào **những thao tác nó không cần**. Thay vì một contract `send + schedule + cancel + preview`, có thể tách các capability có ý nghĩa: **gửi ngay**, **lập lịch**, **hủy lịch còn chờ**, **xem trước**.

Nhưng ISP **không có nghĩa mỗi method phải có một interface**. Hai thao tác cùng một bất biến và cùng nhóm consumer có thể thuộc một capability thống nhất. Chia quá nhỏ dễ dẫn đến nhiều interface vô nghĩa và làm rối DI.

### 2.3. Single Responsibility và ownership

Tách interface chưa đủ nếu trách nhiệm **vẫn đặt sai tầng**. Ví dụ, tạo job hẹn giờ là vấn đề về lưu job, thời điểm thực thi, hủy, retry và độ bền; nó không tự nhiên là một phương thức của mỗi provider giao thông báo.

| Câu hỏi | LSP | ISP | Ranh giới trách nhiệm |
| --- | --- | --- | --- |
| “Lớp con có thể thay lớp cha mà không phá contract không?” | Trọng tâm | Liên quan | Liên quan |
| “Caller có phải thấy method nó không dùng không?” | Có thể | **Trọng tâm** | Có thể |
| “Khả năng này vốn thuộc entity/adapter/service nào?” | Không quyết định một mình | Không quyết định một mình | **Trọng tâm** |
| “Có nên dùng composition thay `extends` không?” | Có thể | Có thể | Quyết định theo ownership và lifecycle |

**Bài học chính:** tách interface giải quyết **hợp đồng khả năng**; điều chỉnh ranh giới giải quyết **ai phải thực hiện khả năng ấy**. Không đồng nhất hai bước.

## 3. Đặc tả ca xuyên suốt: gửi thông báo và hẹn lịch

Ta giả định một ứng dụng có hai kênh:

- **Email:** nhà cung cấp hỗ trợ gửi ngay, hẹn giờ email riêng và hủy lịch email chưa gửi.
- **In-app inbox:** hệ thống lưu thông báo vào hộp thư ứng dụng, **không có API hẹn giờ/hủy lịch ở adapter inbox**.
- **Message:** có `recipientId`, `subject`, `body`; được validate ở boundary. Email adapter tra cứu địa chỉ từ `RecipientDirectory`.
- **Receipt:** gửi thành công trả `deliveryId` và `channel`; việc nhận receipt không có nghĩa người dùng đã đọc email.
- **Scheduling:** nếu sản phẩm muốn hẹn giờ **cho cả hai kênh**, cần lưu job và worker chạy đến thời hạn. Đây là yêu cầu mới cần thiết kế riêng với khả năng hẹn giờ native của email provider.
- **Cancellation:** hủy lịch chỉ áp dụng cho job **còn ở trạng thái chờ**. Nếu job đã được dispatch, trả trạng thái không hủy được; không hứa thu hồi thông báo đã gửi.

Các đoạn TypeScript dưới đây là ví dụ tự chứa theo từng phiên bản thiết kế. **Không đặt những class/kiểu trùng tên từ phần “trước” và “sau” vào cùng một module**. Quy tắc vận hành production (delivery guarantee, deduplication, timezone, retry, authorization) phải có contract và test tích hợp riêng.

### Những hợp đồng cần bảo vệ

| Hành vi | Kỳ vọng |
| --- | --- |
| Gửi email ngay | Đúng người nhận, subject/body, receipt `channel: "email"` |
| Gửi in-app ngay | Ghi vào inbox của đúng recipient, receipt `channel: "in_app"` |
| Lập lịch email native cũ | Chỉ email provider có capability này |
| Lập lịch chung mới | Lưu job, chưa gọi sender tại thời điểm schedule |
| Worker xử lý job đến hạn | Gọi đúng sender của channel từ job |
| Hủy job | Chỉ xóa/đánh dấu không chạy nếu vẫn pending |
| Xem trước | Chuẩn bị nội dung để hiển thị, không tự gửi |

## 4. Thiết kế trước: lớp cha hứa quá nhiều khả năng

### 4.1. Kiểu và lớp cơ sở

```ts
type ChannelKind = "email" | "in_app";

type NotificationMessage = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

type DeliveryReceipt = Readonly<{
  deliveryId: string;
  channel: ChannelKind;
}>;

abstract class NotificationChannel {
  abstract send(message: NotificationMessage): Promise<DeliveryReceipt>;
  abstract schedule(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  abstract cancelScheduled(scheduleId: string): Promise<void>;
  abstract preview(message: NotificationMessage): string;
}

type LegacyEmailProvider = {
  sendNow(message: NotificationMessage): Promise<string>;
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  cancelEmail(scheduleId: string): Promise<void>;
};

type LegacyInboxStore = {
  put(message: NotificationMessage): Promise<string>;
};
```

### 4.2. Email hỗ trợ các thao tác mà base yêu cầu

```ts
class EmailChannel extends NotificationChannel {
  constructor(private readonly provider: LegacyEmailProvider) {
    super();
  }

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.provider.sendNow(message);
    return { deliveryId, channel: "email" };
  }

  schedule(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string> {
    return this.provider.scheduleEmail(message, sendAtIso);
  }

  cancelScheduled(scheduleId: string): Promise<void> {
    return this.provider.cancelEmail(scheduleId);
  }

  preview(message: NotificationMessage): string {
    return message.subject + ": " + message.body;
  }
}
```

### 4.3. In-app bị ép nhận các method không hỗ trợ

```ts
class InAppChannel extends NotificationChannel {
  constructor(private readonly inbox: LegacyInboxStore) {
    super();
  }

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.inbox.put(message);
    return { deliveryId, channel: "in_app" };
  }

  async schedule(
    _message: NotificationMessage,
    _sendAtIso: string
  ): Promise<string> {
    throw new Error("In-app scheduling not supported");
  }

  async cancelScheduled(_scheduleId: string): Promise<void> {
    throw new Error("In-app cancellation not supported");
  }

  preview(message: NotificationMessage): string {
    return message.subject + ": " + message.body;
  }
}
```

**Chữ ký TypeScript hợp lệ không có nghĩa contract nghiệp vụ hợp lệ.** `InAppChannel` có đủ method để kế thừa `NotificationChannel`, nhưng không thực hiện lời hứa về lập lịch và hủy lịch. Những nơi chỉ dùng `send` vẫn có thể chạy tốt; lỗi xuất hiện khi caller dựa vào phần không phù hợp của base.

### 4.4. Tái hiện vi phạm tính thay thế

```ts
async function planReminder(
  channel: NotificationChannel,
  message: NotificationMessage,
  sendAtIso: string
): Promise<string> {
  return channel.schedule(message, sendAtIso);
}

// EmailChannel: có thể lên lịch qua provider.
// InAppChannel: Promise reject dù cùng kiểu NotificationChannel.
```

Trong contract hiện tại, một caller không thể chỉ dựa vào type `NotificationChannel` để biết `schedule` có được hỗ trợ hay không. Có thể thêm `if (channel instanceof InAppChannel)` ở mọi nơi, nhưng giải pháp ấy làm **tri thức về subtype rải trong caller** thay vì sửa hợp đồng capability.

## 5. Kiểm chứng bằng test và bảng thay thế

### 5.1. Test mô tả điểm yếu của lớp cha

```ts
import { expect, it } from "vitest";

it("in-app không đáp ứng lời hứa scheduling của base", async () => {
  const inbox: LegacyInboxStore = {
    async put() {
      return "INBOX-01";
    },
  };
  const channel: NotificationChannel = new InAppChannel(inbox);

  const message: NotificationMessage = {
    recipientId: "U-01",
    subject: "Review",
    body: "Please check your order",
  };

  await expect(
    planReminder(channel, message, "2027-02-01T09:00:00Z")
  ).rejects.toThrow("In-app scheduling not supported");
});
```

Test này là **characterization test** để nêu rõ trạng thái thiết kế cũ. Không nên coi việc ném `Unsupported` là hành vi mong muốn lâu dài, rồi viết thêm test để chấp nhận nó ở mọi caller. Sau refactor, những use case chỉ có capability `send` **không còn thấy** `schedule`; use case cần scheduling nhận đúng dependency có capability ấy.

### 5.2. Bảng thay thế trước refactor

| Phép gọi qua `NotificationChannel` | Email | In-app | Đánh giá |
| --- | --- | --- | --- |
| `send(message)` | Thực hiện | Thực hiện | Capability chung có thật. |
| `schedule(message, at)` | Provider hỗ trợ | Ném lỗi không hỗ trợ | Base contract hứa quá rộng. |
| `cancelScheduled(id)` | Provider hỗ trợ | Ném lỗi không hỗ trợ | Không thay thế được ở use case hủy. |
| `preview(message)` | Ghép subject/body | Ghép subject/body | Hợp lệ về kết quả nhưng có thể **sai tầng trách nhiệm**. |

**Một smell có thể có nhiều căn nguyên.** `schedule` và `cancel` làm lộ vấn đề LSP/ISP; `preview` có thể đang trộn logic trình bày vào transport, ngay cả khi mọi subclass đều triển khai được.

### 5.3. Điều gì không phải bằng chứng?

- **Không phải** mọi chỗ `throw` đều cho thấy kế thừa sai: lỗi network, input không hợp lệ hoặc permission denied có thể nằm trong hợp đồng chung.
- **Không phải** interface lớn luôn xấu: nếu mọi triển khai thực sự đáp ứng mọi capability và các consumer cần tổ hợp đó, nó có thể phù hợp.
- **Không phải** nhiều implementation mới là điều kiện bắt buộc để tạo interface: một port để cô lập hạ tầng có thể đáng giá dù hiện có một adapter.
- **Không phải** không có implementation thứ hai thì phải vẽ thêm hierarchy “để mở rộng”: đó có thể là tổng quát hóa sớm.

## 6. Bản đồ trách nhiệm: capability nào thuộc ai?

Trước khi đổi `extends` thành `implements`, lập bảng ownership:

| Thao tác | Tri thức/nguồn dữ liệu cần | Chủ sở hữu có lý |
| --- | --- | --- |
| Gửi email ngay | Recipient directory, email provider, thông báo | **Email sender adapter** |
| Ghi thông báo vào inbox | Recipient ID, inbox store | **In-app sender adapter** |
| Lên lịch email **native** | API schedule của email provider | **Capability riêng của email adapter** |
| Lên lịch thông báo **đa kênh** | Job queue, thời điểm, kênh, payload | **Scheduling service/application boundary** |
| Hủy job chung chưa chạy | Trạng thái job pending và quyền hủy | **Job scheduler** |
| Xử lý job đến hạn | Job, sender registry, retry/ack | **Worker/dispatcher** |
| Xem trước text | Quy tắc rendering/template/locale | **Renderer/presentation service** |
| Xác nhận người dùng được gửi | Quyền truy cập và quy tắc use case | **Use case/authorization boundary** |

Sơ đồ:

```mermaid
flowchart TD
    U["Use case gửi ngay"] --> S["NotificationSender"]
    S --> EM["EmailSender"]
    S --> IA["InAppSender"]
    EM --> EP["Email provider"]
    IA --> IP["Inbox store"]
    Q["Use case hẹn giờ"] --> SQ["NotificationScheduler"]
    SQ --> J["Job queue"]
    J --> W["Worker khi đến hạn"]
    W --> S
    V["UI xem trước"] --> R["NotificationPreviewRenderer"]
```

**Không đưa ngay mọi dòng trong sơ đồ vào production chỉ để có “kiến trúc sạch”.** Nếu ứng dụng chỉ cần gửi ngay, hai sender là đủ. Scheduling và worker chỉ xuất hiện khi nhu cầu đã được xác nhận; các điều khoản durability, versioning và delivery semantics phải được thiết kế trước.

## 7. Refactor bước một: tách giao diện gửi chung

Đầu tiên, giữ **phần hành vi thực sự có ở cả email lẫn in-app**. Caller cần gửi ngay nhận một port nhỏ.

### 7.1. Hợp đồng chung và hạ tầng chuyên biệt

```ts
export type ChannelKind = "email" | "in_app";

export type NotificationMessage = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export type DeliveryReceipt = Readonly<{
  deliveryId: string;
  channel: ChannelKind;
}>;

export interface NotificationSender {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
}

export type RecipientDirectory = {
  emailOf(recipientId: string): Promise<string>;
};

export type EmailTransport = {
  sendEmail(
    address: string,
    subject: string,
    body: string
  ): Promise<string>;
};

export type InboxWriter = {
  put(
    recipientId: string,
    subject: string,
    body: string
  ): Promise<string>;
};
```

**Lưu ý:** đây là **phiên bản mới** thay cho các type ở mục 4, không cùng module với code trước. `NotificationSender` không hứa hẹn scheduler, hủy lịch hay preview; nó chỉ mô tả điều mọi sender trong ca này có thể làm.

### 7.2. Hai implementation chỉ nhận dependency cần thiết

```ts
export class EmailSender implements NotificationSender {
  constructor(
    private readonly recipients: RecipientDirectory,
    private readonly transport: EmailTransport
  ) {}

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const address = await this.recipients.emailOf(message.recipientId);
    const deliveryId = await this.transport.sendEmail(
      address, message.subject, message.body
    );
    return { deliveryId, channel: "email" };
  }
}

export class InAppSender implements NotificationSender {
  constructor(private readonly inbox: InboxWriter) {}

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.inbox.put(
      message.recipientId, message.subject, message.body
    );
    return { deliveryId, channel: "in_app" };
  }
}
```

Hai sender có **hai dependency khác nhau**, không phải subclass được ép kế thừa provider, queue và renderer chung. Không cần `instanceof` để biết có thể `send`: mọi instance nhận qua `NotificationSender` đều đã cam kết thực hiện thao tác ấy.

Trong một ứng dụng thực, adapter Email cần mapping lỗi provider, validation địa chỉ email, xử lý dữ liệu nhạy cảm và retry theo contract. Ví dụ cố ý giữ phạm vi **separation of capabilities**, không mô phỏng đầy đủ hệ thống gửi thư.

### 7.3. Code tiêu thụ chỉ biết điều nó cần

```ts
export async function sendWelcomeMessage(
  sender: NotificationSender,
  recipientId: string
): Promise<DeliveryReceipt> {
  return sender.send({
    recipientId,
    subject: "Welcome",
    body: "Your account is ready",
  });
}
```

Use case này không cần biết channel là email hay in-app. Quan trọng hơn, nó không có quyền gọi `schedule` hoặc `cancelScheduled` từ chính tham số `sender`. Những khả năng không thuộc yêu cầu của caller **không còn nằm trên giao diện mà nó phụ thuộc**.

## 8. Refactor bước hai: capability riêng, không giả vờ mọi kênh đều có

Giả sử một consumer cũ **thực sự cần hẹn email bằng API native của provider**. Có thể giữ khả năng đó qua một port riêng:

```ts
export interface NativeEmailScheduling {
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;

  cancelEmailSchedule(scheduleId: string): Promise<void>;
}

export type EmailSchedulingTransport = {
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  cancelEmail(scheduleId: string): Promise<void>;
};

export class NativeEmailScheduler implements NativeEmailScheduling {
  constructor(private readonly provider: EmailSchedulingTransport) {}

  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string> {
    return this.provider.scheduleEmail(message, sendAtIso);
  }

  cancelEmailSchedule(scheduleId: string): Promise<void> {
    return this.provider.cancelEmail(scheduleId);
  }
}
```

**Tại sao không đưa `NativeEmailScheduling` vào `InAppSender`?** Vì không có capability tương ứng ở inbox adapter. Consumer cần gửi ngay nhận `NotificationSender`; consumer chỉ hẹn email native nhận `NativeEmailScheduling`. Nếu một adapter thực sự triển khai nhiều capability, TypeScript cho phép `implements` nhiều interface, nhưng không bắt mọi adapter khác làm theo.

Một kiểu giao các capability kèm nhau cũng có thể hợp lệ khi một caller thật cần cả hai:

```ts
type EmailSendAndSchedule =
  NotificationSender & NativeEmailScheduling;
```

Chỉ dùng kiểu giao như vậy nếu object thực sự triển khai **đúng cả hai contract** và semantics phù hợp. Không thêm một intersection type chỉ để đóng giả một hierarchy cũ.

### Chỗ dễ làm sai: dùng capability flags thay hợp đồng

```ts
// Dấu hiệu đáng điều tra nếu lan ra nhiều caller:
if (channel.kind === "email") {
  await channel.schedule(message, sendAtIso);
} else {
  // Bỏ qua hoặc ném Unsupported.
}
```

Đoạn này là **phác thảo của API cũ**, không phải code được khuyên dùng. Một capability flag có thể hợp lý ở **boundary chọn strategy**, nhưng nếu rất nhiều caller đều phải rẽ nhánh theo subtype để tránh method base, abstraction đã mất ý nghĩa. Ưu tiên đưa **dependency đúng capability** đến use case và quyết định chọn channel ở tầng sở hữu lựa chọn.

## 9. Refactor bước ba: chuyển scheduling đa kênh về đúng ranh giới

Giả sử sản phẩm xác nhận một tính năng **hẹn giờ thông báo cho cả email lẫn in-app**. Không cần thêm `schedule()` vào mọi sender: hệ thống có thể lưu **job** rồi để worker gọi `send()` khi đến hạn.

**Đây là mở rộng chức năng/hành vi vận hành**, không phải refactoring thuần. Email provider native scheduling và application job scheduling có thể khác nhau về giờ chạy, độ bền, hủy, retry và khả năng quan sát. Cần thiết kế và nghiệm thu riêng.

### 9.1. Hợp đồng job và queue

```ts
export type ScheduledNotificationJob = Readonly<{
  channel: ChannelKind;
  message: NotificationMessage;
  sendAtIso: string;
}>;

export interface PendingNotificationQueue {
  enqueue(job: ScheduledNotificationJob): Promise<string>;
  cancelIfPending(jobId: string): Promise<boolean>;
}

export class NotificationScheduler {
  constructor(private readonly queue: PendingNotificationQueue) {}

  schedule(job: ScheduledNotificationJob): Promise<string> {
    // Boundary phía ngoài phải validate ISO time, quyền và chính sách.
    return this.queue.enqueue(job);
  }

  cancel(jobId: string): Promise<boolean> {
    // false: job không còn pending hoặc không tồn tại theo contract queue.
    return this.queue.cancelIfPending(jobId);
  }
}
```

`schedule` không gọi email/inbox sender ngay. Nó giao việc **ghi nhận một ý định hẹn giờ** cho queue. `cancel` chỉ hủy nếu job còn pending theo hợp đồng queue. Không coi `cancelIfPending() === true` là có thể thu hồi một email đã gửi.

Trong production, queue phải có cơ chế **ghi bền**, trạng thái pending/leased/completed, xử lý worker crash, authorization và timezone; ví dụ đang mô tả **boundary thiết kế** chứ không cài đặt đầy đủ job scheduler.

### 9.2. Worker chỉ dựa trên capability gửi chung

```ts
export type SenderRegistry = Readonly<
  Record<ChannelKind, NotificationSender>
>;

export function dispatchScheduledJob(
  job: ScheduledNotificationJob,
  senders: SenderRegistry
): Promise<DeliveryReceipt> {
  return senders[job.channel].send(job.message);
}
```

Một worker chỉ gọi hàm này **sau khi job đã đến hạn và được claim theo contract của queue**. Code trên cố ý không chứa ack/retry/lease: những bước ấy thuộc vận hành worker. Nếu queue giao cùng job nhiều lần, việc gọi `dispatchScheduledJob` nhiều lần cũng có thể gửi trùng. **Tách interface không tự tạo exactly-once delivery**.

### 9.3. Preview đặt ở nơi sở hữu biểu diễn

```ts
export function previewPlainText(message: NotificationMessage): string {
  return message.subject + ": " + message.body;
}
```

Một hàm thuần như vậy phù hợp hơn nếu màn hình cần xem trước text bất kể channel nào. Nếu email preview yêu cầu HTML theo template và CSS riêng, hãy đặt vào **renderer/template service của email** hoặc adapter preview có contract phù hợp, không đưa tất cả vào base sender chỉ vì gửi email và in-app đều có subject.

## 10. Kiểm thử sau refactor: khả năng nào có thật?

### 10.1. Gửi ngay qua một contract chung

```ts
import { expect, it } from "vitest";
import {
  EmailSender, InAppSender, sendWelcomeMessage,
} from "./notification-sending";

it("email sender dùng directory và transport, trả receipt email", async () => {
  const calls: string[] = [];

  const sender = new EmailSender(
    {
      async emailOf(recipientId) {
        calls.push("lookup:" + recipientId);
        return "reader@example.test";
      },
    },
    {
      async sendEmail(address, subject, body) {
        calls.push("send:" + address);
        expect(subject).toBe("Welcome");
        expect(body).toBe("Your account is ready");
        return "EMAIL-01";
      },
    }
  );

  const result = await sendWelcomeMessage(sender, "U-01");

  expect(result).toEqual({
    deliveryId: "EMAIL-01",
    channel: "email",
  });
  expect(calls).toEqual([
    "lookup:U-01", "send:reader@example.test",
  ]);
});

it("in-app sender ghi vào inbox và không cần email directory", async () => {
  const written: string[] = [];

  const sender = new InAppSender({
    async put(recipientId, subject, body) {
      written.push(recipientId + "/" + subject + "/" + body);
      return "INBOX-01";
    },
  });

  const result = await sendWelcomeMessage(sender, "U-02");

  expect(result).toEqual({
    deliveryId: "INBOX-01",
    channel: "in_app",
  });
  expect(written).toEqual([
    "U-02/Welcome/Your account is ready",
  ]);
});
```

Hai test dùng **cùng use case `sendWelcomeMessage`**, không cần `instanceof` và không bao giờ giả định in-app có scheduler. Khi chuyển vào dự án, các interface/type của mục 7 cần được export/import thích hợp; code là bản triển khai **sau** độc lập với lớp cha của mục 4.

### 10.2. Scheduling không gửi trước thời hạn

```ts
import { expect, it, vi } from "vitest";
import {
  NotificationScheduler,
  dispatchScheduledJob,
} from "./notification-scheduling";

it("schedule chỉ ghi job; worker mới thực hiện send", async () => {
  const queued: ScheduledNotificationJob[] = [];
  const send = vi.fn(async (_message: NotificationMessage) => ({
    deliveryId: "INBOX-02",
    channel: "in_app" as const,
  }));

  const scheduler = new NotificationScheduler({
    async enqueue(job) {
      queued.push(job);
      return "JOB-01";
    },
    async cancelIfPending() {
      return false;
    },
  });

  const message: NotificationMessage = {
    recipientId: "U-02",
    subject: "Check order",
    body: "Your shipment is ready",
  };

  const job: ScheduledNotificationJob = {
    channel: "in_app",
    message,
    sendAtIso: "2027-02-01T09:00:00Z",
  };

  const id = await scheduler.schedule(job);
  expect(id).toBe("JOB-01");
  expect(queued).toEqual([job]);
  expect(send).not.toHaveBeenCalled();

  // Mô phỏng worker đã claim job khi đến hạn.
  const receipt = await dispatchScheduledJob(queued[0], {
    email: {
      async send() {
        throw new Error("Wrong channel selected");
      },
    },
    in_app: { send },
  });

  expect(receipt).toEqual({
    deliveryId: "INBOX-02", channel: "in_app",
  });
  expect(send).toHaveBeenCalledOnce();
  expect(send).toHaveBeenCalledWith(message);
});
```

Test này không chờ thời gian thực: nó xác nhận **scheduler và dispatcher có trách nhiệm khác nhau**. Nó **không kiểm thử tính bền, thời điểm đến hạn, retry hay exactly-once** — cần integration/contract tests với queue thật.

### 10.3. Hủy chỉ có hiệu lực với job pending

```ts
it("hủy trả false khi job không còn pending", async () => {
  const canceled: string[] = [];
  const scheduler = new NotificationScheduler({
    async enqueue() {
      return "JOB-02";
    },
    async cancelIfPending(jobId) {
      canceled.push(jobId);
      return false;
    },
  });

  const result = await scheduler.cancel("JOB-02");
  expect(result).toBe(false);
  expect(canceled).toEqual(["JOB-02"]);
});
```

Nếu muốn test cancellation thật sự ngăn dispatch, cần fake queue có state pending/claimed và test worker không nhận được job đã hủy. Một method `cancel` trả `true` đơn lẻ chưa đủ chứng minh hệ thống phân tán đã hủy trước khi gửi.

## 11. Khi nào chỉ tách interface là đủ? Khi nào phải đổi ownership?

| Bối cảnh | Hướng ưu tiên | Vì sao |
| --- | --- | --- |
| Một lớp cha có `read` và `write`; có consumer chỉ đọc | Tách `Reader` / `Writer` nếu hợp đồng thực sự khác | Caller không bị ép phụ thuộc thao tác ghi. |
| Một adapter có thể gửi nhưng không hỗ trợ hẹn native | `NotificationSender` riêng với `NativeEmailScheduling` | Không quảng cáo capability mà subtype không có. |
| Tất cả channel cần hẹn giờ theo cùng quy tắc sản phẩm | Đặt scheduler ở application/job boundary | Scheduling là orchestration/thời gian, không phải API bắt buộc của sender. |
| Preview phụ thuộc template và locale | Renderer/presentation service | Không nên trộn hiển thị và I/O gửi. |
| Hai subtype chia sẻ thuật toán ổn định với cùng invariant | Có thể giữ abstract base/Template Method | Kế thừa phù hợp nếu substitutability thật và biến thể có chủ đích. |
| Chỉ muốn dùng lại vài dòng utility | Composition hoặc hàm thuần, không nhất thiết `extends` | Quan hệ “dùng chung code” chưa phải quan hệ “là một loại”. |
| Client bên ngoài còn phụ thuộc base cũ | Adapter tương thích/deprecation | Không xóa hoặc đổi nghĩa method bất ngờ. |
| Một domain class kế thừa cả repository/gateway/I/O | Đưa I/O về application/adapter; inject port thích hợp | Entity không nên trở thành trung tâm của các hệ thống ngoài. |

**Tách interface là đúng khi vấn đề là mặt hợp đồng quá rộng.** **Điều chỉnh ranh giới** là đúng khi capability thuộc đối tượng hoặc tầng khác. Hai hướng có thể được thực hiện cùng nhau nhưng cũng có thể chọn **một trong hai**, tùy bằng chứng.

## 12. Kế hoạch chuyển đổi không làm vỡ consumer

Một refactor thật có thể cần nhiều bước:

1. **Thống kê caller của từng method.** Ai chỉ `send`? Ai `schedule` native? Ai `cancel`? Ai dựa vào `preview`? Có consumer ngoài repository không?
2. **Viết characterization tests** cho kết quả và lỗi đang được contract công bố, đặc biệt các caller đang hoạt động trên EmailChannel.
3. **Đưa contract `NotificationSender` nhỏ vào trước**, chuyển các caller chỉ gửi ngay sang port mới; chưa thay scheduling native.
4. **Tách scheduling email thành capability thực có**. Giữ adapter tương thích cho consumer cũ nếu cần; không buộc InAppSender ném Unsupported.
5. **Nếu có yêu cầu đa kênh mới**, thiết kế job queue và worker như một tính năng riêng với acceptance tests về thời hạn, quyền hủy, retry và vận hành.
6. **Dời preview về renderer** nếu quy tắc trình bày thuộc boundary đó; giữ đúng format cũ trong bước chỉ đổi cấu trúc.
7. **Migrate public API có kiểm soát**: deprecation, version, tài liệu, contract test và ngày ngừng hỗ trợ được phê duyệt.
8. **Xóa hierarchy cũ chỉ khi các caller đã được chuyển**, không tạo một tầng wrapper không bao giờ được tháo bỏ.

### Đừng gọi mọi thay đổi ở đây là “refactoring thuần”

| Thay đổi | Bảo toàn hành vi không? | Cần xác minh |
| --- | --- | --- |
| Caller chỉ `send` dùng `NotificationSender` | Có thể, nếu adapter giữ input/output/lỗi | Test sending và mapping receipt. |
| Dời `preview` sang hàm thuần, giữ format | Có thể | Chuỗi kết quả, encoding và side effect. |
| Email dùng application queue thay scheduling native | **Không mặc nhiên** | Timing, durability, cancel, retry, migration job cũ. |
| Đổi exception Unsupported thành fallback gửi ngay | **Không** | Có thể gửi sớm ngoài ý muốn. |
| Xóa method khỏi public abstract class | **Thay API** | Consumer/versioning/compatibility. |
| Cung cấp một adapter cũ chỉ forward cho client chưa chuyển | Có thể là hợp đồng cần giữ tạm | Thời hạn, lỗi, telemetry và rủi ro Middle Man. |

Mục tiêu là **chuyển dần** để loại capability sai mà không lén thay quy tắc gửi hoặc hủy của hệ thống đang chạy.

## 13. Tính thay thế và interface trong TypeScript: những giới hạn

TypeScript dùng **structural typing** đối với interface: một object đáp ứng đúng hình dạng method có thể được xem là thực hiện interface mà không nhất thiết phải khai báo `implements`.

```ts
interface Sender {
  send(text: string): Promise<void>;
}

const sender: Sender = {
  async send(text) {
    // Thực hiện thao tác với text.
    void text;
  },
};
```

Kiểu cho phép caller gọi `send`, nhưng **không tự kiểm tra ngữ nghĩa ở runtime**. Một method cài đặt bằng `throw new Error("not supported")` cũng có thể type-check; hợp đồng phải được kiểm tra bằng test và thiết kế.

### Thêm dấu hỏi `?` vào method có giải quyết vấn đề không?

```ts
interface TooBroadChannel {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
  schedule?(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
}
```

Kiểu optional có thể **mô tả đúng khả năng có/không** ở một boundary plugin động, nhưng:

- Các caller dùng `schedule` phải kiểm tra nó tồn tại.
- Hợp đồng “lập lịch được” không còn được đảm bảo chỉ bằng `TooBroadChannel`.
- Nếu hầu hết use case cần một capability chắc chắn, **tiêm một port chuyên dụng** thường rõ hơn.
- Nếu capability discovery là đặc tính sản phẩm thật, hãy định nghĩa quy tắc chọn/hiển thị khả năng ở đúng boundary; không coi optional method là lời giải mặc định cho mọi hierarchy.

### Điều kiện trước/hậu điều kiện cũng quan trọng

Một subtype không được lén làm **tiền điều kiện mạnh hơn** so với base. Ví dụ, nếu `Sender.send` chấp nhận mọi `NotificationMessage` đã validate theo contract chung, một implementation âm thầm chỉ nhận `recipientId` bắt đầu bằng `"VIP-"` mà base không yêu cầu sẽ làm caller đang dùng `Sender` gặp lỗi bất ngờ. Hoặc nếu base hứa trả receipt sau khi provider chấp nhận gửi, một subtype luôn trả ID giả trước khi ghi lại không thực hiện cùng hậu điều kiện.

**Phân biệt trách nhiệm domain với đặc điểm hạ tầng:** một sender có thể thất bại bởi lỗi vận hành nằm trong contract, nhưng không được **âm thầm thay nghĩa `send`** chỉ để hoàn tất interface.

## 14. Khi kế thừa vẫn phù hợp

Không nên biến bài học thành khẩu hiệu “composition luôn tốt hơn inheritance”. Kế thừa hợp lý khi:

- Có quan hệ **is-a** có ý nghĩa, không chỉ muốn dùng lại code.
- Lớp cha mô tả **một hợp đồng thực sự chung** mà mọi subtype đáp ứng.
- Các biến thể chỉ thay một **bước được thiết kế để override**; invariant và thứ tự thuật toán chung vẫn được bảo vệ.
- Không có phương thức “không hỗ trợ” trong đường dùng hợp lệ.
- Các test contract dùng với base đều chạy đúng trên mọi subtype.
- Chi phí thêm subtype/đổi base không khiến hàng loạt lớp con phải viết stub vô nghĩa.

Ví dụ, một base class cung cấp **quy tắc validate chung** của các sender đã có cùng hành vi có thể hợp lý, nếu dependency và invariant thật sự được chia sẻ. Nhưng chỉ vì hai sender cùng cần `trimSubject` không đủ lý do để tạo một hierarchy; một **hàm thuần dùng chung** có thể đơn giản hơn.

### Mùi mã “Refused Bequest”

*Refused Bequest* xảy ra khi subclass nhận tài sản từ superclass rồi không muốn dùng một phần quan trọng. Nó thường đi cùng kế thừa không phù hợp: override để ném lỗi, vô hiệu hóa method, hoặc giữ state không sử dụng. **Đừng chỉ xóa method không dùng** nếu subtype đang bị sai mô hình “is-a”; cần đánh giá cả ranh giới phân cấp.

### Không biến composition thành một Middle Man mới

```ts
class NotificationService {
  constructor(private readonly sender: NotificationSender) {}

  send(message: NotificationMessage): Promise<DeliveryReceipt> {
    return this.sender.send(message);
  }
}
```

Wrapper này **có thể là dư thừa** nếu chỉ forward, không có consumer cần contract riêng. Nhưng nếu `NotificationService` thực sự là boundary đảm bảo authorization, chính sách audit hoặc API ổn định, nó có thể có giá trị. Sau khi bỏ inheritance, vẫn cần hỏi **mỗi lớp trong cấu trúc mới sở hữu điều gì**.

## 15. Quy trình chẩn đoán và quyết định

```mermaid
flowchart TD
    A["Subclass phải stub, throw Unsupported hoặc đổi nghĩa base"] --> B["Viết contract base và các use case"]
    B --> C["Lập ma trận subtype × capability"]
    C --> D{"Tất cả subtype đáp ứng chung một contract?"}
    D -- "Có" --> E["Giữ base nếu is-a và invariant thật"]
    D -- "Không" --> F{"Capability thuộc cùng đối tượng?"}
    F -- "Có, nhưng chỉ vài subtype" --> G["Tách interface theo capability, dùng composition"]
    F -- "Không, là workflow/hạ tầng khác" --> H["Dời về service/port có owner phù hợp"]
    E --> I["Test contract, lỗi và side effect"]
    G --> I
    H --> I
    I --> J{"Consumer/API và hành vi vẫn đúng?"}
    J -- "Chưa" --> K["Điều tra khác biệt, migration hoặc hoàn tác"]
    K --> B
    J -- "Đúng" --> L["Đọc diff, ghi boundary và dừng"]
```

### Checklist thao tác theo thứ tự

1. **Lấy danh sách method của base và mọi subclass** có liên quan; đánh dấu method thực hiện, stub, ném Unsupported, hoặc có semantics khác.
2. **Xem caller cần capability nào.** Có use case nào chỉ gửi mà vẫn bị buộc biết scheduling?
3. **Viết contract thành câu rõ ràng.** `send` hoàn tất khi nào, trả gì, có tác dụng phụ gì, lỗi gì là hợp lệ?
4. **Kiểm tra substitutability.** Dùng test contract giống nhau với từng subtype, không thay assertion theo subtype để tránh nhìn thấy lỗi.
5. **Xác định ownership và lifecycle.** Gửi thuộc transport; hẹn giờ đa kênh thuộc job system; xem trước thuộc renderer?
6. **Chọn refactor nhỏ nhất.** Tách một port gửi chung, một capability đặc thù hoặc dời một trách nhiệm. Không bắt buộc xóa mọi class.
7. **Đọc dependency direction sau khi tách.** Domain có phải biết email SDK hoặc queue vendor không? Có tạo vòng import/Long Parameter List không?
8. **Giữ public API nếu chưa migrate.** Cân nhắc adapter tương thích với thời hạn rõ.
9. **Kiểm tra cả lỗi và hệ quả vận hành.** Lỗi provider, job pending, cancel, retry và thứ tự I/O có giữ contract không?
10. **Đánh giá lại sự phức tạp.** Interface mới có consumer thật? Một class có đủ hay đang tổng quát hóa sớm?
11. **Dừng ở ranh giới đã rõ.** Không cần xây cả plugin platform khi sản phẩm chỉ gửi một loại thông báo.

## 16. Tín hiệu và metric không nên dùng máy móc

| Tín hiệu | Giúp phát hiện | Không chứng minh được |
| --- | --- | --- |
| Số method `throw Unsupported` trong subtype | Hợp đồng base quá rộng hoặc subtype bị ép. | Không tự chỉ ra capability thuộc tầng nào. |
| Số override không gọi base | Có thể là thừa hưởng thuật toán không phù hợp. | Override là thiết kế bình thường của Template Method. |
| Số dependency subclass không dùng | Base có thể trộn lifecycle/port không phù hợp. | Một dependency dùng qua base vẫn có thể hợp lệ. |
| Số caller kiểm tra subtype bằng `instanceof` | Polymorphism không đủ cho nhu cầu thực. | Một dispatch boundary có thể cần phân nhánh có chủ đích. |
| Số file phải sửa khi thêm subtype | Interface/bộ base khó mở rộng. | API hợp lệ mới cũng cần sửa code tích hợp có chủ đích. |
| Số method trong interface | Gợi ý ISP nên được xem xét. | Không có ngưỡng “hơn 5 method là sai”. |
| Số interface sau refactor | Có nguy cơ phân tách quá nhỏ. | Một hệ thống plugin thật có thể cần nhiều contract rõ. |
| Bug do unsupported capability và sai thứ tự | Bằng chứng tác hại thực. | Không có bug được báo không chứng minh thiết kế an toàn. |
| Test contract dùng chung cho subtype | Chứng minh hành vi trong những case được chạy. | Không đảm bảo mọi tình huống runtime/hạ tầng. |

**Thước đo chính là trách nhiệm và tính thay thế**, không phải số lượng class. Một hệ có ít class nhưng interface sai vẫn khó bảo trì; một hệ có nhiều port đúng scope có thể dễ kiểm chứng, hoặc ngược lại nếu chỉ tạo abstraction dự đoán tương lai.

## 17. Những sai lầm thường gặp khi “sửa” kế thừa

**Đổi `extends` thành `implements` nhưng giữ nguyên interface khổng lồ.** Các lớp không còn thừa hưởng code, nhưng vẫn bị buộc có `schedule` và `cancel` không hỗ trợ. Vấn đề capability chưa được giải quyết.

**Đổi method không hỗ trợ thành no-op.** Một caller tưởng đã hủy lịch nhưng thực tế không làm gì; đây là lỗi ngữ nghĩa nguy hiểm hơn exception rõ ràng.

**Trả ID giả cho một thao tác không thực hiện.** Một receipt thành công phải có ý nghĩa được định nghĩa, không dùng để làm test xanh.

**Thêm `instanceof` ở mọi caller.** Điều này phân tán tri thức subtype và tăng coupling. Nếu subtype selection là nghiệp vụ thật, đặt nó ở một boundary lựa chọn chiến lược rõ.

**Cho mọi sender tự quản lý job queue.** Điều này lặp logic deadline/retry/cancel ở từng adapter và có thể làm trách nhiệm vận hành phân tán.

**Dùng interface tùy chọn cho mọi thứ.** Caller vẫn phải dò capability và đường lỗi; có thể phù hợp plugin discovery nhưng không thay thế một port chuyên dụng.

**Bắt mọi subtype hỗ trợ mọi capability vì “cần thống nhất”.** Sự thống nhất giả làm sai LSP; thống nhất **giao diện chung nhỏ nhất có thật** mới hữu ích.

**Chuyển logic sang service trung gian mà không có owner.** Xóa hierarchy nhưng tạo một `CommonManager` chỉ forward và giữ nhiều dependency có thể phát sinh *Middle Man*.

**Đổi scheduling native sang job queue rồi gọi là refactor an toàn.** Timing, cancellation, durability và retry có thể đổi rất lớn.

**Quên các consumer ngoài codebase.** Xóa method public, đổi constructor hoặc DTO có thể phá SDK/client dù unit tests nội bộ xanh.

**Chỉ kiểm tra happy path.** Test gửi thành công chưa xác minh khi network lỗi, khi sender không hỗ trợ capability, khi job đã claim hoặc khi cancel cạnh tranh với worker.

**Tổng quát hóa sớm thành plugin framework.** Nếu mới có hai sender và một job queue, port nhỏ, factory/context đúng scope có thể đủ; không cần tự xây service locator, registry động và nhiều lớp abstract không có consumer.

## 18. Bài tập: một ReportOutput phải làm cả format và publish

Một ứng dụng đang có hierarchy:

```ts
type ReportRow = Readonly<{
  orderId: string;
  amountVnd: number;
}>;

abstract class ReportOutput {
  abstract render(rows: readonly ReportRow[]): string;
  abstract upload(content: string): Promise<string>;
  abstract revoke(publicationId: string): Promise<void>;
}

class LocalCsvPreview extends ReportOutput {
  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }

  async upload(_content: string): Promise<string> {
    throw new Error("Local preview cannot upload");
  }

  async revoke(_publicationId: string): Promise<void> {
    throw new Error("Local preview cannot revoke");
  }
}

type ReportPublisherGateway = {
  upload(content: string): Promise<string>;
  revoke(publicationId: string): Promise<void>;
};

class CloudCsvOutput extends ReportOutput {
  constructor(private readonly gateway: ReportPublisherGateway) {
    super();
  }

  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }

  upload(content: string): Promise<string> {
    return this.gateway.upload(content);
  }

  revoke(publicationId: string): Promise<void> {
    return this.gateway.revoke(publicationId);
  }
}
```

**Giả định:** `render` tạo CSV đơn giản, dữ liệu demo không chứa dấu phẩy, dấu nháy kép hay xuống dòng trong ID. Đây là bài tập **ranh giới trách nhiệm**, không phải bộ mã hóa CSV production. Local preview chỉ cần format; cloud workflow cần format và publish; quyền hủy một bản đã publish là capability riêng.

### Câu hỏi tự thực hành

1. Method nào của `LocalCsvPreview` cho thấy dấu hiệu LSP/ISP? Có phải mọi ngoại lệ của `upload` đều là vi phạm?
2. Phân biệt hai lý do thay đổi: **cách render CSV** và **API upload/revoke của cloud**. Chúng có phải một trách nhiệm không?
3. Có nên chuyển `render` vào `ReportPublisherGateway` cho “gọn” không? Vì sao?
4. Đề xuất những interface **vừa đủ** cho use case chỉ preview và use case publish lên cloud.
5. Viết một hàm orchestration tạo nội dung rồi upload mà không buộc formatter biết gateway.
6. Test rằng tạo preview **không upload**, còn publish gọi đúng content một lần và trả ID.
7. Nếu cần thu hồi publication, có nên buộc mọi formatter có `revoke` không?
8. Nếu cloud đã upload thành công nhưng service ném lỗi trước khi trả ID, chỉ tách interface có giải quyết idempotency/transaction không?

### Lời giải gợi ý: tách hợp đồng, đặt đúng owner

```ts
type ReportFormatter = {
  render(rows: readonly ReportRow[]): string;
};

type PublicationWriter = {
  upload(content: string): Promise<string>;
};

type PublicationRevoker = {
  revoke(publicationId: string): Promise<void>;
};

class CsvFormatter implements ReportFormatter {
  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }
}

async function publishReport(
  rows: readonly ReportRow[],
  formatter: ReportFormatter,
  publisher: PublicationWriter
): Promise<string> {
  const content = formatter.render(rows);
  return publisher.upload(content);
}
```

Ở phiên bản này:

- UI preview chỉ nhận `ReportFormatter` và gọi `render(rows)`.
- Use case publish nhận `ReportFormatter` **và** `PublicationWriter`, chọn thời điểm upload.
- Chức năng revoke nằm trên `PublicationRevoker` dành cho caller thật sự được phép thu hồi.
- `CsvFormatter` không nhận dependency gateway, không có method không hỗ trợ và không giả vờ upload.
- Cloud adapter có thể thực hiện `PublicationWriter` và `PublicationRevoker` khi đúng capability; không cần subclass của `CsvFormatter`.

### Test minh họa

```ts
import { expect, it, vi } from "vitest";

it("preview chỉ format, không phụ thuộc vào upload", () => {
  const formatter = new CsvFormatter();
  const rows: ReportRow[] = [
    { orderId: "ORD-01", amountVnd: 125_000 },
    { orderId: "ORD-02", amountVnd: 75_000 },
  ];

  expect(formatter.render(rows)).toBe(
    "ORD-01,125000\nORD-02,75000"
  );
});

it("publish chỉ upload một lần sau khi format", async () => {
  const upload = vi.fn(async (_content: string) => "PUB-01");
  const formatter = new CsvFormatter();

  const id = await publishReport(
    [{ orderId: "ORD-03", amountVnd: 100_000 }],
    formatter,
    { upload }
  );

  expect(id).toBe("PUB-01");
  expect(upload).toHaveBeenCalledOnce();
  expect(upload).toHaveBeenCalledWith("ORD-03,100000");
});
```

Test giả định `ReportRow` và các implementation được đặt trong scope hoặc export/import thích hợp. Nếu hệ thống thực có yêu cầu CSV escaping, encoding và bảo mật, cần test riêng; bài không biến `join("\n")` thành giải pháp export CSV hoàn chỉnh.

**Câu 7–8:** `revoke` thuộc khả năng của publication store, không phải formatter. Tách interface không bảo đảm một lần upload sẽ được ghi nhận đúng trong tình huống timeout hoặc server đã xử lý nhưng client chưa nhận response. Cần idempotency key, trạng thái nghiệp vụ và retry/compensation theo contract thật.

## 19. Checklist: tách interface hay điều chỉnh ranh giới?

1. **Lớp cha hứa điều gì?** Liệt kê rõ tất cả method, tiền điều kiện, hậu điều kiện và lỗi được phép.
2. **Có subtype nào phải `throw Unsupported` hoặc no-op không?** Tại sao nó vẫn được xem là subtype?
3. **Caller chỉ cần những capability nào?** Có đang bị buộc phụ thuộc vào thao tác không dùng?
4. **LSP có được giữ không?** Có thể thay một implementation bằng implementation khác qua base contract mà không đổi logic caller?
5. **Vấn đề nằm ở giao diện quá rộng hay ownership sai?** Tách interface có thật sự giải quyết nơi đặt trách nhiệm?
6. **Hành vi thuộc entity, domain policy, application service, adapter hay worker?** Có trộn logic thời gian/I/O vào transport?
7. **Có thể dùng composition/hàm thuần thay inheritance không?** Có giữ được invariant chung cần thiết?
8. **Đã có capability thực sự hay chỉ dự đoán biến thể tương lai?** Có tạo interface/registry không có consumer?
9. **Một object có thật sự đáp ứng các interface nó triển khai không?** Không chỉ type-check mà còn semantics runtime.
10. **Các caller có phải dùng `instanceof`/flag ở khắp nơi không?** Có thể chọn capability ở đúng boundary không?
11. **Có khác biệt giữa lịch native và job scheduler không?** Timing, cancel, durability, retry và quyền hủy đã rõ?
12. **Có giữ đúng lỗi và side effect đã cam kết không?** Đừng đổi Unsupported thành gửi ngay hoặc no-op ngoài ý muốn.
13. **Public API có consumer ngoài không?** Có migration/versioning/deprecation/adapter tương thích?
14. **Test có bao phủ các subtype chung và capability riêng không?** Kết quả, lỗi, thứ tự và trường hợp thất bại.
15. **Sau khi bỏ inheritance, có tạo Middle Man, Large Class hoặc Long Parameter List mới không?** Dependency direction có cải thiện?
16. **Đã biết điểm dừng chưa?** Khi từng caller nhận đúng capability và ownership rõ, không tiếp tục tạo abstraction chỉ để “đẹp” hơn.

**Kết luận:** *Inappropriate Inheritance* xuất hiện khi **kiểu chung quảng cáo những khả năng mà một số subtype không thể thực hiện đúng**, hoặc khi hierarchy trộn những trách nhiệm không có cùng owner. **Tách giao diện** giúp caller phụ thuộc vào capability thật sự cần; **điều chỉnh ranh giới** đưa scheduling, preview hay I/O về nơi sở hữu vòng đời và hợp đồng. Hãy kiểm chứng LSP, ISP, tác dụng phụ, error semantics và người tiêu thụ API, rồi chọn một thay đổi đủ nhỏ có test bảo vệ. Mục tiêu không phải xóa hết `extends` hay chia interface đến từng method, mà là tạo **các hợp đồng có thể thay thế, trách nhiệm rõ ràng và chi phí thay đổi kiểm soát được**.
