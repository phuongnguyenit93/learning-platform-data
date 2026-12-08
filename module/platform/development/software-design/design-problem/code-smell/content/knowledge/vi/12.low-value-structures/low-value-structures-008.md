# Kiểm chứng điểm mở rộng và bên gọi trước khi loại bỏ một lớp

> **Chương:** Cấu trúc ít giá trị (Low-Value Structures)  
> **Trọng tâm:** Không kết luận một lớp “thừa” chỉ vì nó ngắn, chỉ có một implementation hoặc chỉ chuyển tiếp một lời gọi trong đoạn mã đang xem. Hãy xác định trách nhiệm, điểm mở rộng, toàn bộ bên gọi và hợp đồng phải bảo vệ trước khi quyết định giữ, gộp, inline hay xóa lớp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện những **ứng viên cấu trúc ít giá trị** như *Lazy Class*, *Middle Man*, tầng wrapper chỉ chuyển tiếp và *Speculative Generality*, đồng thời phân biệt chúng với lớp nhỏ có trách nhiệm thật.
2. Kiểm chứng một lớp có đang cung cấp **điểm mở rộng (extension point)**, ranh giới thay thế, hợp đồng ổn định, vòng đời, bất biến hoặc trách nhiệm tích hợp cần giữ hay không.
3. Lập bản đồ **bên gọi (callers/consumers)**, gồm cả bên gọi trực tiếp, thông qua dependency injection, reflection, cấu hình, plugin, mã sinh, test và API bên ngoài.
4. So sánh những lựa chọn như **Remove Middle Man**, **Inline Class**, **Inline Function**, đổi dependency trực tiếp hoặc **giữ một adapter/facade có chủ đích**, thay vì xóa class cơ học.
5. Thực hiện refactoring từng bước có test, kiểm tra tương thích, tác dụng phụ và khả năng rollback; đo kết quả bằng chi phí thay đổi thực tế, không chỉ số lớp hay số dòng giảm.

## 1. “Cấu trúc ít giá trị” là giả thuyết chẩn đoán, không phải bản án

Trong hệ thống hướng đối tượng, một lớp có thể chỉ vài dòng:

~~~typescript
class PriceCalculator {
  calculate(priceVnd: number, quantity: number): number {
    return priceVnd * quantity;
  }
}
~~~

Lớp trên có thể không bổ sung giá trị đáng kể **nếu** không có hợp đồng riêng, không có trạng thái, không cô lập phụ thuộc, không có bên gọi cần lớp này và phép tính chỉ dùng tại một nơi. Một hàm thuần đặt tên rõ có thể dễ hiểu hơn.

Tuy nhiên, một lớp nhỏ khác có thể giữ một ranh giới quan trọng:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
~~~

**SystemClock** chỉ có một phương thức. Dù vậy, hợp đồng **Clock** cho phép các use case không phụ thuộc trực tiếp vào đồng hồ hệ thống và có thể dùng đồng hồ giả để test các trường hợp hết hạn. Một điểm thay thế có ý nghĩa **không cần nhiều dòng** mới được giữ.

Vì vậy, những câu hỏi đầu tiên phải là:

- Lớp này **đang sở hữu quyết định, dữ liệu hay bất biến** nào?
- Nó có **cô lập thay đổi** của một dependency bên ngoài hay không?
- Những thành phần nào **thực sự gọi, khởi tạo, kế thừa hoặc đăng ký** lớp đó?
- Nếu bỏ lớp, **ai nhận trách nhiệm và chi phí phụ thuộc mới**?
- Có một kịch bản thay đổi hoặc kiểm thử cụ thể chứng minh việc giữ/bỏ lớp hữu ích hơn không?

**Điểm mấu chốt:** mục tiêu của refactoring là làm hệ thống dễ hiểu và dễ thay đổi hơn **mà giữ hành vi**, chứ không phải tối thiểu hóa số class.

### 1.1. Các smell liên quan nhưng không đồng nghĩa

| Dấu hiệu | Cần quan sát | Không được suy luận tự động |
| --- | --- | --- |
| **Lazy Class** | Lớp có ít hành vi, trách nhiệm hoặc dữ liệu; chủ yếu ủy quyền hoặc bọc giá trị. | Ít LOC nghĩa là vô ích. Một value object nhỏ có thể bảo vệ bất biến quan trọng. |
| **Middle Man** | Một lớp chuyển hầu hết lời gọi tới đối tượng khác mà không thêm ý nghĩa rõ. | Mọi delegation đều thừa. Facade/adapter có thể là API và điểm cô lập phụ thuộc. |
| **Speculative Generality** | Interface, factory, registry hoặc hook được tạo cho biến thể chưa tồn tại. | Một implementation nghĩa là interface vô dụng; test seam hoặc hợp đồng plugin có thể đang cần. |
| **Data Class** | Một lớp chỉ chứa dữ liệu và accessor, nơi khác tự thực hiện các quy tắc liên quan. | DTO/record chỉ chứa dữ liệu là sai; ranh giới trao đổi dữ liệu có thể chủ ý không chứa nghiệp vụ. |
| **Large Class sau refactor** | Một lớp lớn bị chia thành hàng loạt lớp nhỏ phụ thuộc nhau để giảm LOC. | Nhiều lớp nhỏ chắc chắn tốt hơn; hoặc mọi lớp nhỏ phải gộp lại. |
| **Shotgun Surgery sau xóa lớp** | Một thay đổi phải sửa nhiều consumer vì điểm cô lập chung bị loại bỏ. | Mọi thay đổi nhiều file đều là smell; đôi khi nhiều đầu ra hợp lệ cần cập nhật. |

Tên gọi từ catalog code smell chỉ định hướng điều tra. Chẩn đoán cuối phải dựa trên **ngữ cảnh nghiệp vụ, test, phụ thuộc và dữ liệu thay đổi**.

## 2. Một lớp có thể tạo giá trị theo những cách nào?

Đừng chỉ tìm phép tính bên trong lớp. Hãy xem nó tạo giá trị ở cấp **hợp đồng và kiến trúc** nào:

| Giá trị của lớp | Biểu hiện | Bằng chứng hữu ích |
| --- | --- | --- |
| **Sở hữu quy tắc miền** | Kiểm tra bất biến, quyết định chính sách, giới hạn thao tác hợp lệ. | Test invariant; yêu cầu; lịch sử bug khi logic bị phân tán. |
| **Cô lập dependency bên ngoài** | Adapter HTTP/DB/SDK, chuyển mô hình dữ liệu hoặc lỗi của vendor sang miền. | Contract test; caller không phải biết API vendor. |
| **Giữ giao diện ổn định** | Facade làm lớp client không phụ thuộc vào cấu trúc bên trong. | Bên gọi ngoài package/service; cam kết phiên bản và tương thích. |
| **Tạo điểm thay thế** | Strategy, clock, random source, gateway, policy có nhiều implementation hoặc test double. | Bên chọn implementation; test dùng fake; cấu hình môi trường. |
| **Quản lý vòng đời/tác dụng phụ** | Cache, retry, lock, transaction, resource cleanup, telemetry có ý nghĩa. | Quan sát thực thi, test lỗi và đo chi phí nếu chuyển trách nhiệm. |
| **Biểu diễn một khái niệm có kiểu/bất biến** | Money, OrderId, EmailAddress, TimeInterval. | Kiểu ngăn nhầm giá trị; factory/validator bảo vệ dữ liệu. |
| **Định tuyến theo hợp đồng** | Plugin boundary, event handler, scheduler job, controller entry point. | Manifest, annotation/decorator, registry, runtime wiring. |
| **Không tạo giá trị rõ ràng** | Chỉ gọi một hàm cùng chữ ký, không có chính sách, hợp đồng hay consumer riêng. | Toàn bộ call site và wiring đã kiểm tra; test tương đương; không có extension thực. |

**Chú ý:** một lớp mang nhiều giá trị vẫn có thể được thiết kế lại. Ví dụ, facade công khai có thể được thay bằng API mới tốt hơn, nhưng cần kế hoạch migration và tương thích thay vì **xóa trực tiếp**.

### 2.1. Lớp nhỏ nhưng mang một bất biến

~~~typescript
class Percentage {
  private constructor(readonly fraction: number) {}

  static fromFraction(value: number): Percentage {
    if (!Number.isFinite(value) || value < 0 || value > 1) {
      throw new Error("Percentage out of range");
    }
    return new Percentage(value);
  }
}
~~~

Lớp này có ít mã nhưng ngăn việc tạo phần trăm âm hoặc vượt 100% qua factory công khai. Nếu thay bằng **number** tự do, người gọi phải tự kiểm tra ở nhiều nơi. Đây là một **ranh giới bảo vệ ngữ nghĩa**, không phải chỉ một lớp có LOC thấp.

Tuy nhiên, việc dùng lớp **Percentage** cho mọi phép nhân trong hệ thống không tự động đúng: cần xem đơn vị, kiểu đầu vào, yêu cầu serialization và thao tác có thực sự dùng chung một khái niệm không.

### 2.2. Lớp trung gian nhìn rỗng nhưng mang hợp đồng tích hợp

~~~typescript
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

class VendorPaymentAdapter implements PaymentGateway {
  constructor(private readonly sdk: VendorSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    const response = await this.sdk.pay({
      reference: request.orderId,
      amountMinorUnit: request.amountMinorUnit
    });

    return {
      accepted: response.statusCode === "OK",
      providerReference: response.reference
    };
  }
}
~~~

Giả định các kiểu **ChargeRequest**, **ChargeResult** và **VendorSdk** là hợp đồng đã được định nghĩa trong ứng dụng. Adapter có thể chỉ một method, nhưng nó **dịch** dữ liệu, che API vendor và cung cấp ranh giới để test. Xóa adapter và cho mọi use case gọi **sdk.pay** trực tiếp sẽ làm lan sự phụ thuộc.

Đây là ví dụ vì sao **“class một method” không phải điều kiện đủ để xóa**.

## 3. Điểm mở rộng là gì và vì sao cần kiểm chứng?

**Extension point** là vị trí được thiết kế để một hành vi, implementation hoặc thành phần khác có thể tham gia/thay thế mà **không phải sửa trực tiếp mọi bên sử dụng**.

Điểm mở rộng không nhất thiết xuất hiện dưới dạng **interface**; nó có thể là:

- Interface/abstract class và nhiều implementation.
- **Dependency injection token** hoặc binding trong composition root.
- Strategy được truyền qua constructor hoặc tham số.
- Plugin registry, factory, tên lớp trong cấu hình hoặc module loader.
- Event handler/command handler được framework phát hiện qua annotation/decorator.
- Callback/hook mà thư viện hoặc người dùng bên ngoài triển khai.
- Hợp đồng API giữa package, service hoặc extension do đối tác viết.
- Một hàm được inject thay cho việc tạo lớp riêng, nếu ngôn ngữ và kiến trúc phù hợp.

### 3.1. Phân biệt extension point đang dùng và extension point suy đoán

| Câu hỏi | Bằng chứng điểm mở rộng có giá trị | Chưa đủ cơ sở |
| --- | --- | --- |
| **Có biến thể thật không?** | Hai policy đang vận hành; hai adapter cho hai nhà cung cấp; môi trường test dùng fake có mục đích. | “Có thể tương lai cần ba nhà cung cấp nữa.” |
| **Ai chọn implementation?** | DI binding, factory có cấu hình hiện hữu, plugin manifest, lựa chọn theo thị trường. | Interface chỉ có một implementation, không thấy nơi thay thế. |
| **Hợp đồng có client độc lập không?** | Package công khai, nhóm khác triển khai plugin, consumer ngoài repo. | Chỉ import nội bộ từ một nơi, không có cam kết ổn định. |
| **Rủi ro khi xóa là gì?** | Mất test seam, hỏng cấu hình runtime, phụ thuộc vendor lan ra caller, phá API. | Chỉ thêm một lớp điều hướng mà không bổ sung ý nghĩa. |
| **Tần suất/lý do thay đổi?** | Provider thường đổi nhưng use case không phải sửa; đã có incident do phụ thuộc trực tiếp. | Một lần dự đoán thay đổi chưa được xác nhận. |

Không phải cứ có **hai implementation** là phải giữ interface bằng mọi giá: đôi khi hai lớp chỉ khác tên, có thể gộp đúng contract. Ngược lại, **một implementation** vẫn có thể đi kèm nhiều caller ngoài repository, hoặc test dùng fake tại ranh giới I/O.

### 3.2. Điểm mở rộng không đồng nhất với một interface

Giả sử phép tính phụ thuộc vào thời điểm hiện tại. Có thể chọn:

~~~typescript
type Now = () => Date;

function hasExpired(expiryAt: Date, now: Now): boolean {
  return now().getTime() >= expiryAt.getTime();
}
~~~

Trong hệ thống nhỏ, truyền một hàm **Now** có thể đơn giản hơn interface **Clock** và lớp **SystemClock**. Trong hệ thống lớn đã thống nhất về DI/lifecycle, interface Clock có thể dễ quản lý hơn.

Đây là **thay đổi cách biểu diễn điểm mở rộng**, không phải chứng minh điểm mở rộng không cần thiết. Khi xóa class, có thể vẫn cần **giữ hợp đồng thay thế** ở dạng khác.

### 3.3. Không suy từ số implementation được tìm thấy

Một search trong source repository chỉ trả về một lớp implements interface chưa chứng minh không có implementation nào khác:

- Plugin có thể được đóng gói thành artifact nằm ngoài repository.
- Test có thể tạo fake qua object literal, không viết **implements**.
- DI container có thể đăng ký implementation bằng token string.
- Framework có thể tìm lớp theo decorator/metadata hoặc reflection.
- Có thể tồn tại consumer của một version package đã phát hành.
- Class có thể là tên trong cấu hình, manifest, migration hoặc serialization.

Để khẳng định “không còn bên dùng”, cần xác định **phạm vi chứng minh**: chỉ nội bộ module, toàn repo, toàn workspace, mọi artifact được triển khai, hay cả consumer bên ngoài. **Không tìm thấy trong repo không có nghĩa là không tồn tại trong hệ thống.**

## 4. Bên gọi là ai? Không chỉ là những dòng gọi phương thức

Một lớp được “dùng” theo nhiều hình thức. Xóa nó phải xét cả **caller**, **người khởi tạo**, **người kế thừa**, **bên đăng ký**, **bên dựa vào tên/hợp đồng**.

### 4.1. Bản đồ bên gọi cần lập

| Loại bên dùng | Ví dụ | Rủi ro khi xóa |
| --- | --- | --- |
| **Caller trực tiếp** | **service.calculate()**, **new Facade()**. | Lỗi biên dịch hoặc thay đổi hành vi sau khi đổi dependency. |
| **Import/kiểu công khai** | **import { FeeFacade } from "package"**. | Phá API source-level hoặc package export, kể cả chưa thấy constructor call. |
| **Kế thừa/override** | **class CustomFee extends FeeFacade**. | Phá điểm mở rộng và hợp đồng thay thế. |
| **Dependency injection** | **container.bind(TOKEN).to(FeeFacade)**. | Runtime không resolve được token hoặc vòng đời dependency đổi. |
| **Reflection/annotation** | Framework tự quét lớp có decorator. | Endpoint/job/handler biến mất dù không có caller tĩnh. |
| **Registry/manifest/config** | Tên lớp, tên factory, module path trong JSON/YAML. | Runtime load thất bại hoặc plugin bị bỏ sót. |
| **Event/queue/scheduler** | Lớp handler được gọi khi có message hoặc cron. | Mất đường xử lý do caller ở framework/event bus. |
| **Test/mocks/fixtures** | Mock lớp hoặc dựa vào tên export. | Test phải di chuyển tới ranh giới đúng, có thể lộ thay đổi contract. |
| **Mã sinh/công cụ build** | Generator, schema compiler, auto wiring. | File được sinh lại, hoặc bản build khác vẫn cần lớp. |
| **Consumer ngoài repository** | App khách, SDK plugin, script vận hành. | Breaking change chưa được phát hiện bằng grep nội bộ. |
| **Giám sát/hợp đồng vận hành** | Metrics, tracing, AOP hoặc proxy dựa vào lớp. | Mất số liệu, chính sách retry/permission hoặc trace boundary. |

Không phải dự án nào cũng có tất cả. Nhưng càng gần **ranh giới công khai hoặc runtime động**, danh sách bên dùng càng khó chứng minh bằng static search.

### 4.2. Kiểm tra dependency phải đi cả hai chiều

Một phép xem xét nên đặt hai câu hỏi:

1. **Lớp này phụ thuộc vào ai?** Nó tự gọi policy, SDK, repository nào? Có thêm logic, state, cache, transaction hay metrics không?
2. **Ai phụ thuộc vào lớp này?** Caller nào yêu cầu tên lớp, chữ ký, kiểu, token, vòng đời, error mapping hoặc hợp đồng không được thay?

Ví dụ:

~~~text
CheckoutService ------\
                       > ShippingFeeFacade ---> ShippingFeePolicy
ShippingPreviewService-/
                       \
                        test / DI wiring / package exports?
~~~

Nhìn từ **ShippingFeeFacade**, phía phải cho biết lớp có thêm giá trị hay chỉ ủy quyền; phía trái cho biết **độ rộng ảnh hưởng nếu bỏ**. Dòng dưới là các nhóm cần xác minh, không phải bằng chứng chúng chắc chắn tồn tại.

### 4.3. Sự vắng mặt của bằng chứng phải được ghi đúng mức

| Phát hiện | Kết luận được phép đưa ra | Chưa được phép nói |
| --- | --- | --- |
| Search trong source không thấy nơi **new Foo()**. | Chưa thấy khởi tạo trực tiếp trong phạm vi tìm. | Foo không có người dùng. |
| Không thấy class khác **extends Foo**. | Không thấy subclass tĩnh trong code đã tìm. | Không tồn tại plugin hoặc subclass ngoài package. |
| Test unit chạy xanh sau đổi class. | Những hành vi trong bộ test vẫn đạt. | Mọi consumer hoặc config runtime đều tương thích. |
| Build nội bộ thành công. | Các target được build không còn lỗi compile. | API binary, reflection hoặc consumer đã phát hành không bị phá. |
| Dashboard không thấy lời gọi trong vài ngày. | Chưa quan sát lượt dùng trong cửa sổ và phạm vi telemetry ấy. | Không còn traffic, batch hàng tháng hoặc client offline. |

Khi thiếu quyền xem hệ thống bên ngoài, phải ghi **giới hạn bằng chứng** và yêu cầu người sở hữu hợp đồng/nhóm tích hợp xác nhận trước khi xóa export công khai.

## 5. Ví dụ xuyên suốt: một ShippingFeeFacade chỉ chuyển tiếp lời gọi

Giả sử ứng dụng đang tính phí vận chuyển theo chính sách **minh họa**:

1. Giao quốc tế: **150.000 VND**.
2. Giao nội địa bằng **EXPRESS**: **50.000 VND**.
3. Giao nội địa bằng **STANDARD**, subtotal từ **500.000 VND**: miễn phí.
4. Các đơn nội địa STANDARD còn lại: **25.000 VND**.

Đây là quy tắc giả định cho bài học; không đại diện cho chính sách của một doanh nghiệp thật. Input được coi là hợp lệ, tiền ở đơn vị đồng và việc tính phí không có tác dụng phụ.

### 5.1. Code ban đầu

~~~typescript
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = {
  countryCode: string;
  mode: DeliveryMode;
  subtotalVnd: number;
};

interface ShippingFeePolicy {
  quoteVnd(input: ShippingInput): number;
}

class DefaultShippingFeePolicy implements ShippingFeePolicy {
  quoteVnd(input: ShippingInput): number {
    if (input.countryCode !== "VN") return 150_000;
    if (input.mode === "EXPRESS") return 50_000;
    if (input.subtotalVnd >= 500_000) return 0;
    return 25_000;
  }
}

class ShippingFeeFacade {
  constructor(private readonly policy: ShippingFeePolicy) {}

  getFeeVnd(input: ShippingInput): number {
    return this.policy.quoteVnd(input);
  }
}

class CheckoutService {
  constructor(private readonly shipping: ShippingFeeFacade) {}

  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + this.shipping.getFeeVnd(input);
  }
}

class ShippingPreviewService {
  constructor(private readonly shipping: ShippingFeeFacade) {}

  previewFeeVnd(input: ShippingInput): number {
    return this.shipping.getFeeVnd(input);
  }
}
~~~

**Quan sát ban đầu:**

- **ShippingFeeFacade.getFeeVnd** chỉ gọi **ShippingFeePolicy.quoteVnd** và trả kết quả, không chuyển đổi dữ liệu, không kiểm tra bất biến, không log, không cache và không quản lý lỗi.
- Hai caller **CheckoutService** và **ShippingPreviewService** chỉ cần kết quả tính phí.
- **ShippingFeePolicy** tạo một hợp đồng thay thế, nhưng việc nó có đáng giữ hay không phải xem DI, test và khả năng biến thể **đang được dùng**.
- Tên **Facade** không tự làm lớp có giá trị kiến trúc; đồng thời lớp trung gian ngắn **cũng chưa đủ căn cứ** để xóa.

### 5.2. Giả thuyết cần kiểm chứng trước khi sửa

Giả thuyết: **ShippingFeeFacade** là một tầng ủy quyền không thêm giá trị; hai caller có thể phụ thuộc trực tiếp vào **ShippingFeePolicy** mà vẫn giữ hành vi, còn interface policy được giữ nếu nó là ranh giới thay thế có ích.

Phải kiểm tra các khả năng phản chứng:

| Cần xác minh | Nếu đúng thì sao? |
| --- | --- |
| **Facade** là API xuất ra cho package/ứng dụng khác. | Chưa thể xóa ngay; cần migration, deprecation và chính sách tương thích. |
| DI container bind tên **ShippingFeeFacade** theo token. | Phải đổi wiring/cấu hình và test lúc khởi động. |
| Facade được decorator gắn metric, retry, authorization hoặc transaction. | Không còn là chuyển tiếp vô nghĩa; xóa có thể làm mất hành vi vận hành. |
| Một provider khác được nạp động qua plugin. | Không được loại bỏ hợp đồng chọn provider hoặc registry cần thiết. |
| Test dùng fake của **ShippingFeePolicy** hoặc tương lai gần có hai provider đã xác nhận. | Có lý do giữ interface, dù xóa facade. |
| Có consumer định nghĩa subclass của facade. | Việc đổi class là thay đổi điểm mở rộng/API, có thể breaking. |
| Cả facade lẫn interface chỉ được dùng nội bộ, không có behavior đặc biệt. | Có cơ sở cân nhắc bỏ facade, rồi đánh giá riêng interface. |

**Phân tách hai quyết định:** Bỏ **ShippingFeeFacade** **không bắt buộc** bỏ **ShippingFeePolicy**. Xóa toàn bộ tầng trừu tượng cần bằng chứng bổ sung.

### 5.3. Phương án A — Bỏ đúng một lớp Middle Man, giữ điểm mở rộng

Sau khi xác nhận facade không có bên dùng ẩn hoặc ràng buộc công khai, chuyển caller phụ thuộc trực tiếp vào policy:

~~~typescript
// Giữ ShippingInput, ShippingFeePolicy, DefaultShippingFeePolicy
// như ở ví dụ trước.

class CheckoutService {
  constructor(private readonly shipping: ShippingFeePolicy) {}

  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + this.shipping.quoteVnd(input);
  }
}

class ShippingPreviewService {
  constructor(private readonly shipping: ShippingFeePolicy) {}

  previewFeeVnd(input: ShippingInput): number {
    return this.shipping.quoteVnd(input);
  }
}

const shippingPolicy: ShippingFeePolicy =
  new DefaultShippingFeePolicy();

const checkoutService = new CheckoutService(shippingPolicy);
const previewService = new ShippingPreviewService(shippingPolicy);
~~~

Trong bản cuối của phương án A, **ShippingFeeFacade** không còn được dùng bởi hai caller này và có thể được xóa **khi kiểm tra mọi bên dùng khác đạt**. Lợi ích:

- Một tầng gọi ít giá trị bị bỏ, đường truy vết phí ngắn hơn.
- **ShippingFeePolicy** vẫn là nơi thay thế policy/fake nếu có bằng chứng cần.
- Caller chỉ biết **hợp đồng tính phí**, không biết lớp triển khai.
- Quy tắc phí vẫn ở một nơi, không bị sao chép vào CheckoutService và ShippingPreviewService.

**Quan trọng:** đoạn code này là một *snapshot sau refactor*, không chạy đồng thời với các định nghĩa **CheckoutService** trùng tên ở mục 5.1. Trong repository thật, sửa định nghĩa hiện hữu và caller theo từng bước, rồi kiểm tra compile/test.

### 5.4. Phương án B — Nếu interface cũng chưa mang giá trị, dùng hàm thuần

Nếu đã kiểm tra rằng chính sách hiện chỉ có một cách tính, không có contract thay thế, không có dependency I/O và không có test seam cần thiết, một hàm thuần có thể là lựa chọn đơn giản:

~~~typescript
function quoteShippingVnd(input: ShippingInput): number {
  if (input.countryCode !== "VN") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

class CheckoutService {
  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + quoteShippingVnd(input);
  }
}

class ShippingPreviewService {
  previewFeeVnd(input: ShippingInput): number {
    return quoteShippingVnd(input);
  }
}
~~~

Đây là phương án **tối giản hơn** nhưng đi xa hơn phương án A: bỏ cả lớp facade, interface và implementation class. Vì thế điều kiện áp dụng **nghiêm ngặt hơn**. Nó phù hợp khi tính phí là logic thuần, không có biến thể đang cần, không có dependency injection quan trọng và API cũ không có consumer chưa di chuyển.

Nếu yêu cầu thật sự có hai chính sách theo thị trường hoặc cần thay provider runtime, hàm thuần với **if** có thể vẫn phù hợp cho số biến thể nhỏ, nhưng cần xác minh phạm vi; đừng xóa ranh giới thay thế chỉ vì dự đoán “sẽ không bao giờ đổi”.

### 5.5. Một phương án thường bị bỏ qua: giữ facade vì API bên ngoài

Nếu **ShippingFeeFacade** đã là phần export công khai, có thể di chuyển caller nội bộ sang policy nhưng **giữ lớp tương thích**:

~~~typescript
/** @deprecated Internal callers should use ShippingFeePolicy. */
class ShippingFeeFacade {
  constructor(private readonly policy: ShippingFeePolicy) {}

  getFeeVnd(input: ShippingInput): number {
    return this.policy.quoteVnd(input);
  }
}
~~~

Lớp này hiện không còn nhiều logic, nhưng đang đóng vai trò **compatibility shim**. Xóa nó là một **thay đổi hợp đồng**, không phải refactoring thuần túy đối với consumer bên ngoài. Việc đánh dấu deprecated và kế hoạch gỡ phải tuân theo chính sách phiên bản của package, mức bảo đảm API và nhóm consumer thực tế.

Không nên duy trì compatibility shim vĩnh viễn mà không có lý do; cũng không được xóa ngay khi chưa biết bên dùng. Có thể đặt điều kiện loại bỏ: xác nhận không còn consumer ở các phiên bản đang hỗ trợ, kết thúc thời hạn migration, chạy contract tests và phát hành thay đổi phiên bản phù hợp.

## 6. Kiểm chứng bằng test: cùng kết quả chưa đủ, phải cùng hợp đồng

Với **ShippingFeeFacade** không có tác dụng phụ, test bảo toàn hành vi có thể so sánh đầu ra trước/sau:

~~~typescript
// Snapshot cho giai đoạn migration, khi lớp cũ vẫn còn.
const cases: Array<{ input: ShippingInput; expectedFeeVnd: number }> = [
  {
    input: { countryCode: "VN", mode: "STANDARD", subtotalVnd: 499_999 },
    expectedFeeVnd: 25_000
  },
  {
    input: { countryCode: "VN", mode: "STANDARD", subtotalVnd: 500_000 },
    expectedFeeVnd: 0
  },
  {
    input: { countryCode: "VN", mode: "EXPRESS", subtotalVnd: 700_000 },
    expectedFeeVnd: 50_000
  },
  {
    input: { countryCode: "SG", mode: "STANDARD", subtotalVnd: 700_000 },
    expectedFeeVnd: 150_000
  }
];

describe("shipping facade migration", () => {
  const policy = new DefaultShippingFeePolicy();
  const legacyFacade = new ShippingFeeFacade(policy);

  it.each(cases)("preserves fee for $input", ({ input, expectedFeeVnd }) => {
    expect(legacyFacade.getFeeVnd(input)).toBe(expectedFeeVnd);
    expect(policy.quoteVnd(input)).toBe(expectedFeeVnd);
  });
});
~~~

Test trên cho thấy **kết quả tính phí** ở bốn ca, trong phạm vi đầu vào hợp lệ. Phần **expectedFeeVnd** giúp tránh chỉ chứng minh rằng hai phiên bản cùng sai một quy tắc. Với production cần test thêm các trường hợp thuộc contract như dữ liệu trống/không hợp lệ, thời điểm tính, việc lưu báo giá và phần trăm/tiền tệ nếu có.

### 6.1. Test hành vi của caller, không chỉ policy

Ví dụ, **CheckoutService.totalVnd** phải bao gồm phí, còn **ShippingPreviewService.previewFeeVnd** chỉ trả phí:

~~~typescript
const shippingPolicy = new DefaultShippingFeePolicy();

const checkout = new CheckoutService(shippingPolicy);
const preview = new ShippingPreviewService(shippingPolicy);

const input: ShippingInput = {
  countryCode: "VN",
  mode: "STANDARD",
  subtotalVnd: 400_000
};

expect(checkout.totalVnd(input)).toBe(425_000);
expect(preview.previewFeeVnd(input)).toBe(25_000);
~~~

Đoạn này dựa trên **phiên bản các lớp ở phương án A**. Sau khi đổi constructor và DI wiring, test tích hợp phải kiểm tra dịch vụ được khởi tạo đúng, không chỉ test trực tiếp policy.

### 6.2. Checklist kiểm thử theo loại ranh giới

| Ranh giới bị tác động | Test/kiểm chứng nên làm |
| --- | --- |
| **Hàm thuần** | Ca thường, ca biên, đầu vào được hỗ trợ, kết quả trước/sau, test quy tắc nghiệp vụ. |
| **DI/container** | Smoke test khởi động, resolve token, scope singleton/request/transient, vòng đời và disposal. |
| **Adapter bên ngoài** | Contract test chuyển đổi dữ liệu, mã lỗi, timeout, retry, idempotency và mock server nếu phù hợp. |
| **Transaction/I/O** | Thứ tự ghi/phát, lỗi một phần, rollback, concurrency, retry và quan sát trạng thái đã cam kết. |
| **Plugin/extension** | Nạp bằng manifest/config, hook được gọi thật, tương thích version, sandbox/permissions nếu có. |
| **Public library API** | Compile consumer mẫu với phiên bản được hỗ trợ, export path, chữ ký, semver và test tương thích. |
| **Serialization/ORM** | Tên kiểu/field lưu trữ, mapper, migration và đọc dữ liệu lịch sử. |
| **Quan sát vận hành** | Metrics, trace, logs, circuit breaker và các hành vi liên quan bị ảnh hưởng khi bỏ wrapper. |

**Không chạy một bộ test không liên quan để đánh dấu hoàn thành giả.** Kiểm chứng phải gắn với những giả thuyết về ranh giới đã lập ở bước điều tra.

## 7. Tìm bên gọi ẩn và điểm mở rộng có hiệu lực

Trong công việc thực tế, developer có thể dùng khả năng tìm kiếm IDE hoặc công cụ phân tích dependency. Tuy nhiên, bước chẩn đoán phải vượt qua việc chỉ tìm **tên class**.

### 7.1. Danh sách các câu hỏi khi rà soát call site

1. **Import/caller trực tiếp:** lớp được import từ module nào, được new ở đâu, method nào được gọi, constructor được truyền vào đâu?
2. **Kiểu và kế thừa:** có code khai báo kiểu của class, implement interface, extends class hoặc override method không?
3. **DI:** class hoặc token nào được bind tại composition root? Có scope, decorator, interceptor hoặc proxy đi kèm không?
4. **Framework discovery:** route, job, handler, plugin nào được đăng ký bằng decorator, annotation, naming convention hoặc reflection?
5. **Cấu hình:** có tên class, string token, module path hoặc key trong manifest, environment/config, build descriptor không?
6. **Runtime dispatch:** event bus, scheduler, CLI, script triển khai và queue consumer có thể gọi nó gián tiếp không?
7. **Consumer ngoài repo:** lớp có nằm trong package public, SDK, plugin API hoặc hợp đồng tích hợp do nhóm khác dùng không?
8. **Test và công cụ:** fixture, mock, snapshot, mã sinh, migration hay telemetry có dựa vào tên, export hoặc vòng đời lớp không?

Không cần giữ một class chỉ vì ai đó *có thể* dùng về lý thuyết. Cần xác định **rủi ro có căn cứ** và phạm vi kiểm chứng; nếu không thể rà soát consumer bên ngoài, đừng tuyên bố xóa là không breaking.

### 7.2. Tại sao “Find Usages” có thể bỏ sót?

Giả sử runtime cấu hình:

~~~text
shipping.provider = "DefaultShippingFeePolicy"
~~~

Không có chỗ nào gọi trực tiếp **new DefaultShippingFeePolicy()** trong mã nghiệp vụ, vì framework nạp theo tên. Xóa hoặc đổi tên class có thể làm ứng dụng không khởi động.

Một ví dụ khác:

~~~typescript
// Runtime có thể gọi handler qua metadata/registry,
// không có hàm nghiệp vụ trực tiếp gọi handle().
@MessageHandler("shipment.created")
class ShipmentCreatedHandler {
  handle(event: ShipmentCreated): Promise<void> {
    // ...
  }
}
~~~

Đoạn decorator là **mã minh họa**, không gắn với một framework cụ thể. Nếu hệ thống quét và đăng ký class này ở runtime, việc xem nó “không có caller” bằng tìm kiếm tĩnh là sai.

### 7.3. Kiểm tra mức độ công khai của API

Phân loại class theo mức ảnh hưởng trước khi xóa:

| Phạm vi | Có thể kiểm chứng bằng | Mức thận trọng |
| --- | --- | --- |
| **Private/internal trong một module** | Caller cùng module, unit tests, wiring. | Tương đối dễ migration khi toàn bộ caller nằm trong quyền kiểm soát. |
| **Internal trong monorepo** | Cross-package imports, build graph, integration tests. | Kiểm tra release độc lập, runtime configs và dependencies được deploy. |
| **Public package/API** | Changelog, semver, consumer matrix, deprecation policy. | Không xóa ngay nếu có hợp đồng tương thích hoặc consumer chưa nâng cấp. |
| **Plugin SPI / framework hook** | Manifest, extension implementation, runtime loading, bên phát triển plugin. | Một implementation nội bộ không phản ánh toàn bộ người triển khai bên ngoài. |
| **Cross-service/event contract** | Event schema, consumer registry, hợp đồng phiên bản. | Việc xóa class adapter có thể làm thay đổi tên, shape hoặc timing trên wire. |

Nếu lớp chỉ tồn tại trong module nhưng một package public **re-export** nó, phạm vi thực tế là public. Đừng chỉ nhìn modifier **private/public** trong file định nghĩa.

## 8. Khi lớp trung gian đáng giữ dù chỉ forward một lời gọi

Một class có thể có giá trị **ở vị trí được đặt trong đồ thị phụ thuộc**, chứ không nằm ở phần thân method.

### 8.1. Điểm cô lập vendor

**EmailGatewayAdapter** có thể chỉ gọi **vendor.sendEmail** sau khi đổi model. Nó ngăn application service phụ thuộc trực tiếp vào cách SDK biểu diễn lỗi, auth và payload. Khi vendor thay API, một adapter tập trung có thể giảm Shotgun Surgery.

### 8.2. API facade công khai

**OrderClient** có thể forward nhiều lời gọi sang client HTTP nội bộ. Nhưng với consumer, nó là **hợp đồng ổn định** không ràng buộc vào cấu trúc bên trong của SDK. Xóa để người dùng gọi **HttpClient** trực tiếp có thể tăng coupling và breaking changes.

### 8.3. Decorator/proxy với hành vi ngoài phần thân

Một method nhìn như forward có thể được framework gắn **transaction, authentication, retry, caching, tracing** thông qua decorator/interceptor. Nếu xóa, những hành vi này không tự di chuyển theo.

Không dựa vào tên decorator một cách máy móc: kiểm tra **cấu hình runtime và test** xem nó có đang có hiệu lực thực sự không.

### 8.4. Test seam cho dependency không thuần

Clock, random generator, payment gateway và storage port có thể chỉ một production implementation nhưng test cần fake hoặc simulator để kiểm soát thời gian, lỗi hoặc dữ liệu. Cần cân nhắc hợp đồng phù hợp thay vì xóa seam rồi buộc test dùng đồng hồ thật, mạng thật.

### 8.5. Boundary giữ invariant hoặc chính sách

Một lớp **OrderStatusTransition** chỉ một phương thức vẫn có thể tập trung luật chuyển trạng thái từ DRAFT → PAID → FULFILLED. Nếu bỏ nó và cho nhiều caller tự sửa status, cùng quyết định bị sao chép, dẫn đến **Duplicate Code** và **Shotgun Surgery**.

Tất nhiên, luật chuyển trạng thái có thể hợp lý hơn nếu được đặt **trong entity Order**; vấn đề là chọn **chủ sở hữu bất biến đúng**, không nhất thiết giữ nguyên tên class hiện tại.

## 9. Khi xóa lớp là quyết định hợp lý

Một ứng viên mạnh để xóa thường có nhiều bằng chứng cùng hướng:

- Không thêm validation, mapping, quyền truy cập, error handling, caching hoặc chính sách.
- Không sở hữu bất biến, dữ liệu, vòng đời hoặc ranh giới transaction.
- Không có điểm thay thế đang được sử dụng hoặc đã được xác nhận cần.
- Bên gọi và nơi khởi tạo nằm trong phạm vi có thể kiểm soát.
- Không là public API, plugin SPI, mã nạp theo cấu hình hoặc contract runtime còn hiệu lực.
- Đổi caller sang dependency/hàm trực tiếp **làm giảm độ gián tiếp** mà không tăng phụ thuộc không mong muốn.
- Test trước/sau bảo toàn hành vi; có cách rollback nếu integration không như dự đoán.

Một số tình huống điển hình:

| Trường hợp | Có thể làm gì? | Điều kiện |
| --- | --- | --- |
| **PassThroughFeeService** chỉ gọi **FeePolicy.quote**. | **Remove Middle Man**; caller dùng policy. | Policy là contract phù hợp và không có bên dùng ẩn của service. |
| **MultiplyByTwoCalculator** chỉ bọc một phép toán dùng một nơi. | Đổi sang hàm thuần hoặc inline phép toán. | Không có contract/bất biến, không làm ý nghĩa mờ đi. |
| **LegacyFacade** đã deprecated, mọi consumer được hỗ trợ đã di chuyển. | Xóa khi hết thời hạn hỗ trợ. | Release/migration policy cho phép; contract test đạt. |
| **Factory** chỉ trả một implementation không có cấu hình, lifecycle hoặc extension. | Khởi tạo trực tiếp tại composition root. | Không có plugin/config hoặc test phụ thuộc factory. |
| **Adapter** mỏng che vendor SDK. | Thường **giữ**, có thể tinh chỉnh API. | Nếu adapter thực sự cô lập tích hợp và lỗi ngoài miền. |
| **Value object** giữ định dạng/giới hạn hợp lệ. | Thường **giữ** khi bất biến quan trọng. | Nếu đổi sang primitive sẽ mở đường cho giá trị không hợp lệ. |

Ngay cả khi điều kiện đều đúng, vẫn cần chọn **thời điểm thay đổi**. Ví dụ xóa class công khai chỉ hợp lệ ở bản major phù hợp, dù nội bộ không còn caller.

## 10. Quy trình refactoring có kiểm chứng

### Bước 1 — Nêu giả thuyết bằng một thay đổi thực tế

Ví dụ: “Khi chỉnh cách tính phí nội địa, developer phải đi qua CheckoutService → ShippingFeeFacade → ShippingFeePolicy, dù facade không thực hiện quyết định nào. Có thể bỏ facade để giảm một tầng mà giữ policy.”

Không bắt đầu từ “class này chỉ có bốn dòng, hãy xóa”.

### Bước 2 — Ghi trách nhiệm và hành vi thực

Kiểm tra method, field, constructor, inheritance, decorator, static initialization, side effect, error mapping và cache/lifecycle. Phân biệt tên nghe có vẻ quan trọng với **chức năng được thực thi**.

Nếu lớp chỉ forward, thử đặt câu hỏi phản chứng: liệu nó có đang là **API facade/adapter công khai** hoặc **hook runtime** không?

### Bước 3 — Lập bản đồ bên gọi, cả đường tĩnh và động

Ghi danh sách consumer trực tiếp, import/export, subclass, DI binding, cấu hình, plugin, event, test, mã sinh và client ngoài repo. Với mỗi nhóm, đánh dấu **đã kiểm tra**, **không áp dụng** hoặc **chưa biết**.

Phải ghi **phạm vi đã rà soát**, không chỉ ghi một dòng “find usages = 0”. Nếu chưa xác minh được consumer ngoài repo nhưng class là public export, không thể coi xóa là chắc chắn an toàn.

### Bước 4 — Đặt test bảo vệ hành vi hiện tại

Ghi expected output từ yêu cầu, test các trường hợp biên và lỗi. Với lớp có I/O, cần test độ tin cậy và thứ tự tác dụng phụ; với DI/framework, cần smoke/integration test wiring. Không thêm đổi chính sách nghiệp vụ vào cùng bước xóa lớp.

### Bước 5 — Thử thay một caller trước

Chuyển **CheckoutService** từ facade sang policy, kiểm tra type/build/test. Rồi chuyển **ShippingPreviewService**. Trong thời gian migration, có thể giữ facade để những caller khác chưa chuyển vẫn hoạt động.

Nếu việc chuyển tạo dependency không phù hợp (ví dụ use case nay biết trực tiếp vendor SDK), dừng và xem lại: có thể facade là boundary quan trọng, hoặc adapter cần được cải thiện chứ không xóa.

### Bước 6 — Cập nhật wiring và public contract có chủ đích

Đổi DI token, factory, runtime config, provider lifecycle và test tương ứng. Nếu có bên dùng ngoài package, dùng deprecation/adapter tương thích và kế hoạch phát hành. **Chỉ xóa class khi mọi phạm vi đã được xử lý theo hợp đồng hỗ trợ.**

### Bước 7 — Kiểm tra lại bằng kịch bản ban đầu

Sau refactor, một thay đổi phí nội địa cần sửa ở đâu? Người đọc có ít lớp trung gian hơn không? Fake/test seam còn hoạt động không? Caller có phụ thuộc trực tiếp SDK hoặc dữ liệu nội bộ hơn trước không? Error mapping, log và metric có giữ nguyên không?

### Bước 8 — Ghi quyết định và điều kiện xem lại

Lưu ngắn: lớp nào được gộp/xóa; vì sao được coi là không tạo giá trị; những nhóm caller nào đã kiểm; test nào bảo vệ; API nào còn deprecation; rủi ro/điều kiện cần xem lại. Không cần tài liệu dài khi chỉ xóa private wrapper đơn giản; cần đầy đủ hơn khi động đến API hoặc extension.

## 11. Tránh ba sai lầm thường gặp

### 11.1. “Chỉ có một implementation, xóa interface”

~~~typescript
interface PaymentGateway {
  charge(orderId: string, amountVnd: number): Promise<void>;
}
~~~

Giả sử chỉ có **RealPaymentGateway** trong production. Interface vẫn có thể là ranh giới của use case với cổng thanh toán và cho test mô phỏng lỗi mạng. Nếu xóa, use case có thể bị buộc biết SDK, làm test phụ thuộc kết nối thật hoặc phá hợp đồng plugin.

**Cách kiểm tra:** có test fake? có DI? có hợp đồng tích hợp hoặc kỳ vọng đổi provider thực tế? nếu không, interface có thể là ứng viên giản lược, nhưng không dựa vào số implementation duy nhất.

### 11.2. “Không thấy chỗ new, chắc chắn không ai dùng”

Một handler được framework tạo theo annotation hoặc tên class trong manifest sẽ không có nơi **new** rõ ràng. Khi xóa nó, sự kiện có thể không được xử lý. **Find Usages** không thay được test nạp framework, rà soát cấu hình và hiểu công cụ đăng ký runtime.

### 11.3. “Gộp hết các lớp để giảm độ phức tạp”

Nếu nhiều lớp đang cô lập policy, repository, notification adapter và use-case orchestration, gộp chúng có thể tạo **Large Class** hoặc **Feature Envy**. Khi đó xóa cấu trúc ít giá trị đã biến thành **phá ranh giới trách nhiệm có giá trị**.

**KISS** hướng đến cách diễn đạt dễ suy luận, không phải ít class nhất. **YAGNI** phản đối extension chưa cần, không phản đối validation, test, transaction hoặc tích hợp đã tồn tại. **DRY** khuyến khích một nguồn cho cùng quyết định, không phải gom mọi bước khác trách nhiệm vào một lớp.

## 12. Các chỉ số giúp theo dõi, nhưng không thay quyết định

| Bằng chứng/chỉ số | Gợi ý | Hạn chế |
| --- | --- | --- |
| **Số class, số lớp gián tiếp, độ sâu call chain** | Phát hiện code cần đi qua nhiều tầng không có quyết định. | Một tầng adapter có thể cần thiết vì hợp đồng rõ. |
| **LOC, số method/field** | Tìm ứng viên Lazy Class hoặc lớp chỉ forward. | Lớp một method vẫn có thể là extension point quan trọng. |
| **Fan-in / fan-out** | Xem bao nhiêu caller và dependency có thể bị tác động. | Không ghi nhận hết reflection, plugin hoặc client ngoài repo. |
| **Change history / co-change** | Xem wrapper và lớp bọc thường đổi cùng nhau chỉ để đổi chữ ký. | Co-change do release hoặc chỉnh format không chứng minh thừa. |
| **Coverage và contract tests** | Ghi nhận hành vi nào đã được kiểm chứng. | Test xanh không chứng minh API ngoài repo không bị phá. |
| **Số mock/DI binding** | Phát hiện quá nhiều abstraction vô ích hoặc seam có mục đích. | Nhiều mock có thể do kiến trúc phụ thuộc I/O hợp lý. |
| **Thời gian sửa một yêu cầu** | So sánh chi phí tìm hiểu, thay đổi và kiểm thử trước/sau. | Phụ thuộc kinh nghiệm nhóm và độ phức tạp yêu cầu. |
| **Production telemetry** | Xem lượt dùng một API/extension trong cửa sổ đo. | Không quan sát được client offline, batch hiếm hoặc môi trường khác. |

Ví dụ một bảng đánh giá **kỳ vọng** cho phương án A ở mục 5:

| Tiêu chí | Trước | Sau kỳ vọng |
| --- | --- | --- |
| Lớp đi qua khi tính phí | Checkout → Facade → Policy. | Checkout → Policy. |
| Nơi quyết định chính sách phí | Một implementation policy. | Vẫn một implementation policy. |
| Điểm thay thế | Interface policy và facade. | Interface policy, không cần facade nội bộ. |
| Số nơi cần sửa khi đổi công thức | Policy; có thể cả wrapper khi đổi chữ ký. | Policy; caller ít bị kéo theo nếu hợp đồng giữ ổn định. |
| Rủi ro mới | Bên dùng có thể phụ thuộc vào facade. | Phải chứng minh mọi caller/wiring cần thiết đã migrate. |
| Hành vi tiền/đơn hàng | Theo quy tắc minh họa. | Phải giữ nguyên qua test. |

Đây là **tiêu chí cần xác minh**, không phải số liệu đo từ một codebase cụ thể. Không được tuyên bố refactor thành công chỉ vì call depth giảm một tầng nếu lại mất instrumentation hoặc phá public API.

## 13. Những tình huống dễ nhầm trong code review

### Tình huống A — Một adapter một method

**Quan sát:** **ErpCustomerAdapter** có một method đổi kiểu request nội bộ sang schema của ERP; chỉ có một ERP production.

**Chẩn đoán:** lớp ít method nhưng ranh giới tích hợp có giá trị. Nếu bỏ adapter, nhiều caller phải biết mã lỗi và schema ERP; có thể tạo Shotgun Surgery khi vendor thay đổi. Kiểm chứng bằng contract tests, dependency graph và lịch sử đổi API trước khi gộp.

### Tình huống B — Facade nội bộ chỉ forward

**Quan sát:** **CartTotalFacade.getTotal** chỉ gọi **CartTotalPolicy.calculate**; mọi caller nội bộ có thể truy cập policy, không có DI token riêng hoặc tác dụng phụ.

**Chẩn đoán:** ứng viên **Remove Middle Man** hợp lý. Kiểm tra mọi caller, chuyển dần, test các trường hợp giảm giá/thuế và bỏ facade khi không còn contract cần bảo vệ. Không đưa logic tính tiền vào từng caller.

### Tình huống C — Interface chỉ một implementation nhưng test dùng fake

**Quan sát:** **Clock** chỉ có **SystemClock** trong production; test thời hạn hoàn tiền dùng **FakeClock** và kiểm tra mốc 24 giờ.

**Chẩn đoán:** ranh giới thay thế vẫn tạo giá trị. Có thể giữ interface hoặc chuyển thành injectable function nếu phù hợp, nhưng bỏ khả năng kiểm soát thời gian sẽ làm test khó và dễ không ổn định.

### Tình huống D — Factory được gọi qua cấu hình

**Quan sát:** không có caller trực tiếp của **PaymentPluginFactory**, nhưng runtime config chọn plugin theo key. Một PR muốn xóa vì IDE báo “unused”.

**Chẩn đoán:** phải kiểm tra composition root, registry, manifest và smoke test môi trường. Nếu factory thực sự là hook, xóa có thể làm mất đường tải plugin. Bằng chứng IDE không đủ.

### Tình huống E — Compatibility shim đã hết vòng đời?

**Quan sát:** SDK còn class **OldBillingClient** chỉ gọi **NewBillingClient**. Nội bộ không dùng; đối tác vẫn có thể cài phiên bản cũ.

**Chẩn đoán:** đây là lớp ít logic nhưng có giá trị tương thích. Chỉ bỏ theo chính sách semver, thời hạn deprecation và bằng chứng về những consumer được hỗ trợ; không xóa bằng một PR nội bộ không có kế hoạch phát hành.

### Tình huống F — Một lớp mỏng nhưng mang transaction boundary

**Quan sát:** **CompleteEnrollmentHandler** chỉ gọi vài service, nhưng được framework quản lý transaction và authorization.

**Chẩn đoán:** xóa handler có thể mất transaction/authorization dù các method trông như forward. Cần xem decorator/config, test lỗi và ranh giới use case. Nếu đơn giản hóa, chuyển trách nhiệm một cách rõ ràng, không chỉ chuyển code.

### Tình huống G — Các wrapper sinh tự động

**Quan sát:** hàng trăm class nhỏ được generator tạo theo schema RPC. Chúng có ít logic và lặp cú pháp.

**Chẩn đoán:** sửa hoặc thay generator/schema nếu có nhu cầu, không xóa thủ công từng file. Caller có thể phụ thuộc vào code được sinh lại, tên type hay cấu trúc serialization. Dùng contract tests và kiểm tra quy trình sinh code.

### Tình huống H — Xóa facade khiến controller biết chi tiết DB

**Quan sát:** một lớp **OrderRepositoryFacade** nhìn như chuyển tiếp nhưng đang là nơi duy nhất che ORM. Sau khi xóa, controller trực tiếp gọi **orm.entityManager.find** ở nhiều nơi.

**Chẩn đoán:** có thể đổi tên và làm rõ ranh giới repository, không nên loại bỏ cô lập persistence chỉ để giảm một class. Khi ORM đổi hoặc cần query policy thống nhất, coupling sẽ tăng. Đây là phản chứng với giả thuyết “facade thừa”.

## 14. Bài tập tự kiểm tra

### Bài 1 — Một dòng code có đáng giữ class?

~~~typescript
class AddService {
  add(a: number, b: number): number {
    return a + b;
  }
}
~~~

Class chỉ dùng ở một nơi, không có contract, state, DI, mock hoặc caller bên ngoài.

**Câu hỏi:** Bạn sẽ quyết định thế nào?

**Gợi ý:** Đây là ứng viên bỏ class hoặc dùng hàm thuần, vì chưa thấy trách nhiệm riêng. Nhưng trước khi xóa vẫn cần kiểm tra import/caller, test và ý nghĩa miền của phép cộng; nếu nó thực sự là phép cộng tiền gắn đơn vị, vấn đề có thể cần value object hoặc policy chứ không phải inline bừa.

### Bài 2 — Một interface, hai fake trong test

Ứng dụng có **NotificationSender** với một implementation SMTP production. Unit test dùng fake thành công và fake lỗi để kiểm tra retry.

**Câu hỏi:** Một implementation production có đủ căn cứ xóa interface không?

**Gợi ý:** Không. Interface đang giữ test seam và cô lập I/O. Có thể thiết kế lại contract nếu quá rộng, nhưng cần giữ khả năng mô phỏng lỗi và tránh dependency SMTP lan vào nghiệp vụ.

### Bài 3 — Không thấy caller nhưng class có decorator

**NightlyReconciliationJob** không được gọi từ source code nghiệp vụ. Nó được đăng ký bằng decorator của scheduler.

**Câu hỏi:** Lệnh “Find Usages = 0” nói được điều gì?

**Gợi ý:** Chỉ cho thấy không thấy caller tĩnh trong phạm vi tìm. Phải kiểm tra scheduler registration, job name/config, runtime smoke test và lịch chạy; xóa sai có thể làm mất xử lý đối soát.

### Bài 4 — Xóa lớp rồi tăng coupling

Một wrapper 30 dòng được bỏ, khiến 12 caller trực tiếp import **VendorPaymentSdk** và tự map mã lỗi.

**Câu hỏi:** Refactor có thật sự giảm chi phí thay đổi?

**Gợi ý:** Chưa chắc; wrapper có thể là adapter chống rò rỉ vendor. Khi SDK đổi mã lỗi, phải sửa nhiều nơi. Nên giữ hoặc cải thiện một port/adapter tập trung, đo rủi ro thay đổi chứ không chỉ số class.

### Bài 5 — Facade public chỉ forward

Package phát hành class **LegacyOrdersFacade** mà partner dùng. Nội bộ đã migrate sang interface mới.

**Câu hỏi:** Có thể xóa class ngay ở bản patch không?

**Gợi ý:** Không khi còn cam kết tương thích và consumer được hỗ trợ. Cần kiểm tra chính sách version, thông báo deprecated, hợp đồng consumer, migration và thời điểm gỡ. Nội bộ không dùng không đồng nghĩa public API không dùng.

### Bài 6 — Điểm mở rộng hay kiến trúc tưởng tượng?

Một dự án chỉ có một cách tính thuế cố định, không có nhu cầu đa quốc gia, vẫn có **TaxPolicyRegistry**, **TaxPolicyFactory**, **TaxPolicyResolver** và **DefaultTaxPolicyStrategy**. Mọi tầng chỉ chuyển tiếp.

**Câu hỏi:** Những bằng chứng nào có thể khiến ta giữ một phần cấu trúc?

**Gợi ý:** Tìm policy có biến thể thật, hợp đồng đối tác, DI, lifecycle, test seam hoặc yêu cầu tương thích. Nếu không, cân nhắc loại các tầng trung gian, giữ một hàm/policy dễ kiểm tra. Không gộp cả logic thuế vào controller chỉ vì muốn giảm số class.

### Bài 7 — Giao dịch và annotation

Một lớp **TransferHandler** có 15 dòng, gọi **debit** rồi **credit**; framework gắn transaction ở cấp handler.

**Câu hỏi:** Có nên inline vào controller và xóa handler?

**Gợi ý:** Không trước khi chứng minh transaction boundary vẫn được giữ. Nếu hai thao tác cần nguyên tử, inline có thể phá bất biến trong trường hợp lỗi. Xem runtime wiring, transaction tests và quyền truy cập trước khi quyết định.

### Bài 8 — Hai lớp có tên khác nhưng cùng một trách nhiệm?

**DomesticShippingFee** và **InternationalShippingFee** cùng implement **ShippingFeePolicy**, mỗi policy có luật khác, đang vận hành ở hai thị trường.

**Câu hỏi:** Nên xóa interface và gộp mọi thứ vì “chỉ có hai implementation” không?

**Gợi ý:** Hai policy là biến thể thật với điều kiện khác nhau. Có thể giữ interface/strategy hoặc dùng một policy với phân nhánh rõ nếu đơn giản hơn, nhưng phải đánh giá coupling, test và lịch sử thay đổi. Không thể kết luận chỉ từ số implementation.

### Bài 9 — Metrics biến mất sau refactor

Một proxy **ShippingFeeFacade** nhìn như forward, nhưng metric **shipping.quote.latency** được interceptor gắn vào class này. Sau xóa, metric ngừng xuất hiện.

**Câu hỏi:** Giả thuyết điều tra ban đầu thiếu gì?

**Gợi ý:** Thiếu rà soát hành vi ngoài phần thân method và runtime instrumentation. Cần đưa metric sang boundary phù hợp hoặc giữ proxy, viết test/kiểm tra dashboard và xem yêu cầu quan sát vận hành.

### Bài 10 — Chứng minh “không có consumer”

IDE không tìm thấy import của **OldReportApi**; tuy nhiên package được publish cho khách hàng ngoài công ty, không có quyền xem repo của họ.

**Câu hỏi:** Có thể khẳng định class không còn dùng không?

**Gợi ý:** Không. Chỉ có thể nói không thấy consumer trong phạm vi nội bộ. Phải kiểm tra hợp đồng hỗ trợ, telemetry nếu có, thông báo deprecation và kế hoạch version; nếu không đủ bằng chứng, giữ compatibility shim hoặc xử lý như breaking change theo quy trình.

## 15. Mẫu ghi chú quyết định giữ hay bỏ một lớp

Để code review có căn cứ, ghi ngắn những điều sau:

| Mục | Câu hỏi và bằng chứng cần có |
| --- | --- |
| **Ứng viên** | Lớp nào? Tại sao nghi ít giá trị: chỉ forward, ít state, factory không dùng hay extension suy đoán? |
| **Giá trị hiện tại** | Lớp giữ invariant, API, adapter, DI seam, lifecycle, transaction, cache, telemetry hoặc compatibility gì? |
| **Bên gọi trực tiếp** | Import, new, method calls, subclass, các module sử dụng đã được xác minh? |
| **Bên dùng động** | Framework scan, DI token, registry, manifest, config, job/event/CLI, mã sinh được kiểm tra thế nào? |
| **Bên dùng ngoài repo** | Có public export, SDK, plugin SPI, consumer nhóm khác hoặc hợp đồng phát hành không? Ai xác nhận? |
| **Mức độ chắc chắn** | Những phạm vi nào đã kiểm; phạm vi nào chưa biết hoặc không truy cập được? |
| **Điểm mở rộng** | Có biến thể đang chạy, test fake, cấu hình chọn provider hoặc rủi ro đổi vendor có thật không? |
| **Lựa chọn thiết kế** | Giữ, đổi tên, Remove Middle Man, Inline Class, giữ interface, chuyển thành hàm, hoặc compatibility shim? |
| **Thay đổi phụ thuộc** | Ai nhận trách nhiệm cũ? Có làm lộ SDK, dữ liệu private hoặc tạo coupling mới không? |
| **Test bảo vệ** | Unit, contract, integration, startup DI, lỗi I/O, telemetry, API consumer và regression cần chạy? |
| **Tiêu chí thành công** | Một thay đổi thực tế dễ hiểu/sửa hơn; hành vi và contract được giữ; không phát sinh Shotgun Surgery mới. |
| **Kế hoạch rollback/migration** | Có thể bật lại shim, hoàn nguyên binding hoặc phát hành tương thích nếu consumer bị ảnh hưởng không? |

## Ghi nhớ

- Một lớp ngắn, một method hoặc một implementation **không tự chứng minh nó ít giá trị**. Hãy tìm **trách nhiệm, bất biến, điểm mở rộng và hợp đồng** thực sự.
- **Bên gọi không chỉ là những dòng gọi trực tiếp**. DI, plugin, framework, reflection, cấu hình, mã sinh, public API và client ngoài repo có thể phụ thuộc vào lớp mà static search bỏ sót.
- **Bỏ một Middle Man** có thể hợp lý khi nó chỉ forward và không mang trách nhiệm; nhưng có thể giữ **interface/adapter** nếu đó là ranh giới thay thế hoặc cô lập I/O có giá trị.
- **Xóa class công khai là quyết định tương thích**, không chỉ refactor nội bộ. Có thể cần deprecation, versioning và migration thay vì xóa ngay.
- **Test hành vi và test hợp đồng bổ trợ nhau**. Unit test xanh chưa chứng minh runtime wiring, plugin, transaction hay API ngoài repo vẫn hoạt động.
- **Đánh giá bằng kịch bản thay đổi thật**, không chỉ số lớp, LOC hoặc độ dài chuỗi lời gọi. Nếu loại lớp làm lan chính sách hoặc vendor dependency đến nhiều caller, việc xóa có thể gây thêm code smell.

Trước khi loại bỏ một lớp, hãy buộc giả thuyết “lớp này không cần thiết” vượt qua hai câu hỏi: **“Có ranh giới hoặc điểm mở rộng nào sẽ mất?”** và **“Ai đang phụ thuộc vào lớp này, kể cả những bên không lộ trong mã nguồn?”**. Khi đã trả lời bằng bằng chứng và bảo vệ hành vi, việc đơn giản hóa mới thật sự giảm chi phí bảo trì thay vì chỉ làm sơ đồ lớp đẹp hơn.
