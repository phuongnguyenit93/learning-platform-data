# Phân biệt hằng số bất biến với trạng thái toàn cục có thể thay đổi

## Mục tiêu bài học

Trong chương **Dữ liệu toàn cục (Global Data)**, một vấn đề thiết kế thường xuất hiện khi nhiều phần của hệ thống có thể **đọc hoặc sửa cùng một trạng thái** mà không nhìn thấy sự phụ thuộc ấy trong chữ ký hàm. Một thay đổi tại nơi này có thể làm kết quả tại nơi khác thay đổi theo thứ tự thực thi, thời điểm hoặc yêu cầu đang được xử lý.

Tuy nhiên, **dữ liệu được khai báo ở phạm vi module hoặc ứng dụng không tự động là code smell**. Một hằng số bất biến, chẳng hạn giới hạn kỹ thuật cố định hoặc tên sự kiện được định nghĩa một lần, khác rất xa một biến toàn cục chứa `currentTenantId`, `currentUser` hoặc `discountRate` mà bất kỳ luồng nào cũng có thể ghi đè.

Bài học tập trung vào yêu cầu: **“Phân biệt hằng số bất biến với trạng thái toàn cục có thể thay đổi.”** Đây là một phần của quá trình chẩn đoán code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, nhằm giảm rủi ro về trách nhiệm và khả năng bảo trì. Chúng ta sẽ kiểm chứng bằng ngữ cảnh, test và những chỉ số có ý nghĩa, thay vì tự động thay mọi biến `global` bằng dependency injection.

Sau bài học, bạn có thể:

- Phân biệt **phạm vi truy cập**, **khả năng gán lại biến**, **khả năng thay đổi đối tượng** và **khả năng thay đổi kết quả quan sát được**.
- Giải thích vì sao `const`, `readonly` và `as const` trong TypeScript không đồng nghĩa với bất biến sâu ở runtime.
- Nhận diện trạng thái chung bị ghi từ nhiều nơi, gây **phụ thuộc ẩn, rò rỉ ngữ cảnh giữa request, test phụ thuộc thứ tự hoặc lỗi cạnh tranh**.
- Phân biệt **cấu hình ổn định**, **ngữ cảnh theo request**, **trạng thái có chủ sở hữu**, **cache có kiểm soát** và **trạng thái toàn cục nguy hiểm**.
- Chọn cách xử lý có điều kiện: hằng số bất biến, tham số rõ ràng, pure function, request context, service có trách nhiệm, dependency injection hoặc giữ một singleton có kiểm soát.
- Thiết kế test phát hiện rò rỉ state, sự phụ thuộc thứ tự chạy và sai khác trong các lời gọi bất đồng bộ.

## 1. “Toàn cục” nói về phạm vi; “bất biến” nói về khả năng thay đổi

Hai thuộc tính này **khác nhau**:

- **Global/shared scope:** giá trị hoặc đối tượng có thể được truy cập từ nhiều chức năng, module, request, worker hoặc thành phần trong một phạm vi xác định.
- **Mutability:** giá trị hoặc các trường bên trong đối tượng có thể bị thay đổi sau khi tạo.
- **Visibility:** ai được quyền đọc hoặc có tham chiếu đến giá trị?
- **Ownership:** ai có thẩm quyền thay đổi và bảo đảm các bất biến của giá trị?
- **Lifetime:** giá trị tồn tại trong một lời gọi, một request, một phiên, một process hay qua nhiều lần deploy?

Một biến có phạm vi module có thể là **hằng số bất biến an toàn**. Một đối tượng mutable chỉ được một aggregate quản lý có thể là thiết kế đúng. Một biến `const` trỏ tới object được mọi request chỉnh sửa có thể là **trạng thái dùng chung nguy hiểm**, dù không ai gán lại biến ấy.

### Ma trận khởi đầu

| Dạng dữ liệu | Truy cập rộng? | Có thể thay đổi? | Nhận định |
| --- | --- | --- | --- |
| `const MAX_RETRY_ATTEMPTS = 3` | Có thể | Giá trị số không đổi qua binding này | Thường là hằng số hợp lý nếu hợp đồng ổn định |
| `const FEATURE_FLAGS = { newCheckout: false }` | Có thể | Thuộc tính object có thể sửa ở runtime | Có thể là trạng thái dùng chung trá hình |
| `let currentLocale = "vi-VN"` | Có thể | Có thể gán lại | Đáng điều tra nếu được cập nhật theo request |
| `const cache = new Map()` | Có thể | Nội dung Map thay đổi được | Trạng thái chung; có thể chính đáng nếu được quản lý |
| `const now = Date.now()` | Có thể | Binding không đổi | Giá trị được chụp một lần, **không phải đồng hồ hiện tại** |
| `const clock = { now: () => Date.now() }` | Có thể | Kết quả gọi thay đổi theo thời gian | Binding ổn định, nhưng hành vi không thuần túy |
| Dữ liệu mutable trong một entity của một request | Không nhất thiết | Có | Có thể phù hợp nếu ownership và lifecycle rõ |

Không thể chấm điểm tốt/xấu chỉ bằng từ khóa `const`, `static` hay `global`. **Tính bất biến thực tế và phạm vi sử dụng** mới là phần cần phân tích.

## 2. Ví dụ TypeScript: `const` không làm object bất biến

Một nhầm lẫn phổ biến là nghĩ rằng `const` nghĩa là toàn bộ cấu trúc dữ liệu không đổi:

```ts
const DEFAULT_FEE_RULE = {
  rateBasisPoints: 200,
  minimumFeeVnd: 500
};

// Hợp lệ trong JavaScript/TypeScript:
DEFAULT_FEE_RULE.rateBasisPoints = 300;

// Không hợp lệ vì gán lại binding const:
// DEFAULT_FEE_RULE = { rateBasisPoints: 400, minimumFeeVnd: 500 };
```

`const` chỉ chặn **gán lại binding**, không tự ngăn **thay đổi thuộc tính của object**. Khi object được import hoặc truyền tới nơi khác, các bên có thể cùng nhìn thấy thay đổi đó.

### `readonly` và `as const` giúp gì?

```ts
type FeeRule = Readonly<{
  rateBasisPoints: number;
  minimumFeeVnd: number;
}>;

const RULE: FeeRule = {
  rateBasisPoints: 200,
  minimumFeeVnd: 500
};

// TypeScript báo lỗi khi biên dịch:
// RULE.rateBasisPoints = 300;

const LEVELS = ["STANDARD", "PREMIUM"] as const;
// TypeScript cũng ngăn LEVELS.push("GOLD") trong đoạn mã đúng kiểu.
```

`Readonly<T>` và `as const` chủ yếu là **ràng buộc kiểu tại thời điểm biên dịch**. JavaScript được sinh ra không tự đóng băng object, và code JavaScript khác, ép kiểu không an toàn hoặc các tham chiếu mutable có thể vẫn thay đổi dữ liệu.

### `Object.freeze` cũng có giới hạn

```ts
const SETTINGS = Object.freeze({
  fee: {
    rateBasisPoints: 200
  }
});

// SETTINGS.fee không được gán lại trên object ngoài đã freeze.
// Nhưng object lồng bên trong chưa bị freeze:
SETTINGS.fee.rateBasisPoints = 300;
```

`Object.freeze` là **đóng băng nông (shallow)**: nó bảo vệ thuộc tính trực tiếp của object được freeze, nhưng không tự đóng băng mọi object con. Với cấu trúc lồng nhau hoặc Map/Set, cần hiểu chính xác thao tác nào vẫn có thể làm state thay đổi. **`Object.freeze(new Map())` không chặn các phương thức `set` hoặc `delete` của Map.**

Đối với những hằng số cần bảo vệ chặt chẽ, có thể ưu tiên **giá trị nguyên thủy**, object được đóng băng đúng cấp, các value object bất biến được thiết kế cẩn thận, hoặc **không chia sẻ tham chiếu mutable**. Không cần áp dụng deep freeze cho mọi cấu trúc, vì còn chi phí, khả năng tương thích và nhu cầu thay đổi hợp lệ.

## 3. Khi hằng số phạm vi module là thiết kế phù hợp

Ví dụ:

```ts
export const MAX_ENROLLMENT_RETRIES = 3;

export const ENROLLMENT_STATUS = Object.freeze({
  PENDING: "PENDING",
  CONFIRMED: "CONFIRMED",
  CANCELLED: "CANCELLED"
} as const);
```

Các giá trị trên có thể là hằng số dùng chung chính đáng nếu:

1. Chúng thực sự là **một phần của hợp đồng ổn định** hoặc giá trị cố định của thuật toán.
2. Không có nơi nào được phép sửa giá trị trong lúc request khác đang chạy.
3. Tên, đơn vị và ý nghĩa được diễn đạt rõ.
4. Mỗi nơi sử dụng cần cùng một **ngữ nghĩa**, không chỉ tình cờ cùng con số.
5. Khi cần đổi chính sách, quy trình thay đổi và test được xác định.

Nhưng một hằng số tên `PREMIUM_DISCOUNT = 0.1` có thể chưa đủ nếu các giao dịch lịch sử phải dùng **phiên bản chính sách tại thời điểm đặt hàng**. Việc một giá trị bất biến ở runtime không chứng minh nó phải được **dùng chung cho mọi thời điểm và mọi thị trường**.

**Bất biến không đồng nghĩa với đúng ngữ cảnh.** Có thể cần truyền policy version hoặc snapshot của quy tắc thay vì dùng một hằng số “mới nhất” cho mọi hóa đơn.

## 4. Dấu hiệu đặc trưng của Global Data có thể thay đổi

Một trường hợp đáng điều tra thường có cả ba đặc điểm:

- **Có state chung:** nhiều luồng đọc cùng một nơi lưu giá trị.
- **Có đường ghi:** một hoặc nhiều thành phần có thể thay đổi state ấy.
- **Có phụ thuộc hành vi:** kết quả của một luồng phụ thuộc vào việc thành phần khác vừa thay đổi state hay chưa.

Ví dụ:

```ts
// module: preferences.ts
export let currentLocale = "vi-VN";

export function setCurrentLocale(locale: string): void {
  currentLocale = locale;
}
```

Nếu `currentLocale` đại diện cho **một giá trị cấu hình cố định của ứng dụng desktop đơn người dùng**, việc chia sẻ có thể có lý do. Nếu nó đại diện cho **locale của request đang xử lý trên server**, nó có thể gây lỗi: request B thay đổi giá trị mà request A sắp đọc.

### Những biểu hiện thường gặp

| Dấu hiệu | Rủi ro | Cần kiểm chứng |
| --- | --- | --- |
| `currentUser` hoặc `currentTenantId` ở phạm vi module | Ngữ cảnh request A bị request B ghi đè | Mô hình request, async, worker, tenant |
| Mutable `DEFAULTS` được sửa từ test hoặc handler | Thứ tự test ảnh hưởng kết quả | Mutator, nơi reset, vòng đời process |
| Singleton có `setActivePolicy` | Một request vô tình đổi chính sách của request khác | Mục đích update, version và phạm vi tác động |
| `Map`/`Set` dùng chung không có chủ sở hữu rõ | Cache sai, thiếu invalidation, rò dữ liệu giữa tenant | Key, eviction, TTL, đồng thời, phân quyền |
| Cờ global `isMaintenanceMode` | Khác biệt giữa các instance hoặc thời điểm | Nguồn điều khiển, đồng bộ và audit |
| Hàm không nhận input nhưng đọc biến ngoài | Dependency ẩn, khó test | Nguồn phụ thuộc và tác dụng phụ |
| Test chỉ xanh khi chạy cả suite theo thứ tự cụ thể | State còn sót giữa các test | Reset, isolation và setup/teardown |

Một giá trị chung có thể vừa **được phép thay đổi** vừa **đúng thiết kế** nếu đó là trạng thái có chủ sở hữu rõ, hợp đồng nhất quán và cơ chế cập nhật an toàn. Ví dụ bộ đếm, cache hoặc registry có thể cần sống suốt process. **Không tự kết luận tất cả singleton đều xấu**.

## 5. Ví dụ xuyên suốt: rò rỉ locale giữa hai request

Giả sử một API tạo bản xem trước biên nhận ghi danh. Mỗi request chỉ định ngôn ngữ hiển thị. Một người lập trình dùng biến module để tránh truyền locale qua các hàm:

```ts
type ReceiptRequest = Readonly<{
  enrollmentId: string;
  locale: "vi-VN" | "en-US";
}>;

type EnrollmentSummary = Readonly<{
  id: string;
  courseTitle: string;
}>;

type EnrollmentRepository = {
  load(id: string): Promise<EnrollmentSummary>;
};

let currentReceiptLocale: "vi-VN" | "en-US" = "vi-VN";

function formatReceipt(
  enrollment: EnrollmentSummary,
  locale: "vi-VN" | "en-US"
) {
  return {
    enrollmentId: enrollment.id,
    title: enrollment.courseTitle,
    locale
  };
}

async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  currentReceiptLocale = request.locale;
  const enrollment = await repo.load(request.enrollmentId);
  return formatReceipt(enrollment, currentReceiptLocale);
}
```

`formatReceipt` ở đây chỉ trả về một object minh họa để dễ quan sát **locale đã được chọn**; trong sản phẩm thật, formatter còn có thể chuyển văn bản hoặc định dạng số theo locale. Ví dụ không giả định các hệ thống thanh toán cụ thể.

### Lỗi xảy ra như thế nào?

Khi `await repo.load(...)` tạm dừng hàm, request khác có thể chạy và sửa biến module:

| Thời điểm | Request A | Request B | `currentReceiptLocale` |
| --- | --- | --- | --- |
| t1 | Đặt `vi-VN` | Chưa bắt đầu | `vi-VN` |
| t2 | Đang chờ repository | Đặt `en-US` | `en-US` |
| t3 | Vẫn chờ | Đang chờ repository | `en-US` |
| t4 | Hoàn tất tải, tạo receipt | Vẫn chờ | `en-US` |
| t5 | Receipt A trả về locale sai | Hoàn tất | `en-US` |

Đây là **race về thứ tự hoàn thành bất đồng bộ**. JavaScript trong một event loop có thể chỉ thực thi một đoạn code đồng bộ tại một thời điểm, nhưng hai tác vụ async vẫn **xen kẽ qua `await`** và chia sẻ state.

Sơ đồ:

```mermaid
sequenceDiagram
    participant A as Request A (vi-VN)
    participant G as currentReceiptLocale
    participant B as Request B (en-US)
    A->>G: Ghi vi-VN
    A-->>A: await repo.load(A)
    B->>G: Ghi en-US
    B-->>B: await repo.load(B)
    A->>G: Đọc locale
    G-->>A: en-US (sai ngữ cảnh)
```

Nếu biến toàn cục là `currentTenantId` và được dùng để lọc dữ liệu, tác hại có thể nghiêm trọng hơn: truy xuất sai tenant hoặc vi phạm phân tách dữ liệu. Đây là **rủi ro cần thiết kế bảo vệ**, không phải khẳng định mọi hệ thống có biến global đều đã xảy ra rò rỉ.

## 6. Refactoring nhỏ: truyền ngữ cảnh theo lời gọi

Trong ví dụ, locale thuộc **request**, không thuộc **process**. Giải pháp trực tiếp nhất là giữ locale ở biến cục bộ và chuyển qua tham số rõ ràng.

```ts
async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  const enrollment = await repo.load(request.enrollmentId);
  return formatReceipt(enrollment, request.locale);
}
```

`request.locale` là dữ liệu của riêng lời gọi; request khác không thể sửa nó bằng cách gán vào biến module `currentReceiptLocale`. Nếu request object có thể bị caller mutate trong khi chờ, cần **copy hoặc chuẩn hóa đầu vào tại biên** theo hợp đồng, ví dụ `const locale = request.locale` trước `await`.

Phiên bản ghi rõ snapshot:

```ts
async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  const locale = request.locale;
  const enrollmentId = request.enrollmentId;

  const enrollment = await repo.load(enrollmentId);
  return formatReceipt(enrollment, locale);
}
```

Ở đây, `locale` và `enrollmentId` là giá trị chuỗi nguyên thủy, được chụp tại đầu lời gọi. Không cần biến global, mutex, request registry hoặc cơ chế cấu hình mới.

### Khi qua nhiều tầng

Có thể dùng một **ngữ cảnh nhỏ, bất biến về ý nghĩa**:

```ts
type ReceiptContext = Readonly<{
  locale: "vi-VN" | "en-US";
  tenantId: string;
}>;

function formatEnrollmentTitle(
  enrollment: EnrollmentSummary,
  context: Pick<ReceiptContext, "locale">
) {
  return formatReceipt(enrollment, context.locale);
}
```

Không truyền toàn bộ request HTTP, user session, DB connection hay dữ liệu nhạy cảm vào mọi hàm “cho tiện”. Nếu một hàm chỉ cần locale, ưu tiên truyền locale hoặc một projection hẹp. **Tránh biến việc xóa global state thành một “God Context” mới** chứa mọi dependency và state.

## 7. Test phát hiện rò rỉ state do xen kẽ async

Một test gọi `renderReceipt` tuần tự có thể luôn xanh: không có request nào xen vào lúc chờ. Muốn phát hiện lỗi, cần **điều khiển thứ tự hoàn tất** của hai request.

Ví dụ pseudocode theo phong cách Jest/Vitest:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}

test("locale của hai request không ảnh hưởng nhau", async () => {
  const a = deferred<EnrollmentSummary>();
  const b = deferred<EnrollmentSummary>();

  const repo: EnrollmentRepository = {
    load(id) {
      return id === "A" ? a.promise : b.promise;
    }
  };

  const requestA = renderReceipt(
    { enrollmentId: "A", locale: "vi-VN" },
    repo
  );
  const requestB = renderReceipt(
    { enrollmentId: "B", locale: "en-US" },
    repo
  );

  // Request B đã bắt đầu và có cơ hội ghi global trước khi A hoàn tất.
  a.resolve({ id: "A", courseTitle: "Algorithms" });
  b.resolve({ id: "B", courseTitle: "Databases" });

  const resultA = await requestA;
  const resultB = await requestB;

  expect(resultA.locale).toBe("vi-VN");
  expect(resultB.locale).toBe("en-US");
});
```

Nếu dùng **phiên bản lỗi ở mục 5**, phép thử có thể trả `en-US` cho request A và thất bại. Với phiên bản nhận context rõ ở mục 6, hai kết quả đúng.

**Điều kiện test:** dùng đúng implementation đang đánh giá, tránh mock thay luôn phần logic cần kiểm. Test minh họa này chứng minh một tình huống xen kẽ cụ thể; nó không thay thế kiểm thử cô lập tenant, xác thực phân quyền và các luồng async khác của hệ thống thật.

### Test thêm điều gì?

- **Đảo thứ tự hoàn tất:** B hoàn thành trước A và ngược lại.
- **Nhiều locale hoặc tenant:** đảm bảo kết quả thuộc đúng ngữ cảnh yêu cầu.
- **Lỗi repository:** request lỗi không để lại thay đổi trạng thái chung ảnh hưởng request sau.
- **Chạy độc lập:** test không được phụ thuộc vào một test khác reset biến module trước đó.
- **Khởi tạo nhiều instance:** nếu deployment nhiều process, kiểm tra giả định về nguồn state ở mỗi instance.
- **Contract/API test:** response không đổi schema, chỉ sửa lỗi rò ngữ cảnh.

Không chỉ kiểm “kết quả luôn đúng nếu chạy riêng từng hàm”: **lỗi Global Data thường xuất hiện khi các luồng tương tác**.

## 8. Một đối tượng singleton có state có luôn là lỗi?

Không. Singleton hoặc service sống lâu có thể phù hợp khi state **thực sự thuộc cấp ứng dụng/process**, có chủ sở hữu rõ và mọi caller đều cần cùng trạng thái ấy.

Các ví dụ có thể chính đáng:

- **Cache dùng chung** với key, TTL, eviction, invalidation, bảo vệ dữ liệu và chính sách đồng bộ.
- **Connection pool** quản lý các kết nối tài nguyên, không mang ngữ cảnh người dùng của một request.
- **Bộ phát số thứ tự hoặc bộ đếm metrics** với primitive/thread-safe phù hợp.
- **Registry khởi tạo một lần**, sau đó được coi như read-only.
- **Bảng cấu hình đã xác thực**, được công bố theo một version xác định.
- **Feature flag service** có cơ chế cập nhật, quan sát và rollback do hệ thống vận hành sở hữu.

Vấn đề không phải tên `Singleton` mà là **state nào đang chia sẻ, ai có quyền đổi, thay đổi có ý nghĩa gì và người đọc có nhìn thấy dependency hay không**.

### Một cache mẫu

```ts
type CourseSummary = Readonly<{
  id: string;
  title: string;
}>;

class CourseSummaryCache {
  private readonly entries = new Map<string, CourseSummary>();

  get(courseId: string): CourseSummary | undefined {
    return this.entries.get(courseId);
  }

  set(courseId: string, summary: CourseSummary): void {
    this.entries.set(courseId, { ...summary });
  }

  clear(): void {
    this.entries.clear();
  }
}
```

Đây là một lớp **quản lý trạng thái mutable rõ chủ sở hữu**, chưa phải cache production đầy đủ. Nó thiếu TTL, giới hạn bộ nhớ, cơ chế invalidation, phân tách tenant, kiểm soát cập nhật đồng thời và quy tắc xử lý dữ liệu lỗi thời. Nếu cache chứa dữ liệu riêng tư, key chỉ có `courseId` có thể không đủ để phân tách theo quyền truy cập. Bài học không phải “cache global an toàn”; mà là **state chung cần contract và ownership cụ thể**.

## 9. Cấu hình: bất biến theo phiên hay thay đổi lúc chạy?

Cấu hình hay bị đánh đồng với hằng số. Nhưng có ít nhất ba loại:

| Loại | Ví dụ | Cách quản lý |
| --- | --- | --- |
| **Hằng số thuật toán/hợp đồng** | Số trạng thái hợp lệ, tên event, giới hạn kỹ thuật đã được xác nhận | Khai báo bất biến rõ ràng, test ý nghĩa |
| **Cấu hình đọc lúc khởi động** | Base URL, timeout, policy version của một instance | Parse/validate một lần, truyền hoặc inject snapshot ổn định |
| **Cấu hình thay đổi lúc chạy** | Feature flag, giới hạn theo tenant, policy rollout | Có nguồn sở hữu, version, atomic update/consistency và quan sát |

Ví dụ đọc từ môi trường:

```ts
const RETRY_LIMIT = Number(process.env.RETRY_LIMIT ?? "3");
```

`RETRY_LIMIT` là **binding không gán lại**, nhưng nó đã đọc một nguồn bên ngoài tại **thời điểm module được khởi tạo**. Trong ứng dụng thật cần validate `Number.isSafeInteger`, miền hợp lệ và lỗi cấu hình. Các process khác nhau có thể khởi chạy với cấu hình khác nhau; biến này không tự trở thành **một giá trị bất biến của toàn hệ thống phân tán**.

Đối với yêu cầu “cấu hình thay đổi sau deploy”, không thể đơn giản thay một binding `const` bằng `let` global rồi cho mọi thành phần sửa. Cần quyết định:

- Ai được phép cập nhật và theo quy trình nào?
- Giá trị có version hoặc mốc hiệu lực không?
- Một request đang chạy sẽ đọc **một snapshot nhất quán**, hay được phép thấy hai phiên bản trong cùng một nghiệp vụ?
- Mỗi instance nhận cập nhật từ nguồn nào và khi nào?
- Nếu cập nhật lỗi hoặc nhận một phần, fallback được định nghĩa ra sao?
- Giao dịch lịch sử cần giữ version của chính sách hay snapshot kết quả?

**Cấu hình có thể là state toàn cục hợp lệ**, nhưng cũng cần phân tích sự nhất quán và quyền thay đổi giống những state khác.

## 10. Phạm vi chia sẻ không đồng nhất trên mọi hệ thống

Cụm “toàn cục” dễ gây ngộ nhận rằng mọi request, process và máy chủ đều dùng cùng một biến. Trên thực tế:

- Một biến ở **module scope của Node.js** thường được chia sẻ giữa các nơi import cùng instance module **trong cùng môi trường chạy/module cache**.
- Các **process** khác nhau không tự chia sẻ heap JavaScript. Vì vậy, hai process có thể có hai bản `let globalState` khác nhau.
- **Worker threads** có JavaScript heap/isolate riêng theo cơ chế runtime; nếu dùng cơ chế shared memory phải có đồng bộ phù hợp.
- Trên **serverless**, một instance được tái sử dụng có thể giữ state giữa nhiều invocation, nhưng không được dựa vào việc mọi invocation gặp cùng một instance.
- Trên **client**, phạm vi module có thể sống theo vòng đời ứng dụng/tab và được dùng chung giữa các component, tùy bundler và framework.
- Trong **test runner**, module cache, isolation và môi trường song song có thể khác nhau theo cấu hình.

Hệ quả: một cache mutable ở phạm vi module không phải cache **phân tán nhất quán**. Một global `currentTenant` vừa không an toàn trong cùng process khi xử lý đồng thời, vừa **không đáng tin làm nguồn sự thật** khi ứng dụng có nhiều instance.

Đừng suy luận về phạm vi state chỉ từ tên `global`. Hãy xác định **runtime, process model, deployment và lifecycle thực tế**.

## 11. Phân biệt bốn kiểu dependency khi chẩn đoán

### 11.1. Hàm thuần túy đọc hằng số ổn định

```ts
const POINTS_PER_COMPLETED_LESSON = 10;

function earnedPoints(completedLessons: number): number {
  return completedLessons * POINTS_PER_COMPLETED_LESSON;
}
```

Nếu `POINTS_PER_COMPLETED_LESSON` thực sự cố định cho chính sách đang dùng, hàm có kết quả xác định theo input trong phạm vi đó. Không cần luôn truyền con số 10 qua mọi lớp chỉ để tránh “global”.

Nếu có nhiều chính sách theo thời điểm, cần **policy input hoặc version** rõ hơn. Một hằng số tiện dụng không thể giải quyết khác biệt về ngữ cảnh nghiệp vụ.

### 11.2. Hàm đọc state toàn cục thay đổi

```ts
let activeRateBasisPoints = 200;

function calculateFeeVnd(subtotalVnd: number): number {
  return Math.round(
    subtotalVnd * activeRateBasisPoints / 10_000
  );
}
```

Cùng `subtotalVnd` có thể cho kết quả khác khi ai đó cập nhật `activeRateBasisPoints`. Dependency vào **thời điểm và người thay đổi rate** bị ẩn trong thân hàm.

### 11.3. Hàm nhận dependency tường minh

```ts
type FeePolicy = Readonly<{
  rateBasisPoints: number;
}>;

function calculateFeeVnd(
  subtotalVnd: number,
  policy: FeePolicy
): number {
  return Math.round(
    subtotalVnd * policy.rateBasisPoints / 10_000
  );
}
```

Bây giờ người gọi phải xác định policy và có thể chọn đúng version. Điều này cải thiện khả năng test và truy vết. Nó **không tự đảm bảo policy object bất biến ở runtime** nếu caller giữ và mutate reference; có thể chụp giá trị nguyên thủy hoặc tạo immutable snapshot theo yêu cầu.

### 11.4. Service sở hữu state với thao tác được kiểm soát

Một trạng thái chung có thể cần tồn tại lâu và được cập nhật. Khi đó, một service có **API rõ nghĩa, phân quyền, version và test** có thể phù hợp hơn biến export mutable:

```ts
interface FeePolicyProvider {
  getPolicyFor(
    orderCreatedAtUtcMs: number
  ): Promise<FeePolicy>;
}
```

Interface ở đây mô tả ranh giới sở hữu policy, không khẳng định mọi hệ thống cần một provider async. Nếu chính sách luôn cố định, một tham số hoặc hằng số đã được xác nhận có thể đơn giản hơn. **Tránh thay một biến global bằng một tầng abstraction vô ích**.

## 12. Khi nào nên dùng dependency injection và khi nào không?

**Dependency injection (DI)** có ích khi thành phần thực sự phụ thuộc một nguồn hành vi hoặc tài nguyên cần thay thế/kiểm thử: repository, clock, logger, gateway, policy provider. Tuy nhiên, chuyển mỗi hằng số thành interface và factory có thể tạo **Premature Generalization**.

| Tình huống | Phương án thường hợp lý |
| --- | --- |
| Một giới hạn nguyên thủy bất biến, có ý nghĩa toàn module | Hằng số module hoặc value object đơn giản |
| Hàm tính toán cần rate theo đơn hàng | Truyền rate hoặc policy snapshot |
| Controller cần DB/SDK | Inject repository/port thích hợp |
| Locale theo request | Truyền tham số/request-scoped context |
| Cache dùng chung có TTL và invalidation | Service/cache có ownership, lifetime rõ |
| Feature flag cập nhật runtime theo tenant | Provider và snapshot/consistency có hợp đồng |
| Một biến local không dùng chung | Giữ local, không cần DI |

Một bẫy là inject **singleton service** nhưng service vẫn giữ field `currentUser` được cập nhật ở mỗi request. DI **không xóa rủi ro mutable global**; scope và quyền thay đổi state mới quyết định an toàn.

## 13. Các loại lỗi thường do trạng thái toàn cục mutable

| Loại lỗi | Tình huống | Test hoặc bằng chứng phù hợp |
| --- | --- | --- |
| **Order-dependent tests** | Test A đổi cấu hình, test B dùng giá trị mới | Chạy test đơn lẻ/đảo thứ tự, reset có chủ đích |
| **Async interleaving** | Request A chờ I/O, B đổi `currentLocale` | Test hai request điều khiển thứ tự hoàn tất |
| **Cross-tenant contamination** | Cache hoặc global chứa tenant A được tenant B đọc | Integration test phân tách tenant, key/scope đúng |
| **Không nhất quán giữa instance** | Mỗi process có `isMaintenanceMode` riêng | Test/quan sát cập nhật từ nguồn dùng chung |
| **Thay đổi không truy vết** | Bất kỳ module nào cũng set `discountRate` | Tìm đường ghi, log/audit owner nếu cần |
| **Lỗi rollback** | Flag global bị bật lại sai trạng thái | Test transition, config version, rollback policy |
| **Memory leak** | Global Map giữ dữ liệu vô hạn | Kiểm tra eviction, giới hạn và vòng đời |
| **Khác biệt theo thời gian** | Thời gian, random hoặc config bị đọc ẩn | Clock/random được truyền phù hợp khi cần kiểm thử |

Không phải mọi lỗi đều giải quyết bằng cách “thêm lock”. Ví dụ `currentLocale` là **state sai phạm vi**, giải pháp là dùng dữ liệu theo request, không phải bắt toàn hệ thống xử lý một request tại một thời điểm.

## 14. Đánh giá rủi ro trước khi refactoring

Đừng chỉ nhìn nơi khai báo global. Hãy lập bản đồ **người đọc – người ghi – vòng đời**.

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Ai tạo và khởi tạo giá trị? | Xác định nguồn sự thật và thời điểm có dữ liệu |
| Có bao nhiêu điểm ghi? | Điểm ghi rải rác làm thay đổi khó đoán |
| Người đọc có biết state có thể đổi không? | Giúp thấy dependency bị ẩn |
| State sống trong phạm vi nào? | Phân biệt per-call, request, process, cluster |
| Có request/tenant/worker chạy song song không? | Xác định nguy cơ rò ngữ cảnh và race |
| Có snapshot/version không? | Giữ nhất quán cho các quyết định nghiệp vụ |
| State cần dùng chung có thật không? | Tránh thay cache hợp lệ bằng dữ liệu cục bộ sai chức năng |
| Có hợp đồng API/monitoring nào dựa vào nó? | Không phá hành vi hoặc quan sát khi di chuyển |
| Những test nào phụ thuộc setup/reset? | Đánh giá test isolation và ảnh hưởng refactoring |

### Mẫu bản ghi chẩn đoán

```text
Ứng viên: currentReceiptLocale (module scope)
Kiểu: let, string union, có thể gán lại
Phạm vi: một instance module trong process Node.js hiện tại
Nơi ghi: renderReceipt(request)
Nơi đọc: format receipt sau await
Nhu cầu chia sẻ: không có; locale thuộc từng request
Bằng chứng: hai request xen kẽ gây kết quả sai
Hậu quả: biên nhận dùng locale của request khác
Phương án: truyền locale theo lời gọi, bỏ state module
Test: hai request có defer, đảo thứ tự hoàn tất, lỗi repository
Điều chưa biết: các caller/formatter khác; contract API của receipt
```

Ở một dự án thật, cần điền các trường bằng bằng chứng từ code, cấu hình và những hệ thống liên quan; ví dụ trên chỉ minh họa phương pháp.

## 15. Chỉ số hỗ trợ phát hiện, nhưng không kết luận thay cho ngữ cảnh

| Chỉ số/tín hiệu | Có ích khi | Giới hạn |
| --- | --- | --- |
| Số biến mutable ở module/global scope | Tìm nơi cần điều tra | Một cache được quản lý tốt vẫn cần mutable |
| Số điểm ghi cùng state | Tìm quyền sở hữu phân tán | Các điểm ghi có thể được đồng bộ đúng |
| Số thành phần đọc biến global | Ước lượng vùng ảnh hưởng khi thay đổi | Một hằng số ổn định được dùng rộng không nhất thiết xấu |
| Số test cần reset module/global | Tìm phụ thuộc thứ tự | Reset có thể hợp lệ cho cache có lifecycle rõ |
| Lỗi chỉ xuất hiện khi chạy song song | Gợi ý shared-state interference | Có thể còn nguyên nhân I/O, timing ngoài global |
| Số instance với cấu hình khác nhau | Tìm rủi ro thiếu nhất quán | Khác biệt có thể là chủ đích theo region/tenant |
| Change coupling của các module | Xem thay đổi state gây sửa nhiều chỗ không | Commit lớn và đổi tên hàng loạt có thể gây nhiễu |
| Memory/TTL/cache hit rate | Đánh giá cache chung | Hit rate cao không chứng minh quyền truy cập và tính nhất quán đúng |

Một hàm đọc năm hằng số bất biến không nhất thiết nguy hiểm hơn hàm đọc **một biến `currentUser` mutable**. Chỉ số cần được đọc cùng ý nghĩa và hậu quả của từng trạng thái.

## 16. Rủi ro khi loại bỏ trạng thái toàn cục

Việc chuyển state từ global sang local không luôn bảo toàn hành vi. Một số hệ thống cần một **nguồn chia sẻ duy nhất**:

- Nếu bộ đếm toàn cục đang được dùng để cấp ID, chuyển nó sang từng request có thể tạo **ID trùng**. Thực tế còn cần cơ chế sinh ID phù hợp với nhiều process, không chỉ một biến global.
- Nếu cache đang giúp giảm số lần đọc DB, xóa cache có thể thay đổi **hiệu năng và tải**; giữ hoặc thay bằng cache có ownership, TTL và invalidation.
- Nếu feature flag phải áp dụng đồng nhất cho một cohort, chuyển nó thành giá trị local tự sinh có thể làm **sai rollout**.
- Nếu policy đang được chọn theo phiên bản, hardcode một rate “bất biến” có thể làm **sai giao dịch cũ**.
- Nếu module export là **public API**, thay tên hoặc xóa binding có thể phá client ngoài repository.

Refactoring an toàn nên phân biệt:

1. **State cần loại bỏ vì sai scope** — ví dụ locale hoặc tenant của request.
2. **State cần giữ nhưng thay cách quản lý** — cache, cấu hình runtime, registry có owner.
3. **Hằng số nên giữ đơn giản** — không cần tạo provider và DI vì một số bất biến.
4. **Hợp đồng cần version/snapshot** — trạng thái đúng tại một thời điểm không thể thay bằng “giá trị hiện tại”.

### Test tương ứng

- **Unit/characterization:** cùng input và cùng policy cho kết quả như trước.
- **Async concurrency:** request không ảnh hưởng ngữ cảnh lẫn nhau.
- **Integration:** repository, config provider và API vẫn đúng.
- **Contract:** không đổi schema, code lỗi, public export ngoài ý định.
- **State lifecycle:** reset, cache invalidation, cleanup, restart và nhiều instance.
- **Security isolation:** tenant/user không đọc nhầm dữ liệu của nhau.
- **Historical regression:** hóa đơn/giá đã chốt không đổi theo policy hiện tại.

Nếu phát hiện bug thật cần sửa (ví dụ rò locale), phép test có thể **cố ý thất bại trên phiên bản cũ và đạt trên phiên bản mới**. Hãy mô tả đây là thay đổi hành vi sửa bug, không gọi toàn bộ là refactoring thuần túy.

## 17. Quy trình review Global Data theo bằng chứng

```mermaid
flowchart TD
    A["Phát hiện giá trị scope rộng"] --> B["Phân loại: primitive, object, Map, service, config"]
    B --> C["Xác minh mutability ở runtime và nơi ghi"]
    C --> D["Xác định owner, lifetime, tenant/request/process scope"]
    D --> E{"Có yêu cầu chia sẻ và thay đổi thực sự?"}
    E -- "Không" --> F["Hằng số bất biến hoặc truyền input theo lời gọi"]
    E -- "Có" --> G["Service có contract, state scope, version và kiểm soát"]
    E -- "Chưa rõ" --> H["Tìm caller, config, trace, owner; ghi điều chưa biết"]
    H --> D
    F --> I["Test behavior, concurrency, contract"]
    G --> I
    I --> J["Refactor nhỏ, đối chiếu và đánh giá lại"]
```

Một trình tự thực hành:

1. **Xác định giá trị đáng nghi.** Ghi nơi khai báo, type, quyền truy cập và phạm vi module/process.
2. **Tìm nơi ghi.** Có `let`, setter, `Map.set`, `Array.push`, mutation của object lồng nhau hay cập nhật qua tham chiếu khác không?
3. **Tìm nơi đọc.** Những hàm nào phụ thuộc vào dữ liệu chung, kể cả qua helper và registry?
4. **Phân loại vòng đời.** Hằng số, startup config, request context, session, cache, policy runtime hay trạng thái domain?
5. **Đối chiếu yêu cầu chia sẻ.** Người dùng nào thực sự phải thấy cùng giá trị? Ai có quyền cập nhật?
6. **Xem môi trường thực thi.** Async, concurrent request, worker, process, multi-tenant và nhiều instance.
7. **Chọn ranh giới nhỏ nhất.** Giữ const hợp lý; truyền tham số cho per-request; quản lý qua service đối với state chung cần thiết.
8. **Tạo test phân biệt.** Không chỉ test tuần tự; thêm test xen kẽ, reset, context isolation hoặc snapshot/version khi liên quan.
9. **Thực hiện thay đổi có phạm vi.** Tránh cùng lúc thay contract API, policy và cache nếu chưa cần.
10. **Đánh giá hậu quả và ghi điều chưa biết.** Nếu cấu hình ngoài repo, consumer hoặc cơ chế vận hành chưa xác minh, không khẳng định đã an toàn.

## 18. Bài tập thực hành: phân loại và đề xuất xử lý

Giả sử có module TypeScript:

```ts
export const MAX_RETRY_ATTEMPTS = 3;

export const DISPLAY_SETTINGS = {
  defaultLocale: "vi-VN",
  decimalPlaces: 0
};

export let activeTenantId = "default";

export const courseCache = new Map<string, {
  title: string;
  visibility: "PUBLIC" | "PRIVATE";
}>();

export const TIME_SOURCE = {
  now: () => Date.now()
};

export const SUPPORTED_STATUSES = [
  "PENDING",
  "CONFIRMED",
  "CANCELLED"
] as const;
```

Các nơi sử dụng:

```ts
async function loadCourseForRequest(
  courseId: string,
  tenantId: string
) {
  activeTenantId = tenantId;
  const course = courseCache.get(courseId);
  return {
    tenantId: activeTenantId,
    course
  };
}

function formatNumber(value: number) {
  return value.toFixed(DISPLAY_SETTINGS.decimalPlaces);
}
```

### Câu hỏi

1. **Phân loại sáu khai báo**: binding bất biến, đối tượng mutable, state toàn cục có thể gán lại, cache được chia sẻ, hàm phụ thuộc thời gian.
2. `MAX_RETRY_ATTEMPTS` và `SUPPORTED_STATUSES` có phải code smell chỉ vì được export không? Hãy nêu điều kiện.
3. Vì sao `DISPLAY_SETTINGS` không bất biến chỉ vì khai báo bằng `const`? Nêu hai cách bảo vệ khi quy tắc yêu cầu nó ổn định.
4. Vì sao `activeTenantId` nguy hiểm khi có hai request? Hãy lập một lịch xen kẽ tương tự ví dụ locale.
5. `courseCache` dùng key `courseId` có thể gây lỗi gì trong ứng dụng đa tenant? Đề xuất giải pháp nếu cache thật sự cần tồn tại.
6. `TIME_SOURCE` không bị gán lại thì vì sao `TIME_SOURCE.now()` vẫn cho kết quả khác nhau?
7. Hãy đề xuất phiên bản `loadCourseForRequest` **không phụ thuộc vào activeTenantId** và sử dụng cách truy cập cache phù hợp hợp đồng phân quyền.
8. Thiết kế ba test: xen kẽ request, phân tách cache theo tenant, và không phụ thuộc thứ tự test.
9. Khi nào nên giữ một service cache dùng chung thay vì chuyển mỗi request thành một cache riêng?
10. Có nên tạo interface và factory riêng cho `MAX_RETRY_ATTEMPTS` không? Hãy giải thích theo nhu cầu thực tế.

### Gợi ý đối chiếu

- `MAX_RETRY_ATTEMPTS` là giá trị primitive cố định qua binding; có thể là hằng số hợp lý nếu giới hạn đó thực sự chung.
- `DISPLAY_SETTINGS` là object có **binding `const` nhưng thuộc tính mutable**. Có thể tạo snapshot bất biến/`Object.freeze` cho cấu trúc phẳng, và kiểm tra các consumer có cần cấu hình runtime hay không.
- `activeTenantId` là **mutable shared state** không nên dùng làm ngữ cảnh của request. Truyền `tenantId` theo lời gọi.
- `courseCache` chứa một `Map` mutable; `const` không chặn `set`. Nếu cùng course ID có thể tồn tại ở nhiều tenant hoặc quyền đọc khác nhau, key và logic phân quyền phải xem xét theo **tenant, principal, visibility và hợp đồng cache**. Không chỉ đổi thành key ghép chuỗi rồi bỏ qua quyền.
- `TIME_SOURCE` giữ một hàm, nhưng hàm đọc **đồng hồ hệ thống đang thay đổi**. Khi cần test deterministic, có thể inject một clock phù hợp; không phải mọi chỗ gọi thời gian đều là smell.
- `SUPPORTED_STATUSES as const` giúp TypeScript giữ literal type và readonly tuple ở compile time, **không tự đóng băng array runtime**. Nếu cần runtime immutability, xác minh và đóng băng đúng phạm vi.
- Một `loadCourseForRequest` đúng hơn có thể nhận `tenantId` và một repository/cache API kiểm tra ownership trước khi trả dữ liệu; không lấy tenant từ biến global.
- Cache dùng chung có thể hợp lý để tiết kiệm I/O, nhưng phải có owner, invalidation, giới hạn bộ nhớ và cách phân tách dữ liệu.
- Không cần tạo `RetryLimitProviderFactory` cho một hằng số ổn định, trừ khi nhu cầu vận hành/test/hợp đồng thật sự yêu cầu biến thể đó.

## 19. Ghi nhớ

**Hằng số bất biến và trạng thái toàn cục mutable không phải cùng một vấn đề**, dù đều có thể được khai báo ngoài hàm:

- `const` ngăn gán lại biến, **không** tự làm object bất biến.
- `readonly` và `as const` giúp kiểm kiểu, **không** thay thế kiểm soát mutation ở runtime.
- Một hằng số dùng chung có thể phù hợp; một giá trị toàn cục chứa ngữ cảnh request thường dễ gây phụ thuộc ẩn.
- Một cache hoặc cấu hình runtime mutable có thể cần thiết nếu có **chủ sở hữu, phạm vi, quyền cập nhật và consistency contract**.
- Muốn xử lý an toàn phải xét **người đọc, người ghi, vòng đời, concurrency, dữ liệu lịch sử và các bên tiêu thụ**, không chỉ sửa từ khóa khai báo.

Khi nhìn thấy một biến toàn cục, hãy hỏi: **“Giá trị này có nên giống nhau cho mọi lời gọi không, ai được phép thay đổi nó, và điều gì xảy ra nếu một lời gọi đọc sau khi lời gọi khác đã ghi?”**

Đích đến không phải “không còn biến global”, mà là **các hằng số thực sự ổn định được dùng rõ ràng, còn trạng thái có thể thay đổi được đặt ở đúng phạm vi và dưới đúng quyền sở hữu**. Chỉ refactor khi có bằng chứng cho thấy nó giúp tính đúng đắn, sự cô lập và khả năng bảo trì tốt hơn.
