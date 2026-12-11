# Tách trạng thái theo yêu cầu, phiên hoặc thành phần khi cần

Một ứng dụng thường có dữ liệu tồn tại trong những khoảng thời gian khác nhau. Có dữ liệu chỉ cần trong một lần xử lý, có dữ liệu gắn với phiên làm việc của người dùng, và có dữ liệu chỉ phục vụ một thành phần giao diện hoặc một module. Nếu gom tất cả vào biến toàn cục, singleton có trạng thái hoặc một kho dùng chung, các luồng xử lý có thể vô tình đọc và ghi dữ liệu của nhau.

Thiết kế liên kết lỏng cần chọn phạm vi sống (*lifetime/scope*) phù hợp cho từng loại trạng thái: theo yêu cầu (*request-scoped*), theo phiên (*session-scoped*) hoặc theo thành phần (*component-scoped*). Việc tách phạm vi giúp giới hạn nơi dữ liệu được nhìn thấy và thay đổi, giảm chia sẻ trạng thái có thể biến đổi, đồng thời làm rõ thành phần nào chịu trách nhiệm cho dữ liệu lâu dài.

Sau bài học, người học có thể phân loại trạng thái theo vòng đời, chọn phạm vi phù hợp, tránh dùng trạng thái singleton hoặc toàn cục cho dữ liệu riêng của từng yêu cầu/người dùng/thành phần, và kiểm thử tính cô lập cùng các ranh giới cộng tác.

## 1. Phạm vi trạng thái là gì?

Phạm vi trạng thái xác định **trạng thái tồn tại bao lâu, được ai truy cập và ai có quyền thay đổi**. Một số phạm vi thường gặp:

- **Theo yêu cầu:** dữ liệu chỉ có ý nghĩa trong một lần xử lý request hoặc một tác vụ cụ thể.
- **Theo phiên:** dữ liệu gắn với một phiên tương tác của người dùng, có thể kéo dài qua nhiều request.
- **Theo thành phần:** dữ liệu chỉ phục vụ một đối tượng, module hoặc thành phần giao diện trong vòng đời của nó.
- **Dùng chung ở cấp ứng dụng:** dữ liệu được nhiều yêu cầu hoặc thành phần truy cập, thường dành cho cấu hình bất biến, cache có kiểm soát hoặc trạng thái nghiệp vụ do một chủ sở hữu quản lý.
- **Lưu trữ lâu dài:** dữ liệu phải tồn tại qua nhiều phiên, lần chạy hoặc lần triển khai; nó cần một kho lưu trữ và chủ sở hữu nghiệp vụ rõ ràng.

Phạm vi không chỉ là nơi đặt biến. Nó là một quyết định kiến trúc về vòng đời, quyền truy cập, tính nhất quán và trách nhiệm cập nhật. Chọn phạm vi quá rộng khiến dữ liệu bị chia sẻ không cần thiết; chọn phạm vi quá hẹp có thể làm mất dữ liệu giữa các bước cần phối hợp hoặc tạo nhiều bản sao khó đồng bộ.

## 2. Vì sao cần tách trạng thái?

### 2.1. Tránh rò rỉ dữ liệu giữa các yêu cầu

Nếu một service dùng chung lưu `currentUserId` trong một trường có thể thay đổi, hai request chạy đồng thời có thể ghi đè giá trị của nhau. Kết quả xử lý có thể gắn nhầm người dùng, tenant hoặc quyền truy cập.

### 2.2. Giảm cạnh tranh và ghi đè

Trạng thái chỉ thuộc một yêu cầu hoặc một thành phần không cần chia sẻ với các luồng khác. Việc thu hẹp phạm vi giúp giảm số nơi có thể ghi, giảm nhu cầu khóa và làm rõ nơi cần đồng bộ.

### 2.3. Làm rõ vòng đời và trách nhiệm

Dữ liệu tạm thời có thể được giải phóng khi request kết thúc; dữ liệu phiên có thể hết hạn khi người dùng đăng xuất hoặc phiên hết thời gian; trạng thái giao diện có thể biến mất khi component bị tháo khỏi màn hình. Quy định vòng đời giúp tránh giữ dữ liệu quá lâu hoặc xóa quá sớm.

### 2.4. Hỗ trợ kiểm thử độc lập

Khi trạng thái được giới hạn trong một request hoặc component, kiểm thử có thể tạo một phạm vi mới cho mỗi trường hợp. Kiểm thử ít phụ thuộc vào thứ tự chạy và ít bị ảnh hưởng bởi dữ liệu còn sót từ trường hợp trước.

## 3. Trạng thái theo yêu cầu (request-scoped)

Request-scoped state tồn tại trong thời gian xử lý một yêu cầu cụ thể. Nó phù hợp với dữ liệu cần dùng xuyên suốt một request nhưng không nên được giữ lại cho request kế tiếp.

Ví dụ:

- Correlation ID hoặc trace ID để nối log và trace của một request.
- Ngôn ngữ, múi giờ hoặc tùy chọn định dạng được xác định cho request hiện tại.
- Thông tin xác thực đã được xác minh và phạm vi quyền được phép dùng trong lần xử lý đó.
- Một đối tượng gom kết quả hoặc dữ liệu trung gian chỉ phục vụ một use case.
- Cache ngắn hạn của dữ liệu đã đọc trong cùng một request để tránh truy vấn lặp.

Không nên lưu dữ liệu nghiệp vụ lâu dài, trạng thái giỏ hàng cần tiếp tục sau request hoặc kết quả cần được xử lý lại sau khi request kết thúc trong request scope. Khi request hoàn tất, phạm vi này nên được giải phóng.

### 3.1. Tránh lưu request hiện tại trong singleton có thể thay đổi

Ví dụ dưới đây nguy hiểm trong ứng dụng xử lý đồng thời:

```java
class RequestTracker {
    // Một instance được nhiều request dùng chung.
    private String currentUserId;

    void beginRequest(String userId) {
        currentUserId = userId;
    }

    void process() {
        // Có thể đọc userId của request khác.
        audit(currentUserId);
    }

    private void audit(String userId) {
        // Ghi audit...
    }
}
```

Nếu request A ghi `user-A`, rồi request B ghi `user-B` trước khi A gọi `process`, request A có thể ghi audit dưới danh tính của B. Lỗi phụ thuộc vào thời điểm thực thi nên khó tái hiện.

### 3.2. Truyền dữ liệu theo request một cách tường minh

Một cách rõ ràng hơn là tạo context bất biến cho từng request và truyền nó qua những thao tác cần sử dụng:

```java
record RequestContext(
    String requestId,
    String actorId,
    String tenantId,
    String locale
) {}

class OrderApplicationService {
    OrderResult createOrder(
        RequestContext context,
        CreateOrderCommand command
    ) {
        // Dùng context của chính request đang được xử lý.
        audit(context.actorId(), context.requestId());
        return createForTenant(context.tenantId(), command);
    }

    private void audit(String actorId, String requestId) {
        // Ghi audit...
    }

    private OrderResult createForTenant(
        String tenantId,
        CreateOrderCommand command
    ) {
        // Xử lý use case...
        return new OrderResult("created");
    }
}
```

Mỗi request có một `RequestContext` riêng. Service có thể là singleton không trạng thái vì dữ liệu theo request được truyền qua tham số thay vì lưu trong trường dùng chung. Context nên chứa những giá trị cần thiết và bất biến trong lần xử lý; không biến nó thành túi dữ liệu tùy tiện chứa mọi dependency hoặc mọi đối tượng của ứng dụng.

### 3.3. Cẩn trọng với ThreadLocal và xử lý bất đồng bộ

Một số framework cung cấp request context hoặc cơ chế lưu context theo thread. Cách này có thể tiện nhưng cần bảo đảm context được dọn sau request và được truyền đúng khi công việc chuyển sang thread khác, executor, coroutine hoặc message handler. ThreadLocal không tự động theo công việc bất đồng bộ; nếu dùng sai có thể gây mất context hoặc rò rỉ dữ liệu giữa các tác vụ tái sử dụng thread.

Với tác vụ nền hoặc xử lý bất đồng bộ, hãy truyền các giá trị cần thiết tường minh trong command/message hoặc dùng cơ chế context propagation được framework hỗ trợ và kiểm thử. Không giả định request ban đầu vẫn tồn tại sau khi phản hồi đã được gửi.

## 4. Trạng thái theo phiên (session-scoped)

Session-scoped state tồn tại qua nhiều request thuộc cùng một phiên tương tác. Nó phù hợp với thông tin ngắn hạn cần được duy trì khi người dùng điều hướng giữa các màn hình hoặc gửi nhiều request liên tiếp.

Ví dụ có thể gồm:

- Mã định danh giỏ hàng tạm thời hoặc các lựa chọn chưa được lưu thành đơn hàng.
- Ngôn ngữ hoặc tùy chọn giao diện của phiên.
- Trạng thái một quy trình nhiều bước, như bước hiện tại của biểu mẫu.
- Một tham chiếu ngắn hạn đến giao dịch đang thực hiện.

Session không nên trở thành nơi lưu toàn bộ hồ sơ người dùng, quyền truy cập có thẩm quyền hoặc trạng thái nghiệp vụ cần tồn tại lâu dài. Dữ liệu quan trọng cần được lưu bởi thành phần sở hữu và được kiểm tra lại ở mỗi thao tác phù hợp.

### 4.1. Chỉ lưu thông tin cần thiết

Ví dụ, session có thể giữ `cartId` thay vì giữ cả đồ thị entity giỏ hàng với nhiều quan hệ ORM. Khi cần đọc hoặc cập nhật giỏ, ứng dụng gửi yêu cầu đến `CartService` là chủ sở hữu trạng thái giỏ hàng.

```java
record UserSession(String sessionId, String cartId, String locale) {}

class CheckoutController {
    private final CartPort carts;

    CheckoutController(CartPort carts) {
        this.carts = carts;
    }

    CartSummary currentCart(UserSession session) {
        return carts.getSummary(session.cartId());
    }
}
```

Session giữ tham chiếu và tùy chọn cần thiết cho trải nghiệm; `CartPort` quản lý dữ liệu giỏ. Nếu giỏ cần tồn tại qua đăng xuất, đăng nhập trên thiết bị khác hoặc hết hạn session, dữ liệu giỏ phải có nơi lưu trữ lâu dài theo chính sách nghiệp vụ.

### 4.2. Quản lý hết hạn và đăng xuất

Session có vòng đời riêng. Hệ thống cần xác định thời gian không hoạt động tối đa, thời điểm hết hạn tuyệt đối, cách hủy session khi đăng xuất và cách xử lý dữ liệu còn dang dở. Nếu session được lưu ở nhiều instance ứng dụng, cần cơ chế lưu trữ hoặc chia sẻ phù hợp để request tiếp theo có thể tìm đúng phiên.

Không nên giả định session luôn ở bộ nhớ của một instance cụ thể. Load balancer có thể gửi request tiếp theo đến instance khác; triển khai phân tán cần session store hoặc cơ chế định tuyến và đồng bộ được thiết kế rõ ràng.

### 4.3. Cẩn trọng với cập nhật đồng thời trong cùng session

Một người dùng có thể mở nhiều tab hoặc gửi nhiều request đồng thời trong cùng session. Nếu hai request cùng sửa một đối tượng giỏ hàng được lưu trong session, vẫn có thể xảy ra mất cập nhật. Phạm vi session cô lập người dùng với session khác nhưng không tự tuần tự hóa mọi thao tác trong cùng session.

Với trạng thái quan trọng, hãy dùng version, optimistic locking, transaction hoặc thao tác cập nhật nguyên tử tại chủ sở hữu. Không dùng session scope như một cơ chế đồng bộ dữ liệu nghiệp vụ.

## 5. Trạng thái theo thành phần (component-scoped)

Component-scoped state thuộc vòng đời của một thành phần cụ thể. Khái niệm này có thể áp dụng ở giao diện người dùng, module ứng dụng hoặc một đối tượng xử lý có phạm vi riêng.

Trong giao diện, trạng thái chỉ cần cho một widget có thể đặt ngay trong component:

- Trạng thái đang mở/đóng của một menu.
- Giá trị đang nhập nhưng chưa lưu của một ô tìm kiếm.
- Tab đang được chọn trong một bảng điều khiển.
- Trạng thái hiển thị lỗi hoặc đang tải của một khu vực giao diện.
- Bộ lọc tạm thời chỉ ảnh hưởng đến một danh sách.

Ví dụ React:

```jsx
import { useState } from "react";

function SearchPanel() {
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);

  return (
    <section>
      <button onClick={() => setExpanded(value => !value)}>
        Bộ lọc
      </button>
      {expanded && (
        <input
          value={query}
          onChange={event => setQuery(event.target.value)}
          aria-label="Từ khóa tìm kiếm"
        />
      )}
    </section>
  );
}
```

`query` và `expanded` chỉ phục vụ `SearchPanel`. Một component khác không cần đọc hoặc thay đổi trực tiếp hai giá trị này. Khi component bị tháo khỏi giao diện, trạng thái cục bộ có thể được giải phóng.

Nếu trạng thái cần chia sẻ giữa nhiều component cùng một luồng giao diện, hãy nâng nó lên thành phần cha chung hoặc một store có phạm vi rõ ràng. Không nên đưa mọi trạng thái giao diện vào global store chỉ vì nhiều nơi có thể truy cập. Nếu một trạng thái cần tồn tại qua lần tải lại trang, thiết bị hoặc phiên, cần chọn nơi lưu trữ phù hợp thay vì dựa vào vòng đời component.

## 6. So sánh các phạm vi trạng thái

| Phạm vi | Vòng đời | Ví dụ phù hợp | Cần tránh |
|---|---|---|---|
| Theo yêu cầu | Một request hoặc tác vụ | Request ID, locale, actor context, dữ liệu trung gian | Lưu trạng thái cần dùng ở request sau |
| Theo phiên | Nhiều request trong một phiên | Cart ID tạm thời, bước biểu mẫu, tùy chọn phiên | Lưu toàn bộ trạng thái nghiệp vụ có thẩm quyền hoặc dữ liệu nhạy cảm không cần thiết |
| Theo thành phần | Vòng đời một component/module | Tab đang chọn, input chưa lưu, trạng thái loading | Dùng cho dữ liệu cần tồn tại sau khi component bị hủy |
| Dùng chung ứng dụng | Vòng đời ứng dụng hoặc cache | Cấu hình bất biến, cache có đồng bộ và chính sách hết hạn | Lưu thông tin người dùng hiện tại trong singleton mutable |
| Lưu trữ lâu dài | Qua nhiều request, phiên và lần chạy | Đơn hàng, tài khoản, giỏ hàng đã lưu | Chỉ giữ trong bộ nhớ request/session |

Hãy chọn phạm vi nhỏ nhất đáp ứng đúng vòng đời và nhu cầu chia sẻ. Nếu nhiều thành phần cần dữ liệu, hãy xác định chúng cần cùng một nguồn sự thật hay chỉ cần một bản sao đọc; điều đó quyết định có nên dùng API, event, read model hoặc cache.

## 7. Trạng thái dùng chung cấp ứng dụng: khi nào hợp lý?

Không phải mọi trạng thái dùng chung đều xấu. Một ứng dụng có thể cần:

- Cấu hình đã nạp và không thay đổi trong suốt vòng đời instance.
- Bảng tra cứu bất biến hoặc dữ liệu tham chiếu ít thay đổi.
- Cache có chủ sở hữu, khóa, chính sách hết hạn và cơ chế vô hiệu hóa rõ ràng.
- Pool kết nối hoặc tài nguyên dùng chung được thư viện quản lý an toàn.

Rủi ro xuất hiện khi trạng thái mutable dùng chung chứa dữ liệu riêng của từng request hoặc người dùng, hoặc khi nhiều thành phần có thể ghi mà không có quy tắc phối hợp. Nếu dùng cache chung cho dữ liệu nghiệp vụ, cần xác định cache chỉ là bản sao, ai được cập nhật, cách xử lý stale data và nguồn nào là nguồn sự thật.

Một singleton stateless có thể được nhiều request sử dụng an toàn nếu nó không giữ dữ liệu biến đổi riêng của request trong trường instance và các dependency của nó cũng đáp ứng yêu cầu đồng thời. Singleton không đồng nghĩa với trạng thái toàn cục an toàn; phải xem xét cả object graph mà nó giữ.

## 8. Phân biệt scope với quyền sở hữu dữ liệu

Scope trả lời câu hỏi dữ liệu tồn tại trong bao lâu và ai có thể nhìn thấy nó. **Quyền sở hữu** trả lời thành phần nào chịu trách nhiệm về ý nghĩa, quy tắc và cập nhật dữ liệu. Hai khái niệm liên quan nhưng không thay thế nhau.

Ví dụ, `UserSession` có thể giữ `cartId` theo session, nhưng `CartService` vẫn sở hữu nội dung và quy tắc của giỏ hàng. Một `RequestContext` có thể mang `tenantId`, nhưng request context không có quyền quyết định tenant nào được phép truy cập; điều đó cần được xác thực và kiểm tra quyền tại ranh giới nghiệp vụ.

Không xem việc đặt dữ liệu trong scope riêng là biện pháp phân quyền. Dữ liệu vẫn cần được kiểm tra danh tính, tenant, quyền truy cập và tính hợp lệ mỗi khi thực hiện thao tác có ảnh hưởng.

## 9. Tổ chức dependency theo scope

Dependency Injection container thường hỗ trợ nhiều scope, nhưng cần hiểu vòng đời của từng đối tượng:

- Một service singleton nên stateless hoặc chỉ giữ dependency an toàn khi dùng đồng thời.
- Một đối tượng request-scoped chỉ nên được truy cập trong request tương ứng; khi đưa vào singleton cần cơ chế proxy/provider phù hợp hoặc truyền context tường minh.
- Một đối tượng session-scoped cần được bảo vệ trước request đồng thời trong cùng session và có chính sách hết hạn.
- Một component-scoped store cần được tạo và giải phóng cùng component sở hữu nó.

Không tiêm một đối tượng có vòng đời ngắn vào một đối tượng có vòng đời dài theo cách khiến tham chiếu sống lâu hơn phạm vi hợp lệ. Ví dụ, singleton giữ trực tiếp request object có thể tiếp tục tham chiếu dữ liệu request sau khi request đã kết thúc. Hãy dùng factory/provider, proxy theo framework hoặc truyền tham số ở điểm gọi, rồi kiểm thử vòng đời thực tế.

Dependency Inversion vẫn áp dụng ở đây: consumer phụ thuộc vào abstraction của năng lực cần dùng. Dependency Injection chọn implementation và scope phù hợp. Tuy nhiên, scope của dependency cần tương thích với vòng đời consumer; abstraction không tự giải quyết vấn đề lifetime.

## 10. Cách di chuyển trạng thái khỏi biến toàn cục hoặc singleton mutable

Khi phát hiện trạng thái đang được giữ quá rộng, có thể refactor theo các bước:

1. **Xác định dữ liệu và vòng đời thật.** Ghi rõ dữ liệu thuộc request, session, component, ứng dụng hay cần lưu lâu dài.
2. **Tìm mọi nơi đọc và ghi.** Xác định consumer, writer, luồng bất đồng bộ và nơi dữ liệu được khởi tạo hoặc xóa.
3. **Chọn chủ sở hữu.** Xác định module hoặc service chịu trách nhiệm cho quy tắc và nguồn sự thật.
4. **Tạo phạm vi riêng.** Dùng context theo request, session store hoặc state cục bộ của component tùy vòng đời.
5. **Truyền dữ liệu qua hợp đồng rõ ràng.** Dùng tham số, command, query hoặc port thay vì truy cập biến toàn cục.
6. **Giữ dữ liệu lâu dài ở kho của chủ sở hữu.** Không dựa vào bộ nhớ tạm nếu dữ liệu phải tồn tại qua request, phiên hoặc lần khởi động.
7. **Xử lý đồng thời và hết hạn.** Bổ sung transaction, version, khóa, idempotency hoặc chính sách expiration khi cần.
8. **Loại bỏ đường truy cập cũ.** Chỉ xóa trạng thái toàn cục sau khi consumer đã chuyển đổi và kiểm thử xác nhận.

Không nên tách trạng thái chỉ để tạo thêm lớp hoặc store. Nếu hai giá trị luôn có cùng chủ sở hữu, vòng đời và quy tắc nhất quán, giữ chúng cùng nhau có thể hợp lý. Hãy tách khi vòng đời, quyền truy cập, lý do thay đổi hoặc mức độ chia sẻ khác nhau.

## 11. Kiểm thử tính cô lập và vòng đời

Các kiểm thử cần chứng minh dữ liệu của phạm vi này không rò sang phạm vi khác và được giải phóng đúng lúc.

1. **Kiểm thử cô lập request:** chạy hai request với actor/tenant khác nhau đồng thời và xác nhận mỗi kết quả, log và dữ liệu audit dùng đúng context.
2. **Kiểm thử request cleanup:** xác nhận context hoặc tài nguyên theo request được dọn sau khi request kết thúc, kể cả khi xử lý lỗi.
3. **Kiểm thử session lifecycle:** xác nhận dữ liệu được giữ qua các request trong cùng session, tách biệt giữa hai session và bị xóa/expire theo chính sách.
4. **Kiểm thử request đồng thời trong một session:** xác minh cập nhật giỏ hoặc quy trình nhiều bước không bị mất dữ liệu khi người dùng mở nhiều tab.
5. **Kiểm thử component lifecycle:** xác nhận trạng thái cục bộ không rò sang instance component khác và hành vi khi component unmount/remount phù hợp với yêu cầu.
6. **Kiểm thử singleton thread safety:** gửi nhiều lời gọi đồng thời tới service dùng chung và xác nhận không có dữ liệu request bị giữ trong trường instance.
7. **Kiểm thử context propagation:** xác minh actor, tenant hoặc trace context được truyền đúng qua executor, message hoặc tác vụ bất đồng bộ.

Unit test thường không đủ để kiểm tra session store phân tán, thread reuse hoặc concurrency ở database. Những hành vi đó cần integration test hoặc kiểm thử trên môi trường có cấu hình tương đương production.

## 12. Những lỗi thường gặp khi chọn scope

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Lưu `currentUser` trong singleton mutable | Request đồng thời có thể dùng nhầm danh tính | Truyền request context hoặc dùng scope request đúng cách |
| Lưu toàn bộ entity trong session | Session phình to, gắn với ORM và khó đồng bộ | Giữ ID/tham chiếu cần thiết; dữ liệu nghiệp vụ do owner lưu |
| Dùng global store cho mọi trạng thái UI | Các component phụ thuộc lẫn nhau và khó kiểm thử | Đặt state tại component hoặc parent chung phù hợp |
| Dùng request scope cho dữ liệu cần qua nhiều request | Dữ liệu biến mất sau request | Dùng session hoặc kho lưu trữ lâu dài theo yêu cầu |
| Cho rằng session loại bỏ race condition | Nhiều tab vẫn có thể cập nhật cùng session đồng thời | Dùng version, transaction hoặc đồng bộ tại owner |
| Dùng ThreadLocal cho tác vụ bất đồng bộ mà không truyền context | Mất context hoặc rò dữ liệu giữa thread tái sử dụng | Truyền context tường minh hoặc dùng propagation đã kiểm thử |
| Nhầm scope riêng với phân quyền | Người dùng có thể truy cập dữ liệu ngoài phạm vi được phép | Kiểm tra authorization và tenant tại mỗi ranh giới |

## 13. Checklist tự đánh giá

- Dữ liệu cần tồn tại trong một request, một session, một component hay lâu dài?
- Ai là chủ sở hữu nghiệp vụ và nguồn sự thật của dữ liệu?
- Có biến toàn cục hoặc singleton mutable nào đang giữ dữ liệu riêng của request/người dùng không?
- Những thành phần nào thực sự cần đọc hoặc thay đổi dữ liệu?
- Request context có được truyền đúng qua xử lý bất đồng bộ không?
- Session có chính sách hết hạn, đăng xuất và lưu trữ phân tán rõ ràng không?
- Component state có được đặt ở phạm vi nhỏ nhất phù hợp không?
- Đã xử lý request đồng thời, cập nhật lặp và tính nhất quán chưa?
- Kiểm thử có xác minh cô lập, cleanup, expiration và context propagation không?

Nếu trạng thái bị truy cập từ nhiều nơi, hãy xác định liệu các nơi đó cần cùng một nguồn sự thật hay chỉ cần một bản sao đọc. Chọn scope theo vòng đời, chọn owner theo trách nhiệm nghiệp vụ và công bố hợp đồng phù hợp cho từng nhu cầu.

## Kết luận

Tách trạng thái theo request, session hoặc component giúp giới hạn vòng đời và phạm vi truy cập theo đúng nhu cầu. Request scope phù hợp với context và dữ liệu tạm thời của một lần xử lý; session scope phù hợp với một số thông tin ngắn hạn qua nhiều request; component scope phù hợp với trạng thái cục bộ của một phần giao diện hoặc module. Dữ liệu nghiệp vụ cần tồn tại lâu dài vẫn phải thuộc một chủ sở hữu và kho lưu trữ rõ ràng. Kết hợp scope phù hợp với hợp đồng tường minh, Dependency Injection, kiểm soát đồng thời và kiểm thử ranh giới giúp giảm chia sẻ trạng thái không cần thiết và cải thiện khả năng bảo trì.
