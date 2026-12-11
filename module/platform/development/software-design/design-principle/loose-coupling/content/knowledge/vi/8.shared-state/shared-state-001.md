# Nhận diện biến toàn cục, singleton có trạng thái và bộ nhớ dùng chung

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Trạng thái dùng chung**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, đồng thời giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, sử dụng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này giúp nhận ra những nơi nhiều thành phần cùng đọc hoặc thay đổi một trạng thái, đặc biệt là biến toàn cục, singleton có trạng thái và bộ nhớ dùng chung.

## 1. Trạng thái dùng chung tạo ra liên kết như thế nào?

Hai thành phần có thể không gọi trực tiếp nhau nhưng vẫn phụ thuộc chặt nếu cùng đọc hoặc sửa một vùng trạng thái. Một module cập nhật dữ liệu, module khác dựa vào dữ liệu đó; nếu không có hợp đồng rõ về quyền sở hữu, thời điểm cập nhật và tính nhất quán, thay đổi ở một nơi có thể làm nơi khác hoạt động sai.

**Trạng thái dùng chung (shared state)** là dữ liệu có thể được quan sát hoặc thay đổi bởi nhiều thành phần trong một phạm vi thực thi hoặc qua một hạ tầng lưu trữ chung. Trạng thái có thể là cấu hình, phiên đăng nhập, bộ đếm, cache, giỏ hàng, tồn kho, số dư tài khoản hoặc một đối tượng trong bộ nhớ.

Trạng thái dùng chung không tự động là thiết kế xấu. Ứng dụng thường cần nhiều thành phần cùng đọc cấu hình, dùng chung một connection pool hoặc cập nhật dữ liệu nghiệp vụ trong cơ sở dữ liệu. Rủi ro tăng lên khi trạng thái có thể thay đổi nhưng quyền sở hữu, quy tắc truy cập, đồng bộ và vòng đời không được xác định rõ.

Một thành phần phụ thuộc vào trạng thái dùng chung thường phải biết:

- Trạng thái nằm ở đâu và cách truy cập nó.
- Thành phần nào có quyền thay đổi dữ liệu.
- Dữ liệu có thể thay đổi vào thời điểm nào.
- Giá trị nào được coi là hợp lệ và bất biến nào phải được giữ.
- Có cần khóa, transaction, phiên bản hoặc cơ chế đồng bộ không.
- Trạng thái có phạm vi theo request, người dùng, tiến trình, máy chủ hay toàn hệ thống.

Nếu các giả định đó chỉ tồn tại trong đầu người phát triển hoặc bị lặp lại ở nhiều module, một thay đổi nhỏ có thể lan rộng. Vì vậy, nhận diện shared state là bước đầu để giảm phụ thuộc ẩn và xác định đúng ranh giới sở hữu dữ liệu.

## 2. Phân biệt ba dạng thường gặp

Biến toàn cục, singleton có trạng thái và bộ nhớ dùng chung có liên quan nhưng không đồng nghĩa. Chúng mô tả các cách khác nhau để nhiều thành phần tiếp cận cùng một trạng thái.

| Dạng | Đặc điểm | Phạm vi thường gặp | Rủi ro chính |
| --- | --- | --- | --- |
| Biến toàn cục | Có thể truy cập từ nhiều nơi mà không cần truyền phụ thuộc rõ ràng | Module, ứng dụng hoặc tiến trình | Phụ thuộc ẩn, khó kiểm soát ai sửa và khi nào |
| Singleton có trạng thái | Một instance được chia sẻ trong một phạm vi, instance giữ dữ liệu có thể thay đổi | Container DI, classloader, tiến trình hoặc runtime | Vòng đời dài, trạng thái rò giữa request, tranh chấp cập nhật |
| Bộ nhớ dùng chung | Nhiều luồng hoặc thành phần cùng truy cập một vùng nhớ hoặc kho dữ liệu | Thread, process hoặc nhiều máy thông qua store | Race condition, dữ liệu không nhất quán, đồng bộ và quyền sở hữu mơ hồ |

Một singleton có thể được lưu trong biến toàn cục, nhưng không bắt buộc. Một DI container có thể tạo singleton trong phạm vi container và cung cấp nó cho nhiều thành phần. Một cơ sở dữ liệu dùng chung là shared state giữa nhiều tiến trình nhưng không phải vùng RAM được các tiến trình ánh xạ trực tiếp. Khi phân tích, hãy xác định cả cơ chế truy cập lẫn phạm vi tồn tại.

## 3. Nhận diện biến toàn cục

Biến toàn cục là biến được khai báo ở phạm vi có thể truy cập rộng, chẳng hạn module-level export, static mutable field, biến trong namespace toàn ứng dụng hoặc một object được gắn vào global runtime. Bất kỳ phần mã nào có quyền truy cập đều có thể đọc hoặc sửa mà không cần nhận nó như một tham số hay dependency.

Ví dụ TypeScript:

```ts
// session-state.ts
export let currentUserId: string | null = null;

export function setCurrentUser(id: string | null): void {
  currentUserId = id;
}

// billing.ts
import { currentUserId } from "./session-state";

export function createInvoice(order: Order): Invoice {
  if (!currentUserId) {
    throw new Error("Unauthenticated");
  }

  return Invoice.create(order, currentUserId);
}
```

`createInvoice` có một phụ thuộc quan trọng vào danh tính người dùng hiện tại, nhưng chữ ký hàm không thể hiện phụ thuộc đó. Người đọc chỉ nhìn vào `createInvoice(order)` không biết kết quả còn phụ thuộc một biến khác được cập nhật ở nơi nào đó.

Những dấu hiệu cần xem xét:

- Biến `global`, module-level `let` hoặc object mutable được export.
- Static field có setter hoặc collection có thể thay đổi.
- Hàm đọc cấu hình hoặc trạng thái từ một module singleton mà không nhận tham số.
- Các module import cùng một store và cùng sửa nó.
- Hàm kiểm thử phải đặt lại biến module trước hoặc sau mỗi test.
- Hành vi thay đổi tùy theo thứ tự gọi các hàm ở nơi khác.

Không phải mọi dữ liệu ở phạm vi toàn cục đều nguy hiểm. Hằng số bất biến, bảng tra cứu không thay đổi sau khởi tạo hoặc cấu hình đã được parse và đóng băng thường ít rủi ro hơn trạng thái mutable. Cần phân biệt **global immutable data** với **global mutable state**.

## 4. Vì sao biến toàn cục tạo phụ thuộc ẩn?

Khi dữ liệu được truyền qua tham số hoặc constructor, chữ ký thành phần cho biết nó cần gì. Khi dữ liệu nằm trong biến toàn cục, phụ thuộc không hiện ra trong API.

Điều đó gây ra một số hệ quả:

1. **Khó hiểu luồng dữ liệu:** muốn biết kết quả hàm, người đọc phải tìm mọi nơi có thể ghi biến toàn cục.
2. **Khó kiểm thử độc lập:** test có thể phụ thuộc trạng thái còn lại từ test trước hoặc cần reset module cache.
3. **Khó chạy song song:** hai request hoặc hai test có thể ghi cùng một giá trị và ảnh hưởng lẫn nhau.
4. **Khó thay thế triển khai:** module phụ thuộc trực tiếp vào cách truy cập global store, thay vì một hợp đồng có thể thay thế.
5. **Khó phân quyền:** nhiều phần mã có thể sửa dữ liệu mà không đi qua nơi bảo vệ bất biến.
6. **Khó mở rộng:** khi chuyển từ một tiến trình sang nhiều worker hoặc nhiều instance, mỗi bản sao có thể giữ một giá trị khác nhau.

Ví dụ, biến `currentUserId` có vẻ hoạt động trong một ứng dụng chỉ phục vụ một người dùng tại một thời điểm. Trong server xử lý nhiều request đồng thời, giá trị này có thể bị ghi đè giữa hai request. Phạm vi toàn cục của tiến trình không tương đương với phạm vi của một request.

## 5. Nhận diện singleton có trạng thái

Singleton là một mẫu thiết kế giới hạn việc tạo instance trong một phạm vi nhất định và cung cấp cách truy cập instance đó. Singleton có trạng thái là singleton lưu dữ liệu có thể thay đổi trong suốt vòng đời của instance.

Ví dụ:

```ts
class ShoppingCartStore {
  private static instance: ShoppingCartStore | undefined;
  private readonly carts = new Map<string, Cart>();

  private constructor() {}

  static getInstance(): ShoppingCartStore {
    if (!ShoppingCartStore.instance) {
      ShoppingCartStore.instance = new ShoppingCartStore();
    }
    return ShoppingCartStore.instance;
  }

  getCart(userId: string): Cart {
    return this.carts.get(userId) ?? Cart.empty();
  }

  saveCart(userId: string, cart: Cart): void {
    this.carts.set(userId, cart);
  }
}
```

Mọi caller lấy cùng instance trong phạm vi runtime của class này. `Map` được giữ trong instance và có thể thay đổi, do đó các caller chia sẻ trạng thái giỏ hàng. Vòng đời của dữ liệu gắn với vòng đời singleton; nếu không có chính sách xóa, dữ liệu có thể tồn tại lâu hơn dự kiến.

### 5.1. Singleton có trạng thái và singleton không có trạng thái

Không nên kết luận mọi singleton đều gây hại. Một object không có trạng thái mutable, như bộ chuyển đổi đơn vị thuần túy hoặc một serializer bất biến, có thể được chia sẻ an toàn nếu các dependency nội bộ của nó cũng an toàn cho cách sử dụng đồng thời.

| Đặc điểm | Singleton không có trạng thái mutable | Singleton có trạng thái mutable |
| --- | --- | --- |
| Dữ liệu instance | Chỉ cấu hình bất biến hoặc không giữ dữ liệu thay đổi | Có field, map, list, counter hoặc session thay đổi |
| Phụ thuộc giữa caller | Thấp hơn nếu phương thức thuần và dependency an toàn | Caller có thể quan sát thay đổi của caller khác |
| Kiểm thử | Thường dễ dùng chung | Có thể cần reset hoặc cô lập trạng thái |
| Đồng thời | Thường đơn giản hơn, vẫn cần xem dependency | Cần xác định race condition và đồng bộ |
| Vòng đời | Thường phù hợp với vòng đời ứng dụng | Có thể quá dài so với request/user cần dữ liệu |

Một DI container đăng ký service ở scope singleton không tự động làm service sai. Cần kiểm tra service có giữ dữ liệu theo request hoặc người dùng trong field mutable hay không. Service singleton stateless thường có thể dùng chung; service singleton chứa `currentUser`, `currentTenant` hoặc dữ liệu tạm của request là dấu hiệu đáng lo.

### 5.2. Singleton không có nghĩa là duy nhất trên toàn hệ thống

Phạm vi “một instance” phụ thuộc cách triển khai:

- Một instance trong một DI container.
- Một instance trong một classloader hoặc runtime.
- Một instance trong một tiến trình.
- Một instance trong một worker hoặc serverless execution environment.

Nếu ứng dụng chạy nhiều process hoặc nhiều máy, mỗi process có thể có singleton riêng. Vì vậy, singleton trong bộ nhớ không tự tạo ra trạng thái dùng chung nhất quán cho toàn cụm. Nếu cần trạng thái bền vững và dùng chung giữa các instance, phải dùng kho dữ liệu hoặc một dịch vụ sở hữu trạng thái.

## 6. Nhận diện bộ nhớ dùng chung

Bộ nhớ dùng chung (shared memory) theo nghĩa hẹp là vùng nhớ mà nhiều luồng hoặc tiến trình có thể truy cập. Trong thiết kế ứng dụng, thuật ngữ shared state còn được dùng rộng hơn cho dữ liệu được nhiều thành phần truy cập qua một store chung như cache, database hoặc key-value service.

### 6.1. Trong cùng một tiến trình

Trong ứng dụng đa luồng, nhiều thread có thể tham chiếu cùng một object trong heap. Nếu một thread thay đổi field trong khi thread khác đọc hoặc ghi, cần có quy tắc đồng bộ phù hợp. Một reference được truyền qua nhiều module cũng có thể khiến các module cùng thay đổi object.

```java
public final class InventoryCache {
    private final Map<String, Integer> quantities = new HashMap<>();

    public void add(String sku, int quantity) {
        quantities.merge(sku, quantity, Integer::sum);
    }

    public int quantityOf(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

Nếu nhiều thread gọi `add` đồng thời trên cùng instance, `HashMap` không tự bảo đảm an toàn luồng. Kết quả có thể sai hoặc cấu trúc nội bộ bị hỏng. Có thể dùng cơ chế đồng bộ, collection phù hợp hoặc thiết kế một chủ sở hữu tuần tự hóa các thao tác, tùy yêu cầu.

### 6.2. Giữa nhiều tiến trình hoặc máy chủ

Các process riêng biệt thường không trực tiếp đọc cùng heap thông thường. Tuy nhiên, chúng có thể cùng đọc và ghi một nguồn trạng thái bên ngoài:

- Redis hoặc một key-value store.
- Cơ sở dữ liệu quan hệ hoặc NoSQL.
- File dùng chung hoặc volume mạng.
- Distributed cache.
- Object store hoặc một service chuyên sở hữu state.

Những nơi này tạo ra shared state ở mức kiến trúc. Cần xác định cách phối hợp cập nhật, transaction, locking, versioning, consistency và xử lý khi kết nối bị gián đoạn.

Message broker thường chia sẻ luồng thông điệp hoặc sự kiện giữa producer và consumer; nó là cơ chế truyền và lưu giữ thông điệp theo chính sách của broker, không mặc nhiên là một vùng dữ liệu nghiệp vụ mutable mà mọi consumer cùng sửa. Nếu dùng message passing, mỗi consumer nên xử lý thông điệp theo hợp đồng và cập nhật state do mình sở hữu.

```mermaid
flowchart LR
    A[API instance A] --> S[(Shared data store)]
    B[Worker instance B] --> S
    C[Background job C] --> S
    S --> D[Shared mutable records]
```

Việc dùng một database chung không đồng nghĩa mọi module nên được quyền truy cập mọi bảng. Ranh giới vẫn cần quy định module nào sở hữu dữ liệu, ai được phép ghi và hợp đồng nào cho phép đọc hoặc cập nhật.

## 7. Race condition và lost update

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác đồng thời xen kẽ. Một lỗi phổ biến là lost update: hai tác vụ cùng đọc một giá trị cũ, tính kết quả riêng và ghi lại; một lần ghi có thể ghi đè kết quả của lần kia.

Ví dụ giả lập trong JavaScript:

```ts
let balance = 100;

async function debit(amount: number): Promise<void> {
  const observedBalance = balance;
  await simulateNetworkDelay();

  if (observedBalance < amount) {
    throw new Error("Insufficient funds");
  }

  balance = observedBalance - amount;
}
```

Nếu hai thao tác `debit(70)` chạy gần như đồng thời, cả hai có thể đọc `100` trước khi thao tác nào ghi kết quả. Cả hai đều thấy đủ tiền và ghi `30`. Hệ thống đã chấp nhận hai lần trừ dù số dư cuối chỉ giảm một lần. Đây là lỗi logic do chuỗi đọc–kiểm tra–ghi không nguyên tử.

JavaScript chạy một callback tại một thời điểm trong event loop thông thường, nhưng điều đó không loại bỏ race condition giữa các tác vụ bất đồng bộ. Hai tác vụ có thể xen kẽ tại `await`. Với đa luồng, các thao tác đọc và ghi còn có thể thực sự chạy song song.

### 7.1. Cách bảo vệ cập nhật

Giải pháp phải đặt ở nơi sở hữu dữ liệu và phù hợp với phạm vi đồng thời:

- **Atomic operation:** thực hiện điều kiện và cập nhật trong một thao tác nguyên tử.
- **Transaction/row lock:** khóa bản ghi hoặc phạm vi dữ liệu trong transaction khi cần bảo vệ bất biến nhiều bước.
- **Optimistic concurrency:** cập nhật có điều kiện theo version; nếu version đã thay đổi thì đọc lại và xử lý xung đột.
- **Mutex/lock:** đồng bộ các truy cập trong cùng tiến trình khi dùng chung object trong bộ nhớ.
- **Single-writer/message queue:** đưa thao tác qua một chủ sở hữu xử lý tuần tự theo khóa nghiệp vụ.

Ví dụ, database có thể trừ số dư có điều kiện trong một câu lệnh:

```sql
UPDATE account
SET balance = balance - :amount,
    version = version + 1
WHERE account_id = :account_id
  AND balance >= :amount;
```

Ứng dụng kiểm tra số dòng được cập nhật. Nếu không có dòng nào, số dư có thể không đủ hoặc bản ghi không tồn tại; cần xác định phản hồi phù hợp. Câu lệnh minh họa thao tác có điều kiện nguyên tử trong database, nhưng một nghiệp vụ thực tế có thể cần transaction bao quanh nhiều bản ghi và kiểm tra thêm quyền truy cập.

Không nên thêm lock ở mọi nơi theo phản xạ. Lock có chi phí, có thể gây deadlock hoặc giảm throughput. Trước hết hãy xác định bất biến cần bảo vệ, nơi sở hữu nó và mức đồng bộ tối thiểu cần thiết.

## 8. Trạng thái theo request bị rò qua singleton

Một lỗi phổ biến trong web server là lưu dữ liệu của request hiện tại vào field của một service dùng chung.

```ts
class RequestContext {
  currentUserId: string | null = null;
}

const requestContext = new RequestContext();

async function handleRequest(request: Request): Promise<Response> {
  requestContext.currentUserId = request.user.id;
  await loadAccountData();
  return buildResponse(requestContext.currentUserId);
}
```

Nếu hai request chạy đồng thời, request thứ hai có thể ghi đè `currentUserId` của request thứ nhất trong lúc request thứ nhất đang chờ I/O. Response hoặc truy vấn tiếp theo có thể dùng nhầm danh tính. Đây còn có thể là lỗi phân tách dữ liệu giữa người dùng hoặc tenant.

Giải pháp tốt hơn là truyền context tường minh qua luồng xử lý hoặc dùng request-scoped dependency được framework quản lý đúng cách:

```ts
type RequestContext = {
  userId: string;
  tenantId: string;
  correlationId: string;
};

async function handleRequest(
  request: Request,
  context: RequestContext,
): Promise<Response> {
  const account = await loadAccountData(context.userId, context.tenantId);
  return buildResponse(account, context.correlationId);
}
```

Phụ thuộc theo request hiện rõ trong tham số. Nếu dùng AsyncLocalStorage, thread-local hoặc cơ chế context propagation của framework, cần hiểu cách context được gắn và khôi phục qua callback bất đồng bộ, worker hoặc message consumer. Không nên giả định một biến global có thể đại diện chính xác cho request hiện tại.

## 9. Phân biệt các scope của trạng thái

Một cách nhận diện rủi ro là xác định dữ liệu cần sống trong bao lâu và ai được phép nhìn thấy nó.

| Scope | Ví dụ | Câu hỏi thiết kế |
| --- | --- | --- |
| Immutable/shared constant | Mã tiền tệ, bảng quy đổi bất biến | Có thật sự không bị sửa sau khởi tạo không? |
| Request-scoped | User ID, tenant ID, correlation ID | Có được tạo riêng cho mỗi request và truyền đúng qua async flow không? |
| Session/user-scoped | Giỏ hàng, tùy chọn người dùng | Ai sở hữu, khi nào hết hạn, có cách ly người dùng không? |
| Process-scoped | Connection pool, cache cục bộ | Có an toàn luồng, có giới hạn dung lượng và chính sách làm mới không? |
| Shared durable state | Số dư, tồn kho, đơn hàng trong database | Ai là chủ sở hữu, transaction và concurrency control là gì? |
| Derived/cache state | Kết quả tính toán có thể tạo lại | Cache stale được xử lý thế nào, nguồn dữ liệu chuẩn ở đâu? |

Một dữ liệu có thể có nhiều bản sao ở nhiều scope. Ví dụ, số dư chuẩn nằm trong database, còn cache process-local giữ bản sao để đọc nhanh. Khi đó phải có quy tắc làm mới hoặc invalidation và xác định rõ bản sao nào là nguồn có thẩm quyền.

## 10. Phân biệt chia sẻ cấu hình với chia sẻ trạng thái nghiệp vụ

Không phải mọi object dùng chung đều có cùng mức rủi ro. Cấu hình sau khi nạp có thể được chuyển thành object bất biến và chia sẻ an toàn. Connection pool được thiết kế để nhiều request dùng chung qua API có kiểm soát. Ngược lại, object chứa giỏ hàng hoặc user hiện tại không nên được chia sẻ ngoài scope tương ứng.

| Loại dữ liệu | Cách chia sẻ thường phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| Cấu hình đã nạp | Một object immutable theo vòng đời ứng dụng | Reload có nguyên tử không, caller có thể sửa không |
| Connection pool | Singleton/process-scoped service chuyên trách | Thread safety, giới hạn kết nối, shutdown |
| Cache | Cache service có API và chính sách rõ | Eviction, TTL, stale data, key isolation, concurrent fill |
| Request context | Request-scoped object hoặc tham số tường minh | Không rò sang request khác |
| Nghiệp vụ có tính quyết định | Module/service sở hữu state và API cập nhật | Transaction, authorization, audit, consistency |

Connection pool dùng chung là ví dụ của trạng thái nội bộ có thể chấp nhận nếu thư viện bảo đảm thread-safe và người dùng không truy cập trực tiếp connection đang được request khác sử dụng. Singleton stateless hoặc resource manager không có nghĩa mọi dữ liệu ứng dụng nên được đặt trong singleton.

## 11. Cách giảm phụ thuộc vào shared mutable state

### 11.1. Làm rõ quyền sở hữu

Chọn một module hoặc service làm chủ dữ liệu và các bất biến liên quan. Module khác yêu cầu hành vi qua API hoặc nhận một bản sao/read model được công bố, thay vì tự sửa cấu trúc nội bộ.

Ví dụ, `InventoryService.reserve(sku, quantity)` có thể sở hữu quy tắc giữ hàng. Caller không trực tiếp tăng giảm `inventoryMap[sku]`. Module sở hữu dữ liệu chịu trách nhiệm kiểm tra tồn kho, chống cập nhật cạnh tranh và phát kết quả theo hợp đồng.

### 11.2. Truyền phụ thuộc tường minh

Thay biến toàn cục bằng tham số hoặc constructor injection. Phụ thuộc xuất hiện trong chữ ký, dễ thay bằng fake và dễ xác định scope.

```ts
interface Clock {
  now(): Date;
}

class ExpirationPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAt: Date): boolean {
    return this.clock.now() >= expiresAt;
  }
}
```

`ExpirationPolicy` không đọc đồng hồ toàn cục. Test có thể cung cấp một fake clock với thời gian cố định. Đây là ví dụ của dependency inversion và injection, đồng thời giảm phụ thuộc ẩn.

### 11.3. Ưu tiên dữ liệu bất biến khi có thể

Nếu nhiều thành phần chỉ cần đọc cùng dữ liệu, cung cấp immutable value hoặc snapshot thay vì reference mutable. Một thành phần không thể sửa dữ liệu mà thành phần khác đang dựa vào nếu object thực sự bất biến hoặc chỉ cung cấp quyền đọc.

Trong TypeScript, `Readonly<T>` và `ReadonlyArray<T>` hỗ trợ ràng buộc ở mức kiểu, nhưng không tự đóng băng object tại runtime. Nếu cần bảo vệ runtime, hãy tạo bản sao bất biến, dùng cấu trúc dữ liệu phù hợp hoặc `Object.freeze` với hiểu biết rằng freeze nông không tự đóng băng toàn bộ object graph lồng nhau.

### 11.4. Thu hẹp scope và vòng đời

Đặt dữ liệu ở scope ngắn nhất đáp ứng yêu cầu. Trạng thái tạm của request nên được tạo riêng theo request; dữ liệu của người dùng nên được khóa theo user/tenant; dữ liệu dùng chung giữa các process cần store có hợp đồng và cơ chế nhất quán.

### 11.5. Giao tiếp qua message hoặc thao tác nguyên tử

Khi nhiều thành phần cần phối hợp, có thể để một owner xử lý lệnh, hoặc phát event sau khi thay đổi đã commit. Message passing giảm việc nhiều module cùng truy cập trực tiếp một object mutable. Tuy nhiên, message broker không tự bảo đảm nghiệp vụ đúng; cần quy tắc duplicate, ordering, idempotency và eventual consistency.

## 12. Refactor biến toàn cục thành phụ thuộc rõ ràng

Giả sử một hàm tạo hóa đơn đọc `currentUserId` toàn cục. Trước tiên, hãy xác định dữ liệu đó thực sự thuộc về request hay user. Sau đó, đưa nó vào đầu vào của use case:

```ts
type CreateInvoiceCommand = {
  orderId: string;
  actorId: string;
};

class InvoiceApplicationService {
  constructor(private readonly invoices: InvoiceRepository) {}

  async create(command: CreateInvoiceCommand): Promise<Invoice> {
    const invoice = Invoice.create(command.orderId, command.actorId);
    await this.invoices.save(invoice);
    return invoice;
  }
}
```

Controller hoặc message handler lấy actor từ nguồn xác thực đáng tin cậy và truyền vào command. Use case không tự đọc trạng thái toàn cục. Điều này làm rõ ai là tác nhân và giúp test cung cấp actor cụ thể.

Không nên tin `actorId` do client tùy ý gửi nếu đó là danh tính cần được xác thực. Việc truyền tường minh làm rõ luồng dữ liệu, còn adapter vẫn chịu trách nhiệm xác minh danh tính và quyền trước khi gọi use case.

## 13. Khi nào singleton có trạng thái là lựa chọn hợp lý?

Singleton có trạng thái không phải lúc nào cũng cần loại bỏ. Một số thành phần có trách nhiệm quản lý tài nguyên hoặc state dùng chung theo thiết kế:

- Connection pool quản lý tập kết nối đến database.
- Cache manager kiểm soát TTL, eviction và đồng bộ cache.
- Metrics registry thu thập bộ đếm và histogram ở phạm vi process.
- Feature flag client giữ snapshot cấu hình được cập nhật có kiểm soát.

Để chấp nhận singleton có trạng thái, cần xác định:

1. **Phạm vi instance:** một instance trong container, process hay cụm? Có bao nhiêu bản sao khi scale?
2. **Loại state:** state có mutable không, có chứa dữ liệu theo user/request không?
3. **Quyền sở hữu:** phương thức nào được phép thay đổi state, bất biến nào phải giữ?
4. **Đồng thời:** implementation có thread-safe hoặc an toàn với async interleaving không?
5. **Dung lượng và vòng đời:** state được giải phóng, hết hạn hoặc reload ra sao?
6. **Khả năng kiểm thử:** có thể reset, thay thế hoặc tạo instance cô lập trong test không?
7. **Khả năng mở rộng:** nhiều instance có cần đồng bộ qua store bên ngoài không?

Nếu service singleton giữ state theo request, nên tách phần state đó sang request scope hoặc truyền qua tham số. Nếu singleton quản lý một cache, hãy đóng gói cache sau API rõ ràng và không cho mọi module tự thao tác trên map nội bộ.

## 14. Kiểm thử và quan sát shared state

Shared state cần được kiểm thử cả hành vi đơn lẻ lẫn tương tác giữa nhiều caller.

### 14.1. Unit test với instance độc lập

Mỗi test nên tạo instance mới hoặc reset state qua API chuyên dụng nếu đối tượng có trạng thái. Không nên phụ thuộc vào thứ tự chạy test. Một test tạo dữ liệu không được làm test sau thất bại chỉ vì cùng dùng singleton hoặc module cache.

### 14.2. Kiểm thử đồng thời

Kiểm thử nhiều thao tác cùng cập nhật một state để phát hiện lost update, race condition và vi phạm bất biến. Ví dụ, chạy hai lệnh giữ cùng một đơn vị tồn kho; chỉ một lệnh được thành công nếu quy tắc không cho phép giữ vượt tồn.

Kiểm thử cần bao gồm các thứ tự xen kẽ quan trọng, timeout, retry và lỗi giữa chừng. Với database, xác nhận transaction và isolation behavior trong môi trường tích hợp phù hợp.

### 14.3. Kiểm thử cách ly request và tenant

Gửi nhiều request đồng thời với user/tenant khác nhau và xác nhận dữ liệu không rò chéo. Đặc biệt kiểm tra đường đi qua `await`, callback, background job và message consumer. Một biến context toàn cục có thể hoạt động trong test tuần tự nhưng thất bại khi tải thực tế.

### 14.4. Quan sát vận hành

Theo dõi cache hit/miss, kích thước cache, số lock contention, transaction conflict, retry, deadlock và lỗi version mismatch. Log nên có correlation ID và tenant/user context phù hợp nhưng không ghi secret hoặc dữ liệu cá nhân không cần thiết.

## 15. Những sai lầm thường gặp

**Coi singleton luôn xấu:** singleton stateless hoặc resource manager có hợp đồng an toàn có thể phù hợp. Hãy đánh giá state mutable, scope, đồng thời và quyền sở hữu.

**Coi singleton là duy nhất trên toàn cụm:** mỗi process có thể có instance riêng. Không dùng singleton trong bộ nhớ để thay thế kho trạng thái phân tán.

**Đưa mọi thứ vào service locator/global container:** việc ẩn container sau một API toàn cục vẫn tạo phụ thuộc ẩn và khiến scope khó nhận biết. Constructor injection làm rõ nhu cầu hơn.

**Chia sẻ reference mutable cho tiện:** nhiều module sửa cùng object khiến bất biến bị phân tán. Cung cấp API có quyền kiểm soát hoặc immutable snapshot.

**Dùng lock mà không xác định bất biến:** lock sai phạm vi có thể không ngăn lỗi hoặc gây deadlock. Xác định chuỗi đọc–kiểm tra–ghi cần nguyên tử và chọn cơ chế phù hợp.

**Dùng cache như nguồn dữ liệu chuẩn:** cache có thể stale, bị eviction hoặc khác nhau giữa instance. Phải xác định nguồn có thẩm quyền và chính sách invalidation.

**Lưu user hiện tại trong singleton:** dữ liệu theo request có thể bị request khác ghi đè. Dùng request scope hoặc truyền context tường minh.

**Chỉ kiểm thử tuần tự:** lỗi đồng thời, race và rò dữ liệu thường không xuất hiện khi test từng hàm riêng lẻ. Cần test concurrency và isolation ở ranh giới quan trọng.

## 16. Checklist nhận diện và đánh giá

Khi review một module, hãy tự hỏi:

- Có biến global, static mutable field hoặc module-level object được nhiều nơi ghi không?
- Có singleton nào giữ dữ liệu có thể thay đổi không? Instance có scope nào?
- State có thuộc request, user, tenant, process hay toàn hệ thống?
- Có thành phần nào đọc và sửa cùng dữ liệu mà không thông qua owner hoặc API rõ ràng không?
- Dữ liệu có bất biến hoặc có thể cung cấp snapshot chỉ đọc không?
- Các thao tác đọc–kiểm tra–ghi có cần transaction, atomic operation hoặc lock không?
- Khi scale thành nhiều process, các bản sao state có nhất quán không?
- Cache có nguồn dữ liệu chuẩn, TTL và invalidation policy rõ không?
- Test có phụ thuộc thứ tự hoặc trạng thái còn lại từ test trước không?
- Request đồng thời có thể làm lẫn user hoặc tenant context không?
- Có thể thay global dependency bằng constructor/parameter injection và fake trong test không?

## 17. Kết luận

Biến toàn cục, singleton có trạng thái và bộ nhớ dùng chung là những nơi cần xem xét khi tìm phụ thuộc ẩn. Chúng có thể làm nhiều thành phần cùng quan sát hoặc thay đổi dữ liệu mà không thể hiện rõ quan hệ cộng tác trong API. Rủi ro phụ thuộc vào khả năng thay đổi, phạm vi, vòng đời, số caller và cách đồng bộ.

Thiết kế liên kết lỏng cần xác định rõ owner của dữ liệu, giới hạn quyền truy cập, truyền phụ thuộc tường minh, ưu tiên state bất biến khi phù hợp và bảo vệ cập nhật đồng thời bằng cơ chế đúng với phạm vi lưu trữ. Khi shared state có hợp đồng và vòng đời rõ ràng, các module có thể cộng tác mà không phải biết mọi chi tiết nội bộ hoặc phụ thuộc vào thứ tự thực thi ngầm.
