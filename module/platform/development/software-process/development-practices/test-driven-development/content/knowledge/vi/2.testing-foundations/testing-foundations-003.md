# Thời điểm viết kiểm thử khác với cấp độ kiểm thử như thế nào

Trong phát triển phần mềm, **thời điểm viết kiểm thử** và **cấp độ kiểm thử** là hai cách phân loại khác nhau. Một khái niệm cho biết kiểm thử được tạo ra vào lúc nào so với việc triển khai mã; khái niệm còn lại cho biết kiểm thử bao phủ phần nào của hệ thống. Phân biệt được hai trục này giúp nhóm chọn cách làm phù hợp, áp dụng Test-Driven Development (TDD) có chủ đích và tổ chức bộ kiểm thử dễ bảo trì.

## 1. Hai câu hỏi khác nhau

- **Thời điểm viết kiểm thử:** Kiểm thử được viết trước, trong quá trình hay sau khi viết mã triển khai?
- **Cấp độ kiểm thử:** Kiểm thử đang xác minh một đơn vị nhỏ, sự phối hợp giữa các thành phần, toàn bộ hệ thống hay mức đáp ứng yêu cầu nghiệp vụ?

Hai câu hỏi độc lập với nhau. Một kiểm thử đơn vị có thể được viết trước mã theo TDD hoặc được bổ sung sau khi tính năng đã hoạt động. Tương tự, kiểm thử tích hợp hay kiểm thử chấp nhận cũng có thể được thiết kế trước khi triển khai. Không thể suy ra thời điểm viết kiểm thử chỉ từ tên cấp độ của nó.

Ngoài ra, cần phân biệt **thời điểm viết** với **thời điểm chạy**. Một kiểm thử được viết trước mã có thể được chạy liên tục trong lúc phát triển, khi tạo pull request hoặc trong pipeline CI. Việc một kiểm thử chạy ở bước nào của pipeline không tự nói lên nó được viết trước hay sau mã.

## 2. Phân loại theo thời điểm viết kiểm thử

### 2.1. Viết kiểm thử trước mã (test-first)

Nhóm xác định hành vi mong đợi, viết một kiểm thử thể hiện hành vi đó rồi chạy kiểm thử để xác nhận rằng nó thất bại vì chức năng chưa được triển khai. Sau đó nhóm viết lượng mã tối thiểu để kiểm thử thành công và cải thiện thiết kế trong khi vẫn giữ bộ kiểm thử ở trạng thái đạt.

Đây là nhịp làm việc đặc trưng của TDD:

1. **Red:** Viết một kiểm thử nhỏ cho hành vi cần có và quan sát kiểm thử thất bại.
2. **Green:** Viết lượng mã tối thiểu để kiểm thử chuyển sang thành công.
3. **Refactor:** Cải thiện cấu trúc mã, loại bỏ trùng lặp và làm rõ tên gọi; chạy lại kiểm thử để bảo đảm hành vi vẫn đúng.

Ví dụ, trước khi triển khai quy tắc từ chối đơn hàng không có sản phẩm, lập trình viên viết kiểm thử xác nhận `OrderService` ném lỗi khi nhận đơn hàng rỗng. Kiểm thử ban đầu thất bại vì hành vi chưa tồn tại. Sau khi thêm điều kiện kiểm tra, kiểm thử đạt. Tiếp đó, lập trình viên có thể đổi tên phương thức hoặc tách quy tắc xác thực mà không làm thay đổi kết quả mong đợi.

TDD tạo phản hồi sớm về hành vi và giúp thiết kế mã theo nhu cầu sử dụng. Tuy nhiên, kiểm thử chỉ có giá trị khi nó mô tả đúng yêu cầu. Một kiểm thử viết trước nhưng khẳng định sai quy tắc nghiệp vụ vẫn có thể dẫn đến một triển khai sai.

### 2.2. Viết kiểm thử cùng quá trình triển khai

Trong cách làm lặp, lập trình viên phát triển một lát chức năng nhỏ rồi bổ sung hoặc điều chỉnh kiểm thử ngay trong cùng vòng công việc. Mã và kiểm thử được cập nhật sát nhau, nhưng không nhất thiết mọi thay đổi đều bắt đầu bằng một kiểm thử thất bại.

Cách làm này có thể phù hợp khi đang khám phá một API chưa rõ, xử lý mã cũ hoặc cần thử nghiệm nhanh một hướng triển khai. Nhóm vẫn nên đưa hành vi quan trọng vào kiểm thử tự động trước khi hoàn tất thay đổi. Nếu muốn áp dụng đúng TDD, mỗi vòng nhỏ cần bắt đầu bằng kiểm thử thất bại có chủ đích.

### 2.3. Viết kiểm thử sau mã (test-after)

Nhóm triển khai chức năng trước rồi mới viết kiểm thử để xác nhận hành vi. Cách này thường xuất hiện khi bổ sung kiểm thử hồi quy cho hệ thống cũ, kiểm tra một lỗi đã được sửa hoặc tăng độ bao phủ cho mã chưa có kiểm thử.

Ví dụ, một hệ thống đang tính phí vận chuyển nhưng chưa có kiểm thử tự động. Nhóm có thể ghi nhận kết quả hiện tại cho các trường hợp hợp lệ, bổ sung kiểm thử cho mức phí tối thiểu và đơn hàng vượt ngưỡng miễn phí, sau đó mới tái cấu trúc phần tính phí. Với mã cũ, các kiểm thử mô tả hành vi đang tồn tại còn giúp phát hiện thay đổi ngoài dự kiến.

Viết kiểm thử sau vẫn hữu ích, nhưng có một rủi ro: người viết dễ vô tình lặp lại giả định trong mã hiện tại thay vì kiểm chứng yêu cầu độc lập. Vì vậy, hãy đối chiếu kết quả mong đợi với tiêu chí chấp nhận, tài liệu nghiệp vụ hoặc ví dụ đã được xác nhận.

## 3. Phân loại theo cấp độ kiểm thử

Cấp độ kiểm thử mô tả phạm vi được kiểm tra và ranh giới giữa đối tượng kiểm thử với các thành phần xung quanh. Một cách phân chia phổ biến gồm các cấp độ sau. Tên gọi và ranh giới cụ thể có thể khác đôi chút giữa các tổ chức, vì vậy nhóm cần thống nhất quy ước trong dự án.

| Cấp độ | Phạm vi và mục tiêu | Ví dụ |
|---|---|---|
| **Kiểm thử đơn vị (unit)** | Kiểm tra một hàm, phương thức hoặc đơn vị mã nhỏ trong điều kiện được kiểm soát. Thường cô lập các phụ thuộc để phản hồi nhanh. | Kiểm tra `PriceCalculator` tính đúng tổng tiền và áp dụng mức giảm giá. |
| **Kiểm thử tích hợp (integration)** | Kiểm tra sự phối hợp giữa hai hay nhiều thành phần hoặc giữa ứng dụng với một hệ thống phụ thuộc. | Kiểm tra `OrderRepository` ghi và đọc đơn hàng từ cơ sở dữ liệu kiểm thử. |
| **Kiểm thử hệ thống (system)** | Kiểm tra ứng dụng đã tích hợp như một hệ thống hoàn chỉnh trong môi trường gần với cách triển khai thực tế. | Gửi yêu cầu qua API, xác thực, tạo đơn hàng và kiểm tra phản hồi cùng trạng thái được lưu. |
| **Kiểm thử chấp nhận (acceptance)** | Xác nhận hệ thống đáp ứng tiêu chí và quy trình nghiệp vụ mà người dùng hoặc bên liên quan mong đợi. | Xác nhận khách hàng đủ điều kiện được miễn phí vận chuyển khi hoàn tất đơn hàng. |

Một số phương pháp còn tách kiểm thử thành phần (component) hoặc kiểm thử hợp đồng (contract). Có thể xem kiểm thử thành phần là kiểm tra một phần hệ thống trong ranh giới đã chọn; kiểm thử hợp đồng tập trung xác nhận các bên giao tiếp tuân thủ thỏa thuận về dữ liệu và hành vi. Hãy dùng định nghĩa của dự án khi phân loại các trường hợp này.

Điểm quan trọng là **cấp độ được xác định bởi phạm vi và ranh giới thực sự được kiểm tra**, không phải bởi tên lớp, thư mục, công cụ hay annotation. Một lớp Java có thể được kiểm tra bằng kiểm thử đơn vị khi các phụ thuộc được thay thế bằng test double; cũng có thể được kiểm tra trong một bài tích hợp khi nó chạy cùng cơ sở dữ liệu và các thành phần thật.

### Các cấp độ thường khác nhau ở đâu?

- **Đối tượng được kiểm tra:** Từ một đơn vị mã đến luồng nghiệp vụ xuyên suốt hệ thống.
- **Phụ thuộc:** Kiểm thử đơn vị thường thay thế phụ thuộc bằng fake, stub hoặc mock; kiểm thử tích hợp cần kiểm tra tương tác thật giữa các thành phần liên quan.
- **Tốc độ và phạm vi lỗi:** Kiểm thử đơn vị thường chạy nhanh và giúp khoanh vùng lỗi; kiểm thử hệ thống và chấp nhận bao phủ rộng hơn nhưng thường tốn thời gian và khó xác định nguyên nhân lỗi hơn.
- **Người xác nhận kết quả:** Kiểm thử kỹ thuật thường do nhóm phát triển duy trì; tiêu chí chấp nhận nên được xác nhận cùng người hiểu yêu cầu nghiệp vụ.

Không nên xem các điểm trên là quy tắc tuyệt đối. Một kiểm thử đơn vị có thể chậm nếu thiết kế kém; một kiểm thử tích hợp có thể rất nhanh nếu phạm vi nhỏ. Mục tiêu là chọn phạm vi phù hợp với rủi ro và giữ phản hồi đủ nhanh.

## 4. Kết hợp hai trục: thời điểm viết và cấp độ kiểm thử

Mỗi cấp độ đều có thể được kiểm thử theo cách test-first, viết đồng thời hoặc test-after. Bảng sau minh họa một số kết hợp:

| Thời điểm viết | Cấp độ | Ví dụ |
|---|---|---|
| Trước mã | Đơn vị | Viết kiểm thử cho quy tắc tính giá trước khi triển khai hàm tính giá. |
| Trước mã | Tích hợp | Viết kiểm thử cho luồng lưu đơn hàng qua repository và cơ sở dữ liệu trước khi hoàn thiện adapter lưu trữ. |
| Trước mã | Hệ thống hoặc chấp nhận | Tự động hóa một luồng nghiệp vụ quan trọng từ tiêu chí chấp nhận trước khi triển khai đầy đủ luồng đó. |
| Cùng quá trình | Đơn vị hoặc tích hợp | Bổ sung kiểm thử sau mỗi lát chức năng nhỏ trong quá trình phát triển lặp. |
| Sau mã | Đơn vị | Bổ sung kiểm thử hồi quy cho một lỗi tính toán trong hàm cũ. |
| Sau mã | Tích hợp hoặc hệ thống | Bổ sung kiểm thử để phát hiện lỗi khi các thành phần hiện có trao đổi dữ liệu hoặc xử lý một luồng hoàn chỉnh. |

Do đó, câu “đây là kiểm thử tích hợp” chỉ cho biết phạm vi kiểm tra. Câu “kiểm thử được viết trước khi triển khai” mới cho biết thứ tự công việc. Một nhóm có thể viết kiểm thử tích hợp trước mã để kiểm tra thiết kế ranh giới giữa các thành phần; nhóm khác có thể bổ sung cùng loại kiểm thử sau khi hệ thống đã chạy ổn định.

## 5. TDD liên hệ với cấp độ kiểm thử như thế nào?

TDD là cách phát triển dựa trên chu trình kiểm thử thất bại, triển khai vừa đủ và tái cấu trúc. TDD thường được thực hành ở cấp độ đơn vị vì kiểm thử nhỏ có tốc độ phản hồi nhanh, dễ xác định nguyên nhân thất bại và hỗ trợ thay đổi thiết kế liên tục. Tuy nhiên, **TDD không đồng nghĩa với kiểm thử đơn vị**.

Có thể áp dụng tư duy test-first ở các cấp độ rộng hơn:

- **TDD hướng từ trong ra ngoài (inside-out):** Bắt đầu với kiểm thử đơn vị cho quy tắc cốt lõi, sau đó thêm kiểm thử tích hợp để xác nhận cách các thành phần phối hợp.
- **TDD hướng từ ngoài vào trong (outside-in):** Bắt đầu bằng một kiểm thử ở ranh giới hệ thống hoặc một ví dụ nghiệp vụ, rồi triển khai dần các thành phần bên trong để làm kiểm thử đó đạt.
- **Acceptance Test-Driven Development (ATDD):** Cùng người liên quan làm rõ tiêu chí chấp nhận và ví dụ trước khi triển khai. Các ví dụ có thể được tự động hóa ở cấp độ chấp nhận hoặc cấp độ phù hợp khác.

Không nhất thiết phải chạy một kiểm thử toàn hệ thống sau mỗi thay đổi nhỏ. Trong chu trình TDD, hãy chạy kiểm thử gần nhất để nhận phản hồi nhanh; chạy các kiểm thử liên quan rộng hơn sau khi tích hợp thay đổi và trong pipeline CI. Bộ kiểm thử cần được tổ chức sao cho nhóm hiểu kiểm thử nào chạy nhanh tại máy phát triển và kiểm thử nào cần môi trường hoặc dịch vụ phụ trợ.

### Ví dụ với JUnit 5

Giả sử yêu cầu là từ chối đơn hàng không có sản phẩm. Có thể bắt đầu bằng kiểm thử đơn vị sau. Ví dụ giả định `OrderService` nhận một phụ thuộc `Inventory` và `Order` có thể được tạo từ danh sách sản phẩm; chi tiết lớp được lược giản để tập trung vào cách phân loại kiểm thử.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("unit")
class OrderServiceTest {
    @Test
    void rejectsOrderWithoutItems() {
        var inventory = new FakeInventory();
        var service = new OrderService(inventory);
        var emptyOrder = new Order(List.of());

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(emptyOrder)
        );
    }
}
```

Đây là kiểm thử **đơn vị** vì mục tiêu là quy tắc của `OrderService` và phụ thuộc kho hàng được thay bằng fake. Nó là **test-first** nếu kiểm thử được viết và quan sát thất bại trước khi triển khai quy tắc. Annotation `@Tag("unit")` chỉ là nhãn để nhóm lọc kiểm thử theo quy ước; JUnit không tự xác định cấp độ dựa trên annotation đó.

Sau khi quy tắc đơn vị hoạt động, nhóm có thể viết một kiểm thử tích hợp để xác nhận đơn hàng hợp lệ được lưu và đọc lại từ cơ sở dữ liệu kiểm thử. Nếu bài kiểm thử đó được viết trước khi hoàn thiện phần kết nối lưu trữ thì nó là kiểm thử tích hợp theo hướng test-first. Nếu được thêm vào sau để bảo vệ một luồng đang hoạt động thì nó vẫn là kiểm thử tích hợp, nhưng thuộc cách viết test-after.

### Chọn test double theo mục tiêu kiểm thử

Ở cấp độ đơn vị, **test double** giúp kiểm soát phụ thuộc và tạo tình huống khó tái hiện bằng hệ thống thật:

- **Stub** cung cấp dữ liệu trả về đã định trước.
- **Fake** là một triển khai đơn giản nhưng có thể hoạt động, chẳng hạn kho hàng lưu dữ liệu trong bộ nhớ.
- **Mock** ghi nhận tương tác để xác minh một lời gọi hoặc thứ tự tương tác khi đó là một phần của hợp đồng cần kiểm tra.

Khi kiểm tra tích hợp, nên dùng thành phần thật ở những ranh giới đang cần xác minh, chẳng hạn cơ sở dữ liệu kiểm thử để kiểm tra ánh xạ và truy vấn. Có thể giả lập một dịch vụ bên ngoài không thuộc phạm vi kiểm thử, nhưng khi đó bài kiểm thử không chứng minh được tích hợp với dịch vụ thật hoạt động đúng. Nếu giao tiếp giữa hai hệ thống là rủi ro chính, hãy bổ sung kiểm thử hợp đồng hoặc kiểm thử trên môi trường tích hợp phù hợp.

Test double không làm thay đổi cấp độ chỉ vì nó là mock hay fake. Cần xem xét toàn bộ phạm vi đang chạy và những tương tác thực sự được xác minh. Dùng quá nhiều mock có thể khiến kiểm thử phụ thuộc vào chi tiết triển khai và thất bại khi tái cấu trúc dù hành vi bên ngoài vẫn đúng.

## 6. Kiểm thử trường hợp biên ở nhiều cấp độ

Trường hợp biên là dữ liệu hoặc trạng thái nằm ở ranh giới của quy tắc, chẳng hạn danh sách rỗng, giá trị bằng ngưỡng, giá trị ngay dưới hoặc trên ngưỡng, dữ liệu thiếu, thời gian hết hạn hay lỗi mạng. Đây là cách chọn dữ liệu và tình huống kiểm thử, không phải một cấp độ kiểm thử riêng.

Ví dụ với quy tắc miễn phí vận chuyển cho đơn hàng từ 500.000 đồng:

- **Đơn vị:** Kiểm tra 499.999, 500.000 và 500.001 đồng trong hàm xác định phí vận chuyển.
- **Tích hợp:** Kiểm tra giá trị tiền được lưu và đọc lại không bị sai do chuyển kiểu hoặc ánh xạ dữ liệu.
- **Hệ thống:** Kiểm tra luồng tạo đơn hàng gửi đúng tổng tiền và phí vận chuyển qua API.
- **Chấp nhận:** Xác nhận khách hàng nhìn thấy thông báo miễn phí vận chuyển khi đơn hàng đạt ngưỡng theo chính sách.

Có thể viết các trường hợp này trước mã theo TDD hoặc bổ sung sau khi phát hiện một lỗi. Chọn cấp độ theo nơi rủi ro phát sinh: quy tắc tính toán thuộc đơn vị, chuyển đổi dữ liệu thuộc tích hợp, luồng xuyên suốt thuộc hệ thống, còn ý nghĩa của chính sách đối với người dùng thuộc chấp nhận.

## 7. Cách quyết định nên viết kiểm thử khi nào và ở cấp độ nào

Khi nhận một yêu cầu hoặc lỗi, hãy đi qua các câu hỏi sau:

1. **Hành vi mong đợi là gì?** Viết rõ đầu vào, điều kiện và kết quả; xác nhận các trường hợp biên với người hiểu nghiệp vụ khi cần.
2. **Rủi ro nằm ở ranh giới nào?** Nếu là quy tắc thuần túy, ưu tiên kiểm thử đơn vị. Nếu là tương tác giữa thành phần, cần kiểm thử tích hợp. Nếu là luồng xuyên suốt hoặc tiêu chí người dùng, cân nhắc kiểm thử hệ thống hay chấp nhận.
3. **Có thể viết kiểm thử trước không?** Với hành vi mới và yêu cầu đủ rõ, bắt đầu bằng test-first để tạo vòng Red–Green–Refactor. Với mã cũ chưa được bảo vệ, có thể viết test-after để ghi nhận hành vi đã xác nhận rồi cải thiện dần.
4. **Cần thay thế phụ thuộc nào?** Dùng stub, fake hoặc mock để cô lập đơn vị; dùng dịch vụ thật trong môi trường kiểm thử khi mục tiêu là xác minh tích hợp.
5. **Phản hồi có đủ nhanh và đáng tin cậy không?** Chạy kiểm thử nhỏ thường xuyên, giữ các kiểm thử rộng hơn trong quy trình tích hợp và CI, đồng thời xử lý nguyên nhân khi kiểm thử không ổn định.

Một chiến lược cân bằng thường có nhiều kiểm thử đơn vị nhanh, một tập kiểm thử tích hợp tập trung vào các ranh giới có rủi ro và số lượng kiểm thử hệ thống/chấp nhận vừa đủ để bảo vệ các luồng quan trọng. Đây là định hướng tổ chức bộ kiểm thử, không phải tỷ lệ cứng áp dụng cho mọi dự án.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Kiểm thử đơn vị luôn được viết trước mã.” | Kiểm thử đơn vị chỉ nói về phạm vi. Nó có thể được viết trước hoặc sau mã. |
| “TDD chỉ là viết thật nhiều kiểm thử đơn vị.” | TDD là chu trình Red–Green–Refactor; tư duy test-first có thể được áp dụng ở nhiều cấp độ. |
| “Kiểm thử tích hợp phải viết sau khi tích hợp xong.” | Có thể viết kiểm thử tích hợp trước để định hướng thiết kế và phát hiện sớm hợp đồng chưa rõ. |
| “JUnit quyết định một bài kiểm thử thuộc cấp độ nào.” | JUnit cung cấp cơ chế chạy và tổ chức kiểm thử; phạm vi và phụ thuộc của bài kiểm thử mới quyết định cấp độ. |
| “Kiểm thử chạy trong CI là kiểm thử được viết ở giai đoạn CI.” | Pipeline cho biết thời điểm chạy. Thời điểm viết được xác định theo quan hệ giữa việc tạo kiểm thử và triển khai mã. |
| “Kiểm thử trường hợp biên là một cấp độ riêng.” | Trường hợp biên là tình huống cần kiểm tra và có thể xuất hiện ở mọi cấp độ. |

## 9. Tự kiểm tra mức độ hiểu

**Tình huống 1:** Lập trình viên viết một kiểm thử JUnit cho phương thức tính giảm giá, dùng fake cho kho dữ liệu, chạy kiểm thử thất bại rồi mới triển khai phương thức. Đây là cấp độ và thời điểm nào?

**Đáp án:** Kiểm thử đơn vị, viết trước mã (test-first). JUnit là công cụ; fake giúp cô lập phụ thuộc; chu trình thất bại rồi triển khai phù hợp với TDD.

**Tình huống 2:** Một bài kiểm thử tạo đơn hàng qua API, ghi vào cơ sở dữ liệu thật trong môi trường kiểm thử rồi đọc lại đơn hàng. Bài kiểm thử được bổ sung sau khi tính năng đã hoàn thành. Phân loại thế nào?

**Đáp án:** Đây là kiểm thử tích hợp hoặc kiểm thử hệ thống tùy ranh giới và phạm vi được dự án quy ước; nó được viết sau mã (test-after). Nếu bài kiểm thử chỉ xác minh phối hợp giữa API và cơ sở dữ liệu thì thường được xếp vào tích hợp. Nếu nó xác minh một luồng hoàn chỉnh của ứng dụng thì có thể được xếp vào hệ thống.

**Tình huống 3:** Nhóm thống nhất tiêu chí “khách hàng được miễn phí vận chuyển khi đơn hàng đạt ngưỡng”, tự động hóa tiêu chí trước khi triển khai luồng đặt hàng, rồi viết thêm kiểm thử đơn vị cho hàm tính phí. Có phải tất cả đều cùng một cấp độ không?

**Đáp án:** Không. Kiểm thử tiêu chí nghiệp vụ có thể ở cấp độ chấp nhận; kiểm thử hàm tính phí ở cấp độ đơn vị. Cả hai đều có thể được viết trước mã. Một yêu cầu có thể được bảo vệ bởi nhiều kiểm thử ở các cấp độ khác nhau.

## Kết luận

Hãy dùng **thời điểm viết kiểm thử** để mô tả cách kiểm thử gắn với quá trình triển khai: test-first, viết cùng quá trình hoặc test-after. Dùng **cấp độ kiểm thử** để mô tả phạm vi được xác minh: đơn vị, tích hợp, hệ thống hoặc chấp nhận. Khi kết hợp đúng hai trục, nhóm có thể áp dụng Red–Green–Refactor ở phạm vi phù hợp, dùng JUnit và test double có chủ đích, kiểm tra trường hợp biên ở nơi rủi ro xuất hiện và duy trì phản hồi nhanh khi thay đổi mã.
