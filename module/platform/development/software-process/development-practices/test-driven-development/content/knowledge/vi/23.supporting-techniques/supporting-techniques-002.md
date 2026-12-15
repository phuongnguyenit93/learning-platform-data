# Chuyển quy tắc bất biến thành thuộc tính có thể kiểm tra

Trong chương **Kỹ thuật bổ trợ** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, một quy tắc bất biến (invariant) là điều kiện phải luôn đúng đối với mọi trạng thái hợp lệ hoặc sau mọi thao tác được phép. Ví dụ, số dư tài khoản không âm, tổng tiền đơn hàng bằng tổng các dòng hàng, chuyển tiền không làm thay đổi tổng tài sản nếu không có phí, hoặc mã sản phẩm sau chuẩn hóa không thay đổi khi chuẩn hóa lần nữa.

Khi chỉ viết kiểm thử theo ví dụ cụ thể, nhóm thường kiểm tra một số đầu vào đã chọn trước. Những ví dụ đó rất quan trọng để diễn đạt yêu cầu và kiểm tra ranh giới, nhưng có thể bỏ sót tổ hợp dữ liệu mà người viết test chưa nghĩ đến. Chuyển invariant thành thuộc tính (property) cho phép mô tả quan hệ phải đúng trên một miền đầu vào, sau đó sinh nhiều dữ liệu để tìm phản ví dụ.

Kỹ thuật này thường được gọi là property-based testing. Nó bổ sung cho kiểm thử ví dụ truyền thống trong TDD: ví dụ cụ thể giúp giải thích hành vi; thuộc tính kiểm tra quy luật tổng quát trên nhiều dữ liệu được sinh tự động.

## Phân biệt invariant, property và một ví dụ kiểm thử

Ba khái niệm liên quan nhưng có vai trò khác nhau:

- **Invariant:** điều kiện luôn phải đúng với trạng thái hợp lệ của miền nghiệp vụ. Ví dụ: số lượng trong một dòng đơn hàng luôn lớn hơn 0.
- **Property:** phát biểu có thể kiểm tra về hành vi hoặc quan hệ giữa đầu vào và đầu ra. Ví dụ: thêm số tiền 0 không làm thay đổi tổng tiền.
- **Example-based test:** một ví dụ cố định với đầu vào và expected cụ thể. Ví dụ: 2 sản phẩm giá 15.000 đồng có tổng là 30.000 đồng.

Một invariant có thể được kiểm tra bằng một assertion trên một trạng thái. Property-based testing mở rộng điều đó bằng cách tạo nhiều trạng thái hoặc đầu vào thỏa điều kiện ban đầu rồi kiểm tra cùng một quy luật.

| Cách kiểm thử | Câu hỏi | Ví dụ |
|---|---|---|
| Kiểm thử ví dụ | Với đầu vào này, kết quả cụ thể có đúng không? | 2 × 15.000 = 30.000 |
| Kiểm thử invariant | Trạng thái có luôn thỏa điều kiện miền không? | Số dư không âm |
| Kiểm thử property | Quan hệ này có đúng trên toàn miền đầu vào hợp lệ không? | Cộng 0 không đổi giá trị |
| Kiểm thử trường hợp biên | Điều gì xảy ra tại giới hạn hoặc ngay ngoài giới hạn? | Số tiền 0, số âm, giá trị lớn nhất |

Không phải mọi invariant đều cần một framework sinh dữ liệu. Nếu một quy tắc có miền rất nhỏ, các ví dụ liệt kê có thể đủ. Property-based testing hữu ích khi miền đầu vào lớn, có nhiều tổ hợp hoặc có quan hệ tổng quát mà ta muốn kiểm tra trên nhiều giá trị.

## Bắt đầu từ quy tắc nghiệp vụ, không bắt đầu từ framework

Trước khi viết property, hãy diễn đạt quy tắc bằng ngôn ngữ miền. Một property tốt trả lời được ba câu hỏi:

1. **Đầu vào nào được xem là hợp lệ?** Xác định tiền điều kiện, giới hạn và trạng thái ban đầu.
2. **Điều gì phải luôn đúng?** Nêu kết quả, quan hệ hoặc invariant cần bảo vệ.
3. **Điều kiện nào không thuộc phạm vi?** Nêu rõ trường hợp bị từ chối, giới hạn số học hoặc ngoại lệ của quy tắc.

Ví dụ, câu “chuyển tiền phải giữ nguyên tổng số dư” chưa đủ chính xác nếu hệ thống có phí, tỷ giá hoặc làm tròn. Cần bổ sung điều kiện: chuyển giữa hai tài khoản cùng loại tiền, không thu phí, giao dịch hợp lệ và không vượt số dư nguồn. Nếu không xác định tiền điều kiện, property có thể đúng với một mô hình giả định nhưng sai với sản phẩm thực tế.

Một cách viết rõ hơn:

> Với hai tài khoản cùng loại tiền và một giao dịch hợp lệ không có phí, tổng số dư của hai tài khoản sau giao dịch bằng tổng số dư trước giao dịch.

Đây là phát biểu có thể chuyển thành kiểm thử. Các trường hợp tài khoản khác loại tiền, giao dịch có phí hoặc số tiền vượt số dư cần property hoặc example test riêng.

## Phân loại các dạng thuộc tính thường gặp

Một số dạng property có thể áp dụng cho nhiều miền nghiệp vụ:

| Dạng thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Bất biến trạng thái | Trạng thái luôn thỏa điều kiện | Số dư không âm |
| Tính đồng nhất | Thao tác với giá trị trung tính không đổi kết quả | Cộng 0 không đổi số tiền |
| Tính giao hoán | Đổi thứ tự toán hạng không đổi kết quả | A + B = B + A |
| Tính kết hợp | Cách nhóm phép toán không đổi kết quả | (A + B) + C = A + (B + C) |
| Tính lũy đẳng | Lặp thao tác không làm thay đổi kết quả sau lần đầu | Chuẩn hóa hai lần bằng chuẩn hóa một lần |
| Tính bảo toàn | Một đại lượng không đổi sau thao tác | Tổng số dư trước và sau chuyển tiền |
| Tính đơn điệu | Đầu vào tăng theo một chiều thì đầu ra không giảm hoặc không tăng | Tăng số lượng không làm tổng giá giảm |
| Tính thuận nghịch hoặc round-trip | Chuyển đi rồi chuyển lại khôi phục giá trị trong điều kiện đã nêu | Encode rồi decode trả lại dữ liệu |
| Tính bất biến theo thứ tự | Hoán vị đầu vào không đổi kết quả | Tổng đơn hàng không phụ thuộc thứ tự dòng |
| Tính nhất quán giữa các cách tính | Hai đường biểu diễn cùng hợp đồng cho kết quả tương đương | Tổng từ các dòng bằng tổng được tính từ chi tiết |

Không áp dụng máy móc các tính chất đại số. Ví dụ, số thực dấu phẩy động có thể không kết hợp chính xác do sai số biểu diễn. Phép chia nguyên có làm tròn cũng có thể phá vỡ một số tính chất. Hãy kiểm tra đúng ngữ nghĩa mà nghiệp vụ yêu cầu.

## Ví dụ: biến invariant của Money thành property

Giả sử hệ thống biểu diễn tiền bằng đơn vị nhỏ nhất, chẳng hạn đồng hoặc xu, dưới dạng số nguyên. Đối tượng Money không cho phép giá trị âm. Phép cộng phải phát hiện tràn số thay vì âm thầm quay vòng.

~~~java
record Money(long minorUnits) {
    Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                "money must be non-negative"
            );
        }
    }

    Money plus(Money other) {
        return new Money(
            Math.addExact(minorUnits, other.minorUnits)
        );
    }

    static Money zero() {
        return new Money(0);
    }
}
~~~

Một số quy tắc có thể kiểm tra:

- Giá trị Money luôn không âm.
- Cộng số tiền 0 không làm thay đổi số tiền.
- Phép cộng có tính giao hoán.
- Phép cộng có tính kết hợp trong miền không tràn số.
- Cộng hai số tiền hợp lệ không tạo ra giá trị âm.
- Giá trị vượt phạm vi long phải báo lỗi số học thay vì tạo kết quả sai.

Property-based testing với jqwik có thể sinh nhiều giá trị hợp lệ:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyProperties {
    @Provide
    Arbitrary<Money> amounts() {
        return Arbitraries.longs()
            .between(0, 1_000_000)
            .map(Money::new);
    }

    @Property(tries = 500)
    void zeroIsTheAdditiveIdentity(
        @ForAll("amounts") Money amount
    ) {
        assertEquals(
            amount,
            amount.plus(Money.zero())
        );
    }

    @Property(tries = 500)
    void additionIsCommutative(
        @ForAll("amounts") Money left,
        @ForAll("amounts") Money right
    ) {
        assertEquals(
            left.plus(right),
            right.plus(left)
        );
    }

    @Property(tries = 500)
    void additionIsAssociative(
        @ForAll("amounts") Money first,
        @ForAll("amounts") Money second,
        @ForAll("amounts") Money third
    ) {
        assertEquals(
            first.plus(second).plus(third),
            first.plus(second.plus(third))
        );
    }
}
~~~

Generator chỉ sinh số từ 0 đến 1.000.000 nên tổng của tối đa ba giá trị nằm trong miền an toàn của kiểu long. Đây là lựa chọn có chủ đích: các property cộng số tiền ở trên nói về phép cộng trong miền không tràn. Tràn số là một hợp đồng riêng và cần example test:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyBoundaryTest {
    @Test
    void rejectsAdditionThatOverflowsLong() {
        Money largest = new Money(Long.MAX_VALUE);
        Money one = new Money(1);

        assertThrows(
            ArithmeticException.class,
            () -> largest.plus(one)
        );
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Money(-1)
        );
    }
}
~~~

Hai loại kiểm thử bổ sung cho nhau. Property kiểm tra quy luật trên nhiều giá trị phổ biến; example test khóa chặt hành vi tại ranh giới đặc biệt. Không nên thu hẹp generator đến mức né mọi dữ liệu khó mà quên kiểm tra các giới hạn quan trọng.

## Property cần tiền điều kiện và miền sinh dữ liệu đúng

Generator (bộ sinh dữ liệu) quyết định những đầu vào nào được đưa vào property. Nếu generator sinh dữ liệu không hợp lệ, test có thể thất bại vì vi phạm tiền điều kiện thay vì vì lỗi trong hành vi đang kiểm tra.

Có hai cách xử lý:

- Tạo generator chỉ sinh dữ liệu hợp lệ theo miền.
- Dùng giả định để loại bỏ đầu vào không thỏa tiền điều kiện, nhưng không nên loại bỏ quá nhiều mẫu khiến kiểm thử ít giá trị.

Ví dụ, property chuyển tiền chỉ áp dụng khi số tiền lớn hơn 0 và không vượt số dư nguồn. Generator có thể sinh số tiền trước, sinh phần số dư còn lại, rồi tạo số dư nguồn bằng tổng hai giá trị:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

record TransferCase(
    long sourceBalance,
    long targetBalance,
    long amount
) {}

record TransferResult(long sourceBalance, long targetBalance) {}

interface TransferService {
    TransferResult transfer(
        long sourceBalance,
        long targetBalance,
        long amount
    );
}

final class TransferServiceImpl implements TransferService {
    @Override
    public TransferResult transfer(
        long sourceBalance,
        long targetBalance,
        long amount
    ) {
        if (sourceBalance < 0 || targetBalance < 0
                || amount <= 0 || amount > sourceBalance) {
            throw new IllegalArgumentException("invalid transfer");
        }

        return new TransferResult(
            sourceBalance - amount,
            Math.addExact(targetBalance, amount)
        );
    }
}

class TransferProperties {
    private final TransferService transferService = new TransferServiceImpl();

    @Provide
    Arbitrary<TransferCase> validTransfers() {
        Arbitrary<Long> amounts =
            Arbitraries.longs().between(1, 1_000_000);
        Arbitrary<Long> remaining =
            Arbitraries.longs().between(0, 1_000_000);
        Arbitrary<Long> targets =
            Arbitraries.longs().between(0, 1_000_000);

        return Combinators.combine(amounts, remaining, targets)
            .as((amount, left, target) ->
                new TransferCase(amount + left, target, amount)
            );
    }

    @Property(tries = 500)
    void transferPreservesCombinedBalance(
        @ForAll("validTransfers") TransferCase sample
    ) {
        TransferResult result = transferService.transfer(
            sample.sourceBalance(),
            sample.targetBalance(),
            sample.amount()
        );

        long before =
            sample.sourceBalance() + sample.targetBalance();
        long after =
            result.sourceBalance() + result.targetBalance();

        assertEquals(before, after);
        assertEquals(
            sample.sourceBalance() - sample.amount(),
            result.sourceBalance()
        );
        assertEquals(
            sample.targetBalance() + sample.amount(),
            result.targetBalance()
        );
    }
}
~~~

Ví dụ giả định không có phí, không đổi tiền và các số dư nằm trong phạm vi an toàn. Trong hệ thống thật, có thể cần kiểm tra thêm quyền giao dịch, tài khoản đóng, giới hạn chuyển tiền, phí và tính nguyên tử. Mỗi điều kiện đó là một hợp đồng khác, không nên nhồi tất cả vào một property khó đọc.

Nếu generator dùng phép cộng để tạo sourceBalance, hãy bảo đảm các giới hạn sinh dữ liệu không thể tràn số. Generator cũng là mã cần được xem xét và kiểm thử; một generator sai có thể khiến property bỏ qua vùng dữ liệu quan trọng.

## Tính lũy đẳng: ví dụ với chuẩn hóa mã sản phẩm

Một phép chuẩn hóa thường nên có tính lũy đẳng: sau khi chuẩn hóa một lần, chuẩn hóa lại không làm thay đổi kết quả.

Giả sử mã sản phẩm được loại bỏ khoảng trắng ở hai đầu và chuyển thành chữ hoa theo locale độc lập:

~~~java
import java.util.Locale;

final class SkuNormalizer {
    String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = raw.strip().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}
~~~

Property:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SkuNormalizerProperties {
    private final SkuNormalizer normalizer = new SkuNormalizer();

    @Provide
    Arbitrary<String> nonBlankSkus() {
        return Arbitraries.strings()
            .ofMinLength(1)
            .ofMaxLength(30)
            .filter(value -> !value.isBlank());
    }

    @Property(tries = 500)
    void normalizationIsIdempotent(
        @ForAll("nonBlankSkus") String raw
    ) {
        String once = normalizer.normalize(raw);
        String twice = normalizer.normalize(once);

        assertEquals(once, twice);
    }
}
~~~

Jqwik sinh chuỗi không null; chuỗi rỗng hoặc chỉ có khoảng trắng sẽ bị từ chối theo hợp đồng hiện tại. Vì vậy cần thêm example test cho đầu vào bị từ chối:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class SkuNormalizerBoundaryTest {
    private final SkuNormalizer normalizer = new SkuNormalizer();

    @Test
    void rejectsBlankSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> normalizer.normalize("   ")
        );
    }

    @Test
    void rejectsNullSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> normalizer.normalize(null)
        );
    }
}
~~~

Property lũy đẳng không chứng minh mọi mã đều hợp lệ hoặc đúng quy tắc phân loại. Nó chỉ xác nhận một quan hệ cụ thể. Nếu SKU còn phải tuân theo độ dài, tiền tố hoặc bảng ký tự, cần property và example test riêng cho những ràng buộc đó.

## Tính bất biến theo thứ tự và phép biến đổi

Nhiều phép tính tổng hợp không nên phụ thuộc thứ tự phần tử. Ví dụ, tổng giá trị các dòng hàng không đổi khi sắp xếp lại danh sách dòng hàng.

Có thể viết property theo hướng biến đổi đầu vào:

~~~java
@Property
void orderTotalDoesNotDependOnLineOrder(
    @ForAll("validOrderLines") List<OrderLine> lines
) {
    List<OrderLine> reversed = new ArrayList<>(lines);
    Collections.reverse(reversed);

    assertEquals(
        calculator.total(lines),
        calculator.total(reversed)
    );
}
~~~

Generator validOrderLines cần tạo danh sách không null, số lượng dương và đơn giá trong phạm vi không gây tràn. Nếu tổng tiền có quy tắc làm tròn hoặc phân bổ chiết khấu theo từng dòng, thứ tự có thể ảnh hưởng đến kết quả; khi đó property này chỉ đúng nếu hợp đồng nghiệp vụ xác nhận phép tính độc lập thứ tự.

Một số quan hệ biến đổi hữu ích khác:

- Thêm một dòng có giá trị 0 không làm thay đổi tổng nếu miền cho phép dòng 0.
- Sắp xếp danh sách theo mã không làm thay đổi tổng.
- Lọc bỏ phần tử không liên quan không làm thay đổi kết quả của phép tính trên phần còn lại.
- Encode rồi decode khôi phục dữ liệu ban đầu nếu định dạng hỗ trợ round-trip.
- Chuẩn hóa rồi chuẩn hóa lần nữa giữ nguyên kết quả.
- Chia một tập dữ liệu thành hai phần, tính riêng rồi kết hợp phải tương đương tính trên toàn bộ tập nếu phép tổng hợp có tính kết hợp.

Những quan hệ này giúp kiểm tra hành vi mà không cần biết trước một expected riêng cho mọi đầu vào.

## Metamorphic testing khi khó có expected độc lập

Đôi khi không dễ xác định kết quả đúng cho một đầu vào phức tạp. Metamorphic testing kiểm tra quan hệ giữa nhiều lần chạy với đầu vào được biến đổi theo quy tắc đã biết.

Ví dụ, một bộ chuyển đổi danh sách sản phẩm có thể nhận một danh sách và trả về danh sách đã chuẩn hóa. Nếu hoán vị đầu vào, kết quả sau khi sắp xếp theo khóa cũng phải tương đương. Nếu thêm một phần tử trùng lặp, số lượng phần tử kết quả có thể tăng theo đúng quy tắc loại trùng.

Một metamorphic relation cần có cơ sở nghiệp vụ. Không nên giả định mọi phép biến đổi đều bảo toàn kết quả. Ví dụ, đổi thứ tự các giao dịch có thể thay đổi số dư trung gian hoặc kết quả nếu có giới hạn số dư tại từng bước, dù tổng số học cuối cùng giống nhau.

Khi dùng metamorphic testing:

1. Chọn một đầu vào hợp lệ.
2. Xác định phép biến đổi đầu vào có ý nghĩa.
3. Phát biểu quan hệ giữa kết quả ban đầu và kết quả sau biến đổi.
4. Kiểm tra quan hệ đó trên nhiều dữ liệu được sinh.
5. Bổ sung ví dụ cụ thể để làm rõ trường hợp ngoại lệ.

## Shrinking giúp tìm phản ví dụ dễ hiểu

Khi một property thất bại, dữ liệu được sinh có thể rất lớn hoặc phức tạp. Shrinking (thu nhỏ dữ liệu) là quá trình framework tìm một đầu vào nhỏ hơn nhưng vẫn làm property thất bại.

Ví dụ, property kiểm tra tổng đơn hàng không phụ thuộc thứ tự thất bại với danh sách 30 dòng. Shrinking có thể rút danh sách về 2 dòng với giá trị nhỏ, giúp phát hiện nguyên nhân là phép làm tròn hoặc tràn số ở một tổ hợp cụ thể.

Một phản ví dụ nhỏ thường giúp:

- Hiểu điều kiện làm lỗi xuất hiện.
- Viết example-based regression test rõ ràng.
- Xác định property có tiền điều kiện thiếu hay không.
- Phân biệt lỗi sản phẩm với generator sai.
- Tạo một ca Red cụ thể trước khi sửa implementation.

Không nên bỏ qua phản ví dụ chỉ vì test chạy lại không gặp lỗi. Hãy lưu đầu vào, seed hoặc thông tin replay mà framework cung cấp, rồi chuyển nguyên nhân thành kiểm thử hồi quy khi phù hợp.

## Tính xác định và khả năng tái hiện

Property-based testing sinh dữ liệu tự động, nhưng kiểm thử phải có khả năng tái hiện khi thất bại. Framework thường cung cấp seed hoặc thông tin replay trong báo cáo. Khi một lần chạy tìm thấy phản ví dụ:

- Lưu seed/replay token cùng phiên bản test và môi trường.
- Chạy lại đúng trường hợp thất bại để xác nhận.
- Kiểm tra generator có tạo đúng miền dữ liệu dự kiến.
- Chuyển phản ví dụ tối thiểu thành example test nếu nó đại diện cho lỗi quan trọng.
- Không đổi seed liên tục để tránh nhìn thấy lỗi.

Dùng seed cố định cho một test có thể giúp tái hiện, nhưng chỉ chạy một seed duy nhất sẽ giảm độ đa dạng dữ liệu. Có thể để framework chọn seed mới ở các lần chạy thông thường và lưu seed của lần lỗi để replay. Nếu CI cần hoàn toàn tái lập, cấu hình seed rõ ràng theo cơ chế framework và ghi lại nó trong log.

## Kết hợp property-based test với Red–Green–Refactor

Property-based testing vẫn tuân theo TDD. Thay đổi chủ yếu là test mô tả một quy luật thay vì một đầu vào đơn lẻ.

Một trình tự hữu ích:

1. **Đọc yêu cầu và xác định invariant:** phát biểu điều kiện phải đúng bằng ngôn ngữ miền.
2. **Xác định tiền điều kiện:** mô tả trạng thái và đầu vào hợp lệ.
3. **Viết property trước implementation:** dùng tên thể hiện quy luật và assertion rõ ràng.
4. **Tạo generator có chủ đích:** bao phủ miền hợp lệ và các phân vùng quan trọng.
5. **Chạy để thấy Red:** xác nhận property có thể phát hiện lỗi hoặc thiếu hành vi.
6. **Triển khai tối thiểu:** làm cho property đúng mà không phá hợp đồng hiện có.
7. **Refactor:** đơn giản hóa logic và generator trong khi property vẫn xanh.
8. **Bổ sung example test:** khóa các ranh giới, lỗi đã tìm thấy và trường hợp nghiệp vụ dễ hiểu.
9. **Chạy lại với nhiều dữ liệu:** quan sát phản ví dụ, thời gian chạy và khả năng tái hiện.

Property không nhất thiết phải thay thế mọi ví dụ. Một test có tên “không cho phép số dư âm sau giao dịch” có thể bổ sung cho property bảo toàn tổng số dư. Example test thường dễ đọc hơn cho các quy tắc cụ thể và giúp báo cáo lỗi gần với ngôn ngữ nghiệp vụ.

## Thiết kế generator có chất lượng

Generator không chỉ tạo dữ liệu ngẫu nhiên. Nó thể hiện hiểu biết về miền và quyết định phần nào của không gian đầu vào được kiểm tra.

Một generator tốt nên:

- Sinh dữ liệu hợp lệ theo tiền điều kiện của property.
- Bao phủ các phân vùng quan trọng, không chỉ dữ liệu trung bình.
- Tạo đủ giá trị gần biên như 0, 1, giới hạn tối đa và giá trị sát ngưỡng.
- Tránh tạo quá nhiều dữ liệu vô nghĩa khiến framework phải loại bỏ.
- Có kích thước và cấu trúc đủ nhỏ để shrinking hữu ích.
- Được đặt tên theo miền, ví dụ validOrders hoặc positiveBalances.
- Có thể tái hiện khi lưu seed hoặc replay data.

Có thể tạo generator riêng cho từng loại dữ liệu thay vì dùng một generator chung cho mọi property. Ví dụ, positiveQuantity không nên sinh 0 hoặc số âm nếu property giả định số lượng hợp lệ; nhưng một generator khác cần sinh cả số 0 và số âm để kiểm tra hành vi từ chối.

Không nên để generator loại bỏ mọi giá trị biên. Nếu tất cả giá trị đều nằm ở giữa miền, property có thể chạy hàng nghìn lần mà không kiểm tra được ranh giới quan trọng.

## Khi nào property-based testing không phù hợp?

Property-based testing không phải lựa chọn bắt buộc cho mọi bài toán.

Nó có thể không mang lại nhiều lợi ích khi:

- Miền đầu vào rất nhỏ và có thể liệt kê đầy đủ.
- Hành vi được quy định bằng một vài ví dụ cụ thể, không có quan hệ tổng quát rõ.
- Việc sinh dữ liệu hợp lệ quá phức tạp so với giá trị thu được.
- Expected cần được đánh giá bởi con người hoặc nguồn dữ liệu bên ngoài.
- Property được phát biểu mơ hồ và không thể xác định tiền điều kiện.
- Framework hoặc generator khiến test khó đọc hơn rất nhiều so với ví dụ thông thường.

Trong những trường hợp này, dùng example-based test, table-driven test hoặc kiểm thử tham số. Có thể kết hợp các kỹ thuật khi miền dữ liệu đủ lớn nhưng vẫn có một số ví dụ nghiệp vụ đặc biệt cần giữ riêng.

## Tránh các property sai hoặc quá yếu

Một property có thể xanh liên tục mà không bảo vệ được hợp đồng. Các dấu hiệu:

- **Tautology:** expected được tính bằng chính phương thức đang kiểm tra.
- **Property quá rộng:** bỏ qua điều kiện như phí, làm tròn hoặc loại tiền.
- **Generator quá hẹp:** chỉ sinh dữ liệu dễ và không chạm trường hợp biên.
- **Assertion yếu:** chỉ kiểm tra kết quả không null hoặc không âm trong khi hợp đồng yêu cầu chính xác hơn.
- **Dùng phép toán có sai số:** giả định số thực có tính kết hợp chính xác.
- **Không xác định hành vi lỗi:** property chỉ kiểm tra đầu vào hợp lệ và bỏ qua dữ liệu bị từ chối.
- **Dùng quá nhiều giả định:** framework loại bỏ nhiều mẫu đến mức số lần kiểm tra hữu ích rất ít.
- **Không lưu phản ví dụ:** lỗi khó tái hiện sau khi CI kết thúc.

Hãy đọc property như một câu trong hợp đồng nghiệp vụ. Nếu người khác không thể giải thích nó đang bảo vệ quy tắc nào, cần viết lại trước khi tin vào kết quả.

## Tổ chức property test trong JUnit và CI

jqwik tích hợp với JUnit Platform, nên có thể chạy cùng bộ test JUnit 5 khi dependency được cấu hình phù hợp. Trong Gradle, thêm dependency kiểm thử jqwik theo phiên bản tương thích với JUnit Platform của dự án:

~~~groovy
dependencies {
    testImplementation("net.jqwik:jqwik:<project-compatible-version>")
}
~~~

Có thể phân nhóm property test theo thời gian chạy hoặc chi phí generator. Ví dụ:

- Property nhanh với vài trăm lần thử chạy trong vòng kiểm thử thường xuyên.
- Property tốn kém hơn chạy trong CI đầy đủ hoặc lịch nightly.
- Example-based regression test cho phản ví dụ đã biết luôn chạy trong vòng nhanh.

Không nên chỉ chạy property test ở nightly nếu nó bảo vệ invariant quan trọng mà nhóm thường xuyên thay đổi. Các property cốt lõi nên nằm trong vòng phản hồi đủ nhanh để phát hiện lỗi gần với thay đổi.

Khi property thất bại trong CI, báo cáo nên lưu tên property, seed/replay, dữ liệu thu nhỏ, phiên bản code và môi trường. Thông tin này giúp người phát triển chạy lại đúng lỗi thay vì đoán.

## Quy trình chuyển một invariant thành property

Có thể dùng quy trình ngắn sau cho từng quy tắc:

1. Viết invariant bằng một câu không mơ hồ.
2. Xác định trạng thái và đầu vào hợp lệ.
3. Chọn dạng property phù hợp: bảo toàn, lũy đẳng, giao hoán, đơn điệu, round-trip hoặc quan hệ biến đổi.
4. Xây generator có tên và giới hạn rõ.
5. Viết test với assertion phản ánh đúng hợp đồng.
6. Chạy Red và xác nhận property có khả năng phát hiện sai lệch.
7. Triển khai hoặc sửa logic nhỏ nhất để đạt Green.
8. Refactor implementation và generator.
9. Thêm ví dụ cho các biên, lỗi và phản ví dụ đã tìm thấy.
10. Lưu seed/replay và đưa property vào đúng vòng CI.

## Danh sách rà soát trước khi hoàn tất

- Invariant được diễn đạt rõ bằng ngôn ngữ nghiệp vụ.
- Tiền điều kiện và miền đầu vào hợp lệ được xác định.
- Property kiểm tra một quy luật cụ thể, không phải một câu assertion mơ hồ.
- Generator sinh dữ liệu đa dạng và bao phủ vùng biên.
- Generator không loại bỏ quá nhiều mẫu bằng giả định.
- Expected hoặc quan hệ so sánh độc lập với implementation đang kiểm tra.
- Phép toán và giới hạn số học phù hợp với miền dữ liệu.
- Có example test cho trường hợp biên và dữ liệu bị từ chối.
- Shrinking tạo phản ví dụ đủ nhỏ để điều tra.
- Seed/replay được lưu khi có lỗi.
- Property test chạy ở vòng phản hồi phù hợp với chi phí.
- CI ghi lại đủ thông tin để tái hiện thất bại.
- Property và generator vẫn dễ hiểu, dễ bảo trì sau refactor.

Chuyển invariant thành property giúp kiểm thử đi từ một vài ví dụ cố định đến các quan hệ có thể xác nhận trên nhiều dữ liệu. Hãy bắt đầu từ quy tắc nghiệp vụ, xác định tiền điều kiện, tạo generator phù hợp rồi viết property trước khi sửa implementation. Kết hợp property-based testing với ví dụ biên, shrinking và khả năng replay để vòng Red–Green–Refactor tìm được phản ví dụ hữu ích, giữ được tính xác định và bảo vệ các quy tắc quan trọng của hệ thống.
