# Phát hiện điểm mở rộng không có bên sử dụng hoặc nhu cầu hiện tại

Một nhóm phát triển xây dựng chức năng báo phí vận chuyển cho **một nhà cung cấp duy nhất**. Thay vì một hàm tính phí, hệ thống có một interface, abstract class, registry cho plugin, factory theo tên nhà cung cấp và ba cấu hình dự phòng. Mọi request đều đi qua cùng một implementation. Không có đối tác thứ hai, không có tài liệu về khả năng cài plugin, cũng chưa có yêu cầu sản phẩm sử dụng những nhánh dự phòng đó.

Cấu trúc như vậy có thể là dấu hiệu của **Premature Generalization (tổng quát hóa sớm)**, còn gọi là một dạng **Speculative Generality**: thiết kế trả chi phí cho khả năng thay đổi *có thể xảy ra* trong tương lai trước khi có bằng chứng đủ mạnh rằng khả năng đó cần tồn tại. Điểm đáng nghi không phải số lượng interface hay class, mà là **điểm mở rộng chưa có người dùng và chưa bảo vệ một ranh giới thực tế nào**.

Tuy nhiên, một interface có đúng một implementation **không mặc nhiên là sai**. Nó có thể bảo vệ hợp đồng được phát hành cho đội khác, cách ly cổng thanh toán bên ngoài, ranh giới bảo mật hoặc vòng đời thay đổi độc lập. Bài học trong chương **Tổng quát hóa sớm** hướng dẫn cách kiểm chứng hai khả năng ấy bằng ngữ cảnh, lời gọi thực tế, test, lịch sử thay đổi và chi phí bảo trì; từ đó quyết định nên **giữ, đơn giản hóa hoặc bỏ điểm mở rộng** thay vì refactor máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những **extension point** như interface, strategy, plugin registry, factory, callback, hook hoặc cấu hình biến thể chưa có bên sử dụng xác nhận được.
2. Phân biệt **thiết kế theo nhu cầu đã có** với **thiết kế đón đầu khả năng chưa được chứng minh**, và phân biệt **không thấy consumer** với **chắc chắn không có consumer**.
3. Thu thập bằng chứng từ call site, dependency injection, đăng ký runtime, hợp đồng ngoài, test, lịch sử thay đổi và yêu cầu sản phẩm.
4. Ước lượng chi phí của abstraction sớm và chọn cách giản lược thích hợp như **Collapse Hierarchy**, **Inline Class**, **Remove Middle Man** hoặc thay registry bằng hàm có tên.
5. Giữ nguyên hành vi, lỗi, tác dụng phụ và tương thích khi loại bỏ một tầng mở rộng, đồng thời biết lúc nào nên **chưa xóa**.

## 1. Điểm mở rộng là gì?

**Điểm mở rộng (extension point)** là vị trí thiết kế cho phép thêm một biến thể hành vi hoặc một thành phần mới mà không phải sửa nhiều mã hiện có. Chẳng hạn:

- Interface **ShippingFeeCalculator** cho nhiều cách tính phí.
- Registry **registerProvider(code, implementation)** để nạp plugin.
- Factory **createExporter(format)** cho nhiều loại đầu ra.
- Abstract base class có các phương thức **override** được dự kiến.
- Generic framework với nhiều type parameter và callback cấu hình.
- Event hook **onBeforeApprove** cho consumer tùy biến.
- Feature flag cho một thuật toán thay thế.
- Adapter/port công khai cho nhiều nhà cung cấp bên ngoài.

Một điểm mở rộng **có thể rất có giá trị** khi có biến thể đang hoạt động, yêu cầu tương thích, khách hàng ngoài hoặc khả năng hoán đổi đã được xác nhận. Nó trở thành ứng viên tổng quát hóa sớm khi:

1. Cấu trúc được xây để phục vụ biến thể chưa có hoặc chỉ xuất hiện trong giả định mơ hồ.
2. Tất cả đường chạy thực tế đều dùng cùng một hành vi.
3. Điểm mở rộng làm tăng các bước chuyển tiếp, trạng thái hoặc cấu hình nhưng chưa giảm chi phí thay đổi thực tế.
4. Nhóm phải bảo trì API và test cho các trường hợp chưa có người sử dụng.

**Câu hỏi quan trọng:** “Nếu ngày mai xóa điểm mở rộng, yêu cầu hiện có, bên sử dụng nào hoặc hợp đồng nào sẽ bị ảnh hưởng?” Câu trả lời cần dựa trên bằng chứng chứ không phải chỉ nhìn một cây thư mục.

### 1.1. Những hình thức thường bị nghi ngờ

| Dấu hiệu trong mã | Giả thuyết | Cần kiểm chứng gì? |
| --- | --- | --- |
| Interface có một implementation. | Có thể chỉ là lớp trung gian dự phòng. | Interface có bảo vệ port, ranh giới module hay hợp đồng ngoài không? |
| Abstract class không có subclass thực tế. | Có thể là abstraction chưa được dùng. | Có plugin nạp động hoặc subclass ở gói khác không? |
| Factory chỉ có một nhánh luôn được gọi. | Có thể thay bằng hàm trực tiếp. | Factory có quản lý vòng đời, dependency hoặc cấu hình thật không? |
| Registry nhận tên plugin nhưng chỉ đăng ký một tên. | Có thể đang mô phỏng hệ plugin chưa tồn tại. | Có đăng ký runtime ở nơi khác, kể cả bên ngoài repository, không? |
| Nhiều hook nhưng không có handler. | Có thể là điểm mở rộng chưa có consumer. | Hook có thuộc SDK, public API hoặc giao thức ổn định không? |
| Feature flag luôn bật một nhánh. | Có thể là cờ thử nghiệm đã hết vai trò. | Còn rollout, rollback, khách hàng đặc biệt hoặc lịch xóa cờ không? |
| Generic type có nhiều tham số nhưng chỉ một kiểu cụ thể. | Có thể đang phức tạp hóa API cho khả năng tương lai. | Có cam kết thư viện công khai hoặc type-level invariant cần bảo vệ không? |

**Một implementation** hoặc **không có override trong source đang nhìn** chỉ là *tín hiệu*, không phải bằng chứng cuối cùng. Plugin có thể nằm ngoài codebase, được tải qua cấu hình hoặc dùng bởi đối tác mà công cụ tìm tham chiếu tĩnh không thấy.

## 2. Vì sao tổng quát hóa sớm làm tăng chi phí bảo trì?

Giả sử người đọc chỉ muốn biết “phí vận chuyển được tính thế nào?”. Khi hệ thống có nhiều tầng dự phòng, họ phải đi qua:

~~~text
Controller
    ↓
ShippingFeeService
    ↓
ShippingFeeProviderFactory
    ↓
ShippingFeeRegistry
    ↓
ShippingFeeCalculator interface
    ↓
StandardShippingFeeCalculator
    ↓
Công thức thực tế
~~~

Dù luồng sản xuất luôn chỉ có một calculator, người đọc vẫn phải tìm implementation, quy tắc đăng ký, khả năng fallback và những tổ hợp cấu hình. Thêm một bước gián tiếp có thể hợp lý; **nhiều bước không phục vụ nhu cầu đã xác nhận** làm tăng gánh nặng tìm hiểu.

Các chi phí thường gặp gồm:

- **Chi phí nhận thức:** nhiều khái niệm phải hiểu trước khi tìm tới hành vi thật.
- **Chi phí thay đổi:** muốn sửa một phép tính nhỏ phải cập nhật interface, adapter, factory hoặc cấu hình nếu chúng bị ràng buộc.
- **Chi phí kiểm thử:** thêm các nhánh cấu hình, mock, đăng ký và trường hợp lỗi cho những biến thể không tồn tại.
- **Chi phí hợp đồng:** nếu abstraction được công khai quá sớm, việc đổi tên hoặc thu hẹp sau này có thể khó vì đã có consumer.
- **Chi phí thiết kế:** cố gắng đoán trục biến thiên tương lai khiến hệ thống đóng băng quanh một mô hình không đúng nhu cầu thật.

Tuy nhiên, **chi phí trừu tượng hóa không thể đo chỉ bằng số class**. Một adapter nhỏ cách ly một dịch vụ thanh toán có thể giảm coupling đáng kể. Vấn đề không nằm ở “có nhiều lớp” mà ở **lợi ích chưa được chứng minh có tương xứng với trách nhiệm bảo trì hay không**.

## 3. Ví dụ xuyên suốt: hệ thống tính phí giao hàng chỉ có một provider

Giả định bài toán đã được xác nhận:

- Sản phẩm hiện hỗ trợ **một cách tính phí giao hàng tiêu chuẩn**.
- Người dùng nhập khoảng cách **distanceKm** là số hữu hạn trong khoảng **0–10.000 km**.
- Phí nền **20.000 VND**, cộng **2.500 VND cho mỗi km làm tròn lên**.
- Trong phạm vi hiện tại, không có yêu cầu từ đối tác về plugin báo phí và không có kênh tính phí thứ hai.
- Caller cũ truyền mã provider **STANDARD**; các mã khác phải bị từ chối.

Đây là **ngữ cảnh minh họa**, không phải biểu phí sản phẩm thật. Tiền biểu diễn bằng số nguyên VND; miền đầu vào được giới hạn để các phép tính trong ví dụ nằm trong phạm vi số nguyên an toàn.

### 3.1. Phiên bản tổng quát hóa quá sớm

~~~typescript
type ShippingInput = Readonly<{
  distanceKm: number;
}>;

function assertValidShippingInput(input: ShippingInput): void {
  if (
    !Number.isFinite(input.distanceKm) ||
    input.distanceKm < 0 ||
    input.distanceKm > 10_000
  ) {
    throw new RangeError("INVALID_DISTANCE_KM");
  }
}

interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

class StandardShippingFeeCalculator
  implements ShippingFeeCalculator {
  calculate(input: ShippingInput): number {
    assertValidShippingInput(input);
    return 20_000 + Math.ceil(input.distanceKm) * 2_500;
  }
}

class ShippingFeeRegistry {
  private readonly calculators =
    new Map<string, ShippingFeeCalculator>();

  register(
    providerCode: string,
    calculator: ShippingFeeCalculator
  ): void {
    this.calculators.set(providerCode, calculator);
  }

  quote(
    providerCode: string,
    input: ShippingInput
  ): number {
    const calculator = this.calculators.get(providerCode);

    if (calculator === undefined) {
      throw new Error(
        "UNSUPPORTED_SHIPPING_PROVIDER: " + providerCode
      );
    }

    return calculator.calculate(input);
  }
}

const shippingFeeRegistry = new ShippingFeeRegistry();
shippingFeeRegistry.register(
  "STANDARD",
  new StandardShippingFeeCalculator()
);

function quoteShippingBefore(
  providerCode: string,
  input: ShippingInput
): number {
  return shippingFeeRegistry.quote(providerCode, input);
}
~~~

Trong ví dụ, **ShippingFeeCalculator** chỉ có một implementation, registry chỉ được đăng ký **STANDARD**, và không có đường chạy hợp lệ cho một provider khác. Người gọi vẫn phải đi qua registry và interface để đến một phép tính.

**Kết luận tạm thời:** registry và interface *có vẻ* không mang lại khả năng mở rộng đang được sử dụng. Nhưng trước khi xóa, phải tìm đủ bằng chứng về nơi đăng ký và consumer ngoài. Nếu một đối tác được quyền gọi **register** ở runtime, đây không còn là bài toán “một provider” như giả định.

### 3.2. Chi phí cụ thể trong ví dụ

| Thành phần | Hiện phục vụ điều gì? | Cần hỏi trước khi xóa |
| --- | --- | --- |
| **ShippingFeeCalculator** | Chuẩn hóa chữ ký cho các implementation có thể thêm. | Có hợp đồng cần thay calculator hoặc module khác phụ thuộc interface không? |
| **StandardShippingFeeCalculator** | Chứa phép tính phí đang dùng. | Có cần giữ class để tích hợp vào cơ chế dependency injection hiện có không? |
| **ShippingFeeRegistry** | Tra calculator theo một mã. | Có consumer nào có quyền đăng ký thêm mã khi ứng dụng đang chạy không? |
| **quoteShippingBefore** | Bọc registry cho caller. | Đây có phải API công khai cần giữ chữ ký hay chỉ là helper nội bộ? |
| **assertValidShippingInput** | Bảo vệ bất biến đầu vào. | Đây là quy tắc thật sự được dùng, không nên bỏ chỉ vì xóa registry. |

Không nên xóa **assertValidShippingInput** chỉ vì nó là một hàm riêng. Nó phục vụ **hợp đồng đầu vào hiện có**, khác với registry phục vụ một khả năng mở rộng chưa được chứng minh.

## 4. Tìm bằng chứng: thế nào là “không có bên sử dụng”?

Không có bên sử dụng (no consumer) nghĩa là **không tìm thấy đường đi hợp lệ đã được xác nhận** dùng khả năng mở rộng được thiết kế, sau khi đã xét cả mã nguồn, cấu hình, runtime và hợp đồng ngoài ở phạm vi kiểm soát.

Điều này **khác** với “IDE không tìm thấy references”. Một registry có thể được gọi thông qua reflection, module loader, dependency injection, cấu hình, plugin của khách hàng hoặc lời gọi API từ hệ thống khác.

### 4.1. Xem những điểm nào?

1. **Nơi tạo và nơi đăng ký:** có bao nhiêu implementation thực sự được khởi tạo và đăng ký? Có đường đăng ký từ cấu hình hoặc bên ngoài không?
2. **Nơi gọi và đường phụ thuộc:** caller trực tiếp có dùng hành vi tùy biến không, hay chỉ dùng một instance cố định?
3. **Các nhánh cấu hình và feature flag:** biến thể có bật ở môi trường, tenant, vùng triển khai hoặc phiên bản cũ nào không?
4. **Public contract và SDK:** interface, hook, event hoặc phương thức register có được công bố cho người dùng ngoài repository không?
5. **Test và ví dụ:** consumer chỉ xuất hiện trong test, nhưng test ấy bảo vệ hợp đồng công khai hay chỉ mô phỏng một biến thể chưa có?
6. **Lịch sử yêu cầu và thay đổi:** có nhu cầu đã được phê duyệt, lịch bàn giao hoặc sự cố từng buộc thêm biến thể không?
7. **Quan sát runtime:** có thể thu thập các mã provider, tên plugin hoặc số lần hook được gọi ở phạm vi phù hợp không?

**Không thấy đường dùng** sau một lần tìm kiếm chỉ chứng minh điều tra ban đầu còn hạn chế. Với thư viện công khai hoặc hệ thống plugin, luôn cần kiểm tra **bên sử dụng ngoài repository** trước khi xóa.

### 4.2. Ma trận bằng chứng

| Bằng chứng | Gợi ý rằng điểm mở rộng chưa cần | Gợi ý rằng nên giữ hoặc điều tra thêm |
| --- | --- | --- |
| Implementation | Một class nội bộ, không có kế hoạch biến thể. | Có nhiều biến thể chạy ở môi trường khác nhau. |
| Registry | Chỉ đăng ký STANDARD trong mọi điểm khởi tạo đã biết. | Module ngoài có thể register hoặc nạp plugin theo cấu hình. |
| Call site | Mọi caller truyền hằng STANDARD. | Caller truyền provider theo tenant hoặc request có hợp đồng. |
| Hợp đồng | API chỉ là helper nội bộ, không xuất bản. | Có SDK, plugin contract, serialization hoặc client bên ngoài. |
| Yêu cầu | Chỉ có câu nói “sau này có thể thêm”. | Có tiêu chí chấp nhận, chủ sở hữu và mốc nhu cầu rõ. |
| Lịch sử thay đổi | Registry không bao giờ được dùng cho biến thể khác. | Đã từng có nhiều provider hoặc kế hoạch rollback đang hoạt động. |
| Runtime | Không thấy provider nào ngoài STANDARD trong khoảng quan sát phù hợp. | Quan sát thiếu các tenant ít dùng, job định kỳ hoặc môi trường cũ. |

**Khoảng không thấy lưu lượng không tự chứng minh an toàn để xóa.** Ví dụ một plugin dùng theo quý có thể không chạy trong 30 ngày. Cần hiểu chu kỳ sử dụng và phạm vi dữ liệu quan sát.

### 4.3. Câu hỏi hỏi đúng người

Thay vì hỏi chung “có ai dùng không?”, hãy hỏi cụ thể:

- Khách hàng hay nhóm nào **được phép** cài calculator ngoài bản phát hành?
- Những provider nào **đã đăng ký** ở production, staging, môi trường on-premise?
- Có cam kết API cho **register** hoặc interface **ShippingFeeCalculator** không?
- Có yêu cầu sản phẩm **đã được chấp nhận** về provider thứ hai, hay mới là ý tưởng?
- Nếu chuyển sang một hàm trực tiếp, **ai phải thay đổi cách tích hợp**?

Câu trả lời và tài liệu liên quan tạo cơ sở để tránh xóa nhầm một điểm mở rộng thực sự có người sử dụng.

## 5. Tối giản thiết kế khi bằng chứng cho phép

Giả sử đã xác nhận mọi đường chạy hợp lệ chỉ tính phí STANDARD, không có plugin ngoài, registry không thuộc hợp đồng công khai và không có biến thể đã cam kết. Khi đó, có thể giữ **hành vi hiện tại** trong một hàm rõ tên:

~~~typescript
function calculateStandardShippingFee(
  input: ShippingInput
): number {
  assertValidShippingInput(input);
  return 20_000 + Math.ceil(input.distanceKm) * 2_500;
}
~~~

Phần tính phí dễ tìm và không cần lần qua interface, registry hoặc factory. **Dễ đổi** không nhất thiết nghĩa là **có sẵn cấu trúc plugin**; nhiều khi một hàm nhỏ, thuần và có test cho phép thay đổi an toàn hơn.

### 5.1. Nếu còn caller dùng chữ ký cũ, giữ wrapper tương thích

Một đường chuyển tiếp có thể giữ mã lỗi và chữ ký:

~~~typescript
function quoteShippingAfter(
  providerCode: string,
  input: ShippingInput
): number {
  if (providerCode !== "STANDARD") {
    throw new Error(
      "UNSUPPORTED_SHIPPING_PROVIDER: " + providerCode
    );
  }

  return calculateStandardShippingFee(input);
}
~~~

Đây là lớp tương thích ở mức hàm: mã provider không hợp lệ vẫn bị từ chối **trước khi** kiểm tra đầu vào, giống ví dụ ban đầu, và provider STANDARD vẫn đi qua cùng công thức và validation.

Sau khi di chuyển các caller nội bộ sang **calculateStandardShippingFee**, có thể quyết định có nên giữ wrapper hay không theo hợp đồng công khai. Đừng xóa **quoteShippingAfter** chỉ vì muốn đạt mục tiêu “ít file nhất” nếu bên ngoài vẫn dùng chữ ký đó.

### 5.2. Sơ đồ trước–sau

~~~mermaid
flowchart LR
  subgraph Before["Trước: khả năng mở rộng chưa được sử dụng"]
    A["Caller"] --> B["Registry"]
    B --> C["ShippingFeeCalculator"]
    C --> D["Standard calculator"]
  end
  subgraph After["Sau: chỉ còn nhu cầu đã xác nhận"]
    E["Caller nội bộ"] --> F["calculateStandardShippingFee"]
    G["Caller API cũ nếu cần"] --> H["Wrapper tương thích"]
    H --> F
  end
~~~

Điểm khác biệt chính là **nơi chứa quy tắc đã trở nên trực tiếp hơn**, trong khi đầu vào hợp lệ và kết quả nghiệp vụ vẫn được giữ. Wrapper chỉ tồn tại nếu có lý do tương thích, không phải một tầng trung gian bắt buộc mới.

### 5.3. Kỹ thuật refactoring phù hợp

Tùy cấu trúc thực tế, có thể sử dụng:

- **Inline Class / Inline Function:** bỏ lớp chỉ chuyển tiếp và đặt hành vi ở nơi gọi hoặc module đúng trách nhiệm.
- **Collapse Hierarchy:** khi lớp cha/trừu tượng và lớp con không còn phân tách trách nhiệm có ích.
- **Remove Middle Man:** khi lớp trung gian chỉ delegate mà không bảo vệ ranh giới thật.
- **Remove Parameter:** khi mọi caller truyền cùng một tham số không còn ý nghĩa lựa chọn, sau khi kiểm chứng tương thích.
- **Remove Dead Code:** khi nhánh hoặc hook thực sự không thể được dùng trong phạm vi hợp đồng.
- **Replace Conditional with a direct call:** khi factory/registry không còn biến thể hợp lệ.

Đây là **những phương án**, không phải danh sách cần thực hiện hết. Nếu abstraction còn bảo vệ hợp đồng, tính mở rộng, quyền truy cập hoặc vòng đời, xóa nó có thể làm thiết kế tệ hơn.

## 6. Kiểm thử trước–sau để không làm mất hành vi

Nếu mục tiêu là **refactoring giữ nguyên hành vi**, test phải bảo vệ cả đầu ra và trường hợp lỗi, không chỉ đường thành công.

### 6.1. Bảng quyết định cho ví dụ phí vận chuyển

| ID | Provider | distanceKm | Kết quả mong đợi | Điều bảo vệ |
| --- | --- | ---: | --- | --- |
| A | STANDARD | 0 | 20.000 VND | Phí nền, không phụ phí quãng đường. |
| B | STANDARD | 0,2 | 22.500 VND | Làm tròn lên bậc 1 km. |
| C | STANDARD | 1 | 22.500 VND | Đúng bậc nguyên không cộng thừa. |
| D | STANDARD | 2,1 | 27.500 VND | Làm tròn lên bậc 3 km. |
| E | STANDARD | -1 | RangeError: INVALID_DISTANCE_KM | Đầu vào âm bị từ chối. |
| F | STANDARD | NaN | RangeError: INVALID_DISTANCE_KM | Không nhận giá trị không hữu hạn. |
| G | EXPRESS | 1 | Error: UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS | Không tự tạo biến thể mới. |
| H | EXPRESS | -1 | Lỗi provider không hỗ trợ | Giữ ưu tiên lỗi provider trước lỗi khoảng cách. |

Các kết quả này được tính từ **quy tắc minh họa**, không lấy từ hàm mới làm expected. Với hệ thống thật, bảng cần xuất phát từ đặc tả đã được xác nhận.

### 6.2. Test theo đặc tả và test so sánh phiên bản

~~~typescript
type ShippingFixture = Readonly<{
  distanceKm: number;
  expectedVnd: number;
}>;

const fixtures: ShippingFixture[] = [
  { distanceKm: 0, expectedVnd: 20_000 },
  { distanceKm: 0.2, expectedVnd: 22_500 },
  { distanceKm: 1, expectedVnd: 22_500 },
  { distanceKm: 2.1, expectedVnd: 27_500 }
];

for (const testCase of fixtures) {
  it("keeps STANDARD fee at " + testCase.distanceKm + " km", () => {
    const input = { distanceKm: testCase.distanceKm };

    expect(quoteShippingBefore("STANDARD", input))
      .toBe(testCase.expectedVnd);
    expect(quoteShippingAfter("STANDARD", input))
      .toBe(testCase.expectedVnd);
    expect(calculateStandardShippingFee(input))
      .toBe(testCase.expectedVnd);
  });
}
~~~

Đây là test theo phong cách Jest/Vitest; ví dụ giả định các hàm trong bài cùng được khai báo hoặc import hợp lệ. Test **before** và **after** cùng đối chiếu với expected **độc lập**, nên nếu mã cũ đã sai hợp đồng, test sẽ cho thấy sai lệch chứ không hợp thức hóa nó.

### 6.3. Test cho trường hợp lỗi và thứ tự kiểm tra

~~~typescript
it("rejects an unknown provider before inspecting the distance", () => {
  expect(() =>
    quoteShippingBefore("EXPRESS", { distanceKm: -1 })
  ).toThrow("UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS");

  expect(() =>
    quoteShippingAfter("EXPRESS", { distanceKm: -1 })
  ).toThrow("UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS");
});

it("rejects a bad distance for STANDARD", () => {
  expect(() =>
    calculateStandardShippingFee({ distanceKm: Number.NaN })
  ).toThrow(RangeError);

  expect(() =>
    quoteShippingAfter("STANDARD", { distanceKm: -1 })
  ).toThrow("INVALID_DISTANCE_KM");
});
~~~

Giữ **thứ tự lỗi** là quan trọng nếu mã lỗi và thông điệp thuộc hợp đồng công khai. Một refactor đặt validation khoảng cách trước kiểm tra provider có thể làm trường hợp H trả lỗi khác và gây thay đổi hành vi.

Nếu registry có các side effect như ghi log đăng ký, cache hoặc dependency lifecycle, cũng phải kiểm tra liệu những side effect đó có thực sự thuộc hợp đồng hay là chi tiết có thể loại bỏ.

### 6.4. Differential test không thay thế đặc tả

Có thể chạy cùng hàng trăm giá trị khoảng cách hợp lệ qua hai phiên bản rồi so sánh. Test này hữu ích phát hiện sai lệch sau refactor, nhưng **nếu hai phiên bản cùng sai một quy tắc làm tròn, chúng vẫn có thể cho kết quả giống nhau**. Vì thế cần test biên với expected từ đặc tả, nhất là các mốc 0, 1, vừa quá số nguyên và giá trị giới hạn.

Với hàm có I/O, phép so sánh phải xem xét **trạng thái lưu trữ, thứ tự gọi quan trọng, số lần phát sự kiện và ngoại lệ**, không chỉ giá trị trả về.

## 7. Không có consumer trong code chưa chắc không có consumer ngoài code

Một bước rút gọn có thể an toàn với helper nội bộ nhưng nguy hiểm với **thư viện, SDK, plugin host hoặc public API**.

### 7.1. Reflection và dynamic loading

Một plugin có thể được nạp dựa trên chuỗi tên class hoặc metadata cấu hình. Khi đó, tìm kiếm references trong IDE có thể không thấy lời gọi trực tiếp. Interface có một implementation trong repository vẫn có thể có hàng chục implementation do khách hàng cung cấp.

**Biện pháp:** kiểm tra tài liệu tích hợp, sơ đồ khởi tạo, danh mục plugin được phép, các bản phân phối và cách cấu hình ở môi trường liên quan. Nếu không đủ thông tin, không tuyên bố an toàn để xóa.

### 7.2. Dependency injection và test doubles

Một interface có thể chỉ có một implementation trong sản xuất, nhưng được dùng để thay bằng fake trong test. **Việc có fake không tự động chứng minh abstraction nên tồn tại**; trong nhiều ngôn ngữ có thể tiêm một hàm hoặc một đối tượng đơn giản. Tuy nhiên, nếu interface là **port thực sự** giữa domain và hệ thống ngoài, nó bảo vệ hướng phụ thuộc và khả năng test.

Ví dụ, **PaymentGateway** có thể chỉ có một nhà cung cấp thanh toán hiện tại. Domain không nên buộc import trực tiếp SDK bên ngoài nếu cần giữ một hợp đồng ổn định về lệnh, lỗi, retry hoặc thời điểm xác nhận. Một interface ở đây có thể hoàn toàn hợp lý dù chỉ có một implementation production.

### 7.3. Rollout và rollback

Một feature flag luôn bật nhánh mới trong đa số request có thể vẫn cần cho **khách hàng chưa chuyển đổi**, **rollback vận hành** hoặc **triển khai đa vùng**. Chỉ xem nó là dead code khi vòng đời cờ đã kết thúc, không còn consumer được hỗ trợ và có bằng chứng từ nhóm vận hành.

### 7.4. Hợp đồng phiên bản

Adapter V1 và V2 có thể cùng tồn tại, dù telemetry gần đây chỉ thấy V2. Nếu API cam kết hỗ trợ V1 tới một ngày cụ thể hoặc một số tenant định kỳ sử dụng, việc xóa V1 sớm là thay đổi tương thích. Cần lộ trình deprecation và thông báo đúng hợp đồng.

**Bài học:** một điểm mở rộng có thể không có *lưu lượng quan sát được* nhưng vẫn có *nghĩa vụ tồn tại*. Hai khía cạnh này phải được kiểm tra riêng.

## 8. “Chưa có nhu cầu hiện tại” cần hiểu chính xác thế nào?

Nhu cầu hiện tại không chỉ là số lần gọi trong tuần này. Nó có thể gồm:

- **Yêu cầu đang triển khai:** có test chấp nhận, owner và phạm vi rõ ràng.
- **Hợp đồng đã ký hoặc đã công bố:** điểm mở rộng là quyền của consumer ngoài dù họ ít dùng.
- **Nghĩa vụ vận hành:** dự phòng/rollback, khả năng di chuyển dữ liệu hoặc tích hợp bắt buộc.
- **Ranh giới kiến trúc có chủ đích:** cách ly phụ thuộc với SDK, hạ tầng hoặc hệ thống có vòng đời độc lập.
- **Biến thể thực tế nhưng hiếm gặp:** một job chạy hàng quý, tenant đặc biệt hoặc triển khai offline.

Ngược lại, những phát biểu như **“có thể sau này thêm nhiều provider”**, **“nếu một ngày cần AI/ML thì sao”** hay **“framework nên tổng quát để dùng lại ở dự án chưa biết”** chưa phải yêu cầu đủ cụ thể để tự động biện minh cho một registry và hệ plugin có chi phí bảo trì.

Một tiêu chí hữu ích: **có thể viết một test chấp nhận có ý nghĩa cho consumer/nhu cầu đó ngay bây giờ không?** Nếu chỉ có thể viết test mô phỏng một giả định tùy tiện, rủi ro tổng quát hóa sớm cao hơn. Nhưng vẫn cần xét trường hợp ranh giới kiến trúc hợp lệ dù biến thể chưa xuất hiện.

## 9. Trừu tượng hóa muộn không có nghĩa từ chối mọi khả năng thay đổi

Có một điểm cân bằng quan trọng: **YAGNI** (You Aren't Gonna Need It) khuyên không hiện thực hóa chức năng chưa cần, nhưng không yêu cầu cố tình viết mã khó mở rộng hoặc sao chép tri thức. Thiết kế đơn giản vẫn có thể tạo đường phát triển:

- Dùng **tên theo ý định**, chẳng hạn calculateStandardShippingFee, thay vì hàm chung chung **process**.
- Giữ **phép tính thuần** tách khỏi I/O để dễ viết test.
- Đặt **bất biến đầu vào** tại ranh giới phù hợp.
- Giảm coupling giữa chính sách và hạ tầng, tránh truyền SDK ngoại vi xuyên domain.
- Không công khai API plugin quá sớm khi chưa rõ yêu cầu.
- Khi biến thể thứ hai xuất hiện, so sánh hai biến thể thật trước khi trích xuất cơ chế chung.

Có thể hình dung đường tiến hóa:

~~~mermaid
flowchart TD
  A["Một nhu cầu đã xác nhận"] --> B["Hàm cụ thể, test đầy đủ"]
  B --> C{"Biến thể thứ hai được chấp nhận?"}
  C -->|Chưa| D["Giữ thiết kế đơn giản"]
  C -->|Có| E["So sánh hành vi thật của hai biến thể"]
  E --> F["Xác định phần chung và khác"]
  F --> G["Chọn interface/strategy/registry nếu có lợi"]
~~~

Khi biến thể thứ hai đến, chưa chắc giải pháp đúng là plugin registry. Hai hàm có tên rõ hoặc một policy theo enum có thể đủ. Quyết định phụ thuộc mức biến thiên, chủ sở hữu, nhu cầu thay implementation ở runtime và tác động tương thích.

## 10. Phân biệt tổng quát hóa sớm và các code smell gần nhau

| Code smell | Mối liên hệ có thể gặp | Điểm cần phân biệt |
| --- | --- | --- |
| **Lazy Class** | Một lớp dự phòng chỉ tồn tại để dành chỗ cho mở rộng. | Lớp ít dòng nhưng bảo vệ hợp đồng hoặc bất biến vẫn có giá trị. |
| **Middle Man** | Các lớp chuyển tiếp giữa caller và một implementation duy nhất. | Delegate có thể là adapter/port hợp lệ, không chỉ là bước nhảy thừa. |
| **Speculative Generality** | Interface, subclass hoặc tham số chưa có người dùng. | Cần xác minh consumer ngoài và yêu cầu đã được cam kết. |
| **Long Parameter List** | Một framework nhận nhiều option để dự đoán mọi biến thể. | Parameter object chỉ giúp đọc; không chữa nhầm trục mở rộng. |
| **Large Class** | Một registry/framework chung chứa quá nhiều chiến lược chưa dùng. | Xóa một số strategy không thay thế việc xét trách nhiệm của framework. |
| **Duplicate Code** | Đội tạo abstraction quá sớm để tránh hai đoạn giống nhau tình cờ. | Chỉ chia sẻ tri thức thực sự cùng lý do thay đổi. |
| **Feature Envy** | Cơ chế plugin phải đọc và điều khiển quá nhiều chi tiết của domain. | Một adapter đọc dữ liệu để chuyển đổi có thể vẫn đúng trách nhiệm. |
| **Shotgun Surgery** | Sửa một nhu cầu buộc cập nhật interface, factory, registry, config và nhiều adapter. | Cập nhật nhiều tầng vì hợp đồng thật chưa chắc là smell. |

Điểm cốt lõi của bài là **điểm mở rộng chưa dùng**. Đừng chuyển sang tái cấu trúc mọi vấn đề về inheritance, dependency injection hoặc số class nếu không có bằng chứng rằng chúng gắn với rủi ro bảo trì cụ thể.

## 11. Khi nào một interface có một implementation vẫn đáng giữ?

### 11.1. Cách ly hệ thống ngoài

Một **EmailSender** hoặc **PaymentGateway** có một implementation production nhưng domain cần dùng lệnh gửi hoặc thanh toán mà không phụ thuộc trực tiếp SDK bên thứ ba. Interface có thể là **port của kiến trúc**, không phải lời hứa sẽ có nhiều provider.

Ở đây consumer hiện tại là **domain/application service**, và lợi ích là bảo vệ hợp đồng cùng hướng phụ thuộc, không nhất thiết là đa hình runtime.

### 11.2. Bảo vệ một API được công bố

Một thư viện cho phép người dùng tạo **CustomFormatter** qua một interface, dù repository chỉ có formatter mặc định, có thể đã có consumer bên ngoài. Không được dựa vào số implementation trong repository để kết luận không dùng.

### 11.3. Ràng buộc an toàn hoặc vòng đời

Một đối tượng nhỏ điều khiển tài nguyên **open/close**, **begin/commit/rollback** hoặc chuyển trạng thái có thể ngăn caller dùng sai chu trình. Nó không “tổng quát hóa sớm” chỉ vì ít code và có một implementation.

### 11.4. Thay thế đã có tiêu chí rõ

Nếu backlog đã xác nhận sẽ hỗ trợ thêm nhà vận chuyển trong phiên bản đang triển khai, có người chịu trách nhiệm, giao diện dữ liệu và tiêu chí test, việc chuẩn bị một port nhỏ có thể hợp lý. Nhưng không nhất thiết phải triển khai **discovery service**, **dynamic registry** và cấu hình plugin tổng quát ngay khi chưa biết các biến thể thật.

**Kết luận trung gian:** sự đơn giản và khả năng mở rộng không phải hai phía đối lập. Có thể giữ **ranh giới cần thiết** và bỏ **cơ chế dự phòng chưa được dùng**.

## 12. Chứng cứ phủ định khó hơn chứng cứ khẳng định

Để chứng minh “có người dùng”, chỉ cần tìm được một consumer hợp lệ. Để chứng minh “không có ai dùng”, phải xác định **phạm vi quan sát**.

Một báo cáo chẩn đoán nên viết:

> Trong phạm vi ứng dụng nội bộ và các môi trường triển khai đã kiểm tra, chỉ có provider STANDARD được đăng ký. API register không nằm trong hợp đồng công khai theo tài liệu phiên bản hiện tại. Nhóm sản phẩm xác nhận không có provider thứ hai trong phạm vi đang cam kết. Chưa phát hiện consumer bên ngoài, và có test bảo vệ hành vi STANDARD trước khi giản lược registry.

Tránh câu tuyệt đối kiểu “interface này vô dụng vì Find Usages = 0”. Nó bỏ qua nạp động, plugin bên ngoài, metadata và môi trường chưa quan sát.

### 12.1. Thứ tự ưu tiên thu thập bằng chứng

1. **Xác định trách nhiệm/owner:** điểm mở rộng do ai đưa vào, phục vụ hợp đồng nào?
2. **Xác minh đường sử dụng hiện tại:** tìm nơi khởi tạo, đăng ký, cấu hình và truyền biến thể.
3. **Kiểm tra phạm vi ngoài repository:** SDK, consumer khác, on-premise, deployment và plugin.
4. **Kiểm tra nguồn thay đổi:** lịch sử, ticket đã chấp nhận, sự cố, yêu cầu version.
5. **Lượng hóa chi phí:** có bao nhiêu tầng chỉ để chuyển tiếp, bao nhiêu cấu hình chưa dùng, bao nhiêu test mang tính giả lập?
6. **Thử thiết kế nhỏ hơn:** mô tả cách giữ đúng hợp đồng với ít gián tiếp hơn; tính chi phí migration.

Nếu bước 3 còn chưa rõ mà cấu trúc có thể là public contract, nên **đánh dấu chưa đủ bằng chứng**, không vội xóa.

## 13. Chỉ số hỗ trợ quyết định, không phải ngưỡng bắt buộc

| Tín hiệu | Ý nghĩa có thể có | Giới hạn |
| --- | --- | --- |
| **Số implementation thực tế** | Một implementation có thể gợi ý chưa có đa hình được dùng. | Implementation ngoài repository hoặc trong plugin có thể không được đếm. |
| **Số registration runtime** | Cho biết các biến thể đang được nạp. | Dữ liệu quan sát thiếu môi trường/chu kỳ sử dụng có thể đánh lừa. |
| **Số override/callback handler** | Không có override là dấu hiệu cần xem xét hook. | Hook public có thể được người dùng bên ngoài triển khai. |
| **Số bước gián tiếp tới hành vi** | Có thể phản ánh chi phí đọc mã. | Mỗi bước có thể bảo vệ một ranh giới hợp đồng thật. |
| **Số cấu hình/feature flag chưa thay đổi** | Gợi ý cơ chế dự phòng không còn cần thiết. | Có thể là nghĩa vụ rollout hoặc rollback. |
| **Churn khi sửa một chính sách** | Nếu phải sửa nhiều nơi chỉ để chuyển qua cùng một hàm, có thể đang phức tạp hóa. | Thay đổi xuyên tầng hợp lệ không tự là Shotgun Surgery. |
| **Số test của biến thể giả định** | Giúp cân nhắc chi phí bảo trì cho hành vi chưa có consumer. | Test giả lập cũng có thể bảo vệ một contract đang công bố. |
| **Thời gian hiểu và sửa lỗi** | Phản ánh lợi ích của luồng trực tiếp hơn. | Cần ví dụ và nhận xét từ review, không suy từ cảm giác đơn lẻ. |

Không có ngưỡng như “interface một implementation phải xóa” hoặc “registry chỉ có hai provider mới xứng đáng”. Mức trừu tượng phù hợp được quyết định theo **bằng chứng, rủi ro và quyền sở hữu**.

## 14. Quy trình refactoring an toàn để bỏ điểm mở rộng thừa

### Bước 1 — Đặt giả thuyết thật cụ thể

Ví dụ: **“ShippingFeeRegistry chỉ phục vụ STANDARD trong các môi trường hỗ trợ; API đăng ký plugin không thuộc hợp đồng, nên có thể thay bằng hàm tính phí trực tiếp.”**

Giả thuyết cụ thể giúp biết phải tìm bằng chứng gì; tránh đánh giá chung chung rằng “kiến trúc bị over-engineering”.

### Bước 2 — Xác minh quyền sở hữu và consumer

Tìm điểm đăng ký, đường gọi và cơ chế nạp động; kiểm tra hợp đồng với nhóm tích hợp. Xác định có consumer ngoài repository không. Nếu không đủ bằng chứng, dừng việc xóa và báo rõ phần chưa biết.

### Bước 3 — Ghi hợp đồng hành vi hiện tại

Lập ma trận input/output/lỗi, thứ tự validation và side effect. Với ví dụ, giữ phí nền, làm tròn lên từng km, khoảng đầu vào hợp lệ và lỗi provider chưa hỗ trợ. Xác định những hành vi đang sai đặc tả nếu có, để xử lý thành thay đổi nghiệp vụ riêng.

### Bước 4 — Viết test bảo vệ theo đặc tả và đường cũ

Test giá trị biên, input sai, consumer chính. Nếu có code cũ khó hiểu, characterization test giúp xác định hành vi hiện tại; nhưng không coi bug cũ là đặc tả đúng. Khi có API công khai, thêm contract test thích hợp.

### Bước 5 — Tạo đường thực thi trực tiếp

Trích xuất công thức thành **calculateStandardShippingFee**. Giữ wrapper cũ khi cần. Di chuyển caller nội bộ từng bước; không đổi đơn vị tiền, mã lỗi hay cơ chế logging chỉ để “làm sạch” code.

### Bước 6 — Xóa registry/interface khi không còn nghĩa vụ

Chỉ bỏ các class, cấu hình, hook và test liên quan khi không còn caller/hợp đồng cần chúng. Đừng xóa factory quản lý tài nguyên nếu nó còn thực hiện trách nhiệm vòng đời thật.

### Bước 7 — Kiểm chứng lại

Chạy typecheck, unit test, integration/contract test liên quan; kiểm tra đường chạy ở môi trường phù hợp và test biên. Xem liệu các caller còn phụ thuộc vào tên provider không và có wrapper cần lập kế hoạch deprecation không.

### Bước 8 — Đánh giá sau thay đổi

Luồng đọc code có ngắn hơn? Việc sửa phí chỉ cần một điểm đúng trách nhiệm? Test nghiệp vụ còn đầy đủ? Có làm rò SDK, giao thức hoặc chi tiết hạ tầng vào domain không? Nếu câu trả lời bất lợi, cân nhắc giữ một ranh giới nhỏ thay vì loại bỏ tất cả trừu tượng.

## 15. Các phản ví dụ giúp tránh xóa nhầm

### 15.1. Interface cho thanh toán chỉ có một gateway

Một ứng dụng hiện chỉ tích hợp một nhà cung cấp thanh toán. **PaymentGateway** vẫn giúp application service phụ thuộc vào hợp đồng nghiệp vụ về **authorize**, **capture**, **refund**, lỗi và idempotency thay vì import SDK nhà cung cấp.

**Hướng phân tích:** Interface có consumer hiện tại và bảo vệ ranh giới thật; một implementation không chứng minh tổng quát hóa sớm. Có thể giữ port nhỏ, không cần xây registry hỗ trợ hàng trăm gateway giả định.

### 15.2. Hook không có handler nội bộ nhưng được public SDK công bố

SDK cho phép các plugin khai báo **onOrderConfirmed**, nhưng repository chính không chứa plugin nào.

**Hướng phân tích:** Find Usages có thể không thấy consumer ngoài. Cần xem tài liệu SDK, cam kết version và các plugin đang triển khai. Xóa hook có thể là breaking change, kể cả telemetry ít.

### 15.3. Factory chỉ trả một loại nhưng tạo tài nguyên đúng vòng đời

~~~typescript
class DatabaseConnectionFactory {
  create(): DatabaseConnection {
    // Ví dụ hợp đồng giả định: thiết lập cấu hình và vòng đời.
    throw new Error("Implementation omitted");
  }
}
~~~

Nếu factory thực sự quản lý cấu hình bảo mật, connection pooling hoặc scope giao dịch, nó đang thực hiện trách nhiệm khác với “chọn nhiều subclass”. Đừng xóa chỉ vì hiện có một loại DatabaseConnection.

### 15.4. Strategy thứ hai được phê duyệt trong một yêu cầu cụ thể

Nhóm đã xác nhận hai biến thể thực sự khác về quy tắc và có test chấp nhận, thời điểm triển khai và owner rõ. Một strategy interface đơn giản có thể giúp tách trách nhiệm. Đây không phải mở rộng hoàn toàn tưởng tượng.

**Nhưng:** vẫn cần thử hai hàm cụ thể trước khi dựng một hệ plugin động phức tạp; mức mở rộng phải tương xứng.

### 15.5. Registry chưa được dùng ở runtime nhưng có nghĩa vụ rollback

Một thuật toán mới đã phủ 99,9% lưu lượng, cờ chọn thuật toán cũ gần như không được kích hoạt. Trong thời gian rollback bắt buộc, cờ vẫn có giá trị vận hành.

**Hướng phân tích:** Không được coi “rất ít dùng” là “không cần”. Xác nhận vòng đời cờ và điều kiện gỡ với owner.

## 16. Các sai lầm thường gặp khi chẩn đoán

### 16.1. Đồng nhất ít implementation với abstraction thừa

Một port có một implementation vẫn có thể cách ly hạ tầng. **Giải pháp:** kiểm tra *người tiêu thụ hợp đồng và hướng phụ thuộc*, không chỉ số class con.

### 16.2. Xóa theo kết quả tìm kiếm tĩnh duy nhất

Reflection, cấu hình hoặc plugin ngoài có thể không xuất hiện trong references. **Giải pháp:** xác định phạm vi hỗ trợ và xác minh runtime/consumer ngoài.

### 16.3. Giữ mọi extension point vì “một ngày nào đó”

Một giả định không có owner và test chấp nhận không đủ để duy trì framework phức tạp. **Giải pháp:** yêu cầu một lý do hiện hữu và chi phí thực tế được cân nhắc.

### 16.4. Xóa abstraction nhưng làm mất validation

Registry có thể không cần, nhưng kiểm tra input là bất biến hiện hành. **Giải pháp:** phân biệt cấu trúc dự phòng với trách nhiệm đang bảo vệ hợp đồng.

### 16.5. Đơn giản hóa đồng thời thay đổi logic nghiệp vụ

Chuyển Math.ceil thành Math.round hoặc bỏ kiểm tra provider khiến kết quả khác. **Giải pháp:** tách refactoring khỏi sửa lỗi/chính sách; giữ bảng hành vi và test biên.

### 16.6. Xóa interface rồi rò phụ thuộc ra toàn hệ thống

Domain bắt đầu import SDK mạng hoặc database. **Giải pháp:** có thể giữ port hạ tầng cần thiết, chỉ bỏ registry biến thể chưa được dùng.

### 16.7. Tạo một GenericService mới thay nhiều lớp trung gian

Một lớp “đa năng” chứa nhiều cờ, callback và cấu hình có thể vẫn là tổng quát hóa sớm dưới tên khác. **Giải pháp:** chọn API cụ thể, tên theo ý định và một trách nhiệm rõ ràng.

## 17. Bài tập tự đánh giá

### Tình huống A — Một strategy trong ứng dụng nội bộ

Hệ thống có interface **PriceRule**, một class **DefaultPriceRule**, một registry và cấu hình **PRICE_RULE_KIND=DEFAULT**. Mọi môi trường đã kiểm tra chỉ có DEFAULT; không có tài liệu plugin hoặc yêu cầu biến thể.

**Câu hỏi:** Có thể đề xuất loại bỏ interface và registry ngay không?

**Hướng phân tích:** Đây là **ứng viên mạnh** cho giản lược, nhưng trước khi thực hiện cần xác nhận consumer ngoài, cách nạp động, quyền sở hữu hợp đồng và yêu cầu hiện tại. Nếu không có nghĩa vụ đó, có thể dùng một hàm chính sách trực tiếp, giữ test và hành vi. Không coi việc không có consumer trong một file là chứng minh đầy đủ.

### Tình huống B — Interface duy nhất nhưng bảo vệ hệ thống thanh toán

Một service chỉ dùng một **PaymentGateway**. Interface mô tả lỗi và hành vi mà domain phụ thuộc; implementation gọi SDK nhà cung cấp.

**Hướng phân tích:** Nên cân nhắc giữ port vì có consumer hiện tại và ranh giới phụ thuộc thực tế. Có thể không cần registry đa gateway, nhưng không nên để domain import SDK chỉ để bỏ một interface.

### Tình huống C — Hook không có callback trong repository

Framework có **onBeforePublish** nhưng không có handler trong source chính. Tài liệu SDK công khai cho phép khách hàng tự viết plugin.

**Hướng phân tích:** Không được kết luận hook vô dụng. Kiểm tra consumer ngoài, cam kết tương thích, lịch phiên bản và lộ trình deprecation. Việc xóa có thể phá vỡ hợp đồng dù tìm tham chiếu tĩnh bằng 0.

### Tình huống D — Tên cấu hình luôn là giá trị mặc định

Trong ba tháng, feature flag **USE_NEW_RATE_ENGINE** luôn true ở các môi trường được theo dõi. Nhóm muốn xóa nhánh cũ.

**Hướng phân tích:** Cần hỏi về rollout, khả năng rollback, các môi trường không được theo dõi và nghĩa vụ hỗ trợ phiên bản cũ. Nếu đã kết thúc vòng đời cờ và không còn consumer, hãy xóa có kiểm soát, kèm test cho nhánh mới. Ba tháng quan sát không tự đủ với mọi hệ thống.

### Tình huống E — Test trước–sau bắt lỗi không rõ ràng

Sau khi xóa registry, một provider không hỗ trợ được xử lý bằng cách tự dùng STANDARD thay vì báo lỗi. Những unit test tính phí STANDARD vẫn xanh.

**Hướng phân tích:** Đây là thay đổi hợp đồng. Cần test provider lạ và ưu tiên lỗi, hoặc đưa cơ chế từ chối vào wrapper tương thích. Đơn giản hóa không đồng nghĩa cho phép fallback ngầm.

### Tình huống F — Provider thứ hai vừa được xác nhận

Sản phẩm chuẩn bị thêm PARTNER với công thức phí khác, có tài liệu và test chấp nhận. Nhóm đề xuất tái tạo toàn bộ plugin framework cũ với dynamic registry, reflection và cấu hình 12 lựa chọn.

**Hướng phân tích:** Một nhu cầu thứ hai có thật làm **biến thể trở thành yêu cầu**, nhưng không tự chứng minh cần cơ chế plugin động. So sánh hai chính sách, có thể dùng hai hàm hoặc strategy đơn giản; chỉ thêm registry nếu có yêu cầu đăng ký/nạp biến thể độc lập ở runtime.

### Tình huống G — Nhiều lớp chuyển tiếp nhưng một lớp có ý nghĩa

Controller gọi facade rồi adapter rồi policy. Facade chỉ gọi adapter; adapter dịch mã wire của đối tác sang domain; policy thực thi bất biến.

**Hướng phân tích:** Có thể xem **facade** là Middle Man nếu không có hợp đồng riêng, nhưng **adapter** và **policy** có thể là hai trách nhiệm chính đáng. Đừng xóa cả ba chỉ vì chuỗi lời gọi dài; phải xác định giá trị từng ranh giới.

## 18. Mẫu biên bản quyết định cho code review

Một đề xuất tốt nên ghi lại **điều đã được kiểm chứng** và **điều còn chưa rõ**:

> **Giả thuyết:** ShippingFeeRegistry là điểm mở rộng chưa có consumer trong phạm vi sản phẩm hiện tại.  
> **Bằng chứng:** đã rà soát các điểm khởi tạo, đăng ký và cấu hình của các môi trường được hỗ trợ; chỉ có STANDARD. Không có yêu cầu provider thứ hai được chấp nhận.  
> **Phạm vi chưa chắc chắn:** cần xác nhận API register có được dùng ngoài repository hay không.  
> **Hợp đồng phải giữ:** phí nền 20.000 VND, tăng 2.500 VND mỗi km làm tròn lên, từ chối distance sai và provider lạ.  
> **Phương án:** giữ hàm calculateStandardShippingFee và wrapper tương thích nếu cần; loại registry/interface sau khi consumer được xác minh.  
> **Kiểm chứng:** test đầu vào hợp lệ, ranh giới ceil, lỗi, contract và so trước–sau cho caller quan trọng.  
> **Tiêu chí thành công:** hành vi giữ nguyên, các đường đọc và sửa phí trực tiếp hơn, không làm rò phụ thuộc hạ tầng.

Nếu bước xác minh consumer ngoài chưa thực hiện được, báo **chưa đủ bằng chứng để xóa**. Quyết định giữ nguyên tạm thời có thể đúng hơn một thay đổi mang rủi ro phá hợp đồng.

## 19. Checklist nhận diện điểm mở rộng chưa có nhu cầu

- **Mục đích:** extension point đang giải quyết yêu cầu nào được xác nhận, hay chỉ dự đoán khả năng tương lai?
- **Consumer:** có caller, override, plugin, callback hay registration hoạt động không?
- **Phạm vi tìm kiếm:** đã xét runtime, cấu hình, SDK, thư viện và bên sử dụng ngoài repository chưa?
- **Hợp đồng:** có API công khai, nghĩa vụ version, rollback hoặc bảo mật khiến cấu trúc cần tồn tại không?
- **Giá trị:** abstraction có làm giảm coupling, bảo vệ hướng phụ thuộc hoặc vòng đời ngay hôm nay không?
- **Chi phí:** người đọc phải đi qua bao nhiêu tầng? Sửa một quy tắc cần thay đổi bao nhiêu nơi?
- **Phương án nhỏ hơn:** hàm cụ thể, module hoặc wrapper có giữ được hợp đồng với ít cơ chế hơn không?
- **Kiểm thử:** đã bảo vệ giá trị, trường hợp biên, mã lỗi, thứ tự xử lý và side effect chưa?
- **Migration:** caller ngoài và dữ liệu/config cũ có cần lộ trình chuyển tiếp không?
- **Tính đảo ngược:** nếu biến thể mới xuất hiện, có thể thêm abstraction sau khi biết rõ điểm khác biệt không?

Checklist không biến mọi interface thành ứng viên xóa. Nó buộc người review nói rõ **ai đang hưởng lợi, chi phí là gì và bằng chứng đến đâu**.

## Kết luận

Phát hiện điểm mở rộng không có bên sử dụng hoặc nhu cầu hiện tại là bài tập **xác minh trách nhiệm**, không phải đếm interface và class. Một registry, strategy hoặc hook không có consumer được chứng minh có thể là tổng quát hóa sớm: nó làm tăng gián tiếp, cấu hình và gánh nặng kiểm thử mà chưa tạo lợi ích thực tế. Nhưng một điểm mở rộng có thể đang bảo vệ **hợp đồng công khai**, **ranh giới hạ tầng**, **vòng đời** hoặc **khả năng rollback**, dù chỉ có một implementation hoặc ít lưu lượng.

Hãy xác định phạm vi quan sát, kiểm tra consumer tĩnh và động, hỏi owner, đối chiếu yêu cầu, rồi bảo vệ hành vi bằng test trước–sau. Nếu không có nhu cầu hoặc hợp đồng hiện hữu, đơn giản hóa về API trực tiếp và nhỏ nhất có thể; nếu có, giữ ranh giới thực sự cần thiết mà không xây thêm cơ chế dự phòng. **Thiết kế dễ thay đổi không phải thiết kế đoán đúng mọi tương lai, mà là thiết kế rõ trách nhiệm hiện tại và có thể tiến hóa an toàn khi một nhu cầu mới thật sự xuất hiện.**
