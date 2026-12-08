# Phát hiện nhiều mức trừu tượng và nhiều bước nghiệp vụ trong một hàm

## Mục tiêu học tập

**Long Method (hàm quá dài)** là code smell thường được phát hiện trước tiên bằng việc đếm dòng. Tuy nhiên, nguyên nhân khiến một hàm khó hiểu không chỉ là số dòng: người đọc có thể phải liên tục chuyển giữa **mục đích nghiệp vụ**, **quy tắc ra quyết định**, **chi tiết thuật toán** và **thao tác hạ tầng**. Một hàm cũng có thể nối quá nhiều **bước nghiệp vụ** mà không làm rõ thứ tự, trạng thái và trách nhiệm của từng bước.

Trong chương **Hàm quá dài**, bài học tập trung vào năng lực **phát hiện nhiều mức trừu tượng và nhiều bước nghiệp vụ trong một hàm**; từ đó hình thành giả thuyết về rủi ro bảo trì. Đây là một phần của tư duy nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**: kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn kỹ thuật refactoring, thay vì cắt hàm máy móc cho ngắn.

Sau bài học, bạn có thể:

- Phân biệt một **bước có ý nghĩa nghiệp vụ** với một **chi tiết triển khai** của bước đó.
- Phát hiện nơi một phương thức đang trộn các mức trừu tượng, các trách nhiệm và các hiệu ứng phụ.
- Xác định trường hợp có nhiều bước trong một hàm là **điều phối hợp lý**, và trường hợp nào khiến thay đổi trở nên nguy hiểm.
- Lập sơ đồ luồng hành vi, trạng thái và các bên gọi để quyết định ranh giới nên tách.
- Đề xuất `Extract Function` hoặc kỹ thuật khác kèm **điều kiện áp dụng**, test và tiêu chí kiểm chứng.

## 1. “Nhiều mức trừu tượng” nghĩa là gì?

**Mức trừu tượng** thể hiện mức độ chi tiết mà đoạn mã cho người đọc thấy. Các ví dụ sau mô tả cùng một luồng xử lý đơn hàng ở các mức khác nhau:

| Mức nhìn | Ví dụ | Điều người đọc muốn hiểu |
| --- | --- | --- |
| **Mục tiêu nghiệp vụ** | “Xác nhận một đơn hàng” | Hệ thống cam kết kết quả gì? |
| **Các bước của quy trình** | “Kiểm tra đơn → tính tiền → thu tiền → lưu kết quả → thông báo” | Điều gì diễn ra trước/sau và phụ thuộc gì? |
| **Quy tắc nghiệp vụ** | “Khách GOLD được giảm 5% tổng tiền hợp lệ” | Điều kiện và kết quả quyết định ra sao? |
| **Chi tiết thuật toán** | Vòng lặp tính từng dòng hàng, kiểm tra số nguyên, cộng tổng | Tính giá trị bằng công thức nào? |
| **Chi tiết hạ tầng** | Gọi SDK, chạy câu lệnh SQL, ánh xạ DTO, gửi message | Tương tác kỹ thuật được triển khai ra sao? |

Đây là các mức nhìn *phục vụ phân tích*, không phải thứ bậc bắt buộc cho mọi hệ thống.

Một hàm dễ đọc thường để các câu lệnh cùng mức mô tả **một câu chuyện thống nhất**. Ví dụ, khi đọc hàm điều phối, ta muốn thấy những bước nghiệp vụ quan trọng và các điểm lỗi chứ không phải phải lần qua từng phép cộng hoặc cách chuyển đổi định dạng của SDK.

**Dấu hiệu trộn mức:** hàm đang nói “thu tiền đơn hàng”, đột ngột đi sâu vào kiểm tra từng `quantity` và tính `lineTotal`, rồi trở lại gọi gateway, sau đó lại đi sâu vào cách ghép chuỗi cho email. Người đọc phải đổi mức tư duy nhiều lần.

### Câu hỏi chẩn đoán nhanh

- Có thể mô tả ý định của hàm bằng **một câu** không?
- Các câu lệnh trong hàm có cùng mức kể chuyện không, hay xen kẽ chính sách, vòng lặp, HTTP/SQL và định dạng?
- Một khối lệnh có thể được đặt **một tên có nghĩa nghiệp vụ** mà không giấu bất biến quan trọng không?
- Khi đọc từ trên xuống, có hiểu được **bước nào bắt buộc xảy ra trước bước nào** không?
- Nếu một quy tắc đổi, phải đọc hoặc sửa những bước không liên quan nào?

Không phải mọi vòng lặp giữa các lệnh nghiệp vụ đều sai. Câu hỏi quyết định là **chi tiết có cản trở việc hiểu mục đích và ranh giới thay đổi không**.

## 2. “Nhiều bước nghiệp vụ” khác gì với “nhiều trách nhiệm”?

Một quy trình có thể cần nhiều bước mà vẫn có **một trách nhiệm điều phối rõ ràng**.

Ví dụ, hàm `checkout()` có thể phải:

1. Kiểm tra quyền thanh toán và dữ liệu đơn.
2. Tính số tiền.
3. Gọi cổng thanh toán.
4. Chốt trạng thái đơn.
5. Phát sự kiện để bộ phận khác xử lý.

Đó có thể là **một use case**: “thực hiện thanh toán đơn hàng”. Việc có năm bước không tự chứng minh hàm vi phạm **Single Responsibility Principle (SRP)**. Ngược lại, nếu cùng một hàm còn tự quyết định chính sách giảm giá, quy tắc gửi email tiếp thị và định dạng báo cáo, mỗi phần thay đổi vì một nhu cầu độc lập, đó là dấu hiệu trách nhiệm có thể bị trộn.

So sánh:

| Tình huống | Nhận định ban đầu | Cần kiểm chứng |
| --- | --- | --- |
| Hàm ngắn liệt kê `validate → price → charge → persist` | Có thể là **orchestrator** hợp lý | Thứ tự, transaction, retry và lỗi có rõ không? |
| Hàm dài gồm 30 dòng vòng lặp tính giá chen giữa `validate` và `charge` | Có thể trộn **mức trừu tượng** | Phần tính giá có thuần túy và tách an toàn được không? |
| Một hàm quản lý cả tính giá, nội dung email marketing và dữ liệu thống kê | Có thể trộn **lý do thay đổi** | Ai sở hữu từng quy tắc; chúng có thay đổi độc lập không? |
| Hàm thuần túy dài gồm một thuật toán phức tạp, mỗi bước phụ thuộc chặt | Có thể dài nhưng **gắn kết** | Tách nhỏ có làm khó chứng minh bất biến hơn không? |

**Một hàm có nhiều bước** chưa chắc là smell nghiêm trọng; **một hàm trộn các mức, che giấu trạng thái hoặc làm các thay đổi độc lập dính nhau** mới đáng xem xét kỹ.

## 3. Nhận diện qua một ví dụ TypeScript

Giả sử tính năng checkout có đoạn mã rút gọn sau. Mọi repository, SDK và quy tắc giá trong ví dụ đều mang tính minh họa, chưa được coi là thiết kế production đầy đủ.

```ts
type Item = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type CheckoutCommand = {
  orderId: string;
  customerId: string;
  requestId: string;
  items: readonly Item[];
};

async function checkout(command: CheckoutCommand) {
  const customer = await customerRepo.get(command.customerId);
  if (!customer?.active) {
    throw new Error("CUSTOMER_NOT_ELIGIBLE");
  }

  if (command.items.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  let subtotalVnd = 0;
  for (const item of command.items) {
    if (!Number.isSafeInteger(item.unitPriceVnd)
        || item.unitPriceVnd < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("INVALID_ITEM");
    }

    const lineTotal = item.unitPriceVnd * item.quantity;
    if (!Number.isSafeInteger(lineTotal)
        || !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      throw new Error("INVALID_AMOUNT");
    }
    subtotalVnd += lineTotal;
  }

  const discountVnd = customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.05)
    : 0;
  const payableVnd = subtotalVnd - discountVnd;

  const payment = await paymentGateway.charge({
    orderId: command.orderId,
    amountVnd: payableVnd,
    idempotencyKey: command.requestId
  });

  await orderRepo.savePaid({
    orderId: command.orderId,
    amountVnd: payableVnd,
    transactionId: payment.transactionId
  });

  await eventBus.publish({
    type: "OrderPaid",
    orderId: command.orderId
  });

  return { orderId: command.orderId, payableVnd };
}
```

### Đọc theo “mức” thay vì đếm dòng

| Đoạn trong `checkout()` | Mức trừu tượng | Vai trò |
| --- | --- | --- |
| Lấy customer và kiểm tra `active` | Quy trình + quy tắc điều kiện | Xác định đối tượng đủ điều kiện |
| Kiểm tra `items.length` | Quy tắc đầu vào | Chặn đơn rỗng |
| Vòng lặp, `Number.isSafeInteger`, phép nhân/cộng | Chi tiết thuật toán | Tính tổng tiền an toàn theo giả định |
| Kiểm tra tier GOLD và tính 5% | Chính sách nghiệp vụ | Xác định ưu đãi |
| `paymentGateway.charge()` | Điều phối gọi hạ tầng | Yêu cầu thu tiền |
| `orderRepo.savePaid()` | Điều phối lưu trạng thái | Ghi nhận đơn đã thanh toán |
| `eventBus.publish()` | Điều phối tích hợp | Phát kết quả cho bên liên quan |

Trong cùng một hàm, ta vừa đọc câu chuyện tổng quan **“thu tiền rồi lưu trạng thái”**, vừa phải theo dõi chi tiết vòng lặp và quy tắc chiết khấu. Đây là **bằng chứng có thể quan sát** của việc trộn các mức trừu tượng. Nhưng chưa đủ để kết luận rằng cứ trích xuất tất cả khối lệnh thành các service mới là đúng.

### Những điều cần xác minh trước khi sửa

- **Giá trị tiền:** dùng VND nguyên? Phép làm tròn 5% đã phù hợp với hợp đồng nghiệp vụ? Đơn giá/số lượng có thể âm hay vượt miền giá trị không?
- **Chính sách:** GOLD áp dụng cho đơn mới hay cả việc tính lại hóa đơn cũ? Có coupon, thuế hoặc phí vận chuyển không?
- **Lỗi:** caller có dựa vào `EMPTY_ORDER`, `INVALID_ITEM`, `INVALID_AMOUNT` và thứ tự kiểm tra lỗi không?
- **Trạng thái:** `savePaid` có kiểm tra đơn trước đó đã `PAID` hay không? Có xử lý các yêu cầu song song?
- **Tích hợp:** khóa idempotency `requestId` được gateway bảo đảm trong phạm vi nào? Retry hoặc timeout diễn ra thế nào?
- **Phát sự kiện:** nếu đã thu tiền và lưu DB nhưng `publish` thất bại, có cơ chế retry/outbox hoặc đối soát nào?

Các câu hỏi này không có nghĩa đoạn mã chắc chắn đã sai. Chúng giúp xác định **phần nào được phép tách mà không thay đổi hợp đồng** và phần nào cần nhiều bằng chứng hơn.

## 4. Đánh dấu các “bước” và mức trừu tượng để dễ nhìn

Một cách đọc nhanh là viết ra **động từ nghiệp vụ** trên các nhóm lệnh:

```text
checkout
  ├─ kiểm tra khách hàng và đơn hàng
  ├─ tính tổng tiền
  │    ├─ kiểm tra số lượng và đơn giá
  │    ├─ nhân đơn giá × số lượng
  │    └─ cộng tổng các dòng
  ├─ quyết định mức giảm giá
  ├─ thu tiền
  ├─ ghi nhận đơn đã thanh toán
  └─ công bố kết quả
```

Sơ đồ có hai tầng: **những việc cần làm** và **cách thực hiện một việc**. Khi trộn cả hai tầng vào một thân hàm dài, người đọc dễ bỏ qua điểm quyết định nghiệp vụ quan trọng.

Một sơ đồ khác cho thấy đường đi chính và các điểm lỗi:

```mermaid
flowchart TD
    A["Nhận yêu cầu checkout"] --> B{"Khách và đơn hợp lệ?"}
    B -- "Không" --> X["Trả lỗi"]
    B -- "Có" --> C["Tính tổng tiền và giảm giá"]
    C --> D["Yêu cầu thanh toán"]
    D --> E["Ghi nhận trạng thái thanh toán"]
    E --> F["Phát sự kiện OrderPaid"]
    F --> G["Trả kết quả"]
```

Sơ đồ minh họa **đường thành công** và lỗi kiểm tra đầu vào; chưa bao quát đầy đủ timeout, thất bại sau khi thu tiền hoặc cạnh tranh đồng thời. Tránh dùng sơ đồ đơn giản này làm bằng chứng rằng giao dịch đã an toàn.

### Thử nghiệm “đọc từ trên xuống”

Đọc thân hàm và thử kể lại thành một câu:

> “Kiểm tra điều kiện, tính giá phải trả, thanh toán, ghi nhận và công bố kết quả.”

Nếu người đọc phải ngắt câu để giải thích cách tính `lineTotal`, cách duyệt array hoặc cách ánh xạ kiểu của SDK, có thể tồn tại một khối **nên được đặt tên và giấu chi tiết ở tầng thấp hơn**. Ngược lại, những lệnh bảo vệ bất biến giao dịch hoặc quyết định nhánh lỗi có thể cần giữ lộ rõ ở tầng điều phối.

## 5. Kiểm tra ranh giới trích xuất: điều gì thuộc cùng một bước?

Một phần mã đáng cân nhắc tách thành hàm cần có **mục đích đặt tên được** và hợp đồng rõ:

| Khối mã | Đầu vào | Đầu ra/hiệu ứng | Khả năng tách |
| --- | --- | --- | --- |
| Tính subtotal từ items | Danh sách sản phẩm | Số tiền hoặc lỗi đầu vào | **Thường dễ**, nếu quy tắc tự chứa, không I/O |
| Quyết định chiết khấu | Subtotal và thông tin hạng khách | Số tiền chiết khấu | Có thể tách thành chính sách, cần chốt rounding/thời điểm hiệu lực |
| Xác nhận đủ điều kiện | Customer, order và các quy tắc | Quyết định hoặc lỗi | Tách được khi biết rõ dữ liệu/ngoại lệ cần giữ |
| Thu tiền | Số tiền, định danh yêu cầu | Giao dịch ở gateway | **Rủi ro cao hơn**: retry, timeout, idempotency |
| Lưu đơn và phát event | Trạng thái/transaction | DB và message | Cần hiểu nhất quán, ordering, phục hồi lỗi |

**Ranh giới dữ liệu** giúp nhận ra khi nào đang giấu quá nhiều phụ thuộc. Nếu hàm tách chỉ nhận 12 tham số gồm nhiều biến trạng thái tạm và phải trả ngược 7 biến để caller tiếp tục, có thể khối tách chưa tự chứa. Cân nhắc **Parameter Object**, gom theo đối tượng nghiệp vụ, hoặc xem lại điểm tách trước khi thêm lớp.

**Ranh giới hiệu ứng phụ** quan trọng hơn việc làm đẹp bố cục. Một block vừa gọi gateway vừa cập nhật biến và retry có thể chứa bất biến liên quan chặt chẽ. Tách phần này tùy tiện có thể khiến thứ tự hoạt động khó kiểm soát.

## 6. Ví dụ Extract Function: tách thuật toán khỏi quy trình

Sau khi xác minh yêu cầu tính tiền trong ví dụ, có thể trích phần tính subtotal thành hàm riêng **không có I/O**:

```ts
type Item = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

function calculateSubtotalVnd(items: readonly Item[]): number {
  if (items.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  let subtotalVnd = 0;

  for (const item of items) {
    if (!Number.isSafeInteger(item.unitPriceVnd)
        || item.unitPriceVnd < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("INVALID_ITEM");
    }

    const lineTotal = item.unitPriceVnd * item.quantity;
    if (!Number.isSafeInteger(lineTotal)
        || !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      throw new Error("INVALID_AMOUNT");
    }
    subtotalVnd += lineTotal;
  }

  return subtotalVnd;
}
```

Hàm này chỉ cần **một tập dữ liệu** và trả **một kết quả**. Nó giữ nguyên thứ tự kiểm tra và các lỗi tương ứng của phần tính subtotal minh họa. Nếu sản phẩm yêu cầu BigInt, decimal, tiền có phần thập phân hoặc giới hạn khác thì cần một quyết định nghiệp vụ riêng; không tự đổi kiểu số khi chỉ refactor cấu trúc.

Phần checkout có thể đọc ở mức quy trình cao hơn:

```ts
async function checkout(command: CheckoutCommand) {
  const customer = await customerRepo.get(command.customerId);
  if (!customer?.active) {
    throw new Error("CUSTOMER_NOT_ELIGIBLE");
  }

  const subtotalVnd = calculateSubtotalVnd(command.items);
  const discountVnd = customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.05)
    : 0;
  const payableVnd = subtotalVnd - discountVnd;

  const payment = await paymentGateway.charge({
    orderId: command.orderId,
    amountVnd: payableVnd,
    idempotencyKey: command.requestId
  });

  await orderRepo.savePaid({
    orderId: command.orderId,
    amountVnd: payableVnd,
    transactionId: payment.transactionId
  });

  await eventBus.publish({
    type: "OrderPaid",
    orderId: command.orderId
  });

  return { orderId: command.orderId, payableVnd };
}
```

Đây là **bước refactoring nhỏ**: chi tiết vòng lặp đã nằm sau tên `calculateSubtotalVnd`. Thứ tự gọi gateway, DB và event không thay đổi.

Có thể tiếp tục cân nhắc tách `calculatePayableVnd`, nhưng chỉ khi đã biết chính sách giảm giá thuộc cùng miền nghiệp vụ, có được dùng chung ở nơi khác và có cần tham số thời điểm/phiên bản hay không. **Không tách thêm chỉ để đếm số dòng giảm đi.**

### Dấu hiệu một tên hàm trích xuất chưa tốt

- `processData()`, `handleStuff()` hoặc `stepTwo()` không cho biết ý nghĩa.
- Tên nói “validate” nhưng bên trong còn ghi DB hoặc gửi message.
- Tên nói “calculate” nhưng hàm âm thầm thay đổi `order.status`.
- Tên dài vì phải nối nhiều hành động với “and”: `validateAndChargeAndNotify()`, có thể đáng xem lại trách nhiệm.
- Caller phải biết quá nhiều chi tiết của hàm mới (truyền các biến vòng lặp, bộ đếm tạm và cờ trạng thái).

Đặt tên **theo hợp đồng và ý nghĩa nghiệp vụ**, không đặt tên theo cú pháp hiện tại.

## 7. Khi có nhiều bước nghiệp vụ, điều gì phải hiển thị ở tầng điều phối?

Không phải mọi chi tiết đều nên được giấu. Tầng điều phối cần thể hiện rõ:

- **Thứ tự phụ thuộc:** ví dụ tính giá trước khi thu tiền; kết quả gateway quyết định trạng thái kế tiếp.
- **Điểm rẽ nhánh nghiệp vụ:** từ chối thanh toán, trạng thái đơn không hợp lệ, yêu cầu lặp.
- **Ranh giới giao dịch và lỗi:** hành động nào có thể hoàn tác hoặc bù trừ, hành động nào đã xảy ra ở hệ thống ngoài.
- **Đầu vào, đầu ra và hiệu ứng quan sát:** điều caller và consumer dựa vào.
- **Luật chống lặp và đồng thời:** điều gì ngăn xử lý cùng một nghiệp vụ hai lần.

Một orchestration rõ ràng thường vẫn có nhiều bước nối tiếp. Ví dụ:

```ts
async function fulfillPaidOrder(orderId: string) {
  const order = await loadAndValidatePaidOrder(orderId);
  const allocation = await reserveStock(order);
  await scheduleShipment(order, allocation);
  await recordFulfillment(order, allocation);
}
```

Đây **chỉ là phác thảo cấu trúc**, chưa phải triển khai hoàn chỉnh. Nếu `reserveStock` thành công nhưng `scheduleShipment` thất bại, quy trình cần cơ chế phục hồi, bù trừ hoặc retry được xác minh. Việc đặt tên rõ từng bước không tự giải quyết tính nhất quán giữa nhiều hệ thống.

Một danh sách nhiều lời gọi cấp cao có thể là cách biểu đạt tốt nhất cho **một quy trình nghiệp vụ thực sự có nhiều giai đoạn**. Không nên tiếp tục giấu toàn bộ trong `runEverything()` chỉ để hàm còn một dòng.

## 8. Phân biệt ba nguyên nhân thường bị nhầm

### 8.1. Một thuật toán dài nhưng cùng một mức trừu tượng

Thuật toán xử lý dữ liệu, parser hoặc phép tối ưu có thể dài và chứa nhiều nhánh phụ thuộc nhau. Nếu các bước đều thuộc một thuật toán với bất biến chung, tách thành quá nhiều hàm nhỏ đôi khi làm khó lần dấu biến.

**Cách chẩn đoán:** xem các đoạn có đầu vào/đầu ra độc lập không, có thể đặt tên theo pha thuật toán không, test có bảo vệ bất biến không. Độ dài là tín hiệu, chưa phải kết luận.

### 8.2. Nhiều bước trong một use case hợp lệ

Xác nhận đơn thường phải gọi kiểm tra, tính giá, thu tiền, ghi dữ liệu và phát event. Một hàm điều phối có trách nhiệm **sắp xếp quy trình**; đó không nhất thiết là nhiều “lý do thay đổi” độc lập.

**Cách chẩn đoán:** thử đổi một quy tắc tính giá. Nếu tầng điều phối không cần hiểu phép toán chi tiết, ranh giới đã rõ hơn. Nếu quy trình phụ thuộc thứ tự và bảo vệ invariant, giữ câu chuyện giao dịch ở nơi dễ nhìn thấy.

### 8.3. Nhiều trách nhiệm thực sự bị trộn

Một hàm vừa xử lý thanh toán, quyết định nội dung chiến dịch email, tính điểm trung thành và tạo báo cáo định dạng CSV có thể thay đổi vì các chủ thể khác nhau. Đây có thể liên hệ với **SRP**, và cần xem liệu đang tạo **Large Class** hay **Shotgun Surgery** khi một quy tắc phải sửa nhiều nơi.

**Cách chẩn đoán:** xác định người sở hữu quy tắc, lịch sử thay đổi cùng nhau, dữ liệu dùng chung và các caller. Sau đó mới cân nhắc `Extract Class`, policy riêng hoặc một cổng tích hợp.

## 9. Kỹ thuật refactoring: chọn theo vấn đề được chứng minh

| Vấn đề đã xác nhận | Kỹ thuật có thể cân nhắc | Điều kiện để áp dụng |
| --- | --- | --- |
| Chi tiết thuật toán chen giữa các bước quy trình | **Extract Function/Method** | Khối có hợp đồng đầu vào/đầu ra rõ, giữ nguyên lỗi và hiệu ứng |
| Điều kiện phức tạp che khuất quy tắc nghiệp vụ | **Decompose Conditional** hoặc hàm đặt tên cho predicate | Điều kiện có ý nghĩa ổn định; không đổi thứ tự/short-circuit làm khác hành vi |
| Nhiều biến tham số đi cùng một khái niệm | **Introduce Parameter Object** | Nhóm tham số có ý nghĩa, không chỉ bọc dữ liệu vô cớ |
| Cùng quy tắc bị lặp tại nhiều caller | **Extract Function/Policy** nếu cùng semantics | Đã kiểm chứng thời điểm hiệu lực, rounding và trường hợp lỗi |
| Hàm có trách nhiệm độc lập và state riêng | **Extract Class** hoặc đưa policy sang domain object | Có quyền sở hữu dữ liệu và lý do thay đổi rõ ràng |
| Hàm điều phối phụ thuộc chi tiết vendor | **Introduce Port/Adapter** | Nhu cầu tích hợp/kiểm thử có thật; hợp đồng port phản ánh ngôn ngữ nghiệp vụ |
| Nhiều bước có trạng thái dài hạn, retry và chờ ngoài | **Tách workflow/Process Manager**, nếu phù hợp | Có bằng chứng về quy trình bất đồng bộ, trạng thái và phục hồi |
| Độ dài hợp lý do thuật toán gắn kết | **Giữ nguyên hoặc chỉ cải thiện tên/test** | Tách thêm làm khó theo dõi bất biến hoặc không giảm rủi ro bảo trì |

`Extract Method` không phải mục tiêu cuối. Mỗi phép tách cần giữ được **ý nghĩa, hành vi, thứ tự quan sát và quyền sở hữu trạng thái**.

## 10. Test trước khi refactor: bảo vệ những gì dễ bị phá

Để biết việc tách hàm có an toàn hay không, cần xác nhận **hợp đồng hiện tại** và so với quy tắc nghiệp vụ đúng. Một **characterization test** ghi nhận hành vi hiện có, nhưng không mặc định rằng hành vi đó đã đúng; nếu phát hiện bug thì sửa bug nên được mô tả và kiểm thử như một thay đổi hành vi có chủ đích.

Bộ phép thử cho ví dụ checkout:

| Trường hợp | Điều cần quan sát | Test phù hợp |
| --- | --- | --- |
| Đơn hợp lệ với REGULAR/GOLD | Subtotal, chiết khấu, số phải trả đúng chính sách | Unit test tính tiền |
| Danh sách items rỗng | Lỗi `EMPTY_ORDER` đúng điểm hợp đồng | Unit/characterization |
| Đơn giá/số lượng không hợp lệ | Lỗi `INVALID_ITEM` hoặc `INVALID_AMOUNT` theo phạm vi đã chốt | Unit |
| Customer không tồn tại hoặc inactive | Không thu tiền, trả `CUSTOMER_NOT_ELIGIBLE` | Service-level test |
| Payment gateway từ chối | Không ghi nhận `PAID` sau khi bị từ chối | Integration/contract |
| Gateway timeout sau khả năng đã thu tiền | Retry không làm phát sinh khoản thu ngoài ý muốn | Integration với mô phỏng timeout/đối soát |
| Hai checkout song song cùng đơn | Giữ bất biến chống thu trùng và trạng thái nhất quán | Concurrency/integration |
| Lưu đơn hoặc phát event thất bại | Phục hồi hoặc đối soát theo thiết kế đã chốt | Integration/failure-path |

Riêng việc trích hàm tính subtotal có thể kiểm bằng bảng ca nhỏ:

```ts
// Minh họa pseudo-test; thay assert bằng công cụ test của dự án.
assertEqual(calculateSubtotalVnd([
  { sku: "A", unitPriceVnd: 25000, quantity: 2 },
  { sku: "B", unitPriceVnd: 10000, quantity: 3 }
]), 80000);

assertThrows(
  () => calculateSubtotalVnd([]),
  "EMPTY_ORDER"
);

assertThrows(
  () => calculateSubtotalVnd([
    { sku: "A", unitPriceVnd: 10000, quantity: 0 }
  ]),
  "INVALID_ITEM"
);
```

Đừng dùng một unit test tuần tự để khẳng định quy trình thanh toán an toàn khi có **concurrency, retry, network timeout**. Test phải phù hợp cấp độ rủi ro và cơ chế tương tác thực.

### Giữ thứ tự lỗi và side effect khi tách

Một refactoring chỉ thay cấu trúc phải cẩn thận với thứ tự:

- Nếu trước kia kiểm tra `customer.active` **trước** `items.length`, đổi thứ tự có thể thay lỗi caller nhìn thấy khi cả hai không hợp lệ.
- Nếu gọi `publish` trước khi ghi DB, consumer có thể thấy trạng thái chưa chốt; nếu đổi thứ tự trong lúc refactor, đó có thể là **thay đổi hành vi**, dù kết quả cuối nhiều lúc giống nhau.
- Nếu tách một đoạn sử dụng biến mutable, chuyển thời điểm đọc hoặc ghi biến có thể làm kết quả khác.
- Nếu di chuyển code qua `try/catch` hoặc thay lời gọi đồng bộ thành bất đồng bộ, cần giữ cách truyền lỗi và thứ tự quan sát.

Vì vậy, trước khi tách, nên ghi **đầu vào, đầu ra, side effect, loại lỗi và thứ tự** cho block dự kiến.

## 11. Dùng chỉ số để định vị rủi ro, không phán quyết tự động

Một số chỉ số hữu ích khi tìm Long Method:

- **Số dòng và số nhánh:** giúp khoanh vùng hàm cần đọc; không có ngưỡng phổ quát chứng minh mã phải tách.
- **Cyclomatic complexity:** số nhánh độc lập về luồng điều khiển; nhắc ta xem các trường hợp chưa test.
- **Cognitive complexity / độ lồng nhau:** ước lượng mức khó đọc khi có nhiều cấp `if`, `for` hoặc xử lý lỗi.
- **Số lượng thao tác side effect:** gọi DB, gateway, event, file, cache; cho biết cần phân tích failure path.
- **Fan-out và số caller:** số phụ thuộc và bên sử dụng; chỉ ra vùng ảnh hưởng khi thay đổi hợp đồng.
- **Change coupling / lỗi hồi quy:** nhiều file cùng thay đổi hoặc một hàm liên tục bị sửa lỗi; giúp kiểm tra trách nhiệm bị rải.

Đánh giá **định lượng và định tính cùng lúc**. Một hàm 70 dòng có ba bước thuần túy với tên rõ ràng và test tốt có thể dễ bảo trì hơn hàm 20 dòng chứa ba lời gọi hạ tầng không có cơ chế phục hồi. Chỉ số đưa ra **nơi cần hỏi tiếp**, không đưa ra refactoring thay con người.

## 12. Quy trình chẩn đoán và xử lý trong một pull request

Có thể áp dụng theo từng bước khi review một Long Method:

1. **Xác định khó khăn thật:** “Đổi chính sách chiết khấu phải chỉnh giữa hàm checkout và dễ làm hỏng thanh toán” cụ thể hơn “hàm dài 50 dòng”.
2. **Viết mục đích của hàm bằng một câu:** mô tả đầu vào, kết quả và các cam kết quan trọng.
3. **Đánh dấu mức trừu tượng:** đặt nhãn *quy trình*, *quy tắc*, *thuật toán*, *hạ tầng* trên các khối code; tìm chỗ chuyển mức khó hiểu.
4. **Liệt kê các bước nghiệp vụ:** ghi thứ tự, điều kiện, dữ liệu đi qua và hiệu ứng phụ.
5. **Phân biệt điều phối với trách nhiệm bị trộn:** xem ai sở hữu từng quy tắc và các lý do thay đổi có thực sự độc lập không.
6. **Đặt giả thuyết refactoring:** “Tách phép tính subtotal thành hàm thuần túy sẽ làm quy trình rõ hơn mà không đổi kết quả”.
7. **Ghi điều chưa biết:** hợp đồng lỗi, trường hợp biên, transaction, retry và caller/consumer; chỉ giải quyết trong phạm vi sửa.
8. **Khóa hành vi bằng test phù hợp:** ít nhất đường thành công, đầu vào lỗi và các đường tích hợp bị tác động.
9. **Tách một bước có thể kiểm chứng:** chạy test, đối chiếu thứ tự và side effect; tránh sửa chính sách nghiệp vụ đồng thời nếu không được yêu cầu.
10. **Đánh giá lại độ rõ của mã:** từ thân hàm mới có hiểu quy trình nhanh hơn không, ranh giới trách nhiệm có rõ hơn không, có thêm phụ thuộc vô ích không?

Nếu sau bước đầu vẫn còn vấn đề, chọn bước tiếp theo dựa trên bằng chứng mới. Không mặc định cần chia một hàm thành càng nhiều hàm nhỏ càng tốt.

### Bản ghi chẩn đoán gọn để review

```text
Hàm / use case: checkout(command)
Smell quan sát: chi tiết tính subtotal chen trong quy trình thanh toán
Mục tiêu thay đổi: giúp sửa/kiểm thử quy tắc tính giá độc lập
Các mức trừu tượng: kiểm tra → vòng lặp giá → policy → gateway → DB → event
Bất biến phải giữ: số tiền, mã lỗi, thứ tự side effect, idempotency đã xác minh
Điều chưa biết: hợp đồng gateway và phục hồi lỗi khi retry
Bước đề xuất: Extract Function calculateSubtotalVnd(items)
Test: subtotal, đầu vào lỗi; integration test giữ nguyên luồng checkout
Tiêu chí hoàn tất: cùng kết quả/lỗi; thân checkout dễ đọc theo bước nghiệp vụ
```

## 13. Bài tập tự luyện

Cho phương thức sau trong một ứng dụng học tập trực tuyến:

```ts
async function enrollStudent(studentId: string, courseId: string) {
  const student = await studentRepo.get(studentId);
  const course = await courseRepo.get(courseId);

  if (!student || !course || !course.open) {
    throw new Error("ENROLLMENT_NOT_ALLOWED");
  }

  const activeEnrollments = await enrollmentRepo.countActive(studentId);
  if (activeEnrollments >= 5) {
    throw new Error("LIMIT_REACHED");
  }

  let fee = course.baseFeeVnd;
  if (student.membership === "PREMIUM") {
    fee = Math.round(fee * 0.9);
  }
  if (course.category === "COMMUNITY") {
    fee = 0;
  }

  await paymentGateway.charge(studentId, fee);
  await enrollmentRepo.create({ studentId, courseId, feeVnd: fee });
  await mailer.sendEnrollmentNotice(student.email, course.title);

  return { studentId, courseId, feeVnd: fee };
}
```

Hãy tự trả lời:

1. Những **mức trừu tượng** nào xuất hiện trong cùng hàm? Đánh dấu từng nhóm lệnh.
2. Liệt kê các **bước nghiệp vụ** theo đúng thứ tự và chỉ ra nơi có side effect.
3. Có thể đặt tên hàm trích xuất nào cho quy tắc giới hạn ghi danh và tính học phí? Mỗi hàm cần những dữ liệu gì?
4. Vì sao không nên tách ngay `charge()`, `create()` và `sendEnrollmentNotice()` thành ba bước tùy ý mà chưa kiểm tra xử lý lỗi?
5. Nếu `COMMUNITY` và `PREMIUM` cùng áp dụng, kết quả hiện tại là bao nhiêu? Nếu đổi thứ tự hai nhánh, hành vi có thay đổi không?
6. Đề xuất ba phép thử khóa hành vi trước refactoring và một câu hỏi chưa biết cần xác minh với nghiệp vụ.

### Gợi ý đối chiếu

- **Quy trình:** tải dữ liệu, xác nhận điều kiện, tính phí, thu tiền, tạo enrollment, gửi thông báo. **Quy tắc:** giới hạn tối đa năm khóa đang học, giảm 10% cho PREMIUM, miễn phí cho COMMUNITY. **Hạ tầng:** repository, gateway, mailer.
- Có thể cân nhắc một hàm `calculateEnrollmentFeeVnd(student, course)` **thuần túy** để làm rõ chính sách; chỉ tách kiểm tra giới hạn nếu có hợp đồng rõ và biết nguồn dữ liệu `countActive`.
- Với code hiện tại, `COMMUNITY` được xét **sau** PREMIUM nên phí cuối bằng `0`; nếu đảo thứ tự thì PREMIUM có thể áp giảm trên phí bằng `0` và kết quả vẫn `0` trong ví dụ này, nhưng không được suy diễn mọi quy tắc đều hoán đổi được. Nếu sau này ưu đãi dùng mức trừ cố định, thứ tự có thể quan trọng.
- Cần xác minh điều kiện đồng thời: hai yêu cầu ghi danh có thể cùng thấy `countActive < 5` rồi tạo vượt giới hạn không? Việc thu tiền thành công nhưng tạo enrollment hoặc gửi email thất bại được xử lý thế nào?
- Test điển hình: đạt giới hạn thì không thu tiền; PREMIUM trên khóa có phí thì ra số tiền đúng; COMMUNITY miễn phí theo chính sách. Kèm test tích hợp cho failure path khi sửa các bước có I/O.

Không bắt buộc tách toàn bộ hàm; điều quan trọng là **lý giải được mức trừu tượng, ranh giới và bất biến** trước khi thay đổi.

## 14. Ghi nhớ

Một Long Method đáng điều tra khi người đọc phải **luân phiên giữa câu chuyện nghiệp vụ và các chi tiết thấp**, hoặc khi nhiều bước có trạng thái, side effect, lý do thay đổi độc lập bị chồng lẫn. Hãy phân biệt **quy trình hợp lệ có nhiều bước** với **trách nhiệm bị trộn**.

Khi refactoring, hãy bắt đầu bằng câu hỏi: **“Hàm này đang kể câu chuyện ở mức nào, chi tiết nào làm gián đoạn câu chuyện, và việc tách sẽ giữ nguyên hợp đồng ra sao?”** Sau đó chọn ranh giới nhỏ nhất có ý nghĩa, kiểm chứng bằng test và các chỉ số liên quan. Mục tiêu là **mã dễ hiểu, dễ thay đổi và an toàn hơn**, không phải chỉ làm hàm ngắn đi.
