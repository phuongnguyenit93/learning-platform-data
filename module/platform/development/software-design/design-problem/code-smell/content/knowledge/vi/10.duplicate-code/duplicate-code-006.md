# Tham số hóa phần khác biệt mà vẫn giữ luồng sử dụng rõ ràng

> **Chương:** Mã trùng lặp  
> **Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện các code smell như Duplicate Code, Long Method, Large Class, Feature Envy và Shotgun Surgery; xác minh bằng ngữ cảnh, test và chỉ số trước khi refactoring.

Khi hai đoạn mã gần giống nhau, phản ứng tự nhiên của lập trình viên là trích chúng thành một hàm chung. Nếu chúng chỉ khác vài hằng số, một vài kiểu đầu vào hoặc một bước tính toán, ta có thể **tham số hóa phần khác biệt** rồi dùng lại phần bất biến. Nhưng sự trừu tượng hóa không phù hợp có thể khiến code khó đọc hơn: người gọi phải truyền một dãy cờ `true/false`, các callback khó theo dõi hoặc một object cấu hình chứa nhiều tùy chọn không liên quan. Tệ hơn, hai quy tắc nghiệp vụ **chỉ đang tình cờ giống nhau** có thể bị buộc thay đổi cùng nhau.

Mục tiêu của bài học là dùng **Duplicate Code như tín hiệu để điều tra**, xác định phần thực sự có chung ngữ nghĩa, đưa biến thể vào nơi thích hợp và vẫn giữ **luồng sử dụng rõ ràng**. Một refactoring tốt giúp người đọc nhìn vào caller là hiểu “đang làm nghiệp vụ gì”, đồng thời chỉ cần sửa **một nơi** khi quy tắc thật sự chung thay đổi.

Sau khi học, bạn có thể:

- Phân biệt **trùng cú pháp**, **trùng thuật toán** và **trùng quy tắc nghiệp vụ**.
- Tìm phần ổn định và phần thay đổi trong những đoạn mã gần giống nhau.
- Chọn tham số giá trị, Parameter Object, enum/policy hay Strategy theo bản chất khác biệt.
- Tránh Boolean Flag, cấu hình “tất cả trong một” và abstraction che giấu trình tự tác dụng phụ.
- Viết characterization test và test hợp đồng để kiểm tra kết quả, lỗi, số lần gọi và luồng trước/sau.
- Nhận ra tình huống **nên để riêng hai đoạn giống nhau** vì chúng có lý do thay đổi độc lập.

## 1. Duplicate Code có hại khi nào?

**Duplicate Code** là tình huống cùng một cấu trúc hoặc quy tắc được viết lặp ở nhiều nơi. Tác hại không chỉ là nhiều dòng mã mà là nguy cơ **một thay đổi cần được áp dụng đồng bộ ở nhiều bản sao**: nhóm sửa một nơi, quên nơi khác, tạo hành vi không nhất quán.

Tuy nhiên, không phải mọi sự giống nhau đều là nợ thiết kế. Hai đoạn có cùng cú pháp nhưng thuộc **hai chính sách khác nhau** có thể được giữ riêng để từng chính sách phát triển độc lập.

| Hiện tượng | Ví dụ | Câu hỏi quan trọng |
| --- | --- | --- |
| **Trùng cú pháp** | Hai nơi gọi `Math.round(value * 100)` | Chúng có cùng quy tắc làm tròn và đơn vị không? |
| **Trùng thuật toán** | Hai nơi tính số block một giờ bằng `Math.ceil(minutes / 60)` | Có cùng quy ước biên, giới hạn và thời điểm hay không? |
| **Trùng quy tắc miền** | Hai luồng đều kiểm tra cùng giới hạn giá trị của một voucher | Ai sở hữu quy tắc? Nếu sửa, hai nơi có bắt buộc sửa cùng nhau không? |
| **Trùng trình tự kỹ thuật** | Cùng thực hiện validate → ghi DB → gửi event | Các lỗi, transaction, retry và yêu cầu nghiệp vụ có tương đương không? |
| **Trùng tạm thời** | Hai chính sách đang áp dụng cùng một mức phí | Có bằng chứng chúng sẽ tiếp tục cùng thay đổi không? |

Trong thiết kế, câu hỏi hữu ích hơn “hai đoạn giống nhau bao nhiêu phần trăm?” là:

> **“Nếu quy tắc ở đoạn A thay đổi, đoạn B có bắt buộc phải thay đổi theo cùng lý do không?”**

Nếu **có**, đây là ứng viên để chia sẻ một nguồn sự thật. Nếu **không**, cố gộp chúng có thể tạo abstraction sai. Nếu chưa rõ, hãy điều tra tiếp bằng lịch sử thay đổi, yêu cầu nghiệp vụ, test và cuộc trao đổi với người sở hữu quy tắc.

### “Một nguồn sự thật” không có nghĩa “một luồng xử lý duy nhất”

Ta có thể dùng chung **công thức tính** nhưng vẫn giữ hai entry point riêng cho Standard và Express. Cách này giúp chính sách chung chỉ nằm ở một nơi mà caller vẫn gọi **đúng mục đích nghiệp vụ**. Ngược lại, một hàm tổng quát `process(input, isExpress, useLegacy, sendEmail, audit)` có thể khiến caller không biết chính xác nó sẽ thực hiện thao tác nào.

## 2. Phân tích điểm giống và khác trước khi tham số hóa

Với mỗi cặp đoạn mã, hãy tách ba lớp thông tin:

1. **Phần bất biến:** bước xử lý, điều kiện và hợp đồng thật sự chung.
2. **Phần biến thể:** giá trị, chính sách hoặc thuật toán được phép khác nhau.
3. **Ý định của caller:** vì sao nơi gọi chọn một biến thể và nó mong đợi kết quả gì.

Một bảng so sánh ngắn giúp quyết định:

| Thành phần | Luồng A | Luồng B | Phân loại |
| --- | --- | --- | --- |
| Điều kiện đầu vào | Khối lượng phải là số nguyên dương | Cùng quy tắc | Ứng viên quy tắc chung |
| Cách tính khối lượng tính phí | Làm tròn lên theo block 1 kg | Cùng quy tắc | Ứng viên thuật toán chung |
| Phí cơ bản | 2.000 cents | 5.000 cents | Khác biệt có chủ đích |
| Phí theo kg tính phí | 300 cents/kg | 700 cents/kg | Khác biệt có chủ đích |
| Phụ phí vùng xa | 1.000 cents | 1.000 cents | Giả thuyết quy tắc chung, cần xác nhận |
| Ý định sử dụng | Báo phí Standard | Báo phí Express | Cần giữ tên nghiệp vụ rõ |

Điều quan trọng là **không tham số hóa mọi thứ chỉ vì có thể**. Nếu phụ phí vùng xa thực sự chung theo chính sách, dùng một hằng số chung sẽ rõ ràng hơn một trường cấu hình phải truyền ở mọi lời gọi. Nếu sau này nghiệp vụ xác định hai dịch vụ có phụ phí khác nhau, lúc đó mới cần thay đổi mô hình và test.

## 3. Ca nghiên cứu: hai cách tính phí giao hàng bị lặp

Giả sử một ứng dụng có hai dịch vụ giao hàng **Standard** và **Express**. Cả hai nhận khối lượng tính bằng **gram** và vùng giao hàng `LOCAL` hoặc `REMOTE`. Khối lượng tính cước là số block 1 kg, được làm tròn **lên**; vùng xa cộng 1.000 cents. Chỉ **phí cơ bản** và **phí mỗi block kg** khác nhau.

Toàn bộ con số dưới đây là **chính sách minh họa**, không phải bảng giá của hãng vận chuyển cụ thể. Giá trị tiền dùng số nguyên cents cho một loại tiền được hệ thống thỏa thuận. Việc giới hạn khối lượng tối đa, xử lý thuế và nhiều tiền tệ cần quy tắc riêng trong phần mềm thực tế.

### 3.1. Trước refactoring: công thức bị viết hai lần

```ts
type ShippingZone = "LOCAL" | "REMOTE";

function quoteStandardShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return 2_000 + billableKg * 300 + remoteSurchargeCents;
}

function quoteExpressShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return 5_000 + billableKg * 700 + remoteSurchargeCents;
}
```

Điểm trùng nhau: kiểm tra khối lượng, làm tròn block 1 kg, áp phụ phí vùng xa. Điểm khác nhau: hai **cặp hệ số giá**. Nếu nghiệp vụ thay đổi quy tắc làm tròn block từ 1 kg sang 500 gram cho **cả hai** dịch vụ, người sửa phải tìm và thay hai nơi. Đây là tình huống có nguy cơ **Shotgun Surgery** và cập nhật lệch.

Tuy nhiên, trước khi gom vẫn cần xác nhận cùng chính sách của hai dịch vụ: có trường hợp Express giới hạn 20 kg, hoặc vùng xa có hệ số riêng không? Nếu có, mô hình phải phản ánh khác biệt; không được tự tuyên bố hai luồng tương đương chỉ từ đoạn mã hiện tại.

### 3.2. Phát biểu hợp đồng trước khi thay đổi

| Đầu vào | Standard | Express | Lý do |
| --- | ---: | ---: | --- |
| 1.000 gram, `LOCAL` | 2.300 cents | 5.700 cents | Đúng 1 block kg |
| 1.001 gram, `LOCAL` | 2.600 cents | 6.400 cents | Làm tròn lên 2 block |
| 1.001 gram, `REMOTE` | 3.600 cents | 7.400 cents | Cộng phụ phí vùng xa 1.000 |
| 2.000 gram, `LOCAL` | 2.600 cents | 6.400 cents | Vẫn 2 block |
| 0, âm, phân số, `NaN` hoặc vô cực | Throw `Invalid shipping weight` | Cùng lỗi | Không chấp nhận trọng lượng không hợp lệ |

Ở TypeScript, `zone` chỉ có hai giá trị khai báo. Tại runtime nếu một caller JavaScript đưa một chuỗi bất kỳ, code cũ xem nó là **không phải REMOTE** và không cộng phụ phí. Đừng âm thầm đổi hành vi này trong bản refactoring nếu mục tiêu là bảo toàn hợp đồng hiện hữu; việc tăng cường validation input bên ngoài nên được phân tích và thử nghiệm riêng.

## 4. Tham số hóa phần khác biệt bằng Rate Policy có tên

Hai hàm trên dùng cùng phép tính, khác **phí cơ bản** và **đơn giá mỗi block**. Ta có thể:

- Chọn một kiểu `ShippingRate` mô tả đúng hai giá trị đang biến đổi.
- Đặt logic chung trong hàm `calculateShippingFeeCents`.
- Giữ `quoteStandardShipping` và `quoteExpressShipping` là **entry point có tên nghiệp vụ**, chỉ truyền rate tương ứng vào lõi tính.

```ts
type ShippingRate = Readonly<{
  baseFeeCents: number;
  feePerStartedKgCents: number;
}>;

const STANDARD_RATE: ShippingRate = {
  baseFeeCents: 2_000,
  feePerStartedKgCents: 300
};

const EXPRESS_RATE: ShippingRate = {
  baseFeeCents: 5_000,
  feePerStartedKgCents: 700
};

function calculateShippingFeeCents(
  weightGrams: number,
  zone: ShippingZone,
  rate: ShippingRate
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return rate.baseFeeCents
    + billableKg * rate.feePerStartedKgCents
    + remoteSurchargeCents;
}

function quoteStandardShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  return calculateShippingFeeCents(weightGrams, zone, STANDARD_RATE);
}

function quoteExpressShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  return calculateShippingFeeCents(weightGrams, zone, EXPRESS_RATE);
}
```

Đây là **phiên bản thay thế** của hai hàm ở phần 3.1; khi triển khai, không để hai định nghĩa cùng tên trong cùng scope. Các wrapper vẫn nhận cùng tham số và trả số như trước; điểm thay đổi là **nơi chứa công thức**.

### Vì sao thiết kế này giữ luồng sử dụng rõ ràng?

Caller vẫn nêu được ý định:

```ts
type ShippingService = "STANDARD" | "EXPRESS";

function quoteForCheckout(
  service: ShippingService,
  weightGrams: number,
  zone: ShippingZone
): number {
  if (service === "EXPRESS") {
    return quoteExpressShipping(weightGrams, zone);
  }
  return quoteStandardShipping(weightGrams, zone);
}
```

Đọc hàm `quoteForCheckout`, người đọc thấy **dịch vụ được chọn** chứ không phải cách lắp ráp hệ số. Đọc hai wrapper, họ thấy **chính sách giá tương ứng**. Đọc hàm lõi, họ thấy **một công thức chung**. Mỗi tầng trả lời một câu hỏi khác nhau.

```mermaid
flowchart TD
    C["Checkout chọn loại dịch vụ"] --> D{"Loại dịch vụ?"}
    D -- "STANDARD" --> S["quoteStandardShipping"]
    D -- "EXPRESS" --> E["quoteExpressShipping"]
    S --> SR["STANDARD_RATE"]
    E --> ER["EXPRESS_RATE"]
    S --> F["calculateShippingFeeCents"]
    E --> F
    SR --> F
    ER --> F
    F --> V["Kiểm tra trọng lượng và block kg"]
    V --> Z["Áp phụ phí vùng xa chung"]
    Z --> R["Kết quả phí cents"]
```

**Không nên tự động** cho toàn bộ caller trực tiếp gọi `calculateShippingFeeCents(weight, zone, rate)`. Điều đó có thể khiến từng caller tự chọn hoặc tạo cấu hình giá, đưa quyền sở hữu chính sách ra khỏi nơi cần quản lý. Với bảng giá có cấu hình động, đối tượng sở hữu chính sách có thể là một service/repository; tuy nhiên caller vẫn nên thể hiện rõ “báo giá Standard hay Express”.

### Điều gì được tham số hóa, điều gì được giữ cố định?

| Quyết định | Nơi đặt trong bản refactor | Lý do |
| --- | --- | --- |
| Loại dịch vụ mà người dùng chọn | `quoteForCheckout` / use case | Giữ ý định và đường đi của nghiệp vụ |
| Hệ số Standard/Express | `STANDARD_RATE` / `EXPRESS_RATE` | Khác biệt có tên, dễ tìm |
| Validation trọng lượng | `calculateShippingFeeCents` | Quy tắc chung đã được xác nhận |
| Làm tròn theo block 1 kg | `calculateShippingFeeCents` | Thuật toán chung đã được xác nhận |
| Phụ phí REMOTE | `calculateShippingFeeCents` | Cùng chính sách trong ví dụ |
| Kiểu tiền tệ, thuế, giới hạn lớn nhất | Chưa thay đổi ở refactoring này | Cần hợp đồng nghiệp vụ riêng |

Nếu chính sách tương lai cho phép mỗi dịch vụ tự quyết định phụ phí vùng xa, ta có thể **mở rộng policy có chủ đích** sau khi có yêu cầu và test. Không cần đoán trước rồi tạo nhiều field cấu hình hiện chưa có công dụng.

## 5. Phân biệt các kiểu “phần khác biệt” để chọn kỹ thuật

Không phải mọi biến thể đều nên biểu diễn bằng một object chứa số. Dùng bảng sau để chọn mức trừu tượng phù hợp:

| Khác biệt chính | Cách xử lý có thể hợp lý | Ví dụ | Rủi ro cần tránh |
| --- | --- | --- | --- |
| **Giá trị/hằng số** | Tham số giá trị hoặc policy nhỏ, có tên | Phí cơ bản, hệ số theo kg | Truyền nhiều số “ma thuật” ở caller |
| **Một nhóm dữ liệu có ý nghĩa** | Parameter Object / Value Object | Khoảng thời gian, tiền + tiền tệ | Object trở thành túi dữ liệu không có ranh giới |
| **Thuật toán có thể thay thế** | Strategy hoặc callback thuần, hợp đồng rõ | Cách tính phụ phí theo vùng | Callback có tác dụng phụ ẩn hoặc quá nhiều nhánh |
| **Thứ tự tác dụng phụ** | Giữ quy trình riêng, chỉ trích phần thuần chung | Thanh toán rồi gửi email khác với gửi yêu cầu báo giá | Gom thành pipeline với cờ làm đổi xử lý lỗi |
| **Quy tắc nghiệp vụ khác nguồn sở hữu** | Giữ riêng, có thể chia sẻ primitive kỹ thuật | Chính sách phí giao hàng và phí hoàn tiền | Hai chính sách buộc thay đổi cùng nhau |
| **Nhiều nhánh nhỏ trong cùng use case** | Tên hàm rõ, điều kiện/enum dễ đọc | `STANDARD` hoặc `EXPRESS` | Mọi biến thể bị mã hóa thành dãy boolean |

### 5.1. Tham số giá trị khi khác nhau chỉ là số liệu

Ví dụ vừa trình bày dùng hai hệ số trong `ShippingRate`. Cách này thường dễ đọc hơn:

```ts
// Khó biết mỗi số và cờ có vai trò gì:
calculateFee(1001, "REMOTE", 5000, 700, true, false);
```

Thay bằng `quoteExpressShipping(1001, "REMOTE")`, caller không cần hiểu chi tiết hệ số. Các phần khác biệt vẫn nằm trong hai rate có tên.

### 5.2. Strategy khi khác nhau thực sự là thuật toán

Giả sử một đối tác áp phụ phí vùng xa theo **mức cố định**, đối tác khác theo **bảng giá nhiều vùng**. Đừng cố biến mọi thuật toán thành vô số cờ:

```ts
type ShippingContext = {
  weightGrams: number;
  zone: ShippingZone;
};

interface ZoneSurchargePolicy {
  surchargeCents(context: ShippingContext): number;
}

class FixedRemoteSurcharge implements ZoneSurchargePolicy {
  surchargeCents({ zone }: ShippingContext): number {
    return zone === "REMOTE" ? 1_000 : 0;
  }
}
```

Đoạn này **minh họa một lựa chọn kiến trúc cho yêu cầu khác**, không phải phần cần thiết của refactoring phí Standard/Express hiện tại. Khi thuật toán thật sự thay đổi theo từng nhà cung cấp, đối tượng policy có thể giúp tách quyết định và kiểm thử. Nếu chỉ có một thuật toán ngắn và ổn định, thêm interface, class và dependency injection sẽ làm tăng độ phức tạp không đáng.

### 5.3. Đừng “tham số hóa” cả các quy trình khác ngữ nghĩa

Hai luồng:

- **Đặt đơn:** xác thực → giữ tồn kho → thu tiền → ghi đơn → gửi xác nhận.
- **Hoàn tiền:** xác thực → tính khoản hoàn → hoàn tiền → ghi sổ → gửi thông báo.

Chúng có vẻ giống dạng “validate → call gateway → save → notify”, nhưng khác **thứ tự nghiệp vụ, bù trừ, khả năng retry, lỗi và chủ sở hữu chính sách**. Gom thành một hàm:

```ts
// Phản ví dụ: ý định và side effects trở nên khó quan sát.
async function executeWorkflow(
  input: unknown,
  isRefund: boolean,
  shouldReserve: boolean,
  shouldNotify: boolean,
  retryCount: number
): Promise<void> {
  // Nhiều nhánh có thể che giấu các chính sách lỗi độc lập.
}
```

không đương nhiên cải thiện thiết kế. Một quyết định hợp lý hơn có thể là giữ **hai use case riêng**, chỉ chia sẻ những phép tính thuần, adapter hoặc thao tác kỹ thuật đã được xác nhận có cùng hợp đồng.

## 6. Chống “Boolean blindness”: caller phải tự nói lên ý định

**Boolean blindness** là khó khăn khi giá trị `true`/`false` không làm rõ lựa chọn nghiệp vụ. Khi code đang được trích chung, nhiều boolean thường là dấu hiệu abstraction chứa quá nhiều trách nhiệm hoặc bị đặt sai cấp.

So sánh:

```ts
// Người đọc phải tìm định nghĩa để đoán từng boolean.
await processNotification(order, true, false, true);

// Tên hàm cho thấy nghiệp vụ cụ thể.
await sendOrderConfirmation(order);
```

Hoặc nếu có một lựa chọn thực sự thuộc cùng một thao tác:

```ts
type NotificationChannel = "EMAIL" | "SMS";

function requestNotification(
  orderId: string,
  channel: NotificationChannel
): void {
  // Ghi nhận yêu cầu gửi theo kênh đã chọn.
}

requestNotification("O-100", "EMAIL");
```

Một enum/discriminated union có tên có thể rõ hơn boolean, nhưng vẫn phải xem liệu hai kênh có cùng **hợp đồng lỗi, retry, format và vòng đời** không. Nếu quá khác nhau, các entry point riêng như `sendEmailReceipt` và `sendSmsUpdate` có thể tốt hơn.

**Quy tắc thực hành:** đặt quyết định nghiệp vụ ở nơi có đủ ngữ cảnh để lựa chọn; đặt sự khác biệt kỹ thuật bên trong policy thích hợp; đừng buộc mọi caller phải lắp ráp biến thể chi tiết.

## 7. Kiểm chứng refactoring bằng test trước và sau

Refactoring phải bảo vệ **hành vi quan sát được**. Đối với phép tính thuần, điều này chủ yếu gồm kết quả và lỗi. Với workflow có tác dụng phụ, còn phải bảo vệ số lần gọi, thứ tự, transaction, thời điểm đọc trạng thái và ngoại lệ.

### 7.1. Characterization test cho hai luồng phí

Ví dụ dùng **Vitest**. Các hàm `quoteStandardShipping` và `quoteExpressShipping` được định nghĩa ở hai **phiên bản trước/sau thay thế nhau**; bộ test này chạy trên một phiên bản tại một thời điểm.

```ts
import { describe, expect, it } from "vitest";

describe("shipping quote contracts", () => {
  it("Standard giữ quy tắc block và phụ phí", () => {
    expect(quoteStandardShipping(1000, "LOCAL")).toBe(2300);
    expect(quoteStandardShipping(1001, "LOCAL")).toBe(2600);
    expect(quoteStandardShipping(1001, "REMOTE")).toBe(3600);
    expect(quoteStandardShipping(2000, "LOCAL")).toBe(2600);
  });

  it("Express giữ quy tắc block và phụ phí", () => {
    expect(quoteExpressShipping(1000, "LOCAL")).toBe(5700);
    expect(quoteExpressShipping(1001, "LOCAL")).toBe(6400);
    expect(quoteExpressShipping(1001, "REMOTE")).toBe(7400);
    expect(quoteExpressShipping(2000, "LOCAL")).toBe(6400);
  });

  it("cả hai giữ lỗi đầu vào theo hợp đồng hiện tại", () => {
    for (const weight of [
      0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY
    ]) {
      expect(() => quoteStandardShipping(weight, "LOCAL"))
        .toThrow("Invalid shipping weight");
      expect(() => quoteExpressShipping(weight, "LOCAL"))
        .toThrow("Invalid shipping weight");
    }
  });
});
```

Một dấu hiệu test tốt là có **điểm biên**. Nếu chỉ kiểm tra 1.000 gram, một bản sửa sai dùng `Math.round` thay vì `Math.ceil` có thể vẫn được test chấp nhận. Trường hợp 1.001 gram giúp phân biệt hai phép làm tròn.

Nếu hệ thống thật cho phép khối lượng lên tới giới hạn có thể gây tràn số tiền, cần bổ sung kiểm tra `Number.isSafeInteger(result)`, giới hạn khối lượng và kiểu tiền tệ phù hợp. Nhưng đó là **yêu cầu thay đổi hành vi riêng** nếu các kiểm tra chưa tồn tại trong phiên bản cũ.

### 7.2. Test tại caller: ý định phải còn rõ

Kiểm tra một đường sử dụng cụ thể thay vì chỉ hàm lõi:

```ts
describe("checkout shipping choice", () => {
  it("chọn đúng chính sách Standard hoặc Express", () => {
    expect(quoteForCheckout("STANDARD", 1001, "REMOTE"))
      .toBe(3600);
    expect(quoteForCheckout("EXPRESS", 1001, "REMOTE"))
      .toBe(7400);
  });
});
```

Sau khi tham số hóa, nếu một caller vô tình sử dụng `STANDARD_RATE` cho Express, test chung của `calculateShippingFeeCents` có thể vẫn xanh; test ở cấp use case sẽ phát hiện lựa chọn chính sách sai.

### 7.3. Không chỉ so sánh hai hàm mới với nhau

Một test kiểu:

```ts
// Chưa đủ để chứng minh bảo toàn hành vi.
expect(calculateShippingFeeCents(1001, "LOCAL", STANDARD_RATE))
  .toBe(quoteStandardShipping(1001, "LOCAL"));
```

có thể xanh ngay cả khi cả hai đường mới đều dùng **cùng công thức sai**. Hãy dùng kỳ vọng độc lập từ yêu cầu nghiệp vụ hoặc baseline đã được xác nhận (`2600` cents trong ví dụ), đồng thời kiểm tra đường sử dụng, lỗi và dữ liệu biên. Với hệ thống quan trọng, đối chiếu mẫu dữ liệu thực tế đã ẩn danh và contract test cũng có ích nếu được phép sử dụng.

### 7.4. Nếu thuật toán có side effect

Khi tham số hóa các thao tác đọc/ghi, cần test thêm:

| Khía cạnh | Dấu hiệu thay đổi sai | Test nên có |
| --- | --- | --- |
| **Thứ tự** | Gửi email trước khi lưu đơn | Fake ghi trace `save → notify` |
| **Số lần gọi** | Callback được gọi hai lần do retry không chủ ý | Spy kiểm tra call count |
| **Ngoại lệ** | Bản refactor catch rồi trả giá trị mặc định | Test lỗi được propagate đúng |
| **Bất đồng bộ** | Bỏ `await`, hàm trả trước khi I/O hoàn tất | Promise điều khiển được để kiểm tra thứ tự |
| **Transaction** | Đọc dữ liệu ngoài transaction, thay thời điểm commit | Integration test transaction/rollback |
| **Mặc định** | `undefined` hoặc `null` bị xử lý khác | Test các lựa chọn mà hợp đồng thực hỗ trợ |

Những kiểm thử này cần thiết khi phần trùng lặp **không còn thuần túy là công thức**. Không nên bổ sung side effect vào một helper thuần chỉ để tránh vài dòng lặp.

## 8. Kế hoạch refactor từng bước, hạn chế rủi ro

```mermaid
flowchart TD
    A["Phát hiện đoạn mã giống nhau"] --> B["So sánh ngữ nghĩa và lý do thay đổi"]
    B --> C{"Có chung hợp đồng thật sự?"}
    C -- "Không" --> D["Giữ riêng; đặt tên/test cho rõ"]
    C -- "Chưa rõ" --> E["Xem lịch sử PR, bug, tài liệu, hỏi nghiệp vụ"]
    E --> B
    C -- "Có" --> F["Đánh dấu phần chung và phần biến thể"]
    F --> G["Viết characterization test và test caller"]
    G --> H["Trích lõi chung; đặt biến thể vào policy có tên"]
    H --> I["Giữ entry point nghiệp vụ, chuyển caller khi cần"]
    I --> J["Kiểm thử kết quả, lỗi, tác dụng phụ"]
    J --> K{"Dễ hiểu, dễ thay đổi hơn?"}
    K -- "Chưa" --> L["Điều chỉnh/hoàn tác abstraction"]
    K -- "Có" --> M["Ghi nhận quyền sở hữu và giới hạn policy"]
```

### Bước 1 — Chọn cặp trùng lặp có vấn đề thực tế

Không cần xử lý tất cả đoạn mã mà công cụ báo giống nhau. Ưu tiên nơi **có cùng một quy tắc bị cập nhật thiếu, thường đổi, gây lỗi hoặc làm review khó**. Ghi giả thuyết cụ thể, ví dụ: “Hai dịch vụ giao hàng cùng áp quy tắc block 1 kg; chỉnh quy tắc phải sửa hai hàm.”

### Bước 2 — Lập bảng phần chung/phần khác

Đánh dấu validation, công thức, dữ liệu, giá trị cấu hình, side effect và lý do thay đổi. Hỏi: “Nếu điều kiện A đổi, B có bắt buộc đổi theo không?” Không dựa chỉ vào việc hai đoạn hiện có cùng cú pháp.

### Bước 3 — Khóa hợp đồng bằng test

Viết test cho **cả hai biến thể** với đầu vào đại diện, điểm biên, lỗi và hành vi bên ngoài. Trong ca minh họa, kiểm tra trọng lượng 1.000/1.001/2.000 gram, vùng LOCAL/REMOTE và lỗi đầu vào. Nếu caller lựa chọn một biến thể theo nghiệp vụ, test tại caller nữa.

### Bước 4 — Trích một phần bất biến nhỏ

Tách phần lặp đã được xác nhận thành helper có tên mô tả **nhiệm vụ thật**. Đưa đúng những giá trị thay đổi vào policy có tên; giữ validation và phép tính chung ở một nơi. Không tạo một “universal processor” nhận hàng chục cờ để gộp mọi khả năng tương lai.

### Bước 5 — Giữ đường sử dụng có tên nghiệp vụ

Ưu tiên `quoteStandardShipping` và `quoteExpressShipping` thay vì để mọi caller tự lắp `baseFeeCents` và `feePerStartedKgCents`. Nếu chữ ký công khai cần thay, có thể giữ adapter trong giai đoạn migration. **Một lớp/hàm mới ít dòng hơn không phải tiêu chí đủ**; caller phải dễ hiểu hơn hoặc ít nhất không kém rõ.

### Bước 6 — Kiểm thử và so sánh phạm vi thay đổi

Chạy test trước/sau, kiểm tra số điểm sửa khi thay quy tắc chung và khi thay một biến thể riêng. Nếu đổi giá Express lại phải sửa Standard hoặc ngược lại, có thể policy đang trộn trách nhiệm. Nếu sửa quy tắc chung phải sửa nhiều helper, refactoring chưa giải quyết nguồn trùng lặp.

## 9. Khi nào **không** nên tham số hóa hai đoạn giống nhau?

### 9.1. Hai chính sách chỉ tình cờ dùng chung công thức

Giả sử `calculateCustomerDiscount` và `calculateSupplierRebate` đều đang tính `amount * 0.05`. Mức 5% hiện tại giống nhau nhưng:

- **Giảm giá khách hàng** do chính sách marketing quyết định.
- **Khoản hoàn lại nhà cung cấp** do hợp đồng mua hàng quyết định.
- Hai quy tắc có thể dùng **điều kiện làm tròn, thời điểm hiệu lực và giới hạn** khác nhau.

Gom cả hai vào `calculateFivePercentAdjustment` chỉ vì cùng công thức sẽ khiến sửa chính sách marketing có nguy cơ ảnh hưởng hợp đồng nhà cung cấp. Trong trường hợp này, **giữ hai policy có tên riêng** có thể đúng hơn. Nếu có một primitive nhân tỷ lệ được chia sẻ, hãy giữ nó thật nhỏ và không gọi nó là “quy tắc nghiệp vụ chung”.

### 9.2. Trình tự tương tự nhưng ranh giới lỗi khác nhau

Hai luồng có cùng số bước nhưng một luồng **rollback khi gửi email thất bại**, luồng khác **không rollback**, thì không cùng hợp đồng điều phối. Nếu biến thể phải cung cấp các callback như `beforeCommit`, `afterCommit`, `onError`, `onRollback`, `onTimeout`, độ phức tạp có thể đã vượt quá lợi ích của việc gộp. Có thể chỉ chia sẻ phép kiểm tra hoặc chuyển đổi dữ liệu, còn **luồng nghiệp vụ để riêng**.

### 9.3. Khác biệt cứ tăng dần thành cấu hình khổng lồ

```ts
type UniversalProcessOptions = {
  isExpress?: boolean;
  isRefund?: boolean;
  shouldNotify?: boolean;
  shouldReserveStock?: boolean;
  feeRate?: number;
  legacyMode?: boolean;
  skipValidation?: boolean;
};
```

Đây là tín hiệu có thể đã trộn nhiều use case. Số lượng tổ hợp cờ tăng nhanh, test mọi đường trở nên khó và người đọc không biết một lời gọi thực hiện những gì. Xem lại ranh giới: chia use case, tách policy, hoặc chấp nhận một ít trùng lặp có chủ đích.

### 9.4. Thay một dạng dữ liệu đơn giản bằng kiến trúc quá nặng

Chỉ hai hàm ngắn, ổn định, không có lịch sử bug và khác nhau về ý nghĩa có thể không đáng đưa vào hệ thống class/interface/registry phức tạp. **Chi phí hiểu abstraction** cũng là chi phí bảo trì. Giảm 10 dòng nhưng tăng 6 file, nhiều dependency và điều kiện runtime không nhất thiết là cải thiện.

## 10. Bẫy thiết kế cần review kỹ

| Bẫy | Vì sao có hại? | Cách xử lý |
| --- | --- | --- |
| **Boolean Flag** | `true/false` che biến thể và nhánh bên trong | Entry point có tên, enum hoặc policy có nghĩa |
| **Magic Numbers ở caller** | Người dùng API phải nhớ vị trí/hệ số | Hằng số/policy có tên và nơi sở hữu rõ |
| **Premature abstraction** | Hai chính sách đang giống nhau bị buộc thay đổi cùng nhau | Đối chiếu lý do thay đổi trước khi gom |
| **Speculative generality** | Thêm tùy chọn chưa có yêu cầu, tăng nhánh và test | Chỉ tham số hóa biến thể đã có bằng chứng |
| **Leaky abstraction** | Helper chung buộc hiểu nội bộ nhiều lớp khác | Giới hạn hợp đồng bằng dữ liệu/ý nghĩa rõ |
| **Feature Envy** | Helper mới liên tục đọc sâu trường của một đối tượng | Xem xét Move Method hoặc chuyển hành vi về nơi sở hữu dữ liệu |
| **Shotgun Surgery mới** | Sửa một chính sách phải chạm nhiều adapter/policy | Xác định một nguồn chính sách và mapping tối thiểu |
| **Thay đổi thứ tự/ngoại lệ** | Kết quả happy path giống nhưng lỗi khác | Trace/test đường lỗi và tác dụng phụ |
| **Tập trung mọi biến thể** | Hàm lõi đầy `if/else` đặc thù | Strategy theo nhu cầu hoặc giữ use case riêng |

### Vấn đề tên gọi

Tên `calculateCommon` hoặc `doSharedThing` không nói được **điều gì thật sự chung**. `calculateShippingFeeCents` cho thấy logic tính phí giao hàng, còn `quoteStandardShipping`/`quoteExpressShipping` giữ ý định của caller. Khi chọn tên, cần phân biệt **đơn vị tiền**, loại dịch vụ, thời điểm lấy giá và phạm vi chính sách nếu chúng ảnh hưởng ý nghĩa.

### Vấn đề trạng thái mutable

Trong ví dụ, `ShippingRate` chỉ được đọc và tạo tại module. `Readonly<T>` là ràng buộc **kiểu nông** ở TypeScript; ở runtime object vẫn có thể bị chỉnh sửa nếu nơi khác nắm tham chiếu. Nếu rate được chia sẻ qua nhiều module hoặc đọc từ cấu hình ngoài, cần quyết định quyền sở hữu, validation và cơ chế snapshot. Một refactoring thuần không nên tự ý làm hai luồng dùng chung mutable object có thể bị thay giữa phép tính.

## 11. Đánh giá hiệu quả bằng bằng chứng và chỉ số

Không có chỉ số nào một mình chứng minh việc gom code là đúng. Có thể dùng các tín hiệu sau để **ưu tiên và đánh giá**:

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số bản sao cùng công thức | Rủi ro cập nhật lệch | Đoạn giống cú pháp có thể khác nghiệp vụ |
| Số nơi phải sửa cho một quy tắc | Mức độ Shotgun Surgery | Thay đổi hợp lệ có thể ảnh hưởng nhiều nơi |
| Lịch sử PR/bug | Có từng bỏ sót bản sao hay không | Một commit lớn không chứng minh các thay đổi cùng lý do |
| Số tham số/cờ của helper | Helper có đang ôm nhiều biến thể? | Nhiều tham số đôi khi phản ánh nghiệp vụ thật |
| Độ phức tạp nhánh, số policy | Chi phí hiểu/kiểm thử đường đi | Ít nhánh không bảo đảm ngữ nghĩa đúng |
| Khả năng test từng use case | Dễ xác minh chính sách và lựa chọn biến thể | Thiếu test có thể do test debt, không chỉ do abstraction |
| Số phụ thuộc giữa module | Nguy cơ coupling do dùng chung helper | Một phụ thuộc chung hợp lý vẫn có thể cần thiết |

Một tiêu chí quan trọng sau refactoring là thử hai thay đổi giả định:

- **Thay quy tắc chung**: “tính block theo 500 gram cho cả hai dịch vụ”. Chỉ cần sửa nơi sở hữu công thức và test chung, trong khi test use case bảo vệ lựa chọn chính sách.
- **Thay biến thể riêng**: “Express đổi phí cơ bản từ 5.000 lên 5.500”. Chỉ cần sửa policy Express và kỳ vọng liên quan, Standard không phải thay đổi.

Nếu kết quả đúng như vậy, ranh giới đã hỗ trợ cả **tái sử dụng** lẫn **biến đổi độc lập**. Nếu không, cần xem lại mô hình.

## 12. Bài tập vận dụng

### Bài tập A — Phần nào đáng tham số hóa?

Hai hàm `calculateMemberDelivery` và `calculateGuestDelivery` cùng validate trọng lượng, dùng block 1 kg và cùng phụ phí vùng xa, nhưng khách thành viên được giảm 15% với quy tắc làm tròn **do chương trình khách hàng thân thiết sở hữu**. Bạn sẽ dùng chung phần nào và đặt phần khác ở đâu?

*Gợi ý:* Có thể dùng chung phép tính phí vận chuyển cơ bản đã được xác nhận, nhưng chính sách giảm giá và làm tròn thuộc loyalty policy riêng. Đừng nhét `isMember` và `discountRate` vào tất cả caller nếu nghiệp vụ có ranh giới rõ.

### Bài tập B — Hai đoạn trùng cú pháp nhưng khác nguồn thay đổi

Hàm thuế và hàm phí dịch vụ đều dùng `Math.round(amount * 0.1)`. Người phát triển muốn tạo `calculateTenPercent` cho cả hai. Cần đặt câu hỏi nào trước khi đồng ý?

*Gợi ý:* Thuế/phí có cùng cơ quan hoặc chủ sở hữu quy tắc? Cùng thời điểm, đơn vị, base amount, quy ước làm tròn và điều kiện miễn giảm? Nếu chúng đổi độc lập, nên giữ policy riêng dù hiện cùng phép nhân.

### Bài tập C — Refactor làm caller khó đọc

Một PR thay hai hàm `sendOrderConfirmation` và `sendShippingUpdate` bằng `notify(order, true, false, 2, undefined)`. Số dòng giảm nhưng review khó hơn. Đề xuất cải thiện.

*Gợi ý:* Giữ entry point nghiệp vụ có tên; chỉ trích việc dùng chung thật sự như format địa chỉ hoặc adapter gửi nếu hợp đồng giống nhau. Các biến thể rõ ràng có thể dùng enum/policy nhỏ thay vì cờ không tên.

### Bài tập D — Test chỉ kiểm tra phép tính chung

Sau refactor, tất cả test của `calculateShippingFeeCents` đều xanh, nhưng checkout lại báo phí Standard cho đơn Express. Vì sao test vẫn xanh, và cần thêm test gì?

*Gợi ý:* Hàm lõi đúng không chứng minh caller chọn đúng rate. Thêm test ở `quoteExpressShipping` và `quoteForCheckout`, dùng các giá trị đủ khác nhau để phát hiện mapping sai.

### Bài tập E — Nên gộp workflow không?

Hai luồng đăng ký gói và hủy gói có ba bước nhìn giống nhau: validate → ghi trạng thái → gửi sự kiện. Một bên phải rollback khi event lỗi, bên kia giữ trạng thái và retry event. Có nên đưa hết vào một pipeline chung với callback `onError`?

*Gợi ý:* Chưa đủ cơ sở. Hai luồng khác hợp đồng lỗi và transaction. Có thể chỉ chia sẻ những phép kiểm tra/hạ tầng tương đương, để riêng thứ tự và chính sách retry có ý nghĩa nghiệp vụ.

### Mẫu ghi nhận quyết định refactoring Duplicate Code

```text
Cặp ứng viên:       quoteStandardShipping / quoteExpressShipping
Điểm chung:          Validation weight, block 1 kg, phụ phí REMOTE
Điểm khác:           baseFeeCents, feePerStartedKgCents
Giả thuyết:          Hai luồng cùng chính sách cân nặng và vùng xa
Bằng chứng:          Yêu cầu nghiệp vụ, code, PR lịch sử, test biên
Phản chứng cần tìm:  Express có giới hạn cân nặng/phụ phí riêng?
Thiết kế đề xuất:    calculateShippingFeeCents(weight, zone, rate)
Biến thể có tên:     STANDARD_RATE / EXPRESS_RATE
Entry point giữ:     quoteStandardShipping / quoteExpressShipping
Hợp đồng giữ:        Kết quả, Invalid shipping weight, chữ ký cũ
Test:                1000/1001/2000 g, LOCAL/REMOTE, lỗi, caller
Tiêu chí thành công: Quy tắc chung 1 nơi, thay rate riêng độc lập
Không thực hiện:     Thêm thuế, giới hạn cân nặng hay đổi số học
```

## Ghi nhớ

**Tham số hóa phần khác biệt** chỉ hiệu quả khi đã xác nhận hai đoạn mã thật sự cùng một quy tắc và các khác biệt có ranh giới rõ. Hãy giữ **phần bất biến** trong một lõi có tên, biểu diễn **phần thay đổi** bằng tham số hoặc policy phù hợp, và bảo vệ **ý định ở caller** bằng những entry point nghiệp vụ dễ đọc. Đừng dùng Boolean Flag hay một workflow tổng quát để che giấu những chính sách khác nguồn sở hữu. Với **Duplicate Code**, luôn kiểm chứng bằng ngữ cảnh, test đầu vào/đầu ra, lỗi, lịch sử thay đổi và tác động lên coupling; refactoring tốt giúp sửa một quy tắc ở đúng một nơi **mà không buộc các nghiệp vụ khác nhau phải thay đổi cùng nhau**.
