# Viết kiểm thử mô tả hành vi hiện tại (characterization test)

Khi làm việc với mã nguồn cũ, tài liệu có thể thiếu, người viết ban đầu không còn trong nhóm và hành vi thực tế đã tích lũy qua nhiều năm sửa đổi. Trước khi refactor, nhóm thường chưa biết đầy đủ những gì hệ thống đang làm: một nhánh xử lý có thể là quy tắc nghiệp vụ, một mặc định lịch sử, hoặc một lỗi vô tình mà người dùng đã quen với nó. Thay đổi cấu trúc khi chưa hiểu hành vi có thể làm hỏng chức năng mà không có kiểm thử báo trước.

**Characterization test** là kiểm thử được viết để ghi nhận và mô tả hành vi mà hệ thống hiện tại thực sự thể hiện. Nó giúp biến hiểu biết ngầm trong mã thành ví dụ có thể chạy lại. Trong module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kỹ thuật này tạo điểm tựa để áp dụng TDD vào mã có sẵn: trước tiên quan sát và ghi nhận hành vi, sau đó phân biệt điều cần giữ với điều cần sửa, rồi mới refactor từng bước nhỏ.

## Characterization test dùng để làm gì?

Characterization test trả lời câu hỏi: “Với đầu vào và trạng thái này, phiên bản hiện tại của hệ thống tạo ra kết quả gì?”. Nó thường được viết sau khi mã đã tồn tại, vì mục tiêu ban đầu là khám phá và ghi lại hành vi chứ chưa phải khẳng định hành vi đó là thiết kế đúng.

Các kiểm thử này hữu ích khi:

- Refactor một lớp lớn hoặc một module có nhiều nhánh mà chưa có test.
- Thay thế thư viện, framework, database adapter hoặc dịch vụ bên ngoài.
- Tách một phần logic khỏi ứng dụng nguyên khối.
- Tiếp nhận một hệ thống do nhóm khác phát triển.
- Nâng cấp phiên bản runtime hoặc dependency có thể làm thay đổi hành vi.
- Điều chỉnh mã có lịch sử nhiều lỗi hồi quy hoặc có người dùng phụ thuộc vào các chi tiết chưa được tài liệu hóa.

Một characterization test tốt giúp nhóm nhận ra thay đổi nào chỉ làm khác cấu trúc và thay đổi nào làm khác kết quả quan sát được. Nó không tự quyết định kết quả hiện tại có đúng yêu cầu hay không. Việc đó cần được đối chiếu với quy tắc nghiệp vụ, hợp đồng API, dữ liệu thực tế và người chịu trách nhiệm sản phẩm.

## Phân biệt hành vi hiện tại với hành vi mong muốn

Đây là điểm quan trọng nhất khi viết characterization test. Nếu hệ thống hiện tại có lỗi, test ghi lại lỗi đó có thể khiến nhóm vô tình bảo vệ lỗi qua nhiều lần refactor.

Hãy phân loại những gì quan sát được:

| Loại hành vi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Hành vi đúng theo yêu cầu | Phí giao hàng giảm khi đơn đạt ngưỡng | Ghi nhận bằng test và giữ ổn định |
| Hành vi lịch sử được người dùng phụ thuộc | API cũ trả chuỗi rỗng thay vì `null` | Xác minh hợp đồng và ghi nhận nếu cần tương thích |
| Hành vi chưa rõ ý nghĩa | Kết quả được sắp xếp theo thứ tự không tài liệu hóa | Thu thập bằng chứng và hỏi chủ sở hữu nghiệp vụ trước khi đổi |
| Lỗi đã xác nhận | Phí ở đúng ngưỡng vẫn bị tính sai | Viết test đặc tả cho kết quả đúng, rồi sửa có chủ đích |
| Chi tiết nội bộ không phải hợp đồng | Một phương thức private được gọi hai lần | Không cần đóng băng bằng test nếu người gọi không quan sát được |

Nên giữ hai ý tưởng riêng biệt trong cách đặt tên và tổ chức test:

- **Characterization test:** mô tả kết quả đang có để bảo vệ quá trình tìm hiểu và refactor.
- **Specification test:** mô tả kết quả mà hệ thống phải có theo yêu cầu đã xác nhận.

Trong quá trình chuyển đổi, một characterization test có thể được thay thế bằng specification test khi nhóm đã quyết định hành vi cần thay đổi. Không nên sửa expected value chỉ để làm test xanh mà không ghi lại lý do và yêu cầu đứng sau quyết định.

## Quy trình khám phá hành vi trước khi refactor

Một quy trình thực tế có thể đi theo các bước sau:

1. **Chọn phạm vi nhỏ:** bắt đầu với một phương thức, một use case hoặc một luồng dữ liệu có đầu vào và đầu ra quan sát được.
2. **Đọc các caller và dependency liên quan:** xác định ai gọi thành phần, dữ liệu nào đi vào, trạng thái nào bị thay đổi và những phụ thuộc bên ngoài nào tham gia. Không cần hiểu toàn bộ hệ thống trước khi bắt đầu.
3. **Tạo dữ liệu đại diện:** chọn trường hợp thông thường, biên, dữ liệu thiếu và tình huống lỗi có khả năng xảy ra.
4. **Chạy mã hiện tại để quan sát:** ghi lại giá trị trả về, trạng thái sau hành động, thông điệp, thứ tự có ý nghĩa hoặc tương tác ở ranh giới.
5. **Viết test tái hiện quan sát:** assertion phải cụ thể và có thể lặp lại. Tránh ghi nhận kết quả từ một lần chạy có yếu tố ngẫu nhiên hoặc phụ thuộc môi trường chưa được kiểm soát.
6. **Phân loại kết quả:** xác nhận với yêu cầu hoặc chủ sở hữu nghiệp vụ xem hành vi nào phải giữ, hành vi nào cần thay đổi và hành vi nào còn chưa rõ.
7. **Refactor từng bước:** giữ các test bảo vệ hành vi cần giữ; với lỗi đã xác nhận, thêm specification test cho kết quả đúng trước khi sửa mã.

Không nên tạo hàng trăm test snapshot cho toàn bộ hệ thống ngay từ đầu. Hãy chọn vùng rủi ro cao, vùng sắp thay đổi hoặc vùng có nhiều caller. Một tập test nhỏ nhưng bảo vệ đúng hợp đồng quan trọng thường hữu ích hơn một bản chụp khổng lồ khó bảo trì.

## Ví dụ: ghi nhận hành vi hiện tại của mã tính phí

Giả sử một ứng dụng lâu năm có lớp tính phí giao hàng:

```java
final class LegacyShippingFee {
    int calculate(int subtotal) {
        if (subtotal > 500_000) {
            return 0;
        }
        if (subtotal >= 300_000) {
            return 15_000;
        }
        return 30_000;
    }
}
```

Mã này chưa có test và tài liệu chỉ ghi “đơn lớn được miễn phí”. Ta chưa biết “đơn lớn” có nghĩa là lớn hơn 500.000 hay đạt từ 500.000 trở lên. Trước khi sửa, hãy chạy phiên bản hiện tại với các giá trị quanh ngưỡng và ghi nhận kết quả:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class LegacyShippingFeeCharacterizationTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @ParameterizedTest(name = "subtotal {0} currently produces fee {1}")
    @CsvSource({
            "299999, 30000",
            "300000, 15000",
            "500000, 15000",
            "500001, 0"
    })
    void recordsCurrentFeeBehavior(int subtotal, int observedFee) {
        assertEquals(observedFee, fee.calculate(subtotal));
    }
}
```

Các giá trị này cho thấy một chi tiết đáng chú ý: đúng 500.000 đồng vẫn bị tính phí 15.000 đồng; chỉ khi tổng lớn hơn 500.000 mới được miễn phí. Đây là điều test đã quan sát, chưa phải kết luận rằng chính sách đó đúng.

Sau khi xác nhận yêu cầu nghiệp vụ là “đơn đạt từ 500.000 đồng được miễn phí”, viết một specification test thể hiện kết quả mong muốn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeSpecificationTest {
    @Test
    void waivesFeeWhenSubtotalIsExactlyAtFreeShippingThreshold() {
        var fee = new LegacyShippingFee();

        assertEquals(0, fee.calculate(500_000));
    }
}
```

Test đặc tả này ban đầu sẽ thất bại. Đó là Red có ý nghĩa vì nó thể hiện khoảng cách giữa hành vi hiện tại và yêu cầu đã xác nhận. Sau khi sửa điều kiện thành `subtotal >= 500_000`, test đặc tả sẽ xanh. Characterization test cũ tại 500.000 cần được cập nhật hoặc thay bằng specification test tương ứng; giữ nguyên expected cũ sẽ buộc mã tiếp tục có hành vi sai.

Ví dụ này minh họa cách dùng test để khám phá rồi chuyển dần sang TDD. Không nên đổi expected value nếu chưa có quyết định về yêu cầu. Nếu hành vi hiện tại là một quy tắc tương thích bắt buộc, hãy giữ nó và ghi rõ trong tài liệu/hợp đồng.

## Những loại hành vi có thể ghi nhận

Không phải mọi thành phần đều có một giá trị trả về đơn giản. Hãy chọn điều có ý nghĩa với người gọi hoặc với hệ thống bên ngoài.

### Giá trị trả về

Ghi nhận kết quả của các đầu vào đại diện, bao gồm ranh giới và trường hợp không có dữ liệu. Với dữ liệu phức tạp, chỉ so sánh các trường thuộc hợp đồng cần giữ, tránh so sánh toàn bộ object nếu nó chứa ID ngẫu nhiên hoặc timestamp.

### Trạng thái sau hành động

Một phương thức có thể thay đổi trạng thái của aggregate, repository hoặc một tập dữ liệu. Test nên kiểm tra trạng thái quan sát được sau hành động, ví dụ đơn chuyển từ `PENDING` sang `CANCELLED` hoặc bản ghi được cập nhật đúng.

### Ngoại lệ và kết quả lỗi

Ghi nhận loại lỗi, mã lỗi hoặc trường lỗi mà caller dựa vào. Chỉ kiểm tra nguyên văn thông điệp khi câu chữ đó là một phần hợp đồng ổn định; thông báo kỹ thuật hoặc câu chữ có thể dịch thường không nên bị đóng băng không cần thiết.

### Tương tác ở ranh giới

Nếu hành vi có ý nghĩa là gửi một yêu cầu đến cổng thanh toán hoặc ghi một sự kiện, có thể ghi nhận dữ liệu được gửi. Tránh kiểm tra mọi lời gọi nội bộ. Chỉ những tương tác mà caller hoặc hệ thống ngoài phụ thuộc mới nên được xem là hợp đồng.

### Đầu ra văn bản hoặc tài liệu

Với báo cáo, email hoặc định dạng xuất dữ liệu, có thể dùng snapshot/golden master để lưu một đầu ra chuẩn. Trước khi so sánh, cần loại bỏ hoặc chuẩn hóa các phần thay đổi theo môi trường như thời gian tạo, ID ngẫu nhiên, đường dẫn tuyệt đối và thứ tự không được bảo đảm.

## Dùng snapshot hoặc golden master có chọn lọc

Snapshot test lưu một kết quả mẫu rồi so sánh các lần chạy sau với kết quả đó. Kỹ thuật này hữu ích khi đầu ra dài hoặc có cấu trúc, nhưng có rủi ro biến mọi khác biệt thành một lần cập nhật snapshot mà không hiểu tác động.

Ví dụ, một hàm định dạng biên nhận:

```java
record Receipt(String orderId, long amountCents, String status) {}

final class ReceiptFormatter {
    String format(Receipt receipt) {
        return "Order: " + receipt.orderId() + "\n"
                + "Amount: " + receipt.amountCents() + "\n"
                + "Status: " + receipt.status() + "\n";
    }
}
```

Test có thể ghi nhận đầu ra chính xác:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReceiptFormatterCharacterizationTest {
    @Test
    void recordsCurrentReceiptLayout() {
        var formatter = new ReceiptFormatter();
        var receipt = new Receipt("ORD-42", 125_000, "PAID");

        String output = formatter.format(receipt);

        assertEquals(
                "Order: ORD-42\nAmount: 125000\nStatus: PAID\n",
                output);
    }
}
```

Nếu định dạng này được consumer hoặc người dùng phụ thuộc, snapshot có thể bảo vệ hợp đồng. Nếu khoảng trắng, thứ tự trường hoặc cách viết số không có ý nghĩa với consumer, nên kiểm tra cấu trúc hoặc các trường quan trọng thay vì so sánh toàn bộ chuỗi. Snapshot cần có người review thay đổi; không chấp nhận cập nhật hàng loạt chỉ vì công cụ đề xuất.

## Ghi nhận trạng thái và hiệu ứng phụ

Một characterization test có thể kiểm tra nhiều kết quả cùng thuộc một hành vi. Ví dụ, khi hủy đơn chưa thanh toán, trạng thái đơn thay đổi và yêu cầu hoàn kho được gửi. Có thể dùng fake repository cùng một spy nhỏ để quan sát hiệu ứng ở ranh giới:

```java
import java.util.ArrayList;
import java.util.List;

interface InventoryPort {
    void releaseReservation(String orderId);
}

final class RecordingInventoryPort implements InventoryPort {
    private final List<String> releasedOrders = new ArrayList<>();

    @Override
    public void releaseReservation(String orderId) {
        releasedOrders.add(orderId);
    }

    List<String> releasedOrders() {
        return List.copyOf(releasedOrders);
    }
}
```

Trong test, tạo trạng thái ban đầu, gọi hành động rồi xác nhận trạng thái cuối và yêu cầu được gửi. Nếu mã cũ hiện đang gọi `releaseReservation` hai lần, hãy ghi nhận điều đó chỉ khi nó là hành vi cần hiểu; sau đó xác minh với nghiệp vụ xem đó là lỗi cần sửa hay một đặc tính tương thích. Không biến số lần gọi nội bộ thành hợp đồng nếu hệ thống bên ngoài không phụ thuộc vào nó.

## Xử lý mã cũ có phụ thuộc khó kiểm soát

Mã cũ thường tạo trực tiếp database connection, đọc đồng hồ hệ thống, truy cập biến static, gọi API hoặc đọc tệp. Những phụ thuộc này khiến test khó lặp lại. Không nhất thiết phải viết lại toàn bộ lớp trước khi có test; hãy tìm một **seam** — điểm có thể thay đổi cách một hành vi được kết nối mà không cần viết lại toàn bộ logic.

Các seam thường dùng:

- Constructor injection cho repository, gateway, executor hoặc clock.
- Parameter injection cho dữ liệu hoặc chiến lược chỉ cần trong một thao tác.
- Wrapper nhỏ quanh API static hoặc thư viện khó thay thế.
- Adapter ở ranh giới database, mạng, hệ thống tệp hoặc framework.
- Fake/stub cho phụ thuộc khi unit test cần điều khiển phản hồi.

Ví dụ, mã cũ đọc thời gian trực tiếp:

```java
final class LegacyTrialService {
    boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

Để kiểm thử quy tắc thời gian xác định, có thể đưa `Clock` vào qua constructor. Trước khi thay đổi, hãy xác định và ghi nhận cách xử lý tại ranh giới thời gian; ví dụ trên chỉ trả `true` khi hiện tại lớn hơn `expiresAt`, nên đúng tại thời điểm bằng nhau vẫn trả `false`.

```java
import java.time.Clock;
import java.time.Instant;

final class TrialService {
    private final Clock clock;

    TrialService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Test có thể dùng `Clock.fixed` để kiểm tra trước, đúng tại và sau thời hạn. Việc thêm seam nên giữ nguyên hành vi đã quan sát; nếu nhóm muốn đổi chính sách để hết hạn ngay tại thời điểm bằng nhau, hãy thêm specification test riêng và ghi rõ quyết định đó.

Không tạo abstraction quá rộng chỉ để làm test dễ. Hãy thêm seam nhỏ nhất có thể, giữ adapter production dùng hành vi hiện tại và xác nhận characterization test vẫn xanh sau khi tách phụ thuộc.

## Chiến lược với database và dịch vụ ngoài

Nếu hành vi hiện tại phụ thuộc database, hãy ưu tiên test ở ranh giới phù hợp:

- Dùng database thử nghiệm thật để ghi nhận SQL, mapping, constraint và transaction mà adapter hiện tại cung cấp.
- Dùng fake repository để kiểm thử quy tắc ứng dụng sau khi đã có hợp đồng lưu trữ đủ rõ.
- Dùng HTTP server giả lập hoặc stub để ghi nhận request/response của adapter mạng.
- Không gọi production service hoặc sử dụng dữ liệu cá nhân thật trong characterization test.

Với mã cũ không có seam, một integration test đầu tiên có thể là cách an toàn để ghi nhận hành vi từ ngoài vào. Sau khi có test bảo vệ luồng, tách adapter hoặc đưa phụ thuộc qua constructor rồi chuyển phần lớn kiểm thử sang unit test nhanh hơn. Giữ một số integration test để tiếp tục bảo vệ hợp đồng thật.

## Tổ chức test để dễ hiểu và dễ bảo trì

Tên test nên nêu hành vi quan sát, không chỉ ghi “current behavior”. Ví dụ:

- `chargesReducedFeeAtTheLowerThreshold()`
- `returnsEmptyResultWhenNoMatchingOrderExists()`
- `keepsLegacyStatusCodeForUnknownCustomer()`
- `formatsReceiptWithCurrentFieldOrder()`

Nếu một test có nhiều dữ liệu cùng mô tả một quy tắc, dùng `@ParameterizedTest`. Nếu mỗi trường hợp đại diện cho một hành vi khác nhau, tách thành test riêng để báo cáo lỗi dễ hiểu.

Giữ test độc lập:

- Mỗi test tự chuẩn bị dữ liệu cần thiết.
- Không dựa vào thứ tự thực thi hoặc trạng thái do test trước để lại.
- Không dùng thời gian hiện tại, số ngẫu nhiên hoặc dữ liệu mạng không kiểm soát.
- Chuẩn hóa các trường không ổn định trước khi snapshot.
- Dọn dữ liệu và tài nguyên được tạo trong test.
- Đặt assertion vào kết quả hoặc hiệu ứng mà caller có thể quan sát.

Characterization test cần dễ đọc để người review hiểu vì sao kết quả được ghi lại. Nếu test chỉ chứa một snapshot lớn không giải thích, hãy bổ sung tên, dữ liệu đầu vào và một mô tả ngắn về ý nghĩa của trường hợp.

## Tránh biến lỗi cũ thành hợp đồng vĩnh viễn

Một số thực hành giúp tránh đóng băng lỗi:

1. Không coi kết quả quan sát được là yêu cầu đã xác nhận.
2. Đối chiếu với tài liệu, hành vi consumer, dữ liệu vận hành và người phụ trách nghiệp vụ.
3. Đánh dấu rõ test nào là characterization và test nào là specification.
4. Với lỗi đã xác nhận, viết test cho hành vi mong muốn và ghi nhận test hiện tại sẽ phải thay đổi.
5. Khi thay expected value, nêu lý do và liên kết tới quyết định hoặc yêu cầu tương ứng trong review.
6. Không kiểm tra chi tiết private hoặc tương tác không quan sát được chỉ vì chúng dễ ghi lại.
7. Không cập nhật snapshot tự động mà không xem xét diff và tác động tới consumer.

Nếu chưa thể xác định hành vi nào đúng, giữ test khám phá trong phạm vi nhánh đang nghiên cứu, ghi rõ điểm chưa chắc chắn và hỏi chủ sở hữu trước khi biến nó thành hợp đồng lâu dài. Không nên dùng một phỏng đoán làm chuẩn cho toàn hệ thống.

## Dùng characterization test để mở đường cho TDD

Khi đã có một tập test mô tả hành vi cần giữ, có thể áp dụng Red–Green–Refactor cho thay đổi tiếp theo:

1. **Red – viết specification test cho thay đổi:** mô tả hành vi mới hoặc kết quả đúng đã được xác nhận. Chạy test và xác nhận thất bại vì mã hiện tại chưa đáp ứng.
2. **Green – triển khai tối thiểu:** sửa mã để test mới xanh trong khi các characterization test bảo vệ hành vi không liên quan vẫn xanh.
3. **Refactor – cải thiện cấu trúc:** tách trách nhiệm, tạo seam, đổi tên hoặc di chuyển mã. Chạy lại cả test mới và test mô tả hành vi cần giữ.
4. **Cập nhật test có chủ đích:** nếu hành vi cũ được thay đổi theo yêu cầu, thay characterization test tương ứng bằng specification test mới. Không sửa các test không liên quan.
5. **Mở rộng phạm vi:** sau khi vùng mã đã có bảo vệ, chuyển sang một nhánh hoặc cộng tác viên tiếp theo.

Characterization test giúp bắt đầu TDD trong mã đã có sẵn mà không phải viết lại hệ thống. Chúng tạo lớp bảo vệ ban đầu; specification test tiếp tục dẫn dắt các thay đổi có chủ đích.

## Những sai lầm thường gặp

### Ghi nhận quá nhiều chi tiết không có ý nghĩa

Test xác minh thứ tự gọi private method, số lần đọc biến hoặc định dạng nội bộ có thể hỏng khi refactor dù người dùng không nhận thấy khác biệt. Tập trung vào giá trị trả về, trạng thái công khai và tương tác ở ranh giới có ý nghĩa.

### Chụp toàn bộ đầu ra không ổn định

Snapshot chứa timestamp, UUID, đường dẫn máy hoặc thứ tự không xác định sẽ gây diff liên tục. Chuẩn hóa các trường đó hoặc kiểm tra cấu trúc quan trọng thay vì toàn bộ chuỗi.

### Dùng dữ liệu production để tái hiện

Không đưa dữ liệu cá nhân, token hoặc thông tin bí mật vào test fixture. Tạo dữ liệu giả lập có cùng cấu trúc và đặc tính cần kiểm tra.

### Cố gắng test mọi nhánh cùng lúc

Một test lớn bao phủ toàn bộ lớp thường khó đọc và khó khoanh vùng lỗi. Chia theo hành vi, bắt đầu ở một luồng quan trọng rồi mở rộng.

### Chấp nhận mọi hành vi hiện tại

Test ghi nhận một lỗi không có nghĩa lỗi đó phải được giữ. Xác minh yêu cầu trước khi coi kết quả là hợp đồng.

### Sửa test để làm cho refactor xanh

Nếu test thất bại sau khi đổi cấu trúc, hãy xác định hành vi nào đã đổi. Chỉ cập nhật test khi thay đổi hành vi được chủ đích và có specification test bảo vệ kết quả mới.

### Không chạy test ở trạng thái ban đầu

Một test mới có thể trông hợp lý nhưng chưa từng chứng minh rằng nó bắt được khác biệt. Chạy test với phiên bản hiện tại và xác nhận kết quả khớp quan sát; sau đó mới dùng nó làm đường cơ sở.

## Lộ trình thực hành

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Chọn vùng mã | Chọn một lớp cũ có phạm vi nhỏ và caller xác định | Biết đầu vào, đầu ra và phụ thuộc chính |
| 2. Quan sát hành vi | Chạy các ví dụ thông thường, biên và lỗi | Có bảng ghi nhận kết quả thực tế |
| 3. Viết characterization test | Dùng JUnit 5, assertion và dữ liệu xác định | Test chạy lặp lại và khớp phiên bản hiện tại |
| 4. Phân loại kết quả | Đối chiếu từng hành vi với yêu cầu và consumer | Biết điều cần giữ, điều cần sửa và điều còn chưa rõ |
| 5. Tạo seam | Đưa clock, repository hoặc gateway qua phụ thuộc có thể thay thế | Test không cần khởi tạo hạ tầng không liên quan |
| 6. Refactor nhỏ | Thay đổi cấu trúc trong khi giữ hành vi cần bảo vệ | Characterization test liên quan vẫn xanh |
| 7. Áp dụng TDD cho sửa lỗi | Viết specification test, sửa mã và refactor | Hành vi mới được xác nhận, test cũ được thay đổi có chủ đích |

## Checklist review characterization test

- Test mô tả một hành vi có thể quan sát và có ý nghĩa với caller hoặc consumer.
- Tên test nói rõ điều kiện và kết quả đang được ghi nhận.
- Dữ liệu đầu vào xác định, có ví dụ biên cần thiết và có thể tái tạo.
- Test đã được chạy trên phiên bản hiện tại để xác nhận baseline.
- Kết quả quan sát được đã được phân loại là cần giữ, cần sửa hoặc chưa rõ.
- Test không khóa vào chi tiết triển khai không thuộc hợp đồng.
- Snapshot đã chuẩn hóa timestamp, ID ngẫu nhiên và dữ liệu môi trường nếu cần.
- Phụ thuộc khó kiểm soát được đưa qua seam nhỏ khi có lý do.
- Thay đổi hành vi có specification test và lý do rõ ràng.
- Test suite vẫn độc lập, có thể chạy lại và phù hợp với phạm vi kiểm thử.

Characterization test biến hành vi ngầm của mã nguồn cũ thành bằng chứng có thể chạy lại. Khi nhóm ghi nhận baseline, phân biệt rõ yêu cầu với lỗi lịch sử và refactor từng bước nhỏ, các kiểm thử này trở thành nền tảng để đưa TDD vào hệ thống đang hoạt động. Nhờ đó, nhóm có thể cải thiện thiết kế mà vẫn biết hành vi nào được bảo vệ và hành vi nào đang được thay đổi có chủ đích.
