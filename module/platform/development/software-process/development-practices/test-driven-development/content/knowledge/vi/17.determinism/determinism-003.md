# Kiểm soát bộ sinh số ngẫu nhiên và lưu thông tin tái lập lỗi

Trong Test-Driven Development (TDD), một kiểm thử cần cho phản hồi đáng tin cậy: cùng mã, đầu vào và điều kiện chạy được kiểm soát phải dẫn đến cùng kết quả. Tuy nhiên, nhiều chức năng có sử dụng yếu tố ngẫu nhiên như chọn phần thưởng, phân bổ thử nghiệm, xáo trộn danh sách, tạo dữ liệu mẫu hoặc mô phỏng tải. Nếu kiểm thử để bộ sinh số ngẫu nhiên tự hoạt động mà không kiểm soát được nguồn giá trị, lỗi có thể chỉ xuất hiện thỉnh thoảng và rất khó tái hiện.

Giải pháp là đưa nguồn ngẫu nhiên qua một ranh giới có thể điều khiển, dùng seed hoặc chuỗi giá trị xác định trong kiểm thử, và lưu đầy đủ thông tin của lần chạy thất bại. Khi phát hiện lỗi, nhóm cần có đủ dữ liệu để chạy lại đúng trường hợp đó, điều tra nguyên nhân, viết một kiểm thử hồi quy ổn định và tiếp tục vòng Red–Green–Refactor.

Seed là một phần quan trọng của khả năng tái lập, nhưng không phải lúc nào cũng đủ. Thuật toán sinh số, thứ tự gọi, luồng thực thi, phiên bản runtime và các đầu vào đã sinh đều có thể ảnh hưởng kết quả. Vì vậy, cách thực hành tốt là lưu cả seed lẫn trường hợp cụ thể gây lỗi, cùng thông tin môi trường cần thiết.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao sử dụng ngẫu nhiên không kiểm soát có thể tạo kiểm thử chập chờn.
- Truyền nguồn sinh số ngẫu nhiên từ bên ngoài để kiểm soát trong test.
- Dùng seed cố định để tạo lại cùng chuỗi giả ngẫu nhiên trong điều kiện tương thích.
- Tạo fake hoặc nguồn giá trị xác định để kiểm thử các nhánh và trường hợp biên.
- Ghi lại seed, thuật toán, vị trí trường hợp lỗi và dữ liệu đầu vào cụ thể.
- Phân biệt tái lập một chuỗi ngẫu nhiên với tái lập chính xác một lỗi đã quan sát.
- Chuyển một lỗi ngẫu nhiên thành kiểm thử hồi quy ổn định trong quy trình TDD.
- Tránh dùng bộ sinh giả hoặc seed dễ đoán cho mục đích bảo mật trong production.

## 1. Ngẫu nhiên và tính xác định trong kiểm thử

Một bộ sinh số giả ngẫu nhiên (pseudo-random number generator, PRNG) tạo ra một chuỗi số có vẻ ngẫu nhiên từ trạng thái ban đầu. Với cùng thuật toán và cùng seed, nó thường tạo ra cùng chuỗi giá trị. Đặc tính này rất hữu ích cho kiểm thử: ta có thể chọn seed để tạo dữ liệu đa dạng nhưng vẫn có thể chạy lại cùng chuỗi.

Ví dụ, một trò chơi tung xúc xắc có thể dùng số ngẫu nhiên để chọn kết quả từ 1 đến 6. Nếu test gọi trực tiếp một nguồn ngẫu nhiên được khởi tạo tùy tiện, mỗi lần chạy có thể kiểm tra một kết quả khác. Nếu nguồn được khởi tạo với seed đã biết, chuỗi kết quả có thể được tái tạo trong cùng điều kiện.

### Phân biệt nguồn ngẫu nhiên và dữ liệu đầu vào

Trong thiết kế, bộ sinh số ngẫu nhiên là một phụ thuộc. Dữ liệu được sinh ra là đầu vào của quy tắc đang kiểm tra. Tách hai việc này giúp test kiểm soát được dữ liệu mà không phải thay đổi logic nghiệp vụ.

Ví dụ:

- `PrizeSelector` chịu trách nhiệm chọn phần thưởng từ danh sách.
- `RandomGenerator` cung cấp chỉ số cần chọn.
- Danh sách phần thưởng là dữ liệu đầu vào của lần gọi.

Test có thể thay nguồn ngẫu nhiên bằng một nguồn xác định để kiểm tra phần tử đầu, phần tử cuối hoặc chỉ số biên. Test khác có thể dùng seed để kiểm tra nhiều trường hợp giả ngẫu nhiên.

### Vì sao test ngẫu nhiên có thể chập chờn?

Một test có thể đạt ở lần này và thất bại ở lần khác vì:

- Seed thay đổi mỗi lần chạy và test không ghi lại seed.
- Một trường hợp hiếm chỉ xuất hiện sau nhiều lần sinh dữ liệu.
- Các test dùng chung một bộ sinh số hoặc trạng thái toàn cục, khiến thứ tự chạy làm thay đổi chuỗi.
- Test chạy song song và các luồng cùng sử dụng một nguồn có trạng thái.
- Mã thay đổi số lần gọi RNG, khiến các giá trị sau đó bị lệch khỏi vị trí cũ.
- Thuật toán hoặc phiên bản runtime thay đổi, làm chuỗi giá trị khác đi.
- Test chỉ ghi seed mà không ghi dữ liệu đầu vào cụ thể và không thể tái tạo cùng trình tự thực thi.

Không phải cứ có số ngẫu nhiên là test sẽ không xác định. Một test dùng seed cố định, nguồn riêng và điều kiện được kiểm soát có thể lặp lại được. Rủi ro xuất hiện khi nguồn ngẫu nhiên hoặc trạng thái liên quan không được quản lý.

## 2. Đưa bộ sinh số ngẫu nhiên qua ranh giới phụ thuộc

Tránh gọi `new Random()` hoặc truy cập một bộ sinh số toàn cục trực tiếp bên trong logic nghiệp vụ. Hãy truyền nguồn sinh số vào thành phần cần dùng. Cách này tương tự Dependency Injection: mã sản phẩm nhận một collaborator từ bên ngoài, còn test có thể cung cấp nguồn xác định.

### Ví dụ với Java 17 trở lên

Java cung cấp interface `RandomGenerator` trong package `java.util.random`. Một số lớp như `Random` triển khai interface này. Ta có thể nhận interface trong constructor:

```java
import java.util.List;
import java.util.Objects;
import java.util.random.RandomGenerator;

public final class PrizeSelector {
    private final RandomGenerator random;

    public PrizeSelector(RandomGenerator random) {
        this.random = Objects.requireNonNull(random);
    }

    public Prize select(List<Prize> prizes) {
        Objects.requireNonNull(prizes);
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list must not be empty");
        }

        int index = random.nextInt(prizes.size());
        return prizes.get(index);
    }
}
```

`PrizeSelector` không tự chọn thuật toán hay seed. Trách nhiệm tạo nguồn ngẫu nhiên nằm ở nơi khởi tạo ứng dụng. Test có thể truyền một nguồn đã cố định hoặc một fake trả về chỉ số được chỉ định.

Ở composition root của ứng dụng, có thể tạo bộ sinh số phù hợp với mục đích:

```java
import java.util.Random;
import java.util.random.RandomGenerator;

RandomGenerator random = new Random();
PrizeSelector selector = new PrizeSelector(random);
```

Trong production, seed mặc định của `Random` được khởi tạo tự động. Khi cần tái lập một phiên mô phỏng hoặc tác vụ có thể chạy lại, ứng dụng có thể nhận seed từ cấu hình được kiểm soát và ghi lại seed đó cùng mã tác vụ. Không dùng seed cố định cho mọi người dùng nếu điều đó làm kết quả sản phẩm mất tính ngẫu nhiên mong muốn.

### Nếu dự án dùng Java phiên bản cũ hơn

Với phiên bản Java chưa có `RandomGenerator`, có thể tiêm `java.util.Random` trực tiếp hoặc tạo một interface nhỏ chỉ chứa thao tác mà ứng dụng cần. Chỉ tạo abstraction riêng khi nó giúp kiểm soát phụ thuộc hoặc biểu đạt một hợp đồng có ý nghĩa; không cần bọc thư viện chuẩn chỉ để thêm một lớp trung gian.

## 3. Dùng nguồn giả xác định cho các trường hợp cụ thể

Seed cố định hữu ích khi muốn kiểm tra một chuỗi giả ngẫu nhiên. Tuy nhiên, với một test đơn vị cần xác nhận nhánh cụ thể, nguồn giả trả về giá trị đã biết thường rõ ràng hơn. Test không cần dựa vào thuật toán RNG để chọn đúng trường hợp.

Ví dụ fake cho `RandomGenerator`:

```java
import java.util.random.RandomGenerator;

final class FixedRandomGenerator implements RandomGenerator {
    private final int value;

    FixedRandomGenerator(int value) {
        this.value = value;
    }

    @Override
    public long nextLong() {
        return value;
    }

    @Override
    public int nextInt(int bound) {
        if (value < 0 || value >= bound) {
            throw new IllegalArgumentException("Configured value is outside the bound");
        }
        return value;
    }
}
```

Test có thể điều khiển phần tử được chọn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PrizeSelectorTest {
    @Test
    void selectsTheItemAtTheGeneratedIndex() {
        Prize first = new Prize("BOOK");
        Prize second = new Prize("MUG");
        Prize third = new Prize("VOUCHER");
        PrizeSelector selector = new PrizeSelector(new FixedRandomGenerator(1));

        Prize selected = selector.select(List.of(first, second, third));

        assertEquals(second, selected);
    }
}
```

Test này xác nhận `PrizeSelector` sử dụng chỉ số nhận được để chọn phần tử. Nó không kiểm tra chất lượng phân phối ngẫu nhiên của thuật toán. Đó là hai mục tiêu khác nhau và nên có các kiểm thử khác nhau.

### Kiểm tra trường hợp biên

Với danh sách có ba phần tử, các chỉ số hợp lệ là 0, 1 và 2. Hãy dùng nguồn xác định để kiểm tra:

- Chỉ số đầu tiên (`0`) chọn phần tử đầu.
- Chỉ số cuối hợp lệ (`size - 1`) chọn phần tử cuối.
- Danh sách rỗng bị từ chối trước khi yêu cầu RNG tạo chỉ số.
- Chỉ số ngoài miền bị fake từ chối hoặc không được tạo ra bởi RNG hợp lệ.

Test đơn vị nên kiểm tra logic của thành phần. Không cần kiểm tra thuật toán RNG có tạo đúng phân phối nếu đó không phải trách nhiệm của thành phần đang kiểm thử.

## 4. Dùng seed cố định để tái tạo chuỗi giả ngẫu nhiên

Seed là trạng thái khởi đầu dùng để tạo chuỗi giả ngẫu nhiên. Khi dùng cùng thuật toán, cùng seed và cùng thứ tự lời gọi, test có thể tạo lại cùng chuỗi trong điều kiện tương thích.

Ví dụ với `java.util.Random`:

```java
import java.util.Random;
import java.util.random.RandomGenerator;

long seed = 0x5EED_C0DEL;
RandomGenerator random = new Random(seed);
PrizeSelector selector = new PrizeSelector(random);
```

Mỗi lần tạo `Random` mới với seed này, chuỗi giá trị được sinh ra sẽ lặp lại theo thuật toán của `java.util.Random`. Điều quan trọng là tạo nguồn mới cho từng test hoặc từng trường hợp độc lập. Nếu nhiều test dùng chung một instance, số lần gọi của test trước sẽ làm thay đổi điểm bắt đầu của test sau.

### Một test xác nhận khả năng phát lại

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Random;
import org.junit.jupiter.api.Test;

class RandomReplayTest {
    @Test
    void sameSeedProducesSameSequenceForTheSameGenerator() {
        long seed = 0x5EED_C0DEL;
        Random first = new Random(seed);
        Random replay = new Random(seed);

        for (int i = 0; i < 100; i++) {
            assertEquals(first.nextInt(6), replay.nextInt(6));
        }
    }
}
```

Test minh họa rằng hai instance `Random` khởi tạo cùng seed tạo cùng chuỗi trong cùng môi trường. Đây là kiểm tra khả năng tái lập của nguồn, không phải test nghiệp vụ cho `PrizeSelector`. Test nghiệp vụ nên kiểm tra kết quả hoặc quy tắc cụ thể mà ứng dụng cam kết.

### Seed không phải toàn bộ trạng thái

Để tái tạo một lỗi, ngoài seed có thể cần:

- Tên thuật toán hoặc lớp RNG được sử dụng.
- Phiên bản runtime và thư viện có ảnh hưởng đến thuật toán.
- Số lần gọi trước khi lỗi xảy ra.
- Thứ tự các lời gọi và các tham số truyền vào RNG.
- Các luồng hoặc tác vụ có dùng chung RNG hay không.
- Các đầu vào không ngẫu nhiên khác như dữ liệu fixture, đồng hồ, locale và cấu hình.

Nếu một test đổi từ một lần gọi `nextInt` sang hai lần gọi, mọi giá trị tiếp theo trong chuỗi có thể thay đổi. Seed cũ vẫn giống nhau nhưng lỗi có thể không tái hiện vì luồng gọi đã khác. Do đó, cần lưu cả trường hợp đầu vào cụ thể đã gây lỗi.

## 5. Lưu thông tin tái lập khi kiểm thử thất bại

Khi một test ngẫu nhiên thất bại, việc đầu tiên là bảo toàn bằng chứng. Không chạy lại test nhiều lần trước khi ghi nhận thông tin; lần chạy tiếp theo có thể tạo dữ liệu khác và làm mất trường hợp lỗi ban đầu.

Một báo cáo lỗi đủ dùng nên lưu các thông tin sau:

| Thông tin | Vì sao cần |
|---|---|
| Seed | Tạo lại trạng thái ban đầu của PRNG |
| Thuật toán hoặc lớp RNG | Seed giống nhau với thuật toán khác tạo chuỗi khác |
| Phiên bản Java/runtime và thư viện | Một số thuật toán hoặc cách triển khai có thể thay đổi theo phiên bản |
| Tên test và tên property | Xác định quy tắc đã thất bại |
| Chỉ số trường hợp hoặc số lần gọi | Tìm đúng vị trí trong chuỗi đã sinh |
| Đầu vào cụ thể đã sinh | Phát lại trường hợp ngay cả khi trình tự RNG thay đổi |
| Kết quả mong đợi và thực tế | Cho biết sai lệch quan sát được |
| Stack trace hoặc thông báo lỗi | Xác định điểm thất bại |
| Commit hoặc revision | Biết chính xác phiên bản mã đã chạy |
| Cấu hình liên quan | Tái lập locale, timezone, môi trường và cờ chạy |

### Ví dụ ghi seed và trường hợp thất bại trong JUnit

Một test tạo nhiều trường hợp với seed cố định hoặc seed có thể truyền từ hệ thống chạy test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Random;
import org.junit.jupiter.api.Test;

class LineTotalPropertyTest {
    @Test
    void lineTotalMatchesPriceTimesQuantity() {
        long seed = Long.getLong("test.seed", 0x5EED_C0DEL);
        Random random = new Random(seed);
        LineTotalCalculator calculator = new LineTotalCalculator();

        for (int caseIndex = 0; caseIndex < 1000; caseIndex++) {
            int unitPriceInCents = random.nextInt(0, 1_000_001);
            int quantity = random.nextInt(0, 100_001);
            long expected = (long) unitPriceInCents * quantity;
            long actual = calculator.calculate(unitPriceInCents, quantity);

            assertEquals(
                    expected,
                    actual,
                    "seed=" + seed
                            + ", caseIndex=" + caseIndex
                            + ", unitPriceInCents=" + unitPriceInCents
                            + ", quantity=" + quantity);
        }
    }
}
```

Test dùng seed mặc định có thể tái lập và cho phép ghi đè seed qua thuộc tính hệ thống `test.seed`. Khi assertion thất bại, thông báo ghi lại seed, vị trí trường hợp và hai giá trị đầu vào. Ví dụ này có thể phát hiện lỗi tràn số nếu phần triển khai nhân hai số nguyên bằng `int` trước khi chuyển sang `long`.

Trong CI, nếu chạy nhiều seed, hãy ghi seed đang dùng vào log của từng test run. Khi thất bại, sao chép seed và đầu vào vào báo cáo hoặc issue. Đừng chỉ lưu một dòng “test random failed”; thông tin đó không đủ để tái hiện.

### Lưu đầu vào cụ thể, không chỉ seed

Seed là cách tái tạo một chuỗi. Đầu vào cụ thể là cách tái tạo một ví dụ. Nếu lỗi được phát hiện ở `caseIndex=527`, hãy ghi lại `unitPriceInCents` và `quantity` của trường hợp đó. Có thể chuyển trực tiếp ví dụ này thành test hồi quy cố định:

```java
@Test
void handlesThePreviouslyFailingLargeLineTotal() {
    LineTotalCalculator calculator = new LineTotalCalculator();

    assertEquals(
            73_420_000_000L,
            calculator.calculate(734_200, 100_000));
}
```

Các số trong ví dụ minh họa một trường hợp có thể được lưu lại; khi tạo test hồi quy thật, hãy dùng đúng dữ liệu đã ghi từ lần thất bại. Test hồi quy cố định không phụ thuộc vào seed, thứ tự RNG hoặc số lần gọi trước đó.

## 6. Phát lại lỗi theo nhiều mức

Khi có báo cáo lỗi, hãy chọn cách phát lại phù hợp với thông tin đã lưu.

### Mức 1: Phát lại bằng đầu vào cụ thể

Đây thường là cách ổn định nhất. Tạo một test riêng với chính dữ liệu đã làm lỗi. Nếu lỗi xuất hiện, có thể điều tra logic mà không cần sinh lại cả chuỗi.

### Mức 2: Phát lại bằng seed và chỉ số trường hợp

Tạo RNG mới với seed được ghi nhận, thực hiện cùng chuỗi lời gọi và dừng tại chỉ số trường hợp đã thất bại. Cần giữ nguyên thuật toán, số lần gọi, thứ tự gọi và dữ liệu phụ trợ.

### Mức 3: Phát lại toàn bộ kịch bản

Nếu lỗi phụ thuộc vào nhiều hành động ngẫu nhiên hoặc trạng thái tích lũy, phát lại toàn bộ kịch bản từ đầu. Ghi lại mọi đầu vào và các bước đã thực hiện, không chỉ giá trị cuối.

### Mức 4: Phát lại trong môi trường tương đương

Nếu lỗi liên quan đến song song, thứ tự xử lý, phiên bản runtime hoặc thư viện, cần tái tạo những điều kiện đó. Seed giống nhau không thể tái tạo một race condition nếu lịch thực thi hoặc số luồng khác nhau.

## 7. Chuyển lỗi ngẫu nhiên thành kiểm thử hồi quy trong TDD

Khi đã tái hiện lỗi, hãy chuyển nó thành một ví dụ kiểm thử rõ ràng trước khi sửa mã. Quy trình:

1. Lưu báo cáo gồm seed, thuật toán, trường hợp đầu vào, kết quả thực tế và revision.
2. Tạo test hồi quy dùng đầu vào cụ thể đã gây lỗi.
3. Chạy test để xác nhận nó đỏ vì lỗi cần sửa.
4. Viết phần triển khai tối thiểu để test chuyển xanh.
5. Chạy lại các test liên quan, bao gồm test dùng seed và test hồi quy cố định.
6. Refactor nếu cần, giữ nguyên hành vi đã xác nhận.
7. Giữ lại seed hoặc kịch bản ngẫu nhiên trong một test bổ sung nếu nó còn cung cấp giá trị kiểm tra riêng.

Test hồi quy nên mô tả điều kiện và kết quả một cách trực tiếp. Nếu lỗi xảy ra với danh sách rỗng, giá trị cực đại hoặc một tổ hợp trạng thái cụ thể, test cố định cho trường hợp đó thường dễ đọc và bền vững hơn việc phụ thuộc vào RNG để hy vọng tình huống xuất hiện lần nữa.

### Khi nào giữ lại test dùng seed?

Giữ lại test dùng seed khi nó kiểm tra một thuộc tính trên nhiều dữ liệu hoặc phát hiện tương tác giữa các trường hợp mà test cố định chưa bao phủ. Ví dụ, một property test có thể chạy hàng trăm giá trị để kiểm tra bất biến của phép tính.

Đồng thời, giữ test hồi quy cố định cho trường hợp đã gây lỗi. Như vậy, lỗi quan trọng được bảo vệ trong mỗi lần chạy, còn test sinh dữ liệu tiếp tục khám phá những trường hợp mới.

## 8. Kiểm thử thuộc tính và sinh dữ liệu ngẫu nhiên

Kiểm thử thuộc tính (property-based testing) kiểm tra một quy tắc tổng quát trên nhiều đầu vào được sinh tự động. Thay vì chỉ xác nhận một ví dụ, test xác nhận bất biến phải đúng với cả một miền dữ liệu.

Ví dụ, với phép tính tổng dòng hàng:

- Giá đơn vị và số lượng không âm thì tổng không âm.
- Tổng phải bằng giá đơn vị nhân số lượng trong miền không tràn số.
- Tính lại cùng đầu vào luôn cho cùng kết quả.
- Thêm một dòng có giá trị bằng 0 không làm đổi tổng.

Các property này bổ sung cho ví dụ cụ thể ở biên như giá 0, số lượng 0 và giá trị lớn nhất được hỗ trợ.

### Dùng framework property-based testing

Các thư viện như jqwik có thể sinh dữ liệu, quản lý seed, thử nhiều trường hợp và thu nhỏ (shrink) đầu vào thất bại thành ví dụ đơn giản hơn. Khi dùng framework, hãy:

- Đọc cách framework lưu và truyền seed.
- Bật chế độ in seed khi test thất bại.
- Lưu cả counterexample sau khi shrink.
- Giữ số lần thử phù hợp với thời gian CI.
- Biết rằng thay đổi generator hoặc property có thể làm chuỗi trường hợp sinh ra thay đổi.

Một báo cáo từ framework có thể cung cấp seed và counterexample. Counterexample sau khi shrink thường là dữ liệu tốt nhất để tạo test hồi quy vì nó nhỏ và tập trung vào nguyên nhân.

### Shrinking không thay thế việc lưu bằng chứng

Shrinking cố gắng tìm đầu vào nhỏ hơn vẫn làm property thất bại. Nó giúp người phát triển hiểu lỗi, nhưng cần giữ lại thông tin của lần chạy gốc và kết quả thu nhỏ. Một số lỗi chỉ xuất hiện trong chuỗi hành động hoặc trạng thái tích lũy; một giá trị đơn lẻ sau shrink có thể không đủ để tái hiện toàn bộ nguyên nhân.

## 9. Ngăn các nguồn không xác định khác làm sai kết quả

Kiểm soát RNG chỉ giải quyết một phần tính xác định. Nếu test còn phụ thuộc vào thời gian, mạng, thứ tự collection hoặc trạng thái toàn cục, seed cố định không bảo đảm test lặp lại được.

Hãy kiểm soát thêm:

- **Thời gian:** tiêm `Clock` và dùng `Clock.fixed` cho test cần một thời điểm cụ thể.
- **Dữ liệu:** tạo fixture riêng cho từng test và không phụ thuộc dữ liệu trực tuyến thay đổi.
- **Thứ tự:** sắp xếp dữ liệu trước khi so sánh nếu thứ tự không được bảo đảm bởi nguồn.
- **Mạng:** dùng stub hoặc server thử nghiệm, không phụ thuộc dịch vụ công cộng trong unit test.
- **Locale và timezone:** đặt rõ giá trị khi định dạng hoặc phân tích ngày, số và tiền.
- **Song song:** tránh chia sẻ RNG mutable giữa test; dùng instance riêng hoặc stream riêng cho từng tác vụ.
- **Cấu hình:** ghi lại profile, cờ chạy và phiên bản thư viện ảnh hưởng kết quả.

### RNG dùng chung và test song song

Không nên để nhiều test cùng gọi một biến RNG static có trạng thái. Kết quả của một test sẽ phụ thuộc vào số lần gọi của test khác và có thể thay đổi khi chạy song song.

Tạo RNG riêng trong từng test hoặc truyền nguồn riêng cho mỗi tác vụ. Với thuật toán cần chia stream cho các tác vụ song song, chọn cách tách stream được thư viện hỗ trợ và lưu seed cùng quy tắc tách stream. Không tự chia seed bằng phép cộng tùy tiện nếu điều đó có thể tạo stream tương quan hoặc lặp lại.

## 10. Chọn thuật toán RNG và ghi lại danh tính của nó

Java cung cấp nhiều triển khai `RandomGenerator`. Các thuật toán khác nhau có đặc tính về tốc độ, chất lượng thống kê, khả năng chia stream và mục đích sử dụng khác nhau. Không nên chỉ lưu một con số seed rồi giả định bất kỳ RNG nào cũng tạo ra cùng chuỗi.

Khi cần tái lập lâu dài, ghi rõ:

- Tên lớp hoặc tên thuật toán.
- Seed và cách chuyển seed thành trạng thái khởi đầu.
- Phiên bản Java và thư viện.
- Cách chia stream nếu chạy song song.
- Thứ tự và số lượng lời gọi trước khi xảy ra lỗi.

Ví dụ, `new Random(seed)` và một generator khác khởi tạo với cùng seed không tạo cùng chuỗi. Với `RandomGeneratorFactory`, ghi tên thuật toán được chọn và cấu hình liên quan. Nếu ứng dụng cần tái lập một mô phỏng qua nhiều phiên bản runtime, hãy xác định rõ cam kết về thuật toán và lưu dữ liệu đầu vào đã sinh để không phụ thuộc duy nhất vào khả năng tái tạo chuỗi của runtime.

### Đừng dùng RNG kiểm thử cho bảo mật

`Random` và nhiều PRNG tổng quát không phù hợp để tạo token xác thực, mã reset mật khẩu, khóa hoặc dữ liệu cần chống đoán. Trong các tình huống bảo mật, dùng `SecureRandom` hoặc cơ chế sinh bí mật được nền tảng khuyến nghị.

Kiểm thử có thể tiêm một nguồn giả xác định qua abstraction để kiểm tra logic sử dụng token, nhưng triển khai production phải tiếp tục dùng nguồn mật mã an toàn. Không cố định seed, không ghi seed bí mật vào log và không thay `SecureRandom` bằng RNG có thể dự đoán chỉ để test dễ hơn.

## 11. Ghi nhận và chia sẻ lỗi có thể tái lập

Một báo cáo lỗi ngẫu nhiên cần đủ thông tin để người khác tái hiện mà không phải đoán. Có thể dùng mẫu sau:

```text
Test/property:
Commit hoặc revision:
Thời điểm và môi trường chạy:
Java/runtime version:
RNG class/algorithm:
Seed:
Số lần thử hoặc case index:
Số lần gọi RNG trước lỗi:
Các đầu vào đã sinh:
Counterexample sau khi shrink (nếu có):
Kết quả mong đợi:
Kết quả thực tế:
Exception/stack trace:
Lệnh chạy lại:
```

Ví dụ lệnh phát lại seed trong Gradle:

```bash
./gradlew test --tests '*LineTotalPropertyTest' -Dtest.seed=1592639710
```

Lệnh minh họa truyền seed qua system property; test phải đọc thuộc tính đó như ví dụ trước. Dùng tên test và cú pháp task đúng với dự án. Nếu chạy từ IDE, ghi lại cấu hình run tương ứng.

### Thông tin nào không nên ghi?

Không ghi token, mật khẩu, khóa riêng, dữ liệu cá nhân hoặc payload nhạy cảm chỉ vì muốn tái hiện lỗi. Hãy thay bằng dữ liệu tổng hợp hoặc mã định danh giả. Nếu seed hoặc trạng thái RNG có thể tiết lộ thông tin nhạy cảm do cách hệ thống dùng nó, xử lý nó như dữ liệu cần bảo vệ và tuân theo chính sách lưu log của dự án.

## 12. Quy trình điều tra một test ngẫu nhiên thất bại

Khi CI hoặc máy lập trình viên báo test ngẫu nhiên thất bại, thực hiện theo thứ tự:

1. **Bảo toàn log:** lưu seed, thuật toán, runtime, revision, case index, dữ liệu đầu vào và stack trace trước khi chạy lại.
2. **Phát lại đúng trường hợp:** ưu tiên chạy test hồi quy với đầu vào cụ thể; nếu chưa có, phát lại seed và trình tự gọi.
3. **Xác nhận tính lặp lại:** chạy lại cùng test trong điều kiện tương tự để xác định lỗi có tái hiện ổn định không.
4. **Thu hẹp nguyên nhân:** kiểm tra phép tính, ranh giới số, thứ tự gọi RNG, trạng thái dùng chung và các nguồn không xác định khác.
5. **Tạo test hồi quy:** chuyển đầu vào gây lỗi thành một ví dụ cố định và xác nhận nó đỏ trước khi sửa.
6. **Sửa mã tối thiểu:** triển khai thay đổi cần thiết để test hồi quy xanh.
7. **Chạy test liên quan:** chạy test hồi quy, property test với seed ghi nhận và bộ test của thành phần.
8. **Ghi kết quả:** lưu nguyên nhân, dữ liệu đã thu nhỏ và cách phát lại vào báo cáo lỗi hoặc lịch sử thay đổi.

Nếu không tái hiện được bằng seed, hãy kiểm tra liệu thuật toán, số lần gọi, thứ tự thực thi hoặc môi trường đã khác. Không kết luận lỗi đã biến mất chỉ vì một lần chạy lại đạt.

## 13. Những sai lầm thường gặp

- **Dùng seed mới ở mỗi test mà không ghi lại:** test thất bại nhưng không thể tái hiện. Ghi seed và đầu vào ngay khi chạy.
- **Chỉ lưu seed:** chuỗi có thể đổi do thuật toán, số lần gọi hoặc phiên bản runtime. Lưu cả thuật toán và counterexample cụ thể.
- **Dùng một RNG toàn cục cho cả suite:** kết quả phụ thuộc thứ tự test và chạy song song. Tạo nguồn riêng theo test hoặc tác vụ.
- **Dùng ngẫu nhiên để kiểm tra một nhánh xác định:** test có thể không chọn đúng nhánh. Dùng fake trả về giá trị cụ thể.
- **Chạy lại cho đến khi xanh:** che giấu lỗi chập chờn và làm mất bằng chứng. Bảo toàn lần thất bại đầu tiên.
- **Không ghi case index hoặc số lần gọi:** khó tìm vị trí lỗi trong chuỗi. Ghi vị trí và dữ liệu đã sinh.
- **Chỉ giữ property test mà không giữ regression test:** trường hợp lỗi quan trọng có thể không xuất hiện trong mỗi lần chạy. Thêm test cố định cho counterexample.
- **Giả định seed giống nhau nghĩa là mọi RNG giống nhau:** mỗi thuật toán có chuỗi riêng. Ghi rõ danh tính generator.
- **Bỏ qua song song và trạng thái dùng chung:** seed không tái tạo lịch thực thi. Cô lập RNG và kiểm soát điều kiện đồng thời.
- **Dùng PRNG tổng quát cho token bảo mật:** kết quả có thể đoán được. Dùng nguồn ngẫu nhiên mật mã cho dữ liệu nhạy cảm.
- **Ghi toàn bộ dữ liệu nhạy cảm vào log:** việc tái lập không được làm lộ bí mật. Dùng fixture tổng hợp và loại bỏ dữ liệu nhạy cảm.

## 14. Checklist kiểm soát RNG và tái lập lỗi

Trước khi hoàn tất test có dữ liệu ngẫu nhiên, hãy kiểm tra:

- [ ] Nguồn sinh số được truyền từ bên ngoài, không bị ẩn trong logic nghiệp vụ.
- [ ] Test dùng nguồn riêng hoặc fake xác định, không chia sẻ trạng thái mutable ngoài ý muốn.
- [ ] Nhánh và trường hợp biên quan trọng được kiểm tra bằng giá trị cụ thể.
- [ ] Seed được cố định hoặc được ghi lại khi chạy với seed thay đổi.
- [ ] Tên thuật toán/lớp RNG và phiên bản runtime được ghi khi cần tái lập lâu dài.
- [ ] Case index, số lần gọi và đầu vào cụ thể được lưu khi thất bại.
- [ ] Thông báo assertion hoặc báo cáo test có đủ dữ liệu để phát lại.
- [ ] Counterexample sau shrinking được lưu nếu dùng property-based testing.
- [ ] Test hồi quy cố định được thêm cho trường hợp lỗi đã biết.
- [ ] Các nguồn không xác định khác như thời gian, locale và dữ liệu ngoài được kiểm soát.
- [ ] Test chạy song song không dùng chung RNG có trạng thái ngoài ý muốn.
- [ ] Không dùng seed hoặc PRNG dễ đoán cho chức năng bảo mật trong production.
- [ ] Log không chứa token, khóa hoặc dữ liệu nhạy cảm.

Kiểm soát bộ sinh số ngẫu nhiên giúp test vừa khám phá được nhiều trường hợp vừa có khả năng tái lập. Hãy tiêm RNG từ bên ngoài, dùng nguồn xác định cho các nhánh cụ thể, ghi seed cùng thuật toán và đầu vào khi thất bại, rồi chuyển counterexample thành test hồi quy cố định. Cách làm này giữ phản hồi TDD đáng tin cậy, giúp điều tra lỗi hiếm và cho phép nhóm tiếp tục cải thiện thiết kế mà không đánh mất bằng chứng đã thu được.
