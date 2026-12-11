# Kiểm soát cache chung và các giả định về thời hạn dữ liệu

Cache giúp giảm thời gian truy cập và tải cho cơ sở dữ liệu hoặc dịch vụ bên ngoài bằng cách lưu tạm những kết quả có thể dùng lại. Khi nhiều thành phần cùng đọc một cache, cache trở thành một dạng **trạng thái dùng chung**. Các thành phần bắt đầu phụ thuộc vào cách đặt khóa, thời hạn dữ liệu, quy tắc làm mới và cơ chế vô hiệu hóa. Nếu những quy ước đó không được định nghĩa rõ, một thay đổi ở nơi ghi cache có thể khiến nơi đọc nhận dữ liệu cũ, dữ liệu sai phạm vi hoặc dữ liệu không còn đúng với nghiệp vụ.

Trong thiết kế liên kết lỏng, cache cần được xem là một ranh giới cộng tác có hợp đồng. Hợp đồng phải mô tả dữ liệu được lưu, khóa có ý nghĩa gì, dữ liệu được xem là còn hiệu lực trong bao lâu, khi nào phải làm mới và hệ thống xử lý thế nào khi cache không khả dụng. Thời hạn sống (*time to live*, TTL) là một chính sách kỹ thuật giúp giới hạn thời gian lưu giữ; nó không tự bảo đảm dữ liệu luôn mới hoặc mọi thành phần nhìn thấy cùng một giá trị.

Bài học này trình bày cách quản lý cache chung, làm rõ các giả định về độ mới của dữ liệu và giảm phụ thuộc ẩn giữa những thành phần cùng sử dụng cache.

## 1. Cache chung tạo ra một hợp đồng trạng thái

Giả sử dịch vụ sản phẩm, dịch vụ giỏ hàng và trang tìm kiếm cùng đọc thông tin giá từ một cache. Dịch vụ sản phẩm ghi dữ liệu, các dịch vụ khác đọc theo khóa:

```text
product:SKU-01 -> {
  "name": "Keyboard",
  "price": 49.00,
  "currency": "USD"
}
```

Nếu mỗi bên tự hiểu khóa hoặc thời hạn theo cách riêng, các vấn đề dễ xuất hiện:

- Dịch vụ ghi dùng khóa `product:SKU-01`, trong khi dịch vụ đọc dùng `products:SKU-01`.
- Một bên cho rằng giá trong cache có hiệu lực trong một phút, bên khác lại cho rằng dữ liệu được cập nhật ngay khi giá thay đổi.
- Dịch vụ đọc giữ bản sao cục bộ lâu hơn TTL của cache chung.
- Một phiên bản ứng dụng ghi cấu trúc mới, nhưng phiên bản cũ vẫn phân tích theo cấu trúc trước đó.
- Dữ liệu của tenant hoặc người dùng này vô tình được dùng cho tenant hoặc người dùng khác do khóa thiếu phạm vi.

Cache vì vậy không chỉ là một tối ưu hiệu năng. Khi nhiều thành phần dựa vào nó, những quy ước về dữ liệu và vòng đời trở thành hợp đồng giữa các thành phần.

```mermaid
flowchart LR
    P[Product Service] -->|Ghi / vô hiệu hóa| C[(Shared Cache)]
    O[Order Service] -->|Đọc theo hợp đồng| C
    S[Search Service] -->|Đọc theo hợp đồng| C
    DB[(Database)] --> P
    DB --> O
```

Sơ đồ chỉ mô tả quan hệ khái quát. Mỗi thành phần nên biết thao tác cache mà nó cần thông qua một abstraction phù hợp, thay vì phụ thuộc trực tiếp vào cấu trúc nội bộ của một dịch vụ khác hoặc tự diễn giải dữ liệu tùy ý.

## 2. TTL có ý nghĩa gì và không bảo đảm điều gì?

TTL là khoảng thời gian một mục cache được phép tồn tại theo chính sách hết hạn. Ví dụ, TTL 60 giây thường có nghĩa mục cache được xem là hết hạn sau khoảng thời gian đó kể từ mốc mà cache sử dụng để tính tuổi của mục.

Tuy nhiên, cần định nghĩa rõ TTL được tính từ thời điểm nào và chính sách hết hạn cụ thể là gì:

- **Expire after write:** hết hạn sau một khoảng thời gian kể từ lần ghi hoặc thay thế gần nhất.
- **Expire after access:** thời hạn được kéo dài khi mục được đọc; mục thường xuyên được truy cập có thể tồn tại lâu hơn.
- **Refresh after write:** sau một khoảng thời gian, hệ thống cho phép hoặc kích hoạt làm mới trong khi có thể tiếp tục trả dữ liệu cũ.
- **Stale-while-revalidate:** dữ liệu cũ được trả tạm trong khi một tiến trình làm mới dữ liệu mới.

Các chính sách này có hành vi khác nhau. Khi nói "cache có TTL 5 phút", cần chỉ rõ đó là hết hạn sau khi ghi, hết hạn sau lần truy cập hay làm mới sau 5 phút.

TTL cũng không đồng nghĩa với cam kết dữ liệu mới nhất. Một mục có thể hết hạn ở cache nhưng client vẫn đang giữ bản sao trong bộ nhớ. Một node có thể chưa nhận được thông báo vô hiệu hóa. Một request đang chạy có thể đọc dữ liệu cũ trước khi TTL kết thúc rồi tiếp tục sử dụng kết quả đó sau khi cache đã hết hạn.

Vì vậy, hãy phân biệt:

- **Thời hạn lưu cache:** mục cache được giữ hoặc được xem là hợp lệ trong bao lâu.
- **Độ trễ cập nhật tối đa được chấp nhận:** nghiệp vụ chấp nhận dữ liệu có thể cũ bao lâu.
- **Thời điểm nguồn dữ liệu thay đổi:** khi dữ liệu chuẩn được commit.
- **Thời điểm thay đổi được quan sát:** khi các cache và consumer nhìn thấy dữ liệu mới.

TTL chỉ là một phần của chính sách độ mới. Nếu nghiệp vụ yêu cầu dữ liệu phải mới ngay sau một thao tác, cần cơ chế đồng bộ hoặc xác minh bổ sung thay vì chỉ tăng hoặc giảm TTL.

## 3. Xác định nguồn dữ liệu có thẩm quyền

Cache thường là bản sao của dữ liệu từ một nguồn có thẩm quyền (*source of truth*), chẳng hạn cơ sở dữ liệu nghiệp vụ hoặc hệ thống sở hữu dữ liệu. Hợp đồng cần nói rõ bên nào được quyền thay đổi dữ liệu gốc và bên nào chỉ được đọc bản sao.

Ví dụ:

- Product Service sở hữu giá và thông tin sản phẩm.
- Search Service giữ chỉ mục phục vụ tìm kiếm.
- Order Service sở hữu đơn hàng và tổng tiền đã được chốt tại thời điểm đặt hàng.
- Shared Cache chỉ giữ dữ liệu được sao chép để tăng tốc truy cập.

Không nên để nhiều dịch vụ cùng ghi trực tiếp một mục cache như thể cache là cơ sở dữ liệu dùng chung. Nếu nhiều bên có thể cập nhật cùng một khóa, thứ tự ghi có thể quyết định giá trị cuối cùng và không còn rõ ai chịu trách nhiệm về tính đúng đắn.

Một nguyên tắc hữu ích là: **thành phần sở hữu dữ liệu chịu trách nhiệm về quy tắc cập nhật; cache cung cấp bản sao theo chính sách đã công bố**.

Với dữ liệu quan trọng như giá đã thanh toán, quyền truy cập hoặc số dư, không nên lấy một mục cache có thể cũ làm căn cứ duy nhất cho quyết định nghiệp vụ nhạy cảm. Hãy xác định mức nhất quán cần thiết và đọc từ nguồn có thẩm quyền hoặc xác minh lại khi thực hiện thao tác.

## 4. Chọn TTL theo yêu cầu nghiệp vụ

Không nên chọn TTL chỉ dựa trên một con số tiện dụng. Cần hiểu dữ liệu thay đổi thường xuyên đến đâu, hậu quả của việc đọc dữ liệu cũ và chi phí làm mới.

| Loại dữ liệu | Ví dụ chính sách | Lý do cần xem xét |
|---|---|---|
| Dữ liệu ít thay đổi | TTL dài hơn | Có thể giảm tải mà vẫn đáp ứng yêu cầu độ mới |
| Dữ liệu hiển thị thay đổi thường xuyên | TTL ngắn hoặc có invalidation | Hạn chế thời gian hiển thị thông tin cũ |
| Dữ liệu cá nhân hoặc theo quyền | Phạm vi khóa rõ, TTL phù hợp, invalidation khi quyền đổi | Tránh rò rỉ giữa người dùng và giữ quyền truy cập đúng |
| Dữ liệu dùng cho quyết định tài chính | Xác minh nguồn có thẩm quyền | Không dựa vào bản sao có thể cũ |
| Kết quả truy vấn tốn kém nhưng ít thay đổi | TTL hoặc refresh có kiểm soát | Cân bằng hiệu năng và độ mới |
| Kết quả "không tìm thấy" | Negative cache TTL ngắn | Tránh truy vấn lặp nhưng vẫn cho phép dữ liệu mới xuất hiện |

Ví dụ, tên và mô tả sản phẩm có thể chấp nhận cũ vài phút. Giá hiển thị có thể cần cập nhật nhanh hơn. Quyền truy cập bị thu hồi có thể cần invalidation gần như ngay lập tức. Một đơn hàng vừa được thanh toán không nên dựa vào bản sao trạng thái có độ trễ không được kiểm soát.

Hãy ghi rõ yêu cầu theo cách có thể kiểm tra, chẳng hạn: "Trang danh mục có thể hiển thị dữ liệu sản phẩm cũ tối đa 2 phút" hoặc "Sau khi quyền bị thu hồi, request tiếp theo phải kiểm tra quyền mới trước khi trả dữ liệu được bảo vệ". Các câu này có ý nghĩa nghiệp vụ rõ hơn một cấu hình TTL đơn lẻ.

## 5. Cache-aside và trách nhiệm làm mới

Một chiến lược phổ biến là **cache-aside**: ứng dụng đọc cache trước; nếu không có dữ liệu hợp lệ thì đọc nguồn có thẩm quyền, sau đó lưu kết quả vào cache.

```mermaid
sequenceDiagram
    participant Client
    participant Service
    participant Cache
    participant DB as Database
    Client->>Service: getProduct(id)
    Service->>Cache: get(key)
    alt Cache hit
        Cache-->>Service: cached value
    else Cache miss
        Cache-->>Service: absent
        Service->>DB: load product
        DB-->>Service: current product
        Service->>Cache: set(key, value, TTL)
    end
    Service-->>Client: product
```

Ví dụ code minh họa:

```java
interface ProductCache {
    Optional<ProductView> get(ProductId id);
    void put(ProductId id, ProductView product, Duration ttl);
    void evict(ProductId id);
}

class ProductQueryService {
    private final ProductRepository repository;
    private final ProductCache cache;
    private final Duration ttl;

    ProductQueryService(
            ProductRepository repository,
            ProductCache cache,
            Duration ttl) {
        this.repository = repository;
        this.cache = cache;
        this.ttl = ttl;
    }

    ProductView find(ProductId id) {
        Optional<ProductView> cached = cache.get(id);
        if (cached.isPresent()) {
            return cached.get();
        }

        Product product = repository.findById(id)
                .orElseThrow(ProductNotFoundException::new);

        ProductView view = ProductView.from(product);
        cache.put(id, view, ttl);
        return view;
    }
}
```

Ở đây, `ProductQueryService` phụ thuộc vào hợp đồng `ProductCache`, không cần biết cache dùng Redis, Caffeine hay một cơ chế khác. TTL được cấu hình và truyền vào thay vì rải các con số cố định trong nhiều nơi.

Hợp đồng `ProductCache` cần làm rõ thêm những điểm như cache miss, cache lỗi, serialization, giới hạn kích thước và ý nghĩa của TTL. Ví dụ rút gọn trên chưa xử lý mọi vấn đề đồng thời hoặc invalidation; ứng dụng cần bổ sung chính sách phù hợp.

## 6. Invalidation: khi dữ liệu gốc thay đổi

Hết hạn tự nhiên bằng TTL đôi khi không đủ. Nếu dữ liệu thay đổi, hệ thống có thể cần vô hiệu hóa mục cache ngay sau khi thay đổi được commit.

Một quy trình thường gặp:

1. Cập nhật dữ liệu trong cơ sở dữ liệu.
2. Commit giao dịch thành công.
3. Phát thông báo hoặc thực hiện invalidation cho khóa cache liên quan.
4. Các lần đọc tiếp theo tải dữ liệu mới từ nguồn có thẩm quyền.

Ví dụ:

```java
class ProductCommandService {
    private final ProductRepository repository;
    private final ProductCache cache;

    void changePrice(ProductId id, Money newPrice) {
        repository.updatePrice(id, newPrice);
        cache.evict(id);
    }
}
```

Đoạn code chỉ minh họa thứ tự mong muốn; nếu repository và cache là hai hệ thống độc lập, lỗi có thể xảy ra sau khi database commit nhưng trước khi invalidation thành công. Khi đó cache cũ vẫn tồn tại.

Không nên giả định thao tác ghi database và xóa cache tạo thành một giao dịch nguyên tử. Một số cách xử lý:

- **Retry invalidation:** ghi nhận thao tác cần xóa cache và thử lại khi lỗi.
- **Transactional outbox:** ghi sự kiện invalidation trong cùng giao dịch với thay đổi dữ liệu; một tiến trình riêng phát sự kiện sau commit.
- **TTL dự phòng:** giới hạn thời gian cache cũ có thể tồn tại nếu invalidation bị mất.
- **Versioned key:** dữ liệu mới dùng khóa có phiên bản mới để reader không tiếp tục dùng bản cũ.
- **Đọc xác minh:** với thao tác quan trọng, đọc lại nguồn có thẩm quyền trước khi quyết định.

Nếu thông báo invalidation được gửi trước khi database commit, reader có thể xóa cache, đọc lại dữ liệu cũ từ database rồi ghi dữ liệu cũ vào cache. Vì vậy, cần xác định rõ thời điểm phát sự kiện và cách ngăn việc nạp lại dữ liệu cũ.

## 7. Xử lý race condition khi cache được làm mới

Cache chung thường được nhiều request truy cập đồng thời. Một số tình huống cần chú ý:

### Nhiều request cùng cache miss

Khi một mục hết hạn, hàng trăm request có thể đồng thời truy vấn database và cùng ghi kết quả. Hiện tượng này thường được gọi là *cache stampede* hoặc *thundering herd*.

Có thể giảm tải bằng:

- Single-flight hoặc request coalescing: chỉ một request làm mới một khóa; các request khác chờ hoặc dùng dữ liệu cũ được cho phép.
- Distributed lock có thời hạn và cơ chế giải phóng an toàn khi cần phối hợp giữa nhiều node.
- TTL jitter: thêm độ lệch ngẫu nhiên nhỏ để nhiều khóa không hết hạn cùng thời điểm.
- Stale-while-revalidate: trả dữ liệu cũ trong giới hạn được nghiệp vụ cho phép, đồng thời làm mới nền.

Không phải dữ liệu nào cũng được phép trả stale. Với quyền truy cập, số dư hoặc trạng thái giao dịch, cần chính sách nghiêm ngặt hơn.

### Dữ liệu cũ ghi đè dữ liệu mới

Một request có thể bắt đầu tải dữ liệu cũ từ database. Trong lúc đó, một request khác cập nhật dữ liệu mới và xóa cache. Request đầu tiên hoàn tất muộn rồi ghi dữ liệu cũ trở lại cache.

Có thể giảm rủi ro bằng cách:

- Gắn phiên bản hoặc số thứ tự cập nhật vào dữ liệu.
- Chỉ cho phép ghi cache nếu phiên bản mới hơn phiên bản hiện tại.
- Dùng khóa có phiên bản và chuyển con trỏ sang phiên bản mới sau commit.
- Kiểm tra phiên bản nguồn trước khi ghi nếu chi phí phù hợp.
- Giới hạn thời gian của tác vụ làm mới và phối hợp với cơ chế invalidation.

Ví dụ, cache có thể lưu:

```json
{
  "version": 42,
  "value": {
    "price": 49.00,
    "currency": "USD"
  }
}
```

Nếu một request cố ghi phiên bản 41 sau khi phiên bản 42 đã tồn tại, thao tác ghi cần bị từ chối. Việc so sánh phiên bản phải được thực hiện nguyên tử tại nơi lưu cache; chỉ đọc rồi so sánh ở client không đủ bảo vệ trước ghi đồng thời.

## 8. Cache chung nhiều node và thông báo invalidation

Trong hệ thống chạy nhiều instance, mỗi instance có thể giữ cache cục bộ trong bộ nhớ, trong khi các instance khác cũng giữ bản sao của cùng dữ liệu. Nếu một instance cập nhật dữ liệu, những instance còn lại cần biết bản sao của chúng không còn hợp lệ.

Có một số mô hình:

| Mô hình | Cách hoạt động | Điều cần lưu ý |
|---|---|---|
| Cache phân tán dùng chung | Nhiều service hoặc node truy cập cùng một kho cache | Cần namespace, quyền truy cập, schema và chính sách TTL rõ |
| Cache cục bộ theo node | Mỗi instance giữ bản sao riêng | Cần invalidation broadcast hoặc TTL ngắn; có thể tồn tại độ lệch giữa node |
| Cache hai tầng | L1 cục bộ, L2 phân tán | Phải xác định cách đồng bộ và thứ tự ưu tiên giữa hai tầng |
| Cache theo service | Mỗi service sở hữu cache riêng | Giảm chia sẻ trực tiếp nhưng cần sự kiện hoặc API để làm mới dữ liệu |

Thông báo invalidation qua pub/sub có thể giúp các node xóa bản sao cục bộ. Tuy nhiên, nếu thông điệp bị mất, node có thể giữ dữ liệu cũ đến khi TTL hết hạn. Vì vậy, cần biết cơ chế truyền thông điệp có bảo đảm giao nhận hay không, có lưu bền thông điệp hay không và có cách đồng bộ lại khi node kết nối trở lại hay không.

Đừng coi một thông báo "đã publish" là bằng chứng mọi node đã xử lý invalidation. Nếu nghiệp vụ yêu cầu bảo đảm chặt, hãy dùng cơ chế xác nhận hoặc kiểm tra phiên bản; nếu chấp nhận eventual consistency, hãy định nghĩa giới hạn thời gian và cách quan sát độ trễ.

## 9. Thiết kế khóa cache để không tạo phụ thuộc hoặc rò rỉ dữ liệu

Khóa cache là một phần của hợp đồng. Khóa cần đủ cụ thể để phân biệt dữ liệu và đủ ổn định để các bên dùng chung theo cùng quy tắc.

Một khóa có thể gồm:

```text
{domain}:{schema-version}:{tenant}:{resource-id}:{representation}
```

Ví dụ:

```text
catalog:v2:tenant-17:product-SKU-01:summary
```

Những điểm cần xem xét:

- **Namespace:** phân biệt miền dữ liệu và tránh va chạm giữa các module.
- **Phiên bản schema:** tránh đọc payload cũ bằng code mới hoặc ngược lại.
- **Tenant hoặc phạm vi quyền:** dữ liệu riêng không bị chia sẻ nhầm giữa các tenant.
- **Tham số truy vấn:** nếu kết quả phụ thuộc ngôn ngữ, tiền tệ, khu vực, vai trò hoặc bộ lọc, các yếu tố đó phải được phản ánh trong khóa.
- **Chuẩn hóa:** quy tắc viết hoa/thường, mã hóa và phân tách thành phần phải thống nhất.
- **Kích thước và dữ liệu nhạy cảm:** tránh đưa thông tin bí mật hoặc dữ liệu cá nhân trực tiếp vào tên khóa.

Ví dụ, nếu một trang giá phụ thuộc tiền tệ, khóa chỉ có `product:SKU-01` có thể khiến request USD và EUR dùng chung một kết quả. Tương tự, nếu response phụ thuộc quyền của người dùng, cache không được dùng chung kết quả đã lọc quyền cho mọi người.

Không nên để nhiều module tự xây chuỗi khóa theo cách riêng. Hãy cung cấp một thư viện hoặc abstraction tạo khóa có quy tắc rõ, hoặc để module sở hữu dữ liệu quản lý namespace và hợp đồng truy cập.

## 10. Cache dữ liệu âm và dữ liệu không tồn tại

Một số hệ thống lưu cả kết quả "không tìm thấy" để tránh truy vấn lặp. Đây là *negative caching*. Ví dụ, khi tìm một mã sản phẩm không tồn tại, cache lưu kết quả không có dữ liệu trong thời gian ngắn.

Negative cache cần TTL riêng vì dữ liệu không tồn tại hôm nay có thể được tạo vào ngày mai hoặc thậm chí vài giây sau. Nếu TTL quá dài, sản phẩm vừa được tạo vẫn bị báo không tìm thấy.

Cần phân biệt rõ các trường hợp:

- Cache miss: cache không có mục; cần tải nguồn dữ liệu.
- Cached not found: đã truy vấn nguồn và xác nhận không có dữ liệu tại thời điểm đó.
- Source unavailable: không thể xác minh vì nguồn đang lỗi.
- Access denied: dữ liệu tồn tại nhưng caller không có quyền.

Không nên lưu lỗi database hoặc timeout như thể dữ liệu không tồn tại. Một lỗi tạm thời bị cache nhầm có thể khiến toàn bộ client tiếp tục nhận "không tìm thấy" dù nguồn đã hoạt động trở lại.

## 11. Chính sách khi cache không khả dụng

Cache là một thành phần hạ tầng có thể lỗi, đầy bộ nhớ, quá tải hoặc mất kết nối. Hợp đồng của ứng dụng cần xác định hành vi khi cache không thể đọc hoặc ghi.

Một số lựa chọn:

- **Fail open:** bỏ qua cache và đọc nguồn có thẩm quyền. Phù hợp khi nguồn chịu được tải bổ sung và tính đúng đắn quan trọng hơn hiệu năng.
- **Fail closed:** từ chối hoặc trì hoãn thao tác khi không thể bảo đảm yêu cầu dữ liệu. Phù hợp khi tiếp tục xử lý có thể gây rủi ro nghiệp vụ hoặc bảo mật.
- **Dùng stale có giới hạn:** trả bản sao cũ trong một khoảng thời gian tối đa được cho phép và có ghi nhận trạng thái stale.

Không có lựa chọn nào đúng cho mọi loại dữ liệu. Ví dụ, trang danh mục có thể tạm dùng dữ liệu cũ; kiểm tra quyền truy cập hoặc xác nhận số dư có thể cần đọc nguồn có thẩm quyền.

Cần tránh retry vô hạn hoặc fallback đồng loạt sang database khi cache lỗi, vì có thể tạo ra tải tăng đột biến. Hãy đặt timeout, giới hạn retry, circuit breaker và giới hạn concurrency phù hợp.

## 12. Thời gian, đồng hồ và giới hạn TTL

TTL thường được triển khai bằng đồng hồ của cache server hoặc node ứng dụng. Nếu các node có đồng hồ lệch nhau, tính toán thời hạn và timestamp có thể không thống nhất.

Một số điểm thực hành:

- Nếu cache server quản lý TTL, ưu tiên để server thực hiện việc hết hạn thay vì mỗi client tự tính bằng đồng hồ cục bộ.
- Khi lưu timestamp nghiệp vụ, dùng định dạng và múi giờ rõ ràng, thường là thời điểm UTC.
- Không dùng đồng hồ wall-clock để đo khoảng thời gian trong một tiến trình nếu có lựa chọn monotonic clock phù hợp.
- Định nghĩa thời hạn tối đa và cách làm tròn đơn vị.
- Không nhầm TTL của cache với thời hạn pháp lý, thời hạn lưu trữ hoặc thời hạn hiệu lực nghiệp vụ.

TTL có thể được áp dụng với độ trễ do lịch quét hoặc cơ chế dọn dẹp của hệ thống cache. Một số cache chỉ đánh dấu mục hết hạn khi đọc; một số cache dọn nền theo chu kỳ. Nếu cần giới hạn nghiêm ngặt về độ mới, cần kiểm tra ngữ nghĩa thực tế của công nghệ cache và bổ sung xác minh phù hợp.

## 13. Kiểm thử hợp đồng cache

Kiểm thử cache nên tập trung vào hành vi quan sát được và các giả định về vòng đời, không phụ thuộc vào một thư viện cache cụ thể.

Các trường hợp quan trọng:

1. Cache hit trả dữ liệu đúng hợp đồng.
2. Cache miss đọc nguồn có thẩm quyền và lưu kết quả theo TTL.
3. Mục hết hạn được làm mới đúng chính sách.
4. Cập nhật dữ liệu phát invalidation sau khi commit.
5. Lỗi invalidation được retry hoặc xử lý theo cơ chế dự phòng.
6. Request đồng thời không gây tải làm mới vượt mức kiểm soát.
7. Dữ liệu cũ không ghi đè phiên bản mới.
8. Khóa có namespace và phạm vi tenant/representation chính xác.
9. Negative cache không giữ kết quả không tồn tại quá lâu.
10. Cache không khả dụng dẫn đến hành vi fail-open, fail-closed hoặc stale đúng hợp đồng.

Có thể dùng đồng hồ giả (*fake clock*) để kiểm thử TTL mà không phải chờ thời gian thực:

```java
@Test
void expiredEntryIsLoadedAgain() {
    FakeClock clock = new FakeClock();
    InMemoryProductCache cache =
            new InMemoryProductCache(clock);

    Duration ttl = Duration.ofMinutes(2);
    cache.put(productId, firstView, ttl);

    assertEquals(Optional.of(firstView), cache.get(productId));

    clock.advance(Duration.ofMinutes(3));

    assertTrue(cache.get(productId).isEmpty());
}
```

Ví dụ này giả định implementation cache cho phép tiêm clock. Trong hệ thống thực tế, có thể kiểm thử adapter bằng contract test chung để bảo đảm các triển khai cache khác nhau tuân thủ cùng ngữ nghĩa.

Nên kiểm thử thêm race condition bằng cách điều khiển thứ tự hoàn tất của hai thao tác tải và ghi cache. Test cần xác minh phiên bản cũ không thể thay thế phiên bản mới nếu hợp đồng yêu cầu ghi theo version.

## 14. Quan sát và vận hành cache

Một chính sách cache không thể được đánh giá chỉ bằng việc ứng dụng có chạy hay không. Cần theo dõi những chỉ số cho biết cache có đang phục vụ đúng mục đích và có giữ được cam kết độ mới hay không.

Các chỉ số thường hữu ích:

- **Hit rate / miss rate:** tỷ lệ request lấy được dữ liệu từ cache và phải tải từ nguồn.
- **Latency:** thời gian đọc/ghi cache và thời gian fallback.
- **Eviction và expiration:** số mục bị loại do hết hạn hoặc áp lực bộ nhớ.
- **Invalidation delay:** thời gian từ khi dữ liệu nguồn commit đến khi cache liên quan được làm mới hoặc xóa.
- **Stale response:** số lần trả dữ liệu cũ theo chính sách stale.
- **Refresh error:** lỗi khi tải dữ liệu mới.
- **Stampede / lock contention:** số request đồng thời chờ làm mới cùng khóa.
- **Memory usage và key cardinality:** dung lượng và số khóa tăng bất thường.

Hit rate cao không luôn đồng nghĩa với chất lượng tốt. Cache có thể trả dữ liệu cũ hoặc dùng nhầm phạm vi nhưng vẫn có hit rate cao. Vì vậy, hãy kết hợp chỉ số hiệu năng với chỉ số độ mới, lỗi và tính đúng đắn.

Không ghi nội dung nhạy cảm hoặc toàn bộ payload vào log chỉ để theo dõi cache. Có thể ghi namespace, loại thao tác, phiên bản dữ liệu và mã định danh đã được bảo vệ theo chính sách dữ liệu của hệ thống.

## 15. Những sai lầm thường gặp

- **Coi TTL là bảo đảm dữ liệu mới:** TTL chỉ giới hạn vòng đời mục cache theo chính sách cụ thể; client hoặc node khác vẫn có thể giữ bản sao cũ.
- **Dùng một TTL cho mọi loại dữ liệu:** dữ liệu hiển thị, quyền truy cập và quyết định tài chính có yêu cầu độ mới khác nhau.
- **Để nhiều service cùng ghi một khóa:** không rõ thành phần nào sở hữu dữ liệu và thứ tự ghi nào là đúng.
- **Xóa cache trước khi dữ liệu gốc commit:** request khác có thể tải lại giá trị cũ rồi lưu vào cache.
- **Không xử lý invalidation bị mất:** node khác tiếp tục dùng dữ liệu cũ đến khi hết hạn.
- **Không có version khi ghi đồng thời:** tác vụ làm mới cũ có thể ghi đè kết quả mới.
- **Dùng khóa thiếu phạm vi:** dữ liệu tenant, ngôn ngữ, tiền tệ hoặc quyền truy cập có thể bị trộn lẫn.
- **Cache lỗi như thể không tìm thấy dữ liệu:** sự cố tạm thời trở thành kết quả âm được lưu lại.
- **Không giới hạn cache stampede:** nhiều request cùng tải một dữ liệu khi mục hết hạn.
- **Để TTL và khóa rải rác trong code:** các thành phần hình thành những giả định khác nhau và khó thay đổi đồng bộ.

## 16. Quy trình thiết kế cache chung

Khi đưa cache vào một ranh giới cộng tác hoặc sửa một cache đang được nhiều thành phần dùng chung, hãy thực hiện:

1. **Xác định chủ sở hữu dữ liệu:** thành phần nào có quyền thay đổi dữ liệu gốc và chịu trách nhiệm về tính đúng đắn?
2. **Xác định consumer:** những thành phần nào đọc bản sao và mỗi bên cần dữ liệu ở mức độ mới nào?
3. **Định nghĩa hợp đồng khóa:** namespace, tenant, phiên bản schema và các tham số ảnh hưởng đến kết quả.
4. **Định nghĩa ngữ nghĩa TTL:** expire-after-write, expire-after-access, refresh hay stale-while-revalidate; nêu rõ giá trị mặc định.
5. **Chọn chiến lược làm mới:** cache-aside, refresh nền hoặc chiến lược khác phù hợp với tải và yêu cầu nghiệp vụ.
6. **Thiết kế invalidation:** xác định thời điểm sau commit, cơ chế phát lại khi lỗi và giới hạn độ trễ.
7. **Xử lý đồng thời:** chống stampede và ngăn dữ liệu cũ ghi đè dữ liệu mới nếu cần.
8. **Xác định hành vi khi cache lỗi:** fail-open, fail-closed hoặc stale có giới hạn.
9. **Kiểm thử ranh giới:** dùng fake clock, test giá trị cũ/mới, test invalidation và test nhiều consumer.
10. **Theo dõi vận hành:** quan sát hit rate, độ trễ invalidation, stale response, lỗi refresh và áp lực bộ nhớ.

## 17. Checklist

- [ ] Có một nguồn dữ liệu có thẩm quyền và chủ sở hữu rõ ràng.
- [ ] Cache được xem là bản sao theo hợp đồng, không phải nguồn sự thật dùng chung tùy tiện.
- [ ] Khóa cache có namespace, phiên bản và phạm vi tenant/representation cần thiết.
- [ ] TTL được định nghĩa theo ngữ nghĩa cụ thể và yêu cầu độ mới của nghiệp vụ.
- [ ] Có chiến lược làm mới và invalidation phù hợp.
- [ ] Invalidation diễn ra sau khi dữ liệu nguồn commit và có cơ chế xử lý khi thông báo thất bại.
- [ ] Có biện pháp ngăn tác vụ cũ ghi đè dữ liệu mới khi cần.
- [ ] Cache miss, negative cache và lỗi nguồn được phân biệt.
- [ ] Chính sách khi cache không khả dụng được xác định theo từng loại dữ liệu.
- [ ] Cache stampede, timeout và retry được kiểm soát.
- [ ] Kiểm thử TTL và invalidation không phụ thuộc vào thời gian thực.
- [ ] Có chỉ số theo dõi độ mới và độ trễ invalidation bên cạnh hit rate.

Kiểm soát cache chung và các giả định về thời hạn dữ liệu giúp các thành phần chia sẻ bản sao dữ liệu mà vẫn giữ được trách nhiệm và hợp đồng rõ ràng. Khi xác định nguồn có thẩm quyền, ngữ nghĩa TTL, khóa, invalidation, hành vi khi lỗi và cách kiểm thử, cache có thể được thay đổi hoặc thay thế mà không buộc mọi consumer phải hiểu chi tiết triển khai của nhau. Điều này giảm phụ thuộc ẩn và hạn chế tác động dây chuyền trong hệ thống.

