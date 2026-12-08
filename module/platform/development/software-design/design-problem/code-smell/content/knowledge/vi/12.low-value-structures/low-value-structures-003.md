# Phát hiện lớp chỉ còn vai trò cũ sau nhiều lần tái cấu trúc

Sau nhiều đợt refactoring, một lớp từng giữ vai trò quan trọng có thể trở thành **lớp còn sót lại từ thiết kế cũ**: các quyết định nghiệp vụ đã được chuyển sang những thành phần mới, trong khi lớp cũ chỉ giữ tên, chuyển tiếp lời gọi hoặc tồn tại vì “trước giờ vẫn có nó”. Người đọc mã dễ tưởng đây vẫn là nơi sở hữu nghiệp vụ. Người bảo trì phải đi qua thêm một tầng để tìm logic thật; đôi khi phải sửa cả hai tầng cho một yêu cầu nhỏ.

Tuy nhiên, **lớp có ít dòng hoặc chỉ chuyển tiếp không tự động là cấu trúc thừa**. Một facade bảo vệ API ổn định, một adapter chuyển đổi hợp đồng bên ngoài, hay một lớp điều phối ranh giới giao dịch có thể rất mỏng nhưng vẫn mang trách nhiệm thiết kế rõ ràng. Để xử lý đúng, cần trả lời: *lớp này còn đang bảo vệ hợp đồng, bất biến hoặc sự thay đổi nào không; nếu loại bỏ, hành vi và người sử dụng nào sẽ bị ảnh hưởng?*

Bài học thuộc chương **Cấu trúc ít giá trị** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ phân tích dấu hiệu lớp giữ vai trò cũ sau nhiều lần tái cấu trúc, kiểm chứng bằng ngữ cảnh sử dụng, test và chỉ số, rồi cân nhắc các kỹ thuật như **Remove Middle Man, Inline Class, Collapse Hierarchy** hoặc giữ một lớp tương thích có thời hạn. Đây cũng là cơ hội liên hệ với các code smell **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** để tránh xử lý máy móc.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **vai trò ban đầu**, **hành vi thực tế hiện tại** và **hợp đồng mà lớp còn phải bảo vệ**.
- Nhận biết dấu hiệu một lớp chỉ còn làm trung gian, giữ tên cũ hoặc duy trì những phương thức chuyển tiếp sau nhiều vòng refactoring.
- Phân biệt một lớp ít giá trị với **facade, adapter, decorator, orchestration layer** hoặc ranh giới bảo mật/giao dịch có chủ đích.
- Đọc **caller, dependency injection, route, event, job, reflection và dữ liệu lưu trữ** trước khi kết luận một lớp không còn được sử dụng.
- Dùng test, lịch sử thay đổi và chỉ số như tỷ lệ phương thức chuyển tiếp, fan-in, churn, coverage như **bằng chứng hỗ trợ**, không phải phán quyết.
- Lựa chọn giữ, đổi tên, di chuyển phương thức, loại bỏ lớp hay chuyển dần API theo mức độ rủi ro.
- Đề xuất một kế hoạch có kiểm thử, tương thích và cơ chế rollback cho các lớp còn phục vụ consumer cũ.

## 2. “Vai trò cũ” nghĩa là gì?

Một lớp có **vai trò cũ** khi tên gọi, vị trí trong kiến trúc hoặc những trách nhiệm mà người đọc mặc định gán cho nó **không còn phản ánh nơi quyết định thực sự đang nằm**. Điều này thường xuất hiện theo chuỗi:

1. Ban đầu lớp tập trung nhiều chức năng vì hệ thống còn nhỏ.
2. Theo thời gian, lớp phát triển thành **Large Class** với nhiều lý do thay đổi.
3. Nhóm lần lượt trích xuất policy, gateway, repository và các use case riêng để cải thiện thiết kế.
4. Caller vẫn tiếp tục gọi qua lớp ban đầu nhằm giảm xáo trộn hoặc vì chưa có kế hoạch chuyển đổi.
5. Cuối cùng, lớp có thể chỉ còn các lệnh ủy quyền và tài liệu mô tả trách nhiệm cũ.

Vì sao điều đó đáng quan tâm?

- Người sửa chính sách đi tìm trong **lớp cũ**, trong khi logic thật ở nơi khác.
- Một lời gọi đi qua nhiều bước chuyển tiếp vô nghĩa, làm tăng chi phí đọc và debug.
- Những dependency không còn cần thiết vẫn tồn tại, khiến cấu hình và test phức tạp.
- Mỗi thay đổi API có thể buộc cập nhật lớp trung gian và nơi triển khai thật.
- Tên lớp và tài liệu cũ làm sai nhận thức về **chủ sở hữu nghiệp vụ**.

Nhưng có một ranh giới cần nhớ:

> **Trách nhiệm không đo bằng số dòng.** Nếu lớp đang bảo vệ một hợp đồng công khai, cô lập hệ thống bên ngoài hoặc điều phối các bất biến quan trọng, việc chỉ có vài phương thức ủy quyền vẫn có thể là hợp lý.

## 3. Phân biệt cấu trúc thừa với cấu trúc mỏng có giá trị

| Cấu trúc quan sát được | Có thể đang làm gì? | Cách kiểm chứng giá trị |
| --- | --- | --- |
| **Middle Man ít giá trị** | Gần như chỉ gọi phương thức cùng tên của thành phần khác | Có quyết định, chuyển đổi hoặc hợp đồng nào ở tầng này không? |
| **Lazy Class** | Có rất ít hành vi và gần như không còn lý do tồn tại riêng | Việc giữ lớp có làm dễ hiểu trách nhiệm hơn không? |
| **Facade** | Cung cấp một điểm vào ổn định cho hệ thống bên dưới | Có consumer thật sự dựa vào API ổn định hoặc giảm độ phức tạp không? |
| **Adapter** | Chuyển hợp đồng, kiểu dữ liệu, lỗi hoặc ngữ nghĩa giữa hai hệ thống | Nếu bỏ lớp, chi tiết bên ngoài có rò vào nghiệp vụ không? |
| **Decorator** | Bổ sung cache, quyền truy cập, metric, retry hoặc kiểm soát giao dịch | Các đặc tính đó có được test và cần giữ không? |
| **Orchestrator** | Giữ thứ tự bước, điều kiện thành công, rollback, idempotency | Có bất biến hoặc luồng lỗi cần bảo vệ ở đây không? |
| **Compatibility shim** | Giữ API cũ để consumer chuyển đổi theo giai đoạn | Ai đang sử dụng, thời hạn hỗ trợ và kế hoạch loại bỏ là gì? |
| **Generated class** | Là sản phẩm của generator hoặc schema | Nguồn sự thật là generator/schema, có nên sửa mã sinh thủ công không? |

Một lớp có thể thuộc nhiều nhóm cùng lúc. Ví dụ, một facade trước đây từng cần thiết nhưng nay mọi consumer đã chuyển sang API mới; lớp đó có thể **mất dần giá trị theo thời gian**. Kết luận đúng cần dựa vào trạng thái hiện tại, không dựa vào nhãn thiết kế ban đầu.

## 4. Ví dụ xuyên suốt: OrderManager từng làm rất nhiều việc

Giả sử nền tảng bán hàng ban đầu có một lớp `OrderManager`:

~~~typescript
// Minh họa giai đoạn đầu, các dependency và type được lược giản.
class OrderManager {
  async previewOrder(input: PreviewOrderInput): Promise<OrderQuote> {
    // Kiểm tra giỏ hàng, tính giảm giá, thuế và phí vận chuyển.
    throw new Error("Illustrative old implementation");
  }

  async placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    // Giữ tồn kho, thanh toán, lưu đơn và gửi thông báo.
    throw new Error("Illustrative old implementation");
  }

  async cancelOrder(orderId: string): Promise<void> {
    // Kiểm tra điều kiện hủy và cập nhật trạng thái.
    throw new Error("Illustrative old implementation");
  }
}
~~~

Các `throw` ở đây chỉ biểu thị phần code chưa được trình bày; không phải mã sản xuất. Với nhiều chức năng, `OrderManager` có thể từng mang dấu hiệu **Large Class**, **Long Method** và quá nhiều lý do thay đổi.

Sau một số đợt refactoring, nhóm đã trích xuất:

- `OrderQuoteService`: tính báo giá.
- `PlaceOrderUseCase`: điều phối đặt đơn.
- `CancelOrderUseCase`: kiểm tra và xử lý hủy.
- `PaymentPort`, `InventoryPort` và các policy chuyên biệt: chi tiết nghiệp vụ hoặc tích hợp.

Nhưng `OrderManager` chưa được xóa. Giả sử nó còn như sau:

~~~typescript
interface OrderQuoteService {
  preview(input: PreviewOrderInput): Promise<OrderQuote>;
}

interface PlaceOrderUseCase {
  execute(input: PlaceOrderInput): Promise<OrderReceipt>;
}

interface CancelOrderUseCase {
  execute(orderId: string): Promise<void>;
}

class OrderManager {
  constructor(
    private readonly quoteService: OrderQuoteService,
    private readonly placeOrderUseCase: PlaceOrderUseCase,
    private readonly cancelOrderUseCase: CancelOrderUseCase
  ) {}

  previewOrder(input: PreviewOrderInput): Promise<OrderQuote> {
    return this.quoteService.preview(input);
  }

  placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrderUseCase.execute(input);
  }

  cancelOrder(orderId: string): Promise<void> {
    return this.cancelOrderUseCase.execute(orderId);
  }
}
~~~

**Quan sát:** Tất cả các phương thức chỉ gọi sang thành phần khác, cùng dữ liệu đầu vào và kết quả trả về. Không thấy policy, validation, mapping hoặc orchestration ngay trong lớp.

**Giả thuyết cần kiểm chứng:** `OrderManager` có thể đã trở thành một *Middle Man*, chỉ giữ vai trò lịch sử. Nhưng chưa thể xóa ngay, bởi những dữ liệu sau chưa được xác nhận:

- Có consumer ngoài repository dùng `OrderManager` như **public API** hay không?
- Lớp có được khởi tạo qua **dependency injection token**, factory hoặc reflection không?
- Có bước đăng ký transaction, logging, security ở quanh lớp mà đoạn code chưa thể hiện không?
- Controller hoặc job nào còn phụ thuộc vào tên cũ?
- Lớp có đang là một **facade công khai có chủ đích** để tránh bộc lộ chi tiết triển khai không?

### Sơ đồ thay đổi trách nhiệm theo thời gian

~~~mermaid
flowchart TB
    A["OrderManager ban đầu<br/>Giá + đặt đơn + hủy đơn"]
    A --> B["Refactor chính sách giá"]
    B --> C["Refactor use case đặt đơn"]
    C --> D["Refactor luồng hủy"]
    D --> E["OrderManager hiện tại<br/>3 phương thức chuyển tiếp"]
    E --> F["OrderQuoteService"]
    E --> G["PlaceOrderUseCase"]
    E --> H["CancelOrderUseCase"]
~~~

Điểm cần điều tra là **vai trò còn lại của E**, không phải kết luận rằng ba lớp F, G, H luôn tốt hơn một lớp A.

## 5. Tại sao lớp vỏ mỏng có thể tạo chi phí thực?

### 5.1. Tên lớp chỉ sai nơi sở hữu quyết định

Người mới nhận ticket “đổi phí vận chuyển” nhìn thấy `OrderManager.previewOrder` rồi mở lớp này. Họ phát hiện nó chỉ chuyển tiếp sang `OrderQuoteService`, sau đó phải đi thêm một chặng nữa để tìm chính sách phí.

Nếu có nhiều lớp kiểu `LegacyManager → Coordinator → Facade → UseCase → Policy` mà các lớp trung gian không đưa ra quyết định hoặc bảo vệ hợp đồng, chi phí đọc và debug tăng lên.

### 5.2. Phạm vi sửa API bị khuếch đại

Nếu cả `OrderManager.placeOrder` lẫn `PlaceOrderUseCase.execute` có chữ ký cần cập nhật khi thêm dữ liệu đầu vào, nhóm phải đổi hai nơi. Sửa nhiều nơi **chưa tự là Shotgun Surgery**: một facade hợp lệ cũng có hợp đồng riêng. Nhưng nếu tầng chuyển tiếp không thêm giá trị và nhiều lần thay đổi đều chỉ để đồng bộ chữ ký, đó là bằng chứng chi phí bảo trì đáng cân nhắc.

### 5.3. Test phải dựng nhiều dependency không liên quan

Một test muốn xác minh `previewOrder` nhưng phải dựng `OrderManager` cùng quote, place và cancel dependency. Trong khi logic thực tế chỉ cần quote service, lớp trung gian có thể làm test không cần thiết phức tạp.

Tuy nhiên, nếu test đang kiểm tra **facade tương thích** cho SDK, việc dựng fake của nhiều dịch vụ có thể hợp lý. Hãy xem test bảo vệ *hợp đồng nào*, không chỉ đếm mock.

### 5.4. Cấu hình DI còn lưu cấu trúc lỗi thời

Một container có thể vẫn đăng ký `OrderManager` như thành phần trung tâm, trong khi mọi use case đã có interface riêng. Những import, factory và DI token phụ tạo thêm điểm bảo trì; đôi khi việc xóa lớp giúp sơ đồ phụ thuộc sát với kiến trúc thực hơn.

### 5.5. Tầng trung gian dễ trở thành nơi “nhét tạm” chức năng mới

Khi lớp `OrderManager` vẫn tồn tại, lập trình viên có thể thêm một phương thức mới chỉ vì “mọi thứ liên quan order đều đi qua đây”, khiến lớp dần trở lại tình trạng **Large Class**. Xóa hoặc xác định lại vai trò rõ ràng giúp tránh vòng lặp tái tạo trách nhiệm thừa.

## 6. Năm câu hỏi để chẩn đoán một lớp còn sót lại

### Câu hỏi 1 — Lớp có còn đưa ra quyết định không?

Tìm xem lớp có còn:

- Kiểm tra bất biến nghiệp vụ.
- Chọn policy theo điều kiện.
- Chuyển kiểu dữ liệu hoặc mã lỗi giữa các boundary.
- Điều phối thứ tự bước và quyết định khi thất bại.
- Cung cấp contract ổn định với bên ngoài.

Nếu lớp chỉ gọi `return other.doSameThing(arg)` ở mọi phương thức, đó là một tín hiệu, chưa phải kết luận.

### Câu hỏi 2 — Ai đang dùng lớp này thực sự?

Các caller có thể nằm trong:

- Mã nguồn import trực tiếp.
- Controller hoặc endpoint đã được route tới.
- Dependency injection, factory, service locator.
- Plugin, reflection, chuỗi tên class ở cấu hình.
- Message consumer, scheduled job, CLI command.
- SDK hoặc ứng dụng **ngoài repository**.
- Test và mã sinh dựa trên interface/metadata.

**Không tìm được import tĩnh không chứng minh lớp không được gọi ở runtime.**

### Câu hỏi 3 — Lớp có bảo vệ một hợp đồng độc lập không?

Ví dụ `OrderManager` có thể là API được các phiên bản ứng dụng di động gọi qua một endpoint ổn định, hoặc là interface do SDK đã phát hành cung cấp. Khi đó lớp có thể rất mỏng nhưng vẫn cần thời gian chuyển đổi và kiểm thử tương thích.

### Câu hỏi 4 — Nếu xóa, điều gì thay đổi?

Hãy mô tả riêng:

- **Hành vi nghiệp vụ**: kết quả và side effect có giữ nguyên?
- **Hợp đồng phần mềm**: method, type, route, DI token có đổi?
- **Vận hành**: metric/log/tracing, transaction, permission, retry có đổi?
- **Triển khai**: consumer cũ có cần được nâng cấp đồng thời?

### Câu hỏi 5 — Việc giữ lớp giúp hay cản trở thay đổi?

Quan sát những ticket gần đây: lớp có được sửa chủ yếu để đồng bộ chữ ký và chuyển tiếp không? Nó có làm cho một yêu cầu đổi API trở thành hai hoặc ba điểm chỉnh sửa không? Test của nó có bảo vệ hợp đồng riêng hay chỉ assert mock được gọi?

Câu trả lời cần bằng chứng, không dựa vào cảm giác “lớp này trông vô dụng”.

## 7. Thu thập bằng chứng từ code, caller và lịch sử thay đổi

Một phiếu chẩn đoán có thể lập như sau:

| Mục | Ví dụ với `OrderManager` |
| --- | --- |
| Vai trò lịch sử | Trung tâm đặt đơn, tính giá và hủy đơn |
| Vai trò quan sát hiện tại | Chuyển tiếp tới ba thành phần độc lập |
| Hành vi riêng tìm thấy | Chưa tìm thấy; cần xác minh decorator/DI |
| Caller đang dùng | Hai controller, một CLI nội bộ (giả định để luyện phân tích) |
| Consumer ngoài repo | Chưa có thông tin |
| Bằng chứng lịch sử | Các policy/use case đã được trích xuất qua nhiều PR |
| Giả thuyết | Middle Man chỉ còn ý nghĩa tương thích |
| Rủi ro nếu xóa | Có thể ảnh hưởng DI token, caller cũ, telemetry |
| Bước kiểm chứng | Tìm caller động, xem hợp đồng, test use case và contract |
| Quyết định tạm | Chưa xóa cho tới khi xác nhận consumer và side effect |

### 7.1. Đọc người gọi theo luồng sử dụng

Bắt đầu từ use case cụ thể:

1. “Khách xem trước phí” → entry point → nơi gọi `OrderManager.previewOrder` → nơi ra quyết định tại `OrderQuoteService`.
2. “Khách đặt hàng” → entry point → `OrderManager.placeOrder` → `PlaceOrderUseCase` → payment/inventory/transaction.
3. “Nhân viên hủy đơn” → entry point → `OrderManager.cancelOrder` → `CancelOrderUseCase` → điều kiện hủy.

Nếu lớp cũ chỉ thêm một lời gọi trung gian ở cả ba luồng, đây là bằng chứng **về đường chạy**. Nhưng vẫn phải xem trách nhiệm ngoài code như registration, hooks hoặc compatibility.

### 7.2. Đọc lịch sử PR theo lý do thay đổi

Trong vài PR gần đây liên quan lớp:

| Loại thay đổi | Dấu hiệu |
| --- | --- |
| Trích chính sách phí | Logic chuyển từ `OrderManager` sang `OrderQuoteService` |
| Trích đặt đơn | Chữ ký cũ chuyển tiếp tới `PlaceOrderUseCase` |
| Trích hủy đơn | Chữ ký cũ chuyển tiếp tới `CancelOrderUseCase` |
| Thêm trường request | Sửa cả lớp cũ và use case mới chỉ để truyền thêm trường |
| Đổi quy tắc nghiệp vụ | Chỉ policy/use case mới đổi, lớp cũ giữ nguyên |

Lịch sử này **gợi ý** rằng trách nhiệm của lớp giảm dần. Tuy nhiên, mục đích giữ API công khai có thể xuất hiện trong thiết kế/ADR hoặc hợp đồng với client. Không tự suy rằng lớp “sót” là sai nếu chưa xem người sử dụng.

### 7.3. Đọc dữ liệu runtime

Nếu có log, trace và metric đã được thu thập, hãy xem lớp nào được sử dụng trong những luồng nào. Dữ liệu runtime là nguồn bổ sung hữu ích, nhưng cũng có giới hạn:

- Luồng quản trị ít dùng có thể chưa xuất hiện trong thời gian quan sát.
- Job cuối tháng chưa chạy.
- Feature flag đang tắt có thể được bật lại.
- Các client cũ có thể không còn trong bộ test nhưng vẫn hoạt động ở ngoài.

Không thấy trace trong một tuần không đồng nghĩa không có người dùng hợp lệ.

## 8. Chỉ số giúp ưu tiên, không tự kết luận

| Chỉ số | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| **Tỷ lệ phương thức chỉ chuyển tiếp** | Lớp ít có hành vi riêng | Facade/adapter đôi khi cố ý chuyển tiếp |
| **LOC hoặc số method thấp** | Lớp nhỏ, ít code | Lớp nhỏ có thể bảo vệ boundary quan trọng |
| **Fan-in** | Bao nhiêu thành phần đang gọi lớp | Fan-in cao có thể cho thấy facade hữu ích |
| **Fan-out** | Lớp phụ thuộc bao nhiêu thành phần | Orchestrator có thể cần nhiều dependency |
| **Churn** | Lớp có bị sửa để giữ tương thích thường xuyên | Churn thấp cũng có thể vì API ổn định tốt |
| **Change coupling** | Cùng ticket phải sửa lớp cũ và lớp mới | Cần phân biệt cập nhật contract hợp lệ và lặp lại vô ích |
| **Coverage / số test** | Mức độ đã test | Coverage thấp không chứng minh dead code |
| **Caller tĩnh và runtime** | Mức sử dụng quan sát được | Không bao quát reflection, plugin, client ngoài repo |

Ví dụ giả định: lớp có 9 phương thức, 8 phương thức chỉ gọi nơi khác; tỷ lệ chuyển tiếp là **8/9 ≈ 89%**. Con số này đủ để **ưu tiên đọc lớp**, nhưng chưa đủ để xóa. Một public facade 100% chuyển tiếp vẫn có thể là boundary ổn định chủ đích.

### Điểm quan trọng: số lớp giảm không phải mục tiêu

Nếu xóa `OrderManager` giúp loại một tầng không có trách nhiệm, giảm mock không liên quan và làm caller tới đúng use case, đó có thể là cải thiện. Nhưng nếu xóa nó khiến controller phải hiểu cấu trúc phức tạp và biến đổi hợp đồng của subsystem, chi phí bảo trì có thể tăng.

## 9. Ba tình huống cần xử lý khác nhau

### 9.1. Lớp thừa thật sự: không có caller và không bảo vệ contract

Nếu đã kiểm tra code path tĩnh, cấu hình, đăng ký DI, runtime, job và consumer ngoài phạm vi; không còn người dùng hợp lệ, lớp không giữ side effect hay dữ liệu riêng, nó là ứng viên **xóa hẳn**.

Đây là hành động có thể đơn giản về code nhưng cần bằng chứng do rủi ro đường gọi ẩn. Xóa class thường đồng nghĩa loại bỏ cả file, import và đăng ký liên quan; trong bài luyện tập này ta chỉ mô tả kỹ thuật, không thao tác ngoài file Markdown được giao.

### 9.2. Lớp còn caller nội bộ nhưng chỉ chuyển tiếp

Đây là ứng viên cho **Remove Middle Man** hoặc **Inline Class**: chuyển các caller sang giao diện phù hợp, loại bỏ tầng ủy quyền và cập nhật wiring/test.

Trường hợp thay đổi hợp đồng caller rất lớn, có thể chuyển theo từng luồng. Không cần giữ lớp trung gian mãi nếu mọi consumer đã chuyển và không còn trách nhiệm riêng.

### 9.3. Lớp đang bảo vệ compatibility hoặc boundary ổn định

Có thể giữ một **compatibility shim** hoặc facade, với tên và tài liệu thể hiện đúng vai trò hiện tại. Cần xác định:

- Đối tượng sử dụng: SDK, mobile, integration partner, plugin hay module khác.
- Bề mặt API được cam kết và phiên bản còn hỗ trợ.
- Kế hoạch deprecate/migrate và điều kiện loại bỏ.
- Test contract để giữ hành vi trong giai đoạn chuyển tiếp.

**Giữ lớp có chủ đích** không đồng nghĩa giữ vì thói quen. Giá trị của nó phải được mô tả và có người sở hữu.

## 10. Khi nào lớp mỏng vẫn rất có giá trị?

### 10.1. Facade bảo vệ API công khai

Ví dụ lớp `PaymentFacade` có vài phương thức chuyển tiếp, nhưng giữ một hợp đồng ổn định trước nhiều cổng thanh toán. Consumer cần một API nhỏ và không nên biết bên dưới dùng đối tác nào. Ngay cả khi lớp rất ít code, nó có **lý do tồn tại độc lập**: bảo vệ bề mặt công khai khỏi thay đổi triển khai.

### 10.2. Adapter dịch hợp đồng

~~~typescript
type DomainDeliveryStatus = "CREATED" | "IN_TRANSIT" | "DELIVERED";

class PartnerStatusAdapter {
  toDomain(rawStatus: string): DomainDeliveryStatus {
    switch (rawStatus) {
      case "N": return "CREATED";
      case "T": return "IN_TRANSIT";
      case "D": return "DELIVERED";
      default: throw new Error("Unknown partner delivery status");
    }
  }
}
~~~

Mặc dù ít dòng, lớp có **trách nhiệm chuyển mã trạng thái**, bảo vệ nghiệp vụ khỏi schema đối tác. Xóa nó rồi đưa switch vào nhiều caller có thể tạo **Duplicate Code** và **Shotgun Surgery** khi đối tác thay API.

### 10.3. Decorator gắn quyền truy cập hoặc telemetry

~~~typescript
class AuthorizedOrderReader {
  constructor(
    private readonly orders: OrderReader,
    private readonly access: AccessPolicy
  ) {}

  async findById(
    orderId: string,
    actorId: string
  ): Promise<OrderView> {
    await this.access.assertCanReadOrder(actorId, orderId);
    return this.orders.findById(orderId);
  }
}
~~~

Lớp rất mỏng nhưng có chức năng rõ: kiểm tra quyền trước khi đọc đơn. Nếu bỏ lớp và gọi trực tiếp `orders.findById`, khả năng đọc dữ liệu trái phép có thể xuất hiện. Không kết luận “chỉ có một phương thức” nghĩa là không cần lớp.

### 10.4. Orchestrator giữ bất biến quy trình

Một lớp `PlaceOrderUseCase` có thể chỉ gọi một số service nhưng chịu trách nhiệm thứ tự, lỗi, idempotency và tính nhất quán của giao dịch. Nếu chuyển trực tiếp từng lệnh xuống controller, quy trình có thể phân tán vào nhiều entry point.

Một orchestrator có giá trị khi **thứ tự và quyết định phối hợp là hợp đồng nghiệp vụ**. Nếu nó chỉ là alias của đúng một lời gọi không thêm gì, cần điều tra tiếp.

### 10.5. Ranh giới dependency injection

Đôi khi lớp hoặc interface dùng làm DI token ổn định cho các implementation có thể thay thế. Trước khi xóa, cần xem token, scope và các binding. Một wrapper không có business logic vẫn có thể giữ **lý do cấu hình hoặc vòng đời**; khi đó có thể chọn thay đổi DI thay vì chỉ xóa source file.

## 11. Hướng refactoring A: Remove Middle Man

Khi `OrderManager` hoàn toàn chỉ chuyển tiếp và không cần contract riêng, caller có thể dùng trực tiếp use case tương ứng.

**Trước:**

~~~typescript
class CheckoutController {
  constructor(private readonly orders: OrderManager) {}

  async create(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.orders.placeOrder(input);
  }
}
~~~

**Sau (mô hình ứng viên):**

~~~typescript
class CheckoutController {
  constructor(private readonly placeOrder: PlaceOrderUseCase) {}

  async create(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrder.execute(input);
  }
}
~~~

Điều kiện để đây là refactoring bảo toàn hành vi:

- `OrderManager.placeOrder` thực sự **chỉ chuyển tiếp** và không giữ biến đổi, kiểm tra, transaction hay telemetry riêng.
- `PlaceOrderUseCase.execute` có cùng hợp đồng về đầu vào, đầu ra, lỗi và side effect.
- DI scope không làm thay đổi vòng đời request hoặc giao dịch.
- Các caller khác được chuyển hoặc vẫn được hỗ trợ bằng kế hoạch tương thích riêng.
- API ngoài của `CheckoutController.create` không tự ý đổi.

Đổi một dependency có thể ảnh hưởng test và wiring. Điều đó là công việc xác minh hợp lý, không tự chứng minh refactoring sai.

## 12. Hướng refactoring B: Inline Class

**Inline Class** phù hợp khi một lớp quá nhỏ và trách nhiệm còn lại thực sự hợp nhất với một thành phần khác. Đây không phải lệnh gộp mọi lớp nhỏ.

Ví dụ, giả sử lớp `LegacyOrderFormatter` sau nhiều lần refactor chỉ còn:

~~~typescript
class LegacyOrderFormatter {
  constructor(private readonly receipts: ReceiptFormatter) {}

  format(receipt: OrderReceipt): string {
    return this.receipts.format(receipt);
  }
}
~~~

Nếu không còn consumer hợp lệ nào dựa vào tên `LegacyOrderFormatter`, các caller có thể dùng `ReceiptFormatter` trực tiếp. Sau đó gỡ wrapper và DI binding nếu không còn phụ thuộc. Kết quả cần giữ nguyên định dạng, locale, xử lý lỗi và thông tin kiểm toán nếu có.

### Dấu hiệu không nên inline

- Lớp đại diện một **cách nhìn nghiệp vụ khác** dù triển khai hiện tại giống nhau.
- Lớp đang được dùng trong public contract hoặc serialization.
- Lớp chuyển đổi dữ liệu/exception hoặc áp dụng chính sách riêng.
- Việc inline làm hai module có **lý do thay đổi độc lập** phụ thuộc chặt hơn.

Nếu hai lớp chỉ tình cờ dùng cùng thuật toán hôm nay nhưng thuộc hai trách nhiệm khác, gộp chúng có thể gây **abstraction sai** giống vấn đề của Duplicate Code.

## 13. Hướng refactoring C: Collapse Hierarchy hoặc xóa subclass rỗng

Sau nhiều vòng chuyển trách nhiệm, một hệ thống có thể có:

~~~typescript
class BaseOrderProcessor {
  process(input: PlaceOrderInput): Promise<OrderReceipt> {
    throw new Error("Illustrative base implementation");
  }
}

class StandardOrderProcessor extends BaseOrderProcessor {
  // Trước đây có override; nay không còn hành vi riêng.
}
~~~

Nếu subclass không có thêm hợp đồng, không được phân biệt qua DI, metadata, type discrimination hoặc consumer ngoài, nó có thể là ứng viên loại bỏ hoặc **Collapse Hierarchy**. Nhưng không suy từ “subclass rỗng” rằng an toàn xóa:

- Tên subclass có thể là token dùng trong cấu hình.
- Type riêng có thể là **phân loại nghiệp vụ** cho caller.
- Reflection/serialization có thể dựa vào tên class.
- Runtime registry có thể chọn subclass theo feature flag.

Tương tự, một interface chỉ có một implementation không tự là thừa: nó có thể bảo vệ ranh giới kiến trúc, contract cho test hoặc kế hoạch tích hợp đã được chứng minh.

## 14. Hướng refactoring D: Giữ facade tương thích có thời hạn

Có hệ thống không thể cập nhật mọi caller đồng thời. Khi đó, lớp cũ có thể tiếp tục tồn tại với trách nhiệm **duy nhất là chuyển tiếp tương thích** trong một giai đoạn đã được xác định.

Lớp chuyển tiếp cần giữ tên phương thức cũ cho consumer, đồng thời sử dụng tên thuộc tính khác để tham chiếu use case mới:

~~~typescript
/** @deprecated Chuyển sang PlaceOrderUseCase cho chức năng đặt đơn. */
class LegacyOrderManager {
  constructor(private readonly placeOrderUseCase: PlaceOrderUseCase) {}

  placeOrder(input: PlaceOrderInput): Promise<OrderReceipt> {
    return this.placeOrderUseCase.execute(input);
  }
}
~~~

Khi có wrapper tương thích, phải làm rõ:

1. **Đối tượng cần tương thích:** những caller hay phiên bản nào đang dùng lớp cũ.
2. **Hợp đồng cần bảo vệ:** kiểu, kết quả, lỗi, side effect và quyền truy cập.
3. **Thời hạn hoặc điều kiện loại bỏ:** mức sử dụng còn lại, release hoặc version.
4. **Test và giám sát:** chứng minh wrapper gọi đúng nơi, vẫn hoạt động với consumer cũ.
5. **Lộ trình chuyển đổi:** cập nhật caller và gỡ đăng ký cũ khi điều kiện được đáp ứng.

Một wrapper chuyển tiếp có thời hạn không phải “thiết kế xấu” nếu nó đang giải quyết ràng buộc tương thích thực tế. Vấn đề là để nó ở lại mãi mà không mô tả lý do tồn tại.

## 15. Bài toán quyết định: giữ, đổi tên hay loại bỏ?

~~~mermaid
flowchart TD
    A["Lớp nghi vấn chỉ còn vai trò cũ"] --> B{"Có hành vi/hợp đồng riêng?"}
    B -->|Có| C["Giữ hoặc đặt lại tên theo trách nhiệm hiện tại"]
    B -->|Chưa chắc| D["Xác minh caller, runtime, DI, side effect"]
    D --> B
    B -->|Không| E{"Có consumer cần tương thích?"}
    E -->|Có| F["Giữ compatibility shim có kế hoạch chuyển"]
    E -->|Không| G{"Có caller nội bộ?"}
    G -->|Có| H["Remove Middle Man / Inline Class theo từng luồng"]
    G -->|Không| I["Xem xét xóa lớp và binding liên quan"]
    C --> J["Test contract và hành vi"]
    F --> J
    H --> J
    I --> J
~~~

Sơ đồ chỉ mô tả quyết định kỹ thuật. Mọi nhánh cần kiểm tra đường gọi và hợp đồng trước khi thay đổi. Một lớp có hành vi riêng nhưng **tên lỗi thời** có thể cần đổi tên thay vì xóa.

## 16. Test và kiểm chứng trước/sau khi loại bỏ tầng trung gian

### 16.1. Test hành vi use case thực

Giả sử `PlaceOrderUseCase` phải tạo đúng một đơn và trả biên nhận. Một test nghiệp vụ nên bảo vệ đầu ra và side effect quan trọng, không chỉ kiểm tra số lần mock được gọi.

Ví dụ mô tả tối thiểu:

~~~typescript
describe("CheckoutController", () => {
  it("passes the command to the order use case", async () => {
    const receipt = { orderId: "ord-1" } as OrderReceipt;

    const useCase: PlaceOrderUseCase = {
      execute: jest.fn().mockResolvedValue(receipt),
    };

    const controller = new CheckoutController(useCase);
    const command = { cartId: "cart-1" } as PlaceOrderInput;

    await expect(controller.create(command)).resolves.toBe(receipt);
    expect(useCase.execute).toHaveBeenCalledWith(command);
  });
});
~~~

Test này kiểm tra **wiring của controller** sau khi bỏ trung gian. Chỉ test như vậy chưa đủ để chứng minh thanh toán, giữ kho hoặc lưu đơn đúng. Cần dựa vào test của `PlaceOrderUseCase` và test tích hợp cho các side effect trọng yếu.

### 16.2. Test contract của wrapper khi còn consumer cũ

Nếu lớp cũ được giữ có thời hạn, có thể test:

~~~typescript
describe("LegacyOrderManager compatibility", () => {
  it("keeps the legacy placeOrder contract", async () => {
    const receipt = { orderId: "ord-1" } as OrderReceipt;
    const command = { cartId: "cart-1" } as PlaceOrderInput;

    const useCase: PlaceOrderUseCase = {
      execute: jest.fn().mockResolvedValue(receipt),
    };

    const legacy = new LegacyOrderManager(useCase);

    await expect(legacy.placeOrder(command)).resolves.toBe(receipt);
    expect(useCase.execute).toHaveBeenCalledWith(command);
  });
});
~~~

Test này có ích khi **compatibility là trách nhiệm còn lại**. Khi các consumer đã chuyển và wrapper được xóa theo kế hoạch, xóa cả test tương thích tương ứng là hợp lý; không cần giữ test cho một contract không còn hỗ trợ.

### 16.3. Kiểm tra những hành vi thường bị bỏ sót

| Vùng rủi ro | Cần xác minh |
| --- | --- |
| Transaction | Lớp cũ có mở/đóng transaction trước khi ủy quyền không? |
| Authorization | Có kiểm tra quyền hoặc gắn thông tin actor ở tầng cũ không? |
| Idempotency | Có key hoặc lock chỉ tồn tại ở wrapper không? |
| Error mapping | Lớp cũ có chuyển exception thành mã lỗi API không? |
| Serialization | Có đổi kiểu dữ liệu, field JSON hoặc format ngày giờ không? |
| Metrics/tracing | Thay route trực tiếp có làm mất span hoặc tag đang được giám sát không? |
| Dependency scope | DI container có tạo instance theo request hoặc dùng cấu hình đặc biệt không? |
| Retry/circuit breaker | Middleware có đang gắn vào lớp cũ qua decorator/annotation không? |
| External compatibility | SDK, plugin, job hoặc ứng dụng cũ có gọi tên lớp/API cũ không? |

**Refactoring bảo toàn hành vi** phải giữ cả side effect có ý nghĩa, hợp đồng lỗi và kiểm soát vận hành, không chỉ giá trị trả về ở happy path.

## 17. Một kế hoạch chuyển đổi theo phạm vi nhỏ

Với `OrderManager` trong ví dụ, có thể đi từng bước:

1. **Ghi vai trò hiện tại:** liệt kê những phương thức chỉ chuyển tiếp và những hành vi còn lại, nếu có.
2. **Kiểm tra các consumer:** import tĩnh, DI token, controller, job, reflection và hợp đồng ngoài.
3. **Chọn một luồng nội bộ:** chẳng hạn preview order, nơi đã có `OrderQuoteService` ổn định.
4. **Viết hoặc giữ test:** kết quả báo giá, lỗi và mapping dữ liệu phải được xác nhận.
5. **Đổi một caller:** gọi `OrderQuoteService` trực tiếp, cập nhật wiring cần thiết.
6. **Chạy kiểm tra phù hợp:** typecheck và test use case/tích hợp cho luồng đó.
7. **Quan sát phần còn lại:** lớp cũ còn bao nhiêu caller, có hợp đồng nào chưa được chuyển.
8. **Chuyển các luồng khác:** chỉ khi hiểu đúng sự khác biệt về hợp đồng.
9. **Xóa lớp/binding cũ hoặc giữ facade tương thích có ghi rõ mục đích** theo quyết định đã xác minh.

Nếu chưa có quyền thay API ngoài hoặc chưa thể xác minh client ngoài repo, **không ép xóa wrapper**. Điều cần hoàn thành có thể là di chuyển caller nội bộ, giữ wrapper mỏng với test compatibility và ghi điều kiện để loại bỏ trong tương lai.

## 18. Liên hệ với các code smell khác

| Code smell | Quá trình dẫn đến lớp vai trò cũ | Phân biệt để sửa đúng |
| --- | --- | --- |
| **Long Method** | Những phương thức dài được trích thành hàm/use case khác, lớp cũ còn tên | Độ ngắn sau refactor không chứng minh lớp thừa |
| **Large Class** | Lớp lớn được tách nhiều trách nhiệm và còn giữ các delegator | Cần xem lớp cũ còn vai trò điều phối/facade không |
| **Duplicate Code** | Logic bị di chuyển nhưng bản cũ vẫn tính toán song song | Nếu hai bản cùng tri thức, cần một nguồn quyết định; đừng xóa sai policy lịch sử |
| **Feature Envy** | Logic ở lớp cũ đọc sâu dữ liệu thuộc đối tượng khác rồi được chuyển đi | Nếu lớp cũ chỉ ủy quyền, xem có cần giữ lớp hay không |
| **Shotgun Surgery** | Mỗi đổi signature cần sửa lớp cũ và lớp mới | Chỉ là dấu hiệu khi nhiều nơi phải sửa do phân tán không cần thiết |
| **Middle Man / Lazy Class** | Sau nhiều lần tách, lớp có rất ít hành vi hoặc chỉ chuyển tiếp | Cần kiểm chứng consumer, contract và boundary trước khi loại bỏ |

### 18.1. Vì sao “xóa lớp thừa” không đồng nghĩa “xóa Duplicate Code”?

Nếu một policy có bản cũ để phục vụ đơn lịch sử và một bản mới cho đơn hiện tại, hai bản có thể cần sống riêng theo **thời điểm hiệu lực**. Dù logic giống nhau hôm nay, xóa một bản để luôn dùng chính sách mới có thể sai dữ liệu quá khứ.

Ngược lại, nếu lớp cũ vẫn chứa một bản sao công thức tính phí còn lớp mới chứa công thức hiện hành, nhưng cả hai luồng **phải dùng cùng chính sách**, đó là Duplicate Code có thể gây lệch phí. Trước khi xóa hoặc gộp, xác minh ngữ nghĩa của từng consumer.

### 18.2. Vì sao lớp mỏng không tự là Lazy Class?

Một lớp chỉ có một phương thức kiểm tra quyền hoặc chuyển đổi response của nhà cung cấp vẫn có một **lý do thay đổi rõ ràng**. Số phương thức ít không nói được giá trị trách nhiệm. Cần tìm hiểu điều gì hỏng nếu bỏ lớp.

### 18.3. Vì sao lớp cũ có thể tạo Shotgun Surgery?

Nếu mọi lần thêm một trường vào lệnh đặt hàng phải chỉnh `OrderManager.placeOrder`, `PlaceOrderUseCase.execute`, mapper và ba caller chỉ để chuyển tiếp giá trị, có thể có một tầng chuyển tiếp thừa. Nhưng nếu `OrderManager` là public API phải duy trì versioning, thay hai hợp đồng là **chi phí tương thích có chủ đích**. Đếm số file không đủ để kết luận.

## 19. Những bẫy thường gặp

### Bẫy 1 — Xóa chỉ vì không tìm thấy import

Reflection, DI, route metadata, plugin và client ngoài có thể sử dụng class theo tên. Chưa có import tĩnh không chứng minh không còn consumer.

### Bẫy 2 — Xóa facade vì nó “chỉ ủy quyền”

Facade bảo vệ hợp đồng công khai khỏi thay đổi bên trong. Loại bỏ có thể đưa dependency triển khai vào caller và tăng coupling.

### Bẫy 3 — Đổi tên lớp cũ rồi cho rằng xong

Nếu `OrderManager` được đổi thành `OrderCoordinator` nhưng vẫn chỉ chuyển tiếp vô nghĩa, trách nhiệm không rõ hơn. Đổi tên có ích khi phản ánh vai trò thực sự được xác minh, chẳng hạn `LegacyOrderApiFacade` trong giai đoạn tương thích.

### Bẫy 4 — Dồn mọi phương thức về một lớp mới

Nếu lớp cũ từng gây Large Class, chuyển toàn bộ hành vi sang một `NewOrderManager` có thể chỉ đổi vị trí mùi thiết kế. Nên phân định theo use case, policy và ranh giới thật.

### Bẫy 5 — Cho rằng coverage thấp chứng minh dead code

Một tác vụ cuối tháng hoặc đường lỗi hiếm gặp có thể ít được test. Coverage thấp là lý do bổ sung test/tìm hiểu, không phải bằng chứng đủ để xóa.

### Bẫy 6 — Gộp lớp bảo vệ bất biến giao dịch vào controller

Một use case điều phối đặt đơn có thể chịu trách nhiệm idempotency, rollback và thứ tự thao tác. Đưa từng lệnh xuống controller chỉ để giảm số class có thể làm hệ thống kém an toàn.

### Bẫy 7 — Refactor và thay đổi hành vi trong cùng diff không rõ ràng

Nếu lớp cũ có lỗi mapping, việc bỏ lớp đồng thời sửa lỗi là hợp lý khi có yêu cầu, nhưng cần test và mô tả **thay đổi hành vi** riêng. Không tuyên bố mọi kết quả không đổi khi thực tế đã khác.

### Bẫy 8 — Giữ compatibility shim không có điểm kết thúc

Một wrapper đánh dấu deprecated nhưng không ai biết consumer nào còn dùng và khi nào có thể xóa có thể trở thành di sản mới. Cần người sở hữu, điều kiện loại bỏ và cách đo mức sử dụng.

## 20. Bài tập tự kiểm tra

### Bài tập A — Ba phương thức đều chuyển tiếp

`OrderManager` còn `previewOrder`, `placeOrder` và `cancelOrder`. Mỗi phương thức chỉ gọi đúng một use case khác. Mọi caller được biết đều ở cùng repository.

**Câu hỏi:** Có thể xóa ngay không?

**Gợi ý:** Chưa. Cần kiểm tra DI, route, reflection, job, consumer ngoài và side effect ẩn; xác nhận các use case mới giữ cùng hợp đồng. Nếu không có boundary riêng và consumer có thể chuyển, `Remove Middle Man` là ứng viên mạnh.

### Bài tập B — Facade một phương thức

`PaymentFacade.pay` chỉ gọi `SelectedPaymentGateway.capture`, nhưng SDK bên ngoài đã cam kết API `pay` nhiều phiên bản.

**Gợi ý:** Lớp có giá trị tương thích và cô lập gateway. Có thể giữ như facade có chủ đích, với test contract và quản lý phiên bản. Số dòng ít không chứng minh lớp thừa.

### Bài tập C — Lớp ít code nhưng kiểm tra quyền

`AuthorizedOrderReader` nhận `orderId` và `actorId`, kiểm tra quyền rồi ủy quyền cho repository.

**Gợi ý:** Không xóa chỉ vì có một phương thức. Điều kiểm soát truy cập chính là trách nhiệm. Nếu chuyển trách nhiệm nơi khác, phải chứng minh mọi đường gọi còn được bảo vệ.

### Bài tập D — Subclass không còn override

`StandardOrderProcessor` kế thừa `BaseOrderProcessor` và không còn phương thức nào riêng sau refactor.

**Gợi ý:** Là ứng viên `Collapse Hierarchy`. Trước tiên kiểm tra DI, runtime registry, metadata, type discrimination và hợp đồng bên ngoài dựa vào tên subclass.

### Bài tập E — Lớp vỏ chỉ dùng để tương thích

Một ứng dụng mobile cũ vẫn gọi route/SDK qua `LegacyOrderManager`, còn ứng dụng mới gọi use case trực tiếp.

**Gợi ý:** Giữ wrapper trong giai đoạn hỗ trợ có thời hạn hoặc điều kiện cụ thể; test tương thích và theo dõi consumer. Không ép triển khai đồng thời nếu không cần thiết.

### Bài tập F — Đổi một field phải sửa nhiều lớp

Thêm `deliveryPreference` vào `PlaceOrderInput` buộc sửa `LegacyOrderManager` và `PlaceOrderUseCase` để chuyển tiếp trường mới. Không có logic khác.

**Gợi ý:** Đây là dấu hiệu chi phí từ tầng trung gian. Kiểm tra lớp cũ có contract riêng không. Nếu không, chuyển caller sang use case rồi gỡ tầng cũ. Nếu là public API, quản lý phiên bản tương thích.

### Bài tập G — Lớp cũ giữ chính sách lịch sử

`LegacyTaxCalculator` trông giống `CurrentTaxCalculator` nhưng được dùng để tái tạo hóa đơn theo quy định cũ.

**Gợi ý:** Không xóa chỉ vì tên “Legacy” hay công thức hiện giống nhau. Kiểm tra chính sách, snapshot, thời điểm hiệu lực và nghĩa vụ lưu trữ. Hai policy có thể cần tách riêng.

## 21. Checklist trước khi quyết định

- [ ] Tôi mô tả được **vai trò ban đầu** và **vai trò hiện tại** của lớp.
- [ ] Tôi đã xác định các phương thức chỉ chuyển tiếp và hành vi riêng còn lại.
- [ ] Tôi đã lần theo **caller thực tế**, không chỉ tìm import tĩnh.
- [ ] Tôi kiểm tra DI, reflection, route, job, event, plugin hoặc consumer ngoài khi có liên quan.
- [ ] Tôi biết lớp có đang giữ facade, adapter, decorator, transaction, security hay compatibility không.
- [ ] Tôi hiểu input/output, lỗi, side effect và bất biến phải giữ khi chuyển caller.
- [ ] Tôi dùng chỉ số và lịch sử thay đổi để hỗ trợ, không kết luận chỉ bằng LOC hoặc số phương thức.
- [ ] Tôi phân biệt phần còn phải hỗ trợ theo phiên bản với phần thực sự không dùng.
- [ ] Tôi chọn `Remove Middle Man`, `Inline Class`, `Collapse Hierarchy` hoặc giữ lớp theo trách nhiệm đã xác minh.
- [ ] Tôi có test bảo vệ use case, compatibility và những đường lỗi liên quan.
- [ ] Tôi biết bước nào là refactoring giữ nguyên hành vi, bước nào thật sự đổi contract.
- [ ] Tôi có cơ chế chuyển đổi và điều kiện loại bỏ lớp cũ nếu phải giữ tạm.
- [ ] Tôi sẽ không xóa một ranh giới có giá trị chỉ vì code ở đó ngắn.

## 22. Kết luận

Sau nhiều lần tái cấu trúc, một lớp có thể **chỉ còn tên của vai trò cũ** trong khi trách nhiệm thực sự đã chuyển đi. Điều đáng điều tra là lớp đó còn bảo vệ một **hợp đồng hoặc bất biến riêng** hay chỉ tạo thêm tầng chuyển tiếp, dependency và chỗ phải sửa không cần thiết.

Một lớp không còn consumer và không có trách nhiệm riêng có thể là ứng viên loại bỏ. Một lớp vẫn đang phục vụ public API hoặc cô lập tích hợp có thể nên được giữ và đặt lại tên theo vai trò hiện tại. Mọi quyết định cần dựa trên **luồng sử dụng, bằng chứng runtime, lịch sử thay đổi, test và rủi ro tương thích**. Chẩn đoán tốt hướng tới ranh giới trách nhiệm rõ hơn và chi phí bảo trì thấp hơn, không đơn thuần làm số lượng class giảm xuống.
