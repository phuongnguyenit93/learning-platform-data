# Phân biệt hành vi cần giữ với lỗi cần sửa theo quyết định riêng

Một hệ thống lập hóa đơn đã chạy nhiều năm. Khi refactor hàm tính thuế, nhóm phát hiện hệ thống hiện tại làm tròn thuế **theo từng dòng hàng**, rồi cộng các dòng lại. Một implementation mới tính thuế trên tổng hóa đơn trước khi làm tròn. Với phần lớn hóa đơn hai cách cho cùng kết quả, nhưng với một số giá trị nhỏ chúng khác nhau. Nhóm có nên giữ kết quả cũ vì “refactor phải bảo toàn behavior”, hay sửa kết quả vì implementation mới có vẻ đơn giản hơn?

Chưa thể trả lời chỉ bằng cách nhìn code. Kết quả cũ là **hành vi đang quan sát được**; nó có thể là contract đã cam kết, một lựa chọn nghiệp vụ có chủ đích, một lỗi lâu năm hoặc một quy tắc chưa ai xác định. **Characterization test** giúp ghi lại điều hệ thống đang làm. Nó không tự chứng minh điều đó là đúng.

Đây là điểm cần phân biệt trong refactoring: **hành vi cần giữ** phải dựa trên contract và quyết định có thẩm quyền; **lỗi cần sửa** phải được xác nhận như một thay đổi hành vi riêng. Nếu trộn hai việc, nhóm khó biết regression đến từ refactor cấu trúc hay từ việc sửa nghiệp vụ, và có thể vô tình biến bug thành contract mới.

Bài thuộc chương **Kiểm thử và chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Bài này tập trung vào **phân biệt hành vi cần giữ với lỗi cần sửa theo quyết định riêng**, đặc biệt khi code cũ đã được sử dụng lâu và test hiện tại chưa phản ánh đầy đủ contract.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **observed behavior** (hành vi quan sát được), **expected behavior** (hành vi được yêu cầu) và **approved contract** (hành vi đã được xác nhận).
2. Giải thích characterization test ghi nhận hành vi hiện tại nhưng không mặc định hợp thức hóa nó.
3. Thu thập bằng chứng từ yêu cầu nghiệp vụ, API contract, dữ liệu, lịch sử thay đổi, người dùng và incident.
4. Phân loại một hành vi thành **cần giữ, lỗi đã xác nhận, chưa rõ hoặc đã lỗi thời**.
5. Tách refactoring bảo toàn behavior khỏi bugfix làm thay đổi behavior.
6. Viết test cho cả đường đi cũ và kết quả mới được phê duyệt, bao gồm edge cases và side effects.
7. Ghi decision record, migration plan và bằng chứng để reviewer biết vì sao một thay đổi được giữ hoặc sửa.

## 1. Ba khái niệm không được đánh đồng

### 1.1. Hành vi quan sát được

**Observed behavior** là điều chương trình thực sự làm trong một tình huống cụ thể. Có thể quan sát qua:

- Giá trị trả về và dữ liệu được lưu.
- HTTP status, response body và event được phát.
- Thứ tự kết quả, default, error message hoặc exception.
- Side effect như gửi email, trừ tiền, tạo bản ghi hoặc ghi audit.
- Thời điểm thực thi, retry, timeout và concurrency.

Quan sát được behavior không đồng nghĩa behavior đã được chủ đích thiết kế.

### 1.2. Hành vi mong đợi

**Expected behavior** là kết quả mà một nguồn có thẩm quyền yêu cầu trong một bối cảnh xác định. Nguồn có thể là:

- Product requirement hoặc domain policy đã được duyệt.
- API/event contract được công bố.
- Quy định nghiệp vụ, tài chính hoặc vận hành đã được xác nhận.
- Quyết định của product/domain owner.
- Cam kết tương thích với consumer hoặc dữ liệu lịch sử.

Một ý kiến trong code review hoặc cách implementation “có vẻ hợp lý” chưa đủ để trở thành expected behavior.

### 1.3. Contract được phê duyệt

**Approved contract** là tập hành vi mà hệ thống có trách nhiệm duy trì cho consumer và người dùng trong phạm vi đã xác định. Contract có thể bao gồm:

- Input hợp lệ và validation.
- Output, ordering, precision và rounding.
- Side effects và trạng thái sau thao tác.
- Error semantics, retry và idempotency.
- Thời điểm hiệu lực, version và compatibility.

Contract có thể bao gồm một hành vi cũ đã tồn tại lâu, nhưng cũng có thể được sửa đổi bằng một quyết định rõ ràng. Nó không phải bản chụp bất biến của mọi thứ code đang làm.

### 1.4. Bảng phân biệt

| Khái niệm | Câu hỏi | Bằng chứng điển hình |
| --- | --- | --- |
| Observed behavior | Hiện tại code làm gì? | Characterization test, trace, dữ liệu thật |
| Expected behavior | Trong tình huống này cần làm gì? | Requirement, policy, owner decision |
| Approved contract | Hệ thống đã cam kết điều gì với consumer? | API spec, compatibility promise, contract test |
| Defect | Hành vi nào không đáp ứng expected/approved contract? | Reproduction, impact, quyết định sửa |
| Refactoring | Có thể đổi cấu trúc mà giữ contract không? | Test bảo toàn behavior và review |

## 2. Characterization test ghi nhận điều gì?

**Characterization test** (còn gọi là behavior-capture test trong một số quy trình) là test được viết để mô tả **hành vi hiện tại của một hệ thống hoặc module khó hiểu**. Nó đặc biệt hữu ích khi:

- Legacy code thiếu tài liệu.
- Một hàm lớn có nhiều nhánh và side effect.
- Không biết caller đang dựa vào chi tiết nào.
- Chuẩn bị thay implementation nhưng cần giữ compatibility.
- Cần tạo baseline trước khi tách class hoặc chuyển logic.

Ví dụ:

~~~typescript
it("captures current tax rounding for two small lines", () => {
  const invoice = {
    lines: [
      { amountVnd: 5 },
      { amountVnd: 5 }
    ],
    rateBps: 1000
  };

  expect(calculateLegacyTax(invoice)).toBe(2);
});
~~~

Test trên nói rằng implementation hiện tại trả **2 VND** trong ví dụ cụ thể. Nó chưa nói:

- Đây có phải quy tắc tài chính đã được phê duyệt không?
- Kết quả này có được công bố trên invoice/API không?
- Đây là lựa chọn làm tròn có chủ đích hay lỗi copy code?
- Có consumer nào phụ thuộc vào kết quả này không?

Vì vậy, characterization test là **bằng chứng về hiện trạng**, không phải giấy phép để giữ mọi hành vi cũ.

### 2.1. Hai loại test có mục đích khác nhau

| Test | Mục tiêu | Điều nó chứng minh |
| --- | --- | --- |
| Characterization test | Ghi nhận hệ thống đang làm gì | Baseline của implementation tại thời điểm test |
| Contract/acceptance test | Xác nhận hệ thống phải làm gì | Behavior được phê duyệt trong phạm vi test |
| Regression test | Ngăn lỗi đã biết quay lại | Một behavior cụ thể sau khi đã có expected result |
| Differential test | So sánh hai implementation | Hai phiên bản có khác nhau ở input nào |
| Property-based test | Kiểm tra bất biến trên nhiều input | Các tính chất được nêu trong property |
| Golden-master test | So sánh output lớn/khó mô tả | Output không đổi so với baseline đã chọn |

Một test có thể bắt đầu là characterization test, sau đó được chuyển thành regression/contract test **sau khi owner xác nhận behavior cần giữ**. Hãy ghi rõ mục đích để người đọc không hiểu nhầm.

## 3. Tình huống xuyên suốt: làm tròn thuế theo dòng hay theo hóa đơn?

Giả sử hệ thống minh họa dùng:

- Tiền tệ: VND nguyên.
- Thuế suất: 10% (1.000 basis points).
- Quy tắc làm tròn trong implementation cũ: half-up đến VND nguyên.
- Subtotal: tổng giá trị các dòng, chưa tính thuế.

Đây là **đặc tả giả định cho bài học**, không phải khẳng định quy định thuế hoặc kế toán áp dụng ngoài thực tế. Dự án thật phải xác nhận quy tắc từ finance/domain owner và yêu cầu pháp lý phù hợp.

### 3.1. Implementation cũ: làm tròn từng dòng

~~~typescript
type InvoiceLine = Readonly<{
  lineId: string;
  netAmountVnd: number;
}>;

function roundHalfUpNonNegative(numerator: bigint, denominator: bigint): bigint {
  return (numerator + denominator / 2n) / denominator;
}

function calculateTaxPerLine(
  lines: readonly InvoiceLine[],
  rateBps: number
): number {
  const tax = lines.reduce((sum, line) => {
    const lineTax = roundHalfUpNonNegative(
      BigInt(line.netAmountVnd) * BigInt(rateBps),
      10_000n
    );
    return sum + lineTax;
  }, 0n);
  if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(tax);
}
~~~

Với hai dòng có giá trị 5 VND:

- Thuế từng dòng: `5 × 10% = 0,5`, làm tròn half-up thành 1 VND.
- Tổng thuế: `1 + 1 = 2` VND.

### 3.2. Implementation thay thế: làm tròn trên tổng hóa đơn

~~~typescript
function calculateTaxPerInvoice(
  lines: readonly InvoiceLine[],
  rateBps: number
): number {
  const subtotal = lines.reduce(
    (sum, line) => sum + BigInt(line.netAmountVnd),
    0n
  );
  const tax = roundHalfUpNonNegative(
    subtotal * BigInt(rateBps),
    10_000n
  );
  if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(tax);
}
~~~

Với cùng hai dòng:

- Subtotal: `5 + 5 = 10` VND.
- Thuế tổng: `10 × 10% = 1` VND.

### 3.3. Hai implementation khác nhau không tự nói implementation nào đúng

| Cách tính | Thuế dòng 1 | Thuế dòng 2 | Tổng thuế |
| --- | ---: | ---: | ---: |
| Làm tròn từng dòng | 1 | 1 | 2 VND |
| Làm tròn tổng hóa đơn | — | — | 1 VND |

Khác biệt 1 VND ở ví dụ nhỏ có thể tăng trên hóa đơn nhiều dòng. Nhưng quyết định đúng phụ thuộc **contract tài chính**, cách lưu line tax, invoice totals, quy tắc đối soát và yêu cầu pháp lý. Không chọn cách tính mới chỉ vì nó dùng ít dòng code hơn.

## 4. Phân loại hành vi trước khi quyết định

Khi phát hiện một behavior đáng ngờ, phân vào một trong bốn nhóm:

| Nhóm | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **Cần giữ** | Behavior hiện tại là contract hoặc quyết định nghiệp vụ đã xác nhận | Ghi test bảo vệ và giữ trong refactor |
| **Lỗi đã xác nhận** | Behavior hiện tại trái với expected/approved contract | Tách bugfix, test kết quả đúng và sửa có chủ đích |
| **Chưa rõ** | Có quan sát nhưng thiếu owner/spec/evidence để quyết định | Giữ nguyên trong refactor, ghi blocker/question và không tự kết luận |
| **Đã lỗi thời** | Behavior từng cần nhưng không còn contract/consumer hợp lệ | Deprecate/migrate rồi xóa theo kế hoạch |

Không nên có nhóm “trông kỳ lạ nên sửa”. Một behavior lạ là **đầu mối điều tra**, chưa phải quyết định.

### 4.1. Cần giữ không có nghĩa là không bao giờ thay đổi

Một behavior được giữ hôm nay có thể được thay đổi vào ngày mai nếu:

- Owner phê duyệt contract mới.
- Consumer được thông báo và có thời gian migration.
- Dữ liệu lịch sử được xử lý đúng.
- Test cũ được thay bằng test của contract mới.
- Release/versioning và rollback có kế hoạch.

Điều quan trọng là **quyết định thay đổi behavior phải tách biệt và có căn cứ**, không lẫn vào một refactor vốn chỉ nhằm thay cấu trúc.

### 4.2. Lỗi đã xác nhận không nên bị đóng băng bởi characterization test

Nếu đã xác nhận làm tròn theo dòng là bug, không nên thêm một test permanent yêu cầu kết quả cũ `2` VND rồi gọi đó là regression protection. Có thể lưu test characterization trong nhánh điều tra hoặc ghi baseline trong decision record, nhưng test chuẩn sau bugfix phải xác nhận kết quả được duyệt `1` VND.

## 5. Thu thập bằng chứng: đừng quyết định chỉ từ code

Một behavior có thể được nhiều nơi sử dụng mà không có tài liệu. Trước khi phân loại, kiểm tra các nguồn:

1. **Requirement/domain policy**: mô tả nghiệp vụ, quy tắc tài chính, trạng thái và điều kiện biên.
2. **Public contract**: API, event schema, SDK, file export và cam kết tương thích.
3. **Consumer behavior**: caller có dựa vào output, error hoặc side effect không?
4. **Production evidence**: log, trace, dữ liệu đã lưu, incident, support tickets và tần suất sử dụng.
5. **Change history**: behavior xuất hiện từ khi nào, thay đổi có chủ đích không, có issue/ADR liên quan không?
6. **Domain owner**: người có quyền quyết định semantics và chấp nhận tác động.
7. **Tests hiện có**: test đang xác nhận contract hay chỉ chụp lại implementation?

### 5.1. Mức độ bằng chứng

| Bằng chứng | Độ mạnh tương đối | Giới hạn |
| --- | --- | --- |
| Requirement được owner phê duyệt | Mạnh cho expected behavior | Có thể cũ hoặc không bao phủ case mới |
| API/event contract đã công bố | Mạnh cho consumer compatibility | Không nhất thiết mô tả rule nội bộ |
| Dữ liệu production và trace | Mạnh cho observed behavior | Không nói behavior có đúng không |
| Incident có root-cause và quyết định | Mạnh cho defect đã xác nhận | Cần xem phạm vi và phiên bản |
| PR/commit history | Hữu ích để tìm ý định ban đầu | Code có thể được thêm vì workaround |
| Unit test cũ | Hữu ích cho baseline | Test có thể chỉ lặp implementation |
| Comment trong source | Gợi ý | Có thể lỗi thời hoặc sai |
| Ý kiến cá nhân | Gợi ý điều tra | Chưa phải contract |

Không có một nguồn đơn lẻ luôn đủ. Ví dụ API contract có thể nói invoice total là VND integer, nhưng không quy định làm tròn theo dòng hay tổng. Khi đó cần thêm domain/finance decision.

### 5.2. Phân biệt “đã dùng lâu” với “đã cam kết”

Một hành vi có thể tồn tại nhiều năm vì:

- Consumer đã dựa vào nó và nó trở thành contract ngầm.
- Không ai từng nhận ra behavior sai.
- Dữ liệu cũ buộc hệ thống phải giữ cách đọc cũ.
- Một bug chưa bị kích hoạt bởi input đặc biệt.
- Một workaround được tạo tạm nhưng chưa được xóa.

Tuổi đời của code là **tín hiệu về rủi ro thay đổi**, không phải bằng chứng đúng/sai.

## 6. Quy trình quyết định hành vi cần giữ hay cần sửa

### Bước 1 — Mô tả tình huống tái hiện được

Ghi input, precondition, version, environment, output và side effect. Tránh mô tả mơ hồ như “lúc đôi khi tổng tiền sai”.

### Bước 2 — Chụp observed behavior

Viết characterization test hoặc tạo một reproduction nhỏ. Đặt tên test thể hiện đây là **baseline quan sát**, chưa khẳng định expected contract.

### Bước 3 — Tìm expected behavior

Đọc requirement/contract và hỏi owner khi còn thiếu. Không tự suy từ cách code hiện tại hoặc implementation mới.

### Bước 4 — So sánh và phân loại

- Trùng contract: cần giữ.
- Khác contract, owner xác nhận: defect.
- Chưa đủ bằng chứng: chưa rõ.
- Không còn consumer/contract: có thể đã lỗi thời.

### Bước 5 — Ghi quyết định và phạm vi

Nêu rõ behavior nào giữ, behavior nào sửa, version nào chịu tác động, dữ liệu nào cần migration và ai phê duyệt.

### Bước 6 — Tách refactor và bugfix

Refactor giữ behavior đã duyệt. Bugfix thay behavior theo quyết định riêng, có test mới và release note phù hợp.

### Bước 7 — Xác minh consumer và dữ liệu

Chạy unit, contract, integration, migration và compatibility tests theo phạm vi. Kiểm tra side effects, audit, idempotency và dữ liệu lịch sử.

~~~mermaid
flowchart TD
  A["Phát hiện behavior lạ"] --> B["Tái hiện và ghi observed behavior"]
  B --> C["Tìm expected/approved contract"]
  C --> D{"Đã có quyết định đủ bằng chứng?"}
  D -->|Chưa| E["Giữ nguyên trong refactor, ghi câu hỏi"]
  D -->|Có| F{"Behavior hiện tại có khớp contract?"}
  F -->|Có| G["Đánh dấu cần giữ, thêm test bảo vệ"]
  F -->|Không| H["Xác nhận defect, tạo bugfix riêng"]
  G --> I["Refactor bảo toàn behavior"]
  H --> J["Sửa behavior theo contract mới"]
  E --> I
  I --> K["Chạy test và kiểm tra consumer"]
  J --> K
~~~

## 7. Refactor bảo toàn behavior: giữ kết quả, đổi cấu trúc

Giả sử finance owner đã xác nhận **làm tròn thuế theo từng dòng** là contract hiện hành và cần giữ trong lần refactor này. Nhóm có thể tách phép tính khỏi service mà không đổi thuật toán.

### 7.1. Tách policy thuế thuần

~~~typescript
type TaxRateBps = number;

interface LineTaxCalculator {
  calculateLineTax(
    line: InvoiceLine,
    rateBps: TaxRateBps
  ): number;
}

class PerLineHalfUpTaxCalculator implements LineTaxCalculator {
  calculateLineTax(
    line: InvoiceLine,
    rateBps: TaxRateBps
  ): number {
    const tax = roundHalfUpNonNegative(
      BigInt(line.netAmountVnd) * BigInt(rateBps),
      10_000n
    );
    if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
      throw new Error("Tax exceeds safe integer range");
    }
    return Number(tax);
  }
}

function calculateInvoiceTax(
  lines: readonly InvoiceLine[],
  rateBps: TaxRateBps,
  calculator: LineTaxCalculator
): number {
  return lines.reduce(
    (sum, line) => sum + calculator.calculateLineTax(line, rateBps),
    0
  );
}
~~~

Refactor đã tách **trách nhiệm tính thuế từng dòng** ra khỏi invoice workflow. Nó giữ cùng công thức, rounding và aggregation. Tuy nhiên, code production còn phải validate rate, amount, safe integer của tổng và currency theo contract. Snippet tập trung vào cấu trúc, không thay thế validation đầy đủ.

### 7.2. Test characterization trước refactor

~~~typescript
describe("legacy invoice tax behavior", () => {
  it("rounds tax per line before summing", () => {
    const lines = [
      { lineId: "a", netAmountVnd: 5 },
      { lineId: "b", netAmountVnd: 5 }
    ];
    expect(calculateTaxPerLine(lines, 1000)).toBe(2);
  });
});
~~~

Sau khi owner xác nhận behavior này cần giữ, có thể đổi tên thành test contract cụ thể hơn:

~~~typescript
it("keeps the approved per-line half-up tax rule", () => {
  const lines = [
    { lineId: "a", netAmountVnd: 5 },
    { lineId: "b", netAmountVnd: 5 }
  ];
  const calculator = new PerLineHalfUpTaxCalculator();
  expect(
    calculateInvoiceTax(lines, 1000, calculator)
  ).toBe(2);
});
~~~

Tên test và decision record làm rõ **vì sao kết quả 2 VND được bảo vệ**. Nếu chưa có xác nhận, giữ test đầu như characterization và ghi câu hỏi; đừng đổi tên để biến nó thành contract.

### 7.3. So sánh trước/sau

Với một tập input đại diện:

~~~typescript
for (const sample of invoiceSamples) {
  expect(newCalculator(sample)).toEqual(oldCalculator(sample));
}
~~~

Đây là **differential test** hữu ích khi refactor một implementation phức tạp. Nó chứng minh hai phiên bản tương đương trên các sample đã chọn, không chứng minh sample bao phủ mọi input hoặc logic cũ đúng nghiệp vụ. Kết hợp với contract tests và property tests.

## 8. Bugfix có chủ đích: thay behavior theo quyết định riêng

Giả sử sau điều tra, finance owner xác nhận contract đúng phải là **làm tròn trên tổng hóa đơn**, và kết quả cũ theo từng dòng là defect. Khi đó:

1. Ghi defect và phạm vi bị ảnh hưởng.
2. Ghi expected result đã được phê duyệt.
3. Viết test mới yêu cầu `1` VND cho hai dòng 5 VND.
4. Sửa policy tính thuế.
5. Xác định invoice lịch sử có cần giữ nguyên hay điều chỉnh qua quy trình riêng.
6. Cập nhật release note, reconciliation và monitoring.

### 8.1. Test bugfix theo expected behavior

~~~typescript
it("rounds tax once on the approved invoice subtotal", () => {
  const lines = [
    { lineId: "a", netAmountVnd: 5 },
    { lineId: "b", netAmountVnd: 5 }
  ];
  expect(calculateTaxPerInvoice(lines, 1000)).toBe(1);
});
~~~

Test này không nên chạy song song với một contract test vẫn yêu cầu `2` VND cho cùng input và cùng version. Nếu cần hỗ trợ hai contract trong giai đoạn migration, phải phân biệt **version/policy có chủ đích**, không để hai expected results mâu thuẫn mà không có context.

### 8.2. Không tự sửa dữ liệu lịch sử

Nếu invoice đã phát hành lưu tax amount, thay code tính thuế không nên tự làm các invoice đó đổi khi đọc lại. Cần quyết định riêng:

- Hóa đơn cũ có được giữ nguyên không?
- Có cần credit note hoặc adjustment không?
- Có phải backfill dữ liệu không?
- Ai phê duyệt và audit thay đổi?
- Report lịch sử dùng snapshot hay tính lại?

**Bugfix logic cho giao dịch mới** không đồng nghĩa được phép sửa mọi record cũ.

## 9. Khi chưa rõ: giữ nguyên trong refactor và ghi câu hỏi

Có những behavior không tìm được requirement:

- API trả HTTP 200 với body báo lỗi.
- Danh sách được sắp xếp theo thứ tự không tài liệu hóa.
- Một job gửi notification hai lần khi retry.
- Hệ thống chấp nhận timestamp không có timezone.
- Một field thiếu được mặc định thành chuỗi rỗng.

Không tự động coi tất cả là bug, cũng không đóng băng chúng thành contract. Hãy:

1. Tái hiện và ghi observed behavior.
2. Tìm consumer và tác động thực.
3. Xác định owner có quyền quyết định.
4. Ghi câu hỏi, giả định và rủi ro.
5. Tránh thay behavior trong refactor cấu trúc.
6. Nếu bắt buộc thay vì lý do an toàn/khẩn cấp, ghi rõ người phê duyệt và cách rollback.

Một mục “chưa rõ” có thể là blocker cho thay đổi nghiệp vụ, nhưng không nhất thiết chặn việc refactor một phần **không phụ thuộc vào quyết định đó**.

## 10. Đặt tên và tổ chức test để không biến bug thành contract

### 10.1. Phân biệt test theo mục đích

| Tên/nhãn | Dùng khi | Có nên giữ lâu dài? |
| --- | --- | --- |
| `characterization` | Chụp hành vi legacy chưa được xác nhận | Có thể tạm thời; phải rà soát |
| `approved-contract` | Owner xác nhận behavior cần giữ | Có |
| `known-defect` | Mô tả reproduction của lỗi đã xác nhận | Có thể lưu regression test sau khi chuyển sang expected result |
| `migration-baseline` | Lưu output/version trước migration | Theo thời gian migration |
| `compatibility` | Bảo vệ consumer cũ trong thời gian hỗ trợ | Theo support window |

Không nhất thiết phải dùng đúng tag này trong framework test. Có thể đặt tên test, folder hoặc metadata tương đương. Điều quan trọng là **reviewer biết test đang bảo vệ điều gì**.

### 10.2. Tránh assertion quá rộng

Một golden-master snapshot toàn bộ JSON có thể bắt mọi field, kể cả timestamp, thứ tự không ổn định hoặc field nội bộ không phải contract. Khi snapshot đổi, reviewer không biết phần nào là behavior có ý nghĩa.

Nên:

- Assert field và side effect có ý nghĩa với consumer.
- Chuẩn hóa dữ liệu không ổn định nếu nó không thuộc contract.
- Tách snapshot theo phần có semantics khác nhau.
- Ghi rõ fixture thuộc version/policy nào.
- Dùng schema/contract tests cho public payload.

### 10.3. Không làm yếu test để refactor dễ qua

Nếu test cũ thất bại sau refactor, không xóa assertion hoặc nới tolerance chỉ để pipeline xanh. Hãy phân loại:

- Regression do refactor.
- Behavior cũ là defect đã được xác nhận.
- Test cũ phụ thuộc implementation detail không phải contract.
- Test không ổn định hoặc fixture không đại diện.

Mỗi trường hợp cần một quyết định riêng và ghi lại lý do.

## 11. Kiểm chứng bằng nhiều lớp test

Một quyết định giữ/sửa behavior cần bằng chứng phù hợp với phạm vi:

| Lớp test | Kiểm chứng | Ví dụ |
| --- | --- | --- |
| Unit | Thuật toán và edge case | Rounding, validation, status transition |
| Characterization | Behavior hiện tại | Legacy output trước refactor |
| Contract | Cam kết với consumer | Invoice response, event schema |
| Integration | Nhiều thành phần phối hợp | DB snapshot, transaction, outbox |
| End-to-end | Hành vi người dùng quan sát | Preview không phát hành, issue tạo invoice |
| Migration | Dữ liệu cũ chuyển đúng | Backfill policy version |
| Differential | Hai implementation tương đương trên input mẫu | Legacy calculator vs extracted calculator |
| Property-based | Bất biến trên nhiều input | Tax không âm, total = subtotal + tax |

### 11.1. Ví dụ property tests

Với contract tính thuế:

~~~typescript
it("invoice total equals subtotal plus approved tax", () => {
  const result = calculateInvoice(sampleLines, approvedTaxPolicy);
  expect(result.totalVnd).toBe(
    result.subtotalVnd + result.taxVnd
  );
});

it("tax is non-negative for non-negative taxable amounts", () => {
  const result = calculateInvoice(sampleLines, approvedTaxPolicy);
  expect(result.taxVnd).toBeGreaterThanOrEqual(0);
});
~~~

Hai test trên minh họa property đơn giản; property-based framework có thể sinh nhiều bộ input để kiểm tra. Không được viết property quá rộng như “mọi invoice đều có tax bằng 10%” nếu contract có exempt, zero-rated hoặc nhiều jurisdiction.

### 11.2. Test side effects

Với một use case phát hành invoice, test cần xác nhận:

- Invoice được lưu đúng một lần.
- Outbox event được ghi cùng transaction.
- Retry cùng idempotency key không tạo invoice mới.
- Email failure không làm invoice đã commit bị mất.
- Audit actor/reason được lưu nếu contract yêu cầu.

Một test chỉ so sánh tổng tiền không đủ bảo vệ behavior phát hành.

## 12. Những loại behavior dễ bị hiểu nhầm

### 12.1. Ordering

Một API trả danh sách không có order guarantee. Nếu refactor đổi thứ tự tình cờ từ insertion order sang lexical order, có thể ảnh hưởng UI hoặc consumer. Hãy xác định ordering có phải contract không; nếu không, test nên tránh phụ thuộc thứ tự không cam kết.

### 12.2. Default values

Field thiếu được mặc định thành `0`, `null` hoặc một giá trị cụ thể có thể là compatibility behavior. Nhưng default có thể che dữ liệu thiếu. Xác nhận consumer và migration trước khi đổi.

### 12.3. Error semantics

Đổi từ HTTP 404 sang 200 với body lỗi là thay đổi contract dù code xử lý “gọn hơn”. Tương tự, đổi exception thành null có thể làm caller không phân biệt not-found với lỗi hệ thống.

### 12.4. Retry và idempotency

Một job retry có thể tạo event duplicate. Nếu consumer đã deduplicate theo event ID, đó là behavior quan trọng. Không xóa idempotency key trong refactor chỉ vì code trông đơn giản.

### 12.5. Time và timezone

Một timestamp được diễn giải theo timezone server có thể đã tạo dữ liệu lịch sử. Chuyển sang UTC có thể là cải tiến đúng, nhưng cần xác định contract, migration và ngày biên. Đừng âm thầm đổi kết quả cho mọi record.

### 12.6. Case sensitivity và normalization

Email, username, mã sản phẩm và external ID có thể được so sánh không phân biệt hoa thường ở một số nơi. Chuẩn hóa rộng hơn có thể gộp hai identity khác nhau. Cần quyết định theo domain và dữ liệu thực.

### 12.7. Side effects

Một method cũ gửi email trước khi lưu DB có thể là bug, hoặc có consumer đang dựa vào thứ tự đó. Thay thứ tự cần xem transaction, retry, event delivery và khả năng duplicate.

## 13. Decision record: ghi rõ giữ hay sửa

Một quyết định ngắn có thể tránh nhiều tranh luận lặp lại:

~~~text
Behavior:
- Thuế được làm tròn theo từng dòng invoice.

Observed:
- Hai dòng 5 VND ở rate 10% tạo tax tổng 2 VND.
- Characterization test tái hiện ổn định trên phiên bản hiện tại.

Expected/approved contract:
- Chưa xác nhận / hoặc finance owner xác nhận per-line half-up.

Evidence:
- Requirement/ADR:
- API/invoice contract:
- Consumer:
- Production data/incident:

Decision:
- KEEP / FIX / UNRESOLVED / DEPRECATE

Scope:
- Refactor:
- Bugfix:
- Data migration:
- Compatibility:

Approval:
- Owner:
- Date:
- Version/effective date:

Tests:
- Characterization:
- Contract:
- Regression:
- Integration:

Risks and rollback:
- ...
~~~

Nếu quyết định là **UNRESOLVED**, không ghi expected contract như thể đã được duyệt. Ghi người cần xác nhận và thời điểm cần câu trả lời.

### 13.1. Một ví dụ quyết định đã được xác nhận

~~~text
Decision: KEEP
Behavior: Per-line half-up tax rounding
Reason: Finance contract v3 specifies tax per invoice line.
Refactor scope: Extract calculator; preserve rate, rounding and aggregation.
Bugfix scope: None in this change.
Tests: Characterization baseline converted to approved contract test.
Historical data: Unchanged.
Owner: Billing domain + Finance.
~~~

### 13.2. Một ví dụ quyết định xác nhận bug

~~~text
Decision: FIX
Behavior: Per-line rounding differs from approved invoice-level rounding.
Reason: Finance contract v4 requires rounding on invoice subtotal.
Refactor scope: Already completed separately with old behavior preserved.
Bugfix scope: Change tax aggregation for new invoices.
Tests: Expected result for edge values, contract and integration tests.
Historical data: Keep issued invoice snapshots; adjustment is separate workflow.
Owner: Finance + Billing domain.
~~~

Hai record trên là **hai quyết định thay thế cho hai kết luận khác nhau**, không được áp dụng đồng thời cho cùng một policy version.

## 14. Tách refactoring và bugfix trong quy trình làm việc

### 14.1. Một thay đổi cấu trúc

Mục tiêu: cải thiện trách nhiệm và khả năng đọc nhưng giữ approved behavior.

- Chụp baseline.
- Thêm contract tests còn thiếu.
- Tách hàm/class/module.
- Chuyển callers.
- So sánh output và side effects.
- Không thay expected values trừ khi test được xác nhận sai.

### 14.2. Một bugfix

Mục tiêu: sửa behavior không đáp ứng contract.

- Ghi reproduction và impact.
- Xác nhận expected result.
- Viết regression test theo expected behavior.
- Sửa logic.
- Xử lý dữ liệu đã tồn tại và compatibility.
- Ghi release note và theo dõi sau deploy.

### 14.3. Có thể cần hai PR hay không?

Tách thành hai PR thường giúp review dễ hơn:

1. **PR refactor**: behavior không đổi, test xác nhận tương đương.
2. **PR bugfix**: thay đổi behavior theo decision record.

Không phải lúc nào cũng bắt buộc hai PR. Nếu hai thay đổi phụ thuộc chặt hoặc cần phát hành cùng nhau, có thể cùng một PR nhưng vẫn phải tách **commit/section/test/decision** để reviewer hiểu phần nào là refactor, phần nào là behavior change.

## 15. Migration và compatibility khi behavior cũ là contract

Nếu behavior cũ đã được consumer sử dụng:

- Duy trì API/version cũ trong support window.
- Thêm API/version mới với semantics được xác nhận.
- Đo consumer nào còn dùng behavior cũ.
- Chuyển dữ liệu và consumer theo từng giai đoạn.
- Deprecate sau khi có xác nhận.

Nếu behavior cũ là bug nhưng dữ liệu đã được lưu theo cách cũ:

- Không tự tính lại mọi dữ liệu lịch sử.
- Ghi version/provenance nếu có thể.
- Tách giao dịch mới khỏi record lịch sử.
- Dùng adjustment/audit workflow khi cần sửa record đã phát hành.
- Xác định rollback không làm quay lại lỗi hoặc phá dữ liệu mới.

### 15.1. Ví dụ version hóa policy

~~~typescript
type TaxRoundingPolicy =
  | Readonly<{ version: "LINE_HALF_UP_V1"; scope: "PER_LINE" }>
  | Readonly<{ version: "INVOICE_HALF_UP_V2"; scope: "PER_INVOICE" }>;

type IssuedInvoiceSnapshot = Readonly<{
  invoiceId: string;
  subtotalVnd: number;
  taxVnd: number;
  roundingPolicyVersion: TaxRoundingPolicy["version"];
}>;
~~~

Đây là minh họa cho việc **ghi rõ policy version** nếu hệ thống thực sự cần hỗ trợ hai semantics. Không cần version hóa mọi hàm nội bộ; chỉ version những behavior là contract hoặc ảnh hưởng dữ liệu đã chốt.

## 16. Liên hệ với code smell và chẩn đoán

| Code smell | Vì sao dễ lẫn với hành vi cần giữ | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhánh cũ chứa workaround và business rule thật | Tách từng đoạn, test behavior và xác định owner |
| **Large Class** | Class có nhiều trách nhiệm nhưng caller phụ thuộc vào API cũ | Tìm change reason, contract và dependency |
| **Duplicate Code** | Hai công thức giống nhau nhưng semantics/rounding khác | So sánh input, output, owner và policy version |
| **Feature Envy** | Một method đọc nhiều field của object khác nhưng có thể là contract adapter | Xác định ai sở hữu quyết định |
| **Shotgun Surgery** | Một rule sửa nhiều nơi nhưng có thể do nhiều boundary hợp lệ | Phân loại từng điểm chạm theo lý do |
| **Inconsistent Interfaces** | Một API trả kết quả khác nhau tùy legacy mode | Đối chiếu contract của từng mode |
| **Global Data** | Một giá trị config chung có thể đã thành compatibility contract | Kiểm tra scope, version và consumer |

Một refactor có thể **làm rõ behavior cần giữ** đồng thời phát hiện bug. Hãy ghi riêng hai kết luận; đừng dùng nhãn code smell để thay thế quyết định nghiệp vụ.

## 17. Bẫy khi quyết định giữ hoặc sửa

### Bẫy A — “Code cũ làm thế, vậy phải giữ”

Implementation chỉ chứng minh observed behavior. Cần contract/owner để xác nhận.

### Bẫy B — “Code mới sạch hơn, vậy behavior cũ là bug”

Độ đơn giản của implementation không chứng minh semantics đúng. Cách làm tròn, ordering, default và error behavior có thể là contract.

### Bẫy C — Characterization test biến mọi lỗi thành chuẩn

Đặt test cho behavior hiện tại mà không ghi mục đích có thể khiến bug được bảo vệ lâu dài. Gắn nhãn, ghi decision và rà soát sau điều tra.

### Bẫy D — Xóa test cũ vì nó làm refactor thất bại

Test fail có thể chỉ ra regression. Phân loại trước khi xóa hoặc đổi expected result.

### Bẫy E — Thay expected result nhưng không có owner

Một reviewer có thể đồng ý về mặt kỹ thuật nhưng không có quyền thay policy tài chính hoặc API contract. Ghi người phê duyệt.

### Bẫy F — Gộp refactor và bugfix mà không tách evidence

Nếu output đổi, không biết do cấu trúc hay do nghiệp vụ. Tách commit hoặc ghi rõ phạm vi test.

### Bẫy G — Chỉ test happy path

Behavior thường khác ở rounding boundary, null, empty, duplicate, retry, timezone và concurrency. Test input biên theo contract.

### Bẫy H — Bỏ qua consumer ngoài

SDK, partner, export job hoặc script có thể phụ thuộc behavior không thấy trong repo. Kiểm tra usage/contract trước breaking change.

### Bẫy I — Tự động sửa dữ liệu lịch sử

Logic mới không được âm thầm thay invoice đã phát hành, payment đã capture hoặc event đã công bố. Cần migration/adjustment riêng.

### Bẫy J — Giữ workaround không còn cần thiết

Một workaround có thể từng bảo vệ consumer cũ nhưng đã hết support. Xác minh usage và deprecation trước khi xóa.

### Bẫy K — Golden master quá rộng

Snapshot lớn có thể khóa cả field không thuộc contract, khiến thay đổi vô hại thành regression. Chỉ assert phần có ý nghĩa.

### Bẫy L — So sánh hai implementation rồi kết luận cả hai đúng

Differential test chỉ chứng minh tương đương trên input đã chọn. Cả hai implementation có thể cùng sai; cần oracle từ contract độc lập.

### Bẫy M — Đánh đồng lỗi nghiệp vụ với lỗi kỹ thuật

Timeout hoặc provider error có thể là behavior vận hành; trả HTTP 500 hay retry có contract riêng. Không thay error handling chỉ vì muốn method ngắn hơn.

## 18. Bài tập phân loại behavior

Với mỗi tình huống, xác định **observed behavior**, expected/approved contract cần tìm, nhóm KEEP/FIX/UNRESOLVED/DEPRECATE, test cần viết và liệu có tách refactor khỏi bugfix không.

### Tình huống A — Thuế làm tròn từng dòng

Hệ thống hiện tại làm tròn mỗi dòng. Một implementation mới làm tròn tổng hóa đơn và kết quả khác ở các dòng giá trị nhỏ.

**Gợi ý:** Chụp characterization test trước. Hỏi finance owner và đọc invoice contract. Chỉ giữ per-line nếu được xác nhận; nếu invoice-level là policy đúng, tạo bugfix riêng.

### Tình huống B — API trả danh sách theo insertion order

API không ghi order guarantee, nhưng một số client hiển thị theo thứ tự nhận được.

**Gợi ý:** Observed order chưa chắc là contract. Tìm consumer và requirement. Có thể cần thêm sort parameter/order guarantee trước khi thay implementation.

### Tình huống C — Retry gửi email hai lần

Job có thể gửi duplicate khi worker restart. Support đã báo một số khách nhận hai email.

**Gợi ý:** Đây là defect candidate mạnh; xác minh event/idempotency contract, reproduction và impact. Viết regression test cho retry/duplicate, không đóng băng duplicate email bằng characterization test permanent.

### Tình huống D — HTTP 200 với validation error

Một endpoint cũ trả 200 cùng field `error`; SDK bên ngoài parse theo cách này.

**Gợi ý:** Có thể là compatibility contract dù không theo convention mới. Giữ trong refactor; nếu muốn đổi status, tạo version/migration riêng.

### Tình huống E — Field thiếu mặc định thành 0

Một số record cũ thiếu `discountRate`; code mặc định 0. Không rõ đây là default có chủ đích hay dữ liệu migration lỗi.

**Gợi ý:** UNRESOLVED cho đến khi xem schema/version và data history. Không đổi sang null hoặc từ chối tất cả record trong refactor nếu chưa xác nhận.

### Tình huống F — Timestamp không timezone

API cũ nhận chuỗi ngày giờ local và server diễn giải theo timezone deployment.

**Gợi ý:** Rủi ro cao nhưng cần xác định consumer và lịch sử. Có thể là bug đã xác nhận; migration sang explicit timezone cần version/compatibility.

### Tình huống G — Search không phân biệt hoa thường

User tìm thấy tài khoản khi nhập email chữ hoa dù stored value chữ thường.

**Gợi ý:** Có thể là contract hữu ích hoặc behavior không được tài liệu hóa. Xác nhận identity semantics, normalization và collision; không đổi sang case-sensitive chỉ để đơn giản.

### Tình huống H — Invoice cũ đổi tổng sau cập nhật policy

Presenter tính lại thuế theo policy hiện hành thay vì snapshot.

**Gợi ý:** Nếu invoice đã phát hành phải giữ lịch sử, đây là defect. Test lưu/đọc snapshot và thay policy version; không cập nhật ngầm invoice cũ.

### Tình huống I — Một flag legacy luôn là false

Mọi caller truyền `includeLegacyFormat = false`; không có consumer dùng true.

**Gợi ý:** Có thể DEPRECATE sau khi xác minh usage và public contract. Không xóa ngay nếu SDK ngoài repo vẫn dùng.

### Tình huống J — Hai helper giống code nhưng khác rounding

Billing làm tròn half-up, Analytics dùng decimal average và rounding half-even.

**Gợi ý:** Không gộp chỉ vì cùng có hàm tên `roundMoney`. Xác định semantics/owner; duplicate code có thể được chấp nhận hoặc đặt dưới abstraction có policy rõ.

### Tình huống K — Một lỗi quyền chỉ xảy ra khi cache stale

Một user bị thu hồi quyền nhưng cache cho phép thêm vài phút.

**Gợi ý:** Xác định authorization freshness/SLA và security contract. Đây có thể là defect nghiêm trọng; test cache invalidation, expiry, revocation và concurrency.

### Tình huống L — Default locale thay đổi theo browser

Trước đây server mặc định vi-VN; sau refactor dùng locale của browser và định dạng tiền khác.

**Gợi ý:** Xác định locale có phải user preference/API contract không. Nếu server locale là behavior đã cam kết, giữ trong refactor; thay default là behavior change riêng.

## 19. Mẫu checklist cho reviewer

~~~text
Behavior được xem xét:
- Mô tả:
- Input/reproduction:
- Version/environment:

Observed behavior:
- Output:
- Side effects:
- Error/state:
- Evidence/test:

Expected/approved contract:
- Requirement/API/domain policy:
- Owner:
- Consumer:
- Effective version/date:

Classification:
- KEEP / FIX / UNRESOLVED / DEPRECATE
- Lý do:

Refactor:
- Cấu trúc nào thay đổi:
- Behavior nào phải giữ:
- Test characterization/contract:

Bugfix riêng:
- Expected result:
- Regression test:
- Data migration:
- Compatibility/rollout:

Validation:
- Unit:
- Integration:
- Contract:
- Production evidence:
- Rollback:
~~~

## 20. Quy trình áp dụng và checklist cuối bài

### Quy trình

1. **Tái hiện** behavior với input và environment xác định.
2. **Ghi observed behavior** bằng characterization test hoặc trace.
3. **Tìm contract** từ requirement, API, dữ liệu, lịch sử và owner.
4. **Phân loại** KEEP, FIX, UNRESOLVED hoặc DEPRECATE.
5. **Ghi decision record** và phạm vi version/consumer/dữ liệu.
6. **Bảo vệ behavior cần giữ** bằng contract/regression tests.
7. **Refactor cấu trúc** mà không đổi behavior đã duyệt.
8. **Sửa defect riêng** bằng expected-result test và migration plan.
9. **Chạy test nhiều lớp** và xác minh side effects, compatibility, lịch sử.
10. **Theo dõi sau deploy** để xác nhận behavior thực tế khớp quyết định.

### Checklist

- [ ] Tôi phân biệt observed behavior với expected/approved contract chưa?
- [ ] Characterization test có ghi rõ nó chỉ chụp hiện trạng hay đã được duyệt thành contract không?
- [ ] Tôi đã đọc caller, API/event contract và dữ liệu production liên quan chưa?
- [ ] Có owner đủ thẩm quyền xác nhận behavior cần giữ hoặc sửa không?
- [ ] Behavior lạ đã được phân loại KEEP, FIX, UNRESOLVED hay DEPRECATE chưa?
- [ ] Refactor có giữ output, ordering, errors, side effects và timing thuộc contract không?
- [ ] Bugfix có expected-result test độc lập không?
- [ ] Có tránh biến lỗi cũ thành contract bằng một characterization test không?
- [ ] Có tránh xóa/nới test chỉ để refactor pass không?
- [ ] Có test edge cases như rounding, null, retry, timezone, duplicate và concurrency không?
- [ ] Consumer ngoài repo và compatibility window đã được xem xét chưa?
- [ ] Dữ liệu lịch sử, invoice đã phát hành và event đã công bố có được bảo vệ không?
- [ ] Decision record ghi rõ owner, version, phạm vi và lý do không?
- [ ] Nếu chưa rõ, tôi đã giữ nguyên behavior trong refactor và ghi câu hỏi thay vì tự kết luận chưa?
- [ ] Kết quả sau deploy có thể được đối chiếu với contract đã duyệt không?

**Điều cần nhớ:** **Characterization test nói hệ thống đang làm gì; contract và quyết định có thẩm quyền nói hệ thống cần làm gì.** Đừng giữ một behavior chỉ vì nó tồn tại lâu, cũng đừng sửa nó chỉ vì implementation mới gọn hơn. Hãy tái hiện, thu thập bằng chứng, phân loại rõ và ghi quyết định. Refactoring nên bảo toàn behavior đã được duyệt; defect cần một bugfix có expected result, test và migration riêng. Khi còn thiếu bằng chứng, đánh dấu chưa rõ và tránh thay đổi ngầm. Cách làm này giúp nhận diện code smell và cải thiện trách nhiệm mà không vô tình phá contract hoặc hợp thức hóa bug.
