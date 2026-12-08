# Xác định phạm vi hành vi, trạng thái và các bên gọi liên quan

## Mục tiêu học tập

Khi gặp một đoạn mã dài, lớp có quá nhiều trách nhiệm hoặc nhiều nơi cùng sửa một quy tắc nghiệp vụ, phản xạ đầu tiên thường là tách hàm, tách lớp hoặc chuyển mã sang một đối tượng khác. Tuy nhiên, **code smell là dấu hiệu cần điều tra, không phải bằng chứng rằng một cấu trúc cụ thể chắc chắn sai**. Trước khi refactoring, cần hiểu đoạn mã đang bảo vệ hành vi nào, dựa vào trạng thái nào và có những bên gọi nào phụ thuộc vào nó.

Sau bài học, bạn có thể:

- Phác họa **ranh giới hành vi**: đầu vào, đầu ra, hiệu ứng phụ, quy tắc nghiệp vụ và các nhánh lỗi.
- Nhận diện **ranh giới trạng thái**: dữ liệu cục bộ, dữ liệu lưu trữ lâu dài, trạng thái dùng chung và trạng thái tại hệ thống bên ngoài.
- Truy vết **các bên gọi (callers)** trực tiếp, gián tiếp, đồng bộ và bất đồng bộ, cùng những hợp đồng mà chúng đang dựa vào.
- Xác định vùng ảnh hưởng của một thay đổi và chọn các phép thử cần khóa hành vi trước khi sửa.
- Dùng bằng chứng từ mã nguồn, lịch sử sửa đổi, test và chỉ số để quyết định có nên refactoring và nên tách ở đâu.

Bài học thuộc chương **Tư duy chẩn đoán** trong chủ đề nhận diện code smell: **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**. Mục tiêu là đánh giá khả năng bảo trì và phân chia trách nhiệm trong bối cảnh thật, thay vì áp dụng máy móc một kỹ thuật refactoring.

## 1. “Phạm vi” không chỉ là số dòng của một hàm

Giả sử một phương thức `confirmOrder()` dài 90 dòng. Nếu chỉ nhìn vào độ dài, ta có thể đề xuất `Extract Method` ngay. Nhưng 90 dòng đó có thể chứa các phần có quan hệ rất khác nhau:

1. Tính tổng tiền và chiết khấu.
2. Kiểm tra đơn hàng có thể chuyển sang trạng thái đã thanh toán hay không.
3. Gọi cổng thanh toán bên ngoài.
4. Ghi trạng thái đơn hàng vào cơ sở dữ liệu.
5. Phát sự kiện để các hệ thống khác xử lý.

Một thay đổi ở công thức chiết khấu có phạm vi khác hẳn thay đổi ở quy tắc chống thu tiền trùng. Nếu tách sai ranh giới, mã trông ngắn hơn nhưng tính đúng đắn và mức độ phụ thuộc giữa các thành phần có thể xấu đi.

Có thể nhìn phạm vi chẩn đoán qua ba câu hỏi:

| Góc nhìn | Câu hỏi cần trả lời | Bằng chứng nên tìm |
| --- | --- | --- |
| **Hành vi** | Chức năng cam kết điều gì ở cả trường hợp thành công và thất bại? | Điều kiện, giá trị trả về, exception, kết quả nghiệp vụ, log, sự kiện, test |
| **Trạng thái** | Dữ liệu nào được đọc hoặc thay đổi; ai sở hữu; tồn tại trong bao lâu? | Biến, field, bảng dữ liệu, cache, transaction, API bên ngoài |
| **Bên gọi** | Ai kích hoạt chức năng; ai nhận kết quả; ai phụ thuộc vào hiệu ứng phụ? | Call sites, route, job, consumer sự kiện, tích hợp, test |

**Đơn vị phân tích là một hành vi hoặc một thay đổi nghiệp vụ**, không nhất thiết trùng với một hàm, lớp hoặc thư mục.

## 2. Xác định phạm vi hành vi: quan sát cả kết quả lẫn tác động

Bắt đầu bằng một phát biểu có thể kiểm chứng. Ví dụ: “Xác nhận thanh toán cho một đơn hàng hợp lệ, chỉ thu tiền một lần và công bố kết quả cho các hệ thống liên quan”. Phát biểu này rõ hơn “xử lý đơn hàng”, vì nó chứa điều kiện và bất biến cần giữ.

Với mỗi hành vi, ghi lại:

- **Điểm kích hoạt:** API, nút giao diện, tác vụ theo lịch, message, webhook hoặc một lời gọi nội bộ.
- **Tiền điều kiện:** đơn tồn tại, số tiền hợp lệ, người dùng có quyền, trạng thái cho phép chuyển tiếp.
- **Đầu ra quan sát được:** response, kiểu dữ liệu, mã lỗi và ý nghĩa nghiệp vụ; chú ý cả giá trị mà caller đang mặc định dựa vào.
- **Hiệu ứng phụ:** lưu dữ liệu, trừ tồn kho, gửi email, gọi thanh toán, phát event.
- **Đường lỗi và phục hồi:** timeout, dữ liệu trùng, retry, rollback hoặc bù trừ, nhận message lệch thứ tự.
- **Bất biến:** những điều phải đúng sau mọi đường thực thi, chẳng hạn “không thu tiền hai lần cho cùng yêu cầu thanh toán”.

Một ví dụ rút gọn bằng TypeScript:

```ts
// Mã minh họa hiện trạng cần chẩn đoán, KHÔNG phải thiết kế đủ an toàn
async function confirmOrder(orderId: string) {
  const order = await orderRepo.get(orderId);
  if (!order) throw new Error("ORDER_NOT_FOUND");
  if (order.status === "PAID") return { status: "PAID" };

  const subtotalVnd = order.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  const discountVnd = Math.min(order.coupon.discountVnd, subtotalVnd);
  const payableVnd = subtotalVnd - discountVnd;

  await paymentGateway.charge(order.customerId, payableVnd);
  order.status = "PAID";
  order.paidAmountVnd = payableVnd;
  await orderRepo.save(order);
  await eventBus.publish({ type: "OrderPaid", orderId });

  return { status: order.status, paidAmountVnd: payableVnd };
}
```

Đọc mã trên, ta thấy một khả năng **Long Method** hoặc trách nhiệm bị trộn: tính tiền, quyết định chuyển trạng thái, điều phối thanh toán và công bố kết quả cùng nằm một chỗ. Nhưng cũng thấy các câu hỏi quan trọng hơn độ dài:

- Hai yêu cầu song song cùng thấy `status !== "PAID"` có thể cùng gọi `charge()` không?
- Nếu `charge()` thành công nhưng `save()` thất bại, lần retry có thu tiền lần nữa không?
- Nếu `publish()` thất bại, consumer có bao giờ biết đơn đã thanh toán không?
- Nếu coupon không tồn tại, quy tắc chiết khấu thực tế là gì?
- Caller có đang phụ thuộc vào chuỗi `"PAID"`, mã lỗi hay thứ tự phát event không?

Đây là **các giả thuyết cần kiểm chứng**, không phải kết luận rằng lỗi chắc chắn đã xảy ra. Mã mẫu chưa thể hiện transaction, idempotency, outbox hoặc các cơ chế có thể nằm ở tầng khác. Không sửa thuật toán chỉ dựa trên một đoạn trích.

### Phân biệt hợp đồng hiển thị và hợp đồng ngầm

Một chữ ký hàm cho biết tham số và kiểu trả về, nhưng không diễn tả hết hợp đồng thực tế. Một caller có thể mặc định rằng:

- Lỗi `ORDER_NOT_FOUND` tương ứng với HTTP 404.
- Gọi lại `confirmOrder()` sau thành công không phát thêm sự kiện.
- Dữ liệu đơn hàng đã được lưu trước khi sự kiện `OrderPaid` xuất hiện.
- Thời gian trả về đủ ngắn để phục vụ request HTTP.

Các giả định này cần được ghi nhận hoặc kiểm chứng bằng test/tài liệu/caller. Refactoring “không đổi chữ ký” vẫn có thể phá vỡ hành vi nếu thay đổi một trong những cam kết đó.

## 3. Xác định phạm vi trạng thái: dữ liệu sống ở đâu, ai được phép đổi?

Không phải mọi dữ liệu xuất hiện trong một phương thức đều thuộc quyền sở hữu của phương thức đó. Khi đọc mã, phân loại trạng thái:

| Loại trạng thái | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| **Cục bộ, dẫn xuất** | `subtotalVnd`, `payableVnd` | Có đầu vào đầy đủ để tính lại không? Có hiệu ứng phụ nào bị ẩn không? |
| **Đối tượng nghiệp vụ** | `order.status`, `order.paidAmountVnd` | Ai kiểm soát chuyển trạng thái? Có bất biến cấp đối tượng không? |
| **Lưu trữ lâu dài** | Bản ghi order trong database | Transaction, phiên bản, khóa đồng thời, nhất quán giữa nhiều bản ghi |
| **Dùng chung hoặc lưu đệm** | Cache trạng thái đơn, khóa chống retry | Ai cập nhật, thời hạn hiệu lực, nguy cơ dữ liệu cũ |
| **Bên ngoài hệ thống** | Giao dịch ở payment gateway | Idempotency key, kết quả không chắc chắn khi timeout, cơ chế đối soát |
| **Bất đồng bộ** | Message `OrderPaid` trong hàng đợi | Giao nhận ít nhất một lần, xử lý trùng, thứ tự, eventual consistency |

Đặc biệt chú ý **điểm chuyển chủ sở hữu**. Ví dụ, giá trị tiền phải trả có thể được tính thuần túy từ các dòng hàng; nhưng việc “đã thanh toán” cần thỏa thuận giữa trạng thái đơn hàng nội bộ và giao dịch ở nhà cung cấp thanh toán. Tách phần tính tiền thường dễ hơn tách phần đồng bộ hai trạng thái này.

Một bảng trạng thái có thể giúp thấy bất biến:

| Trạng thái hiện tại | Sự kiện/điều kiện | Trạng thái tiếp theo | Điều cần bảo đảm |
| --- | --- | --- | --- |
| `PENDING` | Xác nhận hợp lệ và thanh toán thành công | `PAID` | Số tiền đúng, có dấu vết giao dịch, không thu lặp |
| `PENDING` | Thanh toán thất bại xác định | `PENDING` hoặc `FAILED` theo quy tắc | Không báo đã thanh toán |
| `PAID` | Yêu cầu gửi lại | `PAID` | Không tạo khoản thu thứ hai |
| Bất kỳ | Timeout, kết quả gateway chưa rõ | Theo quy trình đối soát | Không suy diễn thất bại rồi tự động thu lại |

Trạng thái thực tế và tên các bước có thể khác nhau tùy hệ thống; mục tiêu của bảng là làm rõ **quy tắc chuyển trạng thái phải được kiểm chứng trước khi thay đổi mã**.

## 4. Xác định các bên gọi: đi cả chiều vào lẫn chiều ra

Đọc một hàm đơn lẻ chỉ cho biết phần mã ngay trước mắt. Cần tạo **bản đồ phụ thuộc** theo hai hướng:

- **Inbound (ai gọi vào):** controller, service khác, scheduled job, event consumer, script vận hành, webhook handler, test, thư viện qua callback.
- **Outbound (hàm gọi ra):** repository, gateway, bộ phát sự kiện, cache, logger, các helper dùng chung.
- **Bên chịu tác động gián tiếp:** consumer của event, dashboard đọc bảng dữ liệu, hệ thống tính doanh thu, tác vụ đối soát.

Sơ đồ của tình huống ví dụ:

```mermaid
flowchart LR
    API["Checkout API"] --> S["confirmOrder"]
    JOB["Retry payment job"] --> S
    S --> REPO["Order repository"]
    S --> PAY["Payment gateway"]
    S --> BUS["Event bus"]
    BUS --> NOTIFY["Notification consumer"]
    BUS --> REPORT["Reporting consumer"]
```

Các nút và cạnh trong sơ đồ chỉ là **giả định minh họa**. Trong codebase thực tế phải xác nhận sự tồn tại của từng caller và consumer.

### Cách truy vết có kiểm soát

1. Dùng tính năng tìm tham chiếu của IDE và tìm kiếm tên hàm, interface, route, event name, message topic.
2. Đọc từng call site để biết tham số truyền vào, nhánh xử lý kết quả và kỳ vọng về lỗi.
3. Tìm các đường gọi không hiện rõ trong call graph tĩnh: dependency injection, reflection, plugin, cấu hình route, scheduler, dynamic dispatch và subscription.
4. Dò luồng bất đồng bộ theo **tên event, schema, consumer và correlation ID**, không chỉ theo tên hàm.
5. Đối chiếu test, lịch sử thay đổi, log/trace và tài liệu hợp đồng khi còn nghi vấn.
6. Ghi độ tin cậy cho từng quan hệ: **đã xác nhận**, **suy đoán cần kiểm chứng**, hoặc **chưa biết**.

Tìm kiếm không có kết quả **không chứng minh một API hoặc event không còn được sử dụng**; có thể còn client ngoài kho mã, tác vụ triển khai riêng hoặc consumer ở repository khác.

### Từ bản đồ gọi đến phạm vi thay đổi

Giả sử `calculatePayableAmount()` chỉ được gọi bên trong `confirmOrder()` và không có hiệu ứng phụ: việc trích xuất thường có vùng ảnh hưởng nhỏ, dễ kiểm thử độc lập. Ngược lại, đổi tên hoặc thời điểm phát `OrderPaid` có thể ảnh hưởng nhiều consumer nằm ngoài module. **Số lượng caller ít không đồng nghĩa rủi ro thấp** nếu caller đó là một tích hợp quan trọng.

## 5. Bản ghi chẩn đoán cho một thay đổi cụ thể

Hãy đặt câu hỏi thay đổi thực tế: **“Quy tắc coupon mới không được làm tổng tiền âm; nên refactoring đoạn nào?”**

Từ ví dụ, có thể lập bảng ngắn:

| Thành phần | Phạm vi hiện thấy | Câu hỏi còn mở | Bằng chứng để chốt |
| --- | --- | --- | --- |
| Tính tiền | Dòng hàng, giá, số lượng, chiết khấu | Coupon có giới hạn, điều kiện sử dụng, thứ tự áp dụng thuế/phí không? | Quy tắc nghiệp vụ, unit test, ví dụ hóa đơn |
| Chuyển trạng thái | `PENDING` → `PAID` | Có trạng thái trung gian không? Ai bảo vệ cập nhật đồng thời? | Model, migration, luồng cập nhật, integration test |
| Thanh toán | Gọi `charge()` | Idempotency nằm ở đâu? Timeout được đối soát thế nào? | Adapter gateway, hợp đồng API, trace |
| Phát event | `OrderPaid` | Event có yêu cầu phát đúng một lần về mặt hiệu ứng nghiệp vụ không? | Producer, consumer, outbox, test |
| Callers | Checkout API và retry job *giả định* | Ngoài hai đường này còn nơi gọi nào? | Find references, scheduler config, runtime trace |

Sau khi xác nhận logic tính tiền thực sự thuần túy và thống nhất giữa các caller, có thể tách hàm với dữ liệu đầu vào rõ ràng:

```ts
type PriceLine = {
  unitPriceVnd: number;
  quantity: number;
};

function calculatePayableVnd(
  lines: readonly PriceLine[],
  discountVnd: number
): number {
  const subtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return subtotalVnd - Math.min(discountVnd, subtotalVnd);
}
```

Hàm trên minh họa điểm tách **chỉ khi** tiền tệ được biểu diễn bằng số nguyên VND, đầu vào đã được kiểm tra hợp lệ và chính sách coupon cho phép giảm tối đa bằng subtotal. Nếu cần kiểm tra giá âm, số lượng không hợp lệ, giới hạn số nguyên, thuế hoặc phí vận chuyển, phải bổ sung quy tắc theo hợp đồng thực tế. Không mặc nhiên xem ví dụ là đủ cho sản phẩm.

Lợi ích của ranh giới này là phần tính toán có thể kiểm thử bằng đầu vào/đầu ra. Việc gọi gateway, lưu trạng thái và phát event vẫn cần được xem là một luồng nghiệp vụ có các bất biến nhất quán riêng; tách nó thành nhiều helper mà chưa hiểu failure path không tự động cải thiện thiết kế.

## 6. Dùng phạm vi để giải thích các code smell

Cùng một dấu hiệu bề mặt có thể dẫn đến quyết định rất khác khi hiểu hành vi, trạng thái và caller.

| Code smell | Dấu hiệu nên điều tra | Phạm vi cần xác minh | Hướng refactoring *có điều kiện* |
| --- | --- | --- | --- |
| **Long Method** | Một hàm gồm tính toán, xác thực, lưu trữ, điều phối | Các bước có chung bất biến, thứ tự và xử lý lỗi không? | `Extract Function` cho phần thuần túy; tách orchestration khi rõ giao dịch |
| **Large Class** | Một lớp quản lý pricing, payment, notification | Nhóm field nào luôn thay đổi cùng nhau; caller cần phần nào? | `Extract Class` theo trách nhiệm và quyền sở hữu trạng thái |
| **Duplicate Code** | Cùng công thức xuất hiện ở API và batch job | Hai nơi có thật sự cùng ý nghĩa, cùng cách làm tròn và nhánh lỗi? | Gom logic dùng chung nếu hợp đồng trùng; giữ riêng nếu ngữ nghĩa khác |
| **Feature Envy** | Hàm liên tục đọc field và quyết định dựa trên đối tượng khác | Đối tượng nào sở hữu dữ liệu và bất biến; có bị ràng buộc với I/O không? | `Move Method` hoặc tạo domain operation ở đúng nơi sở hữu quy tắc |
| **Shotgun Surgery** | Mỗi lần đổi coupon phải sửa controller, job, service, consumer | Quy tắc bị rải ở đâu; phiên bản dữ liệu và tương thích tích hợp ra sao? | Tập trung quyết định nghiệp vụ, thay dần caller, giữ hợp đồng chuyển tiếp |

**Ví dụ phân biệt Duplicate Code:** Một công thức giảm giá giống nhau ở checkout và hoàn tiền có thể có quy tắc làm tròn hoặc thời điểm tính thuế khác nhau. Gom chung chỉ vì hai khối mã giống hệt là nguy hiểm nếu hai hành vi không có cùng hợp đồng.

**Ví dụ phân biệt Feature Envy:** Một hàm đọc nhiều field của `Order` có thể đang xử lý một quy tắc mà `Order` phải bảo vệ. Tuy nhiên, thao tác mạng với payment gateway thường thuộc tầng điều phối, không nên bị di chuyển vào entity chỉ để giảm số lần truy cập field.

## 7. Khóa hành vi bằng test và chỉ số trước khi sửa

Đầu tiên, tạo hoặc bổ sung **characterization test** để mô tả hành vi hiện có, đồng thời đối chiếu hành vi đó với yêu cầu nghiệp vụ. Test ghi nhận hiện trạng không có nghĩa hiện trạng luôn đúng; nếu phát hiện lỗi, cần xác định kỳ vọng chuẩn trước khi thay đổi.

Với ví dụ xác nhận đơn hàng:

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Hai dòng hàng có giá và số lượng cụ thể | Tổng tiền theo đúng đơn vị và công thức đã thỏa thuận |
| Chiết khấu lớn hơn subtotal | Số phải trả bằng 0 nếu đây là quy tắc thực tế |
| Đơn đã `PAID` được gọi lại | Không có lần thu tiền bổ sung |
| Gateway từ chối thanh toán | Không báo đơn đã `PAID` |
| Gateway timeout sau khi có thể đã thu tiền | Có cơ chế kiểm tra kết quả trước khi retry |
| Hai request đồng thời cho cùng đơn | Không phát sinh hai khoản thu do race condition |
| Lưu đơn hoặc phát event thất bại | Hành vi phục hồi bảo toàn bất biến theo thiết kế |

Một số trường hợp cần unit test cho phần tính tiền; các ca đồng thời, timeout, retry, database và event thường đòi hỏi integration/contract test hoặc test với fake có mô phỏng failure. Không suy ra khả năng chống race chỉ từ một unit test chạy tuần tự.

Các chỉ số giúp **ưu tiên nơi điều tra**, không đóng vai trò ngưỡng tự động để “bắt buộc refactor”:

- **Độ phức tạp điều khiển:** số nhánh và đường chạy khó phủ bằng test.
- **Fan-in và fan-out:** có bao nhiêu nơi gọi vào và bao nhiêu phụ thuộc gọi ra, tính cả các tích hợp cần xác minh.
- **Thay đổi cùng nhau (change coupling):** những file thường cùng sửa vì một thay đổi quy tắc.
- **Tần suất sửa và lỗi hồi quy:** nơi nào thường phải chạm vào và lỗi phát sinh sau đó.
- **Độ phủ theo hành vi quan trọng:** có test bảo vệ đường lỗi, retry, concurrency và hợp đồng tích hợp không?

Một hàm ngắn nhưng phục vụ nhiều hệ thống bên ngoài có thể rủi ro hơn một hàm dài thuần túy với đầu vào/đầu ra xác định.

## 8. Quy trình thực hành khi nhận một code smell

Áp dụng quy trình sau cho **một yêu cầu thay đổi cụ thể**:

1. **Chốt hành vi cần bảo toàn.** Viết một câu về đầu ra/hiệu ứng và các bất biến; phân biệt yêu cầu mới với hành vi đang có.
2. **Khoanh đường thực thi.** Tìm điểm kích hoạt, những nhánh chạy chính, ngoại lệ, retry và nơi ghi/phát kết quả.
3. **Vẽ sơ đồ trạng thái.** Ghi từng nơi lưu dữ liệu, chủ sở hữu, thời điểm cập nhật, ranh giới transaction và trạng thái bên ngoài.
4. **Truy caller và consumer.** Duyệt cả tham chiếu tĩnh và luồng cấu hình/bất đồng bộ; đánh dấu điều đã xác nhận và chỗ chưa chắc.
5. **Ước lượng vùng ảnh hưởng.** Nêu phần cần đổi, phần có thể ảnh hưởng dù không sửa và các hợp đồng công khai phải giữ.
6. **Thiết lập bằng chứng.** Chọn test theo các bất biến, quan sát runtime khi cần, xem lịch sử thay đổi và chỉ số rủi ro.
7. **Chọn ranh giới refactoring nhỏ nhất có ý nghĩa.** Ưu tiên tách phần có trách nhiệm và đầu vào/đầu ra rõ; thực hiện theo bước nhỏ, chạy test sau mỗi bước.
8. **Đánh giá lại kết quả.** Kiểm tra hành vi, caller, state transition và sự đơn giản khi thay đổi quy tắc tiếp theo, không chỉ số dòng giảm được.

Có thể dùng mẫu ghi chú ngắn ngay trong ticket hoặc pull request:

```text
Yêu cầu: Thay đổi quy tắc coupon tại checkout
Hành vi cần giữ: Không tính số tiền âm; retry không thu lặp
State liên quan: Order.status, paidAmountVnd, gateway transaction
Caller đã xác nhận: <ghi danh sách sau khi tra cứu>
Consumer gián tiếp: <ghi event/topic và nơi nhận>
Vùng ảnh hưởng: <logic, file, API/event có liên quan>
Chỗ chưa rõ: <idempotency, transaction, rollback, ...>
Bằng chứng: <test, trace, hợp đồng, thay đổi gần đây>
Phương án: <ranh giới tách, bước triển khai, cách kiểm chứng>
```

### Những sai lầm thường gặp

- **Bắt đầu bằng công cụ refactor:** làm đẹp cấu trúc trước khi biết hợp đồng nghiệp vụ, dẫn tới thay đổi thứ tự hiệu ứng phụ.
- **Chỉ nhìn người gọi trực tiếp:** bỏ qua cron job, callback, webhook, consumer hoặc client ngoài repository.
- **Cho rằng state chỉ nằm trong class:** bỏ sót cache, DB, queue và trạng thái đã ghi ở dịch vụ bên ngoài.
- **Gộp mã trùng mà không so ngữ nghĩa:** khiến hai quy tắc nghiệp vụ khác nhau bị buộc chung một cách triển khai.
- **Đánh đồng test xanh với thay đổi an toàn:** test có thể chưa phủ retry, lỗi từng phần hoặc cạnh tranh đồng thời.
- **Xem metric như phán quyết:** nhiều dòng, nhiều nhánh hoặc fan-out cao chỉ cung cấp tín hiệu để điều tra sâu hơn.

## 9. Tự kiểm tra hiểu biết

Cho tình huống: Quy tắc “khách hàng VIP được giảm phí giao hàng” đang nằm trong `CheckoutService`, `InvoiceBatchJob` và `ShippingQuoteHandler`. Mỗi nơi đọc thông tin VIP từ nguồn khác nhau. Một đề xuất cho rằng chỉ cần tạo hàm chung `isVip()`.

Hãy thử trả lời trước khi xem gợi ý:

1. Cần ghi lại **những hành vi nào** của ba luồng, kể cả thời điểm tính phí và trường hợp dữ liệu VIP thay đổi?
2. Thông tin VIP được **lưu ở đâu**, ai sở hữu nguồn chuẩn và có thể bị cache cũ không?
3. Những **caller và consumer** nào phụ thuộc vào kết quả tính phí hoặc hóa đơn đã lập?
4. Điều kiện gì phải đúng thì mới an toàn khi gom ba cách kiểm tra VIP vào một hàm chung?
5. Test nào chứng minh không đổi sai phí giao hàng ở request tức thời và job xử lý lại?

**Gợi ý đối chiếu:** Cần phân biệt “báo giá hiện tại” với “hóa đơn chốt tại thời điểm đặt hàng”. Nếu một job cần dữ liệu VIP lịch sử nhưng request mới dùng dữ liệu VIP hiện tại, thì cùng tên `isVip()` chưa chắc đồng nghĩa cùng quy tắc. Phải xác nhận nguồn trạng thái và mốc thời gian, rồi mới quyết định trích xuất hàm, tạo chính sách nghiệp vụ chung hay giữ hai cách tính riêng biệt.

---

**Ghi nhớ:** Chẩn đoán code smell bắt đầu bằng câu hỏi **“hành vi nào, trạng thái nào, ai phụ thuộc?”**. Bản đồ ba yếu tố này cho thấy phạm vi ảnh hưởng thực tế, chỉ ra nơi cần test và giúp lựa chọn refactoring dựa trên trách nhiệm cùng bất biến nghiệp vụ.
