# Tách đối tượng dữ liệu hoặc đối tượng giá trị theo ý nghĩa

Trong một hệ thống giao hàng, nhiều hàm liên tiếp nhận các tham số như **streetLine**, **city**, **countryCode**, **postalCode**; một nhóm hàm khác luôn truyền **deliveryStartUtcMs** và **deliveryEndUtcMs**. Mỗi hàm có thể hoạt động đúng, nhưng người sửa phải nhớ các tham số đi cùng nhau, tự kiểm tra chúng ở nhiều nơi và liên tục quyết định dữ liệu nào thực sự thuộc về một khái niệm.

Đây là một tình huống gợi ý **Data Clumps (cụm dữ liệu)**: một nhóm giá trị thường xuyên xuất hiện hoặc thay đổi cùng nhau, có thể đang thiếu một tên gọi và một ranh giới thiết kế phù hợp. Phương án phổ biến là **Introduce Parameter Object**, **Extract Class** hoặc tạo **Value Object**. Tuy nhiên, không phải cứ thấy nhiều field đứng cạnh nhau là nên gộp. Ranh giới đúng phải phản ánh **ý nghĩa nghiệp vụ**, **bất biến**, **quyền sở hữu** và **lý do thay đổi**.

Bài này thuộc chương **Cụm dữ liệu** của học phần Code Smell. Ta sẽ phân biệt **đối tượng dữ liệu** và **đối tượng giá trị**, phân tích ví dụ TypeScript, kiểm chứng hiệu quả bằng test và thay đổi thực tế, rồi tránh những kiểu refactoring chỉ tạo thêm lớp bọc nhưng không cải thiện khả năng bảo trì.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện Data Clumps trong tham số hàm, trường của lớp, đối tượng trao đổi dữ liệu và chuỗi lời gọi giữa các mô-đun.
2. Phân biệt **nhóm dữ liệu có một ý nghĩa chung** với các giá trị chỉ xuất hiện cùng nhau do giao diện hoặc quy trình hiện tại.
3. Chọn **Parameter Object**, **Data Object/record**, **Value Object** hoặc **Entity** dựa trên trách nhiệm, bất biến, danh tính và vòng đời.
4. Thiết kế phép tạo giá trị có kiểm chứng, cách so sánh theo giá trị và giao diện sử dụng làm rõ hợp đồng.
5. Refactor từng bước, giữ hành vi tại API và hệ thống lưu trữ, bổ sung test phù hợp và đánh giá khả năng bảo trì bằng bằng chứng.

## 2. Data Clumps là gì và vì sao đáng chú ý?

Một **cụm dữ liệu** là nhóm giá trị có xu hướng đi cùng nhau ở nhiều chỗ: cùng xuất hiện trong chữ ký hàm, được chuyển qua nhiều tầng, được lưu cạnh nhau trong nhiều lớp hoặc thường phải được thay đổi đồng bộ. Ví dụ:

~~~ts
function estimateDeliveryFee(
  streetLine: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined
): number {
  // ...
  return 0;
}

function printShippingLabel(
  streetLine: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined
): string {
  // ...
  return "";
}
~~~

Hai hàm cùng nhận bốn thành phần có vẻ là một **địa chỉ giao hàng**. Nếu chỉ một nơi dùng **countryCode**, các nơi khác có thể vẫn phải nhận hoặc chuyển tiếp cả nhóm. Khi hệ thống bổ sung dòng địa chỉ thứ hai, nhiều chữ ký và nơi gọi cần sửa cùng lúc. Việc đặt nhóm dữ liệu vào một ranh giới có ý nghĩa có thể giảm lỗi truyền thiếu, nhầm thứ tự và lặp logic kiểm tra.

Tuy vậy, **Data Clumps là dấu hiệu, chưa phải kết luận thiết kế**. Nhiều tham số có thể được nhóm lại chỉ vì một API cần lấy đủ thông tin cho một thao tác, chứ không nhất thiết cùng một vòng đời. Cần chứng minh **chúng tạo thành một khái niệm thực** trước khi tạo type mới.

### 2.1. Dấu hiệu thường gặp

| Dấu hiệu | Ví dụ | Câu hỏi cần điều tra |
| --- | --- | --- |
| Cùng nhóm tham số lặp ở nhiều hàm | **line1, city, countryCode, postalCode** | Có cùng ý nghĩa “địa chỉ”, cùng quy tắc kiểm tra không? |
| Cùng cặp/trio field trong nhiều lớp | **startAt, endAt** trong lịch giao và lịch nhận | Có bất biến đầu trước cuối, cùng cách so sánh không? |
| Nhiều đối số cùng kiểu dễ đảo nhầm | **minAmount, maxAmount** đều là number | Đây có phải một khoảng giá trị có giới hạn hợp lệ? |
| Lặp thao tác chuyển đổi và kiểm tra | Mỗi nơi đều trim địa chỉ và kiểm tra khoảng thời gian | Quy tắc có thật sự là một nguồn sự thật chung? |
| Các giá trị được chuyển xuyên nhiều tầng mà tầng giữa không dùng | Controller → service → repository mang nguyên bốn field | Có thể truyền một khái niệm thay vì một bộ tham số dễ lệch? |
| Cùng nhóm phải sửa trong PR | Mỗi lần thêm dữ liệu địa chỉ phải chỉnh nhiều hàm | Ranh giới có bị phân tán hay chỉ là hợp đồng cần cập nhật chính đáng? |

Một phép thử gợi ý là **bỏ thử một thành phần**: nếu các thành phần còn lại không còn diễn đạt được khái niệm đầy đủ hoặc một loạt quy tắc trở nên khó thực hiện, có thể chúng thuộc cùng một nhóm. Nhưng đây không phải phép chứng minh tuyệt đối: **postalCode** có thể tùy chọn theo quốc gia; một địa chỉ không có mã bưu chính vẫn có thể hợp lệ theo hợp đồng.

### 2.2. Vì sao “đi cùng nhau” chưa đủ?

**customerName**, **customerEmail** và **lastLoginAt** cùng xuất hiện trong báo cáo khách hàng, nhưng chúng có thể có mục đích và vòng đời khác nhau. Việc gom cả ba thành **CustomerInfo** với logic xác thực chung có thể chỉ tạo một “túi dữ liệu” quá rộng. Tương tự, **orderId** và **paymentId** được truyền cùng nhau trong bước đối soát không nhất thiết phải trở thành một Value Object mang tên **OrderPayment**; trước tiên cần xác định quan hệ nghiệp vụ, chủ sở hữu và phạm vi sử dụng.

Điều cần tìm là **sự gắn kết về ngữ nghĩa**, không chỉ là sự gần nhau về cú pháp.

## 3. Phân biệt Parameter Object, Data Object, Value Object và Entity

Các khái niệm này có thể dùng hình thức code tương tự nhau nhưng trả lời **những nhu cầu khác nhau**:

| Loại mô hình | Mục đích chính | Danh tính và bất biến | Ví dụ |
| --- | --- | --- | --- |
| **Parameter Object** | Nhóm tham số liên quan để giao diện dễ hiểu, tránh nhầm thứ tự, hỗ trợ thay đổi | Có thể chỉ là kiểu dữ liệu đơn giản, chưa tự bảo vệ tất cả quy tắc | **DeliveryRequestOptions** |
| **Data Object/record/DTO** | Mang dữ liệu có cấu trúc giữa các lớp hoặc qua giao thức | Thường chỉ mô tả hình dạng; dữ liệu chưa chắc đã được xác thực | **DeliveryAddressDto** |
| **Value Object** | Biểu diễn một giá trị có ý nghĩa, bất biến và phép toán/hợp đồng riêng | So sánh theo **giá trị**, thường bất biến, không dựa vào ID của instance | **DeliveryWindow**, **PostalAddress**, **Money** |
| **Entity** | Biểu diễn đối tượng có danh tính và vòng đời riêng dù thuộc tính có thể đổi | So sánh theo **danh tính** và quản lý chuyển trạng thái/bất biến | **Order**, **Shipment**, **Customer** |

**Không phải Parameter Object nào cũng cần trở thành Value Object.** Nếu nhóm tham số chỉ có ý nghĩa tại một thao tác duy nhất và không có quy tắc cần đóng gói, một interface hoặc readonly record là đủ. **Value Object** hợp lý hơn khi nhóm có định nghĩa nghiệp vụ, các bất biến như **start < end**, hoặc phép toán như **contains**, **overlaps**, **equals**.

Một **địa chỉ giao hàng của đơn tại thời điểm xác nhận** thường có thể là Value Object. Nhưng **sổ địa chỉ** của tài khoản, với các bản ghi có ID và vòng đời cập nhật riêng, có thể chứa các **Entity**. Hai mô hình không mâu thuẫn: entity quản lý các bản ghi địa chỉ; giá trị địa chỉ được sử dụng để lưu một snapshot trong đơn hàng.

### 3.1. Value Object nên sở hữu điều gì?

1. **Tên và ý nghĩa** rõ trong ngôn ngữ của hệ thống.
2. **Điều kiện hợp lệ** của giá trị, ở mức mà thành phần có thể tự kiểm chứng.
3. **Phép toán phù hợp** với giá trị: so sánh, định dạng, tính khoảng giao nhau hoặc kiểm tra chứa.
4. **Ngữ nghĩa bằng nhau**: hai giá trị được xem là bằng khi các thuộc tính có ý nghĩa tương đương theo quy tắc đã thống nhất.
5. **Tính bất biến hoặc kiểm soát thay đổi**: tránh một caller thay đổi thành phần khiến giá trị không còn hợp lệ.

**Không cần ép mọi Value Object thành class**. Một kiểu readonly và factory kiểm chứng có thể đủ; class hữu ích khi cần đóng gói constructor, bất biến hoặc hành vi. Hãy chọn mức trừu tượng đơn giản nhất bảo vệ được ý nghĩa.

## 4. Ví dụ xuyên suốt: dữ liệu giao hàng bị rải thành tham số

Giả sử ứng dụng giao hàng có yêu cầu:

- Một địa chỉ phục vụ giao hàng gồm **line1, city, countryCode**, và **postalCode** khi cần theo quốc gia.
- Khung giờ dự kiến có **startAtUtcMs** và **endAtUtcMs** là số mili giây tính từ Unix epoch theo UTC.
- Trong ví dụ, **start phải nhỏ hơn end**; khung được hiểu là khoảng nửa mở **[start, end)** để hai khoảng tiếp giáp không bị xem là trùng.
- Dữ liệu đầu vào ở biên HTTP phải được xác thực trước khi tạo lệnh giao hàng.

Đây là **hợp đồng giả định cho bài học**, chưa phải quy tắc địa chỉ toàn cầu hoặc hệ thống đặt lịch giao hàng hoàn chỉnh.

### 4.1. Trước khi cải thiện: danh sách tham số lặp lại

~~~ts
function scheduleDelivery(
  orderId: string,
  line1: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined,
  startAtUtcMs: number,
  endAtUtcMs: number
): void {
  if (!line1.trim() || !city.trim()) {
    throw new Error("INVALID_ADDRESS");
  }
  if (startAtUtcMs >= endAtUtcMs) {
    throw new Error("INVALID_WINDOW");
  }
  // Lưu lịch giao hàng qua repository của ứng dụng.
}

function calculateDeliveryQuote(
  line1: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined,
  startAtUtcMs: number,
  endAtUtcMs: number
): number {
  // Có thể lặp lại cách đọc và kiểm tra các thành phần.
  return 0;
}
~~~

Hai hàm mang theo cùng nhóm **địa chỉ** và **khung giờ**. Bất kỳ nơi gọi nào cũng có nguy cơ truyền nhầm hai timestamp hoặc bỏ sót một field khi hợp đồng thay đổi. Nếu một nơi kiểm tra **start < end** còn nơi khác quên kiểm tra, hệ thống có thể lưu lịch không hợp lệ. Cũng cần phân biệt: **địa chỉ** và **khung giờ** không nhất thiết là một đối tượng duy nhất; chúng có **ý nghĩa, quy tắc và lý do thay đổi riêng**.

### 4.2. Một cách gộp máy móc chưa giải quyết vấn đề

~~~ts
type DeliveryDataBag = {
  orderId: string;
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
  startAtUtcMs: number;
  endAtUtcMs: number;
  debug?: boolean;
};

function scheduleDelivery(data: DeliveryDataBag): void {
  // Các caller vẫn có thể tạo start >= end,
  // và mỗi hàm vẫn có thể kiểm tra/chuẩn hóa khác nhau.
}
~~~

**DeliveryDataBag** giúp giảm số đối số vị trí, nhưng chưa thể hiện rõ **ai chịu trách nhiệm xác thực**, dữ liệu nào cùng một khái niệm và field nào hợp lệ. Nếu hệ thống dùng nó cho cả lưu trữ, hiển thị, tính cước và giao tiếp mạng, type này có thể lớn dần thành một túi tham số không có trách nhiệm rõ.

Gộp dữ liệu thành object là **bước đầu hợp lệ** trong một số tình huống. Nhưng nếu nhóm đang có lỗi do bất biến bị kiểm tra lặp, một object chỉ chứa field công khai có thể chưa giải quyết nguyên nhân.

## 5. Tách theo ý nghĩa: đối tượng giá trị cho địa chỉ và khung giờ

Ta tách **hai khái niệm**: địa chỉ giao hàng và khung giờ giao. Mỗi giá trị có factory kiểm chứng, các thành phần chỉ đọc và không chứa thông tin về **Order** hoặc database. Ví dụ dưới đây dùng TypeScript; các lớp có thể nằm trong cùng module demo hoặc được tổ chức theo ranh giới domain của dự án.

### 5.1. DeliveryAddress: bảo vệ cấu trúc tối thiểu

~~~ts
type DeliveryAddressInput = Readonly<{
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}>;

class DeliveryAddress {
  private constructor(
    readonly line1: string,
    readonly city: string,
    readonly countryCode: string,
    readonly postalCode?: string
  ) {}

  static create(input: DeliveryAddressInput): DeliveryAddress {
    const line1 = input.line1.trim();
    const city = input.city.trim();
    const countryCode = input.countryCode.trim().toUpperCase();
    const postalCode = input.postalCode?.trim() || undefined;

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new Error("INVALID_DELIVERY_ADDRESS");
    }

    return Object.freeze(
      new DeliveryAddress(line1, city, countryCode, postalCode)
    );
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.countryCode === other.countryCode &&
      this.postalCode === other.postalCode;
  }
}
~~~

**DeliveryAddress** biểu đạt một giá trị, không cần ID riêng. Hai đối tượng được xem là bằng nhau trong ví dụ khi các trường sau chuẩn hóa cơ bản bằng nhau. Ta **không tự động chuyển toàn bộ line1/city thành chữ thường**, vì quy tắc so sánh địa chỉ theo ngôn ngữ và quốc gia có thể phức tạp.

Những giới hạn cần hiểu:

- Regex hai chữ cái chỉ kiểm tra **hình dạng** của countryCode, chưa xác minh đó là quốc gia hợp lệ hoặc được hỗ trợ. Hệ thống thật cần danh mục và quy tắc phù hợp.
- **Postal code** có thể tùy chọn hoặc bắt buộc tùy quốc gia; ví dụ không áp một regex chung.
- Địa chỉ nhập đúng hình dạng chưa chứng minh **tồn tại**, **giao được** hay **thuộc về người nhận**. Các kiểm tra đó thuộc phần tích hợp hoặc nghiệp vụ tương ứng.
- **Readonly** của TypeScript được kiểm tra lúc biên dịch; **Object.freeze** bổ sung bảo vệ runtime ở cấp thuộc tính trực tiếp. Với object lồng nhau, cần đánh giá cách bảo vệ sâu hơn.
- **equals** so sánh biểu diễn đã chuẩn hóa tối thiểu, không khẳng định hai cách ghi khác nhau của cùng một vị trí ngoài đời là tương đương.

Nếu có **địa chỉ tính thuế** và **địa chỉ giao hàng** với hợp đồng khác nhau, không nên ép cả hai vào một class chỉ vì chúng có những field giống nhau.

### 5.2. DeliveryWindow: bất biến và hành vi của một khoảng thời gian

~~~ts
class DeliveryWindow {
  private constructor(
    readonly startAtUtcMs: number,
    readonly endAtUtcMs: number
  ) {}

  static create(
    startAtUtcMs: number,
    endAtUtcMs: number
  ): DeliveryWindow {
    if (
      !Number.isSafeInteger(startAtUtcMs) ||
      !Number.isSafeInteger(endAtUtcMs) ||
      startAtUtcMs >= endAtUtcMs
    ) {
      throw new Error("INVALID_DELIVERY_WINDOW");
    }

    return Object.freeze(
      new DeliveryWindow(startAtUtcMs, endAtUtcMs)
    );
  }

  contains(instantUtcMs: number): boolean {
    return Number.isSafeInteger(instantUtcMs) &&
      this.startAtUtcMs <= instantUtcMs &&
      instantUtcMs < this.endAtUtcMs;
  }

  overlaps(other: DeliveryWindow): boolean {
    return this.startAtUtcMs < other.endAtUtcMs &&
      other.startAtUtcMs < this.endAtUtcMs;
  }

  equals(other: DeliveryWindow): boolean {
    return this.startAtUtcMs === other.startAtUtcMs &&
      this.endAtUtcMs === other.endAtUtcMs;
  }
}
~~~

Với khoảng nửa mở **[start, end)**, thời điểm bằng **end** không thuộc khung và hai khung **[10:00, 11:00)**, **[11:00, 12:00)** không chồng lấn. Việc đặt bất biến tại factory giúp mọi caller tạo theo cùng quy tắc, thay vì tự so sánh start/end.

Ví dụ dùng số mili giây UTC để tránh việc chia sẻ các đối tượng **Date** mutable. Nhưng timestamp chưa chứa **múi giờ hiển thị**, lịch ngày nghỉ, daylight saving time hoặc lịch làm việc của người giao. Nếu miền nghiệp vụ cần “giao lúc 9 giờ sáng tại Hà Nội”, phải định nghĩa rõ cách chuyển **giờ địa phương và múi giờ** sang thời điểm tuyệt đối ở biên, không âm thầm coi giờ địa phương là UTC.

### 5.3. API sau khi tách các khái niệm

~~~ts
type DeliveryCommand = Readonly<{
  orderId: string;
  address: DeliveryAddress;
  window: DeliveryWindow;
}>;

function scheduleDelivery(command: DeliveryCommand): void {
  const { orderId, address, window } = command;
  // Xác minh quyền tác động lên orderId, trạng thái đơn
  // và lưu thông tin qua repository.
  console.log(orderId, address.city, window.startAtUtcMs);
}

const address = DeliveryAddress.create({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN"
});
const window = DeliveryWindow.create(
  Date.parse("2026-12-10T02:00:00Z"),
  Date.parse("2026-12-10T04:00:00Z")
);

scheduleDelivery({
  orderId: "ORD-123",
  address,
  window
});
~~~

**DeliveryCommand** là **Parameter Object** dành riêng cho một use case, không nhất thiết là Value Object. Nó nhóm thông tin của yêu cầu, trong đó hai thành phần **address** và **window** là Value Object mang bất biến riêng. **orderId** là danh tính của đơn, không nên trở thành một phần của việc so sánh **địa chỉ bằng nhau** hay **khung giờ bằng nhau**.

Ví dụ trên vẫn dùng **orderId: string** để giữ trọng tâm vào Data Clumps. Một ứng dụng có nhiều loại mã định danh có thể đưa vào **OrderId** chuyên biệt sau khi xác minh yêu cầu. Việc tách giá trị không thay thế kiểm tra **đơn hàng có tồn tại, người dùng có quyền thao tác và trạng thái đơn có cho phép đặt lịch hay không**.

### 5.4. Bản đồ trách nhiệm sau khi cải thiện

~~~mermaid
flowchart TD
    A["DTO từ HTTP: dữ liệu thô"] --> B["Parser / xác thực tại biên"]
    B --> C["DeliveryAddress: giá trị địa chỉ"]
    B --> D["DeliveryWindow: khoảng thời gian hợp lệ"]
    C --> E["DeliveryCommand: tham số use case"]
    D --> E
    E --> F["Delivery service: quyền và quy trình"]
    F --> G["Repository / adapter: lưu trữ"]
~~~

Các Value Object kiểm soát **bất biến tự thân**; use case điều phối thao tác và kiểm tra các điều kiện **liên quan đến danh tính, quyền, lịch còn trống hoặc trạng thái Order**; repository thực hiện lưu trữ. Nhờ đó không phải đẩy toàn bộ nghiệp vụ vào một class địa chỉ hoặc khung giờ.

## 6. Phải gộp theo lý do thay đổi, không theo mức độ giống nhau

Khi thấy hai nhóm field lặp lại, hãy hỏi:

1. **Người dùng hoặc chuyên gia nghiệp vụ có gọi nhóm này bằng một tên chung không?** “Khung giờ giao” có nghĩa rõ hơn “start/end hai số”.
2. **Các giá trị có bất biến chung không?** Khung giờ cần start trước end; địa chỉ có các thành phần cần thiết theo hợp đồng.
3. **Các giá trị có thường được dùng như một đơn vị không?** Nơi định lịch cần cả start lẫn end; không nên dùng một giá trị mà lãng quên giá trị kia.
4. **Nhóm có cùng vòng đời hay lý do thay đổi không?** Khung giờ có thể thay vì đổi lịch; địa chỉ có thể đổi do khách cung cấp thông tin mới.
5. **Giữa các phần có hành vi chung đáng đặt tên không?** Ví dụ khung giờ có thể **overlaps** và **contains**, không chỉ chứa hai số.
6. **Việc gộp có tạo phụ thuộc không cần thiết không?** Một dịch vụ chỉ cần countryCode để chọn thuế có nhất thiết phải phụ thuộc toàn bộ **DeliveryAddress** hay nên nhận một **CountryCode**?

### 6.1. Phản ví dụ: hai nhóm trùng cấu trúc nhưng khác ý nghĩa

Giả sử **PromotionPeriod** và **DeliveryWindow** đều chứa start và end. Chúng có thể trùng về hai timestamp, nhưng điều kiện biên có thể khác: một chương trình khuyến mãi tính đến hết ngày theo múi giờ kinh doanh, còn khung giao hàng là khoảng nửa mở theo thời điểm UTC. Gộp vào một class **TimeRange** duy nhất có thể khiến mọi caller phải biết các flag hoặc quy tắc ngoại lệ.

Nếu cùng một phép toán khoảng thời gian thực sự được dùng rộng rãi và có **hợp đồng giống nhau**, một **TimeInterval** tổng quát có thể hữu ích. Nhưng hãy **chứng minh cùng ngữ nghĩa** trước khi tái sử dụng. Tương tự, **BillingAddress** và **DeliveryAddress** có thể cùng dùng cấu trúc dữ liệu địa chỉ cơ bản nhưng có điều kiện hợp lệ, vòng đời và người sở hữu khác nhau.

### 6.2. Phản ví dụ: mọi tham số cùng xuất hiện trong một lời gọi

~~~ts
function renderOrderSummary(
  customerName: string,
  orderTotalCents: number,
  orderStatus: string,
  themeName: string
): string {
  // Các giá trị cùng cần để render, nhưng chưa phải một Value Object.
  return "";
}
~~~

Chúng cùng xuất hiện do nhiệm vụ **render**. Một **OrderSummaryViewModel** có thể là Parameter Object hợp lý để truyền cho UI, nhưng việc tạo Value Object nghiệp vụ với bất biến chung giữa **themeName** và **orderTotalCents** sẽ thiếu cơ sở.

## 7. Kiểm tra danh tính, tính bất biến và quyền sở hữu

### 7.1. Giá trị khác thực thể ở đâu?

Hai **DeliveryWindow** có cùng start/end được xem là bằng nhau theo **giá trị** trong mô hình ví dụ. Ngược lại, hai **Shipment** có thể có địa chỉ và khung giờ giống nhau nhưng vẫn là **hai lô giao hàng riêng** với danh tính và lịch sử khác nhau. Shipment phù hợp làm **Entity** khi cần theo dõi mã vận đơn, trạng thái và vòng đời riêng.

~~~ts
type ShipmentId = string;

class Shipment {
  constructor(
    readonly id: ShipmentId,
    readonly address: DeliveryAddress,
    readonly window: DeliveryWindow
  ) {}
}
~~~

Đây là một mẫu dữ liệu rút gọn để phân biệt danh tính; chưa mô hình hóa đầy đủ vòng đời shipment. Không nên đặt trạng thái giao hàng, thanh toán, hay quyền cập nhật vào **DeliveryAddress** chỉ vì những thông tin đó xuất hiện gần field địa chỉ.

### 7.2. Đừng đưa trạng thái mutable vào Value Object một cách tùy tiện

Một class **DeliveryWindow** mà caller được phép gán lại **startAtUtcMs** hoặc **endAtUtcMs** có thể rơi vào trạng thái start >= end. Cách bảo vệ là **không có setter**, tạo giá trị mới khi đổi lịch rồi chuyển nó qua chủ sở hữu quy trình.

**Readonly** của TypeScript bảo vệ lúc kiểm tra kiểu; **Object.freeze** trong ví dụ bảo vệ các field trực tiếp ở runtime. Dữ liệu mới đọc từ JSON hoặc ORM vẫn phải đi qua factory/parse hợp lệ, tránh ép kiểu trực tiếp mà bỏ qua bất biến.

### 7.3. Không nhầm việc cùng lưu với việc cùng sở hữu

Các cột địa chỉ và khung giờ có thể nằm trong cùng bảng **shipments**. Nhưng điều này không buộc chúng thành một Value Object duy nhất. Một field thuộc **database schema** còn giá trị thuộc **mô hình nghiệp vụ**; nhiều Value Object có thể được ánh xạ vào một bảng và một Value Object cũng có thể cần nhiều cột.

Khi **đơn hàng đã xác nhận** cần giữ địa chỉ giao tại thời điểm đặt, hệ thống có thể lưu snapshot địa chỉ trong Order/Shipment thay vì tham chiếu tới **địa chỉ hồ sơ có thể bị sửa sau này**. Câu hỏi cần giải quyết là **giá trị này thuộc thời điểm nào, ai được thay, và ai giữ bản lịch sử**.

## 8. Test bảo vệ ranh giới giá trị trước và sau refactoring

Những test sau dùng **node:assert/strict**, giả định các class trong phần 5 đã được định nghĩa/import vào module test.

### 8.1. Test tạo giá trị và bất biến

~~~ts
import assert from "node:assert/strict";

const addressA = DeliveryAddress.create({
  line1: " 12 Example Street ",
  city: " Ho Chi Minh City ",
  countryCode: "vn",
  postalCode: "700000"
});
const addressB = DeliveryAddress.create({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN",
  postalCode: "700000"
});

assert.equal(addressA.countryCode, "VN");
assert.equal(addressA.equals(addressB), true);
assert.throws(
  () => DeliveryAddress.create({
    line1: "",
    city: "Hanoi",
    countryCode: "VN"
  }),
  /INVALID_DELIVERY_ADDRESS/
);

const morning = DeliveryWindow.create(1_000, 2_000);
const noon = DeliveryWindow.create(2_000, 3_000);
const overlapping = DeliveryWindow.create(1_500, 2_500);

assert.equal(morning.contains(1_000), true);
assert.equal(morning.contains(2_000), false);
assert.equal(morning.overlaps(noon), false);
assert.equal(morning.overlaps(overlapping), true);
assert.throws(
  () => DeliveryWindow.create(2_000, 1_000),
  /INVALID_DELIVERY_WINDOW/
);
assert.throws(
  () => DeliveryWindow.create(Number.NaN, 3_000),
  /INVALID_DELIVERY_WINDOW/
);
~~~

Những assertion này kiểm tra các quy tắc do **hai Value Object tự sở hữu**. Chúng không chứng minh rằng địa chỉ đó giao được hàng hay khung giờ còn chỗ. Đây là các quy tắc cần thêm nguồn dữ liệu và test ở tầng sử dụng.

### 8.2. Test hành vi use case, không chỉ test cấu trúc class

Trước khi chuyển chữ ký hàm từ bảy tham số sang **DeliveryCommand**, cần ghi lại hành vi quan sát được: request nào hợp lệ, khi nào bị từ chối, điều gì được lưu và lỗi có ảnh hưởng transaction hay không. Test chỉ xác nhận **số lượng tham số giảm** không bảo vệ được hành vi.

Một unit test cho use case có thể dùng repository giả để ghi lại dữ liệu đã lưu; integration test nên bảo vệ ánh xạ vào database, JSON và các hệ thống ngoài. Nếu chuẩn hóa địa chỉ làm thay đổi nội dung hiển thị hoặc xóa khoảng trắng mà người dùng muốn giữ, cần kiểm tra yêu cầu trước khi coi đó là refactoring thuần.

### 8.3. Kiểm thử các ranh giới khó

| Tình huống | Kiểm tra cần thiết | Vì sao? |
| --- | --- | --- |
| start và end bằng nhau | Factory từ chối | Khoảng rỗng bị cấm theo hợp đồng ví dụ |
| Hai khoảng tiếp giáp | Không chồng lấn theo quy ước [start, end) | Tránh đặt lịch trùng do sai điều kiện biên |
| Giá trị UTC không nguyên hoặc quá giới hạn an toàn | Factory từ chối | Tránh phép so sánh timestamp không ổn định |
| countryCode viết thường | Chuẩn hóa có chủ đích | Tránh các caller xử lý khác nhau |
| Địa chỉ thiếu city | Từ chối trong hợp đồng ví dụ | Bất biến cấu trúc tối thiểu |
| Địa chỉ có Unicode, dấu câu | Bảo toàn dữ liệu hợp lệ | Không áp regex ASCII lên mọi tên đường hoặc thành phố |
| Nạp bản ghi lịch sử thiếu field mới | Cơ chế migration/compatibility rõ | Tránh làm hỏng dữ liệu cũ khi thay đổi schema |
| Hai request đổi lịch cùng lúc | Kiểm soát ghi cạnh tranh ở repository/use case | Value Object bất biến chưa ngăn lost update |

Không nhất thiết viết test cho mọi dòng getter. Nên ưu tiên **bất biến, đường đi sử dụng thật, điều kiện biên và nguy cơ tương thích**.

## 9. Refactoring theo từng bước để giữ tương thích

Một cách làm có thể kiểm soát:

1. **Đọc các nơi sử dụng nhóm dữ liệu.** Phân biệt các caller đang áp dụng cùng quy tắc với các caller chỉ có cấu trúc tương tự.
2. **Đặt tên ý nghĩa nhóm.** Ví dụ **DeliveryAddress** và **DeliveryWindow** thay vì **CommonFields** hoặc **DataBundle**.
3. **Xác định hợp đồng hiện tại.** Giá trị nào tùy chọn, cách chuẩn hóa, khoảng thời gian là đóng hay nửa mở, cách xử lý lỗi, schema nào đang được dùng?
4. **Viết characterization test.** Ghi lại hành vi hiện có trước khi đổi cấu trúc; xác định riêng bug cần sửa và thay đổi nghiệp vụ được yêu cầu.
5. **Tạo kiểu mới ở nội bộ.** Bổ sung factory/parse có kiểm chứng và các phép toán có ý nghĩa. Chưa cần đổi public API ngay.
6. **Chuyển một luồng có test.** Giới thiệu Parameter Object hoặc Value Object vào use case, giữ mapping ở biên nếu consumer ngoài còn dùng các field cũ.
7. **Loại bỏ logic trùng lặp khi đã xác minh.** Chuyển các phép kiểm tra thuộc cùng giá trị về factory/value object; tránh duy trì hai nguồn quy tắc.
8. **Đọc diff và chạy kiểm chứng phù hợp.** Type-check, unit test, integration test, test serialization và migration khi thay hợp đồng lưu trữ.
9. **Đo kết quả ở lần thay đổi kế tiếp.** Khi thêm quy tắc địa chỉ mới hoặc sửa điều kiện khung giờ, nhóm có ít điểm sửa không liên quan hơn không?

### 9.1. DTO bên ngoài có thể vẫn dùng các field cũ

~~~ts
type ScheduleDeliveryDto = {
  orderId: string;
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
  startAtUtcMs: number;
  endAtUtcMs: number;
};

function toDeliveryCommand(dto: ScheduleDeliveryDto): DeliveryCommand {
  return {
    orderId: dto.orderId,
    address: DeliveryAddress.create({
      line1: dto.line1,
      city: dto.city,
      countryCode: dto.countryCode,
      postalCode: dto.postalCode
    }),
    window: DeliveryWindow.create(
      dto.startAtUtcMs,
      dto.endAtUtcMs
    )
  };
}
~~~

DTO tiếp tục phù hợp với payload cũ; ở bên trong, use case nhận các khái niệm đã được kiểm chứng. Ví dụ giả định **dto đã qua kiểm tra schema runtime** trước khi gọi **toDeliveryCommand**. Trong hệ thống thực, dữ liệu từ HTTP được coi là chưa tin cậy dù TypeScript gắn kiểu cho biến.

### 9.2. Cẩn trọng với thay đổi công khai

Đổi một API từ các tham số/field riêng sang **address: {...}** và **window: {...}** có thể làm client cũ không tương thích. Không nên tự xem đây là refactoring nội bộ. Có thể giữ adapter tương thích, cung cấp version API hoặc triển khai chuyển đổi theo giai đoạn. Nếu database từng lưu địa chỉ chỉ dưới dạng một string tự do, cần kế hoạch chuyển đổi/bảo toàn dữ liệu; không nên tự tách địa chỉ bằng dấu phẩy rồi khẳng định đã chuẩn hóa.

### 9.3. Khi Value Object trở thành “nút thắt dùng chung”

Nếu nhiều nhóm có chính sách địa chỉ khác nhau, ép tất cả qua một **GlobalAddress** với hàng chục tùy chọn có thể gây coupling. **DeliveryAddress** và **BillingAddress** có thể chia sẻ một kiểu cấu trúc cơ bản, nhưng nên có quy tắc kiểm chứng theo ngữ cảnh nếu yêu cầu khác nhau. Không biến một value object thành nơi chứa mọi hành vi của các đối tượng khác.

## 10. Liên hệ Data Clumps với các code smell khác

Data Clumps có thể cùng xuất hiện với những smell trọng tâm của học phần, nhưng mỗi nhãn chỉ là **manh mối**, không tự xác nhận nguyên nhân:

| Code smell | Mối liên hệ có thể có | Cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một hàm dài nhận nhiều biến riêng lẻ rồi lặp kiểm tra địa chỉ/khung giờ | Trích nhóm dữ liệu có làm rõ các bước nghiệp vụ không, hay chỉ thêm lớp bọc? |
| **Large Class** | Lớp ôm nhiều nhóm field và logic xác thực không liên quan | Các nhóm có bất biến và lý do thay đổi độc lập nào? |
| **Duplicate Code** | Nhiều hàm cùng trim/parse địa chỉ hoặc kiểm tra start < end | Có thực sự cùng hợp đồng giá trị không, hay quy tắc từng miền khác nhau? |
| **Feature Envy** | Service ngoài liên tục đọc các field của một nhóm để tự quyết định logic | Phép toán như **overlaps** có nên đặt gần **DeliveryWindow** không? |
| **Shotgun Surgery** | Thêm một field địa chỉ buộc chỉnh nhiều chữ ký và adapter | Đó là sự phân tán của một khái niệm hay nhiều hợp đồng ngoài cần cập nhật chính đáng? |

Ví dụ, chuyển **startAtUtcMs/endAtUtcMs** vào **DeliveryWindow** có thể giảm Duplicate Code ở phép kiểm tra và giúp tránh truyền đảo thứ tự. Nhưng nếu một lần thay đổi khung giờ vẫn buộc sửa toàn bộ logic tính giá, gửi thông báo và lịch tài xế, cần xem ranh giới **trách nhiệm nghiệp vụ** rộng hơn, không chỉ kiểu dữ liệu.

## 11. Kiểm chứng bằng ngữ cảnh, lịch sử và chỉ số

### 11.1. Câu hỏi điều tra cần xuất phát từ thay đổi thật

Ví dụ nhóm nhận yêu cầu: **“Không chấp nhận đặt khung giao ngược thời gian và báo lỗi thống nhất ở mọi endpoint.”** Trước khi refactor, hãy tìm:

- Bao nhiêu nơi đang tự so sánh start và end?
- Có nơi nào hiểu end là **bao gồm** và nơi khác hiểu **không bao gồm** không?
- Có điểm nào đọc timestamp ở local time rồi coi là UTC không?
- Các nơi dùng **cùng một khái niệm khung giao hàng**, hay có cả khoảng khuyến mãi/tạm giữ tồn kho với quy tắc khác?
- Test hiện tại bao phủ trường hợp start = end và khung tiếp giáp chưa?

Đây là bằng chứng cho việc gom quy tắc vào một **DeliveryWindow** có hợp đồng rõ. Nếu codebase chỉ có một hàm địa phương rất ngắn và không có yêu cầu tái sử dụng hay bất biến phức tạp, trích value object có thể chưa đáng chi phí.

### 11.2. Chỉ số hỗ trợ, không tự ra quyết định

| Quan sát | Có thể giúp gì? | Giới hạn |
| --- | --- | --- |
| Số lần cùng nhóm tham số lặp lại | Định vị nơi có Data Clumps | Hai nhóm giống tên chưa chắc cùng ý nghĩa |
| Độ dài chữ ký hàm | Phát hiện nguy cơ nhầm đối số, khó đọc | Nhiều tham số có thể hợp lý trong adapter đơn giản |
| Số nơi kiểm tra/chuẩn hóa cùng cấu trúc | Thấy quy tắc bị phân tán | Phải xác minh đó là cùng một chính sách |
| Số lỗi truyền đảo, thiếu field, sai đơn vị/biên | Xác định chi phí thực của thiết kế | Cần dữ liệu lỗi đủ tin cậy và ngữ cảnh |
| Lịch sử PR: các file cùng đổi | Phát hiện một thay đổi phải lan nhiều nơi | Một PR có thể gom nhiều thay đổi độc lập |
| Thời gian đọc hiểu, review và sửa test | Đánh giá khả năng bảo trì sau refactor | Phụ thuộc kinh nghiệm nhóm và quy mô yêu cầu |
| Số type/class tăng sau refactor | Phát hiện nguy cơ tạo trừu tượng quá mức | Không tự tốt hoặc xấu; đánh giá qua trách nhiệm và hành vi |

Không có ngưỡng cố định “xuất hiện ba lần là phải tạo class”. **Số lần lặp là tín hiệu ưu tiên điều tra; bất biến và lý do thay đổi mới quyết định ranh giới.**

## 12. Những lỗi thường gặp khi tách cụm dữ liệu

**Lỗi 1: Biến mọi danh sách tham số thành một object.** Điều này chỉ chuyển một loạt biến vào túi dữ liệu, có thể khiến người đọc phải mở type để biết field nào quan trọng. Với hàm cục bộ đơn giản, vài tham số được đặt tên rõ có thể dễ hơn.

**Lỗi 2: Gộp vì hình dạng giống nhau.** Hai khoảng thời gian có điều kiện biên khác nhau không nhất thiết nên dùng cùng một Value Object. Hai địa chỉ có vòng đời và quy tắc khác nhau cũng không nên bị ép về một chính sách.

**Lỗi 3: Đặt getter/setter công khai rồi xem như đã bảo vệ bất biến.** Caller vẫn có thể tạo khoảng start >= end. Nếu mục tiêu là bảo đảm giá trị hợp lệ, phải kiểm soát cách tạo và thay đổi.

**Lỗi 4: Trộn dữ liệu của entity vào value object.** Thêm **shipmentId**, trạng thái giao hàng và logic retry vào **DeliveryWindow** làm mất tính tập trung. Value Object nói về một giá trị; Entity quản lý danh tính và vòng đời.

**Lỗi 5: Đẩy mọi kiểm tra vào constructor.** Một value object tự kiểm tra được start < end, nhưng **khung còn trống**, **người dùng có quyền đặt lịch** hoặc **địa chỉ có được hãng vận chuyển hỗ trợ không** phụ thuộc tài nguyên và ngữ cảnh, thường nên nằm ở service/domain thích hợp.

**Lỗi 6: Tự ý thay đổi chuẩn hóa dữ liệu.** Việc trim, chuẩn hóa chữ hoa hoặc parse timestamp có thể thay đổi hành vi và dữ liệu hiển thị. Cần xác minh hợp đồng cũ, test và phương án tương thích trước khi thay.

**Lỗi 7: Dùng chung một Value Object toàn hệ thống quá sớm.** Một kiểu chung có thể phải nhận quá nhiều cờ hoặc phụ thuộc vào nhiều module, tạo **Large Class** mới hoặc làm thay đổi nhỏ lan rộng.

## 13. Bài tập thực hành và lời giải gợi ý

### Bài tập 1. Hai tham số có tạo thành Value Object?

~~~ts
function applyPriceFilter(minCents: number, maxCents: number): void {
  // ...
}
~~~

**Câu hỏi:** Có nên tạo **PriceRange**?

**Gợi ý:** Nếu nhiều nơi cần cùng quy tắc **min <= max**, cùng ý nghĩa tiền tệ và các phép toán **contains/overlaps**, một Value Object có thể có ích. Nếu đây chỉ là một bộ lọc UI địa phương và giá trị **min/max** có thể để trống tùy ý, một Parameter Object đơn giản cũng có thể phù hợp. Cần xem cả cách biểu diễn “không giới hạn”.

### Bài tập 2. Cụm tên, email và số điện thoại

Một trang đăng ký nhận hàng dùng **recipientName, recipientEmail, recipientPhone**. Hai API khác cũng dùng ba trường này nhưng một API chỉ gửi thông báo email, API kia liên hệ tài xế bằng điện thoại.

**Gợi ý:** Có thể có khái niệm **RecipientContact**, nhưng phải hỏi liệu email/phone có bắt buộc cùng lúc hay tùy kênh, quy tắc kiểm chứng có giống nhau không, và dữ liệu thay đổi theo người nhận hay theo đơn giao. Không nên biến mọi thông tin khách hàng thành một **CustomerData** lớn hoặc bắt các API chỉ cần email phải truyền cả số điện thoại.

### Bài tập 3. Bằng nhau theo giá trị hay danh tính?

Hai lô hàng A và B có cùng địa chỉ giao và cùng khung giờ. Có nên xem A và B là một?

**Gợi ý:** Không. **DeliveryAddress** và **DeliveryWindow** có thể bằng nhau theo giá trị, nhưng **Shipment** là một thực thể có ID và vòng đời riêng. Không nên dùng **address.equals()** làm điều kiện xác định hai lô hàng cùng danh tính.

### Bài tập 4. Khi nào refactoring làm đổi hành vi?

Trước đây hệ thống cho phép start = end và biểu diễn đó là một “yêu cầu chọn lại giờ giao”. Sau refactor, **DeliveryWindow.create** từ chối mọi trường hợp bằng nhau.

**Gợi ý:** Đây là **thay đổi nghiệp vụ** nếu dữ liệu cũ dùng start = end với ý nghĩa hợp lệ. Cần tìm loại dữ liệu và hợp đồng thực, có thể mô hình hóa một trạng thái **unscheduled** riêng, thay vì ép nó thành một khoảng thời gian không hợp lệ. Việc tách object không được âm thầm thay đổi quy tắc đã chấp nhận.

### Bài tập 5. Phân biệt Data Clumps với tham số use case

Một lệnh **CreateOrder** gồm **customerId, cartItems, shippingAddress, couponCode, paymentMethod**. Có nên biến tất cả thành một Value Object có phép **equals**?

**Gợi ý:** Một **CreateOrderCommand** làm Parameter Object có thể rõ nghĩa và giúp truyền dữ liệu. Nhưng các thành phần có trách nhiệm riêng, chưa đủ cơ sở để coi toàn bộ command là một Value Object nghiệp vụ với bất biến chung hoặc so sánh theo giá trị. **shippingAddress** có thể là Value Object riêng; **customerId** là danh tính; **cartItems** có thể thuộc một mô hình giỏ hàng.

### Bài tập 6. Đánh giá kết quả sau tách

Nhóm đã tạo **DeliveryAddress** nhưng vẫn duy trì năm bản sao hàm **isValidDeliveryAddress** ở các service. Một lần thêm quy tắc quốc gia mới vẫn phải sửa đủ năm nơi.

**Gợi ý:** Số class tăng chưa làm giảm Duplicate Code hay Shotgun Surgery. Cần xác nhận năm nơi có cùng hợp đồng không, chuyển quy tắc thuộc bản thân giá trị về parser/factory hoặc chính sách có chủ sở hữu phù hợp, rồi cập nhật test và consumer. Nếu các nơi có quy tắc khác nhau, cần đặt tên và ranh giới riêng, không cưỡng ép dùng một hàm chung.

## 14. Ghi nhớ

**Data Clumps là tín hiệu rằng một nhóm dữ liệu có thể đang thiếu khái niệm và trách nhiệm rõ ràng**, không phải mệnh lệnh gộp mọi field lặp lại. Hãy xem nhóm đó có **ý nghĩa chung, bất biến chung, phép toán chung và lý do thay đổi liên quan** hay không.

**Parameter Object** giúp truyền tham số; **DTO/Data Object** mô tả cấu trúc trao đổi; **Value Object** mô hình hóa một giá trị có hợp đồng, thường bất biến và so sánh theo giá trị; **Entity** quản lý danh tính và vòng đời. Chọn loại phù hợp với ngữ cảnh thay vì tạo class theo thói quen.

Refactoring thành công khi **các quy tắc của giá trị có một nơi sở hữu**, nơi sử dụng đọc dễ hơn, giảm lỗi truyền nhầm và phạm vi sửa đổi được khoanh vùng. Cần chứng minh qua **test, lịch sử thay đổi và chi phí bảo trì thực tế**; vẫn phải giữ tương thích API, dữ liệu lưu trữ và các ranh giới nghiệp vụ ngoài giá trị. Mục tiêu là **thiết kế rõ nghĩa và dễ thay đổi**, không phải có càng nhiều đối tượng càng tốt.
