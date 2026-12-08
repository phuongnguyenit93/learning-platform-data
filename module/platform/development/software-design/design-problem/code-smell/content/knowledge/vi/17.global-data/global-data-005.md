# Đóng gói quyền truy cập trước khi thu hẹp phạm vi trạng thái

> **Chương:** Dữ liệu toàn cục (Global Data)  
> **Trọng tâm:** Một trạng thái dùng chung có thể bị đọc hoặc sửa từ rất nhiều vị trí, khiến hành vi phụ thuộc vào thứ tự lời gọi và khó kiểm thử. Khi chưa thể loại bỏ ngay, hãy **đóng gói mọi đường truy cập để tạo ranh giới kiểm soát**, rồi **thu hẹp vòng đời và phạm vi sở hữu** theo nhu cầu thực tế. Đừng xem việc chuyển biến toàn cục vào một singleton là đã giải quyết code smell.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **Global Data** dưới nhiều hình thức: biến module, singleton mutable, static field, cache dùng chung, context của framework và dữ liệu lưu trữ được nhiều thành phần cập nhật.
2. Phân biệt dữ liệu toàn cục **bất biến có chủ đích** với **trạng thái mutable dùng chung**, và phân biệt việc đóng gói quyền truy cập với việc thực sự giảm phạm vi trạng thái.
3. Lập bản đồ **người đọc, người ghi, điểm khởi tạo, vòng đời và đường truy cập gián tiếp** trước khi thay đổi thiết kế.
4. Thực hiện một chuỗi refactoring an toàn: **Encapsulate Variable → tập trung đường đọc/ghi → làm rõ phụ thuộc → đưa trạng thái về scope thích hợp → loại bỏ cầu nối cũ**.
5. Dùng test, điều kiện biên, kịch bản request xen kẽ và kiểm tra hợp đồng để đánh giá có thực sự giảm phụ thuộc ngầm, rò rỉ dữ liệu và lỗi cập nhật đồng thời không.

## 1. Khi nào Global Data là code smell?

**Global Data** là dữ liệu có thể được nhiều phần của chương trình truy cập mà không cần khai báo rõ phụ thuộc tại giao diện của phần đó. Trong thực tế, “toàn cục” có thể có nghĩa là cả tiến trình, một module được import ở nhiều nơi, một dependency-injection container, hoặc một tài nguyên lưu trữ dùng chung.

Ví dụ TypeScript:

~~~typescript
// appState.ts
export let currentMarket = "VN";

export function setCurrentMarket(market: string): void {
  currentMarket = market;
}

// pricing.ts
import { currentMarket } from "./appState";

export function shippingFeeVnd(): number {
  return currentMarket === "VN" ? 25_000 : 150_000;
}
~~~

Hàm **shippingFeeVnd()** trông như không có input, nhưng kết quả phụ thuộc vào **currentMarket** đã được thay đổi trước đó. Muốn hiểu kết quả, người bảo trì phải lần theo **mọi nơi gọi setCurrentMarket**, thời điểm các lời gọi xảy ra và thời gian sống của trạng thái.

Điều đáng lo không chỉ là cú pháp **global**. Nó là **phụ thuộc ngầm vào trạng thái có thể thay đổi từ ngoài ranh giới trách nhiệm của hàm**.

### 1.1. Không phải mọi dữ liệu có phạm vi rộng đều xấu

~~~typescript
const MILLISECONDS_PER_SECOND = 1_000;
const PUBLIC_API_VERSION = "v2";
~~~

Hai hằng số trên có thể được nhiều module dùng mà không có vấn đề về mutation. Nếu chúng là **giá trị cố định, rõ nghĩa**, việc chia sẻ chúng thường đơn giản và hợp lý.

Ngược lại:

~~~typescript
let currentLearnerId = "";
let requestRole = "LEARNER";
let lastPriceQuoteVnd = 0;
~~~

Những biến này có vẻ thuộc về **một người dùng, một request hoặc một lần tính toán**, không phải cả tiến trình. Đặt chúng ở module scope có thể tạo phụ thuộc vào thứ tự gọi và làm lẫn thông tin giữa những luồng công việc.

**Không có quy tắc “cứ global là sai”**. Cần hỏi **ai sở hữu dữ liệu, có thể sửa ở đâu, giá trị có cần khác giữa các request không và có những bất biến nào phải được bảo vệ**.

### 1.2. Dấu hiệu đáng điều tra

| Dấu hiệu | Nguy cơ | Cần xác minh |
| --- | --- | --- |
| Hàm không nhận tham số nhưng kết quả đổi theo request trước. | Phụ thuộc ngầm; test lệ thuộc thứ tự. | Hàm đọc module variable, singleton hay storage nào? |
| Một biến được set ở controller và đọc ở service khác. | Rò rỉ thông tin hoặc sai chính sách giữa các request. | Biến có thật sự thuộc scope request không? |
| Test chạy riêng đạt nhưng chạy cả suite lại thất bại. | Global state còn sót giữa các test. | Có setup/teardown và trạng thái ban đầu rõ không? |
| Có nhiều setter hoặc đường sửa trực tiếp vào static field. | Bất biến bị phân tán; khó biết writer cuối. | Ai có quyền ghi và có validation giống nhau không? |
| Tăng số lượng singleton để “tránh global”. | Đổi hình thức mà chưa giảm phụ thuộc ngầm. | Constructor/method có khai báo dependency không? |
| Có cache mutable được mọi nơi lấy object và sửa. | Giá trị cache đổi ngoài kiểm soát; alias khó truy. | Getter trả bản sao, readonly view hay tham chiếu sống? |
| Sau refactor phải truyền hàng chục tham số xuyên mọi hàm. | Có thể chọn scope/contract chưa hợp lý. | Dữ liệu thuộc use case, request, component hay domain entity nào? |

## 2. Phân biệt các hình thức trạng thái dùng chung

“Global” không chỉ có một cơ chế triển khai. Hình thức khác nhau tạo **phạm vi chia sẻ và cách xử lý** khác nhau.

| Hình thức | Ví dụ | Những người dùng chung | Hướng đánh giá |
| --- | --- | --- | --- |
| **Module-level mutable variable** | **let activeMarket = "VN"**. | Các import cùng một module instance. | Giảm đường ghi và chuyển về input/context nếu thuộc request. |
| **Static mutable field** | **AppContext.currentTenant**. | Mọi nơi có quyền gọi type/class đó trong cùng runtime. | Có thể che giấu dependency và làm test can thiệp nhau. |
| **Singleton service có mutable field** | **CurrentUserService.currentUser**. | Những caller nhận cùng một instance. | Tên **Service** không tự tạo request isolation; kiểm tra lifecycle DI. |
| **Global mutable collection/cache** | **Map<id, CartState>**. | Nhiều caller hoặc request trong tiến trình. | Kiểm soát quyền sửa, copy, TTL, version và invalidation. |
| **Request-local context** | Auth/user/locale gắn đúng request. | Chỉ những bước thuộc request được định nghĩa. | Phù hợp khi lifecycle được quản lý, nhưng không phải biến global của process. |
| **Database/shared store** | Một hàng tồn kho được nhiều worker cập nhật. | Nhiều tiến trình hoặc service. | Transaction, quyền ghi, version và idempotency quan trọng hơn biến module. |
| **Bất biến chung** | Unit conversion constant, schema version. | Nhiều module đọc. | Thường chấp nhận nếu giá trị đúng scope và nguồn quyết định rõ. |
| **Cấu hình process bất biến sau khởi động** | Connection endpoint, timeout mặc định. | Các thành phần của một instance. | Có thể inject cấu hình bất biến; không nhầm với config theo tenant. |

**Lưu ý về JavaScript/Node.js:** Một biến ở module scope thường được chia sẻ giữa các import của **cùng module instance trong một runtime**. Nó **không tự động** chia sẻ giữa các tiến trình, worker thread, server instance hoặc máy chủ khác nhau. Điều đó không làm nó an toàn: nhiều request bất đồng bộ trong một instance vẫn có thể quan sát trạng thái lẫn nhau.

### 2.1. Scope mong muốn và scope thực tế có thể khác nhau

| Dữ liệu | Scope có thể hợp lý | Dấu hiệu scope đang quá rộng |
| --- | --- | --- |
| Định danh người dùng đang xác thực | Một request/session theo contract. | Đặt ở singleton process và ghi đè mỗi request. |
| Thị trường dùng để báo giá | Một quote hoặc request, tùy yêu cầu. | Mọi request phải gọi **setActiveMarket** trước khi tính. |
| Số lần retry của một job | Một lần chạy/job. | Dùng counter tĩnh chung cho tất cả job. |
| Cache dữ liệu tham chiếu công khai | Process hoặc shared cache có invalidation rõ. | Caller có thể sửa sâu object cache bất kỳ lúc nào. |
| Chính sách phí đã chốt | Một quote/giao dịch lịch sử. | Luôn đọc chính sách toàn cục hiện tại khi xuất lại báo giá cũ. |
| Cấu hình HTTP server | Process khi config không thay đổi theo request. | Request A sửa timeout để request B dùng nhầm. |

Khi một biến được gọi là **globalState** nhưng thực ra chỉ có ý nghĩa trong một lần tính, bài toán không phải đặt lại tên. Cần **chuyển quyền sở hữu về vòng đời đúng**.

## 3. Vì sao phải đóng gói trước khi thu hẹp?

Trong codebase hiện có, dữ liệu toàn cục thường đã bị đọc và sửa ở nhiều nơi. Nếu xóa hoặc đổi scope ngay, dễ bỏ sót một consumer và vô tình thay đổi hành vi.

Quy trình thực dụng là:

1. **Lập bản đồ** các đường đọc/ghi và ý nghĩa của dữ liệu.
2. **Đóng gói biến toàn cục** sau một API truy cập có tên rõ, ngăn phát sinh đường ghi mới ngoài kiểm soát.
3. **Di chuyển caller** sang API đó và kiểm chứng hành vi trong phạm vi hiện tại.
4. **Xác định scope đúng** (request, operation, entity, component, process config hoặc persistent store).
5. **Chuyển dependency thành tường minh**, bằng tham số, immutable context, constructor injection hoặc ranh giới phù hợp.
6. **Bỏ API truy cập global cũ** khi tất cả caller và runtime wiring đã được xử lý.

### 3.1. Hai bước cần tách bạch

| Bước | Điều thực sự thay đổi | Điều chưa tự được giải quyết |
| --- | --- | --- |
| **Encapsulate Variable** | Thay truy cập tự do bằng **get/set** hoặc hàm có quyền ghi tập trung. | Trạng thái **vẫn dùng chung** giữa các request, có thể còn race hoặc phụ thuộc thứ tự. |
| **Narrow Scope / Explicit Dependency** | Đưa giá trị về owner hoặc input của đúng use case/request; không đọc mutable global ở đường nghiệp vụ. | Nếu dữ liệu vẫn có writers đồng thời ở DB/cache, cần xử lý consistency tại đó. |

Khi chỉ hoàn thành bước 1, có thể nói **đã kiểm soát vị trí truy cập tốt hơn**, nhưng chưa được tuyên bố “đã loại bỏ Global Data smell”.

### 3.2. Không đồng nhất “global” với “singleton”

~~~typescript
class MarketContext {
  private currentMarket = "VN";

  setMarket(value: string): void {
    this.currentMarket = value;
  }

  getMarket(): string {
    return this.currentMarket;
  }
}

export const marketContext = new MarketContext();
~~~

Lớp mới có field private và method có tên, nhưng **marketContext** vẫn là một instance dùng chung. Nếu controller A và B đều set market của nó, khả năng rò rỉ giữa request vẫn còn.

Đây có thể là **bước chuyển tiếp** hợp lý để tập trung đường truy cập. Nó **không phải** kiến trúc cuối nếu market phải khác nhau theo request.

## 4. Ví dụ xuyên suốt: thị trường báo phí vận chuyển bị lưu ở biến toàn cục

Giả sử một nền tảng thương mại có hai thị trường minh họa:

- **VN**: giao tiêu chuẩn nội địa **25.000 VND**, miễn phí khi subtotal **từ 500.000 VND**, giao nhanh **50.000 VND**.
- **SG**: với ví dụ đơn giản, phí giao cố định quy đổi và báo bằng **150.000 VND**, không áp dụng ngưỡng miễn phí nội địa.
- Một request cần nhận phí theo **thị trường của chính request đó**.
- Dữ liệu đầu vào đã được xác thực; **subtotalVnd** là số nguyên VND không âm và **mode** thuộc **STANDARD/EXPRESS**.
- Hàm chỉ tính phí, chưa chốt giao dịch, ghi database hay phát thông báo.

Những con số này **chỉ là giả định bài học**, không đại diện cho chính sách vận chuyển thực tế. Việc toàn bộ phí dùng VND được giả định là đơn vị báo giá chung của ứng dụng, không đồng nghĩa thị trường SG sử dụng VND trong giao dịch thật.

### 4.1. Thiết kế ban đầu: setter toàn cục được gọi trước phép tính

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = Readonly<{
  subtotalVnd: number;
  mode: DeliveryMode;
}>;

let activeMarket: Market = "VN";

function selectMarket(nextMarket: Market): void {
  activeMarket = nextMarket;
}

function quoteShippingFeeVnd(input: ShippingInput): number {
  if (activeMarket === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  selectMarket(market);

  // Minh họa một bước async như đọc dữ liệu khác trước khi báo giá.
  await Promise.resolve();

  return quoteShippingFeeVnd(input);
}
~~~

Ở đây **quoteShippingFeeVnd** có input rõ ràng nhưng **thiếu market**. Kết quả không chỉ phụ thuộc vào **input**; nó phụ thuộc vào **request nào đã gọi selectMarket gần nhất**.

Với một luồng gọi tuần tự không xen kẽ, lỗi có thể không lộ. Khi có **hai lời gọi đang chờ Promise**, tình huống đổi khác.

### 4.2. Hai request xen kẽ cho thấy lỗi

~~~typescript
const input: ShippingInput = {
  subtotalVnd: 600_000,
  mode: "STANDARD"
};

const [vnFee, sgFee] = await Promise.all([
  handleQuote("VN", input),
  handleQuote("SG", input)
]);

// Kết quả theo code ban đầu:
// vnFee = 150_000; sgFee = 150_000.
// Trong khi kỳ vọng nghiệp vụ:
// VN = 0; SG = 150_000.
~~~

Vì hai lần gọi thực thi đồng bộ cho tới **await Promise.resolve()**, lần A ghi **VN**, lần B ghi **SG**, sau đó các continuation mới chạy. Cả hai hàm tính phí đều đọc giá trị toàn cục cuối cùng là **SG**.

Điều này xảy ra dù JavaScript trong ví dụ chỉ chạy trên một event loop: **async interleaving** giữa các đoạn thực thi đủ tạo phụ thuộc thời gian.

**Điểm cần ghi nhận:** Đây là lỗi hành vi theo hợp đồng “mỗi request dùng market của chính nó”. Việc sửa để trả **0** cho VN là **sửa lỗi đã xác nhận**, không phải một phép refactor bảo toàn *mọi* hành vi hiện tại. Cần tách rõ **hành vi hiện có** và **hành vi mong muốn** khi viết test.

### 4.3. Sơ đồ đường dữ liệu cũ

~~~mermaid
flowchart TD
    A["Request A: VN"] --> SA["selectMarket(VN)"]
    B["Request B: SG"] --> SB["selectMarket(SG)"]
    SA --> G["activeMarket: mutable global"]
    SB --> G
    G --> QA["quoteShippingFeeVnd của A"]
    G --> QB["quoteShippingFeeVnd của B"]
    QA --> R1["A có thể dùng SG"]
    QB --> R2["B dùng SG"]
~~~

**Vấn đề không phải chỉ có hai writer.** Trong hệ thống thật, có thể còn job, test setup, message handler hoặc callback thay market. Muốn hiểu tính đúng, phải kiểm kê **mọi đường viết và mọi đường đọc**.

## 5. Bước 0: kiểm kê quyền truy cập và xác định phạm vi dữ liệu

Trước khi viết code mới, hãy ghi thông tin về trạng thái đang bị nghi global.

### 5.1. Bản đồ đọc/ghi

| Thành phần | Hành vi | Đọc hay ghi? | Scope hợp lý | Rủi ro |
| --- | --- | --- | --- | --- |
| **HTTP controller** | Lấy market từ request đã xác thực. | Ghi vào activeMarket hiện tại. | Request. | Request khác ghi đè trước khi tính phí. |
| **Pricing module** | Chọn ngưỡng/phí theo market. | Đọc activeMarket. | Quote/request. | Phụ thuộc vào lịch sử lời gọi. |
| **Background job** | Tạo báo giá định kỳ cho nhiều thị trường. | Có thể ghi activeMarket. | Từng job/quote. | Kết quả phụ thuộc thứ tự xử lý job. |
| **Tests** | Set market để chạy case. | Ghi rồi đọc. | Từng test. | Test suite lỗi khi chạy song song hoặc đổi thứ tự. |
| **Monitoring/logging** | Ghi market được dùng để tính. | Đọc. | Cùng quote đã tính. | Log ghi market khác với kết quả nếu global đổi. |
| **Public API/adapter** | Nhận market hoặc giá trị mặc định. | Truyền hoặc chuẩn hóa. | Ranh giới input. | Giá trị không hợp lệ, fallback sai tenant. |

Đây là **bảng minh họa**, không phải bằng chứng những thành phần này chắc chắn tồn tại. Với codebase thực, phải ghi đường dẫn/caller cụ thể và trạng thái **đã kiểm**, **chưa kiểm** hoặc **không áp dụng**.

### 5.2. Tìm truy cập trực tiếp và gián tiếp

Một lần tìm **activeMarket =** chưa đủ:

- Có **setter** được gọi gián tiếp từ callback hoặc event handler không?
- Có object chứa state được truyền tới helper rồi helper sửa field không?
- Có **DI singleton** được tạo ở composition root và import mọi nơi không?
- Có test mock/module reset làm giá trị ban đầu khác nhau không?
- Có tên state hoặc constructor được framework nạp qua config, reflection hay plugin không?
- Có luồng lưu/khôi phục market vào cache hoặc database không?
- Có code đọc market sau **await** dù tưởng nó vẫn thuộc cùng request không?

**Phạm vi tìm kiếm quan trọng:** Không thấy caller trong một package chưa đủ chứng minh public API hoặc plugin khác không còn dùng setter.

### 5.3. Ghi rõ bất biến và quyền sở hữu

Với ví dụ này, bất biến có thể viết thành:

> Mỗi lần gọi báo giá phải dùng **market được truyền vào cùng lần gọi đó**, bất kể có những request khác đang tính hoặc vừa hoàn tất.

Từ đó, một trạng thái mutable ở process scope **không phù hợp** với dữ liệu market của request. Một **PricingContext** riêng theo quote đáp ứng yêu cầu rõ hơn.

Nếu yêu cầu thật là **một market cố định cho cả deployment**, kết luận có thể khác: market là **startup configuration** bất biến, không phải trạng thái cần set ở từng request. Vì vậy **xác định use case trước khi thu hẹp scope**.

## 6. Bước 1: đóng gói quyền truy cập, vẫn giữ scope cũ tạm thời

Thay vì cho các module đọc/ghi một biến export, ta đưa state vào một module có API rõ. Đây là **giai đoạn trung gian**, không phải kết quả cuối.

~~~typescript
// marketAccess.ts — phiên bản chuyển tiếp.
type Market = "VN" | "SG";

const marketAccess = (() => {
  let currentMarket: Market = "VN";

  return {
    getMarket(): Market {
      return currentMarket;
    },
    setMarket(nextMarket: Market): void {
      currentMarket = nextMarket;
    }
  };
})();
~~~

Các caller cũ thay **activeMarket** bằng:

~~~typescript
// pricing.ts — còn dùng scope global ở giai đoạn chuyển tiếp.
function quoteShippingFeeVnd(input: ShippingInput): number {
  const market = marketAccess.getMarket();
  if (market === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

// controller.ts — giai đoạn chuyển tiếp.
async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  marketAccess.setMarket(market);
  await Promise.resolve();
  return quoteShippingFeeVnd(input);
}
~~~

Trong thực tế, các snippet ở mục 4 và 6 biểu diễn **những phiên bản thay thế nhau**; không đặt hai định nghĩa hàm cùng tên vào cùng module. Sau khi đổi tất cả import/caller trong phạm vi được phép, **không export biến mutable trực tiếp** nữa.

### 6.1. Bước này cải thiện gì?

1. Mọi đường ghi theo hợp đồng đi qua **setMarket**; từ đó có thể ghi nhận nguồn gọi hoặc tạm thêm validation nếu được xác nhận.
2. Người review có một điểm để tìm **getMarket/setMarket** và kiểm kê consumers.
3. Có thể thay implementation bên dưới API trong quá trình migration mà không sửa tất cả cùng một lúc.
4. Có thể tạm đánh dấu API ghi là **legacy/transitional**, ngăn các tính năng mới tiếp tục phụ thuộc vào scope process.

### 6.2. Bước này **chưa** cải thiện gì?

- **currentMarket** vẫn là một biến dùng chung cho cả module instance.
- Hai request vẫn có thể xen kẽ **setMarket → await → getMarket**.
- Getter không khai báo rõ market trong chữ ký hàm quote.
- Singleton vẫn có thể rò rỉ trạng thái giữa test hoặc giữa tenant.
- Trường **private** hoặc closure chỉ giới hạn quyền truy cập, không cấp tính nguyên tử hoặc request isolation.

**Không báo “đã sửa Global Data” sau bước này.** Đây là cách tạo một **điểm kiểm soát để chuyển đổi an toàn**, còn mục tiêu là bớt phụ thuộc vào trạng thái dùng chung.

### 6.3. Có nên thêm validation ngay khi đóng gói?

Nếu code cũ nhận mọi string và API mới **setMarket** từ chối mã không hỗ trợ, tập dữ liệu được chấp nhận đã thay đổi. Điều đó có thể là điều đúng theo yêu cầu, nhưng **không còn là refactoring thuần túy bảo toàn hành vi**.

Nên xác định hợp đồng nhập từ HTTP/JSON: parser/runtime validator phải quyết định nhận những market nào; TypeScript **Market** không tự xác thực một chuỗi mạng. Tách thay đổi hợp đồng này thành bước có test riêng nếu nó ảnh hưởng consumer.

### 6.4. Tránh dùng tạm logging làm giải pháp lâu dài

Có thể thêm log/trace tạm thời cho các lần **setMarket** trong thời gian điều tra, nhưng không được ghi thông tin nhạy cảm, token hoặc dữ liệu người dùng vượt nhu cầu giám sát. Và logging không làm việc nhiều request dùng cùng biến trở nên an toàn.

## 7. Bước 2: chuyển market thành phụ thuộc tường minh của phép tính

Sau khi xác định market thuộc **một lần báo giá**, hãy truyền nó bằng input/context của lần đó thay vì tra biến toàn cục.

### 7.1. Kiểu context nhỏ và phép tính thuần

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = Readonly<{
  subtotalVnd: number;
  mode: DeliveryMode;
}>;

type PricingContext = Readonly<{
  market: Market;
}>;

function quoteShippingFeeVnd(
  input: ShippingInput,
  context: PricingContext
): number {
  if (context.market === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  const context: PricingContext = Object.freeze({ market });

  // Thử có một điểm nhường quyền thực thi như code cũ.
  await Promise.resolve();

  return quoteShippingFeeVnd(input, context);
}
~~~

Trong ví dụ cuối, **market** là giá trị nguyên thủy được gắn vào một context cho từng lời gọi; **Object.freeze** bảo vệ object này khỏi sửa property ở runtime trong phạm vi cấu trúc đơn giản này. Kiểu **Readonly** hỗ trợ thêm ở compile time, nhưng không tự là validation runtime cho dữ liệu ngoài hệ thống.

Điều quan trọng hơn cả việc đóng băng object là **không có đường nào gọi marketAccess.getMarket()** trong hàm tính phí mới. Với cùng input và context, kết quả không phụ thuộc request khác.

### 7.2. Kiểm tra lại hai request xen kẽ

~~~typescript
const input: ShippingInput = {
  subtotalVnd: 600_000,
  mode: "STANDARD"
};

const [vnFee, sgFee] = await Promise.all([
  handleQuote("VN", input),
  handleQuote("SG", input)
]);

// vnFee = 0.
// sgFee = 150_000.
~~~

Mỗi lời gọi giữ **PricingContext** của chính mình qua **await**. Việc request B tới sau không thể đổi **context.market** của request A.

### 7.3. Sơ đồ sau khi thu hẹp scope

~~~mermaid
flowchart LR
    A["Request A: VN"] --> CA["PricingContext A"]
    B["Request B: SG"] --> CB["PricingContext B"]
    CA --> QA["quoteShippingFeeVnd(input, context A)"]
    CB --> QB["quoteShippingFeeVnd(input, context B)"]
    QA --> RA["Phí A: 0 VND"]
    QB --> RB["Phí B: 150.000 VND"]
~~~

Không có mũi tên từ request B đến context của A. Sự độc lập này là **ranh giới mới đã được chứng minh bằng cấu trúc API**, không chỉ là lời hứa caller sẽ gọi setter đúng thứ tự.

### 7.4. Khi nào chỉ cần một tham số, không cần context object?

Nếu hàm chỉ cần một **market** và không có nhóm dữ liệu chung khác, chữ ký:

~~~typescript
function quoteShippingFeeVnd(
  input: ShippingInput,
  market: Market
): number {
  // Phép tính như ví dụ trên.
  return market === "SG" ? 150_000
    : input.mode === "EXPRESS" ? 50_000
    : input.subtotalVnd >= 500_000 ? 0
    : 25_000;
}
~~~

cũng là một lựa chọn hợp lý. **PricingContext** có ích nếu nó thể hiện một hợp đồng của quote, được truyền cùng nhiều bước, hoặc chứa thêm những giá trị thực sự thuộc **cùng một lần đánh giá** (ví dụ policyVersion đã xác nhận).

Không tạo **RequestContextEverything** với hàng chục field không liên quan chỉ để thay một global. Một context quá lớn có thể tạo **Data Clumps** giả, che phụ thuộc và làm test khó hơn.

## 8. Di chuyển các caller mà không tạo hai nguồn quyết định

Sau khi có API mới, việc khó là **chuyển đúng toàn bộ đường gọi**.

### 8.1. Chiến lược chuyển đổi theo nhóm

1. Giữ code cũ qua **marketAccess** chỉ cho những caller **chưa di chuyển**.
2. Chuyển caller của request tính phí sang **quoteShippingFeeVnd(input, context)**.
3. Chuyển job nền theo một context cho mỗi job hoặc quote, thay vì chọn market trên singleton trước khi chạy.
4. Chuyển tests sang tạo context riêng và bỏ giả định rằng test khác đã set market.
5. Kiểm tra logging/tracing đọc market từ **chính context đang dùng để tính phí**, không đọc global lần thứ hai.
6. Kiểm tra runtime config, DI wiring và những consumer ngoài repo nếu API cũ đã public.
7. Khi không còn caller cũ trong phạm vi hỗ trợ, gỡ **marketAccess** theo kế hoạch migration và compatibility.

Trong thời gian chuyển đổi, phải tránh viết **hai phiên bản logic tính phí độc lập** (một trong facade cũ, một trong hàm mới). Nếu chúng cần cùng tồn tại, hãy **đưa quyết định về một nguồn** và để đường cũ ủy quyền sang nguồn mới trong phạm vi có thể giữ hợp đồng. Tuy nhiên, bridge dùng market global vẫn có rủi ro xen kẽ cho caller cũ cho tới khi họ được chuyển hoàn toàn.

### 8.2. Không dùng fallback global trong API mới

~~~typescript
function quoteShippingFeeVnd(
  input: ShippingInput,
  context?: PricingContext
): number {
  const market = context?.market ?? marketAccess.getMarket();
  // ...
  return market === "SG" ? 150_000 : 25_000;
}
~~~

**Đoạn trên minh họa một lựa chọn dễ gây rủi ro, không phải code khuyến nghị.** Context tùy chọn khiến caller mới quên truyền market vẫn chạy, và kết quả lại phụ thuộc trạng thái global. Phần code tính phí ở đây còn bỏ qua quy tắc EXPRESS/miễn phí, nên không được dùng làm replacement cho hàm đầy đủ.

Nếu cần tương thích, thường rõ hơn khi tách **legacyQuoteShippingFeeVnd(input)** ở ranh giới cũ và **quoteShippingFeeVnd(input, context)** mới với context **bắt buộc**. Cách này giúp phát hiện caller chưa di chuyển thay vì âm thầm dùng fallback.

### 8.3. Một bridge tạm phải có tiêu chí gỡ

| Nội dung | Cần ghi |
| --- | --- |
| **Caller còn dùng legacy** | Liệt kê cụ thể module, job, public consumer còn được hỗ trợ. |
| **Rủi ro đang tồn tại** | Có thể đọc market của request khác nếu vẫn dùng scope process. |
| **Test hoặc biện pháp bảo vệ** | Test regression, giới hạn đường sử dụng cũ và quan sát việc gọi nếu phù hợp. |
| **Điều kiện xóa** | Mọi caller được hỗ trợ đã chuyển hoặc API được deprecate đúng phiên bản. |
| **Người chịu trách nhiệm** | Nhóm sở hữu endpoint/package và lịch migration thực tế. |

Không nên giữ một singleton legacy vô thời hạn chỉ vì “mới dùng ở vài chỗ”; đó có thể là nơi lỗi trở lại khi thêm tính năng.

## 9. Dependency injection: đúng scope quan trọng hơn tên interface

Nhiều dự án chọn chuyển biến toàn cục thành **Service** và inject vào constructor:

~~~typescript
class PricingService {
  constructor(private readonly marketProvider: MarketProvider) {}

  quote(input: ShippingInput): number {
    return quoteShippingFeeVnd(input, {
      market: this.marketProvider.market
    });
  }
}
~~~

Đoạn code giả định **MarketProvider** đã có contract. Nếu **MarketProvider** là **singleton mutable** chứa market bị set theo từng request, việc inject chỉ làm dependency hiển thị hơn; vẫn có thể rò rỉ giữa request.

Ngược lại, nếu DI container tạo **MarketProvider theo scope request** và lifecycle được thiết lập đúng, nó có thể phù hợp. Phải xác minh:

- Binding **singleton**, **transient** hay **request-scoped**?
- Provider được khởi tạo từ thông tin request đã xác thực ở đâu?
- Có chỗ nào giữ provider request-scoped trong singleton lâu hơn request không?
- Background job, websocket, message handler không có HTTP request xử lý context như thế nào?
- Test integration có chạy nhiều request với hai market xen kẽ không?

**Đổi constructor không đồng nghĩa đổi vòng đời.** Một đối tượng tên **RequestContext** nhưng được khởi tạo một lần tại startup vẫn là shared mutable state nếu bên trong được sửa.

### 9.1. Cấu hình process khác dữ liệu request

~~~typescript
type AppConfig = Readonly<{
  defaultTimeoutMs: number;
  baseCurrency: "VND";
}>;

function createPricingService(config: AppConfig): PricingService {
  // Khởi tạo dependency ổn định ở startup theo thiết kế ứng dụng.
  // ...
  throw new Error("Implementation omitted");
}
~~~

Đây là **hình dạng minh họa**, không phải một hàm factory hoàn chỉnh. **defaultTimeoutMs** hoặc **baseCurrency** có thể thuộc scope của deployment nếu không thay theo request. Không cần ép mọi giá trị process-scope vào context riêng từng request.

**Vấn đề là xác định scope đúng cho từng giá trị**, không “tất cả phải qua constructor” hoặc “tất cả phải qua tham số”.

### 9.2. Context lan quá xa cũng là dấu hiệu xem lại thiết kế

Nếu mọi utility, serializer và hàm toán học đều nhận **RequestContext** chứa user, token, market, locale, tenant, DB connection và feature flags, phụ thuộc bị lan rộng.

Hãy truyền **giá trị tối thiểu** mà hàm thật sự cần:

- Hàm tính phí cần **market** và dữ liệu đơn hàng.
- Hàm định dạng số cần **locale**.
- Hàm truy cập tài nguyên cần **authorization context** ở ranh giới thích hợp.
- Hàm cộng tiền không cần biết user/session.

Đây là cân bằng giữa **dependency rõ ràng** và **API không bị phình to**.

## 10. Kiểm thử hai giai đoạn: bảo toàn cái cũ và sửa điều sai có chủ đích

Khi đơn giản hóa Global Data, cần tách hai loại test:

1. **Characterization/regression tests**: cố định hành vi hiện có tại những đường được xác nhận đúng, như công thức phí theo từng market khi gọi tuần tự.
2. **Acceptance tests cho lỗi đã xác nhận**: diễn đạt hợp đồng mới/cần có, như hai request xen kẽ không được lấy market của nhau.

Không nên coi test hai request trả cùng phí theo global là **hợp đồng phải giữ**. Đó là cách tái hiện lỗi, hữu ích để chứng minh nguyên nhân trước khi sửa.

### 10.1. Test minh họa lỗi cũ một cách xác định

Đoạn sau dùng các định nghĩa của **phiên bản ban đầu ở mục 4**:

~~~typescript
describe("legacy global market", () => {
  const input: ShippingInput = {
    subtotalVnd: 600_000,
    mode: "STANDARD"
  };

  it("works when each request finishes before the next starts", async () => {
    expect(await handleQuote("VN", input)).toBe(0);
    expect(await handleQuote("SG", input)).toBe(150_000);
  });

  it("reproduces leakage when requests overlap", async () => {
    const [vnFee, sgFee] = await Promise.all([
      handleQuote("VN", input),
      handleQuote("SG", input)
    ]);

    // Đặc trưng lỗi của implementation cũ,
    // không phải kết quả đúng mà production cần giữ.
    expect(vnFee).toBe(150_000);
    expect(sgFee).toBe(150_000);
  });
});
~~~

Với **await Promise.resolve()** nằm đúng vị trí đã minh họa, hai hàm sẽ ghi global trước khi continuation chạy, nên test này tái hiện lỗi một cách xác định trong mô hình code đó. Nếu code thật có I/O hoặc scheduler phức tạp hơn, cần công cụ điều khiển thời điểm để tránh test race ngẫu nhiên.

### 10.2. Test chính sách và request isolation sau khi thay đổi

Đoạn sau dùng phiên bản **quoteShippingFeeVnd(input, context)** và **handleQuote(market, input)** ở mục 7:

~~~typescript
describe("request-scoped pricing context", () => {
  const input: ShippingInput = {
    subtotalVnd: 600_000,
    mode: "STANDARD"
  };

  it("uses the market of each overlapping request", async () => {
    const [vnFee, sgFee] = await Promise.all([
      handleQuote("VN", input),
      handleQuote("SG", input)
    ]);

    expect(vnFee).toBe(0);
    expect(sgFee).toBe(150_000);
  });

  it.each([
    [499_999, 25_000],
    [500_000, 0],
    [500_001, 0]
  ])("keeps VN standard shipping threshold %i", (subtotal, fee) => {
    expect(quoteShippingFeeVnd(
      { subtotalVnd: subtotal, mode: "STANDARD" },
      { market: "VN" }
    )).toBe(fee);
  });

  it("does not waive VN express shipping", () => {
    expect(quoteShippingFeeVnd(
      { subtotalVnd: 700_000, mode: "EXPRESS" },
      { market: "VN" }
    )).toBe(50_000);
  });

  it("does not leak the previous request into a later request", async () => {
    await handleQuote("SG", input);
    expect(await handleQuote("VN", input)).toBe(0);
  });
});
~~~

Các test chứng minh phép tính và cô lập market trong **mô hình thuần ở ví dụ**. Chúng không chứng minh mọi nơi trong hệ thống đã bỏ global, không kiểm chứng DI wiring, tenant authorization, dữ liệu lịch sử hay hoạt động của nhiều server instance.

### 10.3. Test ở ranh giới nhập và tích hợp

Nếu market được lấy từ HTTP header, JWT, hostname hoặc thông tin tenant:

- **Không tin** một chuỗi **market** do client gửi nếu quyền truy cập phụ thuộc market/tenant; phải ánh xạ từ thông tin đã xác thực và kiểm tra phân quyền theo hợp đồng.
- Parse/validate các giá trị nhận ở runtime: TypeScript union **"VN" | "SG"** không tự kiểm tra JSON.
- Test hai request có credential/tenant khác nhau ở tầng API thật, không chỉ gọi hàm thuần.
- Test background job hoặc worker có context riêng, đặc biệt khi runtime tái sử dụng instance.
- Test setup/teardown không dựa vào biến global được set từ test trước.

**Không dùng context cô lập để thay thế authorization.** Context chỉ cung cấp dữ liệu cho logic; tính hợp lệ và quyền sở hữu dữ liệu phải được bảo vệ ở ranh giới phù hợp.

## 11. Đóng gói trạng thái không đồng nghĩa bảo vệ cập nhật đồng thời

Ví dụ trên là **request-context leakage**. Có dạng khác của Global Data: **nhiều request cập nhật cùng một trạng thái kinh doanh thực sự chung**, chẳng hạn tồn kho hoặc lượt sử dụng voucher.

~~~typescript
const sharedStock = { available: 2 };

async function reserveOne(): Promise<boolean> {
  const current = sharedStock.available;
  if (current <= 0) return false;

  await Promise.resolve();
  sharedStock.available = current - 1;
  return true;
}
~~~

Hai lần gọi có thể cùng đọc **2**, cùng ghi **1**, đều thông báo đã giữ được một sản phẩm. Thay **sharedStock.available** bằng **stockRepository.get()/set()** không tự giải quyết **lost update** nếu cả hai vẫn đọc–ghi từ cùng một phiên bản cũ.

### 11.1. Hai vấn đề khác nhau cần hai cách giải quyết

| Vấn đề | Ví dụ | Giải pháp trọng tâm |
| --- | --- | --- |
| **State theo request bị đặt global** | Market A bị request B ghi đè. | Đưa market vào context/input của từng request. |
| **State chung thực sự bị ghi đồng thời** | Hai request cùng trừ tồn kho. | Dùng thao tác atomic, transaction, locking/optimistic concurrency phù hợp. |

Cùng một codebase có thể có **cả hai**. Một object per-request không bảo đảm tồn kho chung ở DB an toàn; một lock global không sửa được việc một request đọc nhầm market của request khác.

### 11.2. Version và dữ liệu dùng chung ngoài tiến trình

Với database, một mô hình optimistic concurrency có thể là:

~~~text
READ inventory WHERE sku = X
  -> available = 2, version = 7

UPDATE inventory
SET available = 1, version = 8
WHERE sku = X AND version = 7
  -> đúng 1 hàng được cập nhật: thành công
  -> 0 hàng được cập nhật: conflict hoặc đã thay đổi, cần xử lý theo chính sách
~~~

Đây là mô hình khái niệm: hệ thống thật còn phải bảo đảm transaction/atomicity theo database, điều kiện tồn kho, lỗi mạng, retry và có thể dùng câu lệnh trừ số lượng có điều kiện thay vì tải rồi ghi bản mới.

**Bọc database vào singleton repository chỉ làm quyền truy cập rõ hơn; không thay thế điều kiện ghi đúng phiên bản.**

## 12. Chọn ranh giới phù hợp theo dữ liệu

Không có một kỹ thuật duy nhất cho mọi global state. Một số trường hợp:

| Dữ liệu hiện tại | Có thể chuyển thành | Vì sao |
| --- | --- | --- |
| **currentMarket** đổi theo request | Tham số **market** hoặc **PricingContext** per quote. | Mỗi request phải độc lập. |
| **currentUser** toàn cục | Auth context đã được xác thực, request scope. | Tránh dữ liệu người dùng/tenant lẫn nhau. |
| **currentLocale** được set ở controller | Giá trị locale được truyền đến formatter hoặc request context phù hợp. | Rendering không phụ thuộc request trước. |
| **featureFlags** chỉ đổi khi deploy | App config immutable, inject khi khởi động. | Process scope có thể đúng nếu không đổi theo tenant. |
| **tenantFeatureFlags** | Config theo tenant/version và cache có scope/key phù hợp. | Không coi tenant A và B dùng chung một config. |
| **sharedPriceQuote** mutable | Kết quả quote bất biến theo lần tính hoặc snapshot đã chốt. | Giá trị lịch sử không bị thay bởi lần tính mới. |
| **randomSeed** của một job | RNG instance gắn với job hoặc hàm inject nguồn random. | Test và job khác không can thiệp chuỗi random. |
| **inMemoryCache** toàn cục | Cache service có owner, key, TTL, invalidation rõ. | Cache thực sự cần chia sẻ nhưng phải có hợp đồng đọc/ghi. |
| **inventoryCounter** nhiều service sửa | Repository/domain operation với concurrency control. | Dữ liệu chung là có thật; phải bảo vệ atomicity. |
| **testGlobalFixture** mutable | Fixture mới cho từng test hoặc lifecycle reset đáng tin. | Test độc lập, không ảnh hưởng thứ tự chạy. |

### 12.1. Điều gì không nên “thu hẹp” một cách máy móc?

Nếu danh mục mã quốc gia được tải một lần, bất biến trong suốt process và được nhiều request **chỉ đọc**, tạo một bản sao cho từng request có thể gây lãng phí mà không tăng đúng đắn.

Nếu một cache có mục đích giảm số lần truy vấn, chuyển nó thành biến cục bộ trong từng hàm có thể làm mất lợi ích và tăng tải hệ thống. Khi đó cần **đóng gói cache và kiểm soát invalidation** chứ không nhất thiết đưa cache vào request scope.

Nếu hệ thống thực sự cần một **nguồn sự thật chung** như số lượng tồn kho, không thể tạo riêng một bản authoritative cho mỗi request. Phải xác định **nơi sở hữu dữ liệu chung và cơ chế cập nhật nhất quán**.

**YAGNI/KISS không có nghĩa luôn chọn scope nhỏ nhất có thể bằng mọi giá.** Hãy chọn **scope nhỏ nhất đủ đáp ứng ý nghĩa và vòng đời đã được xác nhận**.

## 13. Sử dụng context bất đồng bộ có trách nhiệm

Một số môi trường, ví dụ Node.js, hỗ trợ cơ chế gắn dữ liệu với luồng thực thi bất đồng bộ, chẳng hạn **AsyncLocalStorage**. Nó có thể hữu ích khi cần truyền thông tin request cho logging/tracing xuyên nhiều tầng mà không muốn thêm cùng tham số vào mọi hàm.

Tuy vậy:

- Cơ chế này chỉ hoạt động theo **phạm vi async context** được khởi tạo và duy trì đúng; không phải mọi callback, job hoặc integration đều tự nằm trong context mong muốn.
- Việc đọc context vẫn là **một dạng phụ thuộc ngầm**, dù không còn là một biến process-global đơn giản.
- Dữ liệu authorization cần được xác thực tại ranh giới, không tin chỉ vì nó hiện diện trong context.
- Background job, message handler hoặc worker riêng cần tự thiết lập context thích hợp.
- Nên test request isolation và những đường chạy quan trọng, đặc biệt nếu dùng framework, task queue hoặc thư viện callback có cách quản lý async context riêng.

Trong ví dụ báo giá, truyền **market** trực tiếp là lựa chọn dễ kiểm chứng vì nó là **đầu vào nghiệp vụ của phép tính**. Context bất đồng bộ có thể phù hợp hơn với thông tin cross-cutting như trace ID, nhưng không nên dùng nó để giấu mọi dependency nghiệp vụ.

### 13.1. Vì sao không dùng thread-local như phép màu?

Trong các runtime đa luồng, thread-local có thể giúp giữ dữ liệu theo thread, nhưng **request không nhất thiết gắn trọn với một thread**. Thread pool, coroutine và async task có thể đổi nơi thực thi hoặc tái sử dụng thread cho request khác.

Giải pháp cần dựa trên **mô hình thực thi của runtime đang dùng**, không chỉ thay **static currentUser** bằng một cơ chế “local” khác mà không xét vòng đời.

## 14. Các kỹ thuật refactoring liên quan

| Vấn đề được chứng minh | Kỹ thuật đáng cân nhắc | Tác động mong đợi | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Nhiều module truy cập trực tiếp biến public mutable. | **Encapsulate Variable**. | Có một nơi kiểm soát các đường đọc/ghi trong quá trình migration. | Vẫn là state global; không tự giải quyết request isolation. |
| Setter ghi giá trị nhưng không giữ bất biến. | Thay setter bằng **API mang nghĩa nghiệp vụ**. | Quyền ghi gắn với điều kiện hợp lệ. | Đừng chỉ đổi tên setter và giữ quyền sửa vô điều kiện. |
| Hàm đọc global nhưng phụ thuộc vào request. | **Explicit Parameter / Introduce Parameter Object**. | Thể hiện đầu vào tại chữ ký; test độc lập. | Parameter object quá lớn, nhiều field không liên quan. |
| Một service dùng mutable singleton theo request. | **Change Scope / DI request scope**. | Mỗi request có instance/context riêng. | Cấu hình DI sai hoặc singleton giữ tham chiếu request. |
| Một giá trị được dùng như snapshot. | **Replace Mutable Reference with Immutable Value / Copy on Boundary**. | Consumer không sửa hoặc làm lệch dữ liệu đã chốt. | Shallow copy, dữ liệu lồng, memory, live view khác snapshot. |
| Hàm vừa đọc vừa sửa global ngoài dự đoán. | **Separate Query from Modifier**. | Caller nhận biết thao tác nào gây side effect. | Kiểm tra rồi sửa tách rời có thể phá atomicity. |
| Nhiều nơi tự áp cùng quy tắc lên shared state. | **Move Method / Extract Class** theo owner. | Một nguồn quyết định, giảm Shotgun Surgery. | Tạo God Class hoặc đặt I/O sai tầng. |
| Shared DB/cache ghi đồng thời. | **Atomic update, transaction, version check, idempotency**. | Bảo vệ trạng thái nhất quán giữa request/process. | Retry, deadlock, xung đột, kiểm tra bảo đảm storage. |
| Một biến toàn cục chỉ là cấu hình bất biến. | **Immutable Config / Constructor Injection** nếu giúp test. | Nguồn cấu hình rõ và không thay theo request. | Đừng biến mọi hằng thành DI service phức tạp. |

Không chọn kỹ thuật bằng bảng tra **“Global Data → singleton”**. Singleton mutable thường chỉ là cách **che giấu cùng một vấn đề sau lớp vỏ OOP**.

## 15. Liên hệ Global Data với những code smell khác

| Smell | Điểm giao với Global Data | Điều cần phân biệt |
| --- | --- | --- |
| **Mutable Data** | Trạng thái global có nhiều writer, alias và side effect. | Mutable Data có thể chỉ nằm trong một object; không phải mọi mutation đều global. |
| **Large Class** | Một **AppContext** quá lớn gom state của auth, pricing, UI, job. | Một process config có nhiều hằng bất biến chưa chắc là God Object. |
| **Long Method** | Hàm dài đọc và thay đổi global ở nhiều nhánh khiến kết quả khó đoán. | Hàm dài thuần không có phụ thuộc global. |
| **Shotgun Surgery** | Khi đổi cách quản lý global, phải sửa rất nhiều caller; hoặc cùng quy tắc ghi bị phân tán. | Nhiều consumer đọc một kết quả chung không nhất thiết là smell. |
| **Feature Envy** | Module ngoài biết và sửa sâu cấu trúc shared state thay vì gọi owner. | Một phép đọc DTO đơn giản không đủ kết luận. |
| **Primitive Obsession** | Global string **currentTenantId**, market hoặc status không được kiểm tra kiểu/miền. | Tạo enum không tự chữa phạm vi state sai. |
| **Data Clumps** | Nhiều biến global luôn đi cùng (tenantId, role, locale) mà có lifecycle chung. | Không gom thành một context khổng lồ nếu các giá trị có trách nhiệm khác nhau. |
| **Speculative Generality** | Thay một global bằng factory/registry nhiều tầng mà chưa có use case. | Điểm thay thế thật sự cho gateway/test vẫn có thể đáng giữ. |

Ví dụ, thay:

~~~typescript
let currentTenantId = "";
let currentRole = "";
let currentLocale = "";
~~~

bằng một **GlobalRequestContextSingleton** không làm các request độc lập. Nhưng ngược lại, tạo ba class riêng với nhiều DI binding cũng không nhất thiết tốt hơn một request context nhỏ có các thông tin được xác thực chung một lần. Thiết kế phải theo **quyền sở hữu, vòng đời và bên dùng**.

## 16. Dùng bằng chứng và chỉ số để đánh giá

| Bằng chứng/chỉ số | Có ích cho việc gì? | Không chứng minh một mình |
| --- | --- | --- |
| **Số nơi đọc/ghi global** | Ưu tiên vùng có nhiều dependency ngầm. | Mọi global đều nguy hiểm; nhiều nơi chỉ đọc hằng bất biến có thể hợp lý. |
| **Fan-in/fan-out và call graph** | Xác định phạm vi caller cần migration. | Bắt được mọi callback, reflection và consumer ngoài repo. |
| **Data flow/alias analysis** | Thấy state bị truyền hoặc mutate gián tiếp. | Runtime/framework động đều phân tích chính xác tuyệt đối. |
| **Lịch sử bug và incident** | Tìm request leakage, test order dependency, lost update. | Một lỗi duy nhất đại diện cho toàn bộ thiết kế. |
| **Churn/co-change** | Xem thay đổi chính sách phải sửa nhiều nơi dùng global. | Mọi co-change đều là thiết kế kém. |
| **Test suite chạy thứ tự khác nhau** | Phát hiện test bị ảnh hưởng bởi global state còn sót. | Không có lỗi test nghĩa là runtime concurrency an toàn. |
| **Request concurrency tests** | Xem state giữa request có bị trộn. | Một test xen kẽ bao phủ mọi lịch thực thi. |
| **Version conflicts tại DB** | Phát hiện shared state ghi đè nhau. | Cứ có conflict là phải dùng lock toàn cục. |
| **Thời gian truy nguyên một hành vi** | Đo giảm gánh nặng tìm global writer/readers trước/sau. | Một phép đo không cần xét loại yêu cầu và kỹ năng nhóm. |
| **Metric lỗi theo tenant/market** | Gợi ý rò rỉ dữ liệu hoặc chọn policy sai. | Chỉ số tương quan chứng minh chính xác nguyên nhân. |

### 16.1. Tiêu chí thành công cho ví dụ market

Sau refactor, cần kiểm tra các điều sau:

1. **quoteShippingFeeVnd** nhận market qua input/context, không đọc mutable global.
2. Các request đồng thời có market khác nhau cho **kết quả đúng độc lập**.
3. Không còn đường ghi market vào singleton từ controller hoặc background job đã di chuyển.
4. Test không yêu cầu setter global ở **beforeEach** để tính phí đúng.
5. Log/trace nêu market **thật sự được dùng** để tạo quote.
6. Nếu API cũ đã public, compatibility/deprecation được xử lý có chủ đích.
7. Không tăng số field context không liên quan hoặc tạo một registry chỉ để che việc truyền một market.

**Đo thành công bằng hành vi và phạm vi thay đổi thực tế**, không chỉ số biến toàn cục bị xóa khỏi một file.

## 17. Quy trình refactoring từ Global Data đến scope phù hợp

### Bước 1 — Nêu triệu chứng và kịch bản có thể kiểm chứng

Ví dụ: “Báo giá thị trường VN đôi khi dùng phí SG khi hai request xen kẽ”. Ghi input, expected output, observed output, môi trường và tác động. Đừng bắt đầu bằng “đổi mọi biến thành private” mà chưa biết lỗi nào cần giải quyết.

### Bước 2 — Xác định scope thực và scope cần

Biến là module-level, static field, singleton hay dữ liệu DB? Nó có thực sự cần khác nhau theo request, quote, user, session hay tenant không? Nếu là process config bất biến, không cần chuyển thành request state.

### Bước 3 — Kiểm kê reader/writer và người giữ reference

Tìm import/export, setter, getter, callback, DI binding, framework hook, cache, ORM, job, plugin và consumer ngoài repo khi có. Phân loại từng vị trí **đọc**, **ghi**, **khởi tạo** hoặc **giữ alias**.

### Bước 4 — Bảo vệ hành vi đã đúng và tái hiện lỗi đã biết

Viết regression test cho chính sách phí từng market và ngưỡng biên. Viết test xen kẽ request tái hiện rò rỉ; ghi rõ test đó minh họa **bug hiện tại**, không phải hợp đồng cần giữ sau khi sửa.

### Bước 5 — Encapsulate Variable

Chuyển truy cập trực tiếp sang API **marketAccess.get/set** làm cầu nối, di chuyển callers và giữ behavior hiện tại trong phạm vi tuần tự. Nếu thay đổi validation/API, ghi đó là thay đổi riêng có test.

### Bước 6 — Làm rõ dependency và chuyển scope từng use case

Tạo **PricingContext** hoặc truyền market trực tiếp; đưa dữ liệu vào nơi có ownership và vòng đời đúng. Chuyển controller, job, service và test theo nhóm. Không dùng fallback âm thầm sang global cho API mới.

### Bước 7 — Đánh giá tác dụng phụ, đồng thời và data history

Nếu state mới là dữ liệu snapshot của giao dịch, xác nhận thời điểm chốt và dữ liệu lưu lịch sử. Nếu có shared DB/cache, kiểm tra transaction/version/invalidation. Với DI, test request scope và lifecycle thật.

### Bước 8 — Gỡ cầu nối legacy có điều kiện

Xóa global accessor chỉ khi mọi consumer được hỗ trợ đã di chuyển, hoặc quản lý breaking change bằng deprecation/version. Không xóa API public chỉ vì tìm usages trong repo bằng 0.

### Bước 9 — Đánh giá lại cùng kịch bản ban đầu

Chạy test concurrency/integration, kiểm tra đường đọc và sơ đồ phụ thuộc, test suite độc lập thứ tự; so sánh phạm vi sửa khi thêm thị trường mới. Nếu một context khổng lồ mới xuất hiện, cân nhắc thu hẹp contract lần nữa.

## 18. Tình huống áp dụng và phản ví dụ

### Tình huống A — **currentUser** trong singleton

Một controller ghi **CurrentUserHolder.userId** rồi service khác đọc để kiểm tra quyền. Hai request khác user chạy xen kẽ.

**Chẩn đoán:** rủi ro rò rỉ dữ liệu/phân quyền cao. Xác thực danh tính ở ranh giới request, truyền principal/authorization context phù hợp và test request isolation. Không coi **private static userId** là an toàn hơn public global về scope.

### Tình huống B — Hằng số toàn cục cho phép đổi đơn vị

Ứng dụng dùng **MILLISECONDS_PER_SECOND = 1000** ở nhiều nơi, không có runtime setter.

**Chẩn đoán:** đây là hằng kỹ thuật rõ nghĩa; không cần tạo instance per request. Chỉ xem lại nếu tên/đơn vị đang gây nhầm hoặc có vấn đề precision, không phải vì nó được chia sẻ rộng.

### Tình huống C — Singleton cache dữ liệu tham chiếu

Ứng dụng tải danh mục quốc gia vào một cache process và trả **Array<Country>** trực tiếp cho caller; một màn hình gọi **sort()** trên mảng trả về.

**Chẩn đoán:** không nhất thiết bỏ cache, nhưng **trả mutable reference** có thể làm đổi dữ liệu chung. Cần Encapsulate Collection, snapshot hoặc immutable representation, quy định invalidation và test nơi đọc không sửa được owner.

### Tình huống D — **TestSettings** làm test phụ thuộc thứ tự

Một test set **TestSettings.featureEnabled = true**, test sau không reset và thất bại khi chạy theo thứ tự khác.

**Chẩn đoán:** cấp test fixture/context riêng hoặc reset có kiểm soát; tốt hơn khi dependency được inject vào subject. Chạy test đơn lẻ xanh không chứng minh suite độc lập.

### Tình huống E — Config theo tenant bị để ở process scope

Một ứng dụng có **tenantShippingLimit** được cập nhật lúc nhận request. Tenant A và B có hạn mức khác nhau, nhưng dùng chung một biến.

**Chẩn đoán:** tương tự market trong ví dụ; cần ánh xạ tenant đã xác thực, lấy policy theo key/phiên bản và truyền context tới quyết định. Nếu cache policy, phải key theo tenant và quản lý hiệu lực.

### Tình huống F — Chuyển sang DI nhưng vẫn giữ singleton mutable

Team sửa **GlobalSession.userId** thành **SessionProvider.userId** được inject vào mọi service; container đăng ký provider dưới dạng singleton.

**Chẩn đoán:** dependency có thể rõ hơn nhưng lỗi request leakage vẫn còn. Phải kiểm chứng scope/lifecycle và các caller giữ reference quá lâu. Không chấm điểm hoàn thành chỉ vì không còn import một biến global.

### Tình huống G — Dữ liệu toàn cục thực sự chung: tồn kho

Hai kho xử lý đơn cùng cập nhật số lượng trong database. Có đề xuất tạo **InventoryContext** per request rồi thôi dùng transaction.

**Chẩn đoán:** inventory là shared business state thật; per-request context chỉ giữ dữ liệu bản sao và có thể vẫn ghi đè. Cần atomic update/transaction/versioning và chính sách conflict; đóng gói nghiệp vụ trong repository/aggregate phù hợp.

### Tình huống H — Nhật ký dùng global “currentRequestId”

Middleware đặt **currentRequestId** ở module, các service đọc để ghi log. Hai request bất đồng bộ dễ trộn ID trong log.

**Chẩn đoán:** truyền trace context, dùng framework request scope hoặc async context được thiết lập/test đúng; không dùng một biến process-global. Nếu dùng context ngầm cho logging, tránh chuyển mọi logic nghiệp vụ sang đọc context ngầm theo.

### Tình huống I — Báo giá đã chốt đọc lại global policy

Một quote lịch sử lưu subtotal nhưng không lưu market/phiên bản phí. Khi xuất lại, hệ thống đọc **currentMarket** và policy hiện hành để tính phí.

**Chẩn đoán:** đây là vấn đề **snapshot và phiên bản chính sách**, ngoài phạm vi đổi biến global. Nếu hợp đồng yêu cầu tái hiện phí cũ, phải lưu giá trị đã chốt hoặc dữ liệu đủ truy vết. Context per request chỉ giúp lần tính mới không lẫn nhau.

### Tình huống J — Một flag toàn cục điều khiển test

**disableAllAuthorization = true** được set để test và không reset; cùng tiến trình cũng chạy test API khác.

**Chẩn đoán:** đây có thể là rủi ro an toàn nghiêm trọng. Không nên đặt cờ bypass authorization mutable ở phạm vi process cho các test có thể cùng chạy. Tách test dependency/policy theo instance, kiểm soát cấu hình môi trường và không cho đường bypass không được phê duyệt tồn tại trong deployment thật.

## 19. Bài tập tự kiểm tra

### Bài 1 — Đóng gói chưa phải thu hẹp

Nhóm thay **let currentTenantId** bằng class **CurrentTenantStore** với **getTenantId/setTenantId**, nhưng đăng ký store là singleton.

**Câu hỏi:** Code smell đã được giải quyết chưa?

**Gợi ý:** Chỉ mới gom quyền truy cập. Nếu tenant thay theo request, store singleton vẫn có thể bị request khác ghi đè. Cần owner/context theo request hoặc truyền tenant được xác thực đến nơi quyết định.

### Bài 2 — Scope nào phù hợp?

Ba giá trị: **millisecondsPerSecond**, **currentUserId**, **inventoryAvailable**.

**Câu hỏi:** Giá trị nào có thể là hằng process, giá trị nào thuộc request, giá trị nào là state kinh doanh chung?

**Gợi ý:** Hằng đổi đơn vị có thể dùng chung; currentUserId thuộc request/auth context; inventoryAvailable là dữ liệu dùng chung có yêu cầu transaction và consistency. Không áp một giải pháp cho cả ba.

### Bài 3 — Hai request báo phí xen kẽ

Trong mục 4, request A set **VN**, request B set **SG**, rồi cả hai đọc **activeMarket** sau **await**.

**Câu hỏi:** Vì sao cả hai trả phí SG? Encapsulate Variable có tự sửa được không?

**Gợi ý:** Cả hai đọc cùng biến cuối cùng đã bị B ghi là SG. Getter/setter chỉ đổi đường truy cập; cần truyền context market riêng của mỗi quote.

### Bài 4 — Test xanh nhưng lỗi ở production

Unit test báo giá luôn set market rồi gọi hàm ngay, không có **await**. Production có I/O giữa set và quote.

**Câu hỏi:** Thiếu test gì?

**Gợi ý:** Test request xen kẽ hoặc integration test mô phỏng điểm nhường quyền, cùng kiểm tra DI lifecycle. Không được suy rằng runtime an toàn chỉ vì test tuần tự đạt.

### Bài 5 — Bỏ global thành tham số tùy chọn

Hàm mới nhận **context?: PricingContext**, nếu không có thì đọc **marketAccess.getMarket()**.

**Câu hỏi:** Rủi ro lớn nhất là gì?

**Gợi ý:** Caller quên context vẫn được chấp nhận, phụ thuộc ngầm trở lại. Nên bắt buộc context cho API mới và tách riêng bridge legacy với kế hoạch gỡ.

### Bài 6 — Singleton cache có phải luôn sai?

Một cache process lưu dữ liệu tham chiếu đã được xác thực, các caller chỉ đọc snapshot, có TTL và invalidation.

**Câu hỏi:** Có cần chuyển thành cache per request không?

**Gợi ý:** Không có bằng chứng bắt buộc. Nếu dữ liệu thực sự chung và policy cập nhật rõ, cache process có thể hợp lý và hiệu quả. Cần test không lộ mutable object và không lẫn tenant nếu có dữ liệu theo tenant.

### Bài 7 — Thread-local hoặc async-local có giải quyết tất cả?

Nhóm dùng async-local storage cho market rồi tất cả hàm tính phí đọc nó mà không nhận tham số.

**Câu hỏi:** Điều gì đã tốt hơn và điều gì còn phải kiểm chứng?

**Gợi ý:** Có thể giảm rò rỉ giữa các async context khi thiết lập đúng, nhưng dependency nghiệp vụ vẫn ẩn, job/background và callback cần context riêng, phải kiểm tra lifecycle và runtime. Với market là input trực tiếp của quote, tham số tường minh có thể dễ kiểm chứng hơn.

### Bài 8 — Lost update ở storage

Hai request đều đọc số lượng tồn kho **2**, cùng sửa thành **1** rồi lưu. Nhóm tạo **InventoryRepository** singleton để tập trung việc lưu.

**Câu hỏi:** Tại sao chưa đủ?

**Gợi ý:** Repository không tự làm read–modify–write nguyên tử. Cần atomic update hoặc version/transaction và xử lý conflict theo nghiệp vụ.

### Bài 9 — Public API cũ còn consumer

Package xuất **setActiveMarket** cho một số ứng dụng đối tác. Nội bộ không còn dùng hàm này.

**Câu hỏi:** Có thể xóa ngay sau khi grep nội bộ bằng 0 không?

**Gợi ý:** Không nếu còn hợp đồng tương thích. Cần xác minh consumer, deprecation/semver và kế hoạch migration; không đồng nhất không thấy dùng với không ai dùng.

### Bài 10 — Một context quá lớn

Sau khi bỏ biến global, mọi hàm nhận **AppContext** gồm 30 field, cả formatter chỉ cần locale cũng nhận token, tenant, DB connection và market.

**Câu hỏi:** Vấn đề nào mới phát sinh?

**Gợi ý:** Coupling ẩn trong parameter object; hàm biết hoặc có khả năng truy cập nhiều dữ liệu không cần thiết. Thu hẹp contract theo use case, truyền giá trị tối thiểu và giữ authorization ở đúng ranh giới.

### Bài 11 — Snapshot lịch sử

Một đơn đã chốt phí giao 25.000 VND. Sau khi đổi chính sách, hệ thống xuất lại đơn bằng thị trường hiện hành, ra 30.000 VND.

**Câu hỏi:** Chỉ chuyển market về request context đã đủ chưa?

**Gợi ý:** Chưa. Cần xác định hợp đồng dữ liệu lịch sử và lưu phí đã chốt/phiên bản chính sách theo yêu cầu. Context request chỉ giúp lần tính mới có input riêng.

### Bài 12 — Một global là config, một global là user state

Ứng dụng có **DEFAULT_TIMEOUT_MS** bất biến và **ACTIVE_USER_ID** được set mỗi request. Một PR đề xuất xóa cả hai và tạo factory riêng.

**Câu hỏi:** Phương án nào cân bằng KISS/YAGNI?

**Gợi ý:** Giữ hoặc inject hằng process khi có lợi ích thực, còn ACTIVE_USER_ID phải đưa về request/auth context. Không tạo framework cho một hằng rõ nghĩa; không giữ shared mutable user state chỉ để tiết kiệm tham số.

## 20. Mẫu ghi chú chẩn đoán Global Data trong code review

| Mục | Nội dung cần ghi |
| --- | --- |
| **Giá trị bị nghi global** | Tên biến, cache, singleton field, static member hoặc bản ghi shared nào? |
| **Phạm vi thực tế** | Module, process, request, thread, job, cache hay database? Có nhiều instance không? |
| **Phạm vi nghiệp vụ cần thiết** | Per quote, request, tenant, session, giao dịch lịch sử hay cấu hình deployment? |
| **Nguồn tạo và chuẩn hóa** | Input đến từ đâu; đã parse, validate, xác thực/authorize chưa? |
| **Các đường đọc** | Hàm nào phụ thuộc ngầm; đọc trước/sau await, job hoặc callback? |
| **Các đường ghi** | Direct mutation, setter, store, event, ORM, plugin, public API và writer ngoài process? |
| **Bất biến và tác động** | Lẫn dữ liệu, tính phí sai, trạng thái lịch sử, lost update, vi phạm phân quyền? |
| **Bằng chứng** | Repro test, PR/incident, dependency graph, DI config, logs và người sở hữu nghiệp vụ. |
| **Giả thuyết khác** | Dữ liệu có thể là hằng bất biến hoặc shared cache hợp lệ không? |
| **Bước chuyển tiếp** | Encapsulate Variable và di chuyển caller như thế nào; bridge có tiêu chí gỡ không? |
| **Thiết kế đích** | Explicit argument, request context, immutable config, entity owner hoặc storage operation? |
| **Test cần giữ và bổ sung** | Regression tuần tự, concurrency, test isolation, runtime validation, snapshot và integration. |
| **Tương thích và migration** | Export công khai, DI token, job, plugin, version, deprecation và consumer chưa biết? |
| **Điều kiện thành công** | Ít phụ thuộc ngầm, scope đúng, không đọc sai giữa request, writer có chủ và contract đạt. |

## Ghi nhớ

- **Global Data đáng ngại khi nó mutable và có quá nhiều nơi đọc/ghi ngầm.** Một hằng bất biến dùng rộng rãi không mặc nhiên là code smell.
- **Đóng gói quyền truy cập là bước trung gian hữu ích:** tập trung getter/setter và lần theo caller. Nó **không tự tạo request isolation** hoặc bảo đảm đồng thời.
- **Thu hẹp trạng thái theo đúng vòng đời đã được xác nhận:** market của báo giá thuộc quote/request, cấu hình deployment có thể thuộc process, tồn kho thuộc shared storage có kiểm soát.
- **Singleton và DI không phải phép chữa tự động.** Cần xác minh lifecycle thực, scope và dependency có được thể hiện đúng hay chưa.
- **Truyền dependency nghiệp vụ tường minh** giúp test và reasoning dễ hơn, nhưng không tạo một context khổng lồ chứa mọi dữ liệu không liên quan.
- **Test theo hai mục đích:** giữ các hành vi đang đúng và tái hiện/sửa những hành vi sai do shared state, đặc biệt request xen kẽ.
- **Dữ liệu chung thật còn cần consistency:** transaction, optimistic locking, atomic updates và idempotency không được thay bằng getter/setter.
- **Không xóa đường legacy khi chưa xác minh consumer.** Public API, plugin và runtime wiring có thể phụ thuộc vào lớp hoặc hàm mà tìm kiếm tĩnh không thấy.

Khi gặp một biến toàn cục, hãy hỏi theo thứ tự: **“Ai đang đọc và sửa nó?”, “Giá trị này thực sự thuộc về vòng đời nào?”, “Làm sao đưa quyền truy cập về một ranh giới kiểm soát rồi di chuyển trạng thái đến nơi đó mà không bỏ sót bên gọi?”**. Đó là cách dùng **Encapsulate Variable** như một bước chuyển tiếp có kiểm chứng, thay vì chỉ giấu global bên trong một singleton mới.
