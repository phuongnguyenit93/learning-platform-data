# Nhận diện trường chỉ có ý nghĩa trong một số giai đoạn (Temporary Field)

Một lớp được tạo để biểu diễn đối tượng hoặc thực hiện một trách nhiệm, nhưng có vài thuộc tính chỉ mang giá trị trong lúc chạy một thao tác cụ thể. Trước khi thao tác bắt đầu, chúng là **null**; trong lúc xử lý, chúng được gán tạm; sau khi kết thúc, chúng lại bị xóa. Các phương thức nội bộ phải ngầm hiểu **“chỉ được gọi sau khi trường A đã khởi tạo nhưng trước khi trường B bị xóa”**. Đây là dấu hiệu thường gặp của **Temporary Field** — *trường tạm thời*.

Vấn đề không phải một biến được dùng trong thời gian ngắn. **Biến cục bộ** sinh ra để giữ dữ liệu trong một lần gọi thường là thiết kế tốt. Mùi mã xuất hiện khi **trạng thái vốn chỉ thuộc một lần thực thi lại bị nâng thành field có vòng đời bằng cả đối tượng**, khiến lớp có nhiều trạng thái một phần, điều kiện ngầm và phụ thuộc thứ tự gọi.

Bài học thuộc chương **Trường tạm thời** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là chẩn đoán rủi ro trách nhiệm và bảo trì bằng ngữ cảnh, test và chỉ số, rồi cân nhắc refactoring tương xứng. Temporary Field có thể liên quan đến **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, nhưng không phải mọi field tùy chọn hoặc field được gán muộn đều cần xóa.

## 1. Temporary Field khác với biến tạm và trạng thái hợp lệ ra sao?

Giả sử một lớp **ReportGenerator** có ba field: **currentReportId**, **currentRows**, **currentFormat**. Chúng chỉ được gán khi **generate()** chạy, còn ngoài thời gian đó không có ý nghĩa. Một method **renderRows()** có thể đọc các field ấy dù không nhận tham số nào. Để hiểu method này, người đọc phải biết **trạng thái lịch sử của instance**, chứ không thể chỉ nhìn chữ ký.

| Khái niệm | Vòng đời và chủ sở hữu | Có thể là code smell khi nào? |
| --- | --- | --- |
| **Local temporary variable** | Chỉ tồn tại trong phạm vi lời gọi hoặc block | Bản thân thời gian sống ngắn không phải smell; tên khó hiểu hoặc tái sử dụng cho nhiều ý nghĩa có thể là vấn đề khác |
| **Temporary Field** | Thuộc instance nhưng chỉ có ý nghĩa ở một số bước của một thao tác | Nhiều method phụ thuộc ngầm vào việc field đã được thiết lập, phải reset hoặc dễ dùng dữ liệu từ lần gọi trước |
| **Optional field hợp lệ** | Có thể không có giá trị theo miền nghiệp vụ | Không phải smell nếu sự vắng mặt có ý nghĩa rõ và mọi thao tác xử lý đúng |
| **State machine có chủ đích** | Trạng thái thay đổi theo các pha được đặc tả | Có thể hợp lý nếu các chuyển trạng thái và bất biến được bảo vệ; rủi ro nếu chỉ dựa vào null và thứ tự gọi mơ hồ |
| **Lazy cache hoặc memoized field** | Giá trị được tính khi cần và tái sử dụng theo vòng đời xác định | Cần xét invalidation, concurrency và cache có thực sự cần không |
| **Request/job context** | Dữ liệu chỉ thuộc một request hoặc lần chạy | Dễ thành smell nếu lưu trong singleton hoặc object sống lâu hơn request |

Hai câu hỏi nền tảng là:

1. **Trường này đại diện cho một thuộc tính bền vững của đối tượng, hay chỉ là biến trung gian của một phép tính?**
2. **Caller và các method có quyền giả định trường tồn tại ở những thời điểm nào? Điều đó có được thể hiện và bảo vệ rõ ràng không?**

Một field **completedAt: Date | null** của đơn hàng có thể hợp lệ vì đơn chưa hoàn tất thì chưa có thời điểm hoàn tất. Trái lại, **currentOrderForCalculation: Order | null** được gán rồi xóa mỗi lần tính giá thường đáng điều tra: nó có thực sự thuộc về đối tượng dài hạn hay nên là tham số của phép tính?

## 2. Cách Temporary Field hình thành

Đây là một quá trình thường gặp trong code legacy:

1. Ban đầu, một hàm dài xử lý toàn bộ báo cáo với các biến cục bộ.
2. Người phát triển trích các đoạn thành method để giảm **Long Method**.
3. Để tránh truyền nhiều tham số, các biến trung gian được chuyển thành **field của lớp**.
4. Các method mới đọc/ghi field mà không nhận dữ liệu cần thiết trong chữ ký.
5. Vì field không tồn tại ở mọi thời điểm, code thêm **null check**, **isInitialized** hoặc comment nhắc thứ tự gọi.
6. Khi lớp được tái sử dụng, callback xuất hiện hoặc xử lý chuyển sang bất đồng bộ, các field dùng chung trở thành nguồn lỗi khó tái hiện.

Ví dụ phác thảo:

~~~ts
class PriceCalculation {
  private currentSubtotal: number | null = null;
  private currentDiscount: number | null = null;

  prepare(subtotal: number, discount: number): void {
    this.currentSubtotal = subtotal;
    this.currentDiscount = discount;
  }

  total(): number {
    if (
      this.currentSubtotal === null ||
      this.currentDiscount === null
    ) {
      throw new Error("CALL_PREPARE_FIRST");
    }
    return this.currentSubtotal - this.currentDiscount;
  }
}
~~~

Nếu lớp này được tạo ra chỉ để tính một tổng tiền, hai field có thể chỉ là dữ liệu của **một phép tính** được giữ ở phạm vi quá rộng. API buộc caller gọi **prepare()** rồi mới gọi **total()** — một dạng *temporal coupling* (phụ thuộc thứ tự thao tác). Khi cùng instance được dùng lại, người gọi có thể quên **prepare()** và nhận kết quả của lần trước.

Tuy nhiên, nếu đặc tả thực sự định nghĩa một **phiên tính toán có vòng đời prepare → calculate → finalize**, cấu trúc theo pha có thể là chủ đích. Khi đó nên diễn đạt trạng thái bằng API, kiểu và bất biến rõ ràng thay vì chỉ xem mọi field nullable là lỗi.

## 3. Những dấu hiệu cần tìm trong một lớp

| Dấu hiệu | Giả thuyết có thể kiểm chứng | Điều cần xem tiếp |
| --- | --- | --- |
| Field khởi tạo **null** rồi chỉ gán trong một method | Giá trị có thể là biến cục bộ của method | Có method khác cần chia sẻ trong cùng lần gọi không? |
| Field được gán đầu thao tác và reset trong **finally** | Field có vòng đời ngắn hơn instance | Có thể truyền dữ liệu giữa các helper bằng tham số hoặc context cục bộ không? |
| Nhiều method bắt đầu bằng **if (field === null) throw ...** | Thứ tự gọi đang là tiền điều kiện ngầm | Có state machine/contract chủ đích hay chỉ là workaround? |
| Field **currentX** hoặc **temporaryY** thay đổi theo từng request | Dữ liệu của request có thể bị lưu trong service dùng chung | Kiểm tra DI scope, callback, Promise, test concurrent |
| Method dùng field mà chữ ký không có dữ liệu đầu vào | Hidden dependency giữa các method | Xác định ai ghi field và đường gọi hợp lệ |
| Field vẫn giữ giá trị sau lỗi | Dữ liệu từ lần chạy trước có thể rò sang lần sau | Test failure path và trạng thái sau exception |
| Một class có nhiều cờ **prepared**, **loaded**, **rendered** | Có nhiều pha hoặc bất biến chưa được mô hình hóa | Vẽ state transition và xem có trạng thái không hợp lệ không |
| Test chỉ xanh theo một thứ tự | Instance mang trạng thái giữa các test | Kiểm tra reuse, cleanup và test isolation |
| Cùng một nhóm field luôn được gán và đọc cùng nhau | Có thể cần **Extract Class / Method Object** theo phiên thao tác | Nhóm đó có thật sự một trách nhiệm, hay đang tạo “túi dữ liệu”? |

**Tên không phải bằng chứng.** Một field đặt tên **temp** có thể thực sự được dùng cho một state máy trạng thái; một field tên **orderContext** có thể vẫn là dữ liệu tạm bị chia sẻ sai. Hãy đối chiếu đường đọc/ghi và vòng đời thực tế.

## 4. Vẽ vòng đời và bất biến thay vì chỉ đếm field null

Với một lớp tạo nhãn vận chuyển, có thể quan sát:

~~~text
          Instance được tạo
                  |
                  v
       idle: orderId = null
             routeCode = null
             buffer = null
                  |
           generate(request)
                  |
                  v
       building: ba field được gán
                  |
           appendHeader()
           appendRouting()
                  |
          +-------+-------+
          |               |
       thành công       exception
          |               |
          +-------+-------+
                  |
             finally/reset
                  |
                  v
                idle
~~~

Các bất biến ngầm có thể là:

- Trong pha **idle**, cả ba field phải bằng **null**.
- Trong pha **building**, cả ba field phải có giá trị hợp lệ.
- **appendHeader()** và **appendRouting()** chỉ được chạy ở pha building.
- Mọi đường thành công **và lỗi** đều phải đưa instance về idle.
- Không có hai lần **generate()** cùng sử dụng một bộ field trên một instance.

Nếu các bất biến này chỉ tồn tại trong suy nghĩ của người viết code, lớp có thể dễ sai khi thêm callback, override, asynchronous step hoặc cơ chế tái sử dụng.

**Công cụ thực hành:** lập bảng cho từng field: *khởi tạo ở đâu, được ghi ở đâu, ai đọc, lúc nào reset, liệu có thoát ra ngoài, instance sống bao lâu*. Một field chỉ có ý nghĩa trong một hành động đơn lẻ là ứng viên để đưa về phạm vi của hành động ấy.

## 5. Ví dụ xuyên suốt: tạo nhãn vận chuyển với field tạm

Ví dụ dùng TypeScript. Một đối tượng **ShippingLabelGenerator** được tạo một lần và có thể được gọi **generate(request)** nhiều lần theo thứ tự. Một lập trình viên tách các bước định dạng thành helper, nhưng đưa biến tạm của lần tạo nhãn vào field.

### 5.1. Hợp đồng hiện có của ví dụ

Để xác định refactoring an toàn, ta giả định:

1. **ShippingLabelGenerator** có constructor không tham số và phương thức public **generate(request): string** chạy **đồng bộ**.
2. **LabelRequest** là object dữ liệu thông thường, không có getter/Proxy gây tác dụng phụ; gồm **orderId: string**, **zone: "CITY" | "REMOTE"**, **express: boolean**.
3. **orderId** không được là chuỗi rỗng. Nếu rỗng, phương thức ném **RangeError("INVALID_ORDER_ID")** trước khi tạo nhãn; không tự trim hoặc thay quy tắc hợp lệ.
4. Nhãn gồm ba dòng, đúng thứ tự: **ORDER:** theo sau bởi orderId, **ZONE:C** hoặc **ZONE:R**, **SERVICE:E** hoặc **SERVICE:S**, nối nhau bằng ký tự xuống dòng **\n**.
5. Phương thức không làm thay đổi request, không ghi I/O và không giữ kết quả hay state theo lần tạo nhãn để caller đọc.
6. Cùng instance có thể được gọi nhiều lần **tuần tự**, mỗi lần phải chỉ dùng request tương ứng.
7. Các helper và field nội bộ không phải API công khai, không được reflection hoặc plugin sử dụng; không có caller hợp lệ cố ý gọi helper ở pha chưa khởi tạo.

Đây là **hợp đồng minh họa**, không phải định dạng nhãn của một hãng vận chuyển thật. Nếu thực tế có callback, subclass được hỗ trợ, state identity, async processing hoặc framework phản chiếu tên field, cần đánh giá thêm trước khi chuyển các field thành biến cục bộ.

### 5.2. Trước: các field chỉ tồn tại để phục vụ generate()

~~~ts
export type LabelRequest = Readonly<{
  orderId: string;
  zone: "CITY" | "REMOTE";
  express: boolean;
}>;

export class ShippingLabelGenerator {
  private activeOrderId: string | null = null;
  private activeRouteCode: "C" | "R" | null = null;
  private lineBuffer: string[] | null = null;

  generate(request: LabelRequest): string {
    if (request.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    this.activeOrderId = request.orderId;
    this.activeRouteCode = request.zone === "CITY" ? "C" : "R";
    this.lineBuffer = [];

    try {
      this.appendHeader();
      this.appendRouting(request.express);
      return this.lineBuffer.join("\n");
    } finally {
      this.activeOrderId = null;
      this.activeRouteCode = null;
      this.lineBuffer = null;
    }
  }

  private appendHeader(): void {
    if (this.activeOrderId === null || this.lineBuffer === null) {
      throw new Error("LABEL_CONTEXT_MISSING");
    }
    this.lineBuffer.push("ORDER:" + this.activeOrderId);
  }

  private appendRouting(express: boolean): void {
    if (this.activeRouteCode === null || this.lineBuffer === null) {
      throw new Error("LABEL_CONTEXT_MISSING");
    }
    this.lineBuffer.push("ZONE:" + this.activeRouteCode);
    this.lineBuffer.push("SERVICE:" + (express ? "E" : "S"));
  }
}
~~~

**Điểm cần chẩn đoán:**

- Ba field chỉ có giá trị trong khoảng **generate()** bắt đầu đến lúc **finally** kết thúc. Ngoài khoảng đó, chúng đều **null**.
- Các method private đọc field thay vì nhận đúng dữ liệu cần cho mình, dẫn đến phụ thuộc vào thứ tự.
- **LABEL_CONTEXT_MISSING** là lỗi nội bộ cho trạng thái không được phép; nó không phát sinh từ các caller public hợp lệ theo hợp đồng giả định.
- **finally** là biện pháp cleanup hợp lý để tránh giữ dữ liệu cũ khi có exception, nhưng bản thân nhu cầu cleanup cũng cho thấy dữ liệu có thể đang sống ở phạm vi quá rộng.
- Nếu về sau **appendHeader()** được đổi thành async, hoặc thêm hook/callback có thể gọi **generate()** lồng nhau, các field thuộc instance có nguy cơ bị chồng lấn.

**Không suy rằng phiên bản này nhất định sai ở production.** Trong hợp đồng đồng bộ, tuần tự đã nêu, nó có thể cho kết quả đúng. Code smell là tín hiệu về **rủi ro thiết kế và chi phí bảo trì** khi phát triển tính năng tiếp theo.

### 5.3. Sau: đưa dữ liệu tạm về phạm vi lời gọi

Giữ nguyên kiểu public và class **ShippingLabelGenerator**, chỉ thay cách tổ chức triển khai:

~~~ts
export type LabelRequest = Readonly<{
  orderId: string;
  zone: "CITY" | "REMOTE";
  express: boolean;
}>;

export class ShippingLabelGenerator {
  generate(request: LabelRequest): string {
    if (request.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    const orderId = request.orderId;
    const routeCode = request.zone === "CITY" ? "C" : "R";
    const express = request.express;

    const lines = [
      "ORDER:" + orderId,
      "ZONE:" + routeCode,
      "SERVICE:" + (express ? "E" : "S"),
    ];

    return lines.join("\n");
  }
}
~~~

Ở đây, **orderId**, **routeCode**, **express** và **lines** là dữ liệu của **một lần generate()**. Chúng không còn là state của cả đối tượng. Không cần cờ **initialized**, không cần **finally** để reset các field đã không còn tồn tại, và không có helper phải giả định một thứ tự khởi tạo ngầm.

**Hành vi công khai được giữ theo hợp đồng mục 5.1:** tên class, chữ ký, validation, ba dòng kết quả, thứ tự, ký tự xuống dòng và khả năng tái sử dụng instance tuần tự. Các field private đã biến mất vì không có consumer hợp lệ phụ thuộc vào chúng.

Với class thực tế lớn hơn, không nhất thiết gộp tất cả thành một method. Có thể giữ helper **thuần** và truyền dữ liệu qua tham số hoặc tạo một đối tượng phục vụ **một lần chạy**. Điều cần tránh là đẩy dữ liệu tạm ra phạm vi rộng hơn nhu cầu.

### 5.4. Test bảo vệ hợp đồng caller

Ví dụ Vitest sau được thiết kế để chạy cho **mỗi phiên bản thay thế nhau**; không đưa hai class cùng tên vào một module:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingLabelGenerator,
  type LabelRequest,
} from "./shipping-label";

describe("ShippingLabelGenerator public contract", () => {
  it("giữ đúng ba dòng và thứ tự cho nhãn CITY tiêu chuẩn", () => {
    const generator = new ShippingLabelGenerator();
    const request: LabelRequest = Object.freeze({
      orderId: "ORD-1",
      zone: "CITY",
      express: false,
    });

    expect(generator.generate(request))
      .toBe("ORDER:ORD-1\nZONE:C\nSERVICE:S");
    expect(request.orderId).toBe("ORD-1");
  });

  it("tạo nhãn REMOTE express và không giữ dữ liệu cũ", () => {
    const generator = new ShippingLabelGenerator();
    const first = generator.generate({
      orderId: "ORD-2",
      zone: "REMOTE",
      express: true,
    });
    const second = generator.generate({
      orderId: "ORD-3",
      zone: "CITY",
      express: false,
    });

    expect(first).toBe("ORDER:ORD-2\nZONE:R\nSERVICE:E");
    expect(second).toBe("ORDER:ORD-3\nZONE:C\nSERVICE:S");
    expect(generator.generate({
      orderId: "ORD-2",
      zone: "REMOTE",
      express: true,
    })).toBe(first);
  });

  it("giữ ngoại lệ cho orderId rỗng và vẫn dùng lại được", () => {
    const generator = new ShippingLabelGenerator();

    expect(() => generator.generate({
      orderId: "",
      zone: "CITY",
      express: false,
    })).toThrow(new RangeError("INVALID_ORDER_ID"));

    expect(generator.generate({
      orderId: "ORD-4",
      zone: "REMOTE",
      express: false,
    })).toBe("ORDER:ORD-4\nZONE:R\nSERVICE:S");
  });

  it("không trim hoặc tự biến đổi orderId ngoài hợp đồng", () => {
    const generator = new ShippingLabelGenerator();
    expect(generator.generate({
      orderId: " ORD-5 ",
      zone: "CITY",
      express: true,
    })).toBe("ORDER: ORD-5 \nZONE:C\nSERVICE:E");
  });
});
~~~

Test dùng **kết quả cụ thể từ hợp đồng**, không chỉ so hai phiên bản với nhau; nếu cả hai cùng thay đổi sai cách định dạng, so sánh hai kết quả có thể vẫn xanh. Test về **orderId** chứa khoảng trắng làm rõ rằng việc tự trim không thuộc refactoring này. Nếu nghiệp vụ muốn loại bỏ khoảng trắng, cần đặc tả và test riêng như một thay đổi hành vi.

**Giới hạn:** bộ test này xác minh các trường hợp đại diện của API đồng bộ và tuần tự, không chứng minh an toàn cho mọi kiểu object runtime hoặc tình huống tái nhập bất kỳ. Bài không khẳng định đã chạy test trên dự án thực tế.

## 6. Temporary Field gây phụ thuộc thời gian như thế nào?

Một method không nhận tham số nhưng lại đọc **activeOrderId** có đầu vào thực tế là **trạng thái của instance tại thời điểm gọi**. Đây là **hidden dependency**: yêu cầu khởi tạo field không xuất hiện trong chữ ký method.

Với ví dụ trước, có thể liệt kê các trạng thái:

| activeOrderId | activeRouteCode | lineBuffer | Ý nghĩa |
| --- | --- | --- | --- |
| null | null | null | Idle — hợp lệ |
| string | "C" hoặc "R" | string[] | Building — hợp lệ trong khoảng xử lý |
| string | null | string[] | Trạng thái chỉ được phép xuất hiện thoáng qua khi khởi tạo, không nên để helper quan sát |
| null | "C" hoặc "R" | string[] | Trạng thái bất nhất |
| string | "C" hoặc "R" | null | Trạng thái bất nhất |

Vì có ba field nullable độc lập, một phép nhìn đơn giản vào các trạng thái tồn tại có tới **2³ = 8 tổ hợp có/không có giá trị**; hầu hết không mang nghĩa hợp lệ. Con số này chỉ là mô hình minh họa, không phải phép đo độ phức tạp của toàn chương trình. Trường hợp **boolean**, số giá trị thực của mỗi field và bất biến có thể làm số trạng thái khác đi rất nhiều.

Khi thêm một field thứ tư chỉ cần ở một pha, số tổ hợp presence/absence có thể tăng, khiến code ngày càng nhiều kiểm tra và đường lỗi. Một **local variable** được tạo trong phạm vi đang xử lý sẽ không tồn tại khi pha đó kết thúc, giảm số trạng thái mà các method khác có thể nhìn thấy.

### 6.1. Phân biệt kiểm tra null hợp lệ với kiểm tra che vấn đề

~~~ts
// Có thể hợp lệ: nghiệp vụ cho phép chưa có ngày hoàn thành.
type Task = Readonly<{
  completedAt: Date | null;
}>;
~~~

Sự thiếu vắng **completedAt** là một **trạng thái miền nghiệp vụ** có ý nghĩa. Ngược lại, một field **currentTaskForRender: Task | null** chỉ được gán trước **render()** và reset ngay sau đó thường phản ánh **vòng đời của thuật toán**, không phải trạng thái của task.

Không dùng số lượng **null** làm tiêu chí duy nhất; cần xác định **ý nghĩa của null** và **ai sở hữu sự chuyển trạng thái**.

## 7. Khi nào nên giữ field theo giai đoạn?

Có những hệ thống thực sự có nhiều pha hoặc state dài hơn một lần gọi:

| Tình huống | Vì sao field có thể hợp lệ? | Hợp đồng và rủi ro cần kiểm tra |
| --- | --- | --- |
| **Job state machine** với các pha queued/running/completed | Trạng thái phản ánh tiến trình được quan sát từ bên ngoài | Transition hợp lệ, retry, crash recovery, persistence |
| **Streaming parser** | Cần giữ buffer và vị trí giữa nhiều chunk đầu vào | Partial input, lỗi parse, reset, thread safety |
| **Builder** có chủ đích | Caller tích lũy dữ liệu qua nhiều lời gọi trước khi **build()** | Tài liệu về vòng đời, validation, reuse và idempotency |
| **Lazy cache** | Kết quả được tính muộn và tái sử dụng trong nhiều lần gọi | Invalidation, phiên bản dữ liệu, đồng thời và stale values |
| **UI component state** | Trạng thái hiển thị thay đổi theo tương tác và được framework quản lý | Lifecycle, stale closure, nguồn sự thật |
| **Protocol session** | Trạng thái handshake/đàm phán kéo dài qua nhiều message | Chuyển pha, timeout, bảo mật, xử lý lỗi |
| **ORM/framework transient field** | Field được đánh dấu không lưu xuống database, nhưng vẫn có tác dụng lúc chạy | Ý nghĩa annotation không đồng nghĩa code smell Temporary Field |

Trong các trường hợp này, hãy làm **pha và bất biến thành khái niệm có tên**. Ví dụ, dùng **state: "queued" | "running" | "completed"** và các phương thức chuyển pha có kiểm tra, hoặc tách các kiểu **Unprepared/Prepared** nếu ngôn ngữ và API phù hợp.

Không nên chuyển mọi dữ liệu sang local nếu consumer thực sự cần quan sát tiến trình giữa các lời gọi hoặc có yêu cầu phục hồi sau sự cố. **Temporary Field là dấu hiệu cần chẩn đoán, không phải luật cấm state.**

## 8. Ba cách refactoring thường phù hợp

### 8.1. Replace Field with Local Variable — khi một method có thể tự xử lý

Nếu field chỉ phục vụ một lần thực thi, không cần được dùng từ method khác và không có hợp đồng về identity, hãy cân nhắc chuyển thành biến cục bộ.

~~~ts
class InvoiceCalculator {
  private temporaryTaxVnd = 0;

  total(subtotalVnd: number): number {
    this.temporaryTaxVnd = Math.round(subtotalVnd * 0.08);
    return subtotalVnd + this.temporaryTaxVnd;
  }
}
~~~

Một phương án đơn giản trong phạm vi đầu vào đã được kiểm chứng:

~~~ts
class InvoiceCalculator {
  total(subtotalVnd: number): number {
    const taxVnd = Math.round(subtotalVnd * 0.08);
    return subtotalVnd + taxVnd;
  }
}
~~~

Ở đây, field tồn tại chỉ để giữ một kết quả trung gian. Đưa nó thành local làm rõ rằng **taxVnd** thuộc **một phép tính**, không phải thuộc instance. Nhưng nếu code bên ngoài đang truy cập field qua reflection hoặc subclass, phải xem lại khả năng tương thích trước khi sửa.

### 8.2. Extract Function với đầu vào tường minh

Nếu một helper dùng hai field chỉ có trong lúc tính, có thể truyền đúng dữ liệu thay vì đọc state ngầm:

~~~ts
function formatRoute(
  zone: "CITY" | "REMOTE",
  express: boolean
): string {
  const route = zone === "CITY" ? "C" : "R";
  return "ZONE:" + route
    + "\nSERVICE:" + (express ? "E" : "S");
}
~~~

Hàm **formatRoute** có thể được hiểu, test và tái sử dụng mà không cần gọi **prepareRoute()** trước. Trong thực tế, nếu việc tách làm chữ ký quá dài, hãy kiểm tra trách nhiệm: một **Parameter Object** có nghĩa nghiệp vụ hoặc một **Method Object** theo từng lần chạy có thể hợp lý hơn việc truyền hàng chục giá trị.

### 8.3. Extract Class / Method Object cho một lần xử lý phức tạp

Nếu thuật toán có nhiều bước và cần chia sẻ một số biến trung gian giữa các bước, tạo **một object riêng cho mỗi lần chạy** có thể tốt hơn để chúng sống trong service dùng lâu:

~~~ts
type ReportInput = Readonly<{
  reportId: string;
  values: readonly number[];
}>;

class ReportBuildSession {
  private readonly lines: string[] = [];

  constructor(private readonly input: ReportInput) {}

  build(): string {
    this.appendHeader();
    this.appendValues();
    return this.lines.join("\n");
  }

  private appendHeader(): void {
    this.lines.push("REPORT:" + this.input.reportId);
  }

  private appendValues(): void {
    for (const value of this.input.values) {
      this.lines.push("VALUE:" + value);
    }
  }
}

export class ReportService {
  generate(input: ReportInput): string {
    return new ReportBuildSession(input).build();
  }
}
~~~

**ReportBuildSession** vẫn có một array mutable, nhưng **vòng đời của nó bị giới hạn trong một lần generate()** và không được export. Đây có thể là cách tổ chức tốt khi logic nhiều bước; mục tiêu không phải xóa mọi mutation, mà là đặt trạng thái tại **phạm vi và chủ sở hữu phù hợp**.

Nếu bài toán nhỏ như nhãn vận chuyển ở mục 5, thêm một class session lại tạo chi phí không cần thiết. Đừng chữa Temporary Field bằng **Premature Generalization** hoặc một **Context Object** quá rộng.

## 9. Tái nhập và xử lý bất đồng bộ làm rủi ro lộ rõ hơn

Trong môi trường có **async/await**, hai lời gọi trên cùng một instance có thể xen kẽ:

~~~ts
class ReportServiceUnsafe {
  private currentReportId: string | null = null;

  async generate(
    reportId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentReportId = reportId;
    try {
      await pause();
      return "REPORT:" + this.currentReportId;
    } finally {
      this.currentReportId = null;
    }
  }
}
~~~

Một chuỗi có thể xảy ra:

~~~text
Lời gọi A: currentReportId = "A"; await pause()
Lời gọi B: currentReportId = "B"; await pause()
Lời gọi A: tiếp tục, đọc "B" -> trả REPORT:B
Lời gọi A: finally, đặt null
Lời gọi B: tiếp tục, có thể đọc null -> trả REPORT:null
~~~

Đây là lỗi **interleaving trên state chia sẻ**. Không cần hai CPU cùng thực thi đúng một lệnh; sự xen kẽ ở các điểm **await** đã đủ gây sai lệch.

Cách sửa khi reportId thuộc từng lời gọi:

~~~ts
class ReportService {
  async generate(
    reportId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return "REPORT:" + reportId;
  }
}
~~~

Hai lời gọi giờ giữ **reportId riêng**. Nhưng đây có thể là **bug fix** đối với behavior của các lời gọi đồng thời, không nhất thiết là một refactoring thuần túy so với mọi hành vi thực tế cũ. Cần ghi test tái hiện, xác định hợp đồng concurrency và xử lý theo quy trình thay đổi tương ứng.

### Không có await vẫn cần kiểm tra callback/reentrancy

Một callback đồng bộ có thể gọi ngược vào cùng instance khi thao tác trước chưa kết thúc. Nếu code giữ **currentRequest** trong field và callback kích hoạt lời gọi lồng nhau, state có thể bị ghi đè trước khi method ngoài dùng xong.

Đặc biệt chú ý các điểm gọi **user-supplied hook**, observer, event listener, plugin, formatter tùy biến và callback có thể thực thi code tùy ý. Không kết luận “đồng bộ nên chắc chắn không có rủi ro tái nhập” nếu có đường gọi ra ngoài và quay vào.

## 10. Bảo toàn hành vi khi loại bỏ Temporary Field

**Refactoring** chỉ được coi là bảo toàn hành vi trong phạm vi hợp đồng đã xác định. Dọn state tạm nhưng đổi kết quả, lỗi hoặc thứ tự thực thi có thể là thay đổi nghiệp vụ, không phải chỉ dọn mã.

| Khía cạnh | Câu hỏi phải xác minh | Rủi ro khi thay field bằng local |
| --- | --- | --- |
| **Public API** | Constructor, method, tham số, return type có giữ nguyên không? | Chuyển một quy trình nhiều bước thành hàm khác làm caller cũ hỏng |
| **Giá trị và định dạng** | Kết quả, đơn vị, ngưỡng, thứ tự dòng và làm tròn có giữ nguyên không? | Thay đổi thứ tự xây dựng kết quả |
| **Lỗi** | Loại exception, thứ tự validation và thông điệp có là hợp đồng không? | Bỏ một fallback hoặc đổi lúc ném lỗi |
| **Tác dụng phụ** | Có ghi DB, event, log, cache, callback không? | Tách helper làm thay thứ tự hoặc số lần thực hiện |
| **Cleanup** | Field cũ có cần reset để release resource, lock, observer không? | Tự bỏ finally khi trong đó còn thao tác ngoài việc reset state tạm |
| **Vòng đời** | Field có được cache/tái sử dụng thật không? | Mỗi lần tính lại gây khác hiệu năng, identity hoặc policy |
| **Tính mở rộng** | Subclass/plugin/reflection có truy cập field hoặc helper không? | Xóa điểm mở rộng mà consumer đang dựa vào |
| **Concurrency** | Nhiều lời gọi được phép chạy đồng thời không? | Thay state có thể sửa bug, nhưng cần test và mô tả riêng |

Trong ví dụ nhãn, **finally** chỉ reset ba field private. Nếu mã thực còn **releaseLock()**, **closeStream()** hoặc **recordAudit()** trong finally, chuyển biến sang local **không cho phép xóa những tác dụng đó**. Phải phân tích từng statement và đường lỗi.

### Test nào giúp kiểm chứng?

- **Baseline/characterization test:** mô tả hành vi hiện có của hệ thống legacy, kể cả các trường hợp chưa có đặc tả rõ.
- **Contract test:** kiểm tra đầu vào, đầu ra, lỗi và định dạng mà caller đang dựa vào.
- **Sequence test:** gọi nhiều lần trên cùng instance, kiểm tra không lẫn dữ liệu của lần trước.
- **Failure-path test:** cố ý tạo lỗi giữa quá trình để xác minh cleanup, lỗi truyền ra và trạng thái sau lỗi.
- **Reentrancy/interleaving test:** cần khi có callback, event hoặc await; test bình thường có thể không chạm đường lỗi này.
- **Integration test:** cần khi field liên quan database, file, network, framework lifecycle hoặc plugin ngoài repository.

Không dựa riêng vào coverage để kết luận đã loại trừ mọi trạng thái sai: **100% line coverage không chứng minh mọi thứ tự gọi hay tất cả trạng thái tương đương**.

## 11. Quy trình chẩn đoán và refactor từng bước

### Bước 1 — Xác định field nghi ngờ và lý do nghi ngờ

Ghi rõ: “Field **currentReportId** chỉ được gán trong **generate**, các method khác đọc dựa vào thứ tự; instance được tái sử dụng cho nhiều request”. Không chỉ viết “có nhiều null”.

### Bước 2 — Vẽ vòng đời instance và các pha thao tác

Đánh dấu constructor, thời điểm field được gán, method đọc, cleanup, exception, callback, await, cơ chế tái sử dụng và DI scope. Phân biệt dữ liệu thuộc **request/job**, dữ liệu thuộc **đối tượng miền** và cấu hình ổn định.

### Bước 3 — Lập bảng đọc/ghi và bất biến

Ví dụ:

| Field | Khởi tạo | Được gán khi | Được đọc ở | Dọn khi | Bất biến |
| --- | --- | --- | --- | --- | --- |
| **activeOrderId** | null | Đầu **generate()** | **appendHeader()** | **finally** | Có giá trị trong building |
| **activeRouteCode** | null | Đầu **generate()** | **appendRouting()** | **finally** | "C" hoặc "R" trong building |
| **lineBuffer** | null | Đầu **generate()** | Cả hai helper, cuối generate | **finally** | Mảng riêng cho một lần tạo nhãn |

Nếu tất cả field luôn được sử dụng bởi **một** thao tác và không có yêu cầu chia sẻ qua lời gọi, đó là bằng chứng ủng hộ việc thu hẹp vòng đời.

### Bước 4 — Đặt giả thuyết và tìm phản chứng

Giả thuyết: các field là biến trung gian của **generate()**, không phải state của đối tượng. Hãy tìm điều có thể bác bỏ: một method public đọc field sau khi generate, một subclass ghi đè helper, một plugin đọc metadata, một callback dựa vào identity của buffer, hoặc một cache cần kết quả cũ.

### Bước 5 — Ghi baseline theo hợp đồng

Test đầu ra, lỗi, thứ tự, trường hợp biên, nhiều lời gọi liên tiếp và các side effect quan trọng. Nếu có hợp đồng concurrency, bổ sung test thích hợp; không lẫn việc sửa bug concurrency với bước chỉ thay cấu trúc.

### Bước 6 — Chọn mức thay đổi nhỏ nhất

- Một biến chỉ dùng trong một method → **local variable**.
- Helper cần vài giá trị → **truyền tham số rõ ràng**, Extract Function khi phù hợp.
- Nhiều bước cùng cần một nhóm state theo một lần chạy → cân nhắc **Method Object/Extract Class** có vòng đời riêng.
- Các pha có ý nghĩa nghiệp vụ và phải được quan sát → giữ **state machine** được mô hình hóa rõ.
- Field lưu cache hợp lệ → xem **lazy initialization**, invalidation và vòng đời, không xóa theo tên smell.

### Bước 7 — Readback và review tác động thiết kế

Sau mỗi thay đổi, xem diff có làm tăng số tham số vô nghĩa, tạo một context lớn, đổi method public hay xóa cleanup quan trọng không. Chạy kiểm thử phù hợp trong dự án thực. Đo xem người đọc còn phải biết thứ tự chuẩn bị field mới hiểu method hay không.

### Bước 8 — Đánh giá lợi ích thực tế

Mục tiêu là **ít trạng thái không hợp lệ có thể tồn tại hơn, ít phụ thuộc ngầm hơn, quyền sở hữu rõ hơn và thay đổi ít rủi ro hơn**. Nếu thay ba field bằng một object **GlobalBuildContext** được dùng chung, vấn đề có thể vẫn nguyên vẹn.

## 12. Công cụ và chỉ số: bằng chứng hỗ trợ, không thay hiểu biết miền

Trong dự án TypeScript, tìm các field nullable, assignment và helper không tham số có thể tạo danh sách ứng viên. Ví dụ lệnh tìm kiếm **minh họa**, không phải kết quả chạy:

~~~bash
rg -n "current[A-Z]|temporary|isInitialized" src
rg -n "finally|= null|reset" src
rg -n "prepare|build|render" src
~~~

Tùy cú pháp và quy ước trong dự án, các mẫu trên có thể cho nhiều kết quả không liên quan. Cần xem **Find References**, call graph, constructor, method lifecycle và framework annotation. Tên field hoặc số lần gán không chứng minh code smell.

| Bằng chứng/chỉ số | Điều có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Thời gian field thực sự có giá trị | Field chỉ sống trong một pha nhỏ của instance | Khó đo tự động; trạng thái hiếm có thể là hợp lệ |
| Số method đọc/ghi một nhóm field tạm | Coupling giữa các bước | Có thể là một state machine chính đáng |
| Số guard **field === null** | Nhiều điểm phải biết pha khởi tạo | Guard cần thiết tại boundary không tự là lỗi |
| Test phụ thuộc thứ tự gọi | Temporal coupling và state rò rỉ | Có thể do setup hoặc tài nguyên khác |
| Lỗi dữ liệu cũ sau exception | Cleanup không đủ hoặc instance được reuse sai | Cần tái hiện đường lỗi và xác định chính sách |
| Số đường gọi concurrent/reentrant | Khả năng chồng lấn state tạm | Không phải đường nào cũng được phép chạy đồng thời |
| Thời gian hiểu một thay đổi | Chi phí bảo trì thực tế | Bị ảnh hưởng bởi độ khó yêu cầu và kinh nghiệm nhóm |
| Memory/allocation sau Extract Class | Chi phí cấp phát object theo lần chạy | Không tự phản ánh lợi ích về tính đúng và khả năng sửa đổi |

**Đừng tối ưu theo “0 field nullable”.** Một ứng dụng có thể cần trạng thái **not-yet-loaded**, **failed** hoặc **completed**. Ngược lại, một class không có null nhưng giữ **lastRequest** mutable trong singleton vẫn có thể có vấn đề vòng đời tương tự.

## 13. Những sai lầm thường gặp

**Xóa field mà không xem ai đang dùng.** Một field private theo TypeScript có thể vẫn bị reflection/framework truy cập ở runtime trong một hệ thống nhất định. Trước khi xóa, phải xác minh hợp đồng của thư viện hoặc framework.

**Xóa luôn phần cleanup trong finally.** Có thể trong đó còn thao tác release resource, rollback, unlock, audit hoặc xóa dữ liệu nhạy cảm; không được xóa theo thói quen.

**Đổi API hai bước thành API một bước mà không hỗ trợ caller cũ.** Nếu **prepare() → execute()** là hợp đồng public, bắt mọi caller dùng **execute(input)** ngay có thể phá tương thích. Có thể cần facade/deprecation hoặc migration.

**Tạo một túi tham số toàn cục để chứa field cũ.** **RequestContext** lưu trong singleton rồi truyền qua các helper không tự khắc phục việc dùng chung sai phạm vi.

**Tạo quá nhiều class session cho thao tác nhỏ.** Extract Class có chi phí hiểu và tạo object; nếu vài local variable đủ rõ, nên ưu tiên cách đơn giản hơn.

**Chỉ kiểm tra dữ liệu sau thành công.** Temporary Field thường gây lỗi ở đường exception, retry, callback, reuse và concurrent; cần test những trường hợp phù hợp với hợp đồng.

**Cho rằng nullable đồng nghĩa Temporary Field.** Trường tùy chọn hoặc trạng thái workflow hợp lệ không nên bị xóa vì một chỉ số linter.

**Cho rằng cứ xóa mutable field là an toàn concurrency.** Race condition có thể vẫn tồn tại ở database hoặc cache; cần transaction hoặc cập nhật nguyên tử khi có read–modify–write giữa nhiều tác nhân.

## 14. Tình huống tự luyện

### Tình huống A — Bộ tạo PDF giữ buffer trong service

Một **PdfExporter** được đăng ký singleton, có field **currentDocument**, **currentPage** và **buffer**. Mỗi lần gọi **export(input)** đều gán ba field, sau đó gọi **appendHeader()**, **appendPages()**, rồi reset.

**Câu hỏi:** Những field nào có thể chỉ thuộc một lần export? Bạn sẽ kiểm tra gì trước khi chuyển chúng sang local hoặc một session riêng?

**Gợi ý:** Xem đường đọc/ghi, callback, xử lý async, lỗi giữa các bước, thứ tự cleanup và consumer có dựa vào state giữa các lời gọi không. Nếu tất cả chỉ phục vụ một lần export, dùng local hoặc **ExportSession** theo mỗi lần có thể giảm phụ thuộc ngầm.

### Tình huống B — Field chỉ tồn tại khi job đang chạy

Một **BackgroundJob** có **startedAt: Date | null**, **finishedAt: Date | null** và **status: queued/running/done**. Dashboard cần đọc tiến độ qua nhiều request.

**Câu hỏi:** Đây có nhất thiết là Temporary Field không?

**Gợi ý:** Chưa. Các field có thể là trạng thái nghiệp vụ hợp lệ của một job có vòng đời thực. Cần mô hình hóa transition, xác định trạng thái nào hợp lệ và cách xử lý crash/retry. Xóa tất cả field để dùng local sẽ làm mất khả năng dashboard quan sát tiến trình.

### Tình huống C — Chuỗi gọi prepare và execute

Một thư viện công khai cho consumer gọi **prepare(order)**, sau đó **execute()**. Một reviewer muốn gộp thành **execute(order)** và bỏ **prepare** ngay.

**Câu hỏi:** Điều gì làm đây không còn là refactoring nội bộ thuần túy?

**Gợi ý:** Hai method là API public; caller có thể dựa vào khoảng thời gian giữa chúng, cơ chế retry hoặc điểm hook. Nếu thay đổi chữ ký/vòng đời, cần inventory consumer, test hợp đồng và kế hoạch tương thích, có thể giữ facade tạm thời.

### Tình huống D — Gọi đồng thời trên cùng instance

Một **ReportServiceUnsafe** dùng **currentReportId** và **await fetchData()** trước khi đọc lại field. Hai lời gọi với ID khác nhau chạy xen kẽ.

**Câu hỏi:** Vì sao **try/finally** reset field vẫn không đủ? Cách giải quyết ở mức nguyên nhân là gì?

**Gợi ý:** **finally** chỉ đảm bảo cleanup của mỗi lời gọi, không ngăn lời gọi kia ghi đè field trong khi đang await. Dữ liệu theo request phải được giữ ở local/context per-call hoặc được điều phối bằng cơ chế phù hợp nếu state thực sự chia sẻ.

### Tình huống E — Cache tính toán được dùng lại

Một **TaxPolicy** giữ field **cachedRules** chỉ được khởi tạo trong lần gọi đầu. Sau đó hàng nghìn lời gọi khác dùng lại kết quả và cấu hình hiếm khi thay đổi.

**Câu hỏi:** Có nên xóa field vì nó lúc đầu là null không?

**Gợi ý:** Không đủ bằng chứng. Đây có thể là **lazy cache** hợp lệ, khác với biến trung gian của một lần gọi. Hãy kiểm tra scope, chi phí tính lại, invalidation, versioning, thread safety và contract của cache.

### Tình huống F — Session object nhưng vẫn dùng chung

Nhóm tạo **ReportBuildContext** để thay field tạm trong service, nhưng lại giữ context đó trong một singleton và sửa nó từ mọi request.

**Câu hỏi:** Refactoring đã giải quyết Temporary Field chưa?

**Gợi ý:** Có thể chưa. Đổi tên và chuyển field sang object khác không thay đổi vòng đời hoặc quyền sở hữu. Cần tạo context **mới cho mỗi lần xử lý**, hoặc thiết kế một state machine chia sẻ có chủ đích với đồng bộ phù hợp.

## 15. Checklist trước khi xử lý Temporary Field

1. **Ý nghĩa:** Field biểu diễn thuộc tính thật của đối tượng hay chỉ là kết quả trung gian của một thao tác?
2. **Vòng đời:** Nó được gán khi nào, đọc khi nào và reset ở đâu? Có bao nhiêu pha mà field không có giá trị?
3. **Ownership:** Dữ liệu thuộc instance, request, job hay một phiên xử lý có vòng đời ngắn hơn?
4. **Bất biến:** Có tổ hợp field nào không hợp lệ? Method nào chỉ chạy sau khi các field khác đã khởi tạo?
5. **Caller:** API public, subclass, reflection, plugin hoặc framework có dùng field/helper theo cách không thấy trong call graph không?
6. **Tác dụng phụ:** Các bước tạo và dọn dữ liệu có I/O, exception, audit, lock hoặc transaction không?
7. **Đồng thời:** Có **await**, callback hoặc lời gọi tái nhập cùng instance không? Instance thuộc scope nào?
8. **Hợp đồng:** Kết quả, thứ tự, exception, khả năng tái sử dụng instance và định dạng dữ liệu có được giữ nguyên không?
9. **Giải pháp nhỏ nhất:** Local variable, Extract Function, Method Object theo lần chạy hay state machine rõ là lựa chọn phù hợp?
10. **Kiểm thử:** Có test đầu vào/đầu ra, lỗi, gọi liên tiếp, reset, reentrancy hoặc interleaving khi cần không?
11. **Chi phí:** Có làm tăng parameter list, lớp chuyển tiếp, allocation hoặc coupling không cần thiết không?
12. **Phân loại thay đổi:** Nếu sửa lỗi đồng thời hoặc thay API, đã tách phần đó khỏi refactoring bảo toàn hành vi chưa?

## Ghi nhớ

- **Temporary Field là dấu hiệu một field chỉ có ý nghĩa trong một số pha**, thường khi dữ liệu của một phép tính bị đặt vào vòng đời dài hơn cần thiết.
- **Phụ thuộc thứ tự, null guard và cleanup giữa các lần gọi** là những tín hiệu cần điều tra, nhưng không đủ để kết luận nếu chưa hiểu state machine và hợp đồng.
- **Đưa dữ liệu theo một lần xử lý về local, tham số tường minh hoặc session object có vòng đời phù hợp** thường giảm trạng thái ngầm; không bắt buộc loại bỏ mọi state.
- **Giữ API, đầu ra, lỗi và side effect khi refactoring.** Tình huống callback, await và concurrent có thể cần sửa bug với test riêng.
- **Quyết định bằng ngữ cảnh, test và bằng chứng bảo trì**: trường nullable hợp lệ, cache có chủ đích hoặc workflow nhiều pha không nên bị xóa máy móc chỉ vì mang hình thức Temporary Field.
