# Ghi nhận câu hỏi chưa có lời giải thay vì tự suy diễn yêu cầu

Trong Test-Driven Development (TDD), test diễn đạt hành vi mà phần mềm cần bảo đảm. Nếu yêu cầu còn mơ hồ nhưng người viết test tự chọn một cách hiểu, test có thể biến suy đoán thành quy tắc có vẻ chính thức. Khi mã được triển khai theo test đó, nhóm có nguy cơ hoàn thành một hành vi chưa từng được người có thẩm quyền xác nhận.

Vì vậy, khi phân tích hành vi, hãy phân biệt điều đã biết, điều đang giả định và điều chưa có câu trả lời. Ghi lại câu hỏi còn mở, người hoặc nguồn có thể giải đáp, ảnh hưởng của nó và trạng thái xử lý. Chỉ chuyển một cách hiểu thành tiêu chí chấp nhận và test khi có đủ căn cứ. Cách làm này hỗ trợ thực hành TDD theo chu trình Red–Green–Refactor, sử dụng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh và thay đổi mã an toàn.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, trong chương **Phân tích hành vi**. Trọng tâm là quản lý sự chưa rõ ràng trong yêu cầu để test phản ánh hành vi được xác nhận, thay vì phản ánh suy đoán của người viết.

## 1. Vì sao không nên tự suy diễn yêu cầu?

Yêu cầu thực tế thường đến từ nhiều nguồn: mô tả sản phẩm, trao đổi với người dùng, quy định nghiệp vụ, giao diện hiện tại, API hoặc hành vi của hệ thống cũ. Các nguồn này có thể thiếu chi tiết hoặc mâu thuẫn. Một câu như “khóa tài khoản khi đăng nhập sai nhiều lần” chưa cho biết:

- “Nhiều lần” là bao nhiêu lần?
- Các lần sai được đếm trong khoảng thời gian nào?
- Đếm theo tài khoản, địa chỉ IP hay cả hai?
- Khi bị khóa, người dùng có thể mở khóa bằng cách nào?
- Bộ đếm được đặt lại sau lần đăng nhập thành công hay sau một khoảng thời gian?

Nếu lập trình viên tự chọn con số, khoảng thời gian và cách mở khóa rồi viết test, nhóm có thể hiểu nhầm rằng các quyết định đó đã được thống nhất. Một thay đổi sau này có thể khiến test thất bại, nhưng nguyên nhân thực chất là yêu cầu chưa được xác nhận từ đầu.

Tự suy diễn còn tạo ra một số rủi ro:

- **Sai hành vi nghiệp vụ:** phần mềm xử lý khác kỳ vọng của người dùng hoặc chủ sở hữu quy trình.
- **Sai phạm vi:** nhóm đầu tư vào hành vi chưa cần thiết hoặc bỏ qua trường hợp quan trọng.
- **Test khó bảo trì:** test bảo vệ một giả định không có nguồn gốc rõ ràng; khi giả định bị bác bỏ, nhiều test và mã liên quan phải sửa.
- **Tranh luận khó truy vết:** không ai biết quyết định đến từ tài liệu, người có thẩm quyền hay suy nghĩ riêng của người triển khai.
- **Rủi ro ở trường hợp biên:** những điều kiện như giá trị bằng ngưỡng, dữ liệu thiếu hoặc trạng thái chuyển tiếp thường bị quyết định tùy tiện.

Ghi nhận câu hỏi không làm chậm công việc một cách vô ích. Nó giúp nhóm nhìn thấy quyết định nào đang chặn thiết kế hoặc kiểm thử, đồng thời cho phép tiếp tục những phần đã có căn cứ.

## 2. Phân biệt sự kiện, giả định và câu hỏi mở

Khi đọc một yêu cầu, hãy phân loại thông tin trước khi thiết kế test:

| Loại thông tin | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Sự kiện đã xác nhận | Nội dung có nguồn đáng tin cậy và được người có thẩm quyền hoặc tài liệu chuẩn xác nhận | Có thể dùng làm cơ sở cho tiêu chí chấp nhận và test |
| Giả định tạm thời | Cách hiểu được chọn để khám phá hoặc ước lượng, nhưng chưa được xác nhận | Phải gắn nhãn, nêu người xác nhận và tránh coi là hành vi chính thức |
| Câu hỏi mở | Thông tin còn thiếu hoặc mâu thuẫn khiến chưa thể kết luận | Ghi rõ câu hỏi, tác động và người cần giải đáp |
| Quyết định đã chốt | Câu hỏi đã được giải quyết bằng quyết định có thể truy vết | Ghi nguồn, ngày, người quyết định và cập nhật yêu cầu/test liên quan |

Ví dụ, yêu cầu “khách hàng được hoàn tiền khi đơn bị hủy” là thông tin đã biết nếu được nêu trong tài liệu nghiệp vụ đã duyệt. Tuy nhiên, thời hạn hoàn tiền, phí có được hoàn hay không, và cách xử lý khi giao dịch thanh toán đã quyết toán có thể vẫn là câu hỏi mở.

Không đánh đồng “hệ thống hiện tại đang làm như vậy” với “nghiệp vụ yêu cầu phải làm như vậy”. Hành vi cũ là bằng chứng để điều tra, nhưng có thể là lỗi, ngoại lệ lịch sử hoặc quyết định đã hết hiệu lực. Hãy ghi rõ nguồn và mức độ tin cậy của từng thông tin.

## 3. Cách nhận diện điểm chưa rõ trong yêu cầu

Đọc yêu cầu và tìm những từ, điều kiện hoặc trạng thái có nhiều cách hiểu. Các nhóm sau thường giúp phát hiện câu hỏi cần làm rõ:

### Từ ngữ định tính hoặc không có ngưỡng

Những từ như “nhanh”, “thường xuyên”, “đủ lớn”, “hợp lệ”, “nhiều lần” hoặc “gần đây” cần được diễn giải bằng quy tắc có thể kiểm tra. Hãy hỏi ngưỡng cụ thể, đơn vị đo, khoảng thời gian và cách xử lý khi nằm đúng tại ngưỡng.

### Thiếu điều kiện đầu vào hoặc trạng thái ban đầu

Yêu cầu có thể mô tả kết quả nhưng bỏ qua điều kiện để đạt kết quả đó. Ví dụ: “gửi thông báo khi đơn được giao” chưa xác định trạng thái nào được xem là đã giao, có cần xác nhận từ đơn vị vận chuyển hay không, và xử lý thế nào nếu webhook được gửi lặp.

### Thiếu quy tắc cho trường hợp biên

Hãy xem xét dữ liệu rỗng, giá trị bằng không, âm, vượt giới hạn, trùng lặp, sai định dạng, thời điểm sát ranh giới và các trạng thái chuyển tiếp. Không phải mọi trường hợp đều cần câu hỏi riêng; chỉ ghi nhận những trường hợp mà đặc tả chưa xác định cách xử lý và kết quả có ý nghĩa.

### Mâu thuẫn giữa các nguồn

Ví dụ, tài liệu nói đơn đã thanh toán không thể hủy, nhưng giao diện hiện tại vẫn hiển thị nút hủy. Hãy ghi lại hai nguồn và yêu cầu người có thẩm quyền quyết định quy tắc ưu tiên. Đừng chọn nguồn thuận tiện hơn rồi xem đó là kết luận.

### Phụ thuộc bên ngoài hoặc yếu tố môi trường

Nếu hành vi phụ thuộc vào cổng thanh toán, dịch vụ gửi thư, đồng hồ hệ thống, múi giờ, dữ liệu bên thứ ba hoặc cấu hình triển khai, hãy xác định phần nào thuộc hợp đồng của sản phẩm và phần nào do phụ thuộc quyết định. Khi hợp đồng với bên ngoài chưa rõ, cần hỏi về phản hồi, lỗi, timeout, retry và tính lặp an toàn.

## 4. Viết một câu hỏi có thể được trả lời

Một câu hỏi tốt mô tả đúng điểm chưa biết và giúp người nhận đưa ra quyết định cụ thể. Tránh câu hỏi rộng như “Chức năng này hoạt động thế nào?”. Hãy tách thành các câu hỏi ngắn, mỗi câu tập trung vào một quyết định.

Ví dụ:

| Câu hỏi chưa tốt | Câu hỏi rõ hơn |
|---|---|
| Khi nào tài khoản bị khóa? | Tài khoản bị khóa sau bao nhiêu lần đăng nhập sai liên tiếp, và bộ đếm được tính trong khoảng thời gian nào? |
| Hủy đơn xử lý ra sao? | Đơn ở trạng thái `PAID` có được hủy không? Nếu có, khoản tiền đã thu được hoàn toàn bộ hay trừ phí? |
| Thông báo có cần gửi lại không? | Khi dịch vụ gửi thông báo timeout nhưng không rõ nhà cung cấp đã nhận yêu cầu hay chưa, hệ thống có retry không và làm thế nào tránh gửi trùng? |

Một câu hỏi nên có:

1. **Bối cảnh:** tính năng, luồng hoặc quy tắc đang được phân tích.
2. **Điểm chưa biết:** điều kiện, ngưỡng, trạng thái hoặc kết quả chưa được xác định.
3. **Các lựa chọn nếu hữu ích:** trình bày những phương án đang được cân nhắc mà không ngầm chọn một phương án.
4. **Tác động:** test, thiết kế, dữ liệu hoặc quyết định phát hành nào phụ thuộc vào câu trả lời.
5. **Người/nguồn cần xác nhận:** vai trò có thẩm quyền như chủ sản phẩm, chuyên gia nghiệp vụ, người phụ trách bảo mật hoặc chủ sở hữu tích hợp.

Không cần biến mọi câu hỏi thành biểu mẫu dài. Câu hỏi đơn giản có thể được ghi trong backlog hoặc trao đổi nhóm; điều quan trọng là câu trả lời và nguồn quyết định được lưu lại để người khác truy vết.

## 5. Duy trì sổ câu hỏi còn mở

Với một tính năng có nhiều điểm chưa rõ, dùng một danh sách câu hỏi hoặc decision log để nhóm cùng theo dõi. Một mục ghi nhận có thể có cấu trúc như sau:

| Trường | Nội dung cần ghi |
|---|---|
| ID | Mã ngắn, duy nhất để liên kết với issue, test hoặc tài liệu |
| Bối cảnh | Tính năng, luồng và yêu cầu liên quan |
| Câu hỏi | Một điểm chưa được xác định, viết dưới dạng có thể trả lời |
| Loại | Thiếu thông tin, mâu thuẫn, ngưỡng chưa rõ, phụ thuộc hoặc trường hợp biên |
| Nguồn hiện có | Tài liệu, cuộc trao đổi, quan sát hệ thống hoặc người cung cấp thông tin |
| Tác động | Điều gì chưa thể thiết kế, triển khai hoặc kiểm thử an toàn |
| Người cần xác nhận | Vai trò hoặc cá nhân chịu trách nhiệm quyết định |
| Trạng thái | Mới, đang chờ, đã trả lời, đã chấp nhận giả định hoặc bị thay thế |
| Kết luận và bằng chứng | Câu trả lời, người quyết định, ngày và liên kết nguồn |

Ví dụ về sổ câu hỏi cho chức năng khóa tài khoản:

| ID | Câu hỏi | Tác động | Trạng thái |
|---|---|---|---|
| AUTH-12 | Khóa sau bao nhiêu lần sai liên tiếp? | Chưa xác định được ngưỡng để viết test biên | Đang chờ chủ sản phẩm |
| AUTH-13 | Bộ đếm có được đặt lại sau đăng nhập thành công không? | Chưa xác định chuyển trạng thái và dữ liệu cần lưu | Đang chờ chuyên gia nghiệp vụ |
| AUTH-14 | Người dùng mở khóa bằng quy trình nào? | Chưa xác định được hành vi của tài khoản đang khóa | Đang chờ chủ sản phẩm |

Đặt trạng thái theo thực tế. “Đã hỏi” không có nghĩa là “đã trả lời”; “đang thảo luận” cũng không phải quyết định cuối cùng. Khi câu trả lời thay đổi, giữ dấu vết quyết định trước và ghi rõ kết luận mới thay thế nó.

## 6. Ví dụ thực hành: yêu cầu khóa tài khoản

Giả sử yêu cầu ban đầu là:

> Khóa tài khoản nếu người dùng đăng nhập sai nhiều lần để bảo vệ hệ thống.

Không nên lập tức viết test với con số tùy chọn như ba hoặc năm lần. Trước hết, tách thông tin:

| Nội dung | Phân loại | Lý do |
|---|---|---|
| Hệ thống cần có cơ chế khóa tài khoản khi đăng nhập sai | Đã nêu trong yêu cầu | Đây là hành vi mục tiêu được mô tả |
| Số lần sai cụ thể | Câu hỏi mở | Từ “nhiều” chưa xác định ngưỡng |
| Đếm liên tiếp hay cộng dồn trong một khoảng thời gian | Câu hỏi mở | Hai cách hiểu tạo ra hành vi khác nhau |
| Tài khoản bị khóa trong bao lâu | Câu hỏi mở | Chưa có thời hạn hoặc điều kiện mở khóa |
| Đăng nhập thành công có đặt lại bộ đếm không | Câu hỏi mở | Chưa xác định quy tắc chuyển trạng thái |

Tiếp theo, tạo các câu hỏi cụ thể cho chủ sản phẩm hoặc chuyên gia nghiệp vụ:

- Ngưỡng khóa là bao nhiêu lần đăng nhập sai? Lần sai thứ bao nhiêu làm tài khoản chuyển sang trạng thái khóa?
- Bộ đếm tính các lần sai liên tiếp hay các lần sai trong một cửa sổ thời gian? Cửa sổ được tính theo phút hay theo giờ?
- Một lần đăng nhập thành công có đặt lại bộ đếm không?
- Tài khoản được mở khóa tự động sau thời gian cố định, qua email xác minh hay nhờ hỗ trợ?
- Khi tài khoản đã khóa, lần đăng nhập tiếp theo trả thông báo nào và có tiếp tục tăng bộ đếm không?

Trong khi chờ câu trả lời, nhóm có thể tiếp tục những công việc không phụ thuộc vào quyết định này: xác định nơi lưu trạng thái tài khoản, khảo sát API hiện có, thiết kế ranh giới giữa dịch vụ xác thực và bộ đếm, hoặc chuẩn bị test fixture. Tuy nhiên, không nên khẳng định một giá trị ngưỡng hay hành vi mở khóa là yêu cầu chính thức.

Khi chủ sản phẩm xác nhận, ví dụ quyết định là “khóa sau lần sai thứ năm trong một cửa sổ 15 phút; đăng nhập thành công đặt lại bộ đếm; khóa kéo dài 30 phút”, hãy lưu lại quyết định cùng nguồn và thời điểm. Sau đó mới chuyển các quy tắc đã xác nhận thành test:

| Điều kiện | Kết quả mong đợi |
|---|---|
| Có bốn lần sai trong cửa sổ và tiếp tục nhập sai lần thứ năm | Tài khoản chuyển sang trạng thái khóa |
| Có bốn lần sai và lần tiếp theo thành công | Bộ đếm được đặt lại; tài khoản không bị khóa |
| Lần sai nằm ngoài cửa sổ 15 phút | Xử lý theo quy tắc cửa sổ đã xác nhận |
| Tài khoản đang khóa và chưa hết 30 phút | Đăng nhập bị từ chối theo hành vi đã thống nhất |
| Đã hết thời gian khóa | Tài khoản được phép thử đăng nhập theo quy tắc đã thống nhất |

Các trường hợp cụ thể như cách tính chính xác ranh giới 15 phút, múi giờ hoặc xử lý hai yêu cầu đăng nhập đồng thời vẫn cần được làm rõ nếu đặc tả chưa bao phủ chúng. Một câu trả lời cho câu hỏi này không tự động giải quyết mọi câu hỏi liên quan.

## 7. Từ câu trả lời đến tiêu chí chấp nhận và test

Sau khi câu hỏi được giải đáp, chuyển kết luận thành một quy tắc có thể quan sát và kiểm tra. Tiêu chí chấp nhận nên mô tả điều kiện ban đầu, hành động và kết quả mong đợi. Cấu trúc Given–When–Then có thể giúp câu chữ rõ ràng:

```gherkin
Scenario: Khóa tài khoản khi đạt ngưỡng đăng nhập sai
  Given tài khoản có bốn lần đăng nhập sai trong cửa sổ 15 phút
  When người dùng nhập sai mật khẩu lần thứ năm
  Then tài khoản chuyển sang trạng thái LOCKED
  And thời điểm hết khóa được đặt theo quy tắc 30 phút đã xác nhận
```

Đây chỉ là ví dụ sau khi các con số và quy tắc đã được chủ sở hữu nghiệp vụ xác nhận. Nếu chưa có xác nhận, không nên đặt các giá trị này vào test như thể chúng là sự thật. Có thể lưu kịch bản ở trạng thái nháp gắn với câu hỏi mở, nhưng không dùng nó làm căn cứ đánh dấu hành vi hoàn thành.

Khi triển khai bằng JUnit, các tiêu chí đã xác nhận có thể trở thành test tham số hóa để kiểm tra ngưỡng và trường hợp biên. Ví dụ minh họa dưới đây giả định ngưỡng và cửa sổ đã được phê duyệt:

```java
@ParameterizedTest
@CsvSource({
    "3, false",
    "4, true"
})
void updatesLockStateWhenFailureIsRecorded(int previousFailures, boolean expectedLocked) {
    Account account = accountWithFailures(previousFailures);

    authenticationService.recordFailedAttempt(account);

    assertEquals(expectedLocked, account.isLocked());
}
```

Đoạn mã chỉ minh họa cách gắn dữ liệu đầu vào với kết quả mong đợi; tên hàm, mô hình dữ liệu và API phụ thuộc vào thiết kế dự án. Test cần bao phủ cả trường hợp ngay trước ngưỡng, tại ngưỡng và sau ngưỡng. Nếu quy tắc phụ thuộc đồng hồ hoặc bộ lưu trữ, hãy đưa các phụ thuộc đó qua ranh giới có thể kiểm soát và dùng đồng hồ cố định hoặc test double phù hợp.

Trong chu trình TDD:

1. **Trước Red:** xác nhận câu hỏi ảnh hưởng đến hành vi đã có câu trả lời đủ rõ. Nếu chưa, ghi lại và đánh dấu phần test phụ thuộc là đang chờ.
2. **Red:** viết test mô tả một quy tắc đã xác nhận và chạy để thấy test thất bại vì hành vi chưa được triển khai.
3. **Green:** viết phần mã tối thiểu để test đạt, rồi chạy các test liên quan.
4. **Refactor:** cải thiện cấu trúc trong khi giữ nguyên hành vi được test bảo vệ.
5. **Cập nhật câu hỏi:** nếu quá trình triển khai phát hiện thêm trường hợp chưa rõ, mở câu hỏi mới thay vì tự thêm quy tắc vào mã.

Test double giúp cô lập phụ thuộc trong các tình huống chưa cần tích hợp hệ thống thật. Tuy nhiên, một stub hoặc mock chỉ tạo ra phản hồi kiểm soát được; nó không thể xác nhận thay chủ sở hữu nghiệp vụ rằng phản hồi đó là quy tắc đúng. Căn cứ của expected result vẫn phải đến từ yêu cầu đã được xác nhận.

## 8. Khi chưa nhận được câu trả lời

Không phải câu hỏi nào cũng được giải đáp ngay. Hãy quản lý trạng thái và ảnh hưởng của việc chờ để nhóm có thể quyết định bước tiếp theo:

- **Tiếp tục phần độc lập:** phân tích các quy tắc đã rõ, thiết kế ranh giới, chuẩn bị môi trường hoặc viết test cho hành vi không bị câu hỏi ảnh hưởng.
- **Tạm hoãn phần phụ thuộc:** đánh dấu test, quyết định thiết kế hoặc hạng mục triển khai đang chờ; ghi rõ điều kiện để tiếp tục.
- **Đề xuất giả định có kiểm soát:** nếu dự án cần tiến triển, trình bày giả định, lý do, tác động, người có thẩm quyền chấp thuận và thời điểm xem xét lại. Không tự phê duyệt giả định của chính mình khi quyết định thuộc quyền của người khác.
- **Đánh giá rủi ro:** nếu câu hỏi ảnh hưởng đến bảo mật, quyền riêng tư, tiền, dữ liệu hoặc khả năng khôi phục, cần có câu trả lời có thẩm quyền trước khi phát hành hành vi liên quan.
- **Cập nhật khi có thông tin mới:** ghi quyết định và sửa tiêu chí chấp nhận, test hoặc tài liệu bị ảnh hưởng. Nếu một giả định được chấp thuận tạm thời, ghi rõ phạm vi và hạn xem xét.

Nếu các nguồn đưa ra câu trả lời khác nhau, ghi lại sự mâu thuẫn và yêu cầu người có thẩm quyền quyết định. Không tự chọn câu trả lời mới nhất hoặc dễ thực hiện nhất nếu quy trình không quy định nguồn nào có quyền ưu tiên.

## 9. Những lỗi thường gặp khi quản lý câu hỏi mở

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Biến giả định thành expected result | Test bảo vệ hành vi chưa được xác nhận | Gắn nhãn giả định, lưu nguồn và xin xác nhận trước khi chốt test |
| Ghi câu hỏi quá chung chung | Người nhận không biết cần quyết định điều gì | Tách câu hỏi theo ngưỡng, điều kiện, trạng thái và kết quả |
| Chỉ ghi câu trả lời trong chat | Quyết định dễ mất dấu khi thành viên thay đổi | Cập nhật issue, decision log hoặc tài liệu có thể truy vết |
| Coi việc không có phản hồi là đồng ý | Giả định tự trở thành quy tắc | Giữ trạng thái chờ cho đến khi có xác nhận theo quy trình |
| Hỏi nhiều vấn đề trong một câu | Câu trả lời có thể chỉ giải quyết một phần | Tách thành các câu hỏi độc lập và liên kết chúng với cùng bối cảnh |
| Xóa câu hỏi sau khi được trả lời | Không còn dấu vết lý do của quyết định | Lưu câu trả lời, người quyết định và ngày xác nhận |
| Không mở câu hỏi mới khi phát hiện ngoại lệ | Mã và test tiếp tục dựa trên hiểu biết chưa đầy đủ | Ghi nhận ngoại lệ mới và đánh giá các test bị ảnh hưởng |
| Dùng mock để thay cho xác nhận nghiệp vụ | Test chạy ổn nhưng kiểm tra sai quy tắc | Tách câu hỏi nghiệp vụ khỏi cách cô lập phụ thuộc kỹ thuật |

## 10. Checklist trước khi biến yêu cầu thành test

- [ ] Đã xác định nguồn của từng quy tắc quan trọng.
- [ ] Đã phân biệt sự kiện đã xác nhận, giả định và câu hỏi mở.
- [ ] Các từ định tính, ngưỡng, điều kiện, trạng thái và trường hợp biên đã được xem xét.
- [ ] Mỗi câu hỏi có nội dung cụ thể, tác động và người hoặc vai trò cần xác nhận.
- [ ] Câu trả lời được lưu cùng nguồn, người quyết định và thời điểm.
- [ ] Expected result của test dựa trên quy tắc đã xác nhận hoặc giả định được phê duyệt rõ ràng.
- [ ] Test không dùng phản hồi của test double làm bằng chứng rằng quy tắc nghiệp vụ là đúng.
- [ ] Những câu hỏi chưa giải quyết được liên kết với hạng mục đang chờ và có người theo dõi.
- [ ] Khi có quyết định mới, các tiêu chí chấp nhận và test liên quan được cập nhật.

Ghi nhận câu hỏi chưa có lời giải giúp nhóm nhìn thấy ranh giới giữa điều đã biết và điều cần quyết định. Khi chỉ đưa những quy tắc có căn cứ vào tiêu chí chấp nhận và test, chu trình Red–Green–Refactor tạo ra phản hồi đáng tin cậy hơn, giảm việc sửa lại do suy đoán và giúp hành vi phần mềm có thể truy vết đến quyết định nghiệp vụ.
