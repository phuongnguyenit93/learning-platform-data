# Tránh đo mức thực hành TDD bằng tỷ lệ bao phủ hoặc số kiểm thử đơn thuần

Khi một nhóm áp dụng Test-Driven Development (TDD), câu hỏi thường xuất hiện sau vài sprint là: “Chúng ta đã thực hành TDD tốt đến mức nào?”. Tỷ lệ bao phủ mã nguồn (code coverage) và số lượng test rất dễ lấy từ công cụ, vì vậy chúng thường được dùng làm câu trả lời. Nhưng hai con số đó không cho biết nhóm có viết test trước khi triển khai, có nhận được phản hồi Red–Green–Refactor đúng lúc hay test có phát hiện được lỗi quan trọng hay không.

Một dự án có thể đạt 95% coverage nhờ test chỉ chạy qua các dòng code mà không kiểm tra kết quả có ý nghĩa. Một dự án khác có hàng nghìn test nhưng phần lớn kiểm tra getter, setter hoặc chi tiết nội bộ. Ngược lại, một nhóm có ít test hơn nhưng tập trung vào hành vi quan trọng, phát hiện lỗi sớm và giúp refactor an toàn có thể đang thực hành TDD hiệu quả hơn.

Điều đó không có nghĩa coverage và số test vô dụng. Chúng là tín hiệu chẩn đoán hữu ích khi được đặt trong bối cảnh. Sai lầm là biến chúng thành mục tiêu duy nhất, dùng để xếp hạng cá nhân hoặc kết luận chất lượng TDD. Muốn đánh giá đúng, nhóm cần xem xét nhiều bằng chứng: chất lượng test, tốc độ phản hồi, khả năng phát hiện lỗi, mức độ ổn định, sự an toàn khi thay đổi và cách mọi người cộng tác quanh hành vi cần xây dựng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao coverage và số lượng test không đo trực tiếp chất lượng thực hành TDD.
- Phân biệt chỉ số hoạt động, chỉ số chất lượng và kết quả sản phẩm.
- Đánh giá test qua khả năng phát hiện lỗi, mức độ gắn với hành vi và khả năng chẩn đoán.
- Chọn một nhóm tín hiệu cân bằng để quan sát tiến bộ của đội.
- Dùng coverage, mutation testing và dữ liệu CI như công cụ tìm vùng rủi ro thay vì mục tiêu tối ưu máy móc.
- Đo thời gian phản hồi và độ ổn định của bộ test.
- Tổ chức review và retrospective để cải thiện quy trình mà không biến chỉ số thành áp lực cá nhân.
- Xây dựng cách đánh giá phù hợp với bối cảnh, rủi ro và giai đoạn của sản phẩm.

## 1. Đo TDD thực sự cần trả lời câu hỏi nào?

TDD là một cách phát triển phần mềm qua chu trình lặp: viết một test thể hiện hành vi chưa được đáp ứng, chạy test để thấy Red, viết phần triển khai tối thiểu để đạt Green, rồi Refactor khi vẫn giữ test xanh. Trong thực tế, TDD còn gắn với việc làm rõ yêu cầu, thiết kế API từ góc nhìn người gọi và cộng tác để hiểu hành vi.

Vì vậy, khi đánh giá mức độ thực hành TDD, nhóm cần trả lời nhiều câu hỏi hơn “có bao nhiêu test?”:

- Test có được dùng để khám phá và làm rõ hành vi trước khi triển khai không?
- Vòng phản hồi có đủ nhanh để nhóm thử nghiệm các bước nhỏ không?
- Test có phát hiện những sai lệch có ý nghĩa đối với người dùng và hệ thống không?
- Khi test thất bại, nhóm có hiểu nguyên nhân và tìm được vị trí cần sửa không?
- Test có cho phép refactor mà không khóa cấu trúc nội bộ không?
- Bộ test có ổn định khi chạy lặp lại, chạy riêng và chạy song song không?
- Các quy tắc rủi ro cao có được bảo vệ ở đúng ranh giới không?
- Nhóm có thống nhất cách hiểu yêu cầu và dùng ví dụ chung để kiểm chứng không?

Không một con số riêng lẻ nào trả lời đầy đủ những câu hỏi này. Cần kết hợp dữ liệu định lượng với quan sát kỹ thuật và trao đổi trong nhóm.

### Đánh giá mức thực hành khác với đánh giá số lượng đầu ra

Coverage, số test, số dòng test hoặc số lần chạy test chủ yếu mô tả khối lượng hay phạm vi thực thi. Chúng không trực tiếp đo việc test có được viết trước code hoặc có giúp thiết kế tốt hơn hay không.

Một nhóm có thể tăng số test bằng cách chia một scenario thành nhiều test nhỏ nhưng không tăng thêm hành vi được bảo vệ. Một nhóm có thể tăng coverage bằng cách thực thi các nhánh mà không assert kết quả. Nếu dùng các con số đó làm mục tiêu, mọi người có động cơ tối ưu con số thay vì cải thiện chất lượng.

## 2. Vì sao coverage không phải thước đo chất lượng TDD?

Code coverage cho biết một phần mã nguồn đã được thực thi khi chạy một tập test. Tùy công cụ, coverage có thể được đo theo dòng, câu lệnh, nhánh hoặc điều kiện. Mỗi loại trả lời một câu hỏi khác nhau về phạm vi thực thi.

Coverage không chứng minh:

- Test được viết trước khi code.
- Assertion kiểm tra đúng hành vi.
- Test có thể phát hiện lỗi nếu kết quả bị sai.
- Các trường hợp biên và lỗi quan trọng đã được bao phủ.
- Test ổn định hoặc dễ chẩn đoán.
- Thiết kế có dễ thay đổi hay không.

### Ví dụ: coverage cao nhưng assertion yếu

```java
@Test
void calculatesOrderTotal() {
    Order order = new Order();
    order.addLine("BOOK", 2, 5000);
    order.addLine("PEN", 3, 1000);

    order.totalInCents();
}
```

Test gọi `totalInCents()` nên các dòng tính toán có thể được thực thi và coverage tăng. Nhưng test không kiểm tra kết quả. Nếu phương thức luôn trả `0`, test vẫn xanh.

Một test có assertion:

```java
@Test
void calculatesOrderTotalFromAllLines() {
    Order order = new Order();
    order.addLine("BOOK", 2, 5000);
    order.addLine("PEN", 3, 1000);

    assertEquals(13000, order.totalInCents());
}
```

Test thứ hai cung cấp bằng chứng mạnh hơn cho quy tắc tính tổng. Dù vậy, một ví dụ duy nhất vẫn chưa đủ để chứng minh các trường hợp biên như số lượng 0, giá âm hoặc tràn số đã được xử lý.

### Coverage hữu ích ở vai trò nào?

Coverage có thể giúp nhóm:

- Phát hiện module quan trọng chưa có test chạy qua.
- Tìm nhánh ít được thực thi.
- Nhận ra test suite không chạm đến code mới.
- So sánh xu hướng theo thời gian trong cùng một codebase.
- Chọn vùng cần bổ sung test dựa trên rủi ro.

Hãy dùng coverage để hỏi “vùng nào đang thiếu bằng chứng?” thay vì kết luận “coverage cao nghĩa là test tốt”. Một nhánh có coverage thấp nhưng ít rủi ro có thể ít quan trọng hơn một nhánh thanh toán có coverage cao nhưng assertion yếu.

## 3. Vì sao số lượng test cũng gây hiểu nhầm?

Số lượng test không cho biết mỗi test bảo vệ bao nhiêu hành vi, có độc lập hay không và có thể phát hiện lỗi gì. Một test lớn có thể kiểm tra một workflow quan trọng; mười test nhỏ có thể chỉ kiểm tra cùng một getter với các giá trị gần giống nhau.

Số test có thể tăng vì:

- Nhóm thêm trường hợp nghiệp vụ mới.
- Một parameterized test được tách thành nhiều test riêng.
- Test bị nhân bản khi refactor.
- Nhiều test kiểm tra chi tiết nội bộ.
- Framework hoặc công cụ thay đổi cách đếm.

Số test cũng có thể giảm mà chất lượng tăng: nhóm loại bỏ test trùng lặp, thay nhiều test giòn bằng một số test theo hợp đồng, hoặc chuyển kiểm thử sang đúng ranh giới.

### Ví dụ hai bộ test có cùng số lượng

| Bộ test A | Bộ test B |
|---|---|
| 20 test gọi getter và setter | 5 test cho luồng đặt hàng, 5 test cho quy tắc giá, 5 test cho lỗi thanh toán, 5 test cho trường hợp biên |
| Nhiều assertion kiểm tra giá trị mặc định | Assertion kiểm tra trạng thái, số tiền và tác động bên ngoài |
| Ít test thất bại khi logic nghiệp vụ sai | Có test phát hiện sai ngưỡng, sai trạng thái và xử lý lặp |
| Khó nhận ra hành vi người dùng được bảo vệ | Tên test liên kết rõ với quy tắc nghiệp vụ |

Hai bộ đều có 20 test nhưng bằng chứng mà chúng cung cấp khác nhau đáng kể. Vì vậy, không nên đặt mục tiêu “thêm 50 test mỗi sprint” nếu chưa biết những test đó bảo vệ hành vi nào.

## 4. Những tín hiệu tốt hơn để đánh giá thực hành TDD

Không có một chỉ số thay thế hoàn hảo. Hãy dùng một tập tín hiệu cân bằng, mỗi tín hiệu trả lời một câu hỏi cụ thể. Có thể chia thành năm nhóm.

### Chất lượng hành vi được bảo vệ

- Các hành vi quan trọng có test rõ ràng không?
- Test có kiểm tra kết quả và tác động quan sát được không?
- Trường hợp biên, nhánh lỗi và chuyển trạng thái có được xem xét không?
- Test có thể phát hiện một lỗi hợp lý nếu implementation sai không?

### Tốc độ phản hồi

- Test đơn vị có chạy đủ nhanh để hỗ trợ vòng lặp ngắn không?
- Thời gian từ lúc thay đổi đến khi nhận được kết quả test là bao lâu?
- Test tích hợp có được đặt đúng giai đoạn để không làm chậm mọi vòng lặp không?
- Developer có phải chờ CI quá lâu mới biết lỗi không?

### Độ ổn định và khả năng chẩn đoán

- Test có thất bại ngẫu nhiên khi không có thay đổi code không?
- Khi thất bại, thông báo có chỉ ra điều kiện và kết quả sai không?
- Test có độc lập với thứ tự chạy, dữ liệu dùng chung và môi trường máy không?
- Thời gian điều tra một test đỏ có giảm không?

### Khả năng thay đổi thiết kế

- Nhóm có thể refactor mà không phải sửa hàng loạt test không liên quan không?
- Test có tập trung vào hợp đồng thay vì private method hoặc cấu trúc nội bộ không?
- Phụ thuộc bên ngoài có được đặt ở ranh giới kiểm soát được không?
- API mới có dễ dùng và dễ kiểm thử không?

### Kết quả đối với sản phẩm

- Lỗi có được phát hiện trước khi đến người dùng không?
- Số lỗi hồi quy nghiêm trọng có xu hướng giảm không?
- Thời gian khôi phục sau lỗi có cải thiện không?
- Thay đổi có được phát hành thường xuyên và an toàn hơn không?

Các nhóm tín hiệu này cần được đọc cùng nhau. Ví dụ, suite chạy nhanh nhưng không kiểm tra hành vi quan trọng vẫn chưa đủ. Một suite mạnh nhưng chậm đến mức nhóm tránh chạy cũng không hỗ trợ tốt cho TDD.

## 5. Đo chất lượng test bằng khả năng phát hiện lỗi

Một cách đặt câu hỏi hữu ích là: “Nếu code sai theo một cách có thể xảy ra, test nào sẽ đỏ?”. Câu hỏi này hướng review về khả năng phát hiện lỗi thay vì số lượng assertion.

### Kiểm tra expected có độc lập không

Expected value nên được suy ra từ quy tắc hoặc dữ liệu ví dụ, không gọi lại cùng logic đang kiểm tra. Nếu test dùng chính phương thức `calculateTotal()` để tính expected, rồi so sánh với `calculateTotal()` lần nữa, test không có khả năng phát hiện lỗi trong phương thức đó.

### Kiểm tra các lỗi hợp lý

Với quy tắc miễn phí vận chuyển từ 1.000.000 xu, những lỗi có thể xảy ra gồm:

- Dùng `>` thay vì `>=`.
- Bỏ qua vùng giao hàng.
- Trả phí cố định cho mọi đơn.
- Dùng tổng tiền trước giảm giá thay vì sau giảm giá.
- Nhầm đơn vị đồng và xu.

Test nên chọn ví dụ làm lộ các khác biệt này. Không cần tạo một test cho mọi dòng code; hãy bảo vệ những quyết định nghiệp vụ quan trọng.

### Mutation testing như một tín hiệu bổ sung

Mutation testing là kỹ thuật cố ý tạo thay đổi nhỏ trong code, chẳng hạn đảo điều kiện, thay toán tử hoặc thay giá trị trả về, rồi xem test có phát hiện thay đổi đó không. Nếu mutation vẫn sống (survived), có thể test chưa kiểm tra kết quả liên quan hoặc nhánh đó chưa được thực thi.

Mutation score thường được tính dựa trên số mutation bị test phát hiện trong số mutation có thể đánh giá. Nhưng score cũng có giới hạn:

- Một số mutation không làm thay đổi hành vi quan sát được (equivalent mutants).
- Mutation tool có thể tạo thay đổi không thực tế.
- Score cao không chứng minh yêu cầu nghiệp vụ đã đầy đủ.
- Một mutation quan trọng có thể bị bỏ sót dù tổng score cao.

Hãy dùng mutation testing để tìm điểm yếu cụ thể trong test suite, không biến một ngưỡng score duy nhất thành mục tiêu cho mọi module.

## 6. Quan sát vòng phản hồi Red–Green–Refactor

TDD dựa vào vòng lặp ngắn. Nếu test chạy mất nhiều phút hoặc CI chỉ phản hồi sau hàng giờ, nhóm khó thử nghiệm thay đổi nhỏ và dễ trì hoãn việc viết test.

Các chỉ số có thể quan sát:

| Tín hiệu | Cách hiểu |
|---|---|
| Thời gian chạy unit test cục bộ | Chi phí của vòng phản hồi nhanh |
| Thời gian CI cho nhóm test nhanh | Thời gian chờ trước khi nhận tín hiệu sớm |
| Thời gian từ commit đến kết quả pipeline | Độ trễ phát hiện vấn đề trong thay đổi tích hợp |
| Tỷ lệ test flaky | Mức độ tin cậy của kết quả test |
| Thời gian điều tra lỗi test | Khả năng chẩn đoán từ tên, assertion và log |
| Số lần phải chạy lại CI do test không ổn định | Chi phí do nhiễu trong quy trình |

Không cần tối ưu mọi con số cùng lúc. Hãy tìm điểm gây cản trở rõ nhất. Nếu unit test chạy nhanh nhưng integration test mất 20 phút, có thể tách suite và đặt lịch chạy phù hợp. Nếu nhiều test flaky do thời gian hoặc mạng, hãy xử lý nguyên nhân thay vì tăng retry CI.

### Đừng đánh đồng test đỏ với thất bại của nhóm

Trong TDD, test đỏ là tín hiệu mong muốn ở bước Red. Một lần test đỏ trước khi triển khai không phải lỗi quy trình. Điều cần quan sát là nhóm có nhận biết rõ vì sao test đỏ, có chuyển sang Green bằng thay đổi nhỏ và có giữ suite ổn định sau refactor hay không.

Không nên dùng số lần test đỏ làm KPI. Nó có thể khuyến khích tạo test thất bại giả tạo hoặc làm mọi người ngại thử nghiệm. Hãy quan sát cách nhóm sử dụng tín hiệu Red–Green–Refactor trong quá trình phát triển.

## 7. Đo độ ổn định của bộ test

Một test suite đáng tin cậy phải cho kết quả nhất quán khi code và điều kiện đầu vào không thay đổi. Test flaky làm suy giảm niềm tin: khi pipeline đỏ, nhóm không biết đó là regression hay nhiễu môi trường.

### Tỷ lệ flaky

Có thể theo dõi số test được xác định là flaky trên tổng số test đã chạy trong một khoảng thời gian. Cần định nghĩa rõ “flaky”: test có lúc đạt, lúc thất bại trong cùng revision và điều kiện tương đương mà không có thay đổi sản phẩm.

Đừng kết luận flaky chỉ từ một lần rerun đạt. Có thể lỗi phụ thuộc tải, lịch thực thi hoặc dữ liệu dùng chung. Hãy lưu lịch sử thất bại, seed, môi trường, thời gian và log để tìm nguyên nhân.

### Thời gian xử lý flaky test

Ngoài tỷ lệ, hãy quan sát thời gian từ khi phát hiện đến khi sửa nguyên nhân. Một test flaky bị bỏ qua trong nhiều tuần vẫn làm giảm độ tin cậy của suite, dù tỷ lệ tổng thể thấp.

### Chính sách quarantine

Nếu cần tạm thời cách ly test flaky để bảo vệ pipeline, hãy:

- Ghi rõ lý do và người chịu trách nhiệm.
- Tạo công việc sửa nguyên nhân với thời hạn xem xét.
- Tiếp tục chạy test ở một pipeline riêng để không mất tín hiệu.
- Không dùng quarantine như cách xóa lỗi khỏi số liệu.

## 8. Đánh giá khả năng refactor an toàn

Một lợi ích quan trọng của TDD là tạo mạng lưới kiểm thử giúp thay đổi cấu trúc mà vẫn bảo vệ hành vi. Nhưng coverage cao không đảm bảo điều đó. Test có thể gắn quá chặt vào cách triển khai và thất bại mỗi khi tên lớp hoặc thứ tự gọi thay đổi.

Hãy quan sát:

- Khi đổi cấu trúc nội bộ mà không đổi hành vi, bao nhiêu test phải sửa?
- Test có kiểm tra API và kết quả công khai không?
- Có nhiều test phải dùng reflection hoặc truy cập private field không?
- Mock có được đặt ở ranh giới collaborator hay phủ kín mọi đối tượng?
- Một thay đổi nhỏ có cần cập nhật fixture ở nhiều module không?
- Reviewer có thể hiểu hợp đồng từ test mà không đọc toàn bộ implementation không?

### Ví dụ test gắn với triển khai

```java
verify(order).calculateTax();
verify(order).calculateDiscount();
verify(order).rebuildSummary();
```

Nếu các phương thức này chỉ là helper nội bộ, test khóa cách `Order` tổ chức công việc. Một refactor gộp hoặc tách logic có thể làm test thất bại dù tổng tiền không đổi.

### Ví dụ test theo hành vi

```java
assertEquals(13000, order.totalInCents());
```

Assertion theo kết quả cho phép thay đổi cấu trúc bên trong. Tuy nhiên, nếu thứ tự gọi một collaborator là yêu cầu nghiệp vụ, chẳng hạn lưu biên nhận trước khi gửi email, test tương tác vẫn cần giữ thứ tự đó. Review cần dựa trên hợp đồng chứ không áp dụng quy tắc “không bao giờ verify”.

## 9. Đo kết quả sản phẩm mà TDD hướng tới

TDD là phương pháp phát triển, không phải mục tiêu kinh doanh độc lập. Nhóm nên xem nó có giúp cải thiện kết quả mà tổ chức quan tâm hay không.

Một số tín hiệu ở cấp sản phẩm và delivery:

- **Defect escape:** lỗi được phát hiện sau khi phát hành, đặc biệt lỗi hồi quy.
- **Change failure rate:** tỷ lệ thay đổi gây sự cố hoặc cần rollback/hotfix.
- **Time to restore:** thời gian khôi phục khi có sự cố.
- **Lead time for changes:** thời gian từ khi bắt đầu thay đổi đến khi phát hành.
- **Tần suất phát hành:** khả năng đưa thay đổi nhỏ vào sử dụng thường xuyên.
- **Chi phí sửa lỗi:** thời gian điều tra, sửa và xác minh lỗi sau phát hành.

Đây là các tín hiệu cấp hệ thống, chịu ảnh hưởng của nhiều yếu tố ngoài TDD như kiến trúc, review, CI/CD, vận hành và quy trình phát hành. Không thể quy mọi cải thiện hoặc suy giảm cho TDD một cách đơn giản.

Hãy dùng chúng để đặt câu hỏi: “Những thay đổi nhỏ có được phát hành an toàn hơn không?”, “Lỗi hồi quy có giảm không?” và “Thời gian nhận phản hồi có cải thiện không?”. Kết hợp với bằng chứng test để hiểu mối liên hệ, tránh tuyên bố nhân quả chỉ từ một biểu đồ.

## 10. Dùng một scorecard cân bằng thay vì một KPI duy nhất

Một scorecard tốt không cần quá nhiều chỉ số. Nó nên bao gồm các góc nhìn khác nhau và giúp nhóm quyết định cải thiện điều gì tiếp theo.

Ví dụ scorecard theo tháng:

| Góc nhìn | Tín hiệu | Câu hỏi thảo luận |
|---|---|---|
| Hành vi | Các quy tắc rủi ro cao có test rõ không? | Hành vi nào vẫn chưa có bằng chứng đủ mạnh? |
| Chất lượng test | Test có phát hiện mutation hoặc lỗi hồi quy đại diện không? | Test nào đang xanh dù implementation sai? |
| Phản hồi | Thời gian chạy suite nhanh và CI | Vòng lặp nào đang chậm nhất? |
| Độ tin cậy | Flaky rate và thời gian xử lý flaky | Test nào làm nhóm mất niềm tin? |
| Thiết kế | Số test bị ảnh hưởng bởi refactor không đổi hành vi, kèm review định tính | Test có đang khóa chi tiết nội bộ? |
| Sản phẩm | Lỗi hồi quy sau phát hành và thời gian khôi phục | Rủi ro nào vẫn lọt qua các lớp kiểm thử? |
| Cộng tác | Ví dụ nghiệp vụ được làm rõ và review test | Nhóm có cùng hiểu hành vi trước khi code không? |

Scorecard nên là công cụ hội thoại, không phải bảng điểm. Không nhất thiết phải gán trọng số và tính ra một “TDD score” tổng hợp. Một con số tổng có thể che khuất việc một chiều rất tốt nhưng một chiều khác đang có rủi ro.

### Dùng xu hướng thay vì ngưỡng tuyệt đối

Một module mới, một hệ thống legacy và một thư viện tính toán thuần có đặc điểm khác nhau. Ngưỡng coverage 80% có thể phù hợp với một vùng nhưng không có ý nghĩa ở vùng khác. Hãy quan sát xu hướng trong cùng phạm vi và tìm nguyên nhân khi có thay đổi bất thường.

## 11. Đặt mục tiêu cải thiện có thể hành động

Chỉ số chỉ hữu ích khi dẫn đến hành động cụ thể. Sau khi xem scorecard, nhóm nên chọn một hoặc hai cải thiện cho chu kỳ tiếp theo.

Ví dụ:

- Nếu test suite chậm, tách test đơn vị khỏi integration test và giảm fixture nặng.
- Nếu flaky rate cao, điều tra test phụ thuộc thời gian, mạng hoặc trạng thái dùng chung.
- Nếu test không phát hiện lỗi ngưỡng, bổ sung ví dụ ngay dưới, tại và ngay trên ngưỡng.
- Nếu refactor thường làm test thất bại, xem lại assertion và cách mock.
- Nếu lỗi nghiệp vụ lọt ra production, cùng chuyên gia nghiệp vụ bổ sung ví dụ và acceptance test.
- Nếu CI phản hồi quá muộn, đưa test nhanh vào giai đoạn sớm hơn và tối ưu pipeline.

### Viết mục tiêu theo kết quả, không theo khối lượng

Mục tiêu kém:

> Tăng coverage từ 70% lên 85% trong sprint này.

Mục tiêu tốt hơn:

> Bảo vệ các nhánh quyết định hoàn tiền có rủi ro cao bằng test cho ngày cuối thời hạn, đơn chưa giao và yêu cầu lặp; giữ thời gian chạy nhóm test dưới mức mà nhóm có thể chạy thường xuyên.

Mục tiêu thứ hai nói rõ hành vi và ràng buộc phản hồi. Coverage có thể được xem sau đó để biết vùng code liên quan đã được thực thi hay chưa.

## 12. Tránh biến metric thành công cụ xếp hạng cá nhân

Khi coverage hoặc số test trở thành KPI cá nhân, hành vi có thể bị bóp méo:

- Viết test dễ để tăng số lượng.
- Thêm assertion không có ý nghĩa để đạt coverage.
- Tránh sửa module có coverage thấp vì sợ bị đánh giá.
- Chia test thành nhiều test nhỏ chỉ để tăng count.
- Chuyển test khó hoặc flaky sang trạng thái bỏ qua để cải thiện số liệu.
- Tạo áp lực phải có test cho mọi dòng dù không có rủi ro nghiệp vụ tương ứng.

Những hành vi này làm metric đẹp lên nhưng không nhất thiết làm phần mềm an toàn hơn.

### Đánh giá ở cấp nhóm và hệ thống

TDD là một thực hành cộng tác. Chất lượng phụ thuộc vào việc làm rõ yêu cầu, thiết kế, review, công cụ, CI và kiến thức chung. Không nên dùng một con số coverage để đánh giá năng lực của một cá nhân.

Hãy dùng metric để tìm vấn đề của quy trình và hệ thống, không để tìm người phải chịu trách nhiệm. Khi một test flaky, câu hỏi đầu tiên là điều kiện nào khiến test không ổn định và nhóm có thể sửa hệ thống kiểm thử ra sao.

## 13. Quan sát thực hành TDD mà không biến nó thành giám sát

Một số khía cạnh của TDD là trình tự hoạt động và cách cộng tác, khó đo chính xác từ báo cáo CI. Có thể quan sát thông qua:

- Review một số thay đổi đại diện để xem test có dẫn dắt hành vi không.
- Pairing hoặc mob programming để trao đổi cách chọn ví dụ và thiết kế test.
- Lịch sử commit khi nó hữu ích để hiểu quá trình Red–Green–Refactor.
- Retrospective về thời gian phản hồi, test flaky và lỗi lọt qua.
- Trao đổi với người phát triển về test nào giúp họ tự tin refactor và test nào gây cản trở.

Không cần theo dõi từng lần nhấn phím hoặc yêu cầu mọi commit phải có một commit Red riêng. Lịch sử Git không phải bản ghi đầy đủ của suy nghĩ và thử nghiệm. Có người squash commit, dùng interactive rebase hoặc phát triển qua nhiều lần thử trong working tree.

### Dùng bằng chứng định tính có cấu trúc

Trong một buổi review mẫu, nhóm có thể cùng xem:

1. Yêu cầu và ví dụ ban đầu.
2. Test nào diễn đạt ví dụ đó.
3. Cách test thất bại khi hành vi chưa có.
4. Phần triển khai tối thiểu để đạt Green.
5. Refactor nào được thực hiện và test bảo vệ điều gì.

Mục tiêu là học cách cải thiện, không chấm điểm người viết. Một buổi trao đổi tốt có thể phát hiện rằng yêu cầu còn mơ hồ hoặc API khó kiểm thử, dù mọi metric đều đang đạt.

## 14. Phân tầng test để cân bằng tốc độ và độ tin cậy

TDD không có nghĩa mọi bằng chứng đều phải đến từ unit test. Một bộ test có thể gồm nhiều lớp:

| Lớp test | Vai trò | Cách dùng khi đánh giá |
|---|---|---|
| Unit test | Phản hồi nhanh cho quy tắc nhỏ | Kiểm tra chất lượng ví dụ, assertion và tốc độ |
| Component test | Xác nhận một thành phần cùng các phụ thuộc được kiểm soát | Kiểm tra hợp đồng ở ranh giới module |
| Integration test | Xác nhận adapter và hạ tầng ghép nối đúng | Đánh giá độ ổn định, dữ liệu và môi trường |
| Contract test | Xác nhận consumer/provider thống nhất giao thức | Theo dõi thay đổi API và tương thích |
| End-to-end test | Bảo vệ một số luồng người dùng quan trọng | Đánh giá hành vi xuyên hệ thống, giữ số lượng có mục tiêu |

Một bộ test chỉ có unit test có thể bỏ sót lỗi SQL, HTTP hoặc cấu hình. Một bộ test chỉ có end-to-end test có thể quá chậm để hỗ trợ vòng TDD ngắn. Cần chọn lớp phù hợp với rủi ro và đặt chúng vào pipeline hợp lý.

## 15. Ví dụ đánh giá một nhóm qua hai giai đoạn

Giả sử nhóm A có các số liệu sau:

| Chỉ số | Tháng đầu | Sau ba tháng |
|---|---:|---:|
| Line coverage | 72% | 91% |
| Số test | 420 | 900 |
| Thời gian unit suite | 3 phút | 14 phút |
| Test flaky mỗi tuần | 2 | 18 |
| Lỗi hồi quy sau phát hành | 5 | 6 |

Coverage và số test tăng mạnh, nhưng thời gian suite tăng, flaky test tăng và lỗi hồi quy không giảm. Chỉ nhìn hai con số đầu có thể kết luận nhóm tiến bộ. Nhìn scorecard cân bằng cho thấy cần điều tra chất lượng test, fixture, độ ổn định và khả năng phát hiện lỗi.

Một nhóm B có thể có xu hướng khác:

| Chỉ số | Tháng đầu | Sau ba tháng |
|---|---:|---:|
| Line coverage | 68% | 74% |
| Số test | 300 | 390 |
| Thời gian unit suite | 4 phút | 3 phút |
| Test flaky mỗi tuần | 12 | 2 |
| Lỗi hồi quy sau phát hành | 7 | 3 |

Coverage và số test tăng ít hơn, nhưng nhóm đã giảm flaky test, cải thiện tốc độ và giảm lỗi hồi quy. Nếu review cũng cho thấy test tập trung hơn vào hành vi rủi ro, đây có thể là tiến bộ thực chất.

Các số liệu trên chỉ là ví dụ minh họa, không phải chuẩn benchmark. Không thể kết luận quan hệ nhân quả từ hai bảng; cần xem thay đổi về sản phẩm, quy trình phát hành, độ phức tạp và các yếu tố khác.

## 16. Thiết lập baseline và diễn giải metric có trách nhiệm

Trước khi đặt mục tiêu, hãy thu thập baseline trong một khoảng thời gian đủ đại diện. Ghi rõ:

- Phạm vi repository hoặc module.
- Công cụ và phiên bản dùng để đo.
- Loại coverage đang báo cáo.
- Cách đếm test và parameterized test.
- Cách nhận diện flaky test.
- Pipeline và môi trường chạy.
- Khoảng thời gian và số lần chạy.

Nếu công cụ hoặc phạm vi thay đổi, số liệu trước và sau có thể không còn so sánh trực tiếp. Hãy ghi chú thay đổi phương pháp đo.

### Cẩn thận với mẫu nhỏ

Một tuần không có lỗi production không chứng minh chất lượng đã tăng, đặc biệt khi số lần phát hành ít. Tương tự, một tuần có nhiều flaky test có thể do một sự cố hạ tầng. Hãy xem xu hướng đủ dài và kết hợp dữ liệu định tính.

### Không tạo độ chính xác giả

Không cần báo “TDD maturity = 83,7%” nếu không có mô hình đo đã được xác thực. Một bảng có vài tín hiệu, phạm vi và câu hỏi rõ ràng thường hữu ích hơn một điểm số tổng hợp không giải thích được.

## 17. Tổ chức retrospective về thực hành TDD

Retrospective giúp nhóm biến số liệu thành quyết định cải thiện. Một buổi ngắn có thể tập trung vào ba câu hỏi:

1. Điều gì trong vòng phản hồi đã giúp chúng ta phát hiện lỗi sớm?
2. Điều gì khiến test chậm, flaky hoặc khó hiểu?
3. Một thay đổi nhỏ nào sẽ cải thiện quy trình trong sprint tiếp theo?

### Dùng dữ liệu làm điểm bắt đầu, không làm kết luận

Ví dụ, nếu tỷ lệ flaky tăng, hãy chọn vài test thất bại để xem nguyên nhân: thời gian thật, thứ tự chạy, dữ liệu dùng chung, network hoặc race condition. Nếu coverage giảm, xem phần code nào thay đổi và liệu đó có phải vùng rủi ro cần test không.

### Chọn hành động nhỏ

Một retrospective nên kết thúc bằng một hoặc hai hành động có người phụ trách và cách xác nhận kết quả. Ví dụ:

- Thay `Thread.sleep` bằng fake clock trong nhóm test thanh toán.
- Bổ sung test cho ranh giới số tiền hoàn tối đa.
- Tách test database khỏi unit suite để rút ngắn vòng phản hồi.
- Loại bỏ một mock nội bộ và kiểm tra kết quả công khai.
- Làm rõ quy tắc nghiệp vụ còn mơ hồ trước khi thêm test.

Đừng đặt quá nhiều mục tiêu cùng lúc. Nhóm cần có thời gian hoàn thành và đánh giá tác động của từng cải thiện.

## 18. Những sai lầm thường gặp khi đo TDD

- **Đặt coverage làm mục tiêu duy nhất:** test có thể chạy qua code mà không kiểm tra hành vi. Dùng coverage để tìm vùng thiếu bằng chứng.
- **Đặt quota số test:** khuyến khích test trùng hoặc test ít giá trị. Đo hành vi được bảo vệ và khả năng phát hiện lỗi.
- **Xếp hạng cá nhân bằng coverage:** tạo động cơ tối ưu metric và giảm cộng tác. Đánh giá quy trình ở cấp nhóm.
- **Coi test đỏ là thất bại:** bỏ qua bước Red có chủ đích của TDD. Xem test đỏ có xác nhận hành vi chưa được đáp ứng không.
- **Chỉ xem tổng thời gian pipeline:** không biết vòng phản hồi nào chậm. Tách thời gian unit, component, integration và end-to-end.
- **Bỏ qua flaky test vì rerun đạt:** làm mất niềm tin và che nguyên nhân. Theo dõi và sửa nguyên nhân gốc.
- **Dùng mutation score như KPI:** có thể tối ưu score bằng mutation dễ mà bỏ sót rủi ro thật. Review mutation quan trọng còn sống.
- **Đồng nhất coverage với chất lượng thiết kế:** test có thể khóa cấu trúc nội bộ. Đánh giá khả năng refactor và độ rõ của hợp đồng.
- **Quy mọi lỗi production cho TDD:** kết quả chịu ảnh hưởng của nhiều yếu tố. Phân tích bối cảnh và chuỗi nguyên nhân.
- **Tạo một điểm TDD tổng hợp:** che khuất các vấn đề khác nhau. Dùng scorecard với từng tín hiệu và câu hỏi.
- **Đo để trừng phạt:** khiến mọi người giấu lỗi hoặc né vùng khó. Dùng metric để học và cải thiện hệ thống.
- **Đặt mục tiêu không có hành động:** báo cáo số liệu nhưng không thay đổi cách làm. Kết nối mỗi tín hiệu với quyết định cải thiện.

## 19. Checklist xây dựng cách đánh giá TDD cho nhóm

### Chọn chỉ số

- [ ] Có ít nhất một tín hiệu về chất lượng hành vi được bảo vệ.
- [ ] Coverage được dùng để tìm vùng chưa có bằng chứng, không làm mục tiêu duy nhất.
- [ ] Số lượng test được diễn giải cùng phạm vi và ý nghĩa của test.
- [ ] Có tín hiệu về tốc độ phản hồi.
- [ ] Có tín hiệu về độ ổn định và flaky test.
- [ ] Có đánh giá về khả năng refactor và chất lượng assertion.
- [ ] Có kết quả sản phẩm như lỗi hồi quy hoặc thời gian khôi phục.

### Diễn giải

- [ ] Đã xác định baseline, phạm vi và cách đo.
- [ ] So sánh xu hướng trong bối cảnh tương đương.
- [ ] Không suy ra quan hệ nhân quả từ một chỉ số đơn lẻ.
- [ ] Không xếp hạng cá nhân bằng coverage hoặc test count.
- [ ] Metric được dùng để đặt câu hỏi và tìm nguyên nhân.

### Cải thiện

- [ ] Nhóm review test đại diện để đánh giá bằng chứng thực tế.
- [ ] Retrospective chọn một hoặc hai hành động cụ thể.
- [ ] Có người phụ trách và cách xác nhận kết quả.
- [ ] Theo dõi xem cải thiện có làm test nhanh, ổn định và hữu ích hơn không.
- [ ] Điều chỉnh scorecard khi bối cảnh sản phẩm hoặc kiến trúc thay đổi.

Không thể đánh giá thực hành TDD chỉ bằng tỷ lệ bao phủ hoặc số lượng kiểm thử. Những con số đó cho biết một phần bề mặt của bộ test, nhưng không chứng minh test được viết trước code, có bảo vệ hành vi quan trọng hay giúp nhóm thay đổi thiết kế an toàn. Hãy kết hợp bằng chứng về chất lượng test, tốc độ phản hồi, độ ổn định, khả năng refactor, lỗi sản phẩm và cách nhóm cộng tác. Dùng metric để đặt câu hỏi, tìm điểm nghẽn và chọn cải thiện nhỏ; khi đó việc đo lường hỗ trợ TDD thay vì biến TDD thành cuộc chạy đua theo con số.
