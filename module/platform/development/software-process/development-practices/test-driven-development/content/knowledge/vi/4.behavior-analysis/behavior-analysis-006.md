# Làm rõ hành vi khi phụ thuộc thất bại hoặc dữ liệu không tồn tại

Một hệ thống thường phải hỏi dữ liệu từ cơ sở dữ liệu, dịch vụ bên ngoài, bộ nhớ đệm hoặc một thành phần khác trước khi hoàn thành nghiệp vụ. Khi kết quả không có sẵn, cần phân biệt hai tình huống có ý nghĩa rất khác nhau: **dữ liệu không tồn tại** và **hệ thống không thể xác định dữ liệu có tồn tại hay không vì phụ thuộc đã thất bại**.

Nếu một bản ghi không tồn tại theo hợp đồng của kho dữ liệu, ứng dụng có thể trả về kết quả “không tìm thấy” hoặc một giá trị rỗng có chủ đích. Nếu cơ sở dữ liệu mất kết nối, hết thời gian chờ hoặc dịch vụ bên ngoài không phản hồi, ứng dụng chưa biết bản ghi có tồn tại hay không. Biến lỗi phụ thuộc thành “không tìm thấy” sẽ làm sai hành vi nghiệp vụ, che giấu sự cố và có thể dẫn đến quyết định nguy hiểm.

Trong TDD, cần viết các kiểm thử riêng cho từng tình huống trước khi hoàn thiện mã. Các kiểm thử này làm rõ hợp đồng của thành phần, giúp xác định cách xử lý lỗi, và bảo vệ hành vi khi thay đổi cách quản lý phụ thuộc. Nội dung tập trung vào thực hành TDD với JUnit, test double, các trường hợp biên và phản hồi nhanh.

## Phân biệt dữ liệu không tồn tại và phụ thuộc thất bại

Hãy xét một chức năng tra cứu sản phẩm theo mã:

- **Có dữ liệu:** kho dữ liệu tìm thấy sản phẩm và trả về bản ghi.
- **Không có dữ liệu:** truy vấn hoàn tất bình thường nhưng không có bản ghi phù hợp.
- **Phụ thuộc thất bại:** truy vấn không hoàn tất hoặc không đáng tin cậy vì timeout, mất kết nối, dịch vụ lỗi hoặc phản hồi không hợp lệ.
- **Đầu vào không hợp lệ:** mã sản phẩm không thỏa hợp đồng, chẳng hạn `null` hoặc chuỗi rỗng. Đây là lỗi đầu vào và có thể được phát hiện trước khi gọi phụ thuộc.

Điểm khác biệt cốt lõi là mức độ hiểu biết của hệ thống. Với kết quả rỗng hợp lệ, hệ thống biết rằng không có bản ghi phù hợp tại thời điểm truy vấn. Với lỗi phụ thuộc, hệ thống không có kết luận đáng tin cậy về sự tồn tại của bản ghi.

| Tình huống | Điều hệ thống biết | Hành vi thường phù hợp |
|---|---|---|
| Bản ghi tồn tại | Đã tìm thấy dữ liệu. | Trả về dữ liệu theo hợp đồng. |
| Truy vấn thành công nhưng không có bản ghi | Không có dữ liệu phù hợp. | Trả kết quả rỗng hoặc lỗi not-found theo hợp đồng nghiệp vụ. |
| Timeout hoặc mất kết nối | Không xác định được dữ liệu. | Báo lỗi phụ thuộc, áp dụng retry có giới hạn nếu an toàn, hoặc trả trạng thái tạm thời không sẵn sàng. |
| Phụ thuộc trả lỗi xác thực hoặc cấu hình | Yêu cầu không thể thực hiện do cấu hình hoặc quyền. | Báo lỗi cấu hình/quyền, chuyển đến cơ chế xử lý phù hợp; không giả thành not-found. |
| Dữ liệu đầu vào sai | Yêu cầu không hợp lệ trước khi truy vấn. | Từ chối đầu vào và tránh gọi phụ thuộc. |

Một ví dụ về ánh xạ ở tầng HTTP là `404 Not Found` cho tài nguyên không tồn tại và `503 Service Unavailable` khi dịch vụ cần thiết tạm thời không sẵn sàng. Đây là lựa chọn phổ biến, không phải quy tắc bắt buộc cho mọi API: hợp đồng sản phẩm, chính sách bảo mật và kiến trúc có thể quy định mã phản hồi khác. Dù chọn cách biểu diễn nào, cần giữ sự khác biệt ngữ nghĩa giữa “không có” và “không thể kiểm tra”.

## Xác định hợp đồng trước khi viết kiểm thử

Trước khi bắt đầu Red–Green–Refactor, hãy trả lời các câu hỏi sau:

1. **Dữ liệu nào được xem là không tồn tại?** Ví dụ, truy vấn thành công nhưng không có hàng phù hợp, mã không tồn tại hoặc tài nguyên đã bị xóa.
2. **Phụ thuộc có thể thất bại theo những cách nào?** Timeout, mất kết nối, lỗi xác thực, giới hạn tốc độ, lỗi máy chủ, phản hồi sai định dạng hoặc lỗi giao thức.
3. **Lỗi nào có thể thử lại?** Một số lỗi mạng tạm thời có thể hồi phục; lỗi xác thực, đầu vào sai hoặc truy vấn không hợp lệ thường không thể giải quyết bằng retry.
4. **Nghiệp vụ cần kết quả nào?** Trả dữ liệu, trả rỗng, từ chối, dùng dữ liệu dự phòng, trì hoãn thao tác hay yêu cầu người dùng thử lại.
5. **Nếu không biết thao tác đã hoàn thành hay chưa thì sao?** Điều này đặc biệt quan trọng với thao tác ghi hoặc thanh toán có thể đã được xử lý ở phía dịch vụ dù phản hồi bị mất.
6. **Thông tin nào được phép hiển thị?** Người dùng thường cần biết thao tác chưa thể hoàn tất; chi tiết kết nối, SQL hoặc thông tin xác thực thuộc log nội bộ.

Hợp đồng phải mô tả kết quả có thể quan sát từ góc nhìn của thành phần gọi. Không nên buộc lớp nghiệp vụ phụ thuộc vào một ngoại lệ cụ thể của driver cơ sở dữ liệu hoặc thư viện HTTP. Adapter ở ranh giới hạ tầng có trách nhiệm chuyển lỗi kỹ thuật thành kiểu lỗi ổn định mà nghiệp vụ hiểu được.

## Ví dụ TDD: tra cứu sản phẩm

Giả sử hệ thống có quy tắc sau:

- Mã sản phẩm hợp lệ và có bản ghi thì trả về sản phẩm.
- Mã hợp lệ nhưng không có bản ghi thì phát sinh `ProductNotFoundException` vì trường hợp này là tra cứu bắt buộc.
- Nếu kho sản phẩm không sẵn sàng, phát sinh `ProductStoreUnavailableException` để bên gọi biết không thể hoàn tất truy vấn.
- Mã `null` hoặc rỗng bị từ chối trước khi gọi kho dữ liệu.

Đây là hợp đồng của ví dụ. Với một chức năng tìm kiếm tùy chọn, nhóm có thể chọn trả `Optional.empty()` thay vì phát sinh ngoại lệ not-found. Điều quan trọng là lựa chọn phải rõ ràng và được kiểm thử nhất quán.

### Xác định các trường hợp kiểm thử

| Trường hợp | Kết quả mong đợi | Điều cần bảo vệ |
|---|---|---|
| Mã hợp lệ, có sản phẩm | Trả đúng sản phẩm. | Dữ liệu được chuyển đến bên gọi. |
| Mã hợp lệ, không có sản phẩm | `ProductNotFoundException`. | Kết quả rỗng được hiểu là không tồn tại. |
| Kho dữ liệu timeout hoặc mất kết nối | `ProductStoreUnavailableException`. | Không biến lỗi hạ tầng thành not-found. |
| Mã `null` hoặc rỗng | `IllegalArgumentException`. | Không gọi kho dữ liệu với đầu vào sai. |

### Viết kiểm thử cho trường hợp không tìm thấy

Trước hết định nghĩa cổng truy cập dữ liệu và kiểu dữ liệu mà dịch vụ cần. Ví dụ dưới đây giả định Java 17 và JUnit 5:

```java
import java.util.Optional;

interface ProductRepository {
    Optional<Product> findById(String id);
}

record Product(String id, String name) {}

final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String id) {
        super("Product not found: " + id);
    }
}

final class ProductStoreUnavailableException extends RuntimeException {
    ProductStoreUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Viết kiểm thử cho trường hợp không có bản ghi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;

import org.junit.jupiter.api.Test;

class ProductCatalogServiceTest {
    @Test
    void returnsProductWhenRepositoryFindsIt() {
        Product expected = new Product("P-100", "Keyboard");
        ProductRepository repository = id -> Optional.of(expected);
        ProductCatalogService service = new ProductCatalogService(repository);

        assertEquals(expected, service.getRequired("P-100"));
    }

    @Test
    void reportsNotFoundWhenRepositoryReturnsEmpty() {
        ProductRepository repository = id -> Optional.empty();
        ProductCatalogService service = new ProductCatalogService(repository);

        ProductNotFoundException error = assertThrows(
                ProductNotFoundException.class,
                () -> service.getRequired("P-404")
        );

        assertEquals("Product not found: P-404", error.getMessage());
    }
}
```

Ở bước Red, kiểm thử sẽ chưa biên dịch nếu lớp dịch vụ chưa có. Sau khi tạo khung tối thiểu, kiểm thử cần thất bại đúng vì hành vi chưa được triển khai. Khi triển khai, dịch vụ chuyển `Optional.empty()` thành lỗi not-found theo hợp đồng.

### Triển khai hành vi tìm kiếm bắt buộc

```java
import java.util.Objects;

final class ProductCatalogService {
    private final ProductRepository repository;

    ProductCatalogService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Product getRequired(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product id must not be blank");
        }

        return repository.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
    }
}
```

`Optional.empty()` là kết quả truy vấn hợp lệ và được ánh xạ thành `ProductNotFoundException`. Nếu `findById` phát sinh `ProductStoreUnavailableException`, ngoại lệ đó đi qua tầng dịch vụ vì chưa có kết luận rằng sản phẩm không tồn tại. Adapter của repository cần chuyển lỗi kỹ thuật từ driver hoặc client thành `ProductStoreUnavailableException` theo hợp đồng.

### Viết kiểm thử cho phụ thuộc thất bại

Tạo một stub ném lỗi phụ thuộc:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

class ProductCatalogDependencyFailureTest {
    @Test
    void preservesUnavailableFailureInsteadOfReportingNotFound() {
        ProductStoreUnavailableException failure =
                new ProductStoreUnavailableException(
                        "Product store timed out",
                        new TimeoutException("Read timed out")
                );

        ProductRepository repository = id -> {
            throw failure;
        };
        ProductCatalogService service = new ProductCatalogService(repository);

        ProductStoreUnavailableException error = assertThrows(
                ProductStoreUnavailableException.class,
                () -> service.getRequired("P-100")
        );

        assertSame(failure, error);
    }
}
```

Kiểm thử này bảo vệ một điểm quan trọng: khi phụ thuộc thất bại, dịch vụ không được trả `ProductNotFoundException`. Nếu sau này ai đó thêm `catch (Exception)` rồi chuyển mọi lỗi thành not-found, kiểm thử sẽ phát hiện thay đổi sai hợp đồng. Trong hệ thống cần bổ sung ngữ cảnh, có thể bọc ngoại lệ bằng một ngoại lệ ứng dụng và giữ nguyên nguyên nhân qua `cause`; khi đó assertion nên kiểm tra kiểu lỗi ứng dụng và nguyên nhân thay vì yêu cầu cùng một đối tượng ngoại lệ.

### Kiểm thử đầu vào không hợp lệ và tránh gọi phụ thuộc

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ProductCatalogInputTest {
    @Test
    void rejectsBlankIdBeforeCallingRepository() {
        AtomicInteger calls = new AtomicInteger();
        ProductRepository repository = id -> {
            calls.incrementAndGet();
            return Optional.empty();
        };
        ProductCatalogService service = new ProductCatalogService(repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.getRequired("  ")
        );
        assertEquals(0, calls.get());
    }
}
```

`AtomicInteger` ở đây đóng vai trò spy nhỏ để quan sát số lần gọi repository. Kiểm thử xác nhận đầu vào sai bị chặn ngay tại ranh giới dịch vụ, tránh một truy vấn không cần thiết. Trong dự án có Mockito, có thể dùng `verifyNoInteractions` hoặc `verify(repository, never()).findById(...)`; chỉ nên thêm thư viện mock khi nó giúp kiểm thử rõ hơn.

## Khi dữ liệu không tồn tại là kết quả bình thường

Không phải mọi trường hợp không tìm thấy đều cần ngoại lệ. Cách biểu diễn phụ thuộc vào ý nghĩa nghiệp vụ:

| Nhu cầu | Hợp đồng có thể chọn | Ví dụ |
|---|---|---|
| Tài nguyên bắt buộc phải tồn tại | Trả dữ liệu hoặc phát sinh not-found. | Mở chi tiết đơn hàng theo mã. |
| Tra cứu tùy chọn | Trả `Optional.empty()` khi không có. | Tìm cấu hình ghi đè; nếu không có thì dùng cấu hình mặc định. |
| Tìm kiếm nhiều kết quả | Trả danh sách rỗng khi không có kết quả. | Tìm sản phẩm theo từ khóa chưa khớp sản phẩm nào. |
| Quan hệ có thể vắng mặt | Trả giá trị rỗng theo mô hình dữ liệu. | Hồ sơ chưa khai báo ảnh đại diện. |

Ví dụ, chức năng tìm sản phẩm theo từ khóa thường trả danh sách rỗng nếu không có kết quả. Không nên phát sinh lỗi hệ thống chỉ vì một truy vấn hợp lệ không khớp bản ghi nào. Ngược lại, nếu chức năng mở một đơn hàng cụ thể và đơn hàng không tồn tại, not-found có thể là kết quả đúng của hợp đồng.

Một quy tắc quan trọng là **không dùng `null` để biểu diễn lẫn lộn dữ liệu không tồn tại và lỗi phụ thuộc**. `null` không cho biết vì sao không có kết quả, dễ tạo `NullPointerException` và làm người gọi phải đoán ý nghĩa. Dùng `Optional`, danh sách rỗng, kiểu kết quả có phân loại hoặc ngoại lệ ứng dụng theo hợp đồng.

## Xử lý các loại lỗi phụ thuộc

Không phải mọi lỗi từ phụ thuộc đều có cùng khả năng hồi phục. Phân loại lỗi giúp quyết định có retry, trả lỗi, dùng fallback hay dừng xử lý.

| Loại lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Tạm thời | Timeout, kết nối bị reset, HTTP 503. | Có thể retry có giới hạn nếu thao tác an toàn và còn trong deadline. |
| Giới hạn tốc độ | HTTP 429 hoặc thông tin retry-after. | Tuân thủ thời gian chờ được cung cấp và giới hạn retry. |
| Xác thực/phân quyền | HTTP 401/403, thông tin xác thực hết hạn. | Sửa quyền hoặc thông tin xác thực; retry mù không giải quyết được. |
| Đầu vào không hợp lệ | HTTP 400, vi phạm schema hoặc tham số sai. | Từ chối yêu cầu hoặc sửa dữ liệu; không retry cùng đầu vào. |
| Không tồn tại | HTTP 404 hoặc truy vấn không có bản ghi. | Trả kết quả not-found nếu phù hợp với hợp đồng. |
| Lỗi hợp đồng/phản hồi | JSON sai schema, trường bắt buộc thiếu, kiểu dữ liệu không đúng. | Báo lỗi tích hợp, ghi nhận chi tiết an toàn và xử lý theo chính sách. |

Mã HTTP chỉ là ví dụ; client thư viện hoặc hệ thống nội bộ có thể dùng loại lỗi riêng. Adapter cần chuẩn hóa những lỗi này thành kiểu lỗi phù hợp với ứng dụng, đồng thời giữ nguyên nguyên nhân kỹ thuật cho log và điều tra.

### Retry có giới hạn

Retry có thể giúp vượt qua lỗi tạm thời, nhưng mỗi lần thử lại đều tiêu tốn thời gian và tải thêm lên hệ thống. Một chính sách retry cần xác định:

- Chỉ retry các lỗi được phân loại là tạm thời.
- Giới hạn số lần thử và tổng thời gian bằng deadline của yêu cầu.
- Dùng backoff tăng dần và jitter để nhiều client không đồng loạt gọi lại.
- Tôn trọng `Retry-After` nếu giao thức cung cấp.
- Ghi log số lần thử và kết quả cuối cùng mà không ghi bí mật.
- Dừng retry khi hết deadline hoặc lỗi thuộc loại không thể hồi phục bằng cách thử lại.

Với truy vấn đọc idempotent, retry có thể an toàn hơn, nhưng vẫn cần cân nhắc tải và deadline. Với thao tác ghi, timeout có thể xảy ra sau khi phía server đã thực hiện thao tác nhưng trước khi client nhận phản hồi. Gửi lại lệnh ghi có thể tạo đơn hàng hoặc khoản thanh toán trùng. Cần dùng idempotency key, kiểm tra trạng thái thao tác hoặc một giao thức bảo đảm tính lặp an toàn trước khi retry.

### Fallback và dữ liệu dự phòng

Fallback chỉ phù hợp khi nghiệp vụ xác định rõ kết quả thay thế nào có thể chấp nhận. Ví dụ, trang thông tin sản phẩm có thể hiển thị dữ liệu cache cũ nếu người dùng được thông báo về độ mới của dữ liệu và nghiệp vụ cho phép. Một quyết định tồn kho hoặc số dư tài khoản thường không thể tự suy đoán từ dữ liệu cũ mà không đánh giá rủi ro.

Không dùng fallback để biến lỗi phụ thuộc thành một kết quả có vẻ thành công nhưng sai nghĩa. Nếu không có dữ liệu đáng tin, hãy trả trạng thái không thể hoàn tất hoặc yêu cầu thử lại theo hợp đồng. Khi dùng cache, kiểm thử cả dữ liệu cache còn hạn, hết hạn, không có cache và cache không truy cập được.

### Circuit breaker và giới hạn tài nguyên

Khi phụ thuộc liên tục lỗi, circuit breaker có thể tạm ngừng gửi yêu cầu mới để tránh làm hệ thống quá tải và cho phụ thuộc thời gian hồi phục. Cần xác định rõ trạng thái đóng, mở và bán mở, thời gian chờ, số lần lỗi và cách khôi phục. Kiểm thử phải xác nhận rằng khi circuit mở, ứng dụng trả lỗi không sẵn sàng hoặc dùng fallback đã được phê duyệt; nó không được giả lập kết quả not-found.

Timeout cũng là một phần của hợp đồng vận hành. Nếu không có timeout, một request có thể giữ thread hoặc tài nguyên vô thời hạn. Hãy đặt timeout phù hợp với deadline của luồng gọi và kiểm thử hành vi khi timeout xảy ra.

## Kiểm thử các nhánh lỗi bằng test double

Test double giúp mô phỏng các kết quả khó hoặc không ổn định khi phụ thuộc thật đang hoạt động. Với ví dụ repository ở trên:

- **Stub trả dữ liệu:** trả `Optional.of(product)` để kiểm tra đường đi thành công.
- **Stub trả rỗng:** trả `Optional.empty()` để kiểm tra not-found.
- **Stub ném lỗi:** ném `ProductStoreUnavailableException` để kiểm tra timeout hoặc mất kết nối.
- **Fake repository:** dùng `Map` trong bộ nhớ để kiểm thử quy tắc tra cứu trên tập dữ liệu có kiểm soát.
- **Spy:** đếm số lần gọi để xác nhận đầu vào không hợp lệ không kích hoạt phụ thuộc hoặc retry có đúng giới hạn.

Một fake repository đơn giản:

```java
import java.util.Map;
import java.util.Optional;

final class InMemoryProductRepository implements ProductRepository {
    private final Map<String, Product> products;

    InMemoryProductRepository(Map<String, Product> products) {
        this.products = Map.copyOf(products);
    }

    @Override
    public Optional<Product> findById(String id) {
        return Optional.ofNullable(products.get(id));
    }
}
```

Fake này phù hợp để kiểm thử nghiệp vụ trên dữ liệu trong bộ nhớ. Nó không chứng minh truy vấn SQL, ánh xạ dữ liệu hoặc xử lý mất kết nối của adapter cơ sở dữ liệu hoạt động đúng. Những hành vi đó cần kiểm thử tích hợp với cơ sở dữ liệu thử nghiệm hoặc một môi trường tương đương.

Không nên mock mọi chi tiết nội bộ. Nếu mục tiêu là xác nhận `ProductCatalogService` phân biệt empty với unavailable, một stub repository là đủ. Nếu mục tiêu là xác nhận repository thật chuyển lỗi driver thành `ProductStoreUnavailableException`, cần kiểm thử adapter tại ranh giới tích hợp.

## Thiết kế kiểm thử tích hợp cho ranh giới phụ thuộc

Kiểm thử đơn vị với stub xác nhận cách dịch vụ phản ứng trước những kết quả đã định trước. Kiểm thử tích hợp xác nhận adapter thật chuyển đổi kết quả từ công nghệ bên ngoài thành hợp đồng ứng dụng. Với repository, nên có các tình huống:

1. Bản ghi có tồn tại được ánh xạ đúng thành `Product`.
2. Truy vấn thành công nhưng không có hàng được ánh xạ thành `Optional.empty()`.
3. Lỗi kết nối hoặc timeout được chuyển thành ngoại lệ phụ thuộc đã quy định.
4. Phản hồi hoặc dữ liệu lưu trữ không đúng schema được nhận diện như lỗi tích hợp.
5. Tài nguyên được đóng và kết nối được giải phóng khi có lỗi.

Không cần ép kiểm thử đơn vị phải khởi động cơ sở dữ liệu thật. Tách cấp kiểm thử giúp vòng Red–Green–Refactor nhanh, trong khi kiểm thử tích hợp vẫn xác nhận được các giả định về SQL, driver, serialization và giao thức.

## Những trường hợp biên cần làm rõ

Khi xây dựng kiểm thử cho dữ liệu vắng mặt hoặc phụ thuộc thất bại, hãy xem xét thêm:

- **Mã không tồn tại và mã sai định dạng:** một mã hợp lệ nhưng không có bản ghi khác với một mã vi phạm định dạng.
- **Bản ghi bị xóa giữa các bước:** kết quả tra cứu ban đầu có thể không còn đúng khi thực hiện thao tác tiếp theo. Xác định lại dữ liệu tại thời điểm cần bảo đảm tính nhất quán.
- **Quyền truy cập:** người dùng không có quyền xem bản ghi không nhất thiết phải nhận cùng kết quả với người dùng được phép. Một số hệ thống cố ý trả not-found để không tiết lộ sự tồn tại của tài nguyên; đây là chính sách bảo mật cần được ghi rõ.
- **Dữ liệu cache cũ:** bản ghi có thể đã bị xóa hoặc cập nhật ở nguồn chính nhưng cache chưa đồng bộ. Xác định mức nhất quán và thời gian sống được chấp nhận.
- **Phản hồi rỗng sai hợp đồng:** một dịch vụ trả body rỗng hoặc `null` do lỗi giao thức không tự động có nghĩa tài nguyên không tồn tại.
- **Nhiều phụ thuộc:** một luồng có thể nhận dữ liệu từ nhiều dịch vụ. Xác định rõ phần nào bắt buộc, phần nào tùy chọn và khi một phụ thuộc lỗi thì có được trả kết quả từng phần hay không.
- **Timeout sau khi thao tác đã hoàn tất:** đặc biệt quan trọng với ghi dữ liệu, gửi thông báo hoặc thanh toán; cần truy vấn trạng thái hoặc khóa idempotency trước khi gửi lại.
- **Lỗi lặp lại sau retry:** xác nhận số lần thử tối đa, tổng thời gian và lỗi cuối cùng được trả cho bên gọi.

## Quy trình thực hành TDD cho nhánh lỗi

1. **Mô tả kết quả quan sát được.** Viết rõ đầu vào, trạng thái phụ thuộc và kết quả mà bên gọi phải nhận.
2. **Tách từng tình huống.** Có dữ liệu, không có dữ liệu, lỗi tạm thời, lỗi vĩnh viễn và đầu vào không hợp lệ cần các kiểm thử riêng.
3. **Xác nhận oracle.** Đối chiếu kết quả với yêu cầu nghiệp vụ và hợp đồng của phụ thuộc. Không suy ra “không tồn tại” chỉ từ một lỗi kết nối.
4. **Viết test double.** Tạo stub trả dữ liệu, trả rỗng hoặc ném ngoại lệ để mô phỏng từng nhánh một cách tái lập.
5. **Chạy Red.** Xác nhận kiểm thử thất bại vì hành vi chưa được triển khai, không phải do môi trường hoặc test double được cấu hình sai.
6. **Viết mã tối thiểu.** Ánh xạ từng kết quả thành hành vi đã thống nhất; giữ lỗi kỹ thuật tách biệt với kết quả nghiệp vụ.
7. **Chạy Green và Refactor.** Chạy kiểm thử mục tiêu, sau đó cải thiện tên ngoại lệ, ranh giới adapter và cách quản lý phụ thuộc trong khi giữ bộ kiểm thử đạt.
8. **Kiểm thử tích hợp tại ranh giới.** Xác nhận adapter thật phân biệt không có dữ liệu với lỗi kết nối, timeout và phản hồi sai.
9. **Kiểm tra vận hành.** Nếu có retry, timeout, fallback hoặc circuit breaker, kiểm thử giới hạn, deadline và tính an toàn của thao tác lặp.

## Những sai lầm thường gặp

- **Bắt mọi ngoại lệ rồi trả not-found:** che giấu lỗi hạ tầng và khiến bên gọi hiểu sai trạng thái dữ liệu. Chỉ chuyển kết quả empty hợp lệ thành not-found.
- **Trả danh sách rỗng khi dịch vụ lỗi:** làm mất khác biệt giữa “không có kết quả” và “không thể tìm kiếm”. Dùng kiểu lỗi hoặc kết quả có phân loại.
- **Retry mọi lỗi:** làm tăng tải và không sửa được lỗi đầu vào, quyền hoặc cấu hình. Chỉ retry lỗi tạm thời và có giới hạn.
- **Retry thao tác ghi không có idempotency:** có thể tạo tác dụng phụ trùng lặp khi phản hồi đầu tiên bị mất. Dùng khóa idempotency hoặc kiểm tra trạng thái trước khi thử lại.
- **Dùng cache cũ mà không có quy tắc:** có thể trả thông tin sai về tồn kho, quyền hoặc số dư. Chỉ dùng fallback khi nghiệp vụ cho phép và có tiêu chí độ mới.
- **Mock cả tầng tích hợp:** kiểm thử đơn vị có thể đạt nhưng adapter thật vẫn xử lý sai SQL hoặc giao thức. Bổ sung kiểm thử tích hợp tại ranh giới.
- **Dùng `null` cho nhiều trạng thái:** người gọi không biết đó là không có dữ liệu, lỗi hay lỗi lập trình. Dùng `Optional`, danh sách rỗng hoặc ngoại lệ có ý nghĩa theo hợp đồng.
- **Không kiểm tra đầu vào trước khi gọi phụ thuộc:** tạo request vô ích và làm khó phân biệt lỗi đầu vào với lỗi hạ tầng. Kiểm tra tiền điều kiện ở ranh giới phù hợp.

Khi TDD bao phủ cả kết quả thành công, dữ liệu không tồn tại, đầu vào sai và lỗi phụ thuộc, hành vi của hệ thống trở nên rõ ràng hơn. Các test double tạo phản hồi nhanh cho từng nhánh; kiểm thử tích hợp xác nhận adapter thật; chính sách retry, timeout và fallback được kiểm chứng theo hợp đồng. Nhờ đó, ứng dụng không nhầm một sự cố tạm thời thành dữ liệu vắng mặt và có thể xử lý lỗi theo cách nhất quán, an toàn.
