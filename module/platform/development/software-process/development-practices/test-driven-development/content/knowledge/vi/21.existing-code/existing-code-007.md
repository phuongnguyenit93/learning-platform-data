# Sửa lỗi bằng ca tái hiện thất bại trước khi thay đổi mã

Khi sửa một lỗi trong hệ thống đang vận hành, thay đổi đầu tiên nên làm rõ hành vi sai bằng một ca kiểm thử có thể tái hiện. Nếu bắt đầu sửa mã ngay khi vừa đọc mô tả lỗi, ta có thể vô tình sửa nhầm nguyên nhân, chỉ che triệu chứng hoặc làm hỏng một hành vi khác. Một test hồi quy thất bại giúp biến báo cáo lỗi thành bằng chứng kỹ thuật: với đầu vào cụ thể, hệ thống hiện tại cho kết quả nào và kết quả đúng phải là gì.

Trong Test-Driven Development (TDD), quy trình sửa lỗi vẫn đi theo Red–Green–Refactor. Trước hết, viết một test mô tả lỗi và chạy nó trên mã hiện tại. Test phải đỏ vì hành vi sai đang tồn tại. Tiếp theo, thay đổi mã tối thiểu để test xanh cùng với các test liên quan. Cuối cùng, refactor nếu cần trong khi giữ toàn bộ test đạt. Ca tái hiện được giữ lại như một phần của bộ test hồi quy để ngăn lỗi quay lại.

Bài này hướng dẫn cách điều tra mã có sẵn, tạo ca tái hiện nhỏ và đáng tin cậy, phân biệt lỗi thật với lỗi môi trường, sửa theo từng bước và kiểm tra tác động đến hành vi cũ. Các ví dụ dùng Java và JUnit Jupiter, nhưng quy trình áp dụng được cho nhiều ngôn ngữ và framework.

## 1. Vì sao cần test tái hiện trước khi sửa?

Một báo cáo lỗi thường mô tả triệu chứng từ góc nhìn người dùng: “số lượng tồn kho tăng sau khi đặt hàng”, “trang thứ hai thiếu một bản ghi”, “người dùng đã hủy vẫn nhận thông báo”, hoặc “đơn hàng bị tính sai tổng tiền”. Triệu chứng chưa chắc chỉ ra nguyên nhân. Lỗi có thể nằm ở điều kiện biên, chuyển đổi dữ liệu, thứ tự gọi, trạng thái dùng chung, xử lý đồng thời hoặc cấu hình môi trường.

Test tái hiện giúp xác định ba điều:

1. **Điều kiện gây lỗi:** dữ liệu, trạng thái ban đầu và chuỗi thao tác cụ thể.
2. **Hành vi hiện tại:** kết quả thực tế của mã trước khi sửa.
3. **Hành vi mong đợi:** kết quả đúng theo yêu cầu hoặc hợp đồng đã thống nhất.

Nếu chưa thể tạo một test thất bại ổn định, nguyên nhân có thể chưa được hiểu đủ. Sửa mã khi đó dễ dựa trên phỏng đoán.

Một ca tái hiện tốt có các đặc điểm:

- Thất bại trên phiên bản mã đang có lỗi.
- Đạt sau khi áp dụng bản sửa đúng.
- Chỉ cần dữ liệu và thao tác tối thiểu để làm lộ lỗi.
- Kiểm tra kết quả quan sát được, không phụ thuộc chi tiết triển khai không liên quan.
- Có thể chạy lại với cùng kết quả.
- Không cần dịch vụ ngoài hoặc dữ liệu thủ công nếu có thể thay thế bằng fixture/test double.
- Có tên thể hiện điều kiện và hành vi bị lỗi.

Test này là tài sản lâu dài. Khi lỗi quay lại do một thay đổi khác, CI có thể phát hiện trước khi bản phát hành đến người dùng.

## 2. Đọc báo cáo lỗi và làm rõ điều kiện tái hiện

Trước khi mở IDE và sửa code, hãy làm rõ báo cáo. Một ticket hữu ích thường chứa:

- Phiên bản ứng dụng, commit hoặc build có lỗi.
- Môi trường xảy ra lỗi: local, staging, production, hệ điều hành hoặc database engine.
- Vai trò người dùng và quyền truy cập liên quan.
- Dữ liệu đầu vào hoặc trạng thái bản ghi.
- Các bước thao tác theo đúng thứ tự.
- Kết quả thực tế.
- Kết quả mong đợi.
- Tần suất: luôn xảy ra, thỉnh thoảng hay chỉ khi có tải.
- Log, trace ID hoặc thông báo lỗi có liên quan.

Nếu ticket chỉ ghi “đôi lúc không lưu được”, cần bổ sung thông tin trước khi kết luận. Có thể hỏi người báo lỗi về thời điểm, dữ liệu và thao tác gần nhất. Nếu không thể lấy dữ liệu production vì lý do riêng tư, hãy tạo dữ liệu tổng hợp có cùng cấu trúc và điều kiện gây lỗi.

Không sao chép dữ liệu nhạy cảm của khách hàng vào test fixture. Hãy thay ID, email, token và nội dung riêng tư bằng giá trị giả nhưng giữ nguyên đặc tính kỹ thuật cần thiết như độ dài, định dạng hoặc quan hệ.

## 3. Tái hiện bằng thao tác thủ công trước khi tự động hóa

Trong một số trường hợp, cần xác nhận lỗi bằng thao tác thủ công hoặc một script chẩn đoán nhỏ. Điều này hữu ích khi lỗi liên quan đến giao diện, tích hợp, cấu hình hoặc chuỗi thao tác phức tạp.

Quy trình gợi ý:

1. Dùng đúng phiên bản hoặc commit được báo cáo.
2. Chuẩn bị dữ liệu tối thiểu theo ticket.
3. Thực hiện từng bước theo đúng thứ tự.
4. Ghi lại kết quả thực tế và thời điểm quan sát.
5. Lặp lại để biết lỗi có ổn định không.
6. Thu hẹp dữ liệu hoặc số bước đến mức nhỏ nhất.
7. Chuyển điều kiện đã xác nhận thành test tự động.

Thao tác thủ công chỉ giúp khám phá và xác nhận bối cảnh. Nếu lỗi có thể được kiểm tra ở tầng unit hoặc component, hãy tự động hóa để mọi lần sửa sau đều có thể xác minh.

Với lỗi hiếm hoặc phụ thuộc thời điểm, ghi lại seed random, request ID, version dữ liệu và các điều kiện đồng thời cần thiết. Những thông tin này giúp tạo lại đúng tình huống thay vì thử ngẫu nhiên.

## 4. Xác định tầng kiểm thử phù hợp

Không phải mọi lỗi đều nên được tái hiện bằng một test end-to-end. Chọn tầng thấp nhất có thể quan sát đúng hợp đồng bị vi phạm.

| Tầng test | Khi nào phù hợp | Ví dụ |
|---|---|---|
| Unit test | Quy tắc nằm trong một hàm hoặc đối tượng | Số lượng âm làm tăng tồn kho |
| Component test | Nhiều lớp trong một thành phần phối hợp sai | Service ánh xạ sai trạng thái repository |
| Integration test | Lỗi nằm ở database, broker, HTTP adapter hoặc ORM | Unique constraint không được tạo |
| Contract test | Hai hệ thống hiểu khác nhau về schema hoặc giao thức | Consumer đọc sai field của event |
| End-to-end test | Chỉ luồng xuyên hệ thống mới làm lộ lỗi | Checkout qua UI và nhiều service |

Nếu có thể tái hiện lỗi trong unit test, test đó thường nhanh và dễ chẩn đoán hơn một test toàn luồng. Nhưng đừng ép lỗi tích hợp vào unit test giả lập nếu nguyên nhân thực sự nằm ở database hoặc broker. Test double không thể chứng minh một constraint thật đang tồn tại.

Có thể giữ một test ở tầng rộng để bảo vệ luồng quan trọng, đồng thời tạo test nhỏ hơn để xác định nguyên nhân. Mỗi test nên có mục đích riêng.

## 5. Ví dụ: lỗi số lượng âm làm tăng tồn kho

Giả sử một hệ thống quản lý kho có lớp Inventory. Khi giữ hàng, số lượng yêu cầu phải lớn hơn 0 và không vượt quá số lượng khả dụng. Ticket báo rằng một yêu cầu có quantity âm khiến số lượng tồn kho tăng lên.

Implementation cũ:

~~~java
public final class Inventory {

    private int available;

    public Inventory(int available) {
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity > available) {
            throw new InsufficientStockException();
        }

        available -= quantity;
    }

    public int available() {
        return available;
    }
}
~~~

Nếu available là 10 và quantity là -3, điều kiện quantity > available là false. Phép trừ 10 - (-3) làm tồn kho thành 13. Đây là lỗi do thiếu kiểm tra biên dưới.

Trước khi sửa implementation, viết test mô tả hợp đồng:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InventoryTest {

    @Test
    void rejectsNegativeReservationQuantity() {
        Inventory inventory = new Inventory(10);

        assertThrows(
            IllegalArgumentException.class,
            () -> inventory.reserve(-3)
        );

        assertEquals(10, inventory.available());
    }
}
~~~

Chạy test trên mã cũ. Test phải đỏ vì phương thức không ném ngoại lệ và số lượng tồn kho đã thay đổi. Nếu test chỉ kiểm tra ngoại lệ nhưng không kiểm tra số lượng, nó có thể bỏ sót trường hợp implementation thay đổi trạng thái rồi mới ném lỗi.

Sau khi xác nhận test đỏ vì đúng nguyên nhân, sửa tối thiểu:

~~~java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    if (quantity > available) {
        throw new InsufficientStockException();
    }

    available -= quantity;
}
~~~

Chạy lại test tái hiện và các test liên quan. Test mới phải xanh; các test giữ hàng hợp lệ và từ chối khi thiếu hàng vẫn phải đạt.

Đây là một ví dụ đơn giản, nhưng quy tắc quan trọng giống với lỗi production phức tạp: test phải thể hiện đúng điều kiện gây lỗi và hậu điều kiện cần được bảo vệ.

## 6. Kiểm tra cả biên hợp lệ và các hành vi lân cận

Một test tái hiện chỉ chứng minh một trường hợp lỗi. Sau khi xác định nguyên nhân, hãy kiểm tra các giá trị lân cận để tránh bản sửa quá rộng.

Với ví dụ số lượng:

- quantity = -1: phải bị từ chối.
- quantity = 0: phải bị từ chối nếu nghiệp vụ yêu cầu số lượng dương.
- quantity = 1: phải giữ thành công khi còn hàng.
- quantity = available: phải giữ thành công nếu cho phép dùng hết tồn kho.
- quantity = available + 1: phải bị từ chối.
- available = 0: mọi quantity dương đều bị từ chối.

Có thể dùng parameterized test:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(ints = {-10, -1, 0})
void rejectsNonPositiveQuantity(int quantity) {
    Inventory inventory = new Inventory(10);

    assertThrows(
        IllegalArgumentException.class,
        () -> inventory.reserve(quantity)
    );

    assertEquals(10, inventory.available());
}
~~~

Và kiểm tra biên dương:

~~~java
@Test
void canReserveExactlyAllAvailableUnits() {
    Inventory inventory = new Inventory(10);

    inventory.reserve(10);

    assertEquals(0, inventory.available());
}
~~~

Đừng thêm mọi hoán vị có thể có chỉ vì dùng parameterized test. Chọn các lớp tương đương và giá trị biên có thể làm thay đổi nhánh logic.

## 7. Đảm bảo test đỏ vì lỗi cần sửa

Một test đỏ chưa chắc chứng minh bug đã được tái hiện. Test có thể thất bại vì:

- Fixture thiếu dữ liệu hoặc tạo sai trạng thái.
- Mock được cấu hình sai.
- Môi trường database hoặc broker chưa sẵn sàng.
- Test không compile do API chưa đúng.
- Assertion kiểm tra nhầm đơn vị hoặc định dạng.
- Một test khác làm thay đổi global state.
- Timeout quá ngắn hoặc race condition không được đồng bộ.

Khi test đỏ, đọc lỗi và xác minh nguyên nhân. Có thể tạm thời thay đổi implementation trong một nhánh thử nghiệm hoặc chạy test với một đầu vào đối chứng để chứng minh assertion phân biệt được hành vi đúng và sai. Sau đó khôi phục mã trước khi tiến hành bản sửa thực tế nếu cần.

Một quy trình kiểm tra test đỏ:

1. Chạy riêng test mới.
2. Xác nhận test compile và chạy đến assertion mong đợi.
3. Đọc actual và expected.
4. Kiểm tra test thất bại vì hành vi sai, không phải lỗi setup.
5. Chạy lại test để xác nhận thất bại ổn định.
6. Chạy test trên đúng phiên bản mã trước sửa.
7. Ghi nhận điều kiện tái hiện trong tên hoặc phần mô tả test.

Không chấp nhận một test chỉ “đỏ” vì NullPointerException trong setup nếu ticket yêu cầu kiểm tra một kết quả nghiệp vụ khác.

## 8. Giữ ca tái hiện nhỏ và tập trung

Khi bug được báo cáo trong một luồng dài, test đầu tiên thường có thể chứa nhiều bước. Sau khi tái hiện thành công, hãy thu nhỏ nó:

- Loại bỏ dữ liệu không liên quan.
- Thay service bên ngoài bằng fake hoặc stub nếu ranh giới đó không phải nguyên nhân.
- Giảm số lượng thao tác.
- Dùng giá trị cụ thể làm lộ điều kiện biên.
- Chỉ giữ assertion liên quan đến hợp đồng bị vi phạm.
- Tạo helper cho fixture nếu setup dài, nhưng không che giấu đầu vào quan trọng.

Một test nhỏ giúp người đọc hiểu bug trong vài giây. Tuy nhiên, đừng làm nhỏ đến mức bỏ mất điều kiện thực sự gây lỗi. Nếu bug chỉ xảy ra khi hai request đồng thời, test tuần tự không phải ca tái hiện hợp lệ.

Ví dụ, lỗi số lượng âm không cần khởi tạo Spring context, database và HTTP server. Một unit test cho Inventory là đủ. Nếu bug là migration thiếu foreign key, unit test cho entity không đủ; cần test trên database đã chạy migration.

## 9. Điều tra nguyên nhân gốc trước khi sửa

Sau khi có test đỏ ổn định, lần theo đường đi của dữ liệu và điều kiện. Một số kỹ thuật hữu ích:

- Đặt breakpoint tại nơi nhận input và nơi cập nhật trạng thái.
- Theo dõi giá trị trước và sau mỗi phép biến đổi.
- Tìm tất cả nơi gọi phương thức liên quan.
- Kiểm tra các điều kiện biên và nhánh lỗi.
- Kiểm tra thứ tự gọi và tác động phụ.
- Xem lịch sử thay đổi gần thời điểm lỗi xuất hiện nếu có.
- Kiểm tra hợp đồng giữa các lớp và hệ thống.

Không nên chỉ sửa tại nơi triệu chứng xuất hiện nếu nguyên nhân nằm ở lớp trước đó. Ví dụ, nếu API chuyển quantity âm thành một giá trị dương sai, việc thêm guard ở UI không bảo vệ các đường gọi khác. Quy tắc phải được đặt ở nơi sở hữu invariant, có thể bổ sung validation ở biên để phản hồi sớm.

Một số câu hỏi giúp tránh sửa triệu chứng:

1. Giá trị sai được tạo ra ở đâu?
2. Thành phần nào có trách nhiệm bảo vệ invariant?
3. Có nhiều đường đi có thể gọi cùng hành vi không?
4. Bản sửa có làm thay đổi hợp đồng công khai không?
5. Có dữ liệu đã lưu cần migration hoặc cleanup không?
6. Có tác động phụ nào đã xảy ra trước khi lỗi được phát hiện không?

## 10. Sửa tối thiểu trước, refactor sau

Khi test tái hiện đã đỏ và nguyên nhân đã rõ, hãy sửa phần nhỏ nhất có thể để đáp ứng hợp đồng.

Một bản sửa tốt thường:

- Chặn điều kiện lỗi ngay tại nơi có đủ thông tin.
- Giữ nguyên hành vi hợp lệ hiện có.
- Không thay đổi API không liên quan.
- Không trộn nhiều refactor vào cùng một thay đổi.
- Có thông báo lỗi hoặc kết quả từ chối nhất quán.
- Có test cho cả lỗi và các trường hợp hợp lệ gần nó.

Nếu code cũ khó sửa vì phụ thuộc chặt, có thể cần refactor để tạo seam kiểm thử. Khi đó, hãy làm thay đổi cấu trúc nhỏ, giữ hành vi quan sát được và kiểm tra bằng characterization test trước khi thay đổi logic bug. Tránh viết lại toàn bộ module trong cùng một lần sửa lỗi nếu chưa có bằng chứng cần thiết.

Sau khi test tái hiện xanh, mới thực hiện refactor có giá trị. Chạy lại test sau mỗi bước để xác nhận hành vi không đổi.

## 11. Dùng characterization test khi hành vi cũ chưa được mô tả

Trong mã legacy, đôi khi không có đặc tả đầy đủ. Trước khi thay đổi, có thể cần viết characterization test để ghi lại hành vi hiện tại. Test này giúp phân biệt hành vi có chủ đích với hành vi vô tình.

Ví dụ, một hàm tính phí vận chuyển có nhiều quy tắc cũ. Trước khi refactor, tạo test cho các ví dụ đang được hệ thống sử dụng và đối chiếu với nghiệp vụ. Không tự động xem mọi hành vi hiện tại là đúng: characterization test chỉ ghi nhận thực tế, còn test hồi quy cho bug phải ghi nhận hành vi mong đợi đã được xác nhận.

Hai loại test có mục đích khác nhau:

| Loại test | Điều ghi nhận | Dùng khi |
|---|---|---|
| Characterization test | Hành vi hiện tại của mã cũ | Đặc tả thiếu, cần refactor an toàn |
| Regression test cho bug | Hành vi đúng cần được duy trì | Đã xác định một lỗi và expected behavior |
| Acceptance test | Hành vi được thống nhất ở góc nhìn nghiệp vụ | Cần xác nhận luồng người dùng hoặc tiêu chí chấp nhận |

Nếu characterization test ghi lại chính lỗi, đừng giữ nó như expected behavior. Hãy cập nhật hoặc thay bằng test hồi quy thể hiện quy tắc đã được xác nhận.

## 12. Khi lỗi không ổn định hoặc chỉ xảy ra thỉnh thoảng

Flaky bug khó tái hiện vì phụ thuộc vào thời gian, thread, thứ tự dữ liệu hoặc môi trường. Đừng vội thêm retry vào test cho đến khi xanh. Trước hết, hãy xác định điều kiện tạo ra tính không ổn định.

Một số cách tiếp cận:

- Ghi lại seed random để tái lập dữ liệu.
- Dùng barrier/latch để kiểm soát thứ tự thread.
- Dùng Clock cố định để kiểm tra ranh giới thời gian.
- Dùng Future có thể hoàn tất thủ công để kiểm tra callback.
- Tạo dữ liệu độc lập cho mỗi test.
- Dùng request ID hoặc correlation ID để nối log.
- Cô lập database schema hoặc queue theo test run.
- Giữ lại trace hoặc log tối thiểu từ lần lỗi.

Nếu lỗi chỉ xảy ra dưới tải, có thể cần test stress hoặc integration test chuyên biệt. Tuy nhiên, hãy tạo một test nhỏ cho invariant bị vi phạm nếu có thể. Ví dụ, thay vì chạy hàng nghìn request ngẫu nhiên, tạo hai worker cùng đọc version cũ rồi đồng bộ để thử ghi đồng thời.

Không nên khẳng định bug đã được sửa chỉ vì test chạy lặp nhiều lần không thấy lỗi. Test cần kiểm tra điều kiện gây lỗi và kết quả mong đợi một cách rõ ràng.

## 13. Sửa lỗi trong hệ thống bất đồng bộ

Với callback, message queue hoặc tác vụ nền, test tái hiện cần kiểm soát thứ tự và thời điểm hoàn tất.

Ví dụ, nếu phản hồi cũ ghi đè kết quả mới:

1. Tạo hai yêu cầu A và B.
2. Hoàn tất B trước.
3. Xác minh state hiển thị kết quả B.
4. Hoàn tất A sau.
5. Xác minh state vẫn là kết quả B.

Dùng CompletableFuture chưa hoàn tất hoặc fake gateway để test chủ động gọi complete theo thứ tự mong muốn. Tránh Thread.sleep vì thời gian chờ không xác định được thứ tự callback.

Với message consumer, test có thể gửi cùng event ID hai lần và xác minh tác động nghiệp vụ chỉ xảy ra một lần. Nếu cần kiểm tra transaction, broker acknowledgement hoặc redelivery thật, bổ sung integration test ở tầng hạ tầng.

## 14. Kiểm tra tác động phụ và trạng thái sau khi lỗi

Một bản sửa có thể làm test chính xanh nhưng vẫn để lại dữ liệu hoặc tác động phụ sai. Khi test hành vi thất bại, hãy kiểm tra các hậu điều kiện có liên quan:

- Trạng thái aggregate có giữ nguyên khi lệnh bị từ chối không?
- Database có rollback bản ghi dở dang không?
- Có phát event hoặc gửi email trước khi validation thất bại không?
- Retry có tạo bản ghi hoặc giao dịch trùng không?
- Cache có bị cập nhật bằng dữ liệu không hợp lệ không?
- Tài nguyên như file, stream, lock hoặc connection có được đóng không?

Không cần kiểm tra mọi tác động phụ trong một test. Tách theo hợp đồng để mỗi test chỉ bảo vệ một nhóm hậu điều kiện rõ ràng.

Nếu một thao tác bên ngoài không thể rollback, chẳng hạn đã gửi email hoặc gọi cổng thanh toán, cần thiết kế idempotency hoặc quy trình bù trừ. Test hồi quy nên xác minh chính cơ chế bảo vệ đó.

## 15. Không làm test phụ thuộc vào chi tiết triển khai

Test tái hiện cần đủ cụ thể để chứng minh bug nhưng không nên khóa những chi tiết không thuộc hợp đồng. Ưu tiên kiểm tra:

- Kết quả trả về.
- Trạng thái có thể quan sát.
- Dữ liệu được lưu.
- Sự kiện hoặc lời gọi bên ngoài thuộc hợp đồng.
- Thông báo hoặc mã lỗi ổn định mà caller cần dựa vào.

Tránh kiểm tra:

- Phương thức private được gọi bao nhiêu lần.
- Thứ tự helper nội bộ không ảnh hưởng kết quả.
- Tên biến hoặc cấu trúc collection nội bộ.
- Chuỗi thông báo database phụ thuộc engine nếu không phải API công khai.
- Implementation cụ thể khi có nhiều cách tương đương.

Nếu bug chính là thứ tự tương tác, ví dụ không được gửi thanh toán trước khi kho xác nhận, thì verify thứ tự đó là hợp đồng và có thể kiểm tra. Điều quan trọng là test bảo vệ hành vi cần thiết, không phải mọi bước nội bộ.

## 16. Chạy bộ test phù hợp sau bản sửa

Sau khi test tái hiện xanh, không dừng lại ở đó. Hãy chạy các test có khả năng bị ảnh hưởng:

1. Test mới tái hiện lỗi.
2. Test của lớp hoặc module liên quan.
3. Test cho các trường hợp biên lân cận.
4. Integration test nếu bản sửa liên quan đến database, broker hoặc API.
5. Toàn bộ suite phù hợp với phạm vi thay đổi.

Nếu test khác thất bại, phân loại nguyên nhân trước khi sửa tiếp. Có thể bản sửa làm lộ một giả định sai trong test cũ, hoặc đã thay đổi hành vi hợp lệ. Không xóa hoặc nới assertion chỉ để làm suite xanh nếu chưa xác minh expected behavior.

Khi test suite lớn, chạy nhóm test liên quan trước để nhận phản hồi nhanh, sau đó chạy rộng hơn theo quy trình dự án. Ghi lại lệnh chạy và kết quả để reviewer có thể xác minh.

## 17. Ví dụ: test hồi quy cho phân trang bị thiếu bản ghi cuối

Giả sử API phân trang dùng offset và limit. Ticket báo rằng khi tổng số bản ghi chia hết cho page size, trang cuối bị trả thiếu hoặc không xuất hiện. Một implementation lỗi có thể tính số trang bằng phép chia nguyên:

~~~java
int pageCount = totalItems / pageSize;
~~~

Với 20 bản ghi và pageSize là 10, phép chia cho 2. Điều này có vẻ đúng nếu đếm số trang từ 1, nhưng với 21 bản ghi kết quả vẫn là 2 thay vì 3. Cần test cho trường hợp chia dư:

~~~java
@Test
void includesPartialLastPage() {
    int totalItems = 21;
    int pageSize = 10;

    int pageCount = Pagination.pageCount(totalItems, pageSize);

    assertEquals(3, pageCount);
}
~~~

Test đỏ trên implementation cũ. Bản sửa có thể dùng phép làm tròn lên:

~~~java
static int pageCount(int totalItems, int pageSize) {
    if (totalItems < 0) {
        throw new IllegalArgumentException("totalItems must be non-negative");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize must be positive");
    }

    return (totalItems + pageSize - 1) / pageSize;
}
~~~

Cần bổ sung test cho 0 bản ghi, số lượng chia hết, số lượng nhỏ hơn page size và pageSize không hợp lệ. Với số nguyên có thể gần giới hạn kiểu dữ liệu, công thức cộng pageSize - 1 có nguy cơ overflow; có thể dùng cách tính tránh cộng tràn:

~~~java
static int pageCount(int totalItems, int pageSize) {
    if (totalItems < 0 || pageSize <= 0) {
        throw new IllegalArgumentException();
    }

    return totalItems == 0
        ? 0
        : 1 + (totalItems - 1) / pageSize;
}
~~~

Ví dụ này cho thấy test tái hiện không chỉ bảo vệ đầu vào đã báo lỗi mà còn giúp phát hiện các trường hợp biên liên quan.

## 18. Viết commit và mô tả thay đổi để reviewer hiểu được

Một thay đổi sửa lỗi nên giải thích:

- Triệu chứng hoặc điều kiện gây lỗi.
- Test mới tái hiện điều gì.
- Nguyên nhân gốc.
- Bản sửa thay đổi hành vi ra sao.
- Các test đã chạy và kết quả.

Ví dụ thông điệp commit:

~~~text
Fix inventory reservation for non-positive quantities

Reject zero and negative reservation quantities before changing
available stock. Add regression tests for invalid quantities and
preserve the existing insufficient-stock behavior.
~~~

Nếu dự án dùng pull request template, điền phần mô tả theo mẫu của nhóm. Không cần kể lại toàn bộ quá trình điều tra; tập trung vào bằng chứng giúp reviewer đánh giá bản sửa.

## 19. Những sai lầm thường gặp

**Sửa code trước rồi mới viết test.** Test có thể vô tình mô tả implementation mới thay vì chứng minh lỗi cũ. Hãy viết và chạy ca tái hiện trên phiên bản trước sửa.

**Chấp nhận bất kỳ lý do thất bại nào là Red.** Compile error, fixture lỗi hoặc database không khởi động không chứng minh bug. Xác minh test thất bại vì expected và actual khác nhau.

**Viết test quá rộng.** Test end-to-end dài có thể khó chẩn đoán. Chọn tầng thấp nhất có thể chứng minh hợp đồng bị vi phạm.

**Chỉ kiểm tra ngoại lệ.** Mã có thể thay đổi trạng thái trước khi ném lỗi. Kiểm tra cả hậu điều kiện liên quan.

**Dùng dữ liệu production nhạy cảm.** Fixture có thể rò rỉ thông tin. Tạo dữ liệu tổng hợp giữ lại đặc tính kỹ thuật cần thiết.

**Sửa nhiều vấn đề cùng lúc.** Reviewer khó biết test nào bảo vệ thay đổi nào. Tập trung vào nguyên nhân đã xác nhận và tách refactor độc lập khi có thể.

**Xóa test sau khi bug được sửa.** Lỗi có thể quay lại mà không được phát hiện. Giữ regression test trong suite.

**Thêm retry để che flaky test.** Retry có thể làm lỗi biến mất tạm thời mà không xử lý race hoặc trạng thái dùng chung. Tìm điều kiện gây lỗi và đồng bộ test đúng cách.

**Chỉ chạy test mới.** Bản sửa có thể phá hành vi lân cận. Chạy các test liên quan và suite phù hợp.

**Đổi expected để test xanh.** Nếu expected không dựa trên hợp đồng nghiệp vụ, test không còn bảo vệ bug. Xác minh yêu cầu với nguồn có thẩm quyền trước khi thay assertion.

## 20. Quy trình TDD sửa lỗi từ đầu đến cuối

Có thể áp dụng chu trình sau cho mỗi bug:

1. **Làm rõ báo cáo.** Ghi phiên bản, môi trường, đầu vào, bước tái hiện, actual và expected.
2. **Xác nhận lỗi trên mã hiện tại.** Dùng thao tác thủ công hoặc test chẩn đoán có kiểm soát.
3. **Chọn tầng test.** Unit, component, integration, contract hoặc end-to-end theo ranh giới bị lỗi.
4. **Viết ca tái hiện tối thiểu.** Giữ dữ liệu và thao tác cần thiết để làm lộ lỗi.
5. **Chạy test và xác minh Red.** Test phải compile, chạy đến assertion và thất bại vì hành vi sai.
6. **Điều tra nguyên nhân gốc.** Theo dõi dữ liệu, điều kiện, thứ tự và các tác động phụ.
7. **Sửa tối thiểu.** Thay đổi nơi sở hữu invariant và giữ hành vi hợp lệ.
8. **Chạy lại test mới.** Xác nhận Green.
9. **Chạy test lân cận và test hồi quy.** Kiểm tra biên, trạng thái và tích hợp liên quan.
10. **Refactor có kiểm soát.** Chỉ cải thiện cấu trúc khi có giá trị và chạy lại test sau mỗi bước.
11. **Giữ test trong suite.** Đặt tên rõ, không phụ thuộc dữ liệu hoặc thứ tự chạy.
12. **Báo cáo bằng chứng.** Nêu nguyên nhân, thay đổi và các kiểm tra đã chạy.

~~~mermaid
flowchart TD
    A["Báo cáo lỗi"] --> B["Làm rõ điều kiện và expected"]
    B --> C["Tái hiện trên mã hiện tại"]
    C --> D["Viết regression test tối thiểu"]
    D --> E["Chạy test: Red vì đúng lỗi"]
    E --> F["Điều tra nguyên nhân gốc"]
    F --> G["Sửa mã tối thiểu"]
    G --> H["Chạy test: Green"]
    H --> I["Chạy test lân cận và tích hợp"]
    I --> J["Refactor khi cần"]
    J --> K["Chạy lại và giữ test hồi quy"]
    K --> L["Ghi bằng chứng cho reviewer"]
~~~

## 21. Checklist ca tái hiện và sửa lỗi

Trước khi hoàn thành bản sửa, hãy kiểm tra:

- [ ] Báo cáo lỗi có phiên bản, môi trường và điều kiện đủ rõ.
- [ ] Actual và expected đã được xác nhận.
- [ ] Dữ liệu nhạy cảm đã được thay bằng fixture tổng hợp.
- [ ] Test được viết trên mã trước khi sửa.
- [ ] Test đỏ vì assertion phát hiện đúng hành vi sai.
- [ ] Test có thể chạy lại ổn định.
- [ ] Tầng test phù hợp với ranh giới gây lỗi.
- [ ] Ca tái hiện đủ nhỏ nhưng không bỏ mất điều kiện quan trọng.
- [ ] Nguyên nhân gốc đã được xác định.
- [ ] Bản sửa đặt tại thành phần sở hữu quy tắc.
- [ ] Test kiểm tra cả kết quả và hậu điều kiện liên quan.
- [ ] Các trường hợp biên lân cận được bảo vệ.
- [ ] Test mới xanh sau bản sửa.
- [ ] Test liên quan và integration test cần thiết đều đạt.
- [ ] Regression test được giữ lại trong suite.
- [ ] Không thêm retry hoặc reset chỉ để che lỗi không ổn định.
- [ ] Thay đổi và bằng chứng được mô tả rõ cho reviewer.

Sửa lỗi theo TDD bắt đầu bằng một ca tái hiện thất bại có thể giải thích được. Hãy biến báo cáo thành đầu vào và expected cụ thể, chạy test trên mã đang lỗi, rồi chỉ sửa khi đã xác nhận Red đến từ đúng hành vi cần thay đổi. Sau khi Green, kiểm tra các trường hợp lân cận, giữ test hồi quy và refactor có kiểm soát. Cách làm này biến mỗi bug đã xử lý thành một quy tắc được bảo vệ lâu dài trong bộ kiểm thử.

