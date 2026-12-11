# Đánh giá tham số nguyên thủy, value object và DTO theo ý nghĩa hợp đồng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt tham số nguyên thủy, value object và DTO theo vai trò trong hợp đồng cộng tác.
- Nhận diện primitive obsession và các lỗi do kiểu dữ liệu không thể hiện đầy đủ ý nghĩa.
- Thiết kế value object để biểu diễn giá trị nghiệp vụ cùng quy tắc hợp lệ của nó.
- Dùng DTO làm cấu trúc trao đổi ở ranh giới API hoặc message mà không để lộ mô hình nội bộ.
- Chọn kiểu dữ liệu và cách ánh xạ phù hợp để giảm phụ thuộc giữa các thành phần.

## 1. Kiểu dữ liệu cũng là một phần của hợp đồng

Khi một thành phần gọi thành phần khác, hợp đồng không chỉ gồm tên phương thức. Các kiểu dữ liệu trong tham số và kết quả cũng nói lên ý nghĩa của thao tác, giới hạn giá trị và cách hai bên hiểu dữ liệu.

Hãy xem một hàm chuyển tiền:

```ts
function transfer(
  from: string,
  to: string,
  amount: number,
  currency: string,
): Promise<void>;
```

Chữ ký này cho biết hàm nhận bốn giá trị, nhưng chưa diễn đạt rõ:

- `from` và `to` là mã tài khoản, tên khách hàng hay địa chỉ nào khác?
- Hai tài khoản có được phép giống nhau không?
- `amount` có được âm hoặc bằng không không?
- `number` biểu diễn đơn vị tiền nào và có thể có bao nhiêu chữ số thập phân?
- `currency` có phải mã ISO 4217 hay một chuỗi tùy ý?
- Thao tác có thể thất bại vì tài khoản không tồn tại, thiếu số dư hoặc vi phạm hạn mức không?

Nếu các thành phần chỉ trao đổi những kiểu nguyên thủy như `string`, `number` và `boolean`, nhiều giả định quan trọng có thể nằm trong tài liệu rời rạc hoặc được lặp lại trong mã. Khi một giả định thay đổi, mọi caller phải biết và cập nhật theo.

Ba cách biểu diễn thường gặp là:

- **Tham số nguyên thủy (primitive parameter):** dùng kiểu cơ bản như chuỗi, số, boolean hoặc timestamp để truyền dữ liệu.
- **Value object (đối tượng giá trị):** biểu diễn một khái niệm bằng giá trị của nó, thường bất biến và tự bảo vệ các điều kiện hợp lệ.
- **DTO (Data Transfer Object):** cấu trúc dữ liệu phục vụ việc truyền thông tin qua một ranh giới, chẳng hạn API, message, tiến trình hoặc tầng ứng dụng.

Không có một lựa chọn đúng cho mọi trường hợp. Điều quan trọng là kiểu dữ liệu có truyền tải đúng ý nghĩa mà hai bên đã thỏa thuận hay không, và nó có tạo ra phụ thuộc không cần thiết vào chi tiết của bên kia hay không.

## 2. Tham số nguyên thủy: đơn giản nhưng có giới hạn

Kiểu nguyên thủy rất phù hợp với dữ liệu đơn giản, cục bộ và ít quy tắc. Một hàm cộng hai số hoặc kiểm tra một cờ boolean không cần tạo value object riêng. Primitive cũng thường là lựa chọn tự nhiên ở biên giao tiếp, nơi dữ liệu được mã hóa thành chuỗi, số hoặc boolean.

Vấn đề xuất hiện khi một giá trị nguyên thủy đại diện cho khái niệm nghiệp vụ có quy tắc riêng nhưng không được thể hiện trong kiểu.

### 2.1. Primitive obsession

Primitive obsession là xu hướng dùng quá nhiều kiểu nguyên thủy để biểu diễn các khái niệm có ý nghĩa riêng. Ví dụ, `customerId`, `orderId`, `invoiceId` đều là `string`; `amount`, `taxRate`, `quantity` đều là `number`.

Điều này có thể gây ra:

1. **Nhầm lẫn giữa các giá trị cùng kiểu:** truyền `orderId` vào vị trí cần `customerId` vẫn có thể biên dịch.
2. **Kiểm tra lặp lại:** mỗi caller tự kiểm tra chuỗi rỗng, số âm, định dạng hoặc giới hạn.
3. **Ý nghĩa mơ hồ:** một `number` có thể là đồng, xu, phần trăm, số lượng hoặc mili giây.
4. **Bất biến không có chủ sở hữu:** nhiều nơi có thể tạo ra giá trị không hợp lệ rồi hy vọng thành phần sau kiểm tra.
5. **Hợp đồng yếu:** chữ ký không cho người đọc biết một giá trị có những điều kiện gì.

Ví dụ, nếu một hệ thống lưu tiền dưới dạng `number` dấu phẩy động, phép tính có thể tạo sai số nhị phân. `0.1 + 0.2` không nhất thiết bằng chính xác `0.3` trong biểu diễn floating point. Với tiền tệ, cần xác định đơn vị và cách biểu diễn chính xác, thường là số nguyên ở đơn vị nhỏ nhất hoặc kiểu decimal phù hợp.

### 2.2. Đặt tên tham số không giải quyết mọi vấn đề

Một kiểu `number` có tên `amountInVnd` rõ hơn `amount`, nhưng nó vẫn không ngăn số âm, giá trị quá lớn hoặc sai đơn vị được truyền vào. Tên tốt giúp người đọc, còn kiểu và quy tắc xác thực giúp hệ thống bảo vệ hợp đồng.

Trong TypeScript, có thể dùng kiểu có nhãn (branded type) để phân biệt một số định danh:

```ts
type CustomerId = string & { readonly __brand: "CustomerId" };
type OrderId = string & { readonly __brand: "OrderId" };

declare function loadOrder(id: OrderId): Promise<Order>;
```

Hai kiểu vẫn được biểu diễn bằng chuỗi lúc chạy, nhưng trình biên dịch có thể ngăn việc truyền nhầm `CustomerId` vào nơi cần `OrderId` nếu giá trị được tạo qua constructor hoặc hàm kiểm tra có kiểm soát.

Branded type không thay thế xác thực runtime. Dữ liệu đến từ HTTP, tệp hoặc message vẫn phải được kiểm tra trước khi được tin cậy. Ép kiểu trực tiếp bằng `as OrderId` không chứng minh chuỗi đầu vào hợp lệ.

## 3. Value object: gói ý nghĩa và quy tắc vào giá trị

Value object biểu diễn một khái niệm được xác định bởi giá trị của nó, thay vì bởi một danh tính riêng. Hai value object có cùng giá trị theo quy tắc so sánh của chúng được xem là tương đương.

Ví dụ:

- `Money` gồm số tiền và đơn vị tiền tệ.
- `EmailAddress` là địa chỉ email đã qua kiểm tra theo chính sách của hệ thống.
- `DateRange` là khoảng thời gian có ngày bắt đầu và kết thúc hợp lệ.
- `Percentage` là tỷ lệ nằm trong khoảng cho phép.
- `PostalAddress` là địa chỉ có cấu trúc và quy tắc chuẩn hóa riêng.

Một value object tốt thường có các đặc điểm:

- **Ý nghĩa rõ:** tên kiểu thể hiện khái niệm nghiệp vụ.
- **Bất biến:** sau khi tạo, giá trị không bị thay đổi âm thầm.
- **Tự bảo vệ:** constructor hoặc factory kiểm tra các bất biến của nó.
- **So sánh theo giá trị:** cách so sánh được định nghĩa theo ý nghĩa, không theo vị trí đối tượng trong bộ nhớ.
- **Hành vi liên quan:** có thể chứa phép toán hợp lệ trên chính giá trị đó.

### 3.1. Ví dụ value object Money

```ts
type CurrencyCode = "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode,
  ) {}

  static create(minorUnits: bigint, currency: CurrencyCode): Money {
    if (minorUnits < 0n) {
      throw new Error("Money cannot be negative");
    }
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }
    return Money.create(this.minorUnits + other.minorUnits, this.currency);
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
```

Ví dụ này dùng số nguyên ở đơn vị nhỏ nhất để tránh sai số floating point. Cách chọn đơn vị nhỏ nhất cần theo quy tắc từng loại tiền tệ; không phải mọi currency đều có cùng số chữ số thập phân. Ví dụ cũng giả định `Money` không cho phép số âm. Một hệ thống kế toán có thể cần số âm cho khoản điều chỉnh hoặc bút toán đảo, khi đó quy tắc phải được thiết kế phù hợp với miền nghiệp vụ.

Khi caller nhận `Money`, nó không phải tự đoán `125500` là đồng, xu hay USD. Đơn vị và phép cộng hợp lệ được thể hiện trong hợp đồng.

### 3.2. Value object giảm lỗi do nhầm tham số

Thay vì:

```ts
declare function transfer(from: string, to: string, amount: number): Promise<void>;
```

Có thể định nghĩa:

```ts
type AccountId = string & { readonly __brand: "AccountId" };

type TransferRequest = {
  from: AccountId;
  to: AccountId;
  amount: Money;
};

declare function transfer(request: TransferRequest): Promise<void>;
```

Giờ đây, hợp đồng cho thấy rõ hai định danh tài khoản và một giá trị tiền. Các điều kiện như hai tài khoản phải khác nhau, tài khoản nguồn có thể chuyển tiền hay số dư có đủ hay không vẫn thuộc quy tắc của nghiệp vụ chuyển tiền; không nên nhồi mọi quy tắc đó vào `Money` hoặc kiểu định danh.

### 3.3. Không biến mọi chuỗi thành value object

Tạo kiểu riêng cho mọi giá trị làm tăng số lượng khái niệm và chi phí chuyển đổi. Một chuỗi chỉ dùng nội bộ, không có quy tắc hoặc ý nghĩa riêng, có thể giữ là `string`. Hãy ưu tiên value object khi khái niệm có định dạng, bất biến, hành vi hoặc nguy cơ nhầm lẫn đáng kể.

Value object cũng không nên trở thành nơi chứa dịch vụ bên ngoài hoặc trạng thái có vòng đời riêng. Nếu đối tượng cần danh tính ổn định, thay đổi theo thời gian hoặc được quản lý qua repository, có thể nó là entity hay aggregate chứ không còn là value object thuần túy.

## 4. DTO: cấu trúc phục vụ truyền dữ liệu qua ranh giới

DTO là đối tượng dữ liệu dùng để chuyển thông tin giữa hai bên. DTO thường có cấu trúc đơn giản, dễ serialize và không sở hữu quy tắc nghiệp vụ phức tạp.

DTO thường xuất hiện ở:

- Request và response của HTTP API.
- Message gửi qua queue hoặc event bus.
- Dữ liệu trao đổi giữa tiến trình hoặc hệ thống.
- Kết quả truy vấn được tối ưu cho một màn hình hoặc tác vụ.
- Ranh giới giữa các tầng khi cần tách mô hình giao tiếp khỏi mô hình domain.

Ví dụ một request API:

```ts
type CreateTransferRequestDto = {
  sourceAccountId: string;
  destinationAccountId: string;
  amount: string;
  currency: string;
  reference?: string;
};
```

DTO dùng chuỗi cho `amount` có thể thuận tiện khi truyền số decimal chính xác qua JSON. Nhưng chuỗi `"12.50"` vẫn cần được parse và xác thực trước khi trở thành `Money`. DTO mô tả hình dạng dữ liệu trên wire; nó không tự bảo đảm giá trị đó hợp lệ về nghiệp vụ.

### 4.1. DTO không phải domain model

DTO và domain model có mục đích khác nhau:

| Khía cạnh | DTO | Value object / domain model |
| --- | --- | --- |
| Mục đích | Trao đổi dữ liệu qua một ranh giới. | Biểu diễn khái niệm và quy tắc nghiệp vụ. |
| Cấu trúc | Thường phẳng, dễ serialize và tương thích schema. | Có thể chứa kiểu phong phú, bất biến và hành vi. |
| Xác thực | Kiểm tra hình dạng, kiểu và ràng buộc giao thức. | Bảo vệ bất biến và ngữ nghĩa domain. |
| Vòng đời | Theo request, response hoặc message. | Theo vòng đời nghiệp vụ của đối tượng. |
| Thay đổi | Có thể thay đổi theo phiên bản API hoặc consumer. | Thay đổi theo mô hình và quy tắc nội bộ. |

Nếu dùng DTO làm đối tượng domain ở mọi nơi, cấu trúc wire có thể lan sâu vào logic nghiệp vụ. Khi API đổi tên trường hoặc cần thêm metadata, domain bị ảnh hưởng dù khái niệm nghiệp vụ không thay đổi.

Ngược lại, nếu đưa trực tiếp value object nội bộ ra response, API công khai có thể bị ràng buộc vào cách domain được tổ chức. Nên có bước ánh xạ tại ranh giới để hai mô hình có thể phát triển theo nhu cầu riêng.

### 4.2. DTO có thể được thiết kế theo nhu cầu consumer

Không nhất thiết phải dùng cùng một DTO cho mọi thao tác. `CreateTransferRequestDto`, `TransferDetailsResponseDto` và `TransferListItemDto` có thể khác nhau vì phục vụ các công việc khác nhau.

Một DTO response cho danh sách có thể chỉ chứa dữ liệu cần hiển thị:

```ts
type TransferListItemDto = {
  id: string;
  createdAt: string;
  amount: string;
  currency: string;
  status: "pending" | "completed" | "rejected";
};
```

DTO chi tiết có thể chứa thêm người gửi, người nhận và mã tham chiếu. Việc tạo DTO riêng là hợp lý khi nó làm hợp đồng rõ hơn hoặc tránh gửi dữ liệu không cần thiết. Tuy nhiên, không nên tạo một kiểu riêng cho từng màn hình nếu các cấu trúc và ngữ nghĩa thực sự giống nhau; hãy cân nhắc khả năng dùng chung mà không làm mất ý nghĩa.

## 5. Ánh xạ giữa DTO và value object tại ranh giới

Khi dữ liệu đi qua API, cần chuyển từ dạng truyền tải sang kiểu domain. Việc ánh xạ là nơi xác thực, chuẩn hóa và chuyển đổi ngữ nghĩa.

Ví dụ:

```ts
type CreateTransferRequestDto = {
  sourceAccountId: string;
  destinationAccountId: string;
  amount: string;
  currency: string;
};

function parseAccountId(raw: string): AccountId {
  if (!/^acct_[a-zA-Z0-9]+$/.test(raw)) {
    throw new Error("Invalid account id");
  }
  return raw as AccountId;
}

function parseMoney(amountText: string, currencyText: string): Money {
  if (!/^\d+(\.\d{1,2})?$/.test(amountText)) {
    throw new Error("Invalid amount format");
  }

  const currency = currencyText as CurrencyCode;
  if (!["USD", "EUR"].includes(currency)) {
    throw new Error("Unsupported currency");
  }

  const [whole, fraction = ""] = amountText.split(".");
  const minorUnits = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
  return Money.create(minorUnits, currency);
}

function toTransferCommand(dto: CreateTransferRequestDto): TransferRequest {
  return {
    from: parseAccountId(dto.sourceAccountId),
    to: parseAccountId(dto.destinationAccountId),
    amount: parseMoney(dto.amount, dto.currency),
  };
}
```

Đây là ví dụ minh họa chỉ cho USD và EUR, với hai chữ số thập phân. Hệ thống thực tế cần tra quy tắc đơn vị theo currency, xử lý số thập phân chính xác và xác định chính sách làm tròn; không thể áp dụng mặc định hai chữ số cho mọi loại tiền. Không nên dùng ép kiểu để bỏ qua xác thực; dữ liệu từ mạng luôn là dữ liệu chưa đáng tin cậy cho đến khi được kiểm tra.

Luồng xử lý tổng quát:

```mermaid
flowchart LR
    C[Consumer] -->|JSON request| D[Request DTO]
    D --> V[Xác thực và ánh xạ]
    V --> M[Value objects / domain command]
    M --> U[Use case chuyển tiền]
    U --> R[Domain result]
    R --> O[Response DTO]
    O --> C
```

Ranh giới này giữ cho domain làm việc với khái niệm có ý nghĩa, còn API tiếp tục dùng cấu trúc phù hợp với giao thức và consumer.

## 6. Tham số nguyên thủy, parameter object và value object khác nhau thế nào?

Ba lựa chọn có thể xuất hiện trong cùng một API nhưng giải quyết các vấn đề khác nhau.

| Lựa chọn | Dùng khi | Điều nó giải quyết | Giới hạn |
| --- | --- | --- | --- |
| Tham số nguyên thủy | Giá trị đơn giản, không có quy tắc riêng hoặc chỉ dùng cục bộ. | Dễ hiểu, ít lớp và ít chi phí. | Không thể hiện đầy đủ ý nghĩa, đơn vị hoặc bất biến. |
| Parameter object | Một thao tác có nhiều tham số liên quan hoặc cần gom đầu vào thành một nhóm. | Giảm chữ ký dài, tránh nhầm thứ tự và giúp mở rộng lời gọi. | Nếu chỉ gom nhiều primitive vào một object, ý nghĩa và xác thực vẫn có thể yếu. |
| Value object | Một giá trị có ý nghĩa domain, quy tắc hợp lệ hoặc hành vi riêng. | Gói ý nghĩa, bất biến và phép toán hợp lệ. | Có chi phí tạo kiểu, ánh xạ và quản lý nếu dùng quá mức. |
| DTO | Dữ liệu đi qua ranh giới hoặc cần schema giao tiếp riêng. | Ổn định hình dạng trao đổi và tách wire contract khỏi nội bộ. | Không nên trở thành nơi thực thi quy tắc nghiệp vụ. |

Ví dụ, `TransferRequest` là parameter object để gom đầu vào của một lệnh chuyển tiền. Các trường `from` và `to` có thể dùng `AccountId`, còn `amount` dùng `Money`. Nếu request đến từ HTTP, `CreateTransferRequestDto` là DTO riêng với chuỗi và trường theo schema công khai.

## 7. Đánh giá theo ý nghĩa hợp đồng

Khi review một tham số hoặc kiểu dữ liệu, hãy đánh giá điều mà hai bên đang cam kết với nhau.

### 7.1. Tên kiểu có thể hiện đúng khái niệm không?

`string` chỉ nói cách biểu diễn. `CustomerId` cho biết ý nghĩa. `EmailAddress` cho biết đây là một giá trị có định dạng và quy tắc riêng. `Money` cho biết số tiền luôn gắn với đơn vị tiền tệ.

Tên kiểu nên phản ánh ngôn ngữ nghiệp vụ được chia sẻ giữa caller và provider. Tránh tên quá kỹ thuật như `StringWrapper1` hoặc tên quá chung như `DataObject`.

### 7.2. Kiểu có bảo vệ được bất biến không?

Nếu `Percentage` luôn phải nằm trong khoảng 0 đến 100, factory của nó nên kiểm tra điều kiện đó. Nếu caller có thể tự tạo `Percentage` bằng bất kỳ số nào, kiểu mới chỉ đổi tên cho `number`.

Đừng đưa mọi quy tắc vào value object. `Money` có thể bảo vệ currency và phép cộng cùng đơn vị; việc một tài khoản có đủ số dư để chuyển hay không thuộc use case hoặc aggregate quản lý tài khoản.

### 7.3. Kiểu có làm lộ mô hình nội bộ không?

Nếu API trả trực tiếp domain entity hoặc value object nội bộ, consumer có thể bị ràng buộc vào cách domain tổ chức dữ liệu. Nếu domain nhận DTO của framework web, logic nghiệp vụ bị phụ thuộc vào chi tiết giao thức.

Hãy dùng DTO ở ranh giới và ánh xạ sang mô hình nội bộ. Chỉ chia sẻ kiểu giữa các module khi đó là hợp đồng có chủ đích, ổn định và được sở hữu rõ ràng.

### 7.4. Hai bên có hiểu giống nhau về null và giá trị thiếu không?

Trong JSON, một trường có thể:

- Không xuất hiện.
- Xuất hiện với giá trị `null`.
- Xuất hiện với chuỗi rỗng hoặc số 0.
- Xuất hiện với một giá trị hợp lệ.

Các trạng thái này không nhất thiết có cùng ý nghĩa. Ví dụ, trường `middleName` bị thiếu có thể nghĩa là consumer không gửi thông tin; `null` có thể nghĩa là xóa giá trị hiện tại trong một lệnh cập nhật. Hợp đồng phải xác định rõ để provider không suy diễn tùy tiện.

### 7.5. Kiểu có ổn định khi triển khai thay đổi không?

Nếu provider đổi database hoặc framework, consumer có phải thay đổi kiểu dữ liệu không? Nếu một DTO phụ thuộc vào tên cột ORM hoặc một value object nội bộ được xuất trực tiếp ra API, có thể ranh giới chưa đủ tách biệt.

## 8. Những lỗi thường gặp

**Dùng primitive cho khái niệm có quy tắc riêng.** Nhiều lớp tự xác thực `email`, `money` hoặc `accountId`, khiến quy tắc bị lặp và không nhất quán. Hãy cân nhắc value object khi quy tắc thuộc về chính giá trị.

**Tạo value object cho mọi primitive.** Một kiểu mới không có ý nghĩa, bất biến hay hành vi chỉ làm tăng số lượng khái niệm. Dùng kiểu nguyên thủy khi nó đã đủ rõ và không có quy tắc cần bảo vệ.

**Dùng DTO xuyên suốt domain.** Domain bị ràng buộc vào schema API hoặc message. Hãy ánh xạ DTO tại ranh giới khi hai mô hình có mục đích và vòng đời khác nhau.

**Trả domain entity trực tiếp qua API.** Consumer bị phụ thuộc vào cấu trúc và vòng đời nội bộ; có thể vô tình nhận cả trường không nên công khai. Dùng response DTO theo nhu cầu consumer.

**Nhầm parameter object với value object.** Gom nhiều trường vào một object giúp chữ ký dễ đọc, nhưng không tự động tạo bất biến hoặc ngữ nghĩa domain. Một `TransferRequest` có thể chứa các value object và có quy tắc riêng ở use case.

**Tin dữ liệu DTO vì kiểu TypeScript đã khai báo.** Kiểu tĩnh không xác thực JSON runtime. Phải parse và validate dữ liệu đầu vào trước khi tạo value object hoặc domain command.

**Dùng chung một DTO cho mọi consumer.** Consumer khác nhau có thể cần dữ liệu, quyền truy cập và vòng đời khác nhau. Hãy tái sử dụng khi ngữ nghĩa thật sự giống nhau, không chỉ vì tên trường tình cờ giống.

## 9. Kiểm thử hợp đồng và ánh xạ

Các kiểu dữ liệu cần được kiểm thử ở nơi chúng tạo ra cam kết.

| Kiểm thử | Nội dung xác minh | Ví dụ |
| --- | --- | --- |
| Value object test | Constructor/factory bảo vệ quy tắc và phép toán có ngữ nghĩa đúng. | `Money` từ chối currency không hỗ trợ và không cộng hai currency khác nhau. |
| DTO validation test | Payload hợp lệ được chấp nhận; payload sai định dạng bị từ chối rõ ràng. | `amount` âm, thiếu currency hoặc account ID sai định dạng. |
| Mapping test | Chuyển đổi giữa DTO và domain giữ đúng ý nghĩa. | Chuỗi tiền `"12.50"` thành đúng số đơn vị nhỏ nhất và currency. |
| Contract test | Request/response vẫn tuân thủ schema và ngữ nghĩa công khai. | Consumer nhận đúng mã trạng thái, trường bắt buộc và quy tắc null. |
| Use case test | Quy tắc nghiệp vụ sử dụng value object đúng cách. | Chuyển tiền từ chối tài khoản nguồn và đích giống nhau hoặc số dư không đủ. |

Không nên chỉ kiểm tra rằng mapper không ném lỗi. Hãy kiểm tra giá trị sau ánh xạ, trường hợp biên và các dữ liệu bị từ chối. Với API được nhiều consumer sử dụng, contract test giúp phát hiện thay đổi schema hoặc ngữ nghĩa trước khi phát hành.

## 10. Quy trình chọn kiểu dữ liệu cho một hợp đồng

Khi thiết kế API, hàm hoặc message mới, có thể làm theo trình tự:

1. **Xác định khái niệm:** mỗi tham số đại diện cho điều gì trong ngôn ngữ nghiệp vụ?
2. **Xác định ranh giới:** dữ liệu chỉ dùng nội bộ hay đi qua API, message hoặc module khác?
3. **Liệt kê bất biến:** giá trị có định dạng, đơn vị, khoảng hợp lệ hoặc phép toán riêng không?
4. **Chọn kiểu:** dùng primitive cho giá trị đơn giản, value object cho khái niệm domain có quy tắc, DTO cho cấu trúc truyền tải và parameter object để nhóm đầu vào liên quan.
5. **Định nghĩa nullability:** phân biệt trường bắt buộc, tùy chọn, `null` và giá trị mặc định.
6. **Ánh xạ ở ranh giới:** xác thực dữ liệu bên ngoài trước khi chuyển sang kiểu domain; tạo DTO response khi trả dữ liệu ra ngoài.
7. **Kiểm thử cam kết:** kiểm tra bất biến, mapping, schema và hành vi mà caller dựa vào.
8. **Thử một thay đổi:** đổi schema API hoặc cấu trúc domain và xem những thành phần nào phải sửa. Nếu thay đổi lan rộng, xem lại kiểu dữ liệu và quyền sở hữu hợp đồng.

## 11. Checklist review

- Tham số có tên và kiểu thể hiện đúng khái niệm mà caller truyền không?
- Có nhiều primitive đang đại diện cho các khái niệm khác nhau nhưng dễ bị nhầm không?
- Value object có bảo vệ bất biến và có hành vi phù hợp với giá trị không?
- DTO có phục vụ đúng giao thức và consumer, với trường dữ liệu cần thiết không?
- DTO có bị dùng sâu trong domain hoặc domain entity có bị xuất trực tiếp ra API không?
- Dữ liệu từ bên ngoài có được xác thực runtime trước khi tạo kiểu domain không?
- Quy tắc null, trường thiếu, đơn vị và định dạng đã rõ trong hợp đồng chưa?
- Việc ánh xạ có tập trung ở ranh giới và có kiểm thử không?
- Kiểu dữ liệu có làm lộ chi tiết triển khai mà consumer không cần biết không?
- Một thay đổi schema hoặc domain có thể được giới hạn ở đúng module sở hữu không?

Tham số nguyên thủy, value object và DTO phục vụ những mục đích khác nhau trong hợp đồng cộng tác. Primitive giữ cho dữ liệu đơn giản; value object làm rõ ý nghĩa và bảo vệ quy tắc của giá trị; DTO mô tả hình dạng dữ liệu trao đổi qua ranh giới. Khi chọn đúng kiểu và ánh xạ rõ ràng giữa các mô hình, các thành phần hiểu đúng cam kết của nhau mà không phải phụ thuộc vào cấu trúc nội bộ của nhau.
