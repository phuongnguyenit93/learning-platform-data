# Cache ánh xạ đích gửi và điều kiện làm mới

## 1. Vì sao cần cache ánh xạ đích gửi?

Trong hệ thống thông báo Slack, một sự kiện thường được chuyển thành một hoặc nhiều đích nhận dựa trên dịch vụ, môi trường, loại sự kiện, mức độ nghiêm trọng, tenant hoặc đội phụ trách. Ví dụ, lỗi của `billing-api` trên production có thể đi đến channel của đội thanh toán, còn sự kiện triển khai staging đi đến channel thử nghiệm.

Nếu mỗi sự kiện đều truy vấn cơ sở dữ liệu hoặc dịch vụ cấu hình để tìm channel, hệ thống sẽ tạo thêm tải và độ trễ trên đường gửi. Khi có nhiều sự kiện cùng lúc, việc tra cứu lặp lại cùng một ánh xạ có thể trở thành điểm nghẽn. **Cache ánh xạ đích gửi** giữ kết quả tra cứu thường dùng trong bộ nhớ hoặc kho cache dùng chung, giúp notification service tìm đích nhanh hơn.

Cache chỉ là bản sao có thời hạn của dữ liệu định tuyến. Nguồn dữ liệu chính (source of truth) vẫn là cơ sở dữ liệu cấu hình hoặc dịch vụ quản trị đích gửi. Khi cache mất dữ liệu, ứng dụng phải có khả năng tải lại từ nguồn chính. Không được coi cache là nơi duy nhất lưu channel ID hoặc chính sách phân phối thông báo.

Cache giúp giảm số lần tra cứu; nó không tự bảo đảm rằng channel vẫn tồn tại, bot vẫn có quyền gửi hoặc người nhận vẫn phù hợp. Vì vậy, thiết kế cần có TTL, cơ chế invalidation, quy tắc xử lý lỗi và cách làm mới ánh xạ khi cấu hình thay đổi.

## 2. Phân biệt ánh xạ nghiệp vụ và metadata Slack

Một hệ thống thường có hai loại dữ liệu có thể cache:

1. **Ánh xạ nghiệp vụ:** quyết định một loại sự kiện thuộc về đích gửi nào, ví dụ `PAYMENT_FAILURE + production -> billing-ops`.
2. **Metadata Slack:** thông tin của channel hoặc workspace, ví dụ channel ID, tên hiển thị, trạng thái archived và workspace chứa channel.

Hai loại dữ liệu có vòng đời khác nhau. Ánh xạ nghiệp vụ thay đổi khi quản trị viên cập nhật quy tắc định tuyến. Metadata Slack thay đổi khi channel được đổi tên, lưu trữ, xóa, chia sẻ hoặc khi quyền truy cập của bot thay đổi. Có thể cache riêng hai loại để làm mới đúng phần dữ liệu bị ảnh hưởng.

Không nên dùng channel name làm định danh ổn định trong cache. Tên channel có thể được đổi và có thể thay đổi theo quy ước của tổ chức. Hãy dùng `channel_id` do Slack cấp làm đích kỹ thuật; tên channel chỉ nên dùng để hiển thị hoặc hỗ trợ quản trị.

Một bản ghi ánh xạ có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `workspace_id` | Workspace chứa app installation và channel đích |
| `tenant_id` | Tổ chức hoặc khách hàng sở hữu sự kiện, nếu hệ thống đa tenant |
| `service` | Dịch vụ phát sinh sự kiện |
| `environment` | Môi trường như `staging` hoặc `production` |
| `event_type` | Loại sự kiện, ví dụ `PAYMENT_FAILURE` hoặc `DEPLOYMENT_COMPLETED` |
| `severity` | Mức độ được dùng trong quy tắc định tuyến |
| `audience` | Phạm vi người nhận, ví dụ nội bộ hoặc channel chia sẻ với đối tác |
| `channel_id` | Định danh channel Slack đích |
| `enabled` | Ánh xạ có đang được sử dụng hay không |
| `version` / `updated_at` | Phiên bản hoặc thời điểm cập nhật để hỗ trợ invalidation và kiểm tra cache |

Không đưa bot token, user token hoặc Incoming Webhook URL vào bản ghi cache ánh xạ. Secret cần được quản lý riêng bằng secret manager hoặc cấu hình bảo mật của installation.

## 3. Thiết kế cache key

Cache key phải chứa đủ các yếu tố làm thay đổi kết quả định tuyến. Nếu bỏ sót một chiều quan trọng, hai sự kiện khác nhau có thể dùng chung cache entry và gửi nhầm channel.

Ví dụ key logic:

```text
slack-route:{workspaceId}:{tenantId}:{service}:{environment}:{eventType}:{severity}:{audience}
```

Không phải hệ thống nào cũng cần tất cả trường. Nếu một module chỉ có một workspace và không phân biệt tenant, có thể rút gọn key. Tuy nhiên, nếu một ứng dụng cài ở nhiều workspace, `workspace_id` phải là một phần của key; cùng một service và event type có thể được định tuyến đến channel khác nhau ở mỗi workspace.

Các nguyên tắc khi xây dựng key:

- Chuẩn hóa chữ hoa/chữ thường, khoảng trắng và giá trị mặc định trước khi tra cứu.
- Dùng định danh ổn định thay cho tên hiển thị có thể đổi.
- Bao gồm `audience` hoặc phân loại người nhận nếu nội dung nội bộ và nội dung dành cho đối tác có đích khác nhau.
- Không đưa nội dung message, token, webhook URL hoặc dữ liệu cá nhân vào key.
- Dùng một kiểu key có `equals` và `hashCode` ổn định khi cache trong Java; với Redis, tuần tự hóa thành chuỗi có định dạng rõ ràng.

Ví dụ một key Java:

```java
public record SlackRouteKey(
    String workspaceId,
    String tenantId,
    String service,
    String environment,
    String eventType,
    String severity,
    String audience
) {}
```

Nếu một trường không áp dụng, hãy dùng một giá trị chuẩn như `DEFAULT` thay vì lúc thì `null`, lúc thì chuỗi rỗng. Quy ước chuẩn hóa phải được dùng thống nhất ở cả lúc ghi và lúc đọc cache.

## 4. Chọn nơi lưu cache

Có hai lựa chọn phổ biến, tùy số instance của ứng dụng và yêu cầu đồng bộ:

| Loại cache | Đặc điểm | Khi phù hợp |
|---|---|---|
| Local cache trong JVM | Truy cập nhanh, không cần mạng; mỗi instance có bản cache riêng | Ứng dụng nhỏ hoặc chấp nhận mỗi instance tự làm mới theo TTL |
| Distributed cache như Redis | Nhiều instance có thể dùng chung dữ liệu cache; hỗ trợ invalidation tập trung | Nhiều replica, cần chia sẻ trạng thái cache hoặc muốn giảm tải tra cứu nguồn chính |

Local cache dễ triển khai nhưng cần hiểu rằng xóa entry trên một instance không tự xóa entry trên instance khác. Nếu có ba pod Spring Boot, có thể có ba bản ánh xạ khác nhau trong một khoảng thời gian sau khi cấu hình thay đổi.

Distributed cache giúp chia sẻ entry nhưng thêm một phụ thuộc mạng và dịch vụ. Cần xác định hành vi khi Redis không sẵn sàng: có thể quay về nguồn chính với giới hạn tải, dùng local fallback có thời hạn hoặc tạm hoãn gửi nếu không thể xác định đích an toàn. Không nên để một lỗi Redis gây ra hàng loạt truy vấn không giới hạn đến cơ sở dữ liệu.

Một hệ thống có thể kết hợp local cache và Redis. Khi đó cần xác định rõ thứ tự đọc, TTL của từng lớp, cách phát thông báo invalidation và cách tránh việc local cache giữ dữ liệu cũ lâu hơn distributed cache.

## 5. TTL và thời điểm hết hạn

**TTL (time to live)** là thời gian một cache entry được xem là còn hiệu lực. TTL giúp giới hạn thời gian dữ liệu cũ tồn tại khi không có sự kiện invalidation.

TTL nên dựa trên tần suất thay đổi của ánh xạ và mức độ ảnh hưởng nếu định tuyến sai:

- Ánh xạ production hoặc channel Slack Connect có yêu cầu kiểm soát chặt nên có TTL ngắn hơn hoặc cần invalidation chủ động.
- Ánh xạ ổn định trong môi trường thử nghiệm có thể dùng TTL dài hơn.
- Kết quả không tìm thấy ánh xạ (negative cache) nên có TTL ngắn để cấu hình mới được nhận biết nhanh.
- Cache metadata channel nên có TTL phù hợp với tần suất thay đổi tên, trạng thái hoặc membership.

Không có một TTL đúng cho mọi hệ thống. Có thể bắt đầu với vài phút cho ánh xạ định tuyến và điều chỉnh dựa trên số lần thay đổi cấu hình, tải tra cứu, thời gian chấp nhận dữ liệu cũ và độ trễ invalidation. TTL là hàng rào dự phòng, không thay thế cơ chế thông báo khi cấu hình được thay đổi.

Nên thêm jitter nhỏ vào thời gian hết hạn hoặc phân tán thời điểm refresh để nhiều entry không đồng loạt hết hạn. Nếu tất cả key hết hạn cùng lúc, một đợt cảnh báo lớn có thể tạo ra nhiều truy vấn đồng thời đến nguồn chính.

## 6. Ví dụ local cache với Spring Boot và Caffeine

Với ứng dụng chạy một instance hoặc chấp nhận cache riêng trên từng instance, Caffeine là một lựa chọn local cache. Ví dụ cấu hình dưới đây đặt giới hạn số entry và TTL theo thời điểm ghi:

```yaml
spring:
  cache:
    type: caffeine
    cache-names: slack-route
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=5m
```

Đoạn cấu hình minh họa TTL 5 phút; giá trị thực tế cần được điều chỉnh theo tải và yêu cầu cập nhật. `maximumSize` giới hạn số entry để cache không tăng vô hạn khi key có nhiều tổ hợp tenant hoặc event.

Ví dụ service tra cứu ánh xạ:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class SlackRouteService {
    private final SlackRouteRepository repository;

    public SlackRouteService(SlackRouteRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "slack-route", key = "#key")
    public SlackRouteResolution resolve(SlackRouteKey key) {
        return repository.findEnabledRoute(key)
            .map(SlackRouteResolution::found)
            .orElseGet(SlackRouteResolution::notFound);
    }
}
```

`SlackRouteResolution` là kiểu dữ liệu do ứng dụng định nghĩa. Nó có thể biểu diễn cả kết quả tìm thấy và không tìm thấy để cache kết quả âm trong thời gian ngắn. Nếu trả về `null`, Spring Cache mặc định không cache kết quả đó; cần tránh dùng `null` khi muốn negative caching có kiểm soát.

Ví dụ kiểu kết quả:

```java
public record SlackRouteResolution(
    boolean found,
    SlackDestination destination
) {
    public static SlackRouteResolution found(SlackDestination destination) {
        return new SlackRouteResolution(true, destination);
    }

    public static SlackRouteResolution notFound() {
        return new SlackRouteResolution(false, null);
    }
}
```

Nếu dùng TTL khác nhau cho kết quả tìm thấy và không tìm thấy, có thể cấu hình hai cache riêng hoặc dùng cache API trực tiếp để đặt thời hạn theo entry. Không nên áp TTL dài cho kết quả `notFound`, vì một channel vừa được cấu hình có thể vẫn bị xem là không tồn tại trong thời gian quá lâu.

## 7. Cache invalidation khi cấu hình thay đổi

**Invalidation** là việc xóa hoặc đánh dấu một cache entry không còn hợp lệ. Đây thường là cách cập nhật nhanh và rõ ràng nhất khi người quản trị thay đổi ánh xạ.

Các sự kiện cần invalidation có thể gồm:

- Quản trị viên đổi channel đích cho một service hoặc event type.
- Một tenant được chuyển sang channel khác.
- Một ánh xạ bị vô hiệu hóa hoặc xóa.
- Audience thay đổi, ví dụ channel nội bộ được thay bằng channel Slack Connect đã phê duyệt.
- Workspace installation được thay thế hoặc cấu hình định tuyến theo workspace được cập nhật.
- Metadata cho biết channel đã bị archived hoặc không còn là đích gửi hợp lệ.

Nếu biết chính xác key bị thay đổi, hãy xóa entry tương ứng. Nếu một thao tác thay đổi nhiều key, có thể dùng version theo workspace hoặc tenant để đánh dấu toàn bộ cache namespace cũ không còn hợp lệ.

Với Spring Cache, có thể xóa một entry cụ thể bằng `@CacheEvict`:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class SlackRouteAdminService {
    private final SlackRouteRepository repository;

    public SlackRouteAdminService(SlackRouteRepository repository) {
        this.repository = repository;
    }

    public void updateRoute(SlackRouteKey key, SlackDestination destination) {
        repository.updateRoute(key, destination);
        evictRoute(key);
    }

    @CacheEvict(cacheNames = "slack-route", key = "#key")
    public void evictRoute(SlackRouteKey key) {
        // Cache eviction được Spring thực hiện qua proxy.
    }
}
```

Trong ví dụ, `evictRoute` được gọi qua Spring proxy từ một bean khác hoặc qua một bean quản lý cache riêng. Gọi một method có annotation cache từ method khác trong cùng instance (self-invocation) thường không đi qua proxy, vì vậy không kích hoạt interceptor như mong đợi. Với thao tác cập nhật quan trọng, có thể dùng `CacheManager` để xóa entry trực tiếp sau khi transaction commit.

Chỉ invalidation sau khi thay đổi nguồn chính đã commit thành công. Nếu xóa cache trước rồi transaction rollback, lần đọc kế tiếp có thể tải lại cấu hình cũ; điều này không nhất thiết sai, nhưng có thể gây thêm tải và khó giải thích. Với nhiều instance, cần phát thông báo invalidation đến mọi instance hoặc dùng cache dùng chung.

## 8. Refresh chủ động và refresh theo TTL

Có hai cơ chế làm mới thường dùng:

| Cơ chế | Khi xảy ra | Ưu điểm | Hạn chế |
|---|---|---|---|
| Lazy refresh / cache miss | Entry hết TTL hoặc chưa tồn tại; request kế tiếp đọc nguồn chính | Đơn giản, chỉ tải key được sử dụng | Request đầu tiên sau khi hết hạn có thể chịu độ trễ |
| Chủ động refresh | Job định kỳ hoặc sự kiện cấu hình tải lại entry trước khi hết hạn | Có thể làm nóng cache và giảm độ trễ tại thời điểm gửi | Cần quản lý lịch chạy, lỗi refresh và tải đồng thời |

Với ánh xạ quan trọng, mô hình kết hợp thường phù hợp: invalidation ngay khi cấu hình thay đổi, TTL làm hàng rào dự phòng và refresh nền cho các key có lưu lượng cao. Không cần tải trước mọi tổ hợp key có thể có; chỉ refresh các ánh xạ đang hoạt động hoặc có nhu cầu thực tế.

Nếu dùng refresh nền, hãy tránh để nhiều request cùng phát hiện entry hết hạn rồi đồng thời truy vấn database. Dùng single-flight hoặc cơ chế đồng bộ theo key để chỉ có một lần tải mới cho mỗi key tại một thời điểm. Với Redis, có thể dùng khóa ngắn hạn hoặc cơ chế điều phối phù hợp để tránh nhiều instance cùng refresh một entry.

## 9. Khi nào cần làm mới ánh xạ dựa trên lỗi Slack?

Phản hồi lỗi từ Slack có thể là tín hiệu cho thấy đích gửi hoặc cấu hình không còn hợp lệ. Tuy nhiên, không phải lỗi nào cũng nên làm mới cache. Cần phân loại lỗi trước khi hành động.

| Lỗi hoặc tình huống | Ý nghĩa có thể có | Hành động phù hợp |
|---|---|---|
| `channel_not_found` | Channel ID sai, channel không còn truy cập được hoặc token thuộc workspace khác | Kiểm tra workspace và nguồn ánh xạ; làm mới metadata hoặc route có kiểm soát rồi đánh dấu lỗi nếu vẫn thất bại |
| `not_in_channel` | Bot chưa tham gia channel hoặc không có quyền gửi vào đó | Yêu cầu quản trị viên mời bot hoặc sửa membership; refresh cache không tự cấp quyền |
| `is_archived` | Channel đã được lưu trữ | Vô hiệu hóa đích hoặc chuyển sang route dự phòng đã được phê duyệt |
| `missing_scope` | Token thiếu scope cần thiết | Kiểm tra OAuth configuration và installation; cần cấp quyền/cài đặt lại theo quy trình |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ, bị thu hồi hoặc không còn được chấp nhận | Xử lý secret và installation; không chỉ xóa cache route |
| HTTP 429 / rate limited | Slack đang giới hạn tần suất request | Tuân thủ `Retry-After`, giảm tốc độ gửi; không refresh ánh xạ chỉ vì rate limit |
| Timeout hoặc lỗi mạng | Không biết chắc Slack đã nhận message hay chưa | Xử lý retry và chống gửi trùng; không vội đổi đích |

Tên lỗi và phản hồi thực tế phụ thuộc phương thức API. Hãy ghi nhận `error`, HTTP status, request context và `Retry-After` nếu có, nhưng không log token hoặc webhook URL.

Khi gặp `channel_not_found`, có thể thực hiện một lần tra cứu lại nguồn chính để kiểm tra mapping và workspace. Nếu mapping vẫn trỏ đến channel cũ, cần chuyển sang route mới đã được phê duyệt hoặc đưa sự kiện vào trạng thái lỗi cần xử lý. Không tự chọn một channel gần giống theo tên vì có thể gửi thông tin cho sai người nhận.

## 10. Chống cache stampede và vòng lặp refresh

Khi một entry hết hạn, nhiều request có thể cùng lúc đọc lại nguồn chính. Hiện tượng này gọi là **cache stampede**. Khi có một đợt cảnh báo lớn, nó có thể làm database quá tải đúng lúc hệ thống đang gặp sự cố.

Các biện pháp giảm rủi ro:

- Dùng single-flight hoặc đồng bộ theo key để gộp các lần tải cùng một ánh xạ.
- Thêm jitter vào TTL để tránh nhiều entry hết hạn cùng thời điểm.
- Đặt timeout và giới hạn số lần thử khi đọc nguồn chính.
- Giới hạn concurrency của job refresh.
- Dùng backoff khi nguồn chính lỗi và tránh vòng lặp refresh liên tục.
- Theo dõi số lần cache miss, refresh lỗi và thời gian tải mapping.

Không nên xử lý lỗi gửi Slack bằng cách xóa cache và gửi lại vô hạn. Nếu nguyên nhân là `not_in_channel`, `missing_scope` hoặc `invalid_auth`, vòng lặp đó không sửa được vấn đề và có thể tạo thêm tải. Chỉ refresh dữ liệu liên quan đến lỗi đã phân loại, giới hạn số lần thử và đưa trường hợp không tự khắc phục được vào hàng đợi xử lý hoặc cảnh báo quản trị.

## 11. Dùng dữ liệu cũ (stale) có kiểm soát

Một số cache hỗ trợ giữ entry cũ trong lúc tải dữ liệu mới, thường được gọi là stale-while-revalidate. Cơ chế này giúp hệ thống tiếp tục phản hồi khi nguồn chính tạm thời chậm. Tuy nhiên, với định tuyến thông báo, dùng mapping cũ có thể gửi dữ liệu đến sai channel.

Chỉ cân nhắc dùng stale entry khi:

- Ánh xạ vẫn nằm trong thời gian stale tối đa được quy định.
- Chưa có sự kiện invalidation hoặc thay đổi audience liên quan.
- Đích cũ đã được xác minh là vẫn phù hợp với loại dữ liệu và workspace.
- Sự kiện không thuộc nhóm nhạy cảm hoặc có yêu cầu định tuyến nghiêm ngặt.

Nếu channel được chuyển từ nội bộ sang Slack Connect, hoặc ngược lại, không được dùng stale mapping sau khi thay đổi audience đã được ghi nhận. Trong trường hợp không xác định được đích an toàn, nên giữ sự kiện trong hàng đợi và báo lỗi thay vì gửi theo mapping cũ.

Với cảnh báo production, stale policy cần được xác định rõ theo mức độ. Không dùng stale-while-revalidate như một mặc định chung cho tất cả loại thông báo.

## 12. Cache âm (negative caching)

Cache âm lưu kết quả “không tìm thấy ánh xạ” trong một khoảng thời gian ngắn. Điều này hữu ích khi một key không tồn tại và có nhiều request lặp lại; nếu không cache, mỗi request đều truy vấn nguồn chính.

Ví dụ, `SERVICE_X + staging + DEPLOYMENT_COMPLETED` chưa được cấu hình. Có thể cache kết quả `NOT_FOUND` trong 15–30 giây để giảm truy vấn lặp. Khi quản trị viên thêm ánh xạ mới, sự kiện invalidation phải xóa cả entry âm đó ngay.

Negative caching cần thận trọng:

- TTL ngắn hơn TTL của ánh xạ hợp lệ.
- Không cache lỗi hệ thống như database timeout hoặc Redis unavailable thành `NOT_FOUND`.
- Phân biệt “không có route” với “không thể đọc nguồn chính”.
- Khi cấu hình được tạo hoặc bật lại, invalidation phải loại bỏ kết quả âm.
- Không tự gửi sang channel mặc định chỉ vì không tìm thấy route, trừ khi fallback đó được khai báo và phê duyệt rõ ràng.

Một giá trị kết quả nên biểu diễn ít nhất ba trạng thái: `FOUND`, `NOT_FOUND` và `LOOKUP_FAILED`. Chỉ `FOUND` và `NOT_FOUND` là kết quả nghiệp vụ có thể cân nhắc cache; `LOOKUP_FAILED` thường phải được xử lý như lỗi phụ thuộc hoặc retry theo chính sách.

## 13. Local cache và distributed cache trong nhiều instance

Trong triển khai nhiều replica, cần thiết kế invalidation đồng bộ:

```mermaid
flowchart TD
    A[Quan tri vien cap nhat route] --> B[Route database]
    B --> C[Phat su kien invalidation]
    C --> D[Instance Spring A]
    C --> E[Instance Spring B]
    C --> F[Instance Spring C]
    D --> G[Xoa local entry]
    E --> H[Xoa local entry]
    F --> I[Xoa local entry]
```

Với Redis dùng chung, cập nhật có thể ghi cache hoặc xóa key trung tâm; local cache nếu có vẫn phải nhận thông báo invalidation hoặc dùng TTL ngắn để giới hạn độ cũ. Pub/Sub có thể dùng để phát sự kiện invalidation, nhưng cần tính đến việc subscriber tạm thời mất kết nối có thể bỏ lỡ message. Vì vậy, TTL, version check hoặc cơ chế đồng bộ lại định kỳ vẫn cần thiết.

Một phương án là lưu `mapping_version` theo workspace hoặc tenant. Khi ứng dụng nhận sự kiện cập nhật, nó xóa entry cũ. Khi không chắc đã nhận đầy đủ sự kiện, ứng dụng so sánh version định kỳ với nguồn chính. Nếu version thay đổi, cache namespace cũ được bỏ và tải lại khi cần.

Không phát tán toàn bộ mapping trong sự kiện invalidation nếu payload chứa dữ liệu không cần thiết. Thường chỉ cần route key, workspace/tenant, version và thời điểm cập nhật để instance biết entry nào cần xóa.

## 14. Quan sát cache trong vận hành

Cache cần có metric để nhóm biết nó đang giúp giảm tải hay đang giữ dữ liệu cũ quá lâu. Các chỉ số hữu ích gồm:

| Metric | Ý nghĩa |
|---|---|
| Cache hit rate | Tỷ lệ yêu cầu định tuyến được giải quyết từ cache |
| Cache miss count | Số lần phải đọc nguồn chính |
| Refresh duration | Thời gian tải lại ánh xạ |
| Refresh failure count | Số lần refresh thất bại |
| Entry age | Tuổi của dữ liệu cache khi được dùng |
| Invalidation lag | Khoảng thời gian từ khi cấu hình đổi đến khi các instance xóa entry |
| Negative cache hit | Số lần gặp lại key không có ánh xạ |
| Slack route error count | Số lỗi gửi theo channel/workspace hoặc nhóm lỗi |

Không ghi channel name, tenant ID hoặc dữ liệu người nhận ở mức chi tiết không cần thiết vào metric label vì có thể tạo cardinality cao. Dùng nhãn giới hạn như environment, outcome, error class và cache name; nếu cần truy vết một key cụ thể, dùng log có kiểm soát và tuân thủ chính sách dữ liệu.

Log nên cho biết route key đã được chuẩn hóa, version mapping, cache hit/miss, channel ID đã chọn ở mức cần thiết và kết quả gửi. Tuyệt đối không ghi token, webhook URL hoặc nội dung nhạy cảm của message.

## 15. Ví dụ luồng định tuyến có cache

Giả sử ứng dụng nhận sự kiện `PAYMENT_FAILURE` của `billing-api` trên production. Luồng xử lý:

1. Notification service chuẩn hóa sự kiện và tạo `SlackRouteKey` gồm workspace, tenant, service, environment, event type, severity và audience.
2. `SlackRouteService.resolve(key)` tra cache.
3. Nếu cache hit và entry còn hợp lệ, service nhận `channel_id` cùng metadata route.
4. Nếu cache miss, service truy vấn route repository, cache kết quả và trả về đích.
5. Slack adapter gửi message đến channel đã chọn.
6. Nếu gửi thành công, ứng dụng lưu `channel_id` và `ts` cùng incident ID.
7. Nếu Slack trả về lỗi có liên quan đến channel, ứng dụng phân loại lỗi và chỉ refresh route/metadata khi phù hợp.
8. Khi quản trị viên thay đổi route, hệ thống phát invalidation để các instance xóa entry liên quan.

```mermaid
flowchart TD
    A[Su kien thong bao] --> B[Chuan hoa route key]
    B --> C{Cache hit?}
    C -->|Co| D[Lay destination tu cache]
    C -->|Khong| E[Doc route repository]
    E --> F[Cap nhat cache]
    F --> D
    D --> G[Kiem tra audience va policy]
    G --> H[Slack adapter gui message]
    H --> I{Ket qua?}
    I -->|Thanh cong| J[Luu channel_id va ts]
    I -->|Loi channel| K[Phan loai va refresh co gioi han]
```

Điểm kiểm tra audience cần được thực hiện trước khi gửi, kể cả khi dữ liệu đến từ cache hit. Cache chỉ tăng tốc việc lấy route; nó không thay thế kiểm tra chính sách hoặc xác minh trạng thái hợp lệ của đích gửi.

## 16. Những lỗi thiết kế thường gặp

- **Cache theo channel name:** tên có thể thay đổi; dùng channel ID làm định danh đích gửi.
- **Thiếu workspace hoặc tenant trong cache key:** có thể trả nhầm channel giữa các workspace hoặc khách hàng.
- **Cache token cùng mapping:** làm tăng rủi ro lộ secret và trộn hai vòng đời dữ liệu khác nhau.
- **TTL quá dài mà không có invalidation:** thay đổi route có thể không được áp dụng trong thời gian dài.
- **Dùng cache miss làm fallback sang channel chung:** có thể gửi dữ liệu đến người không được phép nhận.
- **Cache lỗi database thành NOT_FOUND:** làm lỗi phụ thuộc biến thành trạng thái nghiệp vụ sai.
- **Refresh trên mọi lỗi Slack:** các lỗi token, scope, membership hoặc rate limit không được sửa bằng cách tải lại route.
- **Xóa local cache ở một instance duy nhất:** các replica khác vẫn giữ mapping cũ.
- **Không chống cache stampede:** nhiều request cùng tải một key sau khi hết hạn có thể gây quá tải nguồn chính.
- **Dùng stale mapping sau khi audience đổi:** có thể làm rò rỉ thông tin sang channel không phù hợp.
- **Không quan sát invalidation lag:** nhóm không biết instance nào còn dùng cấu hình cũ.

## 17. Nguyên tắc triển khai

Khi xây dựng cache ánh xạ đích gửi cho ứng dụng Java/Spring, hãy xác định nguồn dữ liệu chính, thiết kế key đủ phân biệt workspace/tenant/service/environment/audience, lưu channel ID thay vì channel name và đặt TTL dựa trên yêu cầu cập nhật. Dùng invalidation chủ động khi cấu hình thay đổi, refresh theo TTL như hàng rào dự phòng và phân loại lỗi Slack trước khi làm mới dữ liệu.

Với hệ thống một instance, local cache như Caffeine có thể đáp ứng tốt. Với nhiều instance, cần Redis hoặc cơ chế invalidation đồng bộ để tránh mỗi replica sử dụng một mapping khác nhau quá lâu. Luôn giới hạn refresh, cache âm, stale data và fallback theo chính sách rõ ràng. Khi không xác định được đích gửi an toàn, giữ sự kiện để xử lý thay vì đoán channel thay thế.
