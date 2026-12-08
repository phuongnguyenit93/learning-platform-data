# Phát hiện kiểm thử phụ thuộc chi tiết cài đặt và thường vỡ khi tái cấu trúc

Một nhóm phát triển đổi cách triển khai OrderService: thay ba lời gọi helper bằng một hàm pricing, đổi cấu trúc object nội bộ và gom việc ghi dữ liệu qua repository. Kết quả nghiệp vụ vẫn như cũ, nhưng 27 unit test thất bại. Khi xem lỗi, nhóm phát hiện test đang kiểm tra tên private method, thứ tự gọi helper nội bộ, số lần một mock được gọi và cấu trúc object trung gian chưa từng được công bố.

Đây là dấu hiệu của **kiểm thử phụ thuộc chi tiết cài đặt**: test gắn chặt với cách code hiện đang được viết, thay vì bảo vệ hành vi mà người dùng hoặc module phụ thuộc thật sự cần. Một test như vậy có thể thất bại khi refactor đúng, tạo chi phí bảo trì và làm nhóm ngại cải thiện thiết kế.

Bài học thuộc chương **Kiểm thử và chẩn đoán** của module Code Smell. Ta sẽ phân biệt test bảo vệ contract với test soi implementation, nhận diện over-mocking và assertion yếu, chọn ranh giới kiểm thử, rồi refactor test cùng code theo các bước nhỏ. Mục tiêu là để test **báo lỗi khi hành vi bị phá vỡ**, đồng thời cho phép thay đổi cấu trúc bên trong khi contract vẫn được giữ.

Không phải mọi test có mock hoặc kiểm tra lời gọi đều xấu. Nếu một lời gọi là **side effect được cam kết**—ví dụ gửi đúng một lệnh thanh toán theo hợp đồng—thì xác minh nó có thể quan trọng. Vấn đề là test có kiểm tra điều caller cần hay đang khóa một cách triển khai ngẫu nhiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện test phụ thuộc tên private method, thứ tự helper, cấu trúc object nội bộ hoặc số lần gọi không thuộc contract.
2. Phân biệt behavioral assertion, state assertion, interaction assertion và assertion về chi tiết triển khai.
3. Xác định ranh giới giữa unit, integration, component và contract test.
4. Giảm over-mocking bằng cách dùng hàm thuần, fake collaborator và test ở boundary.
5. Viết test theo input/output, invariant, lỗi và side effect được cam kết.
6. Dùng mutation testing, coverage và lịch sử test failure như bằng chứng chẩn đoán, không như mục tiêu tự thân.
7. Refactor test theo từng bước mà vẫn bảo vệ hành vi và tránh bỏ sót regression.

## 1. Test phụ thuộc implementation là gì?

Một test phụ thuộc implementation thất bại vì code được tổ chức khác đi, ngay cả khi hành vi được công bố vẫn đúng.

Ví dụ test đang gọi trực tiếp private method:

~~~typescript
it("calls the internal tax helper", () => {
  const service = new OrderService();
  const spy = vi.spyOn(service as any, "calculateTax");

  service.calculate(input);

  expect(spy).toHaveBeenCalledTimes(1);
});
~~~

Test này khóa tên và cách phân rã nội bộ calculateTax. Nếu refactor gộp công thức vào một hàm thuần, test thất bại dù tổng tiền vẫn đúng.

Một ví dụ khác:

~~~typescript
expect(mockRepository.save).toHaveBeenCalledWith({
  id: "O-1",
  subtotal: 100,
  tax: 10,
  discount: 0,
  total: 110,
  internalVersion: 3
});
~~~

Nếu internalVersion chỉ là chi tiết serialization không thuộc contract, assertion đã khiến test phụ thuộc vào cấu trúc nội bộ. Nếu version là trường persistence được cam kết với adapter, nó có thể là điều cần test ở repository contract test. Ngữ cảnh quyết định.

### 1.1. Bốn dạng assertion

| Dạng | Ví dụ | Khi có giá trị |
| --- | --- | --- |
| Kết quả (state/output) | Tổng tiền bằng 110 | Output là contract của use case |
| Invariant | Không cho discount lớn hơn subtotal | Quy tắc miền phải luôn đúng |
| Tương tác (interaction) | PaymentPort nhận đúng amount và idempotency key | Lời gọi là side effect/contract quan trọng |
| Chi tiết triển khai | Private helper X được gọi đúng một lần | Chỉ hữu ích nếu chính lời gọi đó là contract quan sát được |

Không nên loại bỏ interaction assertions. Hãy hỏi: nếu đổi cách triển khai nhưng vẫn giữ contract, test này có nên tiếp tục pass không? Nếu câu trả lời là có, assertion có thể đang quá chặt.

### 1.2. Test tốt không đồng nghĩa chỉ kiểm tra output cuối

Có hành vi quan trọng thể hiện qua tương tác:

- Không được gửi thanh toán khi input không hợp lệ.
- Khi thanh toán bị từ chối, đơn không được đánh dấu đã thanh toán.
- Khi lưu thành công, event cần được phát theo contract.
- Một lệnh có idempotency key phải được gửi tới payment port.

Đây là các contract về side effect và thứ tự nghiệp vụ, không phải chi tiết helper. Chúng nên được test ở ranh giới phù hợp.

## 2. Phân biệt test theo hành vi và test theo cấu trúc

Giả sử hệ thống tính giá một đơn:

~~~typescript
type PricingInput = {
  subtotal: number;
  taxRate: number;
  discount: number;
};

function calculateTotal(input: PricingInput): number {
  const tax = Math.floor(input.subtotal * input.taxRate);
  return input.subtotal - input.discount + tax;
}
~~~

Một test hành vi:

~~~typescript
it("calculates the total according to the pricing rule", () => {
  expect(calculateTotal({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  })).toBe(1050);
});
~~~

Test mô tả input và kết quả có ý nghĩa. Implementation có thể đổi cách đặt tên biến, tách hàm, dùng value object hoặc thay thuật toán tương đương mà test vẫn giữ nguyên.

Test theo cấu trúc:

~~~typescript
it("calls calculateTax before subtractDiscount", () => {
  const taxSpy = vi.spyOn(pricing as any, "calculateTax");
  const discountSpy = vi.spyOn(pricing as any, "subtractDiscount");

  pricing.calculateTotal(input);

  expect(taxSpy).toHaveBeenCalledBefore(discountSpy);
});
~~~

Nếu contract chỉ quy định tổng cuối cùng và không quy định hai helper, test này khóa thứ tự nội bộ. Nó sẽ vỡ khi một công thức tương đương được tính bằng một biểu thức hoặc một hàm tổng hợp.

**Ngoại lệ:** nếu quy tắc nghiệp vụ thực sự quy định thứ tự áp dụng discount và tax, hãy test kết quả cho các input phân biệt hai thứ tự. Đừng kiểm tra thứ tự gọi private helper để suy ra thứ tự nghiệp vụ.

## 3. Ví dụ: một test brittle và cách viết lại

Giả định hợp đồng:

- Subtotal là số nguyên không âm.
- Thuế bằng 10% subtotal, làm tròn xuống.
- Discount không âm và không vượt subtotal.
- Total = subtotal − discount + tax.
- Input sai bị từ chối.

### 3.1. Implementation ban đầu

~~~typescript
class OrderPricing {
  calculate(input: PricingInput): number {
    const tax = this.calculateTax(input.subtotal, input.taxRate);
    const afterDiscount = this.applyDiscount(
      input.subtotal,
      input.discount
    );

    return afterDiscount + tax;
  }

  private calculateTax(subtotal: number, rate: number): number {
    return Math.floor(subtotal * rate);
  }

  private applyDiscount(subtotal: number, discount: number): number {
    return subtotal - discount;
  }
}
~~~

### 3.2. Test khóa helper

~~~typescript
it("uses the tax helper and discount helper", () => {
  const pricing = new OrderPricing();
  const taxSpy = vi.spyOn(pricing as any, "calculateTax");
  const discountSpy = vi.spyOn(pricing as any, "applyDiscount");

  const total = pricing.calculate({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  });

  expect(taxSpy).toHaveBeenCalledWith(1000, 0.1);
  expect(discountSpy).toHaveBeenCalledWith(1000, 50);
  expect(total).toBe(1050);
});
~~~

Assertion cuối có giá trị. Hai assertion spy chỉ cần thiết nếu việc gọi đúng helper là một contract riêng—điều hiếm khi đúng với private method.

### 3.3. Refactor implementation

~~~typescript
function calculateOrderTotal(input: PricingInput): number {
  validatePricingInput(input);

  const tax = Math.floor(input.subtotal * input.taxRate);
  return input.subtotal - input.discount + tax;
}
~~~

### 3.4. Test theo contract

~~~typescript
it("calculates the expected total", () => {
  expect(calculateOrderTotal({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  })).toBe(1050);
});
~~~

Test vẫn pass khi implementation bỏ hai private helper. Ta đã giữ assertion về kết quả có ý nghĩa, bỏ assertion khóa cấu trúc.

**Lưu ý:** ví dụ đầu và sau cần cùng có validatePricingInput với contract tương ứng; nếu implementation ban đầu chưa validate, phải thêm test input sai và coi đó là sửa hành vi được chủ đích chấp thuận, không tuyên bố refactor thuần giữ mọi behavior.

## 4. Test smell thường gặp

| Dấu hiệu | Vì sao đáng nghi | Hướng kiểm tra |
| --- | --- | --- |
| Test private method | Khóa cấu trúc nội bộ | Có thể kiểm tra qua public behavior không? |
| Mock mọi dependency | Không còn kiểm tra tích hợp giữa các thành phần | Dependency nào thực sự cần cô lập? |
| Assertion số lần gọi helper | Có thể khóa thuật toán | Số lần gọi có phải side effect contract? |
| Snapshot quá rộng | Một thay đổi vô hại làm snapshot lớn thất bại | Snapshot có tập trung vào output công khai? |
| Assert cả object nội bộ | Test biết quá nhiều field implementation | Field nào thuộc contract? |
| Setup quá dài | Test phụ thuộc nhiều chi tiết và fixture | Có thể tạo builder/factory hoặc test nhỏ hơn? |
| Test chỉ kiểm tra không throw | Không chứng minh output đúng | Cần expected result/invariant nào? |
| Test cùng code path với implementation | Có thể lặp lại cùng bug | Expected có độc lập không? |
| Test flaky theo thời gian/thứ tự | Shared state, clock hoặc concurrency | Cô lập state và kiểm soát clock? |
| Một thay đổi nhỏ làm hàng chục test vỡ | Test có coupling quá rộng | Phân loại failure theo contract hay implementation? |

## 5. Over-mocking: khi mock che mất hành vi cần kiểm thử

Mock hữu ích để thay thế boundary không ổn định như network, payment provider hoặc filesystem. Nhưng nếu mock cả object thuần, domain policy và mọi collaborator, test có thể chỉ xác nhận rằng các mock đã được gọi theo kịch bản do chính test dựng.

~~~typescript
const tax = { calculate: vi.fn().mockReturnValue(10) };
const discount = { apply: vi.fn().mockReturnValue(50) };
const total = { add: vi.fn().mockReturnValue(1050) };
~~~

Test có thể pass dù công thức thật sai, vì không có implementation thật nào được chạy.

### 5.1. Khi nên dùng mock

- Muốn xác minh một side effect boundary được gọi với dữ liệu đúng.
- Cần mô phỏng timeout, decline hoặc lỗi khó tái tạo.
- Muốn cô lập use case khỏi hệ thống bên ngoài.
- Cần điều khiển một collaborator không deterministic.

### 5.2. Khi nên dùng real object hoặc fake

- Hàm thuần và value object nhỏ: dùng implementation thật.
- Policy miền không có I/O: dùng implementation thật.
- Repository trong unit test use case: dùng fake có state nếu điều đó giúp kiểm tra kết quả.
- Provider thật: dùng contract/integration test riêng, không gọi network trong mọi unit test.

### 5.3. Mock theo boundary, không theo từng method

Thay vì mock mọi hàm bên trong một pricing module, có thể test pricing thật và chỉ fake PaymentPort. Như vậy test use case vẫn kiểm tra tổng tiền thật được truyền đến boundary thanh toán.
## 6. Ranh giới kiểm thử: unit, integration, component và contract

Một bộ test vững không cố kiểm tra mọi thứ ở cùng một tầng.

| Loại test | Phạm vi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Unit test | Hàm/class nhỏ, không I/O | Quy tắc hoặc biến đổi này có đúng không? |
| Integration test | Nhiều thành phần thật cùng hoạt động | Mapping, query, serialization và wiring có đúng không? |
| Component test | Một thành phần qua public boundary, dependency được kiểm soát | Component có đáp ứng contract với caller không? |
| Contract test | Hai phía của một giao thức | Consumer và provider có hiểu cùng request/response không? |
| End-to-end test | Luồng người dùng qua hệ thống gần thực tế | Quy trình quan trọng có hoạt động từ đầu đến cuối không? |

Không có ranh giới tuyệt đối giống nhau ở mọi kiến trúc. Một repository có thể được kiểm tra bằng integration test với database tạm; một service có thể được kiểm tra bằng component test qua HTTP. Điều quan trọng là test chứng minh hợp đồng nào và tránh lặp cùng một chi tiết ở nhiều tầng.

### 6.1. Unit test cho policy

Một hàm pricing thuần không cần mock repository, payment hay clock. Test input và output trực tiếp, thêm ca biên và input không hợp lệ.

### 6.2. Integration test cho repository

Nếu repository chuyển object miền sang SQL row, cần kiểm tra query, mapping, transaction và constraint với database tương thích. Mock SqlClient có thể kiểm tra câu query được gửi, nhưng không chứng minh schema thật chấp nhận câu query đó.

### 6.3. Contract test cho adapter

Nếu PaymentPort có hợp đồng request/response, test adapter đảm bảo mapping provider đúng. Một bộ contract test dùng chung có thể chạy trên từng adapter, trong khi integration test xác minh SDK/provider thực.

### 6.4. End-to-end có chọn lọc

Giữ một số luồng quan trọng như đặt hàng thành công, thanh toán bị từ chối và đơn không bị đánh dấu paid khi payment thất bại. Không cần dùng end-to-end để kiểm tra mọi biến thể công thức pricing.

## 7. Snapshot test và golden files

Snapshot có thể hữu ích với output có cấu trúc như HTML, JSON hoặc cây UI. Nhưng snapshot quá rộng dễ biến mọi thay đổi vô hại thành test failure.

Ví dụ snapshot toàn bộ object nội bộ:

~~~typescript
expect(debugSerialize(orderService)).toMatchSnapshot();
~~~

Nó có thể ghi cả private state, tên dependency, cache hoặc field triển khai không thuộc API.

Snapshot có phạm vi hợp lý hơn:

~~~typescript
expect(renderInvoice(invoice)).toMatchSnapshot();
~~~

Ở đây output render có thể là contract hiển thị đã được xác nhận. Tuy nhiên cần cân nhắc:

- Snapshot có chứa timestamp, random ID hoặc thứ tự không ổn định không?
- Reviewer có hiểu diff và biết thay đổi nào được chấp thuận không?
- Snapshot có quá lớn khiến thay đổi quan trọng khó thấy không?
- Có assertion semantic bổ sung cho field quan trọng không?
- Golden file có version và nguồn expected rõ ràng không?

Không cập nhật snapshot hàng loạt chỉ để làm CI xanh. Xem từng diff, xác nhận thay đổi đúng contract rồi mới chấp nhận.

## 8. Kiểm tra interaction: điều gì thật sự cần assertion?

Giả sử use case đặt hàng gọi PaymentPort. Có thể cần xác minh:

~~~typescript
expect(payment.charge).toHaveBeenCalledWith({
  accountRef: "ACC-1",
  amountVnd: 1050,
  idempotencyKey: "ORDER-1"
});
~~~

Đây là assertion có ý nghĩa nếu PaymentPort là boundary thanh toán và request phải mang đúng amount/key.

Nhưng assertion về số lần gọi calculateTax, applyDiscount hay buildIntermediateTotal có thể quá chặt nếu đó là private helpers. Nếu contract chỉ quy định tổng cuối cùng, việc gộp chúng hoặc tính bằng một hàm thuần không làm thay đổi contract.

### 8.1. Số lần gọi có thể là contract

- Không được charge hai lần cho cùng một thao tác đã nhận diện.
- Không gửi hai email xác nhận cho cùng event theo contract.
- Một consumer chỉ acknowledge message sau khi xử lý thành công.
- Một API rate-limited không được gọi vượt hạn mức.

Những trường hợp này có hậu quả quan sát được. Số lần gọi helper nội bộ thường không có cùng ý nghĩa.

### 8.2. Thứ tự gọi có thể là contract

Ví dụ không được lưu đơn ở trạng thái PAID trước khi payment được xác nhận. Test thứ tự side effect ở mức use case có thể cần thiết. Nhưng nếu chỉ đổi thứ tự hai phép tính thuần mà kết quả không đổi và contract không yêu cầu, không cần khóa thứ tự helper.

## 9. Test độc lập với thời gian, randomness và shared state

Một test có thể vỡ vì phụ thuộc môi trường:

- Gọi clock thật rồi assert chính xác timestamp.
- Dùng random ID nhưng không inject generator.
- Chia sẻ database row giữa các test.
- Dựa vào thứ tự chạy test.
- Đọc locale/timezone của máy.
- Chờ sleep cố định thay vì đồng bộ theo event.

### 9.1. Inject clock khi thời gian là đầu vào nghiệp vụ

~~~typescript
interface Clock {
  now(): Date;
}

function isPromotionActive(
  startsAt: Date,
  endsAt: Date,
  clock: Clock
): boolean {
  const now = clock.now();
  return now >= startsAt && now < endsAt;
}
~~~

Test có thể dùng fake clock:

~~~typescript
const fixedClock: Clock = {
  now: () => new Date("2026-01-10T00:00:00Z")
};
~~~

Đây là abstraction có lý do nếu thời gian ảnh hưởng behavior. Không cần tạo Clock interface cho mọi nơi gọi Date chỉ để tăng khả năng mock.

### 9.2. Randomness có thể kiểm soát qua generator

Nếu ID ngẫu nhiên là một phần của kết quả cần test, inject ID generator hoặc assert định dạng/invariant thay vì phụ thuộc giá trị ngẫu nhiên cụ thể.

### 9.3. Cô lập state

Mỗi test nên tạo dữ liệu riêng, dọn tài nguyên và tránh phụ thuộc thứ tự. Nếu test cần transaction rollback, database container hoặc fixture chung, ghi rõ phạm vi và bảo đảm parallel tests không tranh chấp.

## 10. Mutation testing và coverage: dùng đúng vai trò

Code coverage cho biết dòng/nhánh nào đã chạy trong test; nó không chứng minh assertion có thể phát hiện lỗi. Test có thể chạy 100% code nhưng chỉ assert rằng hàm không ném lỗi.

Mutation testing cố ý tạo thay đổi nhỏ trong implementation—ví dụ đổi > thành >=, bỏ một điều kiện hoặc đổi phép cộng thành trừ—rồi kiểm tra test có phát hiện không.

### 10.1. Ví dụ mutation

~~~typescript
function isDiscountAllowed(discount: number, subtotal: number): boolean {
  return discount <= subtotal;
}
~~~

Mutation có thể đổi thành:

~~~typescript
function isDiscountAllowed(discount: number, subtotal: number): boolean {
  return discount < subtotal;
}
~~~

Nếu test chỉ có discount nhỏ hơn subtotal, mutation vẫn sống vì test không phân biệt trường hợp discount bằng subtotal. Thêm test boundary:

~~~typescript
expect(isDiscountAllowed(100, 100)).toBe(true);
~~~

Mutation bị tiêu diệt vì test bảo vệ chính sách ở biên.

### 10.2. Đừng tối ưu mutation score mù quáng

Một số mutation không thể quan sát hoặc tương đương về behavior; mutation tool có thể tốn thời gian; score cao không chứng minh contract đầy đủ; test có thể bị viết quá chặt để giết mutation nhưng lại phụ thuộc implementation.

Dùng mutation testing để tìm lỗ hổng assertion ở logic quan trọng, không dùng một con số duy nhất làm thước đo chất lượng.

## 11. Chẩn đoán một đợt test failure sau refactoring

| Dạng failure | Câu hỏi | Hướng xử lý |
| --- | --- | --- |
| Expected business output đổi | Contract có chủ đích đổi không? | Nếu đổi, cập nhật spec/test; nếu không, sửa regression |
| Private method không còn | Test có kiểm tra chi tiết nội bộ? | Viết lại qua public behavior |
| Mock call order đổi | Thứ tự side effect có thuộc contract? | Giữ assertion nếu có hậu quả; bỏ nếu chỉ là helper |
| Snapshot đổi nhiều field | Field nào public/observable? | Thu hẹp snapshot hoặc assertion semantic |
| Integration query lỗi | Adapter/schema có regression? | Kiểm tra bằng DB thật tương thích |
| Flaky timing | Test dựa vào clock/sleep/concurrency? | Kiểm soát time/event/state |
| Nhiều test cùng vỡ ở một helper | Helper có contract chung hay là chi tiết? | Phân loại boundary và sửa test ở tầng đúng |

### 11.1. Quy trình triage

1. Đọc assertion thất bại và xác định điều test đang tuyên bố.
2. Xác nhận hành vi được công bố trước và sau refactor.
3. Kiểm tra test đang đi qua public boundary hay gọi private/internal API.
4. Tìm xem nhiều test có lặp cùng một setup/mock assumption không.
5. Chạy một test hẹp và test integration liên quan để cô lập lỗi.
6. Nếu behavior sai, sửa implementation; nếu assertion khóa detail, sửa test; nếu contract thay đổi, cập nhật spec có chủ đích.
7. Không xóa assertion hoặc cập nhật snapshot chỉ để làm pipeline xanh.

## 12. Quy trình refactor test và implementation an toàn

1. Chọn một behavior quan trọng: tổng tiền đúng, payment decline không lưu trạng thái paid, hoặc lookup không che database failure.
2. Viết contract độc lập: input, output, invariant, lỗi và side effect được cam kết.
3. Phân loại assertion: output/invariant, interaction boundary hay private detail.
4. Tạo test bảo vệ hành vi trước khi xóa test implementation-coupled.
5. Thay test private method bằng public behavior; thay mock chuỗi helper bằng real policy hoặc fake boundary; thu hẹp snapshot.
6. Refactor implementation từng bước và chạy test liên quan sau mỗi bước.
7. Chạy unit, integration/contract rồi một số end-to-end quan trọng.
8. Dùng mutation/coverage để tìm lỗ hổng assertion ở logic rủi ro.
9. Hỏi: đổi tên private method hoặc thay helper bằng hàm thuần thì test nào thất bại?
10. Ghi rõ behavior change nếu refactor đồng thời sửa bug, rounding, lỗi hoặc side effect.

## 13. Bài tập tình huống

### Bài A — Private method bị xóa

Một test gọi trực tiếp calculateTax qua any. Refactor gộp phép tính vào calculateTotal và test thất bại.

**Hướng phân tích:** Nếu calculateTax không phải API công khai, viết test qua tổng tiền và các input boundary. Giữ test riêng cho tax policy nếu nó có contract độc lập.

### Bài B — Mock mọi collaborator

Test OrderService mock Pricing, Discount, Tax, Payment, Repository và Notifier. Nó chỉ assert từng mock được gọi.

**Hướng phân tích:** Test có thể không kiểm tra công thức thật. Dùng pricing implementation thật; fake các boundary side effect cần cô lập; giữ interaction assertions cho payment/persistence nếu contract yêu cầu.

### Bài C — Số lần gọi helper thay đổi

Một helper được gọi một lần trước refactor, sau refactor được gọi hai lần nhưng kết quả và side effect công khai không đổi.

**Hướng phân tích:** Nếu helper thuần và private, assertion số lần gọi có thể khóa detail. Nếu đó là API tính phí hoặc gửi email, số lần gọi có thể quan trọng và cần test boundary.

### Bài D — Payment bị gọi hai lần

Một refactor vô tình gửi hai charge requests cho một order. Test cũ chỉ kiểm tra total.

**Hướng phân tích:** Đây là behavior regression. Bổ sung assertion interaction ở PaymentPort cho đúng một charge theo idempotency contract; kiểm tra cả retry semantics.

### Bài E — Snapshot HTML đổi thứ tự class

CSS class được sắp xếp khác nhưng DOM và behavior không đổi. Snapshot toàn bộ HTML thất bại.

**Hướng phân tích:** Xác định class order có thuộc contract không. Nếu không, dùng semantic DOM assertions hoặc snapshot thu hẹp; nếu output HTML phải byte-stable cho consumer, giữ contract test phù hợp.

### Bài F — Test chỉ assert không throw

Hàm validate luôn trả false nhưng test chỉ expect không throw nên vẫn xanh.

**Hướng phân tích:** Assertion không kiểm tra kết quả. Thêm expected cho valid/invalid, error code và boundary values.

### Bài G — Mutation sống ở biên

Discount bằng subtotal không được test; mutation đổi <= thành < vẫn sống.

**Hướng phân tích:** Bổ sung test boundary từ đặc tả. Không chỉ tăng coverage bằng cách chạy thêm input ngẫu nhiên không có expected rõ.

### Bài H — Test phụ thuộc thứ tự

Test B chỉ pass khi test A chạy trước vì dùng chung in-memory store.

**Hướng phân tích:** Cô lập fixture/state, reset đúng boundary hoặc tạo store riêng. Test độc lập và chạy được song song.

### Bài I — Mock repository nhưng query SQL sai

Unit test use case xanh vì mock luôn trả success. Integration test với database phát hiện cột sai tên.

**Hướng phân tích:** Unit test bảo vệ orchestration; repository integration test bảo vệ SQL mapping/schema. Không bắt mock unit test chứng minh query thật.

### Bài J — Clock thật gây flaky

Test promotion active đôi lúc thất bại qua nửa đêm.

**Hướng phân tích:** Nếu thời gian thuộc behavior, inject clock/fixed instant. Kiểm tra timezone và boundary start/end; tránh sleep.

### Bài K — API contract thay đổi

Một field public được thêm và snapshot response đổi. Consumer cần field mới.

**Hướng phân tích:** Đây có thể là contract change hợp lệ. Cập nhật schema/contract test và đánh giá version compatibility; không gọi mọi snapshot failure là brittle.

### Bài L — Test private method chứa quy tắc quan trọng

Một thuật toán phân bổ thuế phức tạp nằm trong private method và có nhiều edge cases.

**Hướng phân tích:** Không nhất thiết expose private method. Có thể extract một domain policy/value object với contract công khai có ý nghĩa, test độc lập policy đó và test integration với caller.

## 14. Checklist review test

- Test mô tả hành vi hay tên helper nội bộ?
- Expected có độc lập với implementation không?
- Assertion có kiểm tra output, invariant hoặc side effect được cam kết?
- Mock có thay đúng boundary không, hay thay cả logic đang cần test?
- Số lần/thứ tự gọi có hậu quả quan sát được không?
- Snapshot có tập trung vào output công khai và diff dễ review?
- Test có phụ thuộc clock, random, timezone, shared state hoặc thứ tự chạy?
- Unit, integration, contract và end-to-end có trách nhiệm phân biệt?
- Input boundary, error path và failure window có được kiểm tra?
- Coverage/mutation score đang giúp tìm lỗ hổng hay trở thành mục tiêu?
- Refactor có làm đổi behavior không; nếu có, spec và expected đã được cập nhật rõ?
- Có consumer public/plugin ngoài cần compatibility test không?

Một nhận xét pull request có thể viết:

> **Dấu hiệu:** nhiều test spy private helper và assert thứ tự gọi các method nội bộ của PricingService.  
> **Rủi ro:** refactor tương đương làm test vỡ dù output pricing không đổi; nhóm có thể ngại cải thiện code.  
> **Đề xuất:** bảo vệ contract pricing bằng expected output và boundary cases; giữ interaction assertion ở PaymentPort vì charge là side effect; bỏ assertion helper private.  
> **Kiểm chứng:** test valid/invalid pricing, payment decline, đúng amount/idempotency key và integration repository.  
> **Tiêu chí:** thay cấu trúc helper không làm test thất bại; thay behavior hoặc side effect vi phạm contract phải làm test đỏ.

## Kết luận

Kiểm thử phụ thuộc chi tiết cài đặt khiến suite dễ vỡ khi refactor, dù hành vi cần bảo vệ không đổi. Dấu hiệu thường gặp là test private method, mock quá nhiều tầng, kiểm tra thứ tự helper, snapshot nội bộ và assertion vào field không thuộc contract.

Hãy bắt đầu từ **hành vi, invariant, lỗi và side effect được công bố**. Dùng unit test cho policy thuần, integration test cho phối hợp thật, contract test cho giao thức và end-to-end cho một số luồng quan trọng. Mock ở boundary cần cô lập; không khóa số lần gọi helper nếu đó chỉ là cách triển khai. Coverage và mutation testing là công cụ tìm lỗ hổng, không thay thế phán đoán về contract.

**Một bộ test tốt phải vỡ khi behavior bị phá, nhưng vẫn đứng vững khi cấu trúc bên trong được cải thiện mà contract không đổi.**

