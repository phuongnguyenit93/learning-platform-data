# Phát hiện kiểm thử phụ thuộc thứ tự hoặc trạng thái dùng chung

Một bài kiểm thử tốt cần cho kết quả ổn định khi được chạy riêng, chạy cùng các test khác hoặc chạy trong một thứ tự khác. Nếu test chỉ thành công sau khi một test khác đã chạy, hoặc thất bại tùy theo dữ liệu còn sót lại từ lần chạy trước, bộ kiểm thử đang chứa phụ thuộc ẩn.

Hai nguyên nhân phổ biến là **phụ thuộc thứ tự (order dependency)** và **trạng thái dùng chung (shared state)**. Phụ thuộc thứ tự xảy ra khi kết quả của test phụ thuộc vào việc một test khác đã chuẩn bị, thay đổi hoặc dọn dẹp điều gì trước đó. Trạng thái dùng chung xảy ra khi nhiều test cùng đọc hoặc ghi một tài nguyên mutable như biến static, singleton, database, file, cache, queue, cổng mạng hoặc tài khoản bên ngoài.

Những phụ thuộc này làm giảm độ tin cậy của kiểm thử và thường phản ánh vấn đề thiết kế trong ứng dụng: thành phần giữ trạng thái global, không quản lý vòng đời tài nguyên, phụ thuộc vào dữ liệu môi trường hoặc không có ranh giới rõ. Trong module thiết kế phần mềm liên kết lỏng, phát hiện các dấu hiệu này giúp nhận ra nơi các thành phần đang chia sẻ trạng thái hoặc dựa vào trình tự thực thi ngầm.

Bài học này trình bày cách nhận diện test phụ thuộc thứ tự và shared state, phân biệt trình tự nghiệp vụ hợp lệ với thứ tự test ngẫu nhiên, tái hiện lỗi không ổn định, cô lập fixture và tài nguyên, kiểm soát chạy song song, và thiết kế kiểm thử để phát hiện coupling trước khi nó gây lỗi trong CI hoặc production.

## 1. Vì sao test cần độc lập?

Một test độc lập thiết lập dữ liệu và điều kiện cần thiết cho chính nó, thực hiện hành vi cần kiểm tra, xác minh kết quả rồi dọn dẹp tài nguyên do nó tạo ra. Nó không dựa vào việc một test khác đã chạy trước để tạo dữ liệu hoặc sửa trạng thái môi trường.

Ví dụ, test xác nhận đơn hàng cần tạo một đơn hàng hợp lệ và một khoản thanh toán phù hợp trong chính test hoặc fixture riêng. Test không nên giả định một test khác đã tạo sẵn đơn hàng có mã ORD-1.

### 1.1. Độc lập giúp kết quả có thể lặp lại

Khi test độc lập, cùng một phiên bản code và cùng điều kiện đầu vào sẽ cho kết quả có thể dự đoán. Test có thể được chạy:

- một mình;
- cùng toàn bộ test suite;
- theo thứ tự ngược;
- theo thứ tự ngẫu nhiên;
- song song với test khác;
- lặp lại nhiều lần trên cùng máy;
- trên máy developer và CI.

Nếu kết quả thay đổi theo những điều này, có thể tồn tại trạng thái hoặc phụ thuộc thứ tự chưa được kiểm soát.

### 1.2. Test phụ thuộc có thể che giấu lỗi thiết kế

Giả sử một service lưu tenant hiện tại trong biến static. Test A đặt tenant là TENANT-A. Test B không thiết lập tenant nhưng đọc dữ liệu. Test B chỉ thành công khi A đã chạy trước.

Vấn đề không chỉ nằm ở test. Trong ứng dụng thật, hai request đồng thời có thể ghi đè tenant của nhau. Test phụ thuộc thứ tự là tín hiệu cho thấy trạng thái có phạm vi rộng hơn vòng đời thực sự cần thiết.

### 1.3. Độc lập không có nghĩa mọi test chỉ kiểm tra một dòng code

Integration test hoặc end-to-end test có thể kiểm tra nhiều thành phần phối hợp và có nhiều bước. Điều cần tránh là test phụ thuộc vào tác dụng phụ của một test khác hoặc một môi trường không được kiểm soát.

Một test workflow có thể tạo đơn, thanh toán và xác nhận đơn theo đúng thứ tự nghiệp vụ bên trong cùng một test. Đó là trình tự có chủ đích. Một test khác không nên phải chạy trước để tạo đơn hoặc giữ trạng thái cho workflow đó.

## 2. Phân biệt phụ thuộc thứ tự với trình tự nghiệp vụ

Không phải mọi thứ tự thực thi đều là coupling lỗi. Nhiều nghiệp vụ có trình tự bắt buộc: xác thực trước khi cấp quyền, tạo đơn trước khi thanh toán, hoặc khởi tạo dữ liệu trước khi đọc.

### 2.1. Trình tự hợp lệ nằm trong hành vi đang kiểm tra

Ví dụ:

~~~java
@Test
void confirmsOrderAfterPaymentCapture() {
    Order order = Order.pendingPayment();
    PaymentResult payment = PaymentResult.capturedFor(order.id());

    order.confirm(payment);

    assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
}
~~~

Test tự thiết lập trạng thái ban đầu và gọi các bước theo quy tắc nghiệp vụ. Trình tự là một phần của hành vi được kiểm tra.

### 2.2. Phụ thuộc thứ tự test là trạng thái được tạo ở nơi khác

Ví dụ:

~~~java
class OrderTests {
    static Order sharedOrder;

    @Test
    void createsOrder() {
        sharedOrder = orderRepository.save(sampleOrder());
    }

    @Test
    void confirmsOrder() {
        orderService.confirm(sharedOrder.id());
        assertThat(sharedOrder.status()).isEqualTo(OrderStatus.CONFIRMED);
    }
}
~~~

Test confirmsOrder chỉ chạy được sau createsOrder. Nếu framework đổi thứ tự hoặc chạy test thứ hai riêng, nó có thể lỗi hoặc dùng dữ liệu cũ. Hai test không còn là hai ví dụ độc lập.

### 2.3. Quy tắc nhận diện

Hãy hỏi:

- Nếu chỉ chạy test này, nó có tự tạo đủ điều kiện đầu vào không?
- Nếu chạy test này trước test khác, kết quả có đổi không?
- Nếu chạy test nhiều lần, trạng thái có tích tụ không?
- Nếu chạy song song, hai test có thể ghi đè cùng tài nguyên không?
- Nếu test suite bị dừng giữa chừng, test sau có còn hoạt động đúng không?

Nếu câu trả lời cho các câu hỏi trên cho thấy test cần một test khác chuẩn bị trạng thái, đó là dấu hiệu order dependency.

## 3. Các nguồn trạng thái dùng chung thường gặp

Shared state không chỉ là biến global. Bất kỳ tài nguyên mutable nào có vòng đời rộng hơn test và có thể được nhiều test quan sát hoặc thay đổi đều cần được kiểm soát.

### 3.1. Biến static và singleton mutable

Ví dụ:

~~~java
public final class CurrentUser {
    public static String userId;
}
~~~

Hoặc Spring singleton giữ dữ liệu theo request:

~~~java
@Component
public class TenantContext {
    private String tenantId;

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String tenantId() {
        return tenantId;
    }
}
~~~

Nếu nhiều test dùng cùng JVM hoặc cùng Spring context, trạng thái có thể còn lại giữa các test. Khi chạy song song, test có thể ghi đè giá trị của nhau.

### 3.2. Database dùng chung

Các test có thể dùng cùng database, cùng schema và cùng dữ liệu định danh cố định. Một test cập nhật trạng thái đơn hàng có thể làm test khác thất bại vì đơn không còn ở trạng thái ban đầu.

Các dấu hiệu:

- test chỉ chạy được khi database vừa được reset;
- test thất bại khi chạy lần thứ hai;
- dữ liệu trùng khóa;
- truy vấn trả thêm bản ghi từ test trước;
- test song song đọc dữ liệu mà test khác đang cập nhật.

### 3.3. Cache và registry

Cache singleton, in-memory registry, map tĩnh hoặc memoization có thể giữ kết quả giữa test. Test đầu tiên nạp dữ liệu, test sau nhận dữ liệu cũ dù fixture đã thay đổi.

Nếu cache là một phần hành vi cần kiểm tra, test phải có quyền reset hoặc tạo instance riêng. Nếu cache chỉ là chi tiết triển khai, không nên để test nghiệp vụ phụ thuộc vào nội dung global của nó.

### 3.4. File và thư mục tạm

Nhiều test cùng ghi một file như output.json hoặc cùng dùng thư mục temp cố định có thể ghi đè hoặc đọc dữ liệu của nhau. File không được dọn dẹp cũng làm lần chạy sau có kết quả khác.

Tạo thư mục tạm riêng cho từng test hoặc từng test class và dọn dẹp sau khi hoàn tất.

### 3.5. Port mạng và server giả

Test tích hợp có thể dùng một port cố định. Nếu hai test khởi động server cùng lúc, một test không bind được port hoặc gửi request nhầm server khác.

Dùng port động do hệ điều hành cấp, endpoint riêng cho từng test hoặc server lifecycle được quản lý rõ.

### 3.6. Queue, topic và message broker

Message từ test trước có thể còn trong queue. Consumer test sau nhận message cũ và đưa ra kết quả sai. Topic dùng chung cũng có thể nhận message từ nhiều test song song.

Dùng queue/topic riêng, consumer group riêng, correlation ID và cleanup có kiểm soát. Nếu test tính năng replay hoặc duplicate delivery, hãy tạo message fixture có định danh cụ thể.

### 3.7. Đồng hồ, random và environment

Test phụ thuộc thời gian thực, timezone, locale, biến môi trường, thư mục hiện tại hoặc random seed có thể thay đổi giữa máy và lần chạy.

Inject Clock, cố định timezone/locale, kiểm soát random seed và cấu hình environment rõ ràng. Tránh dùng thời điểm hiện tại hoặc dữ liệu ngẫu nhiên không được ghi nhận trong assertion.

### 3.8. Tài khoản hoặc dịch vụ bên ngoài

Sandbox payment, email, cloud storage hoặc API bên ngoài có thể giữ trạng thái qua nhiều test. Một test tạo tài khoản hoặc giao dịch có thể ảnh hưởng test khác. Rate limit, dữ liệu cũ và trạng thái không thể reset cũng làm suite không ổn định.

Ưu tiên fake hoặc mock server cho unit/contract test. Với integration test cần sandbox thật, tạo resource định danh riêng và cleanup theo API hỗ trợ.

## 4. Dấu hiệu nhận biết test phụ thuộc thứ tự

Order dependency thường xuất hiện dưới dạng test flaky: cùng code nhưng lúc pass, lúc fail.

### 4.1. Test chạy riêng thì pass, chạy cả suite thì fail

Một test có thể pass khi chạy độc lập vì môi trường sạch. Khi chạy toàn suite, test trước đã để lại dữ liệu hoặc trạng thái khiến test thất bại.

Đây là một trong những dấu hiệu rõ nhất của shared state.

### 4.2. Đổi thứ tự test làm kết quả đổi

Nếu đảo thứ tự, random order hoặc chạy một nhóm test khác nhau làm kết quả đổi, cần tìm state được chia sẻ hoặc setup/teardown không đối xứng.

Không nên sửa bằng cách cố định thứ tự nếu thứ tự đó không phải một phần của hành vi cần kiểm tra. Cố định thứ tự chỉ che giấu phụ thuộc.

### 4.3. Chạy lại test ngay sau khi fail thì pass

Test đầu tiên có thể tạo hoặc làm sạch một phần trạng thái rồi fail; lần chạy thứ hai thấy trạng thái đã thay đổi nên pass. Hiện tượng này thường chỉ ra cleanup không đầy đủ hoặc test có nhiều trạng thái phụ thuộc.

### 4.4. Test fail chỉ khi chạy song song

Đây thường là dấu hiệu hai test cùng truy cập một tài nguyên:

- cùng ID;
- cùng file;
- cùng cache key;
- cùng tài khoản;
- cùng port;
- cùng singleton mutable;
- cùng record database.

### 4.5. Test fail sau khi chạy một test cụ thể

Nếu test X chạy trước luôn làm test Y thất bại, hãy kiểm tra:

- X có thay đổi global state không;
- X có bỏ qua cleanup khi assertion fail không;
- X có để transaction hoặc thread chạy nền không;
- X có cập nhật dữ liệu mà Y dùng không;
- X có thay đổi cấu hình hoặc clock không.

### 4.6. Test suite pass trên máy cá nhân nhưng fail trên CI

CI có thể chạy song song, dùng database sạch, timezone khác, filesystem khác hoặc thực thi test theo thứ tự khác. Không nên mặc định CI bị lỗi ngẫu nhiên; khác biệt môi trường có thể phơi bày phụ thuộc ẩn.

## 5. Cách tái hiện và khoanh vùng lỗi

Khi phát hiện test không ổn định, cần thu thập bằng chứng trước khi sửa. Một test fail đơn lẻ chưa đủ kết luận nguyên nhân là order dependency.

### 5.1. Chạy test riêng

Chạy đúng test bị lỗi mà không chạy suite:

~~~bash
./mvnw -Dtest=OrderServiceTest#confirmsOrder test
~~~

Hoặc với Gradle:

~~~bash
./gradlew test --tests "com.example.OrderServiceTest.confirmsOrder"
~~~

Nếu test pass riêng nhưng fail trong suite, hãy tìm state do test khác để lại hoặc cấu hình chung.

### 5.2. Lặp lại cùng test

Chạy test nhiều lần trong cùng process hoặc nhiều lần liên tiếp để phát hiện trạng thái tích tụ. Lưu seed, thứ tự và log của lần fail để có thể tái hiện.

Một số test runner hỗ trợ rerun hoặc random seed. Hãy dùng tính năng thực tế của runner và ghi nhận seed cụ thể, thay vì chỉ chạy lại cho đến khi pass.

### 5.3. Chạy với thứ tự đảo ngược hoặc ngẫu nhiên

Nếu framework hỗ trợ random order, dùng nó trong một vòng kiểm tra. Khi một seed làm test fail, giữ lại seed đó và tìm cặp test gây ảnh hưởng.

Đảo thứ tự toàn bộ suite có thể làm chậm việc khoanh vùng. Có thể chia đôi tập test hoặc chạy từng class để tìm nhóm tạo trạng thái.

### 5.4. Chạy song song và tuần tự để so sánh

Nếu chỉ fail khi parallel, tập trung vào tài nguyên được chia sẻ và race condition. Nếu chỉ fail khi sequential, tập trung vào trạng thái còn sót lại từ test trước.

Hai trường hợp có thể cùng tồn tại: test dùng chung database và vừa phụ thuộc thứ tự vừa đua nhau khi chạy song song.

### 5.5. Ghi nhận trạng thái đầu vào

Trước khi test chạy, ghi nhận hoặc kiểm tra:

- database/schema và các bản ghi fixture;
- environment variables;
- timezone và locale;
- random seed;
- cache keys liên quan;
- trạng thái queue;
- port và process đang chạy;
- profile hoặc application context;
- clock được sử dụng.

Không ghi secret hoặc dữ liệu nhạy cảm vào log. Chỉ lưu đủ metadata để tái hiện điều kiện.

### 5.6. Tìm test gây tác động

Khi đã biết test Y fail sau test X, chạy:

1. X rồi Y;
2. Y một mình;
3. Y rồi X;
4. X rồi Y sau cleanup thủ công;
5. X và Y song song nếu runner hỗ trợ.

So sánh trạng thái trước và sau X. Cách này giúp phân biệt X tạo dữ liệu cần thiết, X phá trạng thái của Y hay cả hai cùng tranh chấp một tài nguyên.

## 6. Phụ thuộc vào dữ liệu fixture dùng chung

Fixture là dữ liệu chuẩn bị cho test. Fixture dùng chung có thể giúp giảm lặp, nhưng nếu mutable hoặc có tác dụng phụ, nó dễ tạo coupling.

### 6.1. Fixture mutable ở cấp class

Ví dụ:

~~~java
class OrderServiceTest {
    private static Order order;

    @BeforeAll
    static void setup() {
        order = sampleOrder();
    }

    @Test
    void changesStatus() {
        order.confirm();
        assertThat(order.status()).isEqualTo(CONFIRMED);
    }

    @Test
    void startsPending() {
        assertThat(order.status()).isEqualTo(PENDING_PAYMENT);
    }
}
~~~

Hai test cùng sử dụng một instance. Nếu changesStatus chạy trước, startsPending có thể fail.

### 6.2. Tạo fixture mới cho mỗi test

~~~java
class OrderServiceTest {
    private Order newPendingOrder() {
        return Order.pendingPayment(
            OrderId.random(),
            sampleLines()
        );
    }

    @Test
    void changesStatus() {
        Order order = newPendingOrder();
        order.confirm(capturedPaymentFor(order));
        assertThat(order.status()).isEqualTo(CONFIRMED);
    }

    @Test
    void startsPending() {
        Order order = newPendingOrder();
        assertThat(order.status()).isEqualTo(PENDING_PAYMENT);
    }
}
~~~

Factory tạo instance mới cho mỗi test. Có thể chia sẻ hàm tạo fixture bất biến hoặc builder, nhưng không chia sẻ một đối tượng mutable giữa các test.

### 6.3. Builder và Object Mother

Builder hoặc Object Mother giúp tạo dữ liệu có ý nghĩa:

~~~java
Order order = anOrder()
    .withStatus(PENDING_PAYMENT)
    .withTotal(Money.usd("125.50"))
    .build();
~~~

Builder nên tạo object mới và không lưu trạng thái thay đổi từ lần gọi trước. Tránh builder singleton hoặc static builder giữ collection mutable.

### 6.4. Fixture không nên che giấu điều kiện quan trọng

Một helper tạo order mặc định có thể tiện, nhưng nếu test cần trạng thái đặc biệt, hãy biểu diễn rõ:

~~~java
Order order = anOrder()
    .pendingPayment()
    .withCustomer(customerId)
    .build();
~~~

Không nên dùng một fixture toàn cục có hàng chục giá trị ngầm khiến người đọc không biết test đang dựa vào điều kiện nào.

## 7. Trạng thái static, singleton và cache

Trạng thái ở phạm vi JVM hoặc Spring context thường sống lâu hơn một test method. Cần tránh để test này thay đổi trạng thái mà test khác quan sát được.

### 7.1. Reset static state

Nếu chưa thể loại bỏ static state, test cần khôi phục trạng thái trước và sau mỗi test:

~~~java
@BeforeEach
void resetState() {
    CurrentUser.clear();
    FeatureFlags.resetToDefaults();
}

@AfterEach
void cleanupState() {
    CurrentUser.clear();
    FeatureFlags.resetToDefaults();
}
~~~

Reset là giải pháp kiểm soát tạm thời. Thiết kế tốt hơn thường là truyền dependency/context qua constructor hoặc tham số, hoặc tạo instance riêng theo test.

### 7.2. Spring singleton và context cache

Spring test framework có thể cache ApplicationContext giữa các test để tăng tốc. Singleton bean mutable có thể tồn tại giữa nhiều test class dùng cùng context.

Nếu test thay đổi trạng thái singleton, cần:

- loại bỏ state mutable khỏi service;
- dùng fake bean riêng cho test;
- reset state qua API có chủ đích;
- tạo context mới khi thật sự cần;
- tránh dựa vào thứ tự class.

Dùng @DirtiesContext có thể buộc Spring loại context khỏi cache, nhưng làm test chậm và thường chỉ xử lý triệu chứng. Không dùng nó như cách mặc định để che mọi shared-state issue.

### 7.3. Cache cần API reset rõ nếu là đối tượng kiểm thử

Nếu cần kiểm thử cache, tạo instance riêng hoặc inject cache implementation có thể điều khiển. Tránh reflection để sửa field private hoặc xóa static map trong mọi test vì cách này gắn test vào implementation.

### 7.4. Test clock và random

Thay vì gọi đồng hồ hệ thống:

~~~java
Instant now = Instant.now();
~~~

hãy inject Clock:

~~~java
public class ReservationService {
    private final Clock clock;

    public ReservationService(Clock clock) {
        this.clock = clock;
    }

    public boolean expired(Reservation reservation) {
        return !clock.instant().isBefore(reservation.expiresAt());
    }
}
~~~

Test dùng Clock cố định. Tương tự, random generator hoặc ID generator có thể được inject để test kiểm soát dữ liệu đầu vào và không dựa vào seed ẩn.

## 8. Cô lập database trong test

Database là nguồn shared state phổ biến nhất trong integration test. Cần lựa chọn cách cô lập phù hợp với loại test và khả năng của hệ thống.

### 8.1. Transaction rollback

Một số test framework có thể chạy test trong transaction và rollback khi kết thúc. Cách này hữu ích khi toàn bộ thao tác dùng cùng transaction context.

Giới hạn:

- code mở transaction riêng có thể commit độc lập;
- thread bất đồng bộ không tham gia transaction test;
- message consumer có thể xử lý sau khi test transaction kết thúc;
- sequence hoặc side effect ngoài database có thể không rollback;
- transaction test không phản ánh đầy đủ hành vi commit thực tế.

Không giả định annotation transactional bảo vệ mọi side effect.

### 8.2. Dữ liệu định danh riêng

Mỗi test nên tạo ID duy nhất hoặc namespace riêng:

~~~java
String testRunId = UUID.randomUUID().toString();
String customerEmail = "customer-" + testRunId + "@example.test";
~~~

Điều này giảm va chạm khi test song song. Dữ liệu vẫn cần cleanup hoặc được đặt trong schema/database tạm có vòng đời rõ.

### 8.3. Database hoặc schema riêng

Có thể tạo database/schema riêng theo test class, worker hoặc test run. Điều này tăng mức cô lập nhưng cần quản lý tạo, migration, cleanup và tài nguyên.

Với test chạy song song, mỗi worker nên có namespace riêng. Tránh hai worker cùng reset một schema.

### 8.4. Testcontainers hoặc database ephemeral

Container database dùng riêng cho test run giúp có môi trường gần production và vòng đời rõ. Cần đảm bảo mỗi test suite hoặc worker không vô tình chia sẻ cùng container state nếu test có thể ghi đè nhau.

### 8.5. Cleanup theo resource owner

Test tạo customer, order hoặc payment cần xóa chúng theo API hoặc repository phù hợp. Cleanup phải chạy kể cả assertion fail. Dùng try/finally, lifecycle callback hoặc resource abstraction có auto-close.

Không xóa dữ liệu chung chỉ bằng điều kiện rộng như DELETE FROM orders trong teardown của một test khi nhiều test đang chạy trên cùng database.

### 8.6. Tránh phụ thuộc ID cố định

Nếu mọi test đều dùng ORD-1, PAY-1 hoặc cùng email, dữ liệu sẽ va chạm. Tạo định danh duy nhất cho từng test hoặc dùng fixture namespace có kiểm soát.

## 9. Cô lập file, queue và dịch vụ ngoài

Các tài nguyên ngoài database cũng cần vòng đời rõ ràng.

### 9.1. Thư mục tạm riêng

~~~java
@TempDir
Path tempDirectory;

@Test
void writesReportToTemporaryDirectory() {
    Path report = tempDirectory.resolve("report.json");
    reportWriter.write(report);
    assertThat(report).exists();
}
~~~

Mỗi test nhận thư mục riêng. Không dùng một đường dẫn output cố định trong repository hoặc thư mục chung của nhiều test.

### 9.2. Queue và message correlation

Message nên có event ID, correlation ID hoặc test-run ID. Consumer test chỉ nhận message thuộc test đang kiểm tra. Dọn queue hoặc tạo destination riêng sau test.

Không xóa toàn bộ topic dùng chung trong teardown nếu test khác vẫn đang chạy.

### 9.3. Mock server và port động

Dùng mock server hoặc embedded server với port được cấp động. Test lấy base URL từ server instance thay vì hard-code localhost:8080.

Đóng server và connection khi test kết thúc. Nếu một test mở server trong static setup, hãy xác định rõ nó được chia sẻ có chủ đích hay có thể gây xung đột.

### 9.4. Sandbox bên ngoài

Khi cần kiểm thử với sandbox thật:

- tạo resource có định danh test-run;
- dùng tài khoản và credential dành riêng cho test;
- kiểm soát rate limit;
- ghi lại resource ID để cleanup;
- tránh dùng dữ liệu khách hàng thật;
- xử lý trường hợp cleanup thất bại;
- không giả định sandbox reset ngay lập tức.

## 10. Chạy song song và race condition giữa các test

Test song song giúp rút ngắn thời gian CI nhưng làm lộ shared state và resource collision.

### 10.1. Race condition trong test

Giả sử hai test cùng cập nhật một đơn hàng:

1. Test A đọc trạng thái PENDING.
2. Test B đọc cùng trạng thái PENDING.
3. A xác nhận đơn.
4. B hủy đơn dựa trên dữ liệu cũ.

Kết quả phụ thuộc thời điểm thực thi. Nếu test không được thiết kế để kiểm tra concurrency, chúng không nên dùng cùng một order ID.

### 10.2. Tách dữ liệu và tài nguyên theo worker

Khi chạy parallel:

- mỗi test có ID riêng;
- mỗi worker có schema hoặc namespace riêng nếu cần;
- file và queue không dùng tên chung;
- port được cấp động;
- fake và mock không chia sẻ mutable state ngoài ý muốn;
- singleton được giữ stateless hoặc reset an toàn.

### 10.3. Đồng bộ hóa chỉ khi kiểm tra concurrency

Nếu mục tiêu là kiểm tra race condition trong ứng dụng, test cần tạo cạnh tranh có chủ đích bằng barrier, latch hoặc coordination primitive. Không dùng sleep tùy ý để hy vọng hai thread chạy cùng lúc.

Ví dụ khái niệm:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Runnable action = () -> {
    ready.countDown();
    await(start);
    service.confirm(orderId);
};

executor.submit(action);
executor.submit(action);
ready.await();
start.countDown();
~~~

Test concurrency cần assertion về invariant và kết quả cạnh tranh. Nó khác với test suite vô tình chia sẻ dữ liệu.

### 10.4. Không giải quyết mọi flaky test bằng tắt parallel

Tắt parallel có thể giảm va chạm tạm thời, nhưng vẫn để lại phụ thuộc thứ tự. Một test vẫn có thể cần test trước để chuẩn bị state.

Chỉ giới hạn parallel khi có lý do tài nguyên hoặc môi trường rõ ràng. Ưu tiên cô lập state và resource để test có thể chạy độc lập.

## 11. Setup và teardown có trách nhiệm

Setup chuẩn bị điều kiện đầu vào; teardown giải phóng tài nguyên. Cả hai cần có phạm vi và thứ tự rõ ràng.

### 11.1. Setup nên tạo trạng thái cần thiết, không dựa vào lịch sử

Setup tốt tạo fixture riêng:

~~~java
@BeforeEach
void setUp() {
    order = orderRepository.save(newPendingOrder());
}
~~~

Setup rủi ro là tìm một record bất kỳ được test trước tạo:

~~~java
@BeforeEach
void setUp() {
    order = orderRepository.findByStatus(PENDING_PAYMENT)
        .get(0);
}
~~~

Test có thể nhận nhầm dữ liệu hoặc phụ thuộc thứ tự.

### 11.2. Teardown phải chạy cả khi test fail

Nếu test tạo tài nguyên ngoài, dùng cơ chế cleanup luôn được gọi:

~~~java
ResourceHandle handle = resourceFactory.create();
try {
    exercise(handle);
} finally {
    handle.close();
}
~~~

Framework lifecycle callback cũng cần bảo đảm cleanup không phụ thuộc assertion thành công.

### 11.3. Không cleanup quá rộng

Teardown chỉ nên xóa dữ liệu do test sở hữu. Không reset toàn bộ database, xóa tất cả queue hoặc clear global cache nếu các test khác có thể đang sử dụng.

### 11.4. Cleanup không được che lỗi chính

Nếu test fail vì assertion và cleanup cũng fail, cần giữ cả hai thông tin. Không nuốt lỗi cleanup hoàn toàn vì resource leak có thể gây lỗi ở test sau.

## 12. Phân biệt test flaky với test không xác định do hợp đồng

Một test có thể cho kết quả khác nhau vì hệ thống có tính bất đồng bộ hoặc eventual consistency. Không phải mọi khác biệt đều là shared-state coupling.

### 12.1. Eventual consistency

Sau khi phát event, read model có thể chưa cập nhật ngay. Test kiểm tra ngay lập tức có thể fail tùy thời điểm.

Thay vì sleep cố định:

~~~java
Thread.sleep(1000);
assertThat(readModel.find(orderId)).isPresent();
~~~

hãy chờ điều kiện với timeout có giới hạn:

~~~java
await()
    .atMost(Duration.ofSeconds(3))
    .untilAsserted(() ->
        assertThat(readModel.find(orderId)).isPresent()
    );
~~~

Chờ điều kiện phản ánh hợp đồng bất đồng bộ. Timeout giúp test không treo vô hạn.

### 12.2. Đồng hồ và độ trễ

Test dựa vào thời gian thật có thể fail khi CI chậm hoặc timezone khác. Inject Clock và cố định thời điểm để kiểm tra quy tắc thời gian. Với integration test thật, dùng timeout hợp lý và điều kiện hoàn tất.

### 12.3. Randomized test

Test ngẫu nhiên cần seed có thể tái hiện. Nếu fail, log seed và input. Không thay seed liên tục cho đến khi pass mà không điều tra.

### 12.4. Test có tính xác suất

Một test tải hoặc kiểm thử thống kê có thể có kết quả theo phân phối. Cần định nghĩa ngưỡng và số mẫu có ý nghĩa. Không dùng test xác suất để kiểm tra logic deterministic mà chưa kiểm soát random và môi trường.

## 13. Công cụ phát hiện order dependency

Các framework và build tool có thể giúp chạy lại, đổi thứ tự hoặc chạy test song song.

### 13.1. JUnit 5

JUnit 5 mặc định không nên được dùng như một cam kết rằng test method sẽ chạy theo thứ tự viết. Có thể bật method order hoặc random order cho mục đích đặc biệt, nhưng nếu test thường cần thứ tự, đó là dấu hiệu cần xem lại thiết kế.

Ví dụ cấu hình random order:

~~~java
@TestMethodOrder(MethodOrderer.Random.class)
class OrderServiceTest {
    // tests should remain independent
}
~~~

Có thể dùng seed cố định để tái hiện một thứ tự cụ thể khi framework hỗ trợ cấu hình tương ứng.

### 13.2. Maven Surefire và Gradle

Build tool có thể chạy test theo class, fork JVM hoặc parallel execution. Cấu hình thực tế phụ thuộc phiên bản và plugin. Khi điều tra:

- ghi lại lệnh và option đã dùng;
- phân biệt method order, class order và fork order;
- xác định test có chạy trong cùng JVM hay process riêng;
- xem log để biết worker hoặc fork nào thực hiện test.

Chạy mỗi test trong JVM riêng có thể che giấu static state giữa test class, nhưng không giải quyết dữ liệu dùng chung trong database, file hoặc sandbox.

### 13.3. Random order và seed

Random order là cách phát hiện phụ thuộc thứ tự, không phải giải pháp. Khi phát hiện fail, lưu seed và tái hiện trước khi sửa.

### 13.4. Rerun flaky tests

Rerun có thể giúp thu thập bằng chứng về tính không ổn định, nhưng không nên biến thành tiêu chuẩn chấp nhận. Một test pass ở lần retry vẫn có thể đang che giấu lỗi thật.

## 14. Phân loại và xử lý mức độ nghiêm trọng

Không phải mọi shared state đều có cùng mức rủi ro. Cần xem phạm vi và khả năng ảnh hưởng.

| Dấu hiệu | Rủi ro | Hướng xử lý |
|---|---|---|
| Fixture immutable được chia sẻ | Thấp | Giữ nếu không có side effect |
| Builder mutable được dùng chung | Trung bình | Tạo builder mới theo test |
| Biến static thay đổi giữa test | Cao | Loại bỏ hoặc reset/cô lập |
| Database record ID cố định | Cao khi parallel | ID riêng, schema riêng hoặc cleanup |
| Queue dùng chung không lọc message | Cao | Destination riêng, correlation ID |
| Test phụ thuộc method trước | Cao | Gộp workflow có chủ đích hoặc tự setup |
| Test phụ thuộc thời gian thật | Trung bình đến cao | Inject Clock, chờ condition |
| Test cần sandbox thật dùng chung account | Tùy mức độ | Namespace, quota và cleanup |

### 14.1. Ưu tiên sửa nguyên nhân gốc

Thứ tự ưu tiên thường là:

1. loại bỏ global mutable state;
2. tạo fixture và resource riêng;
3. inject dependency và clock;
4. thiết lập lifecycle và cleanup;
5. giới hạn shared infrastructure;
6. chỉ giới hạn parallel nếu môi trường thực sự không thể cô lập.

### 14.2. Khi nào trình tự test có chủ đích?

Một số test scenario cần nhiều bước liên tục để kiểm tra một quy trình. Khi đó, giữ các bước trong cùng một test hoặc một scenario runner với state riêng.

Nếu cần kiểm tra migration từ trạng thái A sang B rồi C, hãy mô hình hóa thành một scenario rõ ràng. Không chia thành ba test method có trạng thái dùng chung và phụ thuộc thứ tự ngầm.

## 15. Ví dụ tổng hợp: test đơn hàng bị ảnh hưởng bởi trạng thái dùng chung

Giả sử OrderServiceTest dùng Spring context và một singleton giữ current customer:

~~~java
@Component
public class CurrentCustomer {
    private CustomerId customerId;

    public void set(CustomerId id) {
        customerId = id;
    }

    public CustomerId get() {
        return customerId;
    }
}
~~~

Test A đặt customer A. Test B giả định customer mặc định là B nhưng không thiết lập lại. Khi chạy A trước B, test B đọc A.

### 15.1. Cách phát hiện

- chạy B riêng: pass hoặc fail theo trạng thái context;
- chạy A rồi B: B fail;
- chạy B rồi A: có thể pass;
- chạy song song: kết quả không xác định;
- log currentCustomer trước và sau từng test.

### 15.2. Sửa thiết kế ứng dụng

Thay singleton mutable bằng dependency tường minh:

~~~java
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public List<Order> forCustomer(CustomerId customerId) {
        return orders.findByCustomer(customerId);
    }
}
~~~

CustomerId được truyền từ request hoặc use case. Service không giữ trạng thái người dùng toàn cục.

### 15.3. Sửa test

~~~java
@Test
void returnsOrdersForRequestedCustomer() {
    CustomerId customerA = CustomerId.random();
    CustomerId customerB = CustomerId.random();
    orderRepository.save(orderFor(customerA));
    orderRepository.save(orderFor(customerB));

    List<Order> result = service.forCustomer(customerA);

    assertThat(result)
        .allMatch(order -> order.customerId().equals(customerA));
}
~~~

Test tạo dữ liệu riêng và truyền customer ID tường minh. Nó không phụ thuộc trạng thái được thiết lập bởi test khác.

### 15.4. Kiểm thử song song

Chạy cùng test với customer ID khác nhau và xác nhận không có dữ liệu chéo. Nếu database dùng chung, mỗi test cần ID riêng và query phải giới hạn đúng owner.

## 16. Ví dụ tổng hợp: test queue nhận nhầm message cũ

Giả sử nhiều test dùng cùng queue tên order-events. Test A phát OrderConfirmed nhưng consumer chưa nhận trước khi test kết thúc. Test B bắt đầu và chờ event OrderConfirmed; nó nhận message từ A và pass dù hành vi của B không phát event.

### 16.1. Dấu hiệu

- test B pass khi chạy sau A;
- test B fail khi chạy một mình;
- test B nhận event có order ID không phải của nó;
- kết quả đổi khi consumer concurrency thay đổi.

### 16.2. Cách cô lập

- tạo queue/topic riêng theo test run nếu broker hỗ trợ;
- gắn correlation ID hoặc aggregate ID duy nhất;
- consumer test chỉ chờ message thuộc test;
- cleanup message hoặc destination;
- đợi consumer hoàn tất trước khi kết thúc test.

### 16.3. Assertion đúng

Test cần xác nhận event có correlation ID và aggregate ID tương ứng với command của test. Không chỉ kiểm tra "có một message trong queue".

## 17. Quy trình điều tra test phụ thuộc thứ tự hoặc shared state

Khi test suite không ổn định, thực hiện theo trình tự:

1. **Ghi nhận triệu chứng:** test nào fail, ở môi trường nào, có chạy song song không?
2. **Chạy riêng:** xác định test có tự hoạt động được không.
3. **Chạy lặp:** kiểm tra trạng thái tích tụ hoặc yếu tố thời gian/random.
4. **Đổi thứ tự:** dùng random seed hoặc đảo thứ tự để phát hiện dependency.
5. **So sánh sequential và parallel:** phân biệt order coupling với race/resource collision.
6. **Liệt kê tài nguyên:** static, singleton, DB, cache, file, port, queue, clock và service ngoài.
7. **Tìm test gây tác động:** xác định test trước đã thay đổi gì.
8. **Kiểm tra setup/teardown:** bảo đảm tạo và dọn đúng phạm vi.
9. **Sửa nguyên nhân:** loại bỏ shared mutable state hoặc cấp resource riêng.
10. **Tái hiện seed cũ:** xác nhận lỗi ban đầu đã được xử lý.
11. **Chạy suite nhiều cách:** riêng, suite đầy đủ, random và parallel nếu hỗ trợ.
12. **Theo dõi CI:** bảo đảm không còn flaky test hoặc cleanup leak.

## 18. Checklist review

Trước khi chấp nhận một test hoặc test suite, hãy hỏi:

- [ ] Test có tự tạo đủ điều kiện đầu vào?
- [ ] Test có chạy riêng mà không cần test khác?
- [ ] Test có thể chạy lặp mà không tích tụ state?
- [ ] Fixture mutable có được tạo mới theo test?
- [ ] Có biến static hoặc singleton mutable?
- [ ] Spring context cache có giữ state từ test trước?
- [ ] Database ID, file, port, queue và cache key có bị chia sẻ?
- [ ] Cleanup có chạy cả khi test fail?
- [ ] Cleanup chỉ xóa resource do test sở hữu?
- [ ] Clock, timezone, locale và random seed có được kiểm soát?
- [ ] Test có kết quả ổn định khi đổi thứ tự?
- [ ] Test có thể chạy song song hoặc có giới hạn rõ vì resource?
- [ ] Message được lọc theo event ID/correlation ID?
- [ ] Test bất đồng bộ chờ condition thay vì sleep cố định?
- [ ] Test concurrency dùng synchronization có chủ đích?
- [ ] Có log đủ để tái hiện flaky test mà không lộ secret?

## 19. Ghi nhớ

- Order dependency xảy ra khi test cần test khác chạy trước để chuẩn bị hoặc thay đổi trạng thái.
- Shared state gồm static, singleton, database, cache, file, port, queue, clock, random và dịch vụ bên ngoài.
- Test chạy riêng pass nhưng fail trong suite, đổi thứ tự làm kết quả đổi hoặc chỉ fail khi parallel là các dấu hiệu cần điều tra.
- Trình tự nghiệp vụ hợp lệ nên nằm trong cùng scenario; không chia state dùng chung qua nhiều test method.
- Fixture mutable và tài nguyên bên ngoài cần được tạo riêng, định danh riêng và cleanup đúng phạm vi.
- Inject Clock, random generator và dependency giúp kiểm soát điều kiện kiểm thử.
- Transaction rollback không tự hoàn tác side effect ở thread, queue hoặc hệ thống ngoài.
- Random order và rerun là công cụ phát hiện, không phải cách sửa nguyên nhân.
- Cô lập test giúp phát hiện coupling trong thiết kế và làm kết quả CI đáng tin cậy hơn.

Khi mỗi test sở hữu dữ liệu và tài nguyên của nó, kết quả không còn phụ thuộc vào lịch sử chạy của suite. Các lỗi còn lại dễ tái hiện hơn, và những trạng thái global hoặc ranh giới tài nguyên không rõ trong ứng dụng cũng được nhận diện sớm hơn.
