# Theo dõi thay đổi buộc tạo lớp tương ứng ở nhiều nhánh

Một đội phát triển phần mềm quản lý thuê bao có ba cây lớp: `SubscriptionPlan` để biểu diễn gói dịch vụ, `PlanPriceCalculator` để tính phí và `PlanPresenter` để dựng nhãn hiển thị. Khi thêm gói `STUDENT`, nhóm không chỉ thêm `StudentPlan`: họ còn buộc tạo `StudentPriceCalculator`, `StudentPresenter` và cập nhật đoạn mã ghép ba lớp tương ứng. Một người quên cập nhật nhánh hiển thị, khiến hóa đơn tính theo gói mới nhưng màn hình báo “không hỗ trợ”. Việc mỗi loại mới **đòi một tập lớp song song** đã trở thành rủi ro bảo trì.

Hiện tượng này là ứng viên của **Parallel Inheritance Hierarchies** (*các phân cấp kế thừa song song*): khi mở rộng một phân cấp, ta gần như luôn phải mở rộng một hoặc nhiều phân cấp khác bằng **các lớp tương ứng một-một**. Mùi thiết kế không nằm ở việc “có nhiều cây kế thừa” mà ở **sự lệ thuộc giữa những trục biến thiên đáng lẽ phải được mô hình hóa rõ hơn**. Một thay đổi nghiệp vụ tưởng như thuộc một khái niệm lại lan sang hàng loạt nhánh, tăng nguy cơ bỏ sót, sai cặp và chi phí hiểu hệ thống.

Tuy nhiên, không phải mọi cặp lớp cùng xuất hiện là code smell. Một `CreateOrderCommand` và `CreateOrderHandler` có thể tồn tại theo hợp đồng CQRS có chủ đích; một AST và tập Visitor có đánh đổi mở rộng đã biết; một domain entity và repository có trách nhiệm khác nhau. Chúng ta cần **theo dõi lịch sử thay đổi, quan hệ phụ thuộc và lý do tạo lớp**, không kết luận bằng tên lớp giống nhau.

Bài thuộc chương **Phân cấp song song** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Theo mục tiêu module, người học nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp thay vì thay đổi máy móc. Bài này đi sâu vào **cách phát hiện các yêu cầu buộc tạo lớp tương ứng ở nhiều nhánh**, xây bản đồ thay đổi và xử lý đúng nguyên nhân.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác **Parallel Inheritance Hierarchies** và phân biệt nó với nhiều cây lớp tồn tại độc lập.
2. Theo dõi một yêu cầu thêm biến thể từ **lớp miền → lớp tính toán → lớp trình bày → factory/registry → test** để thấy các lớp được tạo theo cặp.
3. Phân tích **ma trận thay đổi**, mối ghép một-một, *co-change* và chi phí mỗi lần mở rộng để có bằng chứng thay vì dựa vào cảm giác.
4. Phân biệt **thay đổi đồng bộ do abstraction sai** với sự phối hợp có chủ đích giữa domain, persistence, API và plugin.
5. Chọn kỹ thuật theo ngữ cảnh: **Move Method, Replace Subclass with Fields, Extract Class/Policy, composition, bảng cấu hình có kiểu, registry theo khả năng**.
6. Refactor mà vẫn giữ **giá trị tính toán, public API, policy version, error semantics và test**.
7. Biết khi nào **không nên hợp nhất phân cấp** vì các nhánh thật sự độc lập hoặc có hợp đồng mở rộng khác nhau.

## 1. Phân cấp song song là gì?

Giả sử ta có hai họ lớp:

~~~text
SubscriptionPlan
├─ BasicPlan
├─ TeamPlan
└─ StudentPlan

PlanPriceCalculator
├─ BasicPriceCalculator
├─ TeamPriceCalculator
└─ StudentPriceCalculator
~~~

Nếu **mỗi lần thêm một lớp con của `SubscriptionPlan`**, lập trình viên **phải** thêm lớp con tương ứng vào `PlanPriceCalculator`, đây là một tín hiệu mạnh. Thường còn có cây thứ ba:

~~~text
PlanPresenter
├─ BasicPlanPresenter
├─ TeamPlanPresenter
└─ StudentPlanPresenter
~~~

Một loại `Student` được biểu diễn **lặp lại trong nhiều hệ thống phân loại**. Câu hỏi phải đặt ra là: **Ba trục biến thiên này có thực sự độc lập không, hay chỉ đang tách một đặc tả gói duy nhất thành ba hệ phân cấp phải cập nhật đồng bộ?**

### 1.1. Phân biệt ba hiện tượng

| Hiện tượng | Dấu hiệu | Khi nào đáng lo? |
| --- | --- | --- |
| **Nhiều phân cấp độc lập** | Cây `PaymentMethod` và cây `NotificationChannel` phát triển riêng | Không phải smell chỉ vì cùng tồn tại |
| **Các phân cấp song song** | `XBasic` thường đi với `YBasic`, `ZBasic`; loại mới kéo thêm lớp ở mọi cây | Khi không thể mở rộng một trục mà không sửa các trục khác |
| **Nhiều lớp cho một use case** | Command, handler, serializer, test cùng được tạo | Có thể là kiến trúc hợp lệ; phải xem trách nhiệm/hợp đồng |

**Không dùng phép đếm số lớp để kết luận.** Hai cây với hai cặp tương ứng nhưng có lịch sử sửa đồng thời và sai sót thực tế có thể đáng điều tra hơn năm cây có nhiều lớp nhưng biến thể độc lập.

### 1.2. Nơi xuất hiện mùi thiết kế

Mùi thường lộ ra khi một yêu cầu nhỏ:

- Buộc mở nhiều nhánh `switch` hoặc `instanceof` để ghép **đúng các lớp theo tên**.
- Yêu cầu tạo cùng một hậu tố `Basic`, `Team`, `Student` trong các cây không có trách nhiệm độc lập rõ.
- Bắt sửa factory/DI registration, schema hoặc bộ test ở nhiều nơi chỉ để “cho hệ thống biết biến thể mới tồn tại”.
- Khi thay một thuộc tính cấu hình, cần sửa nhiều lớp vì cùng thông tin đã bị sao chép.
- Có lỗi “chọn nhầm calculator của plan khác” hoặc “quên đăng ký presenter tương ứng”.

Một yêu cầu có thể hợp lý khi đụng nhiều hệ thống; điều cần tìm là **phần thay đổi bắt buộc chỉ vì cấu trúc phân cấp bị nhân đôi**, không phải mọi file nằm trong PR.

## 2. Mô hình thay đổi: một trục biến thiên bị nhân bản

Hình dung dữ liệu miền có **trục biến thiên** `PlanCode = BASIC | TEAM | STUDENT`. Tính phí và nhãn hiển thị đều phụ thuộc plan, nhưng nếu mỗi chức năng triển khai lại **một hierarchy theo cùng trục** thì ta có ma trận lớp:

| Biến thể gói | Lớp miền | Lớp tính phí | Lớp hiển thị | Bước ghép cặp |
| --- | --- | --- | --- | --- |
| BASIC | `BasicPlan` | `BasicPriceCalculator` | `BasicPlanPresenter` | Chọn bộ BASIC |
| TEAM | `TeamPlan` | `TeamPriceCalculator` | `TeamPlanPresenter` | Chọn bộ TEAM |
| STUDENT | `StudentPlan` | `StudentPriceCalculator` | `StudentPlanPresenter` | Chọn bộ STUDENT |

Đây không phải bằng chứng chắc chắn tự thân. Hãy xác minh: `BasicPriceCalculator` có quy tắc thật riêng không? `BasicPlanPresenter` có hợp đồng UI độc lập không? Hay cả hai chỉ chứa vài hằng số của cùng gói BASIC và có thể nhận **một `PlanDefinition`**?

### 2.1. Cấu trúc phụ thuộc dễ gây lỗi

~~~mermaid
flowchart LR
  REQ["Thêm gói STUDENT"] --> P["StudentPlan"]
  REQ --> C["StudentPriceCalculator"]
  REQ --> V["StudentPlanPresenter"]
  P --> R["Factory: ghép đúng bộ Student"]
  C --> R
  V --> R
  R --> T["Caller: báo giá + trình bày"]
~~~

Một thay đổi **cùng một loại gói** đang được triển khai bằng nhiều lớp tương ứng. Nhánh `Factory` thường bộc lộ coupling: nó cần biết đồng thời **tên cụ thể của nhiều phân cấp**. Khi loại gói xuất hiện thêm, factory dễ trở thành nơi tạo **Shotgun Surgery**.

### 2.2. “Song song” nói đến cách chúng **thay đổi cùng nhau**

Không phải `BasicPlan` và `BasicPriceCalculator` có tên giống nhau thì tự động là smell. Bằng chứng có ý nghĩa hơn:

1. Các PR thêm gói đều tạo một **tập lớp tương ứng**.
2. Lớp mới không có hành vi mới đáng kể, chỉ mang vài giá trị hoặc forward.
3. Factory ghép lớp bằng `instanceof`/string convention.
4. Lỗi production/test thường xuất phát từ **thiếu một nhánh hoặc chọn nhầm cặp**.
5. Người bảo trì không thể nêu lý do mỗi hierarchy phải tiến hóa cùng trục loại gói.

Đó là lý do bài này yêu cầu **theo dõi thay đổi buộc tạo lớp tương ứng**, không chỉ xem sơ đồ kế thừa tại một thời điểm.

## 3. Ví dụ xuyên suốt: ba họ lớp gắn chặt vào loại gói

Giả sử hệ thống quản lý thuê bao có hai gói ban đầu:

- `BASIC`: tên hiển thị “Cơ bản”, phí nền **100.000 VND/tháng**, bao gồm **1 tài khoản sử dụng**, mỗi tài khoản thêm **40.000 VND**.
- `TEAM`: tên hiển thị “Nhóm”, phí nền **300.000 VND/tháng**, bao gồm **5 tài khoản sử dụng**, mỗi tài khoản thêm **30.000 VND**.

Giá trị và tên chỉ là **đặc tả minh họa** của bài, không phải dữ liệu sản phẩm thực. Trong ví dụ, số tài khoản dùng `seats` là số nguyên dương, giá tính bằng VND nguyên và **chưa bao gồm thuế, chiết khấu, phí theo ngày, policy version hoặc thay đổi giữa kỳ**. Nếu nghiệp vụ thực có các chiều đó, cần mô hình riêng và test theo hợp đồng thật.

### 3.1. Cây 1: các loại gói

~~~typescript
abstract class SubscriptionPlan {
  abstract readonly code: "BASIC" | "TEAM";
}

class BasicPlan extends SubscriptionPlan {
  readonly code = "BASIC" as const;
}

class TeamPlan extends SubscriptionPlan {
  readonly code = "TEAM" as const;
}
~~~

Cây này gần như không có hành vi; hai subclass chỉ khác tên. Nó có thể là ứng viên **Replace Subclass with Fields** nếu bản chất gói chỉ là **dữ liệu cấu hình**.

### 3.2. Cây 2: mỗi loại gói có một calculator

~~~typescript
abstract class PlanPriceCalculator {
  abstract monthlyFeeVnd(seats: number): number;
}

class BasicPriceCalculator extends PlanPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return 100_000 + Math.max(0, seats - 1) * 40_000;
  }
}

class TeamPriceCalculator extends PlanPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return 300_000 + Math.max(0, seats - 5) * 30_000;
  }
}
~~~

Hai subclass khác nhau ở **ba tham số** (`baseFeeVnd`, `includedSeats`, `additionalSeatFeeVnd`) nhưng dùng **cùng một công thức**. Tạo class cho mỗi bộ tham số có thể không đem lại khả năng mở rộng thuật toán thực sự.

### 3.3. Cây 3: mỗi gói có một presenter

~~~typescript
abstract class PlanPresenter {
  abstract titleVi(): string;
}

class BasicPlanPresenter extends PlanPresenter {
  titleVi(): string {
    return "Cơ bản";
  }
}

class TeamPlanPresenter extends PlanPresenter {
  titleVi(): string {
    return "Nhóm";
  }
}
~~~

Hai presenter chỉ trả hằng chuỗi; chưa có thuật toán trình bày riêng, localization runtime hay contract UI khác. Một class mới chỉ để giữ một tên có thể là **Lazy Element/Speculative Generality**, và còn góp phần tạo hierarchy thứ ba.

### 3.4. Điểm ghép tạo phụ thuộc cứng giữa các cây

~~~typescript
type PlanParts = Readonly<{
  price: PlanPriceCalculator;
  presenter: PlanPresenter;
}>;

function resolvePlanParts(plan: SubscriptionPlan): PlanParts {
  if (plan instanceof BasicPlan) {
    return {
      price: new BasicPriceCalculator(),
      presenter: new BasicPlanPresenter()
    };
  }
  if (plan instanceof TeamPlan) {
    return {
      price: new TeamPriceCalculator(),
      presenter: new TeamPlanPresenter()
    };
  }
  throw new Error("Unsupported plan");
}

function assertSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
}

function monthlyOffer(
  plan: SubscriptionPlan,
  seats: number
): Readonly<{ titleVi: string; feeVnd: number }> {
  assertSeats(seats);
  const parts = resolvePlanParts(plan);
  const feeVnd = parts.price.monthlyFeeVnd(seats);
  if (!Number.isSafeInteger(feeVnd)) {
    throw new Error("Fee exceeds safe integer range");
  }
  return {
    titleVi: parts.presenter.titleVi(),
    feeVnd
  };
}

// monthlyOffer(new BasicPlan(), 2)
//   = { titleVi: "Cơ bản", feeVnd: 140000 }
// monthlyOffer(new TeamPlan(), 7)
//   = { titleVi: "Nhóm", feeVnd: 360000 }
~~~

Để thêm `STUDENT`, người sửa phải biết **đúng lớp tương ứng của từng cây** và cập nhật `resolvePlanParts`. Nếu chỉ tạo `StudentPlan` mà không sửa resolver, code có thể compile ở một số cấu trúc factory runtime nhưng `monthlyOffer()` sẽ ném `Unsupported plan`. Nếu copy-paste nhầm `TeamPriceCalculator`, chương trình có thể **trả giá sai nhưng không lỗi**.

**Phạm vi ví dụ:** Các snippet trước refactoring ghép thành một file/module minh họa. Code production có thể trải ở nhiều file; vị trí vật lý không làm thay đổi bản chất “mỗi biến thể buộc có các lớp đồng hành”.

## 4. Theo dõi một thay đổi cụ thể: thêm gói STUDENT

Giả sử product owner yêu cầu một gói mới:

~~~text
PlanCode: STUDENT
Nhãn tiếng Việt: Sinh viên
Phí nền: 80.000 VND/tháng
Bao gồm: 1 seat
Thêm mỗi seat: 20.000 VND
~~~

Trong thiết kế ba phân cấp, một PR thường phải làm:

1. Tạo `StudentPlan extends SubscriptionPlan`.
2. Cập nhật union `code` nếu nó đang liệt kê kiểu plan.
3. Tạo `StudentPriceCalculator extends PlanPriceCalculator`.
4. Tạo `StudentPlanPresenter extends PlanPresenter`.
5. Thêm nhánh `StudentPlan` trong `resolvePlanParts`.
6. Đăng ký các class vào DI/factory/serializer nếu kiến trúc yêu cầu.
7. Thêm test giá và title, kiểm tra parser/API nhận giá trị mới.
8. Xác minh việc chọn đúng **bộ lớp STUDENT** ở runtime.

Không phải tất cả các bước đều là lãng phí. **Mở rộng kiểu đầu vào, cập nhật hợp đồng API và viết test** cho sản phẩm mới là công việc đúng. Phần đáng nghi là **ba class mới chỉ để lặp lại cùng một trục `PlanCode`**, cộng với bước ghép cặp dễ sai.

### 4.1. Chi phí phát sinh vì từng nhánh

| Việc khi thêm STUDENT | Bắt buộc vì yêu cầu nghiệp vụ? | Bắt buộc vì cấu trúc hiện tại? |
| --- | --- | --- |
| Xác định mức phí và quyền sử dụng | Có | Không |
| Xác định tên hiển thị | Có | Không |
| Xác thực code gói ở API và DB | Có thể có | Không |
| Viết fixture cho số seat biên | Có | Không |
| Tạo `StudentPlan` không có logic | Không nhất thiết | Có |
| Tạo `StudentPriceCalculator` chỉ chứa cùng công thức | Không nhất thiết | Có |
| Tạo `StudentPlanPresenter` chỉ trả chuỗi | Không nhất thiết | Có |
| Gắn ba class đúng cặp trong factory | Không nhất thiết | Có |

Ma trận phân biệt hai loại chi phí: **thêm tính năng đúng nghĩa** và **bảo trì cấu trúc song song**. Chỉ loại bỏ nhóm chi phí thứ hai khi refactor được chứng minh an toàn.

### 4.2. Bằng chứng sự phụ thuộc trong lịch sử

Ví dụ một bảng tổng hợp PR *giả định* (không phải dữ liệu từ dự án người học):

| Thay đổi | `Plan` subclass | `PriceCalculator` subclass | `PlanPresenter` subclass | Resolver |
| --- | --- | --- | --- | --- |
| Thêm BASIC | Tạo | Tạo | Tạo | Thêm cặp |
| Thêm TEAM | Tạo | Tạo | Tạo | Thêm cặp |
| Thêm STUDENT | Tạo | Tạo | Tạo | Thêm cặp |
| Đổi phí TEAM từ 30k lên 32k/seat | Không | Sửa | Không | Không |
| Đổi nhãn TEAM theo hướng dẫn nội dung | Không | Không | Sửa | Không |

Ba dòng đầu là **co-change theo loại gói** rất mạnh; hai dòng sau cho thấy phần phí và trình bày **có khả năng thay độc lập về chi tiết**. Kết luận cần tinh tế: có thể nên dùng **một bản đặc tả gói chung**, nhưng vẫn giữ **hàm tính tiền và formatter** là hai trách nhiệm khác nhau. Gộp cả tính tiền lẫn render UI vào `SubscriptionPlan` chỉ để giảm class có thể tạo **Large Class** hoặc coupling sai tầng.

## 5. Quy trình phát hiện bằng change history và dependency map

Không nên chỉ nhìn cấu trúc lớp tại một commit. Hãy chọn một **cụm thay đổi đại diện**:

1. Tìm một PR thêm **biến thể miền mới**, ví dụ một `PlanCode`, loại sản phẩm hoặc phương thức thanh toán.
2. Liệt kê các **class mới được tạo theo cùng hậu tố hoặc cùng ID biến thể**.
3. Lập bảng lớp nào được thêm, sửa, đổi registry, hoặc chỉ đổi test.
4. Đọc hành vi mỗi class: **thuật toán riêng** hay chỉ giá trị/config/ủy quyền?
5. Xác định nơi **ghép các lớp** (factory, resolver, switch, DI, naming convention).
6. Xem các PR sau đó: khi sửa một nhánh, những lớp khác có tiếp tục buộc phải đổi theo không?
7. So sánh với yêu cầu nghiệp vụ và hợp đồng bên ngoài để phân biệt **bắt buộc vì tính năng** với **bắt buộc vì cấu trúc**.
8. Ghi kết luận và mức chắc chắn: đã có bug bỏ sót hay mới là nguy cơ?

Không cần đặt ngưỡng “ba PR cùng đổi là smell”. Với phần mềm ít release, **một yêu cầu bị bỏ sót làm sai giá tiền hoặc quyền truy cập** có thể đã là bằng chứng đáng kể. Với framework code-gen chủ ý tạo class cùng tên ở nhiều layer, phải hiểu **quy ước và ranh giới của framework** trước khi quy kết.

### 5.1. Bản đồ phụ thuộc nên đọc như thế nào?

~~~mermaid
flowchart TD
  API["PlanCode từ API"] --> PLAN["Cây SubscriptionPlan"]
  PLAN --> FACT["Resolver theo instanceof/code"]
  FACT --> PRICING["Cây PlanPriceCalculator"]
  FACT --> PRESENT["Cây PlanPresenter"]
  PRICING --> PRICE["Phí hàng tháng"]
  PRESENT --> LABEL["Nhãn hiển thị"]
~~~

Nếu **phân cấp Plan** chỉ biểu thị code, và hai cây kia chỉ lặp thông tin của code, thiết kế có thể đang **nhân đôi trục biến thiên**. Trong khi đó, nếu `PlanPriceCalculator` là một hệ thống thuật toán phức tạp được phát hành riêng và `PlanPresenter` là plugin localization độc lập, sự tách biệt có thể được biện minh. Khác biệt nằm ở **hành vi và ranh giới**, không ở sơ đồ đẹp hay xấu.

### 5.2. Các câu hỏi review mang tính chứng minh

| Câu hỏi | Bằng chứng nghiêng về smell | Bằng chứng nghiêng về giữ |
| --- | --- | --- |
| Có thêm loại A mà không thêm loại A ở các cây khác được không? | Không, phải có mọi class đồng hành | Có, mỗi nhánh có extension riêng |
| Các class đồng hành có logic riêng không? | Chỉ trả hằng hoặc cùng công thức khác tham số | Workflow, dependency và invariant riêng |
| Có factory ghép cặp bằng tên/`instanceof` không? | Có, lặp ở nhiều nơi | Có registry công khai với ràng buộc được test |
| Có lỗi do thiếu cặp không? | Có incident/test regression | Chưa có lỗi, nhưng còn cần xem cost |
| Có consumer ngoài phụ thuộc các subtype không? | Không, chỉ nội bộ | Có public SDK/extension point |
| Đổi policy có thể diễn đạt bằng data có kiểu không? | Có, không mất semantics | Không, hành vi khác hẳn nhau |
| Ai sở hữu từng trục thay đổi? | Một owner, cùng release | Các owner/version phát hành độc lập |

**“Chưa có lỗi” không chứng minh thiết kế tốt.** Cũng như vậy, “có ba lớp” không chứng minh thiết kế xấu. Bằng chứng cần gồm rủi ro bị ép sửa đồng bộ, lợi ích thực của abstraction và hợp đồng mà consumer dựa vào.

## 6. Sửa đúng nguyên nhân: tách trục biến thiên khỏi số lượng lớp

Trong ví dụ, ba cây đang chạy theo **cùng một `PlanCode`**. Nhưng phân tích hành vi cho thấy:

- `SubscriptionPlan` subclass **chỉ đánh dấu code**, không có invariant riêng.
- `PlanPriceCalculator` subclass **dùng cùng công thức** với tham số khác.
- `PlanPresenter` subclass **chỉ cung cấp tên hiển thị**.

Do đó, có thể thay **ba phân cấp song song** bằng **một bộ đặc tả có kiểu** và các **hàm chịu trách nhiệm riêng**.

Chuyển từ câu hỏi “mỗi loại cần ba class gì?” sang “**mỗi loại có những dữ kiện gì, và những thuật toán chung nào sử dụng dữ kiện ấy?**”

### 6.1. Mô hình dữ liệu thay vì lớp con

~~~typescript
type PlanCode = "BASIC" | "TEAM";

type PlanDefinition = Readonly<{
  code: PlanCode;
  titleVi: string;
  baseFeeVnd: number;
  includedSeats: number;
  additionalSeatFeeVnd: number;
}>;

const PLAN_DEFINITIONS: Readonly<
  Record<PlanCode, PlanDefinition>
> = {
  BASIC: {
    code: "BASIC",
    titleVi: "Cơ bản",
    baseFeeVnd: 100_000,
    includedSeats: 1,
    additionalSeatFeeVnd: 40_000
  },
  TEAM: {
    code: "TEAM",
    titleVi: "Nhóm",
    baseFeeVnd: 300_000,
    includedSeats: 5,
    additionalSeatFeeVnd: 30_000
  }
};
~~~

`Record<PlanCode, PlanDefinition>` giúp compiler kiểm tra **mọi key đã công bố** có definition. Nhưng kiểu `PlanDefinition` cho phép một record có `code` không trùng key về mặt cấu trúc; nếu cần khóa chặt tính nhất quán, có thể dùng mapped type với `code: K` hoặc validation thích hợp.

Trong triển khai thật, object `Readonly` ở TypeScript **không tự deep-freeze runtime**. Đừng export một bảng mutable mà request khác có thể thay đổi tùy ý, nhất là khi policy tính tiền. Có thể giữ bảng riêng trong module và trả value/snapshot được kiểm soát hoặc load immutable policy version.

### 6.2. Tính tiền không cần một subclass cho mỗi bộ tham số

~~~typescript
function assertSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
}

function monthlyFeeVnd(
  definition: PlanDefinition,
  seats: number
): number {
  assertSeats(seats);
  const extraSeats = Math.max(0, seats - definition.includedSeats);
  const amount =
    definition.baseFeeVnd +
    extraSeats * definition.additionalSeatFeeVnd;

  if (!Number.isSafeInteger(amount) || amount < 0) {
    throw new Error("Fee exceeds safe integer range");
  }
  return amount;
}

function offerForPlan(
  code: PlanCode,
  seats: number
): Readonly<{ titleVi: string; feeVnd: number }> {
  const definition = PLAN_DEFINITIONS[code];
  return {
    titleVi: definition.titleVi,
    feeVnd: monthlyFeeVnd(definition, seats)
  };
}

// offerForPlan("BASIC", 2)
//   -> { titleVi: "Cơ bản", feeVnd: 140000 }
// offerForPlan("TEAM", 7)
//   -> { titleVi: "Nhóm", feeVnd: 360000 }
~~~

`monthlyFeeVnd` sở hữu **thuật toán tính**; `PlanDefinition` sở hữu **các hệ số của gói**; `offerForPlan` **kết hợp dữ liệu** cho caller. Không còn class `BasicPriceCalculator`, `TeamPriceCalculator` và `BasicPlanPresenter` chỉ để đi theo từng biến thể.

**Lưu ý về cấu trúc code ví dụ:** Các snippet trước/sau trong bài là **hai phiên bản thiết kế thay thế nhau**, không được dán nguyên cả hai vào cùng một TypeScript module vì có tên `assertSeats` và `PlanCode` được khai báo lại. Trong dự án thật, hãy dùng module/export/import riêng, không nhân bản định nghĩa.

### 6.3. Nhập dữ liệu runtime vẫn phải validate

Khi dữ liệu đến từ API/DB/event, TypeScript union không ngăn giá trị lạ ở runtime:

~~~typescript
function parsePlanCode(raw: unknown): PlanCode {
  if (raw === "BASIC" || raw === "TEAM") {
    return raw;
  }
  throw new Error("Unsupported plan");
}

// Không làm thế này với input chưa tin cậy:
// const code = request.plan as PlanCode;
~~~

Một `Record<PlanCode, ...>` chỉ bảo vệ compile-time, không đảm bảo `PLAN_DEFINITIONS[raw]` tồn tại nếu `raw` đến từ JSON và bị ép kiểu. Xác thực ở **ranh giới dữ liệu** là trách nhiệm riêng, không tự xuất hiện khi bỏ phân cấp.

### 6.4. Mở rộng thêm STUDENT sau refactor

Sau khi owner phê duyệt gói mới, thay đổi gồm:

1. Thêm `"STUDENT"` vào `PlanCode`.
2. Thêm một `PlanDefinition` STUDENT với mức phí và nhãn đã xác minh.
3. Cập nhật parser/API schema, visibility/authorization và các consumer liên quan nếu gói mới được công bố.
4. Bổ sung test cho STUDENT, biên và bất biến nghiệp vụ.

Ví dụ mục dữ liệu mới:

~~~typescript
const studentDefinition = {
  code: "STUDENT",
  titleVi: "Sinh viên",
  baseFeeVnd: 80_000,
  includedSeats: 1,
  additionalSeatFeeVnd: 20_000
} as const;

// Khi mở rộng PlanCode và PLAN_DEFINITIONS ở thiết kế sau,
// dùng studentDefinition cho key STUDENT, rồi cập nhật parser/test.
// Không cần tạo StudentPlan + StudentPriceCalculator
// + StudentPlanPresenter chỉ để lặp cùng một trục loại gói.
~~~

Không tuyên bố “mỗi gói mới chỉ sửa đúng một dòng”. Những **điểm tích hợp có hợp đồng thật** vẫn cần thay: API, quyền bán gói, dữ liệu lưu, phiên bản giá, test. Điều refactor loại bỏ là **bắt buộc tạo các subclass tương ứng không chứa trách nhiệm độc lập**.

## 7. Quyết định kỹ thuật: Move Method, Replace Subclass with Fields hay composition?

Đừng áp một refactoring cố định cho mọi cặp hierarchy. Chọn theo **bản chất của các lớp và nơi sở hữu quy tắc**.

| Chẩn đoán | Kỹ thuật cân nhắc | Vì sao? |
| --- | --- | --- |
| Các subclass chỉ khác tên, nhãn hoặc hằng số | **Replace Subclass with Fields** / record có kiểu | Biến thể là **dữ liệu**, không phải thuật toán |
| Calculator cùng công thức, khác hệ số | **Extract Function** với tham số/policy data | Một thuật toán thật, nhiều bộ tham số |
| Một phần hành vi thuộc invariant của `Plan` | **Move Method**, **Encapsulate Field** | Đưa quyết định về đúng owner |
| Hai phân cấp cùng tồn tại chỉ để “ghép cặp” | **Collapse Hierarchy** khi không còn hợp đồng cần thiết | Giảm cây lớp và factory trung gian |
| Các chiến lược thật sự khác thuật toán | **Composition/Strategy** theo hành vi | Thay thuật toán độc lập, không bắt một Strategy subclass cho mỗi plan |
| Thay vendor/API, có mapping riêng | **Adapter/Anti-corruption Layer** | Giữ dialect ngoài xa domain, không ép chung code |
| Một tính năng chỉ thuộc một vài loại | **Capability interface** hoặc policy riêng | Không ép mọi subclass implement `NotSupported` |
| Hai owner triển khai/chạy version khác nhau | **Giữ phân cấp độc lập** với contract rõ | Không gộp chỉ vì tên lớp tương tự |

### 7.1. Khi Move Method phù hợp hơn bảng dữ liệu

Giả sử `StudentPlan` có invariant riêng về xác minh tư cách sinh viên, ngày hết hạn hoặc quyền tạm ngừng. Khi các quy tắc ấy **thuộc vòng đời của chính plan enrollment**, một object có hành vi có thể rất hợp lý. Đừng chuyển mọi thứ thành record tĩnh chỉ vì ghét subclass.

Nhưng việc plan có invariant **không buộc** hệ thống cũng tạo `StudentPresenter` và `StudentPriceCalculator`. Một số trách nhiệm có thể ở object miền; phần presentation/price vẫn có thể dùng policy hoặc chung dữ liệu có version. **Giảm song song**, không nhất thiết **xóa hết OOP**.

### 7.2. Cách tránh Strategy giả

Một cách “sửa” sai là thay ba hierarchy bằng:

~~~typescript
interface PlanStrategy {
  calculateFeeVnd(seats: number): number;
  titleVi(): string;
  validateEligibility(userId: string): Promise<boolean>;
  sendMarketingEmail(userId: string): Promise<void>;
}
~~~

Interface này gộp tính tiền, trình bày, kiểm tra tư cách và gửi email vào một contract chỉ vì đều có tham số plan. Nó dễ tạo **Large Class** và **Interface Segregation violation**. Hãy giữ các trách nhiệm khác nhau:

- Pricing policy tính khoản tiền với input rõ.
- Eligibility policy xác minh điều kiện nếu có.
- Presenter/formatter chịu trách nhiệm hiển thị.
- Application service điều phối IO và workflow.

Chia sẻ một **PlanDefinition** không có nghĩa các layer phải cùng sở hữu một object chứa tất cả dependency.

## 8. Nếu thuật toán giá thật sự khác nhau thì sao?

Có thể một số gói tính theo seat, gói khác tính theo lượt sử dụng. Khi đó việc ép **một công thức** cho tất cả là sai, dù nó loại được ba subclass.

Một lựa chọn là mô hình hóa **các dạng thuật toán thực** thay vì tạo class cho **từng plan code**:

~~~typescript
type PricingRule =
  | Readonly<{
      kind: "BUNDLED_SEATS";
      baseFeeVnd: number;
      includedSeats: number;
      additionalSeatFeeVnd: number;
    }>
  | Readonly<{
      kind: "PER_SEAT";
      feePerSeatVnd: number;
    }>;

function assertNever(value: never): never {
  throw new Error("Unsupported pricing rule: " + String(value));
}

function calculatePriceVnd(
  rule: PricingRule,
  seats: number
): number {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
  let amount: number;
  switch (rule.kind) {
    case "BUNDLED_SEATS":
      amount =
        rule.baseFeeVnd +
        Math.max(0, seats - rule.includedSeats) *
        rule.additionalSeatFeeVnd;
      break;
    case "PER_SEAT":
      amount = seats * rule.feePerSeatVnd;
      break;
    default:
      return assertNever(rule);
  }
  if (!Number.isSafeInteger(amount) || amount < 0) {
    throw new Error("Fee exceeds safe integer range");
  }
  return amount;
}
~~~

Lúc này có **hai biến thể thuật toán tính phí**, không phải một class cho mỗi gói. Nhiều `PlanDefinition` có thể dùng cùng `BUNDLED_SEATS`; một gói mới dùng `PER_SEAT` không buộc tạo `StudentPriceCalculator` chỉ vì tên gói.

Giả sử một ngày có pricing dựa vào usage, thời gian, tỷ lệ hoặc bên cung cấp ngoài, ta có thể chọn Strategy/policy object có dependency phù hợp. Nhưng **không nên trộn tất cả vào cùng interface** và tạo flag giả định khi chưa có yêu cầu thật.

### 8.1. Đừng để cùng dữ liệu ở hai nguồn

Nếu hệ thống có `PlanDefinition` và một `PriceCalculatorRegistry` cùng giữ **`baseFeeVnd` cho BASIC**, việc nhân bản nguồn sự thật vẫn tồn tại dù không còn hierarchy. Hãy quyết định: **ai sở hữu dữ liệu giá** và version nào được dùng? Registry nên chọn **cách tính**, còn giá nằm tại chính sách/snapshot có owner rõ.

### 8.2. Không coi một bảng config là thuốc chữa mọi vấn đề

Config động có thể mất compile-time guarantee, cần validation, policy version, quyền sửa và audit. Một bảng dữ liệu chỉ phù hợp khi biến thể **thật sự là dữ liệu**. Nếu mỗi loại có hệ thống hạ tầng, transaction hoặc quy trình phức tạp riêng, giữ những implementation độc lập qua port có nghĩa có thể tốt hơn.

## 9. Phản ví dụ: những cặp class có thể cần tồn tại

**Bằng chứng “cứ thêm X phải thêm Y” chưa đủ kết luận**, vì một số kiến trúc chủ đích đồng bộ hai dạng.

### 9.1. Command và Handler theo CQRS

~~~typescript
type CreateAccountCommand = Readonly<{
  accountId: string;
  ownerId: string;
}>;

interface CommandHandler<C, R> {
  handle(command: C): Promise<R>;
}

class CreateAccountHandler
  implements CommandHandler<CreateAccountCommand, void> {
  async handle(_command: CreateAccountCommand): Promise<void> {
    // Ở dự án thật: xác thực quyền, lưu aggregate, transaction...
  }
}
~~~

Một command mới thường có handler mới; đó có thể là **quy ước routing có trách nhiệm**, không phải hai cây lớp chỉ lặp dữ liệu. Handler có thể là owner của use case, transaction và authorization. Nhưng nếu handler thứ hai chỉ gọi handler thứ nhất mà không thêm ý nghĩa, một tầng vẫn có thể bị **Middle Man** — cần kiểm tra riêng.

### 9.2. AST và Visitor: đánh đổi mở rộng có chủ đích

Khi dùng Visitor, thêm loại node có thể buộc thêm method tương ứng trong các visitor. Đó là một **đánh đổi thiết kế**: thêm một thao tác trên tập node ổn định có thể rất dễ, nhưng thêm node mới ảnh hưởng nhiều visitor. Nếu hệ thống thường thêm operation hơn thêm node, Visitor có thể là lựa chọn phù hợp.

Nếu mỗi sprint đều thêm loại node và sửa hàng chục visitor, phải đánh giá lại trục biến thiên. Không tự xóa Visitor chỉ vì nhận ra các phương thức song song: cân nhắc **tập biến thể ổn định hay mở, loại thay đổi thường gặp và yêu cầu exhaustive handling**.

### 9.3. Domain entity và Repository/Mapper

Một entity `Order` có thể đi với `OrderRepository` và `OrderMapper`, nhưng ba lớp có **trách nhiệm riêng**: invariant miền, persistence và chuyển đổi schema. Khi thêm một aggregate mới, việc tạo repository có thể là yêu cầu kiến trúc có lý do, không phải subclass chỉ khác hằng.

Trong ví dụ gói thuê bao, `BasicPlanPresenter` chỉ trả một chuỗi; ở hệ thống lớn, presenter có thể thực sự làm localization, policy accessibility và contract API riêng. Hãy kiểm chứng nội dung chứ không suy từ tên.

### 9.4. Driver hoặc Plugin do bên ngoài triển khai

Một hệ thống hỗ trợ `SqlConnector`, `KafkaConnector`, `S3Connector` có thể yêu cầu mỗi plugin cung cấp credential adapter, health probe và metrics adapter. Nếu đó là **extension contract công khai**, các class tương ứng có thể là bộ thành phần bắt buộc, được version/test độc lập. Không thể collapse tùy tiện mà không phá plugin API.

**Điểm phân biệt:** Cặp class có **hợp đồng năng lực thực** và được consumer bên ngoài cần, hay chỉ tồn tại để lặp một loại/nhãn không có behavior riêng?

## 10. Phân cấp song song có thể bị che trong factory và DI

Không nhất thiết tên lớp đều có hậu tố BASIC/TEAM. Có thể có:

~~~typescript
const parts = {
  BASIC: {
    planType: BasicPlan,
    pricing: BasicPriceCalculator,
    view: BasicPlanPresenter
  },
  TEAM: {
    planType: TeamPlan,
    pricing: TeamPriceCalculator,
    view: TeamPlanPresenter
  }
};
~~~

Đây là ví dụ **registry của các constructor**. Cú pháp này tốt hơn `instanceof` ở một số khía cạnh, nhưng **vẫn biểu diễn cùng ba hierarchy song song**, nên chưa tự xử lý gốc rễ. Nó có thể có **giá trị** nếu các constructor là implementation có behavior độc lập và registry là extension boundary đã công bố. Nếu class chỉ bọc hằng số, registry chỉ chuyển dấu hiệu sang nơi khác.

### 10.1. Coi chừng “naming convention magic”

Một factory có thể tự động suy `BasicPriceCalculator` từ `BasicPlan` bằng cách nối chuỗi hoặc reflection. Nó giảm số nhánh viết tay nhưng tăng rủi ro **đổi tên, tree-shaking, minification, dynamic imports và thiếu class**. Không nhầm **sự ghép cặp được tự động hóa** với **sự ghép cặp đã được loại bỏ**.

### 10.2. Dependency Injection không sửa sai abstraction

DI container giúp lắp ghép các dependency; nó không chứng minh rằng các dependency **cần tồn tại hoặc thay đổi cùng nhau**. Nếu `StudentPlan` bắt buộc có `StudentCalculator`, `StudentView` dù cả hai chỉ trả dữ liệu, mapping trong DI vẫn là chi phí bảo trì. Cần xem **nơi xác định biến thể và trách nhiệm**, không chỉ cách khởi tạo.

## 11. Test trước/sau: cùng hành vi hợp lệ, ít điểm ghép hơn

Một refactoring nên giữ **các kết quả đã cam kết** trước khi thay đổi business rule. Trong ví dụ này:

| Gói | Seats | Phí dự kiến | Nhãn |
| --- | ---: | ---: | --- |
| BASIC | 1 | 100.000 VND | Cơ bản |
| BASIC | 2 | 140.000 VND | Cơ bản |
| BASIC | 5 | 260.000 VND | Cơ bản |
| TEAM | 1 | 300.000 VND | Nhóm |
| TEAM | 5 | 300.000 VND | Nhóm |
| TEAM | 6 | 330.000 VND | Nhóm |
| TEAM | 7 | 360.000 VND | Nhóm |

Giá trị là **expected values từ đặc tả giả định**, không lấy từ implementation cũ để tự chứng minh implementation mới đúng. Việc test `oldResult === newResult` cũng hữu ích nhưng **hai bản có thể cùng sai** nếu chỉ sao chép một công thức nhầm.

### 11.1. Contract test cho bảng gói sau refactor

Ví dụ Vitest; giả định `offerForPlan` và `PlanCode` được import từ module của thiết kế sau:

~~~typescript
import { describe, expect, it } from "vitest";

describe("offerForPlan", () => {
  it.each([
    ["BASIC", 1, "Cơ bản", 100_000],
    ["BASIC", 2, "Cơ bản", 140_000],
    ["BASIC", 5, "Cơ bản", 260_000],
    ["TEAM", 1, "Nhóm", 300_000],
    ["TEAM", 5, "Nhóm", 300_000],
    ["TEAM", 6, "Nhóm", 330_000],
    ["TEAM", 7, "Nhóm", 360_000]
  ] as const)(
    "%s với %i seats -> %s, %i VND",
    (code, seats, titleVi, feeVnd) => {
      expect(offerForPlan(code, seats))
        .toEqual({ titleVi, feeVnd });
    }
  );

  it("từ chối số seats không hợp lệ", () => {
    expect(() => offerForPlan("BASIC", 0))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("TEAM", -1))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("BASIC", 1.5))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("TEAM", Number.NaN))
      .toThrow("Invalid seat count");
  });

  it("chặn tiền vượt số nguyên an toàn", () => {
    expect(() => offerForPlan(
      "BASIC", Number.MAX_SAFE_INTEGER
    )).toThrow("Fee exceeds safe integer range");
  });
});
~~~

Lưu ý: Ví dụ tính tiền sử dụng **VND nguyên và số seat nguyên**. Trong sản phẩm thật, phải xác nhận thuế, giảm giá, prorating, currency và rounding trước khi thay các lớp tính phí; không coi integer simplification là đúng cho mọi hợp đồng.

### 11.2. Test parser ở biên runtime

~~~typescript
describe("parsePlanCode", () => {
  it("nhận đúng các gói đã công bố", () => {
    expect(parsePlanCode("BASIC")).toBe("BASIC");
    expect(parsePlanCode("TEAM")).toBe("TEAM");
  });

  it("không âm thầm chọn gói mặc định cho đầu vào lạ", () => {
    expect(() => parsePlanCode("STUDNET"))
      .toThrow("Unsupported plan");
    expect(() => parsePlanCode(null)).toThrow();
    expect(() => parsePlanCode(123)).toThrow();
  });
});
~~~

Test parser chỉ kiểm tra một phần contract. Nếu API cũ hỗ trợ default hoặc alias có chủ đích, thay parser phải xem **tương thích ngược**; không biến refactor cấu trúc thành thay đổi business logic ngầm.

### 11.3. Test khi thêm STUDENT

Khi chính thức mở rộng `PlanCode` và `PLAN_DEFINITIONS` với STUDENT, thêm fixture:

~~~typescript
// Sau khi STUDENT là thành viên được công bố của PlanCode:
expect(offerForPlan("STUDENT", 1)).toEqual({
  titleVi: "Sinh viên",
  feeVnd: 80_000
});

expect(offerForPlan("STUDENT", 3)).toEqual({
  titleVi: "Sinh viên",
  feeVnd: 120_000
});
~~~

Hai assertion trên **chỉ compile sau khi đã mở rộng union và dữ liệu**. Sự cần thiết phải cập nhật fixture là **công việc đúng của yêu cầu mới**, không phải bằng chứng thiết kế vẫn có phân cấp song song.

### 11.4. Kiểm thử wiring nếu giữ một số class độc lập

Nếu gói `ENTERPRISE` thực sự cần thuật toán billing hoặc gateway riêng, một registry có thể giữ các implementation đó. Khi đó test nên kiểm:

- Một plan code hợp lệ chọn **đúng policy/gateway theo hợp đồng**.
- Code chưa hỗ trợ bị từ chối rõ, không rơi vào fallback tính tiền sai.
- Registry không bị trộn **tenant** hoặc **policy version** giữa request.
- Lỗi từ provider được map theo contract và không mất thông tin quan trọng.
- Một class cũ không bị tạo lại sai scope (request/transaction/singleton).

Tập test này bảo vệ **khác biệt có giá trị thực**, không phải yêu cầu mọi gói phải có presenter riêng.

## 12. Hợp đồng công khai và giá lịch sử: hai bẫy khi collapse hierarchy

### 12.1. Public constructors có thể là API

Nếu SDK đã export `new BasicPlan()` hoặc `BasicPriceCalculator` cho plugin, xóa ngay các class đó có thể gây **breaking change** dù nội bộ dùng `PlanDefinition` đơn giản hơn. Có thể giữ adapter:

~~~typescript
// Ví dụ compatibility adapter theo hợp đồng cũ,
// chỉ giữ nếu constructor/method này đang được consumer dùng.
class LegacyBasicPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return offerForPlan("BASIC", seats).feeVnd;
  }
}
~~~

Adapter chuyển tiếp có **giá trị tương thích** trong thời gian migration. Đừng kết luận nó là Middle Man phải xóa ngay; cần lộ trình deprecation/version và contract tests cho SDK. Với client chỉ dùng internals, có thể chuyển dần rồi xóa các class dư.

### 12.2. Giá đã chốt không được tự cập nhật theo catalogue mới

Giả sử khách mua TEAM 7 seats với phí 360.000 VND theo `catalog-2026-12`. Một tháng sau, mức phụ thu tăng. Nếu hóa đơn cũ được tái dựng bằng `offerForPlan("TEAM", 7)` trên config hiện hành, lịch sử sẽ đổi theo.

Một quote/invoice snapshot có thể cần:

~~~typescript
type PlanChargeSnapshot = Readonly<{
  planCode: string;
  planDefinitionVersion: string;
  seats: number;
  baseFeeVnd: number;
  extraSeatFeeVnd: number;
  chargedTotalVnd: number;
  pricedAtIso: string;
}>;
~~~

Shape này chỉ minh họa các trường có thể cần. Hợp đồng thật phải xác nhận **thời điểm hiệu lực, ưu đãi, rounding, thuế, đơn vị tiền, quyền sửa và cách đối soát**. Nếu chính sách có version, hãy tính từ **đúng bản definition đã xác thực**, không tính theo giá hiện tại rồi gắn chuỗi version vào sau.

**Tập trung một nguồn policy** khác với **sử dụng một giá mutable cho mọi thời điểm**. Đây là ranh giới cần bảo vệ khi sửa phân cấp trong lĩnh vực tiền và hợp đồng.

## 13. Một ma trận đánh giá trước khi refactor

| Tiêu chí | Nghiêng về giản lược phân cấp | Nghiêng về giữ các nhánh riêng |
| --- | --- | --- |
| **Trục thay đổi** | Mọi hierarchy thêm subtype theo cùng một PlanCode | Mỗi hierarchy có biến thể/owner độc lập |
| **Nội dung subclass** | Chỉ hằng số, tên, forwarding hoặc cùng công thức | Thuật toán, dependency, invariant hoặc workflow khác |
| **Ghép cặp** | Factory ghép tên lớp 1:1, dễ sai | Registry là hợp đồng plugin/extension có kiểm chứng |
| **Lịch sử lỗi** | Thiếu nhánh hoặc ghép nhầm cặp từng gây regression | Có tests/extension contract và lợi ích được chứng minh |
| **Public API** | Chỉ dùng trong module nội bộ | Class/subtype được SDK/consumer ngoài dùng |
| **Policy version** | Có thể đưa hệ số vào snapshot/config có kiểu | Mỗi provider có lifecycle và bản phát hành riêng |
| **Chi phí đọc hiểu** | Phải mở nhiều file chỉ để thấy một bảng thông số | Mỗi file mô tả một trách nhiệm thực |
| **Thử mở rộng** | Thêm subtype buộc sửa mọi hierarchy | Thêm biến thể thật có phạm vi sửa hợp lý |

Không có tỷ lệ hay ngưỡng số lớp chính thức cho Parallel Inheritance Hierarchies. Một **bản đồ thay đổi có căn cứ** thường thuyết phục hơn câu “kiến trúc có quá nhiều class”.

### 13.1. Mô hình chi phí định tính

Có thể ghi:

\[
C_{\text{mở rộng}} =
C_{\text{thiết kế rule}} +
C_{\text{lớp phải tạo}} +
C_{\text{ghép cặp}} +
C_{\text{kiểm thử/compatibility}}
\]

Refactor tốt thường giảm **chi phí tạo lớp đồng hành và ghép cặp**, trong khi **chi phí thiết kế rule và kiểm thử contract** vẫn cần có. Nếu việc giảm số class khiến thuật toán khó đọc hơn hoặc vi phạm public API, tổng chi phí có thể **tăng**, không phải giảm.

### 13.2. Sử dụng co-change một cách thận trọng

Một bảng PR có thể cho thấy `BasicPlan` và `BasicPresenter` luôn tạo cùng lúc. Nhưng cần phân biệt:

- **Co-change ngẫu nhiên:** một lần đổi tên package hoặc upgrade framework làm nhiều file cùng sửa.
- **Co-change do yêu cầu:** mỗi lần thêm loại mới đều phải thêm lớp cùng hậu tố.
- **Co-change do hợp đồng:** protocol mới bắt buộc có cả parser và serializer để hoạt động, nhưng chúng có trách nhiệm riêng.

Chỉ **loại thứ hai**, khi các class không có trách nhiệm độc lập đủ rõ, là tín hiệu trực tiếp của mùi thiết kế trong bài.

## 14. Khi nhiều kiểu khác bản chất bị ép làm một

Đừng chữa hai hierarchy song song bằng cách đưa mọi biến thể vào một interface mới:

~~~typescript
interface UniversalPlanBehavior {
  monthlyFeeVnd(seats: number): number;
  renderLabel(locale: string): string;
  verifyStudentProof?(userId: string): Promise<boolean>;
  provisionEnterpriseVpn?(): Promise<void>;
}
~~~

Đây là một **hợp đồng có khả năng không nhất quán**: BASIC không có xác minh sinh viên, STUDENT không cần tạo VPN. Các optional method khiến caller phải kiểm tra capability rồi thêm điều kiện cho từng loại, dễ tạo **Repeated Conditionals**.

Một hướng an toàn hơn là:

- `PlanDefinition` chứa **dữ liệu chung thật**.
- `PricePolicy` chứa quy tắc tính phí phù hợp.
- `StudentEligibilityPort` chỉ xuất hiện ở use case cần xác minh sinh viên.
- `EnterpriseProvisioningPort` phục vụ hành vi riêng của ENTERPRISE.
- Application service điều phối các khả năng đã được xác minh.

**Tách trục biến thiên theo trách nhiệm** không có nghĩa buộc mọi loại vào cùng một interface rộng. Nếu một behavior chỉ có ở một vài loại, hãy mô hình hóa đúng **capability** thay vì tạo các method `throw NotSupported`.

## 15. Các bẫy khi phát hiện phân cấp song song

### Bẫy A — Kết luận từ tên lớp giống nhau

`CreateOrderCommand` và `CreateOrderHandler` có cùng hậu tố Order, nhưng handler có thể bảo vệ transaction, authorization và use case. Tên giống nhau là **điểm tìm kiếm**, không phải verdict.

### Bẫy B — Tự động collapse mọi hierarchy

Một adapter bảo vệ schema vendor, một presenter bảo vệ public API và một domain object bảo vệ invariant. Xóa chúng chỉ để giảm số file có thể tạo **Inappropriate Intimacy** và **Large Class**.

### Bẫy C — Chuyển mọi subtype sang enum và một switch khổng lồ

Thay 20 class bằng `switch (planCode)` 500 dòng với IO, tax, pricing và marketing có thể tạo **Long Method** và **Shotgun Surgery** mới. Dùng data-driven khi biến thể là dữ liệu; giữ policy/strategy khi thuật toán thực sự khác.

### Bẫy D — Chia sẻ config nhưng copy thuật toán

Nếu `PLAN_DEFINITIONS` là nguồn giá chung mà mỗi module còn tự tính `base + extraSeats × fee` theo một công thức khác, rủi ro **Duplicate Code** chưa được giải quyết. Tập trung nơi sở hữu thuật toán chung khi đúng semantics.

### Bẫy E — Đưa formatter UI vào domain entity

Giữ `titleVi` là dữ liệu miền/nhãn có thể chấp nhận ở ví dụ nhỏ, nhưng một presenter theo locale, HTML/ARIA hay API schema có thể thuộc presentation layer. Không kéo dependency UI vào entity chỉ để xóa presenter tree.

### Bẫy F — Bỏ qua policy version và giá lịch sử

Giá đã chốt và giá hiện hành có thể khác nhau. Đổi từ subtype bất biến sang config mutable nhưng quên snapshot/version sẽ làm hóa đơn cũ sai.

### Bẫy G — Giả rằng `Record` bảo vệ runtime

Một API có thể gửi `"STUDNET"` và runtime sẽ truy cập `undefined` nếu ép kiểu. Dùng parser/schema validation và exhaustive tests ở ranh giới.

### Bẫy H — Thay đổi business rule cùng lúc refactor

Đổi thuật toán tính phí, làm tròn hoặc default khi đang collapse hierarchy khiến khó phân biệt bug và refactor. Giữ expected values trước rồi thực hiện yêu cầu giá mới riêng.

### Bẫy I — Dùng registry reflection theo tên lớp để giấu coupling

Factory tự ghép `StudentPlan` với `StudentPriceCalculator` qua naming convention vẫn có **quan hệ song song**. Nó còn tạo rủi ro runtime khi rename hoặc bundler thay tên.

### Bẫy J — Không tìm consumer ngoài

Class con có thể là plugin API, JSON discriminator, ORM mapping hoặc DI registration. Bỏ nó là breaking change nếu hợp đồng công khai chưa được migrate.

### Bẫy K — Coi một thay đổi nhiều file là Shotgun Surgery ngay

Một feature mới thường phải chạm API, domain, storage và test hợp lệ. Shotgun Surgery xuất hiện khi **một quyết định phải sửa nhiều nơi không nên sở hữu quyết định đó**. Hãy phân loại từng thay đổi.

### Bẫy L — Ép các hành vi khác nhau thành một model giả

Gói ENTERPRISE có invoicing tùy hợp đồng và workflow phê duyệt riêng. Ép nó vào ba hằng `baseFee/includedSeats/extraFee` sẽ làm mất nghiệp vụ. Có thể dùng policy khác qua composition.

### Bẫy M — Tách class theo mỗi field config

Thay vì `BasicPlan`, tạo `BasicFeeProvider`, `BasicLabelProvider`, `BasicIncludedSeatProvider` chỉ nhân thêm lớp đồng hành. Nên xét **mức độ cohesion và nhu cầu thay đổi** trước khi tách.

### Bẫy N — Không xem xét concurrency và quyền cập nhật config

Nếu giá/plan definition được nạp theo request hoặc tenant, một singleton mutable có thể trộn dữ liệu giữa request. Dùng immutable snapshot, version và validation, không dùng global state để giảm wiring.

### Bẫy O — Test chỉ đếm class hoặc registry key

Một test “STUDENT có đủ ba class” chỉ bảo vệ **cấu trúc hiện tại**, không chứng minh tính đúng. Cần test **phí, nhãn, quyền và contract** từ đặc tả.

## 16. Liên hệ với các code smell khác

| Code smell | Quan hệ với Parallel Inheritance Hierarchies | Điều phải xác minh |
| --- | --- | --- |
| **Shotgun Surgery** | Thêm một biến thể khiến sửa đồng bộ nhiều nhánh/factory | Có nhiều điểm sửa bắt buộc vì cùng một quyết định không? |
| **Duplicate Code** | Nhiều calculator copy cùng công thức, chỉ thay hệ số | Có cùng thuật toán/chính sách/version không? |
| **Speculative Generality** | Tạo hierarchy để dự phòng biến thể chưa có | Có consumer và hành vi thay thế thực không? |
| **Lazy Element** | Mỗi presenter subclass chỉ trả một chuỗi | Nó có trách nhiệm, hợp đồng hoặc boundary cần thiết không? |
| **Middle Man** | Resolver/facade chỉ chuyển tiếp qua lớp đồng hành | Có che contract hoặc điều phối giá trị thực không? |
| **Large Class** | Collapse nhiều cây vào một manager khổng lồ | Có trộn pricing, rendering, persistence, authorization không? |
| **Long Method** | Một switch theo plan chứa mọi thuật toán | Có nên tách các hành vi theo trách nhiệm không? |
| **Feature Envy** | Calculator đọc sâu field của Plan để ra quyết định | Policy có thuộc Plan hay là domain service đúng owner? |
| **Inappropriate Intimacy** | Các nhánh ghép cặp truy cập chi tiết nội bộ lẫn nhau | Có thể dùng input/policy contract nhỏ không? |
| **Repeated Conditionals** | Mỗi cây tự `switch(planCode)` một lần | Có thể tập trung nguồn quy tắc và tách capability không? |
| **Inconsistent Interfaces** | Các loại gói khác hành vi nhưng bị ép implement cùng method | Có `NotSupported` hoặc default giả không? |

Một dự án có thể có **Parallel Inheritance Hierarchies + Shotgun Surgery** đồng thời, nhưng chúng không đồng nghĩa. Một hierarchy song song có thể tồn tại hợp lệ với contract plugin; Shotgun Surgery có thể xảy ra do quy tắc bị copy ở nhiều service **không có kế thừa**.

## 17. Bài luyện theo dõi thay đổi

Với mỗi tình huống, hãy trả lời **(1)** thay đổi nghiệp vụ nào kích hoạt, **(2)** lớp nào buộc tạo/sửa theo, **(3)** mỗi lớp có trách nhiệm độc lập không, **(4)** cách refactor hoặc lý do giữ, **(5)** test cần có.

### Tình huống A — Gói BASIC/TEAM/STUDENT

Mỗi lần thêm một plan đều phải tạo `XPlan`, `XPriceCalculator` (cùng công thức) và `XPresenter` (chỉ trả tên), rồi thêm resolver branch.

**Gợi ý:** Ứng viên mạnh của Parallel Inheritance Hierarchies. Dùng một `PlanDefinition` có kiểu và hàm tính giá chung; giữ phần presentation/price ở các trách nhiệm rõ, không cần subclass theo từng code. Test bảng phí, title, loại chưa hỗ trợ và version.

### Tình huống B — Hai provider thanh toán thực sự khác workflow

`CardPayment` cần PSP authorization/capture; `BankTransferPayment` cần reconciliation bất đồng bộ. Mỗi provider có adapter, workflow handler và contract test riêng.

**Gợi ý:** Đừng gộp thành `UniversalPayment` nếu semantics khác. Có thể giữ adapter/handler theo capability, phân biệt `PENDING` và `CAPTURED`. Cặp class chưa đủ để gọi smell.

### Tình huống C — AST và nhiều Visitor

Thêm node `NullCoalescingExpression` buộc cập nhật `EvaluationVisitor`, `TypeCheckerVisitor`, `PrettyPrinterVisitor`; trước đây hệ thống chủ yếu thêm operation, ít thêm loại node.

**Gợi ý:** Đây là đánh đổi của Visitor có thể có lý do. Dùng lịch sử thay đổi và hướng mở rộng tương lai để đánh giá: nếu biến thể node ngày càng thay thường xuyên, xem xét model/visitor design, exhaustive handling hoặc pattern matching. Không kết luận từ riêng một lần thêm node.

### Tình huống D — CRUD entity và mapper tương ứng

Mỗi domain aggregate mới có repository adapter và DB mapper riêng, với mapping schema, transaction, optimistic lock và authorization ở các tầng phù hợp.

**Gợi ý:** Có thể là sự phân công trách nhiệm hợp lệ. Kiểm tra mapper có chỉ forward vô ích hay có schema conversion thật; không xóa ranh giới persistence chỉ để giảm số lớp.

### Tình huống E — Thêm định dạng CSV

Mỗi format `CSV`, `JSON`, `XML` tạo `XExporter`, `XParser`, `XValidator`. Parser/validator có semantics/protocol thật khác nhau, được dùng bởi plugin ngoài.

**Gợi ý:** Có thể là extension contract có giá trị. Nếu mỗi validator chỉ kiểm tra `format === X` rồi forward, có thể xem lại; không gộp các protocol khác nhau chỉ vì hậu tố class trùng.

### Tình huống F — Cặp Price/Presenter đổi cùng nhau vì công thức copy

Khi tăng phí một gói, `XPriceCalculator` và `XPresenter` đều phải sửa số tiền vì presenter tự dựng giá dự kiến.

**Gợi ý:** Có bằng chứng trùng nguồn quy tắc. Presenter nên nhận **kết quả giá đã tính** hoặc dùng cùng policy snapshot, không tự giữ bản sao giá. Test consistency và snapshot version.

### Tình huống G — Hai class độc lập nhưng luôn tạo cùng PR vì code generator

Lúc tạo endpoint mới, công cụ sinh `EndpointRequestDto` và `EndpointResponseDto`. Chúng khác hướng dữ liệu, validation và versioning; code generation có hợp đồng rõ.

**Gợi ý:** Không tự là smell. Xem DTO có hợp đồng độc lập, cần migration/version không. Có thể giảm boilerplate bằng tooling nhưng đừng gộp hai schema khác semantics.

### Tình huống H — Resolver ghép theo tên

Mỗi `XPlan` đi cùng `XPricing`, `XView`; factory ghép bằng `X` từ tên class runtime. Một lần rename `Enterprise` thành `Business` làm chọn nhầm fallback.

**Gợi ý:** Lộ rõ coupling ẩn và rủi ro reflection. Nếu behavior chủ yếu là data, dùng definition có kiểu; nếu các implementation thật độc lập, dùng registry khai báo có validation và test mapping thay vì naming convention.

### Tình huống I — Dùng enum để bỏ mọi class

Đội chuyển ba hierarchy vào `switch(planCode)` dài 400 dòng, gồm gọi DB, tax, pricing và email. Lúc thêm plan mới, nhiều nhánh trong switch phải sửa.

**Gợi ý:** Có thể đã đổi Parallel Inheritance Hierarchies thành Long Method/Repeated Conditionals. Tách pricing/eligibility/presentation theo trách nhiệm, giữ `PlanDefinition` hoặc composition; không gom mọi hoạt động vào một switch.

### Tình huống J — Hai team sở hữu các trục độc lập

Giá được quản lý theo contract/tenant/time version, UI theme được quản lý theo locale và experiment. Dù các class hiện có mang cùng tên gói, chúng có vòng đời cập nhật khác nhau.

**Gợi ý:** Giữ boundary, tránh ép một super-config khiến marketing và finance thay cùng nhau. Có thể chia sẻ `PlanCode` và một mapping công khai nếu đó là hợp đồng; không bắt hai module cùng hierarchy cho từng gói.

### Tình huống K — Một loại gói có eligibility riêng

Gói STUDENT yêu cầu bằng chứng học sinh, gói TEAM không cần. Đội muốn tạo method `verifyStudentStatus()` trong tất cả plan subclass và throw cho TEAM.

**Gợi ý:** Không ép mọi lớp cùng capability; dùng eligibility policy/port tại use case cần, hoặc outcome theo trạng thái. Test quyền, expiry và dữ liệu cá nhân; tránh Inconsistent Interfaces.

### Tình huống L — Một PR sửa nhiều lớp nhưng hợp đồng khác nhau

Đội đổi tên `userId` thành `accountId` trong API, domain và DB mapper, với migration có kế hoạch. Không có subtype mới.

**Gợi ý:** Có thể là thay đổi contract xuyên tầng, không phải Parallel Inheritance Hierarchies. Bằng chứng cần là **biến thể mới kéo lớp tương ứng theo cùng trục**, không phải chỉ nhiều file cùng sửa.

## 18. Mẫu ghi chép code review có thể áp dụng

~~~text
Tên nghi vấn:
- SubscriptionPlan hierarchy
- PlanPriceCalculator hierarchy
- PlanPresenter hierarchy

Biến thể chung:
- BASIC, TEAM; đề xuất STUDENT

Quan sát:
- Mỗi loại tạo 3 subclass tương ứng.
- Calculator dùng cùng công thức, chỉ khác hệ số.
- Presenter chỉ trả titleVi theo code.
- resolvePlanParts ghép cặp bằng instanceof.

Bằng chứng cần xác minh:
- PR thêm loại trước đây có luôn thay cả 3 nhánh không?
- Có lỗi chọn nhầm calculator/presenter không?
- Có plugin/SDK nào dùng subclass trực tiếp không?
- Có policy pricing/locale độc lập hoặc version lịch sử không?

Giả thuyết:
- Một trục PlanCode đã bị biểu diễn lặp trong ba hierarchy.
- Chi phí tạo lớp/ghép cặp không tạo giá trị riêng.

Hướng thay đổi:
- PlanDefinition có kiểu: code, titleVi, hệ số giá.
- Hàm giá chung, function hiển thị/quote có nghĩa riêng.
- Giữ adapter cho public API nếu cần.
- Nếu thuật toán thật khác: tách PricingRule/Strategy theo behavior.

Test/điều kiện dừng:
- Fixture BASIC/TEAM và các giá trị biên phải giữ nguyên.
- Parser, API/schema, legacy quote version có test.
- STUDENT thêm một definition thay vì 3 subclass bắt buộc.
- Không tạo Long Method, God Class hoặc config mutable toàn cục.
~~~

Ghi rõ **điều đã quan sát** và **giả thuyết cần xác minh**. Nếu chưa biết plugin bên ngoài có dùng các subtype không, không nên coi việc xóa chúng là một refactor nội bộ hoàn toàn an toàn.

## 19. Quy trình refactoring an toàn

1. **Chọn một thay đổi đại diện**: thêm một biến thể hoặc sửa một quy tắc của một biến thể.
2. **Liệt kê các lớp tương ứng** trong từng hierarchy cùng resolver, registry, DI và caller.
3. **Xác định trách nhiệm thật**: subclass có thuật toán, invariant, public contract hay chỉ dữ liệu/ủy quyền?
4. **Ghi lý do cùng thay đổi**: cùng `PlanCode` hay chỉ một PR kỹ thuật gom nhiều việc?
5. **Đọc đặc tả và sở hữu**: pricing, presentation, eligibility và persistence có cùng owner/version không?
6. **Chụp behavior trước thay đổi**: fixture giá, nhãn, lỗi, rounding, API, quote snapshot và side effect.
7. **Chọn kỹ thuật nhỏ nhất**: thay subclass thuần dữ liệu bằng definition, Move Method cho invariant, Strategy khi có thuật toán độc lập.
8. **Tạo chỗ dùng chung rõ ràng**: xác định owner của PlanCode/definition và validation; tránh config mutable toàn cục.
9. **Chuyển một caller thử nghiệm**: xem định dạng output, hiệu năng và dependency direction có giữ không.
10. **Chuyển các caller còn lại** và xử lý public compatibility/DI/serialization theo kế hoạch.
11. **Chạy test và tích hợp theo phạm vi**: typecheck, contract, integration, snapshot và các tình huống lỗi.
12. **Đánh giá lại bằng một thay đổi giả lập**: thêm một plan mới bây giờ còn bắt tạo nhiều class đồng hành không? Có phải sửa các rule không liên quan không?

**Không chỉnh business rule trong bước refactor nếu có thể tách riêng.** Khi dữ liệu cũ có giá sai, cần phân loại bug với business owner, viết expected tests và kế hoạch sửa dữ liệu. “Xóa song song” không phải lý do tự thay đổi tiền hoặc quyền của khách hàng.

## 20. Checklist cuối bài

- [ ] Tôi đã tìm **một trục biến thiên** xuất hiện lặp trong nhiều hierarchy chưa?
- [ ] Mỗi lần thêm subtype X có **bắt buộc** tạo `X...Class` trong các nhánh khác không?
- [ ] Có bằng chứng **co-change theo yêu cầu**, không chỉ cùng PR đổi tên/format không?
- [ ] Các class tương ứng có **hành vi và invariant riêng** hay chủ yếu là hằng số/forwarding?
- [ ] Có factory/DI/registry dùng `instanceof`, tên hậu tố hoặc string magic để **ghép cặp** không?
- [ ] Có lỗi hoặc rủi ro **bỏ sót một nhánh/chọn nhầm implementation** không?
- [ ] Người sở hữu và **lý do thay đổi** của pricing, presentation, eligibility có thực sự giống nhau không?
- [ ] Có public SDK/plugin/ORM/serializer phụ thuộc subtype mà mình định xóa không?
- [ ] Biến thể có thể biểu diễn bằng **một definition có kiểu** mà vẫn giữ đúng semantics không?
- [ ] Nếu thuật toán khác thật, có thể chọn **Strategy theo hành vi**, không theo từng loại một-một không?
- [ ] Nếu method thuộc invariant một entity, có nên **Move Method** thay vì tạo policy chung không?
- [ ] Có tránh biến nhiều hierarchy thành **Long Method, Large Class, Repeated Conditionals** mới không?
- [ ] Có bảo vệ runtime input, exhaustive handling và registration khi thêm loại mới không?
- [ ] Các giá trị **phí, nhãn, biên, error contract, API** đã có fixture độc lập trước/sau chưa?
- [ ] Với dữ liệu có version, **giá đã chốt** có tách khỏi policy hiện hành không?
- [ ] Cấu hình mới có kiểm soát quyền sửa, validation, immutability và đúng tenant không?
- [ ] Tôi có phân biệt **thêm tính năng đúng nghĩa** với **tạo class đồng hành vì cấu trúc** không?
- [ ] Quyết định cuối cùng có giảm **chi phí mở rộng và lỗi ghép cặp** theo bằng chứng, không chỉ giảm số file không?

**Điều cần nhớ:** **Parallel Inheritance Hierarchies** đáng điều tra khi **một thay đổi tạo biến thể trong một phân cấp liên tục buộc tạo các lớp tương ứng ở nhiều phân cấp khác**. Hãy theo dõi các yêu cầu và PR thực, vẽ ma trận lớp đồng hành, tìm nơi ghép cặp và hỏi **mỗi nhánh có trách nhiệm độc lập nào hay không**. Nếu một trục nghiệp vụ chỉ bị nhân bản dưới dạng class, có thể chuyển phần khác biệt dữ liệu về **một definition có kiểu** và giữ các hành vi ở đúng nơi. Nếu các lớp có thuật toán, hợp đồng hoặc vòng đời thật sự riêng, hãy giữ hoặc tách chúng theo capability. Refactoring tốt làm thay đổi tương lai **ít phải sửa những nơi không liên quan**, trong khi vẫn bảo vệ tính đúng, khả năng tương thích và ngữ cảnh nghiệp vụ.
