# Nhận diện tái cấu trúc quá mức và trừu tượng làm việc đọc mã khó hơn

Một nhóm nhận thấy hàm tính phí giao hàng có vài điều kiện lặp nên quyết định “làm kiến trúc cho sạch”. Sau refactor, một thay đổi nhỏ về ngưỡng miễn phí phải đi qua ShippingEligibilityPolicy, ZoneFeeResolver, ShippingCalculationService, ShippingQuoteFactory, ShippingFacade và một bộ cấu hình được nối qua dependency injection. Mỗi class ngắn, tên có vẻ chuyên nghiệp, test unit riêng đều xanh. Nhưng người đọc phải mở nhiều file để biết một con số được tính từ đâu; khi thêm vùng mới, nhiều interface và mock phải sửa cùng nhau.

Đây là dấu hiệu của **tái cấu trúc quá mức** (*over-refactoring*) và **trừu tượng quá mức** (*over-abstraction*). Cấu trúc mới có nhiều lớp gián tiếp hơn nhưng không tạo ra ranh giới trách nhiệm, biến thể hoặc khả năng thay thế có giá trị. Chi phí hiểu code tăng lên trong khi công việc thay đổi không giảm.

Bài **“Nhận diện tái cấu trúc quá mức và trừu tượng làm việc đọc mã khó hơn”** thuộc chương **Rủi ro và đánh đổi** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp.

**Sau bài học**, người học có thể nhận ra abstraction chỉ thêm indirection; phân biệt duplication có thể chấp nhận với knowledge bị lặp; đánh giá chi phí đọc, sửa, test và debug; xác định khi nào interface, factory, strategy hoặc generic framework thực sự cần thiết; và điều chỉnh hoặc loại bỏ abstraction khi bằng chứng cho thấy nó làm công việc thay đổi khó hơn.

## 1. Tái cấu trúc quá mức là gì?

Refactoring thay đổi cấu trúc bên trong mà giữ hành vi quan sát được, nhằm giúp code dễ hiểu, dễ thay đổi hoặc an toàn hơn. Nhưng mỗi abstraction cũng có chi phí: thêm tên khái niệm, file, dependency, điểm điều hướng và quy tắc phải nhớ.

**Over-refactoring** xảy ra khi số bước cấu trúc tăng lên nhưng lợi ích không tương xứng. **Over-abstraction** xảy ra khi tạo một khái niệm tổng quát hoặc lớp trung gian không phản ánh nhu cầu thực tế của domain hay consumer.

Một thiết kế có thể có nhiều class mà vẫn hợp lý nếu chúng đại diện cho các policy, lifecycle hoặc boundary độc lập. Ngược lại, một module chỉ có vài function vẫn có thể trừu tượng quá mức nếu caller phải truyền nhiều cờ hoặc hiểu một DSL khó đoán.

Vì vậy, không thể nhận diện over-refactoring bằng cách đếm class. Hãy hỏi: **abstraction này bảo vệ quyết định nào, phục vụ consumer nào, và giảm chi phí thay đổi nào?**

## 2. Abstraction tốt giải quyết một vấn đề có thật

Một abstraction đáng giữ thường có ít nhất một trong các giá trị sau:

- **Ẩn biến thể có thật:** nhiều implementation hiện hữu cần được thay thế qua cùng một contract.
- **Bảo vệ invariant:** một object/module chịu trách nhiệm duy trì quy tắc hoặc trạng thái nhất quán.
- **Đặt tên cho khái niệm domain:** tên abstraction giúp người đọc hiểu một quyết định nghiệp vụ.
- **Tách boundary:** che giấu giao thức, SDK, database hoặc hệ thống bên ngoài.
- **Giảm coupling:** caller phụ thuộc vào contract ổn định thay vì chi tiết implementation.
- **Tập trung thay đổi:** một rule được sở hữu tại nơi có trách nhiệm rõ.
- **Tạo seam cho kiểm thử:** có thể thay thế dependency bên ngoài để test hành vi quan trọng.

Abstraction không cần đáp ứng tất cả. Nhưng nếu không thể nêu được giá trị cụ thể nào, cần xem nó có đang tồn tại chỉ vì “sau này có thể cần” hay không.

### Ví dụ: interface có ý nghĩa

Nếu ứng dụng thật sự hỗ trợ hai nhà cung cấp bản đồ, contract có thể bảo vệ boundary:

~~~ts
type Coordinates = Readonly<{
  latitude: number;
  longitude: number;
}>;

type Route = Readonly<{
  distanceMeters: number;
  durationSeconds: number;
}>;

interface RoutingProvider {
  calculateRoute(
    origin: Coordinates,
    destination: Coordinates
  ): Promise<Route>;
}
~~~

Hai adapter có thể triển khai contract này vì chúng thay thế nhau ở một integration boundary. Interface làm rõ capability mà application cần, không phơi bày SDK của từng vendor.

### Ví dụ: interface chưa có giá trị

Nếu chỉ có một hàm thuần tính phí và không có consumer nào cần thay implementation:

~~~ts
interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

class DefaultShippingFeeCalculator implements ShippingFeeCalculator {
  calculate(input: ShippingInput): number {
    return input.subtotalVnd >= 600_000
      ? 0
      : input.zone === "city" ? 25_000 : 45_000;
  }
}
~~~

Interface và class có thể chỉ chuyển tiếp một phép tính. Nếu không có boundary hoặc biến thể thật, một function có tên rõ có thể dễ đọc và test hơn.

## 3. Dấu hiệu trừu tượng làm tăng chi phí đọc hiểu

| Dấu hiệu | Câu hỏi cần kiểm tra |
| --- | --- |
| Nhiều lớp forwarding | Class này có thêm quyết định hay chỉ gọi tiếp một method? |
| Interface chỉ có một implementation | Có nhu cầu thay thế thật hay chỉ dự đoán tương lai? |
| Factory tạo một object cố định | Có lựa chọn runtime hoặc lifecycle nào cần factory không? |
| Generic framework cho một use case | Có nhiều use case cùng semantics cần dùng framework không? |
| Nhiều wrapper quanh một giá trị | Wrapper bảo vệ invariant hay chỉ đổi tên primitive? |
| Helper quá nhỏ, tên trùng với dòng code | Nó có đặt tên cho một khái niệm hay chỉ che biểu thức? |
| Caller truyền nhiều boolean/mode | API có gộp nhiều workflow hoặc làm abstraction khó đoán? |
| Test cần mock nhiều lớp nội bộ | Dependency có phải là boundary thực hay là indirection tự tạo? |
| Thay đổi nhỏ chạm nhiều file | Abstraction có gom trách nhiệm hay làm lan truyền cấu hình? |
| Người đọc phải lần theo graph dài | Có thể đưa dữ liệu và hành vi liên quan về gần nhau không? |

Một dấu hiệu đơn lẻ chưa đủ kết luận. Ví dụ, factory có thể cần thiết cho object phức tạp có lifecycle; wrapper có thể bảo vệ đơn vị tiền tệ hoặc trạng thái hợp lệ. Hãy xem nhiều dấu hiệu và một công việc thay đổi cụ thể.

## 4. Ví dụ ban đầu: một policy nhỏ, rõ ràng

Giả sử quy tắc shipping đơn giản:

- Đơn từ 600.000 VND được miễn phí giao hàng.
- Dưới ngưỡng, vùng city phí 25.000 VND.
- Vùng remote phí 45.000 VND.

~~~ts
type DeliveryZone = "city" | "remote";

type ShippingInput = Readonly<{
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

function calculateShippingFeeVnd(input: ShippingInput): number {
  if (input.subtotalVnd >= 600_000) {
    return 0;
  }

  return input.zone === "city" ? 25_000 : 45_000;
}
~~~

Đây là một function ngắn, có tên nói rõ kết quả, input có kiểu cụ thể và không có side effect. Nó có thể được test trực tiếp.

Không có lý do phải tạo một class cho từng nhánh chỉ vì có thể đặt tên cho chúng. Nếu quy tắc tăng lên, có thể tách helper hoặc policy theo nhu cầu phát sinh.

## 5. Cùng ví dụ nhưng bị trừu tượng hóa quá mức

Một thiết kế có thể dần trở thành:

~~~ts
interface FreeShippingEligibilityPolicy {
  isEligible(input: ShippingInput): boolean;
}

class ThresholdFreeShippingPolicy
  implements FreeShippingEligibilityPolicy {
  isEligible(input: ShippingInput): boolean {
    return input.subtotalVnd >= 600_000;
  }
}

interface ZoneFeeResolver {
  resolve(zone: DeliveryZone): number;
}

class DefaultZoneFeeResolver implements ZoneFeeResolver {
  resolve(zone: DeliveryZone): number {
    return zone === "city" ? 25_000 : 45_000;
  }
}

interface ShippingCalculationService {
  calculate(input: ShippingInput): number;
}

class DefaultShippingCalculationService
  implements ShippingCalculationService {
  constructor(
    private readonly eligibility: FreeShippingEligibilityPolicy,
    private readonly zoneFees: ZoneFeeResolver
  ) {}

  calculate(input: ShippingInput): number {
    if (this.eligibility.isEligible(input)) {
      return 0;
    }

    return this.zoneFees.resolve(input.zone);
  }
}

class ShippingQuoteFactory {
  constructor(
    private readonly calculator: ShippingCalculationService
  ) {}

  create(input: ShippingInput): { feeVnd: number } {
    return { feeVnd: this.calculator.calculate(input) };
  }
}
~~~

Mỗi class đều có thể đọc riêng, nhưng một phép tính cần lần theo nhiều định nghĩa. Nếu chỉ có một ngưỡng, hai vùng và một consumer, abstraction này chưa cho thấy lợi ích tương xứng.

### Chi phí phát sinh

- Muốn hiểu kết quả phải mở interface, implementation, service và factory.
- Test function tổng thể cần dựng object graph.
- Đổi ngưỡng có thể phải sửa config hoặc implementation ở một nơi gián tiếp.
- Thêm một vùng không tạo ra một policy mới, nhưng có thể kéo theo nhiều fixture.
- Người review phải hiểu nhiều tên abstraction dù quyết định nghiệp vụ vẫn chỉ là một phép tính.
- Khi debug, stack trace có nhiều bước forwarding không bổ sung ngữ cảnh.

Đây là **abstraction tax**: khoản chi phí đọc, điều hướng, test và bảo trì phải trả để sử dụng cấu trúc trừu tượng.

## 6. Indirection: khi phải đi qua nhiều lớp mới thấy quyết định

Indirection hữu ích khi che giấu một boundary phức tạp. Nó gây hại khi chỉ trì hoãn việc nhìn thấy quyết định.

Một call chain như sau cần được xem xét:

~~~mermaid
flowchart TD
    A["CheckoutController"] --> B["ShippingFacade"]
    B --> C["ShippingQuoteFactory"]
    C --> D["ShippingCalculationService"]
    D --> E["FreeShippingEligibilityPolicy"]
    D --> F["ZoneFeeResolver"]
    F --> G["DefaultZoneFeeResolver"]
    E --> H["ThresholdFreeShippingPolicy"]
~~~

Nếu mỗi nút chỉ forward một lời gọi, người đọc phải đi qua nhiều bước để hiểu một phép tính. Nếu các nút đại diện cho boundary thật, ví dụ controller, application use case, policy và provider adapter, sự phân tầng có thể hợp lý.

### Đếm bước điều hướng như tín hiệu

Với một thay đổi cụ thể, ghi lại:
- Số file phải mở để tìm nơi quyết định.
- Số lần phải nhảy từ interface sang implementation.
- Số wrapper không thêm logic hoặc contract.
- Số dependency phải dựng để chạy test.
- Số nơi phải cập nhật khi thay một rule.

Không đặt mục tiêu “mọi call chain chỉ có hai bước”. Hãy tìm những bước không cung cấp giá trị.

## 7. Abstraction tax có nhiều dạng

### 7.1. Chi phí nhận thức

Người đọc phải học thêm tên và quan hệ của các abstraction. Một tên tốt có thể giảm chi phí này; nhiều tên gần nghĩa như Calculator, Resolver, Provider, Factory và Manager có thể khiến người đọc khó biết ai sở hữu quyết định.

### 7.2. Chi phí điều hướng

Một khái niệm nằm rải rác qua nhiều file làm tăng số lần chuyển ngữ cảnh. Đặc biệt khó khi function, type và config liên quan nằm ở các package xa nhau.

### 7.3. Chi phí test

Một function thuần có thể test bằng input/output. Một mạng object phụ thuộc nhau có thể yêu cầu mock nhiều interface dù không có side effect.

### 7.4. Chi phí debug

Lỗi đi qua nhiều wrapper có thể làm stack trace dài hơn nhưng không giàu thông tin hơn. Debugger phải đi qua nhiều method forwarding trước khi tới logic thật.

### 7.5. Chi phí thay đổi

Một rule đơn giản có thể yêu cầu sửa interface, implementation, factory, registration, mock và fixture. Khi các lớp này luôn thay đổi cùng nhau, abstraction chưa tách được một lý do thay đổi độc lập.

### 7.6. Chi phí runtime và vận hành

Abstraction thường không tạo overhead đáng kể trong nhiều ứng dụng, nhưng dynamic dispatch, reflection, serialization hoặc plugin discovery có thể tạo chi phí thực. Đo performance khi nó liên quan; đừng viện dẫn runtime cost nếu chưa có bằng chứng.

## 8. Phân biệt abstraction có ích với forwarding thuần túy

Một wrapper không tự động vô ích. Nó có thể:
- Chuyển đổi đơn vị hoặc định dạng.
- Kiểm tra invariant.
- Bổ sung context.
- Quản lý transaction/lifecycle.
- Che giấu SDK hoặc protocol.
- Áp dụng authorization.
- Chọn implementation theo cấu hình thực tế.

Ví dụ adapter có giá trị:

~~~ts
interface PaymentPort {
  charge(
    amountVnd: number,
    idempotencyKey: string
  ): Promise<PaymentReceipt>;
}

class AcmePaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: AcmeSdk) {}

  async charge(
    amountVnd: number,
    idempotencyKey: string
  ): Promise<PaymentReceipt> {
    const response = await this.sdk.createCharge({
      amount: amountVnd,
      currency: "VND",
      idempotency_key: idempotencyKey,
    });

    return {
      providerReference: response.charge_id,
    };
  }
}
~~~

Adapter này chuyển contract nội bộ sang SDK bên ngoài. Nó có lý do tồn tại ngay cả khi hiện tại chỉ có một provider, vì nó bảo vệ application khỏi kiểu dữ liệu và giao thức vendor.

Ngược lại, một lớp chỉ gọi this.delegate.execute(input) mà không đổi contract, bảo vệ boundary hoặc thêm behavior cần được xem xét loại bỏ.

## 9. Premature generalization: tổng quát hóa trước khi hiểu biến thể

Một dạng over-abstraction phổ biến là tạo framework dựa trên hai ví dụ có vẻ giống nhau.

Ví dụ, hai workflow gửi thông báo đều có bước “format rồi send”. Nhóm tạo một generic pipeline có:
- Hook trước/sau.
- Plugin registry.
- Strategy selector.
- Retry policy có thể cấu hình.
- Template resolver.
- Event middleware.
- Một chuỗi callback tùy biến.

Nhưng một workflow gửi OTP cần deadline và giới hạn retry nghiêm ngặt; workflow gửi bản tin có thể batch và retry chậm. Hai flow chỉ giống vài dòng code, còn semantics khác nhau.

**Tái sử dụng cú pháp không chứng minh cùng một abstraction domain.**

### Dấu hiệu tổng quát hóa quá sớm

- Chỉ có một consumer thật nhưng API hỗ trợ nhiều mode chưa dùng.
- Generic type hoặc config có nhiều tham số chỉ để dự phòng.
- Có hook/plugin không ai triển khai.
- Framework khó hiểu hơn hai implementation cụ thể.
- Các caller phải truyền option mặc định hoặc giá trị rỗng.
- Khi thêm một biến thể thật, abstraction cần nhiều exception và special case.

### Khi nào nên chờ?

Nếu chưa có hai hoặc nhiều trường hợp thực tế với semantics ổn định, hãy giữ implementation cụ thể và quan sát. Khi biến thể xuất hiện, so sánh chúng để tìm phần contract thực sự chung.

Không có quy tắc cứng rằng phải đợi đúng ba lần lặp. Nguyên tắc là **đừng tổng quát hóa dựa trên một tương lai tưởng tượng khi chi phí hiện tại đã rõ**.

## 10. DRY không có nghĩa mọi đoạn code giống nhau phải dùng chung

Hai đoạn code giống nhau có thể biểu diễn hai chính sách khác nhau. Nếu gom chúng vào một abstraction, thay đổi ở một domain có thể vô tình ảnh hưởng domain còn lại.

Ví dụ:
- Phí giao hàng nội thành và phí vận chuyển quốc tế đều nhân số km với một đơn giá, nhưng thuế, làm tròn và phụ phí khác nhau.
- Retry gửi OTP và retry email marketing đều có vòng lặp, nhưng deadline và rủi ro khác nhau.
- Kiểm tra quyền đọc và quyền phê duyệt đều có cấu trúc if, nhưng policy owner khác nhau.

Hãy phân biệt:

- **Duplicate knowledge:** cùng một quy tắc nghiệp vụ bị lưu ở nhiều nơi; thay đổi phải cập nhật đồng bộ.
- **Similar implementation:** cú pháp giống nhau nhưng lý do thay đổi khác.
- **Shared mechanism:** cách thực hiện chung nhưng policy được truyền vào có contract rõ.
- **Coincidental duplication:** code giống nhau hiện tại nhưng chưa có bằng chứng rằng nó sẽ thay đổi cùng nhau.

### Ví dụ

Nếu hai policy có semantics riêng, giữ chúng tách biệt có thể an toàn hơn:

~~~ts
function calculateDomesticShippingFee(
  distanceKm: number,
  zone: DomesticZone
): number {
  // Quy tắc nội địa.
  return Math.round(distanceKm * domesticRate(zone));
}

function calculateInternationalShippingFee(
  weightKg: number,
  destination: CountryCode
): number {
  // Quy tắc quốc tế.
  return Math.ceil(weightKg * internationalRate(destination));
}
~~~

Không ép hai function vào một ShippingCalculator generic chỉ vì đều trả về number. Nếu sau này có một contract chung thật, hãy tạo abstraction từ semantics được hiểu rõ.

## 11. Locality: giữ quyết định gần dữ liệu và nơi sử dụng

Code dễ đọc khi người đọc có thể thấy input, quyết định và output trong cùng một vùng hợp lý. Locality không có nghĩa gom mọi thứ vào một file; nó có nghĩa các khái niệm thường thay đổi cùng nhau có thể được tìm thấy và hiểu cùng nhau.

Ví dụ, nếu DiscountPolicy có eligibility, cap và reason code, các thành phần đó có thể cùng nằm trong module discount. Không cần tách mỗi helper thành một package. Nếu policy gọi payment provider, đó là dấu hiệu boundary đã bị trộn.

### Một cách đánh giá locality

- Khi đọc một function, có thể thấy các bước chính mà không mở nhiều file không?
- Type/config của policy có ở gần implementation không?
- Caller có thể hiểu contract mà không biết chi tiết nội bộ?
- Một thay đổi nhỏ có yêu cầu cập nhật nhiều registry hoặc factory?
- Có thể test policy mà không khởi tạo toàn bộ ứng dụng?

Một module có thể có nhiều file mà vẫn có locality tốt nếu chúng nằm trong một package có contract rõ. Ngược lại, một file lớn có thể có locality kém nếu nó chứa nhiều domain và workflow không liên quan.

## 12. Trừu tượng quá mức và code smell khác

Over-abstraction thường che hoặc tạo ra các smell khác:

| Smell | Cách over-abstraction có thể làm nặng thêm |
| --- | --- |
| **Long Method** | Chia method thành quá nhiều helper một dòng, làm luồng chính khó theo dõi. |
| **Large Class** | Tách thành nhiều class nhưng vẫn giữ một facade biết mọi domain. |
| **Duplicate Code** | Tạo generic framework quá sớm, hoặc copy framework config ở nhiều nơi. |
| **Feature Envy** | Tạo wrapper gọi liên tục getter của object khác thay vì chuyển behavior đến owner. |
| **Shotgun Surgery** | Một thay đổi nhỏ phải sửa interface, factory, registry, adapter và mock ở nhiều package. |
| **Middle Man** | Một chuỗi delegate chỉ chuyển tiếp request mà không thêm contract hoặc behavior. |
| **Speculative Generality** | Hỗ trợ plugin, strategy, hook hoặc mode chưa có nhu cầu thực tế. |

Không nên dùng tên smell để thay thế điều tra. Một facade có thể hợp lý nếu nó là API use case ổn định; một helper một dòng có thể đặt tên cho thuật toán khó; một strategy có thể cần thiết khi runtime thật sự chọn nhiều chính sách.

## 13. Đo chi phí đọc và thay đổi thay vì đếm class

Chọn một yêu cầu thay đổi thực tế và ghi lại:

| Quan sát | Cách ghi nhận |
| --- | --- |
| Navigation hops | Số lần phải mở interface/implementation/wrapper để tìm quyết định. |
| Forwarding layers | Số lớp chỉ chuyển tiếp mà không đổi semantics. |
| Setup burden | Số dependency/mock cần để test một policy. |
| Change surface | Số module thực sự cần sửa. |
| Verification surface | Số consumer/boundary cần test. |
| Active effort | Thời gian tìm hiểu, sửa, test và review. |
| Rework | Công việc sửa lại vì abstraction che giấu assumption hoặc owner. |
| Co-change | Các abstraction mới có luôn phải sửa cùng nhau không? |
| Review clarity | Reviewer có hiểu thay đổi từ diff và contract không? |

### Không dùng một chỉ số đơn lẻ

- Nhiều file có thể phản ánh phân tách tốt.
- Nhiều mock có thể là cần thiết khi test integration.
- Fan-out cao có thể hợp lý ở application orchestrator.
- Một wrapper có thể bảo vệ compatibility.
- Thời gian thay đổi tăng có thể do scope hoặc độ phức tạp khác.

Dùng các chỉ số như tín hiệu để đặt câu hỏi. Ghép với issue, PR, test, review và phản hồi người thực hiện.

## 14. Ma trận quyết định: giữ, đơn giản hóa hay tách?

| Bằng chứng | Quyết định có thể phù hợp |
| --- | --- |
| Abstraction đại diện cho policy ổn định, có nhiều consumer | Giữ contract và implementation boundary. |
| Class chỉ forward một method, không bảo vệ contract | Inline hoặc Remove Middle Man. |
| Interface có một implementation nhưng che SDK bên ngoài | Có thể giữ vì đây là integration port. |
| Interface có một implementation nội bộ và không có seam thực | Cân nhắc thay bằng function/module. |
| Generic framework có nhiều mode chưa dùng | Thu hẹp về use case hiện tại. |
| Hai đoạn code giống cú pháp nhưng khác owner | Giữ tách; tránh hợp nhất giả tạo. |
| Một method dài nhưng luồng nghiệp vụ liên tục | Giữ orchestration dễ đọc; chỉ extract khái niệm có ý nghĩa. |
| Một class có nhiều reason-to-change độc lập | Tách theo owner/policy, không tách theo từng method. |
| Một thay đổi nhỏ cần sửa nhiều wrapper/registry | Kiểm tra abstraction graph và giảm forwarding. |
| Chưa đủ dữ liệu về biến thể | Giữ thiết kế cụ thể, chờ nhu cầu thật. |

### Câu hỏi ra quyết định

1. Abstraction này có tên domain rõ không?
2. Nó sở hữu behavior/invariant hay chỉ đổi tên một lời gọi?
3. Có consumer hoặc implementation độc lập thật không?
4. Các biến thể có cùng semantics và lifecycle không?
5. Nếu xóa abstraction, caller có phải biết chi tiết không nên biết?
6. Nếu giữ abstraction, người đọc có phải học nhiều khái niệm hơn lợi ích nhận được?
7. Công việc thay đổi tiếp theo có đơn giản hơn không?

## 15. Quy trình đơn giản hóa an toàn

Không xóa hàng loạt interface chỉ vì nhìn thấy nhiều file. Thực hiện theo một thay đổi nhỏ:

1. Chọn một use case có chi phí đọc hoặc thay đổi được quan sát.
2. Viết lại luồng gọi từ entry point đến quyết định cuối cùng.
3. Đánh dấu các bước chỉ forwarding và các abstraction có behavior thực.
4. Kiểm tra consumer, lifecycle, side effect và dependency boundary.
5. Xác định behavior cần giữ bằng characterization/contract tests.
6. Thử inline hoặc gộp một wrapper không có giá trị.
7. Chạy test và so sánh call graph, dependency setup, change surface.
8. Review tên và API sau khi đơn giản hóa.
9. Theo dõi một vài thay đổi tương đương để xem effort/rework có giảm không.
10. Dừng khi cấu trúc đủ rõ; không tiếp tục tối ưu số file hoặc số class.

### Giữ các seam cần thiết

Khi đơn giản hóa, không xóa:
- Adapter che SDK hoặc database.
- Authorization boundary.
- Transaction boundary.
- Domain policy có invariant.
- API contract được nhiều consumer sử dụng.
- Test seam cần để mô phỏng lỗi hệ thống bên ngoài.

Đơn giản hóa tốt loại bỏ indirection không cần thiết mà vẫn giữ những ranh giới bảo vệ hệ thống.

## 16. Ví dụ refactor cân bằng

Giả sử shipping policy chỉ cần một ngưỡng và bảng phí theo vùng. Thay vì class-per-rule, dùng một function cùng config có tên:

~~~ts
type ShippingTariff = Readonly<{
  version: string;
  freeThresholdVnd: number;
  feeByZone: Readonly<Record<DeliveryZone, number>>;
}>;

const currentShippingTariff: ShippingTariff = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  feeByZone: {
    city: 25_000,
    remote: 45_000,
  },
};

type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

function quoteShipping(
  input: ShippingInput,
  tariff: ShippingTariff
): ShippingQuote {
  const feeVnd = input.subtotalVnd >= tariff.freeThresholdVnd
    ? 0
    : tariff.feeByZone[input.zone];

  return {
    feeVnd,
    tariffVersion: tariff.version,
  };
}
~~~

Ở đây config là dữ liệu có tên và version; function giữ quyết định tính phí. Nếu có nhiều tariff theo merchant hoặc thời điểm, caller có thể chọn tariff đã được xác định bởi policy/application boundary. Chưa cần tạo Factory, Resolver và Strategy chỉ để chọn một object cố định.

### Khi biến thể thật xuất hiện

Nếu hệ thống có tariff khác nhau theo merchant và hiệu lực theo thời gian, abstraction có thể tiến hóa:

~~~ts
type MerchantId = string;

interface ShippingTariffRepository {
  findFor(
    merchantId: MerchantId,
    effectiveAt: Date
  ): Promise<ShippingTariff>;
}
~~~

Repository có lý do tồn tại vì chọn tariff phụ thuộc dữ liệu và thời điểm; đó là một capability có contract. Function quoteShipping vẫn thuần và không cần biết cách tải dữ liệu.

## 17. Test giúp phát hiện abstraction không tạo giá trị

### Test policy thuần

~~~ts
import { expect, it } from "vitest";

it("áp dụng ngưỡng miễn phí và phí theo vùng", () => {
  expect(quoteShipping({
    zone: "city",
    subtotalVnd: 600_000,
  }, currentShippingTariff)).toEqual({
    feeVnd: 0,
    tariffVersion: "shipping-v1",
  });

  expect(quoteShipping({
    zone: "remote",
    subtotalVnd: 599_999,
  }, currentShippingTariff)).toEqual({
    feeVnd: 45_000,
    tariffVersion: "shipping-v1",
  });
});
~~~

Test chỉ cần input/output; không phải mock resolver, calculator, factory và facade.

### Test integration khi có boundary thực

Nếu tariff được tải từ repository, hãy test repository adapter riêng và test use case kết hợp repository với policy. Không cần giả lập database trong unit test của function tính phí.

### Dấu hiệu test đang theo implementation quá chặt

- Test từng method forwarding chỉ để xác nhận nó gọi collaborator.
- Test phải mock một helper thuần không có side effect.
- Một thay đổi tên class làm nhiều test fail dù behavior không đổi.
- Test fixture phải dựng toàn bộ graph để kiểm tra một phép tính nhỏ.
- Một test chỉ xác nhận wiring nhưng không kiểm tra contract người dùng cần.

Không xóa test chỉ vì nó khó. Xác định test đó đang bảo vệ behavior, integration boundary hay một chi tiết implementation có thể thay đổi.

## 18. Bài tập: đánh giá một NotificationPipeline

Một nhóm có hai loại thông báo: OTP và email hóa đơn. Nhóm tạo framework:

~~~ts
interface PipelineStep<T> {
  execute(input: T): Promise<T>;
}

class NotificationPipeline<T> {
  constructor(
    private readonly steps: readonly PipelineStep<T>[]
  ) {}

  async execute(input: T): Promise<T> {
    let current = input;

    for (const step of this.steps) {
      current = await step.execute(current);
    }

    return current;
  }
}
~~~

Sau đó tạo các step Normalize, Enrich, Validate, Retry, Format, Audit, Dispatch và Report. OTP chỉ cần normalize, validate và dispatch; email hóa đơn cần format, audit và dispatch. Một số step là no-op tùy loại thông báo. Retry policy của OTP và email khác nhau.

### Câu hỏi

1. Framework này đang ẩn biến thể có thật hay tổng quát hóa từ vài bước giống nhau?
2. Những step nào là domain policy, những step nào là adapter/infrastructure?
3. Vì sao retry không nên là một step chung nếu semantics và deadline khác nhau?
4. Có thể giữ một helper thuần dùng chung mà không tạo pipeline framework không?
5. Nếu xóa Pipeline, test nào phải tiếp tục bảo vệ behavior?
6. Khi nào một workflow engine thật sự đáng đầu tư?
7. Đề xuất thiết kế nhỏ hơn, có owner rõ cho OTP và invoice notification.

### Gợi ý phân tích

Một hướng có thể là giữ hai use case rõ ràng, dùng chung một function normalize nếu semantics thật sự giống nhau, và dùng hai sender adapter qua port phù hợp. Retry thuộc lifecycle của từng workflow hoặc job processor. Nếu sau này có nhiều loại notification với contract step ổn định và consumer thực sự cần cấu hình pipeline, nhóm có thể thiết kế framework dựa trên các use case đã quan sát.

Không cần xóa mọi reuse. Cần giữ reuse ở đúng mức: **chia sẻ knowledge và behavior có cùng semantics, không chia sẻ một framework chỉ vì các bước có tên giống nhau.**

## 19. Những bẫy khi đơn giản hóa

**Đổi nhiều class thành một God Class.** Giảm file nhưng gom nhiều lý do thay đổi vào một nơi. Đánh giá ownership, không chỉ kích thước.

**Inline một adapter đang bảo vệ vendor boundary.** Điều này khiến SDK type lan vào application và làm thay provider khó hơn.

**Xóa interface chỉ vì hiện có một implementation.** Một implementation vẫn có thể là port cần thiết cho hệ thống ngoài hoặc module độc lập.

**Giữ abstraction vì đã tốn công viết.** Chi phí đã bỏ ra không phải lý do để tiếp tục trả abstraction tax.

**Tạo abstraction mới để sửa abstraction cũ.** Nếu mỗi lần đơn giản hóa lại cần một manager/factory khác, hãy dừng và vẽ lại flow.

**Tối ưu số dòng hoặc số file.** Mục tiêu là khả năng hiểu và thay đổi, không phải một con số hình thức.

**Xóa duplication có chủ ý.** Hai policy giống code nhưng khác owner có thể cần thay đổi độc lập.

**Dùng metric làm luật cứng.** Số mock, fan-out, LCOM hoặc navigation hops chỉ là tín hiệu; ngữ cảnh quyết định.

## 20. Checklist: abstraction có thực sự giúp code dễ hiểu?

1. **Vấn đề ban đầu có bằng chứng không?** Có ticket, bug, change history hoặc review chỉ ra chi phí?
2. **Abstraction có tên khái niệm rõ không?** Người đọc có hiểu nó sở hữu điều gì?
3. **Nó có behavior hoặc invariant riêng không?** Hay chỉ forward lời gọi?
4. **Có consumer/implementation độc lập thật không?** Hay chỉ hỗ trợ một tương lai giả định?
5. **Các biến thể có cùng semantics và lifecycle không?** Code giống cú pháp không đủ để gom.
6. **Có nhiều wrapper/interface/factory cho một quyết định nhỏ không?**
7. **Người đọc phải mở bao nhiêu file để tìm rule?** Có bước điều hướng nào không thêm giá trị?
8. **Test có phải dựng quá nhiều mock không?** Có thể test contract thuần trực tiếp?
9. **Một thay đổi nhỏ có làm nhiều abstraction cùng đổi không?** Co-change có cho thấy chúng chưa độc lập?
10. **Abstraction có che giấu side effect hoặc thứ tự xử lý không?**
11. **Có thể giữ function/module cụ thể thay cho framework tổng quát không?**
12. **Boundary bên ngoài, authorization, transaction và domain invariant có được giữ?**
13. **Có phân biệt duplication cú pháp với duplicate knowledge không?**
14. **Change surface và active effort có cải thiện trong công việc thực tế không?**
15. **Có test characterization/contract bảo vệ behavior sau đơn giản hóa không?**
16. **Có thể giải thích lợi ích bằng một ví dụ thay đổi tiếp theo không?**
17. **Nếu chưa đủ bằng chứng, có thể trì hoãn abstraction và quan sát không?**
18. **Đã dừng khi cấu trúc đủ rõ chưa?** Không tiếp tục tách hoặc gom chỉ để đạt một con số.

**Kết luận:** Trừu tượng hóa là công cụ để làm rõ trách nhiệm, bảo vệ contract và giảm coupling; nó không phải mục tiêu tự thân. Khi một thay đổi nhỏ phải đi qua nhiều wrapper, interface và factory nhưng không có biến thể hoặc invariant độc lập, cấu trúc có thể đang tạo abstraction tax. Hãy kiểm chứng bằng một công việc thay đổi thực tế: số bước điều hướng, dependency cần dựng, change surface, review và rework. Giữ adapter, policy và boundary có giá trị; đơn giản hóa forwarding thuần túy; chờ bằng chứng trước khi tổng quát hóa. **Thiết kế tốt giúp người đọc nhìn thấy quyết định nhanh hơn và giúp thay đổi tiếp theo ít tốn công hơn, chứ không chỉ làm sơ đồ class phong phú hơn.**
