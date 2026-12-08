# Nhận diện một thay đổi phải sửa nhiều nơi (Shotgun Surgery)

Sản phẩm quyết định tăng ngưỡng miễn phí vận chuyển từ **500.000đ lên 600.000đ**. Thay đổi chỉ là một quy tắc nghiệp vụ, nhưng nhóm phát triển phải sửa hàm ước tính phí ở trang giỏ hàng, nhánh xác nhận đơn, email thông báo, màn hình hỗ trợ khách và báo cáo vận hành. Hai nơi bị bỏ sót vẫn tính theo ngưỡng cũ. Sau khi triển khai, khách nhìn thấy một phí ở checkout, nhưng nhân viên hỗ trợ lại giải thích bằng một mức khác.

Đây là tín hiệu đặc trưng của **Shotgun Surgery** (*thay đổi phân tán*): **một lý do thay đổi duy nhất** kéo theo **những chỉnh sửa nhỏ ở nhiều vị trí không nên cùng biết chi tiết ấy**. Vấn đề không phải “sửa năm file là sai”. Nếu thay đổi một API công khai, ta có thể phải sửa implementation, migration, tài liệu và nhiều test một cách hoàn toàn hợp lý. Cần tìm **tri thức nào đang bị nhân bản và tại sao nhiều nơi phải cùng sửa**.

Bài **“Nhận diện một thay đổi phải sửa nhiều nơi (Shotgun Surgery)”** thuộc chương **Thay đổi phân tán**, mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để đánh giá rủi ro về trách nhiệm và khả năng bảo trì, sau đó dùng ngữ cảnh, test và chỉ số để chọn refactoring phù hợp thay vì sửa máy móc.

**Kết quả học tập:** bạn có thể nhận ra thay đổi phân tán qua lịch sử sửa mã và đường phụ thuộc; phân biệt nó với một thay đổi nhiều lớp có chủ đích; lập bản đồ **một quy tắc → những nơi sử dụng**; viết test bắt lỗi thiếu đồng bộ; xác định nơi sở hữu quy tắc; và lập kế hoạch gom logic mà không làm sai giá đã chốt, lịch sử đơn hàng hoặc hợp đồng API.

## 1. Shotgun Surgery là gì?

Một code smell thuộc loại Shotgun Surgery xuất hiện khi **mỗi lần một khái niệm thay đổi**, người bảo trì phải tìm và sửa **nhiều mảnh logic liên quan ở những class, module hoặc tầng khác nhau**. Mỗi vị trí có thể chỉ sửa một hai dòng, nhưng tác động cộng lại tạo nguy cơ:

- **Bỏ sót:** một đường xử lý tiếp tục dùng quy tắc cũ.
- **Không nhất quán:** các màn hình, kênh hoặc tiến trình xử lý cùng một khái niệm theo các cách khác nhau.
- **Chi phí xác minh lớn:** muốn sửa một rule phải hiểu nhiều caller, trạng thái và test.
- **Khó review:** những chỉnh sửa nhỏ rải khắp codebase khiến người review khó bảo đảm tất cả cùng thuộc một lý do thay đổi.
- **Lan truyền dependency:** module ở rìa hệ thống phải biết chi tiết nghiệp vụ mà lẽ ra nó chỉ cần kết quả đã được xác định.

### Định nghĩa thực dụng

Không hỏi “có bao nhiêu file thay đổi?” trước tiên. Hãy hỏi:

> **Nếu chỉ thay đổi một quyết định nghiệp vụ, tại sao nhiều nơi đang cần sửa cùng tri thức hoặc cùng công thức?**

Đây là câu hỏi về **phân bố trách nhiệm**, không chỉ về khối lượng diff.

### Một ví dụ ngắn

```ts
// checkout.ts
const free = afterDiscountVnd >= 500_000;

// email-preview.ts
const free = orderValueVnd >= 500_000;

// support-helper.ts
const free = netAmountVnd >= 500_000;
```

Ba biến tên khác nhau nhưng đều có thể đang mã hóa **cùng một quy tắc**. Nếu nghiệp vụ thực sự giống nhau, việc đổi ngưỡng đòi sửa cả ba nơi là dấu hiệu đáng điều tra. Tuy nhiên, nếu email hiển thị **phí đã thu trong quá khứ** còn checkout tính **phí hiện hành**, việc ép cả ba dùng một hằng số hiện tại cũng có thể **làm sai nghiệp vụ**. Phải kiểm tra ý nghĩa dữ liệu trước khi gom.

## 2. Phân biệt Shotgun Surgery với các smell gần nhau

| Khái niệm | Hình ảnh điển hình | Câu hỏi phân biệt |
| --- | --- | --- |
| **Shotgun Surgery** | Một lý do thay đổi khiến **nhiều module** phải sửa. | “Một policy đổi thì những nơi nào phải đồng loạt sửa?” |
| **Divergent Change** | **Một module/class** thường xuyên bị sửa vì nhiều lý do không liên quan. | “Class này có quá nhiều trách nhiệm khác nhau không?” |
| **Duplicate Code** | Hai hoặc nhiều đoạn triển khai giống/na ná nhau. | “Đây có phải cùng tri thức và cùng lý do thay đổi không?” |
| **Feature Envy** | Một method chủ yếu dùng dữ liệu và quy tắc của object khác. | “Hành vi đang ở sai owner nào?” |
| **Message Chains** | Caller phải đi sâu vào nhiều quan hệ object. | “Đổi cấu trúc nội bộ có buộc nhiều caller sửa đường truy cập không?” |
| **Large Class** | Một class gom quá nhiều state/hành vi. | “Có nên tách trách nhiệm thay vì tiếp tục dồn vào một chỗ?” |
| **Speculative Generality** | Tạo abstraction sớm cho những biến thể chưa tồn tại. | “Có đang xây framework rộng chỉ để chữa vài lần sửa lặp?” |

**Shotgun Surgery và Divergent Change có thể cùng xuất hiện**: một service khổng lồ vừa phải đổi vì thuế, vì địa chỉ, vì giao hàng; đồng thời một quy tắc giao hàng còn bị sao chép ở nhiều service khác. Refactor phải xét **cả nơi tập trung sai lẫn nơi phân tán sai**, không chỉ chọn một nhãn.

**Duplicate Code không đồng nhất với Shotgun Surgery.** Hai đoạn `formatMoney` dùng chung một thuật toán có thể nên chia sẻ, nhưng hai phép tính trông giống nhau mà thuộc hai **chính sách độc lập** có thể cố ý khác về sau. Ngược lại, cùng một rule có thể được diễn đạt bằng công thức khác, tên biến khác và không bị bộ dò duplicate phát hiện.

## 3. Dấu hiệu quan sát trong công việc hằng ngày

Những câu nói sau thường là tín hiệu:

1. “Mỗi lần đổi mức phí, nhớ sửa cả checkout, mobile API, report và email.”
2. “Chỗ này đã sửa đúng rồi, nhưng batch job ban đêm còn ngưỡng cũ.”
3. “Cần một checklist thủ công liệt kê các file phải chỉnh cho **cùng một rule**.”
4. “Một PR sửa policy có vài dòng thay đổi trong sáu controller/service không liên quan.”
5. “Các test của từng module đều xanh, nhưng dữ liệu hiển thị giữa hai luồng lại khác nhau.”
6. “Đổi tên một concept hay cấu trúc nội bộ làm nhiều consumer phải thay path và điều kiện.”
7. “Để thêm một trạng thái mới, mọi nơi có `switch` riêng đều cần thêm case giống nhau.”
8. “Tác giả của một thay đổi chỉ biết một đường chạy; các consumer còn lại được phát hiện sau khi có lỗi.”

Không phải bằng chứng nào cũng đủ một mình. Ví dụ, một thay đổi enum public có thể **cần** cập nhật các adapter khác nhau. Điều cần tìm là **sự nhân bản một quyết định vốn có một owner**, chứ không phải mọi nơi phải phản ứng với một contract mới.

### Dấu hiệu ở mức code

| Mẫu code | Rủi ro cần xem | Điều có thể hợp lý |
| --- | --- | --- |
| Cùng một ngưỡng số tiền được hardcode nhiều nơi | Quy tắc thay đổi phân tán, dễ bỏ sót. | Test fixture lịch sử cần giữ giá trị cũ. |
| Nhiều `if (order.status === ...)` mô tả cùng quyền chuyển trạng thái | Logic domain bị rải. | UI chỉ hiển thị trạng thái, không tự quyết định chuyển trạng thái. |
| Nhiều `switch` trên một enum cho **cùng quyết định** | Thêm loại mới phải sửa mọi chỗ. | Các projection/adapter khác nhau có thể cần mapping độc lập. |
| Nhiều module tự đọc nested state để tính cùng fact | Cấu trúc và rule bị lộ tới consumer. | Adapter DTO cần đọc schema bên ngoài. |
| Các service tự triển khai cùng công thức thuế/phí | Có thể cần policy/domain service. | Thuế/phí áp dụng theo thẩm quyền và thời điểm khác nhau. |
| Sửa một field dẫn tới cập nhật nhiều lớp DTO, persistence, API và test | Có blast radius lớn. | Đó có thể là thay đổi contract có chủ đích, không phải smell. |

## 4. Đừng nhầm một diff lớn với một thay đổi phân tán có hại

Hãy so sánh hai tình huống:

**Tình huống A — đáng nghi:** tăng ngưỡng phí giao hàng và phải thay biểu thức `>= 500_000` thành `>= 600_000` trong ba hàm tính giá độc lập. Tất cả cùng quyết định **phí hiện hành cho đơn ở thời điểm checkout**.

**Tình huống B — hợp lý:** thay đổi tên trường public `shippingFeeVnd` thành `deliveryFeeVnd` qua backend, OpenAPI schema, mobile client, migration dữ liệu và tests. Các file được chỉnh vì **một hợp đồng trải qua các lớp khác nhau**, chứ không nhất thiết vì một công thức bị sao chép.

| Câu hỏi | A | B |
| --- | --- | --- |
| Nhiều nơi đang tự **quyết định cùng một việc**? | Có khả năng cao. | Chưa chắc; nhiều nơi có thể chỉ chuyển đổi hợp đồng. |
| Có một nơi tự nhiên sở hữu logic? | Có: chính sách phí. | Có thể là schema/API owner, nhưng các lớp còn nhiệm vụ riêng. |
| Có thể giảm số nơi chứa cùng rule? | Thường có. | Không nhất thiết giảm số file khi contract đổi. |
| Xóa mọi chỉnh sửa liên tầng có đúng không? | Không liên quan. | Thường không; consumer phải cập nhật hợp đồng. |

**Quy tắc review:** cần xác định **mảnh logic nào trùng về trách nhiệm**, không dùng số file changed hay số dòng changed làm phán quyết.

## 5. Ca xuyên suốt: thay đổi ngưỡng miễn phí giao hàng

Giả sử một cửa hàng có quy tắc áp dụng **khi xác nhận đơn mới**:

1. Đơn vị tiền là số nguyên **VND**. Số tiền tính phí là `amountAfterDiscountVnd`.
2. Nếu tiền sau giảm giá **từ ngưỡng** trở lên, phí giao hàng là **0đ**.
3. Nếu chưa đạt ngưỡng: vùng `city` thu **25.000đ**, vùng `remote` thu **45.000đ**.
4. Quy tắc đang dùng có ngưỡng **500.000đ** (phiên bản `ship-v1`); sản phẩm muốn nâng lên **600.000đ** (phiên bản `ship-v2`) cho **đơn xác nhận mới**.
5. Giá giao hàng đã chốt trên đơn cũ **phải được giữ nguyên** khi in lại hóa đơn hoặc hỗ trợ khách hàng. Đổi chính sách hiện hành không hồi tố đơn đã chốt.
6. Đầu vào đã được validate tại boundary: tiền là số nguyên không âm, nằm trong miền `Number.isSafeInteger`; khu vực và phiên bản chính sách hợp lệ. Ví dụ không triển khai toàn bộ validation, tax hoặc bảng giá vận chuyển thực tế.

**Quan trọng:** có **hai nhiệm vụ khác nhau**: *tính phí mới* theo chính sách được chọn tại checkout, và *đọc phí đã thu* từ dữ liệu đơn hàng. Nếu gom cả hai thành “hàm tính phí từ cấu hình mới nhất”, ta có thể sửa một smell nhưng tạo lỗi lịch sử.

### 5.1. Kiểu dữ liệu giả định

```ts
type DeliveryZone = "city" | "remote";

type CheckoutFacts = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

type CheckoutQuote = Readonly<{
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

type ConfirmedOrder = Readonly<{
  id: string;
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number; // Phí đã chốt, không phải phí mới ước tính.
  totalVnd: number;
  shippingPolicyVersion: string;
}>;
```

Mỗi snippet trong phần **trước** và **sau** là một phương án thiết kế để so sánh. Các class/hàm có tên tương tự không được sao chép tất cả vào cùng một file mà không tổ chức lại export/import.

## 6. Trước refactoring: một quyết định nằm rải ở nhiều nơi

### 6.1. Checkout ước tính cho giỏ hàng

```ts
// checkout-estimate.ts
export function estimateShippingVnd(facts: CheckoutFacts): number {
  if (facts.amountAfterDiscountVnd >= 500_000) return 0;
  return facts.zone === "city" ? 25_000 : 45_000;
}
```

### 6.2. Xác nhận đơn và ghi số tiền phải thanh toán

```ts
// confirm-order.ts
export function confirmOrderBefore(
  id: string,
  facts: CheckoutFacts
): ConfirmedOrder {
  const shippingFeeVnd = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;

  return {
    id,
    amountAfterDiscountVnd: facts.amountAfterDiscountVnd,
    shippingFeeVnd,
    totalVnd: facts.amountAfterDiscountVnd + shippingFeeVnd,
    shippingPolicyVersion: "ship-v1",
  };
}
```

### 6.3. Hỗ trợ khách hàng tự tính lại “để giải thích phí”

```ts
// support-explanation.ts
export function explainShippingBefore(
  facts: CheckoutFacts
): string {
  const fee = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;
  return "Phí giao hàng: " + fee + " VND";
}
```

### 6.4. Email receipt lại làm một phép tính nữa

```ts
// receipt-email.ts
export function receiptFeeLineBefore(facts: CheckoutFacts): string {
  const fee = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;
  return "Shipping fee: " + fee + " VND";
}
```

Các phần trên có **bốn điểm tự quyết định phí**. Bề ngoài mỗi hàm đều đơn giản và có thể xanh trong test riêng. Nhưng chỉ cần đổi một ngưỡng là xuất hiện **bốn chỗ phải nhớ sửa**, đồng thời việc receipt/support **tính lại từ facts** có thể sai khi đơn được tạo theo chính sách cũ.

### 6.5. Một thay đổi bị bỏ sót gây sai lệch ra sao?

Giả sử chỉ cập nhật checkout estimate và confirm order lên ngưỡng 600.000đ, còn support và email giữ 500.000đ.

| Đơn mới theo `ship-v2` | Checkout mới | Confirm mới | Support cũ | Email cũ |
| --- | --- | --- | --- | --- |
| `amount=499_999`, city | 25.000đ | 25.000đ | 25.000đ | 25.000đ |
| `amount=500_000`, city | **25.000đ** | **25.000đ** | **0đ** | **0đ** |
| `amount=599_999`, remote | **45.000đ** | **45.000đ** | **0đ** | **0đ** |
| `amount=600_000`, city | 0đ | 0đ | 0đ | 0đ |

Lỗi tập trung quanh **khoảng từ 500.000đ đến dưới 600.000đ**. Những test chỉ dùng 100.000đ hoặc 900.000đ sẽ **không bắt được** sai lệch, dù các module đang thiếu đồng bộ.

**Tín hiệu cần điều tra:** không chỉ có literal `500_000` bị lặp, mà các service khác nhau đều **quyết định cùng mức phí**. Đặc biệt, receipt và support không nên tự quyết định lại phí một đơn đã xác nhận.

## 7. Vẽ bản đồ “một nguyên nhân → nhiều chỉnh sửa”

Trước khi refactor, đặt một câu mô tả **change reason**:

> “Thay chính sách miễn phí vận chuyển áp dụng cho các đơn hàng xác nhận mới.”

Sau đó ghi lại **nơi thực sự triển khai điều kiện**:

| Nơi sử dụng | Vì sao cần biết phí? | Có nên tự chứa rule ngưỡng? | Bằng chứng |
| --- | --- | --- | --- |
| Checkout estimate | Cho khách xem ước tính trước xác nhận. | **Không**, nên gọi policy tính phí hiện hành. | So khớp estimate với tính phí lúc confirm trong cùng policy. |
| Confirm order | Quyết định phí cuối cùng và ghi snapshot. | **Không nhân bản**, nên gọi policy một lần. | Confirm lưu fee và policy version. |
| Receipt email | Hiển thị phí **đã chốt**. | **Không**. | In từ `ConfirmedOrder.shippingFeeVnd`. |
| Support view | Giải thích phí **đã thu**. | **Không**. | Đọc snapshot/hợp đồng của đơn. |
| Ops report | Tổng hợp phí thu trong một kỳ. | **Không** nếu báo cáo doanh thu thực thu. | Sum các fee đã chốt, không giả lập phí hiện hành. |
| Policy module | Xác định phí cho một quote mới. | **Có**, đây là owner được chỉ định. | Contract và test của rule. |

Thấy rõ hai nhóm: **caller cần kết quả hiện hành** và **caller cần dữ kiện lịch sử**. Cách giảm Shotgun Surgery đúng không phải “tất cả gọi chung một hàm bất kể thời điểm”, mà là **đặt mỗi quyết định đúng chủ sở hữu và truyền kết quả qua ranh giới**.

### Sơ đồ phân tán trước thay đổi

```mermaid
flowchart TD
    C["Một thay đổi ngưỡng miễn phí"] --> A["Checkout tự tính"]
    C --> B["Confirm tự tính"]
    C --> D["Support tự tính"]
    C --> E["Receipt tự tính"]
    C --> F["Ops report tự tính"]
    A --> G["Có thể cập nhật thiếu / sai lệch"]
    B --> G
    D --> G
    E --> G
    F --> G
```

### Một ma trận nhỏ để phân loại thay đổi

| Nếu sản phẩm thay đổi... | Nơi nên chịu trách nhiệm chính | Nơi không nên phải tự sửa công thức |
| --- | --- | --- |
| Ngưỡng miễn phí cho đơn mới | `ShippingFeePolicy` | Receipt, support, analytics lịch sử |
| Cách trình bày “25.000đ” trên email | Email renderer/i18n | Policy quyết định phí |
| Định dạng JSON của API checkout | API serializer/contract | Policy và job báo cáo |
| Tên nhà vận chuyển hiển thị | UI/presenter hoặc mapping theo contract | Hàm tính phí nếu độc lập hãng |
| Quy tắc phí theo zone | Policy phiên bản tương ứng | Các module trình bày dữ liệu đã chốt |

**Một thay đổi có thể thực sự đòi nhiều nơi cập nhật**, nhưng nên để mỗi nơi đổi **vì trách nhiệm riêng** thay vì sửa **lặp lại cùng một biểu thức nghiệp vụ**.

## 8. Tìm bằng chứng trong lịch sử thay đổi, không chỉ đọc code hiện tại

Shotgun Surgery thường hiện rõ nhất qua **lịch sử bảo trì**:

- Những commit nào sửa **cùng một quy tắc** ở nhiều module?
- Khi đổi một threshold, người sửa có luôn đi qua cùng một nhóm file không?
- Có bugfix “đã quên cập nhật module X” hoặc một PR tiếp theo chỉ sửa chỗ sót không?
- Mỗi lần thêm zone/status/campaign, có nhiều nhánh `if`/`switch` phải đồng bộ không?

### Lệnh Git minh họa

Chạy trong repository thích hợp, với đường dẫn đã được cấp quyền. **Các lệnh sau là hướng dẫn điều tra**, không phải dữ liệu lịch sử của dự án này:

```bash
# Xem commit và nhóm file thay đổi cùng nhau.
git log --oneline --stat --since="6 months ago"

# Với một file đã biết, xem lịch sử thay đổi.
git log --oneline -- path/to/shipping-policy.ts

# Tìm commit làm tăng/giảm số lần xuất hiện của một literal.
git log -S'500_000' -p -- path/to/relevant/folder

# Tìm commit có patch thay đổi các dòng khớp biểu thức.
git log -G'freeThreshold|shippingFee|freeShipping' -p -- path/to/relevant/folder

# So các file bị ảnh hưởng bởi một commit cụ thể.
git show --name-only --format=fuller <commit-id>
```

`git log -S` truy tìm thay đổi **số lần xuất hiện** của một chuỗi trong diff (có thể không bắt hết những lần chỉnh cùng dòng nhưng số lần xuất hiện không đổi). `git log -G` tìm patch thay đổi các dòng khớp **biểu thức chính quy**. Tên hàm hoặc literal có thể đã được rename, format khác hoặc bị tạo từ config; **không tìm thấy bằng lệnh không có nghĩa không có rule trùng**.

Đừng kết luận chỉ từ **co-change** (hai file thường sửa cùng commit). Một feature lớn có thể chạm nhiều tầng theo đúng hợp đồng; một lần refactor có thể tạo diff lớn có chủ đích. Muốn nhận diện Shotgun Surgery, phải xem **vì sao mỗi dòng cần đổi**, không chỉ file nào đi cùng nhau.

### Bảng chứng cứ khi review PR

| Dữ liệu thu thập | Câu hỏi cần trả lời |
| --- | --- |
| Các dòng biểu thức tính phí ở nhiều module | Có cùng ngữ nghĩa, thời điểm và đối tượng áp dụng không? |
| Commit đổi threshold gần nhất | Có nơi chỉ đổi giá trị literal giống nhau không? |
| PR follow-up sửa chỗ bị bỏ sót | Có chi phí lỗi thực do rule rải rác không? |
| Danh sách caller của một policy | Mỗi caller cần **tính mới** hay **đọc giá đã chốt**? |
| Các test liên quan | Có test xuyên ranh giới phát hiện sai lệch không? |
| Số nơi đọc config nội bộ | Có module thuộc UI/infrastructure đang tự quyết định nghiệp vụ không? |

Trong repo lớn, nên thu hẹp phạm vi theo **một chính sách cụ thể** rồi lập bản đồ; không cần quét toàn codebase để quyết định một thay đổi nhỏ.

## 9. Test characterization: chỉ ra sự thiếu đồng bộ

Trước khi xóa logic rải rác, cần ghi nhận **hành vi hiện tại** và **hành vi được yêu cầu**. Hai loại test có mục đích khác nhau:

- **Characterization test:** mô tả code hiện hành đang trả gì, kể cả bug được nhận diện.
- **Acceptance/regression test:** khẳng định điều sản phẩm phải trả sau thay đổi, bao gồm phạm vi áp dụng chính sách.

### 9.1. Đặt các giá trị sát biên

```text
Policy ship-v1: miễn phí nếu amountAfterDiscountVnd >= 500_000.
Policy ship-v2: miễn phí nếu amountAfterDiscountVnd >= 600_000.

Các điểm thử đặc biệt:
499_999   500_000   500_001   599_999   600_000   600_001
```

Nếu chỉ test những số rất thấp hoặc rất cao, các phiên bản sai lệch có thể cùng cho ra một kết quả.

### 9.2. Một test minh họa phát hiện thiếu đồng bộ

```ts
import { expect, it } from "vitest";

it("ước tính và phí xác nhận phải khớp cùng chính sách", () => {
  const facts: CheckoutFacts = {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  };

  // Hai hàm giả định đã được đổi theo ship-v2.
  const estimate = estimateShippingV2(facts);
  const confirmed = confirmOrderV2("ORD-01", facts);

  expect(estimate).toBe(45_000);
  expect(confirmed.shippingFeeVnd).toBe(estimate);
});
```

Các hàm `estimateShippingV2` và `confirmOrderV2` ở đây là **tên mô tả mục tiêu test sau khi sửa theo v2**, không phải API đã định nghĩa ở mục 6. Trong dự án thực, import đúng API mới và dùng test trên cùng phiên bản policy. Test không chỉ “cùng nhau trả một số”: nó còn chốt **45.000đ** để không cùng sai theo ngưỡng cũ.

### 9.3. Test nào quan trọng hơn một phép so hai màn hình?

Một test integration có thể:

1. Xác nhận đơn mới với policy version `ship-v2` và mức tiền `550_000` ở zone `remote`.
2. Kiểm tra phí đã chốt **45.000đ**.
3. Tạo email receipt từ **ConfirmedOrder** và xác minh email hiển thị **45.000đ**.
4. Đổi chính sách đang hoạt động sang phiên bản mới hơn trong fixture.
5. In lại receipt và xác minh vẫn hiển thị **45.000đ**.

**Điều cần bảo vệ không chỉ là một con số** mà là mối liên hệ giữa “chính sách được chọn tại thời điểm xác nhận” và “giá lịch sử không bị tính lại”.

## 10. Sau refactoring: một nơi sở hữu phép tính hiện hành

Với ca đang xét, lựa chọn đơn giản là đưa **quy tắc tính phí mới** vào module chính sách có tên rõ và truyền policy như một đầu vào bất biến.

### 10.1. Chính sách và facts được biểu diễn tường minh

```ts
export type DeliveryZone = "city" | "remote";

export type CheckoutFacts = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

export type ShippingFeePolicy = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const SHIPPING_V1: ShippingFeePolicy = {
  version: "ship-v1",
  freeThresholdVnd: 500_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export const SHIPPING_V2: ShippingFeePolicy = {
  version: "ship-v2",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function calculateShippingFeeVnd(
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): number {
  if (facts.amountAfterDiscountVnd >= policy.freeThresholdVnd) {
    return 0;
  }
  return facts.zone === "city"
    ? policy.cityFeeVnd
    : policy.remoteFeeVnd;
}
```

**Vì sao đây không chỉ là “đưa con số 600.000 vào constant”?** Một constant chung giảm trùng literal, nhưng nếu bốn module vẫn tự cài đặt **thứ tự điều kiện, vùng, giảm giá và cách làm tròn**, một thay đổi policy khác vẫn gây Shotgun Surgery. Việc gom **quyết định nghiệp vụ có cùng reason-to-change** thành một hàm/policy là ranh giới quan trọng hơn.

Ở đây `SHIPPING_V1` và `SHIPPING_V2` là cấu hình mẫu bất biến theo convention. TypeScript `Readonly` không deep-freeze runtime; code production phải kiểm soát quyền sửa, validate và quản lý phiên bản chính sách. Không lưu **policy hiện hành theo request** trong biến module mutable có setter chung cho nhiều request.

### 10.2. Checkout ước tính và xác nhận dùng chung policy

```ts
export type CheckoutQuote = Readonly<{
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export type ConfirmedOrder = Readonly<{
  id: string;
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
  shippingPolicyVersion: string;
}>;

export function quoteCheckout(
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): CheckoutQuote {
  const shippingFeeVnd = calculateShippingFeeVnd(facts, policy);
  return {
    amountAfterDiscountVnd: facts.amountAfterDiscountVnd,
    shippingFeeVnd,
    totalVnd: facts.amountAfterDiscountVnd + shippingFeeVnd,
  };
}

export function confirmOrder(
  id: string,
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): ConfirmedOrder {
  const quote = quoteCheckout(facts, policy);
  return {
    id,
    ...quote,
    shippingPolicyVersion: policy.version,
  };
}
```

Trong ví dụ, `quoteCheckout` và `confirmOrder` dùng cùng policy được caller/checkout boundary chọn. Ở ứng dụng thật, phải xác định **khi nào policy được chốt**: nếu giữa lúc ước tính và xác nhận policy đổi, hai kết quả có thể hợp lệ nhưng khác nhau. Sản phẩm cần quy tắc rõ về validity window, version, optimistic check hoặc yêu cầu báo giá lại. **Không hứa rằng dùng chung hàm sẽ tự bảo đảm mọi lần ước tính bằng lần chốt trong tương lai**.

### 10.3. Receipt và hỗ trợ đọc phí đã chốt, không tính lại

```ts
export function receiptShippingLine(order: ConfirmedOrder): string {
  return "Shipping fee: " + order.shippingFeeVnd + " VND";
}

export function supportShippingLine(order: ConfirmedOrder): string {
  return "Phí đã thu: " + order.shippingFeeVnd
    + " VND (policy " + order.shippingPolicyVersion + ")";
}

export function sumChargedShippingVnd(
  orders: readonly ConfirmedOrder[]
): number {
  return orders.reduce(
    (total, order) => total + order.shippingFeeVnd,
    0
  );
}
```

Ba hàm này **không cần sửa** khi chỉ đổi ngưỡng áp dụng cho các đơn mới. Chúng đọc **fact đã được xác nhận và lưu**; không tự suy diễn từ chính sách hiện tại. Nếu business yêu cầu mô phỏng “đơn cũ nếu áp phí mới” thì đó là một use case **giả lập** riêng, nên có tên khác và truyền policy mô phỏng tường minh.

### 10.4. Kiến trúc dòng dữ liệu sau khi gom ownership

```mermaid
flowchart TD
    V["Policy ship-v1 / ship-v2 được chọn rõ"] --> P["ShippingFeePolicy.calculate"]
    P --> Q["Checkout estimate"]
    P --> C["Confirm order"]
    C --> S["Lưu shippingFeeVnd + policyVersion"]
    S --> E["Receipt: hiển thị phí đã chốt"]
    S --> H["Support: giải thích phí đã chốt"]
    S --> R["Ops report: tổng phí thực thu"]
    V -. "không tính lại đơn cũ" .-> S
```

Ở mức sơ đồ, nhiều caller vẫn tồn tại nhưng **chỉ một phần chịu trách nhiệm tính mới**. Việc hiển thị, lưu trữ và tổng hợp được tách theo đúng vòng đời dữ liệu.

## 11. Test sau khi tập trung quy tắc

### 11.1. Kiểm tra policy ở các điểm biên

```ts
import { expect, it } from "vitest";
import {
  calculateShippingFeeVnd,
  SHIPPING_V1,
  SHIPPING_V2,
  quoteCheckout,
  confirmOrder,
  receiptShippingLine,
  supportShippingLine,
} from "./shipping";

it("v1 miễn phí đúng tại 500.000đ", () => {
  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "city",
  }, SHIPPING_V1)).toBe(25_000);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 500_000, zone: "city",
  }, SHIPPING_V1)).toBe(0);
});

it("v2 giữ phí khi dưới 600.000đ", () => {
  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 599_999, zone: "remote",
  }, SHIPPING_V2)).toBe(45_000);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 600_000, zone: "remote",
  }, SHIPPING_V2)).toBe(0);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 600_001, zone: "city",
  }, SHIPPING_V2)).toBe(0);
});

it("estimate và confirm cùng facts/policy cho cùng một phí", () => {
  const facts = {
    amountAfterDiscountVnd: 550_000,
    zone: "remote" as const,
  };
  const estimate = quoteCheckout(facts, SHIPPING_V2);
  const confirmed = confirmOrder("ORD-NEW", facts, SHIPPING_V2);

  expect(estimate.shippingFeeVnd).toBe(45_000);
  expect(confirmed.shippingFeeVnd).toBe(estimate.shippingFeeVnd);
  expect(confirmed.totalVnd).toBe(595_000);
  expect(confirmed.shippingPolicyVersion).toBe("ship-v2");
});
```

Test được viết cho module `shipping.ts` sau refactoring. Các type/hàm phải được export/import phù hợp khi đưa vào project thực. **Không dùng tất cả hàm tên tương tự từ hai bản trước/sau trong một file**.

### 11.2. Bảo vệ tính lịch sử của phí đã chốt

```ts
it("receipt và support không tính lại phí của đơn cũ", () => {
  const historical = confirmOrder("ORD-OLD", {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  }, SHIPPING_V1);

  expect(historical.shippingFeeVnd).toBe(0);
  expect(historical.shippingPolicyVersion).toBe("ship-v1");

  // Cùng facts nhưng policy v2 cho phí khác.
  const current = confirmOrder("ORD-NEW", {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  }, SHIPPING_V2);
  expect(current.shippingFeeVnd).toBe(45_000);

  expect(receiptShippingLine(historical))
    .toBe("Shipping fee: 0 VND");
  expect(supportShippingLine(historical))
    .toBe("Phí đã thu: 0 VND (policy ship-v1)");
});
```

Test cố ý dùng **cùng tiền và zone** cho đơn cũ và mới. Nó bắt lỗi một receipt/support vô tình gọi policy mới nhất để tính lại.

### 11.3. Bảo vệ ranh giới quyền thay đổi

Nếu sản phẩm có nhiều merchant/region với policy khác nhau, test thêm hai yêu cầu **xen kẽ** mà policy được truyền riêng. Chữ ký `calculateShippingFeeVnd(facts, policy)` không truy cập mutable global; do đó mỗi phép tính chỉ phụ thuộc vào input đã cấp. Tuy vậy, TypeScript object vẫn có thể bị mutate qua alias runtime; production cần dùng snapshot/cấu hình được kiểm soát khi policy đã chốt.

Nếu logic có external I/O, cần integration tests cho chọn policy, lưu version, transaction và đồng bộ dữ liệu. **Unit tests của hàm thuần không tự chứng minh toàn hệ thống nhất quán**.

## 12. Shotgun Surgery đôi khi do cấu trúc quan hệ, không do literal trùng

Một nhóm service có thể đều viết:

```ts
// Nhiều consumer tự đi qua graph để lấy địa chỉ giao đã chốt.
const zone = order.delivery.shippingPlan.destination.zone;
```

Khi model thay `shippingPlan.destination` thành `fulfillment.addressSnapshot`, mỗi consumer phải đổi đường dẫn. Nguyên nhân là **Message Chains / tri thức cấu trúc bị rải**, và biểu hiện bảo trì là **Shotgun Surgery**.

Hướng xử lý có thể là API theo ý nghĩa:

```ts
// Nếu Order thực sự sở hữu snapshot nơi giao:
const zone = order.deliveryZone();
```

Hoặc hàm thuần tại module của Order nếu codebase dùng record/DTO. Nhưng **không thêm getter cho từng thuộc tính** chỉ để xóa dấu chấm: `order.shippingCity()`, `shippingWard()`, `shippingPostalCode()`... có thể tạo **Middle Man**. Đặt **fact hoặc hành vi đúng chủ sở hữu**, không che một graph bằng hàng chục pass-through.

### Cũng có thể do một enum được xử lý ở nhiều nơi

```ts
// Một policy tính quyền chuyển trạng thái bị sao chép.
if (order.status === "paid" || order.status === "packed") {
  // Cho phép bắt đầu giao.
}
```

Nếu cùng một bất biến “đơn nào được phép dispatch” xuất hiện ở nhiều command handler, thêm trạng thái `ready_for_dispatch` buộc nhiều nơi sửa. Có thể chuyển quyết định vào **domain owner** như `order.canDispatch()` hoặc một policy riêng nếu nó cần thông tin liên aggregate.

Nhưng các `switch` độc lập dùng cho **mục đích khác nhau** (dịch trạng thái sang nhãn UI, mapping API vendor, đo metric) không nên tự động bị gom vào một mega-switch dùng chung.

## 13. Khi không nên gom — “trùng code” nhưng không trùng trách nhiệm

### 13.1. Tính phí mới khác hiển thị phí cũ

Đây là cặp dễ nhầm nhất. Một hàm support “tính lại cho tiện” trông giống policy, nhưng support nên giải thích **giá đã chốt**, không giả lập chính sách mới. Nếu gom hai việc vào một hàm, một lần đổi ngưỡng có thể làm hóa đơn cũ đổi theo.

### 13.2. Nghiệp vụ giống công thức nhưng khác bối cảnh

```ts
// Giả sử hai miền có hợp đồng khác nhau, dù trông giống nhau.
function retailDiscountVnd(amount: number): number {
  return Math.floor(amount * 0.05);
}

function partnerRebateVnd(amount: number): number {
  return Math.floor(amount * 0.05);
}
```

Hai hàm cùng 5% hôm nay nhưng **khách lẻ** và **đối tác** có thể thay chính sách độc lập. Việc gom vì cú pháp giống nhau có thể tạo coupling sai: sửa rebate đối tác làm ảnh hưởng discount khách lẻ. Cần bằng chứng **same reason to change**, không chỉ same expression.

### 13.3. Nhiều file thay đổi vì một public contract

Thêm field `shippingPolicyVersion` vào dữ liệu đơn có thể cần thay model, migration, serializer, API, test, tài liệu. Đây là **thay đổi xuyên lớp hợp lý** nếu mỗi lớp xử lý trách nhiệm riêng và không tự quyết định policy.

### 13.4. Validation theo boundary không nhất thiết là duplication sai

API boundary có thể validate JSON từ bên ngoài, domain constructor bảo vệ invariant, database có constraint. Những kiểm tra cùng nói “không âm” nhưng ở **các lớp phòng thủ khác nhau**, phục vụ mục đích khác nhau. Không xóa một lớp kiểm tra chỉ để giảm số lần lặp nếu nó bảo vệ trust boundary hoặc tính toàn vẹn khi có caller khác.

### 13.5. Sự khác biệt có chủ đích theo version

`ship-v1` và `ship-v2` có thể cần cùng tồn tại để tái hiện lịch sử hoặc phục vụ merchant chưa chuyển đổi. Không thay tất cả literal cũ bằng 600.000đ. Vấn đề là **các nơi tự chọn/tính phiên bản** thay vì dùng contract versioned ở đúng owner.

## 14. Chọn owner để tránh tạo một “God Service”

Giải pháp cơ học thường gặp: “gom toàn bộ if, enum và constant vào `CommonRules`”. Cách này dễ biến một code smell thành **Large Class** hoặc **Divergent Change**: mỗi rule thuế, giao hàng, hội viên, thanh toán đều kéo cùng class phải đổi.

### Câu hỏi tìm owner

| Câu hỏi | Gợi ý xác định ranh giới |
| --- | --- |
| Quy tắc phục vụ quyết định gì? | Giá giao hàng, eligibility, quyền dispatch, chuyển đổi format...? |
| Ai có quyền thay quy tắc? | Team/domain quản lý chính sách, không nhất thiết là controller đang gọi. |
| Fact cần thiết có sẵn ở đâu? | Value object/aggregate/domain service hoặc policy với input tường minh. |
| Thay rule có cần I/O không? | Nếu không, hàm thuần phù hợp; nếu có, tách policy khỏi orchestration. |
| Những consumer nào cần tính mới? | Inject/call policy đúng scope, không copy công thức. |
| Những consumer nào chỉ cần kết quả? | Nhận snapshot, event, read-model hoặc DTO đã quyết định. |
| Có nhiều phiên bản/merchant không? | Versioned policy/strategy rõ, tránh mutable global setter. |
| Module được chọn có bị nhiều reason-to-change không? | Nếu có, có thể đang dồn sai sang một lớp lớn. |

**Nguyên tắc:** gom **tri thức cùng thay đổi**, không gom **mọi đoạn code trông giống nhau**. Chọn module sở hữu quy tắc và giao cho nơi khác **đầu ra đủ dùng**.

### Không nhất thiết cần framework

Nếu chỉ có một policy, một **hàm thuần có tên đúng** thường đủ. Khi thực tế có nhiều biến thể với cùng hợp đồng, có thể dùng strategy, DI hoặc policy registry. Không xây plugin architecture, factory lồng nhau và một lớp interface cho mỗi literal chỉ vì phát hiện Shotgun Surgery.

## 15. Rủi ro trong quá trình refactor và cách kiểm chứng

| Thay đổi đề xuất | Nguy cơ | Test/biện pháp |
| --- | --- | --- |
| Đưa công thức vào policy chung | Nhầm tiền trước/sau giảm giá hoặc làm tròn. | Boundary tests, characterization cases, kiểm tra đơn vị. |
| Cho nhiều caller dùng policy | Vẫn có nơi tự tính, thiếu migration. | Tìm các decision sites, kiểm tra đường gọi, integration test. |
| Bỏ tính lại phí ở receipt | API cũ không có phí đã chốt. | Xác nhận dữ liệu lưu/contract, migration lịch sử nếu cần. |
| Thêm policy version | Version không được lưu cùng khoản phí. | Test confirm và persistence cả fee/version. |
| Đọc config mới theo request | Request này ảnh hưởng request kia qua singleton mutable. | Scope tests, snapshot/injection theo request. |
| Tách policy khỏi controller | Thay thứ tự validate, exception hoặc I/O. | Contract tests và review side effects. |
| Dùng một method domain mới | Entity phải biết nhiều collaborator khác. | Review dependency direction và ownership. |
| Đổi tất cả caller trong một PR lớn | Khó xác nhận từng bước và rollback. | Chia migration, test theo giai đoạn, đọc diff. |

**Mục tiêu không chỉ giảm số file sửa ở lần tới**. Một thay đổi thành công phải giữ kết quả đúng cho các input và thời điểm được đặc tả, đồng thời làm rõ nơi nào có quyền quyết định.

## 16. Quy trình điều tra và refactor theo bước nhỏ

```mermaid
flowchart TD
    A["Một yêu cầu nhỏ phải sửa nhiều nơi"] --> B["Viết một change reason rõ"]
    B --> C["Liệt kê decision sites, read sites, write sites"]
    C --> D{"Các nơi tự cài cùng một quy tắc?"}
    D -- "Không" --> E["Giữ thay đổi liên tầng nếu hợp đồng cần"]
    D -- "Có" --> F["Phân biệt tính mới và đọc dữ liệu đã chốt"]
    F --> G["Chọn owner: policy/domain/module phù hợp"]
    G --> H["Viết characterization và regression tests"]
    H --> I["Chuyển từng caller sang contract chung"]
    I --> J{"Đã giữ kết quả, thời điểm và API?"}
    J -- "Chưa" --> K["Xem lại ranh giới/migration"]
    K --> F
    J -- "Có" --> L["Xóa logic trùng, review diff, dừng"]
    E --> L
```

**Cách làm cụ thể:**

1. **Nêu thay đổi trong một câu.** Ví dụ “đổi ngưỡng miễn phí cho đơn mới”, không phải “dọn cả module giao hàng”.
2. **Tìm các điểm quyết định.** Dò công thức, tên rule, điều kiện tương đương; ghi cả các đường không có literal giống hệt.
3. **Ghi nơi đọc và nơi ghi.** Module nào tính, module nào chỉ hiển thị, nơi nào persist giá đã chốt?
4. **Phân loại lý do thay đổi của từng điểm.** Một UI formatter không nhất thiết phải dùng chung logic với pricing.
5. **Chọn owner của policy và biểu diễn input/output.** Có cần version hoặc effective date không? Truyền qua dependency rõ.
6. **Viết test tái hiện sai lệch.** Dùng điểm biên, nhiều zone, chính sách cũ/mới, đơn lịch sử và trường hợp lỗi.
7. **Tách phần thuần trước.** Không vừa di chuyển policy vừa đổi nội dung email, database schema và retry nếu không cần.
8. **Chuyển các caller từng nhóm.** Estimate/confirm dùng policy; receipt/support đọc dữ liệu đã chốt.
9. **Xem tác động hợp đồng.** Public API, event payload, migration, dữ liệu cũ, versioning và mặt thời gian.
10. **Đọc lại diff và kiểm tra không còn decision site bị bỏ sót.** Test xanh một module không đủ nếu các luồng khác vẫn tự tính.
11. **Đo lại chi phí thay đổi.** Lần sau sửa threshold có còn phải thay cùng công thức ở bốn nơi không? Có phát sinh một God Service mới không?
12. **Dừng khi đủ.** Không cố gom các chính sách có lý do thay đổi khác nhau chỉ để đạt “không lặp literal”.

## 17. Những sai lầm thường gặp

**Chỉ thay literal bằng constant nhưng giữ công thức rải rác.** Nếu mai chính sách đổi thành nhiều mức theo zone, mọi caller vẫn phải sửa. Gom **quyết định**, không chỉ gom một con số.

**Thấy nhiều file cùng sửa là kết luận ngay Shotgun Surgery.** Đổi contract, thêm test, migration hoặc sửa các adapter là những thay đổi đa file hợp lý.

**Gom vì code giống nhau, không vì cùng lý do thay đổi.** Hai giảm giá 5% có thể thuộc hai nghiệp vụ độc lập. Ghép chúng có thể tạo một coupling mới.

**Dùng policy hiện hành để tính lại dữ liệu lịch sử.** Receipt và support có thể hiện phí khác khoản đã thu. Cần snapshot/phiên bản đã chốt.

**Cố chuyển hết sang `CommonUtils`.** Utility không owner rõ có thể trở thành nơi trộn mọi nghiệp vụ, khó review và khó thay đổi.

**Cho UI tự quyết định domain rule.** UI có thể hiển thị ước tính; nơi xác nhận đơn phải dùng policy có authority, không sao chép biểu thức ở frontend rồi coi hai nơi luôn đồng bộ.

**Dùng mutable global config cho từng tenant.** Tránh một Shotgun Surgery nhưng tạo *Global Data* và rò policy giữa request.

**Chuyển mọi thứ vào Order.** Nếu Order bắt đầu biết campaign, carrier, thuế và mọi biểu giá, có thể phát sinh *Large Class* hoặc *Feature Envy*. Rule liên đối tượng có thể thuộc policy riêng.

**Thay đổi hành vi mà không ghi rõ.** Từ xử lý từng item sang xử lý cả batch, đổi làm tròn hoặc thời điểm tính có thể làm lỗi xuất hiện dù code “sạch” hơn.

**Xóa validation lặp ở trust boundary.** Không phải mọi check trông giống nhau đều dư; các lớp bảo vệ những đầu vào khác nhau có thể cần giữ.

**Chỉ dựa vào git co-change.** Hai file sửa cùng nhau không chứng minh một quyết định bị phân tán. Cần đọc reason của dòng đổi.

**Xóa code cũ mà chưa kiểm tra consumer bên ngoài.** Public SDK, job đang chạy và dữ liệu lịch sử có thể cần compatibility, versioning và migration.

**Tin rằng một test chung thay thế được mọi integration test.** Policy unit tests quan trọng, nhưng lỗi có thể nằm ở chỗ chọn policy, persist fee hoặc render snapshot.

## 18. Bài tập thực hành: một quy tắc xác nhận đơn bị rải

Giả sử hệ thống bán vé chỉ cho **hủy miễn phí** khi còn ít nhất **24 giờ** trước lúc sự kiện bắt đầu. Hiện có ba nơi tự quyết định:

```ts
// customer-portal.ts
function canCancelInPortal(hoursBeforeStart: number): boolean {
  return hoursBeforeStart >= 24;
}

// support-console.ts
function canCancelInSupport(hoursBeforeStart: number): boolean {
  return hoursBeforeStart >= 24;
}

// refund-worker.ts
function refundPercent(hoursBeforeStart: number): number {
  return hoursBeforeStart >= 24 ? 100 : 0;
}
```

Nay sản phẩm đề xuất tăng ngưỡng **hủy miễn phí lên 48 giờ** đối với vé **mua mới**. Vé đã mua vẫn giữ điều khoản đã chấp nhận tại thời điểm mua. Các giá trị `hoursBeforeStart` trong ví dụ là số giờ không âm đã được tính theo **thời điểm hệ thống xác nhận yêu cầu hủy**, không phải chuỗi thời gian tùy ý. Ví dụ đơn giản hóa chính sách thành hoàn tiền 100% hoặc 0%; hệ thống thật có thể có ngoại lệ, phí cố định hoặc điều kiện bảo vệ người tiêu dùng.

### Câu hỏi

1. Đâu là **một change reason** đang rải qua ba nơi? Những hàm nào đang tự quyết định cùng quy tắc?
2. Nếu chỉ cập nhật portal lên 48 giờ nhưng support và refund worker còn 24 giờ, chuyện gì xảy ra với vé mới có `hoursBeforeStart = 36`?
3. Vì sao **không được** thay mọi literal `24` thành `48` trong toàn hệ thống nếu vé cũ còn hiệu lực theo điều khoản trước?
4. Đề xuất cách biểu diễn policy theo phiên bản/điều khoản vé đã chấp nhận.
5. Những nơi nào nên **tính eligibility**, nơi nào chỉ nên **hiển thị kết quả**?
6. Viết test cho các biên `23.99`, `24`, `47.99`, `48` ở hai chính sách. Có cần cân nhắc sai số số thực/độ chính xác thời gian không?
7. Nếu refund worker phải ghi giao dịch hoàn tiền và portal chỉ hiển thị nút hủy, có nên dồn cả I/O worker vào cùng một policy không?
8. Một PR cập nhật policy, persistence, API, UI, test cùng lúc có tự động là Shotgun Surgery không?

### Gợi ý lời giải: một chính sách, hai phiên bản

```ts
type CancellationTerms = Readonly<{
  version: "terms-v1" | "terms-v2";
  freeCancellationHours: number;
}>;

const TERMS_V1: CancellationTerms = {
  version: "terms-v1",
  freeCancellationHours: 24,
};

const TERMS_V2: CancellationTerms = {
  version: "terms-v2",
  freeCancellationHours: 48,
};

function canCancelForFree(
  hoursBeforeStart: number,
  terms: CancellationTerms
): boolean {
  return hoursBeforeStart >= terms.freeCancellationHours;
}
```

**Trách nhiệm:**

- Tại thời điểm mua, hệ thống **chốt và lưu điều khoản/phiên bản đã chấp nhận** gắn với vé.
- Portal có thể dùng policy để **ước tính quyền hủy** theo điều khoản của vé đang xem.
- Hệ thống xác nhận hủy ở backend **kiểm tra lại** policy theo thời điểm chính thức và dữ liệu có authority, không tin kết quả UI.
- Refund worker nhận **quyết định/phần trăm hoàn đã được xác nhận** hoặc kiểm tra điều khoản theo một contract nhất quán; nó quản lý I/O hoàn tiền, retry và idempotency, không tự hardcode ngưỡng.
- UI trình bày kết quả, không sở hữu quy tắc eligibility.

### Test cho hai phiên bản và các điểm biên

```ts
import { expect, it } from "vitest";

it("terms-v1 giữ mốc 24 giờ cho vé đã mua", () => {
  expect(canCancelForFree(23.99, TERMS_V1)).toBe(false);
  expect(canCancelForFree(24, TERMS_V1)).toBe(true);
  expect(canCancelForFree(36, TERMS_V1)).toBe(true);
});

it("terms-v2 yêu cầu đủ 48 giờ cho vé mới", () => {
  expect(canCancelForFree(36, TERMS_V2)).toBe(false);
  expect(canCancelForFree(47.99, TERMS_V2)).toBe(false);
  expect(canCancelForFree(48, TERMS_V2)).toBe(true);
});
```

Ở ví dụ, `hoursBeforeStart` được cấp sẵn như một số giờ nên test có thể dùng 23.99 và 47.99. Trong production, **nên tính từ timestamp chuẩn, xác định múi giờ và dùng độ chính xác nguyên (ví dụ mili-giây)** để tránh lỗi do làm tròn giờ hoặc đồng hồ không đồng bộ. Test thêm trường hợp **đúng ngưỡng**, trước/sau ngưỡng vài mili-giây và thời điểm thực thi đồng thời nếu sản phẩm có yêu cầu.

### Tại sao chỉ gom predicate chưa đủ?

Một hàm `canCancelForFree` chung giúp loại bỏ literal ngưỡng trong ba module, nhưng nếu refund worker vẫn **tự quyết định số tiền hoàn**, hệ thống còn một tri thức nghiệp vụ khác có thể bị rải. Hãy làm rõ **kết quả của policy** (eligible, phần trăm/điều khoản hoàn, reason) và ranh giới nơi **thực thi giao dịch**, thay vì chỉ giảm một số lần xuất hiện của `24`.

## 19. Bài tự kiểm tra: quyết định có thật là Shotgun Surgery không?

Cho bốn tình huống và tự phân loại:

| Tình huống | Nhận định gợi ý | Lý do |
| --- | --- | --- |
| Đổi quy tắc chọn đơn được dispatch; phải sửa cùng điều kiện ở năm command handler. | **Ứng viên mạnh** | Cùng một bất biến/decision có vẻ bị rải. |
| Thêm field có ý nghĩa mới vào domain, DB migration, DTO, OpenAPI và hai client. | **Không đủ để kết luận** | Đây có thể là thay đổi hợp đồng xuyên lớp hợp lý. |
| Hai nhóm khách hàng độc lập đều giảm 10% và có roadmap riêng. | **Chưa chắc** | Trùng công thức nhưng có thể khác lý do thay đổi. |
| Đổi tên thuộc tính nội bộ và phải sửa hàng chục service đi sâu qua quan hệ object. | **Ứng viên mạnh** | Message Chains làm tri thức cấu trúc bị phân tán. |

Một kết luận tốt phải trả lời tiếp: **những điểm cần thay thuộc chung một owner nào, và gom logic có làm giảm coupling mà vẫn giữ đúng các hợp đồng khác nhau không?**

## 20. Checklist khi review một thay đổi phân tán

1. **Một change reason đã được viết thành câu rõ chưa?** Nếu có nhiều lý do trong một PR, đừng ép chúng thành một smell.
2. **Có bao nhiêu nơi tự quyết định cùng một quy tắc?** Phân biệt nơi tính với nơi chỉ hiển thị hoặc chuyển đổi dữ liệu.
3. **Các biểu thức thực sự cùng ngữ nghĩa không?** Đơn vị, input, thời điểm, version, ngoại lệ và owner có giống nhau?
4. **Lịch sử thay đổi có cho thấy sửa lặp cùng công thức không?** Đã xem diff chứ không chỉ co-change?
5. **Có lỗi bỏ sót hoặc sai lệch giữa luồng không?** Đó là bằng chứng bảo trì có giá trị.
6. **Có test ở các điểm biên và các phiên bản không?** Thay một threshold có dễ bị test quá xa ngưỡng bỏ sót?
7. **Nơi nào sở hữu rule?** Domain policy, aggregate, value object, service hay boundary tích hợp?
8. **Có module chỉ cần kết quả đã chốt không?** Receipt, report lịch sử và support có đang tính lại sai?
9. **Policy có được truyền/chọn tường minh không?** Có nguy cơ mutable global config hoặc rò tenant?
10. **Các caller đã được chuyển theo kế hoạch chưa?** Có decision site còn tự cài công thức?
11. **Có đang dồn mọi rule vào CommonUtils/God Service không?** Có phát sinh Divergent Change ở nơi mới?
12. **Có làm thay đổi public API, schema hoặc migration không?** Đã có contract tests và kế hoạch chuyển đổi?
13. **Có kiểm soát side effect và lỗi không?** Tính tiền khác với ghi giao dịch hoặc gửi thông báo.
14. **Các đoạn trông trùng có thực sự cùng lý do thay đổi không?** Không gom retail discount với partner rebate chỉ vì cùng 5%.
15. **Sau refactor, thay rule lần tới phải sửa ở đâu?** Có giảm quyết định phân tán mà không tăng coupling tổng thể?
16. **Đã có điều kiện dừng chưa?** Một policy có owner, test rõ và các consumer dùng contract phù hợp có thể đã đủ.

**Kết luận:** **Shotgun Surgery** không được định nghĩa bằng số file trong một PR, mà bằng **một lý do thay đổi duy nhất phải được hiện thực lại ở nhiều nơi thiếu ranh giới sở hữu**. Muốn nhận diện đúng, hãy truy vết lịch sử sửa mã, lập bản đồ decision sites, kiểm tra ngữ nghĩa và thời điểm áp dụng, rồi test những trường hợp dễ thiếu đồng bộ. Khi refactor, **gom quy tắc thực sự cùng thay đổi**, nhưng giữ rõ khác biệt giữa **tính kết quả mới** và **đọc dữ liệu đã chốt**; không ép các hợp đồng độc lập vào một God Service. Mục tiêu là để thay đổi nghiệp vụ được thực hiện **đúng nơi có trách nhiệm**, còn các caller chỉ cần dùng kết quả hoặc hợp đồng phù hợp.
