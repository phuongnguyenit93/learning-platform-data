# Đánh giá quyết định thiết kế, thứ tự kiểm thử và bài học từ toàn bộ phiên TDD

Một phiên Test-Driven Development (TDD) không kết thúc khi test cuối cùng chuyển xanh. Nhóm còn cần nhìn lại cách mình đã hiểu yêu cầu, chọn ví dụ, sắp xếp kiểm thử, đưa ra quyết định thiết kế và xử lý các lần thất bại. Việc đánh giá sau phiên giúp nhận ra quyết định nào đã làm vòng phản hồi nhanh hơn, quyết định nào tạo thêm độ phức tạp và test nào còn thiếu để bảo vệ hành vi.

Trong module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, bài thực hành này tổng hợp kỹ năng từ việc viết test, triển khai tối thiểu, refactor, dùng test double và kiểm chứng các ranh giới. Người học sẽ thực hiện một phiên TDD có mục tiêu rõ, ghi lại thứ tự test và quyết định thiết kế, sau đó dùng bằng chứng để đánh giá toàn bộ phiên. Mục tiêu là cải thiện cách làm ở lần tiếp theo, không phải tìm người chịu lỗi hoặc đánh giá chất lượng bằng số lượng test.

## Mục tiêu của buổi đánh giá

Sau một phiên TDD, nhóm cần trả lời được bốn câu hỏi:

1. **Hành vi có được hiểu đúng không?** Test có diễn đạt yêu cầu bằng ví dụ cụ thể, bao gồm các điều kiện quan trọng và trường hợp biên không?
2. **Thứ tự kiểm thử có tạo phản hồi hữu ích không?** Nhóm có bắt đầu bằng một ví dụ nhỏ, quan sát Red đúng nguyên nhân, mở rộng test theo rủi ro và chạy các tầng kiểm thử phù hợp không?
3. **Quyết định thiết kế có căn cứ không?** Ranh giới, kiểu dữ liệu, trách nhiệm, phụ thuộc và test double có giải quyết nhu cầu thực tế mà không tạo abstraction thừa không?
4. **Nhóm học được điều gì?** Có bằng chứng nào cho thấy cách làm hiệu quả, có trở ngại nào lặp lại và hành động cụ thể nào sẽ thử ở phiên sau?

Đánh giá nên dựa trên test output, diff, lịch sử commit, thời gian phản hồi, ví dụ nghiệp vụ và trao đổi trong phiên. Trí nhớ sau khi hoàn thành thường làm mọi quyết định trông hợp lý hơn thực tế; ghi chú ngắn ngay trong phiên giúp buổi retrospective chính xác hơn.

## Chuẩn bị bằng chứng trước khi retrospective

Không cần tạo một báo cáo dài cho mỗi thay đổi nhỏ. Hãy giữ lại các bằng chứng vừa đủ để tái dựng quá trình:

- Yêu cầu hoặc câu chuyện người dùng đã chọn, cùng tiêu chí chấp nhận.
- Danh sách test được thêm hoặc sửa và thứ tự chúng được viết.
- Lần chạy đầu tiên của mỗi test: lỗi biên dịch, thất bại assertion hay thất bại do môi trường.
- Thay đổi implementation giữa Red và Green.
- Các lần refactor và test đã chạy lại sau mỗi thay đổi.
- Quyết định về mô hình miền, interface, phụ thuộc, test double và cách xử lý lỗi.
- Thời gian chạy unit test, integration test và CI nếu có.
- Vấn đề còn mở, rủi ro chưa kiểm tra và hành động tiếp theo.

Một nhật ký ngắn có thể dùng cấu trúc sau:

| Thời điểm/vòng | Test hoặc quyết định | Bằng chứng | Điều học được |
| --- | --- | --- | --- |
| Red 1 | Thành viên đủ điều kiện được giảm giá | Test thất bại vì chưa có chính sách | Cần làm rõ ngưỡng áp dụng |
| Green 1 | Thêm phép tính tối thiểu | Test chuyển xanh | Chưa cần repository hay framework |
| Red 2 | Khách không phải thành viên không được giảm | Test thất bại khi điều kiện thành viên bị bỏ | Hai điều kiện có ý nghĩa độc lập |
| Refactor 1 | Đặt tên hằng số cho ngưỡng | Toàn bộ test liên quan vẫn xanh | Tên làm rõ chính sách hơn số literal |

Ghi lại sự kiện quan sát được, không chỉ kết luận. Ví dụ, “unit test mất 18 giây” hữu ích hơn “test chậm”; “test thất bại vì kỳ vọng ngưỡng bằng 500.000 nhưng code dùng `>`” hữu ích hơn “logic sai”.

## Thực hành xuyên suốt: chính sách chiết khấu thành viên

Giả sử cửa hàng có quy tắc sau:

- Đơn hàng có tổng tiền không âm.
- Thành viên được giảm 10% khi tổng tiền đạt từ 500.000 đồng.
- Khách không phải thành viên hoặc đơn dưới ngưỡng không được giảm.
- Use case tạo báo giá cần lưu kết quả qua một repository.

Phạm vi phiên TDD là triển khai chính sách và kết nối nó với use case tạo báo giá. Các chi tiết thanh toán, giao diện và database thật nằm ngoài phạm vi phiên này; chúng có thể được kiểm chứng ở các phiên hoặc tầng test riêng.

### Bắt đầu bằng test nhỏ nhất có ý nghĩa

Test đầu tiên mô tả trường hợp đủ điều kiện:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    @Test
    void appliesTenPercentWhenMemberReachesThreshold() {
        var policy = new MemberDiscountPolicy();

        long discount = policy.discountFor(500_000, true);

        assertEquals(50_000, discount);
    }
}
```

Ở trạng thái đầu, lớp hoặc phương thức có thể chưa tồn tại. Tạo cấu trúc tối thiểu để test biên dịch, chạy test và xác nhận thất bại vì hành vi chưa được cài đặt. Nếu test không được phát hiện, JUnit chưa được cấu hình hoặc dependency không tải được, đó là lỗi thiết lập chứ chưa phải Red của yêu cầu.

Implementation nhỏ nhất có thể là:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotalVnd, boolean member) {
        if (member && subtotalVnd >= 500_000) {
            return subtotalVnd / 10;
        }
        return 0;
    }
}
```

Chạy lại test để xác nhận Green. Ở giai đoạn này, chưa cần tạo interface cho policy, cấu hình tỷ lệ qua nhiều lớp hoặc thêm framework dependency injection. Test hiện tại chỉ yêu cầu một quyết định thuần và mã nên phản ánh đúng phạm vi đó.

### Mở rộng test theo điều kiện và giá trị biên

Sau khi ví dụ đầu tiên xanh, thêm từng test để kiểm tra các điều kiện độc lập:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    private final MemberDiscountPolicy policy = new MemberDiscountPolicy();

    @Test
    void appliesTenPercentWhenMemberReachesThreshold() {
        assertEquals(50_000, policy.discountFor(500_000, true));
    }

    @Test
    void givesNoDiscountToNonMemberAtThreshold() {
        assertEquals(0, policy.discountFor(500_000, false));
    }

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0, policy.discountFor(499_999, true));
    }

    @Test
    void appliesDiscountAboveThreshold() {
        assertEquals(60_000, policy.discountFor(600_000, true));
    }
}
```

Các test ở đúng ngưỡng, ngay dưới và trên ngưỡng giúp phát hiện nhầm lẫn giữa `>` và `>=`. Test cho khách không phải thành viên chứng minh điều kiện thành viên có tác dụng. Mỗi test có tên và expected value cụ thể nên khi thất bại, nhóm biết quy tắc nào đang bị vi phạm.

Tiếp theo, làm rõ chính sách đầu vào âm. Nếu yêu cầu quy định tổng tiền âm không hợp lệ, thêm test trước khi sửa implementation:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(IllegalArgumentException.class,
            () -> policy.discountFor(-1, true));
}
```

Sau khi quan sát Red, bổ sung kiểm tra đầu vào. Nếu yêu cầu không xác định cách xử lý giá trị âm, đừng tự ý chọn hành vi rồi xem đó là hợp đồng; hãy làm rõ trước.

Sau khi test cho đầu vào âm đã có và chuyển xanh, phần policy có thể được cập nhật như sau:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotalVnd, boolean member) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (member && subtotalVnd >= 500_000) {
            return subtotalVnd / 10;
        }
        return 0;
    }
}
```

### Kết nối chính sách với use case

Khi chính sách đã có test riêng, mở rộng phạm vi sang use case tạo báo giá. Repository là ranh giới I/O, vì vậy có thể định nghĩa port nhỏ:

```java
record Quote(String orderId, long subtotalVnd,
             long discountVnd, long amountDueVnd) {}

interface QuoteRepository {
    void save(Quote quote);
}

final class CreateQuoteService {
    private final MemberDiscountPolicy policy;
    private final QuoteRepository quotes;

    CreateQuoteService(MemberDiscountPolicy policy, QuoteRepository quotes) {
        this.policy = policy;
        this.quotes = quotes;
    }

    Quote create(String orderId, long subtotalVnd, boolean member) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        long discount = policy.discountFor(subtotalVnd, member);
        Quote quote = new Quote(orderId.strip(), subtotalVnd,
                discount, subtotalVnd - discount);
        quotes.save(quote);
        return quote;
    }
}
```

Trong ví dụ đầy đủ, `CreateQuoteService` cần bảo đảm dữ liệu tổng tiền hợp lệ trước khi tạo báo giá; nếu `MemberDiscountPolicy` chịu trách nhiệm xác thực tổng tiền thì use case có thể dựa vào hợp đồng đó. Nếu nhiều thành phần cùng cần quy tắc này, hãy cân nhắc một value object tiền hoặc đối tượng đơn hàng thay vì để mỗi use case tự kiểm tra. Điểm cần đánh giá là trách nhiệm được đặt ở đâu và có một nguồn sự thật cho quy tắc hay không.

Fake repository trong test có thể lưu báo giá trong bộ nhớ:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryQuoteRepository implements QuoteRepository {
    private final Map<String, Quote> stored = new HashMap<>();

    @Override
    public void save(Quote quote) {
        stored.put(quote.orderId(), quote);
    }

    Quote find(String orderId) {
        return stored.get(orderId);
    }
}
```

Test use case xác nhận cả kết quả và việc lưu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CreateQuoteServiceTest {
    @Test
    void createsAndStoresDiscountedQuote() {
        var repository = new InMemoryQuoteRepository();
        var service = new CreateQuoteService(
                new MemberDiscountPolicy(), repository);

        Quote quote = service.create("ORD-42", 500_000, true);

        assertEquals(new Quote("ORD-42", 500_000, 50_000, 450_000), quote);
        assertEquals(quote, repository.find("ORD-42"));
    }
}
```

Fake phù hợp vì test cần xác nhận use case tạo và lưu đúng báo giá, không cần xác minh câu SQL. Khi thay đổi JDBC adapter hoặc migration, cần integration test với database thật. Không nên kết luận adapter hoạt động chỉ vì fake repository cho kết quả đúng.

## Đánh giá thứ tự kiểm thử

Thứ tự kiểm thử có hai ý nghĩa cần tách biệt:

- **Thứ tự phát triển test trong phiên TDD:** test nào được viết trước để khám phá và dẫn dắt hành vi.
- **Thứ tự thực thi trong test suite/CI:** nhóm test nào chạy trước để cung cấp phản hồi nhanh và nhóm nào chạy sau để kiểm chứng rộng hơn.

Hai thứ tự này có liên quan nhưng không giống nhau. Test được viết đầu tiên không nhất thiết phải chạy đầu tiên trong mọi lần CI. Test suite tốt phải độc lập với thứ tự thực thi; không test nào được dựa vào dữ liệu hoặc trạng thái do test khác tạo ra.

### Thứ tự phát triển test trong phiên TDD

Một trình tự thực hành thường hiệu quả:

1. **Happy path nhỏ nhất:** một ví dụ thể hiện giá trị cốt lõi của yêu cầu.
2. **Điều kiện quyết định:** từng điều kiện nghiệp vụ độc lập, ví dụ thành viên và ngưỡng tiền.
3. **Giá trị biên:** ngay dưới, đúng tại và ngay trên ngưỡng.
4. **Đầu vào không hợp lệ:** dữ liệu thiếu, sai miền hoặc trạng thái không được phép.
5. **Nhánh lỗi phụ thuộc:** repository lỗi, timeout hoặc phản hồi ngoài hợp đồng nếu use case phải xử lý.
6. **Hành vi ở ranh giới:** lưu trữ, HTTP, queue hoặc giao diện khi thay đổi chạm tới adapter.
7. **Regression rộng hơn:** chạy các test liên quan và suite tổng thể theo chính sách dự án.

Đây là gợi ý, không phải một thứ tự cứng. Với lỗi bảo mật hoặc lỗi dữ liệu nghiêm trọng, test cho nhánh từ chối hoặc bảo vệ dữ liệu có thể cần được viết trước happy path. Hãy ưu tiên test nhỏ nhất có thể làm rõ rủi ro lớn nhất.

### Thứ tự thực thi test trong CI

Một pipeline có thể chạy các tầng theo hướng phản hồi nhanh trước, kiểm chứng tốn kém sau:

| Tầng | Thời điểm thường chạy | Mục tiêu |
| --- | --- | --- |
| Compile, format, static analysis | Đầu pipeline hoặc khi lưu mã | Phát hiện lỗi cú pháp, quy ước và một số lỗi tĩnh sớm |
| Unit test | Mỗi thay đổi nhỏ và đầu CI | Phản hồi nhanh cho logic và quy tắc thuần |
| Component/service test | Sau unit test hoặc song song khi phù hợp | Kiểm tra phối hợp trong phạm vi thành phần |
| Contract/integration test | Trước merge hoặc trong pipeline kiểm chứng | Xác nhận adapter, schema và giao tiếp giữa thành phần |
| End-to-end/smoke test | Sau khi môi trường tích hợp sẵn sàng | Xác nhận luồng quan trọng xuyên hệ thống |
| Exploratory/kiểm thử thủ công | Theo rủi ro và thay đổi trải nghiệm | Khám phá hành vi khó tự động hóa và đánh giá sử dụng thực tế |

Không được bỏ qua tầng test cần thiết chỉ vì tầng trước đã xanh. Một unit test xanh không chứng minh migration chạy được; một contract test xanh không chứng minh toàn bộ luồng người dùng hoạt động. CI có thể chạy một số nhóm song song nếu chúng độc lập và môi trường đủ tài nguyên.

### Bảo đảm test độc lập với thứ tự chạy

Test không được dùng chung trạng thái mutable mà không kiểm soát. Mỗi test nên tự chuẩn bị dữ liệu, thực hiện hành động và xác nhận kết quả. Nếu test A phải chạy trước test B mới xanh, suite đang có phụ thuộc ẩn.

Các dấu hiệu cần xem lại:

- Một test chỉ chạy được sau khi test khác tạo bản ghi.
- Test phụ thuộc ID tự tăng hoặc trạng thái static giữ từ lần chạy trước.
- Test chạy riêng thì xanh nhưng chạy cả suite lại đỏ.
- Test song song làm xóa hoặc ghi đè dữ liệu của nhau.
- Kết quả phụ thuộc múi giờ, thời điểm hiện tại, số ngẫu nhiên hoặc thứ tự collection không được bảo đảm.

Không dùng `@TestMethodOrder` để che giấu phụ thuộc trạng thái nếu test có thể được thiết kế độc lập. JUnit có hỗ trợ thứ tự thực thi có chủ đích trong một số tình huống, nhưng đó phải là yêu cầu thực của kịch bản, không phải cách chữa một test suite chia sẻ dữ liệu sai.

## Đánh giá các quyết định thiết kế

Sau phiên TDD, hãy liệt kê những quyết định đã ảnh hưởng đến cấu trúc và kiểm tra xem chúng có giải quyết nhu cầu thật không. Không đánh giá thiết kế chỉ dựa vào việc mã có bao nhiêu interface hoặc lớp.

| Quyết định | Câu hỏi đánh giá | Dấu hiệu hợp lý | Dấu hiệu cần xem lại |
| --- | --- | --- | --- |
| Ranh giới trách nhiệm | Quy tắc nghiệp vụ nằm ở đâu? | Policy thuần không phụ thuộc I/O; use case điều phối | Controller hoặc repository chứa logic nghiệp vụ trùng lặp |
| Mô hình dữ liệu | Kiểu dữ liệu thể hiện đúng miền không? | Tiền, trạng thái và định danh có ngữ nghĩa rõ | Dùng `double` cho tiền hoặc nhiều kiểu primitive khó phân biệt |
| Abstraction/interface | Có ranh giới thay đổi hoặc phụ thuộc ngoài không? | Port diễn đạt nhu cầu của ứng dụng | Interface chỉ chuyển tiếp một lời gọi mà không có lợi ích |
| Dependency injection | Có thể điều khiển phụ thuộc khi test không? | Constructor thể hiện rõ collaborator cần thiết | Service tự tạo client, executor hoặc clock bên trong |
| Test double | Double có đúng mục tiêu không? | Stub cung cấp phản hồi; fake mô phỏng hợp đồng nhỏ | Mock mọi đối tượng và kiểm tra chi tiết nội bộ |
| Error handling | Lỗi được phân loại theo hợp đồng không? | Lỗi đầu vào, nghiệp vụ và hạ tầng có cách xử lý rõ | Bắt `Exception` rộng rồi trả kết quả mặc định |
| Naming | Tên có diễn đạt ngôn ngữ nghiệp vụ không? | `discountFor`, `amountDue`, `QuoteRepository` | Tên kỹ thuật chung chung hoặc phụ thuộc framework |
| Scope | Thiết kế có vừa với yêu cầu hiện tại không? | Chỉ thêm abstraction khi test hoặc nhu cầu dẫn dắt | Xây framework tổng quát cho một trường hợp đơn giản |

### Hỏi “vì sao” thay vì chỉ hỏi “có thể làm khác không?”

Với mỗi quyết định, ghi lại:

- Vấn đề hoặc rủi ro nào khiến nhóm chọn cách này?
- Các lựa chọn khác đã cân nhắc là gì?
- Lợi ích cụ thể của lựa chọn hiện tại là gì?
- Chi phí mới hoặc nhược điểm nào được chấp nhận?
- Bằng chứng nào cho thấy quyết định đang hoạt động tốt?
- Điều kiện nào trong tương lai sẽ khiến nhóm xem xét lại?

Ví dụ, chọn fake repository giúp unit test use case chạy nhanh và không cần database. Chi phí là fake có thể khác adapter thật nếu hợp đồng bị triển khai sai. Vì vậy, quyết định này cần đi cùng integration test cho JDBC adapter và có thể có contract test dùng chung cho các triển khai repository.

### Không tạo abstraction chỉ để test dễ hơn

Testability là thuộc tính thiết kế quan trọng, nhưng không phải lý do duy nhất để thêm interface. Nếu một policy thuần không có nhiều implementation và không phụ thuộc hạ tầng, truyền trực tiếp policy có thể đơn giản hơn. Nếu một service cần gọi database hoặc HTTP, port thường hữu ích vì nó bảo vệ lõi ứng dụng khỏi chi tiết ngoài.

Sau phiên, hãy xem mỗi abstraction có một trong các lý do rõ ràng sau không:

- Cô lập một phụ thuộc ngoài hoặc một ranh giới I/O.
- Thể hiện hợp đồng nghiệp vụ có thể có nhiều triển khai.
- Quản lý vòng đời hoặc concurrency của tài nguyên.
- Cho phép thay đổi một phần mà không lan chi tiết kỹ thuật sang phần khác.
- Cải thiện khả năng đọc và kiểm tra một trách nhiệm có ý nghĩa.

Nếu không có lý do rõ, cân nhắc loại bỏ abstraction hoặc trì hoãn cho đến khi nhu cầu xuất hiện. Refactor tốt thường làm thiết kế đơn giản và rõ hơn, không nhất thiết làm số lớp tăng lên.

## Đánh giá test double và ranh giới phụ thuộc

Test double nên được chọn theo câu hỏi test cần trả lời:

| Loại | Mục đích | Câu hỏi điển hình |
| --- | --- | --- |
| Dummy | Lấp tham số không dùng | Thành phần có cần đối tượng này để khởi tạo không? |
| Stub | Cung cấp phản hồi xác định | Service xử lý thế nào khi phụ thuộc trả về kết quả X? |
| Spy | Ghi nhận tương tác để kiểm tra sau | Service đã gửi yêu cầu nào tới cổng? |
| Mock | Đặt kỳ vọng và xác minh lời gọi | Tương tác cụ thể này có thuộc hợp đồng không? |
| Fake | Triển khai đơn giản có hoạt động | Use case có thể lưu và truy vấn dữ liệu qua hợp đồng không? |

Sau phiên, hãy xem test có dùng đúng double không. Nếu test chỉ cần phản hồi `DECLINED`, stub thường đủ. Nếu cần kiểm tra SQL, fake trong bộ nhớ không đủ; cần database thật. Nếu cần xác nhận thứ tự gọi API bên ngoài, spy/mock có thể phù hợp, nhưng đừng khóa test vào lời gọi nội bộ không quan trọng.

Một câu hỏi hữu ích là: “Nếu thay đổi implementation nhưng giữ nguyên hành vi quan sát được, test này có còn xanh không?”. Nếu test thất bại chỉ vì đổi tên private method, đổi số lần gọi helper hoặc di chuyển logic giữa các lớp, nó có thể đang kiểm tra cấu trúc thay vì hợp đồng.

## Đánh giá chất lượng Red–Green–Refactor

### Red có đúng nguyên nhân không?

Một lần Red có giá trị khi test được phát hiện và thất bại vì hành vi mong đợi chưa tồn tại hoặc chưa đúng. Lỗi compile do typo, thiếu dependency, sai cấu hình JUnit hoặc database không khởi động không phải bằng chứng về hành vi. Hãy ghi lại loại thất bại và xác nhận nguyên nhân trước khi chuyển sang Green.

### Green có thật sự tối thiểu không?

Implementation nên giải quyết ví dụ hiện tại với lượng mã nhỏ nhất hợp lý. Nếu vòng đầu tạo ra nhiều interface, factory, cấu hình và abstraction chưa cần thiết, hãy hỏi liệu test đã dẫn dắt thiết kế hay nhóm đang đoán trước nhu cầu.

### Refactor có giữ hành vi không?

Refactor thay đổi cấu trúc nhưng không thay đổi kết quả quan sát được. Sau mỗi thay đổi có ý nghĩa, chạy test liên quan. Nếu test thất bại, xác định đó là lỗi refactor, test phụ thuộc chi tiết nội bộ hay một thay đổi hành vi chưa được thống nhất.

### Có dừng đúng lúc không?

Một phiên không cần bao phủ mọi tình huống có thể tưởng tượng. Dừng khi hành vi trong phạm vi đã có bằng chứng đủ, test suite ổn định, rủi ro còn lại được ghi nhận và bước tiếp theo đã rõ. Tránh mở rộng liên tục chỉ để tăng số test hoặc làm thiết kế tổng quát hơn.

## Đọc lại thứ tự test và những khoảng trống còn lại

Sau phiên, lập một bản đồ ngắn giữa yêu cầu và test:

| Quy tắc/hành vi | Test bảo vệ | Tầng kiểm thử | Trạng thái |
| --- | --- | --- | --- |
| Thành viên tại ngưỡng được giảm 10% | `appliesTenPercentWhenMemberReachesThreshold` | Unit | Đã có |
| Khách không phải thành viên không được giảm | `givesNoDiscountToNonMemberAtThreshold` | Unit | Đã có |
| Đơn dưới ngưỡng không được giảm | `givesNoDiscountBelowThreshold` | Unit | Đã có |
| Đơn trên ngưỡng được giảm | `appliesDiscountAboveThreshold` | Unit | Đã có |
| Tổng tiền âm bị từ chối | `rejectsNegativeSubtotal` | Unit | Cần xác nhận yêu cầu và bổ sung nếu thuộc phạm vi |
| Báo giá được lưu qua repository | `createsAndStoresDiscountedQuote` | Service/fake | Đã có |
| JDBC lưu và đọc đúng | Integration test adapter | Integration | Ngoài phạm vi phiên |
| API trả đúng định dạng | UI/contract test | Contract/UI | Ngoài phạm vi phiên |

Bản đồ này ngăn nhóm kết luận “đã test đầy đủ” chỉ vì mọi test hiện có đều xanh. Nó chỉ ra hành vi nào đã được bảo vệ, ở tầng nào và khoảng trống nào còn tồn tại. Ghi rõ “ngoài phạm vi phiên” thay vì để người đọc hiểu nhầm là hành vi đã được xác nhận.

## Đánh giá hiệu quả của phiên bằng bằng chứng

Không cần đo mọi thứ. Chọn một số thông tin giúp nhóm cải thiện vòng làm việc:

- **Thời gian phản hồi:** unit test mất bao lâu; test nào chậm bất thường; CI có làm gián đoạn vòng lặp không?
- **Chất lượng Red:** có bao nhiêu lần test đỏ do đúng hành vi và bao nhiêu lần do môi trường hoặc lỗi test?
- **Số lần sửa test:** có phải thay expected value vì yêu cầu chưa rõ hoặc assertion yếu không?
- **Độ rõ của thiết kế:** sau refactor, có ít phụ thuộc hơn, trách nhiệm rõ hơn hoặc tên tốt hơn không?
- **Độ ổn định:** test có chạy lặp lại cho cùng kết quả và độc lập với thứ tự không?
- **Chi phí chẩn đoán:** khi test đỏ, nhóm có xác định được nguyên nhân nhanh không?
- **Mức độ tự tin:** nhóm có thể giải thích những hành vi đã được bảo vệ và rủi ro còn lại không?

Không dùng số lượng vòng Red–Green hoặc số test mới làm chỉ tiêu năng suất cá nhân. Một phiên có ít test nhưng phát hiện được lỗi ở ranh giới quan trọng có thể giá trị hơn phiên thêm nhiều test trùng lặp.

## Mẫu retrospective 15–20 phút

Sau khi hoàn thành thay đổi, hai người hoặc cả nhóm có thể dành một khoảng ngắn để xem lại:

| Thời lượng gợi ý | Hoạt động | Câu hỏi |
| --- | --- | --- |
| 2 phút | Nhắc lại mục tiêu và phạm vi | Hành vi nào đã hoàn thành? Có thay đổi yêu cầu giữa phiên không? |
| 4 phút | Xem thứ tự test và Red/Green | Test đầu tiên có nhỏ và thất bại đúng lý do không? Test nào nên được viết sớm hơn? |
| 4 phút | Xem quyết định thiết kế | Abstraction, model, dependency và test double có vừa với nhu cầu không? |
| 3 phút | Xem chất lượng refactor | Có thay đổi cấu trúc nào làm mã dễ hiểu hơn? Test nào quá gắn với implementation? |
| 3 phút | Ghi khoảng trống và rủi ro | Hành vi nào chưa được kiểm chứng? Cần integration hoặc contract test nào? |
| 2 phút | Chọn hành động tiếp theo | Một điều gì sẽ được thử khác đi ở phiên kế tiếp? |

Đây là khung linh hoạt, không phải cuộc họp bắt buộc cho mọi thay đổi nhỏ. Với một phiên ngắn, có thể trả lời các câu hỏi trong phần ghi chú pull request. Với thay đổi rủi ro cao hoặc lần đầu áp dụng TDD, retrospective có thể dài hơn.

## Ghi quyết định thiết kế để người khác hiểu được

Không phải mọi lựa chọn đều cần Architecture Decision Record (ADR) riêng. Với quyết định nhỏ, ghi một dòng trong pull request có thể đủ. Với lựa chọn ảnh hưởng nhiều module hoặc khó đảo ngược, nên ghi rõ bối cảnh, lựa chọn và hệ quả.

Mẫu ghi quyết định ngắn:

| Mục | Nội dung |
| --- | --- |
| Bối cảnh | Vấn đề hoặc yêu cầu khiến quyết định xuất hiện |
| Quyết định | Cách nhóm chọn triển khai |
| Lựa chọn đã cân nhắc | Phương án khác và lý do không chọn |
| Lợi ích | Điều được cải thiện hoặc rủi ro được giảm |
| Chi phí/hệ quả | Độ phức tạp, bảo trì hoặc giới hạn được chấp nhận |
| Bằng chứng | Test, log, benchmark hoặc phản hồi hỗ trợ quyết định |
| Điều kiện xem lại | Sự kiện nào sẽ khiến nhóm cân nhắc thay đổi |

Ví dụ: “Dùng `MemberDiscountPolicy` trực tiếp trong use case vì đây là logic thuần, hiện chỉ có một quy tắc và không cần thay thế ở runtime. Dùng port cho repository vì đó là I/O. Nếu có nhiều chính sách chiết khấu cấu hình theo cửa hàng hoặc thời gian, xem xét một abstraction cho policy khi yêu cầu xuất hiện.” Ghi chú như vậy giải thích vì sao có interface ở một nơi nhưng không có ở nơi khác.

## Những sai lầm khi đánh giá phiên TDD

### Retrospective biến thành tìm người chịu trách nhiệm

Nếu cuộc trao đổi tập trung vào ai viết sai test hoặc ai chọn thiết kế chưa tốt, thành viên sẽ ít chia sẻ vấn đề thật. Hãy xem xét quyết định, bằng chứng, công cụ và quy trình; mô tả sự kiện mà không quy kết cá nhân.

### Đánh giá chỉ dựa trên số test hoặc coverage

Số lượng và coverage không cho biết assertion có đủ mạnh hay không. Chọn một vài thay đổi sai hợp lý và hỏi test có phát hiện được không; review expected value và trường hợp biên.

### Hợp lý hóa quyết định sau khi đã biết kết quả

Một thiết kế có thể trông đúng sau khi phiên hoàn tất dù lúc đầu nhóm đã thử nhiều hướng. Ghi lại lý do tại thời điểm quyết định và điều gì khiến nhóm đổi hướng.

### Viết test theo thứ tự thuận tiện cho implementation

Nếu nhóm chỉ viết test sau khi đã hoàn thành logic, test có thể phản ánh cách code đang hoạt động hơn là yêu cầu. Giữ trình tự test trước, Red đúng nguyên nhân, Green tối thiểu và refactor.

### Dùng thứ tự chạy test để che giấu trạng thái dùng chung

Ép test chạy theo thứ tự không giải quyết gốc rễ của dữ liệu rò rỉ. Tách fixture, tạo trạng thái mới cho mỗi test và xác nhận suite chạy độc lập.

### Thêm abstraction vì một lần test khó

Trước khi tạo interface hoặc framework mới, xem có thể dùng constructor injection, một fake nhỏ hoặc đối tượng thật thuần hay không. Abstraction nên bảo vệ ranh giới có ý nghĩa.

### Bỏ qua rủi ro ngoài phạm vi

Test unit xanh không xác nhận database, API hoặc production configuration. Ghi rõ phần chưa kiểm tra và cách kiểm chứng tiếp theo.

### Không chuyển bài học thành hành động

Một retrospective chỉ có giá trị khi tạo ra thay đổi nhỏ có thể thử. Tránh danh sách dài những điều “nên làm”; chọn một hoặc hai hành động, người phụ trách và thời điểm xem lại.

## Chuyển bài học thành hành động cụ thể

Mỗi hành động nên có:

- **Quan sát:** điều gì đã xảy ra, có bằng chứng nào?
- **Tác động:** nó làm chậm, tăng rủi ro hoặc gây khó hiểu ra sao?
- **Thay đổi thử nghiệm:** nhóm sẽ làm khác điều gì ở phiên tiếp theo?
- **Người phụ trách:** ai sẽ chuẩn bị hoặc theo dõi thay đổi?
- **Thời điểm xem lại:** khi nào nhóm biết thử nghiệm có ích hay không?

Ví dụ:

| Quan sát | Hành động thử | Cách đánh giá |
| --- | --- | --- |
| Test đầu tiên bao gồm cả logic và database nên Red chậm | Bắt đầu phiên sau bằng test policy thuần, sau đó mới thêm adapter test | So sánh thời gian đến phản hồi đầu tiên và khả năng chẩn đoán |
| Hai test dùng chung dữ liệu và phụ thuộc thứ tự | Tạo fixture riêng trong mỗi test | Chạy test riêng, cả suite và chạy song song nếu hỗ trợ |
| Mock repository xác minh quá nhiều lời gọi nội bộ | Thử fake repository cho use case và giữ integration test cho adapter | Đánh giá test có dễ đọc và ít thay đổi khi refactor không |
| Ngưỡng nghiệp vụ chưa rõ nên phải sửa expected value | Làm rõ ví dụ biên với người phụ trách trước khi bắt đầu | Kiểm tra số lần thay đổi yêu cầu/test giữa phiên |

Không nhất thiết hành động nào cũng phải tạo thêm test. Có khi cách cải thiện tốt nhất là làm rõ yêu cầu, giảm thời gian khởi động môi trường hoặc sửa thông báo lỗi của test runner.

## Bài tập thực hành theo nhóm

Thực hiện một phiên TDD 45–60 phút cho một quy tắc nhỏ, ví dụ chính sách chiết khấu, giới hạn số lần thử hoặc trạng thái đặt chỗ.

1. Chọn một hành vi có tiêu chí chấp nhận rõ và ghi hai đến bốn ví dụ đầu vào/kết quả.
2. Viết test đầu tiên, chạy và lưu lại bằng chứng Red.
3. Triển khai lượng mã tối thiểu, chạy lại và ghi bằng chứng Green.
4. Luân phiên người viết test và người triển khai ở các vòng tiếp theo nếu làm theo cặp.
5. Bổ sung trường hợp biên, dữ liệu không hợp lệ và nhánh lỗi phù hợp với phạm vi.
6. Refactor một điểm có lý do cụ thể; chạy lại test liên quan.
7. Nếu có phụ thuộc ngoài, chọn stub/fake cho unit test và xác định integration test cần thiết.
8. Dành 15 phút đánh giá thứ tự test, quyết định thiết kế, chi phí phản hồi và rủi ro còn lại.
9. Chọn tối đa hai hành động cải thiện cho phiên kế tiếp.

### Tiêu chí tự đánh giá

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| Hành vi | Test có thể hiện yêu cầu bằng dữ liệu cụ thể không? |
| Red | Test đã thất bại vì hành vi chưa đúng, không phải vì môi trường? |
| Green | Implementation có đủ nhỏ và đúng phạm vi không? |
| Refactor | Cấu trúc có dễ hiểu hơn mà hành vi vẫn được bảo vệ không? |
| Thứ tự test | Test có đi từ ví dụ nhỏ tới điều kiện/rủi ro quan trọng không? |
| Thiết kế | Mỗi abstraction và dependency có lý do rõ không? |
| Test double | Double có phù hợp với câu hỏi mà test cần trả lời không? |
| Độc lập | Test có thể chạy riêng và theo thứ tự bất kỳ không? |
| Bằng chứng | Nhóm có biết hành vi nào đã kiểm tra và phần nào còn bỏ ngỏ không? |
| Học tập | Có hành động cụ thể để cải thiện phiên tiếp theo không? |

Không chấm điểm nhóm bằng cách cộng số ô đạt. Dùng tiêu chí để dẫn dắt thảo luận, nêu bằng chứng và chọn cải tiến.

## Lộ trình luyện tập

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Ghi nhật ký phiên | Lưu thứ tự test, kết quả Red/Green và quyết định chính | Có thể tái dựng cách nhóm đi từ yêu cầu đến implementation |
| 2. Đánh giá thứ tự test | Phân loại happy path, điều kiện, biên, lỗi và test tích hợp | Giải thích được vì sao test được viết ở thứ tự đó |
| 3. Review thiết kế | Xem lại trách nhiệm, abstraction, kiểu dữ liệu và phụ thuộc | Nêu được lợi ích, chi phí và điều kiện xem lại mỗi quyết định |
| 4. Kiểm tra test suite | Xác nhận assertion mạnh và test độc lập với thứ tự chạy | Test thất bại khi hành vi sai và không rò rỉ trạng thái |
| 5. Retrospective | Đánh giá phản hồi, chẩn đoán và rủi ro còn lại | Có kết luận dựa trên bằng chứng, không quy kết cá nhân |
| 6. Theo dõi hành động | Thử một hoặc hai cải tiến ở phiên tiếp theo | Biết cải tiến có tác dụng hay cần điều chỉnh |

## Checklist kết thúc một phiên TDD

- Hành vi và phạm vi hoàn thành được mô tả rõ.
- Test quan trọng đã được quan sát Red vì đúng nguyên nhân trước khi triển khai.
- Implementation được giữ ở mức tối thiểu cần thiết trong từng vòng.
- Refactor diễn ra khi test liên quan đang xanh và được kiểm tra lại.
- Thứ tự phát triển test có lý do dựa trên hành vi và rủi ro.
- Test suite độc lập với thứ tự thực thi và dữ liệu của test khác.
- Quyết định về mô hình, abstraction, dependency và test double có lợi ích cùng chi phí được nêu rõ.
- Test unit, integration, contract hoặc end-to-end được chọn theo đúng ranh giới.
- Khoảng trống và rủi ro chưa kiểm chứng được ghi nhận.
- Retrospective tạo ra một hoặc hai hành động cụ thể cho phiên tiếp theo.

Đánh giá toàn bộ phiên TDD giúp nhóm nhìn thấy mối liên hệ giữa yêu cầu, thứ tự kiểm thử, quyết định thiết kế và chất lượng phản hồi. Khi ghi lại bằng chứng Red–Green–Refactor, kiểm tra test có độc lập, xem xét chi phí của abstraction và chuyển bài học thành hành động nhỏ, nhóm không chỉ hoàn thành một thay đổi mà còn cải thiện cách thực hiện những thay đổi tiếp theo.
