# Phát hiện singleton hoặc vùng dùng chung gây ảnh hưởng giữa các bên gọi

Một dịch vụ chạy ổn khi xử lý từng request riêng lẻ, nhưng khi hai request cùng đến, đơn hàng của khách A lại được ghi theo `tenantId` của khách B. Trong test, lỗi xuất hiện ngẫu nhiên: chạy một test thì xanh, chạy cả bộ thì có test đỏ. Người đọc phát hiện một `SessionContext.currentTenantId` dạng singleton bị thay đổi ở đầu mỗi request và được đọc lại sau `await`. Trạng thái **không thuộc riêng lời gọi nào** đã trở thành nguồn ảnh hưởng chéo giữa các bên gọi.

Đây là một biểu hiện quan trọng của **Global Data** (*dữ liệu toàn cục*): dữ liệu có phạm vi truy cập hoặc vòng đời lớn hơn phạm vi của nghiệp vụ đang dùng nó, khiến các phần khác nhau có thể đọc/ghi cùng trạng thái mà không có hợp đồng cách ly rõ. Dữ liệu toàn cục không chỉ là biến `globalThis`; nó còn có thể nằm trong **module-level mutable variable, static field, singleton do DI container cấp, cache dùng chung, object được truyền theo reference hoặc trạng thái ẩn của thư viện**.

Bài thuộc chương **Dữ liệu toàn cục** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện các smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi refactoring có căn cứ. Bài này tập trung vào **phát hiện singleton hoặc vùng dùng chung gây ảnh hưởng giữa các bên gọi**: cách lần theo người ghi/người đọc, tái hiện ảnh hưởng với lịch xen kẽ có kiểm soát, xác định vòng đời dữ liệu và chọn cơ chế cô lập phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu toàn cục**, **trạng thái mutable dùng chung** và **singleton có thể an toàn**.
2. Tìm các điểm ghi/đọc trạng thái ở module, static class, DI singleton, cache và object chia sẻ theo reference.
3. Giải thích vì sao một thao tác `await` hoặc một test khác có thể làm dữ liệu đổi trong lúc một lời gọi đang xử lý.
4. Thiết kế test có **interleaving xác định** để phát hiện rò rỉ trạng thái giữa request, tenant, người dùng và test case.
5. Lựa chọn giữa **tham số tường minh, immutable snapshot, request-scoped service, context theo vòng đời, cache có khóa đúng và đồng bộ hóa**.
6. Bảo vệ kết quả, side effect, quyền truy cập, tính tương thích và độ an toàn concurrency khi thay đổi thiết kế.

## 1. Global Data là gì? Vấn đề nằm ở phạm vi và quyền ghi

**Global Data** là smell khi một trạng thái có thể bị nhiều nơi truy cập và thay đổi, trong khi **người sở hữu, thời điểm thay đổi và ranh giới cô lập** không rõ. Trong nhiều dự án, chính cùng một object được truyền qua nhiều lớp có thể nguy hiểm không kém một biến global có tên.

Hãy so sánh:

~~~typescript
// Cấu hình cố định, được chia sẻ để đọc.
const taxRoundingMode = "HALF_UP" as const;

// Trạng thái của một request, nhưng đặt ở phạm vi module.
let currentTenantId: string | null = null;

function useTenant(tenantId: string): void {
  currentTenantId = tenantId;
}
~~~

`taxRoundingMode` là giá trị bất biến và không mang danh tính request. Nó có thể được đọc từ nhiều lời gọi mà không có ảnh hưởng chéo do ghi. Ngược lại, `currentTenantId` thay đổi theo từng request; đặt ở phạm vi module khiến **mọi lời gọi trong cùng process/module instance nhìn chung một ô nhớ**. Khi B ghi `tenant-B`, A cũng sẽ đọc thấy giá trị mới nếu A tiếp tục truy cập biến đó.

### 1.1. Cần xét hai chiều độc lập

| Chiều | Ví dụ | Điều cần hỏi |
| --- | --- | --- |
| **Phạm vi truy cập** | Local variable, instance field, module global, process-wide singleton, distributed cache | Ai có thể nhìn thấy và sửa giá trị? |
| **Vòng đời** | Một biểu thức, một request, một transaction, một session, suốt tiến trình, nhiều lần deploy | Giá trị phải sống bao lâu theo yêu cầu nghiệp vụ? |
| **Tính thay đổi** | Literal bất biến, object được copy, mutable Map, mutable singleton | Có thao tác ghi nào sau khởi tạo không? |
| **Sở hữu dữ liệu** | Một request, tenant, user, công việc nền, toàn ứng dụng | Giá trị thuộc về ai, và ai được phép thay nó? |
| **Cách ly** | Mỗi request một instance, immutable snapshot, khóa cache theo tenant, khóa đồng bộ | Có cơ chế ngăn một bên tác động dữ liệu của bên khác không? |

Một singleton được tạo đúng một lần **không tự động** là code smell. Một `Logger` stateless, parser bất biến hoặc connection pool được thiết kế cho concurrency có thể chia sẻ hợp lý. Điều đáng lo là **trạng thái theo lời gọi bị giữ ở nơi có vòng đời toàn ứng dụng**.

### 1.2. Các vị trí thường ẩn Global Data

~~~typescript
// Module-level mutable state.
let selectedLocale = "vi";

// Static field: không cần tạo instance vẫn dùng chung.
class RequestSettings {
  static currency = "VND";
}

// Object export với cùng reference cho mọi nơi import module.
export const workingState = {
  currentUserId: "",
  basketIds: [] as string[]
};

// Singleton theo cách tổ chức application/DI:
export const sharedCheckoutContext = new CheckoutContext();
~~~

Các ví dụ trên là **ứng viên cần kiểm tra**, không phải bằng chứng rằng mọi cách dùng đều sai. Một module-level `Map` làm cache có thể cần thiết; `static` lưu hằng số thực sự bất biến có thể ổn. Cần tìm **nơi ghi và người đọc có thể bị ảnh hưởng**, không kết luận từ từ khóa `static`, `export` hay `new` đơn lẻ.

## 2. Những tác động chéo có thể quan sát được

| Tác động | Biểu hiện thường gặp | Hậu quả |
| --- | --- | --- |
| **Rò rỉ tenant/user** | Request A đọc `currentTenantId` bị B thay sau `await` | Ghi/đọc nhầm phạm vi dữ liệu; có thể vi phạm phân quyền |
| **Order-dependent behavior** | Gọi A trước B cho kết quả khác B trước A | Khó tái hiện, logic phụ thuộc lịch sử lời gọi |
| **Flaky tests** | Test xanh khi chạy riêng, đỏ khi chạy cùng suite | Test không độc lập, khó tin kết quả CI |
| **Stale global cache** | Cache trả kết quả của policy/version cũ | Giá, trạng thái hoặc quyền truy cập sai |
| **Cross-request configuration bleed** | Request A thay locale, currency, timezone của singleton | B nhận response sai ngôn ngữ hoặc đơn vị |
| **Lost update/race condition** | Hai luồng cùng đọc rồi ghi bộ đếm hoặc tài nguyên | Trạng thái bị ghi đè, sai số lượng |
| **Shared mutable reference** | Hàm sửa array/object dùng chung làm thay đổi lời gọi sau | Caller khác thấy dữ liệu không mong đợi |
| **Hidden dependency** | Hàm không nhận config nhưng đọc biến ngoài | Khó test, cache và phân tích tác động |

Tác động an ninh của rò rỉ tenant/user cần được ưu tiên cao: không nên coi đó chỉ là mùi thiết kế. Nếu phát hiện dữ liệu người dùng có thể bị truy xuất trái phép, phải điều tra và khắc phục theo quy trình bảo mật của hệ thống, đồng thời dùng test để bảo vệ quyền và isolation.

### 2.1. Vì sao không cần đa luồng vẫn có race?

Trong JavaScript, một callback có thể chạy đến `await`, tạm dừng, rồi callback khác chạy và sửa biến module. Khi callback đầu tiếp tục, nó đọc **giá trị mới**. Node.js có event loop không đồng nghĩa mọi request được xử lý tuần tự từ đầu đến cuối. Cơ chế event loop, worker threads và bộ nhớ chia sẻ có phạm vi khác nhau, nhưng **việc xen kẽ giữa các tác vụ bất đồng bộ** đã đủ tạo lỗi kiểu này.

~~~text
Request A                         Trạng thái dùng chung            Request B
---------                         ---------------------            ---------
setTenant("tenant-A")             currentTenant = "tenant-A"
await prepareOrder()   ─┐
                       │                                       setTenant("tenant-B")
                       │            currentTenant = "tenant-B" 
                       │                                       await saveOrder()
                       │
resume()  <────────────┘
saveOrder(currentTenant)          đọc thấy "tenant-B"  ← sai phạm vi A
~~~

Trong môi trường nhiều process hoặc nhiều instance server, biến module thường chỉ được chia sẻ **trong từng process/module instance**, không tự đồng bộ toàn cluster. Điều này không làm nó an toàn: một process vẫn có thể xử lý nhiều request xen kẽ; và lưu global ở một process còn có thể tạo hành vi **khác nhau giữa các instance**.

## 3. Ví dụ trước refactoring: singleton checkout giữ tenant của request

Giả sử nền tảng đa tenant có use case đặt đơn. Mỗi đơn phải được chuẩn bị và lưu trong **đúng tenant của lời gọi**; phần tính tiền sử dụng mức giảm giá đã được backend chọn từ chính sách hợp lệ cho lời gọi đó. Đơn giản hóa cho bài học: giỏ đã được kiểm tra, chỉ có mức giảm 0% hoặc 10%, VND nguyên, chưa bàn về transaction liên hệ hai nguồn dữ liệu.

### 3.1. Hợp đồng và state dùng chung

~~~typescript
type OrderDraft = Readonly<{
  customerId: string;
  subtotalVnd: number;
}>;

interface OrdersPort {
  prepare(tenantId: string, draft: OrderDraft): Promise<void>;
  save(
    tenantId: string,
    draft: OrderDraft,
    totalVnd: number
  ): Promise<string>;
}

// Dữ liệu cần riêng cho mỗi lời gọi nhưng lại được dùng toàn module.
let activeTenantId: string | null = null;
let activeDiscountPercent = 0;

function setCheckoutContext(
  tenantId: string,
  discountPercent: number
): void {
  activeTenantId = tenantId;
  activeDiscountPercent = discountPercent;
}
~~~

`setCheckoutContext` có vẻ tiện: mọi controller chỉ cần cấu hình một lần rồi gọi service. Nhưng nó tạo **một chỗ ghi toàn cục** cho hai loại dữ liệu có vòng đời request. Trong cùng process, không có gì đảm bảo lời gọi khác sẽ không sửa chúng giữa chừng.

### 3.2. Service đọc global trước và sau `await`

~~~typescript
class UnsafeCheckoutService {
  constructor(private readonly orders: OrdersPort) {}

  async place(draft: OrderDraft): Promise<string> {
    if (activeTenantId === null) {
      throw new Error("Missing tenant context");
    }

    const totalVnd = Math.round(
      draft.subtotalVnd * (100 - activeDiscountPercent) / 100
    );

    await this.orders.prepare(activeTenantId, draft);

    // Global có thể đã bị request khác thay đổi trong lúc chờ.
    return this.orders.save(activeTenantId, draft, totalVnd);
  }
}
~~~

Một cách gọi đáng ngờ:

~~~typescript
const service = new UnsafeCheckoutService(orders);

setCheckoutContext("tenant-A", 10);
const pendingA = service.place({
  customerId: "customer-A",
  subtotalVnd: 200_000
});

// Khi A đang chờ prepare(), request B đến.
setCheckoutContext("tenant-B", 0);
const pendingB = service.place({
  customerId: "customer-B",
  subtotalVnd: 200_000
});
~~~

**Kịch bản:** A tính `180_000 VND` theo mức giảm 10%, rồi chờ `prepare`. B đổi singleton thành `tenant-B` và 0%. Khi A tiếp tục, `save()` có thể nhận `tenant-B` nhưng tổng tiền của A. Đây là **trộn dữ liệu từ hai ngữ cảnh**.

Không chỉ thuộc tính `tenantId` có rủi ro. Tương tự, `currentUser`, `accessToken`, `transactionId`, `discountPolicy`, `selectedLocale`, `requestHeaders` hoặc `unitOfWork` mutable trong singleton có thể làm các lời gọi ảnh hưởng lẫn nhau.

### 3.3. Đánh dấu điểm mất quyền sở hữu

| Vị trí | Hành vi | Phạm vi đúng | Phạm vi đang dùng |
| --- | --- | --- | --- |
| `activeTenantId` | Chọn phạm vi prepare/save | Một checkout request | Toàn module |
| `activeDiscountPercent` | Giảm giá cho quote của lời gọi | Một snapshot chính sách | Toàn module |
| `setCheckoutContext` | Ghi hai giá trị trên | Chỉ lời gọi đang xử lý | Ảnh hưởng mọi lời gọi |
| `await orders.prepare` | Điểm nhường quyền thực thi | Chỉ giữ state của A | B có thể ghi đè global |
| `orders.save(activeTenantId,...)` | Dùng dữ liệu sau `await` | Phải là tenant A | Có thể là tenant B |

Đây là ví dụ **Global Data có tác động quan sát được**, không phải chỉ một lời khuyên phong cách. Nó cung cấp một giả thuyết có thể được **chứng minh bằng test interleaving**.

## 4. Tái hiện lỗi bằng lịch xen kẽ có kiểm soát

Lỗi concurrency thường khó tái hiện nếu test dùng `setTimeout` hoặc chờ ngẫu nhiên. Thay vào đó, hãy dùng **deferred promise** làm cổng tạm dừng đúng chỗ, chủ động cho request B chạy khi A đang chờ.

### 4.1. Công cụ deferred cho test

~~~typescript
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}
~~~

Hàm tạo `promise` và cung cấp `resolve` để test quyết định lúc nào tác vụ tiếp tục. Đây là công cụ cho **thử nghiệm**, không phải đề xuất dựng một global gate trong production.

### 4.2. Test chẩn đoán có chủ đích bị đỏ trên code lỗi

Giả định đang dùng Vitest và các kiểu/hàm ở mục 3:

~~~typescript
import { expect, it } from "vitest";

it("A phải được lưu trong tenant-A dù B chạy xen giữa", async () => {
  const gateA = deferred<void>();
  const saved: Array<{
    tenantId: string;
    customerId: string;
    totalVnd: number;
  }> = [];

  const orders: OrdersPort = {
    prepare: async (_tenantId, draft) => {
      if (draft.customerId === "customer-A") {
        await gateA.promise;
      }
    },
    save: async (tenantId, draft, totalVnd) => {
      saved.push({ tenantId, customerId: draft.customerId, totalVnd });
      return "order-" + draft.customerId;
    }
  };
  const service = new UnsafeCheckoutService(orders);

  setCheckoutContext("tenant-A", 10);
  const pendingA = service.place({
    customerId: "customer-A",
    subtotalVnd: 200_000
  });

  setCheckoutContext("tenant-B", 0);
  await service.place({
    customerId: "customer-B",
    subtotalVnd: 200_000
  });
  gateA.resolve(undefined);
  await pendingA;

  expect(saved).toEqual([
    { tenantId: "tenant-B", customerId: "customer-B",
      totalVnd: 200_000 },
    { tenantId: "tenant-A", customerId: "customer-A",
      totalVnd: 180_000 }
  ]);
});
~~~

**Kết quả dự kiến của test chẩn đoán này là FAIL với implementation lỗi.** Thứ tự đã được điều khiển: B hoàn thành trước, sau đó A tiếp tục. `saved` thực tế sẽ có đơn A với `tenantId: "tenant-B"` ở phần tử thứ hai. Assertion mô tả **hợp đồng đúng**, không hợp thức hóa output sai chỉ để test xanh.

Trong hệ thống thật, có thể test thêm rằng `prepare()` và `save()` nhận **cùng tenantId**, mọi lỗi không ghi dữ liệu sai phạm vi, và API luôn kiểm tra quyền tại hạ tầng truy vấn. Khắc phục Global Data **không thay thế kiểm soát phân quyền thực tế**.

### 4.3. Vì sao test này đáng tin hơn chờ theo thời gian?

| Cách tạo interleaving | Mức tin cậy | Rủi ro |
| --- | --- | --- |
| Chạy thử nhiều lần và hy vọng gặp race | Thấp | Có thể không tái hiện trên CI/CPU khác |
| `setTimeout(10)` giữa hai request | Không ổn định | Phụ thuộc tải, event loop và môi trường |
| Cổng `deferred` ở điểm `await` cụ thể | Cao cho lịch đã mô tả | Chỉ chứng minh lịch được test, không tự bao phủ mọi lịch |
| Integration/load test thực | Hữu ích cho nhiều tầng | Khó định vị nguyên nhân nếu thiếu trace hoặc kiểm soát |

Test xen kẽ xác định là **một minh chứng nhân quả**: biết A bị dừng ở đâu, B thay đổi gì và A đọc gì. Nó không chứng minh không tồn tại race nào khác; nên kết hợp với code review về mọi điểm ghi/read state.

## 5. Sau refactoring: đưa dữ liệu theo lời gọi vào command tường minh

Nếu `tenantId` và mức giảm giá thuộc đúng **mỗi lời gọi**, cách sửa trực tiếp là **truyền chúng như một snapshot của request**. Một service có thể vẫn được dùng chung nếu nó **không giữ mutable request state**.

~~~typescript
type CheckoutCommand = Readonly<{
  tenantId: string;
  discountPercent: number;
  draft: OrderDraft;
}>;

class CheckoutService {
  constructor(private readonly orders: OrdersPort) {}

  async place(command: CheckoutCommand): Promise<string> {
    const totalVnd = Math.round(
      command.draft.subtotalVnd *
      (100 - command.discountPercent) / 100
    );

    await this.orders.prepare(command.tenantId, command.draft);
    return this.orders.save(
      command.tenantId, command.draft, totalVnd
    );
  }
}
~~~

Ví dụ mới giữ cùng phép tính, thứ tự `prepare → save` và cách trả ID cho **dữ liệu đầu vào hợp lệ**. Điểm khác là `command.tenantId` và `command.discountPercent` không bị request khác ghi đè qua global variable.

Trong sản phẩm thực, **không tin `tenantId` hoặc `discountPercent` do client tùy ý gửi**. Application adapter phải xác thực người gọi, xác định tenant được phép truy cập và lấy chính sách giảm giá từ nguồn đáng tin cậy, rồi tạo `CheckoutCommand`. Snapshot nên chỉ chứa dữ liệu đã được kiểm tra ở ranh giới thích hợp. Khi bổ sung validation mới, cần đối chiếu hợp đồng để phân biệt **refactoring** với **thay đổi hành vi**.

### 5.1. Test cùng lịch xen kẽ với thiết kế mới

~~~typescript
import { expect, it } from "vitest";

it("mỗi checkout giữ tenant riêng khi chạy xen kẽ", async () => {
  const gateA = deferred<void>();
  const saved: Array<{
    tenantId: string;
    customerId: string;
    totalVnd: number;
  }> = [];

  const orders: OrdersPort = {
    prepare: async (_tenantId, draft) => {
      if (draft.customerId === "customer-A") {
        await gateA.promise;
      }
    },
    save: async (tenantId, draft, totalVnd) => {
      saved.push({ tenantId, customerId: draft.customerId, totalVnd });
      return "order-" + draft.customerId;
    }
  };
  const service = new CheckoutService(orders);

  const pendingA = service.place({
    tenantId: "tenant-A",
    discountPercent: 10,
    draft: { customerId: "customer-A", subtotalVnd: 200_000 }
  });
  await service.place({
    tenantId: "tenant-B",
    discountPercent: 0,
    draft: { customerId: "customer-B", subtotalVnd: 200_000 }
  });
  gateA.resolve(undefined);
  await pendingA;

  expect(saved).toEqual([
    { tenantId: "tenant-B", customerId: "customer-B",
      totalVnd: 200_000 },
    { tenantId: "tenant-A", customerId: "customer-A",
      totalVnd: 180_000 }
  ]);
});
~~~

Với code mới, assertion **được kỳ vọng PASS** vì thông tin tenant và discount nằm trong command của mỗi lời gọi. Đây là kiểm thử minh họa, **chưa được chạy trong môi trường dự án của người học**. Nó cần thêm import các type và class đã định nghĩa ở mục trước nếu tách thành file test độc lập.

### 5.2. Request-specific data không nên ở field của singleton

Nếu `CheckoutService` là singleton DI, điều này **có thể an toàn** khi nó chỉ có một dependency `OrdersPort` đủ an toàn để dùng đồng thời và mọi request-specific input nằm trong method argument. Nhưng nếu `OrdersPort` là transaction hoặc entity manager **gắn với request**, inject nó vào singleton có thể giữ sai scope. Cần xác định **vòng đời dependency bên trong**, không chỉ vòng đời của service bên ngoài.

### 5.3. Snapshot và mutation

`Readonly<CheckoutCommand>` ở TypeScript chỉ ngăn gán các property ở compile time. Các object lồng nhau và `Date`, `Map`, `Array` vẫn có thể bị sửa qua reference nếu không có ràng buộc/copy sâu thích hợp. Ví dụ `OrderDraft` ở đây chỉ giữ primitive, nên ít đường thay đổi hơn; nếu có `lines: OrderLine[]`, cần xem dữ liệu có được copy, freeze, normalize hoặc chỉ được trao cho các hàm không sửa nó.

Mục tiêu không phải biến mọi dữ liệu thành immutable bằng mọi giá; mục tiêu là **biết ai có quyền sửa và khi nào giá trị phải ổn định**. Với giao dịch tài chính, một giá báo trước có thể cần snapshot/version được lưu để tái hiện kết quả về sau.

## 6. Một loại lỗi khác: singleton cache không phân biệt tenant

Không phải shared mutable state nào cũng là `currentTenantId`. Một `Map` toàn cục lưu kết quả cũng có thể gây ảnh hưởng chéo nếu **khóa cache thiếu yếu tố quyết định kết quả**.

### 6.1. Cache theo SKU trong hệ thống nhiều tenant

~~~typescript
type PriceQuote = Readonly<{
  tenantId: string;
  sku: string;
  priceVnd: number;
  priceVersion: string;
}>;

const quoteCache = new Map<string, PriceQuote>();

async function getQuoteUnsafe(
  tenantId: string,
  sku: string,
  load: (tenantId: string, sku: string) => Promise<PriceQuote>
): Promise<PriceQuote> {
  const existing = quoteCache.get(sku); // Chỉ dùng sku làm khóa.
  if (existing) return existing;

  const quote = await load(tenantId, sku);
  quoteCache.set(sku, quote);
  return quote;
}
~~~

Nếu `tenant-A` và `tenant-B` đều có SKU `P-01` nhưng giá khác nhau, cache có thể trả giá của A cho B. Đây là **cache key collision về mặt ngữ nghĩa**, không nhất thiết là data race. Thậm chí chạy **tuần tự** A rồi B cũng sai.

### 6.2. Những yếu tố cần có trong phạm vi cache

~~~typescript
function scopedQuoteKey(
  tenantId: string,
  sku: string,
  priceVersion: string
): string {
  return JSON.stringify([tenantId, sku, priceVersion]);
}
~~~

Khóa theo `tenantId`, `sku` và `priceVersion` là ứng viên **nếu chính các yếu tố ấy đủ quyết định giá trong hệ thống thực**. Nếu giá còn phụ thuộc currency, kênh bán, nhóm khách, thời điểm hoặc quyền, khóa trên vẫn chưa đủ. Phải xem **hàm thuần xác định kết quả từ những input nào**, không tự cho rằng thêm `tenantId` là đã giải quyết mọi trường hợp.

Giữ cache đúng còn cần chính sách về **TTL, invalidation, memory bound, đồng bộ tải một key, quyền truy cập và độ nhạy dữ liệu**. Với thông tin nhạy cảm theo user, cách đơn giản và an toàn đôi khi là **không cache dùng chung**; chỉ cache các giá trị đã xác minh có thể chia sẻ.

### 6.3. Cache immutable cũng có thể trả sai

Một `Map` chỉ lưu các `Readonly<PriceQuote>` không giải quyết được lỗi **chọn khóa sai hoặc thời điểm hiệu lực sai**. Bất biến của từng entry ngăn chỉnh sửa ngẫu nhiên, nhưng không ngăn trả entry của tenant khác. Phải kiểm chứng **phạm vi, cách truy xuất và thời điểm invalidation**, không chỉ “có mutate object không”.

## 7. Một loại lỗi khác: object chia sẻ theo reference

Ngay cả khi không có global `let`, một object được export hoặc đưa vào nhiều lời gọi theo reference có thể đóng vai trò dữ liệu toàn cục.

~~~typescript
const defaultPreferences = {
  locale: "vi",
  options: { showDiscount: false }
};

function preferencesForCustomer(isGold: boolean) {
  const preferences = { ...defaultPreferences };
  if (isGold) {
    preferences.options.showDiscount = true;
  }
  return preferences;
}
~~~

Spread `{ ...defaultPreferences }` chỉ copy **lớp ngoài**. `preferences.options` vẫn trỏ vào object lồng nhau của `defaultPreferences`. Gọi `preferencesForCustomer(true)` có thể đổi `defaultPreferences.options.showDiscount`; khách khác gọi `preferencesForCustomer(false)` sẽ thấy `true`.

### 7.1. Tách reference cho dữ liệu mutable

~~~typescript
function preferencesForCustomerSafe(isGold: boolean) {
  return {
    locale: defaultPreferences.locale,
    options: {
      showDiscount: isGold
        ? true
        : defaultPreferences.options.showDiscount
    }
  };
}
~~~

Cách này tạo object `options` mới theo mỗi lời gọi. Trong ví dụ đơn giản, nó đủ cách ly thuộc tính mutable. Với cấu trúc lớn hơn, có thể dùng **structured clone, immutable data structure, factory trả snapshot hoặc copy có chủ đích**; phải cân nhắc kiểu dữ liệu không clone được, vòng reference và chi phí bộ nhớ. Không chọn `JSON.parse(JSON.stringify(...))` làm giải pháp copy chung cho mọi object vì nó có thể mất `Date`, `Map`, `undefined`, type và precision.

### 7.2. `const`, `readonly` và `Object.freeze` không tương đương

| Kỹ thuật | Bảo đảm chính | Không tự bảo đảm |
| --- | --- | --- |
| `const x = object` | Không gán lại binding `x` | Các property của object vẫn có thể đổi |
| `readonly` trong TypeScript | Giới hạn gán ở typecheck | Không tự enforce sâu/runtime, vẫn có alias hoặc cast |
| `Object.freeze(object)` | Ngăn sửa property trực tiếp trên object đó ở runtime | Không freeze sâu object lồng nhau |
| Immutable value/snapshot có ownership rõ | Giảm nguy cơ ghi chéo nếu được triển khai đúng | Không sửa lỗi cache key hoặc phân quyền |
| Per-request instance | Cô lập instance theo vòng đời nếu scope được cấu hình đúng | Không bảo vệ dependency khác đang được share phía dưới |

Vì vậy, khi điều tra Global Data, hãy truy **reference thực và các đường ghi**. Một biến có vẻ local vẫn có thể dùng chung nested object; một singleton không đổi state thì có thể an toàn.

## 8. Dependency injection: tên “singleton” chưa nói hết rủi ro

Nhiều DI container cung cấp vòng đời `singleton`, `scoped`, `transient` hoặc tương đương. Lỗi xảy ra khi **vòng đời thực tế của dữ liệu cần ngắn hơn vòng đời instance đang giữ nó**.

### 8.1. Ma trận vòng đời

| Dữ liệu hoặc dependency | Phạm vi thường phù hợp | Vì sao |
| --- | --- | --- |
| Parser stateless, mã chính sách immutable | Singleton có thể phù hợp | Nhiều lời gọi chỉ đọc, không giữ state riêng |
| Connection pool được thiết kế cho concurrency | Thường chia sẻ theo ứng dụng | Pool quản lý thuê/trả connection, không thuộc một request |
| `currentUserId`, `tenantId`, request locale | Request/operation hoặc tham số tường minh | Không để lời gọi khác ghi đè |
| Transaction/Unit of Work | Theo transaction/request tùy thiết kế | Có state commit/rollback và scope tài nguyên |
| Giỏ hàng đang chỉnh sửa | User/session/operation theo hợp đồng | Không được chia sẻ tùy tiện giữa user |
| Cache dùng chung | Có thể application/distributed scope nếu key và invalidation đúng | Đòi cơ chế isolation, consistency, eviction |
| Đồng hồ/Clock để test | Có thể DI theo test/request hoặc instance immutable | Tránh mock global ảnh hưởng test khác |
| Logger/tracer | Thường chia sẻ core, request metadata gắn riêng | Không đặt `currentTraceId` mutable trên global logger |

Không có quy tắc rằng mọi service đều phải request-scoped. Việc tạo request scope cho toàn bộ graph có thể tăng chi phí và vẫn sai nếu service scoped nhận một singleton mutable chứa `currentTenantId`. **Theo dấu phạm vi thực của state, không chỉ annotation của class**.

### 8.2. Ví dụ một singleton ôm request-scoped transaction

~~~typescript
class BillingService {
  // Nếu dbTransaction thuộc một request nhưng service sống suốt app,
  // transaction có thể bị giữ lại và dùng sai lời gọi.
  constructor(private readonly dbTransaction: DbTransaction) {}

  async settle(orderId: string): Promise<void> {
    await this.dbTransaction.settleOrder(orderId);
  }
}
~~~

Các kiểu là hợp đồng minh họa. Sửa lỗi có thể là cho service nhận transaction theo **phương thức**, tạo service theo **transaction scope**, hoặc để application layer quản lý Unit of Work. Cách nào đúng còn phụ thuộc framework, đặc tả giao dịch, retry và vòng đời kết nối; không chỉ chuyển annotation `Singleton` thành `Scoped` mà không kiểm tra.

### 8.3. Async-local context không phải phép màu

Một số runtime có `AsyncLocalStorage`, thread-local storage hoặc request context propagation. Các công cụ này hữu ích để gắn trace ID, correlation ID và đôi khi context theo lời gọi; nhưng cần hiểu cơ chế truyền context qua asynchronous tasks, worker boundaries và background job. Chúng vẫn tạo **dependency ngầm** nếu business logic truy vấn context thay vì nhận input rõ.

Đối với dữ liệu quyết định **quyền truy cập, tenant và kết quả giá**, việc truyền tường minh hoặc có boundary xác thực rõ thường dễ review và test hơn. Nếu phải dùng async-local context, cần test xen kẽ, worker/job và hành vi khi context vắng mặt; không coi nó là lý do bỏ kiểm tra phân quyền ở repository.

## 9. Điều tra trong codebase: tìm điểm ghi trước, rồi người đọc

Các từ khóa đáng tìm trong phạm vi code được phép kiểm tra:

~~~text
globalThis, global, static, let (ở module scope),
export const state = { ... }, Map, Set,
getInstance(), Singleton, @singleton(),
currentUser, currentTenant, currentRequest,
activeLocale, selectedCurrency, defaultConfig,
cache.set(), session.*, process.env (khi bị ghi),
vi.stubGlobal(), jest.mock(), spyOn() (không cleanup)
~~~

Đây là **gợi ý tìm kiếm**, không phải bộ lọc buộc sửa. `Map` có thể là local; `static` có thể chứa hằng số; `process.env` có thể được đọc ở startup và chuyển thành cấu hình bất biến. Cần phân biệt **đường ghi runtime** với **khai báo dữ liệu cấu hình**.

### 9.1. Sơ đồ truy vết một biến

~~~mermaid
flowchart TD
  W["Ai ghi state?"] --> S["State có phạm vi/vòng đời gì?"]
  S --> R["Ai đọc sau await, callback hoặc tác vụ nền?"]
  R --> I{"Người đọc có thuộc cùng request/tenant không?"}
  I -->|Có, được bảo đảm| C["Kiểm tra invariant và hợp đồng"]
  I -->|Không hoặc không rõ| T["Lập test interleaving / leak"]
  T --> F["Thu hẹp scope hoặc tách dữ liệu tường minh"]
  F --> V["Test và xác minh lại side effect"]
~~~

Đi từng luồng:

1. **Nguồn tạo:** giá trị ban đầu đến từ request, session, config startup, database hay cache?
2. **Điểm ghi:** các hàm nào sửa giá trị? Có ghi theo user/tenant/request không?
3. **Điểm đọc:** hàm nào đọc; có đọc **sau `await`** hoặc callback không?
4. **Phạm vi:** instance nào chia sẻ, process nào, thread nào, node nào trong cluster?
5. **Hậu quả:** dữ liệu đổi có ảnh hưởng giá, quyền, DB write, response, log hoặc event không?
6. **Cơ chế cô lập hiện có:** snapshot, request scope, khóa đầy đủ, lock, transaction hay version?
7. **Bằng chứng:** test xen kẽ, log có correlation ID (không chứa dữ liệu nhạy cảm), lịch sử lỗi hoặc pull request?

Nếu không tìm thấy điểm ghi ở code hiện tại, cần xem liệu dependency bên ngoài có tự giữ state hay không. Trong bài tập độc lập, không cần vội kết luận một thư viện “không thread-safe” chỉ vì đọc thấy một instance toàn cục; cần tài liệu và test phù hợp khi có quyền truy cập.

### 9.2. Sổ ghi bằng chứng ngắn

~~~text
Ứng viên: activeTenantId
Vị trí: module checkoutContext
Phạm vi: module singleton trong một Node.js process

Người ghi:
- request adapter gọi setCheckoutContext() trước checkout

Người đọc:
- UnsafeCheckoutService.place() đọc trước và sau await orders.prepare()

Giả thuyết:
- B có thể thay activeTenantId trong khi A chờ IO

Bằng chứng:
- Test deferred tạo lịch A-start -> B-finish -> A-resume
- Đơn A bị ghi dưới tenant-B trong test chẩn đoán

Hướng sửa:
- Command giữ tenantId theo lời gọi
- OrdersPort.prepare/save đều nhận tenantId của command

Cần kiểm chứng thêm:
- TenantId được lấy từ auth context tin cậy, không trực tiếp từ client
- Repository có bảo vệ tenant boundary ở mọi truy vấn không?
~~~

Một ghi chép như vậy tốt hơn nhận xét “singleton xấu, bỏ đi” vì chỉ ra **tác động, lịch xen kẽ và lý do refactor**.

## 10. Chỉ số hỗ trợ ưu tiên điều tra

Không có ngưỡng vạn năng kiểu “hơn ba biến global là sai”. Dùng dữ liệu để tìm nơi rủi ro cao rồi kiểm tra ngữ nghĩa:

| Tín hiệu | Giúp biết điều gì? | Giới hạn |
| --- | --- | --- |
| Số mutable static/module variables | Có bao nhiêu vị trí state sống lâu cần review? | Mutable state có thể được cô lập hợp lý |
| Số điểm ghi và đọc của một biến | Có nhiều thành phần có quyền thay đổi nó không? | Một điểm ghi nhưng sai scope vẫn nguy hiểm |
| Fan-in của singleton | Bao nhiêu caller có thể bị ảnh hưởng? | Service stateless dùng rộng có thể rất tốt |
| Số đường `await` giữa ghi và đọc state | Những nơi có khả năng xen kẽ | Không cần `await` mới có mọi loại lỗi alias/cache |
| Tỷ lệ test phụ thuộc thứ tự | Có hiện tượng leak giữa test? | Cần loại trừ mock cleanup và tài nguyên khác |
| Số cache key thiếu tenant/version | Rủi ro trộn dữ liệu trong cache | Phải biết yếu tố nào thật sự quyết định giá trị |
| Lỗi cache stale / sai tenant | Tín hiệu tác động thực tế | Thiếu incident không chứng minh an toàn |
| Code churn ở module state chung | Có nhiều PR thay cùng điểm tập trung? | Module được phát triển tích cực có thể churn cao hợp lý |
| Số nơi phải reset singleton trong test | Coupling với trạng thái ẩn | Một reset hợp lệ có thể là yêu cầu của integration test |

Khi đánh giá độ ưu tiên, cần xem **mức độ nhạy cảm của dữ liệu**. Rò rỉ tenant/user ở đường lưu đơn quan trọng hơn một test định dạng locale đôi lúc không ổn định, dù cả hai có thể bắt nguồn từ Global Data.

## 11. Chọn giải pháp theo nguyên nhân, không xóa singleton máy móc

| Phát hiện đã xác nhận | Giải pháp có thể phù hợp | Điều cần bảo vệ |
| --- | --- | --- |
| State thuộc riêng request đang nằm trên module/singleton | **Pass Parameter**, `CheckoutCommand`, immutable snapshot | Auth/tenant trust, dữ liệu theo lời gọi, thứ tự IO |
| Instance chứa transaction hoặc request-scoped dependency | DI đúng scope, factory theo request hoặc truyền transaction tường minh | Commit/rollback, lifecycle, connection management |
| Shared mutable object bị đổi qua alias | Copy/factory, immutable model, ownership rõ | Identity, performance và phần dữ liệu thực sự cần chia sẻ |
| Cache trộn tenant/version | Key đủ yếu tố, partition, TTL/invalidation hoặc bỏ cache | Quyền truy cập, tính đúng của dữ liệu, consistency |
| Giá trị config cố định đang bị sửa runtime | Cấu hình immutable sau startup; tạo config per-request khi cần | Dynamic config/reload theo hợp đồng |
| Shared counter/state cần đồng bộ thật | Atomic update, mutex, transaction, queue hoặc DB constraint theo môi trường | Thứ tự, idempotency và hiệu năng |
| Service stateless nhưng được dùng chung | **Có thể giữ singleton** | Dependency bên trong phải đáp ứng concurrency contract |
| Context propagation dùng để trace | Request-scoped trace context với cleanup rõ | Không dùng nhầm trace context làm nguồn phân quyền |

**Khóa đồng bộ (mutex) không tự sửa sai phạm vi.** Nếu `currentTenantId` vẫn là một ô nhớ toàn ứng dụng, bảo đảm các thao tác ghi/đọc được atomic chỉ ngăn xung đột ở một mức độ; nó không biến tenant của A và B thành hai giá trị riêng. Cách đúng ở ví dụ checkout là **mỗi lời gọi sở hữu tenant snapshot**, không phải khóa một singleton trong suốt toàn bộ IO.

### 11.1. Khi lock thực sự là giải pháp

Một counter dùng để phân bổ số thứ tự **toàn ứng dụng** có thể cố ý dùng chung; rủi ro ở đó là mất cập nhật khi nhiều luồng ghi. Lock/atomic operation hoặc sequence của database có thể thích hợp, với test và tính nhất quán đúng yêu cầu. Nhưng một counter ID trong một process không mặc nhiên đảm bảo duy nhất trên nhiều process hoặc sau restart; cần thiết kế phạm vi phân bổ theo hệ thống.

### 11.2. Khi singleton vẫn có ích

~~~typescript
class VndMoneyFormatter {
  format(valueVnd: number): string {
    return valueVnd.toLocaleString("vi-VN") + " VND";
  }
}

const sharedFormatter = new VndMoneyFormatter();
~~~

Đối tượng này không lưu `currentAmount` hay `currentLocale` mutable theo request. Nếu định dạng đúng theo hợp đồng locale cố định và implementation không giữ state thay đổi, dùng chung có thể hợp lý. Tuy nhiên, formatter phức tạp hoặc thư viện bên ngoài có cache nội bộ cần được đánh giá theo **hợp đồng thread/concurrency safety** thực tế, không chỉ nhìn class trên.

## 12. Kiểm thử isolation toàn diện

Một test chỉ gọi service một lần **không thể chứng minh** các lời gọi không ảnh hưởng nhau. Bộ kiểm chứng nên tập trung vào các ranh giới có thể bị trộn:

| Loại test | Ví dụ | Kết quả cần chứng minh |
| --- | --- | --- |
| **Sequential isolation** | A gọi trước rồi B gọi | B không đọc state riêng của A |
| **Deterministic concurrency** | A chờ, B chạy, A tiếp tục | A và B giữ tenant/discount/response đúng |
| **Test-order independence** | Chạy cùng test theo hai thứ tự | Không cần trạng thái do test khác để lại |
| **Shared-reference test** | A sửa preferences, B tạo preferences mới | Default hoặc dữ liệu B không bị đổi |
| **Cache partition test** | Hai tenant cùng SKU có giá khác | Không trả sai quote vì cache key trùng |
| **Permission boundary test** | Request khác tenant đọc/ghi cùng ID | Bị từ chối theo hợp đồng quyền |
| **Failure-path test** | `prepare`/save ném lỗi | Không để state rò hoặc ghi partial sai phạm vi |
| **Integration/load test** | Nhiều request, nhiều instance | Phát hiện vấn đề của DI, DB, cache thật |

### 12.1. Tránh “reset global là hết smell”

~~~typescript
import { beforeEach } from "vitest";

beforeEach(() => {
  setCheckoutContext("", 0); // Chỉ đặt lại state trước mỗi test.
});
~~~

Cách trên có thể giảm nhiễu giữa test **tuần tự**, nhưng không ngăn hai request trong **cùng test hoặc production** sửa đè biến. Hơn nữa, với ví dụ cũ `""` không bằng `null`; reset có thể tạo trạng thái không hợp lệ thay vì tái lập trạng thái chưa cấu hình. Cần một thiết kế ownership rõ, không chỉ thêm reset vào test fixture.

Khi cần test một module thực sự có state chia sẻ hợp lệ, hãy tạo **instance riêng cho mỗi test**, dọn tài nguyên bằng teardown, reset mock ở đúng phạm vi và tránh run song song trên cùng mutable fixture. Đây là hygiene của test, không thay thế việc sửa lỗi scope trong production.

### 12.2. Test cross-tenant là một bài kiểm tra quyền

Trong ví dụ A/B, cả `prepare` và `save` nên kiểm tra hoặc nhận tenant theo một hợp đồng nhất quán. Repository đa tenant phải xác định tenant **từ ngữ cảnh đã xác thực** và áp dụng điều kiện truy vấn thích hợp; không đơn thuần tin string truyền từ caller bất kỳ.

Một integration test nên kiểm tra rằng tenant A **không thể truy xuất hoặc thay đổi** bản ghi chỉ thuộc tenant B kể cả khi ID đoán được. Kiểm tra này vượt quá mục tiêu code smell nhưng là điều kiện an toàn nếu sự cố Global Data có khả năng gây rò rỉ dữ liệu.

## 13. Các bẫy chẩn đoán và sửa lỗi Global Data

### Bẫy A — Xem mọi `static` hoặc singleton là sai

Một service stateless hoặc cấu hình immutable có thể chia sẻ an toàn. Refactor chúng thành object tạo mới cho mỗi request có thể tăng chi phí mà không giảm rủi ro. Tìm **mutable state và ảnh hưởng chéo thực tế** trước.

### Bẫy B — Chỉ đổi module global thành field instance singleton

~~~typescript
class CheckoutContext {
  currentTenantId = "";
}

const checkoutContext = new CheckoutContext();
~~~

Nếu mọi request vẫn dùng **một instance**, vấn đề không đổi. Thay nơi lưu từ module `let` sang field không làm state thành request-scoped. Cần chuyển ownership hoặc scope thực.

### Bẫy C — Dùng một `AppContext` khổng lồ làm tham số

Một object duy nhất gồm logger, database, currentUser, tenantId, featureFlags, discountPolicy và mọi service có thể trở thành **global được truyền dưới tên khác**. Nếu mọi hàm có quyền truy cập tất cả field, coupling và quyền sửa vẫn mơ hồ. Chỉ truyền **dữ liệu cần thiết cho một hành vi** hoặc một command có ý nghĩa nghiệp vụ.

### Bẫy D — Chỉ dùng `readonly` để tuyên bố an toàn

TypeScript `readonly` không ngăn mutation qua alias, nested mutable object hoặc dữ liệu bị thay từ bên ngoài runtime. Cần ownership, copy/snapshot, API không lộ mutable reference và test khi phù hợp.

### Bẫy E — Dùng lock để bảo vệ trạng thái thuộc nhiều người

Nếu mục đích là mỗi request có một tenant, lock không tạo hai tenant độc lập. Nó có thể chỉ biến race thành **xử lý tuần tự toàn bộ checkout**, ảnh hưởng throughput và vẫn có nguy cơ chọn sai context nếu dữ liệu đổi ngoài critical section.

### Bẫy F — Cache mọi thứ bằng `Map<string, unknown>`

Cache có thể trả dữ liệu sai tenant hoặc version, không dọn tài nguyên và phơi bày thông tin nhạy cảm. Cần khai báo **ý nghĩa key, scope, invalidation, TTL và policy lưu dữ liệu**; đôi khi loại cache là hợp lý.

### Bẫy G — Tin rằng async-local storage luôn tự cách ly

Context propagation phụ thuộc runtime và vòng đời task; background job, callback lạ hoặc worker thread có thể khác dự kiến. Ngoài ra business logic dựa vào context ngầm khó test và review. Nếu dùng, cần contract rõ và test tương ứng.

### Bẫy H — Sửa race bằng `setTimeout` hoặc tăng retry

Thay thời điểm thực thi không giải quyết **nguồn state bị chia sẻ sai**. Test có thể bớt đỏ nhưng production vẫn lỗi dưới tải khác. Hãy chứng minh nguyên nhân bằng lịch xen kẽ xác định và sửa ownership.

## 14. Liên hệ với các smell khác trong module

| Smell | Mối liên hệ với Global Data | Điều cần kiểm chứng riêng |
| --- | --- | --- |
| **Long Method** | Hàm dài vừa thay global config vừa làm IO, khó thấy chỗ state bị ghi | Vẽ luồng ghi/đọc và tách ý định, bảo toàn thứ tự |
| **Large Class** | God Class giữ `currentSession`, cache và nhiều rule nghiệp vụ | Có nhiều lý do thay đổi và scope sai không? |
| **Duplicate Code** | Mỗi service tự đặt/reset global context theo một công thức giống nhau | Có cùng trách nhiệm/context được lặp lại, cần boundary thống nhất không? |
| **Feature Envy** | Hàm thao tác nhiều field của singleton thuộc module khác | Quy tắc nên thuộc domain object/policy nào, hay chỉ cần input rõ? |
| **Shotgun Surgery** | Đổi định dạng/global setting buộc sửa hàng loạt caller để reset/cấu hình | Có các lần thay đổi nhỏ thực sự rải nhiều nơi không? |
| **Long Parameter List** | Truyền input theo request làm chữ ký dài hơn | Gom thành command có ý nghĩa, không quay lại global chỉ để bớt tham số |
| **Data Class** | Shared mutable DTO bị mọi caller sửa qua setter | Cần bất biến, ownership hay một read model thuần? |
| **Primitive Obsession** | TenantId chỉ là `string`, dễ nhầm với UserId | Value object có thể giúp, nhưng không tự giải quyết shared state |

Ví dụ, xóa biến `currentTenantId` có thể khiến `place(tenantId,discountPercent,draft,...)` nhận nhiều tham số hơn. Điều đó **không chứng minh refactor kém**. Có thể dùng `CheckoutCommand` nếu các giá trị cùng mô tả một yêu cầu nghiệp vụ. Không nên lùi về singleton mutable chỉ để chữ ký ngắn hơn.

Một nơi chứa global data có thể đồng thời là **Large Class**, nhưng việc class lớn và có nhiều field chưa đủ chứng minh dữ liệu bị dùng chéo. Ngược lại, chỉ một biến `let currentTenantId` ở module nhỏ cũng đủ gây lỗi nghiêm trọng. Hãy đánh giá **mùi kiến trúc và tác động concurrency bằng bằng chứng riêng**.

## 15. Luyện chẩn đoán: tìm nguồn ảnh hưởng giữa các bên gọi

Với mỗi tình huống, hãy xác định **(1) nơi chia sẻ state, (2) ai ghi/đọc, (3) tác động chéo nào có thể xảy ra, (4) kiểm thử hoặc refactor phù hợp**.

### Tình huống A — Locale của server

Một module export `let activeLocale = "vi"`. Middleware đặt `activeLocale` theo header của mỗi request; bộ tạo hóa đơn đọc nó sau một `await` để định dạng tiền.

**Gợi ý:** Locale thuộc **request**, nhưng nằm ở module scope. Hai request có ngôn ngữ khác nhau có thể ảnh hưởng nhau. Tạo snapshot locale đã validate và truyền tới formatter/command; test hai request xen kẽ, không chỉ test từng locale riêng.

### Tình huống B — Singleton parser không giữ state

`const parser = new CustomerCsvParser()` được export toàn module. Phương thức `parse(text)` chỉ dùng biến local, không lưu dữ liệu lời gọi, và trả object mới.

**Gợi ý:** Chưa đủ chứng cứ Global Data smell. Nếu parser và các dependency bên trong không mutable theo request, singleton có thể an toàn và tiết kiệm. Xem trường hợp parser dùng buffer/cache internal trước khi kết luận.

### Tình huống C — Cache giá theo SKU

`PriceCache` là singleton `Map<sku, price>`. Hai tenant dùng cùng SKU nhưng bảng giá khác nhau.

**Gợi ý:** Ngay cả gọi tuần tự cũng có thể trả giá sai tenant. Xác định mọi chiều dữ liệu quyết định giá; thử A rồi B và B rồi A. Chia scope cache theo tenant/policy version, hoặc bỏ cache dùng chung nếu không bảo đảm quyền và invalidation.

### Tình huống D — Mock clock toàn cục trong test

Test A đặt `globalClock.now = fixedDate`. Test B mong thời gian hiện hành nhưng khi chạy cả suite lại nhận ngày của A.

**Gợi ý:** Đây là **test isolation leak**. Đặt Clock vào dependency có vòng đời test, hoặc teardown đúng và tránh chạy song song trên object mutable. Phải xem production có phụ thuộc global clock tương tự không; test bug chưa tự chứng minh production bug.

### Tình huống E — Hệ thống quản lý giỏ hàng

`CartService` là singleton và có `this.currentCart`, được gán ở đầu mỗi request. Sau `await inventory.check()`, phương thức đọc `this.currentCart.lines`.

**Gợi ý:** Đây là ứng viên state bleed rất mạnh. Đổi `currentCart` thành input của method hoặc tạo session đúng scope. Dùng deferred test để xen hai khách, bảo đảm mỗi yêu cầu chỉ dùng các dòng hàng của mình.

### Tình huống F — Connection pool dùng chung

Ứng dụng dùng một connection pool cho nhiều request; pool được thư viện thiết kế để cho thuê và trả connection theo từng thao tác.

**Gợi ý:** Không mặc định là smell. Pool là tài nguyên dùng chung có mục đích; cần kiểm tra **thư viện cam kết concurrency và lifecycle**. Nguy cơ xuất hiện nếu code giữ một transaction/connection đang được dùng trong field singleton và chia sai giữa request, không phải vì có pool toàn ứng dụng.

### Tình huống G — Default object copy nông

`createSettings()` trả `{ ...defaults }` với `defaults.options` là một object mutable lồng nhau. Một customer bật tùy chọn; customer khác nhận giá trị đã bật.

**Gợi ý:** Cùng reference nested gây ảnh hưởng chéo. Kiểm tra alias, tạo nested object mới theo lời gọi hoặc dùng immutable model, có test A thay rồi B vẫn nhận default.

### Tình huống H — Bộ đếm shared cho audit event

Một service dùng biến `nextSequence` trên instance singleton để tạo ID thứ tự; có nhiều worker process chạy song song.

**Gợi ý:** Cần xác định **phạm vi duy nhất** của ID. Lock trong một process có thể không bảo vệ trên nhiều process hoặc sau restart; cân nhắc DB sequence/atomic allocator theo yêu cầu. Đây là trường hợp state có thể phải **dùng chung có kiểm soát**, không thể giải quyết chỉ bằng request scope.

### Tình huống I — Trace context trong async-local

Middleware dùng async-local context để gắn trace ID vào log; ứng dụng không lấy user authorization từ đó, và context được kiểm tra là tách biệt khi chạy request xen kẽ.

**Gợi ý:** Có thể là cách làm phù hợp để phục vụ **tracing**. Cần kiểm tra propagation, cleanup và background task, nhưng không gọi smell chỉ vì API có vẻ toàn cục. Tránh đưa tenant/user quyền truy cập vào context ẩn mà không có security boundary.

## 16. Mẫu quyết định refactoring để review

~~~text
Chủ đề: Checkout đọc tenant từ singleton mutable

Hiện trạng:
- setCheckoutContext() ghi activeTenantId, activeDiscountPercent.
- UnsafeCheckoutService.place() đọc global trước và sau await.
- Trong cùng process có nhiều checkout chạy xen kẽ.

Rủi ro:
- A có thể save đơn vào tenant của B.
- Tổng tiền A và tenant dùng khi save có thể thuộc hai snapshot khác nhau.

Bằng chứng:
- Test deferred: A chờ prepare, B thay context và hoàn thành,
  A tiếp tục => saved tenant của A sai.

Phương án:
- Tạo CheckoutCommand với tenantId, discountPercent, draft.
- Service không giữ request state.
- Truyền đúng tenant của command vào prepare và save.

Điều kiện và kiểm chứng:
- Tenant được lấy từ nguồn đã xác thực.
- Không đổi phép tính tiền, lỗi hoặc thứ tự prepare → save.
- Test chạy tuần tự và xen kẽ đều giữ tách biệt.
- Kiểm tra repository vẫn enforce tenant/permission boundary.

Không nên:
- Chuyển global sang field của một singleton khác.
- Thêm sleep/retry để giấu lỗi.
- Thêm mutex giữ global tenant trong toàn checkout.
~~~

Mẫu này có giá trị vì gắn mỗi thay đổi với **lỗi có thể tái hiện và hợp đồng phải giữ**. Nếu điều tra cho thấy singleton hoàn toàn stateless, kết luận phù hợp có thể là **giữ nguyên**, không áp một refactoring chỉ vì tên pattern.

## 17. Checklist phát hiện ảnh hưởng chéo

- [ ] Dữ liệu này thuộc **một request, user, tenant, transaction hay toàn ứng dụng**?
- [ ] Phạm vi instance thật có khớp vòng đời của dữ liệu không?
- [ ] Có mutable state trong module, `static`, singleton, cache, object export hoặc dependency bên trong không?
- [ ] Ai ghi state, ai đọc, và có đường đọc **sau `await`/callback** không?
- [ ] Hai lời gọi A và B có thể đi xen kẽ để **một lời gọi đọc giá trị của bên kia** không?
- [ ] Tôi đã kiểm tra cả ảnh hưởng **tuần tự, đồng thời và do shared reference** chưa?
- [ ] Cache key có đủ tenant/user/version/đơn vị và chính sách invalidation không?
- [ ] `const`/`readonly` có đang che một nested mutable object hoặc alias không?
- [ ] DI scope và scope của **mọi dependency bên trong** đã được xác nhận chưa?
- [ ] Nếu dùng async-local context hoặc lock, nó có giải quyết đúng **ownership**, không chỉ đổi cách truy cập state không?
- [ ] Test có một **interleaving xác định** chứng minh hợp đồng A/B không bị trộn không?
- [ ] Tenant và user ID có được lấy từ nguồn đã xác thực, còn repository có kiểm tra quyền không?
- [ ] Khi sửa, công thức giá, exception, side effect, transaction và public API có được bảo toàn không?
- [ ] Có giữ những singleton **stateless/immutable hoặc cache hợp lệ** thay vì xóa máy móc không?

**Điều cần nhớ:** Smell **Global Data** không có nghĩa mọi biến dùng chung đều nguy hiểm. Rủi ro xuất hiện khi **trạng thái mutable có vòng đời/phạm vi rộng hơn người sở hữu dữ liệu**, khiến các lời gọi ảnh hưởng lẫn nhau. Muốn phát hiện, hãy tìm **ai ghi – ai đọc – đọc lúc nào – dữ liệu thuộc ai**, rồi tái hiện bằng lịch thực thi có kiểm soát và test các ranh giới quan trọng. Khi refactor, ưu tiên **dữ liệu theo lời gọi, snapshot rõ, dependency đúng scope và cache có hợp đồng cách ly**, thay vì chỉ đổi tên singleton hoặc thêm khóa. Thiết kế tốt làm cho sự chia sẻ nào **có chủ đích** và sự chia sẻ nào **không được phép** trở nên rõ ràng và có thể kiểm chứng.
