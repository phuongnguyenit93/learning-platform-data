# Phát hiện lớp con phụ thuộc vào chi tiết và thứ tự thực thi của lớp cha

Một lớp con có thể không truy cập field **private** nào của lớp cha mà vẫn phụ thuộc rất sâu vào cách lớp cha hoạt động. Ví dụ, lớp con override một method **protected** và tin rằng trước khi method ấy chạy, lớp cha **đã gán xong một field tạm**; sau khi method trả về, lớp cha **sẽ gọi một bước khác rồi dọn field**. Chỉ cần tác giả lớp cha đổi thứ tự hai bước “để code dễ đọc hơn”, lớp con có thể trả kết quả sai dù mọi chữ ký TypeScript/Java vẫn hợp lệ.

Đây là một dạng quan trọng của **Inappropriate Inheritance** (*kế thừa không phù hợp*) và **Fragile Base Class Problem** (*lớp cha mong manh*): lớp con không chỉ sử dụng **hợp đồng** của lớp cha, mà còn dựa vào **chi tiết triển khai, trạng thái trung gian hoặc trình tự lời gọi không được bảo đảm**.

Bài thuộc chương **Kế thừa không phù hợp** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ học cách phát hiện rủi ro bằng ngữ cảnh, sơ đồ lời gọi, test và chỉ số bảo trì; phân biệt kế thừa hợp lệ với coupling quá mức; rồi chọn kỹ thuật refactoring phù hợp mà không sửa máy móc. Kiểu phụ thuộc này còn kết nối với **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery** khi hành vi và trạng thái bị trải giữa nhiều tầng kế thừa.

## 1. Phụ thuộc lớp cha có gì khác với phụ thuộc chi tiết nội bộ?

Kế thừa cho phép một lớp con sử dụng hoặc thay đổi hành vi của lớp cha. Khi đó cần phân biệt:

| Loại phụ thuộc | Ví dụ | Cách đánh giá |
| --- | --- | --- |
| **Public contract** | Lớp con là một **ShippingQuote**, mọi caller có thể gọi **quote(distanceKm)** | Hợp lý nếu lớp con giữ đúng các bảo đảm cho caller |
| **Protected extension contract** | Lớp cha cam kết gọi **calculateSurcharge(context)** đúng một lần sau validation | Có thể hợp lý nếu điểm mở rộng và ràng buộc được thiết kế, ghi rõ và test |
| **Chi tiết triển khai** | Lớp con đọc **currentBaseFeeVnd**, field chỉ được gán trong một đoạn của **quote()** | Đáng nghi ngờ nếu chưa có hợp đồng về vòng đời và thứ tự |
| **Giả định thứ tự ẩn** | Override tin rằng **prepare()** luôn chạy trước **render()**, hoặc **super.save()** luôn chạy sau validation | Dễ vỡ khi lớp cha đổi control flow |
| **Tương thích tình cờ** | Lớp con chạy đúng vì hiện tại lớp cha gọi getter đúng hai lần | Chưa đủ để xem đó là hợp đồng ổn định |
| **Phụ thuộc framework có tài liệu** | Framework cam kết hook **beforeEach → execute → afterEach** | Có thể phù hợp; phải kiểm tra phiên bản, lỗi và teardown |

**Protected không đồng nghĩa “được phép dựa vào mọi thứ”.** Từ khóa này cho phép lớp con truy cập một số thành viên, nhưng không tự xác định field luôn có giá trị, method được gọi mấy lần hoặc có được dùng trong constructor hay không. Những bảo đảm ấy phải đến từ **hợp đồng có chủ đích**.

Ngược lại, không phải tất cả method protected là smell. **Template Method** được thiết kế rõ ràng, có thứ tự hook được công bố và kiểm thử tương thích, có thể là cách mở rộng tốt. Mùi mã xuất hiện khi **lớp con cần biết nhiều hơn hợp đồng yêu cầu**, đặc biệt biết cả trạng thái chuyển tiếp và sự sắp xếp câu lệnh bên trong lớp cha.

## 2. Vì sao một sửa đổi vô hại ở lớp cha có thể làm hỏng lớp con?

Hãy hình dung lớp cha xử lý đơn hàng theo trình tự:

~~~text
Base.process(input)
    |
    v
validate(input)
    |
    v
prepareInternalState()
    |
    v
this.beforeCommit()   <-- lời gọi động đến override ở lớp con
    |
    v
commit()
    |
    v
resetInternalState()
~~~

Lớp con override **beforeCommit()** và đọc field được gán bởi **prepareInternalState()**. Sau một refactoring, lớp cha chuyển **prepareInternalState()** xuống sau hook vì nhìn bề ngoài “hai bước độc lập”. Lớp con sẽ thấy field chưa khởi tạo hoặc giá trị từ lượt trước. Compiler không thể suy ra đó là lỗi hợp đồng nếu method không biểu diễn tiền điều kiện trong chữ ký.

Có ba loại coupling cùng xuất hiện:

1. **Structural coupling:** lớp con biết field hoặc helper cụ thể của lớp cha.
2. **Temporal coupling:** lớp con phải tin vào **thứ tự** khởi tạo, gọi hook, cleanup và các trạng thái trung gian.
3. **Behavioral coupling:** lớp con dựa vào cách lớp cha ném lỗi, gọi **super**, phát event hoặc ghi state, thay vì chỉ đầu vào/đầu ra được cam kết.

Một lớp cha **Large Class** có nhiều hook, cờ và field mutable thường dễ tạo ra nhiều giả định kiểu này. Khi sửa một method dài (**Long Method**) trong lớp cha, trình tự tác dụng phụ có thể bị đổi. Nếu nhiều lớp con phải sửa theo, đó còn là dấu hiệu **Shotgun Surgery**.

## 3. Các dấu hiệu thực tế khi đọc hệ phân cấp

| Dấu hiệu | Giả thuyết | Bằng chứng cần tìm |
| --- | --- | --- |
| Override đọc **protected currentX**, **tempY** | Lớp con phụ thuộc dữ liệu tạm của lớp cha | Nơi gán/reset, lời gọi nào bảo đảm field hợp lệ |
| Override gọi **super.method()** ở vị trí “bắt buộc” | Thứ tự before/after có thể là contract ngầm | Trình tự validation, transaction, event, callback |
| Lớp cha gọi **this.hook()** trong constructor | Lớp con có thể chưa khởi tạo field | Runtime initialization order và test tạo subclass |
| Lớp con ghi đè method không liên quan nhu cầu của nó để ném **UNSUPPORTED** | Có thể là **Refused Bequest**, vi phạm khả năng thay thế | Public behavior mà base hứa với caller |
| Lớp con override nhiều method chỉ để vô hiệu hóa logic của cha | Quan hệ **is-a** có thể không phù hợp | Yêu cầu nghiệp vụ và tổ hợp chức năng thực |
| Thay đổi base làm nhiều subclass cùng cần sửa | Coupling với triển khai cha | Lịch sử commit và nơi subclass dựa vào hook/field |
| Lớp con dùng cast/reflection để gọi field riêng của cha | Phụ thuộc vượt qua hợp đồng kiểu | Runtime behavior, framework/proxy và lý do cần truy cập |
| Logic kết quả nằm một nửa trong base, một nửa trong override | Khó đọc hết quy tắc khi chỉ mở một file | Call graph, thứ tự hook, test theo subclass |
| Hai lớp con sao chép cùng logic phụ thuộc protected field | Có thể có **Duplicate Code** và abstraction sai | Chúng có cùng policy hay chỉ tương tự tạm thời? |

**Không kết luận bằng số tầng kế thừa một mình.** Hai lớp có thể phụ thuộc rất sâu vào nhau; một cây kế thừa nhiều tầng trong framework được quản lý chặt có thể có contract rõ. Cần xem cách những điểm mở rộng được dùng.

### Tín hiệu đặc biệt đáng điều tra

~~~ts
protected currentOrder: Order | null = null;
protected phase = "IDLE";
protected initialized = false;
~~~

Nếu subclass đọc ba field này để quyết định nên chạy gì, nó đang phụ thuộc vào **một giao thức trạng thái nội bộ**. Hãy hỏi liệu giao thức ấy là **điểm mở rộng được cam kết** hay là chi tiết mà tác giả base chưa từng định nghĩa thành hợp đồng.

## 4. Truy theo “ai gọi ai” để tìm phụ thuộc thứ tự

Với kế thừa, đọc riêng lớp con là chưa đủ. Một override có vẻ đơn giản:

~~~ts
protected override adjustQuote(): void {
  this.currentFeeVnd += 2_000;
}
~~~

chỉ đúng khi biết:

- Field **currentFeeVnd** khởi tạo tại thời điểm nào?
- Khi override được gọi, field chứa **phí gốc**, **phí đã cộng thuế**, hay **phí đã giảm**?
- Method override được gọi **một hay nhiều lần** trong một thao tác?
- Có lời gọi **super.adjustQuote()** bắt buộc không?
- Nếu override ném lỗi, base có reset field, rollback hay retry không?
- Cùng instance có thể được gọi **đồng thời/tái nhập** không?
- Có code bên ngoài override hook và dựa vào thứ tự hiện tại không?

Một bảng đọc–ghi và thứ tự gọi giúp trả lời:

| Giai đoạn | Code của ai? | Trạng thái cần có | Thay đổi quan sát được |
| --- | --- | --- | --- |
| Validation | Base | Chưa cần draft | Có thể ném lỗi; chưa cập nhật |
| Prepare | Base | Tạo phí gốc và mã dịch vụ | Field protected chuyển từ null sang object |
| Adjustment hook | Child hoặc base | Draft bắt buộc đã tồn tại | Có thể sửa phí, nhãn |
| Snapshot | Base | Draft đã điều chỉnh | Trả object mới cho caller |
| Cleanup | Base | Draft có thể còn tồn tại | Đặt field null trong finally |

Nếu subclass chỉ đúng khi bảng này **luôn giữ nguyên**, thì thứ tự đó đã trở thành **một dependency thực tế**. Cần quyết định: công bố nó như contract của hook, hay giảm coupling bằng việc truyền dữ liệu cần thiết qua tham số rõ ràng.

## 5. Ví dụ chính: lớp con đọc draft của lớp cha

Ví dụ TypeScript mô tả báo giá vận chuyển cơ bản và báo giá dịch vụ nhanh. Ban đầu lớp cha dùng field tạm **draft** để trao đổi dữ liệu với method override. Lớp con dịch vụ nhanh đọc và sửa trực tiếp field đó.

### 5.1. Hợp đồng đầu ra giả định

Để có cơ sở so sánh, ta giới hạn bài toán:

1. Có hai lớp công khai **ShippingQuote** và **ExpressShippingQuote extends ShippingQuote**.
2. Constructor của hai lớp không cần tham số; caller gọi **quote(distanceKm): QuoteResult** đồng bộ.
3. **distanceKm** phải là số nguyên an toàn từ **0 đến 1.000**. Nếu sai, ném **RangeError("INVALID_DISTANCE")** trước mọi thay đổi trạng thái.
4. Phí cơ bản: **20.000 + 1.001 × distanceKm** VND. **ShippingQuote** trả **service: "STANDARD"** và phí cơ bản.
5. **ExpressShippingQuote** cộng **Math.ceil(10% phí cơ bản)** và trả **service: "EXPRESS"**.
6. Mỗi lần gọi thành công trả một **object mới** có đúng hai property **service** và **feeVnd**; không trả reference tới state private/protected có thể bị sửa ở lượt sau.
7. Hai lần gọi **tuần tự** trên cùng instance phải độc lập. Nếu một lời gọi không hợp lệ, lượt hợp lệ kế tiếp vẫn đúng.
8. Không I/O, callback, cache, logging nghiệp vụ, audit hoặc transaction; thao tác chỉ tính toán trong bộ nhớ.
9. Trong phạm vi ví dụ, **chỉ có hai lớp do module sở hữu**, không có subclass bên ngoài được hỗ trợ và các hook protected **không phải extension contract công khai**.

Các mức phí và giới hạn chỉ là **dữ liệu minh họa**. Quy tắc số 9 là điều kiện **cực kỳ quan trọng** khi ta thay protected hook. Với thư viện mở cho plugin/subclass của khách hàng, không được mặc định điều kiện này đúng: cần kế hoạch tương thích riêng ở mục 9.

### 5.2. Các kiểu kết quả

~~~ts
export type ServiceCode = "STANDARD" | "EXPRESS";

export type QuoteResult = Readonly<{
  service: ServiceCode;
  feeVnd: number;
}>;

type MutableDraft = {
  service: ServiceCode;
  feeVnd: number;
};
~~~

Kiểu **Readonly** mô tả ý định ở mức TypeScript; trong ví dụ, kết quả được tạo mới mỗi lần. Không suy rằng **Readonly** tự đóng băng object ở runtime.

### 5.3. Trước: base gọi hook sau khi thiết lập protected draft

Hai class sau sử dụng các kiểu ở trên; đặt chúng trong cùng một module để dễ đối chiếu:

~~~ts
export class ShippingQuote {
  protected draft: MutableDraft | null = null;

  quote(distanceKm: number): QuoteResult {
    if (
      !Number.isSafeInteger(distanceKm) ||
      distanceKm < 0 ||
      distanceKm > 1_000
    ) {
      throw new RangeError("INVALID_DISTANCE");
    }

    this.draft = {
      service: "STANDARD",
      feeVnd: 20_000 + 1_001 * distanceKm,
    };

    try {
      this.adjustQuote(); // Có thể dispatch đến override.
      return { ...this.requireDraft() };
    } finally {
      this.draft = null;
    }
  }

  protected adjustQuote(): void {
    // STANDARD không có phụ phí.
  }

  protected requireDraft(): MutableDraft {
    if (this.draft === null) {
      throw new Error("DRAFT_NOT_INITIALIZED");
    }
    return this.draft;
  }
}

export class ExpressShippingQuote extends ShippingQuote {
  protected override adjustQuote(): void {
    const draft = this.requireDraft();
    const surchargeVnd = Math.ceil(draft.feeVnd * 0.1);

    draft.feeVnd += surchargeVnd;
    draft.service = "EXPRESS";
  }
}
~~~

**Tại sao đây là phụ thuộc đáng nghi ngờ?**

Lớp con không nhận **baseFeeVnd** hoặc một object chứa dữ liệu cần chỉnh. Nó gọi **requireDraft()** và dựa vào việc **ShippingQuote.quote() đã gán draft trước khi gọi adjustQuote()**. Đồng thời, nó giả định draft chứa **phí chưa bị thay đổi bởi bất kỳ hook nào khác**, và lời gọi hook diễn ra đúng một lần.

Ví dụ, nếu một người bảo trì đưa **this.adjustQuote()** lên trước khi tạo **draft**, lớp con gặp **DRAFT_NOT_INITIALIZED**. Nếu lớp cha bổ sung bước làm tròn, giảm giá hoặc ghi phí vào **draft** trước hook, Express có thể cộng 10% trên một cơ sở khác. Các thay đổi ấy có thể không động vào chữ ký override, nên compiler vẫn im lặng.

**Trình tự còn bị che trong finally:** cleanup được thực hiện dù method thành công hay ném lỗi. Đây là hành vi có chủ đích của phiên bản trước. Khi đổi cách tổ chức, không được bỏ qua cleanup của bất kỳ resource/lock/audit nào nếu code thực có chúng; ví dụ chỉ reset field tạm.

### 5.4. Sơ đồ thời gian của bản trước

~~~text
new ExpressShippingQuote().quote(1)
        |
        v
validate distanceKm = 1
        |
        v
draft = { service: STANDARD, feeVnd: 21001 }
        |
        v
this.adjustQuote() ------> ExpressShippingQuote.adjustQuote()
                               |
                               v
                         this.requireDraft()
                               |
                               v
                         fee += ceil(21001 * 0.1)
                         service = EXPRESS
        |                      |
        <----------------------+
        |
        v
return { service: EXPRESS, feeVnd: 23102 }
        |
        v
finally: draft = null
~~~

Lớp con đang “biết” một điều không có trong chữ ký **adjustQuote(): void**: tại điểm hook chạy, draft phải hợp lệ và mang ý nghĩa **phí cơ bản chưa cộng phụ phí**. Đây là đối tượng chẩn đoán chính của bài.

### 5.5. Thay đổi nhỏ trong lớp cha có thể phá thế nào?

Ví dụ một tác giả nghĩ “nên gọi hook trước rồi mới cập nhật draft cho dễ mở rộng”:

~~~ts
// Phản ví dụ: ĐỪNG làm khi subclass còn dựa vào draft đã tạo.
this.adjustQuote();
this.draft = {
  service: "STANDARD",
  feeVnd: 20_000 + 1_001 * distanceKm,
};
~~~

Lớp con sẽ gọi **requireDraft()** khi draft là **null**, và lỗi **DRAFT_NOT_INITIALIZED** xuất hiện. Ví dụ rút gọn này cũng bỏ qua các chi tiết cleanup của phương thức hoàn chỉnh; nó chỉ minh họa vì sao **đổi thứ tự mà không xét subclass là nguy hiểm**, không phải một implementation có thể thay thế.

**Bài học:** code của lớp cha không chỉ được sử dụng bởi caller public; những **lời gọi ảo đến override** cũng là điểm tương tác cần kiểm tra.

## 6. Sau refactoring: truyền dữ liệu cho hook một cách tường minh

Với **hệ phân cấp đóng** trong hợp đồng mục 5.1, ta có thể thay field theo phiên thực thi bằng một **giá trị đầu vào rõ ràng** của hook. Như vậy subclass không cần biết base lưu state tạm ở đâu hoặc đã gán vào property nào.

### 6.1. Phiên bản sau, cùng hợp đồng public

~~~ts
export type ServiceCode = "STANDARD" | "EXPRESS";

export type QuoteResult = Readonly<{
  service: ServiceCode;
  feeVnd: number;
}>;

export class ShippingQuote {
  quote(distanceKm: number): QuoteResult {
    if (
      !Number.isSafeInteger(distanceKm) ||
      distanceKm < 0 ||
      distanceKm > 1_000
    ) {
      throw new RangeError("INVALID_DISTANCE");
    }

    const baseQuote: QuoteResult = {
      service: "STANDARD",
      feeVnd: 20_000 + 1_001 * distanceKm,
    };

    return this.transformQuote(baseQuote);
  }

  /**
   * Điểm mở rộng nội bộ: nhận giá trị sau validation và tính phí cơ bản.
   * Không yêu cầu đọc trạng thái tạm của instance.
   */
  protected transformQuote(baseQuote: QuoteResult): QuoteResult {
    return baseQuote;
  }
}

export class ExpressShippingQuote extends ShippingQuote {
  protected override transformQuote(baseQuote: QuoteResult): QuoteResult {
    const surchargeVnd = Math.ceil(baseQuote.feeVnd * 0.1);

    return {
      service: "EXPRESS",
      feeVnd: baseQuote.feeVnd + surchargeVnd,
    };
  }
}
~~~

**Điều thay đổi bên trong:**

- Không còn **draft** sống trong instance, **requireDraft()** hay bước cleanup chỉ để reset state tạm.
- Hook có chữ ký **transformQuote(baseQuote)**, làm rõ **dữ liệu đầu vào và kết quả cần trả**.
- Express không cần biết lớp cha khởi tạo field trước hay sau hook, không sửa trực tiếp object thuộc base.
- Mỗi lời gọi dùng các biến cục bộ riêng. Điều này loại bỏ một lớp rủi ro tái nhập xuất phát từ **draft** được chia sẻ ở instance.

**Điều được giữ tại API public trong phạm vi giả định:** caller vẫn tạo **ShippingQuote** hoặc **ExpressShippingQuote**, gọi **quote(distanceKm)**, nhận cùng object kết quả về mặt dữ liệu, cùng mã dịch vụ, phí, điều kiện đầu vào và **RangeError("INVALID_DISTANCE")**. Với input 1 km, giá EXPRESS vẫn là **23.102 VND**.

**Điều không được phép khẳng định:** đây **không** phải refactoring hoàn toàn tương thích nếu bên ngoài có subclass override **adjustQuote()** hoặc dựa vào **draft/requireDraft()**. Hook protected đã được đổi tên và hợp đồng. Trong thư viện mở, đây là **thay đổi extension API**, phải xử lý ở mục 9.

### 6.2. Truyền tham số không tự bảo vệ mọi bất biến

**QuoteResult** là **Readonly** tại type-check, nhưng caller JavaScript hoặc code ép kiểu có thể sửa object runtime nếu chưa freeze. Trong hệ phân cấp có extension không tin cậy, cần đặt hợp đồng rõ về quyền ghi vào context, dữ liệu trả về, validation và xử lý lỗi. Ví dụ này giả định hai implementation nội bộ đã được kiểm soát.

Tương tự, việc method nhận dữ liệu tường minh không bảo đảm **không có I/O hoặc trạng thái toàn cục** trong mọi subclass. Chỉ có thể kết luận một dạng coupling với protected draft đã giảm, không phải mọi rủi ro kế thừa đều biến mất.

## 7. Test hợp đồng để tránh sửa sai hành vi công khai

Các test Vitest dưới đây kiểm tra API **quote** của cả hai phiên bản ở mục 5 và 6. Chạy chúng với **một phiên bản tại một thời điểm**, không biên dịch hai bộ class trùng tên cùng lúc.

~~~ts
import { describe, expect, it } from "vitest";
import { ShippingQuote, ExpressShippingQuote } from "./shipping-quote";

describe("shipping quote public contract", () => {
  it("giữ phí STANDARD tại 0 và 1 km", () => {
    const quote = new ShippingQuote();

    expect(quote.quote(0)).toStrictEqual({
      service: "STANDARD",
      feeVnd: 20_000,
    });
    expect(quote.quote(1)).toStrictEqual({
      service: "STANDARD",
      feeVnd: 21_001,
    });
  });

  it("giữ phụ phí EXPRESS và cách làm tròn", () => {
    const quote = new ExpressShippingQuote();

    expect(quote.quote(0)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 22_000,
    });
    expect(quote.quote(1)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 23_102,
    });
    expect(quote.quote(10)).toStrictEqual({
      service: "EXPRESS",
      feeVnd: 33_011,
    });
  });

  it("giữ điều kiện biên tối đa 1.000 km", () => {
    const standard = new ShippingQuote();
    const express = new ExpressShippingQuote();

    expect(standard.quote(1_000).feeVnd).toBe(1_021_000);
    expect(express.quote(1_000).feeVnd).toBe(1_123_100);
  });

  it("giữ loại lỗi và không nhận distance không hợp lệ", () => {
    const quote = new ExpressShippingQuote();

    for (const distance of [-1, 1.5, 1_001, Number.NaN]) {
      expect(() => quote.quote(distance))
        .toThrow(new RangeError("INVALID_DISTANCE"));
    }
    expect(quote.quote(0).feeVnd).toBe(22_000);
  });

  it("hai lời gọi tuần tự không dùng lại dữ liệu của lượt trước", () => {
    const quote = new ExpressShippingQuote();
    const first = quote.quote(1);
    const second = quote.quote(10);

    expect(first.feeVnd).toBe(23_102);
    expect(second.feeVnd).toBe(33_011);
    expect(quote.quote(1)).toStrictEqual(first);
  });

  it("mỗi lượt trả object mới, không lộ draft", () => {
    const quote = new ExpressShippingQuote();
    const first = quote.quote(1);
    const second = quote.quote(1);

    expect(first).not.toBe(second);
    expect(Object.keys(first)).toEqual(["service", "feeVnd"]);

    const callerCopy = first as {
      service: "STANDARD" | "EXPRESS";
      feeVnd: number;
    };
    callerCopy.feeVnd = 1;

    expect(quote.quote(1).feeVnd).toBe(23_102);
  });

  it("giữ dạng JSON của kết quả công khai", () => {
    const quote = new ExpressShippingQuote();

    expect(JSON.stringify(quote.quote(1)))
      .toBe('{"service":"EXPRESS","feeVnd":23102}');
  });
});
~~~

**Vì sao không chỉ test happy path?** Khi thay hook, lỗi dễ nằm ở **thời điểm khởi tạo, thứ tự, cleanup, reuse instance và cách làm tròn**. Kiểm tra 0, 1, 10, 1.000 km cùng validation giúp phát hiện những thay đổi vô tình mà một test giá trị trung bình khó thấy.

**Giới hạn của các test:** chúng bảo vệ API public của **hai lớp nội bộ**, không tự chứng minh các hook protected của thư viện đã tương thích với subclass bên ngoài. Chúng cũng không kiểm tra race condition ở nhiều process hoặc side effect vì hợp đồng giả định không có những yếu tố đó. Những đoạn test là ví dụ thiết kế, **chưa được thực thi trong phạm vi soạn bài**.

## 8. Đánh giá thứ tự thực thi như một phần hợp đồng

Không phải mọi thứ tự đều là chi tiết có thể thay đổi. Với một **Template Method** thật sự được công bố, các bước có thể là một phần của extension contract:

~~~text
DocumentProcessor.run()
      |
      v
  validateInput()    [luôn trước]
      |
      v
  beforeProcess()    [hook của plugin]
      |
      v
  processCore()      [hành vi chính]
      |
      v
  afterProcess()     [hook của plugin]
      |
      v
  cleanup()          [cả đường lỗi]
~~~

Nếu plugin được yêu cầu ghi audit **sau khi processCore thành công**, đổi chỗ **afterProcess** lên trước là thay hợp đồng. Khi đó giải pháp không phải che giấu thứ tự, mà là:

1. **Đặt tên rõ** cho các hook và ý nghĩa của chúng.
2. **Ghi tiền/hậu điều kiện** trước khi plugin chạy.
3. **Công bố số lần gọi, thứ tự, đường lỗi và cleanup** nếu có consumer bên ngoài.
4. **Truyền dữ liệu cần thiết** cho hook thay vì buộc plugin đọc field tạm.
5. **Test compatibility ở extension boundary** qua các subclass đại diện.

Trong một framework, callback lifecycle có trình tự chính thức là một **giao thức**. Việc subclass dùng hook theo giao thức đó không phải smell. Smell là khi một subclass phải biết những điều **không được cam kết** ở bên dưới giao thức.

### Một câu hỏi quan trọng

> Nếu lớp cha đổi cách lưu state từ field sang biến cục bộ, nhưng vẫn giữ đúng tất cả kết quả và lời gọi hook được công bố, lớp con có tiếp tục đúng không?

Nếu câu trả lời là **không** vì subclass đọc một protected field “tình cờ tồn tại”, đó là bằng chứng mạnh về sự phụ thuộc không phù hợp.

## 9. Protected member có thể là extension API: không được xóa máy móc

Trong TypeScript, **protected** cho phép lớp con truy cập thành viên, dù caller thông thường không truy cập trực tiếp. Với thư viện đã phát hành cho khách hàng viết subclass, protected method và field có thể là **hợp đồng mở rộng thực tế**, ngay cả khi không hiện diện trong API nghiệp vụ chính.

Ví dụ consumer bên ngoài:

~~~ts
// Code thuộc plugin, không nằm trong module ShippingQuote.
class PartnerShippingQuote extends ShippingQuote {
  protected override adjustQuote(): void {
    const draft = this.requireDraft();
    draft.feeVnd += 7_000;
  }
}
~~~

Đây là **code cho phiên bản trước**. Nó không biên dịch tương thích với bản sau ở mục 6 vì **adjustQuote()** và **requireDraft()** đã bị thay. Nếu plugin được hỗ trợ, thay đổi này phải được xem như migration API, không được tuyên bố chỉ là refactoring nội bộ.

### Các lựa chọn tương thích

| Điều kiện thực tế | Chiến lược an toàn hơn |
| --- | --- |
| Chỉ có các subclass nội bộ đã được kiểm kê | Có thể refactor đồng loạt các lớp con và test public contract |
| Protected hook là API công khai có plugin bên ngoài | Giữ implementation cũ cho version được hỗ trợ; đưa hook mới vào version kế tiếp hoặc tạo adapter tương thích |
| Cần thay hook nhưng chưa thể chuyển tất cả plugin | Duy trì đường gọi legacy có **đúng state và thứ tự cũ**, đồng thời hỗ trợ API mới riêng; không giả vờ có thể thay cả hai bằng cùng một method đơn giản |
| Có callback/reflection dựa vào tên hook hoặc field | Kiểm tra tài liệu runtime, registry, config và consumer thật; thay đổi phải theo kế hoạch versioning |
| Chỉ có một method protected dùng nội bộ, không có extension được hỗ trợ | Vẫn nên tìm subclass theo mã nguồn và lịch sử; sau đó mới có cơ sở xóa/đổi |

**Một adapter tương thích thực sự phải tái hiện hành vi cũ.** Không đủ để giữ method **adjustQuote()** rỗng nhằm cho plugin compile: plugin có thể trông đợi field draft đã được chuẩn bị và việc sửa field sẽ ảnh hưởng kết quả. Nếu muốn giữ contract cũ, đường thực thi phải còn tạo đúng draft, gọi đúng thời điểm và quan sát đúng kết quả — hoặc cần một version mới có breaking change được thông báo.

### Dấu hiệu quyết định không nên gộp trong một PR

Nếu công việc vừa **thay protected lifecycle**, vừa **đổi công thức phí**, vừa **loại bỏ plugin hook**, hãy tách thành các mục có contract và test riêng: refactoring nội bộ, sửa bug, thay nghiệp vụ và migration extension API là những loại thay đổi khác nhau.

## 10. Cạm bẫy đặc biệt: gọi method ảo trong constructor

Trong JavaScript/TypeScript, constructor của lớp cha chạy **trước khi các field của lớp con được khởi tạo**. Nếu constructor lớp cha gọi một method có thể override, method lớp con có thể được dispatch khi object con còn ở trạng thái chưa hoàn chỉnh.

~~~ts
class BaseSession {
  constructor() {
    this.initialize(); // Gọi động đến override.
  }

  protected initialize(): void {
    // Mặc định không làm gì.
  }
}

class TaggedSession extends BaseSession {
  private readonly tags: string[] = ["ready"];

  protected override initialize(): void {
    // Trong lúc base constructor chạy, tags chưa khởi tạo.
    this.tags.push("initialized");
  }
}

// new TaggedSession() có thể ném TypeError tại tags.push(...)
~~~

**Đây là đặc điểm về thứ tự khởi tạo, không phải lỗi do TypeScript strict mode tự khắc phục.** Static type có thể mô tả **tags: string[]**, nhưng ở thời điểm runtime method được gọi, giá trị field của subclass chưa được gán.

Một hướng thiết kế an toàn hơn là:

- Constructor lớp cha chỉ khởi tạo những phần mà **chính lớp cha** chịu trách nhiệm, không gọi method overridable có thể chạm state lớp con.
- Nếu cần một bước **initialize/start**, thực hiện nó sau khi object được tạo đầy đủ, với hợp đồng rõ về idempotency, lỗi và điều kiện có thể gọi.
- Dùng factory hoặc composition khi việc khởi tạo nhiều bước cần validation/collaborator phức tạp.
- Nếu một framework có lifecycle hook trong khởi tạo, đọc đúng tài liệu về thời điểm field sẵn sàng thay vì suy từ tên method.

**Không tự đổi public constructor thành async factory** chỉ vì thấy rủi ro. Thay cách tạo đối tượng có thể phá caller; cần test tương thích và kế hoạch chuyển đổi.

## 11. Thứ tự gọi super() và super.method() cần được hiểu rõ

Trong một số framework, subclass override method và phải gọi **super.method()** để giữ xử lý cơ sở:

~~~ts
class AuditBase {
  protected saveAudit(): void {
    // Giả sử ghi bản ghi cơ sở.
  }
}

class InvoiceAudit extends AuditBase {
  protected override saveAudit(): void {
    super.saveAudit();
    // Bổ sung audit hóa đơn.
  }
}
~~~

Nếu phần bổ sung phải chạy **sau** bản ghi cơ sở, đổi thành chạy **trước super.saveAudit()** có thể đổi thứ tự sự kiện, thời điểm ngoại lệ hoặc hành vi rollback. Chữ ký không biểu đạt điều đó. Trong hệ thống có transaction, audit hoặc callback, cần test **call order** và **error path**.

### Test thứ tự khi đó thật sự là hợp đồng

Giả sử một pipeline có hai collaborator được tiêm vào; có thể dùng spy:

~~~ts
import { expect, it, vi } from "vitest";

it("gọi validate trước khi publish", () => {
  const events: string[] = [];
  const validate = vi.fn(() => events.push("validate"));
  const publish = vi.fn(() => events.push("publish"));

  validate();
  publish();

  expect(events).toEqual(["validate", "publish"]);
});
~~~

Đây là **minh họa phương pháp ghi nhận thứ tự**, không phải test đầy đủ cho một class kế thừa cụ thể. Trong test thật, hãy gọi **phương thức public của hệ thống**, để callback/spy ghi nhận trình tự do hệ thống phát ra; không tự gọi hai spy như trên rồi coi đã chứng minh implementation production đúng.

**Khi không có contract về thứ tự nội bộ**, test buộc base phải gọi các helper private theo đúng một thứ tự có thể làm test quá giòn. Chỉ khóa thứ tự khi nó thực sự ảnh hưởng hành vi được cam kết hoặc là extension protocol.

## 12. Xử lý bất đồng bộ và tái nhập làm phụ thuộc rõ rệt hơn

Một field protected theo lượt xử lý có thể an toàn khi chạy tuần tự, nhưng nguy hiểm nếu cùng instance dùng trong nhiều hàm async:

~~~ts
class BaseJob {
  protected currentJobId: string | null = null;

  async run(
    jobId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentJobId = jobId;
    try {
      await pause();
      return this.renderResult();
    } finally {
      this.currentJobId = null;
    }
  }

  protected renderResult(): string {
    return String(this.currentJobId);
  }
}

class DetailJob extends BaseJob {
  protected override renderResult(): string {
    return "JOB:" + this.currentJobId;
  }
}
~~~

Kịch bản có thể xảy ra:

~~~text
Lời gọi A: currentJobId = "A"; await pause()
Lời gọi B: currentJobId = "B"; await pause()
Lời gọi A: tiếp tục -> DetailJob.renderResult() đọc "B"
Lời gọi A: finally đặt currentJobId = null
Lời gọi B: tiếp tục -> renderResult() đọc null
~~~

**finally bảo đảm cleanup cho từng lời gọi, không ngăn hai lời gọi chồng lấn state**. Nếu job ID thuộc từng lần chạy, truyền **jobId** vào một method thuần hoặc giữ nó trong **context riêng của từng lần thực thi** giúp giảm nguy cơ:

~~~ts
class BaseJob {
  async run(
    jobId: string,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return this.renderResult(jobId);
  }

  protected renderResult(jobId: string): string {
    return jobId;
  }
}

class DetailJob extends BaseJob {
  protected override renderResult(jobId: string): string {
    return "JOB:" + jobId;
  }
}
~~~

**Giới hạn tương thích:** tương tự ví dụ ShippingQuote, chữ ký hook protected đã đổi. Cách này chỉ là refactoring nội bộ an toàn khi hệ phân cấp đóng hoặc consumer đã được chuyển có quản lý. Ngoài ra, sửa lỗi chồng lấn lời gọi async có thể là **bug fix thay đổi hành vi**, không nên giấu trong một thay đổi cú pháp.

### Tái nhập đồng bộ cũng cần kiểm tra

Ngay cả khi không có **await**, một hook có thể gọi callback người dùng, event listener hoặc plugin, rồi callback đó gọi ngược **run()** trên cùng instance. Field **currentJobId** có thể bị ghi đè giữa hai nửa của lời gọi bên ngoài. Vì vậy không thể nói “đồng bộ thì chắc chắn không có vấn đề” nếu có đường gọi ra ngoài rồi quay vào.

## 13. Phân biệt LSP, Refused Bequest và kế thừa để tái sử dụng code

**Liskov Substitution Principle (LSP)** yêu cầu một đối tượng thuộc lớp con có thể được dùng qua hợp đồng của lớp cha mà không phá các bảo đảm consumer dựa vào. Điều này không đòi mọi lớp con có cùng implementation, nhưng yêu cầu chúng tôn trọng **tiền điều kiện, hậu điều kiện và bất biến quan sát được**.

Ví dụ:

~~~ts
abstract class ReportExporter {
  abstract export(data: string): string;
}

class JsonExporter extends ReportExporter {
  export(data: string): string {
    return JSON.stringify({ data });
  }
}
~~~

Mối quan hệ này có thể hợp lý nếu hợp đồng của **ReportExporter.export** chỉ là trả một kết quả đã serialize theo chính sách của implementation. Nhưng nếu base hứa **mọi exporter trả CSV**, thì **JsonExporter** không thể thay thế đúng hợp đồng dù tên và kiểu **string** giống nhau.

**Refused Bequest** thường xuất hiện khi lớp con được thừa hưởng các method nhưng không thể thực hiện chúng, nên override để ném **UNSUPPORTED_OPERATION**. Ví dụ **ReadOnlyRepository extends MutableRepository** rồi override **save/delete** để ném lỗi có thể vi phạm contract nếu caller của MutableRepository được quyền ghi.

**Kế thừa để lấy code dùng lại** cũng không tự chứng minh quan hệ **is-a**. Nếu **InvoicePrinter extends Invoice** chỉ để dùng một hàm định dạng, composition hoặc một helper thuần có thể diễn đạt trách nhiệm đúng hơn.

### Ba câu hỏi trước khi chọn inheritance

1. **Có quan hệ thay thế thật không?** Lớp con có tuân thủ cùng public contract hay chỉ muốn dùng vài dòng code?
2. **Extension point có được thiết kế rõ không?** Có tiền/hậu điều kiện, thứ tự, state và chính sách exception cho override?
3. **Biến thể có cùng lý do thay đổi không?** Nếu các chính sách độc lập cần phát triển theo trục khác nhau, composition/Strategy có thể giảm coupling.

Không thay toàn bộ inheritance bằng Strategy khi chưa có bằng chứng. Một hệ phân cấp ổn định với contract đã công bố có thể rõ và rẻ hơn việc thêm nhiều factory/interface vô ích.

## 14. Các kỹ thuật refactoring và mức độ phù hợp

| Kỹ thuật | Khi nên cân nhắc | Rủi ro cần bảo vệ |
| --- | --- | --- |
| **Introduce Parameter / Explicit Context** | Override đang đọc protected field tạm của base | Hợp đồng hook protected và API subclass bên ngoài |
| **Extract Function** | Base có method dài trộn nhiều pha/side effect | Thứ tự validate, I/O, lỗi và callback |
| **Form Template Method** | Trình tự là hợp đồng chung thực sự và subclass thay một vài bước | Phải công bố thứ tự, lỗi và số lần gọi; không tạo hook quá mức |
| **Replace Inheritance with Delegation** | Quan hệ is-a yếu, subclass chỉ cần tái sử dụng hành vi | Public identity, constructor, plugin hooks và versioning |
| **Replace Subclass with Strategy** | Biến thể là thuật toán/policy được chọn lúc chạy, không cần subtype public | Không tạo generic framework khi chỉ có một biến thể |
| **Push Down Method/Field** | Chỉ một vài subclass dùng thành viên hiện nằm ở base | Ảnh hưởng subclass khác và extension API |
| **Pull Up Method** | Nhiều subclass lặp đúng một quy tắc với cùng hợp đồng | Không gom logic giống cú pháp nhưng khác chính sách |
| **Encapsulate Field** | Lớp con sửa trạng thái nội bộ trực tiếp | Không thay getter/setter thành những dependency ngầm mới |
| **Extract Class/Move Method** | Base hoặc child đang sở hữu quá nhiều trách nhiệm | Tránh tạo vòng phụ thuộc hoặc chia tách invariant |
| **Giữ nguyên có test và tài liệu** | Lifecycle hook là contract ổn định, có consumer thật | Phải bảo vệ những cam kết về thứ tự và error path |

### Ví dụ composition cho một trục biến thiên được xác nhận

~~~ts
type QuotePolicy = (
  baseFeeVnd: number
) => Readonly<{ service: ServiceCode; feeVnd: number }>;

const standardPolicy: QuotePolicy = baseFeeVnd => ({
  service: "STANDARD",
  feeVnd: baseFeeVnd,
});

const expressPolicy: QuotePolicy = baseFeeVnd => ({
  service: "EXPRESS",
  feeVnd: baseFeeVnd + Math.ceil(baseFeeVnd * 0.1),
});
~~~

Một calculator có thể nhận **QuotePolicy** khi các biến thể thực sự là những phép tính độc lập và không cần quan hệ subtype. Ví dụ minh họa **không** đưa ra một API thay thế trực tiếp **ShippingQuote**: nếu chuyển một API public từ kế thừa sang composition, phải giữ adapter hoặc có kế hoạch migration. Đặc biệt, khi subclass có identity và extension point công khai, thay cơ chế mở rộng là breaking change cần quản lý.

### Đừng chuyển một vấn đề thành Premature Generalization

Nếu hệ thống chỉ có **ShippingQuote** và một lớp con ổn định, việc tạo **PolicyRegistryFactoryPluginManager** với đăng ký động có thể tốn nhiều công hơn lợi ích. Phân tách đúng **lý do thay đổi** và **độ phức tạp thật** quan trọng hơn số lượng design pattern.

## 15. Quy trình chẩn đoán trước khi sửa một hệ phân cấp

### Bước 1 — Mô tả triệu chứng cụ thể

Ví dụ: “ExpressShippingQuote đọc protected draft mà ShippingQuote chỉ khởi tạo trước adjustQuote; đổi thứ tự helper trong base làm Express ném lỗi”. Mô tả này có thể được kiểm chứng, khác với nhận xét “inheritance xấu”.

### Bước 2 — Liệt kê tất cả subclass và extension consumer

Dùng **Find References/Go to Implementation**, tìm override, tài liệu plugin, package công khai và cấu hình reflection. Không xem IDE báo không có caller trong một repository là bằng chứng không có subclass bên ngoài.

### Bước 3 — Vẽ trình tự gọi của base

Đánh dấu constructor, validation, prepare, hook, **super.method()**, callback, I/O, cleanup, return/throw. Phân biệt bước được cam kết và bước chỉ là chi tiết triển khai.

### Bước 4 — Lập bảng field mà subclass đọc/ghi

| Thành viên | Ai gán? | Ai đọc? | Khi nào hợp lệ? | Contract hay chi tiết? |
| --- | --- | --- | --- | --- |
| **draft** | Base.quote | Express.adjustQuote | Sau prepare, trước finally | Chi tiết nội bộ trong ví dụ đóng |
| **feeVnd** | Base, rồi Express | Express, Base snapshot | Chỉ trong một lần quote | Chính sách phí và state tạm |
| **adjustQuote()** | Base gọi, Express override | Method ảo | Đúng một lần sau prepare | Hook nội bộ giả định; có thể là API nếu mở cho plugin |
| **quote(distanceKm)** | Caller public gọi | Caller đọc kết quả | Khi input hợp lệ | Public contract được bảo vệ |

### Bước 5 — Lập giả thuyết có khả năng bác bỏ

Giả thuyết: **Express chỉ cần phí cơ bản và không cần biết draft được lưu ở field**. Hãy tìm phản chứng: một subclass khác cần sửa object identity của draft, một plugin override hook, hoặc một callback cần quyền truy cập state giữa hai pha.

### Bước 6 — Chốt baseline và loại thay đổi

Ghi test public cho tất cả subclass được hỗ trợ. Nếu có extension point, bổ sung **compatibility test của một subclass bên ngoài**. Đặc tả logic, lỗi, side effect, thứ tự và behavior khi cleanup thất bại. Tách bug fix/concurrency khỏi refactoring thuần.

### Bước 7 — Chọn bước nhỏ nhất

Trong hệ phân cấp đóng, truyền dữ liệu trực tiếp cho hook có thể đủ. Nếu hierarchy mở và protected contract đã được công bố, có thể phải giữ hook cũ trong version được hỗ trợ hoặc giới thiệu version mới. Nếu kế thừa chỉ để dùng chung helper, cân nhắc composition mà không đổi API công khai trong cùng bước.

### Bước 8 — Đọc diff theo góc nhìn lớp con

Không chỉ đọc diff của base. Xem **mọi override**: có method nào bị gọi sớm hơn, muộn hơn, nhiều hơn hoặc sau một trạng thái khác không? Thêm/di chuyển **super** có làm đổi validation, event hay transaction không?

### Bước 9 — Test và quan sát trong dự án thật

Chạy unit/contract/integration test liên quan. Với plugin/framework, dùng test theo phiên bản và subclass tiêu biểu. Nếu có async, tạo tình huống interleaving có kiểm soát. Theo dõi lỗi khi nâng version base, đặc biệt các lỗi chỉ gặp ở một subclass ít dùng.

### Bước 10 — Đánh giá kết quả bảo trì

Sau refactor, một thay đổi chi tiết lưu state trong base có còn buộc sửa nhiều subclass không? Một người đọc có thể hiểu precondition của override từ chữ ký hoặc tài liệu không? Có tạo abstraction thừa hoặc phá extension API không?

~~~text
    Subclass phụ thuộc vào base
                |
                v
  Phụ thuộc vào contract được cam kết?
          /                 \
        Có                  Không rõ
         |                     |
  Giữ & test contract   Vẽ state và call order
                               |
                               v
                     Có plugin ngoài không?
                         /          \
                       Có            Không
                        |               |
                Compatibility /    Đổi hook để
                versioned API      truyền dữ liệu
                        |               |
                        +-------+-------+
                                |
                                v
                      Contract tests + review
~~~

## 16. Chỉ số và bằng chứng nên dùng cùng ngữ cảnh

| Dữ liệu quan sát | Có thể cho biết | Không chứng minh được |
| --- | --- | --- |
| Số protected field mà subclass dùng | Mức coupling với state base | Mọi protected member đều sai |
| Số override phải sửa khi base thay đổi | Rủi ro Fragile Base Class, Shotgun Surgery | Mọi sửa đổi đồng thời đều do coupling sai |
| Số method ảo base gọi trong constructor | Nguy cơ init-order và dispatch sớm | Mỗi lời gọi chắc chắn gây lỗi |
| Số comment kiểu “phải gọi super trước” | Có temporal contract cần làm rõ | Contract ấy nhất định phải bị xóa |
| Tần suất bug chỉ xuất hiện ở subclass cụ thể | Bằng chứng về tương tác khó kiểm thử | Nguyên nhân luôn là inheritance |
| Độ sâu kế thừa và số hook trung gian | Chi phí lần theo luồng gọi | Chiều sâu lớn tự động vi phạm thiết kế |
| Lỗi async/reentrancy trên cùng instance | Có thể có state dùng chung theo lượt gọi | Xóa field sẽ sửa mọi concurrency issue |
| Số consumer/plugin bên ngoài dùng hook | Rủi ro phá extension API khi refactor | Không có telemetry đồng nghĩa không có consumer |
| Thời gian review một thay đổi base | Khả năng bảo trì thực tế | Có thể so sánh giữa yêu cầu khác độ khó |
| Test về base + từng subclass | Độ bảo vệ các variant được hỗ trợ | Coverage 100% bảo đảm mọi trình tự đúng |

Ví dụ lệnh tìm kiếm **minh họa** trong codebase TypeScript, không phải kết quả đã quét một repository thật:

~~~bash
rg -n "extends |protected |override " src
rg -n "super\.|this\.initialize|this\.prepare" src
rg -n "current[A-Z]|draft|initialized|phase" src
~~~

Tìm kiếm chỉ giúp lập danh sách ứng viên. Những phụ thuộc qua plugin, reflection, dynamic import, framework annotation hoặc mã ngoài repository có thể không được phát hiện bằng grep. Tìm kiếm không thay cho đọc contract và test.

## 17. Liên hệ với các code smell khác

| Code smell | Mối liên hệ với kế thừa không phù hợp | Lựa chọn nên cân nhắc |
| --- | --- | --- |
| **Long Method** | Base.quote dài, gọi nhiều hook trong thứ tự phức tạp, khó nhìn tiền/hậu điều kiện | Extract Function, ghi rõ template contract, test side effect |
| **Large Class** | Base nắm hàng chục field và trách nhiệm để subclass dùng ké | Extract Class/Policy khi có boundary thật; tránh God Base Class |
| **Duplicate Code** | Nhiều subclass chép cùng logic do không có extension point thích hợp | Chỉ Pull Up khi thật sự cùng chính sách và hợp đồng |
| **Feature Envy** | Override đọc/ghi nhiều field của base hoặc collaborator để thay rule thuộc nơi khác | Move Method/encapsulation theo owner phù hợp |
| **Shotgun Surgery** | Một thay đổi ở base kéo theo sửa nhiều override, hook và test | Thu hẹp protected surface, truyền context rõ, quản lý extension API |

Hệ phân cấp sai còn có thể đi cùng **Temporary Field**, **Global Data** hoặc **Inappropriate Intimacy**: một protected field chỉ hợp lệ trong một pha là Temporary Field; nếu instance dùng chung request, nó có rủi ro chia sẻ trạng thái; nếu subclass sửa trực tiếp collection của base, invariant khó được bảo vệ.

**Không có quan hệ một-một.** Một lớp cha lớn có thể thực hiện một giao thức vòng đời hợp lệ; một subclass nhỏ vẫn có thể phá contract nếu chỉ dựa vào thứ tự gọi ngầm.

## 18. Những sai lầm thường gặp

**Cho rằng protected là bảo đảm về thời điểm khởi tạo.** Khả năng truy cập không nói field đã có dữ liệu ở thời điểm hook chạy.

**Chuyển thứ tự hook để “dọn Long Method” mà không kiểm tra subclass.** Việc đổi prepare, validate, super, callback hoặc cleanup có thể phá extension behavior.

**Gọi overridable method từ constructor.** Subclass có thể chưa khởi tạo field, dù khai báo type cho biết field không nullable.

**Xóa protected hook vì public API vẫn giống.** Với plugin được hỗ trợ, protected method có thể là extension API; compile/test hai class nội bộ không chứng minh tương thích.

**Giữ method cũ rỗng và gọi đó là adapter.** Nếu plugin dựa vào side effect hoặc protected state, method rỗng chỉ cho qua type-check chứ không giữ hành vi.

**Thay inheritance bằng composition vô điều kiện.** Có thể phá subtype identity, constructors, extension hooks và contract caller hiện có; cần chứng cứ về quan hệ is-a.

**Chỉ kiểm thử lớp cha.** Class con có thể override nhánh ít dùng và dựa vào thứ tự khác, nên cần test theo variant/hook thực được hỗ trợ.

**Khóa cứng thứ tự helper private không thuộc hợp đồng.** Test quá gắn với triển khai có thể cản trở refactor an toàn. Chỉ bảo vệ thứ tự khi nó tác động behavior hoặc protocol cam kết.

**Cho rằng finally giải quyết mọi dùng chung state.** Cleanup không ngăn hai lời gọi async/callback cùng sửa một protected field trước khi cleanup.

**Chuyển tất cả field sang private rồi thêm hàng loạt getter.** Subclass vẫn có thể phải hiểu trạng thái trung gian, chỉ khác đường truy cập. Cần làm rõ ranh giới trách nhiệm và input của hook.

**Gom bug fix vào refactoring.** Sửa race condition, thay công thức hoặc đổi thứ tự event là thay đổi hành vi có test/đặc tả riêng, không chỉ di chuyển method.

**Tạo abstraction plugin quá sớm.** Một hierarchy nội bộ hai lớp không mặc nhiên cần registry, factory và generic extension framework.

## 19. Tình huống luyện tập

### Tình huống A — Hook bị gọi trước prepare

**BaseRenderer.render()** từng gọi **prepareTheme()** rồi **this.decorate()**. Subclass đọc **this.currentPalette** trong **decorate()**. Một PR đổi chỗ hai bước mà không đổi chữ ký.

**Câu hỏi:** Vì sao compiler không cảnh báo và cần test gì?

**Gợi ý:** Dependency nằm ở giá trị và thời điểm chuẩn bị field, không ở kiểu của method. Test public render của subclass với theme khác nhau, đường lỗi và thứ tự hook nếu đó là contract; xem xét truyền palette trực tiếp cho decorate hoặc công bố lifecycle.

### Tình huống B — Plugin dùng protected field

Một SDK công khai **BasePaymentProcessor** với protected **currentRequest**. Plugin của đối tác override **authorize()** và đọc field này. Đội core muốn xóa field, chuyển thành local.

**Câu hỏi:** Đây có phải refactoring hoàn toàn nội bộ không?

**Gợi ý:** Không nếu plugin được hỗ trợ. Protected state là extension surface thực tế. Cần inventory consumer, test compatibility, versioning hoặc một adapter thật sự tái hiện trạng thái cũ. Không xóa chỉ vì public method process vẫn giữ tên.

### Tình huống C — Gọi method ảo từ constructor

Base constructor gọi **initialize()**; subclass override và truy cập **this.connectionPool** được gán qua field initializer.

**Câu hỏi:** Tại sao constructor compile nhưng runtime có thể lỗi?

**Gợi ý:** Base constructor chạy trước khi subclass field được khởi tạo; dynamic dispatch gọi override quá sớm. Cân nhắc tránh gọi overridable method trong constructor hoặc tạo bước initialize rõ sau khi object được xây xong.

### Tình huống D — Refused Bequest

**ReadOnlyLedger extends Ledger**, nhưng **Ledger** công khai **appendEntry**, còn subclass override method đó để ném **UNSUPPORTED_OPERATION**.

**Câu hỏi:** Rủi ro về LSP là gì và có lựa chọn thiết kế nào?

**Gợi ý:** Caller tin vào Ledger có khả năng ghi, nhưng subclass từ chối; có thể tách interface read/write, dùng composition hoặc view chỉ đọc, giữ tương thích API theo kế hoạch nếu đã phát hành.

### Tình huống E — Async dùng protected currentJob

Subclass đọc **currentJobId** sau **await fetch()**. Hai lượt xử lý dùng cùng instance, một lượt ghi đè ID của lượt khác.

**Câu hỏi:** Vì sao finally reset không đủ? Nên thử gì?

**Gợi ý:** Hai lời gọi xen kẽ trước khi finally. Test với Promise được kiểm soát, xác minh vòng đời instance, giữ jobId trong context local/per-call hoặc đảm bảo điều phối đồng thời đúng contract. Nếu sửa behavior concurrency, ghi như bug fix riêng.

### Tình huống F — Template Method có contract chính thức

Framework cam kết gọi **beforeSave → saveCore → afterSave**, và plugin phải ghi audit trong **afterSave**. Reviewer muốn chuyển sang Strategy vì “kế thừa luôn xấu”.

**Câu hỏi:** Có cần đổi không?

**Gợi ý:** Không có bằng chứng đủ. Đây có thể là extension protocol hợp lệ. Điều quan trọng là ghi/test thứ tự, đường lỗi, state và version compatibility; composition có thể phù hợp cho yêu cầu mới nhưng không bắt buộc.

### Tình huống G — Chuyển method sai chủ sở hữu

Subclass **Invoice** override một method base để gọi API tính thuế ngoài. Reviewer muốn kéo method ấy lên base **Document** vì code dùng ở nhiều subclass.

**Câu hỏi:** Có chắc nên Pull Up Method không?

**Gợi ý:** Chưa. Tax policy có thể thuộc application/domain service riêng; đưa HTTP/thuế vào Document base có thể tăng coupling. Kiểm tra nguồn chính sách, trách nhiệm và các subclass thật sự cần quy tắc đó.

### Tình huống H — Test chỉ có base

Sau khi đổi tên helper private trong base, test **new ShippingQuote().quote(0)** xanh, nhưng **ExpressShippingQuote** trả phí sai.

**Câu hỏi:** Thiếu lớp bằng chứng nào?

**Gợi ý:** Test subclass theo public contract, test đường hook và các biến thể được hỗ trợ; tìm phụ thuộc vào protected state và thứ tự. Một bộ test base xanh không đủ bảo vệ toàn hierarchy.

## 20. Checklist trước khi sửa lớp cha hoặc lớp con

1. **Quan hệ is-a:** Lớp con có thật sự thay thế được lớp cha theo hợp đồng public không?
2. **Danh sách subclass:** Có subclass nội bộ, plugin, reflection, framework hoặc SDK consumer nào không?
3. **Extension API:** Protected field/method nào đã được cam kết, dù không xuất hiện trong public business API?
4. **Thứ tự:** Base gọi validation, prepare, hook, super, side effect, cleanup theo trình tự nào?
5. **Tiền điều kiện hook:** Override cần dữ liệu nào đã sẵn sàng? Dữ liệu ấy có thể truyền tường minh không?
6. **State:** Subclass có đọc/ghi field tạm, cờ pha hoặc collection mutable của base không?
7. **Constructor:** Có gọi method ảo trước khi subclass field được khởi tạo không?
8. **Tái nhập/async:** Cùng instance có thể nhận nhiều lời gọi xen kẽ hoặc callback gọi ngược không?
9. **Hợp đồng public:** Constructor, phương thức, kết quả, lỗi, object identity và định dạng có giữ nguyên không?
10. **Side effect:** Audit, event, I/O, transaction và số lần/thứ tự gọi có bị thay không?
11. **Giải pháp nhỏ:** Truyền context, Extract Function, Template Method, delegation hay giữ nguyên được chứng minh phù hợp?
12. **Tương thích:** Có cần adapter legacy hoặc version mới trước khi thay hook protected không?
13. **Test:** Đã thử base và các subclass hỗ trợ, trường hợp biên, lỗi, reuse và extension contract chưa?
14. **Bằng chứng:** Có lịch sử bug/change coupling hoặc giả thuyết kiểm chứng được, thay vì chỉ dựa vào chiều sâu kế thừa không?
15. **Đánh đổi:** Giải pháp có giảm việc subclass biết chi tiết của base, hay chỉ đổi tên field và thêm tầng factory?

## Ghi nhớ

- **Inappropriate Inheritance đáng lo khi lớp con phụ thuộc vào chi tiết và trình tự không được cam kết của lớp cha**, không phải cứ dùng kế thừa là sai.
- **Override, protected field, super và lời gọi ảo trong constructor** có thể tạo phụ thuộc thời gian mà compiler không phát hiện.
- **Truyền dữ liệu tường minh cho hook** có thể giảm coupling với trạng thái trung gian của base, nhưng **thay protected hook có thể phá plugin/subclass bên ngoài**.
- **Bảo toàn cả public contract lẫn extension contract được hỗ trợ**, gồm giá trị, lỗi, số lần/thứ tự gọi, side effect, init/cleanup và hành vi của từng subclass.
- **Chọn refactoring bằng ngữ cảnh, test và bằng chứng bảo trì**: có lúc Template Method là thiết kế hợp lệ, có lúc composition/Strategy tốt hơn; không chuyển đổi máy móc chỉ vì một design pattern.
