# Sắp xếp các ca để từng bước loại bỏ giả định chưa đúng

Trong chương **Danh sách kiểm thử** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, danh sách kiểm thử (test list) giúp chuyển những điều nhóm đang tin là đúng thành các ví dụ có thể kiểm chứng. Khi thực hành Test-Driven Development (TDD), thứ tự các ca kiểm thử quyết định giả định nào được kiểm tra trước, phản hồi nào được nhận sớm và rủi ro nào được làm rõ trước khi mã phát triển thêm.

Một danh sách tốt không chỉ ghi lại những trường hợp cần kiểm tra. Nó còn thể hiện điều nhóm chưa chắc chắn, lý do chọn ca tiếp theo và điều đã học sau mỗi vòng Red–Green–Refactor. Danh sách thay đổi theo bằng chứng: khi một kiểm thử làm lộ ra giả định sai, hãy sửa cách hiểu yêu cầu, bổ sung ca cần thiết và sắp xếp lại thứ tự.

## Xem mỗi ca kiểm thử như một câu hỏi

Một ca kiểm thử hữu ích đặt ra một câu hỏi cụ thể về hành vi của hệ thống. Ví dụ: “Khi còn đủ chỗ và khách yêu cầu đặt một chỗ, hệ thống có tạo xác nhận và giảm số chỗ còn lại đúng một đơn vị không?”

Câu hỏi này rõ hơn một mục chung chung như “kiểm tra đặt chỗ”. Nó chỉ ra điều kiện đầu vào, hành động và kết quả quan sát được. Khi kiểm thử thất bại, người phát triển có thể xác định giả định nào chưa đúng.

Một giả định thường xuất hiện khi yêu cầu chưa nêu rõ hoặc nhóm đang tự suy ra cách hệ thống hoạt động. Chẳng hạn:

- Một yêu cầu đặt chỗ phải có ít nhất một chỗ.
- Mỗi yêu cầu được đặt tối đa bốn chỗ.
- Hệ thống chỉ xác nhận khi số chỗ còn lại đủ đáp ứng yêu cầu.
- Khi đặt thất bại, số chỗ còn lại không bị thay đổi.
- Thư xác nhận chỉ được gửi sau khi đặt chỗ thành công.

Hãy phân biệt điều đã được xác nhận trong yêu cầu với điều mới chỉ là suy đoán. Nếu giới hạn số chỗ tối đa chưa được người có trách nhiệm xác nhận, hãy ghi đó là câu hỏi cần làm rõ thay vì biến nó thành quy tắc mặc định trong mã.

## Xây dựng danh sách từ yêu cầu và điều chưa chắc chắn

Trước khi sắp xếp thứ tự, hãy đọc yêu cầu và mô tả hành vi bằng ngôn ngữ người dùng hoặc nghiệp vụ. Với mỗi hành vi, xác định:

1. **Điều kiện:** dữ liệu, trạng thái hoặc phụ thuộc cần có trước khi hành động.
2. **Hành động:** thao tác mà người dùng hoặc thành phần gọi thực hiện.
3. **Kết quả quan sát được:** giá trị trả về, trạng thái được lưu, lỗi được trả về hoặc tương tác bên ngoài có ý nghĩa.
4. **Giả định cần kiểm chứng:** điều nhóm đang chưa chắc chắn về quy tắc hoặc cách tích hợp.
5. **Rủi ro nếu sai:** hậu quả và phạm vi ảnh hưởng nếu giả định đó không đúng.

Ví dụ, một dịch vụ đặt chỗ có thể được mô tả như sau: khách chọn số chỗ; hệ thống kiểm tra yêu cầu và số chỗ còn lại; nếu hợp lệ, hệ thống tạo đặt chỗ và gửi xác nhận. Từ mô tả đó, nhóm có thể lập danh sách ban đầu:

| Giả định hoặc câu hỏi | Ca kiểm thử đề xuất | Rủi ro nếu hiểu sai |
|---|---|---|
| Yêu cầu một chỗ hợp lệ khi còn chỗ | Đặt một chỗ khi còn chỗ | Luồng cơ bản không hoạt động |
| Có giới hạn số chỗ trong một yêu cầu | Đặt đúng mức tối đa | Chấp nhận hoặc từ chối sai tại giới hạn |
| Số lượng phải lớn hơn 0 | Thử số lượng 0 và số âm | Dữ liệu không hợp lệ đi vào hệ thống |
| Phải còn đủ chỗ mới xác nhận | Yêu cầu nhiều hơn số chỗ còn lại | Đặt vượt sức chứa |
| Thất bại không làm thay đổi tồn kho | Kiểm tra số chỗ sau yêu cầu bị từ chối | Mất dữ liệu hoặc giữ chỗ sai |
| Chỉ gửi xác nhận sau khi đặt thành công | Kiểm tra gửi thư ở cả nhánh thành công và thất bại | Khách nhận thông báo sai |

Danh sách này là bản đồ câu hỏi, không phải thứ tự thực thi bất biến. Khi tìm hiểu sâu hơn, một giả định có thể được xác nhận, bị bác bỏ hoặc cần tách thành nhiều quy tắc nhỏ.

## Chọn thứ tự dựa trên giá trị học được

Không có một thứ tự cố định phù hợp với mọi dự án. Hãy cân nhắc mức độ rủi ro, độ bất định, giá trị nghiệp vụ và chi phí nhận phản hồi. Một ca kiểm thử nên được ưu tiên khi kết quả của nó có thể thay đổi đáng kể cách thiết kế hoặc quyết định tiếp theo.

Một cách sắp xếp thực tế là:

### 1. Bắt đầu bằng một luồng thành công nhỏ nhưng có ý nghĩa

Chọn hành vi cơ bản nhất để xác nhận hệ thống có thể thực hiện một lát cắt hoàn chỉnh. Với dịch vụ đặt chỗ, đó là đặt một chỗ khi còn đủ chỗ và nhận kết quả thành công.

Ca này xác nhận hợp đồng chính và giúp tạo bộ khung kiểm thử. Giữ phạm vi nhỏ: không cần cùng lúc kiểm tra gửi thư, thanh toán, xử lý đồng thời và mọi loại dữ liệu sai.

### 2. Kiểm tra giả định có rủi ro cao hoặc còn mơ hồ

Sau luồng cơ bản, ưu tiên quy tắc mà nếu hiểu sai sẽ gây hậu quả lớn hoặc buộc phải thay đổi thiết kế. Ví dụ, nếu đặt vượt sức chứa có thể gây tổn thất đáng kể, hãy kiểm tra điều kiện “phải còn đủ chỗ” sớm. Nếu cách xử lý đặt chỗ đồng thời chưa rõ, hãy đưa câu hỏi đó lên sớm trong danh sách và xác định loại kiểm thử phù hợp.

Đừng để một ca dễ viết nhưng ít giá trị chiếm chỗ của một câu hỏi quan trọng chỉ vì nó thuận tiện. Ngược lại, nếu một kiểm thử rủi ro cao đòi hỏi hạ tầng phức tạp, hãy tìm một kiểm thử đơn vị nhỏ có thể kiểm tra phần quy tắc cốt lõi trước, rồi bổ sung kiểm thử tích hợp để xác nhận kết nối thật.

### 3. Bổ sung giới hạn và đầu vào không hợp lệ

Khi hành vi chính đã rõ, kiểm tra các điểm chuyển tiếp: số lượng nhỏ nhất, lớn nhất, ngay ngoài giới hạn, giá trị thiếu và dữ liệu sai định dạng nếu hợp đồng cho phép các dạng đó xuất hiện.

Các ca này giúp phát hiện điều kiện so sánh sai và giả định về dữ liệu đầu vào. Chúng cũng làm rõ hệ thống từ chối bằng ngoại lệ, lỗi xác thực hay kết quả khác.

### 4. Kiểm tra tương tác và tác dụng phụ

Khi các quy tắc riêng lẻ đã được kiểm tra, xem xét cách chúng kết hợp. Với đặt chỗ, một yêu cầu không đủ chỗ phải giữ nguyên tồn kho. Thư xác nhận chỉ được gửi sau khi đặt thành công. Nếu có thanh toán, cần xác định thứ tự xử lý và cách phục hồi khi một bước thất bại.

Đây thường là nơi cần test double để điều khiển kho dữ liệu, cổng gửi thư hoặc dịch vụ thanh toán trong kiểm thử đơn vị. Các kết nối với hệ thống thật được xác nhận bằng kiểm thử tích hợp phù hợp.

### 5. Kiểm tra rủi ro ở cấp hệ thống

Một số giả định chỉ có thể được xác nhận khi nhiều thành phần cùng hoạt động, chẳng hạn hai yêu cầu đồng thời cùng cố đặt những chỗ cuối cùng. Hãy bổ sung kiểm thử tích hợp hoặc kiểm thử đồng thời để xác nhận hệ thống không vượt sức chứa. Không nên cố mô phỏng mọi vấn đề hệ thống bằng kiểm thử đơn vị nếu hành vi cần kiểm chứng nằm ở giao dịch cơ sở dữ liệu hoặc cơ chế khóa.

## Một ví dụ sắp xếp test list theo từng vòng

Giả sử yêu cầu ban đầu cho dịch vụ đặt chỗ đã được xác nhận như sau:

- Mỗi yêu cầu đặt từ 1 đến 4 chỗ.
- Hệ thống chỉ chấp nhận nếu số chỗ còn lại đủ đáp ứng yêu cầu.
- Khi thành công, số chỗ còn lại giảm đúng bằng số chỗ được đặt.
- Khi thất bại, số chỗ còn lại không thay đổi.
- Thư xác nhận chỉ được gửi sau khi đặt thành công.

Ta có thể sắp xếp các ca theo mức độ cần thiết và thông tin thu được:

| Thứ tự phát triển | Ca kiểm thử | Kết quả mong đợi | Giả định được kiểm tra |
|---:|---|---|---|
| 1 | Đặt một chỗ khi còn ba chỗ | Thành công, còn hai chỗ | Luồng cơ bản cập nhật tồn kho đúng |
| 2 | Đặt bốn chỗ khi còn đủ bốn chỗ | Thành công, còn không chỗ | Giới hạn trên được chấp nhận |
| 3 | Đặt không chỗ hoặc số âm | Bị từ chối, tồn kho không đổi | Giới hạn dưới và dữ liệu không hợp lệ |
| 4 | Đặt hai chỗ khi chỉ còn một chỗ | Bị từ chối, còn một chỗ | Không đặt vượt sức chứa |
| 5 | Đặt thất bại | Không gửi thư xác nhận | Không phát sinh tác dụng phụ sai |
| 6 | Đặt thành công | Gửi đúng một thư xác nhận | Thông báo được phát ra sau thành công |
| 7 | Hai yêu cầu đồng thời tranh chỗ cuối | Chỉ một yêu cầu thành công | Không vượt sức chứa khi có tranh chấp |

Thứ tự trên là một lựa chọn khởi đầu. Nếu rủi ro đặt vượt sức chứa đang là mối quan tâm cấp bách, có thể đưa ca số 4 lên trước ca số 2. Nếu cơ chế gửi thư mới là phần tích hợp chưa rõ, hãy tạo một kiểm thử với fake hoặc spy để xác nhận hợp đồng gửi thư sớm. Điều quan trọng là giải thích được vì sao một ca được chọn tiếp theo.

## Làm việc với test list trong chu trình Red–Green–Refactor

Danh sách kiểm thử chỉ có giá trị khi được dùng trong từng vòng lặp. Với mỗi ca được chọn:

1. **Chọn một câu hỏi:** lấy ca có giá trị cao nhất mà nhóm có thể kiểm tra tiếp theo.
2. **Viết kiểm thử:** diễn đạt điều kiện, hành động và kết quả mong đợi.
3. **Chạy để thấy Red:** xác nhận kiểm thử thất bại vì hành vi chưa được triển khai hoặc đang sai. Nếu thất bại do lỗi biên dịch hay cấu hình, sửa vấn đề đó trước.
4. **Viết mã tối thiểu để đạt Green:** chỉ thêm phần cần thiết để đáp ứng ca mới và giữ các ca cũ thành công.
5. **Refactor:** cải thiện cấu trúc khi bộ kiểm thử đang xanh, rồi chạy lại.
6. **Cập nhật danh sách:** đánh dấu ca đã được xác nhận, ghi nhận giả định bị bác bỏ và bổ sung câu hỏi mới nếu phát hiện.

Ví dụ, ca đầu tiên có thể được viết bằng JUnit 5 như sau:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReservationServiceTest {
    @Test
    void reservesOneSeatWhenCapacityIsAvailable() {
        InMemorySeatInventory inventory = new InMemorySeatInventory(3);
        ReservationService service = new ReservationService(inventory);

        ReservationResult result = service.reserve(1);

        assertEquals(true, result.isSuccessful());
        assertEquals(2, inventory.availableSeats());
    }
}
~~~

Tên lớp **InMemorySeatInventory**, **ReservationService** và **ReservationResult** minh họa các thành phần của ví dụ. Khi bắt đầu TDD, lớp hoặc phương thức có thể chưa tồn tại; điều đó tạo ra trạng thái Red có chủ đích nếu dự án đã được cấu hình để biên dịch và chạy kiểm thử.

Sau khi triển khai đủ để kiểm thử xanh, chuyển sang ca tiếp theo. Không cần viết toàn bộ mã cho cả bảy ca trước khi chạy. Mỗi lần thêm một ca, hãy quan sát nó có làm lộ ra giả định mới hay khiến cách hiểu trước đó cần thay đổi không.

## Ghi lại trạng thái và bằng chứng

Một test list dễ sử dụng nên cho biết ca nào đang được xem xét, ca nào đã có kiểm thử và kết quả mới nhất là gì. Có thể dùng bảng nhẹ như sau:

| Ca | Mức ưu tiên | Trạng thái | Bằng chứng hoặc ghi chú |
|---|---|---|---|
| Đặt một chỗ khi còn chỗ | Cao | Đã xanh | Tồn kho giảm đúng một |
| Đặt đúng giới hạn tối đa | Cao | Chưa làm | Cần xác nhận giới hạn bao gồm 4 |
| Đặt số lượng bằng 0 | Trung bình | Chưa làm | Hợp đồng yêu cầu từ chối |
| Đặt vượt số chỗ còn lại | Rất cao | Đang làm | Phải giữ nguyên tồn kho |
| Không gửi thư khi thất bại | Cao | Chưa làm | Cần quan sát tương tác gửi thư |

Trạng thái cần phản ánh bằng chứng thực tế. “Đã viết test” không đồng nghĩa “đã xác nhận”; ca kiểm thử chỉ được đánh dấu hoàn tất khi đã chạy và kết quả phù hợp với hợp đồng. Nếu kiểm thử đang bị bỏ qua, không chạy được hoặc phụ thuộc môi trường chưa sẵn sàng, hãy ghi rõ tình trạng thay vì đánh dấu xanh.

Có thể quản lý test list trong issue tracker, bảng công việc, tài liệu nhóm hoặc ngay trong ghi chú phát triển. Công cụ không quan trọng bằng việc danh sách dễ cập nhật, có người chịu trách nhiệm và liên kết được với kiểm thử tự động tương ứng.

## Giữ các kiểm thử độc lập với thứ tự phát triển

Thứ tự chọn ca trong TDD là thứ tự phát triển và khám phá hành vi. Nó không có nghĩa bộ kiểm thử phải chạy theo thứ tự đó. Mỗi kiểm thử nên tự chuẩn bị dữ liệu, không dựa vào trạng thái do kiểm thử trước tạo ra và có thể chạy riêng.

Ví dụ, kiểm thử “đặt một chỗ” không nên cần kiểm thử “tạo sự kiện” chạy trước để có dữ liệu. Hãy tạo sự kiện hoặc kho chỗ ngồi ngay trong phần chuẩn bị của kiểm thử, dùng fixture hoặc factory phù hợp. Khi các kiểm thử độc lập, công cụ có thể chạy chúng theo thứ tự bất kỳ hoặc song song mà kết quả vẫn ổn định.

Cũng không nên đưa trạng thái nội bộ không liên quan vào assertion. Hãy kiểm tra kết quả nghiệp vụ như số chỗ còn lại, trạng thái đặt chỗ và tương tác gửi xác nhận. Điều này giúp kiểm thử tiếp tục có ích khi cấu trúc lớp thay đổi.

## Khi kết quả kiểm thử làm thay đổi giả định

Một kiểm thử thất bại không phải lúc nào cũng chỉ ra lỗi trong mã. Nó có thể cho thấy:

- Yêu cầu đã bị hiểu sai hoặc còn thiếu quy tắc.
- Dữ liệu kiểm thử không đại diện cho trường hợp cần kiểm tra.
- Kết quả mong đợi được viết sai.
- Cài đặt hiện tại chưa đáp ứng hành vi đã thống nhất.
- Môi trường hoặc test double không phản ánh đúng hợp đồng của phụ thuộc.

Trước khi sửa mã hoặc assertion, hãy xác định loại vấn đề. Nếu yêu cầu chưa rõ, trao đổi để chốt hành vi và cập nhật test list. Nếu quy tắc đã rõ nhưng mã sai, sửa mã. Nếu test double không giống hợp đồng thật, điều chỉnh double và cân nhắc thêm kiểm thử tích hợp.

Khi một giả định bị bác bỏ, hãy xem các ca khác có dựa trên giả định đó hay không. Ví dụ, nếu nhóm phát hiện giới hạn tối đa thực tế là 6 thay vì 4, cần cập nhật các ca biên, ca hợp lệ và tài liệu liên quan. Không để một ca cũ tiếp tục đại diện cho quy tắc đã thay đổi.

## Những lỗi thường gặp khi sắp xếp ca

- **Viết tất cả ca rồi mới bắt đầu chạy:** phản hồi đến muộn và nhiều giả định có thể sai cùng lúc.
- **Chọn ca chỉ vì dễ viết:** nhóm có thể trì hoãn một rủi ro lớn mà không có lý do.
- **Gộp nhiều câu hỏi vào một test:** khi thất bại, khó xác định giả định nào gây ra vấn đề.
- **Đánh dấu hoàn tất khi chưa chạy:** trạng thái danh sách không còn phản ánh bằng chứng.
- **Cố định thứ tự chạy của test:** tạo phụ thuộc giữa các kiểm thử và gây lỗi khó tái hiện.
- **Không cập nhật danh sách sau khi học được điều mới:** nhóm tiếp tục làm theo một giả định đã bị bác bỏ.
- **Chỉ tập trung vào kiểm thử đơn vị:** các rủi ro ở giao dịch, tích hợp và xử lý đồng thời có thể không được phát hiện.

## Danh sách rà soát trước khi chọn ca tiếp theo

Trước mỗi vòng TDD, hãy tự hỏi:

- Ca này đang kiểm tra giả định hoặc quy tắc cụ thể nào?
- Kết quả có thể quan sát được và có tiêu chí đạt rõ ràng không?
- Vì sao nên kiểm tra ca này ở thời điểm hiện tại?
- Có phụ thuộc nào cần được kiểm soát bằng fake, stub hoặc mock không?
- Nếu ca thất bại, ta có thể xác định nguyên nhân mà không phải suy đoán nhiều không?
- Kết quả có làm thay đổi thứ tự hoặc nội dung của những ca còn lại không?
- Các kiểm thử đã có vẫn độc lập và chạy ổn định không?

Sắp xếp ca kiểm thử là một hoạt động học hỏi liên tục. Bắt đầu với một hành vi nhỏ có ý nghĩa, ưu tiên giả định có rủi ro hoặc độ bất định cao, rồi mở rộng sang giới hạn, dữ liệu sai, tương tác và các tình huống tích hợp. Sau mỗi vòng Red–Green–Refactor, cập nhật danh sách bằng kết quả đã quan sát. Cách làm này giúp nhóm phát hiện sớm cách hiểu sai, giữ phản hồi nhanh và đưa thiết kế tiến lên dựa trên bằng chứng.
