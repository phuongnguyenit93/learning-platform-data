# Xử lý đơn vị đo, tiền tệ và múi giờ khi dữ liệu có ngữ nghĩa riêng

Trong phần mềm nghiệp vụ, `1.25`, `150000` và `2026-01-01T09:00:00` có thể chỉ là `number` và `string`. Nhưng để hiểu đúng, người đọc phải biết đó là **1,25 kilogram hay gram**, **150.000 đồng hay 150.000 cent**, và **09:00 ở đâu, là thời điểm đã xảy ra hay giờ hẹn tương lai**. Kiểu nguyên thủy không mang đủ thông tin để ngăn mọi lỗi sử dụng.

Đó là một dạng **Primitive Obsession (ám ảnh kiểu nguyên thủy)**: cùng một kiểu dữ liệu biểu diễn các khái niệm có quy tắc khác nhau, khiến kiểm tra đơn vị, tiền tệ và thời gian nằm rải rác trong code. Tên biến có thể giúp đọc hiểu; khi rủi ro đáng kể, ta còn cần hợp đồng, kiểu hoặc đối tượng giá trị giữ ngữ nghĩa nhất quán.

Bài này thuộc chương **Ám ảnh kiểu nguyên thủy** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu không phải thay toàn bộ `number` và `string` bằng class. Mục tiêu là nhận diện rủi ro bằng **ngữ cảnh, test và bằng chứng thay đổi**, sau đó chọn refactoring phù hợp, đồng thời hiểu mối liên hệ với **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **đại lượng**, **đơn vị biểu diễn**, **độ chính xác** và **quy tắc làm tròn**.
- Phát hiện lời gọi sai gram/kilogram dù TypeScript vẫn cho qua vì cùng kiểu `number`.
- Biểu diễn tiền bằng số tiền cùng **mã tiền tệ**, kiểm soát đơn vị nhỏ nhất, phép cộng và quy đổi.
- Phân biệt **instant**, **ngày giờ địa phương**, **ngày lịch**, **duration**, **UTC offset** và **múi giờ IANA**.
- Phân tích lỗi lịch hẹn ở thời điểm chuyển giờ mùa hè (DST) và ngày báo cáo lệch UTC.
- Quyết định nơi cần **Value Object**, nơi chỉ cần hàm chuyển đổi rõ tên và nơi nên giữ primitive.
- Lập kế hoạch refactoring, test và chuyển đổi contract mà không âm thầm thay đổi hành vi.

## 2. Một đơn hàng có ba trường dễ bị hiểu sai

Giả sử hệ thống nhận một request báo giá và đặt lịch giao:

~~~typescript
type RawCheckoutRequest = {
  weight: number;
  total: number;
  deliverAt: string;
};
~~~

Dữ liệu ví dụ:

~~~json
{
  "weight": 1.25,
  "total": 150000,
  "deliverAt": "2026-01-01T09:00:00"
}
~~~

Ba câu hỏi bắt buộc:

| Trường | Ý nghĩa chưa rõ | Lỗi thực tế có thể xảy ra |
| --- | --- | --- |
| `weight` | Gram, kilogram hay pound? | Nhầm đơn vị và tính phí sai |
| `total` | VND, USD, cent hay một giá trị sau quy đổi? | Cộng tiền không tương thích, sai thanh toán |
| `deliverAt` | Instant hay 09:00 theo nơi giao? Time zone nào? | Sai giờ hoặc ngày, đặc biệt quanh DST |

Không thể giải quyết tất cả bằng cách đổi tên `weight` thành `weightKg`. Tên là một tầng bảo vệ, nhưng code vẫn có thể truyền `weightKg` vào hàm nhận `weightGrams: number` vì hai giá trị đều có kiểu `number`.

### Sơ đồ chuyển dữ liệu theo ngữ nghĩa

~~~mermaid
flowchart LR
  A["HTTP / JSON / CSV<br/>number, string"] --> B["Kiểm tra & chuẩn hóa ranh giới"]
  B --> W["Weight<br/>đơn vị rõ"]
  B --> M["Money<br/>amount + currency"]
  B --> T["Instant / LocalDateTime<br/>timezone rõ"]
  W --> C["Tính phí giao"]
  M --> C
  T --> D["Đặt lịch giao"]
  C --> E["Order / Event"]
  D --> E
~~~

Sơ đồ minh họa một cách thiết kế. Không có quy định mọi hệ thống phải tạo ba class độc lập. Điều quan trọng là **không để nhiều service tự đoán ý nghĩa dữ liệu thô theo những cách khác nhau**.

## 3. Khi nào kiểu nguyên thủy bắt đầu tạo rủi ro?

Một `number` biểu diễn bộ đếm vòng lặp hoặc một `string` biểu diễn nhãn giao diện không nhất thiết là code smell. Primitive Obsession đáng điều tra khi:

1. Nhiều caller tự viết phép chuyển đổi `kg * 1000`, `usd * 100` hay `Date.parse(...)`.
2. Hàm nhận nhiều số dễ bị đổi vị trí nhưng có ý nghĩa khác: gram, centimet, đồng, giây.
3. Các phép toán trộn các đại lượng không tương thích mà compiler không phát hiện.
4. Có nhiều đoạn kiểm tra lặp lại: `weight > 0`, mã tiền hỗ trợ, ngày hợp lệ.
5. Một thay đổi hợp đồng của đối tác khiến nhiều lớp phải sửa cùng một quy tắc.
6. Bug production hoặc test thất bại do nhầm đơn vị, múi giờ hay làm tròn.

Ví dụ:

~~~typescript
function createQuote(
  weight: number,
  shippingFee: number,
  declaredValue: number,
  deliverAt: string
): number {
  return weight + shippingFee + declaredValue;
}
~~~

Phép cộng trên chỉ hợp lệ nếu ba số cùng một đại lượng và đơn vị, điều mà tên và kiểu không chứng minh. Trong ví dụ này, **cộng trọng lượng với tiền là sai thứ nguyên**. Một kiểu dữ liệu mạnh hơn có thể giúp lỗi như vậy bị phát hiện sớm.

## 4. Đơn vị đo: đại lượng khác đơn vị biểu diễn

**Đại lượng** nói lên điều gì được đo (khối lượng, chiều dài, thể tích, nhiệt độ, thời lượng). **Đơn vị** nói lên cách biểu diễn giá trị (gram, kilogram, centimet, mét, giây).

| Đại lượng | Đầu vào từ bên ngoài | Đơn vị nội bộ có thể chọn | Điều cần xác nhận |
| --- | --- | --- | --- |
| Khối lượng kiện hàng | 1,25 kg | 1.250 g | Độ chính xác đo và làm tròn |
| Chiều dài | 35 cm | 350 mm | Dung sai và nguồn đo |
| Khoảng cách giao hàng | 12,4 km | 12.400 m | Khoảng cách đường bộ hay đường chim bay? |
| Thời lượng | 90 phút | 5.400 giây | Duration hay lịch địa phương? |
| Nhiệt độ | 25°C | Kiểu nhiệt độ có đơn vị | Chuyển đổi có độ dời, không chỉ nhân hệ số |

Một đơn vị chuẩn nội bộ giúp giảm chuyển đổi. Nhưng phải có **định nghĩa rõ ở ranh giới** và quy tắc cho phần thập phân.

### 4.1. Lỗi nhầm đơn vị dù kiểm tra kiểu vẫn đạt

~~~typescript
function calculateWeightFeeVnd(weightGrams: number): number {
  return Math.ceil(weightGrams / 1_000) * 5_000;
}

const weightKg = 1.25;

const feeVnd = calculateWeightFeeVnd(weightKg);
// Hàm cần 1.250 gram nhưng được truyền 1,25 kilogram.
~~~

Theo công thức giả định, phí đúng cho 1.250 gram là **10.000 VND**. Khi truyền `1.25`, kết quả là **5.000 VND**. Không phải công thức sai; chính thông tin đơn vị đã bị mất.

### 4.2. Giữ ngữ nghĩa bằng Weight Value Object

~~~typescript
class Weight {
  private constructor(public readonly grams: number) {}

  static fromGrams(value: number): Weight {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("Weight must be positive whole grams");
    }
    return new Weight(value);
  }

  static fromKilograms(value: number): Weight {
    if (!Number.isFinite(value) || value <= 0) {
      throw new Error("Weight in kg must be positive");
    }

    const rawGrams = value * 1_000;
    const rounded = Math.round(rawGrams);

    if (
      !Number.isSafeInteger(rounded) ||
      Math.abs(rawGrams - rounded) > 1e-7
    ) {
      throw new Error("Weight requires sub-gram precision");
    }

    return Weight.fromGrams(rounded);
  }
}

function calculateWeightFeeVnd(weight: Weight): number {
  return Math.ceil(weight.grams / 1_000) * 5_000;
}

const weight = Weight.fromKilograms(1.25);
const feeVnd = calculateWeightFeeVnd(weight); // 10_000
~~~

Hai factory có tên nói rõ hợp đồng. Bên trong dùng gram nguyên để tránh lẫn đơn vị. Cơ chế kiểm tra sai số nhỏ chỉ phục vụ cách chuyển đổi trong ví dụ; **không phải quy tắc đo lường mặc định cho mọi dự án**.

Nếu hệ thống cần chấp nhận 0,1 gram, không thể ép quy tắc “gram nguyên” rồi coi đó là refactoring trung lập. Cần đổi biểu diễn hoặc đơn vị chuẩn theo hợp đồng thật. `readonly` của TypeScript hỗ trợ kiểm tra kiểu, nhưng dữ liệu từ JSON vẫn phải được kiểm tra tại runtime.

### 4.3. Cẩn trọng với quy tắc làm tròn

Với dữ liệu `1.2504 kg`, có thể có nhiều chính sách:

- Từ chối vì vượt quá ba chữ số thập phân theo kilogram.
- Làm tròn tới gram gần nhất nếu được phép.
- Làm tròn lên từng 100 gram hoặc 1 kilogram cho mục đích tính cước.

Những lựa chọn này thay đổi kết quả. Không tự thay `Math.ceil` bằng `Math.round` khi tách lớp. Hãy xác định **ai sở hữu quy tắc, làm tròn ở bước nào và input nào được chấp nhận**.

## 5. Tiền tệ: số tiền không chỉ là một con số

`150000` không thể tự cho biết đây là đồng Việt Nam hay cent Mỹ. Một khoản tiền cần ít nhất **giá trị và tiền tệ**. Trong nhiều ứng dụng còn cần biết đó là **giá niêm yết, tổng phải trả, khoản hoàn tiền, thuế, hay giá đã chốt**.

### 5.1. Tránh tính tiền bằng số thực không kiểm soát

JavaScript sử dụng dạng dấu chấm động nhị phân cho `number`. Một số thập phân không được biểu diễn chính xác:

~~~typescript
0.1 + 0.2 === 0.3; // false
~~~

Nếu cần số tiền chính xác, có thể dùng **số nguyên ở đơn vị nhỏ nhất** hoặc thư viện số thập phân với chính sách làm tròn rõ. Mức chính xác phụ thuộc tiền tệ và sản phẩm.

Không được mặc định mọi đồng tiền có hai chữ số thập phân:

| Khoản tiền | Diễn giải | Đơn vị nhỏ nhất minh họa |
| --- | --- | --- |
| 150.000 VND | 150.000 đồng | 150.000 đơn vị nguyên |
| 12,34 USD | 12 đô la 34 cent | 1.234 cent |
| 0,99 USD | 99 cent | 99 cent |

VND thường có **0 chữ số thập phân** theo mã tiền ISO 4217, trong khi USD thường có **2**. Cổng thanh toán có thể có quy ước cụ thể nên phải kiểm tra contract của hệ thống đang sử dụng.

### 5.2. Một Money Value Object

~~~typescript
type Currency = "VND" | "USD";

class Money {
  private constructor(
    public readonly currency: Currency,
    public readonly minorUnits: bigint
  ) {}

  static ofMinor(currency: Currency, minorUnits: bigint): Money {
    return new Money(currency, minorUnits);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
    return Money.ofMinor(
      this.currency,
      this.minorUnits + other.minorUnits
    );
  }
}

const subtotal = Money.ofMinor("VND", 150_000n);
const shipping = Money.ofMinor("VND", 25_000n);
const total = subtotal.add(shipping);
// 175_000 đơn vị nhỏ nhất VND

const usd = Money.ofMinor("USD", 1_234n);
subtotal.add(usd); // Ném lỗi vì khác loại tiền.
~~~

Kiểu `bigint` tránh sai số dấu chấm động trong phép cộng số nguyên, nhưng **không tự hỗ trợ JSON**: `JSON.stringify` không thể trực tiếp serialize `bigint` theo cách thông thường. Phải chuyển thành dạng chuỗi hoặc schema đã thỏa thuận ở ranh giới API.

Đối tượng trên cho phép số âm vì một số nghiệp vụ cần khoản hoàn tiền hoặc chênh lệch. Nếu **giá bán sản phẩm** phải không âm, đó là bất biến của giá bán, không nhất thiết là bất biến chung của mọi `Money`.

### 5.3. Chuyển đổi USD/VND không phải phép cộng

Không được cộng hai `Money` khác tiền tệ rồi coi chúng tương đương. Quy đổi cần:

- Cặp tiền có hướng: chẳng hạn USD → VND.
- Nguồn tỷ giá và thời điểm hiệu lực.
- Quy tắc làm tròn và nơi chốt tỷ giá.
- Cách xử lý hoàn tiền, hạch toán và đối soát.

Thao tác đổi ngoại tệ có thể thuộc `ExchangeRateService` hoặc policy chuyên biệt. Không đưa API gọi tỷ giá vào `Money.add` vì điều đó khiến một phép cộng tưởng chừng thuần túy lại phụ thuộc mạng, thời gian và nguồn bên ngoài.

### 5.4. Định dạng tiền chỉ là trình bày

~~~typescript
const label = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
}).format(150_000);
~~~

`Intl.NumberFormat` giúp hiển thị theo locale. Nó không tự quy đổi tiền, không định nghĩa nguồn tỷ giá và không quyết định lúc làm tròn trong nghiệp vụ. **Locale của giao diện không đồng nghĩa với đồng tiền thanh toán**.

## 6. Múi giờ: string ngày giờ đang diễn đạt điều gì?

Không thể hiểu thời gian nếu chưa phân biệt các khái niệm:

| Khái niệm | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| **Instant** | `2025-12-31T17:15:00Z` | Sự kiện xảy ra tại thời điểm tuyệt đối nào? |
| **Local date/time** | `2026-01-01 00:15` | Đồng hồ tại một nơi hiển thị gì? |
| **Date-only** | `2026-01-01` | Ngày trên lịch nghiệp vụ là ngày nào? |
| **Time zone IANA** | `Asia/Ho_Chi_Minh` | Quy tắc offset của khu vực qua thời gian là gì? |
| **UTC offset** | `+07:00` | Tại thời điểm cụ thể lệch UTC bao nhiêu? |
| **Duration** | 24 giờ, 90 phút | Khoảng thời gian tuyệt đối dài bao nhiêu? |

Một offset không phải toàn bộ timezone. `+07:00` không mang quy tắc lịch sử/tương lai của nhiều vùng có DST. Khi lịch hẹn dựa vào đồng hồ địa phương, nên có **múi giờ IANA** hoặc một contract rõ tương đương.

### 6.1. Cùng một instant nhưng khác ngày trên lịch

~~~text
Giờ Việt Nam: 2026-01-01 00:15 +07:00
Cùng instant:  2025-12-31 17:15 Z
~~~

~~~typescript
const instant = new Date("2026-01-01T00:15:00+07:00");

console.log(instant.toISOString());
// "2025-12-31T17:15:00.000Z"
~~~

Nếu báo cáo định nghĩa “doanh thu ngày 1/1 theo giờ Việt Nam”, lấy ngày UTC từ `toISOString()` sẽ xếp giao dịch này vào **31/12/2025**, tức sai kỳ. Nhưng nếu một hệ thống log kỹ thuật **chủ ý** dùng ngày UTC, đó có thể là hành vi đúng. Phải đọc yêu cầu nghiệp vụ trước khi sửa.

### 6.2. Local date/time không đủ để xác định instant

Chuỗi:

~~~text
2026-01-01T09:00:00
~~~

không chứa offset hay timezone. Nó có thể là 09:00 ở Hà Nội, Paris hay theo timezone của máy chủ. Trong JavaScript, parse một chuỗi date-time **không có offset** thường dùng timezone cục bộ của môi trường chạy. Cách làm này có thể tạo kết quả khác giữa máy phát triển và server.

Nếu người dùng đặt lịch giao “09:00 theo nơi nhận”, hãy lưu **ngày, giờ địa phương, múi giờ áp dụng** và chính sách để xác định instant. Nếu sự kiện **đã xảy ra**, có thể lưu instant chuẩn hóa rồi hiển thị theo timezone của người xem.

### 6.3. Hiển thị instant tại một timezone xác định

~~~typescript
const occurredAt = new Date("2025-12-31T17:15:00Z");

const localLabel = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "medium",
  timeStyle: "short",
}).format(occurredAt);
~~~

`Intl.DateTimeFormat` hỗ trợ hiển thị một instant theo locale và timezone. Nó **không tự giải quyết** việc tạo instant từ giờ địa phương tương lai khi xảy ra DST gap/overlap.

### 6.4. DST: có giờ không tồn tại hoặc xuất hiện hai lần

Nhiều khu vực có đổi giờ mùa hè (DST):

- Khi đồng hồ **nhảy tiến**, một số thời điểm địa phương bị bỏ qua.
- Khi đồng hồ **quay lùi**, một khoảng giờ xuất hiện hai lần, biểu diễn hai instant khác nhau.

Ví dụ với `Europe/Paris` năm 2026:

| Giờ địa phương | Ý nghĩa | Điều cần quyết định |
| --- | --- | --- |
| `2026-03-29 02:30` | Không tồn tại trong lần chuyển DST | Từ chối, yêu cầu chọn lại hay điều chỉnh? |
| `2026-10-25 02:30` | Có thể là một trong hai instant | Chọn lần đầu, lần sau hay yêu cầu xác nhận? |

Không nên âm thầm sửa `02:30` thành `03:30` hoặc chọn một lần mà không có quy tắc nghiệp vụ. Lựa chọn này ảnh hưởng trực tiếp giờ nhận hàng hoặc thời điểm thực thi tác vụ.

### 6.5. Ngày lịch không phải luôn dài 24 giờ

- “Hết hạn sau **24 giờ**” thường là phép tính duration trên instant.
- “Chạy lúc **09:00 ngày mai theo giờ địa phương**” là phép tính trên lịch và timezone.
- “Lấy tất cả giao dịch **ngày 1/1 theo giờ Việt Nam**” cần ranh giới đầu và cuối ngày địa phương rồi chuyển thành instant để truy vấn.

Ở khu vực có DST, khoảng từ nửa đêm ngày này tới nửa đêm ngày sau có thể dài **23 hoặc 25 giờ**. Không tự thay mọi phép “cộng một ngày” bằng “cộng 86.400.000 milliseconds”.

## 7. Chọn model thời gian đúng với nghiệp vụ

### Sự kiện đã xảy ra

Thanh toán hoàn tất nên có một instant có offset rõ, ví dụ:

~~~json
{
  "paymentId": "pay-123",
  "capturedAt": "2025-12-31T17:15:00Z"
}
~~~

Người dùng ở nhiều vùng hiển thị thời gian khác nhau, nhưng `capturedAt` vẫn chỉ một instant.

### Lịch hẹn theo đồng hồ địa phương

Một mẫu request:

~~~json
{
  "localDate": "2026-10-25",
  "localTime": "02:30",
  "timeZone": "Europe/Paris",
  "overlapChoice": "later"
}
~~~

`overlapChoice` là **trường minh họa** để thể hiện quyết định cho giờ bị lặp, không phải quy định bắt buộc của mọi API. Hệ thống cần xác định rõ cách xử lý giờ **không tồn tại**, giờ **bị lặp** và việc thay đổi lịch.

Khi đã phân giải giờ địa phương sang instant, có thể lưu thêm instant để chạy tác vụ. Đối với lịch lặp “09:00 mỗi ngày” hoặc lịch hẹn phải giữ đúng giờ địa phương dù timezone rules đổi, cần làm rõ **nguồn sự thật** là lịch địa phương hay instant đã chốt.

### Ngày nghiệp vụ không nhất thiết là timestamp

Sinh nhật, kỳ kế toán, hạn áp mã đến hết ngày ở một nước thường là **date-only** hoặc ngày gắn timezone. Không nên lưu “ngày 31/12” mặc định thành `2026-12-31T00:00:00Z` rồi coi đã có đủ ý nghĩa.

### Dùng công cụ xử lý timezone thay vì tự cộng offset

Khi biến local date/time thành instant:

1. Xác thực format ngày/giờ và IANA zone.
2. Dùng thư viện hoặc API có dữ liệu timezone để phát hiện gap/overlap.
3. Áp dụng chính sách nghiệp vụ để chọn hoặc từ chối.
4. Lưu instant đã xác định và những dữ liệu cần thiết để giữ đúng lời hứa thời gian.
5. Test vùng có DST; không chỉ test tại `Asia/Ho_Chi_Minh`.

Có thể sử dụng các API thời gian hiện đại như Temporal hoặc thư viện timezone mà dự án đã chọn, sau khi kiểm tra hỗ trợ trong runtime. Không nên tự viết bảng DST bằng cách cộng/trừ một giờ.

## 8. Một model rõ ngữ nghĩa từ ranh giới tới domain

Các primitive vẫn xuất hiện hợp lý ở JSON, CSV và database. Điểm quan trọng là **chuyển từ dữ liệu thô sang hợp đồng nội bộ**.

~~~typescript
type DeliverySchedule = Readonly<{
  localDate: string; // Đã validate format.
  localTime: string;
  timeZone: string;  // Đã validate IANA zone ID.
}>;

type CheckoutDomainInput = Readonly<{
  parcelWeight: Weight;
  payableAmount: Money;
  schedule: DeliverySchedule;
}>;
~~~

`DeliverySchedule` trong đoạn trên chỉ là một **cấu trúc có tên**, chưa phải value object có khả năng tự kiểm tra giờ DST. Điều kiện hợp lệ phải được thực thi tại ranh giới hoặc qua factory/domain service phù hợp. Chỉ dùng `type` không bảo đảm mọi input JSON hợp lệ.

Một luồng có thể được tổ chức như sau:

~~~mermaid
flowchart TB
  P["Partner API<br/>kg / USD / local time"] --> A["Partner Adapter"]
  A --> W["Weight (grams)"]
  A --> M["Money (currency + minor units)"]
  A --> T["Local date/time + IANA zone"]
  W --> F["Shipping Policy"]
  M --> X["FX / Pricing Policy"]
  T --> S["Scheduling Policy"]
  F --> Q["Order Quote"]
  X --> Q
  S --> B["Delivery Booking"]
~~~

Đây là sơ đồ giả định. Nếu đối tác chỉ thay field `weight_kg`, việc sửa nên được tập trung ở adapter và test contract thay vì lặp ở nhiều service. Nếu đối tác thực sự đổi chính sách thu tiền hoặc định nghĩa thời gian, contract nghiệp vụ có thể phải thay; không có adapter nào tự loại bỏ một thay đổi nghiệp vụ thật.

## 9. Chẩn đoán từ yêu cầu thay đổi thực tế

Giả sử ticket:

> “Thêm hãng vận chuyển trả trọng lượng theo kilogram, báo phí bảo hiểm bằng USD và cung cấp slot giao ở giờ địa phương nơi nhận. Checkout tính cước bằng gram/VND; màn hình hỗ trợ hiển thị lịch giao cho khách.”

Hãy lập phiếu chẩn đoán:

| Mục | Bằng chứng/câu hỏi |
| --- | --- |
| Luồng | Báo giá → xác nhận đơn → tạo vận đơn → hỗ trợ |
| Nguồn dữ liệu | Contract hãng vận chuyển mới |
| Thông tin đơn vị | `weight_kg` có phải kg thập phân không, độ chính xác bao nhiêu? |
| Thông tin tiền | USD ở major hay minor units, tỷ giá do bên nào quyết định? |
| Thông tin giờ | Local time gắn với timezone nào, DST xử lý thế nào? |
| Rủi ro | Sai cước, sai phí bảo hiểm, giao lệch giờ |
| Dấu hiệu smell | Chuyển đổi rải rác, cộng tiền không cùng currency, parse ngày thiếu zone |
| Bằng chứng kiểm chứng | Schema, log mẫu, caller, test biên, lỗi và lịch sử sửa |
| Refactoring ứng viên | Adapter chuẩn hóa, Weight/Money, scheduling policy |
| Hành vi phải giữ | Giá chốt, dữ liệu lịch sử, contract với consumer hiện hành |

Hãy phân biệt **điều đã quan sát** với **điều còn cần hỏi**. Việc thấy `kg * 1000` không tự chứng minh code smell: phép chuyển đổi được đặt một lần tại adapter, có test và hợp đồng rõ, là một hành vi hợp lý.

## 10. Refactoring hay thay đổi hành vi?

Refactoring đúng nghĩa **giữ nguyên hành vi quan sát được** trong phạm vi hợp đồng đã biết. Với dữ liệu ngữ nghĩa, rất dễ phát sinh thay đổi hành vi khi thêm kiểm tra hoặc đổi đơn vị.

| Thay đổi | Có thể bảo toàn hành vi? | Ranh giới cần lưu ý |
| --- | --- | --- |
| `weightGrams: number` → `Weight` | Có nếu cùng đơn vị và giá trị | Factory mới từ chối input cũ sẽ đổi hành vi |
| `amountMinorUnits` + `currency` → `Money` | Có nếu phép tính và làm tròn giữ nguyên | Chặn VND + USD có thể thay kết quả cũ |
| String ISO có `Z` → kiểu instant | Có nếu giữ cùng thời điểm | Parse sang timezone máy chủ có thể đổi instant |
| Đổi API từ kilogram sang gram | Thường là thay contract | Client cũ gửi giá trị theo đơn vị khác |
| Thêm chính sách DST | Là quyết định nghiệp vụ | Có thể đổi instant hoặc từ chối lịch cũ |
| Thay round/truncate trong tiền | Thường đổi kết quả | Cần tiêu chí chấp nhận và test riêng |

Nếu hệ thống cũ từng cho phép một input sai, chặn input đó có thể là **sửa lỗi cần thiết**; vẫn phải thông báo là thay đổi hành vi và kiểm thử đúng phạm vi.

## 11. Tác động tới các code smell liên quan

| Code smell | Liên hệ với đơn vị/tiền/múi giờ | Hướng điều tra |
| --- | --- | --- |
| **Long Method** | Một hàm làm mọi chuyển đổi rồi tính phí, thu tiền, đặt lịch | Có nhiều quyết định độc lập nên tách không? |
| **Large Class** | `OrderService` hiểu kg, USD, timezone, HTTP, database | Các trách nhiệm có lý do thay đổi độc lập không? |
| **Duplicate Code** | Nhiều nơi viết cùng quy tắc gram/kg hoặc làm tròn | Những nơi đó có cùng ngữ nghĩa không? |
| **Feature Envy** | Service đọc sâu `order.customer.address.timeZone` rồi suy lịch giao | Ai sở hữu timezone và quyết định lịch? |
| **Shotgun Surgery** | Hãng đổi đơn vị khiến nhiều lớp phải sửa cùng phép chuyển | Có thể tập trung ở adapter hoặc domain boundary không? |

Một số kết luận cần tránh:

- Chia Long Method thành nhiều hàm nhưng vẫn dùng `number` mơ hồ có thể không giảm lỗi đơn vị.
- Tạo `EverythingContext` chứa mọi trạng thái có thể làm coupling và Large Class tệ hơn.
- Viết chung `convert(value, factor)` cho gram, USD và giờ có thể trộn các quy tắc không cùng ngữ nghĩa.
- Một lần rename symbol làm nhiều file thay đổi **không tự chứng minh** Shotgun Surgery. Quan trọng là cùng quy tắc nghiệp vụ bị nhân bản và phải sửa lặp lại.

## 12. Quy trình refactoring an toàn

### Bước 1 — Chốt nghĩa của dữ liệu

Xác định source, đơn vị, tiền tệ, timezone, thời điểm hiệu lực, precision, rounding, nullability và trạng thái dữ liệu lịch sử. Đừng đoán ngữ nghĩa từ tên biến cũ.

### Bước 2 — Lần theo caller và phép chuyển đổi

Xác định nơi dữ liệu đi vào, được cộng/so sánh/format/lưu trữ và đi ra. Tìm các đoạn có `* 1000`, `* 100`, `Date.parse` hoặc so sánh string timezone. Kết quả tìm kiếm chỉ là danh sách điểm cần đọc.

### Bước 3 — Chọn kiểu nhỏ nhất giải quyết rủi ro

Với đơn vị, có thể dùng branded type hoặc `Weight`. Với tiền, dùng `Money` khi nhiều phép tính cần bảo vệ currency/precision. Với thời gian, tách instant khỏi local date/time và có policy khi cần. Một adapter với hàm chuyển rõ tên có thể đủ cho luồng nhỏ.

### Bước 4 — Đổi ở ranh giới, bảo vệ hợp đồng bên ngoài

Giữ contract API cũ nếu consumer chưa thể đổi. Chuẩn hóa data trong adapter/controller, chuyển các service nội bộ sang kiểu có ngữ nghĩa, xuất lại đúng schema mà consumer mong đợi. Nếu đổi schema public, cần versioning hoặc giai đoạn chuyển đổi riêng.

### Bước 5 — Viết test trước khi thay hành vi

Test cho:

- Kg → gram và ranh giới làm tròn.
- Tiền cùng currency và khác currency.
- Định dạng VND/USD nhưng không thay logic.
- Cùng một instant từ ISO có offset.
- Slot giờ không tồn tại hoặc lặp trong DST.
- Bản ghi lịch sử có đơn vị, timezone hoặc schema cũ.

### Bước 6 — Đọc diff và đo kết quả

Kiểm tra nơi chứa phép chuyển đổi đã giảm, các caller có hiểu hợp đồng hơn không, test có bắt được việc tráo đơn vị không, và có thêm abstraction không cần thiết không. Mục tiêu là giảm **nguy cơ sai nghĩa và phạm vi thay đổi**, không phải tối đa hóa số class.

## 13. Ví dụ test cho Weight, Money và thời gian

### 13.1. Đơn vị đo

~~~typescript
describe("Weight", () => {
  it("converts 1.25 kg to 1250 g", () => {
    expect(Weight.fromKilograms(1.25).grams).toBe(1_250);
  });

  it("rejects negative mass", () => {
    expect(() => Weight.fromGrams(-5)).toThrow();
  });

  it("rejects sub-gram input under whole-gram policy", () => {
    expect(() => Weight.fromKilograms(1.0005)).toThrow();
  });

  it("keeps the shipping fee meaning", () => {
    const weight = Weight.fromKilograms(1.25);
    expect(calculateWeightFeeVnd(weight)).toBe(10_000);
  });
});
~~~

Những test này chỉ phản ánh **chính sách gram nguyên của ví dụ**. Nếu sản phẩm thật hỗ trợ 0,1 gram, phải đổi model và test theo đặc tả đó.

### 13.2. Tiền tệ

~~~typescript
describe("Money", () => {
  it("adds minor units within the same currency", () => {
    const result = Money.ofMinor("VND", 150_000n)
      .add(Money.ofMinor("VND", 25_000n));

    expect(result.currency).toBe("VND");
    expect(result.minorUnits).toBe(175_000n);
  });

  it("rejects different currencies", () => {
    expect(() =>
      Money.ofMinor("VND", 150_000n)
        .add(Money.ofMinor("USD", 1_234n))
    ).toThrow("Currency mismatch");
  });
});
~~~

Cần test bước **parse decimal USD thành cent** riêng theo quy tắc rounding/precision của hệ thống. Không dựa vào `BigInt(12.34 * 100)` như một cách chuyển chung cho mọi số tiền thập phân.

### 13.3. Thời điểm có offset

~~~typescript
describe("instant", () => {
  it("keeps the same instant across UTC offsets", () => {
    const actual = new Date("2026-01-01T00:15:00+07:00");

    expect(actual.toISOString())
      .toBe("2025-12-31T17:15:00.000Z");
  });
});
~~~

Test này bảo vệ **instant đã được xác định**, không thay test lịch hẹn địa phương. Với lịch tại `Europe/Paris`, cần thêm test gap/overlap dựa trên thư viện timezone và chính sách được chọn; test có thể xác nhận từ chối giờ không tồn tại hoặc phân giải một trong hai lần xuất hiện.

## 14. Dữ liệu lịch sử, API và triển khai nhiều phiên bản

Giả sử database cũ lưu:

~~~json
{
  "weight": 1250,
  "amount": 150000,
  "createdAt": "2025-12-31T17:15:00Z"
}
~~~

Trước khi chuyển dữ liệu, phải xác minh `weight` là gram hay kilogram ở **thời điểm ghi**, `amount` là đơn vị nhỏ nhất của currency nào và `createdAt` có luôn được lưu bằng instant có offset rõ hay không.

Nếu thiếu thông tin xác định ý nghĩa, không thể tự thêm `"currency": "VND"` hoặc `"timeZone": "Asia/Ho_Chi_Minh"` rồi tuyên bố mọi bản ghi đã chính xác. Cần đọc schema, phiên bản ghi, log/ticket có liên quan và đặt quy tắc migration có thể kiểm chứng.

Một kế hoạch rollout có thể gồm:

1. Định nghĩa kiểu nội bộ và adapter chuyển dữ liệu từ contract hiện có.
2. Test dữ liệu đại diện, bao gồm các phiên bản lịch sử.
3. Giữ response/event theo contract đã cam kết trong giai đoạn chuyển đổi.
4. Khi đổi schema, thêm phiên bản hoặc trường mới với cách diễn giải rõ.
5. Cập nhật consumer theo lộ trình đã thỏa thuận.
6. Kiểm tra log lỗi parse, mismatch currency, timezone và các phép chuyển đổi.
7. Loại bỏ đường chuyển đổi cũ khi đã đủ bằng chứng an toàn.

**Đổi tên field không tự chuyển đơn vị.** `weightKg` và `weightGrams` khác cả tên lẫn giá trị. `totalMajorUnits` và `totalMinorUnits` cũng vậy. Nếu model public đổi nghĩa, đó là thay đổi hợp đồng.

## 15. Các chỉ số và bằng chứng giúp ưu tiên

| Tín hiệu | Có thể giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số phép đổi đơn vị rải rác | Tri thức đơn vị đang nhân bản | Không chứng minh mọi chuyển đổi có cùng quy tắc |
| Số hàm nhận cùng nhiều `number` | Nguy cơ tráo tham số | Vẫn cần đọc trách nhiệm của từng hàm |
| Số trường “amount” không có currency | Hợp đồng tiền tệ mơ hồ | Một module chỉ dùng VND có thể đã có quy ước rõ |
| Số chỗ parse local time không có zone | Nguy cơ phụ thuộc môi trường | Cần xác nhận có thật là local time không |
| Test lỗi về làm tròn hoặc DST | Các trường hợp biên chưa được bảo vệ | Coverage cao không bảo đảm assert đúng |
| Số PR sửa cùng chuyển đổi | Change coupling và chi phí bảo trì | Commit gộp, format và rename có thể gây nhiễu |
| Lỗi production/đối soát | Tác hại thực tế đã xuất hiện | Phải xác định nguyên nhân, không quy hết về primitive |

Một codebase có nhiều `number` chưa chắc xấu. Ưu tiên dựa trên **mức độ thay đổi, khả năng nhầm lẫn, tác động lỗi và chi phí duy trì**, không đếm primitive.

## 16. Những lỗi thiết kế hay gặp

### 16.1. Chỉ đổi tên mà không chuẩn hóa

`weightGrams` rõ hơn `weight` nhưng caller vẫn có thể truyền kilogram. Khi có nguy cơ thực, cần chuyển đổi tại ranh giới hoặc kiểu bảo vệ đơn vị.

### 16.2. Mọi loại tiền đều được nhân 100

USD thường có hai chữ số thập phân nhưng VND thường không. Xác định đơn vị nhỏ nhất theo currency và contract thanh toán; không áp một công thức chung.

### 16.3. Cộng tiền bằng số thực rồi so sánh tuyệt đối

`0.1 + 0.2` không bằng đúng `0.3` trong binary floating point. Dùng biểu diễn phù hợp và quy tắc làm tròn được kiểm chứng.

### 16.4. Cho rằng offset là timezone

`+07:00` không mô tả đầy đủ DST và lịch sử của mọi khu vực. Lịch địa phương cần timezone/rule tương ứng, đặc biệt với lịch hẹn tương lai.

### 16.5. Cộng 24 giờ để đến “cùng giờ ngày mai”

Ở nơi chuyển DST, cùng giờ địa phương ngày kế tiếp có thể cách instant hiện tại 23 hoặc 25 giờ. Dùng lịch cho nghiệp vụ theo ngày, duration cho thời lượng.

### 16.6. Gộp mọi thứ vào một Context object

Một `CheckoutContext` chứa database, payment gateway, trọng lượng, tỷ giá và timezone cho mọi hàm có thể làm coupling tăng. Đối tượng có ý nghĩa nên gói một khái niệm hoặc một yêu cầu rõ.

### 16.7. Tạo class cho mọi primitive

Một bộ đếm trong vòng lặp không cần Value Object. Tăng số lượng class không đồng nghĩa cải thiện thiết kế. Đặt abstraction ở nơi có rủi ro và bất biến đáng bảo vệ.

### 16.8. Thay validation và rounding trong cùng refactor mà không ghi nhận

Nếu dữ liệu trước đây được chấp nhận, sau đó bị từ chối hoặc đổi kết quả vì rounding mới, đó là thay đổi hành vi. Cần mô tả, test và đánh giá tác động.

## 17. Bài tập thực hành

### Bài tập A — Kg và gram

Một hàm nhận `weightGrams: number` nhưng caller lấy `weightKg = 1.25` từ API đối tác rồi truyền thẳng.

**Câu hỏi:** Lỗi ở đâu và cách sửa tối thiểu?

**Gợi ý:** Contract thiếu chuyển đổi có tên ở ranh giới. Xác minh đơn vị nguồn, chuyển kg → gram bằng factory/hàm có test, giữ nội bộ một đơn vị chuẩn.

### Bài tập B — Cộng doanh thu VND/USD

Báo cáo tính `vndRevenue + usdRevenue` để hiển thị một tổng. Cả hai cùng là `number`.

**Gợi ý:** Không hợp lệ về tiền tệ. Cần Money, quy tắc tỷ giá với thời điểm hiệu lực, rounding và xác nhận đồng tiền đích.

### Bài tập C — Ngày UTC khác ngày Việt Nam

Khách thanh toán lúc `2026-01-01T00:15:00+07:00`, nhưng báo cáo dùng ngày của `toISOString()` và đưa giao dịch vào 31/12/2025.

**Gợi ý:** Nếu báo cáo theo ngày tại Việt Nam, phải xác định ranh giới theo `Asia/Ho_Chi_Minh`. Nếu báo cáo chủ ý theo UTC, hành vi hiện tại có thể đúng.

### Bài tập D — Giờ 02:30 ở Paris

Người dùng chọn `2026-10-25 02:30 Europe/Paris`.

**Gợi ý:** Giờ địa phương xuất hiện hai lần. Chỉ chuỗi ngày giờ không đủ; cần timezone và lựa chọn phân giải, hoặc yêu cầu xác nhận.

### Bài tập E — Validation làm thay hành vi

Value Object mới từ chối `weightKg = 0.0005` vì không biểu diễn được gram nguyên, trong khi hệ thống cũ đã tính phí cho giá trị này.

**Gợi ý:** Không phải refactoring bảo toàn hành vi. Cần làm rõ độ chính xác và cách làm tròn của nghiệp vụ trước khi thay hợp đồng.

### Bài tập F — Đổi hãng vận chuyển phải sửa năm service

Năm service đều viết `raw.weight_kg * 1000` rồi tự xử lý rounding.

**Gợi ý:** Primitive Obsession, Duplicate Code và có thể Shotgun Surgery. Tìm các luồng dùng cùng ngữ nghĩa, rồi cân nhắc adapter chuyển sang `Weight`, test tại biên và test của luồng chính.

### Bài tập G — Lịch 09:00 hằng ngày

Một job đặt `nextAt = previousAt + 86_400_000` dù người dùng chọn “09:00 mỗi ngày tại địa phương” ở vùng có DST.

**Gợi ý:** 24 giờ duration không luôn tương ứng một ngày lịch địa phương. Cần tính theo lịch và timezone rồi phân giải instant bằng policy.

## 18. Checklist kiểm chứng

- [ ] Tôi xác định rõ **đại lượng, đơn vị, nguồn dữ liệu và độ chính xác**.
- [ ] Tôi không trộn gram, kilogram, chiều dài, thời lượng hoặc nhiệt độ chỉ vì cùng kiểu.
- [ ] Tôi kiểm soát **mã tiền tệ, đơn vị nhỏ nhất và quy tắc làm tròn**.
- [ ] Tôi tách quy đổi ngoại tệ khỏi phép cộng tiền thông thường.
- [ ] Tôi phân biệt **instant, local date/time, date-only, duration, offset và timezone**.
- [ ] Tôi có chính sách cho giờ địa phương không tồn tại hoặc bị lặp quanh DST.
- [ ] Tôi chuẩn hóa dữ liệu tại ranh giới và giữ nghĩa nhất quán khi qua service khác.
- [ ] Tôi xem contract của API, event, database và dữ liệu lịch sử trước khi đổi schema.
- [ ] Tôi phân biệt refactoring thuần với thay đổi validation, rounding hoặc nghiệp vụ.
- [ ] Tôi có test cho **giá trị biên, currency mismatch, timezone và mapping dữ liệu**.
- [ ] Tôi tìm bằng chứng trước khi kết luận Primitive Obsession liên quan Duplicate Code hoặc Shotgun Surgery.
- [ ] Tôi không tạo class hoặc framework chuyển đổi phức tạp khi một hàm rõ nghĩa là đủ.

## 19. Tổng kết

**Đơn vị đo, tiền tệ và múi giờ là một phần của ý nghĩa dữ liệu, không phải chi tiết trang trí.** Các giá trị cùng mang `number` hoặc `string` có thể có luật cộng, so sánh, chuyển đổi và lưu trữ hoàn toàn khác nhau.

Một `Weight` với đơn vị chuẩn, một `Money` gắn currency và một mô hình thời gian phân biệt instant với lịch địa phương giúp làm rõ hợp đồng và bảo vệ các bất biến cần thiết. Tuy nhiên, chỉ nên giới thiệu chúng khi đã xác định trách nhiệm, nguồn dữ liệu, nguy cơ nhầm lẫn và phạm vi tác động. Hãy kiểm chứng bằng test và dữ liệu thật, rồi chọn thay đổi nhỏ nhất giải quyết nguyên nhân của code smell, thay vì thay primitive một cách máy móc.
