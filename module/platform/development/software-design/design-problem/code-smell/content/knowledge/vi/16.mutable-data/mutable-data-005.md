# Phân biệt dữ liệu gốc với giá trị dẫn xuất có thể tính lại

> **Chương:** Dữ liệu khả biến  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng rủi ro về trách nhiệm, khả năng bảo trì bằng ngữ cảnh, test và chỉ số, rồi refactoring có chủ đích.

Một đối tượng có thể giữ đồng thời **dữ liệu gốc** như danh sách mặt hàng, số lượng, đơn giá, khoản giảm giá và **giá trị dẫn xuất** như tổng tiền hàng, số tiền phải thanh toán. Nếu mọi giá trị này đều có thể thay đổi riêng, chỉ cần một nhánh cập nhật quên tính lại tổng tiền là trạng thái sẽ **tự mâu thuẫn**: các dòng hàng nói một con số nhưng trường `amountDueCents` nói một con số khác.

Đó là một biểu hiện quan trọng của smell **Mutable Data** (dữ liệu khả biến): nhiều vị trí cùng có quyền sửa những giá trị vốn phụ thuộc nhau, khiến bất biến bị phá vỡ và việc sửa đổi phải phối hợp quá nhiều nơi. Cách cải thiện thường là **giữ một nguồn sự thật** rồi tính các giá trị còn lại khi cần. Tuy nhiên, không phải mọi giá trị tính được bằng công thức đều nên bỏ khỏi lưu trữ: **giá đơn hàng đã chốt, báo giá có hiệu lực, số tiền đã capture hoặc một snapshot kiểm toán** có thể là dữ liệu gốc của *một hợp đồng tại thời điểm cụ thể*, dù công thức từng được dùng để tạo nó.

Bài này hướng dẫn cách **phân loại theo ngữ nghĩa, thời điểm và quyền sở hữu** trước khi chọn tính lại, cache, lưu snapshot hoặc thiết kế dữ liệu bất biến. Mục tiêu là giảm nguy cơ **Duplicate Code, Feature Envy và Shotgun Surgery** quanh cùng một trạng thái, không đơn thuần giảm số trường trong class.

Sau bài học, bạn có thể:

- Phân biệt **dữ liệu gốc (source of truth)**, **giá trị dẫn xuất (derived value)**, **bản sao cache/projection** và **snapshot đã chốt**.
- Xác định khi nào có thể tính lại một giá trị từ đầu vào đầy đủ, quy tắc ổn định và đúng thời điểm.
- Nhận diện các rủi ro do lưu đồng thời nhiều đại lượng phụ thuộc nhau dưới dạng mutable.
- Chuyển các quy tắc tính toán về nơi sở hữu dữ liệu, giữ invariant và API cần thiết.
- Quyết định giữa **compute on demand**, memoization có invalidation, materialized view và snapshot lịch sử.
- Kiểm chứng kết quả, điểm biên, tính bất biến của đầu ra, lỗi và tương thích persistence trước/sau refactoring.

## 1. “Dữ liệu gốc” và “giá trị dẫn xuất” là khái niệm có ngữ cảnh

Dữ liệu gốc là dữ liệu mà **một mô hình hoặc ranh giới nghiệp vụ xem là có thẩm quyền**. Giá trị dẫn xuất là kết quả có thể được tính một cách xác định từ dữ liệu gốc và **các quy tắc tương ứng**, tại đúng thời điểm cần dùng.

Ví dụ, trong một **giỏ hàng đang chỉnh sửa**, hệ thống lưu đơn giá đã đưa vào giỏ, số lượng và giảm giá. Khi đó:

```text
itemsSubtotalCents = Σ(unitPriceCents × quantity)
amountDueCents      = max(0, itemsSubtotalCents - discountCents)
```

Hai giá trị này có thể là **dẫn xuất**: nếu mọi đầu vào, đơn vị và quy tắc tính còn đầy đủ, ta tính lại được từ giỏ hàng. Với ví dụ, chưa có thuế, phí vận chuyển, tỷ giá hoặc các điều chỉnh khác.

Nhưng ở thời điểm **đơn hàng được chốt**, hệ thống có thể phải lưu `finalizedAmountCents` là số tiền đã được chấp nhận theo báo giá khi đặt. Dù ban đầu số đó được **tính ra**, trong mô hình đơn hàng đã chốt nó có thể trở thành **dữ liệu gốc của hợp đồng lịch sử**. Tự tính lại bằng bảng giá hoặc chính sách giảm giá hiện hành có thể gây sai.

### Bốn loại cần nhận diện

| Loại | Câu hỏi nhận diện | Ví dụ | Cách quản lý thường phù hợp |
| --- | --- | --- | --- |
| **Dữ liệu gốc** | Đâu là giá trị được quyền thay đổi hoặc được chốt từ nguồn có thẩm quyền? | `quantity`, đơn giá tại thời điểm thêm vào giỏ | Lưu, validate và quản lý quyền sửa |
| **Giá trị dẫn xuất** | Có thể tính xác định từ dữ liệu gốc và quy tắc cùng phiên bản? | `subtotalCents` của giỏ | Tính khi cần hoặc cache có điều kiện |
| **Cache / projection** | Là bản sao để đọc nhanh, có thể xây lại từ nguồn thẩm quyền? | Tổng tiền hiển thị được materialize trong read model | Có owner cập nhật, invalidation/rebuild, định nghĩa độ trễ |
| **Snapshot đã chốt** | Là bằng chứng của một quyết định ở một thời điểm? | `finalizedAmountCents` trên đơn được xác nhận | Giữ bất biến hoặc thay bằng bản điều chỉnh có truy vết |

**Điểm then chốt:** một trường có thể là “dẫn xuất” ở màn hình giỏ hàng nhưng là “gốc” đối với biên nhận đã phát hành. Quyết định phụ thuộc vào **ngữ nghĩa và vòng đời**, không chỉ phép tính có tồn tại hay không.

## 2. Phép thử: giá trị có thực sự tính lại được không?

Trước khi xóa một trường tổng hợp, hãy trả lời:

| Câu hỏi | Nếu câu trả lời là “có” | Nếu câu trả lời là “không/chưa rõ” |
| --- | --- | --- |
| **Đủ đầu vào?** | Tất cả dữ liệu và đơn vị có sẵn trong cùng phạm vi | Có thể cần lưu snapshot, hoặc khôi phục nguồn còn thiếu |
| **Công thức xác định?** | Cùng đầu vào và cùng phiên bản quy tắc cho cùng kết quả | Giá trị phụ thuộc random, thời gian, cấu hình hoặc dữ liệu ngoài |
| **Chính sách được xác định theo phiên bản?** | Có thể tính bằng đúng rule đã dùng | Rule hiện tại có thể khác rule lúc chốt |
| **Đúng thời điểm?** | Tính lại cho cùng trạng thái/snapshot được hỏi | Trạng thái đã đổi, khiến kết quả khác lịch sử |
| **Có yêu cầu chính xác/đối soát?** | Recompute không làm mất bằng chứng giao dịch | Hợp đồng cần giữ số đã capture hoặc số đã phát hành |
| **Chi phí chấp nhận được?** | Tính on demand đủ nhanh | Có thể cần cache/projection với cơ chế đồng bộ |
| **Có một nguồn ghi rõ?** | Mọi cập nhật đi qua nơi sở hữu dữ liệu | Nhiều writer khiến cache, trường gốc và snapshot lệch nhau |
| **Có cách kiểm chứng?** | Test và contract xác nhận công thức, đơn vị, sai số | Chưa nên đổi mô hình chỉ dựa vào trực giác |

Một quy tắc thực hành: **nếu xóa trường X và tính lại từ các trường còn lại, hệ thống có luôn tái tạo được đúng ý nghĩa X tại thời điểm cần đọc không?** Nếu chưa chứng minh được, đừng gọi X là dữ liệu thừa.

### Dữ liệu “gốc” không nhất thiết là đầu vào nhập tay

Một giá từ hệ thống định giá ngoài có thể được **tính ở hệ thống khác**, nhưng là **giá đầu vào có thẩm quyền** của giỏ hàng đang phục vụ người dùng. Khi đó, tính lại đơn giá từ catalog hiện tại có thể không tương đương giá đã được giữ trong báo giá. “Nguồn sự thật” là một **hợp đồng về quyền sở hữu**, không phải nhãn “trường này nhập tay nên gốc”.

## 3. Các dấu hiệu Mutable Data khi dữ liệu gốc và dẫn xuất cùng được ghi

| Quan sát | Rủi ro thiết kế | Bằng chứng cần tìm |
| --- | --- | --- |
| `lines`, `subtotalCents`, `amountDueCents` đều có setter | Một caller có thể tạo trạng thái mâu thuẫn | Có nơi nào bỏ qua bước tính lại không? |
| Mỗi method sửa số lượng đều gọi `recalculateTotals()` | Thêm method mới dễ quên invalidation | Lịch sử bug, các đường mutation hiện có |
| Nhiều service tự tính `subtotal` với công thức giống nhau | **Duplicate Code** và có thể **Shotgun Surgery** | Công thức và điều kiện biên có cùng chính sách không? |
| Một view đọc sâu `cart.lines` và tự tính tổng | Có thể **Feature Envy** | Tổng có nên thuộc cart/domain policy không? |
| Một class giữ đầu vào, tổng tiền, giao hàng, gửi email | Có thể **Large Class** | Các nhóm trách nhiệm có thay đổi độc lập không? |
| Long Method vừa sửa số lượng vừa cập nhật tổng, cache, DB | Thứ tự và tác dụng phụ khó kiểm soát | Có thể tách phép tính thuần và I/O không? |
| Hai nơi đồng thời ghi cùng trường dẫn xuất | “Hai nguồn sự thật” cạnh tranh | Owner, version và transaction ở đâu? |

Không nên kết luận chỉ từ số lượng trường hoặc điểm complexity. Một giá trị dẫn xuất được lưu vì **hiệu năng hoặc truy vấn** vẫn có thể đúng nếu là cache có người sở hữu rõ và có thể kiểm chứng. Vấn đề nằm ở **bản sao dẫn xuất bị coi như nguồn độc lập và không có cơ chế duy trì nhất quán**.

## 4. Ca nghiên cứu: giỏ hàng đang chỉnh sửa lưu dư hai tổng tiền

Giả định giỏ hàng có:

- `lines`: mỗi dòng chứa `sku`, `quantity` nguyên dương và `unitPriceCents` nguyên không âm; mỗi SKU chỉ xuất hiện một lần.
- `discountCents`: khoản giảm giá cố định, nguyên không âm.
- `subtotalCents`: tổng `unitPriceCents × quantity`.
- `amountDueCents`: `max(0, subtotalCents - discountCents)`.

Chính sách **cho phép discount lớn hơn subtotal** nhưng amount due không âm; phần giảm giá chưa dùng không trở thành khoản tín dụng. Đây là **quy tắc minh họa** nhằm tránh lẫn với lỗi âm tiền; sản phẩm thật có thể cấm discount vượt subtotal hoặc có quy tắc khác. Ví dụ sử dụng số nguyên cents của một tiền tệ nhất định, chưa xử lý thuế, phí, hoàn tiền hoặc tràn số ở đầu vào cực lớn.

### 4.1. Mã trước refactoring: hai tổng được lưu như trạng thái mutable

```ts
type CartLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

function validateLine(line: CartLine): void {
  if (!line.sku.trim()
      || !Number.isSafeInteger(line.unitPriceCents)
      || line.unitPriceCents < 0
      || !Number.isSafeInteger(line.quantity)
      || line.quantity <= 0) {
    throw new Error("Invalid cart line");
  }
}

class CartDraft {
  private readonly lines: CartLine[] = [];
  private discountCents = 0;
  private subtotalCacheCents = 0;
  private amountDueCacheCents = 0;

  addLine(line: CartLine): void {
    validateLine(line);
    if (this.lines.some(item => item.sku === line.sku)) {
      throw new Error("Duplicate SKU");
    }
    this.lines.push({ ...line });
    this.refreshTotals();
  }

  changeQuantity(sku: string, quantity: number): void {
    const index = this.lines.findIndex(line => line.sku === sku);
    if (index < 0) throw new Error("SKU not found");
    const updated = { ...this.lines[index], quantity };
    validateLine(updated);
    this.lines[index] = updated;
    this.refreshTotals();
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
    this.refreshTotals();
  }

  subtotalCents(): number {
    return this.subtotalCacheCents;
  }

  amountDueCents(): number {
    return this.amountDueCacheCents;
  }

  private refreshTotals(): void {
    this.subtotalCacheCents = this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    this.amountDueCacheCents = Math.max(
      0, this.subtotalCacheCents - this.discountCents
    );
  }
}
```

Code trên **chưa cho thấy một bug đang xảy ra**: tất cả các method thay dữ liệu hiện có đều gọi `refreshTotals()`. Nhưng nó buộc người phát triển phải nhớ thêm một nghĩa vụ sau mỗi lần sửa dữ liệu gốc.

Giả sử tính năng mới thêm `removeLine` nhưng người sửa quên refresh:

```ts
// Ví dụ một thay đổi dễ gây bug nếu thêm vào bản cũ:
removeLine(sku: string): void {
  const index = this.lines.findIndex(line => line.sku === sku);
  if (index < 0) throw new Error("SKU not found");
  this.lines.splice(index, 1);
  // Quên refreshTotals(): totals vẫn phản ánh các dòng cũ.
}
```

Đoạn `removeLine` này **chỉ minh họa lỗi có thể đưa vào sau này**, không phải một phần của implementation đầy đủ ở trên. Một test chỉ gọi `addLine()` và `applyDiscountCents()` có thể vẫn xanh; test xóa dòng sẽ phát hiện trạng thái lệch.

### 4.2. Mối phụ thuộc giữa các trường

```mermaid
flowchart LR
    L["lines: unitPriceCents + quantity"] --> S["subtotalCents = sum(lines)"]
    D["discountCents"] --> A["amountDueCents"]
    S --> A
    A --> U["Checkout UI / quote preview"]
    S --> V["Cart summary"]
```

Sơ đồ cho thấy `subtotalCents` phụ thuộc `lines`; `amountDueCents` phụ thuộc `subtotalCents` và `discountCents`. Chúng là **các giá trị dẫn xuất**, không phải dữ liệu có quyền tự sửa riêng, trong phạm vi **giỏ chưa chốt**.

Nếu lưu tất cả dưới dạng mutable, ta phải bảo vệ hai quan hệ:

```text
subtotalCacheCents === Σ(line.unitPriceCents * line.quantity)
amountDueCacheCents === max(0, subtotalCacheCents - discountCents)
```

Khi càng nhiều đường cập nhật, càng nhiều nơi có thể phá hai bất biến này. Vấn đề rõ nhất không phải dùng cache mà là **cache chưa có lợi ích rõ ràng nhưng lại tăng nghĩa vụ đồng bộ**.

## 5. Sau refactoring: giữ đầu vào, tính giá trị dẫn xuất khi đọc

Một hướng đơn giản là chỉ lưu `lines` và `discountCents`. Các method tính tiền dựa trên **trạng thái hiện tại**. Đây là **phiên bản thay thế** cho `CartDraft` trong phần trước; không khai báo hai class trùng tên cùng scope.

```ts
class CartDraft {
  private readonly lines: CartLine[] = [];
  private discountCents = 0;

  addLine(line: CartLine): void {
    validateLine(line);
    if (this.lines.some(item => item.sku === line.sku)) {
      throw new Error("Duplicate SKU");
    }
    this.lines.push({ ...line });
  }

  changeQuantity(sku: string, quantity: number): void {
    const index = this.lines.findIndex(line => line.sku === sku);
    if (index < 0) throw new Error("SKU not found");
    const updated = { ...this.lines[index], quantity };
    validateLine(updated);
    this.lines[index] = updated;
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  amountDueCents(): number {
    return Math.max(0, this.subtotalCents() - this.discountCents);
  }

  snapshot(): {
    lines: CartLine[];
    discountCents: number;
    subtotalCents: number;
    amountDueCents: number;
  } {
    const subtotalCents = this.subtotalCents();
    return {
      lines: this.lines.map(line => ({ ...line })),
      discountCents: this.discountCents,
      subtotalCents,
      amountDueCents: Math.max(0, subtotalCents - this.discountCents)
    };
  }
}
```

### Điều gì đã thay đổi và điều gì không?

- `lines` và `discountCents` vẫn là **trạng thái do giỏ sở hữu**.
- `subtotalCents()` và `amountDueCents()` vẫn là API đọc như trước, nhưng không còn hai trường cache có thể lệch.
- Hai lệnh cập nhật dữ liệu không còn phải nhớ gọi `refreshTotals()`.
- `snapshot()` trả các giá trị dẫn xuất **tính tại cùng lần đọc** và sao chép các dòng có trường primitive; bên ngoài sửa object trả về không tự sửa giỏ.
- Cách validation, lỗi, công thức và chính sách clamp của các đường dùng hiện tại được giữ như ví dụ trước.

**Không phải cứ dùng getter là đúng:** nếu tính tổng hàng chục triệu dòng hàng với tần suất rất cao, tính lại mỗi lần có thể tốn kém. Khi đó, cache/materialization là ứng viên hợp lý, nhưng phải thiết kế **invalidation và owner**, thay vì bỏ quy tắc nhất quán.

### Rủi ro chưa giải quyết trong ví dụ

- `subtotalCents()` có thể vượt giới hạn số nguyên an toàn nếu số dòng/giá/số lượng quá lớn. Ví dụ chưa có constraint giới hạn tổng; hệ thống tiền thật cần kiểm tra hoặc dùng kiểu số phù hợp.
- Trong ví dụ các dòng chỉ chứa primitive và được sao chép khi thêm/snapshot; nếu dữ liệu chứa object con hoặc mảng mutable, cần bản sao/immutable strategy tương ứng.
- Không được dùng `snapshot()` của giỏ đang chỉnh sửa để khẳng định giao dịch đã được chốt. Chốt giá là một **chuyển đổi vòng đời và hợp đồng** khác.

## 6. Khi nào **không** nên tính lại: số tiền đã chốt là nguồn sự thật lịch sử

Suy luận “giá trị được tính bằng công thức nên luôn là dữ liệu dẫn xuất” là một lỗi thiết kế phổ biến. Hãy so sánh hai ngữ cảnh:

| Ngữ cảnh | Cần hiển thị gì? | Nguồn sự thật phù hợp |
| --- | --- | --- |
| Giỏ hàng đang sửa | Số tiền hiện tại theo các dòng hàng và discount hiện tại | `lines` + `discountCents` + quy tắc hiện hành của giỏ |
| Báo giá đã phát hành còn thời hạn | Giá đã được cam kết trong phạm vi báo giá | Snapshot giá và điều kiện của báo giá |
| Đơn hàng đã xác nhận | Số tiền được chấp nhận lúc đặt | `finalizedAmountCents` hoặc bản ghi giao dịch/snapshot có thẩm quyền |
| Thanh toán đã capture | Số tiền gateway thực tế xác nhận | Payment transaction/event đã ghi nhận |
| Số dư còn phải thu | Kết quả của các bút toán và thanh toán có hiệu lực | Ledger/reconciliation theo hợp đồng kế toán |

Giả sử giỏ trước khi đặt có hai dòng với `subtotal=2500` và `discount=300`, nên `amountDue=2200` cents. Sau đó bảng giá catalog tăng hoặc chính sách voucher đổi. Nếu đơn đã chốt 2200 cents, **không được tính lại biên nhận bằng cách đọc giá hiện tại** rồi bảo con số mới là “đúng” hơn.

### Mô hình snapshot minh họa

```ts
type FinalizedOrder = Readonly<{
  id: string;
  currency: "USD";
  finalizedAtEpochMs: number;
  finalizedAmountCents: number;
  pricingPolicyVersion: string;
}>;

function amountOnReceiptCents(order: FinalizedOrder): number {
  // Biên nhận dùng số tiền đã chốt của chính đơn hàng này.
  return order.finalizedAmountCents;
}
```

Đây là ví dụ **một đơn sử dụng USD**; không phải mọi tiền tệ đều có cents như USD. Mục đích của `finalizedAmountCents` là **giữ sự thật lịch sử**, không phải cache để tùy tiện tính lại hoặc ghi đè. Phiên bản policy giúp truy vết nhưng **chỉ biết version không đủ** nếu rule cũ hoặc nguồn dữ liệu ngoài không còn tái tạo được.

### Dữ liệu dẫn xuất ở thời điểm A có thể là dữ liệu gốc ở thời điểm B

```mermaid
flowchart LR
    A["Giỏ đang sửa: lines + discount"] --> B["Tính amountDue hiện tại"]
    B --> C["Khách xác nhận / chính sách chốt"]
    C --> D["Order finalized: số tiền đã chốt"]
    D --> E["Receipt / audit"]
    A --> F["Thay số lượng hoặc discount"]
    F --> B
```

Từ `A` tới `B`: số tiền dẫn xuất được tính lại khi dữ liệu gốc thay đổi. Sau `C`: số tiền trong `D` mang ý nghĩa **đã cam kết**. Trên dữ liệu đã chốt, việc cần điều chỉnh có thể là bút toán/refund/credit hoặc một sự kiện mới, **không âm thầm ghi đè số cũ**.

## 7. Cache, memoization và materialized view: vẫn được lưu giá trị dẫn xuất

Khi công thức tốn thời gian hoặc dữ liệu phải truy vấn liên tục, không phải cứ “derived” là tính lại trên mỗi lần đọc. Có ba lựa chọn phổ biến:

| Lựa chọn | Đặc điểm | Khi phù hợp | Rủi ro chính |
| --- | --- | --- | --- |
| **Compute on demand** | Không lưu giá trị dẫn xuất | Công thức rẻ, đầu vào sẵn, tần suất vừa phải | Tính lặp có thể tốn CPU |
| **Cache/memoization nội bộ** | Lưu kết quả cùng phiên bản đầu vào | Đọc nhiều, cập nhật ít, owner kiểm soát mutation | Quên invalidation → stale cache |
| **Persisted projection/materialized view** | Lưu kết quả phục vụ truy vấn ở storage | Tổng hợp lớn, báo cáo/read model | Độ trễ, replay, event ordering, chiến lược rebuild |

### 7.1. Cache phải có chìa khóa và quy tắc hết hạn

Nếu mỗi thay đổi `lines` hoặc `discountCents` đều đi qua một owner, có thể tăng `version` khi mutation thành công. Cache chỉ được dùng khi phiên bản cache trùng phiên bản giỏ:

```ts
type Totals = Readonly<{
  subtotalCents: number;
  amountDueCents: number;
}>;

class CartTotalsCache {
  private version = 0;
  private cached?: { version: number; totals: Totals };

  // Gọi sau khi thao tác thay đổi dữ liệu gốc hoàn tất thành công.
  invalidateAfterMutation(): void {
    this.version += 1;
    this.cached = undefined;
  }

  read(computeFromCurrentSource: () => Totals): Totals {
    if (this.cached?.version === this.version) {
      return this.cached.totals;
    }
    const totals = computeFromCurrentSource();
    this.cached = { version: this.version, totals };
    return totals;
  }
}
```

Đây là **mô hình minh họa ý tưởng invalidation**, không phải class được cắm trực tiếp vào `CartDraft` ở trên. Trong thiết kế thật, nơi sở hữu nguồn dữ liệu phải kiểm soát cả cache; nếu caller quên gọi `invalidateAfterMutation()`, vấn đề cũ sẽ quay lại. Dùng version token hiệu quả khi **không có đường mutate vượt ngoài owner**; không nên tạo một cache public để mọi caller phải tự đồng bộ.

Nếu một giá trị dẫn xuất phụ thuộc **tỷ giá, clock, policy version hoặc giá từ service ngoài**, version cache phải phản ánh cả các dependency đó, hoặc có TTL/invalidation và quy tắc stale thích hợp. Chỉ tăng version khi sửa giỏ sẽ không làm mới dữ liệu lấy từ nơi khác.

### 7.2. Materialized view là bản sao có quy tắc nhất quán

Trong kiến trúc đọc/ghi tách biệt, bảng `order_summary` có thể lưu tổng tiền để báo cáo. Khi dữ liệu gốc thay đổi, hệ thống cập nhật projection bằng transaction hoặc event; có thể có **eventual consistency**.

Cần xác định:

- **Nguồn có thẩm quyền:** event log, database giao dịch hay snapshot chốt?
- **Độ trễ chấp nhận:** người dùng có thể thấy kết quả chậm trong bao lâu?
- **Cơ chế cập nhật:** transaction, outbox, queue, change data capture?
- **Idempotency/order:** xử lý event trùng, đến muộn hoặc đảo thứ tự thế nào?
- **Khả năng rebuild:** có thể xây lại projection từ nguồn gốc không?
- **Theo dõi sai lệch:** có metric hoặc quá trình reconciliation không?

Việc cache bị stale là **rủi ro cần quản lý**, không chứng minh việc lưu cache vốn sai. Nhưng projection không nên trở thành **nguồn ghi độc lập** nếu hợp đồng chưa cho phép.

### 7.3. Nếu tính toán không còn “thuần” thì vấn đề khó hơn

Hàm `calculateTotal()` có gọi `Date.now()`, random, hệ thống tỷ giá hoặc database thì kết quả không còn chỉ phụ thuộc `lines` và `discountCents`. Để tái tạo, cần snapshot cả **dữ liệu ngoài, thời điểm và phiên bản policy**. Nếu không, việc xóa trường tổng và “tính lại bất cứ lúc nào” có thể tạo kết quả khác.

Một cách thiết kế thường hữu ích là truyền **dữ liệu đã lấy tại thời điểm đúng** vào phép tính thuần:

```ts
type PricingContext = Readonly<{
  policyVersion: string;
  shippingFeeCents: number;
}>;

function calculateQuotedAmountCents(
  subtotalCents: number,
  discountCents: number,
  context: PricingContext
): number {
  return Math.max(
    0,
    subtotalCents - discountCents + context.shippingFeeCents
  );
}
```

Trong ví dụ này `policyVersion` được giữ để truy vết; công thức không trực tiếp sử dụng nó. Trong hệ thống thật, một policy version có thể chọn **một thuật toán khác**. Không được coi việc thêm field phiên bản vào object đã tự chứng minh các công thức qua thời gian tương đương.

## 8. Test bảo vệ quan hệ gốc – dẫn xuất trước/sau refactoring

**Characterization test** ghi lại hành vi đang được xác nhận để so sánh khi đổi cấu trúc. Với trường hợp sửa một bug đồng bộ đã biết, cần ghi rõ đó là **thay đổi hành vi có chủ đích**, không đánh đồng với refactoring thuần.

Các test dùng **Vitest**; có thể chạy trên một trong hai phiên bản `CartDraft` ở phần 4 và 5, không khai báo cả hai cùng tên:

```ts
import { describe, expect, it } from "vitest";

describe("CartDraft derived totals", () => {
  it("tính tổng và số phải trả từ dữ liệu gốc", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
    cart.addLine({ sku: "B", unitPriceCents: 250, quantity: 2 });
    cart.applyDiscountCents(300);

    expect(cart.subtotalCents()).toBe(2500);
    expect(cart.amountDueCents()).toBe(2200);
  });

  it("đổi số lượng làm đổi cả hai đại lượng đúng cách", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
    cart.addLine({ sku: "B", unitPriceCents: 250, quantity: 2 });
    cart.applyDiscountCents(300);

    cart.changeQuantity("A", 3);
    expect(cart.subtotalCents()).toBe(3500);
    expect(cart.amountDueCents()).toBe(3200);
  });

  it("không làm tổng phải trả âm khi discount lớn", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 200, quantity: 1 });
    cart.applyDiscountCents(500);

    expect(cart.subtotalCents()).toBe(200);
    expect(cart.amountDueCents()).toBe(0);
  });

  it("đầu vào sai không được cập nhật trạng thái", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 400, quantity: 2 });

    expect(() => cart.changeQuantity("A", 0))
      .toThrow("Invalid cart line");
    expect(() => cart.applyDiscountCents(-1))
      .toThrow("Invalid discount");
    expect(() => cart.addLine({
      sku: "A", unitPriceCents: 10, quantity: 1
    })).toThrow("Duplicate SKU");

    expect(cart.subtotalCents()).toBe(800);
    expect(cart.amountDueCents()).toBe(800);
  });
});
```

Những test này kiểm tra **hợp đồng đã được chấp nhận** ở cả hai cách cài đặt. Khi có thêm đường xóa dòng hoặc sửa giá, test cần bao phủ đường mới để không vô tình tạo cache stale.

### 8.1. Test riêng cho snapshot ở phiên bản sau

```ts
it("snapshot không là đường sửa dữ liệu gốc của giỏ", () => {
  const cart = new CartDraft();
  cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
  const view = cart.snapshot();

  view.lines[0] = { sku: "A", unitPriceCents: 10, quantity: 1 };
  view.discountCents = 900;

  expect(cart.subtotalCents()).toBe(2000);
  expect(cart.amountDueCents()).toBe(2000);
});
```

Test này minh họa snapshot **sao chép lớp ngoài và các trường primitive**; với dữ liệu lồng nhau, cần thiết kế deep copy/immutable value. Không chạy test này trên class “trước” vì nó chưa có `snapshot()`; đó là test cho **API mới**.

### 8.2. Test chống tính lại số tiền đã chốt

```ts
it("biên nhận giữ số tiền đã chốt, không tính theo giỏ hiện tại", () => {
  const finalized: FinalizedOrder = {
    id: "O-1",
    currency: "USD",
    finalizedAtEpochMs: 1750000000000,
    finalizedAmountCents: 2200,
    pricingPolicyVersion: "2025-A"
  };

  const editedCart = new CartDraft();
  editedCart.addLine({
    sku: "A", unitPriceCents: 1500, quantity: 2
  });

  expect(editedCart.amountDueCents()).toBe(3000);
  expect(amountOnReceiptCents(finalized)).toBe(2200);
});
```

Ví dụ không có quan hệ thật giữa giỏ mới và đơn đã chốt; test nhấn mạnh **nguồn hiển thị cho receipt là finalized record**, không phải giá tính theo dữ liệu hiện tại. Trong hệ thống thật, cần thêm test API/database/event, quy tắc đóng băng đơn và các khoản điều chỉnh hợp lệ.

### 8.3. Test quan hệ bất biến thay vì chỉ kiểm tra ví dụ đơn lẻ

Có thể bổ sung property-based test với dữ liệu hợp lệ hoặc vòng test có seed cố định để xác nhận:

```text
subtotalCents(cart) == sum(line.unitPriceCents * line.quantity)
amountDueCents(cart) == max(0, subtotalCents(cart) - discountCents(cart))
amountDueCents(cart) >= 0
```

Đây là **quan hệ cần test trong phạm vi số học cho phép**, không phải khẩu hiệu áp dụng cho mọi tiền tệ. Nếu dùng `number` của JavaScript và dữ liệu cực lớn, phép cộng có thể mất chính xác; muốn giữ invariant thực tế cần ràng buộc giới hạn hoặc đổi kiểu tiền phù hợp.

## 9. Chú ý dữ liệu mutable rò khỏi ranh giới sở hữu

Ngay cả khi không lưu tổng dẫn xuất, một reference mutable bị lộ cũng có thể tạo vấn đề:

```ts
class UnsafeCart {
  readonly lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }> = [];
}

const cart = new UnsafeCart();
cart.lines.push({ unitPriceCents: 100, quantity: 1 });
cart.lines[0].quantity = -10; // Vượt qua validation nếu caller được phép sửa.
```

`readonly` trên **thuộc tính mảng** trong TypeScript chỉ ngăn gán lại chính thuộc tính, không ngăn `push()` hoặc sửa phần tử. `ReadonlyArray<T>` giúp chặn một số mutation lúc type-check, nhưng không tự deep-freeze object ở runtime. Vì vậy cần chọn một trong các cách:

- Trạng thái private/được đóng gói, mọi sửa đổi đi qua method có nghĩa vụ giữ bất biến.
- Record/value bất biến và hàm thuần trả trạng thái mới có validation.
- Snapshot/bản sao khi cần trả dữ liệu cho caller hoặc mapper.
- Đồng bộ transaction/version tại storage nếu có nhiều writer đồng thời.

Nếu hai module đều tự cập nhật `discountCents` và `amountDueCents`, chỉ việc thêm `getAmountDue()` không giải quyết vấn đề **nhiều nguồn ghi**.

## 10. Persistence: không phải cứ dẫn xuất là xóa cột DB ngay

Đổi từ cache nội bộ sang tính khi đọc **không nhất thiết** phải xóa cột `subtotal_cents` hoặc `amount_due_cents` khỏi database. Trong dự án thực tế, cần phân biệt:

| Trường hợp | Cách tiếp cận | Cần kiểm chứng |
| --- | --- | --- |
| DTO cũ có các trường tổng để phục vụ UI | Mapper tính từ domain state để trả contract cũ | Payload JSON và cách xử lý `null`/missing field |
| Bảng DB có cột tổng dẫn xuất phục vụ truy vấn | Có thể giữ như persisted projection | Owner cập nhật, transaction, cơ chế rebuild |
| Đơn hàng đã chốt có `finalized_amount` | Giữ như snapshot có thẩm quyền | Không ghi đè khi catalog/policy hiện hành thay đổi |
| Một cache cũ không còn caller | Có thể bỏ sau kiểm kê | Public API, report/BI/job ngoài repo |
| Data migration từ schema cũ | Có thể dùng expand–migrate–contract tùy khả năng tương thích | Dữ liệu cũ, client version, rollback |
| Event payload yêu cầu giá trị tổng | Tính/đóng băng tại đúng thời điểm phát event | Semantic versioning, contract test, xử lý trùng event |

### Vấn đề đồng thời: nhiều writer có thể phá bất biến dù domain method đúng

Giả sử hai request cùng đọc một giỏ, một request đổi số lượng còn request kia áp giảm giá. Mỗi request tính đúng tổng từ **snapshot riêng**, nhưng nếu hai bản ghi DB được ghi đè không kiểm soát, kết quả cuối có thể mất cập nhật (*lost update*). Compute on demand giải quyết **đồng bộ các trường dẫn xuất trong một instance**, không tự đảm bảo transaction giữa nhiều writer.

Nếu cần, đánh giá optimistic locking/version check, transaction isolation, atomic update hoặc event sourcing theo hệ thống thực tế. Test concurrency/integration là phần bổ sung cho unit test, không phải điều tự suy ra khi viết getter thuần.

## 11. Những lựa chọn sai thường gặp

### 11.1. Xóa mọi trường tính được, kể cả giá đã chốt

Một developer nhìn `finalizedAmountCents` và cho rằng “có thể tính lại từ lines” nên xóa khỏi đơn đã xác nhận. Nếu giá, thuế, voucher, tỷ giá hoặc chính sách thay đổi sau khi chốt, biên nhận có thể đổi. **Cần phân biệt snapshot hợp đồng với cache** trước khi xóa.

### 11.2. Giữ tổng dẫn xuất public để “đỡ tính”

```ts
type MutableCart = {
  lines: CartLine[];
  subtotalCents: number;
  amountDueCents: number;
};
```

Đây là cấu trúc có thể hợp lệ như **DTO snapshot**, nhưng nguy hiểm nếu các caller được phép sửa độc lập ba trường rồi tin rằng chúng nhất quán. Phải có owner và quy tắc cập nhật rõ hoặc chuyển sang API chỉ đọc.

### 11.3. Cache ở một nơi, mutation ở nơi khác

Mọi đường `addItem` gọi invalidation nhưng một cron hoặc mapper cập nhật trực tiếp dữ liệu gốc trong DB. Cache vẫn cũ. Kiểm kê **tất cả writer**, kể cả admin tool, migration, worker, event consumer và logic ngoài ứng dụng chính.

### 11.4. Tính lại bằng quy tắc hiện tại cho dữ liệu lịch sử

Đọc danh sách line cũ nhưng dùng bảng giá hiện tại sẽ thay đổi lịch sử. Muốn tái dựng phải biết **giá đã chốt, version chính sách, đầu vào ngoài và thời điểm áp dụng**. Ngay cả khi có thể tái dựng, bản ghi đã chốt có thể vẫn cần lưu để đối soát pháp lý/nghiệp vụ theo hợp đồng.

### 11.5. Coi mọi giá trị bị cache là “hai nguồn sự thật” cần xóa

Cache có thể cần thiết vì hiệu năng hoặc tích hợp; điều cần loại bỏ là **hai nguồn ghi độc lập thiếu cơ chế nhất quán**. Cache với version, invalidation, TTL, rebuild và người sở hữu rõ không nhất thiết là smell.

### 11.6. Đổi thứ tự tính toán hoặc thời điểm lấy dữ liệu khi refactor

Nếu hàm cũ lấy tỷ giá một lần rồi tính tổng, bản mới gọi tỷ giá cho từng dòng, kết quả và số lần I/O có thể thay đổi. Nếu trước kia tính theo snapshot tại checkout, giờ lại tính theo thời điểm hiển thị, có thể sai nghĩa nghiệp vụ. Việc “chỉ bỏ cột cache” không miễn kiểm tra side effect hoặc thời điểm đọc.

### 11.7. Trừu tượng hóa quá mức chỉ vì nhiều trường liên quan

Một `CartEverythingService` giữ cả input, cache, phát event, cập nhật DB, giá lịch sử và payment gateway có thể làm **Large Class** thay thế cho Mutable Data. Đặt công thức/validation ở nơi sở hữu dữ liệu, giữ điều phối I/O và hợp đồng liên hệ thống ở ranh giới phù hợp.

## 12. Quy trình quyết định có nên lưu hay tính lại

```mermaid
flowchart TD
    A["Thấy giá trị được lưu và có thể tính bằng công thức"] --> B["Xác định ý nghĩa và thời điểm"]
    B --> C{"Là snapshot/giá trị đã chốt?"}
    C -- "Có" --> D["Giữ theo hợp đồng lịch sử và audit"]
    C -- "Không" --> E["Kiểm tra đủ input + policy version"]
    E --> F{"Tính lại chính xác và hợp lệ?"}
    F -- "Không/chưa rõ" --> G["Điều tra dependency hoặc giữ snapshot"]
    F -- "Có" --> H["Đánh giá chi phí tính"]
    H --> I{"Tính on demand đủ tốt?"}
    I -- "Có" --> J["Chỉ giữ nguồn gốc, tính khi đọc"]
    I -- "Không" --> K["Cache/projection có owner và invalidation"]
    J --> L["Test invariant, API, persistence"]
    K --> L
    D --> L
    G --> L
```

### Bước 1 — Lập bản đồ trạng thái

Liệt kê trường gốc, trường dẫn xuất, snapshot, cache, nơi ghi/đọc và nguồn ngoài. Không dựa vào tên: một trường `total` có thể là amount due hiện tại hoặc số đã capture.

### Bước 2 — Viết công thức và liệt kê dependency

Ví dụ `subtotal = sum(lines)`; `amountDue = max(0, subtotal - discount)`. Ghi cả thời điểm, loại tiền, chính sách làm tròn, bản giá và các dữ liệu ngoài nếu có. Nếu hai nơi có công thức khác nhau, xác nhận đây là **quy tắc độc lập hay bug cập nhật thiếu**.

### Bước 3 — Phát biểu invariant và chủ sở hữu

Ai được thay `lines`? Ai quyết định `discountCents`? Có được sửa số tiền trên biên nhận không? Dữ liệu dẫn xuất chỉ ổn định khi một owner quản lý **mutation và quy tắc tính**.

### Bước 4 — Test baseline theo đường sử dụng

Test thêm dòng, đổi số lượng, áp discount, kiểm tra lỗi không làm đổi dữ liệu, payload API và snapshot chốt. Với giá trị cache, test invalidation theo mọi đường mutate; với giá đã chốt, test không bị ảnh hưởng bởi policy mới.

### Bước 5 — Refactor một bước nhỏ

Với giá trị dẫn xuất rẻ: thay stored field bằng phép tính trên dữ liệu gốc, giữ chữ ký method đọc hoặc mapper ở biên. Với cache cần thiết: xác định version/invalidation/owner; không để caller tự sửa kết quả.

### Bước 6 — Kiểm tra persistence và tính đồng thời

Đối chiếu schema/DTO/event với consumer; thêm integration test khi ORM, transaction, eventual consistency hoặc query báo cáo phụ thuộc trường dẫn xuất. Không tự xóa cột hoặc thay đường tính giá lịch sử.

### Bước 7 — Đánh giá rủi ro và chi phí sau refactor

Hỏi: một thay đổi `quantity` có còn bắt sửa ba trường và nhiều service không? Có thể tạo trạng thái mâu thuẫn từ API hợp lệ không? Tần suất đọc đã làm tăng CPU đáng kể chưa? Giá đã chốt có được giữ đúng không? Thành công là **ít nguồn sự thật, đúng ngữ nghĩa và chi phí bảo trì thấp hơn**, không phải ít field bằng mọi giá.

## 13. Chỉ số và bằng chứng để ưu tiên

| Tín hiệu | Giúp xem xét | Không chứng minh |
| --- | --- | --- |
| Số trường dẫn xuất mutable trong một domain object | Nơi dễ xảy ra cập nhật lệch | Mọi trường đều phải xóa |
| Số method phải gọi `refreshTotals` | Chi phí đồng bộ khi thêm mutation | Cache luôn có hại |
| Số bug tổng tiền không khớp line | Bằng chứng nhất quán bị phá | Chỉ do cache, có thể do policy hoặc dữ liệu ngoài |
| Số writer trực tiếp sửa state | Coupling và nguy cơ bypass invariant | Mọi writer đều không hợp lệ, có thể là mapper được kiểm soát |
| Thời gian tính on demand | Quyết định có cần cache hay projection | Tăng CPU đồng nghĩa phải lưu mọi giá trị |
| Cache hit/miss, staleness, rebuild time | Vận hành cơ chế lưu dẫn xuất | Cache đúng mọi thời điểm |
| Số PR phải sửa nhiều nơi khi đổi công thức | Shotgun Surgery/Duplicate Code | Các thay đổi cùng cú pháp có cùng nghiệp vụ |
| Số test hợp đồng cho snapshot lịch sử | Mức bảo vệ giá trị đã chốt | Toàn bộ yêu cầu kiểm toán được đáp ứng |

Đừng dùng một ngưỡng cố định như “hơn hai giá trị dẫn xuất là smell”. Hãy ưu tiên **dữ liệu quan trọng, thay đổi thường xuyên, có nhiều đường ghi và đã từng gây sai lệch**, đồng thời đánh giá chi phí tính lại.

## 14. Bài tập thực hành

### Bài tập A — Dữ liệu gốc và dẫn xuất trong giỏ hàng

Một giỏ lưu `lines`, `discountCents`, `subtotalCents`, `amountDueCents`. Form sửa `quantity` nhưng có nhánh quên cập nhật hai tổng. Bạn sẽ chọn nguồn sự thật nào, thay đổi API gì và test ra sao?

*Gợi ý:* Với giỏ chưa chốt, dùng các dòng hàng và discount làm đầu vào; tính tổng từ trạng thái đang có. Test thêm/sửa số lượng, giảm giá lớn, lỗi input, và kiểm tra không lộ reference mutable.

### Bài tập B — Giá đã thanh toán khác báo giá hiện tại

Đơn đã capture **2200 cents**. Ngày sau catalog tăng giá và hàm tính giỏ trả **3000 cents**. Có nên viết lại số tiền trên biên nhận thành 3000 để “đồng bộ” không?

*Gợi ý:* Không. `capturedAmount` hoặc `finalizedAmount` là bằng chứng của giao dịch/hợp đồng cũ. Phải phân biệt tính lại báo giá với điều chỉnh thanh toán có truy vết.

### Bài tập C — Cache phụ thuộc vào biến ngoài

Ứng dụng cache `estimatedDeliveryFee` dựa trên `weightGrams` và một bảng phí do service ngoài cập nhật hàng ngày. Cache chỉ bị xóa khi đổi weight. Tại sao có thể sai, nên quản lý dependency thế nào?

*Gợi ý:* Kết quả còn phụ thuộc version bảng phí hoặc thời điểm áp dụng. Cần cache key/invalidation hoặc TTL theo hợp đồng và xác định ai là nguồn có thẩm quyền; với báo giá đã chốt phải giữ snapshot phí.

### Bài tập D — “Readonly” mà vẫn sửa được

Một class khai báo `readonly lines: CartLine[]` và trả `this.lines` qua getter. Controller gọi `push` hoặc sửa `quantity` trực tiếp. Điều này có thể phá invariant gì?

*Gợi ý:* `readonly` không tự làm mảng bất biến. Giữ mutation qua API của owner; dùng copy/immutable representation khi trả dữ liệu và test rằng caller không thay được trạng thái gốc.

### Bài tập E — Hai request cùng cập nhật giỏ

Request A tăng số lượng, request B áp discount trên cùng một giỏ. Mỗi request tính đúng số tiền trong instance của nó nhưng DB cuối cùng mất thay đổi của A. Việc bỏ field `subtotalCents` có sửa được không?

*Gợi ý:* Không. Đây là vấn đề concurrency/lost update tại nơi lưu trữ; cần transaction/version check/atomic update và integration test phù hợp.

### Bài tập F — Có nên xóa cột tổng tiền?

Một bảng báo cáo lưu `dailyRevenueCents` tính từ hàng triệu giao dịch. Tính lại mỗi lần truy vấn rất chậm, dữ liệu chấp nhận trễ tối đa 5 phút. Có nên xóa bảng tổng hợp chỉ vì nó dẫn xuất?

*Gợi ý:* Không nhất thiết. Đây có thể là materialized projection phù hợp. Cần chủ sở hữu nguồn, độ trễ, cập nhật idempotent, cách rebuild, kiểm tra sai lệch và metric staleness.

### Mẫu ghi chú quyết định cho một trường

```text
Trường:                 amountDueCents
Ngữ cảnh:               CartDraft đang chỉnh sửa
Ý nghĩa:                Số tiền hiện tại phải thanh toán của giỏ
Nguồn gốc:              lines + discountCents
Công thức:              max(0, subtotal - discount)
Đơn vị:                 USD cents, số nguyên trong ví dụ
Thời điểm:              Tại lần đọc giỏ hiện tại
Writer của dữ liệu gốc: CartDraft.addLine/changeQuantity/applyDiscount
Khả năng tái tạo:       Có, khi đầu vào và policy đầy đủ
Chi phí tính:           Cần đo theo quy mô thực tế
Quyết định:             Tính on demand; không lưu mutable cache
Hợp đồng cần giữ:       API đọc, kết quả, lỗi, snapshot mapper
Phản ví dụ:             finalizedAmountCents của đơn đã chốt
Test:                   Add/change/discount/error, historical receipt
Rủi ro còn lại:         Overflow, policy ngoài, transaction nhiều writer
```

## Ghi nhớ

**Phân biệt dữ liệu gốc với giá trị dẫn xuất theo ý nghĩa, thời điểm và quyền sở hữu.** Với đối tượng đang chỉnh sửa, nếu một giá trị có thể tính xác định từ dữ liệu gốc và quy tắc đầy đủ, hãy ưu tiên **một nguồn sự thật** và tính khi đọc; dùng cache khi hiệu năng thật sự cần, nhưng phải có owner, invalidation và test. Với **giá đã chốt, số tiền giao dịch hoặc snapshot lịch sử**, đừng xóa hay tính lại bằng chính sách hiện hành chỉ vì có công thức. Kiểm chứng bằng **caller, invariant, test, chỉ số, phiên bản rule và hợp đồng persistence**, tránh cho các giá trị mutable phụ thuộc nhau bị cập nhật riêng. Refactoring tốt làm giảm trạng thái có thể mâu thuẫn **mà vẫn giữ được sự thật nghiệp vụ và hành vi quan sát được**.
