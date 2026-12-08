# Giữ phần mở rộng khi có ràng buộc và bằng chứng nhu cầu cụ thể

Một lớp chỉ có một cách triển khai nhưng lại được bao quanh bởi interface, registry, factory, plugin loader, nhiều cấu hình và các nhánh dự phòng cho “những gì có thể xảy ra sau này” là ứng viên của **Premature Generalization** (*tổng quát hóa sớm*). Thiết kế như vậy thường làm người đọc mất nhiều công để lần theo một luồng đơn giản. Tuy nhiên, sửa theo khẩu hiệu **“chưa dùng thì xóa hết”** cũng có thể nguy hiểm: một điểm mở rộng không có caller trong repository vẫn có thể là hợp đồng với plugin, thư viện đã phát hành hoặc đối tác bên ngoài.

Bài học thuộc chương **Tổng quát hóa sớm** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là phân biệt trừu tượng hóa chỉ phục vụ giả định tương lai với **phần mở rộng cần duy trì vì có ràng buộc hoặc nhu cầu đã được xác minh**, từ đó chọn refactoring dựa trên ngữ cảnh, test và chỉ số. Tư duy này liên hệ với các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**: không phải cứ thêm lớp hoặc xóa interface là thiết kế tốt hơn.

## 1. Tổng quát hóa sớm là dấu hiệu gì?

**Premature Generalization**, còn gọi trong nhiều ngữ cảnh là **Speculative Generality**, xuất hiện khi kiến trúc được làm linh hoạt và tổng quát hơn mức yêu cầu hiện tại có cơ sở. Người thiết kế thêm nhiều lớp gián tiếp, tham số tùy chọn, interface, callback, cơ chế đăng ký và khả năng thay thế mà không chỉ ra được ai cần dùng, thay đổi cụ thể nào sẽ xảy ra hoặc ràng buộc nào phải thỏa mãn.

Các biểu hiện thường gặp:

- Interface có đúng một implementation và chưa có caller nào cần thay thế, nhưng đi kèm nhiều factory, registry và adapter.
- Một phương thức nhận nhiều cờ **useLegacyMode**, **futureMode**, **enableStrategyB**, dù không có đặc tả cho những nhánh đó.
- Một lớp nền (*base class*) có nhiều protected hook, nhưng không có subclass được hỗ trợ hay hợp đồng mở rộng.
- Cơ chế plugin được xây dựng trước khi có plugin, định dạng plugin hoặc vòng đời triển khai được thống nhất.
- “Generic engine” thay thế ba phép tính đơn giản bằng một bộ thông dịch cấu hình khó kiểm tra.
- Cả một cây kế thừa được lập vì dự đoán nhiều loại sản phẩm, trong khi yêu cầu hiện chỉ có một biến thể.

Vấn đề không nhất thiết là số lượng lớp. **Chi phí nhận thức, coupling, hợp đồng khó hiểu và rủi ro thay đổi** mới là điều cần đo. Một interface nhỏ có đúng một implementation vẫn có thể hoàn toàn hợp lý nếu đó là hợp đồng tích hợp đã công bố, điểm kiểm thử có yêu cầu rõ hoặc ranh giới dependency được kiến trúc bảo vệ.

### YAGNI không có nghĩa là bỏ qua mọi khả năng mở rộng

**YAGNI — You Aren't Gonna Need It** khuyên tránh xây chức năng dựa trên nhu cầu chưa có bằng chứng. Cách áp dụng đúng là **trì hoãn quyết định không cần thiết**, không phải từ chối những ràng buộc đã được cam kết.

Ví dụ, nếu hệ thống đã công bố interface **ShippingPolicy** và một đối tác đang cung cấp implementation riêng, đó là nhu cầu **hiện hữu**, dù repository chính chỉ chứa một implementation mặc định. Xóa interface để “tuân thủ YAGNI” có thể phá hợp đồng hoặc khiến đối tác bị ép dùng chính sách mặc định.

## 2. Phân biệt mở rộng có cơ sở với dự phòng tưởng tượng

Trước khi quyết định giữ hoặc loại bỏ một extension point, hãy xác định **ai sử dụng, vì sao cần và điều gì sẽ hỏng nếu bỏ nó**.

| Tín hiệu | Giải thích | Xu hướng quyết định |
| --- | --- | --- |
| Có consumer/plugin thực tế đang dùng API mở rộng | Điểm mở rộng là hợp đồng hiện hành | **Giữ** hoặc có kế hoạch migration tương thích |
| Interface là một phần SDK công khai với cam kết hỗ trợ | Có phụ thuộc ngoài repository dù không thấy caller tĩnh | Không xóa chỉ vì IDE báo không dùng |
| Hai triển khai hợp lệ phải cùng tồn tại theo tenant, vùng hoặc môi trường | Nhu cầu thay thế được xác nhận | Giữ điểm biến thiên tối thiểu, test cả hai |
| Điều khoản tích hợp hoặc yêu cầu vận hành đòi hỏi thay thế implementation | Ràng buộc cụ thể có chủ sở hữu | Giữ phần cần thiết; ghi nguồn và phạm vi |
| Lộ trình đã được phê duyệt có tiêu chí chấp nhận, thời điểm và nguồn lực rõ | Nhu cầu sắp xảy ra có cơ sở, nhưng vẫn cần cân nhắc chi phí | Có thể dành một seam nhỏ; tránh triển khai cả framework sớm |
| “Biết đâu sẽ có thêm 10 nhà cung cấp” nhưng không có đặc tả | Dự đoán chung chung | Ưu tiên triển khai đơn giản, mở rộng khi có nhu cầu |
| Đã tạo factory + registry + reflection cho đúng một lựa chọn nội bộ | Khả năng thừa lớp gián tiếp | Xác minh trước khi đơn giản hóa |
| Test mock một interface, nhưng production chỉ có một implementation | Có thể là tiện ích kiểm thử, chưa đủ chứng minh ranh giới nghiệp vụ | Xét xem dependency có thể thay bằng fake đơn giản mà không cần framework |

**Một implementation không đủ chứng minh interface thừa**, cũng như **hai implementation không tự chứng minh abstraction đúng**. Có thể hai implementation chỉ khác nhau tạm thời, không cùng hợp đồng, hoặc có ranh giới nghiệp vụ nên tách thay vì ép cùng một interface.

### Ba cấp bằng chứng

1. **Đã được sử dụng:** consumer thực tế, hợp đồng đã phát hành, plugin đã triển khai, dữ liệu cấu hình hoặc runtime lookup đang trỏ tới extension point.
2. **Đã được cam kết:** yêu cầu cụ thể được phê duyệt, tích hợp đã ký, giới hạn kiến trúc hoặc vận hành mà thiết kế phải đáp ứng; cần kiểm tra chủ sở hữu và phạm vi.
3. **Mới là suy đoán:** mong muốn “dễ mở rộng”, lời dự đoán không có kịch bản hoặc một bài tập về design pattern.

Cấp thứ ba thường không đủ để xây cơ chế phức tạp. Cấp thứ hai không tự động biện minh cho mọi tầng tổng quát hóa; nên thực hiện **phần nhỏ nhất đủ đáp ứng ràng buộc**. Cấp thứ nhất thường buộc ta coi khả năng tương thích là điều phải bảo vệ khi refactor.

## 3. Mở rộng cái gì, ở đâu và với hợp đồng nào?

Một **extension point** là vị trí mà hệ thống cho phép cung cấp hoặc thay thế một phần hành vi mà không sửa trực tiếp phần lõi. Nó có thể là:

- **Interface hoặc dependency injection:** caller truyền implementation của chính sách, repository, cổng thanh toán.
- **Callback/hook:** thư viện gọi một hàm do consumer đăng ký ở một thời điểm có cam kết.
- **Plugin registry:** hệ thống nạp bộ xử lý theo định danh, metadata hoặc cấu hình.
- **Template method/subclass hook:** lớp con có thể ghi đè một phương thức trong quá trình thực thi.
- **Strategy/policy:** lựa chọn một quy tắc có nhiều biến thể hợp lệ.
- **Schema/adapter phiên bản:** hỗ trợ consumer hoặc dữ liệu cũ trong giai đoạn chuyển đổi.

Khi giữ điểm mở rộng, không chỉ giữ **tên interface** mà còn phải giữ hợp đồng mà consumer dựa vào:

| Khía cạnh | Câu hỏi kiểm tra |
| --- | --- |
| **Khả năng gọi** | Constructor, tên method, tham số, kiểu, visibility và export có giữ nguyên không? |
| **Thời điểm mở rộng được gọi** | Hook chạy trước/sau bước nào, một hay nhiều lần, đồng bộ hay bất đồng bộ? |
| **Đầu vào** | Có truyền đúng object, dữ liệu đã chuẩn hóa, các đơn vị và miền giá trị được cam kết không? |
| **Đầu ra** | Giá trị trả về được chuyển tiếp hay bị biến đổi; việc làm tròn/format có đổi không? |
| **Lỗi** | Exception/rejection của plugin được truyền, chuyển thành mã lỗi hay bị bỏ qua? |
| **Vòng đời** | Implementation dùng chung, theo request hay được tạo lại mỗi lần? |
| **Thứ tự/tác dụng phụ** | Thứ tự gọi hook, database, event và retry có được bảo toàn không? |
| **Tương thích runtime** | Plugin tìm tên bằng reflection/chuỗi, metadata, ABI hoặc serializer không? |

Ví dụ, giữ interface nhưng thay lời gọi **this.policy.quote(order)** bằng phép tính mặc định có nghĩa là **đã xóa điểm mở rộng về hành vi**, dù TypeScript có thể biên dịch.

## 4. Ví dụ TypeScript: bỏ registry không cần thiết, giữ policy có consumer thật

Giả sử một module tính phí vận chuyển công bố lớp **ShippingQuoteService**. Phía gọi có thể sử dụng chính sách mặc định, hoặc **truyền ShippingPolicy riêng** qua constructor. Một khách hàng đối tác đã tích hợp implementation có cùng hợp đồng; trong repository chính không có source của implementation đối tác.

Trong khi đó, nội bộ module có thêm **PolicyRegistry** dùng map theo chuỗi **"active"** mặc dù mỗi instance chỉ chứa đúng một policy và không có API public nào dùng để đăng ký thêm. Đội phát triển muốn giảm tổng quát hóa sớm mà **không phá seam đang được consumer sử dụng**.

### 4.1. Hợp đồng minh họa đã xác nhận

Để tập trung vào vấn đề kiến trúc, giả sử:

1. **ShippingOrder** có **subtotalVnd** là số nguyên an toàn không âm và **zone** thuộc **"CITY" | "REMOTE"**. Đây là tiền điều kiện của ví dụ; không tự thêm validation mới trong refactoring.
2. **new ShippingQuoteService()** sử dụng policy mặc định.
3. **new ShippingQuoteService(customPolicy)** sử dụng chính sách do caller cung cấp; đây là API public được consumer thực tế dùng.
4. **quote(order)** gọi **chính xác một lần** phương thức **quote** trên policy đã chọn, truyền **cùng object đầu vào**, và trả nguyên giá trị mà policy trả.
5. Nếu custom policy ném lỗi, lỗi được truyền cho caller; service không thay bằng fallback mặc định.
6. Policy mặc định trả **0** cho đơn CITY có tổng tiền **từ 500.000 VND trở lên**; ngoài ra phí là **30.000 VND** ở CITY và **55.000 VND** ở REMOTE.
7. Không có API public nào để đổi policy sau khi service được tạo, và registry nội bộ không được reflection hoặc hệ thống khác dùng.

**Các con số và chính sách là ví dụ giả định.** Điểm đáng giữ là hợp đồng với policy, không phải bảng giá cụ thể. Ở hệ thống thực tế, chứng cứ về plugin phải đến từ tài liệu SDK, integration test, đối tác và người sở hữu sản phẩm.

### 4.2. Trước: một registry nội bộ chỉ quản lý một policy

~~~ts
export type ShippingOrder = Readonly<{
  subtotalVnd: number;
  zone: "CITY" | "REMOTE";
}>;

export interface ShippingPolicy {
  quote(order: ShippingOrder): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}

// Nội bộ: chỉ có đúng khóa "active", không có API đăng ký ngoài.
class PolicyRegistry {
  private readonly policies = new Map<string, ShippingPolicy>();

  register(name: string, policy: ShippingPolicy): void {
    this.policies.set(name, policy);
  }

  resolve(name: string): ShippingPolicy {
    const policy = this.policies.get(name);
    if (!policy) throw new Error("UNKNOWN_SHIPPING_POLICY");
    return policy;
  }
}

export class ShippingQuoteService {
  private readonly registry = new PolicyRegistry();

  constructor(policy: ShippingPolicy = new StandardShippingPolicy()) {
    this.registry.register("active", policy);
  }

  quote(order: ShippingOrder): number {
    return this.registry.resolve("active").quote(order);
  }
}
~~~

**ShippingPolicy** là ranh giới public có người sử dụng. Trái lại, **PolicyRegistry** chỉ có một key cố định và không có consumer nào cần tìm nhiều policy theo tên. Nếu các giả định ở mục 4.1 đúng, lớp registry đang tạo thêm map, hai thao tác đăng ký/tra cứu và một loại lỗi không thể xuất hiện trên đường gọi hợp lệ mà không mang lại khả năng cần thiết.

### 4.3. Cách “dọn mã” sai: xóa luôn policy injection

~~~ts
// KHÔNG áp dụng nếu constructor nhận ShippingPolicy là hợp đồng public.
export class ShippingQuoteService {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}
~~~

Phiên bản này có ít thành phần hơn, nhưng đã **xóa constructor injection và bỏ qua policy của đối tác**. Consumer TypeScript đang gọi **new ShippingQuoteService(customPolicy)** sẽ gặp lỗi kiểu; caller JavaScript có thể truyền đối số thừa mà không báo lỗi rồi nhận giá mặc định sai. Việc loại bỏ interface có thể làm hỏng một package/plugin đã biên dịch hoặc các kiểu xuất công khai.

Đây **không** phải refactoring bảo toàn hành vi theo hợp đồng ở mục 4.1.

### 4.4. Sau: giữ đúng seam, bỏ tầng không mang giá trị

Mã sau là phiên bản hoàn chỉnh, giữ các kiểu công khai và policy mặc định như trước:

~~~ts
export type ShippingOrder = Readonly<{
  subtotalVnd: number;
  zone: "CITY" | "REMOTE";
}>;

export interface ShippingPolicy {
  quote(order: ShippingOrder): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}

export class ShippingQuoteService {
  constructor(
    private readonly policy: ShippingPolicy = new StandardShippingPolicy()
  ) {}

  quote(order: ShippingOrder): number {
    return this.policy.quote(order);
  }
}
~~~

Đã xóa **PolicyRegistry** và map theo tên vì hệ thống chưa có kịch bản sử dụng nhiều policy trên cùng instance. Nhưng vẫn giữ **ShippingPolicy**, constructor và thao tác ủy quyền.

| Trước | Sau | Có thay hợp đồng không? |
| --- | --- | --- |
| Constructor không tham số dùng policy mặc định | Vẫn có | Không, theo miền đầu vào đã nêu |
| Constructor nhận custom policy | Vẫn có | Không |
| Registry lưu một policy với khóa **active** | Field **policy** trực tiếp | Chỉ đổi cấu trúc private nếu registry không có consumer động |
| **quote** tra registry rồi gọi policy | **quote** gọi policy trực tiếp | Vẫn gọi một lần, giữ cùng object và lỗi |
| Phương thức **ShippingPolicy.quote** có thể được đối tác cài đặt | Vẫn giữ | Không |

Không nên suy từ ví dụ này rằng mọi registry đều thừa. Khi thực sự phải nạp nhiều implementation theo tên từ cấu hình, quản lý vòng đời plugin hoặc thay policy lúc chạy, registry có thể là cơ chế cần thiết — khi đó phải giữ và kiểm thử đúng hợp đồng nạp/chọn plugin.

### 4.5. Test bảo vệ yêu cầu thật, không chỉ implementation mặc định

Ví dụ dùng **Vitest** ở biên public, có thể chạy cùng bộ test cho phiên bản trước và sau khi refactor:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingQuoteService,
  type ShippingOrder,
  type ShippingPolicy,
} from "./shipping";

describe("ShippingQuoteService contract", () => {
  it("giữ mức phí mặc định tại và sát ngưỡng", () => {
    const service = new ShippingQuoteService();

    expect(service.quote({
      subtotalVnd: 499_999,
      zone: "CITY",
    })).toBe(30_000);
    expect(service.quote({
      subtotalVnd: 500_000,
      zone: "CITY",
    })).toBe(0);
    expect(service.quote({
      subtotalVnd: 500_001,
      zone: "CITY",
    })).toBe(0);
    expect(service.quote({
      subtotalVnd: 700_000,
      zone: "REMOTE",
    })).toBe(55_000);
  });

  it("tiếp tục sử dụng custom policy đúng một lần", () => {
    const seen: ShippingOrder[] = [];
    const partnerPolicy: ShippingPolicy = {
      quote(order) {
        seen.push(order);
        return order.zone === "REMOTE" ? 18_000 : 2_000;
      },
    };
    const input = Object.freeze({
      subtotalVnd: 700_000,
      zone: "REMOTE" as const,
    });
    const service = new ShippingQuoteService(partnerPolicy);

    expect(service.quote(input)).toBe(18_000);
    expect(seen).toHaveLength(1);
    expect(seen[0]).toBe(input);
  });

  it("không nuốt lỗi từ custom policy", () => {
    const failure = new Error("PARTNER_POLICY_UNAVAILABLE");
    const policy: ShippingPolicy = {
      quote() {
        throw failure;
      },
    };
    const service = new ShippingQuoteService(policy);

    expect(() => service.quote({
      subtotalVnd: 100_000,
      zone: "CITY",
    })).toThrow(failure);
  });
});
~~~

Test đầu bảo vệ hành vi mặc định. **Hai test sau mới chứng minh giá trị thực sự của điểm mở rộng**: custom policy phải được gọi, được truyền đúng tham chiếu một lần, và lỗi được truyền đi. Nếu chỉ test default, phiên bản “dọn mã” sai ở mục 4.3 có thể vẫn đạt kết quả đúng nhưng phá partner integration.

Đây là ví dụ minh họa; bài học không khẳng định đã chạy test trong một dự án. Với SDK có consumer ngoài repository, cần thêm **contract/integration test** cho package đã phát hành, plugin được nạp thực tế và các phiên bản đang được hỗ trợ.

## 5. Chẩn đoán phần mở rộng: phải giữ cái gì, có thể đơn giản hóa cái gì?

Hãy phân tích theo **từng tầng trách nhiệm**, không đánh giá cả hệ thống là “quá tổng quát” hoặc “thiếu mở rộng” chỉ bằng cảm giác.

~~~text
      Consumer / Plugin có thật
                |
                v
       Public ShippingPolicy
                |
                v
       ShippingQuoteService
                |
       +--------+--------+
       |                 |
  Default policy     Partner policy
       |
    (không cần registry theo tên
     nếu mỗi instance chỉ chọn một)
~~~

Với mỗi thành phần, hỏi:

1. **Ai gọi hoặc cấu hình nó?** Tìm consumer cả trong và ngoài repository, SDK, file cấu hình, dữ liệu lưu và plugin runtime.
2. **Nhu cầu mở rộng là gì?** Thay một thuật toán, chọn theo tenant, bổ sung provider, cấu hình runtime hay chỉ mock khi test?
3. **Cần điểm biến thiên ở cấp nào?** Constructor injection, một hàm callback hay plugin registry có lifecycle? Chọn mức nhỏ nhất đủ dùng.
4. **Có thể dự đoán hợp đồng chung không?** Các triển khai có thật sự cùng tiền điều kiện, hậu điều kiện và kỳ vọng lỗi hay không?
5. **Khi nào phải thay đổi cùng nhau?** Nếu việc thêm một provider mới luôn buộc sửa dispatcher ở nhiều module, có thể cần abstraction; nếu không có biến thể, có thể chưa cần.
6. **Loại bỏ thành phần ảnh hưởng thế nào?** Chỉ thay cấu trúc private hay buộc consumer đổi cách gọi, dữ liệu hoặc thời điểm callback?

**Thận trọng với điểm mở rộng dùng động:** một phương thức có thể không xuất hiện trong call graph vì được nạp qua tên chuỗi, annotation, reflection hoặc dependency injection. Thiếu tham chiếu tĩnh không phải bằng chứng chắc chắn nó dư thừa.

## 6. Khi bằng chứng là ràng buộc, cần ghi lại ràng buộc cụ thể

Một câu “để sau này dễ thay nhà cung cấp” chưa đủ. Một ghi chú có khả năng kiểm chứng nên nêu:

| Thành phần thông tin | Câu hỏi | Ví dụ giả định |
| --- | --- | --- |
| **Phạm vi** | API/module/phiên bản nào được áp dụng? | Shipping SDK v1 có constructor nhận policy |
| **Consumer** | Ai cần extension point? | Một partner tích hợp policy riêng |
| **Hành vi** | Hợp đồng nào phải giữ? | Gọi policy một lần, giữ nguyên đầu vào và kết quả |
| **Nguồn** | Ai và tài liệu nào xác nhận? | Contract test SDK, đặc tả tích hợp đã phê duyệt |
| **Điều kiện xem lại** | Khi nào có thể bỏ hoặc thu hẹp? | Khi không còn phiên bản SDK nào hỗ trợ custom policy và migration hoàn tất |
| **Rủi ro nếu bỏ** | Lỗi cụ thể nào sẽ xảy ra? | Phí đối tác bị tính theo mặc định dù consumer đã truyền policy |

Trong tài liệu thực tế, **không được bịa số hiệu hợp đồng, đường dẫn issue, version hoặc số lượng consumer**. Nếu chỉ có lời kể mà chưa đủ chứng cứ, ghi rõ chưa xác minh và liên hệ người sở hữu tích hợp.

### Giữ comment giải thích “vì sao”, không bắt đầu một hệ thống tài liệu dư thừa

~~~ts
/**
 * Giữ constructor nhận ShippingPolicy: SDK còn hỗ trợ
 * consumer cung cấp chính sách riêng.
 * Liên kết đặc tả và contract test thật ở dự án thực tế.
 * Chỉ thay đổi khi phạm vi hỗ trợ được cập nhật có chủ đích.
 */
export class ShippingQuoteService {
  // ...
}
~~~

Bình luận trên nêu **lý do tồn tại của seam**; nó không biện minh cho mọi factory, registry hoặc generic interface xung quanh. Khi phạm vi hỗ trợ thay đổi, hãy cập nhật tài liệu và test cùng lúc.

## 7. Nhu cầu cụ thể không nhất thiết đòi hỏi kiến trúc lớn

Một yêu cầu “có hai nhà cung cấp thanh toán” có thể cần phân biệt thuật toán ở đúng chỗ, nhưng không tự động cần hot-reload plugin, scripting engine, dashboard quản trị rule và mười tầng factory. Hãy chọn **mức linh hoạt nhỏ nhất đủ để đáp ứng thay đổi đã biết**.

| Nhu cầu đã xác minh | Phương án nhỏ có thể đủ | Khi nào cần cơ chế lớn hơn? |
| --- | --- | --- |
| Một hàm cần thay phép tính trong test hoặc giữa hai triển khai | Truyền callback hoặc strategy đơn giản | Khi cần khám phá/nạp implementation độc lập lúc chạy |
| Service dùng hai provider cố định, chọn theo cấu hình lúc khởi động | Constructor injection hoặc factory nhỏ | Khi provider được thêm/bỏ bởi plugin bên ngoài mà không phát hành lõi |
| Hỗ trợ hai phiên bản API với hình dạng dữ liệu khác | Adapter phiên bản, mapper rõ ràng | Khi có nhiều version, quy trình negotiated capabilities phức tạp |
| Consumer bên ngoài cần tùy biến một bước đã cam kết | Hook có chữ ký và vòng đời được tài liệu hóa | Khi plugin cần isolation, security, dependency và lifecycle management |
| Dự kiến sẽ có tính năng nhưng chưa có yêu cầu | Thiết kế rõ, tách trách nhiệm đủ để sửa sau | Khi có hợp đồng/sự kiện cụ thể và chi phí trì hoãn đã được đo |

Không có quy tắc “đợi đến implementation thứ ba mới tạo interface” đúng cho mọi trường hợp. Nếu ngay từ ngày đầu có một consumer được quyền thay implementation theo hợp đồng, interface có thể cần thiết dù module lõi chỉ có một implementation. Ngược lại, ba hàm có hình dạng giống nhau nhưng thể hiện ba chính sách độc lập không nên bị ép vào một base class.

### 7.1. OCP và YAGNI không đối lập tuyệt đối

Nguyên lý **Open/Closed Principle (OCP)** khuyến khích thành phần có thể được mở rộng mà không phải sửa phần lõi khi xuất hiện **loại thay đổi phù hợp**. Nó không yêu cầu dự đoán mọi biến thể tương lai.

Áp dụng phù hợp là: xác định **trục biến thiên có thật** (ví dụ policy của từng partner), đặt seam ngay tại trục đó và giữ phần còn lại đơn giản. YAGNI ngăn tạo cơ chế cho các trục biến thiên chưa có lý do; OCP định hướng cách thiết kế phần biến thiên đã được xác minh.

### 7.2. Không dùng “có test mock” làm lập luận duy nhất

Việc dễ mock dependency có thể là lợi ích, đặc biệt với I/O hoặc external boundary. Nhưng nếu một phép tính thuần chỉ cần test qua đầu vào/đầu ra, tạo interface, fake factory và registry chỉ để tăng số lượng mock thường làm thiết kế phức tạp hơn.

Nhu cầu test là một **phần của bằng chứng**; cần xem mức cô lập thực sự cần thiết, loại lỗi muốn phát hiện và chi phí của trừu tượng hóa. Không đặt mọi phương thức sau interface chỉ để test một triển khai duy nhất.

## 8. Nhận diện dấu hiệu “quá sớm” trong mã hiện hữu

Những câu hỏi chẩn đoán thực hành:

- Có bao nhiêu implementation **đang được dùng và được hỗ trợ**, kể cả bên ngoài repository?
- Những extension point nào chỉ có tên **future**, **generic**, **base**, **default**, **strategy** mà không có quyết định nghiệp vụ cụ thể?
- Caller có phải truyền hàng loạt object/cấu hình mà thực tế chỉ một lựa chọn hợp lệ?
- Có enum/cờ điều khiển cho nhánh chưa có yêu cầu, nhưng vẫn phải test và duy trì không?
- Một thay đổi nhỏ có cần đi qua nhiều lớp ủy quyền, registry và factory không?
- Cơ chế generic có làm lộ chi tiết framework vào domain, tăng coupling hoặc che giấu bất biến không?
- Nếu xóa một tầng, hợp đồng công khai hoặc vòng đời plugin có đổi không?
- Có bằng chứng một biến thể cụ thể sẽ xuất hiện trong phạm vi quyết định hiện tại, hay chỉ là giả định?

### Những phép đo có ích

| Chỉ số/quan sát | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số lớp trung gian trên một đường gọi | Chi phí hiểu luồng và debug | Một vài lớp adapter là cần thiết ở ranh giới hệ thống |
| Số implementation thực được sử dụng | Mức biến thiên đang hiện diện | Không thấy plugin ngoài repository không có nghĩa không tồn tại |
| Số config flag/branch chưa có consumer | Chi phí thử nghiệm và bảo trì | Có flag dành cho rollback hoặc tuân thủ hợp đồng |
| Thời gian thêm một biến thể đã được yêu cầu | Mức độ dễ mở rộng thật | Phải so với yêu cầu tương đương, không đo cảm tính |
| Số thay đổi lan truyền giữa module | Coupling và nguy cơ Shotgun Surgery | Một yêu cầu xuyên tầng hợp lệ vẫn sửa nhiều file |
| Lỗi hồi quy và test cần mock/thiết lập | Chi phí vận hành abstraction | Coverage cao không chứng minh tổng quát hóa hữu ích |
| Tần suất dùng hook, plugin, adapter | Nhu cầu runtime thực tế | Instrumentation phải có phạm vi và thời gian đủ đại diện |

Tối ưu theo “ít interface nhất” cũng dễ sai như tối ưu theo “nhiều pattern nhất”. Thước đo phù hợp là **chi phí bảo trì và rủi ro thay đổi trong phạm vi hợp đồng được hỗ trợ**.

## 9. Quy trình đơn giản hóa an toàn

### Bước 1 — Đặt giả thuyết có thể bác bỏ

Ví dụ:

> **PolicyRegistry** chỉ lưu một policy bất biến trong mỗi instance và không được gọi/tra cứu từ bên ngoài; thay bằng field trực tiếp sẽ giảm tầng gián tiếp mà giữ nguyên hợp đồng **ShippingPolicy**.

Giả thuyết đối lập: registry được framework nạp qua reflection, hoặc có đường cấu hình đổi policy lúc chạy. Nếu đúng, việc xóa registry sẽ phá tính năng đang hỗ trợ.

### Bước 2 — Xác minh consumer và trách nhiệm

Kiểm tra API/SDK public, adapter, tài liệu, constructor, cấu hình runtime, registry plugin, phản hồi của owner và dữ liệu triển khai. Trong ngữ cảnh hệ thống mở, không suy ra “không có caller” từ **Find References** ở một repository.

### Bước 3 — Ghi hợp đồng và baseline test

Đối với seam có giá trị, test **custom implementation thật hoặc fake đại diện**, kiểm tra số lần/thứ tự gọi, dữ liệu và lỗi. Test mặc định chỉ chứng minh behavior mặc định, không chứng minh hợp đồng mở rộng vẫn tồn tại.

### Bước 4 — Cắt lớp gián tiếp nhỏ nhất

Ưu tiên xóa **lớp private không mang chức năng**, cờ chưa dùng hoặc factory không tạo giá trị, trong khi giữ interface public và API cần hỗ trợ. Không đồng thời đổi chính sách nghiệp vụ, quy tắc tính, JSON schema hoặc cơ chế truyền lỗi.

### Bước 5 — Review hành vi trước/sau

So sánh constructor, phương thức public, runtime reflection/metadata, thứ tự gọi, vòng đời object, lỗi và side effect. Chạy test phù hợp ở cả cấp unit/contract/integration trong dự án thực; nếu có triển khai theo giai đoạn, kiểm tra cả phiên bản đang cùng tồn tại.

### Bước 6 — Ghi lý do giữ seam và điều kiện xem lại

Tài liệu nên nói **ai đang cần seam, hành vi nào được cam kết và khi nào được đánh giá lại**. Tránh comment “đừng xóa interface này vì tương lai”; đó vẫn là lập luận quá mơ hồ.

### Bước 7 — Đánh giá lợi ích thực tế

Việc đơn giản hóa có giúp người đọc lần theo logic nhanh hơn, giảm coupling, ít cấu hình/mocking không cần thiết hơn và làm thay đổi nhỏ ít rủi ro hơn không? Nếu bỏ registry nhưng tạo thêm nhiều wrapper khác tương đương, cải thiện có thể chưa có.

## 10. Rủi ro khi loại bỏ điểm mở rộng quá tay

**Phá API public:** chuyển constructor nhận strategy thành constructor không tham số có thể gây lỗi biên dịch đối với consumer, hoặc im lặng bỏ qua đối số trong JavaScript.

**Bỏ qua custom behavior:** consumer vẫn truyền plugin nhưng implementation lõi không gọi nó, làm sai phí, quyền truy cập hoặc quy tắc nghiệp vụ riêng.

**Thay vòng đời:** policy trước đây dùng theo instance; sau refactor tạo mới trong mỗi lời gọi khiến cache, trạng thái hoặc thống kê thay đổi.

**Thay đường đi lỗi:** fallback về policy mặc định khi plugin ném lỗi có thể che sự cố tích hợp và thay hợp đồng của consumer.

**Mất điểm nạp động:** một class, tên phương thức hoặc plugin ID có thể được tìm bằng cấu hình/reflective lookup, không có caller tĩnh.

**Bỏ hỗ trợ phiên bản cũ:** adapter hoặc hook legacy trông dư thừa nhưng còn phục vụ SDK cũ, dữ liệu lịch sử hoặc lộ trình migration.

**Giữ extension nhưng xóa bảo vệ bất biến:** một policy tùy biến phải được gọi đúng phạm vi; không nên cho plugin can thiệp trực tiếp vào transaction hoặc trạng thái bảo mật nếu hợp đồng chỉ cho phép tính phí.

**Lưu ý:** giữ extension point có người dùng không đồng nghĩa duy trì mọi hành vi tình cờ của implementation cũ mãi mãi. Hợp đồng phải được xác định rõ; thay đổi có chủ đích cần kế hoạch tương thích, thông báo và test.

## 11. Liên hệ với các code smell khác

| Code smell | Tổng quát hóa sớm có thể góp phần gây vấn đề thế nào? | Cách điều tra |
| --- | --- | --- |
| **Long Method** | Một “generic dispatcher” chứa nhiều cờ và nhánh cho biến thể chưa có thật | Kiểm tra các nhánh có consumer, quy tắc và test riêng không; cân nhắc tách đúng trách nhiệm |
| **Large Class** | “UniversalManager” quản lý mọi provider, mode, registry và cấu hình | Nhóm theo lý do thay đổi và bất biến, chỉ giữ interface có hợp đồng |
| **Duplicate Code** | Hai biến thể rất giống nhau khiến người viết tạo base class quá sớm | Xác minh cùng nguồn chính sách hay chỉ tình cờ giống; đôi khi duplication nhỏ an toàn hơn coupling |
| **Feature Envy** | Generic service truy cập sâu dữ liệu của nhiều domain object để hỗ trợ mọi tình huống | Xem lại nơi sở hữu dữ liệu/quy tắc; cân nhắc Move Method khi phù hợp |
| **Shotgun Surgery** | Thêm một provider phải sửa enum, factory, registry, switch và nhiều adapter | Đo nơi cần sửa; nếu nhu cầu thêm provider có thật, chọn seam giảm lan truyền, không dựng framework trước |

Vấn đề không phải “pattern nào xấu”. **Strategy, Factory, Template Method và Plugin** đều hữu ích khi phục vụ một ranh giới cần thiết. Chúng trở thành mùi thiết kế khi thêm chi phí mà không bảo vệ ngữ nghĩa, hợp đồng hoặc thay đổi đã có bằng chứng.

## 12. Tình huống tự luyện

### Tình huống A — Interface một implementation, nhưng có SDK ngoài

Thư viện công bố **TaxRule** để đối tác tính thuế theo vùng. Source lõi chỉ có **DefaultTaxRule**; đội bảo trì muốn xóa interface vì IDE báo không có implementation khác.

**Câu hỏi:** Có đủ bằng chứng để xóa không? Bạn cần kiểm tra gì?

**Gợi ý:** Không. Phải kiểm tra SDK public, consumer ngoài repository, hợp đồng version và việc nạp rule runtime. Nếu đối tác đang cài đặt interface, đây là nhu cầu hiện hữu. Test phải xác nhận custom implementation vẫn được dùng, không chỉ test DefaultTaxRule.

### Tình huống B — Registry mười tầng cho một lựa chọn

Một ứng dụng nội bộ duy nhất có **PaymentAdapterFactoryRegistry**, **AdapterResolver**, **AdapterContext** và **AdapterProvider**, nhưng luôn dùng một provider được hard-code. Không có cấu hình bên ngoài hay consumer public; nhóm đề xuất rút gọn còn constructor nhận một dependency.

**Câu hỏi:** Khi nào đây là refactoring hợp lý? Có cần giữ toàn bộ cây interface không?

**Gợi ý:** Nếu chứng minh không có nạp động, không có public API phụ thuộc và behavior vẫn giữ, có thể rút bỏ các tầng gián tiếp. Một constructor nhận dependency thực có thể đã đủ. Vẫn cần test đường lỗi, khởi tạo và thời điểm gọi; không thay đổi giao dịch hoặc quy tắc thanh toán trong cùng bước.

### Tình huống C — Nhu cầu tương lai có hợp đồng

Đội sản phẩm đã phê duyệt tích hợp nhà vận chuyển thứ hai vào quý tới, có bản đặc tả giao diện và người chịu trách nhiệm. Mã hiện chỉ có một provider; một lập trình viên muốn lập tức xây plugin engine tự nạp JAR, cấu hình theo tenant và hot-reload.

**Câu hỏi:** Bằng chứng nhu cầu đã đủ để xây toàn bộ plugin engine chưa?

**Gợi ý:** Có nhu cầu thật cho provider thứ hai, nhưng **mức linh hoạt cần thiết** vẫn phải được xác nhận. Có thể bắt đầu với adapter và interface phù hợp cho hai provider, dùng cấu hình chọn một provider lúc khởi động. Hot-reload, sandbox, registry động chỉ hợp lý nếu đặc tả yêu cầu và chi phí đủ biện minh.

### Tình huống D — Test mặc định đều xanh sau “dọn mã”

Sau khi xóa constructor injection, mọi test đơn vị của policy mặc định vẫn xanh. Tuy nhiên partner dùng **new ShippingQuoteService(customPolicy)** nhận phí sai.

**Câu hỏi:** Test đang thiếu bảo đảm nào?

**Gợi ý:** Thiếu contract test cho điểm mở rộng. Cần test đưa custom policy vào constructor, xác minh nó được gọi đúng một lần với cùng đầu vào, giá trị và lỗi được chuyển tiếp; test integration với consumer đang hỗ trợ.

### Tình huống E — Giữ hook nhưng bỏ callback

Một framework nội bộ gọi **beforeCommit()** để plugin ghi audit. Khi refactor, tên interface và method vẫn tồn tại nhưng luồng mới không gọi hook này nữa.

**Câu hỏi:** Vì sao giữ chữ ký vẫn không bảo toàn hợp đồng?

**Gợi ý:** Hợp đồng gồm thời điểm, thứ tự, số lần thực thi và tác dụng phụ, không chỉ chữ ký. Phải test đường đi commit thực, kiểm tra plugin audit và xử lý lỗi. Nếu muốn bỏ hook, đó là thay đổi API/behavior có chủ đích cần migration.

## 13. Checklist trước khi giữ hoặc xóa một phần mở rộng

1. **Nhu cầu:** Extension point này phục vụ consumer nào hoặc ràng buộc được xác minh nào?
2. **Nguồn:** Có API contract, SDK, issue đã phê duyệt, dữ liệu plugin hoặc owner xác nhận không?
3. **Phạm vi:** Một hay nhiều implementation thực; có bên ngoài repository, cấu hình động hoặc phiên bản cũ không?
4. **Điểm biến thiên:** Chính xác hành vi nào cần được thay, và thay tại thời điểm build, khởi động hay runtime?
5. **Chi phí:** Có factory, registry, generic flag, callback hoặc lớp trung gian nào không bảo vệ nhu cầu đã biết?
6. **Hợp đồng:** Caller có phụ thuộc constructor, tên method, thứ tự gọi, object identity, lỗi hoặc vòng đời không?
7. **Test:** Có test custom implementation và integration/plugin runtime hay chỉ test trường hợp mặc định?
8. **Phương án tối thiểu:** Callback, constructor injection hoặc adapter nhỏ có đáp ứng được ràng buộc mà không cần engine lớn không?
9. **Tương thích:** Nếu xóa interface, adapter hoặc hook, có kế hoạch deprecation/versioning và bằng chứng không còn consumer bắt buộc không?
10. **Hiệu quả:** Sau thay đổi, trách nhiệm rõ hơn và ít rủi ro bảo trì hơn, hay chỉ giảm số dòng/interface?

## Ghi nhớ

- **Premature Generalization là dấu hiệu của sự phức tạp dựa trên nhu cầu suy đoán**, không đồng nghĩa mọi interface có một implementation đều thừa.
- **Giữ phần mở rộng khi có consumer, hợp đồng hoặc ràng buộc cụ thể**, kể cả khi công cụ tìm kiếm trong repository không thấy nơi sử dụng.
- **Loại bỏ tầng gián tiếp không mang giá trị mà vẫn bảo vệ seam cần thiết** là lựa chọn tốt hơn việc giữ nguyên cả framework hoặc xóa sạch khả năng mở rộng.
- **YAGNI và khả năng mở rộng có thể bổ trợ nhau:** trì hoãn những trục biến thiên chưa có bằng chứng; thiết kế tối thiểu cho những trục đã xác nhận.
- **Dùng test ở biên public, contract/integration test, lịch sử thay đổi và chỉ số bảo trì** để quyết định. Một refactoring an toàn phải giữ hành vi mà consumer có quyền dựa vào, không chỉ làm code ngắn hơn.
