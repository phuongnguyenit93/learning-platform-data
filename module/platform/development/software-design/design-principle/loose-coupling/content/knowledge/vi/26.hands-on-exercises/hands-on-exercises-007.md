# Thay trạng thái toàn cục bằng quyền sở hữu tường minh

Trạng thái có thể thay đổi (mutable state) cần có một chủ sở hữu rõ ràng: thành phần nào được phép tạo, đọc, cập nhật và kết thúc vòng đời của nó? Khi trạng thái được đặt trong biến static, singleton dùng chung hoặc một context toàn cục, nhiều thành phần có thể đọc và ghi mà không thể hiện quyền sở hữu trong API. Lỗi thường chỉ xuất hiện khi hai request chạy đồng thời, một test để lại dữ liệu cho test sau, hoặc một thay đổi nhỏ làm ảnh hưởng nhiều luồng nghiệp vụ.

Bài thực hành này bắt đầu với một giỏ thanh toán được lưu trong static Map. Nhiều service có thể sửa giỏ bằng cách truy cập trực tiếp vào map. Ta sẽ lần lượt xác định vòng đời của trạng thái, chuyển dữ liệu vào aggregate có trách nhiệm rõ, đưa việc lưu trữ qua repository port, truyền định danh phiên một cách tường minh và kiểm thử các ranh giới.

Mục tiêu không phải loại bỏ mọi biến static. Hằng số bất biến và hàm thuần có thể dùng chung an toàn. Điều cần thay đổi là trạng thái nghiệp vụ có thể biến đổi nhưng chưa có owner hoặc đang bị chia sẻ ngoài ý muốn.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Nhận diện mutable global state và các đường đọc/ghi không có kiểm soát.
- Phân biệt dữ liệu bất biến dùng chung với trạng thái nghiệp vụ cần ownership.
- Xác định owner và vòng đời của một trạng thái theo request, phiên nghiệp vụ hoặc aggregate.
- Đóng gói bất biến trong aggregate thay vì để nhiều service sửa field tùy ý.
- Dùng repository port và dependency injection để cô lập cơ chế lưu trữ.
- Truyền định danh hoặc context cần thiết qua API một cách rõ ràng.
- Viết test chứng minh hai phiên độc lập, test không rò rỉ trạng thái và xử lý cập nhật đồng thời.

## 2. Bối cảnh: giỏ thanh toán dùng trạng thái toàn cục

Một ứng dụng checkout ban đầu chạy trên một tiến trình. Nhóm phát triển lưu các giỏ đang mở trong một map static:

~~~java
public final class GlobalCartStore {
    private static final Map<String, List<CartLine>> CARTS =
            new HashMap<>();

    private GlobalCartStore() {}

    public static List<CartLine> get(String customerId) {
        return CARTS.computeIfAbsent(
                customerId,
                ignored -> new ArrayList<>()
        );
    }
}
~~~

Các service dùng trực tiếp map:

~~~java
public final class CartService {
    public void add(
            String customerId,
            ProductId productId,
            int quantity
    ) {
        List<CartLine> lines = GlobalCartStore.get(customerId);
        lines.add(new CartLine(productId, quantity));
    }
}
~~~

Một service khác cũng truy cập trực tiếp:

~~~java
public final class CheckoutService {
    public CheckoutResult checkout(String customerId) {
        List<CartLine> lines = GlobalCartStore.get(customerId);
        // Tính tiền, tạo đơn và xóa giỏ
        ...
    }
}
~~~

Code có vẻ đơn giản nhưng trạng thái đang có nhiều vấn đề:

- Bất kỳ class nào cũng có thể lấy danh sách mutable và thêm, xóa hoặc sửa dòng.
- Không có một điểm duy nhất bảo vệ quy tắc số lượng, giá hoặc trạng thái giỏ.
- HashMap và ArrayList không an toàn khi nhiều request cập nhật cùng lúc.
- Test có thể để lại giỏ từ lần chạy trước.
- Không rõ giỏ thuộc customer, tenant, thiết bị hay phiên checkout nào.
- Ứng dụng chạy nhiều instance sẽ có nhiều bản map khác nhau.
- Xóa giỏ và tạo đơn có thể không nguyên tử; request retry có thể xử lý cùng giỏ nhiều lần.

Vấn đề cốt lõi không chỉ là dùng static. Trạng thái nghiệp vụ có thể thay đổi đang bị chia sẻ mà không có owner chịu trách nhiệm bảo vệ các chuyển đổi hợp lệ.

## 3. Bước 1 — Tìm trạng thái và mọi nơi đang truy cập

Trước khi refactor, lập danh sách:

| Câu hỏi | Điều cần xác định |
| --- | --- |
| Dữ liệu nào có thể thay đổi? | Danh sách dòng giỏ, số lượng, mã giảm giá, trạng thái |
| Ai tạo trạng thái? | Request đầu tiên, thao tác thêm sản phẩm hay checkout |
| Ai đọc trạng thái? | Cart API, pricing, checkout, support |
| Ai cập nhật trạng thái? | Cart service, promotion service, checkout |
| Ai kết thúc vòng đời? | Checkout thành công, hủy giỏ, hết hạn |
| Trạng thái sống bao lâu? | Một request, một phiên checkout hay đến khi hoàn tất |
| Có thể có truy cập đồng thời? | Nhiều tab, retry, mobile và web cùng lúc |
| Cần lưu bền vững không? | Có cần giữ giỏ sau restart hoặc trên nhiều instance |

Tìm mọi điểm truy cập bằng code search cho tên field, getter, setter và các phương thức static. Không chỉ tìm nơi tạo map; hãy tìm cả nơi giữ reference tới collection và nơi sửa phần tử bên trong.

Vẽ luồng đọc/ghi:

~~~mermaid
flowchart TD
    A[Cart API] --> G[GlobalCartStore]
    B[Checkout API] --> G
    C[Promotion Service] --> G
    D[Support Tool] --> G
    G --> S[Shared mutable cart list]
    S --> A
    S --> B
    S --> C
    S --> D
~~~

Sơ đồ cho thấy nhiều thành phần có thể thay đổi cùng một dữ liệu. Chưa có một aggregate hoặc service nào kiểm soát mọi chuyển đổi.

### Bài tập 1

Trong codebase mẫu hoặc một module bạn đang làm:

1. Tìm ít nhất một mutable static field hoặc singleton giữ collection mutable.
2. Liệt kê tất cả nơi đọc và ghi nó.
3. Ghi lại các quy tắc nghiệp vụ đang được thực hiện rải rác ở các caller.
4. Xác định vòng đời mong muốn và điều kiện kết thúc.
5. Ghi một tình huống có thể gây race condition hoặc test pollution.

**Đầu ra:** một bảng ownership hiện tại và một sơ đồ dependency/read-write ngắn.

## 4. Bước 2 — Xác định ai thực sự sở hữu trạng thái

Một trạng thái nên thuộc thành phần có trách nhiệm duy trì tính nhất quán của nó. Với giỏ thanh toán, có thể xác định:

- Một CheckoutDraft đại diện cho một phiên giỏ cụ thể.
- CheckoutDraft kiểm soát việc thêm dòng, đổi số lượng và áp dụng lựa chọn hợp lệ.
- CheckoutDraftRepository chịu trách nhiệm tìm và lưu draft.
- CartApplicationService điều phối use case và gọi repository.
- API adapter xác thực người gọi, lấy định danh phiên và gọi application service.

Không nên dùng customer ID làm khóa nếu một customer có thể có nhiều giỏ độc lập, chẳng hạn nhiều đơn nháp hoặc nhiều thiết bị. Hãy chọn định danh phản ánh đúng identity và lifecycle, ví dụ CheckoutId. Nếu tenant hoặc account là một phần của ranh giới bảo mật, việc kiểm tra quyền truy cập phải gắn với thao tác tải draft.

~~~mermaid
flowchart TB
    API[Cart API adapter]
    APP[CartApplicationService]
    PORT[CheckoutDraftRepository port]
    AGG[CheckoutDraft aggregate]
    DB[Repository adapter / database]
    API --> APP
    APP --> PORT
    PORT --> DB
    DB --> AGG
    APP --> AGG
~~~

Quyền sở hữu được thể hiện theo trách nhiệm:

| Thành phần | Trách nhiệm |
| --- | --- |
| CheckoutDraft | Bảo vệ trạng thái và bất biến của một phiên |
| CartApplicationService | Điều phối use case, kiểm tra quyền và lưu thay đổi |
| CheckoutDraftRepository | Tải/lưu aggregate theo identity |
| API adapter | Chuyển request thành command và trả response |
| Database adapter | Ánh xạ aggregate sang storage và xử lý version/transaction |

## 5. Bước 3 — Đóng gói trạng thái trong aggregate

Thay vì trả danh sách mutable ra ngoài, aggregate giữ collection riêng và chỉ cung cấp hành vi có ý nghĩa:

~~~java
public final class CheckoutDraft {
    private final CheckoutId id;
    private final CustomerId customerId;
    private final List<CartLine> lines = new ArrayList<>();
    private DraftStatus status = DraftStatus.OPEN;
    private OrderId orderId;

    public CheckoutDraft(
            CheckoutId id,
            CustomerId customerId
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public void add(ProductId productId, int quantity) {
        ensureOpen();
        if (quantity <= 0) {
            throw new InvalidQuantityException(quantity);
        }
        lines.add(new CartLine(productId, quantity));
    }

    public void remove(ProductId productId) {
        ensureOpen();
        lines.removeIf(line -> line.productId().equals(productId));
    }

    public List<CartLine> lines() {
        return List.copyOf(lines);
    }

    public DraftStatus status() {
        return status;
    }

    public CheckoutId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public void submit(OrderId orderId) {
        ensureOpen();
        if (lines.isEmpty()) {
            throw new EmptyDraftException(id);
        }
        this.orderId = Objects.requireNonNull(orderId);
        this.status = DraftStatus.SUBMITTED;
    }

    public void close() {
        ensureOpen();
        this.status = DraftStatus.CLOSED;
    }

    private void ensureOpen() {
        if (status != DraftStatus.OPEN) {
            throw new DraftAlreadyClosedException(id);
        }
    }
}
~~~

Các điểm quan trọng:

- Collection mutable là private.
- Caller không nhận reference có thể sửa collection.
- Mọi thay đổi đi qua method có tên theo nghiệp vụ.
- Aggregate tự kiểm tra trạng thái trước khi cho phép cập nhật.
- lines() trả bản sao không thể sửa, tránh rò rỉ ownership.

Trong sản phẩm thực tế, CartLine cũng nên là value object bất biến. Nếu cần tăng số lượng cho sản phẩm đã có, hãy định nghĩa rõ increaseQuantity hoặc changeQuantity và kiểm tra giới hạn. Không cho caller sửa trực tiếp field của line.

### Bài tập 2

Chuyển danh sách giỏ thành trạng thái private trong CheckoutDraft.

1. Xóa getter trả collection mutable.
2. Thêm method cho từng hành động nghiệp vụ.
3. Đảm bảo trạng thái đã checkout không thể bị sửa.
4. Thêm kiểm tra quantity hợp lệ.
5. Trả snapshot bất biến cho query hoặc response mapping.

**Đầu ra:** aggregate không cho code bên ngoài sửa trực tiếp collection và có test cho các bất biến cơ bản.

## 6. Bước 4 — Khai báo repository port

Trạng thái giỏ cần tồn tại lâu hơn một request và có thể được truy cập từ nhiều instance. Không nên giữ nó trong một static map của process. Đưa việc lưu trữ sau một port:

~~~java
public interface CheckoutDraftRepository {
    Optional<CheckoutDraft> findById(CheckoutId id);

    void save(CheckoutDraft draft);

    void delete(CheckoutId id);
}
~~~

Application service phụ thuộc vào hợp đồng này:

~~~java
public final class CartApplicationService {
    private final CheckoutDraftRepository drafts;

    public CartApplicationService(CheckoutDraftRepository drafts) {
        this.drafts = Objects.requireNonNull(drafts);
    }

    public void addItem(
            CheckoutId checkoutId,
            CustomerId customerId,
            ProductId productId,
            int quantity
    ) {
        CheckoutDraft draft = drafts.findById(checkoutId)
                .orElseThrow(() -> new DraftNotFoundException(checkoutId));

        ensureOwner(draft, customerId);
        draft.add(productId, quantity);
        drafts.save(draft);
    }

    private void ensureOwner(
            CheckoutDraft draft,
            CustomerId customerId
    ) {
        if (!draft.customerId().equals(customerId)) {
            throw new DraftAccessDeniedException(draft.id());
        }
    }
}
~~~

Ví dụ này giả định aggregate cung cấp customerId() để kiểm tra ownership. Có thể đặt chính sách authorization ở application layer hoặc một policy riêng tùy kiến trúc, nhưng kiểm tra quyền phải xảy ra trước khi trả hoặc thay đổi dữ liệu. Không nên tin customerId do client tự gửi mà không xác thực nó với principal đã đăng nhập.

Repository adapter có thể dùng database, document store hoặc một implementation in-memory cho test. Application service không cần biết loại storage.

Repository nên trả về một aggregate được tải cho thao tác hiện tại, không giữ một instance mutable dùng chung cho nhiều request. Với ORM, cần hiểu persistence context và transaction scope để tránh vô tình chia sẻ entity giữa các luồng. Với in-memory adapter, chỉ dùng instance riêng cho test hoặc có cơ chế đồng bộ và versioning được định nghĩa rõ; đừng biến nó thành cache static toàn cục.

## 7. Bước 5 — Truyền identity tường minh qua API

Global state thường che giấu một câu hỏi: caller đang thao tác trên trạng thái của ai hoặc phiên nào? Hãy đưa identity vào command:

~~~java
public record AddCartItemCommand(
        CheckoutId checkoutId,
        ProductId productId,
        int quantity
) {}
~~~

Principal được lấy từ security boundary:

~~~java
@RestController
public final class CartController {
    private final CartApplicationService carts;

    public CartController(CartApplicationService carts) {
        this.carts = carts;
    }

    @PostMapping("/checkouts/{checkoutId}/items")
    public void addItem(
            @PathVariable CheckoutId checkoutId,
            @RequestBody AddItemRequest request,
            Authentication authentication
    ) {
        CustomerId customerId = customerIdOf(authentication);
        carts.addItem(
                checkoutId,
                customerId,
                request.productId(),
                request.quantity()
        );
    }
}
~~~

Controller là adapter cụ thể nên có thể biết HTTP và Spring Security. Application service nhận các kiểu định danh nội bộ và port, không nhận HttpServletRequest, SecurityContextHolder hoặc ApplicationContext.

Không dùng ThreadLocal hoặc static current-user field để truyền identity xuyên qua code nghiệp vụ. Cách đó có thể gây nhầm lẫn khi dùng thread pool, async execution hoặc reactive pipeline. Truyền identity hoặc một context hẹp qua lời gọi làm dependency và ownership dễ nhìn thấy hơn.

## 8. Bước 6 — Ghép implementation tại composition root

Application service nhận repository qua constructor. Composition root hoặc framework wiring chọn adapter:

~~~java
@Configuration
class CartConfiguration {
    @Bean
    CartApplicationService cartApplicationService(
            CheckoutDraftRepository drafts
    ) {
        return new CartApplicationService(drafts);
    }
}
~~~

Adapter database được đăng ký riêng:

~~~java
@Repository
public final class JpaCheckoutDraftRepository
        implements CheckoutDraftRepository {
    // Ánh xạ aggregate sang entity và lưu qua JPA.
}
~~~

Container chỉ làm nhiệm vụ tạo object graph. Nó không được truyền vào CheckoutDraft hoặc CartApplicationService để các lớp tự tìm bean.

Đối với test, có thể truyền repository in-memory trực tiếp. Đối với production, wiring cung cấp adapter database. State ownership thuộc aggregate và repository, còn container chỉ sở hữu quá trình khởi tạo dependency.

## 9. Bước 7 — Bảo vệ cập nhật đồng thời

Loại bỏ static map không tự giải quyết mọi race condition. Nếu hai request tải cùng một draft, mỗi request sửa một bản riêng rồi save, cập nhật sau có thể ghi đè cập nhật trước.

Ví dụ:

1. Request A đọc version 4.
2. Request B đọc version 4.
3. A thêm sản phẩm X và lưu version 5.
4. B thêm sản phẩm Y trên bản version 4 và ghi đè version 5.
5. Sản phẩm X có thể bị mất.

Nếu trạng thái được lưu trong database, có thể dùng optimistic locking:

~~~java
@Entity
class CheckoutDraftEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    // Các field persistence
}
~~~

Khi hai transaction cập nhật cùng version, một transaction có thể nhận optimistic lock conflict. Application cần quyết định trả lỗi retryable, tải lại và áp dụng lại command, hoặc yêu cầu caller thử lại. Không tự retry mù quáng nếu command có side effect ngoài database.

Các phương án khác tùy yêu cầu:

- Transaction với row lock khi cần tuần tự hóa cập nhật.
- Atomic update cho một phép biến đổi đơn giản.
- Partition theo CheckoutId để cùng một phiên được xử lý tuần tự.
- Idempotency key để request retry không tạo tác động lặp.

Chọn cơ chế theo invariant và tải thực tế. ConcurrentHashMap chỉ bảo vệ một số thao tác trên map; nó không tự bảo vệ chuỗi đọc-sửa-ghi của aggregate hay tính nhất quán giữa nhiều instance.

## 10. Bước 8 — Viết test chứng minh ownership

Test cần chứng minh trạng thái thuộc từng draft riêng và không bị lộ reference mutable.

~~~java
@Test
void twoCheckoutDraftsDoNotShareLines() {
    CheckoutDraft first = new CheckoutDraft(
            CheckoutId.random(),
            CustomerId.of("customer-1")
    );
    CheckoutDraft second = new CheckoutDraft(
            CheckoutId.random(),
            CustomerId.of("customer-2")
    );

    first.add(ProductId.of("book"), 1);

    assertEquals(1, first.lines().size());
    assertTrue(second.lines().isEmpty());
}
~~~

Test snapshot:

~~~java
@Test
void returnedLinesCannotMutateDraftState() {
    CheckoutDraft draft = anOpenDraft();
    draft.add(ProductId.of("book"), 1);

    List<CartLine> snapshot = draft.lines();

    assertThrows(
            UnsupportedOperationException.class,
            () -> snapshot.clear()
    );
    assertEquals(1, draft.lines().size());
}
~~~

Test bất biến:

~~~java
@Test
void closedDraftCannotBeChanged() {
    CheckoutDraft draft = anOpenDraft();
    draft.close();

    assertThrows(
            DraftAlreadyClosedException.class,
            () -> draft.add(ProductId.of("book"), 1)
    );
}
~~~

Các test này chạy độc lập, không cần reset static map hoặc thứ tự test cụ thể. Nếu test vẫn cần dọn global state trước/sau, có thể còn một đường truy cập toàn cục chưa được loại bỏ.

## 11. Bước 9 — Test repository và application boundary

Dùng fake repository để kiểm tra use case:

~~~java
final class InMemoryCheckoutDraftRepository
        implements CheckoutDraftRepository {
    private final Map<CheckoutId, CheckoutDraft> data = new HashMap<>();

    @Override
    public Optional<CheckoutDraft> findById(CheckoutId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(CheckoutDraft draft) {
        data.put(draft.id(), draft);
    }

    @Override
    public void delete(CheckoutId id) {
        data.remove(id);
    }
}
~~~

Ví dụ này phù hợp cho test đơn luồng. Nếu fake được dùng trong test song song, cần tạo instance riêng cho từng test hoặc dùng cấu trúc dữ liệu và đồng bộ hóa phù hợp. Không biến fake thành một singleton static dùng chung.

Test use case:

~~~java
@Test
void addingItemChangesOnlyTheOwnedDraft() {
    var repository = new InMemoryCheckoutDraftRepository();
    var draft = anOpenDraftFor(CustomerId.of("customer-1"));
    repository.save(draft);
    var service = new CartApplicationService(repository);

    service.addItem(
            draft.id(),
            CustomerId.of("customer-1"),
            ProductId.of("book"),
            2
    );

    assertEquals(2, draft.lines().get(0).quantity());
}
~~~

Thêm test từ chối truy cập draft của customer khác. Test này bảo vệ ownership dữ liệu và quyền truy cập, không chỉ kiểm tra kết quả thêm dòng.

## 12. Bước 10 — Kiểm tra test isolation và chạy song song

Một test isolation tốt phải vượt qua dù chạy trước hay sau test khác. Hãy:

- Tạo aggregate mới trong mỗi test.
- Tạo repository fake mới trong mỗi test.
- Không giữ mutable fixture ở field static.
- Không phụ thuộc thứ tự test.
- Chạy suite với parallel execution nếu build hỗ trợ.
- Kiểm tra dữ liệu test không rò sang test khác.

Ví dụ một bài test phát hiện trạng thái còn sót:

~~~java
@Test
void freshRepositoryStartsWithoutDrafts() {
    var repository = new InMemoryCheckoutDraftRepository();

    assertTrue(repository.findById(CheckoutId.of("unknown")).isEmpty());
}
~~~

Nếu repository được chia sẻ qua singleton giữa test, test này có thể thất bại tùy thứ tự chạy. Việc tạo repository riêng làm lifecycle của fixture tường minh.

Với database integration test, dùng transaction rollback hoặc schema/database riêng theo test. Nhưng đừng dựa vào rollback nếu code thực hiện side effect ngoài transaction như gửi event hoặc gọi provider; các side effect đó cần fake hoặc test boundary riêng.

## 13. Bước 11 — Quy định vòng đời và dọn trạng thái

Quyền sở hữu bao gồm cả việc kết thúc vòng đời. Một draft có thể:

- Được tạo khi customer bắt đầu checkout.
- Được cập nhật trong khi trạng thái còn OPEN.
- Chuyển sang SUBMITTED khi tạo đơn thành công.
- Chuyển sang EXPIRED sau thời gian không hoạt động.
- Bị hủy theo yêu cầu của customer hoặc chính sách hệ thống.

Không nên xóa dữ liệu chỉ vì một service khác nghĩ rằng nó không còn cần. Hãy định nghĩa transition trong aggregate hoặc use case có ownership. Nếu cần lưu lịch sử, có thể chuyển sang trạng thái terminal thay vì xóa vật lý ngay.

Ví dụ:

~~~java
public void submit(OrderId orderId) {
    ensureOpen();
    if (lines.isEmpty()) {
        throw new EmptyDraftException(id);
    }
    this.status = DraftStatus.SUBMITTED;
    this.orderId = Objects.requireNonNull(orderId);
}
~~~

Đoạn submit() ở đây minh họa transition bên trong aggregate; trong ví dụ class ở phần trước, field orderId và method submit/close cùng thuộc CheckoutDraft. Trong thực tế, tạo order và chuyển draft sang SUBMITTED cần transaction hoặc workflow bảo đảm không để một nửa thao tác thành công. Nếu qua nhiều hệ thống, dùng idempotency và trạng thái workflow rõ thay vì dựa vào một biến toàn cục.

## 14. Bài thực hành mở rộng: thay global current tenant

Một anti-pattern khác là lưu tenant hiện tại trong static field:

~~~java
public final class CurrentTenant {
    public static String id;
}
~~~

Mỗi request gán tenant trước khi xử lý. Hai request đồng thời có thể ghi đè giá trị của nhau, khiến query dùng sai tenant.

Thay bằng một value object bất biến:

~~~java
public record TenantContext(TenantId tenantId) {}
~~~

Truyền nó qua ranh giới cần áp dụng tenant:

~~~java
public interface TenantOrderQuery {
    List<OrderSummary> findForTenant(
            TenantContext tenant,
            OrderFilter filter
    );
}
~~~

Context chỉ chứa tenant identity, không phải container có repository hoặc service. Adapter phải xác minh tenant từ principal đã được xác thực và dùng tenant condition trong query. Không tin tenant ID do client gửi mà chưa được authorize.

### Bài tập 3

Tìm một CurrentUser, CurrentTenant, CurrentRequest, CurrentTransaction hoặc GlobalSettings mutable trong codebase.

1. Xác định ai ghi giá trị và ai đọc nó.
2. Xác định các execution path có thể chạy đồng thời hoặc async.
3. Thay bằng immutable context truyền tường minh hoặc dependency có scope phù hợp.
4. Viết test chứng minh hai request với hai tenant/user không nhìn thấy dữ liệu của nhau.
5. Kiểm tra log, trace và error path không vô tình dùng context cũ.

**Đầu ra:** một thay đổi code và test bảo vệ isolation.

## 15. Những cách sửa chưa đủ

Một số thay đổi có thể làm code trông an toàn hơn nhưng chưa giải quyết ownership:

| Cách sửa | Vì sao chưa đủ | Hướng xử lý |
| --- | --- | --- |
| Đổi HashMap thành ConcurrentHashMap | Không bảo vệ invariant của aggregate hoặc read-modify-write | Encapsulation và transaction/versioning |
| Thêm synchronized quanh static map | Vẫn giữ global ownership và có thể khóa toàn hệ thống | Chọn owner theo lifecycle và persistence phù hợp |
| Reset map trong BeforeEach | Test phụ thuộc vào cơ chế dọn state toàn cục | Fixture/repository riêng mỗi test |
| Đổi static thành singleton bean | Nhiều request vẫn chia sẻ cùng mutable state | Singleton chỉ giữ dependency stateless; state thuộc aggregate |
| Đưa map vào ApplicationContext | Chỉ chuyển vị trí global state | Repository có contract và storage lifecycle rõ |
| Dùng ThreadLocal cho current user | Không an toàn qua async/reactive boundary nếu không quản lý đúng | Truyền context tường minh hoặc security abstraction |
| Copy collection nhưng không kiểm tra invariant | Caller vẫn có thể tạo trạng thái nghiệp vụ sai qua API khác | Aggregate methods kiểm tra transition |

## 16. Tiêu chí hoàn thành bài thực hành

Một refactor đạt yêu cầu khi:

- Không còn đường đọc/ghi mutable global state cho giỏ checkout.
- Mỗi draft có identity và owner xác định.
- Aggregate giữ collection private và bảo vệ các transition.
- Caller chỉ nhận snapshot hoặc query model, không nhận mutable reference.
- Application service nhận repository port qua constructor.
- API lấy customer/tenant identity từ nguồn đã xác thực và truyền tường minh.
- Storage adapter hỗ trợ lifecycle cần thiết và xử lý cập nhật đồng thời.
- Test chứng minh hai draft độc lập và test không phụ thuộc thứ tự.
- Test kiểm tra quyền truy cập, trạng thái terminal và retry/idempotency theo yêu cầu.
- Không cần reset global state để test suite chạy ổn định.

### Bài tập tổng hợp

Thực hiện refactor trong một module nhỏ:

1. Chọn một mutable global state có ít nhất hai consumer.
2. Viết sơ đồ read/write và mô tả lifecycle hiện tại.
3. Xác định aggregate hoặc owner mới.
4. Đóng gói state và chuyển các mutation thành method có ý nghĩa.
5. Định nghĩa port cho persistence hoặc resource nếu state phải sống qua request.
6. Truyền identity/context cần thiết qua API.
7. Wiring implementation ở composition root.
8. Viết unit test, application test và integration/contract test phù hợp.
9. Chạy test isolation và concurrency liên quan.
10. Ghi lại consumer nào được giảm phụ thuộc và cách thay đổi tiếp theo sẽ được giới hạn.

### Câu hỏi tự đánh giá

1. Trạng thái đang refactor thuộc về request, session, aggregate hay ứng dụng?
2. Ai có quyền thay đổi trạng thái và ai chỉ được đọc?
3. Bất biến nào cần được bảo vệ tại một điểm?
4. Vì sao một collection thread-safe vẫn có thể làm mất cập nhật?
5. Khi nào context object là dữ liệu hợp lệ và khi nào nó trở thành service locator?
6. Test nào chứng minh hai phiên độc lập?
7. Khi chạy nhiều instance ứng dụng, trạng thái được lưu và đồng bộ ở đâu?
8. Khi request retry sau timeout, làm sao tránh tạo đơn hoặc thu tiền hai lần?

## 17. Kết luận

Thay trạng thái toàn cục bằng quyền sở hữu tường minh bắt đầu từ việc xác định dữ liệu thuộc về ai, sống trong bao lâu và được thay đổi qua những hành vi nào. Aggregate bảo vệ invariant; repository port quản lý việc lưu trữ; application service điều phối; adapter lấy identity và context từ ranh giới đã xác thực; composition root ghép implementation.

Khi ownership được thể hiện trong cấu trúc code, các thành phần không còn tùy ý sửa cùng một trạng thái. Test có thể tạo fixture độc lập, request có thể chạy song song với isolation rõ, và thay đổi ở storage hoặc runtime ít lan sang logic nghiệp vụ. Đổi static thành singleton hay collection concurrent chỉ thay đổi cơ chế lưu giữ; quyền sở hữu và vòng đời mới là điều cần thiết kế rõ ràng.
