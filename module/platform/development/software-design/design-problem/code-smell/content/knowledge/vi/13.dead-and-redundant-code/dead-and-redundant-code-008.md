# Ngăn mã chết tiếp tục được sao chép và duy trì như chức năng đang dùng

> **Chương:** Mã chết và dư thừa  
> **Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring thay vì xóa/sửa máy móc.

**Mã chết (dead code)** không chỉ gây tốn diện tích lưu trữ. Nó có thể trông như một lời giải còn hợp lệ: hàm vẫn có tên hợp lý, vẫn được export, ví dụ tài liệu vẫn gọi nó, test cũ vẫn xanh và người mới sao chép vào tính năng mới. Khi đó, một nhánh tưởng như đã ngừng sử dụng lại **được hồi sinh thành chức năng đang chạy**, kéo theo quy tắc lỗi thời, điều kiện bảo mật thiếu, xử lý sai dữ liệu hoặc một nguồn sự thật thứ hai.

Bài học này giải thích cách **nhận diện, xác minh, cô lập và ngăn lan truyền mã chết hoặc mã dư thừa**. Trọng tâm không phải “xóa cho sạch”, mà là **không để thứ đã hết trách nhiệm trở thành mẫu tham khảo cho thay đổi mới**, đồng thời giữ những đường tương thích, rollout, khôi phục hoặc kiểm toán còn được sử dụng hợp pháp.

Sau bài học, bạn có thể:

- Phân biệt **unreachable code**, **unused code**, **obsolete code**, **redundant code** và mã **deprecated nhưng vẫn được sử dụng**.
- Điều tra phạm vi sử dụng qua call graph, tìm kiếm tham chiếu, cấu hình, telemetry, contract và test; không đồng nhất “không có coverage” với “đã chết”.
- Ngăn sao chép hàm cũ bằng **phân định API hiện hành**, cô lập mã legacy, deprecation có kế hoạch, kiểm tra import và cập nhật ví dụ/tài liệu.
- Chọn giữa **xóa**, **đưa ra khỏi public API**, **thay nơi gọi**, **cô lập cho tương thích** hoặc **giữ theo chính sách**, dựa trên bằng chứng.
- Viết characterization test, test caller và test cho nhánh lịch sử để bảo vệ hành vi khi thay thế hoặc loại bỏ mã.
- Đo nguy cơ tái sử dụng sai mà không dựa duy nhất vào số dòng đã xóa.

## 1. Cần gọi đúng tên từng loại “mã không còn hữu ích”

Những khái niệm dưới đây có liên hệ nhưng **không hoàn toàn tương đương**:

| Dạng | Mô tả | Ví dụ | Có thể xóa ngay không? |
| --- | --- | --- | --- |
| **Unreachable code** | Đường thực thi không thể tới trong một ngữ cảnh đã chứng minh | Câu lệnh sau `return` vô điều kiện trong cùng nhánh | Thường là ứng viên tốt, nhưng vẫn kiểm tra build và semantics |
| **Unused code** | Không tìm thấy nơi sử dụng trong phạm vi quan sát | Hàm private không được gọi trong module | Có thể xóa sau khi kiểm kê đúng phạm vi |
| **Obsolete code** | Quy tắc đã bị thay thế về nghiệp vụ | Công thức giá cũ vẫn nằm trong service mới | Chỉ xóa sau khi xác định không còn yêu cầu lịch sử/tương thích |
| **Redundant code** | Có đoạn không làm thay đổi hành vi quan sát được hoặc trùng một quy tắc khác | Điều kiện luôn đúng, phép tính lặp không cần thiết | Cần chứng minh tương đương, nhất là với tác dụng phụ |
| **Deprecated code** | API được khuyến nghị không dùng cho caller mới nhưng có thể vẫn chạy | Hàm `@deprecated` phục vụ client cũ | **Không** tự đồng nghĩa mã chết |
| **Dormant code** | Tính năng đang tắt nhưng có thể bật lại theo cờ, cấu hình, rollout | Nhánh `featureFlag("new_checkout")` đang false | Không tự coi là không sử dụng |
| **Dead comment-out code** | Đoạn mã bị vô hiệu hóa bằng comment, chỉ còn trong source | Những dòng implementation cũ được giữ “để tham khảo” | Thường chuyển kiến thức cần thiết sang test/tài liệu, dùng version control cho lịch sử |

Một hàm có `@deprecated` vẫn có thể được gọi mỗi ngày. Một nhánh không chạy trong test có thể là đường phục hồi khi lỗi hệ thống ngoài. Một class không được import trong ứng dụng chính có thể là entry point của plugin hoặc script độc lập.

**Quy tắc cơ bản:** “Không tìm thấy caller” là **kết quả tìm kiếm trong một phạm vi**, không phải bằng chứng tuyệt đối rằng mã chết.

### Mã dư thừa không nhất thiết là mã không chạy

Ví dụ:

```ts
function calculateSubtotalCents(lines: OrderLine[]): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const unnecessaryCopy = subtotalCents;
  return unnecessaryCopy;
}
```

`unnecessaryCopy` được thực thi nhưng trong ví dụ này không bổ sung ý nghĩa. Tuy nhiên, khi rút gọn những biểu thức có getter, thời gian hiện tại, random, I/O hoặc mutation, ta không được mặc định mỗi lần đánh giá đều cho cùng kết quả. Tương tự, hai hàm cùng công thức chưa chắc “dư thừa” nếu chúng thuộc **hai chính sách có lý do thay đổi độc lập**.

## 2. Vì sao mã chết dễ được sao chép thành chức năng mới?

Một hàm cũ có thể tiếp tục “sống” trong nhận thức nhóm dù không còn là đường dùng chuẩn:

| Nguồn lan truyền | Tình huống | Hậu quả |
| --- | --- | --- |
| **Export công khai** | IDE tự gợi ý `quoteShippingLegacy` bên cạnh API mới | Caller mới chọn nhầm policy |
| **Code mẫu/tài liệu cũ** | README, wiki, snippet vẫn gọi hàm đã thay thế | Người mới sao chép đúng cú pháp nhưng sai hợp đồng |
| **Test cũ còn xanh** | Unit test chỉ bảo vệ công thức lỗi thời | Có vẻ như API còn được khuyến khích |
| **Tên gọi mơ hồ** | `getShippingPrice`, `getShippingPrice2` | Không biết cái nào là nguồn chuẩn |
| **Helper chia sẻ không rõ chủ sở hữu** | Hàm bỏ quên trong `utils` | Nhiều module tái sử dụng ngoài ý muốn |
| **Branch disabled tồn tại lâu** | Flag cũ không có chủ sở hữu/điều kiện bỏ | Nhánh bị sao chép, hoặc bật lại với dữ liệu mới |
| **Mã cũ được dùng làm mẫu PR** | Lập trình viên copy-paste validation/transaction | Hình thành Duplicate Code hoặc lỗi bảo mật lặp |

Vấn đề này có thể liên hệ với **Shotgun Surgery**: một quy tắc được cập nhật ở API chuẩn nhưng phiên bản cũ tiếp tục xuất hiện ở nơi khác. Nó cũng tạo **Duplicate Code** có nhiều nguồn sự thật; các lớp dần phình to vì giữ cả luồng hiện tại lẫn quá khứ (**Large Class**), và caller phải đọc sâu vào những helper lỗi thời (**Feature Envy**).

**Ngăn tái sử dụng mới** là một nhiệm vụ riêng, không được giải quyết chỉ bằng việc chứng minh một hàm hiện tại không có caller.

## 3. Case study: hàm báo phí cũ được “hồi sinh” trong tính năng mới

Giả định hệ thống giao hàng có hai phiên bản chính sách giá. Trong bài toán minh họa:

- `V1`: phí cơ bản 2.000 cents, 300 cents mỗi kg bắt đầu.
- `V2`: phí cơ bản 2.500 cents, 400 cents mỗi kg bắt đầu.
- Cả hai cộng 800 cents nếu vùng là `REMOTE`.
- Khối lượng là số nguyên gram dương, làm tròn lên theo block 1 kg.

Đây là số liệu giả định, không phải bảng giá thực. Một hệ thống thật phải xem thêm giới hạn trọng lượng, đơn vị tiền tệ, cách chốt giá, giảm giá, thuế và lịch sử dữ liệu.

### 3.1. Code đã có một đường mới nhưng vẫn export công thức cũ

```ts
type ShippingZone = "LOCAL" | "REMOTE";

type ShippingQuote = Readonly<{
  weightGrams: number;
  zone: ShippingZone;
}>;

function validateQuote(input: ShippingQuote): void {
  if (!Number.isSafeInteger(input.weightGrams)
      || input.weightGrams <= 0) {
    throw new Error("Invalid weight");
  }
}

// Hàm cũ không còn được checkout nội bộ gọi trực tiếp.
export function quoteShippingV1(input: ShippingQuote): number {
  validateQuote(input);
  const billableKg = Math.ceil(input.weightGrams / 1_000);
  const remoteFee = input.zone === "REMOTE" ? 800 : 0;
  return 2_000 + billableKg * 300 + remoteFee;
}

// Chính sách đang dùng khi tạo báo giá cho đơn mới.
export function quoteShippingV2(input: ShippingQuote): number {
  validateQuote(input);
  const billableKg = Math.ceil(input.weightGrams / 1_000);
  const remoteFee = input.zone === "REMOTE" ? 800 : 0;
  return 2_500 + billableKg * 400 + remoteFee;
}

export function checkoutShippingFeeCents(
  input: ShippingQuote
): number {
  return quoteShippingV2(input);
}
```

Giả sử kiểm kê bước đầu cho thấy **checkout hiện tại chỉ gọi V2**. Điều đó **chưa đủ** để kết luận `quoteShippingV1` chết vì:

1. Hàm vẫn được **export**, package consumer hoặc JavaScript runtime có thể gọi nó ngoài phạm vi repo đang đọc.
2. Một hợp đồng báo giá lịch sử có thể vẫn yêu cầu V1 cho đơn đã chốt theo chính sách cũ.
3. Tài liệu và ví dụ có thể vẫn giới thiệu V1 như lựa chọn bình thường.

### 3.2. Một tính năng mới sao chép nhầm code lỗi thời

Một lập trình viên làm trang xem trước phí giao hàng, tìm thấy `quoteShippingV1` và viết:

```ts
// Sai theo hợp đồng giả định: preview đơn MỚI phải dùng chính sách V2.
export function previewNewOrderShippingFeeCents(
  input: ShippingQuote
): number {
  return quoteShippingV1(input);
}
```

Với `weightGrams=1200` và `zone="REMOTE"`:

| Đường tính | Công thức | Kết quả |
| --- | --- | ---: |
| V1 | 2.000 + 2 × 300 + 800 | **3.400 cents** |
| V2 | 2.500 + 2 × 400 + 800 | **4.100 cents** |
| Preview mới dùng nhầm V1 | Bằng V1, không bằng V2 | Sai **700 cents** |

Lúc này `quoteShippingV1` **không còn là “không được gọi” trong repo**: preview đã biến nó thành dependency thực. Việc cần làm không phải tùy tiện xóa hàm V1 rồi để build lỗi, mà là **sửa caller sai**, khóa hợp đồng đúng của preview, sau đó kiểm kê liệu V1 còn vai trò hợp lệ nào khác không.

### 3.3. Mẫu thiết kế đích: API hiện hành có tên và đường legacy bị giới hạn

Đầu tiên sửa preview đơn mới để dùng cùng nguồn chính sách hiện hành như checkout:

```ts
// Phiên bản thay thế hàm preview ở trên.
export function previewNewOrderShippingFeeCents(
  input: ShippingQuote
): number {
  return checkoutShippingFeeCents(input);
}
```

**Không cần export các hệ số V2 cho từng caller tự ghép.** Đường gọi có tên nghiệp vụ giúp người đọc biết nơi nhận báo giá chính thức.

Với V1, chỉ còn hai hướng dựa trên bằng chứng:

- **Không có consumer hay hợp đồng cần giữ** trong phạm vi đã xác minh: xóa V1, xóa export và ví dụ cũ, cập nhật test. Đây là hoạt động remove dead code.
- **Có nhu cầu lịch sử hoặc tương thích thực sự**: giữ V1 trong thành phần legacy giới hạn, ghi rõ điều kiện chọn và không khuyến khích caller mới sử dụng; chuẩn bị kế hoạch ngừng hỗ trợ nếu được phép.

Chẳng hạn, nếu nghiệp vụ xác nhận **đơn đã chốt bằng V1 phải được tính lại theo quy tắc V1** (chỉ là ví dụ, không mặc định đúng cho mọi hệ thống), có thể đặt bộ định tuyến ở một use case lịch sử:

```ts
type HistoricalOrderQuote = Readonly<{
  quote: ShippingQuote;
  pricingVersion: "V1" | "V2";
}>;

function quoteExistingOrderCents(
  order: HistoricalOrderQuote
): number {
  // Chỉ chọn V1 cho đơn thực sự được chốt theo V1.
  // Không suy luận phiên bản chỉ từ ngày hiện tại.
  if (order.pricingVersion === "V1") {
    return quoteShippingV1(order.quote);
  }
  return quoteShippingV2(order.quote);
}
```

Đoạn này là **một tình huống khác** nơi V1 còn được dùng hợp pháp; không được áp dụng nếu đơn hàng có snapshot tiền đã chốt mà hệ thống **không được tính lại**. Đối với billing/audit thực tế, có thể cần đọc trực tiếp giá đã chốt thay vì tính lại từ dữ liệu hiện tại.

**Ranh giới mong muốn:** tính năng mới chỉ biết API báo giá mới; chỉ một module lịch sử hoặc adapter tương thích (nếu có) được phép truy cập V1. Nếu mã legacy được giữ vì consumer ngoài repo, nó cần hợp đồng và lộ trình xử lý rõ, không bị ngụy trang là API khuyến nghị.

## 4. Phân biệt thật sự không dùng với ít được sử dụng

Không có một công cụ nào trả lời chính xác mọi trường hợp. Hãy kiểm chứng theo **phạm vi ứng dụng và kiểu entry point**.

| Phương pháp | Có thể tìm ra | Giới hạn quan trọng |
| --- | --- | --- |
| **Find References / call graph** | Lời gọi tĩnh, import, tham chiếu biểu tượng trong project | Bỏ sót gọi động qua chuỗi, reflection, plugin, runtime import, consumers ngoài repo |
| **Tìm kiếm văn bản** | Tên symbol, route, event, schema, ví dụ/tài liệu cũ | Có thể có false positive; đổi tên/alias có thể che caller |
| **Linter/compiler** | Biến, import, tham số không dùng; mã unreachable rõ | Một export public không được dùng nội bộ vẫn có thể được dùng bên ngoài |
| **Coverage trong test** | Những dòng được test chạm đến | Dòng không được test chạm **không chứng minh mã chết** |
| **Telemetry/log/metrics** | Lượng gọi thực trong thời gian quan sát | Bỏ sót sự kiện hiếm, tenant ít dùng, disaster recovery, job theo quý |
| **Feature flag/cấu hình** | Nhánh nào đang bật cho môi trường/nhóm nào | False hiện tại không chứng minh không bao giờ bật |
| **Kiểm kê API/event consumer** | Package, client, job, plugin hoặc subscription đang phụ thuộc | Cần thông tin phạm vi triển khai và chính sách versioning |
| **Lịch sử PR/bug** | Vì sao code được giữ, kế hoạch migration hoặc đường fallback | Có thể cũ/stale; cần xác nhận bằng code và người sở hữu hiện tại |

### Mô hình kiểm tra nhiều nguồn

```mermaid
flowchart TD
    A["Ứng viên mã chết / dư thừa"] --> B["Kiểm kê symbol, route, import, export"]
    B --> C["Đọc cờ cấu hình, dynamic entry point"]
    C --> D["Đối chiếu test, telemetry, consumer"]
    D --> E{"Có hợp đồng dùng hợp lệ?"}
    E -- "Có" --> F["Giữ/cô lập; cấm sử dụng sai"]
    E -- "Chưa biết" --> G["Ghi UNKNOWN, tìm bằng chứng bổ sung"]
    E -- "Không, đã chứng minh" --> H["Khóa baseline rồi xóa từng bước"]
    F --> I["Test và kiểm tra đường dùng hiện hành"]
    G --> I
    H --> I
    I --> J["Cập nhật docs, ví dụ, lint, quyền export"]
```

Nhánh “chưa biết” là **kết quả chuyên môn hợp lệ**. Không xóa một đường khôi phục thảm họa chỉ vì 30 ngày không có event; cũng không để người mới dùng nó cho tính năng mới trong lúc đang xác minh.

### Chú ý đặc biệt: entry point không có caller tĩnh

- Callback đăng ký qua decorator/annotation hoặc tên chuỗi.
- Handler HTTP, CLI command, cron job, queue consumer.
- Dependency injection tự động, plugin loading, reflection.
- Native interface/FFI, mã được sinh và các bản package đã phát hành.
- Feature flag, rollout theo tenant hoặc chế độ khôi phục.

Một hàm `onMessageReceived` có thể không được gọi từ nơi nào trong source nhưng được runtime gọi khi message tới. Nếu định xóa, cần xem **cơ chế đăng ký** và hợp đồng của hệ thống bên ngoài, không chỉ đọc call graph.

## 5. Đừng để mã lỗi thời có vẻ là API chuẩn

Tìm được V1 chưa đủ; phải **giảm khả năng caller mới dùng nhầm**. Một vài lớp bảo vệ kết hợp:

| Biện pháp | Mục đích | Giới hạn |
| --- | --- | --- |
| **Tên rõ ý nghĩa** | `quoteShippingV1Legacy` không bị nhầm với báo giá hiện hành | Tên không ngăn việc import sai |
| **Không export nội bộ** | Giảm gợi ý IDE và phạm vi tiếp cận | Chỉ làm khi không phá consumer hợp lệ |
| **Module hoặc package legacy riêng** | Chỉ khu vực tương thích được phụ thuộc V1 | Có thể cần migration, tránh vòng phụ thuộc |
| **`@deprecated` có đường thay thế** | Cảnh báo người đọc và IDE | Không tự gây lỗi compiler hay khóa runtime |
| **Lint restricted imports** | Bắt lỗi import V1 vào feature mới trong CI | Phải giới hạn đúng đường và có ngoại lệ được quản lý |
| **Test ở caller** | Preview và checkout dùng đúng policy hiện hành | Test phải dựa vào expected độc lập, không chỉ so hai helper |
| **Cập nhật snippet/tài liệu** | Không cung cấp “ví dụ chạy được nhưng sai” | Tài liệu ngoài repo/bản phát hành cũ cần kế hoạch riêng |
| **Mốc bỏ mã và người chịu trách nhiệm** | Tránh duy trì legacy vô thời hạn | Mốc phải dựa trên tình trạng consumer, không chỉ lịch |

Ví dụ TypeScript của một hàm còn phục vụ API cũ:

```ts
/**
 * @deprecated Chỉ dành cho các tích hợp đã chốt theo bảng giá V1.
 * Không dùng cho đơn mới; dùng checkoutShippingFeeCents().
 * Kiểm tra kế hoạch tương thích trước khi xóa export này.
 */
export function quoteShippingV1(input: ShippingQuote): number {
  // Implementation V1 của ví dụ.
  // Trong dự án thực tế, giữ implementation thật đã được test.
  validateQuote(input);
  const blocks = Math.ceil(input.weightGrams / 1_000);
  return 2_000 + blocks * 300
    + (input.zone === "REMOTE" ? 800 : 0);
}
```

Lưu ý: đoạn này **minh họa cập nhật tài liệu của cùng một hàm V1**, không phải yêu cầu khai báo V1 thêm lần thứ hai. Thêm `@deprecated` không tự bảo vệ caller; chỉ là lớp tín hiệu. Nếu chưa biết có tích hợp V1 hay không, phải dùng diễn đạt **“chưa xác minh được consumer”**, không khẳng định một lịch sử hợp đồng đã tồn tại.

### Chặn import vào tính năng mới bằng quy ước và công cụ

Với một repo dùng ESLint, có thể **minh họa** cấu hình hạn chế import từ module legacy:

```js
// Ví dụ quy ước trong cấu hình ESLint thích hợp với dự án.
const restrictedImportRule = {
  "no-restricted-imports": [
    "error",
    {
      paths: [
        {
          name: "./legacy-shipping",
          importNames: ["quoteShippingV1"],
          message: "Đơn mới phải dùng checkoutShippingFeeCents."
        }
      ]
    }
  ]
};
```

Đây là **ví dụ cấu hình**, không phải file cấu hình hoàn chỉnh có thể chép vào mọi project. Đường dẫn import, alias, phạm vi rule, parser, phiên bản ESLint và cách cấu hình phụ thuộc repo. Có thể cần override cho đúng **module tương thích đã được phép dùng legacy**. Nếu mã cũ đã được kiểm chứng không còn dùng, **xóa symbol** thường đơn giản và chắc chắn hơn cấm import mã vẫn hiện diện.

**Phòng ngừa tốt là nhiều lớp:** naming + export boundary + test + review + tài liệu + chính sách migration. Chỉ dựa vào comment “đừng dùng” thường không đủ.

## 6. Test đúng điều gì khi thay một caller dùng mã cũ?

Test cần chứng minh **nghĩa nghiệp vụ hiện hành**, không chỉ kiểm tra hai hàm mới cho ra cùng một kết quả sai.

### 6.1. Bảng hợp đồng của ví dụ

| Đầu vào | V1 | V2 hiện hành |
| --- | ---: | ---: |
| 1.000 g, LOCAL | 2.300 cents | 2.900 cents |
| 1.200 g, LOCAL | 2.600 cents | 3.300 cents |
| 1.200 g, REMOTE | 3.400 cents | **4.100 cents** |
| Trọng lượng 0 | `Invalid weight` | `Invalid weight` |
| Trọng lượng phân số | `Invalid weight` | `Invalid weight` |

Bảng này giúp nhìn thấy bản cũ **vẫn có thể hợp lệ cho những giao dịch lịch sử**, nhưng không phải chính sách cho đơn mới.

### 6.2. Unit test chống hồi sinh V1 trong preview mới

```ts
import { describe, expect, it } from "vitest";

describe("new-order shipping policy", () => {
  const quote: ShippingQuote = {
    weightGrams: 1200,
    zone: "REMOTE"
  };

  it("checkout dùng chính sách V2", () => {
    expect(checkoutShippingFeeCents(quote)).toBe(4100);
  });

  it("preview của đơn mới cũng dùng giá V2", () => {
    expect(previewNewOrderShippingFeeCents(quote)).toBe(4100);
  });

  it("vẫn từ chối trọng lượng sai", () => {
    expect(() => checkoutShippingFeeCents({
      weightGrams: 0,
      zone: "LOCAL"
    })).toThrow("Invalid weight");
  });
});
```

Test này chống một kiểu regression cụ thể: preview vô tình gọi V1 sẽ trả **3.400** thay vì **4.100**. Nó kiểm tra **giá trị kỳ vọng độc lập**, không chỉ `preview === checkout`; nếu cả hai cùng bị sửa sai, hai đường bằng nhau chưa chứng minh đúng.

### 6.3. Nếu V1 còn hợp đồng hợp lệ, test riêng chứ không sao chép vào đường mới

```ts
describe("historical shipping contract, if supported", () => {
  it("dùng V1 chỉ khi order được chốt theo V1", () => {
    const quote: ShippingQuote = {
      weightGrams: 1200,
      zone: "REMOTE"
    };

    expect(quoteExistingOrderCents({
      quote,
      pricingVersion: "V1"
    })).toBe(3400);

    expect(quoteExistingOrderCents({
      quote,
      pricingVersion: "V2"
    })).toBe(4100);
  });
});
```

**Chỉ thêm test loại này nếu nghiệp vụ thật sự cần tính lại giá lịch sử theo phiên bản policy.** Một hệ thống lưu số tiền đã chốt phải ưu tiên kiểm chứng rằng không tự tính lại khi không được phép.

### 6.4. Test hợp đồng và tác dụng phụ

Nếu mã cũ thực hiện I/O, không đủ để kiểm tra số tiền. Cần xét:

- Có còn phát event, ghi database hoặc gọi API vào đúng thời điểm không?
- Loại lỗi và nội dung lỗi mà caller nhận có đổi không?
- Số lần gọi có tăng do retry/copy-paste không?
- Một fallback đã bị bỏ có còn được bật trong cấu hình khác không?
- Khi xóa một handler, event consumer bên ngoài có bị mất không?
- Thay code có thay dữ liệu migration, serializer, cache key hoặc transaction không?

Dùng fake/spy để kiểm tra trace trong unit test; dùng integration/contract test khi cần xác nhận ranh giới hệ thống. **Không gọi hai chính sách lên gateway thật để so sánh** nếu chúng tạo tác dụng phụ không đảo ngược.

## 7. Quy trình xóa mã đã chứng minh không còn cần thiết

**Xóa đúng** thường đòi hỏi nhiều bước hơn một lệnh `Delete`, nhưng không nhất thiết cần thêm abstraction:

1. **Phát biểu lý do:** “V1 không còn phục vụ đơn mới; cần điều tra xem còn consumer lịch sử nào không.”
2. **Khoanh vùng:** Kiểm kê nơi dùng tĩnh, export, API ngoài, plugin, job và feature flag. Ghi rõ phạm vi và điểm chưa biết.
3. **Tìm nguồn chuẩn:** API/chính sách hiện hành nào thay thế? Nó có tên và test bảo vệ rõ không?
4. **Ngăn dùng mới:** Sửa caller sai, cập nhật ví dụ, đánh dấu deprecated và giới hạn import (khi cần).
5. **Bảo vệ baseline:** Test kết quả, lỗi, nhánh hiếm, hợp đồng ở ranh giới và các tình huống rollout/rollback đã xác nhận.
6. **Gỡ sử dụng theo từng đợt:** Chuyển consumer hợp lệ, chỉ giữ adapter tương thích nếu cần; không ép rollout đồng loạt khi client không thể nâng cấp cùng lúc.
7. **Xóa mã thật sự dư:** Bỏ implementation, export, config/flag đã hết hạn, comment-out, test **chỉ phục vụ contract không còn tồn tại**, snippet sai và tài liệu lỗi thời.
8. **Kiểm chứng sau xóa:** Build/type-check phù hợp, test có liên quan, contract/integration, kiểm tra route/job/consumer; ghi nhận quyết định và các rủi ro còn lại.

### Sơ đồ vòng đời ứng viên

```mermaid
flowchart LR
    S["Ứng viên không còn dùng"] --> E{"Bằng chứng đủ?"}
    E -- "Chưa" --> U["UNKNOWN: theo dõi, chặn caller mới nếu cần"]
    E -- "Có consumer hợp lệ" --> L["LEGACY: cô lập, có kế hoạch tương thích"]
    E -- "Không còn hợp đồng" --> R["RETIRED: chuyển caller, test, xóa"]
    U --> E
    L --> E
    R --> V["Kiểm chứng build, test và tài liệu"]
```

Các nhãn `UNKNOWN`, `LEGACY`, `RETIRED` trong sơ đồ là **trạng thái phân tích**, không phải chỉ dẫn sửa metadata của dự án. Cần phân biệt chúng với trạng thái “đã viết” của tài liệu.

### Đặc biệt lưu ý feature flag và rollback

Nhánh flag `false` trong môi trường production **hiện tại** có thể vẫn là đường rollback. Chỉ xóa khi kế hoạch rollout xác định nhánh cũ không cần nữa và việc bật lại đã bị vô hiệu hóa/loại bỏ theo quy trình. Xóa code mà giữ flag, hoặc xóa flag nhưng để rải nhánh cũ ở nhiều service, có thể làm tăng khó hiểu.

Với các hệ thống có consumer cập nhật không cùng lúc, có thể cần chiến lược **expand → migrate → contract**: triển khai API mới, chuyển consumer, đo/xác minh các phiên bản cũ, rồi mới bỏ tương thích. Không đặt deadline giả hoặc tuyên bố mọi consumer đã chuyển chỉ dựa vào test nội bộ.

## 8. Khi “không dùng” là kết luận sai: các phản ví dụ quan trọng

### 8.1. Một handler được framework gọi gián tiếp

```ts
// Minh họa ý định; cách đăng ký phụ thuộc framework.
class PaymentWebhookHandler {
  async onWebhook(payload: unknown): Promise<void> {
    // Đường vào từ HTTP/webhook adapter.
  }
}
```

Không có lời gọi `new PaymentWebhookHandler().onWebhook(...)` ở source **không có nghĩa handler chết** nếu framework/container đăng ký nó qua metadata, route hoặc dependency injection. Kiểm tra cơ chế đăng ký và contract HTTP trước khi xóa.

### 8.2. Fallback hiếm gặp

Nhánh xử lý mất kết nối DB phụ, chuyển sang vùng dự phòng hoặc phục hồi từ checkpoint có thể không xuất hiện trong phần lớn trace. Coverage thấp là lý do **bổ sung fault-injection/test**, không phải bằng chứng có thể xóa.

### 8.3. Một export public không được dùng trong package

Package có thể có consumer nằm ở repository khác hoặc phiên bản đã phát hành. Thay API là **quyết định về tương thích**, không chỉ về vệ sinh code. Nếu không có danh sách consumer chắc chắn, ghi nhận giới hạn xác minh và lên kế hoạch deprecation.

### 8.4. Mã nghiệp vụ lịch sử vẫn dùng cho audit

Một policy cũ có thể không được dùng cho giao dịch mới nhưng vẫn cần để giải thích, đối chiếu hoặc tái dựng kết quả lịch sử. Cần phân biệt **số tiền đã chốt** và **phép tính lại**; đừng tự xóa khả năng truy vết khi hợp đồng kiểm toán yêu cầu.

### 8.5. Mã được giữ làm tài liệu tham khảo

Nếu chỉ cần ghi lại **vì sao thuật toán trước bị thay**, mã production không phải nơi duy nhất lưu tri thức. Có thể lưu quyết định trong tài liệu và test regression, để version control giữ phiên bản source cũ. Nhưng nếu đó là **reference implementation** cần chạy trong kiểm chứng tương thích, hãy đặt tên, scope và test rõ ràng, thay vì trộn nó vào API hiện hành.

## 9. Ngăn việc nhân bản logic cũ trong quá trình review

Trong một PR có copy/paste đáng nghi, thay vì chỉ bình luận “đừng duplicate”, reviewer có thể kiểm tra:

| Câu hỏi review | Mục đích |
| --- | --- |
| Hàm nguồn có còn là **API được khuyến nghị** không? | Ngăn sao chép thứ đã retired hoặc deprecated |
| Chính sách mới có cùng ngữ nghĩa và thời điểm chốt không? | Tránh coi cú pháp giống nhau là hợp đồng giống nhau |
| Có test độc lập chứng minh kết quả đúng không? | Không bảo vệ cùng một lỗi ở hai bản sao |
| Phép validation, bảo mật, lỗi, transaction đã thay đổi từ bản cũ chưa? | Tránh hồi sinh bug đã sửa ở API hiện hành |
| Quy tắc thuộc module/policy nào, có thể gọi qua hợp đồng ổn định không? | Một nơi sở hữu trách nhiệm thay vì bản sao |
| Cần giữ legacy cho consumer cụ thể hay chỉ “phòng xa”? | Tránh tích tụ mã không có điều kiện bỏ |
| Docs/snippet/autocomplete có đang dẫn người mới tới hàm sai? | Ngăn lặp lỗi ở PR sau |

**Không buộc tái sử dụng mọi thuật toán giống nhau.** Nếu hai chính sách thực sự thay đổi độc lập, có thể giữ chúng tách biệt nhưng phải đặt tên/đặt module rõ. Mục đích là **giảm nguồn sai lệch**, không phải ép mọi code giống nhau gọi chung một helper.

### Chống “trùng mã” sinh từ quá khứ

Một cảnh báo hay gặp là nhiều module đều có:

```ts
// Dạng thường gây lỗi lâu dài:
const fee = legacyBase + Math.ceil(weight / 1000) * legacyRate;
```

Nếu một nhóm đã chuyển sang `quoteShippingV2` nhưng các module khác chép công thức legacy, thay vì tạo thêm helper chung cho các bản sao cũ, hãy:

1. Xác nhận **những nơi đó phục vụ đơn mới hay đơn lịch sử**.
2. Với đơn mới, sửa caller dùng **API hiện hành** và test giá độc lập.
3. Với đơn lịch sử, giữ policy có tên theo phiên bản nếu hợp đồng yêu cầu.
4. Ngăn nhân bản tương lai bằng import boundary, docs, review và CI phù hợp.

Một bản sao ít khi tự là “điểm chuẩn” để quyết định giữ mã cũ. Phải quay về **ngữ nghĩa và trách nhiệm**.

## 10. Các chỉ số hữu ích và giới hạn

| Tín hiệu | Dùng để làm gì | Không thể kết luận |
| --- | --- | --- |
| Số hàm/nhánh không có tham chiếu tĩnh | Sàng lọc candidate | Mọi candidate đều chết |
| Coverage của nhánh cũ | Biết cần test thêm hoặc phân tích | Không covered nghĩa là không dùng |
| Số caller của API deprecated | Theo dõi migration **trong phạm vi kiểm kê** | Không còn consumer ngoài repo |
| Telemetry số lần gọi legacy | Xem tần suất và điều kiện sử dụng | Không có event = chắc chắn không được gọi |
| Số PR mới import module legacy | Đo khả năng phòng tái sử dụng sai | Mọi import legacy đều bất hợp lệ |
| Số snippet/tài liệu trỏ tới API cũ | Xác định nơi dễ khiến người mới sao chép | Mọi tài liệu cũ cần xóa, kể cả lịch sử được chủ đích lưu |
| Bug do copy logic lỗi thời | Bằng chứng tác động thực tế | Chỉ xóa code sẽ tự ngăn bug khác |
| Số rule/feature flag không chủ sở hữu | Ưu tiên review vòng đời | Cờ có thể xóa an toàn mà không cần kế hoạch |

Thay vì KPI “xóa được bao nhiêu dòng”, hãy đánh giá **số API hiện hành bị nhầm lẫn, số caller mới dùng nhầm legacy, số điểm phải sửa khi chính sách thay đổi và số regression do nguồn sự thật cũ**. Chỉ số giúp khoanh vùng và theo dõi, không thay thế kiểm chứng chuyên môn.

## 11. Bài tập vận dụng

### Bài tập A — Hàm không có tham chiếu trong repository

Một package xuất `formatLegacyInvoice()`. Tìm trong app thấy không có caller, nhưng package đã phát hành cho đối tác. Có thể xóa hàm ngay không?

*Gợi ý:* Chưa đủ bằng chứng. Cần xác định contract public, phiên bản consumer, khả năng gọi từ JS/ngoài repo. Có thể deprecate, giới thiệu API mới, theo dõi migration và versioning trước khi xóa.

### Bài tập B — Flag tạm tắt

`legacyCheckout` đang nằm sau cờ `enableLegacyCheckout=false` trong production. Không thấy log gọi 30 ngày. Team muốn xóa nhanh để giảm 400 dòng. Cần hỏi gì?

*Gợi ý:* Cờ có dùng cho rollback hay tenant đặc thù? Có môi trường nào bật không? Có kế hoạch sunset và test đường khôi phục chưa? Không có log trong một khoảng quan sát không chứng minh hết hợp đồng.

### Bài tập C — Copy-paste mã cũ

Trang Preview mới import `quoteShippingV1` vì đó là ví dụ đầu tiên trong docs. Với 1200 g ở REMOTE, preview báo 3400 cents trong khi checkout báo 4100. Bạn xử lý cả **lỗi hiện tại** lẫn **nguyên nhân tái diễn** như thế nào?

*Gợi ý:* Sửa preview dùng API hiện hành, test giá độc lập và caller. Sau đó cập nhật ví dụ, tên/export/deprecation/lint phù hợp để tránh tính năng sau lại import V1. Không xóa V1 trước khi đánh giá consumer lịch sử.

### Bài tập D — Test “giữ sống” policy cũ

Một helper cũ chỉ được gọi từ unit test đã lỗi thời, không có consumer hợp lệ. Có nên giữ mã production chỉ vì các test đó vẫn xanh?

*Gợi ý:* Test xanh chỉ nói hàm làm đúng theo kỳ vọng cũ. Nếu hợp đồng đã hết, cần xác minh rồi gỡ cả helper và test dành riêng cho contract đã retired; giữ lại test regression chống quay lại hành vi sai nếu có giá trị.

### Bài tập E — Logic giống nhau nhưng hai trách nhiệm

`calculateMarketingDiscount` và `calculateSupplierRebate` cùng tính 5%. Marketing đã chuyển sang chính sách 7%, còn rebate giữ 5%. Một helper `calculateFivePercent()` vẫn được cả hai module import. Đây là mã chết, Duplicate Code hay abstraction sai?

*Gợi ý:* Có thể là **mã chia sẻ sai ngữ nghĩa** và một nguồn quy tắc lỗi thời. Cần đọc hợp đồng từng miền, không ép hai chính sách vào một hàm chỉ vì cú pháp từng giống. Sửa caller marketing theo policy được sở hữu rõ, test trường hợp khác nhau.

### Bài tập F — Dynamic entry point

Một handler không có caller tĩnh và không được test chạm, nhưng có decorator đăng ký event consumer. Cần xác minh gì trước khi xóa?

*Gợi ý:* Cơ chế registration, subscription còn tồn tại, payload, môi trường/tenant, consumer bên ngoài, lỗi khi không có handler. Coverage không đủ làm chứng cứ.

### Mẫu hồ sơ quyết định cho một ứng viên mã chết

```text
Ứng viên:          quoteShippingV1
Lý do nghi vấn:     Checkout mới đã dùng quoteShippingV2
Phạm vi kiểm kê:    Repo hiện tại, public exports, docs, tests
Phạm vi chưa rõ:    Package/consumer ngoài repo
Chính sách chuẩn:   checkoutShippingFeeCents cho đơn mới
Rủi ro lan truyền:  Ví dụ cũ và auto-import trỏ tới V1
Bằng chứng lỗi:     Preview mới tính 3400 thay vì 4100 cents
Hành động ngay:     Chuyển preview; test caller; sửa docs
Đường tương thích:  Chỉ giữ V1 nếu có hợp đồng lịch sử thật
Phòng ngừa:         Tên legacy, giới hạn export/import, review, CI
Điều kiện xóa:      Consumer/hợp đồng được xác minh đã hết
Test:               Giá và lỗi hiện hành; hợp đồng lịch sử nếu có
Kết quả mong muốn:  Đơn mới chỉ có một nguồn báo phí chuẩn
```

## Ghi nhớ

**Mã chết không chỉ chiếm chỗ: nếu nó còn hiện diện như API, ví dụ hoặc nguồn copy-paste, nó có thể được “hồi sinh” thành chức năng mới với quy tắc lỗi thời.** Hãy phân biệt mã không thể thực thi, mã không được tham chiếu trong phạm vi kiểm kê, mã deprecated còn người dùng, nhánh fallback và mã thực sự dư. Dùng **ngữ cảnh, tham chiếu, hợp đồng, telemetry, test và lịch sử thay đổi** để kiểm chứng. Sau đó **ngăn caller mới sử dụng sai**, cô lập phần legacy cần giữ, chuyển các đường dùng hợp lệ và chỉ xóa khi bằng chứng cùng chính sách tương thích cho phép. Refactoring tốt không chỉ làm ít dòng hơn mà còn giúp **người phát triển tiếp theo nhận ra đâu là đường hiện hành và không vô tình sao chép một quy tắc đã hết hiệu lực**.
