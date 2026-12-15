# Làm rõ yêu cầu với chuyên gia nghiệp vụ qua các ví dụ

Trong Test-Driven Development (TDD), một kiểm thử tốt bắt đầu từ việc hiểu đúng hành vi cần xây dựng. Nhưng yêu cầu nghiệp vụ thường được diễn đạt bằng những câu khái quát như “hoàn tiền trong thời hạn cho phép”, “khách hàng thân thiết được giảm giá” hoặc “đơn hàng hợp lệ sẽ được xác nhận”. Những câu này hữu ích để nêu mục tiêu, nhưng chưa đủ chính xác để viết test: thế nào là đúng thời hạn, trường hợp nào không hợp lệ, điều gì xảy ra ở ranh giới và ai có quyền thực hiện?

Chuyên gia nghiệp vụ hiểu mục đích, quy trình và các ngoại lệ trong thực tế. Nhà phát triển hiểu hệ thống, dữ liệu và cách biến quy tắc thành hành vi có thể kiểm chứng. Hai phía cần cùng làm rõ yêu cầu bằng những ví dụ cụ thể. Thay vì chỉ hỏi “quy tắc là gì?”, hãy cùng xem một tình huống, xác định đầu vào, quyết định nghiệp vụ và kết quả mong đợi. Các ví dụ tốt giúp lộ ra điểm mơ hồ, khác biệt trong cách hiểu và trường hợp chưa được nghĩ tới.

Khi các bên thống nhất ví dụ, nhóm có thể chuyển chúng thành acceptance criteria, kiểm thử chấp nhận hoặc unit test ở đúng ranh giới. Test khi đó trở thành đặc tả thực thi được cho hành vi đã thống nhất. Nếu chưa thể viết test vì còn câu hỏi chưa có người quyết định, hãy ghi nhận câu hỏi thay vì tự suy đoán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao ví dụ cụ thể giúp làm rõ yêu cầu tốt hơn một mô tả chung.
- Tổ chức trao đổi giữa chuyên gia nghiệp vụ, nhà phát triển và người kiểm thử quanh cùng một hành vi.
- Dùng kỹ thuật Example Mapping để tách quy tắc, ví dụ, câu hỏi và giả định.
- Tạo ví dụ cho luồng chính, nhánh thay thế, lỗi, trường hợp biên và trạng thái đặc biệt.
- Đặt câu hỏi trung lập để khám phá quy tắc ẩn mà không dẫn dắt câu trả lời.
- Chuyển ví dụ đã thống nhất thành acceptance criteria và test JUnit có thể duy trì.
- Phân biệt quy tắc nghiệp vụ với quyết định kỹ thuật và cách triển khai.
- Quản lý câu hỏi chưa được giải quyết, thay đổi quy tắc và bất đồng giữa các bên.
- Dùng ví dụ xuyên suốt Red–Green–Refactor để giảm hiểu sai và phản hồi sớm.

## 1. Vì sao mô tả yêu cầu chung chung chưa đủ?

Một câu yêu cầu thường tóm tắt điều người dùng muốn đạt được, nhưng bỏ qua điều kiện và ngoại lệ. Ví dụ:

> Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày.

Nhà phát triển chưa thể viết test chính xác chỉ từ câu này. Cần làm rõ:

- 30 ngày tính từ lúc đặt hàng, thanh toán, giao hàng hay nhận hàng?
- Ngày thứ 30 có được tính không?
- Nếu yêu cầu được gửi đúng nửa đêm thì xử lý theo ngày nào?
- Đơn đã mở hộp hoặc đã sử dụng có được hoàn không?
- Có mặt hàng không được hoàn tiền không?
- Đơn đã hoàn một phần có thể tiếp tục yêu cầu hoàn phần còn lại không?
- Nếu khách gửi cùng yêu cầu hai lần, hệ thống có tạo hai giao dịch hoàn tiền không?
- Ai có quyền duyệt ngoại lệ?

Các câu hỏi này không phải chi tiết vụn vặt. Chúng quyết định kết quả mà người dùng nhận được và cách hệ thống bảo vệ tiền, hàng hóa cùng dữ liệu.

### Ví dụ làm lộ nhiều cách hiểu

Với câu “trong vòng 30 ngày”, ba người có thể hiểu khác nhau:

| Người tham gia | Cách hiểu có thể có |
|---|---|
| Chuyên gia vận hành | 30 ngày kể từ ngày khách nhận hàng, tính cả ngày nhận |
| Nhà phát triển | 30 × 24 giờ kể từ timestamp giao hàng |
| Nhân viên hỗ trợ | Đến hết ngày thứ 30 theo múi giờ cửa hàng |

Không có cách hiểu nào nên được chọn chỉ vì dễ lập trình. Nhóm cần hỏi người có thẩm quyền nghiệp vụ và ghi lại quyết định. Sau đó, test sẽ làm rõ cách tính đã thống nhất.

### Ví dụ cụ thể giúp biến ý kiến thành quyết định

Thay vì hỏi “ngày cuối có được tính không?”, hãy đưa ra một trường hợp:

> Khách nhận hàng ngày 1 tháng 4. Khách gửi yêu cầu vào ngày 1 tháng 5. Hệ thống có chấp nhận không?

Tiếp tục hỏi:

> Nếu khách gửi yêu cầu vào ngày 2 tháng 5 thì sao?

Hai ví dụ liền nhau làm ranh giới dễ thảo luận hơn. Chúng cũng cung cấp trực tiếp dữ liệu cho test.

## 2. Cùng làm rõ hành vi với đúng người tham gia

Làm rõ yêu cầu là hoạt động cộng tác. Những người cần tham gia phụ thuộc vào quyết định đang được khám phá:

- **Chuyên gia nghiệp vụ hoặc chủ sản phẩm:** giải thích mục tiêu, chính sách, ngoại lệ và người có quyền quyết định.
- **Nhà phát triển:** chỉ ra tác động lên hệ thống, dữ liệu, tích hợp và các trường hợp khó thực hiện.
- **Người kiểm thử:** đặt câu hỏi về điều kiện, trạng thái, dữ liệu biên và cách xác nhận kết quả.
- **Người vận hành hoặc hỗ trợ:** cung cấp tình huống thực tế, lỗi thường gặp và cách quy trình đang được xử lý.
- **Chuyên gia tuân thủ hoặc bảo mật:** tham gia khi quy tắc liên quan đến lưu giữ dữ liệu, quyền truy cập, tài chính hoặc nghĩa vụ pháp lý.

Không phải cuộc trao đổi nào cũng cần tất cả vai trò. Cần có người hiểu nghiệp vụ và người có thể biến quyết định thành hành vi hệ thống. Nếu người tham gia không có quyền quyết định một chính sách, hãy ghi rõ ai cần xác nhận.

### Trao đổi sớm, trước khi code khóa cách hiểu

Hãy tổ chức buổi làm rõ khi câu chuyện vừa đủ cụ thể để thảo luận nhưng chưa bị biến thành một thiết kế kỹ thuật cố định. Một cuộc trao đổi ngắn quanh 3–5 ví dụ có thể ngăn nhiều vòng sửa code và test sau đó.

Nên chuẩn bị:

- Một câu chuyện người dùng hoặc hành vi đang cần thay đổi.
- Mục tiêu và bối cảnh thực tế.
- Một ví dụ đơn giản mà mọi người dự đoán cùng kết quả.
- Các điểm chưa rõ đã được phát hiện.
- Dữ liệu hoặc tình huống thực tế đã ẩn thông tin nhạy cảm.

Không cần chuẩn bị sẵn mọi câu trả lời. Mục tiêu của buổi trao đổi chính là tìm ra điều chưa biết.

## 3. Dùng Example Mapping để tổ chức ví dụ

Example Mapping là một kỹ thuật cộng tác giúp phân tích một câu chuyện thành bốn nhóm thông tin:

- **Story:** hành vi hoặc câu chuyện đang được làm rõ.
- **Rules:** các quy tắc quyết định hành vi.
- **Examples:** tình huống cụ thể minh họa từng quy tắc.
- **Questions:** câu hỏi hoặc điểm chưa thống nhất cần được giải quyết.

Có thể dùng giấy ghi chú, bảng trắng hoặc tài liệu chung. Mỗi quy tắc nên có một vài ví dụ cụ thể. Nếu một câu chuyện có quá nhiều quy tắc hoặc câu hỏi, đó có thể là dấu hiệu cần chia nhỏ câu chuyện hoặc tổ chức thêm buổi làm rõ.

### Cách lập bản đồ

1. Viết câu chuyện ở đầu bảng bằng ngôn ngữ người dùng.
2. Liệt kê từng quy tắc cần đúng để hành vi có ý nghĩa.
3. Với mỗi quy tắc, đưa ra ví dụ cụ thể và kết quả mong đợi.
4. Ghi riêng các câu hỏi chưa có câu trả lời hoặc các bên đang hiểu khác nhau.
5. Chỉ chuyển câu hỏi thành quy tắc sau khi người có thẩm quyền xác nhận.

Ví dụ minh họa cho câu chuyện hoàn tiền:

<box>
  **Story**

  Khách hàng muốn yêu cầu hoàn tiền cho đơn đã nhận.

  <divider color="subtle"/>
  **Rules**

  - Yêu cầu phải nằm trong thời hạn hoàn tiền.
  - Chỉ đơn đã thanh toán và đã giao mới đủ điều kiện.
  - Một mặt hàng không được hoàn nếu thuộc danh mục loại trừ.
  - Tổng tiền hoàn không được vượt số tiền đã thu.

  <divider color="subtle"/>
  **Examples**

  - Đơn nhận ngày 1/4, yêu cầu ngày cuối thời hạn: được chấp nhận.
  - Đơn nhận ngày 1/4, yêu cầu sau ngày cuối: bị từ chối.
  - Đơn chưa thanh toán: không được hoàn.
  - Đơn có một mặt hàng thuộc danh mục loại trừ: chỉ phần đủ điều kiện được xem xét.

  <divider color="subtle"/>
  **Questions**

  - Thời hạn tính từ ngày giao hay ngày khách xác nhận nhận hàng?
  - Ngày cuối có tính hết ngày theo múi giờ nào?
  - Phí giao hàng có được hoàn không?
  - Ai có quyền phê duyệt ngoại lệ?
</box>

Nội dung trên là ví dụ để tổ chức thảo luận, chưa phải chính sách mặc định. Chỉ các quy tắc được chuyên gia nghiệp vụ xác nhận mới trở thành yêu cầu chính thức.

### Khi nào cần chia nhỏ story?

Nếu một story có nhiều quy tắc độc lập, nhiều nhóm câu hỏi hoặc một buổi trao đổi không thể đi đến ví dụ rõ ràng, hãy cân nhắc chia theo hành vi người dùng. Chẳng hạn, “yêu cầu hoàn tiền” có thể tách thành:

- Kiểm tra đơn có đủ điều kiện hoàn tiền.
- Tính số tiền có thể hoàn.
- Gửi yêu cầu đến nhà cung cấp thanh toán.
- Theo dõi trạng thái và xử lý yêu cầu gửi lặp.

Việc chia nhỏ không được làm mất bối cảnh nghiệp vụ. Các story vẫn cần liên kết với cùng mục tiêu hoàn tiền.

## 4. Bắt đầu từ ví dụ đơn giản nhất

Một ví dụ đơn giản giúp nhóm thống nhất luồng chính trước khi thảo luận ngoại lệ. Ví dụ nên có dữ liệu cụ thể, hành động và kết quả có thể quan sát.

Một mẫu diễn đạt:

```text
Given: trạng thái ban đầu và dữ liệu liên quan
When: hành động người dùng hoặc sự kiện xảy ra
Then: kết quả nghiệp vụ mong đợi
```

Ví dụ:

```text
Given đơn hàng ORD-100 đã thanh toán và đã giao cho khách
And ngày giao hàng là 01/04
When khách yêu cầu hoàn tiền vào ngày 10/04
Then hệ thống chấp nhận yêu cầu vì còn trong thời hạn
```

Mẫu Given–When–Then giúp diễn đạt scenario, nhưng không bắt buộc mọi yêu cầu phải dùng cú pháp Gherkin. Có thể viết bằng bảng hoặc câu thông thường miễn là điều kiện và kết quả rõ ràng.

### Tránh ví dụ thiếu dữ liệu

“Khách yêu cầu hoàn tiền và hệ thống chấp nhận” chưa đủ để kiểm chứng nếu không biết trạng thái đơn, ngày giao, ngày yêu cầu và loại mặt hàng. Người đọc phải tự điền giả định.

Hãy đưa dữ liệu có liên quan vào ví dụ. Không cần đưa mọi trường trong database; chỉ cần các dữ kiện có ảnh hưởng đến quyết định.

## 5. Khám phá các nhóm ví dụ cần có

Sau luồng chính, hãy mở rộng ví dụ có chủ đích. Không cần liệt kê mọi tổ hợp có thể có. Hãy tìm những trường hợp làm thay đổi quyết định hoặc có rủi ro cao.

### Luồng chính và biến thể hợp lệ

- Dữ liệu thông thường, đủ điều kiện.
- Người dùng có quyền và không có quyền.
- Một mặt hàng và nhiều mặt hàng.
- Một phương thức thanh toán và phương thức khác.
- Một trạng thái thông thường và một trạng thái chuyển tiếp.

### Trường hợp không hợp lệ và từ chối

- Thiếu dữ liệu bắt buộc.
- Định danh không tồn tại.
- Trạng thái không cho phép hành động.
- Người dùng không có quyền.
- Dữ liệu vi phạm ràng buộc hoặc chính sách.

### Trường hợp biên

- Ngay dưới, đúng tại và ngay trên ngưỡng.
- Danh sách rỗng, một phần tử và giới hạn tối đa.
- Số tiền bằng 0, số nhỏ nhất hoặc lớn nhất được hỗ trợ.
- Ngày đầu, ngày cuối và thời điểm chuyển ngày.
- Một lần gửi và nhiều lần gửi cùng yêu cầu.

### Trạng thái và lịch sử

- Hành động được thực hiện lần đầu.
- Hành động được lặp lại.
- Một tiến trình khác đã thay đổi trạng thái.
- Tác vụ trước đó đang chờ hoặc thất bại.
- Dữ liệu đã bị hủy, lưu trữ hoặc khôi phục.

### Tác động bên ngoài

- Dịch vụ ngoài thành công.
- Dịch vụ ngoài từ chối.
- Timeout hoặc kết quả chưa xác định.
- Phản hồi đến trễ hoặc bị lặp.
- Một phần quy trình thành công, phần khác thất bại.

### Cách ưu tiên ví dụ

Ưu tiên các ví dụ có thể thay đổi quyết định nghiệp vụ, bảo vệ tiền hoặc dữ liệu, ảnh hưởng quyền truy cập, tạo tác dụng phụ hoặc từng gây lỗi thực tế. Không cần tạo một test riêng cho mọi hoán vị nếu nhiều trường hợp cùng kiểm tra một quy tắc.

## 6. Hỏi về ranh giới, không chỉ hỏi trường hợp bình thường

Nhiều lỗi xuất hiện ở ranh giới giữa hai kết quả. Nếu quy tắc dùng ngưỡng, hãy hỏi về giá trị ngay trước, tại và sau ngưỡng. Nếu quy tắc dùng thời gian, hãy hỏi về ngày đầu, ngày cuối và múi giờ. Nếu quy tắc phụ thuộc trạng thái, hãy hỏi về từng trạng thái có thể chuyển tiếp.

### Ví dụ về ngưỡng số tiền

Yêu cầu: “Đơn từ 1.000.000 đồng được miễn phí giao hàng.”

| Tổng tiền | Câu hỏi | Kết quả cần xác nhận |
|---:|---|---|
| 999.999 | Còn thiếu 1 đồng thì sao? | Có tính phí không? |
| 1.000.000 | Đúng bằng ngưỡng thì sao? | Có được miễn phí không? |
| 1.000.001 | Cao hơn ngưỡng thì sao? | Có được miễn phí không? |

Nhóm cần làm rõ tổng tiền được xét trước hay sau giảm giá, có bao gồm thuế và phí giao hàng hay không. Nếu không, hai người có thể viết cùng một ngưỡng nhưng dùng hai cơ sở tính khác nhau.

### Ví dụ về thời gian

Yêu cầu: “Mã giảm giá có hiệu lực đến ngày 30/6.”

Hãy hỏi:

- Mã còn hiệu lực trong toàn bộ ngày 30/6 hay hết hiệu lực từ đầu ngày đó?
- Thời gian được tính theo múi giờ của cửa hàng hay người dùng?
- Nếu hệ thống nhận request lúc 00:00:00 ngày 1/7 thì sao?
- Nếu người dùng mở trang trước hạn nhưng gửi đơn sau hạn thì thời điểm nào quyết định?

Các câu hỏi này giúp nhóm thống nhất điểm kiểm tra thời gian: lúc hiển thị, lúc xác nhận đơn hay lúc thanh toán.

### Ví dụ về trạng thái

Với đơn hàng có các trạng thái `DRAFT`, `PAID`, `SHIPPED`, `DELIVERED` và `CANCELLED`, hãy hỏi hành động nào hợp lệ ở mỗi trạng thái. Một bảng chuyển trạng thái giúp phát hiện trường hợp bị bỏ sót:

| Trạng thái hiện tại | Hành động | Kết quả cần xác nhận |
|---|---|---|
| `DRAFT` | Thanh toán | Có chuyển sang `PAID` không? |
| `PAID` | Hủy đơn | Có cho phép và có hoàn tiền không? |
| `SHIPPED` | Hủy đơn | Có cần quy trình trả hàng thay vì hủy không? |
| `DELIVERED` | Yêu cầu hoàn | Có áp dụng chính sách hoàn hàng không? |
| `CANCELLED` | Hủy lần nữa | Trả thành công idempotent hay báo trạng thái không hợp lệ? |

Không tự suy ra kết quả chỉ từ tên trạng thái. Chuyên gia nghiệp vụ cần xác nhận quy trình thực tế.

## 7. Đặt câu hỏi trung lập để khám phá quy tắc

Câu hỏi dẫn dắt có thể khiến chuyên gia chỉ đồng ý với cách hiểu của nhà phát triển. Hãy đặt câu hỏi mở, trung lập và tập trung vào kết quả.

| Câu hỏi kém hữu ích | Câu hỏi tốt hơn |
|---|---|
| “Chúng ta cứ tính 30 ngày từ lúc giao hàng nhé?” | “Mốc nào bắt đầu thời hạn hoàn tiền trong quy trình hiện tại?” |
| “Nếu không tìm thấy thì trả 404 đúng không?” | “Người dùng cần thấy điều gì khi mã đơn không tồn tại?” |
| “Chắc chắn phải từ chối đơn đã giao?” | “Sau khi đơn đã giao, khách còn có quy trình nào để yêu cầu hoàn hoặc trả hàng?” |
| “Có thể dùng email làm ID duy nhất không?” | “Hệ thống nhận diện một khách hàng bằng thông tin nào, và thông tin đó có thể thay đổi không?” |
| “Chúng ta retry ba lần nhé?” | “Khi dịch vụ thanh toán tạm thời không phản hồi, quy trình vận hành mong muốn là gì?” |

### Các câu hỏi đào sâu hữu ích

- “Bạn có thể kể một trường hợp thực tế gần đây không?”
- “Nếu thay dữ kiện này một chút, kết quả có đổi không?”
- “Có ngoại lệ nào mà nhân viên thường phải xử lý thủ công không?”
- “Điều gì phải luôn đúng sau khi thao tác hoàn tất?”
- “Nếu hai yêu cầu đến gần như cùng lúc, quy trình mong muốn là gì?”
- “Ai có quyền quyết định trường hợp này?”
- “Có dữ liệu hoặc quy định nào làm căn cứ cho quyết định đó không?”
- “Làm sao người vận hành nhận biết thao tác đã thành công?”

### Hỏi từ góc nhìn người dùng

Thay vì hỏi hệ thống cần gọi API nào, hãy hỏi người dùng đang cố hoàn thành việc gì và họ cần nhận được thông tin gì. Sau khi hành vi rõ, nhóm kỹ thuật mới quyết định endpoint, database hoặc message phù hợp.

## 8. Phân biệt quy tắc nghiệp vụ, ví dụ và quyết định kỹ thuật

Trong buổi trao đổi, các bên có thể nhảy ngay vào giải pháp: thêm cột `refund_status`, gọi API provider hoặc dùng một scheduler. Những lựa chọn đó có thể cần thiết, nhưng chúng không thay thế quy tắc nghiệp vụ.

| Loại thông tin | Ví dụ | Ai cần xác nhận? |
|---|---|---|
| Mục tiêu nghiệp vụ | Khách đủ điều kiện có thể nhận lại tiền đã thanh toán | Chủ sản phẩm/chuyên gia nghiệp vụ |
| Quy tắc nghiệp vụ | Yêu cầu phải được gửi trước ngày cuối của thời hạn | Người có thẩm quyền nghiệp vụ |
| Ví dụ | Giao ngày 1/4, yêu cầu ngày 10/4 được chấp nhận | Các bên cùng xác nhận ví dụ có phản ánh quy tắc |
| Quyết định kỹ thuật | Lưu thời điểm giao hàng bằng `Instant` | Nhóm kỹ thuật |
| Cách kiểm thử | Unit test với ngày cố định và clock được tiêm | Nhóm kỹ thuật cùng người kiểm thử |

Một quyết định kỹ thuật có thể ảnh hưởng cách thực hiện quy tắc, nhưng không nên âm thầm thay đổi chính sách. Nếu múi giờ hoặc cách lưu ngày làm kết quả nghiệp vụ khác nhau, hãy đưa khác biệt đó trở lại buổi làm rõ.

## 9. Ví dụ xuyên suốt: làm rõ chính sách hoàn tiền

Phần này minh họa cách đi từ yêu cầu mơ hồ đến các ví dụ có thể kiểm thử. Chính sách được chọn chỉ nhằm minh họa phương pháp; mỗi tổ chức cần xác nhận chính sách thật của mình.

### Bước 1: Ghi nhận story ban đầu

> Là khách hàng, tôi muốn yêu cầu hoàn tiền cho đơn đã nhận để có thể lấy lại tiền khi sản phẩm đủ điều kiện.

### Bước 2: Đưa ra ví dụ đơn giản

```text
Given đơn ORD-100 đã thanh toán và đã giao ngày 01/04
When khách yêu cầu hoàn tiền ngày 10/04
Then yêu cầu được chấp nhận
```

Ví dụ này chưa làm rõ thời hạn, mặt hàng bị loại trừ, hoàn một phần hay yêu cầu lặp.

### Bước 3: Khám phá quy tắc bằng câu hỏi

| Câu hỏi | Quyết định minh họa được thống nhất |
|---|---|
| Mốc bắt đầu thời hạn? | Ngày giao hàng được ghi nhận thành công |
| Thời hạn bao lâu? | 30 ngày lịch, tính ngày giao là ngày 0 |
| Ngày cuối có được tính? | Có, đến hết ngày thứ 30 theo múi giờ cửa hàng |
| Đơn nào đủ điều kiện? | Đơn đã thanh toán và đã giao |
| Mặt hàng bị loại trừ? | Một số mặt hàng vệ sinh đã mở niêm phong không đủ điều kiện |
| Có hoàn phí giao hàng? | Không trong chính sách minh họa này |
| Yêu cầu gửi lặp? | Cùng mã yêu cầu không được tạo thêm khoản hoàn |

Nếu một câu hỏi chưa được quyết định, cần để nó trong danh sách mở. Không tự điền quy tắc chỉ để hoàn tất ví dụ.

### Bước 4: Ghi quy tắc đã thống nhất

1. Đơn phải ở trạng thái đã thanh toán và đã giao.
2. Ngày yêu cầu không được sau ngày giao cộng 30 ngày lịch.
3. Ngày giao là ngày 0; ngày thứ 30 vẫn đủ điều kiện đến hết ngày theo múi giờ cửa hàng.
4. Chỉ các dòng hàng đủ điều kiện mới được tính vào số tiền hoàn.
5. Phí giao hàng không nằm trong số tiền hoàn của chính sách này.
6. Cùng một mã yêu cầu hoàn tiền không được tạo tác động tài chính lần thứ hai.

### Bước 5: Tạo ví dụ cho từng quy tắc

| Mã | Dữ liệu/tình huống | Kết quả mong đợi |
|---|---|---|
| REF-01 | Đơn đã thanh toán, đã giao; yêu cầu ngày thứ 10 | Được tiếp tục xét hoàn |
| REF-02 | Yêu cầu vào ngày thứ 30 | Vẫn đủ điều kiện |
| REF-03 | Yêu cầu vào ngày thứ 31 | Bị từ chối do quá hạn |
| REF-04 | Đơn chưa thanh toán | Bị từ chối |
| REF-05 | Đơn đã thanh toán nhưng chưa giao | Bị từ chối theo chính sách đã chọn |
| REF-06 | Đơn có một dòng hàng đủ điều kiện và một dòng bị loại trừ | Chỉ tính dòng đủ điều kiện |
| REF-07 | Cùng refund request ID được gửi hai lần | Chỉ tạo một tác động hoàn tiền |
| REF-08 | Hai yêu cầu khác ID cùng lúc cho cùng phần tiền | Không được hoàn vượt số tiền đã thu |

Các ví dụ REF-07 và REF-08 cho thấy “yêu cầu lặp” và “hai yêu cầu cạnh tranh” là hai tình huống khác nhau. Chúng có thể cần cơ chế kỹ thuật khác nhau nhưng đều bắt nguồn từ quy tắc nghiệp vụ về số tiền tối đa được hoàn.

## 10. Chuyển ví dụ thành acceptance criteria

Sau khi ví dụ được xác nhận, hãy viết acceptance criteria rõ ràng. Tiêu chí chấp nhận nên mô tả kết quả quan sát được, tránh mô tả lớp, bảng hoặc cách gọi API trừ khi đó là một phần của hợp đồng tích hợp.

Ví dụ:

**AC-1 — Yêu cầu trong thời hạn**

```text
Given đơn đã thanh toán và đã giao ngày 01/04
When khách gửi yêu cầu hoàn vào ngày 30/04
Then hệ thống chấp nhận bước kiểm tra thời hạn
```

**AC-2 — Yêu cầu sau thời hạn**

```text
Given đơn đã thanh toán và đã giao ngày 01/04
When khách gửi yêu cầu hoàn vào ngày 02/05
Then hệ thống từ chối vì đã quá thời hạn 30 ngày
```

**AC-3 — Đơn chưa giao**

```text
Given đơn đã thanh toán nhưng chưa giao
When khách gửi yêu cầu hoàn theo chính sách này
Then hệ thống từ chối vì điều kiện giao hàng chưa được đáp ứng
```

**AC-4 — Gửi lặp cùng yêu cầu**

```text
Given yêu cầu hoàn REF-100 đã được xử lý thành công
When hệ thống nhận lại yêu cầu REF-100
Then hệ thống trả lại kết quả đã ghi nhận
And không tạo thêm giao dịch hoàn tiền
```

Tiêu chí AC-4 mô tả kết quả nghiệp vụ. Nhóm kỹ thuật có thể dùng idempotency key, unique constraint hoặc cơ chế phù hợp để thực hiện, nhưng không nên đưa tên công nghệ vào tiêu chí nếu người dùng không phụ thuộc vào nó.

## 11. Chuyển ví dụ thành test JUnit

Khi quy tắc đã rõ, có thể tách phần quyết định thuần để kiểm thử bằng JUnit. Ví dụ dưới đây chỉ kiểm tra thời hạn theo ngày lịch; nó không thực hiện giao dịch hoàn tiền hoặc gọi provider.

### Mô hình dữ liệu tối thiểu

```java
import java.time.LocalDate;

record RefundWindow(int calendarDays) {
    RefundWindow {
        if (calendarDays < 0) {
            throw new IllegalArgumentException("calendarDays must not be negative");
        }
    }

    LocalDate lastEligibleDate(LocalDate deliveredDate) {
        return deliveredDate.plusDays(calendarDays);
    }

    boolean allows(LocalDate deliveredDate, LocalDate requestedDate) {
        LocalDate lastDate = lastEligibleDate(deliveredDate);
        return !requestedDate.isBefore(deliveredDate)
                && !requestedDate.isAfter(lastDate);
    }
}
```

Ở đây, ngày giao là ngày 0 và ngày cuối được tính bao gồm. Nếu chính sách thực tế tính theo 30 × 24 giờ hoặc theo timestamp, mô hình phải thay đổi và ví dụ phải được cập nhật trước khi triển khai.

### Test các ví dụ biên

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class RefundWindowTest {
    private final RefundWindow window = new RefundWindow(30);
    private final LocalDate delivered = LocalDate.of(2026, 4, 1);

    @Test
    void allowsRequestOnDeliveryDate() {
        assertTrue(window.allows(delivered, delivered));
    }

    @Test
    void allowsRequestOnLastEligibleDate() {
        assertTrue(window.allows(delivered, LocalDate.of(2026, 5, 1)));
    }

    @Test
    void rejectsRequestOneDayAfterLastEligibleDate() {
        assertFalse(window.allows(delivered, LocalDate.of(2026, 5, 2)));
    }

    @Test
    void rejectsRequestBeforeDeliveryDate() {
        assertFalse(window.allows(delivered, LocalDate.of(2026, 3, 31)));
    }
}
```

Các test được tạo trực tiếp từ ví dụ đã thống nhất. Ngày 1/5 là ngày thứ 30 sau ngày 1/4 theo quy tắc ngày giao là ngày 0; ngày 2/5 là ngày thứ 31.

### Dùng parameterized test cho bảng ví dụ

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RefundWindowExamplesTest {
    private final RefundWindow window = new RefundWindow(30);
    private static final LocalDate DELIVERED = LocalDate.of(2026, 4, 1);

    static Stream<Arguments> examples() {
        return Stream.of(
                Arguments.of(LocalDate.of(2026, 4, 1), true),
                Arguments.of(LocalDate.of(2026, 4, 30), true),
                Arguments.of(LocalDate.of(2026, 5, 1), true),
                Arguments.of(LocalDate.of(2026, 5, 2), false),
                Arguments.of(LocalDate.of(2026, 3, 31), false));
    }

    @ParameterizedTest
    @MethodSource("examples")
    void matchesAgreedBusinessExamples(LocalDate requested, boolean expected) {
        assertEquals(expected, window.allows(DELIVERED, requested));
    }
}
```

Parameterized test phù hợp khi nhiều ví dụ kiểm tra cùng một quy tắc. Test riêng vẫn hữu ích khi tên scenario giúp giải thích một trường hợp nghiệp vụ quan trọng hoặc khi cần assertion bổ sung.

### Tách test miền, test ứng dụng và test tích hợp

Các test trên chỉ xác nhận tính đủ điều kiện về ngày. Cần các test khác cho:

- Dịch vụ ứng dụng kiểm tra trạng thái đơn và quyền của khách.
- Bộ tính tiền hoàn loại trừ đúng mặt hàng và phí giao hàng.
- Repository lưu trạng thái yêu cầu và chống xử lý trùng.
- Adapter thanh toán gửi đúng số tiền và idempotency key.
- Integration test xác nhận transaction hoặc constraint bảo vệ tổng tiền hoàn.

Không nên viết một test đầu-cuối lớn để kiểm tra mọi quy tắc. Mỗi loại test cung cấp bằng chứng ở một ranh giới khác nhau.

## 12. Dùng Gherkin khi cần mô tả scenario với nhiều vai trò

Nếu nhóm dùng Cucumber hoặc công cụ BDD tương tự, các ví dụ có thể được viết bằng Gherkin:

```gherkin
Feature: Refund eligibility

  Rule: A refund request must be made within 30 calendar days after delivery

    Scenario: Request on the last eligible date
      Given order "ORD-100" was delivered on "2026-04-01"
      When the customer requests a refund on "2026-05-01"
      Then the request passes the time-window check

    Scenario: Request one day after the last eligible date
      Given order "ORD-100" was delivered on "2026-04-01"
      When the customer requests a refund on "2026-05-02"
      Then the request is rejected because it is outside the time window
```

Gherkin hữu ích khi người nghiệp vụ có thể đọc và góp ý trực tiếp vào scenario. Nhưng không nên biến mọi unit test thành Gherkin. Nếu step definition chỉ gọi một hàm và không tăng khả năng cộng tác, JUnit trực tiếp có thể đơn giản hơn.

### Tránh step definition quá tổng quát

Một step như `When I submit the request` có thể che giấu nhiều hành động khác nhau. Step definition nên phản ánh ý nghĩa nghiệp vụ và tránh chứa nhiều logic. Quy tắc vẫn nên nằm trong domain/application code; step chỉ chuyển scenario thành lời gọi phù hợp.

## 13. Quản lý câu hỏi chưa được giải quyết

Không phải câu hỏi nào cũng có thể trả lời ngay. Một số cần dữ liệu thực tế, xác nhận từ bộ phận pháp chế, quyết định của chủ sản phẩm hoặc kiểm tra với nhà cung cấp.

Hãy ghi câu hỏi cùng:

- Nội dung chưa rõ.
- Tại sao câu trả lời ảnh hưởng đến hành vi.
- Ai là người có quyền quyết định.
- Thời điểm cần câu trả lời.
- Những ví dụ đang phụ thuộc vào quyết định đó.
- Tạm thời có thể tiếp tục phần nào mà không đưa ra giả định không?

Ví dụ:

| Câu hỏi mở | Ảnh hưởng | Người cần xác nhận |
|---|---|---|
| Phí giao hàng có được hoàn không? | Thay đổi số tiền hoàn | Chủ chính sách hoàn tiền |
| Múi giờ nào xác định ngày cuối? | Thay đổi kết quả ở ranh giới ngày | Chủ sản phẩm và vận hành |
| Provider giữ idempotency key bao lâu? | Quyết định cách retry sau sự cố dài | Nhóm tích hợp và nhà cung cấp |

### Không biến giả định thành yêu cầu đã thống nhất

Nếu cần tiếp tục phát triển trước khi có câu trả lời, đánh dấu rõ giả định và phạm vi ảnh hưởng. Không viết test như thể giả định đó là chính sách đã được duyệt. Có thể viết test cho phần độc lập, nhưng không hoàn tất logic phụ thuộc vào câu trả lời còn thiếu.

## 14. Xử lý bất đồng giữa các bên

Bất đồng có thể xuất hiện vì mỗi người nhìn quy trình từ một góc khác nhau. Nhân viên hỗ trợ quan tâm đến khả năng giải quyết trường hợp ngoại lệ; kế toán quan tâm đến tính chính xác của số tiền; kỹ thuật quan tâm đến trạng thái và tính nhất quán.

Khi bất đồng:

1. Viết lại từng cách hiểu thành một ví dụ cụ thể.
2. So sánh kết quả mà mỗi cách hiểu tạo ra.
3. Xác định mục tiêu, chính sách hoặc dữ liệu nào quyết định lựa chọn.
4. Mời đúng người có thẩm quyền đưa ra quyết định.
5. Ghi lại quyết định và lý do để tránh tranh luận lại.
6. Cập nhật acceptance criteria và test liên quan.

Không nên để nhà phát triển tự chọn cách hiểu chỉ vì cách đó dễ triển khai hơn. Nếu chưa có người quyết định, ghi nhận blocker nghiệp vụ hoặc giới hạn phạm vi thay đổi.

## 15. Từ ví dụ đến chu trình Red–Green–Refactor

Khi các bên thống nhất ví dụ, nhóm có thể đưa chúng vào TDD:

### Red — chuyển ví dụ thành test thất bại

- Chọn một quy tắc đã được xác nhận.
- Viết test với đầu vào cụ thể và kết quả mong đợi.
- Chạy test để xác nhận nó thất bại vì hành vi chưa được triển khai.
- Nếu test đỏ do setup, dữ liệu hoặc môi trường, sửa nguyên nhân đó trước.

### Green — triển khai hành vi tối thiểu

- Viết code đủ để đáp ứng ví dụ hiện tại.
- Không tự thêm chính sách chưa được thống nhất.
- Chạy test mới và test liên quan.
- Thêm ví dụ tiếp theo khi cần khám phá thêm quy tắc.

### Refactor — làm rõ thiết kế

- Đặt tên cho quy tắc và khái niệm nghiệp vụ.
- Tách logic thuần khỏi I/O nếu giúp kiểm thử dễ hơn.
- Loại bỏ trùng lặp mà không đổi kết quả đã thống nhất.
- Chạy lại toàn bộ test liên quan để giữ hành vi.

Ví dụ đã thống nhất không chỉ giúp viết test đầu tiên. Nó tiếp tục là ngôn ngữ chung để chuyên gia nghiệp vụ xác nhận kết quả sau khi triển khai.

## 16. Duy trì ví dụ khi yêu cầu thay đổi

Chính sách có thể thay đổi theo thời gian. Khi đó, nhóm cần biết ví dụ nào bị ảnh hưởng và test nào phải cập nhật.

Một quy trình phù hợp:

1. Ghi nhận thay đổi chính sách và ngày hiệu lực.
2. Xác định quy tắc cũ và mới khác nhau ở đâu.
3. Cập nhật ví dụ đã thống nhất với chuyên gia nghiệp vụ.
4. Sửa acceptance criteria và test tương ứng.
5. Quyết định cách xử lý dữ liệu hoặc giao dịch đã tạo theo chính sách cũ.
6. Triển khai thay đổi theo cách tương thích với dữ liệu lịch sử.

Không chỉ sửa expected value để làm test xanh. Nếu chính sách đổi, lịch sử đơn cũ có thể vẫn phải được đánh giá theo quy tắc tại thời điểm giao dịch. Đây là câu hỏi nghiệp vụ cần được làm rõ.

### Ví dụ về chính sách có hiệu lực theo thời gian

Giả sử thời hạn hoàn tiền tăng từ 30 lên 45 ngày kể từ ngày 1/7. Cần xác định:

- Đơn giao trước 1/7 có được hưởng thời hạn mới không?
- Đơn giao từ 1/7 trở đi áp dụng quy tắc nào?
- Yêu cầu đã bị từ chối theo chính sách cũ có được xem xét lại không?
- Ngày hiệu lực dựa trên ngày giao, ngày mua hay ngày gửi yêu cầu?

Các ví dụ trước và sau ngày hiệu lực sẽ giúp kiểm tra chính xác việc áp dụng chính sách.

## 17. Đánh giá chất lượng một ví dụ

Một ví dụ hữu ích thường có các đặc điểm:

- Dữ liệu đủ cụ thể để hai người độc lập hiểu cùng một cách.
- Chỉ chứa các dữ kiện có ảnh hưởng đến quyết định.
- Có hành động hoặc sự kiện rõ ràng.
- Kết quả mong đợi có thể quan sát hoặc kiểm tra.
- Gắn với một quy tắc đã được xác nhận.
- Có thể chuyển thành test mà không cần thêm giả định quan trọng.
- Phân biệt được với ví dụ khác hoặc kiểm tra một ranh giới có ý nghĩa.

### Ví dụ chưa đủ tốt và cách cải thiện

| Ví dụ chưa đủ | Vấn đề | Cách làm rõ |
|---|---|---|
| “Khách được hoàn nếu còn hạn” | Không biết hạn tính từ đâu | Ghi ngày giao, ngày yêu cầu và thời hạn cụ thể |
| “Đơn hợp lệ được xử lý” | “Hợp lệ” không được định nghĩa | Nêu trạng thái, quyền và điều kiện dữ liệu |
| “Gửi lại không bị trùng” | Không rõ trùng theo định danh nào và tác động nào | Nêu request ID, số lần gửi và số giao dịch được tạo |
| “Số tiền được tính đúng” | Không rõ cơ sở tính và làm tròn | Nêu giá trị, thuế, giảm giá, phí và quy tắc làm tròn |
| “Người dùng có thể xem đơn” | Không rõ phạm vi quyền | Nêu chủ sở hữu, tenant và vai trò người xem |

## 18. Những sai lầm thường gặp khi làm rõ yêu cầu

- **Chỉ hỏi về trường hợp thành công:** các ngoại lệ và ranh giới bị bỏ sót. Mở rộng ví dụ sang lỗi, biên và trạng thái khác.
- **Hỏi bằng thuật ngữ kỹ thuật:** chuyên gia nghiệp vụ khó xác nhận. Dùng ngôn ngữ quy trình và kết quả người dùng.
- **Đưa sẵn giải pháp trong câu hỏi:** vô tình dẫn dắt câu trả lời. Hỏi về mục tiêu và kết quả trước.
- **Gộp nhiều quy tắc vào một ví dụ:** khó biết quy tắc nào quyết định kết quả. Tạo ví dụ riêng cho từng quy tắc quan trọng.
- **Không ghi câu hỏi còn mở:** nhóm tự điền giả định và test khóa sai chính sách. Ghi owner và thời hạn xác nhận.
- **Để nhà phát triển tự quyết định chính sách:** giải pháp kỹ thuật có thể làm lệch nghiệp vụ. Đưa quyết định về đúng người có thẩm quyền.
- **Viết test từ giả định chưa được duyệt:** test xanh nhưng không phản ánh yêu cầu thật. Đánh dấu giả định và không coi đó là acceptance criteria.
- **Dùng Gherkin cho mọi test:** tăng lớp trừu tượng mà không tăng cộng tác. Chọn định dạng phù hợp với người đọc.
- **Chỉ có ví dụ mà không có quy tắc:** khó biết ví dụ mới có tuân theo cùng nguyên tắc không. Ghi quy tắc đứng sau các ví dụ.
- **Chỉ có quy tắc mà không có ví dụ:** câu chữ vẫn có thể được hiểu khác nhau. Đưa dữ liệu cụ thể để kiểm tra cách hiểu.
- **Không cập nhật ví dụ khi chính sách đổi:** tài liệu và test trở nên mâu thuẫn. Quản lý ví dụ như một phần của đặc tả sống.
- **Không phân biệt quyết định nghiệp vụ và kỹ thuật:** tranh luận về implementation thay cho kết quả. Ghi rõ loại thông tin và người chịu trách nhiệm.

## 19. Checklist cho buổi làm rõ yêu cầu bằng ví dụ

### Trước buổi trao đổi

- [ ] Có một story hoặc hành vi cụ thể cần làm rõ.
- [ ] Xác định người hiểu nghiệp vụ và người có quyền quyết định.
- [ ] Chuẩn bị một ví dụ đơn giản và các điểm chưa rõ.
- [ ] Dùng dữ liệu thực tế đã loại bỏ thông tin nhạy cảm nếu có.

### Trong buổi trao đổi

- [ ] Bắt đầu từ mục tiêu và hành vi người dùng.
- [ ] Viết quy tắc bằng ngôn ngữ nghiệp vụ.
- [ ] Tạo ví dụ cụ thể cho từng quy tắc.
- [ ] Kiểm tra trường hợp thành công, từ chối và ranh giới.
- [ ] Hỏi về trạng thái, quyền, thời gian, số tiền và yêu cầu lặp khi có liên quan.
- [ ] Ghi câu hỏi còn mở và người chịu trách nhiệm trả lời.
- [ ] Không biến lựa chọn kỹ thuật thành chính sách nghiệp vụ.

### Sau buổi trao đổi

- [ ] Tóm tắt story, rules, examples và questions.
- [ ] Xác nhận lại các quyết định quan trọng với chuyên gia nghiệp vụ.
- [ ] Chuyển ví dụ đã thống nhất thành acceptance criteria.
- [ ] Chọn test phù hợp ở mức domain, application, integration hoặc acceptance.
- [ ] Kiểm tra test phản ánh đúng ví dụ và không thêm giả định.
- [ ] Cập nhật ví dụ khi quy tắc thay đổi.

Làm rõ yêu cầu qua ví dụ giúp chuyên gia nghiệp vụ và nhóm kỹ thuật cùng nhìn vào một tình huống cụ thể, thay vì dựa vào những câu mô tả có thể được hiểu theo nhiều cách. Hãy bắt đầu bằng một hành vi đơn giản, tách quy tắc khỏi ví dụ và câu hỏi, khám phá ranh giới bằng dữ liệu liền kề, rồi chuyển những gì đã thống nhất thành acceptance criteria và test. Trong TDD, các ví dụ này tạo cầu nối liên tục giữa nhu cầu người dùng, quyết định nghiệp vụ và mã có thể kiểm chứng qua Red–Green–Refactor.
