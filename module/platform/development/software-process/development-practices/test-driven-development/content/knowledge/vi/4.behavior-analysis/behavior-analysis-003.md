# Chọn ví dụ cụ thể để phát hiện quy tắc còn mơ hồ

Trong Test-Driven Development (TDD), kiểm thử đầu tiên mô tả một hành vi mà nhóm muốn phần mềm thực hiện. Tuy nhiên, nếu yêu cầu còn mơ hồ, viết kiểm thử ngay có thể khiến lập trình viên vô tình chọn một cách hiểu rồi biến giả định đó thành hành vi của sản phẩm. Cách an toàn hơn là dùng các ví dụ cụ thể để làm rõ quy tắc trước khi chuyển chúng thành kiểm thử.

Một ví dụ tốt mô tả hoàn cảnh, dữ liệu đầu vào, hành động và kết quả quan sát được. Khi thay đổi một chi tiết của ví dụ mà kết quả chưa rõ, nhóm đã tìm được một câu hỏi cần trao đổi. Nhiều ví dụ được chọn có chủ đích giúp phát hiện ranh giới, ngoại lệ và xung đột trong quy tắc nghiệp vụ. Sau khi các bên thống nhất kết quả, những ví dụ đó trở thành cơ sở cho tiêu chí chấp nhận và kiểm thử tự động.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, thực hành này hỗ trợ chu trình Red–Green–Refactor: mô tả hành vi bằng kiểm thử thất bại, viết mã đủ dùng rồi cải thiện thiết kế. Bài học tập trung vào bước phân tích hành vi trước khi viết kiểm thử, để JUnit và các công cụ kiểm thử xác minh một quy tắc đã được hiểu thống nhất.

## Vì sao ví dụ cụ thể phát hiện được sự mơ hồ?

Yêu cầu thường được viết bằng những từ ngắn gọn như “đơn hàng lớn”, “khách hàng hoạt động”, “giao hàng nhanh”, “hợp lệ”, “sớm” hoặc “vượt ngưỡng”. Những từ này có vẻ dễ hiểu khi đọc riêng lẻ, nhưng mỗi người có thể diễn giải khác nhau.

Ví dụ, câu “đơn hàng từ 500.000 đồng được miễn phí vận chuyển” chưa trả lời đầy đủ các câu hỏi:

- Đơn hàng đúng 500.000 đồng có được miễn phí không?
- Ngưỡng được tính trước hay sau khi áp dụng mã giảm giá?
- Phí vận chuyển và thuế có được cộng vào số tiền dùng để xét ngưỡng không?
- Chỉ sản phẩm đủ điều kiện mới được tính, hay mọi sản phẩm trong giỏ đều được tính?
- Nếu khách hủy một sản phẩm sau khi đặt hàng, phí vận chuyển được tính lại thế nào?

Một câu mô tả tổng quát có thể che giấu nhiều quyết định. Khi đặt những con số và tình huống cụ thể cạnh nhau, nhóm có thể nhìn thấy chỗ quy tắc chưa xác định.

Ví dụ không tự quyết định chính sách thay cho chủ sản phẩm. Chúng là công cụ đặt câu hỏi đúng, giúp người hiểu nghiệp vụ và người xây dựng phần mềm thống nhất kết quả mong muốn. Lập trình viên không nên tự chọn kết quả cho một trường hợp có ảnh hưởng đến giá, quyền lợi hoặc nghĩa vụ của người dùng nếu yêu cầu chưa nói rõ.

## Một ví dụ cần có những thành phần nào?

Để một ví dụ có thể dùng trong thảo luận và sau đó chuyển thành kiểm thử, hãy ghi đủ bốn thành phần:

1. **Bối cảnh:** trạng thái hoặc dữ kiện có liên quan, chẳng hạn khách hàng đã đăng nhập hay đơn hàng có mã giảm giá.
2. **Đầu vào:** giá trị cụ thể hoặc điều kiện đang được xem xét.
3. **Hành động:** thao tác khiến quy tắc được áp dụng, chẳng hạn tính phí vận chuyển hoặc xác nhận thanh toán.
4. **Kết quả mong đợi:** điều người dùng hoặc hệ thống có thể quan sát, chẳng hạn số tiền phải trả, trạng thái đơn hàng hoặc thông báo lỗi.

Ví dụ ghi “đơn hàng 500.000 đồng” vẫn chưa đủ nếu chưa xác định đó là tổng tiền nào và hành động nào đang được thực hiện. Một ví dụ rõ hơn là:

> Một khách hàng có giỏ hàng gồm các sản phẩm đủ điều kiện với tổng tiền hàng là 500.000 đồng. Khi hệ thống tính phí vận chuyển trước khi tạo đơn, phí vận chuyển mong đợi là bao nhiêu?

Nếu nhóm chưa thống nhất câu trả lời, hãy ghi lại đây là câu hỏi mở. Không nên tự điền kết quả vào bảng kiểm thử chỉ để hoàn tất tài liệu.

## Chọn ví dụ từ quy tắc nghiệp vụ

Hãy bắt đầu bằng một câu chuyện người dùng hoặc một yêu cầu cụ thể. Sau đó tách câu mô tả thành những quy tắc nhỏ có thể kiểm chứng. Mỗi quy tắc nên diễn đạt một quyết định hoặc một điều kiện có ảnh hưởng đến kết quả.

Ví dụ câu chuyện:

> Là khách hàng, tôi muốn biết phí vận chuyển trước khi đặt hàng để quyết định có tiếp tục mua hay không.

Một quy tắc ban đầu:

> Đơn hàng từ 500.000 đồng được miễn phí vận chuyển.

Từ quy tắc này, nhóm có thể tạo một tập ví dụ ban đầu:

| Tổng tiền hàng | Phí vận chuyển dự kiến theo cách hiểu ban đầu | Câu hỏi cần xác nhận |
|---:|---:|---|
| 499.999 đồng | Chưa xác định | Có áp dụng phí tiêu chuẩn không? |
| 500.000 đồng | Chưa xác định | Cụm “từ 500.000” có bao gồm đúng ngưỡng không? |
| 500.001 đồng | Chưa xác định | Đây có phải trường hợp miễn phí rõ ràng không? |

Điểm quan trọng là không gán kết quả khi ngôn ngữ yêu cầu chưa đủ rõ. Ba giá trị nằm dưới, đúng tại và trên ngưỡng làm lộ ra cách hiểu của từ “từ”. Nếu chủ sản phẩm xác nhận ngưỡng được tính theo điều kiện lớn hơn hoặc bằng 500.000 đồng, nhóm mới ghi kết quả tương ứng vào ví dụ.

Sau khi thống nhất ranh giới, tiếp tục thay đổi từng yếu tố để tìm các quy tắc ẩn. Chẳng hạn, giữ nguyên tổng tiền hàng nhưng thêm mã giảm giá. Nếu kết quả thay đổi, cần biết ngưỡng dựa trên tổng tiền trước hay sau mã giảm giá. Nếu kết quả không thay đổi, cần ghi rõ cơ sở tính ngưỡng để tránh cách hiểu khác khi triển khai.

## Các nhóm ví dụ nên xem xét

Không có một danh sách cố định phù hợp với mọi yêu cầu. Tuy nhiên, một số nhóm ví dụ thường giúp nhóm phát hiện những điểm chưa được mô tả.

### Trường hợp thông thường

Chọn một ví dụ đại diện cho luồng sử dụng phổ biến. Nó giúp nhóm xác nhận cách hiểu cơ bản trước khi xem xét ngoại lệ.

Ví dụ: giỏ hàng có ba sản phẩm đủ điều kiện, tổng tiền hàng 700.000 đồng, không có mã giảm giá. Nhóm cần xác định phí vận chuyển mong đợi và căn cứ tính phí.

### Giá trị biên

Khi quy tắc có ngưỡng, hãy xem xét giá trị ngay dưới ngưỡng, đúng tại ngưỡng và ngay trên ngưỡng. Bộ ba này giúp phát hiện nhầm lẫn giữa các điều kiện như `>`, `>=`, `<` và `<=`.

| Ngưỡng | Ngay dưới | Đúng tại | Ngay trên |
|---:|---:|---:|---:|
| 500.000 đồng | 499.999 đồng | 500.000 đồng | 500.001 đồng |

Nếu miền dữ liệu cho phép số thập phân, hãy chọn độ chính xác phù hợp với đơn vị nghiệp vụ. Với tiền VND thường được lưu theo đơn vị đồng nguyên, nhưng hệ thống đa tiền tệ có thể cần xét số chữ số thập phân theo từng loại tiền. Không nên mặc định rằng mọi hệ thống tiền tệ đều có cùng độ chính xác.

### Giá trị đại diện cho từng nhóm

Chia đầu vào thành các nhóm mà theo quy tắc chúng phải được xử lý giống nhau, rồi chọn ít nhất một ví dụ đại diện cho mỗi nhóm. Chẳng hạn, hệ thống chỉ cho phép số lượng sản phẩm là số nguyên dương; các nhóm có thể gồm số lượng hợp lệ, bằng 0, âm, không phải số nguyên hoặc vượt giới hạn.

Việc chọn đại diện giúp giảm số lượng ví dụ nhưng vẫn bao phủ được các kiểu hành vi khác nhau. Nếu có lý do cho rằng một giá trị trong cùng nhóm được xử lý đặc biệt, hãy tách nó thành nhóm riêng.

### Dữ liệu không hợp lệ hoặc bị thiếu

Hãy thử các trường hợp `null`, chuỗi rỗng, trường bắt buộc bị thiếu, số âm, định dạng sai hoặc giá trị vượt miền cho phép. Cần xác định hệ thống từ chối dữ liệu, yêu cầu người dùng bổ sung hay áp dụng một giá trị mặc định.

Ví dụ: khi khách hàng không nhập mã bưu chính, hệ thống có cho phép tính phí vận chuyển hay phải yêu cầu nhập mã trước? Nếu mã bưu chính có định dạng sai, thông báo nào được hiển thị? Hai tình huống này có thể dẫn đến cách xử lý khác nhau.

### Tổ hợp điều kiện

Một quy tắc có thể phụ thuộc nhiều yếu tố. Hãy thay đổi từng yếu tố để xác định yếu tố nào ảnh hưởng đến kết quả, sau đó kiểm tra một số tổ hợp có rủi ro cao.

Với phí vận chuyển, các yếu tố có thể gồm tổng tiền hàng, loại sản phẩm, khu vực giao hàng và mã giảm giá. Không cần liệt kê mọi tổ hợp ngay từ đầu. Hãy ưu tiên các tổ hợp làm thay đổi quyết định, ví dụ đơn hàng đạt ngưỡng nhưng giao tới khu vực không hỗ trợ miễn phí.

### Trạng thái và thời gian

Với hành vi phụ thuộc trạng thái, hãy chọn ví dụ trước và sau chuyển trạng thái. Với thời gian, hãy xem xét ngay trước, đúng tại và ngay sau mốc thời hạn, cùng múi giờ hoặc ngày nghỉ nếu chúng có ý nghĩa nghiệp vụ.

Ví dụ: mã giảm giá hết hạn vào cuối ngày 31 tháng 12. Nhóm cần xác định thời điểm hết hạn theo múi giờ nào và một yêu cầu đến đúng thời điểm kết thúc có được chấp nhận không.

### Ví dụ phản chứng

Một ví dụ phản chứng là tình huống trông có vẻ thỏa mãn quy tắc nhưng thực tế phải được xử lý khác. Nó giúp kiểm tra xem nhóm có đang hiểu quá rộng một điều kiện hay không.

Ví dụ, nếu quy tắc miễn phí vận chuyển áp dụng cho sản phẩm đủ điều kiện, một giỏ hàng có tổng tiền 700.000 đồng nhưng chứa 200.000 đồng sản phẩm bị loại trừ có thể làm lộ ra cách tính chưa được xác định. Hãy hỏi liệu phần bị loại trừ có được tính vào ngưỡng hay không.

## Thay đổi một yếu tố để tìm ra quy tắc ẩn

Khi so sánh hai ví dụ, cố gắng giữ nguyên mọi yếu tố ngoại trừ một yếu tố đang cần làm rõ. Nếu thay đổi nhiều thứ cùng lúc, nhóm khó biết nguyên nhân khiến kết quả khác nhau.

Ví dụ sau tập trung vào ảnh hưởng của mã giảm giá:

| Trường hợp | Tiền hàng đủ điều kiện | Mã giảm giá toàn đơn | Tổng thanh toán trước vận chuyển | Câu hỏi |
|---|---:|---:|---:|---|
| A | 520.000 đồng | Không có | 520.000 đồng | Có đạt ngưỡng không? |
| B | 520.000 đồng | 30.000 đồng | 490.000 đồng | Ngưỡng dựa trên tiền hàng hay số tiền sau giảm? |

Hai trường hợp chỉ khác mã giảm giá. Nếu A được miễn phí nhưng B phải trả phí, quy tắc có thể dựa trên số tiền sau giảm. Nếu cả hai đều được miễn phí, quy tắc có thể dựa trên tiền hàng trước mã giảm toàn đơn. Đây là hai chính sách khác nhau; nhóm cần chủ sản phẩm xác nhận chính sách mong muốn.

Tiếp tục kiểm tra một yếu tố khác, chẳng hạn sản phẩm không đủ điều kiện:

| Trường hợp | Sản phẩm đủ điều kiện | Sản phẩm bị loại trừ | Tổng giỏ hàng | Câu hỏi |
|---|---:|---:|---:|---|
| C | 480.000 đồng | 0 đồng | 480.000 đồng | Chưa đạt ngưỡng theo tiền hàng đủ điều kiện? |
| D | 480.000 đồng | 100.000 đồng | 580.000 đồng | Phần bị loại trừ có giúp đạt ngưỡng không? |

Những cặp ví dụ như vậy có giá trị vì chúng làm nổi bật tác động của một điều kiện. Nếu nhóm chỉ xem xét đơn hàng 700.000 đồng thông thường, câu hỏi về mã giảm giá và sản phẩm bị loại trừ có thể không xuất hiện.

## Ghi lại ví dụ và câu hỏi một cách có cấu trúc

Trong buổi phân tích, nhóm có thể dùng cách lập bản đồ ví dụ (Example Mapping) để tổ chức trao đổi. Một câu chuyện người dùng được chia thành các quy tắc; mỗi quy tắc có các ví dụ minh họa và các câu hỏi chưa được giải đáp. Có thể dùng thẻ giấy, bảng trắng hoặc tài liệu chung.

| Thành phần | Nội dung cần ghi | Mục đích |
|---|---|---|
| Câu chuyện | Người dùng muốn đạt điều gì và vì sao? | Giữ trao đổi tập trung vào giá trị cần cung cấp |
| Quy tắc | Điều kiện hoặc quyết định nghiệp vụ | Chia yêu cầu thành các phần có thể xác minh |
| Ví dụ | Bối cảnh, đầu vào, hành động và kết quả | Làm rõ cách quy tắc hoạt động trong tình huống cụ thể |
| Câu hỏi | Điểm chưa rõ hoặc quyết định cần người có thẩm quyền xác nhận | Tránh biến giả định thành yêu cầu |

Ví dụ một bảng ghi chép trong buổi phân tích:

| Quy tắc tạm thời | Ví dụ đã nêu | Câu hỏi mở |
|---|---|---|
| Đơn từ ngưỡng được miễn phí vận chuyển | Đơn có tiền hàng đúng 500.000 đồng | Ngưỡng có bao gồm giá trị bằng 500.000 không? |
| Ngưỡng dựa trên giá trị hàng hóa | Đơn có mã giảm giá 30.000 đồng | Dùng giá trị trước hay sau mã giảm? |
| Chỉ hàng đủ điều kiện được tính | Giỏ có sản phẩm bị loại trừ | Phần bị loại trừ có bị trừ khỏi tổng tiền xét ngưỡng? |

Khi câu hỏi được trả lời, cập nhật quy tắc và ví dụ tương ứng. Nếu câu trả lời làm thay đổi một ví dụ đã ghi, hãy sửa kết quả mong đợi và xem lại các ví dụ liên quan. Một quy tắc được diễn đạt rõ ràng thường giúp nhóm viết kiểm thử ngắn hơn và ít phải suy đoán hơn.

## Từ ví dụ đã thống nhất đến kiểm thử chấp nhận

Khi các bên đã quyết định cách xử lý, hãy chuyển ví dụ thành tiêu chí chấp nhận. Mỗi tiêu chí nên mô tả một kết quả quan sát được và tránh phụ thuộc vào chi tiết triển khai.

Giả sử nhóm đã thống nhất chính sách minh họa sau:

- Ngưỡng miễn phí vận chuyển là 500.000 đồng và bao gồm đúng giá trị ngưỡng.
- Giá trị xét ngưỡng là tổng tiền các sản phẩm đủ điều kiện sau giảm giá ở cấp sản phẩm.
- Phí vận chuyển và thuế không được cộng vào giá trị xét ngưỡng.
- Mã giảm giá áp dụng cho toàn đơn không làm thay đổi giá trị xét ngưỡng.

Đây chỉ là một chính sách ví dụ để minh họa cách chuyển quyết định thành kiểm thử; dự án thực tế phải dùng chính sách đã được người phụ trách nghiệp vụ xác nhận.

Một bảng ví dụ sau khi thống nhất có thể là:

| Tiền hàng đủ điều kiện sau giảm giá sản phẩm | Mã giảm giá toàn đơn | Phí vận chuyển mong đợi |
|---:|---:|---:|
| 499.999 đồng | Không có | 30.000 đồng |
| 500.000 đồng | Không có | 0 đồng |
| 500.001 đồng | Không có | 0 đồng |
| 520.000 đồng | 30.000 đồng | 0 đồng |

Có thể diễn đạt một phần tiêu chí bằng Gherkin:

```gherkin
Feature: Tính phí vận chuyển

  Scenario Outline: Miễn phí vận chuyển khi tiền hàng đủ điều kiện đạt ngưỡng
    Given tổng tiền hàng đủ điều kiện sau giảm giá sản phẩm là <subtotal> đồng
    When hệ thống tính phí vận chuyển
    Then phí vận chuyển là <fee> đồng

    Examples:
      | subtotal | fee   |
      | 499999   | 30000 |
      | 500000   | 0     |
      | 500001   | 0     |
      | 520000  | 0     |
```

Trong kiểm thử tự động, cùng các ví dụ đó có thể được biểu diễn bằng `@ParameterizedTest` và `@CsvSource` của JUnit 5. Điều quan trọng là bộ dữ liệu chỉ được đưa vào kiểm thử sau khi kết quả mong đợi đã được thống nhất. Kiểm thử khi đó trở thành đặc tả có thể chạy được, giúp phát hiện hồi quy khi mã thay đổi.

Trong chu trình TDD:

1. Phân tích yêu cầu và chọn ví dụ để tìm điểm chưa rõ.
2. Trao đổi, quyết định quy tắc và ghi lại kết quả mong đợi.
3. Viết kiểm thử cho một hành vi đã rõ, rồi chạy để xác nhận trạng thái Red.
4. Viết mã tối thiểu để kiểm thử chuyển Green.
5. Refactor khi kiểm thử đang xanh và chạy lại các kiểm thử liên quan.
6. Khi yêu cầu thay đổi, bổ sung ví dụ mới, xác nhận quyết định và cập nhật kiểm thử.

Nếu một câu hỏi quan trọng vẫn chưa có câu trả lời, hãy giữ nó ở trạng thái mở và làm rõ với người có thẩm quyền trước khi mã hóa chính sách. TDD không thể sửa một yêu cầu chưa được thống nhất; nó chỉ có thể xác minh chính xác hành vi mà nhóm đã quyết định.

## Cách xử lý khi có nhiều yếu tố kết hợp

Khi một quy tắc phụ thuộc nhiều yếu tố, số lượng tổ hợp có thể tăng nhanh. Ví dụ, phí vận chuyển phụ thuộc vào giá trị đơn hàng, khu vực, loại sản phẩm, phương thức giao và mã giảm giá. Nếu mỗi yếu tố có nhiều giá trị, việc thử mọi tổ hợp có thể tốn thời gian và tạo ra nhiều ví dụ ít giá trị.

Hãy xử lý theo mức độ:

1. Xác định yếu tố nào thực sự ảnh hưởng đến quy tắc đang phân tích.
2. Chọn ví dụ để kiểm tra riêng tác động của từng yếu tố.
3. Xác định các yếu tố có tương tác với nhau, chẳng hạn khu vực giao hàng có thể thay đổi điều kiện miễn phí.
4. Chọn các tổ hợp có rủi ro cao hoặc có thể làm thay đổi kết quả.
5. Ghi rõ các tổ hợp chưa được xét để nhóm có thể bổ sung khi rủi ro hoặc yêu cầu thay đổi.

Kỹ thuật kiểm thử theo cặp (pairwise testing) có thể hữu ích khi cần chọn tập tổ hợp đại diện cho nhiều yếu tố. Tuy nhiên, nó không thay thế việc hiểu quy tắc nghiệp vụ. Nếu một cặp điều kiện có quan hệ đặc biệt, ví dụ một khu vực không cho phép giao một loại sản phẩm nhất định, cần có ví dụ riêng cho tương tác đó.

## Những sai lầm thường gặp khi chọn ví dụ

- **Chỉ chọn trường hợp thành công phổ biến:** nhóm bỏ sót ngưỡng, dữ liệu không hợp lệ và ngoại lệ. Hãy bổ sung các trường hợp có khả năng làm thay đổi quyết định.
- **Đưa nhiều thay đổi vào một ví dụ:** khi kết quả khác nhau, không biết yếu tố nào gây ra khác biệt. Hãy tạo cặp ví dụ chỉ thay đổi một yếu tố.
- **Ghi đầu vào nhưng không ghi kết quả:** ví dụ không thể kiểm chứng nếu nhóm chưa nói rõ điều gì phải xảy ra. Hãy ghi kết quả mong đợi hoặc đánh dấu câu hỏi mở.
- **Tự suy ra chính sách từ tên gọi:** những từ như “trên”, “từ”, “mới”, “hoạt động” hoặc “hợp lệ” có thể có nhiều cách hiểu. Hãy dùng giá trị cụ thể để hỏi lại.
- **Coi một ví dụ là quy tắc tổng quát:** một trường hợp thành công không chứng minh mọi trường hợp tương tự đều đúng. Hãy tìm thêm ví dụ đại diện và ranh giới.
- **Viết kiểm thử cho câu trả lời chưa được xác nhận:** kiểm thử sẽ cố định một giả định thành hành vi. Hãy làm rõ câu hỏi trước khi đưa kết quả vào bộ kiểm thử chấp nhận.
- **Chọn quá nhiều ví dụ ngẫu nhiên:** số lượng lớn không đồng nghĩa với độ bao phủ tốt. Mỗi ví dụ nên kiểm tra một nhóm, một ranh giới hoặc một tương tác có ý nghĩa.
- **Chỉ kiểm tra kết quả nội bộ:** ví dụ nên mô tả điều người dùng hoặc thành phần gọi có thể quan sát, thay vì buộc kiểm thử phụ thuộc vào cách mã được tổ chức.

## Danh sách kiểm tra trước khi viết test

Trước khi chuyển một nhóm ví dụ thành kiểm thử tự động, hãy xác nhận:

- [ ] Quy tắc đang kiểm tra được diễn đạt bằng câu rõ ràng.
- [ ] Các từ hoặc điều kiện có thể có nhiều cách hiểu đã được làm rõ.
- [ ] Ví dụ có bối cảnh, đầu vào, hành động và kết quả mong đợi.
- [ ] Các giá trị ngay dưới, đúng tại và ngay trên ngưỡng đã được cân nhắc khi phù hợp.
- [ ] Dữ liệu không hợp lệ, thiếu hoặc ngoại lệ quan trọng đã được xem xét.
- [ ] Các yếu tố tương tác có thể làm thay đổi kết quả đã được nhận diện.
- [ ] Kết quả mong đợi được xác nhận bởi người có thẩm quyền nghiệp vụ.
- [ ] Không có giả định chưa được thống nhất bị đưa vào kiểm thử như một quy tắc chính thức.

## Kết luận

Chọn ví dụ cụ thể là bước phân tích giúp biến những câu yêu cầu chung chung thành các tình huống có thể thảo luận và kiểm chứng. Bằng cách bắt đầu từ một quy tắc, thử các trường hợp thông thường, giá trị biên, dữ liệu không hợp lệ, phản chứng và tổ hợp có rủi ro, nhóm phát hiện được những câu hỏi mà mô tả ban đầu chưa trả lời. Khi từng ví dụ có bối cảnh, đầu vào, hành động và kết quả đã được xác nhận, chúng có thể trở thành tiêu chí chấp nhận và kiểm thử tự động. Đây là nền tảng để TDD cung cấp phản hồi nhanh và giúp nhóm thay đổi phần mềm an toàn.
