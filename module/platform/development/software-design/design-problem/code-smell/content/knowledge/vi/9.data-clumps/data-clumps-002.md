# Theo dõi bộ giá trị lặp lại ở trường, tham số và bên gọi

Khi đọc mã nguồn, đôi khi ta thấy bốn giá trị `street`, `city`, `postalCode` và `countryCode` xuất hiện cùng nhau ở thuộc tính của một lớp, trong tham số của vài hàm, rồi lại được truyền đi thành từng bộ ở nhiều lời gọi. Từng biến riêng lẻ có thể được đặt tên rất tốt, nhưng **việc chúng luôn phải đi cùng nhau** gợi ý một khái niệm chưa được mô hình hóa: *địa chỉ giao hàng*.

Đó là dấu hiệu **Data Clumps** (*cụm dữ liệu*). Bài học thuộc chương **Cụm dữ liệu** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, tập trung vào kỹ năng **theo dõi cùng một bộ giá trị qua ba vị trí: trường dữ liệu, chữ ký hàm và bên gọi**. Nhờ vậy, người học có thể điều tra vấn đề về trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và bằng chứng, rồi chọn refactoring phù hợp thay vì gom các biến một cách máy móc.

Data Clumps cũng có thể xuất hiện cùng *Long Parameter List*, *Large Class*, *Duplicate Code*, *Feature Envy* hoặc *Shotgun Surgery*. Tuy nhiên, sự xuất hiện đồng thời của vài trường dữ liệu **chưa đủ** chứng minh hệ thống cần một class mới. Điều quan trọng là các giá trị có **chung ý nghĩa, chung bất biến và thực sự được sử dụng cùng nhau** hay không.

## 1. Data Clumps là gì?

Data Clumps là code smell khi một **nhóm dữ liệu liên quan lặp đi lặp lại** ở nhiều nơi, nhưng nhóm đó chưa có một tên hoặc ranh giới thiết kế phù hợp. Những lần lặp có thể khác tên biến nhưng cùng một ý nghĩa nghiệp vụ.

Ba vị trí cần quan sát:

| Vị trí | Dấu hiệu | Ví dụ | Khó khăn có thể phát sinh |
| --- | --- | --- | --- |
| **Trường (fields/properties)** | Nhiều record/class cùng chứa các trường liên quan | `shippingStreet`, `shippingCity`, `shippingPostalCode`, `shippingCountryCode` | Một quy tắc về địa chỉ phải được thực thi ở nhiều mô hình. |
| **Tham số (parameters)** | Những hàm khác nhau nhận cùng một nhóm giá trị | `isAddressComplete(street, city, postalCode, countryCode)` | Chữ ký dài, dễ đảo tham số cùng kiểu và khó thêm bất biến chung. |
| **Bên gọi (call sites)** | Caller liên tục lấy ra và truyền riêng từng trường | `formatAddress(order.street, order.city, ...)` | Sửa cấu trúc dữ liệu có thể đòi cập nhật nhiều nơi; caller hiểu quá nhiều chi tiết. |

**Cách phát biểu một giả thuyết chẩn đoán tốt:**

> “Nhóm trường địa chỉ giao hàng xuất hiện ở hai mô hình, được truyền nguyên bộ tới ba hàm và lặp lại ở nhiều caller. Nếu xem chúng là một `ShippingAddress`, ta có thể làm rõ ý định và giảm số điểm phải sửa, miễn là các nơi đó thực sự dùng cùng quy tắc.”

Giả thuyết này có thể được kiểm tra. Nếu hóa ra địa chỉ thanh toán và địa chỉ giao hàng có hai chính sách khác nhau, hoặc một hàm chỉ cần mã quốc gia, việc gộp mọi trường vào cùng một loại dữ liệu có thể làm thiết kế **kém rõ hơn**.

### Không có ngưỡng đếm cố định

Không có quy tắc phổ quát “ba giá trị xuất hiện ba lần thì phải trích xuất class”. Đôi khi hai trường như `latitude` và `longitude` đã là một khái niệm tọa độ cần bảo vệ. Ở nơi khác, bốn cột cùng xuất hiện trong một DTO được sinh từ giao thức lại là cách biểu diễn hoàn toàn hợp lý.

Hãy xem **mối liên hệ ngữ nghĩa, khả năng sử dụng và chi phí thay đổi**, thay vì chỉ đếm trường hay số dòng mã.

## 2. Lần theo dấu vết: trường → tham số → caller

Giả sử một hệ thống thương mại điện tử có quy trình chuẩn bị thông tin giao hàng. Vì ví dụ cần cụ thể, ta dùng **quy tắc giả định của ứng dụng**: trường, thành phố và mã bưu chính phải là chuỗi không rỗng sau khi loại khoảng trắng đầu/cuối; mã quốc gia chỉ nhận `VN` hoặc `SG`. Đây **không phải quy tắc địa chỉ chung cho mọi quốc gia**.

### 2.1. Bước một: tìm các trường thường đi cùng nhau

Hai kiểu dữ liệu có hình dạng rất giống nhau:

```ts
type CountryCode = "VN" | "SG";

type CheckoutDraft = Readonly<{
  orderId: string;
  deliveryStreet: string;
  deliveryCity: string;
  deliveryPostalCode: string;
  deliveryCountryCode: CountryCode;
}>;

type ShipmentRow = Readonly<{
  orderId: string;
  destinationStreet: string;
  destinationCity: string;
  destinationPostalCode: string;
  destinationCountryCode: CountryCode;
}>;
```

`CheckoutDraft` và `ShipmentRow` không dùng cùng tiền tố trường, nhưng cả hai đều chứa **bốn thành phần của địa chỉ giao hàng**. Đây là dấu vết thứ nhất. Ta chưa kết luận được nên hợp nhất hai kiểu: `ShipmentRow` có thể là schema lưu trữ hoặc thông điệp tích hợp cần giữ nguyên, còn `CheckoutDraft` có thể là mô hình nội bộ.

### 2.2. Bước hai: tìm nhóm tương tự ở chữ ký hàm

```ts
function isDestinationComplete(
  street: string,
  city: string,
  postalCode: string,
  countryCode: CountryCode
): boolean {
  return street.trim().length > 0
    && city.trim().length > 0
    && postalCode.trim().length > 0
    && (countryCode === "VN" || countryCode === "SG");
}

function formatDestination(
  street: string,
  city: string,
  postalCode: string,
  countryCode: CountryCode
): string {
  return street.trim() + " | " + city.trim()
    + " | " + postalCode.trim() + " | " + countryCode;
}
```

Hai hàm có mục đích khác nhau: **kiểm tra dữ liệu** và **định dạng nhãn**. Tuy nhiên, chúng lại nhận **cùng nhóm bốn tham số**, trong đó ba tham số cùng kiểu `string` dễ truyền nhầm vị trí. Đây là dấu vết thứ hai, đồng thời có biểu hiện gần với *Long Parameter List*.

### 2.3. Bước ba: tìm việc truyền lặp lại tại caller

```ts
type ShipmentPreview = Readonly<{
  label: string | null;
  shipment: ShipmentRow | null;
}>;

function prepareShipment(draft: CheckoutDraft): ShipmentPreview {
  const complete = isDestinationComplete(
    draft.deliveryStreet,
    draft.deliveryCity,
    draft.deliveryPostalCode,
    draft.deliveryCountryCode
  );

  if (!complete) {
    return { label: null, shipment: null };
  }

  const label = formatDestination(
    draft.deliveryStreet,
    draft.deliveryCity,
    draft.deliveryPostalCode,
    draft.deliveryCountryCode
  );

  return {
    label,
    shipment: {
      orderId: draft.orderId,
      destinationStreet: draft.deliveryStreet,
      destinationCity: draft.deliveryCity,
      destinationPostalCode: draft.deliveryPostalCode,
      destinationCountryCode: draft.deliveryCountryCode,
    },
  };
}
```

Chỉ một hàm `prepareShipment` đã phải **bóc cùng bốn trường hai lần** để truyền vào hai hàm khác, rồi **chép lại bốn giá trị** khi tạo bản ghi giao hàng. Đó là dấu vết thứ ba: cụm dữ liệu không chỉ lặp ở nơi khai báo mà **di chuyển cùng nhau qua nhiều ranh giới**.

Trong hệ thống thực tế, hãy tìm thêm các caller khác bằng cách dùng công cụ tìm tham chiếu, call hierarchy hoặc đọc các điểm sử dụng do IDE hiển thị. Tránh chỉ tìm theo chuỗi `street`: tên có thể khác nhau, chẳng hạn `recipientLine1` hay `destinationStreet`. Tìm **cùng ý nghĩa** mới là phần quan trọng.

### 2.4. Bảng đối chiếu ba dấu vết

| Thành phần | Trường trong record | Tham số hàm | Bên gọi |
| --- | --- | --- | --- |
| Đường/phố | `deliveryStreet` / `destinationStreet` | `street` | `draft.deliveryStreet` |
| Thành phố | `deliveryCity` / `destinationCity` | `city` | `draft.deliveryCity` |
| Mã bưu chính | `deliveryPostalCode` / `destinationPostalCode` | `postalCode` | `draft.deliveryPostalCode` |
| Mã quốc gia | `deliveryCountryCode` / `destinationCountryCode` | `countryCode` | `draft.deliveryCountryCode` |

Khi cùng một bộ giá trị lặp lại ở cả ba cột, có cơ sở để **đặt câu hỏi về một đối tượng dữ liệu chung**. Nhưng trước khi sửa, vẫn phải xác nhận rằng chúng cùng mô tả **địa chỉ giao hàng tại cùng một thời điểm**, chứ không phải dữ liệu lịch sử và dữ liệu hiện tại có vòng đời khác nhau.

## 3. Kiểm chứng: cụm dữ liệu thật hay chỉ giống nhau bề ngoài?

Tìm ra bốn trường xuất hiện cùng nhau mới là **quan sát**. Để kết luận có Data Clumps đáng xử lý, hãy trả lời những câu hỏi sau:

1. **Cùng khái niệm không?** `street` và `city` trong nơi nhận hàng có đúng là địa chỉ giao hàng, hay thuộc địa chỉ người gửi, địa chỉ thanh toán hoặc địa điểm sự kiện?
2. **Cùng vòng đời không?** Chúng được tạo, xác thực, cập nhật và lưu trữ cùng lúc hay mỗi trường có nguồn gốc riêng?
3. **Có bất biến chung không?** Ví dụ một bộ địa chỉ không hoàn chỉnh thì không được tạo vận đơn; kiểm tra đó có đang rải rác qua nhiều nơi không?
4. **Có thường thay đổi cùng nhau không?** Khi thêm địa chỉ dòng 2 hoặc đổi quy tắc mã bưu chính, những hàm và lớp nào phải sửa theo?
5. **Có cùng được truyền qua nhiều ranh giới không?** Caller thường truyền cả nhóm hay từng consumer chỉ cần một phần nhỏ?
6. **Có bị tái sử dụng sai khi cố gộp không?** Dữ liệu giao hàng hiện tại, địa chỉ lịch sử trên hóa đơn và địa chỉ tài khoản có thể có cùng shape nhưng chính sách snapshot khác nhau.

### Phép thử “bỏ một trường” chỉ là gợi ý

Một câu hỏi hữu ích là: **“Nếu bỏ một trường, những trường còn lại vẫn tạo thành một khái niệm có nghĩa và thường đi cùng nhau không?”** Chẳng hạn `street`, `city` và `countryCode` vẫn có thể là một địa chỉ, còn `couponPercent` đi kèm chúng chỉ vì cùng xuất hiện trong form checkout chứ không thuộc địa chỉ.

Phép thử này không phải định lý. Có những khái niệm bắt buộc đủ các thành phần, ví dụ tọa độ hai chiều cần cả vĩ độ và kinh độ; bỏ một giá trị thì mất ý nghĩa. **Ngữ nghĩa nghiệp vụ và các quy tắc dùng dữ liệu** vẫn là tiêu chí quyết định.

### Một vài dấu hiệu bác bỏ giả thuyết

| Quan sát trái chiều | Vì sao cần thận trọng? |
| --- | --- |
| `billingAddress` và `shippingAddress` cùng bốn thuộc tính | Có thể cùng một *kiểu giá trị* nhưng là **hai vai trò độc lập**; không nhất thiết được thay đổi cùng lúc. |
| `countryCode` và `currencyCode` thường nằm cạnh nhau | Quốc gia và tiền tệ không phải một khái niệm; một quốc gia có thể giao dịch nhiều loại tiền. |
| Một hàm chỉ dùng `countryCode` để tính phí | Truyền toàn bộ `ShippingAddress` có thể tăng phụ thuộc không cần thiết. |
| Các trường chung chỉ xuất hiện trong một DTO do giao thức quy định | Giao thức có thể yêu cầu cấu trúc phẳng; không nên phá schema chỉ để tránh Data Clumps. |
| Các bản ghi có tên giống nhau nhưng một bản là snapshot cũ | Dùng chung object mutable có thể làm thay đổi dữ liệu lịch sử ngoài ý muốn. |

## 4. Refactoring nhỏ: đặt tên cho nhóm địa chỉ

Sau khi xác nhận bốn giá trị biểu diễn **địa chỉ giao hàng của một đơn**, ta thử **Introduce Parameter Object** bằng một kiểu dữ liệu tường minh. Đây là ví dụ TypeScript, nên có thể bắt đầu bằng một `type`; **chưa cần class, builder hoặc hierarchy**.

### 4.1. Tạo kiểu biểu diễn cùng một khái niệm

```ts
type ShippingAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: CountryCode;
}>;

type CheckoutDraft = Readonly<{
  orderId: string;
  deliveryAddress: ShippingAddress;
}>;
```

Ở đây `ShippingAddress` không làm thay đổi giá trị nào; nó chỉ nói rằng các trường thuộc **một đơn vị dữ liệu có ý nghĩa**. `Readonly` giúp hạn chế phép gán thuộc tính qua TypeScript, nhưng chỉ là bảo vệ khi kiểm tra kiểu, không phải cơ chế đóng băng runtime hoặc bảo vệ sâu mọi object lồng nhau.

### 4.2. Đổi các hàm đang cần trọn bộ giá trị

```ts
function isDestinationComplete(address: ShippingAddress): boolean {
  return address.street.trim().length > 0
    && address.city.trim().length > 0
    && address.postalCode.trim().length > 0
    && (address.countryCode === "VN"
      || address.countryCode === "SG");
}

function formatDestination(address: ShippingAddress): string {
  return address.street.trim() + " | " + address.city.trim()
    + " | " + address.postalCode.trim()
    + " | " + address.countryCode;
}
```

Hai hàm này **thực sự cần các thành phần của địa chỉ**, nên nhận cả `ShippingAddress` giúp đơn giản hóa chữ ký và làm lộ ý định. Không đổi điều kiện kiểm tra, thứ tự thành phần nhãn hoặc cách xử lý khoảng trắng trong cùng bước refactoring.

### 4.3. Đổi caller, giữ nguyên schema giao tiếp khi cần

Giả sử `ShipmentRow` là bản ghi đã được một hệ thống khác sử dụng. Ta có thể **giữ nguyên cấu trúc phẳng của `ShipmentRow` đã khai báo ở mục 2** và chỉ sử dụng kiểu mới bên trong vùng mã đang kiểm soát:

```ts
function prepareShipment(draft: CheckoutDraft): ShipmentPreview {
  const address = draft.deliveryAddress;
  if (!isDestinationComplete(address)) {
    return { label: null, shipment: null };
  }

  return {
    label: formatDestination(address),
    shipment: {
      orderId: draft.orderId,
      destinationStreet: address.street,
      destinationCity: address.city,
      destinationPostalCode: address.postalCode,
      destinationCountryCode: address.countryCode,
    },
  };
}
```

Trong đoạn trên, `ShippingAddress` là mô hình **nội bộ**; `ShipmentRow` vẫn là DTO có các trường phẳng. Việc ánh xạ ở ranh giới lưu trữ/tích hợp là có chủ đích, không phải “Data Clumps chưa được xử lý hết”. Nếu sửa cả schema ngoài trong một lần, ta còn phải xét tương thích dữ liệu, migration và consumer.

Bên gọi nay chuẩn bị một địa chỉ có tên:

```ts
const draft: CheckoutDraft = {
  orderId: "ORD-1",
  deliveryAddress: {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    postalCode: "550000",
    countryCode: "VN",
  },
};

const result = prepareShipment(draft);
```

Lời gọi đến `prepareShipment` không còn tự lắp lại bốn đối số mỗi lần dùng helper. Nếu ứng dụng về sau cần thêm một thành phần địa chỉ, chúng ta biết phải xem **mô hình `ShippingAddress` và ranh giới tích hợp**, thay vì dò tất cả chỗ truyền bốn biến rời.

### 4.4. Điều gì đã thay đổi, điều gì phải giữ nguyên?

| Phần | Thay đổi dự định | Điều cần bảo toàn |
| --- | --- | --- |
| `CheckoutDraft` nội bộ | Bốn trường được nhóm thành `deliveryAddress` | Đúng giá trị đầu vào và ý nghĩa của chúng. |
| `isDestinationComplete` | Từ bốn tham số vị trí sang một đối tượng | Kết quả `true/false` với cùng dữ liệu. |
| `formatDestination` | Đọc từ `address` thay vì bốn tham số | Chuỗi nhãn, cách trim và thứ tự thành phần. |
| `prepareShipment` | Truyền một `address` tới hai helper | Nhánh lỗi, kết quả `null` và trường trong `ShipmentRow`. |
| `ShipmentRow` ở ranh giới ngoài | **Giữ nguyên** để tương thích | Tên trường, kiểu trường và giá trị raw đã lưu. |

Đổi chữ ký của `CheckoutDraft` vẫn tác động tới các caller và test tạo draft. Nếu đây là API public, cần adapter hoặc kế hoạch chuyển phiên bản; **không thể gọi việc đổi shape public là refactoring không có rủi ro tương thích**.

## 5. Dùng test để kiểm chứng cụm dữ liệu sau khi gom

Để test tốt, đừng chỉ kiểm tra `isDestinationComplete` độc lập. Đầu ra quan sát được của `prepareShipment` mới quan trọng: **cùng dữ liệu phải tạo cùng nhãn, cùng nội dung vận đơn và cùng kết quả cho địa chỉ thiếu trường**.

Ví dụ với Vitest (giả định các type và `prepareShipment` được export từ module thử nghiệm):

```ts
import { expect, it } from "vitest";
import { prepareShipment } from "./shipping";

it("tạo nhãn và bản ghi không đổi về giá trị", () => {
  const preview = prepareShipment({
    orderId: "ORD-1",
    deliveryAddress: {
      street: " 12 Tran Phu ",
      city: " Da Nang ",
      postalCode: "550000",
      countryCode: "VN",
    },
  });

  expect(preview).toEqual({
    label: "12 Tran Phu | Da Nang | 550000 | VN",
    shipment: {
      orderId: "ORD-1",
      destinationStreet: " 12 Tran Phu ",
      destinationCity: " Da Nang ",
      destinationPostalCode: "550000",
      destinationCountryCode: "VN",
    },
  });
});

it("không tạo vận đơn cho địa chỉ thiếu trường", () => {
  const preview = prepareShipment({
    orderId: "ORD-2",
    deliveryAddress: {
      street: "  ",
      city: "Da Nang",
      postalCode: "550000",
      countryCode: "VN",
    },
  });

  expect(preview).toEqual({ label: null, shipment: null });
});
```

Trong ví dụ trên, dữ liệu địa chỉ **được trim khi hiển thị nhãn** nhưng trường lưu trong `ShipmentRow` **giữ giá trị gốc**. Nếu refactoring tự ý lưu luôn chuỗi đã trim, đây là thay đổi giá trị bên ngoài cần được xác nhận theo hợp đồng riêng. Test cố tình phân biệt hai trường hợp này.

Nên bổ sung test cho từng trường trống, mã quốc gia không được hỗ trợ ở **boundary runtime**, trường hợp nhiều khoảng trắng, việc truyền lại từ caller và tích hợp lưu trữ. Với dữ liệu thực đến từ HTTP/JSON, kiểu union của TypeScript **không tự validate runtime**: cần parser/validator tại ranh giới nhận dữ liệu.

### Bằng chứng cần thu thập ngoài test unit

- **Diff trước/sau:** Công thức kiểm tra và định dạng có đổi không? Có caller nào truyền nhầm `city` vào `postalCode` không?
- **Contract test:** Nếu `ShipmentRow` là thông điệp ngoài, tên trường và hình dạng JSON có giữ nguyên không?
- **Integration test:** Khi tạo đơn và giao hàng, dữ liệu có được lưu/đọc đúng các cột không?
- **Mã được gọi thực tế:** Có caller dùng địa chỉ thanh toán thay cho địa chỉ giao hàng không?
- **Dữ liệu lỗi lịch sử:** Trước đây lỗi có xảy ra khi thêm trường địa chỉ, sửa validation hoặc mapping không?

Test xanh **chỉ chứng minh những trường hợp được kiểm tra**, không tự động bảo đảm toàn bộ hệ thống tương đương. Với code có ghi database hoặc phát event, cần bảo vệ cả side effect và thứ tự thao tác.

## 6. Không gom những dữ liệu chỉ tình cờ xuất hiện cạnh nhau

Data Clumps là quan hệ **ngữ nghĩa**, không phải tương quan kiểu dữ liệu. Cùng xuất hiện trong một form hay lớp không có nghĩa cùng thuộc một khái niệm.

### 6.1. Địa chỉ giao hàng và thanh toán

```ts
type Checkout = Readonly<{
  shippingAddress: ShippingAddress;
  billingAddress: ShippingAddress;
}>;
```

Dùng cùng một **kiểu giá trị** có thể hợp lý, nhưng phải giữ **hai vai trò tách biệt**. Người dùng có thể chọn địa chỉ thanh toán khác địa chỉ nhận hàng. Hơn nữa, hóa đơn đã xuất có thể cần snapshot địa chỉ lịch sử, không được tự thay đổi khi hồ sơ khách hàng đổi.

Nếu quy tắc địa chỉ hóa đơn khác đáng kể quy tắc giao hàng, có thể cần `BillingAddress` và `ShippingAddress` riêng, hoặc một thành phần cơ sở dùng chung với các chính sách riêng. Không ép hai loại địa chỉ vào cùng một chính sách chỉ vì có bốn trường giống nhau.

### 6.2. Một helper chỉ cần một phần dữ liệu

Giả sử phí giao hàng chỉ phụ thuộc mã quốc gia và trọng lượng:

```ts
function calculateShippingFeeVnd(
  countryCode: CountryCode,
  weightGrams: number
): number {
  const base = countryCode === "VN" ? 25_000 : 90_000;
  return base + Math.max(0, Math.ceil(weightGrams / 1_000) - 1) * 5_000;
}
```

Trong ví dụ giả định, hàm này **không cần** `street`, `city` hay `postalCode`. Không nhất thiết phải đổi thành `calculateShippingFeeVnd(address, weightGrams)` chỉ để mọi hàm nhận `ShippingAddress`. Nếu hàm chỉ dùng `address.countryCode`, truyền cả đối tượng có thể làm tăng coupling và khiến hàm biết chi tiết không cần thiết.

Ở caller, có thể gọi `calculateShippingFeeVnd(address.countryCode, weightGrams)`. Việc nhóm dữ liệu ở nơi phù hợp và **giữ đầu vào tối thiểu ở nơi khác** không mâu thuẫn nhau.

### 6.3. Cùng bộ trường nhưng khác thời điểm

`shippingAddress` trong giỏ hàng là dữ liệu **có thể chỉnh sửa**, còn địa chỉ trên vận đơn đã phát hành là **bản ghi tại một thời điểm**. Dù cùng kiểu giá trị, hai đối tượng không nên chia sẻ mutable state. Nếu cần snapshot, hãy tạo giá trị riêng ở ranh giới chốt đơn; đừng dùng chung một object có thể bị thay đổi sau đó rồi vô tình sửa lịch sử.

Trong TypeScript, `Readonly` cung cấp bảo vệ khi type-check; nó **không đóng băng object tại runtime**. Nếu ứng dụng nhận object mutable từ JavaScript hoặc thư viện ngoài, phải cân nhắc cách copy/validate phù hợp với hợp đồng.

## 7. Chọn kỹ thuật refactoring phù hợp với bằng chứng

Tìm thấy một cụm dữ liệu không có nghĩa chỉ có một hướng sửa. Các kỹ thuật thường dùng:

| Kỹ thuật | Khi nào nên thử? | Rủi ro cần kiểm chứng |
| --- | --- | --- |
| **Introduce Parameter Object** | Vài tham số liên quan luôn được truyền thành bộ ở nhiều hàm. | Đối tượng mới có thực sự là một khái niệm hay chỉ che một danh sách dài? |
| **Extract Class / Extract Value Object** | Một nhóm trường thuộc cùng trách nhiệm, có bất biến hoặc hành vi riêng. | Chủ sở hữu dữ liệu, mức mutable, serialization và ảnh hưởng tới caller. |
| **Preserve Whole Object** | Caller vốn đã có một đối tượng hợp lý; helper cần đúng các dữ liệu liên quan của nó. | Đừng truyền nguyên một aggregate lớn nếu helper chỉ dùng một trường. |
| **Move Method** | Hành vi chủ yếu thao tác trên nhóm dữ liệu, có thể thuộc đối tượng sở hữu nhóm đó. | Tránh chuyển logic sang lớp mới khi chính sách thật sự thuộc một service khác. |
| **Giữ DTO phẳng, ánh xạ ở boundary** | Schema ngoài, ORM hoặc giao thức cần giữ tương thích. | Ánh xạ phải đầy đủ; dữ liệu cũ và mới cần được đối chiếu. |
| **Giữ nguyên và ghi rõ hợp đồng** | Cụm nhỏ, ít caller, có lý do framework/performance, không gây nhầm lẫn. | Đảm bảo quyết định dựa trên ngữ cảnh, không bỏ qua lỗi đã biết. |

### Không cần tạo class chỉ vì có bốn thuộc tính

Nếu `ShippingAddress` chỉ dùng để mang dữ liệu từ caller tới formatter, một `type` hoặc interface có thể đủ. Nếu cần bảo vệ các bất biến có ý nghĩa hoặc hành vi như `formatLabel`, `withPostalCode`, có thể cân nhắc value object với factory. Nhưng **đưa mọi thao tác vào class mới** không nhất thiết tốt: kiểm tra vùng giao hàng có thể cần dịch vụ bên ngoài và chính sách phí vận chuyển vẫn có owner riêng.

### Nhóm dữ liệu không thay thế thiết kế trách nhiệm

Khi một lớp lớn vừa quản lý địa chỉ, tồn kho, thanh toán, mã ưu đãi và email, việc tạo một `ShippingAddress` chỉ giải quyết phần cụm dữ liệu. *Large Class* hay *Long Method* có thể vẫn tồn tại. Hãy chọn **một thay đổi nhỏ có mục tiêu và test rõ** rồi đánh giá nhu cầu tiếp theo.

## 8. Theo dõi bằng chứng ở một codebase thực

Không cần bắt đầu bằng một chương trình quét mọi biến. Có thể dùng IDE và một bảng ghi nhận ngắn:

| Nơi quan sát | Cách tìm | Bằng chứng cần ghi |
| --- | --- | --- |
| Các trường trong record/class | Xem model, DTO, entity có nhóm field tương tự | Tên trường, ý nghĩa, vòng đời, cách validate, schema bắt buộc giữ. |
| Chữ ký hàm/method | Tìm hàm nhận nhóm tham số tương ứng | Các hàm cần cả bộ hay chỉ vài phần; nhóm có bị đảo thứ tự không. |
| Caller | Find Usages/call hierarchy | Tần suất “bóc” và truyền lại nhóm, số caller bị ảnh hưởng. |
| Lịch sử thay đổi | Xem diff/commit liên quan đến các trường | Trường nào hay thêm/sửa cùng nhau; có sửa lặp ở nhiều file không. |
| Bug/test | Xem lỗi mapping, field thiếu, validation lệch, contract tests | Rủi ro là có thật hay chỉ là giả thuyết thẩm mỹ. |
| Hiệu năng/tích hợp | Xem boundary và đường nóng khi cần | Có chi phí copy, serialize hoặc khả năng phá tương thích không. |

Các con số có thể dùng để **định hướng** chứ không phải chấm điểm máy móc: số nơi cùng lặp bộ trường, số caller phải sửa khi thêm một trường, số lần phát sinh bug do nhầm mapping, mức bao phủ test và tần suất các trường cùng thay đổi.

Ví dụ, nếu nhóm địa chỉ xuất hiện ở **một DTO bắt buộc bởi API và một mapper duy nhất**, việc lặp là có chủ đích. Nếu nó xuất hiện trong **nhiều model nghiệp vụ, nhiều helper và nhiều caller**, mỗi lần thêm trường phải sửa hàng loạt nơi, bằng chứng cho việc tạo một khái niệm chung mạnh hơn. Số lượng tự nó không chứng minh thiết kế sai.

### Sơ đồ truy vết

```mermaid
flowchart LR
    A["Fields: CheckoutDraft"] --> B["Nhóm street / city / postal / country"]
    C["Fields: ShipmentRow"] --> B
    B --> D["Parameters: validate & format"]
    D --> E["Call sites: chuẩn bị vận đơn"]
    E --> F{"Cùng ý nghĩa và bất biến?"}
    F -- "Có" --> G["Thử ShippingAddress + test"]
    F -- "Chưa rõ" --> H["Đọc caller, đặc tả, lịch sử lỗi"]
    H --> F
    F -- "Không" --> I["Giữ các vai trò riêng"]
```

Kết quả cần đạt của việc truy vết là **mô tả được một khái niệm và ranh giới sở hữu**, không chỉ tô màu những tên biến giống nhau.

## 9. Những sai lầm thường gặp

**Gom chỉ vì các field có cùng tên hoặc kiểu.** `countryCode` trong địa chỉ và trong chính sách thuế có thể có mục đích khác. Phải kiểm tra ngữ nghĩa và quy tắc nghiệp vụ trước khi tái sử dụng.

**Gom mọi tham số thành một “context” khổng lồ.** `CheckoutContext` chứa address, cart, user, discount, payment và logger có thể làm hàm ít tham số hơn nhưng tăng phụ thuộc ẩn. Data Clumps được cải thiện khi nhóm mới **kết dính về nghĩa**, không chỉ ở tên object.

**Chuyển tất cả caller trong một lần thiếu test.** Khi API có nhiều consumer, nên thử một khu vực, dựng adapter hoặc chuyển dần nếu phù hợp. Một diff lớn dễ che lỗi map trường.

**Đổi quy tắc validate khi gom dữ liệu.** Ví dụ, trước đây `postalCode` được phép rỗng nhưng class mới bắt buộc sáu chữ số. Đây là thay đổi hành vi, không phải refactoring thuần túy; phải xác nhận đặc tả và viết acceptance test.

**Thay dữ liệu snapshot bằng object chia sẻ mutable.** Một thay đổi địa chỉ hồ sơ có thể vô tình sửa địa chỉ trên hóa đơn cũ. Phải xác định vòng đời, ownership và quy tắc sao chép.

**Cố xóa mọi trường phẳng khỏi DTO/database.** Một giao thức lưu trữ có thể buộc giữ schema cũ. Có thể biểu diễn khái niệm rõ ràng ở domain layer và ánh xạ khi ra/vào hệ thống.

**Cho helper phụ thuộc cả object dù chỉ cần một field.** Điều đó có thể làm tăng *Feature Envy* hoặc coupling. Nhận toàn bộ `ShippingAddress` khi thực sự xử lý địa chỉ; không dùng nó như đối tượng “mọi dữ liệu cần thiết”.

**Tin rằng type alias/class tự bảo đảm dữ liệu hợp lệ.** JSON và runtime JavaScript không tự tôn trọng type. Nếu có bất biến cần bảo vệ, dùng parser, validation và test tại boundary.

**Đánh đồng sự trùng lặp với lỗi.** Cùng bộ giá trị trong hai ranh giới độc lập có thể là lựa chọn có chủ đích. Việc nhân bản schema để tương thích, audit hoặc lưu lịch sử đôi khi an toàn hơn việc chia sẻ mutable reference.

## 10. Bài tập: theo dõi cụm khoảng thời gian

Giả sử một ứng dụng quản lý lịch báo cáo sử dụng dữ liệu:

```ts
type ReportRequest = {
  startAt: Date;
  endAt: Date;
  timeZone: string;
  reportType: "sales" | "inventory";
};

type ScheduledExport = {
  rangeStartAt: Date;
  rangeEndAt: Date;
  rangeTimeZone: string;
  destinationEmail: string;
};

function formatRange(
  startAt: Date,
  endAt: Date,
  timeZone: string
): string {
  return startAt.toISOString() + " -> " + endAt.toISOString()
    + " @ " + timeZone;
}

function isRangeValid(
  startAt: Date,
  endAt: Date,
  timeZone: string
): boolean {
  return Number.isFinite(startAt.getTime())
    && Number.isFinite(endAt.getTime())
    && startAt.getTime() <= endAt.getTime()
    && timeZone.trim().length > 0;
}

function previewReport(request: ReportRequest): string | null {
  if (!isRangeValid(
    request.startAt, request.endAt, request.timeZone
  )) return null;

  return formatRange(
    request.startAt, request.endAt, request.timeZone
  );
}
```

Đoạn mã minh họa coi `timeZone` là chuỗi không rỗng, **chưa kiểm tra định danh múi giờ thực sự hợp lệ**; đây là giới hạn giả định của ví dụ, không phải cách validate timezone đầy đủ trong sản phẩm.

**Câu hỏi 1:** Hãy chỉ ra bằng chứng của Data Clumps ở **trường, tham số và caller**. Bộ dữ liệu nào có thể được đặt tên?

**Câu hỏi 2:** Đề xuất một bước nhỏ để giảm việc truyền ba giá trị rời rạc mà không đổi ý nghĩa kiểm tra hoặc chuỗi preview.

**Câu hỏi 3:** Nếu `ScheduledExport` là schema ngoài cần giữ nguyên, phải làm gì? Nếu dữ liệu này là snapshot dùng trong báo cáo kiểm toán, rủi ro gì xảy ra khi chia sẻ object mutable?

**Câu hỏi 4:** Nếu báo cáo bán hàng dùng khoảng `[startAt, endAt)` nhưng màn đặt lịch hiểu ngày kết thúc là **bao gồm**, có nên gộp thẳng thành một `DateRange` cùng hành vi không?

### Gợi ý hướng giải

Ba trường `startAt`, `endAt` và `timeZone` xuất hiện trong `ReportRequest`, có ý nghĩa tương tự ở `ScheduledExport` và được truyền như một bộ trong `formatRange`, `isRangeValid` và `previewReport`. Một khái niệm ứng viên là `ReportPeriod`:

```ts
type ReportPeriod = Readonly<{
  startAt: Date;
  endAt: Date;
  timeZone: string;
}>;

function isPeriodValid(period: ReportPeriod): boolean {
  return Number.isFinite(period.startAt.getTime())
    && Number.isFinite(period.endAt.getTime())
    && period.startAt.getTime() <= period.endAt.getTime()
    && period.timeZone.trim().length > 0;
}

function formatPeriod(period: ReportPeriod): string {
  return period.startAt.toISOString() + " -> "
    + period.endAt.toISOString() + " @ " + period.timeZone;
}
```

Có thể thay ba trường của mô hình nội bộ bằng `period: ReportPeriod`, rồi gọi `isPeriodValid(request.period)` và `formatPeriod(request.period)`. Các biểu thức giữ nguyên nghĩa của ví dụ, nên test so kết quả trước/sau là khả thi.

Nếu `ScheduledExport` có schema công khai, có thể giữ các trường `rangeStartAt`, `rangeEndAt` và `rangeTimeZone` ở ranh giới, rồi ánh xạ từ `ReportPeriod` trong nội bộ. Không dùng chung object `Date` mutable với bản ghi lịch sử nếu hợp đồng yêu cầu snapshot; `Readonly` của object bên ngoài không chặn gọi method thay đổi trạng thái của `Date`. Có thể copy giá trị thời điểm hoặc dùng biểu diễn bất biến phù hợp.

Điểm cuối cùng rất quan trọng: nếu hai nơi có **quy tắc bao gồm/loại trừ mốc kết thúc khác nhau**, việc gộp các hàm xử lý vào cùng một `ReportPeriod` có thể đổi hành vi. Cần xem chúng có thật sự là cùng khái niệm, hay cần hai policy/kiểu rõ ràng. Gom cấu trúc dữ liệu chưa đồng nghĩa có thể gộp mọi quy tắc nghiệp vụ.

### Các trường hợp test đáng có

| Trường hợp | Kỳ vọng của ví dụ |
| --- | --- |
| `startAt` trước `endAt`, timezone không rỗng | `isPeriodValid` trả `true`. |
| Hai mốc bằng nhau | Hợp lệ vì dùng `<=`; không tự đổi sang `<` khi refactor. |
| `startAt` sau `endAt` | `false`. |
| Một `Date` không hợp lệ | `false`, không vô tình ném lỗi khi chỉ kiểm tra. |
| Timezone là chuỗi toàn khoảng trắng | `false`. |
| Preview hợp lệ | Giữ đúng thứ tự ISO, ký tự phân cách và timezone trong output. |

## 11. Checklist khi nhận diện Data Clumps

Trước khi đề xuất refactoring, thử tự trả lời:

1. **Bộ giá trị nào đi cùng nhau?** Đã liệt kê tên trường, tham số và các lời gọi tương ứng?
2. **Chúng có cùng ý nghĩa không?** Hay chỉ giống cấu trúc nhưng khác chính sách, vai trò hoặc vòng đời?
3. **Có bất biến chung nào bị lặp lại không?** Những nơi nào phải validate hoặc chuẩn hóa cùng quy tắc?
4. **Có bằng chứng khó bảo trì không?** Caller phải truyền lặp, nhầm thứ tự, thêm trường phải sửa nhiều nơi, lịch sử bug?
5. **Tất cả consumer có cần cả bộ không?** Hàm chỉ dùng một thành phần có thể tiếp tục nhận tham số nhỏ.
6. **Đối tượng ứng viên có tên và owner rõ không?** Có thực sự tạo thành một khái niệm nghiệp vụ?
7. **Nên dùng type, value object hay giữ DTO phẳng?** Có cần hành vi, validation, bất biến hoặc tương thích ngoài không?
8. **Phạm vi thay đổi nhỏ nhất là gì?** Có thể chuyển một khu vực và dùng adapter thay vì viết lại nhiều tầng không?
9. **Đã bảo vệ hợp đồng bằng test chưa?** Giá trị trả về, nhánh lỗi, schema ngoài, side effect, snapshot và dữ liệu biên?
10. **Đã đặt điều kiện dừng chưa?** Nếu nhóm mới chỉ tăng indirection, cần đánh giá lại lợi ích trước khi mở rộng.

**Ghi nhớ:** Muốn nhận diện *Data Clumps*, đừng dừng ở một danh sách field dài. Hãy **lần theo cùng một bộ giá trị từ nơi khai báo, qua chữ ký hàm, đến bên gọi**, rồi tìm hiểu ngữ nghĩa, bất biến, lịch sử thay đổi và nhu cầu thực tế của mỗi consumer. Chỉ gom lại khi ranh giới mới làm trách nhiệm rõ hơn, giảm nguy cơ nhầm lẫn và có thể được kiểm chứng mà không vô tình đổi hành vi.
