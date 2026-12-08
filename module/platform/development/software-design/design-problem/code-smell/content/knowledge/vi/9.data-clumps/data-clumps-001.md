# Nhận diện cụm dữ liệu (Data Clumps) thường xuất hiện cùng nhau

## Mục tiêu học tập

Trong chương **Cụm dữ liệu**, ta nghiên cứu **Data Clumps**: những nhóm giá trị hoặc trường dữ liệu thường xuất hiện cùng nhau tại nhiều vị trí của chương trình, nhưng chưa được mô hình hóa thành một khái niệm rõ ràng. Khi thay đổi một thuộc tính của nhóm, lập trình viên có thể phải chỉnh nhiều chữ ký hàm, constructor, lớp hoặc payload và dễ bỏ sót một vị trí.

Data Clumps nằm trong quá trình nhận diện **code smell** cùng với **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**. Smell là một **dấu hiệu để điều tra**, không phải kết luận rằng mã chắc chắn sai. Mục tiêu là dùng ngữ cảnh, test và bằng chứng bảo trì để xác định khi nào những giá trị lặp lại thật sự thuộc về một khái niệm, rồi mới cân nhắc refactoring.

Sau bài học, bạn có thể:

- Nhận diện các cụm dữ liệu lặp lại trong **tham số hàm**, **trường của lớp**, **biến cục bộ**, **constructor** và **hợp đồng trao đổi dữ liệu**.
- Phân biệt **xuất hiện cạnh nhau về cú pháp** với **gắn kết về ý nghĩa và bất biến nghiệp vụ**.
- Lập bản đồ những nơi một nhóm giá trị được truyền và sử dụng; tìm tác động của việc thêm, bỏ hoặc đổi tên một trường.
- Nhận ra khi **Data Clumps** đi kèm Long Parameter List, Duplicate Code, Large Class hoặc Shotgun Surgery.
- Chọn cách xử lý có điều kiện: `Introduce Parameter Object`, `Extract Class`, value object, projection hẹp hoặc **giữ nguyên**; kiểm chứng kết quả bằng test.

## 1. Data Clumps là gì?

Giả sử nhiều hàm cùng nhận:

```ts
streetLine: string,
wardCode: string,
districtCode: string,
provinceCode: string
```

Và cùng một nhóm trường lại xuất hiện trong đối tượng tạo nhãn giao hàng hoặc bản ghi giao nhận. Những giá trị này có thể cùng biểu diễn **địa chỉ điểm giao**. Nếu mỗi nơi tự truyền bốn giá trị rời rạc, mã phải duy trì lặp đi lặp lại một cấu trúc dữ liệu chưa có tên.

Đó là một **ứng viên Data Clumps**: nhóm trường thường đi cùng nhau ở nhiều ngữ cảnh và có khả năng đại diện cho một khái niệm cần được mô hình hóa.

Từ “thường” cần được hiểu theo **bằng chứng trong codebase và nghiệp vụ**, không có một ngưỡng số lượng phổ quát. Ba hoặc bốn tham số lặp ở vài nơi là tín hiệu dễ thấy, nhưng chỉ hai giá trị như `amount` và `currency` cũng có thể tạo nên một khái niệm quan trọng nếu chúng có bất biến chung. Ngược lại, nhiều trường đứng cạnh nhau chưa chắc nên được gộp.

### Ba lớp bằng chứng

| Lớp bằng chứng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cú pháp** | Nhóm giá trị nào lặp lại trong nhiều chữ ký, field hoặc payload? | `streetLine`, `wardCode`, `districtCode`, `provinceCode` trong ba hàm |
| **Ngữ nghĩa** | Các giá trị có diễn đạt cùng một khái niệm hay quy tắc không? | Bốn trường mô tả một địa chỉ giao hàng |
| **Hành vi thay đổi** | Khi một yêu cầu nghiệp vụ đổi, những chỗ nào phải sửa cùng nhau? | Thêm mã khu vực mới buộc cập nhật nhiều lời gọi và serializer |

**Sự trùng lặp cú pháp tạo giả thuyết. Sự gắn kết ngữ nghĩa và bằng chứng thay đổi giúp quyết định có nên tạo abstraction.**

Một câu hỏi hữu ích: *“Nếu bỏ một trong các trường của nhóm này, những trường còn lại có còn diễn tả đầy đủ ý nghĩa mà các hàm đang cần không?”* Nếu câu trả lời thường là “không”, nhóm có thể chứa một khái niệm chưa được đặt tên. Nhưng đây vẫn chỉ là phép thử tư duy: có những tập dữ liệu gồm trường tùy chọn, hoặc các quy tắc nghiệp vụ khác nhau cần giữ riêng.

## 2. Data Clumps xuất hiện ở đâu?

Data Clumps không giới hạn ở chữ ký hàm dài.

| Vị trí | Dấu hiệu quan sát | Điều nên kiểm tra |
| --- | --- | --- |
| **Tham số hàm** | Một bộ `startAt`, `endAt`, `zoneId` truyền qua nhiều phương thức | Có cùng khái niệm “khoảng thời gian theo múi giờ” không? |
| **Constructor** | Nhiều lớp đều phải nhận `amount` và `currency` | Có cùng bất biến tiền tệ, đơn vị và làm tròn không? |
| **Trường lớp** | Nhiều lớp sao chép các field địa chỉ với cùng tên và ý nghĩa | Có lẽ đang thiếu `DeliveryAddress` hoặc kiểu dữ liệu chung |
| **Biến cục bộ** | Nhiều khối lần lượt tính `minPrice`, `maxPrice`, `currency` rồi truyền đi | Các biến này có cùng vòng đời và quy tắc hợp lệ không? |
| **DTO, event, API payload** | Một nhóm khóa JSON lặp giữa các message | Đó là khái niệm miền nghiệp vụ chung hay bản chụp có phiên bản riêng? |
| **Cấu hình** | Mỗi client lặp `host`, `port`, `timeoutMs` | Có cùng một cấu hình kết nối hay khác chính sách theo client? |

**Dễ quan sát nhất** là các nhóm trường cùng thứ tự trong nhiều danh sách tham số. **Dễ bỏ sót nhất** là những nhóm có cách đặt tên khác nhau nhưng cùng ý nghĩa, ví dụ `startTimestamp` ở service và `fromUtc` ở DTO. Không được gộp chỉ dựa vào tên gần giống; cần xác minh đơn vị, múi giờ và hợp đồng.

## 3. Ví dụ xuyên suốt: nhóm dữ liệu địa chỉ giao hàng

Xét ba hàm TypeScript minh họa:

```ts
function formatDestination(
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
): string {
  return [streetLine, wardCode, districtCode, provinceCode].join(", ");
}

function buildShippingLabel(
  orderId: string,
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
) {
  return {
    orderId,
    destination: formatDestination(
      streetLine, wardCode, districtCode, provinceCode
    )
  };
}

function createDeliveryDraft(
  orderId: string,
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
) {
  return { orderId, streetLine, wardCode, districtCode, provinceCode };
}
```

Các hàm được cố ý viết đơn giản. Giá trị `wardCode`, `districtCode` và `provinceCode` là **mã**, không phải tên hiển thị theo chuẩn bưu chính. `formatDestination` chỉ ghép chuỗi để minh họa việc truyền dữ liệu; không được coi là cách định dạng địa chỉ gửi hàng thực tế. Không có I/O trong ví dụ này.

### 3.1. Quan sát được gì?

Có **bốn trường lặp** trong cả ba chữ ký. Hai hàm `buildShippingLabel` và `createDeliveryDraft` còn chứa `orderId`, nhưng `orderId` không phải một phần của địa chỉ; nó xác định đơn hàng dùng địa chỉ ấy.

| Hàm | `streetLine` | `wardCode` | `districtCode` | `provinceCode` | `orderId` |
| --- | :---: | :---: | :---: | :---: | :---: |
| `formatDestination` | ✓ | ✓ | ✓ | ✓ | – |
| `buildShippingLabel` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `createDeliveryDraft` | ✓ | ✓ | ✓ | ✓ | ✓ |

Đây là **ma trận đồng xuất hiện**. Nó cho thấy một nhóm lặp lại đủ rõ để đặt câu hỏi: “Có phải chúng ta đang chuyền đi một `DeliveryAddress` nhưng chưa gọi nó bằng tên ấy?”

### 3.2. Quan sát này *chưa* chứng minh điều gì?

Chưa thể khẳng định:

- Các mã khu vực ở mọi hàm đều thuộc **cùng phiên bản danh mục địa giới**.
- Địa chỉ giao hàng và địa chỉ thanh toán có **cùng quy tắc validation**.
- Mọi consumer đều cần **toàn bộ** bốn trường.
- Việc thêm value object sẽ tự động kiểm tra quan hệ hợp lệ giữa phường, quận/huyện và tỉnh/thành.
- Thay đổi cấu trúc mã là đủ để giữ nguyên serializer hoặc API công khai.

Đó là những **điều cần xác minh** nếu việc refactoring chạm đến chúng.

### 3.3. Sơ đồ nhóm dữ liệu

```mermaid
flowchart LR
    A["formatDestination"] --> D["streetLine + wardCode + districtCode + provinceCode"]
    B["buildShippingLabel"] --> D
    C["createDeliveryDraft"] --> D
    D --> V["Ứng viên: DeliveryAddress"]
    B --> O["orderId riêng"]
    C --> O
```

Nhóm bốn trường là **ứng viên tạo đối tượng**, còn `orderId` vẫn là dữ liệu riêng của các tác vụ.

## 4. Làm sao biết các giá trị thực sự thuộc về nhau?

Chỉ đếm số lần xuất hiện là chưa đủ. Hãy dùng năm câu hỏi:

1. **Cùng khái niệm?** Có thể đặt một danh từ hoặc cụm danh từ rõ nghĩa cho nhóm không, chẳng hạn “Địa chỉ giao”, “Khoảng hiệu lực”, “Số tiền và loại tiền”?
2. **Cùng bất biến?** Nhóm có quy tắc cần giữ cùng lúc không, như `startAt <= endAt`, `amount` phải đi với đơn vị `currency`, hoặc mã khu vực phải nhất quán?
3. **Cùng vòng đời?** Những giá trị đó được tạo, xác nhận, sửa đổi và lưu ở cùng thời điểm hay không?
4. **Cùng người tiêu thụ?** Những hàm cần nhóm này thực sự dùng phần lớn các trường, hay chỉ sử dụng một trường nhỏ?
5. **Cùng lý do thay đổi?** Khi chính sách về khái niệm đó thay đổi, các trường có thường được cập nhật cùng nhau không?

Ví dụ:

| Cụm ứng viên | Nhận định sơ bộ | Cần kiểm chứng |
| --- | --- | --- |
| `amountVnd`, `currencyCode` | Có thể là giá trị tiền tệ | Nếu `amountVnd` luôn cố định VND, liệu thêm `currencyCode` có dư thừa hoặc mâu thuẫn? |
| `startAt`, `endAt`, `timeZoneId` | Có thể là khung thời gian | Bắt đầu/kết thúc là instant hay giờ địa phương? Quy tắc DST thế nào? |
| `latitude`, `longitude` | Có thể là tọa độ | Hệ tọa độ, độ chính xác, giới hạn và cách xử lý null là gì? |
| `email`, `phone`, `studentId` | Có thể chỉ cùng xuất hiện ở màn hình hồ sơ | Các trường có vòng đời và quy tắc riêng; chưa chắc tạo một value object chung |
| `shippingStreet`, `shippingDistrict` | Có thể là địa chỉ giao hàng | Khác gì với địa chỉ xuất hóa đơn và quy tắc nghiệp vụ của từng loại? |

Một **Data Clump có ý nghĩa** thường tồn tại vì chương trình đang biểu diễn lặp lại một khái niệm chưa được mô hình hóa. Nếu nhóm chỉ cùng xuất hiện vì một API trả nhiều cột hoặc một report tổng hợp, việc gộp lại có thể làm mô hình sai.

## 5. Phân biệt Data Clumps với các code smell gần gũi

| Code smell | Trọng tâm | Quan hệ với Data Clumps |
| --- | --- | --- |
| **Long Parameter List** | Hàm nhận quá nhiều tham số, lời gọi khó hiểu | Data Clumps là **nhóm tham số liên quan được lặp nhiều nơi**; một hàm có thể dài dù các tham số không tạo thành cụm |
| **Duplicate Code** | Nhiều nơi lặp lại logic hoặc cấu trúc mã | Data Clumps có thể tồn tại **ngay cả khi thuật toán ở các nơi hoàn toàn khác nhau** |
| **Large Class** | Lớp chứa nhiều trách nhiệm, state và method | Các nhóm field lặp ở nhiều lớp có thể cho thấy thiếu một value object; không tự chứng minh toàn bộ lớp quá lớn |
| **Feature Envy** | Một method hiểu hoặc thao tác quá nhiều dữ liệu của đối tượng khác | Trích nhóm dữ liệu có thể làm rõ quyền sở hữu; nhưng chuyển method phải dựa vào bất biến, không dựa vào số lần truy cập |
| **Shotgun Surgery** | Một thay đổi nhỏ phải sửa rải rác nhiều chỗ | Data Clumps có thể là nguyên nhân: thêm một field vào khái niệm chưa có tên làm nhiều chữ ký và call site thay đổi |

Ví dụ, một hàm nhận 12 tham số gồm `logger`, `timeout`, `filePath` và các tùy chọn vận hành khác có thể mắc **Long Parameter List** mà không có một nhóm nghiệp vụ nào đủ gắn kết để tạo value object. Ngược lại, các cặp `amount`–`currency` lặp ở nhiều API có thể là Data Clumps dù mỗi hàm chỉ nhận hai tham số.

**Không ánh xạ máy móc một dấu hiệu vào một kỹ thuật refactoring duy nhất.**

## 6. Refactoring minh họa: Introduce Parameter Object

Sau khi xác nhận bốn trường đại diện cùng một **địa chỉ giao**, có thể tạo kiểu dữ liệu có tên:

```ts
type DeliveryAddress = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;

function formatDestination(address: DeliveryAddress): string {
  return [
    address.streetLine,
    address.wardCode,
    address.districtCode,
    address.provinceCode
  ].join(", ");
}

function buildShippingLabel(orderId: string, address: DeliveryAddress) {
  return {
    orderId,
    destination: formatDestination(address)
  };
}

function createDeliveryDraft(orderId: string, address: DeliveryAddress) {
  return {
    orderId,
    streetLine: address.streetLine,
    wardCode: address.wardCode,
    districtCode: address.districtCode,
    provinceCode: address.provinceCode
  };
}
```

Đây là **một bản refactoring minh họa** giữ nguyên cách ghép chuỗi và cấu trúc object trả về trong ví dụ. Các hàm bên nhận có thể nêu rõ `DeliveryAddress` trong chữ ký; người gọi không phải ghi nhớ thứ tự bốn tham số.

Một call site trở nên dễ đọc hơn:

```ts
const deliveryAddress: DeliveryAddress = {
  streetLine: "12 Nguyen Trai",
  wardCode: "W01",
  districtCode: "D01",
  provinceCode: "P01"
};

const label = buildShippingLabel("ORDER-42", deliveryAddress);
const draft = createDeliveryDraft("ORDER-42", deliveryAddress);
```

Các mã địa giới trên chỉ là **giá trị minh họa**, không khẳng định địa chỉ đó hợp lệ hoặc thuộc một đơn vị hành chính có thật.

### Những gì được cải thiện

- **Tên khái niệm:** cả nhóm có tên `DeliveryAddress`.
- **Giảm sai thứ tự:** dễ phát hiện lời gọi đang thiếu hoặc đặt sai field khi tạo object.
- **Giảm thay đổi rải rác:** khi hợp đồng địa chỉ đổi, ta có một kiểu được đặt tên để cập nhật và kiểm tra nơi sử dụng.
- **Tăng khả năng tái sử dụng hợp lệ:** các hàm cùng cần địa chỉ có thể nhận chung một giá trị đã được xây dựng đúng cách.

### Những gì *chưa* được bảo đảm

- `Readonly` của TypeScript chủ yếu kiểm tra kiểu **lúc biên dịch**; nó không tự đóng băng object khi chạy, cũng không bảo vệ bất biến nghiệp vụ.
- Các mã địa giới chưa được xác thực bằng danh mục hành chính, và không có kiểm tra cặp `wardCode`–`districtCode`–`provinceCode`.
- Không chắc tất cả hàm và module đều nên phụ thuộc vào **toàn bộ** `DeliveryAddress`.
- Nếu API hoặc message cũ truyền trường rời rạc, cần giữ hợp đồng trao đổi dữ liệu và ánh xạ ở ranh giới thích hợp.

**Tạo type chung là thay đổi mô hình code; thêm validation hay đổi biểu diễn dữ liệu có thể là thay đổi hành vi riêng, cần kiểm chứng rõ.**

## 7. Khi nào nên tạo value object có bất biến?

Nếu những nơi tạo và dùng địa chỉ thường phải lặp cùng kiểm tra, chẳng hạn các trường bắt buộc không được rỗng hoặc cặp mã khu vực phải có quan hệ hợp lệ, một **value object** có thể bảo vệ quy tắc tại thời điểm tạo.

Ví dụ riêng cho điều kiện **không rỗng**:

```ts
type DeliveryAddressData = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;

function createDeliveryAddress(data: DeliveryAddressData): DeliveryAddressData {
  const values = [
    data.streetLine,
    data.wardCode,
    data.districtCode,
    data.provinceCode
  ];
  if (values.some(value => value.trim().length === 0)) {
    throw new Error("INVALID_DELIVERY_ADDRESS");
  }

  return Object.freeze({
    streetLine: data.streetLine.trim(),
    wardCode: data.wardCode.trim(),
    districtCode: data.districtCode.trim(),
    provinceCode: data.provinceCode.trim()
  });
}
```

Hàm tạo bên trên có **validation và chuẩn hóa**; nếu mã ban đầu chấp nhận chuỗi chỉ có khoảng trắng thì đây không còn là refactoring thuần túy. Chỉ bổ sung sau khi quy tắc được xác nhận và có test tương ứng. Vì các field ở ví dụ là chuỗi nguyên thủy, `Object.freeze` đóng băng được các thuộc tính trực tiếp; với object lồng nhau, `freeze` nông không bảo vệ toàn bộ cây dữ liệu.

Một vấn đề khác: xác minh **tính hợp lệ giữa các mã địa giới** có thể phụ thuộc bảng tra cứu theo thời điểm hoặc hệ thống bên ngoài. Không nên tùy tiện nhét truy vấn mạng vào constructor của một đối tượng vốn dùng cho tính toán thuần túy. Có thể tách việc xác minh theo danh mục ở tầng dịch vụ hoặc một thành phần chuyên trách, rồi chỉ tạo giá trị đã được xác nhận.

### Data Clumps không bắt buộc phải trở thành class

`Introduce Parameter Object` có thể dùng `type`, interface hoặc record trước. Chỉ tạo class/value object có hành vi khi thật sự cần **bất biến, quy tắc và phương thức gắn với dữ liệu**. Một lớp chỉ có constructor và getter cho mọi field có thể tăng số file mà không cải thiện thiết kế.

## 8. Chọn đúng ranh giới: không gộp quá nhiều

Một nguy cơ của refactoring Data Clumps là phát triển **God Parameter Object**: gom tất cả những gì đứng gần nhau vào một object rất lớn.

Ví dụ:

```ts
type ShipmentEverything = {
  orderId: string;
  customerId: string;
  recipientPhone: string;
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
  weightGrams: number;
  prepaid: boolean;
  requestId: string;
};
```

Object này có thể phù hợp như **command đầu vào cho một use case** nếu use case thật sự cần mọi trường. Nhưng nó thường **không phù hợp để truyền vào mọi hàm** chỉ cần địa chỉ, phí vận chuyển hoặc mã tracking.

Nên phân biệt:

- `DeliveryAddress`: nhóm dữ liệu điểm giao và bất biến liên quan.
- `ParcelSpec`: kích thước, trọng lượng, loại hàng nếu cùng tạo thành thông số kiện.
- `RecipientContact`: thông tin liên hệ, có vòng đời và yêu cầu bảo vệ riêng.
- `CreateShipmentCommand`: lệnh điều phối có thể bao gồm các nhóm trên và mã đơn; không nhất thiết dùng trực tiếp trong các phép tính cấp thấp.

Đây là **gợi ý phân tách theo khái niệm**, không phải yêu cầu luôn tạo bốn kiểu. Hãy cân nhắc từng nhóm dựa trên người sử dụng, sự thay đổi và chi phí phụ thuộc.

### Ví dụ hai nhóm trông giống nhau nhưng khác ngữ nghĩa

```ts
type BillingAddress = Readonly<{
  streetLine: string;
  districtCode: string;
  provinceCode: string;
}>;

type DeliveryAddress = Readonly<{
  streetLine: string;
  districtCode: string;
  provinceCode: string;
}>;
```

Hai kiểu có cấu trúc giống nhau nhưng **địa chỉ xuất hóa đơn** và **địa chỉ giao hàng** có thể có vòng đời, quyền sửa và quy tắc bắt buộc khác nhau. Trong TypeScript, chúng có thể tương thích cấu trúc về mặt kiểu; điều đó không chứng minh chúng cùng khái niệm nghiệp vụ. Có thể dùng cấu phần chung nhỏ hơn nếu xác nhận các bất biến thật sự giống nhau, nhưng không nên gộp toàn bộ chỉ để loại bỏ vài dòng khai báo.

## 9. “Truyền nguyên đối tượng” hay “truyền nhóm trường được chọn”?

Không phải hàm nào cần `districtCode` cũng cần cả `DeliveryAddress`.

Giả sử bộ tính phụ phí vùng chỉ quan tâm `districtCode` và `provinceCode`. Cho nó một object địa chỉ đầy đủ có thể làm rộng phụ thuộc và khiến nó biết cả địa chỉ đường phố không liên quan.

| Nhu cầu của bên nhận | Lựa chọn có thể phù hợp |
| --- | --- |
| Cần toàn bộ địa chỉ và bất biến của nó | Truyền `DeliveryAddress` |
| Chỉ cần cặp mã vùng có quy tắc chung | Tạo `DeliveryRegion` hoặc truyền đúng cặp giá trị nếu đơn giản |
| Cần hành vi của một đối tượng sở hữu quy tắc | Gọi operation rõ nghĩa trên đối tượng/domain service |
| Chỉ cần một snapshot qua API, queue hoặc module | Tạo DTO/projection với đúng các trường cần dùng |
| Chỉ nhận hai giá trị độc lập, rõ ràng | Có thể **giữ nguyên** hai tham số, không bắt buộc tạo object |

**Type hẹp chưa chắc là object hẹp ở runtime.** Ví dụ trong TypeScript:

```ts
type RegionView = Pick<DeliveryAddress, "districtCode" | "provinceCode">;

// Vẫn giữ nguyên object tại runtime:
const view: RegionView = deliveryAddress;

// Tạo projection thật sự nếu cần giới hạn dữ liệu truyền:
const regionOnly: RegionView = {
  districtCode: deliveryAddress.districtCode,
  provinceCode: deliveryAddress.provinceCode
};
```

Biến `view` chỉ có kiểu khai báo hẹp; nếu được serialize, object gốc vẫn có thể mang theo `streetLine` và `wardCode`. Đối với hợp đồng tích hợp hoặc luồng cần giới hạn dữ liệu, nên tạo projection mới một cách tường minh.

## 10. Cách điều tra Data Clumps trong một codebase

### Bước 1 — Chọn một ứng viên từ khó khăn bảo trì cụ thể

Đừng bắt đầu bằng việc “tạo class cho mọi bộ ba tham số”. Hãy bắt đầu từ tình huống có ý nghĩa:

> “Mỗi lần thêm trường địa chỉ giao hàng, nhóm phải sửa nhiều hàm tạo nhãn, lưu nháp và hiển thị, rồi phát sinh lỗi thiếu trường.”

Đó là dấu hiệu thay đổi rải rác có thể liên quan Data Clumps và Shotgun Surgery.

### Bước 2 — Tìm các vị trí lặp

Dùng **Find References**, tìm chữ ký và call sites trong IDE; tìm tên field, getter, key JSON, DTO hoặc mapping tương ứng. Chú ý alias và tên khác nhau giữa module, nhưng không gộp chúng khi chưa xác minh nghĩa.

Lập bảng điều tra:

| Vị trí | `streetLine` | `wardCode` | `districtCode` | `provinceCode` | Vai trò |
| --- | :---: | :---: | :---: | :---: | --- |
| Hàm định dạng địa chỉ | ✓ | ✓ | ✓ | ✓ | Biểu diễn |
| Lệnh tạo nhãn | ✓ | ✓ | ✓ | ✓ | Xuất nhãn |
| Lưu bản nháp giao hàng | ✓ | ✓ | ✓ | ✓ | Persistence |
| Tính phụ phí vùng | – | – | ✓ | ✓ | Tính toán |
| Gửi thông báo giao hàng | – | – | – | – | Không dùng địa chỉ |

Nhóm bốn trường xuất hiện cùng nhau ở ba nơi. Phần tính phụ phí chỉ dùng hai mã vùng: đây là dấu hiệu nên xem **một projection hoặc khái niệm phụ** thay vì kéo cả địa chỉ vào mọi hàm.

### Bước 3 — Phân tích quan hệ và chủ sở hữu

- Các field có được tạo từ cùng nguồn dữ liệu và cần thống nhất theo một quy tắc không?
- Ai có quyền cập nhật chúng? Có tồn tại địa chỉ lịch sử không được phép sửa?
- Có chỗ sử dụng chúng theo thời điểm khác nhau, ví dụ địa chỉ lúc đặt hàng và địa chỉ hiện tại?
- Các caller ngoài repository có phụ thuộc chữ ký hoặc payload cũ không?
- Có serializer/framework tự động gắn tham số theo tên hoặc vị trí không?

Nếu câu trả lời chưa rõ, ghi **giả thuyết và điều chưa biết** trước khi sửa.

### Bước 4 — Đối chiếu lịch sử thay đổi

Một nhóm tham số thường sửa cùng nhau khi thêm yêu cầu mới có thể là bằng chứng cho một khái niệm. Nhưng chỉ số **change coupling** có thể bị nhiễu bởi đổi tên hàng loạt, format hoặc migration diện rộng. Hãy đọc vài thay đổi tiêu biểu để biết chúng cùng thay đổi **vì một quy tắc** hay chỉ tình cờ ở cùng một commit.

### Bước 5 — Quyết định giữ nguyên hay trích xuất

Một ứng viên nên được trích xuất khi có ích cho **đặt tên khái niệm, bảo vệ bất biến, giảm nhầm lẫn hoặc giảm thay đổi dây chuyền**. Nếu chỉ xuất hiện hai lần, khác ngữ nghĩa và không có rủi ro bảo trì thực tế, việc giữ các tham số riêng có thể tốt hơn.

### Bước 6 — Xác định điều kiện hoàn tất

Ví dụ: “Cả ba vị trí sử dụng một `DeliveryAddress` đã đặt tên; kết quả định dạng và dữ liệu lưu của các trường không đổi; tất cả caller được xác nhận vẫn hoạt động; không truyền streetLine cho bộ tính phụ phí chỉ cần mã vùng.”

## 11. Refactoring có thể giúp ích theo hướng nào?

| Tình trạng đã xác nhận | Kỹ thuật cân nhắc | Điều kiện quan trọng |
| --- | --- | --- |
| Nhóm tham số lặp trong nhiều phương thức | **Introduce Parameter Object** | Các trường thuộc cùng một khái niệm và hợp đồng |
| Nhóm field có bất biến và hành vi rõ ràng | **Value Object/Extract Class** | Có quy tắc hợp lệ chung và chủ sở hữu dữ liệu |
| Nhiều field của object hiện có luôn được truyền rời | **Preserve Whole Object** | Bên nhận thực sự cần cả object; không làm lộ state dư |
| Caller chỉ cần một phần dữ liệu | **Projection/DTO hẹp** | Duy trì nghĩa và phiên bản hợp đồng tại ranh giới |
| Nhiều chức năng cùng tự kiểm tra các field | **Centralize Validation**, khi thích hợp | Quy tắc giống nhau, không đổi thời điểm hoặc mã lỗi ngoài ý định |
| Cụm giống nhau nhưng khác nghiệp vụ | **Giữ riêng** hoặc dùng thành phần nhỏ chung | Không ép một abstraction cho hai lifecycle khác nhau |

Có thể cần thêm **Extract Function** để tách logic đang nhận nhóm dữ liệu, hoặc **Move Method** nếu một operation nên nằm gần state sở hữu quy tắc. Nhưng **Data Clumps không bắt buộc dẫn đến cùng một kỹ thuật** trong mọi ngữ cảnh.

## 12. Kiểm chứng trước và sau thay đổi

Một refactoring đúng nghĩa phải giữ hành vi quan sát được. Với ví dụ địa chỉ, hãy kiểm tra:

| Kịch bản | Điều phải giữ |
| --- | --- |
| Địa chỉ hợp lệ với bốn trường | `formatDestination` tạo cùng chuỗi trước/sau khi tách |
| Tạo nhãn giao hàng | `orderId` và giá trị `destination` không đổi |
| Tạo bản nháp | Tên field và giá trị lưu trữ không đổi |
| Caller truyền cùng bộ địa chỉ cho nhiều hàm | Không bị đảo mã phường, quận/huyện, tỉnh/thành |
| API đang dùng payload rời rạc | Schema bên ngoài giữ tương thích hoặc có adapter có kế hoạch chuyển đổi |
| Địa chỉ không hợp lệ | Cách xử lý lỗi giữ nguyên với refactoring thuần túy; validation mới cần test và yêu cầu riêng |
| Phân vùng địa chỉ theo phiên bản | Không lấy nhầm dữ liệu cũ làm dữ liệu hiện hành khi chuyển abstraction |
| Trường không cần thiết | Bộ phận chỉ tính vùng không nhận thêm tên đường hoặc PII |

Ví dụ kiểm tra chức năng cho bản trích xuất:

```ts
// Pseudo-test minh họa: dùng assertion của dự án khi triển khai.
const address: DeliveryAddress = {
  streetLine: "12 Nguyen Trai",
  wardCode: "W01",
  districtCode: "D01",
  provinceCode: "P01"
};

expect(formatDestination(address))
  .toBe("12 Nguyen Trai, W01, D01, P01");

expect(buildShippingLabel("ORDER-42", address))
  .toEqual({
    orderId: "ORDER-42",
    destination: "12 Nguyen Trai, W01, D01, P01"
  });

expect(createDeliveryDraft("ORDER-42", address))
  .toEqual({
    orderId: "ORDER-42",
    streetLine: "12 Nguyen Trai",
    wardCode: "W01",
    districtCode: "D01",
    provinceCode: "P01"
  });
```

Khi chuyển từ tham số rời rạc sang object, nên giữ **characterization tests** trước thay đổi để bảo vệ hành vi hiện hữu, rồi đối chiếu với **quy tắc nghiệp vụ được xác nhận**. Nếu phát hiện hành vi hiện hữu sai, cần tách sửa bug ra khỏi refactoring để review và test rõ ràng.

### Kiểm tra ranh giới tích hợp

Nếu data clump xuất hiện trong API hoặc event công khai, không nên âm thầm đổi:

```json
{
  "streetLine": "12 Nguyen Trai",
  "wardCode": "W01",
  "districtCode": "D01",
  "provinceCode": "P01"
}
```

thành payload lồng `address` trong cùng phiên bản nếu client ngoài repository còn dựa vào schema cũ. Có thể **giữ nguyên schema ngoài**, ánh xạ sang `DeliveryAddress` **bên trong**, rồi đưa thay đổi schema thành quyết định tương thích riêng nếu cần.

**Ranh giới dữ liệu là một hợp đồng.** Việc code nội bộ gọn hơn không cho phép đổi ngữ nghĩa, định dạng hoặc thứ tự hiệu ứng phụ ngoài ý định.

## 13. Những kết luận vội cần tránh

### “Cứ ba tham số đi cùng nhau là Data Clumps”

Ba tham số có thể chỉ tình cờ cùng xuất hiện một lần vì một use case. Số lượng không thay thế **sự lặp lại, ý nghĩa và lý do thay đổi**.

### “Cùng tên thì luôn cùng khái niệm”

`startAt` và `endAt` có thể biểu diễn thời hạn đăng ký hoặc khung nhận hàng. Mặc dù cùng cấu trúc, chúng có thể có quy tắc múi giờ, ngày hiệu lực và quyền sửa khác nhau. Một type quá chung như `Period` đôi khi làm mất ý nghĩa miền nghiệp vụ.

### “Có Data Clumps thì phải tạo class”

Một record có tên như `DeliveryAddress` có thể đủ. Tạo class có method và constructor chỉ hữu ích khi nhóm thật sự có bất biến hoặc hành vi cần tập trung.

### “Truyền cả entity sẽ luôn tốt hơn nhiều tham số”

Hàm tính phụ phí theo mã vùng không cần nhìn số điện thoại, địa chỉ đường phố hay thông tin thanh toán. Truyền cả entity có thể làm tăng phụ thuộc và rò rỉ dữ liệu qua serializer.

### “Gom dữ liệu là xóa được Duplicate Code”

Giá trị đi cùng nhau được gói thành object, nhưng **công thức hoặc quy tắc** vẫn có thể bị lặp ở nhiều nơi. Cần phân tích Duplicate Code riêng: hai công thức giống nhau có cùng nghĩa không?

### “Chỉ cần test đơn vị cho object mới”

Nếu thay đổi chữ ký xuyên module, còn phải kiểm tra caller, JSON mapping, ORM, serializer và các luồng bất đồng bộ bị ảnh hưởng. Unit test cho formatter không chứng minh toàn bộ tích hợp vẫn tương thích.

## 14. Quy trình tự kiểm tra khi review code

Trước một nhóm dữ liệu lặp, bạn có thể áp dụng quy trình:

1. **Chỉ ra quan sát:** những trường nào xuất hiện cùng nhau, ở ít nhất những vị trí nào?
2. **Đặt tên giả thuyết:** nhóm có thể biểu diễn khái niệm nào?
3. **Kiểm chứng bất biến và lifecycle:** giá trị nào phải nhất quán, tạo/cập nhật ở đâu, có dữ liệu lịch sử không?
4. **Tìm trường hợp không phù hợp:** vị trí nào chỉ cần một phần nhóm hoặc dùng cùng tên với nghĩa khác?
5. **Xem tác động thay đổi:** thêm một field phải sửa bao nhiêu chữ ký/caller, có rủi ro sai thứ tự hoặc thiếu field không?
6. **Chọn ranh giới:** value object, parameter object, DTO, projection hay giữ nguyên?
7. **Bảo vệ hợp đồng:** test kết quả, dữ liệu lưu, API/event và hành vi lỗi liên quan.
8. **Thay đổi nhỏ và đánh giá lại:** abstraction có giúp sửa yêu cầu tiếp theo rõ hơn mà không tạo phụ thuộc thừa không?

Mẫu ghi chú ngắn:

```text
Cụm ứng viên: streetLine, wardCode, districtCode, provinceCode
Vị trí lặp: formatDestination, buildShippingLabel, createDeliveryDraft
Khái niệm đề xuất: DeliveryAddress
Bằng chứng: cùng tập trường, cùng ý nghĩa điểm giao, thay đổi cùng nhau
Ngoại lệ: tính phụ phí vùng chỉ cần districtCode + provinceCode
Bất biến cần xác minh: mã vùng hợp lệ theo phiên bản dữ liệu
Hợp đồng cần giữ: nhãn, bản nháp, schema API
Phương án: Introduce Parameter Object nội bộ
Test: chuỗi định dạng, bản nháp, caller, contract
Điều chưa biết: ...
```

## 15. Bài tập thực hành

Một nền tảng học trực tuyến có các hàm minh họa:

```ts
function scheduleLiveClass(
  courseId: string,
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string,
  teacherId: string
) { /* ... */ }

function displayClassTime(
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string,
  locale: string
) { /* ... */ }

function notifyClassReminder(
  learnerId: string,
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string
) { /* ... */ }

function calculateSessionDuration(
  startsAtUtc: number,
  endsAtUtc: number
): number {
  return endsAtUtc - startsAtUtc;
}
```

Hãy tự phân tích:

1. Nhóm giá trị nào xuất hiện cùng nhau ở nhiều hàm? Những tham số nào **không** thuộc nhóm?
2. Vì sao `calculateSessionDuration` chỉ cần hai thời điểm có thể là một ngoại lệ hợp lý?
3. Bạn sẽ đặt tên đối tượng ứng viên là gì: `LiveSessionWindow`, `TimeWindow` hay tên khác? Giải thích theo ngữ nghĩa.
4. Bất biến nào cần xác minh? Ví dụ thời điểm kết thúc không trước bắt đầu, đơn vị timestamp và quy tắc múi giờ.
5. Nếu UI chỉ cần giờ địa phương hiển thị, có nhất thiết phải truyền một đối tượng chứa ID khóa học, giáo viên và học viên không?
6. Test nào cần có để bảo toàn kết quả và tránh lỗi giờ mùa hè (DST) khi hiển thị lịch?
7. Khi nào nên **giữ hai tham số rời** trong hàm tính thời lượng, dù các hàm khác dùng object mới?

### Gợi ý đối chiếu

- `startsAtUtc`, `endsAtUtc` và `timeZoneId` là **ứng viên Data Clumps** trong ba hàm đầu. `courseId`, `teacherId`, `learnerId` và `locale` là thông tin phục vụ các tác vụ riêng.
- Có thể cân nhắc `LiveSessionWindow` chứa ba giá trị nếu cùng ý nghĩa và quy tắc. **Timestamp UTC** biểu diễn thời điểm tức thời; `timeZoneId` phục vụ diễn giải/hiển thị theo địa phương. Phải xác minh liệu phiên học lưu “giờ địa phương theo lịch” hay một cặp instant cố định.
- `calculateSessionDuration` có thể chỉ cần hai giá trị UTC; ép nó nhận toàn bộ object đôi khi tăng phụ thuộc không cần thiết. Nếu bất biến “end sau start” phải được bảo vệ ở mọi nơi, nhận value object đã xác minh có thể lại phù hợp.
- Test nên bao gồm một buổi học bình thường, mốc ngày chuyển đổi DST tại múi giờ áp dụng, khoảng thời gian bằng 0 nếu nghiệp vụ cho phép, và dữ liệu bị đảo thứ tự.
- **Không tự thay `number` bằng `Date` hoặc đổi cách tính giờ địa phương trong một refactoring thuần túy** khi chưa chốt hợp đồng.

## 16. Ghi nhớ

**Data Clumps là tín hiệu một khái niệm dữ liệu có thể đang bị chia nhỏ và sao chép ở nhiều vị trí.** Hãy xác định nhóm trường thường cùng xuất hiện, rồi kiểm tra **ý nghĩa, bất biến, vòng đời và người sử dụng** trước khi tạo đối tượng chung.

Đặt tên đúng cho một nhóm dữ liệu có thể giảm nhầm lẫn, giúp bảo vệ quy tắc và giảm thay đổi rải rác. Nhưng một abstraction chỉ hữu ích khi nó làm rõ trách nhiệm, giữ tương thích và không ép các bên nhận biết dữ liệu ngoài phạm vi cần thiết. **Dùng test và bằng chứng thay đổi để xác nhận hiệu quả của refactoring, thay vì gộp mọi nhóm trường theo số lượng hoặc hình dạng giống nhau.**
