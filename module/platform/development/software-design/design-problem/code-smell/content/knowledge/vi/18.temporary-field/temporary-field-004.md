# Thay trường tạm bằng biến cục bộ khi phạm vi cho phép

Một `QuoteService` có các field `subtotalVnd`, `discountedSubtotalVnd` và `deliveryFeeVnd`. Chúng được gán mỗi khi tính báo giá, chỉ dùng trong quá trình tính một báo giá, rồi bị ghi đè ở lần gọi tiếp theo. Field trông có vẻ vô hại, nhưng người bảo trì phải hỏi: *Đây là trạng thái thật của dịch vụ hay chỉ là kết quả trung gian của một lần tính?* Nếu hai lời gọi cùng sử dụng một instance, một lời gọi có thể còn đọc phải giá trị trung gian do lời gọi khác vừa ghi.

Đó là dấu hiệu của **Temporary Field** (*trường tạm thời*): một thuộc tính của object chỉ có ý nghĩa trong một giai đoạn ngắn hoặc một nhánh xử lý, trong khi vòng đời của object dài hơn giai đoạn đó. Một hướng refactoring hiệu quả là **chuyển trường tạm thành biến cục bộ của thao tác cần nó**, khi dữ liệu không bắt buộc phải tồn tại giữa các lời gọi.

Bài này thuộc chương **Trường tạm thời** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, rồi kiểm chứng bằng **ngữ cảnh, test và chỉ số** trước khi chọn refactoring. Trọng tâm bài là **xác định đúng phạm vi sống của dữ liệu**, không máy móc xóa mọi field ít được sử dụng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những field chỉ giữ dữ liệu trung gian của một phép tính hoặc một lời gọi.
2. Phân biệt **temporary field** với **trạng thái miền, cache có chủ đích, tiến trình nhiều bước và dependency lâu dài**.
3. Xác minh phạm vi đọc/ghi, vòng đời instance, những `await` có thể xen kẽ và các trạng thái chưa khởi tạo.
4. Dùng **Replace Field with Local Variable**, **Extract Function**, tham số tường minh hoặc đối tượng context theo thao tác đúng lúc.
5. Viết unit test, test lặp lời gọi và **test concurrency xác định** để chứng minh không ảnh hưởng chéo.
6. Bảo toàn công thức, làm tròn, lỗi, side effect, API và hợp đồng lưu trữ khi thay đổi thiết kế.

## 1. Temporary Field là gì?

**Field** là dữ liệu thuộc một object. Nó thường tồn tại ít nhất cho tới khi object còn sống và có thể được nhiều method của object truy cập. **Biến cục bộ** thuộc một lần thực thi function/method, có phạm vi tên được giới hạn bởi block/function và mỗi lời gọi có phần giá trị của riêng mình.

Sự khác biệt trở nên đáng chú ý khi một field chỉ lưu một kết quả trung gian:

~~~typescript
class DiscountCalculator {
  private subtotalVnd = 0;

  calculate(lines: readonly OrderLine[]): number {
    this.subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(this.subtotalVnd * 0.9);
  }
}
~~~

Nếu `subtotalVnd` chỉ được dùng trong `calculate()`, không phải trạng thái cần được quan sát sau lời gọi, field tạo ra **sự ràng buộc vào instance** không cần thiết. Có thể chuyển thành local:

~~~typescript
class DiscountCalculator {
  calculate(lines: readonly OrderLine[]): number {
    const subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(subtotalVnd * 0.9);
  }
}
~~~

Với đoạn mã minh họa này, hai phiên bản cho cùng giá trị trên dữ liệu hợp lệ, nhưng phiên bản sau **không giữ subtotal của lần tính trước** trên object. Người đọc không còn phải kiểm tra xem các method khác có thể sửa field giữa chừng không.

**Lưu ý:** `private` trong TypeScript không làm field thành dữ liệu local; mọi method của instance vẫn có thể đọc hoặc ghi nó. `readonly` cũng không thể thay cho việc xác định **vòng đời** khi dữ liệu thực chất được tính theo mỗi lời gọi.

### 1.1. Dấu hiệu thường gặp

| Dấu hiệu quan sát | Vì sao đáng điều tra? | Điều chưa thể kết luận |
| --- | --- | --- |
| Field chỉ được gán và đọc trong một method | Có thể là local bị đưa lên instance | Có thể cần debug/observability theo hợp đồng |
| Field thường là `null`, `undefined` hoặc `0` trừ khi chạy một nghiệp vụ | Object có trạng thái chỉ hợp lệ trong một số pha | Có thể là state machine hợp lệ |
| Một method `prepare()` ghi field, method `execute()` đọc ngay sau | Có phụ thuộc ngầm vào thứ tự gọi | Có thể là workflow nhiều pha có chủ đích |
| Mỗi lời gọi reset hàng loạt field trước khi tính | Dữ liệu có thể thuộc riêng một invocation | Có thể cần state thật giữa các bước |
| Field có tên `temp`, `current`, `working`, `result` | Tên gợi ý dữ liệu đang xử lý | Tên một mình không chứng minh smell |
| Test phải tạo instance mới sau mỗi case để tránh dữ liệu cũ | Có khả năng rò state hoặc coupling theo thứ tự | Có thể là test setup chưa đúng lifecycle |
| Service đăng ký singleton nhưng field thay theo request | Có nguy cơ ảnh hưởng giữa caller | Cần xác minh framework và thao tác đồng thời |
| Field chỉ dùng trong một nhánh, nhánh khác giữ giá trị cũ | Dễ đọc trạng thái stale | Có thể có ý nghĩa lưu kết quả lần trước |

**Kết luận phải dựa trên ý nghĩa dữ liệu**, không phải ngưỡng “field được dùng dưới hai method là smell”. Một object nghiệp vụ có `issuedAt` chỉ khác `null` sau khi phát hành hóa đơn vẫn có thể là trạng thái miền hoàn toàn hợp lệ.

## 2. Vì sao field tạm làm việc bảo trì khó hơn?

Một biến local xuất hiện gần chỗ sử dụng và thường được tạo riêng khi method chạy. Một field làm người đọc phải xem **toàn bộ class và mọi điểm ghi** trước khi chắc chắn giá trị đang là gì.

### 2.1. Chi phí đọc hiểu

- **Phải lần theo trạng thái:** muốn biết `discountedSubtotalVnd` được tính từ đâu, người đọc tìm các method có thể đã gán field.
- **Thứ tự gọi trở thành hợp đồng ngầm:** `render()` có thể chỉ đúng sau `calculate()`, nhưng type system không bắt buộc thứ tự ấy.
- **Object có trạng thái chưa hợp lệ:** một field được khởi tạo `0` để thỏa compiler, dù chưa có phép tính nào, làm `0` vừa là “chưa có kết quả”, vừa là kết quả hợp lệ.
- **Khó đánh giá reentrancy:** cùng instance gọi lồng nhau hoặc qua `await` có thể ghi đè dữ liệu đang dùng.
- **Mở rộng trách nhiệm sai:** method khác thấy field đã có và bắt đầu dùng nó cho một nghiệp vụ không liên quan.

### 2.2. Chi phí bảo trì

| Thay đổi thường gặp | Với field tạm trên instance | Với local đúng phạm vi |
| --- | --- | --- |
| Thêm trường hợp báo giá mới | Phải kiểm tra có reset field ở mọi nhánh không | Giá trị chỉ được tạo trong lần tính đó |
| Cho phép hai request chạy đồng thời | Cần xem xung đột đọc/ghi trên instance | Các giá trị primitive local thuộc mỗi invocation |
| Tách một bước thành hàm con | Dễ để hàm con đọc `this.temp` ngầm | Truyền input hoặc trả output tường minh |
| Test nhiều trường hợp trên cùng object | Có nguy cơ phụ thuộc kết quả lần trước | Test dễ cô lập hơn nếu không có state khác |
| Thêm retry khi lỗi | Field có thể còn giá trị của lần thử trước | Mỗi lần gọi có tập giá trị mới |
| Serialize hoặc persist object | Field trung gian có thể bị lộ/lưu ngoài ý muốn | Local không là thuộc tính của object |

Điều này **không có nghĩa biến local luôn nhanh hơn hoặc luôn an toàn**. Nếu dữ liệu chứa mutable object được chia sẻ qua reference, các invocation vẫn có thể tác động nhau. Nếu method gọi IO hoặc cập nhật tài nguyên dùng chung, local không tự giải quyết race ở database hay cache.

## 3. Xác định phạm vi sống của dữ liệu trước khi sửa

Khi thấy một field đáng nghi, hãy kiểm tra bốn khía cạnh:

1. **Field được tạo/gán khi nào?** Trong constructor, mỗi lần gọi, hay trong một method `prepare`?
2. **Ai đọc?** Một block, nhiều method cùng một thao tác, request tiếp theo, UI, serializer hay ORM?
3. **Khi nào giá trị phải còn tồn tại?** Chỉ lúc tính, qua một `await`, qua nhiều method, qua transaction, hay sau khi object được lưu?
4. **Ai có thể thay đổi?** Chỉ lời gọi hiện tại, method khác, callback, subscriber hoặc code ngoài qua reference?

### 3.1. Bảng phân loại vòng đời

| Dữ liệu | Phạm vi mong muốn | Thường nên đặt ở đâu? |
| --- | --- | --- |
| Subtotal để tính báo giá hiện tại | Một invocation `quote()` | Biến local |
| Mức giảm giá được chọn cho chính báo giá đó | Một snapshot theo lời gọi | Local hoặc input/context của thao tác |
| Tổng đã chốt của đơn hàng | Sống cùng domain order | Field có invariant rõ, hoặc bản ghi bất biến |
| ID transaction để retry/commit | Một transaction | Context/Unit of Work theo transaction |
| Cache bảng giá theo tenant/version | Nhiều lời gọi theo chính sách cache | Cache có key, vòng đời và invalidation rõ |
| Bộ đếm dùng để phân bổ sequence toàn hệ thống | Nhiều lời gọi/process theo hợp đồng | Kho atomic/sequence phù hợp, không phải local |
| Tiến độ upload nhiều chunk qua nhiều request | Qua nhiều bước hoặc session | Workflow state bền vững/được cô lập |
| Formatter không giữ dữ liệu request | Vòng đời service | Stateless singleton có thể hợp lệ |

Một **biến local trong hàm `async`** vẫn tồn tại trong invocation của hàm ấy qua các điểm `await`. Vì vậy, “cần dùng lại sau `await`” **không phải** lý do tự động phải chuyển dữ liệu lên instance field.

### 3.2. Khi nào không thể thay field bằng local đơn giản?

Nếu một field được đọc **sau khi method đã kết thúc, ở một method/lời gọi khác**, local của method đầu không còn là nơi lưu phù hợp. Ví dụ `beginUpload()` ghi session rồi `appendChunk()` đọc session ở request sau; cần một **workflow object, repository hoặc session state** với danh tính và vòng đời rõ. Chỉ thay bằng `const session = ...` trong `beginUpload()` sẽ không bảo toàn hành vi.

Tương tự, một field được public API hoặc ORM cố ý expose là **một phần hợp đồng** không thể xóa chỉ vì trông như giá trị trung gian. Khi phát hiện dữ liệu thật ra chỉ là giá trị tạm, vẫn phải kiểm tra hợp đồng trước khi di chuyển nó.

## 4. Ví dụ xuyên suốt: báo giá và ba field chỉ dùng khi tính

Giả sử một service báo giá có quy tắc minh họa:

- Tiền hàng là tổng `unitPriceVnd × quantity` của từng dòng.
- Khách `GOLD` được giảm **10% tiền hàng**; `STANDARD` không được giảm.
- Phí giao `REMOTE` là **50.000 VND**; `LOCAL` là 0.
- Giảm giá được tính trên **subtotal trước khi cộng phí giao** và làm tròn thành số nguyên VND.
- Một `DiscountRatePort` lấy mức giảm từ cấu hình đã được hệ thống chấp nhận; thao tác có thể bất đồng bộ.

Đây là chính sách **giả định để học refactoring**, không phải biểu giá của hệ thống thực. Các đầu vào được giả định hợp lệ ở biên; sản phẩm cần kiểm chứng nguồn đơn giá, tenant và quyền của người gọi riêng.

### 4.1. Định nghĩa kiểu và dependency

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";
type DeliveryZone = "LOCAL" | "REMOTE";

type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type QuoteInput = Readonly<{
  customerTier: CustomerTier;
  deliveryZone: DeliveryZone;
  lines: readonly OrderLine[];
}>;

interface DiscountRatePort {
  rateFor(tier: CustomerTier): Promise<number>;
}
~~~

`rateFor` trong ví dụ trả `0.1` cho `GOLD` và `0` cho `STANDARD`. Một hệ thống thật có thể lấy chính sách theo tenant, thời điểm và version; những yếu tố ấy phải được nêu rõ trong hợp đồng nếu quyết định kết quả.

### 4.2. Trước refactoring: field bị dùng làm biến làm việc

~~~typescript
class UnsafeQuoteService {
  private subtotalVnd = 0;
  private discountedSubtotalVnd = 0;
  private deliveryFeeVnd = 0;

  constructor(private readonly rates: DiscountRatePort) {}

  async quote(input: QuoteInput): Promise<number> {
    this.subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );

    const discountRate = await this.rates.rateFor(
      input.customerTier
    );

    this.discountedSubtotalVnd = Math.round(
      this.subtotalVnd * (1 - discountRate)
    );
    this.deliveryFeeVnd =
      input.deliveryZone === "REMOTE" ? 50_000 : 0;

    return this.discountedSubtotalVnd + this.deliveryFeeVnd;
  }
}
~~~

Cả ba field chỉ mô tả **một phép tính đang diễn ra**. Không có hợp đồng nói rằng caller cần đọc subtotal hay phí giao *sau khi* `quote()` trả về. Lớp này có thể được dùng lại cho nhiều báo giá, nên field của một lời gọi có thể bị ghi đè bởi lời gọi khác.

**Đừng chữa nhầm:** có thể nghĩ “mỗi lần `quote` đều gán lại đủ ba field, vậy không còn giá trị cũ”. Điều đó chỉ đúng nếu các lời gọi **không xen kẽ và không có nhánh lỗi/thoát sớm**. `await rates.rateFor()` làm một lời gọi dừng giữa lúc đã gán `subtotalVnd` nhưng chưa sử dụng nó. Đây là thời điểm lời gọi khác có thể thay field.

### 4.3. Truy vết hai lời gọi A và B

Giả sử:

- **A:** giỏ 2 × 100.000 VND, hạng `GOLD`, giao `REMOTE` → đúng ra **230.000 VND**.
- **B:** giỏ 1 × 100.000 VND, hạng `STANDARD`, giao `LOCAL` → đúng ra **100.000 VND**.
- Lời gọi lấy mức giảm cho A bị chặn tạm thời; B hoàn thành trong lúc A đang chờ.

~~~text
Thời điểm      Request A                        Shared fields                 Request B
---------      ---------                        -------------                 ---------
t1             tính subtotal A = 200000          subtotalVnd = 200000
t2             await rateFor("GOLD")  ──┐
t3                                      │            subtotalVnd = 100000     tính subtotal B
t4                                      │            discounted = 100000     rateFor("STANDARD")
t5                                      │            delivery = 0           B trả 100000
t6             tiếp tục, rate = 0.1  <──┘
t7             dùng subtotalVnd = 100000         discounted = 90000
t8             cộng phí REMOTE 50000             delivery = 50000
t9             A trả 140000                       sai: đáng ra 230000
~~~

Không cần nhiều CPU thread để lỗi này xảy ra trong JavaScript: các callback async có thể được xen kẽ qua `await`. Nếu service được cấu hình `singleton`, rủi ro rõ ràng hơn. Nếu mỗi request tạo một instance riêng, lỗi giữa hai request có thể không xảy ra ở cấu hình đó, **nhưng các field vẫn không mang ý nghĩa trạng thái dài hạn** và class vẫn khó hiểu hơn cần thiết.

### 4.4. Vì sao chỉ đổi `private` thành `protected` hoặc `readonly` không giải quyết?

`private` trong TypeScript ngăn code khác truy cập field qua type system, **không ngăn các invocation của chính method** cùng ghi nó. `protected` còn mở phạm vi cho subclass. `readonly` không phù hợp với field mà method liên tục tính lại. Cách an toàn hơn là **thu hẹp nơi lưu giá trị về mỗi lời gọi**.

## 5. Sau refactoring: local giữ kết quả của mỗi lời gọi

Đây là phiên bản trực tiếp nhất của **Replace Field with Local Variable**:

~~~typescript
class QuoteService {
  constructor(private readonly rates: DiscountRatePort) {}

  async quote(input: QuoteInput): Promise<number> {
    const subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );

    const discountRate = await this.rates.rateFor(
      input.customerTier
    );

    const discountedSubtotalVnd = Math.round(
      subtotalVnd * (1 - discountRate)
    );
    const deliveryFeeVnd =
      input.deliveryZone === "REMOTE" ? 50_000 : 0;

    return discountedSubtotalVnd + deliveryFeeVnd;
  }
}
~~~

`subtotalVnd`, `discountedSubtotalVnd` và `deliveryFeeVnd` chỉ nằm trong **invocation hiện tại**. Sau `await`, lời gọi A tiếp tục với `subtotalVnd` của chính A, không đọc một ô nhớ `this.subtotalVnd` mà B có thể ghi.

Những điểm được giữ nguyên trên dữ liệu hợp lệ của ví dụ:

| Hợp đồng | Trước refactor ở lời gọi đơn lẻ | Sau refactor |
| --- | --- | --- |
| Công thức subtotal | Tổng đơn giá × số lượng | Giữ nguyên |
| Ưu đãi GOLD | Giảm 10%, làm tròn trước phí giao | Giữ nguyên |
| Phí REMOTE | Cộng 50.000 VND | Giữ nguyên |
| Thứ tự lấy rate | Tính subtotal rồi `await rateFor` | Giữ nguyên |
| Kiểu dữ liệu trả về | `Promise<number>` | Giữ nguyên |
| Side effect của `rateFor` | Có thể gọi dependency một lần | Giữ nguyên một lần |
| Phạm vi của biến trung gian | Field trên instance | Local theo lời gọi |

Đây không phải tuyên bố rằng toàn bộ hệ thống chắc chắn không có lỗi concurrency khác. `DiscountRatePort` có thể đọc một cache hoặc state global không an toàn; đầu vào `lines` có thể là mảng mutable bị caller khác sửa. **Refactor này giải quyết đúng ba field tạm**, không thay thế việc đánh giá các dependency và dữ liệu dùng chung khác.

### 5.1. Tại sao biến local vẫn còn qua `await`?

Khi `async function` tạm dừng ở `await`, runtime giữ lại ngữ cảnh tiếp tục cần thiết của **lần gọi đó**. Lời gọi B có một ngữ cảnh độc lập với A. Vì vậy `const subtotalVnd` của A vẫn là 200.000 sau khi B tính xong subtotal 100.000.

Tuy nhiên, nếu local giữ **reference tới cùng một object mutable**, hai lời gọi vẫn có thể cùng sửa object đó. Biến local bảo vệ **binding/value riêng**, không tự tạo deep copy hay transaction isolation.

## 6. Kiểm thử tái hiện chính xác lỗi ảnh hưởng chéo

Test concurrency không nên dựa vào `setTimeout(5)` hoặc hy vọng lịch scheduler tạo ra race. Dùng **deferred promise** để chủ động tạm dừng A tại `rateFor("GOLD")`, cho B hoàn thành, rồi tiếp tục A.

### 6.1. Hàm deferred dùng trong test

~~~typescript
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}
~~~

Đây là công cụ của **test**, không phải state global cần thêm vào production. Khi test kết thúc, cần giải phóng gate kể cả khi assertion sớm thất bại để không làm treo test suite.

### 6.2. Test chẩn đoán cho bản dùng field — dự kiến FAIL

Ví dụ dùng Vitest; các type và class từ mục 4 được giả định đã import hoặc đặt cùng module test:

~~~typescript
import { expect, it } from "vitest";

it("hai báo giá không được đọc subtotal của nhau", async () => {
  const goldGate = deferred<void>();
  const rates: DiscountRatePort = {
    rateFor: async tier => {
      if (tier === "GOLD") {
        await goldGate.promise;
      }
      return tier === "GOLD" ? 0.1 : 0;
    }
  };
  const service = new UnsafeQuoteService(rates);

  const pendingGold = service.quote({
    customerTier: "GOLD",
    deliveryZone: "REMOTE",
    lines: [
      { sku: "A", unitPriceVnd: 100_000, quantity: 2 }
    ]
  });

  const standard = await service.quote({
    customerTier: "STANDARD",
    deliveryZone: "LOCAL",
    lines: [
      { sku: "B", unitPriceVnd: 100_000, quantity: 1 }
    ]
  });

  goldGate.resolve(undefined);
  const gold = await pendingGold;

  expect(standard).toBe(100_000);
  expect(gold).toBe(230_000);
});
~~~

Với `UnsafeQuoteService`, kết quả của A thường là **140.000 VND**, nên assertion `230_000` **dự kiến thất bại**. Điều này là chủ đích: test diễn đạt **hành vi đúng cần bảo vệ**, chứ không hợp thức hóa hành vi sai. Lịch xen kẽ được kiểm soát bởi promise; không phụ thuộc tốc độ máy.

Nếu cần một test tránh treo khi bước chuẩn bị lỗi, có thể bọc đoạn thực thi trong `try/finally` để luôn `resolve` gate trước khi dọn tài nguyên. Khi tích hợp vào test suite thật, cũng cần đặt timeout phù hợp và tránh chia sẻ chính object service giữa các test nếu test chạy song song.

### 6.3. Test tương ứng cho phiên bản dùng local — dự kiến PASS

Chỉ cần tạo `new QuoteService(rates)` thay `new UnsafeQuoteService(rates)`, giữ nguyên dữ liệu và lịch tạm dừng. Kỳ vọng lúc này:

~~~typescript
expect(standard).toBe(100_000);
expect(gold).toBe(230_000);
~~~

Do A giữ `subtotalVnd = 200_000` trong local của mình, B không thể ghi đè nó. Khi B kết thúc trước và A tiếp tục, giá của A vẫn được tính từ đúng giỏ hàng. Đây là test **phạm vi dữ liệu**, không phải test của rate policy; cần thêm test giá trị biên và lỗi dependency nếu hệ thống thật yêu cầu.

### 6.4. Bảng test hành vi tối thiểu

Với giỏ có subtotal 200.000 VND:

| Hạng khách | Vùng giao | Rate | Tổng dự kiến |
| --- | --- | ---: | ---: |
| STANDARD | LOCAL | 0% | **200.000 VND** |
| GOLD | LOCAL | 10% | **180.000 VND** |
| GOLD | REMOTE | 10% | **230.000 VND** |
| STANDARD | REMOTE | 0% | **250.000 VND** |

Để kiểm soát làm tròn, cần test thêm giá trị khiến phép nhân tạo phần lẻ, các giá trị biên và khi dependency trả kết quả lỗi. Một refactor giữ **biểu thức số học ban đầu** giúp giảm rủi ro thay đổi kết quả do thứ tự phép toán.

## 7. Refactor trường tạm khi nhiều method cùng tham gia một thao tác

Trường hợp đơn giản nhất là field chỉ dùng trong một method. Khó hơn là **nhiều method trong cùng class dùng field tạm** để chia pha của một thao tác:

~~~typescript
class LegacyInvoicePrinter {
  private currentTotalVnd = 0;

  print(invoice: InvoiceInput): string {
    this.calculateTotal(invoice);
    return this.render(invoice);
  }

  private calculateTotal(invoice: InvoiceInput): void {
    this.currentTotalVnd = invoice.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  private render(invoice: InvoiceInput): string {
    return (
      "Invoice " + invoice.id +
      ": " + this.currentTotalVnd + " VND"
    );
  }
}
~~~

`currentTotalVnd` chỉ cần tồn tại **trong lần `print()`**. Nhưng các method con đang giao tiếp với nhau qua **state ngầm**. Để chuyển sang local, cần đổi giao diện giữa chúng: hàm tính tổng **trả** giá trị, hàm render **nhận** giá trị.

### 7.1. Sau refactoring: dữ liệu qua tham số và giá trị trả về

~~~typescript
class InvoicePrinter {
  print(invoice: InvoiceInput): string {
    const totalVnd = this.calculateTotalVnd(invoice.lines);
    return this.render(invoice.id, totalVnd);
  }

  private calculateTotalVnd(
    lines: readonly OrderLine[]
  ): number {
    return lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  private render(invoiceId: string, totalVnd: number): string {
    return "Invoice " + invoiceId + ": " + totalVnd + " VND";
  }
}
~~~

Ở ví dụ này, `InvoiceInput` là kiểu minh họa:

~~~typescript
type InvoiceInput = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;
~~~

Lúc này `calculateTotalVnd` là một hàm **không có side effect trên instance**; `render` không cần đọc `this.currentTotalVnd`. Cả hai có thể được test độc lập nếu mức độ phức tạp xứng đáng, nhưng không nhất thiết phải export mọi helper thành API công khai.

### 7.2. Cách nhận diện “dữ liệu đi vòng qua field”

Nếu method A tính `x`, gán `this.x`, rồi method B dùng `this.x` và không có lý do nào khác để `x` tồn tại, bạn đang dùng field như **kênh truyền dữ liệu giữa các method cùng một thao tác**. Một refactor phù hợp là:

1. Cho method A trả `x`.
2. Giữ `x` trong local của method điều phối.
3. Truyền `x` tường minh vào method B.
4. Bỏ field sau khi đã xác minh không còn người đọc hợp lệ.

Không phải cứ tăng số tham số là xấu. Vài giá trị có tên, thuộc đúng một thao tác thường an toàn hơn state ngầm. Nếu dữ liệu đi qua nhiều hàm và tạo thành **một khái niệm nghiệp vụ thật**, có thể dùng một `QuoteContext` hoặc value object nhỏ, thay vì một túi `EverythingContext` chứa mọi dependency và request state.

## 8. Khi nhiều giá trị trung gian cùng thuộc một lần xử lý

Đôi khi có một tập giá trị tính toán cần qua nhiều bước:

~~~typescript
type QuoteBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  deliveryFeeVnd: number;
  totalVnd: number;
}>;

function buildQuoteBreakdown(
  subtotalVnd: number,
  discountVnd: number,
  deliveryFeeVnd: number
): QuoteBreakdown {
  return {
    subtotalVnd,
    discountVnd,
    deliveryFeeVnd,
    totalVnd: subtotalVnd - discountVnd + deliveryFeeVnd
  };
}
~~~

`QuoteBreakdown` có thể là **một kết quả nghiệp vụ hữu ích** nếu caller cần hiển thị thành phần giá. Khi đó, nó không chỉ là cách nhét nhiều field vào một object. Nhưng nếu caller chỉ cần `totalVnd`, đừng tự thêm cấu trúc lớn chỉ để giảm số field của service; vài local đơn giản có thể đủ.

### 8.1. Khi nào dùng Extract Class / Method Object?

Nếu một thuật toán dài có nhiều bước dùng chung hàng chục giá trị trung gian, việc truyền tất cả qua từng helper có thể khó đọc. Một **method object** được tạo **mới cho mỗi thao tác** có thể là phương án, với vòng đời và quyền truy cập rõ:

~~~typescript
class QuoteCalculation {
  constructor(private readonly input: QuoteInput) {}

  calculate(rate: number): number {
    const subtotalVnd = this.input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    const discountedVnd = Math.round(
      subtotalVnd * (1 - rate)
    );
    return discountedVnd +
      (this.input.deliveryZone === "REMOTE" ? 50_000 : 0);
  }
}

// Tạo mới theo từng invocation; không lưu calculation trên singleton.
async function quoteWithCalculationObject(
  input: QuoteInput,
  rates: DiscountRatePort
): Promise<number> {
  const rate = await rates.rateFor(input.customerTier);
  return new QuoteCalculation(input).calculate(rate);
}
~~~

Đối tượng này được tạo mới cho từng lời gọi, nhưng ví dụ còn đơn giản nên **hàm thuần có thể là lựa chọn tốt hơn**. Chỉ dùng Method Object/Extract Class khi các bước và bất biến nội bộ đủ phức tạp để biện minh cho object riêng. Tránh chữa Temporary Field bằng cách tạo thêm một singleton chứa y nguyên field cũ.

### 8.2. Scope object có phải Global Data trá hình?

Nếu `QuoteCalculation` được cấp phát riêng nhưng lại lưu vào `GlobalQuoteContext.currentCalculation`, lỗi chia sẻ state trở lại. **Tên class và pattern không quyết định mức cách ly**; cần kiểm tra vòng đời thực, nơi lưu reference và liệu caller có thể tái sử dụng sai cách không.

## 9. Khi nào phải giữ field vì đó là trạng thái thật?

Không nên thay mọi field có giá trị `null` hoặc chỉ được sử dụng trong một số giai đoạn bằng local. Một số field biểu thị **trạng thái tồn tại giữa các hành động độc lập**.

### 9.1. Domain state: ngày phát hành hóa đơn

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

class Invoice {
  private status: InvoiceStatus = "DRAFT";
  private issuedAt: Date | null = null;

  issue(at: Date): void {
    if (this.status !== "DRAFT") {
      throw new Error("Invoice was already issued");
    }
    if (!Number.isFinite(at.getTime())) {
      throw new Error("Invalid issue time");
    }
    this.status = "ISSUED";
    this.issuedAt = new Date(at.getTime());
  }

  getIssuedAt(): Date | null {
    return this.issuedAt === null
      ? null
      : new Date(this.issuedAt.getTime());
  }
}
~~~

`issuedAt` chỉ có giá trị sau `issue()`, nhưng nó là **sự kiện lâu dài của domain entity**, không phải biến tạm. Nếu chuyển `issuedAt` thành local trong `issue()`, các lần gọi sau không đọc được thời điểm phát hành. Hãy kiểm tra invariant và quyền thay đổi, không xóa field dựa trên tần suất gán thấp.

### 9.2. Workflow nhiều lời gọi: upload session

Một tiến trình upload nhiều chunk có thể trải qua `startUpload()`, `appendChunk()` và `finishUpload()` ở nhiều request. Số byte đã nhận hoặc ID upload có thể cần được lưu **theo session hoặc transaction**. Một biến local của `startUpload()` không tồn tại như state chia sẻ hợp lệ ở request sau. Cần có object trạng thái theo upload ID, persistence hoặc một cơ chế session có vòng đời rõ.

**Điểm kiểm tra:** state phải sống bao lâu, có cần phục hồi sau restart, nhiều worker có truy cập không, và concurrency được quản lý ra sao. Nếu cần persistence, chỉ chuyển field sang local sẽ **làm mất chức năng**.

### 9.3. Cache và memoization

~~~typescript
class ConfigCatalog {
  private cachedConfig: Readonly<PriceConfig> | null = null;

  async load(): Promise<Readonly<PriceConfig>> {
    if (this.cachedConfig !== null) {
      return this.cachedConfig;
    }
    this.cachedConfig = await fetchPriceConfig();
    return this.cachedConfig;
  }
}
~~~

Các kiểu `PriceConfig` và hàm `fetchPriceConfig()` trong ví dụ là các dependency giả định. Field `cachedConfig` có **mục đích tồn tại qua nhiều lần gọi**: tái sử dụng kết quả. Không nên đổi nó thành local mà không đánh giá chi phí tải lại.

Tuy nhiên, cache cần có hợp đồng **khóa, phạm vi tenant/version, TTL, invalidation, xử lý lỗi và concurrency**. Nếu giá phụ thuộc tenant nhưng cache không phân biệt tenant, đây có thể là lỗi Global Data; giữ hay bỏ cache là quyết định độc lập với việc một field “chỉ đôi lúc có giá trị”.

### 9.4. UI state và component lifecycle

Một field `draftFormValue` trong UI có thể chủ ý duy trì giá trị qua nhiều render hoặc sự kiện. Local của event handler không thay được state đó. Ngược lại, một biến `const formattedLabel = format(value)` chỉ để render một lần có thể để local hoặc selector thuần. Cần xác định **render lifecycle và nơi dữ liệu phải được giữ**.

## 10. Khi refactoring có thể làm thay đổi hành vi

Chuyển `this.temp` sang local thường đơn giản về cú pháp, nhưng có các trường hợp thay đổi hợp đồng cần lưu ý.

| Rủi ro | Trước refactor | Khi chuyển thành local phải xác minh |
| --- | --- | --- |
| **Đọc sau khi method kết thúc** | Caller gọi `service.getLastResult()` | Có phải public API hợp lệ? Nếu có, cần thiết kế đường trả hoặc snapshot khác |
| **Nhiều method ở các thời điểm khác nhau** | `prepare()` và `finish()` chia state | Có thể chuyển thành một thao tác hay cần workflow state thật? |
| **Exception/early return** | Field còn giá trị cũ hoặc vừa cập nhật một phần | Hành vi lỗi cũ có phải hợp đồng hay bug? Không âm thầm đổi semantics không chủ đích |
| **Thứ tự side effect** | Gán field trước rồi gọi IO | Không đổi số lần hoặc thứ tự IO khi trích hàm |
| **Lazy computation** | Field chỉ được tính ở nhánh cần | Local có vô tình tính sớm ở mọi nhánh không? |
| **Chi phí tính lại** | Một field được memoize giữa nhiều lời gọi | Local có làm tải database hoặc thuật toán nặng lặp lại không? |
| **Serialization/persistence** | ORM hoặc JSON serializer đọc property | Xóa field có làm đổi schema/hợp đồng bên ngoài không? |
| **Mutable alias** | Field và caller cùng giữ một object | Local có còn dùng chung reference không? |
| **Vòng đời instance/DI** | Một instance cho mỗi request hay singleton | Lời gọi xen kẽ có thật sự dùng chung instance không? |
| **Reentrancy** | Callback trong method gọi lại chính service | Có cần local để chống ghi đè, và dependency có an toàn không? |

**Đánh giá đúng cần hiểu cả hành vi mong đợi và hành vi hiện có.** Một hành vi sai do stale field nên được ghi nhận là bug khi có bằng chứng; không coi việc sửa nó là refactoring bảo toàn mọi output lỗi của phiên bản cũ.

### 10.1. Tránh đổi công thức cùng lúc với đổi phạm vi biến

Trong ví dụ báo giá, chỉ chuyển các phép gán:

~~~typescript
// Giữ biểu thức cũ khi chuyển scope.
const discountedSubtotalVnd = Math.round(
  subtotalVnd * (1 - discountRate)
);
~~~

Nếu cùng PR thay thành cách làm tròn theo từng dòng hàng, đổi thứ tự cộng phí và thay nguồn tỷ giá, test thất bại sẽ khó quy nguyên nhân. Nên tách **refactor phạm vi state** khỏi **thay chính sách giá** khi có thể.

### 10.2. Async không đồng nghĩa mọi field phải local

`await` chỉ là một điểm có thể xen kẽ, không tự chứng minh field tạm đang sai. Cần xem method nào đọc/ghi cùng field, instance có thể được dùng đồng thời không và dữ liệu có thuộc một invocation không. Một service per-request có thể không bị cross-request, nhưng vẫn cần bảo vệ trước callback hoặc lặp lời gọi trên cùng instance.

### 10.3. Biến local không đồng nghĩa kết quả bất biến

~~~typescript
const workingLines = input.lines;
// Nếu input.lines là mảng mutable, reference vẫn có thể bị thay.
~~~

Hai lời gọi có thể nhận cùng object `lines` và một nơi sửa nó. Đổi field thành local **không clone mảng**. Nếu nghiệp vụ yêu cầu snapshot cố định, hãy chọn cơ chế copy/immutable data thích hợp, kiểm tra nested values và quyền sở hữu dữ liệu ở biên.

## 11. Phương pháp điều tra field trong codebase

Để quyết định có thay field tạm bằng local hay không, hãy tạo bảng **lần ghi – lần đọc – vòng đời**. Có thể review source code, call sites, DI scope và lịch sử PR; không cần viết refactoring ngay.

### 11.1. Bảy bước chẩn đoán

1. **Định danh field:** tên, kiểu, giá trị khởi tạo, quyền truy cập, class đang sở hữu.
2. **Liệt kê nơi ghi:** constructor, setter, method tính toán, callback, parser, ORM, event.
3. **Liệt kê nơi đọc:** method nào, ở nhánh nào, trước/sau `await`, có public getter không.
4. **Xác định vòng đời đúng:** một block, một invocation, nhiều method trong use case, một request, một workflow hay entity dài hạn.
5. **Kiểm tra đường lỗi:** exception, early return, retry, hủy thao tác, reentrancy, test chạy song song.
6. **Xác minh external contract:** JSON serialization, ORM, public API, plugin, logging/metrics hợp lệ.
7. **Chọn chuyển đổi nhỏ và test:** local, hàm trả giá trị, tham số tường minh, context theo thao tác hoặc giữ field nếu có lý do.

### 11.2. Mẫu ghi bằng chứng ngắn

~~~text
Field: QuoteService.subtotalVnd
Khởi tạo: 0 ở constructor
Ghi: mỗi lần quote(input) trước await rateFor()
Đọc: quote(input) sau await
Caller: web/mobile request dùng chung service instance

Ý nghĩa:
- Subtotal của đúng một lần tính báo giá
- Không có API hợp lệ đọc subtotal sau quote()

Nguy cơ:
- A tính subtotal 200000 rồi chờ rate;
  B ghi subtotal 100000; A tiếp tục dùng subtotal của B

Kiểm chứng:
- Deferred test cố định A-start / B-finish / A-resume
- Test giá và thứ tự gọi rateFor()

Hướng refactor:
- const subtotalVnd trong quote()
- Không đổi công thức, fee hoặc dependency call
- Test cùng một instance với hai request xen kẽ
~~~

Mẫu này cung cấp **lập luận nhân quả** chứ không chỉ nói “field có tên temp nên phải xóa”.

### 11.3. Những chỉ số chỉ nên dùng để tìm ứng viên

| Chỉ số/tín hiệu | Hữu ích để làm gì? | Giới hạn |
| --- | --- | --- |
| Field được đọc/ghi trong bao nhiêu method | Tìm field chỉ thuộc một thao tác | Một method vẫn có thể duy trì state lâu dài |
| Số lần reset field trong code | Tìm biến trung gian được tái sử dụng | Reset có thể là state machine hợp lệ |
| Tỷ lệ field `null`/default | Phát hiện trạng thái chỉ hợp lệ ở một nhánh | Optional domain state có thể đúng |
| Số điểm `await` giữa ghi và đọc | Ưu tiên xem race theo invocation | Dữ liệu stale vẫn có thể xảy ra không có async |
| Fan-in/callers của service | Ước lượng phạm vi ảnh hưởng | Singleton stateless nhiều caller có thể an toàn |
| Test phụ thuộc thứ tự hoặc cần reset instance | Phát hiện state bleed | Test fixture cũng có thể thiết kế kém |
| Code churn quanh field | Những thay đổi hay buộc cập nhật state | Thay đổi nhiều không tự chứng minh smell |
| Public uses/serialization của field | Ước lượng chi phí xóa field | Search nội bộ có thể bỏ sót consumer bên ngoài |

Không có ngưỡng “dùng trong một method thì tự động đưa về local”. Cần xem **ngữ nghĩa và hợp đồng thật**.

## 12. Kết hợp với Extract Function và các kỹ thuật refactoring khác

Đưa field về local là **thay đổi phạm vi sống**, nhưng đôi khi để thực hiện an toàn cần điều chỉnh cách chia method:

| Hoàn cảnh | Kỹ thuật cân nhắc | Tại sao? |
| --- | --- | --- |
| Field chỉ dùng trong một method | **Replace Field with Local Variable** | Thu hẹp phạm vi và bỏ state trên instance |
| Method A gán field, B đọc ngay trong một operation | **Extract Function**, trả dữ liệu, truyền tham số tường minh | Không dùng field như kênh truyền ngầm |
| Nhiều local cùng mô tả một kết quả nghiệp vụ | **Introduce Parameter Object / Value Object** phù hợp | Tạo khái niệm có nghĩa, không chỉ giấu tham số |
| Thuật toán phức tạp cần nhiều bước chia sẻ state nội bộ | **Replace Method with Method Object / Extract Class** theo thao tác | Có thể cô lập tính toán theo mỗi invocation |
| Field thực ra thuộc domain entity khác | **Move Method/Field** sau khi xác minh ownership | Đặt dữ liệu/hành vi gần invariant |
| Field là cache hợp lệ nhưng sai scope | Tách cache theo tenant/key hoặc đổi lifecycle | Giữ lợi ích cache nhưng tránh dữ liệu chéo |
| Field cần sống qua nhiều request | Workflow state/repository có ID và lifecycle | Local không thể thay persistence |
| Field là kết quả dẫn xuất không cần lưu | **Replace Field with Query** khi phép tính an toàn | Tránh đồng bộ giá trị trùng nhau, nhưng cân nhắc chi phí tính lại |

### 12.1. Replace Field with Query không phải mặc định

Nếu `totalVnd` luôn tính được từ các giá trị bất biến `subtotalVnd`, `discountVnd` và `deliveryFeeVnd`, có thể dùng một phép tính tại thời điểm cần thay vì giữ tổng dư thừa. Nhưng nếu giá trị được **chốt tại một thời điểm**, chính sách thay đổi hoặc phép tính có IO/chi phí lớn, tính lại có thể làm đổi kết quả và mất tính tái hiện. Phải xác định **snapshot và semantics** trước khi bỏ field.

### 12.2. Tách method nhưng giữ thứ tự side effect

Một method dài làm `reserve → save → notify` có thể chứa biến trung gian. Nếu trích bước tính giá thành hàm thuần và chuyển dữ liệu qua tham số, phải giữ những ràng buộc về giao dịch, lỗi và thứ tự. Không vì muốn bỏ `this.currentOrderId` mà tự cho client gọi `notify` trước `save`.

### 12.3. Không đẩy state sang biến module

~~~typescript
// Refactor sai: field tạm được chuyển thành global tạm.
let workingSubtotalVnd = 0;

function calculateQuote(lines: readonly OrderLine[]) {
  workingSubtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return workingSubtotalVnd;
}
~~~

Cách này chỉ chuyển state từ class sang **Global Data**, thường làm phạm vi truy cập rộng hơn và còn khó kiểm soát hơn. Biến đúng phải là local của lần tính, không phải một global có tên khác.

## 13. Quan hệ với các code smell trong module

| Code smell | Liên quan tới Temporary Field như thế nào? | Câu hỏi cần xác minh |
| --- | --- | --- |
| **Long Method** | Hàm dài tạo nhiều field để chia các bước, dù giá trị chỉ thuộc một invocation | Các bước có thể trích thành hàm trả giá trị mà giữ thứ tự không? |
| **Large Class** | Class chứa nhiều `currentX` của các nghiệp vụ không liên quan | Có nhiều lý do thay đổi và nhóm field độc lập không? |
| **Duplicate Code** | Nhiều luồng lặp đoạn reset `temp = 0` và tính cùng quy tắc | Có một chính sách được sao chép hay các giá trị tình cờ giống nhau? |
| **Feature Envy** | Method phải truy cập nhiều field tạm của object khác để tính | Hành vi nên ở object sở hữu dữ liệu hay một policy riêng? |
| **Shotgun Surgery** | Đổi một bước tính buộc sửa `prepare`, `compute`, `render` vì truyền state ngầm | Lịch sử thay đổi có thật sự buộc sửa nhiều nơi không? |
| **Global Data** | Field tạm nằm trong singleton dùng chung cho các request | Có tác động chéo khi gọi xen kẽ không? |
| **Data Class** | Object chỉ giữ field bị caller tự gán theo trình tự | Field là state miền hay dữ liệu trung gian của operation? |
| **Long Parameter List** | Truyền field thành tham số làm chữ ký dài hơn | Có nhóm dữ liệu nghiệp vụ thật để tạo context nhỏ không? |

Các smell trên có thể đi cùng nhau, nhưng cần **bằng chứng riêng**. Một service có ba field tạm không tự động là Large Class; một class lớn có nhiều field dài hạn hợp lệ không tự động có Temporary Field. Tương tự, sửa một field tạm không có nghĩa toàn bộ vấn đề concurrency của hệ thống đã được xử lý.

## 14. Những sai lầm thường gặp khi thay field bằng local

### Sai lầm A — Coi `null` là bằng chứng cần xóa

Ngày phát hành của hóa đơn chưa được phát hành có thể là `null` theo invariant miền. Nó không trở thành temporary field chỉ vì không phải lúc nào cũng được gán.

### Sai lầm B — Dùng local khi dữ liệu phải sống qua nhiều lời gọi

`UploadSession.receivedBytes` có thể dùng ở nhiều request độc lập. Local trong `startUpload()` không bảo toàn tiến độ; cần workflow state với danh tính và vòng đời rõ.

### Sai lầm C — Chuyển field thành local nhưng helper vẫn đọc `this.temp`

Refactor phải đi hết **mọi đường đọc/ghi**. Nếu method B vẫn đọc field, lời gọi khác vẫn có thể thấy giá trị cũ; cần đổi API helper sang nhận input hoặc trả output theo phạm vi thao tác.

### Sai lầm D — Thay field bằng biến global

Đưa `this.temp` lên module `let temp` thường làm vấn đề nghiêm trọng hơn. Phạm vi phải thu hẹp về invocation hoặc operation object đúng lifecycle, không mở rộng.

### Sai lầm E — Dùng một object context khổng lồ

`AllContext` chứa tenant, database, rate policy, currentCart, locale, user, cache và mọi dependency có thể chỉ là **global được truyền dưới tên khác**. Chỉ tạo context khi các giá trị có **ý nghĩa và vòng đời chung**, và chỉ expose những gì method cần.

### Sai lầm F — Cho rằng chỉ cần `const`

`const obj = sharedObj` không copy object; nested array/map vẫn mutable. Nếu nhiều lời gọi chia sẻ reference, cần mô hình ownership/snapshot rõ hơn.

### Sai lầm G — Làm lại công thức khi đang dọn field

Đổi làm tròn, thứ tự cộng phí, kiểu số hoặc điều kiện ưu đãi là thay đổi nghiệp vụ. Giữ các biểu thức cũ trong bước chuyển scope và test giá trị biên trước khi tối ưu riêng.

### Sai lầm H — Xóa field vì chỉ thấy một nơi dùng trong repo

Field có thể được ORM hydrate, serializer đọc, plugin hoặc client bên ngoài quan sát qua public API. Xác minh hợp đồng và dynamic access trước khi xóa.

### Sai lầm I — Dựa vào test chạy đơn lẻ

Test một lần gọi không phát hiện ảnh hưởng chéo giữa hai lời gọi. Cần test lặp, test khác thứ tự, và với bất đồng bộ cần lịch xen kẽ có kiểm soát.

## 15. Luyện chẩn đoán: field tạm hay trạng thái hợp lệ?

Ở mỗi tình huống, hãy trả lời: **field thuộc vòng đời nào, ai đọc/ghi, có thể đổi thành local không và cần test gì?**

### Tình huống A — Giá trị trung gian trong một method

`TaxCalculator` có `private taxableAmount = 0`. Method `calculate(order)` gán field từ một phép cộng, dùng nó hai dòng sau rồi trả thuế. Không method nào khác đọc field.

**Gợi ý:** Ứng viên **Temporary Field** rõ. Chuyển thành `const taxableAmount` trong `calculate()`, giữ công thức và rounding, test các đơn hàng tiêu biểu và biên. Không cần class mới.

### Tình huống B — Giá trị qua `await` trên singleton

`QuoteService` singleton gán `this.subtotalVnd`, chờ `await rates.rateFor()`, sau đó tính tiền từ field. Một request khác có thể gọi cùng service trong thời gian chờ.

**Gợi ý:** Field trung gian có scope rộng hơn operation; nguy cơ cross-request đã rõ. Dùng local của `quote()`, test deferred cho A chờ, B kết thúc, A tiếp tục. Nếu rates hoặc input còn mutable shared state, điều tra thêm.

### Tình huống C — Tiến độ upload nhiều request

`UploadSession` giữ `receivedChunks` và `lastUpdatedAt`, được đọc và ghi qua nhiều request cho cùng upload ID.

**Gợi ý:** Đây có thể là **trạng thái workflow hợp lệ**. Không thay bằng local một lần gọi. Cần xác định persistence, idempotency, concurrency và phân vùng theo upload ID.

### Tình huống D — Field cache chỉ đôi lúc có giá trị

`PriceCatalog` giữ `cachedRates` để tái sử dụng giữa các request, có TTL và key theo tenant/version, đã được test isolation.

**Gợi ý:** Có lý do giữ field theo cache lifecycle. Chưa đủ bằng chứng Temporary Field. Đánh giá invalidation, memory bound và tính đúng của key; không bỏ chỉ vì field ban đầu là `null`.

### Tình huống E — Hai method truyền dữ liệu qua field

`InvoicePrinter.print()` gọi `calculateTotal()` rồi `render()`, trong đó `calculateTotal()` gán `this.currentTotalVnd`, còn `render()` đọc field ấy. Không ai đọc sau `print()`.

**Gợi ý:** Cho `calculateTotalVnd` trả giá trị, giữ local trong `print()`, truyền vào `render()`. Test output, empty lines và các trường hợp có phần lẻ hoặc formatting theo contract.

### Tình huống F — UI form chưa gửi

Một component giữ `draftEmail` qua nhiều lần gõ và render, chỉ gửi khi nhấn Submit.

**Gợi ý:** Đây là **UI state dài hơn một callback**, không phải biến tạm của một event. Không thể thay bằng local trong `onChange`. Cần theo framework state lifecycle và ràng buộc dữ liệu nhạy cảm.

### Tình huống G — Giá trị local nhưng dùng chung mảng

Hai lời gọi `quote()` đều nhận cùng một `lines` array, một collaborator sắp xếp `lines` tại chỗ. Service không còn field tạm.

**Gợi ý:** Refactor field đã giải quyết **một nguồn** ảnh hưởng chéo, nhưng shared reference vẫn gây lỗi. Cần ownership, immutable input hoặc copy có chủ đích, test phát hiện mutation; đừng cho rằng mọi local đều cô lập sâu.

### Tình huống H — Snapshot hóa đơn đã phát hành

`Order` giữ `quotedTotalVnd` sau khi checkout để đối chiếu sau này, dù giá tính lại theo biểu giá mới có thể khác.

**Gợi ý:** Đây là **snapshot nghiệp vụ có giá trị dài hạn**, không phải temporary field. Nếu chuyển thành hàm truy vấn biểu giá hiện hành, có thể làm sai lịch sử giao dịch. Bảo vệ bằng test tái hiện order sau khi policy thay đổi.

### Tình huống I — Tính lại một giá trị đắt đỏ

`RecommendationService` giữ kết quả tính mô hình mất nhiều tài nguyên để tái dùng cho các lời gọi cùng version, nhưng không rõ cache key hay invalidation.

**Gợi ý:** Chưa thể chỉ định “bỏ field, dùng local”. Cần xác minh nó là cache có chủ đích và có hợp đồng đúng về version, user/tenant, TTL, concurrency. Có thể cần cache chuẩn thay vì field đơn lẻ; chuyển sang local có thể tăng chi phí lớn.

## 16. Quy trình thực hiện refactoring trong dự án

Một quy trình có thể review và rollback:

1. **Kiểm tra call graph và scope của instance.** Class dùng trong request, singleton hay được tạo mới mỗi lần? Field được reader nào sử dụng?
2. **Ghi lại hợp đồng.** Các công thức, input/output, exception, sequence IO, API public và dữ liệu đã lưu.
3. **Xác định ý nghĩa field.** Nó thuộc invocation, domain entity, workflow, cache hay transaction?
4. **Viết test bảo vệ.** Trường hợp chính, biên, nhiều lời gọi cùng instance, và interleaving nếu có `await`.
5. **Chuyển field đơn giản trước.** Thay `this.subtotalVnd = ...` bằng `const subtotalVnd = ...`, cập nhật đúng nơi đọc trong method.
6. **Khi field nối nhiều method, đổi đường truyền.** Cho helper trả dữ liệu hoặc nhận tham số, giữ một local ở method điều phối.
7. **Nếu cần state dài hơn invocation, thiết kế scope rõ.** Operation context, domain entity, workflow repository hoặc cache theo hợp đồng; không ép local.
8. **Rà soát nơi dùng public/dynamic.** ORM, serializer, reflection, plugin và consumer ngoài nếu có.
9. **Chạy test/typecheck/integration phù hợp** và đọc diff để xác nhận không đổi công thức hay thứ tự IO.
10. **Đánh giá lợi ích thực.** Giảm đường ghi/đọc state ngầm, không còn test phụ thuộc thứ tự, caller không bị ảnh hưởng lẫn nhau.

Đừng đo thành công chỉ bằng “đã xóa ba field”. Nếu sau refactor tính tiền bị gọi lại nhiều lần, lộ dependency kỹ thuật hoặc làm class nhận thành **Large Class**, cần xem lại thiết kế.

### 16.1. Tiêu chí hoàn thành cụ thể cho ví dụ báo giá

~~~text
Hành vi:
- STANDARD/LOCAL: 200000 VND với subtotal 200000
- GOLD/LOCAL: 180000 VND
- GOLD/REMOTE: 230000 VND
- STANDARD/REMOTE: 250000 VND

Scope:
- Không còn subtotalVnd/discountedSubtotalVnd/deliveryFeeVnd
  là mutable field của QuoteService
- Mỗi invocation giữ giá trị trung gian của riêng nó

Concurrency:
- Test A chờ rateFor("GOLD")
- Test B hoàn thành rateFor("STANDARD") trên cùng service
- A tiếp tục và vẫn cho 230000 VND, không đọc subtotal của B

Tương thích:
- quote(input) vẫn trả Promise<number>
- rateFor() vẫn được gọi đúng một lần/lời gọi
- Không thay chính sách phí và discount rounding
~~~

## 17. Checklist cuối bài

- [ ] Field này đại diện **trạng thái bền vững** hay chỉ **giá trị trung gian một lần xử lý**?
- [ ] Tôi đã liệt kê **mọi nơi ghi và đọc**, kể cả getter, callback, ORM và serializer chưa?
- [ ] Có cần đọc field **sau khi invocation kết thúc** không?
- [ ] Nếu có `await`, cùng instance có thể nhận hai lời gọi xen kẽ không?
- [ ] Biến local có thật sự tách giá trị, hay vẫn giữ reference tới mutable object dùng chung?
- [ ] Nếu nhiều helper cần kết quả, có thể dùng **return value/tham số tường minh** thay field không?
- [ ] Nếu nhiều local tạo một khái niệm nghiệp vụ, có cần một context/value object nhỏ đúng scope không?
- [ ] Có vô tình xóa cache, workflow state, domain snapshot hoặc dữ liệu cần giữ qua nhiều lần gọi không?
- [ ] Việc đổi scope có giữ công thức, làm tròn, exception và thứ tự side effect không?
- [ ] Có test nhiều lời gọi trên cùng instance và interleaving xác định nếu rủi ro concurrency tồn tại không?
- [ ] API, serialization, persistence và public getter có bị ảnh hưởng không?
- [ ] Việc đơn giản hóa có thực sự giảm **trạng thái ngầm và chi phí bảo trì**, thay vì chuyển nó sang global hoặc class lớn khác không?

**Điều cần nhớ:** Temporary Field là tín hiệu **vòng đời dữ liệu đang rộng hơn nhu cầu sử dụng**. Khi một giá trị chỉ phục vụ một phép tính, đưa nó về **biến cục bộ của invocation** giúp giảm state ngầm, đơn giản hóa việc đọc code và tránh ảnh hưởng chéo trên object dùng chung. Nhưng không phải field nào đôi lúc mới có giá trị cũng là smell: **cache, workflow và trạng thái miền** có thể cần sống qua nhiều lời gọi. Hãy xác minh quyền sở hữu, phạm vi, thời điểm đọc/ghi và hợp đồng hiện hữu; refactor theo nguyên nhân thực, bảo vệ bằng test và chỉ giữ trạng thái nơi nó thực sự thuộc về.
