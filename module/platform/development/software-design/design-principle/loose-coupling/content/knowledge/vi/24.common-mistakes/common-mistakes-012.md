# Trừu tượng hóa sớm cho những khả năng thay đổi chưa có căn cứ

Khi thiết kế một module, rất dễ hình dung nhiều khả năng tương lai: ngày mai có thể thêm nhà cung cấp thứ hai, đổi database, chạy trên cloud khác, hỗ trợ nhiều định dạng hoặc cho phép khách hàng tự cài plugin. Để chuẩn bị, nhóm tạo interface tổng quát, factory, registry, strategy, configuration và nhiều lớp adapter ngay từ đầu. Nhưng nếu những biến thể đó chưa xuất hiện và chưa có yêu cầu cụ thể, phần lớn thiết kế đang phục vụ giả định hơn là nhu cầu thực tế.

**Trừu tượng hóa sớm (premature abstraction)** là việc tạo một hợp đồng hoặc cơ chế mở rộng trước khi có đủ bằng chứng về những hành vi cần được giữ ổn định và những điểm thực sự cần biến đổi. Kết quả thường là API phức tạp, nhiều tham số tùy chọn, nhiều nhánh cấu hình và khó hiểu hơn implementation trực tiếp. Khi yêu cầu thật xuất hiện, abstraction ban đầu có thể không khớp và nhóm phải sửa cả interface lẫn các implementation giả định.

Trong thiết kế liên kết lỏng, abstraction có giá trị khi nó bảo vệ một ranh giới cộng tác có thật: consumer cần một capability ổn định, provider có thể thay đổi phía sau hợp đồng, hoặc một quyết định có owner rõ ràng. Không phải mọi đoạn code có thể thay đổi đều cần interface riêng. Cần phân biệt thay đổi đã quan sát được với thay đổi chỉ có thể tưởng tượng, rồi chọn mức thiết kế tương xứng.

## 1. Vì sao trừu tượng hóa sớm làm tăng coupling?

Một abstraction được tạo ra để giảm phụ thuộc vào chi tiết. Nhưng abstraction dựa trên giả định sai có thể tạo thêm một loại phụ thuộc: mọi consumer và implementation phải tuân theo mô hình tổng quát mà nhóm đã dự đoán.

Ví dụ, ứng dụng hiện chỉ xuất báo cáo CSV. Nhóm dự đoán tương lai có thể xuất PDF, JSON, Excel hoặc gửi báo cáo qua email nên tạo một framework:

~~~ts
interface ExportContext {
  locale?: string;
  timezone?: string;
  compression?: "none" | "gzip" | "zip";
  encryptionKey?: string;
  pageSize?: "A4" | "Letter";
  delimiter?: string;
  includeMetadata?: boolean;
}

interface ExportStrategy<TOptions = unknown> {
  supports(format: string): boolean;
  validate(options: TOptions): void;
  export(data: ReportData, options: TOptions): Promise<Uint8Array>;
}

class ExportRegistry {
  private strategies: ExportStrategy[] = [];

  register(strategy: ExportStrategy): void {
    this.strategies.push(strategy);
  }

  resolve(format: string): ExportStrategy {
    const strategy = this.strategies.find(item => item.supports(format));
    if (!strategy) {
      throw new Error("Unsupported format");
    }
    return strategy;
  }
}
~~~

Đối với yêu cầu hiện tại, code có thể chỉ cần:

~~~ts
async function exportCsv(report: ReportData): Promise<string> {
  const rows = report.rows.map(row =>
    [row.name, row.quantity, row.totalMinor].join(",")
  );

  return [report.headers.join(","), ...rows].join("\n");
}
~~~

Framework tổng quát buộc người đọc hiểu registry, strategy, generic options và quy tắc resolve dù chỉ có một định dạng. Một số trường cấu hình không có consumer. Khi PDF thật sự xuất hiện, nhóm có thể phát hiện PDF cần pagination, font embedding và layout model hoàn toàn khác CSV; abstraction chung ban đầu không còn phù hợp.

Các chi phí thường gặp:

- **Chi phí đọc hiểu:** phải lần qua nhiều lớp để biết hành vi thực sự.
- **Chi phí thay đổi:** thêm một tính năng cần sửa interface chung và nhiều implementation.
- **Chi phí kiểm thử:** phải test nhiều tổ hợp option và implementation giả định.
- **Chi phí phối hợp:** các nhóm phải thống nhất abstraction trước khi có nhu cầu thật.
- **Chi phí tương thích:** một API quá rộng khó đổi vì đã có nhiều consumer.
- **Chi phí quyết định:** nhóm dành thời gian chọn framework và extension point thay vì hoàn thành use case.

Abstraction không tự động làm coupling thấp. Một interface rộng, không ổn định hoặc chứa quá nhiều giả định có thể làm consumer phụ thuộc vào một hợp đồng khó thay đổi hơn implementation nhỏ ban đầu.

## 2. Phân biệt khả năng thay đổi có căn cứ và khả năng thay đổi tưởng tượng

Mọi thiết kế đều có thể tưởng tượng ra nhiều tương lai. Điều quan trọng là đánh giá bằng chứng cho từng biến thể.

Có thể phân nhóm:

| Mức bằng chứng | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Đã có yêu cầu và consumer | Hai provider đang được hỗ trợ trong production | Định nghĩa contract theo capability chung thực tế |
| Đã có roadmap được cam kết | Nhà cung cấp thứ hai có thời điểm triển khai và yêu cầu rõ | Thiết kế seam cần thiết, xác nhận bằng use case cụ thể |
| Có biến thể lặp lại trong code hiện tại | Ba quy trình có cùng quy tắc nhưng khác nguồn dữ liệu | Điều tra abstraction hoặc refactor sau khi hiểu khác biệt |
| Chỉ là khả năng có thể xảy ra | “Có thể một ngày nào đó chuyển database” | Ghi nhận giả định, chưa xây framework |
| Không có consumer hoặc owner | Interface không được gọi hoặc không có implementation thực | Xem xét loại bỏ |

Không phải mọi quyết định cần chờ đến khi có hai implementation. Một ranh giới tích hợp với nhà cung cấp bên ngoài có thể đáng được bọc ngay từ đầu vì SDK đã là dependency biến động, có credential, lỗi và vòng đời riêng. Nhưng contract vẫn nên dựa trên thao tác ứng dụng thực sự cần, không dự đoán toàn bộ nhà cung cấp tương lai.

### Một câu hỏi kiểm tra hữu ích

Hãy hỏi: **Nếu biến thể giả định không bao giờ xuất hiện, abstraction này vẫn tạo ra giá trị cụ thể nào hôm nay?**

Nếu câu trả lời là:
- Bảo vệ domain khỏi SDK hiện tại.
- Giới hạn quyền truy cập dữ liệu.
- Cho phép kiểm thử use case bằng fake.
- Định nghĩa ownership và semantics cần thiết.
- Cô lập một điểm thay đổi đã xảy ra thường xuyên.

Thì abstraction có căn cứ hiện tại.

Nếu câu trả lời chỉ là:
- “Sau này có thể cần.”
- “Framework nào cũng nên có interface.”
- “Làm generic từ đầu sẽ chuyên nghiệp hơn.”
- “Có thể khách hàng muốn plugin.”
- “Nếu đổi cloud thì đỡ phải sửa.”

Thì nên giữ giả định ở mức ghi chú hoặc quyết định kiến trúc cần xem xét lại, chưa cần xây cơ chế tổng quát.

## 3. Không nhầm abstraction với một interface

Interface chỉ là một hình thức biểu đạt. Abstraction là mô hình hóa một capability hoặc hợp đồng để consumer không phải biết chi tiết triển khai.

Có thể có interface nhưng không có abstraction hữu ích:

~~~ts
interface UserManager {
  createUser(data: CreateUserDto): Promise<UserEntity>;
  updateUser(id: string, data: UpdateUserDto): Promise<UserEntity>;
  deleteUser(id: string): Promise<void>;
  getUser(id: string): Promise<UserEntity>;
}
~~~

Nếu UserManager chỉ chuyển tiếp nguyên vẹn sang UserRepository, trả ORM entity và lộ mọi thao tác CRUD, consumer vẫn phụ thuộc vào mô hình persistence. Interface chỉ thêm một lớp gián tiếp.

Một abstraction có ý nghĩa mô tả nhu cầu cụ thể:

~~~ts
type CustomerEligibility = Readonly<{
  customerId: string;
  canPlaceOrder: boolean;
  reason?: "inactive" | "blocked";
}>;

interface CustomerEligibilityQuery {
  check(customerId: string): Promise<CustomerEligibility>;
}
~~~

Consumer cần biết khách hàng có đủ điều kiện đặt đơn không, chứ không cần lấy toàn bộ UserEntity và tự diễn giải trạng thái. Contract này phản ánh một capability có ngữ nghĩa nghiệp vụ.

Không nên tạo interface cho mọi class chỉ để có thể mock. Nếu một class là implementation nội bộ, không phải ranh giới thay đổi hoặc cộng tác, có thể kiểm thử nó trực tiếp. Dùng fake tại boundary có ý nghĩa thay vì mock mọi method trong codebase.

## 4. Ví dụ: tạo nhiều tầng repository trước khi có nhu cầu

Giả sử một ứng dụng nhỏ lưu cấu hình thông báo trong một database. Nhóm dự đoán có thể đổi từ PostgreSQL sang MongoDB hoặc file, nên tạo một chuỗi:

~~~text
NotificationService
        |
INotificationStore
        |
NotificationStoreFactory
        |
StorageProviderRegistry
        |
StorageAdapter
        |
PostgresNotificationRepository
~~~

Nếu chỉ có một cách lưu trữ và không có yêu cầu thay thế, nhiều tầng này có thể làm luồng đọc/ghi khó theo dõi.

Một implementation đơn giản có thể là:

~~~ts
class NotificationSettingsService {
  constructor(private readonly repository: NotificationSettingsRepository) {}

  async update(
    userId: string,
    settings: NotificationSettings
  ): Promise<void> {
    await this.repository.save(userId, settings);
  }
}
~~~

Ở đây NotificationSettingsRepository có thể đã là một ranh giới có ý nghĩa nếu nó thuộc application layer và implementation database nằm trong infrastructure. Không cần thêm Factory, Registry và Provider abstraction nếu chưa có consumer hoặc biến thể nào cần chúng.

Khi yêu cầu thay đổi thật xuất hiện, hãy quan sát nó:
- Nếu chỉ cần đổi driver nhưng semantics lưu trữ không đổi, có thể thêm implementation cho repository hiện tại.
- Nếu cần lưu đồng thời vào nhiều nguồn, cần xác định consistency và failure semantics trước khi tạo composite store.
- Nếu cần chuyển dữ liệu sang file offline, có thể đây là một use case export/import riêng, không phải một storage provider thay thế.

Không nên giả định mọi phương án lưu trữ đều có cùng semantics chỉ vì chúng có thể đọc và ghi dữ liệu.

## 5. Trừu tượng hóa dựa trên hành vi chung, không dựa trên tên gọi giống nhau

Hai class có method cùng tên chưa chắc có cùng hợp đồng. Ngược lại, hai implementation có API khác nhau vẫn có thể cung cấp cùng capability cho consumer.

Ví dụ:
- Provider A hỗ trợ authorize và trả kết quả ngay.
- Provider B chỉ tạo payment intent, sau đó gửi webhook.
- Cả hai có thể phục vụ use case thanh toán, nhưng semantics về trạng thái, timeout và hoàn tất khác nhau.

Một abstraction tốt không cố làm cho API của hai SDK giống nhau. Nó biểu đạt hành vi mà ứng dụng thực sự có thể dựa vào:

~~~ts
type AuthorizationOutcome =
  | { status: "authorized"; paymentId: string }
  | { status: "declined"; reason: string }
  | { status: "pending"; operationId: string };

interface PaymentAuthorization {
  authorize(command: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<AuthorizationOutcome>;
}
~~~

Nếu một provider không thể trả kết quả cuối cùng ngay, adapter của nó có thể trả pending và workflow theo dõi kết quả sau. Không nên giả vờ cả hai provider đều đồng bộ chỉ để interface đơn giản.

Hãy trừu tượng hóa phần hành vi thực sự chung, giữ khác biệt có ý nghĩa trong kết quả hoặc capability riêng. Nếu hai implementation chỉ giống nhau về tên nhưng không có cùng semantics, ép chúng vào một interface có thể tạo contract sai.

## 6. Dùng nguyên tắc YAGNI mà không bỏ qua thiết kế ranh giới

YAGNI (You Aren't Gonna Need It) nhắc rằng không nên xây chức năng chỉ vì có thể cần trong tương lai. Nó không có nghĩa bỏ qua thiết kế hoặc viết code không thể thay đổi.

Áp dụng thực tế:
- Làm rõ yêu cầu hiện tại và các invariant cần bảo vệ.
- Giữ implementation nhỏ trong phạm vi trách nhiệm.
- Đặt ranh giới ở nơi đã có dependency bên ngoài hoặc owner khác.
- Không tạo extension point nếu chưa có use case.
- Ghi lại giả định tương lai thay vì triển khai chúng thành framework.
- Khi có biến thể thật, refactor dựa trên hành vi và khác biệt đã quan sát.

YAGNI cần đi cùng khả năng refactor. Nếu code khó thay đổi vì dependency bị hard-code, có thể tiêm dependency hoặc thêm adapter tại ranh giới hiện tại. Nhưng không cần tạo hệ thống plugin tổng quát nếu chỉ có một provider.

## 7. Khi nào nên tạo abstraction ngay từ đầu?

Có những trường hợp abstraction sớm là hợp lý vì ranh giới đã tồn tại ngay cả khi mới có một implementation.

### Dependency thuộc bên thứ ba

SDK, database driver, payment provider hoặc cloud client có vòng đời, kiểu lỗi và API riêng. Bọc chúng bằng adapter theo capability ứng dụng giúp chi tiết bên ngoài không lan vào domain/application.

### Ranh giới module và quyền sở hữu

Một module cần công bố contract cho consumer khác. Hợp đồng phải làm rõ dữ liệu, hành vi và quyền được phép. Không cần đợi có hai implementation mới bảo vệ được ownership.

### Kiểm thử một dependency không kiểm soát

Nếu use case phụ thuộc mạng, clock, filesystem hoặc provider không ổn định, một port hẹp có thể tạo seam để kiểm thử failure path. Lý do là nhu cầu kiểm thử và kiểm soát dependency hiện hữu, không phải giả định tương lai.

### Nhiều consumer cần cùng semantics

Nếu một capability đã được nhiều consumer dùng, contract có thể bảo vệ semantics chung và quản lý compatibility.

### Biến thể đã được cam kết

Nếu có hai provider hoặc hai chế độ hoạt động đang được triển khai song song, abstraction có thể cần thiết ngay. Tuy nhiên, contract cần dựa trên behavior đã được xác định cho cả hai.

Tóm lại, có thể tạo abstraction với một implementation khi abstraction giải quyết một vấn đề hiện tại: ownership, boundary, test seam, dependency direction hoặc contract stability. Số lượng implementation không phải tiêu chí duy nhất.

## 8. Dấu hiệu abstraction đang đi trước bằng chứng

Các dấu hiệu sau cho thấy cần xem xét lại thiết kế:

- Interface có một implementation duy nhất và không bảo vệ boundary nào rõ ràng.
- Nhiều method hoặc option chưa có consumer.
- Có nhiều class Abstract..., Base..., Generic... nhưng ít behavior dùng chung.
- Factory chọn giữa các strategy nhưng chỉ một strategy được đăng ký.
- Registry, plugin loader hoặc reflection được xây trước khi có plugin thật.
- Interface có nhiều tham số tùy chọn để phục vụ các tương lai khác nhau.
- Consumer phải truyền cấu hình mà nó không hiểu.
- Thêm một biến thể cần sửa nhiều lớp abstraction hơn implementation.
- Test phải dựng nhiều fake và fixture để xác minh một hành vi đơn giản.
- Nhóm thường xuyên tranh luận cách thiết kế cho use case chưa có kế hoạch.
- Abstraction được giữ lại chỉ vì “đã đầu tư công sức”.

Một implementation duy nhất không tự chứng minh abstraction là thừa. Adapter bọc SDK hoặc port của application có thể có một implementation nhưng vẫn bảo vệ ranh giới thật. Cần hỏi abstraction đang giải quyết vấn đề gì, ai sở hữu nó và consumer nào dựa vào hợp đồng đó.

## 9. Chi phí của một abstraction không được nhìn thấy ngay

Chi phí không chỉ là số file tăng thêm. Một abstraction tạo ra cam kết và có thể khiến thay đổi sau này khó hơn.

### Chi phí thiết kế và hiểu biết

Người đọc phải hiểu interface, implementation, factory, registration và configuration. Nếu các lớp không làm rõ ownership hoặc semantics, chúng tăng cognitive load.

### Chi phí tương thích

Một interface được nhiều consumer sử dụng trở thành hợp đồng cần versioning và migration. Nếu nó được thiết kế từ giả định chưa kiểm chứng, nhóm phải duy trì những lựa chọn không còn phù hợp.

### Chi phí biến thể

Một API tổng quát thường có nhiều option và trạng thái. Số tổ hợp có thể tăng nhanh, làm test matrix lớn.

### Chi phí phối hợp

Các nhóm phải thống nhất mô hình tổng quát trước khi biết use case thực tế. Quyết định có thể chậm vì cố giải quyết mọi khả năng cùng lúc.

### Chi phí chuyển đổi

Khi abstraction không phù hợp, thay nó có thể khó hơn sửa implementation trực tiếp vì consumer đã phụ thuộc vào API chung.

Một phép cân nhắc đơn giản:

\[
\text{Giá trị abstraction}
=
\text{chi phí thay đổi được tránh}
-
\text{chi phí tạo và duy trì abstraction}
\]

Đây không phải công thức đo chính xác. Nó nhắc nhóm tính cả lợi ích hiện tại và chi phí dài hạn, thay vì coi thêm interface luôn là cải tiến.

## 10. Không nhầm trùng lặp code với trùng lặp kiến thức

Hai đoạn code giống nhau chưa chắc phải được hợp nhất. Nếu chúng thuộc hai chính sách nghiệp vụ khác nhau và có khả năng thay đổi độc lập, gộp chúng có thể tạo coupling.

Ví dụ, hai module có hàm kiểm tra ngưỡng:
- Fraud kiểm tra số lần giao dịch để đánh giá rủi ro.
- Loyalty kiểm tra số điểm để quyết định hạng thành viên.

Cả hai có thể chứa vòng lặp và phép so sánh giống nhau. Nhưng semantics và owner khác nhau. Tạo GenericThresholdPolicy dùng chung có thể buộc hai domain thống nhất một abstraction không phù hợp.

Ngược lại, nếu hai đoạn code sao chép cùng một quy tắc tính thuế được pháp lý yêu cầu giống nhau, duplication có thể tạo nguy cơ hai bên lệch nhau. Khi đó nên có owner và contract chung.

Hãy phân biệt:
- **Trùng lặp cú pháp:** code trông giống nhau.
- **Trùng lặp thuật toán:** các bước tính toán giống nhau.
- **Trùng lặp kiến thức/quy tắc:** cùng một quyết định nghiệp vụ phải luôn có cùng semantics.

Chỉ trùng lặp kiến thức mới là bằng chứng mạnh để tạo abstraction dùng chung. Hai đoạn code giống cú pháp nhưng có lý do thay đổi khác nhau có thể nên được giữ riêng.

## 11. Ví dụ: tránh tạo interface tổng quát cho mọi repository

Một abstraction phổ biến nhưng dễ bị tạo quá sớm là generic repository:

~~~ts
interface Repository<T, TId> {
  findById(id: TId): Promise<T | null>;
  save(entity: T): Promise<void>;
  delete(id: TId): Promise<void>;
  findAll(): Promise<T[]>;
}
~~~

Nó có vẻ tái sử dụng tốt, nhưng các aggregate thường có nhu cầu khác:
- Order cần tìm theo customer, trạng thái và khoảng thời gian.
- Inventory cần reserve theo nhiều sản phẩm với concurrency control.
- Payment cần truy vấn theo idempotency key và provider reference.
- Audit log có thể chỉ append, không cho update/delete.

Nếu tất cả bị ép vào CRUD chung, contract không phản ánh semantics và dễ cung cấp thao tác không hợp lệ. Consumer có thể gọi delete với aggregate không cho phép xóa hoặc dùng findAll không giới hạn dữ liệu.

Nên định nghĩa port theo use case hoặc capability:

~~~ts
interface OrderRepository {
  findOpenByCustomer(customerId: string): Promise<readonly Order[]>;
  save(order: Order): Promise<void>;
}

interface InventoryReservationRepository {
  reserve(command: ReserveItems): Promise<ReservationResult>;
  release(reservationId: string): Promise<void>;
}
~~~

Có thể tái sử dụng helper hoặc implementation nội bộ nếu thật sự có phần kỹ thuật chung, nhưng public contract nên giữ semantics của từng owner.

## 12. Thêm abstraction khi có bằng chứng: một quy trình refactor

Khi một khả năng mới xuất hiện hoặc một điểm thay đổi lặp lại, không cần giữ nguyên code mãi. Hãy refactor theo quy trình:

1. **Thu thập use case thật:** yêu cầu mới, consumer hiện tại và hành vi mong đợi.
2. **So sánh implementation:** phần nào có cùng semantics, phần nào khác có chủ ý?
3. **Xác định lý do thay đổi:** các phần thay đổi cùng nhau hay độc lập?
4. **Xác định owner:** ai chịu trách nhiệm cho capability, dữ liệu và contract?
5. **Tạo abstraction nhỏ:** chỉ bao gồm hành vi mà consumer thực sự cần.
6. **Chuyển đổi consumer:** dùng adapter hoặc port và giữ tương thích trong giai đoạn migration nếu cần.
7. **Kiểm thử contract:** kiểm tra kết quả, lỗi, timeout, idempotency và semantics.
8. **Loại bỏ API cũ:** sau khi không còn consumer.
9. **Đo lại:** số nơi phải sửa, phạm vi test và thời gian thay đổi.
10. **Ghi nhận quyết định:** giải thích abstraction bảo vệ điều gì và những điều cố ý chưa hỗ trợ.

Không cần đợi duplication tăng lên mức lớn nếu một ranh giới bên ngoài đã có rủi ro rõ. Nhưng cũng không cần tạo framework tổng quát trước khi biết biến thể thực tế.

## 13. Ví dụ tiến hóa từ một implementation sang hai implementation

Ban đầu ứng dụng chỉ gửi thông báo qua một provider:

~~~ts
class NotificationService {
  constructor(private readonly client: MailVendorClient) {}

  async sendReceipt(email: string, orderId: string): Promise<void> {
    await this.client.send({
      to: email,
      template: "receipt",
      variables: { orderId }
    });
  }
}
~~~

Nếu MailVendorClient là SDK bên ngoài, việc bọc một port hẹp có thể hợp lý ngay vì nó cô lập SDK:

~~~ts
interface ReceiptNotifier {
  sendReceipt(recipient: string, orderId: string): Promise<void>;
}

class VendorReceiptNotifier implements ReceiptNotifier {
  constructor(private readonly client: MailVendorClient) {}

  async sendReceipt(recipient: string, orderId: string): Promise<void> {
    await this.client.send({
      to: recipient,
      template: "receipt",
      variables: { orderId }
    });
  }
}
~~~

Sau đó, yêu cầu thật xuất hiện: một số tenant dùng provider khác và provider mới có giới hạn template khác. Lúc này nhóm có bằng chứng để:
- Xác định semantics chung của ReceiptNotifier.
- Quy định template mapping và error behavior.
- Thêm implementation thứ hai.
- Chọn implementation tại composition root theo tenant.
- Kiểm thử cả hai implementation với cùng contract suite.

~~~ts
class TenantReceiptNotifier implements ReceiptNotifier {
  constructor(
    private readonly providers: ReadonlyMap<string, ReceiptNotifier>,
    private readonly tenantProvider: TenantProviderLookup
  ) {}

  async sendReceipt(recipient: string, orderId: string): Promise<void> {
    const providerKey = await this.tenantProvider.forRecipient(recipient);
    const notifier = this.providers.get(providerKey);

    if (!notifier) {
      throw new UnsupportedNotificationProviderError(providerKey);
    }

    await notifier.sendReceipt(recipient, orderId);
  }
}
~~~

Đoạn code minh họa lựa chọn implementation; hệ thống thực tế nên dùng tenant ID rõ ràng thay vì suy ra tenant từ email recipient. Điểm chính là abstraction được mở rộng dựa trên biến thể đã có, không phải xây plugin registry tổng quát trước khi có provider thứ hai.

## 14. Đặt abstraction ở nơi kiểm soát được hướng phụ thuộc

Khi abstraction đã có căn cứ, vị trí của nó rất quan trọng.

- Nếu application cần một capability, port thường thuộc application hoặc domain boundary do consumer kiểm soát.
- Infrastructure adapter triển khai port và biết SDK/database cụ thể.
- Composition root lắp ráp implementation.
- Domain không nên import framework hoặc provider chỉ vì abstraction được đặt sai package.
- Contract liên module cần có owner, version và semantics rõ.

Ví dụ:

~~~text
Application
    |
    v
PaymentGateway (port owned by application)
    ^
    |
Payment SDK Adapter
    |
    v
Third-party SDK
~~~

Đặt interface cạnh SDK rồi để domain import nó có thể giữ source dependency đi sai hướng. Đặt một abstraction trong shared chỉ để tránh vòng import cũng không tự giải quyết ownership. Hãy chọn vị trí theo consumer và quyết định cần bảo vệ.

## 15. Giữ abstraction nhỏ và có khả năng tiến hóa

Một abstraction hữu ích thường có:
- Một capability hoặc lý do thay đổi tương đối thống nhất.
- Tên gọi theo ngôn ngữ nghiệp vụ hoặc nhu cầu consumer.
- Input/output tối thiểu cần thiết.
- Semantics rõ cho thành công, từ chối và lỗi.
- Ownership và vòng đời được xác định.
- Không lộ kiểu dữ liệu của implementation.
- Consumer thật và test bảo vệ contract.

Tránh:
- Một interface chứa mọi method của SDK.
- Nhiều option nullable để phục vụ mọi provider tưởng tượng.
- Generic type phức tạp không có consumer.
- Factory lồng nhau chỉ để tạo một class.
- Plugin lifecycle, discovery và hot reload khi chưa có plugin.
- Một BaseService chung cho các module có quy tắc khác nhau.

Không phải abstraction nào cũng cần mở rộng bằng cách thêm method. Khi capability mới có semantics riêng, có thể tạo một port khác thay vì làm interface cũ phình ra.

## 16. Cách đánh giá một abstraction hiện có

Khi review code cũ, không nên xóa abstraction chỉ vì nó có một implementation. Hãy đánh giá bằng câu hỏi:

| Câu hỏi | Dấu hiệu có giá trị | Dấu hiệu đáng xem lại |
|---|---|---|
| Nó bảo vệ ranh giới nào? | SDK, module owner, test seam hoặc runtime dependency | Không có boundary rõ |
| Ai sử dụng nó? | Consumer cụ thể với nhu cầu ổn định | Không có consumer hoặc chỉ chuyển tiếp |
| Nó có semantics riêng không? | Kết quả và lỗi được ánh xạ theo nghiệp vụ | Chỉ đổi tên method implementation |
| Implementation có thể thay đổi độc lập không? | Có thay đổi phía sau mà consumer không biết | Mọi thay đổi vẫn sửa cả hai phía |
| Contract có nhỏ không? | Chỉ có capability cần thiết | Nhiều method/options chưa dùng |
| Có test bảo vệ không? | Contract/failure-path tests | Chỉ test mock hoặc implementation details |
| Có owner không? | Team/module chịu trách nhiệm | Shared abstraction không ai quản lý |

Nếu abstraction có giá trị hiện tại, giữ nó dù chỉ có một implementation. Nếu nó không bảo vệ điều gì, hãy cân nhắc inline lại hoặc thu hẹp.

## 17. Quyết định thiết kế có thể ghi lại

Khi nhóm chọn chưa trừu tượng hóa một khả năng tương lai, có thể ghi quyết định ngắn:

~~~text
Decision: Giữ CSV export là một use case cụ thể.

Context:
- Hiện chỉ có một consumer và một định dạng CSV.
- Chưa có yêu cầu PDF/JSON hoặc provider thứ hai.
- CSV mapping đang ổn định và dễ kiểm thử.

Consequences:
- Chưa tạo ExportStrategy, registry hoặc plugin framework.
- Khi định dạng thứ hai được cam kết, so sánh semantics và tạo contract nhỏ nếu có hành vi chung.
- Nếu yêu cầu mới khác hẳn CSV, giữ use case riêng thay vì ép vào abstraction chung.

Review trigger:
- Có yêu cầu định dạng thứ hai được duyệt.
~~~

Ghi lại quyết định giúp nhóm hiểu đây là lựa chọn có chủ ý, không phải bỏ qua kiến trúc. Review trigger cho biết bằng chứng nào sẽ khiến quyết định thay đổi.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo interface cho mọi class | Tăng lớp gián tiếp nhưng không tạo boundary | Chỉ tạo port khi có consumer, ownership hoặc test seam rõ |
| Xây plugin framework cho một implementation | Nhiều lifecycle và cấu hình chưa dùng | Bắt đầu bằng adapter đơn giản |
| Dùng generic repository cho mọi aggregate | Mất semantics và cung cấp thao tác không hợp lệ | Port theo capability/use case |
| Gom code giống cú pháp | Ghép hai quy tắc có owner và lý do thay đổi khác nhau | Phân biệt duplication cú pháp với duplication kiến thức |
| Thiết kế theo nhà cung cấp tương lai tưởng tượng | Contract chứa option và semantics không được dùng | Dựa vào consumer và provider thực tế |
| Tránh mọi abstraction đến khi code khó thay đổi | Dependency bên ngoài lan vào domain | Bảo vệ boundary đã tồn tại ngay từ đầu |
| Tạo interface chỉ để mock | Test khóa vào hình dạng mock, không bảo vệ behavior | Test qua port có semantics và contract |
| Giữ abstraction vì đã đầu tư | Duy trì framework không còn giá trị | Đánh giá lại chi phí và inline nếu phù hợp |
| Thêm nhiều tham số tùy chọn để tổng quát | API khó hiểu và nhiều tổ hợp trạng thái | Tách capability khi semantics khác nhau |
| Chuyển interface vào Shared để phá dependency cycle | Ownership mơ hồ và coupling tập trung | Đặt abstraction theo consumer/owner đúng |

## 19. Quy trình quyết định: tạo, giữ hay trì hoãn abstraction

Khi gặp một điểm có thể thay đổi, hãy đi qua các bước:

1. **Nêu nhu cầu hiện tại:** consumer cần hành vi nào ngay bây giờ?
2. **Xác định boundary:** dependency có thuộc bên thứ ba, module owner khác hoặc tài nguyên cần kiểm soát không?
3. **Tìm bằng chứng biến thể:** đã có implementation thứ hai, yêu cầu được duyệt hoặc thay đổi lặp lại chưa?
4. **So sánh semantics:** các biến thể có cùng behavior contract hay chỉ có tên method giống nhau?
5. **Ước lượng chi phí:** abstraction giảm coupling nào và tạo thêm chi phí gì?
6. **Chọn mức tối thiểu:** giữ function/class cụ thể, tạo port nhỏ, hoặc tách capability nếu có owner độc lập.
7. **Bảo vệ contract:** test hành vi, lỗi, timeout và các invariant cần thiết.
8. **Ghi giả định chưa xác nhận:** nêu điều kiện sẽ xem xét lại.
9. **Theo dõi thay đổi:** khi biến thể thật xuất hiện, refactor từ bằng chứng thay vì mở rộng theo suy đoán.
10. **Loại phần không còn giá trị:** thu hẹp hoặc xóa abstraction không có consumer và không bảo vệ boundary.

## 20. Checklist review

Trước khi chấp nhận một abstraction mới, hãy hỏi:

- [ ] Consumer hoặc use case hiện tại nào cần abstraction này?
- [ ] Nó bảo vệ boundary, ownership, dependency direction hoặc test seam cụ thể nào?
- [ ] Khả năng thay đổi đã có bằng chứng hay chỉ là giả định?
- [ ] Nếu biến thể tương lai không xuất hiện, abstraction vẫn tạo giá trị hiện tại không?
- [ ] Các implementation có cùng semantics hay chỉ giống tên method?
- [ ] Contract có nhỏ và dựa trên nhu cầu consumer không?
- [ ] Có tránh lộ SDK, ORM, framework hoặc mutable internal model không?
- [ ] Có factory, registry, generic hoặc option nào chưa có consumer không?
- [ ] Có thể giải quyết bằng implementation cụ thể đơn giản hơn không?
- [ ] Ai sở hữu và duy trì contract?
- [ ] Có test behavior và failure path thay vì chỉ test mock không?
- [ ] Có trigger rõ để xem xét lại quyết định khi bằng chứng mới xuất hiện không?

## Kết luận

Trừu tượng hóa sớm xảy ra khi nhóm thiết kế cho những biến thể chưa có bằng chứng, khiến contract phình to và tạo thêm chi phí hiểu, kiểm thử, phối hợp và tương thích. Hãy phân biệt khả năng tương lai với boundary đang tồn tại: SDK bên thứ ba, ownership liên module hoặc dependency cần kiểm soát có thể cần port ngay cả khi chỉ có một implementation. Với các giả định chưa được xác nhận, giữ implementation nhỏ, ghi trigger xem xét và refactor khi use case thật xuất hiện. Tạo abstraction theo capability và semantics mà consumer cần, không theo số lượng interface hoặc tên method giống nhau. Mục tiêu là giảm coupling có thể quan sát được mà không tạo một framework tổng quát phải duy trì cho những nhu cầu có thể không bao giờ đến.
