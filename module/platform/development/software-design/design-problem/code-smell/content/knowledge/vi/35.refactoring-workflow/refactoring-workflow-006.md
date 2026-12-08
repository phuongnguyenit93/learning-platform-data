# Tách thay đổi cấu trúc khỏi thay đổi hành vi trong bằng chứng đánh giá

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích refactoring là thay đổi cấu trúc bên trong trong khi giữ nguyên hành vi quan sát được theo contract đã xác định.
- Phân biệt **behavior-preserving refactor** với bug fix, thay đổi quy tắc nghiệp vụ, thay đổi API và migration dữ liệu.
- Xác định contract quan sát được của một luồng: kết quả, exception, side effect, thứ tự, transaction, event và các cam kết runtime liên quan.
- Thu thập baseline trước khi sửa bằng characterization test, contract test, integration test, trace và ví dụ thực tế.
- Dùng test, so sánh kết quả cũ/mới và review dependency để kiểm chứng rằng refactor không đổi behavior ngoài ý muốn.
- Nhận diện giới hạn của bằng chứng: test pass không chứng minh mọi behavior đều được giữ nguyên nếu phạm vi test thiếu.
- Tách một thay đổi cấu trúc thành lát cắt nhỏ, có điểm so sánh và khả năng rollback.
- Đưa thay đổi behavior có chủ đích vào một bước riêng với yêu cầu, acceptance test và phê duyệt rõ.
- Xử lý khác biệt giữa baseline và implementation mới bằng cách phân loại regression, bug cũ, test không đúng hoặc thay đổi được yêu cầu.
- Viết kết luận review có bằng chứng, phạm vi, ngoại lệ và rủi ro còn lại.

## 1. Vì sao phải tách cấu trúc khỏi hành vi?

Một refactor có thể đổi tên method, chia một class thành nhiều class, di chuyển method sang owner phù hợp hoặc thay một chuỗi điều kiện bằng policy. Những thay đổi này có thể làm code dễ hiểu và dễ bảo trì hơn mà không làm người dùng nhận thấy kết quả khác đi.

Ngược lại, đổi ngưỡng miễn phí vận chuyển, cách làm tròn tiền, thứ tự áp dụng coupon hoặc mã lỗi trả về là thay đổi behavior. Dù chỉ sửa một ký tự, tác động của nó có thể lớn hơn một lần tách cả class.

**Refactoring là thay đổi cấu trúc trong khi giữ nguyên hành vi quan sát được.** Định nghĩa này đặt ra yêu cầu bằng chứng: trước khi sửa, phải hiểu behavior nào đang được bảo vệ; sau khi sửa, phải kiểm tra những behavior đó vẫn được giữ.

Nếu trộn refactor và behavior change trong cùng một bước, khi test fail hoặc số liệu khác đi, nhóm khó biết nguyên nhân nằm ở cấu trúc mới hay quy tắc mới. Khi production có regression, việc rollback và phân tích cũng khó hơn.

Tách hai loại thay đổi giúp:

- Review tập trung vào một câu hỏi tại một thời điểm.
- Test baseline có thể so sánh trước/sau.
- Bug cũ không bị vô tình hợp thức hóa thành behavior bắt buộc.
- Thay đổi nghiệp vụ có acceptance criteria riêng.
- Có thể rollback cấu trúc mà không vô tình đảo ngược một chính sách đã được phê duyệt.
- Nhóm biết rõ phần nào là bằng chứng, phần nào là quyết định sản phẩm.

### 1.1. Hai câu hỏi khác nhau

| Câu hỏi | Refactor cấu trúc | Thay đổi behavior |
| --- | --- | --- |
| Mục đích | Làm rõ trách nhiệm, giảm coupling, cải thiện khả năng thay đổi | Thay kết quả hoặc quy tắc theo yêu cầu |
| Kết quả mong đợi | Behavior theo contract cũ vẫn giữ | Behavior theo contract mới được thực hiện |
| Test chính | Characterization, regression, contract, differential | Acceptance test cho quy tắc mới và regression |
| Review tập trung | Boundary, dependency, semantics có bị đổi ngoài ý muốn không? | Yêu cầu có đúng, đủ trường hợp biên và được phê duyệt không? |
| Chấp nhận output khác? | Chỉ khi khác biệt đã được chứng minh là không quan sát được hoặc nằm ngoài contract đã xác định | Có, nếu khác biệt đúng với yêu cầu mới |
| Điều kiện hoàn tất | Bằng chứng cho thấy cấu trúc đổi, behavior được giữ | Bằng chứng cho thấy behavior mới đúng và các contract khác vẫn được bảo vệ |

### 1.2. Không phải mọi khác biệt đều là lỗi

Có những thay đổi nội bộ không thuộc contract quan sát được, chẳng hạn đổi tên biến local hoặc chuyển method private. Một số hệ thống cũng có behavior không được tài liệu hóa nhưng caller đang phụ thuộc vào nó.

Vì vậy, trước khi nói “behavior giữ nguyên”, cần xác định phạm vi contract và kiểm tra caller thực tế. Nếu một consumer đang dựa vào thứ tự event hoặc exception message, dù đó không phải API được tài liệu hóa, thay đổi vẫn có thể gây tác động.

## 2. Xác định behavior quan sát được trước khi sửa

Không chỉ ghi lại giá trị return. Một use case có thể tạo nhiều kết quả quan sát được.

### 2.1. Các loại behavior cần kiểm tra

| Loại behavior | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| Giá trị trả về | Tổng tiền, trạng thái, kết quả tìm kiếm | Unit/contract test |
| Exception | Loại exception, điều kiện phát sinh, error code | Negative test và API test |
| Dữ liệu được ghi | Record, trạng thái, timestamp, version | Integration test và database assertion |
| Side effect | Gửi payment, email, publish event | Fake/mock tại boundary và contract test |
| Thứ tự | Commit trước khi publish event, validate trước khi charge | Interaction/transaction test |
| Idempotency | Retry cùng request không tạo giao dịch trùng | Integration/concurrency test |
| API/schema | Field, nullability, status code, event schema | Contract test |
| Thời gian | Expiry, timeout, retry schedule, timezone | Fixed clock và scheduler test |
| Hiệu năng | Latency, throughput, memory theo SLO | Benchmark/profiling có workload đại diện |
| Concurrency | Hai request đồng thời không ghi đè sai | Concurrency/integration test |
| Security | Quyền truy cập, audit record, redaction | Security test và review boundary |
| Compatibility | Client cũ vẫn đọc được response/event | Consumer contract và migration test |

Không phải mọi chi tiết đều cần giữ nguyên tuyệt đối. Log nội bộ có thể thay đổi khi không thuộc contract vận hành; nhưng audit log, event hoặc trace field mà hệ thống downstream sử dụng có thể là contract. Hãy xác định rõ thay vì mặc định.

### 2.2. Tạo bảng contract

Trước khi refactor, viết một bảng ngắn cho use case:

| Điều kiện đầu vào | Behavior hiện tại | Nơi quan sát | Test/bằng chứng |
| --- | --- | --- | --- |
| Đơn VIP có subtotal đúng ngưỡng | Chưa được giảm giá theo điều kiện strict greater-than | Tổng tiền checkout | Characterization test |
| Đơn đạt ngưỡng giao hàng miễn phí | Phí giao hàng bằng 0 | Breakdown/response | Boundary test |
| Đơn có giá trị chịu thuế | Thuế được làm tròn theo HALF_UP | Invoice total | Unit + invoice integration |
| Input vượt giới hạn kiểu số | Phép tính phát hiện overflow | Exception | Negative test |
| Invoice được chốt | Snapshot được lưu cùng transaction | Database | Integration test |
| Retry cùng request | Không tạo invoice/payment trùng | Database/payment boundary | Idempotency test |

Bảng là ví dụ minh họa. Với hệ thống thực, hãy dùng contract và behavior đã xác minh từ code, test, tài liệu, caller và incident. Đừng lấy bảng ví dụ làm quy tắc nghiệp vụ của sản phẩm.

## 3. Baseline: bằng chứng trước khi thay đổi

Baseline là mô tả có thể tái lập về behavior và tình trạng hệ thống trước refactor. Nó không chỉ là một con số coverage.

Một baseline hữu ích có thể gồm:

- Commit/revision và phiên bản dependency.
- Lệnh test, profile, environment và cấu hình.
- Test nào được discovery và thực thi.
- Input/fixture đại diện và output quan sát được.
- Database state, event và side effect quan trọng.
- Known defects hoặc khác biệt đã được xác nhận.
- Metric liên quan tới vấn đề đang xử lý.
- Các giới hạn chưa thể kiểm chứng.

### 3.1. Characterization test

Characterization test ghi nhận behavior đang tồn tại khi đặc tả không đầy đủ hoặc implementation có nhiều chi tiết lịch sử.

Ví dụ, một test ghi lại rằng đơn VIP có subtotal đúng 100.000 VND hiện chưa được giảm giá vì code dùng điều kiện subtotal lớn hơn 100.000. Test này mô tả behavior hiện tại; nó không khẳng định business rule đó là đúng.

Characterization test giúp refactor không vô tình đổi behavior. Sau đó, nếu product owner xác nhận ngưỡng phải bao gồm 100.000, ta cập nhật behavior bằng một bước riêng.

### 3.2. Phân biệt behavior cũ với behavior đúng

Không nên giữ một bug chỉ vì characterization test đã ghi nhận nó.

Khi phát hiện behavior hiện tại sai:

1. Ghi nhận behavior đang chạy và bằng chứng về lỗi.
2. Xác nhận behavior mong muốn với owner nghiệp vụ.
3. Trong bước refactor, giữ behavior hiện tại nếu cần cô lập thay đổi cấu trúc.
4. Trong bước behavior change, cập nhật acceptance test và implementation theo yêu cầu.
5. Ghi rõ output nào thay đổi, từ phiên bản nào và ảnh hưởng dữ liệu lịch sử ra sao.

Nếu lỗi có mức độ nghiêm trọng cần sửa ngay, có thể ưu tiên behavior fix trước. Khi đó hãy gọi đúng tên công việc và ghi rõ đây không phải refactor thuần.

### 3.3. Khi không thể tạo baseline đầy đủ

Với legacy system, có thể không có test, dữ liệu production khó tái tạo hoặc side effect không dễ quan sát.

Không nên giả vờ có bằng chứng đầy đủ. Hãy:

- Chọn một lát cắt có thể tái hiện.
- Dùng log/trace và dữ liệu đã được làm sạch.
- Tạo test ở boundary có thể kiểm soát.
- Ghi các behavior chưa biết.
- Bổ sung guard hoặc monitoring trước khi thay đổi rủi ro cao.
- Chia việc điều tra thành một item riêng.

Mức độ tin cậy thấp là lý do để thu hẹp phạm vi hoặc bổ sung safety net, không phải lý do để bỏ qua rủi ro.

## 4. Ví dụ xuyên suốt: tính tổng tiền checkout

Giả sử một hệ thống bán hàng có quy tắc minh họa sau:

- Mỗi dòng hàng có đơn giá VND và số lượng không âm.
- Subtotal là tổng đơn giá nhân số lượng.
- Khách VIP được giảm 5% nếu subtotal **lớn hơn** 100.000 VND.
- Khoản giảm giá được làm tròn đến đồng VND gần nhất bằng HALF_UP.
- Phí giao hàng là 0 nếu subtotal sau giảm giá từ 200.000 VND trở lên; nếu thấp hơn thì là 15.000 VND.
- Thuế minh họa là 10% trên subtotal sau giảm giá cộng phí giao hàng.
- Thuế được làm tròn đến đồng VND gần nhất bằng HALF_UP.
- Tổng tiền là taxable amount cộng thuế.
- Phép tính số nguyên dùng các phép toán exact để phát hiện overflow.

Đây chỉ là ví dụ kỹ thuật, không phải tư vấn hay khẳng định về quy định thuế, phí hoặc chính sách bán hàng thực tế. Hệ thống thật phải xác nhận đơn vị tiền, thứ tự áp dụng promotion, cơ sở tính thuế, cách làm tròn và các ngoại lệ.

### 4.1. Implementation ban đầu

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

record LineItem(long unitPriceVnd, int quantity) {
    LineItem {
        if (unitPriceVnd < 0 || quantity < 0) {
            throw new IllegalArgumentException("Invalid line item");
        }
    }
}

record Order(List<LineItem> items, boolean vip) {
    Order {
        items = List.copyOf(items);
    }
}

final class CheckoutService {
    long totalVnd(Order order) {
        long subtotal = 0L;

        for (LineItem item : order.items()) {
            long lineTotal = Math.multiplyExact(
                item.unitPriceVnd(),
                item.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        long discount = 0L;
        if (order.vip() && subtotal > 100_000L) {
            discount = BigDecimal.valueOf(subtotal)
                .multiply(new BigDecimal("0.05"))
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
        }

        long discountedSubtotal = Math.subtractExact(subtotal, discount);

        long shipping = discountedSubtotal >= 200_000L
            ? 0L
            : 15_000L;

        long taxableAmount = Math.addExact(
            discountedSubtotal,
            shipping
        );

        long tax = BigDecimal.valueOf(taxableAmount)
            .multiply(new BigDecimal("0.10"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();

        return Math.addExact(taxableAmount, tax);
    }
}
~~~

Method đang làm nhiều bước liên tiếp: cộng dòng hàng, xác định discount, tính shipping, tính tax và cộng tổng. Đây là ứng viên để xem xét Long Method hoặc nhiều bước tính toán chưa có tên riêng.

Tuy nhiên, không được tự ý thay điều kiện lớn hơn thành lớn hơn hoặc bằng, đổi tỷ lệ, đổi rounding hoặc đổi cơ sở tính shipping trong lúc refactor.

### 4.2. Characterization test cho behavior hiện tại

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceCharacterizationTest {
    private final CheckoutService service = new CheckoutService();

    private Order oneLine(long amountVnd, boolean vip) {
        return new Order(
            List.of(new LineItem(amountVnd, 1)),
            vip
        );
    }

    @Test
    void vipAtExactlyOneHundredThousandDoesNotReceiveDiscount() {
        assertEquals(126_500L, service.totalVnd(oneLine(100_000L, true)));
    }

    @Test
    void vipAboveOneHundredThousandReceivesDiscount() {
        assertEquals(121_001L, service.totalVnd(oneLine(100_001L, true)));
    }

    @Test
    void nonVipAtFreeShippingThresholdGetsFreeShipping() {
        assertEquals(220_000L, service.totalVnd(oneLine(200_000L, false)));
    }
}
~~~

Các kết quả trong test được tính từ quy tắc minh họa:

- VIP đúng 100.000: không được giảm; shipping 15.000; tax 11.500; total 126.500.
- VIP 100.001: discount 5.000 sau rounding; taxable amount 110.001; tax 11.000; total 121.001.
- Non-VIP 200.000: shipping miễn phí; tax 20.000; total 220.000.

Test ghi nhận behavior hiện tại tại các boundary quan trọng. Nó chưa bao phủ mọi input, overflow, list rỗng, exception, hoặc các tích hợp ghi hóa đơn.

## 5. Refactor cấu trúc nhưng giữ nguyên behavior

Một bước refactor an toàn có thể trích các phần tính toán thành method có tên. Giữ nguyên:

- Thứ tự tính toán.
- Điều kiện strict greater-than.
- Ngưỡng free shipping.
- Rounding mode và scale.
- Cơ sở tính thuế.
- Kiểu dữ liệu và exact arithmetic.
- Các exception có thể quan sát được từ phép toán.

### 5.1. Implementation sau refactor

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class CheckoutService {
    long totalVnd(Order order) {
        long subtotal = calculateSubtotal(order.items());
        long discount = calculateDiscount(order.vip(), subtotal);

        long discountedSubtotal = Math.subtractExact(
            subtotal,
            discount
        );

        long shipping = calculateShipping(discountedSubtotal);
        long taxableAmount = Math.addExact(
            discountedSubtotal,
            shipping
        );

        long tax = calculateTax(taxableAmount);

        return Math.addExact(taxableAmount, tax);
    }

    private long calculateSubtotal(
            java.util.List<LineItem> items
    ) {
        long subtotal = 0L;

        for (LineItem item : items) {
            long lineTotal = Math.multiplyExact(
                item.unitPriceVnd(),
                item.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        return subtotal;
    }

    private long calculateDiscount(boolean vip, long subtotal) {
        if (!vip || subtotal <= 100_000L) {
            return 0L;
        }

        return BigDecimal.valueOf(subtotal)
            .multiply(new BigDecimal("0.05"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
    }

    private long calculateShipping(long discountedSubtotal) {
        return discountedSubtotal >= 200_000L
            ? 0L
            : 15_000L;
    }

    private long calculateTax(long taxableAmount) {
        return BigDecimal.valueOf(taxableAmount)
            .multiply(new BigDecimal("0.10"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
    }
}
~~~

Ở đây các method mới làm rõ từng bước tính toán. Chúng chưa tự động tạo ra nhiều policy hoặc module mới. Đó là lựa chọn có chủ đích: chỉ trích method khi tên gọi giúp người đọc hiểu luồng và không tạo thêm indirection vô ích.

### 5.2. Đối chiếu behavior cũ và mới

Chạy cùng bộ characterization test với implementation mới.

| Input | Baseline cũ | Sau refactor | Kết quả |
| --- | ---: | ---: | --- |
| VIP, subtotal 100.000 | 126.500 | 126.500 | Giữ nguyên |
| VIP, subtotal 100.001 | 121.001 | 121.001 | Giữ nguyên |
| Non-VIP, subtotal 200.000 | 220.000 | 220.000 | Giữ nguyên |

Bảng chỉ thể hiện ba trường hợp đại diện. Kết luận behavior-preserving cần dựa trên toàn bộ contract đã xác định, không chỉ ba ví dụ.

### 5.3. Có thể tách class khi nào?

Nếu discount policy có owner riêng, thay đổi độc lập và được nhiều use case sử dụng, có thể Extract Class hoặc Move Method sang một policy. Nhưng nếu chỉ có một method nhỏ và không có boundary thực, tạo interface/strategy có thể làm code dài hơn mà không giảm rủi ro.

Trước khi tách, xác minh:

- Policy có semantics độc lập không?
- Có caller nào khác không?
- Ai sở hữu rule?
- Dependency direction có rõ không?
- Việc di chuyển có thay transaction hoặc exception boundary không?
- Test có thể chứng minh kết quả trước/sau tương đương không?

## 6. Thay đổi behavior có chủ đích là một bước riêng

Giả sử product owner xác nhận: “Khách VIP có subtotal **từ 100.000 VND trở lên** được giảm 5%.” Đây là thay đổi nghiệp vụ. Điều kiện mới bao gồm cả giá trị đúng ngưỡng.

Không gọi thay đổi này là refactor thuần. Hãy ghi requirement, cập nhật acceptance test và triển khai sau khi bước cấu trúc đã được kiểm chứng.

### 6.1. Acceptance test cho rule mới

~~~java
@Test
void vipAtExactlyOneHundredThousandNowReceivesDiscount() {
    assertEquals(121_000L, service.totalVnd(oneLine(100_000L, true)));
}
~~~

Kết quả mới:

- Subtotal 100.000.
- Discount 5.000.
- Discounted subtotal 95.000.
- Shipping 15.000.
- Taxable amount 110.000.
- Tax 11.000.
- Total 121.000.

Test characterization cũ tại đúng ngưỡng sẽ cần được thay bằng acceptance test mới sau khi requirement được phê duyệt. Không giữ hai assertion mâu thuẫn như thể cả hai đều là contract hiện tại.

### 6.2. Bằng chứng cần có cho behavior change

- Requirement có owner và tiêu chí chấp nhận.
- Test cho boundary dưới, đúng ngưỡng và trên ngưỡng.
- Test các nhóm customer không được áp dụng.
- Kiểm tra thứ tự promotion và rounding nếu liên quan.
- Kiểm tra invoice/report dùng cùng version hoặc snapshot đúng.
- Ghi ngày hiệu lực nếu rule thay đổi theo thời gian.
- Xác định tác động đến giao dịch đã tạo và dữ liệu lịch sử ra sao.

### 6.3. Tách commit hoặc PR

Một cách tổ chức dễ review:

1. **PR/commit A — Safety net:** thêm characterization test và ghi baseline.
2. **PR/commit B — Refactor:** đổi cấu trúc, không đổi behavior.
3. **PR/commit C — Behavior change:** cập nhật rule theo requirement và acceptance test.

Không phải lúc nào cũng cần ba PR. Có thể dùng ba commit trong một PR nếu release process phù hợp. Điều quan trọng là reviewer có thể xem riêng diff cấu trúc và diff behavior, và rollback không gây hiểu nhầm.

## 7. Những behavior dễ bị thay đổi ngoài ý muốn

### 7.1. Thứ tự phép tính

Tính thuế trước giảm giá và sau giảm giá có thể cho kết quả khác nhau. Chuyển code sang method riêng không được tự đổi thứ tự.

### 7.2. Rounding và độ chính xác

Các thay đổi nhỏ có thể làm số tiền khác:

- HALF_UP thành DOWN.
- Làm tròn từng dòng thay vì tổng.
- Chuyển BigDecimal sang double.
- Đổi scale hoặc currency precision.
- Cộng trước rồi làm tròn thay vì làm tròn từng phần.

Cần test các giá trị ngay dưới, đúng và trên ranh giới rounding.

### 7.3. Điều kiện biên

Toán tử lớn hơn và lớn hơn hoặc bằng, isBefore và phủ định isAfter có semantics khác nhau. Test các boundary thường phát hiện thay đổi ngoài ý muốn tốt hơn test một giá trị trung tâm.

### 7.4. Exception và validation

Refactor có thể làm validation chạy sớm hoặc muộn hơn, thay exception type, message hoặc vị trí phát sinh. Nếu caller dựa vào error code hoặc status mapping, behavior đã đổi.

Không phải mọi exception message nội bộ cần giữ nguyên. Nhưng public error contract và hành vi mà caller đang dựa vào phải được kiểm tra.

### 7.5. Side effect và transaction

Di chuyển method qua class khác có thể làm:

- Gọi repository trước validation thay vì sau.
- Publish event trước commit.
- Gửi email dù transaction rollback.
- Retry một side effect nhiều lần.
- Ghi audit record ở thời điểm khác.
- Thay đổi idempotency key hoặc lock scope.

Đây là lý do test return value không đủ cho service có side effect.

### 7.6. Concurrency và thời gian

Một refactor có thể thay lifecycle object, lock hoặc thứ tự đọc/ghi. Test đơn luồng pass không chứng minh behavior concurrency giữ nguyên.

Nếu code liên quan cache, shared mutable state, scheduler hoặc transaction isolation, cần test ở mức tích hợp phù hợp và quan sát runtime.

## 8. Nhiều lớp bằng chứng để đánh giá refactor

Không có một loại test nào chứng minh toàn bộ behavior.

| Bằng chứng | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Unit test | Quy tắc cục bộ có giữ kết quả không? | Không chứng minh wiring hoặc persistence |
| Characterization test | Implementation mới có khớp behavior quan sát trước đó không? | Chỉ bảo vệ các input đã ghi nhận |
| Property-based test | Invariant có giữ trên nhiều input không? | Invariant có thể chưa đầy đủ hoặc sai |
| Differential test | Cũ và mới có cho cùng output trên tập input không? | Cần chạy an toàn, cùng môi trường và không side effect |
| Contract test | API/event có giữ schema và semantics không? | Không bao phủ mọi integration path |
| Integration test | Database, transaction và adapter có đúng không? | Không bao phủ toàn bộ production topology |
| End-to-end test | Luồng quan trọng có hoạt động qua các boundary không? | Chậm, khó định vị lỗi và không thể bao phủ mọi nhánh |
| Mutation test | Test có phát hiện một số thay đổi sai không? | Không chứng minh không có bug |
| Code review | Dependency và trách nhiệm có hợp lý không? | Phụ thuộc kiến thức và bối cảnh reviewer |
| Runtime telemetry | Hành vi thực tế có bất thường không? | Dữ liệu production có thể thiếu đại diện hoặc bị sampling |

### 8.1. Differential testing

Nếu có thể chạy implementation cũ và mới trên cùng input, so sánh kết quả là một bằng chứng hữu ích.

Cần bảo đảm:

- Input được chuẩn hóa và giống nhau.
- Cấu hình/policy version giống nhau.
- Không chạy side effect hai lần.
- So sánh các field có ý nghĩa, không so sánh ID ngẫu nhiên hoặc timestamp không thuộc contract.
- Các khác biệt được phân loại và giải thích.
- Có dữ liệu đại diện cho boundary và edge cases.

Không gọi payment thật hai lần hoặc ghi hai invoice chỉ để so sánh. Với hệ thống có side effect, có thể dùng pure calculation, sandbox/fake hoặc snapshot đã được kiểm soát.

### 8.2. Property-based testing

Có thể bổ sung invariant để kiểm tra nhiều input:

- Tổng các line total được tính bằng phép toán exact.
- Discount không âm và không vượt subtotal.
- Shipping tuân theo ngưỡng đã công bố.
- Tax không âm.
- Kết quả không wrap khi overflow.
- Cùng input và policy version cho cùng kết quả.

Chỉ dùng invariant đã được xác nhận theo nghiệp vụ. Ví dụ “tổng luôn lớn hơn subtotal” có thể sai khi discount lớn hoặc miễn phí; không bịa invariant chỉ để có property test.

### 8.3. Test không thay thế review cấu trúc

Một refactor có thể pass tất cả test hiện có nhưng vẫn tạo:

- Dependency cycle.
- Module common không có owner.
- Middle Man chỉ chuyển tiếp lời gọi.
- API nội bộ rò ra public.
- Test coupling vào implementation mới.
- Trách nhiệm vẫn bị phân tán.

Review cần xem caller, dependency graph, data ownership và lý do thay đổi.

## 9. Khi test fail sau refactor: phân loại trước khi sửa

Một test fail không tự chứng minh refactor sai. Cần so sánh với baseline và hiểu test đang bảo vệ điều gì.

| Kết quả | Khả năng | Cách xử lý |
| --- | --- | --- |
| Test trước và sau đều pass | Chưa phát hiện khác biệt trong phạm vi test | Tiếp tục kiểm tra contract và boundary |
| Test baseline pass, sau refactor fail | Regression hoặc test phụ thuộc internals | Tái hiện, đọc diff và xác định behavior hay implementation |
| Test baseline fail, sau refactor pass | Có thể đã sửa bug ngoài phạm vi refactor | Xác minh thay đổi behavior có chủ đích không |
| Test fail cả trước và sau | Lỗi môi trường, test flaky hoặc bug cũ | Không quy lỗi cho refactor nếu chưa có bằng chứng |
| Output cũ/mới khác nhau | Có behavior change hoặc nondeterminism | Phân loại từng field và xác định contract |
| Integration test fail nhưng unit pass | Wiring, persistence, transaction hoặc configuration | Điều tra boundary integration |
| Test mới pass nhưng caller cũ fail | Contract hoặc compatibility đã đổi | Xác định consumer và lộ trình migration |

Không sửa test để làm pipeline xanh nếu chưa biết vì sao assertion thay đổi. Nếu test kiểm tra implementation detail, có thể cần viết lại theo contract; nếu test bắt đúng regression, phải sửa code.

## 10. Quy trình refactoring có bằng chứng

### Bước 1 — Viết câu hỏi và phạm vi

Ghi rõ code smell nghi ngờ, class/module, caller và behavior liên quan. Chọn một thay đổi có thể quan sát.

### Bước 2 — Xác định contract

Liệt kê return, error, persistence, event, ordering, time, concurrency và performance SLO nào liên quan.

### Bước 3 — Thu thập baseline

Lưu revision, test report, fixture, output, trace hoặc metric cần thiết. Ghi các known bug và unknown.

### Bước 4 — Tạo safety net

Viết characterization/contract/integration test ở boundary phù hợp. Không nhất thiết test mọi private method.

### Bước 5 — Chọn refactoring nhỏ

Ví dụ Extract Method, Move Method, Extract Class, Introduce Parameter Object hoặc Replace Conditional with Polymorphism. Chọn theo nguyên nhân, không theo tên kỹ thuật.

### Bước 6 — Thay đổi cấu trúc

Thực hiện một lát cắt nhỏ. Giữ điều kiện, thứ tự, rounding, exception và side effect như baseline trừ khi có quyết định khác.

### Bước 7 — Chạy kiểm chứng

Chạy test liên quan, so sánh output cũ/mới nếu có thể, kiểm tra dependency và integration boundary.

### Bước 8 — Phân loại khác biệt

Mỗi khác biệt phải được gắn với một trong các nhóm: regression, bug cũ, test không đúng, nondeterminism hoặc behavior change đã phê duyệt.

### Bước 9 — Hoàn tất refactor

Xóa đường code cũ khi đã xác minh caller, DI registration, reflection và scheduled job không còn sử dụng. Đo lại mục tiêu cấu trúc.

### Bước 10 — Thực hiện behavior change riêng nếu cần

Viết requirement và acceptance test, cập nhật code, dữ liệu và compatibility theo kế hoạch riêng.

### Bước 11 — Ghi kết quả và rủi ro còn lại

Nêu rõ behavior nào đã kiểm tra, behavior nào chưa thể xác minh, metric thay đổi ra sao và ai chịu trách nhiệm theo dõi.

## 11. Ví dụ một workflow review trước/sau

Giả sử một PR có tiêu đề “Refactor CheckoutService”.

Reviewer nên có thể trả lời:

| Mục review | Bằng chứng cần thấy |
| --- | --- |
| Vấn đề cấu trúc | Method đang chứa các bước tính toán khác trách nhiệm hoặc khó kiểm thử |
| Contract | Các điều kiện giảm giá, shipping, tax, rounding và overflow được ghi |
| Baseline | Test cũ và kết quả đại diện trước sửa |
| Diff cấu trúc | Các method/class được trích hoặc di chuyển |
| Behavior diff | Không có thay đổi ngoài contract cũ; mọi khác biệt được giải thích |
| Test | Characterization, boundary và integration liên quan |
| Side effect | Persistence/event/payment/order không đổi ngoài chủ đích |
| Dependency | Hướng phụ thuộc rõ, không tạo cycle hoặc abstraction vô nghĩa |
| Rollback | Có thể revert cấu trúc mà không đảo ngược migration ngoài ý muốn |
| Kết luận | PASS, NEEDS EVIDENCE hoặc BEHAVIOR CHANGE REQUIRED |

### 11.1. Mẫu kết luận review

~~~text
Scope:
- CheckoutService.totalVnd
- Structural extraction of subtotal, discount, shipping and tax calculation

Behavior contract checked:
- VIP threshold remains strict greater-than 100000 VND
- Discount and tax use HALF_UP rounding to whole VND
- Shipping threshold is evaluated after discount
- Exact arithmetic continues to reject overflow

Evidence:
- Characterization tests pass before and after
- Boundary fixtures produce identical totals
- No persistence, event or external payment path is involved in this calculation
- Callers and public return type remain unchanged

Differences:
- No intentional behavior change in this refactor

Limitations:
- Full invoice persistence is verified by a separate integration suite

Decision:
- Structural refactor accepted; discount threshold change requires a separate behavior-change item
~~~

Mẫu này giúp người review hiểu phạm vi chứng minh. Không ghi “all behavior unchanged” nếu chỉ chạy một số unit test.

## 12. Tách thay đổi cấu trúc khỏi thay đổi hành vi trong các code smell khác

| Code smell | Refactor cấu trúc có thể làm | Behavior change cần tách riêng |
| --- | --- | --- |
| Long Method | Extract Method, đặt tên các bước, giữ nguyên thứ tự và điều kiện | Thay thứ tự xử lý hoặc bỏ một nhánh |
| Large Class | Extract Class/Move Method theo owner, giữ API và kết quả | Thay quyền sở hữu dữ liệu hoặc semantics giữa module |
| Duplicate Code | Extract Policy/Module nếu cùng rule, giữ output | Đồng nhất hai rule trước đây khác nhau |
| Feature Envy | Move Method hoặc chuyển behavior về owner dữ liệu | Thay validation hoặc cách cập nhật object |
| Shotgun Surgery | Tập trung rule có cùng owner, chuyển consumer qua contract | Thay schema, version policy hoặc semantics của các consumer |
| Primitive Obsession | Introduce Value Object/Parameter Object với mapping tương đương | Thay validation, format, unit hoặc range |
| Global Data | Encapsulate State/Inject Configuration | Thay lifecycle, default hoặc phạm vi cấu hình |
| Repeated Conditionals | Extract Policy/Strategy giữ nguyên nhánh và precedence | Thay thứ tự ưu tiên hoặc điều kiện lựa chọn |
| Dead Code | Xóa code sau khi chứng minh không còn caller | Xóa endpoint/feature đang được consumer sử dụng |
| Temporary Field | Encapsulate state hoặc tách object lifecycle | Thay thời điểm field được tạo, reset hoặc persisted |

Ví dụ: khi hợp nhất hai bản tính phí giống nhau, nếu checkout và invoice có khác biệt rounding, trước hết phải xác định đó là bug hay hai contract khác nhau. Không dùng refactor để âm thầm làm hai luồng có cùng kết quả.

## 13. Các tình huống cần đặc biệt thận trọng

### 13.1. API public

Đổi tên method, field hoặc exception có thể phá consumer dù nội bộ code sạch hơn. Dùng adapter, deprecation hoặc versioning khi cần. Contract test cần bao gồm consumer thực tế.

### 13.2. Dữ liệu đã lưu

Refactor không nên tự viết lại dữ liệu lịch sử. Nếu thay schema hoặc representation, tách migration và xác định backfill, dual-read/write, rollback hoặc forward-fix.

### 13.3. Event và message

Thay thứ tự publish, payload hoặc delivery semantics có thể ảnh hưởng consumer. Kiểm tra outbox/transaction, schema compatibility, retry và idempotency.

### 13.4. Tiền và rounding

Không chuyển BigDecimal sang double, không đổi scale hoặc rounding chỉ để code ngắn hơn. Test các boundary và xác nhận currency precision.

### 13.5. Concurrency

Thay synchronized block, lock, cache hoặc lifecycle có thể đổi behavior dưới tải. Unit test tuần tự không đủ; cần test concurrency hoặc telemetry theo rủi ro.

### 13.6. Hiệu năng và resource

Một refactor có thể tạo object allocation, query hoặc network call nhiều hơn. Nếu performance là contract/SLO, đo cùng workload trước/sau. Không tuyên bố behavior giữ nguyên nếu latency/throughput có cam kết bị vi phạm.

### 13.7. Logging và observability

Đổi log message nội bộ có thể không phải behavior người dùng, nhưng field audit, trace correlation hoặc alert rule có thể được hệ thống khác sử dụng. Xác định consumer của observability data trước khi xóa.

## 14. Tiêu chí hoàn tất và cách báo cáo

Một refactor chỉ nên được đánh dấu hoàn tất khi có bằng chứng đủ cho phạm vi đã công bố.

### 14.1. Checklist

- [ ] Problem statement nêu rõ smell/rủi ro và phạm vi.
- [ ] Behavior contract đã được xác định.
- [ ] Baseline và revision trước sửa được ghi.
- [ ] Characterization/contract test phù hợp đã được tạo hoặc xác minh.
- [ ] Diff cấu trúc không chứa behavior change ngoài dự kiến.
- [ ] Các khác biệt output đã được phân loại.
- [ ] Side effect, transaction và error path liên quan đã được kiểm tra.
- [ ] Caller và dependency direction đã được xem.
- [ ] Test thực sự được discovery và chạy.
- [ ] Metric được đo cùng scope nếu dùng để đánh giá.
- [ ] Code cũ chỉ bị xóa sau khi xác minh không còn consumer.
- [ ] Rủi ro chưa kiểm chứng và giới hạn được ghi.
- [ ] Behavior change còn lại được tách thành item riêng.

### 14.2. Ba trạng thái đánh giá

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS — behavior preserved within stated scope** | Các contract đã nêu có bằng chứng phù hợp; không thấy behavior change ngoài chủ đích |
| **NEEDS EVIDENCE** | Test hoặc quan sát chưa bao phủ một boundary quan trọng; cần bổ sung trước khi kết luận |
| **BEHAVIOR CHANGE REQUIRED/DETECTED** | Có khác biệt behavior; cần requirement và acceptance test riêng, hoặc phải sửa regression |

Tránh dùng PASS như lời khẳng định toán học rằng mọi input đều tương đương. Ghi phạm vi và giới hạn của bằng chứng.

## 15. Những sai lầm thường gặp

1. **“Refactor nghĩa là test vẫn xanh.”** Test hiện có có thể không kiểm tra behavior quan trọng.
2. **“Chỉ cần so sánh return value.”** Side effect, exception, ordering, persistence và event cũng có thể là contract.
3. **“Characterization test chứng minh behavior hiện tại là đúng.”** Nó chỉ ghi nhận điều đang xảy ra.
4. **“Bug cũ phải được giữ vì baseline.”** Bug có thể được sửa, nhưng phải tách thành behavior change có chủ đích.
5. **“Đổi điều kiện biên là cleanup nhỏ.”** Đây là thay đổi điều kiện và kết quả tại boundary.
6. **“Tách class luôn giữ behavior.”** Constructor, lifecycle, transaction và dependency wiring có thể thay đổi.
7. **“Code diff nhỏ nghĩa là rủi ro nhỏ.”** Một thay đổi rounding hoặc quyền truy cập rất nhỏ có thể có tác động lớn.
8. **“Code diff lớn nghĩa là behavior đã đổi.”** Di chuyển nhiều method có thể giữ contract nếu được kiểm chứng.
9. **“Coverage cao đủ chứng minh tương đương.”** Coverage không chứng minh assertion có ý nghĩa.
10. **“Golden master là nguồn chân lý.”** Snapshot có thể chứa bug, nondeterminism hoặc dữ liệu không đại diện.
11. **“Differential test có thể chạy cả hai implementation trên production.”** Side effect có thể bị thực hiện hai lần.
12. **“Test unit pass nghĩa là transaction giữ nguyên.”** Cần integration test đúng boundary.
13. **“Exception message không quan trọng.”** Public error mapping hoặc consumer có thể dựa vào nó.
14. **“Log nào cũng là internal.”** Audit và observability có consumer thực tế.
15. **“Có thể thay BigDecimal bằng double để đơn giản.”** Độ chính xác và rounding có thể đổi.
16. **“Tách method và đổi business rule cùng lúc tiết kiệm review.”** Khi fail khó xác định nguyên nhân.
17. **“Một PR phải chứa toàn bộ migration.”** Có thể chia tương thích từng bước.
18. **“Không cần xem caller nếu API private.”** Reflection, framework wiring và scheduled job có thể gọi gián tiếp.
19. **“Xóa implementation cũ sau khi thêm implementation mới.”** Cần xác minh mọi consumer đã chuyển.
20. **“Không có output khác nghĩa là không có behavior khác.”** Side effect hoặc concurrency có thể chưa được quan sát.
21. **“Refactor không cần đo hiệu năng.”** Nếu SLO hoặc resource là contract, phải kiểm tra.
22. **“Một test fail sau refactor chắc chắn là regression.”** Có thể test sai, flaky hoặc bug cũ; cần phân loại.
23. **“Có thể cập nhật expected để test pass.”** Expected chỉ được đổi khi behavior change được phê duyệt.
24. **“Tách PR luôn bắt buộc.”** Có thể tách commit hoặc section review, miễn diff và evidence phân biệt được.
25. **“PASS nghĩa là không còn rủi ro.”** PASS chỉ áp dụng trong phạm vi đã kiểm chứng.

## 16. Bài tập vận dụng

### Tình huống A — Extract Method làm đổi thứ tự

Một method ban đầu validate coupon, tính discount rồi tính tax. Sau khi refactor, tax được tính trước discount vì các phép tính được chuyển vào hai helper.

Câu hỏi:

1. Đây có còn là behavior-preserving refactor không?
2. Test nào sẽ phát hiện thay đổi?
3. Có thể dùng cùng input để so sánh output cũ/mới không?
4. Ai xác nhận thứ tự nghiệp vụ đúng?
5. Nếu thứ tự mới là yêu cầu, cần tách bước nào?

### Tình huống B — Characterization test ghi lại bug

Test cũ cho thấy VIP đúng ngưỡng 100.000 không được giảm, nhưng product owner xác nhận phải được giảm.

Câu hỏi:

1. Có nên giữ characterization test cũ mãi không?
2. Test nào bảo vệ behavior cũ trong bước refactor?
3. Test nào biểu diễn requirement mới?
4. Làm sao review riêng structural diff và behavior diff?
5. Giao dịch đã tạo có bị tính lại không?

### Tình huống C — Return value không đổi nhưng event đổi

Sau khi chuyển method sang class khác, tổng tiền vẫn giống nhưng event InvoiceIssued được publish trước khi transaction commit.

Câu hỏi:

1. Vì sao unit test chưa đủ?
2. Consumer event có thể quan sát khác biệt nào?
3. Integration test nào xác minh commit/publish order?
4. Có cần outbox không?
5. Kết luận review nên là PASS hay NEEDS EVIDENCE?

### Tình huống D — Snapshot khác do timestamp

Differential test cho thấy output cũ/mới khác timestamp tạo tự động nhưng các field nghiệp vụ giống nhau.

Câu hỏi:

1. Timestamp có thuộc contract không?
2. Có thể normalize field nào khi so sánh?
3. Có nên bỏ mọi timestamp khỏi assertion không?
4. Nếu timestamp dùng để audit hoặc ordering thì sao?
5. Cần ghi giới hạn differential test thế nào?

### Tình huống E — Tách class làm tăng latency

Sau Extract Class, một method gọi repository hai lần thay vì một lần; unit test vẫn pass.

Câu hỏi:

1. Đây có phải behavior change hay performance regression?
2. SLO nào bị ảnh hưởng?
3. Trace/query count nào cần xem?
4. Có thể giữ boundary mới nhưng gom dữ liệu một lần không?
5. Khi nào phải rollback hoặc sửa tiếp?

### Tình huống F — Public API đổi tên

Một method public được đổi tên để phản ánh domain rõ hơn. Internal tests pass nhưng một consumer cũ không compile.

Câu hỏi:

1. Refactor nội bộ có giữ compatibility không?
2. Cần deprecation, adapter hay versioning?
3. Contract test nào phải chạy?
4. Ai xác nhận consumer đã chuyển?
5. Khi nào có thể xóa API cũ?

### Bài tập tổng hợp — Hồ sơ bằng chứng cho một refactor

Chọn một smell trong hệ thống giả định và lập hồ sơ:

| Trường | Bằng chứng cần ghi |
| --- | --- |
| Smell/rủi ro | Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery hoặc smell khác |
| Phạm vi | Class/module, caller và use case |
| Mục tiêu cấu trúc | Điều gì sẽ rõ hơn hoặc giảm coupling? |
| Behavior contract | Return, exception, side effect, ordering, data, time, concurrency |
| Baseline | Revision, test report, fixture và output |
| Known bugs | Behavior sai đã biết và nguồn xác nhận |
| Refactor slice | Một thay đổi cấu trúc có thể review riêng |
| Behavior diff | Những khác biệt được phép/không được phép |
| Test strategy | Characterization, unit, contract, integration, E2E |
| Differential/property | Input và field được so sánh |
| Safety | Migration, flag, rollback, idempotency |
| Result | PASS, NEEDS EVIDENCE hoặc BEHAVIOR CHANGE REQUIRED |
| Limitations | Phần nào chưa được kiểm chứng |
| Next action | Bước nhỏ tiếp theo và owner |

Kết luận bằng cách trả lời:

1. Bằng chứng nào cho thấy cấu trúc đã thay đổi theo mục tiêu?
2. Bằng chứng nào cho thấy behavior được giữ trong phạm vi công bố?
3. Khác biệt nào là bug cũ hoặc behavior change có chủ đích?
4. Điều gì vẫn chưa thể kết luận?
5. Điều kiện nào cho phép đóng refactor và mở một behavior-change item riêng?

Một hồ sơ tốt phải cho reviewer khác có thể tái hiện cách bạn đi đến kết luận, kể cả khi họ không đồng ý với lựa chọn refactor.

## Ghi nhớ

**Tách thay đổi cấu trúc khỏi thay đổi hành vi để mỗi kết luận có bằng chứng riêng.** Trước refactor, xác định contract quan sát được, baseline và behavior cũ; trong refactor, thay đổi cấu trúc từng lát cắt và kiểm tra kết quả, exception, side effect, ordering, dữ liệu cùng dependency; sau refactor, phân loại mọi khác biệt. Characterization test ghi nhận hiện trạng chứ không hợp thức hóa bug. Khi requirement thay đổi, viết acceptance test và thực hiện behavior change riêng, có owner và lộ trình tương thích. **Chỉ kết luận behavior được giữ trong phạm vi đã kiểm chứng; nói rõ giới hạn thay vì khẳng định quá mức.**
