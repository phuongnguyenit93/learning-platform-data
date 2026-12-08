# Đưa hành vi liên quan về nơi sở hữu nhóm dữ liệu

Trong một hệ thống giao hàng, ba thông tin **thời điểm bắt đầu**, **thời điểm kết thúc** và **múi giờ hiển thị** có thể xuất hiện cùng nhau ở phần đặt lịch, xác nhận đơn, bộ lọc báo cáo và API. Những nơi đó liên tục truyền ba tham số riêng lẻ, kiểm tra tính hợp lệ của khoảng thời gian và tự diễn giải xem một mốc có nằm trong khung giờ giao hay không. Khi một yêu cầu thay đổi quy tắc ở thời điểm cuối khoảng, có nơi cập nhật, có nơi bị quên.

Đây là tình huống đáng khảo sát với **Data Clumps (cụm dữ liệu)**: một nhóm trường hoặc tham số thường xuất hiện cùng nhau, có mối liên hệ ý nghĩa và đôi khi thiếu một chủ sở hữu rõ ràng cho các bất biến và hành vi liên quan. Nhưng **gom dữ liệu thành object chưa đủ để giải quyết vấn đề**. Nếu logic kiểm tra, so sánh và tính toán vẫn nằm rải rác, các luồng vẫn phải hiểu và tự diễn giải cùng một khái niệm.

Bài học thuộc chương **Cụm dữ liệu** tập trung vào câu hỏi: **Khi nào nên chuyển hành vi về thành phần sở hữu một nhóm dữ liệu, nên chuyển hành vi nào và phải kiểm chứng ra sao?** Ta sẽ chẩn đoán bằng ngữ cảnh, lịch sử thay đổi, kiểm thử và chỉ số, rồi chọn kỹ thuật như Introduce Parameter Object, Extract Class, Move Method hoặc value object theo đúng trách nhiệm thay vì refactor máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra các nhóm trường hoặc tham số thường đi cùng nhau và phân biệt sự trùng hợp với một **khái niệm nghiệp vụ thống nhất**.
2. Xác định **bất biến** và **hành vi thuần** nên nằm cùng nhóm dữ liệu, thay vì ở một utility hoặc caller xa nó.
3. Phân biệt hành vi của **value object**, chính sách nghiệp vụ theo ngữ cảnh, tầng ứng dụng và adapter kỹ thuật.
4. Thực hiện quá trình tách đối tượng và di chuyển hành vi từng bước, bảo toàn hợp đồng, thứ tự kiểm tra và khả năng tương thích.
5. Thiết kế test cho trường hợp biên, cách chuyển dữ liệu từ API/JSON và các nơi sử dụng để đo lợi ích thực tế.

## 1. Data Clumps là dấu hiệu gì?

Một cụm dữ liệu xuất hiện khi nhiều giá trị **có xu hướng được dùng, truyền hoặc thay đổi cùng nhau**:

- Cặp **startAt/endAt** trong các hàm đặt lịch, tính thời hạn và hiển thị lịch.
- Bộ **length/width/height** của một kiện hàng, liên tục xuất hiện trong các phép tính kích thước.
- **amount/currency** tạo thành một khoản tiền, kèm các quy tắc cộng và so sánh theo tiền tệ.
- **street/city/postalCode/country** được truyền đồng thời trong nhiều thao tác địa chỉ.
- **latitude/longitude** xuất hiện cùng nhau trong tính khoảng cách hoặc định vị.

Nhưng không phải cứ gặp hai trường cạnh nhau là có Data Clumps cần sửa. Để đánh giá, hãy hỏi: **Nếu bỏ một trường khỏi nhóm, những thao tác đang sử dụng nhóm này có còn đủ nghĩa không?** Đó là một phép gợi ý hữu ích, không phải tiêu chuẩn kết luận. Thông tin thời gian bắt đầu và kết thúc thường tạo thành một **khoảng thời gian**; hai chuỗi bất kỳ cạnh nhau trong DTO có thể không tạo ra khái niệm tương tự.

### 1.1. Dấu hiệu trong mã nguồn

| Biểu hiện quan sát được | Giả thuyết cần kiểm tra | Vì sao chưa đủ để kết luận? |
| --- | --- | --- |
| Ba tham số lặp lại ở nhiều chữ ký hàm. | Chúng có thể là một khái niệm đang thiếu tên. | Một API adapter có thể nhận đúng các trường của hợp đồng ngoài. |
| Cùng cặp trường xuất hiện trong nhiều lớp. | Dữ liệu có thể đang được sao chép hoặc diễn giải ở nhiều nơi. | Dữ liệu có thể được truyền qua các tầng vì trách nhiệm tích hợp hợp lệ. |
| Có nhiều hàm cùng kiểm tra điều kiện trên một nhóm trường. | Bất biến của nhóm dữ liệu có thể chưa có chủ sở hữu. | Các điều kiện có thể thuộc chính sách khác nhau theo ngữ cảnh. |
| Hàm ở nơi khác liên tục lấy trường của object rồi tính toán. | Có thể có **Feature Envy** đối với nhóm dữ liệu. | Bộ chuyển đổi/hiển thị có lý do chính đáng để đọc nhiều trường. |
| Một thay đổi về quy tắc của nhóm buộc sửa nhiều file. | Có thể có **Shotgun Surgery** hoặc trùng lặp tri thức nghiệp vụ. | Thêm một trường vào API, giao diện và persistence có thể là thay đổi xuyên tầng bình thường. |

Điều cần chứng minh không phải “có ba trường đi cùng nhau”, mà là **việc thiếu ranh giới thích hợp đang gây khó đọc, khó kiểm thử, lỗi dữ liệu hoặc chi phí thay đổi**.

### 1.2. Gom dữ liệu khác chuyển hành vi

**Gom dữ liệu**: thay ba tham số bằng một object có tên rõ, chẳng hạn **DeliveryWindow**.

**Chuyển hành vi**: đặt những phép kiểm tra hoặc thao tác thuộc khái niệm **DeliveryWindow** vào chính thành phần quản lý khoảng thời gian đó, ví dụ **contains**, **overlaps** và kiểm tra **startsAt < endsAt**.

Nếu chỉ gom dữ liệu nhưng vẫn có ba hàm ở ba module tự tính **contains** với các quy tắc biên khác nhau, vấn đề về **quyền sở hữu quy tắc** vẫn tồn tại.

Ngược lại, không phải mọi thao tác nhận DeliveryWindow đều nên chuyển vào nó. Truy vấn slot trống từ database hoặc gửi email xác nhận lịch thường là trách nhiệm của tầng ứng dụng và hạ tầng.

## 2. Tình huống xuyên suốt: khoảng thời gian giao hàng

Giả sử hệ thống cho khách chọn một khung thời gian giao hàng. Trong phạm vi ví dụ:

- Khung giờ được biểu diễn bằng hai mốc **startsAtMs** và **endsAtMs** theo số mili giây kể từ Unix epoch.
- **startsAtMs** phải **nhỏ hơn** **endsAtMs**, độ dài phải là số nguyên an toàn.
- Khoảng thời gian theo quy ước **nửa mở [bắt đầu, kết thúc)**: có tính thời điểm bắt đầu, **không tính** thời điểm kết thúc.
- Hai khoảng chỉ chạm nhau ở biên (kết thúc khoảng A bằng bắt đầu khoảng B) **không được xem là giao nhau**.
- Múi giờ dùng để hiển thị theo địa phương là **mối quan tâm riêng**; phép so sánh các instant đã chuẩn hóa không tự cần một chuỗi múi giờ đi kèm.

Quy ước nửa mở là **đặc tả giả định của bài**, không phải chuẩn bắt buộc của mọi sản phẩm. Nếu hệ thống đang dùng khoảng đóng hoặc quy tắc lịch địa phương khác, phải giữ đúng hợp đồng ấy khi refactor.

### 2.1. Hiện trạng: dữ liệu đi cùng nhau nhưng logic nằm rải rác

~~~typescript
// Trong phần hiển thị lịch.
function isWithinDeliverySlot(
  startsAtMs: number,
  endsAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= startsAtMs && nowMs <= endsAtMs;
}

// Trong bộ lập lịch.
function hasSlotConflict(
  aStartMs: number,
  aEndMs: number,
  bStartMs: number,
  bEndMs: number
): boolean {
  return aStartMs <= bEndMs && bStartMs <= aEndMs;
}

// Trong luồng xác nhận đơn.
function validateSlotBounds(
  startsAtMs: number,
  endsAtMs: number
): boolean {
  return startsAtMs < endsAtMs;
}
~~~

Ta thấy **startsAtMs/endsAtMs** lặp ở nhiều chữ ký. Các caller phải ghi nhớ thứ tự đầu và cuối. Đồng thời, hai phép tính đầu dùng **<=** nên coi mốc kết thúc là thuộc khoảng và coi hai khoảng chỉ chạm biên là xung đột. Nếu đặc tả thật sự là khoảng nửa mở, chúng đang **khác hợp đồng**.

Không thể kết luận chỉ từ mã rằng cách dùng **<=** là bug: có thể từng luồng cố ý dùng quy tắc khác nhau. Hãy đối chiếu yêu cầu và test trước. Trong tình huống minh họa, ta đã xác nhận cùng một quy ước nửa mở, nên các cách diễn giải rải rác là vấn đề thật sự cần giải quyết.

### 2.2. Đường đi của dữ liệu và quyết định

~~~mermaid
flowchart TD
  API["API nhận start/end từ client"] --> PARSE["Parse và xác thực dữ liệu"]
  PARSE --> WIN["DeliveryWindow"]
  WIN --> UI["UI đọc kết quả/hiển thị"]
  WIN --> POLICY["Chính sách lựa chọn khung giờ"]
  POLICY --> APP["Ứng dụng đặt lịch"]
  APP --> STORE["Repository: slot đã được đặt"]
  APP --> NOTIFY["Thông báo xác nhận"]
~~~

Sơ đồ làm rõ hai việc khác nhau:

1. **DeliveryWindow** nên chịu trách nhiệm về bản chất của một khoảng thời gian: đầu, cuối, thời lượng, mốc có nằm trong khoảng không, hai khoảng có giao nhau không.
2. **Ứng dụng đặt lịch** chịu trách nhiệm đọc các slot đã đặt, kiểm tra quyền, xử lý cạnh tranh giữa các yêu cầu, ghi nhận kết quả và phát thông báo.

Hành vi chỉ dùng trạng thái **nội tại** của khoảng thời gian là ứng viên mạnh để chuyển vào DeliveryWindow. Hành vi cần dữ liệu **bên ngoài đang thay đổi** thường không nên tự động chuyển vào object đó.

## 3. Tạo một chủ sở hữu rõ ràng cho nhóm dữ liệu

Ta có thể chuyển cặp giá trị vào một **value object** chứa bất biến và hành vi liên quan. Ví dụ TypeScript sau dùng constructor riêng để khuyến khích mọi caller tạo object qua factory.

~~~typescript
class DeliveryWindow {
  private constructor(
    public readonly startsAtMs: number,
    public readonly endsAtMs: number
  ) {}

  static create(
    startsAtMs: number,
    endsAtMs: number
  ): DeliveryWindow {
    if (
      !Number.isSafeInteger(startsAtMs) ||
      !Number.isSafeInteger(endsAtMs)
    ) {
      throw new Error("Delivery window requires safe timestamps");
    }

    const durationMs = endsAtMs - startsAtMs;
    if (!Number.isSafeInteger(durationMs) || durationMs <= 0) {
      throw new Error("Delivery window bounds are invalid");
    }

    return new DeliveryWindow(startsAtMs, endsAtMs);
  }

  durationMs(): number {
    return this.endsAtMs - this.startsAtMs;
  }

  contains(instantMs: number): boolean {
    return Number.isSafeInteger(instantMs) &&
      instantMs >= this.startsAtMs &&
      instantMs < this.endsAtMs;
  }

  overlaps(other: DeliveryWindow): boolean {
    return this.startsAtMs < other.endsAtMs &&
      other.startsAtMs < this.endsAtMs;
  }
}
~~~

Hành vi **contains**, **overlaps**, **durationMs** chỉ cần những giá trị thuộc chính DeliveryWindow (hoặc một DeliveryWindow khác). Chúng không cần truy vấn database, gọi API hay biết cách hiển thị lịch. Vì vậy, việc đặt chúng cùng chủ sở hữu với dữ liệu giúp nhóm có **một nơi rõ ràng để đọc và kiểm tra quy ước [start, end)**.

Factory kiểm tra các mốc là số nguyên an toàn và thời lượng dương trong miền biểu diễn được. TypeScript **private constructor** hạn chế cách tạo instance khi kiểm tra kiểu; bản thân từ khóa **private** không phải ranh giới bảo mật runtime tuyệt đối. Dữ liệu đi từ JSON vẫn phải được đưa qua factory và xác thực tại biên.

### 3.1. Lời gọi trở nên rõ nghĩa

~~~typescript
const morning = DeliveryWindow.create(
  1_900_000_000_000,
  1_900_003_600_000
);

const afternoon = DeliveryWindow.create(
  1_900_003_600_000,
  1_900_007_200_000
);

console.log(morning.durationMs());           // 3600000
console.log(morning.contains(morning.startsAtMs)); // true
console.log(morning.contains(morning.endsAtMs));   // false
console.log(morning.overlaps(afternoon));    // false
~~~

Các giá trị trong ví dụ là hai khung một giờ liền nhau. Ở đầu vào thô, chúng chỉ là những con số. Sau khi dựng DeliveryWindow, **tên loại** và **các phương thức** cho người đọc biết đang thao tác với khoảng thời gian chứ không phải bốn number tùy ý.

Điểm đáng chú ý là caller không cần tự nhớ phép so sánh nào dùng **<** và phép nào dùng **<=**. Hành vi ấy do DeliveryWindow sở hữu theo đặc tả đã xác minh.

### 3.2. Chọn cách biểu diễn vừa đủ

Không phải dự án nào cũng cần class có phương thức. Với một codebase thiên về hàm thuần, cấu trúc bất biến và các hàm trong module chuyên trách cũng có thể đạt mục tiêu:

~~~typescript
type DeliveryWindowData = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
}>;

function overlapsDeliveryWindows(
  left: DeliveryWindowData,
  right: DeliveryWindowData
): boolean {
  return left.startsAtMs < right.endsAtMs &&
    right.startsAtMs < left.endsAtMs;
}
~~~

Đây là một lựa chọn hợp lệ **nếu** việc tạo dữ liệu hợp lệ được bảo đảm ở ranh giới và các quy tắc thật sự có chủ sở hữu rõ. **Đưa hành vi về nơi sở hữu dữ liệu** không nhất thiết nghĩa là ép tất cả mã vào phương thức OOP; module có chức năng cụ thể, hàm thuần hoặc value object có thể đáp ứng cùng mục tiêu thiết kế.

Tuy nhiên, một **Readonly type** trong TypeScript không tự đảm bảo dữ liệu nhận từ JSON đã hợp lệ. Nếu cần bảo vệ bất biến, hãy dùng parser/factory được kiểm thử và không cho các consumer âm thầm bỏ qua nó.

## 4. Phân biệt hành vi nội tại với chính sách theo ngữ cảnh

Một nhóm dữ liệu có thể hữu ích cho nhiều use case. Điều quan trọng là **không chuyển tất cả hành vi có liên quan về object ấy**.

### 4.1. Những hành vi thường thuộc DeliveryWindow

| Hành vi | Dữ liệu cần | Lý do phù hợp |
| --- | --- | --- |
| Kiểm tra đầu nhỏ hơn cuối và độ dài hợp lệ. | startsAtMs, endsAtMs. | Là bất biến của khoảng thời gian theo mô hình đã chọn. |
| Tính thời lượng. | startsAtMs, endsAtMs. | Chỉ phụ thuộc vào chính khoảng. |
| Kiểm tra một instant có nằm trong khoảng không. | Khoảng và instant. | Là quan hệ toán học, có quy tắc biên rõ. |
| Kiểm tra hai khoảng có giao nhau không. | Hai DeliveryWindow. | Là quan hệ giữa hai giá trị cùng khái niệm. |

### 4.2. Những hành vi nên cân nhắc đặt nơi khác

| Hành vi | Vì sao không tự chuyển vào DeliveryWindow? | Chủ sở hữu có thể phù hợp |
| --- | --- | --- |
| Tra các slot đã được khách khác đặt. | Cần truy vấn dữ liệu bên ngoài, thay đổi theo thời gian. | Scheduler/application service và repository. |
| Quyết định khách hạng GOLD được chọn slot nào. | Là chính sách khách hàng hoặc gói dịch vụ. | Eligibility policy theo nghiệp vụ. |
| Giữ chỗ slot khi có hai request đồng thời. | Cần cơ chế lưu trữ, khóa/giao dịch hoặc ràng buộc nhất quán. | Dịch vụ đặt lịch và tầng persistence. |
| Chuyển giờ thành chuỗi theo ngôn ngữ và múi giờ. | Phụ thuộc nhu cầu hiển thị và locale. | Presenter/formatter/adapter. |
| Gửi email thông báo lịch giao. | Tác dụng phụ, tích hợp bên ngoài. | Application service và notification adapter. |

Nếu di chuyển **sendDeliveryEmail** vào DeliveryWindow chỉ vì email cần start/end, object thời gian sẽ bắt đầu phụ thuộc vào I/O và giao diện. Đây không phải cải thiện ranh giới.

Một nguyên tắc hữu ích: **di chuyển logic khi trách nhiệm của nó thuộc về nhóm dữ liệu, không chỉ vì logic ấy có đọc nhiều trường của nhóm**.

## 5. Ví dụ đối chiếu: nhóm kích thước kiện hàng

Data Clumps thường rõ với bộ **length, width, height**. Các trường này luôn đi cùng nhau khi mô tả kích thước một kiện hàng; phép tính **thể tích** phụ thuộc hoàn toàn vào chúng.

### 5.1. Khi chưa có chủ sở hữu

~~~typescript
function packageVolumeCm3(
  lengthCm: number,
  widthCm: number,
  heightCm: number
): number {
  return lengthCm * widthCm * heightCm;
}

function packageFitsBox(
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  boxVolumeLimitCm3: number
): boolean {
  return lengthCm * widthCm * heightCm <= boxVolumeLimitCm3;
}
~~~

Ở ví dụ này, phép nhân xuất hiện nhiều nơi. Thậm chí tên **packageFitsBox** còn hứa hẹn quá nhiều: chỉ xét **thể tích** không đủ chứng minh kiện có thể xếp vào hộp vì còn phụ thuộc chiều từng cạnh và khả năng xoay.

Đây là hai vấn đề khác nhau: **lặp công thức thể tích** và **đặt tên/hợp đồng đánh giá vừa khít**. Nếu chỉ đưa công thức về class mà không làm rõ hợp đồng, smell về thiết kế vẫn chưa được xử lý đúng.

### 5.2. Đưa bất biến và hành vi thể tích về cùng khái niệm

~~~typescript
class PackageDimensions {
  private constructor(
    public readonly lengthCm: number,
    public readonly widthCm: number,
    public readonly heightCm: number
  ) {}

  static create(
    lengthCm: number,
    widthCm: number,
    heightCm: number
  ): PackageDimensions {
    const values = [lengthCm, widthCm, heightCm];

    if (
      values.some(value => !Number.isFinite(value) || value <= 0)
    ) {
      throw new Error("All dimensions must be positive finite values");
    }

    const volume = lengthCm * widthCm * heightCm;
    if (!Number.isFinite(volume)) {
      throw new Error("Package volume is out of supported range");
    }

    return new PackageDimensions(lengthCm, widthCm, heightCm);
  }

  volumeCm3(): number {
    return this.lengthCm * this.widthCm * this.heightCm;
  }
}
~~~

Giờ các caller có thể dùng **dimensions.volumeCm3()** mà không tự nhân ba trường. Tuy nhiên, **có vừa hộp không** và **trọng lượng quy đổi** còn phụ thuộc kích thước từng cạnh, cách xoay, hãng vận chuyển và chính sách tính phí. Những chính sách ấy không mặc nhiên thuộc PackageDimensions.

Nếu nhà vận chuyển quy định trọng lượng quy đổi bằng **thể tích / hệ số quy đổi**, chính sách chọn hệ số nên ở một **ShippingRatePolicy** hoặc thành phần tương đương; còn PackageDimensions chỉ cung cấp thông tin thể tích. Việc xác nhận kích thước dương là bất biến nội tại; việc áp dụng biểu phí là quyết định theo ngữ cảnh.

### 5.3. Tên gọi và đơn vị là một phần của hợp đồng

**lengthCm**, **widthCm**, **heightCm** rõ hơn các tên **a**, **b**, **c**. Nếu hệ thống đồng thời có milimét và xentimét, việc dùng number thô còn có thể dẫn tới lỗi chuyển đổi đơn vị. Một value object có thể giúp xác định đơn vị ở chỗ tạo và cách tính, nhưng **không thay thế** xác thực dữ liệu bên ngoài.

Đừng đặt tên **fitsInBox** nếu phương thức chỉ kiểm tra thể tích. Có thể dùng **isWithinVolumeLimit** cho kiểm tra thể tích, và dành logic xếp hộp thực sự cho thành phần có đủ thông tin về kích thước, hướng xoay và ràng buộc vật lý.

## 6. Phép thử tìm chủ sở hữu hành vi

Khi có một hàm đang dùng nhiều trường của nhóm, đừng Move Method ngay. Hãy thực hiện bốn phép thử.

### 6.1. Phép thử dữ liệu cần thiết

Hàm có thể tính hoàn toàn từ các trường của nhóm và những đối số ngữ nghĩa rõ ràng không? **contains(instantMs)** hoặc **volumeCm3()** là ứng viên mạnh. Hàm phải gọi DB, lấy cấu hình khách hàng, đọc thời điểm hiện tại hoặc phát sự kiện thường cần sự điều phối bên ngoài.

Một object có thể được truyền thêm chính sách làm tham số, nhưng điều đó không tự chứng minh nó nên sở hữu chính sách ấy.

### 6.2. Phép thử bất biến

Nếu một caller tạo start/end ngược, ai có trách nhiệm ngăn trạng thái không hợp lệ xuất hiện? Nếu mọi nơi phải tự kiểm tra **start < end**, có lý do để đặt kiểm tra ở factory của nhóm thời gian.

Nếu một quy tắc phụ thuộc tồn kho thực tế hoặc quyền khách hàng tại một thời điểm, nó không còn là bất biến nội tại của nhóm dữ liệu; nên đặt ở chính sách/use case có đủ thông tin, cùng cơ chế nhất quán phù hợp.

### 6.3. Phép thử lý do thay đổi

Khi quy ước khoảng thời gian thay đổi từ **[start, end)** sang một quy ước khác, những nơi nào phải sửa? Nếu cả UI, scheduler và báo cáo đều tự viết điều kiện, có rủi ro thay đổi lan truyền. Chuyển phép kiểm tra về một thành phần có chủ sở hữu có thể giảm số điểm phải sửa.

Nhưng khi thay đổi **giao diện hiển thị** giờ theo locale, DeliveryWindow không nên phải sửa. Khi đó presenter là chủ sở hữu hợp lý. **Những lý do thay đổi độc lập nên được tách đúng ranh giới**, kể cả khi dùng chung dữ liệu.

### 6.4. Phép thử hướng phụ thuộc

Một domain value object có cần biết HTTP, DTO, CSV, React hoặc database chỉ để tồn tại không? Nếu có, cần kiểm tra việc chuyển hành vi đã làm rò phụ thuộc vào miền hay chưa.

Ngược lại, adapter có thể đọc value object để chuyển sang DTO hoặc chuỗi hiển thị. Đọc nhiều thuộc tính không tự chứng minh Feature Envy nếu mục tiêu của adapter chính là **chuyển đổi dữ liệu**.

## 7. Khi nào dữ liệu đi cùng nhau nhưng không cần một object miền?

### 7.1. DTO và hợp đồng xuyên tầng

Một API request có thể chứa **startsAt**, **endsAt**, **locale**, **customerId** vì phía client cần gửi chúng trong một lần gọi. Điều đó không chứng minh cả bốn thuộc tính là một value object nghiệp vụ duy nhất.

Có thể dùng DTO ở ranh giới rồi tách thành những khái niệm thích hợp bên trong:

~~~typescript
type CreateDeliveryRequestDto = {
  orderId: string;
  startsAtMs: number;
  endsAtMs: number;
  displayLocale: string;
};

function toDeliveryWindow(
  dto: CreateDeliveryRequestDto
): DeliveryWindow {
  return DeliveryWindow.create(
    dto.startsAtMs,
    dto.endsAtMs
  );
}
~~~

Ở đây, **displayLocale** không được đặt vào DeliveryWindow vì cách hiển thị không phải thuộc tính cần thiết của một khoảng instant. DTO được thiết kế theo hợp đồng giao tiếp; domain object theo **bất biến và hành vi**. Hai ranh giới có thể khác nhau mà vẫn đúng thiết kế.

### 7.2. Các giá trị tình cờ cùng xuất hiện trong một báo cáo

Báo cáo khách hàng có thể cùng hiển thị **customerName**, **lastOrderAt**, **lifetimeSpendingVnd**. Chúng có mặt chung vì nhu cầu màn hình, chưa chắc tạo ra một khái niệm miền sở hữu cả ba quy tắc. Ép vào **CustomerReportInfo** rồi bắt đối tượng miền biết xuất CSV hoặc format UI có thể làm tăng phụ thuộc.

Một object để vận chuyển dữ liệu hoặc view model có thể vẫn hữu ích, nhưng **không cần di chuyển logic nghiệp vụ vào view model** chỉ vì chúng xuất hiện cạnh nhau.

### 7.3. Không có bất biến chung hoặc vòng đời thay đổi chung

Hai số **minPrice** và **maxPrice** có thể tạo thành khoảng giá trong một bộ lọc; nhưng nếu minPrice là giá trần chính sách A và maxPrice thuộc chương trình B, việc chúng cùng nằm trong một biểu mẫu chưa chắc chứng minh phải gộp vào một value object.

Hãy dùng đặc tả và thay đổi thực tế để phân biệt **liên hệ ngữ nghĩa** với **sự trùng hợp ở vị trí xuất hiện**.

## 8. Những kỹ thuật refactoring có thể kết hợp

| Vấn đề đã được xác nhận | Kỹ thuật | Điều cần giữ |
| --- | --- | --- |
| Nhiều tham số thường đi cùng nhau ở các caller. | **Introduce Parameter Object** | Vai trò, thứ tự ánh xạ và kết quả của từng trường. |
| Các trường có bất biến chung và hành vi nội tại. | **Extract Class** hoặc **Replace Primitive with Object** tạo value object. | Kiểm tra hợp lệ, đơn vị và ngữ nghĩa dữ liệu. |
| Hàm ở module ngoài tự tính quan hệ thuộc một giá trị miền. | **Move Method** hoặc chuyển sang hàm trong module sở hữu. | Cùng kết quả với các trường hợp biên. |
| Một rule bị sao chép ở nhiều nơi. | Trích xuất **Policy** hoặc dùng hành vi của value object, tùy quyền sở hữu. | Không gộp nhầm các quy tắc có vòng đời độc lập. |
| Hàm nhận nhiều giá trị để điều phối nhiều hệ thống. | Có thể **Extract Function**, **Extract Class**, cải thiện API. | Hợp đồng I/O, giao dịch, thứ tự và xử lý lỗi. |
| Cần giữ hợp đồng HTTP/CSV cũ khi đổi mô hình miền. | **Adapter/Mapper** và lộ trình chuyển đổi caller. | Tính tương thích và cách serialize/deserialize. |

**Introduce Parameter Object** thường là bước đầu giúp caller dùng một khái niệm có tên. Nhưng nếu object chỉ là túi dữ liệu và tất cả nơi khác vẫn tự kiểm tra cùng bất biến, thiết kế chưa giải quyết xong phần **hành vi thuộc nhóm dữ liệu**.

**Move Method** cần xét cả hướng phụ thuộc. Không nên chuyển logic gửi email vào DeliveryWindow chỉ vì email cần start/end; tương tự, không nên chuyển giao diện sang domain entity vì formatter đọc nhiều trường.

## 9. Refactoring từng bước với lưới an toàn

### Bước 1 — Liệt kê cụm và nơi xuất hiện

Ghi các chữ ký, cấu trúc dữ liệu và caller có **startsAtMs/endsAtMs**. Phân loại xem nơi nào chỉ chuyển dữ liệu, nơi nào thực hiện phép tính thời gian, nơi nào áp dụng chính sách đặt lịch.

Việc liệt kê giúp hình dung phạm vi; không cần tự động sửa mọi file chỉ vì thấy hai trường cùng tên.

### Bước 2 — Xác nhận một hợp đồng thống nhất

Chọn ví dụ phản chứng:

- Một slot từ **10:00 tới 11:00** có bao gồm đúng 11:00 không?
- Slot **10:00–11:00** và **11:00–12:00** có xung đột không?
- Slot có cùng thời điểm đầu và cuối có hợp lệ không?
- Instant được lưu theo epoch hay ngày giờ địa phương không có múi giờ?
- Các caller có thật sự áp dụng cùng hợp đồng không?

Nếu hai ngữ cảnh dùng hai quy ước khác nhau có chủ đích, đặt tên và chính sách riêng; đừng gộp chỉ để giảm số dòng.

### Bước 3 — Bảo vệ hành vi bằng test

Thêm test cho **contains**, **overlaps**, độ dài hợp lệ, số âm hoặc không nguyên nếu đầu vào có thể chứa, và những hợp đồng API/DB liên quan. Với mã cũ còn hành vi chưa rõ, characterization test giúp ghi nhận thực tế; cần xác minh với yêu cầu để không bảo vệ một bug.

### Bước 4 — Tạo kiểu dữ liệu có tên, giữ tương thích tạm thời

Tạo DeliveryWindow và factory, áp dụng ở một luồng nhỏ. Trong thời gian chuyển tiếp, wrapper của API cũ có thể ánh xạ hai tham số thành object mới:

~~~typescript
/** @deprecated Use isWithinWindow instead. */
function isWithinDeliverySlotLegacy(
  startsAtMs: number,
  endsAtMs: number,
  instantMs: number
): boolean {
  const window = DeliveryWindow.create(
    startsAtMs,
    endsAtMs
  );
  return window.contains(instantMs);
}

function isWithinWindow(
  window: DeliveryWindow,
  instantMs: number
): boolean {
  return window.contains(instantMs);
}
~~~

**Cần thận trọng:** wrapper trên **không bảo toàn mọi hành vi cũ** nếu trước đó cho phép khoảng không hợp lệ hoặc tính cả mốc kết thúc. Trong tình huống đang xét, việc sửa hành vi biên là thay đổi đã được xác nhận với nghiệp vụ, nên phải mô tả và test như **bug fix/chính sách**, không nhận là refactoring thuần túy.

Nếu nhiệm vụ chỉ là refactor không đổi hành vi, hãy giữ nguyên hợp đồng cũ khi chuyển tiếp, rồi sửa hành vi bằng thay đổi riêng có chấp thuận. Ví dụ wrapper ở đây minh họa **cách nối API**, không phải khẳng định bất kỳ chuyển đổi nào cũng tương thích.

### Bước 5 — Chuyển những hành vi thật sự thuộc nhóm dữ liệu

Bắt đầu từ **duration**, **contains**, **overlaps** vì đầu vào và kết quả dễ kiểm chứng. Xóa các phép tính trùng lặp sau khi caller đã dùng đúng hành vi mới. Chuyển từng luồng, chạy test liên quan và kiểm tra dữ liệu đi qua serialization.

Nếu còn các chính sách theo khách hàng hoặc hãng vận chuyển, để chúng ở nơi phù hợp. Một value object nhỏ và kết dính thường có ích hơn một lớp gom mọi chức năng liên quan đến lịch.

### Bước 6 — Đánh giá bằng thay đổi tương lai có thể xảy ra

Giả sử sản phẩm bổ sung quy tắc **không được đặt slot rỗng** hoặc thay cách tính thời lượng. Cần sửa bao nhiêu nơi? Người bảo trì có tìm đúng chỗ bằng tên DeliveryWindow không? Các API khác có phải tự diễn giải start/end không? Kiểm thử biên có tập trung và dễ hiểu hơn không?

Nếu sau refactor chỉ giảm số tham số nhưng thêm nhiều lớp chuyển tiếp, tăng phụ thuộc và vẫn có nhiều nơi tự kiểm tra cùng bất biến, hãy xem lại thiết kế.

## 10. Ma trận kiểm thử cho DeliveryWindow

Để giữ rõ hợp đồng nửa mở, cần kiểm tra **giá trị biên**. Có thể dùng các mốc nhỏ trong test để tránh nhiễu bởi định dạng ngày giờ.

| Tình huống | Mong đợi | Điều cần bảo vệ |
| --- | --- | --- |
| Tạo [100, 200) | Thành công | Khoảng có độ dài dương. |
| Tạo [100, 100) | Từ chối | Không cho khoảng rỗng theo ví dụ. |
| Tạo [200, 100) | Từ chối | Không cho mốc đầu lớn hơn cuối. |
| Tạo với NaN hoặc giá trị không nguyên | Từ chối | Không nhận giá trị không hợp lệ. |
| contains(100) trong [100, 200) | true | Có tính mốc đầu. |
| contains(199) trong [100, 200) | true | Mốc ngay trước cuối vẫn nằm trong khoảng. |
| contains(200) trong [100, 200) | false | Không tính mốc cuối. |
| overlaps([100,200), [200,300)) | false | Hai khoảng chạm biên không giao nhau. |
| overlaps([100,200), [199,300)) | true | Có phần giao độ dài dương. |
| overlaps([100,300), [150,200)) | true | Khoảng chứa và bị chứa có giao nhau. |

Ví dụ test theo phong cách Jest/Vitest:

~~~typescript
describe("DeliveryWindow", () => {
  it("uses half-open boundaries", () => {
    const window = DeliveryWindow.create(100, 200);

    expect(window.contains(100)).toBe(true);
    expect(window.contains(199)).toBe(true);
    expect(window.contains(200)).toBe(false);
    expect(window.durationMs()).toBe(100);
  });

  it("treats adjacent windows as non-overlapping", () => {
    const first = DeliveryWindow.create(100, 200);
    const next = DeliveryWindow.create(200, 300);

    expect(first.overlaps(next)).toBe(false);
    expect(next.overlaps(first)).toBe(false);
  });

  it("rejects invalid bounds", () => {
    expect(() => DeliveryWindow.create(100, 100)).toThrow();
    expect(() => DeliveryWindow.create(200, 100)).toThrow();
    expect(() => DeliveryWindow.create(NaN, 200)).toThrow();
  });
});
~~~

Đây là ví dụ tập trung vào phép tính và bất biến; môi trường kiểm thử giả định có **describe**, **it**, **expect**. Trong ứng dụng thật, còn cần test **parse từ request/JSON**, hợp đồng persistence, xử lý múi giờ hiển thị và tính đồng thời của việc giữ slot nếu đó là yêu cầu hệ thống.

### 10.1. Test nguyên tắc, không chỉ test từng phương thức

Một số **thuộc tính** có thể giúp phát hiện lỗi:

- **Tính đối xứng:** A.overlaps(B) phải bằng B.overlaps(A).
- **Tự giao:** khoảng hợp lệ có độ dài dương phải giao với chính nó.
- **Khoảng kề:** A kết thúc đúng lúc B bắt đầu thì không giao theo mô hình nửa mở.
- **Thời lượng:** durationMs phải dương và bằng endsAtMs - startsAtMs.

Property-based test có thể sinh nhiều khoảng hợp lệ để xác minh, nhưng luôn cần đặc tả đúng: nếu sản phẩm chọn quy tắc biên khác, thuộc tính “khoảng kề không giao” sẽ không còn áp dụng.

## 11. Đánh giá việc chuyển hành vi bằng bằng chứng và chỉ số

| Thước đo hoặc dấu vết | Trước refactor có thể thấy gì? | Sau refactor mong đợi gì? | Giới hạn |
| --- | --- | --- | --- |
| **Số chữ ký lặp một nhóm tham số** | start/end xuất hiện khắp các hàm. | Những nơi cần một khoảng dùng DeliveryWindow. | DTO ở ranh giới vẫn có thể mang trường thô hợp lệ. |
| **Số nơi triển khai cùng bất biến** | Mỗi module tự kiểm tra start < end. | Bất biến tập trung tại factory hoặc lớp sở hữu. | Một số nơi có thể có ràng buộc bổ sung theo ngữ cảnh. |
| **Số nơi tự viết phép so sánh biên** | UI, scheduler và report dùng <= hoặc < khác nhau. | Cùng dùng contains/overlaps theo hợp đồng thống nhất. | Chỉ có ích nếu các nơi thật sự cùng chính sách. |
| **Khả năng test độc lập** | Phải dựng cả request/service để thử phép so sánh thời gian. | Test DeliveryWindow không cần HTTP/DB. | Test tích hợp vẫn cần để bảo vệ toàn luồng. |
| **Số điểm sửa khi thay quy tắc** | Một thay đổi biên tác động nhiều file độc lập. | Phần thay đổi chung có chủ sở hữu rõ. | Thay đổi API hoặc hiển thị vẫn có thể phải sửa nhiều tầng. |
| **Độ kết dính và hướng phụ thuộc** | Mã thời gian nằm xen trong handler UI, DB, domain service. | Logic nội tại tập trung, adapter chỉ ánh xạ/định dạng. | Đừng chuyển mọi thao tác I/O vào value object. |

Số dòng giảm hoặc số class tăng không phải bằng chứng đủ tốt. Mục tiêu là **nhóm dữ liệu có ý nghĩa được bảo vệ ở một nơi**, các caller hiểu đúng hợp đồng và việc thay đổi có thể thực hiện an toàn.

## 12. Những sai lầm thường gặp khi xử lý Data Clumps

### 12.1. Chỉ gom dữ liệu thành một object nhưng vẫn để quy tắc rải rác

Một object **WindowArgs** có hai trường, trong khi mỗi module vẫn tự tính contains và overlaps, chỉ đổi hình thức truyền tham số. **Cách xử lý:** kiểm tra có hành vi hoặc bất biến nào thuộc đúng khái niệm Window cần được đưa về chủ sở hữu.

### 12.2. Di chuyển tất cả hành vi “có liên quan” vào một class

Một **DeliveryWindow** vừa tính giao nhau, vừa query database, gửi email, định dạng lịch và quyết định quyền khách hàng sẽ thành **Large Class** và có thể mắc Feature Envy theo hướng khác. **Cách xử lý:** chỉ chuyển các hành vi thuộc bản chất của giá trị; giữ I/O và chính sách có chủ sở hữu riêng.

### 12.3. Gộp nhầm hai khái niệm giống trường

**Start/end của khuyến mãi** có thể dùng ngày lịch địa phương và mốc cuối tính bao gồm, còn **start/end của khung giờ giao** dùng instant và khoảng nửa mở. Gộp cả hai vào một kiểu Window với cùng phương thức có thể sai nghiệp vụ. **Cách xử lý:** xác nhận đơn vị, quy ước biên và vòng đời thay đổi; có thể cần hai loại miền hoặc những policy khác nhau.

### 12.4. Tạo value object nhưng cho phép caller bỏ qua validation

TypeScript **Readonly** hoặc **private** không tự xác thực JSON. Nếu parser ép kiểu dữ liệu thô thành DeliveryWindow hoặc tạo object giả, bất biến không được bảo vệ. **Cách xử lý:** dùng factory/parser runtime, hạn chế đường tạo trực tiếp và kiểm tra đường dữ liệu vào trong test.

### 12.5. Chuyển hành vi và đồng thời sửa quy tắc âm thầm

Đổi **<=** sang **<** có thể là sửa bug, nhưng vẫn làm khác kết quả ở biên. **Cách xử lý:** tách mô tả **refactoring cấu trúc** với **thay đổi hành vi có chủ đích**, bổ sung test và bằng chứng đặc tả.

### 12.6. Thay đổi serialization mà không kiểm tra tương thích

Object mới có thể cần converter để ghi/đọc dữ liệu hoặc trả DTO. Nếu thay đổi schema JSON không có kế hoạch, các client cũ có thể lỗi. **Cách xử lý:** giữ ranh giới chuyển đổi rõ ràng, test hợp đồng và xác định lộ trình migration.

### 12.7. Quá nhiều kiểu nhỏ khiến người đọc khó theo dõi

Một object nhỏ không có bất biến, hành vi hoặc lợi ích diễn đạt có thể chỉ làm tăng số file. **Cách xử lý:** đánh giá tác hại thực tế và lợi ích từ tên gọi, kiểm thử, trách nhiệm, rồi chọn mức trừu tượng phù hợp.

## 13. Bài tập tự đánh giá

### Tình huống A — Tìm hành vi nên chuyển

Nhiều hàm nhận **latitude** và **longitude**; một helper đọc hai giá trị để kiểm tra chúng nằm trong miền hợp lệ, một adapter chuyển chúng thành chuỗi hiển thị trên bản đồ, một service gọi API tìm đường.

**Câu hỏi:** Hành vi nào có thể thuộc **GeoCoordinate**, hành vi nào nên ở ngoài?

**Hướng phân tích:** Xác thực miền tọa độ và những phép tính chỉ phụ thuộc tọa độ là ứng viên ở GeoCoordinate. Định dạng cho một bản đồ cụ thể hoặc gọi API tìm đường phụ thuộc tích hợp/hiển thị, nên đặt ở adapter/service tương ứng. Cần làm rõ hệ tọa độ và đơn vị trước khi định nghĩa phép tính khoảng cách.

### Tình huống B — Cùng trường nhưng khác hợp đồng

Hệ thống có **PromotionPeriod** cho ngày bắt đầu và kết thúc tính theo lịch địa phương, có bao gồm ngày cuối. **DeliveryWindow** dùng instant và không bao gồm mốc cuối.

**Câu hỏi:** Có nên gộp hai loại thành một **TimeRange** để tránh code lặp?

**Hướng phân tích:** Chưa đủ cơ sở. Hai quy tắc biên và ý nghĩa thời gian khác nhau. Nếu trích xuất được một cơ chế toán học chung, cần đặt hợp đồng rõ; vẫn có thể giữ hai khái niệm miền riêng để tránh làm người dùng hiểu sai.

### Tình huống C — Đã chữa Data Clumps chưa?

Nhóm tạo **AddressData** chứa street, city, postalCode, country. Sau đó năm module vẫn kiểm tra postalCode bằng năm regex khác nhau cho cùng quốc gia.

**Hướng phân tích:** Chưa giải quyết việc phân tán bất biến nếu thật sự cùng một quy tắc. Cần xác nhận chính sách mã bưu chính, phạm vi quốc gia và điểm nhập dữ liệu; đặt parser/validator hoặc value object phù hợp, tránh gộp những đặc thù của các quốc gia khác nhau thành một regex giả định.

### Tình huống D — Move Method có hợp lý?

Hàm **renderDeliveryWindowLabel** nhận DeliveryWindow và một locale, sử dụng thư viện định dạng ngày giờ. Reviewer yêu cầu chuyển nó vào DeliveryWindow vì truy cập cả start/end.

**Hướng phân tích:** Chưa chắc. Hàm thuộc trách nhiệm hiển thị/địa phương hóa, nên một formatter hoặc presenter có thể là nơi hợp lý. Nếu chuyển vào DeliveryWindow, mô hình nghiệp vụ có thể phụ thuộc vào thư viện UI hoặc locale. Số lần đọc trường không tự quyết định quyền sở hữu.

### Tình huống E — Cụm dữ liệu có liên quan tới Shotgun Surgery

Mỗi lần đổi quy ước khung giờ, nhóm sửa ba phép kiểm tra ở API, scheduler và báo cáo. Đã có một lần endpoint cho phép đặt lịch mà scheduler từ chối ở đúng mốc cuối.

**Hướng phân tích:** Có bằng chứng cho thấy cùng một quy tắc đang bị nhân bản và gây lệch hành vi. Hãy xác nhận hợp đồng biên, viết test tại điểm cuối, đưa phép kiểm tra chung về chủ sở hữu, rồi để các tầng khác dùng cùng quyết định hoặc kết quả. Đồng thời giữ trách nhiệm tích hợp của từng tầng.

## 14. Mẫu quyết định ngắn cho code review

Một đề xuất refactoring nên nêu rõ **vì sao** cần chuyển hành vi và **chuyển đến đâu**:

> **Dấu hiệu:** startsAtMs và endsAtMs thường được truyền cùng nhau trong các thao tác đặt lịch.  
> **Vấn đề được xác nhận:** ba nơi cùng tự so sánh thời gian, có nơi tính mốc cuối là hợp lệ, có nơi không; từng gây lỗi nhận slot chạm biên.  
> **Chủ sở hữu đề xuất:** DeliveryWindow bảo vệ khoảng nửa mở và cung cấp contains/overlaps/duration.  
> **Phạm vi giữ lại:** scheduler vẫn sở hữu đặt lịch, tính đồng thời và repository; presenter vẫn định dạng giờ theo locale.  
> **Lưới an toàn:** test khoảng rỗng, đảo mốc, biên bắt đầu/kết thúc, khoảng kề và test contract cho API.  
> **Kết quả mong đợi:** một nơi diễn đạt quy ước khoảng thời gian, caller không phải tự triển khai lại phép so sánh.

Nếu bằng chứng cho thấy các luồng thực sự có chính sách khác nhau, ghi nhận quyết định **giữ hai khái niệm riêng** thay vì ép dùng chung để giảm số dòng.

## Kết luận

Data Clumps cho thấy một nhóm dữ liệu có thể đang thiếu **tên gọi, bất biến hoặc chủ sở hữu hành vi rõ ràng**. Khi các giá trị luôn đi cùng nhau và các phép kiểm tra nội tại bị sao chép, hãy cân nhắc đưa chúng vào một value object hoặc module có trách nhiệm rõ, rồi chuyển những hành vi như **xác thực khoảng**, **tính thời lượng** và **kiểm tra giao nhau** về đúng nơi. Nhưng không chuyển theo thói quen mọi logic đọc dữ liệu vào cùng một class: chính sách theo ngữ cảnh, I/O, giao dịch và trình bày có thể có chủ sở hữu khác. Quyết định refactor cần dựa trên ngữ cảnh, test, lịch sử sửa đổi và lợi ích bảo trì có thể kiểm chứng; mục tiêu là thiết kế dễ thay đổi và an toàn hơn, không chỉ giảm số tham số xuất hiện trên màn hình.
