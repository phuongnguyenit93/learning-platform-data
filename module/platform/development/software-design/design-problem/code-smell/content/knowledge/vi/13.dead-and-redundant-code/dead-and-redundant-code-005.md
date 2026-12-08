# Đối chiếu cờ tính năng, đường chạy cũ và yêu cầu tương thích

Trong một hệ thống sống lâu, mã xử lý phiên bản cũ có thể tồn tại cạnh phiên bản mới: một cờ tính năng (*feature flag*) chọn nhánh, một API `v1` vẫn phục vụ client cũ, một job chạy lịch sử cần hiểu dữ liệu định dạng trước đây, hoặc một công tắc khẩn cấp có thể đưa hệ thống quay lại cách làm cũ. Những đoạn mã đó trông như **Dead Code** hoặc **Redundant Code**, nhưng xóa vội có thể khiến một nhóm người dùng mất tính năng hoặc làm hệ thống không còn phương án khôi phục.

Ngược lại, giữ mọi cờ và nhánh cũ mãi mãi cũng có chi phí: thêm đường chạy phải đọc, thêm tổ hợp cần kiểm thử, quy tắc bị nhân đôi và tăng nguy cơ **Shotgun Surgery** khi sửa một chính sách. Trong chương **Mã chết và dư thừa** thuộc học phần Code Smell, cách làm là **đối chiếu bằng chứng** từ mã, cấu hình, luồng sử dụng, test và yêu cầu tương thích trước khi gỡ bỏ. Không coi số dòng thừa hoặc công cụ báo “unused” là bằng chứng duy nhất.

Bài học giúp bạn:

- Phân biệt mã không thể tới, mã chưa thấy được gọi, nhánh bị tắt và mã cố ý duy trì cho tương thích.
- Lập bản đồ cờ tính năng, đường chạy cũ, API/client, dữ liệu đã lưu và khả năng rollback.
- Đánh giá liệu bỏ một nhánh là **refactoring giữ hành vi** hay **chuyển đổi hành vi có chủ ý**.
- Thiết kế test, quan sát vận hành và thứ tự dọn dẹp an toàn.
- Biết khi nào một lớp hoặc wrapper cũ rất nhỏ vẫn có giá trị, và khi nào nó thực sự nên được xóa.

## 1. Cùng trông “không dùng”, nhưng bản chất rất khác

| Trường hợp | Ví dụ | Điều phải xác minh trước khi xóa |
| --- | --- | --- |
| **Unreachable code** | `return` chắc chắn kết thúc hàm trước một câu lệnh | Các nhánh compile/runtime và ngữ cảnh thực thi có đúng như giả định không? |
| **Unused symbol** | Một hàm nội bộ không có lời gọi tĩnh | Có gọi động, reflection, cấu hình DI, script, plugin hoặc entry point bên ngoài không? |
| **Feature-flagged path** | `flag ? newPricing() : legacyPricing()` | Flag có thể đổi theo tenant, request, môi trường, kill switch hoặc rollback không? |
| **Compatibility path** | `GET /v1/quote` vẫn trả định dạng cũ | Client đã nâng cấp hết chưa? Có hợp đồng hỗ trợ, SLA hoặc phụ thuộc đối tác không? |
| **Migration path** | Bộ đọc bản ghi cũ để nâng cấp schema | Có dữ liệu lịch sử, job replay, backup hoặc import chưa xử lý không? |
| **Fallback / disaster recovery** | Dùng provider dự phòng khi provider chính lỗi | Đường fallback vẫn là một biện pháp an toàn cần thiết hay đã được thay bằng cơ chế khác? |
| **Trùng logic thực sự** | Hai hàm nội bộ cùng triển khai một chính sách, thay đổi cùng nhau | Đã chứng minh cùng ngữ nghĩa và đủ test để gom/xóa chưa? |

Một symbol **không có reference qua tìm kiếm mã nguồn** chưa chắc không có người sử dụng. Một nhánh `if (false)` có thể được loại bỏ bởi compiler ở một build, nhưng nguồn của điều kiện có thể khác ở build khác. Một endpoint không có traffic trong tuần vừa rồi có thể vẫn được gọi cuối tháng khi đối soát.

Để tránh nhận định quá rộng, nên tách ba câu hỏi:

1. **Có thể chạy được không?** Xét mọi phiên bản build, runtime, cấu hình và đường vào.
2. **Có còn ai cần chạy không?** Xét người dùng, job, client cũ, dữ liệu lịch sử, hợp đồng và phương án phục hồi.
3. **Nếu bỏ đi thì hành vi nào thay đổi?** Xét kết quả nghiệp vụ, lỗi, tác dụng phụ, độ sẵn sàng và nghĩa vụ tương thích.

Chỉ khi trả lời đủ ba câu hỏi và đánh giá rủi ro, ta mới biết nên xóa ngay, trì hoãn, giữ lâu dài hay thay bằng một lớp tương thích mỏng.

## 2. Ví dụ xuyên suốt: chính sách phí giao hàng cũ và mới

Giả sử hệ thống checkout của một cửa hàng đang chuyển từ phí giao hàng **v1** sang **v2**. Hợp đồng đơn giản **chỉ dành cho ví dụ**:

- Tiền hàng `subtotalVnd` là **số nguyên không âm tính bằng VND**, nằm trong miền số nguyên an toàn JavaScript.
- Nếu tiền hàng đạt **500.000 VND trở lên**, cả v1 và v2 đều miễn phí giao hàng.
- Nếu tiền hàng dưới ngưỡng, v1 thu **30.000 VND**, còn v2 thu **20.000 VND**.
- Phí được trả về bằng số nguyên VND; dữ liệu không hợp lệ ném `INVALID_SUBTOTAL`.
- Một feature flag `useShippingV2` quyết định đường checkout chạy v2 hay v1.
- Endpoint báo giá v1 đã công bố cho một số client cũ vẫn phải giữ đúng **quy tắc 30.000 VND** cho đến khi hợp đồng này kết thúc.

Trong thực tế, phí giao hàng có thể phụ thuộc vùng, trọng lượng, nhà vận chuyển, mã ưu đãi và thuế. Ta cố ý bỏ các yếu tố đó để tập trung vào **vòng đời cờ tính năng và yêu cầu tương thích**.

Các hàm tính giá:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function legacyShippingFeeVnd(subtotalVnd: number): number {
  requireSubtotalVnd(subtotalVnd);
  return subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND ? 0 : 30_000;
}

function shippingFeeV2Vnd(subtotalVnd: number): number {
  requireSubtotalVnd(subtotalVnd);
  return subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND ? 0 : 20_000;
}
```

Ban đầu, checkout có hai nhánh:

```ts
type CheckoutContext = Readonly<{
  useShippingV2: boolean;
}>;

function quoteCheckoutBefore(
  subtotalVnd: number,
  context: CheckoutContext
): number {
  return context.useShippingV2
    ? shippingFeeV2Vnd(subtotalVnd)
    : legacyShippingFeeVnd(subtotalVnd);
}

// Endpoint v1 dùng riêng quy tắc cũ, không đi qua cờ checkout.
function quoteShippingV1ApiBefore(subtotalVnd: number): number {
  return legacyShippingFeeVnd(subtotalVnd);
}
```

Một số giá trị có thể quan sát:

| Tiền hàng | Checkout flag OFF | Checkout flag ON | API v1 |
| ---: | ---: | ---: | ---: |
| 0 VND | 30.000 | 20.000 | 30.000 |
| 100.000 VND | 30.000 | 20.000 | 30.000 |
| 499.999 VND | 30.000 | 20.000 | 30.000 |
| 500.000 VND | 0 | 0 | 0 |
| 600.000 VND | 0 | 0 | 0 |

Các giá trị khác nhau ở vùng dưới ngưỡng cho thấy việc bỏ nhánh OFF **không thể được gọi đơn giản là refactoring bảo toàn hành vi cho mọi người dùng**. Nó là một **quyết định chuyển tất cả checkout sang chính sách mới**, có tác động thực tế đến giá. Đồng thời, `legacyShippingFeeVnd` vẫn được dùng qua `quoteShippingV1ApiBefore`, nên bản thân hàm cũ **chưa phải dead code** chỉ vì không còn cần cho checkout sau chuyển đổi.

Điều đáng chú ý nhất: **cờ tính năng, nhánh dùng cờ và hàm legacy là ba đối tượng dọn dẹp khác nhau**. Chúng có thể có thời điểm hết nhiệm vụ khác nhau.

## 3. Đối chiếu cờ tính năng với mọi đường chạy

Câu “flag đã bật 100%” không đầy đủ nếu chưa xác định **100% của đối tượng nào, trong môi trường nào và tại thời điểm nào**.

Một hệ thống có thể tính feature flag ở phía server, trình duyệt, ứng dụng di động, tenant hoặc một background worker. Có flag chỉ dùng để **rollout**, nhưng cũng có flag là **kill switch**, flag thí nghiệm A/B, flag phân quyền theo gói hoặc flag kiểm soát vùng triển khai. Mỗi loại có một vòng đời khác nhau.

| Loại cờ | Mục đích thường gặp | Khi nào cân nhắc xóa? |
| --- | --- | --- |
| **Release / rollout flag** | Chuyển dần traffic từ v1 sang v2 | Khi rollout kết thúc, đã có căn cứ bỏ đường v1 trong phạm vi cờ và không cần rollback qua cờ |
| **Experiment flag** | Chia nhóm để đo kết quả | Sau khi kết thúc thí nghiệm, chốt phương án và xử lý phân nhóm/telemetry |
| **Operational kill switch** | Tắt nhanh tính năng khi gặp sự cố | Chỉ sau khi có cơ chế khôi phục thay thế hoặc chấp nhận rủi ro không còn công tắc |
| **Permission/entitlement flag** | Bật tính năng theo vai trò, gói dịch vụ, quốc gia | Có thể là quy tắc nghiệp vụ **dài hạn**, không phải mã thừa |
| **Migration gate** | Cho phép xử lý mới sau khi dữ liệu đã chuyển đổi | Khi chứng minh dữ liệu và mọi tác nhân xử lý cũ đã hoàn thành chuyển đổi |

Đối với `useShippingV2`, cần ghi rõ:

1. **Nơi đánh giá:** server checkout đọc snapshot của flag theo request hay một worker dùng giá trị trong cache?
2. **Phạm vi:** theo tenant, người dùng, quốc gia, phiên bản client, vùng triển khai hay tất cả?
3. **Mặc định và lỗi SDK:** khi không đọc được dịch vụ flag, hệ thống chọn OFF hay ON? Giá trị này có được dùng ở staging, disaster recovery không?
4. **Nguồn thay đổi:** dashboard flag, file cấu hình, biến môi trường, tenant override hoặc remote configuration.
5. **Khả năng rollback:** sau khi bật ON cho mọi request, vận hành còn dự định tắt flag trong sự cố không?
6. **Thời hạn sở hữu:** ai quyết định flag được gỡ và ai xác nhận điều kiện gỡ?

Sơ đồ sau cho thấy tại sao một đoạn mã vẫn có thể hoạt động dù dashboard chỉ báo ON:

```mermaid
flowchart TD
  A["Yêu cầu checkout"] --> B["Đánh giá flag theo request/tenant"]
  B -->|ON| C["shippingFeeV2Vnd"]
  B -->|OFF / fallback| D["legacyShippingFeeVnd"]
  E["GET /v1/quote"] --> D
  F["Job replay dữ liệu lịch sử?"] -.-> G["Kiểm tra có gọi logic v1 không"]
  G -.-> D
```

Đường từ job replay là **giả thuyết cần tìm bằng chứng**, không khẳng định ví dụ đã có job đó. Ngay cả khi checkout không còn chọn OFF, endpoint v1 vẫn dùng hàm legacy, và job cũ có thể là một nguồn phụ thuộc bổ sung.

### Đừng dùng số liệu tổng để che giấu nhóm nhỏ

Giả sử 99,9% checkout đã đi v2. Nếu 0,1% là khách hàng doanh nghiệp sử dụng hợp đồng cũ, xóa nhánh sẽ ảnh hưởng chính xác nhóm có yêu cầu tương thích. Ngược lại, nếu dashboard ghi “100% ON” nhưng không bao gồm một worker chạy ở khu vực khác, con số đó chưa chứng minh toàn hệ thống đã chuyển.

Đánh giá theo cohort (tenant/client version/region/service/environment) và khoảng quan sát chứa đủ **chu kỳ sử dụng thực tế**, như đơn hàng định kỳ, đối soát cuối tháng hoặc job theo lịch. Không tự đặt một số ngày cố định cho mọi dự án; cần cân nhắc mức độ nghiêm trọng và tần suất gọi.

## 4. Tương thích là một hợp đồng, không phải tên hàm cũ

Một API có chữ “legacy” có thể đang thực hiện một trách nhiệm sống: **giữ đúng hợp đồng đã hứa với bên sử dụng**. Tương thích không chỉ là tên URL; nó bao gồm dữ liệu, ý nghĩa tính toán, lỗi và các cam kết vận hành.

Đối với API v1 của ví dụ:

| Thành phần hợp đồng | Điều cần giữ đến khi v1 hết hỗ trợ |
| --- | --- |
| Đường vào | Endpoint hoặc hàm được client cũ gọi |
| Định dạng | Trường JSON, đơn vị VND, kiểu số, optional/null |
| Ngữ nghĩa | Dưới 500.000 VND thu 30.000 VND |
| Giá trị biên | 499.999 VND có phí; 500.000 VND miễn phí |
| Lỗi | Dữ liệu không hợp lệ không bị âm thầm đổi thành phí 0 |
| Vận hành | Thời hạn hỗ trợ, xác thực, SLA và mức độ phù hợp với hợp đồng đã công bố |

Không được tuyên bố tương thích chỉ vì cả v1 và v2 trả một `number`. Với tiền hàng 100.000 VND, phí 30.000 và 20.000 là **hai hành vi khác nhau**.

Ngoài API, cần khảo sát các lối vào dễ bỏ sót:

- **Ứng dụng di động cài lâu nhưng chưa cập nhật:** có thể còn gọi API v1.
- **Đối tác B2B hoặc webhook:** không nhất thiết có trong telemetry giao diện.
- **Message queue, cron job, ETL và replay:** xử lý các thông điệp được tạo trước rollout.
- **Dữ liệu lịch sử, backup, migration và import:** có thể yêu cầu parser hoặc business rule phiên bản cũ.
- **Gọi động qua plugin, reflection, DI token hoặc cấu hình:** tìm reference tĩnh không nhìn thấy hết.
- **Tài liệu, ví dụ SDK, hợp đồng OpenAPI và code được sinh tự động:** có thể tiếp tục hướng người dùng tới API cũ.
- **Kiểm soát bảo mật và audit:** retention, đối soát hoặc tuân thủ có thể yêu cầu giữ cách diễn giải lịch sử, dù không phục vụ luồng checkout mới.

Một wrapper v1 chỉ có một dòng vẫn có thể có giá trị nếu nó giữ đường vào ổn định và chuyển đổi dữ liệu. Nhưng trong ví dụ, do **quy tắc phí thật sự khác nhau**, wrapper không thể chỉ gọi v2 rồi đổi tên để giả lập tương thích. Nếu hết nhu cầu giữ v1, nên dừng hỗ trợ qua một **quyết định vòng đời API** riêng.

## 5. Quyết định dọn dẹp thành từng giai đoạn

Không nên xóa cả flag, nhánh legacy, endpoint v1 và hàm tính phí cũ trong một bước chỉ vì rollout dashboard báo hoàn tất.

### Giai đoạn A — còn rollout hoặc cần rollback

Giữ cả `quoteCheckoutBefore` và `quoteShippingV1ApiBefore`. Nhánh ON/OFF có lý do tồn tại. Cần test cho hai nhánh, cả trường hợp flag default/fallback, và giám sát kết quả tính phí theo cohort.

### Giai đoạn B — checkout hoàn toàn chuyển v2, nhưng API v1 còn được hỗ trợ

Khi **đã được phê duyệt chuyển hành vi checkout** và không cần rollback qua flag nữa, ta có thể xóa **phần chọn nhánh của checkout**:

```ts
function quoteCheckoutAfter(subtotalVnd: number): number {
  return shippingFeeV2Vnd(subtotalVnd);
}

// Tương thích v1 vẫn là use case sống:
function quoteShippingV1ApiAfter(subtotalVnd: number): number {
  return legacyShippingFeeVnd(subtotalVnd);
}
```

Trong giai đoạn B, `useShippingV2` đã hết nhiệm vụ trong **checkout**; các điểm đọc và cấu hình rollout liên quan cần được kiểm tra rồi dọn dẹp. Nhưng `legacyShippingFeeVnd` **chưa thể xóa** nếu v1 vẫn cần nó.

So sánh:

```ts
const subtotal = 100_000;

console.log(quoteCheckoutBefore(subtotal, { useShippingV2: false }));
// 30000: hành vi checkout của cohort cũ

console.log(quoteCheckoutBefore(subtotal, { useShippingV2: true }));
// 20000: hành vi checkout của cohort v2

console.log(quoteCheckoutAfter(subtotal));
// 20000: tất cả checkout mới theo v2

console.log(quoteShippingV1ApiAfter(subtotal));
// 30000: hợp đồng API v1 vẫn được giữ
```

**Sự thay đổi cần được nói rõ:** với người dùng trước đây ở nhánh OFF, phí 30.000 thành 20.000. Đây là **chuyển chính sách có chủ đích**, không phải phép đổi cấu trúc tương đương cho toàn bộ đầu vào. Với cohort ON, ta có thể chứng minh hành vi của `quoteCheckoutAfter` trùng với nhánh ON cũ qua test.

### Giai đoạn C — v1 hết hỗ trợ và mọi phụ thuộc legacy đã được giải quyết

Chỉ sau khi đối chiếu người dùng v1, consumer động, dữ liệu lịch sử, job và cam kết hỗ trợ mới xem xét gỡ `quoteShippingV1ApiAfter`, `legacyShippingFeeVnd` cùng tài liệu, cấu hình, mock và test **chỉ phục vụ đường đã gỡ**. Đây không phải lời khuyên xóa toàn bộ lịch sử hệ thống: dữ liệu audit và khả năng giải thích đơn hàng theo chính sách cũ có thể tiếp tục cần thiết, dù mã tính phí cũ không còn được gọi.

Một bảng trạng thái giúp tránh xóa nhầm:

| Giai đoạn | Flag rollout | Checkout v1 | Checkout v2 | API v1 | Hàm phí cũ |
| --- | --- | --- | --- | --- | --- |
| A: đang rollout | Còn | Có thể dùng | Có thể dùng | Còn | Cần |
| B: rollout hoàn tất | Có thể gỡ sau khi xác nhận rollback | Không còn trong checkout | Dùng duy nhất | Còn | **Vẫn cần** |
| C: v1 ngừng hỗ trợ | Đã gỡ | Không dùng | Dùng | Đã gỡ theo quy trình | Có thể gỡ nếu không còn consumer khác |

Sơ đồ thời gian:

```text
Rollout v2    ────────> Chốt v2 cho checkout
  flag ON/OFF            │
                         ├─ Gỡ nhánh checkout v1, dọn flag rollout
                         │
API v1 còn hỗ trợ ───────────────────> Kết thúc hợp đồng v1
                                            │
                                            └─ Kiểm tra và gỡ mã v1 nếu an toàn
```

Một kill switch dùng để phục hồi nhà cung cấp hoặc chính sách cũ **không tự động cùng vòng đời** với rollout flag. Nếu sau giai đoạn B cần cơ chế rollback khác, phải định nghĩa và kiểm chứng nó trước khi xóa công tắc hiện tại.

## 6. Characterization test trước/sau, phân biệt điều được giữ và điều thay đổi

Một bộ test hữu ích phải phản ánh **hai mục tiêu khác nhau**:

- **Bảo toàn hợp đồng đã giữ:** sau khi bỏ flag, checkout mới giống nhánh v2 trước đó; API v1 vẫn có kết quả như cũ; dữ liệu sai vẫn gây lỗi.
- **Xác nhận thay đổi được chấp thuận:** cohort trước đây nhận 30.000 VND dưới ngưỡng giờ chuyển sang 20.000 VND. Không viết test tuyên bố tất cả hành vi trước/sau đều tương đương.

Ví dụ dưới đây dùng Vitest và các hàm đã khai báo ở trên. Các test được viết để người học có thể đưa vào cùng module test hoặc import đúng symbol khi áp dụng:

```ts
import { describe, expect, it } from "vitest";

describe("giai đoạn A: hợp đồng hai nhánh", () => {
  it("trước rollout: dưới ngưỡng, flag OFF dùng phí v1", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: false })
    ).toBe(30_000);
  });

  it("flag ON dùng phí v2", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: true })
    ).toBe(20_000);
  });

  it("hai bên đều miễn phí từ đúng 500000 VND", () => {
    for (const useShippingV2 of [false, true]) {
      expect(
        quoteCheckoutBefore(500_000, { useShippingV2 })
      ).toBe(0);
      expect(
        quoteCheckoutBefore(499_999, { useShippingV2 })
      ).toBe(useShippingV2 ? 20_000 : 30_000);
    }
  });

  it("endpoint v1 không phụ thuộc cờ checkout", () => {
    expect(quoteShippingV1ApiBefore(100_000)).toBe(30_000);
    expect(quoteShippingV1ApiBefore(500_000)).toBe(0);
  });
});

describe("giai đoạn B: checkout v2, API v1 còn tương thích", () => {
  it("checkout mới khớp nhánh ON cũ với các ca đại diện", () => {
    const subtotals = [0, 1, 100_000, 499_999, 500_000, 700_000];
    for (const subtotalVnd of subtotals) {
      expect(quoteCheckoutAfter(subtotalVnd)).toBe(
        quoteCheckoutBefore(subtotalVnd, { useShippingV2: true })
      );
    }
  });

  it("cố ý không giữ giá checkout của nhánh OFF", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: false })
    ).toBe(30_000);
    expect(quoteCheckoutAfter(100_000)).toBe(20_000);
  });

  it("API v1 vẫn giữ kết quả đã công bố", () => {
    for (const subtotalVnd of [0, 100_000, 499_999, 500_000]) {
      expect(quoteShippingV1ApiAfter(subtotalVnd)).toBe(
        quoteShippingV1ApiBefore(subtotalVnd)
      );
    }
    expect(quoteShippingV1ApiAfter(100_000)).toBe(30_000);
  });

  it("input sai bị từ chối ở mọi đường còn tồn tại", () => {
    const invalid = [-1, 100.5, NaN, Number.POSITIVE_INFINITY];
    for (const subtotalVnd of invalid) {
      expect(() => quoteCheckoutAfter(subtotalVnd))
        .toThrow("INVALID_SUBTOTAL");
      expect(() => quoteShippingV1ApiAfter(subtotalVnd))
        .toThrow("INVALID_SUBTOTAL");
    }
  });
});
```

**Ý nghĩa các test:** đối chiếu kết quả v2 mới với nhánh ON cũ là characterization test cho đường giữ lại; đối chiếu API v1 là kiểm tra tương thích; so sánh phí nhánh OFF cũ với phí checkout mới là bằng chứng **hành vi có chủ ý đã đổi**. Tránh viết một assert chung kiểu “mọi phiên bản luôn trả bằng nhau”, vì chính đặc tả ví dụ phủ nhận điều đó.

Một số khía cạnh quan trọng chưa thể kiểm chứng qua các test thuần:

- Việc dashboard flag trả giá trị nào cho từng tenant, và fallback khi dịch vụ cấu hình lỗi.
- API v1 thực tế serialize JSON, mã lỗi HTTP và xác thực/ủy quyền ra sao.
- Client offline, job lịch, message queue hoặc SDK cũ đang sử dụng endpoint nào.
- Số lần gọi cổng thanh toán, cache và log có thay đổi khi gỡ nhánh hay không.
- Hệ thống có tính lại phí của **đơn lịch sử** bằng chính sách hiện tại hay cần giữ snapshot/chính sách tại thời điểm đặt hàng.

Vì vậy, kết hợp unit/characterization tests với contract tests, integration tests và quan sát vận hành phù hợp. Trong hệ thống thực, **không xóa test bảo vệ v1 khi v1 còn được hỗ trợ**. Sau khi v1 chính thức hết hỗ trợ, test chuyên kiểm tra v1 có thể được gỡ cùng đường chạy, nhưng test cho hành vi v2 và dữ liệu lịch sử liên quan phải được giữ.

## 7. Tập hợp bằng chứng trước khi kết luận “đã chết”

Thay vì chỉ grep tên hàm, hãy lập một **hồ sơ dọn dẹp** cho từng flag/đường chạy. Các số liệu sau là ví dụ về *loại bằng chứng*, không phải số đo thu thập được từ hệ thống trong bài.

| Câu hỏi | Nguồn bằng chứng cần xem trong dự án thật | Quyết định có thể hỗ trợ |
| --- | --- | --- |
| Flag được đánh giá ở đâu? | Danh sách nơi sử dụng và cấu hình ở các môi trường, override theo tenant | Biết mọi nhánh có thể còn chạy |
| Có request chọn nhánh OFF? | Metrics/log theo phiên bản, cohort và thời gian đủ chu kỳ nghiệp vụ | Kiểm tra phần rollout chưa hoàn tất |
| Flag có còn vai trò rollback? | Runbook sự cố, quy trình on-call, thảo luận với owner vận hành | Không xóa công tắc khi chưa có phương án thay thế |
| API v1 còn consumer? | Access log, gateway analytics, SDK version, danh sách đối tác, hợp đồng hỗ trợ | Quyết định thời hạn ngừng v1 |
| Có gọi động hay worker không? | DI/registry/config, cron, queue, plugin và deployment thực tế | Bổ sung đường vào không hiện ở static reference |
| Có dữ liệu lịch sử? | Schema, replay, backfill, backup, quy trình đối soát và audit | Giữ parser/quy tắc giải thích dữ liệu cũ khi cần |
| Hai nhánh khác hành vi gì? | Characterization tests, chính sách sản phẩm, diff công thức, dữ liệu canary | Phân biệt refactoring với đổi nghiệp vụ |
| Khi xóa lỗi thì phục hồi thế nào? | Cơ chế rollback, rollback schema, kế hoạch chuyển traffic, runbook | Xác định điều kiện an toàn khi phát hành |

Một mẫu ghi nhận trước khi xóa:

```text
Thành phần: useShippingV2 (release flag)
Owner: nhóm checkout + chủ sản phẩm + vận hành
Ý định: chuyển phí vận chuyển từ v1 sang v2
Phạm vi: checkout server theo tenant/request
Đường OFF: legacyShippingFeeVnd
Đường ON: shippingFeeV2Vnd
Consumer khác của legacy: GET /v1/quote
Rollback bằng flag: cần xác nhận trước khi bỏ
Hợp đồng v1: còn hiệu lực tới thời điểm đã thống nhất
Dữ liệu lịch sử: cần xác nhận có lưu snapshot phí không
Bằng chứng: test, telemetry theo cohort, danh sách client, runbook
Quyết định:
  - Checkout: chỉ gỡ flag sau khi xác nhận các điều kiện
  - API v1: giữ tới khi hết cam kết hỗ trợ
  - legacy function: chưa được xóa khi API v1 vẫn dùng
```

Không ghi dữ liệu cá nhân hoặc thông tin nhạy cảm không cần thiết vào báo cáo telemetry. Với traffic gián đoạn hoặc thưa, một khoảng quan sát “không có lượt gọi” **không tự chứng minh** đường cũ đã chết; cần đối chiếu chu kỳ và bên phụ thuộc.

### Quan sát có tác dụng, nhưng cũng có giới hạn

Metrics cho biết đường nào đã được gọi **trong cửa sổ quan sát và độ bao phủ đo lường**. Nó không chứng minh đường khác không thể chạy sau sự cố, trong môi trường khác hoặc từ client offline. Ngược lại, nếu có traffic v1 thì đó là bằng chứng trực tiếp cho thấy không thể tùy tiện bỏ hợp đồng.

Có thể dùng *shadow comparison* để kiểm tra kết quả v1/v2 **chỉ khi việc gọi song song không tạo side effect**. Với các hàm tính giá thuần trong ví dụ, có thể tính cả hai để đo chênh lệch. Với lệnh thu tiền, gửi email, đặt hàng hoặc xóa dữ liệu, **không được chạy song song hai đường thật** chỉ để lấy số liệu, nếu điều đó tạo thêm giao dịch hoặc tác dụng phụ.

## 8. Kế hoạch gỡ bỏ: từ quyết định nghiệp vụ đến thay đổi mã

Một quy trình thực dụng để bỏ flag, nhánh cũ và code không còn nhiệm vụ:

1. **Đặt tên cho mục tiêu dọn dẹp.** “Bỏ `useShippingV2` khỏi checkout” khác với “đóng API v1” và “xóa hàm tính phí v1”. Tách chúng thành các thay đổi có owner, phạm vi và tiêu chí riêng.
2. **Xác nhận chính sách đích.** Chốt v2 được áp dụng cho nhóm nào, từ khi nào, ảnh hưởng tới giá bao nhiêu và làm sao truyền thông cho các bên cần biết. Nếu khác v1, ghi rõ đây là thay đổi hành vi.
3. **Lập danh mục đường vào.** Xem mã gọi tĩnh, registry/DI, SDK, API gateway, job lịch, queue, worker, plugin, dữ liệu lịch sử và mọi môi trường chạy có liên quan.
4. **Xem cấu hình flag thực tế.** Kiểm tra trạng thái theo request, cohort, override, fallback, vùng triển khai và thời gian quan sát. Xác định flag là rollout thuần hay còn vai trò operational kill switch.
5. **Ghi test và hợp đồng.** Chạy các bộ test cần thiết khi triển khai trong dự án: nhánh ON/OFF, giá trị biên, lỗi, contract v1, dữ liệu lịch sử và side effect. Khi gỡ một nhánh, giữ test đường còn phục vụ.
6. **Đánh giá khả năng phục hồi.** Xác nhận cách rollback/redeploy, kế hoạch giám sát và tiêu chí dừng rollout. Nếu đã bỏ branch cũ khỏi binary, một thao tác đổi flag sẽ không còn phục hồi được hành vi cũ.
7. **Triển khai từng giai đoạn.** Trước hết chốt v2 cho checkout; sau khi đủ điều kiện, xóa nhánh chọn flag và cấu hình không còn dùng. Chỉ sau khi v1 hết hợp đồng và có bằng chứng không còn consumer mới gỡ API/hàm v1.
8. **Dọn toàn bộ dấu vết thuộc phạm vi đã nghỉ.** Xóa handler, gọi hàm, cấu hình, flag key, mock, test của đường cũ, tài liệu/hướng dẫn không còn đúng và đăng ký DI không cần thiết. Không xóa test lịch sử cần cho dữ liệu/audit vẫn còn.
9. **Quan sát sau phát hành.** Theo dõi chênh lệch phí, lỗi, traffic API, support case và tín hiệu từ các đối tác; so với tiêu chí chấp nhận đã thống nhất. Hoàn tất trách nhiệm của người sở hữu khi bằng chứng đủ rõ.

### Vì sao không nên xóa “một lần cho sạch hết”?

Nhánh rollout và hợp đồng tương thích có **đồng hồ vòng đời khác nhau**:

```mermaid
flowchart TD
  A["Ứng viên: cờ / mã cũ"] --> B{"Có consumer hoặc hợp đồng đang dùng?"}
  B -->|Có| C["Giữ đường cần thiết; lên kế hoạch ngừng hỗ trợ"]
  B -->|Chưa rõ| D["Bổ sung bằng chứng: telemetry, owner, job, dữ liệu"]
  B -->|Không| E{"Đường cũ còn dùng để rollback / DR?"}
  E -->|Có| F["Xác nhận phương án phục hồi thay thế"]
  E -->|Không| G{"Bỏ đi có đổi hành vi của nhóm đang phục vụ?"}
  G -->|Có| H["Xử lý như thay đổi chính sách, có phê duyệt và test"]
  G -->|Không| I["Refactor/xóa theo phạm vi được kiểm chứng"]
  F --> G
  H --> I
```

Sơ đồ chỉ hướng dẫn ra quyết định. Một hợp đồng có thể tồn tại dù telemetry chưa thấy lượt gọi; một nhánh không còn consumer vẫn có thể giữ cho rollback theo kế hoạch. Mỗi tổ chức phải điều chỉnh điều kiện theo rủi ro thực tế.

### Xóa mã không đồng nghĩa xóa dữ liệu lịch sử

Đơn hàng đã chốt với phí 30.000 VND nên thường giữ **số tiền thực sự đã ghi nhận**, quy tắc đã áp dụng hoặc version phục vụ đối soát. Khi xóa đường tính phí cũ khỏi checkout, không nên tự tính lại đơn lịch sử bằng chính sách 20.000 VND để “đồng bộ giá mới”.

Nếu hệ thống chỉ lưu subtotal và tự tái tính phí từ code hiện tại để hiển thị lịch sử, việc gỡ hàm v1 có thể làm thay đổi bản ghi nhìn thấy trong quá khứ. Đây là bằng chứng cho thấy cần thiết kế persistence hoặc versioning phù hợp **trước khi gỡ bỏ**. Cách lưu phiên bản, snapshot hay cơ chế tái dựng phải được quyết định theo yêu cầu tài chính và audit, không suy diễn từ ví dụ.

## 9. Những cách đánh giá dễ dẫn đến xóa nhầm

### 9.1. “Code search không thấy reference, vậy chắc là dead”

Một hàm có thể được gọi qua tên chuỗi trong container DI, route mapping, plugin hoặc reflection. Một CLI command, script riêng hoặc client bên ngoài không nhất thiết hiện trong tìm kiếm mã nội bộ. Công cụ static analysis giúp xác định **ứng viên cần điều tra**, không phải bằng chứng đầy đủ rằng không còn đường thực thi.

### 9.2. “Flag bật 100% nghĩa là có thể bỏ cả logic cũ”

Flag checkout chỉ quyết định hai nhánh tại nơi đánh giá. Nó không tự thay đổi contract `GET /v1/quote`. Kể cả khi không có consumer v1, còn cần xác nhận dữ liệu lịch sử, rollback và phạm vi build/runtime. Xóa flag và xóa hàm legacy là **hai quyết định**.

### 9.3. “Không có traffic trong tuần nên client đã nâng cấp hết”

Client B2B có thể gọi vào cuối kỳ, app offline có thể kết nối trở lại sau nhiều tuần, hoặc job khẩn cấp chỉ chạy khi cần khôi phục. Kết luận phụ thuộc chu kỳ sử dụng và độ bao phủ đo lường. Nếu hợp đồng vẫn còn hiệu lực, không được tự ý đóng endpoint chỉ dựa vào zero traffic.

### 9.4. “Chỉ cần sửa tên API để v1 gọi v2”

Một wrapper trả đúng kiểu dữ liệu nhưng **sai ngữ nghĩa** vẫn phá hợp đồng. Trong ví dụ, 100.000 VND tạo phí 30.000 ở v1, 20.000 ở v2. Nếu có quyền thay chính sách v1, đó là **đổi hợp đồng** cần xử lý với consumer, không phải phép xóa mã thừa.

### 9.5. “Gỡ test cũ trước để pipeline xanh”

Test đang bảo vệ một đường chạy hợp lệ không phải thứ thừa. Nếu test v1 đỏ vì lỡ dùng phí v2, xóa test có thể che giấu việc phá tương thích. Hãy xác định đúng vòng đời API; chỉ gỡ test chuyên cho đường đã ngừng khi quá trình ngừng hỗ trợ hoàn tất.

### 9.6. “Giữ tất cả vì biết đâu cần rollback”

Giữ vô hạn cũng có hại: mọi thay đổi tính phí phải cân nhắc hai thuật toán, test và cấu hình tăng; tài liệu khó thống nhất, bug có thể xuất hiện chỉ ở nhánh hiếm. Khi rollback qua flag không còn là chiến lược được dùng, nên thay bằng cơ chế được xác nhận và loại bỏ đường cũ có kế hoạch. **Không cần giữ mã chết chỉ vì nỗi lo mơ hồ**.

### 9.7. “Có thể đo song song bằng cách chạy hai đường thật”

Nếu hai nhánh cùng gửi email, ghi ledger hoặc cập nhật trạng thái, “shadow call” có thể nhân đôi tác dụng phụ. Chỉ so sánh song song những phép tính thuần hoặc mô phỏng an toàn được thiết kế rõ; với I/O, xem lại kiến trúc quan sát, sandbox và idempotency.

## 10. Chỉ số hỗ trợ ưu tiên, không thay thế phán đoán

| Chỉ số/tín hiệu | Có thể gợi ý | Điều chưa chứng minh |
| --- | --- | --- |
| Tỷ lệ traffic OFF theo cohort | Quy mô người dùng còn đi đường cũ | Rollback, job định kỳ và offline client đã hết |
| Lượt gọi API v1 | Đường tương thích còn hoạt động | Không có lượt gọi nghĩa là hợp đồng đã chấm dứt |
| Số feature flags đã qua ngày dự kiến dọn | Nợ bảo trì và cấu hình cần review | Tất cả đều là release flag có thể xóa |
| Số bản sao chính sách v1/v2 | Chi phí kiểm thử và nguy cơ phân kỳ | Hai phiên bản có cùng ngữ nghĩa hoặc có thể gộp |
| Số tổ hợp test theo nhiều flag | Phức tạp khi duy trì nhiều đường chạy | Mọi tổ hợp đều thực tế/được hỗ trợ |
| Số lần phải sửa hai nhánh cùng lúc | Khả năng Shotgun Surgery và quy tắc nhân đôi | Xóa một nhánh chắc chắn an toàn |
| Lỗi/sự cố sau chuyển cohort | Rủi ro thay đổi hành vi | Root cause chắc chắn do flag hoặc code cũ |

Khi flag độc lập tăng, **số tổ hợp cấu hình lý thuyết** có thể tăng rất nhanh (với `n` flag Boolean là `2^n`), nhưng không phải mọi tổ hợp đều được phép hoặc thực tế xảy ra. Chỉ số này giải thích vì sao cần quản lý vòng đời flag; không phải bằng chứng để xóa bừa từng flag.

Điểm quan trọng là ghi rõ **nguồn, thời gian và phạm vi** của dữ liệu. Kết quả “không còn OFF trong tuần” từ một cluster staging không thể đại diện cho toàn bộ production. Đánh giá rủi ro nên đi cùng hợp đồng hỗ trợ, lịch chạy job và lịch sử sự cố.

## 11. Bài tập đối chiếu đường chạy và tương thích

**Tình huống A — mọi tenant đang ON.**

Dashboard báo cờ `useShippingV2` ON cho 100% tenant trong 30 ngày. Code vẫn chứa nhánh OFF và API v1; team muốn xóa tất cả trong cùng một pull request. Bạn kiểm tra điều gì?

Gợi ý: xác nhận 100% đó áp dụng ở server, worker, các môi trường và mọi override; hỏi khả năng rollback và chu kỳ sử dụng thực tế. Sau đó kiểm tra consumer và hợp đồng v1. Có thể đủ căn cứ xóa nhánh OFF **trong checkout**, nhưng chưa đủ căn cứ gỡ API v1 hoặc hàm tính phí cũ.

**Tình huống B — giá mới khác giá cũ.**

Một người gọi việc đổi toàn bộ khách hàng từ phí 30.000 sang 20.000 là “refactor dọn code”. Vì sao mô tả này sai?

Gợi ý: với `subtotalVnd=100_000`, kết quả quan sát thay đổi. Đây là quyết định chính sách/rollout, phải có phê duyệt, đánh giá rủi ro và test riêng. Phần *sau khi chốt chính sách* xóa rẽ nhánh không còn cần thiết mới là dọn cấu trúc cho cohort đã chuyển.

**Tình huống C — zero traffic nhưng hợp đồng còn hiệu lực.**

Gateway không ghi nhận yêu cầu `GET /v1/quote` trong hai tháng. Một đối tác có hợp đồng hỗ trợ API v1 đến hết quý và chỉ đối soát theo quý. Có thể gỡ endpoint ngay không?

Gợi ý: không được chỉ suy từ zero traffic. Cần đối chiếu cam kết hỗ trợ, liên hệ owner đối tác, chu kỳ sử dụng, khả năng nâng cấp và quy trình deprecation. Ngừng hỗ trợ phải là quyết định có quản lý, không chỉ là tối ưu mã nguồn.

**Tình huống D — hàm “không có reference”.**

Một hàm `decodeLegacyOrderPayload` không được gọi trực tiếp trong mã; tuy nhiên job replay dùng tên handler trong một tệp cấu hình hoặc message type. Kết luận nào hợp lý?

Gợi ý: tìm kiếm tĩnh không bao phủ gọi động. Xác định registry, cấu hình, đường xử lý thông điệp và dữ liệu còn trong queue/backup trước khi xóa. Nếu job đã ngừng, cần bằng chứng về dữ liệu lịch sử và trách nhiệm vận hành.

**Tình huống E — flag vừa rollout vừa làm kill switch.**

Sản phẩm đã dùng v2 cho tất cả checkout nhưng on-call vẫn dùng cờ để tắt chính sách v2 nếu nhà cung cấp tính giá gặp sự cố. Có nên gỡ cờ ngay?

Gợi ý: chưa nên nếu đây vẫn là cơ chế khôi phục đã được xác nhận. Có thể tách mục tiêu rollout khỏi operational kill switch, thiết kế một đường fallback an toàn khác, rồi mới loại bỏ nhánh cũ nếu cả phương án vận hành và nghiệp vụ đều cho phép.

**Tình huống F — đơn hàng lịch sử bị đổi phí.**

Khi tạo đơn, hệ thống chỉ lưu subtotal, không lưu phí hay version chính sách. Giao diện lịch sử gọi lại hàm tính phí hiện tại. Sau khi gỡ v1, khách hàng thấy phí vận chuyển của đơn năm trước đổi từ 30.000 sang 20.000. Đây là loại lỗi gì?

Gợi ý: dữ liệu lịch sử đang phụ thuộc vào **quy tắc hiện tại** thay vì điều kiện tại thời điểm đơn được chốt. Cần thiết kế lưu snapshot hoặc versioning đúng nghiệp vụ; không tự suy rằng xóa mã cũ luôn an toàn chỉ vì API hiện tại dùng v2.

**Tình huống G — hai đường cùng ghi dữ liệu.**

Team muốn vừa gọi `createInvoiceV1` vừa gọi `createInvoiceV2` để so sánh kết quả trong production. Mỗi hàm đều ghi hóa đơn và phát sự kiện. Có thể triển khai shadow mode trực tiếp không?

Gợi ý: không. Hai lời gọi thực có nguy cơ tạo hóa đơn kép và side effect. Hãy thiết kế phép tính so sánh thuần, mô phỏng không ghi, test tích hợp ở môi trường phù hợp hoặc một cơ chế quan sát có bảo đảm idempotency được kiểm chứng.

**Tình huống H — mã trùng nhưng phải giữ hai nhánh.**

V1 và v2 hiện có cùng điều kiện miễn phí trên 500.000 VND. Người viết đề xuất gom toàn bộ hai chính sách vào một hàm và xóa tên phiên bản. Có hợp lý không?

Gợi ý: chỉ trùng **một phần** quy tắc. Phí dưới ngưỡng vẫn khác và hợp đồng v1 còn tồn tại. Có thể cân nhắc chia sẻ hằng số hay một phép kiểm tra nếu thật sự cùng chính sách lâu dài, nhưng không đồng nhất toàn bộ hành vi hoặc vòng đời hai phiên bản.

## 12. Checklist trước khi xóa mã chết hoặc dư thừa

### Xác minh “đã hết nhiệm vụ”

- Đã phân biệt rõ **flag**, nhánh được chọn bởi flag, **hàm legacy** và **API/đường vào cũ** chưa?
- Mã có thể được gọi động, qua DI, plugin, job, queue, cron, SDK hoặc cấu hình ngoài không?
- Telemetry bao phủ đúng production, vùng triển khai, tenant, phiên bản client và **chu kỳ nghiệp vụ** chưa?
- Có cam kết hỗ trợ API, partner contract, dữ liệu lưu trữ, backup hoặc audit cần giữ không?
- Flag có còn vai trò rollback/kill switch hoặc entitlement dài hạn không?

### Xác minh hành vi và kế hoạch triển khai

- Đã biết sự khác biệt về giá trị, lỗi, định dạng và side effect giữa v1/v2 chưa?
- Việc bỏ nhánh có **đổi hành vi** không? Nếu có, quyết định chính sách đã được phê duyệt và công bố cho bên liên quan chưa?
- Test hiện tại có bảo vệ cả hai nhánh trước rollout và đường còn được hỗ trợ sau rollout không?
- Đã xác nhận cách rollback/khôi phục khi binary không còn chứa nhánh cũ chưa?
- Có ai chịu trách nhiệm theo dõi sự cố, mức sử dụng API và tiêu chí ngừng hỗ trợ không?

### Dọn sạch nhưng không phá tương thích

- Sau khi gỡ một đường chạy, đã xóa các cấu hình, flag key, mock, route/DI entry, tài liệu và test **không còn nhiệm vụ** của đường đó chưa?
- Có giữ lại test, parser, snapshot hoặc versioning cần thiết cho hợp đồng và dữ liệu lịch sử không?
- Những công cụ hoặc chỉ số phát hiện “unused” có được diễn giải bằng ngữ cảnh thực tế, thay vì coi là lệnh xóa tự động không?
- Số lượng nhánh và độ phức tạp bảo trì có giảm mà không đưa thêm rủi ro không được kiểm chứng không?

**Điểm cần nhớ:** Mã cũ chỉ nên bị coi là *chết* khi đã chứng minh không còn đường chạy hay nhiệm vụ cần duy trì; mã *dư thừa* chỉ nên được gỡ khi đã hiểu và giữ lại đúng hợp đồng. Một flag rollout đã hoàn tất không đồng nghĩa hàm cũ và API v1 đều vô dụng. Hãy tách quyết định **chuyển hành vi**, **giữ tương thích** và **dọn cấu trúc**, dùng test và bằng chứng vận hành để chọn thời điểm gỡ bỏ thay vì xóa máy móc.
