# Xây dựng ví dụ chung để thống nhất cách hiểu trong nhóm

Trong một buổi review, hai developer cùng xem một đoạn code tính phí giao hàng. Người thứ nhất gọi đó là Long Method vì có nhiều nhánh; người thứ hai cho rằng các nhánh phản ánh đúng chính sách theo khu vực và loại dịch vụ. Một reviewer khác đề nghị dùng Strategy, nhưng chưa chỉ ra các biến thể có thay đổi độc lập hay cần cùng một contract. Cuộc thảo luận kéo dài vì mỗi người đang dùng một tiêu chuẩn ngầm khác nhau.

Một **ví dụ chung (shared example)** giúp nhóm thống nhất cách quan sát, đặt giả thuyết, kiểm chứng và ghi quyết định. Thay vì chỉ học định nghĩa code smell, nhóm cùng phân tích một tình huống cụ thể từ bối cảnh nghiệp vụ đến caller, test, metric và phương án refactoring. Ví dụ chung tạo ngôn ngữ review nhất quán mà không biến nó thành luật cứng áp dụng cho mọi module.

Bài học thuộc chương **Rà soát và duy trì** của module Code Smell. Ta sẽ học cách chọn ví dụ đại diện, viết bối cảnh và evidence, so sánh các cách diễn giải, xây walkthrough chẩn đoán, thống nhất tiêu chí refactoring và duy trì thư viện ví dụ qua thời gian. Mục tiêu là để reviewer có thể giải thích vì sao một đoạn code đáng thay đổi, cần thêm bằng chứng hay nên được giữ nguyên.

**Ví dụ chung không phải một snippet “xấu” để mọi người bắt chước sửa theo một mẫu.** Nó là một ca học tập có context, evidence, alternative explanations, tests và quyết định có rationale. Cùng một cấu trúc code có thể hợp lý trong một domain và gây rủi ro ở domain khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn một tình huống thực tế đại diện cho code smell cần thảo luận.
2. Viết context, behavior contract, observation và hypothesis rõ ràng.
3. Phân biệt bằng chứng với ý kiến và xác định unknowns.
4. Dùng cùng một checklist để so sánh các cách chẩn đoán.
5. Đánh giá nhiều phương án refactoring và trade-offs.
6. Tạo ví dụ trước/sau có test chứng minh behavior được giữ.
7. Tổ chức review calibration và cập nhật ví dụ khi hệ thống thay đổi.

## 1. Vì sao nhóm cần ví dụ chung?

Định nghĩa trong sách thường ngắn: Long Method là method quá dài hoặc làm nhiều việc; Large Class có quá nhiều trách nhiệm; Duplicate Code là logic trùng; Feature Envy là method dùng nhiều dữ liệu object khác; Shotgun Surgery là một thay đổi buộc sửa nhiều nơi.

Nhưng khi review code thật, các câu hỏi khó hơn:

- Method dài vì nhiều trách nhiệm hay vì một workflow có nhiều bước liên tiếp?
- Hai đoạn giống nhau có cùng semantics và owner không?
- Method truy cập nhiều field của object khác vì misplaced behavior hay vì đang điều phối một use case?
- Nhiều file cùng thay đổi vì coupling hay vì một feature vốn xuyên tầng?
- Tách class có làm rõ ownership hay chỉ thêm indirection?
- Metric cao có đi cùng defect, churn hoặc test difficulty không?

Ví dụ chung giúp nhóm tập trung vào cùng một bộ dữ kiện và thảo luận trên cùng một tiêu chuẩn.

### 1.1. Ví dụ phải giữ được ngữ cảnh

Một snippet 10 dòng không cho biết:

- ai gọi method;
- dữ liệu đến từ đâu;
- ai sở hữu quy tắc nghiệp vụ;
- lỗi và side effect có ý nghĩa gì;
- behavior được test ra sao;
- thay đổi nào thường xảy ra;
- consumer bên ngoài phụ thuộc contract nào.

Nếu thiếu context, nhóm dễ kết luận từ hình thức code.

### 1.2. Ví dụ chung không phải “golden design” cho mọi dự án

Một ví dụ đã được refactor thành Strategy không có nghĩa mọi conditional đều cần Strategy. Một ví dụ Extract Class không có nghĩa class lớn nào cũng phải tách. Ghi rõ điều kiện áp dụng và trường hợp kỹ thuật đó không phù hợp.

## 2. Chọn một tình huống có giá trị học tập

Một ví dụ tốt thường có:

- một vấn đề đủ cụ thể để đọc trong một buổi review;
- bối cảnh nghiệp vụ đủ để hiểu behavior;
- ít nhất một smell hypothesis có thể tranh luận;
- test hoặc dữ liệu để kiểm chứng;
- hơn một phương án hợp lý;
- trade-off rõ;
- phạm vi có thể minh họa trước/sau.

Không nhất thiết chọn module có metric cao nhất. Chọn ca giúp nhóm học cách suy luận.

### 2.1. Ưu tiên tình huống đã xảy ra

Ví dụ từ bug fix, pull request hoặc refactoring gần đây thường có bằng chứng tốt hơn snippet giả định. Tuy nhiên, phải loại bỏ thông tin nhạy cảm và tránh đưa secret, customer data hoặc nội dung nội bộ không cần thiết vào tài liệu đào tạo.

### 2.2. Một ví dụ nên dạy một quyết định chính

Một class có thể chứa Long Method, Duplicate Code, Primitive Obsession và dependency cycle. Đừng cố giải quyết tất cả trong một case. Chọn câu hỏi trung tâm, ví dụ:

> Các nhánh tính phí giao hàng có phải nhiều policy độc lập hay chỉ là một quy tắc có điều kiện?

Các smell liên quan có thể được ghi chú nhưng không làm loãng mục tiêu học tập.

## 3. Khung mô tả ví dụ chung

Dùng một cấu trúc nhất quán:

| Phần | Nội dung cần ghi |
| --- | --- |
| Context | Domain, người dùng, workflow và giới hạn |
| Behavior contract | Input, output, invariant, error và side effect |
| Code excerpt | Đoạn code tối thiểu có đủ ngữ cảnh |
| Observation | Điều có thể quan sát trực tiếp |
| Hypothesis | Smell hoặc rủi ro nghi ngờ |
| Evidence | Caller, tests, history, metrics, incidents |
| Alternatives | Cách giải thích khác có thể đúng |
| Decision | Giữ, theo dõi, refactor hoặc accept |
| Trade-offs | Lợi ích, chi phí và rủi ro |
| Verification | Tests và checks sau thay đổi |
| Follow-up | Owner, trigger và thời điểm review |

### 3.1. Tách observation khỏi hypothesis

Observation:

> Method calculateFee có 11 nhánh và được sửa trong 9 PR của ba tháng gần đây.

Hypothesis:

> Method có thể đang kết hợp các policy thay đổi độc lập theo khu vực, loại dịch vụ và chương trình ưu đãi.

Evidence cần tìm:

> Các PR có sửa vì những yêu cầu độc lập không? Các nhánh có chung dữ liệu và invariant không? Test có phải thay đổi cùng lúc không?

Không viết hypothesis như thể đã được xác nhận.

### 3.2. Mô tả contract trước khi tranh luận cấu trúc

Ghi behavior cần giữ, ví dụ:

- input gồm weight, destination zone và service level;
- weight phải dương;
- fee được tính theo bảng giá đã công bố;
- vùng remote có phụ phí;
- service express có surcharge;
- lỗi input không hợp lệ được trả về theo contract.

Nếu nhóm không thống nhất contract, tranh luận Extract Method hay Strategy sẽ thiếu nền tảng.

## 4. Ví dụ xuyên suốt: tính phí giao hàng

Giả định một ứng dụng thương mại điện tử có các quy tắc:

- trọng lượng phải lớn hơn 0;
- phí cơ bản tỷ lệ với trọng lượng;
- vùng xa có phụ phí;
- dịch vụ express có phụ phí;
- một số khách hàng đủ điều kiện miễn phí giao hàng;
- kết quả phải không âm.

Đoạn code hiện tại:

~~~typescript
type ShippingInput = {
  weightKg: number;
  zone: "LOCAL" | "REMOTE";
  express: boolean;
  freeShippingEligible: boolean;
};

function calculateShippingFee(input: ShippingInput): number {
  if (input.weightKg <= 0) {
    throw new Error("INVALID_WEIGHT");
  }

  let fee = input.weightKg * 5000;

  if (input.zone === "REMOTE") {
    fee += 20000;
  }

  if (input.express) {
    fee += 15000;
  }

  if (input.freeShippingEligible) {
    fee = 0;
  }

  return fee;
}
~~~

### 4.1. Observation

- Method có nhiều quyết định điều kiện.
- Các rule liên quan weight, zone, express và eligibility.
- Method có một output duy nhất là shipping fee.
- Chưa có dữ kiện về caller, lịch sử thay đổi hoặc test.

### 4.2. Hypothesis có thể tranh luận

- H1: đây là một policy tính phí có các điều kiện liên quan; method có thể vẫn cohesive.
- H2: các surcharge có owner và vòng đời thay đổi độc lập; có thể cần tách policy.
- H3: logic eligibility thuộc một domain service khác và behavior đang đặt sai chỗ.
- H4: code đủ nhỏ; vấn đề chính là thiếu test hoặc tên rule chưa rõ.

Không kết luận Long Method chỉ vì có nhiều if.

### 4.3. Bằng chứng cần bổ sung

- Caller nào dùng calculateShippingFee?
- Rule zone và express có thay đổi trong các PR riêng không?
- Eligibility có cùng owner với bảng phí không?
- Có test cho mọi combination quan trọng không?
- Có trường hợp miễn phí nhưng vẫn phải ghi nhận surcharge trước discount không?
- Fee có được serialize/persist với đơn vị và currency rõ không?

## 5. Cùng đọc code bằng một checklist

Trong buổi calibration, mọi reviewer trả lời cùng câu hỏi:

1. Method có một mục tiêu nghiệp vụ rõ không?
2. Các nhánh có cùng một lý do thay đổi không?
3. Các biến/field được dùng có cùng owner không?
4. Có caller phải biết quy tắc nội bộ để dùng method không?
5. Có behavior hoặc invariant chưa được test?
6. Có evidence về churn, defect hoặc co-change?
7. Có external contract hoặc persistence boundary?
8. Phương án refactor nào làm rõ ownership với ít coupling nhất?

Không cần mọi reviewer đưa ra cùng một kỹ thuật ngay lập tức. Họ cần đồng thuận về evidence và vấn đề trước.

### 5.1. Chấm mức độ bằng chứng định tính

Có thể ghi:

- Chưa rõ: thiếu caller/history/tests.
- Có cơ sở: nhiều nguồn gợi ý cùng một vấn đề nhưng còn alternative.
- Đã xác nhận: contract, code và history nhất quán; alternative chính đã được xem.
- Bị bác bỏ: evidence cho thấy giả thuyết không phù hợp.

Đây là cách giao tiếp, không phải điểm số khách quan.

## 6. So sánh các phương án refactoring

Với ví dụ shipping, có nhiều lựa chọn:

| Phương án | Khi phù hợp | Trade-off |
| --- | --- | --- |
| Giữ method, cải thiện tên và tests | Một policy cohesive, logic nhỏ | Method vẫn có các nhánh nhưng dễ hiểu hơn |
| Extract Method | Có nhóm bước/decision có tên rõ | Có thể tăng indirection nếu extract máy móc |
| Extract policy object | Rule có owner/lifecycle riêng | Tăng abstraction và wiring |
| Strategy | Có nhiều thuật toán thay thế cùng contract | Có thể quá nặng nếu chỉ vài điều kiện ổn định |
| Move Method | Behavior chủ yếu dùng dữ liệu object khác | Cần xem ownership và dependency |
| Decision table | Nhiều tổ hợp rule cần review | Cần kiểm soát precedence và tính đầy đủ |

### 6.1. Phương án A: giữ một policy cohesive

Nếu mọi rule là một bảng giá do cùng team/domain owner quản lý, có thể giữ method và làm rõ tên:

~~~typescript
function calculateShippingFee(input: ShippingInput): number {
  validateShippingInput(input);

  const baseFee = calculateBaseFee(input.weightKg);
  const zoneSurcharge = calculateZoneSurcharge(input.zone);
  const expressSurcharge = calculateExpressSurcharge(input.express);

  if (input.freeShippingEligible) {
    return 0;
  }

  return baseFee + zoneSurcharge + expressSurcharge;
}
~~~

Đây là Extract Method theo khái niệm. Không tạo class riêng cho mỗi surcharge nếu chúng không có lifecycle hoặc owner độc lập.

### 6.2. Phương án B: tách policy khi có owner riêng

Nếu eligibility do loyalty team quản lý, còn zone/express là shipping policy, có thể tách interface:

~~~typescript
interface ShippingEligibility {
  isFreeShipping(input: ShippingInput): boolean;
}

interface ShippingPricingPolicy {
  calculate(input: ShippingInput): number;
}
~~~

Use case phối hợp hai contract. Điều này hữu ích khi các policy thực sự thay đổi độc lập và có test/owner riêng.

### 6.3. Phương án C: Strategy khi có nhiều thuật toán thay thế

Nếu mỗi service level dùng một thuật toán giá khác nhau, Strategy có thể diễn đạt biến thể:

~~~typescript
interface ShippingRateStrategy {
  calculate(input: ShippingInput): number;
}

class StandardRate implements ShippingRateStrategy {
  calculate(input: ShippingInput): number {
    return input.weightKg * 5000;
  }
}

class ExpressRate implements ShippingRateStrategy {
  calculate(input: ShippingInput): number {
    return input.weightKg * 5000 + 15000;
  }
}
~~~

Chỉ dùng khi biến thể là các policy thay thế có contract rõ. Nếu express chỉ là một phụ phí đơn giản, Strategy có thể tạo abstraction dư thừa.

## 7. Kiểm chứng bằng tests

Trước khi chọn phương án, viết tests từ behavior contract:

~~~typescript
describe("calculateShippingFee", () => {
  it("rejects non-positive weight", () => {
    expect(() => calculateShippingFee({
      weightKg: 0,
      zone: "LOCAL",
      express: false,
      freeShippingEligible: false
    })).toThrow("INVALID_WEIGHT");
  });

  it("adds remote and express surcharges", () => {
    expect(calculateShippingFee({
      weightKg: 2,
      zone: "REMOTE",
      express: true,
      freeShippingEligible: false
    })).toBe(45000);
  });

  it("applies free shipping eligibility", () => {
    expect(calculateShippingFee({
      weightKg: 2,
      zone: "REMOTE",
      express: true,
      freeShippingEligible: true
    })).toBe(0);
  });
});
~~~

Expected values phải được đối chiếu với chính sách được chấp thuận. Ví dụ này giả định miễn phí áp dụng sau surcharge; nếu hợp đồng khác, test phải đổi theo hợp đồng.

### 7.1. Test các boundary quan trọng

- weight bằng 0 và âm;
- zone không hợp lệ khi dữ liệu đến từ runtime;
- express true/false;
- eligibility true/false;
- rounding và currency nếu có;
- giá trị cực lớn;
- behavior khi policy dependency lỗi.

Không nhất thiết tạo mọi tổ hợp nếu có thể dùng equivalence classes và boundary analysis hợp lý.

### 7.2. Test không khóa private helper

Kiểm tra fee cuối cùng, invariant và interaction boundary được cam kết. Không spy mọi helper nội bộ chỉ để chứng minh một thứ tự implementation.

## 8. Tạo ví dụ trước/sau có thể review

Một case study tốt có:

- code trước;
- evidence đã thu thập;
- hypothesis được xác nhận hoặc bác bỏ;
- phương án được chọn và phương án bị loại;
- code sau;
- tests chạy;
- metric/dependency trước và sau;
- giới hạn còn lại.

Không chỉ đưa snippet sau refactor rồi tuyên bố “clean hơn”. Reviewer cần biết vì sao lựa chọn đó đúng trong context.

### 8.1. Ghi rõ phần không thay đổi

Ví dụ:

- public function signature được giữ;
- JSON response không đổi;
- rounding và precedence của surcharge giữ nguyên;
- lỗi invalid weight vẫn dùng cùng contract.

Điều này giúp phân biệt refactoring với behavior change.

### 8.2. Ghi trade-off

Nếu tách policy tạo thêm interface và dependency injection, nói rõ lợi ích là ownership độc lập và test boundary; chi phí là thêm abstraction và wiring. Không che chi phí chỉ để làm phương án được chọn trông hoàn hảo.

## 9. Tổ chức buổi review calibration

Một buổi 45–60 phút có thể theo trình tự:

1. Người trình bày giới thiệu context và contract.
2. Mọi người đọc observation trước khi nêu solution.
3. Nhóm liệt kê hai hoặc ba hypothesis.
4. Tìm evidence và alternative explanations.
5. Chọn một phương án hoặc ghi unknown cần xác minh.
6. So sánh trade-off và test plan.
7. Ghi quyết định, owner và trigger review.

### 9.1. Không biến calibration thành cuộc thi thuật ngữ

Mục tiêu không phải ai gọi đúng tên smell nhanh nhất. Một reviewer có thể không đồng ý rằng đó là Large Class nhưng vẫn nhận ra ownership và change coupling đang gây vấn đề.

Thảo luận nên tập trung vào behavior, evidence và tác động.

### 9.2. Người điều phối hỏi câu hỏi trung lập

- Điều gì trong code khiến bạn nghĩ vậy?
- Bằng chứng nào ủng hộ giả thuyết?
- Có cách giải thích khác không?
- Nếu không refactor, rủi ro cụ thể là gì?
- Test nào có thể phân biệt hai cách hiểu?
- Phương án nhỏ nhất để kiểm chứng là gì?

Tránh dẫn dắt nhóm tới một kỹ thuật đã được chọn trước.

## 10. Mẫu shared example để nhóm tái sử dụng

Có thể lưu mỗi case theo mẫu:

~~~markdown
# Tên tình huống

## Context
Domain, workflow, owner và giới hạn.

## Behavior contract
Input, output, invariant, errors và side effects.

## Observation
Metric, code structure, caller và history quan sát được.

## Hypotheses
H1, H2 và alternative explanations.

## Evidence
Tests, commits, defects, dependencies và dữ liệu xác minh.

## Decision
Keep, monitor, refactor hoặc accept; nêu rationale.

## Options and trade-offs
Các kỹ thuật đã cân nhắc và lý do chọn/bỏ.

## Verification
Tests, checks và behavior cần giữ.

## Outcome
Diff, metric/dependency sau thay đổi, giới hạn còn lại.

## Follow-up
Owner, trigger và ngày xem lại.
~~~

Mẫu này giúp các ví dụ có cấu trúc thống nhất, nhưng không bắt buộc mọi case phải có đủ mọi loại metric. Ghi “không có dữ liệu” thay vì tự điền con số.

## 11. Duy trì thư viện ví dụ

Một thư viện hữu ích nên có:

- ví dụ smell được xác nhận;
- ví dụ giả thuyết bị bác bỏ;
- ví dụ giữ nguyên có rationale;
- ví dụ refactoring thành công;
- ví dụ refactoring gây regression và bài học;
- ví dụ có nhiều trade-off hợp lý.

### 11.1. Cập nhật khi code hoặc contract đổi

Ví dụ có thể lỗi thời khi API, domain policy hoặc architecture thay đổi. Ghi ngày review, phiên bản hệ thống hoặc commit tham chiếu. Nếu snippet đã cũ, đánh dấu historical case thay vì trình bày như hướng dẫn hiện tại.

### 11.2. Không sao chép dữ liệu nhạy cảm

Dùng fixture giả lập hoặc đã ẩn danh. Không đưa token, secret, customer identifier thật, payload cá nhân hoặc dữ liệu production nguyên bản vào tài liệu nhóm.

### 11.3. Đo giá trị của thư viện

Không chỉ đếm số ví dụ. Hỏi liệu reviewer mới có giải thích được evidence, phân biệt assumption và chọn test phù hợp hơn không. Có thể dùng retrospective sau review để xem tranh luận có tập trung hơn và quyết định có rõ hơn không.

## 12. Những sai lầm khi xây shared examples

- Chọn snippet thiếu domain context.
- Chỉ đưa một phương án refactor như thể đó là đáp án duy nhất.
- Gọi metric là bằng chứng kết luận.
- Bỏ qua alternative explanation.
- Không nêu behavior contract hoặc expected values.
- Dùng ví dụ thành checklist máy móc cho mọi module.
- Chỉ lưu ca refactor thành công, bỏ qua giả thuyết sai.
- Không ghi trade-off và chi phí abstraction.
- Đưa code hoặc dữ liệu nhạy cảm vào tài liệu.
- Không cập nhật ví dụ sau khi contract thay đổi.

## 13. Checklist review một ví dụ chung

- Context có đủ để hiểu domain và workflow?
- Behavior contract có input, output, invariant, error và side effect?
- Observation có tách khỏi hypothesis?
- Có bằng chứng cụ thể và giới hạn của từng nguồn?
- Có alternative explanation?
- Smell được xác nhận hay chỉ là giả thuyết?
- Có hơn một phương án hợp lý được cân nhắc?
- Trade-off và lý do loại phương án khác có rõ?
- Tests bảo vệ behavior nào?
- Code trước/sau có minh họa đúng phạm vi?
- Có ghi API/data/config compatibility nếu liên quan?
- Owner, trigger và ngày review có rõ?
- Ví dụ có an toàn để chia sẻ và không chứa dữ liệu nhạy cảm?

## 14. Bài tập tình huống

### Bài A — Hai reviewer bất đồng về Long Method

Một method 75 dòng xử lý phí giao hàng với nhiều nhánh. Reviewer A yêu cầu Extract Method; reviewer B cho rằng đây là một policy thống nhất.

**Hướng phân tích:** Viết contract, nhóm các nhánh theo lý do thay đổi, xem test và history. Có thể tách helper có ý nghĩa mà không cần tạo class mới; cũng có thể giữ method nếu cohesive.

### Bài B — Duplicate code hay hai policy riêng?

Hai module có cùng đoạn validation nhưng error message và rule thay đổi khác nhau.

**Hướng phân tích:** So sánh invariant, owner và lifecycle. Nếu chỉ giống cú pháp, shared abstraction có thể tạo coupling. Lưu cả alternative explanation vào case.

### Bài C — Feature Envy trong mapper

Một method của Order đọc nhiều field Customer để dựng greeting.

**Hướng phân tích:** Xác định behavior thuộc Order, Customer hay presentation. Nếu chỉ mapping/formatting, có thể là presentation concern; nếu dùng nhiều invariant của Customer, xem xét Move Method hoặc domain method.

### Bài D — Churn cao nhưng không có defect

Một module được sửa trong mọi sprint vì đang triển khai tính năng mới.

**Hướng phân tích:** Churn là observation. Đọc diff và ownership để phân biệt feature growth với design coupling. Có thể theo dõi thay vì refactor.

### Bài E — Refactoring làm metric đẹp hơn

Team chia method thành 12 helper nhưng caller và dependency không đổi.

**Hướng phân tích:** Đánh giá readability, cohesion và testability. Không dùng method length giảm làm kết luận; ví dụ chung nên ghi cả phương án không được chọn.

### Bài F — Case study thiếu expected behavior

Tài liệu đưa code trước/sau nhưng không có tests hoặc contract.

**Hướng phân tích:** Không thể chứng minh behavior được giữ. Bổ sung expected values, errors và side effects trước khi dùng case làm chuẩn review.

### Bài G — Refactor phá API serialization

Domain property được rename, JSON key cũng đổi theo.

**Hướng phân tích:** Xác định external contract và consumer. Thêm DTO/mapper hoặc version migration; đưa compatibility test vào shared example.

### Bài H — Giả thuyết bị bác bỏ

Nhóm nghi Large Class nhưng các method đều điều phối một workflow và dùng cùng dependency.

**Hướng phân tích:** Ghi case hypothesis rejected. Không ép Extract Class; cải thiện tên, test hoặc tài liệu nếu đó là nhu cầu thực.

### Bài I — Ví dụ lỗi thời

Một case dùng API v1 đã bị ngừng hỗ trợ.

**Hướng phân tích:** Đánh dấu historical, cập nhật contract/version hoặc thay bằng ví dụ mới. Không để snippet cũ được dùng như hướng dẫn hiện hành.

### Bài J — Review chỉ tranh luận tên smell

Nhóm mất thời gian tranh luận đó là Divergent Change hay Shotgun Surgery mà không thống nhất rủi ro.

**Hướng phân tích:** Quay lại change scenario: một yêu cầu cụ thể cần sửa những file nào, vì sao và behavior nào có thể vỡ. Tên smell là công cụ mô tả, không phải mục tiêu cuối.

## Kết luận

Ví dụ chung giúp nhóm xây một cách hiểu nhất quán về code smell bằng cách đặt mọi người trước cùng context, contract, observation và evidence. Một case tốt cho phép reviewer phân biệt giả thuyết với kết luận, cân nhắc alternative explanations và chọn refactoring theo nguyên nhân thay vì theo tên pattern.

Hãy lưu cả ví dụ được xác nhận, giả thuyết bị bác bỏ và quyết định giữ nguyên có rationale. Mỗi case nên có code trước/sau, tests, trade-offs, compatibility considerations và follow-up owner. Cập nhật thư viện khi domain hoặc contract thay đổi, đồng thời loại bỏ dữ liệu nhạy cảm.

**Sự thống nhất có giá trị không phải là mọi reviewer luôn chọn cùng một kỹ thuật. Đó là mọi người dùng cùng tiêu chuẩn bằng chứng, hiểu cùng behavior cần giữ và có thể giải thích quyết định của mình một cách rõ ràng.**
