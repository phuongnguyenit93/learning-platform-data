# Tránh sửa nhiều dấu hiệu cùng lúc làm khó truy nguyên lỗi

Một class có thể đồng thời có Long Method, Duplicate Code, Feature Envy và dependency đi xuyên module. Điều đó không có nghĩa nên xử lý tất cả trong cùng một đợt thay đổi. Nếu vừa tách method, chuyển trách nhiệm sang class khác, hợp nhất policy, đổi API và thay cách lưu dữ liệu, rồi test thất bại, rất khó biết nguyên nhân nằm ở thao tác nào. Ngược lại, nếu test vẫn xanh, ta cũng khó biết thay đổi nào thực sự giảm rủi ro và thay đổi nào chỉ làm cấu trúc phức tạp hơn.

Một đợt refactoring an toàn cần kiểm soát **phạm vi thay đổi và khả năng truy nguyên nguyên nhân**. Mỗi lát nên có một mục tiêu cấu trúc chính, một behavior hoặc invariant cần giữ, một phạm vi caller có thể kiểm tra và một cách quay lui rõ ràng. Những smell có liên hệ vẫn có thể được xử lý trong cùng kế hoạch, nhưng nên được chia thành các bước có thể quan sát và xác minh riêng.

Bài học thuộc chương **Rủi ro và đánh đổi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào cách **tránh sửa nhiều dấu hiệu cùng lúc làm khó truy nguyên lỗi**, đồng thời xử lý những trường hợp các smell có quan hệ phụ thuộc với nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao nhiều thay đổi cấu trúc cùng lúc làm giảm khả năng xác định nguyên nhân regression.
- Phân biệt một smell, một giả thuyết nguyên nhân và một mục tiêu refactoring.
- Xác định lát thay đổi nhỏ theo behavior, invariant, dependency boundary và caller.
- Tách bug fix hoặc thay đổi yêu cầu khỏi refactoring bảo toàn behavior.
- Lập baseline và characterization tests trước khi thay cấu trúc legacy.
- Sắp xếp thứ tự xử lý Long Method, Duplicate Code, Feature Envy, Large Class và Shotgun Surgery.
- Nhận biết khi nhiều thay đổi phải phối hợp trong cùng một lát vì phụ thuộc kỹ thuật.
- Dùng commit, diff, test và rollback để thu hẹp phạm vi điều tra.
- Phân loại test failure thành regression, baseline failure, flaky test, contract break hoặc lỗi môi trường.
- Tránh chia nhỏ giả tạo khiến hệ thống ở trạng thái trung gian không build hoặc không giữ invariant.
- Đánh giá hiệu quả bằng behavior, change coupling, defect và khả năng truy nguyên, không chỉ số file hay số dòng.
- Giải thích rõ trade-off khi phải chọn một lát refactor lớn hơn dự kiến.

## 2. Vì sao không nên sửa nhiều smell cùng lúc?

Giả sử CheckoutService có một method dài, chứa công thức giảm giá bị copy trong InvoiceService, đọc sâu field của Customer, và gọi trực tiếp repository nội bộ. Ta quyết định cùng lúc:

1. Extract Function cho method dài.
2. Extract Class cho discount policy.
3. Move Method sang Customer.
4. Tạo module API mới.
5. Đổi DTO và schema.
6. Chuyển các consumer sang event.

Mỗi thao tác có thể hợp lý khi đứng riêng. Nhưng nếu tổng hợp chúng vào một diff lớn, một test checkout thất bại có thể do rounding, ownership, mapping DTO, transaction hoặc thứ tự event. Người review cũng khó xác định phần nào là refactor và phần nào vô tình đổi behavior.

### 2.1. Ba loại mơ hồ xuất hiện

**Mơ hồ về nguyên nhân:** nhiều thay đổi có thể gây ra cùng một triệu chứng. Ví dụ tổng tiền sai có thể do Extract Function làm đổi thứ tự rounding hoặc do policy dùng chung nhận sai input.

**Mơ hồ về phạm vi:** khi một test fail, không rõ lỗi xuất phát từ class mới, API mới, adapter mới hay caller cũ.

**Mơ hồ về tác động:** nếu hiệu năng giảm hoặc số regression tăng, không biết thay đổi nào tạo ra tác dụng phụ.

Khi các biến số thay đổi cùng lúc, việc so sánh trước/sau không còn giúp xác định nguyên nhân.

### 2.2. Ví dụ về khả năng truy nguyên

| Cách thay đổi | Khi test thất bại | Khả năng khoanh vùng |
| --- | --- | --- |
| Một lát chỉ Extract Function, behavior giữ nguyên | Kiểm tra function mới và caller vừa tách | Cao |
| Một lát tách policy và chuyển một consumer | Kiểm tra contract policy và consumer đó | Khá cao |
| Một diff vừa đổi policy, module API, DTO và database | Có nhiều nguyên nhân cạnh tranh | Thấp |
| Nhiều smell được sửa qua nhiều commit nhỏ, mỗi commit có bằng chứng | Có thể xác định commit/lát làm đổi behavior | Cao |
| Nhiều smell được sửa trong một commit không có test trung gian | Phải tái dựng toàn bộ chuỗi thay đổi | Thấp |

Mục tiêu không phải giảm số dòng trong mỗi commit bằng mọi giá. Mục tiêu là **giảm số giả thuyết cần điều tra khi một kiểm tra thất bại**.

## 3. Phân biệt smell, nguyên nhân và hành động

Một smell là dấu hiệu cần điều tra, không phải một lệnh refactor tự động.

| Dấu hiệu | Nguyên nhân có thể có | Hành động có thể cân nhắc |
| --- | --- | --- |
| Long Method | Nhiều bước, mức trừu tượng hoặc side effect trộn lẫn | Extract Function, Decompose Conditional |
| Duplicate Code | Một policy bị copy, hoặc hai quy tắc chỉ giống bề ngoài | Extract Policy nếu semantics thực sự giống |
| Feature Envy | Hành vi nằm xa dữ liệu/invariant mà nó sử dụng | Move Method hoặc chuyển trách nhiệm |
| Large Class | Nhiều lý do thay đổi độc lập | Extract Class theo trục trách nhiệm |
| Shotgun Surgery | Một thay đổi phải sửa nhiều nơi | Làm rõ ownership, contract và module boundary |
| Divergent Change | Một class đổi vì nhiều loại yêu cầu | Tách trách nhiệm theo trục thay đổi |
| Inappropriate Intimacy | Thành phần biết quá sâu nội bộ thành phần khác | Encapsulation, facade hoặc public API hẹp |

Ví dụ, hai đoạn tính phí giống nhau chưa chắc là Duplicate Code. Một đoạn có thể tính phí dự kiến, đoạn còn lại tính số tiền đã quyết toán với quy tắc làm tròn khác. Hợp nhất chúng trước khi xác nhận semantics có thể tạo regression.

### 3.1. Một smell có thể là triệu chứng của smell khác

Long Method có thể chứa một bản copy của policy. Large Class có thể phát sinh vì nhiều consumer chuyển trách nhiệm vào cùng một manager. Shotgun Surgery có thể là hậu quả của ownership không rõ, chứ không chỉ là nhiều file.

Hãy tìm **nguyên nhân gây pain** thay vì đếm số smell. Nếu một nguyên nhân tạo ra ba dấu hiệu, một refactor đúng có thể giảm cả ba; nhưng vẫn cần kiểm tra tác động sau từng lát.

### 3.2. Không cần xử lý mọi smell trong một lượt

Một class có năm smell không bắt buộc phải có năm refactor ngay. Ưu tiên theo rủi ro, thay đổi sắp tới, khả năng kiểm chứng và phụ thuộc. Có thể ghi nhận các smell còn lại để xử lý khi có bằng chứng hoặc cửa sổ phù hợp.

## 4. Định nghĩa một lát refactoring có thể kiểm chứng

Một lát refactoring tốt có sáu thành phần:

1. **Mục tiêu cấu trúc:** ví dụ tách phép tính discount khỏi CheckoutService.
2. **Behavior cần giữ:** cùng input và trạng thái cho cùng output, error và side effect.
3. **Phạm vi caller:** method/class/module nào chịu ảnh hưởng.
4. **Bằng chứng trước thay đổi:** test, log, contract hoặc case nghiệp vụ.
5. **Kiểm tra sau thay đổi:** test nào có thể phát hiện sai lệch.
6. **Điểm quay lui:** commit hoặc ranh giới thay đổi có thể revert mà không làm hỏng phần đã ổn định.

### 4.1. Một mục tiêu chính không có nghĩa chỉ sửa một dòng

Tách một method có thể cần tạo file mới, cập nhật import và sửa vài caller. Những chỉnh sửa này có thể thuộc cùng một lát nếu tất cả phục vụ một mục tiêu và được kiểm tra bằng cùng một contract.

Ngược lại, chỉ đổi hai dòng nhưng đồng thời thay quy tắc rounding và cách ghi database là hai thay đổi về behavior/rủi ro khác nhau.

### 4.2. Dùng câu mô tả mục tiêu

Một mô tả tốt:

> Tách phép tính discount thuần khỏi CheckoutService, giữ nguyên kết quả cho các loại khách và ngưỡng hiện tại; các caller vẫn nhận cùng kết quả.

Một mô tả quá rộng:

> Dọn CheckoutService, sửa các smell và cải thiện kiến trúc checkout.

Mô tả đầu có thể kiểm chứng. Mô tả sau không nói rõ behavior, phạm vi hoặc tiêu chí hoàn tất.

## 5. Phân biệt refactoring với thay đổi behavior

Refactoring theo nghĩa chặt chẽ là thay cấu trúc code trong khi không đổi behavior quan sát được. Bug fix hoặc thay đổi yêu cầu có thể cần thiết trong cùng khu vực, nhưng cần nhận diện riêng.

Ví dụ, code hiện tại dùng Math.round, nhưng nghiệp vụ mới yêu cầu Math.floor. Thay toán tử không phải refactoring bảo toàn behavior; đó là thay đổi quy tắc.

### 5.1. Tách hai mục tiêu

| Mục tiêu | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Refactoring | Cùng input có giữ output, lỗi và side effect không? | Characterization/regression tests |
| Bug fix | Behavior hiện tại sai ở trường hợp nào? | Bug report, yêu cầu, test tái hiện |
| Feature change | Quy tắc mới được yêu cầu là gì? | Product/domain acceptance criteria |
| Migration | Dữ liệu/contract cũ chuyển sang mới ra sao? | Compatibility và migration tests |

Nếu cần cả refactor lẫn bug fix, có thể thực hiện gần nhau nhưng phải phân biệt commit, test và lý do. Ví dụ, trước tiên tách calculation giữ nguyên công thức; sau đó thay rounding theo ticket riêng.

### 5.2. Khi không thể tách vật lý

Đôi khi bug chỉ có thể sửa an toàn khi đang tách một method hoặc đổi contract. Khi đó:

- Ghi rõ behavior cũ và behavior mới.
- Có test tái hiện bug trước khi sửa.
- Tách phần cấu trúc và phần semantics trong diff nếu khả thi.
- Nếu phải chung một commit, mô tả từng thay đổi và test riêng.
- Không gọi toàn bộ thay đổi là refactoring bảo toàn behavior.

Sự minh bạch về behavior quan trọng hơn việc ép mọi thay đổi vào một loại nhãn.

## 6. Baseline và characterization tests

Trước khi thay code legacy, ghi lại behavior đang được consumer sử dụng. Test nên bao phủ các trường hợp làm thay đổi quyết định:

- Input hợp lệ và không hợp lệ.
- Boundary values.
- State transitions.
- Null/empty/missing data.
- Error và exception.
- Side effect và thứ tự thực hiện.
- Rounding, timezone hoặc locale nếu liên quan.
- Authorization và tenant scope.
- Duplicate request/retry nếu có.

Ví dụ:

~~~typescript
function calculateDiscount(
  customerType: string,
  total: number
): number {
  if (customerType === "VIP" && total >= 2_000_000) {
    return Math.floor(total * 0.10);
  }

  if (customerType === "VIP") {
    return Math.floor(total * 0.05);
  }

  if (customerType === "MEMBER" && total >= 1_000_000) {
    return Math.floor(total * 0.03);
  }

  return 0;
}
~~~

Characterization tests ghi nhận behavior hiện tại:

~~~typescript
describe("legacy discount behavior", () => {
  it.each([
    ["VIP", 2_000_000, 200_000],
    ["VIP", 1_999_999, 99_999],
    ["MEMBER", 1_000_000, 30_000],
    ["MEMBER", 999_999, 0],
    ["STANDARD", 2_000_000, 0]
  ])("keeps the existing result", (type, total, expected) => {
    expect(calculateDiscount(type, total)).toBe(expected);
  });
});
~~~

Các giá trị trên chỉ minh họa. Trước khi dùng trong dự án thật, xác nhận quy tắc giảm giá và cách làm tròn với owner nghiệp vụ.

### 6.1. Test phải có assertion có ý nghĩa

Một test chỉ xác nhận function được gọi không đủ để chứng minh behavior giữ nguyên. Hãy kiểm tra output, state, error hoặc side effect mà caller quan sát được.

### 6.2. Baseline không nhất thiết xanh hoàn toàn

Ghi nhận test fail/flaky đã tồn tại trước khi refactor. Khi có failure mới, so với baseline để tránh nhầm lỗi cũ với regression. Không được dùng baseline đỏ để bỏ qua một lỗi mới chưa được phân loại.

## 7. Trình tự xử lý các smell có liên hệ

Không có thứ tự cố định cho mọi codebase. Một cách tiếp cận thường hữu ích:

1. Bảo vệ behavior bằng test.
2. Tách logic thuần hoặc một bước có ranh giới rõ.
3. Làm rõ ownership của policy và dữ liệu.
4. Di chuyển trách nhiệm về nơi sở hữu invariant.
5. Tạo contract/module boundary nếu có bằng chứng coupling.
6. Chuyển từng consumer.
7. Xóa bản copy hoặc đường truy cập cũ sau khi không còn consumer.
8. Chạy regression/integration tests ở mốc tích hợp.

### 7.1. Tại sao không bắt đầu bằng module boundary?

Nếu logic bên trong còn chưa rõ, tạo API mới có thể chỉ đóng gói một method lớn và các conditional rối vào facade. Trước tiên cần hiểu behavior và trách nhiệm. Nhưng nếu vấn đề chính là dữ liệu bị truy cập xuyên module, có thể cần tạo boundary sớm để bảo vệ ownership.

### 7.2. Không nhất thiết tách method trước mọi thứ

Một method có thể dài vì nó điều phối một transaction có thứ tự rõ. Extract Function vô tội vạ có thể tạo nhiều helper khó hiểu. Chỉ tách khi một đoạn có ý nghĩa riêng, có thể đặt tên và giúp đọc/test tốt hơn.

### 7.3. Thứ tự phải theo dependency thật

Nếu Move Method cần type mới, tạo type/contract trước có thể hợp lý. Nếu hợp nhất Duplicate Code yêu cầu xác nhận hai policy giống nhau, test semantics trước khi xóa bản copy. Không áp dụng một checklist cứng mà bỏ qua dependency graph.

## 8. Case study: CheckoutService có nhiều smell

Giả sử một hệ thống bán hàng có class:

~~~typescript
class CheckoutService {
  async checkout(order: Order, customer: Customer): Promise<void> {
    if (customer.type === "VIP") {
      if (order.total >= 2_000_000) {
        order.discount = Math.floor(order.total * 0.10);
      } else {
        order.discount = Math.floor(order.total * 0.05);
      }
    } else if (
      customer.type === "MEMBER" &&
      order.total >= 1_000_000
    ) {
      order.discount = Math.floor(order.total * 0.03);
    }

    const tax = Math.round(
      (order.total - order.discount) * order.taxRate
    );

    order.finalTotal = order.total - order.discount + tax;

    await database.save(order);

    if (customer.email) {
      await fetch("/notifications/checkout", {
        method: "POST",
        body: JSON.stringify({
          orderId: order.id,
          total: order.finalTotal
        })
      });
    }
  }
}
~~~

Trong hệ thống còn có InvoiceService với công thức discount tương tự. CheckoutService cũng đọc sâu customer, ghi database trực tiếp và gửi HTTP.

Các smell có thể gồm:

- **Long Method:** tính discount, tax, lưu order và notification trong một method.
- **Duplicate Code:** discount logic xuất hiện ở invoice.
- **Feature Envy:** một số quyết định customer-specific có thể nằm sai nơi.
- **Large Class:** nếu class còn chứa nhiều workflow khác.
- **Shotgun Surgery:** thay policy có thể buộc sửa checkout và invoice.

Không nên xử lý cả năm dấu hiệu trong một diff. Trước tiên xác nhận policy discount có thực sự giống nhau, customer có sở hữu hành vi hay chỉ cung cấp dữ liệu, và notification có contract riêng không.

## 9. Kế hoạch refactor theo từng lát

### Lát 0 — Ghi baseline

- Xác nhận output discount, tax và finalTotal.
- Kiểm tra thứ tự save và notification.
- Ghi nhận exception khi database hoặc HTTP thất bại.
- Tìm caller của checkout và invoice.
- Ghi lại test fail/flaky có sẵn.

**Điều kiện đạt:** Các behavior cần bảo toàn có test hoặc tài liệu xác nhận.

### Lát 1 — Extract discount calculation

Tạo pure function nhận customer type và total. Chỉ chuyển công thức discount, chưa thay ownership hoặc API của module.

Chạy characterization tests và regression tests của CheckoutService.

~~~typescript
function discountFor(
  customerType: string,
  total: number
): number {
  if (customerType === "VIP" && total >= 2_000_000) {
    return Math.floor(total * 0.10);
  }

  if (customerType === "VIP") {
    return Math.floor(total * 0.05);
  }

  if (customerType === "MEMBER" && total >= 1_000_000) {
    return Math.floor(total * 0.03);
  }

  return 0;
}
~~~

**Không** đồng thời chuyển discount sang module mới hoặc thay quy tắc rounding. Mục tiêu là cô lập phép tính và giữ output.

### Lát 2 — Xác minh Duplicate Code

So sánh công thức ở InvoiceService với function mới:

- Input có cùng ý nghĩa không?
- Rounding có giống không?
- Discount được tính trước/sau tax ở cả hai nơi?
- Có khác biệt theo invoice status hoặc thời điểm không?
- Test hiện tại có xác nhận cùng contract không?

Nếu semantics giống nhau, chuyển một consumer sang function dùng chung. Chạy tests cho consumer đó. Sau đó chuyển consumer còn lại ở lát riêng.

Nếu semantics khác nhau, giữ hai policy riêng và đặt tên rõ; đừng hợp nhất chỉ vì code trông giống.

### Lát 3 — Tách orchestration khỏi side effect

Sau khi calculation ổn định, có thể tách persistence và notification qua port:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface CheckoutNotifier {
  notifyCompleted(input: {
    orderId: string;
    total: number;
  }): Promise<void>;
}
~~~

Chỉ tạo seam nếu cần để làm rõ responsibility, testability hoặc boundary. Test thứ tự lưu và thông báo, đặc biệt trường hợp save thất bại. Đây là thay đổi khác với việc tách discount.

### Lát 4 — Xác định ownership trước khi Move Method

Nếu logic đang nằm trong CheckoutService nhưng sử dụng chủ yếu customer policy, xác định Customer có thật sự sở hữu quy tắc đó không. Nếu discount phụ thuộc tổng đơn, campaign, currency và customer tier, một DiscountPolicy có thể là owner hợp lý hơn Customer entity.

Di chuyển method dựa trên ownership và invariant, không dựa vào số field mà method đọc.

### Lát 5 — Chuyển module boundary nếu cần

Nếu Invoice và Checkout import internal policy của nhau hoặc cùng query bảng, tạo public contract nhỏ. Chuyển từng consumer, chạy contract/architecture tests, rồi mới xóa internal path cũ.

### Lát 6 — Đánh giá Large Class/Shotgun Surgery còn lại

Sau các bước trên, xem class còn nhiều lý do thay đổi không và policy change còn buộc sửa nhiều module không. Nếu có bằng chứng mới, tạo lát tiếp theo. Không tiếp tục tách class chỉ vì ban đầu đã liệt kê smell.

## 10. Một thay đổi chính không có nghĩa bỏ qua phụ thuộc

Có trường hợp một thao tác không thể build hoặc giữ invariant nếu tách rời. Ví dụ thay method signature yêu cầu cập nhật cả interface và implementation trong cùng commit. Đó có thể là một lát hợp lệ vì các thay đổi cùng thực hiện một contract change.

Phân biệt:

- **Thay đổi phụ trợ cần thiết:** cập nhật import, signature, implementation, test fixture và caller tối thiểu để một contract duy nhất hoạt động.
- **Thay đổi độc lập:** đổi thuật toán tax, đổi schema, di chuyển ownership và đổi event delivery cùng lúc dù không cần thiết cho mục tiêu chính.

### 10.1. Dùng dependency map

~~~mermaid
flowchart TD
    A[Characterization tests] --> B[Extract pure discount function]
    B --> C{Checkout behavior giữ nguyên?}
    C -->|Không| X[Điều tra / quay lui lát này]
    C -->|Có| D[So sánh invoice policy]
    D --> E{Semantics giống nhau?}
    E -->|Không| F[Giữ policy riêng, đặt tên rõ]
    E -->|Có| G[Chuyển một consumer]
    G --> H[Consumer regression tests]
    H --> I[Chuyển consumer tiếp theo]
    I --> J[Đánh giá boundary và ownership]
~~~

Sơ đồ minh họa thứ tự quyết định, không bắt buộc mọi dự án phải đi đúng chuỗi này. Nếu dependency graph khác, điều chỉnh lát thay đổi sao cho mỗi bước vẫn có thể xác minh.

### 10.2. Khi cần một lát lớn hơn

Nếu đổi interface mà mọi caller phải compile cùng lúc, có thể cần một commit atomic. Hãy giảm rủi ro bằng cách:

- Giữ behavior không đổi.
- Cập nhật toàn bộ caller tối thiểu.
- Không kèm bug fix hoặc schema redesign không cần thiết.
- Chạy type check, contract và consumer tests.
- Đảm bảo revert commit đưa hệ thống về trạng thái hợp lệ.
- Mô tả rõ các phần phụ trợ bắt buộc.

Đơn vị nhỏ nhất không phải luôn là một file hoặc một method. Đó là **đơn vị nhỏ nhất có thể kiểm chứng và quay lui an toàn**.

## 11. Commit và pull request giúp truy nguyên

Một commit tốt ghi một mục tiêu cấu trúc chính. Ví dụ:

- Extract discount calculation without changing results
- Move discount policy behind a shared contract
- Route invoice consumer through discount policy
- Add repository port for checkout persistence

Tên commit nên nói kết quả, không chỉ tên kỹ thuật.

### 11.1. Khi nào tách pull request?

Tách PR khi một thay đổi có thể review và merge độc lập, có test và behavior contract riêng, thay đổi khác chưa sẵn sàng, reviewer cần đánh giá quyết định kiến trúc riêng hoặc có thể deploy/rollback theo bước mà không làm hỏng hệ thống.

Giữ chung PR khi các thay đổi bắt buộc đi cùng để code compile hoặc contract không thể ở trạng thái trung gian. Dù vậy, vẫn có thể chia commit logic bên trong PR.

### 11.2. Không tạo commit giả tạo

Không cần tạo commit cho từng lần đổi tên biến hoặc mỗi lần test chạy. Commit quá vụn, không build hoặc không có ý nghĩa khiến lịch sử khó đọc. Mỗi commit nên là một lát có trạng thái nhất quán, có thể review và hiểu được.

### 11.3. Commit không thay thế test

Một commit nhỏ vẫn có thể sai. Kích thước diff hỗ trợ truy nguyên; test và review mới cung cấp bằng chứng behavior.

## 12. Chiến lược khi test thất bại

Khi một test đỏ sau refactor:

1. Dừng thêm thay đổi.
2. Xác nhận test thực sự chạy và không bị skip.
3. Chạy riêng test lỗi để tái hiện.
4. So sánh với baseline.
5. Xác định lát/commit gần nhất làm test đổi trạng thái.
6. Đọc diff và dependency liên quan.
7. Phân loại lỗi trước khi sửa.
8. Sửa nguyên nhân nhỏ nhất hoặc revert lát có vấn đề.
9. Chạy lại test lỗi và regression suite bị ảnh hưởng.
10. Chỉ tiếp tục khi đã hiểu failure.

### 12.1. Dùng git bisect khi phạm vi commit lớn

Nếu có một chuỗi commit và biết mốc cuối pass, mốc đầu fail, git bisect có thể tìm commit đầu tiên làm thay đổi kết quả. Điều này hữu ích khi test có thể chạy lặp lại ổn định.

Không dùng bisect với test flaky hoặc phụ thuộc dữ liệu ngoài chưa được kiểm soát; kết quả sẽ thiếu tin cậy.

### 12.2. Revert là một công cụ chẩn đoán

Nếu revert một lát làm test trở lại pass, đó là bằng chứng lát đó liên quan đến regression. Nó chưa chứng minh dòng code nào sai; tiếp tục thu hẹp trong diff và tái hiện với test nhỏ.

### 12.3. Không sửa nhiều thứ để làm test xanh

Nếu test fail do rounding, không đồng thời đổi naming, repository và notification chỉ để chạy lại. Sửa nguyên nhân cụ thể, giữ diff tập trung và chạy test liên quan.

## 13. Phân loại failure trước khi kết luận

| Failure | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Regression | Behavior đổi sau lát refactor | Tái hiện, đọc diff, sửa hoặc revert |
| Baseline failure | Đã fail trước khi bắt đầu | Ghi nhận, không quy sai cho refactor |
| Test expectation cũ | Test khóa vào implementation đã đổi | Xác minh contract rồi thay test phù hợp |
| Contract break | Consumer/provider hiểu khác input/output | Sửa contract/mapping hoặc compatibility |
| Flaky/environment | Fail không ổn định theo thời gian hoặc môi trường | Cô lập clock, network, state và cleanup |
| Concurrency failure | Chỉ fail khi chạy song song hoặc tải cạnh tranh | Kiểm tra atomicity, locking và shared resource |
| Build/type failure | Signature/import/type không đồng bộ | Hoàn thiện lát contract và chạy build |
| Infrastructure failure | DB/service/runner không sẵn sàng | Xác minh môi trường, chạy lại có kiểm soát |

Một test xanh sau khi retry không đủ để đóng failure nếu nguyên nhân flaky chưa được hiểu.

## 14. Tránh chia lát thay đổi quá nhỏ hoặc quá lớn

### Quá nhỏ

- Extract một helper chỉ được gọi một lần nhưng tên không làm rõ ý định.
- Tạo interface cho một private function thuần chỉ để mock.
- Commit từng import update riêng khiến code không build.
- Chạy test không liên quan sau mỗi lần format.

Hệ quả: nhiều ceremony, lịch sử commit nhiễu và tăng overhead review.

### Quá lớn

- Tách class, đổi API, schema và event trong cùng một diff.
- Thay nhiều policy và consumer mà không có test trung gian.
- Gộp refactor, bug fix và feature change.
- Xóa đường tương thích trước khi xác nhận mọi consumer đã chuyển.

Hệ quả: khó định vị regression, review nặng và rollback nguy hiểm.

### 14.1. Quy tắc thực dụng

Hãy chia theo **một behavior/invariant hoặc một contract boundary**, không theo số dòng. Nếu một lát chạm nhiều file nhưng chỉ phục vụ một contract, nó có thể hợp lý. Nếu một file chứa hai thay đổi độc lập, nên tách dù chỉ có một file.

## 15. Không để smell mới phát sinh khi tách smell cũ

Refactor từng smell riêng không có nghĩa tách máy móc. Một số cách tách có thể tạo thêm smell:

- Extract Function quá mức tạo hàng loạt helper tên chung chung.
- Extract Class tạo một lớp chỉ chuyển tiếp mọi method, thành Middle Man.
- Move Method sang object không sở hữu invariant làm tăng Feature Envy ở chiều ngược lại.
- Hợp nhất Duplicate Code vào CommonUtils tạo God Module.
- Tạo facade phơi toàn bộ internal entity, giữ nguyên coupling.
- Tách module nhưng vẫn chia sẻ database và transaction không rõ owner.

Sau mỗi lát, hỏi: cấu trúc mới có giảm pain đã xác định không, và có tạo thêm dependency hoặc indirection không cần thiết không?

### 15.1. Không theo đuổi số lượng smell bằng không

Smell là heuristic. Một switch nhỏ có thể rõ hơn hierarchy nhiều class. Một đoạn logic trùng ngắn nhưng có semantics khác nhau có thể nên giữ riêng. Một class lớn có thể là aggregate có cohesion tốt. Mục tiêu là giảm rủi ro và chi phí thay đổi, không phải xóa mọi pattern trông giống catalog.

## 16. Kiểm soát behavior trong các lát liên tiếp

Một chuỗi refactor có thể giữ behavior ở mỗi lát nếu contract được xác định. Ví dụ:

| Lát | Thay đổi | Behavior cần giữ | Kiểm tra |
| --- | --- | --- | --- |
| 0 | Baseline | Output/error/side effect hiện tại | Characterization tests |
| 1 | Extract Function | Cùng input cho cùng discount | Unit + caller regression |
| 2 | Tạo policy module | Contract calculation không đổi | Policy unit + type check |
| 3 | Chuyển Invoice consumer | Invoice output không đổi | Invoice regression |
| 4 | Chuyển Checkout consumer | Checkout output và side effect không đổi | Checkout regression |
| 5 | Xóa bản copy | Không còn consumer cũ | Search/call graph + full relevant tests |
| 6 | Tách persistence seam | Transaction/state behavior giữ nguyên | Repository integration |

Nếu behavior thay đổi có chủ đích, đánh dấu rõ lát nào chứa thay đổi đó và viết acceptance test tương ứng.

## 17. Test cho từng smell trong phạm vi riêng

| Smell | Lát đầu nên cô lập | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Long Method | Tách một đoạn có tên và ý nghĩa rõ | Input/output, branch, exception, side effect |
| Duplicate Code | Xác minh hai đoạn có cùng semantics | Boundary cases, rounding, version/policy |
| Feature Envy | Di chuyển một behavior về owner đúng | Invariant, caller behavior, dependency direction |
| Large Class | Tách một nhóm trách nhiệm độc lập | Contract của class cũ và class mới |
| Shotgun Surgery | Chọn một policy/contract xuyên module | Consumer tests, import rules, change coupling |

### 17.1. Long Method

Không tách toàn bộ method thành mười helper cùng lúc. Tách một bước có ý nghĩa, chạy test caller và helper, rồi quyết định bước tiếp theo.

### 17.2. Duplicate Code

Trước khi gom, so sánh semantics và test. Sau khi gom, chuyển một consumer, xác minh, rồi chuyển consumer tiếp. Không xóa bản copy còn được dùng bởi một policy khác.

### 17.3. Feature Envy

Xác định object sở hữu invariant trước khi Move Method. Nếu method phụ thuộc cả dữ liệu Customer và Order, có thể nó thuộc một domain policy riêng thay vì chuyển qua lại giữa hai entity.

### 17.4. Large Class

Chọn một nhóm method có lý do thay đổi độc lập. Giữ facade mỏng nếu cần tương thích caller cũ; không tách tất cả trách nhiệm trong một lượt nếu chưa có tests cho từng nhóm.

### 17.5. Shotgun Surgery

Đây thường là vấn đề nhiều consumer và boundary. Chọn một contract, chuyển một nhóm consumer và thêm architecture/contract tests trước khi loại bỏ đường truy cập cũ.

## 18. Đo khả năng truy nguyên và chất lượng refactor

Có thể theo dõi:

- Số test failures mới sau mỗi lát.
- Thời gian từ failure đến khi xác định được commit/lý do.
- Số file/module thay đổi trong một nhóm.
- Số behavior/contract độc lập được đổi cùng lúc.
- Tỷ lệ commit có test liên quan.
- Số lần phải revert hoặc hotfix.
- Số consumer còn phụ thuộc internal API cũ.
- Change coupling trước/sau.
- Số regression của policy đã refactor.
- Thời gian review và số vòng review do phạm vi khó hiểu.

Không có ngưỡng chung cho mọi dự án. Một thay đổi cross-module có thể hợp lý nếu contract duy nhất và có test đầy đủ; một thay đổi nhỏ vẫn có thể khó truy nguyên nếu nó đụng nhiều global state.

### 18.1. Đừng tối ưu chỉ số commit size

Commit nhỏ không đồng nghĩa chất lượng cao. Đừng chia một thao tác atomic thành nhiều commit không build chỉ để số dòng thấp. Hãy tối ưu khả năng hiểu, review, test và rollback.

### 18.2. Đo cả chi phí của quá nhiều lát

Nếu mỗi lát cần review, CI và release riêng, overhead có thể tăng. Gộp các thao tác phụ thuộc chặt khi cần, nhưng giữ một mục tiêu chính và test evidence rõ.

## 19. Quy trình thực hiện trong một pull request

Một PR refactor có thể mô tả:

**Problem:** Discount policy đang nằm trong CheckoutService và có một bản copy ở InvoiceService. Mỗi thay đổi cần sửa hai nơi, test boundary chưa đủ.

**Behavior to preserve:** Các loại customer, threshold, rounding và thứ tự tính tax hiện tại.

**Slices:**
1. Thêm characterization tests.
2. Extract pure discount function.
3. Tạo DiscountPolicy và chuyển checkout.
4. Chuyển invoice sau khi xác minh semantics.
5. Xóa bản copy cũ và thêm rule ngăn import nội bộ nếu cần.

**Validation:**
- Unit tests cho discount policy.
- Regression tests cho Checkout và Invoice.
- Type check/build.
- Contract/architecture tests nếu public boundary thay đổi.

**Risks:** Rounding, consumer còn sót, thứ tự tính tax và compatibility.

**Done:** Mọi consumer dùng policy có owner; output và side effect giữ đúng; test và build pass; không còn bản copy không chủ đích.

Cách mô tả này giúp reviewer hiểu mục tiêu và kiểm tra từng phần trong diff.

## 20. Những đánh đổi cần cân nhắc

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Một smell mỗi lát | Dễ truy nguyên và rollback | Nhiều vòng review/CI hơn |
| Nhiều thay đổi phụ thuộc trong một lát | Giữ contract/build nhất quán | Diff lớn hơn, cần test rõ |
| Tách PR | Review và merge độc lập | Có thể cần compatibility layer |
| Giữ chung PR, tách commit | Một lần phối hợp nhưng lịch sử rõ | PR vẫn cần reviewer hiểu toàn bộ |
| Refactor trước bug fix | Có thể làm logic dễ sửa hơn | Tốn thêm thời gian trước khi giảm lỗi |
| Bug fix trước refactor | Giảm thiệt hại nhanh | Có thể phải sửa trong cấu trúc khó hiểu |
| Giữ bản copy tạm thời | Migration từng consumer an toàn | Tạm thời còn duplicate logic |
| Xóa ngay bản copy | Giảm code song song | Rủi ro nếu còn consumer hoặc semantics khác |

Không có lựa chọn tối ưu trong mọi trường hợp. Chọn theo dependency, blast radius, khả năng test và yêu cầu release.

## 21. Những sai lầm thường gặp

### Sai lầm 1 — Sửa mọi smell được tìm thấy

Một lượt thay đổi quá rộng làm mờ nguyên nhân. Chọn smell có rủi ro và mục tiêu rõ trước.

### Sai lầm 2 — Chia theo số file

Số file không phản ánh behavior. Chia theo invariant, contract và dependency.

### Sai lầm 3 — Gộp bug fix vào refactor

Behavior cũ/mới bị lẫn. Ghi test và commit riêng nếu có thể.

### Sai lầm 4 — Extract mọi đoạn dài

Tạo nhiều helper nhỏ nhưng không có ý nghĩa. Chỉ tách khi tên và ranh giới giúp hiểu.

### Sai lầm 5 — Hợp nhất code giống bề ngoài

Rounding, policy version hoặc side effect có thể khác. Xác minh semantics trước.

### Sai lầm 6 — Move Method theo số field

Đọc nhiều field không đủ chứng minh object kia sở hữu hành vi. Xem invariant và domain ownership.

### Sai lầm 7 — Đổi module API cùng lúc với mọi consumer

Khó biết consumer nào làm contract vỡ. Chuyển từng nhóm và test.

### Sai lầm 8 — Xóa compatibility path quá sớm

Có thể còn caller ngoài phạm vi tìm kiếm. Kiểm kê consumer trước khi xóa.

### Sai lầm 9 — Tạo commit quá vụn

Commit không build hoặc không có mục tiêu gây khó review. Giữ lát nhỏ nhưng nhất quán.

### Sai lầm 10 — Một commit khổng lồ

Không biết test failure đến từ thay đổi nào. Chia theo mục tiêu và boundary.

### Sai lầm 11 — Tiếp tục sau khi test đỏ

Phạm vi nguyên nhân tăng. Dừng, tái hiện và xử lý trước.

### Sai lầm 12 — Dựa vào retry để che flaky test

Test không ổn định vẫn là rủi ro. Kiểm soát thời gian, random, resource và cleanup.

### Sai lầm 13 — Đánh giá thành công bằng LOC

Refactor có thể tăng dòng nhưng giảm coupling. Đo behavior và change cost.

### Sai lầm 14 — Tách lớp nhưng giữ dependency cũ

Class mới vẫn gọi global hoặc import internal. Kiểm tra dependency graph sau mỗi lát.

### Sai lầm 15 — Không có điểm quay lui

Một thay đổi cross-module không thể revert riêng có thể làm rollback production khó. Thiết kế migration/compatibility trước.

## 22. Bài tập thực hành

### Bài A — Một class có bốn smell

CheckoutService có Long Method, Duplicate Code, Feature Envy và gọi database trực tiếp.

**Gợi ý:** Đừng sửa tất cả. Ghi baseline, tách calculation thuần, xác minh duplicate semantics, chuyển consumer, rồi xử lý persistence seam ở lát khác.

### Bài B — Hai công thức trông giống nhau

Checkout dùng Math.floor, Invoice dùng Math.round.

**Gợi ý:** Chưa thể kết luận Duplicate Code. Xác minh policy và nghiệp vụ trước khi gom.

### Bài C — Test fail sau Extract Function

Tổng tiền thay đổi ở một boundary.

**Gợi ý:** Dừng. So sánh output cũ/mới, kiểm tra rounding và thứ tự phép tính. Không chuyển tiếp sang Extract Class.

### Bài D — API đổi buộc cập nhật nhiều caller

Một method public đổi từ boolean sang discriminated union.

**Gợi ý:** Có thể cần một lát atomic gồm type, implementation và caller tối thiểu để build. Không kèm đổi database hoặc policy độc lập.

### Bài E — Move Method và authorization

Một method đọc nhiều field Customer nhưng cũng kiểm tra tenant permission.

**Gợi ý:** Phân biệt domain policy với authorization boundary. Không chuyển toàn bộ method vào Customer chỉ vì nó đọc nhiều field.

### Bài F — Nhiều consumer dùng policy chung

Invoice, Checkout và Report đều có discount copy.

**Gợi ý:** Chuyển từng consumer sau khi xác nhận semantics. Giữ bản copy tạm thời cho consumer chưa migrate; xóa sau khi tìm đủ caller.

### Bài G — Một PR đổi schema, API và event

Test integration fail nhưng không rõ nguyên nhân.

**Gợi ý:** Phân tách diff theo persistence, public API và event contract nếu có thể. Nếu cần atomic, viết test cho từng contract và ghi rõ thứ tự dependency.

### Bài H — Commit nhỏ không build

Mỗi commit chỉ chuyển một import, nhưng trạng thái giữa commit không compile.

**Gợi ý:** Gộp thay đổi phụ trợ thành một lát nhất quán. Commit nhỏ phải có ý nghĩa và có thể kiểm tra, không chỉ ít dòng.

### Bài I — Test chỉ fail khi chạy suite

Một test mới pass riêng nhưng fail khi chạy cùng test khác.

**Gợi ý:** Kiểm tra global state, fixture dùng chung, clock, DB cleanup và parallelism. Đây có thể là test interference, không phải regression logic.

### Bài J — Revert làm test pass lại

Sau khi revert một commit, suite trở lại xanh.

**Gợi ý:** Commit có liên quan đến regression. Thu hẹp diff và tạo test tái hiện; revert chưa tự chỉ ra dòng lỗi.

### Bài K — Sửa bug khẩn cấp trong class lớn

Một lỗi tính phí đang gây sai tiền, refactor toàn class cần nhiều ngày.

**Gợi ý:** Mitigate/bug fix theo lát nhỏ với test tái hiện trước; refactor sau khi rủi ro được kiểm soát. Tách rõ behavior change.

### Bài L — Extract Class tạo Middle Man

Class mới chỉ forward mọi method sang class cũ.

**Gợi ý:** Kiểm tra trách nhiệm và contract. Nếu không có ownership hoặc abstraction có nghĩa, có thể không cần lớp mới.

### Bài M — Shotgun Surgery nhưng nhiều thay đổi thực sự độc lập

Một ticket thay đổi trạng thái đơn, email template và báo cáo.

**Gợi ý:** Xác định chúng có cùng một contract hay chỉ cùng ticket. Có thể cần ba lát riêng, mỗi lát có test riêng.

### Bài N — Không thể tách migration

API và schema phải đổi cùng lúc để bảo đảm consistency.

**Gợi ý:** Một lát lớn hơn có thể cần thiết. Dùng compatibility/versioning, migration test, backup, rollback/recovery và test contract rõ; tránh thêm smell cleanup không liên quan.

## 23. Checklist kiểm soát phạm vi refactoring

- [ ] Tôi phân biệt smell, nguyên nhân và hành động refactor.
- [ ] Tôi xác định một mục tiêu cấu trúc chính cho mỗi lát.
- [ ] Tôi nêu behavior/invariant cần giữ hoặc behavior cố ý thay đổi.
- [ ] Tôi đã đọc caller, test và dependency liên quan.
- [ ] Baseline và failure có sẵn được ghi nhận.
- [ ] Characterization tests bảo vệ behavior chưa được mô tả đầy đủ.
- [ ] Tôi không hợp nhất code chỉ vì cú pháp trông giống nhau.
- [ ] Tôi xác định ownership trước khi Move Method hoặc Extract Class.
- [ ] Các thay đổi phụ trợ cần thiết được giữ trong cùng lát nhất quán.
- [ ] Các thay đổi độc lập như schema, API và policy được tách nếu có thể.
- [ ] Mỗi lát có test phù hợp và điểm quay lui rõ.
- [ ] Tôi đọc diff sau khi test pass.
- [ ] Test failure được tái hiện và phân loại trước khi tiếp tục.
- [ ] Tôi không gộp bug fix/feature change vào refactor mà không đánh dấu.
- [ ] Consumer được chuyển từng bước trước khi xóa compatibility path.
- [ ] Commit/PR mô tả outcome và bằng chứng.
- [ ] Tôi không tối ưu commit size đến mức tạo trạng thái không build.
- [ ] Tôi không đánh giá thành công chỉ bằng LOC hoặc số smell đã xóa.
- [ ] Tôi kiểm tra dependency và smell mới phát sinh sau mỗi lát.
- [ ] Tôi ghi rõ trade-off nếu một thay đổi phải lớn hơn lát thông thường.

## 24. Kết luận

**Tránh sửa nhiều dấu hiệu cùng lúc giúp giữ rõ quan hệ giữa một thay đổi và kết quả kiểm thử.** Hãy xác định smell là tín hiệu, tìm nguyên nhân, ghi behavior cần giữ, rồi chia công việc thành lát có một mục tiêu cấu trúc chính. Một lát có thể chạm nhiều file nếu chúng cùng phục vụ một contract; điều cần tránh là trộn nhiều thay đổi độc lập khiến regression khó truy nguyên.

Khi các smell phụ thuộc nhau, sắp xếp theo dependency thật: bảo vệ behavior, làm rõ policy, chuyển consumer và xử lý boundary theo từng bước. Nếu một contract bắt buộc nhiều chỉnh sửa cùng lúc, giữ chúng trong một lát atomic có test và rollback rõ. Khi test đỏ, dừng mở rộng, tái hiện và thu hẹp nguyên nhân. Thành công là **mỗi thay đổi có mục đích, có bằng chứng và có thể giải thích được**, không phải xử lý nhiều smell nhất trong một lần.
