# Thảo luận phương án đơn giản hơn cùng các đánh đổi cụ thể

Trong một buổi review, nhóm phát hiện logic miễn phí vận chuyển đang được viết ở hai nơi: checkout và màn hình xem trước đơn hàng. Một đề xuất là xây dựng Strategy Pattern với nhiều class, factory và registry để "dễ mở rộng". Một đề xuất khác là đưa quy tắc vào một rules engine. Một người muốn giữ nguyên vì hai đoạn code hiện tại chỉ có vài dòng.

Không phương án nào nên được chọn chỉ vì tên pattern nghe đúng hoặc vì số dòng ít hơn. Câu hỏi cần trả lời là: **vấn đề thực tế nào đang gây chi phí, phương án nào giải quyết nó với ít khái niệm và rủi ro phù hợp nhất, và ta phải chấp nhận đánh đổi gì?**

Bài học thuộc chương **Rà soát và duy trì** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc. Khi review code smell, mục tiêu không phải tạo kiến trúc phức tạp hơn, mà là tìm cách làm thay đổi tương lai dễ hiểu, an toàn và ít tốn công hơn.

Trọng tâm của bài:

> **Một phương án đơn giản hơn là phương án có ít khái niệm và chi phí vận hành hơn mà vẫn đáp ứng các yêu cầu đã xác nhận. Hãy so sánh phương án với vấn đề thực tế, nêu rõ điều được lợi, điều phải đánh đổi và bằng chứng dùng để chọn.**

Ta sẽ làm rõ vấn đề trước khi đề xuất giải pháp, so sánh giữ nguyên với refactor cục bộ, trích xuất policy, Strategy và rules engine, dùng một ví dụ TypeScript xuyên suốt, rồi ghi quyết định và cách kiểm chứng để người duy trì sau này hiểu vì sao nhóm đã chọn.

## 1. "Đơn giản hơn" nghĩa là gì?

Đơn giản không đồng nghĩa với ít dòng code, ít class hoặc ít file. Một thiết kế đơn giản giúp người đọc trả lời nhanh:

- Hệ thống đang làm gì?
- Quy tắc nào quyết định kết quả?
- Dữ liệu và hành vi thuộc về ai?
- Khi yêu cầu đổi, ta cần sửa ở đâu?
- Làm thế nào kiểm tra thay đổi không gây lỗi?
- Nếu có lỗi production, ta quan sát và khôi phục ra sao?

Một implementation ngắn nhưng chứa điều kiện lồng nhau, global state và side effect ẩn có thể khó bảo trì hơn một vài function được đặt tên rõ. Ngược lại, một hệ thống nhiều interface, factory và plugin có thể khiến một quy tắc đơn giản trở nên khó lần theo.

### 1.1. Bốn khía cạnh của sự đơn giản

| Khía cạnh | Câu hỏi | Dấu hiệu tốt |
| --- | --- | --- |
| **Khái niệm** | Người đọc phải hiểu bao nhiêu abstraction mới theo được flow? | Tên và boundary thể hiện đúng nghiệp vụ |
| **Cấu trúc** | Có bao nhiêu nơi phải sửa để thay một quy tắc? | Owner rõ, thay đổi tập trung |
| **Vận hành** | Cần thêm service, config, deployment, monitoring nào? | Chi phí vận hành tương xứng giá trị |
| **Kiểm chứng** | Có thể test hành vi độc lập không? | Input/output và side effect có contract rõ |

### 1.2. Phân biệt đơn giản trước mắt và đơn giản trong vòng đời

Giữ hai đoạn logic trùng nhau có thể nhanh nhất hôm nay. Nhưng nếu quy tắc thay đổi thường xuyên, nhóm phải nhớ cập nhật cả hai và test đồng bộ. Trích xuất một function chung thêm một file và một dependency, nhưng có thể giảm chi phí thay đổi về sau.

Ngược lại, tạo một framework cấu hình tổng quát để xử lý hai điều kiện ổn định có thể tăng:

- Khái niệm phải học;
- Cấu hình phải kiểm tra;
- Đường đi runtime;
- Lỗi có thể xảy ra;
- Chi phí debug và onboarding.

Đánh giá đơn giản theo **tổng chi phí vòng đời**, không chỉ số dòng của diff.

### 1.3. Không có một phương án luôn đơn giản nhất

Một pure function có thể là lựa chọn tốt cho quy tắc nhỏ, ổn định và chạy trong một process. Một strategy plugin có thể phù hợp nếu mỗi khách hàng cài policy độc lập. Một service riêng có thể cần thiết khi có ownership, scaling hoặc isolation khác biệt.

Điểm quan trọng là **bằng chứng về nhu cầu**. Đừng xây abstraction cho một yêu cầu tương lai chưa có tín hiệu; cũng đừng giữ giải pháp cục bộ khi chi phí phối hợp đã xuất hiện rõ.

## 2. Bắt đầu bằng vấn đề, không bắt đầu bằng pattern

Trước khi thảo luận phương án, viết một mô tả ngắn gồm bốn phần:

1. **Behavior hiện tại:** hệ thống đang làm gì?
2. **Pain cụ thể:** thay đổi, lỗi hoặc kiểm thử đang tốn chi phí ở đâu?
3. **Constraint:** điều gì phải giữ nguyên hoặc phải đáp ứng?
4. **Bằng chứng:** ví dụ caller, test, lịch sử thay đổi, incident hoặc metric nào xác nhận pain?

Ví dụ:

| Thành phần | Mô tả |
| --- | --- |
| Behavior hiện tại | Checkout và preview đều tính điều kiện miễn phí vận chuyển |
| Pain | Hai bản copy từng lệch ngưỡng tối thiểu sau một lần thay đổi |
| Constraint | Kết quả phải giống nhau ở hai flow; không gọi network trong phép tính |
| Bằng chứng | Cùng policy bị sửa trong hai file; một regression test phát hiện kết quả khác nhau |

Mô tả này cụ thể hơn câu "code đang duplicate, hãy áp dụng Strategy Pattern".

### 2.1. Phân biệt symptom và nguyên nhân

| Symptom | Nguyên nhân có thể | Cần kiểm chứng |
| --- | --- | --- |
| Hai đoạn code giống nhau | Cùng một policy bị copy | Chúng có cùng owner và thay đổi cùng nhau không? |
| Class nhiều method | Nhiều nhóm trách nhiệm | Các method có dùng chung state và cùng lý do thay đổi không? |
| Constructor dài | Nhiều dependency | Đây là orchestrator hợp lý hay class gom nhiều workflow? |
| Method nhiều tham số | Nhiều khái niệm đầu vào | Các tham số có tạo thành một input concept không? |
| Test nhiều mock | Coupling quá sâu | Test đang xác minh behavior hay chi tiết implementation? |
| Một thay đổi sửa nhiều module | Shotgun Surgery hoặc contract rộng | Các module có cùng một policy/owner không? |

Một symptom có thể có nhiều nguyên nhân. Refactor đúng phải nhắm vào nguyên nhân đã xác nhận.

### 2.2. Ghi cả điều không phải mục tiêu

Một đề xuất tốt nói rõ phạm vi:

- Mục tiêu: checkout và preview dùng chung cùng một quy tắc;
- Không phải mục tiêu: xây hệ thống cấu hình policy cho khách hàng;
- Mục tiêu: test được ngưỡng miễn phí vận chuyển mà không cần database;
- Không phải mục tiêu: thay đổi pricing, tax hoặc payment workflow.

Giới hạn phạm vi giúp review không trôi sang một kiến trúc lớn hơn nhu cầu.

## 3. Bốn mức giải pháp thường cần so sánh

Khi thấy một code smell, hãy cân nhắc tối thiểu các mức sau. Không phải lúc nào cũng cần triển khai tất cả; mục đích là làm rõ vì sao chọn mức thay đổi đó.

| Mức | Cách làm | Khi có thể phù hợp | Chi phí/đánh đổi |
| --- | --- | --- | --- |
| **A. Giữ nguyên có chủ đích** | Không thay code; ghi nhận lý do và theo dõi | Pain chưa được chứng minh hoặc rủi ro refactor lớn hơn lợi ích | Vấn đề hiện tại có thể tiếp tục tích lũy |
| **B. Refactor cục bộ** | Đổi tên, Extract Function, làm rõ điều kiện, thêm test | Logic nhỏ, boundary đã rõ | Có thể chưa giải quyết được nhiều caller copy |
| **C. Trích xuất policy/contract chung** | Đưa quy tắc vào function/module có API rõ | Nhiều caller thực sự cần cùng semantics | Tạo dependency chung và cần quản lý owner |
| **D. Tạo abstraction/kiến trúc mới** | Strategy, plugin, service riêng, rules engine | Có nhu cầu biến thể độc lập, runtime extension hoặc ownership riêng | Nhiều abstraction, deployment/config/test/vận hành hơn |

### 3.1. "Giữ nguyên" cũng là một quyết định

Không phải mọi code smell đều cần sửa ngay. Có thể giữ nguyên khi:

- Code ít thay đổi và ít rủi ro;
- Hai đoạn trông giống nhau nhưng đại diện hai policy khác nhau;
- Chưa có test để bảo vệ behavior;
- Refactor lớn làm tăng rủi ro release;
- Một thay đổi sắp tới sẽ thay thế hoàn toàn component;
- Lợi ích dự kiến thấp hơn chi phí chuyển đổi.

Nếu giữ nguyên, ghi lại lý do và điều kiện xem xét lại. "Không làm vì chưa có thời gian" không phải một quyết định kỹ thuật đủ rõ nếu rủi ro đã biết.

### 3.2. Refactor cục bộ thường là bước đầu có giá trị

Các thay đổi như:

- Đặt tên cho điều kiện nghiệp vụ;
- Tách function thuần;
- Thay boolean flag bằng option có tên;
- Truyền clock/config qua input;
- Thêm characterization test;
- Xóa nhánh unreachable đã xác minh;

có thể làm code dễ đọc hơn mà chưa cần tạo thêm tầng kiến trúc.

### 3.3. Abstraction phải có một lý do tồn tại

Một interface có ích khi nó:

- Tạo boundary cần thiết giữa caller và implementation;
- Cho phép thay thế implementation thực sự;
- Che giấu chi tiết hạ tầng;
- Định nghĩa contract ổn định;
- Tập trung một policy có owner.

Một interface chỉ forward một lời gọi và không có nhu cầu thay thế có thể tạo indirection mà không giảm coupling.

## 4. Ví dụ xuyên suốt: quy tắc miễn phí vận chuyển bị lặp

Giả sử sản phẩm có chính sách:

- Đơn hàng từ 300.000 VND được miễn phí vận chuyển;
- Chính sách chỉ áp dụng cho khu vực local;
- Đơn hàng remote vẫn có phí;
- Checkout và preview phải hiển thị cùng một kết quả;
- Chính sách hiện tại dùng chung cho mọi khách hàng và không cần chỉnh từ bên ngoài.

Hai nơi đang có bản sao:

~~~ts
// checkout-shipping.ts
export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  if (zone === "local" && subtotalVnd >= 300_000) {
    return 0;
  }
  return zone === "local" ? 15_000 : 45_000;
}
~~~

~~~ts
// preview-shipping.ts
export function previewShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  if (zone === "local" && subtotalVnd > 300_000) {
    return 0;
  }
  return zone === "local" ? 15_000 : 45_000;
}
~~~

Hai function gần như giống nhau nhưng khác điều kiện biên: checkout dùng `>=`, preview dùng `>`. Một đơn đúng 300.000 VND có thể hiển thị phí trong preview nhưng checkout lại miễn phí.

Đây là bằng chứng cụ thể của **Duplicate Code gây drift**, không chỉ là hai đoạn code có hình thức tương tự. Cả hai cùng đại diện một policy và phải trả cùng kết quả.

### 4.1. Xác định invariant trước khi chọn giải pháp

Invariant cần bảo vệ:

- Với cùng subtotal và zone, preview và checkout trả cùng shipping fee;
- Local từ 300.000 VND trở lên được miễn phí;
- Local dưới ngưỡng trả 15.000 VND;
- Remote trả 45.000 VND theo policy hiện tại;
- Hàm tính không đọc database, không gọi API và không sửa input.

Định nghĩa invariant trước giúp so sánh phương án trên cùng tiêu chí.

## 5. So sánh phương án cho ví dụ vận chuyển

### Phương án A — Giữ hai bản copy và thêm test

Có thể giữ hai function, viết test cho cùng bộ case ở hai nơi.

**Lợi ích:**

- Diff nhỏ;
- Không thay đổi dependency graph;
- Mỗi flow có thể tiến hóa độc lập nếu policy thực sự tách biệt.

**Đánh đổi:**

- Hai nơi vẫn phải được cập nhật cùng lúc;
- Test có thể phát hiện drift sau khi code đã được sửa;
- Người review phải nhớ kiểm tra cả hai implementation;
- Vấn đề cùng owner vẫn còn.

Phương án này chỉ hợp lý nếu hai policy sắp tách biệt hoặc chi phí đồng bộ hiện tại rất thấp và có lý do giữ riêng. Trong ví dụ, hai caller được yêu cầu cùng semantics, nên giữ copy không giải quyết nguyên nhân.

### Phương án B — Trích xuất một function thuần dùng chung

Đưa policy vào một module nhỏ, để checkout và preview gọi cùng function.

**Lợi ích:**

- Một nguồn quyết định cho cùng policy;
- Test ngưỡng biên ở một nơi;
- Không thêm runtime service hoặc dependency hạ tầng;
- Dễ đọc call site;
- Có thể thay đổi policy mà không sửa hai bản copy.

**Đánh đổi:**

- Hai caller phụ thuộc vào module chung;
- Module cần owner và contract rõ;
- Nếu hai flow về sau có policy khác nhau, phải tách lại một cách có chủ đích;
- Cần quản lý version/compatibility nếu function được xuất qua package công khai.

Với constraint hiện tại, đây là phương án đơn giản và phù hợp nhất.

### Phương án C — Strategy Pattern

Tạo interface `ShippingPolicy` và các class `LocalShippingPolicy`, `RemoteShippingPolicy`, factory chọn strategy.

**Lợi ích:**

- Mỗi policy có thể có implementation riêng;
- Có thể thêm biến thể mà không làm một function switch phình ra;
- Hợp khi policy có behavior và dependency riêng.

**Đánh đổi:**

- Thêm interface, class, factory và wiring;
- Cần test selection cũng như từng strategy;
- Người đọc phải lần theo factory để biết policy thực tế;
- Với hai quy tắc cố định, cấu trúc có thể nhiều hơn logic.

Strategy phù hợp hơn nếu nhiều vùng/đối tác có thuật toán khác nhau, policy được chọn động, hoặc mỗi policy có collaborator và lifecycle riêng. Chỉ có một ngưỡng local/remote không phải bằng chứng đủ để tạo hierarchy.

### Phương án D — Rules engine hoặc service cấu hình từ xa

Lưu policy trong cấu hình/rules engine để người vận hành thay đổi mà không phát hành code.

**Lợi ích:**

- Có thể thay ngưỡng theo chiến dịch hoặc tenant;
- Có thể quản lý rule qua công cụ nghiệp vụ;
- Có thể hỗ trợ nhiều rule có thứ tự và ưu tiên;
- Có thể tách quyền quản lý policy khỏi quyền deploy code.

**Đánh đổi:**

- Cần schema, validation và version cho rule;
- Có thêm failure mode: config thiếu, sai hoặc stale;
- Cần cache, fallback, audit và observability;
- Test phải kiểm tra rule parsing/evaluation;
- Có thể cần UI, quyền chỉnh sửa và quy trình phê duyệt;
- Hành vi không còn hiển thị trực tiếp trong source code.

Chọn rules engine khi nhu cầu quản trị runtime là thật và có owner. Nếu rule ổn định, ít biến thể, service này có thể đắt hơn vấn đề cần giải quyết.

### 5.1. Bảng so sánh tổng hợp

| Tiêu chí | A. Giữ copy | B. Pure function chung | C. Strategy | D. Rules engine |
| --- | --- | --- | --- | --- |
| Khái niệm mới | Ít | Rất ít | Nhiều hơn | Nhiều |
| Tránh drift | Thấp | Cao | Cao nếu dùng chung strategy | Cao nếu cùng rule source |
| Thêm biến thể phức tạp | Phải sửa nhiều copy | Function có thể lớn dần | Tốt khi mỗi policy độc lập | Tốt cho rule/config phức tạp |
| Runtime dependency | Không thêm | Không thêm | Factory/wiring | Config/rules runtime |
| Test | Test cả hai copy | Test policy + caller | Test strategy + selection | Test parser, rule và fallback |
| Vận hành | Thấp | Thấp | Trung bình | Cao |
| Thay rule không deploy | Không | Không | Tùy implementation | Có thể |
| Phù hợp với nhu cầu hiện tại | Thấp | **Cao** | Chưa có bằng chứng cần | Chưa có bằng chứng cần |

### 5.2. Vì sao chọn B?

Quyết định dựa trên constraint đã xác nhận:

- Cả hai caller phải dùng một semantics;
- Chỉ có một policy nhỏ;
- Không có yêu cầu chỉnh rule runtime;
- Không có nhiều implementation độc lập;
- Không cần I/O trong phép tính;
- Test có thể kiểm tra ngưỡng trực tiếp.

Function thuần giải quyết drift bằng một nguồn quyết định và có chi phí cấu trúc thấp. Nếu sau này xuất hiện nhiều policy có owner riêng hoặc cần cấu hình runtime, nhóm có thể đánh giá Strategy/rules engine khi có bằng chứng mới.

## 6. Triển khai phương án đơn giản đã chọn

### 6.1. Trích xuất policy

~~~ts
// shipping-policy.ts
export type ShippingZone = "local" | "remote";

export type ShippingQuoteInput = Readonly<{
  subtotalVnd: number;
  zone: ShippingZone;
}>;

export type ShippingQuote = Readonly<{
  feeVnd: number;
  freeShippingApplied: boolean;
}>;

const FREE_SHIPPING_THRESHOLD_VND = 300_000;
const LOCAL_FEE_VND = 15_000;
const REMOTE_FEE_VND = 45_000;

export function quoteShipping(
  input: ShippingQuoteInput
): ShippingQuote {
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0
  ) {
    throw new Error("Invalid subtotalVnd");
  }

  if (input.zone === "local") {
    const freeShippingApplied =
      input.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

    return {
      feeVnd: freeShippingApplied ? 0 : LOCAL_FEE_VND,
      freeShippingApplied,
    };
  }

  return {
    feeVnd: REMOTE_FEE_VND,
    freeShippingApplied: false,
  };
}
~~~

Function có input/output rõ, không biết caller nào gọi và không thực hiện I/O. Tên constant cho biết ngưỡng và phí là policy data; nếu chỉ có một policy ổn định, không cần tạo class cho từng constant.

### 6.2. Hai caller dùng chung

~~~ts
// checkout-shipping.ts
import { quoteShipping } from "./shipping-policy";

export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  return quoteShipping({ subtotalVnd, zone }).feeVnd;
}
~~~

~~~ts
// preview-shipping.ts
import { quoteShipping } from "./shipping-policy";

export function previewShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  return quoteShipping({ subtotalVnd, zone }).feeVnd;
}
~~~

Hai wrapper có thể được giữ nếu mỗi module cần API riêng hoặc có thêm behavior ở boundary. Nếu chúng chỉ forward một lời gọi và không mang semantics riêng, caller có thể gọi trực tiếp `quoteShipping` để bỏ Middle Man.

### 6.3. Test policy ở các ngưỡng biên

Các đoạn **Vitest** dưới đây là ví dụ hướng dẫn, chưa được thực thi trong repository này. Khi áp dụng, cần đặt module vào đúng project và dùng cấu hình test thực tế.

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

describe("quoteShipping", () => {
  it("tính phí local dưới ngưỡng", () => {
    expect(quoteShipping({
      subtotalVnd: 299_999,
      zone: "local",
    })).toEqual({
      feeVnd: 15_000,
      freeShippingApplied: false,
    });
  });

  it("miễn phí local đúng tại ngưỡng", () => {
    expect(quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
    })).toEqual({
      feeVnd: 0,
      freeShippingApplied: true,
    });
  });

  it("miễn phí local trên ngưỡng", () => {
    expect(quoteShipping({
      subtotalVnd: 300_001,
      zone: "local",
    }).feeVnd).toBe(0);
  });

  it("không áp dụng miễn phí cho remote", () => {
    expect(quoteShipping({
      subtotalVnd: 900_000,
      zone: "remote",
    })).toEqual({
      feeVnd: 45_000,
      freeShippingApplied: false,
    });
  });

  it("từ chối subtotal âm", () => {
    expect(() => quoteShipping({
      subtotalVnd: -1,
      zone: "local",
    })).toThrow("Invalid subtotalVnd");
  });
});
~~~

Test tập trung vào behavior và biên. Không cần mock database, payment hay email vì policy không có các dependency đó.

### 6.4. Test hai caller không lệch nhau

~~~ts
import { expect, it } from "vitest";
import { checkoutShippingFee } from "./checkout-shipping";
import { previewShippingFee } from "./preview-shipping";

it("preview và checkout trả cùng phí cho cùng input", () => {
  for (const zone of ["local", "remote"] as const) {
    for (const subtotalVnd of [0, 299_999, 300_000, 300_001]) {
      expect(previewShippingFee(subtotalVnd, zone))
        .toBe(checkoutShippingFee(subtotalVnd, zone));
    }
  }
});
~~~

Test này kiểm tra invariant giữa hai consumer. Nếu hai wrapper sau này có behavior riêng, hãy giữ test contract phù hợp thay vì buộc mọi implementation giống nhau ở mọi khía cạnh.

## 7. Đánh đổi cần thảo luận cụ thể

Một review hữu ích không chỉ nói "phương án B đơn giản hơn". Nó cần nêu được **được gì, mất gì, rủi ro nào và ai chịu trách nhiệm**.

### 7.1. Chi phí phát triển ban đầu

So sánh:

- Số file cần sửa;
- Số caller phải chuyển;
- Có cần migration dữ liệu không;
- Có cần thay contract public không;
- Có cần thêm dependency/config không;
- Test hiện tại có đủ bảo vệ không.

Một refactor cục bộ có thể rẻ hơn trong ngắn hạn. Một abstraction chung có thể giảm công sức nếu policy đã được xác nhận dùng chung ở nhiều caller.

### 7.2. Chi phí thay đổi trong tương lai

Hỏi:

- Khi ngưỡng thay đổi, có bao nhiêu nơi cần sửa?
- Có thể thay một policy mà không ảnh hưởng caller khác không?
- Một consumer mới có cần biết implementation nội bộ không?
- Có cần phối hợp nhiều team/repository không?
- Thay đổi có thể được test độc lập không?

Đừng dự báo tương lai bằng số lượng feature tưởng tượng. Dựa trên roadmap, change history và nhu cầu đã xuất hiện.

### 7.3. Chi phí vận hành

Một service/rules engine riêng có thể thêm:

- Deployment pipeline;
- Network latency;
- Availability dependency;
- Retry/timeout/circuit breaker;
- Secret và access control;
- Monitoring/alerting;
- On-call ownership;
- Backup/versioning config.

Đổi lại, nó có thể tạo scaling hoặc ownership độc lập. Chỉ tính phần chi phí thực sự phát sinh trong kiến trúc đang xét.

### 7.4. Rủi ro migration và rollback

Nếu phương án đổi public API hoặc schema, cần tính:

- Consumer cũ có hoạt động cùng consumer mới không?
- Có dual-read/write không?
- Có thể rollback code mà không rollback data không?
- Event đã phát có được consumer cũ hiểu không?
- Compatibility window kéo dài bao lâu?
- Có thể triển khai từng bước không?

Một thiết kế "đẹp hơn" nhưng đòi hỏi migration rủi ro cao có thể chưa phải lựa chọn tốt nhất cho release hiện tại.

### 7.5. Chi phí nhận thức

Đây là chi phí người duy trì phải trả để hiểu:

- Interface nào gọi implementation nào;
- Factory chọn strategy nào;
- Config nằm ở đâu;
- Policy nào override policy nào;
- Vì sao có nhiều version/adapter;
- Luồng lỗi đi qua những boundary nào.

Một abstraction tốt làm giảm chi phí nhận thức bằng cách ẩn chi tiết không liên quan. Một abstraction yếu chỉ chuyển chi tiết sang nhiều file khác.

## 8. Bảng trade-off nên có những cột nào?

Không cần chấm điểm mọi thứ bằng số chính xác. Một bảng định tính có thể đủ để làm rõ lựa chọn:

| Tiêu chí | Câu hỏi đánh giá | Bằng chứng cần có |
| --- | --- | --- |
| Correctness | Có giữ invariant và behavior không? | Test, domain rule, incident |
| Maintainability | Thay rule sau này sửa ở đâu? | Caller, co-change, ownership |
| Complexity | Thêm bao nhiêu concept/indirection? | Class, interface, flow graph |
| Coupling | Thành phần phụ thuộc vào ai? | Dependency graph, API contract |
| Testability | Có test độc lập và deterministic không? | Unit/contract/integration tests |
| Performance | Có thêm I/O, allocation hoặc latency không? | Benchmark/profile |
| Reliability | Có thêm failure mode và recovery không? | Timeout, retry, fallback, SLO |
| Security | Có mở rộng quyền hoặc dữ liệu không? | Threat model, authorization |
| Compatibility | Consumer cũ có bị ảnh hưởng không? | Schema diff, consumer contracts |
| Operability | Ai vận hành và debug? | Runbook, metrics, on-call owner |
| Migration | Có chuyển đổi nhiều bước không? | Rollout/rollback plan |
| Reversibility | Có thể đổi lại với chi phí nào? | Coupling, data migration, contract |

### 8.1. Chấm điểm có trọng số khi cần

Với quyết định lớn, nhóm có thể dùng thang điểm 1–5 và trọng số:

~~~text
weighted_score = sum(criteria_weight * option_score)
~~~

Nhưng phải ghi:

- Tiêu chí nào quan trọng nhất;
- Vì sao trọng số đó phù hợp;
- Ai chấm và dựa trên bằng chứng gì;
- Độ không chắc chắn của điểm;
- Điều kiện nào làm thứ hạng thay đổi.

Không để bảng điểm tạo cảm giác chính xác giả. Nếu một phương án có rủi ro security không chấp nhận được, tổng điểm cao không thể bù cho điều đó.

### 8.2. Tách hard constraint khỏi preference

Ví dụ:

- Hard constraint: không được thay đổi response v1 trong release này;
- Hard constraint: payment command phải idempotent;
- Preference: giảm số class;
- Preference: dùng một module thay vì service riêng.

Một phương án vi phạm hard constraint cần bị loại hoặc cần thay đổi scope. Preference có thể được cân nhắc cùng trade-off.

## 9. Khi nào Strategy, rules engine hoặc service riêng là hợp lý?

Không nên tránh abstraction chỉ vì muốn code ngắn. Một phương án phức tạp hơn có thể là lựa chọn đúng nếu nó giải quyết nhu cầu thật.

### 9.1. Strategy phù hợp khi có nhiều policy độc lập

Dấu hiệu:

- Nhiều loại policy có behavior khác nhau;
- Mỗi policy có logic và test riêng;
- Selection dựa vào tenant, product hoặc context;
- Policy có thể được thêm mà không sửa một switch trung tâm;
- Mỗi policy có owner rõ.

Ví dụ:

~~~ts
interface ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote;
}

class LocalShippingPolicy implements ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote {
    const free = input.subtotalVnd >= 300_000;
    return {
      feeVnd: free ? 0 : 15_000,
      freeShippingApplied: free,
    };
  }
}

class RemoteShippingPolicy implements ShippingPolicy {
  quote(): ShippingQuote {
    return {
      feeVnd: 45_000,
      freeShippingApplied: false,
    };
  }
}
~~~

Đây là minh họa interface, chưa phải implementation đầy đủ. Nếu chỉ có hai nhánh ngắn và ổn định, pure function có thể dễ hiểu hơn. Nếu mỗi policy có nhiều behavior và collaborator riêng, Strategy có thể giúp phân tách.

### 9.2. Rules engine phù hợp khi rule được quản trị như dữ liệu

Dấu hiệu:

- Business operator cần thay đổi rule mà không deploy code;
- Có nhiều điều kiện, ưu tiên, effective date và exception;
- Cần audit ai đổi rule và khi nào;
- Có validation, approval và versioning;
- Có người sở hữu rule model và công cụ quản trị.

Nếu không có các nhu cầu này, rules engine có thể tạo một ngôn ngữ cấu hình mà chỉ developer hiểu.

### 9.3. Service riêng phù hợp khi có boundary vận hành

Một service riêng có thể hợp lý khi:

- Scaling profile khác;
- Security/isolation khác;
- Team ownership độc lập;
- Release cadence khác;
- Có API contract ổn định;
- Có khả năng vận hành, monitoring và incident response.

Tách service chỉ để làm class nhỏ không phải lý do đủ mạnh. Distributed system thêm network failure, latency, deployment và data consistency.

### 9.4. Configuration file phù hợp cho policy nhỏ và ít thay đổi

Một bảng cấu hình có thể đủ nếu:

- Rule đơn giản;
- Cần thay tham số theo environment;
- Không cần expression engine;
- Validation có thể làm ở startup;
- Version/config rollout được kiểm soát.

Đừng biến cấu hình thành code ẩn với nhiều điều kiện lồng nhau và không có type checking.

## 10. Không phải hai đoạn giống nhau luôn nên hợp nhất

Một điểm cần cẩn trọng trong review: **trùng hình thức không luôn đồng nghĩa trùng trách nhiệm**.

Ví dụ:

- Phí giao hàng và phí hoàn hàng đều có điều kiện theo khoảng cách, nhưng có owner và semantics khác;
- Validation ở API và validation ở domain có thể giống nhau một phần nhưng boundary và lỗi khác;
- Hai báo cáo cùng format tiền nhưng có quy tắc làm tròn theo hợp đồng khác;
- Hai workflow hiện cùng một điều kiện nhưng roadmap đã xác nhận sẽ tách policy.

### 10.1. Câu hỏi để xác định duplication thật

- Hai đoạn có cùng ý nghĩa nghiệp vụ không?
- Khi rule đổi, có kỳ vọng cả hai đổi cùng lúc không?
- Ai là owner của rule?
- Có cùng nguồn dữ liệu và thời điểm đánh giá không?
- Khác biệt hiện tại là bug hay chủ ý?
- Consumer có cần behavior độc lập không?

Nếu chưa trả lời được, hãy giữ nguyên hoặc thêm test/ghi chú để điều tra; đừng hợp nhất theo text similarity.

### 10.2. Duplication có thể là chủ ý để tách tiến hóa

Hai module có thể copy một đoạn code nhỏ vì chúng thuộc hai bounded context khác nhau. Việc chia sẻ một function có thể tạo dependency giữa hai domain vốn nên thay đổi độc lập.

Trade-off:

| Giữ duplication | Dùng shared abstraction |
| --- | --- |
| Caller độc lập | Một nơi quản lý semantics |
| Có thể diverge theo thời gian | Thay đổi lan tới mọi consumer |
| Không cần dependency chung | Cần quản lý version/ownership |
| Bug fix có thể phải lặp | Bug fix tập trung |
| Phù hợp khi policy tách biệt | Phù hợp khi invariant thực sự chung |

Chọn theo semantics và ownership, không theo tỷ lệ dòng giống nhau.

## 11. Đánh giá rủi ro của một refactor

Một phương án có lợi ích bảo trì nhưng cũng có thể làm thay đổi behavior, contract hoặc vận hành. Hãy đánh giá rủi ro trước khi triển khai.

### 11.1. Rủi ro correctness

- Boundary conditions thay đổi;
- Thứ tự side effect thay đổi;
- Validation chạy trước/sau khác;
- Null/undefined/default được xử lý khác;
- Rounding, timezone hoặc currency đổi;
- Race condition xuất hiện do tách transaction.

### 11.2. Rủi ro compatibility

- Public method/field bị xóa;
- Response/event schema đổi;
- Consumer ngoài repository không được cập nhật;
- Config cũ không còn parse;
- SDK behavior thay đổi.

### 11.3. Rủi ro vận hành

- Thêm service hoặc network dependency;
- Thêm cache và invalidation;
- Thêm config có thể sai;
- Thêm retry hoặc queue;
- Không có dashboard/runbook;
- Không rõ team on-call.

### 11.4. Rủi ro migration

- Dữ liệu cũ không đọc được;
- Dual-write không nhất quán;
- Rollback không khôi phục được data;
- Consumer chuyển đổi theo nhiều lịch;
- Event cũ vẫn còn trong queue.

### 11.5. Giảm rủi ro bằng bước nhỏ

Thay đổi có thể chia:

1. Thêm characterization tests;
2. Extract function nhưng giữ behavior;
3. Chuyển một caller;
4. So sánh output cũ/mới;
5. Chuyển caller còn lại;
6. Xóa code cũ khi không còn reference;
7. Theo dõi metric/error sau release.

Không nhất thiết phải làm thành nhiều release nếu thay đổi nhỏ và được bảo vệ tốt; mục tiêu là giảm blast radius theo rủi ro thực tế.

## 12. Review bằng câu hỏi thay vì khẩu hiệu

Thay vì nói:

- "Code này vi phạm SOLID";
- "Cần áp dụng Strategy";
- "Class này quá lớn";
- "Chúng ta nên dùng microservice";
- "Đây không phải clean code";

hãy đặt câu hỏi có thể trả lời:

- "Hai caller này có phải luôn áp dụng cùng ngưỡng không?"
- "Có test nào chứng minh kết quả tại đúng ngưỡng 300.000 không?"
- "Nếu thêm zone thứ ba, policy có thực sự cần implementation riêng không?"
- "Ai cần thay rule mà không deploy code?"
- "Rules engine sẽ thêm failure mode nào và ai vận hành?"
- "Một function thuần có đáp ứng constraint hiện tại không?"
- "Nếu giữ nguyên, rủi ro drift nào còn tồn tại?"

### 12.1. Cách viết comment review

Một comment review hữu ích thường có:

1. **Quan sát:** điều gì trong code hiện tại gây khó;
2. **Tác động:** vì sao nó ảnh hưởng caller/test/maintenance;
3. **Đề xuất:** một phương án cụ thể;
4. **Đánh đổi:** điều cần cân nhắc hoặc câu hỏi mở.

Ví dụ:

~~~text
Hai hàm preview và checkout đang dùng cùng ngưỡng miễn phí vận chuyển,
nhưng điều kiện biên khác nhau (>= và >). Đơn đúng 300.000 VND vì vậy
có thể hiển thị hai kết quả khác nhau.

Có thể trích xuất một function thuần dùng chung và test ba trường hợp
dưới ngưỡng, đúng ngưỡng và trên ngưỡng. Strategy/rules engine có vẻ
chưa cần thiết vì hiện chỉ có một policy ổn định.

Nếu hai flow thực sự cần policy khác nhau, hãy ghi rõ owner và semantics
để việc giữ hai implementation là chủ ý.
~~~

Comment này nêu bằng chứng và mở đường cho trao đổi, không áp đặt pattern.

### 12.2. Phân biệt yêu cầu bắt buộc và gợi ý

Trong review:

- **Must fix:** lỗi correctness, security, data loss, contract break hoặc vi phạm constraint đã thống nhất;
- **Should consider:** rủi ro maintainability có bằng chứng nhưng có thể chấp nhận tạm thời;
- **Question:** cần tác giả giải thích behavior/ownership;
- **Nit:** style hoặc readability nhỏ, không nên chặn nếu không có policy.

Phân loại rõ giúp người viết biết đâu là điều kiện merge và đâu là lựa chọn thiết kế.

## 13. Ghi lại quyết định để người duy trì sau này hiểu

Với quyết định có ảnh hưởng đáng kể, ghi một decision note hoặc Architecture Decision Record (ADR). Không cần ADR cho mọi Extract Function.

### 13.1. Nội dung tối thiểu

- **Context:** vấn đề và constraint;
- **Decision:** chọn phương án nào;
- **Alternatives:** đã cân nhắc những gì;
- **Trade-offs:** được gì, mất gì;
- **Evidence:** test, metric, caller, incident;
- **Consequences:** việc cần làm tiếp, rủi ro còn lại;
- **Revisit trigger:** điều kiện khiến quyết định cần xem lại.

### 13.2. Ví dụ decision note

~~~markdown
# ADR: Dùng chung policy miễn phí vận chuyển

## Context
Checkout và preview có hai bản copy cùng policy nhưng điều kiện
biên đã lệch nhau. Hai flow phải trả cùng kết quả.

## Decision
Trích xuất quoteShipping thành function thuần trong module
shipping-policy. Hai caller dùng chung function.

## Alternatives
- Giữ hai bản copy và thêm test đồng bộ.
- Dùng Strategy class cho từng zone.
- Đưa rule vào rules engine/config service.

## Trade-offs
- Có một nguồn quyết định và test ngưỡng tập trung.
- Hai caller phụ thuộc vào policy module chung.
- Không hỗ trợ chỉnh rule runtime trong quyết định hiện tại.

## Evidence
- Regression tại subtotal đúng ngưỡng.
- Không có yêu cầu policy theo tenant hoặc runtime editor.

## Revisit when
- Có nhiều policy độc lập theo tenant/partner.
- Business cần thay rule mà không deploy.
- Policy cần dependency hoặc lifecycle riêng.
~~~

Decision note không phải hợp đồng bất biến. Khi constraint thay đổi, nhóm có thể thay quyết định và ghi lý do.

### 13.3. Ghi rõ điều chưa biết

Nếu chưa biết có bao nhiêu consumer, ghi "consumer ngoài repository chưa được xác minh". Nếu chưa benchmark, ghi "chưa có số đo hiệu năng". Đừng biến giả định thành sự thật chỉ để bảng so sánh trông hoàn chỉnh.

## 14. Định lượng trade-off mà không tạo độ chính xác giả

Khi cần so sánh, hãy ước lượng theo khoảng hoặc mức:

| Hạng mục | Phương án B: function chung | Phương án D: rules engine |
| --- | --- | --- |
| Thay đổi code ban đầu | Thấp | Cao |
| Thành phần mới phải vận hành | Không | Rules service/config pipeline |
| Thời gian cập nhật rule | Cần deploy | Có thể không cần deploy |
| Failure mode mới | Chủ yếu lỗi trong process | Network/config/cache/version |
| Test cần bổ sung | Unit + caller contract | Rule parser + integration + fallback |
| Ownership | Module owner hiện tại | Cần owner rule platform/business |
| Khả năng mở rộng | Đủ cho số rule nhỏ | Tốt cho rule nhiều và biến đổi |

Nếu chưa có dữ liệu, dùng "thấp/trung bình/cao" kèm lý do. Không ghi "tiết kiệm 37% thời gian" nếu chưa đo.

### 14.1. Ước lượng xác suất và tác động

Một ma trận rủi ro đơn giản:

| Rủi ro | Xác suất | Tác động | Giảm thiểu |
| --- | --- | --- | --- |
| Hai caller lệch policy | Đã xảy ra | Trung bình/cao | Một function chung và boundary tests |
| Shared module gây coupling | Thấp theo phạm vi hiện tại | Trung bình | API nhỏ, owner rõ |
| Cần policy runtime trong tương lai | Chưa xác định | Trung bình | Revisit trigger rõ |
| Rules service unavailable | Chỉ có ở phương án D | Cao tùy checkout | Không thêm service khi chưa cần |

Không dùng điểm số để che bất định. Nếu tác động cao, cần giảm rủi ro ngay cả khi xác suất thấp.

### 14.2. Tính chi phí tổng sở hữu

Khi đánh giá service/rules engine, tính:

- Xây dựng;
- Deployment;
- On-call;
- Monitoring;
- Security review;
- Documentation;
- Upgrade;
- Data/config migration;
- Incident response;
- Chi phí phối hợp team.

Một component mới không miễn phí chỉ vì nó có thể tái sử dụng.

## 15. Reversibility và chi phí trì hoãn quyết định

Một số quyết định dễ đảo ngược:

- Đổi tên private function;
- Extract pure function;
- Thêm test;
- Tách file trong cùng module.

Một số quyết định khó đảo ngược:

- Public API contract;
- Database schema cho consumer ngoài;
- Event semantics đã phát;
- Chia service và phân tán ownership/data;
- Lưu dữ liệu theo format không thể chuyển đổi dễ dàng.

### 15.1. Với quyết định dễ đảo ngược

Có thể thử một giải pháp nhỏ, đo kết quả và học từ thay đổi. Không cần thiết kế framework hoàn chỉnh trước khi có nhu cầu.

### 15.2. Với quyết định khó đảo ngược

Hãy dành thêm thời gian:

- Xác định consumer/owner;
- Xem compatibility;
- Thử prototype;
- Kiểm tra migration;
- Lập rollback/roll-forward;
- Ghi quyết định và assumption.

### 15.3. Không trì hoãn vô hạn

Giữ code smell có chi phí: bug lặp, change lead time, test brittle, người hiểu code rời nhóm. Nếu bằng chứng cho thấy pain đang tăng, cần lập kế hoạch xử lý thay vì liên tục chờ kiến trúc hoàn hảo.

## 16. Sau review: theo dõi xem quyết định có hiệu quả không

Một quyết định không kết thúc khi PR merge. Sau release, kiểm tra:

- Regression hoặc lỗi mới;
- Số nơi phải sửa khi policy đổi;
- Thời gian review/test;
- Dependency mới;
- Latency và failure rate nếu thêm I/O;
- Mức độ hiểu của caller;
- Có cần workaround ngoài dự kiến không.

### 16.1. Metric có thể dùng

| Metric/bằng chứng | Dùng để xem | Cẩn trọng |
| --- | --- | --- |
| Co-change | Các module có tiếp tục phải sửa cùng nhau? | Requirement có thể cố ý liên quan |
| Churn | Vùng code có thay đổi dồn dập? | Formatting/generated code làm nhiễu |
| Regression count | Refactor có làm behavior hỏng? | Cần phân loại severity và nguyên nhân |
| Test duration/flakiness | Feedback có cải thiện? | Test nhanh không tự chứng minh design tốt |
| Number of policy copies | Có còn nguồn quyết định trùng? | Hai policy khác semantics không nên ép chung |
| Dependency count/graph | Boundary có gọn hơn? | Count thấp có thể do façade che dependency |
| Change lead time | Thay policy có ít bước hơn? | Cần so sánh cùng loại change |
| Operational incidents | Component mới có thêm failure mode? | Cần telemetry đủ và phân loại |

### 16.2. So sánh trước/sau theo mục tiêu

Với ví dụ vận chuyển:

| Mục tiêu | Trước | Sau khi trích xuất function |
| --- | --- | --- |
| Nguồn policy | Hai bản copy | Một function |
| Ngưỡng biên | Đang lệch | Một điều kiện |
| Test policy | Hai nơi, có thể drift | Một bộ test tập trung |
| Runtime service mới | Không | Không |
| Cấu hình runtime | Không | Không |
| Caller dependency | Từng implementation | Cùng module policy |

Đây là so sánh cấu trúc, không phải số đo hiệu năng. Nếu mục tiêu ban đầu là giảm latency, cần benchmark thực tế riêng.

## 17. Tình huống review và phương án đơn giản hơn

### Tình huống A — Đề xuất Strategy cho hai nhánh ổn định

Một method có hai nhánh local/remote, mỗi nhánh chỉ vài dòng.

**Gợi ý:** một function có thể đủ. Chỉ tạo Strategy khi có nhiều policy độc lập, selection động hoặc behavior/dependency riêng.

### Tình huống B — Duplicate Code giữa hai bounded context

Hai module có đoạn validation giống nhau nhưng một module xử lý onboarding, module kia xử lý fraud screening.

**Gợi ý:** xác minh semantics và owner. Nếu chúng có lý do thay đổi khác nhau, giữ duplication có chủ đích có thể rẻ hơn shared abstraction.

### Tình huống C — Class lớn vì một workflow có nhiều bước

Application service điều phối inventory, payment, order và outbox.

**Gợi ý:** nhiều dependency có thể là trách nhiệm hợp lý của orchestrator. Kiểm tra class có trộn domain policy hoặc presentation không; tách phần đó, giữ workflow nếu cohesion rõ.

### Tình huống D — Đề xuất microservice để sửa Large Class

Một class 800 dòng có payment, tax và receipt.

**Gợi ý:** bắt đầu bằng phân nhóm trách nhiệm và boundary trong cùng process. Service riêng chỉ có lý do khi ownership, scaling, security hoặc release cần độc lập và team sẵn sàng vận hành distributed system.

### Tình huống E — Rules engine vì business muốn thay ngưỡng

Ngưỡng miễn phí vận chuyển thay đổi mỗi tháng và người vận hành cần chỉnh theo tenant.

**Gợi ý:** config có schema/version/approval có thể đủ trước khi triển khai rules engine tổng quát. So sánh nhu cầu rule thực với chi phí quản trị.

### Tình huống F — Giữ hai bản copy vì chưa có test

Hai function giống nhau nhưng chưa có characterization tests.

**Gợi ý:** thêm test cho behavior và boundary trước; sau đó trích xuất. Đừng hợp nhất khi chưa biết hai function có cùng semantics hay không.

### Tình huống G — Gộp mọi tham số vào một object

Method có tám tham số; đề xuất tạo object `Context` chứa mọi dependency và config.

**Gợi ý:** chỉ tạo Parameter Object nếu các field là một khái niệm cohesive. Không dùng object để giấu dependency graph.

### Tình huống H — Thêm cache để tăng tốc nhưng chưa benchmark

Một query có latency bình thường, nhóm đề xuất cache và invalidation layer.

**Gợi ý:** đo trước, xác định bottleneck và freshness requirement. Cache thêm consistency/failure modes; chỉ thêm khi lợi ích được chứng minh.

### Tình huống I — Tách class thành nhiều wrapper

Một service được chia thành bảy class, mỗi class chỉ forward một method.

**Gợi ý:** kiểm tra ownership và semantics. Nếu không có boundary hay behavior riêng, gộp lại hoặc bỏ Middle Man.

### Tình huống J — Public API cần thay field

Nhóm muốn xóa field cũ ngay để API sạch.

**Gợi ý:** xác định external consumers, deprecation, alias và migration window. Compatibility có thể quan trọng hơn sự gọn gàng của schema trong một release.

### Tình huống K — Chưa rõ có nên refactor hay không

Một method dài nhưng ít thay đổi, test ổn và không có bug.

**Gợi ý:** có thể giữ nguyên, ghi nhận lý do và trigger xem lại. Ưu tiên hotspot có churn/incident cao hơn.

### Tình huống L — Refactor giảm LOC nhưng tăng indirection

Một function 60 dòng được chia thành 12 class nhỏ.

**Gợi ý:** so sánh cognitive load, call graph, testability và ownership. Nếu người đọc phải nhảy qua nhiều file để hiểu một flow, thay đổi có thể làm design khó hơn.

## 18. Quy trình thảo luận phương án trong code review

~~~mermaid
flowchart TD
    A["Phát hiện smell hoặc đề xuất refactor"] --> B["Mô tả behavior, pain và constraint"]
    B --> C["Thu thập bằng chứng: caller, test, history, metrics"]
    C --> D["Đưa ra phương án giữ nguyên và phương án nhỏ nhất"]
    D --> E["So sánh với abstraction/kiến trúc lớn hơn nếu có lý do"]
    E --> F["Ghi lợi ích, chi phí, rủi ro và assumption"]
    F --> G{"Có phương án đáp ứng hard constraints?"}
    G -- "Chưa" --> H["Làm rõ constraint hoặc giảm scope"]
    H --> D
    G -- "Có" --> I["Chọn phương án phù hợp nhất với bằng chứng"]
    I --> J["Test, rollout và ghi revisit trigger"]
    J --> K["Theo dõi kết quả sau release"]
~~~

### Bước 1 — Mô tả vấn đề bằng behavior

Nêu điều gì sai hoặc tốn công. Tránh bắt đầu bằng "cần áp dụng pattern".

### Bước 2 — Xác định constraint

Ghi behavior cần giữ, compatibility, latency, security, ownership, deadline và phạm vi.

### Bước 3 — Thu thập bằng chứng

Đọc caller, test, call graph, co-change, churn, incident và metric liên quan. Phân biệt điều biết chắc với giả định.

### Bước 4 — Đưa phương án nhỏ nhất

Luôn xem có thể giải quyết bằng test, Extract Function, policy thuần hoặc API nhỏ hơn không. Sau đó mới cân nhắc Strategy, rules engine hay service riêng.

### Bước 5 — Nêu trade-off cụ thể

So sánh correctness, maintenance, complexity, runtime, reliability, compatibility, migration và operability.

### Bước 6 — Chọn và ghi quyết định

Ghi phương án được chọn, phương án bị loại và lý do. Nêu điều kiện có thể khiến quyết định thay đổi.

### Bước 7 — Xác minh sau triển khai

Chạy test, rollout theo rủi ro và theo dõi các chỉ số gắn với pain ban đầu.

## 19. Checklist thảo luận phương án đơn giản hơn

- [ ] Đã mô tả behavior hiện tại và pain cụ thể.
- [ ] Đã phân biệt symptom với nguyên nhân.
- [ ] Đã ghi constraint và non-goal.
- [ ] Đã kiểm chứng bằng caller, test, history, metric hoặc incident.
- [ ] Đã cân nhắc giữ nguyên có chủ đích.
- [ ] Đã xem refactor cục bộ trước khi thêm abstraction lớn.
- [ ] Đã so sánh shared function, Strategy, config/rules engine hoặc service riêng khi có liên quan.
- [ ] Đã xác nhận các đoạn duplicate có cùng semantics và owner.
- [ ] Đã nêu lợi ích và chi phí cho từng phương án.
- [ ] Đã tính cognitive load, runtime dependency và operability.
- [ ] Đã xem compatibility, migration, rollout và rollback.
- [ ] Đã phân biệt hard constraint với preference.
- [ ] Đã ghi assumption và điều chưa biết.
- [ ] Đã chọn phương án theo bằng chứng, không theo độ phổ biến của pattern.
- [ ] Đã ghi decision note khi quyết định có ảnh hưởng dài hạn.
- [ ] Đã nêu trigger để xem lại quyết định.
- [ ] Đã test behavior và theo dõi kết quả sau release.

### Ghi nhớ

**Thảo luận một phương án đơn giản hơn bắt đầu từ vấn đề, constraint và bằng chứng, không bắt đầu từ pattern.** So sánh giữ nguyên, refactor cục bộ, trích xuất policy và kiến trúc lớn hơn trên cùng tiêu chí: correctness, chi phí thay đổi, coupling, testability, runtime, vận hành, compatibility và migration. Với hai bản copy cùng một quy tắc vận chuyển ổn định, một pure function dùng chung có thể giải quyết drift với ít khái niệm hơn Strategy hoặc rules engine. Nhưng duplication giữa hai domain có owner khác nhau có thể nên được giữ; một orchestrator có thể cần nhiều collaborator; rules engine có thể hợp lý khi business cần quản trị rule runtime. Ghi rõ lợi ích, đánh đổi, assumption và trigger xem lại, rồi kiểm chứng sau release. **Thiết kế tốt là lựa chọn phù hợp với nhu cầu đã xác nhận và chi phí vòng đời, không phải kiến trúc nhiều pattern nhất hay ít dòng nhất.**
