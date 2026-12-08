# Loại bỏ mã theo từng phần với bằng chứng kiểm thử và lịch sử phiên bản

Một nhánh `if` không còn xuất hiện trong luồng thông thường, một hàm không có lời gọi tĩnh, hoặc một API mang hậu tố `Legacy` đều dễ bị đánh dấu là *dead code*. Nhưng xóa nhầm có thể làm hỏng job cuối tháng, client chưa nâng cấp, đường khôi phục sự cố hoặc dữ liệu đơn hàng đã ghi theo chính sách cũ. Ở chiều ngược lại, giữ lại mọi mã “để phòng khi cần” khiến người đọc không biết đâu mới là luồng đang hoạt động và làm các thay đổi nhỏ trở nên tốn kém.

Trong chương **Mã chết và dư thừa** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài này trình bày phương pháp **loại bỏ mã theo từng phần**, dựa trên bằng chứng về đường chạy, kiểm thử, hợp đồng và **lịch sử phiên bản**. Mục tiêu là giảm độ phức tạp mà không tự tạo lỗi do xóa vội. Tư duy này liên hệ trực tiếp với việc chẩn đoán các code smell **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**: xác minh trách nhiệm và tác động thực tế trước khi refactor, thay vì chỉ dựa vào hình dạng mã.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **mã không thể chạy tới**, **mã không còn người gọi**, **mã dư thừa về kết quả**, **mã bị thay thế**, **mã tương thích** và **mã lịch sử vẫn còn nghĩa vụ bảo tồn**.
- Lập bản đồ caller bao gồm import tĩnh, DI, reflection, route, event, job, plugin, feature flag và consumer ngoài repository.
- Dùng **test đặc trưng (characterization tests)** để bảo vệ hành vi hiện có trước khi xóa một nhánh.
- Đối chiếu **Git history, release, schema version, feature flag và dữ liệu lịch sử** để đánh giá phạm vi sử dụng còn lại.
- Thiết kế lộ trình **chuyển đường chạy → kiểm chứng → ngừng hỗ trợ → xóa từng phần**, thay vì thực hiện một đợt dọn dẹp lớn.
- Xác định khi nào một thành phần tưởng như cũ vẫn cần được giữ vì tương thích, kiểm toán, tái dựng sự kiện hoặc rollback.
- Đánh giá kết quả bằng bằng chứng lỗi, phạm vi sửa và khả năng bảo trì, không chỉ số dòng mã bị xóa.

## 2. “Mã chết” và “mã dư thừa” không hoàn toàn giống nhau

Các khái niệm dưới đây thường bị gọi chung là dead code, nhưng bằng chứng để xóa và rủi ro đi kèm rất khác nhau.

| Loại | Ví dụ | Điều cần chứng minh trước khi xóa |
| --- | --- | --- |
| **Unreachable code** (không thể tới) | Lệnh sau `return` vô điều kiện | Không có đường chạy hợp lệ nào tới đoạn đó; thay đổi không ảnh hưởng side effect |
| **Unused private code** (không còn caller đã biết) | Hàm `private` không được gọi trong phần mã phân tích tĩnh | Không có gọi động, decorator, test hook, runtime registry hoặc code sinh |
| **Redundant code** (dư thừa về hành vi) | Nhánh điều kiện cho kết quả y hệt nhánh khác | Hai nhánh tương đương cả giá trị, lỗi, side effect và thứ tự thực thi |
| **Obsolete implementation** (triển khai bị thay thế) | Bộ tính giá cũ sau khi ra policy mới | Mọi consumer cần chuyển đã được chuyển; dữ liệu lịch sử không còn dựa vào code cũ |
| **Deprecated compatibility API** | Hàm cũ chuyển tiếp sang API mới | Đã hết cam kết tương thích và không còn consumer hợp lệ |
| **Dormant code** (tạm không hoạt động) | Tính năng sau feature flag, job theo mùa | Có thể bật lại hoặc chạy hiếm không? Ai sở hữu quyết định? |
| **Generated / schema-owned code** | Class được sinh từ schema đã thay | Nguồn cần sửa là schema/generator hay file sinh ra? |

**Không chạy trong một khoảng quan sát** khác với **không có đường chạy hợp lệ**. Một nhánh xử lý thất bại khi thanh toán có thể chưa từng xuất hiện trong log tuần trước nhưng là một phần bắt buộc của sản phẩm. Một job chạy vào ngày cuối năm có thể không xuất hiện trong dashboard hàng ngày.

Bởi vậy, trước khi xóa hãy nêu rõ **giả thuyết**: “Đoạn X không còn được gọi bởi những phiên bản đã được hỗ trợ, trên cả các đường chạy bình thường và đường lỗi”. Sau đó mới thu thập bằng chứng.

## 3. Ví dụ nhỏ: unreachable code và giả định an toàn

Hãy xem:

~~~typescript
function normalizeQuantity(quantity: number): number {
  if (quantity < 0) {
    return 0;
    console.log("negative quantity"); // Không thể chạy tới.
  }

  return quantity;
}
~~~

Lệnh `console.log` đứng sau `return` không thể thực thi trong nhánh đó. Việc bỏ dòng này không thay đổi hành vi quan sát được của hàm tại runtime. Đây là trường hợp tương đối rõ để xóa sau khi xác nhận không có công cụ biến đổi mã đặc biệt dựa vào nó.

Tuy nhiên, so sánh với:

~~~typescript
function normalizeQuantity(quantity: number): number {
  if (quantity < 0) {
    auditInvalidQuantity(quantity);
    return 0;
  }

  return quantity;
}
~~~

Ở phiên bản thứ hai, `auditInvalidQuantity` là **side effect có thể quan trọng**. Không thể bỏ lệnh chỉ vì giá trị trả về sau cùng vẫn là `0`. Khi chẩn đoán mã dư thừa, cần xét **toàn bộ hành vi**, không chỉ return value.

Một trường hợp khác:

~~~typescript
function canCheckout(totalVnd: number, isActive: boolean): boolean {
  if (!isActive) return false;
  if (!isActive && totalVnd > 0) return false;
  return totalVnd >= 0;
}
~~~

Sau khi vượt qua điều kiện đầu, `isActive` chắc chắn bằng `true`, nên điều kiện thứ hai không thể đúng. Đây là ứng viên đơn giản để xóa **nếu không có side effect trong biểu thức**. Tuy nhiên, sửa điều kiện làm thay đổi cách xử lý các giá trị không phải số chuẩn có thể cần thêm test nếu dữ liệu đầu vào không được bảo đảm. Ví dụ nhỏ giúp hiểu cơ chế; không nên tổng quát thành “mọi nhánh bị analyzer cảnh báo đều an toàn xóa trong mọi hệ thống”.

## 4. Tình huống xuyên suốt: chính sách phí vận chuyển cũ

Giả sử ứng dụng thương mại điện tử có quy tắc miễn phí vận chuyển tiêu chuẩn cho thành viên `GOLD`. Hệ thống đã từng có hai phiên bản chính sách:

| Chính sách | Điều kiện miễn phí vận chuyển tiêu chuẩn | Thời điểm áp dụng minh họa |
| --- | --- | --- |
| **v1** | `GOLD` và giá trị đơn sau giảm từ 300.000 VND | Đơn được chốt trước ngày chuyển chính sách |
| **v2** | `GOLD` và giá trị đơn sau giảm từ 500.000 VND | Đơn được chốt từ ngày chuyển chính sách |

Trong cả hai phiên bản giả định, dịch vụ `EXPRESS` không được miễn phí. Đây là ví dụ học tập, không phải chính sách của một doanh nghiệp thật.

### 4.1. Code trước khi kết thúc rollout

~~~typescript
type MemberTier = "REGULAR" | "GOLD";
type DeliveryType = "STANDARD" | "EXPRESS";

type ShippingFacts = Readonly<{
  tier: MemberTier;
  deliveryType: DeliveryType;
  afterDiscountVnd: number;
  baseFeeVnd: number;
}>;

function shippingFeeV1(facts: ShippingFacts): number {
  const free =
    facts.tier === "GOLD" &&
    facts.deliveryType === "STANDARD" &&
    facts.afterDiscountVnd >= 300_000;
  return free ? 0 : facts.baseFeeVnd;
}

function shippingFeeV2(facts: ShippingFacts): number {
  const free =
    facts.tier === "GOLD" &&
    facts.deliveryType === "STANDARD" &&
    facts.afterDiscountVnd >= 500_000;
  return free ? 0 : facts.baseFeeVnd;
}

function previewFee(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  return enableNewShippingPolicy
    ? shippingFeeV2(facts)
    : shippingFeeV1(facts);
}
~~~

Khi bật flag `enableNewShippingPolicy` cho toàn bộ khách mới, nhóm có thể nghĩ rằng `shippingFeeV1` đã chết. Nhưng điều đó chỉ chứng minh **đường preview của nhóm người dùng đã bật flag** dùng v2. Những vấn đề còn phải kiểm tra:

- Còn rollout cohort, đối tác, kênh bán hoặc phiên bản mobile nào dùng v1 không?
- Có thể tắt flag để rollback không?
- Một đơn đã được **báo giá bằng v1** nhưng thanh toán sau khi bật v2 phải dùng phiên bản nào?
- Có đơn lịch sử không lưu phí đã chốt nên phải tính lại theo v1 khi tái tạo chứng từ không?
- Job đối soát, hoàn tiền hoặc báo cáo có gọi `shippingFeeV1` theo phiên bản chính sách không?

### 4.2. Một tên “legacy” không chứng minh code đã chết

Cách định danh `shippingFeeV1` chỉ nói code thuộc chính sách cũ. Nó không nói có còn **nghĩa vụ nghiệp vụ** hay không. Một hệ thống có thể đã ngừng tính giá v1 cho đơn mới, nhưng vẫn cần đọc hoặc tái dựng dữ liệu theo v1 cho đơn lịch sử.

Vì vậy, nên phân biệt:

1. **Đường tạo quyết định mới**: tính phí cho giỏ hàng và đơn mới.
2. **Dữ liệu quyết định đã chốt**: tổng/phí cần được giữ như tại thời điểm xác nhận.
3. **Tái dựng lịch sử**: trường hợp phải phục hồi dữ liệu thiếu bằng chính sách có hiệu lực lúc đó.
4. **Compatibility**: các consumer cũ có hợp đồng gọi hoặc đọc phiên bản cũ.

Không xóa chung cả bốn vấn đề trong một PR chỉ vì đã bật v2.

## 5. Bản đồ đường chạy trước khi xóa

Đọc code từ các điểm vào và cấu trúc phụ thuộc:

~~~mermaid
flowchart TD
    A["Checkout preview"] --> F{"Feature flag"}
    F -->|"Đang dùng v2"| V2["Shipping policy v2"]
    F -->|"Cohort / rollback v1"| V1["Shipping policy v1"]
    B["Đơn đã chốt"] --> S["Shipping fee snapshot"]
    C["Tái dựng đơn thiếu snapshot"] --> H{"Policy version"}
    H -->|"v1"| V1
    H -->|"v2"| V2
    D["API / job / consumer cũ"] -. "Cần xác minh" .-> V1
~~~

Sơ đồ làm rõ: **xóa nhánh v1 khỏi preview** và **xóa toàn bộ hàm v1** là hai quyết định khác nhau. Có thể quyết định đầu tiên đã an toàn trong khi quyết định thứ hai chưa an toàn.

### Những nguồn caller cần xem

| Nguồn | Ví dụ | Vì sao tìm import tĩnh có thể bỏ sót? |
| --- | --- | --- |
| Code nội bộ | `previewFee`, `checkoutFee`, job hoàn tiền | Call graph tĩnh không nhất thiết bao quát runtime |
| Cấu hình / DI | Tên chiến lược được chọn bằng string hoặc token | Không import trực tiếp ở điểm gọi |
| Reflection / plugin | Load handler theo tên đăng ký | Được xác định lúc runtime |
| Route / RPC / queue | API v1, message event v1 | Caller ở hệ thống khác |
| Scheduled / batch job | Đối soát cuối tháng, job nhập dữ liệu cũ | Không chạy trong lần test thông thường |
| Feature flag | Nhánh bật/tắt hoặc cohort | Đường chạy thay theo cấu hình và người dùng |
| Consumer ngoài repository | Mobile, SDK, đối tác | Không thấy trong codebase hiện tại |
| Migration / dữ liệu lịch sử | Replayer, dữ liệu thiếu snapshot | Có thể chạy lại trong tình huống khôi phục |

Một dependency không được tham chiếu tĩnh chưa chắc không còn người dùng. Ngược lại, một method còn tham chiếu trong **test đã lỗi thời** không tự chứng minh production cần giữ. Cần xác định mục đích của từng tham chiếu.

## 6. Bằng chứng xóa mã: kết hợp nhiều loại nguồn

Không có một công cụ nào chứng minh tất cả mã chết trong ứng dụng động và phân tán. Kết luận nên dựa trên nhiều lớp bằng chứng.

| Nguồn bằng chứng | Điều có thể xác minh | Giới hạn |
| --- | --- | --- |
| Compiler / static analyzer | Đường không thể tới, biểu tượng không dùng ở vùng có thể phân tích | Gọi động, reflection, DI và consumer bên ngoài |
| Tìm kiếm caller | Lời gọi trực tiếp, import, route, test | Không thấy các lời gọi được dựng từ cấu hình |
| Test đặc trưng | Input/đầu ra, lỗi, side effect hiện hành | Test thiếu coverage không chứng minh an toàn |
| Integration/contract test | Hợp đồng giữa các thành phần và consumer đã có test | Không thay thế consumer ngoài chưa tham gia test |
| Log/trace/metric | Đường chạy đã xuất hiện trong khoảng quan sát | Không thấy traffic không chứng minh không có traffic tương lai |
| Feature flag/config | Cohort hiện đang dùng v1/v2, đường rollback | Có thể có môi trường chưa đồng bộ |
| Git history / tag/release | Thời điểm thêm, thay, deprecate mã và lý do | Một commit không cho thấy toàn bộ hành vi production |
| Dữ liệu/snapshot | Bản ghi nào cần phiên bản cũ | Không bảo đảm mọi bản ghi đều được hiểu đúng nếu schema thiếu version |
| Chủ sở hữu nghiệp vụ | Nghĩa vụ lưu trữ, luật, SLA, cam kết hỗ trợ | Cần chuyển thành điều kiện và test cụ thể |

### Bằng chứng âm tính đặc biệt dễ bị hiểu sai

- “Không thấy trong log 7 ngày” **không** chứng minh job cuối quý không cần.
- “`rg` không tìm thấy hàm” **không** chứng minh SDK ngoài repo không gọi.
- “Coverage 0%” **không** chứng minh tính năng không hoạt động; có thể thiếu test.
- “Flag 100%” **không** chứng minh không cần rollback hoặc bản deployment chưa cập nhật.
- “Đã có v2” **không** chứng minh v1 không cần cho dữ liệu lịch sử.
- “API đã deprecated” **không** chứng minh hợp đồng hỗ trợ đã kết thúc.

Bằng chứng âm tính nên được phát biểu có điều kiện, chẳng hạn: “Trong các môi trường đã kiểm tra, không ghi nhận yêu cầu v1 trong cửa sổ quan sát bao gồm cả kỳ batch; các consumer được hỗ trợ đã xác nhận nâng cấp”. Đây vẫn là **bằng chứng hỗ trợ** để người chịu trách nhiệm quyết định, không phải một định lý tuyệt đối.

## 7. Tại sao lịch sử phiên bản quan trọng?

Khi loại bỏ code, phải xét ít nhất hai loại lịch sử:

1. **Lịch sử mã và phát hành**: commit, PR, tag, release, migration, thời điểm flag thay đổi, lịch cập nhật consumer.
2. **Lịch sử dữ liệu và quy tắc nghiệp vụ**: bản ghi được tạo theo policy/schema/event version nào và có cần tái dựng hành vi đó không.

Hai loại này không đồng nghĩa. Một policy được thêm vào code từ tháng 5 có thể chỉ được bật trong production từ tháng 7. Một đơn được ghi vào tháng 6 có thể được tái dựng vào tháng 12. Không thể suy chính sách áp dụng chỉ từ ngày commit.

### 7.1. Timeline minh họa

| Mốc giả định | Sự kiện | Câu hỏi kiểm chứng |
| --- | --- | --- |
| R1 | `shippingFeeV1` là policy duy nhất | Đơn lịch sử lưu phí chốt chưa? |
| R2 | Bổ sung v2 sau feature flag | Có cohort hoặc môi trường nào dùng v1? |
| R3 | Bật v2 mặc định cho khách mới | Có yêu cầu rollback và đơn báo giá bằng v1 chưa hoàn tất? |
| R4 | Tất cả consumer mới dùng v2 | Dữ liệu lịch sử, job tái dựng và client cũ còn không? |
| R5 | Lấp dữ liệu thiếu, ngừng API cũ theo hợp đồng | Có đủ bằng chứng để loại bỏ v1 hoàn toàn chưa? |

**Lịch sử phiên bản là cơ sở đặt điều kiện xóa**, không phải lý do trì hoãn vô thời hạn. Nếu xác minh toàn bộ bản ghi đã có snapshot hợp lệ, không còn replay v1, mọi consumer đã hết hỗ trợ và rollback không yêu cầu v1, việc loại bỏ implementation cũ có thể hợp lý.

### 7.2. Xem commit theo nguyên nhân, không chỉ ngày

Các câu hỏi nên đặt khi đọc một PR cũ:

- Vì sao v2 được tạo? Sửa bug, đổi chính sách hay thay contract?
- v1 có còn là chính sách có ý nghĩa cho **kỳ lịch sử** không?
- Flag được tạo cho A/B testing, rollout hay emergency rollback?
- Việc chuyển sang v2 có kèm migration hay chỉ đổi đường tính giá?
- Có điều kiện sunset, release version hoặc thời hạn hỗ trợ đã thống nhất không?

Không nên đọc tên `legacy` như một tài liệu thay thế. Nếu thiếu ADR/ticket, cần hỏi chủ sở hữu nghiệp vụ về nghĩa của dữ liệu và chính sách.

## 8. Dữ liệu đã chốt phải được bảo vệ

Đối với đơn hàng đã xác nhận, điều quan trọng thường là **phí đã được chốt tại thời điểm đặt**, chứ không phải kết quả tính lại theo chính sách hiện tại.

Một model minh họa:

~~~typescript
type StoredOrder = Readonly<{
  id: string;
  shippingPolicyVersion: "v1" | "v2";
  shippingFeeSnapshotVnd: number | null;
  shippingFacts: ShippingFacts;
}>;

function getChargedShippingFeeVnd(order: StoredOrder): number {
  if (order.shippingFeeSnapshotVnd !== null) {
    return order.shippingFeeSnapshotVnd;
  }

  // Đây là đường phục hồi cho dữ liệu lịch sử thiếu snapshot.
  // Chỉ hợp lệ nếu dữ liệu đầu vào đủ để tái dựng đúng quy tắc cũ.
  switch (order.shippingPolicyVersion) {
    case "v1": return shippingFeeV1(order.shippingFacts);
    case "v2": return shippingFeeV2(order.shippingFacts);
  }
}
~~~

Trong thiết kế này, **snapshot là nguồn sự thật khi có dữ liệu**. Hàm `shippingFeeV1` vẫn được sử dụng bởi đường phục hồi nếu có bản ghi v1 thiếu snapshot.

Cần đặc biệt cẩn thận: `shippingFacts` được lưu có thể không đủ để tái dựng nếu dữ liệu đầu vào đã thay đổi, hoặc logic cũ phụ thuộc dịch vụ ngoài/tỷ giá tại thời điểm đó. Trong hệ thống thật, phải kiểm tra tính đủ của dữ liệu và phiên bản policy. Không nên tự động tính lại từ thông tin hiện tại rồi gọi đó là phí đã chốt.

### 8.1. Khi nào thật sự xóa được đường phục hồi?

Có thể cân nhắc khi:

- Xác minh không còn bản ghi hỗ trợ nào thiếu snapshot, hoặc đã migrate/backfill chính xác.
- Công cụ audit/replay không cần gọi trực tiếp policy cũ.
- Không có kênh import dữ liệu lịch sử nào tạo lại tình trạng thiếu snapshot.
- Bản ghi cũ còn đọc được và kiểm thử được sau khi bỏ fallback.
- Cam kết pháp lý, báo cáo/đối soát và cơ chế phục hồi đã được đáp ứng.

Nếu còn những trường hợp chưa rõ, **giữ fallback có kiểm soát** và đặt điều kiện loại bỏ cụ thể tốt hơn xóa vội.

## 9. Xóa theo từng phần: phân biệt phạm vi nhỏ và phạm vi lớn

Có ít nhất bốn cấp độ can thiệp, từ ít rủi ro đến ảnh hưởng rộng hơn:

| Cấp độ | Thao tác | Điều kiện tối thiểu |
| --- | --- | --- |
| **A — Nhánh cục bộ** | Bỏ điều kiện dư, lệnh unreachable | Chứng minh tương đương cả giá trị và side effect |
| **B — Đường dùng tính năng** | Bỏ một nhánh feature flag khỏi preview | Rollout đã hoàn tất, không cần cohort/rollback cũ |
| **C — API / middle layer** | Xóa wrapper deprecated hoặc endpoint cũ | Consumer và cam kết tương thích đã được xử lý |
| **D — Triển khai và dữ liệu lịch sử** | Xóa `shippingFeeV1` và replay/migration liên quan | Không còn nghĩa vụ tái dựng, lưu trữ hoặc rollback |

Một đợt refactoring có kiểm soát **không cần hoàn tất cả bốn cấp trong một PR**. Giữ lại cấp D dù đã xóa cấp B là kết quả hợp lý nếu lịch sử vẫn cần.

### Quy trình từng giai đoạn

~~~mermaid
flowchart TD
    A["Phát hiện code nghi dư thừa"] --> B["Ghi giả thuyết và phạm vi"]
    B --> C["Tìm caller + contract + lịch sử phiên bản"]
    C --> D{"Còn đường dùng hợp lệ?"}
    D -->|"Có / chưa rõ"| E["Giữ và ghi điều kiện sunset"]
    D -->|"Không, bằng chứng đủ"| F["Đặt test hành vi và hồi quy"]
    F --> G["Xóa một phần nhỏ"]
    G --> H["Typecheck + unit + integration + contract"]
    H --> I{"Có lỗi hoặc phụ thuộc chưa biết?"}
    I -->|"Có"| J["Khôi phục/điều tra và cập nhật giả thuyết"]
    I -->|"Không"| K["Giám sát theo kế hoạch rollout"]
    K --> L["Xem phần mã tiếp theo"]
~~~

Lưu ý: việc xóa code không nhất thiết có thể tự bật lại bằng flag vì **đường thực thi đã biến mất**. Kế hoạch rollback cần tương ứng với rủi ro phát hành: rollback binary, giữ wrapper tương thích trong thời gian chuyển đổi hoặc xác định rollback không còn cần thiết sau khi hợp đồng đã đóng.

## 10. Minh họa từng bước với nhánh preview

Giả sử đã xác minh:

- V2 áp dụng cho **mọi preview mới** ở các môi trường được hỗ trợ.
- Không còn cohort dùng v1 và quyết định rollout được ghi nhận.
- Đường rollback cho preview đã đóng theo chính sách phát hành.
- Những giao dịch đã chốt được xử lý qua snapshot/version riêng, không dựa vào tham số flag của preview.

Khi đó có thể thay:

~~~typescript
function previewFee(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  return enableNewShippingPolicy
    ? shippingFeeV2(facts)
    : shippingFeeV1(facts);
}
~~~

bằng:

~~~typescript
function previewFee(facts: ShippingFacts): number {
  return shippingFeeV2(facts);
}
~~~

Đây là hai **phiên bản thay thế** của cùng một hàm, không đặt đồng thời trong một file TypeScript. Vẫn có thể **giữ `shippingFeeV1`** để phục vụ dữ liệu lịch sử trong `getChargedShippingFeeVnd`.

### 10.1. Điều gì thay đổi trong PR này?

- Xóa tham số cờ `enableNewShippingPolicy` khỏi API **nội bộ** của `previewFee`.
- Xóa nhánh chọn v1/v2 tại preview.
- Cập nhật các caller và test của preview.
- Không tự xóa hàm v1 nếu còn đường truy cập khác.
- Không tự đổi request/response JSON của public API nếu cờ không thuộc public contract.

Nếu flag có liên quan tới client hoặc SDK công khai, loại bỏ tham số đó có thể là breaking change. Cần phiên bản, adapter hoặc giai đoạn tương thích riêng.

### 10.2. Test xác nhận hành vi hiện tại

~~~typescript
describe("preview shipping policy after rollout", () => {
  const baseFacts: ShippingFacts = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 500_000,
    baseFeeVnd: 25_000,
  };

  it("makes standard shipping free at 500000", () => {
    expect(previewFee(baseFacts)).toBe(0);
  });

  it("does not make standard shipping free below threshold", () => {
    expect(previewFee({
      ...baseFacts,
      afterDiscountVnd: 499_999,
    })).toBe(25_000);
  });

  it("does not make express shipping free", () => {
    expect(previewFee({
      ...baseFacts,
      deliveryType: "EXPRESS",
    })).toBe(25_000);
  });
});
~~~

Những test này bảo vệ chính sách v2 của preview, không đủ để kết luận đường lịch sử v1 đã an toàn xóa. Cần một bộ test độc lập cho dữ liệu đã chốt.

### 10.3. Test xác nhận phí đơn lịch sử không bị thay đổi

~~~typescript
describe("stored order shipping fee", () => {
  const historicalFacts: ShippingFacts = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 350_000,
    baseFeeVnd: 25_000,
  };

  it("prefers charged fee snapshot", () => {
    const order: StoredOrder = {
      id: "order-old",
      shippingPolicyVersion: "v1",
      shippingFeeSnapshotVnd: 0,
      shippingFacts: historicalFacts,
    };

    expect(getChargedShippingFeeVnd(order)).toBe(0);
  });

  it("uses v1 only for an explicitly versioned missing snapshot", () => {
    const order: StoredOrder = {
      id: "order-needs-recovery",
      shippingPolicyVersion: "v1",
      shippingFeeSnapshotVnd: null,
      shippingFacts: historicalFacts,
    };

    expect(getChargedShippingFeeVnd(order)).toBe(0);
    // Theo chính sách v2, cùng facts này sẽ tốn 25000 VND.
  });
});
~~~

Điểm đáng chú ý: tại mức `350_000`, v1 miễn phí còn v2 không miễn. Nếu nhóm xóa v1 và tính lại mọi đơn bằng v2, test thứ hai sẽ phát hiện sai. Test không thay thế việc kiểm tra dữ liệu lịch sử thật nhưng thể hiện rõ **nghĩa của policy version**.

## 11. Test đặc trưng và test theo yêu cầu mới

Đối với việc loại bỏ mã, cần phân biệt ba mục đích kiểm thử.

### 11.1. Characterization test: hệ thống hiện làm gì?

Khi đoạn code cũ ít tài liệu hoặc có các xử lý lạ, tạo test ghi lại hành vi hiện tại ở các trường hợp tiêu biểu:

- Giá trị trả về và cấu trúc dữ liệu.
- Exception và mã lỗi.
- Thứ tự các thao tác có side effect.
- Dữ liệu lịch sử và trường hợp biên.
- Retry, timeout, idempotency khi code liên quan tích hợp.

Characterization test **không tự khẳng định hành vi hiện tại là đúng**; nó giúp nhận biết khi refactoring vô tình thay đổi hành vi.

### 11.2. Contract test: consumer đang được hứa điều gì?

Một API đã được sử dụng có thể cam kết tên endpoint, field JSON, mã trạng thái hoặc lỗi. Test hợp đồng giúp phát hiện khi xóa wrapper, DTO hay event version làm consumer cũ bị gãy.

Đặc biệt với hệ thống phân tán, cần xác minh **producer/consumer nhiều phiên bản** có thể hoạt động trong quá trình triển khai lệch thời điểm. Việc test trong cùng repository không đủ nếu có consumer ngoài repo.

### 11.3. Acceptance test: sau thay đổi, hệ thống phải làm gì?

Khi mục tiêu là **ngừng hỗ trợ** một tính năng, hành vi mong muốn có thể thay đổi. Chẳng hạn một endpoint v1 sẽ trả mã lỗi rõ ràng thay vì phản hồi cũ, hoặc không còn xuất hiện sau phiên bản major mới. Đây không phải refactoring thuần; cần acceptance criteria, thông báo và test cho chính sách deprecation/sunset.

Không nên sửa test cũ để tất cả đều xanh nếu test đó đang bắt một **nghĩa vụ hợp đồng còn hiệu lực**. Cũng không nên giữ mã vô thời hạn chỉ vì một test lỗi thời không còn ứng với sản phẩm được hỗ trợ.

## 12. Khi nào xóa một hàm, class hoặc module?

Đề xuất xóa phải nêu rõ mức độ bằng chứng. Một mẫu ngắn:

| Trường | Câu trả lời mẫu |
| --- | --- |
| Mã định xóa | Nhánh v1 trong `previewFee` |
| Lý do | Rollout v2 cho mọi preview mới đã hoàn tất |
| Nơi dùng còn lại | `getChargedShippingFeeVnd` vẫn có thể dùng `shippingFeeV1` |
| Bằng chứng | Cấu hình flag, caller, test preview, xác nhận của nhóm rollout |
| Phạm vi xóa lần này | Chỉ branch và tham số flag tại preview |
| Hành vi bảo vệ | Phí v2 ở các ngưỡng; dữ liệu lịch sử không đổi |
| Điều chưa xóa | Hàm v1 và logic xử lý order thiếu snapshot |
| Rủi ro | Caller cũ truyền tham số flag; rollout lệch môi trường |
| Kiểm chứng | Typecheck, test unit/contract, đánh giá deployment |
| Điều kiện xem tiếp | Kết thúc nghĩa vụ replay v1 và hoàn tất backfill |

Phiếu như vậy giúp review kiểm tra một thay đổi cụ thể. “Xóa vì code không dùng” không đủ mô tả khi có nhiều nguồn caller.

### Khi cân nhắc xóa class cũ

Một class `LegacyOrderManager` sau refactor có thể chỉ chuyển tiếp lời gọi sang use case mới. Nếu không còn caller hợp lệ và không bảo vệ contract, có thể dùng **Remove Middle Man** hoặc **Inline Class**. Nhưng nếu class là facade cho SDK đã phát hành, việc xóa cần kế hoạch tương thích. Số dòng ít hay tỷ lệ method chuyển tiếp cao không tự chứng minh nó thừa.

## 13. Feature flag: dọn cấu hình không giống dọn logic

Một feature flag có thể ở các trạng thái:

- **Rollout:** chỉ một số cohort dùng nhánh mới.
- **Experiment:** hai nhánh được so sánh theo tiêu chí đo.
- **Operational kill switch:** có thể tắt khẩn cấp khi bên ngoài gặp sự cố.
- **Entitlement:** nhánh phụ thuộc quyền/sản phẩm người dùng.
- **Migration flag:** chuyển luồng hoặc schema theo từng giai đoạn.

Chỉ một số flag được tạo ra **để xóa khi rollout kết thúc**. Flag là kill switch có thể cần tồn tại lâu dài; flag entitlement biểu diễn khác biệt sản phẩm, không phải code chết.

### Quy trình dọn flag tạm

1. Xác nhận flag thuộc loại **tạm**, có chủ sở hữu và mục tiêu kết thúc.
2. Thu thập cấu hình ở **mọi môi trường và cohort** nằm trong phạm vi hỗ trợ.
3. Kiểm tra tình huống offline, replay, job và rollback.
4. Bảo vệ nhánh còn lại bằng test.
5. Xóa nhánh cũ và các lời gọi đọc flag trong phạm vi được duyệt.
6. Xóa cấu hình flag, dashboard hoặc tài liệu **chỉ khi không còn consumer**.
7. Quan sát sau phát hành và kiểm tra điều kiện sunset của phần mã liên quan.

Nếu chỉ xóa điều kiện trong code mà để hàng loạt cấu hình flag không còn người dùng, ta tạo thêm cấu trúc dư thừa. Nhưng nếu xóa cả cấu hình và telemetry quá sớm, sẽ mất tín hiệu để chứng minh những consumer cuối cùng đã chuyển.

## 14. API, SDK và hợp đồng nhiều phiên bản

Một exported function hoặc endpoint đã deprecated không tự trở thành dead code. Cần làm rõ:

- **Phiên bản nào còn được hỗ trợ?**
- Có thiết bị/mobile client không tự cập nhật không?
- Có đối tác hoặc batch consumer gọi định kỳ không?
- Public API đã có thông báo sunset hoặc major version đúng cam kết chưa?
- Có feature hoặc dữ liệu nào chỉ tồn tại ở một môi trường không?
- Cách phản hồi với client cũ là tiếp tục tương thích, trả lỗi có hướng dẫn hay bỏ endpoint?

Có thể giữ wrapper tạm thời:

~~~typescript
// API nội bộ mới.
function calculateCurrentFeeVnd(facts: ShippingFacts): number {
  return shippingFeeV2(facts);
}

/** @deprecated Di chuyển sang calculateCurrentFeeVnd. */
function calculatePreviewFeeLegacyVnd(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  // Chỉ là ví dụ wrapper tương thích nếu hợp đồng đã quyết định
  // rằng tham số cờ không còn ảnh hưởng kết quả.
  void enableNewShippingPolicy;
  return calculateCurrentFeeVnd(facts);
}
~~~

**Cảnh báo về ngữ nghĩa:** wrapper này **không giữ hành vi cũ khi `enableNewShippingPolicy = false`**. Vì vậy nó chỉ có thể dùng nếu hợp đồng hiện hành đã cho phép ngừng nhánh v1, và cần test/ghi rõ việc tham số bị bỏ qua. Nếu còn consumer được quyền chọn v1, wrapper trên là **breaking behavior** và không an toàn. Đừng dùng tên “compatibility” để che một thay đổi hành vi.

Một wrapper tương thích thật sự có thể phải giữ nhánh v1 cho tới khi hết thời hạn hỗ trợ, hoặc version API mới thay vì giả vờ rằng tham số cũ vẫn còn nghĩa. Sự lựa chọn phải dựa trên **cam kết hợp đồng**, không vào mong muốn giảm dòng mã.

## 15. Test khi xóa đường lỗi và các nhánh hiếm

Những nhánh hiếm thường là nơi rủi ro cao: retry thanh toán, lỗi khóa kho, dữ liệu không hợp lệ, timeout, fallback kết nối hoặc hành vi cứu hộ thủ công.

Ví dụ:

~~~typescript
async function capturePayment(
  gateway: PaymentGateway,
  request: PaymentRequest
): Promise<PaymentResult> {
  try {
    return await gateway.capture(request);
  } catch (error) {
    if (isRetryable(error)) {
      return gateway.capture(request); // Luồng retry giả định.
    }
    throw error;
  }
}
~~~

Code trên chỉ minh họa sự tồn tại của nhánh retry, **không phải triển khai thanh toán an toàn**: retry trong thực tế cần idempotency key, phân biệt lỗi kết quả chưa biết, giới hạn số lần thử và policy từ nhà cung cấp.

Nếu hệ thống chưa ghi nhận exception nào trong vài tháng, không được tự kết luận `catch` là mã chết. Đường lỗi có thể là **hợp đồng phục hồi** của hệ thống. Nếu muốn xóa retry cũ vì gateway mới đã sở hữu retry, cần chứng minh retry không xảy ra hai lần, chính sách lỗi tương đương và các trường hợp timeout được xử lý.

### Test điều nên bảo vệ

- Lỗi tạm thời thực sự có thể retry theo policy.
- Không retry lỗi bị từ chối vĩnh viễn.
- Có idempotency để không tạo hai lần thu tiền.
- Lỗi trạng thái không chắc chắn không được giả định là thất bại an toàn để thu tiếp.
- Kết quả và side effect của luồng lỗi vẫn đúng sau khi thay implementation.

Mục tiêu không phải giữ mọi `catch`, mà là **xóa dựa trên bằng chứng trách nhiệm được thay thế ở đâu**.

## 16. Bảo vệ dữ liệu và quy định lưu trữ

Mã liên quan tới dữ liệu lịch sử đôi khi hiếm khi chạy nhưng vẫn bắt buộc giữ, chẳng hạn:

- Hàm đọc schema v1 của sự kiện đã lưu.
- Bộ giải mã bản ghi archive.
- Converter dùng trong khôi phục backup.
- Quy tắc tính lại số liệu theo phiên bản khi có yêu cầu kiểm toán.
- Job reprocessing các thông điệp từ dead-letter queue.
- API trích xuất dữ liệu theo định dạng cũ còn trong cam kết.

Nếu muốn bỏ một parser phiên bản cũ, phải biết còn **dữ liệu nào có thể xuất hiện lại**. Sự kiện được replay từ archive hoặc job cuối quý có thể kích hoạt một đường mà các dashboard traffic bình thường không thấy.

### Xóa implementation hay chỉ xóa đường tạo dữ liệu mới?

Ví dụ: hệ thống ngừng **ghi event v1** nhưng còn event v1 trong archive. Có thể xóa **producer v1** trước khi xóa **consumer v1**. Hai quyết định cần test, mốc hỗ trợ và dữ liệu khác nhau.

~~~mermaid
flowchart LR
    A["Producer mới"] --> V2["Event v2"]
    B["Archive cũ"] --> V1["Event v1"]
    V2 --> C["Consumer hiện tại"]
    V1 --> D["Parser v1 / migration"]
    D --> C
~~~

Không nên xóa `Parser v1` cho đến khi có bằng chứng rằng archive đã được chuyển đổi, đã hết hạn lưu trữ hoặc không còn hỗ trợ replay theo yêu cầu hợp lệ.

## 17. Đo tác động thay đổi và lợi ích sau khi xóa

Sau refactoring, đừng chỉ báo “đã giảm 1.200 dòng code”. Những tín hiệu quan trọng hơn:

| Tín hiệu | Câu hỏi đánh giá | Giới hạn |
| --- | --- | --- |
| **Số đường thực thi** | Một use case có còn hai đường policy cần bảo trì không? | Đường fallback hợp lệ không nên xóa chỉ để giảm số lượng |
| **Change coupling** | Mỗi ticket có còn phải sửa cả wrapper và implementation không? | Cùng sửa vì contract vẫn có thể là hợp lý |
| **Số API/dependency cũ** | Caller đã đến đúng nơi sở hữu trách nhiệm chưa? | Một facade ổn định có thể đáng giữ |
| **Độ khó test** | Test có cần dựng fixture/flag không liên quan nữa không? | Không được bỏ test hành vi có ý nghĩa |
| **Lỗi sau rollout** | Có lỗi parse, replay, 404, mismatch fee không? | Không có lỗi trong ngắn hạn chưa chứng minh an toàn vĩnh viễn |
| **Thời gian review/debug** | Dễ tìm nguồn quyết định và đường chạy hơn không? | Phụ thuộc kinh nghiệm nhóm và ticket |
| **Giá trị dữ liệu lịch sử** | Các bản ghi vẫn đọc/đối soát đúng không? | Cần test bằng dữ liệu đại diện, không chỉ mock |

LOC, unused warnings, coverage và tần suất gọi giúp **chọn ứng viên**. Quyết định xóa vẫn cần ngữ cảnh và hợp đồng.

## 18. Những bẫy điển hình

### 18.1. Đếm số lần dùng trong IDE rồi xóa

IDE có thể không thấy reflection, DI, plugin, route, template, consumer ngoài hoặc config tạo symbol bằng chuỗi. Xác minh các ranh giới runtime.

### 18.2. Xóa feature flag trong khi còn đường rollback

Rollout 100% không đồng nghĩa đường rollback đã bị loại bỏ khỏi kế hoạch vận hành. Kiểm tra quyết định của người sở hữu rollout và phiên bản triển khai thực tế.

### 18.3. Tính lại đơn lịch sử bằng policy mới

Đơn đã chốt phải được hiểu theo snapshot hoặc policy hiệu lực của thời điểm đó. Xóa v1 mà chưa xác minh dữ liệu có thể làm sai chứng từ và hoàn tiền.

### 18.4. Dùng coverage 0% làm bằng chứng dead code

Nhánh lỗi, job định kỳ, đường quản trị có thể chưa được test. Coverage 0% trước hết cho biết **thiếu bằng chứng kiểm thử**.

### 18.5. Xóa cả một module khi chỉ một nhánh thừa

Có thể xóa branch preview v1 an toàn, trong khi parser archive và historical policy vẫn cần tồn tại. Chia phạm vi để review rõ và có rollback phù hợp.

### 18.6. “Dọn test” bằng cách xóa mọi assertion về hành vi cũ

Test về dữ liệu lịch sử hoặc compatibility còn hiệu lực không phải rác. Chỉ bỏ test khi hợp đồng được chủ sở hữu xác nhận đã hết hỗ trợ.

### 18.7. Coi log không có traffic là chứng minh không ai dùng

Khoảng quan sát có thể không bao gồm chu kỳ tháng/quý/năm, sự cố, offline client hoặc tác vụ chạy thủ công. Cần quy định phạm vi và thời gian phù hợp với nguồn traffic thật.

### 18.8. Giữ mã cũ mãi vì sợ rủi ro

Nếu không định nghĩa điều kiện sunset, hệ thống tiếp tục mang nhiều đường logic không còn cần thiết. Việc giữ mã phải có lý do, chủ sở hữu và kế hoạch xem lại.

### 18.9. Trộn thay đổi chính sách với xóa dead code

Nếu xóa v1 đồng thời sửa điều kiện miễn phí ship v2, không thể quy một test thất bại về đâu. Tách refactor bảo toàn hành vi và thay đổi chính sách có tiêu chí chấp nhận riêng.

### 18.10. Xóa public API mà không quản lý phiên bản

Deprecated chỉ thông báo hướng chuyển, không tự xóa nghĩa vụ hỗ trợ. Dùng contract test và quy tắc versioning/triển khai đã cam kết.

## 19. Liên hệ với các code smell trong module

| Code smell | Khi xóa mã theo từng phần có thể cải thiện gì? | Cần cẩn thận điều gì? |
| --- | --- | --- |
| **Long Method** | Bỏ nhánh thật sự unreachable làm luồng chính rõ hơn | Nhánh hiếm có thể bảo vệ lỗi và side effect quan trọng |
| **Large Class** | Xóa chức năng đã được chuyển sang class mới, giảm lý do thay đổi | Lớp facade/adapter mỏng vẫn có trách nhiệm riêng |
| **Duplicate Code** | Xóa bản sao không còn người dùng, giữ một nguồn policy thật sự chung | Hai policy theo thời điểm hoặc domain khác nhau có thể cần sống riêng |
| **Feature Envy** | Sau khi chuyển logic về đúng đối tượng, lớp cũ có thể chỉ còn delegator | Kiểm tra hợp đồng trước khi xóa wrapper |
| **Shotgun Surgery** | Bỏ tầng chuyển tiếp thừa có thể giảm số nơi phải sửa khi đổi chữ ký | Nhiều file được sửa do contract hợp lệ chưa chắc là smell |

### Phân biệt mã dư thừa với kiến thức nghiệp vụ được version hóa

Hai hàm `shippingFeeV1` và `shippingFeeV2` có thể gần như trùng cấu trúc nhưng **khác ngưỡng miễn phí** và khác phạm vi hiệu lực. Gộp hai hàm thành hàm mới mà xóa thông tin phiên bản có thể phá dữ liệu lịch sử.

Ngược lại, nếu cả preview và checkout của **đơn mới cùng phiên bản** sao chép đúng một quy tắc, việc giữ hai bản đó có thể gây **Duplicate Code** và sai lệch khi thay đổi. Chỉ nên hợp nhất hoặc xóa khi đã xác định **ai sở hữu cùng một tri thức**.

## 20. Bài tập thực hành

### Bài A — Lệnh không thể tới

Một hàm `return` xong rồi mới `console.log(...)`. Analyzer cảnh báo lệnh sau không thể chạy.

**Câu hỏi:** Có thể xóa luôn không?

**Gợi ý:** Đây là trường hợp unreachable rõ, thường có thể xóa. Xác minh không có công cụ biến đổi mã đặc thù dựa vào đoạn đó và chạy test/typecheck phù hợp; không suy rộng sang các nhánh lỗi chỉ hiếm khi xảy ra.

### Bài B — Không có import nhưng có plugin

`LegacyExportHandler` không có import tĩnh, nhưng runtime load handler qua tên cấu hình `legacy-export`.

**Gợi ý:** Không phải dead code chỉ dựa vào tìm kiếm import. Cần kiểm tra registry, cấu hình, job và người dùng thực; có thể migrate hoặc sunset plugin trước khi xóa.

### Bài C — Feature flag bật cho mọi người

Cờ `newShippingPolicy` đã bật 100% trong hai tuần, nhưng nhóm trực vận hành còn dùng nó để rollback nếu gateway lỗi.

**Gợi ý:** Chưa thể tự xóa đường v1. Cần xác minh chức năng rollback, tính phụ thuộc của policy v1 với gateway và quyết định sunset được phê duyệt.

### Bài D — Đơn lịch sử thiếu snapshot

Đơn v1 giá trị sau giảm 350.000đ, `GOLD`, `STANDARD`, không có snapshot phí. V1 miễn phí, v2 thu 25.000đ.

**Gợi ý:** Xóa v1 và tính lại bằng v2 sẽ đổi nghĩa dữ liệu lịch sử. Cần giữ historical policy hoặc backfill chính xác từ dữ liệu/nguồn có đủ bằng chứng rồi mới xem xét loại bỏ.

### Bài E — Deprecated API còn client cũ

`/api/v1/order` đã deprecated nhưng có ứng dụng mobile offline lâu ngày và đối tác gọi theo lịch quý.

**Gợi ý:** Chưa đủ bằng chứng xóa. Xác định nghĩa vụ hỗ trợ, telemetry, release, cơ chế cập nhật hoặc phản hồi lỗi theo hợp đồng trước khi sunset.

### Bài F — Coverage 0%

Một nhánh xử lý lỗi kết nối kho có coverage 0%. Trong production chưa từng xảy ra lỗi này trong một tuần.

**Gợi ý:** Không thể kết luận mã chết. Cần test lỗi có kiểm soát, kiểm tra chính sách retry/bù trừ và chu kỳ sự cố; nếu chức năng đã được giao cho tầng khác, chứng minh nó thay thế đầy đủ.

### Bài G — Chỉ nên xóa một phần nào?

`previewFee` còn flag v1/v2; mọi preview dùng v2. `getChargedShippingFeeVnd` vẫn dùng v1 cho đơn lịch sử thiếu snapshot.

**Gợi ý:** Có thể xem xét xóa nhánh flag khỏi preview nếu rollout/rollback đã đóng, nhưng **không xóa toàn bộ `shippingFeeV1`** cho tới khi xử lý dữ liệu lịch sử.

### Bài H — Mã cũ giữ compatibility nhưng không có kế hoạch

`LegacyOrderManager` chỉ chuyển tiếp tới `PlaceOrderUseCase`; team nói “giữ để an toàn” nhưng không có danh sách consumer và không biết khi nào xóa.

**Gợi ý:** Kiểm kê consumer, DI, API và phiên bản; viết test contract; đặt chủ sở hữu và điều kiện sunset. Nếu không còn trách nhiệm/hợp đồng, `Remove Middle Man` có thể phù hợp.

## 21. Checklist trước khi xóa

- [ ] Tôi phân loại rõ đoạn đang xét: unreachable, unused, redundant, obsolete, deprecated, dormant hay dữ liệu lịch sử.
- [ ] Tôi nêu giả thuyết có thể kiểm chứng về **đường chạy và trách nhiệm** của đoạn mã.
- [ ] Tôi đã tìm caller tĩnh và những đường động liên quan: DI, reflection, plugin, route, event, job.
- [ ] Tôi biết phạm vi **consumer và phiên bản còn được hỗ trợ**.
- [ ] Tôi kiểm tra **feature flag**, rollout cohort, môi trường triển khai và nghĩa vụ rollback.
- [ ] Tôi đọc **Git history / PR / release** để hiểu nguyên nhân thêm và thay mã.
- [ ] Tôi xác minh **schema/policy version** và dữ liệu lịch sử còn cần đọc hoặc replay không.
- [ ] Tôi có test đặc trưng cho hành vi quan trọng, cả lỗi và side effect nếu liên quan.
- [ ] Tôi có test contract khi xóa API, event hoặc wrapper còn consumer.
- [ ] Tôi tách thay đổi **refactoring bảo toàn hành vi** khỏi sửa bug và thay chính sách.
- [ ] Tôi xóa **một phạm vi nhỏ nhất có thể xác minh**, không xóa toàn bộ module theo cảm tính.
- [ ] Tôi chạy typecheck, unit, integration/contract test phù hợp và xem diff.
- [ ] Tôi biết cách phát hành, theo dõi lỗi và rollback tương ứng với phạm vi xóa.
- [ ] Tôi ghi lại **lý do giữ phần mã chưa thể xóa** và điều kiện xem xét lại.
- [ ] Tôi đánh giá thành công qua độ rõ trách nhiệm và chi phí thay đổi, không chỉ số dòng giảm.

## 22. Kết luận

**Loại bỏ mã chết và dư thừa là một bài toán quản lý bằng chứng và vòng đời hợp đồng, không chỉ là thao tác xóa dòng code.** Một nhánh sau `return` và một policy cũ dùng cho dữ liệu lịch sử không thể được xử lý bằng cùng một mức độ kiểm tra. Tìm kiếm tham chiếu, coverage, telemetry, lịch sử Git và trạng thái feature flag đều có giá trị, nhưng mỗi nguồn chỉ phản ánh một phần của hệ thống.

Cách làm an toàn là **xác định đường chạy nào đã hết vai trò, bảo vệ hành vi bằng test, loại bỏ từng phần nhỏ và xem lại dữ liệu/consumer theo phiên bản**. Có những trường hợp nên xóa ngay một nhánh cục bộ; cũng có trường hợp cần giữ adapter hay historical policy có chủ đích cho đến khi nghĩa vụ cuối cùng kết thúc. Refactoring tốt làm ranh giới trách nhiệm rõ hơn và giảm chi phí bảo trì mà không làm mất hành vi vẫn còn được cam kết.
