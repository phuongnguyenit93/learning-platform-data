# Đánh giá hai đoạn mã giống nhau trước khi quyết định hợp nhất

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **giống nhau về cú pháp** với **giống nhau về ý nghĩa nghiệp vụ**.
- So sánh hai đoạn code theo input, output, invariant, thời điểm áp dụng, owner, lý do thay đổi và contract của caller.
- Nhận diện trường hợp duplication thật sự và trường hợp chỉ trùng hình thức.
- Dùng test, lịch sử Git, caller, dữ liệu và đặc tả để kiểm chứng giả thuyết trước khi tạo abstraction chung.
- Quyết định hợp nhất, giữ riêng, chia sẻ một phần hoặc trì hoãn để điều tra thêm.
- Chọn đúng nơi sở hữu policy, value object hoặc helper; tránh tạo common utility không có owner.
- Lập kế hoạch chuyển caller theo từng bước, giữ compatibility và loại bỏ code cũ sau khi xác minh.
- Viết review comment giải thích bằng chứng, trade-off và điều kiện khiến quyết định thay đổi.
- Đánh giá chi phí của duplication so với chi phí coupling do abstraction chung tạo ra.

## 1. Vì sao hai đoạn mã giống nhau chưa chắc là cùng một quy tắc?

Trong review, ta thường thấy hai method có cùng cấu trúc điều kiện, cùng một phép tính hoặc cùng vài dòng xử lý. Phản ứng nhanh là đề nghị trích một helper hoặc tạo module common để tránh copy/paste.

Đó có thể là quyết định đúng nếu hai đoạn code biểu diễn cùng một khái niệm, cùng invariant và có cùng lý do thay đổi. Nhưng hai đoạn code có cú pháp giống nhau cũng có thể thuộc hai bounded context, dùng những khái niệm khác nhau hoặc thay đổi theo hai chính sách độc lập.

Ví dụ, cả token và subscription đều có field ngày hết hạn. Một đoạn code kiểm tra thời điểm hết hạn có thể trông giống đoạn code kia, nhưng:

- Token có thể hết hạn tại một thời điểm chính xác theo UTC.
- Subscription có thể còn hiệu lực đến hết ngày theo timezone của tenant.
- Token được kiểm tra trong mỗi request xác thực.
- Subscription được kiểm tra theo lịch gia hạn hoặc billing cycle.
- Token có thể bị thu hồi ngay lập tức; subscription có thể có grace period.
- Hai khái niệm có owner và hậu quả sai khác nhau.

Nếu gộp chúng thành một hàm chung chỉ vì đều có từ expiresAt, abstraction có thể che giấu khác biệt quan trọng.

**Quyết định hợp nhất phải dựa trên semantics và ownership, không dựa trên số dòng giống nhau.**

Ngược lại, nếu hai đoạn code thực sự thực thi cùng một hợp đồng, được sửa vì cùng một lý do và phải luôn nhất quán, giữ hai bản sao có thể tạo nguy cơ lệch behavior. Khi đó, hợp nhất có thể giảm Shotgun Surgery và chi phí bảo trì.

## 2. Bốn dạng giống nhau cần phân biệt

| Dạng | Đặc điểm | Hướng quyết định ban đầu |
| --- | --- | --- |
| **Trùng cú pháp** | Cấu trúc hoặc dòng code giống nhau | Điều tra semantics trước |
| **Trùng thuật toán** | Cùng cách tính nhưng áp dụng cho khái niệm khác nhau | Có thể chia sẻ thuật toán thuần, giữ policy riêng |
| **Trùng quy tắc nghiệp vụ** | Cùng invariant, cùng điều kiện và cùng ý nghĩa | Cân nhắc một owner/policy chung |
| **Trùng do framework/boilerplate** | Cùng mẫu wiring, mapping hoặc adapter | Dùng abstraction ở đúng tầng nếu giảm chi phí |

Một đoạn code có thể đồng thời thuộc nhiều dạng. Ví dụ hai adapter cùng chuyển response HTTP sang DTO có thể trùng boilerplate nhưng không nhất thiết chia sẻ domain policy.

### 2.1. Trùng cú pháp

Hai đoạn cùng có:

- Một điều kiện if.
- Một vòng lặp.
- Một chuỗi trim/uppercase.
- Một phép tính nhân tỷ lệ.
- Một cấu trúc try/catch.

Sự giống nhau này chỉ cho biết hình thức. Nó không nói chúng có cùng invariant hay owner.

### 2.2. Trùng thuật toán

Hai module có thể dùng cùng thuật toán thuần nhưng trên dữ liệu khác nhau. Ví dụ, cả hai sắp xếp danh sách theo thứ tự tăng dần. Nếu thuật toán thực sự tổng quát và có semantics ổn định, dùng thư viện hoặc helper có thể hợp lý.

Nhưng đừng nhầm thuật toán chung với policy nghiệp vụ. Hàm tính ngày có thể dùng cùng phép so sánh nhưng khác quy tắc timezone và grace period.

### 2.3. Trùng quy tắc nghiệp vụ

Đây là trường hợp đáng cân nhắc hợp nhất nhất. Hai nơi cùng trả lời một câu hỏi nghiệp vụ, chẳng hạn:

- Mã SKU có hợp lệ theo cùng một định dạng không?
- Coupon có được áp dụng theo cùng một policy version không?
- Một giao dịch có thỏa cùng invariant trước khi commit không?

Cần chứng minh hai nơi thật sự phải thay đổi cùng nhau. Nếu chỉ tình cờ cho kết quả giống ở một số input, chưa đủ.

### 2.4. Trùng boilerplate

Framework có thể yêu cầu nhiều adapter cùng cấu trúc. Chia sẻ một base class hoặc helper có thể giảm lặp, nhưng cần xem lifecycle, extension point và dependency direction. Một abstraction framework quá tổng quát có thể khiến mọi adapter phải mang theo behavior không liên quan.

## 3. Một bộ câu hỏi để so sánh hai đoạn code

Đặt hai đoạn code cạnh nhau và trả lời từng câu hỏi. Nếu chưa có câu trả lời, ghi là unknown thay vì suy đoán.

| Chiều so sánh | Câu hỏi cần trả lời |
| --- | --- |
| Khái niệm | Hai đoạn đang xử lý cùng một khái niệm domain hay hai khái niệm khác nhau? |
| Input | Kiểu dữ liệu và ý nghĩa của từng input có giống nhau không? |
| Output | Kết quả có cùng ý nghĩa, đơn vị và contract không? |
| Invariant | Những điều kiện nào luôn phải đúng ở cả hai nơi? |
| Boundary | Ngưỡng, null, empty, timezone, rounding và overflow có giống nhau không? |
| Thời điểm | Quy tắc được đánh giá tại thời điểm nào? Có snapshot/version không? |
| Owner | Ai quyết định và chịu trách nhiệm thay đổi quy tắc? |
| Lý do thay đổi | Hai đoạn có thay đổi vì cùng một yêu cầu không? |
| Caller | Consumer có kỳ vọng khác nhau về exception, side effect hoặc ordering không? |
| Test | Cùng một bộ test có thể áp dụng cho cả hai mà không làm sai semantics không? |
| Lịch sử | Hai đoạn thường thay đổi cùng nhau hay độc lập? |
| Tương lai | Roadmap có khả năng làm hai quy tắc phân kỳ không? |
| Chi phí | Chi phí duy trì hai bản sao có lớn hơn coupling do abstraction chung không? |

Không nhất thiết hai đoạn phải có cùng tên biến hoặc cấu trúc để là cùng policy. Cũng không nên gộp chỉ vì chúng đang có cùng output. Ý nghĩa và invariant quan trọng hơn hình thức.

## 4. Tình huống 1: Hai kiểm tra hết hạn giống nhau nhưng semantics khác

Một hệ thống SaaS có hai khái niệm:

- **Session token:** token có thời điểm hết hạn chính xác; request không được chấp nhận khi thời điểm hiện tại bằng hoặc sau expiresAt.
- **Subscription:** subscription có ngày hết hạn theo lịch của tenant; khách hàng được sử dụng đến hết ngày đó và chỉ bị xem là hết hạn từ ngày tiếp theo.

Hai đoạn code có thể trông gần giống nhau nhưng contract khác nhau.

### 4.1. Kiểm tra token

~~~java
import java.time.Instant;

final class SessionTokenPolicy {
    boolean isExpired(Instant expiresAt, Instant now) {
        return !now.isBefore(expiresAt);
    }
}
~~~

Contract:

- expiresAt là một thời điểm tuyệt đối.
- now được truyền vào để test có thể cố định.
- Tại đúng thời điểm expiresAt, token đã hết hạn.
- Quy tắc không phụ thuộc timezone hiển thị của tenant.

### 4.2. Kiểm tra subscription

~~~java
import java.time.LocalDate;

final class SubscriptionPolicy {
    boolean isExpired(LocalDate expiresOn, LocalDate tenantToday) {
        return expiresOn.isBefore(tenantToday);
    }
}
~~~

Contract:

- expiresOn là ngày theo lịch nghiệp vụ.
- tenantToday đã được tính theo timezone của tenant.
- Subscription còn hiệu lực trong chính ngày expiresOn.
- Chỉ sang ngày kế tiếp mới được xem là hết hạn.

### 4.3. Vì sao không nên ép thành một hàm isExpired chung?

Tên method giống nhau, nhưng hai hàm dùng kiểu thời gian và boundary khác nhau. Nếu ép thành một helper nhận Object hoặc chuyển cả hai về timestamp tùy tiện, caller phải biết thêm chi tiết để chọn mode. Abstraction khi đó che giấu semantics thay vì làm chúng rõ hơn.

Có thể chia sẻ một helper chuyển Instant sang LocalDate theo ZoneId nếu nhiều nơi cần cùng phép chuyển đổi kỹ thuật. Nhưng policy hết hạn của token và subscription vẫn nên có tên, owner và test riêng.

### 4.4. Bằng chứng cần thu thập

- Tài liệu/API contract của token.
- Quy tắc billing/subscription theo tenant timezone.
- Caller nào kiểm tra token và caller nào kiểm tra subscription.
- Test tại đúng boundary expiresAt.
- Test tại ngày expiresOn và ngày tiếp theo.
- Quy tắc grace period, suspension hoặc revocation nếu có.

### 4.5. Quyết định

<badge color="success">GIỮ RIÊNG</badge>

Giữ hai policy riêng vì semantics và boundary khác nhau. Nếu có một phép chuyển đổi thời gian kỹ thuật thực sự dùng chung, có thể chia sẻ phép chuyển đổi đó ở tầng phù hợp.

## 5. Tình huống 2: Hai đoạn chuẩn hóa SKU thực sự cùng contract

Một hệ thống quản lý catalog có hai luồng:

- Nhân viên tạo sản phẩm qua màn hình quản trị.
- Hệ thống import catalog từ file đối tác.

Cả hai phải chuẩn hóa SKU theo một hợp đồng đã được xác nhận:

1. Loại bỏ khoảng trắng ở đầu và cuối.
2. Chuyển chữ cái ASCII sang uppercase theo Locale.ROOT.
3. Không xóa khoảng trắng bên trong.
4. Không tự bỏ dấu gạch nối.
5. Từ chối giá trị rỗng sau trim.
6. SKU đã chuẩn hóa là khóa dùng để tìm sản phẩm.

### 5.1. Implementation bị sao chép

~~~java
import java.util.Locale;

final class ProductAdminService {
    String normalizeSku(String rawSku) {
        if (rawSku == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = rawSku.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}

final class CatalogImportService {
    String normalizeSku(String rawSku) {
        if (rawSku == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = rawSku.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}
~~~

Hai implementation trùng cả thao tác, boundary và thông điệp lỗi. Nhưng chỉ nhìn code vẫn chưa đủ để khẳng định chúng phải hợp nhất. Cần xác nhận cùng contract từ catalog owner.

### 5.2. Kiểm tra lịch sử và test

Giả sử nhóm xác minh:

- Tài liệu catalog định nghĩa một chuẩn SKU duy nhất cho mọi nguồn nhập.
- Product admin và import đều gọi cùng repository lookup.
- Hai test suite có cùng expected cho null, empty, khoảng trắng và chữ thường.
- Một thay đổi trước đây phải sửa cả hai implementation.
- Không có bounded context nào yêu cầu giữ nguyên SKU thô theo nguồn đối tác.

Những bằng chứng này ủng hộ giả thuyết duplication thật.

### 5.3. Trích value object có contract rõ

~~~java
import java.util.Locale;
import java.util.Objects;

record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        String normalized = value.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        value = normalized;
    }

    static Sku from(String rawSku) {
        return new Sku(rawSku);
    }
}
~~~

Các service sử dụng cùng value object:

~~~java
final class ProductAdminService {
    Product create(String rawSku) {
        Sku sku = Sku.from(rawSku);
        return repository.create(sku);
    }
}

final class CatalogImportService {
    Product importProduct(PartnerRow row) {
        Sku sku = Sku.from(row.sku());
        return repository.findOrCreate(sku);
    }
}
~~~

Ví dụ lược bỏ repository field và các dependency khác để tập trung vào policy. Trong code thật, hai service vẫn có thể có orchestration khác nhau; chỉ contract SKU được chia sẻ.

### 5.4. Test contract chung

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SkuTest {
    @Test
    void trimsAndNormalizesAsciiCase() {
        assertEquals("AB-123", Sku.from("  ab-123  ").value());
    }

    @Test
    void keepsInternalHyphen() {
        assertEquals("AB-123", Sku.from("ab-123").value());
    }

    @Test
    void rejectsNull() {
        assertThrows(
            NullPointerException.class,
            () -> Sku.from(null)
        );
    }

    @Test
    void rejectsBlankAfterTrim() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Sku.from("   ")
        );
    }
}
~~~

Lưu ý: ví dụ dùng record constructor và Objects.requireNonNull nên null tạo NullPointerException, trong khi code cũ chủ động ném IllegalArgumentException. Nếu exception type là một phần contract mà caller đang dựa vào, refactor trên đã thay behavior và cần sửa constructor để giữ đúng exception cũ. Đây là lý do phải so sánh cả exception, không chỉ output thành công.

Một implementation giữ nguyên exception contract cũ có thể kiểm tra null trước:

~~~java
record Sku(String value) {
    Sku {
        if (value == null) {
            throw new IllegalArgumentException("sku is required");
        }

        value = value.trim().toUpperCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }
    }
}
~~~

### 5.5. Quyết định

<badge color="success">CÂN NHẮC HỢP NHẤT</badge>

Hợp nhất normalization thành một value object vì:

- Có một contract domain được xác nhận.
- Cùng owner và cùng lý do thay đổi.
- Cùng invariant và boundary.
- Test có thể dùng chung.
- Không kéo dependency giữa hai service.
- Abstraction có ý nghĩa domain, không chỉ là CommonUtils.normalize().

## 6. Tình huống 3: Hai công thức giống nhau nhưng một phần mới là chung

Giả sử hai module đều tính phí theo trọng lượng:

~~~java
long fee = weightGrams * ratePerGram;
~~~

Một module tính phí giao hàng đầu ra; module khác tính phí hoàn hàng. Cùng công thức chưa chắc cùng policy.

Có thể khác nhau ở:

- Trọng lượng tính theo kiện hay theo từng mặt hàng.
- Đơn vị đầu vào gram hay kilogram.
- Mức tối thiểu/tối đa.
- Phụ phí vùng xa.
- Hợp đồng với nhà vận chuyển.
- Ai chịu phí và thời điểm ghi nhận.
- Rounding và currency.
- Chính sách miễn phí theo campaign.

Có thể chia sẻ phép nhân số học thuần nếu cả hai dùng cùng đơn vị và rounding. Nhưng các policy quyết định rate, surcharge và payer có thể phải giữ riêng.

### 6.1. Chia sẻ thuật toán, giữ policy

~~~java
final class WeightChargeMath {
    long multiplyExact(long weightGrams, long ratePerGram) {
        if (weightGrams < 0 || ratePerGram < 0) {
            throw new IllegalArgumentException("negative input");
        }
        return Math.multiplyExact(weightGrams, ratePerGram);
    }
}
~~~

Mỗi policy vẫn quyết định cách lấy weight và rate:

~~~java
final class OutboundShippingPolicy {
    long calculate(Parcel parcel, CarrierRate rate, WeightChargeMath math) {
        long base = math.multiplyExact(
            parcel.billableWeightGrams(),
            rate.ratePerGram()
        );
        return base + rate.remoteAreaSurcharge();
    }
}

final class ReturnShippingPolicy {
    long calculate(ReturnCase returnCase, ReturnRate rate, WeightChargeMath math) {
        long base = math.multiplyExact(
            returnCase.returnWeightGrams(),
            rate.ratePerGram()
        );
        return base + rate.pickupSurcharge();
    }
}
~~~

Ví dụ này chỉ phù hợp nếu phép nhân và đơn vị thật sự chung. Nếu mỗi bên có overflow policy, rounding hoặc currency khác nhau, ngay cả helper toán học cũng cần được thiết kế theo contract cụ thể.

## 7. Cân bằng duplication với coupling

Hợp nhất code giảm duplication nhưng tạo dependency mới. Cần so sánh cả hai loại chi phí.

| Giữ riêng | Hợp nhất |
| --- | --- |
| Có thể thay đổi độc lập | Một thay đổi policy được áp dụng nhất quán |
| Không tạo dependency mới | Có thể giảm copy/paste và Shotgun Surgery |
| Có nguy cơ hai bản sao lệch nhau | Có nguy cơ một abstraction phục vụ nhiều semantics |
| Mỗi module kiểm soát release riêng | Các consumer có thể bị ảnh hưởng cùng lúc |
| Có thể lặp test | Có thể dùng contract test chung |
| Sửa rule cần tìm nhiều nơi | Thay đổi chung có một owner rõ |
| Khác biệt domain dễ thể hiện | Khác biệt có thể bị giấu trong flag/parameter |

Không có lựa chọn luôn tốt hơn. Quyết định cần dựa trên mức độ đồng nhất hiện tại và khả năng thay đổi trong tương lai.

### 7.1. Chi phí của duplication

- Một bug fix phải sửa nhiều nơi.
- Test không bảo vệ cùng một rule.
- Một bản sao bị bỏ sót.
- Người mới không biết bản nào là authoritative.
- Review khó phát hiện khác biệt nhỏ.
- Một policy có nhiều owner không rõ.

### 7.2. Chi phí của abstraction chung

- Thay đổi ở một context có thể ảnh hưởng context khác.
- Helper nhận quá nhiều flag hoặc mode.
- Dependency direction bị đảo.
- Module common trở thành nơi chứa mọi thứ.
- Consumer phải nâng version cùng lúc.
- Một abstraction có nhiều điều kiện để phục vụ các semantics khác nhau.
- Test của abstraction không thể thể hiện rõ contract từng caller.

### 7.3. Khi duplication có thể rẻ hơn abstraction

Giữ hai đoạn riêng có thể hợp lý nếu:

- Chúng thay đổi vì hai yêu cầu độc lập.
- Chúng thuộc hai bounded context.
- Cùng cú pháp nhưng khác invariant.
- Chi phí sửa bản sao thấp và ít xảy ra.
- Abstraction chung cần nhiều flag để phân biệt behavior.
- Release độc lập là yêu cầu quan trọng.
- Chưa đủ bằng chứng rằng chúng sẽ cần đồng nhất.

Duplication không phải lúc nào cũng là smell cần loại bỏ. Điều cần tránh là duplication của cùng một quyết định nghiệp vụ bị phân tán và dễ lệch.

## 8. Chọn nơi sở hữu abstraction

Khi quyết định hợp nhất, câu hỏi tiếp theo là: code chung thuộc về đâu?

### 8.1. Domain value object

Phù hợp khi abstraction biểu diễn khái niệm có invariant riêng, như Sku, Money, EmailAddress hoặc Percentage.

Ưu điểm:

- Tên thể hiện semantics.
- Có thể bảo vệ invariant tại constructor/factory.
- Caller dùng type có ý nghĩa thay vì primitive không rõ.

Cần tránh biến value object thành nơi chứa I/O hoặc policy không thuộc khái niệm đó.

### 8.2. Domain policy/service

Phù hợp khi quy tắc cần nhiều input hoặc kết hợp nhiều khái niệm nhưng vẫn có một owner nghiệp vụ rõ.

Ví dụ CouponEligibilityPolicy có thể nhận coupon, customer segment và evaluation date. Không cần ép logic vào entity nếu rule phụ thuộc nhiều aggregate.

### 8.3. Application service

Phù hợp với orchestration của use case. Nó điều phối repository, gateway và policy. Không nên đưa một thuật toán thuần dùng chung vào application service nếu domain layer cần sử dụng mà không được phụ thuộc ngược.

### 8.4. Infrastructure/shared adapter

Phù hợp với protocol, serialization hoặc framework behavior thực sự chung. Không để adapter infrastructure trở thành nơi chứa quy tắc domain.

### 8.5. Utility thuần

Có thể phù hợp với thuật toán không mang semantics domain, ví dụ so sánh version hoặc tính checksum theo contract kỹ thuật. Đặt tên theo hành vi chính xác và giữ dependency tối thiểu.

Không tạo CommonUtils chỉ vì hai đoạn code giống nhau. Tên utility chung chung làm owner và contract khó nhận biết.

## 9. Quy trình quyết định hợp nhất

### Bước 1 — Thu thập hai implementation

- Xác định file, class, method và caller.
- Đọc toàn bộ nhánh liên quan, không chỉ đoạn clone được công cụ đánh dấu.
- Ghi phiên bản code và phạm vi đo.
- Xác định code generated hoặc framework boilerplate.

### Bước 2 — Viết contract riêng cho từng đoạn

Cho mỗi đoạn, ghi:

- Input và đơn vị.
- Output và ý nghĩa.
- Điều kiện biên.
- Exception/error.
- Side effect.
- Thời điểm và timezone.
- Owner.
- Consumer và compatibility.

### Bước 3 — So sánh semantics

Đặt hai contract cạnh nhau. Đánh dấu:

- Giống hoàn toàn.
- Giống một phần.
- Khác nhau.
- Chưa biết.

Không dùng một mẫu input duy nhất để kết luận.

### Bước 4 — Kiểm tra lịch sử thay đổi

- Hai đoạn có thường thay đổi cùng commit không?
- Khi một đoạn thay đổi, đoạn kia có bắt buộc cập nhật không?
- Các thay đổi là cùng một feature hay chỉ cùng một đợt refactor?
- Có incident do một bản sao bị bỏ sót không?

Lịch sử hỗ trợ giả thuyết nhưng không chứng minh semantics.

### Bước 5 — Xem caller và owner

- Ai gọi từng đoạn?
- Caller có kỳ vọng khác nhau không?
- Ai quyết định policy?
- Có dependency cycle nếu hợp nhất không?
- Một context có phải phụ thuộc vào module của context khác không?

### Bước 6 — Tìm phản chứng

Hỏi điều gì khiến hai đoạn phải thay đổi độc lập:

- Khác timezone hoặc clock?
- Khác currency/rounding?
- Khác policy version?
- Khác thời điểm chốt?
- Khác security boundary?
- Khác retention hoặc audit requirement?
- Khác release cadence?

### Bước 7 — Chọn một trong bốn hướng

1. **Hợp nhất:** cùng semantics, owner và contract.
2. **Giữ riêng:** semantics hoặc lý do thay đổi khác nhau.
3. **Chia sẻ một phần:** thuật toán/primitive chung nhưng policy riêng.
4. **Điều tra thêm:** thiếu evidence hoặc chưa xác định owner.

### Bước 8 — Thử nghiệm nhỏ

Trước khi chuyển toàn bộ caller:

- Tạo policy/value object thử nghiệm.
- Viết contract test.
- Chuyển một caller.
- Chạy test và kiểm tra dependency graph.
- Đo xem có giảm duplication mà không tăng coupling bất hợp lý không.

### Bước 9 — Chuyển các caller còn lại

Chuyển theo thứ tự an toàn. Giữ adapter hoặc compatibility layer nếu consumer cần thời gian migrate.

### Bước 10 — Xóa bản cũ

Chỉ xóa sau khi tìm caller trực tiếp/gián tiếp, reflection, DI registration, scheduled job và consumer ngoài repository. Chạy test phù hợp sau khi xóa.

### Bước 11 — Ghi quyết định

Lưu ngắn gọn:

- Vì sao hợp nhất hoặc giữ riêng.
- Contract nào là nguồn chính.
- Owner của abstraction.
- Các khác biệt được giữ có chủ đích.
- Rủi ro còn lại và trigger xem lại.

## 10. Bảng quyết định nhanh

| Bằng chứng | Quyết định thường phù hợp | Điều kiện cần |
| --- | --- | --- |
| Cùng semantics, cùng invariant, cùng owner, cùng lý do thay đổi | Hợp nhất | Contract test chung và dependency direction rõ |
| Cùng thuật toán nhưng input/domain semantics khác | Chia sẻ thuật toán | Đơn vị, precision và exception contract tương thích |
| Cùng cú pháp nhưng boundary/timezone khác | Giữ riêng | Đặt tên policy rõ và test riêng |
| Cùng output ở vài sample nhưng chưa biết edge cases | Điều tra thêm | Mở rộng fixture và contract |
| Hai bản sao thường lệch sau thay đổi | Hợp nhất hoặc tạo owner chung | Xác định bản authoritative và migration |
| Abstraction cần nhiều boolean/mode để phân biệt context | Giữ riêng hoặc tách policy | Tránh generic helper khó hiểu |
| Một module không nên phụ thuộc module kia | Tìm owner ở tầng phù hợp | Không tạo dependency cycle |
| Code giống nhau do generated output | Thường không hợp nhất source trực tiếp | Xem generator/template là nguồn chính |
| Chỉ có một lần trùng và ít khả năng thay đổi | Có thể giữ riêng | Ghi nhận nếu có rủi ro đáng kể |
| Không rõ ai sở hữu rule | Điều tra trước | Chốt owner trước khi tạo shared API |

## 11. Lập kế hoạch hợp nhất an toàn

Khi evidence ủng hộ hợp nhất, không cần thay tất cả trong một commit lớn.

### Giai đoạn A — Bảo vệ behavior

- Viết test cho mỗi implementation cũ.
- Bổ sung test boundary và error path.
- Ghi khác biệt đã biết.
- Xác định test nào phản ánh contract chung và test nào là contract riêng.

### Giai đoạn B — Tạo abstraction

- Chọn tên domain/technical chính xác.
- Định nghĩa input/output và exception.
- Đặt abstraction tại module có ownership phù hợp.
- Tránh kéo dependency không cần thiết.
- Viết contract test cho invariant chung.

### Giai đoạn C — Chuyển một consumer

- Chuyển một caller.
- Chạy unit/contract/integration test.
- So sánh output với implementation cũ trên fixture.
- Kiểm tra không tạo side effect hai lần.
- Quan sát runtime nếu đây là hot path.

### Giai đoạn D — Chuyển consumer tiếp theo

- Chuyển từng caller.
- Kiểm tra semantics riêng vẫn được giữ.
- Nếu phát hiện khác biệt thật, dừng việc ép chung và tách policy.
- Giữ compatibility cho consumer ngoài phạm vi nếu cần.

### Giai đoạn E — Loại bỏ duplication

- Tìm caller cũ.
- Xóa method/registration không còn dùng.
- Xóa test chỉ bảo vệ implementation đã bỏ, nhưng giữ test contract.
- Cập nhật dependency graph và tài liệu owner.

### Giai đoạn F — Đánh giá lại

- Số bản sao cùng rule đã giảm chưa?
- Caller có phụ thuộc đúng owner không?
- Test có rõ hơn không?
- Có phát sinh abstraction có quá nhiều mode không?
- Thay đổi policy có cần sửa một nơi đúng như kỳ vọng không?
- Các context có còn khả năng thay đổi độc lập khi semantics khác nhau không?

## 12. Dấu hiệu abstraction chung đang đi sai hướng

Sau khi hợp nhất, quan sát các dấu hiệu:

- Helper có nhiều tham số boolean như isToken, isSubscription, useTenantZone.
- Một method chứa nhiều nhánh để phục vụ context khác nhau.
- Caller phải chuyển đổi dữ liệu qua lại chỉ để gọi helper.
- Common module phụ thuộc ngược vào domain module.
- Thay đổi nhỏ ở một context làm nhiều consumer không liên quan phải cập nhật.
- Test chung có quá nhiều fixture và conditional.
- Tên abstraction không diễn tả được một khái niệm cụ thể.
- Không có owner chịu trách nhiệm cho contract.
- Một context cần giữ version cũ nhưng abstraction không cho phép.

Khi thấy các dấu hiệu này, xem lại ranh giới. Có thể cần tách policy, giữ một phần duplication hoặc đặt abstraction ở tầng thấp hơn.

## 13. Dùng công cụ hỗ trợ mà không để công cụ quyết định

### 13.1. Clone detection

Clone detector có thể tìm:

- Block giống hệt.
- Block giống sau khi đổi tên biến.
- Token sequence tương tự.
- Cấu trúc AST gần nhau.

Nó giúp tìm nơi cần xem, nhưng không biết hai đoạn có cùng semantics hay owner không. Đọc cả caller và contract.

### 13.2. Git history

Có thể xem hai file có thường thay đổi cùng nhau không:

~~~bash
git log --since="90 days ago" --name-only --format="%h %s" -- path/to/module-a path/to/module-b
~~~

Lệnh chỉ cung cấp lịch sử thô. Cần đọc commit đại diện để phân biệt cùng thay đổi nghiệp vụ với format, rename hoặc refactor diện rộng.

### 13.3. Test coverage và mutation

Coverage có thể cho biết hai đoạn có được thực thi; mutation có thể cho biết một số thay đổi sai có bị test phát hiện không. Không metric nào chứng minh hai đoạn cùng semantics.

### 13.4. Dependency graph

Kiểm tra abstraction mới có tạo cycle hoặc làm module phụ thuộc vào context không nên biết không. Nếu common module bắt đầu import domain model từ cả hai context, có thể abstraction đang đặt sai chỗ.

## 14. Những sai lầm thường gặp

1. **“Hai đoạn giống nhau thì phải gộp.”** Cú pháp giống không chứng minh cùng semantics.
2. **“Duplication luôn xấu.”** Một ít duplication có thể rẻ hơn coupling sai.
3. **“CommonUtils là nơi phù hợp.”** Utility vô chủ có thể trở thành điểm tập trung không kiểm soát.
4. **“Cùng output ở một input nghĩa là cùng rule.”** Cần kiểm tra boundary và invariant.
5. **“Cùng tên field nghĩa là cùng khái niệm.”** expiresAt có thể là Instant hoặc ngày theo tenant.
6. **“Git co-change cao chứng minh duplication.”** Các file có thể cùng thay đổi vì API contract.
7. **“Git history không cùng thay đổi nghĩa là không cùng rule.”** Có thể lịch sử quá ngắn hoặc thiếu commit.
8. **“Tạo interface sẽ giải quyết duplication.”** Interface không tự xác định ownership.
9. **“Helper càng tổng quát càng tốt.”** Nhiều flag có thể che giấu semantics khác nhau.
10. **“Chia sẻ một thuật toán đồng nghĩa chia sẻ policy.”** Thuật toán thuần và quy tắc nghiệp vụ là hai tầng khác nhau.
11. **“Chuyển một caller pass là đủ.”** Caller còn lại và consumer ngoài repository cần được kiểm tra.
12. **“Xóa code cũ ngay sau khi thêm abstraction.”** Phải xác minh mọi caller và đường gọi gián tiếp.
13. **“Test chung có thể thay tất cả test riêng.”** Mỗi context vẫn có boundary riêng.
14. **“Abstraction chung không làm thay đổi behavior.”** Exception, rounding, timezone và side effect có thể đổi.
15. **“Duplicate code phải nằm ở cùng file mới được gộp.”** Rule có thể phân tán qua nhiều module.
16. **“Code giống nhau do framework nên luôn cần base class.”** Composition hoặc adapter có thể rõ hơn inheritance.
17. **“Giữ riêng là chấp nhận smell.”** Giữ riêng có chủ đích khi semantics khác nhau là quyết định hợp lý.
18. **“Hợp nhất xong thì owner tự rõ.”** Owner phải được xác định và ghi nhận.
19. **“Một policy chung có thể phục vụ mọi tenant bằng boolean.”** Có thể cần version hoặc strategy có tên rõ.
20. **“Metric clone cao là ưu tiên refactor cao.”** Phải xét impact, likelihood, owner và change frequency.
21. **“Không cần xem dữ liệu lịch sử.”** Snapshot và policy version có thể làm semantics khác.
22. **“Chỉ cần unit test.”** Contract, persistence, transaction hoặc consumer có thể cần integration test.
23. **“Tách policy là phải tạo module mới.”** Một class trong module hiện tại có thể đủ.
24. **“Nếu không thống nhất được thì chọn giải pháp tổng quát.”** Khi chưa rõ semantics, điều tra thêm thường an toàn hơn.
25. **“Review xong là quyết định vĩnh viễn.”** Roadmap hoặc domain change có thể khiến cần đánh giá lại.

## 15. Bài tập vận dụng

### Tình huống A — Hai kiểm tra hết hạn

SessionToken dùng Instant và hết hạn tại đúng thời điểm expiresAt. Subscription dùng LocalDate và còn hiệu lực đến hết ngày theo timezone tenant.

Câu hỏi:

1. Hai đoạn có cùng semantics không?
2. Những boundary test nào cần so sánh?
3. Có phần kỹ thuật nào vẫn có thể chia sẻ?
4. Vì sao không nên tạo một helper nhận Object?
5. Viết review comment đề xuất giữ policy riêng.

### Tình huống B — Hai chuẩn hóa SKU

ProductAdmin và CatalogImport cùng trim, uppercase Locale.ROOT và reject blank. Catalog owner xác nhận một chuẩn SKU chung.

Câu hỏi:

1. Bằng chứng nào xác nhận cùng contract?
2. Có khác biệt exception type hoặc message không?
3. Value object hay utility phù hợp hơn? Vì sao?
4. Test nào cần được chia sẻ?
5. Làm sao chuyển hai consumer theo từng bước?

### Tình huống C — Hai công thức phí vận chuyển

Outbound và Return cùng nhân trọng lượng với rate nhưng có phụ phí và đơn vị đầu vào khác nhau.

Câu hỏi:

1. Phần nào có thể là thuật toán thuần chung?
2. Policy nào cần giữ riêng?
3. Những invariant về đơn vị và rounding cần xác nhận?
4. Có nên tạo ShippingCommonService không?
5. Viết quyết định có điều kiện và rủi ro còn lại.

### Tình huống D — Clone detector báo 30 cặp code

Một công cụ tìm 30 cặp clone trong module legacy. Nhiều cặp nằm trong generated mapper và test fixture.

Câu hỏi:

1. Cần lọc scope nào trước?
2. Clone nào cần xem theo semantics?
3. Metric nào không nên dùng làm kết luận?
4. Cần chọn mẫu đại diện thế nào?
5. Khi nào tạo debt item?

### Tình huống E — Abstraction chung có nhiều flag

Một helper isEligible() nhận isToken, tenantZone, allowGracePeriod, strictBoundary và mode.

Câu hỏi:

1. Các tham số đang biểu diễn điều gì?
2. Có bao nhiêu policy khác nhau bị gộp?
3. Có thể tách value object, thuật toán hoặc policy nào?
4. Test chung có đang che giấu semantics không?
5. Khi nào nên quay lại hai implementation riêng?

### Tình huống F — Lịch sử cho thấy co-change

Hai file thường thay đổi cùng commit, nhưng một file là producer và file kia là consumer của public event schema.

Câu hỏi:

1. Co-change có chứng minh duplicate rule không?
2. Contract test/versioning nào cần có?
3. Có cần shared domain module không?
4. Consumer có thể phát hành độc lập không?
5. Viết kết luận giữ riêng hay hợp nhất có điều kiện.

### Bài tập tổng hợp — Hồ sơ quyết định hợp nhất

Chọn hai đoạn code giả định và hoàn thành:

| Trường | Bằng chứng cần ghi |
| --- | --- |
| Đoạn A | File, class, method, caller |
| Đoạn B | File, class, method, caller |
| Similarity | Cú pháp, thuật toán, policy hay boilerplate |
| Input contract | Kiểu, đơn vị, null, boundary |
| Output contract | Ý nghĩa, format, exception |
| Invariant | Điều kiện phải đúng |
| Timing/version | Thời điểm đánh giá và policy version |
| Owner | Ai sở hữu và quyết định thay đổi |
| Change history | Các lần thay đổi đại diện |
| Test evidence | Boundary, negative, contract, integration |
| Counter-evidence | Khác biệt có thể khiến giữ riêng |
| Coupling cost | Dependency, release và consumer impact |
| Duplication cost | Risk lệch rule, số nơi sửa, test maintenance |
| Decision | Merge, keep separate, share algorithm only, investigate |
| Destination | Value object, policy, application, adapter hoặc utility |
| Migration | Thứ tự chuyển caller và compatibility |
| Removal | Bằng chứng không còn caller cũ |
| Revisit trigger | Domain/roadmap thay đổi nào khiến xem lại |

Kết luận bằng một trong bốn lựa chọn:

- **HỢP NHẤT:** cùng semantics, invariant, owner và lý do thay đổi; có contract test phù hợp.
- **GIỮ RIÊNG:** semantics hoặc lý do thay đổi khác nhau; ghi rõ khác biệt.
- **CHIA SẺ MỘT PHẦN:** thuật toán/boilerplate chung nhưng policy và owner riêng.
- **ĐIỀU TRA THÊM:** chưa đủ bằng chứng về contract, caller hoặc ownership.

Viết một review comment ngắn theo cấu trúc: sự kiện → tác động → câu hỏi/đề xuất → điều kiện bác bỏ. Một reviewer khác phải có thể kiểm tra bằng chứng và hiểu vì sao bạn chọn phương án đó.

## Ghi nhớ

**Hai đoạn mã giống nhau chỉ nên được hợp nhất khi chúng biểu diễn cùng semantics, invariant, owner và lý do thay đổi.** Hãy so sánh input/output, boundary, thời điểm, exception, side effect, caller, test và lịch sử; tìm cả bằng chứng ủng hộ lẫn phản chứng. Nếu chỉ cú pháp giống nhau, giữ policy riêng hoặc chia sẻ phần thuật toán thuần có contract chung. Nếu là cùng một quy tắc, chọn abstraction có owner rõ, chuyển caller từng bước và xóa bản cũ sau khi xác minh. Khi chưa đủ bằng chứng, điều tra thêm thay vì tạo một helper tổng quát để che giấu khác biệt. **Mục tiêu là giảm chi phí thay đổi mà không tạo coupling mới hoặc làm mất ý nghĩa domain.**
