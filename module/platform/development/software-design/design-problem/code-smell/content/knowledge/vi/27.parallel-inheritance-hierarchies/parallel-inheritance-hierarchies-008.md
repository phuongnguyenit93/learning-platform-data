# Tránh thay cấu trúc song song bằng cấu hình ngầm khó kiểm tra hơn

Một hệ thống thông báo có **EmailNotification**, **SmsNotification** và các lớp tương ứng **EmailTemplate**, **SmsTemplate**, **EmailSender**, **SmsSender**. Mỗi lần bổ sung kênh **push**, lập trình viên phải mở rộng vài cây lớp theo cùng một biến thể, sửa factory ở nhiều nơi rồi kiểm tra xem các lớp mới có được ghép đúng cặp hay không. Đây là dấu hiệu **Parallel Inheritance Hierarchies (phân cấp kế thừa song song)**: nhiều hệ phân cấp phải phát triển gần như đồng thời vì một khái niệm biến thể.

Nhóm quyết định bỏ các cây lớp và thay bằng một bảng cấu hình: **channel = "sms"**, **formatter = "email"**, **sender = "sms"**. Code ít class hơn, nhưng trình biên dịch không biết cấu hình đang ghép nội dung email với cổng gửi SMS. Hệ thống chỉ phát hiện khi chạy, thậm chí có thể âm thầm chọn một giá trị mặc định. **Một code smell đã được thay bằng một hợp đồng ngầm khó kiểm chứng hơn.**

Bài học này thuộc chương **Phân cấp song song** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** — nơi người học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Trọng tâm không chỉ là loại bỏ kế thừa song song, mà là **giữ sự tương thích giữa các biến thể thành một quan hệ tường minh, có kiểu, có nơi sở hữu và có cách kiểm tra**. Chúng ta sẽ xem ví dụ TypeScript trước/sau, trường hợp cấu hình runtime hợp lệ, kỹ thuật migration và test chống lỗi ghép sai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Parallel Inheritance Hierarchies** và nhận diện khi hai hoặc nhiều họ lớp phải thêm subclass theo cặp.
2. Phân biệt **phân cấp song song có coupling thật** với các hệ phân cấp độc lập chỉ tình cờ có tên giống nhau.
3. Phân tích vì sao chuyển toàn bộ sang **string key**, **Record<string, any>**, fallback im lặng hoặc cấu hình có nhiều trường tùy chọn có thể làm mất kiểm tra kiểu và kiểm soát ghép cặp.
4. Thiết kế một **hợp đồng kênh thông báo** bằng discriminated union, handler có kiểu, composition và registry đầy đủ.
5. Nhận biết **giới hạn của TypeScript tại runtime**: dữ liệu JSON, biến môi trường và plugin động vẫn cần validation.
6. Viết test cho ghép đúng renderer/transport, cấu hình thiếu hoặc dư, kênh không hỗ trợ, hành vi lỗi và tương thích.
7. Chọn refactoring nhỏ nhất giúp giảm coupling, không tự tạo **Speculative Generality**, **Middle Man** hoặc **Large Class** mới.

## 2. Phân cấp song song thực sự có nghĩa gì?

Một hệ thống có thể dùng các lớp kế thừa để biểu diễn các biến thể cùng loại. Vấn đề xuất hiện khi **thêm một subclass vào hệ thứ nhất gần như luôn buộc thêm một subclass tương ứng vào hệ thứ hai**, rồi ghép chúng theo một quy ước tên hoặc switch.

Ví dụ:

| Họ mô hình thông báo | Họ dựng nội dung | Họ gửi thông báo |
| --- | --- | --- |
| **EmailNotification** | **EmailTemplate** | **EmailSender** |
| **SmsNotification** | **SmsTemplate** | **SmsSender** |
| **PushNotification** | **PushTemplate** | **PushSender** |

Mỗi cột có thể hợp lý nếu nó sở hữu một trách nhiệm thực. **Mùi thiết kế không phải có ba cột**, mà là việc mỗi biến thể mới buộc các cột thay đổi theo cùng một nhịp, các mối ghép được lặp lại ở nhiều nơi, và mã nguồn dựa vào giả định “lớp tên Email phải đi với lớp tên Email”.

### 2.1. Mẫu nhận diện trong code

~~~ts
abstract class NotificationKind {
  abstract readonly channel: "email" | "sms";
}

class EmailNotification extends NotificationKind {
  readonly channel = "email" as const;
}

class SmsNotification extends NotificationKind {
  readonly channel = "sms" as const;
}

abstract class NotificationPresenter {
  abstract render(orderId: string): string;
}

class EmailPresenter extends NotificationPresenter {
  render(orderId: string): string {
    return "Tiêu đề: Đơn " + orderId + " sẵn sàng";
  }
}

class SmsPresenter extends NotificationPresenter {
  render(orderId: string): string {
    return "Đơn " + orderId + " đã sẵn sàng";
  }
}
~~~

Đây là **một lát cắt** của hai cây lớp, chưa phải chương trình gửi thông báo hoàn chỉnh. Khi bổ sung push, rất có thể phải thêm **PushNotification** và **PushPresenter**, đồng thời cập nhật một factory hoặc mapping chọn lớp. Nếu còn một cây Sender tương ứng, khối lượng thay đổi tăng thêm.

### 2.2. Coupling giữa hai hệ phân cấp

~~~mermaid
flowchart TD
    subgraph N["Notification hierarchy"]
      N0["NotificationKind"]
      N0 --> N1["EmailNotification"]
      N0 --> N2["SmsNotification"]
    end
    subgraph F["Presenter hierarchy"]
      F0["NotificationPresenter"]
      F0 --> F1["EmailPresenter"]
      F0 --> F2["SmsPresenter"]
    end
    subgraph S["Sender hierarchy"]
      S0["NotificationSender"]
      S0 --> S1["EmailSender"]
      S0 --> S2["SmsSender"]
    end
    N1 -. "Phải ghép đúng" .-> F1
    F1 -. "Phải ghép đúng" .-> S1
    N2 -. "Phải ghép đúng" .-> F2
    F2 -. "Phải ghép đúng" .-> S2
~~~

Các nét đứt là **quy tắc tương thích** giữa các hệ, không phải quan hệ kế thừa. Nếu các kết nối này chỉ được bảo đảm bằng tên class và trí nhớ của lập trình viên, thiết kế có nguy cơ sai khi thêm biến thể.

### 2.3. Không nhầm “song song” với “tương tự”

Hai thư viện có **CsvExporter** và **JsonExporter**, trong khi thư viện khác có **CsvImporter** và **JsonImporter**, chưa chắc tồn tại code smell. Nếu hai bên tiến hóa độc lập, có consumer khác và không cần thêm subclass tương ứng theo một chính sách, tên giống nhau có thể chỉ là điều tự nhiên. Cần chứng minh **mối phụ thuộc thay đổi**, không chỉ nhìn sơ đồ lớp.

## 3. Dấu hiệu nên điều tra trước khi refactoring

| Tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Thêm một loại phải tạo các subclass cùng hậu tố | Đây có phải biến thể chung với hợp đồng ghép cặp bắt buộc? |
| Có nhiều factory switch trên cùng **kind** hoặc **channel** | Chúng có thể có một nơi kết hợp rõ ràng thay vì nhiều bảng chọn độc lập không? |
| Nơi sử dụng gọi **instanceof** rồi ép kiểu | Hệ phân cấp hiện tại có biểu đạt được quan hệ tương thích giữa các loại không? |
| Có lớp gửi và lớp hiển thị được tạo độc lập bằng chuỗi | Làm sao biết **SmsSender** không nhận **EmailMessage**? |
| Thêm subclass làm sửa hàng loạt file không liên quan | Đó là yêu cầu chức năng thật hay việc lặp cơ học cấu trúc? |
| Có nhiều constructor/parameter chỉ khác class cụ thể | Có thể dùng composition theo một điểm cấu hình tường minh không? |
| Muốn thay kế thừa bằng một registry đọc từ JSON | Runtime có kiểm tra đầy đủ và từ chối cấu hình sai không? |

**Không có ngưỡng “cứ hai cây lớp là sai”**. Một số phân cấp độc lập là phần của plugin SDK hoặc framework. Chỉ nên sửa nếu coupling làm tăng nguy cơ lỗi, tăng chi phí thay đổi hoặc làm người đọc khó tìm nơi cấu hình đúng.

## 4. Vì sao các lớp song song dễ sinh lỗi?

### 4.1. Thêm một biến thể có nhiều điểm phải nhớ

Giả sử nhóm thêm thông báo push. Cần lớp biểu diễn push, renderer, sender, factory và test. Nếu quên thêm một mapping, ứng dụng có thể lỗi **chỉ trên nhánh push**. Các test email/SMS vẫn xanh, nên lỗi dễ lọt qua review.

### 4.2. Quan hệ ghép cặp không được diễn đạt bằng kiểu

Nếu factory trả về **NotificationPresenter** chung và **NotificationSender** chung, những lời gọi sau có thể biên dịch dù renderer của email tạo nội dung không phù hợp với SMS. Type tổng quát chỉ nói “đây là presenter”, chưa nói “presenter này tạo dữ liệu mà sender kia chấp nhận”.

### 4.3. Những cây lớp có lý do thay đổi khác nhau

Thông điệp có thể đổi vì ngôn ngữ hoặc thương hiệu, còn sender đổi vì nhà cung cấp mạng. Ép cả hai phát triển theo cùng cây thừa kế có thể làm **hai trục biến thiên độc lập** dính chặt vào nhau. Đây là nơi composition có thể giúp, nếu hợp đồng giữa các trục được định nghĩa chính xác.

### 4.4. Một “sửa chữa” quá vội có thể còn tệ hơn

Thay các subclass bằng **một class tổng quát có 15 field tùy chọn, 8 mode và bảng tên string** có thể giảm số file nhưng chuyển lỗi từ compile-time sang runtime. Mục tiêu không phải giảm số class bằng mọi giá mà là **giảm chi phí hiểu và kiểm chứng tính tương thích**.

## 5. Trước khi sửa: xác định trục biến thiên và bất biến

Trong tình huống thông báo đơn hàng sẵn sàng nhận, các khái niệm chính là:

- **Sự kiện nghiệp vụ:** OrderReady gồm mã đơn, tên khách và mã nhận hàng, không phụ thuộc email/SMS.
- **Kênh gửi:** email hoặc SMS.
- **Địa chỉ nhận:** email cần địa chỉ email; SMS cần số điện thoại định dạng E.164.
- **Nội dung gửi:** email cần **subject/body**; SMS cần **text**.
- **Transport:** adapter email chỉ nhận EmailMessage; adapter SMS chỉ nhận SmsMessage.
- **Kết quả/ lỗi:** lệnh không hợp lệ bị từ chối, không âm thầm gửi qua kênh khác.

Đây là **hợp đồng ví dụ**. Hệ thống thật có thể có nhiều locale, template version, consent marketing, phân nhóm khách hàng, giới hạn độ dài SMS và idempotency. Các chính sách đó phải được xác định riêng; bài không coi mọi thông báo đều được gửi hợp pháp chỉ vì địa chỉ hợp lệ về cú pháp.

### 5.1. Phân biệt biến thiên thật và biến thiên dự đoán

**Email và SMS đã tồn tại** là hai biến thể thật, nên cần xử lý tương thích. **Push có thể sẽ có** chưa đủ để xây một plugin engine tổng quát với dynamic import, service discovery và 20 loại hook. Có thể thiết kế điểm thêm push rõ ràng mà không phải dựng sẵn toàn bộ cơ chế cho tương lai.

### 5.2. Nói rõ điều gì được phép thay độc lập

Ta có thể đổi **bản dịch nội dung email** mà không đổi adapter gửi email. Ta có thể đổi **nhà cung cấp SMS** mà không đổi cấu trúc sự kiện OrderReady. Nhưng không được ghép **EmailMessage** trực tiếp với **SmsGateway** chỉ vì cả hai có method tên **send**. Thiết kế đúng phải phân biệt **thay thế triển khai tương thích** với **ghép hai hợp đồng khác nhau**.

## 6. Phản ví dụ: xóa phân cấp nhưng thay bằng cấu hình string ngầm

Một cách sửa nhanh là bỏ các subclass và xây factory từ nhiều bảng cấu hình. Ví dụ dưới đây **cố ý không an toàn**:

~~~ts
type OrderReady = Readonly<{
  orderId: string;
  customerName: string;
  pickupCode: string;
}>;

type LegacyRendered = Readonly<{
  subject?: string;
  body?: string;
  text?: string;
}>;

type LegacyFormatter = (event: OrderReady) => LegacyRendered;
type LegacySender = (
  destination: string,
  message: LegacyRendered
) => Promise<void>;

const formatters: Record<string, LegacyFormatter> = {
  email: event => ({
    subject: "Đơn " + event.orderId + " sẵn sàng",
    body: "Mã nhận hàng: " + event.pickupCode
  }),
  sms: event => ({
    text: "Nhận đơn " + event.orderId +
      " bằng mã " + event.pickupCode
  })
};

const senders: Record<string, LegacySender> = {
  email: async (_destination, message) => {
    if (!message.subject || !message.body) {
      throw new Error("INVALID_EMAIL_MESSAGE");
    }
    // Gọi email provider trong hệ thống thật.
  },
  sms: async (_destination, message) => {
    if (!message.text) {
      throw new Error("INVALID_SMS_MESSAGE");
    }
    // Gọi SMS provider trong hệ thống thật.
  }
};

type LegacyRoute = Readonly<{
  formatterKey: string;
  senderKey: string;
}>;

const routes: Record<string, LegacyRoute> = {
  email: { formatterKey: "email", senderKey: "email" },
  sms: { formatterKey: "email", senderKey: "sms" } // Sai cặp!
};

async function deliverLegacy(
  channel: string,
  destination: string,
  event: OrderReady
): Promise<void> {
  const route = routes[channel] ?? routes.email;
  const formatter = formatters[route.formatterKey] ??
    formatters.email;
  const sender = senders[route.senderKey] ?? senders.sms;
  await sender(destination, formatter(event));
}
~~~

Trong bảng **routes**, cấu hình SMS ghép **EmailFormatter** với **SmsSender**. Mã TypeScript có thể biên dịch vì tất cả formatter đều trả **LegacyRendered** chứa field optional, và mọi sender đều nhận kiểu ấy. Lỗi **INVALID_SMS_MESSAGE** chỉ xuất hiện khi chạy nhánh SMS.

### 6.1. Fallback im lặng che lỗi cấu hình

Khi **channel = "push"** chưa có trong bảng, đoạn mã có thể dùng route mặc định **email**. Nếu địa chỉ nhận thực ra là device token, một thông báo có thể được đưa sang kênh không đúng. Nếu các bảng còn dùng fallback khác nhau, cặp formatter/sender thậm chí không tương thích.

**Đừng dùng fallback sang một kênh khác** để “ứng dụng vẫn chạy” khi chính sách không cho phép. Kênh không hỗ trợ nên thất bại có tên và được quan sát, trừ khi nghiệp vụ **đã định nghĩa rõ** một fallback có thể chấp nhận, có quyền và kiểm thử tương ứng.

### 6.2. Vì sao TypeScript không phát hiện được?

- **Record<string, ...>** chấp nhận bất kỳ string key nào, không buộc có đủ các channel hợp lệ.
- **formatterKey/senderKey: string** không mã hóa mối quan hệ giữa nội dung đầu ra và transport.
- **LegacyRendered** có mọi field optional, nên những trạng thái **không có subject cũng không có text** vẫn hợp lệ theo type.
- **?? default** biến thiếu cấu hình thành lựa chọn runtime khác thay vì báo lỗi sớm.
- **Dữ liệu JSON hoặc biến môi trường không được TypeScript type-check ở runtime**, dù source code có khai báo type.

Đây là trường hợp điển hình **đổi coupling hữu hình ở cấu trúc class thành coupling ẩn trong chuỗi cấu hình**. Công cụ IDE khó tìm được tất cả nơi phụ thuộc tên **"email"** và **"sms"**, còn compiler không bảo đảm bảng ghép đúng.

### 6.3. Khi dùng bất kỳ cấu hình nào cũng sai?

Không. Dùng cấu hình cho **URL nhà cung cấp, timeout, giới hạn độ dài, template version, feature flag** có thể hợp lý nếu có schema, default được phê duyệt và validation. Điều đáng ngại là dùng cấu hình chưa kiểm tra để thay thế **quan hệ tương thích giữa các loại hành vi** rồi tự tin rằng việc bỏ subclass đã giải quyết xong thiết kế.

## 7. Kiểm chứng lỗi bằng test trước khi refactoring

Trong đoạn sau, **deliverLegacy** là bản phản ví dụ ở phần 6:

~~~ts
import assert from "node:assert/strict";

const ready: OrderReady = {
  orderId: "ORD-A1B2C3",
  customerName: "Lan",
  pickupCode: "4821"
};

await assert.rejects(
  () => deliverLegacy("sms", "+84912345678", ready),
  /INVALID_SMS_MESSAGE/
);

// Lưu ý: deliverLegacy("push", ...) có thể đi vào
// nhánh email mặc định, không tự báo UNSUPPORTED_CHANNEL.
~~~

Đây là **characterization test mô tả bug**, không phải test chấp nhận hành vi mong muốn. Sau khi cải thiện, hệ thống cần test rằng **SMS thực sự nhận SmsMessage**, và channel không hỗ trợ được từ chối theo hợp đồng. Một test chỉ xác nhận **không ném lỗi với email** không thể bao phủ cấu hình sai của SMS.

## 8. Mục tiêu thiết kế sau refactoring

Thay vì cố tạo một factory có thể nhận bất kỳ string và tự suy ra mọi thứ, ta chọn các nguyên tắc:

1. **Các channel đang được hỗ trợ được khai báo hữu hạn, tường minh.**
2. **Mỗi channel có shape lệnh và shape nội dung riêng**, không dùng một object có mọi field optional.
3. **Renderer và sender được ghép trong một handler/đơn vị cấu hình có kiểu**.
4. **Điểm lắp ghép được kiểm tra đầy đủ**, không có fallback im lặng khi thiếu kênh.
5. **Dữ liệu runtime được parse và validate** trước khi đi vào các hàm typed.
6. **Việc thêm channel mới gây lỗi kiểm tra có chủ đích** ở những chỗ cần mở rộng.
7. **Domain event không biết chi tiết SMTP/SMS SDK**; adapter và use case giữ trách nhiệm tích hợp.

Chúng ta sẽ dùng **composition**, **discriminated union** và một **registry tường minh có type**, không cần cây kế thừa Notification/Template/Sender phải mở rộng đồng bộ.

### 8.1. Mô hình trách nhiệm mới

~~~mermaid
flowchart TB
    C["Validated NotificationCommand"] --> D["NotificationDispatcher"]
    D --> E["EmailHandler"]
    D --> S["SmsHandler"]
    E --> ER["EmailRenderer"]
    E --> EG["EmailGateway port"]
    S --> SR["SmsRenderer"]
    S --> SG["SmsGateway port"]
    EG --> EA["Email SDK adapter"]
    SG --> SA["SMS SDK adapter"]
~~~

Mỗi handler **đóng gói một cặp tương thích**. Người dùng của dispatcher không tự chọn renderer/sender riêng lẻ; họ chọn channel và đưa dữ liệu đúng kiểu. Hệ thống vẫn có những class chịu trách nhiệm độc lập, nhưng không còn yêu cầu một cây subclass phải biết cấu trúc của cây khác.

## 9. Định nghĩa kênh và dữ liệu bằng discriminated union

### 9.1. Event dùng chung, địa chỉ theo kênh

~~~ts
type OrderReady = Readonly<{
  orderId: string;
  customerName: string;
  pickupCode: string;
}>;

type EmailCommand = Readonly<{
  channel: "email";
  to: Readonly<{ emailAddress: string }>;
  event: OrderReady;
}>;

type SmsCommand = Readonly<{
  channel: "sms";
  to: Readonly<{ phoneE164: string }>;
  event: OrderReady;
}>;

type NotificationCommand = EmailCommand | SmsCommand;
type Channel = NotificationCommand["channel"];
~~~

**channel** là discriminant, nên TypeScript biết:

- Một lệnh **email** phải có **to.emailAddress**.
- Một lệnh **sms** phải có **to.phoneE164**.
- Không thể tạo lệnh **channel: "sms"** kèm **emailAddress** rồi coi là **NotificationCommand** hợp lệ khi type-check nghiêm ngặt.

Đây là bảo đảm **compile-time cho code TypeScript được kiểm tra**, không tự bảo vệ một JSON chưa parse, một đoạn JavaScript ngoài hệ thống hoặc một phép ép kiểu **as any**.

### 9.2. Định nghĩa nội dung đầu ra riêng

~~~ts
type EmailMessage = Readonly<{
  subject: string;
  body: string;
}>;

type SmsMessage = Readonly<{
  text: string;
}>;

interface EmailGateway {
  sendEmail(to: string, message: EmailMessage): Promise<void>;
}

interface SmsGateway {
  sendSms(to: string, message: SmsMessage): Promise<void>;
}
~~~

Thay vì mọi transport nhận **LegacyRendered** với field optional, gateway email **bắt buộc** nhận subject/body, gateway SMS **bắt buộc** nhận text. Một số cấu trúc có thể được tạo rỗng về nội dung dù đúng type, nên vẫn cần validation hoặc điều kiện nghiệp vụ tương ứng; type không thay thế mọi kiểm tra runtime.

## 10. Renderer có hợp đồng kết quả cụ thể

Renderer có thể là hàm thuần hoặc object; dùng class ở đây để minh họa khả năng thay template mà không đổi transport.

~~~ts
interface EmailRenderer {
  render(event: OrderReady): EmailMessage;
}

interface SmsRenderer {
  render(event: OrderReady): SmsMessage;
}

class DefaultEmailRenderer implements EmailRenderer {
  render(event: OrderReady): EmailMessage {
    return {
      subject: "Đơn " + event.orderId + " đã sẵn sàng",
      body: "Xin chào " + event.customerName +
        ". Mã nhận hàng: " + event.pickupCode
    };
  }
}

class DefaultSmsRenderer implements SmsRenderer {
  render(event: OrderReady): SmsMessage {
    return {
      text: "Đơn " + event.orderId +
        " sẵn sàng. Mã: " + event.pickupCode
    };
  }
}
~~~

Nội dung này là **mẫu minh họa**, chưa xử lý localization, escaping, marketing consent hoặc quy định độ dài segment của SMS. Một nhà cung cấp SMS có thể tính độ dài theo bảng mã, không thể tùy tiện áp giới hạn 160 ký tự Unicode cho mọi trường hợp.

Điểm thiết kế ở đây là **EmailRenderer không thể bị nhầm là SmsRenderer chỉ vì cả hai có method tên render**: kết quả của chúng có shape khác nhau.

## 11. Handler ghép renderer và transport tương thích

### 11.1. Hợp đồng handler dùng function property có kiểu

~~~ts
type Handler<C extends NotificationCommand> = Readonly<{
  handle: (command: C) => Promise<void>;
}>;

function assertValidOrderReady(event: OrderReady): void {
  if (
    !/^ORD-[A-Z0-9]{6}$/.test(event.orderId) ||
    !event.customerName.trim() ||
    !event.pickupCode.trim()
  ) {
    throw new Error("INVALID_ORDER_READY");
  }
}
~~~

**Handler<C>** dùng thuộc tính hàm nhận **C**, thay vì một method quá tổng quát nhận **NotificationCommand**. Khi bật **strictFunctionTypes**, chữ ký này giúp registry phân biệt handler chỉ nhận EmailCommand và handler chỉ nhận SmsCommand. Trong các ví dụ tiếp theo, **không dùng any hoặc ép kiểu để bỏ qua compiler**.

### 11.2. EmailHandler không biết SMS SDK

~~~ts
class EmailNotificationHandler implements Handler<EmailCommand> {
  constructor(
    private readonly renderer: EmailRenderer,
    private readonly gateway: EmailGateway
  ) {}

  readonly handle = async (command: EmailCommand): Promise<void> => {
    if (
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(
        command.to.emailAddress
      )
    ) {
      throw new Error("INVALID_EMAIL_ADDRESS");
    }

    const message = this.renderer.render(command.event);
    if (!message.subject.trim() || !message.body.trim()) {
      throw new Error("INVALID_EMAIL_MESSAGE");
    }
    await this.gateway.sendEmail(command.to.emailAddress, message);
  };
}
~~~

Regex email chỉ là **kiểm tra cú pháp đơn giản cho ví dụ**, không xác minh địa chỉ có thật hoặc bao phủ mọi dạng email hợp lệ. Trong sản phẩm thật, phải dùng parser và chính sách phù hợp.

### 11.3. SmsHandler không biết email template

~~~ts
class SmsNotificationHandler implements Handler<SmsCommand> {
  constructor(
    private readonly renderer: SmsRenderer,
    private readonly gateway: SmsGateway
  ) {}

  readonly handle = async (command: SmsCommand): Promise<void> => {
    if (!/^\+[1-9]\d{7,14}$/.test(command.to.phoneE164)) {
      throw new Error("INVALID_PHONE");
    }

    const message = this.renderer.render(command.event);
    if (!message.text.trim()) {
      throw new Error("INVALID_SMS_MESSAGE");
    }
    await this.gateway.sendSms(command.to.phoneE164, message);
  };
}
~~~

Hai handler khác nhau **về dữ liệu đầu vào và cổng gửi**, nhưng có cùng interface khái niệm **handle(command)**. Chúng không cần kế thừa một superclass rồi override hàng loạt method; **composition** tạo hai cặp có ý nghĩa.

**Lưu ý:** handler kiểm tra địa chỉ và nội dung, còn quyền gửi, chống gửi trùng, rate limit và quyết định nghiệp vụ có thể phải được kiểm tra ở use case hoặc policy trước đó. Không được hiểu việc có handler typed là đã tự bảo đảm compliance hoặc idempotency.

## 12. Registry tường minh và dispatcher kiểm tra đầy đủ biến thể

### 12.1. Mapped type ràng buộc từng channel với handler tương ứng

~~~ts
type HandlerRegistry = {
  [K in Channel]: Handler<
    Extract<NotificationCommand, { channel: K }>
  >;
};

function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_CHANNEL");
}

class NotificationDispatcher {
  constructor(private readonly handlers: HandlerRegistry) {}

  async dispatch(command: NotificationCommand): Promise<void> {
    assertValidOrderReady(command.event);

    switch (command.channel) {
      case "email":
        return this.handlers.email.handle(command);
      case "sms":
        return this.handlers.sms.handle(command);
      default:
        return assertNever(command);
    }
  }
}
~~~

Registry dùng **từng key trong Channel**, không phải **Record<string, any>**. Với union hiện tại, **email** bắt buộc có handler nhận EmailCommand, **sms** bắt buộc có handler nhận SmsCommand. Dispatcher dùng **switch tường minh** để TypeScript giữ tương quan giữa discriminant và payload, thay vì dùng phép tra registry động làm mất thông tin kiểu.

### 12.2. Điểm lắp ghép được nhìn thấy ở một nơi

~~~ts
function buildDispatcher(
  emailGateway: EmailGateway,
  smsGateway: SmsGateway
): NotificationDispatcher {
  const handlers: HandlerRegistry = {
    email: new EmailNotificationHandler(
      new DefaultEmailRenderer(),
      emailGateway
    ),
    sms: new SmsNotificationHandler(
      new DefaultSmsRenderer(),
      smsGateway
    )
  };

  return new NotificationDispatcher(handlers);
}
~~~

Nếu lập trình viên vô ý đưa **SmsNotificationHandler** vào key **email**, TypeScript với **strict** phải báo kiểu không tương thích vì handler chỉ nhận **SmsCommand**, không nhận **EmailCommand**. Nếu thêm channel mới vào union mà quên registry, compiler sẽ báo thiếu key; nếu quên nhánh trong switch, **assertNever(command)** làm lỗi exhaustive checking hiện ra khi type-check.

### 12.3. Một chú ý về TypeScript và structural typing

Kiểu của TypeScript chủ yếu là **structural**. Nếu hai handler có chữ ký giống hệt nhau, compiler có thể coi chúng tương thích dù tên lớp khác nhau. Trong ví dụ này **EmailCommand** và **SmsCommand** có discriminant và recipient khác nhau, nên quan hệ được diễn đạt rõ hơn. Nếu cần phân biệt những giá trị có cấu trúc trùng nhau nhưng đơn vị/ý nghĩa khác, có thể dùng **branded type** hoặc factory/value object với bất biến phù hợp.

### 12.4. Vì sao một switch tường minh không phải thất bại?

Một switch duy nhất ở **điểm lắp ghép** có thể **dễ kiểm tra hơn** nhiều factory động rải rác. Mục tiêu của refactoring không phải “không còn bất kỳ switch nào”. Đôi khi một switch exhaustive là giá trị thiết kế: người sửa thấy ngay những nơi cần bổ sung khi thêm channel.

## 13. Runtime vẫn phải kiểm tra dữ liệu cấu hình và request

**TypeScript không xác thực JSON nhận từ HTTP, file cấu hình hay environment variable.** Dòng mã sau có thể đánh lừa compiler:

~~~ts
// KHÔNG nên ép kiểu dữ liệu chưa biết để đi vòng validation:
// const command = JSON.parse(rawJson) as NotificationCommand;
~~~

Thay vào đó, tại biên phải **parse từ unknown**:

~~~ts
function parseNotificationCommand(raw: unknown): NotificationCommand {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const data = raw as Record<string, unknown>;
  const rawEvent = data.event;
  const rawTo = data.to;

  if (
    typeof rawEvent !== "object" ||
    rawEvent === null ||
    Array.isArray(rawEvent) ||
    typeof rawTo !== "object" ||
    rawTo === null ||
    Array.isArray(rawTo)
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const eventData = rawEvent as Record<string, unknown>;
  const to = rawTo as Record<string, unknown>;

  if (
    typeof eventData.orderId !== "string" ||
    typeof eventData.customerName !== "string" ||
    typeof eventData.pickupCode !== "string"
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const event: OrderReady = {
    orderId: eventData.orderId,
    customerName: eventData.customerName,
    pickupCode: eventData.pickupCode
  };
  assertValidOrderReady(event);

  if (
    data.channel === "email" &&
    typeof to.emailAddress === "string"
  ) {
    return {
      channel: "email",
      to: { emailAddress: to.emailAddress },
      event
    };
  }

  if (
    data.channel === "sms" &&
    typeof to.phoneE164 === "string"
  ) {
    return {
      channel: "sms",
      to: { phoneE164: to.phoneE164 },
      event
    };
  }

  throw new Error("UNSUPPORTED_OR_INVALID_CHANNEL");
}
~~~

Ví dụ chỉ parse **những field cần cho hai channel**; nó không thay thế schema validation đầy đủ của sản phẩm thật. Handler tiếp tục kiểm tra email/điện thoại phù hợp, còn các thông tin như identity, consent, tenant và quyền gửi phải do những thành phần có trách nhiệm bảo đảm.

### 13.1. Phân biệt cấu hình thiếu với kênh không được hỗ trợ

- **Kênh không hỗ trợ:** HTTP request yêu cầu **push** nhưng hệ thống mới hỗ trợ email/SMS.
- **Cấu hình thiếu:** code đã khai báo hỗ trợ SMS nhưng runtime không có SMS gateway/credential.
- **Cấu hình sai cặp:** SMS renderer bị lắp với EmailGateway.
- **Dữ liệu sai:** một lệnh SMS có địa chỉ email thay vì số điện thoại.

Bốn trường hợp có nguyên nhân và cách khắc phục khác nhau. Đừng dùng một fallback im lặng chung để che cả bốn; hãy **phát hiện ở đúng ranh giới**, báo lỗi có tên và quan sát được.

### 13.2. Bảo đảm tĩnh và bảo đảm runtime bổ sung nhau

**Discriminated union + mapped registry** giúp lập trình viên thấy sai sót trong code typed. **Parser + startup validation** giúp phát hiện dữ liệu hoặc cấu hình runtime sai. **Contract test và integration test** giúp kiểm tra provider thật, quyền gửi, timeout và lỗi vận hành. Không có một tầng nào tự thay thế toàn bộ các tầng còn lại.

## 14. Test phiên bản có kiểu và ghép cặp rõ ràng

### 14.1. Hai kênh nhận đúng dạng nội dung

~~~ts
import assert from "node:assert/strict";

const sentEmails: Array<{
  to: string;
  message: EmailMessage;
}> = [];
const sentSms: Array<{
  to: string;
  message: SmsMessage;
}> = [];

const fakeEmail: EmailGateway = {
  async sendEmail(to, message) {
    sentEmails.push({ to, message });
  }
};
const fakeSms: SmsGateway = {
  async sendSms(to, message) {
    sentSms.push({ to, message });
  }
};

const dispatcher = buildDispatcher(fakeEmail, fakeSms);
const ready: OrderReady = {
  orderId: "ORD-A1B2C3",
  customerName: "Lan",
  pickupCode: "4821"
};

await dispatcher.dispatch({
  channel: "email",
  to: { emailAddress: "lan@example.com" },
  event: ready
});
await dispatcher.dispatch({
  channel: "sms",
  to: { phoneE164: "+84912345678" },
  event: ready
});

assert.equal(sentEmails.length, 1);
assert.equal(sentSms.length, 1);
assert.equal(sentEmails[0].to, "lan@example.com");
assert.equal(
  sentEmails[0].message.subject,
  "Đơn ORD-A1B2C3 đã sẵn sàng"
);
assert.equal(sentSms[0].to, "+84912345678");
assert.equal(
  sentSms[0].message.text,
  "Đơn ORD-A1B2C3 sẵn sàng. Mã: 4821"
);
~~~

Các fake gateway giúp test **contract và cách ghép handler**. Chúng không gửi email/SMS thật, không kiểm tra credentials, nhà mạng hoặc khả năng gửi thành công của provider. Những phần đó cần integration/contract test riêng.

### 14.2. Test từ chối input không hợp lệ

~~~ts
assert.throws(
  () => parseNotificationCommand({
    channel: "push",
    to: { deviceToken: "TOKEN-X" },
    event: ready
  }),
  /UNSUPPORTED_OR_INVALID_CHANNEL/
);

assert.throws(
  () => parseNotificationCommand({
    channel: "sms",
    to: { emailAddress: "lan@example.com" },
    event: ready
  }),
  /UNSUPPORTED_OR_INVALID_CHANNEL/
);

await assert.rejects(
  () => dispatcher.dispatch({
    channel: "sms",
    to: { phoneE164: "not-a-phone" },
    event: ready
  }),
  /INVALID_PHONE/
);

assert.equal(sentSms.length, 1);
~~~

Phần cuối xác nhận lệnh SMS sai không đến gateway, vì lần gửi SMS hợp lệ ở test trước đã tạo đúng **một** bản ghi. Trong bộ test thật, nên khởi tạo fixture mới để mỗi test độc lập và không dựa vào thứ tự chạy giữa các file.

### 14.3. Test invariant quan trọng hơn test có bao nhiêu class

Các test nên bảo vệ:

- Email chỉ đi qua EmailGateway với EmailMessage hợp lệ.
- SMS chỉ đi qua SmsGateway với SmsMessage hợp lệ.
- Kênh thiếu hoặc payload sai không được chuyển sang kênh mặc định ngoài hợp đồng.
- Hai phương thức khác nhau có thể gửi cùng một event nhưng không nhầm địa chỉ.
- Renderer lỗi không gây lệnh gửi ở gateway.
- Provider lỗi được báo theo chính sách, không tự retry gây gửi trùng khi chưa có idempotency.

Không nên viết test phụ thuộc rằng **tên class phải chứa Email** hoặc phải có chính xác ba cây kế thừa; đó là khóa vào implementation thay vì bảo vệ hành vi.

## 15. Khi thêm kênh push, hệ thống phải thay đổi ở đâu?

Nếu có yêu cầu thật về push, ta bổ sung:

1. **PushCommand** với **channel: "push"**, **to.deviceToken** và event phù hợp.
2. **PushMessage** có hợp đồng title/body hoặc định dạng provider đã thống nhất.
3. **PushRenderer** và **PushGateway** hoặc những thành phần hiện hữu thật sự tái sử dụng được.
4. **PushNotificationHandler** chịu trách nhiệm ghép đúng renderer và transport.
5. **HandlerRegistry.push**, nhánh dispatcher và nhánh parse runtime.
6. Test lệnh push hợp lệ, sai token, lỗi renderer, lỗi gateway và các contract bảo mật.

### 15.1. Tại sao vẫn phải sửa vài nơi?

Vì **thêm khả năng mới** có thể thực sự thay đổi hợp đồng đầu vào, cấu trúc nội dung và vận hành. Không có mục tiêu “mở rộng một tính năng mà không sửa bất kỳ code nào”. Mục tiêu là các điểm thay đổi **có ý nghĩa, được compiler hoặc test chỉ ra**, thay vì thêm subclass đồng bộ và hy vọng các factory string tự nhận đúng tên.

### 15.2. Exhaustive checking là một lợi ích

Khi **NotificationCommand** có thêm PushCommand, hai lỗi xuất hiện theo ý muốn:

- **HandlerRegistry** cần entry **push** có kiểu chính xác.
- **assertNever(command)** trong default branch cho biết dispatcher chưa xử lý một biến thể mới.

Như vậy compiler giúp nhắc nhở thay đổi ở **điểm lắp ghép**, không phải tạo fallback để che một biến thể chưa được xử lý.

### 15.3. Cẩn thận với cấu hình theo tên class

Không nên chỉ thêm:

~~~yaml
# Ví dụ cấu hình thiếu bảo đảm, KHÔNG phải schema đề xuất.
channel: push
rendererClass: PushRenderer
senderClass: PushSender
~~~

rồi dynamic-import những tên trên và mặc định coi chúng tương thích. Nếu dùng plugin runtime thật, cần schema rõ, module contract, registry startup có kiểm chứng, chính sách bảo mật, khả năng rollback và test của từng plugin.

## 16. Khi cấu hình runtime và plugin động là nhu cầu thực

Có những hệ thống **thật sự phải nạp module ngoài tại runtime**, ví dụ nhiều tenant dùng provider riêng mà không thể rebuild ứng dụng mỗi lần đổi nhà cung cấp. Trong trường hợp đó, **cấu hình động không tự động là code smell**. Rủi ro được quản lý bằng hợp đồng runtime rõ.

### 16.1. Phân biệt hai loại cấu hình

| Cấu hình dữ liệu | Cấu hình cấu trúc/hành vi |
| --- | --- |
| Timeout, địa chỉ endpoint, mức retry được phép | Chọn renderer nào ghép sender nào |
| Template version, locale và thông số giá | Nạp class bằng tên string/dynamic import |
| Quy tắc cấu hình có schema, ranh giới rõ | Quyết định handler có quyền hỗ trợ channel nào |
| Có thể validate kiểu, giới hạn và default | Cần validate tính tương thích và lifecycle |

Cấu hình cấu trúc có thể cần thiết, nhưng có **chi phí kiểm chứng cao hơn**. Một thay đổi JSON có thể làm thay đổi đường thực thi mà compiler không biết.

### 16.2. Một quy trình nạp cấu hình có kiểm soát

~~~mermaid
flowchart TD
    A["Đọc cấu hình untrusted"] --> B["Parse schema + version"]
    B --> C["Kiểm tra channel, provider, quyền"]
    C --> D["Tạo adapter/renderer theo contract"]
    D --> E["Kiểm tra đầy đủ + cặp tương thích"]
    E --> F{"Startup validation đạt?"}
    F -->|Không| G["Fail fast + log cấu hình lỗi"]
    F -->|Có| H["Registry sẵn sàng phục vụ"]
~~~

Các kiểm tra quan trọng thường gồm:

- **Schema/version:** không chấp nhận field không hợp lệ hoặc kiểu sai; có migration rõ khi schema đổi.
- **Danh sách channel được cấp quyền:** không nạp class bất kỳ từ một tên user cung cấp.
- **Tính tương thích:** handler/plugin công bố chính xác message, recipient và capability nó hỗ trợ.
- **Tính đầy đủ:** mọi channel đã bật phải có implementation, credential và dependency hợp lệ.
- **Không fallback im lặng:** nếu thiếu plugin, startup hoặc request phải thất bại theo hợp đồng.
- **Observability:** version cấu hình, channel, provider và lỗi khởi tạo phải truy vết được nhưng không lộ secret.
- **Triển khai/rollback:** thay config có kiểm tra trước, canary và đường quay lui phù hợp.

### 16.3. Schema validation không tự bảo đảm mọi tương thích

Một schema có thể xác nhận **senderKey** là string trong danh sách cho phép, nhưng vẫn cho phép **formatter=email** ghép với **sender=sms** nếu hai key được kiểm tra riêng lẻ. Muốn bảo đảm tương thích, schema/validator phải kiểm tra **quan hệ giữa chúng**, hoặc registry phải được xây bằng những cặp được phép.

Một bảng tường minh như **{ email: EmailHandler, sms: SmsHandler }** thường dễ kiểm tra hơn hai bảng độc lập kiểu **rendererKey** và **senderKey**. Nếu chính sách thật cho phép một renderer dùng với nhiều transport, cần biểu diễn **ma trận tương thích** có chủ đích, không mặc định cùng string nghĩa là hợp lệ.

### 16.4. Secret và quyền plugin không phải chi tiết nhỏ

Nạp plugin động từ tên trong request hoặc config không kiểm soát có thể dẫn tới vấn đề bảo mật và phân quyền. Plugin cần được kiểm soát nguồn, version và quyền truy cập tài nguyên. Hợp đồng typed là cần nhưng chưa đủ: **độ tin cậy của mã plugin và credential** thuộc một bài toán bảo mật/triển khai riêng.

## 17. Những phương án khác ngoài typed registry

Không phải hệ thống nào cũng cần registry. Có thể chọn giải pháp dựa trên **quy mô và trục biến thiên thật**:

| Phương án | Khi phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| **Hàm thuần + switch exhaustive** | Ít biến thể, ít dependency, logic gọn | Switch tập trung, không rải ở nhiều module |
| **Composition của handler và port** | Mỗi channel có renderer/transport riêng | Kiểu phải giữ quan hệ ghép đúng |
| **Typed registry lắp ghép tường minh** | Có nhiều handler và DI cần quản lý | Không chuyển thành Record string không kiểm chứng |
| **Strategy pattern** | Thuật toán thay thế cho cùng một hợp đồng ổn định | Strategy phải tương thích thật, không chỉ chung tên method |
| **Visitor / double dispatch** | Có họ đối tượng đóng và nhiều phép xử lý hợp lý | Thêm variant có thể phải cập nhật mọi visitor |
| **Plugin runtime có schema** | Biến thể được cài bên ngoài và có vòng đời độc lập | Phải validate startup, bảo mật, version, compatibility |
| **Giữ kế thừa có giới hạn** | Framework hoặc API đã định nghĩa extension point ổn định | Test ghép cặp và chi phí thay đổi |

**Composition không phải thuốc chữa mọi thiết kế.** Nếu mỗi handler chỉ gọi một sender và không thêm quy tắc, có thể chỉ cần hàm rõ tên. Nếu một hierarchy là public API được nhiều subclass ngoài hệ thống sử dụng, việc xóa nó có thể phá hợp đồng lớn hơn lợi ích.

### 17.1. Hai biến thiên độc lập: tránh tích Descartes lớp

Giả sử có **3 loại nội dung** và **4 nhà cung cấp email**. Nếu tạo một subclass cho mọi cặp, có thể xuất hiện **12 lớp** chỉ để ghép template với provider. Composition cho phép **renderer** và **gateway adapter** thay riêng với nhau, nhưng việc ghép vẫn cần qua **hợp đồng tương thích** — ví dụ tất cả email renderer đều tạo EmailMessage mà mọi EmailGateway được phép nhận.

### 17.2. Hai biến thiên không độc lập: phải ràng buộc theo kênh

EmailMessage và SmsMessage **không phải cùng một hợp đồng** chỉ vì cùng là thông báo. Không nên ghép tùy ý tất cả renderer với tất cả sender. Đây là lý do bài dùng **HandlerRegistry gắn với discriminated union** thay cho một factory tổng quát nhận string.

## 18. Quy trình refactoring an toàn từng bước

### Bước 1. Vẽ các cây lớp và mối quan hệ phải mở rộng cùng nhau

Liệt kê các subclass theo biến thể, factory, switch, config và test. Ghi rõ mỗi khi thêm một biến thể đã phải sửa những chỗ nào. Không chỉ nhìn tên class; kiểm tra lý do thay đổi thật trong lịch sử PR.

### Bước 2. Xác định những bất biến bị che trong quan hệ ghép cặp

Ví dụ: **EmailRenderer tạo EmailMessage**, **SmsSender chỉ nhận SmsMessage**; email có subject/body còn SMS có text. Viết bất biến dưới dạng hợp đồng thay vì tên file tương ứng.

### Bước 3. Tạo characterization test cho hành vi hiện tại

Ghi đầu ra, lỗi, sự kiện đã gửi và chính sách fallback hiện tại. Nếu fallback là bug, xác nhận yêu cầu rồi tạo test mục tiêu **không fallback sai kênh**; không coi bug là hành vi phải giữ lâu dài.

### Bước 4. Tách trục biến thiên có trách nhiệm độc lập

Phân biệt **domain event**, **renderer**, **transport**, **application dispatch**. Đưa chi tiết SMTP/SMS SDK về adapter; không kéo hạ tầng vào event/entity.

### Bước 5. Tạo hợp đồng riêng cho mỗi loại payload

Dùng union phân biệt theo channel, Message type và Handler input/output phù hợp. Nếu có nhiều kênh, dùng mapped registry hoặc một factory exhaustive để kiểm tra đầy đủ.

### Bước 6. Lắp ghép tại một composition root tường minh

Tạo handler bằng dependency injection hoặc hàm build có type. Không dùng string tên class tự do để thay một cặp đã biết. Nếu config runtime thật, parse/schema/validate và fail fast trước khi phục vụ request.

### Bước 7. Chuyển từng caller và giữ tương thích có kế hoạch

Di chuyển một kênh trước, chạy test/contract test, rồi di chuyển kênh tiếp theo. Nếu API cũ là public, giữ adapter/deprecation tới thời điểm hợp lệ. Không xóa cùng lúc toàn bộ subclass khi còn consumer ngoài.

### Bước 8. Kiểm tra trường hợp cấu hình sai và phiên bản mới

Thử thiếu handler, ghép nhầm, payload sai, channel không hỗ trợ, provider lỗi, config đổi khi đang chạy. Kiểm tra hệ thống **từ chối đúng** thay vì chạy một default không được yêu cầu.

### Bước 9. Đánh giá bằng một thay đổi tính năng thật

Ví dụ thêm một phiên bản template SMS hoặc đổi nhà cung cấp email. Người sửa có biết **đúng chỗ** cần chỉnh? Có thể thay adapter email mà không đụng SMS không? Có còn trường hợp ghép sai mà compiler/runtime không phát hiện không?

## 19. Test bảo đảm cấu hình và hợp đồng ghép cặp

### 19.1. Ma trận test tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| Email request hợp lệ | EmailRenderer và EmailGateway xử lý, không gọi SMS |
| SMS request hợp lệ | SmsRenderer và SmsGateway xử lý, không gọi email |
| SMS request có emailAddress thay phoneE164 | Parser từ chối |
| Channel mới chưa khai báo | Parser từ chối hoặc compile-time cảnh báo khi thêm union |
| Thiếu handler đã bật | Startup/build thất bại, không fallback âm thầm |
| Renderer trả message rỗng | Handler từ chối trước khi gọi gateway |
| Provider thất bại | Lỗi có tên, retry theo chính sách, không gửi bừa qua kênh khác |
| Cấu hình thay version | Schema migration/compatibility được kiểm tra |
| Caller cũ trong thời kỳ migration | Adapter tương thích giữ hợp đồng đã cam kết |
| Hai channel dùng cùng event | Không lẫn địa chỉ, payload hoặc trạng thái tạm |

### 19.2. Contract test cho adapter

Unit test handler chỉ chứng minh handler gọi đúng interface. Để biết provider nhận payload đúng, cần contract/integration test với adapter thật hoặc môi trường thử của provider. Với email/SMS, cần quan tâm **giới hạn kích thước, Unicode, escaping, lỗi mạng, timeout, rate limit, gửi lặp** và những yêu cầu pháp lý/quyền gửi tương ứng.

### 19.3. Test xây dựng registry

Nếu registry được lắp trong code, **type-check với strict** bảo vệ một phần, còn integration test startup xác nhận dependency injection, credentials, decorator và provider được cấu hình đúng. Nếu registry nạp từ JSON, cần **runtime test có cấu hình cố ý sai**: thiếu entry, duplicate key, sai channel/provider, schema cũ và secret không có.

### 19.4. Test thay đổi biến thể thay vì test số class

Thử một thay đổi nhỏ như đổi **SMS text** nhưng không đổi email; rồi thử đổi SMS provider mà renderer vẫn giữ nguyên. Đây là bằng chứng về **trục biến thiên được tách hợp lý**. Việc ít subclass hơn chưa chứng minh chất lượng nếu mọi thay đổi vẫn phải sửa một generic dispatcher khổng lồ.

## 20. Liên hệ với các code smell trong học phần

| Code smell | Quan hệ với phân cấp song song và cấu hình ngầm | Cần xác minh |
| --- | --- | --- |
| **Long Method** | Một generic dispatcher nhiều branch và option flag thay thế toàn bộ subclass | Có thể tách handler có trách nhiệm rõ không? |
| **Large Class** | Một **UniversalNotificationEngine** chứa template, SMTP, SMS, push và policy | Các trục thay đổi có độc lập và cần các owner riêng không? |
| **Duplicate Code** | Nhiều factory switch lặp lựa chọn channel và logic ghép cặp | Có thể có một nơi lắp ghép bảo đảm cùng quy tắc không? |
| **Feature Envy** | Dispatcher đọc sâu field riêng của renderer/sender để tự quyết định | Có nên chuyển quyết định về handler có hợp đồng phù hợp không? |
| **Shotgun Surgery** | Thêm push buộc sửa nhiều cây lớp/factory/config không mang trách nhiệm độc lập | Những chỗ sửa là yêu cầu thật hay lặp cơ học? |

Đây còn có thể liên hệ với **Speculative Generality** khi nhóm xây plugin engine cho channel chưa tồn tại, **Middle Man** khi nhiều factory chỉ chuyển tiếp, **Inappropriate Intimacy** khi module biết tên class/field nội bộ của module khác, và **Data Class** khi một config object nhiều field optional thay thế hành vi có kiểu. Các smell liên quan không tự quyết định một kỹ thuật duy nhất; cần xét trách nhiệm và tác động.

### 20.1. Trùng lặp có chủ đích không phải lỗi tự thân

EmailHandler và SmsHandler có thể cùng kiểm tra địa chỉ rồi gọi gateway, nhìn giống nhau về hình thức nhưng **quy tắc khác nhau**. Ép chúng vào **GenericHandler(channel, formatterKey, senderKey, options)** có thể tạo cấu hình ngầm khó kiểm thử. Chỉ trích xuất quy tắc chung khi có **tri thức nghiệp vụ thực sự chung**, không vì hai method có cùng ba dòng.

### 20.2. Cấu hình ngầm có thể làm mất nơi chịu trách nhiệm

Nếu việc chọn provider nằm rải rác giữa YAML, environment, reflection và fallback runtime, người sửa khó biết **ai đã quyết định SMS dùng cổng nào**. Một composition root tường minh hoặc một configuration validator có owner rõ giúp thay đổi an toàn hơn, ngay cả khi tổng số dòng không giảm.

## 21. Đo hiệu quả refactoring bằng bằng chứng

| Chỉ số hoặc quan sát | Có thể cho biết gì? | Giới hạn |
| --- | --- | --- |
| Số subclass phải thêm cùng biến thể | Mức độ song song giữa các hệ | Một số class mới phục vụ trách nhiệm thật |
| Số factory/switch cùng quyết định channel | Quy tắc ghép cặp có phân tán không? | Một switch exhaustive tập trung có thể tốt |
| Số key string dùng điều hướng runtime | Nguy cơ lỗi typo, thiếu schema hoặc fallback | String có schema vẫn có thể an toàn |
| Số field optional và kiểu any | Có trạng thái vô nghĩa lọt qua compiler không? | Optional hợp lệ nếu biểu đạt trạng thái thật |
| Số lỗi do sai mapping config | Có bằng chứng cấu hình ngầm gây lỗi? | Còn phụ thuộc test và vận hành |
| Số file sửa khi thêm channel | Chi phí mở rộng đã giảm có ý nghĩa chưa? | Thêm tính năng thật vẫn cần nhiều hợp đồng |
| Lỗi type-check khi quên variant | Compiler có nhắc thay đổi cần thiết không? | Runtime JSON vẫn cần validation |
| Thời gian tìm nơi lắp ghép | Owner và cấu hình có rõ không? | Phụ thuộc công cụ và kinh nghiệm nhóm |
| Integration failures và startup errors | Cấu hình sai được phát hiện sớm hơn chưa? | Fail fast cần hệ thống quan sát phù hợp |
| Test contract theo kênh | Có phát hiện ghép sai hoặc gửi sai không? | Test fake không chứng minh provider thật |

Không có ngưỡng “trên hai hierarchy phải chuyển sang config” hoặc “dưới năm channel phải dùng switch”. **Đặc tính thay đổi và khả năng kiểm chứng** quan trọng hơn số lượng lớp. Một hệ thống có ít class nhưng cấu hình string khó truy dấu có thể đắt đỏ hơn hệ thống có nhiều class nhưng hợp đồng rõ.

## 22. Những sai lầm thường gặp

**“Cứ có hai hệ phân cấp cùng tên biến thể là code smell.”** Không đủ. Phải chứng minh chúng buộc thay đổi đồng thời và quan hệ ghép cặp tạo chi phí thật.

**“Thay kế thừa bằng composition thì mọi cặp đều ghép được.”** Không. Các trục biến thiên có thể độc lập một phần; email message không mặc nhiên gửi được qua SMS gateway.

**“Record<string, any> linh hoạt nên dễ mở rộng hơn.”** Có thể đánh mất hợp đồng và kiểm tra kiểu. Với tập channel hữu hạn, mapped type và exhaustive handling thường rõ hơn.

**“TypeScript đã khai báo union nên JSON chắc chắn đúng.”** Không. Type bị xóa ở runtime; dữ liệu ngoài phải được parse và validate.

**“Cấu hình sai cứ fallback email để không gián đoạn dịch vụ.”** Có thể gửi sai kênh, sai recipient hoặc vi phạm consent. Fallback chỉ hợp lý nếu có chính sách rõ và test.

**“Đã có interface nên mọi provider tương thích.”** Không. Interface quá rộng với field optional hoặc ép kiểu có thể che payload không tương thích.

**“Không còn switch nghĩa là thiết kế sạch hơn.”** Không chắc. Một switch exhaustive có thể an toàn và dễ kiểm tra hơn nhiều lookup bằng chuỗi ở runtime.

**“Plugin engine luôn tốt hơn sửa code khi thêm channel.”** Chỉ đúng khi plugin động là nhu cầu thật và có cơ chế validate, version, bảo mật, vận hành tương xứng.

**“Giảm số class đồng nghĩa giảm chi phí bảo trì.”** Không nếu thay bằng config khó hiểu, nhiều mode hoặc một engine quá lớn.

**“Type-check xanh nghĩa là provider hoạt động đúng.”** Không. Credentials, mạng, quota, API version, idempotency và permission phải kiểm chứng ở ranh giới thực.

## 23. Bài tập tình huống và gợi ý lời giải

### Bài 1. Hai cây lớp luôn phải thêm cùng nhau

Module có **PdfReport**, **CsvReport**, **HtmlReport** và bên cạnh là **PdfRenderer**, **CsvRenderer**, **HtmlRenderer**. Mỗi lần thêm một định dạng phải tạo hai subclass và sửa hai factory.

**Gợi ý:** Đây là ứng viên Parallel Inheritance Hierarchies. Kiểm tra Report có thật sự sở hữu trạng thái/identity riêng hay chỉ mã hóa định dạng. Có thể dùng yêu cầu xuất báo cáo cộng với **renderer có hợp đồng** tại một điểm chọn rõ. Không nên xây config runtime nếu định dạng là tập đóng và thay đổi hiếm.

### Bài 2. Config bị ghép sai cặp

~~~yaml
channel: sms
formatterKey: email
senderKey: sms
~~~

**Gợi ý:** Validator kiểm tra từng key có tồn tại vẫn chưa đủ. Phải kiểm tra **cặp hợp lệ**, hoặc lắp trực tiếp SmsHandler nhận SmsRenderer và SmsGateway được type-check. Không dùng fallback sang email để giấu lỗi.

### Bài 3. Một formatter dùng được cho hai provider

EmailRenderer tạo **EmailMessage**; hai nhà cung cấp email **A** và **B** đều nhận cùng hợp đồng. Có cần tạo **EmailRendererForA** và **EmailRendererForB** không?

**Gợi ý:** Chưa chắc. Nếu nội dung không phụ thuộc provider, renderer và email gateway có thể thay độc lập; composition giúp tránh hai cây subclass phải mở rộng song song. Nếu provider có ràng buộc thực về template, cần adapter hoặc version contract phù hợp.

### Bài 4. Registry thiếu biến thể

Nhóm thêm **PushCommand** vào union nhưng quên đưa push vào dispatcher và điểm lắp ghép.

**Gợi ý:** Dùng **HandlerRegistry mapped type** buộc có key push, và **assertNever** buộc xử lý union exhaustive. Bổ sung parser runtime, test và adapter push. Compile-time không tự phát hiện JSON config runtime thiếu nếu chưa parse/validate.

### Bài 5. Cấu hình nhiều field optional

Một **NotificationConfig** chứa **emailSubject?**, **smsText?**, **pushTitle?**, **smtpHost?**, **smsEndpoint?**, **deviceToken?** và **mode?: string**.

**Gợi ý:** Có nhiều trạng thái không hợp lệ như mode SMS nhưng chỉ có smtpHost. Tách hợp đồng theo channel bằng discriminated union và validator ở biên; giữ thông số provider ở adapter/config thích hợp. Không nhét toàn bộ dữ liệu cấu hình vào một engine với nhiều **if (mode)**.

### Bài 6. Plugin thật được nạp lúc runtime

Một SaaS cho tenant cài provider riêng mà không rebuild dịch vụ. Đội ngũ muốn dùng file JSON ghi tên module và channel.

**Gợi ý:** Runtime config có thể là nhu cầu thật. Cần allowlist/nguồn module tin cậy, schema/version, capability declaration, startup validation, quyền secret, contract test, observability và rollback. Không tự động coi mọi plugin runtime là sai, nhưng phải trả được chi phí kiểm chứng thay cho compiler.

### Bài 7. Hai subclass giống nhau nhưng policy khác

Email cho thông báo giao hàng và email marketing đều render subject/body; một người muốn dùng chung GenericEmailHandler với một cờ **isMarketing**.

**Gợi ý:** Kiểm tra mục đích và chính sách consent, retry, unsubscribe, audit của từng trường hợp. Cùng shape dữ liệu không đồng nghĩa cùng quy tắc. Nếu khác lý do thay đổi, tách policy/use case có thể rõ hơn dù cùng một EmailGateway.

### Bài 8. Test đều xanh nhưng production lỗi

Unit test EmailHandler/SmsHandler đạt, nhưng runtime nạp cấu hình **SMS_PROVIDER=smtp** và ứng dụng khởi động thành công.

**Gợi ý:** TypeScript không kiểm tra biến môi trường. Phải parse và validate tại startup, từ chối provider không tương thích, rồi integration test composition root/DI bằng cấu hình thật. Có thể fail fast trước khi phục vụ request.

### Bài 9. Rủi ro phá public API

Các subclass **EmailNotification** và **SmsNotification** được khách hàng SDK kế thừa. Nhóm muốn thay tất cả bằng union type và xóa class ngay.

**Gợi ý:** Dù thiết kế mới tốt hơn, xóa class là breaking change. Lập kế hoạch versioning, adapter/deprecation, contract test và migration; không coi nội dung trong repo là toàn bộ consumer. Có thể cải thiện lắp ghép nội bộ trước khi gỡ API public.

### Bài 10. Chọn giải pháp nhỏ nhất

Một công cụ nội bộ có đúng hai định dạng export, mỗi định dạng chỉ cần một hàm và chưa có plugin. Nhóm đề xuất **PluginRegistry + AbstractFactory + dynamic loading**.

**Gợi ý:** Có thể dùng **hai hàm thuần + switch exhaustive** với test, ít điều hướng hơn và dễ type-check. Chỉ thêm registry/DI khi nhu cầu thật về dependency hoặc mở rộng xuất hiện. Đừng thay Parallel Inheritance Hierarchies bằng **Speculative Generality**.

## 24. Checklist review trước khi thay các phân cấp song song

1. **Những hệ phân cấp nào phải thay đổi cùng nhau?** Có bằng chứng lịch sử PR/feature không?
2. **Các trục biến thiên có độc lập thật không?** Renderer và transport thay riêng ở mức hợp đồng nào?
3. **Quan hệ ghép cặp được định nghĩa ở đâu?** Trong type, ở một composition root hay rải rác theo tên string?
4. **Có những trạng thái không hợp lệ nào?** EmailMessage thiếu body, SMS có emailAddress, key không tồn tại?
5. **Compiler sẽ giúp phát hiện lỗi nào?** Union, mapped registry, exhaustiveness, strictFunctionTypes?
6. **Runtime phải kiểm tra gì?** JSON, env, plugin, credential, schema/version và capability?
7. **Fallback có hợp đồng rõ không?** Hay đang âm thầm đổi channel khi cấu hình lỗi?
8. **Tầng domain có bị kéo vào SDK/hạ tầng không?** Ai là owner của render, send, dispatch?
9. **Public consumer có bị ảnh hưởng không?** Có lộ trình migration và test compatibility không?
10. **Test có chống ghép sai cặp và lỗi cấu hình không?** Hay chỉ kiểm tra từng lớp riêng lẻ?
11. **Hiệu năng và vận hành có được quan sát không?** Startup fail, p95, retry, lỗi provider, gửi trùng?
12. **Phương án mới có thật sự đơn giản hơn không?** Hay thay class hữu hình bằng string/any và một engine lớn?

Nếu vẫn không thể chỉ ra **ai bảo vệ tính tương thích và đâu là điểm ghép cặp**, đừng xóa hệ kế thừa vội. Hãy làm rõ bất biến và contract trước, rồi mới chọn kỹ thuật refactoring.

## 25. Tổng kết

**Parallel Inheritance Hierarchies** là dấu hiệu các họ lớp phải mở rộng cùng một biến thể, khiến coupling và chi phí thay đổi tăng. Composition, strategy hoặc typed registry có thể giảm sự phát triển song song, **nhưng chỉ khi chúng giữ quan hệ tương thích giữa dữ liệu, renderer và transport rõ ràng**.

Việc bỏ subclass rồi dùng **string key, Record<string, any>, bảng chọn độc lập và fallback im lặng** có thể làm thiết kế khó kiểm tra hơn: những lỗi trước đây có thể nhận ra từ type hoặc cấu trúc nay chỉ lộ ra khi runtime chạy đúng nhánh. Với tập biến thể hữu hạn, hãy ưu tiên **discriminated union, handler theo từng kênh, composition root tường minh, exhaustive checking và test ghép cặp**. Với plugin runtime thật, cần **schema/version, validation, security, startup fail-fast và contract test**.

Mục tiêu của refactoring không phải có ít cây lớp nhất hay không còn switch. Mục tiêu là **mỗi biến thể có chủ sở hữu, các cặp không tương thích không được ghép âm thầm, lỗi cấu hình được phát hiện sớm, và người bảo trì biết chính xác nơi cần đổi khi yêu cầu mới xuất hiện** — không thay một cấu trúc song song dễ nhìn bằng một cơ chế ngầm khó hiểu hơn.
