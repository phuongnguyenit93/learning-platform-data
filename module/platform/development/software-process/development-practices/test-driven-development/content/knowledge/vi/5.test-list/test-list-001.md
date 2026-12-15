# Lập danh sách các biến thể hành vi trước khi bắt đầu vòng TDD

Trước khi viết kiểm thử đầu tiên trong Test-Driven Development (TDD), lập trình viên cần hiểu hành vi nào phải được bảo vệ và những tình huống nào có thể làm hành vi đó thay đổi. Một yêu cầu thường chứa nhiều điều kiện: đầu vào hợp lệ, giá trị biên, trạng thái hiện tại, kết quả của phụ thuộc và các lỗi có thể xảy ra. Nếu chỉ chọn một ví dụ thành công rồi bắt đầu viết mã, những trường hợp quan trọng rất dễ bị bỏ sót.

Danh sách kiểm thử (test list) là bản liệt kê có chủ đích các biến thể hành vi cần xác nhận. Danh sách này giúp chuyển yêu cầu thành những ví dụ cụ thể, chọn thứ tự triển khai và theo dõi phần nào đã được kiểm tra. Nó là công cụ lập kế hoạch sống cùng quá trình TDD: sau mỗi vòng Red–Green–Refactor, nhóm có thể bổ sung, gộp hoặc điều chỉnh các trường hợp khi hiểu biết về yêu cầu rõ hơn.

## 1. Test list trả lời câu hỏi nào?

Một test list tốt mô tả điều người dùng hoặc thành phần gọi có thể quan sát được khi điều kiện đầu vào thay đổi. Mỗi mục nên cho biết:

- **Điều kiện ban đầu:** dữ liệu, trạng thái hoặc bối cảnh của hành động.
- **Hành động:** thao tác hoặc lời gọi được thực hiện.
- **Kết quả mong đợi:** giá trị trả về, trạng thái sau thao tác hoặc tác động có thể quan sát.
- **Lý do cần kiểm tra:** quy tắc, rủi ro hoặc lỗi có thể phát sinh.

Ví dụ, câu “xác nhận đặt chỗ hoạt động đúng” quá rộng. Có thể cụ thể hóa thành “khi đặt chỗ đang ở trạng thái chờ, tất cả ghế yêu cầu còn trống và thanh toán được chấp thuận, đặt chỗ chuyển sang trạng thái đã xác nhận”. Mục này cho biết trạng thái ban đầu, điều kiện, hành động và kết quả.

Test list không phải danh sách tên phương thức cần viết, cũng không phải bản sao của cấu trúc lớp hiện tại. Hãy mô tả hành vi qua hợp đồng quan sát được để có thể thay đổi thiết kế mà vẫn giữ nguyên ý nghĩa của kiểm thử.

## 2. Bắt đầu từ quy tắc và ranh giới của hành vi

Trước khi liệt kê trường hợp, hãy diễn đạt yêu cầu thành các quy tắc nhỏ. Một quy tắc nên đủ rõ để có thể viết thành một hoặc vài kiểm thử độc lập.

Ví dụ yêu cầu:

> Khách hàng có thể xác nhận đặt chỗ khi đặt chỗ còn hiệu lực, các ghế yêu cầu đều còn trống và thanh toán được chấp thuận. Hệ thống không được giữ một phần số ghế nếu một ghế trong yêu cầu không còn trống.

Có thể tách thành các quy tắc:

1. Chỉ đặt chỗ đang ở trạng thái chờ mới được xác nhận.
2. Danh sách ghế phải có số lượng hợp lệ và không chứa mã trùng.
3. Tất cả ghế phải còn trống thì yêu cầu mới được chấp nhận.
4. Việc giữ ghế phải mang tính nguyên tử: hoặc giữ tất cả, hoặc không giữ ghế nào.
5. Thanh toán được chấp thuận thì đặt chỗ chuyển sang trạng thái đã xác nhận.
6. Thanh toán bị từ chối thì không để lại ghế đã giữ dở dang.

Những quy tắc này giúp xác định phạm vi của test list. Nếu yêu cầu chưa nói rõ điều gì xảy ra khi cổng thanh toán hết thời gian chờ, nhóm cần ghi nhận đó là câu hỏi cần quyết định thay vì tự suy diễn một kết quả.

## 3. Tìm các biến thể bằng những kỹ thuật có hệ thống

Không nên chỉ dựa vào trí nhớ để nghĩ ra test case. Một số kỹ thuật dưới đây giúp tìm những tình huống thường bị bỏ sót.

### Phân lớp tương đương

Phân lớp tương đương chia đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng có hành vi tương tự. Thay vì kiểm tra mọi giá trị, chọn một hoặc vài đại diện có ý nghĩa cho mỗi nhóm.

Với số lượng ghế được phép đặt từ 1 đến 4, có thể chia thành:

| Nhóm đầu vào | Ví dụ đại diện | Hành vi mong đợi |
|---|---:|---|
| Hợp lệ trong miền cho phép | 2 | Chấp nhận nếu các điều kiện khác thỏa mãn |
| Nhỏ hơn mức tối thiểu | 0 | Từ chối yêu cầu |
| Lớn hơn mức tối đa | 5 | Từ chối yêu cầu |
| Không có giá trị hoặc cấu trúc không hợp lệ | `null` nếu API cho phép nhận | Trả lỗi xác thực theo hợp đồng |

Một lớp tương đương tốt đại diện cho cùng một quy tắc. Nếu hai nhóm có thể dẫn đến kết quả khác nhau, hãy tách chúng ra. Chẳng hạn danh sách rỗng và danh sách có mã ghế trùng đều không hợp lệ, nhưng chúng có thể cần thông báo lỗi khác nhau nếu hợp đồng yêu cầu.

### Phân tích giá trị biên

Lỗi thường tập trung ở điểm bắt đầu, điểm kết thúc và ngay bên ngoài giới hạn. Với miền số lượng từ 1 đến 4, những giá trị cần xem xét là 0, 1, 4 và 5. Hai giá trị 1 và 4 kiểm tra đầu mút hợp lệ; 0 và 5 kiểm tra ngay bên ngoài miền cho phép.

Nếu quy tắc có nhiều giới hạn, hãy kiểm tra từng ranh giới riêng. Ví dụ, khi mức chiết khấu tối thiểu là 0 và tối đa là 100, cần kiểm tra 0, 100, một giá trị hợp lệ ở giữa, -1 và 101. Với thời gian, hãy xem xét thời điểm ngay trước, đúng tại và ngay sau thời hạn.

Không phải mọi kiểu dữ liệu đều có thứ tự số. Với chuỗi, ranh giới có thể là độ dài tối đa, chuỗi rỗng, khoảng trắng hoặc định dạng ngay trước/sau một mẫu hợp lệ. Với ngày tháng, có thể là ngày cuối tháng, năm nhuận hoặc chuyển múi giờ.

### Bảng quyết định

Bảng quyết định hữu ích khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Mỗi cột thể hiện một tổ hợp điều kiện; mỗi hàng thể hiện điều kiện hoặc kết quả.

Ví dụ rút gọn cho thao tác xác nhận đặt chỗ:

| Điều kiện / kết quả | Trường hợp A | Trường hợp B | Trường hợp C | Trường hợp D |
|---|---:|---:|---:|---:|
| Đặt chỗ đang chờ | Có | Có | Có | Không |
| Tất cả ghế còn trống | Có | Không | Có | Có |
| Thanh toán được chấp thuận | Có | Có | Không | Có |
| Kết quả | Xác nhận | Từ chối, không giữ ghế | Không xác nhận, giải phóng giữ tạm | Từ chối do trạng thái |

Bảng này giả định hệ thống có bước giữ ghế tạm trước khi hoàn tất thanh toán. Nếu thiết kế hoặc hợp đồng nghiệp vụ quy định quy trình khác, hãy sửa kết quả mong đợi trước khi viết test. Mục đích của bảng là làm lộ rõ những kết hợp điều kiện và câu hỏi còn chưa được quyết định.

### Trạng thái và chuyển trạng thái

Với đối tượng có vòng đời, hãy liệt kê trạng thái hiện tại và hành động được phép. Không chỉ kiểm tra một trạng thái thành công; cần xác định hành vi khi thao tác đến sai thời điểm.

| Trạng thái hiện tại | Hành động | Kết quả cần xác nhận |
|---|---|---|
| `PENDING` | Xác nhận với mọi điều kiện hợp lệ | Chuyển sang `CONFIRMED` |
| `PENDING` | Xác nhận nhưng ghế không còn trống | Không xác nhận và không giữ một phần ghế |
| `PENDING` | Thanh toán bị từ chối | Không xác nhận; xử lý giữ ghế theo quy tắc đã thống nhất |
| `CONFIRMED` | Gửi lại yêu cầu xác nhận | Xác định hành vi lặp lại, không thu tiền hoặc giữ ghế lần hai |
| `CANCELLED` | Xác nhận | Từ chối do trạng thái không cho phép |

Nếu hệ thống có nhiều trạng thái, có thể vẽ sơ đồ chuyển trạng thái rồi tạo test cho từng chuyển đổi quan trọng. Cần kiểm tra cả hành động hợp lệ, hành động bị cấm và thao tác lặp lại.

### Phụ thuộc, lỗi và tác động phụ

Một hành vi có thể phụ thuộc vào cơ sở dữ liệu, dịch vụ bên ngoài, đồng hồ hoặc hàng đợi. Hãy xem xét các biến thể như:

- Phụ thuộc trả về thành công, từ chối hoặc dữ liệu không hợp lệ.
- Phụ thuộc ném ngoại lệ, mất kết nối hoặc hết thời gian chờ.
- Dữ liệu không tồn tại, đã bị thay đổi hoặc không còn nhất quán.
- Yêu cầu được gửi lặp lại sau khi client không nhận được phản hồi.
- Hệ thống có thực hiện tác động phụ không mong muốn, ví dụ thu tiền hai lần hoặc giữ ghế một phần.

Không phải mọi test đơn vị đều cần mô phỏng toàn bộ lỗi mạng. Hãy chọn các lỗi nằm trong hợp đồng của thành phần đang kiểm tra; các ranh giới kết nối thật có thể được xác nhận bằng kiểm thử tích hợp.

## 4. Ví dụ hoàn chỉnh: lập test list cho dịch vụ xác nhận đặt chỗ

Giả sử nhóm thống nhất hợp đồng nghiệp vụ sau cho ví dụ:

- Một đặt chỗ chỉ được xác nhận khi đang ở trạng thái `PENDING`.
- Một yêu cầu chứa từ 1 đến 4 mã ghế khác nhau.
- Tất cả ghế phải còn trống; nếu thiếu một ghế thì không ghế nào được giữ.
- Khi thanh toán được chấp thuận, đặt chỗ chuyển sang `CONFIRMED`.
- Khi thanh toán bị từ chối, đặt chỗ vẫn ở `PENDING` và mọi ghế giữ tạm phải được giải phóng.
- Gửi lại yêu cầu cho đặt chỗ đã `CONFIRMED` không được thu tiền hoặc giữ ghế lần nữa.

Đây là quy tắc giả định để minh họa cách lập danh sách. Trong dự án thật, hãy xác nhận các điều kiện và kết quả với đặc tả hoặc người phụ trách nghiệp vụ.

### Danh sách biến thể ban đầu

| ID | Ưu tiên | Điều kiện / hành động | Kết quả mong đợi | Nhóm rủi ro |
|---|---|---|---|---|
| R01 | P0 | Đặt chỗ `PENDING`, một ghế còn trống, thanh toán được chấp thuận | `CONFIRMED`, ghế được giữ | Luồng chính |
| R02 | P0 | Đặt chỗ `PENDING`, nhiều ghế còn trống, thanh toán được chấp thuận | Tất cả ghế được giữ và đặt chỗ được xác nhận | Nhiều phần tử |
| R03 | P0 | Danh sách ghế rỗng | Từ chối đầu vào, không gọi phụ thuộc | Đầu vào biên |
| R04 | P0 | Số ghế vượt mức tối đa | Từ chối đầu vào, không giữ ghế | Đầu vào biên |
| R05 | P0 | Danh sách có mã ghế trùng | Từ chối yêu cầu, không giữ ghế | Dữ liệu trùng |
| R06 | P0 | Một ghế trong danh sách không còn trống | Không giữ bất kỳ ghế nào | Tính nguyên tử |
| R07 | P0 | Thanh toán bị từ chối sau khi giữ ghế tạm | Đặt chỗ vẫn `PENDING`, giải phóng toàn bộ giữ tạm | Phụ thuộc từ chối |
| R08 | P0 | Đặt chỗ ở trạng thái `CANCELLED` | Từ chối, không gọi thanh toán | Chuyển trạng thái |
| R09 | P1 | Gửi lại yêu cầu cho đặt chỗ `CONFIRMED` | Trả trạng thái đã xác nhận, không thu tiền hoặc giữ ghế lần nữa | Tính lặp an toàn |
| R10 | P1 | Kho ghế hoặc cổng thanh toán hết thời gian chờ | Xử lý theo chính sách timeout/retry đã thống nhất | Lỗi phụ thuộc |
| R11 | P1 | Hai yêu cầu đồng thời chọn cùng một ghế | Tối đa một yêu cầu thành công | Tranh chấp đồng thời |
| R12 | P2 | Danh sách ở mức tối thiểu và tối đa hợp lệ | Cả hai đầu mút được xử lý đúng | Giá trị biên |

Ưu tiên P0 dành cho hành vi cốt lõi và lỗi có thể gây sai trạng thái hoặc tác động tài chính. P1 bao gồm khả năng phục hồi và tranh chấp tài nguyên; P2 có thể dùng cho các biến thể ít rủi ro hơn hoặc kiểm tra bổ sung. Mức ưu tiên cần dựa trên tác động thực tế, xác suất xảy ra và chi phí lỗi, không phải quy tắc cố định cho mọi dự án.

R10 đang ghi rõ “theo chính sách đã thống nhất” vì nhóm chưa xác định timeout phải giữ hay giải phóng ghế, có tự động thử lại hay không và client có được gửi lại cùng mã yêu cầu hay không. Trước khi biến mục này thành test, hãy làm rõ các quyết định đó. Một test có kết quả mong đợi mơ hồ sẽ không hướng dẫn được triển khai.

### Nhóm test list theo quy tắc

Sau khi có danh sách ban đầu, nhóm có thể gom các trường hợp liên quan để dễ theo dõi:

- **Luồng thành công:** R01, R02.
- **Xác thực dữ liệu:** R03, R04, R05, R12.
- **Tồn kho và tính nguyên tử:** R06, R11.
- **Thanh toán và lỗi phụ thuộc:** R07, R10.
- **Trạng thái và yêu cầu lặp:** R08, R09.

Việc nhóm giúp nhìn thấy vùng hành vi còn thiếu. Chẳng hạn nếu danh sách có nhiều kiểm thử đầu vào nhưng chưa có kiểm thử trạng thái, nhóm cần xem lại vòng đời của đối tượng.

## 5. Chọn thứ tự thực hiện thay vì viết tất cả cùng lúc

Test list có thể chứa nhiều trường hợp hơn số lượng cần triển khai ngay. TDD hoạt động hiệu quả khi mỗi vòng lặp có phạm vi nhỏ và phản hồi nhanh.

Một cách chọn thứ tự thực hành:

1. Bắt đầu với một luồng thành công tối thiểu để xác định hợp đồng cơ bản.
2. Thêm điều kiện từ chối quan trọng, đặc biệt các trường hợp không được gây tác động phụ.
3. Kiểm tra giá trị biên và các lớp tương đương khác nhau.
4. Bổ sung chuyển trạng thái, yêu cầu lặp và lỗi phụ thuộc theo rủi ro.
5. Thêm kiểm thử tích hợp hoặc đồng thời khi hành vi phụ thuộc vào ranh giới giữa các thành phần.

Với mỗi mục được chọn, viết một test thất bại vì lý do đúng, triển khai lượng mã nhỏ nhất để test xanh, sau đó refactor. Đánh dấu mục đã được kiểm tra sau khi có test tự động đáng tin cậy; một test chạy xanh một lần chưa đủ nếu nó phụ thuộc vào dữ liệu hoặc thứ tự chạy không ổn định.

## 6. Chuyển các biến thể thành kiểm thử JUnit 5

Các trường hợp có cùng cấu trúc và chỉ khác dữ liệu có thể dùng `@ParameterizedTest`. Ví dụ, kiểm tra giới hạn số ghế:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SeatCountValidatorTest {
    private final SeatCountValidator validator = new SeatCountValidator();

    @ParameterizedTest
    @CsvSource({
        "1, true",
        "2, true",
        "4, true",
        "0, false",
        "5, false"
    })
    void validatesSeatCount(int count, boolean expected) {
        assertEquals(expected, validator.isValid(count));
    }
}
```

`SeatCountValidator` là thành phần minh họa. Danh sách dữ liệu ở `@CsvSource` tương ứng với các đại diện của miền hợp lệ và không hợp lệ. Mỗi dòng vẫn là một trường hợp kiểm tra riêng trong báo cáo của JUnit.

Không nên gộp các trường hợp có ý nghĩa khác nhau vào một test lớn chỉ để giảm số phương thức. Một test nên có một lý do thất bại dễ hiểu. `@ParameterizedTest` phù hợp khi các trường hợp có cùng cấu trúc khẳng định; các chuyển trạng thái hoặc tác động phụ khác nhau nên có test riêng để thể hiện mục đích.

Với test có nhiều điều kiện, có thể dùng `@Nested` để nhóm theo quy tắc:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    @Nested
    class WhenReservationIsPending {
        @Test
        void confirmsWhenSeatsAreAvailableAndPaymentIsApproved() {
            // Arrange, Act, Assert
        }

        @Test
        void doesNotPartiallyHoldSeatsWhenOneSeatIsUnavailable() {
            // Arrange, Act, Assert
        }
    }

    @Nested
    class WhenReservationIsCancelled {
        @Test
        void rejectsConfirmation() {
            // Arrange, Act, Assert
        }
    }
}
```

Phần thân được lược bỏ vì đây là ví dụ về cách tổ chức test list thành nhóm JUnit, không phải một triển khai hoàn chỉnh. Trong test thực tế, hãy chuẩn bị fixture rõ ràng, gọi hành động và xác nhận kết quả cùng tác động liên quan.

## 7. Kiểm tra cả kết quả và tác động phụ

Một test có thể xác nhận giá trị trả về đúng nhưng vẫn bỏ sót lỗi quan trọng. Với hành vi có phụ thuộc, hãy xác định cả những tác động được phép và những tác động bị cấm.

Ví dụ, khi số lượng ghế không hợp lệ:

- Kết quả phải báo lỗi xác thực theo hợp đồng.
- Không được gọi dịch vụ giữ ghế.
- Không được gọi cổng thanh toán.
- Trạng thái đặt chỗ phải giữ nguyên.

Với test double, có thể xác nhận phụ thuộc không được gọi trong những tình huống cần dừng sớm. Khi thanh toán bị từ chối, có thể xác nhận yêu cầu giải phóng giữ ghế đã được gửi đúng một lần. Những khẳng định này chỉ nên được thêm khi tương tác là một phần của hợp đồng hoặc rủi ro nghiệp vụ; tránh kiểm tra mọi lời gọi nội bộ vì test sẽ dễ hỏng khi tái cấu trúc.

## 8. Tránh bỏ sót và tránh tạo test list quá lớn

Một test list hữu ích cần cân bằng độ bao phủ và khả năng duy trì. Một số lỗi thường gặp:

- **Chỉ liệt kê luồng thành công:** dễ bỏ qua đầu vào sai, trạng thái không hợp lệ và lỗi phụ thuộc.
- **Liệt kê mọi tổ hợp có thể:** số lượng trường hợp tăng nhanh khi nhiều điều kiện kết hợp. Hãy dùng bảng quyết định, phân lớp tương đương và ưu tiên theo rủi ro.
- **Trùng lặp cùng một quy tắc:** nhiều test khác dữ liệu nhưng không kiểm tra thêm hành vi mới làm bộ kiểm thử chậm và khó bảo trì.
- **Gắn test với cách triển khai:** mô tả việc gọi phương thức nội bộ thay vì kết quả quan sát được.
- **Kết quả mong đợi chưa rõ:** những câu như “xử lý hợp lý” hoặc “không lỗi” không đủ cụ thể để viết assertion.
- **Không cập nhật danh sách:** yêu cầu thay đổi nhưng test list vẫn phản ánh quy tắc cũ.
- **Bỏ qua tác động phụ:** chỉ kiểm tra trạng thái trả về mà quên dữ liệu, giao dịch, thông báo hoặc khoản thanh toán có thể đã được tạo.

Khi số lượng tổ hợp lớn, hãy ưu tiên các tổ hợp có khả năng thay đổi quyết định nghiệp vụ. Kỹ thuật pairwise có thể giảm số bộ dữ liệu cần chạy khi rủi ro chủ yếu nằm ở tương tác từng cặp điều kiện; nó không thay thế kiểm thử cho tổ hợp đặc biệt đã biết hoặc các quy tắc an toàn quan trọng.

## 9. Duy trì test list trong suốt quá trình TDD

Test list không cần được xem là tài liệu đóng băng trước khi bắt đầu lập trình. Khi một kiểm thử thất bại vì phát hiện yêu cầu chưa rõ, hãy cập nhật quy tắc và danh sách. Khi một test mới bao phủ đầy đủ một trường hợp cũ, có thể gộp hoặc bỏ mục trùng lặp. Khi phát hiện lỗi hồi quy, thêm một mục mô tả điều kiện tái hiện và giữ lại kiểm thử tự động tương ứng.

Một cách theo dõi đơn giản là dùng trạng thái cho từng mục:

| Trạng thái | Ý nghĩa |
|---|---|
| `TODO` | Đã xác định nhưng chưa có kiểm thử |
| `CLARIFY` | Cần làm rõ quy tắc hoặc kết quả mong đợi |
| `TESTED` | Có kiểm thử tự động và đã xác nhận chạy đúng |
| `DEFERRED` | Tạm hoãn có lý do và được ghi nhận |

Trạng thái này có thể được quản lý trong issue, tài liệu thiết kế hoặc ghi chú của nhóm. Không cần thêm một hệ thống theo dõi riêng nếu test name và báo cáo JUnit đã giúp nhóm thấy rõ tiến độ.

## 10. Mẫu test list có thể dùng cho một yêu cầu mới

Trước vòng TDD đầu tiên, hãy tạo một bảng nhỏ như sau và chỉ thêm những cột thực sự hữu ích:

| ID | Quy tắc / biến thể | Điều kiện ban đầu | Kết quả mong đợi | Ưu tiên | Trạng thái |
|---|---|---|---|---|---|
| T01 | Luồng thành công | Dữ liệu hợp lệ | Hành vi hoàn tất đúng | P0 | TODO |
| T02 | Giá trị biên thấp | Ngay tại hoặc dưới giới hạn | Đúng theo hợp đồng | P0 | TODO |
| T03 | Giá trị biên cao | Ngay tại hoặc trên giới hạn | Đúng theo hợp đồng | P0 | TODO |
| T04 | Trạng thái không hợp lệ | Đối tượng không cho phép thao tác | Từ chối, không có tác động phụ | P0 | TODO |
| T05 | Phụ thuộc thất bại | Dịch vụ ngoài từ chối hoặc lỗi | Xử lý theo chính sách đã định | P1 | CLARIFY |
| T06 | Yêu cầu lặp | Cùng hành động được gửi lại | Không tạo tác động trùng | P1 | TODO |

Đây là mẫu khởi đầu, không phải checklist bắt buộc áp dụng nguyên vẹn cho mọi chức năng. Hãy bỏ các hàng không liên quan và thêm biến thể đặc thù của miền nghiệp vụ.

Trước khi viết test đầu tiên, nhóm nên có thể trả lời ba câu hỏi: hành vi nào là cốt lõi, điều kiện nào có thể làm kết quả thay đổi, và kết quả quan sát được nào chứng minh mỗi quy tắc đã được đáp ứng. Khi những câu trả lời đó được chuyển thành một test list rõ ràng và có thứ tự ưu tiên, TDD có thể bắt đầu với một trường hợp nhỏ, nhận phản hồi nhanh và mở rộng phạm vi kiểm thử theo từng vòng Red–Green–Refactor.
