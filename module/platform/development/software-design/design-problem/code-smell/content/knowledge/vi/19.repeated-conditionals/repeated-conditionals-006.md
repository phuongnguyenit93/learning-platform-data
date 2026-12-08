# Sử dụng bảng ánh xạ hoặc đối tượng chiến lược khi phù hợp

Một hệ thống có thể bắt đầu với ba trạng thái đơn hàng và vài câu lệnh **if**. Về sau, cả phần hiển thị, tính phí, xuất báo cáo và gửi thông báo đều kiểm tra lại **status**, **channel** hoặc **mode**. Khi một biến thể mới được bổ sung, lập trình viên phải tìm và sửa nhiều khối **if/else** hay **switch** gần giống. Đây là biểu hiện thường gặp của code smell **Repeated Conditionals** (*điều kiện lặp lại*).

Giải pháp đôi khi chỉ là **bảng ánh xạ** (*lookup table*): ánh xạ trạng thái sang nhãn, màu hoặc một hằng số. Trong tình huống khác, mỗi biến thể có **thuật toán và quy tắc riêng**, cần một **đối tượng chiến lược (Strategy)**. Nhưng chuyển mọi **switch** thành class hay registry có thể tạo ra **Premature Generalization** mà không cải thiện trách nhiệm. Vì thế phải hỏi **các điều kiện có đang lặp lại cùng một quyết định nghiệp vụ không, và phần khác nhau là dữ liệu hay hành vi?**

Bài thuộc chương **Điều kiện lặp lại** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là nhận diện rủi ro về trách nhiệm và khả năng bảo trì thông qua ngữ cảnh, test và chỉ số, sau đó chọn phương án refactoring phù hợp. Cách đánh giá này liên hệ trực tiếp với **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery** — không chỉ nhằm giảm số câu lệnh **if**.

## 1. Repeated Conditionals là dấu hiệu gì?

**Repeated Conditionals** là tình huống nhiều vị trí cùng phân nhánh trên một yếu tố biến thiên để quyết định hành vi hoặc dữ liệu. Chẳng hạn:

~~~ts
// Trong phần hiển thị:
if (status === "PAID") {
  // Hiển thị "Đã thanh toán".
} else if (status === "FAILED") {
  // Hiển thị "Thất bại".
}

// Trong phần báo cáo:
if (status === "PAID") {
  // Chọn cách xuất dữ liệu cho đơn đã thanh toán.
} else if (status === "FAILED") {
  // Chọn cách xuất dữ liệu cho đơn thất bại.
}
~~~

Điều đáng lo không phải bản thân câu lệnh điều kiện. Một quyết định **“nếu đã thanh toán thì phát hành hóa đơn”** có thể rất rõ ràng và nên được viết bằng **if**. Dấu hiệu trở nên đáng điều tra khi:

- **Cùng một danh sách biến thể** được kiểm tra lặp lại trong nhiều hàm hoặc lớp, và thêm biến thể phải sửa nhiều nơi.
- **Cùng một quy tắc** bị sao chép với khác biệt khó phát hiện, ví dụ nơi dùng **>=**, nơi dùng **>**.
- Nhiều nhánh trộn **điều kiện chọn biến thể** với **thuật toán dài** làm phương thức khó hiểu.
- Phần bổ sung một loại mới bị rải giữa dispatcher, formatter, calculator, validator và exporter.
- Có **default** bao quát vô tình nuốt giá trị chưa hỗ trợ và che lỗi khi tập biến thể thay đổi.
- Test của một biến thể phải khởi tạo cả lớp lớn chứa logic của nhiều biến thể khác.

**Không có ngưỡng số switch tuyệt đối.** Ba nhánh đơn giản trong một vị trí có thể dễ đọc hơn ba class; ngược lại, hai nhánh nhưng mỗi nhánh chứa nhiều quy tắc thay đổi độc lập có thể đã cần phân tách.

### Điều kiện lặp lại và Duplicate Code có quan hệ thế nào?

Hai đoạn có cùng cú pháp không nhất thiết là **một chính sách**. Một nơi kiểm tra **status === "PAID"** để cho phép in hóa đơn; nơi khác dùng cùng biểu thức để bắt đầu một quy trình kế toán. Chúng có thể có trách nhiệm và hợp đồng khác nhau. Việc cùng phân nhánh trên **status** chỉ là **ứng viên** để điều tra, không phải mệnh lệnh phải tạo một hàm chung.

Nếu hai nơi thực sự tính **cùng một quy tắc đủ điều kiện**, **Extract Predicate** thường đủ. Nếu chúng cùng lựa chọn **nhãn, màu và mô tả** bằng những nhánh tĩnh, bảng ánh xạ có thể phù hợp. Nếu các nhánh chứa **hành vi và vòng đời khác nhau**, hãy cân nhắc Strategy sau khi xác nhận trục biến thiên có thật.

## 2. Chọn bảng ánh xạ hay Strategy?

Khác biệt quan trọng nhất nằm ở loại quyết định được mô hình hóa:

| Câu hỏi | Bảng ánh xạ (*lookup table*) | Strategy |
| --- | --- | --- |
| **Biến thể khác nhau ở đâu?** | Chủ yếu ở **giá trị dữ liệu** đã biết: nhãn, hệ số, màu, mã | Ở **thuật toán, quy tắc, dependency hoặc tác dụng phụ** |
| **Cách thể hiện** | Key → value hoặc một nhóm giá trị liên quan | Key → đối tượng/hàm có giao diện hành vi chung |
| **Khi thêm biến thể** | Thêm một dòng dữ liệu và test tương ứng | Thêm implementation và khai báo điểm chọn |
| **Khi dễ bị lạm dụng** | Nhét hàm và logic nhiều nhánh phức tạp vào bảng dữ liệu khó đọc | Tạo quá nhiều interface, factory và class chỉ để thay **switch** ngắn |
| **Rủi ro chính** | Thiếu key, sai default, map mutable, ngưỡng bị diễn đạt sai | Hợp đồng giữa các strategy không nhất quán, lifecycle, error và số lần gọi khác |
| **Kết quả mong đợi** | Giảm điều kiện lặp khi **mối quan hệ dữ liệu thực sự thống nhất** | Đặt **hành vi của từng biến thể** ở nơi có chủ sở hữu rõ |

Hai lựa chọn không loại trừ nhau: một **Map** có thể dùng để *chọn* Strategy. Nhưng đó là **bảng đăng ký các hành vi**, khác với bảng ánh xạ nhãn hoặc hằng số. Không cần dùng class nếu một tập hàm hoặc object literal diễn đạt Strategy đủ rõ.

### Ba câu hỏi phải trả lời trước khi đổi cấu trúc

1. **Các nơi phân nhánh đang nói về cùng một tập biến thể và cùng khái niệm không?** Hay chỉ cùng sử dụng một enum?
2. **Điều khác nhau là dữ liệu đơn giản hay hành vi có quy tắc riêng?** Nếu chỉ là màu và nhãn, tạo subclass cho mỗi màu thường quá mức.
3. **Những hành vi nào phải giữ nguyên?** Kết quả, ngưỡng, fallback, lỗi, thứ tự đánh giá, side effect, API và vòng đời của collaborator?

## 3. Bảng ánh xạ phù hợp khi biến thể chỉ chọn dữ liệu

Giả sử giao diện cần lấy **nhãn hiển thị** và **tông màu** của một trạng thái thanh toán. Tập trạng thái được hỗ trợ trong ví dụ là **NEW**, **PAID**, **FAILED**. Với giá trị runtime không thuộc tập này, API hiện tại trả nhãn **"Không xác định"** và tông màu **"neutral"**.

### 3.1. Trước: hai khối điều kiện lặp danh sách trạng thái

~~~ts
export type PaymentStatus = "NEW" | "PAID" | "FAILED";
export type Tone = "muted" | "success" | "danger" | "neutral";

export function paymentLabel(status: PaymentStatus): string {
  if (status === "NEW") return "Mới";
  if (status === "PAID") return "Đã thanh toán";
  if (status === "FAILED") return "Thất bại";
  return "Không xác định";
}

export function paymentTone(status: PaymentStatus): Tone {
  if (status === "NEW") return "muted";
  if (status === "PAID") return "success";
  if (status === "FAILED") return "danger";
  return "neutral";
}
~~~

Hai hàm cùng kiểm tra ba trạng thái. Nếu thêm **REFUNDED** vào hợp đồng, người phát triển dễ cập nhật nhãn nhưng quên màu. Tuy nhiên, đây là **dữ liệu gắn với trạng thái**, chưa phải ba thuật toán khác nhau. Không cần tạo **NewPaymentStrategy**, **PaidPaymentStrategy** hay **FailedPaymentStrategy** chỉ để trả hai hằng số.

### 3.2. Sau: một bảng trình bày theo trạng thái

~~~ts
export type PaymentStatus = "NEW" | "PAID" | "FAILED";
export type Tone = "muted" | "success" | "danger" | "neutral";

type Presentation = Readonly<{
  label: string;
  tone: Tone;
}>;

const presentations = new Map<PaymentStatus, Presentation>([
  ["NEW", { label: "Mới", tone: "muted" }],
  ["PAID", { label: "Đã thanh toán", tone: "success" }],
  ["FAILED", { label: "Thất bại", tone: "danger" }],
]);

export function paymentLabel(status: PaymentStatus): string {
  return presentations.get(status)?.label ?? "Không xác định";
}

export function paymentTone(status: PaymentStatus): Tone {
  return presentations.get(status)?.tone ?? "neutral";
}
~~~

**Điều cải thiện:** một nơi biểu diễn quan hệ giữa trạng thái, nhãn và màu; hai hàm public trở nên đơn giản. Bảng không chứa I/O, không cần đối tượng được khởi tạo theo request và không buộc caller biết Strategy.

**Điều phải giữ:** nhãn tiếng Việt, tông màu, tên hàm, kiểu kết quả và fallback cho giá trị không hỗ trợ. Mặc dù **PaymentStatus** là union TypeScript, dữ liệu JSON hoặc caller JavaScript vẫn có thể truyền chuỗi ngoài tập; thao tác **Map.get()** trả **undefined** và fallback dùng **??** giữ đúng hành vi đó. Nếu mã cũ ném lỗi cho giá trị lạ thì bản mới cũng phải ném lỗi, không tự chuyển thành default.

**Lưu ý:** **Map** là cấu trúc có thể thay đổi. Trong ví dụ, **presentations** không export và không có đường ghi sau khởi tạo. Nếu bảng là hợp đồng chỉ đọc ở một codebase lớn, có thể dùng **Record** cùng kiểm tra đầy đủ key hoặc đóng gói bảng sau khởi tạo. Với **Record** truy cập bằng chuỗi ngoài miền, cần tránh vô tình đọc thuộc tính từ prototype; không nên mặc định TypeScript sẽ validate dữ liệu runtime.

### 3.3. Kiểm tra bảng ánh xạ trước và sau

~~~ts
import { describe, expect, it } from "vitest";
import { paymentLabel, paymentTone } from "./payment-display";

describe("payment presentation contract", () => {
  it.each([
    ["NEW", "Mới", "muted"],
    ["PAID", "Đã thanh toán", "success"],
    ["FAILED", "Thất bại", "danger"],
  ] as const)("hiển thị %s", (status, label, tone) => {
    expect(paymentLabel(status)).toBe(label);
    expect(paymentTone(status)).toBe(tone);
  });

  it("giữ fallback với đầu vào ngoài union ở runtime", () => {
    const unexpected = "ARCHIVED" as never;
    expect(paymentLabel(unexpected)).toBe("Không xác định");
    expect(paymentTone(unexpected)).toBe("neutral");
  });
});
~~~

Việc cố ý tạo dữ liệu ngoài union trong test nhằm kiểm tra hợp đồng tại runtime. Nó **không khuyến khích** ép kiểu tùy tiện trong mã ứng dụng. Tại biên nhận dữ liệu không tin cậy, cần parse hoặc validation theo yêu cầu thật.

### 3.4. Khi nào không nên chọn một bảng?

Một bảng sẽ khó hiểu nếu mỗi ô là một callback dài thực hiện truy cập database, retry, audit và chuyển trạng thái. Nếu giá trị chỉ khác ở một tham số cấu hình, một bảng hằng số có thể rất tốt. Nếu hành vi gồm nhiều bước và thay đổi độc lập theo loại, hãy đánh giá Strategy hoặc tách trách nhiệm thay vì tạo bảng config chứa logic ẩn.

## 4. Khi điều kiện chọn cả thuật toán, cân nhắc Strategy

Giả sử module giao hàng hỗ trợ ba chế độ:

- **STANDARD:** tính phí theo số kilomet và phụ phí hàng dễ vỡ; thời gian dự kiến tăng theo quãng đường.
- **EXPRESS:** có giá mở đầu, các bậc phụ phí sau 20 km và quy tắc thời gian riêng.
- **PICKUP:** khách tự nhận hàng, không có phí và không có ngày vận chuyển.

Hai hàm **deliveryFeeVnd()** và **deliveryEtaDays()** cùng phân nhánh theo chế độ, nhưng *bên trong nhánh* là những thuật toán khác nhau. Giả sử mỗi chính sách có chủ sở hữu nghiệp vụ và thay đổi riêng. Đây là trường hợp đáng cân nhắc gom **hành vi của cùng một chế độ** thành một Strategy thay vì để hai switch ở hai nơi.

### 4.1. Hợp đồng cần giữ khi thay cấu trúc

Trong ví dụ minh họa, hợp đồng là:

1. **DeliveryMode** nhận **STANDARD**, **EXPRESS**, **PICKUP**. **DeliveryRequest** chứa **distanceKm** là số nguyên từ **0 đến 1.000**, và **fragile** là boolean. Đây là **miền đầu vào hỗ trợ**, không phải lời hứa tự kiểm tra mọi giá trị ngoài miền.
2. **STANDARD:** phí bằng **20.000 + distanceKm × 1.000 + (fragile ? 5.000 : 0)** VND; ngày dự kiến bằng **2 + Math.ceil(distanceKm / 50)**.
3. **EXPRESS:** phí cơ bản **50.000** VND; sau 20 km, mỗi phần quãng đường 10 km đang dở hoặc đủ cộng **5.000** VND; hàng dễ vỡ cộng **15.000** VND. Thời gian là **1 ngày** khi **distanceKm ≤ 50**, ngược lại **2 ngày**.
4. **PICKUP:** phí và thời gian vận chuyển đều bằng **0**, kể cả khi **fragile** là true.
5. Khi **mode** không được hỗ trợ ở runtime, cả hai hàm ném **Error("UNSUPPORTED_DELIVERY_MODE")**. Việc kiểm tra mode xảy ra trước khi đọc dữ liệu request.
6. Hai hàm là phép tính đồng bộ, không sửa request, không I/O, không callback và không có side effect nghiệp vụ.
7. Tên hai hàm public, chữ ký và dạng giá trị trả về phải giữ nguyên.

Các con số và chính sách chỉ để dạy cách refactoring; không đại diện cho bảng giá của doanh nghiệp vận chuyển nào. Đừng tự ý thêm validation, thay đơn vị hoặc làm tròn theo cách khác trong một bước tái cấu trúc.

### 4.2. Trước: hai switch phân tán cùng một trục biến thiên

~~~ts
export type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";
export type DeliveryRequest = Readonly<{
  distanceKm: number;
  fragile: boolean;
}>;

export function deliveryFeeVnd(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  switch (mode) {
    case "STANDARD":
      return 20_000
        + request.distanceKm * 1_000
        + (request.fragile ? 5_000 : 0);

    case "EXPRESS": {
      const extraDistanceFee = request.distanceKm <= 20
        ? 0
        : Math.ceil((request.distanceKm - 20) / 10) * 5_000;
      return 50_000
        + extraDistanceFee
        + (request.fragile ? 15_000 : 0);
    }

    case "PICKUP":
      return 0;

    default:
      throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
}

export function deliveryEtaDays(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  switch (mode) {
    case "STANDARD":
      return 2 + Math.ceil(request.distanceKm / 50);

    case "EXPRESS":
      return request.distanceKm <= 50 ? 1 : 2;

    case "PICKUP":
      return 0;

    default:
      throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
}
~~~

Các hàm trước **có thể hoàn toàn đúng** theo hợp đồng. Smell nằm ở cấu trúc thay đổi: để thêm một mode mới, phải bổ sung cách tính phí và ETA ở hai nơi riêng biệt. Khi số phép toán hoặc các biến thể tăng và chính sách thay đổi độc lập, rủi ro quên cập nhật một nhánh tăng theo.

Nếu module rất nhỏ và ba mode ổn định nhiều năm, giữ hai switch có thể đơn giản hơn. **Có repeated conditionals không tự động đồng nghĩa phải dùng Strategy.**

### 4.3. Sau: mỗi mode sở hữu một cặp hành vi

Strategy có thể là object cung cấp hai phép toán, không bắt buộc một class cho mỗi mode. Mã dưới đây là phiên bản **đầy đủ, thay thế** mã trước:

~~~ts
export type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";
export type DeliveryRequest = Readonly<{
  distanceKm: number;
  fragile: boolean;
}>;

type DeliveryStrategy = Readonly<{
  feeVnd(request: DeliveryRequest): number;
  etaDays(request: DeliveryRequest): number;
}>;

const standardStrategy: DeliveryStrategy = {
  feeVnd(request) {
    return 20_000
      + request.distanceKm * 1_000
      + (request.fragile ? 5_000 : 0);
  },
  etaDays(request) {
    return 2 + Math.ceil(request.distanceKm / 50);
  },
};

const expressStrategy: DeliveryStrategy = {
  feeVnd(request) {
    const extraDistanceFee = request.distanceKm <= 20
      ? 0
      : Math.ceil((request.distanceKm - 20) / 10) * 5_000;
    return 50_000
      + extraDistanceFee
      + (request.fragile ? 15_000 : 0);
  },
  etaDays(request) {
    return request.distanceKm <= 50 ? 1 : 2;
  },
};

const pickupStrategy: DeliveryStrategy = {
  feeVnd(_request) {
    return 0;
  },
  etaDays(_request) {
    return 0;
  },
};

// Registry nội bộ: một điểm chọn policy, không là API mở rộng public.
const strategies = new Map<DeliveryMode, DeliveryStrategy>([
  ["STANDARD", standardStrategy],
  ["EXPRESS", expressStrategy],
  ["PICKUP", pickupStrategy],
]);

function strategyFor(mode: DeliveryMode): DeliveryStrategy {
  const selected = strategies.get(mode);
  if (selected === undefined) {
    throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
  return selected;
}

export function deliveryFeeVnd(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  return strategyFor(mode).feeVnd(request);
}

export function deliveryEtaDays(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  return strategyFor(mode).etaDays(request);
}
~~~

**Điều đã cải thiện:** hai thuật toán của STANDARD được đặt gần nhau; hai thuật toán của EXPRESS cũng vậy. Nếu thêm một mode có hợp đồng thật, người viết tạo một Strategy và bổ sung vào bảng chọn; không phải sửa lại một loạt switch phân tán. Việc truy xuất **strategyFor** gom xử lý mode không hỗ trợ về một điểm.

**Điều giữ nguyên:** tên hai hàm public, tham số, kết quả, ngưỡng **20 km** và **50 km**, các biểu thức **Math.ceil**, phụ phí hàng dễ vỡ, nhánh PICKUP và cùng thông báo lỗi ở runtime. Các strategy không ghi state, không tạo I/O hay giữ request; **Map** là chi tiết private của module. Trong cả hai phiên bản, mỗi lời gọi tính phí hoặc ETA đều chọn mode trước khi đọc thuộc tính của request.

**Một lưu ý về chi phí:** với ba nhánh tĩnh, Strategy có thể dài hơn switch. Đây là lựa chọn cân nhắc khi nhiều phép toán cùng biến thiên theo mode và yêu cầu thường xuyên thêm/sửa chính sách. Nếu chỉ khác ba hằng số, bảng ánh xạ dữ liệu của mục 3 thường đủ.

### 4.4. Strategy không bắt buộc phải có registry động

Không cần bổ sung **registerStrategy(name, plugin)** công khai, reflection, dependency injection container hay hot-reload nếu không có consumer hoặc ràng buộc đòi hỏi. Trong ví dụ, **strategies** chỉ là bảng nội bộ chọn những biến thể được hỗ trợ. Đây không phải tuyên bố module có plugin API.

Nếu ứng dụng thật **đã** có consumer triển khai strategy riêng, hợp đồng public về constructor, registration, lifecycle, lỗi và thời điểm gọi phải được giữ. Không được dùng ví dụ đơn giản này để xóa extension point có người sử dụng.

## 5. Test để chứng minh không đổi hành vi

Có thể chạy cùng bộ **Vitest** với phiên bản trước và sau ở mục 4. Bộ test dùng kỳ vọng độc lập từ đặc tả, không chỉ so sánh hai implementation (vì cả hai có thể mắc cùng lỗi).

~~~ts
import { describe, expect, it } from "vitest";
import {
  deliveryFeeVnd,
  deliveryEtaDays,
  type DeliveryMode,
  type DeliveryRequest,
} from "./delivery";

describe("delivery mode public contract", () => {
  it("giữ phí và ETA của STANDARD", () => {
    const input: DeliveryRequest = Object.freeze({
      distanceKm: 20,
      fragile: true,
    });

    expect(deliveryFeeVnd("STANDARD", input)).toBe(45_000);
    expect(deliveryEtaDays("STANDARD", input)).toBe(3);
    expect(input).toEqual({ distanceKm: 20, fragile: true });
  });

  it("giữ ngưỡng EXPRESS ở 20 và 21 km", () => {
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 20,
      fragile: false,
    })).toBe(50_000);
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 21,
      fragile: false,
    })).toBe(55_000);
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 21,
      fragile: true,
    })).toBe(70_000);
  });

  it("giữ ngưỡng ETA EXPRESS ở 50 và 51 km", () => {
    const common = { fragile: false } as const;

    expect(deliveryEtaDays("EXPRESS", {
      ...common, distanceKm: 50,
    })).toBe(1);
    expect(deliveryEtaDays("EXPRESS", {
      ...common, distanceKm: 51,
    })).toBe(2);
    expect(deliveryFeeVnd("EXPRESS", {
      ...common, distanceKm: 50,
    })).toBe(65_000);
    expect(deliveryFeeVnd("EXPRESS", {
      ...common, distanceKm: 51,
    })).toBe(70_000);
  });

  it("PICKUP không tính phí hoặc thời gian vận chuyển", () => {
    const request = { distanceKm: 500, fragile: true };

    expect(deliveryFeeVnd("PICKUP", request)).toBe(0);
    expect(deliveryEtaDays("PICKUP", request)).toBe(0);
  });

  it("giữ hành vi khi khoảng cách là 0", () => {
    const request = { distanceKm: 0, fragile: false };

    expect(deliveryFeeVnd("STANDARD", request)).toBe(20_000);
    expect(deliveryEtaDays("STANDARD", request)).toBe(2);
    expect(deliveryFeeVnd("EXPRESS", request)).toBe(50_000);
    expect(deliveryEtaDays("EXPRESS", request)).toBe(1);
  });

  it("giữ lỗi với mode ngoài tập hỗ trợ ở runtime", () => {
    const unsupported = "DRONE" as DeliveryMode;
    const request = { distanceKm: 5, fragile: false };

    expect(() => deliveryFeeVnd(unsupported, request))
      .toThrow(new Error("UNSUPPORTED_DELIVERY_MODE"));
    expect(() => deliveryEtaDays(unsupported, request))
      .toThrow(new Error("UNSUPPORTED_DELIVERY_MODE"));
  });
});
~~~

**Vì sao test sát ranh giới?** Nếu refactoring vô ý đổi **distanceKm <= 20** thành **distanceKm < 20**, kết quả tại 20 km sẽ sai. Nếu lỡ sửa **Math.ceil** thành **Math.floor**, trường hợp 21 km phát hiện sai khác. Những test này có giá trị hơn việc chỉ chạy một ví dụ 100 km.

Với hệ thống thật có **side effect** hoặc callback, phải kiểm tra số lần gọi, thứ tự thực hiện, exception, rollback và tương thích với consumer. Test các hàm thuần trong ví dụ không chứng minh mọi thay đổi Strategy cho I/O là an toàn.

## 6. Đừng đổi hành vi chỉ vì bảng và Strategy trông gọn hơn

Refactoring bảo toàn hành vi đòi hỏi xem xét nhiều mặt hơn kết quả thông thường:

| Hợp đồng | Rủi ro khi gom điều kiện | Cách bảo vệ |
| --- | --- | --- |
| **Đầu vào hợp lệ** | Một strategy mới áp dụng validation khác hoặc tự thêm mặc định | Ghi miền đầu vào, test ranh giới, quản lý thay đổi validation riêng |
| **Kết quả** | Giá trị, nhãn, đơn vị, cách làm tròn hoặc điều kiện **>= / >** khác | Test kỳ vọng cụ thể từ nguồn đặc tả |
| **Default/fallback** | Bảng thiếu key trả undefined thay vì nhánh mặc định cũ | Test giá trị runtime không hỗ trợ nếu hợp đồng có yêu cầu |
| **Lỗi** | Bản mới ném ở constructor thay vì khi gọi method | Kiểm tra kiểu lỗi, thông điệp và thời điểm |
| **Thứ tự đánh giá** | Lookup làm vế điều kiện được đánh giá sớm hơn/muộn hơn | Test side effect, short-circuit và thứ tự gọi |
| **Tác dụng phụ** | Strategy bị gọi nhiều lần hoặc lệnh bị lặp khi chọn nhánh | Test số lần ghi DB, event, audit và cách retry |
| **State/lifecycle** | Từ đối tượng tạo mỗi lời gọi chuyển thành singleton mutable | Kiểm tra trạng thái dùng chung, tái nhập, async/concurrency |
| **API công khai** | Đổi từ tham số mode sang bắt caller truyền strategy | Giữ facade/adapter hoặc quản lý version/migration |
| **Serialization** | Mã enum/field được gửi đi biến thành tên class | Kiểm tra JSON, event schema và hợp đồng tích hợp |

### 6.1. Short-circuit và các phép gọi có tác dụng phụ

~~~ts
if (isAccountActive(accountId) && reserveQuota(accountId)) {
  enableFeature(accountId);
}
~~~

Trong JavaScript, **reserveQuota** chỉ được gọi nếu **isAccountActive** trả **true**. Khi trích điều kiện ra bảng/hàm, không được vô tình đánh giá **reserveQuota** trước, gọi cả hai vô điều kiện hoặc thực thi lại hai lần. Với biểu thức có I/O hoặc lỗi quan sát được, **thứ tự là một phần của hợp đồng**.

Nếu biểu thức chỉ sử dụng boolean đã được tính sẵn, việc thay đổi cách diễn đạt có thể an toàn hơn. Nhưng cũng phải xem hai biểu thức **có thật sự tương đương với mọi đầu vào thuộc miền hỗ trợ** hay không.

### 6.2. Đừng biến nhánh thiếu thành default vô điều kiện

~~~ts
switch (mode) {
  case "STANDARD": return 30_000;
  case "EXPRESS": return 60_000;
  default: throw new Error("UNSUPPORTED_DELIVERY_MODE");
}
~~~

Đổi thành **feeByMode[mode] || 30_000** có ít ký tự hơn nhưng làm **mode không hợp lệ** nhận giá STANDARD; đồng thời giá trị hợp lệ **0** cũng bị coi là falsy và thay thế. Toán tử **??** giữ **0** nhưng vẫn phải quyết định đúng chính sách cho key không tồn tại. Không được tự thay hợp đồng ném lỗi thành fallback.

### 6.3. TypeScript exhaustive check không thay validation runtime

**Record<DeliveryMode, T>** hoặc **satisfies Record<...>** có thể giúp compiler bắt thiếu key trong các literal khi tập mode được mở rộng. Tuy nhiên, một giá trị từ JSON hoặc JavaScript có thể là **"DRONE"** dù khai báo TypeScript chỉ cho ba mode. Tại biên dữ liệu không tin cậy, dùng parser/validator theo yêu cầu thật; trong refactoring, không được thay lỗi runtime hiện tại một cách vô tình.

## 7. Khi nào chỉ nên trích xuất điều kiện chung?

Có những nơi lặp lại **cùng predicate** nhưng hành vi tiếp theo khác nhau. Ví dụ:

~~~ts
// Luồng preview
if (subtotalVnd >= 500_000 && zone === "CITY") {
  // Hiển thị ưu đãi vận chuyển.
}

// Luồng checkout
if (subtotalVnd >= 500_000 && zone === "CITY") {
  // Áp dụng mức phí vận chuyển.
}
~~~

Nếu đã được xác minh đây là **cùng một chính sách**, có thể trích:

~~~ts
function isFreeCityShippingEligible(
  subtotalVnd: number,
  zone: "CITY" | "REMOTE"
): boolean {
  return subtotalVnd >= 500_000 && zone === "CITY";
}
~~~

Không cần tạo **FreeShippingStrategy** nếu không có biến thể thuật toán. Tuy nhiên, trích predicate chỉ đúng khi hai nơi có **cùng nguồn đặc tả và cùng lý do thay đổi**. Nếu một luồng dùng số tiền trước thuế và luồng kia dùng số tiền sau thuế, biểu thức giống nhau về ký tự vẫn có thể có ngữ nghĩa khác.

Tương tự, một **switch** ngắn chỉ kiểm tra loại đầu vào ở một ranh giới rõ ràng có thể được giữ nguyên. Mục đích là **giảm thay đổi phân tán và làm rõ trách nhiệm**, không phải triệt tiêu câu lệnh điều kiện.

## 8. Khi nào Strategy thực sự cải thiện thiết kế?

Strategy hợp lý hơn khi những điều sau cùng xuất hiện:

1. **Có trục biến thiên đã được xác nhận**: nhiều chế độ giao hàng, loại chính sách tính giá, bộ xuất dữ liệu hoặc thuật toán xác thực được hỗ trợ.
2. **Mỗi biến thể có hành vi riêng đáng kể** và có thể thay đổi độc lập, chứ không chỉ hai hằng số.
3. **Nhiều phép toán cùng phân nhánh trên trục đó**, làm thêm một biến thể cần sửa cùng lúc nhiều nơi.
4. Có thể xác định **hợp đồng chung** đủ rõ để mọi Strategy tuân theo.
5. Việc tách chiến lược giảm rủi ro hơn chi phí tạo interface, factory, registry, dependency và test bổ sung.

**Strategy không yêu cầu kế thừa.** Một interface và nhiều object literal/hàm có thể phù hợp với TypeScript. Nếu mỗi strategy cần state riêng và dependency khác nhau, class hoặc factory có thể hợp lý; nếu chúng thuần và không state, singleton object nội bộ có thể đơn giản hơn.

### Không ép hai chính sách độc lập vào một Strategy

Giả sử **RetailEligibility** và **PartnerEligibility** hôm nay đều kiểm tra **subtotal >= 500_000**, nhưng do hai bên khác nhau quản lý và có lịch thay đổi độc lập. Việc tạo **UnifiedEligibilityStrategy** chỉ vì biểu thức giống nhau có thể gây coupling. **Một chỗ sửa** chỉ là lợi ích khi các consumer phải thay đổi cùng nhau theo cùng một yêu cầu.

### Không dùng Strategy để che Long Method

Nếu một strategy dài hàng trăm dòng, trộn validate, gọi API, ghi DB và gửi thông báo, việc chuyển switch vào class mới chưa giải quyết vấn đề trách nhiệm. Có thể cần **Extract Function**, phân chia các bước và xác định ranh giới I/O. Đừng dùng Strategy để hợp thức hóa một **Large Class** theo biến thể mới.

## 9. Cách phát hiện điều kiện lặp lại trong codebase

### 9.1. Tìm theo trục phân nhánh, không chỉ theo cú pháp

Từ yêu cầu “thêm chế độ giao hàng”, tìm nơi đọc **DeliveryMode**, **shippingMode**, **deliveryType** và các literal **STANDARD**, **EXPRESS**, **PICKUP**. Một nơi có thể dùng **switch**; nơi khác dùng **if**; nơi khác đã chuyển sang một bảng hoặc một callback. Việc điều tra phải theo **khái niệm**, không chỉ chuỗi giống nhau.

Các lệnh tìm kiếm minh họa với **ripgrep**, không phải kết quả quét từ một repository thực tế:

~~~bash
rg -n "STANDARD|EXPRESS|PICKUP" src
rg -n "DeliveryMode|deliveryMode|shippingMode" src
rg -n "switch\s*\(|else if|case " src
~~~

Tìm kiếm này chỉ tạo ứng viên. Một **case "PAID"** trong báo cáo và một **case "PAID"** trong nghiệp vụ phát hành hóa đơn chưa chắc nên hợp nhất. Cần đọc caller và nguồn đặc tả.

### 9.2. Lập ma trận điều kiện và trách nhiệm

| Vị trí | Phân nhánh theo | Đầu ra/tác dụng | Nguồn quy tắc | Nguy cơ khi thêm biến thể |
| --- | --- | --- | --- | --- |
| **paymentLabel** | PaymentStatus | Nhãn | Chính sách trình bày | Quên nhãn mới |
| **paymentTone** | PaymentStatus | Màu | Cùng chính sách trình bày | Quên tông màu mới |
| **deliveryFeeVnd** | DeliveryMode | Số tiền | Chính sách phí vận chuyển | Quên thuật toán phí mới |
| **deliveryEtaDays** | DeliveryMode | Số ngày | Chính sách thời gian vận chuyển | Quên thuật toán ETA mới |
| **canRefund** | PaymentStatus | Quyền hoàn tiền | Quy tắc giao dịch riêng | Không mặc nhiên gộp cùng trình bày |

Hai hàng đầu có khả năng thành **bảng dữ liệu**. Hai hàng tiếp theo có thể thành **Strategy** nếu hành vi phát triển riêng và có cùng hợp đồng. **canRefund** dùng cùng enum nhưng có trách nhiệm khác; không bắt buộc phải phụ thuộc bảng trình bày.

### 9.3. Quan sát lịch sử thay đổi và lỗi sửa thiếu

Tìm những commit mỗi lần thêm loại mới đều phải sửa nhiều switch, lỗi phát sinh vì một nơi bị quên, hoặc thay đổi policy làm nhiều module cùng chỉnh. Đây là bằng chứng hỗ trợ rủi ro **Shotgun Surgery**.

Tuy nhiên, số file thay đổi cùng lúc không tự chứng minh có code smell: một tính năng xuyên tầng hợp lệ có thể cần sửa API, database, UI và test. Hãy kiểm tra **lý do thay đổi**, không tối ưu chỉ theo số file.

### 9.4. Công cụ phân tích chỉ có tính gợi ý

AST, linter, công cụ tìm duplicate branch hoặc clone detector có thể giúp phát hiện nhiều **switch** trên cùng discriminator. Nhưng công cụ không thể tự biết **hai điều kiện cùng hợp đồng hay chỉ có literal giống nhau**. Khi khác biệt liên quan quyền truy cập, tiền và trạng thái giao dịch, phải xác minh nguồn nghiệp vụ và ranh giới tin cậy.

## 10. Quy trình lựa chọn kỹ thuật

### Bước 1 — Mô tả rủi ro cần giải quyết

Viết “Khi thêm DeliveryMode, phải sửa hai hàm có cùng danh sách mode; có lần ETA bị quên”, thay vì chỉ “Có nhiều switch”.

### Bước 2 — Xác minh các biến thể và nguồn đặc tả

Liệt kê enum/literal, kiểu đầu vào, kết quả, các nhánh mặc định và người sở hữu nghiệp vụ. Phân biệt cùng một quy tắc với những chính sách chỉ tình cờ giống nhau.

### Bước 3 — Ghi đặc tả hành vi trước khi đổi

Với ví dụ vận chuyển: ghi công thức từng mode, ngưỡng 20/50 km, phụ phí fragile, fallback và mã lỗi. Tạo **bảng quyết định** và expected values độc lập từ yêu cầu. Không đoán rằng cùng code nghĩa là đúng.

### Bước 4 — Đặt các phương án cạnh nhau

| Bằng chứng hiện có | Hướng làm nhỏ nhất có thể phù hợp |
| --- | --- |
| Một nhánh độc lập, rõ và ít thay đổi | Giữ **if/switch** |
| Một điều kiện nghiệp vụ bị sao chép đúng nghĩa | **Extract Predicate** |
| Trục biến thiên chọn nhãn, màu, hệ số hoặc hằng số | **Lookup table / Record / Map** |
| Trục biến thiên chọn nhiều thuật toán độc lập theo biến thể | **Strategy**, có thể là object/hàm |
| Cùng hành vi thuộc về đối tượng đang sở hữu dữ liệu | Cân nhắc **Move Method** nếu không phá invariant |
| Framework công khai có subclass/hook được dùng | Giữ **polymorphism/adapter** và test hợp đồng |
| Không có chứng cứ về biến thể mới | Tránh tạo factory/plugin framework từ suy đoán |

### Bước 5 — Refactor từng phần và giữ đường tương thích

Có thể trích điều kiện/bảng riêng, sau đó thay từng caller và chạy baseline. Với API public, giữ tên hàm và kiểu dữ liệu ở biên, như ví dụ **deliveryFeeVnd** và **deliveryEtaDays**. Không buộc consumer tự tạo strategy nếu đó chưa phải hợp đồng.

### Bước 6 — Kiểm tra behavior, lỗi và integration

Chạy test tại các ngưỡng, test từng biến thể, giá trị lạ, exception và thứ tự side effect. Nếu strategy có dependency/state, test lifecycle và concurrency khi phù hợp.

### Bước 7 — Đánh giá sau thay đổi

Một biến thể mới giờ có bao nhiêu điểm phải sửa? Trách nhiệm đã rõ hơn chưa? Độ dài đường gọi, dependency và số test setup có tăng vô ích không? **Ít câu lệnh if không tự động đồng nghĩa thiết kế tốt hơn.**

## 11. Chỉ số hữu ích và giới hạn

| Chỉ số hoặc bằng chứng | Có thể hỗ trợ đánh giá | Giới hạn |
| --- | --- | --- |
| Số nơi phân nhánh theo cùng discriminator | Rủi ro sửa thiếu khi thêm loại mới | Có thể là nhiều chính sách độc lập |
| Số biến thể được hỗ trợ thực tế | Mức độ cần abstraction | Một biến thể vẫn có thể có hợp đồng mở rộng public |
| Lỗi bỏ sót một nhánh | Bằng chứng trực tiếp của thay đổi lan rộng | Không có lỗi được báo không chứng minh an toàn |
| Số nhánh có logic I/O khác nhau | Có thể cần Strategy hoặc tách trách nhiệm | Strategy không tự giải quyết transaction |
| Độ phức tạp và đường gọi | Chi phí hiểu, debug, test | Nhiều class hơn có thể làm khó đọc |
| Số file cần sửa khi thêm mode | Đo tính phân tán của trục biến thiên | Tính năng xuyên tầng hợp lệ vẫn cần sửa nhiều file |
| Test ranh giới và mutation coverage | Mức độ bảo vệ điều kiện **< / <= / > / >=** | Coverage không chứng minh yêu cầu đã đúng |
| Thời gian review một thay đổi tương đương | Khả năng bảo trì thực tế | Bị ảnh hưởng bởi người làm và độ khó yêu cầu |

Đo trước/sau phải xét **cùng loại yêu cầu** và phạm vi hỗ trợ, không lấy tổng số class hoặc tổng số dòng làm tiêu chí duy nhất.

## 12. Liên hệ với các code smell khác

| Code smell | Liên hệ với điều kiện lặp lại | Cần thận trọng |
| --- | --- | --- |
| **Long Method** | Một hàm chứa nhiều switch/if lồng nhau và nhiều bước xử lý | Tách đúng trách nhiệm; không chỉ đưa khối dài vào một strategy |
| **Large Class** | Một lớp làm formatter, pricing, notification cho tất cả loại | Chiến lược theo trục biến thiên có thể giảm trách nhiệm, nhưng tránh **GodRegistry** |
| **Duplicate Code** | Điều kiện hoặc thuật toán bị viết lại trong nhiều method | Chỉ trích xuất phần có cùng hợp đồng, không gom những chính sách độc lập |
| **Feature Envy** | Nhánh trong service liên tục đọc nhiều field của entity khác | Cân nhắc Move Method hoặc đưa logic gần nơi sở hữu invariant |
| **Shotgun Surgery** | Thêm một loại mới phải cập nhật các switch ở nhiều nơi | Strategy/bảng có thể tập trung thay đổi nếu biến thể cùng một trục |

Ví dụ, thay một **switch** bằng một **StrategyFactoryRegistryManager** chứa nhiều nhánh và cờ có thể chỉ chuyển **Large Class** sang một dạng khác. Hãy xét lý do thay đổi và quyền sở hữu mỗi quy tắc.

## 13. Sai lầm thường gặp

**Thay mọi if bằng map.** Có những điều kiện là kiểm tra tiền điều kiện, bảo mật, fallback hoặc workflow theo thời gian. Một bảng tra cứu đơn thuần không thể thay thế những ràng buộc đó.

**Tạo một class cho mỗi hằng số.** Nhãn và màu cho ba trạng thái thường phù hợp với bảng dữ liệu; ba class rỗng chỉ làm việc đọc mã tốn thêm bước.

**Đổi lỗi thành default.** Map lookup trả undefined không đồng nghĩa được phép tự chọn STANDARD; phải giữ hợp đồng cho mode ngoài miền.

**Tự thêm một trục biến thiên chưa có nhu cầu.** Tạo plugin loader, registration API và nhiều tầng factory khi production chỉ có một biến thể nội bộ có thể gây **Premature Generalization**.

**Nhầm cùng enum với cùng trách nhiệm.** Hiển thị trạng thái và quyền hoàn tiền đều kiểm tra PaymentStatus nhưng không nhất thiết thuộc cùng policy hoặc nên hợp nhất.

**Bỏ sót thứ tự đánh giá và side effect.** Một bảng chứa callback hoặc strategy có thể làm thay thời điểm thực thi, số lần gọi, retry, exception.

**Chuyển từ per-request sang singleton mutable.** Một strategy có state của đơn hàng được dùng chung giữa request có thể làm rò dữ liệu hoặc gây lỗi xen kẽ.

**Không kiểm tra trường hợp biên.** Thay **<= 20** thành **< 20**, hoặc **Math.ceil** thành **Math.floor**, có thể không bị phát hiện nếu test chỉ dùng trường hợp phổ biến.

**Cho rằng TypeScript đã loại trừ mọi key lạ lúc chạy.** Type không thay validation cho JSON, cấu hình, JavaScript hoặc dữ liệu lịch sử.

**Trộn refactoring với đổi chính sách.** Nếu EXPRESS thay cách tính phí, hãy đặc tả và test như một thay đổi nghiệp vụ, thay vì giấu trong PR “dọn repeated conditionals”.

## 14. Tình huống luyện tập

### Tình huống A — Trạng thái và giao diện

Ba component cùng dùng switch theo **"PENDING"**, **"SUCCESS"**, **"ERROR"** để chọn icon, màu và nhãn. Không có lời gọi mạng hoặc logic khác trong các nhánh.

**Câu hỏi:** Bảng ánh xạ hay Strategy phù hợp hơn? Cần giữ những gì?

**Gợi ý:** Thử một bảng theo trạng thái chứa icon, màu và nhãn. Giữ fallback hoặc hành vi ném lỗi hiện có, kiểm tra đủ key và test các trạng thái. Nếu component có thêm trách nhiệm khác nhau, đừng cho mọi logic vào bảng.

### Tình huống B — Hai cách tính thưởng

**SalaryService** có nhiều hàm cùng switch theo **FULL_TIME**, **PART_TIME**, **CONTRACTOR**. Mỗi loại có quy tắc tính thưởng, phụ cấp và thuế khác nhau, được HR thay đổi theo hợp đồng riêng.

**Câu hỏi:** Có nên dùng Strategy không? Nêu bằng chứng quyết định.

**Gợi ý:** Cân nhắc Strategy cho các nhóm hành vi có cùng hợp đồng và thay đổi theo loại lao động; nhưng phải kiểm tra ranh giới pháp lý/thuế, thời điểm áp dụng chính sách, nguồn quy định và liệu một interface chung có phù hợp không. Tránh gom nhầm hai quy tắc độc lập hoặc thay kết quả làm tròn.

### Tình huống C — Hai điều kiện giống nhau nhưng khác dữ liệu đầu vào

Một controller kiểm tra **amount >= 1_000_000** trên giá **trước thuế**; một job khác kiểm tra trên giá **sau thuế**. Nhóm muốn tạo **isHighValueOrder(amount)** để xóa trùng lặp.

**Câu hỏi:** Có đủ bằng chứng hai điều kiện là cùng một chính sách không?

**Gợi ý:** Chưa. Phải xác minh nguồn đặc tả và loại số tiền được đo. Một predicate chung có thể che khác biệt quan trọng; chỉ trích xuất nếu thực sự cùng ý nghĩa, đồng thời làm rõ đơn vị và loại amount.

### Tình huống D — Bảng tra cứu vô tình nuốt lỗi

Code cũ ném **UNSUPPORTED_MODE** với mode lạ. Code mới dùng **feeByMode[mode] || 0**. Một mode hợp lệ có phí 0 và một mode không hỗ trợ cũng ra 0.

**Câu hỏi:** Hai lỗi tiềm ẩn là gì?

**Gợi ý:** Key không tồn tại bị chuyển thành giá trị mặc định thay vì ném lỗi; và toán tử **||** coi giá trị **0** là falsy. Sửa theo hợp đồng: kiểm tra key và giữ lỗi, không chỉ đổi sang **??** mà bỏ qua yêu cầu về mode lạ.

### Tình huống E — Strategy có trạng thái request

Ứng dụng tạo một singleton **DiscountStrategy** có field **currentCustomerId**. Hai request thay field này trước khi tính ưu đãi.

**Câu hỏi:** Đã xử lý Repeated Conditionals nhưng có tạo smell mới không?

**Gợi ý:** Có thể. Đây là shared mutable state/global data ẩn trong strategy. Cần đưa customerId vào tham số, chọn vòng đời instance đúng hoặc bảo vệ state theo hợp đồng. Strategy giúp tổ chức hành vi nhưng không tự bảo đảm concurrency.

### Tình huống F — Chỉ một switch nhỏ

Một hàm nội bộ:

~~~ts
function isVisible(role: "ADMIN" | "GUEST"): boolean {
  return role === "ADMIN";
}
~~~

Reviewer yêu cầu hai class **AdminVisibilityStrategy** và **GuestVisibilityStrategy** để “theo design pattern”.

**Câu hỏi:** Có cần đổi không?

**Gợi ý:** Chưa có bằng chứng. Một predicate ngắn, rõ và có hợp đồng đơn giản thường tốt hơn thêm interface/factory/class. Chỉ đánh giá lại nếu xuất hiện các quy tắc độc lập, nhiều phép toán lặp cùng trục hoặc một điểm mở rộng có consumer thật.

## 15. Checklist khi review chuyển điều kiện sang map hoặc Strategy

1. **Dấu hiệu:** Có cùng discriminator xuất hiện ở nhiều nơi hay chỉ là một điều kiện đơn giản?
2. **Ngữ nghĩa:** Các nhánh cùng nguồn đặc tả và lý do thay đổi không?
3. **Loại biến thiên:** Chỉ là giá trị dữ liệu hay thuật toán, dependency, side effect riêng?
4. **Lựa chọn tối thiểu:** Giữ switch, Extract Predicate, lookup table hay Strategy có chi phí phù hợp nhất?
5. **Miền đầu vào:** Các key/mode hợp lệ và giá trị ngoài miền được xử lý thế nào?
6. **Ngưỡng:** **>**, **>=**, cách làm tròn, đơn vị và mặc định có giữ đúng không?
7. **Hành vi:** Lỗi, số lần gọi, thứ tự side effect và callback có được giữ?
8. **State:** Strategy có bị chia sẻ sai vòng đời hoặc giữ dữ liệu request trong singleton không?
9. **API:** Caller public có phải đổi chữ ký hay cần một facade/adapter chuyển tiếp?
10. **Kiểm chứng:** Có test từ hợp đồng độc lập, test biên và integration test khi cần?
11. **Coupling:** Có tạo registry, GodContext, factory hoặc class trung gian vượt nhu cầu thật không?
12. **Lợi ích:** Thêm một biến thể sau refactor có ít rủi ro sửa thiếu và trách nhiệm rõ hơn không?

## Ghi nhớ

- **Repeated Conditionals là dấu hiệu để điều tra thay đổi phân tán**, không phải quy tắc cấm sử dụng **if/else** hoặc **switch**.
- **Bảng ánh xạ** phù hợp khi tập biến thể chủ yếu chọn **dữ liệu tĩnh**; **Strategy** phù hợp hơn khi mỗi biến thể sở hữu **hành vi/thuật toán** thay đổi độc lập.
- **Có thể dùng Map để chọn Strategy**, nhưng không nên tạo framework plugin hoặc class vô ích nếu chưa có ràng buộc và nhu cầu thực.
- **Giữ hợp đồng khi refactoring:** giá trị, ngưỡng, nhánh mặc định, lỗi, thời điểm và số lần gọi, side effect, API và trạng thái.
- **Đánh giá bằng ngữ cảnh, test và chỉ số bảo trì**: một switch rõ ràng có thể tốt hơn nhiều lớp, còn một Strategy đúng ranh giới có thể tránh Shotgun Surgery khi số biến thể tăng.
